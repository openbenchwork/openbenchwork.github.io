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

REQUIRED_TOOL_FIELDS = ("slug", "tagline", "category", "language", "repo", "release", "gate")
REQUIRED_CATEGORY_FIELDS = ("slug", "order", "title", "short", "blurb", "color")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
COLOR_PATTERN = re.compile(r"^#[0-9a-fA-F]{6}$")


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


def load_catalogue() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    categories_doc = load_json(DATA / "categories.json")
    tools_doc = load_json(DATA / "tools.json")
    categories_raw = categories_doc.get("categories")
    tools_raw = tools_doc.get("tools")
    if not isinstance(categories_raw, list) or not isinstance(tools_raw, list):
        raise BuildError("categories.json and tools.json must contain lists")

    for doc, key, actual in (
        (categories_doc, "category_count", len(categories_raw)),
        (tools_doc, "tool_count", len(tools_raw)),
        (tools_doc, "category_count", len(categories_raw)),
    ):
        if key in doc and doc[key] != actual:
            raise BuildError(f"declared {key} {doc[key]!r} does not match actual count {actual}")

    categories: list[dict[str, Any]] = []
    seen_categories: set[str] = set()
    seen_orders: set[int] = set()
    for index, raw in enumerate(categories_raw):
        if not isinstance(raw, dict):
            raise BuildError(f"category {index} must be an object")
        for field in REQUIRED_CATEGORY_FIELDS:
            if field not in raw:
                raise BuildError(f"category {index} missing {field}")
        slug = raw["slug"]
        if not isinstance(slug, str) or not SLUG_PATTERN.fullmatch(slug) or slug in seen_categories:
            raise BuildError(f"invalid or duplicate category slug {slug!r}")
        for field in ("title", "short", "blurb"):
            if not isinstance(raw[field], str) or not raw[field].strip():
                raise BuildError(f"category {slug} field {field} must be a non-empty string")
        if (
            not isinstance(raw["order"], int)
            or isinstance(raw["order"], bool)
            or raw["order"] < 1
            or raw["order"] in seen_orders
        ):
            raise BuildError(f"category {slug} order must be a unique positive integer")
        if not isinstance(raw["color"], str) or not COLOR_PATTERN.fullmatch(raw["color"]):
            raise BuildError(f"category {slug} color must be a six-digit hex string")
        seen_categories.add(slug)
        seen_orders.add(raw["order"])
        categories.append(dict(raw))
    categories.sort(key=lambda item: (int(item["order"]), str(item["slug"])))

    tools: list[dict[str, Any]] = []
    seen_tools: set[str] = set()
    for index, raw in enumerate(tools_raw):
        if not isinstance(raw, dict):
            raise BuildError(f"tool {index} must be an object")
        for field in REQUIRED_TOOL_FIELDS:
            if field not in raw:
                raise BuildError(f"tool {index} missing {field}")
        slug = raw["slug"]
        if not isinstance(slug, str) or not SLUG_PATTERN.fullmatch(slug) or slug in seen_tools:
            raise BuildError(f"invalid or duplicate tool slug {slug!r}")
        if raw["category"] not in seen_categories:
            raise BuildError(f"tool {slug} uses unknown category {raw['category']!r}")
        for field in ("tagline", "language"):
            if not isinstance(raw[field], str) or not raw[field].strip():
                raise BuildError(f"tool {slug} field {field} must be a non-empty string")
        expected_urls = {
            "repo": f"https://github.com/openbenchwork/{slug}",
            "release": f"https://github.com/openbenchwork/{slug}/releases/tag/v0.1.0",
            "gate": f"https://github.com/openbenchwork/{slug}/blob/v0.1.0/GATE.md",
        }
        for field, expected in expected_urls.items():
            if raw[field] != expected:
                raise BuildError(f"tool {slug} has unexpected {field} URL {raw[field]!r}")
        seen_tools.add(slug)
        tools.append(dict(raw))

    category_order = {c["slug"]: i for i, c in enumerate(categories)}
    tools.sort(key=lambda item: (category_order[item["category"]], str(item["slug"])))
    return categories, tools


