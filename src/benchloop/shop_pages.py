"""logis-center on the pages of its synthetic shops: how many values are still right after each stage?

Every stage is counted against the same truths, the values a page shows for its record and the fields it does not
show. Two programs can then be compared even when a repaired stage hands more to the later ones, and the first stage
that loses many values is the one to repair first. What a stage did is read from the app's own log. Whether two
values are the same is decided by the world's own scorer (``SyntheticData/eval`` of logis-center).
"""
from __future__ import annotations

import importlib
import json
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

STAGES = ("틀 벗기기", "쌍 만들기", "필드에 배정", "모델로 채우기", "저장과 색인")
MEANS = ("values stay and texts of the site's frame are gone", "values that the page labels arrive with a label", "values stand at their own field",
         "values are read out right and fields the page does not show stay empty", "values are right in the saved record")
PAGE_STAGES = ("언어 알기", "유형 정하기", "목록과 상세", "행 나누기", STAGES[4])
PAGE_MEANS = ("pages were read in their own language", "pages got the right kind", "pages were told apart as list or detail", "records of the lists were read as rows of their own and lists have no other rows", "values of the lists are right in the saved records and rows with no value at a second field")
FRAME = ("header", "nav", "aside", "footer")
VOID = {"br", "hr", "img", "input", "link", "meta", "source", "wbr", "col", "area", "base", "embed", "track", "param"}
# Fields the app composes itself; a page never shows them.
COMPOSED = re.compile(r"insight$|^layout_|^(?:currency|tags|short_description)$")

KIND = re.compile(r"Classified Page Type: (\w+)")
KIND_BY_LABELS = re.compile(r"\[PAGE TYPE BY LABELS\].*'(\w+)' (?:그대로|로 바로잡습니다)")  # all that is said about a page of a known address
LANGUAGE = re.compile(r"Detected Language: ([\w-]+)|\[DOC LANG\][^']*'([\w-]+)'")
WRITTEN_IN = re.compile(r"<html[^>]*\blang=[\"']?([\w-]+)", re.IGNORECASE)
LAYOUT = re.compile(r"\[STRUCT LAYOUT\][^\n]*최종 (true|false)")
TASK = re.compile(r"(?m)^.*\[PROCESS\] \S+ Task (\S+) started processing\.")
LINE = re.compile(r"(?m)\[FILTERED PUG\] Line \d+ : (.*)$")
PAIR = re.compile(r"(?m)\[DETAIL PAIR\] Line \d+ \|.*?\| Label: '(.*?)' \| Value: '(.*)'\s*$")
MAPPED = re.compile(r"(?m)\[DETAIL PAIR COSINE MAP\] Label '.*?' → Field '([\w,]+)' .*?\| Value: \"(.*)\"\s*$")
ASSIGNED = re.compile(r"(?m)\[EXCLUSIVE ASSIGN\] '([\w,]+)' .*? \| \"(.*)\"\s*$")
ROW = re.compile(r"(?m)Successfully Merged Extracted Item \d+/\d+: (\{.*\})\s*$")
PLACED = re.compile(r"(?m)\[CELL ANSWER\].*?: \"([\w,]+)\": \"(.*)\"\s*$")  # a value without a label: the name behind the number, a word that is a state
FILLED = re.compile(r"(?m)(?:mapped without LLM|✅ Extracted): \"([\w,]+)\": \"(.*)\"\s*$")


@dataclass
class Page:
    name: str
    kind: str
    groups: dict[str, str]
    shows: dict[str, Any]                                 # field -> value that the page shows for its record
    lacks: list[str]                                      # fields of this kind that the page does not show
    frame: list[str] = field(default_factory=list)        # texts of menu, side column and footer
    rows: dict[str, dict[str, Any]] | None = None         # the records of a list by their number, None on a detail page
    number: str = ""                                      # the number of the record of a detail page
    lang: str = ""                                        # what the page says it is written in
    bare: frozenset[str] = frozenset()                    # fields whose value stands there without a label; no program can pair them with one


@dataclass
class Scorer:
    contains: Callable[[Any, Any], bool]                  # is the value in this text?
    saved: Callable[[str, Any, Mapping[str, Any]], bool]  # is the field right in the saved record?


