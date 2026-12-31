"""Run an app on a scenario with nothing around it: no network and no keys of helper models.

An app may fetch a missing model by itself. During an evaluation that takes the user's disk and line without
anybody asking, and a model that arrives halfway changes the answers. On 2026-12-24 logis-center had fetched
6 GB that way before it was noticed.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from datetime import datetime
from pathlib import Path

from . import battle_world

PROFILES = Path(__file__).resolve().parents[2] / "projects"
NOWHERE = "http://127.0.0.1:9"  # nobody listens there
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")
OWN_FOLDER = re.compile(r"(APP|DATA)_DIR$")  # where an app keeps what it learned
SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSWORD", re.IGNORECASE)
HEADER = "OFFLINE RUN"
MOVING = re.compile(r"\d\s*[KMG]i?B/s")  # a transfer that makes progress
LEFT = re.compile(r"(?m)^LEFT (\d+) MB in (\S+)$")
FOLDER = re.compile(rb"([A-Za-z]:[\\/](?:[\w. -]+[\\/])*?[\w. -]+)[\\/](?:crates|apps)[\\/][\w-]+[\\/]src[\\/]")  # where the sources inside a program lay
TOO_MUCH = 5000  # MB. A world of 461 records takes 130; an app that leaves more than this fills the disk of whoever uses it for a day


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def alone(env: Mapping[str, str]) -> dict[str, str]:
    """The environment without secrets and without a way out; programs on this machine can still be reached."""
    kept = {name: value for name, value in env.items() if not SECRET.search(name) and name.upper() not in (*PROXIES, "NO_PROXY")}
    return {**kept, **dict.fromkeys(PROXIES, NOWHERE), "NO_PROXY": "127.0.0.1,localhost", "HF_HUB_OFFLINE": "1", "CARGO_NET_OFFLINE": "true"}


def built_at(program: Path) -> float:
    """When a program was linked, by its own word: a copy of an old one has the date of the copying. Without a believable word (another system, or a linker
    that writes a checksum there) the date of the file."""
    written = program.stat().st_mtime
    with program.open("rb") as file:
        head = file.read(4096)
    if head[:2] != b"MZ" or len(head) < 64:
        return written
    at = int.from_bytes(head[60:64], "little")
    if head[at:at + 4] != b"PE\0\0" or len(head) < at + 12:
        return written
    linked = int.from_bytes(head[at + 8:at + 12], "little")
    return float(linked) if written - 366 * 86400 < linked <= written else written


def changed_since(program: Path, repo: Path) -> list[str]:
    """The source files of the checkout that are newer than the program: it does not contain them. Committed ones count as well:
    after a merge nothing is left uncommitted, and the program is as old as before."""
    listed = subprocess.run(["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard"], capture_output=True, encoding="utf-8", check=True).stdout.splitlines()
    built = built_at(program)
    return sorted(file for file in set(listed) if file.endswith((".rs", ".toml")) and "/tests/" not in file and "/examples/" not in file
                  and (repo / file).is_file() and (repo / file).stat().st_mtime > built)


def _git(repo: Path, *command: str, check: bool = True) -> str:
    return subprocess.run(["git", "-C", str(repo), *command], capture_output=True, encoding="utf-8", check=check).stdout


def name_of(repo: Path) -> str:
    """A second checkout may lie in a folder of any name, so the project is called as the place it comes from."""
    place = _git(repo, "config", "--get", "remote.origin.url", check=False).strip().removesuffix(".git")
    return re.split(r"[/:\\]", place)[-1] or repo.resolve().name


def version(repo: Path) -> str:
    """Which version of the project answers: its commit, and how many files no commit has."""
    files = [line for line in _git(repo, "status", "--porcelain").splitlines() if line.endswith((".rs", ".toml", ".lock", ".json"))]
    return f"VERSION {name_of(repo)} {_git(repo, 'rev-parse', 'HEAD').strip()}" + (f" with {len(files)} changed files" if files else "")


def other_folders(program: Path, repo: Path, profiles: Path | None = None) -> list[Path]:
    """Checkouts of other projects from which parts of a program were built. A build may put local folders in the place of the versions a project names; the
    program tells it, as it holds the paths of its sources. What cargo fetched itself is what the manifests name."""
    named = {Path(os.fsdecode(folder)) for folder in set(FOLDER.findall(program.read_bytes()))}
    tops = (next((place for place in (folder, *folder.parents) if (place / ".git").exists()), None) for folder in named if ".cargo" not in folder.parts)
    places, mine = {top.resolve() for top in tops if top} - {repo.resolve()}, name_of(repo)
    return sorted(place for place in places if (name := name_of(place)) != mine and ((profiles or PROFILES) / f"{name}.json").is_file())


def built_from(program: Path, repo: Path, profiles: Path | None = None) -> list[str]:
    """The versions of those folders, in the words of ``version``; also what was changed there after the program was built is in no commit it could hold."""
    out = []
    for folder in other_folders(program, repo, profiles):
        said = version(folder)
        newer = [] if " with " in said else changed_since(program, folder)
        out.append(said + (f" with {len(newer)} changed files" if newer else ""))
    return out


def steady(repo: Path, profiles: Path | None = None) -> dict[str, str]:
    """What the profile of the project fixes for every run. An app that picks the precision of a model by the memory that happens to be
    free answers differently as soon as another program uses the graphics card."""
    file = (profiles or PROFILES) / f"{name_of(repo)}.json"
    return dict(json.loads(file.read_text(encoding="utf-8")).get("steady") or {}) if file.is_file() else {}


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
    fixed = steady(repo) if repo else {}
    with log.open("a" if resume else "w", encoding="utf-8", newline="\n") as out:
        out.write(f"{HEADER} {datetime.now():%Y-%m-%d %H:%M:%S} {sha256(asked)[:12]} {' '.join(command)}\n" + "".join(line + "\n" for line in ([version(repo), *built_from(asked, repo)] if repo else [])))
        if fixed := {name: value for name, value in fixed.items() if name not in (env or {})}:
            out.write("STEADY " + " ".join(f"{name}={value}" for name, value in fixed.items()) + "\n")
        out.flush()
        code = subprocess.run([program, *command[1:]], cwd=cwd, env=alone({**os.environ, **fixed, **(env or {})}), stdout=out, stderr=subprocess.STDOUT).returncode
        out.write("".join(f"\nLEFT {size} MB in {name}\n" for name, size in left(env or {}).items()))
    # A player whose eyes fail plays on blind and still calls itself learned. The app says so in one line, and four of five scripts never looked for it.
    if not code and (faults := battle_world.broken(log.read_text(encoding="utf-8", errors="replace"))):
        with log.open("a", encoding="utf-8", newline="\n") as out:
            out.write(f"\nSTOP: a sense failed {len(faults)} times, so this run says nothing about the player: {faults[0][:200]}\n")
        return 1
    return code


def left(env: Mapping[str, str]) -> dict[str, int]:
    """How many MB the app left in its data folders. Nobody had counted them until the disk was full: 220 MB for every paper it read."""
    folders = {name: Path(value) for name, value in env.items() if OWN_FOLDER.search(name) and Path(value).is_dir()}
    return {name: sum(part.stat().st_size for part in folder.rglob("*") if part.is_file()) // 1_000_000 for name, folder in folders.items()}


def doubt(log: str) -> str | None:
    """Why the answers in this log cannot be trusted to come from the project as it is on this machine."""
    if found := MOVING.search(log):
        line = log[log.rfind("\n", 0, found.start()) + 1:].split("\n", 1)[0]
        return f"something was being fetched while the app answered: {line.strip()[:160]}"
    if heavy := next((found for found in LEFT.finditer(log) if int(found.group(1)) > TOO_MUCH), None):
        return f"the app left {heavy.group(1)} MB in {heavy.group(2)}; find out what it does not clean up"
    return None if log.startswith(HEADER) else "the run was not started with scripts/run_offline.py"
