"""Single source for the text of the ten research modules.

Prose lives here; every number is read from the experiment registry at build time by the `findings` functions.
"""
from __future__ import annotations

from research.shared.common import registry

PROGRAM = "Beyond Retraction: Computational Modeling of the Persistence, Propagation, and Scientific Influence of Retracted Publications"
DONE, REVIEW = "Evaluation completed", "Requires manual review"


def result(module: str, name: str) -> dict:
    for rec in reversed(registry()):
        if rec["module"] == module and rec["name"] == name and rec["status"] == "completed":
            return rec["results"]
    raise FileNotFoundError(f"no completed run {module}/{name}")


def ci(pair, d=3) -> str:
    return f"95% CI {pair[0]:.{d}f} to {pair[1]:.{d}f}"


def pct(x) -> str:
    return f"{100 * x:.0f}%"


# --------------------------------------------------------------------------- findings (numbers from the registry)
def f01():
    r = result("module_01", "persistence_classification")["horizons"]
    out = []
    for h in ("6", "12", "24"):
        x = r[h]
        best, rate = x["selected_on_validation"], x["models"]["rate"]
        m = x["models"][best]
        d = x["versus_rate_baseline"]
        out.append(f"{h} months: the model selected on validation data ({best.replace('_', ' ')}) reached PR-AUC {m['pr_auc']:.3f} against "
                   f"{rate['pr_auc']:.3f} for the citation-rate baseline (prevalence {m['prevalence']:.3f}); Brier score difference "
                   f"{d['brier_selected_minus_rate']:+.4f} ({ci(d['ci95'], 4)}; negative favours the model).")
    return out


def f02():
    r = result("module_02", "citation_intent")
    m = r["methods"]
    sel = r["selected_on_dev"]
    share = r["applied_to_corpus"]["share_by_label"]
    return [f"On the SciCite test set (n={r['test_n']}), macro-F1 was {m[sel]['macro_f1']:.3f} ({ci(m[sel]['macro_f1_ci95'])}) for the model selected on the "
            f"development set ({sel.replace('_', ' ')}), {m['scibert_logistic']['macro_f1']:.3f} for frozen SciBERT with logistic regression and "
            f"{m['majority']['macro_f1']:.3f} for the majority class. {r['train_removed_for_document_overlap']} training sentences were removed "
            "because their source document also appears in development or test data.",
            f"Applied to {r['applied_to_corpus']['passages']} citing passages of this corpus, the SciBERT model labelled {pct(share['background'])} background, "
            f"{pct(share['result'])} result comparison and {pct(share['method'])} method use. These labels are machine output and have not been validated on this corpus.",
            "No human annotation has been carried out yet, so nothing is reported about critical, supportive or retraction-acknowledging citations."]


def f03():
    r = result("module_03", "survival")
    t, rr = r["time_to_first"], {x["bin"]: x for x in r["intensity"]["rate_ratio_case_vs_control"]}
    h = r["chronological_holdout"]["cox"]
    y1 = h["brier_by_year"]["1.0"]
    return [f"{t['events']} of {t['n']} papers were cited again after retraction. Median time to the first such citation was {12 * t['median_years']:.1f} months; "
            f"{pct(t['cited_within_1y'])} were cited within one year and {pct(t['cited_within_2y'])} within two.",
            f"Citation rate of retracted papers relative to matched controls ({r['intensity']['pairs']} pairs): {rr[0.0]['rate_ratio']:.2f} "
            f"({ci([rr[0.0]['lower'], rr[0.0]['upper']], 2)}) in the first six months, {rr[2.0]['rate_ratio']:.2f} at 2-3 years and "
            f"{rr[5.0]['rate_ratio']:.2f} ({ci([rr[5.0]['lower'], rr[5.0]['upper']], 2)}) at 5-7 years.",
            f"On later retractions held out in time (n={r['chronological_holdout']['test_n']}), the Cox model had C-index {h['c_index']:.3f} and a one-year "
            f"Brier score of {y1['model']:.3f} against {y1['no_covariate_reference']:.3f} without covariates."]


