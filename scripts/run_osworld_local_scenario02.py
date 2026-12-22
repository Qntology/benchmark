#!/usr/bin/env python3
"""Run OSWorld-local OSWL-02 (offline queue and reconnect flush) through the JSONL bridge.

Scenario: with the server unreachable, `cmd_submit_evaluation` stores the row locally
as `queued` (outbox persisted); after the server comes back, `cmd_flush_outbox` sends
the queued row and the server receives it. A second offline submit/flush round proves
the reconnect path is repeatable.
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

E2E_DIR = ROOT.parent / "premium-discount" / "apps" / "core" / "tests" / "e2e"
DEFAULT_MODEL = Path(r"C:\Users\HP\bench\models\embeddinggemma-2")


class CheckFailed(AssertionError):
    pass


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_port(port: int, timeout: float = 15.0) -> None:
    import time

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


def _start_mock(port: int, log_path: Path, state_path: Path) -> subprocess.Popen:
    env = dict(os.environ, PYTHONUTF8="1")
    server = subprocess.Popen(
        [sys.executable, str(E2E_DIR / "mock_server.py"), str(port), str(log_path), str(state_path)],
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


def _saves(log_path: Path) -> list[dict]:
    if not log_path.exists():
        return []
    return [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _states(cache_response: dict) -> list[str]:
    return sorted({str(row.get("state")) for row in cache_response.get("result", [])})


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
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl02-"))
    outdir.mkdir(parents=True, exist_ok=True)
    data_dir = outdir / "data"
    data_dir.mkdir(exist_ok=True)
    log_path = outdir / "requests.jsonl"
    state_path = outdir / "server_state.json"
    for path in (log_path, state_path):
        path.unlink(missing_ok=True)

    checks: list[dict] = []
    details: dict = {}
    status = "error"
    server = None
    bridge = None
    try:
        port = _free_port()
        # No server on `port` yet: the app is offline.
        run_bin = make_runnable_copy(args.binary)
        bridge = PremiumDiscountBridge(
            binary=run_bin,
            model_dir=args.model,
            data_dir=data_dir,
            server_url=f"http://127.0.0.1:{port}",
            device=args.device,
            default_timeout=args.timeout,
        )
        bridge.start()

        app = bridge.app_status(timeout=args.timeout)
        _check(checks, "app_status_ready", bool(app.get("ok") and app["result"].get("ready")), app)

        # --- offline submit -> queued (persisted) ---
        text1 = "배송이 빨라서 만족합니다. 다시 구매할게요."
        first = bridge.submit_evaluation(text1, "example.com", timeout=args.timeout)
        _check(
            checks,
            "submit_offline_queued",
            bool(first.get("ok") and first.get("result", {}).get("status") == "queued"),
            first,
        )
        cache = bridge.sync_cache(0, timeout=args.timeout)
        _check(checks, "outbox_persisted_queued_row", bool(cache.get("ok") and "queued" in _states(cache)), _states(cache))
        _check(checks, "no_server_received_while_offline", len(_saves(log_path)) == 0, len(_saves(log_path)))

        # --- reconnect -> flush sends the queued row ---
        server = _start_mock(port, log_path, state_path)
        flush = bridge.flush_outbox(timeout=args.timeout)
        result = flush.get("result", {}) if flush.get("ok") else {}
        _check(checks, "flush_after_reconnect_sent", bool(flush.get("ok") and int(result.get("sent", 0)) >= 1), flush)
        saves = _saves(log_path)
        _check(checks, "server_received_after_reconnect", len(saves) == 1 and saves[0].get("text") == text1, len(saves))

        cache = bridge.sync_cache(0, timeout=args.timeout)
        _check(checks, "cache_after_flush_no_queued", bool(cache.get("ok") and "queued" not in _states(cache)), _states(cache))

        # --- second round: stop server, queue again, reconnect, flush ---
        _stop(server)
        server = None
        text2 = "The battery life is excellent and the screen is sharp."
        second = bridge.submit_evaluation(text2, "example.com", timeout=args.timeout)
        _check(
            checks,
            "second_offline_submit_queued",
            bool(second.get("ok") and second.get("result", {}).get("status") == "queued"),
            second,
        )
        server = _start_mock(port, log_path, state_path)
        flush2 = bridge.flush_outbox(timeout=args.timeout)
        result2 = flush2.get("result", {}) if flush2.get("ok") else {}
        _check(checks, "second_flush_after_reconnect_sent", bool(flush2.get("ok") and int(result2.get("sent", 0)) >= 1), flush2)
        saves = _saves(log_path)
        _check(checks, "server_received_total_2", len(saves) == 2 and {s.get("text") for s in saves} == {text1, text2}, len(saves))
        cache = bridge.sync_cache(0, timeout=args.timeout)
        _check(checks, "final_cache_no_queued", bool(cache.get("ok") and "queued" not in _states(cache)), _states(cache))

        details["server_saves"] = len(saves)
        details["vector_lens"] = sorted({item.get("vector_len") for item in saves})
        details["states_after_first_flush"] = _states(cache)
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
        "run_id": "oswl02-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-02",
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
