#!/usr/bin/env python3
"""How much can our player read of a recording? A person played and recorded it; this reads the finished file and nothing else.

    python scripts/read_recording.py look  MATCH.mp4 OUT                       # is the file fit for it? pictures of the moments, and a table to fill in
    python scripts/read_recording.py ask   MATCH.mp4 OUT --program LINES.exe   # what the player reads, sees and hears at those moments
    python scripts/read_recording.py count OUT                                 # beside what a person wrote into OUT/truth.csv

``--every 10`` takes a moment every ten seconds, ``--at 12.5,40`` these. In truth.csv an empty field asks nothing and ``-`` means "not on the screen".
The official game sends pictures of 1024x576: record at that size (a bigger 16:9 recording is brought to it).
OUT has to lie outside the repository: the pictures are of somebody else's game and are for this machine only. No game is started, watched or steered.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.aubg import recording  # noqa: E402
from benchloop.aubg.rules import RATE  # noqa: E402


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["look", "ask", "count"])
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--every", type=float, default=10)
    parser.add_argument("--at", default="")
    parser.add_argument("--program", type=Path, help="the runtime of louis-vision without a window (lines)")
    args = parser.parse_args()
    out = args.files[-1].resolve()
    if out.is_relative_to(ROOT):
        print("STOP: choose a folder outside the repository. Pictures of the game do not belong in it")
        return 1
    if args.what == "count":
        truth = recording.table(out / "truth.csv")
        said = {row.pop("second"): row for row in map(json.loads, (out / "said.jsonl").read_text(encoding="utf-8").splitlines())}
        found = recording.count(truth, said)
        if not found:
            print(f"Nothing is written into {out / 'truth.csv'} yet")
            return 1
        for name, tally in found.items():
            print(f"{name:15} right {tally['right']:3} of {sum(tally.values()):3} | wrong {tally['wrong']}, not read {tally['unread']}, read though it was not there {tally['invented']}")
        return 0
    if len(args.files) != 2:
        parser.error("name the recording and the folder")
    source = args.files[0]
    try:
        about = recording.facts(source)
    except recording.NotARecording as error:
        print(f"STOP: {error}")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    print(f"{source.name}: {about['seconds']} s, {about['wide']}x{about['high']}, {about['fps']} a second, {about['codec']}, sound {about['sound']}")
    for words in about["warnings"]:
        print(f"WARNING: {words}")
    known = out / "truth.csv"
    seconds = list(recording.table(known)) if known.exists() and not args.at else recording.moments(about["seconds"], args.every, [float(s) for s in args.at.split(",") if s])
    if args.what == "look":
        for second, rgb in recording.pictures(source, seconds):
            recording.sheet(rgb).save(out / f"at_{second:07.2f}.png")
        recording.write_table(known, seconds)
        print(f"{len(seconds)} moments in {out}. Fill in truth.csv from the pictures, then ask")
        return 0
    if not args.program:
        parser.error("--program is needed to ask")
    from benchloop.meaning_world import App
    app, heard, rows = App(args.program, os.environ), recording.sound(source), {}
    for second, rgb in recording.pictures(source, seconds):
        end = int(second * RATE) * 4
        reply = app.call("battle_sense", rgb_base64=base64.b64encode(rgb).decode(), audio_base64=base64.b64encode(heard[max(end - RATE * 4, 0):end]).decode())
        if not reply.get("ok"):
            print(f"STOP: {reply.get('error')}")
            return 1
        if reply["result"]["senses"] != "learned":
            print("STOP: the player has no eyes here; start it with GEMMA2_DIR")
            return 1
        rows[second] = {**recording.said_of(reply["result"]), "sights": reply["result"]["sights"], "noises": reply["result"]["noises"]}
    app.close()
    (out / "said.jsonl").write_text(recording.dumps(rows), encoding="utf-8")
    n = len(rows) or 1
    print(f"Asked {len(rows)} moments. Heading read in {sum(r['heading_deg'] is not None for r in rows.values())}, a magazine in {sum(r['mag'] is not None for r in rows.values())}, "
          f"somebody seen in {sum(r['people'] > 0 for r in rows.values())}, a shot heard in {sum(r['shot_right_deg'] is not None for r in rows.values())} of {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
