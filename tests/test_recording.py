"""The reader of recordings: it reads files and nothing else, at the right moment, in the right colours, with left on the left."""
from __future__ import annotations

import ast
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from benchloop.aubg import recording, video  # noqa: E402


@unittest.skipUnless(video.can_read(), "the package av is not on this machine")
class RecordingTest(unittest.TestCase):
    def film(self, folder: Path, wide: int = 1024, high: int = 576, seconds: int = 4, channels: str = "stereo") -> Path:
        """Every second another grey; the left ear sounds in the third second only."""
        import av
        import numpy as np
        path = folder / "match.mp4"
        with av.open(str(path), "w") as file:
            v = file.add_stream("libx264", rate=30, options={"preset": "ultrafast", "crf": "12"})
            v.width, v.height, v.pix_fmt, v.time_base = wide, high, "yuv420p", Fraction(1, 30)
            a = file.add_stream("aac", rate=48000, layout=channels)
            for n in range(seconds * 30):
                frame = av.VideoFrame.from_ndarray(np.full((high, wide, 3), 40 + 50 * (n // 30), np.uint8), format="rgb24")
                frame.pts = n
                file.mux(v.encode(frame))
            file.mux(v.encode())
            t = np.arange(seconds * 48000)
            tone = (np.sin(t * 0.06) * 12000 * ((t >= 96000) & (t < 144000))).astype(np.int16)
            both = np.stack([tone, np.zeros_like(tone)], 1).reshape(1, -1) if channels == "stereo" else tone.reshape(1, -1)
            for at in range(0, len(t), 1024):
                size = 2 if channels == "stereo" else 1
                piece = av.AudioFrame.from_ndarray(both[:, at * size:(at + 1024) * size].copy(), format="s16", layout=channels)
                piece.sample_rate, piece.pts, piece.time_base = 48000, at, Fraction(1, 48000)
                file.mux(a.encode(piece))
            file.mux(a.encode())
        return path

    def test_the_picture_is_that_of_the_moment_and_the_sound_that_of_the_second(self) -> None:
        import numpy as np
        with tempfile.TemporaryDirectory() as folder:
            path = self.film(Path(folder))
            self.assertEqual(recording.facts(path)["warnings"], [])
            shown = {s: np.frombuffer(rgb, np.uint8) for s, rgb in recording.pictures(path, [3.5, 0.5, 2.02])}
            self.assertEqual(list(shown), [0.5, 2.02, 3.5])
            for second, picture in shown.items():
                self.assertEqual(len(picture), 1024 * 576 * 3)
                self.assertLess(abs(float(picture.mean()) - (40 + 50 * int(second))), 4)
            heard = np.frombuffer(recording.sound(path), np.int16).reshape(-1, 2).astype(float)
            loud = [[float(np.abs(heard[s * 32000 + 3200:(s + 1) * 32000 - 3200, ear]).mean()) for ear in (0, 1)] for s in range(3)]
            self.assertGreater(loud[2][0], 3000)
            self.assertLess(max(loud[0] + loud[1] + [loud[2][1]]), 200)

    def test_a_bigger_recording_is_brought_to_the_size_of_the_official_picture(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = self.film(Path(folder), 1920, 1080, 1)
            self.assertEqual(recording.facts(path)["warnings"], [])
            self.assertEqual([len(rgb) for _, rgb in recording.pictures(path, [0.5])], [1024 * 576 * 3])

    def test_what_would_spoil_the_reading_is_said(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            words = " ".join(recording.facts(self.film(Path(folder), 800, 600, 1, "mono"))["warnings"])
            for part in ("16:9", "smaller than", "one channel"):
                self.assertIn(part, words)

    def test_only_a_file_is_opened(self) -> None:
        for source in ("rtmp://127.0.0.1/live", "http://127.0.0.1/a.mp4", "video=Integrated Camera", "desktop", "."):
            with self.subTest(source=source), self.assertRaises(recording.NotARecording):
                recording.facts(Path(source))

    def test_only_these_modules_are_used(self) -> None:
        root = Path(__file__).resolve().parents[1]
        for name in ("src/benchloop/aubg/recording.py", "scripts/read_recording.py"):
            used = set()
            for node in ast.walk(ast.parse((root / name).read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    used |= {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    used.add("." if node.level else (node.module or "").split(".")[0])
            self.assertLessEqual(used, {"__future__", "PIL", "av", "benchloop", ".", "argparse", "base64", "collections", "csv", "io", "json", "math", "os", "pathlib", "sys", "typing"}, name)

    def test_right_wrong_unread_and_invented_are_told_apart(self) -> None:
        truth = {1.0: {"health": "80", "mag": "30", "heading_deg": "359", "people": "2", "shot_right_deg": "150"}, 2.0: {"mag": "-", "health": "", "heading_deg": "90"}, 9.0: {"health": "1"}}
        said = {1.0: {"health": 81.5, "mag": None, "heading_deg": 1.0, "people": 1, "shot_right_deg": 35.0}, 2.0: {"mag": 12, "health": 3, "heading_deg": 100.0}}
        found = recording.count(truth, said)
        self.assertEqual({k: next(n for n, v in t.items() if v) if sum(t.values()) == 1 else t for k, t in found.items()},
                         {"health": "right", "mag": {"right": 0, "wrong": 0, "unread": 1, "invented": 1}, "heading_deg": {"right": 1, "wrong": 1, "unread": 0, "invented": 0}, "people": "wrong", "shot_right_deg": "right"})

    def test_a_table_that_was_filled_in_is_never_written_over(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "truth.csv"
            recording.write_table(path, [5, 15])
            path.write_text(path.read_text(encoding="utf-8-sig").replace("\n5,", "\n5,77", 1), encoding="utf-8")
            recording.write_table(path, [5, 15])
            self.assertEqual(recording.table(path)[5.0]["health"], "77")


if __name__ == "__main__":
    unittest.main()
