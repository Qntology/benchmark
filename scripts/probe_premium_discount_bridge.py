#!/usr/bin/env python3
"""Start premium-discount-app through the JSONL bridge and print cmd_app_status."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.bridge.premium_discount import DEFAULT_BINARY, PremiumDiscountBridge  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", default=str(DEFAULT_BINARY))
    parser.add_argument("--model", default=r"C:\Users\HP\bench\models\embeddinggemma-2")
    parser.add_argument("--data", default=None)
    parser.add_argument("--server", default="http://127.0.0.1:18787")
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args()

    temp = None
    data = args.data
    if data is None:
        temp = tempfile.TemporaryDirectory(prefix="pd-bridge-probe-")
        data = temp.name

    bridge = PremiumDiscountBridge(
        binary=args.binary,
        model_dir=args.model,
        data_dir=data,
        server_url=args.server,
        default_timeout=args.timeout,
    )
    bridge.start()
    try:
        response = bridge.app_status(timeout=args.timeout)
        print(json.dumps(response, ensure_ascii=False, indent=2)[:5000])
        stderr = bridge.stderr_text()
        if stderr:
            print("stderr:", stderr[-2000:])
    finally:
        bridge.close()
        if temp is not None:
            temp.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
