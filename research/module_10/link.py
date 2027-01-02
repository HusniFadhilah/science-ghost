"""Module 10, edge prediction: given a citing record and its date, rank the retracted paper it cites
among 100 other retracted papers. Every feature and memory state uses events dated strictly before that day.

  python3 -m research.module_10.link
"""
from __future__ import annotations

import bisect
from collections import Counter, defaultdict

import lightgbm as lgb
import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from torch import nn

from research.module_10 import compat  # noqa: F401
from research.module_10.data import day
from research.module_10.models import TGN
from torch_geometric.nn.models.tgn import LastNeighborLoader

from research.shared.common import CENSOR, SEED, START_CAL, START_TEST, START_VAL, cluster_bootstrap, experiment, table
from research.shared.datasets import study_papers

NEG_HISTORICAL, NEG_RANDOM, TRAIN_NEG = 50, 50, 5
MAX_TRAIN, MAX_VAL, MAX_TEST = 8000, 1500, 3000
SEEDS, EPOCHS, PATIENCE, BATCH = [1, 2, 3], 60, 4, 200
FEATURES = ["log_total", "log_24m", "log_6m", "months_since_last", "age_years", "years_since_retraction", "retracted",
            "same_field", "same_venue", "field_share", "venue_share"]


class History:
    """Per paper, its citations sorted by day with running field and venue positions."""

    def __init__(self, paper: dict):
        rows = sorted(paper["citers"], key=lambda c: (c["date"], c["id"]))
        self.days = [day(c["date"]) for c in rows]
        self.fields, self.venues = defaultdict(list), defaultdict(list)
        for c, d in zip(rows, self.days):
            if c["field"]:
                self.fields[c["field"]].append(d)
            if c["venue"]:
                self.venues[c["venue"]].append(d)
        self.published, self.retraction = day(paper["published"]), day(paper["retraction"])
        self.field, self.venue = paper["field"], paper["venue"]

    def features(self, t: int, field: str | None, venue: str | None) -> list[float]:
        n = bisect.bisect_left(self.days, t)            # strictly before t
        n24 = n - bisect.bisect_left(self.days, t - 730)
        n6 = n - bisect.bisect_left(self.days, t - 183)
        share = lambda table_, key: bisect.bisect_left(table_.get(key, []), t) / n if n and key else 0.0
        return [np.log1p(n), np.log1p(n24), np.log1p(n6), (t - self.days[n - 1]) / 30.44 if n else 600.0,
                (t - self.published) / 365.25, max(0, t - self.retraction) / 365.25, float(t >= self.retraction),
                float(bool(field) and field == self.field), float(bool(venue) and venue == self.venue),
                share(self.fields, field), share(self.venues, venue)]


