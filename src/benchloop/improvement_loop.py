"""Decide whether a project change really improved a local benchmark.

One turn of the loop: measure -> find the weakness -> change a project -> compare
baseline and candidate on cases that were not used while developing -> keep or drop.

Three rules keep the loop honest:

* A probe the baseline already solves cannot show progress.  It is reported as
  ``saturated``, which asks for a harder scenario instead of more code.
* Only held-out cases decide, with a paired bootstrap interval; guard probes
  (things that must not get worse) can veto.
* A held-out case set decides once per probe.  Reusing it would turn it into a
  development set, so a second decision on the same cases is refused.

Results are local diagnostics (``official: false``), never leaderboard scores.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT
from .stats_gate import paired_bootstrap_ci

DEFAULT_LEDGER = REPO_ROOT / "ledger" / "improvement_loops.jsonl"
SATURATED_AT = 0.99
MIN_CASES = 10

Scores = Mapping[str, float]


class HoldoutReused(ValueError):
    """The held-out cases already decided an earlier loop for this probe."""


def case_set_hash(cases: Any) -> str:
    return hashlib.sha256("\n".join(sorted(map(str, cases))).encode("utf-8")).hexdigest()


def read_loops(ledger: Path | str = DEFAULT_LEDGER) -> list[dict[str, Any]]:
    path = Path(ledger)
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _check(scores: Scores, name: str) -> None:
    if not scores:
        raise ValueError(f"{name} has no cases")
    for case, value in scores.items():
        if not 0.0 <= float(value) <= 1.0:
            raise ValueError(f"{name}[{case}] must be in [0,1], got {value!r}")


def _paired(baseline: Scores, candidate: Scores, name: str) -> tuple[list[float], list[float]]:
    _check(baseline, f"{name} baseline")
    _check(candidate, f"{name} candidate")
    if set(baseline) != set(candidate):
        raise ValueError(f"{name}: baseline and candidate must cover the same cases")
    cases = sorted(baseline)
    return [float(baseline[c]) for c in cases], [float(candidate[c]) for c in cases]


def decide(
    *,
    probe: str,
    project: str,
    baseline: Scores,
    candidate: Scores,
    dev_cases: Any = (),
    guards: Mapping[str, tuple[Scores, Scores]] | None = None,
    average_guards: Mapping[str, tuple[Scores, Scores]] | None = None,
    margin: float = 0.03,
    min_gain: float = 0.0,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Return the decision record for one held-out comparison (writes nothing).

    ``guards`` are cases with a fixed outcome: not one of them may get worse.
    ``average_guards`` are played with chance (a game on random maps), where single cases
    always go up and down: the average must be shown not to have dropped by more than
    ``margin``, so too few cases count against the candidate, not for it.
    """
    before, after = _paired(baseline, candidate, probe)
    leaked = set(map(str, dev_cases)) & set(map(str, baseline))
    if leaked:
        raise ValueError(f"{len(leaked)} held-out case(s) were used during development")
    cases = case_set_hash(baseline)
    record: dict[str, Any] = {
        "schema": "improvement_loop_v1",
        "probe": probe,
        "project": project,
        "official": False,
        "official_score": None,
        "holdout_cases": len(before),
        "holdout_sha256": cases,
        "baseline_mean": sum(before) / len(before),
        "candidate_mean": sum(after) / len(after),
    }
    if record["baseline_mean"] >= SATURATED_AT and record["candidate_mean"] >= SATURATED_AT:
        # Nothing was selected on these cases, so they are not used up.
        return {**record, "decision": "saturated", "next": "add a harder scenario to this probe"}
    for loop in history or []:
        if loop.get("probe") == probe and loop.get("holdout_sha256") == cases and loop.get("decision") in {"adopt", "reject"}:
            raise HoldoutReused(f"{probe}: these held-out cases already decided {loop.get('loop_id')}; use fresh ones")
    if len(before) < MIN_CASES:
        return {**record, "decision": "inconclusive", "next": f"need at least {MIN_CASES} held-out cases"}

    interval = paired_bootstrap_ci(before, after)
    record["gain"] = {k: interval[k] for k in ("mean_diff", "ci_low", "ci_high")}
    diffs = [b - a for a, b in zip(before, after)]
    record["cases"] = {"better": sum(d > 0 for d in diffs), "same": sum(d == 0 for d in diffs), "worse": sum(d < 0 for d in diffs)}
    broken = []
    for name, (guard_before, guard_after) in sorted((guards or {}).items()):
        old, new = _paired(guard_before, guard_after, name)
        if any(b < a for a, b in zip(old, new)):
            broken.append(name)
    averages = {}
    for name, (guard_before, guard_after) in sorted((average_guards or {}).items()):
        ci = paired_bootstrap_ci(*_paired(guard_before, guard_after, name))
        averages[name] = {**{k: ci[k] for k in ("mean_diff", "ci_low", "ci_high")}, "margin": margin}
        if ci["ci_low"] < -margin:
            broken.append(name)
    record["guards"] = {"checked": sorted([*(guards or {}), *averages]), "broken": broken}
    if averages:
        record["guards"]["averages"] = averages
    if broken:
        return {**record, "decision": "reject", "next": "fix the regression in: " + ", ".join(broken)}
    if interval["ci_low"] > min_gain:
        return {**record, "decision": "adopt", "next": "make this the new baseline"}
    return {**record, "decision": "reject", "next": "no reliable gain; look at the failing cases again"}


def record_loop(record: dict[str, Any], *, change: str, ledger: Path | str = DEFAULT_LEDGER) -> dict[str, Any]:
    """Append a decision to the ledger with its id, time and what was changed."""
    if not change.strip():
        raise ValueError("describe the change that was tested")
    path = Path(ledger)
    row = {
        **record,
        "loop_id": f"IL-{len(read_loops(path)) + 1:03d}",
        "change": change,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row
