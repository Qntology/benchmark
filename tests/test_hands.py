"""The hands: a lock for every condition they were allowed under, and no key that stays down."""
from __future__ import annotations

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.aubg import hands, worlds  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.at = 100.0

    def __call__(self) -> float:
        return self.at

    def sleep(self, seconds: float) -> None:
        self.at += seconds


class Walker:
    def __init__(self, clock: Clock, chunk=None, takes_s: float = 0.0, then=None) -> None:
        self.clock, self.chunk, self.takes_s, self.then, self.asked = clock, chunk or [{"keys": ["w"], "repeat": 10}], takes_s, then, []

    def answer(self, rgb, sound, gone, step):
        self.asked.append((worlds.step_shown(rgb), len(sound), gone, step))
        self.clock.sleep(self.takes_s)
        if self.then:
            self.then(len(self.asked))
        return self.chunk, ""


def set_up(ends_after: int = 10**9, minutes: float = 30, fps: int = 30, behind: int = 0, **player):
    clock = Clock()
    world = worlds.Made(ends_after)
    place, walker = hands.Island(world, clock, fps, behind), Walker(clock, **player)
    watch = hands.Watch(hands.our_island(minutes, clock), now=clock)
    return clock, world, place, walker, watch, hands.Hands(place, walker, watch, sleep=clock.sleep, now=clock)


class HandsTest(unittest.TestCase):
    def test_an_act_is_held_step_by_step_with_a_step_without_a_key_between_two(self) -> None:
        clock, world, place, walker, _, loop = set_up()
        report = loop.play(33)
        self.assertEqual([bool(h[0]) for h in world.held[:33]], ([False] + [True] * 10) * 3)
        self.assertEqual([a[0] for a in walker.asked], [0, 11, 22])
        self.assertEqual([a[2:] for a in walker.asked], [(0, 0), (11, 11), (11, 22)])
        # w goes down once an act and comes up once: a key that is held is not pressed again.
        self.assertEqual(sum("w" in down for down, _ in place.log), 3)
        self.assertEqual(sum("w" in up for _, up in place.log), 3)
        self.assertAlmostEqual(clock.at - 100, 33 / 30, places=3)
        self.assertEqual((report.decisions, report.held_back), (3, 0))

    def test_at_fifteen_pictures_a_second_a_picture_stands_for_two_steps(self) -> None:
        for fps, behind, seen in ((30, 0, [0, 11, 22, 33]), (15, 0, [0, 12, 24, 36]), (15, 1, [0, 12, 26, 40])):
            _, world, _, walker, _, loop = set_up(fps=fps, behind=behind)
            loop.play(44)
            self.assertEqual([a[0] for a in walker.asked], seen, (fps, behind))
            # The keys do not get coarser: still a step at a time.
            self.assertIn([True] * 10, [[bool(h[0]) for h in world.held[at:at + 10]] for at in range(12)])
            # What it sees is never from before the end of its own last act: with one picture in store it once opened and shut the map for a whole flight.
            held = [bool(h[0]) for h in world.held]
            for shown in seen[1:]:
                self.assertFalse(held[shown - 1] and held[shown] if shown < len(held) else False, (fps, behind, shown))
        for fps in (0, 31):
            with self.assertRaises(ValueError):
                hands.Island(worlds.Made(9), fps=fps)

    def test_pictures_come_as_often_as_the_danger_asks(self) -> None:
        for fps in (15, 24, 30):
            _, _, place, _, _, loop = set_up(fps=fps)
            loop.play(300)
            self.assertEqual(place.pictures, place.played * fps // 30)
        _, _, place, walker, watch, _ = set_up(fps=15)
        walker.pictures = 15
        walker.then = lambda asked: setattr(walker, "pictures", 15 if asked < 4 else 24 if asked < 8 else 30)
        loop = hands.Hands(place, walker, watch, sleep=walker.clock.sleep, now=walker.clock, by_risk=True)
        loop.play(120)
        self.assertEqual(place.fps, 30)
        self.assertTrue(60 < place.pictures < 120, place.pictures)

    def test_while_it_thinks_the_game_goes_on_without_a_key(self) -> None:
        _, world, _, _, _, loop = set_up(takes_s=0.21)
        loop.play(17)
        self.assertEqual([bool(h[0]) for h in world.held[:17]], [False] * 7 + [True] * 10)

    def test_what_is_not_allowed_is_not_played_at_all(self) -> None:
        for keys in (["LeftAlt", "Tab"], ["Escape"], ["LeftControl"], ["LeftWin"], ["w", "w"]):
            _, world, _, _, _, loop = set_up(chunk=[{"keys": ["w"]}, {"keys": keys}])
            self.assertEqual(loop.play(5).held_back, 5, keys)
            self.assertFalse(any(h[0] for h in world.held), keys)

    def test_every_lock_lets_go_at_once_and_stays_shut(self) -> None:
        def says(name, value):
            return lambda place, watch, clock: place.said.__setitem__(name, value)
        locks = {
            "stop key": lambda place, watch, clock: setattr(watch, "stop", lambda: True),
            "game is theirs": says("person", True),
            "stands still": lambda place, watch, clock: setattr(place, "stands_since", clock() - 2),
            "time that was given": lambda place, watch, clock: clock.sleep(3600),
        }
        for words, turn in locks.items():
            with self.subTest(lock=words):
                clock, world, place, walker, watch, loop = set_up()
                hold, steps = place.hold, []

                def count(*what, _hold=hold, _steps=steps, _turn=turn, _place=place, _watch=watch, _clock=clock):
                    _hold(*what)
                    _steps.append(what)
                    if len(_steps) == 5:
                        _turn(_place, _watch, _clock)
                place.hold = count
                report = loop.play(100)
                self.assertIn(words, report.ended)
                self.assertEqual(len(steps), 6)  # the five, and the one that lets go
                self.assertEqual(place.down, set())
                # The reason goes away again; the hands do not come back by themselves.
                place.said.update(person=False)
                watch.stop, place.stands_since = (lambda: False), None
                self.assertEqual(hands.Hands(place, walker, watch, sleep=clock.sleep, now=clock).play(5).steps, 0)

    def test_no_key_stays_down_when_the_player_fails(self) -> None:
        def fails(times):
            if times == 2:
                raise RuntimeError("no eyes")
        _, _, place, _, _, loop = set_up(then=fails)
        with self.assertRaises(RuntimeError):
            loop.play()
        self.assertEqual(place.down, set())

    def test_a_permit_is_for_one_place(self) -> None:
        _, _, place, _, _, loop = set_up()
        place.name = "somewhere else"
        self.assertIn("not for somewhere else", loop.play().ended)

    def test_only_these_modules_are_used(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for name in ("src/benchloop/aubg/hands.py", "scripts/run_hands.py"):
            used = set()
            for node in ast.walk(ast.parse((root / name).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    used |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    used.add("." if node.level else (node.module or "").split(".")[0])
            self.assertLessEqual(used, {"__future__", "time", "collections", "dataclasses", "typing", ".", "argparse", "os", "sys", "pathlib", "benchloop"}, name)


if __name__ == "__main__":
    unittest.main()
