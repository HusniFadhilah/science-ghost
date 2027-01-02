# Reproducibility audit: module 08, Tracing claims of retracted publications in citing sentences

Generated 2027-01-02. Status shown in the app: **Requires manual review**.

| Check | State | Evidence |
|---|---|---|
| Run recorded in registry | pass | module_08-candidate_claim_links-20270101T201513477948 |
| Dataset version and seed recorded | pass | sgr-1025531bd849, seed 20261231 |
| Rerun reproduces the metrics | pass | all 27 values identical |
| Temporal leakage tests | not applicable | not a time-split prediction task |
| Baselines reported | pass | Claims of other same-domain retracted papers. |
| Uncertainty reported | pass | Bootstrap intervals; all links flagged unverified. |
| Multiple comparisons | not applicable | not applicable |
| Human validation | fail | no human labels yet |
| Hypotheses preregistered | fail | written after the analyses |
| Literature review | partial | targeted search; abstracts only; not systematic |
| Independent review of code and conclusions | fail | none yet |

Reproduce: `python3 -m research.module_08.run`

## All runs, including failed and superseded

- `module_08-candidate_claim_links-20261231T035306511832`: completed (superseded: Claim links used passages that included retraction notices and other excluded records. Passages restricted on 2027-01-02.)
- `module_08-candidate_claim_links-20261231T040038008336`: completed (superseded: Claim links used passages that included retraction notices and other excluded records. Passages restricted on 2027-01-02.)
- `module_08-candidate_claim_links-20270101T201439683921`: completed
- `module_08-candidate_claim_links-20270101T201513477948`: completed
