"""Module 07: finding retracted works in reference lists. Trains on synthetic references, tests on real ones."""
from __future__ import annotations

import json
import random
import time

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from rapidfuzz import fuzz
from sklearn.linear_model import LogisticRegression

from research.module_07 import methods as M
from research.module_07.bench import build_index
from research.shared import figures
from pipeline.sg.common import CACHE as CACHE_DIR
from research.shared.common import DATASETS, SEED, cluster_bootstrap, experiment, latest, table

K = 10
CONFIG = {"seed": SEED, "candidates_per_retriever": K, "embedding_model": M.Embedder.MODEL,
          "threshold_rule": "maximise F1 on the synthetic validation split, then freeze",
          "train_augmentation": "every second training query is also rendered as a bare reference string",
          "browser_features": M.BROWSER, "full_features": M.FULL}


def as_string(q: dict) -> dict:
    s = q.get("surname") or "Anon"
    return q | {"title": None, "raw": f"{s}, A. B. ({q.get('year') or 'n.d.'}). {q.get('title')}. Journal of Applied Studies, 12(3), 101-118."}


def main() -> None:
    bench = json.loads((DATASETS / "G_reference_benchmark.json").read_text())
    index = build_index()
    assert len(index) == bench["index_size"]
    keys = [r["key"] for r in index]
    by_doi = {r["doi"]: i for i, r in enumerate(index)}
    by_key: dict[str, list] = {}
    for i, k in enumerate(keys):
        by_key.setdefault(k, []).append(i)

    queries = bench["queries"]
    extra = [as_string(q) | {"augmented": True} for n, q in enumerate([q for q in queries if q["set"] == "synthetic" and q["split"] == "train"]) if n % 2]
    queries = queries + extra
    prepared = [M.prepare(q) for q in queries]
    texts = [p["text"] for p in prepared]

    with experiment("module_07", "reference_resolution", CONFIG) as run:
        timing = {}
        t = time.time()
        bm25, char = M.BM25(keys), M.CharTfidf(keys)
        timing["build_sparse_indexes_s"] = time.time() - t
        t = time.time()
        top_bm = bm25.top(texts, K)
        timing["bm25_ms_per_query"] = 1000 * (time.time() - t) / len(texts)
        t = time.time()
        top_char = char.top(texts, K)
        timing["char_tfidf_ms_per_query"] = 1000 * (time.time() - t) / len(texts)
        t = time.time()
        top_fz = M.fuzzy_top(prepared, keys, K)
        timing["fuzzy_ms_per_query"] = 1000 * (time.time() - t) / len(texts)
        t = time.time()
        emb = M.Embedder()
        cache = CACHE_DIR / "m07_index_embeddings.npy"
        if cache.exists():
            doc_vec = np.load(cache)
        else:
            doc_vec = emb.encode([r["title"] for r in index])
            np.save(cache, doc_vec)
        timing["embed_index_s"] = time.time() - t
        q_vec = emb.encode([(q.get("title") or q.get("raw") or "")[:600] for q in queries])
        t = time.time()
        top_emb = []
        for i in range(0, len(q_vec), 256):
            s = q_vec[i:i + 256] @ doc_vec.T
            part = np.argpartition(-s, K, axis=1)[:, :K]
            for row, idx in enumerate(part):
                idx = idx[np.lexsort((idx, -s[row][idx]))]
                top_emb.append([(int(j), float(s[row][j])) for j in idx])
        timing["embedding_search_ms_per_query"] = 1000 * (time.time() - t) / len(texts)

        # ---- candidate union and pair features
        q_char, q_bm = char.queries(texts), bm25.queries(texts)
        rows, owner, cand = [], [], []
        char_csr, bm_csr = char.matrix.tocsr(), bm25.matrix.tocsr()
        for qi, p in enumerate(prepared):
            ids = dict.fromkeys([i for lst in (top_bm[qi], top_char[qi], top_fz[qi], top_emb[qi]) for i, _ in lst[:K]])
            if p["doi"] in by_doi:
                ids[by_doi[p["doi"]]] = None
            ids = list(ids)
            cc = np.asarray((char_csr[ids] @ q_char[qi].T).todense()).ravel()
            bs = np.asarray((bm_csr[ids] @ q_bm[qi].T).todense()).ravel()
            ec = doc_vec[ids] @ q_vec[qi]
            rank = np.argsort(np.argsort(-cc))
            second = np.sort(cc)[-2] if len(cc) > 1 else 0.0
            norm = max(bs.max(), 1e-9) if len(bs) else 1.0
            for j, i in enumerate(ids):
                f = M.pair_features(p, index[i])
                f["ratio"] = (fuzz.ratio if p["structured"] else fuzz.partial_ratio)(keys[i], p["text"]) / 100
                f["token_set"] = fuzz.token_set_ratio(keys[i], p["text"]) / 100
                f["char_cosine"], f["bm25"], f["embedding"] = float(cc[j]), float(bs[j] / norm), float(ec[j])
                f["rank_char"] = float(rank[j]) / len(ids)
                f["margin_char"] = float(cc[j] - (second if rank[j] == 0 else cc.max()))
                rows.append(f)
                owner.append(qi)
                cand.append(i)
        feats = pd.DataFrame(rows)
        owner, cand = np.array(owner), np.array(cand)
        answer = np.array([by_doi.get(queries[q]["answer"], -1) if queries[q]["answer"] else -1 for q in owner])
        label = (cand == answer).astype(int)

        split = np.array([f"{queries[q]['set']}_{queries[q]['split']}" for q in owner])
        train = split == "synthetic_train"
        models = {
            "logistic_browser": (LogisticRegression(C=1.0, max_iter=5000), M.BROWSER),
            "logistic_full": (LogisticRegression(C=1.0, max_iter=5000), M.FULL),
            "lightgbm_rerank": (LGBMClassifier(n_estimators=300, num_leaves=15, learning_rate=0.03, min_child_samples=40,
                                               random_state=SEED, n_jobs=2, verbose=-1), M.FULL)}
        scored: dict[str, np.ndarray] = {}
        for name, (model, cols) in models.items():
            t = time.time()
            model.fit(feats.loc[train, cols], label[train])
            scored[name] = model.predict_proba(feats[cols])[:, 1]
            timing[f"{name}_fit_and_score_s"] = time.time() - t

        def ranked(name: str) -> list[list[tuple[int, float]]]:
            out = [[] for _ in queries]
            for q, c, s in zip(owner, cand, scored[name]):
                out[q].append((int(c), float(s)))
            return [sorted(x, key=lambda v: (-v[1], v[0])) for x in out]

        rankings = {
            "exact_doi": [[(by_doi[p["doi"]], 1.0)] if p["doi"] in by_doi else [] for p in prepared],
            "exact_title": [[(i, 1.0) for i in by_key.get(p["text"], [])] for p in prepared],
            "fuzzy": top_fz, "bm25": top_bm, "char_tfidf": top_char, "embedding": top_emb,
            **{name: ranked(name) for name in models}}
        # BM25 scores are unbounded: express them relative to the query's own maximum possible score
        max_bm = np.asarray(q_bm.sum(1)).ravel()
        rankings["bm25"] = [[(i, s / max(max_bm[qi] * 8, 1e-9)) for i, s in lst] for qi, lst in enumerate(top_bm)]

        truth = [by_doi.get(q["answer"], -1) if q["answer"] else -1 for q in queries]

        def evaluate(name: str, ids: list[int], threshold: float) -> dict:
            tp = fp = fn = tn = top1 = top5 = positives = negatives = 0
            rr, outcome = [], []
            for qi in ids:
                lst = rankings[name][qi]
                pred = lst[0][0] if lst and lst[0][1] >= threshold else -1
                if truth[qi] >= 0:
                    positives += 1
                    order = [i for i, _ in lst[:K]]
                    pos = order.index(truth[qi]) + 1 if truth[qi] in order else 0
                    top1 += pos == 1
                    top5 += 0 < pos <= 5
                    rr.append(1 / pos if pos else 0)
                    ok = pred == truth[qi]
                    tp += ok
                    fn += not ok
                    fp += pred >= 0 and not ok
                    outcome.append((int(ok), int(pred >= 0 and not ok), int(not ok)))
                else:
                    negatives += 1
                    fp += pred >= 0
                    tn += pred < 0
                    outcome.append((0, int(pred >= 0), 0))
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / positives if positives else 0.0
            return {"n": len(ids), "positives": positives, "negatives": negatives, "precision": precision, "recall": recall,
                    "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
                    "top1": top1 / positives if positives else None, "top5": top5 / positives if positives else None,
                    "mrr": float(np.mean(rr)) if rr else None, "false_positive_rate": (negatives - tn) / negatives if negatives else None,
                    "abstention_rate": sum(1 for qi in ids if not rankings[name][qi] or rankings[name][qi][0][1] < threshold) / len(ids),
                    "outcome": outcome}

        def pick(set_, split_, structured=None, kind=None):
            return [i for i, q in enumerate(queries) if q["set"] == set_ and q["split"] == split_ and not q.get("augmented")
                    and (structured is None or prepared[i]["structured"] == structured) and (kind is None or q["kind"] == kind)]

        val = pick("synthetic", "val")
        sets = {"synthetic_test": pick("synthetic", "test"), "real_structured": pick("real", "test", structured=True),
                "real_unstructured": pick("real", "test", structured=False), "real_all": pick("real", "test")}
        results = {}
        for name in rankings:
            values = sorted({round(lst[0][1], 4) for qi in val for lst in [rankings[name][qi]] if lst})
            grid = values if len(values) <= 200 else [values[int(x)] for x in np.linspace(0, len(values) - 1, 200)]
            threshold = max(grid or [0.5], key=lambda t: (evaluate(name, val, t)["f1"], t))
            entry = {"threshold": float(threshold), "validation_f1": evaluate(name, val, threshold)["f1"], "sets": {}}
            for set_name, ids in sets.items():
                m = evaluate(name, ids, threshold)
                o = np.array(m.pop("outcome"))
                groups = np.array([queries[i]["group"] for i in ids])

                def f1(idx, o=o):
                    tp, fp, fn = o[idx].sum(0)
                    return float(2 * tp / (2 * tp + fp + fn)) if tp else 0.0

                m["f1_ci95"] = cluster_bootstrap(groups, f1, 500)
                entry["sets"][set_name] = m
            results[name] = entry
        by_kind = {}
        for kind in sorted({q["kind"] for q in queries if q["set"] == "synthetic"}):
            ids = pick("synthetic", "test", kind=kind)
            by_kind[kind] = {n: (lambda m: {"recall": m["recall"], "precision": m["precision"]})(evaluate(n, ids, results[n]["threshold"])) for n in rankings}

        # best method is chosen on validation data only
        best = max((n for n in rankings), key=lambda n: (results[n]["validation_f1"], n))
        real = sets["real_all"]
        a = np.array(evaluate(best, real, results[best]["threshold"])["outcome"])
        b = np.array(evaluate("fuzzy", real, results["fuzzy"]["threshold"])["outcome"])

        def diff(idx):
            def f1(o):
                tp, fp, fn = o[idx].sum(0)
                return 2 * tp / (2 * tp + fp + fn) if tp else 0.0
            return float(f1(a) - f1(b))

        run.results = run.results | {
            "index_size": len(index), "queries": {k: len(v) for k, v in sets.items()} | {"validation": len(val)},
            "methods": results, "by_perturbation": by_kind, "selected_on_validation": best, "timing": timing,
            "selected_minus_fuzzy_f1_real": {"estimate": diff(np.arange(len(real))),
                                             "ci95": cluster_bootstrap(np.array([queries[i]["group"] for i in real]), diff, 1000)}}
        lr = models["logistic_browser"][0]
        export = {"features": M.BROWSER, "coef": [float(c) for c in lr.coef_[0]], "intercept": float(lr.intercept_[0]),
                  "threshold": results["logistic_browser"]["threshold"], "trained_on": "synthetic train split of benchmark G",
                  "test_real_f1": results["logistic_browser"]["sets"]["real_all"]["f1"]}
        rng = random.Random(SEED)
        export["parity"] = [{"query": {k: queries[owner[r]].get(k) for k in ("doi", "title", "raw", "year", "surname")},
                             "record": {k: index[cand[r]][k] for k in ("doi", "title", "year", "surname")},
                             "score": float(scored["logistic_browser"][r])} for r in rng.sample(range(len(owner)), 60)]
        run.save("browser_model.json", export)
        run.save("results.json", run.results)
        flat = [{"method": n, "set": s, "threshold": r["threshold"], **{k: v for k, v in m.items() if k != "f1_ci95"},
                 "f1_low": m["f1_ci95"][0], "f1_high": m["f1_ci95"][1]} for n, r in results.items() for s, m in r["sets"].items()]
        run.artifacts.append(table("m07_reference_resolution", pd.DataFrame(flat)))
        order = sorted(results, key=lambda n: -results[n]["sets"]["real_all"]["f1"])
        run.artifacts += figures.dot_interval("m07_f1_real_references", order, [results[n]["sets"]["real_all"]["f1"] for n in order],
                                              [results[n]["sets"]["real_all"]["f1_ci95"] for n in order],
                                              "F1 on real Crossref reference entries (95% CI)", "Finding retracted works in real reference lists")


if __name__ == "__main__":
    main()
    r = latest("module_07", "results.json")
    for n, m in r["methods"].items():
        print(f"{n:18s}", " ".join(f"{s}:P={v['precision']:.3f} R={v['recall']:.3f} F={v['f1']:.3f} FPR={v['false_positive_rate']:.3f} |" for s, v in m["sets"].items()))
    print(r["selected_on_validation"], r["selected_minus_fuzzy_f1_real"], r["timing"])
