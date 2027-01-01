"""Films a match of our own island from its first step to its last.

    python scripts/film_match.py PROGRAM OUT.mp4 --seed 996091 [--rules official_like] [--bots high] [--try no-settle] [--expect-place 1 --expect-points 18]

PROGRAM is ``battle_film`` (an example of sandbox-game). It plays the seed again as the app does; the same program gives the same match, and
``--expect-*`` stops when it did not. Picture and sound are what the player gets, before the stream takes its part. Not an official match.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import threading
from fractions import Fraction
from pathlib import Path

WIDE, HIGH, STEPS, RATE = 1024, 576, 30, 32000


def surroundings(rule: str) -> dict[str, str]:
    """What the program is started with. From where it looks and with which eye is the player's own choice, as in the app: a film once showed the
    first person in every match because this said so."""
    return {**{name: value for name, value in os.environ.items() if name not in ("BATTLE_VIEWS", "BATTLE_EYE")}, "BATTLE_TRY": rule}


def film(program: Path, out: Path, seed: int, rules: str, bots: str, rule: str, after_s: float = 4.0, *, place: int | None = None, points: int | None = None) -> tuple[str, int]:
    """A film of another match than the counted one stays beside OUT and does not take its place. The line in which the program says how the match ended, and how many steps were filmed."""
    import av  # noqa: PLC0415 — only for filming
    import numpy as np  # noqa: PLC0415

    run = subprocess.Popen([str(program), str(seed), rules, bots], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=surroundings(rule), bufsize=1 << 22)
    said: list[bytes] = []
    listener = threading.Thread(target=lambda: said.extend(run.stderr), daemon=True)
    listener.start()
    part = out.with_suffix(".part.mp4")
    steps = heard = 0
    with av.open(str(part), "w", format="mp4", options={"movflags": "faststart"}) as box:
        picture = box.add_stream("libx264", rate=STEPS, options={"crf": "23", "preset": "veryfast"})
        shape = picture.codec_context
        shape.width, shape.height, shape.pix_fmt, shape.time_base = WIDE, HIGH, "yuv420p", Fraction(1, STEPS)
        sound = box.add_stream("aac", rate=RATE, layout="stereo")
        size, last = WIDE * HIGH * 3, None

        def show(rgb: bytes) -> None:
            nonlocal steps
            shown = av.VideoFrame.from_ndarray(np.frombuffer(rgb, np.uint8).reshape(HIGH, WIDE, 3), format="rgb24")
            shown.pts, shown.time_base = steps, Fraction(1, STEPS)
            box.mux(picture.encode(shown))
            steps += 1

        while len(rgb := run.stdout.read(size)) == size:
            many = int.from_bytes(run.stdout.read(4), "little")
            samples = np.frombuffer(run.stdout.read(many * 2), "<i2").reshape(1, -1)
            show(rgb)
            last = rgb
            if samples.size:
                piece = av.AudioFrame.from_ndarray(samples.copy(), format="s16", layout="stereo")
                piece.sample_rate, piece.pts, piece.time_base = RATE, heard, Fraction(1, RATE)
                heard += piece.samples
                box.mux(sound.encode(piece))
        played = steps
        for _ in range(int(after_s * STEPS) if last else 0):
            show(last)
        box.mux(picture.encode(None))
        box.mux(sound.encode(None))
    run.wait()
    listener.join(timeout=5)
    text = b"".join(said).decode("utf-8", "replace")
    ended = next((line for line in text.splitlines() if line.startswith("[FILM]")), "")
    if run.returncode or not ended:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"the match did not come to its end: {text[-600:]}")
    if not unlike(ended, place, points):
        os.replace(part, out)
    return ended, played


def unlike(ended: str, place: int | None, points: int | None) -> str:
    """Why this is not the match that was counted, or nothing."""
    said = {name: int(value) for name, value in re.findall(r"(place|points) (\d+)", ended)}
    wrong = [f"{name} {said.get(name)} and not {want}" for name, want in (("place", place), ("points", points)) if want is not None and said.get(name) != want]
    return ", ".join(wrong)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("program", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--rules", default="official_like", choices=("official_like", "official_screen", "official_close", "official_graded", "field"))
    parser.add_argument("--bots", default="high", choices=("low", "middle", "high"))
    parser.add_argument("--try", dest="rule", default="", help="rules on trial, as in BATTLE_TRY")
    parser.add_argument("--expect-place", type=int)
    parser.add_argument("--expect-points", type=int)
    args = parser.parse_args()
    ended, steps = film(args.program.resolve(), args.out, args.seed, args.rules, args.bots, args.rule, place=args.expect_place, points=args.expect_points)
    print(ended)
    if why := unlike(ended, args.expect_place, args.expect_points):
        print(f"STOP: this is another match than the one that was counted: {why}")
        return 1
    print(f"{steps} steps, {steps / STEPS / 60:.1f} minutes, {args.out.stat().st_size / 1e6:.0f} MB: {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
