#!/usr/bin/env python3
"""The library tests of logis-center with the dictionary of a debug build, which holds Korean and English only.

    python scripts/test_small_dictionary.py WORKTREE TARGET/eval/deps > TESTS.log      # then gather_run.py … --tests TESTS.log

A release build knows twelve languages. A test that takes a German word for known passes here and fails on GitHub, which
builds for debugging. The tests that are built already are run again without the ten languages; nothing is compiled.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

SAID = "TESTED with the dictionary of a debug build"  # the profile asks for this line
DICTIONARY = "crates/logis-bias/src"


def only_in_release(repo: Path) -> dict[str, None]:
    """What the dictionary of a release has and that of a debug build has not, as an override that takes it away."""
    full, small = (json.loads((repo / DICTIONARY / name).read_text(encoding="utf-8")) for name in ("full_bias.json", "bias.json"))
    return {part: None for part in full if part not in small}


def programs(repo: Path, built: Path) -> dict[Path, Path | None]:
    """The newest test program of every package that has tests in its own sources."""
    out = {}
    for package in sorted([*(repo / "crates").glob("*/Cargo.toml"), repo / "apps/core/Cargo.toml"]):
        name = re.search(r'(?m)^name\s*=\s*"([^"]+)"', package.read_text(encoding="utf-8")).group(1)
        sources = list((package.parent / "src").rglob("*.rs"))
        if any("#[test]" in source.read_text(encoding="utf-8", errors="replace") for source in sources):
            found = max(built.glob(f"{name.replace('-', '_')}-*.exe"), key=lambda file: file.stat().st_mtime, default=None)
            out[package.parent] = found if found and found.stat().st_mtime >= max(source.stat().st_mtime for source in sources) else None
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    repo, built = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    failed = 0
    with tempfile.TemporaryDirectory() as folder:
        override = Path(folder) / "without.json"
        override.write_text(json.dumps(only_in_release(repo)), encoding="utf-8")
        for package, program in programs(repo, built).items():
            if program is None:
                print(f"{package.name}: its tests are not built, or are older than its sources")
                failed += 1
                continue
            said = subprocess.run([str(program), "--test-threads", "4"], cwd=package, env={**os.environ, "LOGIS_BIAS_OVERRIDE": str(override)},
                                  capture_output=True, encoding="utf-8", errors="replace", check=False)
            print(f"{package.name}\n{said.stdout}" if said.stdout else f"{package.name}: its tests did not start ({said.returncode}); are the libraries of the graphics card on the path?")
            failed += max(len(re.findall(r"(?m)^test \S+ \.\.\. FAILED", said.stdout)), int(said.returncode != 0))
    print(f"{SAID}: {failed} failed")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
