"""What was learned and now decides something in an app.

A learned part is code that nobody can read. ``harness/parts.json`` therefore says what has to be known about it: what taught it and whether that may be given away,
who reads it, whether it chooses itself or only helps the rule, what the app does without it, and how a user gets it. Two times a benchmark rose and no app that
people install did: a head was adopted that may not be given away (IL-028), and the player of louis-vision was measured for days with eyes that lie on one machine
only (IL-026, IL-029), while the app of everybody else plays by colours.

What the register does not say, or says and is not so, is a debt of the harness (``problems``). What it says and what still keeps a part from a user is a loose end
(``only_here``) that ``journey`` lists beside the others.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import ring
from .project_profile import place

if TYPE_CHECKING:
    from .loop_state import World

FILE = "harness/parts.json"
MAIN, HELPER = "main", "helper"  # it chooses and the rule steps in where it cannot; or the rule chooses and it is asked where the rule is unsure
REACHES = ("program", "download", "only here")
CANDIDATE = "후보"  # not decided yet: only what taught it has to be known, before the time for teaching is spent
SAID = ("axis", "stage", "taught_by", "licence", "apart")
DECIDED = (*SAID, "read_by", "role", "without", "made_by", "tests")
# Whoever uses these parts chooses by himself where he looks. In the looks they were taught with somebody who knew the answers chose, and an eye that seemed good
# there called 91 of 100 things a person that were none in the matches it played itself (2026-12-30).
CHOOSES_ITS_LOOKS = ("louis-vision.battle",)
SENSES = re.compile("보기|듣기")
INSIDE = re.compile(r'include_bytes!\(\s*"([^"]+\.(?:f32|safetensors|npz|kpm2|onnx))"')
NAMED = re.compile(r'"([\w-]*(?:head|reader)[\w-]*\.(?:f32|safetensors|npz|kpm2))"')


def load(base: Path) -> list[dict[str, Any]]:
    file = base / FILE
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []


def of(base: Path, file: Any) -> dict[str, Any] | None:
    """What the register says about a part."""
    return next((part for part in load(base) if file and part.get("file") == file), None)


def problems(world: World) -> list[str]:
    """Weights in a program that nobody has described, and descriptions that are not so."""
    from .improvement_loop import read_loops
    parts, out = load(world.base), []
    taken = {row["loop_id"] for row in read_loops(world.ledger) if row.get("decision") in ("adopt", "fix")} if parts else set()
    for part in parts:
        out += [f"{FILE}: {part.get('file') or '?'}: {fault}" for fault in _faults(world, part, taken)]
    known = {(str(part.get("axis")).partition(".")[0], Path(str(part.get("file"))).name) for part in parts}
    out += [f"{project}: {path} carries {Path(file).name} inside the program, and {FILE} does not say what taught it, what it decides and what the app does without it"
            for (project, path), text in world.products.text.items() for file in dict.fromkeys(INSIDE.findall(text)) if (project, Path(file).name) not in known]
    return out + _left_out(world)


def _left_out(world: World) -> list[str]:
    """Weights that a program carries and git does not: it is built on this machine, and nowhere else. The ignore list of a project may name them by their ending."""
    out = []
    for (project, path), text in world.products.text.items():
        for file in dict.fromkeys(INSIDE.findall(text)):
            repo = Path(world.profiles[project]["repo"])
            inside = os.path.normpath(Path(path).parent / file).replace("\\", "/")
            if not (ring._git(repo, "ls-files", "--", inside) or "").strip():
                out.append(f"{project}: {path} carries {inside} inside the program, and it is in no commit: whoever takes the project cannot build it (git add -f)")
    return out


def _faults(world: World, part: Mapping[str, Any], taken: set[str]) -> list[str]:
    axis, reaches, candidate = world.children.get(str(part.get("axis"))), part.get("reaches"), part.get("decided") == CANDIDATE
    out = [f"say {key}" for key in (SAID if candidate else DECIDED) if not part.get(key)]
    out += [f"reaches is one of {', '.join(REACHES)}"] if reaches not in REACHES else []
    if axis is None or part.get("stage") not in [stage["stage"] for stage in axis["flow"]]:
        return [*out, f"{part.get('axis')} · {part.get('stage')} is not a stage of a profile"]
    if reaches != "only here" and not part.get("may_ship"):
        out.append(f"{part.get('licence')} does not allow to give away what was learned from it, so it cannot reach a user as {reaches}")
    project = part["axis"].partition(".")[0]
    repo = Path(world.profiles[project]["repo"])
    # The eye that was shipped stood here with the numbers of the eye before it (2026-12-28), and as they were a text, deciding the part would have stopped the harness.
    if not isinstance(part.get("measured") or {}, Mapping):
        out.append("measured is a table of rule, main and helper on the same cases; what else was seen belongs into seen_on")
    if part["axis"] in CHOOSES_ITS_LOOKS and SENSES.search(part["stage"]) and part.get("role") == MAIN and part.get("scored_with") and not part.get("own_play"):
        out.append("say own_play: how much of what it named was there, and how much of what was there it named, in matches that the player played with it")
    inside = repo / str(part.get("file") or "?")
    if part.get("sha256") and inside.is_file() and not hashlib.sha256(inside.read_bytes()).hexdigest().startswith(str(part["sha256"])):
        out.append(f"the file in the project is another one than {part['sha256']}: say anew what taught it and what was measured with it")
    if candidate:
        return out + (["it is not decided yet, so no user has it: reaches is 'only here'"] if reaches != "only here" else [])
    out += place(repo, part.get("read_by"), "read_by")
    out += [f"role is {MAIN} or {HELPER}"] if part.get("role") not in (MAIN, HELPER) else []
    if reaches == "program" and not (repo / part["file"]).is_file():
        out.append("it is said to be part of the program, and the file is not in the project")
    if reaches == "download":
        source, name = str(part.get("from") or "?").partition("@")[0], Path(part["file"]).name
        if not any(owner == project and source in text and name in text for (owner, _), text in world.products.text.items()):
            out.append(f"no code of {project} names {name} together with {source}, so nobody downloads it")
    if tests := [str(name) for name in part.get("tests") or []]:
        found = set(re.findall(r"fn (\w+)", ring._git(repo, "grep", "-hoE", rf"fn ({'|'.join(map(re.escape, tests))})\b", "--", "*.rs") or ""))
        out += [f"the project has no test {name}" for name in tests if name not in found]
    decided = str(part.get("decided") or "")
    out += [f"decided: {decided} was not adopted in the ledger"] if re.fullmatch(r"IL-\d+", decided) and decided not in taken else ["say decided"] if not decided else []
    measured = part.get("measured") if isinstance(part.get("measured"), Mapping) else {}
    if measured and part.get("role") in (MAIN, HELPER) and measured.get(part["role"], -1) < max(measured.values()):
        out.append(f"{max(measured, key=measured.get)} measured better than {part['role']}: let the better one decide")
    return out


def only_here(world: World) -> list[dict[str, Any]]:
    """Parts that an app reads, that scores were made with, and that no user has."""
    return [part for part in load(world.base) if part.get("reaches") == "only here" and part.get("scored_with") and part.get("decided") != CANDIDATE
            and part.get("axis") in world.children and world.ways(part["axis"]).get(part.get("stage"))]


def blind_spots(world: World) -> list[str]:
    """What is not known about parts that decide something, and weights of our own that an app looks for and the register does not have."""
    parts, out = load(world.base), []
    for part in parts:
        if part.get("decided") != CANDIDATE and not {"rule", part.get("role")} <= set(part.get("measured") or {}):
            out.append(f"{part.get('axis')}: nobody has measured {Path(str(part.get('file'))).name} against the rule alone, so nobody knows what it is worth")
    known = {(str(part.get("axis")).partition(".")[0], Path(str(part.get("file"))).name) for part in parts}
    for (project, path), text in world.products.text.items():
        for found in NAMED.finditer(text):
            if (project, found.group(1)) in known:
                continue
            line = text[text.rfind("\n", 0, found.start()) + 1:found.start()]
            const = re.search(r"\b(?:const|static) (\w+)", line)
            reader = f"const {const.group(1)}" if const else f"fn {world.products.around((project, path), found.start())}"
            if reader != "fn " and world.products.way_in(project, f"{path}::{reader}"):
                out.append(f"{project}: an app looks for {found.group(1)} ({path}), and {FILE} does not say where a user gets it and what happens without it")
    return list(dict.fromkeys(out))


def check(change: Mapping[str, Any], base: Path, log: str | None = None) -> list[str]:
    """What the card of a round has to show when something learned is to decide: that the register knows it before it is built in, and with the ``log`` of the run after
    the change that Rust says the same as the place where it was taught, and that a user gets it."""
    if str(change.get("no_part") or "").strip():
        return []
    part = of(base, change.get("part"))
    if part is None:
        return [f"change.part: name the learned part as {FILE} has it (what taught it, who reads it, whether it chooses or helps, what the app does without it), "
                "or say in change.no_part why nothing was learned"]
    if log is None:
        return []
    out = [f"change.part: the log of nn_after does not show {test} ... ok, so nobody knows whether the program answers as the place where it was taught"
           for test in part.get("tests") or [] if not re.search(rf"^test (?:\S*::)?{re.escape(str(test))} \.\.\. ok", log, re.MULTILINE)]
    if part.get("reaches") == "only here" and not str(change.get("only_here") or "").strip():
        out.append("change.part: it lies on this machine only, so no user gets what was measured. Put it into the program or among the downloads of the app, or say in "
                   "change.only_here why it is taken over all the same")
    return out


def names(parts: Iterable[Mapping[str, Any]]) -> str:
    return ", ".join(Path(str(part.get("file"))).name for part in parts)


def numbers(world: World) -> dict[str, int]:
    decided = [part for part in load(world.base) if part.get("decided") != CANDIDATE]
    return {"parts": len(decided), "parts_with_users": sum(part.get("reaches") in ("program", "download") for part in decided)}
