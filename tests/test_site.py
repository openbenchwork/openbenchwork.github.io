"""Tests for the openbenchwork static catalogue site."""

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

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import build  # noqa: E402


EXPECTED_CATEGORIES = {
    "retrieval": {
        "order": 1,
        "count": 12,
        "title": "Retrieval & Vector Stores",
        "short": "Retrieval",
        "color": "#5b5bd6",
    },
    "serving": {
        "order": 2,
        "count": 13,
        "title": "LLM Serving & Evaluation",
        "short": "Serving & Eval",
        "color": "#0e7c86",
    },
    "agents": {
        "order": 3,
        "count": 9,
        "title": "Agents, Tool Use & Safety",
        "short": "Agents",
        "color": "#b45309",
    },
    "training": {
        "order": 4,
        "count": 19,
        "title": "Training & Model Internals",
        "short": "Training",
        "color": "#be123c",
    },
    "loaders": {
        "order": 5,
        "count": 7,
        "title": "Loaders, Checkpoints & Resume",
        "short": "Loaders",
        "color": "#7c3aed",
    },
    "data": {
        "order": 6,
        "count": 16,
        "title": "DataFrames & Numeric Hygiene",
        "short": "Data",
        "color": "#0369a1",
    },
    "preprocessing": {
        "order": 7,
        "count": 9,
        "title": "Preprocessing & Vision",
        "short": "Vision & Prep",
        "color": "#15803d",
    },
    "formats": {
        "order": 8,
        "count": 5,
        "title": "Documents, Media & Formats",
        "short": "Formats",
        "color": "#a21caf",
    },
    "systems": {
        "order": 9,
        "count": 15,
        "title": "Infrastructure & Systems",
        "short": "Systems",
        "color": "#475569",
    },
    "packaging": {
        "order": 10,
        "count": 6,
        "title": "Packaging & Supply Chain",
        "short": "Packaging",
        "color": "#92400e",
    },
}

EXPECTED_SLUGS = frozenset(
    {
        "adapterintent",
        "aliasgate",
        "alphadrop",
        "anchorshelf",
        "approveonce",
        "archreach",
        "argmaxnan",
        "augtwin",
        "bagcut",
        "batchverdict",
        "boolcast",
        "bytekeep",
        "calllineage",
        "cellcarry",
        "clipbounds",
        "coldbuffer",
        "collatecast",
        "cooldown-proof",
        "cropdebt",
        "ddofgap",
        "deltaproof",
        "dmarc-walk-vectors",
        "docbleed",
        "dropany",
        "embedgap",
        "erasecheck",
        "evalfootprint",
        "fieldproof",
        "filter-witness",
        "foldfence",
        "frameledger",
        "frozenaxis",
        "fuseledger",
        "gainalign",
        "glyphseam",
        "gradshare",
        "gridabsent",
        "groupdrop",
        "hangup",
        "idfloat",
        "idshift",
        "imagebindcheck",
        "indexleak",
        "indexmend",
        "inkprobe",
        "jsonfinite",
        "keyhole",
        "keymute",
        "keywake",
        "linkrestore",
        "lrclock",
        "manyartists",
        "maskroute",
        "metricshift",
        "mixedspace",
        "naguard",
        "nanreduce",
        "nextgit-fixtures",
        "nullintent",
        "optorder",
        "packfence",
        "pauseproof",
        "pinreach",
        "pivotmean",
        "pixdepth",
        "policytwin",
        "promptshift",
        "prunereplay",
        "pylock-witness",
        "qdq-atlas",
        "railreach",
        "recallcliff",
        "recomputeguard",
        "renewal-rehearsal",
        "resetledger",
        "reshardscope",
        "restoretwin",
        "retryceiling",
        "rootkeep",
        "roundbank",
        "rowbloom",
        "rulereach",
        "samplerbridge",
        "schema-witness",
        "serveclock",
        "servedelta",
        "shard-tally",
        "sigcarry",
        "slotguard",
        "squeezebatch",
        "sshconf-vectors",
        "stalemap",
        "strandscan",
        "strtrunc",
        "surgefit",
        "tailblind",
        "tailwindow",
        "termreach",
        "threadferry",
        "tierank",
        "tornsave",
        "tracetrim",
        "tripswap",
        "undoproof",
        "unknownrows",
        "vectorpassport",
        "warmset",
        "wheel-survivor",
        "workerbloat",
        "wrapprune",
        "zeroerase",
    }
)


