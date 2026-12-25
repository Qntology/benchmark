"""Does louis-vision put the values of a business document into its fields, also under labels it has never seen?

The world draws the documents and knows every value. ``draw`` makes the same documents with other labels, so the only
difference is the words. Values for fields a document does not have are counted as well: a remark at the foot of a
page is no company number.
"""
from __future__ import annotations

import contextlib
import importlib
import io
import json
import sys
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

# What the app writes beside the fields: the kind it found, and the date every document has.
BESIDE = {"doc_kind", "doc_date"}


def rows(file: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines() if line.strip()]


def other_labels(drafts: Path, turn: int) -> dict[str, dict[str, str]]:
    """field -> language -> the label of this turn. A field without a draft in every language keeps its own labels."""
    by_lang = {file.stem: json.loads(file.read_text(encoding="utf-8")) for file in sorted(drafts.glob("*.json"))}
    fields = set.intersection(*(set(name for name, labels in names.items() if labels) for names in by_lang.values())) if by_lang else set()
    return {field: {lang: names[field][turn % len(names[field])] for lang, names in by_lang.items()} for field in sorted(fields)}


@contextlib.contextmanager
def _world(repo: Path, labels: Mapping[str, Mapping[str, str]] | None) -> Iterator[Any]:
    """The generator of the documents, set to other labels and to formats every machine can write. Everything is put back."""
    folder = str(repo / "SyntheticData" / "relational")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    make, render = importlib.import_module("generate_relational"), importlib.import_module("render")
    lang = render.Lg
    before = render.SHIFT, render.FORMATS, lang.LABELS_SHIFT
    render.SHIFT = True
    render.FORMATS = {kind: tuple("docx" if ext == "pdf" else ext for ext in formats) for kind, formats in render.FORMATS.items()}
    if labels is not None:
        lang.LABELS_SHIFT = labels
    try:
        yield make
    finally:
        render.SHIFT, render.FORMATS, lang.LABELS_SHIFT = before


def draw(repo: Path, folder: Path, labels: Mapping[str, Mapping[str, str]] | None = None) -> int:
    """The documents of the development seed with other labels: ``labels``, or the set the project keeps for this. Returns their number."""
    with _world(repo, labels) as make, contextlib.redirect_stdout(io.StringIO()):
        make.generate(folder, "diag")
    plan = [{"ext": row["ext"], "id": row["doc_id"], "kind": "doc", "path": row["path"]} for row in rows(folder / "manifest.jsonl")]
    (folder / "plan.jsonl").write_text("".join(json.dumps(row) + "\n" for row in plan), encoding="utf-8")
    return len(plan)


def scorer(repo: Path) -> Callable[[Path, Path], Sequence[Mapping[str, Any]]]:
    folder = str(repo / "SyntheticData" / "relational")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    score = importlib.import_module("score_relational").score_extract

    def judged(world: Path, answers: Path) -> Sequence[Mapping[str, Any]]:
        with contextlib.redirect_stdout(io.StringIO()):
            return score(world, answers)
    return judged


def strays(records: Mapping[str, Mapping[str, Any]], answers: Sequence[Mapping[str, Any]]) -> list[tuple[str, str, str]]:
    """Document, field and value of everything the app says about fields the document does not have."""
    out = []
    for answer in answers:
        record = records.get(answer["id"])
        if record is None:
            continue
        has = {*record["fields"], *record["required"], *(record.get("links") or {}), *BESIDE}
        out += [(answer["id"], field, str(value)) for field, value in ((answer.get("facts") or {}).get("key_values") or {}).items() if field not in has]
    return out


def failed(world: Path, answers: Path, judged: Callable[[Path, Path], Sequence[Mapping[str, Any]]]) -> dict[str, list[str]]:
    """The names behind ``count``: documents of a wrong kind, needed fields that are wrong, documents that say more than they show."""
    found, records = {row["id"]: row for row in judged(world, answers)}, {row["doc_id"]: row for row in rows(world / "records.jsonl")}
    noisy = {doc for doc, _, _ in strays(records, rows(answers))}
    return {"kind": [doc for doc in records if not found.get(doc, {}).get("cls_ok")],
            "required": [f"{doc} {field}" for doc, row in found.items() for field, ok in row["required"].items() if not ok],
            "clean": [f"{doc} says more" if doc in noisy else f"{doc} unread" for doc in records if doc in noisy or doc not in found]}


def count(world: Path, answers: Path, judged: Callable[[Path, Path], Sequence[Mapping[str, Any]]]) -> dict[str, tuple[int, int]]:
    """Kind of the document, all fields, the ones that must be there, and one check per document: nothing else was said."""
    found, records = judged(world, answers), {row["doc_id"]: row for row in rows(world / "records.jsonl")}
    fields, needed = ([bool(ok) for row in found for ok in row[part].values()] for part in ("fields", "required"))
    noisy = {doc for doc, _, _ in strays(records, rows(answers))}
    return {"kind": (sum(bool(row["cls_ok"]) for row in found), len(records)), "fields": (sum(fields), len(fields)),
            "required": (sum(needed), len(needed)), "clean": (len(found) - len(noisy), len(records))}


def found_first(world: Path, answers: Path, part: str) -> list[tuple[str, bool]]:
    """Every question of a part of the world: does a document that answers it come first? A question nobody answered is a wrong one.
    ``diag`` is for development; the project keeps ``check`` aside, the same questions about other companies."""
    first = {row["id"]: next((hit["doc_id"] for hit in row.get("hits") or []), None) for row in rows(answers)}
    return [(row["id"], first.get(row["id"]) in row["relevant"]) for row in rows(world / "queries.jsonl") if row["split"] == part]


def lost(found: Sequence[Mapping[str, Any]]) -> Counter[str]:
    return Counter(f"{row['data_lang']} {field}" for row in found for field, ok in row["fields"].items() if not ok)
