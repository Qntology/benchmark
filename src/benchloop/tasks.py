from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

CATALOGS = {
    "mind2web2": REPO_ROOT / "suites" / "mind2web2" / "task_catalog.json",
    "online-mind2web": REPO_ROOT / "suites" / "online-mind2web" / "task_catalog.json",
    "osworld-v2.1": REPO_ROOT / "suites" / "osworld" / "task_catalog.json",
    "minecraft": REPO_ROOT / "suites" / "minecraft" / "task_catalog.json",
}


def load_catalog(suite: str) -> dict[str, Any]:
    if suite not in CATALOGS:
        raise KeyError(f"no task catalog for suite: {suite}")
    return json.loads(Path(CATALOGS[suite]).read_text(encoding="utf-8"))


def catalog_counts() -> dict[str, int]:
    return {suite: len(load_catalog(suite).get("tasks", [])) for suite in CATALOGS}
