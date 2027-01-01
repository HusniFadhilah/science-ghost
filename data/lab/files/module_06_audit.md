# Reproducibility audit: module 06, Indirect citation pathways around retracted publications

Generated 2027-01-02. Status shown in the app: **Evaluation completed**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_06-pathways-20261231T040354943252 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 174 values identical |
| Temporal leakage tests | pass | tests/test_research_graph.py (time-respecting paths) |
| Baselines reported | pass | Matched controls; shuffled field labels. |
| Uncertainty reported | pass | Bootstrap intervals over pairs. |
| Multiple comparisons | pass | Benjamini-Hochberg |
| Human validation | not applicable | - |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_06.run`

## All runs, including failed and superseded

- `module_06-pathways-20261231T030838373453`: completed (superseded: Control papers were compared with the case paper's field instead of their own; cross-field shares for controls were inflated. Fixed in module_06-pathways-20261231T030957917402.)
- `module_06-pathways-20261231T030919334427`: completed (superseded: Control papers were compared with the case paper's field instead of their own; cross-field shares for controls were inflated. Fixed in module_06-pathways-20261231T030957917402.)
- `module_06-pathways-20261231T030957917402`: completed
- `module_06-pathways-20261231T040354943252`: completed
