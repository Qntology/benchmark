"""Did the app cut a list into its records? One row for every record, and no row that is none.

The generator knows what every record of a list shows. The app says in its log what its rows hold (``[LIST ROWS]``).
An app from before that line names only the CSS selector of its rows; for those the page is cut here the same way.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping, Sequence
from html.parser import HTMLParser
from typing import Any

from .office_documents import fold

ROWS = re.compile(r"\[LIST ROWS\] \d+건 \| (\[.*\])")
SELECTOR = re.compile(r"Target Selector configured as: '([^']*)'")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
STEP = re.compile(r"([a-z0-9]*)((?:[.#][\w-]+)*)", re.I)
# The part of a record's other values that has to stand in its row.
WHOLE = 0.5


class _Node:
    def __init__(self, tag: str, attrs: Mapping[str, str | None], parent: "_Node | None"):
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.inside: list[_Node | str] = []

    def text(self) -> str:
        return " ".join(part if isinstance(part, str) else part.text() for part in self.inside)

    def all(self) -> Iterable["_Node"]:
        for part in self.inside:
            if isinstance(part, _Node):
                yield part
                yield from part.all()


class _Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root = self.at = _Node("", {}, None)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = _Node(tag, dict(attrs), self.at)
        self.at.inside.append(node)
        if tag not in VOID:
            self.at = node

    def handle_endtag(self, tag: str) -> None:
        node: _Node | None = self.at
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self.at = node.parent

    def handle_data(self, data: str) -> None:
        if data.strip() and self.at.tag not in ("script", "style"):
            self.at.inside.append(data)


def _fits(node: _Node, step: str) -> bool:
    found = STEP.fullmatch(step)
    if not found:
        raise ValueError(f"this selector is not understood: {step}")
    marks = re.findall(r"[.#][\w-]+", found.group(2))
    classes = (node.attrs.get("class") or "").split()
    return (not found.group(1) or node.tag == found.group(1).lower()) and all(mark[1:] in classes if mark[0] == "." else node.attrs.get("id") == mark[1:] for mark in marks)


def _selected(node: _Node, steps: Sequence[str]) -> bool:
    if not _fits(node, steps[-1]):
        return False
    above, left = node.parent, list(steps[:-1])
    while above is not None and left:
        if above.tag and _fits(above, left[-1]):
            left.pop()
        above = above.parent
    return not left


def cut(html: str, selector: str) -> list[str]:
    """The rows a selector finds; a cell that spans rows ties the next ones to its own."""
    tree = _Tree()
    tree.feed(html)
    ways = [way.split() for way in selector.replace(">", " ").split(",") if way.strip()]
    rows: list[str] = []
    more = 0
    for node in tree.root.all():
        if not any(_selected(node, way) for way in ways):
            continue
        if more:
            rows[-1] += " " + node.text()
            more -= 1
            continue
        rows.append(node.text())
        more = max([int(cell.attrs.get("rowspan") or 1) for cell in node.all() if cell.tag in ("td", "th")], default=1) - 1
    return rows


def rows_in(log: str, html: str) -> list[str]:
    if found := ROWS.search(log):
        return [str(row) for row in json.loads(found.group(1))]
    found = SELECTOR.search(log)
    return cut(html, found.group(1)) if found and found.group(1) else []


def judge(records: Mapping[str, Sequence[str]], rows: Sequence[str]) -> dict[str, Any]:
    """``records`` gives the number of a record everything its row shows. ``strays`` are rows with no record, or a second row of one."""
    def spoken(number: str, text: str) -> bool:  # folding takes the space between a number and a Chinese or Korean word
        return re.search(rf"(?<![a-z0-9]){re.escape(fold(number))}(?![a-z0-9])", text) is not None

    folded = [fold(row) for row in rows]
    owners = [[number for number in records if spoken(number, row)] for row in folded]
    right = {}
    for number, shows in records.items():
        mine = [row for row, who in zip(folded, owners, strict=True) if who == [number]]
        others = [fold(text) for text in shows if fold(text) and fold(text) != fold(number)]
        right[number] = len(mine) == 1 and sum(text in mine[0] for text in others) >= WHOLE * len(others)
    return {"right": right, "strays": sum(not who for who in owners)}
