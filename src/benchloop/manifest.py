from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SUITES_DIR = REPO_ROOT / "suites"
REQUIRED_FIELDS = ("suite", "order", "status", "official", "scoring_mode")


def load_manifests(suites_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    root = suites_dir or SUITES_DIR
    manifests: dict[str, dict[str, Any]] = {}
    for path in sorted(root.glob("*/manifest.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        name = data.get("suite") or path.parent.name
        manifests[name] = data
    return manifests


def validate_manifest(manifest: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in manifest:
            errors.append(f"missing field: {field}")
    official = manifest.get("official")
    scoring_mode = manifest.get("scoring_mode")
    if not isinstance(official, bool):
        errors.append("official must be bool")
    elif official and scoring_mode != "native_official":
        errors.append("official suite must use native_official scoring")
    elif not official and scoring_mode != "internal_scenario":
        errors.append("unofficial suite must use internal_scenario scoring")
    if not isinstance(manifest.get("order"), int):
        errors.append("order must be int")
    return errors


def suite_status(suites_dir: Path | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, manifest in load_manifests(suites_dir).items():
        rows.append(
            {
                "suite": name,
                "order": manifest.get("order"),
                "official": manifest.get("official"),
                "scoring_mode": manifest.get("scoring_mode"),
                "status": manifest.get("status"),
            }
        )
    rows.sort(key=lambda row: (row["order"] is None, row["order"] or 0))
    return rows
