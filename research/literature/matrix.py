"""Literature matrix: bibliographic fields come from the verified records; the summaries are paraphrases of the
retrieved abstracts (not of full texts), and the limitations and relationship columns are this project's assessment.

Scope: a targeted search (web search + OpenAlex lookups on the module topics), NOT a systematic review.
"""
from __future__ import annotations

import json

import pandas as pd

from research.shared.common import ROOT

# key: (modules, objective, data, method, findings, limitations, relationship)
NOTES = {
 "hsiao2022": ("01,02,03", "Trace how retracted biomedical papers are cited over time and in context", "7,813 PubMed retracted papers; 48,134 contexts from PMC open access", "Database-wide temporal and context analysis", "Citation continued after retraction; 5.4% of 13,252 post-retraction contexts acknowledged it", "Biomedicine and open-access full text only; abstract reports no predictive model", "Closest large-scale precedent for modules 02 and 03; our corpus is much smaller"),
 "schneider2020": ("02,06", "Follow long-term citation of one falsified clinical trial", "148 direct and 2,542 second-generation citations", "Network, context and status-visibility analysis", "Uncritical positive citation continued eleven years after retraction", "Single case", "Motivates second-hop analysis and status checking"),
 "barilan2017": ("02", "Classify how recently retracted articles are cited", "238 citing documents of ScienceDirect articles retracted in 2014", "Manual context classification (positive/negative/neutral)", "Most citations were positive despite visible notices", "One publisher; highly cited subset", "Human-coded precedent for the categories of module 02"),
 "lu2013": ("04", "Measure spillover of a retraction to authors' earlier work", "Web of Science", "Matched controls, citation counts", "Prior publications lose citations unless the error was self-reported", "Studies authors' other papers, not the retracted paper itself", "Design precedent for matched comparison"),
 "azoulay2015": ("04,06", "Effect of retractions on related literature", "Over 1,100 retractions and related articles", "Difference-in-differences against controls", "Related articles lose 5-10% of citation rate, more after misconduct", "Biomedical focus; neighbours defined by intellectual proximity", "Proximity is not reliance; informs module 06 wording"),
 "furman2012": ("04", "Retraction as governance of knowledge", "Not summarised: no abstract in the retrieved record", "Not summarised", "Not summarised", "Read the full text before citing any finding", "Cited as background only"),
 "greenberg2009": ("08", "How citation patterns create unfounded authority for a claim", "242 papers and 675 citations on one biomedical belief", "Claim-specific citation network", "Bias, amplification and invention produced unsupported authority", "One claim, manual construction", "Template for the claim graph of module 08"),
 "vandervet2016": ("06", "Test whether indirect citations carry a retracted result further", "Full citation network of one retracted Nature article", "Manual case study", "Direct citations propagated the result; indirect ones did not in this case", "Single case", "Counter-evidence: reachability must not be read as propagation"),
 "enduring2026": ("01,04", "Determinants of post-retraction citation in three disciplines", "531 Retraction Watch articles", "Self-controlled case series, negative binomial regression", "Journal prestige and institutional rank associated with more post-retraction citations", "Three disciplines; explanatory, not out-of-time prediction", "Closest determinant study; our module 01 adds chronological evaluation"),
 "continue2024": ("02,08", "Why some retracted articles keep being cited", "Selected case publications", "NLP and close reading of contexts", "Continued citation does not necessarily perpetuate epistemic harm", "Small qualitative sample", "Supports our rule that citation is not endorsement"),
 "harm2025": ("06", "Quantify harm from retracted papers along indirect citation paths", "Retraction Watch-based citation network", "Citation-based harm framework up to six steps", "Authors report greater effects on indirectly citing papers", "Preprint; harm is inferred from citation metrics", "Contrasts with vandervet2016; our module 06 stays descriptive"),
 "wikipedia2025": ("03", "Time to repair of retracted citations on Wikipedia", "1,181 Wikipedia citations of retracted papers", "Survival analysis", "Problematic citations persisted a median 5.8 years", "Wikipedia, not scholarly articles", "Survival-analysis precedent with a different event"),
 "lifespan2026": ("03,04", "Citation impact and lifespan of retracted papers by topic", "Over 50,000 retracted Web of Science articles", "Descriptive lifespan framework", "Skewed citation; clinical and life science sustain it longer", "Descriptive", "Much larger descriptive baseline for modules 03 and 04"),
 "predict2025": ("09", "Predict which articles will be retracted", "Retraction Watch with OpenAlex, case-control", "Feature-based and language models", "Modest precision (about 0.68)", "Different target from ours", "Distinct task: we predict citation after retraction, never retraction itself"),
 "cohan2019": ("02", "Citation intent classification", "ACL-ARC and SciCite", "Multitask model with structural scaffolds", "Improved intent classification over prior work", "Three coarse intents; not retraction-specific", "Source of the benchmark used in module 02"),
 "beltagy2019": ("02", "Language model for scientific text", "Scientific corpus pretraining", "BERT pretraining", "Better downstream performance on scientific tasks", "General encoder", "Frozen encoder baseline in module 02"),
 "jurgens2018": ("02", "Framing functions of citations at scale", "NLP papers", "Supervised citation-function classification", "Citation framing relates to later uptake", "One field", "Informs category definitions"),
 "wadden2020": ("08", "Scientific claim verification", "SciFact, 1.4K expert claims", "Retrieve abstracts, label support or refutation, rationales", "Domain adaptation helps", "Claim-evidence, not claim-reliance", "Possible NLI source for module 08; similarity is not reliance"),
 "rossi2020": ("10", "Deep learning on dynamic graphs", "Temporal interaction graphs", "Temporal Graph Networks (memory and graph operators)", "Framework for event-stream graphs", "Designed and evaluated mainly on link and node tasks at larger scale", "TGN model of module 10"),
 "xu2020": ("10", "Inductive learning on temporal graphs", "Temporal graphs", "TGAT: functional time encoding with attention", "Time-aware inductive embeddings", "Our variant is not the authors' code", "Basis of the TGAT-style model"),
 "pareja2020": ("10", "Dynamic graphs without persistent node embeddings", "Dynamic graph benchmarks", "Recurrent evolution of GCN weights", "Adapts to changing graphs", "Discrete snapshots", "EvolveGCN-O re-implemented in module 10"),
 "huang2023": ("10", "Benchmark for temporal graph learning", "TGB datasets", "Standard splits and evaluation protocols", "Reveals strong variation in model ranking", "Domains differ from citation-after-retraction", "Protocol reference for negative sampling and MRR"),
 "hamilton2017": ("01,10", "Inductive node embeddings", "Large graphs", "GraphSAGE neighbour aggregation", "Generalises to unseen nodes", "Static", "Static baseline"),
 "velickovic2018": ("01,10", "Attention on graphs", "Graph benchmarks", "Graph attention layers", "Learns neighbour weights", "Static", "Static baseline"),
 "romano2019": ("05", "Adaptive-width prediction intervals", "Regression benchmarks", "Conformalized quantile regression", "Finite-sample coverage under exchangeability", "Exchangeability does not hold for our time-ordered panel", "Interval method in module 05"),
 "gibbs2021": ("05", "Coverage under distribution shift", "Online sequences", "Adaptive conformal inference", "Long-run coverage by updating the miscoverage level", "Needs feedback; ours arrives only after the horizon", "Interval method in module 05 (delayed feedback variant)"),
 "cox1972": ("03", "Regression for censored times", "Methodological", "Proportional hazards model", "Foundational method", "Proportional hazards must be checked", "Module 03"),
 "guo2017": ("01,05", "Probability calibration of classifiers", "Image and text classification", "Calibration diagnostics, temperature scaling", "Modern networks can be miscalibrated", "Not citation data", "Motivates calibration reporting"),
 "vickers2006": ("09", "Evaluate prediction models by decision consequences", "Methodological", "Decision curve analysis", "Net benefit across thresholds", "Utility weights are implicit", "Module 09 decision curves"),
 "reimers2019": ("07,08", "Efficient sentence embeddings", "Sentence similarity benchmarks", "Siamese BERT networks", "Fast semantic search", "Similarity is not identity or reliance", "Embedding baseline in modules 07 and 08"),
}
GAPS = {
 "01": "Determinant studies of post-retraction citation were found; a chronologically split, calibrated prediction benchmark was not found in this targeted search. That is not proof of novelty.",
 "02": "Large context analyses exist (hsiao2022). A new contribution needs human annotation, which has not been done here.",
 "03": "Survival analysis has been applied to Wikipedia repair and lifespans described; recurrent-event modelling of scholarly citation with a matched baseline is a narrower, incremental question.",
 "04": "Disciplinary differences are already documented; our matched comparison is a small replication-type analysis.",
 "05": "No prior study of prediction intervals for post-retraction citation counts was found in this search; methods are standard.",
 "06": "Prior evidence conflicts (single-case null versus network-scale harm estimates). Our 40 matched pairs cannot settle it.",
 "07": "Reference checking tools and matching methods exist; no novelty is claimed.",
 "08": "Claim networks were built manually (greenberg2009); automated reliance detection for retracted claims remains unvalidated here.",
 "09": "Retraction prediction exists (predict2025); early warning of post-retraction citation is a different target. No direct precedent found in this search.",
 "10": "TGB provides temporal benchmarks in other domains; a citation-after-retraction benchmark was not found in this search.",
}


