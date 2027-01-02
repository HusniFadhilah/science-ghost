# Early-warning table (H_early_warning)

Per paper and offset after retraction.

- Rows: 1,656
- Version: sgr-1025531bd849
- Source and licence: derived
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| doi | object | 0 |
| domain | object | 0 |
| offset | int64 | 0 |
| cutoff | object | 0 |
| count12 | int64 | 0 |
| complete24 | bool | 0 |
| second_year | int64 | 0 |
| lead_days | float64 | 260 |
| publication_age | float64 | 0 |
| years_since_retraction | float64 | 0 |
| venue_oa | int64 | 0 |
| pre_total | int64 | 0 |
| pre_rate | float64 | 0 |
| n_total | int64 | 0 |
| n_6m | int64 | 0 |
| n_12m | int64 | 0 |
| n_24m | int64 | 0 |
| rate | float64 | 0 |
| trend_12m | int64 | 0 |
| months_since_last | float64 | 0 |
| post_total | int64 | 0 |
| post_rate | float64 | 0 |
| domain_BLS | int64 | 0 |
| domain_HSC | int64 | 0 |
| domain_PHY | int64 | 0 |
| domain_SOC | int64 | 0 |
| domain_B/T | int64 | 0 |
| domain_ENV | int64 | 0 |
| domain_HUM | int64 | 0 |
| edges_per_citer | float64 | 0 |
| recent_indegree | float64 | 0 |
| recent_cited_within | int64 | 0 |
| recent_same_field | float64 | 0 |
| recent_fields | int64 | 0 |
| recent_venues | int64 | 0 |
| recent_review_share | float64 | 0 |
| pagerank_recent_mass | float64 | 0 |
