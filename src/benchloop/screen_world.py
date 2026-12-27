"""Pictures of screens and what a sentence names on them: what each leg of benchmark.screenspot gives.

The program that answers gets the picture and the sentence only. The boxes stay here. Three things are counted, in the order in which they can fail:

* the pieces: is there one with its middle inside the target? If not, only luck between two pieces can hit it.
* the comparing: is the piece that holds the middle of the target among the ten that fit best?
* the point: does it lie in the box of the target, as the benchmark counts?
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

NEAR = 10
LEGS = {"그림의 조각": "targets hold the middle of at least one piece of the picture",
        "견주기": f"targets have their piece among the {NEAR} that fit the sentence best",
        "자리 정하기": "points lie inside the target"}


def ask(items: Iterable[Mapping[str, Any]], pictures: str) -> list[dict[str, Any]]:
    """What the program is told. Sorted by picture, so that each is opened once."""
    return [{"id": item["id"], "picture": f"{pictures}/{item['img']}", "say": item["say"]} for item in sorted(items, key=lambda item: (item["img"], item["id"]))]


def inside(box: list[float], x: float, y: float) -> bool:
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def look(item: Mapping[str, Any], answer: Mapping[str, Any]) -> dict[str, bool]:
    """Leg -> whether it held, for one sentence. An answer without a point has lost all but nothing is known of its pieces."""
    if "x" not in answer:
        return dict.fromkeys(LEGS, False)
    columns, rows, fits, box = answer["columns"], answer["rows"], answer["fits"], item["box"]
    if len(fits) != columns * rows:
        raise ValueError(f"{item['id']}: {len(fits)} pieces, {columns} x {rows} were said")
    middle = min(rows - 1, int((box[1] + box[3]) / 2 * rows)) * columns + min(columns - 1, int((box[0] + box[2]) / 2 * columns))
    better = sum(fit > fits[middle] for fit in fits)
    level = sum(fit == fits[middle] for fit in fits) - 1  # pieces that fit just as well stand before it: a flat map finds nothing
    return dict(zip(LEGS, (any(inside(box, (at % columns + 0.5) / columns, (at // columns + 0.5) / rows) for at in range(len(fits))),
                           better + level < NEAR, inside(box, answer["x"], answer["y"]))))


def by_leg(items: Iterable[Mapping[str, Any]], answers: Iterable[Mapping[str, Any]], pieces: str) -> dict[str, dict[str, bool]]:
    """Leg -> sentence -> whether it held. Every sentence has to have one answer."""
    mine: dict[Any, Mapping[str, Any]] = {}
    for answer in answers:
        if answer["pieces"] == pieces:
            if answer["id"] in mine:
                raise ValueError(f"{answer['id']} was answered twice")
            mine[answer["id"]] = answer
    known = {item["id"]: item for item in items}
    if set(known) != set(mine):
        raise ValueError(f"{len(set(known) - set(mine))} sentences have no answer, {len(set(mine) - set(known))} answers have no sentence")
    held = {name: look(item, mine[name]) for name, item in known.items()}
    return {leg: {str(name): row[leg] for name, row in held.items()} for leg in LEGS}


def by_chance(items: Iterable[Mapping[str, Any]]) -> float:
    """How many of the targets a point anywhere on the picture would hit."""
    areas = [(item["box"][2] - item["box"][0]) * (item["box"][3] - item["box"][1]) for item in items]
    return sum(areas) / len(areas)
