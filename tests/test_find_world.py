import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import find_world as world  # noqa: E402


@unittest.skipUnless((world.FOLDER / "segmdl2.ttf").is_file(), "the signs are drawn with a font of Windows")
class FindWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.rows = world.items(Path(cls.folder.name), 7, each=1)

    def test_every_word_has_all_languages(self):
        self.assertEqual({len(row) for row in world.WORDS}, {len(world.LANGUAGES)})
        self.assertEqual({len(names) for _, names in world.SIGNS}, {len(world.LANGUAGES) + 1})

    def test_the_same_seed_draws_the_same_and_another_one_does_not(self):
        with tempfile.TemporaryDirectory() as other:
            self.assertEqual(world.items(Path(other), 7, each=1), self.rows)
            for name in {row["img"] for row in self.rows}:
                self.assertEqual((Path(other) / name).read_bytes(), (Path(self.folder.name) / name).read_bytes())
            self.assertNotEqual(world.items(Path(other), 8, each=1), self.rows)

    def test_every_question_has_one_place_on_its_screen(self):
        self.assertEqual(len(self.rows), len(world.LANGUAGES) * len(world.SIZES) * 4)
        for row in self.rows:
            left, top, right, bottom = row["box"]
            self.assertTrue(0 <= left < right <= 1 and 0 <= top < bottom <= 1, row)
        for name in {row["img"] for row in self.rows}:
            boxes = {tuple(row["box"]) for row in self.rows if row["img"] == name}
            for a in boxes:
                for b in boxes - {a}:
                    self.assertTrue(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (name, a, b))

    def test_something_is_drawn_where_the_truth_says(self):
        from PIL import Image
        for row in self.rows:
            with Image.open(Path(self.folder.name) / row["img"]) as picture:
                box = [round(share * side) for share, side in zip(row["box"], picture.size * 2)]
                self.assertGreater(len(set(picture.crop(tuple(box)).getdata())), 4, row)


if __name__ == "__main__":
    unittest.main()