def f04():
    r = result("module_04", "heterogeneity")
    allm = r["matched"][0]
    terms = {t["term"]: t for t in r["negative_binomial"]["terms"]}
    sig = [f"{k} {v['rate_ratio']:.2f} (q={v['q_bh']:.3f})" for k, v in terms.items()
           if k in ("B/T", "BLS", "ENV", "HUM", "PHY", "SOC") and v["q_bh"] < 0.05]
    return [f"Matched difference-in-differences over four years ({allm['pairs']} pairs): the retracted-to-control ratio of citation change was "
            f"{allm['ratio_of_ratios']:.3f} (p={allm['p']:.2f}). The data do not show an average effect of retraction on the citation trend in this window.",
            "Discipline differences in post-retraction citation counts relative to health sciences that survived the multiplicity correction: "
            + (", ".join(sig) if sig else "none") + " (rate ratios).",
            f"Restricting to controls in the same field ({r['matched_same_field_only']['pairs']} pairs) gave {r['matched_same_field_only']['ratio_of_ratios']:.3f} "
            f"(p={r['matched_same_field_only']['p']:.2f}). Between-field variance explained a small share of variation (ICC {r['multilevel']['icc']:.3f})."]


def f05():
    r = result("module_05", "count_intervals")["horizons"]
    out = []
    for h in ("6", "12", "24"):
        x = r[h]
        best = x["selected_on_validation"]
        iv = x["intervals"]
        out.append(f"{h} months: {best.replace('_', ' ')} mean absolute error {x['point'][best]['mae']:.2f} citations (rate baseline "
                   f"{x['point']['rate']['mae']:.2f}). Empirical coverage of nominal 90% intervals: split conformal {pct(iv['split_conformal']['coverage'])}, "
                   f"conformalized quantile regression {pct(iv['conformalized_quantile']['coverage'])}, uncalibrated quantile regression "
                   f"{pct(iv['quantile_regression']['coverage'])}.")
    out.append("Coverage is an empirical measurement on this test period, not a guarantee: the panel is time-ordered, so exchangeability does not hold. "
               "At 24 months adaptive conformal equals split conformal because no test outcome becomes observable before the last test cutoff.")
    return out


def f06():
    r = result("module_06", "pathways")
    c = {x["metric"]: x for x in r["compared"]}
    mix = r["field_mixing"]["case"]
    return [f"{r['pairs_drawn']} matched pairs drawn from {r['pairs_eligible']} eligible: median records at two hops {c['n2']['retracted_median']:.0f} "
            f"(retracted) against {c['n2']['control_median']:.0f} (control), mean difference {c['n2']['mean_difference']:.0f}, q={c['n2']['q_bh']:.3f}; "
            f"at three hops {c['n3']['retracted_median']:.0f} against {c['n3']['control_median']:.0f}, q={c['n3']['q_bh']:.3f}.",
            f"Cross-field links were less frequent than under shuffled field labels in both arms (retracted: {mix['observed_cross_field_link_share']:.3f} "
            f"observed, {mix['shuffled_label_share']:.3f} shuffled).",
            "A larger two- or three-hop neighbourhood is reachability in a citation graph. It does not show that any claim travelled along those paths."]


def f07():
    r = result("module_07", "reference_resolution")
    b = result("module_07", "browser_eval")["all"]
    f1 = {k: v["sets"]["real_all"]["f1"] for k, v in r["methods"].items()}
    return [f"On {r['queries']['real_all']} real reference strings (index of {r['index_size']:,} retracted works), F1 was {f1['logistic_full']:.3f} for the "
            f"logistic re-ranker, {f1['lightgbm_rerank']:.3f} for LightGBM, {f1['char_tfidf']:.3f} for character TF-IDF, {f1['embedding']:.3f} for sentence "
            f"embeddings, {f1['fuzzy']:.3f} for fuzzy title matching and {f1['exact_title']:.3f} for exact title matching.",
            f"The matcher shipped in the browser: precision {b['precision']:.3f}, recall {b['recall']:.3f}, F1 {b['f1']:.3f}, false-positive rate "
            f"{b['false_positive_rate']:.3f} (n={b['n']}).",
            "A match means the reference looks like a work listed as retracted. It must be confirmed against the retraction notice before acting."]


