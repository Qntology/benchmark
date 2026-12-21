#!/usr/bin/env python3
"""Run OSWorld-local OSWL-01 through the JSONL bridge (unofficial scenario)."""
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
    outdir = Path(args.out_dir) if args.out_dir else Path(tempfile.mkdtemp(prefix="oswl01-"))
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
        env = dict(os.environ, PYTHONUTF8="1")
        server = subprocess.Popen(
            [sys.executable, str(E2E_DIR / "mock_server.py"), str(port), str(log_path), str(state_path)],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            text=True,
        )
        _wait_port(port)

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

        status_response = bridge.app_status(timeout=args.timeout)
        _check(checks, "app_status_ready", bool(status_response.get("ok") and status_response["result"].get("ready")), status_response)

        bcc = "0x" + "ab" * 20
        texts = [
            "배송이 빨라서 만족합니다. 다시 구매할게요.",
            "The battery life is excellent and the screen is sharp.",
            "가격 대비 성능이 훌륭하다",
        ]
        for text in texts:
            response = bridge.submit_evaluation(text, "example.com", bcc, timeout=args.timeout)
            _check(checks, "submit_accepted", bool(response.get("ok") and response["result"].get("status") == "accepted"), response)

        blocked = bridge.submit_evaluation("시.발 이게 뭐야", "example.com", timeout=args.timeout)
        _check(checks, "profane_blocked", bool(blocked.get("ok") and blocked["result"].get("status") == "blocked"), blocked)

        local = bridge.search_local(texts[0], top_k=3, timeout=args.timeout)
        _check(checks, "search_local_ok", bool(local.get("ok")), local)
        matches = local["result"]
        _check(
            checks,
            "search_local_top1",
            bool(matches and matches[0]["text"].startswith("배송이") and matches[0]["score"] > 0.9
                 and matches[0]["score"] - matches[1]["score"] > 0.15),
            matches,
        )

        semantic = bridge.search_local("배터리 오래가고 화면이 선명해요", top_k=3, timeout=args.timeout)
        _check(checks, "semantic_top1", bool(semantic.get("ok") and semantic["result"][0]["text"].startswith("The battery")), semantic)

        merged = bridge.search_merged("가격 대비 성능", top_k=5, timeout=args.timeout)
        _check(checks, "search_merged_ok", bool(merged.get("ok")), merged)

        cache = bridge.sync_cache(0, timeout=args.timeout)
        _check(checks, "sync_cache_ok", bool(cache.get("ok")), {"rows": len(cache.get("result", []))})

        flush = bridge.flush_outbox(timeout=args.timeout)
        _check(checks, "flush_outbox_ok", bool(flush.get("ok")), flush)

        after = bridge.sync_cache(0, timeout=args.timeout)
        _check(checks, "sync_cache_after_flush_ok", bool(after.get("ok")), {"rows": len(after.get("result", []))})

        if log_path.exists():
            saves = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        else:
            saves = []
        details["server_saves"] = len(saves)
        details["vector_lens"] = sorted({item.get("vector_len") for item in saves})
        details["norms"] = [round(float(item.get("norm", 0)), 5) for item in saves]
        _check(checks, "server_saves_3", len(saves) == 3, details["server_saves"])
        _check(checks, "vector_len_768", details["vector_lens"] == [768], details["vector_lens"])
        _check(checks, "norms_unit", all(abs(value - 1.0) <= 0.01 for value in details["norms"]), details["norms"])
        _check(checks, "profane_not_sent", all("시.발" not in item.get("text", "") for item in saves))
        _check(checks, "bcc_preserved", {item.get("bcc") for item in saves} == {bcc}, list({item.get("bcc") for item in saves}))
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
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()

    result = {
        "run_id": "oswl01-" + datetime.now().strftime("%Y%m%dT%H%M%S"),
        "suite": "osworld-local",
        "task_id": "OSWL-01",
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
