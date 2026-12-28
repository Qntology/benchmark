"""Reads a recording the user made of their own screen, to learn how much of a real picture and sound our player can read.

It opens files only: no screen, no camera, no address, and it sends nothing anywhere. Nothing here can touch a game.
"""
from __future__ import annotations

import csv
import io
import json
import math
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from .rules import HIGH, RATE, WIDE

# What is asked of every moment: the column of the table a person fills in, and how near an answer has to be.
FIELDS = {"health": 3.0, "mag": 0.0, "spare": 0.0, "heading_deg": 3.0, "map_open": 0.0}
ASKED = ["second", *FIELDS, "people", "shot_right_deg", "note"]
# Where the signs are in the pictures of the public documents, as parts of the width and the height (docs/battleground_frames.md, 6), for the enlarged pieces.
PLACES = {"compass": (0.30, 0.0, 0.70, 0.09), "bottom": (0.30, 0.88, 0.70, 1.0), "left alive": (0.82, 0.0, 1.0, 0.11), "small map": (0.80, 0.66, 1.0, 1.0)}
SHAPE = WIDE / HIGH


class NotARecording(ValueError):
    pass


def opened(path: Path) -> Any:
    import av
    path = Path(path)
    if not path.is_file():
        raise NotARecording(f"{path}: only a file on this machine is read")
    try:
        found = av.open(str(path.resolve()), options={"protocol_whitelist": "file"})
    except (av.FFmpegError, OSError) as error:
        raise NotARecording(f"{path.name}: not a video this machine can read ({error})") from error
    if not found.streams.video:
        raise NotARecording(f"{path.name}: there is no picture in it")
    return found


def facts(path: Path) -> dict[str, Any]:
    """What the file is, and what about it would spoil the reading."""
    with opened(path) as file:
        v, a = file.streams.video[0], file.streams.audio[0] if file.streams.audio else None
        out = {"seconds": round(float(file.duration or 0) / 1e6, 1), "wide": v.codec_context.width, "high": v.codec_context.height, "fps": round(float(v.average_rate or 0), 2),
               "codec": v.codec_context.name, "sound": None if a is None else {"rate": a.codec_context.sample_rate, "channels": a.codec_context.channels}}
    out["warnings"] = [words for words, true in (
        (f"the picture is {out['wide']}x{out['high']}: 16:9 is needed, or every sign lies elsewhere", abs(out["wide"] / out["high"] / SHAPE - 1) > 0.01),
        ("smaller than 1024x576: small numbers are lost", out["wide"] < WIDE), ("fewer than 25 pictures a second", out["fps"] < 25),
        ("there is no sound: hearing cannot be measured", a is None), ("the sound has one channel: no side can be heard", a is not None and out["sound"]["channels"] < 2)) if true]
    return out


def _colours(frame: Any) -> bytes:
    """1024x576 rgb8, by the colours the file names; a big picture that names none is taken for BT.709, as recorders write it."""
    from av.video.reformatter import ColorRange, Colorspace
    space = int(frame.colorspace)
    source = Colorspace.ITU709 if space == 1 or space not in (1, 5, 6) and frame.height >= 720 else Colorspace.ITU601
    full = ColorRange.JPEG if int(frame.color_range) == 2 or "yuvj" in frame.format.name else ColorRange.MPEG
    rgb = frame.reformat(width=WIDE, height=HIGH, format="rgb24", interpolation="AREA", src_colorspace=source, src_color_range=full, dst_color_range=ColorRange.JPEG)
    plane = rgb.planes[0]
    raw = bytes(plane)
    return raw if plane.line_size == WIDE * 3 else b"".join(raw[y * plane.line_size:y * plane.line_size + WIDE * 3] for y in range(HIGH))


def pictures(path: Path, seconds: Sequence[float]) -> Iterator[tuple[float, bytes]]:
    """The picture that was on the screen at each of these seconds, in order."""
    with opened(path) as file:
        stream = file.streams.video[0]
        begin = float((stream.start_time or 0) * stream.time_base)
        for second in sorted(seconds):
            file.seek(max(int((second + begin) / stream.time_base), 0), stream=stream, backward=True)
            shown = None
            for frame in file.decode(stream):
                if frame.pts is not None and float(frame.pts * stream.time_base) - begin > second + 1e-6 and shown is not None:
                    break
                shown = frame
            if shown is not None:
                yield second, _colours(shown)


