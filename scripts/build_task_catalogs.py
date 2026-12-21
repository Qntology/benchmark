#!/usr/bin/env python3
"""Build suite task catalogs from public upstream data (Windows host).

Sources:
- C:\\Users\\HP\\bench\\OSWorld-V2 (public repo clone, task hash manifest)
- C:\\Users\\HP\\bench\\Mind2Web-2 (public repo clone, eval_scripts/dev_set)
- Online-Mind2Web human_label.json (GitHub raw, public)
- premium-discount/contracts/benchmark_mc_harness_v1.json (local)
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = Path(r"C:\Users\HP\bench")
OSWORLD_V2 = BENCH / "OSWorld-V2"
MIND2WEB2 = BENCH / "Mind2Web-2"
MC_CONTRACT = Path(r"C:\Users\HP\Documents\GitHub\premium-discount\contracts\benchmark_mc_harness_v1.json")
ONLINE_HUMAN_LABEL_URL = (
    "https://raw.githubusercontent.com/OSU-NLP-Group/Online-Mind2Web/main/"
    "data/evaluation_results/online_mind2web_evaluation_results/human_label.json"
)


def dump(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_osworld() -> None:
    tv = json.loads((OSWORLD_V2 / "evaluation_examples" / "test_v2.json").read_text(encoding="utf-8"))["tasks"]
    off = json.loads(
        (OSWORLD_V2 / "evaluation_examples" / "test_v2_offline_no_internet.json").read_text(encoding="utf-8")
    )["tasks"]
    hash_path = OSWORLD_V2 / "benchmark_releases" / "osworld-v2.1.task_hashes.json"
    hashes = json.loads(hash_path.read_text(encoding="utf-8"))
    files = hashes["files"]
    off_set = set(off)
    tasks = []
    for task_id in tv:
        name = f"task_{task_id}.py"
        meta = files.get(name, {})
        tasks.append(
            {
                "id": task_id,
                "task_class": name,
                "sha256": meta.get("sha256"),
                "size": meta.get("size"),
                "offline": task_id in off_set,
            }
        )
    dump(
        ROOT / "suites" / "osworld" / "task_catalog.json",
        {
            "suite": "osworld-v2.1",
            "source": {
                "repo": "https://github.com/xlang-ai/OSWorld-V2",
                "commit": "d1f4b375a118065825e157b940282bcde0af6cd5",
                "release_tag": "osworld-v2.1",
                "fetched_at": "2026-12-21",
            },
            "task_class_dataset": {
                "repo": hashes.get("repository"),
                "source_revision": hashes.get("source_revision"),
                "generated_at": hashes.get("generated_at"),
                "access": "gated (xlangai/osworld_v2_tasks)",
            },
            "task_count": len(tasks),
            "offline_count": len(off),
            "offline_tasks": sorted(off_set),
            "hash_manifest_sha256": hashlib.sha256(hash_path.read_bytes()).hexdigest(),
            "tasks": tasks,
        },
    )

    # Public legacy example JSONs shipped in OSWorld-V2 (not the gated v2.1 task classes).
    examples = []
    app_counts: dict[str, int] = {}
    for path in sorted((OSWORLD_V2 / "evaluation_examples" / "examples").glob("*/*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        app = path.parent.name
        app_counts[app] = app_counts.get(app, 0) + 1
        evaluator = data.get("evaluator")
        evaluator_func = evaluator.get("func") if isinstance(evaluator, dict) else evaluator
        examples.append(
            {
                "id": data.get("id"),
                "app": app,
                "snapshot": data.get("snapshot"),
                "instruction": data.get("instruction"),
                "related_apps": data.get("related_apps", []),
                "evaluator_func": evaluator_func,
            }
        )
    dump(
        ROOT / "suites" / "osworld" / "legacy_examples_index.json",
        {
            "suite": "osworld-v1-legacy-examples",
            "note": "Public evaluation_examples/examples/*.json in the OSWorld-V2 repo; NOT the gated 108 v2.1 task classes.",
            "source_commit": "d1f4b375a118065825e157b940282bcde0af6cd5",
            "count": len(examples),
            "by_app": app_counts,
            "tasks": examples,
        },
    )


def build_mind2web2() -> None:
    dev = MIND2WEB2 / "eval_scripts" / "dev_set"
    tasks = []
    for path in sorted(dev.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        match = re.search(r'TASK_DESCRIPTION\s*=\s*"""(.*?)"""', text, re.S)
        tasks.append(
            {
                "id": path.stem,
                "task_description": match.group(1).strip() if match else None,
                "script": f"eval_scripts/dev_set/{path.name}",
                "script_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "example_answers": (MIND2WEB2 / "answers" / "example" / path.stem).exists(),
            }
        )
    dump(
        ROOT / "suites" / "mind2web2" / "task_catalog.json",
        {
            "suite": "mind2web2",
            "source": {
                "repo": "https://github.com/OSU-NLP-Group/Mind2Web-2",
                "commit": "1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee",
                "path": "eval_scripts/dev_set",
                "fetched_at": "2026-12-21",
            },
            "scope": "public dev set only (10); full dataset gated on HF osunlp/Mind2Web-2",
            "task_count": len(tasks),
            "tasks": tasks,
        },
    )


def build_online_mind2web() -> None:
    with urllib.request.urlopen(ONLINE_HUMAN_LABEL_URL, timeout=60) as response:
        labels = json.loads(response.read().decode("utf-8"))
    tasks = [
        {
            "id": item["task_id"],
            "instruction": item.get("confirmed_task"),
        }
        for item in labels
    ]
    dump(
        ROOT / "suites" / "online-mind2web" / "task_catalog.json",
        {
            "suite": "online-mind2web",
            "source": {
                "repo": "https://github.com/OSU-NLP-Group/Online-Mind2Web",
                "commit": "1a8db93168d5d7870402b7f453160e1c557153c8",
                "path": "data/evaluation_results/online_mind2web_evaluation_results/human_label.json",
                "fetched_at": "2026-12-21",
            },
            "note": "task_id + confirmed_task from public human_label.json; full dataset osunlp/Online-Mind2Web is gated",
            "task_count": len(tasks),
            "tasks": tasks,
        },
    )


def build_minecraft() -> None:
    contract = json.loads(MC_CONTRACT.read_text(encoding="utf-8"))
    tasks = []
    for case in contract.get("cases", []):
        tasks.append(
            {
                "id": case.get("id"),
                "axis": case.get("axis"),
                "track": case.get("track"),
                "meta_domain": case.get("meta_domain"),
                "domain_packs": case.get("domain_packs", []),
                "owners": case.get("owners", []),
            }
        )
    dump(
        ROOT / "suites" / "minecraft" / "task_catalog.json",
        {
            "suite": "minecraft",
            "source": {"contract": "benchmark_mc_harness_v1", "path": str(MC_CONTRACT)},
            "note": "MC-01..12 are not_claimed (design only)",
            "task_count": len(tasks),
            "tasks": tasks,
        },
    )


if __name__ == "__main__":
    build_osworld()
    build_mind2web2()
    build_online_mind2web()
    build_minecraft()
    print("task catalogs written")
