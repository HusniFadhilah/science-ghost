# Reproducibility audit: module 03, Temporal dynamics of citation after retraction

Generated 2027-01-02. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_03-survival-20261231T040315070352 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 438 values identical |
| Temporal leakage tests | pass | tests/test_research_leakage.py (censoring, month arithmetic) |
| Baselines reported | pass | No-covariate Kaplan-Meier prediction. |
| Uncertainty reported | pass | Confidence bands; paper-level bootstrap for rates. |
| Multiple comparisons | not applicable | not applicable |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_03.run`

## All runs, including failed and superseded

- `module_03-survival-20261231T030643740268`: completed (superseded: Run before the dataset manifest was built (dataset version 'unbuilt'). Same code and data as the later run.)
- `module_03-survival-20261231T030938593671`: completed
- `module_03-survival-20261231T040315070352`: completed
