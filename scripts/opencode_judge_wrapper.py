#!/usr/bin/env python3
"""OpenCode V2 NDJSON judge adapter for benchloop.local_judge.

Reads the judge prompt from stdin (never argv), invokes:

    opencode run --format json --archived --agent bench-judge --model <model>
        (--server <url> | --standalone)

and emits exactly one JSON object on stdout:

    {"verdict": "pass" | "fail", "score": 0..1, "evidence": "..."}

Exit code 0 is returned only for a valid judge verdict.  All failures emit a
fail verdict JSON object and a nonzero exit code.  The prompt is sent on stdin
and the pipe is closed (EOF) by communicate().  No shell is used.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
from typing import Any

FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
DEFAULT_MODEL = "openai/gpt-6-luna"
DEFAULT_TIMEOUT_SEC = 180.0


def _reconfigure_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass


def _emit(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, ensure_ascii=False)
    try:
        sys.stdout.write(text + "\n")
    except UnicodeEncodeError:
        sys.stdout.write(json.dumps(payload, ensure_ascii=True) + "\n")
    sys.stdout.flush()


def _fail(evidence: str) -> int:
    _emit({"verdict": "fail", "score": 0.0, "evidence": str(evidence)[:1000]})
    return 1


def _error_message(event: dict[str, Any]) -> str:
    message = event.get("message")
    if isinstance(message, str) and message.strip():
        return message.strip()[:500]
    error = event.get("error")
    if isinstance(error, str) and error.strip():
        return error.strip()[:500]
    if isinstance(error, dict):
        data = error.get("data")
        if isinstance(data, dict):
            nested = data.get("message")
            if isinstance(nested, str) and nested.strip():
                return nested.strip()[:500]
        nested = error.get("message")
        if isinstance(nested, str) and nested.strip():
            return nested.strip()[:500]
    return "opencode_error"


def _extract_json_object(text: str) -> dict[str, Any]:
    candidates: list[str] = [text]
    for match in FENCE_RE.finditer(text):
        candidates.append(match.group(1))
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end >= start:
        candidates.append(text[start : end + 1])

    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            candidates.append(json.dumps(obj))

    last_error: Exception | None = None
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError as exc:
            last_error = exc
            continue
        if isinstance(parsed, dict):
            return parsed
    raise ValueError(f"judge output did not contain a JSON object: {last_error}")


def _parse_verdict(text: str) -> tuple[dict[str, Any] | None, str | None]:
    try:
        parsed = _extract_json_object(text)
    except ValueError as exc:
        return None, f"invalid_judge_json: {exc}"

    verdict = str(parsed.get("verdict", "")).strip().lower()
    if verdict not in {"pass", "fail"}:
        return None, "invalid_judge_verdict"

    raw_score = parsed.get("score")
    if raw_score is None:
        score = 1.0 if verdict == "pass" else 0.0
    else:
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            return None, "invalid_judge_score"
        if not math.isfinite(score):
            return None, "invalid_judge_score"
        score = max(0.0, min(1.0, score))

    evidence = str(parsed.get("evidence") or parsed.get("rationale") or "")[:1000]
    return {"verdict": verdict, "score": score, "evidence": evidence}, None


def _timeout_from_env(env: dict[str, str]) -> float:
    raw = env.get("BENCHLOOP_JUDGE_TIMEOUT_SEC", str(DEFAULT_TIMEOUT_SEC))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_TIMEOUT_SEC
    return value if value > 0 else DEFAULT_TIMEOUT_SEC


def build_command(env: dict[str, str]) -> list[str]:
    opencode_bin = env.get("BENCHLOOP_OPENCODE_BIN", "").strip() or "opencode"
    resolved = shutil.which(opencode_bin, path=env.get("PATH")) or opencode_bin
    model = env.get("BENCHLOOP_OPENCODE_JUDGE_MODEL", "").strip() or DEFAULT_MODEL
    command = [
        resolved,
        "run",
        "--format",
        "json",
        "--archived",
        "--agent",
        "bench-judge",
        "--model",
        model,
    ]
    server_url = env.get("BENCHLOOP_OPENCODE_SERVER", "").strip()
    if server_url:
        command.extend(["--server", server_url])
    else:
        command.append("--standalone")
    return command


def run_wrapper(raw_prompt: str, env: dict[str, str] | None = None) -> tuple[dict[str, Any], int]:
    if not raw_prompt.strip():
        return {"verdict": "fail", "score": 0.0, "evidence": "empty_stdin_prompt"}, 1

    effective_env = dict(os.environ if env is None else env)
    if effective_env.get("BENCHLOOP_CLEAR_STALE_OPENCODE_KEY", "1") != "0":
        effective_env.pop("OPENCODE_API_KEY", None)

    command = build_command(effective_env)
    timeout_s = _timeout_from_env(effective_env)

    try:
        proc = subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=effective_env,
            shell=False,
        )
    except OSError as exc:
        return {"verdict": "fail", "score": 0.0, "evidence": f"backend_start_failed: {exc}"[:1000]}, 1

    try:
        stdout_bytes, stderr_bytes = proc.communicate(
            input=raw_prompt.encode("utf-8"),
            timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass
        return {"verdict": "fail", "score": 0.0, "evidence": "backend_timeout"}, 1
    except OSError as exc:
        try:
            proc.kill()
        except OSError:
            pass
        return {"verdict": "fail", "score": 0.0, "evidence": f"backend_io_error: {exc}"[:1000]}, 1

    stdout = (stdout_bytes or b"").decode("utf-8", errors="replace")
    stderr = (stderr_bytes or b"").decode("utf-8", errors="replace")

    text_chunks: list[str] = []
    got_finish = False
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            # Partial/truncated or non-JSON lines are tolerated; a missing
            # step_finish below still rejects early-truncated streams.
            continue
        if not isinstance(event, dict):
            continue
        etype = event.get("type")
        if etype == "text":
            part = event.get("part")
            chunk = part.get("text") if isinstance(part, dict) else None
            if not isinstance(chunk, str):
                chunk = event.get("text")
            if isinstance(chunk, str) and chunk:
                text_chunks.append(chunk)
        elif etype == "step_finish":
            got_finish = True
        elif etype == "error":
            return {
                "verdict": "fail",
                "score": 0.0,
                "evidence": f"backend_error: {_error_message(event)}"[:1000],
            }, 1

    if proc.returncode != 0:
        tail = stderr.strip()[-500:]
        evidence = f"backend_exit_{proc.returncode}"
        if tail:
            evidence += f": {tail}"
        return {"verdict": "fail", "score": 0.0, "evidence": evidence[:1000]}, 1

    combined = "".join(text_chunks).strip()
    if not got_finish:
        return {"verdict": "fail", "score": 0.0, "evidence": "truncated_stream_missing_step_finish"}, 1
    if not combined:
        return {"verdict": "fail", "score": 0.0, "evidence": "empty_judge_output"}, 1

    payload, error = _parse_verdict(combined)
    if error is not None or payload is None:
        return {"verdict": "fail", "score": 0.0, "evidence": error or "invalid_judge_output"}, 1
    return payload, 0


def main() -> int:
    _reconfigure_stdout()
    try:
        raw_prompt = sys.stdin.read()
    except OSError as exc:
        return _fail(f"stdin_read_failed: {exc}")
    try:
        payload, code = run_wrapper(raw_prompt)
    except Exception as exc:  # defensive: always emit exactly one JSON object
        return _fail(f"wrapper_error: {type(exc).__name__}: {exc}")
    _emit(payload)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
