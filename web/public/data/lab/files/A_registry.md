# Registry of retraction-related records (A_registry)

One row per record with type kept distinct (retraction, correction, expression of concern, reinstatement).

- Rows: 75,037
- Version: sgr-1025531bd849
- Source and licence: Retraction Watch data via Crossref
- Coverage: a stratified sample of retracted papers, not all retractions; OpenAlex citation coverage and dates are incomplete or wrong for some records.
- Script: `python3 -m research.shared.datasets` (module 09 writes H).

## Data dictionary

| Column | Type | Missing |
|---|---|---|
| record_id | object | 0 |
| doi | object | 5956 |
| title | object | 0 |
| journal | object | 0 |
| authors | object | 0 |
| subjects | object | 0 |
| article_type | object | 0 |
| published | object | 0 |
| notice_date | object | 0 |
| notice_doi | object | 4689 |
| nature | object | 0 |
| reasons | object | 0 |
| source | object | 0 |
| retrieved | object | 0 |
