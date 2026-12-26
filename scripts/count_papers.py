#!/usr/bin/env python3
"""Count what logis-center reads from the trade papers its own data set holds in eleven languages besides English.

    python SyntheticData/eval/make_plan.py trading --split ml --out PLAN.jsonl        # in logis-center
    python scripts/count_papers.py RESULTS.jsonl
    python scripts/count_papers.py --little FOLDER --plan PLAN.jsonl                  # writes seventeen small papers with shapes that no drawn one has,
    python scripts/count_papers.py RESULTS.jsonl --little FOLDER                      # and counts what was read from them

What is printed on a paper is known by the program that drew it, and the project's own ``same_value`` says when two values are one. The
papers of ``one_world.py`` are in four languages that were looked at while the reader was repaired; these are for seeing whether a repair
holds for a language nobody looked at.

Two things are counted: whether every printed value stands at its own field (``FIELDS``), and whether every field holds only what the paper prints for it
or for a field that may say the same (``ALSO``: a port may stand as the place of delivery, but it is lost if the port is empty). Both have as many checks
for one program as for another.
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import sys
from collections import Counter
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any, NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import little_papers, project_profile  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

Same = Callable[[Any, Any], bool]
STAGES = {"유형 정하기": "papers were taken for the form they are", "필드에 배정": "values printed on the papers stand at their own field in the saved record",
          "모델로 채우기": "fields hold only what the paper prints for them; what a paper does not say stays empty"}
# What the app writes for itself: its numbers, ties and texts, and what follows from another field (a vessel goes by sea, a heading is a role)
ITS_OWN = re.compile(r"^(id|index|type|mode|no|ref|from|to|cc|bcc|digest|ledger|embed|text|masked_text|status|doc_type|transport_mode|party_role|tags|items|goods|order|tracking|event|coupon"
                     r"|canonical_relay_key|account_ledger|rel_.*|.*_ref|.*_at|.*_insight)$")
ELSEWHERE = "anything else"  # a field the app's own list does not name

# The papers' name of a value -> the app's fields that are its own; it has to stand in one of them. A name that is not here stops the count: a value nobody
# asks for can be lost, and nobody would see it.
FIELDS = {
    **dict.fromkeys(("bl_number", "policy_number", "certificate_number", "invoice_number", "packing_list_number", "po_number"), {"doc_number"}),
    "exchange_rate": {"exchange_rate"}, "delivery_date": {"expected_delivery_date"}, "delivery_note_number": {"reference_pod", "reference_do", "reference_number"},
    "issue_date": {"issue_date"}, "effective_date": {"effective_date"}, "related_invoice_number": {"reference_invoice"}, "related_po_number": {"reference_po"}, "reference_po_number": {"reference_po"},
    "related_lc_number": {"reference_lc"}, "related_bl_number": {"reference_bl"}, "freight_term": {"freight_payment_term", "freight_term"}, "currency": {"currency"}, "incoterms": {"incoterms"},
    "vessel_flight": {"vessel"}, "port_of_loading": {"pol"}, "port_of_discharge": {"pod"}, "place_of_receipt": {"place_receipt"}, "place_of_delivery": {"place_delivery"},
    "container_number": {"container_number"}, "seal_number": {"seal_number"}, "marks_and_numbers": {"marks_numbers"}, "mark_and_numbers": {"marks_numbers"},
    "number_of_packages": {"package_count", "item_package_count"}, "packages": {"item_package_count"}, "package_type": {"item_package_type"}, "total_packages": {"package_count"},
    "description": {"description"}, "description_of_goods": {"description"}, "item_code": {"item_code"}, "hs_code": {"hs_code"}, "quantity": {"quantity"}, "unit": {"unit"}, "total_quantity": {"total_quantity"},
    "gross_weight_kg": {"weight_gross", "item_gross_weight"}, "net_weight_kg": {"item_net_weight"}, "total_gross_weight_kg": {"weight_gross"}, "total_net_weight_kg": {"weight_net"},
    "measurement_cbm": {"volume", "item_volume"}, "total_measurement_cbm": {"volume"}, "origin_criterion": {"origin_criterion"},
    "sum_insured": {"insured_amount"}, "premium_amount": {"premium"}, "valuation_basis": {"valuation_basis"}, "coverage_conditions": {"coverage_condition"}, "claims_payable_at": {"claims_payable_at"},
    "total_tax": {"amount_tax"}, "due_date": {"due_date"}, "payment_terms": {"payment_terms"}, "signatory": {"signatory_name"}, "flight": {"vessel", "flight_number", "voyage_number", "means_of_conveyance"},
    "unit_price": {"unit_price"}, "total_amount": {"total_price"}, "total_items_amount": {"amount_subtotal"}, "freight_charge": {"freight_amount"}, "insurance": {"insurance_amount"}, "grand_total_amount": {"amount"},
}
# What else may hold it, besides its own field and not instead of it. Asked for in any of them, a ship that was left out of all 55 papers was missed in nine.
ALSO = {
    "vessel_flight": {"means_of_conveyance", "voyage_number", "flight_number"}, "port_of_loading": {"place_receipt", "country_of_export"}, "port_of_discharge": {"place_delivery", "country_of_destination"},
    "package_type": {"package_unit"}, "gross_weight_kg": {"container_gross_weight"}, "measurement_cbm": {"container_measurement"}, "origin_criterion": {"country_of_manufacture"},
    "sum_insured": {"amount"}, "premium_amount": {"insurance_amount", "amount"}, "total_items_amount": {"amount"}, "grand_total_amount": {"amount_subtotal"},
    "freight_charge": {"freight_charge"}, "insurance": {"insurance"},  # an invoice has these two in two fields of the app
}
WORD = {"number_of_packages": {"package_unit", "item_package_type"}, "quantity": {"unit"}}  # the word behind a number: "16 Paletten"
OF_A_LINE = {"weight_gross", "weight_net", "volume", "package_count", "package_unit"}  # fields of the whole paper; the values of one line among several stand in none of them
# The two sides of a trade have fields of their own. Everybody else is a row of the other parties, under the role that is printed; insurer and insured may be
# kept as the two sides as well.
PARTIES = {**dict.fromkeys(("shipper", "exporter", "shipper_exporter"), "sender_"), **dict.fromkeys(("consignee", "importer_consignee"), "recipient_"), "notify_party": "notify_party_"}
AS_A_SIDE = {"insurer": "sender_", "insured": "recipient_"}
OF_A_PARTY = {"name": "name", "address": "address", "contact_number": "contact", "tax_id": "tax_number"}
SIDES = {f"{side}_{of}" for side in ("sender", "recipient") for of in ("name", "address", "tax_number")} | {"notify_party_name"}
NO_VALUE = {"document_type", "document_code", "language", "document_title", "statement"}  # what the paper is, and a sentence every certificate has
TITLE = {"origin_certificate_type"}  # the title of the paper may stand here
# The app asks for some values as a code. A code is right if the paper prints that thing in its own words.
CODES = {"CTN": "ctn|carton|karton|cart[oó]n|caja|caixa|scatol|doz|kr[aá]bic|كرتون|箱|カートン|상자|박스", "PLT": "plt|pallet|palet|pal[eé]|منصة|طبلية|托|パレット|팔레트|파렛트",
         "PKG": "pkg|package|packst|colis|bulto|volume|coll[io]|bal[íi]k|طرد|件|個|포", "Freight Prepaid": "prepaid|vorausbezahlt|bezahlt|pagado en origen|pr[ée]pay|pay[ée] |pago|předplac|prepagat|vooruitbetaald|مسبق|预付|元払|前払|선지급|선불",
         "Freight Collect": "collect|bestimmungsort|en destino|à destination|no destino|v m[íi]st[ěe] ur[čc]en[íi]|a destin|bestemming|عند الوصول|到付|着払|후불|도착"}


class Printed(NamedTuple):
    """One value on a paper: how the paper calls it, the line of goods it belongs to, the fields that are its own, those that may hold it too, and whose it is."""
    name: str
    line: int | None
    value: Any
    fields: set[str]
    also: set[str] = frozenset()
    who: str = ""


def printed(raw: Mapping[str, Any]) -> list[Printed]:
    out: list[Printed] = []

    def add(name: str, line: int | None, value: Any, fields: set[str], also: set[str] = frozenset(), who: str = "") -> None:
        if value not in (None, "") and value != 0:  # "freight 0.00" says that there is none
            out.append(Printed(name if line is None else f"{name} of line {line + 1}", line, value, fields, also, who))

    for section, node in raw.items():
        if section in NO_VALUE:
            continue
        if section == "parties":
            for who, said in node.items():
                for what, value in said.items():
                    of = OF_A_PARTY[what]
                    row, side = f"party_{of}", (PARTIES.get(who) or AS_A_SIDE.get(who, "")) + of
                    # The app has no field for the telephone of a side, nor for the address of the notified party: they stand in a row of the other parties
                    own = {side} if side in SIDES and who in PARTIES else {row, side} if side in SIDES else {row}
                    add(f"{who} {what}", None, value, own, {row, side} - own, who)
            continue
        for line, row in enumerate(node) if isinstance(node, list) else [(None, node)]:
            for name, value in row.items():
                if name in NO_VALUE:
                    continue
                also = ALSO.get(name, set()) - {"place_receipt" if "place_of_receipt" in row else "", "place_delivery" if "place_of_delivery" in row else ""}
                if name in WORD and (word := " ".join(re.findall(r"[^\W\d_]+", str(value)))):
                    add(f"{name} word", line, word, WORD[name])
                    value = re.sub(r"[^\W\d_]+\.?", "", str(value)).strip()
                    value = max(numbers(value), default=value)
                add(name, line, value, FIELDS[name], also)
    return out


def values(node: Any, field: str) -> Iterator[Any]:
    """Every value that stands under this name anywhere in a record."""
    for key, value in (node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()):
        if key == field and not isinstance(value, (dict, list)):
            yield value
        else:
            yield from values(value, field)


def leaves(node: Any, name: str = "") -> Iterator[tuple[str, Any]]:
    """Every value of a record with the name of its field, without what the app writes for itself."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from () if ITS_OWN.match(key) else leaves(value, key)
    elif isinstance(node, list):
        for value in node:
            yield from leaves(value, name)
    elif node not in (None, "", False) and node != 0:
        yield name, node


