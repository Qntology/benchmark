"""Non-official Colab entrypoints for local-only benchmark tracks.

Two local tracks are technically portable to a Colab Linux container but are
**not** official benchmark tracks:

* OSWorld v2.1 local scenarios (``benchloop.osworld_v21_local``): nine pure
  Python local analogs of the public showcase tasks plus the public task-hash
  manifest integrity check.  No Ubuntu VM, KVM, Docker, external network,
  gated task class, or official ``BaseTask.evaluate()`` is used.  Every result
  stays ``official:false`` / ``official_score:null`` /
  ``scoring_mode:"internal_scenario"`` and is never compared to a leaderboard.
  This is not official OSWorld v2.1 and not a full official task run.
* Minecraft ``minecraft_like`` simulator baseline: invokes the sibling
  ``louis-vision`` checkout's ``apps/vision`` ``sandbox-game`` example
  ``ladder_baseline`` sequentially for explicit seeds.  It requires no GPU,
  CUDA, network, or sidecar process and never claims an official CUA-bench
  Game score (``official:false`` / ``official_score:null``).

Both APIs are plan-first (``execute=False``) and fail closed when required
inputs or outputs are missing.
"""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from .. import osworld_v21_local
from ..manifest import REPO_ROOT
from .checkpoint import atomic_write_json

NONOFFICIAL_SCHEMA = "colab_nonofficial_v1"
OSWORLD_LOCAL_SCHEMA = "colab_osworld_local_nonofficial_v1"
MINECRAFT_SIM_SCHEMA = "colab_minecraft_sim_nonofficial_v1"

LOUIS_VISION_ROOT_ENV = "BENCHLOOP_LOUIS_VISION_ROOT"
LOUIS_VISION_APPS_VISION_REL = Path("apps") / "vision"
MINECRAFT_EXAMPLE_REL = (
    Path("apps")
    / "vision"
    / "crates"
    / "sandbox-game"
    / "examples"
    / "ladder_baseline.rs"
)
MINECRAFT_PROFILE = "minecraft_like"
MINECRAFT_LADDER_LEN = 13
MINECRAFT_REQUIRED_RUNGS = (
    "log",
    "crafting_table",
    "wooden_pickaxe",
    "cobblestone",
    "stone_pickaxe",
    "furnace",
    "iron_ore",
    "iron_ingot",
    "kill_hostile_mob",
    "flint_and_steel",
    "obsidian",
    "portal",
    "enter_nether",
)
MINECRAFT_DEFAULT_SEEDS = tuple(range(1, 31)) + (20261222,)
MINECRAFT_DEFAULT_TIMEOUT_S = 600.0
MINECRAFT_SIM_COMMAND_PREFIX = [
    "cargo",
    "run",
    "--offline",
    "-p",
    "sandbox-game",
    "--example",
    "ladder_baseline",
    "--",
]
_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _nonofficial_fields(*, suite: str, track: str, scoring_mode: str) -> dict[str, Any]:
    return {
        "schema": NONOFFICIAL_SCHEMA,
        "non_official": True,
        "official": False,
        "official_score": None,
        "official_leaderboard": False,
        "leaderboard_comparison": False,
        "scoring_mode": scoring_mode,
        "suite": suite,
        "track": track,
    }


def _reject_official_claim(payload: dict[str, Any], label: str) -> None:
    if payload.get("official") is True:
        raise ValueError(f"{label} must not claim official=True")
    if payload.get("official_score") is not None:
        raise ValueError(f"{label} must not claim an official_score")
    if payload.get("official_leaderboard") not in (None, False):
        raise ValueError(f"{label} must not claim official_leaderboard=true")
    if payload.get("leaderboard_comparison") not in (None, False):
        raise ValueError(f"{label} must not claim a leaderboard comparison")


# ---------------------------------------------------------------------------
# OSWorld v2.1 local scenarios (non-official, pure Python)


def _select_osworld_scenarios(scenario_ids: Iterable[str] | None) -> list[dict[str, Any]]:
    specs = [dict(item) for item in osworld_v21_local.SCENARIO_SPECS]
    if not scenario_ids:
        return specs
    wanted = [str(item) for item in scenario_ids]
    known = {item["id"] for item in specs}
    unknown = [item for item in wanted if item not in known]
    if unknown:
        raise ValueError(
            "unknown OSWorld v2.1 local scenario id(s): " + ", ".join(unknown)
        )
    selected = set(wanted)
    return [item for item in specs if item["id"] in selected]


