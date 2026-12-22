#!/usr/bin/env python3
"""Run the non-official minecraft_like simulator seed sweep on Colab/Linux.

Plan-first (``--execute`` defaults to False; no cargo is invoked in plan mode).
Uses the sibling ``louis-vision`` checkout (``--louis-vision-root`` or
``BENCHLOOP_LOUIS_VISION_ROOT``) and its ``apps/vision`` ``sandbox-game``
example ``ladder_baseline`` sequentially via subprocess (shell=False, timeout,
no GPU/network/sidecar requirement).  Results are NOT official CUA-bench Game
scores: ``official=false``, ``official_score=null``,
``official_leaderboard=false``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.nonofficial import (  # noqa: E402
    LOUIS_VISION_ROOT_ENV,
    MINECRAFT_DEFAULT_SEEDS,
    MINECRAFT_DEFAULT_TIMEOUT_S,
    parse_seed_spec,
    run_minecraft_sim_sweep,
)


def _selected_seeds(args: argparse.Namespace) -> list[int] | None:
    values: list[int] = []
    if args.seeds:
        values.extend(parse_seed_spec(args.seeds))
    if args.seed:
        values.extend(int(value) for value in args.seed)
    return values or None


def _print_human(result: dict) -> None:
    print(
        "NON-OFFICIAL minecraft_like simulator baseline "
        "(NOT official CUA-bench Game; local simulator only)"
    )
    print(
        f"official={json.dumps(result.get('official'))} "
        f"official_score={json.dumps(result.get('official_score'))} "
        f"official_leaderboard={json.dumps(result.get('official_leaderboard'))} "
        f"not_cua_bench_official={json.dumps(result.get('not_cua_bench_official'))} "
        f"scoring_mode={result.get('scoring_mode')}"
    )
    print(
        f"executed={json.dumps(result.get('executed'))} "
        f"ok={json.dumps(result.get('ok'))} "
        f"blocked={json.dumps(result.get('blocked'))} "
        f"seed_count={result.get('seed_count')} run_dir={result.get('run_dir')}"
    )
    print(
        f"parallel={json.dumps(result.get('parallel'))} "
        f"max_concurrency={result.get('max_concurrency')} "
        f"gpu_required={json.dumps(result.get('gpu_required'))} "
        f"cuda_required={json.dumps(result.get('cuda_required'))} "
        f"sidecar_required={json.dumps(result.get('sidecar_required'))} "
        f"network_required={json.dumps(result.get('network_required'))}"
    )
    if result.get("reason"):
        print(f"reason={result.get('reason')}")
    plan = result.get("plan") or {}
    if not result.get("executed"):
        print("plan_only=true no cargo run until --execute is passed")
        print(f"louis_vision_root={result.get('louis_vision_root')} ({result.get('louis_vision_root_source')})")
        print(f"simulator_cwd={plan.get('apps_vision_root')}")
        print(f"simulator_entrypoint={plan.get('simulator_entrypoint')}")
        print(f"seeds={result.get('seeds')}")
        commands = plan.get("commands") or []
        if commands:
            print(f"command_template={' '.join(commands[0]['argv'][:-4])} --seed <N> --out <PATH>")
        else:
            print("commands=[] (blocked before planning cargo commands)")
    else:
        print(
            f"summary_path={result.get('summary_path')} "
            f"ledger_path={result.get('ledger_path')} "
            f"run_id={result.get('run_id')}"
        )
        record = result.get("record") or {}
        sweep = record.get("seed_sweep") or {}
        print(
            f"seeds={sweep.get('seeds')} count={sweep.get('count')} "
            f"all_reached_13={sweep.get('all_reached_13')} "
            f"unique_state_hashes={sweep.get('unique_state_hashes')}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--execute",
        action="store_true",
        default=False,
        help="actually invoke cargo/simulator per seed (default: plan only)",
    )
    parser.add_argument(
        "--louis-vision-root",
        type=Path,
        default=None,
        help=(
            "sibling louis-vision checkout root "
            f"(default: ${LOUIS_VISION_ROOT_ENV} or ../louis-vision)"
        ),
    )
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument(
        "--seeds",
        default=None,
        help=(
            "comma/range seed list, e.g. '1-30,20261222' "
            f"(default: 1..30 + 20261222, {len(MINECRAFT_DEFAULT_SEEDS)} seeds)"
        ),
    )
    parser.add_argument(
        "--seed",
        action="append",
        default=[],
        help="explicit seed (repeatable; overrides default seed list)",
    )
    parser.add_argument("--timeout", type=float, default=MINECRAFT_DEFAULT_TIMEOUT_S)
    parser.add_argument(
        "--ledger",
        type=Path,
        default=None,
        help="optional aggregate JSONL ledger path (default: <run-dir>/minecraft_sim_runs.jsonl)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = run_minecraft_sim_sweep(
        execute=args.execute,
        louis_vision_root=args.louis_vision_root,
        run_dir=args.run_dir,
        seeds=_selected_seeds(args),
        timeout_s=args.timeout,
        ledger_path=args.ledger,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