def numbers(text: Any) -> set[float]:
    """The numbers in a text, however a country writes them: 1.234,5 and 1,234.5 and 1 234,5. Of two signs the last one is the decimal
    point; 3.730,5 is not 3.7305. One sign before three digits can be either ("1.234")."""
    out = set()
    for found in re.findall(r"\d[\d.,'\s\u00a0\u202f]*", str(text)):
        run = re.sub(r"['\s\u00a0\u202f]", "", found).strip(".,")
        point = max(".,", key=run.rfind)
        whole, _, rest = run.rpartition(point) if point in run else (run, "", "")
        plain = re.sub(r"[.,]", "", run)
        alone = len(re.findall(r"[.,]", run)) == 1
        if rest and (alone or run.count(point) == 1):
            out.add(float(f"{re.sub(r'[.,]', '', whole)}.{rest}"))
        if not rest or run.count(point) > 1 or alone and len(rest) == 3:
            out.add(float(plain))
    return out


def _words(text: Any) -> list[str]:
    return re.findall(r"[^\W\d_]+|\d+", str(text).casefold())


def _letters(text: Any) -> str:
    return re.sub(r"[\W_]", "", str(text)).casefold()


def is_one(told: Any, saved: Any, same_value: Same) -> bool:
    """Whether a saved value is the printed one: the same, or the app's code for it. ``same_value`` looks at letters and digits only, so a sign that the paper
    does not print in front of it (": Oak Ltd.") is seen here."""
    if isinstance(told, (int, float)) and isinstance(saved, (int, float)):
        return abs(told - saved) < 0.005
    code, begins = CODES.get(str(saved)), str(saved).strip()[:1]
    return same_value(told, saved) and (begins.isalnum() or str(told).strip()[:1] == begins) or bool(code and re.search(code, str(told), re.IGNORECASE))


