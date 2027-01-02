"""Whether the answers of a lesson for the eye point at something that is in the picture.

The island knows where everybody is, also whom nobody could see: behind the rifle before the camera, in a black corner, in a window burnt
white (2027-01-01). An eye taught on that learns rifles and darkness as people. Here the pictures themselves are asked, not the island:
a place without any edge or shade shows nobody."""
from __future__ import annotations

import json
from pathlib import Path

WIDE, HIGH, SKY = 1024, 448, 128  # of a look, and the rows of the sky that are not kept
FLAT = 2.0  # steps of 255: the spread of light about a place where there is nothing to be seen
MOST = 0.05  # of the people a lesson names
ASKED = 400  # people of a file are enough


def spread(picture: bytes, x: float, y: float, metres: float) -> float:
    """How much the light differs about a place, as large as somebody so far off."""
    half = (max(4, min(40, round(120 / max(metres, 1)))), max(6, min(60, round(200 / max(metres, 1)))))
    across = range(max(0, int(x) - half[0]), min(WIDE, int(x) + half[0]), max(1, half[0] // 6))
    down = range(max(0, int(y) - SKY - half[1]), min(HIGH, int(y) - SKY + half[1]), max(1, half[1] // 6))
    light = [sum(picture[(r * WIDE + c) * 3:(r * WIDE + c) * 3 + 3]) / 3 for r in down for c in across]
    if not light:
        return 0.0
    mean = sum(light) / len(light)
    return (sum((v - mean) ** 2 for v in light) / len(light)) ** 0.5


def nobody_there(name: Path) -> tuple[int, int]:
    """Of the people a lesson names, how many stand where the picture is flat, and how many were asked."""
    flat = asked = 0
    size = WIDE * HIGH * 3
    with name.with_suffix(".jsonl").open(encoding="utf-8") as told, name.with_suffix(".rgb").open("rb") as pictures:
        for k, line in enumerate(told):
            people = json.loads(line)["people"]
            if not people:
                continue
            pictures.seek(k * size)
            picture = pictures.read(size)
            if len(picture) < size:
                break
            for x, y, metres in people:
                # Above the rows that are kept there is no picture to learn from: who teaches skips him too.
                if y < SKY:
                    continue
                asked += 1
                flat += spread(picture, x, y, metres) < FLAT
            if asked >= ASKED:
                break
    return flat, asked


def unfit(names: list[Path]) -> list[str]:
    """Lessons that name too many people where there is nothing to be seen."""
    found = []
    for name in names:
        flat, asked = nobody_there(name)
        if flat > max(1, MOST * asked):
            found.append(f"{name.name}: {flat} of {asked} people stand where the picture shows nothing")
    return found


def sets_aside(name: Path) -> int:
    """Takes the people whom nobody can see out of a lesson and keeps them as ``faint``: the eye is told neither that somebody is there nor that nobody is.
    Returns how many. The file is replaced only when all of it has been written."""
    size, taken = WIDE * HIGH * 3, 0
    told = name.with_suffix(".jsonl")
    beside = told.with_suffix(".part")
    with told.open(encoding="utf-8") as old, name.with_suffix(".rgb").open("rb") as pictures, beside.open("w", encoding="utf-8", newline="\n") as new:
        for k, line in enumerate(old):
            look = json.loads(line)
            if look["people"]:
                pictures.seek(k * size)
                picture = pictures.read(size)
                faint = [p for p in look["people"] if p[1] < SKY or len(picture) == size and spread(picture, *p) < FLAT]
                if faint:
                    look["people"] = [p for p in look["people"] if p not in faint]
                    look["faint"] = look.get("faint", []) + faint
                    taken += len(faint)
            new.write(json.dumps(look) + "\n")
    beside.replace(told)
    return taken
