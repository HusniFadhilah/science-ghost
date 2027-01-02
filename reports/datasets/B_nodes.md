# Temporal citation graph: nodes (B_nodes)

Retracted papers and citing records with dates.

- Rows: 33,269
- Version: sgr-1025531bd849
- Source and licence: OpenAlex (CC0)
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| id | object | 0 |
| kind | object | 0 |
| date | object | 0 |
| field | object | 118 |
| type | object | 425 |
| retraction | object | 32844 |
