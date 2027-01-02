"""Module 10: one benchmark, identical rows and splits, for static, graph and temporal-graph models.

  python3 -m research.module_10.run            # resumes from checkpoints
"""
from __future__ import annotations

import json
import resource
import time

import lightgbm as lgb
import numpy as np
import pandas as pd
import torch
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.preprocessing import StandardScaler

from research.module_10 import compat  # noqa: F401
from research.module_10.data import Data, day
from research.module_10.models import TGN, EvolveGCNO, Static, TGATStyle, Head
from torch_geometric.nn.models.tgn import LastNeighborLoader

from research.shared import figures
from research.shared.common import DATA, HORIZONS, SEED, cluster_bootstrap, dataset_version, experiment, table
from research.shared.evaluate import best_threshold, binary, platt
from research.shared.models import classifiers

SEEDS = [1, 2, 3, 4, 5]
ABLATION_SEEDS = [1, 2, 3]
EPOCHS, PATIENCE, LR = 40, 6, 0.01
TASKS = ("any", "count", "new_field")
CONFIG = {"seed": SEED, "seeds": SEEDS, "ablation_seeds": ABLATION_SEEDS, "epochs_max": EPOCHS, "patience": PATIENCE, "learning_rate": LR,
          "hidden": 16, "max_snapshot_nodes": 150, "tgn_neighbours": 20,
          "tasks": "any new citation; count; a citing field not seen before the cutoff (each at 6, 12, 24 months)",
          "loss": "masked BCE + Poisson NLL + BCE, train rows only; early stopping on validation rows",
          "calibration": "Platt on calibration rows for every model's probabilities",
          "implementations": "GraphSAGE/GAT/TransformerConv and TGNMemory from torch_geometric 2.8.1; EvolveGCN-O written here; "
                             "TGAT-style is time-encoded attention built from TransformerConv, not the authors' code"}
MAIN = ["graphsage", "gat", "tgat_style", "tgn", "evolvegcn_o"]
ABLATIONS = ["graphsage_no_edges", "graphsage_graph_only", "tgat_no_time", "tgn_no_memory"]
CKPT = DATA / "m10_checkpoints"


def loss_fn(out, y, mask):
    """out, y: (rows, horizons, tasks); mask: (rows, horizons)."""
    bce = nn_f.binary_cross_entropy_with_logits
    m = mask.float()
    count_out = out[:, :, 1].clamp(-6, 6)
    l = (bce(out[:, :, 0], y[:, :, 0], reduction="none")
         + 0.3 * nn_f.poisson_nll_loss(count_out, y[:, :, 1], log_input=True, reduction="none")
         + bce(out[:, :, 2], y[:, :, 2], reduction="none"))
    return (l * m).sum() / m.sum().clamp(min=1)


from torch.nn import functional as nn_f


def collate(graphs):
    xs, edges, whens, roots, member, offset = [], [], [], [], [], 0
    for k, (x, src, dst, when) in enumerate(graphs):
        xs.append(x)
        edges.append(np.stack([src + offset, dst + offset]))
        whens.append(when)
        roots.append(offset)
        member.append(np.full(len(x), k))
        offset += len(x)
    return (torch.from_numpy(np.concatenate(xs)), torch.from_numpy(np.concatenate(edges, 1)), torch.from_numpy(np.concatenate(whens)),
            torch.tensor(roots), torch.from_numpy(np.concatenate(member)).long(), len(graphs))


