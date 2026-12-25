#!/usr/bin/env python3
"""one-world: the relay all three projects run together. Screens of two shops are read by the app, and what it saved is asked in words.

    python scripts/one_world.py make FOLDER              # pages.jsonl, questions.jsonl, and truth.jsonl for the comparison
    python scripts/one_world.py links PAGES.jsonl ASKED.jsonl     # are the records tied to each other as the screens tie them
    python scripts/one_world.py share ASKED.jsonl TRUE.jsonl TRUE_STORE.jsonl     # what the reading costs the answers

The app (logis-center's ``synthetic_eval::run_plan``) goes through ``pages`` and then ``questions`` in one data folder and
one log. In another folder it goes through ``truth`` and the same questions: there the store holds the right records, so
the difference between the two is lost before the search begins. The other two shops are kept for a decision.
"""
from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import project_profile  # noqa: E402
from benchloop.evidence import fails  # noqa: E402

SHOPS = ("copper", "kranich")
EACH = 3  # every question template of a shop is asked in every third language, in turn
NUMBER = {"od_id": "order", "it_id": "goods", "invoice": "tracking", "cp_id": "coupon", "ev_id": "event", "rv_id": "review"}  # how the drawn shops name them in an address
Record = tuple[str, str, str]  # the shop's address, the kind, the number


def world() -> Path:
    return Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"]) / "SyntheticData" / "relational"


def shops(folder: Path) -> list[dict[str, Any]]:
    import yaml
    return [shop for shop in yaml.safe_load((folder / "records.yaml").read_text(encoding="utf-8")) if shop["shop"] in SHOPS]


def questions(folder: Path) -> list[dict[str, Any]]:
    """What can be asked about the two shops, with the right records. The world asks every template in two of its four shops only, so
    half of the templates, and half of the links between the records, were never asked here. They are filled with the world's own rules.
    A list names the first product of an order only ("kettle + 2 more"), so nobody is asked for an order by what no screen shows."""
    import yaml
    sys.path.insert(0, str(folder))
    make = importlib.import_module("queries")
    rows = [row for row in yaml.safe_load((folder / "queries.yaml").read_text(encoding="utf-8")) if row["shop"] in SHOPS and row["domain"] == "commerce"]
    asked = {(row["template"], row["shop"]) for row in rows}
    for shop in shops(folder):
        for template in (name for name in make.T if make.DOMAIN[name] == "commerce" and (name, shop["shop"]) not in asked):
            shown = {**shop, "orders": [{**order, "goods": order["goods"][:1]} for order in shop["orders"]]} if template == "C4" else shop
            case = make.commerce_cases(shown, template)
            rows += [{"id": f"{template}-{shop['shop']}-{lang}", "template": template, "kind": make.KIND[template], "domain": "commerce", "shop": shop["shop"], "data_lang": shop["lang"],
                      "lang": lang, "host": shop["domain"], "query": make.fill(template, lang, case["slots"]), "relevant": case["relevant"]} for lang in make.LANGS]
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
    kinds = (("goods", "goods"), ("order", "orders"), ("tracking", "shipments"), ("review", "reviews"), ("coupon", "coupons"), ("event", "events"))
    keys = {"id": "keys", "kind": "keys", "hosts": [shop["domain"] for shop in records],
            "items": [["commerce", shop["domain"], kind, str(row["id"])] for shop in records for kind, rows in kinds for row in shop[rows]]}
    dump = {"id": "dump", "kind": "dump"}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in questions(folder):
        groups.setdefault((row["template"], row["shop"]), []).append(row)
    asked = [{"id": row["id"], "kind": "search", "query": row["query"], "mode": row["domain"], "language": "korean", "host": row["host"]}
             for turn, group in enumerate(groups.values()) for row in group[turn % EACH::EACH]]
    return {"pages": pages, "questions": [keys, dump, *asked], "truth": [keys, *(seed for shop in records for seed in make.commerce_seeds(shop)), dump]}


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
    for page in rows(plan):
        shown |= shown_ties(page["url"].split("/")[2], page["truth_type"], page["truth_layout"], page["url"], Path(page["path"]).read_text(encoding="utf-8"))
    kept, kinds = kept_ties(rows(asked)), {}
    for tie in shown:
        kinds.setdefault("-".join(sorted(kind for _, kind, _ in tie)), []).append(tie in kept)
    lost = [" ~ ".join(f"{kind} {number}" for _, kind, number in sorted(tie)) + f" ({min(tie)[0]})" for tie in shown - kept]
    return [f"STAGE 저장과 색인: {len(shown & kept)} of {len(shown)} ties the screens show between two records are kept by one of the two", fails("저장과 색인", sorted(lost)),
            "TIES " + ", ".join(f"{name} {sum(found)} of {len(found)}" for name, found in sorted(kinds.items()))]


def scores(asked: Path, store: Path) -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(world()))
    scorer = importlib.import_module("score_relational")
    with contextlib.redirect_stdout(io.StringIO()):
        return {row["id"]: row for row in scorer.score_search(asked, [store], fixed_relay=True, queries=questions(world()))}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["make", "links", "share"])
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    if args.what == "make":
        args.files[0].mkdir(parents=True, exist_ok=True)
        for name, rows in plans(world()).items():
            (args.files[0] / f"{name}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
            print(f"{name}: {len(rows)} lines")
        return 0
    if args.what == "links":
        print("\n".join(links(args.files[0], args.files[1])))
        return 0
    read, true = scores(args.files[0], args.files[0]), scores(args.files[1], args.files[2])
    if set(read) != set(true) or not read:
        print(f"not the same questions: {len(read)} and {len(true)}\nSTOP")
        return 1
    for name, part in (("first answer is right", "hit1"), ("share of the right records on the screen", "rall")):
        a, b = (sum(row[part] for row in rows.values()) for rows in (read, true))
        print(f"SHARE {name}: {a:.1f} of {len(read)} with the records the app read, {b:.1f} with the true ones; reading costs {b - a:.1f}")
    lost = [name for name in read if read[name]["rall"] < true[name]["rall"]]
    print("LOST BY READING: " + (" | ".join(lost) or "none"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
