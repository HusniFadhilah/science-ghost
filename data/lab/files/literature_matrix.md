# Literature matrix

Targeted search, not a systematic review. Summaries paraphrase abstracts only; verify against full texts before submission.

## Research gaps as currently understood

- **Module 01.** Determinant studies of post-retraction citation were found; a chronologically split, calibrated prediction benchmark was not found in this targeted search. That is not proof of novelty.
- **Module 02.** Large context analyses exist (hsiao2022). A new contribution needs human annotation, which has not been done here.
- **Module 03.** Survival analysis has been applied to Wikipedia repair and lifespans described; recurrent-event modelling of scholarly citation with a matched baseline is a narrower, incremental question.
- **Module 04.** Disciplinary differences are already documented; our matched comparison is a small replication-type analysis.
- **Module 05.** No prior study of prediction intervals for post-retraction citation counts was found in this search; methods are standard.
- **Module 06.** Prior evidence conflicts (single-case null versus network-scale harm estimates). Our 40 matched pairs cannot settle it.
- **Module 07.** Reference checking tools and matching methods exist; no novelty is claimed.
- **Module 08.** Claim networks were built manually (greenberg2009); automated reliance detection for retracted claims remains unvalidated here.
- **Module 09.** Retraction prediction exists (predict2025); early warning of post-retraction citation is a different target. No direct precedent found in this search.
- **Module 10.** TGB provides temporal benchmarks in other domains; a citation-after-retraction benchmark was not found in this search.

## Studies

### Tzu‐Kun Hsiao and Jodi Schneider (2021). Continued use of retracted papers: Temporal trends in citations and (lack of) awareness of retractions shown in citation contexts in biomedicine

Quantitative Science Studies. https://doi.org/10.1162/qss_a_00155

- Modules: 01,02,03
- Objective: Trace how retracted biomedical papers are cited over time and in context
- Data: 7,813 PubMed retracted papers; 48,134 contexts from PMC open access
- Method: Database-wide temporal and context analysis
- Findings: Citation continued after retraction; 5.4% of 13,252 post-retraction contexts acknowledged it
- Limitations (our assessment): Biomedicine and open-access full text only; abstract reports no predictive model
- Relation to this project: Closest large-scale precedent for modules 02 and 03; our corpus is much smaller

### Jodi Schneider et al. (2020). Continued post-retraction citation of a fraudulent clinical trial report, 11 years after it was retracted for falsifying data

Scientometrics. https://doi.org/10.1007/s11192-020-03631-1

- Modules: 02,06
- Objective: Follow long-term citation of one falsified clinical trial
- Data: 148 direct and 2,542 second-generation citations
- Method: Network, context and status-visibility analysis
- Findings: Uncritical positive citation continued eleven years after retraction
- Limitations (our assessment): Single case
- Relation to this project: Motivates second-hop analysis and status checking

### Judit Bar‐Ilan and Gali Halevi (2017). Post retraction citations in context: a case study

Scientometrics. https://doi.org/10.1007/s11192-017-2242-0

- Modules: 02
- Objective: Classify how recently retracted articles are cited
- Data: 238 citing documents of ScienceDirect articles retracted in 2014
- Method: Manual context classification (positive/negative/neutral)
- Findings: Most citations were positive despite visible notices
- Limitations (our assessment): One publisher; highly cited subset
- Relation to this project: Human-coded precedent for the categories of module 02

### Susan Feng Lu et al. (2013). The Retraction Penalty: Evidence from the Web of Science

Scientific Reports. https://doi.org/10.1038/srep03146

- Modules: 04
- Objective: Measure spillover of a retraction to authors' earlier work
- Data: Web of Science
- Method: Matched controls, citation counts
- Findings: Prior publications lose citations unless the error was self-reported
- Limitations (our assessment): Studies authors' other papers, not the retracted paper itself
- Relation to this project: Design precedent for matched comparison

### Pierre Azoulay et al. (2014). Retractions

The Review of Economics and Statistics. https://doi.org/10.1162/rest_a_00469

