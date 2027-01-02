"""Module 08 (candidate stage only): link claim sentences of retracted papers to sentences that cite them.

Nothing here is verified. A similarity score says two sentences are about similar things; it does not say the
citing authors relied on, accepted or repeated the claim. Verification is manual (review_sheet.csv).

  python3 -m research.module_08.run
"""
from __future__ import annotations

import re

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from pipeline.sg.common import normalize_doi
from pipeline.sg.sample import openalex_by_doi
from research.module_07.methods import Embedder
from research.shared import figures
from research.shared.common import DATA, DATASETS, SEED, cluster_bootstrap, experiment, table
from research.shared.datasets import study_papers

CUES = re.compile(r"\b(we (show|find|found|demonstrate|conclude|suggest|report|reveal|propose|identif\w+)|"
                  r"(these|our|the) (results?|findings?|data|study|observations?) (show|suggest|indicate|demonstrate|reveal|provide|support)\w*|"
                  r"in conclusion|we conclude|conclusions?:|taken together|collectively|thus|therefore)\b", re.I)
MAX_CLAIMS = 3
REUSABLE = re.compile(r"^cc-(by|by-sa|0)$|^public-domain$|^cc0$", re.I)


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z(])", " ".join(text.split()))
    return [p.strip() for p in parts if 40 <= len(p.strip()) <= 600 and not re.search(r"\bretract", p, re.I)]


def claim_sentences(abstract: str) -> list[tuple[str, str]]:
    """Cue-phrase sentences first, otherwise the closing sentences. Returns (sentence, selection rule)."""
    s = sentences(abstract)
    cued = [x for x in s if CUES.search(x)]
    if cued:
        return [(x, "cue_phrase") for x in cued[-MAX_CLAIMS:]]
    return [(x, "closing_sentence") for x in s[-2:]]


def clean(passage: str) -> str:
    return re.sub(r"\[[\d,\s–-]*\]|\(\s*\)", " ", passage)


