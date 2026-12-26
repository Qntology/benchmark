#!/usr/bin/env python3
"""Count what a program reads from the 200 business documents of louis-vision's world.

    python scripts/count_documents.py PROGRAM [--lost pair]
    python scripts/count_documents.py PROGRAM --printed FOLDER      # and forty of them as a browser prints them to PDF
    python scripts/count_documents.py PROGRAM --cleaned             # and whether only what is dangerous is taken out of a page

The little files are always among them: dates in cells of their own, goods with an empty cell, a CSV file with semicolons, signs in Word and Hangul texts.
"""
from __future__ import annotations

import argparse
import collections
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import office_documents, project_profile  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

MEANS = {"read": ("파일 읽기", "texts of the documents were read"), "pair": ("서류의 쌍", "texts arrive with their own label")}


def stage_name(step: str, asked: str | None) -> str:
    """Under which stage a step is counted. An axis that knows one name for both has to get both: the place of an empty cell was counted under a name that
    is a stage of no axis, and a reader that shifted the columns again would have been as good as before."""
    return asked.replace("_", " ") if asked else MEANS[step][0]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("--lost", choices=MEANS)
    parser.add_argument("--printed", type=Path, help="where the printed files are, or will be put")
    parser.add_argument("--stage", help="the one stage that both belong to: for louis-vision.documents reading a text and keeping it at its place are 형식 풀기")
    parser.add_argument("--cleaned", action="store_true")
    args = parser.parse_args()
    documents = office_documents.load(Path(project_profile.load(ROOT / "projects")["louis-vision"]["repo"]))
    documents += office_documents.printed(documents, args.printed) if args.printed else []
    with tempfile.TemporaryDirectory() as room:
        documents += office_documents.little_files(Path(room))
        answers = office_documents.ask(args.program, documents)
        lines = office_documents.cleaned(office_documents.ask(args.program, office_documents.to_clean(Path(room)))) if args.cleaned else {}
    counts: dict[str, dict[str, list[int]]] = {step: collections.defaultdict(lambda: [0, 0]) for step in MEANS}
    failed: dict[str, list[str]] = {step: [] for step in MEANS}
    for document, answer in zip(documents, answers, strict=True):
        for step, rows in office_documents.follow(document, answer).items():
            counts[step][document.format][0] += sum(rows.values())
            counts[step][document.format][1] += len(rows)
            failed[step] += [f"{document.name} {document.format} {label}" for label, ok in rows.items() if not ok]
            if step == args.lost:
                for label, shown in document.rows:
                    if not rows[label]:
                        print(f"  lost | {document.name} | {document.format} | {label} | {shown}")
    for step, (_, means) in MEANS.items():
        name = stage_name(step, args.stage)
        passed, total = map(sum, zip(*counts[step].values()))
        print(f"STAGE {name}: {passed} of {total} {means}")
        print(fails(name, failed[step]))
        print("  " + ", ".join(f"{kind} {a}/{n}" for kind, (a, n) in sorted(counts[step].items())))
    if lines:
        print(f"STAGE 정리와 가림: {sum(lines.values())} of {len(lines)} lines stay if they are harmless and go if they are an address that is not")
        print(fails("정리와 가림", [line for line, ok in lines.items() if not ok]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
