"""What makes each project itself.

One file per project in ``projects/``. A loop never improves "a project" but one *axis* of it: an ability
that belongs to this project and to no other. The axis names the stages an input goes through, the code
that may be changed for it, its N:N scenarios, what every layer can do for it and the lower axes it stands on.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .product_code import ORDER as PROJECTS
from .product_code import is_side_code

LAYERS = ("rule", "sds", "distill", "local-model")


def load(folder: Path) -> dict[str, dict[str, Any]]:
    found = {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in sorted(folder.glob("*.json"))}
    return {project: found[project] for project in PROJECTS if project in found}


def axes(profiles: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """All axes as ``project.axis``, lower projects first. ``answered_by``: what the app writes when one of its models answers.
    ``tested_also``: where else the tests of the project have to pass, and what the evidence says when they do.
    ``precision``: what the app writes when a model answers with each of its precisions."""
    words = {project: {model["name"]: model["seen"] for model in profile.get("models") or [] if model.get("seen")} for project, profile in profiles.items()}
    return {f"{project}.{name}": {**axis, "answered_by": words[project], "tested_also": profile.get("tested_also") or {}, "precision": profile.get("precision") or {}} for project, profile in profiles.items() for name, axis in (profile.get("axes") or {}).items()}


def layers(axis: Mapping[str, Any]) -> list[str]:
    """The layers that can do something here; the others are null in ``levers``."""
    return [layer for layer in LAYERS if (axis.get("levers") or {}).get(layer)]


def place(repo: Path, where: Any, name: str) -> list[str]:
    """``where`` is ``"path::symbol"``; both must be there."""
    path, _, symbol = str(where or "").partition("::")
    if not path or not symbol:
        return [f"{name}: write it as 'path::symbol'"]
    file = (repo / path).resolve()
    if repo.resolve() not in file.parents or not file.is_file():
        return [f"{name}: {path} is not a file of the project"]
    if symbol not in file.read_text(encoding="utf-8", errors="replace"):
        return [f"{name}: {symbol} does not occur in {path}"]
    return []


RECORDED = "저장소 기록"  # a level taken from the notes of a project, not measured by this harness
DAY = re.compile(r"\b20\d\d-\d\d-\d\d\b")


def older_than_its_model(profile: Mapping[str, Any], axis: Mapping[str, Any], measured: str) -> list[str]:
    """Levels that were measured before the project changed to the model it uses now. They say nothing about today."""
    came = [(str(model["since"]), model["name"]) for model in profile.get("models") or [] if model.get("since")]
    since, name = max(came, default=("", ""))
    if measured >= since and measured:
        return []
    days = [day for line in axis.get("learned") or [] if line.startswith(RECORDED) for day in DAY.findall(line)]
    return [f"its level is from {day}, {name} came on {since}: measure it again" for day in sorted({*days, *([measured] if measured else [])}) if day < since]


def problems(profiles: Mapping[str, Any], benchmarks: Mapping[str, Any]) -> list[str]:
    """What in the profiles is missing or no longer true."""
    out = [f"projects/{project}.json is missing" for project in PROJECTS if project not in profiles]
    known = axes(profiles)
    for project, profile in profiles.items():
        out += [f"{project}.{key} is missing" for key in ("is", "never", "repo", "axes") if not profile.get(key)]
        for model in profile.get("models") or []:
            if not model.get("original") or re.search("gguf", model["original"], re.IGNORECASE):
                out.append(f"{project}: {model.get('name')}: name the original weights; the projects convert them on this machine")
        repo = Path(profile.get("repo") or "?")
        if not repo.is_dir():
            out.append(f"{project}: there is no checkout at {repo}")
            continue
        for name, axis in (profile.get("axes") or {}).items():
            key = f"{project}.{name}"
            out += [f"{key}.{part} is missing" for part in ("name", "ability", "only_here", "flow", "paths", "levers", "scenario") if not axis.get(part)]
            flow = axis.get("flow") or []
            stages = [stage.get("stage") for stage in flow]
            if len(stages) < 2 or len(set(stages)) != len(stages) or not all(stages):
                out.append(f"{key}.flow: follow an input through at least two stages, each with its own name")
            for stage in flow:
                out += place(repo, stage.get("code"), f"{key} {stage.get('stage')}")
                if is_side_code(str(stage.get("code") or "x").partition("::")[0]):
                    out.append(f"{key} {stage.get('stage')}: this is test or benchmark code, not a stage of the product")
                if str(stage.get("code") or "").startswith(tuple(profile.get("side_code") or ("\0",))) and not axis.get("program"):
                    out.append(f"{key} {stage.get('stage')}: its code is said to be no part of the product (side_code), so no change of it could ever be taken over. "
                               "Name in `program` the program that this axis is, or take the code out of side_code")
                if "no_app" in stage and not str(stage["no_app"] or "").strip():
                    out.append(f"{key} {stage.get('stage')}: say in no_app where you looked and what calls it instead")
                out += place(repo, stage["wire_at"], f"{key} {stage.get('stage')}: wire_at") if stage.get("wire_at") else []
                if not stage.get("does"):
                    out.append(f"{key} {stage.get('stage')}: say what it does")
                out += [f"{key} {stage.get('stage')}: the old code {old} is not there any more; take it out of old_code, or say where it went"
                        for old in stage.get("old_code") or [] if place(repo, old, "")]
            out += [f"{key}.paths: {path} does not exist" for path in axis.get("paths") or [] if not (repo / path).exists()]
            out += [f"{key}.learned: say on which day this was measured: {line[:60]}" for line in axis.get("learned") or [] if line.startswith(RECORDED) and not DAY.search(line)]
            if set(axis.get("levers") or {}) != set(LAYERS) or not layers(axis):
                out.append(f"{key}.levers: say for each of {', '.join(LAYERS)} what it can do here, null when nothing")
            told = axis.get("told")
            if told is not None and (not told.get("senses") or told.get("earns") not in stages):
                out.append(f"{key}.told: name the senses a run can exchange for the truth (senses) and the stage that shows what the player earns (earns)")
            out += [f"{key}.scenario.{part} is missing" for part in ("family", "command", "harder") if not (axis.get("scenario") or {}).get(part)]
            out += [f"{key}: there is no benchmarks/{b}.json" for b in axis.get("benchmarks") or [] if b not in benchmarks]
            # The projects use each other in a circle; the axes must not, and ring.problems looks at that with the crates at hand.
            out += [f"{key}.relies_on: {lower} is not an axis" for lower in axis.get("relies_on") or [] if lower not in known or lower == key]
    return out