def main() -> None:
    records = json.loads((ROOT / "data" / "research" / "literature.json").read_text())["records"]
    rows = []
    for key, (modules, objective, data, method, findings, limits, relation) in NOTES.items():
        r = records[key]
        authors = r["authors"][0] + (" et al." if len(r["authors"]) > 2 else (" and " + r["authors"][1] if len(r["authors"]) == 2 else ""))
        rows.append({"key": key, "modules": modules, "authors": authors, "year": r["year"], "title": r["title"], "venue": r["venue"],
                     "doi": r["doi"], "objective": objective, "dataset": data, "method": method, "findings": findings,
                     "limitations_our_assessment": limits, "relationship_our_assessment": relation,
                     "metadata_source": r["source"], "retrieved": r["retrieved"], "read": "abstract only" if r["abstract"] else "metadata only"})
    frame = pd.DataFrame(rows)
    out = ROOT / "reports" / "literature"
    out.mkdir(parents=True, exist_ok=True)
    frame.to_csv(out / "literature_matrix.csv", index=False)
    text = ["# Literature matrix", "", "Targeted search, not a systematic review. Summaries paraphrase abstracts only; verify against full texts before submission.", "",
            "## Research gaps as currently understood", ""] + [f"- **Module {m}.** {g}" for m, g in GAPS.items()] + ["", "## Studies", ""]
    for r in rows:
        text += [f"### {r['authors']} ({r['year']}). {r['title']}", "", f"{r['venue']}. https://doi.org/{r['doi']}", "",
                 f"- Modules: {r['modules']}", f"- Objective: {r['objective']}", f"- Data: {r['dataset']}", f"- Method: {r['method']}",
                 f"- Findings: {r['findings']}", f"- Limitations (our assessment): {r['limitations_our_assessment']}",
                 f"- Relation to this project: {r['relationship_our_assessment']}", ""]
    (out / "literature_matrix.md").write_text("\n".join(text), encoding="utf-8")
    (out / "gaps.json").write_text(json.dumps(GAPS, indent=1))
    print(len(rows))


if __name__ == "__main__":
    main()
