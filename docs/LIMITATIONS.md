# Known limitations

## Data
- One snapshot (2026-12-31). No automatic refresh.
- OpenAlex citation links are incomplete, so counts can be low.
- The random sample is restricted (10-300 citations, retracted 2008-2021, DOI, research articles) and does not represent all retractions.
- Showcase cases are hand-picked.
- Status matching is automated. No expert verified it.
- Dates are publication dates, not the date a citation was written.
- Passages cover 247 of 425 seeds and lean biomedical.
- Second-hop data exists for only 71 seeds.

## Analysis
- The citation-label rules are unevaluated. Do not report them as measured accuracy.
- The matched comparison does not show a clear overall difference. Discipline results are exploratory, and their bootstrap intervals and rank tests can disagree.
- Model features come from today's snapshot, so records indexed late appear visible at the cutoff.
- The 90% intervals covered 98.9% of test cases: far wider than they need to be.
- Graph features add little or nothing. GraphSAGE did slightly worse with edges than without.
- Network-expansion forecasting is not built. There is no temporal graph network.
- The Cox proportional-hazards assumption and survival calibration were not checked.

## App
- Live lookup fetches at most 5,000 newest citing records. Its browser path is tested with mocked responses; real providers were checked from Node only.
- Large graphs are sampled for drawing; the table and counts are complete for what was collected.
- Watchlists refresh only when you press the button. No notifications.
- PDF output is the browser's print function. Parquet comes from the pipeline, not the browser.
- Scanned PDFs are not read (no OCR). Reference splitting can fail on unusual layouts.
- No AI assistant.
- Browser tests run in Chromium only. No screen-reader or formal accessibility audit.
- Indonesian text was not reviewed by a professional translator.
