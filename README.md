# SCIENCE GHOST
Retracted papers. Persistent citations. Invisible scientific influence.

A research-integrity and bibliometrics web app for studying citations to retracted publications. A citation is not an endorsement, and a network link is not proof of influence. The app keeps those apart.

## Run it
The built site is included, so viewing it needs only Python 3:

    python3 scripts/serve.py        # http://127.0.0.1:4173

Develop or rebuild (Python 3.13 and Node 22 were used):

    make setup                      # Python and Node dependencies, Chromium for tests
    cd web && npm run dev           # development server
    make test                       # all tests and build (needs the data package)
    make api                        # optional read-only API on port 8000 (needs the data package)
    make notebook                   # reproduce the forecasting figures

## Rebuild the data
Needs the data package unpacked over this folder (database, collected records, Retraction Watch snapshot):

    make build models site

`make build` empties `web/public/data`, so always run `models` after it. `make data` collects again from the public APIs. Without a local response cache this is slow, can hit rate limits, and gives different numbers because the sources change.

## Layout
| Path | Contents |
|---|---|
| `web/` | Next.js, TypeScript, Tailwind front end (static export, 19 screens) |
| `pipeline/sg/` | Staged Python pipeline: collect, contexts, controls, database, models |
| `backend/` | FastAPI read-only API and SQL schema. The web app does not depend on it |
| `shared/` | Rules and fixtures used by both Python and TypeScript |
| `configs/`, `notebooks/` | Experiment configuration, results, reproduction notebook |
| `tests/`, `web/tests/`, `web/e2e/` | Python, unit and browser tests |
| `docs/` | Methodology, provenance and licensing, privacy, deployment, limitations, implementation report |

The code is released under the MIT licence (`LICENSE`). Third-party data keeps its own terms (`NOTICE.md`).

## Research laboratory

Ten research modules with logged experiments, manuscripts and audits: see `docs/research/README.md` and `reports/STATUS_REPORT.md`.

## About this branch
Source code only. The `data/` folder (third-party records, citation passages, annotation files) and the draft manuscripts are not included, so scripts and tests that read `data/` need it rebuilt first (`make data`, `make research`). The built site is on `main`. No software licence has been chosen yet.
