"""Run an app on a scenario with nothing around it: no network and no keys of helper models.

An app may fetch a missing model by itself. During an evaluation that takes the user's disk and line without
anybody asking, and a model that arrives halfway changes the answers. On 2026-12-24 logis-center had fetched
6 GB that way before it was noticed.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path

NOWHERE = "http://127.0.0.1:9"  # nobody listens there
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")
OWN_FOLDER = re.compile(r"(APP|DATA)_DIR$")  # where an app keeps what it learned
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
HEADER = "OFFLINE RUN"
MOVING = re.compile(r"\d\s*[KMG]i?B/s")  # a transfer that makes progress


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def alone(env: Mapping[str, str]) -> dict[str, str]:
    """The environment without secrets and without a way out; programs on this machine can still be reached."""
    kept = {name: value for name, value in env.items() if not SECRET.search(name) and name.upper() not in (*PROXIES, "NO_PROXY")}
    return {**kept, **dict.fromkeys(PROXIES, NOWHERE), "NO_PROXY": "127.0.0.1,localhost", "HF_HUB_OFFLINE": "1", "CARGO_NET_OFFLINE": "true"}


def changed_since(program: Path, repo: Path) -> list[str]:
    """The source files of the checkout that are newer than the program: it does not contain them. Committed ones count as well:
    after a merge nothing is left uncommitted, and the program is as old as before."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
    built = program.stat().st_mtime
    return sorted(file for file in set(listed) if file.endswith((".rs", ".toml")) and "/tests/" not in file and "/examples/" not in file
                  and (repo / file).is_file() and (repo / file).stat().st_mtime > built)


def version(repo: Path) -> str:
    """Which version of the project answers: its commit, and how many files no commit has."""
    commit, changed = (subprocess.run(["git", "-C", str(repo), *command], capture_output=True, encoding="utf-8", check=True).stdout for command in (["rev-parse", "HEAD"], ["status", "--porcelain"]))
    files = [line for line in changed.splitlines() if line.endswith((".rs", ".toml", ".lock", ".json"))]
    return f"VERSION {repo.resolve().name} {commit.strip()}" + (f" with {len(files)} changed files" if files else "")


def remembers(env: Mapping[str, str]) -> str | None:
    """A data folder that is not empty: the app would answer from what an earlier run, perhaps an older program, left there."""
    return next((f"{name}={value}" for name, value in env.items() if OWN_FOLDER.search(name) and Path(value).is_dir() and any(part.is_file() for part in Path(value).rglob("*"))), None)


def run(command: Sequence[str], log: Path, *, env: Mapping[str, str] | None = None, cwd: Path | None = None, resume: bool = False, repo: Path | None = None, answers: str = "") -> int:
    """Run the command alone, keep everything it says in ``log`` and return its exit code.

    With ``repo`` the program has to contain what was changed there: after a build that failed, the old program is
    still lying around and would answer as if nothing had happened. The data folder of the app has to be empty unless
    the run goes on. ``answers``: the program of the project, when the command is a script that asks it.
    """
    if not resume and (old := remembers(env or {})):
        raise ValueError(f"{old} still holds what an earlier run left; take an empty folder")
    program = shutil.which(command[0])
    if program is None:
        raise ValueError(f"there is no program {command[0]}")
    if answers and answers not in command:
        raise ValueError(f"{answers} is not what this command asks")
    asked = Path(answers or program)
    if repo and (newer := changed_since(asked, repo)):
        raise ValueError(f"{answers or command[0]} is older than {', '.join(newer[:4])}; build it again")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a" if resume else "w", encoding="utf-8", newline="\n") as out:
        out.write(f"{HEADER} {datetime.now():%Y-%m-%d %H:%M:%S} {sha256(asked)[:12]} {' '.join(command)}\n" + (version(repo) + "\n" if repo else ""))
        out.flush()
        return subprocess.run([program, *command[1:]], cwd=cwd, env=alone({**os.environ, **(env or {})}), stdout=out, stderr=subprocess.STDOUT).returncode


def doubt(log: str) -> str | None:
    """Why the answers in this log cannot be trusted to come from the project as it is on this machine."""
    if found := MOVING.search(log):
        line = log[log.rfind("\n", 0, found.start()) + 1:].split("\n", 1)[0]
        return f"something was being fetched while the app answered: {line.strip()[:160]}"
    return None if log.startswith(HEADER) else "the run was not started with scripts/run_offline.py"