def plan_osworld_local(
    *,
    run_id: str | None = None,
    scenario_ids: Iterable[str] | None = None,
    write_ledger: bool = True,
) -> dict[str, Any]:
    """Return the plan for the non-official OSWorld v2.1 local scenario suite.

    This function never runs a scenario and never reads the mutable scenario
    catalog file.  ``execute=True`` in :func:`run_osworld_local` calls
    ``benchloop.osworld_v21_local.run_local_scenarios``.
    """
    selected = _select_osworld_scenarios(scenario_ids)
    selected_ids = [item["id"] for item in selected]
    planned_run_id = run_id or "osw21local-<generated-on-execute>"
    evidence_dir = osworld_v21_local.EVIDENCE_ROOT / planned_run_id
    ledger_log = osworld_v21_local.LOCAL_RUN_LOG
    task_results_ledger = REPO_ROOT / "ledger" / "task_results.jsonl"
    scenario_catalog = osworld_v21_local.SCENARIO_PATH
    base = _nonofficial_fields(
        suite="osworld-v2.1",
        track="local_osworld_v21_public_showcase_scenarios",
        scoring_mode="internal_scenario",
    )
    base.update(
        {
            "schema": OSWORLD_LOCAL_SCHEMA,
            "executed": False,
            "blocked": False,
            "ok": True,
            "not_official_osworld": True,
            "full_official_run": False,
            "run_id": run_id,
            "planned_run_id": planned_run_id,
            "scenario_count": len(selected_ids),
            "scenario_ids": selected_ids,
            "scenarios": [
                {
                    "scenario_id": item["id"],
                    "showcase_task_id": item.get("showcase_task_id"),
                    "kind": item["kind"],
                    "title": item["title"],
                }
                for item in selected
            ],
            "plan": {
                "module": "benchloop.osworld_v21_local",
                "runner": "run_local_scenarios",
                "scenario_ids": selected_ids,
                "scenario_count": len(selected_ids),
                "run_id": run_id,
                "write_ledger": bool(write_ledger),
                "evidence_root": str(osworld_v21_local.EVIDENCE_ROOT),
                "evidence_dir": str(evidence_dir),
                "ledger_log": str(ledger_log),
                "task_results_ledger": str(task_results_ledger),
                "scenario_catalog": str(scenario_catalog),
                "requirements": [
                    "Python 3 standard library only",
                    "loopback HTTP only (no external network)",
                ],
                "excluded": [
                    "Ubuntu VM / KVM",
                    "Docker",
                    "external network",
                    "official OSWorld v2.1 task classes",
                    "official BaseTask.evaluate()",
                ],
                "note": (
                    "Nine local public-showcase analogs (8 showcase tasks + 1 "
                    "task-hash manifest integrity scenario); not the official "
                    "108-task OSWorld v2.1 run and not a 110-task run."
                ),
            },
            "writes": {
                "repo_local": True,
                "write_ledger": bool(write_ledger),
                "evidence_dir": str(evidence_dir),
                "ledger_log": str(ledger_log),
                "task_results_ledger": str(task_results_ledger),
                "scenario_catalog": str(scenario_catalog),
                "scenario_catalog_updated_when_write_ledger": bool(write_ledger),
                "note": (
                    "benchloop.osworld_v21_local.run_local_scenarios writes "
                    "repo-local evidence under ledger/evidence/osworld_v21_local/<run_id> "
                    "and, when write_ledger=True, appends repo-local "
                    "ledger/osworld_v21_local_runs.jsonl and "
                    "ledger/task_results.jsonl and updates "
                    "suites/osworld/local_scenarios.json."
                ),
            },
            "record": None,
            "note": (
                "NON-OFFICIAL OSWorld v2.1 local scenarios: official=false, "
                "official_score=null, scoring_mode=internal_scenario, "
                "leaderboard_comparison=false. Not official OSWorld and not a "
                "full official task run."
            ),
        }
    )
    return base


