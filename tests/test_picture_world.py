import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import picture_world as world  # noqa: E402

NAMES = [f"paper tall {at}" for at in range(30)]


class PictureWorldTests(unittest.TestCase):
    """The stage that makes vectors of pictures was used by three apps and measured by nobody."""

    def lost(self, **changed):
        rows = np.random.default_rng(5).normal(size=(len(NAMES), 768))
        rows /= np.linalg.norm(rows, axis=1, keepdims=True)
        with tempfile.TemporaryDirectory() as folder:
            for setting in ("whole", "packed"):
                for way in ("one", "many", "pieces", "dense"):
                    change = changed.get(f"{setting}_{way}")
                    (change(rows.copy()) if change else rows).astype("<f4").tofile(Path(folder) / f"{setting}.{way}.f32")
            checks = world.count(Path(folder), NAMES, ["whole", "packed"])
        return len(checks), [name for name, ok in checks.items() if not ok]

    def test_the_same_vectors_lose_nothing_and_every_way_is_asked(self):
        self.assertEqual(self.lost(), (len(NAMES) * (3 + 3 + 3 + 2), []))

    def test_a_picture_that_lands_elsewhere_is_found_in_each_way(self):
        def swap(rows):
            rows[[1, 2]] = rows[[2, 1]]
            return rows
        for way, asked in (("one", "packed one"), ("pieces", "packed pieces"), ("dense", "packed dense"), ("many", "packed in a batch")):
            self.assertEqual([name for name in self.lost(**{f"packed_{way}": swap})[1] if name.startswith(asked)], [f"{asked} paper tall 1", f"{asked} paper tall 2"])

    def test_every_kind_is_drawn_in_every_size_and_always_the_same(self):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            names = world.draw(Path(one), each=1)
            world.draw(Path(two), each=1)
            self.assertEqual({tuple(name.split(" ")[:2]) for name in names}, {(kind, size) for kind in world.KINDS for size in world.SIZES})
            self.assertEqual(world.names_in(Path(one)), names)
            files = sorted(Path(one).iterdir())
            self.assertEqual([file.read_bytes() for file in files], [(Path(two) / file.name).read_bytes() for file in files])
            self.assertEqual(len({file.read_bytes() for file in files}), len(files), "no two pictures are the same")


if __name__ == "__main__":
    unittest.main()
