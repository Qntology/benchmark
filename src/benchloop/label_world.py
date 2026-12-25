"""Labels and fields of the synthetic shops: which label names which field, in twelve languages.

The detail pages show labels that name a field of the record, labels no field exists for (reward points), labels of a
table inside the page and labels whose neighbours mean almost the same (price, list price, unit cost). The generator
wrote every label next to its field, so the right assignment is known without judging any text.

The lists of the same shops name their columns. What the app makes of those stands in its log, page by page, so nothing
but the app itself has to run.
"""
from __future__ import annotations

import html as markup
import importlib
import json
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .office_documents import fold

# Fields that mean the same thing in the schema of the app: the value may stand in both, but the first has to have it.
TWINS = {"gtin": "barcode", "order_date": "registration_date"}
# What a table inside the record can say about it: the first thing ordered stands there as well.
IN_LISTS = ("goods",)
# Knowing when to stay silent shows in the surest answers: this part of the fields, whoever answers and however much.
SUREST = 0.8
HEADER = re.compile(r"\[HEADER COSINE MAP\] Header '(.+?)' → Field '([^']+)'")


def other_names(drafts: Path) -> dict[tuple[str, str], dict[str, list[str]]]:
    """Other labels for the fields, by language and kind of record. A name that is drafted for two fields says nothing and is left out."""
    out = {}
    for file in sorted(drafts.glob("*-*.json")):
        lang, _, kind = file.stem.partition("-")
        fields = json.loads(file.read_text(encoding="utf-8"))
        uses: dict[str, set[str]] = {}
        for field, names in fields.items():
            for name in names:
                uses.setdefault(fold(name), set()).add(field)
        out[lang, kind] = {field: [name for name in dict.fromkeys(names) if name and len(uses[fold(name)]) == 1] for field, names in fields.items()}
    return out


def renamed(repo: Path, drafts: Path, folder: Path, turn: int, layout: str = "detail") -> list[dict[str, Any]]:
    """The same pages with other labels, written to ``folder``. Every turn takes the next name of each field."""
    names = other_names(drafts)

    def rename(shop: Any, kind: str, columns: list[Any]) -> list[Any]:
        known = names.get((shop.lang.partition("-")[0], kind), {})
        for column in columns:
            if known.get(column.truth_field):
                column.label = known[column.truth_field][turn % len(known[column.truth_field])]
        return columns

    return pages(repo, rename, folder, layout)


def pages(repo: Path, rename: Callable[[Any, str, list[Any]], list[Any]] | None = None, folder_out: Path | None = None, layout: str = "detail") -> list[dict[str, Any]]:
    """One line for every detail page: what the score tables are made from, and ``labels`` as [label, text, field].
    With ``layout="list"`` one line for every list, and ``labels`` are its columns.

    With ``rename`` the labels are changed before the page is drawn, and the pages are written to ``folder_out``.
    """
    folder = repo / "SyntheticData" / "commerce"
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    make = importlib.import_module("generate_commerce_pages")
    out, columns, rows = [], [], []
    truth_of, columns_of = make.truth_of, dict(make.COLS_OF)

    def keep(cols: list[Any]) -> dict[str, Any]:
        columns.extend(cols)
        rows.append(list(cols))
        return truth_of(cols)

    make.truth_of = keep
    if rename and folder_out:
        folder_out.mkdir(parents=True, exist_ok=True)
        for kind, draw in columns_of.items():
            make.COLS_OF[kind] = lambda shop, record, detail, kind=kind, draw=draw: rename(shop, kind, draw(shop, record, detail)) if detail == (layout == "detail") else draw(shop, record, detail)
    try:
        for shop in make.SHOPS:
            for page, html in make.pages_for(shop, make.build_world(shop)):
                shown, drawn, columns[:], rows[:] = list(columns), list(rows), [], []
                if page["layout"] == layout:
                    file = (folder_out or folder / "output_html") / f"{page['page_id']}.html"
                    if folder_out:
                        file.write_text(html, encoding="utf-8")
                    out.append({"id": page["page_id"], "url": page["url"], "path": file.as_posix(), "lang": shop.lang,
                                "shop": shop.key, "theme": shop.theme, "truth_type": page["page_type"],
                                **({**_columns(shown, html), "rows": _rows(drawn)} if layout == "list" else _labels(shown))})
    finally:
        make.truth_of = truth_of
        make.COLS_OF.update(columns_of)
    return out


def _labels(shown: list[Any]) -> dict[str, Any]:
    return {"labels": [[col.label, col.text, col.truth_field if col.truth_value is not None else ""] for col in shown],
            "lists": {col.truth_field: str(col.truth_value) for col in shown if col.truth_field in IN_LISTS and col.truth_value is not None}}


