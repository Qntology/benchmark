"""The world of vectors: one text has one place, whichever app of the three projects asks, at whatever precision, alone or in a batch.

No threshold is chosen by hand. A text may move, but by less than a share of the way to the nearest text that says something else: then no order between
texts that differ clearly can turn. The vectors of the published weights, one text at a time, are the truth."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

WIDTH = 768
SHARE = {"batch": 0.1, "precision": 0.5}  # of the distance to the nearest other text. A batch is the same computation; a smaller precision is not
TRUTH = "whole"


def texts(drafts: Path) -> list[tuple[str, str]]:
    """Our own sentences: a name and the text. Two claims about one subject, said again and asked for, in twelve languages; some are joined into long ones."""
    out = []
    for file in sorted(drafts.glob("*.json")):
        said = json.loads(file.read_text(encoding="utf-8"))
        for subject, claims in said.items():
            for side, ways in claims.items():
                if ways is None:  # a remark of whoever wrote the draft
                    continue
                out += [(f"{file.stem} {subject} {side} {way}", text) for way, text in ways.items()]
        whole = [ways["text"] for claims in said.values() for ways in claims.values() if ways]
        out += [(f"{file.stem} long {at}", " ".join(whole[at:at + 8])) for at in range(0, len(whole) - 7, 8)]
    # what comes to an app is no sorted list: short beside long, language beside language
    return sorted(out, key=lambda one: (sum(map(ord, one[0])) * 7919 % 10007, one[0]))


def read(file: Path, rows: int) -> np.ndarray:
    flat = np.fromfile(file, dtype="<f4")
    if flat.size != rows * WIDTH:
        raise ValueError(f"{file.name} holds {flat.size / WIDTH:g} vectors, {rows} texts were asked")
    return flat.reshape(rows, WIDTH).astype(np.float64)


def moved(truth: np.ndarray, other: np.ndarray, names: list[str], share: float) -> dict[str, bool]:
    """Of every text whether it stays near its own place."""
    if not np.isfinite(other).all():
        return {name: bool(np.isfinite(row).all()) and False for name, row in zip(names, other)}
    near = np.clip(truth @ truth.T, -1, 1)
    np.fill_diagonal(near, -1)
    room = np.sqrt(np.maximum(2 - 2 * near.max(axis=1), 0))  # the distance to the nearest other text
    way = np.linalg.norm(truth - other, axis=1)
    return {name: bool(step <= share * free) for name, step, free in zip(names, way, room)}


def unit(rows: np.ndarray, names: list[str]) -> dict[str, bool]:
    return {name: bool(abs(length - 1) < 1e-3) for name, length in zip(names, np.linalg.norm(rows, axis=1))}


def count(folder: Path, names: list[str], settings: list[str]) -> dict[str, dict[str, bool]]:
    """Stage -> what was asked -> whether it held."""
    if len(set(names)) != len(names):
        raise ValueError("two texts have one name")
    rows = {(setting, how): read(folder / f"{setting}.{how}.f32", len(names)) for setting in settings for how in ("one", "many")}
    truth = rows[TRUTH, "one"]
    out: dict[str, dict[str, bool]] = {"모델 열기": {}, "정밀도 바꾸기": {}, "글을 벡터로": {}}
    for setting in settings:
        out["모델 열기"].update({f"{setting} {name}": ok for name, ok in unit(rows[setting, "one"], names).items()})
        out["글을 벡터로"].update({f"{setting} in a batch {name}": ok for name, ok in moved(rows[setting, "one"], rows[setting, "many"], names, SHARE["batch"]).items()})
        if setting != TRUTH:
            out["정밀도 바꾸기"].update({f"{setting} {name}": ok for name, ok in moved(truth, rows[setting, "one"], names, SHARE["precision"]).items()})
    return out
