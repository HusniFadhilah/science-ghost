# Reproducibility audit: module 02, Citation intent in sentences that cite retracted publications

Generated 2027-01-02. Status shown in the app: **Requires manual review**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_02-citation_intent-20270101T201519235860 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | not checked | no rerun performed |
| Temporal leakage tests | not applicable | not a time-split prediction task |
| Baselines reported | pass | Majority class; TF-IDF with logistic regression, linear SVM and Naive Bayes; frozen SciBERT with logistic regression; rule classifier for the eight project labels. |
| Uncertainty reported | pass | Confidence-coverage (abstention) table. |
| Multiple comparisons | not applicable | not applicable |
| Human validation | fail | no human labels yet |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_02.run`

## All runs, including failed and superseded

- `module_02-citation_intent-20261231T032244520096`: failed
- `module_02-citation_intent-20261231T032251931176`: failed
- `module_02-citation_intent-20261231T032329970277`: failed
- `module_02-citation_intent-20261231T032811943071`: completed (superseded: Machine labels were applied to a passage set that included retraction notices, other excluded records and showcase papers. Passages restricted on 2027-01-02.)
- `module_02-citation_intent-20270101T201519235860`: completed