def _columns(shown: list[Any], page: str) -> dict[str, Any]:
    """The rows of a list share their columns; a column has a field as soon as one row has a value for it.

    A card shows some of its values without saying what they are. No label can give those away, so they are no columns.
    """
    fields: dict[str, str] = {}
    for col in shown:
        if re.search(rf">\s*{re.escape(markup.escape(col.label))}\s*<", page):
            fields[col.label] = fields.get(col.label) or (col.truth_field if col.truth_value is not None else "")
    return {"labels": [[label, "", name] for label, name in fields.items()]}


def _rows(drawn: list[list[Any]]) -> dict[str, list[str]]:
    """The number of every record of a list and what its row shows."""
    return {str(number): [col.text for col in cols] for cols in drawn if (number := next((col.truth_value for col in cols if col.truth_field == "id,link"), None)) is not None}


def texts_in_lines(page: Mapping[str, Any], lines: str) -> tuple[list[str], int]:
    """The texts of the page's records that no line holds whole, and how many were looked for."""
    drawn = [text for row in page["rows"].values() for text in row] if "rows" in page else [text for _, text, _ in page["labels"]]
    asked = [text for text in dict.fromkeys(map(str, drawn)) if fold(text)]
    # A field to fill in carries its text as an attribute; the app reads it from there.
    held = [fold(line) for line in lines.splitlines()]
    return [text for text in asked if not any(fold(text) in line for line in held)], len(asked)


def headers(log: str) -> dict[str, str]:
    """Field -> name of its column, as the app says it in the log of one page. Of a name in two storeys the lower one counts."""
    return {name: header.rsplit(" > ", 1)[-1].strip() for header, name in HEADER.findall(log)}


def count_columns(page: Mapping[str, Any], mapped: Mapping[str, str]) -> dict[str, int]:
    """The columns of a list like the labels of a detail page: ``mapped`` gives a field the name of its column."""
    names = [label for label, _, _ in page["labels"]]
    table = {"fields": sorted({name for _, _, name in page["labels"] if name} | set(mapped))}
    return count(table, [name or None for _, _, name in page["labels"]], {name: names.index(column) for name, column in mapped.items() if column in names})


def truth(table: Mapping[str, Any], page: Mapping[str, Any]) -> list[str | None]:
    """The field every column of the table belongs to; None when the record has no field for it."""
    known = {(fold(label), fold(text)): name for label, text, name in page["labels"]}
    listed = {fold(value): name for name, value in (page.get("lists") or {}).items()}

    def field(label: str, value: str) -> str | None:
        place = (fold(label), fold(value))
        return known[place] or None if place in known else listed.get(place[1])

    return [field(label, value) for label, value in zip(table["labels"], table["values"], strict=True)]


def count(table: Mapping[str, Any], right: Sequence[str | None], assigned: Mapping[str, int]) -> dict[str, int]:
    """``assigned`` gives a field its column. ``free`` counts the labels without a field, ``left`` those of them nobody took."""
    wanted = {name for name in right if name and name in table["fields"]}
    hit = {name for name, column in assigned.items() if right[column] == name}
    twins = sum(name in TWINS and right[column] == TWINS[name] for name, column in assigned.items())
    free = [column for column, name in enumerate(right) if not name]
    return {"wanted": len(wanted), "right": len(hit & wanted), "wrong": len(assigned) - len(hit) - twins, "free": len(free), "left": len(set(free) - set(assigned.values()))}


def missed(table: Mapping[str, Any], right: Sequence[str | None], assigned: Mapping[str, int]) -> list[str]:
    """The fields that did not get their own column."""
    return sorted({name for name in right if name and name in table["fields"]} - {name for name, column in assigned.items() if right[column] == name})


def surest(answers: Iterable[tuple[float, bool]], wanted: int) -> tuple[int, int]:
    """Right ones among the surest answers, out of a number the world fixes: ``SUREST`` of the fields to be found.

    Counting the labels that were left alone would give full marks to a way that never answers. Here a missing answer
    is as bad as a wrong one, and a way that answers more is not blamed for its last, least sure answers.
    """
    asked = round(SUREST * wanted)
    return sum(right for _, right in sorted(answers, key=lambda answer: -answer[0])[:asked]), asked


def on_top(table: Mapping[str, Any], right: Sequence[str | None], top: Sequence[int | None]) -> list[tuple[str, bool]]:
    """The labels with a field: is it on top of their column?"""
    named = [(label, name, best) for label, name, best in zip(table["labels"], right, top, strict=True) if name in table["fields"]]
    return [(label, best is not None and TWINS.get(table["fields"][best], table["fields"][best]) == name) for label, name, best in named]


def total(counts: Iterable[Mapping[str, int]]) -> dict[str, int]:
    out: dict[str, int] = {}
    for row in counts:
        for key, value in row.items():
            out[key] = out.get(key, 0) + value
    return out


def write_plan(rows: list[dict[str, Any]], file: Path) -> int:
    file.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    return len(rows)
