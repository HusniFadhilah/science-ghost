# Reproducibility audit: module 10, A temporal graph benchmark for citation after retraction

Generated 2027-01-01. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_10-link_prediction-20261231T035742244782 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | not checked | no rerun performed |
| Temporal leakage tests | pass | tests/test_research_graph.py (snapshots and link features use only earlier records) |
| Baselines reported | pass | Rate, logistic regression, random forest, LightGBM; popularity and recency for edges. |
| Uncertainty reported | pass | Bootstrap intervals and seed spread. Many comparisons are reported without a family-wise correction. |
| Multiple comparisons | partial | NOT applied: many pairwise intervals are reported without family-wise correction |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_10.run && python3 -m research.module_10.link`

## All runs, including failed and superseded

- `module_10-temporal_graph_benchmark-20261231T034858021212`: completed
- `module_10-link_prediction-20261231T035615946336`: completed (superseded: Neural scorers stopped at the 12-epoch cap before converging. Cap raised to 60 (patience 4) and rerun; ranking of models unchanged.)
- `module_10-link_prediction-20261231T035742244782`: completed
