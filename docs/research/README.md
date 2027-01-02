# Research laboratory

Program: *Beyond Retraction*. Ten modules; status and numbers come from `experiments/registry.jsonl`.

## Layout
| Path | Contents |
|---|---|
| `research/shared`, `research/module_01` … `module_10` | pipelines |
| `research/modules.py` | text of the modules (single source) |
| `research/publish.py` | manuscripts, audits, dataset cards, web data |
| `data/research/` | datasets A–H, annotation files, literature records |
| `experiments/` | append-only registry, run outputs, notes on superseded runs |
| `figures/`, `tables/`, `manuscripts/`, `reports/`, `notebooks/` | outputs |

## Reproduce
```bash
pip install -r requirements-research.txt        # pandoc is also needed for Word and LaTeX
make research        # from the cached corpus; logged runs add up to about half an hour on two CPU cores
make research-report # manuscripts, audits and web data only
# module 07 browser evaluation: cd web && npx vitest run -c vitest.bench.config.ts
```
`make build` empties `web/public/data`: run `make research-report` after it.

SciCite (module 02) is not redistributed. Download `scicite.tar.gz` from
https://s3-us-west-2.amazonaws.com/ai2-s2-research/scicite/scicite.tar.gz into `data/external/scicite/`, extract it to
`data/external/scicite/x/`, and check its terms first: the archive states no licence.

## What needs people
- Label `data/research/annotation/annotator_A.csv` and `annotator_B.csv` (guidelines: `annotation_guidelines.md`), then
  `python3 -m research.module_02.annotation agreement A.csv B.csv`.
- Verify candidate claim links in `claim_review_sheet.csv`.
- Read the cited works in full, complete author sections, and get independent review before submitting anything.

## Data and code availability
Derived datasets are local only. Source terms: `docs/PROVENANCE_AND_LICENSING.md`. The code is under the MIT licence (`LICENSE`, `NOTICE.md`).

## Machine pre-annotation (2027-01-01)
Two sub-agents of the same model labelled the 300 passages (`data/research/annotation/llm/`, script
`research.module_02.llm_labels`). These are not human annotations: the human files stay blank and module 02 keeps the
status "Requires manual review". To validate, a person should label a subset in the app or in `annotator_A.csv` without
opening the machine files, then compare.

Checking these labels showed that dataset C held passages from retraction notices, other excluded records and showcase
papers. Fixed on 2027-01-02: the corpus is 1,243 passages and the human sample is the 178 eligible passages of the first draw
(the first draw is kept as `*_v1.csv`).
