#!/usr/bin/env python3
"""Deterministic static-site builder for openbenchwork.github.io."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
DATA = ROOT / "data"
TEMPLATES = ROOT / "templates"
SITE_URL = "https://openbenchwork.github.io"

REQUIRED_CATEGORY_FIELDS = ("slug", "order", "title", "short", "blurb", "color")
REQUIRED_PROBLEM_FIELDS = ("slug", "order", "title", "tab", "color", "blurb", "signals")
REQUIRED_CAPABILITY_FIELDS = ("slug", "label", "description")
REQUIRED_TOOL_FIELDS = (
    "slug",
    "title",
    "tagline",
    "problem",
    "category",
    "capabilities",
    "ecosystem",
    "symptoms",
    "context",
    "quickstart",
    "language",
    "repo",
    "release",
    "gate",
    "gate_report",
)
REQUIRED_NOTE_FIELDS = (
    "slug",
    "number",
    "tool",
    "problem",
    "title",
    "deck",
    "reading_time",
    "figures",
    "sections",
)
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")
TOKEN_PATTERN = re.compile(r"\[\[[A-Z0-9_]+\]\]")


class BuildError(RuntimeError):
    """Raised when source data or generated output is invalid."""


def load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f"cannot read {path.relative_to(ROOT)}: {exc}") from exc
    if not isinstance(data, dict):
        raise BuildError(f"{path.relative_to(ROOT)} must contain a JSON object")
    return data


def escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def plural(count: int, singular: str, plural_word: str | None = None) -> str:
    word = singular if count == 1 else (plural_word or singular + "s")
    return f"{count} {word}"


def _require_slug(value: Any, kind: str) -> str:
    if not isinstance(value, str) or not SLUG_PATTERN.fullmatch(value):
        raise BuildError(f"invalid {kind} slug {value!r}")
    return value


def _require_ordered_items(
    raw_items: Any, fields: tuple[str, ...], kind: str
) -> list[dict[str, Any]]:
    if not isinstance(raw_items, list) or not raw_items:
        raise BuildError(f"{kind} list must be a non-empty list")
    items: list[dict[str, Any]] = []
    seen_slugs: set[str] = set()
    seen_orders: set[int] = set()
    for index, raw in enumerate(raw_items):
        if not isinstance(raw, dict):
            raise BuildError(f"{kind} {index} must be an object")
        for field in fields:
            if field not in raw:
                raise BuildError(f"{kind} {index} missing {field}")
        slug = _require_slug(raw["slug"], kind)
        if slug in seen_slugs:
            raise BuildError(f"duplicate {kind} slug {slug!r}")
        seen_slugs.add(slug)
        order = raw["order"]
        if not isinstance(order, int) or isinstance(order, bool) or order < 1 or order in seen_orders:
            raise BuildError(f"{kind} {slug} order must be a unique positive integer")
        seen_orders.add(order)
        if not isinstance(raw["color"], str) or not COLOR_PATTERN.fullmatch(raw["color"]):
            raise BuildError(f"{kind} {slug} color must be a six-digit hex string")
        items.append(dict(raw))
    items.sort(key=lambda item: (int(item["order"]), str(item["slug"])))
    return items


def load_site_data() -> dict[str, Any]:
    categories_doc = load_json(DATA / "categories.json")
    problems_doc = load_json(DATA / "problems.json")
    capabilities_doc = load_json(DATA / "capabilities.json")
    tools_doc = load_json(DATA / "tools.json")
    notes_doc = load_json(DATA / "notes.json")
    start_doc = load_json(DATA / "start_here.json")

    categories = _require_ordered_items(
        categories_doc.get("categories"), REQUIRED_CATEGORY_FIELDS, "category"
    )
    problems = _require_ordered_items(
        problems_doc.get("problems"), REQUIRED_PROBLEM_FIELDS, "problem"
    )
    capabilities_raw = capabilities_doc.get("capabilities")
    if not isinstance(capabilities_raw, list) or not capabilities_raw:
        raise BuildError("capabilities.json must contain a non-empty capabilities list")
    capabilities: list[dict[str, Any]] = []
    seen_capabilities: set[str] = set()
    for index, raw in enumerate(capabilities_raw):
        if not isinstance(raw, dict):
            raise BuildError(f"capability {index} must be an object")
        for field in REQUIRED_CAPABILITY_FIELDS:
            if field not in raw:
                raise BuildError(f"capability {index} missing {field}")
        slug = _require_slug(raw["slug"], "capability")
        if slug in seen_capabilities:
            raise BuildError(f"duplicate capability slug {slug!r}")
        seen_capabilities.add(slug)
        capabilities.append(dict(raw))
    for category in categories:
        for field in ("title", "short", "blurb"):
            if not isinstance(category[field], str) or not category[field].strip():
                raise BuildError(f"category {category['slug']} field {field} must be non-empty")
    for problem in problems:
        for field in ("title", "tab", "blurb"):
            if not isinstance(problem[field], str) or not problem[field].strip():
                raise BuildError(f"problem {problem['slug']} field {field} must be non-empty")
        if not isinstance(problem["signals"], list) or not problem["signals"]:
            raise BuildError(f"problem {problem['slug']} signals must be a non-empty list")
        if not all(isinstance(signal, str) and signal.strip() for signal in problem["signals"]):
            raise BuildError(f"problem {problem['slug']} signals must be non-empty strings")
    for capability in capabilities:
        for field in ("label", "description"):
            if not isinstance(capability[field], str) or not capability[field].strip():
                raise BuildError(f"capability {capability['slug']} field {field} must be non-empty")

    tools_raw = tools_doc.get("tools")
    if not isinstance(tools_raw, list) or not tools_raw:
        raise BuildError("tools.json must contain a non-empty tools list")
    declared_counts = (
        ("tool_count", len(tools_raw)),
        ("category_count", len(categories)),
        ("problem_count", len(problems)),
    )
    for key, actual in declared_counts:
        if key in tools_doc and tools_doc[key] != actual:
            raise BuildError(f"declared {key} {tools_doc[key]!r} does not match actual count {actual}")

    category_slugs = {category["slug"] for category in categories}
    problem_slugs = {problem["slug"] for problem in problems}
    capability_by_slug = {capability["slug"]: capability for capability in capabilities}

    tools: list[dict[str, Any]] = []
    seen_tools: set[str] = set()
    for index, raw in enumerate(tools_raw):
        if not isinstance(raw, dict):
            raise BuildError(f"tool {index} must be an object")
        for field in REQUIRED_TOOL_FIELDS:
            if field not in raw:
                raise BuildError(f"tool {index} missing {field}")
        slug = _require_slug(raw["slug"], "tool")
        if slug in seen_tools:
            raise BuildError(f"duplicate tool slug {slug!r}")
        seen_tools.add(slug)
        if raw["problem"] not in problem_slugs:
            raise BuildError(f"tool {slug} uses unknown problem {raw['problem']!r}")
        if raw["category"] not in category_slugs:
            raise BuildError(f"tool {slug} uses unknown category {raw['category']!r}")
        for field in ("title", "tagline", "language", "quickstart"):
            if not isinstance(raw[field], str) or not raw[field].strip():
                raise BuildError(f"tool {slug} field {field} must be a non-empty string")
        capabilities_list = raw["capabilities"]
        if (
            not isinstance(capabilities_list, list)
            or not capabilities_list
            or len(set(capabilities_list)) != len(capabilities_list)
            or any(item not in capability_by_slug for item in capabilities_list)
        ):
            raise BuildError(f"tool {slug} has invalid capabilities {capabilities_list!r}")
        for field in ("ecosystem", "symptoms"):
            value = raw[field]
            if (
                not isinstance(value, list)
                or not value
                or not all(isinstance(item, str) and item.strip() for item in value)
            ):
                raise BuildError(f"tool {slug} field {field} must be a non-empty list of strings")
        if len(raw["symptoms"]) < 2:
            raise BuildError(f"tool {slug} needs at least two symptoms")
        if not isinstance(raw["context"], list) or not all(
            isinstance(paragraph, str) and paragraph.strip() for paragraph in raw["context"]
        ):
            raise BuildError(f"tool {slug} context must be a list of non-empty strings")
        expected_urls = {
            "repo": f"https://github.com/openbenchwork/{slug}",
            "release": f"https://github.com/openbenchwork/{slug}/releases/tag/v0.1.0",
            "gate": f"https://github.com/openbenchwork/{slug}/blob/v0.1.0/GATE.md",
            "gate_report": f"https://github.com/openbenchwork/{slug}/blob/v0.1.0/reports/gate.json",
        }
        for field, expected in expected_urls.items():
            if raw[field] != expected:
                raise BuildError(f"tool {slug} has unexpected {field} URL {raw[field]!r}")
        tools.append(dict(raw))

    notes_raw = notes_doc.get("notes")
    if not isinstance(notes_raw, list):
        raise BuildError("notes.json must contain a notes list")
    seen_notes: set[str] = set()
    seen_numbers: set[str] = set()
    for index, raw in enumerate(notes_raw):
        if not isinstance(raw, dict):
            raise BuildError(f"note {index} must be an object")
        for field in REQUIRED_NOTE_FIELDS:
            if field not in raw:
                raise BuildError(f"note {index} missing {field}")
        slug = _require_slug(raw["slug"], "note")
        if slug in seen_notes:
            raise BuildError(f"duplicate note slug {slug!r}")
        seen_notes.add(slug)
        if raw["number"] in seen_numbers:
            raise BuildError(f"duplicate note number {raw['number']!r}")
        seen_numbers.add(raw["number"])
        if raw["tool"] not in seen_tools:
            raise BuildError(f"note {slug} refers to unknown tool {raw['tool']!r}")
        matching_tool = next(tool for tool in tools if tool["slug"] == raw["tool"])
        if raw["problem"] != matching_tool["problem"]:
            raise BuildError(f"note {slug} problem does not match its tool")
        for field in ("title", "deck", "reading_time"):
            if not isinstance(raw[field], str) or not raw[field].strip():
                raise BuildError(f"note {slug} field {field} must be a non-empty string")
        figures = raw["figures"]
        if not isinstance(figures, list) or not figures:
            raise BuildError(f"note {slug} needs figures")
        for figure in figures:
            if (
                not isinstance(figure, dict)
                or not isinstance(figure.get("value"), str)
                or not isinstance(figure.get("label"), str)
                or not figure["value"].strip()
                or not figure["label"].strip()
            ):
                raise BuildError(f"note {slug} has an invalid figure")
        sections = raw["sections"]
        if not isinstance(sections, list) or not sections:
            raise BuildError(f"note {slug} needs sections")
        for section in sections:
            if (
                not isinstance(section, dict)
                or not isinstance(section.get("heading"), str)
                or not section["heading"].strip()
                or not isinstance(section.get("paragraphs"), list)
                or not section["paragraphs"]
                or not all(isinstance(p, str) and p.strip() for p in section["paragraphs"])
                or ("code" in section and not isinstance(section["code"], str))
            ):
                raise BuildError(f"note {slug} has an invalid section")
    notes = sorted(notes_raw, key=lambda note: str(note["number"]))

    start_raw = start_doc.get("start_here")
    if not isinstance(start_raw, list) or not start_raw:
        raise BuildError("start_here.json must contain a non-empty start_here list")
    seen_start: set[str] = set()
    start_entries: list[dict[str, str]] = []
    for index, raw in enumerate(start_raw):
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("slug"), str)
            or not isinstance(raw.get("note"), str)
            or not raw["slug"].strip()
            or not raw["note"].strip()
        ):
            raise BuildError(f"start_here entry {index} must contain non-empty slug and note")
        slug = _require_slug(raw["slug"], "start_here entry")
        if slug in seen_start:
            raise BuildError(f"duplicate start_here slug {slug!r}")
        if slug not in seen_tools:
            raise BuildError(f"start_here refers to unknown tool {slug!r}")
        seen_start.add(slug)
        start_entries.append({"slug": slug, "note": raw["note"].strip()})

    category_order = {category["slug"]: index for index, category in enumerate(categories)}
    problem_order = {problem["slug"]: index for index, problem in enumerate(problems)}
    tools.sort(
        key=lambda tool: (
            problem_order[tool["problem"]],
            category_order[tool["category"]],
            str(tool["title"]).lower(),
            str(tool["slug"]),
        )
    )
    tool_by_slug = {tool["slug"]: tool for tool in tools}
    start_here = [
        {"slug": entry["slug"], "note": entry["note"], "tool": tool_by_slug[entry["slug"]]}
        for entry in start_entries
    ]
    return {
        "categories": categories,
        "problems": problems,
        "capabilities": capabilities,
        "tools": tools,
        "notes": notes,
        "start_here": start_here,
        "category_by_slug": {category["slug"]: category for category in categories},
        "problem_by_slug": {problem["slug"]: problem for problem in problems},
        "capability_by_slug": capability_by_slug,
        "tool_by_slug": tool_by_slug,
    }


def _fill(template: str, replacements: dict[str, str]) -> str:
    rendered = template
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    unresolved = TOKEN_PATTERN.findall(rendered)
    if unresolved:
        raise BuildError(f"unresolved template placeholder(s): {', '.join(sorted(set(unresolved)))}")
    return rendered


def _template(name: str) -> str:
    try:
        return (TEMPLATES / name).read_text(encoding="utf-8")
    except OSError as exc:
        raise BuildError(f"cannot read template {name}: {exc}") from exc


def _canonical_path(path: str) -> str:
    return f"{SITE_URL}{path}"


def render_base(
    title: str,
    description: str,
    canonical_path: str,
    content: str,
    footer_problems: str,
    active: str = "",
) -> str:
    base = _template("base.html")
    return _fill(
        base,
        {
            "[[PAGE_TITLE]]": escape(title),
            "[[PAGE_DESCRIPTION]]": escape(description),
            "[[PAGE_URL]]": escape(_canonical_path(canonical_path)),
            "[[ACTIVE_CHECKS]]": ' aria-current="page"' if active == "checks" else "",
            "[[ACTIVE_NOTES]]": ' aria-current="page"' if active == "notes" else "",
            "[[CONTENT]]": content,
            "[[FOOTER_PROBLEMS]]": footer_problems,
        },
    )


def render_footer_problems(data: dict[str, Any]) -> str:
    links = "\n".join(
        f'          <li><a href="/checks/?problem={escape(problem["slug"])}" data-problem="{escape(problem["slug"])}">'
        f'<span class="footer-dot" aria-hidden="true"></span>{escape(problem["title"])}</a></li>'
        for problem in data["problems"]
    )
    return f'<ul class="footer-problem-list">\n{links}\n        </ul>'


def _search_blob(tool: dict[str, Any], data: dict[str, Any]) -> str:
    category = data["category_by_slug"][tool["category"]]
    problem = data["problem_by_slug"][tool["problem"]]
    cap_labels = [data["capability_by_slug"][slug]["label"] for slug in tool["capabilities"]]
    parts = [
        tool["slug"],
        tool["title"],
        tool["tagline"],
        tool["language"],
        category["title"],
        category["short"],
        problem["title"],
        problem["tab"],
        " ".join(cap_labels),
        " ".join(tool["capabilities"]),
        " ".join(tool["ecosystem"]),
        " ".join(tool["symptoms"]),
        " ".join(tool["context"]),
    ]
    return " ".join(parts).lower()


def render_check_card(tool: dict[str, Any], data: dict[str, Any]) -> str:
    category = data["category_by_slug"][tool["category"]]
    problem = data["problem_by_slug"][tool["problem"]]
    cap_labels = [data["capability_by_slug"][slug]["label"] for slug in tool["capabilities"]]
    ecosystem = tool["ecosystem"]
    eco_display = " · ".join(ecosystem[:3])
    if len(ecosystem) > 3:
        eco_display += f" +{len(ecosystem) - 3}"
    url = f"/tools/{tool['slug']}/"
    return (
        f'<article class="tool-card" id="tool-{escape(tool["slug"])}" data-slug="{escape(tool["slug"])}" '
        f'data-problem="{escape(tool["problem"])}" data-category="{escape(tool["category"])}" '
        f'data-capabilities="{escape(" ".join(tool["capabilities"]))}" '
        f'data-search="{escape(_search_blob(tool, data))}">\n'
        f'  <div class="card-top">\n'
        f'    <span class="card-cat" data-category="{escape(tool["category"])}"><span class="cat-dot" aria-hidden="true"></span>{escape(category["short"])}</span>\n'
        f'    <span class="card-caps">{escape(" · ".join(cap_labels))}</span>\n'
        f'  </div>\n'
        f'  <h3 class="card-title"><a href="{url}">{escape(tool["title"])}</a></h3>\n'
        f'  <p class="card-repo"><span class="card-repo-name">{escape(tool["slug"])}</span> <span aria-hidden="true">·</span> {escape(tool["language"])}</p>\n'
        f'  <p class="card-desc">{escape(tool["tagline"])}</p>\n'
        f'  <div class="card-foot">\n'
        f'    <span class="card-eco" data-problem="{escape(problem["slug"])}">{escape(eco_display)}</span>\n'
        f'    <span class="card-open" aria-hidden="true">Open check <span aria-hidden="true">→</span></span>\n'
        f'  </div>\n'
        f'</article>'
    )


def render_problem_tabs(data: dict[str, Any]) -> str:
    counts = {problem["slug"]: 0 for problem in data["problems"]}
    for tool in data["tools"]:
        counts[tool["problem"]] += 1
    chips = [
        f'<button class="chip is-active" type="button" data-problem-filter="all" aria-pressed="true">All checks <span class="chip-count">{len(data["tools"])}</span></button>'
    ]
    for problem in data["problems"]:
        slug = problem["slug"]
        chips.append(
            f'<button class="chip" type="button" data-problem-filter="{escape(slug)}" data-problem="{escape(slug)}" aria-pressed="false">'
            f'<span class="chip-dot" aria-hidden="true"></span>{escape(problem["tab"])} '
            f'<span class="chip-count">{counts[slug]}</span></button>'
        )
    return "\n".join(chips)


def render_distribution(data: dict[str, Any]) -> str:
    counts = {problem["slug"]: 0 for problem in data["problems"]}
    for tool in data["tools"]:
        counts[tool["problem"]] += 1
    total = len(data["tools"])
    segments = []
    for problem in data["problems"]:
        slug = problem["slug"]
        count = counts[slug]
        share = max(1, round(count / total * 100)) if total else 0
        segments.append(
            f'            <a class="distribution-seg" href="/checks/?problem={escape(slug)}" data-problem="{escape(slug)}" '
            f'style="flex: {count} 1 0" title="{escape(problem["title"])}: {plural(count, "check")}" '
            f'aria-label="{escape(problem["title"])}: {plural(count, "check")} ({share}%)"></a>'
        )
    return "\n".join(segments)


def render_select_options(data: dict[str, Any], kind: str) -> str:
    if kind == "subject":
        counts = {category["slug"]: 0 for category in data["categories"]}
        for tool in data["tools"]:
            counts[tool["category"]] += 1
        options = ['                <option value="all">All subject areas</option>']
        for category in data["categories"]:
            slug = category["slug"]
            options.append(
                f'                <option value="{escape(slug)}">{escape(category["title"])} ({counts[slug]})</option>'
            )
        return "\n".join(options)
    options = ['                <option value="all">Any capability</option>']
    for capability in data["capabilities"]:
        options.append(
            f'                <option value="{escape(capability["slug"])}">{escape(capability["label"])}</option>'
        )
    return "\n".join(options)


def render_problem_sections(data: dict[str, Any]) -> str:
    counts = {problem["slug"]: 0 for problem in data["problems"]}
    for tool in data["tools"]:
        counts[tool["problem"]] += 1
    total_problems = len(data["problems"])
    sections: list[str] = []
    for index, problem in enumerate(data["problems"], start=1):
        slug = problem["slug"]
        problem_tools = [tool for tool in data["tools"] if tool["problem"] == slug]
        if not problem_tools:
            raise BuildError(f"problem {slug} has no tools")
        cards = "\n".join(render_check_card(tool, data) for tool in problem_tools)
        sections.append(
            f"""<section class="problem-section" id="problem-{escape(slug)}" data-problem="{escape(slug)}" aria-labelledby="problem-title-{escape(slug)}">
  <header class="problem-head">
    <p class="problem-index">{index:02d} / {total_problems:02d}</p>
    <div class="problem-head-copy">
      <div class="problem-title-row">
        <h2 id="problem-title-{escape(slug)}">{escape(problem['title'])}</h2>
        <span class="problem-count" data-total="{len(problem_tools)}">{plural(len(problem_tools), "check")}</span>
      </div>
      <p>{escape(problem['blurb'])}</p>
    </div>
  </header>
  <div class="tool-grid">
{cards}
  </div>
