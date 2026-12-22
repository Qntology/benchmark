#!/usr/bin/env python3
"""Online-Mind2Web v2 official helper (plan-first; no bundled browser agent).

Actions:
  prepare-manifest   validate supplied 300 ids -> task_ids.json + shard_plan.json
  plan-shards        print the 300-task / 6-shard (50 each) plan
  rollout            generic command bridge -> trajectories/<task>/result.json
  score-shard        one WebJudge invocation for a shard/whole-directory
  package-submission package full 300-task verified submission.zip
  finalize           validate full raw output/evidence and record official score
  gate               print the official prerequisite gate report

All actions default to dry-run/plan mode (no --execute) and never fabricate
an agent, task id, dataset revision, reference length, API key or score.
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
from benchloop.colab.online_official import (  # noqa: E402
    ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    build_online_shard_plan,
    check_online_mind2web_official_prerequisites,
    finalize_online_mind2web_official_run,
    load_online_catalog_task_ids,
    load_run_online_official_task_manifest,
    package_online_mind2web_full_submission,
    prepare_online_official_task_manifest,
    resolve_online_reference_lengths,
)
from benchloop.colab.online_rollout import run_online_mind2web_rollout  # noqa: E402
from benchloop.colab.runners import run_scorer_shard  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "prepare-manifest",
            "plan-shards",
            "rollout",
            "score-shard",
            "package-submission",
            "finalize",
            "gate",
        ],
    )
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=None)
    parser.add_argument("--coverage", default=None, help="Online coverage: full (300)")
    parser.add_argument("--agent-name", default=None)
    parser.add_argument("--agent-command", default=None)
    parser.add_argument("--shard-index", type=int, default=None, help="0..5")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--reference-lengths", type=Path, default=None)
    parser.add_argument("--raw-output", type=Path, default=None)
    parser.add_argument("--trajectories-root", type=Path, default=None)
    parser.add_argument("--submission-output", type=Path, default=None)
    parser.add_argument(
        "--clean-egress-ok",
        action="store_true",
        help="explicit clean-egress/live-web attestation (no network probe performed)",
    )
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
        (manifest.get("agent") or {}).get("name")
        if isinstance(manifest.get("agent"), dict)
        else None
    )
    environment = dict(os.environ)
    if args.clean_egress_ok:
        environment["BENCHLOOP_ONLINE_CLEAN_EGRESS_OK"] = "1"

    if args.action == "prepare-manifest":
        if args.manifest is None:
            parser.error("prepare-manifest requires --manifest")
        result = prepare_online_official_task_manifest(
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
    if args.action == "plan-shards":
        if args.manifest is not None:
            result = prepare_online_official_task_manifest(
                args.manifest, args.run_dir, coverage=args.coverage
            )
        else:
            try:
                result = load_run_online_official_task_manifest(
                    args.run_dir, coverage=args.coverage
                )
            except ValueError:
                ids = load_online_catalog_task_ids()
                result = {
                    "schema": "online_mind2web_official_manifest_v1",
                    "suite": "online-mind2web",
                    "coverage": "full_300",
                    "task_count": len(ids),
                    "task_ids": ids,
                    "shard_plan": build_online_shard_plan(ids, source="online task catalog"),
                }
        print(json.dumps(result["shard_plan"], ensure_ascii=False, indent=2))
        return 0
    if args.action == "rollout":
        if not agent_name:
            parser.error("rollout requires --agent-name or manifest agent.name")
        task_ids = None
        if args.shard_index is not None:
            official = load_run_online_official_task_manifest(
                args.run_dir, coverage=args.coverage
            )
            shards = official["shard_plan"]["shards"]
            if not 0 <= args.shard_index < len(shards):
                parser.error(f"shard-index out of range 0..{len(shards) - 1}")
            task_ids = shards[args.shard_index]["task_ids"]
        result = run_online_mind2web_rollout(
            args.run_dir,
            agent_name=agent_name,
            task_ids=task_ids,
            command=args.agent_command,
            env=environment,
            timeout_s=args.timeout,
            execute=args.execute,
            expected_reference_lengths=args.reference_lengths,
            coverage=args.coverage,
            clean_egress_ok=True if args.clean_egress_ok else None,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "score-shard":
        if not agent_name:
            parser.error("score-shard requires --agent-name or manifest agent.name")
        official = load_run_online_official_task_manifest(
            args.run_dir, coverage=args.coverage
        )
        shards = official["shard_plan"]["shards"]
        if args.shard_index is not None:
            if not 0 <= args.shard_index < len(shards):
                parser.error(f"shard-index out of range 0..{len(shards) - 1}")
            task_ids = shards[args.shard_index]["task_ids"]
        else:
            task_ids = official["task_ids"]
        reference_lengths = resolve_online_reference_lengths(
            explicit=args.reference_lengths,
            env=environment,
            manifest=manifest,
        )
        result = run_scorer_shard(
            store,
            suite="online-mind2web",
            task_ids=task_ids,
            artifacts_root=args.run_dir,
            agent_name=agent_name,
            answers_per_task=ONLINE_MIND2WEB_ANSWERS_PER_TASK,
            shard_size=len(task_ids),
            execute=args.execute,
            env=environment if args.execute else None,
            timeout_s=args.timeout,
            expected_reference_lengths=reference_lengths,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "package-submission":
        result = package_online_mind2web_full_submission(
            args.run_dir,
            output_path=args.submission_output,
            expected_reference_lengths=args.reference_lengths,
            env=environment,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "finalize":
        result = finalize_online_mind2web_official_run(
            store,
            agent_name=agent_name,
            trajectories_root=args.trajectories_root,
            raw_output_path=args.raw_output,
            expected_reference_lengths=args.reference_lengths,
            env=environment,
            execute=args.execute,
            coverage=args.coverage,
            clean_egress_ok=True if args.clean_egress_ok else None,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    if args.action == "gate":
        result = check_online_mind2web_official_prerequisites(
            store,
            agent_name=agent_name,
            env=environment,
            expected_reference_lengths=args.reference_lengths,
            require_reference_lengths=True,
            require_clean_egress=True,
            require_benchmark_clean=True,
            require_full_coverage=True,
            coverage=args.coverage,
            clean_egress_ok=True if args.clean_egress_ok else None,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
