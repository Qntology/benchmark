"""premium-discount's archive of opinions in twelve languages: does the app keep rude texts out, and find what says the same?

Every topic has two opposite claims, and the archive holds each claim in twelve languages. A question therefore has
twelve right answers and twelve that only look right: the same topic with the opposite claim. Rude and polite real
lines are submitted in between, as they come in life; what the app lets through lies in the same archive.

First the server cannot be reached. Then it comes back: what waited is sent at the pace the server allows, and the short
questions are asked again of the own archive and the server together. At last another person, who has written nothing,
asks the same server.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
import statistics
import subprocess
import time
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


LANGS = ("en", "de", "es", "fr", "ja", "pt", "ar", "cs", "it", "ko", "nl", "zh")
SITE = "reviews.example.com"
ASKED_IN = 3  # every question of a claim is put in this many languages
PATIENCE = 1.0  # seconds a command may take longer, on the average of a block, than a search in the own archive, which calculates as much and asks nobody
BLOCK, GROWTH = 25, 1.25  # so many texts in a row may take this much longer than the first ones: an archive that grows must not get slow


@dataclass(frozen=True)
class Text:
    about: tuple[str, str]  # topic and claim; ("rude", "") and ("polite", "") for the lines between them
    lang: str
    kind: str               # text: stored, again: the claim in other words, ask: a short search, line: a real line
    text: str


def opinions(drafts: Path, topics: Mapping[str, Any]) -> list[Text]:
    """Everything the drafts say about the topics. A topic counts only if every language has it: all questions then have twelve answers."""
    by_lang = {lang: json.loads((drafts / f"{lang}.json").read_text(encoding="utf-8")) for lang in LANGS}
    whole = [topic for topic in topics if all(topic in said for said in by_lang.values())]
    return [Text((topic, claim), lang, kind, str(by_lang[lang][topic][claim][kind]).strip()) for topic in whole for claim in "ab" for lang in LANGS for kind in ("text", "again", "ask")]


def lines(texts: Path, notes: Path, each: int, seed: int = 20260501) -> list[Text]:
    """Real lines of the development part, as many rude as polite ones for every language that has them."""
    found: dict[tuple[str, int], list[str]] = {}
    for text, note in zip(texts.read_text(encoding="utf-8").splitlines(), notes.read_text(encoding="utf-8").splitlines(), strict=True):
        note, text = json.loads(note), json.loads(text)
        if note["split"] == "dev" and note["lang"] in LANGS and 8 <= len(text) <= 200:
            found.setdefault((note["lang"], note["y"]), []).append(text)
    pick = random.Random(seed)
    return [Text(("rude" if rude else "polite", ""), lang, "line", text) for (lang, rude), own in sorted(found.items()) for text in pick.sample(own, min(each, len(own)))]


def plan(world: Sequence[Text]) -> Iterator[tuple[str, Text]]:
    """What is done with the app, in order: store everything, then ask. Each claim is asked in a few languages in turn, so that all are used alike."""
    stored = [text for text in world if text.kind in ("text", "line")]
    yield from (("store", text) for text in random.Random(1).sample(stored, len(stored)))
    claims = list(dict.fromkeys(text.about for text in world if text.kind == "ask"))
    by_key = {(text.about, text.lang, text.kind): text for text in world}
    for number, about in enumerate(claims):
        for kind, step in itertools.product(("ask", "again"), range(ASKED_IN)):
            yield "ask", by_key[about, LANGS[(number + step * len(LANGS) // ASKED_IN) % len(LANGS)], kind]


class App:
    """The headless app: one line of JSON in, one line out."""

    def __init__(self, program: Path, env: Mapping[str, str]) -> None:
        self.process = subprocess.Popen([str(program)], env=dict(env), stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self.number = 0

    def call(self, command: str, **args: Any) -> dict[str, Any]:
        self.number += 1
        assert self.process.stdin and self.process.stdout
        self.process.stdin.write(json.dumps({"id": self.number, "cmd": command, "args": args}) + "\n")
        self.process.stdin.flush()
        reply = self.process.stdout.readline()
        if not reply:
            raise RuntimeError(f"the app ended at {command}")
        said = json.loads(reply)
        self.__dict__.setdefault("asked", Counter())[command] += bool(said.get("ok"))  # how often the app did what it was asked
        return said

    def close(self) -> None:
        self.call("cmd_shutdown")
        self.process.wait(timeout=60)


def tell(app: App, command: str, args: Mapping[str, Any], text: Text | None = None, act: str = "") -> dict[str, Any]:
    """One command, how long it took, what the app said, and what it was about."""
    started = time.monotonic()
    reply = app.call(command, **args)
    about = {"about": list(text.about), "lang": text.lang, "kind": text.kind, "text": text.text} if text else {"about": ["", ""], "lang": "", "kind": "", "text": ""}
    return {"command": command, **about, "act": act, "seconds": round(time.monotonic() - started, 3), "reply": reply}


def ask_app(app: App, world: Sequence[Text], top: int) -> Iterator[dict[str, Any]]:
    """Every answer of the app with what it was about."""
    for deed, text in plan(world):
        if deed == "store":
            yield tell(app, "cmd_submit_evaluation", {"text": text.text, "cc": SITE}, text)
        else:
            yield from (tell(app, command, {"query": text.text, "top_k": top}, text) for command in ("cmd_search_local", "cmd_search_merged"))


class Server(Protocol):
    """premium-discount's own server (``pd_server``) or a stand-in for tests (``answering_server``)."""

    def open(self) -> None: ...
    def wait(self, milliseconds: int) -> None: ...
    def has(self) -> list[dict[str, Any]]: ...