</section>"""
        )
    return "\n\n".join(sections)


def render_problem_cards(data: dict[str, Any]) -> str:
    counts = {problem["slug"]: 0 for problem in data["problems"]}
    for tool in data["tools"]:
        counts[tool["problem"]] += 1
    cards: list[str] = []
    for index, problem in enumerate(data["problems"], start=1):
        slug = problem["slug"]
        signals = " / ".join(problem["signals"][:3])
        cards.append(
            f"""<a class="problem-card" href="/checks/?problem={escape(slug)}" data-problem="{escape(slug)}">
  <span class="problem-card-top"><span class="problem-card-index">{index:02d}</span><span class="problem-card-arrow" aria-hidden="true">→</span></span>
  <strong class="problem-card-title">{escape(problem['title'])}</strong>
  <span class="problem-card-blurb">{escape(problem['blurb'])}</span>
  <span class="problem-card-foot"><span class="problem-card-count">{plural(counts[slug], "check")}</span><span class="problem-card-signals">{escape(signals)}</span></span>
</a>"""
        )
    cards.append(
        f"""<a class="problem-card problem-card-all" href="/checks/">
  <span class="problem-card-top"><span class="problem-card-index">Index</span><span class="problem-card-arrow" aria-hidden="true">→</span></span>
  <strong class="problem-card-title">All {len(data["tools"])} checks</strong>
  <span class="problem-card-blurb">Search the full catalogue or filter by problem, subject area, capability, library and symptom.</span>
  <span class="problem-card-foot"><span class="problem-card-count">The complete index</span><span class="problem-card-signals">Search · subject · capability</span></span>