def f08():
    r = result("module_08", "candidate_claim_links")
    a, b = r["methods"]["minilm"], r["methods"]["tfidf"]
    d = a["post_minus_pre_retraction_similarity"]
    return [f"{r['claims']} claim sentences from {r['papers_with_claims']} abstracts were linked to {r['passages_linked']} citing passages. "
            "Zero links have been verified by a person.",
            f"Sanity check: a passage scored higher against the claims of the paper it cites than against claims of other same-domain retracted papers in "
            f"{pct(a['own_vs_same_domain_control']['probability_own_is_higher'])} of comparisons with sentence embeddings and "
            f"{pct(b['own_vs_same_domain_control']['probability_own_is_higher'])} with TF-IDF. This shows topical signal only.",
            f"Similarity after versus before retraction differed by {d['difference']:+.3f} ({ci(d['ci95'])}); no change is detectable, and similarity is not reliance."]


def f09():
    r = result("module_09", "early_warning")["cells"]
    out = []
    for key, label in (("elevated@0", "Elevated citation, alert at retraction"), ("sustained@0", "Sustained citation, alert at retraction"),
                       ("elevated@6", "Elevated citation, alert six months after"), ("occurrence@0", "Any citation, alert at retraction")):
        x = r[key]
        s = x["sets"][x["selected_set"]]
        meta = x["sets"]["metadata_only"]
        out.append(f"{label}: PR-AUC {s['pr_auc']:.3f} with the {x['selected_set'].replace('_', ' ')} features against {meta['pr_auc']:.3f} with metadata only "
                   f"(prevalence {x['test_prevalence']:.3f}, test n={x['test']}); combined-minus-metadata difference "
                   f"{x['combined_minus_metadata_pr_auc']:+.3f} ({ci(x['combined_minus_metadata_ci95'])}).")
    out.append("Citation history carries most of the signal where the outcome is not near-universal. An alert concerns a paper's future citations, never a person.")
    return out


def f10():
    r = result("module_10", "temporal_graph_benchmark")
    link = result("module_10", "link_prediction")
    out = []
    for h in ("6", "12", "24"):
        m = r["horizons"][h]["models"]
        graph = [n for n in ("graphsage", "gat", "tgat_style", "tgn", "evolvegcn_o")]
        best = min(graph, key=lambda n: m[n]["any"]["brier"])
        out.append(f"{h} months, any new citation: best graph model {best} PR-AUC {m[best]['any']['pr_auc']:.3f}, random forest "
                   f"{m['random_forest']['any']['pr_auc']:.3f}. Count error (MAE): best graph model {min(m[n]['count']['mae'] for n in graph):.2f}, "
                   f"random forest {m['random_forest']['count']['mae']:.2f}.")
    p = link["paired"]["tgn_plus_pair_minus_mlp_pair_only"]
    out.append("Graph and temporal-graph models did not give a consistent gain over tabular models on citation occurrence, and had higher count error. "
               "The count comparison is partly confounded by the loss: the tree models were fitted to log counts, the neural models with a Poisson loss.")
    out.append(f"Edge prediction (rank the cited paper among 101): LightGBM MRR {link['models']['lightgbm']['mrr']:.3f}, MLP on pair features "
               f"{link['models']['mlp_pair_only']['mrr']:.3f}, the same with TGN embeddings {link['models']['tgn_plus_pair']['mrr']:.3f} "
               f"(TGN minus MLP {p['mrr_difference']:+.3f}, {ci(p['ci95'])}), popularity {link['models']['popularity_24m']['mrr']:.3f}, "
               f"chance {link['chance_mrr']:.3f}.")
    return out


# --------------------------------------------------------------------------- prose
CORPUS = ("A stratified random sample of 414 retracted papers (retraction dates taken from Retraction Watch first), their citing records from OpenAlex, "
          "and matched non-retracted controls. Hand-picked showcase cases are excluded from all inference. Outcome data are treated as complete up to 30 June 2026.")
