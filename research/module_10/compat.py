"""torch 2.16 removed torch.jit.script, which torch_geometric 2.8 still calls at import time."""
import torch

if not hasattr(torch.jit, "script"):
    torch.jit.script = lambda obj, *args, **kwargs: obj
