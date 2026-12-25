#!/usr/bin/env python3
"""Belebele answered by premium-discount's app: passages in twelve languages in one archive, questions in all of them.

    python scripts/run_offline.py --log RUN.log --set PD_MODEL_DIR=… --set PD_DATA_DIR=<empty> -- python scripts/run_passages.py run PROGRAM ANSWERS.jsonl --data BELEBELE --part explore
    python scripts/run_passages.py score ANSWERS.jsonl SCORES.json --what all [--groups GROUPS.json --slices SLICES.json]
    python scripts/run_passages.py count ANSWERS.jsonl          # what every leg of the relay gave, for the card of benchmark.belebele
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import answering_server, passage_world  # noqa: E402
from benchloop.evidence import fails  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("do", choices=["run", "score", "count"])
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--data", type=Path, help="folder with one file per language")
    parser.add_argument("--part", choices=list(passage_world.PARTS))
    parser.add_argument("--each", type=int, default=1, help="questions of a passage in a language")
    parser.add_argument("--what", choices=["all", "first"], default="all")
    parser.add_argument("--groups", type=Path)
    parser.add_argument("--slices", type=Path)
    args = parser.parse_args()
    if args.do == "run":
        passages, questions = passage_world.read(args.data, args.part)
        questions = passage_world.pick(questions, args.each)
        # the app takes no more than a thousand texts that wait for its server, so one on this machine takes them
        with answering_server.Server(ranks=False) as server:
            app = passage_world.App(args.files[0], {**os.environ, "PD_SERVER_URL": server.url()})
            print("cmd_app_status", json.dumps(app.call("cmd_app_status"), ensure_ascii=False)[:300], flush=True)
            print(f"{len(passages)} passages, {len(questions)} questions of the part {args.part}", flush=True)
            with args.files[1].open("w", encoding="utf-8") as out:
                for answer in passage_world.ask_app(app, passages, questions, server):
                    out.write(json.dumps(answer, ensure_ascii=False) + "\n")
            for command, times in app.asked.items():
                print(f"{command} answered {times} times", flush=True)
            app.close()
            print(f"{len(server.kept)} passages reached the server, {sum(server.asked.values())} requests, {len(server.refused)} refused by it")
        print("PASSAGES_END")
        return 0
    answers = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    if args.do == "count":
        for (leg, checks), means in zip(passage_world.by_leg(answers).items(), passage_world.MEANS):
            print(f"STAGE {leg}: {sum(checks.values())} of {len(checks)} {means}")
            print(fails(leg, [name for name, ok in checks.items() if not ok]))
        for what in ("all", "first"):
            found = passage_world.scores(answers, what)
            print(f"SCORE {what}: {sum(found.values()) / len(found):.4f} over {len(found)} questions, {answers[0]['stored']} passages in the archive")
        return 0
    found = passage_world.scores(answers, args.what)
    args.files[1].write_text(json.dumps(found), encoding="utf-8")
    for file, key in ((args.groups, "passage"), (args.slices, "lang")):
        if file:
            file.write_text(json.dumps({answer["case"]: answer[key] for answer in answers}), encoding="utf-8")
    print(f"{args.what}: {sum(found.values()) / len(found):.4f} over {len(found)} questions, {answers[0]['stored']} passages in the archive")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
