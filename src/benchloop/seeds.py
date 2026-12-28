"""Which matches of our own island were looked at already, and which are kept for a decision.

A list in prose keeps nobody from playing a kept seed: matches of the band that a plan had set aside were played by a study of the same day (2026-12-28).
``harness/seeds.json`` holds the bands, and whoever starts matches asks here first. Examples of a project that make their own matches do not ask; they are
for bands that nobody keeps.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

FILE = "harness/seeds.json"


def load(base: Path) -> dict[str, list[list[Any]]]:
    file = base / FILE
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}


def _in(bands: Iterable[list[Any]], first: int, last: int) -> list[list[Any]]:
    return [band for band in bands if first <= band[1] and band[0] <= last]


def ask(base: Path, first: int, count: int, *, judge: str = "", frozen: Iterable[str] = (), told: Iterable[str] = ()) -> str:
    """What to write into the log of these matches. Raises when they are kept for a decision and this is none. ``judge``: AXIS-ROUND of a frozen card."""
    bands, last = load(base), first + count - 1
    kept = _in(bands.get("judge") or [], first, last)
    if judge:
        if judge not in frozen:
            raise ValueError(f"{judge} is not frozen, so nothing may be decided yet")
        if list(told):
            raise ValueError("a player that was told the truth decides nothing")
        if not any(low <= first and last <= high for low, high, *_ in kept):
            raise ValueError(f"seeds {first} to {last} were not kept for a decision; those of {FILE} are {bands.get('judge')}")
        if used := _in(bands.get("seen") or [], first, last):
            raise ValueError(f"seeds {used[0][0]} to {used[0][1]} decided or were looked at already: {used[0][2]}")
        return f"SEEDS {first} to {last} decide {judge}"
    if kept:
        raise ValueError(f"seeds {kept[0][0]} to {kept[0][1]} are kept for a decision (--judge AXIS-ROUND of a frozen card); take others")
    seen = _in(bands.get("seen") or [], first, last)
    open_ = _in(bands.get("choose") or [], first, last)
    return f"SEEDS {first} to {last}: " + (f"looked at before ({seen[0][2]})" if seen else f"for choosing ({open_[0][2]})" if open_ else "not in the list of those looked at; add them")


def rounds(rows: Iterable[Mapping[str, Any]]) -> set[str]:
    return {f"{row['axis']}-{row['round']}" for row in rows}
