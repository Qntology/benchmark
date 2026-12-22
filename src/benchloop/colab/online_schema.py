"""Online-Mind2Web v2 submission prevalidation (no browser / no scorer).

The upstream ``online-mind2web-v2`` schema is strict: ``additionalProperties:
false`` at the top level and on every step, a self-contained ActionStep list,
explicit ``thought`` keys (null allowed, missing invalid), contiguous step
indices, per-step screenshots that exist under ``trajectory/``, NAVIGATE
destination URLs, and final ``TASK_COMPLETE -> ANSWER:`` agreement with the
top-level ``agent_final_answer``.

Validation never executes upstream code and never scores an invalid artifact.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

SCHEMA_VERSION = "online-mind2web-v2"

TOP_LEVEL_KEYS = {
    "schema_version",
    "task",
    "task_id",
    "agent_final_answer",
    "reference_length",
    "action_history",
}
TOP_LEVEL_REQUIRED = {
    "schema_version",
    "task",
    "task_id",
    "action_history",
    "reference_length",
}
STEP_KEYS = {
    "step",
    "screenshot",
    "url",
    "action",
    "action_status",
    "thought",
}
STEP_REQUIRED = {"step", "screenshot", "action", "thought"}

TASK_ID_RE = re.compile(r"^[A-Za-z0-9_\-]+$")
SCREENSHOT_RE = re.compile(r"^(\d{4}|\d+_full_screenshot_\d+)\.(png|jpg|jpeg|webp)$")
NAVIGATE_RE = re.compile(r"(?<![A-Za-z0-9_])(?:navigate|navigate_at)(?![A-Za-z0-9_])", re.IGNORECASE)
ACTION_STATUS_RE = re.compile(r"\|\s*(SUCCESS|FAILED)\s*$")
FINAL_ANSWER_RE = re.compile(r"^TASK_COMPLETE\s*->\s*ANSWER:\s*(.*)$", re.DOTALL)


def _normalize_text(value: str) -> str:
    return " ".join(value.split())


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _valid_url(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    parsed = urlparse(value)
    return bool(parsed.scheme)


def validate_online_mind2web_result(
    result: Any,
    *,
    task_id: str | None = None,
    trajectory_dir: Path | str | None = None,
    expected_reference_length: int | None = None,
    allow_reference_length_equal_steps: bool = False,
) -> dict[str, Any]:
    """Validate one parsed ``online-mind2web-v2`` result document.

    Returns ``{"valid": bool, "ok": bool, "errors": [str, ...], ...}``.  A
    missing screenshot file is checked when ``trajectory_dir`` is provided
    (``validate_online_mind2web_artifact`` always provides it).
    """
    errors: list[str] = []
    warnings: list[str] = []

    if not isinstance(result, dict):
        return {
            "valid": False,
            "ok": False,
            "schema_version": SCHEMA_VERSION,
            "errors": ["result.json: top-level document must be a JSON object"],
            "warnings": warnings,
        }

    unknown_top = sorted(set(result) - TOP_LEVEL_KEYS)
    if unknown_top:
        errors.append(
            "result.json: additionalProperties not allowed at top level: "
            + ", ".join(unknown_top)
        )
    missing_top = sorted(TOP_LEVEL_REQUIRED - set(result))
    if missing_top:
        errors.append(
            "result.json: missing required top-level field(s): "
            + ", ".join(missing_top)
        )

    schema_version = result.get("schema_version")
    if schema_version != SCHEMA_VERSION:
        errors.append(
            f"schema_version: expected {SCHEMA_VERSION!r}, got {schema_version!r}"
        )

    task = result.get("task")
    if not isinstance(task, str) or not task:
        errors.append("task: must be a non-empty string")

    result_task_id = result.get("task_id")
    if not isinstance(result_task_id, str) or not result_task_id:
        errors.append("task_id: must be a non-empty string")
    else:
        if "/" in result_task_id or "\\" in result_task_id:
            errors.append(f"task_id: must be a bare id with no slashes, got {result_task_id!r}")
        if not TASK_ID_RE.match(result_task_id):
            errors.append(
                f"task_id: must match ^[A-Za-z0-9_\\-]+$ (no tasks/ prefix or wrapping), got {result_task_id!r}"
            )
        if task_id is not None and str(task_id) != result_task_id:
            errors.append(
                f"task_id: directory/task id {task_id!r} does not match result.json task_id {result_task_id!r}"
            )
    if task_id is not None:
        if "/" in str(task_id) or "\\" in str(task_id):
            errors.append(f"task_id argument: must be a bare id with no slashes, got {task_id!r}")

    agent_final_answer = result.get("agent_final_answer")
    if "agent_final_answer" in result and not (
        agent_final_answer is None or isinstance(agent_final_answer, str)
    ):
        errors.append("agent_final_answer: must be a string or null")

    reference_length = result.get("reference_length")
    if not _is_int(reference_length) or int(reference_length) < 1:
        errors.append("reference_length: must be an integer >= 1")
    else:
        if expected_reference_length is not None:
            if not _is_int(expected_reference_length):
                errors.append("expected_reference_length: must be an integer")
            elif int(reference_length) != int(expected_reference_length):
                errors.append(
                    "reference_length: mismatch with benchmark human reference "
                    f"length: got {reference_length}, expected {expected_reference_length}"
                )
        elif not allow_reference_length_equal_steps:
            steps_for_reference = result.get("action_history")
            if isinstance(steps_for_reference, list) and int(reference_length) == len(
                steps_for_reference
            ):
                errors.append(
                    "reference_length: equals the agent action_history length "
                    f"({len(steps_for_reference)}); must be the benchmark human "
                    "reference length, not the agent step count"
                )

    action_history = result.get("action_history")
    if not isinstance(action_history, list) or not action_history:
        errors.append("action_history: must be a non-empty array")
        action_history = []

    screenshots: list[str] = []
    last_action = ""
    for index, step in enumerate(action_history):
        prefix = f"action_history[{index}]"
        if not isinstance(step, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        unknown_step = sorted(set(step) - STEP_KEYS)
        if unknown_step:
            errors.append(
                f"{prefix}: additionalProperties not allowed: " + ", ".join(unknown_step)
            )
        missing_step = sorted(STEP_REQUIRED - set(step))
        if missing_step:
            errors.append(
                f"{prefix}: missing required field(s): " + ", ".join(missing_step)
            )

        step_value = step.get("step")
        if not _is_int(step_value):
            errors.append(f"{prefix}.step: must be an integer")
        elif int(step_value) < 0:
            errors.append(f"{prefix}.step: must be >= 0")
        elif int(step_value) != index:
            errors.append(
                f"{prefix}.step: values must be contiguous from 0; expected {index}, got {step_value}"
            )

        if "thought" not in step:
            errors.append(
                f"{prefix}.thought: key must be present explicitly (null is allowed, missing key is invalid)"
            )
        elif not (step.get("thought") is None or isinstance(step.get("thought"), str)):
            errors.append(f"{prefix}.thought: must be a string or null")

        screenshot = step.get("screenshot")
        if not isinstance(screenshot, str) or not screenshot:
            errors.append(f"{prefix}.screenshot: must be a non-empty filename string")
        else:
            if "/" in screenshot or "\\" in screenshot:
                errors.append(
                    f"{prefix}.screenshot: must be a bare filename under trajectory/, got {screenshot!r}"
                )
            if not SCREENSHOT_RE.match(screenshot):
                errors.append(
                    f"{prefix}.screenshot: filename {screenshot!r} does not match "
                    "zero-padded 0000.png or <step>_full_screenshot_<unix_ms>.png naming"
                )
            screenshots.append(screenshot)

        action = step.get("action")
        if not isinstance(action, str) or not action:
            errors.append(f"{prefix}.action: must be a non-empty string")
            action = ""
        if index == len(action_history) - 1:
            last_action = action

        if NAVIGATE_RE.search(action):
            url = step.get("url")
            if not isinstance(url, str) or not url.strip():
                errors.append(
                    f"{prefix}.url: NAVIGATE step must have a non-empty destination url"
                )
            elif not _valid_url(url):
                errors.append(
                    f"{prefix}.url: NAVIGATE destination must be a valid URI, got {url!r}"
                )
        elif "url" in step and step.get("url") is not None:
            if not isinstance(step.get("url"), str):
                errors.append(f"{prefix}.url: must be a string or null")
            elif step.get("url") and not _valid_url(step.get("url")):
                errors.append(f"{prefix}.url: must be a valid URI or null, got {step.get('url')!r}")

        action_status = step.get("action_status")
        if "action_status" in step and not (
            action_status is None or action_status in {"SUCCESS", "FAILED"}
        ):
            errors.append(
                f"{prefix}.action_status: must be SUCCESS, FAILED, or null, got {action_status!r}"
            )
        suffix_match = ACTION_STATUS_RE.search(action)
        if suffix_match and action_status is not None:
            if action_status != suffix_match.group(1):
                errors.append(
                    f"{prefix}.action_status: {action_status!r} disagrees with action suffix "
                    f"{suffix_match.group(1)!r}"
                )

    if screenshots:
        if len(set(screenshots)) != len(screenshots):
            errors.append("screenshot: filenames must be unique per step")
        if screenshots != sorted(screenshots):
            errors.append(
                "screenshot: filenames must sort deterministically into step order "
                "(e.g. 0000.png, 0001.png)"
            )

    if trajectory_dir is not None:
        trajectory = Path(trajectory_dir)
        if not trajectory.is_dir():
            errors.append(f"trajectory: directory does not exist: {trajectory}")
        else:
            for index, name in enumerate(screenshots):
                candidate = trajectory / name
                if not candidate.is_file():
                    errors.append(
                        f"action_history[{index}].screenshot: referenced file missing: {candidate}"
                    )

    if action_history and isinstance(action_history[-1], dict):
        final_action = str(action_history[-1].get("action") or "")
        stripped = final_action.strip()
        if not stripped.startswith("TASK_COMPLETE"):
            errors.append(
                "action_history[-1].action: final step must start with TASK_COMPLETE"
            )
        else:
            match = FINAL_ANSWER_RE.match(stripped)
            final_answer_text = match.group(1) if match else None
            if final_answer_text is not None:
                if not final_answer_text.strip():
                    errors.append(
                        "action_history[-1].action: TASK_COMPLETE ANSWER text must not be empty"
                    )
                if agent_final_answer is None:
                    errors.append(
                        "agent_final_answer: null does not agree with final TASK_COMPLETE -> ANSWER text"
                    )
                elif not isinstance(agent_final_answer, str):
                    pass
                elif _normalize_text(agent_final_answer) != _normalize_text(final_answer_text):
                    errors.append(
                        "agent_final_answer: does not agree with final TASK_COMPLETE -> ANSWER text"
                    )
            elif agent_final_answer is not None:
                errors.append(
                    "agent_final_answer: non-null but final TASK_COMPLETE action has no 'ANSWER: <text>' payload"
                )

    return {
        "valid": not errors,
        "ok": not errors,
        "schema_version": SCHEMA_VERSION,
        "task_id": result_task_id if isinstance(result_task_id, str) else None,
        "step_count": len(action_history),
        "screenshot_count": len(screenshots),
        "reference_length": reference_length if _is_int(reference_length) else None,
        "errors": errors,
        "warnings": warnings,
    }


def validate_online_mind2web_artifact(
    task_id: str,
    result_path: Path | str,
    *,
    expected_reference_length: int | None = None,
    allow_reference_length_equal_steps: bool = False,
) -> dict[str, Any]:
    """Load and validate ``<task_dir>/result.json`` plus its trajectory files."""
    source = Path(result_path)
    if not source.is_file():
        return {
            "valid": False,
            "ok": False,
            "schema_version": SCHEMA_VERSION,
            "task_id": str(task_id),
            "errors": [f"result.json: file not found: {source}"],
            "warnings": [],
        }
    try:
        result = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "valid": False,
            "ok": False,
            "schema_version": SCHEMA_VERSION,
            "task_id": str(task_id),
            "errors": [f"result.json: invalid JSON: {exc}"],
            "warnings": [],
        }
    report = validate_online_mind2web_result(
        result,
        task_id=task_id,
        trajectory_dir=source.parent / "trajectory",
        expected_reference_length=expected_reference_length,
        allow_reference_length_equal_steps=allow_reference_length_equal_steps,
    )
    report["result_path"] = str(source)
    report["trajectory_dir"] = str(source.parent / "trajectory")
    return report


def load_and_validate_online_mind2web_result(
    result_path: Path | str,
    *,
    task_id: str | None = None,
    expected_reference_length: int | None = None,
    allow_reference_length_equal_steps: bool = False,
) -> dict[str, Any]:
    """Convenience wrapper deriving ``task_id`` from the parent directory."""
    source = Path(result_path)
    derived_task_id = task_id if task_id is not None else source.parent.name
    return validate_online_mind2web_artifact(
        derived_task_id,
        source,
        expected_reference_length=expected_reference_length,
        allow_reference_length_equal_steps=allow_reference_length_equal_steps,
    )
