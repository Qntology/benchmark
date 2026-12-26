#!/usr/bin/env python3
"""Rude and clean texts in twelve languages through premium-discount's app: the relay of benchmark.profanity-12.

    python scripts/run_offline.py --repo … --log RUN.log --set PD_MODEL_DIR=… --set PD_DATA_DIR=<empty> -- python scripts/run_filter_texts.py run PROGRAM ANSWERS.jsonl --texts TEXTS.jsonl
    … run_filter_texts.py run PROGRAM ANSWERS.jsonl --ordinary        # our own polite sentences whose words look rude to an English list
    python scripts/run_filter_texts.py count ANSWERS.jsonl
    python scripts/run_filter_texts.py score ANSWERS.jsonl SCORES.json [--slices LANGUAGES.json] [--clean CLEAN.json]     # 1 for a text that was judged right

TEXTS.jsonl holds id, lang, rude and text. It stays on this machine; the answers name the texts by their id only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import answering_server, filter_world, meaning_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=["run", "count", "score"])
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--texts", type=Path)
    parser.add_argument("--ordinary", action="store_true")
    parser.add_argument("--slices", type=Path, help="score: the language of every text")
    parser.add_argument("--clean", type=Path, help="score: the same for the clean texts alone, to guard them")
    args = parser.parse_args()
    if args.do == "run":
        texts = filter_world.ordinary() if args.ordinary else [json.loads(line) for line in args.texts.read_text(encoding="utf-8").splitlines()]
        with answering_server.Server(ranks=False) as server, args.files[1].open("w", encoding="utf-8") as out:
            app = meaning_world.App(args.files[0], {**os.environ, "PD_SERVER_URL": server.url()})
            print("cmd_app_status", json.dumps(app.call("cmd_app_status"), ensure_ascii=False)[:300], flush=True)
            for answer in filter_world.ask_app(app, texts, server):
                out.write(json.dumps(answer) + "\n")
            for command, times in app.asked.items():
                print(f"{command} answered {times} times", flush=True)
            app.close()
        print("FILTER_END")
        return 0
    answers = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    if args.do == "score":
        right = {name: float(ok) for name, ok in filter_world.by_leg(answers)[filter_world.LEGS[0]].items()}
        args.files[1].write_text(json.dumps(right), encoding="utf-8")
        if args.slices:
            args.slices.write_text(json.dumps({answer["id"]: answer["lang"] for answer in answers}), encoding="utf-8")
        if args.clean:
            args.clean.write_text(json.dumps({answer["id"]: right[answer["id"]] for answer in answers if not answer["rude"]}), encoding="utf-8")
        print(f"{sum(right.values()) / len(right):.4f} of {len(right)} texts judged right")
        return 0
    if all(" ordinary " in answer["id"] for answer in answers):
        checks = filter_world.by_leg(answers)[filter_world.LEGS[0]]
        print(f"STAGE {filter_world.COMES_IN}: {sum(checks.values())} of {len(checks)} polite sentences came in although a word of theirs looks rude to an English list")
        print(fails(filter_world.COMES_IN, [name for name, ok in checks.items() if not ok]))
        return 0
    for (leg, checks), means in zip(filter_world.by_leg(answers).items(), filter_world.MEANS):
        print(f"STAGE {leg}: {sum(checks.values())} of {len(checks)} {means}")
        print(fails(leg, [name for name, ok in checks.items() if not ok]))
    for lang, parts in filter_world.by_language(answers).items():
        (caught, rude), (kept, clean) = parts[True], parts[False]
        print(f"  {lang}: rude blocked {caught}/{rude}, clean taken {kept}/{clean}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