def run_local_scenarios(
    run_id: str | None = None,
    *,
    write_ledger: bool = True,
    scenario_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Thin indirection to ``osworld_v21_local.run_local_scenarios``.

    Keeping this wrapper as a module-level callable lets callers/tests
    monkeypatch either ``benchloop.osworld_v21_local.run_local_scenarios`` or
    ``benchloop.colab.nonofficial.run_local_scenarios``.
    """
    return osworld_v21_local.run_local_scenarios(
        run_id=run_id,
        write_ledger=write_ledger,
        scenario_ids=scenario_ids,
    )


def _normalize_osworld_local_record(record: Any) -> dict[str, Any]:
    if not isinstance(record, dict):
        raise ValueError("OSWorld local runner must return a JSON object record")
    _reject_official_claim(record, "OSWorld local record")
    if record.get("scoring_mode") not in (None, "internal_scenario"):
        raise ValueError(
            "OSWorld local record scoring_mode must be internal_scenario, "
            f"got {record.get('scoring_mode')!r}"
        )
    normalized = dict(record)
    normalized.update(
        {
            "non_official": True,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "leaderboard_comparison": False,
            "scoring_mode": "internal_scenario",
            "not_official_osworld": True,
            "full_official_run": False,
        }
    )
    return normalized


def run_osworld_local(
    *,
    execute: bool = False,
    run_id: str | None = None,
    scenario_ids: Iterable[str] | None = None,
    write_ledger: bool = True,
) -> dict[str, Any]:
    """Plan or execute the non-official OSWorld v2.1 local scenarios.

    ``execute=False`` (default) performs no writes and runs no scenario.
    ``execute=True`` calls
    ``benchloop.osworld_v21_local.run_local_scenarios`` and returns its
    record under ``result["record"]`` with non-official guardrail fields.
    """
    plan = plan_osworld_local(
        run_id=run_id,
        scenario_ids=scenario_ids,
        write_ledger=write_ledger,
    )
    if not execute:
        return plan
    selected = list(scenario_ids) if scenario_ids else None
    try:
        record = run_local_scenarios(
            run_id=run_id,
            write_ledger=bool(write_ledger),
            scenario_ids=selected,
        )
        normalized_record = _normalize_osworld_local_record(record)
    except Exception as exc:  # pragma: no cover - defensive fail-closed path
        failed = dict(plan)
        failed.update(
            {
                "executed": False,
                "blocked": "osworld_local_run_failed",
                "ok": False,
                "reason": str(exc),
                "error": str(exc),
                "record": None,
                "note": (
                    "NON-OFFICIAL OSWorld v2.1 local scenario run failed closed; "
                    "no official score was produced."
                ),
            }
        )
        return failed
    result = dict(plan)
    result.update(
        {
            "executed": True,
            "blocked": False,
            "ok": bool(normalized_record.get("all_passed")),
            "run_id": normalized_record.get("run_id", run_id),
            "planned_run_id": normalized_record.get("run_id", plan["planned_run_id"]),
            "scenario_count": normalized_record.get(
                "scenario_count", plan["scenario_count"]
            ),
            "passed_count": normalized_record.get("passed_count"),
            "failed_count": normalized_record.get("failed_count"),
            "all_passed": normalized_record.get("all_passed"),
            "score": normalized_record.get("score"),
            "evidence_dir": normalized_record.get("evidence_dir"),
            "scenarios": normalized_record.get("scenarios", []),
            "record": normalized_record,
            "note": (
                "NON-OFFICIAL OSWorld v2.1 local scenario record returned; "
                "official=false, official_score=null, "
                "scoring_mode=internal_scenario, leaderboard_comparison=false."
            ),
        }
    )
    return result


# ---------------------------------------------------------------------------
# Minecraft minecraft_like simulator bridge (non-official, sequential)


def parse_seed_spec(spec: str) -> list[int]:
    """Parse ``1-30,20261222`` style seed specifications."""
    if not isinstance(spec, str):
        raise ValueError("seed spec must be a string")
    seeds: list[int] = []
    for raw_token in spec.replace("\n", ",").replace(" ", ",").split(","):
        token = raw_token.strip()
        if not token:
            continue
        if "-" in token:
            parts = token.split("-", 1)
            try:
                start = int(parts[0])
                end = int(parts[1])
            except ValueError as exc:
                raise ValueError(f"invalid seed range: {token!r}") from exc
            if start < 0 or end < start:
                raise ValueError(f"invalid seed range: {token!r}")
            seeds.extend(range(start, end + 1))
        else:
            try:
                seeds.append(int(token))
            except ValueError as exc:
                raise ValueError(f"invalid seed: {token!r}") from exc
    return seeds


def normalize_seeds(seeds: Iterable[int | str] | str | None = None) -> list[int]:
    """Return validated unique unsigned 64-bit seeds (default 1..30 + 20261222)."""
    if seeds is None:
        raw_values: Iterable[Any] = MINECRAFT_DEFAULT_SEEDS
    elif isinstance(seeds, str):
        raw_values = parse_seed_spec(seeds)
    else:
        raw_values = seeds
    normalized: list[int] = []
    seen: set[int] = set()
    for raw in raw_values:
        if isinstance(raw, bool):
            raise ValueError("seed must be an integer, not bool")
        if isinstance(raw, int):
            value = raw
        elif isinstance(raw, str) and raw.strip().lstrip("+").isdigit():
            value = int(raw.strip())
        else:
            raise ValueError(f"seed must be an integer, got {raw!r}")
        if value < 0 or value > 2**64 - 1:
            raise ValueError(f"seed out of u64 range: {value}")
        if value in seen:
            raise ValueError(f"duplicate seed: {value}")
        seen.add(value)
        normalized.append(value)
    if not normalized:
        raise ValueError("at least one seed is required")
    return normalized


def _resolve_root_info(
    louis_vision_root: Path | str | None = None,
    *,
    env: dict[str, str] | None = None,
) -> tuple[Path, str]:
    environment = dict(env) if env is not None else dict(os.environ)
    if louis_vision_root is not None and str(louis_vision_root).strip():
        raw = str(louis_vision_root).strip()
        source = "explicit"
    elif str(environment.get(LOUIS_VISION_ROOT_ENV) or "").strip():
        raw = str(environment[LOUIS_VISION_ROOT_ENV]).strip()
        source = "env"
    else:
        raw = str(REPO_ROOT.parent / "louis-vision")
        source = "sibling_default"
    return Path(raw).expanduser(), source


def resolve_louis_vision_root(
    louis_vision_root: Path | str | None = None,
    *,
    env: dict[str, str] | None = None,
) -> Path:
    """Resolve the louis-vision checkout path (explicit > env > sibling default)."""
    path, _ = _resolve_root_info(louis_vision_root, env=env)
    return path


def inspect_louis_vision_checkout(root: Path | str) -> dict[str, Any]:
    """Inspect a sibling louis-vision checkout without running cargo."""
    repo_root = Path(root).expanduser()
    apps_vision = repo_root / LOUIS_VISION_APPS_VISION_REL
    root_mode = "repo_root"
    if not (apps_vision / "Cargo.toml").is_file():
        direct_cargo = repo_root / "Cargo.toml"
        direct_example = (
            repo_root / "crates" / "sandbox-game" / "examples" / "ladder_baseline.rs"
        )
        if direct_cargo.is_file() and direct_example.is_file():
            apps_vision = repo_root
            root_mode = "apps_vision_root"
    cargo_toml = apps_vision / "Cargo.toml"
    example_path = (
        apps_vision / "crates" / "sandbox-game" / "examples" / "ladder_baseline.rs"
    )
    missing: list[str] = []
    if not repo_root.is_dir():
        missing.append(str(repo_root))
    if not cargo_toml.is_file():
        missing.append(str(cargo_toml))
    if not example_path.is_file():
        missing.append(str(example_path))
    if not repo_root.is_dir():
        blocked = "missing_louis_vision_repo"
    elif not example_path.is_file():
        blocked = "missing_louis_vision_example"
    elif not cargo_toml.is_file():
        blocked = "missing_louis_vision_cargo"
    else:
        blocked = None
    return {
        "root": str(repo_root),
        "root_mode": root_mode,
        "exists": repo_root.is_dir(),
        "apps_vision_root": str(apps_vision),
        "cargo_toml": str(cargo_toml),
        "cargo_toml_exists": cargo_toml.is_file(),
        "example_path": str(example_path),
        "example_exists": example_path.is_file(),
        "ok": blocked is None,
        "blocked": blocked,
        "missing": missing,
    }


def _default_minecraft_run_dir() -> Path:
    configured = os.environ.get("BENCHMARK_RUN_ROOT")
    if configured and configured.strip():
        return Path(configured).expanduser() / "colab-minecraft-sim"
    return Path(tempfile.gettempdir()) / "benchloop-colab-minecraft-sim"


def _minecraft_plan(
    *,
    louis_vision_root: Path | str | None = None,
    run_dir: Path | str | None = None,
    seeds: Iterable[int | str] | str | None = None,
    timeout_s: float = MINECRAFT_DEFAULT_TIMEOUT_S,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    seed_list = normalize_seeds(seeds)
    root_path, root_source = _resolve_root_info(louis_vision_root, env=env)
    inspection = inspect_louis_vision_checkout(root_path)
    run_root = (
        Path(run_dir).expanduser()
        if run_dir is not None and str(run_dir).strip()
        else _default_minecraft_run_dir()
    )
    seed_reports_dir = run_root / "seed_reports"
    normalized_dir = run_root / "normalized"
    commands: list[dict[str, Any]] = []
    if inspection["ok"]:
        for seed in seed_list:
            report_path = seed_reports_dir / f"seed_{seed}.json"
            argv = [
                *MINECRAFT_SIM_COMMAND_PREFIX,
                "--seed",
                str(seed),
                "--out",
                str(report_path),
            ]
            commands.append(
                {
                    "seed": seed,
                    "argv": argv,
                    "cwd": inspection["apps_vision_root"],
                    "report_path": str(report_path),
                    "normalized_path": str(normalized_dir / f"seed_{seed}.json"),
                }
            )
    errors: list[str] = []
    reason: str | None = None
    if not inspection["ok"]:
        reason = (
            "louis-vision checkout/example missing; cargo was not invoked "
            f"(blocked={inspection['blocked']}, missing={inspection['missing']})"
        )
        errors.append(reason)
    base = _nonofficial_fields(
        suite="minecraft",
        track="local_minecraft_like_sim_baseline",
        scoring_mode="internal_scenario",
    )
    base.update(
        {
            "schema": MINECRAFT_SIM_SCHEMA,
            "executed": False,
            "ok": inspection["ok"],
            "blocked": inspection["blocked"],
            "errors": errors,
            "reason": reason,
            "not_cua_bench_official": True,
            "profile": MINECRAFT_PROFILE,
            "interface_mode": "api_assisted",
            "seeds": seed_list,
            "seed_count": len(seed_list),
            "timeout_s": float(timeout_s),
            "run_dir": str(run_root),
            "louis_vision_root": str(root_path),
            "louis_vision_root_source": root_source,
            "louis_vision": inspection,
            "parallel": False,
            "max_concurrency": 1,
            "sequential": True,
            "gpu_required": False,
            "cuda_required": False,
            "sidecar_required": False,
            "network_required": False,
            "device_requirement": "none_cpu_only_no_device_flag",
            "plan": {
                "simulator": (
                    "louis-vision/apps/vision/crates/sandbox-game/"
                    "examples/ladder_baseline.rs"
                ),
                "simulator_entrypoint": MINECRAFT_EXAMPLE_REL.as_posix(),
                "cargo_package": "sandbox-game",
                "cargo_example": "ladder_baseline",
                "apps_vision_root": inspection["apps_vision_root"],
                "shell": False,
                "sequential": True,
                "max_concurrency": 1,
                "timeout_s": float(timeout_s),
                "seed_reports_dir": str(seed_reports_dir),
                "normalized_reports_dir": str(normalized_dir),
                "commands": commands,
                "execution_order": seed_list,
                "requirements": [
                    "sibling louis-vision checkout with apps/vision Cargo.toml",
                    "apps/vision/crates/sandbox-game/examples/ladder_baseline.rs",
                    "cargo available only when execute=True",
                ],
                "excluded": [
                    "GPU/CUDA requirement",
                    "network access",
                    "sidecar process",
                    "parallel/concurrent execution",
                    "official CUA-bench Game trial",
                ],
                "note": (
                    "Commands are plan-only until execute=True; each seed runs "
                    "sequentially via subprocess with shell=False and a timeout."
                ),
            },
            "record": None,
            "note": (
                "NON-OFFICIAL minecraft_like local simulator baseline: "
                "official=false, official_score=null, "
                "official_leaderboard=false, not_cua_bench_official=true. "
                "No GPU, network, sidecar, or parallel execution is required."
            ),
        }
    )
    return base


def plan_minecraft_sim_sweep(
    *,
    louis_vision_root: Path | str | None = None,
    run_dir: Path | str | None = None,
    seeds: Iterable[int | str] | str | None = None,
    timeout_s: float = MINECRAFT_DEFAULT_TIMEOUT_S,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Return a plan for the non-official minecraft_like simulator seed sweep.

    Plan mode never invokes cargo or any subprocess.  Missing sibling repo or
    simulator example is reported as ``ok:false`` with ``blocked`` set.
    """
    return _minecraft_plan(
        louis_vision_root=louis_vision_root,
        run_dir=run_dir,
        seeds=seeds,
        timeout_s=timeout_s,
        env=env,
    )


def validate_minecraft_seed_report(
    report: Any,
    *,
    expected_seed: int | None = None,
) -> dict[str, Any]:
    """Validate and normalize one ``ladder_baseline`` seed report.

    Raises ``ValueError`` on malformed reports, official-score claims, wrong
    ladder shape, missing audit probe, or (by default) a non-13/13 result.
    Returns a normalized copy with explicit non-official guardrail fields.
    """
    if not isinstance(report, dict):
        raise ValueError("seed report must be a JSON object")
    _reject_official_claim(report, "seed report")
    if report.get("profile") != MINECRAFT_PROFILE:
        raise ValueError(
            f"seed report profile must be {MINECRAFT_PROFILE!r}, "
            f"got {report.get('profile')!r}"
        )
    schema = report.get("schema")
    if schema is not None and schema != "minecraft_like_local_baseline_v1":
        raise ValueError(f"unsupported seed report schema: {schema!r}")
    seed = report.get("seed")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed report missing integer seed")
    if expected_seed is not None and seed != int(expected_seed):
        raise ValueError(
            f"seed report seed {seed} does not match requested seed {expected_seed}"
        )
    interface_mode = report.get("interface_mode", "api_assisted")
    if interface_mode != "api_assisted":
        raise ValueError(
            f"seed report interface_mode must be api_assisted, got {interface_mode!r}"
        )
    ladder_len = report.get("ladder_len")
    supported_rungs = report.get("supported_rungs")
    milestones_reached = report.get("milestones_reached")
    if ladder_len != MINECRAFT_LADDER_LEN:
        raise ValueError(
            f"seed report ladder_len must be {MINECRAFT_LADDER_LEN}, got {ladder_len!r}"
        )
    if supported_rungs != MINECRAFT_LADDER_LEN:
        raise ValueError(
            "seed report supported_rungs must be "
            f"{MINECRAFT_LADDER_LEN}, got {supported_rungs!r}"
        )
    if milestones_reached != MINECRAFT_LADDER_LEN:
        raise ValueError(
            "seed report milestones_reached must be "
            f"{MINECRAFT_LADDER_LEN}, got {milestones_reached!r}"
        )
    rungs = report.get("rungs")
    normalized_rungs: list[dict[str, Any]] = []
    if rungs is None:
        # Normalize a minimal report that supplies the 13/13 metrics but no
        # per-rung detail list.
        normalized_rungs = [
            {
                "index": index,
                "id": rung_id,
                "label": rung_id,
                "supported": True,
                "reached": True,
                "reached_tick": None,
            }
            for index, rung_id in enumerate(MINECRAFT_REQUIRED_RUNGS)
        ]
    else:
        if not isinstance(rungs, list) or len(rungs) != MINECRAFT_LADDER_LEN:
            raise ValueError(
                f"seed report rungs must be a list of {MINECRAFT_LADDER_LEN} entries"
            )
        rung_ids: list[Any] = []
        for rung in rungs:
            if not isinstance(rung, dict):
                raise ValueError("seed report rung entry must be an object")
            rung_ids.append(rung.get("id"))
            if not rung.get("supported") or not rung.get("reached"):
                raise ValueError(
                    f"seed report rung {rung.get('id')!r} must be supported and reached"
                )
            normalized_rungs.append(dict(rung))
        if rung_ids != list(MINECRAFT_REQUIRED_RUNGS):
            raise ValueError(
                "seed report reached rung order mismatch: "
                + ", ".join(map(str, rung_ids))
            )
    score_pct = report.get("score_pct")
    if isinstance(score_pct, bool) or not isinstance(score_pct, (int, float)):
        raise ValueError(f"seed report score_pct must be numeric, got {score_pct!r}")
    if abs(float(score_pct) - 100.0) > 1e-9:
        raise ValueError(f"seed report score_pct must be 100.0, got {score_pct!r}")
    state_hash = report.get("state_hash")
    if not isinstance(state_hash, str) or not _HEX64_RE.fullmatch(state_hash):
        raise ValueError("seed report state_hash must be a 64-hex sha256 string")
    probe = report.get("audit_command_probe")
    if not isinstance(probe, list) or "command_allowed=false" not in probe:
        raise ValueError(
            "seed report audit_command_probe must include 'command_allowed=false'"
        )
    telemetry: dict[str, int] = {}
    for field in ("actions", "tick", "events"):
        value = report.get(field, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"seed report {field} must be a non-negative integer")
        telemetry[field] = value
    normalized = dict(report)
    normalized.update(
        {
            "schema": schema or "minecraft_like_local_baseline_v1",
            "profile": MINECRAFT_PROFILE,
            "interface_mode": "api_assisted",
            "seed": int(seed),
            "state_hash": state_hash.lower(),
            "rungs": normalized_rungs,
            **telemetry,
            "non_official": True,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "leaderboard_comparison": False,
            "not_cua_bench_official": True,
            "scoring_mode": "internal_scenario",
        }
    )
    return normalized


normalize_minecraft_seed_report = validate_minecraft_seed_report


def build_minecraft_sim_record(
    *,
    run_id: str | None = None,
    normalized_reports: Sequence[dict[str, Any]],
    seed_results: Sequence[dict[str, Any]],
    run_dir: Path | str,
    louis_vision_root: Path | str,
    seeds: Sequence[int],
    timeout_s: float = MINECRAFT_DEFAULT_TIMEOUT_S,
) -> dict[str, Any]:
    """Build the aggregate non-official record for a validated seed sweep."""
    reports = list(normalized_reports)
    if not reports:
        raise ValueError("cannot build a minecraft_like record without seed reports")
    report_seeds = [int(report["seed"]) for report in reports]
    expected_seeds = [int(seed) for seed in seeds]
    if report_seeds != expected_seeds:
        raise ValueError(
            f"seed report order mismatch: {report_seeds} != {expected_seeds}"
        )
    hashes = [str(report["state_hash"]) for report in reports]
    actions = [int(report["actions"]) for report in reports]
    ticks = sorted({int(report["tick"]) for report in reports})
    all_reached_13 = all(
        int(report.get("milestones_reached", 0)) == MINECRAFT_LADDER_LEN
        for report in reports
    )
    now = _now()
    root = Path(run_dir)
    record: dict[str, Any] = {
        "schema": MINECRAFT_SIM_SCHEMA,
        "run_id": run_id or "mclike-colab-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "created_at": now,
        "suite": "minecraft",
        "track": "local_minecraft_like_sim_baseline",
        "profile": MINECRAFT_PROFILE,
        "interface_mode": "api_assisted",
        "simulator": (
            "louis-vision/apps/vision/crates/sandbox-game "
            "(sandbox-game minecraft_like profile)"
        ),
        "simulator_root": str(louis_vision_root),
        "state": (
            "local_sim_target_met_not_official"
            if all_reached_13
            else "local_sim_partial_not_official"
        ),
        "non_official": True,
        "official": False,
        "official_score": None,
        "official_leaderboard": False,
        "leaderboard_comparison": False,
        "not_cua_bench_official": True,
        "scoring_mode": "internal_scenario",
        "parallel": False,
        "max_concurrency": 1,
        "sequential": True,
        "gpu_required": False,
        "cuda_required": False,
        "sidecar_required": False,
        "network_required": False,
        "timeout_s": float(timeout_s),
        "metrics": {
            "milestones_reached": MINECRAFT_LADDER_LEN if all_reached_13 else min(
                int(report.get("milestones_reached", 0)) for report in reports
            ),
            "ladder_len": MINECRAFT_LADDER_LEN,
            "supported_rungs": MINECRAFT_LADDER_LEN,
            "score_pct": 100.0 if all_reached_13 else min(
                float(report.get("score_pct", 0.0)) for report in reports
            ),
        },
        "seed_sweep": {
            "seeds": report_seeds,
            "count": len(report_seeds),
            "all_reached_13": all_reached_13,
            "unique_state_hashes": len(set(hashes)),
            "all_state_hashes_unique": len(set(hashes)) == len(hashes),
            "actions_min": min(actions),
            "actions_max": max(actions),
            "actions_mean": round(statistics.mean(actions), 3),
            "ticks": ticks,
            "reports_dir": str(root / "seed_reports"),
            "normalized_reports_dir": str(root / "normalized"),
        },
        "seed_results": [dict(row) for row in seed_results],
        "unsupported_rungs": [],
        "caveats": [
            (
                "LOCAL sandbox-game minecraft_like simulator baseline, "
                "api_assisted (reads the oracle block map); NOT vision_only and "
                "NOT an official CUA-bench Game trial."
            ),
            (
                "Score is the ordered-prefix fraction of the public 13-rung "
                "ladder (local simulator metric only); no leaderboard comparison."
            ),
            (
                "official=false, official_leaderboard=false, official_score=null, "
                "not_cua_bench_official=true: the official CUA-bench Game trial "
                "and native grader were not run."
            ),
        ],
    }
    return record


def _minecraft_failure(
    plan: dict[str, Any],
    *,
    seed_results: list[dict[str, Any]],
    seed: int | None,
    blocked: str,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    result = dict(plan)
    result.update(
        {
            "executed": True,
            "ok": False,
            "blocked": blocked,
            "reason": reason,
            "errors": [*plan.get("errors", []), reason],
            "seed_results": seed_results,
            "record": None,
            "ledger_written": False,
            "note": (
                "NON-OFFICIAL minecraft_like simulator sweep failed closed; "
                "no aggregate record was written and no official score was produced."
            ),
        }
    )
    if seed is not None:
        result["failed_seed"] = seed
    if extra:
        result.update(extra)
    return result


def run_minecraft_sim_sweep(
    *,
    execute: bool = False,
    louis_vision_root: Path | str | None = None,
    run_dir: Path | str | None = None,
    seeds: Iterable[int | str] | str | None = None,
    timeout_s: float = MINECRAFT_DEFAULT_TIMEOUT_S,
    ledger_path: Path | str | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Plan or execute the non-official minecraft_like seed sweep.

    ``execute=False`` is the safe default: no cargo/subprocess is invoked.
    ``execute=True`` runs each seed sequentially with
    ``cargo run --offline -p sandbox-game --example ladder_baseline -- --seed N --out PATH``
    using ``subprocess.run(..., shell=False, timeout=...)``.  Outputs are
    validated/normalized before the aggregate record is written.
    """
    plan = _minecraft_plan(
        louis_vision_root=louis_vision_root,
        run_dir=run_dir,
        seeds=seeds,
        timeout_s=timeout_s,
        env=env,
    )
    if not execute:
        return plan
    if not plan["ok"]:
        return plan

    run_root = Path(plan["run_dir"])
    seed_reports_dir = run_root / "seed_reports"
    normalized_dir = run_root / "normalized"
    seed_reports_dir.mkdir(parents=True, exist_ok=True)
    normalized_dir.mkdir(parents=True, exist_ok=True)
    environment = dict(env) if env is not None else dict(os.environ)
    apps_vision_root = Path(plan["louis_vision"]["apps_vision_root"])
    seed_results: list[dict[str, Any]] = []
    normalized_reports: list[dict[str, Any]] = []

    for command in plan["plan"]["commands"]:
        seed = int(command["seed"])
        argv = list(command["argv"])
        report_path = Path(command["report_path"])
        normalized_path = Path(command["normalized_path"])
        try:
            if report_path.exists():
                report_path.unlink()
        except OSError as exc:
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="seed_report_cleanup_failed",
                reason=f"could not remove stale seed report {report_path}: {exc}",
            )
        try:
            completed = subprocess.run(
                argv,
                cwd=str(apps_vision_root),
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=float(timeout_s),
                shell=False,
            )
        except subprocess.TimeoutExpired:
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="simulator_timeout",
                reason=f"seed {seed} simulator timed out after {timeout_s}s",
            )
        except OSError as exc:
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="cargo_launch_error",
                reason=(
                    f"seed {seed} cargo launch failed "
                    f"({type(exc).__name__}): {exc}"
                ),
            )
        if completed.returncode != 0:
            tail = (
                (completed.stderr or "") + "\n" + (completed.stdout or "")
            ).strip()[-1000:]
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="simulator_failed",
                reason=(
                    f"seed {seed} simulator exited {completed.returncode}: {tail}"
                ),
                extra={"returncode": completed.returncode},
            )
        if not report_path.is_file():
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="missing_seed_output",
                reason=(
                    f"seed {seed} simulator exited 0 but did not write "
                    f"{report_path}"
                ),
            )
        try:
            raw_report = json.loads(report_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="invalid_seed_output",
                reason=f"seed {seed} output is not valid JSON: {exc}",
            )
        try:
            normalized = validate_minecraft_seed_report(
                raw_report, expected_seed=seed
            )
        except ValueError as exc:
            return _minecraft_failure(
                plan,
                seed_results=seed_results,
                seed=seed,
                blocked="invalid_seed_report",
                reason=f"seed {seed} validation failed: {exc}",
            )
        atomic_write_json(report_path, normalized)
        atomic_write_json(normalized_path, normalized)
        seed_results.append(
            {
                "seed": seed,
                "status": "passed",
                "report_path": str(report_path),
                "normalized_path": str(normalized_path),
                "score_pct": normalized.get("score_pct"),
                "milestones_reached": normalized.get("milestones_reached"),
                "actions": normalized.get("actions"),
                "tick": normalized.get("tick"),
                "state_hash": normalized.get("state_hash"),
                "official": False,
                "official_score": None,
                "error": None,
            }
        )
        normalized_reports.append(normalized)

    run_id = "mclike-colab-" + datetime.now().strftime("%Y%m%dT%H%M%S")
    try:
        record = build_minecraft_sim_record(
            run_id=run_id,
            normalized_reports=normalized_reports,
            seed_results=seed_results,
            run_dir=run_root,
            louis_vision_root=plan["louis_vision_root"],
            seeds=plan["seeds"],
            timeout_s=timeout_s,
        )
    except ValueError as exc:
        return _minecraft_failure(
            plan,
            seed_results=seed_results,
            seed=None,
            blocked="invalid_seed_sweep",
            reason=str(exc),
        )
    summary_path = run_root / "summary.json"
    atomic_write_json(summary_path, record)
    ledger_destination = (
        Path(ledger_path).expanduser()
        if ledger_path is not None and str(ledger_path).strip()
        else run_root / "minecraft_sim_runs.jsonl"
    )
    ledger_destination.parent.mkdir(parents=True, exist_ok=True)
    with ledger_destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())

    result = dict(plan)
    result.update(
        {
            "executed": True,
            "ok": True,
            "blocked": None,
            "errors": [],
            "reason": None,
            "run_id": record["run_id"],
            "seed_results": seed_results,
            "record": record,
            "summary_path": str(summary_path),
            "ledger_path": str(ledger_destination),
            "ledger_written": True,
            "note": (
                "NON-OFFICIAL minecraft_like simulator sweep recorded; "
                "official=false, official_score=null, "
                "official_leaderboard=false, not_cua_bench_official=true."
            ),
        }
    )
    return result


# Short aliases used by callers/notebooks/tests.
osworld_local_plan = plan_osworld_local
osworld_local_run = run_osworld_local
plan_osworld_local_scenarios = plan_osworld_local
run_osworld_local_scenarios = run_osworld_local
plan_osworld_v21_local = plan_osworld_local
run_osworld_v21_local = run_osworld_local
execute_osworld_local = run_osworld_local
execute_osworld_v21_local = run_osworld_local
minecraft_sim_plan = plan_minecraft_sim_sweep
plan_minecraft_sim = plan_minecraft_sim_sweep
run_minecraft_sim = run_minecraft_sim_sweep
minecraft_like_sim_plan = plan_minecraft_sim_sweep
run_minecraft_like_sim = run_minecraft_sim_sweep
execute_minecraft_sim_sweep = run_minecraft_sim_sweep

__all__ = [
    "NONOFFICIAL_SCHEMA",
    "OSWORLD_LOCAL_SCHEMA",
    "MINECRAFT_SIM_SCHEMA",
    "LOUIS_VISION_ROOT_ENV",
    "LOUIS_VISION_APPS_VISION_REL",
    "MINECRAFT_EXAMPLE_REL",
    "MINECRAFT_PROFILE",
    "MINECRAFT_LADDER_LEN",
    "MINECRAFT_REQUIRED_RUNGS",
    "MINECRAFT_DEFAULT_SEEDS",
    "MINECRAFT_DEFAULT_TIMEOUT_S",
    "MINECRAFT_SIM_COMMAND_PREFIX",
    "plan_osworld_local",
    "run_osworld_local",
    "run_local_scenarios",
    "osworld_local_plan",
    "osworld_local_run",
    "plan_osworld_local_scenarios",
    "run_osworld_local_scenarios",
    "plan_osworld_v21_local",
    "run_osworld_v21_local",
    "execute_osworld_local",
    "execute_osworld_v21_local",
    "parse_seed_spec",
    "normalize_seeds",
    "resolve_louis_vision_root",
    "inspect_louis_vision_checkout",
    "plan_minecraft_sim_sweep",
    "run_minecraft_sim_sweep",
    "minecraft_sim_plan",
    "plan_minecraft_sim",
    "run_minecraft_sim",
    "minecraft_like_sim_plan",
    "run_minecraft_like_sim",
    "execute_minecraft_sim_sweep",
    "validate_minecraft_seed_report",
    "normalize_minecraft_seed_report",
    "build_minecraft_sim_record",
]
