"""Tests for the openbenchwork static site."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build  # noqa: E402

EXPECTED_FONT_FILES = {
    "assets/fonts/OFL-IBMPlexMono.txt",
    "assets/fonts/OFL-Newsreader.txt",
    "assets/fonts/OFL-PublicSans.txt",
    "assets/fonts/ibm-plex-mono-400-latin.woff2",
    "assets/fonts/ibm-plex-mono-500-latin.woff2",
    "assets/fonts/ibm-plex-mono-600-latin.woff2",
    "assets/fonts/newsreader-italic-latin.woff2",
    "assets/fonts/newsreader-latin.woff2",
    "assets/fonts/public-sans-latin.woff2",
}


class SiteParser(HTMLParser):
    """Collect structural hooks, links and controls from a generated page."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.articles: list[dict[str, str]] = []
        self.sections: list[dict[str, str]] = []
        self.anchors: list[dict[str, object]] = []
        self.buttons: list[dict[str, object]] = []
        self.options: list[dict[str, object]] = []
        self.inputs: list[dict[str, str]] = []
        self.selects: list[dict[str, str]] = []
        self.forms: list[dict[str, str]] = []
        self.meta: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.scripts: list[dict[str, str]] = []
        self.tags: set[str] = set()
        self._anchor_stack: list[dict[str, object]] = []
        self._button_stack: list[dict[str, object]] = []
        self._option_stack: list[dict[str, object]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.add(tag)
        values = {key: value or "" for key, value in attrs}
        classes = values.get("class", "").split()
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "article" and "tool-card" in classes:
            self.articles.append(values)
        elif tag == "section" and "problem-section" in classes:
            self.sections.append(values)
        elif tag == "a":
            record: dict[str, object] = {"attrs": values, "text": []}
            self.anchors.append(record)
            self._anchor_stack.append(record)
        elif tag == "button":
            record = {"attrs": values, "text": []}
            self.buttons.append(record)
            self._button_stack.append(record)
        elif tag == "option":
            record = {"attrs": values, "text": []}
            self.options.append(record)
            self._option_stack.append(record)
        elif tag == "input":
            self.inputs.append(values)
        elif tag == "select":
            self.selects.append(values)
        elif tag == "form":
            self.forms.append(values)
        elif tag == "meta":
            key = values.get("property") or values.get("name")
            if key:
                self.meta[key] = values.get("content", "")
        elif tag == "link":
            self.links.append(values)
        elif tag == "script":
            self.scripts.append(values)

    def handle_data(self, data: str) -> None:
        for stack in (self._anchor_stack, self._button_stack, self._option_stack):
            if stack:
                text = stack[-1]["text"]
                assert isinstance(text, list)
                text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._anchor_stack:
            self._finish(self._anchor_stack.pop())
        elif tag == "button" and self._button_stack:
            self._finish(self._button_stack.pop())
        elif tag == "option" and self._option_stack:
            self._finish(self._option_stack.pop())

    @staticmethod
    def _finish(record: dict[str, object]) -> None:
        text = record["text"]
        assert isinstance(text, list)
        record["text"] = re.sub(r"\s+", " ", "".join(text)).strip()


def parse_html(markup: str) -> SiteParser:
    parser = SiteParser()
    parser.feed(markup)
    return parser


def canonical_url(parser: SiteParser) -> str | None:
    for link in parser.links:
        if link.get("rel") == "canonical":
            return link.get("href")
    return None


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = build.load_site_data()
        cls.raw_tools = json.loads((ROOT / "data/tools.json").read_text(encoding="utf-8"))
        cls.raw_notes = json.loads((ROOT / "data/notes.json").read_text(encoding="utf-8"))["notes"]

    def test_declared_counts_match_data(self) -> None:
        self.assertEqual(self.raw_tools["tool_count"], len(self.data["tools"]))
        self.assertEqual(self.raw_tools["category_count"], len(self.data["categories"]))
        self.assertEqual(self.raw_tools["problem_count"], len(self.data["problems"]))
        self.assertGreater(len(self.data["tools"]), 0)
        self.assertGreaterEqual(len(self.data["notes"]), 3)

    def test_taxonomies_are_valid_and_ordered(self) -> None:
        for key, singular in (("categories", "category"), ("problems", "problem")):
            items = self.data[key]
            self.assertEqual([item["order"] for item in items], list(range(1, len(items) + 1)))
            slugs = [item["slug"] for item in items]
            self.assertEqual(len(slugs), len(set(slugs)))
            self.assertTrue(all(build.SLUG_PATTERN.fullmatch(slug) for slug in slugs))
        self.assertEqual(len({p["color"] for p in self.data["problems"]}), len(self.data["problems"]))
        self.assertEqual(len({c["color"] for c in self.data["categories"]}), len(self.data["categories"]))
        caps = [c["slug"] for c in self.data["capabilities"]]
        self.assertEqual(len(caps), len(set(caps)))

    def test_every_problem_and_category_is_used(self) -> None:
        problem_counts = Counter(tool["problem"] for tool in self.data["tools"])
        category_counts = Counter(tool["category"] for tool in self.data["tools"])
        self.assertEqual(set(problem_counts), {p["slug"] for p in self.data["problems"]})
        self.assertEqual(set(category_counts), {c["slug"] for c in self.data["categories"]})
        self.assertTrue(all(count > 0 for count in problem_counts.values()))
        self.assertTrue(all(count > 0 for count in category_counts.values()))

    def test_every_tool_has_rich_valid_metadata(self) -> None:
        for tool in self.data["tools"]:
            slug = tool["slug"]
            with self.subTest(slug=slug):
                self.assertRegex(slug, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                self.assertTrue(tool["title"].strip())
                self.assertTrue(tool["tagline"].strip())
                self.assertTrue(tool["quickstart"].strip())
                self.assertIn(tool["language"], {"Python", "JavaScript", "Go"})
                self.assertNotRegex(tool["quickstart"], r"(^|\n)\s*(from|import|assert)\s")
                self.assertNotIn("[--", tool["quickstart"])
                self.assertNotIn("…", tool["quickstart"])
                self.assertGreaterEqual(len(tool["symptoms"]), 2)
                self.assertGreaterEqual(len(tool["ecosystem"]), 1)
                self.assertGreaterEqual(len(tool["capabilities"]), 1)
                self.assertTrue(all(cap in self.data["capability_by_slug"] for cap in tool["capabilities"]))
                self.assertEqual(len(set(tool["ecosystem"])), len(tool["ecosystem"]))
                repo = f"https://github.com/openbenchwork/{slug}"
                self.assertEqual(tool["repo"], repo)
                self.assertEqual(tool["release"], f"{repo}/releases/tag/v0.1.0")
                self.assertEqual(tool["gate"], f"{repo}/blob/v0.1.0/GATE.md")
                self.assertEqual(tool["gate_report"], f"{repo}/blob/v0.1.0/reports/gate.json")

    def test_visible_copy_is_complete(self) -> None:
        for tool in self.data["tools"]:
            with self.subTest(slug=tool["slug"]):
                self.assertTrue(tool["context"])
                for index, paragraph in enumerate(tool["context"]):
                    text = paragraph.strip()
                    self.assertFalse(text.endswith(("…", "...")), index)
                    if index == len(tool["context"]) - 1:
                        self.assertFalse(text.endswith(":"), index)

    def test_tools_are_sorted_by_problem_then_subject(self) -> None:
        problem_order = {p["slug"]: i for i, p in enumerate(self.data["problems"])}
        category_order = {c["slug"]: i for i, c in enumerate(self.data["categories"])}
        keys = [
            (
                problem_order[tool["problem"]],
                category_order[tool["category"]],
                str(tool["title"]).lower(),
                str(tool["slug"]),
            )
            for tool in self.data["tools"]
        ]
        self.assertEqual(keys, sorted(keys))

    def test_start_here_curation_is_valid(self) -> None:
        entries = self.data["start_here"]
        self.assertEqual(len(entries), 6)
        slugs = [entry["slug"] for entry in entries]
        self.assertEqual(len(set(slugs)), len(slugs))
        for entry in entries:
            self.assertIn(entry["slug"], self.data["tool_by_slug"])
            self.assertEqual(entry["tool"]["slug"], entry["slug"])
            self.assertTrue(entry["note"].strip())
        self.assertEqual(len({entry["tool"]["problem"] for entry in entries}), len(entries))

    def test_notes_are_valid_and_point_at_real_tools(self) -> None:
        for note in self.raw_notes:
            slug = note["slug"]
            with self.subTest(note=slug):
                self.assertRegex(slug, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                tool = self.data["tool_by_slug"][note["tool"]]
                self.assertEqual(note["problem"], tool["problem"])
                self.assertTrue(note["figures"])
                self.assertTrue(note["sections"])
                self.assertTrue(all(section["paragraphs"] for section in note["sections"]))
        self.assertEqual(len(self.raw_notes), len({n["slug"] for n in self.raw_notes}))
        self.assertEqual(len(self.raw_notes), len({n["number"] for n in self.raw_notes}))


class GeneratedSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = build.load_site_data()
        cls.pages = build.render_all_pages(cls.data)
        cls.home = cls.pages["index.html"]
        cls.checks = cls.pages["checks/index.html"]
        cls.tool_count = len(cls.data["tools"])
        cls.problem_count = len(cls.data["problems"])
        cls.category_count = len(cls.data["categories"])
        cls.home_parser = parse_html(cls.home)
        cls.checks_parser = parse_html(cls.checks)

    def test_expected_routes_are_generated(self) -> None:
        expected = {
            "index.html",
            "checks/index.html",
            "notes/index.html",
            "method/index.html",
            "404.html",
            "robots.txt",
            "sitemap.xml",
        }
        expected.update(f"tools/{tool['slug']}/index.html" for tool in self.data["tools"])
        expected.update(f"notes/{note['slug']}/index.html" for note in self.data["notes"])
        self.assertEqual(set(self.pages), expected)
        for path, content in self.pages.items():
            if path.endswith(".html"):
                with self.subTest(path=path):
                    self.assertTrue(content.startswith("<!doctype html>"))
                    self.assertIn('<html lang="en">', content)
                    self.assertNotRegex(content, r"\[\[[A-Z0-9_]+\]\]")
                    self.assertNotIn("__TOOL_COUNT__", content)
                    self.assertNotIn("__CATEGORY_COUNT__", content)

    def test_homepage_is_problem_led_and_search_first(self) -> None:
        self.assertIn("Find the failures your ML stack", self.home)
        self.assertIn('action="/checks/" method="get"', self.home)
        hero_inputs = [item for item in self.home_parser.inputs if item.get("id") == "hero-q"]
        self.assertEqual(len(hero_inputs), 1)
        self.assertEqual(hero_inputs[0].get("name"), "q")
        self.assertIn("Search checks", self.home)
        self.assertNotIn("GATE.md", self.home)
        self.assertNotIn("Gate passed", self.home)
        self.assertNotIn("gate-passed", self.home.lower())
        self.assertNotRegex(
            self.home,
            r"(?i)(gate passed|gate-passed|automated gate|pre-registered|preregistered)",
        )
        self.assertIn(
            "https://github.com/openbenchwork/openbenchwork.github.io/blob/main/LICENSE",
            self.home,
        )
        self.assertNotIn("collatecast/blob/v0.1.0/LICENSE", self.home)

    def test_homepage_start_here_curation(self) -> None:
        self.assertIn('id="start-here"', self.home)
        self.assertIn("Start here", self.home)
        self.assertIn(build.escape(build.start_here_title(self.data)), self.home)
        start_links = [
            anchor
            for anchor in self.home_parser.anchors
            if "start-card" in str(anchor["attrs"].get("class", "")).split()
        ]
        self.assertEqual(
            [anchor["attrs"].get("href") for anchor in start_links],
            [f"/tools/{entry['slug']}/" for entry in self.data["start_here"]],
        )
        for entry in self.data["start_here"]:
            self.assertIn(build.escape(entry["tool"]["title"]), self.home)
            self.assertIn(build.escape(entry["note"]), self.home)

    def test_homepage_links_every_problem_and_note(self) -> None:
        hrefs = [str(anchor["attrs"].get("href", "")) for anchor in self.home_parser.anchors]
        for problem in self.data["problems"]:
            self.assertIn(f"/checks/?problem={problem['slug']}", hrefs)
            self.assertIn(build.escape(problem["title"]), self.home)
        for note in self.data["notes"]:
            self.assertIn(f"/notes/{note['slug']}/", hrefs)
            self.assertIn(build.escape(note["title"]), self.home)
        self.assertIn(f"All {self.tool_count} checks", self.home)
        self.assertIn(f"Browse all {self.tool_count} checks", self.home)

    def test_checks_page_renders_every_tool_in_problem_order(self) -> None:
        self.assertEqual(len(self.checks_parser.articles), self.tool_count)
        cards = self.checks_parser.articles
        self.assertEqual([card["data-slug"] for card in cards], [tool["slug"] for tool in self.data["tools"]])
        category_by_slug = self.data["category_by_slug"]
        for card in cards:
            tool = self.data["tool_by_slug"][card["data-slug"]]
            with self.subTest(slug=tool["slug"]):
                self.assertEqual(card["id"], f"tool-{tool['slug']}")
                self.assertEqual(card["data-problem"], tool["problem"])
                self.assertEqual(card["data-category"], tool["category"])
                self.assertEqual(card["data-capabilities"].split(), tool["capabilities"])
                self.assertIn(tool["title"].lower(), card["data-search"])
                self.assertIn(tool["slug"], card["data-search"])
                self.assertIn(tool["symptoms"][0].lower(), card["data-search"])
                self.assertIn(f'href="/tools/{tool["slug"]}/"', self.checks)
                self.assertIn(build.escape(tool["tagline"]), self.checks)
                self.assertIn(build.escape(category_by_slug[tool["category"]]["short"]), self.checks)
        self.assertNotIn("Gate passed", self.checks)
        self.assertNotIn("gate-passed", self.checks.lower())
        self.assertNotRegex(
            self.checks,
            r"(?i)(gate passed|gate-passed|automated gate|pre-registered|preregistered)",
        )
        card_blocks = re.findall(r'<article class="tool-card".*?</article>', self.checks, re.S)
        self.assertEqual(len(card_blocks), self.tool_count)
        for block in card_blocks:
            self.assertEqual(block.count("<a "), 1)

    def test_checks_page_problem_sections_and_bars(self) -> None:
        sections = self.checks_parser.sections
        self.assertEqual([s["data-problem"] for s in sections], [p["slug"] for p in self.data["problems"]])
        counts = Counter(tool["problem"] for tool in self.data["tools"])
        for section in sections:
            slug = section["data-problem"]
            self.assertEqual(section["id"], f"problem-{slug}")
            self.assertEqual(section["aria-labelledby"], f"problem-title-{slug}")
            self.assertIn(f"problem-title-{slug}", self.checks_parser.ids)
            self.assertIn(f"{build.plural(counts[slug], 'check')}", self.checks)
        segments = re.findall(r'class="distribution-seg"[^>]*data-problem="([^"]+)"', self.checks)
        self.assertEqual(segments, [p["slug"] for p in self.data["problems"]])
        self.assertEqual(self.checks.count('class="distribution-seg"'), self.problem_count)
        self.assertIn('class="distribution-bar" role="group"', self.checks)
        self.assertNotIn('class="distribution-bar" role="img"', self.checks)
        totals = re.findall(r'<span class="problem-count" data-total="(\d+)">', self.checks)
        self.assertEqual(totals, [str(counts[p["slug"]]) for p in self.data["problems"]])

    def test_checks_page_filters(self) -> None:
        chips = [
            button for button in self.checks_parser.buttons
            if "data-problem-filter" in button["attrs"]
        ]
        self.assertEqual(len(chips), self.problem_count + 1)
        counts = Counter(tool["problem"] for tool in self.data["tools"])
        all_chip = chips[0]
        self.assertEqual(all_chip["attrs"]["data-problem-filter"], "all")
        self.assertEqual(all_chip["attrs"]["aria-pressed"], "true")
        self.assertIn("is-active", all_chip["attrs"]["class"].split())
        self.assertEqual(all_chip["text"], f"All checks {self.tool_count}")
        for chip, problem in zip(chips[1:], self.data["problems"]):
            self.assertEqual(chip["attrs"]["data-problem-filter"], problem["slug"])
            self.assertEqual(chip["attrs"]["aria-pressed"], "false")
            self.assertEqual(chip["text"], f"{problem['tab']} {counts[problem['slug']]}")

        selects = {item.get("id"): item for item in self.checks_parser.selects}
        self.assertIn("subject-filter", selects)
        self.assertIn("capability-filter", selects)
        option_values = {option["attrs"].get("value") for option in self.checks_parser.options}
        for category in self.data["categories"]:
            self.assertIn(category["slug"], option_values)
        for capability in self.data["capabilities"]:
            self.assertIn(capability["slug"], option_values)
        self.assertIn("all", option_values)

    def test_required_dom_hooks_for_javascript(self) -> None:
        required_ids = {
            "check-search",
            "search-clear",
            "reset-filters",
            "result-count",
            "empty-state",
            "check-sections",
            "subject-filter",
            "capability-filter",
        }
        self.assertTrue(required_ids.issubset(self.checks_parser.ids))
        self.assertIn('aria-live="polite"', self.checks)
        self.assertIn('id="empty-state" class="empty-state" hidden', self.checks)
        self.assertIn("Showing", self.checks)
        self.assertIn(f"of {self.tool_count} checks", self.checks)

        script = (ROOT / "assets/app.js").read_text(encoding="utf-8")
        for token in (
            "check-search",
            "search-clear",
            "reset-filters",
            "result-count",
            "empty-state",
            "subject-filter",
            "capability-filter",
            "problem-filter",
            ".problem-section",
            ".tool-card",
            ".problem-count",
            "sectionCards",
            "data-copy-target",
            "history.replaceState",
            "huggingface",
            "sklearn",
            "scikit[- ]?learn",
            'embedding: "embedding"',
            'torch: "pytorch"',
        ):
            self.assertIn(token, script)
        self.assertNotIn("fetch(", script)
        self.assertNotIn("XMLHttpRequest", script)

    def test_tool_detail_pages(self) -> None:
        for tool in self.data["tools"]:
            slug = tool["slug"]
            page = self.pages[f"tools/{slug}/index.html"]
            parser = parse_html(page)
            with self.subTest(slug=slug):
                self.assertEqual(canonical_url(parser), f"https://openbenchwork.github.io/tools/{slug}/")
                self.assertIn(f'data-problem="{tool["problem"]}"', page)
                self.assertIn(build.escape(tool["title"]), page)
                self.assertIn(build.escape(tool["tagline"]), page)
                self.assertIn(f'href="{tool["repo"]}"', page)
                self.assertIn(f'href="{tool["release"]}"', page)
                self.assertIn(f'href="{tool["gate"]}"', page)
                self.assertIn(f'href="{tool["gate_report"]}"', page)
                self.assertIn(f'href="{tool["repo"]}/blob/v0.1.0/README.md"', page)
                self.assertIn(f'id="quickstart-code">{build.escape(tool["quickstart"])}</code>', page)
                for symptom in tool["symptoms"]:
                    self.assertIn(build.escape(symptom), page)
                for paragraph in tool["context"]:
                    self.assertIn(build.escape(paragraph), page)
                self.assertIn(build.escape(self.data["problem_by_slug"][tool["problem"]]["title"]), page)
                self.assertIn(build.escape(self.data["category_by_slug"][tool["category"]]["title"]), page)
                self.assertIn("Verification &amp; source", page)
                self.assertNotIn("Gate passed", page)
                nearby = [item for item in self.data["tools"] if item["slug"] != slug]
                self.assertTrue(any(f"/tools/{item['slug']}/" in page for item in nearby))
                notes_for_tool = [note for note in self.data["notes"] if note["tool"] == slug]
                if notes_for_tool:
                    self.assertIn(f'/notes/{notes_for_tool[0]["slug"]}/', page)
                    self.assertIn("Read the field note", page)
                self.assertIn("/method/", page)

    def test_nearby_checks_are_relevant_and_diverse(self) -> None:
        destinations: set[str] = set()
        for tool in self.data["tools"]:
            nearby = build._nearby_tools(tool, self.data)
            slugs = [item["slug"] for item in nearby]
            with self.subTest(slug=tool["slug"]):
                self.assertEqual(len(nearby), 3)
                self.assertEqual(len(set(slugs)), 3)
                self.assertNotIn(tool["slug"], slugs)
                same_problem = [
                    item["slug"]
                    for item in self.data["tools"]
                    if item["slug"] != tool["slug"] and item["problem"] == tool["problem"]
                ]
                if same_problem:
                    self.assertEqual(nearby[0]["problem"], tool["problem"])
            destinations.update(slugs)
        self.assertGreaterEqual(len(destinations), 100)
        finaleffects = build._nearby_tools(self.data["tool_by_slug"]["finaleffects"], self.data)
        self.assertEqual(finaleffects[0]["slug"], "approveonce")

    def test_note_pages_and_index(self) -> None:
        notes_index = self.pages["notes/index.html"]
        for note in self.data["notes"]:
            self.assertIn(note["title"], notes_index)
            page = self.pages[f"notes/{note['slug']}/index.html"]
            parser = parse_html(page)
            with self.subTest(note=note["slug"]):
                tool = self.data["tool_by_slug"][note["tool"]]
                self.assertEqual(canonical_url(parser), f"https://openbenchwork.github.io/notes/{note['slug']}/")
                self.assertIn(build.escape(note["title"]), page)
                self.assertIn(build.escape(note["deck"]), page)
                for figure in note["figures"]:
                    self.assertIn(build.escape(figure["value"]), page)
                    self.assertIn(build.escape(figure["label"]), page)
                for section in note["sections"]:
                    self.assertIn(build.escape(section["heading"]), page)
                    for paragraph in section["paragraphs"]:
                        self.assertIn(build.escape(paragraph), page)
                    if section.get("code"):
                        self.assertIn(build.escape(section["code"]), page)
                self.assertIn(f'/tools/{tool["slug"]}/', page)
                self.assertIn(build.escape(tool["title"]), page)

    def test_note_page_pager_links_are_in_order(self) -> None:
        notes = self.data["notes"]
        for index, note in enumerate(notes):
            parser = parse_html(self.pages[f"notes/{note['slug']}/index.html"])
            hrefs = [str(anchor["attrs"].get("href", "")) for anchor in parser.anchors]
            if index > 0:
                self.assertIn(f"/notes/{notes[index - 1]['slug']}/", hrefs)
            if index + 1 < len(notes):
                self.assertIn(f"/notes/{notes[index + 1]['slug']}/", hrefs)
            self.assertIn("/notes/", hrefs)

    def test_method_is_quiet_and_separate(self) -> None:
        method = self.pages["method/index.html"]
        self.assertIn("How we check our work.", method)
        self.assertIn("GATE.md", method)
        self.assertIn("collatecast", method)
        self.assertIn("https://github.com/openbenchwork/collatecast/blob/v0.1.0/GATE.md", method)
        self.assertIn("assessed retrospectively", method)
        self.assertIn("78 affected batches", method)
        header = self.home.split("</header>", 1)[0]
        self.assertNotIn("/method/", header)
        self.assertIn('href="/method/"', self.home)
        self.assertEqual(self.home.count('href="/method/"'), 1)

    def test_sitemap_robots_and_404(self) -> None:
        sitemap = self.pages["sitemap.xml"]
        root = ET.fromstring(sitemap)
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [node.text for node in root.findall("s:url/s:loc", ns)]
        expected = [
            "https://openbenchwork.github.io/",
            "https://openbenchwork.github.io/checks/",
            "https://openbenchwork.github.io/notes/",
            "https://openbenchwork.github.io/method/",
        ]
        expected += [f"https://openbenchwork.github.io/notes/{note['slug']}/" for note in self.data["notes"]]
        expected += [f"https://openbenchwork.github.io/tools/{tool['slug']}/" for tool in self.data["tools"]]
        self.assertEqual(sorted(locs), sorted(expected))
        self.assertIn("Sitemap: https://openbenchwork.github.io/sitemap.xml", self.pages["robots.txt"])
        self.assertIn("That check isn’t on this shelf.", self.pages["404.html"])

    def test_internal_links_all_resolve(self) -> None:
        static = {relative.as_posix() for _, relative in build._static_files()}
        for page_path, content in self.pages.items():
            if not page_path.endswith(".html"):
                continue
            parser = parse_html(content)
            for anchor in parser.anchors:
                href = str(anchor["attrs"].get("href", ""))
                if not href or href.startswith(("#", "mailto:")):
                    continue
                parts = urlsplit(href)
                if parts.scheme in ("http", "https"):
                    self.assertTrue(href.startswith("https://"), (page_path, href))
                    continue
                target = parts.path
                if target == "/":
                    resolved = "index.html"
                elif target.endswith("/"):
                    resolved = f"{target.strip('/')}/index.html"
                else:
                    resolved = target.lstrip("/")
                with self.subTest(page=page_path, href=href):
                    self.assertTrue(
                        resolved in self.pages or resolved in static or (ROOT / resolved).is_file(),
                        (page_path, href, resolved),
                    )

    def test_meta_assets_and_local_references(self) -> None:
        for page_path, content in self.pages.items():
            if not page_path.endswith(".html"):
                continue
            parser = parse_html(content)
            with self.subTest(page=page_path):
                self.assertTrue(parser.meta.get("description"))
                self.assertTrue(parser.meta.get("og:title"))
                self.assertEqual(
                    parser.meta.get("og:image"),
                    "https://openbenchwork.github.io/assets/og-card.png",
                )
                self.assertEqual(parser.meta.get("twitter:card"), "summary_large_image")
                self.assertEqual(parser.scripts, [{"src": "/assets/app.js", "defer": ""}])
                for link in parser.links:
                    href = link.get("href", "")
                    if not href:
                        continue
                    if link.get("rel") == "canonical":
                        self.assertTrue(href.startswith("https://openbenchwork.github.io/"), href)
                        continue
                    self.assertFalse(href.startswith(("http://", "https://")), href)
                    self.assertTrue((ROOT / href.lstrip("/")).is_file(), href)

    def test_css_fonts_and_resilience(self) -> None:
        css = (ROOT / "assets/styles.css").read_text(encoding="utf-8")
        self.assertNotIn("@import", css)
        self.assertNotIn("url(http", css)
        self.assertIn(":focus-visible", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("@media print", css)
        self.assertIn("@media (max-width: 760px)", css)
        font_refs = set(re.findall(r'url\("(fonts/[^"]+)"\)', css))
        self.assertEqual(len(font_refs), 6)
        for ref in font_refs:
            self.assertTrue((ROOT / "assets" / ref).is_file(), ref)
        for license_file in EXPECTED_FONT_FILES:
            if license_file.endswith(".txt"):
                self.assertTrue((ROOT / license_file).is_file(), license_file)

    def test_visual_assets(self) -> None:
        og = (ROOT / "assets/og-card.png").read_bytes()
        self.assertEqual(og[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(
            (int.from_bytes(og[16:20], "big"), int.from_bytes(og[20:24], "big")),
            (1200, 630),
        )
        svg = ET.parse(ROOT / "assets/favicon.svg").getroot()
        self.assertTrue(svg.tag.endswith("svg"))
        self.assertEqual(svg.attrib.get("viewBox"), "0 0 64 64")


class BuildOutputTests(unittest.TestCase):
    def test_build_and_check_are_reproducible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_out = build.OUT
            build.OUT = Path(tmp) / "_site"
            try:
                count = build.build()
                self.assertEqual(count, len(build.render_all_pages()))
                self.assertEqual(build.check(), [])

                pages = set(build.render_all_pages())
                static = {relative.as_posix() for _, relative in build._static_files()}
                files = {
                    path.relative_to(build.OUT).as_posix()
                    for path in build.OUT.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(files, pages | static)
                self.assertTrue(EXPECTED_FONT_FILES.issubset(files))
                for _, relative in build._static_files():
                    self.assertEqual((build.OUT / relative).read_bytes(), (ROOT / relative).read_bytes())

                (build.OUT / "index.html").write_text("stale", encoding="utf-8")
                errors = build.check()
                self.assertTrue(any("index.html" in error and "stale" in error for error in errors))

                build.build()
                self.assertEqual(build.check(), [])
                (build.OUT / "assets/app.js").unlink()
                self.assertTrue(any("assets/app.js" in error for error in build.check()))

                build.build()
                (build.OUT / "extra.txt").write_text("stray", encoding="utf-8")
                self.assertTrue(any("extra.txt" in error for error in build.check()))
            finally:
                build.OUT = old_out


class RepositoryFilesTests(unittest.TestCase):
    def test_workflows_commands_and_docs_exist(self) -> None:
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        pages = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

        self.assertIn("python3 -m unittest discover -s tests", ci)
        self.assertIn("python3 build.py --check", ci)
        for token in (
            "pages: write",
            "id-token: write",
            "actions/upload-pages-artifact@",
            "path: _site",
            "actions/deploy-pages@",
            "branches: [main]",
        ):
            self.assertIn(token, pages)
        for target in ("build:", "check:", "test:", "serve:", "clean:"):
            self.assertIn(target, makefile)
        for snippet in (
            "https://openbenchwork.github.io/",
            "assets/fonts",
            "data/problems.json",
            "quickstart",
            "/checks/",
            "/tools/",
        ):
            self.assertIn(snippet, readme)
        self.assertIn("_site/", gitignore)
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", license_text)
        self.assertIn("Version 2.0, January 2004", license_text)


if __name__ == "__main__":
    unittest.main()
