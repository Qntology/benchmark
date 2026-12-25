"""The business documents of louis-vision's world: what a document shows, and what of it a reader hands on.

The generator of the world knows the label and the text it wrote into every document. So nothing has to be guessed
about units, months or short names: what the document shows either arrives or it does not.
"""
from __future__ import annotations

import importlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from html import escape
from pathlib import Path
from typing import Any


@dataclass
class Document:
    name: str
    format: str
    path: Path
    rows: list[tuple[str, str]]  # label and text as they stand in the document


WIDE = "\u3000-\u30ff\u3400-\u9fff\uac00-\ud7af\uff00-\uffef"  # scripts that break a line anywhere, without a space


def fold(text: Any) -> str:
    """What was read, apart from line breaks, the bars of a line format and commas between thousands.

    A space inside a number or a word stays: ``USD 1 ,2 6 4`` is not what the document says.
    """
    one = re.sub(r"[\s|]+", " ", str(text)).strip().casefold()
    one = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", one)
    return re.sub(rf"(?<=[{WIDE}]) | (?=[{WIDE}])", "", one)


def tag_words(tag: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tag)


def load(repo: Path) -> list[Document]:
    """The documents of the development seed. The sealed seed is not touched."""
    folder = repo / "SyntheticData" / "relational"
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    make, render, world = (importlib.import_module(name) for name in ("generate_relational", "render", "world"))
    files = {row["doc_id"]: row for row in map(json.loads, (repo / "SyntheticData/diag/records.jsonl").read_text(encoding="utf-8").splitlines())}
    out = []
    for company in make.Lg.COMPANIES:
        for record in world.build_world(company, make.SEEDS["diag"])["docs"]:
            file = files[record["doc_id"]]
            if file["format"] == "xml":
                rows = [(tag_words(render.XML_TAG.get(name, "".join(part.capitalize() for part in name.split("_")))), str(value).lower() if isinstance(value, bool) else str(value))
                        for name in render.FIELDS[record["doc_type"]] if (value := render.canonical(record, name)) is not None]
            else:
                rows = [(label, text) for label, text, _ in render.content(record, company, render.variant(record["doc_id"]), "thousands" in file["layout"])[2]]
            shown = [(label, text) for label, text in rows if text.strip()]  # an empty cell shows nothing that could be read
            out.append(Document(record["doc_id"], file["format"], repo / "SyntheticData/diag" / file["path"], shown))
    return out


LAYOUTS = ("form", "two pairs in a line", "grid")
STYLE = ('body{font-family:"Malgun Gothic","Yu Gothic",Arial;font-size:11pt;margin:30px}table{border-collapse:collapse;width:100%}'
         'td,th{border:1px solid #888;padding:5px 9px;text-align:left}.k{background:#eee;width:28%}')


def page_of(document: Document, layout: str) -> str:
    """The rows of a document as a ruled table, the way offices lay out their forms."""
    names, texts = ([f"<td class=k>{escape(label)}</td>" for label, _ in document.rows], [f"<td>{escape(text)}</td>" for _, text in document.rows])
    if layout == "grid":
        lines = ["".join(name.replace("td class=k", "th").replace("/td", "/th") for name in names), "".join(texts)]
    else:
        width = 2 if layout == LAYOUTS[1] else 1
        lines = ["".join(name + text for name, text in zip(names[n:n + width], texts[n:n + width])) for n in range(0, len(names), width)]
    table = "".join(f"<tr>{line}</tr>" for line in lines)
    return (f"<!DOCTYPE html><html><head><meta charset=utf-8><style>{STYLE}</style></head><body><h1>{escape(document.name)}</h1>"
            f"<p>This paper was printed from a browser.</p><table>{table}</table><p>Page 1 of 1</p></body></html>")


def printed(documents: list[Document], folder: Path) -> list[Document]:
    """Every fifth document as a browser prints it to PDF. Files that are there already are kept."""
    browser = shutil.which("msedge") or shutil.which("chromium") or "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for n, document in enumerate(documents[::5]):
        layout, page, pdf = LAYOUTS[n % 3], folder / f"{document.name}.html", folder / f"{document.name}.pdf"
        if not pdf.is_file():
            page.write_text(page_of(document, layout), encoding="utf-8")
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
                subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions", "--no-pdf-header-footer", "--proxy-server=127.0.0.1:9",
                                f"--user-data-dir={profile}", f"--print-to-pdf={pdf}", page.as_uri()], capture_output=True, check=True, timeout=60)
        out.append(Document(document.name, layout, pdf, document.rows))
    return out


def ask(program: Path, documents: Iterable[Document]) -> list[dict[str, Any]]:
    """The program prints one JSON line for each file: its ``text``, and ``pairs`` of ``label`` and ``value``."""
    with tempfile.TemporaryDirectory() as folder:
        files = Path(folder) / "files.txt"
        files.write_text("".join(f"{document.path.as_posix()}\n" for document in documents), encoding="utf-8")
        run = subprocess.run([str(program), str(files)], capture_output=True, encoding="utf-8", check=True)
    return [json.loads(line) for line in run.stdout.splitlines()]


def follow(document: Document, answer: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """For every row of the document: is its text there, and does it arrive as a pair with its own label?"""
    text = fold(answer.get("text") or "")
    pairs = [(fold(pair["label"]).rstrip(":："), {fold(pair["value"]), fold(pair.get("all") or "")}) for pair in answer.get("pairs") or []]
    return {"read": {label: fold(shown) in text for label, shown in document.rows},
            "pair": {label: any(name == fold(label) and fold(shown) in values for name, values in pairs) for label, shown in document.rows}}
