# openbenchwork.github.io

Source for the [openbenchwork](https://openbenchwork.github.io/) website:
open-source checks for the quiet failures of machine-learning systems.

**Live site:** <https://openbenchwork.github.io/>

## What is here

The site is organised around symptoms and real failures, not around release
ceremony or a fixed tool count.

- **`/` — Home.** The promise (“Find the failures your ML stack won’t report”),
  a prominent search form, three reproduced failures in **Field notes**, and a
  **Start with a symptom** grid of problem areas. The number of checks is
  derived from the data everywhere it appears.
- **`/checks/` — Catalogue.** Search by symptom, library or tool; filter by
  problem first, with subject area and capability as secondary filters. Filters
  are reflected in shareable URL parameters (`q`, `problem`, `subject`,
  `capability`).
- **`/tools/<slug>/` — One page per check.** A problem-led title, symptoms,
  context, a quick-start block copied from the repository README, at-a-glance
  facts, nearby checks, GitHub/README links and a subdued verification block.
- **`/notes/` — Field notes.** Three full write-ups of controlled
  reproductions (`collatecast`, `tailblind`, `approveonce`) with figures,
  evidence and a path to the check.
- **`/method/` — How checks are verified.** The detailed evaluation method,
  specimen report and honest limits live here, linked from tool pages and the
  footer — not the main navigation or homepage pitch.
- **`/404.html`, `sitemap.xml`, `robots.txt`** for navigation and discovery.
- **Self-hosted fonts** (Newsreader, Public Sans, IBM Plex Mono) under the SIL
  Open Font License in `assets/fonts`, with no external requests, trackers or
  cookies.

Only repositories that passed their documented automated evaluation are included.
New checks pre-register their criteria before implementation; earlier projects
were assessed retrospectively against criteria in their original proposals.
Archived projects and failed retro-gates are intentionally excluded.

## Positioning

Primary audience: practicing ML engineers and AI infrastructure/retrieval/
serving engineers who arrive with a symptom. Secondary audience: maintainers
and collaborators who can turn reproducible findings into upstream fixes.
The site is problem-first; the ten subject areas are a secondary index. The
gate is verification hygiene kept out of the main story.

## Local development

Requirements: Python 3.10+ (tested with 3.12 and 3.14) for the site generator
and tests. No packages need to be installed. The site is plain HTML, CSS and
JavaScript.

```sh
make build       # generate _site/
make check       # verify _site/ is fresh
make test        # run the unittest suite
make serve       # serve _site/ at http://localhost:8000
make clean       # remove generated _site/
```

Equivalent direct commands:

```sh
python3 build.py
python3 build.py --check
python3 -m unittest discover -s tests -v
python3 -m http.server 8000 --directory _site
```

Always edit files under `assets/`, `data/` and `templates/`, then rebuild.
`_site/` is generated and git-ignored. All generated links and asset paths are
root-relative for GitHub Pages.

## Project layout

| Path | Purpose |
| --- | --- |
| `build.py` | Validates data, renders 100+ pages and writes `_site/` |
| `data/tools.json` | Checks with curated metadata: title, tagline, problem, subject, capabilities, ecosystem, symptoms, context, quickstart and links |
| `data/problems.json` | Seven problem areas used for primary browsing, colours and homepage cards |
| `data/capabilities.json` | Audit / Verify / Repair / Fixtures / Plan definitions |
| `data/categories.json` | Ten subject areas used as a secondary filter |
| `data/notes.json` | Field note metadata, figures and article sections |
| `data/start_here.json` | Homepage “Start here” curation: ordered tool slugs and symptom notes |
| `templates/base.html` | Shared head, header, footer and script shell |
| `templates/home.html`, `checks.html`, `tool.html`, `note.html`, `notes_index.html`, `method.html`, `404.html` | Page templates |
| `assets/styles.css` | Editorial stylesheet, responsive rules and print styles |
| `assets/app.js` | Catalogue search/filter state, URL params, keyboard shortcuts and copy buttons |
| `assets/fonts/` | Self-hosted WOFF2 subsets and their SIL OFL license texts |
| `assets/favicon.svg`, `assets/openbenchwork-avatar.png`, `assets/og-card.png` | Site icon, organisation avatar export (same mark) and 1200×630 social card |
| `tests/test_site.py` | Data, page, link, asset, font and reproducible-build checks |
| `.github/workflows/ci.yml` | Tests, build and freshness check on pushes and pull requests |
| `.github/workflows/pages.yml` | Builds and deploys `_site/` to GitHub Pages on `main` |

## Adding or updating checks

Counts are dynamic: adding a tool should not require editing the homepage copy
or hardcoded totals. `build.py` validates data consistency and renders every
count from the data.

1. Add the tool to `data/tools.json` with:
   - `slug`, `title`, `tagline`, `language` (the primary implementation language a user runs or integrates);
   - `problem` (from `data/problems.json`) and `category` (from
     `data/categories.json`);
   - `capabilities` (from `data/capabilities.json`), `ecosystem`, `symptoms` and
     `context`;
   - `quickstart` (commands/snippet from the repository README);
   - `repo`, `release`, `gate` and `gate_report` URLs at `v0.1.0`.
2. Update `tool_count` in `data/tools.json`. Category/problem counts are
   computed automatically; update a blurb or problem definition only when the
   taxonomy itself changes.
3. Run `make build check test`.
4. Keep generated `_site/` files out of commits; GitHub Actions builds and
   deploys the site.

The problem grids, catalogue sections, distribution bar, filter tabs, selects,
tool pages, related links, sitemap and footer indexes are all generated from
the data files. Search logic lives in `assets/app.js` and canonicalises common
symptom synonyms and simple stems so queries such as `pandas lost rows` and
`missing retrieval` match relevant checks without naive substring hits.

## Field notes

Notes live in `data/notes.json` and are rendered by `templates/note.html` with
a link to the relevant tool page. Each note records its `tool`, `problem`,
`title`, `deck`, `figures` and ordered `sections` (paragraphs and optional
code). The homepage and `/notes/` index derive their cards automatically.

## Fonts and credits

- **Newsreader** — Copyright 2020 The Newsreader Project Authors
  (`assets/fonts/OFL-Newsreader.txt`)
- **Public Sans** — Copyright 2015 The Public Sans Project Authors
  (`assets/fonts/OFL-PublicSans.txt`)
- **IBM Plex Mono** — Copyright © 2017 IBM Corp.
  (`assets/fonts/OFL-IBMPlexMono.txt`)

Each family is self-hosted as Latin WOFF2 subsets and used under the SIL Open
Font License 1.1.

## Deployment

This repository is an organisation Pages site, so it publishes at
<https://openbenchwork.github.io/>. Every push to `main` runs
`.github/workflows/pages.yml`, which builds `_site/`, runs the tests, uploads
the Pages artifact and deploys it with GitHub Actions (`pages: write`,
`id-token: write`). No branch-based Pages build or third-party service is
required.

## License

[Apache-2.0](LICENSE) for the site source and catalogue data. Fonts remain
under their own SIL OFL licenses in `assets/fonts/`.
