"""The harness improves itself, and that comes before every project.

What it let through is written down as a *miss* and stays an open debt until a test keeps it away. What it
cannot see yet, a stage without checks or an ability without an app, is listed as a *blind spot*. After every
cycle, when each project had its turn, a *review* compares the numbers: at least one of them has to be better.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import journey, known_bugs, learned_parts, project_profile, relay, ring
from .loop_state import Blocked, World, save

FOUND_BY = ("user", "self", "harness")
# Of the numbers, those that say how well the harness sees, and how far what it found gets
BETTER = ("measured", "app_spoke", "checks", "level", "guards", "legs_in_app", "legs_called", "relays_counted", "ways", "seams_owned", "ring_turns", "arrived", "parts_with_users")


def misses(base: Path) -> list[dict[str, Any]]:
    file = base / "harness" / "misses.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else []


def reviews(base: Path) -> list[dict[str, Any]]:
    file = base / "harness" / "reviews.jsonl"
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()] if file.is_file() else []


def guarded(miss: Mapping[str, Any], base: Path) -> bool:
    """Whether the test that keeps this miss away is really there."""
    path, _, test = str(miss.get("guard") or "").partition("::")
    file = base / path
    return bool(test) and path.startswith("tests/") and file.is_file() and bool(re.search(rf"def {re.escape(test)}\(", file.read_text(encoding="utf-8")))


def code_of(base: Path) -> str:
    """A fingerprint of the harness's own code and tests; empty when there is none. Git writes other line ends when it changes the branch; that is no change."""
    files = sorted(file for folder in ("src", "scripts", "tests") for file in (base / folder).rglob("*.py"))
    digest = hashlib.sha256()
    for file in files:
        digest.update(file.relative_to(base).as_posix().encode() + b"\0" + file.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest() if any((base / "src") in file.parents for file in files) else ""


def test_pieces(base: Path, seconds: Mapping[str, float], most: float = 10.0) -> list[list[str]]:
    """What one worker takes at a time, the longest first: a module, or a share of the tests of a module that took longer than ``most`` seconds."""
    out: list[tuple[float, list[str]]] = []
    for file in sorted((base / "tests").glob("test_*.py")):
        name, took = f"tests.{file.stem}", seconds.get(file.stem, 0.0)
        text = file.read_text(encoding="utf-8")
        tests = [f"{name}.{kind.name}.{part.name}" for kind in ast.parse(text).body if isinstance(kind, ast.ClassDef)
                 for part in kind.body if isinstance(part, ast.FunctionDef) and part.name.startswith("test")] if took > most else []
        # what a class shares, takes over from another test class or makes up while it loads cannot be told from its text
        shared = re.search(r"setUpClass|setUpModule|load_tests|setattr\(|^from tests\.test_|^from \.test_", text, re.MULTILINE)
        parts = 1 if shared else min(len(tests), int(took // most) + 1)  # each share starts a program of its own, so one for every test would be slower again
        out += [(took / parts, tests[part::parts]) for part in range(parts)] if parts > 1 else [(took, [name])]
    return [piece for _, piece in sorted(out, key=lambda row: (-row[0], row[1]))]


def run_tests(base: Path, workers: int = 0, now: datetime | None = None) -> dict[str, Any]:
    """Run the harness's own tests, several side by side, and keep the result with the code it belongs to."""
    code, file = code_of(base), base / "harness" / "tests.json"
    seconds = (json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}).get("seconds", {})

    def run(piece: list[str]) -> tuple[str, float, int, str]:
        start = time.monotonic()
        done = subprocess.run([sys.executable, "-X", "utf8", "-m", "unittest", *piece], cwd=base, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              encoding="utf-8", errors="replace")
        return piece[0].split(".")[1], time.monotonic() - start, done.returncode, done.stderr

    with ThreadPoolExecutor(workers or max(2, (os.cpu_count() or 4) * 2 // 3)) as pool:
        runs = list(pool.map(run, test_pieces(base, seconds)))
    failed: list[str] = []
    ran = skipped = 0
    took: dict[str, float] = {}
    for module, spent, status, out in runs:
        took[module] = round(took.get(module, 0.0) + spent, 1)
        bad = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+ \([\w.]+)", out, re.MULTILINE)))
        nothing = status == 5 and re.search(r"^Ran 0 tests", out, re.MULTILINE)  # a module that holds no test is not a red one
        failed += [name.replace(" (", " in ") for name in bad] or (["a part of the tests stopped: " + out[-200:]] if status and not nothing else [])
        ran += sum(map(int, re.findall(r"^Ran (\d+) tests?", out, re.MULTILINE)))
        skipped += sum(map(int, re.findall(r"skipped=(\d+)", out)))
    # A match that does not wait goes by the clock, and beside builds and matches of the player the machine had none to spare: red among the others and green three
    # times alone (2026-12-30). What is green alone is no fault of the harness, but it is written down by name and not passed over.
    alone = {name: run([name.split(" in ")[1]])[2] == 0 for name in failed if " in tests." in name}
    row = {"code": code, "at": (now or datetime.now(timezone.utc)).isoformat(), "ran": ran, "skipped": skipped, "failed": [name for name in failed if not alone.get(name)],
           "red_beside_others": [name for name in failed if alone.get(name)], "seconds": took}
    save(base / "harness", "tests", row)
    return row


def own_tests(base: Path) -> list[str]:
    """A red test nobody looks at hides the next fault, so it comes before everything else."""
    if not code_of(base):
        return []
    file = base / "harness" / "tests.json"
    last = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}
    if last.get("failed"):
        return [f"{len(last['failed'])} of the harness's own tests fail: " + "; ".join(last["failed"][:5]) + ". Repair them, then loop.py test"]
    return [] if last.get("code") == code_of(base) else ["the harness changed since its tests ran: loop.py test"]


def wrong(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """What has to be put right before a project is improved with this harness."""
    out = own_tests(world.base)
    out += [f"{miss['id']} has no test yet ({miss['what']}): write one that fails without the guard and name it with loop.py guard"
           for miss in misses(world.base) if not guarded(miss, world.base)]
    out += project_profile.problems(world.profiles, world.benchmarks)
    out += ring.problems(world)
    out += relay.problems(world)
    out += learned_parts.problems(world)
    out += [f"loops/{key}.json is missing; loop.py start {key}" for key in world.axes if key not in tracks]
    if not out and review_due(world, tracks):
        out.append("every project had its turn: loop.py review --learned \"...\", then the next cycle")
    return out


def review_due(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> bool:
    last = (reviews(world.base) or [{"at": ""}])[-1]["at"]
    turns = [max((track["turn"] or "" for key, track in tracks.items() if key.startswith(project + ".")), default="") for project in world.profiles]
    return bool(turns) and all(turn > last for turn in turns)


def numbers(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> dict[str, int]:
    """How much of the three projects the harness sees. Computed, never typed."""
    seen = [track["seen"] for key, track in tracks.items() if track.get("seen") and not relay.is_parent(key)]  # the legs are stages of the children, counted once
    results = [result for one in seen for result in one["stages"].values()]
    known = misses(world.base)
    return {
        "stages": sum(len(axis["flow"]) for axis in world.children.values()),
        "reached": sum(bool(way) for key in world.children for way in world.ways(key).values()),
        "measured": len(results),
        "app_spoke": sum(bool(stage.get("trace")) for key, axis in world.children.items() for stage in axis["flow"] if stage["stage"] in (((tracks.get(key) or {}).get("seen") or {}).get("stages") or {})),
        "unseen": len(unseen(world, tracks)),
        "checks": sum(total for _, total in results),
        "failing": sum(total - passed for passed, total in results),
        "level": sum(one["level"] for one in seen),
        "guards": sum(guarded(miss, world.base) for miss in known),
        "found_by_user": sum(miss["found_by"] == "user" for miss in known),
        "misses": len(known),
        "asleep": sum(map(len, known_bugs.known(world).values())),
        **relay.numbers(world.benchmarks, tracks),
        **ring.numbers(world),
        **learned_parts.numbers(world),
        **journey.Journeys(world, tracks).numbers(),
    }


def unseen(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Stages that an app reaches and no scenario measures. What waits for the user is not counted: nobody here can light it."""
    out = []
    for key in world.children:
        track = tracks.get(key) or {}
        if (track.get("parked") or {}).get("waits_for") != "user":
            seen = (track.get("seen") or {}).get("stages") or {}
            out += [f"{key} {stage}" for stage, way in world.ways(key).items() if way and stage not in seen]
    return out


def blind_spots(world: World, tracks: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """What the harness cannot judge yet, by axis."""
    out = []
    for key, axis in world.children.items():
        seen = ((tracks.get(key) or {}).get("seen") or {}).get("stages") or {}
        ways = world.ways(key)
        lost = [stage for stage, way in ways.items() if not way]
        blind = [stage for stage in ways if stage not in seen]
        parts = ([f"no app reaches {', '.join(lost)}"] if lost else []) + ([f"not measured: {', '.join(blind)}"] if blind else [])
        if seen and not blind and all(passed == total for passed, total in seen.values()):
            parts.append("everything passes, a harder scenario is needed: " + axis["scenario"]["harder"][0])
        parts += [f"{stage['stage']}: {old}" for stage in axis["flow"] for old in world.products.old_ways(key.partition(".")[0], stage)]
        measured = str(((tracks.get(key) or {}).get("seen") or {}).get("at") or "")[:10]
        parts += project_profile.older_than_its_model(world.profiles[key.partition(".")[0]], axis, measured)
        if not axis.get("benchmarks"):
            parts.append("no public benchmark, so only unseen scenario seeds can prove a gain")
        if silent := [stage["stage"] for stage in axis["flow"] if stage["stage"] in seen and ways[stage["stage"]] and not stage.get("trace")]:
            parts.append(f"counted without a word of the app itself: {', '.join(silent)}")
        if parts:
            out.append(f"{key}: " + "; ".join(parts))
    return [*out, *known_bugs.blind_spots(known_bugs.known(world)), *relay.blind_spots(world.benchmarks), *learned_parts.blind_spots(world),
            *map(str, journey.Journeys(world, tracks).unconnected())]


def review(world: World, tracks: Mapping[str, Mapping[str, Any]], learned: str, now: datetime | None = None) -> dict[str, Any]:
    """Close a cycle. It is refused while nothing about the harness got better."""
    if not learned.strip():
        raise Blocked("say what this cycle taught about the harness")
    open_debts = [text for text in wrong(world, tracks) if not text.startswith("every project had its turn")]
    if open_debts:
        raise Blocked("\n".join(open_debts))
    now_, before = numbers(world, tracks), (reviews(world.base) or [None])[-1]
    rose = [name for name in BETTER if before and now_[name] > before["numbers"].get(name, 0)]
    if before and not rose:
        raise Blocked("nothing about the harness got better in this cycle. Take the first of these:\n" + "\n".join(blind_spots(world, tracks)))
    # One more check of what is seen already is better in numbers and leaves the dark as it is. It may stay for one cycle, not for two.
    dark = [one["numbers"].get("unseen") for one in reviews(world.base)[-2:]]
    if len(dark) == 2 and None not in dark and now_["unseen"] and now_["unseen"] >= dark[1] >= dark[0]:
        raise Blocked(f"for two cycles no stage became visible, and an app uses {now_['unseen']} that nobody measures. Take the first of these:\n" + "\n".join(unseen(world, tracks)))
    row = {"cycle": len(reviews(world.base)) + 1, "at": (now or datetime.now(timezone.utc)).isoformat(), "numbers": now_, "rose": rose, "learned": learned}
    file = world.base / "harness" / "reviews.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
