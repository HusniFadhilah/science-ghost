"""Paths, experiment registry and statistics shared by all modules."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import platform
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from pipeline.sg.common import CACHE, ROOT, SEED, read_json, write_json

DATA = ROOT / "data" / "research"
DATASETS = DATA / "datasets"
FIGURES = ROOT / "figures"
TABLES = ROOT / "tables"
REPORTS = ROOT / "reports"
EXPERIMENTS = ROOT / "experiments"
REGISTRY = EXPERIMENTS / "registry.jsonl"

CACHE_DIR = CACHE
CENSOR = "2026-06-30"      # outcome data after this date is treated as not yet indexed
START_VAL, START_CAL, START_TEST = "2017-06-30", "2020-06-30", "2023-06-30"
HORIZONS = (6, 12, 24)


def add_months(date: str, months: int) -> str:
    """Month-end arithmetic on month-end cutoffs."""
    d = dt.date.fromisoformat(date)
    total = d.year * 12 + d.month - 1 + months
    y, m = divmod(total, 12)
    first_next = dt.date(y + (m + 1) // 12, (m + 1) % 12 + 1, 1)
    return (first_next - dt.timedelta(days=1)).isoformat()


def dataset_version() -> str:
    """Hash of the collected source files. Changes whenever the inputs change."""
    manifest = DATASETS / "manifest.json"
    return read_json(manifest)["version"] if manifest.exists() else "unbuilt"


def software() -> dict:
    import importlib.metadata as md
    out = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "scikit-learn", "lightgbm", "xgboost", "torch", "statsmodels", "lifelines", "scipy", "networkx"):
        try:
            out[name] = md.version(name)
        except md.PackageNotFoundError:
            pass
    return out


def hardware() -> dict:
    return {"cpus": os.cpu_count(), "gpu": False, "machine": platform.machine()}


def _jsonable(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.ndarray):
        return _jsonable(x.tolist())
    return x


class Run:
    def __init__(self, module: str, name: str, config: dict):
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        self.id = f"{module}-{name}-{stamp}"
        self.dir = EXPERIMENTS / "runs" / self.id
        self.dir.mkdir(parents=True, exist_ok=False)   # never overwrite an earlier run
        self.module, self.name, self.config = module, name, config
        self.results: dict = {}
        self.artifacts: list[str] = []

    def save(self, filename: str, obj) -> None:
        path = self.dir / filename
        write_json(path, _jsonable(obj))
        self.artifacts.append(str(path.relative_to(ROOT)))


@contextmanager
def experiment(module: str, name: str, config: dict):
    """Append one record per execution to the registry, including failures."""
    run = Run(module, name, config)
    started, status, error = time.time(), "completed", None
    try:
        yield run
    except Exception:
        status, error = "failed", traceback.format_exc()[-3000:]
        raise
    finally:
        record = {
            "id": run.id, "module": module, "name": name, "status": status,
            "dataset_version": dataset_version(), "observation_end": CENSOR,
            "config": _jsonable(config), "seed": config.get("seed", SEED),
            "hardware": hardware(), "software": software(),
            "started": dt.datetime.fromtimestamp(started, dt.timezone.utc).isoformat(timespec="seconds"),
            "runtime_s": round(time.time() - started, 1),
            "results": _jsonable(run.results), "artifacts": run.artifacts, "error": error,
        }
        REGISTRY.parent.mkdir(parents=True, exist_ok=True)
        with open(REGISTRY, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def registry() -> list[dict]:
    if not REGISTRY.exists():
        return []
    return [json.loads(line) for line in REGISTRY.read_text(encoding="utf-8").splitlines() if line]


def latest(module: str, filename: str):
    """Artifact from the most recent completed run of a module that produced it."""
    for rec in reversed(registry()):
        if rec["module"] == module and rec["status"] == "completed":
            for a in rec["artifacts"]:
                if a.endswith("/" + filename):
                    return read_json(ROOT / a)
    raise FileNotFoundError(f"no completed run of {module} wrote {filename}")


def cluster_bootstrap(groups, stat, n: int = 1000, seed: int = SEED) -> list[float] | None:
    """95% percentile interval of stat(row_indices), resampling whole groups (papers)."""
    groups = np.asarray(groups)
    _, inverse = np.unique(groups, return_inverse=True)
    members = [np.flatnonzero(inverse == g) for g in range(inverse.max() + 1)]
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(n):
        idx = np.concatenate([members[g] for g in rng.integers(0, len(members), len(members))])
        try:
            values.append(stat(idx))
        except ValueError:   # e.g. a resample with a single class
            continue
    values = [v for v in values if np.isfinite(v)]
    return [float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))] if values else None


def benjamini_hochberg(pvalues: list[float]) -> list[float]:
    p = np.asarray(pvalues, float)
    order = np.argsort(p)
    adjusted = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.empty_like(p)
    out[order] = np.minimum(adjusted, 1)
    return out.tolist()


def table(name: str, frame) -> str:
    TABLES.mkdir(exist_ok=True)
    frame.to_csv(TABLES / f"{name}.csv", index=False)
    return f"tables/{name}.csv"
