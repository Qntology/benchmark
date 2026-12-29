"""From a decision to keys and a mouse, in real time, with the locks that go with it.

For our own island only. It is not for the live game, and there is no code here that could reach one.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

from .rules import KEYS, SHORTCUTS, STEP_S, Refused, check_chunk, session_rules, steps_of

# Keys that never go down, whatever the player says: menus, chat, and what a system shortcut begins with.
NEVER = {"Escape", "Semicolon", *(key for modifiers, _ in SHORTCUTS for key in modifiers)}


class Locked(Exception):
    """It may not begin, or it was stopped. The words say why."""


@dataclass(frozen=True)
class Permit:
    """Where the hands may play. Given by a person, for one place and for a while."""

    place: str
    until: float
    given_by: str


def our_island(minutes: float = 30, now: Callable[[], float] = time.monotonic) -> Permit:
    return Permit("our island", now() + minutes * 60, "nobody has to: it is our own")


class Place(Protocol):
    """What the hands touch. Only :class:`Island` exists."""

    name: str

    def look(self) -> tuple[bytes, bytes]: ...  # picture, and sound since the last look
    def hold(self, keys: Sequence[str], buttons: Sequence[str], dx: int, dy: int, scroll: int) -> None: ...  # for one step
    def signs(self) -> Mapping[str, Any]: ...  # what a watcher has to know: ``person``, and ``picture_at``, when the newest picture came
    def age(self) -> int: ...  # so many steps were played since the picture that ``look`` would give
    @property
    def over(self) -> bool: ...


@dataclass
class Watch:
    """Looks before every single step whether the hands have to let go. Once stopped it stays stopped: a person has to begin anew."""

    permit: Permit
    stop: Callable[[], bool] = lambda: False
    now: Callable[[], float] = time.monotonic
    oldest_picture_s: float = 1.0
    why: str | None = None

    def allows(self, place: Place) -> bool:
        if self.why:
            return False
        signs = place.signs()
        for true, words in (
            (self.stop(), "the stop key was pressed"),
            (signs.get("person"), "a person took over: the game is theirs"),
            (place.name != self.permit.place, f"the permit is for {self.permit.place}, not for {place.name}"),
            (self.now() > self.permit.until, "the time that was given is over"),
            (self.now() - signs["picture_at"] > self.oldest_picture_s, "the picture stands still"),
        ):
            if true:
                self.why = words
                return False
        return True


def lawful(chunk: Sequence[Mapping[str, Any]], rules: Mapping[str, Any]) -> list[dict[str, Any]]:
    """The chunk step by step, or nothing at all: what is not allowed is never taken out and the rest played."""
    check_chunk(list(chunk), rules)
    steps = steps_of(chunk)
    for step in steps:
        if found := NEVER.intersection(step.get("keys", ())):
            raise Refused(422, "unknown_key", f"{sorted(found)[0]} is never pressed")
    return steps


def edges(before: set[str], after: set[str]) -> tuple[list[str], list[str]]:
    """What goes down and what comes up between two steps. A key held over both is not touched."""
    return sorted(after - before), sorted(before - after)


@dataclass
class Report:
    decisions: int = 0
    steps: int = 0
    held_back: int = 0
    idle: int = 0
    latest_s: float = 0.0
    ended: str = ""
    spent_s: list[float] = field(default_factory=list)


class Hands:
    """One loop: look, decide, hold for as long as the act lasts, let everything go. As in the official game there is a step without a key between
    two acts, and what is not decided in time is a step without a key."""

    def __init__(self, place: Place, player: Any, watch: Watch, *, sleep: Callable[[float], None] = time.sleep, now: Callable[[], float] = time.monotonic,
                 speed: float = 1.0, by_risk: bool = False) -> None:
        self.by_risk = by_risk
        self.place, self.player, self.watch, self.sleep, self.now, self.step_s = place, player, watch, sleep, now, STEP_S / speed
        self.rules, self.report = session_rules("realtime"), Report()

    def _step(self, entry: Mapping[str, Any] | None) -> bool:
        """Holds one step at its time. False: it had to let go."""
        if not self.watch.allows(self.place):
            return False
        entry = entry or {}
        self.place.hold(entry.get("keys", ()), entry.get("buttons", ()), entry.get("dx", 0), entry.get("dy", 0), entry.get("scroll", 0))
        self.report.steps += 1
        self.due += self.step_s
        early = self.due - self.now()
        if early > 0:
            self.sleep(early)
        else:
            self.report.latest_s = max(self.report.latest_s, -early)
        return True

    def play(self, most_steps: int = 10**9) -> Report:
        """Until the match is over, somebody stops it, or so many steps have gone by. Whatever happens, no key stays down."""
        since, self.due, acted = 0, self.now(), False
        try:
            while not self.place.over and self.report.steps < most_steps:
                # A picture from before the end of its own last act does not show what that act did: the player opened and shut the map for a whole flight
                # and never jumped (2026-12-28, one picture in store). So it waits for the first one that does, as the adapter of the official game.
                gap = 0
                while acted and self.place.age() > gap and not self.place.over and self._step(None):
                    gap += 1
                    self.report.idle += 1
                if self.place.over or not self.watch.allows(self.place):
                    break
                rgb, sound = self.place.look()
                begun, first = self.now(), self.report.steps
                chunk, _ = self.player.answer(rgb, sound, first - since, first)
                # As many pictures as the danger it sees asks for, where the place can change it.
                if self.by_risk and (wanted := getattr(self.player, "pictures", None)):
                    self.place.asks(wanted)
                since = first
                self.report.decisions += 1
                self.report.spent_s.append(self.now() - begun)
                try:
                    steps: Iterator[Mapping[str, Any] | None] = iter(lawful(chunk, self.rules))
                except Refused:
                    self.report.held_back += 1
                    steps = iter(())
                # The game went on while it thought: so many steps without a key, and one at least.
                late = max(int((self.now() - self.due) / self.step_s), 0) + 1
                self.report.idle += late
                for entry in [None] * late + list(steps):
                    if self.place.over or not self._step(entry):
                        break
                    acted = True
                if self.watch.why:
                    break
        finally:
            # Also after a fault of the player: no key may stay down.
            if not self.place.over:
                self.place.hold((), (), 0, 0, 0)
        self.report.ended = self.watch.why or ("the match is over" if self.place.over else "as many steps as asked")
        return self.report


class Island:
    """A world of ``worlds`` as a place for the hands. The match does not wait: a step is played for every step of the clock.

    ``fps``: how many new pictures there are in a second, as evenly as 30 steps can hold them: 15 shows each for two steps, 24 has a new one
    in four of five. ``asks`` changes it in the middle of a match. ``behind``: so many pictures wait before one is
    shown, as a frame limiter does that keeps one in store. The keys are still held step by step, 30 times a second."""

    name = "our island"

    def __init__(self, world: Any, now: Callable[[], float] = time.monotonic, fps: int = 30, behind: int = 0) -> None:
        self.behind, self.played, self.pictures = behind, 0, 0
        self.asks(fps)
        self.shown: list[tuple[bytes, float, int]] = []
        self.world, self.now, self.sound, self.said = world, now, b"", {"person": False}
        self.stands_since: float | None = None  # for tests: the picture stands still
        self.down: set[str] = set()
        self.log: list[tuple[list[str], list[str]]] = []

    def asks(self, fps: int) -> None:
        if not 1 <= fps <= round(1 / STEP_S):
            raise ValueError(f"30 steps a second cannot be shown as {fps} pictures a second")
        self.fps = fps

    def _new(self) -> bool:
        """Whether the step just played has a picture of its own."""
        return self.played * self.fps // round(1 / STEP_S) > (self.played - 1) * self.fps // round(1 / STEP_S)

    @property
    def over(self) -> bool:
        return self.world.over

    def signs(self) -> Mapping[str, Any]:
        return {"picture_at": (self.shown[0][1] if self.shown else self.now()) if self.stands_since is None else self.stands_since, **self.said}

    def look(self) -> tuple[bytes, bytes]:
        sound, self.sound = self.sound, b""
        # With a picture for every step the newest is asked for only when it is looked at.
        if self.fps == round(1 / STEP_S) and not self.behind:
            self.shown = []
            return self.world.picture(), sound
        if not self.shown:
            self._show()
        return self.shown[0][0], sound

    def _show(self) -> None:
        self.shown = [*self.shown, (self.world.picture(), self.now(), self.played)][-1 - self.behind:]

    def age(self) -> int:
        return self.played - self.shown[0][2] if self.shown else 0

    def hold(self, keys: Sequence[str], buttons: Sequence[str], dx: int, dy: int, scroll: int) -> None:
        after = set(keys) | {f"button {b}" for b in buttons}
        self.log.append(edges(self.down, after))
        self.down = after
        if not self.world.over:
            self.sound += self.world.play([{"keys": list(keys), "buttons": list(buttons), "dx": dx, "dy": dy, "scroll": scroll, "repeat": 1}])
            self.played += 1
            self.pictures += self._new()
            if (self.fps < round(1 / STEP_S) or self.behind) and self._new() and not self.world.over:
                self._show()


assert NEVER <= {*KEYS, "RightControl", "RightAlt"}