class SiteParser(HTMLParser):
    """Collect the hooks the CSS and JavaScript depend on."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ids: set[str] = set()
        self.articles: list[dict[str, str]] = []
        self.sections: list[dict[str, str]] = []
        self.anchors: list[dict[str, str]] = []
        self.buttons: list[dict[str, object]] = []
        self.inputs: list[dict[str, str]] = []
        self.meta: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.scripts: list[dict[str, str]] = []
        self._button_stack: list[dict[str, object]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        classes = values.get("class", "").split()
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "article" and "tool-card" in classes:
            self.articles.append(values)
        elif tag == "section" and "category-section" in classes:
            self.sections.append(values)
        elif tag == "a":
            self.anchors.append(values)
        elif tag == "button":
            record: dict[str, object] = {"attrs": values, "text": []}
            self.buttons.append(record)
            self._button_stack.append(record)
        elif tag == "input":
            self.inputs.append(values)
        elif tag == "meta":
            key = values.get("property") or values.get("name")
            if key:
                self.meta[key] = values.get("content", "")
        elif tag == "link":
            self.links.append(values)
        elif tag == "script":
            self.scripts.append(values)

    def handle_data(self, data: str) -> None:
        if self._button_stack:
            text = self._button_stack[-1]["text"]
            assert isinstance(text, list)
            text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._button_stack:
            record = self._button_stack.pop()
            text = record["text"]
            assert isinstance(text, list)
            record["text"] = "".join(text)


class CatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.categories_doc = json.loads((ROOT / "data/categories.json").read_text(encoding="utf-8"))
        cls.tools_doc = json.loads((ROOT / "data/tools.json").read_text(encoding="utf-8"))
        cls.categories = cls.categories_doc["categories"]
        cls.tools = cls.tools_doc["tools"]
        cls.tools_by_slug = {tool["slug"]: tool for tool in cls.tools}

    def test_metadata_counts(self) -> None:
        self.assertEqual(len(self.categories), 10)
        self.assertEqual(len(self.tools), 111)
        self.assertEqual(self.tools_doc["tool_count"], 111)
        self.assertEqual(self.tools_doc["category_count"], 10)

    def test_categories_are_exact_and_ordered(self) -> None:
        self.assertEqual({category["slug"] for category in self.categories}, set(EXPECTED_CATEGORIES))
        self.assertEqual([category["order"] for category in self.categories], list(range(1, 11)))
        self.assertEqual(
            [category["slug"] for category in self.categories],
            sorted(EXPECTED_CATEGORIES, key=lambda slug: EXPECTED_CATEGORIES[slug]["order"]),
        )
        for category in self.categories:
            expected = EXPECTED_CATEGORIES[category["slug"]]
            self.assertEqual(category["order"], expected["order"])
            self.assertEqual(category["title"], expected["title"])
            self.assertEqual(category["short"], expected["short"])
            self.assertEqual(category["color"], expected["color"])
            self.assertTrue(category["blurb"].strip())

    def test_tool_set_and_category_counts(self) -> None:
        self.assertEqual(len(self.tools), len(self.tools_by_slug))
        self.assertEqual(set(self.tools_by_slug), EXPECTED_SLUGS)
        counts = Counter(tool["category"] for tool in self.tools)
        self.assertEqual(
            dict(counts),
            {slug: category["count"] for slug, category in EXPECTED_CATEGORIES.items()},
        )

    def test_every_tool_has_valid_fields_and_urls(self) -> None:
        allowed_languages = {"Python", "Go", "HTML", "JavaScript"}
        for tool in self.tools:
            slug = tool["slug"]
            with self.subTest(slug=slug):
                self.assertRegex(slug, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                self.assertTrue(tool["tagline"].strip())
                self.assertNotIn("\n", tool["tagline"])
                self.assertIn(tool["language"], allowed_languages)
                repo = f"https://github.com/openbenchwork/{slug}"
                self.assertEqual(tool["repo"], repo)
                self.assertEqual(tool["release"], f"{repo}/releases/tag/v0.1.0")
                self.assertEqual(tool["gate"], f"{repo}/blob/v0.1.0/GATE.md")

    def test_build_loader_returns_sorted_catalogue(self) -> None:
        categories, tools = build.load_catalogue()
        category_order = {category["slug"]: index for index, category in enumerate(categories)}
        keys = [(category_order[tool["category"]], tool["slug"]) for tool in tools]
        self.assertEqual(keys, sorted(keys))


class GeneratedSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.rendered = build.render_index()
        cls.parser = SiteParser()
        cls.parser.feed(cls.rendered)
        cls.tools_doc = json.loads((ROOT / "data/tools.json").read_text(encoding="utf-8"))
        cls.tools = cls.tools_doc["tools"]

    def test_template_placeholders_are_resolved(self) -> None:
        for token in ("__TOOL_COUNT__", "__CATEGORY_COUNT__", "[[CHIPS_HTML]]", "[[SECTIONS_HTML]]"):
            self.assertNotIn(token, self.rendered)
        self.assertNotIn("[[", self.rendered)
        self.assertTrue(self.rendered.startswith("<!doctype html>"))
        self.assertIn('<html lang="en">', self.rendered)

    def test_all_tools_are_rendered_once(self) -> None:
        self.assertEqual(len(self.parser.articles), 111)
        slugs = [article["data-slug"] for article in self.parser.articles]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(set(slugs), EXPECTED_SLUGS)

        tools_by_slug = {tool["slug"]: tool for tool in self.tools}
        for article in self.parser.articles:
            tool = tools_by_slug[article["data-slug"]]
            label = EXPECTED_CATEGORIES[tool["category"]]["title"]
            short = EXPECTED_CATEGORIES[tool["category"]]["short"]
            self.assertEqual(article["data-category"], tool["category"])
            expected_search = " ".join(
                [tool["slug"], tool["tagline"], label, short, tool["language"]]
            ).lower()
            self.assertEqual(article["data-search"], expected_search)
            self.assertIn(f">{tool['slug']}</a>", self.rendered)
            self.assertIn(build._escape(tool["tagline"]), self.rendered)

    def test_card_links(self) -> None:
        anchor_counts = Counter(anchor.get("href", "") for anchor in self.parser.anchors)
        for tool in self.tools:
            with self.subTest(slug=tool["slug"]):
                self.assertEqual(anchor_counts[tool["repo"]], 2)
                self.assertEqual(anchor_counts[tool["release"]], 1)
                # collatecast's GATE.md is also linked from the methodology note.
                expected_gate_count = 2 if tool["slug"] == "collatecast" else 1
                self.assertEqual(anchor_counts[tool["gate"]], expected_gate_count)

    def test_category_sections_are_ordered(self) -> None:
        expected_order = [
            slug for slug in sorted(EXPECTED_CATEGORIES, key=lambda s: EXPECTED_CATEGORIES[s]["order"])
        ]
        self.assertEqual([section["data-category"] for section in self.parser.sections], expected_order)
        for section in self.parser.sections:
            slug = section["data-category"]
            self.assertEqual(section["id"], f"cat-{slug}")
            self.assertEqual(section["aria-labelledby"], f"cat-title-{slug}")
            self.assertIn(f"cat-title-{slug}", self.parser.ids)
        self.assertEqual(
            {article["data-category"] for article in self.parser.articles},
            set(expected_order),
        )

    def test_filter_chips(self) -> None:
        chips = [button for button in self.parser.buttons if "data-filter" in button["attrs"]]
        self.assertEqual(len(chips), 11)

        all_chip = chips[0]
        self.assertEqual(all_chip["attrs"]["data-filter"], "all")
        self.assertEqual(all_chip["attrs"]["aria-pressed"], "true")
        self.assertIn("is-active", all_chip["attrs"]["class"].split())
        self.assertEqual(all_chip["text"], "111All")

        category_order = sorted(EXPECTED_CATEGORIES, key=lambda s: EXPECTED_CATEGORIES[s]["order"])
        self.assertEqual([chip["attrs"]["data-filter"] for chip in chips[1:]], category_order)
        for chip in chips[1:]:
            slug = chip["attrs"]["data-filter"]
            expected = EXPECTED_CATEGORIES[slug]
            self.assertEqual(chip["attrs"]["data-category"], slug)
            self.assertEqual(chip["attrs"]["aria-pressed"], "false")
            self.assertEqual(chip["text"], f"{expected['short']}{expected['count']}")

    def test_required_dom_hooks_for_javascript(self) -> None:
        required_ids = {
            "tool-search",
            "search-clear",
            "reset-filters",
            "result-count",
            "empty-state",
            "sections",
            "catalogue",
            "how",
            "top",
        }
        self.assertTrue(required_ids.issubset(self.parser.ids))
        search = [item for item in self.parser.inputs if item.get("id") == "tool-search"]
        self.assertEqual(len(search), 1)
        self.assertEqual(search[0].get("type"), "search")
        self.assertEqual(search[0].get("aria-label"), "Search tools")
        self.assertEqual(search[0].get("autocomplete"), "off")
        self.assertEqual(self.parser.meta.get("viewport"), "width=device-width, initial-scale=1")
        self.assertIn('aria-live="polite"', self.rendered)
        self.assertIn('class="skip-link" href="#catalogue"', self.rendered)

        script = (ROOT / "assets/app.js").read_text(encoding="utf-8")
        for token in (
            "tool-search",
            "search-clear",
            "reset-filters",
            "result-count",
            "empty-state",
            ".tool-card",
            ".category-section",
            ".chip[data-filter]",
        ):
            self.assertIn(token, script)
        self.assertNotIn("fetch(", script)
        self.assertNotIn("XMLHttpRequest", script)

    def test_meta_and_asset_references(self) -> None:
        self.assertIn("111", self.parser.meta["description"])
        self.assertEqual(self.parser.meta["og:url"], "https://openbenchwork.github.io/")
        self.assertEqual(
            self.parser.meta["og:image"],
            "https://openbenchwork.github.io/assets/og-card.png",
        )
        self.assertEqual(self.parser.meta["twitter:card"], "summary_large_image")

        local_refs: set[str] = set()
        for link in self.parser.links:
            href = link.get("href", "")
            if href and not href.startswith(("http://", "https://", "#")):
                local_refs.add(href)
        for script in self.parser.scripts:
            src = script.get("src", "")
            self.assertTrue(src and not src.startswith(("http://", "https://", "/")))
            local_refs.add(src)
        for anchor in self.parser.anchors:
            href = anchor.get("href", "")
            if href.startswith(("assets/", "data/")):
                local_refs.add(href)
        self.assertIn("assets/styles.css", local_refs)
        self.assertIn("assets/app.js", local_refs)
        self.assertIn("assets/favicon.svg", local_refs)
        self.assertIn("data/tools.json", local_refs)
        for ref in local_refs:
            self.assertFalse(ref.startswith(("/", "..")), ref)
            self.assertNotIn("://", ref)
            self.assertTrue((ROOT / ref).is_file(), ref)

        self.assertEqual(self.parser.scripts, [{"src": "assets/app.js", "defer": ""}])

    def test_binary_and_svg_assets(self) -> None:
        og = (ROOT / "assets/og-card.png").read_bytes()
        self.assertEqual(og[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(og[16:20], "big"), int.from_bytes(og[20:24], "big")), (1200, 630))

        svg = ET.parse(ROOT / "assets/favicon.svg").getroot()
        self.assertTrue(svg.tag.endswith("svg"))
        self.assertEqual(svg.attrib.get("viewBox"), "0 0 64 64")

    def test_css_is_local_and_accessible(self) -> None:
        css = (ROOT / "assets/styles.css").read_text(encoding="utf-8")
        self.assertNotIn("@import", css)
        self.assertNotIn("url(http", css)
        self.assertIn(":focus-visible", css)
        self.assertIn("@media (max-width: 720px)", css)
        self.assertIn("prefers-reduced-motion", css)
        for category in EXPECTED_CATEGORIES:
            self.assertIn(f'[data-category="{category}"]', css)


class BuildOutputTests(unittest.TestCase):
    def test_build_and_check_are_reproducible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            old_out = build.OUT
            build.OUT = Path(tmp) / "_site"
            try:
                size = build.build()
                self.assertEqual(size, len(build.render_index()))
                self.assertEqual(build.check(), [])

                files = {
                    path.relative_to(build.OUT).as_posix()
                    for path in build.OUT.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(
                    files,
                    {
                        "index.html",
                        "assets/app.js",
                        "assets/favicon.svg",
                        "assets/og-card.png",
                        "assets/styles.css",
                        "data/categories.json",
                        "data/tools.json",
                    },
                )
                for folder in ("assets", "data"):
                    for source in (ROOT / folder).rglob("*"):
                        if source.is_file():
                            relative = source.relative_to(ROOT)
                            self.assertEqual((build.OUT / relative).read_bytes(), source.read_bytes())

                (build.OUT / "index.html").write_text("stale", encoding="utf-8")
                errors = build.check()
                self.assertEqual(len(errors), 1)
                self.assertIn("stale", errors[0])

                build.build()
                self.assertEqual(build.check(), [])
                (build.OUT / "assets/app.js").unlink()
                errors = build.check()
                self.assertTrue(any("assets/app.js" in error for error in errors))
            finally:
                build.OUT = old_out


class RepositoryFilesTests(unittest.TestCase):
    def test_workflows_and_local_commands_exist(self) -> None:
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
        self.assertIn("https://openbenchwork.github.io/", readme)
        self.assertIn("_site/", gitignore)
        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("Apache License", license_text)
        self.assertIn("Version 2.0, January 2004", license_text)


if __name__ == "__main__":
    unittest.main()