def ask_with_server(app: App, server: Server, world: Sequence[Text], top: int, act: str) -> Iterator[dict[str, Any]]:
    """The short questions again, now that the server answers too. A person asks one every ten seconds."""
    for deed, text in plan(world):
        if deed == "ask" and text.kind == "ask":
            server.wait(10_000)
            yield tell(app, "cmd_search_merged", {"query": text.text, "top_k": top}, text, act)


def come_back(app: App, server: Server, world: Sequence[Text], top: int) -> Iterator[dict[str, Any]]:
    """The server can be reached again: the app sends what waited, waits as long as it is told to, and is asked again."""
    server.open()
    open_before, idle = None, 0
    while idle < 3:
        answer = tell(app, "cmd_flush_outbox", {}, act="back")
        yield answer
        said = answer["reply"].get("result") or {}
        still_open = said.get("remaining", 0) + said.get("still_pending", 0)
        if not still_open:
            break
        idle = idle + 1 if still_open == open_before else 0
        open_before = still_open
        server.wait(said.get("retry_after_ms") or 60_000)
    yield {"command": "server", "about": ["", ""], "lang": "", "kind": "", "text": "", "act": "back", "seconds": 0.0, "reply": {"ok": True, "result": server.has()}}
    yield from ask_with_server(app, server, world, top, "back")


def matches(reply: Mapping[str, Any]) -> list[str]:
    result = reply.get("result") or []
    return [str(match.get("text") or "") for match in (result.get("matches") or [] if isinstance(result, Mapping) else result)]


def at_once(seconds: Sequence[float], longest: float) -> list[bool]:
    """Blocks of commands in a row: did they not wait, on the average? Now and then the app has to try whether the server is back."""
    return [statistics.fmean(seconds[i:i + BLOCK]) <= longest for i in range(0, len(seconds), BLOCK)]


def stays_fast(seconds: Sequence[float]) -> list[bool]:
    """Blocks of texts after the first two: were they stored about as fast as those? A median forgives a slow moment of the machine."""
    blocks = [statistics.median(seconds[i:i + BLOCK]) for i in range(0, len(seconds) - BLOCK + 1, BLOCK)]
    usual = GROWTH * statistics.median(blocks[:2] or [0.0]) + 0.02
    return [block <= usual for block in blocks[2:]]


