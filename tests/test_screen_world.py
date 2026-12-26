import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import screen_world as world  # noqa: E402

ITEM = {"id": 3, "img": "b", "say": "close", "box": [0.5, 0.0, 0.75, 0.5]}  # the third of four columns, the first of two rows


def answer(fits, x=0.6, y=0.2, **more):
    return {"id": 3, "pieces": "app", "x": x, "y": y, "score": 1.0, "columns": 4, "rows": 2, "fits": fits, **more}


class ScreenWorldTests(unittest.TestCase):
    def test_the_program_is_never_told_the_box(self):
        self.assertEqual(world.ask([ITEM, {**ITEM, "id": 1, "img": "a"}], "P"),
                         [{"id": 1, "picture": "P/a", "say": "close"}, {"id": 3, "picture": "P/b", "say": "close"}])

    def test_a_right_point_holds_every_leg(self):
        self.assertEqual(set(world.look(ITEM, answer([0, 0, 1, 0, 0, 0, 0, 0])).values()), {True})

    def test_a_point_beside_the_target_is_lost_by_the_point_only(self):
        held = world.look(ITEM, answer([0, 0, 1, 0, 0, 0, 0, 0], x=0.8))
        self.assertEqual(held, {"그림의 조각": True, "견주기": True, "자리 정하기": False})

    def test_a_target_between_the_middles_of_the_pieces_is_too_small_for_them(self):
        held = world.look({**ITEM, "box": [0.51, 0.01, 0.56, 0.1]}, answer([0, 0, 1, 0, 0, 0, 0, 0]))
        self.assertFalse(held["그림의 조각"])

    def test_the_piece_of_the_target_has_to_be_among_the_first_ten(self):
        wide = {"columns": 12, "rows": 1}
        fits = list(range(12))
        self.assertTrue(world.look({**ITEM, "box": [2 / 12, 0, 3 / 12, 1]}, answer(fits, **wide))["견주기"])
        self.assertFalse(world.look({**ITEM, "box": [1 / 12, 0, 2 / 12, 1]}, answer(fits, **wide))["견주기"])
        self.assertFalse(world.look({**ITEM, "box": [1 / 12, 0, 2 / 12, 1]}, answer([1] * 12, **wide))["견주기"], "a flat map finds nothing")

    def test_a_target_at_the_edge_has_a_piece(self):
        self.assertTrue(world.look({**ITEM, "box": [0.9, 0.9, 1.0, 1.0]}, answer([0] * 7 + [1]))["견주기"])

    def test_no_point_is_no_hit_and_no_answer_is_an_error(self):
        self.assertEqual(set(world.look(ITEM, {"id": 3, "pieces": "app"}).values()), {False})
        for wrong in ([], [answer([0] * 8), answer([0] * 8)], [answer([0] * 8), {**answer([0] * 8), "id": 9}], [answer([0] * 8, pieces="560")]):
            with self.assertRaises(ValueError):
                world.by_leg([ITEM], wrong, "app")
        with self.assertRaises(ValueError):
            world.look(ITEM, answer([0] * 7))


if __name__ == "__main__":
    unittest.main()
