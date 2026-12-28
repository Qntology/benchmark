#!/usr/bin/env python3
"""What the builds of the projects leave behind: programs that a newer build of the same crate has replaced.

    python scripts/clean_builds.py                 # says what there is, removes nothing
    python scripts/clean_builds.py --remove        # takes the replaced programs and the records of incremental builds away

Only folders called ``target*`` right below a checkout or below FOLDER are looked at, and only while nothing is being built. Libraries stay, so the next build
is as quick as before. Programs a measurement used are kept elsewhere (``bench/keep/bin``) and are never touched here.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

FOLDER = Path("C:/Users/lp/bench/wt")
HASHED = re.compile(r"(.+)-[0-9a-f]{16}$")


def targets(folder: Path) -> list[Path]:
    found = [*folder.glob("target*"), *folder.glob("*/target*"), *folder.glob("*/apps/target*"), *folder.glob("*/apps/*/target*")]
    return sorted(path for path in found if (path / "CACHEDIR.TAG").is_file())  # cargo marks what it can make again


def replaced(target: Path) -> list[Path]:
    """All but the newest of every program with its debug file, and the records of incremental builds."""
    groups: dict[tuple[Path, str, str], list[Path]] = defaultdict(list)
    for deps in target.glob("*/deps"):
        for file in deps.iterdir():
            if file.suffix in (".exe", ".pdb") and (name := HASHED.match(file.stem)):
                groups[deps, name[1], file.suffix].append(file)
    old = [file for files in groups.values() for file in sorted(files, key=lambda file: file.stat().st_mtime)[:-1]]
    return old + [file for file in target.glob("*/incremental/**/*") if file.is_file()]


def building() -> bool:
    said = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, errors="replace").stdout.lower()
    return '"cargo.exe"' in said or '"rustc.exe"' in said


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, nargs="?", default=FOLDER)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    if args.remove and building():
        print("STOP: something is being built")
        return 1
    for target in targets(args.folder):
        files = replaced(target)
        size = sum(file.stat().st_size for file in files)
        if args.remove:
            for file in files:
                file.unlink()
        print(f"{size / 2**30:6.2f} GB in {len(files)} files {'removed from' if args.remove else 'replaced in'} {target}")
    print(f"free: {shutil.disk_usage(args.folder).free / 2**30:.1f} GB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
