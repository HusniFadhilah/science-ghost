# Temporal citation graph: edges (B_edges)

Dated citation links.

- Rows: 108,704
- Version: sgr-1025531bd849
- Source and licence: OpenAlex (CC0)
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| citing | object | 0 |
| cited | object | 0 |
| date | object | 0 |
| seed_doi | object | 0 |
| observed | object | 0 |
