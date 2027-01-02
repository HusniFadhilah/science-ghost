"""Module 02: citation intent. Human-labelled transfer benchmark (SciCite), then machine labels on our passages.

SciCite (Cohan et al. 2019, AllenAI) is downloaded separately into data/external/scicite; it is not redistributed.
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.svm import LinearSVC
from sklearn.calibration import CalibratedClassifierCV

from research.module_02.metrics import abstention, report
from research.shared import datasets, figures
from research.shared.common import CACHE_DIR, ROOT, SEED, cluster_bootstrap, experiment, latest, table

SCICITE = ROOT / "data" / "external" / "scicite" / "x" / "scicite"
CLASSES = ["background", "method", "result"]
SCIBERT = "allenai/scibert_scivocab_uncased"  
# The main branch only ships a pickle checkpoint; this revision is Hugging Face's SFconvertbot safetensors conversion.
SCIBERT_WEIGHTS = "refs/pr/7"
CONFIG = {"seed": SEED, "benchmark": "SciCite train/dev/test", "classes": CLASSES,
          "document_split": "training sentences from citing papers that also occur in dev or test are removed",
          "selection": "hyper-parameters and method chosen on dev macro-F1; test used once", "encoder": SCIBERT + " (frozen, mean pooled)"}


def load(split: str) -> pd.DataFrame:
    rows = [json.loads(line) for line in (SCICITE / f"{split}.jsonl").read_text().splitlines()]
    return pd.DataFrame({"text": [r["string"] for r in rows], "section": [r["sectionName"] if isinstance(r.get("sectionName"), str) else "" for r in rows],
                         "label": [CLASSES.index(r["label"]) for r in rows], "paper": [r["citingPaperId"] for r in rows]})


def encode(texts: list[str], name: str) -> np.ndarray:
    import torch
    from transformers import AutoModel, AutoTokenizer
    path = CACHE_DIR / f"m02_scibert_{name}.npy"
    if path.exists() and len(np.load(path, mmap_mode="r")) == len(texts):
        return np.load(path)
    tok = AutoTokenizer.from_pretrained(SCIBERT)
    model = AutoModel.from_pretrained(SCIBERT, revision=SCIBERT_WEIGHTS, use_safetensors=True).eval()
    order = np.argsort([len(t) for t in texts], kind="stable")
    out = np.zeros((len(texts), model.config.hidden_size), dtype=np.float32)
    with torch.inference_mode():
        for i in range(0, len(texts), 32):
            idx = order[i:i + 32]
            enc = tok([texts[j] for j in idx], padding=True, truncation=True, max_length=96, return_tensors="pt")
            hidden = model(**enc).last_hidden_state
            mask = enc["attention_mask"].unsqueeze(-1)
            out[idx] = ((hidden * mask).sum(1) / mask.sum(1)).numpy()
    np.save(path, out)
    return out


def main() -> None:
    train, dev, test = load("train"), load("dev"), load("test")
    held = set(dev.paper) | set(test.paper)
    removed = int(train.paper.isin(held).sum())
    train = train[~train.paper.isin(held)].reset_index(drop=True)
    with experiment("module_02", "citation_intent", CONFIG) as run:
        probs: dict[str, dict[str, np.ndarray]] = {}
        chosen, models = {}, {}

        def fit(name: str, x: dict, make, grid):
            best = None
            for c in grid:
                m = make(c).fit(x["train"], train.label)
                f1 = report(dev.label.to_numpy(), m.predict_proba(x["dev"]), CLASSES)["macro_f1"]
                if best is None or f1 > best[0]:
                    best = (f1, c, m)
            chosen[name], models[name] = {"param": best[1], "dev_macro_f1": best[0]}, best[2]
            probs[name] = {s: best[2].predict_proba(x[s]) for s in ("dev", "test")}

        majority = np.bincount(train.label) / len(train)
        probs["majority"] = {s: np.tile(majority, (len(f), 1)) for s, f in (("dev", dev), ("test", test))}
        chosen["majority"] = {"param": None, "dev_macro_f1": report(dev.label.to_numpy(), probs["majority"]["dev"], CLASSES)["macro_f1"]}
        vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        x = {"train": vec.fit_transform(train.text), "dev": vec.transform(dev.text), "test": vec.transform(test.text)}
        fit("tfidf_logistic", x, lambda c: LogisticRegression(C=c, max_iter=3000, class_weight="balanced"), [0.3, 1, 3, 10])
        fit("tfidf_svm", x, lambda c: CalibratedClassifierCV(LinearSVC(C=c, class_weight="balanced"), cv=5), [0.1, 0.3, 1])
        fit("tfidf_naive_bayes", x, lambda c: ComplementNB(alpha=c), [0.1, 0.3, 1])
        # ablation: add the section heading
        svec = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
        frames = {"train": train, "dev": dev, "test": test}
        sec = {"train": svec.fit_transform(train.section), "dev": svec.transform(dev.section), "test": svec.transform(test.section)}
        xs = {s: sparse.hstack([x[s], sec[s]]).tocsr() for s in frames}
        fit("tfidf_logistic_with_section", xs, lambda c: LogisticRegression(C=c, max_iter=3000, class_weight="balanced"), [0.3, 1, 3, 10])
        t = time.time()
        emb = {s: encode(f.text.tolist(), s + str(len(f))) for s, f in frames.items()}
        encode_seconds = time.time() - t
        mean, std = emb["train"].mean(0), emb["train"].std(0) + 1e-6
        ex = {s: (v - mean) / std for s, v in emb.items()}
        fit("scibert_logistic", ex, lambda c: LogisticRegression(C=c, max_iter=3000, class_weight="balanced"), [0.001, 0.003, 0.01, 0.03])

        truth = test.label.to_numpy()
        results = {}
        for name, p in probs.items():
            r = report(truth, p["test"], CLASSES)
            pred = p["test"].argmax(1)

            def macro(idx, pred=pred):
                from sklearn.metrics import f1_score
                return float(f1_score(truth[idx], pred[idx], average="macro", labels=[0, 1, 2], zero_division=0))

            r["macro_f1_ci95"] = cluster_bootstrap(test.paper.to_numpy(), macro, 500)
            r["abstention"] = abstention(truth, p["test"])
            results[name] = r | chosen[name]
        best = max(results, key=lambda n: (results[n]["dev_macro_f1"], n))

        # Apply the selected sentence-only model to our passages: machine labels, NOT validated on this corpus
        passages = datasets.passage_table()
        sentence_only = max((n for n in ("tfidf_logistic", "tfidf_svm", "tfidf_naive_bayes", "scibert_logistic")),
                            key=lambda n: results[n]["dev_macro_f1"])
        if sentence_only == "scibert_logistic":
            px = (encode(passages.sentence.tolist(), "passages" + str(len(passages))) - mean) / std
        else:
            px = vec.transform(passages.sentence)
        pp = models[sentence_only].predict_proba(px)
        passages["model_label"] = [CLASSES[i] for i in pp.argmax(1)]
        passages["model_confidence"] = pp.max(1).round(4)
        passages["label_source"] = "machine:" + sentence_only + " trained on SciCite; not validated on this corpus"
        cross = pd.crosstab(passages.rule_labels.str.split("|").str[0], passages.model_label)
        run.results = run.results | {
            "train_n": int(len(train)), "train_removed_for_document_overlap": removed, "dev_n": int(len(dev)), "test_n": int(len(test)),
            "methods": results, "selected_on_dev": best, "scibert_encoding_seconds": round(encode_seconds, 1),
            "applied_to_corpus": {"model": sentence_only, "passages": int(len(passages)),
                                  "share_by_label": passages.model_label.value_counts(normalize=True).to_dict(),
                                  "median_confidence": float(passages.model_confidence.median()),
                                  "rule_vs_model": {r: {c: int(v) for c, v in row.items()} for r, row in cross.iterrows()}},
            "human_annotation_status": "not started: 300-item blind sample prepared for two annotators"}
        run.save("results.json", run.results)
        passages[["passage_id", "model_label", "model_confidence", "label_source", "human_reviewed"]].to_csv(run.dir / "machine_labels.csv", index=False)
        order = sorted(results, key=lambda n: -results[n]["macro_f1"])
        run.artifacts += figures.dot_interval("m02_macro_f1_scicite", order, [results[n]["macro_f1"] for n in order],
                                              [results[n]["macro_f1_ci95"] for n in order], "Test macro-F1 (95% CI)",
                                              "Citation intent on SciCite (general citations, not retraction-specific)")
        run.artifacts.append(table("m02_scicite_results", pd.DataFrame([{"method": n, "macro_f1": r["macro_f1"], "micro_f1": r["micro_f1"], "ece": r["ece"],
                                                                        "f1_low": r["macro_f1_ci95"][0], "f1_high": r["macro_f1_ci95"][1],
                                                                        **{f"f1_{c}": v["f1"] for c, v in r["per_class"].items()}} for n, r in results.items()])))


if __name__ == "__main__":
    main()
    r = latest("module_02", "results.json")
    for n, m in r["methods"].items():
        print(f"{n:30s} macro={m['macro_f1']:.3f} {[round(x,3) for x in m['macro_f1_ci95']]} micro={m['micro_f1']:.3f} ece={m['ece']:.3f}")
    print(r["selected_on_dev"], r["applied_to_corpus"]["model"], r["applied_to_corpus"]["share_by_label"], r["train_removed_for_document_overlap"])