class Task:
    def __init__(self):
        papers = study_papers()
        self.dois = sorted(papers)
        self.hist = [History(papers[d]) for d in self.dois]
        self.published = np.array([h.published for h in self.hist])
        events = sorted((day(c["date"]), c["id"], k, c) for k, d in enumerate(self.dois) for c in papers[d]["citers"] if c["date"] <= CENSOR)
        self.events = events
        self.truth = defaultdict(set)
        for _, cid, k, _c in events:
            self.truth[cid].add(k)
        days = np.array([e[0] for e in events])
        rng = np.random.default_rng(SEED)

        def pick(lo: str | None, hi: str, cap: int) -> np.ndarray:
            idx = np.flatnonzero((days <= day(hi)) & (days > (day(lo) if lo else -10 ** 9)))
            return np.sort(rng.choice(idx, cap, replace=False)) if len(idx) > cap else idx

        self.split = {"train": pick(None, START_VAL, MAX_TRAIN), "val": pick(START_VAL, START_CAL, MAX_VAL),
                      "test": pick(START_TEST, CENSOR, MAX_TEST)}
        self.candidates = {name: {int(i): self.negatives(int(i), rng) for i in idx} for name, idx in self.split.items()}
        # events early in history have too few published candidates to rank against; drop them and report how many
        full = 1 + NEG_HISTORICAL + NEG_RANDOM
        self.dropped = {}
        for name in self.split:
            keep = [int(i) for i in self.split[name] if len(self.candidates[name][int(i)]) == full]
            self.dropped[name] = int(len(self.split[name]) - len(keep))
            self.split[name] = np.array(keep)
            self.candidates[name] = {i: self.candidates[name][i] for i in keep}

    def negatives(self, i: int, rng) -> np.ndarray:
        """True paper first, then historical (active in the last 24 months) and random negatives, without repeats."""
        t, cid, true, _ = self.events[i]
        eligible = [k for k in np.flatnonzero(self.published < t) if k not in self.truth[cid]]
        active = [k for k in eligible if bisect.bisect_left(self.hist[k].days, t) > bisect.bisect_left(self.hist[k].days, t - 730)]
        chosen = list(rng.choice(active, min(NEG_HISTORICAL, len(active)), replace=False)) if active else []
        rest = [k for k in eligible if k not in set(chosen)]
        want = NEG_HISTORICAL + NEG_RANDOM - len(chosen)
        chosen += list(rng.choice(rest, min(want, len(rest)), replace=False))
        return np.array([true] + chosen, np.int64)

    def pair_matrix(self, i: int, candidates: np.ndarray) -> np.ndarray:
        t, _, _, c = self.events[i]
        return np.array([self.hist[k].features(t, c["field"], c["venue"]) for k in candidates], np.float32)


def rank(scores: np.ndarray) -> float:
    """Rank of the first entry (the true paper); ties count half."""
    return 1 + float((scores[1:] > scores[0]).sum()) + 0.5 * float((scores[1:] == scores[0]).sum())


def metrics(ranks: np.ndarray, groups: np.ndarray) -> dict:
    rr = 1 / ranks
    return {"n": int(len(ranks)), "mrr": float(rr.mean()), "hits_at_1": float((ranks <= 1).mean()), "hits_at_10": float((ranks <= 10).mean()),
            "mrr_ci95": cluster_bootstrap(groups, lambda i: rr[i].mean(), 1000)}


class Scorer(nn.Module):
    def __init__(self, n_in: int):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, 32), nn.ReLU(), nn.Linear(32, 1))

    def forward(self, x):
        return self.net(x).squeeze(-1)


