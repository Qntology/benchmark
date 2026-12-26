#!/usr/bin/env python3
"""one-world: the relay all three projects run together. Screens and trade papers of two shops are read by the app, and what it saved is asked in words.

    python scripts/one_world.py make FOLDER              # pages.jsonl, questions.jsonl, and truth.jsonl for the comparison
    python scripts/one_world.py links PAGES.jsonl ASKED.jsonl     # are the records tied to each other as the screens tie them
    python scripts/one_world.py read DOC_PROBE                    # does the app's reader get the lines that are printed on the papers
    python scripts/one_world.py pages READER DOC_PROBE            # does louis-vision's reader (doc_cells) know which page a line of a paper stands on
    python scripts/one_world.py papers ASKED.jsonl RUN.log        # the lines the app paired, what the saved records hold of the papers, and which papers they tie to each other
    python scripts/one_world.py share ASKED.jsonl TRUE.jsonl TRUE_STORE.jsonl     # what the reading costs the answers

The app (logis-center's ``synthetic_eval::run_plan``) goes through ``pages`` and then ``questions`` in one data folder and
one log. In another folder it goes through ``truth`` and the same questions: there the store holds the right records, so
the difference between the two is lost before the search begins. The other two shops are kept for a decision.
"""
from __future__ import annotations

import argparse
import contextlib
import html as markup
import importlib
import importlib.util
import io
import json
import os
import re
import sys
import types
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import office_documents, project_profile  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

SHOPS = ("copper", "kranich")  # --shops komorebi,sorae for the other two
EACH = {"commerce": 3, "shipping": 6}  # every question template of a shop is asked in every third language, in turn; those about papers in every sixth
NUMBER = {"od_id": "order", "it_id": "goods", "invoice": "tracking", "cp_id": "coupon", "ev_id": "event", "rv_id": "review"}  # how the drawn shops name them in an address
Record = tuple[str, str, str]  # the shop's address, the kind, the number


def world() -> Path:
    return Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"]) / "SyntheticData" / "relational"


def shops(folder: Path) -> list[dict[str, Any]]:
    import yaml
    return [shop for shop in yaml.safe_load((folder / "records.yaml").read_text(encoding="utf-8")) if shop["shop"] in SHOPS]


def papers(folder: Path) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """The trade papers of the two shops, each with the record the app should make of it."""
    sys.path.insert(0, str(folder))
    make = importlib.import_module("make_plans")
    return [(paper, seed) for shop in shops(folder) for paper, seed in zip(shop["trade"]["docs"], make.trade_seeds(shop), strict=True)]


def story(folder: Path, stem: str) -> list[str]:
    """The lines of a paper in the order they are printed, from the program that drew it."""
    import yaml
    sys.path.insert(0, str(folder))
    if "reportlab" not in sys.modules and importlib.util.find_spec("reportlab") is None:
        for name in ("", ".lib", ".lib.fonts", ".lib.pagesizes", ".lib.styles", ".pdfbase", ".pdfbase.pdfmetrics", ".pdfbase.ttfonts", ".platypus"):
            sys.modules["reportlab" + name] = Undrawn("reportlab" + name)
    trade = importlib.import_module("trade")
    says = yaml.safe_load((folder / "trade" / "input_yamls" / f"{stem}.yaml").read_text(encoding="utf-8"))
    money = (says.get("metadata") or {}).get("currency") or (says.get("coverage_details") or {}).get("currency") or ""
    return trade.gtm.story_lines(says, trade.doc_pack(says["language"]), money)


def headings(lines: list[str]) -> dict[str, str]:
    """What is printed -> the heading it is printed under: "Assured:" above the name of a company."""
    out, above = {}, ""
    for line in lines:
        if found := re.search(r"<b>(.*?)</b>:\s*(.*)$", line):
            label, text = (markup.unescape(part).strip() for part in found.groups())
            if text:
                out.setdefault(text, above)
            else:
                above = label
    return out


class Undrawn(types.ModuleType):
    """Stands for the library that draws the papers: what is printed on them is known without drawing them again."""

    def __getattr__(self, name: str) -> Any:
        return Undrawn(name) if name == "rl_config" else lambda *_, **__: None