def _escape(value: Any) -> str:
    return html.escape(str(value), quote=True)


def render_cards(
    tools: list[dict[str, Any]], category: dict[str, Any], start_index: int
) -> str:
    cards: list[str] = []
    for offset, tool in enumerate(tools):
        number = start_index + offset
        search_blob = " ".join(
            [
                str(tool["slug"]),
                str(tool["tagline"]),
                str(category["title"]),
                str(category["short"]),
                str(tool["language"]),
            ]
        ).lower()
        cards.append(
            f"""<article class="tool-card" id="tool-{_escape(tool['slug'])}" data-category="{_escape(tool['category'])}" data-slug="{_escape(tool['slug'])}" data-search="{_escape(search_blob)}">
  <div class="card-top">
    <span class="card-index" aria-hidden="true">{number:03d}</span>
    <span class="card-cat"><span class="cat-dot" aria-hidden="true"></span>{_escape(category['short'])}</span>
    <span class="gate-badge">Gate passed</span>
  </div>
  <h3 class="card-title"><a href="{_escape(tool['repo'])}" target="_blank" rel="noopener">{_escape(tool['slug'])}</a></h3>
  <p class="card-desc">{_escape(tool['tagline'])}</p>
  <div class="card-foot">
    <div class="card-meta">
      <span class="meta-pill">{_escape(tool['language'])}</span>
      <span class="meta-pill">v0.1.0</span>
    </div>
    <div class="card-links">
      <a href="{_escape(tool['repo'])}" target="_blank" rel="noopener">Code <span aria-hidden="true">↗</span></a>
      <a href="{_escape(tool['release'])}" target="_blank" rel="noopener">Release <span aria-hidden="true">↗</span></a>
      <a href="{_escape(tool['gate'])}" target="_blank" rel="noopener">Gate <span aria-hidden="true">↗</span></a>
    </div>
  </div>
</article>""",
        )
    return "\n".join(cards)


def render_chips(categories: list[dict[str, Any]], tools: list[dict[str, Any]]) -> str:
    by_cat: dict[str, int] = {c["slug"]: 0 for c in categories}
    for tool in tools:
        by_cat[tool["category"]] += 1
    chips = [
        f'<button class="chip is-active" type="button" data-filter="all" aria-pressed="true">All <span class="chip-count">{len(tools)}</span></button>'
    ]
    for category in categories:
        slug = category["slug"]
        chips.append(
            f'<button class="chip" type="button" data-filter="{_escape(slug)}" data-category="{_escape(slug)}" aria-pressed="false">'
            f'<span class="chip-dot" aria-hidden="true"></span>{_escape(category["short"])} '
            f'<span class="chip-count">{by_cat[slug]}</span></button>'
        )
    return "\n".join(chips)


def render_atlas(categories: list[dict[str, Any]], tools: list[dict[str, Any]]) -> str:
    columns: list[str] = []
    for index, category in enumerate(categories, start=1):
        slug = category["slug"]
        cat_tools = sorted(
            (tool for tool in tools if tool["category"] == slug),
            key=lambda tool: str(tool["slug"]),
        )
        if not cat_tools:
            raise BuildError(f"category {slug} has no tools")
        dots = "\n".join(
            f'        <span class="atlas-dot" data-tooltip="{_escape(tool["slug"])}"></span>'
            for tool in cat_tools
        )
        columns.append(
            f"""    <div class="atlas-col" data-category="{_escape(slug)}">
      <a class="atlas-col-head" href="#cat-{_escape(slug)}" aria-label="{_escape(category['title'])} — {len(cat_tools)} tools">
        <span class="atlas-col-meta"><span>{index:02d}</span><span>{len(cat_tools)}</span></span>
        <span class="atlas-col-name">{_escape(category['short'])}</span>
      </a>
      <div class="atlas-dots" aria-hidden="true">
{dots}
      </div>
    </div>"""
        )
    return "\n".join(columns)