def main() -> None:
    passages = pd.read_parquet(DATASETS / "C_passages.parquet")
    papers = study_papers()
    passages = passages[passages.cited_doi.isin(set(papers))].reset_index(drop=True)    # study sample only
    cited = sorted(set(passages.cited_doi))
    records = openalex_by_doi(cited, "id,doi,abstract_inverted_index,primary_location")
    claims = []
    for w in records:
        doi = normalize_doi(w.get("doi") or "")
        index = w.get("abstract_inverted_index")
        if doi not in cited or not index:
            continue
        words = sorted((i, word) for word, places in index.items() for i in places)
        licence = ((w.get("primary_location") or {}).get("license") or "")
        for n, (text, rule) in enumerate(claim_sentences(" ".join(w for _, w in words))):
            claims.append({"claim_id": f"{doi}#c{n + 1}", "cited_doi": doi, "claim": text, "selection_rule": rule,
                           "abstract_license": licence or "unknown", "shareable": bool(REUSABLE.match(licence)),
                           "human_reviewed": False})
    claims = pd.DataFrame(claims).drop_duplicates("claim_id").reset_index(drop=True)
    have = passages[passages.cited_doi.isin(set(claims.cited_doi))].reset_index(drop=True)
    texts = [clean(t) for t in have.sentence]
    tfidf = TfidfVectorizer(stop_words="english", sublinear_tf=True, ngram_range=(1, 2), min_df=1).fit(texts + list(claims.claim))
    embedder = Embedder()
    vectors = {"tfidf": (tfidf.transform(texts), tfidf.transform(claims.claim)),
               "minilm": (embedder.encode(texts), embedder.encode(list(claims.claim)))}
    by_paper = {d: np.flatnonzero((claims.cited_doi == d).to_numpy()) for d in claims.cited_doi.unique()}
    domain = {d: papers[d]["domain"] for d in by_paper}
    rng = np.random.default_rng(SEED)
    others = {d: [o for o in by_paper if o != d and domain[o] == domain[d]] for d in by_paper}
    draws = [[others[d][k] for k in rng.integers(0, len(others[d]), 20)] for d in have.cited_doi]

    scores, best_claim = {}, {}
    for name, (p, c) in vectors.items():
        sim = (p @ c.T).toarray() if name == "tfidf" else p @ c.T
        own = np.array([sim[i, by_paper[d]].max() for i, d in enumerate(have.cited_doi)])
        best_claim[name] = [int(by_paper[d][np.argmax(sim[i, by_paper[d]])]) for i, d in enumerate(have.cited_doi)]
        # control: the same passage against claims of 20 other retracted papers from the same domain, matched in claim count
        wins = []
        for i, d in enumerate(have.cited_doi):
            k = len(by_paper[d])
            other = np.array([sim[i, rng.choice(by_paper[o], k, replace=len(by_paper[o]) < k)].max() for o in draws[i]])
            wins.append(float((own[i] > other).mean() + 0.5 * (own[i] == other).mean()))
        scores[name] = (own, np.array(wins))

    have["best_claim_id"] = claims.claim_id.to_numpy()[best_claim["minilm"]]
    have["sim_minilm"], have["sim_tfidf"] = scores["minilm"][0], scores["tfidf"][0]
    have["after_retraction"] = have.citing_date > have.retraction_date
    groups = have.cited_doi.to_numpy()

    results = {"claims": int(len(claims)), "papers_with_claims": int(claims.cited_doi.nunique()), "papers_with_passages": len(cited),
               "passages_linked": int(len(have)), "selection_rules": claims.selection_rule.value_counts().to_dict(),
               "methods": {}, "same_best_claim_share": float(np.mean(np.array(best_claim["minilm"]) == np.array(best_claim["tfidf"]))),
               "verified_links": 0, "nli": "not run: needs an additional model download"}
    for name, (own, wins) in scores.items():
        post = have.after_retraction.to_numpy()
        diff = lambda i, own=own: own[i][post[i]].mean() - own[i][~post[i]].mean() if post[i].any() and (~post[i]).any() else 0.0
        results["methods"][name] = {
            "own_vs_same_domain_control": {"probability_own_is_higher": float(wins.mean()),
                                           "ci95": cluster_bootstrap(groups, lambda i, w=wins: w[i].mean(), 2000)},
            "post_minus_pre_retraction_similarity": {"difference": float(own[post].mean() - own[~post].mean()),
                                                     "ci95": cluster_bootstrap(groups, diff, 2000),
                                                     "n_post": int(post.sum()), "n_pre": int((~post).sum())}}

    # ---- dataset F: claim graph
    g = nx.DiGraph()
    for r in claims.itertuples():
        g.add_node(r.cited_doi, kind="retracted_paper")
        g.add_node(r.claim_id, kind="claim", selection_rule=r.selection_rule, verified=False)
        g.add_edge(r.cited_doi, r.claim_id, relation="abstract_states")
    for r in have.itertuples():
        g.add_node(r.citing_id, kind="citing_paper")
        g.add_node(r.passage_id, kind="passage", license=r.license)
        g.add_edge(r.citing_id, r.passage_id, relation="contains")
        g.add_edge(r.passage_id, r.cited_doi, relation="cites")
        g.add_edge(r.passage_id, r.best_claim_id, relation="candidate_similar_to", similarity_minilm=float(round(r.sim_minilm, 4)),
                   similarity_tfidf=float(round(r.sim_tfidf, 4)), verified=False)
    out = DATASETS / "F_claim_graph"
    out.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(g, out / "claim_graph.graphml")
    claims.to_parquet(out / "claims.parquet", index=False)
    links = have[["passage_id", "cited_doi", "citing_id", "best_claim_id", "sim_minilm", "sim_tfidf", "after_retraction"]]
    links.to_parquet(out / "candidate_links.parquet", index=False)
    results["graph"] = {"nodes": g.number_of_nodes(), "edges": g.number_of_edges()}

    # ---- review sheet: stratified by similarity so reviewers see the whole range; never overwritten
    review = have.merge(claims[["claim_id", "claim"]], left_on="best_claim_id", right_on="claim_id")
    review["band"] = pd.qcut(review.sim_minilm, 4, labels=False)
    sample = review.groupby("band", group_keys=False).sample(30, random_state=SEED).sample(frac=1, random_state=SEED)
    sheet = sample[["passage_id", "claim_id", "claim", "before", "sentence", "after", "license"]].copy()
    sheet["relation_reviewer"] = ""          # relies_on | mentions | disputes | unrelated | cannot_tell
    sheet["reviewer"], sheet["notes"] = "", ""
    path = DATA / "annotation" / "claim_review_sheet.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        sheet.to_csv(path, index=False)

    with experiment("module_08", "candidate_claim_links", {"seed": SEED, "max_claims": MAX_CLAIMS, "embedder": Embedder.MODEL,
                                                         "control_draws": 20, "review_sample": len(sample)}) as run:
        run.results.update(results)
        run.save("results.json", results)
        cmp = [results["methods"][n]["own_vs_same_domain_control"] for n in ("tfidf", "minilm")]
        figures.dot_interval("m08_own_vs_control", ["TF-IDF", "MiniLM"], [c["probability_own_is_higher"] for c in cmp], [c["ci95"] for c in cmp],
                             "Share of comparisons in which the cited paper's claim scores higher", "Candidate links carry topical signal (0.5 = none)",
                             reference=0.5)
        run.artifacts += [f"figures/m08_own_vs_control.{e}" for e in ("png", "svg", "pdf", "tiff")]
        table("m08_similarity_checks", pd.DataFrame([
            {"method": n, "p_own_higher": m["own_vs_same_domain_control"]["probability_own_is_higher"],
             "post_minus_pre": m["post_minus_pre_retraction_similarity"]["difference"]} for n, m in results["methods"].items()]))
    import json
    print(json.dumps(results, indent=1, default=float))


if __name__ == "__main__":
    main()
