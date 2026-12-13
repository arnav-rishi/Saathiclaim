"""Synthetic registry + confusable-aware fuzzy matching.

The registry is only used to *suggest* a likely intended value during read-back.
A miss never blocks the claim: judges may use numbers that are not in it.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

REGISTRY_PATH = Path(__file__).resolve().parents[2] / "data" / "registry.json"

# Acoustically / visually confusable groups (plan 5.2 + a few common extras)
CONFUSABLE_GROUPS = [
    "MN", "BDPTVEG", "SFX", "59", "0O", "1I", "8A", "JG", "CZ", "QU", "2U", "4A",
]
_CONF: dict[tuple[str, str], float] = {}
for g in CONFUSABLE_GROUPS:
    for a in g:
        for b in g:
            if a != b:
                _CONF[(a, b)] = 0.5


def sub_cost(a: str, b: str) -> float:
    if a == b:
        return 0.0
    return _CONF.get((a, b), 1.0)


def weighted_distance(a: str, b: str) -> float:
    """Levenshtein distance with cheaper substitutions for confusable characters."""
    n, m = len(a), len(b)
    prev = [float(j) for j in range(m + 1)]
    for i in range(1, n + 1):
        cur = [float(i)] + [0.0] * m
        for j in range(1, m + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + sub_cost(a[i - 1], b[j - 1]))
        prev = cur
    return prev[m]


@dataclass
class Match:
    value: str
    distance: float
    exact: bool


@lru_cache(maxsize=1)
def load() -> dict:
    try:
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        return data
    except FileNotFoundError:
        return {"entries": []}


def entries() -> list[dict]:
    return load().get("entries", [])


def best_match(value: str, field: str, max_distance: float = 2.0) -> Match | None:
    """Return the unique closest registry value within max_distance (or an exact hit)."""
    if not value:
        return None
    candidates: list[tuple[float, str]] = []
    for e in entries():
        v = e.get(field, "")
        if not v:
            continue
        if abs(len(v) - len(value)) > 2:
            continue
        d = weighted_distance(value, v)
        if d == 0:
            return Match(v, 0.0, True)
        # do not over-correct very short strings
        limit = min(max_distance, max(1.0, len(value) / 4))
        if d <= limit:
            candidates.append((d, v))
    if not candidates:
        return None
    candidates.sort()
    if len(candidates) > 1 and candidates[0][0] == candidates[1][0]:
        return None  # ambiguous -> don't guess
    d, v = candidates[0]
    return Match(v, d, False)


def lookup(policy: str | None = None, vehicle: str | None = None) -> dict | None:
    for e in entries():
        if policy and e.get("policy_number") == policy:
            return e
        if vehicle and e.get("vehicle_number") == vehicle:
            return e
    return None
