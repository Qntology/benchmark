"""Render generated documentation views from ledgers and contracts."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT, load_manifests


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _latest(path: Path) -> dict[str, Any] | None:
    rows = _read_jsonl(path)
    return rows[-1] if rows else None


def latest_ledger_tip_sha256(root: Path | str | None = None) -> str:
    """Return the latest loop card ledger_hash, or GENESIS when empty."""
    root = Path(root) if root is not None else REPO_ROOT
    cards = _read_jsonl(root / "ledger" / "loop_cards.jsonl")
    for card in reversed(cards):
        value = card.get("ledger_hash")
        if value:
            return str(value)
    return "GENESIS"


def render_status_and_wip(root: Path | str | None = None) -> str:
    root = Path(root) if root is not None else REPO_ROOT
    manifests = load_manifests(root / "suites")
    procedure = _read_jsonl(root / "ledger" / "procedure_runs.jsonl")
    latest_proc = procedure[-1] if procedure else None
    proc_by_suite = {
        row.get("suite"): row for row in (latest_proc or {}).get("suites", [])
    }
    lines = [
        "# STATUS AND WIP (generated)",
        "",
        "> 2026-12-21~23의 원장만 보여 주는 기록이다. **지금의 상태는 `python scripts/loop.py next`와 `loops/*.json`이 답한다**([HARNESS.md](../../HARNESS.md) 11장).",
        "",
        f"Generated at: `{_now()}`.",
        f"source_ledger_tip_sha256: {latest_ledger_tip_sha256(root)}",
        "",
        "이 문서는 `python -m benchloop render-docs`가 생성한다. 수동 편집하지 않는다.",
        "",
        "## Suite status",
        "",
        "| suite | manifest status | official | scoring mode | latest local outcome |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for name, manifest in manifests.items():
        proc = proc_by_suite.get(name, {})
        lines.append(
            f"| {name} | {manifest.get('status')} | {manifest.get('official')} | "
            f"{manifest.get('scoring_mode')} | {proc.get('outcome', '-')} |"
        )
    lines.extend(
        [
            "",
            "## Latest procedure",
            "",
            f"- run_id: `{(latest_proc or {}).get('run_id')}`",
            f"- all_local_tracks_passed: `{(latest_proc or {}).get('all_local_tracks_passed')}`",
            "",
            "## Local run ledgers",
            "",
            "| ledger | records | latest run_id |",
            "| :--- | ---: | :--- |",
        ]
    )
    for name in (
        "online_mind2web_local_runs.jsonl",
        "osworld_v21_local_runs.jsonl",
        "minecraft_local_runs.jsonl",
        "local_benchmark_runs.jsonl",
        "local_judge_runs.jsonl",
        "run_events.jsonl",
    ):
        rows = _read_jsonl(root / "ledger" / name)
        latest = rows[-1] if rows else {}
        lines.append(
            f"| `{name}` | {len(rows)} | {latest.get('run_id', '-')} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_ledger_summary(root: Path | str | None = None) -> str:
    root = Path(root) if root is not None else REPO_ROOT
    lines = [
        "# LEDGER RUN SUMMARY (generated)",
        "",
        f"Generated at: `{_now()}`.",
        f"source_ledger_tip_sha256: {latest_ledger_tip_sha256(root)}",
        "",
        "이 문서는 `python -m benchloop render-docs`가 생성한다. 수동 편집하지 않는다.",
        "",
        "## JSONL ledgers",
        "",
        "| file | lines | latest run_id | latest status |",
        "| :--- | ---: | :--- | :--- |",
    ]
    for path in sorted((root / "ledger").glob("*.jsonl")):
        rows = _read_jsonl(path)
        latest = rows[-1] if rows else {}
        status = latest.get("status") or latest.get("outcome") or "-"
        lines.append(
            f"| `{path.name}` | {len(rows)} | {latest.get('run_id', '-')} | {status} |"
        )
    events = _read_jsonl(root / "ledger" / "run_events.jsonl")
    by_tier: dict[str, int] = {}
    for event in events:
        tier = str(event.get("scoring_tier", "unknown"))
        by_tier[tier] = by_tier.get(tier, 0) + 1
    lines.extend(["", "## Run events by scoring tier", "", "| tier | events |", "| :--- | ---: |"])
    for tier in sorted(by_tier):
        lines.append(f"| {tier} | {by_tier[tier]} |")
    lines.append("")
    return "\n".join(lines)


def render_all(root: Path | str | None = None) -> list[Path]:
    root = Path(root) if root is not None else REPO_ROOT
    generated = root / "docs" / "generated"
    generated.mkdir(parents=True, exist_ok=True)
    outputs = {
        generated / "STATUS_AND_WIP.md": render_status_and_wip(root),
        generated / "LEDGER_RUN_SUMMARY.md": render_ledger_summary(root),
    }
    for path, text in outputs.items():
        path.write_text(text, encoding="utf-8")
    return list(outputs)