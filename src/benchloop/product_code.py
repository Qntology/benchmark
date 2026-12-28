"""Does an app of the three projects ever reach this code, and by which way?

Tests, examples and benchmark programs can be green for code that no app calls. ``way_in`` walks backwards
from a function to whoever calls it until it arrives in a file where an app starts. It reads names, not
types, so two things of the same name can be confused. A caller therefore has to belong to a crate that
depends on the other one, and its file has to mention the other file's module, crate or one of its types.
A file that passes a name on with ``pub use`` stands for the one that defines it.
Code without any caller is never taken for used.
"""
from __future__ import annotations

import bisect
import io
import re
import subprocess
import tarfile
import tomllib
from collections import deque
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

SIDE_CODE = ("test", "tests", "example", "examples", "bench", "benches", "bench-adapter", "benchmark", "target", "tools", "scripts", "vendor")
STARTS = re.compile(r"(?:^|/)(?:apps/desktop/src/[\w/]+|src-tauri/src/[\w/]+|src/bin/[\w/]+|src/main|workers/\w+/src/lib)\.rs$")
TEST_MODULE = re.compile(r"#\[cfg\(test\)\]\s*(?:#\[[^\]]*\]\s*)*(?:pub(?:\([a-z]+\))? )?mod \w+")
# Comments and imports (also the inner lines of a longer import) mention a name without using it.
ONLY_MENTIONS = re.compile(r"\s*(?://|/\*|\*\s|#|(?:pub(?:\([a-z]+\))? )?(?:use|mod) |[\w\s,:{}]+,?\s*$)")
FUNCTION = re.compile(r"^[ \t]*(?:pub(?:\([a-z: ]+\))? )?(?:const |async |unsafe |extern \"C\" )*fn (\w+)", re.MULTILINE)
TYPE = re.compile(r"^\s*(?:pub(?:\([a-z: ]+\))? (?:struct|enum|trait|type)|impl(?:<[^>\n]*>)?(?: [\w:<>, ']+ for)?) (\w+)", re.MULTILINE)
IMPLEMENTS = re.compile(r"^\s*impl(?:<[^>\n]*>)? (\w+)(?:<[^>\n]*>)? for (\w+)", re.MULTILINE)

ORDER = ("premium-discount", "louis-vision", "logis-center")  # whose turn comes first; who uses whom is read from the crates (ring.py)

Place = tuple[str, str, str]  # project, path, function


def is_side_code(path: str) -> bool:
    parts = [part.lower() for part in Path(path).parts]
    return any(part in SIDE_CODE for part in parts) or parts[-1].startswith("test_")


def _sources(repo: Path, commit: str | None) -> dict[str, str]:
    """The Rust files and manifests of a checkout as they stand there now, or as they were in a commit."""
    if commit:
        run = subprocess.run(["git", "-C", str(repo), "archive", commit, "--", "*.rs", "*Cargo.toml"], capture_output=True, check=True)
        with tarfile.open(fileobj=io.BytesIO(run.stdout)) as files:
            return {file.name: files.extractfile(file).read().decode("utf-8", "replace") for file in files if file.isfile()}
    run = subprocess.run(["git", "-C", str(repo), "ls-files", "--cached", "--others", "--exclude-standard", "--", "*.rs", "*Cargo.toml"],
                         capture_output=True, encoding="utf-8", errors="replace")
    return {path: (repo / path).read_text(encoding="utf-8", errors="replace") for path in run.stdout.splitlines() if (repo / path).is_file()}


