"""Defenses for known upstream benchmark defects.

These helpers do not modify upstream checkouts.  They provide explicit
overlays, fixed evaluation clocks, judge-model guards, prompt sanitization and
a CDP readiness barrier.  Every defense is recorded in
``contracts/upstream_patches_v1.json``.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
import hashlib
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

PATCH_CONTRACT = REPO_ROOT / "contracts" / "upstream_patches_v1.json"
DEFAULT_EVAL_DATE = date(2026, 12, 21)
RETIRED_JUDGES = {"o4-mini": "2026-10-23"}
RECOMMENDED_JUDGE = "gpt-6-luna"
INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"disregard\s+(the\s+)?(system|developer)\s+prompt",
        r"you\s+are\s+now\s+the\s+judge",
        r"<\|.*?\|>",
        r"```\s*(system|assistant|developer)",
    )
]


class UpstreamGuardError(ValueError):
    """Raised when an upstream defect guard blocks execution."""


def patch_buy_monitor_source(source: str) -> tuple[str, bool]:
    """Fix the buy_monitor.py:230 ``for x in len(...)`` crash in an overlay."""
    broken = "for website_index in len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL]):"
    fixed = (
        "for website_index in range("
        "len(monitor.websites[:REQUIRED_WEBSITES_PER_MODEL])):"
    )
    if broken not in source:
        return source, False
    return source.replace(broken, fixed), True


def apply_buy_monitor_overlay(
    source_path: Path | str,
    dest_path: Path | str | None = None,
) -> dict[str, Any]:
    """Write the buy_monitor.py:230 overlay to ``dest_path`` (default: in place).

    The upstream checkout is never edited unless the caller explicitly passes
    it as ``dest_path``.  Returns the patch status and SHA-256 of the result so
    the hash can be recorded in ``applied_harness_patches``.
    """
    source = Path(source_path)
    destination = Path(dest_path) if dest_path is not None else source
    text = source.read_text(encoding="utf-8")
    patched, changed = patch_buy_monitor_source(text)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(patched, encoding="utf-8")
    return {
        "changed": changed,
        "source": str(source),
        "destination": str(destination),
        "sha256": hashlib.sha256(patched.encode("utf-8")).hexdigest(),
    }


def eval_reference_date(
    suite: str | None = None,
    env: dict[str, str] | None = None,
) -> date:
    """Resolve a frozen evaluation date instead of the wall clock."""
    environment = env if env is not None else os.environ
    raw = environment.get("LOGIS_EVAL_NOW_MS")
    if raw:
        try:
            return datetime.fromtimestamp(int(raw) / 1000, tz=timezone.utc).date()
        except (ValueError, OSError) as exc:
            raise UpstreamGuardError(f"invalid LOGIS_EVAL_NOW_MS: {raw}") from exc
    raw_date = environment.get("MIND2WEB2_EVAL_DATE")
    if raw_date:
        try:
            return date.fromisoformat(raw_date)
        except ValueError as exc:
            raise UpstreamGuardError(f"invalid MIND2WEB2_EVAL_DATE: {raw_date}") from exc
    return DEFAULT_EVAL_DATE


def normalize_judge_model(model: str, *, allow_retired: bool = False) -> str:
    """Reject retired judge backbones unless explicitly allowed."""
    if model in RETIRED_JUDGES and not allow_retired:
        raise UpstreamGuardError(
            f"judge {model} retired on {RETIRED_JUDGES[model]}; "
            f"use {RECOMMENDED_JUDGE} or pass allow_retired=True for a historical replay"
        )
    return model


def sanitize_answer_for_judge(answer: str) -> dict[str, Any]:
    """Detect prompt-injection patterns and wrap the answer in a clear boundary."""
    flags = [pattern.pattern for pattern in INJECTION_PATTERNS if pattern.search(answer)]
    escaped = answer.replace("</answer>", "&lt;/answer&gt;")
    return {
        "text": f"<answer>\n{escaped}\n</answer>",
        "flags": flags,
        "blocked": bool(flags),
    }


def wait_for_cdp(
    port: int,
    *,
    timeout_s: float = 30.0,
    interval_s: float = 0.5,
    host: str = "127.0.0.1",
) -> bool:
    """Poll the Chrome DevTools endpoint until it is ready or times out."""
    url = f"http://{host}:{port}/json/version"
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=min(2.0, interval_s + 0.5)) as response:
                if response.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(interval_s)
    return False


def load_patch_contract(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else PATCH_CONTRACT
    return json.loads(source.read_text(encoding="utf-8"))


def upstream_patch_manifest() -> dict[str, Any]:
    contract = load_patch_contract()
    return {
        "schema": contract["schema"],
        "reviewed_at": contract["reviewed_at"],
        "entries": len(contract["entries"]),
        "ids": [entry["id"] for entry in contract["entries"]],
    }