def render_footer_categories(categories: list[dict[str, Any]]) -> str:
    links = "\n".join(
        f'          <li><a href="#cat-{_escape(category["slug"])}" data-category="{_escape(category["slug"])}">'
        f'<span class="footer-dot" aria-hidden="true"></span>{_escape(category["short"])}</a></li>'
        for category in categories
    )
    return f'<ul class="footer-cat-list">\n{links}\n        </ul>'


def render_sections(categories: list[dict[str, Any]], tools: list[dict[str, Any]]) -> str:
    sections: list[str] = []
    next_index = 1
    for index, category in enumerate(categories, start=1):
        slug = category["slug"]
        cat_tools = [t for t in tools if t["category"] == slug]
        if not cat_tools:
            raise BuildError(f"category {slug} has no tools")
        cards = render_cards(cat_tools, category, next_index)
        next_index += len(cat_tools)
        count_label = "tool" if len(cat_tools) == 1 else "tools"
        sections.append(
            f"""<section class="category-section" id="cat-{_escape(slug)}" data-category="{_escape(slug)}" aria-labelledby="cat-title-{_escape(slug)}">
  <header class="category-head">
    <span class="cat-num" aria-hidden="true">{index:02d}</span>
    <div class="cat-copy">
      <div class="cat-title-row">
        <h2 id="cat-title-{_escape(slug)}">{_escape(category['title'])}</h2>
        <span class="cat-count">{len(cat_tools)} {count_label}</span>
      </div>
      <p>{_escape(category['blurb'])}</p>
    </div>
  </header>
  <div class="tool-grid">
{cards}
  </div>
</section>"""
        )
    return "\n\n".join(sections)


def render_index() -> str:
    categories, tools = load_catalogue()
    template = (TEMPLATES / "index.html").read_text(encoding="utf-8")
    replacements = {
        "__TOOL_COUNT__": str(len(tools)),
        "__CATEGORY_COUNT__": str(len(categories)),
        "[[ATLAS_HTML]]": render_atlas(categories, tools),
        "[[CHIPS_HTML]]": render_chips(categories, tools),
        "[[SECTIONS_HTML]]": render_sections(categories, tools),
        "[[FOOTER_CATS_HTML]]": render_footer_categories(categories),
    }
    rendered = template
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    if "[[" in rendered or "__TOOL_COUNT__" in rendered or "__CATEGORY_COUNT__" in rendered:
        raise BuildError("unresolved template placeholder")
    return rendered


def _static_files() -> list[tuple[Path, Path]]:
    files: list[tuple[Path, Path]] = []
    for folder in ("assets", "data"):
        source_dir = ROOT / folder
        for path in sorted(source_dir.rglob("*")):
            if path.is_file():
                rel = path.relative_to(ROOT)
                files.append((path, rel))
    return files


def build() -> int:
    rendered = render_index()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(rendered, encoding="utf-8")
    for source, rel in _static_files():
        target = OUT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return len(rendered)


def check() -> list[str]:
    errors: list[str] = []
    rendered = render_index()
    index_path = OUT / "index.html"
    if not index_path.is_file():
        errors.append("_site/index.html missing; run `python3 build.py`")
    elif index_path.read_text(encoding="utf-8") != rendered:
        errors.append("_site/index.html is stale; run `python3 build.py`")
    for source, rel in _static_files():
        target = OUT / rel
        if not target.is_file():
            errors.append(f"_site/{rel.as_posix()} missing")
        elif target.read_bytes() != source.read_bytes():
            errors.append(f"_site/{rel.as_posix()} differs from source")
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
        size = build()
        print(f"built _site/index.html ({size} bytes)")
        return 0
    except BuildError as exc:
        print(f"build error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
