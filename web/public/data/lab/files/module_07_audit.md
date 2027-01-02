# Reproducibility audit: module 07, Detecting references to retracted publications

Generated 2027-01-02. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_07-browser_eval-20261231T033615717410 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | not checked | no rerun performed |
| Temporal leakage tests | not applicable | not a time-split prediction task |
| Baselines reported | pass | Exact DOI, exact title, fuzzy, BM25, character TF-IDF, sentence embeddings, logistic and LightGBM re-rankers. |
| Uncertainty reported | pass | Bootstrap intervals. |
| Multiple comparisons | not applicable | not applicable |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_07.run`

## All runs, including failed and superseded

- `module_07-reference_resolution-20261231T031114569779`: completed
- `module_07-browser_eval-20261231T033615717410`: completed
