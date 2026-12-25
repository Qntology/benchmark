"""Belebele through premium-discount's own app: one archive with passages in twelve languages, asked in each of them.

The app stores the passages and answers the questions; nothing here embeds or ranks. A question has twelve right
passages, the same text in twelve languages. Passages are the witnesses, not questions: everything asked about one
passage, in any language, moves together. Evaluation only, the authors ask not to train on it.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

from .answering_server import Server
from .meaning_world import LANGS, SITE, App, matches

FILES = {"en": "eng_Latn", "de": "deu_Latn", "es": "spa_Latn", "fr": "fra_Latn", "ja": "jpn_Jpan", "pt": "por_Latn", "ar": "arb_Arab", "cs": "ces_Latn", "it": "ita_Latn", "ko": "kor_Hang", "nl": "nld_Latn", "zh": "zho_Hans"}
PARTS = {"explore": (0,), "confirm": (1,), "held-out": (2, 3)}
LEGS = ("검사와 거르기", "뜻 벡터", "내 글에서 찾기")
MEANS = ("passages were taken into the archive; all of them are clean", "right passages are among the twelve nearest when the question is compared with every one of them",
         "of the twelve nearest passages are among the twelve the app shows")


def part_of(number: int) -> str:
    """Quarters of the passages, by their number in the English file. Half of them are kept aside for one decision."""
    quarter = int(hashlib.sha256(f"belebele-passage-{number}".encode()).hexdigest(), 16) % 4
    return next(name for name, quarters in PARTS.items() if quarter in quarters)


def read(folder: Path, part: str) -> tuple[dict[tuple[str, str], str], list[dict[str, str]]]:
    """(passage, language) -> text, and the questions. Address and number of a question are the same in every language; they
    tell which passage of the English file it is about."""
    passages: dict[tuple[str, str], str] = {}
    questions: list[dict[str, str]] = []
    names: dict[tuple[str, str], int] = {}
    order: dict[str, int] = {}
    rows = {lang: [json.loads(line) for line in (folder / f"{file}.jsonl").read_text(encoding="utf-8").splitlines()] for lang, file in FILES.items()}
    for row in rows["en"]:
        names[row["link"], str(row["question_number"])] = order.setdefault(row["flores_passage"], len(order))
    for lang, own in rows.items():
        for row in own:
            number = names[row["link"], str(row["question_number"])]
            if part_of(number) != part:
                continue
            name = f"passage {number}"
            passages[name, lang] = row["flores_passage"]
            questions.append({"case": f"{lang}/{row['link']}/{row['question_number']}", "lang": lang, "passage": name, "question": row["question"]})
    return passages, questions


def pick(questions: Sequence[dict[str, str]], each: int) -> list[dict[str, str]]:
    """At most ``each`` questions of a passage in a language; the languages take turns with the numbers, so none gets the easy ones."""
    taken: dict[tuple[str, str], int] = {}
    kept = []
    for question in sorted(questions, key=lambda q: hashlib.sha256(q["case"].encode()).hexdigest()):
        key = question["passage"], question["lang"]
        if taken.get(key, 0) < each:
            taken[key] = taken.get(key, 0) + 1
            kept.append(question)
    return sorted(kept, key=lambda q: q["case"])


def ask_app(app: App, passages: Mapping[tuple[str, str], str], questions: Iterable[Mapping[str, str]], server: Server | None = None) -> Iterator[dict[str, Any]]:
    """With ``server`` the same question goes there too, with the vector the app made of it. Compared with every passage it tells
    whether the vector or the search in the archive has lost a passage."""
    kept: dict[str, tuple[str, str]] = {}
    blocked: list[str] = []
    for key, text in sorted(passages.items(), key=lambda item: hashlib.sha256(repr(item[0]).encode()).hexdigest()):
        reply = app.call("cmd_submit_evaluation", text=text, cc=SITE)
        if not reply.get("ok"):  # a smaller archive would be easier in one way and unfair in another; it is not the archive of this benchmark
            raise RuntimeError(f"the app did not take {key} after {len(kept)} passages: {json.dumps(reply, ensure_ascii=False)[:300]}")
        if reply["result"]["status"] != "blocked":
            kept[text.strip()] = key
        else:
            blocked.append(" ".join(key))
    for question in questions:
        found = [kept.get(text.strip()) for text in matches(app.call("cmd_search_local", query=question["question"], top_k=len(LANGS)))]
        answer = {"case": question["case"], "lang": question["lang"], "passage": question["passage"], "stored": len(kept), "blocked": blocked, "found": [list(key) if key else None for key in found]}
        if server:
            before = len(server.questions)
            app.call("cmd_search_merged", query=question["question"], top_k=len(LANGS))
            if len(server.questions) != before + 1:
                raise RuntimeError("the app did not ask its server, so nobody knows the vector of the question")
            answer["nearest"] = [list(key) if key else None for key in (kept.get(text.strip()) for text in server.nearest(server.questions[-1], len(LANGS)))]
        yield answer


def by_leg(answers: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, bool]]:
    """Every check of every leg by its name. A passage that the vector does not bring near is not lost by the search."""
    out: dict[str, dict[str, bool]] = {leg: {} for leg in LEGS}
    if answers:
        out[LEGS[0]] = {**{f"stored {number}": True for number in range(answers[0]["stored"])}, **{f"{name} was blocked": False for name in answers[0]["blocked"]}}
    for answer in answers:
        near = [tuple(key) for key in answer["nearest"] if key]
        shown = {tuple(key) for key in answer["found"] if key}
        about = f"{answer['passage']}, question {answer['case'].rpartition('/')[2]} in {answer['lang']}"  # never the address of the case
        out[LEGS[1]].update({f"{about}: {lang}": (answer["passage"], lang) in near for lang in LANGS})
        out[LEGS[2]].update({f"{about}: {' '.join(key)}": key in shown for key in near})
    return out


def scores(answers: Iterable[Mapping[str, Any]], what: str) -> dict[str, float]:
    """``all``: the share of the twelve right passages among the first twelve. ``first``: 1 if the first is right."""
    out = {}
    for answer in answers:
        right = [bool(key) and key[0] == answer["passage"] for key in answer["found"]]
        out[answer["case"]] = sum(right[:len(LANGS)]) / len(LANGS) if what == "all" else float(bool(right) and right[0])
    return out