class Bench:
    def __init__(self):
        self.d = Data()
        d = self.d
        self.train_any = d.mask("train")
        train_rows = self.train_any.any(1)
        scaler = StandardScaler().fit(d.tab[train_rows])
        self.tab = torch.tensor(scaler.transform(d.tab), dtype=torch.float32)
        self.y = torch.tensor(np.stack([d.y_any, d.y_count, d.y_field], 2))
        self.train = torch.tensor(d.mask("train"))
        self.val = torch.tensor(d.mask("val"))
        self.train_idx = np.flatnonzero(train_rows)
        self.val_idx = np.flatnonzero(d.mask("val").any(1))
        self.graphs = None
        self.build_events()

    # ---------- static / TGAT-style ----------
    def fit_snapshot(self, model, seed):
        if self.graphs is None:
            self.graphs = [self.d.snapshot(i) for i in range(len(self.d.rows))]
            self.val_batch = collate([self.graphs[i] for i in self.val_idx])
        rng = np.random.default_rng(seed)
        opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=1e-4)
        best, state, bad, epochs = np.inf, None, 0, 0
        for epoch in range(EPOCHS):
            model.train()
            order = rng.permutation(self.train_idx)
            for s in range(0, len(order), 64):
                ids = order[s:s + 64]
                opt.zero_grad()
                loss_fn(model(collate([self.graphs[i] for i in ids]), self.tab[ids]), self.y[ids], self.train[ids]).backward()
                opt.step()
            model.eval()
            with torch.no_grad():
                score = float(loss_fn(model(self.val_batch, self.tab[self.val_idx]), self.y[self.val_idx], self.val[self.val_idx]))
            epochs = epoch + 1
            if score < best - 1e-4:
                best, state, bad = score, {k: v.clone() for k, v in model.state_dict().items()}, 0
            else:
                bad += 1
                if bad >= PATIENCE:
                    break
        model.load_state_dict(state)
        model.eval()
        with torch.no_grad():
            out = torch.cat([model(collate(self.graphs[s:s + 256]), self.tab[s:s + 256]) for s in range(0, len(self.graphs), 256)])
        return out, epochs

    # ---------- event stream for TGN and EvolveGCN ----------
    def build_events(self):
        ids, events = {}, {}
        for doi, p in self.d.papers.items():
            ids.setdefault("P:" + doi, len(ids))
        info = {}
        for doi, p in self.d.papers.items():
            local = {c["id"]: c for c in p["citers"]}
            for c in p["citers"]:
                u = ids.setdefault(c["id"], len(ids))
                info.setdefault(c["id"], (c, p))
                events[(u, ids["P:" + doi])] = (day(c["date"]), [float(c["date"] > p["retraction"]), float(c["field"] == p["field"]), float(c["type"] == "review"), 1.0])
            for a, b in p["intra"]:
                if a in local and b in local:
                    c = local[a]
                    events.setdefault((ids[a], ids[b]), (day(c["date"]), [float(c["date"] > p["retraction"]), float(c["field"] == p["field"]), float(c["type"] == "review"), 0.0]))
        ordered = sorted(events.items(), key=lambda kv: (kv[1][0], kv[0]))
        self.ids = ids
        self.src = torch.tensor([k[0] for k, _ in ordered])
        self.dst = torch.tensor([k[1] for k, _ in ordered])
        self.t = torch.tensor([v[0] for _, v in ordered])
        self.msg = torch.tensor([v[1] for _, v in ordered], dtype=torch.float32)
        self.cutoffs = sorted(self.d.rows.cutoff.unique())
        self.rows_at = {c: np.flatnonzero((self.d.rows.cutoff == c).to_numpy()) for c in self.cutoffs}
        self.seed_at = {c: torch.tensor([ids["P:" + self.d.rows.doi.iloc[i]] for i in self.rows_at[c]]) for c in self.cutoffs}
        self.upto = {c: int(np.searchsorted(self.t.numpy(), day(c), side="right")) for c in self.cutoffs}
        # node features for EvolveGCN
        n = len(ids)
        self.node_day = torch.full((n,), 10 ** 6)
        self.node_static = torch.zeros(n, 4)
        for doi, p in self.d.papers.items():
            k = ids["P:" + doi]
            self.node_day[k] = day(p["published"])
            self.node_static[k] = torch.tensor([1.0, 0.0, 1.0, 0.0])
        for key, (c, p) in info.items():
            k = ids[key]
            self.node_day[k] = day(c["date"])
            self.node_static[k] = torch.tensor([0.0, float(c["date"] > p["retraction"]), float(c["field"] == p["field"]), float(c["type"] == "review")])

    def fit_tgn(self, seed, use_memory=True):
        torch.manual_seed(seed)
        n = len(self.ids)
        model = TGN(n, self.msg.shape[1], self.tab.shape[1], use_memory)
        head = Head(16 + self.tab.shape[1])
        params = list(model.parameters()) + list(head.parameters())
        opt = torch.optim.Adam(params, lr=LR, weight_decay=1e-4)
        assoc = torch.empty(n, dtype=torch.long)
        last_val = max((i for i, c in enumerate(self.cutoffs) if self.val[self.rows_at[c]].any()), default=0)

        def sweep(train: bool, stop: int):
            model.train(train)
            head.train(train)
            model.memory.reset_state()
            loader = LastNeighborLoader(n, size=20)
            done, outputs = 0, torch.zeros(len(self.d.rows), 3, 3)
            for i, c in enumerate(self.cutoffs[:stop + 1]):
                hi = self.upto[c]
                for s in range(done, hi, 500):
                    e = slice(s, min(s + 500, hi))
                    model.memory.update_state(self.src[e], self.dst[e], self.t[e], self.msg[e])
                    loader.insert(self.src[e], self.dst[e])
                done = hi
                rows = self.rows_at[c]
                if train and not self.train[rows].any():
                    model.memory.detach()
                    continue
                out = head(torch.cat([model.embed(self.seed_at[c], day(c), loader, assoc, self.t, self.msg), self.tab[rows]], 1))
                if train:
                    opt.zero_grad()
                    loss_fn(out, self.y[rows], self.train[rows]).backward()
                    opt.step()
                else:
                    outputs[rows] = out.detach()
                model.memory.detach()
            return outputs

        best, state, bad, epochs = np.inf, None, 0, 0
        for epoch in range(EPOCHS):
            sweep(True, last_val)
            with torch.no_grad():
                out = sweep(False, last_val)
            score = float(loss_fn(out[self.val_idx], self.y[self.val_idx], self.val[self.val_idx]))
            epochs = epoch + 1
            if score < best - 1e-4:
                best, bad = score, 0
                state = ({k: v.clone() for k, v in model.state_dict().items()}, {k: v.clone() for k, v in head.state_dict().items()})
            else:
                bad += 1
                if bad >= PATIENCE:
                    break
        model.load_state_dict(state[0])
        head.load_state_dict(state[1])
        with torch.no_grad():
            out = sweep(False, len(self.cutoffs) - 1)
        return out, epochs, sum(p.numel() for p in params)

    def adjacency(self, cutoff):
        n, hi = len(self.ids), self.upto[cutoff]
        loops = torch.arange(n)
        a = torch.cat([self.src[:hi], self.dst[:hi], loops])
        b = torch.cat([self.dst[:hi], self.src[:hi], loops])
        deg = torch.zeros(n).index_add_(0, a, torch.ones(len(a)))
        val = 1 / torch.sqrt(deg[a] * deg[b])
        adj = torch.sparse_coo_tensor(torch.stack([a, b]), val, (n, n)).coalesce().to_sparse_csr()
        age = (day(cutoff) - self.node_day).float() / 3652
        visible = (age >= 0).float()
        x = torch.cat([self.node_static * visible[:, None], (age.clamp(min=0))[:, None]], 1)
        return adj, x

    def fit_evolve(self, seed):
        torch.manual_seed(seed)
        if not hasattr(self, "adj_cache"):
            self.adj_cache = {c: self.adjacency(c) for c in self.cutoffs}
        model = EvolveGCNO(5, self.tab.shape[1])
        opt = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=1e-4)
        last_val = max(i for i, c in enumerate(self.cutoffs) if self.val[self.rows_at[c]].any())

        def sweep(stop):
            w1, w2 = model.w1, model.w2
            outputs = {}
            for i, c in enumerate(self.cutoffs[:stop + 1]):
                if i:
                    w1, w2 = model.evolve(w1, w2)
                adj, x = self.adj_cache[c]
                h = model.encode(adj, x, w1, w2)
                outputs[c] = model.head(torch.cat([h[self.seed_at[c]], self.tab[self.rows_at[c]]], 1))
            out = torch.zeros(len(self.d.rows), 3, 3)
            for c, o in outputs.items():
                out = out.index_copy(0, torch.from_numpy(self.rows_at[c]), o)
            return out

        best, state, bad, epochs = np.inf, None, 0, 0
        for epoch in range(EPOCHS * 3):          # one optimiser step per epoch: a full pass through time
            model.train()
            opt.zero_grad()
            out = sweep(last_val)
            loss_fn(out[self.train_idx], self.y[self.train_idx], self.train[self.train_idx]).backward()
            opt.step()
            model.eval()
            with torch.no_grad():
                score = float(loss_fn(sweep(last_val)[self.val_idx], self.y[self.val_idx], self.val[self.val_idx]))
            epochs = epoch + 1
            if score < best - 1e-4:
                best, state, bad = score, {k: v.clone() for k, v in model.state_dict().items()}, 0
            else:
                bad += 1
                if bad >= PATIENCE * 3:
                    break
        model.load_state_dict(state)
        model.eval()
        with torch.no_grad():
            return sweep(len(self.cutoffs) - 1), epochs

    def train_graph_model(self, name: str, seed: int):
        path = CKPT / f"{dataset_version()}_{name}_{seed}.npz"
        if path.exists():
            z = np.load(path)
            return z["out"], json.loads(str(z["meta"]))
        torch.manual_seed(seed)
        n_tab = self.tab.shape[1]
        t = time.time()
        params = None
        if name.startswith("tgn"):
            out, epochs, params = self.fit_tgn(seed, use_memory=name == "tgn")
        elif name == "evolvegcn_o":
            out, epochs = self.fit_evolve(seed)
            params = sum(p.numel() for p in EvolveGCNO(5, n_tab).parameters())
        else:
            model = {"graphsage": lambda: Static("sage", n_tab), "gat": lambda: Static("gat", n_tab),
                     "graphsage_no_edges": lambda: Static("sage", n_tab, use_edges=False),
                     "graphsage_graph_only": lambda: Static("sage", n_tab, use_tab=False),
                     "tgat_style": lambda: TGATStyle(n_tab), "tgat_no_time": lambda: TGATStyle(n_tab, use_time=False)}[name]()
            out, epochs = self.fit_snapshot(model, seed)
            params = sum(p.numel() for p in model.parameters())
        meta = {"seconds": round(time.time() - t, 1), "epochs": epochs, "parameters": params,
                "process_peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}
        out = out.numpy()
        CKPT.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, out=out, meta=json.dumps(meta))
        print(name, seed, meta, flush=True)
        return out, meta


