#!/usr/bin/env python3
"""Run OSWorld-local OSWL-06 (UI evaluation submit flow) with Chromium + Playwright.

Runs premium-discount's `apps/core/tests/e2e/ui_e2e.mjs` (12-step Chromium UI flow:
empty state → validation → blocked profanity → 3 submits → recheck → reply → search →
offline queue → reconnect → reload persistence → dark theme) through the dev-server.

Windows adaptation (same scenario, same assertions):
- the dev browser boots at the overlay pill stage 0, so open the drawer with `?stage=2`
  (the UI's own `?stage=` preview parameter);
- the compose `<details id="composeBox">` is closed by default, so click its summary;
- env: Playwright NODE_PATH, a `python3` shim on PATH (mock_server.py), PYTHONUTF8=1
  (server request log is read back as UTF-8 by the test), PYTHONHOME, PD_DEVICE (--device).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.premium_discount import DEFAULT_BINARY, make_runnable_copy  # noqa: E402
from benchloop.results import append_result  # noqa: E402

E2E_DIR = ROOT.parent / "premium-discount" / "apps" / "core" / "tests" / "e2e"
DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
PATCHED_NAME = "ui_e2e_oswl06.mjs"


class CheckFailed(AssertionError):
    pass


def _check(checks: list[dict], name: str, ok: bool, detail: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if detail is not None:
        entry["detail"] = detail
    checks.append(entry)
    if not ok:
        raise CheckFailed(name)


def _make_patched_test() -> Path:
    source = E2E_DIR / "ui_e2e.mjs"
    s = source.read_bytes().decode("utf-8")
    goto = "await page.goto(`http://127.0.0.1:${UI_PORT}/`)"
    if goto not in s:
        raise SystemExit("ui_e2e.mjs goto line changed; update the OSWL-06 adapter")
    s = s.replace(
        goto,
        "await page.goto(`http://127.0.0.1:${UI_PORT}/?stage=2`)\n"
        "await page.click('#composeBox summary')",
        1,
    )
    target = E2E_DIR / PATCHED_NAME
    target.write_bytes(s.encode("utf-8"))
    return target


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--no-record", action="store_true")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--node-path", default=os.environ.get("NODE_PATH", r"C:\Users\HP\Documents\GitHub\_pwtools\node_modules"))
    parser.add_argument("--python3-dir", default=os.path.join(tempfile.gettempdir(), "pwtools"))
    args = parser.parse_args()

    started = datetime.now(timezone.utc).isoformat()
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl06-"))
    outdir.mkdir(parents=True, exist_ok=True)
    shots = outdir / "shots"
    shots.mkdir(exist_ok=True)

    checks: list[dict] = []
    details: dict = {}
    status = "error"
    patched = None
    try:
        patched = _make_patched_test()
        bin_copy = make_runnable_copy(args.binary)
        cwd = ROOT.parent
        rel_bin = Path(os.path.relpath(bin_copy, cwd)).as_posix()
        env = dict(os.environ)
        env.update(
            {
                "NODE_PATH": args.node_path,
                "PATH": args.python3_dir + os.pathsep + env.get("PATH", ""),
                "PYTHONHOME": sys.base_prefix,
                "PYTHONUTF8": "1",
                "PD_DEVICE": args.device,
            }
        )
        proc = subprocess.run(
            ["node", str(patched), rel_bin, str(args.model), str(shots)],
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=args.timeout,
        )
        stdout = proc.stdout
        details["stdout_tail"] = stdout[-2000:]
        details["stderr_tail"] = proc.stderr[-2000:]
        ok_lines = [line for line in stdout.splitlines() if line.startswith("OK ")]
        details["ok_steps"] = len(ok_lines)
        _check(checks, "ui_e2e_completed", "UI E2E OK" in stdout and proc.returncode == 0, proc.returncode)
        _check(checks, "ui_steps_12", len(ok_lines) >= 12, len(ok_lines))
        joined = "\n".join(ok_lines)
        _check(checks, "dom_state_transition", ("검수 중" in joined) and ("거부됨" in joined) and ("등록됨" in joined), None)
        _check(checks, "reply_ref_and_search", ("ref=부모 id" in joined) and ("검색" in joined), None)
        _check(checks, "offline_and_reconnect", ("오프라인" in joined) and ("연결 복구" in joined), None)
        pngs = sorted(p for p in shots.glob("*.png") if p.stat().st_size > 0)
        details["screenshots"] = [p.name for p in pngs]
        _check(checks, "screenshot_evidence", len(pngs) >= 10, len(pngs))
        status = "passed"
    except CheckFailed as exc:
        status = "failed"
        details["failed_check"] = str(exc)
    except Exception as exc:  # noqa: BLE001
        status = "error"
        details["exception"] = repr(exc)
    finally:
        if patched is not None:
            patched.unlink(missing_ok=True)

    result = {
        "run_id": "oswl06-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-06",
        "route_id": "OSWL-RUST-01",
        "project": "premium-discount",
        "lever_ids": ["LE-12"],
        "owner_layer": "ACT",
        "capability_tags": ["app_e2e"],
        "status": status,
        "score": 1.0 if status == "passed" else 0.0,
        "metric": "internal_scenario_pass",
        "scoring_mode": "internal_scenario",
        "official": False,
        "details": {"checks": checks, **details, "out_dir": str(outdir), "shots_dir": str(shots)},
        "created_at": started,
    }
    if not args.no_record:
        append_result(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
