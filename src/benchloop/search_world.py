"""logis-center's search on its world of shops and trade papers: at which stage does a question lose its answer?

A question of the world names what it starts from and the kind of record it asks for (``goods+month→order``), and the
world knows every record that answers it. The app says in its log which kinds it understood. What stands on the
screen is worked out by the world's own scorer, which plays the screen of the app.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any

STAGES = ("어디서 찾기", "질의 나누기", "후보 모으기", "순위 합치기", "건너가기")
MEANS = ("questions asked in the shop were looked up where their answer lies: among its records, or among the trade documents if they name one",
         "questions to the shop were understood: as being about a kind of record on their way, and in the month they name", "records that answer the questions stand on the screen",
         "questions show a right record first", "records that lie one or two links away from what the question names were reached")
BEGIN = re.compile(r"(?m)^@@EVAL BEGIN (\S+) .*$")
REROUTED = "[MODE REROUTE / QUERY] 🔀"
PERIOD = re.compile(r"\[EXACT PERIOD\] \d{4}-(\d\d)-01 ~ \d{4}-(\d\d)-(?:2[89]|3[01])")
KINDS = re.compile(r"\[WHOLE QUERY FUSION/[^\]]*\] 유형 (\[[^\]]*\])")


def by_question(log: str) -> dict[str, str]:
    parts = BEGIN.split(log)
    return dict(zip(parts[1::2], parts[2::2]))


def on_the_way(kind: str) -> set[str]:
    """The kinds of records between what a question names and what it asks for: ``customer→review→goods`` leads through reviews to goods,
    and ``event period→order→goods`` begins with an event."""
    return {word.lower() for word in re.split(r"[→+·, ]", re.sub(r"×\d+", "", kind)) if word}


def understood(log: str) -> list[str]:
    found = KINDS.search(log)
    return re.findall(r'"([^"]+)"', found.group(1)) if found else []


def went_across(log: str) -> bool:
    """The app says itself when it followed the ties of a record to the kind that was asked for."""
    return "🧭 [RELATION" in log


def month_read(log: str) -> int | None:
    """The one whole month the app took the question to be about."""
    found = PERIOD.search(log)
    return int(found.group(1)) if found and found.group(1) == found.group(2) else None


def checks(row: Mapping[str, Any], relevant: Mapping[str, Sequence[str]], logs: Mapping[str, str], months: Mapping[str, int] | None = None) -> Iterator[tuple[str, str, bool]]:
    """Every check of one question: its stage, its name, and whether it holds. The name says what is checked: a question that failed two checks and now
    fails one of them has no new failure. Which of its records are missing the scorer does not say, so they are numbered.

    ``row`` is the scorer's: ``rall`` is the share of the right records that stand on the screen, ``hit1`` says that the first is one.
    ``domain`` is where the answer lies, ``asked_in`` where the question was asked if that is another place. ``months``: the month a question names."""
    name, log, total = row["id"], logs.get(row["id"], ""), len(relevant[row["id"]])
    missing = total - round(row["rall"] * total)
    records = [(name if total == 1 else f"{name} #{number}", number > missing) for number in range(1, total + 1)]
    if row.get("asked_in", row.get("domain")) == "commerce":
        yield STAGES[0], name, (REROUTED in log) == (row["domain"] != "commerce")
    if row.get("domain") == "commerce":  # for trade documents the app does not say what it understood
        yield STAGES[1], f"{name}: kind", bool({kind.lower() for kind in understood(log)} & on_the_way(row["kind"]))
        if name in (months or {}):
            yield STAGES[1], f"{name}: month", month_read(log) == months[name]
    yield from ((STAGES[2], record, right) for record, right in records)
    yield STAGES[3], name, bool(missing < total and row["hit1"])  # of all questions: of those that reach the screen it would be another number after every change
    if "→" in row["kind"]:
        yield from ((STAGES[4], record, right) for record, right in records)


def judge(rows: Iterable[Mapping[str, Any]], relevant: Mapping[str, Sequence[str]], logs: Mapping[str, str], months: Mapping[str, int] | None = None) -> dict[str, tuple[int, int]]:
    """How many checks of every stage hold, and how many there are."""
    found = [(stage, right) for row in rows for stage, _, right in checks(row, relevant, logs, months)]
    return {stage: (sum(right for own, right in found if own == stage), sum(own == stage for own, _ in found)) for stage in STAGES}


def failed(rows: Iterable[Mapping[str, Any]], relevant: Mapping[str, Sequence[str]], logs: Mapping[str, str], months: Mapping[str, int] | None = None) -> dict[str, list[str]]:
    """The checks of every stage that failed, by name."""
    found = [check for row in rows for check in checks(row, relevant, logs, months)]
    return {stage: [name for own, name, right in found if own == stage and not right] for stage in STAGES}