class Neural:
    """MLP on pair features; with use_tgn it also sees the TGN embedding of the candidate paper."""

    def __init__(self, task: Task, scaled: dict, use_tgn: bool):
        self.task, self.scaled, self.use_tgn = task, scaled, use_tgn
        ev = task.events
        n_papers = len(task.dois)
        citers = {cid: n_papers + k for k, cid in enumerate(dict.fromkeys(e[1] for e in ev))}
        self.n_nodes = n_papers + len(citers)
        self.src = torch.tensor([citers[e[1]] for e in ev])
        self.dst = torch.tensor([e[2] for e in ev])
        self.t = torch.tensor([e[0] for e in ev])
        self.msg = torch.tensor([[float(e[0] >= task.hist[e[2]].retraction), float(e[3]["field"] == task.hist[e[2]].field),
                                  float(e[3]["type"] == "review"), 1.0] for e in ev], dtype=torch.float32)
        # batches end on day boundaries, so memory never holds events from the day being scored
        self.batches, start = [], 0
        for i in range(1, len(ev) + 1):
            if i == len(ev) or (i - start >= BATCH and ev[i][0] != ev[i - 1][0]):
                self.batches.append((start, i))
                start = i

    def run(self, seed: int):
        torch.manual_seed(seed)
        task, nf = self.task, len(FEATURES)
        tgn = TGN(self.n_nodes, 4, 0, use_memory=True) if self.use_tgn else None
        scorer = Scorer(nf + (16 if self.use_tgn else 0))
        params = list(scorer.parameters()) + (list(tgn.parameters()) if tgn else [])
        opt = torch.optim.Adam(params, lr=0.005, weight_decay=1e-5)
        assoc = torch.empty(self.n_nodes, dtype=torch.long)
        where = {int(i): name for name, idx in task.split.items() for i in idx}
        last = {name: int(idx.max()) for name, idx in task.split.items()}
        rng = np.random.default_rng(seed)

        def sweep(train: bool, score_names: tuple, stop: int):
            scorer.train(train)
            loader = None
            if tgn:
                tgn.train(train)
                tgn.memory.reset_state()
                loader = LastNeighborLoader(self.n_nodes, size=20)
            ranks = {name: {} for name in score_names}
            for lo, hi in self.batches:
                if lo > stop:
                    break
                mine = [i for i in range(lo, hi) if where.get(i) == "train" and train or where.get(i) in score_names]
                if mine:
                    choose = {}
                    for i in mine:
                        full = task.candidates[where[i]][i]
                        choose[i] = np.r_[0, 1 + rng.choice(len(full) - 1, TRAIN_NEG, replace=False)] if train else np.arange(len(full))
                    cands = [task.candidates[where[i]][i][choose[i]] for i in mine]
                    x = torch.from_numpy(np.concatenate([self.scaled[where[i]][i][choose[i]] for i in mine]))
                    if tgn:
                        flat = torch.from_numpy(np.concatenate(cands))
                        uniq, back = torch.unique(flat, return_inverse=True)
                        z = tgn.embed(uniq, int(self.t[lo]), loader, assoc, self.t, self.msg)
                        x = torch.cat([x, z[back]], 1)
                    s = scorer(x)
                    if train:
                        sizes = [len(c) for c in cands]
                        loss = -torch.stack([torch.log_softmax(p, 0)[0] for p in torch.split(s, sizes)]).mean()
                        opt.zero_grad()
                        loss.backward()
                        opt.step()
                    else:
                        for i, p in zip(mine, torch.split(s.detach(), [len(c) for c in cands])):
                            ranks[where[i]][i] = rank(p.numpy())
                if tgn:
                    e = slice(lo, hi)
                    tgn.memory.update_state(self.src[e], self.dst[e], self.t[e], self.msg[e])
                    loader.insert(self.src[e], self.dst[e])
                    tgn.memory.detach()
            return ranks

        best, state, bad, epochs = -1.0, None, 0, 0
        for epoch in range(EPOCHS):
            sweep(True, (), last["train"])
            with torch.no_grad():
                val = sweep(False, ("val",), last["val"])["val"]
            score = float(np.mean([1 / r for r in val.values()]))
            epochs = epoch + 1
            if score > best + 1e-4:
                best, bad = score, 0
                state = ({k: v.clone() for k, v in scorer.state_dict().items()},
                         {k: v.clone() for k, v in tgn.state_dict().items()} if tgn else None)
            else:
                bad += 1
                if bad >= PATIENCE:
                    break
        scorer.load_state_dict(state[0])
        if tgn:
            tgn.load_state_dict(state[1])
        with torch.no_grad():
            test = sweep(False, ("test",), last["test"])["test"]
        return np.array([test[int(i)] for i in task.split["test"]]), best, epochs


