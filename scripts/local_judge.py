#!/usr/bin/env python3
"""Public-dev-only unofficial judge experiment (never an official score)."""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.local_judge import (  # noqa: E402
    PUBLIC_DEV_SUITES,
    command_from_env,
    public_dev_task_ids,
    record_local_judgment,
    run_local_judge,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True, choices=list(PUBLIC_DEV_SUITES))
    parser.add_argument("--task", help="public dev task id")
    parser.add_argument("--answer", type=Path, help="answer text/markdown file")
    parser.add_argument(
        "--backend", choices=["conversation", "command"], default="conversation"
    )
    parser.add_argument(
        "--command",
        help="non-interactive JSON-producing command; defaults to LOCAL_JUDGE_COMMAND",
    )
    parser.add_argument("--command-label", default="local-command")
    parser.add_argument("--verdict", choices=["pass", "fail"])
    parser.add_argument("--score", type=float)
    parser.add_argument("--evidence", default="")
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--list", action="store_true", help="list public dev task ids")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.list:
        for task_id in sorted(public_dev_task_ids(args.suite)):
            print(task_id)
        return 0
    if not args.task or not args.answer:
        parser.error("--task and --answer are required unless --list is used")

    answer_text = args.answer.read_text(encoding="utf-8")
    if args.backend == "command":
        command = shlex.split(args.command) if args.command else command_from_env()
        if not command:
            parser.error(
                "command backend needs --command or LOCAL_JUDGE_COMMAND "
                "(non-interactive JSON-producing invocation)"
            )
        record = run_local_judge(
            suite=args.suite,
            task_id=args.task,
            answer_text=answer_text,
            command=command,
            command_label=args.command_label,
            timeout_s=args.timeout,
            answer_ref=str(args.answer),
        )
    else:
        if not args.verdict:
            parser.error("conversation backend requires --verdict pass|fail")
        record = record_local_judgment(
            suite=args.suite,
            task_id=args.task,
            answer_text=answer_text,
            judge_backend="conversation",
            verdict=args.verdict,
            score=args.score,
            evidence=args.evidence,
            answer_ref=str(args.answer),
        )

    if args.json:
        print(json.dumps(record, ensure_ascii=False, indent=2))
    else:
        print(
            f"{record['judgment_id']} {record['suite']} {record['task_id']} "
            f"verdict={record['verdict']} score={record['score']} "
            f"official={record['official']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())