def tabular_models(b: Bench):
    """Rate, logistic, random forest, LightGBM on the same rows. Returns raw probabilities / counts per horizon."""
    d = b.d
    x = d.tab
    n = len(x)
    out = {name: np.zeros((n, 3, 3), np.float64) for name in ("rate", "logistic", "random_forest", "lightgbm")}
    seconds = {name: 0.0 for name in out}
    for j, h in enumerate(HORIZONS):
        tr, va = d.split[:, j] == "train", d.split[:, j] == "val"
        rate = d.rows.n_12m.to_numpy(float) * h / 12
        out["rate"][:, j, 0] = 1 - np.exp(-(rate + 0.25 * h / 12))
        out["rate"][:, j, 1] = rate
        base_field = d.y_field[tr, j].mean()
        out["rate"][:, j, 2] = base_field
        grids = classifiers()
        for name in ("logistic", "random_forest", "lightgbm"):
            t = time.time()
            for task, y in ((0, d.y_any[:, j]), (2, d.y_field[:, j])):
                best = None
                for params, make in grids[name]:
                    m = make().fit(x[tr], y[tr])
                    p = m.predict_proba(x[va])[:, 1].clip(1e-6, 1 - 1e-6)
                    loss = -np.mean(y[va] * np.log(p) + (1 - y[va]) * np.log(1 - p))
                    if best is None or loss < best[0]:
                        best = (loss, m)
                out[name][:, j, task] = best[1].predict_proba(x)[:, 1]
            ly = np.log1p(d.y_count[:, j])
            if name == "random_forest":
                m = RandomForestRegressor(300, min_samples_leaf=5, max_features=0.5, n_jobs=2, random_state=SEED).fit(x[tr], ly[tr])
                out[name][:, j, 1] = np.expm1(m.predict(x))
            elif name == "lightgbm":
                m = lgb.LGBMRegressor(n_estimators=300, learning_rate=0.03, num_leaves=15, min_child_samples=30, verbose=-1, n_jobs=2, random_state=SEED).fit(x[tr], ly[tr])
                out[name][:, j, 1] = np.expm1(m.predict(x))
            else:
                from sklearn.linear_model import PoissonRegressor
                sc = StandardScaler().fit(x[tr])
                m = PoissonRegressor(alpha=0.1, max_iter=2000).fit(sc.transform(x[tr]), d.y_count[tr, j])
                out[name][:, j, 1] = np.minimum(m.predict(sc.transform(x)), d.y_count[tr, j].max() * 3)
            seconds[name] += time.time() - t
    return out, {k: {"seconds": round(v, 1)} for k, v in seconds.items()}


