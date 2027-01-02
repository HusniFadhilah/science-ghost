# Citation context corpus (C_passages)

Citing sentences with neighbours, from dated research records citing study-sample papers. Labels are rule-based machine labels; none human reviewed.

- Rows: 1,243
- Version: sgr-1025531bd849
- Source and licence: PMC open-access, CC BY / CC0 only
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| passage_id | object | 0 |
| cited_doi | object | 0 |
| citing_id | object | 0 |
| pmcid | object | 0 |
| license | object | 0 |
| citing_date | object | 0 |
| retraction_date | object | 0 |
| section | object | 21 |
| before | object | 0 |
| sentence | object | 0 |
| after | object | 0 |
| rule_labels | object | 0 |
| label_source | object | 0 |
| human_reviewed | bool | 0 |
