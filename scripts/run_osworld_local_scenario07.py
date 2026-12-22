#!/usr/bin/env python3
"""Run OSWorld-local OSWL-07 (Tauri window IPC and session restore) on Windows.

Builds on the Tauri desktop shell (premium-discount-desktop, WebView2) launched with
`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=<cdp>`; Playwright
connects over CDP (the Windows counterpart of the WebDriver session used on Linux):

- window.__TAURI__.core.invoke is present and document.title is the app title;
- IPC command round trip: cmd_app_status -> ready, platform desktop;
- window IPC: stage 0 window is 360x56; clicking the pill grows the window to stage 1;
- session restore: QR login via IPC -> session.json -> restart app -> cmd_session signed_in.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.results import append_result  # noqa: E402

E2E_DIR = ROOT.parent / "premium-discount" / "apps" / "core" / "tests" / "e2e"
DESKTOP_EXE = ROOT.parent / "premium-discount" / "target" / "debug" / "premium-discount-desktop.exe"
DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")
CDP_SCRIPT = ROOT / "scripts" / "osworld_local_tauri_cdp_check.mjs"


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


def _wait_port(port: int, timeout: float = 15.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                return
        time.sleep(0.1)
    raise TimeoutError(f"port {port} did not open")


def _wait_cdp(port: int, timeout: float = 120.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r:
                if r.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def _kill(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=30)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=10)
    except Exception:
        pass


def _copy_desktop_exe() -> Path:
    src = DESKTOP_EXE
    dst = Path(tempfile.gettempdir()) / "benchloop-bin" / src.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.stat().st_size != src.stat().st_size or dst.stat().st_mtime_ns < src.stat().st_mtime_ns:
        import shutil

        shutil.copy2(src, dst)
    return dst


def _run_cdp(outdir: Path, cdp_port: int, phase: str, data_dir: Path, server_port: int, timeout: float) -> dict:
    env = dict(os.environ)
    env["NODE_PATH"] = os.environ.get("NODE_PATH", r"C:\Users\HP\Documents\GitHub\_pwtools\node_modules")
    proc = subprocess.run(
        ["node", str(CDP_SCRIPT), str(outdir), str(cdp_port), phase, str(data_dir), str(server_port)],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    payload = None
    for line in proc.stdout.splitlines():
        if line.startswith("OSWL07_JSON "):
            payload = json.loads(line[len("OSWL07_JSON "):])
    if payload is None:
        raise RuntimeError(f"cdp script produced no JSON (phase={phase}): {proc.stderr[-500:]}")
    return payload


def _launch(exe: Path, env: dict, cdp_port: int) -> subprocess.Popen:
    e = dict(env)
    e["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = f"--remote-debugging-port={cdp_port}"
    return subprocess.Popen([str(exe)], env=e, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--desktop-exe", default=str(DESKTOP_EXE))
    parser.add_argument("--model", default=str(DEFAULT_MODEL))
    parser.add_argument("--out-dir", default=None)
    parser.add_argument("--no-record", action="store_true")
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args()

    started = datetime.now(timezone.utc).isoformat()
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl07-"))
    outdir.mkdir(parents=True, exist_ok=True)
    data_dir = outdir / "data"
    data_dir.mkdir(exist_ok=True)
    log_path = outdir / "requests.jsonl"

    checks: list[dict] = []
    details: dict = {}
    status = "error"
    server = None
    app = None
    try:
        if not Path(args.desktop_exe).exists():
            raise SystemExit(f"desktop exe missing: {args.desktop_exe}")
        server_port = _free_port()
        env_server = dict(os.environ, PYTHONUTF8="1")
        server = subprocess.Popen(
            [sys.executable, str(E2E_DIR / "mock_server.py"), str(server_port), str(log_path)],
            env=env_server,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        _wait_port(server_port)

        exe = _copy_desktop_exe()
        app_env = dict(os.environ)
        app_env.update(
            {
                "PD_MODEL_DIR": args.model,
                "PD_DATA_DIR": str(data_dir),
                "PD_SERVER_URL": f"http://127.0.0.1:{server_port}",
            }
        )

        cdp_port = _free_port()
        app = _launch(exe, app_env, cdp_port)
        _check(checks, "cdp_endpoint_up", _wait_cdp(cdp_port, 120.0), cdp_port)
        first = _run_cdp(outdir, cdp_port, "first", data_dir, server_port, args.timeout)
        details["first"] = first
        _check(checks, "tauri_page_found", first.get("tauriApi") == "function", first.get("urls"))
        _check(checks, "document_title", first.get("title") == "premium.discount", first.get("title"))
        _check(checks, "app_status_round_trip", bool(first.get("appStatus", {}).get("ready")) and first["appStatus"].get("platform") == "desktop", first.get("appStatus"))
        _check(checks, "window_stage0_size", first.get("size0", {}).get("ih") == 56 and first.get("size0", {}).get("iw") == 360, first.get("size0"))
        _check(checks, "window_ipc_stage1_resize", first.get("size1", {}).get("ih") == 260 and first.get("stageAfterPill") == "1", {"size1": first.get("size1"), "stage": first.get("stageAfterPill")})
        _check(checks, "login_signed_in_via_ipc", first.get("loginState") == "signed_in" and first.get("sessionFileExists") is True, first.get("loginState"))
        _check(checks, "session_round_trip", first.get("session", {}).get("state") == "signed_in", first.get("session"))

        _kill(app)
        app = None

        # --- restart: session restored from session.json ---
        cdp_port2 = _free_port()
        app = _launch(exe, app_env, cdp_port2)
        _check(checks, "cdp_endpoint_up_after_restart", _wait_cdp(cdp_port2, 120.0), cdp_port2)
        restore = _run_cdp(outdir, cdp_port2, "restore", data_dir, server_port, args.timeout)
        details["restore"] = restore
        _check(checks, "session_restored_after_restart", restore.get("restored") is True, restore.get("session"))

        pngs = sorted(p for p in outdir.glob("*.png") if p.stat().st_size > 0)
        details["screenshots"] = [p.name for p in pngs]
        _check(checks, "screenshot_evidence", len(pngs) >= 3, len(pngs))
        status = "passed"
    except CheckFailed as exc:
        status = "failed"
        details["failed_check"] = str(exc)
    except Exception as exc:  # noqa: BLE001
        status = "error"
        details["exception"] = repr(exc)
    finally:
        _kill(app)
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except Exception:
                server.kill()

    result = {
        "run_id": "oswl07-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-07",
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