CHRONO = ("Chronological, purged splits: a training outcome window must close before 30 June 2017, validation before 30 June 2020, calibration before "
          "30 June 2023; test cutoffs start on 30 June 2023. No feature uses a record dated after its cutoff (automated tests).")
ETHICS = ("Retraction does not imply misconduct; a citation does not imply endorsement; an indirect path does not imply propagation; a semantic match does "
          "not imply reliance; a prediction is not a judgement about any author. No ranking of individuals or institutions is produced.")

MODULES = [
 {"id": "01", "slug": "persistence", "app": "Persistence Predictor", "status": DONE, "findings": f01, "command": "python3 -m research.module_01.run",
  "title": "Predicting whether retracted publications keep being cited",
  "title_id": "Memprediksi apakah publikasi yang ditarik tetap disitasi",
  "motivation": "Editors and database maintainers could direct correction effort to the retracted papers most likely to keep being cited.",
  "gap": "Published work describes determinants of post-retraction citation; a chronologically split, calibrated prediction benchmark was not found in a targeted search.",
  "rqs": ["How well can a new citation within 6, 12 and 24 months be predicted from information available at the cutoff?",
          "Do learned models improve on the recent citation rate?"],
  "hypotheses": ["H1: models using history and metadata have lower Brier score than the citation-rate baseline."],
  "data": CORPUS + " One row per paper and half-year cutoff (dataset E).", "methods": "Binary classification per horizon; Platt calibration.",
  "baselines": "Recent citation rate; logistic regression; random forest; XGBoost; LightGBM.",
  "config": "Hyperparameters chosen on validation Brier score; seed fixed in the registry.", "splits": CHRONO,
  "statistics": "PR-AUC, ROC-AUC, macro-F1, Brier, calibration error; paired bootstrap over papers against the rate baseline.",
  "uncertainty": "Paper-cluster bootstrap intervals; reliability curves.",
  "discussion": "Recent citation rate is already a strong predictor. Learned models add a small, consistent improvement in probability accuracy.",
  "limitations": ["Test papers also appear in earlier cutoffs (temporal, not paper, split); unseen-paper results are reported separately.",
                  "Venue open-access status and domain are present-day metadata.", "The graph models asked for in this module are evaluated in module 10."],
  "figures": ["m01_calibration", "m01_brier_12m"], "tables": ["m01_model_comparison"],
  "refs": ["enduring2026", "hsiao2022", "hamilton2017", "velickovic2018", "guo2017"]},
 {"id": "02", "slug": "intent", "app": "Citation Intent Inspector", "status": REVIEW, "findings": f02,
  "command": "python3 -m research.module_02.run", "title": "Citation intent in sentences that cite retracted publications",
  "title_id": "Niat sitasi pada kalimat yang menyitasi publikasi yang ditarik",
  "motivation": "Counting citations does not tell whether a retracted paper is used as evidence, criticised or acknowledged as retracted.",
  "gap": "Large context analyses exist; automatic labels for retraction-specific intents need a human-annotated benchmark, which does not exist here yet.",
  "rqs": ["How do transparent baselines and a frozen scientific language model compare on general citation intent?",
          "Which intents occur in citations of retracted papers? (cannot be answered until annotation is complete)"],
  "hypotheses": ["H1: frozen SciBERT features outperform bag-of-words baselines on macro-F1."],
  "data": "SciCite (three general intent classes; licence not stated, not redistributed) for training and testing; 1,243 passages from PMC open-access "
          "CC BY / CC0 research articles that cite papers of the study sample (dataset C); 178 passages, stratified by rule label, for double annotation.",
  "methods": "Multi-class classification; section ablation; abstention by confidence threshold.",
  "baselines": "Majority class; TF-IDF with logistic regression, linear SVM and Naive Bayes; frozen SciBERT with logistic regression; rule classifier for the eight project labels.",
  "config": "Model and regularisation chosen on the SciCite development set.",
  "splits": "SciCite published splits with training sentences removed when their document occurs in development or test data.",
  "statistics": "Macro and micro F1, per-class precision and recall, confusion matrix, expected calibration error, bootstrap intervals.",
  "uncertainty": "Confidence-coverage (abstention) table.",
  "discussion": "H1 is not supported for the frozen encoder: simple models matched it. Fine-tuning was not attempted (no GPU). Transfer to this corpus is untested.",
  "limitations": ["SciCite labels are not the eight project labels and are not about retraction.", "Until 2027-01-02 the passage set also held retraction notices and hand-picked showcase papers; it was restricted and the module rerun.", "No human annotation or inter-annotator agreement yet.",
                  "Context-window ablation was not possible: SciCite supplies single sentences."],
  "figures": ["m02_macro_f1_scicite"], "tables": ["m02_scicite_results"],
  "refs": ["cohan2019", "beltagy2019", "jurgens2018", "hsiao2022", "barilan2017", "schneider2020"]},
 {"id": "03", "slug": "survival", "app": "Citation Survival Lab", "status": DONE, "findings": f03, "command": "python3 -m research.module_03.run",
  "title": "Temporal dynamics of citation after retraction", "title_id": "Dinamika waktu sitasi setelah penarikan",
  "motivation": "Time to the next citation and the decay of citation rate show how quickly a retraction is absorbed.",
  "gap": "Lifespans and Wikipedia repair times have been studied; recurrent-event modelling with a matched baseline is a narrower, incremental question.",
  "rqs": ["How soon after retraction does the next citation arrive?", "Which characteristics are associated with that time?",
          "How does the citation rate compare with matched controls over time?"],
  "hypotheses": ["H1: more heavily cited papers are cited again sooner.", "H2: the retracted-to-control rate ratio falls with time since retraction."],
  "data": CORPUS, "methods": "Kaplan-Meier; Cox proportional hazards with Schoenfeld checks; accelerated failure time models; Prentice-Williams-Peterson gap-time model; rate ratios against controls.",
  "baselines": "No-covariate Kaplan-Meier prediction.", "config": "Models listed in the registry record.",
  "splits": "Explanatory models use all papers; predictive accuracy uses earlier retractions for fitting and later retractions for testing.",
  "statistics": "Log-rank test; hazard ratios with intervals; C-index and time-dependent Brier score.",
  "uncertainty": "Confidence bands; paper-level bootstrap for rates.",
  "discussion": "Most retracted papers are cited again within a year, so timing is more informative than occurrence. H1 is supported for the pre-retraction citation rate; the total count is associated only in the recurrent-event model. H2 is supported descriptively: the rate ratio starts above one and ends below it.",
  "limitations": ["The proportional-hazards assumption is violated for one domain term.", "About 15% of dates are 1 January, which suggests year-only dates at source.",
                  "Online-first and issue dates differ, so some early 'post-retraction' citations were written before the notice."],
  "figures": ["m03_km_first_citation", "m03_intensity_case_control"], "tables": ["m03_cox_terms", "m03_rate_ratios"],
  "refs": ["cox1972", "lifespan2026", "wikipedia2025", "hsiao2022"]},
 {"id": "04", "slug": "disciplines", "app": "Disciplinary Retraction Atlas", "status": DONE, "findings": f04, "command": "python3 -m research.module_04.run",
  "title": "Disciplinary heterogeneity in citation of retracted publications", "title_id": "Perbedaan antar disiplin dalam sitasi publikasi yang ditarik",
  "motivation": "A single remedy may not fit fields with different citation cultures.",
  "gap": "Disciplinary differences are documented; this is a small matched replication-type analysis.",
  "rqs": ["Do post-retraction citation counts differ between domains after adjustment?", "Does the retraction effect relative to controls differ between domains?"],
  "hypotheses": ["H1: domains differ in adjusted post-retraction citation counts.", "H2: retraction lowers citation relative to matched controls."],
  "data": CORPUS + " Four-year windows before and after the event.",
  "methods": "Negative binomial regression; multilevel model with fields as groups; matched difference-in-differences.",
  "baselines": "Matched controls (same venue, year, type and prior citation level).", "config": "Fixed specification; Benjamini-Hochberg correction.",
  "splits": "Not a prediction task.", "statistics": "Rate ratios, ratio of ratios, standardised effects, q-values, intraclass correlation.",
  "uncertainty": "Confidence intervals on every estimate.",
  "discussion": "H1 is partly supported; H2 is not supported on average in this sample, which is too small to exclude effects of a few percent in either direction.",
  "limitations": ["Controls are not matched on field.", "Small cells for some domains, humanities especially.", "Observational; no causal claim."],
  "figures": ["m04_matched_did", "m04_mean_post_citations"], "tables": ["m04_descriptive", "m04_negative_binomial", "m04_matched"],
  "refs": ["lu2013", "azoulay2015", "furman2012", "lifespan2026"]},
 {"id": "05", "slug": "forecast", "app": "Uncertainty Forecast Lab", "status": DONE, "findings": f05, "command": "python3 -m research.module_05.run",
  "title": "Uncertainty-aware forecasting of post-retraction citation counts", "title_id": "Peramalan jumlah sitasi pasca-penarikan dengan ketidakpastian",
  "motivation": "A point forecast without a stated uncertainty invites over-confidence.",
  "gap": "No prior study of prediction intervals for this quantity was found in a targeted search; the methods themselves are standard.",
  "rqs": ["Which point model forecasts counts best?", "Which interval methods keep close to nominal coverage on a later period?"],
  "hypotheses": ["H1: conformal calibration brings quantile intervals closer to nominal coverage."],
  "data": CORPUS + " Dataset E.", "methods": "Rate, Poisson, negative binomial, random forest and boosting point models; parametric, quantile, bootstrap and conformal intervals.",
  "baselines": "Recent citation rate.", "config": "Nominal coverage 90% (80% also in the registry).", "splits": CHRONO,
  "statistics": "MAE, RMSE, coverage, width, interval score; coverage by year and domain.", "uncertainty": "Bootstrap intervals on coverage and error.",
  "discussion": "H1 is supported: raw quantile intervals under-cover and calibration repairs most of it. Coverage is lower for highly cited rows.",
  "limitations": ["Exchangeability does not hold.", "Coverage for high counts is well below nominal for some methods.", "Adaptive method has delayed feedback."],
  "figures": ["m05_coverage_12m"], "tables": ["m05_point_forecasts", "m05_intervals"], "refs": ["romano2019", "gibbs2021", "guo2017"]},
 {"id": "06", "slug": "pathways", "app": "Ghost Propagation Map", "status": DONE, "findings": f06, "command": "python3 -m research.module_06.run",
  "title": "Indirect citation pathways around retracted publications", "title_id": "Jalur sitasi tak langsung di sekitar publikasi yang ditarik",
  "motivation": "Work that cites a citing work never sees the retraction notice.",
  "gap": "A single-case study found no indirect propagation; a network-scale preprint reports indirect harm. The question is open.",
  "rqs": ["Are two- and three-hop neighbourhoods of retracted papers larger than those of matched controls?"],
  "hypotheses": ["H1: retracted papers and controls differ in neighbourhood size and field mixing."],
  "data": "40 matched pairs with time-respecting citation paths to three hops.", "methods": "Time-respecting breadth-first expansion; paired comparisons; label-shuffling null for field mixing.",
  "baselines": "Matched controls; shuffled field labels.", "config": "Caps on hop expansion recorded in the registry.", "splits": "Not a prediction task.",
  "statistics": "Paired permutation tests, standardised differences, Benjamini-Hochberg.", "uncertainty": "Bootstrap intervals over pairs.",
  "discussion": "H1 is supported for size at two and three hops. Larger neighbourhoods may reflect the kind of work the retracted paper attracted. Claim content along paths was not examined.",
  "limitations": ["40 pairs.", "Expansion is capped for very highly cited records.", "Controls are not matched on field."],
  "figures": ["m06_standardised_differences"], "tables": ["m06_paired_comparison"], "refs": ["vandervet2016", "harm2025", "azoulay2015", "schneider2020"]},
 {"id": "07", "slug": "references", "app": "Reference Shield Pro", "status": DONE, "findings": f07, "command": "python3 -m research.module_07.run",
  "title": "Detecting references to retracted publications", "title_id": "Mendeteksi referensi ke publikasi yang ditarik",
  "motivation": "Authors need to know before submission whether a reference list contains retracted work, including entries without a DOI.",
  "gap": "Reference-checking tools exist; no novelty is claimed.",
  "rqs": ["How much do re-ranking models add over exact and fuzzy matching on noisy references?"],
  "hypotheses": ["H1: a learned re-ranker has higher F1 than fuzzy title matching."],
  "data": "63,372 retracted works; synthetic perturbed queries for fitting; 1,801 real reference strings (with negatives) for testing (dataset G).",
  "methods": "Candidate retrieval followed by scoring; thresholds chosen on validation queries.",
  "baselines": "Exact DOI, exact title, fuzzy, BM25, character TF-IDF, sentence embeddings, logistic and LightGBM re-rankers.",
  "config": "Thresholds frozen before testing.", "splits": "Models fitted on synthetic queries; real references only used for testing.",
  "statistics": "Precision, recall, F1, false-positive rate; paired bootstrap against fuzzy matching.", "uncertainty": "Bootstrap intervals.",
  "discussion": "H1 is supported. A small logistic model is enough to run entirely in the browser.",
  "limitations": ["PDF and DOI extraction are not separately evaluated.", "Real references contain no DOI-only cases, so exact DOI scores zero there by construction.",
                  "The browser threshold was chosen on synthetic validation data."],
  "figures": ["m07_f1_real_references"], "tables": ["m07_reference_resolution"], "refs": ["reimers2019"]},
 {"id": "08", "slug": "claims", "app": "Scientific Claim Tracker", "status": REVIEW, "findings": f08, "command": "python3 -m research.module_08.run",
  "title": "Tracing claims of retracted publications in citing sentences", "title_id": "Menelusuri klaim publikasi yang ditarik pada kalimat penyitasi",
  "motivation": "What matters is whether a withdrawn claim is still being relied on, not only whether the paper is cited.",
  "gap": "Claim networks have been built manually; automatic reliance detection for retracted claims is unvalidated.",
  "rqs": ["Can citing passages be linked to candidate claims for efficient human review?", "Does reliance change after retraction? (needs verified labels)"],
  "hypotheses": ["H1: passages are more similar to claims of the paper they cite than to claims of other retracted papers in the domain."],
  "data": "Claim sentences from abstracts (OpenAlex) and citing passages from dataset C; claim graph (dataset F).",
  "methods": "Cue-phrase claim selection; TF-IDF and sentence-embedding similarity; heterogeneous graph export.",
  "baselines": "Claims of other same-domain retracted papers.", "config": "Up to three claim sentences per abstract.", "splits": "Not a prediction task.",
  "statistics": "Probability that the own-paper claim scores higher; cluster bootstrap.", "uncertainty": "Bootstrap intervals; all links flagged unverified.",
  "discussion": "H1 is supported, which only justifies using the links to order a human review. NLI, relation extraction and graph neural networks were not run.",
  "limitations": ["No verified labels, so no accuracy can be reported.", "Abstract sentences are a weak proxy for claims.", "A passage may cite a paper for something not in its abstract."],
  "figures": ["m08_own_vs_control"], "tables": ["m08_similarity_checks"], "refs": ["greenberg2009", "wadden2020", "reimers2019", "continue2024"]},
 {"id": "09", "slug": "early-warning", "app": "Ghost Early Warning", "status": DONE, "findings": f09, "command": "python3 -m research.module_09.run",
  "title": "Early warning of continued citation after retraction", "title_id": "Peringatan dini sitasi yang berlanjut setelah penarikan",
  "motivation": "Limited correction effort is best spent soon after retraction.",
  "gap": "Retraction prediction exists; early warning of post-retraction citation is a different target with no direct precedent found in a targeted search.",
  "rqs": ["At retraction and 1, 3 and 6 months later, can elevated or sustained citation be anticipated?", "Which feature groups carry the signal?"],
  "hypotheses": ["H1: citation history adds discrimination beyond metadata."],
  "data": CORPUS + " Dataset H.", "methods": "Binary classification per outcome and cutoff offset; feature-group ablation; alert budgets.",
  "baselines": "Metadata only; logistic regression, random forest, XGBoost, LightGBM.", "config": "Model chosen by grouped cross-validation on training data.",
  "splits": "Train: retractions up to 2017 (outcomes observed); test: retractions from 2020.",
  "statistics": "PR-AUC, recall and precision at alert budgets, false-alert rate, calibration, decision curves, lead time.",
  "uncertainty": "Paper bootstrap intervals; per-alert score with a stated horizon and model version.",
  "discussion": "H1 is supported for elevated and sustained citation and not for mere occurrence, which is nearly universal.",
  "limitations": ["About 200 training and 124-151 test papers.", "'Elevated' is defined from the training distribution.", "Scores are estimates about papers, never about people."],
  "figures": ["m09_decision_curve_sustained"], "tables": ["m09_early_warning"], "refs": ["predict2025", "vickers2006", "enduring2026"]},
 {"id": "10", "slug": "graph-benchmark", "app": "Temporal Graph Benchmark Lab", "status": DONE, "findings": f10,
  "command": "python3 -m research.module_10.run && python3 -m research.module_10.link",
  "title": "A temporal graph benchmark for citation after retraction", "title_id": "Benchmark graf temporal untuk sitasi setelah penarikan",
  "motivation": "Graph models are often proposed for citation data without comparison with strong tabular baselines.",
  "gap": "Temporal graph benchmarks exist for other domains; one for citation after retraction was not found in a targeted search.",
  "rqs": ["Do static or temporal graph models beat tabular models on the same rows?", "Do edge timestamps and node memory matter?",
          "Which retracted paper does a new citing record cite?"],
  "hypotheses": ["H1: temporal graph models beat static and tabular models."],
  "data": "Graph of 17,058 nodes and 32,165 dated edges; same rows and splits as module 01; direct citations for edge prediction.",
  "methods": "GraphSAGE, GAT, TGAT-style, TGN, EvolveGCN-O; five seeds (three for ablations); any-citation, count, new-field and edge tasks.",
  "baselines": "Rate, logistic regression, random forest, LightGBM; popularity and recency for edges.",
  "config": "Hidden size 16; early stopping on validation; negative sampling of 50 recently active and 50 random candidates.", "splits": CHRONO,
  "statistics": "PR-AUC, Brier, MAE, MRR, Hits@k; paired paper-bootstrap loss differences; seed standard deviations.",
  "uncertainty": "Bootstrap intervals and seed spread. Many comparisons are reported without a family-wise correction.",
  "discussion": "H1 is not supported. On data of this size, tabular features of citation history capture what the graph models learn.",
  "limitations": ["Small graph; results may not carry over to larger ones.", "TGAT-style and EvolveGCN-O are re-implementations, not authors' code.",
                  "TGN trained on node labels rather than pretrained on edges.", "Little hyperparameter search.",
                  "Count losses differ between neural and tree models."],
  "figures": ["m10_pr_auc_12m"], "tables": ["m10_benchmark", "m10_link_prediction"],
  "refs": ["rossi2020", "xu2020", "pareja2020", "hamilton2017", "velickovic2018", "huang2023"]},
]

OVERLAP = [
    ("01 and 10", "Merge the graph-model part of 01 into 10: same rows, same splits. 01 stays the tabular study."),
    ("01 and 09", "Keep separate: 09 works at fixed points after retraction with alert budgets; report shared features once."),
    ("01 and 05", "Consider one paper: classification (01) and counts with intervals (05) share data and splits."),
    ("02 and 08", "Sequential: 08 needs the human labels of 02. One annotation campaign should cover both."),
    ("03 and 04", "Could be one descriptive paper; they share the corpus and the matched controls."),
]