</a>"""
    )
    return "\n".join(cards)


def render_note_cards(data: dict[str, Any]) -> str:
    cards: list[str] = []
    for note in data["notes"]:
        problem = data["problem_by_slug"][note["problem"]]
        figure = note["figures"][0]
        cards.append(
            f"""<article class="note-card" data-problem="{escape(note['problem'])}">
  <div class="note-top"><span class="note-num">Field note {escape(note['number'])}</span><span class="note-problem">{escape(problem['title'])}</span></div>
  <h3 class="note-title"><a href="/notes/{escape(note['slug'])}/">{escape(note['title'])}</a></h3>
  <p class="note-deck">{escape(note['deck'])}</p>
  <p class="note-metric"><strong>{escape(figure['value'])}</strong><span>{escape(figure['label'])}</span></p>
  <div class="note-foot"><a href="/notes/{escape(note['slug'])}/">Read field note <span aria-hidden="true">→</span></a><a href="/tools/{escape(note['tool'])}/"><span class="note-tool">{escape(note['tool'])}</span> <span aria-hidden="true">↗</span></a></div>
</article>"""
        )
    return "\n".join(cards)


START_COUNT_WORDS = {
    1: "One",
    2: "Two",
    3: "Three",
    4: "Four",
    5: "Five",
    6: "Six",
    7: "Seven",
    8: "Eight",
    9: "Nine",
    10: "Ten",
}


def render_start_here(data: dict[str, Any]) -> str:
    cards: list[str] = []
    for entry in data["start_here"]:
        tool = entry["tool"]
        problem = data["problem_by_slug"][tool["problem"]]
        cards.append(
            f"""<a class="start-card" href="/tools/{escape(tool["slug"])}/" data-problem="{escape(tool["problem"])}">
  <span class="start-top"><span class="start-problem"><span class="problem-mark" aria-hidden="true"></span>{escape(problem["title"])}</span><span class="start-arrow" aria-hidden="true">→</span></span>
  <strong class="start-title">{escape(tool["title"])}</strong>
  <span class="start-note">{escape(entry["note"])}</span>
  <span class="start-slug">{escape(tool["slug"])}</span>
