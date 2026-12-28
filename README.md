# openbenchwork.github.io

Source for the [openbenchwork](https://openbenchwork.github.io/) website: an
editorial field guide to gate-passed, open-source tools for the quiet failures
in machine-learning data, training, retrieval, agents and serving.

**Live site:** <https://openbenchwork.github.io/>

## What is here

- **An editorial front page** with the release seal, the 111-tool ledger and a
  short explanation of why quiet failures matter.
- **An atlas of the collection** — 10 subject-area columns where every one of
  the 111 dots is one released tool; labels link straight to each catalogue
  shelf.
- **A method section grounded in a real gate record** — the three steps of the
  gate process plus actual `collatecast` v0.1.0 specimen numbers linked to its
  checked-in report.
- **A 111-tool catalogue in 10 subject areas**, with client-side search,
  category tabs, result counts, empty state and keyboard shortcuts (`/` to
  search, `Esc` to clear/reset).
- **Self-hosted typefaces** (Newsreader, Public Sans and IBM Plex Mono) under
  the SIL Open Font License in `assets/fonts`, with no external requests,
  trackers or cookies.
- **Deterministic static output** built by a standard-library-only Python
  generator.

Only repositories that passed their pre-registered automated gate are counted
in the catalogue. Archived projects and failed retro-gates are intentionally
excluded.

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
`_site/` is generated and git-ignored.

## Project layout

| Path | Purpose |
| --- | --- |
| `build.py` | Validates catalogue JSON and renders `templates/index.html` into `_site/` |
| `data/categories.json` | Subject-area slugs, display order, titles, blurbs and colours |
| `data/tools.json` | The 111-tool catalogue and its release/gate links |
| `templates/index.html` | Page shell with atlas, chips, catalogue sections and footer placeholders |
| `assets/styles.css` | Hand-written editorial stylesheet, responsive rules and print styles |
| `assets/app.js` | Search (`/` to focus), category chips, result count, empty state and reset (`Esc`) |
| `assets/fonts/` | Self-hosted WOFF2 subsets and their SIL OFL license texts |
| `assets/favicon.svg`, `assets/og-card.png` | Site icon and 1200×630 social card |
| `tests/test_site.py` | Catalogue, atlas, specimen, markup, asset, font and reproducible-build checks |
| `.github/workflows/ci.yml` | Tests, build and freshness check on pushes and pull requests |
| `.github/workflows/pages.yml` | Builds and deploys `_site/` to GitHub Pages on `main` |

## Updating the catalogue

1. Add each new gate-passed tool to `data/tools.json` with a unique `slug`,
   `tagline`, `category`, `language`, `repo`, `release` and `gate` URL. The
   builder requires each URL to match the tool's own repository at the
   `v0.1.0` tag.
2. Update `tool_count` in `data/tools.json` and any category counts or blurbs
   in `data/categories.json`.
3. Update the expected counts, categories and slug set in `tests/test_site.py`,
   then run `make build check test`.
4. Keep generated `_site/` files out of commits; GitHub Actions builds and
   deploys the site.

The atlas, category tabs, card numbering and footer subject index are all
generated from `data/categories.json` and `data/tools.json`; only the template
and styling need touching for structural changes.

## Fonts and credits

- **Newsreader** — Copyright 2020 The Newsreader Project Authors
  (`assets/fonts/OFL-Newsreader.txt`)
- **Public Sans** — Copyright 2015 The Public Sans Project Authors
  (`assets/fonts/OFL-PublicSans.txt`)
- **IBM Plex Mono** — Copyright © 2017 IBM Corp.
  (`assets/fonts/OFL-IBMPlexMono.txt`)

Each family is self-hosted as Latin WOFF2 subsets from Google Fonts and used
under the SIL Open Font License 1.1.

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
