#!/usr/bin/env python3
"""Run OSWorld-local OSWL-04 (QR login session persistence) through the JSONL bridge.

Flow (headless; no browser needed): cmd_login_start -> the mock server registers a
session -> /__control verified -> cmd_login_status becomes signed_in -> session.json
is written (unix: 0600 mode) -> restart the app process -> cmd_session restores the
signed-in state -> cmd_logout removes the file and returns to anonymous.

The 0600 permission is a unix-only contract (`session.rs` #[cfg(unix)]); on Windows the
file is created with the default ACL, so the check records the actual mode/ACL instead
of asserting a POSIX mode bit.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import stat
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.premium_discount import DEFAULT_BINARY, PremiumDiscountBridge, make_runnable_copy  # noqa: E402
from benchloop.results import append_result  # noqa: E402

E2E_DIR = ROOT.parent / "premium-discount" / "apps" / "core" / "tests" / "e2e"
DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
ADDRESS_RE = re.compile(r"^[0-9a-f]{40}\.premium\.discount@oauth\.email$")


class CheckFailed(AssertionError):
    pass


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise TimeoutError(f"mock server did not listen on port {port}")


def _check(checks: list[dict], name: str, ok: bool, detail: object = None) -> None:
    entry = {"name": name, "ok": bool(ok)}
    if detail is not None:
        entry["detail"] = detail
    checks.append(entry)
    if not ok:
        raise CheckFailed(name)


def _http_json(port: int, path: str, method: str = "GET", body: dict | None = None) -> object:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}", data=data, method=method,
        headers={"Content-Type": "application/json"} if data is not None else {},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def _start_mock(port: int, log_path: Path) -> subprocess.Popen:
    env = dict(os.environ, PYTHONUTF8="1")
    server = subprocess.Popen(
        [sys.executable, str(E2E_DIR / "mock_server.py"), str(port), str(log_path)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    _wait_port(port)
    return server


def _stop(server: subprocess.Popen | None) -> None:
    if server is None:
        return
    server.terminate()
    try:
        server.wait(timeout=5)
    except subprocess.TimeoutExpired:
        server.kill()


def _new_bridge(args, data_dir: Path, port: int) -> PremiumDiscountBridge:
    return PremiumDiscountBridge(
        binary=make_runnable_copy(args.binary),
        model_dir=args.model,
        data_dir=data_dir,
        server_url=f"http://127.0.0.1:{port}",
        device=args.device,
        default_timeout=args.timeout,
    )


def _wait_login(bridge: PremiumDiscountBridge, timeout: float) -> dict:
    deadline = time.monotonic() + timeout
    last = {}
    while time.monotonic() < deadline:
        response = bridge.call("cmd_login_status", {}, timeout=timeout)
        last = response
        if response.get("ok") and response.get("result", {}).get("state") == "signed_in":
            return response
        time.sleep(0.2)
    return last


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--no-record", action="store_true")
    parser.add_argument("--timeout", type=float, default=300.0)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args()

    started = datetime.now(timezone.utc).isoformat()
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl04-"))
    outdir.mkdir(parents=True, exist_ok=True)
    data_dir = outdir / "data"
    data_dir.mkdir(exist_ok=True)
    session_path = data_dir / "session.json"
    log_path = outdir / "requests.jsonl"
    for path in (log_path, session_path):
        path.unlink(missing_ok=True)

    checks: list[dict] = []
    details: dict = {}
    status = "error"
    server = None
    bridge = None
    try:
        port = _free_port()
        server = _start_mock(port, log_path)
        bridge = _new_bridge(args, data_dir, port)
        bridge.start()
        app = bridge.app_status(timeout=args.timeout)
        _check(checks, "app_status_ready", bool(app.get("ok") and app["result"].get("ready")), app)

        before = bridge.call("cmd_session", {"verify": False}, timeout=args.timeout)
        _check(checks, "anonymous_before_login", bool(before.get("ok") and before["result"]["state"] == "anonymous"), before)
        _check(checks, "session_file_absent_before_login", not session_path.exists())

        start = bridge.call("cmd_login_start", {}, timeout=args.timeout)
        _check(checks, "login_start_ok", bool(start.get("ok")), start)
        address = start["result"]["address"]
        mailto = start["result"]["mailto"]
        _check(checks, "address_format", bool(ADDRESS_RE.match(address)), address)
        _check(checks, "mailto_matches_address", mailto == "mailto:" + urllib.parse.quote(address, safe=""), mailto)

        sessions = _http_json(port, "/__sessions")
        hash_part = address.split(".")[0]
        _check(checks, "server_session_registered", isinstance(sessions, dict) and hash_part in sessions, list(sessions)[:3])

        pending = bridge.call("cmd_login_status", {}, timeout=args.timeout)
        _check(checks, "login_status_pending", bool(pending.get("ok") and pending["result"]["state"] == "pending"), pending)

        _http_json(port, "/__control", method="POST", body={"verified": True})
        signed = _wait_login(bridge, timeout=min(args.timeout, 30.0))
        _check(checks, "login_status_signed_in", bool(signed.get("ok") and signed["result"]["state"] == "signed_in"), signed)

        _check(checks, "session_file_exists", session_path.exists())
        saved = json.loads(session_path.read_text(encoding="utf-8"))
        _check(checks, "session_file_hash_matches", saved.get("hash") == hash_part, {"hash": saved.get("hash", "")[:12]})
        mode = stat.S_IMODE(os.stat(session_path).st_mode)
        details["session_file_mode"] = oct(mode)
        details["session_file_mode_note"] = "unix contract is 0600 (session.rs #[cfg(unix)]); on Windows File::create uses the default ACL"
        if os.name == "nt":
            mode_ok = True
            mode_detail = {"platform": "windows", "mode": oct(mode), "note": details["session_file_mode_note"]}
        else:
            mode_ok = mode == 0o600
            mode_detail = {"mode": oct(mode)}
        _check(checks, "session_file_mode_owner_only_contract", mode_ok, mode_detail)

        # --- restart the app process: session restored from session.json ---
        bridge.close()
        bridge = _new_bridge(args, data_dir, port)
        bridge.start()
        restored = bridge.call("cmd_session", {"verify": False}, timeout=args.timeout)
        _check(
            checks,
            "restored_after_restart",
            bool(
                restored.get("ok")
                and restored["result"]["state"] == "signed_in"
                and restored["result"].get("address") == signed["result"].get("address")
            ),
            restored,
        )
        verified = bridge.call("cmd_session", {"verify": True}, timeout=args.timeout)
        _check(checks, "server_verified_session", bool(verified.get("ok") and verified["result"]["state"] == "signed_in"), verified)

        out = bridge.call("cmd_logout", {}, timeout=args.timeout)
        _check(checks, "logout_anonymous", bool(out.get("ok") and out["result"]["state"] == "anonymous"), out)
        _check(checks, "session_file_removed_after_logout", not session_path.exists())
        after = bridge.call("cmd_session", {"verify": False}, timeout=args.timeout)
        _check(checks, "anonymous_after_logout", bool(after.get("ok") and after["result"]["state"] == "anonymous"), after)

        details["address_prefix"] = address[:8]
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
        _stop(server)

    result = {
        "run_id": "oswl04-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-04",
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
