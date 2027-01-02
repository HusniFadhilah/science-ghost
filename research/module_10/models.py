"""Static (GraphSAGE, GAT) and temporal (TGAT-style, TGN, EvolveGCN-O) encoders with a shared output head.

Output per row: 3 horizons x (any-citation logit, log expected count, new-field logit).
"""
from __future__ import annotations

from research.module_10 import compat  # noqa: F401  (must precede torch_geometric)

import torch
from torch import nn
from torch_geometric.nn import GATConv, SAGEConv, TGNMemory, TransformerConv
from torch_geometric.nn.models.tgn import IdentityMessage, LastAggregator

HIDDEN = 16
TIME = 8


class Head(nn.Module):
    def __init__(self, n_in: int):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, 48), nn.ReLU(), nn.Dropout(0.2), nn.Linear(48, 9))

    def forward(self, x):
        return self.net(x).view(-1, 3, 3)


class TimeEncoding(nn.Module):
    def __init__(self, dim: int = TIME):
        super().__init__()
        self.lin = nn.Linear(1, dim)

    def forward(self, years):
        return torch.cos(self.lin(years.view(-1, 1)))


class Static(nn.Module):
    """GraphSAGE / GAT over the snapshot neighbourhood: messages run both ways, no timestamps on edges."""

    def __init__(self, kind: str, n_tab: int, use_edges=True, use_tab=True):
        super().__init__()
        self.use_edges, self.use_tab = use_edges, use_tab
        make = (lambda a, b: SAGEConv(a, b)) if kind == "sage" else (lambda a, b: GATConv(a, b // 2, heads=2))
        self.c1, self.c2 = make(5, HIDDEN), make(HIDDEN, HIDDEN)
        self.head = Head(HIDDEN * 2 + (n_tab if use_tab else 0))

    def forward(self, g, tab):
        x, edge, when, roots, member, n = g
        if not self.use_edges:
            edge = edge[:, :0]
        both = torch.cat([edge, edge.flip(0)], 1)
        h = torch.relu(self.c1(x, both))
        h = torch.relu(self.c2(h, both))
        pooled = torch.zeros(n, h.shape[1]).index_add_(0, member, h) / torch.bincount(member, minlength=n)[:, None]
        parts = [h[roots], pooled] + ([tab] if self.use_tab else [])
        return self.head(torch.cat(parts, 1))


class TGATStyle(nn.Module):
    """Two layers of time-encoded multi-head attention along citation direction (citing -> cited)."""

    def __init__(self, n_tab: int, use_time=True):
        super().__init__()
        self.use_time = use_time
        self.time = TimeEncoding()
        self.c1 = TransformerConv(5, HIDDEN // 2, heads=2, edge_dim=TIME)
        self.c2 = TransformerConv(HIDDEN, HIDDEN // 2, heads=2, edge_dim=TIME)
        self.head = Head(HIDDEN + n_tab)

    def forward(self, g, tab):
        x, edge, when, roots, member, n = g
        t = self.time(when) if self.use_time else torch.zeros(len(when), TIME)
        h = torch.relu(self.c1(x, edge, t))
        h = torch.relu(self.c2(h, edge, t))
        return self.head(torch.cat([h[roots], tab], 1))


class TGN(nn.Module):
    """PyG TGNMemory (identity message, last aggregator, GRU memory) plus temporal attention over recent neighbours."""

    def __init__(self, num_nodes: int, raw_dim: int, n_tab: int, use_memory=True, out_dim: int = 9):
        super().__init__()
        self.use_memory = use_memory
        self.memory = TGNMemory(num_nodes, raw_dim, HIDDEN, TIME, message_module=IdentityMessage(raw_dim, HIDDEN, TIME),
                                aggregator_module=LastAggregator())
        self.time = TimeEncoding()
        self.attn = TransformerConv(HIDDEN, HIDDEN // 2, heads=2, edge_dim=TIME + raw_dim)

    def embed(self, seeds, now_days, loader, assoc, event_t, event_msg):
        n_id, edge_index, e_id = loader(seeds)
        assoc[n_id] = torch.arange(len(n_id))
        z, _ = self.memory(n_id)
        if not self.use_memory:
            z = torch.zeros_like(z)
        rel = self.time((now_days - event_t[e_id]).float() / 365.25)
        h = torch.relu(self.attn(z, edge_index, torch.cat([rel, event_msg[e_id]], 1)))
        return (h + z)[assoc[seeds]]


class EvolveGCNO(nn.Module):
    """EvolveGCN-O: a GRU evolves each GCN layer's weight matrix from one time step to the next."""

    def __init__(self, n_in: int, n_tab: int):
        super().__init__()
        self.w1 = nn.Parameter(torch.empty(n_in, HIDDEN))
        self.w2 = nn.Parameter(torch.empty(HIDDEN, HIDDEN))
        nn.init.xavier_uniform_(self.w1)
        nn.init.xavier_uniform_(self.w2)
        self.g1, self.g2 = nn.GRUCell(n_in, n_in), nn.GRUCell(HIDDEN, HIDDEN)
        self.head = Head(HIDDEN + n_tab)

    def evolve(self, w1, w2):
        # columns of W are the GRU batch; input and hidden state are the previous weights
        return self.g1(w1.T, w1.T).T, self.g2(w2.T, w2.T).T

    def encode(self, adj, x, w1, w2):
        h = torch.relu(torch.sparse.mm(adj, x @ w1))
        return torch.relu(torch.sparse.mm(adj, h @ w2))
