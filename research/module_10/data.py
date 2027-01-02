"""Shared inputs for the temporal graph benchmark. Everything visible at a cutoff is dated on or before it."""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

from research.shared import splits
from research.shared.common import DATASETS, HORIZONS, add_months
from research.shared.datasets import study_papers
from research.shared.features import ALL, matrix

MAX_NODES = 150
EPOCH = dt.date(1900, 1, 1)


def day(date: str) -> int:
    return (dt.date.fromisoformat(date) - EPOCH).days


class Data:
    def __init__(self):
        self.papers = study_papers()
        frame = pd.read_parquet(DATASETS / "E_snapshots.parquet")
        rows = frame.drop_duplicates(["doi", "cutoff"]).sort_values(["cutoff", "doi"]).reset_index(drop=True)
        self.rows = rows[["doi", "cutoff", "domain", "n_12m"]].copy()
        n = len(rows)
        self.tab = matrix(rows, ALL)
        self.y_any = np.zeros((n, 3), np.float32)
        self.y_count = np.zeros((n, 3), np.float32)
        self.y_field = np.zeros((n, 3), np.float32)
        self.split = np.full((n, 3), "", dtype=object)
        lookup = {(r.doi, r.cutoff, r.horizon): r.y for r in frame.itertuples()}
        for i, r in enumerate(self.rows.itertuples()):
            citers = self.papers[r.doi]["citers"]
            seen = {c["field"] for c in citers if c["date"] <= r.cutoff and c["field"]}
            for j, h in enumerate(HORIZONS):
                if (r.doi, r.cutoff, h) not in lookup:
                    continue
                end = add_months(r.cutoff, h)
                self.y_count[i, j] = lookup[(r.doi, r.cutoff, h)]
                self.y_any[i, j] = self.y_count[i, j] > 0
                self.y_field[i, j] = any(c["field"] and c["field"] not in seen for c in citers if r.cutoff < c["date"] <= end)
                self.split[i, j] = splits.assign(r.cutoff, h) or ""

    def mask(self, name: str) -> np.ndarray:
        return self.split == name

    def snapshot(self, i: int):
        """Node 0 is the retracted paper; the rest are its most recent visible citing records."""
        r = self.rows.iloc[i]
        p = self.papers[r.doi]
        past = sorted((c for c in p["citers"] if c["date"] <= r.cutoff), key=lambda c: (c["date"], c["id"]))[-MAX_NODES:]
        index = {c["id"]: k + 1 for k, c in enumerate(past)}
        now = day(r.cutoff)
        x = np.zeros((len(past) + 1, 5), np.float32)
        x[0] = [1, (now - day(p["published"])) / 3652, int(p["retraction"] <= r.cutoff), 1, 0]
        age = np.zeros(len(past) + 1, np.float32)
        for c in past:
            k = index[c["id"]]
            age[k] = (now - day(c["date"])) / 365.25
            x[k] = [0, age[k] / 10, int(c["date"] > p["retraction"]), int(c["field"] == p["field"]), int(c["type"] == "review")]
        src, dst, when = [], [], []
        for c in past:                                  # citing -> retracted paper
            src.append(index[c["id"]]); dst.append(0); when.append(age[index[c["id"]]])
        for a, b in p["intra"]:                         # citing -> earlier citing record
            if a in index and b in index:
                src.append(index[a]); dst.append(index[b]); when.append(age[index[a]])
        return x, np.asarray(src, np.int64), np.asarray(dst, np.int64), np.asarray(when, np.float32)
