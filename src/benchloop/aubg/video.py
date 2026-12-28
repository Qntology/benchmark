"""H.264 as the public document describes the Asynchronous stream: Constrained Baseline, 8-bit 4:2:0, no B-frames, one access unit a message, a key
frame with its parameter sets about once a second, colours BT.601 in limited range, which the stream does not say.

:class:`Decoder` reads it, :class:`Encoder` makes such a stream for the mock server. Both need the package ``av``; without it only JPEG is read.
"""
from __future__ import annotations

import importlib.util
from typing import Any

from .rules import HIGH, WIDE


def can_read() -> bool:
    return importlib.util.find_spec("av") is not None


def units(data: bytes) -> list[int]:
    """The kinds of the NAL units in an access unit in Annex-B form."""
    out, at = [], data.find(b"\0\0\1")
    while at >= 0 and at + 3 < len(data):
        out.append(data[at + 3] & 0x1F)
        at = data.find(b"\0\0\1", at + 3)
    return out


def is_key(data: bytes) -> bool:
    """A picture that needs no other, with the parameter sets a new decoder needs."""
    kinds = units(data)
    return 5 in kinds and 7 in kinds and 8 in kinds


class Decoder:
    """Every access unit has to pass through it, in order. After a gap, a fault or a new connection it says nothing until the next key frame:
    a picture put together on a missing one looks right and is not."""

    def __init__(self, fps: float = 30, hz: float = 30) -> None:
        import av
        self.av, self.apart = av, max(hz / max(fps, 1), 1.0)
        self.codec: Any = None
        self.last: int | None = None
        self.waited, self.faults, self.read = 0, 0, 0

    def forget(self) -> None:
        """The line broke: what comes next does not follow what came before."""
        self.codec, self.last = None, None

    def feed(self, data: bytes, tick: int) -> Any | None:
        """The picture of this unit, not yet as colours (:func:`rgb`), or ``None``."""
        key = is_key(data)
        if self.last is not None and not key and tick - self.last > 2 * self.apart + 1:
            self.forget()  # frames were left out; the stream goes on at the next key frame
        if self.codec is None:
            if not key:
                self.waited += 1
                return None
            self.codec = self.av.CodecContext.create("h264", "r")
            self.codec.thread_count = 1  # more would hold pictures back
            self.codec.flags |= self.av.codec.context.Flags.low_delay
        try:
            frames = self.codec.decode(self.av.Packet(data))
        except (self.av.FFmpegError, OSError, ValueError):
            self.faults += 1
            self.forget()
            return None
        self.last = tick
        if not frames or getattr(frames[-1], "is_corrupt", False):
            return None
        self.read += 1
        return frames[-1]


def rgb(frame: Any) -> bytes:
    """1024x576 rgb8. The colours are named here, as nothing in the stream names them."""
    from av.video.reformatter import ColorRange, Colorspace
    out = frame.reformat(width=WIDE, height=HIGH, format="rgb24", src_colorspace=Colorspace.ITU601, dst_colorspace=Colorspace.ITU601, src_color_range=ColorRange.MPEG, dst_color_range=ColorRange.JPEG)
    plane = out.planes[0]
    raw = bytes(plane)
    return raw if plane.line_size == WIDE * 3 else b"".join(raw[y * plane.line_size:y * plane.line_size + WIDE * 3] for y in range(HIGH))


class Encoder:
    """Makes the stream of the document, for tests."""

    def __init__(self, fps: int, kbps: int = 4500) -> None:
        import av
        self.av, self.n = av, 0
        c = self.codec = av.CodecContext.create("libx264", "w")
        from fractions import Fraction
        c.width, c.height, c.pix_fmt, c.time_base, c.framerate, c.bit_rate, c.gop_size, c.max_b_frames = WIDE, HIGH, "yuv420p", Fraction(1, fps), Fraction(fps, 1), kbps * 1000, fps, 0
        c.thread_count = 2
        c.options = {"profile": "baseline", "preset": "veryfast", "tune": "zerolatency",
                     "x264-params": f"repeat-headers=1:keyint={fps}:min-keyint={fps}:scenecut=0:vbv-maxrate={kbps}:vbv-bufsize={kbps // 2}:annexb=1:aud=0"}

    def feed(self, picture: bytes) -> bytes:
        import numpy as np
        from av.video.reformatter import ColorRange, Colorspace
        frame = self.av.VideoFrame.from_ndarray(np.frombuffer(picture, np.uint8).reshape(HIGH, WIDE, 3), format="rgb24")
        frame = frame.reformat(format="yuv420p", src_colorspace=Colorspace.ITU601, dst_colorspace=Colorspace.ITU601, src_color_range=ColorRange.JPEG, dst_color_range=ColorRange.MPEG)
        frame.pts, self.n = self.n, self.n + 1
        return b"".join(bytes(packet) for packet in self.codec.encode(frame))
