from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..manifest import REPO_ROOT
from .routing import LEVER_IDS

ADAPTER_DIR = REPO_ROOT / "contracts" / "adapters"
ADAPTER_FILES = {
    "premium-discount": "premium_discount_v1.json",
    "logis-center": "logis_center_v1.json",
    "louis-vision": "louis_vision_v1.json",
}


def load_adapter_spec(project: str, path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else ADAPTER_DIR / ADAPTER_FILES[project]
    return json.loads(source.read_text(encoding="utf-8"))


def validate_adapter_spec(spec: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for field in ("schema", "project", "transport", "status", "commands"):
        if field not in spec:
            errors.append(f"missing field: {field}")
    if spec.get("schema") != "benchbridge_adapter_v1":
        errors.append("schema must be benchbridge_adapter_v1")
    commands = spec.get("commands", [])
    if not isinstance(commands, list) or not commands:
        errors.append("commands must be a non-empty list")
    seen: set[str] = set()
    for command in commands:
        cmd = command.get("cmd")
        if not cmd:
            errors.append("command without cmd")
            continue
        if cmd in seen:
            errors.append(f"duplicate command: {cmd}")
        seen.add(cmd)
        for lever in command.get("lever_ids", []):
            if lever not in LEVER_IDS:
                errors.append(f"{cmd}: unknown lever {lever!r}")
    return errors


def adapter_command_names(project: str) -> list[str]:
    return [command["cmd"] for command in load_adapter_spec(project)["commands"]]