def belongs(field: str, value: Any, paper: list[Printed], title: Any, known: set[str], same_value: Same) -> bool:
    """Whether the paper prints this value for this field: whole, as a part of a printed text ("Paletten" of "16 Paletten", the country of an address), or as
    several printed texts one after the other. Letters that only run together somewhere are no print: "EUR" stands in "Tanneurs"."""
    if field.startswith("reference_") and str(value) in known:  # one paper is tied to another, also by a number it does not print
        return True
    texts = [one.value for one in paper if field in one.fields | one.also] + ([title] if field in TITLE else [])
    if side := {"country_of_export": "sender_address", "country_of_manufacture": "sender_address", "country_of_destination": "recipient_address"}.get(field):
        texts += [one.value for one in paper if side in one.fields]
    if any(is_one(one, value, same_value) for one in texts):
        return True
    if isinstance(value, (int, float)):
        return any(abs(value - number) < 0.005 for one in texts for number in numbers(one))
    words, letters = _words(value), _letters(value)
    if not letters:
        return False
    if any(words == held[at:at + len(words)] for held in map(_words, texts) for at in range(len(held) - len(words) + 1)):
        return True
    if re.search(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]", str(value)) and any(letters in _letters(one) for one in texts):
        return True  # written without spaces
    for one in sorted({_letters(one) for one in texts if len(_letters(one)) > 1}, key=len, reverse=True):
        letters = letters.replace(one, "", 1)
    return not letters


