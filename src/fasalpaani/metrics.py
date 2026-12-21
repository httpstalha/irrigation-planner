"""Small evaluation helpers (synthetic-data sanity checks, not field trials)."""
from __future__ import annotations


def pct_saved(baseline: float, planned: float) -> float:
    if baseline <= 0:
        raise ValueError("baseline must be > 0")
    return (baseline - planned) / baseline * 100.0


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("values must not be empty")
    return sum(values) / len(values)
