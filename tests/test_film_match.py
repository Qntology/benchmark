"""A film has to show the match that was counted."""
from __future__ import annotations

import importlib.util
import unittest
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "film_match.py"
spec = importlib.util.spec_from_file_location("film_match", SCRIPT)
film_match = importlib.util.module_from_spec(spec)
spec.loader.exec_module(film_match)

ENDED = "[FILM] seed 996091 official_like High: place 1, kills 8, points 18, 1281.3 s, step 38440"


class FilmTest(unittest.TestCase):
    def test_another_match_than_the_counted_one_is_told(self) -> None:
        self.assertEqual(film_match.unlike(ENDED, 1, 18), "")
        self.assertEqual(film_match.unlike(ENDED, None, None), "")
        self.assertIn("points 18 and not 14", film_match.unlike(ENDED, 1, 14))
        self.assertIn("place None and not 1", film_match.unlike("", 1, None))

    def test_the_player_chooses_from_where_it_looks(self) -> None:
        with mock.patch.dict("os.environ", {"BATTLE_VIEWS": "0", "BATTLE_EYE": "another"}):
            env = film_match.surroundings("kneel")
        self.assertNotIn("BATTLE_VIEWS", env)
        self.assertNotIn("BATTLE_EYE", env)
        self.assertEqual(env["BATTLE_TRY"], "kneel")


if __name__ == "__main__":
    unittest.main()