- Modules: 04,06
- Objective: Effect of retractions on related literature
- Data: Over 1,100 retractions and related articles
- Method: Difference-in-differences against controls
- Findings: Related articles lose 5-10% of citation rate, more after misconduct
- Limitations (our assessment): Biomedical focus; neighbours defined by intellectual proximity
- Relation to this project: Proximity is not reliance; informs module 06 wording

### Jeffrey L. Furman et al. (2012). Governing knowledge in the scientific community: Exploring the role of retractions in biomedicine

Research Policy. https://doi.org/10.1016/j.respol.2011.11.001

- Modules: 04
- Objective: Retraction as governance of knowledge
- Data: Not summarised: no abstract in the retrieved record
- Method: Not summarised
- Findings: Not summarised
- Limitations (our assessment): Read the full text before citing any finding
- Relation to this project: Cited as background only

### Steven A. Greenberg (2009). How citation distortions create unfounded authority: analysis of a citation network

BMJ. https://doi.org/10.1136/bmj.b2680

- Modules: 08
- Objective: How citation patterns create unfounded authority for a claim
- Data: 242 papers and 675 citations on one biomedical belief
- Method: Claim-specific citation network
- Findings: Bias, amplification and invention produced unsupported authority
- Limitations (our assessment): One claim, manual construction
- Relation to this project: Template for the claim graph of module 08

### P.E. van der Vet and Harm Nijveen (2016). Propagation of errors in citation networks: a study involving the entire citation network of a widely cited paper published in, and later retracted from, the journal Nature

Research Integrity and Peer Review. https://doi.org/10.1186/s41073-016-0008-5

- Modules: 06
- Objective: Test whether indirect citations carry a retracted result further
- Data: Full citation network of one retracted Nature article
- Method: Manual case study
- Findings: Direct citations propagated the result; indirect ones did not in this case
- Limitations (our assessment): Single case
- Relation to this project: Counter-evidence: reachability must not be read as propagation

### Antonio García-Romero et al. (2026). The enduring influence of retracted research: determinants and citation patterns across three disciplines

Scientometrics. https://doi.org/10.1007/s11192-026-05699-7

- Modules: 01,04
- Objective: Determinants of post-retraction citation in three disciplines
- Data: 531 Retraction Watch articles
- Method: Self-controlled case series, negative binomial regression
- Findings: Journal prestige and institutional rank associated with more post-retraction citations
- Limitations (our assessment): Three disciplines; explanatory, not out-of-time prediction
- Relation to this project: Closest determinant study; our module 01 adds chronological evaluation

### Marion Andrea Schmidt (2024). Why do some retracted articles continue to get cited?

Scientometrics. https://doi.org/10.1007/s11192-024-05147-4

- Modules: 02,08
- Objective: Why some retracted articles keep being cited
- Data: Selected case publications
- Method: NLP and close reading of contexts
- Findings: Continued citation does not necessarily perpetuate epistemic harm
- Limitations (our assessment): Small qualitative sample
- Relation to this project: Supports our rule that citation is not endorsement

### Yunyou Huang et al. (2024). Quantifying the Dynamics of Harm Caused by Retracted Research

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.2501.00473

- Modules: 06
- Objective: Quantify harm from retracted papers along indirect citation paths
- Data: Retraction Watch-based citation network
- Method: Citation-based harm framework up to six steps
- Findings: Authors report greater effects on indirectly citing papers
- Limitations (our assessment): Preprint; harm is inferred from citation metrics
- Relation to this project: Contrasts with vandervet2016; our module 06 stays descriptive

### Haohan Shi et al. (2026). The Persistence of Retracted Papers on Wikipedia

Proceedings of the ACM on Human-Computer Interaction. https://doi.org/10.1145/3817014

- Modules: 03
- Objective: Time to repair of retracted citations on Wikipedia
- Data: 1,181 Wikipedia citations of retracted papers
- Method: Survival analysis
- Findings: Problematic citations persisted a median 5.8 years
- Limitations (our assessment): Wikipedia, not scholarly articles
- Relation to this project: Survival-analysis precedent with a different event

### Ying Lou et al. (2026). Beyond Retractions: A Topic-Based Analysis of the Impact and Lifespan of Retracted Papers

