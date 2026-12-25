"""logis-center's search on its world of shops and trade papers: at which stage does a question lose its answer?

A question of the world names what it starts from and the kind of record it asks for (``goods+month→order``), and the
world knows every record that answers it. The app says in its log which kinds it understood. What stands on the
screen is worked out by the world's own scorer, which plays the screen of the app.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

STAGES = ("어디서 찾기", "질의 나누기", "후보 모으기", "순위 합치기", "건너가기")
MEANS = ("questions asked in the shop were looked up where their answer lies: among its records, or among the trade documents if they name one",
         "questions to the shop were understood as being about a kind of record on their way", "records that answer the questions stand on the screen",
         "questions show a right record first", "records that lie one or two links away from what the question names were reached")
BEGIN = re.compile(r"(?m)^@@EVAL BEGIN (\S+) .*$")
REROUTED = "[MODE REROUTE / QUERY] 🔀"
KINDS = re.compile(r"\[WHOLE QUERY FUSION/[^\]]*\] 유형 (\[[^\]]*\])")


def by_question(log: str) -> dict[str, str]:
    parts = BEGIN.split(log)
    return dict(zip(parts[1::2], parts[2::2]))


def on_the_way(kind: str) -> set[str]:
    """The kinds of records between what a question names and what it asks for: ``customer→review→goods`` leads through reviews to goods."""
    return {word.lower() for word in re.split(r"[→+·,]", re.sub(r"×\d+", "", kind)) if word}


def understood(log: str) -> list[str]:
    found = KINDS.search(log)
    return re.findall(r'"([^"]+)"', found.group(1)) if found else []


def judge(rows: Iterable[Mapping[str, Any]], relevant: Mapping[str, Sequence[str]], logs: Mapping[str, str]) -> dict[str, tuple[int, int]]:
    """``rows`` are the scorer's: ``rall`` is the share of the right records that stand on the screen, ``hit1`` says that the first is one.
    ``domain`` is where the answer lies, ``asked_in`` where the question was asked if that is another place."""
    count = {stage: [0, 0] for stage in STAGES}

    def add(stage: str, right: int, total: int) -> None:
        count[stage][0] += right
        count[stage][1] += total

    for row in rows:
        if row.get("asked_in", row.get("domain")) == "commerce":
            add(STAGES[0], (REROUTED in logs.get(row["id"], "")) == (row["domain"] != "commerce"), 1)
        total = len(relevant[row["id"]])
        shown = round(row["rall"] * total)
        if row.get("domain") == "commerce":  # for trade documents the app does not say what it understood
            add(STAGES[1], bool({kind.lower() for kind in understood(logs.get(row["id"], ""))} & on_the_way(row["kind"])), 1)
        add(STAGES[2], shown, total)
        add(STAGES[3], bool(shown and row["hit1"]), 1)  # of all questions: of those that reach the screen it would be another number after every change
        if "→" in row["kind"]:
            add(STAGES[4], shown, total)
    return {stage: (right, total) for stage, (right, total) in count.items()}


def failed(rows: Iterable[Mapping[str, Any]], relevant: Mapping[str, Sequence[str]], logs: Mapping[str, str]) -> dict[str, list[str]]:
    """The checks of every stage that failed, by the name of their question; a question that misses three records is named three times."""
    names: dict[str, list[str]] = {stage: [] for stage in STAGES}
    for row in rows:
        for stage, (right, total) in judge([row], relevant, logs).items():
            missing = total - right
            names[stage] += [row["id"]] if missing == 1 else [f"{row['id']} #{number}" for number in range(1, missing + 1)]
    return names