def sound(path: Path) -> bytes:
    """All of its sound as the player hears it: 32 kHz, left and right in turn, s16le; silent where the file has none before the picture begins."""
    import av
    with opened(path) as file:
        if not file.streams.audio:
            return b""
        stream, out = file.streams.audio[0], io.BytesIO()
        video = file.streams.video[0]
        begin = float((video.start_time or 0) * video.time_base)
        late = float((stream.start_time or 0) * stream.time_base) - begin
        to = av.AudioResampler(format="s16", layout="stereo", rate=RATE)
        for frame in file.decode(stream):
            for piece in to.resample(frame):
                out.write(bytes(piece.planes[0])[:piece.samples * 4])
        for piece in to.resample(None):
            out.write(bytes(piece.planes[0])[:piece.samples * 4])
    raw, shift = out.getvalue(), round(abs(late) * RATE) * 4
    return bytes(shift) + raw if late > 0 else raw[shift:]


def moments(seconds: float, every: float, at: Sequence[float] = ()) -> list[float]:
    return sorted({round(float(s), 2) for s in at if 0 <= s < seconds}) if at else [round(every * (k + 0.5), 2) for k in range(int(seconds / every))]


def sheet(rgb: bytes) -> Any:
    """The picture, and below it the places of its signs three times as big, for whoever fills the table in."""
    from PIL import Image
    whole = Image.frombytes("RGB", (WIDE, HIGH), rgb)
    out = Image.new("RGB", (WIDE, HIGH + 420), (30, 30, 30))
    out.paste(whole, (0, 0))
    x, y, tall = 0, HIGH + 6, 0
    for a, b, c, d in PLACES.values():
        piece = whole.crop((int(a * WIDE), int(b * HIGH), int(c * WIDE), int(d * HIGH)))
        by = min(2.4, 400 / piece.height)
        piece = piece.resize((int(piece.width * by), int(piece.height * by)), Image.Resampling.LANCZOS)
        if x + piece.width > WIDE:
            x, y, tall = 0, y + tall + 6, 0
        out.paste(piece, (x, y))
        x, tall = x + piece.width + 6, max(tall, piece.height)
    return out


def table(path: Path) -> dict[float, dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return {round(float(row["second"]), 2): {k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(file) if (row.get("second") or "").strip()}


def write_table(path: Path, seconds: Sequence[float]) -> None:
    """Empty, to be filled in by a person. An existing one is never written over."""
    if Path(path).exists():
        return
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows([ASKED, *([f"{s:g}"] + [""] * (len(ASKED) - 1) for s in seconds)])


def said_of(reply: dict[str, Any]) -> dict[str, Any]:
    """The player's answer in the words of the table."""
    signs = reply["signs"]
    heading = signs["heading"]
    shots = [n for n in reply["noises"] if n["kind"] == "shot"]
    return {"health": signs["health"], "mag": signs["mag"], "spare": signs["spare"] if signs["mag"] is not None else None, "heading_deg": None if heading is None else math.degrees(heading) % 360,
            "map_open": int(signs["map_open"]), "people": sum(s["kind"] == "person" for s in reply["sights"]), "shot_right_deg": max(shots, key=lambda n: n["sure"])["right_deg"] if shots else None}


def _off(name: str, a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180) if name.endswith("_deg") else abs(a - b)


def _folded(deg: float) -> float:
    """A still head hears before and behind alike."""
    return math.degrees(math.asin(math.sin(math.radians(deg))))


def count(truth: dict[float, dict[str, str]], said: dict[float, dict[str, Any]]) -> dict[str, dict[str, int]]:
    """Per question: right, wrong, and not read at all. An empty field of the table asks nothing; a dash says that it is not on the screen."""
    out: dict[str, dict[str, int]] = {}
    for second, row in truth.items():
        if second not in said:
            continue
        for name in (*FIELDS, "people", "shot_right_deg"):
            if not (words := row.get(name, "")):
                continue
            got, tally = said[second].get(name), out.setdefault(name, {"right": 0, "wrong": 0, "unread": 0, "invented": 0})
            if words == "-":
                tally["right" if got is None else "invented"] += 1
            elif got is None:
                tally["unread"] += 1
            elif name == "shot_right_deg":
                tally["right" if abs(_folded(float(words)) - _folded(got)) <= 20 else "wrong"] += 1
            else:
                tally["right" if _off(name, float(words), float(got)) <= FIELDS.get(name, 0.0) else "wrong"] += 1
    return out


def dumps(rows: dict[float, dict[str, Any]]) -> str:
    return "".join(json.dumps({"second": s, **row}, ensure_ascii=False) + "\n" for s, row in rows.items())
