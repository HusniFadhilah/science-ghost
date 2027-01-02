"""Rule-based citation-intent labels from an actual citing sentence. Mirrors web/src/lib/intent.ts."""
from __future__ import annotations

import re

from .common import ROOT, read_json

RULES = read_json(ROOT / "shared" / "intent_rules.json")
COMPILED = {k: [re.compile(p, re.I) for p in v] for k, v in RULES["patterns"].items()}


def classify(sentence: str | None) -> dict:
    """Multi-label. Returns 'unclear' (abstention) when no pattern matches; never a probability."""
    labels, matches = [], {}
    for label in RULES["priority"]:
        for pattern in COMPILED[label]:
            m = pattern.search(sentence or "")
            if m:
                labels.append(label)
                matches[label] = m.group(0)
                break
    if len(labels) > 1 and "neutral" in labels:
        labels.remove("neutral")
    return {"labels": labels or ["unclear"], "matched": matches, "method": RULES["version"]}