def printed(folder: Path) -> list[office_documents.Document]:
    """The papers of the two shops with every line that is printed on them, its label and its text, from the program that drew them."""
    out = []
    for paper, _ in papers(folder):
        lines = [found for line in story(folder, paper["stem"]) for found in re.findall(r"<b>(.*?)</b>: (.+)$", line)]
        rows = [(markup.unescape(label), markup.unescape(text)) for label, text in lines]
        out.append(office_documents.Document(paper["stem"], "pdf", folder / "trade" / "output_pdfs" / f"{paper['stem']}.pdf", rows))
    return out


def reading(program: Path, documents: list[office_documents.Document]) -> dict[str, dict[str, bool]]:
    """Does the app's reader get the text of every printed line: a leg of the relay (``형식 풀기``) and a stage of logis-center.fields
    (``파일 읽기``). Not the pairs: the app has a way of its own for trade papers, and the probe takes the one for other documents."""
    out: dict[str, bool] = {}
    for document, answer in zip(documents, office_documents.ask(program, documents), strict=True):
        for number, row in enumerate(document.rows, 1):  # labels repeat: the name of one party and of the other
            found = office_documents.follow(office_documents.Document(document.name, document.format, document.path, [row]), answer)
            out[f"{document.name} line {number} {row[0]}"] = all(found["read"].values())
    return {"형식 풀기": out, "파일 읽기": out}


def on_their_page(answers: list[dict[str, Any]], second: list[dict[str, Any]], documents: list[office_documents.Document]) -> dict[str, bool]:
    """Is every printed line on the page where a second reader, another program, has it? One file holds several papers, page by page."""
    fold, out = office_documents.fold, {}
    for document, answer, witness in zip(documents, answers, second, strict=True):
        mine, pages = ([fold(page) for page in found.get("pages") or [found.get("text") or ""]] for found in (answer, witness))
        at = 0
        for number, (label, text) in enumerate(document.rows, 1):
            line = (fold(label), fold(text))
            at = next((page for page in range(at, len(pages)) if all(part in pages[page] for part in line)), at)  # they were printed one after the other
            here = mine[at] if len(mine) == len(pages) else mine[0] if len(mine) == 1 and at == 0 else ""  # a reader without pages has it all on the first
            out[f"{document.name} line {number} {label}"] = all(part in here for part in line)
    return out


def paired(log: str, documents: list[office_documents.Document]) -> dict[str, int]:
    """How many of the printed lines of every paper the app itself has put with a label, as it says in its log. Never more than are printed."""
    says = {part.split(None, 1)[0]: re.search(r"라벨-값 행 (\d+)개", part) for part in log.split("@@EVAL BEGIN ")[1:] if part.strip()}
    return {document.name: min(len(document.rows), int(found.group(1))) if (found := says.get(document.name)) else 0 for document in documents}


def questions(folder: Path) -> list[dict[str, Any]]:
    """What can be asked about the two shops, with the right records. The world asks every template in one or two of its four shops only, so
    half of the templates, and half of the links between the records, were never asked here. They are filled with the world's own rules.
    A list names the first product of an order only ("kettle + 2 more"), so nobody is asked for an order by what no screen shows."""
    import yaml
    sys.path.insert(0, str(folder))
    make = importlib.import_module("queries")
    rows = [row for row in yaml.safe_load((folder / "queries.yaml").read_text(encoding="utf-8")) if row["shop"] in SHOPS and row["domain"] in EACH]
    asked = {(row["template"], row["shop"]) for row in rows}
    known = {row["domain"]: row for row in rows if row["domain"] == "shipping"}  # questions about papers are all asked at one place, not at the shop's
    for shop in shops(folder):
        for template in (name for name in make.T if make.DOMAIN[name] in EACH and (name, shop["shop"]) not in asked):
            shown = {**shop, "orders": [{**order, "goods": order["goods"][:1]} for order in shop["orders"]]} if template == "C4" else shop
            domain, about = make.DOMAIN[template], known.get(make.DOMAIN[template], shop)
            case = (make.trade_cases if domain == "shipping" else make.commerce_cases)(shown, template)
            rows += [{"id": f"{template}-{shop['shop']}-{lang}", "template": template, "kind": make.KIND[template], "domain": domain, "shop": shop["shop"],
                      "data_lang": shop["trade"]["lang"] if domain == "shipping" else shop["lang"], "lang": lang, "host": about.get("host", shop["domain"]),
                      "query": make.fill(template, lang, case["slots"]), "relevant": case["relevant"]} for lang in make.LANGS]
    return rows


