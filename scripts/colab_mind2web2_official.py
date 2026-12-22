#!/usr/bin/env python3
"""Mind2Web 2 official pilot helper (plan-first; no bundled agent/credentials).

Actions:
  prepare-manifest  validate supplied private-120/full-130 ids -> task_ids.json + shard_plan.json
  rollout           generic command bridge -> answers/<agent>/<task>/answer_1..3.md
  score-shard       plan/execute one 7-shard plan shard through the fail-closed gate
  finalize          validate full summary/evidence and record official score
  gate              print the official prerequisite gate report

All actions default to dry-run/plan mode (no execute flag) and never fabricate
an agent, task id, API key or official score.
"""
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
    check_mind2web2_official_prerequisites,
    finalize_mind2web2_official_run,
    load_run_official_task_manifest,
    prepare_official_task_manifest,
)
from benchloop.colab.mind2web2_rollout import run_mind2web2_rollout  # noqa: E402
from benchloop.colab.runners import run_scorer_shard  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["prepare-manifest", "rollout", "score-shard", "finalize", "gate"],
    )
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--coverage", default=None, help="private (120) or full (130)")
    parser.add_argument("--agent-name", default=None)
    parser.add_argument("--agent-command", default=None)
    parser.add_argument("--shard-index", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="perform subprocess/scorer/record actions (default: plan/validate only)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    store = RunStore(args.run_dir)
    manifest = store.load_manifest() if store.manifest_path.is_file() else {}
    agent_name = args.agent_name or (
        (manifest.get("agent") or {}).get("name") if isinstance(manifest.get("agent"), dict) else None
    )
    if args.action == "prepare-manifest":
        if args.manifest is None:
            parser.error("prepare-manifest requires --manifest")
        result = prepare_official_task_manifest(
            args.manifest, args.run_dir, coverage=args.coverage
        )
        if store.manifest_path.is_file():
            store.update_manifest(
                official_task_manifest={
                    "coverage": result["coverage"],
                    "task_count": result["task_count"],
                    "task_ids": result["task_ids"],
                    "source": result["source"],
                    "source_sha256": result["source_sha256"],
                    "shard_plan": result["shard_plan"],
                    "task_ids_sha256": result.get("task_ids_sha256"),
                    "shard_plan_sha256": result.get("shard_plan_sha256"),
                }
            )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "rollout":
        if not agent_name:
            parser.error("rollout requires --agent-name or manifest agent.name")
        task_ids = None
        if args.shard_index is not None:
            official = load_run_official_task_manifest(args.run_dir, coverage=args.coverage)
            shards = official["shard_plan"]["shards"]
            if not 0 <= args.shard_index < len(shards):
                parser.error(f"shard-index out of range 0..{len(shards) - 1}")
            task_ids = shards[args.shard_index]["task_ids"]
        result = run_mind2web2_rollout(
            args.run_dir,
            agent_name=agent_name,
            task_ids=task_ids,
            command=args.agent_command,
            env=os.environ,
            timeout_s=args.timeout,
            execute=args.execute,
            coverage=args.coverage,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "score-shard":
        if not agent_name:
            parser.error("score-shard requires --agent-name or manifest agent.name")
        official = load_run_official_task_manifest(args.run_dir, coverage=args.coverage)
        shards = official["shard_plan"]["shards"]
        if args.shard_index is not None:
            if not 0 <= args.shard_index < len(shards):
                parser.error(f"shard-index out of range 0..{len(shards) - 1}")
            task_ids = shards[args.shard_index]["task_ids"]
        else:
            task_ids = official["task_ids"]
        result = run_scorer_shard(
            store,
            suite="mind2web2",
            task_ids=task_ids,
            artifacts_root=args.run_dir,
            agent_name=agent_name,
            answers_per_task=MIND2WEB2_ANSWERS_PER_TASK,
            shard_size=MIND2WEB2_MAX_SHARD_SIZE,
            execute=args.execute,
            env=os.environ if args.execute else None,
            timeout_s=args.timeout,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "finalize":
        result = finalize_mind2web2_official_run(
            store,
            agent_name=agent_name,
            env=os.environ,
            execute=args.execute,
            coverage=args.coverage,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "gate":
        result = check_mind2web2_official_prerequisites(
            store,
            agent_name=agent_name,
            env=os.environ,
            coverage=args.coverage,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
