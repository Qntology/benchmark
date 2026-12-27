"""The business documents of louis-vision's world: what a document shows, and what of it a reader hands on.

The generator of the world knows the label and the text it wrote into every document. So nothing has to be guessed
about units, months or short names: what the document shows either arrives or it does not.
"""
from __future__ import annotations

import base64
import importlib
import json
import quopri
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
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
    table: list[list[str]] | None = None  # the names of the columns and the rows, if the text has to keep them in their places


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


SHEET = "http://schemas.openxmlformats.org"
# What a sheet holds for a cell and what it shows. The number behind each name is the format of its style; 31 and 57 are dates of a Chinese, Japanese or
# Korean Excel, which writes only the number.
CELLS = {"number": 0, "date": 14, "clock": 20, "both": 22, "length": 46, "eastern": 31, "eastern too": 57}
# label, kind of cell, what the file holds, what the sheet shows. A date is kept as the number of days since 1900: "Date | 46270" says nothing to anybody.
BOOKS = {"invoice": [("Invoice No.", "text", "CI-GB-2609-622", "CI-GB-2609-622"), ("Date", "date", "46270", "2026-09-05"), ("Due date", "date", "46300", "2026-10-05"), ("Quantity", "number", "46270", "46270"),
                     ("发票日期", "eastern", "46271", "2026-09-06"), ("発行日", "eastern too", "46272", "2026-09-07"), ("Customer order", "date", "20260905", "20260905")],
         "consegna": [("Data", "date", "46280", "2026-09-15"), ("Ritiro", "both", "46281.604166666664", "2026-09-16 14:30"), ("Apertura", "clock", "0.3541666666666667", "08:30"), ("Ore di guida", "length", "1.5208333333333333", "36:30"),
                      ("Mezzanotte", "both", "46281.99999999994", "2026-09-17"), ("Peso", "number", "860.5", "860.5")]}
# Rows of goods. An empty cell keeps its place: left out, the supplier stood under the order number.
GOODS = [["Invoice", "PO no", "Supplier", "Quantity", "Total"], ["INV-1", "", "Rossi Srl", "40", "500"], ["INV-2", "PO-7", "Oak Ltd.", "12", "90"]]
SIZES = [["SKU", "Price", "Stock", "Sizes"], ["1001", "19.90", "12", "S;M;L;XL"], ["1002", "24.90", "7", "S;M;L;XL"]]  # with commas between the cells
LETTER = [("Buyer", "Johnson & Johnson, R&D"), ("Shipper", "Oak Ltd. 1 Dock Rd"), ("Pressure", "< 4 bar")]  # a soft line break before the street
ORDERED = [["Description", "Quantity", "Amount"], ["Mug, white Art. 4711", "40", "100.00"], ["Plate", "12", "90.00"]]  # and one inside the first cell of the goods


def _packed(file: Path, parts: Mapping[str, str]) -> Path:
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as out:
        for name, text in parts.items():
            out.writestr(name, text)
    return file


def _book(file: Path, rows: list[list[tuple[str, str]]], sheet: str = 'name="Sheet1"') -> Path:
    """A workbook as every office program writes it. A cell is its kind and what it holds."""
    kinds = list(CELLS)

    def cell(at: str, kind: str, held: str) -> str:
        return f'<c r="{at}" t="inlineStr"><is><t>{escape(held)}</t></is></c>' if kind == "text" else f'<c r="{at}" s="{kinds.index(kind)}"><v>{held}</v></c>'

    lines = "".join(f'<row r="{r}">{"".join(cell(f"{chr(65 + c)}{r}", kind, held) for c, (kind, held) in enumerate(row) if held)}</row>' for r, row in enumerate(rows, 1))
    main, links, types = (f'xmlns="{SHEET}/{part}"' for part in ("spreadsheetml/2006/main", "package/2006/relationships", "package/2006/content-types"))
    relation, styles = f"{SHEET}/officeDocument/2006/relationships", "".join(f'<xf numFmtId="{number}"/>' for number in CELLS.values())
    return _packed(file, {
        "[Content_Types].xml": f'<Types {types}><Default Extension="xml" ContentType="application/xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                               '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/></Types>',
        "_rels/.rels": f'<Relationships {links}><Relationship Id="r1" Type="{relation}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook {main} xmlns:r="{relation}"><sheets><sheet {sheet} sheetId="1" r:id="r1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships {links}><Relationship Id="r1" Type="{relation}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="r2" Type="{relation}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": f'<styleSheet {main}><cellXfs count="{len(CELLS)}">{styles}</cellXfs></styleSheet>',
        "xl/worksheets/sheet1.xml": f"<worksheet {main}><sheetData>{lines}</sheetData></worksheet>"})


# A record as shops lay it out, saved from a browser. Only headings, paragraphs and tables of such a file were read (2026-12-27).
SAVED = [("Order number", "20260617-300284"), ("Buyer", "Jana Dvořáková"), ("Total", "33,41 €"), ("주문 상태", "배송 준비 중"), ("Carrier", "Pinewood Express"), ("Memo", "Leave it at the door, please")]