def rows_of(lines: dict[int, list[Printed]], rows: list[dict[str, Any]], same_value: Same) -> dict[int, dict[str, Any]]:
    """Which saved row is which printed line: the pairs with the most values in common, every row once. What names the goods says more than a number, as
    by a weight alone the row that was given the wrong one would be the right one. A line nobody saved has no row."""
    weight = lambda one: 10 if one.fields & {"description", "item_code", "hs_code"} else 1  # noqa: E731
    alike = {(line, at): sum(weight(one) for one in told if any(is_one(one.value, found, same_value) for field in one.fields for found in values(row, field))) for line, told in lines.items() for at, row in enumerate(rows)}
    out: dict[int, dict[str, Any]] = {}
    taken: set[int] = set()
    for (line, at), common in sorted(alike.items(), key=lambda pair: (-pair[1], abs(pair[0][0] - pair[0][1]))):
        if common and line not in out and at not in taken:
            out[line] = rows[at]
            taken.add(at)
    return out


def _of(one: Printed) -> str:
    return re.sub(r" of line \d+$", "", one.name)


def plays(role: Any, who: str, headings: Mapping[str, str]) -> bool:
    """Whether a saved role is this party's: none, the heading printed above it or a part of that, or the app's English word for it. Any other word is made up;
    with every role a "Warehouse Operator" the answers had counted better than the real ones. The heading of another party is that party's, though
    "Asegurado", the insured, is a part of "Aseguradora", the insurer."""
    said, own = _letters(role or ""), _letters(headings.get(who, ""))
    if said and said != own and said in {_letters(heading) for heading in headings.values()}:
        return False
    return said in own or said in {_letters(word) for word in (who, *who.split("_"))}


def of_a_party(one: Printed, field: str, own: Mapping[str, Any], headings: Mapping[str, str]) -> Iterator[Any]:
    """What a record holds for a party in this field. A row of the other parties is this party's only if the role is."""
    if not field.startswith("party_"):
        yield from values(own, field)
        return
    yield from (row[field] for row in _rows(own, "other_parties") if row.get(field) and plays(row.get("party_role"), one.who, headings))


def _rows(own: Mapping[str, Any], name: str) -> list[dict[str, Any]]:
    return [row for row in own.get(name) or [] if isinstance(row, dict)]


