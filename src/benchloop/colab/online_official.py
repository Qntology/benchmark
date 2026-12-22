"""Online-Mind2Web v2 official coverage, shard, output and score gates.

This module is stdlib-only and never calls an LLM, network endpoint or browser.
It never invents task ids, dataset revisions or reference lengths.  Official
recording happens only after a full 300-task / 6-shard (50 each) run with one
validated ``online-mind2web-v2`` ``result.json`` + screenshots per task,
expected human reference lengths, raw WebJudge output covering all 300 tasks,
a pinned dataset revision, a pinned/clean upstream checkout, a clean approved
benchmark commit, and explicit clean-egress readiness.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from ..manifest import REPO_ROOT
from ..upstream_guard import RECOMMENDED_JUDGE, RETIRED_JUDGES
from .bootstrap import (
    ONLINE_MIND2WEB_REVISION_ENV,
    git_worktree_status,
    resolve_dataset_revision,
    suite_pin,
)
from .checkpoint import (
    RunStore,
    atomic_write_json,
    package_verified_submission,
)
from .mind2web2_official import (
    benchmark_repo_state,
    sha256_file,
    verify_upstream_pin,
)
from .online_schema import validate_online_mind2web_artifact
from .preflight import (
    ONLINE_CLEAN_EGRESS_ENV,
    online_clean_egress_readiness,
)

ONLINE_MIND2WEB_OFFICIAL_MANIFEST_SCHEMA = "online_mind2web_official_manifest_v1"
ONLINE_MIND2WEB_SHARD_PLAN_SCHEMA = "online_mind2web_official_shard_plan_v1"
ONLINE_MIND2WEB_EVIDENCE_SCHEMA = "online_mind2web_official_score_evidence_v1"
ONLINE_MIND2WEB_WEBJUDGE_OUTPUT_SCHEMA = "online_mind2web_webjudge_output_parsed_v1"

ONLINE_MIND2WEB_TASK_COUNT = 300
ONLINE_MIND2WEB_SHARD_COUNT = 6
ONLINE_MIND2WEB_SHARD_SIZE = 50
ONLINE_MIND2WEB_ANSWERS_PER_TASK = 1
ONLINE_MIND2WEB_JUDGE_MODEL = RECOMMENDED_JUDGE
ONLINE_MIND2WEB_MODE = "WebJudge_Online_Mind2Web_eval"
ONLINE_MIND2WEB_SCORE_THRESHOLD = 3

ONLINE_REFERENCE_LENGTHS_ENV = "BENCHLOOP_ONLINE_REFERENCE_LENGTHS"
ONLINE_AGENT_COMMAND_ENV = "BENCHLOOP_ONLINE_MIND2WEB_AGENT_COMMAND"
ONLINE_NUM_WORKER_ENV = "BENCHLOOP_ONLINE_NUM_WORKER"

_COVERAGE_ALIASES = {
    "full": "full_300",
    "full_300": "full_300",
    "full-300": "full_300",
    "official": "full_300",
    "online_300": "full_300",
    "300": "full_300",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def online_webjudge_output_filename(
    *,
    mode: str = ONLINE_MIND2WEB_MODE,
    model: str = ONLINE_MIND2WEB_JUDGE_MODEL,
    score_threshold: int = ONLINE_MIND2WEB_SCORE_THRESHOLD,
) -> str:
    return f"{mode}_{model}_score_threshold_{score_threshold}_auto_eval_results.json"


def _extract_item_task_id(item: Any) -> str:
    if isinstance(item, dict):
        value = item.get("task_id") or item.get("id") or item.get("name")
        if value is None:
            raise ValueError(f"task manifest item missing task_id/id: {item!r}")
        return str(value)
    return str(item)


def _normalize_any_task_ids(
    raw_task_ids: Iterable[Any],
    *,
    source: str = "<memory>",
) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    duplicates: list[str] = []
    for item in raw_task_ids:
        task_id = _extract_item_task_id(item)
        if not task_id or task_id != task_id.strip():
            raise ValueError(f"invalid empty/whitespace task id in {source}: {task_id!r}")
        if (
            "/" in task_id
            or "\\" in task_id
            or "\x00" in task_id
            or task_id in {".", ".."}
            or ".." in task_id
        ):
            raise ValueError(f"unsafe task id in {source}: {task_id!r}")
        if task_id in seen:
            duplicates.append(task_id)
            continue
        seen.add(task_id)
        ids.append(task_id)
    if duplicates:
        raise ValueError(
            "duplicate task ids in " + source + ": " + ", ".join(sorted(set(duplicates)))
        )
    if not ids:
        raise ValueError(f"empty task id manifest: {source}")
    return ids


def normalize_online_task_ids(
    raw_task_ids: Iterable[Any],
    *,
    coverage: str | None = None,
    source: str = "<memory>",
) -> dict[str, Any]:
    """Validate full official Online-Mind2Web coverage (300 unique task ids)."""
    ids = _normalize_any_task_ids(raw_task_ids, source=source)
    if coverage not in (None, "auto"):
        alias = _COVERAGE_ALIASES.get(str(coverage))
        if alias is None:
            raise ValueError(f"unknown Online-Mind2Web coverage: {coverage!r}")
        if alias != "full_300":
            raise ValueError(f"Online-Mind2Web official coverage must be full_300, got {coverage!r}")
    if len(ids) != ONLINE_MIND2WEB_TASK_COUNT:
        raise ValueError(
            f"official Online-Mind2Web requires exactly {ONLINE_MIND2WEB_TASK_COUNT} "
            f"unique task ids; got {len(ids)} in {source}"
        )
    return {
        "coverage": "full_300",
        "task_count": len(ids),
        "task_ids": ids,
        "source": source,
    }


def _parse_task_manifest_file(path: Path) -> list[Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if path.suffix == ".json":
        data = json.loads(text)
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("task_ids", "tasks", "full_task_ids"):
                value = data.get(key)
                if isinstance(value, list):
                    return value
                if isinstance(value, dict):
                    return list(value.keys())
            raise ValueError(f"task manifest JSON missing task_ids/tasks list: {path}")
        raise ValueError(f"unsupported task manifest JSON: {path}")
    return [line.strip() for line in text.splitlines() if line.strip()]


def build_online_shard_plan(
    task_ids: Iterable[str],
    *,
    coverage: str | None = None,
    shard_count: int = ONLINE_MIND2WEB_SHARD_COUNT,
    shard_size: int = ONLINE_MIND2WEB_SHARD_SIZE,
    source: str = "<memory>",
) -> dict[str, Any]:
    """Split the 300 official ids deterministically into 6 shards of 50."""
    info = normalize_online_task_ids(task_ids, coverage=coverage, source=source)
    ids = list(info["task_ids"])
    if shard_count != ONLINE_MIND2WEB_SHARD_COUNT:
        raise ValueError(
            f"Online-Mind2Web official plan requires {ONLINE_MIND2WEB_SHARD_COUNT} shards"
        )
    if shard_size != ONLINE_MIND2WEB_SHARD_SIZE:
        raise ValueError(
            f"Online-Mind2Web official shard size must be {ONLINE_MIND2WEB_SHARD_SIZE}"
        )
    if len(ids) != shard_count * shard_size:
        raise ValueError(
            f"{len(ids)} tasks do not fill {shard_count} shards x {shard_size} tasks"
        )
    shards: list[dict[str, Any]] = []
    for index in range(shard_count):
        chunk = ids[index * shard_size : (index + 1) * shard_size]
        shards.append(
            {
                "shard_index": index,
                "shard_number": index + 1,
                "shard_id": f"shard-{index + 1:02d}",
                "task_count": len(chunk),
                "task_ids": chunk,
            }
        )
    return {
        "schema": ONLINE_MIND2WEB_SHARD_PLAN_SCHEMA,
        "suite": "online-mind2web",
        "coverage": "full_300",
        "task_count": len(ids),
        "shard_count": shard_count,
        "shard_size": shard_size,
        "split_policy": "deterministic 6 shards x 50 tasks",
        "shards": shards,
    }


def validate_online_shard_plan(
    shard_plan: dict[str, Any] | list[dict[str, Any]],
    task_ids: Iterable[str],
    *,
    shard_count: int = ONLINE_MIND2WEB_SHARD_COUNT,
    shard_size: int = ONLINE_MIND2WEB_SHARD_SIZE,
) -> list[str]:
    errors: list[str] = []
    shards = shard_plan.get("shards") if isinstance(shard_plan, dict) else shard_plan
    if not isinstance(shards, list):
        return ["shard plan missing shards list"]
    if len(shards) != shard_count:
        errors.append(f"expected {shard_count} shards, got {len(shards)}")
    expected = [str(task_id) for task_id in task_ids]
    expected_set = set(expected)
    if len(expected_set) != len(expected):
        errors.append("expected task_ids contain duplicates")
    flattened: list[str] = []
    for index, shard in enumerate(shards):
        if not isinstance(shard, dict):
            errors.append(f"shard {index} is not an object")
            continue
        rows = shard.get("task_ids")
        if not isinstance(rows, list):
            errors.append(f"shard {index} missing task_ids list")
            continue
        if len(rows) != shard_size:
            errors.append(
                f"shard {index} has {len(rows)} tasks (expected {shard_size})"
            )
        for row in rows:
            flattened.append(str(row))
    if len(flattened) != len(set(flattened)):
        errors.append("shard plan contains duplicate task ids")
    if set(flattened) != expected_set:
        missing = sorted(expected_set - set(flattened))
        extra = sorted(set(flattened) - expected_set)
        if missing:
            errors.append(f"shard plan missing tasks: {', '.join(missing[:10])}")
        if extra:
            errors.append(f"shard plan has unexpected tasks: {', '.join(extra[:10])}")
    return errors


def load_online_official_task_manifest(
    path: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"official Online-Mind2Web task manifest not found: {source}")
    raw = _parse_task_manifest_file(source)
    info = normalize_online_task_ids(raw, coverage=coverage, source=str(source))
    shard_plan = build_online_shard_plan(
        info["task_ids"], coverage=info["coverage"], source=str(source)
    )
    return {
        "schema": ONLINE_MIND2WEB_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "online-mind2web",
        "official": True,
        "scope": info["coverage"],
        "coverage": info["coverage"],
        "task_count": info["task_count"],
        "task_ids": info["task_ids"],
        "source": str(source),
        "source_sha256": sha256_file(source),
        "shard_plan": shard_plan,
    }


def prepare_online_official_task_manifest(
    source_path: Path | str,
    run_dir: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    """Validate a supplied 300-task manifest and write task_ids/shard_plan."""
    manifest = load_online_official_task_manifest(source_path, coverage=coverage)
    root = Path(run_dir)
    task_ids_document = {
        "schema": ONLINE_MIND2WEB_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "online-mind2web",
        "official": True,
        "coverage": manifest["coverage"],
        "scope": manifest["coverage"],
        "task_count": manifest["task_count"],
        "task_ids": manifest["task_ids"],
        "source": manifest["source"],
        "source_sha256": manifest["source_sha256"],
        "prepared_at": _now(),
    }
    atomic_write_json(root / "task_ids.json", task_ids_document)
    atomic_write_json(root / "shard_plan.json", manifest["shard_plan"])
    manifest["task_ids_path"] = str(root / "task_ids.json")
    manifest["shard_plan_path"] = str(root / "shard_plan.json")
    manifest["task_ids_sha256"] = sha256_file(root / "task_ids.json")
    manifest["shard_plan_sha256"] = sha256_file(root / "shard_plan.json")
    return manifest


def load_run_online_official_task_manifest(
    run_dir: Path | str,
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    root = Path(run_dir)
    task_ids_path = root / "task_ids.json"
    if not task_ids_path.is_file():
        raise ValueError(
            f"official task manifest not prepared: {task_ids_path} is missing; "
            "run prepare_online_official_task_manifest() with the 300 official ids"
        )
    document = json.loads(task_ids_path.read_text(encoding="utf-8"))
    if isinstance(document, dict) and document.get("official") is False:
        raise ValueError("task_ids.json is marked official=false; not official coverage")
    raw = document.get("task_ids") if isinstance(document, dict) else document
    if not isinstance(raw, list):
        raise ValueError(f"task_ids.json missing task_ids list: {task_ids_path}")
    info = normalize_online_task_ids(raw, coverage=coverage, source=str(task_ids_path))
    shard_path = root / "shard_plan.json"
    if shard_path.is_file():
        shard_plan = json.loads(shard_path.read_text(encoding="utf-8"))
        errors = validate_online_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid shard_plan.json: " + "; ".join(errors))
    else:
        shard_plan = build_online_shard_plan(
            info["task_ids"], coverage=info["coverage"], source=str(task_ids_path)
        )
        errors = validate_online_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid derived shard plan: " + "; ".join(errors))
    return {
        "schema": ONLINE_MIND2WEB_OFFICIAL_MANIFEST_SCHEMA,
        "suite": "online-mind2web",
        "official": True,
        "scope": info["coverage"],
        "coverage": info["coverage"],
        "task_count": info["task_count"],
        "task_ids": info["task_ids"],
        "source": str(task_ids_path),
        "source_sha256": sha256_file(task_ids_path),
        "shard_plan": shard_plan,
        "shard_plan_path": str(shard_path) if shard_path.is_file() else None,
        "shard_plan_sha256": sha256_file(shard_path) if shard_path.is_file() else None,
    }


def load_online_catalog_task_ids() -> list[str]:
    """Load the 300 public task ids from the local task catalog."""
    path = REPO_ROOT / "suites" / "online-mind2web" / "task_catalog.json"
    if not path.is_file():
        raise ValueError(f"Online-Mind2Web task catalog not found: {path}")
    document = json.loads(path.read_text(encoding="utf-8"))
    rows = document.get("tasks") if isinstance(document, dict) else document
    if not isinstance(rows, list):
        raise ValueError(f"Online-Mind2Web task catalog missing tasks list: {path}")
    return normalize_online_task_ids(rows, source=str(path))["task_ids"]


# ---------------------------------------------------------------------------
# Expected human reference lengths
# ---------------------------------------------------------------------------


def _coerce_reference_length(value: Any, context: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{context}: reference_length must be an integer >= 1")
    if isinstance(value, int):
        number = value
    elif isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
    else:
        raise ValueError(f"{context}: reference_length must be an integer >= 1, got {value!r}")
    if number < 1:
        raise ValueError(f"{context}: reference_length must be >= 1, got {number}")
    return number


def _validate_task_id_value(value: Any, context: str) -> str:
    task_id = str(value)
    if (
        not task_id
        or task_id != task_id.strip()
        or "/" in task_id
        or "\\" in task_id
        or task_id in {".", ".."}
        or ".." in task_id
    ):
        raise ValueError(f"{context}: unsafe task_id {task_id!r}")
    return task_id


def _extract_reference_lengths(data: Any, source: str) -> dict[str, int]:
    mapping: dict[str, int] = {}
    if isinstance(data, dict):
        for key in ("reference_lengths", "tasks", "matches", "records", "items", "data"):
            if key in data:
                nested = _extract_reference_lengths(data[key], f"{source}.{key}")
                if nested:
                    return nested
        for raw_id, value in data.items():
            if isinstance(value, dict):
                length = None
                for field in ("reference_length", "expected_reference_length", "human_reference_length"):
                    if field in value:
                        length = value[field]
                        break
                if length is None:
                    continue
                task_id = _validate_task_id_value(raw_id, source)
                mapping[task_id] = _coerce_reference_length(
                    length, f"{source}.{task_id}"
                )
            elif isinstance(value, (int, str)) and not isinstance(value, bool):
                task_id = _validate_task_id_value(raw_id, source)
                mapping[task_id] = _coerce_reference_length(
                    value, f"{source}.{task_id}"
                )
        return mapping
    if isinstance(data, list):
        for index, item in enumerate(data):
            if not isinstance(item, dict):
                raise ValueError(f"{source}[{index}]: expected object, got {type(item).__name__}")
            length = None
            for field in ("reference_length", "expected_reference_length", "human_reference_length"):
                if field in item and item.get(field) is not None:
                    length = item[field]
                    break
            if length is None:
                # e.g. reference_length_matches_v1.json rows without official length
                continue
            raw_id = item.get("task_id") or item.get("id")
            if raw_id is None:
                raise ValueError(f"{source}[{index}]: reference_length entry missing task_id")
            task_id = _validate_task_id_value(raw_id, f"{source}[{index}]")
            mapping[task_id] = _coerce_reference_length(
                length, f"{source}[{index}].{task_id}"
            )
        return mapping
    raise ValueError(f"{source}: unsupported reference length document type {type(data).__name__}")


def load_online_reference_lengths(path: Path | str) -> dict[str, int]:
    """Load expected human reference lengths from JSON/JSONL.

    Accepts a ``{task_id: length}`` mapping, a list of
    ``{task_id, reference_length}`` objects, or wrappers such as
    ``reference_lengths`` / ``tasks`` / ``matches``.  Approximate
    ``source_reference_length`` fields are never treated as official human
    reference lengths.
    """
    source = Path(path)
    if not source.is_file():
        raise ValueError(f"expected reference lengths file not found: {source}")
    text = source.read_text(encoding="utf-8")
    if not text.strip():
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        rows: list[Any] = []
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{source}:{lineno}: invalid JSON: {exc}") from exc
        data = rows
    mapping = _extract_reference_lengths(data, str(source))
    if data and not mapping:
        raise ValueError(
            f"{source}: no expected reference_length entries found "
            "(source_reference_length is not an official human reference length)"
        )
    return mapping


def resolve_online_reference_lengths(
    *,
    explicit: dict[str, Any] | str | Path | None = None,
    env: dict[str, str] | None = None,
    manifest: dict[str, Any] | None = None,
    store: RunStore | None = None,
) -> dict[str, int]:
    """Resolve expected reference lengths: explicit > env path > manifest."""
    environment = dict(env) if env is not None else dict(os.environ)
    mapping: dict[str, int] = {}
    if manifest is None and store is not None and store.manifest_path.is_file():
        try:
            manifest = store.load_manifest()
        except (OSError, json.JSONDecodeError):
            manifest = None
    if isinstance(manifest, dict):
        for candidate in (
            manifest.get("expected_reference_lengths"),
            (manifest.get("dataset") or {}).get("reference_lengths")
            if isinstance(manifest.get("dataset"), dict)
            else None,
        ):
            if isinstance(candidate, dict):
                mapping.update(
                    _extract_reference_lengths(candidate, "run_manifest.expected_reference_lengths")
                )
    env_path = environment.get(ONLINE_REFERENCE_LENGTHS_ENV)
    if env_path:
        mapping.update(load_online_reference_lengths(env_path))
    if explicit is not None:
        if isinstance(explicit, dict):
            mapping.update(
                _extract_reference_lengths(explicit, "explicit_expected_reference_lengths")
            )
        else:
            mapping.update(load_online_reference_lengths(explicit))
    return mapping


# ---------------------------------------------------------------------------
# Raw WebJudge output parsing / aggregation
# ---------------------------------------------------------------------------


def _resolve_webjudge_output_file(
    path: Path | str,
    *,
    mode: str,
    model: str,
    score_threshold: int,
) -> Path:
    source = Path(path)
    if source.is_file():
        return source
    if source.is_dir():
        expected = source / online_webjudge_output_filename(
            mode=mode, model=model, score_threshold=score_threshold
        )
        if expected.is_file():
            return expected
        candidates = sorted(
            item
            for item in source.iterdir()
            if item.is_file()
            and (
                "auto_eval_results" in item.name
                or item.suffix == ".jsonl"
                or item.suffix == ".json"
            )
            and item.name != "scorer_invocation.json"
        )
        if len(candidates) == 1:
            return candidates[0]
        if candidates:
            preferred = [
                item for item in candidates if "auto_eval_results" in item.name
            ]
            if len(preferred) == 1:
                return preferred[0]
            raise ValueError(
                f"ambiguous WebJudge output files in {source}: "
                + ", ".join(item.name for item in candidates[:10])
            )
        raise ValueError(
            f"WebJudge output file not found in {source}; expected {expected.name}"
        )
    raise ValueError(f"WebJudge output path not found: {source}")


def _read_raw_records(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"WebJudge output file is empty: {path}")
    data: Any = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    records: list[dict[str, Any]] = []
    if data is not None:
        if isinstance(data, list):
            records = data
        elif isinstance(data, dict):
            if isinstance(data.get("results"), list):
                records = data["results"]
            elif "task_id" in data:
                records = [data]
            elif data and all(isinstance(value, dict) for value in data.values()):
                for key, value in data.items():
                    record = dict(value)
                    record.setdefault("task_id", key)
                    records.append(record)
            else:
                raise ValueError(f"unsupported WebJudge output JSON object: {path}")
        else:
            raise ValueError(f"unsupported WebJudge output JSON: {path}")
    else:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: invalid JSONL record: {exc}") from exc
            if not isinstance(item, dict):
                raise ValueError(f"{path}:{lineno}: record must be a JSON object")
            records.append(item)
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"{path}: record {index} must be a JSON object")
    return records


def _normalize_predicted_label(record: dict[str, Any], context: str) -> int:
    if "predicted_label" not in record:
        raise ValueError(f"{context}: missing predicted_label")
    value = record.get("predicted_label")
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return int(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return int(value)
    if isinstance(value, str) and value.strip().lower() in {"0", "1"}:
        return int(value.strip())
    raise ValueError(f"{context}: predicted_label must be 0/1, got {value!r}")


def _parse_records_report(
    records: list[dict[str, Any]],
    *,
    expected_task_ids: Iterable[str],
    output_path: Path | str | None,
    output_sha256: str | None,
    mode: str,
    model: str,
    score_threshold: int,
    source_outputs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    expected_ids = _normalize_any_task_ids(expected_task_ids, source="expected_task_ids")
    expected_set = set(expected_ids)
    labels: dict[str, int] = {}
    errors: list[str] = []
    for index, record in enumerate(records):
        task_id = record.get("task_id")
        if not isinstance(task_id, str) or not task_id.strip():
            errors.append(f"record {index}: missing task_id")
            continue
        task_id = task_id.strip()
        if task_id in labels:
            errors.append(f"duplicate task_id {task_id!r} in raw output")
            continue
        try:
            label = _normalize_predicted_label(record, f"task {task_id}")
        except ValueError as exc:
            errors.append(str(exc))
            continue
        labels[task_id] = label
    missing = sorted(expected_set - set(labels))
    extra = sorted(set(labels) - expected_set)
    if missing:
        errors.append(
            f"raw output missing {len(missing)} expected task(s): "
            + ", ".join(missing[:10])
        )
    if extra:
        errors.append(
            f"raw output contains {len(extra)} unexpected task(s): "
            + ", ".join(extra[:10])
        )
    if errors:
        raise ValueError("invalid Online-Mind2Web WebJudge output: " + "; ".join(errors[:20]))
    success_count = sum(labels.values())
    task_count = len(expected_ids)
    success_rate = success_count / task_count
    average_sr = round(success_rate * 100.0, 6)
    metrics = {
        "average_sr": average_sr,
        "success_rate": round(success_rate, 6),
        "success_count": success_count,
        "task_count": task_count,
        "score_threshold": score_threshold,
        "mode": mode,
        "model": model,
    }
    report: dict[str, Any] = {
        "schema": ONLINE_MIND2WEB_WEBJUDGE_OUTPUT_SCHEMA,
        "output_path": str(output_path) if output_path is not None else None,
        "output_sha256": output_sha256,
        "task_count": task_count,
        "expected_task_count": len(expected_ids),
        "predicted_labels": {task_id: labels[task_id] for task_id in expected_ids},
        "success_count": success_count,
        "success_rate": round(success_rate, 6),
        "average_sr": average_sr,
        "metrics": metrics,
        "records": records,
    }
    if source_outputs is not None:
        report["source_outputs"] = source_outputs
    return report


def parse_online_mind2web_webjudge_output(
    output_path: Path | str,
    *,
    expected_task_ids: Iterable[str],
    mode: str = ONLINE_MIND2WEB_MODE,
    model: str = ONLINE_MIND2WEB_JUDGE_MODEL,
    score_threshold: int = ONLINE_MIND2WEB_SCORE_THRESHOLD,
) -> dict[str, Any]:
    """Parse raw WebJudge JSON/JSONL and enforce exact task coverage."""
    file_path = _resolve_webjudge_output_file(
        output_path, mode=mode, model=model, score_threshold=score_threshold
    )
    records = _read_raw_records(file_path)
    return _parse_records_report(
        records,
        expected_task_ids=expected_task_ids,
        output_path=file_path,
        output_sha256=sha256_file(file_path),
        mode=mode,
        model=model,
        score_threshold=score_threshold,
        source_outputs=[
            {
                "path": str(file_path),
                "sha256": sha256_file(file_path),
                "record_count": len(records),
            }
        ],
    )


def _collect_webjudge_output_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root]
    if not root.is_dir():
        return []
    files: list[Path] = []
    for item in sorted(root.rglob("*")):
        if not item.is_file():
            continue
        if item.name == "scorer_invocation.json":
            continue
        if "auto_eval_results" in item.name or item.suffix == ".jsonl":
            files.append(item)
    return files


def aggregate_online_mind2web_webjudge_outputs(
    output_paths: Iterable[Path | str],
    *,
    expected_task_ids: Iterable[str],
    destination: Path | str | None = None,
    mode: str = ONLINE_MIND2WEB_MODE,
    model: str = ONLINE_MIND2WEB_JUDGE_MODEL,
    score_threshold: int = ONLINE_MIND2WEB_SCORE_THRESHOLD,
) -> dict[str, Any]:
    """Aggregate raw shard JSON/JSONL outputs and enforce exact coverage.

    Raw records are preserved verbatim.  Duplicate or missing tasks fail
    closed; a subset is never accepted as full official coverage.
    """
    files: list[Path] = []
    for path in output_paths:
        candidate = Path(path)
        if candidate.is_file():
            files.append(candidate)
        elif candidate.is_dir():
            files.extend(_collect_webjudge_output_files(candidate))
        else:
            raise ValueError(f"WebJudge output path not found: {candidate}")
    files = sorted(dict.fromkeys(files))
    if not files:
        raise ValueError("no raw WebJudge output files found to aggregate")
    all_records: list[dict[str, Any]] = []
    source_outputs: list[dict[str, Any]] = []
    for file_path in files:
        records = _read_raw_records(file_path)
        all_records.extend(records)
        source_outputs.append(
            {
                "path": str(file_path),
                "sha256": sha256_file(file_path),
                "record_count": len(records),
            }
        )
    canonical = "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        for record in sorted(all_records, key=lambda item: str(item.get("task_id") or ""))
    )
    output_path: Path | None = None
    output_sha256 = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    if destination is not None:
        output_path = Path(destination)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = output_path.with_name(output_path.name + ".tmp")
        temporary.write_text(canonical, encoding="utf-8", newline="\n")
        os.replace(temporary, output_path)
        output_sha256 = sha256_file(output_path)
    return _parse_records_report(
        all_records,
        expected_task_ids=expected_task_ids,
        output_path=output_path,
        output_sha256=output_sha256,
        mode=mode,
        model=model,
        score_threshold=score_threshold,
        source_outputs=source_outputs,
    )


# ---------------------------------------------------------------------------
# Official task manifest / artifacts / prerequisite gate
# ---------------------------------------------------------------------------


def _official_manifest_from_store(
    store: RunStore,
    manifest: dict[str, Any],
    *,
    coverage: str | None = None,
) -> dict[str, Any]:
    embedded = manifest.get("official_task_manifest")
    if isinstance(embedded, dict) and isinstance(embedded.get("task_ids"), list):
        info = normalize_online_task_ids(
            embedded["task_ids"],
            coverage=coverage or embedded.get("coverage"),
            source="run_manifest.official_task_manifest",
        )
        shard_plan = embedded.get("shard_plan")
        if not isinstance(shard_plan, dict):
            shard_plan = build_online_shard_plan(
                info["task_ids"], coverage=info["coverage"], source="run_manifest"
            )
        errors = validate_online_shard_plan(shard_plan, info["task_ids"])
        if errors:
            raise ValueError("invalid embedded shard plan: " + "; ".join(errors))
        return {
            "schema": ONLINE_MIND2WEB_OFFICIAL_MANIFEST_SCHEMA,
            "suite": "online-mind2web",
            "official": True,
            "scope": info["coverage"],
            "coverage": info["coverage"],
            "task_count": info["task_count"],
            "task_ids": info["task_ids"],
            "source": "run_manifest.official_task_manifest",
            "source_sha256": embedded.get("source_sha256"),
            "shard_plan": shard_plan,
        }
    return load_run_online_official_task_manifest(store.root, coverage=coverage)


def validate_online_run_artifacts(
    trajectories_root: Path | str,
    task_ids: Iterable[str],
    *,
    expected_reference_lengths: dict[str, int] | None = None,
    require_expected_reference_lengths: bool = False,
) -> dict[str, Any]:
    """Validate every ``trajectories/<task>/result.json`` + screenshots."""
    root = Path(trajectories_root)
    ids = _normalize_any_task_ids(task_ids, source="artifact task_ids")
    lengths = expected_reference_lengths or {}
    errors: list[str] = []
    missing: list[str] = []
    invalid: list[str] = []
    tasks: dict[str, dict[str, Any]] = {}
    for task_id in ids:
        result_path = root / task_id / "result.json"
        expected_length = lengths.get(task_id)
        if require_expected_reference_lengths and expected_length is None:
            errors.append(
                f"task {task_id}: expected human reference length missing"
            )
            invalid.append(task_id)
            tasks[task_id] = {
                "valid": False,
                "result_path": str(result_path),
                "errors": ["expected reference_length missing"],
            }
            continue
        if not result_path.is_file():
            missing.append(str(result_path))
            errors.append(f"task {task_id}: result.json not found: {result_path}")
            invalid.append(task_id)
            tasks[task_id] = {
                "valid": False,
                "result_path": str(result_path),
                "errors": ["result.json not found"],
            }
            continue
        report = validate_online_mind2web_artifact(
            task_id,
            result_path,
            expected_reference_length=expected_length,
        )
        tasks[task_id] = report
        if not report.get("valid"):
            invalid.append(task_id)
            errors.append(
                f"task {task_id}: " + "; ".join(report.get("errors") or ["invalid artifact"])
            )
    ok = bool(ids and not errors and not missing and not invalid and all(
        tasks[task_id].get("valid") for task_id in ids
    ))
    return {
        "schema": "online_mind2web_artifact_coverage_v1",
        "ok": ok,
        "task_count": len(ids),
        "trajectories_root": str(root),
        "missing": missing,
        "invalid": invalid,
        "errors": errors,
        "tasks": tasks,
    }


def collect_online_evidence_hashes(
    trajectories_root: Path | str,
    task_ids: Iterable[str],
) -> dict[str, Any]:
    root = Path(trajectories_root)
    ids = _normalize_any_task_ids(task_ids, source="evidence task_ids")
    files: dict[str, dict[str, Any]] = {}
    missing: list[str] = []

    def _add(label: str, path: Path) -> None:
        if not path.is_file():
            missing.append(str(path))
            return
        files[label] = {
            "path": str(path),
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }

    for task_id in ids:
        task_dir = root / task_id
        result_path = task_dir / "result.json"
        _add(f"trajectories/{task_id}/result.json", result_path)
        if not result_path.is_file():
            continue
        try:
            document = json.loads(result_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        history = document.get("action_history") if isinstance(document, dict) else None
        if not isinstance(history, list):
            continue
        for step in history:
            if not isinstance(step, dict):
                continue
            screenshot = step.get("screenshot")
            if isinstance(screenshot, str) and screenshot:
                _add(
                    f"trajectories/{task_id}/trajectory/{screenshot}",
                    task_dir / "trajectory" / screenshot,
                )
    return {"ok": not missing, "files": files, "missing": missing}


def check_online_mind2web_official_prerequisites(
    store: RunStore,
    *,
    task_ids: Iterable[str] | None = None,
    agent_name: str | None = None,
    env: dict[str, str] | None = None,
    upstream_root: Path | str | None = None,
    repo_root: Path | str | None = None,
    expected_reference_lengths: dict[str, Any] | str | Path | None = None,
    require_reference_lengths: bool = True,
    require_clean_egress: bool = True,
    require_benchmark_clean: bool = True,
    require_full_coverage: bool = False,
    coverage: str | None = None,
    clean_egress_ok: bool | None = None,
) -> dict[str, Any]:
    """Fail-closed prerequisite report for official Online-Mind2Web scoring."""
    environment = dict(env) if env is not None else dict(os.environ)
    errors: list[str] = []
    checks: dict[str, Any] = {}
    report: dict[str, Any] = {
        "schema": "online_mind2web_official_prerequisite_gate_v1",
        "passed": False,
        "ok": False,
        "reason": None,
        "errors": errors,
        "checks": checks,
        "task_ids": [],
        "task_count": 0,
        "coverage": None,
        "agent_name": agent_name,
        "reference_lengths_complete": False,
    }
    manifest: dict[str, Any] | None = None
    if not store.manifest_path.is_file():
        errors.append(f"run manifest missing: {store.manifest_path}")
    else:
        try:
            manifest = store.load_manifest()
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"run manifest unreadable: {exc}")
    pin = suite_pin("online-mind2web")
    if manifest is not None:
        checks["suite"] = manifest.get("suite") == "online-mind2web"
        if manifest.get("suite") != "online-mind2web":
            errors.append(
                f"run suite is {manifest.get('suite')!r}, expected 'online-mind2web'"
            )
        if manifest.get("track") != "official_candidate":
            errors.append(
                f"run track is {manifest.get('track')!r}, expected 'official_candidate'"
            )
        audit_passed = manifest.get("audit_passed") is True
        checks["audit_passed"] = audit_passed
        if not audit_passed:
            errors.append(
                "bootstrap audit_passed is not true; run bootstrap and resolve gaps first"
            )
        judge = manifest.get("judge") if isinstance(manifest.get("judge"), dict) else {}
        judge_model = judge.get("model")
        checks["judge_model"] = judge_model
        if not judge_model:
            errors.append("manifest judge.model is missing")
        elif judge_model in RETIRED_JUDGES:
            errors.append(f"manifest judge model {judge_model!r} is retired")
        elif judge_model != RECOMMENDED_JUDGE:
            errors.append(
                f"manifest judge model {judge_model!r} != recommended "
                f"{RECOMMENDED_JUDGE!r} for official Online-Mind2Web"
            )
        reference_date = manifest.get("eval_reference_date")
        checks["eval_reference_date"] = reference_date
        if not reference_date:
            errors.append("eval_reference_date is missing")
        code = manifest.get("code") if isinstance(manifest.get("code"), dict) else {}
        manifest_upstream_commit = code.get("upstream_commit")
        checks["upstream_commit_matches_pin"] = manifest_upstream_commit == pin["commit"]
        if manifest_upstream_commit != pin["commit"]:
            errors.append(
                f"manifest upstream_commit {manifest_upstream_commit!r} != pin {pin['commit']}"
            )
        dataset = manifest.get("dataset") if isinstance(manifest.get("dataset"), dict) else {}
        revision = dataset.get("revision")
        revision_must_be_resolved = bool(dataset.get("revision_must_be_resolved"))
        checks["dataset_revision"] = {
            "hf_repo": dataset.get("hf_repo"),
            "revision": revision,
            "revision_must_be_resolved": revision_must_be_resolved,
            "source": dataset.get("revision_source"),
        }
        if not revision or revision_must_be_resolved:
            errors.append(
                "dataset revision unresolved (revision_must_be_resolved=true); "
                f"set {ONLINE_MIND2WEB_REVISION_ENV} or pass dataset_revision"
            )
        if dataset.get("hf_repo") and dataset.get("hf_repo") != pin["dataset"]:
            errors.append(
                f"manifest dataset hf_repo {dataset.get('hf_repo')!r} != pin {pin['dataset']}"
            )
        if agent_name is None:
            agent = manifest.get("agent") if isinstance(manifest.get("agent"), dict) else {}
            agent_name = agent.get("name")
        report["agent_name"] = agent_name

    official_manifest: dict[str, Any] | None = None
    if manifest is not None:
        try:
            official_manifest = _official_manifest_from_store(
                store, manifest, coverage=coverage
            )
        except ValueError as exc:
            errors.append(str(exc))
    if official_manifest is not None:
        all_ids = official_manifest["task_ids"]
        checks["coverage"] = official_manifest["coverage"]
        checks["task_count"] = official_manifest["task_count"]
        report["coverage"] = official_manifest["coverage"]
        if task_ids is None:
            selected = list(all_ids)
        else:
            selected = [str(task_id) for task_id in task_ids]
            if not selected:
                errors.append("no task ids selected for scoring")
            if len(set(selected)) != len(selected):
                errors.append("selected task ids contain duplicates")
            unknown = [task_id for task_id in selected if task_id not in set(all_ids)]
            if unknown:
                errors.append(
                    f"selected task ids not in official manifest: {', '.join(unknown[:10])}"
                )
        if require_full_coverage and set(selected) != set(all_ids):
            errors.append(
                "official finalization requires the full 300-task manifest coverage; "
                f"got {len(set(selected))} unique task(s)"
            )
        report["task_ids"] = selected
        report["task_count"] = len(selected)
        shard_errors = validate_online_shard_plan(
            official_manifest["shard_plan"], all_ids
        )
        checks["shard_plan_valid"] = not shard_errors
        if shard_errors:
            errors.append("invalid 6-shard x 50 plan: " + "; ".join(shard_errors))
        try:
            resolved_lengths = resolve_online_reference_lengths(
                explicit=expected_reference_lengths,
                env=environment,
                manifest=manifest,
            )
        except (OSError, ValueError) as exc:
            resolved_lengths = {}
            errors.append(f"expected reference lengths invalid: {exc}")
        missing_lengths = [task_id for task_id in selected if task_id not in resolved_lengths]
        reference_complete = bool(resolved_lengths) and not missing_lengths
        checks["reference_lengths"] = {
            "provided": bool(resolved_lengths),
            "count": len(resolved_lengths),
            "missing_count": len(missing_lengths),
            "complete": reference_complete,
        }
        report["reference_lengths_complete"] = reference_complete
        report["expected_reference_lengths_count"] = len(resolved_lengths)
        if require_reference_lengths:
            if not resolved_lengths:
                errors.append(
                    "expected human reference lengths missing; official coverage incomplete "
                    f"(set {ONLINE_REFERENCE_LENGTHS_ENV} or manifest expected_reference_lengths)"
                )
            elif missing_lengths:
                errors.append(
                    f"expected reference lengths missing for {len(missing_lengths)} task(s): "
                    + ", ".join(missing_lengths[:10])
                )
        missing_env = [name for name in ("OPENAI_API_KEY",) if not environment.get(name)]
        checks["env_present"] = {"OPENAI_API_KEY": bool(environment.get("OPENAI_API_KEY"))}
        if missing_env:
            errors.append("missing required environment: " + ", ".join(missing_env))
        if upstream_root is None:
            pin_evidence = code.get("upstream_pin_evidence") if manifest else None
            if isinstance(pin_evidence, dict) and pin_evidence.get("checkout"):
                upstream_root = pin_evidence["checkout"]
        if upstream_root is None:
            upstream_root = environment.get("BENCHLOOP_ONLINE_MIND2WEB_ROOT")
        if upstream_root is None:
            upstream_root = (
                "/content/work/Online-Mind2Web"
                if os.name != "nt"
                else "C:\\Users\\HP\\bench\\Online-Mind2Web"
            )
        pin_report = verify_upstream_pin(upstream_root, pin["commit"])
        entrypoint = Path(upstream_root) / "src" / "run.py"
        checks["upstream_pin"] = {
            "ok": bool(pin_report.get("ok")),
            "verified": bool(pin_report.get("verified")),
            "clean": bool(pin_report.get("clean")),
            "head": pin_report.get("head"),
            "expected_commit": pin["commit"],
            "root": str(upstream_root),
            "reason": pin_report.get("reason"),
            "entrypoint_exists": entrypoint.is_file(),
        }
        report["upstream_pin"] = pin_report
        if not pin_report.get("ok"):
            errors.append(str(pin_report.get("reason") or "upstream pin verification failed"))
        if not entrypoint.is_file():
            errors.append(f"upstream scorer entrypoint not found: {entrypoint}")
        readiness = online_clean_egress_readiness(
            env=environment, explicit=clean_egress_ok
        )
        report["clean_egress"] = readiness
        checks["clean_egress_ok"] = readiness["clean_egress_ok"]
        if require_clean_egress and not readiness["clean_egress_ok"]:
            errors.append(
                "clean egress/live-web readiness not confirmed; set "
                f"{ONLINE_CLEAN_EGRESS_ENV}=1 or pass clean_egress_ok=True "
                "after verifying clean egress (no probe performed)"
            )
        if require_benchmark_clean:
            repo = benchmark_repo_state(repo_root)
            report["benchmark_repo"] = repo
            checks["benchmark_repo_clean"] = bool(repo.get("clean"))
            if not repo.get("clean"):
                errors.append(
                    "benchmark repo is not a clean git worktree; commit/approve changes "
                    "before official scoring"
                )
            manifest_commit = code.get("benchmark_commit") if manifest else None
            checks["benchmark_commit"] = {
                "manifest": manifest_commit,
                "current": repo.get("head"),
                "matches": bool(
                    manifest_commit
                    and manifest_commit != "unknown"
                    and repo.get("head")
                    and manifest_commit == repo.get("head")
                ),
            }
            if repo.get("clean") and not checks["benchmark_commit"]["matches"]:
                errors.append(
                    f"manifest benchmark_commit {manifest_commit!r} does not match clean "
                    f"HEAD {repo.get('head')!r}"
                )
    report["passed"] = bool(not errors)
    report["ok"] = report["passed"]
    report["reason"] = errors[0] if errors else "official Online-Mind2Web prerequisites verified"
    return report


def _update_official_loop_state(
    store: RunStore,
    *,
    promoted: bool,
    blocked: bool,
    reason: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    manifest = store.load_manifest()
    loop = dict(manifest.get("official_loop_r") or {})
    loop.update(
        {
            "tier": "OFFICIAL_LOOP_R",
            "promoted": bool(promoted),
            "blocked": bool(blocked),
            "reason": reason,
        }
    )
    fields: dict[str, Any] = {
        "official_candidate": True,
        "official": bool(promoted),
        "promoted": bool(promoted),
        "official_loop_r": loop,
        "official_loop_r_blocked": bool(blocked),
    }
    if extra:
        fields.update(extra)
    return store.update_manifest(**fields)


def _resolve_finalize_raw_output(
    store: RunStore,
    raw_output_path: Path | str | None,
    *,
    expected_task_ids: list[str],
    persist: bool = False,
) -> dict[str, Any]:
    combined = store.root / "scorer" / "online_webjudge_raw.jsonl"
    destination = combined if persist else None
    if raw_output_path is not None:
        source = Path(raw_output_path)
        if source.is_file():
            return parse_online_mind2web_webjudge_output(
                source, expected_task_ids=expected_task_ids
            )
        if source.is_dir():
            files = _collect_webjudge_output_files(source)
            if not files:
                raise ValueError(f"no raw WebJudge output files found in {source}")
            if len(files) == 1:
                return parse_online_mind2web_webjudge_output(
                    files[0], expected_task_ids=expected_task_ids
                )
            return aggregate_online_mind2web_webjudge_outputs(
                files, expected_task_ids=expected_task_ids, destination=destination
            )
        raise ValueError(f"raw WebJudge output not found: {source}")
    if combined.is_file():
        return parse_online_mind2web_webjudge_output(
            combined, expected_task_ids=expected_task_ids
        )
    candidates = _collect_webjudge_output_files(store.root / "scorer" / "online_webjudge")
    if not candidates:
        candidates = _collect_webjudge_output_files(
            store.root / "scorer" / "online_official_output"
        )
    if not candidates:
        raise ValueError(
            "official raw WebJudge output not found under scorer/online_webjudge "
            "(run the official scorer or pass raw_output_path)"
        )
    if len(candidates) == 1:
        return parse_online_mind2web_webjudge_output(
            candidates[0], expected_task_ids=expected_task_ids
        )
    return aggregate_online_mind2web_webjudge_outputs(
        candidates,
        expected_task_ids=expected_task_ids,
        destination=destination,
    )


def finalize_online_mind2web_official_run(
    store: RunStore,
    *,
    agent_name: str | None = None,
    trajectories_root: Path | str | None = None,
    raw_output_path: Path | str | None = None,
    expected_reference_lengths: dict[str, Any] | str | Path | None = None,
    env: dict[str, str] | None = None,
    upstream_root: Path | str | None = None,
    repo_root: Path | str | None = None,
    task_ids: Iterable[str] | None = None,
    execute: bool = False,
    coverage: str | None = None,
    clean_egress_ok: bool | None = None,
) -> dict[str, Any]:
    """Validate full official output and only then record the official score.

    ``execute=False`` is a plan/dry-run: validation is reported but neither the
    evidence file nor the manifest official fields are written.
    """
    environment = dict(env) if env is not None else dict(os.environ)
    manifest = store.load_manifest() if store.manifest_path.is_file() else {}
    if manifest.get("suite") != "online-mind2web":
        reason = f"run suite is {manifest.get('suite')!r}, expected 'online-mind2web'"
        if execute:
            _update_official_loop_state(
                store,
                promoted=False,
                blocked=True,
                reason=reason,
                extra={"official_blocked_reason": reason},
            )
        return {
            "recorded": False,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "blocked": "wrong_suite",
            "reason": reason,
        }
    if agent_name is None:
        agent = manifest.get("agent") if isinstance(manifest.get("agent"), dict) else {}
        agent_name = agent.get("name")
    gate = check_online_mind2web_official_prerequisites(
        store,
        task_ids=None,
        agent_name=agent_name,
        env=environment,
        upstream_root=upstream_root,
        repo_root=repo_root,
        expected_reference_lengths=expected_reference_lengths,
        require_reference_lengths=True,
        require_clean_egress=True,
        require_benchmark_clean=True,
        require_full_coverage=True,
        coverage=coverage,
        clean_egress_ok=clean_egress_ok,
    )
    blocked_reason: str | None = None
    parsed: dict[str, Any] | None = None
    evidence_hashes: dict[str, Any] | None = None
    official_manifest: dict[str, Any] | None = None
    expected_ids: list[str] = []
    resolved_lengths: dict[str, int] = {}
    if not gate.get("passed"):
        blocked_reason = f"prerequisites failed: {gate.get('reason')}"
    else:
        try:
            official_manifest = _official_manifest_from_store(
                store, manifest, coverage=coverage
            )
            expected_ids = list(official_manifest["task_ids"])
            if task_ids is not None:
                supplied = [str(task_id) for task_id in task_ids]
                if set(supplied) != set(expected_ids):
                    raise ValueError(
                        "finalize requires the full official 300-task manifest coverage; "
                        f"got {len(set(supplied))}"
                    )
            resolved_lengths = resolve_online_reference_lengths(
                explicit=expected_reference_lengths,
                env=environment,
                manifest=manifest,
            )
            missing_lengths = [
                task_id for task_id in expected_ids if task_id not in resolved_lengths
            ]
            if missing_lengths:
                raise ValueError(
                    f"expected reference lengths missing for {len(missing_lengths)} task(s)"
                )
            trajectories = (
                Path(trajectories_root)
                if trajectories_root is not None
                else store.root / "trajectories"
            )
            artifacts = validate_online_run_artifacts(
                trajectories,
                expected_ids,
                expected_reference_lengths=resolved_lengths,
                require_expected_reference_lengths=True,
            )
            if not artifacts["ok"]:
                raise ValueError(
                    "artifact validation failed: "
                    + "; ".join(artifacts["errors"][:10])
                )
            evidence_hashes = collect_online_evidence_hashes(trajectories, expected_ids)
            if not evidence_hashes["ok"]:
                raise ValueError(
                    "missing evidence files: "
                    + ", ".join(evidence_hashes["missing"][:10])
                )
            parsed = _resolve_finalize_raw_output(
                store,
                raw_output_path,
                expected_task_ids=expected_ids,
                persist=execute,
            )
        except (OSError, ValueError, KeyError) as exc:
            blocked_reason = str(exc)
    if blocked_reason:
        if execute:
            _update_official_loop_state(
                store,
                promoted=False,
                blocked=True,
                reason=blocked_reason,
                extra={
                    "official_gate": gate,
                    "official_blocked_reason": blocked_reason,
                    "official_score_metrics": None,
                },
            )
        return {
            "recorded": False,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "blocked": "official_validation_failed",
            "reason": blocked_reason,
            "gate": gate,
        }
    assert (
        parsed is not None
        and evidence_hashes is not None
        and official_manifest is not None
    )
    evidence_path = store.root / "scorer" / "online_mind2web_official_evidence.json"
    evidence_document = {
        "schema": ONLINE_MIND2WEB_EVIDENCE_SCHEMA,
        "suite": "online-mind2web",
        "run_id": manifest.get("run_id"),
        "agent_name": agent_name,
        "recorded_at": _now(),
        "coverage": official_manifest["coverage"],
        "task_count": official_manifest["task_count"],
        "metrics": parsed["metrics"],
        "raw_output_path": parsed.get("output_path"),
        "raw_output_sha256": parsed.get("output_sha256"),
        "source_outputs": parsed.get("source_outputs") or [],
        "expected_reference_lengths_count": len(resolved_lengths),
        "evidence_hashes": evidence_hashes["files"],
        "dataset": manifest.get("dataset"),
        "upstream_pin": gate.get("checks", {}).get("upstream_pin"),
        "benchmark_repo": gate.get("benchmark_repo"),
        "clean_egress": gate.get("clean_egress"),
        "gate_reason": gate.get("reason"),
        "official": True,
        "official_score_field": "average_sr",
    }
    if not execute:
        return {
            "recorded": False,
            "would_record": True,
            "official": False,
            "official_score": None,
            "official_leaderboard": False,
            "metrics": parsed["metrics"],
            "evidence_path": str(evidence_path),
            "evidence_hashes": evidence_hashes["files"],
            "raw_output_path": parsed.get("output_path"),
            "raw_output_sha256": parsed.get("output_sha256"),
            "summary": parsed,
            "gate": gate,
        }
    atomic_write_json(evidence_path, evidence_document)
    updated = store.record_official_score(
        parsed["metrics"]["average_sr"], evidence_path=evidence_path
    )
    updated = store.update_manifest(
        official_candidate=True,
        official=True,
        promoted=True,
        official_score_metrics=parsed["metrics"],
        official_score_evidence_sha256=sha256_file(evidence_path),
        official_raw_output_path=parsed.get("output_path"),
        official_raw_output_sha256=parsed.get("output_sha256"),
        official_coverage=official_manifest["coverage"],
        official_task_count=official_manifest["task_count"],
        official_gate=gate,
        official_blocked_reason=None,
        official_loop_r={
            "tier": "OFFICIAL_LOOP_R",
            "promoted": True,
            "blocked": False,
            "reason": "full official Online-Mind2Web WebJudge output validated and recorded",
        },
        official_loop_r_blocked=False,
    )
    return {
        "recorded": True,
        "official": True,
        "official_score": updated["official_score"],
        "official_leaderboard": updated["official_leaderboard"],
        "metrics": parsed["metrics"],
        "evidence_path": str(evidence_path),
        "evidence_sha256": updated.get("official_score_evidence_sha256"),
        "evidence_hashes": evidence_hashes["files"],
        "raw_output_path": parsed.get("output_path"),
        "raw_output_sha256": parsed.get("output_sha256"),
        "summary": parsed,
        "gate": gate,
        "manifest": updated,
    }


def package_online_mind2web_full_submission(
    run_dir: Path | str,
    *,
    output_path: Path | str | None = None,
    task_ids: Iterable[str] | None = None,
    expected_reference_lengths: dict[str, Any] | str | Path | None = None,
    env: dict[str, str] | None = None,
    require_reference_lengths: bool = True,
) -> dict[str, Any]:
    """Package a full 300-task verified Online-Mind2Web ``submission.zip``."""
    root = Path(run_dir)
    environment = dict(env) if env is not None else dict(os.environ)
    if task_ids is not None:
        ids = normalize_online_task_ids(task_ids, source="submission task_ids")["task_ids"]
        id_source = "supplied_task_ids"
    else:
        try:
            ids = load_run_online_official_task_manifest(root)["task_ids"]
            id_source = "run_task_ids"
        except ValueError:
            ids = load_online_catalog_task_ids()
            id_source = "task_catalog"
    manifest: dict[str, Any] | None = None
    manifest_path = root / "run_manifest.json"
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest = None
    lengths = resolve_online_reference_lengths(
        explicit=expected_reference_lengths,
        env=environment,
        manifest=manifest,
    )
    missing_lengths = [task_id for task_id in ids if task_id not in lengths]
    if require_reference_lengths and missing_lengths:
        raise ValueError(
            "full submission requires expected human reference lengths for all 300 tasks; "
            f"missing {len(missing_lengths)} (e.g. {missing_lengths[0]})"
        )
    result = package_verified_submission(
        root,
        output_path=output_path,
        task_ids=ids,
        expected_reference_lengths=lengths,
    )
    if set(result["task_ids"]) != set(ids) or len(result["task_ids"]) != ONLINE_MIND2WEB_TASK_COUNT:
        raise ValueError(
            "full submission packaging did not cover all 300 official tasks; "
            f"got {len(result['task_ids'])}"
        )
    result.update(
        {
            "full_set": True,
            "coverage": "full_300",
            "task_count": len(result["task_ids"]),
            "task_id_source": id_source,
            "reference_lengths_complete": not missing_lengths,
        }
    )
    return result