def saved_pages(folder: Path) -> list[Document]:
    """The same record as a list of labels, as boxes and as a list, and the first of them packed in the two ways in which browsers save a page as one file."""
    shapes = {"labels": "<dl>" + "".join(f"<dt>{label}</dt><dd>{escape(shown)}</dd>" for label, shown in SAVED) + "</dl>",
              "boxes": "".join(f"<div class='row'><div><span>{label}:</span> <b>{escape(shown)}</b></div></div>" for label, shown in SAVED),
              "items": "<ul>" + "".join(f"<li>{label}: {escape(shown)}</li>" for label, shown in SAVED) + "</ul>"}
    pages = {name: f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Order</title></head><body><h1>Order</h1>{body}</body></html>" for name, body in shapes.items()}
    out = []
    for name, page in pages.items():
        (folder / f"{name}.html").write_text(page, encoding="utf-8", newline="")
        out.append(Document(f"saved-{name}", "saved page", folder / f"{name}.html", SAVED))
    for way, packed in {"quoted-printable": quopri.encodestring(pages["labels"].encode()), "base64": base64.encodebytes(pages["labels"].encode())}.items():
        head = f'From: <Saved by Blink>\r\nMIME-Version: 1.0\r\nContent-Type: multipart/related;\r\n\ttype="text/html";\r\n\tboundary="----Page--1"\r\n\r\n\r\n------Page--1\r\nContent-Type: text/html\r\nContent-Transfer-Encoding: {way}\r\n\r\n'
        (folder / f"{way}.mhtml").write_bytes(head.encode() + packed.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n") + b"\r\n------Page--1--\r\n")
        out.append(Document(f"saved-{way}", "saved page in one file", folder / f"{way}.mhtml", SAVED))
    return out


def little_files(folder: Path) -> list[Document]:
    """What the 200 documents of the world do not have: cells that hold a date as a number, goods with an empty cell, a CSV file of a country with decimal
    commas, and signs and line breaks inside Word and Hangul texts."""
    out = [Document(f"book-{name}", "dates in cells", _book(folder / f"{name}.xlsx", [[("text", label), (kind, held)] for label, kind, held, _ in rows]), [(label, shown) for label, _, _, shown in rows])
           for name, rows in BOOKS.items()]
    out.append(Document("goods", "goods in a sheet", _book(folder / "goods.xlsx", [[("number" if text.isdigit() else "text", text) for text in row] for row in GOODS]), _under_names(GOODS), GOODS))
    table = folder / "consegna.csv"
    table.write_text("Data:;15/09/2026;Totale:;1.234,56\nArticolo:;HP-4100;Peso:;860,5\n", encoding="utf-8")
    out.append(Document("consegna", "csv with semicolons", table, [("Data", "15/09/2026"), ("Totale", "1.234,56"), ("Articolo", "HP-4100"), ("Peso", "860,5")]))
    sizes = folder / "sizes.csv"
    sizes.write_text("".join(",".join(row) + "\n" for row in SIZES), encoding="utf-8")
    out.append(Document("sizes", "csv with commas", sizes, _under_names(SIZES), SIZES))
    word, hangul = f"{SHEET}/wordprocessingml/2006/main", "http://www.hancom.co.kr/hwpml/2011"
    soft = {"docx": "</w:t><w:br/><w:t>", "hwpx": "<hp:lineBreak/>"}

    def text(kind: str, line: str) -> str:
        line = escape(line).replace("Ltd. 1", f"Ltd.{soft[kind]}1").replace("white Art", f"white{soft[kind]}Art")
        return f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" if kind == "docx" else f"<hp:p><hp:run><hp:t>{line}</hp:t></hp:run></hp:p>"

    def table(kind: str) -> str:
        if kind == "docx":
            return "<w:tbl>" + "".join("<w:tr>" + "".join(f"<w:tc>{text(kind, cell)}</w:tc>" for cell in row) + "</w:tr>" for row in ORDERED) + "</w:tbl>"
        cells = [f'<hp:tc><hp:cellAddr colAddr="{c}" rowAddr="{r}"/><hp:cellSpan colSpan="1" rowSpan="1"/>{text(kind, cell)}</hp:tc>' for r, row in enumerate(ORDERED) for c, cell in enumerate(row)]
        rows = "".join(f"<hp:tr>{''.join(cells[at:at + len(ORDERED[0])])}</hp:tr>" for at in range(0, len(cells), len(ORDERED[0])))
        return f'<hp:p><hp:run><hp:tbl rowCnt="{len(ORDERED)}" colCnt="{len(ORDERED[0])}">{rows}</hp:tbl></hp:run></hp:p>'

    said = {kind: "".join(text(kind, f"{label}: {shown}") for label, shown in LETTER) + table(kind) for kind in soft}
    parts = {"docx": {"word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="{word}"><w:body>{said["docx"]}</w:body></w:document>'},
             "hwpx": {"mimetype": "application/hwp+zip", "Contents/section0.xml": f'<?xml version="1.0" encoding="UTF-8"?><hs:sec xmlns:hs="{hangul}/section" xmlns:hp="{hangul}/paragraph">{said["hwpx"]}</hs:sec>'}}
    for kind, files in parts.items():
        letter = _packed(folder / f"letter.{kind}", files)
        out += [Document(f"letter-{kind}", f"signs in {kind}", letter, LETTER), Document(f"goods-{kind}", f"goods in {kind}", letter, _under_names(ORDERED), ORDERED)]
    return out + saved_pages(folder)


def _under_names(table: list[list[str]]) -> list[tuple[str, str]]:
    return [(f"{name} of {row[0]}", text) for row in table[1:] for name, text in zip(table[0], row) if text]


# Lines of a paper, and whether they stay when it is cleaned. "Data:" is how Italian and Portuguese papers begin the line with the date. What a browser
# would open goes, however it is written: it drops tabs, and a renderer resolves &#47; and \\/.
LINES = [("Data: 15/09/2026", True), ("Data:16/09/2026", True), ("Luogo e data: Milano, 17/09/2026", True), ("Local e data: Lisboa/Porto, 18/09/2026", True), ("Data: gg/mm/aaaa, firma", True), ("Metadata: none", True),
         ("Valuta: EUR", True), ("Accepted data: image/png, image/jpeg", True), ("Sensor data:", True), ("23.79", True), ("SN-4711-A", True), ("SN-4711-B", True), ("open data:text/html,hi", False), ("DATA:image/png;base64,AAAA", False), ("data: text/html;base64,PHM+", False), ("data:;base64,BBBB", False),
         ("javascript:alert(1)", False), ("https://tracker.example/beacon", False), ("data:text&#47;html,one", False), ("data:text\\/html;base64,CCCC", False), ("data:binary/octet-stream;base64,TVqQ", False)]
HIDDEN = "Our cost 70 EUR"


def to_clean(folder: Path) -> list[Document]:
    """One page whose lines have to stay or to go when hidden and dangerous parts are taken out, and a workbook whose only sheet is hidden."""
    page = folder / "lines.html"
    page.write_text("<!DOCTYPE html><html><head><meta charset=utf-8></head><body>" + "".join(f"<p>{escape(line)}</p>" for line, _ in LINES) + "</body></html>", encoding="utf-8")
    return [Document("lines", "html", page, []), Document("hidden", "xlsx", _book(folder / "hidden.xlsx", [[("text", HIDDEN)]], 'name="P&amp;L" state="hidden"'), [])]


def cleaned(answers: list[Mapping[str, Any]]) -> dict[str, bool]:
    """For every line of that page: did it stay, or go, as it should? A page that was not read has nothing right."""
    text, hidden = (fold(answer.get("text") or "") for answer in answers)
    return {**{line: bool(text) and (fold(line) in text) == stays for line, stays in LINES}, f"hidden sheet P&L: {HIDDEN}": bool(text) and fold(HIDDEN) not in hidden}


def ask(program: Path, documents: Iterable[Document]) -> list[dict[str, Any]]:
    """The program prints one JSON line for each file: its ``text``, and ``pairs`` of ``label`` and ``value``."""
    with tempfile.TemporaryDirectory() as folder:
        files = Path(folder) / "files.txt"
        files.write_text("".join(f"{document.path.as_posix()}\n" for document in documents), encoding="utf-8")
        run = subprocess.run([str(program), str(files)], capture_output=True, encoding="utf-8", check=True)
    return [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]  # the readers of the app also say what they do


def follow(document: Document, answer: Mapping[str, Any]) -> dict[str, dict[str, bool]]:
    """For every row of the document: is its text there, and does it arrive as a pair with its own label?"""
    text = fold(answer.get("text") or "")
    if document.table:
        lines = [[fold(cell) for cell in line.split(" | ")] for line in str(answer.get("text") or "").split("\n")]
        names = [fold(name) for name in document.table[0]]
        below = lines[lines.index(names) + 1:] if names in lines else []
        stands = {f"{name} of {row[0]}": at < len(below) and place < len(below[at]) and below[at][place] == fold(row[place])
                  for at, row in enumerate(document.table[1:]) for place, name in enumerate(document.table[0]) if row[place]}
        return {"read": {label: fold(shown) in text for label, shown in document.rows}, "pair": stands}
    pairs = [(fold(pair["label"]).rstrip(":："), {fold(pair["value"]), fold(pair.get("all") or "")}) for pair in answer.get("pairs") or []]
    return {"read": {label: fold(shown) in text for label, shown in document.rows},
            "pair": {label: any(name == fold(label) and fold(shown) in values for name, values in pairs) for label, shown in document.rows}}
