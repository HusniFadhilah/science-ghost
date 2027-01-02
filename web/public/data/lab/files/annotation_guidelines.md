# Citation-intent annotation guidelines (module 02), version 1

Label **why this sentence cites the paper that was later retracted**. Use only the sentence and its neighbours. Do not look
up the citing article, and do not judge the authors. Two annotators work separately on `annotator_A.csv` and
`annotator_B.csv`; do not open `key_do_not_show_annotators.csv`.

Write one or more labels in `labels`, separated by `|`.

| Label | Use when the cited work is | Typical wording |
|---|---|---|
| `background` | context, prior work, a list of related studies | "Several studies have examined X [3–7]." |
| `methodological` | the source of a method, material, dataset, dose or analysis the citing authors use | "Cells were prepared as described previously [4]." |
| `supportive` | evidence for a claim the citing authors assert or find | "Consistent with [4], we observed…" |
| `critical` | disputed, contradicted, or its reliability questioned | "These findings could not be replicated [4]." |
| `neutral` | reported without stance and not general background | "[4] enrolled 30 patients." |
| `retraction_acknowledgment` | stated to be retracted or withdrawn | "…a study since retracted [4]." |
| `ambiguous` | two readings are equally plausible | add the competing labels in the note |
| `unclassifiable` | the text is truncated, garbled, or does not show which reference is meant | |

Rules:

1. `retraction_acknowledgment` is independent: combine it with another label when both apply.
2. A supportive use does not mean the authors did wrong: the citation may predate the retraction. Label the text only.
3. If several references are bundled ("[3–7]"), label the function of the bundle.
4. `ambiguous` and `unclassifiable` stand alone or with `retraction_acknowledgment`.
5. Do not discuss items before both files are complete.

After both files are complete:

```bash
python3 -m research.module_02.annotation agreement data/research/annotation/annotator_A.csv data/research/annotation/annotator_B.csv
```

This prints per-label Cohen's κ and writes `adjudication.csv`. A third person fills `adjudicated`. Labels with κ < 0.6 need
the guideline revised and a new round before any model is trained on them.
