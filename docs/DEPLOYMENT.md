# Deployment

The site is static files in `web/out`. The first version is published at https://science-ghost.vercel.app from the private repository `HusniFadhilah/science-ghost` (every push to `main` publishes). The Research Laboratory pages were published on 2027-01-01 without the draft manuscripts (latest: commit 9d8def6, 2027-01-02, corrected citation passages).

1. `make build models site` (or use the included `web/out`).
2. Upload `web/out` to any static host (Nginx, S3 with a CDN, GitHub Pages, Vercel, Netlify).
3. Enable gzip or Brotli: the data files are about 35 MB uncompressed and are fetched per screen.
4. For a sub-path, set `NEXT_PUBLIC_BASE_PATH=/name` and rebuild.
5. Use HTTPS (export identifiers rely on the browser's secure context).

`scripts/serve.py` is for local use, not production.

Before making it public: review source terms (PROVENANCE_AND_LICENSING.md), name a contact for corrections, show the data date, and plan refreshes, because retraction status changes.

The API (`uvicorn backend.app.main:app`) is optional, read-only, and has no authentication or rate limiting.

When updating `main` from `web/out`, keep the files that are not part of the build: `git checkout -q HEAD -- vercel.json LICENSE NOTICE.md`.
