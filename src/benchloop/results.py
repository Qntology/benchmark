from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

RESULTS_PATH = REPO_ROOT / "ledger" / "task_results.jsonl"


def append_result(result: dict[str, Any], path: Path | str | None = None) -> dict[str, Any]:
    destination = Path(path) if path is not None else RESULTS_PATH
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    return result


def read_results(path: Path | str | None = None) -> list[dict[str, Any]]:
    source = Path(path) if path is not None else RESULTS_PATH
    if not source.exists():
        return []
    return [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines() if line.strip()]
