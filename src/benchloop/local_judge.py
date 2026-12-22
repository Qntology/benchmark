"""Public-dev-only unofficial judge experiments.

This is the **local track** counterpart of the official LLM judges.  It exists
so a developer can try a conversation judge or a local command backend (for
example an OpenCode CLI wrapper) on public development tasks without touching
official scoring:

- only public dev task ids are accepted (Mind2Web 2 public dev catalog and the
  reviewed Online-Mind2Web public reference subset);
- every record is ``official:false`` / ``official_score:null``;
- private/gated tasks are rejected before a backend is invoked;
- command backends run without a shell, with a timeout, and receive the prompt
  on stdin.  The command itself is never stored (only a label and hash).

It is NOT a replacement for the official Mind2Web 2 or WebJudge APIs.
"""
from __future__ import annotations

import hashlib
import json
import os
import shlex
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .loop_record import record_execution, run_events_path_for
from .manifest import REPO_ROOT
from .tasks import load_catalog
from .upstream_guard import eval_reference_date, sanitize_answer_for_judge

LOCAL_JUDGE_LOG = REPO_ROOT / "ledger" / "local_judge_runs.jsonl"
ONLINE_SCENARIOS = REPO_ROOT / "suites" / "online-mind2web" / "local_scenarios.json"

PUBLIC_DEV_SUITES = ("mind2web2", "online-mind2web")


