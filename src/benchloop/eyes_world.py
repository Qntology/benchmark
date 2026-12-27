"""The world of eyes: does premium-discount's evaluator take the right answers of louis-vision and find the wrong ones?

The answers are the ones louis-vision gave about its 200 documents; the world that drew the documents knows what they print. Beside every right answer
stand answers that are wrong in a known way, and the same value written another way. So the evaluator is asked about eyes that see and about eyes that do not.
"""
from __future__ import annotations

import json
import random
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Asked:
    name: str       # what was done, the document and the field
    group: str      # the language
    field: str
    shown: str | None
    answer: str | None
    judged: str     # right, wrong, missed, invented


def as_text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return ", ".join(map(as_text, value)) if isinstance(value, list) else str(value)


def nearly(text: str, rng: random.Random) -> str:
    """One digit or letter of it is another one."""
    places = [at for at, sign in enumerate(text) if sign.isalnum()]
    at = rng.choice(places)
    others = "0123456789" if text[at].isdigit() else "가나다라마" if ord(text[at]) > 0x2E80 else "abcdefghkmnprstuvwxz"
    return text[:at] + rng.choice([sign for sign in others if sign != text[at].lower()]) + text[at + 1:]


def rewritten(value: Any, text: str) -> str | None:
    """The same value as another program would write it, if there is another way."""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) >= 1000:
        return f"{value:,.2f}"
    parts = text.split("-")
    if len(text) == 10 and [len(part) for part in parts] == [4, 2, 2] and text.replace("-", "").isdigit():
        return f"{parts[0]}년 {int(parts[1])}월 {int(parts[2])}일"
    return None


def asked(records: Iterable[Mapping[str, Any]], answers: Iterable[Mapping[str, Any]], agreed: Mapping[tuple[str, str], bool], seed: int = 20260501) -> list[Asked]:
    """``agreed``: document and field -> whether the scorer that louis-vision keeps beside its world calls the answer right."""
    rng, said, out = random.Random(seed), {row["id"]: (row.get("facts") or {}).get("key_values") or {} for row in answers}, []
    for record in records:
        doc, lang, given = record["doc_id"], record["data_lang"], said.get(record["doc_id"], {})
        shown = {field: as_text(value) for field, value in record["fields"].items()}
        for field, text in shown.items():
            answer = given.get(field)
            if not text:  # an empty list: the document prints nothing there
                out.append(Asked(f"given {doc} {field}", lang, field, None, answer, "invented" if answer else "right"))
                continue
            judged = "missed" if not answer else "right" if agreed[doc, field] else "wrong"
            out.append(Asked(f"given {doc} {field}", lang, field, text, answer, judged))
            if judged != "right":
                continue
            out.append(Asked(f"dropped {doc} {field}", lang, field, text, None, "missed"))
            if any(sign.isalnum() for sign in text) and not isinstance(record["fields"][field], bool):
                out.append(Asked(f"nearly {doc} {field}", lang, field, text, nearly(answer, rng), "wrong"))
            if other := sorted({value for name, value in shown.items() if name != field and value} - {text}):
                out.append(Asked(f"swapped {doc} {field}", lang, field, text, rng.choice(other), "wrong"))
            if again := rewritten(record["fields"][field], text):
                out.append(Asked(f"rewritten {doc} {field}", lang, field, text, again, "right"))
            out.append(Asked(f"made up {doc} {field}", lang, field, None, answer, "invented"))
    return out


def pairs(file: Path = Path(__file__).with_name("value_pairs.jsonl")) -> list[Asked]:
    """Two writings of a value in twelve languages, drafted by a helper model and read by hand: the same value, or nearly the same one."""
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    return [Asked(f"pair {'same' if row['same'] else 'near'} {row['lang']} {row['kind']} {at}", row["lang"], row["kind"], row["one"], row["other"], "right" if row["same"] else "wrong") for at, row in enumerate(rows)]


def ask(program: Path, rows: list[Asked], file: Path) -> list[str]:
    """The verdict of the evaluator for every row, in order."""
    file.write_text("".join(json.dumps({"case": row.name, "field": row.field, "group": row.group, "shown": row.shown, "answer": row.answer}, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    done = subprocess.run([str(program), "--suite", "answers", "--answers", str(file)], capture_output=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(done.stderr[-600:])
    print("THE EVALUATOR", done.stdout[:200], flush=True)  # its own words, for the log of the run
    said = json.loads(done.stdout)["judged"]
    if [one["case"] for one in said] != [row.name for row in rows]:
        raise RuntimeError("the evaluator did not answer every row in order")
    return [one["judged"] for one in said]
