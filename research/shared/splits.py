"""Purged chronological splits: an earlier split's outcome windows close before the next split begins."""
from __future__ import annotations

from .common import START_CAL, START_TEST, START_VAL, add_months

NAMES = ("train", "val", "cal", "test")


def assign(cutoff: str, horizon: int) -> str | None:
    end = add_months(cutoff, horizon)
    if cutoff >= START_TEST:
        return "test"
    for name, start, stop in (("cal", START_CAL, START_TEST), ("val", START_VAL, START_CAL), ("train", "0000", START_VAL)):
        if start <= cutoff < stop:
            return name if end <= stop else None   # purged
    return None


def split(frame, horizon: int) -> dict:
    part = frame[frame.horizon == horizon].copy()
    part["split"] = [assign(c, horizon) for c in part.cutoff]
    return {n: part[part.split == n].reset_index(drop=True) for n in NAMES}
