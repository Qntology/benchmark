#!/usr/bin/env python3
"""All 7,809 pages of WebMainBench by the project's own program, scored with the benchmark's ROUGE-5 F1.

    python scripts/score_webmainbench_whole.py PROGRAM PART PARTS --root ROOT > part.json      # PARTS programs side by side
    python scripts/score_webmainbench_whole.py sum part0.json part1.json …

Some pages are kept for later decisions, so nothing is written of single pages or of kinds of pages: only how many there were and the sum of their scores.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_webmainbench_official as official  # noqa: E402

TOGETHER = 60  # pages that are answered in one go


def main() -> int:
    if sys.argv[1:2] == ["sum"]:
        parts = [json.loads(Path(file).read_text(encoding="utf-8")) for file in sys.argv[2:]]
        cases, total = sum(part["cases"] for part in parts), sum(part["sum"] for part in parts)
        print(f"OFFICIAL webmainbench {total / cases:.4f} of {cases} pages; {sum(part['empty'] for part in parts)} answers are empty")
        return 0
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("part", type=int)
    parser.add_argument("parts", type=int)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    cases, total, empty, batch = 0, 0.0, 0, []

    def score() -> None:
        nonlocal cases, total, empty
        asked = "".join(json.dumps({"id": number, "html": official.clean(page["html"])}) + "\n" for number, page in enumerate(batch))
        said = subprocess.run([str(args.program)], input=asked, capture_output=True, encoding="utf-8", check=True).stdout
        found = {row["id"]: row["main_html"] or "" for row in map(json.loads, filter(str.strip, said.split("\n")))}
        if len(found) != len(batch):
            raise SystemExit(f"{len(found)} answers for {len(batch)} pages")
        for number, page in enumerate(batch):
            total += official.f1(page["convert_main_content"] or "", official.markdown(found[number]))
            empty += not found[number].strip()
        cases += len(batch)
        batch.clear()

    with open(args.root / "webmainbench" / "webmainbench.jsonl", encoding="utf-8") as lines:
        for number, line in enumerate(lines):
            if number % args.parts == args.part and line.strip():
                batch.append(json.loads(line))
                if len(batch) == TOGETHER:
                    score()
    if batch:
        score()
    print(json.dumps({"cases": cases, "sum": total, "empty": empty}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