Journal of Data and Information Science. https://doi.org/10.1515/jdis-2026-0064

- Modules: 03,04
- Objective: Citation impact and lifespan of retracted papers by topic
- Data: Over 50,000 retracted Web of Science articles
- Method: Descriptive lifespan framework
- Findings: Skewed citation; clinical and life science sustain it longer
- Limitations (our assessment): Descriptive
- Relation to this project: Much larger descriptive baseline for modules 03 and 04

### Aaron Harold Andrew Fletcher and Mark Stevenson (2025). Predicting retracted research: a dataset and machine learning approaches

Research Integrity and Peer Review. https://doi.org/10.1186/s41073-025-00168-w

- Modules: 09
- Objective: Predict which articles will be retracted
- Data: Retraction Watch with OpenAlex, case-control
- Method: Feature-based and language models
- Findings: Modest precision (about 0.68)
- Limitations (our assessment): Different target from ours
- Relation to this project: Distinct task: we predict citation after retraction, never retraction itself

### Arman Cohan et al. (2019). Structural Scaffolds for Citation Intent Classification in Scientific Publications

Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (NAACL-HLT). https://doi.org/10.18653/v1/n19-1361

- Modules: 02
- Objective: Citation intent classification
- Data: ACL-ARC and SciCite
- Method: Multitask model with structural scaffolds
- Findings: Improved intent classification over prior work
- Limitations (our assessment): Three coarse intents; not retraction-specific
- Relation to this project: Source of the benchmark used in module 02

### Iz Beltagy et al. (2019). SciBERT: A Pretrained Language Model for Scientific Text

Conference on Empirical Methods in Natural Language Processing (EMNLP). https://doi.org/10.18653/v1/d19-1371

- Modules: 02
- Objective: Language model for scientific text
- Data: Scientific corpus pretraining
- Method: BERT pretraining
- Findings: Better downstream performance on scientific tasks
- Limitations (our assessment): General encoder
- Relation to this project: Frozen encoder baseline in module 02

### David Jurgens et al. (2018). Measuring the Evolution of a Scientific Field through Citation Frames

Transactions of the Association for Computational Linguistics. https://doi.org/10.1162/tacl_a_00028

- Modules: 02
- Objective: Framing functions of citations at scale
- Data: NLP papers
- Method: Supervised citation-function classification
- Findings: Citation framing relates to later uptake
- Limitations (our assessment): One field
- Relation to this project: Informs category definitions

### David Wadden et al. (2020). Fact or Fiction: Verifying Scientific Claims

Conference on Empirical Methods in Natural Language Processing (EMNLP). https://doi.org/10.18653/v1/2020.emnlp-main.609

- Modules: 08
- Objective: Scientific claim verification
- Data: SciFact, 1.4K expert claims
- Method: Retrieve abstracts, label support or refutation, rationales
- Findings: Domain adaptation helps
- Limitations (our assessment): Claim-evidence, not claim-reliance
- Relation to this project: Possible NLI source for module 08; similarity is not reliance

### Emanuele Rossi et al. (2020). Temporal Graph Networks for Deep Learning on Dynamic Graphs

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.2006.10637

- Modules: 10
- Objective: Deep learning on dynamic graphs
- Data: Temporal interaction graphs
- Method: Temporal Graph Networks (memory and graph operators)
- Findings: Framework for event-stream graphs
- Limitations (our assessment): Designed and evaluated mainly on link and node tasks at larger scale
- Relation to this project: TGN model of module 10

### Da Xu et al. (2020). Inductive Representation Learning on Temporal Graphs

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.2002.07962

- Modules: 10
- Objective: Inductive learning on temporal graphs
- Data: Temporal graphs
- Method: TGAT: functional time encoding with attention
- Findings: Time-aware inductive embeddings
- Limitations (our assessment): Our variant is not the authors' code
- Relation to this project: Basis of the TGAT-style model

### Aldo Pareja et al. (2020). EvolveGCN: Evolving Graph Convolutional Networks for Dynamic Graphs

Proceedings of the AAAI Conference on Artificial Intelligence. https://doi.org/10.1609/aaai.v34i04.5984

