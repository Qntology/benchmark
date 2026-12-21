from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

SCENARIOS_PATH = REPO_ROOT / "suites" / "osworld-local" / "scenarios.json"


def load_scenarios(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else SCENARIOS_PATH
    data = json.loads(source.read_text(encoding="utf-8"))
    return data.get("scenarios", [])