def wrong_rows(told: list[Printed], own: Mapping[str, Any], headings: Mapping[str, str], same_value: Same) -> list[tuple[str, Any]]:
    """What a row of the other parties says of a company that is not so: a role that is none of its own, or the address of somebody else. A row whose name is no
    printed one is known by its address: a wrong role beside a garbled name had counted as a loss of the program that reads the name."""
    out = []
    for row in _rows(own, "other_parties"):
        found = ({one.who for one in told if one.who and one.name.endswith(f" {what}") and is_one(one.value, row.get(f"party_{what}"), same_value)} for what in ("name", "address"))
        those = next(filter(None, found), set())
        if those and not any(plays(row.get("party_role"), who, headings) for who in those):
            out.append(("party_role", row["party_role"]))
        homes = [one.value for one in told if one.who in those and one.name.endswith(" address")]
        if those and row.get("party_address") and not any(is_one(home, row["party_address"], same_value) for home in homes):
            out.append(("party_address", row["party_address"]))
    return out


def own_record(number: Any, result: Mapping[str, Any], same_value: Same) -> tuple[dict[str, Any], str]:
    """What was saved for this paper under its own number, and as which form. If one record was saved and its number is wrong, that is one wrong check and the
    rest is asked for all the same: a paper that was nothing in both answers hid what the one had learned."""
    saved = [item for item in result.get("items") or [] if (item.get("data") or {}).get("ledger") != "placeholder"]
    found = next((item for item in saved if any(same_value(number, value) for value in values(item["data"], "doc_number"))), saved[0] if len(saved) == 1 else {})
    return found.get("data") or {}, str(found.get("type") or "").upper()


def checks(paper: Mapping[str, Any], result: Mapping[str, Any], same_value: Same, same_code: Callable[[str, str], bool], known: set[str], listed: list[str],
           headings: Mapping[str, str] | None = None) -> tuple[dict[str, dict[str, bool]], list[str]]:
    """Stage -> check -> does it hold, and the saved values no paper prints for their field. ``listed``: the fields of the app's own list. Each is one check,
    whatever the app saved: with a check for every saved value, an app that stops making things up would have fewer of them and look worse.
    ``headings``: what this paper prints above each of its parties."""
    told, stem = printed(paper["raw"]), paper["stem"]
    own, kind = own_record(paper["truth"]["doc_number"][0], result, same_value)
    lines: dict[int, list[Printed]] = {}
    for one in told:
        if one.line is not None:
            lines.setdefault(one.line, []).append(one)
    saved = [row for row in own.get("line_items") or [] if isinstance(row, dict)]
    rows = rows_of(lines, saved, same_value) if len(lines) > 1 else {}
    right = {f"{stem} the form": same_code(kind, paper["code"])}
    alike = {name for name in {_of(one) for one in told if one.line is not None} if len({str(one.value) for one in told if _of(one) == name}) == 1}
    head = {name: value for name, value in own.items() if name not in ("line_items", "items")}  # the app writes the lines twice
    for one in told:
        if one.who:
            right[f"{stem} {one.name}"] = any(is_one(one.value, found, same_value) for field in one.fields for found in of_a_party(one, field, own, headings or {}))
            continue
        places = [(own, one.fields)]
        if one.line is not None and len(lines) > 1:  # in its own row; what every line says ("PCS", the marks of the shipment) also in the head of the paper
            places = [(rows.get(one.line, {}), one.fields - OF_A_LINE or one.fields)] + ([(head, one.fields)] if _of(one) in alike else [])
        right[f"{stem} {one.name}"] = any(is_one(one.value, found, same_value) for place, fields in places for field in fields for found in values(place, field))
    made_up = [(field, value) for field, value in dict.fromkeys((field, value) for field, value in leaves(own)) if not belongs(field, value, told, paper["raw"].get("document_title"), known, same_value)]
    made_up += [wrong for wrong in dict.fromkeys(wrong_rows(told, own, headings or {}, same_value)) if wrong not in made_up]
    wrong = {field if field in listed else ELSEWHERE for field, _ in made_up}
    clean = {f"{stem} {field}": bool(own) and field not in wrong for field in dict.fromkeys((*listed, ELSEWHERE))}
    clean[f"{stem} no other lines"] = bool(own) and len(saved) <= max(1, len(lines))
    return {"유형 정하기": {stem: right[f"{stem} the form"]}, "필드에 배정": right, "모델로 채우기": clean}, [f"{stem} {field}={str(value)[:40]}" for field, value in made_up]


