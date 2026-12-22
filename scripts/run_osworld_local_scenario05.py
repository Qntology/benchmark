#!/usr/bin/env python3
"""Run OSWorld-local OSWL-05 (missing model guidance and error).

1. Start the app with PD_MODEL_DIR pointing at a missing folder:
   `cmd_app_status` must report ready=false with an error, and a model command
   (`cmd_search_local`) must fail with error kind `not_ready`.
2. Load the UI (dev-server + Playwright Chromium) in the same not-ready state:
   the startup screen must be visible with a title/error/hints that guide the user
   (model folder path, PD_MODEL_DIR hint).
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.premium_discount import DEFAULT_BINARY, PremiumDiscountBridge, make_runnable_copy  # noqa: E402
from benchloop.results import append_result  # noqa: E402

DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
UI_SCRIPT = ROOT / "scripts" / "osworld_local_ui_startup_check.mjs"


class CheckFailed(AssertionError):
    pass


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _check(checks: list[dict], name: str, ok: bool, detail: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if detail is not None:
        entry["detail"] = detail
    checks.append(entry)
    if not ok:
        raise CheckFailed(name)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--no-record", action="store_true")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--node-path", default=os.environ.get("NODE_PATH", r"C:\Users\HP\Documents\GitHub\_pwtools\node_modules"))
    args = parser.parse_args()

    started = datetime.now(timezone.utc).isoformat()
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl05-"))
    outdir.mkdir(parents=True, exist_ok=True)
    data_dir = outdir / "data"
    data_dir.mkdir(exist_ok=True)
    missing_model = outdir / "missing-model"
    if missing_model.exists():
        raise SystemExit(f"refusing: {missing_model} exists")

    checks: list[dict] = []
    details: dict = {}
    status = "error"
    bridge = None
    try:
        bridge = PremiumDiscountBridge(
            binary=make_runnable_copy(args.binary),
            model_dir=missing_model,
            data_dir=data_dir,
            server_url="http://127.0.0.1:9",
            device=args.device,
            default_timeout=args.timeout,
        )
        bridge.start()
        app = bridge.app_status(timeout=args.timeout)
        result = app.get("result", {}) if app.get("ok") else {}
        _check(checks, "app_status_not_ready", bool(app.get("ok") and result.get("ready") is False), app)
        _check(checks, "app_status_error_present", bool(result.get("error")), result.get("error"))

        search = bridge.search_local("missing model check", top_k=1, timeout=args.timeout)
        error = search.get("error") or {}
        _check(checks, "model_command_not_ready_error", bool(search.get("ok") is False and error.get("kind") == "not_ready"), search)
        details["not_ready_error"] = error.get("message")
        bridge.close()
        bridge = None

        port = _free_port()
        env = dict(os.environ)
        env.update(
            {
                "NODE_PATH": args.node_path,
                "PD_BIN": str(make_runnable_copy(args.binary)),
                "PD_MODEL_DIR": str(missing_model),
                "PD_DATA_DIR": str(data_dir),
                "PD_SERVER_URL": "http://127.0.0.1:9",
                "PD_DEVICE": args.device,
            }
        )
        proc = subprocess.run(
            ["node", str(UI_SCRIPT), str(outdir), str(port)],
            env=env,
            capture_output=True,
            text=True,
            timeout=args.timeout,
            encoding="utf-8",
            errors="replace",
        )
        payload = None
        for line in proc.stdout.splitlines():
            if line.startswith("OSWL05_JSON "):
                payload = json.loads(line[len("OSWL05_JSON "):])
        _check(checks, "ui_check_script_ok", payload is not None and payload.get("ok") is True, proc.stderr[-500:])
        _check(checks, "ui_setup_screen_visible", bool(payload.get("setupVisible")) and bool(payload.get("layoutHidden")), payload)
        _check(checks, "ui_title_guides_model", "모델" in payload.get("title", ""), payload.get("title"))
        _check(checks, "ui_error_text_present", len(payload.get("error", "")) > 0, payload.get("error"))
        hints = payload.get("hints", [])
        _check(checks, "ui_hints_mention_model_and_env", any("임베딩 모델" in h for h in hints) and any("PD_MODEL_DIR" in h for h in hints), hints)
        details["ui"] = payload
        status = "passed"
    except CheckFailed as exc:
        status = "failed"
        details["failed_check"] = str(exc)
        if bridge is not None:
            details["stderr_tail"] = bridge.stderr_text()[-2000:]
    except Exception as exc:  # noqa: BLE001
        status = "error"
        details["exception"] = repr(exc)
        if bridge is not None:
            details["stderr_tail"] = bridge.stderr_text()[-2000:]
    finally:
        if bridge is not None:
            bridge.close()

    result = {
        "run_id": "oswl05-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-05",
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
        "details": {"checks": checks, **details, "out_dir": str(outdir)},
        "created_at": started,
    }
    if not args.no_record:
        append_result(result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
