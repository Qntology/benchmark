import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop.nn_scenarios import main_checkout  # noqa: E402


class PlaceTests(unittest.TestCase):
    def test_a_linked_worktree_looks_beside_the_checkout_it_belongs_to(self):
        with tempfile.TemporaryDirectory() as folder:
            main, linked, module = (Path(folder) / name for name in ("work/benchmark", "elsewhere/lane", "work/part"))
            for place in (main / ".git/worktrees/lane", linked, module):
                place.mkdir(parents=True)
            (linked / ".git").write_text(f"gitdir: {(main / '.git/worktrees/lane').as_posix()}\n", encoding="utf-8")
            (module / ".git").write_text(f"gitdir: {(main / '.git/modules/part').as_posix()}\n", encoding="utf-8")
            self.assertEqual([main_checkout(place) for place in (main, linked, module)], [main, main, module])


if __name__ == "__main__":
    unittest.main()
