# Implementation report (2026-12-31)

## Built
Home with citation universe; Search; Publication; Network (2D, optional 3D, filters, clustering, expansion, fullscreen, inspector); Time Machine; Propagation; Persistence; Ghost Path; Context Explorer; Reference Shield; Manuscript Audit; Comparative; Forecast; Claim Trace (word-overlap candidates, you judge); Research Lab; Watchlists; Dataset Explorer; Sources and Methodology; About. English and Bahasa Indonesia. Exports: CSV, JSON, GraphML, GEXF, BibTeX, Markdown in the app; Parquet from the pipeline. SQLite database, staged pipeline, read-only API, notebook.

## Data
| Item | Count |
|---|---|
| Retracted seed papers | 425 (414 random, 11 showcase) |
| Direct citing links counted | 33,514 (before notice 15,635; after 17,268; rest ambiguous or undated) |
| Publications / edges | 63,937 / 147,865 |
| Seeds with second hop | 71 |
| Passages / articles / seeds | 1,798 / 1,288 / 247 |
| Passage extraction | 1,451 inspected; 128 without a marker; 35 reference not located |
| Retraction Watch records | 71,928 |
| Matched pairs | 343 |

## Results (random sample)
- Median share of citations dated after the notice: 0.64 (95% CI 0.57-0.70).
- Explicit acknowledgment: 17 of 649 citing articles with passages (2.6%), by unevaluated rules.
- Matched comparison: ratio 0.974 (0.923-1.025), Wilcoxon p 0.039; adjusted rate ratio 0.958 (0.915-1.004), p 0.074.

### Next-year citation count, test 2022-2024 (1,242 rows, 414 papers)
| Model | MAE |
|---|---|
| Training mean | 2.307 |
| Three-year average | 1.596 |
| Same as last year | 1.398 |
| Poisson / random forest / LightGBM | 1.326 / 1.210 / 1.225 |
| Same three with graph features | 1.292 / 1.208 / 1.228 |

Chosen on validation: LightGBM with graph features; against "same as last year" -0.170 (-0.249 to -0.097). Unseen-paper holdout (82 papers): 1.064 vs 1.244. Any-citation ROC-AUC: logistic 0.820, random forest 0.820, LightGBM 0.797, "cited last year" 0.706. Cox C-index 0.736 vs 0.705. GraphSAGE minus no-edge MAE: +0.026 (0.014-0.039).

## Checks run
| Check | Result |
|---|---|
| `pytest` | 55 passed |
| `vitest` | 47 passed |
| `tsc --noEmit` | no errors |
| Production build (static export) | succeeded |
| Playwright, Chromium | 12 passed |
| Retrain compared with the previous run | identical forecast results |
| Notebook | reproduces published test metrics |
| All 19 screens opened | no console errors, no outside requests |
| Live lookup against real OpenAlex and Crossref | two DOIs, run from Node, not from a browser |

## Data access limits
OpenAlex cursor paging needs an API key; none was created, so page-number paging was used. Europe PMC full-text XML failed, so NCBI efetch was used.

## Remaining priorities
1. Expert annotation of a passage sample to evaluate the labels.
2. Human verification of statuses and date conflicts.
3. A broader, unrestricted sample and scheduled refresh.
4. Recalibrate intervals.
5. Network-expansion forecast and a true temporal model, only if they beat the baselines.
6. Accessibility audit, more browsers, translation review.
