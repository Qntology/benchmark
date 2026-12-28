#!/usr/bin/env python3
"""Write into the pin manifest what the measured checkouts are now: their heads, and how far every pinned version lies behind.

    python scripts/refresh_pin_manifest.py            # then python -m unittest tests.test_rust_integration

The pins themselves are read, never changed: the manifest records them as they stand in the manifests of the projects.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import project_profile, ring  # noqa: E402

FILE = ROOT / "contracts" / "rust_pin_manifest_v1.json"
WHERE = {"premium-discount/apps": "premium-discount"}  # a workspace of its own inside the checkout


def git(repo: str, *command: str) -> str:
    return subprocess.run(["git", "-C", repo, *command], capture_output=True, encoding="utf-8", check=True).stdout.strip()


def main() -> int:
    repos = {name: profile["repo"] for name, profile in project_profile.load(ROOT / "projects").items()}
    text = FILE.read_text(encoding="utf-8")
    manifest = json.loads(text)
    manifest["reviewed_at"] = date.today().isoformat()
    manifest["repo_heads"] = {name: git(repos[name], "rev-parse", "HEAD") for name in manifest["repo_heads"]}
    for who, row in manifest["effective_crate_pins"].items():
        named = ring.pins(Path(repos[WHERE.get(who, who.partition("/")[0])]))
        for other in row["drift_commits"]:
            row[other] = named.get(other, row[other])
            row["drift_commits"][other] = int(git(repos[other], "rev-list", "--count", f"{row[other]}..HEAD"))
    FILE.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + ("\n" if text.endswith("\n") else ""), encoding="utf-8", newline="")
    print("\n".join(f"{name} {head[:8]}" for name, head in manifest["repo_heads"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
