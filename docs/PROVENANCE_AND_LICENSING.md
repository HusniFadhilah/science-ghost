# Provenance and licensing

All records were retrieved on 2026-12-31. Machine-readable counts, sources and gaps: `docs/data_manifest.json`.

| Source | Used for | Terms as recorded |
|---|---|---|
| Retraction Watch, distributed by Crossref (gitlab.com/crossref/retraction-watch-data) | status, notice dates, reasons | Made publicly available by Crossref; cite Retraction Watch / Crossref |
| OpenAlex API | publication metadata, citation links | CC0 |
| Crossref REST API | cross-check of update notices | open bibliographic metadata |
| Europe PMC | publication types, licence lookup | per article |
| NCBI PMC E-utilities | citation passages | passages kept only from CC BY (1,279 articles) and CC0 (9) |
| SciCite (AI2), research only | training and testing the intent baselines | **licence not stated** in the archive; not redistributed |
| SciBERT (`allenai/scibert_scivocab_uncased`) | frozen encoder | Apache-2.0 upstream; weights read from the safetensors conversion revision `refs/pr/7` |
| all-MiniLM-L6-v2 | sentence embeddings | Apache-2.0 |
| PyTorch Geometric | graph models | MIT |
| arXiv API | metadata of preprint references | metadata is freely reusable |

- Each passage record keeps its PMCID, licence and retrieval date. CC BY requires attribution when you redistribute it.
- No article full text is stored in the packaged data, only short citing passages.
- No paywall, login or API key was used. A provider rate limit was handled by slowing down.
- The SciCite row and the model rows are used by `research/`, not by the website.
- These terms are a summary, not legal advice. Check the providers' current terms before publishing the site or the data.
- Bundled fonts (Space Grotesk, Inter, JetBrains Mono) come from Fontsource packages under their own licences.
