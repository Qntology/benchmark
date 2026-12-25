#!/usr/bin/env python3
"""one-world: the relay all three projects run together. Screens of two shops are read by the app, and what it saved is asked in words.

    python scripts/one_world.py make FOLDER              # pages.jsonl, questions.jsonl, and truth.jsonl for the comparison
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
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from benchloop import project_profile  # noqa: E402

SHOPS = ("copper", "kranich")
EACH = 3  # every question template of a shop is asked in every third language, in turn


def world() -> Path:
    return Path(project_profile.load(ROOT / "projects")["logis-center"]["repo"]) / "SyntheticData" / "relational"


def plans(folder: Path) -> dict[str, list[dict[str, Any]]]:
    import yaml
    sys.path.insert(0, str(folder))
    make = importlib.import_module("make_plans")
    records = [shop for shop in yaml.safe_load((folder / "records.yaml").read_text(encoding="utf-8")) if shop["shop"] in SHOPS]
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
    asked = [row for row in yaml.safe_load((folder / "queries.yaml").read_text(encoding="utf-8")) if row["shop"] in SHOPS and row["domain"] == "commerce"]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in asked:
        groups.setdefault((row["template"], row["shop"]), []).append(row)
    questions = [{"id": row["id"], "kind": "search", "query": row["query"], "mode": row["domain"], "language": "korean", "host": row["host"]}
                 for turn, rows in enumerate(groups.values()) for row in rows[turn % EACH::EACH]]
    return {"pages": pages, "questions": [keys, dump, *questions], "truth": [keys, *(seed for shop in records for seed in make.commerce_seeds(shop)), dump]}


def scores(asked: Path, store: Path) -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(world()))
    scorer = importlib.import_module("score_relational")
    with contextlib.redirect_stdout(io.StringIO()):
        return {row["id"]: row for row in scorer.score_search(asked, [store], fixed_relay=True)}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("what", choices=["make", "share"])
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    if args.what == "make":
        args.files[0].mkdir(parents=True, exist_ok=True)
        for name, rows in plans(world()).items():
            (args.files[0] / f"{name}.jsonl").write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
            print(f"{name}: {len(rows)} lines")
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
