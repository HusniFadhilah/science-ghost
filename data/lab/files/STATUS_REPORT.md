# Status report: SCIENCE GHOST research laboratory

Generated 2027-01-02.

## Fully executed

- **01 Predicting whether retracted publications keep being cited**: Evaluation completed
- **03 Temporal dynamics of citation after retraction**: Evaluation completed
- **04 Disciplinary heterogeneity in citation of retracted publications**: Evaluation completed
- **05 Uncertainty-aware forecasting of post-retraction citation counts**: Evaluation completed
- **06 Indirect citation pathways around retracted publications**: Evaluation completed
- **07 Detecting references to retracted publications**: Evaluation completed
- **09 Early warning of continued citation after retraction**: Evaluation completed
- **10 A temporal graph benchmark for citation after retraction**: Evaluation completed

## Partial

- **02 citation intent**: benchmark and baselines run; the eight-category annotation, agreement and expert benchmark need people.
- **08 claim persistence**: candidate links only; no NLI, relation extraction, R-GNN or knowledge-graph embeddings; no verified links.
- **Literature review**: targeted and based on abstracts, not systematic.
- **Manuscripts**: drafts; author sections are placeholders.
- **Research Laboratory in the app**: published at https://science-ghost.vercel.app without the draft manuscripts. Reruns happen on the command line, not in the browser.
- **Sources**: Semantic Scholar was not used.

## Blocked or not done

- Human annotation and expert adjudication (needs annotators).
- GPU fine-tuning of language models (no GPU).
- An NLI model for claims (needs a further model download).
- Public deposit of datasets and a software licence (the owner's decision).
- Independent scientific review.

## Overlap between modules

- **01 and 10**: Merge the graph-model part of 01 into 10: same rows, same splits. 01 stays the tabular study.
- **01 and 09**: Keep separate: 09 works at fixed points after retraction with alert budgets; report shared features once.
- **01 and 05**: Consider one paper: classification (01) and counts with intervals (05) share data and splits.
- **02 and 08**: Sequential: 08 needs the human labels of 02. One annotation campaign should cover both.
- **03 and 04**: Could be one descriptive paper; they share the corpus and the matched controls.

## Reproducibility

| Module | State | Note |
|---|---|---|
| 01 | pass | all 657 values identical |
| 02 | not checked | no rerun |
| 03 | pass | all 438 values identical |
| 04 | pass | all 227 values identical |
| 05 | pass | all 567 values identical |
| 06 | pass | all 174 values identical |
| 07 | not checked | no rerun |
| 08 | pass | all 27 values identical |
| 09 | partial | all 2136 values identical (1 of 2 experiments rerun) |
| 10 | not checked | no rerun |
