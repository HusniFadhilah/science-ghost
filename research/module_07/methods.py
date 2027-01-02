"""Candidate retrieval and pair features for retracted-reference resolution."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
from rapidfuzz import fuzz, process
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer

from pipeline.sg.common import normalize_title

# Features a browser can compute from the compact index (mirrored in web/src/lib/refscore.ts)
BROWSER = ["token_jaccard", "trigram_dice", "containment", "year_equal", "year_near", "year_missing",
           "surname_equal", "surname_missing", "doi_equal", "doi_conflict", "title_words"]
FULL = BROWSER + ["ratio", "token_set", "char_cosine", "bm25", "embedding", "rank_char", "margin_char"]


def parse_raw(raw: str) -> tuple[str, str]:
    """Year and first author surname from an unstructured reference string."""
    year = re.search(r"\b(19|20)\d{2}\b", raw or "")
    first = re.match(r"\s*(?:\[?\d+\]?\.?\s*)?([^\W\d_][\w'’\-]+)", raw or "")
    return (year.group(0) if year else ""), (first.group(1) if first else "")


def prepare(q: dict) -> dict:
    """One query: text to search with, whether it is a bare string, year and surname."""
    structured = bool(q.get("title"))
    text = normalize_title(q.get("title") if structured else q.get("raw"))
    year, surname = q.get("year") or "", q.get("surname") or ""
    if not structured:
        year, surname = parse_raw(q.get("raw"))
    return {"text": text, "structured": structured, "year": str(year), "surname": normalize_title(surname),
            "doi": (q.get("doi") or "").lower() or None}


def trigrams(text: str) -> set[str]:
    padded = f" {text} "
    return {padded[i:i + 3] for i in range(len(padded) - 2)}


def title_similarity(query: str, title: str, structured: bool) -> tuple[float, float, float]:
    """(token Jaccard, trigram Dice, containment). For a bare string only containment of the title is meaningful."""
    a, b = set(query.split()), set(title.split())
    ta, tb = trigrams(query), trigrams(title)
    shared = len(a & b)
    containment = shared / len(b) if b else 0.0
    if not structured:
        inside = len(ta & tb) / len(tb) if tb else 0.0
        return containment, inside, containment
    return (shared / len(a | b) if a | b else 0.0), (2 * len(ta & tb) / (len(ta) + len(tb)) if ta or tb else 0.0), containment


def pair_features(q: dict, rec: dict) -> dict:
    jac, dice, cont = title_similarity(q["text"], rec["key"], q["structured"])
    year_known = bool(q["year"] and rec["year"])
    surname = normalize_title(rec["surname"])
    return {"token_jaccard": jac, "trigram_dice": dice, "containment": cont,
            "year_equal": float(year_known and q["year"] == rec["year"]),
            "year_near": float(year_known and abs(int(q["year"]) - int(rec["year"])) == 1),
            "year_missing": float(not year_known),
            "surname_equal": float(bool(q["surname"]) and q["surname"] == surname),
            "surname_missing": float(not q["surname"] or not surname),
            "doi_equal": float(bool(q["doi"]) and q["doi"] == rec["doi"]),
            "doi_conflict": float(bool(q["doi"]) and q["doi"] != rec["doi"]),
            "title_words": min(len(rec["key"].split()), 30) / 30}


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.2, b: float = 0.75):
        self.vec = CountVectorizer(token_pattern=r"(?u)\b\w+\b")
        tf = self.vec.fit_transform(docs).tocsr().astype(np.float32)
        length = np.asarray(tf.sum(1)).ravel()
        df = np.bincount(tf.indices, minlength=tf.shape[1])
        idf = np.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
        rows = np.repeat(np.arange(tf.shape[0]), np.diff(tf.indptr))
        tf.data = tf.data * (k1 + 1) / (tf.data + k1 * (1 - b + b * length[rows] / length.mean())) * idf[tf.indices]
        self.matrix = tf.tocsc()

    def queries(self, texts: list[str]) -> sparse.csr_matrix:
        q = self.vec.transform(texts).astype(np.float32)
        q.data[:] = 1.0
        return q

    def top(self, texts: list[str], k: int) -> list[list[tuple[int, float]]]:
        return top_k(self.queries(texts), self.matrix, k)


class CharTfidf:
    def __init__(self, docs: list[str]):
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True, dtype=np.float32)
        self.matrix = self.vec.fit_transform(docs).tocsc()

    def queries(self, texts: list[str]) -> sparse.csr_matrix:
        return self.vec.transform(texts)

    def top(self, texts: list[str], k: int) -> list[list[tuple[int, float]]]:
        return top_k(self.queries(texts), self.matrix, k)


def top_k(q: sparse.csr_matrix, docs: sparse.csc_matrix, k: int, batch: int = 500) -> list[list[tuple[int, float]]]:
    out = []
    docs_t = docs.T.tocsr()
    for i in range(0, q.shape[0], batch):
        scores = (q[i:i + batch] @ docs_t).tocsr()
        for r in range(scores.shape[0]):
            lo, hi = scores.indptr[r], scores.indptr[r + 1]
            idx, val = scores.indices[lo:hi], scores.data[lo:hi]
            if len(val) > k:
                keep = np.argpartition(-val, k)[:k]
                idx, val = idx[keep], val[keep]
            order = np.lexsort((idx, -val))
            out.append([(int(idx[j]), float(val[j])) for j in order])
    return out


def fuzzy_top(queries: list[dict], keys: list[str], k: int, batch: int = 100) -> list[list[tuple[int, float]]]:
    """Full-index RapidFuzz search (normalised Indel similarity; partial alignment for bare strings)."""
    out: list = [None] * len(queries)
    for structured, scorer in ((True, fuzz.ratio), (False, fuzz.token_set_ratio)):
        which = [i for i, q in enumerate(queries) if q["structured"] == structured]
        for i in range(0, len(which), batch):
            part = which[i:i + batch]
            scores = process.cdist([queries[j]["text"] for j in part], keys, scorer=scorer, workers=2)
            for row, j in enumerate(part):
                top = np.argpartition(-scores[row], k)[:k]
                top = top[np.lexsort((top, -scores[row][top]))]
                out[j] = [(int(t), float(scores[row][t]) / 100) for t in top]
    return out


class Embedder:
    MODEL = "sentence-transformers/all-MiniLM-L6-v2"   # Apache-2.0

    def __init__(self):
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.torch = torch
        self.tok = AutoTokenizer.from_pretrained(self.MODEL)
        self.model = AutoModel.from_pretrained(self.MODEL).eval()

    def encode(self, texts: list[str], batch: int = 128) -> np.ndarray:
        order = np.argsort([len(t) for t in texts], kind="stable")
        out = np.zeros((len(texts), self.model.config.hidden_size), dtype=np.float32)
        with self.torch.inference_mode():
            for i in range(0, len(texts), batch):
                idx = order[i:i + batch]
                enc = self.tok([texts[j] for j in idx], padding=True, truncation=True, max_length=96, return_tensors="pt")
                hidden = self.model(**enc).last_hidden_state
                mask = enc["attention_mask"].unsqueeze(-1)
                v = (hidden * mask).sum(1) / mask.sum(1)
                out[idx] = self.torch.nn.functional.normalize(v, dim=1).numpy()
        return out


def year_counts(records: list[dict]) -> Counter:
    return Counter(r["year"] for r in records)
