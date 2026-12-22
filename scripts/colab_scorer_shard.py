#!/usr/bin/env python3
"""Plan or execute one official-scorer shard for the Colab track."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.checkpoint import RunStore  # noqa: E402
from benchloop.colab.mind2web2_official import (  # noqa: E402
    MIND2WEB2_ANSWERS_PER_TASK,
    MIND2WEB2_MAX_SHARD_SIZE,
    load_run_official_task_manifest,
    prepare_official_task_manifest,
)
from benchloop.colab.online_official import (  # noqa: E402
    ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    build_online_shard_plan,
    load_run_online_official_task_manifest,
    prepare_online_official_task_manifest,
    resolve_online_reference_lengths,
)
from benchloop.colab.runners import (  # noqa: E402
    load_task_ids,
    run_scorer_shard,
    task_ids_for_suite,
)


def _mind2web2_task_ids(args: argparse.Namespace, run_dir: Path) -> list[str]:
    source = args.official_manifest or args.task_ids
    if source is not None:
        try:
            prepared = prepare_official_task_manifest(
                source, run_dir, coverage=args.coverage
            )
        except ValueError:
            if args.execute:
                raise
            # Plan-only diagnostics may inspect an arbitrary subset; execution
            # always requires the validated private-120/full-130 manifest.
            return load_task_ids(source)
        if args.shard_index is not None:
            shards = prepared["shard_plan"]["shards"]
            if not 0 <= args.shard_index < len(shards):
                raise ValueError(
                    f"shard_index {args.shard_index} out of range 0..{len(shards) - 1}"
                )
            return list(shards[args.shard_index]["task_ids"])
        return list(prepared["task_ids"])
    try:
        manifest = load_run_official_task_manifest(run_dir, coverage=args.coverage)
    except ValueError:
        if args.execute:
            raise
        return task_ids_for_suite("mind2web2")
    if args.shard_index is not None:
        shards = manifest["shard_plan"]["shards"]
        if not 0 <= args.shard_index < len(shards):
            raise ValueError(
                f"shard_index {args.shard_index} out of range 0..{len(shards) - 1}"
            )
        return list(shards[args.shard_index]["task_ids"])
    return list(manifest["task_ids"])


def _select_online_shard(plan: dict, shard_index: int | None) -> list[str]:
    if shard_index is None:
        return list(plan["task_ids"])
    shards = plan["shard_plan"]["shards"]
    if not 0 <= shard_index < len(shards):
        raise ValueError(
            f"shard_index {shard_index} out of range 0..{len(shards) - 1}"
        )
    return list(shards[shard_index]["task_ids"])


def _online_task_ids(args: argparse.Namespace, run_dir: Path) -> list[str]:
    source = args.official_manifest or args.task_ids
    if source is not None:
        try:
            prepared = prepare_online_official_task_manifest(
                source, run_dir, coverage=args.coverage
            )
        except ValueError:
            if args.execute:
                raise
            ids = load_task_ids(source)
            if args.shard_index is None:
                return ids
            if len(ids) == 300:
                plan = build_online_shard_plan(ids, source=str(source))
                shards = plan["shards"]
                if not 0 <= args.shard_index < len(shards):
                    raise ValueError(
                        f"shard_index {args.shard_index} out of range 0..{len(shards) - 1}"
                    )
                return list(shards[args.shard_index]["task_ids"])
            if args.shard_index == 0:
                return ids
            raise ValueError("shard-index requires a 300-task plan")
        return _select_online_shard(prepared, args.shard_index)
    try:
        manifest = load_run_online_official_task_manifest(
            run_dir, coverage=args.coverage
        )
    except ValueError:
        if args.execute:
            raise
        ids = task_ids_for_suite("online-mind2web")
        if args.shard_index is not None:
            plan = build_online_shard_plan(ids, source="online task catalog")
            shards = plan["shards"]
            if not 0 <= args.shard_index < len(shards):
                raise ValueError(
                    f"shard_index {args.shard_index} out of range 0..{len(shards) - 1}"
                )
            return list(shards[args.shard_index]["task_ids"])
        return ids
    return _select_online_shard(manifest, args.shard_index)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=["mind2web2", "online-mind2web"])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--agent-name", required=True)
    parser.add_argument(
        "--task-ids",
        type=Path,
        help="JSON/JSONL/text task ids; official manifest for Mind2Web2/Online-Mind2Web",
    )
    parser.add_argument(
        "--official-manifest",
        type=Path,
        help="validated official task-ID manifest (Mind2Web2 120/130 or Online 300)",
    )
    parser.add_argument(
        "--coverage",
        default=None,
        help="Mind2Web2 private/full; Online full (300)",
    )
    parser.add_argument(
        "--shard-index",
        type=int,
        default=None,
        help="Mind2Web2 shard index 0..6 (7 shards); Online 0..5 (6 shards x 50)",
    )
    parser.add_argument("--answers-per-task", type=int, default=None)
    parser.add_argument("--shard-size", type=int, default=None)
    parser.add_argument(
        "--reference-lengths",
        type=Path,
        default=None,
        help="Online-Mind2Web expected human reference lengths JSON/JSONL",
    )
    parser.add_argument("--timeout", type=float, default=1800.0)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="actually call the official scorer (requires API key/artifacts/gates)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    store = RunStore(args.run_dir)
    expected_reference_lengths = None
    if args.suite == "mind2web2":
        task_ids = _mind2web2_task_ids(args, args.run_dir)
        answers_per_task = args.answers_per_task or MIND2WEB2_ANSWERS_PER_TASK
        shard_size = args.shard_size or MIND2WEB2_MAX_SHARD_SIZE
    else:
        task_ids = _online_task_ids(args, args.run_dir)
        answers_per_task = args.answers_per_task or ONLINE_MIND2WEB_ANSWERS_PER_TASK
        # Upstream has no task filter: invoke once for this shard/whole dir.
        shard_size = args.shard_size or len(task_ids)
        expected_reference_lengths = resolve_online_reference_lengths(
            explicit=args.reference_lengths,
            env=os.environ,
        )
    result = run_scorer_shard(
        store,
        suite=args.suite,
        task_ids=task_ids,
        artifacts_root=args.run_dir,
        agent_name=args.agent_name,
        answers_per_task=answers_per_task,
        shard_size=shard_size,
        execute=args.execute,
        env=os.environ if args.execute else None,
        timeout_s=args.timeout,
        expected_reference_lengths=expected_reference_lengths,
    )
    if args.json or not args.execute:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for row in result.get("results", []):
            print(f"{row['task_id']:<40} {row['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
