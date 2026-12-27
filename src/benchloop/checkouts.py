"""The other checkouts of this harness on this machine.

Two sessions may drive the loops side by side, each in a worktree of its own. Neither sees what the other has done since they parted: both get the same first
line, one of them works at a round that is closed elsewhere, and both would give the same number to their next decision (2026-12-27).
"""
from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def _git(folder: Path, *command: str) -> str:
    run = subprocess.run(["git", "-C", str(folder), *command], capture_output=True, encoding="utf-8", errors="replace", check=False)
    return run.stdout if run.returncode == 0 else ""


def elsewhere(file: Path) -> dict[str, Path]:
    """Branch -> the same file or folder in every other checkout of the repository it lies in. Empty outside of a repository."""
    file = file.resolve()
    folder = next(place for place in (file, *file.parents) if place.is_dir())
    top = _git(folder, "rev-parse", "--show-toplevel").strip()
    if not top or Path(top).resolve() not in (file, *file.parents):
        return {}
    here, out = Path(top).resolve(), {}
    for block in _git(folder, "worktree", "list", "--porcelain").split("\n\n"):
        said = dict(line.partition(" ")[::2] for line in block.splitlines() if line)
        place = Path(said.get("worktree") or top).resolve()
        if place != here and (place / file.relative_to(here)).exists():
            out[said.get("branch", "").removeprefix("refs/heads/") or place.name] = place / file.relative_to(here)
    return out


def next_number(file: Path, mark: str, had: int) -> int:
    """The next number of a kind (``IL``, ``M``) in a file that every checkout has: one that no other checkout has given away."""
    texts = [place.read_text(encoding="utf-8", errors="replace") for place in (file, *elsewhere(file).values()) if place.is_file()]
    return max([had, *(int(number) for text in texts for number in re.findall(rf'"{mark}-(\d+)"', text))]) + 1


def further(loops: Path, tracks: Mapping[str, Mapping[str, Any]], steps: Sequence[str]) -> dict[str, str]:
    """Axis -> the checkout that is further with its loop, and where it stands there."""
    def at(track: Mapping[str, Any]) -> tuple[int, int, int]:
        return len(track.get("history") or []), int(track["round"]["id"][1:]), steps.index(track["step"])

    out = {}
    for branch, folder in elsewhere(loops).items():
        for key, track in tracks.items():
            file = folder / f"{key}.json"
            theirs = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else track
            if at(theirs) > at(track):
                out[key] = f"{branch} is further with it ({theirs['round']['id']} {theirs['step']})"
    return out
