"""Cross-repo Rust pin verification (benchmark contracts vs workspaces)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT


def _measured() -> Path:
    """The folder with the checkouts the harness measures, from the profiles; without them the one beside this repository.
    BENCHLOOP_WORKSPACE names another one: the merged versions, while a run still needs the checkout of its branch."""
    if named := os.environ.get("BENCHLOOP_WORKSPACE"):
        return Path(named)
    repos = {Path(json.loads(file.read_text(encoding="utf-8"))["repo"]).parent for file in (REPO_ROOT / "projects").glob("*.json")}
    return next((folder for folder in repos if len(repos) == 1 and folder.is_dir()), REPO_ROOT.parent)


DEFAULT_WORKSPACE = _measured()
CONTRACT = REPO_ROOT / "contracts" / "rust_pin_manifest_v1.json"


def _git(repo: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return completed.stdout.strip() if completed.returncode == 0 else None


def _revs(cargo_toml: Path, repo_url: str) -> list[str]:
    if not cargo_toml.is_file():
        return []
    text = cargo_toml.read_text(encoding="utf-8", errors="replace")
    pattern = re.compile(
        r'git\s*=\s*"' + re.escape(repo_url) + r'"[^\n}]*?rev\s*=\s*"([0-9a-f]{40})"'
    )
    return sorted(set(pattern.findall(text)))


def validate_pin_contract(contract: dict[str, Any]) -> list[str]:
    errors = []
    for key in ("schema", "repo_heads", "effective_crate_pins", "embed_contract"):
        if key not in contract:
            errors.append(f"missing field: {key}")
    for repo, head in (contract.get("repo_heads") or {}).items():
        if not re.fullmatch(r"[0-9a-f]{40}", str(head)):
            errors.append(f"{repo}: head is not a full sha")
    for project, pins in (contract.get("effective_crate_pins") or {}).items():
        for dependency, pin in pins.items():
            if dependency == "drift_commits":
                continue
            if not re.fullmatch(r"[0-9a-f]{40}", str(pin)):
                errors.append(f"{project}/{dependency}: pin is not a full sha")
        for dependency, count in (pins.get("drift_commits") or {}).items():
            if not isinstance(count, int) or count < 0:
                errors.append(f"{project}/{dependency}: invalid drift count")
    return errors


def verify_pins(
    workspace: Path | str | None = None,
    contract_path: Path | str | None = None,
) -> dict[str, Any]:
    workspace = Path(workspace) if workspace is not None else DEFAULT_WORKSPACE
    contract_source = Path(contract_path) if contract_path is not None else CONTRACT
    contract = json.loads(contract_source.read_text(encoding="utf-8"))
    checks: list[dict[str, Any]] = []
    for error in validate_pin_contract(contract):
        checks.append({"name": "contract_schema", "ok": False, "detail": error})

    repos = {
        name: workspace / name
        for name in ("premium-discount", "logis-center", "louis-vision")
    }
    for name, repo in repos.items():
        expected = contract.get("repo_heads", {}).get(name)
        actual = _git(repo, "rev-parse", "HEAD") if repo.is_dir() else None
        checks.append(
            {
                "name": f"{name}_head",
                "ok": actual == expected,
                "expected": expected,
                "actual": actual,
            }
        )

    pin_specs = {
        "logis-center": [
            ("premium-discount", repos["premium-discount"], repos["logis-center"] / "Cargo.toml", "https://github.com/Qntology/premium-discount"),
            ("louis-vision", repos["louis-vision"], repos["logis-center"] / "Cargo.toml", "https://github.com/Qntology/louis-vision"),
        ],
        "louis-vision": [
            ("premium-discount", repos["premium-discount"], repos["louis-vision"] / "Cargo.toml", "https://github.com/Qntology/premium-discount"),
        ],
        "louis-vision/apps/vision": [
            ("premium-discount", repos["premium-discount"], repos["louis-vision"] / "apps" / "vision" / "Cargo.toml", "https://github.com/Qntology/premium-discount"),
        ],
        "premium-discount/apps": [
            ("louis-vision", repos["louis-vision"], repos["premium-discount"] / "apps" / "Cargo.toml", "https://github.com/Qntology/louis-vision"),
        ],
    }
    for project, specs in pin_specs.items():
        for dependency, dependency_repo, cargo_toml, url in specs:
            expected = contract["effective_crate_pins"][project][dependency]
            actual_pins = _revs(cargo_toml, url) if cargo_toml.is_file() else []
            drift = None
            if dependency_repo.is_dir():
                count = _git(dependency_repo, "rev-list", "--count", f"{expected}..HEAD")
                drift = int(count) if count and count.isdigit() else None
            expected_drift = contract["effective_crate_pins"][project]["drift_commits"][dependency]
            checks.append(
                {
                    "name": f"{project}_pin_{dependency}",
                    "ok": actual_pins == [expected] and drift == expected_drift,
                    "expected_pin": expected,
                    "actual_pins": actual_pins,
                    "expected_drift": expected_drift,
                    "actual_drift": drift,
                }
            )
    return {
        "ok": all(check["ok"] for check in checks),
        "workspace": str(workspace),
        "checks": checks,
    }


@lru_cache(maxsize=1)
def cached_pin_report() -> dict[str, Any]:
    return verify_pins()