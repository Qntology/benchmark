"""The world of pictures: one picture has one place, whichever app of the three projects asks, at whatever precision, alone or beside others.

Drawn here, so nothing is taken from a data set. The pictures are of the kinds that the apps meet: paper with lines of text, a screen with buttons, a table,
plain shapes, small marks; wide, tall, tiny and large. As in the world of vectors, a picture may move by less than a share of the way to the nearest other one."""
from __future__ import annotations

import random
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .vector_world import SHARE, TRUTH, moved, read, unit

SIZES = {"square": (448, 448), "wide": (960, 300), "tall": (300, 960), "tiny": (40, 40), "large": (1600, 1200)}
INKS = {"red": (200, 40, 40), "green": (30, 140, 60), "blue": (40, 70, 200), "orange": (230, 140, 20), "violet": (130, 50, 160), "grey": (90, 90, 90)}
WORDS = "invoice parcel receipt coupon total price stock order refund Lieferung facture envio consegna levering objednavka encomenda".split()
WAYS = ("one", "pieces", "dense")  # the vector of the picture, the mean of its pieces, the mean of the pieces of the dense head


def _words(rng: random.Random, count: int) -> str:
    return " ".join(rng.choice(WORDS) if rng.random() < 0.7 else str(rng.randrange(10, 99999)) for _ in range(count))


def _paper(draw: ImageDraw.ImageDraw, size: tuple[int, int], rng: random.Random) -> None:
    height = max(9, size[1] // 22)
    for y in range(height, size[1] - height, height * 2):
        draw.text((size[0] // 20, y), _words(rng, 2 + size[0] // 160), fill=(20, 20, 20), font=ImageFont.load_default(height))


def _screen(draw: ImageDraw.ImageDraw, size: tuple[int, int], rng: random.Random) -> None:
    draw.rectangle((0, 0, size[0], size[1] // 8), fill=rng.choice(list(INKS.values())))
    for _ in range(5):
        x, y = rng.randrange(size[0] * 3 // 4), rng.randrange(size[1] // 6, size[1] * 5 // 6)
        draw.rounded_rectangle((x, y, x + size[0] // 4, y + max(8, size[1] // 10)), radius=4, fill=rng.choice(list(INKS.values())))
        draw.text((x + 4, y + 2), rng.choice(WORDS), fill="white", font=ImageFont.load_default(max(8, size[1] // 16)))


def _table(draw: ImageDraw.ImageDraw, size: tuple[int, int], rng: random.Random) -> None:
    rows, columns = rng.randrange(4, 9), rng.randrange(2, 5)
    for row in range(rows):
        for column in range(columns):
            box = (column * size[0] // columns, row * size[1] // rows, (column + 1) * size[0] // columns, (row + 1) * size[1] // rows)
            draw.rectangle(box, outline=(60, 60, 60), fill=(225, 230, 240) if row == 0 else None)
            draw.text((box[0] + 3, box[1] + 3), _words(rng, 1), fill=(20, 20, 20), font=ImageFont.load_default(max(8, size[1] // rows // 3)))


def _shapes(draw: ImageDraw.ImageDraw, size: tuple[int, int], rng: random.Random) -> None:
    for _ in range(rng.randrange(1, 4)):
        side = min(size) // rng.randrange(2, 5)
        x, y = rng.randrange(size[0] - side), rng.randrange(size[1] - side)
        rng.choice([draw.ellipse, draw.rectangle])((x, y, x + side, y + side), fill=rng.choice(list(INKS.values())))


def _mark(draw: ImageDraw.ImageDraw, size: tuple[int, int], rng: random.Random) -> None:
    ink, (w, h) = rng.choice(list(INKS.values())), size
    around = [(w * (0.2 + 0.6 * rng.random()), h * (0.2 + 0.6 * rng.random())) for _ in range(rng.randrange(3, 7))]
    draw.line([*around, around[0]], fill=ink, width=max(2, min(size) // 14))


KINDS: dict[str, Callable[[ImageDraw.ImageDraw, tuple[int, int], random.Random], None]] = {"paper": _paper, "screen": _screen, "table": _table, "shapes": _shapes, "mark": _mark}


def draw(folder: Path, each: int = 3, seed: int = 20260501) -> list[str]:
    """Every kind in every size, ``each`` times. The number before the name mixes sizes and kinds, so that unlike pictures stand in one batch."""
    names = [f"{kind} {shape} {number}" for kind in KINDS for shape in SIZES for number in range(each)]
    random.Random(seed).shuffle(names)
    folder.mkdir(parents=True, exist_ok=True)
    for place, name in enumerate(names):
        kind, shape, _ = name.split(" ")
        rng = random.Random(f"{seed} {name}")
        picture = Image.new("RGB", SIZES[shape], rng.choice([(255, 255, 255), (245, 243, 235), (30, 32, 40)]) if kind in ("shapes", "mark") else (255, 255, 255))
        KINDS[kind](ImageDraw.Draw(picture), SIZES[shape], rng)
        picture.save(folder / f"{place:03d} {name}.png")
    return names


def names_in(folder: Path) -> list[str]:
    return [file.stem.partition(" ")[2] for file in sorted(folder.glob("*.png"))]


def count(folder: Path, names: list[str], settings: list[str]) -> dict[str, bool]:
    """What was asked -> whether it held, for the stage that makes a vector of a picture."""
    if len(set(names)) != len(names):
        raise ValueError("two pictures have one name")
    out: dict[str, bool] = {}
    truth = {way: read(folder / f"{TRUTH}.{way}.f32", len(names)) for way in WAYS}
    for setting in settings:
        for way, right in truth.items():
            rows = read(folder / f"{setting}.{way}.f32", len(names))
            out.update({f"{setting} {way} length {name}": ok for name, ok in unit(rows, names).items()})
            if setting != TRUTH:
                out.update({f"{setting} {way} {name}": ok for name, ok in moved(right, rows, names, SHARE["precision"]).items()})
        alone, beside = (read(folder / f"{setting}.{how}.f32", len(names)) for how in ("one", "many"))
        out.update({f"{setting} in a batch {name}": ok for name, ok in moved(alone, beside, names, SHARE["batch"]).items()})
    return out
