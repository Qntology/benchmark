"""OpenCode V2 NDJSON judge wrapper tests (no network, no GPU)."""

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "opencode_judge_wrapper.py"

FAKE_BACKEND_SOURCE = """\
import json
import os
import sys

mode = os.environ.get("BENCHLOOP_FAKE_NDJSON_MODE", "pass")
prompt = sys.stdin.read()
key_present = "OPENCODE_API_KEY" in os.environ
evidence = "api_key_absent" if not key_present else "api_key_present"
evidence += ";prompt_seen=1" if prompt.strip() else ";prompt_seen=0"
verdict = {"verdict": "pass", "score": 1.0, "evidence": evidence}


def emit(payload):
    print(json.dumps(payload), flush=True)


if mode == "truncated":
    emit({"type": "text", "part": {"text": json.dumps(verdict)}})
elif mode == "error":
    emit({"type": "error", "message": "fake backend failure"})
else:
    emit({"type": "text", "part": {"text": json.dumps(verdict)}})
    emit({"type": "step_finish"})
"""


def load_wrapper_module():
    spec = importlib.util.spec_from_file_location("opencode_judge_wrapper", WRAPPER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def make_fake_backend(directory: Path) -> Path:
    script = directory / "fake_opencode_backend.py"
    script.write_text(FAKE_BACKEND_SOURCE, encoding="utf-8")
    if os.name == "nt":
        launcher = directory / "fake-opencode.cmd"
        launcher.write_text(
            f'@echo off\r\n"{sys.executable}" "{script}" %*\r\n', encoding="utf-8"
        )
    else:
        launcher = directory / "fake-opencode"
        launcher.write_text(
            f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8"
        )
        launcher.chmod(
            launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH
        )
    return launcher


def wrapper_env(backend: Path, mode: str) -> dict[str, str]:
    env = dict(os.environ)
    env["BENCHLOOP_OPENCODE_BIN"] = str(backend)
    env["BENCHLOOP_OPENCODE_JUDGE_MODEL"] = "fake/judge-model"
    env["BENCHLOOP_JUDGE_TIMEOUT_SEC"] = "20"
    env["BENCHLOOP_FAKE_NDJSON_MODE"] = mode
    env.pop("BENCHLOOP_CLEAR_STALE_OPENCODE_KEY", None)
    return env


class OpenCodeJudgeWrapper(unittest.TestCase):
    def test_ndjson_success_and_stale_api_key_stripped(self):
        with tempfile.TemporaryDirectory() as tmp:
            backend = make_fake_backend(Path(tmp))
            env = wrapper_env(backend, "pass")
            env["OPENCODE_API_KEY"] = "stale-secret-key"
            completed = subprocess.run(
                [sys.executable, str(WRAPPER)],
                input="judge prompt from stdin",
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        lines = [line for line in completed.stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 1, completed.stdout)
        payload = json.loads(lines[0])
        self.assertEqual(payload["verdict"], "pass")
        self.assertEqual(payload["score"], 1.0)
        self.assertIn("api_key_absent", payload["evidence"])
        self.assertIn("prompt_seen=1", payload["evidence"])

    def test_truncated_stream_is_rejected(self):
        module = load_wrapper_module()
        with tempfile.TemporaryDirectory() as tmp:
            backend = make_fake_backend(Path(tmp))
            env = wrapper_env(backend, "truncated")
            env["OPENCODE_API_KEY"] = "stale-secret-key"
            payload, code = module.run_wrapper("judge prompt from stdin", env=env)
        self.assertEqual(code, 1)
        self.assertEqual(payload["verdict"], "fail")
        self.assertEqual(payload["score"], 0.0)
        self.assertEqual(
            payload["evidence"], "truncated_stream_missing_step_finish"
        )

    def test_backend_error_event_is_rejected(self):
        module = load_wrapper_module()
        with tempfile.TemporaryDirectory() as tmp:
            backend = make_fake_backend(Path(tmp))
            payload, code = module.run_wrapper(
                "judge prompt from stdin", env=wrapper_env(backend, "error")
            )
        self.assertEqual(code, 1)
        self.assertEqual(payload["verdict"], "fail")
        self.assertIn("backend_error: fake backend failure", payload["evidence"])


if __name__ == "__main__":
    unittest.main()