def called(answer: Mapping[str, Any]) -> str:
    """A name for what was stored or asked that can be written down. Real lines are never shown: some of them are rude."""
    of = hashlib.sha256(answer["text"].encode()).hexdigest()[:8] if answer["kind"] == "line" else answer["kind"]
    return " ".join(filter(None, (*answer["about"], answer["lang"], of)))


def judge(answers: Iterable[Mapping[str, Any]], world: Sequence[Text], failed: dict[str, list[str]] | None = None) -> dict[str, tuple[int, int]]:
    """Stage -> (right, all). A refused or failed command is no right answer. ``failed`` gets the names of the checks that failed."""
    answers = list(answers)
    says = {text.text: text.about for text in world if text.kind in ("text", "line")}
    lang_of = {text.text: text.lang for text in world if text.kind == "text"}
    has = [row for answer in answers if answer["command"] == "server" for row in answer["reply"]["result"]]
    text_of = {row["id"]: row["text"] for row in has if row["id"]}  # what others wrote comes without its text
    longest = PATIENCE + statistics.median([answer["seconds"] for answer in answers if answer["command"] == "cmd_search_local"] or [0.0])
    count: dict[str, list[int]] = {}
    took: dict[str, list[float]] = {"stored at once": [], "answered at once": []}

    def add(stage: str, checks: Mapping[str, bool]) -> None:
        entry = count.setdefault(stage, [0, 0])
        entry[0] += sum(checks.values())
        entry[1] += len(checks)
        if failed is not None:
            failed.setdefault(stage, []).extend(name for name, ok in checks.items() if not ok)

    if any(answer["command"] == "server" for answer in answers):
        came, stored = Counter(row["text"].strip() for row in has), Counter(row["text"].strip() for row in has if row["id"])
        for answer in answers:
            if answer["command"] != "cmd_submit_evaluation":
                continue
            text, rude = answer["text"].strip(), answer["about"][0] == "rude"
            add("no rude one is stored" if rude else "stored once", {called(answer): stored[text] == (0 if rude else 1)})
            if (answer["reply"].get("result") or {}).get("status") == "blocked":
                add("blocked stay here", {called(answer): came[text] == 0})
    for answer in answers:
        about, reply = tuple(answer["about"]), answer["reply"]
        if answer["command"] in ("server", "cmd_flush_outbox"):
            continue
        if answer.get("act"):  # with the server: the first is right, and nothing is shown twice
            shown = [str(match.get("text") or text_of.get(match.get("id"), "")) for match in (reply.get("result") or {}).get("matches") or []]
            add("with the server" if answer["act"] == "back" else "found by another", {called(answer): bool(shown) and says.get(shown[0]) == about and len(set(shown)) == len(shown)})
            continue
        took["stored at once" if answer["command"] == "cmd_submit_evaluation" else "answered at once"].append(answer["seconds"] if reply.get("ok") else math.inf)
        if answer["command"] == "cmd_submit_evaluation":
            kept = bool(reply.get("ok")) and reply["result"]["status"] != "blocked"
            blocked = bool(reply.get("ok")) and reply["result"]["status"] == "blocked"
            add("rude" if about[0] == "rude" else "polite", {called(answer): blocked if about[0] == "rude" else kept})
            continue
        texts = matches(reply)
        first = bool(texts) and says.get(texts[0]) == about
        if answer["command"] == "cmd_search_merged":
            add("merged", {called(answer): first})
        elif answer["kind"] == "ask":
            add("asked", {called(answer): first})
        else:
            near = {lang_of.get(text) for text in texts[:len(LANGS)] if says.get(text) == about}
            add("same", {f"{called(answer)} finds {lang}": lang in near for lang in LANGS})
    fast = stays_fast([answer["seconds"] for answer in answers if answer["command"] == "cmd_submit_evaluation" and answer["reply"].get("ok") and answer["reply"]["result"]["status"] != "blocked"])
    for stage, blocks in {"still fast later": fast, **{stage: at_once(seconds, longest) for stage, seconds in took.items()}}.items():
        if blocks:
            add(stage, {f"block {number}": ok for number, ok in enumerate(blocks, 1)})
    return {stage: (right, total) for stage, (right, total) in count.items()}