def plans(folder: Path) -> dict[str, list[dict[str, Any]]]:
    import yaml
    sys.path.insert(0, str(folder))
    make = importlib.import_module("make_plans")
    records = shops(folder)
    pages = []
    for file in sorted((folder / "commerce" / "input_yamls").glob("*.yaml")):
        if file.stem.split("-")[0] in SHOPS:
            page = yaml.safe_load(file.read_text(encoding="utf-8"))
            pages.append({"id": file.stem, "kind": "html", "url": page["url"], "path": (folder / "commerce" / "output_html" / f"{file.stem}.html").as_posix(), "mode": "commerce",
                          "truth_type": page["page_type"], "truth_layout": page["layout"]})
    paper = papers(folder)
    pages += [{"id": row["stem"], "kind": "document", "path": (folder / "trade" / "output_pdfs" / f"{row['stem']}.pdf").as_posix(), "mode": "shipping", "truth_type": row["code"]} for row, _ in paper]
    kinds = (("goods", "goods"), ("order", "orders"), ("tracking", "shipments"), ("review", "reviews"), ("coupon", "coupons"), ("event", "events"))
    keys = {"id": "keys", "kind": "keys", "hosts": [*(shop["domain"] for shop in records), make.TRADE_HOST],
            "items": [*(["commerce", shop["domain"], kind, str(row["id"])] for shop in records for kind, rows in kinds for row in shop[rows]),
                      *(["shipping", make.TRADE_HOST, row["code"], row["number"]] for row, _ in paper)]}
    dump = {"id": "dump", "kind": "dump"}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in questions(folder):
        groups.setdefault((row["template"], row["shop"]), []).append(row)
    asked = [{"id": row["id"], "kind": "search", "query": row["query"], "mode": row["domain"], "language": "korean", "host": row["host"]}
             for turn, group in enumerate(groups.values()) for each in [EACH[group[0]["domain"]]] for row in group[turn % each::each]]
    seeds = [*(seed for shop in records for seed in make.commerce_seeds(shop)), *(seed for _, seed in paper)]
    return {"pages": pages, "questions": [keys, dump, *asked], "truth": [keys, *seeds, dump]}


def shown_ties(host: str, kind: str, layout: str, url: str, html: str) -> set[frozenset[Record]]:
    """Which records a screen ties together: the record of a row, or the one the page is about, and every record its links lead to."""
    def linked(text: str) -> list[Record]:
        return [(host, NUMBER[name], number.lower()) for name, number in re.findall(rf"[?&]({'|'.join(NUMBER)})=([^\"&#]+)", text)]
    body = html[html.index("<main"):html.index("</main>")]
    parts = [("", body)] if layout == "detail" else [(row, row) for row in body.split("<tr")[1:]]
    ties = set()
    for row, text in parts:
        own = next((record for record in linked(row or url) if record[1] == kind), None)
        ties |= {frozenset((own, other)) for other in linked(text) if own and other != own}
    return ties


def kept_ties(lines: list[dict[str, Any]]) -> set[frozenset[Record]]:
    """Which records of the store know each other: one of the two holds the index of the other."""
    keys = next(line for line in lines if line["id"] == "keys")
    of_index, shops = {row[-1]: (row[1], row[2], row[3].lower()) for row in keys["keys"]}, {cc: host for host, cc in keys["cc"]}
    ties = set()
    for item in next(line for line in lines if line["id"] == "dump")["items"]:
        data = item["data"]
        own = (shops.get(item["cc"], ""), item["type"], str(data.get("no") or "").lower())
        held = [data.get(key) for key in ("goods", "order", "tracking", "event", "coupon")]
        numbers = [part for value in held for part in ([row.get("index") for row in value if isinstance(row, dict)] if isinstance(value, list) else [value])]
        ties |= {frozenset((own, of_index[number])) for number in numbers if isinstance(number, int) and number in of_index}
    return ties


def rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def links(plan: Path, asked: Path) -> list[str]:
    shown: set[frozenset[Record]] = set()
    for page in (row for row in rows(plan) if row.get("kind") != "document"):  # the papers of the plan tie nothing on a screen
        shown |= shown_ties(page["url"].split("/")[2], page["truth_type"], page["truth_layout"], page["url"], Path(page["path"]).read_text(encoding="utf-8"))
    kept, kinds = kept_ties(rows(asked)), {}
    for tie in shown:
        kinds.setdefault("-".join(sorted(kind for _, kind, _ in tie)), []).append(tie in kept)
    lost = [" ~ ".join(f"{kind} {number}" for _, kind, number in sorted(tie)) + f" ({min(tie)[0]})" for tie in shown - kept]
    return [f"STAGE 저장과 색인: {len(shown & kept)} of {len(shown)} ties the screens show between two records are kept by one of the two", fails("저장과 색인", sorted(lost)),
            "TIES " + ", ".join(f"{name} {sum(found)} of {len(found)}" for name, found in sorted(kinds.items()))]


TWINS = {"INS": "IP"}  # two codes of the app for one form, the insurance policy
ALSO = {"total_amount": "total_price", "description_of_goods": "description"}  # the seeds' name of a field and the one the app saves a line with


def plain(value: Any) -> str:
    """A value as it counts: 12,600 and 12600.0 are one, and so are a day with and without its hour."""
    text = re.sub(r"T00:00:00.*$", "", str(value))
    with contextlib.suppress(ValueError):
        return f"{float(text.replace(',', '')):g}"
    return "".join(letter for letter in text.casefold() if letter.isalnum())


def holds(line: dict[str, Any], field: str, right: Any) -> bool:
    values = [line.get(field), line.get(ALSO.get(field, field)), f"{str(line.get('quantity') or '').removesuffix('.0')} {line.get('unit') or ''}" if field == "quantity" else None]
    return any(value is not None and plain(value) == plain(right) for value in values)


def of_papers(lines: list[dict[str, Any]], known: list[tuple[dict[str, Any], dict[str, Any]]], heads: dict[str, dict[str, str]]) -> dict[str, dict[str, bool]]:
    """Stage -> what was checked of the saved papers. ``known``: the papers with the records they should become; ``heads``: for each paper,
    under which heading a text is printed."""
    keys = {(row[2], row[3]): row[-1] for row in next(line for line in lines if line["id"] == "keys")["keys"] if row[0] == "shipping"}
    saved = {(TWINS.get(item["type"], item["type"]), plain(item["data"].get("no") or item["data"].get("doc_number"))): item["data"] for item in next(line for line in lines if line["id"] == "dump")["items"]}
    fields, ties = {}, {}
    for paper, seed in known:
        has, name = saved.get((paper["code"], plain(paper["number"]))) or {}, f"{paper['code']} {paper['number']}"
        lines_of = [line for line in has.get("line_items") or [] if isinstance(line, dict)]
        in_roles: dict[str, set[str]] = {}
        for party in has.get("other_parties") or []:
            if isinstance(party, dict) and party.get("party_role"):
                in_roles.setdefault(plain(party.get("party_name")), set()).add(plain(party["party_role"]))
        for field, value in seed["data"].items():
            if field == "line_items":
                for line in value:  # a line is known by its number, or else by what it calls the goods
                    known_by = next(part for part in ("item_code", "description_of_goods") if line.get(part))
                    own = next((own for own in lines_of if holds(own, known_by, line[known_by])), {})
                    fields |= {f"{name} {line[known_by]} {part}": holds(own, part, right) for part, right in line.items() if str(right or "").strip()}
            elif field == "description":  # the names of all goods; the app has them in its lines, one by one or as the paper prints them, in one
                named = [has, *lines_of]
                fields[f"{name} {field}"] = any(holds(own, "description_of_goods", value) for own in named) or all(any(holds(own, "description_of_goods", part) for own in named) for part in str(value).split(" / "))
            elif field in ("sender_name", "recipient_name") and paper["code"] == "IP" and in_roles.get(plain(value)):
                # The app keeps the insurer and the assured by their role, the seeds call them sender and recipient. The role is the one printed above the
                # name; the app may know a second word for it, but not the role that is printed above the other company.
                printed, (other,) = heads.get(paper["stem"]) or {}, {"sender_name", "recipient_name"} - {field}
                own, others = (plain(printed.get(str(one))) for one in (value, seed["data"].get(other)))
                fields[f"{name} {field}"] = own in in_roles[plain(value)] and (own == others or others not in in_roles[plain(value)])
            elif str(value or "").strip():
                fields[f"{name} {field}"] = plain(TWINS.get(has.get(field, ""), has.get(field, ""))) == plain(value)
        for other in paper["refs"]:
            for (code, number), index in keys.items():
                if number == other:
                    ties[f"{name} ~ {code} {number}"] = has.get(f"rel_{code.lower()}") == index
    return {"필드에 배정": fields, "저장과 색인": ties}


