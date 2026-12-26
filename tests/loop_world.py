"""Three tiny projects that depend on each other like the real ones, for the tests of the loops."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import loop_state  # noqa: E402
from benchloop.round_card import sha256  # noqa: E402

NOW = datetime(2027, 1, 5, 12, tzinfo=timezone.utc)

FILES = {
    "premium-discount": {
        "crates/pd-judge/Cargo.toml": '[package]\nname = "pd-judge"\n',
        "crates/pd-judge/src/lib.rs": "pub fn gain(x: f64) -> bool {\n    x > 0.0\n}\n\npub fn slices(x: f64) -> bool {\n    gain(x)\n}\n",
        "crates/pd-judge/tests/all.rs": "fn t() {\n    pd_judge::slices(1.0);\n}\n",
    },
    "louis-vision": {
        "crates/lv-see/Cargo.toml": '[package]\nname = "lv-see"\n[dependencies]\npd-judge = "0"\n',
        "crates/lv-see/src/lib.rs": "pub mod eval_nn;\n\npub fn look() {}\n\npub fn find() {\n    look();\n    pd_judge::gain(1.0);\n}\n\npub fn rank() {}\n",
        "crates/lv-see/src/eval_nn.rs": "pub fn measure() {\n    crate::rank();\n}\n",
        "crates/lv-see/src/bin/probe.rs": "fn main() {\n    lv_see::rank();\n}\n",
    },
    "logis-center": {
        "crates/lc-read/Cargo.toml": '[package]\nname = "lc-read"\n',
        "crates/lc-read/src/lib.rs": "pub mod lonely;\n\npub fn read() {}\n\npub fn split() {}\n",
        "crates/lc-read/src/lonely.rs": "pub fn body() {\n    inner();\n}\n\nfn inner() {}\n",
        "apps/bench-adapter/Cargo.toml": '[package]\nname = "adapter"\n[dependencies]\nlc-read = "0"\n',
        "apps/bench-adapter/src/main.rs": "fn main() {\n    lc_read::lonely::body();\n}\n",
        "apps/desktop/Cargo.toml": '[package]\nname = "desktop"\n[dependencies]\nlc-read = "0"\nlv-see = "0"\n',
        "apps/desktop/src/lib.rs": "pub fn run() {\n    lc_read::read();\n    lc_read::split();\n    lv_see::find();\n}\n",
    },
}


def _axis(flow, paths, relies_on=(), benchmarks=()):
    return {"name": "n", "ability": "a", "only_here": "o", "flow": [{"stage": stage, "code": code, "does": "d"} for stage, code in flow], "paths": paths,
            "relies_on": list(relies_on), "scenario": {"family": "f", "command": "c", "harder": ["h"]}, "benchmarks": list(benchmarks),
            "levers": {"rule": "r", "sds": "s", "distill": "d", "local-model": None}, "learned": []}


AXES = {
    "premium-discount": {"judge": _axis([("gain", "crates/pd-judge/src/lib.rs::fn gain"), ("slices", "crates/pd-judge/src/lib.rs::fn slices")], ["crates/pd-judge/"])},
    "louis-vision": {"find": _axis([("look", "crates/lv-see/src/lib.rs::fn look"), ("find", "crates/lv-see/src/lib.rs::fn find")], ["crates/lv-see/"], ["premium-discount.judge"])},
    "logis-center": {"pages": _axis([("read", "crates/lc-read/src/lib.rs::fn read"), ("split", "crates/lc-read/src/lib.rs::fn split")], ["crates/lc-read/"], ["louis-vision.find"], ["wmb"])},
}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args], check=True, capture_output=True, encoding="utf-8").stdout


class LoopWorld(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.template.cleanup)
        for project, files in FILES.items():
            for path, text in files.items():
                file = Path(cls.template.name) / project / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text(text, encoding="utf-8")
            git(file.parents[len(Path(path).parts) - 1], "init", "-q")
            git(Path(cls.template.name) / project, "add", ".")
            git(Path(cls.template.name) / project, "commit", "-qm", "start")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        top = Path(folder.name) / "all"
        shutil.copytree(self.template.name, top)
        self.repos = {project: top / project for project in FILES}
        self.base = top / "benchmark"
        for project, axes in AXES.items():
            loop_state.save(self.base / "projects", project, {"project": project, "is": "i", "never": ["n"], "repo": str(self.repos[project]), "axes": axes,
                                                              "side_code": ["crates/lv-see/src/eval_nn.rs", "crates/lv-see/src/bin/"]})
        loop_state.save(self.base / "benchmarks", "wmb", {"axis": "logis-center.pages", "official": {"score": 0.9, "cases": 10, "checked": "2027-01-04"}})
        self.tracks = {key: loop_state.new_track(key, "rule") for key in self.world().axes}

    def world(self):
        """Read again from the disk, like every call of loop.py does."""
        return loop_state.World(self.base)

    def edit_profile(self, project, change):
        profile = json.loads((self.base / "projects" / f"{project}.json").read_text(encoding="utf-8"))
        change(profile)
        loop_state.save(self.base / "projects", project, profile)

    def log(self, name, **stages):
        """The log of a scenario run and what the card says about it."""
        lines = [f"{stage}: {passed} of {total}" for stage, (passed, total) in stages.items()]
        (self.base / name).write_text("\n".join([*lines, "test x::keeps ... ok", "FIRED keeps: 3 times in 2 of 4 tasks", ""]), encoding="utf-8")
        return {"scenario": "world", "command": "run", "log": name, "models": [],
                "stages": {stage: {"passed": result[0], "total": result[1], "quote": line} for (stage, result), line in zip(stages.items(), lines)}}

    def write_card(self, key, **card):
        project, _, axis = key.partition(".")
        file = self.base / self.tracks[key]["round"]["card"]
        old = json.loads(file.read_text(encoding="utf-8")) if file.is_file() else {"round": self.tracks[key]["round"]["id"], "project": project, "axis": axis, "weakness": "w"}
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({**old, **card}), encoding="utf-8")

    def advance(self, key, now=NOW):
        return loop_state.advance(self.tracks[key], self.world(), now)

    def stops(self, about, call, *args):
        with self.assertRaisesRegex(loop_state.Blocked, about):
            call(*args)

    def program(self):
        """A program of the project, built after everything that was changed so far."""
        file, later = self.base / "main.exe", time.time() + 5
        file.write_bytes(b"built")
        os.utime(file, (later, later))
        return {"program": "main.exe", "sha256": sha256(file), "models": [], "ran_without_helper_keys": True}

    def scores(self, gain_confirmed=0.1):
        out = {"tried": 1}
        for part, gain in (("explore", 0.2), ("confirm", gain_confirmed)):
            for name, more in (("old", 0), ("new", gain)):
                (self.base / f"{part}_{name}.json").write_text(json.dumps({f"{part}{i}": 0.5 + i / 100 + more for i in range(12)}), encoding="utf-8")
            out[part] = [f"{part}_old.json", f"{part}_new.json"]
        return out


def later(**by):
    return NOW + timedelta(**by)