- Modules: 10
- Objective: Dynamic graphs without persistent node embeddings
- Data: Dynamic graph benchmarks
- Method: Recurrent evolution of GCN weights
- Findings: Adapts to changing graphs
- Limitations (our assessment): Discrete snapshots
- Relation to this project: EvolveGCN-O re-implemented in module 10

### Shenyang Huang et al. (2023). Temporal Graph Benchmark for Machine Learning on Temporal Graphs

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.2307.01026

- Modules: 10
- Objective: Benchmark for temporal graph learning
- Data: TGB datasets
- Method: Standard splits and evaluation protocols
- Findings: Reveals strong variation in model ranking
- Limitations (our assessment): Domains differ from citation-after-retraction
- Relation to this project: Protocol reference for negative sampling and MRR

### William L. Hamilton et al. (2017). Inductive Representation Learning on Large Graphs

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.1706.02216

- Modules: 01,10
- Objective: Inductive node embeddings
- Data: Large graphs
- Method: GraphSAGE neighbour aggregation
- Findings: Generalises to unseen nodes
- Limitations (our assessment): Static
- Relation to this project: Static baseline

### Petar Veličković et al. (2017). Graph Attention Networks

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.1710.10903

- Modules: 01,10
- Objective: Attention on graphs
- Data: Graph benchmarks
- Method: Graph attention layers
- Findings: Learns neighbour weights
- Limitations (our assessment): Static
- Relation to this project: Static baseline

### Yaniv Romano et al. (2019). Conformalized Quantile Regression

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.1905.03222

- Modules: 05
- Objective: Adaptive-width prediction intervals
- Data: Regression benchmarks
- Method: Conformalized quantile regression
- Findings: Finite-sample coverage under exchangeability
- Limitations (our assessment): Exchangeability does not hold for our time-ordered panel
- Relation to this project: Interval method in module 05

### Isaac Gibbs and Emmanuel Candès (2021). Adaptive Conformal Inference Under Distribution Shift

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.2106.00170

- Modules: 05
- Objective: Coverage under distribution shift
- Data: Online sequences
- Method: Adaptive conformal inference
- Findings: Long-run coverage by updating the miscoverage level
- Limitations (our assessment): Needs feedback; ours arrives only after the horizon
- Relation to this project: Interval method in module 05 (delayed feedback variant)

### David Roxbee Cox (1972). Regression Models and Life-Tables

Journal of the Royal Statistical Society Series B (Statistical Methodology). https://doi.org/10.1111/j.2517-6161.1972.tb00899.x

- Modules: 03
- Objective: Regression for censored times
- Data: Methodological
- Method: Proportional hazards model
- Findings: Foundational method
- Limitations (our assessment): Proportional hazards must be checked
- Relation to this project: Module 03

### Chuan Guo et al. (2017). On Calibration of Modern Neural Networks

arXiv preprint (first posted year shown). https://doi.org/10.48550/arXiv.1706.04599

- Modules: 01,05
- Objective: Probability calibration of classifiers
- Data: Image and text classification
- Method: Calibration diagnostics, temperature scaling
- Findings: Modern networks can be miscalibrated
- Limitations (our assessment): Not citation data
- Relation to this project: Motivates calibration reporting

### Andrew Julian Vickers and Elena B. Elkin (2006). Decision Curve Analysis: A Novel Method for Evaluating Prediction Models

Medical Decision Making. https://doi.org/10.1177/0272989x06295361

- Modules: 09
- Objective: Evaluate prediction models by decision consequences
- Data: Methodological
- Method: Decision curve analysis
- Findings: Net benefit across thresholds
- Limitations (our assessment): Utility weights are implicit
- Relation to this project: Module 09 decision curves

### Nils Reimers and Iryna Gurevych (2019). Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks

Conference on Empirical Methods in Natural Language Processing (EMNLP). https://doi.org/10.18653/v1/d19-1410

- Modules: 07,08
- Objective: Efficient sentence embeddings
- Data: Sentence similarity benchmarks
- Method: Siamese BERT networks
- Findings: Fast semantic search
- Limitations (our assessment): Similarity is not identity or reliance
- Relation to this project: Embedding baseline in modules 07 and 08