class _Texts(HTMLParser):
    """The texts of a page, apart for its frame and for the rest, and for each of the rest the boxes it stands in."""

    def __init__(self) -> None:
        super().__init__()
        self.open: list[str] = []
        self.inside: list[int] = []
        self.boxes = 0
        self.headed: set[int] = set()        # tables with a column name
        self.frame: list[str] = []
        self.rest: list[str] = []
        self.where: list[tuple[int, ...]] = []

    def add(self, text: str) -> None:
        self.rest.append(text)
        self.where.append(tuple(self.inside))

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag not in VOID:
            self.boxes += 1
            self.open.append(tag)
            self.inside.append(self.boxes)
        if tag == "th":
            self.headed.update(box for name, box in zip(self.open, self.inside) if name == "table")
        if tag == "input":
            self.add(str(dict(attrs).get("value") or ""))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.open:
            at = len(self.open) - 1 - self.open[::-1].index(tag)
            del self.open[at:], self.inside[at:]

    def handle_data(self, data: str) -> None:
        if not {"head", "script", "style"} & set(self.open):
            text = " ".join(data.split())
            if set(FRAME) & set(self.open):
                self.frame.append(text)
            else:
                self.add(text)

    def labels(self, at: int, is_value: Callable[[str], bool]) -> bool:
        """Does the page say what the text at this place is? In the smallest box that holds another text too, a text before it that is no
        value itself is its label, and so is the name of its column. In "<box>K1 / Steel kettle / Sold out</box>" there is none."""
        if self.headed & set(self.where[at]):
            return True
        for depth in range(len(self.where[at]), 0, -1):
            inside = [i for i, where in enumerate(self.where) if self.rest[i] and where[:depth] == self.where[at][:depth]]
            if len(inside) > 1:
                return any(i < at and not is_value(self.rest[i]) for i in inside)
        return False


def page_from(spec: Mapping[str, Any], html: str, known: Iterable[str], scorer: Scorer) -> Page:
    """``spec`` is what the world wrote down about the page, ``known`` the fields the app looks for on this kind of page."""
    texts = _Texts()
    texts.feed(html)
    body = " ".join(texts.rest)
    lang = found.group(1).lower().split("-")[0] if (found := WRITTEN_IN.search(html)) else ""
    groups = {key: str(spec.get(key)) for key in ("lang", "theme", "shop")}
    if spec["layout"] == "list":
        shown = {str(row["id,link"]): {name: value for name, value in row.items() if name != "id,link" and value is not None
                                       and any(scorer.contains(value, text) for text in texts.rest)} for row in spec["items"]}
        return Page(spec["page_id"], spec["page_type"], groups, {}, [], [], shown, lang=lang)
    truths = {name: value for name, value in spec["fields"].items() if value is not None}
    shows = {name: value for name, value in truths.items() if name != "id,link" and any(scorer.contains(value, text) for text in (*texts.rest, body))}
    frame = [text for text in dict.fromkeys(texts.frame) if len(text) > 1 and text not in body]
    stands = {name: [at for at, text in enumerate(texts.rest) if text and scorer.contains(value, text)] for name, value in shows.items()}
    values = {at for places in (*stands.values(), [at for at, text in enumerate(texts.rest) if text and scorer.contains(truths.get("id,link"), text)]) for at in places}
    is_value = {texts.rest[at] for at in values}.__contains__
    bare = frozenset(name for name, places in stands.items() if places and not any(texts.labels(at, is_value) for at in places))
    return Page(spec["page_id"], spec["page_type"], groups, shows,
                [name for name in known if name not in truths and not COMPOSED.search(name)], frame, number=str(truths.get("id,link") or ""), lang=lang, bare=bare)


def text_of(line: Any) -> str:
    """A line carries its tag, ``td | 350 Kč`` or only ``| 350 Kč``; the text stands behind the last bar."""
    return re.split(r"(?:^| )\| ", str(line))[-1].strip()


def by_task(log: str) -> dict[str, str]:
    parts = TASK.split(log)
    return dict(zip(parts[1::2], parts[2::2]))


def _bare(number: Any) -> str:
    return re.sub(r"[\W_]", "", str(number or "")).lower()


