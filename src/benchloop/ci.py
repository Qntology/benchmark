"""Whether the main branch of a project is green where others see it.

The checks of louis-vision were red on main from 2026-12-25 at the latest until 2026-12-30: a copy of one commit cannot tell what an ancestor is, and a rule of
paths lay behind that of the project it was about. Nobody was told, and while they were red for that nobody could have seen a true fault either.
"""
from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Callable, Mapping
from typing import Any

Ask = Callable[[list[str]], str | None]


def ask(command: list[str]) -> str | None:
    """None when there is no network, no program or no permission: then nothing is known, and that is said."""
    try:
        done = subprocess.run(command, capture_output=True, encoding="utf-8", timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


def red_since(runs: list[Mapping[str, Any]]) -> tuple[int, str] | None:
    """How many of the last finished runs were red one after the other, and when the first of them was. ``runs``: the newest first."""
    ended = [run for run in runs if run.get("status") == "completed" and run.get("conclusion") in ("success", "failure", "timed_out", "startup_failure")]
    red = next((k for k, run in enumerate(ended) if run["conclusion"] == "success"), len(ended))
    return (red, str(ended[red - 1]["createdAt"])[:10]) if red else None


def lines(repos: Mapping[str, str], ask: Ask = ask) -> list[str]:
    """What is to be said about the main branch of every project; ``repos``: its name and its folder."""
    out = []
    for name, folder in repos.items():
        address = ask(["git", "-C", folder, "remote", "get-url", "origin"]) or ""
        where = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?\s*$", address)
        said = where and ask(["gh", "run", "list", "-R", where[1], "-b", "main", "-L", "20", "--json", "status,conclusion,createdAt"])
        if not said:
            out.append(f"{name}: nobody could be asked whether its main branch is green")
        elif red := red_since(json.loads(said)):
            out.append(f"{name}: the checks of its main branch were red {red[0]} times one after the other, since {red[1]} at the latest; a true fault would not be seen. Read the log: gh run list -R {where[1]} -b main")
    return out
