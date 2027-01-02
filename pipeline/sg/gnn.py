"""Optional stage: snapshot GraphSAGE (mean aggregator, plain PyTorch) vs the same network without edges.

Each example is the citation neighbourhood visible at 31 December of the cutoff year.
Requires `torch`; the web application never does.
"""
from __future__ import annotations

import json

import numpy as np
import torch
from torch import nn

from . import features as ft
from .common import ROOT, today, write_json
from .train import CONFIG, count_metrics, panel, paper_bootstrap_diff, transform, views

MAX_NODES = 150
SEEDS = [1, 2, 3, 4, 5]


def snapshot(view: dict, cutoff: int):
    """Node 0 is the retracted paper; others are the most recent visible citing records."""
    past = sorted((c for c in view["citers"] if c["date"] <= f"{cutoff}-12-31"), key=lambda c: (c["date"], c["id"]))[-MAX_NODES:]
    index = {c["id"]: i + 1 for i, c in enumerate(past)}
    x = np.zeros((len(past) + 1, 5), np.float32)
    x[0] = [1, (cutoff - int(view["published"][:4])) / 10, 0, 1, 0]
    for c in past:
        x[index[c["id"]]] = [0, (cutoff - int(c["date"][:4])) / 10, int(c["date"] > view["retraction"]),
                             int(c["field"] == view["field"]), int(c["type"] == "review")]
    edges = [(index[c["id"]], 0) for c in past]
    edges += [(index[a], index[b]) for a, b in view["intra"] if a in index and b in index]
    return x, edges


def batch(graphs):
    xs, src, dst, roots, members, offset = [], [], [], [], [], 0
    for k, (x, edges) in enumerate(graphs):
        xs.append(x)
        for a, b in edges:  # messages in both directions
            src += [offset + a, offset + b]
            dst += [offset + b, offset + a]
        roots.append(offset)
        members += [k] * len(x)
        offset += len(x)
    return (torch.from_numpy(np.concatenate(xs)), torch.tensor(src), torch.tensor(dst),
            torch.tensor(roots), torch.tensor(members), len(graphs))


class Sage(nn.Module):
    def __init__(self, n_tab: int, use_edges: bool, hidden: int = 16):
        super().__init__()
        self.use_edges = use_edges
        self.l1, self.l2 = nn.Linear(10, hidden), nn.Linear(hidden * 2, hidden)
        self.head = nn.Sequential(nn.Linear(n_tab + hidden * 2, 32), nn.ReLU(), nn.Dropout(0.2), nn.Linear(32, 1))

    def aggregate(self, h, src, dst):
        if not self.use_edges:
            return torch.zeros_like(h)
        out = torch.zeros_like(h).index_add_(0, dst, h[src])
        degree = torch.zeros(len(h)).index_add_(0, dst, torch.ones(len(dst))).clamp(min=1)
        return out / degree[:, None]

    def forward(self, g, tab):
        x, src, dst, roots, members, n = g
        h = torch.relu(self.l1(torch.cat([x, self.aggregate(x, src, dst)], 1)))
        h = torch.relu(self.l2(torch.cat([h, self.aggregate(h, src, dst)], 1)))
        pooled = torch.zeros(n, h.shape[1]).index_add_(0, members, h)
        pooled /= torch.bincount(members, minlength=n)[:, None]
        return self.head(torch.cat([tab, h[roots], pooled], 1)).squeeze(1).clamp(-6, 7)


def run(data, frames, use_edges: bool, seed: int):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    graphs = {k: [snapshot(data[r.doi], r.cutoff) for r in f.itertuples()] for k, f in frames.items()}
    tab = {k: transform(f[ft.TABULAR]) for k, f in frames.items()}
    mean, sd = tab["train"].mean(0), tab["train"].std(0) + 1e-9
    tab = {k: torch.tensor((v - mean) / sd, dtype=torch.float32) for k, v in tab.items()}
    y = {k: torch.tensor(f.y.to_numpy(np.float32)) for k, f in frames.items()}
    full = {k: batch(graphs[k]) for k in ("val", "test")}
    model = Sage(tab["train"].shape[1], use_edges)
    opt = torch.optim.Adam(model.parameters(), lr=0.01, weight_decay=1e-4)
    loss_fn = nn.PoissonNLLLoss(log_input=True)
    best, state, patience = float("inf"), None, 0
    for _ in range(60):
        model.train()
        order = rng.permutation(len(graphs["train"]))
        for i in range(0, len(order), 64):
            ids = order[i:i + 64]
            opt.zero_grad()
            loss_fn(model(batch([graphs["train"][j] for j in ids]), tab["train"][ids]), y["train"][ids]).backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            score = float(loss_fn(model(full["val"], tab["val"]), y["val"]))
        if score < best - 1e-4:
            best, state, patience = score, {k: v.clone() for k, v in model.state_dict().items()}, 0
        else:
            patience += 1
            if patience >= 8:
                break
    model.load_state_dict(state)
    model.eval()
    with torch.no_grad():
        return torch.exp(model(full["test"], tab["test"])).numpy()


def main() -> None:
    torch.set_num_threads(2)
    data = views()
    frames = {"train": panel(data, *CONFIG["train_cutoffs"]), "val": panel(data, *CONFIG["validation_cutoffs"]),
              "test": panel(data, *CONFIG["test_cutoffs"])}
    test = frames["test"]
    out, preds = {}, {}
    for name, use_edges in (("graphsage", True), ("same_network_no_edges", False)):
        runs = [run(data, frames, use_edges, s) for s in SEEDS]
        maes = [count_metrics(test.y.values, p)["mae"] for p in runs]
        preds[name] = np.mean(runs, axis=0)
        out[name] = {"seed_mae_mean": float(np.mean(maes)), "seed_mae_sd": float(np.std(maes, ddof=1)),
                     "ensemble": count_metrics(test.y.values, preds[name])}
        print(name, out[name], flush=True)
    out["difference_in_mae_graph_minus_no_edges"] = paper_bootstrap_diff(test, preds["graphsage"], preds["same_network_no_edges"])
    out.update(run=today(), torch=torch.__version__, seeds=SEEDS, device="cpu", max_nodes=MAX_NODES)
    (ROOT / "configs" / "gnn_v1.results.json").write_text(json.dumps(out, indent=1))
    models = ROOT / "web" / "public" / "data" / "models.json"
    if models.exists():
        merged = json.loads(models.read_text())
        merged["gnn"] = out
        write_json(models, merged)
    print(out["difference_in_mae_graph_minus_no_edges"])


if __name__ == "__main__":
    main()