def main() -> None:
    torch.set_num_threads(2)
    b = Bench()
    d = b.d
    with experiment("module_10", "temporal_graph_benchmark", CONFIG) as run:
        preds, meta = tabular_models(b)
        seed_preds = {}
        for name in MAIN + ABLATIONS:
            seeds = SEEDS if name in MAIN else ABLATION_SEEDS
            runs, metas = [], []
            for s in seeds:
                out, m = b.train_graph_model(name, s)
                p = np.zeros_like(out, dtype=np.float64)
                p[:, :, 0] = 1 / (1 + np.exp(-out[:, :, 0]))
                p[:, :, 1] = np.exp(np.clip(out[:, :, 1], -6, 6))
                p[:, :, 2] = 1 / (1 + np.exp(-out[:, :, 2]))
                runs.append(p)
                metas.append(m)
            seed_preds[name] = runs
            preds[name] = np.mean(runs, axis=0)
            meta[name] = {"seeds": len(seeds), "seconds": round(sum(m["seconds"] for m in metas), 1), "parameters": metas[0]["parameters"],
                          "mean_epochs": float(np.mean([m["epochs"] for m in metas])), "process_peak_rss_mb": max(m["process_peak_rss_mb"] for m in metas)}

        horizons, rows = {}, []
        doi = d.rows.doi.to_numpy()
        for j, h in enumerate(HORIZONS):
            te, ca = np.flatnonzero(d.split[:, j] == "test"), np.flatnonzero(d.split[:, j] == "cal")
            truth = {"any": d.y_any[:, j].astype(int), "count": d.y_count[:, j], "new_field": d.y_field[:, j].astype(int)}
            res, loss_vec = {}, {}
            for name, p in preds.items():
                r = {}
                for task, k in (("any", 0), ("new_field", 2)):
                    y = truth[task]
                    cal = platt(p[ca, j, k].clip(1e-6, 1 - 1e-6), y[ca])
                    q = cal(p[te, j, k].clip(1e-6, 1 - 1e-6))
                    thr = best_threshold(y[ca], cal(p[ca, j, k].clip(1e-6, 1 - 1e-6)))
                    r[task] = binary(y[te], q, thr)
                    loss_vec[(name, task)] = (q - y[te]) ** 2
                    r[task]["pr_auc_ci95"] = cluster_bootstrap(doi[te], lambda i, q=q, y=y: average_precision_score(y[te][i], q[i]), 500)
                err = np.abs(truth["count"][te] - p[te, j, 1])
                loss_vec[(name, "count")] = err
                r["count"] = {"mae": float(err.mean()), "rmse": float(np.sqrt(np.mean((truth["count"][te] - p[te, j, 1]) ** 2))),
                              "mae_ci95": cluster_bootstrap(doi[te], lambda i, err=err: err[i].mean(), 500)}
                if name in seed_preds:
                    r["seed_spread"] = {
                        "pr_auc_any_sd": float(np.std([average_precision_score(truth["any"][te], s[te, j, 0]) for s in seed_preds[name]], ddof=1)),
                        "mae_count_sd": float(np.std([np.abs(truth["count"][te] - s[te, j, 1]).mean() for s in seed_preds[name]], ddof=1))}
                res[name] = r
                rows.append({"horizon": h, "model": name, "pr_auc_any": r["any"]["pr_auc"], "brier_any": r["any"]["brier"],
                             "mae_count": r["count"]["mae"], "pr_auc_new_field": r["new_field"]["pr_auc"], "brier_new_field": r["new_field"]["brier"]})
            # paired comparisons against the best tabular model, chosen on validation-period loss
            va = np.flatnonzero(d.split[:, j] == "val")
            val_loss = {n: float(np.abs(d.y_count[va, j] - preds[n][va, j, 1]).mean()) for n in ("logistic", "random_forest", "lightgbm")}
            val_brier = {n: float(np.mean((preds[n][va, j, 0] - d.y_any[va, j]) ** 2)) for n in ("logistic", "random_forest", "lightgbm")}
            val_field = {n: float(np.mean((preds[n][va, j, 2] - d.y_field[va, j]) ** 2)) for n in ("logistic", "random_forest", "lightgbm")}
            ref = {"any": min(val_brier, key=val_brier.get), "count": min(val_loss, key=val_loss.get), "new_field": min(val_field, key=val_field.get)}
            paired = {}
            for name in MAIN:
                paired[name] = {}
                for task in TASKS:
                    diff = loss_vec[(name, task)] - loss_vec[(ref[task], task)]
                    paired[name][task] = {"reference": ref[task], "mean_loss_difference": float(diff.mean()),
                                          "ci95": cluster_bootstrap(doi[te], lambda i, diff=diff: diff[i].mean(), 2000)}
            for name, (base, task_list) in {"graphsage_no_edges": ("graphsage", TASKS), "graphsage_graph_only": ("graphsage", TASKS),
                                            "tgat_no_time": ("tgat_style", TASKS), "tgn_no_memory": ("tgn", TASKS)}.items():
                paired[name] = {}
                for task in task_list:
                    diff = loss_vec[(name, task)] - loss_vec[(base, task)]
                    paired[name][task] = {"reference": base, "mean_loss_difference": float(diff.mean()),
                                          "ci95": cluster_bootstrap(doi[te], lambda i, diff=diff: diff[i].mean(), 2000)}
            horizons[str(h)] = {"test_rows": int(len(te)), "test_papers": int(len(set(doi[te]))),
                                "prevalence": {"any": float(truth["any"][te].mean()), "new_field": float(truth["new_field"][te].mean())},
                                "models": res, "paired_loss_differences": paired}
            pd.DataFrame({"doi": doi[te], "cutoff": d.rows.cutoff.to_numpy()[te], "y_any": truth["any"][te], "y_count": truth["count"][te], "y_new_field": truth["new_field"][te],
                          **{f"{n}_{t}": p[te, j, k].round(5) for n, p in preds.items() for k, t in enumerate(TASKS)}}).to_csv(run.dir / f"test_predictions_h{h}.csv.gz", index=False)
        run.results = run.results | {"horizons": horizons, "compute": meta, "nodes": len(b.ids), "events": int(len(b.t)),
                                     "loss_definitions": {"any": "squared error of calibrated probability", "new_field": "squared error of calibrated probability", "count": "absolute error"}}
        run.save("results.json", run.results)
        run.artifacts.append(table("m10_benchmark", pd.DataFrame(rows)))
        names = [n for n in preds if n not in ABLATIONS]
        res = horizons["12"]["models"]
        run.artifacts += figures.dot_interval("m10_pr_auc_12m", names, [res[n]["any"]["pr_auc"] for n in names], [res[n]["any"]["pr_auc_ci95"] for n in names],
                                              "Test PR-AUC (95% paper-bootstrap CI)", "Temporal graph benchmark: any new citation, 12 months")
        print(json.dumps({h: {n: (round(m["any"]["pr_auc"], 3), round(m["any"]["brier"], 4), round(m["count"]["mae"], 3), round(m["new_field"]["pr_auc"], 3)) for n, m in v["models"].items()} for h, v in horizons.items()}))


if __name__ == "__main__":
    main()
