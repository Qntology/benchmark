"""Which element of a page is meant? The same candidates ordered by words, by meaning and by both, as logis-center gives them.

``features`` come from ``scripts/run_mind2web1_rerank.py``: for every action its candidates as [right, rank of the official ranker,
its score, meaning, words, place in the mixed order]. Numbers only, no text of a page.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

WAYS = {"words": 4, "meaning": 3, "both": 5}
LEGS = {"words": "후보 모으기", "meaning": "허브 누르기", "both": "순위 합치기"}
NEAR = 10


def place(rows: Sequence[Sequence[Any]], way: str) -> int | None:
    """Where the first right element stands in this order, from 0; None when it is not among the candidates. Ties count against the way."""
    column = WAYS[way]
    if not any(row[0] for row in rows):
        return None
    if way == "both":
        return min((row[column] for row in rows if row[0] and row[column] is not None), default=None)
    value = lambda row: float("-inf") if row[column] is None else row[column]  # noqa: E731
    best = max(value(row) for row in rows if row[0])
    return sum(value(row) >= best for row in rows if not row[0])


def scores(features: Mapping[str, Mapping[str, Any]], way: str) -> dict[str, float]:
    """1 for the first place, 1/2 for the second, 0 when it is not there."""
    return {f"action {number:04d}": 0.0 if (at := place(row["rows"], way)) is None else 1 / (at + 1) for number, row in enumerate(features.values())}


def by_leg(features: Mapping[str, Mapping[str, Any]]) -> dict[str, dict[str, bool]]:
    return {leg: {name: score >= 1 / NEAR for name, score in scores(features, way).items()} for way, leg in LEGS.items()}
