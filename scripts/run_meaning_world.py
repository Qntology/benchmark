#!/usr/bin/env python3
"""premium-discount's app with an archive in twelve languages: store opinions and rude lines, then search them.

    python scripts/run_offline.py --log RUN.log --set PD_MODEL_DIR=… --set PD_DATA_DIR=<empty> -- python scripts/run_meaning_world.py run PROGRAM ANSWERS.jsonl --drafts FOLDER --lines DETOX_DEV --checkout PREMIUM_DISCOUNT --built PREMIUM_DISCOUNT --modules NODE_MODULES
    python scripts/run_meaning_world.py count ANSWERS.jsonl --drafts FOLDER --lines DETOX_DEV [--by lang]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import meaning_world, pd_server  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

MEANS = {"검사와 거르기": (("rude", "polite"), "lines were judged rightly: the rude ones stay out and the others come in"),
         "뜻 벡터": (("same",), "texts that say the same in twelve languages are the first twelve for a sentence that says it with other words"),
         "저장하고 보내기": (("stored at once", "still fast later", "stored once", "no rude one is stored", "blocked stay here"), "texts were taken without waiting for a server that cannot be reached and as fast in a full archive as in an empty one, and the server has each once when it is back, but no rude one; what was blocked never leaves"),
         "내 글에서 찾기": (("asked",), "short questions find first a text that says what they ask, not the opposite"),
         "합쳐 보여 주기": (("merged", "answered at once", "with the server", "found by another"), "questions get a right first answer without a server, with it and for another person, nothing is shown twice, and searches do not wait")}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["run", "count"])
    parser.add_argument("files", type=Path, nargs="+", help="run: PROGRAM ANSWERS, count: ANSWERS")
    parser.add_argument("--drafts", type=Path, required=True)
    parser.add_argument("--lines", required=True, help="the development set without its ending: LINES.jsonl and LINES.meta.jsonl")
    parser.add_argument("--each", type=int, default=8)
    parser.add_argument("--topics", type=int, help="only the first topics, to see quickly whether everything fits together")
    parser.add_argument("--checkout", type=Path, help="run: premium-discount's checkout")
    parser.add_argument("--built", type=Path, help="run: a checkout with workers/www/build and workers/cron/build")
    parser.add_argument("--modules", type=Path, help="run: a node_modules with miniflare")
    parser.add_argument("--by", choices=["lang", "kind"])
    parser.add_argument("--head", action="store_true", help="count: the model folder held the head that judges rude texts, so only its stage is counted")
    args = parser.parse_args()
    topics = json.loads((ROOT / "src/benchloop/meaning_topics.json").read_text(encoding="utf-8"))
    topics = dict(list(topics.items())[:args.topics])
    world = [*meaning_world.opinions(args.drafts, topics), *meaning_world.lines(Path(f"{args.lines}.jsonl"), Path(f"{args.lines}.meta.jsonl"), args.each)]
    if args.what == "run":
        other = Path(os.environ["PD_DATA_DIR"] + "_other")
        if other.exists() and any(other.iterdir()):
            print(f"{other} remembers an earlier run\nSTOP")
            return 1
        shown: set[str] = set()
        with pd_server.Server(args.checkout, args.built, args.modules, Path(os.environ["PD_DATA_DIR"] + "_server")) as server, args.files[1].open("w", encoding="utf-8") as out:
            server.rude([text.text for text in world if text.about[0] == "rude"])
            server.close()  # at first nobody answers there
            top = len(meaning_world.LANGS)
            people = {os.environ["PD_DATA_DIR"]: (lambda app: meaning_world.ask_app(app, world, top), lambda app: meaning_world.come_back(app, server, world, top)),
                      str(other): (lambda app: meaning_world.ask_with_server(app, server, world, top, "other"),)}
            for person, (folder, acts) in enumerate(people.items(), 1):
                app = meaning_world.App(args.files[0], {**os.environ, "PD_SERVER_URL": server.url(person), "PD_DATA_DIR": folder})
                print("cmd_app_status", json.dumps(app.call("cmd_app_status"), ensure_ascii=False)[:300], flush=True)
                for act in acts:
                    for answer in act(app):
                        out.write(json.dumps(answer, ensure_ascii=False) + "\n")
                        if answer["command"] not in shown:  # what the app itself says, once for each command
                            shown.add(answer["command"])
                            print(answer["command"], json.dumps(answer["reply"], ensure_ascii=False)[:300], flush=True)
                app.close()
        print("MEANING_WORLD_END")
        return 0
    answers = [json.loads(line) for line in args.files[0].read_text(encoding="utf-8").splitlines()]
    stored = sum(text.kind == "text" for text in world)
    print(f"{stored} opinions about {len({text.about for text in world if text.kind == 'text'})} claims, {len(answers)} answers, {sum(answer['seconds'] for answer in answers):.0f} s")
    failed: dict[str, list[str]] = {}
    found = meaning_world.judge(answers, world, failed)
    stages = {"욕설 점수": MEANS["검사와 거르기"]} if args.head else MEANS
    for stage, (parts, means) in stages.items():
        right, total = (sum(found.get(part, (0, 0))[i] for part in parts) for i in (0, 1))
        print(f"STAGE {stage}: {right} of {total} {means} ({', '.join('{} {}/{}'.format(part, *found.get(part, (0, 0))) for part in parts)})")
        print(fails(stage, [f"{part} {name}" for part in parts for name in failed.get(part, [])]))
    if args.by:
        for group in sorted({answer[args.by] for answer in answers}):
            own = meaning_world.judge([answer for answer in answers if answer[args.by] == group], world)
            print(f"  {group}: " + ", ".join(f"{part} {right}/{total}" for part, (right, total) in sorted(own.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
