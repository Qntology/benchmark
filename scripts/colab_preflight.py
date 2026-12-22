#!/usr/bin/env python3
"""Write a Colab/runtime preflight report (secret values are never recorded)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.colab.preflight import write_preflight  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "ledger" / "evidence" / "colab_preflight.json",
    )
    parser.add_argument("--workdir", type=Path, default=ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    report = write_preflight(args.output, workdir=args.workdir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        recommendation = report["recommendation"]
        print(
            f"is_colab={report['is_colab']} cpu={report['cpu_count']} "
            f"ram_gb={report['ram_gb']} disk_free_gb={report['disk_free_gb']} "
            f"gpu={report['gpu']} gpu_backends={report.get('gpu_backends', {}).get('recommended_features')}"
        )
        print(json.dumps(recommendation, ensure_ascii=False, indent=2))
        print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())