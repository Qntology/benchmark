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
from benchloop.colab.runners import (  # noqa: E402
    load_task_ids,
    run_scorer_shard,
    task_ids_for_suite,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=["mind2web2", "online-mind2web"])
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--agent-name", required=True)
    parser.add_argument(
        "--task-ids",
        type=Path,
        help="JSON/JSONL/text task ids; required for official Mind2Web2 private tasks",
    )
    parser.add_argument("--answers-per-task", type=int, default=1)
    parser.add_argument("--shard-size", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=1800.0)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="actually call the official scorer (requires API key/artifacts)",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    store = RunStore(args.run_dir)
    task_ids = (
        load_task_ids(args.task_ids)
        if args.task_ids
        else task_ids_for_suite(args.suite)
    )
    result = run_scorer_shard(
        store,
        suite=args.suite,
        task_ids=task_ids,
        artifacts_root=args.run_dir,
        agent_name=args.agent_name,
        answers_per_task=args.answers_per_task,
        shard_size=args.shard_size,
        execute=args.execute,
        env=os.environ if args.execute else None,
        timeout_s=args.timeout,
    )
    if args.json or not args.execute:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for row in result["results"]:
            print(f"{row['task_id']:<40} {row['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())