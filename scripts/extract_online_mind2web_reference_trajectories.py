r"""Extract public Mind2Web reference action sequences for the reviewed local subset.

Provenance step (network + optional deps), analogous to
``build_reference_length_matches.py``.  Normal local tests use the committed
``suites/online-mind2web/reference_trajectories.json`` and never touch the
network.

    uv --cache-dir .uvcache run --with remotezip --with ijson \
        python scripts/extract_online_mind2web_reference_trajectories.py

Source: public ``osunlp/Mind2Web`` test.zip (password ``mind2web``), pinned
revision ``17ece8eb89862368edc0cc806acee6fca5163474``.  The gated
Online-Mind2Web dataset is not accessed.  Only tasks accepted by
``label_audit_v1.json`` are exported; rejected semantic matches stay out of
the local scenario set.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import ijson
from remotezip import RemoteZip

ROOT = Path(__file__).resolve().parents[1]
SUITE = ROOT / "suites" / "online-mind2web"
DATASET_REVISION = "17ece8eb89862368edc0cc806acee6fca5163474"
TEST_ZIP_URL = (
    "https://huggingface.co/datasets/osunlp/Mind2Web/resolve/"
    f"{DATASET_REVISION}/test.zip"
)


def accepted_tasks() -> list[dict]:
    catalog = json.loads((SUITE / "difficulty_catalog.json").read_text(encoding="utf-8"))
    audit = json.loads((SUITE / "label_audit_v1.json").read_text(encoding="utf-8"))
    rejected = {row["task_id"] for row in audit["rejected"]}
    return [
        task
        for task in catalog["tasks"]
        if task.get("difficulty") and task["id"] not in rejected
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=TEST_ZIP_URL)
    parser.add_argument(
        "--out", type=Path, default=SUITE / "reference_trajectories.json"
    )
    args = parser.parse_args()

    tasks = accepted_tasks()
    wanted: dict[tuple[str, str], dict] = {}
    for task in tasks:
        source = task["reference_source"]
        wanted[(source["split"], source["annotation_id"])] = task
    by_split: dict[str, set[str]] = {}
    for split, annotation_id in wanted:
        by_split.setdefault(split, set()).add(annotation_id)

    found: dict[str, dict] = {}
    with RemoteZip(args.url) as archive:
        names = set(archive.namelist())
        for split in sorted(by_split):
            if split not in names:
                raise SystemExit(f"missing {split} in test.zip")
            print("read", split, flush=True)
            with archive.open(split, pwd=b"mind2web") as handle:
                for row in ijson.items(handle, "item"):
                    annotation_id = row.get("annotation_id")
                    if annotation_id not in by_split[split]:
                        continue
                    task = wanted[(split, annotation_id)]
                    action_reprs = list(row.get("action_reprs") or [])
                    found[task["id"]] = {
                        "task_id": task["id"],
                        "instruction": task["instruction"],
                        "difficulty": task["difficulty"],
                        "website": row.get("website"),
                        "domain": row.get("domain"),
                        "subdomain": row.get("subdomain"),
                        "source_split": split,
                        "source_annotation_id": annotation_id,
                        "source_task": task["reference_source"]["task"],
                        "match_score": task["reference_source"]["match_score"],
                        "action_reprs": action_reprs,
                    }

    missing = [task["id"] for task in tasks if task["id"] not in found]
    if missing:
        raise SystemExit(f"missing {len(missing)} trajectories: {missing[:5]}")

    trajectories = []
    for task in tasks:
        row = found[task["id"]]
        expected = int(task["reference_length"])
        if len(row["action_reprs"]) != expected:
            raise SystemExit(
                f"length mismatch {task['id']}: "
                f"{len(row['action_reprs'])} != {expected}"
            )
        row["reference_length"] = expected
        trajectories.append(row)

    document = {
        "schema": "online_mind2web_reference_trajectories_v1",
        "source": {
            "dataset": "osunlp/Mind2Web",
            "revision": DATASET_REVISION,
            "archive": "test.zip",
            "password": "mind2web",
            "selection": "label_audit_v1 accepted (158 reviewed local tasks)",
            "online_repo_commit": "1a8db93168d5d7870402b7f453160e1c557153c8",
        },
        "task_count": len(trajectories),
        "trajectories": trajectories,
    }
    args.out.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out}: {len(trajectories)} trajectories")


if __name__ == "__main__":
    main()