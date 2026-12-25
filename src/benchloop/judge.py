"""Ask premium-discount's judge, so that the harness and the projects decide with one calculation.

The program is ``cargo build --release -p premium-discount-eval --bin judge`` in the checkout that the profile
names, or ``PD_JUDGE``. There is no replacement when it is missing: a decision without the judge is refused.
"""
from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT


class JudgeMissing(ValueError):
    """premium-discount's judge is not built on this machine, or it could not answer."""


def program(base: Path = REPO_ROOT) -> Path:
    if os.environ.get("PD_JUDGE"):
        file = Path(os.environ["PD_JUDGE"])
    else:
        repo = Path(json.loads((base / "projects" / "premium-discount.json").read_text(encoding="utf-8"))["repo"])
        file = repo / "target" / "release" / ("judge.exe" if os.name == "nt" else "judge")
    if not file.is_file():
        raise JudgeMissing(f"premium-discount's judge is not at {file}; build it with cargo build --release -p premium-discount-eval --bin judge")
    return file


def ask(questions: Iterable[Mapping[str, Any]], judge: Path | None = None) -> list[dict[str, Any]]:
    """One answer per question. A question the judge cannot answer raises; it is never guessed."""
    lines = [json.dumps(question, ensure_ascii=False) for question in questions]
    run = subprocess.run([str(judge or program())], input="\n".join(lines) + "\n", capture_output=True, encoding="utf-8")
    answers = [json.loads(line) for line in run.stdout.splitlines()]
    if run.returncode or len(answers) != len(lines):
        raise JudgeMissing(f"the judge stopped after {len(answers)} of {len(lines)} answers: {run.stderr[-300:]}")
    wrong = [answer["error"] for answer in answers if "error" in answer]
    if wrong:
        raise JudgeMissing(f"the judge cannot answer {len(wrong)} of {len(lines)} questions: {wrong[0]}")
    return answers
