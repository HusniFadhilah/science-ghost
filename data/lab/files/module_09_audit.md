# Reproducibility audit: module 09, Early warning of continued citation after retraction

Generated 2027-01-01. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_09-alerts-20270101T123457892064 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | partial | all 2136 values identical (1 of 2 experiments rerun) |
| Temporal leakage tests | pass | tests/test_research_leakage.py (features ignore later records) |
| Baselines reported | pass | Metadata only; logistic regression, random forest, XGBoost, LightGBM. |
| Uncertainty reported | pass | Paper bootstrap intervals; per-alert score with a stated horizon and model version. |
| Multiple comparisons | partial | NOT applied across 12 outcome-offset cells |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_09.run`

## All runs, including failed and superseded

- `module_09-early_warning-20261231T033902119657`: completed (superseded: Feature set was labelled early_post_retraction although it holds all citation history up to the cutoff (pre-retraction only at offset 0). Relabelled history_to_cutoff and rerun; numbers unchanged.)
- `module_09-early_warning-20261231T034248037796`: completed
- `module_09-early_warning-20270101T122802686235`: completed
- `module_09-alerts-20270101T123457892064`: completed
