# Matched comparison pairs (D_matched_pairs)

Retracted papers and non-retracted controls (venue, year, type, prior citations; not field).

- Rows: 686
- Version: sgr-1025531bd849
- Source and licence: OpenAlex (CC0)
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| pair | object | 0 |
| arm | object | 0 |
| domain | object | 0 |
| field | object | 0 |
| event | object | 0 |
| pre | int64 | 0 |
| post | int64 | 0 |
