#!/usr/bin/env python3
"""Check (and optionally repair) docs/README.md and root README.md indexes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.docs_ssot import lint_docs, sync_indexes  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--fix", action="store_true", help="insert missing links")
    parser.add_argument(
        "--strict", action="store_true", help="also validate zone frontmatter"
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    if args.fix:
        sync_indexes(args.root)
    report = lint_docs(args.root, strict=args.strict)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"documents={report['documents']} "
            f"missing_docs_readme={len(report['missing_docs_readme'])} "
            f"missing_root_readme={len(report['missing_root_readme'])} "
            f"duplicate_docs_readme={len(report['duplicate_docs_readme'])} "
            f"duplicate_root_readme={len(report['duplicate_root_readme'])} "
            f"frontmatter_errors={len(report.get('frontmatter_errors', []))} "
            f"pin_errors={len(report.get('pin_errors', []))} "
            f"dimensional_confusion_errors={len(report.get('dimensional_confusion_errors', []))} "
            f"generated_view_errors={len(report.get('generated_view_errors', []))} "
            f"date_report_errors={len(report.get('date_report_errors', []))} "
            f"adapter_symmetry_errors={len(report.get('adapter_symmetry_errors', []))} "
            f"ok={report['ok']}"
        )
        for path in report["missing_docs_readme"]:
            print(f"  docs/README.md missing: {path}")
        for path in report["missing_root_readme"]:
            print(f"  README.md missing: {path}")
        for path in report.get("duplicate_docs_readme", []):
            print(f"  docs/README.md duplicate: {path}")
        for path in report.get("duplicate_root_readme", []):
            print(f"  README.md duplicate: {path}")
        for error in report.get("frontmatter_errors", []):
            print(f"  frontmatter {error['path']}: {error['error']}")
        for error in report.get("pin_errors", []):
            print(
                f"  pin {error.get('check', 'rust_pins')}: "
                f"{error.get('error', 'pin verification failed')}"
            )
        for error in report.get("dimensional_confusion_errors", []):
            print(f"  dimensional-confusion {error['path']}: {error['error']}")
        for error in report.get("generated_view_errors", []):
            print(f"  generated-view {error['path']}: {error['error']}")
        for error in report.get("date_report_errors", []):
            print(f"  date-report {error['path']}: {error['error']}")
        for error in report.get("adapter_symmetry_errors", []):
            print(f"  adapter-symmetry {error['path']}: {error['error']}")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())