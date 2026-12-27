"""N:N scenario registry loader / static verifier.

The registry (``contracts/nn_scenario_registry_v1.json``) is a snapshot of the
N:N scenario families owned by the three sibling Rust projects
(premium-discount, louis-vision, logis-center).  It is **not** an official
benchmark score: it only records which scenario contracts exist, how many cases
are claimed, and whether the owning test functions can be found.

``verify_registry`` re-reads the source contracts and owning test files and
reports drift (count mismatch, missing test, owner path drift).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

REGISTRY_PATH = REPO_ROOT / "contracts" / "nn_scenario_registry_v1.json"


def main_checkout(checkout: Path) -> Path:
    """The checkout that a linked worktree belongs to; the other projects lie beside that one, not beside the worktree."""
    link = checkout / ".git"
    if not link.is_file():
        return checkout
    # gitdir: <main checkout>/.git/worktrees/<name>
    folder = Path(link.read_text(encoding="utf-8").partition("gitdir:")[2].strip())
    return folder.parents[2] if folder.parent.name == "worktrees" else checkout


WORKSPACE_ROOT = main_checkout(REPO_ROOT).parent

_OWNER_FIELDS = ("test", "planned_test")


def load_registry(path: Path | str | None = None) -> dict[str, Any]:
    source = Path(path) if path is not None else REGISTRY_PATH
    return json.loads(source.read_text(encoding="utf-8"))


def _resolve(source: str | Path) -> Path:
    """Resolve a registry path (relative to the benchmark repo root)."""
    base = main_checkout(REPO_ROOT) if str(source).startswith("..") else REPO_ROOT
    return (base / source).resolve()


def expand_not_claimed(ranges: list[str], prefix: str) -> list[str]:
    """Expand ``["CNN-01..CNN-35", ...]`` into concrete ids (zero padded)."""
    expanded: list[str] = []
    for spec in ranges:
        spec = spec.strip()
        if not spec:
            continue
        if ".." not in spec:
            expanded.append(spec)
            continue
        left, right = (part.strip() for part in spec.split("..", 1))
        match_left = re.search(r"(\d+)$", left)
        match_right = re.search(r"(\d+)$", right)
        if not match_left or not match_right:
            raise ValueError(f"cannot parse not_claimed range: {spec!r}")
        start = int(match_left.group(1))
        end = int(match_right.group(1))
        width = len(match_left.group(1))
        for number in range(start, end + 1):
            expanded.append(f"{prefix}-{number:0{width}d}")
    return expanded


def contract_case_ids(family: dict[str, Any]) -> list[str]:
    """Read the case ids from the family's source contract."""
    source = _resolve(family["source"])
    if family.get("source_kind") == "python_scenarios":
        text = source.read_text(encoding="utf-8")
        return re.findall(r'_sc\(\s*"([A-Za-z0-9_-]+)"', text)
    data = json.loads(source.read_text(encoding="utf-8"))
    return [str(case.get("id")) for case in data.get("cases", [])]


