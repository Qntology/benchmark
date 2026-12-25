#!/usr/bin/env python3
"""Do the texts of a page survive its way into lines? Every text the generator drew has to stand in one line of its own page.

    python scripts/count_lines.py PAIRS_PROBE.exe PLAN.jsonl [PLAN.jsonl …] [--lost]

PAIRS_PROBE is logis-center's example of that name; ``pug`` makes it print the lines the app works on.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.evidence import fails  # noqa: E402
from benchloop.label_world import texts_in_lines  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("plans", type=Path, nargs="+")
    parser.add_argument("--lost", action="store_true")
    args = parser.parse_args()
    pages = [json.loads(line) for plan in args.plans for line in plan.read_text(encoding="utf-8").splitlines()]
    with tempfile.TemporaryDirectory() as folder:
        lost, total = [], 0
        for number, page in enumerate(pages):
            files = Path(folder) / f"{number}.txt"
            files.write_text(f"{page['url']}\t{page['path']}\n", encoding="utf-8")
            run = subprocess.run([str(args.program), str(files), "pug"], capture_output=True, encoding="utf-8", check=True)
            missing, asked = texts_in_lines(page, run.stdout)
            lost, total = lost + [f"{page['id']} {text}" for text in missing], total + asked
            if args.lost and missing:
                print(f"  lost | {page['id']} | {' | '.join(missing[:6])}")
    print(f"STAGE 줄로 바꾸기: {total - len(lost)} of {total} texts drawn on {len(pages)} pages stand whole in one line")
    print(fails("줄로 바꾸기", lost))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
