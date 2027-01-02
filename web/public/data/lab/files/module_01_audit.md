# Reproducibility audit: module 01, Predicting whether retracted publications keep being cited

Generated 2027-01-02. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_01-persistence_classification-20261231T040230270903 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 657 values identical |
| Temporal leakage tests | pass | tests/test_research_leakage.py (features ignore later records; purged splits; censoring) |
| Baselines reported | pass | Recent citation rate; logistic regression; random forest; XGBoost; LightGBM. |
| Uncertainty reported | pass | Paper-cluster bootstrap intervals; reliability curves. |
| Multiple comparisons | pass | Not applied: one pre-chosen comparison per horizon |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_01.run`

## All runs, including failed and superseded

- `module_01-persistence_classification-20261231T033700587911`: completed
- `module_01-persistence_classification-20261231T040230270903`: completed
