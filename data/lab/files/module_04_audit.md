# Reproducibility audit: module 04, Disciplinary heterogeneity in citation of retracted publications

Generated 2027-01-01. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_04-heterogeneity-20261231T040323006249 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 227 values identical |
| Temporal leakage tests | not applicable | not a time-split prediction task |
| Baselines reported | pass | Matched controls (same venue, year, type and prior citation level). |
| Uncertainty reported | pass | Confidence intervals on every estimate. |
| Multiple comparisons | pass | Benjamini-Hochberg |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_04.run`

## All runs, including failed and superseded

- `module_04-heterogeneity-20261231T030743614537`: completed
- `module_04-heterogeneity-20261231T030907228790`: completed
- `module_04-heterogeneity-20261231T030945830750`: completed
- `module_04-heterogeneity-20261231T040323006249`: completed
