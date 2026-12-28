"""The log a card points to: what the app wrote while it ran, and what the counters made of it.

A run of an app writes megabytes. The card needs the lines that prove who answered (the header of the run, the models,
the app's own words at every stage) and the counts. Both are taken here, by one program, from the runs themselves, so
nothing is copied by hand.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .scenario_run import HEADER, LEFT

MODELS = ("Loading google/embeddinggemma", "Model loaded successfully", "loaded on", "embedder=", "[NN-EXTRACT]", '"ready": true', "[PLAY EYES]")
VERSION = re.compile(r"^VERSION [\w-]+ [0-9a-f]{40}")  # the version that answered, from scripts/run_offline.py --repo
REFUSED = "unknown command "  # an app that has no such ability says so; that line is evidence too
LONGEST = 300
LISTED = 100  # a card holds the names of so many failed checks; a longer list stays in the log and is compared there
STAGE = re.compile(r"^STAGE (.+?): (\d+) of (\d+)\b.*$", re.MULTILINE)
EACH = re.compile(r"\nEACH .+?: ((?:\d+/\d+ ?)+)$", re.MULTILINE)  # right behind its stage: what every world gave
FAILS = re.compile(r"\nFAILS .+?: (.*)$", re.MULTILINE)  # and which checks failed, by name
PRECISION = re.compile(r"^PRECISION (.+?): (.+)$", re.MULTILINE)
TEST = re.compile(r"^(test \S+ \.\.\. |test result: |running \d+ tests?|TESTED )")


def fails(stage: str, names: Iterable[str]) -> str:
    """The line for the counters to print behind a stage: every check that failed, by its name. A sum can rise while checks that
    were right are lost; names cannot hide that."""
    return f"FAILS {stage}: " + (" | ".join(" ".join(name.replace("|", "/").split()) for name in names) or "none")


def named_behind(text: str, end: int) -> list[str] | None:
    """The names of the failed checks that stand right behind a stage. None when the counter names none."""
    found = FAILS.match(text, end)
    return None if not found else [] if found.group(1) == "none" else found.group(1).split(" | ")


def failed_checks(result: Mapping[str, Any], log: str) -> list[str] | None:
    """What failed in a stage of a card, by name: from the card, or from its log when the list is long."""
    if "fails" in result or not result.get("fails_in_log"):
        return result.get("fails")
    quote = str(result.get("quote") or "")
    for found in re.finditer(re.escape(quote), log) if quote else ():
        each = EACH.match(log, found.end())
        names = named_behind(log, (each or found).end())
        if names is not None and len(names) == result["fails_in_log"]:
            return names
    raise ValueError("the log does not name the checks that failed")


def traces(flow: Iterable[Mapping[str, Any]]) -> list[str]:
    """What the app itself writes when it decides a stage, from the profile."""
    return [trace for stage in flow for trace in stage.get("trace") or []]


def substitutes(flow: Iterable[Mapping[str, Any]]) -> list[str]:
    """What the app writes when a simpler way takes the place of the one a stage is about, from the profile."""
    return [word for stage in flow for word in stage.get("substitute") or []]


def proof(run: Path, wanted: Sequence[str], instead: Sequence[str] = ()) -> list[str]:
    """The header of a run and the first line with every trace, in the order they were written. ``instead``: also when something took its place."""
    out, left = [], [*MODELS, REFUSED, *wanted, *instead]
    with run.open(encoding="utf-8", errors="replace") as lines:
        for number, line in enumerate(lines):
            line = line.rstrip()
            if number == 0:
                out.append(line[:LONGEST] if line.startswith(HEADER) else f"{run.name} was not started with scripts/run_offline.py")
            if (VERSION.match(line) or LEFT.match(line)) and line not in out:
                out.append(line)
            if found := [trace for trace in left if trace in line]:
                left = [trace for trace in left if trace not in found]
                out.append(line[:LONGEST])
    return out + [f"no line in {run.name}: {trace}" for trace in left if trace in wanted]


def precisions(run: Path, words: Mapping[str, Mapping[str, str]]) -> list[str]:
    """How precisely every model answered in this run: how often the app wrote the words of each precision. It may choose the precision by
    the memory that is free at the moment, and says so nowhere else."""
    text = run.read_text(encoding="utf-8", errors="replace")
    counted = {model: {name: len(re.findall(word, text)) for name, word in ways.items()} for model, ways in words.items()}
    return [f"PRECISION {model}: " + ", ".join(f"{name} {times}" for name, times in ways.items()) for model, ways in counted.items() if any(ways.values())]


def fired(run: Path, words: Iterable[str]) -> list[str]:
    """How often the app wrote what only the changed code writes, and in how many of its tasks. A run that got better without that got better by itself."""
    tasks = re.split(r"(?m)^@@EVAL BEGIN ", run.read_text(encoding="utf-8", errors="replace"))
    return [f"FIRED {word}: {sum(task.count(word) for task in tasks)} times in {sum(word in task for task in tasks)} of {max(1, len(tasks) - 1)} tasks" for word in words]


def precise(log: str) -> list[tuple[str, dict[str, dict[str, int]]]]:
    """For every run of this evidence its name and how often each precision of a model answered in it. Summed over all runs, a world that
    was answered with smaller weights is averaged away by the others."""
    out = []
    for part in re.split(r"(?m)^## ", log)[1:]:
        said = {model: {name: int(times) for name, times in re.findall(r"([^ ,]+) (\d+)", ways)} for model, ways in PRECISION.findall(part)}
        out.append((Path(part.split("\n", 1)[0].strip()).stem, said))
    return out


def results(text: str, flow: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, Any]]:
    """What the counters say about every stage, in the form of a card: the numbers together with the line they stand in."""
    names = {stage["stage"] for stage in flow}
    parts: dict[str, list[dict[str, Any]]] = {}
    for found in STAGE.finditer(text):
        if found.group(1) in names and int(found.group(3)):
            each = EACH.match(text, found.end())
            failed = named_behind(text, (each or found).end())
            parts.setdefault(found.group(1), []).append({"passed": int(found.group(2)), "total": int(found.group(3)), "quote": found.group(0),
                                                         **({"each": each.group(1).strip()} if each else {}),
                                                         **({} if failed is None else {"fails": failed} if len(failed) <= LISTED else {"fails_in_log": len(failed)})})
    return {name: rows[0] if len(rows) == 1 else {"parts": rows} for name, rows in parts.items()}


def elsewhere(text: str, flow: Iterable[Mapping[str, Any]]) -> dict[str, tuple[int, int]]:
    """Right and all of every stage with failures that is no stage of this axis. The counters see more than the axis they were called for: 453 checks that failed at
    틀 벗기기 stood in the log of another axis for two days, and the axis they belong to said that everything passes (R039, 2026-12-25)."""
    names, out = {stage["stage"] for stage in flow}, {}
    for found in STAGE.finditer(text):
        name, passed, total = found.group(1), int(found.group(2)), int(found.group(3))
        if name not in names:
            before = out.get(name, (0, 0))
            out[name] = (before[0] + passed, before[1] + total)
    return {name: (passed, total) for name, (passed, total) in out.items() if passed < total}


def enter(card: dict[str, Any], run: str, log: str, text: str, flow: Sequence[Mapping[str, Any]]) -> list[str]:
    """Writes the results into ``nn`` or ``nn_after`` of a card and names the stages that still need a word why they were not measured."""
    part = card.setdefault(run, {})
    said = {name: result for name, result in (part.get("stages") or {}).items() if result.get("not_measured")}
    part["log"], part["stages"] = log, {}
    for stage in flow:
        name = stage["stage"]
        found = results(text, [stage]).get(name) or said.get(name) or (card.get("nn", {}).get("stages") or {}).get(name)
        if found and (run == "nn" or "not_measured" in found or name in results(text, [stage])):
            part["stages"][name] = found
    return [stage["stage"] for stage in flow if stage["stage"] not in part["stages"]]


def gather(out: Path, runs: Sequence[Path], counts: Sequence[str], wanted: Sequence[str], cwd: Path, tests: Sequence[Path] = (), instead: Sequence[str] = (),
           precision: Mapping[str, Mapping[str, str]] | None = None, axis: str = "", fires: Sequence[str] = ()) -> list[str]:
    """Writes the evidence and gives the counters that failed. ``tests`` are logs of cargo test; every verdict in them is kept.
    ``precision``: what the app writes when a model answers with each of its precisions. ``axis``: whose evidence it is; the counters are told, as
    the same values are another leg's in a relay. ``fires``: what only the changed code writes, from the card."""
    failed, text = [], []
    for run in runs:
        text += [f"## {run.as_posix()}", *proof(run, wanted, instead), *precisions(run, precision or {}), *fired(run, fires)]
    for command in counts:
        parts = shlex.split(command)
        done = subprocess.run([sys.executable, "-X", "utf8", *parts], cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", check=False, env={**os.environ, "BENCHLOOP_AXIS": axis})
        text += [f"$ {command}", done.stdout.rstrip()]
        if done.returncode or re.search(r"(?m)^TOLD: ", done.stdout):  # what was told and not sensed is a diagnosis; its counts must not become a result
            failed.append(command)
            text.append(done.stderr.rstrip()[-2000:])
    for log in tests:
        text += [f"## {log.as_posix()}", *(line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if TEST.match(line))]
    out.write_text("\n".join(text) + "\n", encoding="utf-8")
    return failed
