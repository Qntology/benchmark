"""Two ways to do the same thing on the same places, a line of JSON for each: is the second better, and may one say so?

Sixteen matches said that a player came to a rifle 17 s sooner, and sixteen others that it came 15 s later. The first sixteen were those on which the
change had been made (2026-12-31). So a comparison says by itself which of its places had been looked at before, and calls that no result.
"""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from statistics import mean, stdev
from typing import Any


def rows(text: str) -> dict[int, dict[str, Any]]:
    return {int(row["seed"]): row for line in text.splitlines() if line.strip().startswith("{") for row in [json.loads(line)]}


def looked_at(seeds: Iterable[int], known: Iterable[Iterable[Any]]) -> list[int]:
    """Those that somebody has looked at before, by harness/seeds.json."""
    spans = [(int(span[0]), int(span[1])) for span in map(list, known)]
    return [seed for seed in seeds if any(first <= seed <= last for first, last in spans)]


def value(row: Mapping[str, Any], field: str, missing: float | None) -> float | None:
    """What a row says, true as one. ``missing``: what counts for a thing that never came, as the whole time for a rifle never found."""
    said = row.get(field)
    return missing if said is None else float(said)


def compare(before: Mapping[int, Mapping[str, Any]], after: Mapping[int, Mapping[str, Any]], field: str, missing: float | None = None,
            known: Iterable[Iterable[Any]] = (), booked: str | None = None) -> dict[str, Any]:
    """``booked``: the words in harness/seeds.json by which exactly these places were set aside for this comparison before it ran. A row of places that is
    longer or shorter than those compared was not booked for them."""
    seeds = sorted(set(before) & set(after))
    known = [span for span in map(list, known) if not (booked and seeds and span[2:] == [booked] and span[:2] == [seeds[0], seeds[-1]])]
    both = [(value(before[s], field, missing), value(after[s], field, missing)) for s in seeds]
    both = [(a, b) for a, b in both if a is not None and b is not None]
    if len(both) < 2:
        raise ValueError(f"only {len(both)} places are in both")
    moved = [b - a for a, b in both]
    old = looked_at(seeds, known)
    return {"places": len(both), "before": mean(a for a, _ in both), "after": mean(b for _, b in both), "moved": mean(moved), "off": stdev(moved) / len(moved) ** 0.5,
            "up": sum(m > 0 for m in moved), "down": sum(m < 0 for m in moved), "looked_at": len(old), "only_one": len(set(before) ^ set(after)),
            "result": not old and len(moved) >= 8}


def says(found: Mapping[str, Any], field: str) -> str:
    line = f"{field}: {found['before']:.3g} -> {found['after']:.3g} on {found['places']} places, {found['moved']:+.3g} ± {found['off']:.2g}, up {found['up']} down {found['down']}"
    if found["only_one"]:
        line += f"; {found['only_one']} places are in one of the two only"
    if found["looked_at"]:
        return line + f"\nNO RESULT: {found['looked_at']} of these places had been looked at before (harness/seeds.json). Play it on places nobody has seen"
    return line + ("" if found["result"] else "\nNO RESULT: fewer than eight places")
