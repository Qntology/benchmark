r"""Rebuild Online-Mind2Web reference-length matches from public Mind2Web.

This is the network/data-heavy provenance step. Normal local tests use the
committed result and do not run it.

    uv run --with pyarrow --with rapidfuzz --with remotezip --with ijson \
        python scripts/build_reference_length_matches.py

It downloads public Mind2Web train parquet files and reads the public test.zip
(documented password ``mind2web``), keeps only task text and action counts, and
writes ``suites/online-mind2web/reference_length_matches_v1.json``.
No gated Online-Mind2Web data is accessed.
"""

from __future__ import annotations

import argparse
import json
import re
import string
import urllib.request
from pathlib import Path

import ijson
import pyarrow.parquet as pq
from rapidfuzz import fuzz, process
from remotezip import RemoteZip

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "suites" / "online-mind2web" / "reference_length_matches_v1.json"
DATASET_REVISION = "17ece8eb89862368edc0cc806acee6fca5163474"
ONLINE_REPO_COMMIT = "1a8db93168d5d7870402b7f453160e1c557153c8"
TRAIN_URL = (
    "https://huggingface.co/datasets/osunlp/Mind2Web/resolve/"
    "refs%2Fconvert%2Fparquet/default/partial-train/{index:04d}.parquet"
)
TEST_ZIP_URL = "https://huggingface.co/datasets/osunlp/Mind2Web/resolve/main/test.zip"
ONLINE_README_URL = (
    "https://raw.githubusercontent.com/OSU-NLP-Group/Online-Mind2Web/main/README.md"
)


def compact_train(work: Path) -> list[dict]:
    rows = []
    for index in range(8):
        path = work / f"mind2web_train_{index}.parquet"
        if not path.exists():
            print("download train", index, flush=True)
            urllib.request.urlretrieve(TRAIN_URL.format(index=index), path)
        table = pq.read_table(
            path,
            columns=[
                "website",
                "domain",
                "subdomain",
                "annotation_id",
                "confirmed_task",
                "action_reprs",
            ],
        )
        rows.extend(table.to_pylist())
    return rows


def compact_test(work: Path) -> list[dict]:
    cache = work / "mind2web_test_compact.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    rows = []
    with RemoteZip(TEST_ZIP_URL) as archive:
        for name in archive.namelist():
            print("read", name, flush=True)
            with archive.open(name, pwd=b"mind2web") as handle:
                for row in ijson.items(handle, "item"):
                    rows.append(
                        {
                            "website": row.get("website"),
                            "domain": row.get("domain"),
                            "subdomain": row.get("subdomain"),
                            "annotation_id": row.get("annotation_id"),
                            "confirmed_task": row.get("confirmed_task"),
                            "reference_length": len(
                                row.get("action_reprs") or row.get("actions") or []
                            ),
                            "split_file": name,
                        }
                    )
    cache.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return rows


def loose(value: str) -> str:
    normalized = " ".join(str(value).lower().split())
    return "".join(char for char in normalized if char not in string.punctuation)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=Path.home() / "AppData" / "Local" / "Temp" / "benchloop-mind2web",
    )
    parser.add_argument("--online-repo", type=Path, default=Path(r"C:\Users\HP\bench\Online-Mind2Web"))
    args = parser.parse_args()
    args.work_dir.mkdir(parents=True, exist_ok=True)

    train = compact_train(args.work_dir)
    test = compact_test(args.work_dir)
    source_rows = train + test
    tasks = json.loads(
        (ROOT / "suites" / "online-mind2web" / "task_catalog.json").read_text(encoding="utf-8")
    )["tasks"]

    readme_path = args.online_repo / "README.md"
    if readme_path.is_file():
        readme = readme_path.read_text(encoding="utf-8")
    else:
        readme = urllib.request.urlopen(ONLINE_README_URL).read().decode("utf-8")
    history = readme.split("## Update History", 1)[1].split("# Submission", 1)[0]
    updated_ids = sorted(set(re.findall(r"[0-9a-f]{32}(?:_\d{6})?", history)))

    choices = [loose(row["confirmed_task"]) for row in source_rows]
    matches = []
    for task in tasks:
        _, score, index = process.extractOne(
            loose(task["instruction"]), choices, scorer=fuzz.ratio
        )
        source = source_rows[index]
        reference_length = (
            len(source.get("action_reprs") or [])
            if "action_reprs" in source
            else int(source["reference_length"])
        )
        matches.append(
            {
                "task_id": task["id"],
                "match_score": round(score / 100.0, 4),
                "source_annotation_id": source["annotation_id"],
                "source_split": source.get("split_file", "train"),
                "source_task": source["confirmed_task"],
                "source_reference_length": reference_length,
                "updated_task": task["id"] in updated_ids,
            }
        )

    document = {
        "schema": "online_mind2web_reference_matches_v1",
        "source": {
            "dataset": "osunlp/Mind2Web",
            "revision": DATASET_REVISION,
            "train_rows": len(train),
            "test_rows": len(test),
            "matching": (
                "rapidfuzz token-normalized ratio against confirmed_task; "
                "best match per Online-Mind2Web instruction"
            ),
            "online_repo_commit": ONLINE_REPO_COMMIT,
            "updated_task_ids": updated_ids,
        },
        "matches": matches,
    }
    OUT.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    labeled = sum(
        row["match_score"] >= 0.8 and not row["updated_task"] for row in matches
    )
    print(f"wrote {OUT}: train={len(train)} test={len(test)} labeled={labeled}/{len(matches)}")


if __name__ == "__main__":
    main()