def printed_headings(repo: Path, paper: Mapping[str, Any]) -> dict[str, str]:
    """What the paper prints above its parties, in its own language."""
    file = repo / "SyntheticData" / "trading" / "ml" / "packs" / f"{paper['lang'].replace('-', '_')}.py"
    spec = importlib.util.spec_from_file_location(file.stem, file)
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    return {who: pack.PACK["labels"][who] for who in paper["raw"]["parties"]}


def listed_fields(repo: Path) -> list[str]:
    """The fields a trade paper can have, by the app's own list: those of every paper and those that a form adds."""
    schema = json.loads((repo / "crates/logis-bias/src/bias.json").read_text(encoding="utf-8"))["trade_schema"]
    return list(dict.fromkeys(field for form in (schema["base"], *schema["overlay"].values()) for fields in form.values() if isinstance(fields, dict) for field in fields))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("results", type=Path, nargs="?")
    parser.add_argument("--little", type=Path, metavar="FOLDER", help="the small papers of little_papers.py, in this folder")
    parser.add_argument("--plan", type=Path, help="with --little: write what the app is to open, and count nothing")
    args = parser.parse_args()
    if args.little:
        papers = little_papers.write(args.little)
        if args.plan:
            little_papers.plan(papers, args.plan)
            return 0
    repo = Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"])
    sys.path.insert(0, str(repo / "SyntheticData" / "eval"))
    truth, normalize, vision = (importlib.import_module(name) for name in ("truth", "normalize", "score_vision"))
    results = {row["id"]: row for row in map(json.loads, args.results.read_text(encoding="utf-8").splitlines())}
    if not args.little:
        papers = [paper | {"headings": printed_headings(repo, paper)} for paper in truth.trading_docs() if paper["split"] == "ml"]
    known = {str(number) for paper in papers for number in paper["truth"]["doc_number"]}
    counted, made_up, listed = {}, [], listed_fields(repo)
    for paper in papers:
        counted[paper["stem"]], more = checks(paper, results.get(paper["stem"], {}), normalize.same_value, vision.same_code, known, listed, paper["headings"])
        made_up += more
    for stage, means in STAGES.items():
        one = {name: ok for found in counted.values() for name, ok in found[stage].items()}
        print(f"STAGE {stage}: {sum(one.values())} of {len(one)} {means}")
        print(fails(stage, [name for name, ok in one.items() if not ok]))
    for by, key in (("language", lambda paper: paper.get("lang", "en")), ("form", lambda paper: paper["code"])):
        right, total = Counter(), Counter()
        for paper in papers:
            found = counted[paper["stem"]]["필드에 배정"]
            right[key(paper)] += sum(found.values())
            total[key(paper)] += len(found)
        print(f"  by {by}: " + ", ".join(f"{name} {right[name]}/{total[name]}" for name in sorted(total)))
    lost = Counter(re.sub(r" of line \d+$", "", name.split(" ", 1)[1]) for found in counted.values() for name, ok in found["필드에 배정"].items() if not ok)
    print("  lost most: " + (", ".join(f"{field} {count}" for field, count in lost.most_common(16)) or "nothing"))
    often = Counter(value.split(" ", 1)[1].partition("=")[0] for value in made_up)
    print(f"  not printed for their field: {len(made_up)} values, " + (", ".join(f"{field} {count}" for field, count in often.most_common(16)) or "none"))
    print("    " + " | ".join(made_up))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
