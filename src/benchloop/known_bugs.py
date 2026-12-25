"""What a project has written down as broken itself: tests that say what is meant, put to sleep until somebody repairs it.

Nobody reads a test that sleeps. One of them said that a stock can never become 0, and it took a relay over 22 screens to
see that this really loses the products that are sold out. So the harness reads them, with the axis their code belongs to:
whoever plans a repair sees what is known about these files, and whoever builds a world knows what it should bring out.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import ring

if TYPE_CHECKING:
    from .loop_state import World

ASLEEP = re.compile(r'^(?P<file>[^:]+):(?P<line>\d+):\s*#\[ignore = "BUG\((?P<id>[^)]*)\): (?P<what>.*)"\]\s*$', re.MULTILINE)
NAMES = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|\b[a-z]\w*(?=\()")


def of_project(repo: Path, axes: Mapping[str, Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The bugs of one project: number, what is wrong, the test that waits, and the axes that may change the code it names."""
    found = [match.groupdict() for match in ASLEEP.finditer(ring._git(repo, "grep", "-nE", r'^\s*#\[ignore = "BUG\(', "--", "*.rs") or "")]
    named = {bug["what"]: {*NAMES.findall(bug["what"]), re.split(r"\W", bug["what"], maxsplit=1)[0]} - {""} for bug in found}
    every = sorted({name for names in named.values() for name in names if name.isidentifier() and name.isascii()})
    places: dict[str, set[str]] = {}
    for line in (ring._git(repo, "grep", "-nE", rf"fn ({'|'.join(every)})\b", "--", "*.rs") or "").splitlines() if every else []:
        file, _, code = line.split(":", 2)
        if not any(part in ring.NO_CODE for part in file.split("/")):
            places.setdefault(re.search(r"fn (\w+)", code).group(1), set()).add(file)
    for bug in found:
        files = sorted({file for name in named[bug["what"]] for file in places.get(name, ())})
        bug.update(files=files, axes=[key for key, axis in axes.items() if any(file.startswith(tuple(axis.get("paths") or ["?"])) for file in files)])
    return found


def known(world: World) -> dict[str, list[dict[str, Any]]]:
    return {project: of_project(Path(profile["repo"]), {key: axis for key, axis in world.children.items() if key.startswith(project + ".")}) for project, profile in world.profiles.items()}


def lines(world: World, key: str) -> list[str]:
    """For the one who works on an axis."""
    return [f"  written down as broken: {bug['id']} {bug['what']} ({bug['file']}:{bug['line']})" for bug in known(world).get(key.partition(".")[0], []) if key in bug["axes"]]


def blind_spots(found: Mapping[str, list[dict[str, Any]]]) -> list[str]:
    out = []
    for project, bugs in found.items():
        if bugs:
            whose = Counter(axis.partition(".")[2] for bug in bugs for axis in bug["axes"])
            nobody = sum(not bug["axes"] for bug in bugs)
            out.append(f"{project}: {len(bugs)} bugs are written down in tests that sleep, and no scenario shows them: "
                       + ", ".join([f"{axis} {count}" for axis, count in whose.most_common()] + ([f"no axis {nobody}"] if nobody else [])))
    return out
