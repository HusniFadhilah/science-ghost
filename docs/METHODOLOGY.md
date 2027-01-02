# Methodology

## Evidence classes
Verified publication metadata; verified retraction notice; documented citation relationship; manually verified context (your own annotation only); model-classified context (here: text rules); indirect graph relationship; computational prediction; insufficient evidence. "Verified" means matched to a source record by software. No expert reviewed the records.

## Retraction status
Built from dated notices in Retraction Watch (distributed by Crossref), cross-checked against Crossref `updated-by`. A correction or expression of concern is never promoted to a retraction. Indicators use the Retraction Watch retraction date. A difference of more than 31 days from Crossref is shown on the publication (87 of 425 seeds). Misconduct is not inferred.

## Identity
DOI, then exact normalized title, then approximate title that the user must confirm. Notice records are kept separate from publications.

## Citation links and counting
A directed edge A → B means A cites B, as recorded by OpenAlex. Excluded from counts but kept and labelled: the paper itself, notices and errata, duplicate versions with the same title, and records dated after retrieval.

Each citing work is dated by its publication date, relative to the retraction notice:
- **before**: earlier than the notice date
- **after**: later than the notice date
- **ambiguous**: same day, or dated 1 January in the notice year (often means only the year is known)
- **undated**: a date is missing

## Indicators
| Indicator | Definition |
|---|---|
| Post share | after / (before + after) |
| Post rate | after / years from notice to retrieval |
| Pre rate | before / years from publication to notice (at least 0.25 years) |
| Time to first | days from notice to the first work dated after it |
| Recent rate | works in the last two complete years, divided by 2 |
| Horizons 6m, 1y, 2y, 5y, 10y | works within the window; shown only if the whole window has passed |
| Reachable downstream | unique works at shortest citation distance 1..k; counted once |
| Acknowledgment rate | articles with a passage mentioning retraction / articles with retrieved passages |

Time to first citation uses Kaplan-Meier with right censoring. Medians have bootstrap 95% intervals.

## Citation context
Passages come only from CC BY and CC0 articles in PMC. Rules in `shared/intent_rules.json` (rules-1.2) assign multiple labels. They are regular expressions, not a trained model, and have **not** been evaluated against expert labels. "Mentions retraction" may refer to another paper in the same sentence.

## Sampling
414 random papers, stratified over seven disciplines (seed 20261231, up to 65 per discipline): retracted research articles with a DOI, retracted 2008-2021, 10-300 OpenAlex citations. 11 well-known cases were chosen by hand and are excluded from aggregates and models. Second-hop links exist for 71 seeds, from the earliest 100 direct citers, capped at 800.

## Matched comparison
Controls share venue, publication year and type, are not flagged retracted, and have a pre-notice citation count within a 0.25 caliper (343 pairs). Reported: geometric mean ratio with bootstrap interval, Wilcoxon signed-rank test, Holm correction by discipline, and a negative binomial model clustered by pair. These are associations, not effects of retraction.

## Forecasting
Unit: paper x cutoff year. Features read only records dated on or before the cutoff. Train 2008-2018, validation 2019-2021, test 2022-2024; models are chosen on validation only. Whole-paper bootstrap for differences. 90% intervals use split conformal on square-root residuals. Time to next citation uses a Cox model. The model abstains above the training range. A snapshot GraphSAGE is compared with the same network without edges.
