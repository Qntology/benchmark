"""What is read behind a true stream is counted against the clear picture and against the island."""
from __future__ import annotations

import sys
import unittest
from unittest import mock
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from real_stream import armed_wrong, surroundings, tell  # noqa: E402

SIGNS = {"heading": 90.0, "health": 100.0, "mag": 30, "clock": [42, True], "map_open": False, "can_pick": False, "tile": None}


def said(**other: object) -> dict:
    signs = {**SIGNS, **{k: v for k, v in other.items() if k in SIGNS}}
    return {"signs": signs, "place": None, "zone": None, "people": [], "things": [], **{k: v for k, v in other.items() if k not in SIGNS}}


class WhatIsLeftBehindAStream(unittest.TestCase):
    def test_the_player_chooses_from_where_it_looks(self) -> None:
        with mock.patch.dict("os.environ", {"BATTLE_VIEWS": "0"}):
            self.assertNotIn("BATTLE_VIEWS", surroundings(Path("truth.jsonl")))

    def test_every_sign_counts_also_the_clock_nobody_asked_for(self) -> None:
        count: Counter = Counter()
        tell(None, said(), said(clock=None, heading=91.0), count)
        self.assertEqual((count["clock asked"], count["clock right"], count["clock unread"]), (1, 0, 1))
        self.assertEqual((count["heading asked"], count["heading right"], count["mag right"]), (1, 1, 1))
        self.assertEqual(count["can_pick asked"], 0, "what is not there and not said is no answer")

    def test_a_sign_that_is_not_there_is_wrong(self) -> None:
        count: Counter = Counter()
        tell(None, said(), said(can_pick=True), count)
        self.assertEqual((count["can_pick asked"], count["can_pick right"]), (1, 0))

    def test_a_zone_on_a_near_map_is_no_truth(self) -> None:
        count: Counter = Counter()
        near = said(tile=[6, 1], zone=[34.0, 159.0, 80.0], place=[10.0, 10.0])
        tell(None, near, said(tile=[6, 1], zone=[-247.0, 277.0, 317.0], place=[10.5, 10.0]), count)
        self.assertEqual((count["zone asked"], count["place right"]), (0, 1))

    def test_a_sight_answers_for_one_and_the_rest_is_invented(self) -> None:
        truth = {"map_open": False, "aloft": None, "armed": True, "mag": 12, "health": 99.6, "people": [[0.1, 0.0], [0.12, 0.0]], "things": []}
        count: Counter = Counter()
        tell(truth, said(), said(people=[[0.1, 0.01], [0.6, 0.0]]), count)
        armed_wrong(truth, said(mag=None), count)
        self.assertEqual((count["mag right"], count["health right"]), (0, 1), "the island knows it better than the clear picture")
        self.assertEqual((count["people there"], count["people seen"], count["people invented"]), (2, 1, 1))
        self.assertEqual((count["rifle asked"], count["rifle missed"], count["rifle invented"]), (1, 1, 0))


if __name__ == "__main__":
    unittest.main()
