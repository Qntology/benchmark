import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import lessons  # noqa: E402


class Lessons(unittest.TestCase):
    def lesson(self, folder, people):
        """A grey picture with somebody, light above and dark below, at 200, 300."""
        picture = bytearray([90]) * (lessons.WIDE * lessons.HIGH * 3)
        for row in range(300 - lessons.SKY - 20, 300 - lessons.SKY + 20):
            at = (row * lessons.WIDE + 190) * 3
            picture[at:at + 60] = bytes([180 if row < 300 - lessons.SKY else 20]) * 60
        name = Path(folder) / "train_stream"
        name.with_suffix(".rgb").write_bytes(bytes(picture) * 4)
        name.with_suffix(".jsonl").write_text("\n".join(json.dumps({"people": people}) for _ in range(4)), encoding="utf-8")
        return name

    def test_people_where_the_picture_shows_nothing_are_no_lesson(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lessons.unfit([self.lesson(folder, [[200, 300, 10]])]), [])
            wrong = self.lesson(folder, [[200, 300, 10], [800, 300, 10]])
            self.assertEqual(lessons.nobody_there(wrong), (4, 8))
            self.assertEqual(len(lessons.unfit([wrong])), 1)

    def test_whom_nobody_can_see_is_set_aside_and_neither_there_nor_not(self):
        with tempfile.TemporaryDirectory() as folder:
            name = self.lesson(folder, [[200, 300, 10], [800, 300, 10], [500, 40, 30]])
            # He over the rows that are kept is no mistake of the lesson, but he is nobody to learn from either.
            self.assertEqual(lessons.nobody_there(name), (4, 8))
            self.assertEqual(lessons.sets_aside(name), 8)
            look = json.loads(name.with_suffix(".jsonl").read_text(encoding="utf-8").splitlines()[0])
            self.assertEqual((look["people"], look["faint"]), ([[200, 300, 10]], [[800, 300, 10], [500, 40, 30]]))
            self.assertEqual((lessons.unfit([name]), lessons.sets_aside(name)), ([], 0))


if __name__ == "__main__":
    unittest.main()