class LocalJudgeError(ValueError):
    """Raised when a public-dev judge request is invalid or fails."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def public_dev_task_ids(suite: str) -> set[str]:
    """Return the public development ids allowed for unofficial judging."""
    if suite == "mind2web2":
        return {task["id"] for task in load_catalog("mind2web2").get("tasks", [])}
    if suite == "online-mind2web":
        if not ONLINE_SCENARIOS.is_file():
            return set()
        document = json.loads(ONLINE_SCENARIOS.read_text(encoding="utf-8"))
        return {row["task_id"] for row in document.get("scenarios", [])}
    return set()


def public_dev_instruction(suite: str, task_id: str) -> str | None:
    if suite == "mind2web2":
        for task in load_catalog("mind2web2").get("tasks", []):
            if task["id"] == task_id:
                return task.get("instruction") or task.get("task_description")
        return None
    if suite == "online-mind2web":
        document = json.loads(ONLINE_SCENARIOS.read_text(encoding="utf-8"))
        for row in document.get("scenarios", []):
            if row["task_id"] == task_id:
                return row.get("instruction")
    return None


def ensure_public_dev(suite: str, task_id: str) -> None:
    """Reject private/gated/unknown tasks before any backend is invoked."""
    if suite not in PUBLIC_DEV_SUITES:
        raise LocalJudgeError(
            f"suite {suite!r} is not enabled for public-dev judging "
            f"(allowed: {', '.join(PUBLIC_DEV_SUITES)})"
        )
    if task_id not in public_dev_task_ids(suite):
        raise LocalJudgeError(
            f"task {task_id!r} is not in the public dev subset for {suite}; "
            "private/gated tasks must never be sent to a local judge"
        )


def build_judge_prompt(
    suite: str,
    task_id: str,
    answer_text: str,
    *,
    instruction: str | None = None,
) -> str:
    ensure_public_dev(suite, task_id)
    task_text = instruction or public_dev_instruction(suite, task_id) or ""
    # Checklist §3.2: the answer is untrusted input.  Wrap it in an explicit
    # boundary and flag/escape prompt-injection patterns before it reaches a
    # judge backend.  Also freeze the evaluation reference date so relative
    # time-window rubrics do not drift with the wall clock.
    sanitized = sanitize_answer_for_judge(answer_text)
    if sanitized["blocked"]:
        raise LocalJudgeError(
            "answer contains prompt-injection patterns: "
            + ", ".join(sanitized["flags"])
        )
    reference_date = eval_reference_date(suite)
    return (
        "You are an unofficial development judge. Evaluate the answer against "
        "the public task below. Return ONLY a JSON object with keys: "
        'verdict ("pass" or "fail"), score (0.0-1.0), evidence (string).\n\n'
        f"Suite: {suite}\nTask ID: {task_id}\n"
        f"Evaluation reference date: {reference_date.isoformat()}\n"
        f"Task: {task_text}\n\n"
        f"Answer:\n{sanitized['text']}\n"
    )


def _parse_verdict(payload: dict[str, Any]) -> tuple[str, float, str]:
    verdict = str(payload.get("verdict", "")).lower()
    if verdict not in {"pass", "fail"}:
        raise LocalJudgeError("judge output verdict must be 'pass' or 'fail'")
    raw_score = payload.get("score")
    score = (1.0 if verdict == "pass" else 0.0) if raw_score is None else float(raw_score)
    if not 0.0 <= score <= 1.0:
        raise LocalJudgeError("judge output score must be between 0 and 1")
    evidence = str(payload.get("evidence") or payload.get("rationale") or "")
    return verdict, score, evidence


def run_command_judge(
    command: Sequence[str],
    prompt: str,
    *,
    timeout_s: float = 120.0,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a local command judge and parse its JSON verdict.

    The command is executed without a shell.  The prompt is passed on stdin so
    task/answer text does not appear in the process argument list.
    """
    argv = [str(part) for part in command if str(part)]
    if not argv:
        raise LocalJudgeError("command backend requires a non-empty command")
    try:
        completed = subprocess.run(
            argv,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            env=env,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise LocalJudgeError(f"command judge timed out after {timeout_s}s") from exc
    except OSError as exc:
        raise LocalJudgeError(f"command judge failed to start: {exc}") from exc
    if completed.returncode != 0:
        tail = (completed.stderr or "")[-1000:]
        raise LocalJudgeError(
            f"command judge exited {completed.returncode}: {tail}"
        )
    stdout = (completed.stdout or "").strip()
    start, end = stdout.find("{"), stdout.rfind("}")
    if start < 0 or end < start:
        raise LocalJudgeError("command judge did not return a JSON object")
    try:
        payload = json.loads(stdout[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LocalJudgeError(f"command judge returned invalid JSON: {exc}") from exc
    verdict, score, evidence = _parse_verdict(payload)
    return {"verdict": verdict, "score": score, "evidence": evidence}


def command_from_env(name: str = "LOCAL_JUDGE_COMMAND") -> list[str] | None:
    """Read an explicitly configured command backend (e.g. OpenCode wrapper).

    There is deliberately no default command: the caller must provide the
    non-interactive, JSON-producing invocation for their installed CLI.
    """
    raw = os.environ.get(name)
    if not raw:
        return None
    return shlex.split(raw)


def record_local_judgment(
    *,
    suite: str,
    task_id: str,
    answer_text: str,
    judge_backend: str,
    verdict: str,
    score: float | None = None,
    evidence: str = "",
    answer_ref: str | None = None,
    command_label: str | None = None,
    command: Sequence[str] | None = None,
    extra: dict[str, Any] | None = None,
    path: Path | str | None = None,
    run_events_path: Path | str | None = None,
) -> dict[str, Any]:
    """Append one unofficial public-dev judgment to the local ledger.

    The legacy ``ledger/local_judge_runs.jsonl`` record shape is preserved and
    the same execution is also routed through ``loop_record.record_execution``
    as an L5_CALIBRATED_JUDGE run event.  When an explicit temp ``path`` is
    supplied, the run event goes to a sibling ``run_events.jsonl`` unless
    ``run_events_path`` is given.
    """
    ensure_public_dev(suite, task_id)
    verdict = verdict.lower()
    if verdict not in {"pass", "fail"}:
        raise LocalJudgeError("verdict must be 'pass' or 'fail'")
    final_score = (1.0 if verdict == "pass" else 0.0) if score is None else float(score)
    if not 0.0 <= final_score <= 1.0:
        raise LocalJudgeError("score must be between 0 and 1")
    created_at = _now()
    record = {
        "judgment_id": f"localjudge-{datetime.now().strftime('%Y%m%dT%H%M%S')}-{task_id[:8]}",
        "suite": suite,
        "task_id": task_id,
        "public_dev": True,
        "official": False,
        "official_score": None,
        "judge_backend": judge_backend,
        "verdict": verdict,
        "score": final_score,
        "success": final_score >= 1.0,
        "evidence": evidence,
        "answer_sha256": _sha256_text(answer_text),
        "answer_ref": answer_ref,
        "command_label": command_label,
        "command_sha256": (
            _sha256_text("\x00".join(str(part) for part in command))
            if command
            else None
        ),
        "created_at": created_at,
    }
    if extra:
        protected = {"official", "official_score", "public_dev", "suite", "task_id"}
        record.update({key: value for key, value in extra.items() if key not in protected})
    destination = Path(path) if path is not None else LOCAL_JUDGE_LOG
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    event = {
        "suite": suite,
        "task_id": task_id,
        "run_id": record["judgment_id"],
        "status": "passed" if verdict == "pass" else "failed",
        "scoring_tier": "L5_CALIBRATED_JUDGE",
        "score": final_score,
        "official": False,
        "official_score": None,
        "judge_backend": judge_backend,
        "verdict": verdict,
        "public_dev": True,
        "record_kind": "local_judge",
    }
    if isinstance(record.get("lever_ids"), list):
        event["lever_ids"] = list(record["lever_ids"])
    record_execution(
        event,
        path=run_events_path_for(destination, run_events_path=run_events_path),
    )
    return record


def run_local_judge(
    *,
    suite: str,
    task_id: str,
    answer_text: str,
    command: Sequence[str],
    command_label: str = "local-command",
    timeout_s: float = 120.0,
    answer_ref: str | None = None,
    path: Path | str | None = None,
    run_events_path: Path | str | None = None,
) -> dict[str, Any]:
    """Run a public-dev command judge and record the unofficial result."""
    ensure_public_dev(suite, task_id)
    prompt = build_judge_prompt(suite, task_id, answer_text)
    result = run_command_judge(command, prompt, timeout_s=timeout_s)
    return record_local_judgment(
        suite=suite,
        task_id=task_id,
        answer_text=answer_text,
        judge_backend="command",
        verdict=result["verdict"],
        score=result["score"],
        evidence=result["evidence"],
        answer_ref=answer_ref,
        command_label=command_label,
        command=command,
        path=path,
        run_events_path=run_events_path,
    )


def read_local_judgments(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else LOCAL_JUDGE_LOG
    if not source.exists():
        return []
    return [
        json.loads(line)
        for line in source.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
