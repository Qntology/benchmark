"""A match of our own island through a true H.264 stream: what does the player still read and see behind it?

    python scripts/real_stream.py FILM READER OUT.json --seed 998001 [--rules official_like] [--steps 9000] [--every 10] [--kbps 2000 4500 6000]

FILM is ``battle_film`` and READER ``battle_signs`` (examples of sandbox-game). Every step of the match goes into the encoder, as a stream carries
it: 1024x576 at 30 pictures a second, Constrained Baseline, 4:2:0, a key frame a second, colours BT.601 in limited range (the organiser's public
document). Every --every-th picture is read four ways: clean, behind the small stream our island puts on single pictures, and behind the true
one at each rate. The signs are held against the clean picture, the eye against what the island knows. Nothing leaves this computer.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import threading
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
WIDE, HIGH = 1024, 576
SIZE = WIDE * HIGH * 3
NEAR = 0.045  # radians between where somebody is and where the eye says: SAME_PLACE of senses.rs


def tell(truth: dict | None, clean: dict, said: dict, count: Counter) -> None:
    """Adds how this answer compares: signs with the clean picture's where the island tells nothing, sights with the island's."""
    known = {} if truth is None else {"health": truth["health"], **({"mag": truth["mag"]} if truth["armed"] and truth["aloft"] is None else {})}
    for name, value in {**clean["signs"], **known}.items():
        if name == "map_open" or value in (None, False, 0) and said["signs"][name] == value:
            if name == "map_open":
                count["map_open asked"] += 1
                count["map_open right"] += said["signs"][name] == value
            continue
        count[f"{name} asked"] += 1
        close = isinstance(value, (int, float)) and not isinstance(value, bool) and name in ("health", "heading") and said["signs"][name] is not None
        count[f"{name} right"] += abs(said["signs"][name] - value) <= 2 if close else said["signs"][name] == value
        if said["signs"][name] in (None, False) and value not in (None, False):
            count[f"{name} unread"] += 1
    for name in ("place", "zone"):
        # Of a near map only a part of the zone is seen; there the clean reading is no truth.
        if clean[name] is not None and (name == "place" or clean["signs"]["tile"] is None):
            count[f"{name} asked"] += 1
            count[f"{name} right"] += said[name] is not None and max(abs(a - b) for a, b in zip(clean[name], said[name], strict=True)) <= 2.0
    # Through the sights the picture is magnified, and the reader, who has nothing but the picture, does not know it.
    if truth is None or truth["map_open"] or truth["aloft"] is not None or truth.get("aiming"):
        return
    for name in ("people", "things"):
        left = list(said[name])
        for at in truth[name]:
            count[f"{name} there"] += 1
            hit = min(left, key=lambda s: math.hypot(s[0] - at[0], s[1] - at[1]), default=None)
            if hit is not None and math.hypot(hit[0] - at[0], hit[1] - at[1]) < NEAR:
                count[f"{name} seen"] += 1
                left.remove(hit)
        count[f"{name} invented"] += len(left)


def armed_wrong(truth: dict, said: dict, count: Counter) -> None:
    """The player takes a number of rounds for a rifle: how often is that wrong, and which way."""
    if truth["map_open"] or truth["aloft"] is not None:
        return
    count["rifle asked"] += 1
    count["rifle missed"] += truth["armed"] and said["signs"]["mag"] is None
    count["rifle invented"] += not truth["armed"] and said["signs"]["mag"] is not None


def surroundings(told: Path) -> dict[str, str]:
    """What the match is played with. From where it looks is the player's own choice, as in the app."""
    return {**{name: value for name, value in os.environ.items() if name != "BATTLE_VIEWS"}, "BATTLE_TRUTH": str(told)}


