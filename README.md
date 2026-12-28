# openbenchwork.github.io

Source for the [openbenchwork](https://openbenchwork.github.io/) website: a
browsable catalogue of gate-passed, open-source tools for the silent failures
in AI/ML data, training, retrieval, agents and serving.

**Live site:** <https://openbenchwork.github.io/>

## What is here

- **111 tools in 10 categories**, each with a short description, language and
  links to its repository, `v0.1.0` release and tagged `GATE.md`.
- **Gate-first methodology** explained in three steps: pre-register the risk,
  measure against reality, and fail closed before release.
- **Client-side search and category filters** with no cookies, trackers,
  external fonts or runtime dependencies.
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
| `data/categories.json` | Category slugs, display order, titles, blurbs and colours |
| `data/tools.json` | The 111-tool catalogue and its release/gate links |
| `templates/index.html` | Page shell with `[[CHIPS_HTML]]` and `[[SECTIONS_HTML]]` placeholders |
| `assets/styles.css` | Hand-written responsive styling |
| `assets/app.js` | Search (`/` to focus), category chips, result count, empty state and reset (`Esc`) |
| `assets/favicon.svg`, `assets/og-card.png` | Site icon and 1200×630 social card |
| `tests/test_site.py` | Catalogue, markup, asset, link and reproducible-build checks |
| `.github/workflows/ci.yml` | Tests, build and freshness check on pushes and pull requests |
| `.github/workflows/pages.yml` | Builds and deploys `_site/` to GitHub Pages on `main` |

## Updating the catalogue

1. Add each new gate-passed tool to `data/tools.json` with a unique `slug`,
   `tagline`, `category`, `language`, `repo`, `release` and `gate` URL. The
   builder requires each URL to match the tool's own repository at the
   `v0.1.0` tag.
2. Update `tool_count` in `data/tools.json` and any category counts or blurbs
   in `data/categories.json`.
3. Update the expected counts and slug set in `tests/test_site.py`, then run
   `make build check test`.
4. Keep generated `_site/` files out of commits; GitHub Actions builds and
   deploys the site.

## Deployment

This repository is an organisation Pages site, so it publishes at
<https://openbenchwork.github.io/>. Every push to `main` runs
`.github/workflows/pages.yml`, which builds `_site/`, runs the tests, uploads
the Pages artifact and deploys it with GitHub Actions (`pages: write`,
`id-token: write`). No branch-based Pages build or third-party service is
required.

## License

[Apache-2.0](LICENSE). The catalogue data and site source are released under
the same license as the openbenchwork tools.