def scores(asked: Path, store: Path) -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(world()))
    scorer = importlib.import_module("score_relational")
    with contextlib.redirect_stdout(io.StringIO()):
        return {row["id"]: row for row in scorer.score_search(asked, [store], fixed_relay=True, queries=questions(world()))}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["make", "links", "read", "pages", "papers", "share"])
    parser.add_argument("files", type=Path, nargs="+")
    parser.add_argument("--shops", help="which shops of the world instead of the usual two, for example komorebi,sorae")
    parser.add_argument("--stage", default="저장과 색인" if os.environ.get("BENCHLOOP_AXIS", "").startswith("benchmark.") else "필드에 배정",
                        help="papers: what the reading of the values is called. In the relay it is 저장과_색인 (gather_run.py says so), as the fields of a paper are logis-center's own; 필드에 배정 is the leg of another project")
    args = parser.parse_args()
    if args.shops:
        globals()["SHOPS"] = tuple(args.shops.split(","))
    if args.what == "make":
        args.files[0].mkdir(parents=True, exist_ok=True)
        for name, lines in plans(world()).items():
            (args.files[0] / f"{name}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in lines), encoding="utf-8")
            print(f"{name}: {len(lines)} lines")
        return 0
    if args.what == "read":
        for stage, checks in reading(args.files[0], printed(world())).items():
            print(f"STAGE {stage}: {sum(checks.values())} of {len(checks)} lines printed on the papers were read by the reader of the app")
            print(fails(stage, [name for name, ok in checks.items() if not ok]))
        return 0
    if args.what == "pages":
        documents = printed(world())
        checks = on_their_page(office_documents.ask(args.files[0], documents), office_documents.ask(args.files[1], documents), documents)
        print(f"STAGE 형식 풀기: {sum(checks.values())} of {len(checks)} lines printed on the papers stand on the page where a second reader has them")
        print(fails("형식 풀기", [name for name, ok in checks.items() if not ok]))
        return 0
    if args.what == "papers":
        sys.path.insert(0, str(world()))
        means = {"필드에 배정": (args.stage.replace("_", " "), "values of the papers stand at their own field in the saved record"), "저장과 색인": ("저장과 색인", "references of one paper to another are kept as ties")}
        if len(args.files) > 1:
            documents = printed(world())
            count = paired(args.files[1].read_text(encoding="utf-8", errors="replace"), documents)
            print(f"STAGE 서류의 쌍: {sum(count.values())} of {sum(len(document.rows) for document in documents)} lines printed on the papers were put with a label by the app")
            print(fails("서류의 쌍", [f"{document.name} {count[document.name]}/{len(document.rows)}" for document in documents if count[document.name] < len(document.rows)]))
        known = papers(world())
        for stage, checks in of_papers(rows(args.files[0]), known, {paper["stem"]: headings(story(world(), paper["stem"])) for paper, _ in known}).items():
            name, says = means[stage]
            print(f"STAGE {name}: {sum(checks.values())} of {len(checks)} {says}")
            print(fails(name, [check for check, ok in checks.items() if not ok]))
        return 0
    if args.what == "links":
        print("\n".join(links(args.files[0], args.files[1])))
        return 0
    read, true = scores(args.files[0], args.files[0]), scores(args.files[1], args.files[2])
    if set(read) != set(true) or not read:
        print(f"not the same questions: {len(read)} and {len(true)}\nSTOP")
        return 1
    for name, part in (("first answer is right", "hit1"), ("share of the right records on the screen", "rall")):
        a, b = (sum(row[part] for row in answers.values()) for answers in (read, true))
        print(f"SHARE {name}: {a:.1f} of {len(read)} with the records the app read, {b:.1f} with the true ones; reading costs {b - a:.1f}")
    lost = [name for name in read if read[name]["rall"] < true[name]["rall"]]
    print("LOST BY READING: " + (" | ".join(lost) or "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
