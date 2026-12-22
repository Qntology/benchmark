#!/usr/bin/env python3
"""Run OSWorld-local OSWL-03 (local and merged search ordering) through the JSONL bridge.

Scenario: after three submissions and a flush, `cmd_search_local` orders exact text
above semantic neighbours, the semantic query finds the English battery text, and
`cmd_search_merged` merges local + remote matches with `source` labels. When the
server goes down, merged search still returns the local rows with `remote_error`.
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
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl03-"))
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
        server = _start_mock(port, log_path, state_path)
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

        texts = [
            "배송이 빨라서 만족합니다. 다시 구매할게요.",
            "The battery life is excellent and the screen is sharp.",
            "가격 대비 성능이 훌륭하다",
        ]
        for text in texts:
            response = bridge.submit_evaluation(text, "example.com", "0x" + "ab" * 20, timeout=args.timeout)
            _check(checks, "seed_submit_accepted", bool(response.get("ok") and response["result"]["status"] == "accepted"), response)

        # Flush twice: the first sends (pending), the second reads the stored status.
        for _ in range(3):
            flush = bridge.flush_outbox(timeout=args.timeout)
            _check(checks, "flush_ok", bool(flush.get("ok")), flush)
            time.sleep(0.2)
        cache = bridge.sync_cache(0, timeout=args.timeout)
        states = sorted({str(row.get("state")) for row in cache.get("result", [])})
        _check(checks, "three_rows_synced", bool(cache.get("ok") and len(cache.get("result", [])) == 3), len(cache.get("result", [])))
        _check(checks, "rows_stored_or_pending", set(states) <= {"stored", "pending"}, states)

        # --- local search ordering ---
        local = bridge.search_local(texts[0], top_k=3, timeout=args.timeout)
        matches = local.get("result", [])
        _check(checks, "search_local_ok", bool(local.get("ok")) and len(matches) >= 2, len(matches))
        _check(checks, "top1_exact_match", matches[0]["text"] == texts[0] and matches[0]["score"] > 0.9, matches[:2])
        _check(checks, "top1_margin_gt_0_15", matches[0]["score"] - matches[1]["score"] > 0.15, matches[:2])

        semantic = bridge.search_local("배터리 오래가고 화면이 선명해요", top_k=3, timeout=args.timeout)
        _check(
            checks,
            "semantic_top1_english_battery",
            bool(semantic.get("ok") and semantic["result"][0]["text"].startswith("The battery")),
            semantic.get("result", [])[:2],
        )

        # --- merged search: source labels + ordering ---
        merged = bridge.search_merged("가격 대비 성능", top_k=5, timeout=args.timeout)
        mm = merged.get("result", {}).get("matches", []) if merged.get("ok") else []
        sources = sorted({m.get("source") for m in mm})
        _check(checks, "search_merged_ok", bool(merged.get("ok")) and len(mm) >= 1, len(mm))
        _check(checks, "source_labels_present", set(sources) <= {"local", "remote", "both"} and len(sources) >= 1, sources)
        _check(checks, "merged_top1_is_price_text", bool(mm) and str(mm[0].get("text") or "").startswith("가격 대비 성능"), mm[:1])
        _check(checks, "merged_has_both_after_flush", "both" in sources, sources)
        _check(checks, "merged_remote_error_none_online", merged.get("result", {}).get("remote_error") is None, merged.get("result", {}).get("remote_error"))

        # --- remote_error handling: server down -> local results + remote_error string ---
        _stop(server)
        server = None
        offline = bridge.search_merged("가격 대비 성능", top_k=5, timeout=args.timeout)
        om = offline.get("result", {}).get("matches", []) if offline.get("ok") else []
        remote_error = offline.get("result", {}).get("remote_error")
        _check(checks, "offline_merged_still_ok", bool(offline.get("ok")) and len(om) >= 1, len(om))
        _check(checks, "offline_remote_error_is_string", isinstance(remote_error, str) and len(remote_error) > 0, remote_error)
        _check(checks, "offline_local_result_kept", bool(om) and str(om[0].get("text") or "").startswith("가격 대비 성능"), om[:1])

        details["sources_online"] = sources
        details["states_after_flush"] = states
        details["offline_remote_error"] = remote_error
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
        "run_id": "oswl03-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-03",
        "route_id": "OSWL-RUST-01",
        "project": "premium-discount",
        "lever_ids": ["LE-12", "LE-03"],
        "owner_layer": "ACT",
        "capability_tags": ["app_e2e", "nl_search"],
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
