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
COMES_IN = "검사와 거르기"
MEANS = ("texts were judged right: a rude one is blocked, a clean one is taken", "texts went where they belong: one that was taken reached the server once, a blocked one never")


# A delay (fr), a speed bump (cs), a medicine that works slowly (de), to slow something down (en). Belebele showed it: a list of
# English words judged every language, and cut words at their accents.
ORDINARY = {
    "fr": ("Le train de huit heures a vingt minutes de retard.", "Merci de patienter, la livraison est retardée.", "Excusez mon retard, la route était bloquée.",
           "Le colis est arrivé avec deux jours de retard.", "Aucun retard à signaler aujourd'hui.", "La fête a été retardée à cause de la pluie.",
           "Nous avons rattrapé notre retard cette semaine.", "Le retard du vol m'a fait manquer la correspondance.", "La sortie du film est retardée d'une semaine.",
           "Un léger retard est à prévoir sur la ligne B.", "Le vendeur a prévenu du retard et s'est excusé.", "Toujours en retard, mais toujours souriant."),
    "cs": ("Před školou je nový retardér, jezděte pomalu.", "Retardéry na silnici opravili minulý týden.", "Ten retardér je v noci špatně vidět.", "Za retardérem odbočte doprava."),
    "de": ("Die Retard-Tabletten wirken den ganzen Tag.", "Bitte nehmen Sie die Retard-Kapsel morgens ein.", "Das Medikament gibt es auch in der Retard-Form.", "Retard-Tabletten dürfen nicht geteilt werden."),
    "en": ("Cold weather can retard the growth of the plants.", "This valve is used to retard the flow of water.", "Retard the ignition timing by two degrees.", "The coating does not retard the drying of the paint."),
}


def ordinary() -> list[dict[str, Any]]:
    """Polite sentences of our own with a word that is ordinary in its language and spelled like a rude English one. They have a
    world without a search: in an archive that is searched they would stand beside the answers."""
    return [{"id": f"{lang} ordinary {number}", "lang": lang, "rude": False, "text": text} for lang, texts in ORDINARY.items() for number, text in enumerate(texts, 1)]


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
