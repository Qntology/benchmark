"""What a mock game is played on. A world plays steps and says what was seen and heard; what is really there is for the result alone."""
from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from .rules import HIGH, RATE, WIDE, samples, steps_of


class World(Protocol):
    step: int
    over: bool

    def picture(self) -> bytes: ...  # 1024x576 rgb8, as it stands before the next step
    def play(self, chunk: Sequence[Mapping[str, Any]]) -> bytes: ...  # sound of the steps played, s16le left and right
    def outcome(self) -> dict[str, Any]: ...


class Made:
    """A made-up world for tests. Its picture says the step it stands at, its sound the step it belongs to, and it remembers every step's input."""

    def __init__(self, ends_after: int = 10**9) -> None:
        self.step, self.over, self.ends_after, self.held = 0, False, ends_after, []

    def picture(self) -> bytes:
        # The step as twenty black or white squares of 48 points along the top: it lives through any JPEG.
        row = bytearray(WIDE * 3)
        for bit in range(20):
            if self.step >> bit & 1:
                row[bit * 48 * 3:(bit + 1) * 48 * 3] = b"\xff" * 48 * 3
        return bytes(row) * 48 + bytes(WIDE * 3 * (HIGH - 48))

    def play(self, chunk: Sequence[Mapping[str, Any]]) -> bytes:
        sound = b""
        for entry in steps_of(chunk):
            if self.over:
                break
            self.held.append((tuple(entry.get("keys", ())), tuple(entry.get("buttons", ())), entry.get("dx", 0)))
            sound += (self.step % 30_000).to_bytes(2, "little") * 2 * samples(1, self.step)
            self.step += 1
            self.over = self.step >= self.ends_after
        return sound

    def outcome(self) -> dict[str, Any]:
        return {"won": False, "placement": 40, "kills": 1, "survival_s": self.step / 30, "damage_dealt": 12.0, "points": 3, "died": self.over}


def step_shown(picture: bytes) -> int:
    """Reads the step off a picture of :class:`Made`."""
    return sum(1 << bit for bit in range(20) if picture[(24 * WIDE + bit * 48 + 24) * 3] > 128)


class Island:
    """Our own island by the rules like the official ones, in a runtime of its own. ``app`` is a client as in ``meaning_world.App``."""

    def __init__(self, app: Any, seed: int, bots: str = "high") -> None:
        self.app, self.step, self.over, self._picture = app, 0, False, None
        self._ask("world_new", seed=seed, size=32, profile="battleground")
        self._ask("battle_begin", rules="official_like", bots=bots, seed=seed)

    def _ask(self, command: str, **args: Any) -> dict[str, Any]:
        reply = self.app.call(command, **args)
        if not reply.get("ok"):
            raise RuntimeError(f"{command}: {reply.get('error')}")
        return reply.get("result") or {}

    def picture(self) -> bytes:
        if self._picture is None:
            self._picture = base64.b64decode(self._ask("battle_act")["rgb_base64"])
        return self._picture

    def play(self, chunk: Sequence[Mapping[str, Any]]) -> bytes:
        shown = self._ask("battle_act", chunk=list(chunk), frame=False)
        self.step, self.over, self._picture = shown["step"], shown["over"], None
        return base64.b64decode(shown["audio_base64"])

    def truth(self) -> dict[str, Any]:
        return self._ask("battle_truth")

    def outcome(self) -> dict[str, Any]:
        truth = self.truth()
        dead = truth["died_of"] is not None
        return {"won": self.over and not dead, "placement": truth["place"], "kills": truth["kills"], "survival_s": truth["survival_s"], "damage_dealt": truth["damage"],
                "points": truth["points"], "died": dead}


__all__ = ["RATE", "Island", "Made", "World", "step_shown"]
