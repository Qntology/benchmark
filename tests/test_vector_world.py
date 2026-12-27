import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import vector_world as world  # noqa: E402

NAMES = [f"en text {at}" for at in range(40)]


class VectorWorldTests(unittest.TestCase):
    """All three apps stand on one encoder, and for months nobody asked whether a text has the same place in each of them."""

    def setUp(self):
        self.room = tempfile.TemporaryDirectory()
        self.folder = Path(self.room.name)
        rows = np.random.default_rng(7).normal(size=(len(NAMES), world.WIDTH))
        self.rows = rows / np.linalg.norm(rows, axis=1, keepdims=True)

    def tearDown(self):
        self.room.cleanup()

    def lost(self, **changed):
        for setting in ("whole", "pyramid"):
            for how in ("one", "many"):
                changed.get(f"{setting}_{how}", self.rows).astype("<f4").tofile(self.folder / f"{setting}.{how}.f32")
        return {stage: [name for name, ok in checks.items() if not ok] for stage, checks in world.count(self.folder, NAMES, ["whole", "pyramid"]).items()}

    def near(self, by):
        rows = self.rows + by * np.roll(self.rows, 1, axis=0)
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    def test_the_same_vectors_lose_nothing(self):
        self.assertEqual(self.lost(), {"모델 열기": [], "정밀도 바꾸기": [], "글을 벡터로": []})

    def test_two_texts_that_change_places_in_a_batch_are_seen(self):
        swapped = self.rows.copy()
        swapped[[3, 4]] = swapped[[4, 3]]
        self.assertEqual(self.lost(pyramid_many=swapped)["글을 벡터로"], ["pyramid in a batch en text 3", "pyramid in a batch en text 4"])

    def test_a_smaller_precision_may_move_a_text_a_little_and_a_batch_hardly(self):
        self.assertEqual(self.lost(pyramid_one=self.near(0.2), pyramid_many=self.near(0.2)), {"모델 열기": [], "정밀도 바꾸기": [], "글을 벡터로": []})
        self.assertEqual(len(self.lost(pyramid_many=self.near(0.2))["글을 벡터로"]), len(NAMES))
        self.assertEqual(len(self.lost(pyramid_one=self.near(1.0))["정밀도 바꾸기"]), len(NAMES))

    def test_vectors_that_are_no_numbers_or_too_few_do_not_pass(self):
        broken = self.rows.copy()
        broken[0, 0] = np.nan
        self.assertGreater(len(self.lost(pyramid_many=broken)["글을 벡터로"]), 0)
        with self.assertRaises(ValueError):
            self.lost(pyramid_many=self.rows[:-1])

    def test_short_texts_stand_beside_long_ones(self):
        import json
        ways = {"text": "A parcel came late.", "again": "It took weeks.", "ask": "late parcel"}
        (self.folder / "en.json").write_text(json.dumps({f"s{at}": {"a": ways, "b": ways} for at in range(12)}), encoding="utf-8")
        asked = world.texts(self.folder)
        lengths = [len(text) > 100 for _, text in asked]
        self.assertEqual(len(asked), 12 * 2 * 3 + 3)
        self.assertNotEqual(lengths, sorted(lengths))


if __name__ == "__main__":
    unittest.main()
