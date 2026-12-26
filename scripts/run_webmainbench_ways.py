#!/usr/bin/env python3
"""WebMainBench as a relay: the same pages in every way the parent knows, scored with the benchmark's own ROUGE-5 F1.

    python scripts/run_offline.py --repo LOGIS_CENTER --answers PROGRAM --log RUN.log -- python scripts/run_webmainbench_ways.py PROGRAM OUT --root ROOT [--part dev --count 1664]
    python scripts/run_webmainbench_ways.py count RUN.log          # what the run counted at its end, for the card
    python scripts/weigh_ways.py main=OUT/main.json whole=OUT/whole.json --chosen main

PROGRAM is ``crates/logis-pug/examples/main_html.rs`` of logis-center, a caller of the function the app will use. ``main``: the box it
chooses. ``whole``: nothing is chosen, all that a reader can see. ROOT as in run_webmainbench_official.py. Pages are named by their
number, their address stays in the data. What was read into the pages by the annotators' tool is removed first.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import run_webmainbench_official as official  # noqa: E402

from benchloop.evidence import fails  # noqa: E402

FRAME = {"script", "style", "noscript", "template", "head", "iframe", "object", "svg", "canvas", "video", "audio"}
RIGHT, HOLDS = 0.9, 0.95  # a page counts as read right, and as still holding its main text


def whole(html: str) -> str:
    import lxml.html
    try:
        page = lxml.html.fromstring(html)
    except Exception:  # a page nobody can parse shows nothing
        return ""
    found = page.find(".//body")
    body = page if found is None else found
    for part in list(body.iter()):
        if part is not body and part.getparent() is not None and (not isinstance(part.tag, str) or part.tag in FRAME):
            part.drop_tree()
    return lxml.html.tostring(body, encoding="unicode")


def held(right: str, found: str) -> float:
    """How much of the main text is still there, whatever stands around it."""
    import jieba
    from rouge_score.rouge_scorer import _create_ngrams
    want, have = (_create_ngrams(jieba.lcut(text), 5) for text in (right, found))
    return sum((want & have).values()) / total if (total := sum(want.values())) else 1.0


def score(job: tuple[str, str, dict[str, str]]) -> tuple[str, dict[str, float], float]:
    name, right, answers = job
    texts = {way: official.markdown(html) for way, html in answers.items()}
    return name, {way: official.f1(right, text) for way, text in texts.items()}, held(right, texts["whole"])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["count"]:
        print("\n".join(line for line in Path(sys.argv[2]).read_text(encoding="utf-8").split("\n") if line.startswith(("STAGE ", "FAILS ", "SCORE "))))
        return 0
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--part", choices=["dev", "holdout"], default="dev")
    parser.add_argument("--skip", type=int, default=0)
    parser.add_argument("--count", type=int, default=1664)
    parser.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) // 2))
    args = parser.parse_args()
    pages = {f"page {args.skip + number:05d}": page for number, page in enumerate(official.pages(args.root, args.part, args.skip, args.count), 1)}
    seen = {name: official.clean(page["html"]) for name, page in pages.items()}
    asked = "\n".join(json.dumps({"id": name, "html": html}) for name, html in seen.items()) + "\n"
    answered = subprocess.run([str(args.program)], input=asked, capture_output=True, encoding="utf-8", check=True).stdout
    chosen = {row["id"]: row["main_html"] or "" for row in map(json.loads, filter(str.strip, answered.split("\n")))}  # a page may hold other line ends inside its text
    if set(chosen) != set(pages):
        print(f"the program answered {len(chosen)} of {len(pages)} pages\nSTOP")
        return 1
    print(f"main_html answered {len(chosen)} pages", flush=True)
    with ProcessPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(score, [(name, page["convert_main_content"] or "", {"main": chosen[name], "whole": whole(seen[name])}) for name, page in pages.items()], chunksize=8))
    args.out.mkdir(parents=True, exist_ok=True)
    for way in ("main", "whole"):
        (args.out / f"{way}.json").write_text(json.dumps({name: scores[way] for name, scores, _ in rows}), encoding="utf-8")
    (args.out / "level.json").write_text(json.dumps({name: page["meta"]["level"] for name, page in pages.items()}), encoding="utf-8")
    kept, right = [name for name, _, share in rows if share >= HOLDS], [name for name, scores, _ in rows if scores["main"] >= RIGHT]
    print(f"STAGE 줄로 바꾸기: {len(kept)} of {len(rows)} pages still hold {HOLDS:.0%} of their main text when all that can be seen is kept")
    print(fails("줄로 바꾸기", sorted(set(pages) - set(kept))))
    print(f"STAGE 본문 고르기: {len(right)} of {len(rows)} pages were read right: the box that was chosen gives F1 {RIGHT} or more")
    print(fails("본문 고르기", sorted(set(pages) - set(right))))
    print("SCORE " + ", ".join(f"{way} {sum(scores[way] for _, scores, _ in rows) / len(rows):.4f}" for way in ("main", "whole")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