</a>"""
        )
    return "\n".join(cards)


def start_here_title(data: dict[str, Any]) -> str:
    count = len(data["start_here"])
    number = START_COUNT_WORDS.get(count, str(count))
    return f"{number} checks worth trying first."


def _home_body(data: dict[str, Any]) -> str:
    template = _template("home.html")
    return _fill(
        template,
        {
            "[[START_HERE_HTML]]": render_start_here(data),
            "[[START_TITLE]]": escape(start_here_title(data)),
            "[[NOTE_CARDS_HTML]]": render_note_cards(data),
            "[[PROBLEM_CARDS_HTML]]": render_problem_cards(data),
            "[[TOOL_COUNT]]": str(len(data["tools"])),
        },
    )


def _checks_body(data: dict[str, Any]) -> str:
    template = _template("checks.html")
    return _fill(
        template,
        {
            "[[TOOL_COUNT]]": str(len(data["tools"])),
            "[[PROBLEM_COUNT]]": str(len(data["problems"])),
            "[[CATEGORY_COUNT]]": str(len(data["categories"])),
            "[[DISTRIBUTION_HTML]]": render_distribution(data),
            "[[SUBJECT_OPTIONS_HTML]]": render_select_options(data, "subject"),
            "[[CAPABILITY_OPTIONS_HTML]]": render_select_options(data, "capability"),
            "[[PROBLEM_TABS_HTML]]": render_problem_tabs(data),
            "[[CHECK_SECTIONS_HTML]]": render_problem_sections(data),
        },
    )


def _nearby_tools(tool: dict[str, Any], data: dict[str, Any]) -> list[dict[str, Any]]:
    """Rank nearby checks deterministically by problem, shared stack, subject and capabilities."""

    tool_ecosystem = set(tool["ecosystem"])
    tool_capabilities = set(tool["capabilities"])

    def rank(item: dict[str, Any]) -> tuple[int, int, int, int, str]:
        shared_ecosystem = len(tool_ecosystem & set(item["ecosystem"]))
        shared_capabilities = len(tool_capabilities & set(item["capabilities"]))
        return (
            0 if item["problem"] == tool["problem"] else 1,
            -shared_ecosystem,
            0 if item["category"] == tool["category"] else 1,
            -shared_capabilities,
            str(item["slug"]),
        )

    candidates = [item for item in data["tools"] if item["slug"] != tool["slug"]]
    return sorted(candidates, key=rank)[:3]


def _tool_body(tool: dict[str, Any], data: dict[str, Any]) -> str:
    template = _template("tool.html")
    problem = data["problem_by_slug"][tool["problem"]]
    category = data["category_by_slug"][tool["category"]]
    cap_labels = [data["capability_by_slug"][slug]["label"] for slug in tool["capabilities"]]
    cap_tags = "\n".join(
        f'            <span class="tag tag-cap">{escape(label)}</span>' for label in cap_labels
    )
    eco_tags = "\n".join(
        f'            <span class="tag">{escape(item)}</span>' for item in tool["ecosystem"]
    )
    symptoms = "\n".join(
        f'                <li>{escape(symptom)}</li>' for symptom in tool["symptoms"]
    )
    if tool["context"]:
        context_html = "\n".join(
            f'                <p>{escape(paragraph)}</p>' for paragraph in tool["context"]
        )
    else:
        context_html = f'                <p>{escape(tool["tagline"])}.</p>'

    nearby = _nearby_tools(tool, data)
    nearby_html = "\n".join(
        f'                <li><a href="/tools/{escape(item["slug"])}/"><span class="nearby-title">{escape(item["title"])}</span><span class="nearby-repo">{escape(item["slug"])}</span></a></li>'
        for item in nearby
    )
    note_link_html = "\n            ".join(
        f'<a class="text-link" href="/notes/{escape(note["slug"])}/">Read the field note <span aria-hidden="true">→</span></a>'
        for note in data["notes"]
        if note["tool"] == tool["slug"]
    )
    return _fill(
        template,
        {
            "[[TOOL_PROBLEM]]": escape(tool["problem"]),
            "[[PROBLEM_TITLE]]": escape(problem["title"]),
            "[[CATEGORY_TITLE]]": escape(category["title"]),
            "[[CATEGORY_SLUG]]": escape(tool["category"]),
            "[[TOOL_TITLE]]": escape(tool["title"]),
            "[[TOOL_TAGLINE]]": escape(tool["tagline"]),
            "[[CAPABILITY_TAGS_HTML]]": cap_tags,
            "[[ECOSYSTEM_TAGS_HTML]]": eco_tags,
            "[[REPO_URL]]": escape(tool["repo"]),
            "[[README_URL]]": escape(f"{tool['repo']}/blob/v0.1.0/README.md"),
            "[[NOTE_LINK_HTML]]": note_link_html,
            "[[TOOL_REPO_NAME]]": escape(tool["slug"]),
            "[[LANGUAGE]]": escape(tool["language"]),
            "[[SYMPTOMS_HTML]]": symptoms,
            "[[CONTEXT_HTML]]": context_html,
            "[[QUICKSTART]]": escape(tool["quickstart"]),
            "[[GATE_URL]]": escape(tool["gate"]),
            "[[REPORT_URL]]": escape(tool["gate_report"]),
            "[[RELEASE_URL]]": escape(tool["release"]),
            "[[CAPABILITY_LABELS]]": escape(", ".join(cap_labels)),
            "[[ECOSYSTEM_LABELS]]": escape(" · ".join(tool["ecosystem"])),
            "[[NEARBY_HTML]]": nearby_html,
        },
    )


def _notes_index_body(data: dict[str, Any]) -> str:
    return _fill(_template("notes_index.html"), {"[[NOTE_CARDS_HTML]]": render_note_cards(data)})


def _note_body(note: dict[str, Any], data: dict[str, Any]) -> str:
    template = _template("note.html")
    problem = data["problem_by_slug"][note["problem"]]
    tool = data["tool_by_slug"][note["tool"]]
    figure_html = "\n".join(
        f'          <div><dt>{escape(figure["label"])}</dt><dd>{escape(figure["value"])}</dd></div>'
        for figure in note["figures"]
    )
    section_parts: list[str] = []
    for section in note["sections"]:
        paragraphs = "\n".join(f"            <p>{escape(paragraph)}</p>" for paragraph in section["paragraphs"])
        code = ""
        if section.get("code"):
            code = f'\n            <pre class="note-code"><code>{escape(section["code"])}</code></pre>'
        section_parts.append(
            f'          <section class="note-section">\n'
            f'            <h2>{escape(section["heading"])}</h2>\n'
            f'{paragraphs}{code}\n'
            f'          </section>'
        )
    notes = data["notes"]
    note_index = next(index for index, item in enumerate(notes) if item["slug"] == note["slug"])
    pager_parts: list[str] = []
    if note_index > 0:
        previous = notes[note_index - 1]
        pager_parts.append(
            f'          <a class="pager-prev" href="/notes/{escape(previous["slug"])}/"><span>Previous note</span><strong>{escape(previous["title"])}</strong></a>'
        )
    if note_index + 1 < len(notes):
        following = notes[note_index + 1]
        pager_parts.append(
            f'          <a class="pager-next" href="/notes/{escape(following["slug"])}/"><span>Next note</span><strong>{escape(following["title"])}</strong></a>'
        )
    pager_parts.append('          <a class="pager-all" href="/notes/">All field notes <span aria-hidden="true">→</span></a>')
    return _fill(
        template,
        {
            "[[NOTE_PROBLEM]]": escape(note["problem"]),
            "[[PROBLEM_TITLE]]": escape(problem["title"]),
            "[[NOTE_NUMBER]]": escape(note["number"]),
            "[[NOTE_READING_TIME]]": escape(note["reading_time"]),
            "[[NOTE_TITLE]]": escape(note["title"]),
            "[[NOTE_DECK]]": escape(note["deck"]),
            "[[NOTE_FIGURES_HTML]]": figure_html,
            "[[NOTE_SECTIONS_HTML]]": "\n".join(section_parts),
            "[[TOOL_SLUG]]": escape(tool["slug"]),
            "[[TOOL_TITLE]]": escape(tool["title"]),
            "[[TOOL_TAGLINE]]": escape(tool["tagline"]),
            "[[NOTE_PAGER_HTML]]": "\n".join(pager_parts),
        },
    )


def _method_body() -> str:
    return _template("method.html")


def _notfound_body() -> str:
    return _template("404.html")


def render_all_pages(data: dict[str, Any] | None = None) -> dict[str, str]:
    if data is None:
        data = load_site_data()
    footer = render_footer_problems(data)
    tool_count = len(data["tools"])
    pages: dict[str, str] = {}

    pages["index.html"] = render_base(
        "openbenchwork — Find the failures your ML stack won't report",
        "Open-source checks for the quiet failures of machine-learning systems: silent data loss, broken upgrades, missing retrieval results, stale caches and model bugs that pass every test.",
        "/",
        _home_body(data),
        footer,
    )
    pages["checks/index.html"] = render_base(
        f"All checks — openbenchwork",
        f"Browse and search {tool_count} open-source checks by problem, subject area, capability, library or symptom.",
        "/checks/",
        _checks_body(data),
        footer,
        active="checks",
    )
    for tool in data["tools"]:
        slug = tool["slug"]
        pages[f"tools/{slug}/index.html"] = render_base(
            f"{tool['title']} — {slug} — openbenchwork",
            f"{tool['tagline'].rstrip('.')}.",
            f"/tools/{slug}/",
            _tool_body(tool, data),
            footer,
            active="checks",
        )
    pages["notes/index.html"] = render_base(
        "Field notes — openbenchwork",
        "Short reports on quiet failures in machine learning: what happened in a controlled reproduction, why it is easy to miss, and the check that makes it visible.",
        "/notes/",
        _notes_index_body(data),
        footer,
        active="notes",
    )
    for note in data["notes"]:
        slug = note["slug"]
        pages[f"notes/{slug}/index.html"] = render_base(
            f"{note['title']} — Field note {note['number']} — openbenchwork",
            note["deck"],
            f"/notes/{slug}/",
            _note_body(note, data),
            footer,
            active="notes",
        )
    pages["method/index.html"] = render_base(
        "How checks are verified — openbenchwork",
        "The verification standard behind Open Benchwork: pre-registered criteria, checked-in reports, and public evidence for every released check.",
        "/method/",
        _method_body(),
        footer,
    )
    pages["404.html"] = render_base(
        "Page not found — openbenchwork",
        "That page is not in the Open Benchwork catalogue.",
        "/404.html",
        _notfound_body(),
        footer,
    )

    urls = [f"{SITE_URL}/", f"{SITE_URL}/checks/", f"{SITE_URL}/notes/", f"{SITE_URL}/method/"]
    urls.extend(f"{SITE_URL}/notes/{escape(note['slug'])}/" for note in data["notes"])
    urls.extend(f"{SITE_URL}/tools/{escape(tool['slug'])}/" for tool in data["tools"])
    pages["sitemap.xml"] = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(f"  <url><loc>{url}</loc></url>" for url in urls)
        + "\n</urlset>\n"
    )
    pages["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n"
    return pages


def _static_files() -> list[tuple[Path, Path]]:
    files: list[tuple[Path, Path]] = []
    for folder in ("assets", "data"):
        source_dir = ROOT / folder
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                files.append((path, path.relative_to(ROOT)))
    return files


def build() -> int:
    pages = render_all_pages()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    for relative, content in pages.items():
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    for source, relative in _static_files():
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return len(pages)


def check() -> list[str]:
    errors: list[str] = []
    pages = render_all_pages()
    expected = set(pages)
    static_files = {relative.as_posix(): source for source, relative in _static_files()}
    expected.update(static_files)
    for relative, content in pages.items():
        target = OUT / relative
        if not target.is_file():
            errors.append(f"_site/{relative} missing; run `python3 build.py`")
        elif target.read_text(encoding="utf-8") != content:
            errors.append(f"_site/{relative} is stale; run `python3 build.py`")
    for relative, source in static_files.items():
        target = OUT / relative
        if not target.is_file():
            errors.append(f"_site/{relative} missing; run `python3 build.py`")
        elif target.read_bytes() != source.read_bytes():
            errors.append(f"_site/{relative} differs from source; run `python3 build.py`")
    if OUT.exists():
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                relative = path.relative_to(OUT).as_posix()
                if relative not in expected:
                    errors.append(f"_site/{relative} is not generated by the current source")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify _site is fresh")
    args = parser.parse_args(argv)
    try:
        if args.check:
            errors = check()
            if errors:
                for error in errors:
                    print(f"build check: {error}", file=sys.stderr)
                return 1
            print("site build is fresh")
            return 0
        count = build()
        print(f"built {count} pages into _site/")
        return 0
    except BuildError as exc:
        print(f"build error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
