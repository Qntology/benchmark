import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("clean_builds", Path(__file__).resolve().parents[1] / "scripts" / "clean_builds.py")
clean = importlib.util.module_from_spec(spec)
spec.loader.exec_module(clean)


class CleanBuilds(unittest.TestCase):
    def test_only_a_program_that_a_newer_one_replaced_goes(self):
        with tempfile.TemporaryDirectory() as folder:
            deps = Path(folder) / "repo" / "target" / "eval" / "deps"
            deps.mkdir(parents=True)
            for age, name in enumerate(["it-0123456789abcdef.exe", "it-fedcba9876543210.exe", "other-0123456789abcdef.exe", "libit-0123456789abcdef.rlib", "libit-fedcba9876543210.rlib", "it.exe"]):
                (deps / name).write_text("x")
                os.utime(deps / name, (1000 + age, 1000 + age))
            self.assertEqual(clean.targets(Path(folder)), [], "a folder that cargo did not mark is not looked at")
            (deps.parents[1] / "CACHEDIR.TAG").write_text("")
            found = clean.targets(Path(folder))
            self.assertEqual([file.name for target in found for file in clean.replaced(target)], ["it-0123456789abcdef.exe"])


if __name__ == "__main__":
    unittest.main()