def main() -> int:
    from benchloop import battle_world  # noqa: PLC0415
    from benchloop.aubg.video import Decoder, Encoder, rgb  # noqa: PLC0415 — needs av

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("film", type=Path)
    parser.add_argument("reader", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--rules", default="official_like", choices=("official_like", "official_close", "official_graded", "field"), help="how the match is drawn")
    parser.add_argument("--steps", type=int, default=9000)
    parser.add_argument("--first", type=int, default=2400, help="the step the stream begins with; before it the player is in the air")
    parser.add_argument("--every", type=int, default=10)
    parser.add_argument("--kbps", type=int, nargs="+", default=[2000, 4500, 6000])
    parser.add_argument("--eye", type=Path, help="another quick eye for the reader; the match is played with its own")
    args = parser.parse_args()
    ways = ["clean", "ours", *(f"h264 {k}" for k in args.kbps)]
    with tempfile.TemporaryDirectory() as folder:
        told = Path(folder) / "truth.jsonl"
        film = subprocess.Popen([str(args.film), str(args.seed), args.rules, "high"], stdout=subprocess.PIPE, stderr=(Path(folder) / "film.txt").open("wb"), env=surroundings(told))
        reader = subprocess.Popen([str(args.reader), args.rules], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(Path(folder) / "reader.txt").open("wb"), env={**os.environ, **({"BATTLE_EYE": str(args.eye)} if args.eye else {})})
        answers: list[dict] = []
        listener = threading.Thread(target=lambda: answers.extend(json.loads(line) for line in reader.stdout))
        listener.start()
        streams = [(Encoder(30, k), Decoder(30, 30)) for k in args.kbps]
        sizes, asked, step = [0] * len(streams), [], 0
        while step < args.steps and len(picture := film.stdout.read(SIZE)) == SIZE:
            film.stdout.read(int.from_bytes(film.stdout.read(4), "little") * 2)
            step += 1
            if step <= args.first:
                continue
            behind = []
            for i, (encoder, decoder) in enumerate(streams):
                unit = encoder.feed(picture)
                sizes[i] += len(unit)
                behind.append(decoder.feed(unit, step))
            if step % args.every == 0:
                if any(b is None for b in behind):
                    raise SystemExit(f"step {step}: the stream could not be read back")
                for how, shown in [(0, picture), (1, picture), *((0, rgb(b)) for b in behind)]:
                    reader.stdin.write(bytes([how]) + shown)
                asked.append(step - 1)
        film.stdout.close()
        stopped = step >= args.steps
        if stopped and film.poll() is None:
            film.kill()
        ended = film.wait()
        reader.stdin.close()
        listener.join()
        said = (Path(folder) / "reader.txt").read_text(encoding="utf-8", errors="replace")
        if broken := battle_world.broken(said):
            raise SystemExit(f"the eye failed: {broken[0]}")
        if reader.wait() or not stopped and ended:
            raise SystemExit(f"a program failed: {said[-400:]} {(Path(folder) / 'film.txt').read_text(encoding='utf-8', errors='replace')[-400:]}")
        if not asked:
            raise SystemExit(f"the match ended at step {step}, before anything was read")
        # A film that was stopped may have left half a line.
        truths = [json.loads(line) for line in told.read_text(encoding="utf-8").splitlines(keepends=True) if line.endswith("}\n")]
    if len(answers) != len(asked) * len(ways):
        raise SystemExit(f"{len(answers)} answers to {len(asked) * len(ways)} pictures")
    counts = {way: Counter() for way in ways}
    for n, at in enumerate(asked):
        said = answers[n * len(ways):(n + 1) * len(ways)]
        truth = truths[at] if at < len(truths) else None
        for way, one in zip(ways, said, strict=True):
            tell(truth, said[0], one, counts[way])
            if truth is not None:
                armed_wrong(truth, one, counts[way])
    rates = {f"h264 {k}": round(size * 8 / 1000 / ((step - args.first) / 30)) for k, size in zip(args.kbps, sizes, strict=True)}
    args.out.write_text(json.dumps({"seed": args.seed, "rules": args.rules, "steps": step, "pictures": len(asked), "with_truth": sum(a < len(truths) for a in asked), "kbps": rates, "counts": counts}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(rates), len(asked), "pictures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
