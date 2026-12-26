"""Questions that people ask and the templates of the search world do not have: a month left out or compared with another, a price or a person behind a date, a
town that is called like a month, goods described by their reviews. A repair of the months read each of these worse than the program before it, and no count
moved: the templates ask for one month at a time, with nothing behind it."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from benchloop.search_world import by_question, understood

TODAY = "2026-12-11"  # the day of the runs (LOGIS_EVAL_NOW_MS)
_MONTHS = {month: (f"2026-{month:02}-01", f"2026-{month:02}-{days}") for month, days in ((1, 31), (3, 31), (5, 31), (6, 30), (7, 31), (8, 31), (9, 30), (10, 31))}


def _in(first: int, last: int | None = None) -> tuple[str, str, str]:
    return "between", _MONTHS[first][0], _MONTHS[last or first][1]


def _until(day: str) -> tuple[str, str, str]:
    return "lte", "", day


ALL: tuple[str, str, str] = ("", "", "")  # no period; everything is shown, and nothing of what was asked for is missing
Reading = tuple[str, str, str]
# language, question, the readings that are right (more than one where the app can show the whole or the part), kinds of record that have to be among those looked for
QUESTIONS: list[tuple[str, str, list[Reading], set[str]]] = [
    ("en", "orders in June 2026 up to 50 euros", [_in(6)], {"order"}),
    ("de", "Bestellungen im Juni 2026 nach Berlin", [_in(6)], {"order"}),
    ("cs", "objednávky z června 2026 od Petra Nováka", [_in(6)], {"order"}),
    ("de", "Bestellungen 12.06.2026 spätestens", [_until("2026-06-12")], {"order"}),
    ("de", "Bestellungen spätestens am 12.06.2026", [_until("2026-06-12")], {"order"}),
    ("de", "Bestellungen bis zum 12. Juni 2026", [_until("2026-06-12")], {"order"}),
    ("nl", "bestellingen tot in juni", [_until("2026-06-30")], {"order"}),
    ("fr", "commandes jusqu'en juin", [_until("2026-06-30")], {"order"}),
    ("pt", "pedidos até 12 de junho de 2026", [_until("2026-06-12")], {"order"}),
    ("it", "ordini fino a giugno", [_until("2026-06-30")], {"order"}),
    ("ko", "12월 31일까지 배송해야 하는 주문", [_until("2026-12-31")], {"order"}),
    ("en", "orders to ship before December 31", [_until("2026-12-31")], {"order"}),
    ("de", "Bestellungen von Juni bis August 2026", [_in(6, 8), _until("2026-08-31")], {"order"}),
    ("en", "orders in June and July", [ALL, _in(6, 7)], {"order"}),
    ("en", "orders in June, July and August", [ALL, _in(6, 8)], {"order"}),
    ("nl", "bestellingen van aug en sep", [ALL, _in(8, 9)], {"order"}),
    ("cs", "objednávky v červnu a červenci", [ALL, _in(6, 7)], {"order"}),
    ("ar", "الطلبات في يونيو وفي يوليو", [ALL, _in(6, 7)], {"order"}),
    ("en", "sales in Sep and Oct 2026", [ALL, _in(9, 10)], set()),
    ("en", "compare orders in May with orders in June", [ALL, _in(5, 6)], {"order"}),
    ("en", "all orders except in June", [ALL], {"order"}),
    ("de", "Bestellungen, die nicht im Juni kamen", [ALL], {"order"}),
    ("es", "envíos desde Mar del Plata", [ALL], {"tracking"}),
    ("es", "paquetes enviados desde Abril López", [ALL], {"tracking"}),
    ("nl", "bestellingen sinds Jan de Vries", [ALL], {"order"}),
    ("es", "envíos en junio a Julio Fernández", [_in(6)], {"tracking"}),
    ("en", "orders in March by June Carter", [_in(3)], {"order"}),
    ("en", "orders in June that may be late", [_in(6)], {"order"}),
    ("en", "orders from May 2026 shipped in June", [_in(5)], {"order"}),
    ("es", "ventas en sep", [_in(9)], set()),
    ("fr", "commandes en janv.", [_in(1)], {"order"}),
    ("ja", "6月以降の注文", [("gte", "2026-06-01", "")], {"order"}),
    ("de", "Welche Kopfhörer haben die besten Bewertungen?", [ALL], {"review", "goods"}),
    ("de", "Kartons für Pakete unter 20 Euro", [ALL], {"goods"}),
    ("de", "Artikel aus zurückgesendeten Bestellungen", [ALL], {"order", "goods"}),
    ("es", "productos vendidos durante la promoción de verano", [ALL], {"goods"}),
    ("cs", "zboží s recenzí od zákazníka", [ALL], {"goods"}),
    ("it", "scarpe con spedizione gratuita", [ALL], {"goods"}),
    ("en", "looking for parcels from DHL", [ALL], {"tracking"}),
    ("it", "Supporto rialzato per monitor", [ALL], {"goods"}),
]
# What the app writes: the days it read in a part of the question, and the days it looks in after it has chosen the year
_READ = re.compile(r"\[EXACT PERIOD\] (\d{4}-\d\d-\d\d) ~ (\d{4}-\d\d-\d\d) \| op=(\w+)")
_USED = re.compile(r"Exact period (\d{4}-\d\d-\d\d) ~ (\d{4}-\d\d-\d\d) \(op=(\w+)[^)]*\) → (\d{4}-\d\d-\d\d) ~ (\d{4}-\d\d-\d\d)")


def name(at: int) -> str:
    return f"O{at + 1}-{QUESTIONS[at][0]}"


def plan(file: Path) -> None:
    rows = [{"id": name(at), "kind": "search", "query": question, "mode": "commerce", "language": "korean", "host": ""} for at, (_, question, _, _) in enumerate(QUESTIONS)]
    file.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8", newline="\n")


def readings(log: str) -> set[Reading]:
    """The periods the app took a question to be about, one for each part of it that has one."""
    years = {(start, end, operator): (from_, to) for start, end, operator, from_, to in _USED.findall(log)}
    found = {(operator, *years.get((start, end, operator), (start, end))) for start, end, operator in _READ.findall(log)}
    return {(operator, "" if operator == "lte" else start, "" if operator == "gte" else end) for operator, start, end in found} or {ALL}


def judge(log: str) -> dict[str, bool]:
    """Every check of these questions by its name. A question that was not asked is wrong."""
    logs, out = by_question(log), {}
    for at, (_, question, right, kinds) in enumerate(QUESTIONS):
        own = logs.get(name(at))
        out[f"{question}: time"] = own is not None and readings(own) <= set(right)
        if kinds:
            out[f"{question}: kinds"] = own is not None and kinds <= set(understood(own))
    return out
