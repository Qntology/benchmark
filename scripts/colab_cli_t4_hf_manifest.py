#!/usr/bin/env python3
"""Fetch the gated Mind2Web 2 dataset with HF_TOKEN and prepare the official manifest.

Run inside the Colab T4 runtime, for example:

    colab exec -s mw2-t4 --timeout 1800 \
      --env HF_TOKEN="$HF_TOKEN" \
      --env BENCHLOOP_T4_RUN_DIR=/content/benchmark-runs/colab-mw2-t4-... \
      -f scripts/colab_cli_t4_hf_manifest.py

Downloads (to /content/work/mind2web2_gated, never into the git repo):
- test_set.csv (120 gated task rows)
- dev_set.csv (10 public dev rows)
- evaluation_scripts/2025_10_23/*.py (130 official eval scripts)

Then writes task_ids.json + shard_plan.json via prepare_official_task_manifest()
and embeds the manifest summary into the run manifest.  It never prints task
descriptions, answer text, or the HF token.
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATASET = "osunlp/Mind2Web-2"
REVISION = "54f5b2546c30b86812d9564f4800c0c6f77deb45"
EVAL_VERSION = "2025_10_23"
HF_ROOT = "https://huggingface.co"
GATED_ROOT = Path(os.environ.get("BENCHLOOP_GATED_ROOT", "/content/work/mind2web2_gated"))
REPO = Path("/content/work/benchmark")
RUN_ROOT = Path(os.environ.get("BENCHLOOP_COLAB_RUN_ROOT", "/content/benchmark-runs"))


def _fetch(url: str, token: str, timeout: int = 120) -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "benchloop-colab-cli-t4",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _resolve(path: str) -> str:
    return f"{HF_ROOT}/datasets/{DATASET}/resolve/{REVISION}/{path}?download=true"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _download(token: str) -> dict:
    GATED_ROOT.mkdir(parents=True, exist_ok=True)
    csv_paths = {}
    for name in ("test_set.csv", "dev_set.csv"):
        data = _fetch(_resolve(name), token)
        target = GATED_ROOT / name
        target.write_bytes(data)
        csv_paths[name] = {
            "path": str(target),
            "bytes": len(data),
            "sha256": _sha256_bytes(data),
        }

    tree_url = (
        f"{HF_ROOT}/api/datasets/{DATASET}/tree/main/"
        f"evaluation_scripts/{EVAL_VERSION}?recursive=true&expand=false"
    )
    tree = json.loads(_fetch(tree_url, token).decode("utf-8"))
    paths = [
        item["path"]
        for item in tree
        if item.get("type") == "file" and str(item.get("path", "")).endswith(".py")
    ]
    eval_dir = GATED_ROOT / "eval_scripts" / EVAL_VERSION
    eval_dir.mkdir(parents=True, exist_ok=True)

    def _download_one(path: str) -> str:
        data = _fetch(_resolve(path), token)
        (eval_dir / Path(path).name).write_bytes(data)
        return path

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(_download_one, paths))

    return {"csv": csv_paths, "eval_files": len(paths), "eval_dir": str(eval_dir)}


def main() -> int:
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("HF_TOKEN is missing in the Colab runtime environment")
        return 2
    run_dir_raw = os.environ.get("BENCHLOOP_T4_RUN_DIR", "").strip()
    if run_dir_raw:
        run_dir = Path(run_dir_raw)
    else:
        candidates = sorted(RUN_ROOT.glob("colab-mw2-t4-*"))
        if not candidates:
            print("no colab-mw2-t4-* run directory found")
            return 2
        run_dir = candidates[-1]
    if not (run_dir / "run_manifest.json").is_file():
        print(f"run manifest missing: {run_dir / 'run_manifest.json'}")
        return 2

    fetched = _download(token)
    with (GATED_ROOT / "test_set.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    task_ids = [row["task_id"] for row in rows]
    if len(task_ids) != 120 or len(set(task_ids)) != 120:
        print(f"expected 120 unique private task ids; got {len(task_ids)}/{len(set(task_ids))}")
        return 3
    script_ids = {path.stem for path in (GATED_ROOT / "eval_scripts" / EVAL_VERSION).glob("*.py")}
    missing_scripts = sorted(set(task_ids) - script_ids)
    if missing_scripts:
        print(f"missing {len(missing_scripts)} evaluation scripts; first: {missing_scripts[:5]}")
        return 3

    source_path = GATED_ROOT / "test_task_ids.json"
    source_path.write_text(
        json.dumps(
            {
                "coverage": "private_120",
                "task_count": len(task_ids),
                "task_ids": task_ids,
                "source": f"hf:{DATASET}@{REVISION}:test_set.csv",
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    sys.path.insert(0, str(REPO / "src"))
    from benchloop.colab.checkpoint import RunStore
    from benchloop.colab.mind2web2_official import prepare_official_task_manifest

    result = prepare_official_task_manifest(source_path, run_dir, coverage="private")
    store = RunStore(run_dir)
    if store.manifest_path.is_file():
        store.update_manifest(
            official_task_manifest={
                "coverage": result["coverage"],
                "task_count": result["task_count"],
                "task_ids": result["task_ids"],
                "source": result["source"],
                "source_sha256": result["source_sha256"],
                "shard_plan": result["shard_plan"],
                "task_ids_sha256": result.get("task_ids_sha256"),
                "shard_plan_sha256": result.get("shard_plan_sha256"),
            }
        )

    dataset_record = {
        "schema": "mind2web2_gated_dataset_fetch_v1",
        "dataset": DATASET,
        "revision": REVISION,
        "eval_version": EVAL_VERSION,
        "test_set_rows": len(task_ids),
        "dev_set_rows": max(0, sum(1 for _ in csv.DictReader((GATED_ROOT / "dev_set.csv").open(encoding="utf-8", newline="")))),
        "eval_scripts": fetched["eval_files"],
        "missing_scripts": 0,
        "gated_root": str(GATED_ROOT),
        "eval_scripts_root": str(GATED_ROOT / "eval_scripts"),
        "eval_scripts_root_env": "BENCHLOOP_MIND2WEB2_EVAL_SCRIPTS_ROOT",
        "source_path": str(source_path),
        "source_sha256": result["source_sha256"],
        "task_ids_path": str(run_dir / "task_ids.json"),
        "shard_plan_path": str(run_dir / "shard_plan.json"),
        "shard_count": result["shard_plan"]["shard_count"],
        "task_count": result["task_count"],
        "coverage": result["coverage"],
        "csv": fetched["csv"],
    }
    artifacts = run_dir / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / "gated_dataset_fetch.json").write_text(
        json.dumps(dataset_record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(
        json.dumps(
            {
                "run_dir": str(run_dir),
                "test_set_rows": len(task_ids),
                "eval_scripts": fetched["eval_files"],
                "missing_scripts": 0,
                "coverage": result["coverage"],
                "task_count": result["task_count"],
                "shard_count": result["shard_plan"]["shard_count"],
                "task_ids_path": str(run_dir / "task_ids.json"),
                "shard_plan_path": str(run_dir / "shard_plan.json"),
                "eval_scripts_root": str(GATED_ROOT / "eval_scripts"),
                "source_sha256": result["source_sha256"],
            },
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
