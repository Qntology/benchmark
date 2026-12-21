"""Build the local Online-Mind2Web difficulty catalog from public references.

Inputs are committed snapshots, so this script is deterministic and does not need
network access:

- suites/online-mind2web/task_catalog.json
- suites/online-mind2web/reference_length_matches_v1.json

A task receives a difficulty label only when its best public Mind2Web match is
at least 0.80 and the Online-Mind2Web task has not been replaced by a live update.
The label describes the source task's human reference length; it is not a claim
that the gated Online-Mind2Web reference_length field was downloaded.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITE_DIR = ROOT / "suites" / "online-mind2web"
MATCH_THRESHOLD = 0.80
HIGH_CONFIDENCE = 0.95


def difficulty_for(reference_length: int) -> str:
    if reference_length <= 5:
        return "easy"
    if reference_length <= 10:
        return "medium"
    return "hard"


def main() -> None:
    catalog = json.loads((SUITE_DIR / "task_catalog.json").read_text(encoding="utf-8"))
    matches_doc = json.loads(
        (SUITE_DIR / "reference_length_matches_v1.json").read_text(encoding="utf-8")
    )
    matches = {row["task_id"]: row for row in matches_doc["matches"]}
    rows = []
    for task in catalog["tasks"]:
        match = matches[task["id"]]
        score = float(match["match_score"])
        eligible = score >= MATCH_THRESHOLD and not match["updated_task"]
        reference_length = int(match["source_reference_length"]) if eligible else None
        row = {
            "id": task["id"],
            "instruction": task["instruction"],
            "difficulty": difficulty_for(reference_length) if eligible else None,
            "reference_length": reference_length,
            "match_confidence": (
                "high"
                if score >= HIGH_CONFIDENCE
                else "medium"
                if score >= MATCH_THRESHOLD
                else "low"
            ),
            "reference_source": {
                "annotation_id": match["source_annotation_id"],
                "split": match["source_split"],
                "task": match["source_task"],
                "match_score": score,
            },
        }
        if not eligible:
            row["unavailable_reason"] = (
                "live_task_update_changed_reference"
                if match["updated_task"]
                else "no_public_reference_match_at_threshold"
            )
        rows.append(row)

    counts = Counter(row["difficulty"] for row in rows if row["difficulty"])
    output = {
        "schema": "online_mind2web_local_difficulty_catalog_v1",
        "suite": "online-mind2web",
        "official_score": None,
        "official_leaderboard": False,
        "match_policy": {
            "threshold": MATCH_THRESHOLD,
            "high_confidence": HIGH_CONFIDENCE,
            "exclude_live_updated_tasks": True,
            "source": matches_doc["source"],
            "note": (
                "Labels are recovered from public Mind2Web human action sequences. "
                "They are local calibration labels, not a download of the gated "
                "Online-Mind2Web reference_length column."
            ),
        },
        "task_count": len(rows),
        "labeled_count": sum(counts.values()),
        "unlabeled_count": len(rows) - sum(counts.values()),
        "labeled_distribution": dict(sorted(counts.items())),
        "tasks": rows,
    }
    path = SUITE_DIR / "difficulty_catalog.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"wrote {path}: labeled={output['labeled_count']}/{len(rows)} "
        f"distribution={output['labeled_distribution']}"
    )


if __name__ == "__main__":
    main()