def main() -> None:
    torch.set_num_threads(2)
    task = Task()
    pairs = {name: {i: task.pair_matrix(i, c) for i, c in cands.items()} for name, cands in task.candidates.items()}
    rng = np.random.default_rng(SEED)
    x_train, y_train = [], []
    for i, m in pairs["train"].items():
        keep = np.r_[0, 1 + rng.choice(len(m) - 1, TRAIN_NEG, replace=False)]
        x_train.append(m[keep])
        y_train.append([1] + [0] * TRAIN_NEG)
    x_train, y_train = np.concatenate(x_train), np.concatenate(y_train)
    scaler = StandardScaler().fit(x_train)
    scaled = {name: {i: scaler.transform(m).astype(np.float32) for i, m in d.items()} for name, d in pairs.items()}
    truth = np.array([task.events[int(i)][2] for i in task.split["test"]])
    config = {"seed": SEED, "seeds": SEEDS, "epochs_max": EPOCHS, "patience": PATIENCE, "negatives": {"historical": NEG_HISTORICAL, "random": NEG_RANDOM}, "train_negatives": TRAIN_NEG,
              "events": {k: int(len(v)) for k, v in task.split.items()}, "dropped_too_few_candidates": task.dropped, "features": FEATURES,
              "splits": {"train_to": START_VAL, "val_to": START_CAL, "test_from": START_TEST, "test_to": CENSOR}}

    def evaluate(split: str, score) -> np.ndarray:
        return np.array([rank(score(int(i))) for i in task.split[split]])

    with experiment("module_10", "link_prediction", config) as run:
        ranks, val_mrr = {}, {}
        simple = {"popularity_24m": lambda split: (lambda i: pairs[split][i][:, 1]),
                  "recency": lambda split: (lambda i: -pairs[split][i][:, 3])}
        for name, make in simple.items():
            ranks[name] = evaluate("test", make("test"))
            val_mrr[name] = float((1 / evaluate("val", make("val"))).mean())
        grids = {"logistic": [LogisticRegression(C=c, max_iter=2000) for c in (0.1, 1.0, 10.0)],
                 "lightgbm": [lgb.LGBMClassifier(n_estimators=n, learning_rate=0.03, num_leaves=15, min_child_samples=50, n_jobs=2,
                                                 random_state=SEED, verbose=-1) for n in (100, 300, 600)]}
        for name, grid in grids.items():
            best = None
            for model in grid:
                model.fit(scaler.transform(x_train), y_train)
                score = lambda split, m=model: (lambda i: m.decision_function(scaled[split][i]) if hasattr(m, "decision_function")
                                                else m.predict_proba(scaled[split][i])[:, 1])
                v = float((1 / evaluate("val", score("val"))).mean())
                if best is None or v > best[0]:
                    best = (v, evaluate("test", score("test")))
            val_mrr[name], ranks[name] = best
            print(name, val_mrr[name], float((1 / ranks[name]).mean()), flush=True)
        reference = max(val_mrr, key=val_mrr.get)

        seeds = {}
        for name, use_tgn in (("mlp_pair_only", False), ("tgn_plus_pair", True)):
            neural = Neural(task, scaled, use_tgn)
            out = [neural.run(s) for s in SEEDS]
            seeds[name] = [float((1 / r).mean()) for r, _, _ in out]
            ranks[name] = 1 / np.mean([1 / r for r, _, _ in out], axis=0)        # mean reciprocal rank over seeds, per event
            val_mrr[name] = float(np.mean([v for _, v, _ in out]))
            print(name, seeds[name], [e for _, _, e in out], flush=True)

        results = {name: metrics(r, truth) | {"val_mrr": val_mrr[name]} for name, r in ranks.items()}
        for name in seeds:
            results[name]["seed_mrr"] = seeds[name]
            # hits for the neural models are averaged over seeds, not derived from the averaged rank
            results[name].pop("hits_at_1"), results[name].pop("hits_at_10")
        paired = {}
        for name, other in (("tgn_plus_pair", "mlp_pair_only"), ("tgn_plus_pair", reference), ("lightgbm", "popularity_24m")):
            diff = 1 / ranks[name] - 1 / ranks[other]
            paired[f"{name}_minus_{other}"] = {"mrr_difference": float(diff.mean()), "ci95": cluster_bootstrap(truth, lambda i, d=diff: d[i].mean(), 2000)}
        run.results.update({"models": results, "reference_baseline": reference, "paired": paired,
                            "chance_mrr": float(np.mean(1 / np.arange(1, NEG_HISTORICAL + NEG_RANDOM + 2)))})
        run.save("link_results.json", run.results)
        table("m10_link_prediction", __import__("pandas").DataFrame(
            [{"model": n, "mrr": r["mrr"], "mrr_low": r["mrr_ci95"][0], "mrr_high": r["mrr_ci95"][1],
              "hits_at_1": r.get("hits_at_1"), "hits_at_10": r.get("hits_at_10")} for n, r in results.items()]))
        for n, r in results.items():
            print(n, round(r["mrr"], 3), r["mrr_ci95"])
        print(paired)


if __name__ == "__main__":
    main()