def kind_in(log: str) -> str | None:
    """The kind the app took the page for, None when it says nothing about it."""
    found = KIND.search(log) or KIND_BY_LABELS.search(log)
    return found.group(1) if found else None


def language_in(log: str) -> str:
    """The language the app reads the page in: what it said last, without the script (``zh-hans``)."""
    said = [a or b for a, b in LANGUAGE.findall(log)]
    return said[-1].split("-")[0] if said else ""


def own_record(items: Iterable[Mapping[str, Any]], number: str, kind: str) -> Mapping[str, Any] | None:
    """The saved record that carries this number as its own. A record that only mentions it, as an order does its parcel, is another one."""
    own = [item for item in items if _bare(number) and _bare(number) in (_bare((item.get("data") or {}).get("no")), _bare(re.split(r"[=/]", str((item.get("data") or {}).get("link") or ""))[-1]))]
    return next((item.get("data") or {} for item in sorted(own, key=lambda item: item.get("type") != kind)), None)


def follow(page: Page, log: str, saved: Mapping[str, Any], scorer: Scorer) -> dict[str, dict[str, bool]]:
    """For each stage: every truth of the page and whether the stage left it right."""
    lines, pairs = LINE.findall(log), [value for _, value in PAIR.findall(log)]
    given = {**dict(ASSIGNED.findall(log)), **dict(MAPPED.findall(log)), **dict(PLACED.findall(log))}  # what a label decided stands, and what its place did
    filled = dict(FILLED.findall(log))
    said = "\n".join(line for line in lines if not line.startswith("head"))  # the title may name the shop
    out = {
        STAGES[0]: {**{name: any(scorer.contains(value, line) for line in lines) for name, value in page.shows.items()},
                    **{f"frame: {text}": text not in said for text in page.frame}},
        STAGES[1]: {name: any(scorer.contains(value, pair) for pair in pairs) for name, value in page.shows.items() if name not in page.bare},
        STAGES[2]: {name: name in given and scorer.contains(value, given[name]) for name, value in page.shows.items()},
        STAGES[3]: {**{name: name in filled and scorer.contains(value, filled[name]) for name, value in page.shows.items()},
                    **{f"empty: {name}": not filled.get(name) for name in page.lacks}},
        STAGES[4]: {name: scorer.saved(name, value, saved) for name, value in page.shows.items()},
    }
    if not lines:  # the app did not get this far: nothing was kept, taken away or left empty on purpose
        out = {stage: dict.fromkeys(checks, False) for stage, checks in out.items()}
    return out


def said_twice(row: Mapping[str, Any], shown: Mapping[str, Any], columns: Iterable[str], scorer: Scorer) -> dict[str, Any]:
    """Fields the list does not show, filled with a value that the row shows for another field: a carrier as the sender, a name as the colour."""
    return {name: value for name, value in row.items() if value not in ("", None) and name not in {*columns, "id", "link"} and not COMPOSED.search(name)
            and any(scorer.contains(other, value) for other in shown.values())}


def judge_page(page: Page, log: str, items: list[Mapping[str, Any]], scorer: Scorer, store: Sequence[Mapping[str, Any]] = ()) -> dict[str, dict[str, bool]]:
    """What the app took the page for, and what it kept of a list. A page of a known address has no judgement in the log; what was read of it shows it.

    ``items`` are the records that this page changed, ``store`` is all that is saved after it: a row whose record was known
    better from its own page changes nothing and is not lost. What the page changed goes first, as two shops can use one number.
    """
    kinds = [str(item.get("type")) for item in items]
    kind = kind_in(log) or max(set(kinds), key=kinds.count, default="")
    detail = found.group(1) == "true" if (found := LAYOUT.search(log)) else not ROW.search(log)  # a page that was read row by row is a list
    out = {PAGE_STAGES[0]: {"language": language_in(log) == page.lang} if page.lang else {}, PAGE_STAGES[1]: {"kind": kind == page.kind},
           PAGE_STAGES[2]: {"layout": bool(log) and detail == (page.rows is None)}, PAGE_STAGES[3]: {}, PAGE_STAGES[4]: {}}
    if page.rows is None:
        return out
    rows = [json.loads(row) for row in ROW.findall(log)]
    read, wanted = [_bare(row.get("id")) for row in rows], {_bare(number) for number in page.rows}
    columns = {name for fields in page.rows.values() for name in fields}
    out[PAGE_STAGES[3]] = {**{number: _bare(number) in read for number in page.rows}, "no other rows": bool(read) and len(read) == len(set(read)) and set(read) <= wanted}
    for number, fields in page.rows.items():
        data = own_record(items, number, page.kind) or own_record(store, number, page.kind)
        out[PAGE_STAGES[4]].update({f"{number} {name}": data is not None and scorer.saved(name, value, data) for name, value in fields.items()})
        row = next((row for row in rows if _bare(row.get("id")) == _bare(number)), None)
        out[PAGE_STAGES[4]][f"{number} (no value twice)"] = row is not None and not said_twice(row, fields, columns, scorer)
    return out


