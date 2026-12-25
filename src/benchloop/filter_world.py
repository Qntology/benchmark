"""Rude and clean texts in twelve languages, given to premium-discount's own app one by one: which does it take, and which reach its server?

The texts stay in a file on this machine. Answers, logs and cards hold numbers and names like ``de 12``, never a text.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import Any

from .answering_server import Server
from .meaning_world import SITE, App

LEGS = ("욕설 점수", "저장하고 보내기")
MEANS = ("texts were judged right: a rude one is blocked, a clean one is taken", "texts went where they belong: one that was taken reached the server once, a blocked one never")


def ask_app(app: App, texts: Iterable[Mapping[str, Any]], server: Server) -> Iterator[dict[str, Any]]:
    """``texts``: id, lang, rude, text. A text the app calls no valid input was not judged at all."""
    for row in texts:
        reply = app.call("cmd_submit_evaluation", text=row["text"], cc=SITE)
        said = (reply.get("result") or {}).get("status") if reply.get("ok") else "refused"
        there = sum(entry["times"] for entry in server.has() if entry["text"].strip() == row["text"].strip())
        yield {"id": row["id"], "lang": row["lang"], "rude": bool(row["rude"]), "status": said, "arrived": there}


def by_leg(answers: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, bool]]:
    judged, sent = {}, {}
    for answer in answers:
        blocked = answer["status"] == "blocked"
        judged[answer["id"]] = answer["status"] != "refused" and blocked == answer["rude"]
        sent[answer["id"]] = answer["arrived"] == (0 if blocked or answer["status"] == "refused" else 1)
    return dict(zip(LEGS, (judged, sent)))


def by_language(answers: Sequence[Mapping[str, Any]]) -> dict[str, dict[bool, tuple[int, int]]]:
    """Language -> rude or not -> judged right, all."""
    right, total = Counter(), Counter()
    judged = by_leg(answers)[LEGS[0]]
    for answer in answers:
        right[answer["lang"], answer["rude"]] += judged[answer["id"]]
        total[answer["lang"], answer["rude"]] += 1
    return {lang: {rude: (right[lang, rude], total[lang, rude]) for rude in (True, False)} for lang in sorted({lang for lang, _ in total})}