def _owner_entries(family: dict[str, Any], cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten every owner test reference of a JSON contract family."""
    entries: list[dict[str, Any]] = []
    for case in cases:
        owners = list(case.get("owners") or [])
        if case.get("test"):
            owners.append(
                {
                    "repo": case.get("repo"),
                    "path": case.get("path"),
                    "test": case.get("test"),
                }
            )
        for owner in owners:
            test = owner.get("test") or owner.get("planned_test")
            if not test:
                continue
            entries.append(
                {
                    "case": case.get("id"),
                    "repo": owner.get("repo"),
                    "path": owner.get("path"),
                    "test": test,
                    "planned": bool(owner.get("planned_test") and not owner.get("test")),
                }
            )
    return entries


def _test_present(path: Path, test: str) -> bool:
    if not path.is_file():
        return False
    source = path.read_text(encoding="utf-8", errors="replace")
    keyword = "def" if path.suffix == ".py" else "fn"
    if test.endswith("_"):
        # Some contracts use a test-name prefix (e.g. AC-01 -> ac01_...).
        pattern = rf"\b{keyword}\s+{re.escape(test)}\w*\s*\("
    else:
        pattern = rf"\b{keyword}\s+{re.escape(test)}\s*\("
    return re.search(pattern, source) is not None


def _owner_path(entry: dict[str, Any]) -> Path:
    repo = entry.get("repo") or ""
    if repo:
        return (WORKSPACE_ROOT / repo / (entry.get("path") or "")).resolve()
    return _resolve(entry.get("path") or "")


def scan_family(family: dict[str, Any]) -> dict[str, Any]:
    """Re-read the source and return the current facts for one family."""
    source = _resolve(family["source"])
    if not source.is_file():
        raise FileNotFoundError(f"N:N source not found: {source}")

    if family.get("source_kind") == "python_scenarios":
        ids = contract_case_ids(family)
        owner_files = [
            _resolve(path) for path in family.get("owner_test_files", [])
        ]
        present = 0
        declared = 0
        for path in owner_files:
            text = path.read_text(encoding="utf-8", errors="replace")
            present += len(re.findall(r"#\[(?:tokio::)?test[^\]]*\]\s*(?:async\s+)?fn\s+\w+", text))
        declared = present
        return {
            "case_ids": ids,
            "owner_tests": {
                "declared": declared,
                "present": present,
                "planned": 0,
                "missing": [],
            },
        }

    data = json.loads(source.read_text(encoding="utf-8"))
    cases = data.get("cases", [])
    ids = [str(case.get("id")) for case in cases]
    entries = _owner_entries(family, cases)
    present = planned = 0
    missing: list[str] = []
    for entry in entries:
        if _test_present(_owner_path(entry), entry["test"]):
            present += 1
        elif entry["planned"]:
            planned += 1
        else:
            missing.append(f"{entry['case']}:{entry['test']}")

    return {
        "case_ids": ids,
        "owner_tests": {
            "declared": len(entries),
            "present": present,
            "planned": planned,
            "missing": missing,
        },
        "not_claimed": list(data.get("not_claimed") or []),
    }


def verify_registry(registry: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check the registry snapshot against the live source contracts.

    Returns ``{"ok": bool, "errors": [...], "families": [...]}``.
    Owner-path drift recorded in the registry is a warning, not an error:
    the registry explicitly records ``owner_tests.missing`` so a new drift
    (i.e. a missing list that no longer matches the registry) still fails.
    """
    doc = registry if registry is not None else load_registry()
    errors: list[str] = []
    warnings: list[str] = []
    families: list[dict[str, Any]] = []

    seen_ids: set[str] = set()
    for family in doc.get("families", []):
        fid = family.get("id", "?")
        if fid in seen_ids:
            errors.append(f"{fid}: duplicate family id")
        seen_ids.add(fid)
        try:
            scanned = scan_family(family)
        except Exception as exc:  # noqa: BLE001 - report, do not crash the CLI
            errors.append(f"{fid}: {exc}")
            continue

        ids = sorted(scanned["case_ids"])
        if ids != sorted(family.get("case_ids", [])):
            errors.append(f"{fid}: case_ids drift (source={len(ids)} registry={len(family.get('case_ids', []))})")

        not_claimed = scanned.get("not_claimed", [])
        expanded = expand_not_claimed(not_claimed, fid)
        if len(expanded) != family.get("not_claimed_count", 0):
            errors.append(f"{fid}: not_claimed_count drift (source={len(expanded)})")
        # A case listed in cases[] can still be not_claimed (e.g. MC-01..12).
        not_claimed_set = set(expanded)
        claimed_ids = [case_id for case_id in ids if case_id not in not_claimed_set]
        claimed = len(claimed_ids)
        if claimed != family.get("cases_claimed", -1):
            errors.append(f"{fid}: cases_claimed drift (source={claimed})")
        if sorted(claimed_ids) != sorted(family.get("claimed_ids", claimed_ids)):
            errors.append(f"{fid}: claimed_ids drift")
        total = claimed + len(expanded)
        if total != family.get("cases_total", -1):
            errors.append(f"{fid}: cases_total drift (source={total})")

        expected_owner = family.get("owner_tests", {})
        actual_owner = scanned["owner_tests"]
        for key in ("declared", "present", "planned"):
            if expected_owner.get(key) != actual_owner[key]:
                errors.append(
                    f"{fid}: owner_tests.{key} drift (source={actual_owner[key]} registry={expected_owner.get(key)})"
                )
        if sorted(expected_owner.get("missing", [])) != sorted(actual_owner["missing"]):
            errors.append(f"{fid}: owner_tests.missing drift")
        for missing in actual_owner["missing"]:
            warnings.append(f"{fid}: owner test missing in source: {missing}")

        families.append(
            {
                "id": fid,
                "project": family.get("project"),
                "cases_claimed": claimed,
                "cases_total": total,
                "not_claimed_count": len(expanded),
                "owner_tests_declared": actual_owner["declared"],
                "owner_tests_present": actual_owner["present"],
                "owner_tests_planned": actual_owner["planned"],
                "owner_tests_missing": actual_owner["missing"],
            }
        )

    return {"ok": not errors, "errors": errors, "warnings": warnings, "families": families}