def kept(rows: Iterable[Mapping[str, Any]], end: Iterable[Mapping[str, Any]] = ()) -> tuple[dict[str, list], dict[str, list]]:
    """By page: the records it changed, and all that is saved after it.

    ``end`` is the store when the run was over. A record that another page had only named (the goods of an event) gets its
    values later without a new date, so it is not among those that the page changed. It counts as it was kept in the end.
    """
    last, store = {item["id"]: item for item in end}, {}
    changed: dict[str, list] = {}
    after: dict[str, list] = {}
    for row in rows:
        changed[row["id"]] = row.get("items") or []
        store.update({item["id"]: last.get(item["id"], item) for item in changed[row["id"]]})
        after[row["id"]] = list(store.values())
    return changed, after


def same_day(value: Any, text: str) -> bool:
    """``04/06/2026`` is the fourth of June in one country and the sixth of April in another: either way it is the day that was printed."""
    iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(value))
    found = re.search(r"(?<!\d)(\d{1,2})[./-] ?(\d{1,2})[./-] ?(\d{4})(?!\d)", text)
    return bool(iso and found) and found.group(3) == iso.group(1) and sorted(map(int, found.groups()[:2])) == sorted((int(iso.group(2)), int(iso.group(3))))


def stars(text: str) -> float | None:
    """``★★★★☆`` is a four. The truth says 4, so a page full of stars seemed to show no rating at all, and nobody asked where the 28 ratings had gone."""
    signs = "".join(text.split())
    return signs.count("★") + signs.count("⭐") + 0.5 * signs.count("½") if signs and not signs.strip("★☆⭐½") else None


def scorer_of(repo: Path) -> Scorer:
    folder = str(repo / "SyntheticData" / "eval")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    world, values = importlib.import_module("score_commerce"), importlib.import_module("normalize")
    statuses = world.status_table()

    def contains(value: Any, text: Any) -> bool:
        shown = text_of(text)
        if values.same_value(value, shown) or same_day(value, shown) or stars(shown) is not None and stars(shown) == values.to_number(value):
            return True
        return len(values.fold(value)) > 3 and values.to_number(value) is None and values.fold(value) in values.fold(shown)

    def saved(name: str, value: Any, data: Mapping[str, Any]) -> bool:
        # A field that points to another record holds its number; the name that stood on the page is kept beside it.
        shown = {**data, name: data[f"{name}_title"]} if data.get(f"{name}_title") else data
        return world.check_field(name, value, shown, statuses) == "맞음"

    return Scorer(contains, saved)


def load(repo: Path, plan: Path, scorer: Scorer) -> list[Page]:
    """The pages of a plan with their truths."""
    import yaml

    fields = json.loads((repo / "crates/logis-bias/src/full_bias.json").read_text(encoding="utf-8"))["en"]
    pages = []
    for row in map(json.loads, plan.read_text(encoding="utf-8").splitlines()):
        if row.get("kind") == "document":  # a plan of the shared world holds trade papers too; one_world.py counts those
            continue
        html = Path(row.get("drawn_from") or row["path"])  # a changed page may no longer say what its frame is
        spec = {"page_id": html.stem, **yaml.safe_load((html.parent.parent / "input_yamls" / f"{html.stem}.yaml").read_text(encoding="utf-8"))}
        pages.append(page_from(spec, html.read_text(encoding="utf-8"), fields[spec["page_type"]], scorer))
    return pages