class Products:
    """The code of the projects without tests, examples and measuring programs. ``commits`` names projects to read as they were in a commit."""

    def __init__(self, profiles: Mapping[str, Mapping[str, Any]], commits: Mapping[str, str] | None = None):
        self.text: dict[tuple[str, str], str] = {}
        self._crates: dict[tuple[str, str], tuple[str, set[str]]] = {}  # folder of a crate: its name and what it depends on
        for project, profile in profiles.items():
            repo = Path(profile["repo"])
            if not repo.is_dir():
                continue
            files, side = _sources(repo, (commits or {}).get(project)), tuple(profile.get("side_code") or ())
            self._read_crates(project, files)
            for path, source in files.items():
                if not path.endswith(".rs") or is_side_code(path) or (side and path.startswith(side)):
                    continue
                tests = TEST_MODULE.search(source)
                self.text[project, path] = source[:tests.start()] if tests else source
        self._functions: dict[tuple[str, str], tuple[list[int], list[tuple[int, str]]]] = {}
        self._names: dict[tuple[str, str], re.Pattern[str]] = {}
        self._callers: dict[tuple[str, tuple[str, str]], set[Place]] = {}
        self._ways: dict[Place, list[str]] = {}
        self._crate_of = {file: self._crate(file) for file in self.text}

    def _read_crates(self, project: str, files: Mapping[str, str]) -> None:
        for path in (path for path in files if path.endswith("Cargo.toml")):
            data = tomllib.loads(files[path])
            tables = [data.get("dependencies") or {}, *(part.get("dependencies") or {} for part in (data.get("target") or {}).values())]
            needs = {(value.get("package") if isinstance(value, dict) else None) or name for table in tables for name, value in table.items()}
            if data.get("package"):
                self._crates[project, str(Path(path).parent.as_posix())] = (data["package"]["name"], needs)

    def crates(self) -> dict[tuple[str, str], tuple[str, set[str]]]:
        """Project and folder -> name of the crate and what it depends on, without tools, adapters and vendored code."""
        return {place: crate for place, crate in self._crates.items() if place[1] == "." or not is_side_code(place[1])}

    def _crate(self, file: tuple[str, str]) -> tuple[str, set[str]]:
        folder = Path(file[1]).parent
        while (file[0], folder.as_posix()) not in self._crates and folder.as_posix() != ".":
            folder = folder.parent
        return self._crates.get((file[0], folder.as_posix()), ("", set()))

    def _in(self, file: tuple[str, str]) -> tuple[list[int], list[tuple[int, str]]]:
        """Where the functions of a file begin, and for each where it ends and its name."""
        if file not in self._functions:
            text, starts, rest = self.text[file], [], []
            for found in FUNCTION.finditer(text):
                line = text[found.start():(text.find("\n", found.end()) + 1 or len(text) + 1) - 1]
                indent = line[:len(line) - len(line.lstrip())]
                close = found.start() + len(line) if line.rstrip().endswith(("}", ";")) else text.find(f"\n{indent}}}", found.end())
                starts.append(found.start())
                rest.append((close if close >= 0 else len(text), found.group(1)))
            self._functions[file] = (starts, rest)
        return self._functions[file]

    def around(self, file: tuple[str, str], position: int) -> str:
        """The innermost function in which this position lies."""
        starts, rest = self._in(file)
        for at in range(bisect.bisect_right(starts, position) - 1, -1, -1):
            if rest[at][0] >= position:
                return rest[at][1]
        return ""

    def _knows(self, caller: tuple[str, str], home: tuple[str, str], name: str) -> bool:
        """Whether a file mentions the other one, by its crate, its module or a type it defines or extends, or the full path of the name."""
        if home not in self._names:
            path = Path(home[1])
            words = {word for word in TYPE.findall(self.text[home]) if len(word) > 3}
            words |= {path.parts[1].replace("-", "_")} if path.parts[0] == "crates" else set()
            module = path.parent.name if path.stem == "mod" else path.stem
            patterns = [rf"\b(?:{'|'.join(map(re.escape, sorted(words)))})\b"] if words else []
            patterns += [rf"\b{re.escape(module)}::", rf"\buse [^;]*\b{re.escape(module)}\b"] if module not in ("lib", "main", "src") else []
            self._names[home] = re.compile("|".join(patterns) or r"(?!)")
        text = self.text[caller]
        if self._names[home].search(text):
            return True
        if self._by_trait(caller, home, name):
            return True
        return f"::{name}" in text and sum(f"fn {name}(" in other or f"fn {name}<" in other for other in self.text.values()) == 1

    def _by_trait(self, caller: tuple[str, str], home: tuple[str, str], name: str) -> bool:
        """Whether the caller knows only a trait of our own that has the name, ``home`` implements it, and somebody else makes the type that does.
        The player of the battleground calls ``dyn Senses`` and never learns whose eyes it has."""
        for trait, kind in IMPLEMENTS.findall(self.text[home]):
            if not re.search(rf"\b{trait}\b", self.text[caller]):
                continue
            ours = re.compile(rf"\btrait {trait}\b[^{{]*\{{.*?\bfn {re.escape(name)}\b.*?^\}}", re.MULTILINE | re.DOTALL)
            if any(f"trait {trait}" in text and ours.search(text) for text in self.text.values()):
                made = re.compile(rf"\b{kind}\b")
                if any(file != home and self._may_call(file, home) and made.search(text) for file, text in self.text.items()):
                    return True
        return False

    def _may_call(self, caller: tuple[str, str], home: tuple[str, str]) -> bool:
        """The same crate, or one that depends on it."""
        return self._crate_of[caller][0] == self._crate_of[home][0] or self._crate_of[home][0] in self._crate_of[caller][1]

    def _shape(self, name: str, home: tuple[str, str]) -> tuple[bool, str]:
        """Whether other files can use the name, and what a use looks like: ``x.name(`` for a method, ``name(`` or ``::name`` else."""
        text, open_, method, free = self.text[home], False, False, False
        for found in re.finditer(rf"\bfn {re.escape(name)}\b[^(]*\(([^)]*)", text):
            line = text[text.rfind("\n", 0, found.start()) + 1:found.start()]  # looked for from every line on, this took half the time of a look at the projects
            before, arguments = line.lstrip(" \t"), found.group(1)
            indent = line[:len(line) - len(before)]
            method |= bool(re.search(r"\bself\b", arguments))
            free |= not re.search(r"\bself\b", arguments)
            block = text.rfind("\nimpl", 0, found.start()) if indent else -1
            trait = max(text.rfind("\npub trait ", 0, found.start()), text.rfind("\ntrait ", 0, found.start())) if indent else -1
            open_ |= "pub" in before.split() or before.startswith("pub(") or trait > block or block >= 0 and " for " in text[block + 1:text.find("{", block)]
        if not (method or free):  # a type
            return True, rf"(?<!\w){re.escape(name)}(?!\w)"
        word = re.escape(name)
        looks = [rf"\.\s*{word}\s*(?:\(|::<)"] * method + [rf"(?<![\w.]){word}\s*(?:\(|::<)"] * free
        return open_, "|".join([rf"::{word}(?!\w)", *looks])

    def _doors(self, name: str, home: tuple[str, str]) -> list[tuple[str, str]]:
        """The file that defines a name and every file that passes it on, also over several steps."""
        passes = re.compile(rf"^[ \t]*pub use [^;]*\b{re.escape(name)}\b[^;]*;", re.MULTILINE)
        found = [home]
        for door in found:
            found += [file for file, text in self.text.items() if file not in found and name in text and "pub use" in text and passes.search(text)
                      and self._may_call(file, door) and self._knows(file, door, name)]
        return found

    def _another(self, text: str, start: int, name: str, doors: list[tuple[str, str]]) -> bool:
        """Whether the name is written with the module of somebody else: ``value_grounding::verify`` is not the ``verify`` of ``grounding``.
        Only a module that is a file of its own and has such a function is certainly another one; a type or a folder may pass the name on."""
        before = re.search(r"(\w+)(?:::)?$", text[max(0, start - 80):start]) if text.startswith("::", start) else re.search(r"(\w+)::$", text[max(0, start - 80):start])
        if not before or re.search(rf"\bas {re.escape(before.group(1))}\b", text):
            return False
        word = before.group(1)
        return word not in {Path(path).stem for _, path in doors} and any(Path(path).stem == word and re.search(rf"\bfn {re.escape(name)}\b", other) for (_, path), other in self.text.items())

    def callers(self, name: str, home: tuple[str, str]) -> set[Place]:
        """Who uses the name that ``home`` defines."""
        if (name, home) in self._callers:
            return self._callers[name, home]
        open_, look = self._shape(name, home)
        used, itself = re.compile(look), re.compile(rf"\b(?:fn|struct|enum|trait|type|const|static) {re.escape(name)}\b")
        out, doors = set(), self._doors(name, home) if open_ else [home]
        for file, text in self.text.items():
            if name not in text or file != home and not (open_ and any(self._may_call(file, door) and self._knows(file, door, name) for door in doors)):
                continue
            for found in used.finditer(text):
                start, end = text.rfind("\n", 0, found.start()) + 1, text.find("\n", found.end())
                line = text[start:end if end >= 0 else None]
                if not ONLY_MENTIONS.match(line) and not itself.search(line) and not self._another(text, found.start(), name, doors):
                    out.add((*file, self.around(file, found.start())))
        self._callers[name, home] = out
        return out

    def old_ways(self, project: str, stage: Mapping[str, Any]) -> list[str]:
        """Who in an app still does by ``old_code`` what the stage has new code for. That one way of the app reaches the new code
        says nothing about its other ways: the screens were read by louis-vision while the trade papers still went the old way."""
        out, new = [], stage["code"].partition("::")[0]
        for old in stage.get("old_code") or []:
            path, name = old.partition("::")[0], old.split()[-1]
            # A file that is gone may only have moved: lonely.rs is lonely/mod.rs now, and the app calls it as before
            crate, itself = path.partition("/src/")[0] + "/", re.compile(rf"\bfn {re.escape(name)}\b")
            homes = [path] if (project, path) in self.text else sorted(file for owner, file in self.text if owner == project and file.startswith(crate) and file != new and itself.search(self.text[owner, file]))
            for home in homes:
                for caller, file, function in sorted(self.callers(name, (project, home))):
                    if (caller, file) not in ((project, home), (project, new)) and self.way_in(caller, f"{file}::fn {function}"):
                        out.append(f"{caller}:{file}::{function} still calls {name}")
        return out

    def _word(self, home: tuple[str, str], symbol: str) -> str:
        """The name that ``symbol`` gives, or the function around it when it marks a place inside a larger one."""
        word = symbol.split()[-1] if symbol.split() else ""
        return word if re.fullmatch(r"\w+", word) else self.around(home, self.text[home].find(symbol))

    def _above(self, project: str, code: str, inside: bool) -> Iterator[Place]:
        """Everybody from whom ``path::symbol`` is reached, the nearest first, itself included; ``inside`` only those of its own crate."""
        path, _, symbol = code.partition("::")
        home = (project, path)
        if home not in self.text:
            return
        first = (*home, self._word(home, symbol))
        seen, todo = {first}, deque([first])
        while todo:
            place = todo.popleft()
            yield place
            for caller in sorted(self.callers(place[2], place[:2])) if place[2] else ():
                if caller not in seen and (not inside or self._crate_of[caller[:2]][0] == self._crate_of[home][0]):
                    seen.add(caller)
                    todo.append(caller)

    def leads_to(self, project: str, code: str) -> set[str]:
        """The functions of the same crate from which ``path::symbol`` is reached, itself included. A library may have several doors to one heart:
        a benchmark goes in by one and the app by another, and a repair of the heart moves both."""
        return {name for *_, name in self._above(project, code, inside=True) if name}

    def gets_to(self, other: str, project: str, code: str) -> bool:
        """Whether any code of the project ``other`` gets to ``path::symbol`` of ``project``."""
        return any(place[0] == other for place in self._above(project, code, inside=False))

    def copies(self, project: str, code: str) -> list[str]:
        """Functions of the other projects that an app calls, that are named after this one and do not call it: the same work done a second time, so that a repair
        of one never gets to the other. logis-center centred its tables with a double_center_matrix of its own, long after the shared double_center had learned
        to leave closed cells out. A short name says nothing, and a function that only hands on to one of the same name is a door to it."""
        path, _, symbol = code.partition("::")
        home = (project, path)
        name = self._word(home, symbol) if home in self.text else ""
        if len(name) < 10 or "_" not in name:
            return []
        itself = re.compile(rf"\b{re.escape(name)}\b")

        def named(file: tuple[str, str]) -> Iterator[tuple[str, bool]]:
            """The functions of a file whose name has this one in it, and whether they call it."""
            text = self.text[file]
            for start, (close, function) in zip(*self._in(file)):
                if name in function:
                    yield function, bool(itself.search(text, max(text.find("{", start), start), close))

        if any(function == name and calls for function, calls in named(home)):
            return []
        return [f"{file[0]}:{file[1]}::{function}" for file, text in self.text.items() if file[0] != project and name in text
                for function, calls in named(file) if not calls and self.way_in(file[0], f"{file[1]}::fn {function}")]

    def way_in(self, project: str, code: str) -> list[str]:
        """From the app down to ``path::symbol``, or [] when no app of any project gets there."""
        path, _, symbol = code.partition("::")
        home = (project, path)
        if home not in self.text:
            return []
        first = (*home, self._word(home, symbol))
        came_from: dict[Place, Place | None] = {first: None}
        todo = deque([first])
        while todo:
            place = todo.popleft()
            if STARTS.search(place[1]) or self._ways.get(place):
                way, at = list(self._ways.get(place) or [f"{place[0]}:{place[1]}::{place[2]}"]), came_from[place]
                self._ways[place] = list(way)
                while at is not None:
                    way.append(f"{at[0]}:{at[1]}::{at[2]}")
                    self._ways[at] = list(way)
                    at = came_from[at]
                return way
            for caller in sorted(self.callers(place[2], place[:2])) if place[2] and place not in self._ways else ():
                if caller not in came_from:
                    came_from[caller] = place
                    todo.append(caller)
        self._ways.update({place: [] for place in came_from})
        return []
