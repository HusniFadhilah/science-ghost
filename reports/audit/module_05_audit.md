# Reproducibility audit: module 05, Uncertainty-aware forecasting of post-retraction citation counts

Generated 2027-01-02. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_05-count_intervals-20261231T040326693064 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 567 values identical |
| Temporal leakage tests | pass | tests/test_research_leakage.py (same snapshot table and splits as module 01) |
| Baselines reported | pass | Recent citation rate. |
| Uncertainty reported | pass | Bootstrap intervals on coverage and error. |
| Multiple comparisons | not applicable | not applicable |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_05.run`

## All runs, including failed and superseded

- `module_05-count_intervals-20261231T033814964379`: completed
- `module_05-count_intervals-20261231T040326693064`: completed
