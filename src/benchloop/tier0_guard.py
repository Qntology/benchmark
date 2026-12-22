"""L0 guards for the premium-discount Tier 0 air-gap and adapter presence."""
from __future__ import annotations

import re
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from .manifest import REPO_ROOT

FORBIDDEN_DIRS = (
    "crates/premium-discount-sensor",
    "crates/premium-discount-vision",
)
FORBIDDEN_DEP_RE = re.compile(
    r"^\s*(lv-[A-Za-z0-9_-]+|lancedb|reqwest)\s*=",
    re.MULTILINE,
)


def _rust_string_list(text: str, const_name: str) -> list[str] | None:
    """Read a simple `pub const NAME: [&str; N] = [..]` list from Rust source."""
    match = re.search(
        rf"pub\s+const\s+{re.escape(const_name)}\s*:\s*\[[^\]]+\]\s*=\s*\[(.*?)\];",
        text,
        re.DOTALL,
    )
    if not match:
        return None
    try:
        return [
            json.loads(f'"{raw}"')
            for raw in re.findall(r'"((?:[^"\\]|\\.)*)"', match.group(1))
        ]
    except (TypeError, ValueError):
        return None


def _rust_name_present(text: str, needle: str) -> bool:
    """Mirror `sandbox_core::bench::names`: identifier edges use word boundaries."""
    pattern = re.escape(needle)
    if needle and (needle[0].isalnum() or needle[0] == "_"):
        pattern = r"(?<!\w)" + pattern
    if needle and (needle[-1].isalnum() or needle[-1] == "_"):
        pattern = pattern + r"(?!\w)"
    return re.search(pattern, text) is not None


def check_louis_reference_leaks(workspace: Path | str | None = None) -> dict[str, Any]:
    """L0 static mirror of louis-vision's `REFERENCE_READS == 0` test.

    The upstream Rust test remains authoritative.  This Python mirror lets the
    procedure gate fail closed before a GPU sidecar is started when a decision
    file starts reading reference-axis names.
    """
    workspace = Path(workspace) if workspace is not None else REPO_ROOT.parent
    repo = workspace / "louis-vision"
    bench = repo / "apps" / "vision" / "crates" / "sandbox-core" / "src" / "bench.rs"
    checks: list[dict[str, Any]] = []
    if not bench.is_file():
        return {
            "ok": False,
            "checks": [
                {
                    "name": "louis_reference_reads_zero",
                    "ok": False,
                    "error": f"missing benchmark source list: {bench}",
                }
            ],
        }
    text = bench.read_text(encoding="utf-8", errors="replace")
    decision_files = _rust_string_list(text, "DECISION_FILES")
    reference_reads = _rust_string_list(text, "REFERENCE_READS")
    if not decision_files or not reference_reads:
        return {
            "ok": False,
            "checks": [
                {
                    "name": "louis_reference_reads_zero",
                    "ok": False,
                    "error": "could not parse DECISION_FILES or REFERENCE_READS",
                }
            ],
        }
    violations: list[str] = []
    for relative in decision_files:
        path = repo / "apps" / "vision" / relative
        if not path.is_file():
            violations.append(f"{relative}: missing decision file")
            continue
        source = path.read_text(encoding="utf-8", errors="replace")
        for needle in reference_reads:
            if _rust_name_present(source, needle):
                violations.append(f"{relative}: {needle}")
    checks.append(
        {
            "name": "louis_reference_reads_zero",
            "ok": not violations,
            "decision_files": decision_files,
            "reference_read_count": len(reference_reads),
            "violations": violations,
        }
    )
    return {"ok": all(check["ok"] for check in checks), "checks": checks}


def _dependency_violations(cargo_toml: Path) -> list[str]:
    if not cargo_toml.is_file():
        return []
    text = cargo_toml.read_text(encoding="utf-8", errors="replace")
    text = "\n".join(
        line for line in text.splitlines() if not line.lstrip().startswith("#")
    )
    return sorted(set(FORBIDDEN_DEP_RE.findall(text)))


def check_tier0(workspace: Path | str | None = None) -> dict[str, Any]:
    workspace = Path(workspace) if workspace is not None else REPO_ROOT.parent
    repo = workspace / "premium-discount"
    checks: list[dict[str, Any]] = []
    for relative in FORBIDDEN_DIRS:
        path = repo / relative
        checks.append(
            {
                "name": f"absent:{relative}",
                "ok": not path.exists(),
                "path": str(path),
            }
        )
    root_manifest = repo / "Cargo.toml"
    checks.append(
        {
            "name": "root_manifest_has_no_tier1_deps",
            "ok": not _dependency_violations(root_manifest),
            "violations": _dependency_violations(root_manifest),
        }
    )
    crate_violations: dict[str, list[str]] = {}
    crates_dir = repo / "crates"
    if crates_dir.is_dir():
        for cargo_toml in crates_dir.glob("premium-discount-*/Cargo.toml"):
            if cargo_toml.parent.name == "premium-discount-vision-eval":
                continue
            violations = _dependency_violations(cargo_toml)
            if violations:
                crate_violations[str(cargo_toml.parent.relative_to(repo))] = violations
    checks.append(
        {
            "name": "tier0_crates_have_no_tier1_deps",
            "ok": not crate_violations,
            "violations": crate_violations,
        }
    )
    test_path = (
        repo
        / "crates"
        / "premium-discount-vision-eval"
        / "tests"
        / "check_tier0.rs"
    )
    checks.append(
        {
            "name": "premium_check_tier0_test_present",
            "ok": test_path.is_file(),
            "path": str(test_path),
        }
    )
    reference_report = check_louis_reference_leaks(workspace)
    checks.extend(reference_report["checks"])
    return {"ok": all(check["ok"] for check in checks), "checks": checks}


def check_adapter_binaries(workspace: Path | str | None = None) -> dict[str, Any]:
    workspace = Path(workspace) if workspace is not None else REPO_ROOT.parent
    binaries = {
        "logis-center": workspace
        / "logis-center"
        / "target"
        / "release"
        / "logis-center-bench-adapter.exe",
        "louis-vision": workspace
        / "louis-vision"
        / "target"
        / "release"
        / "louis-vision-bench-adapter.exe",
    }
    checks = [
        {"name": name, "ok": path.is_file(), "path": str(path)}
        for name, path in binaries.items()
    ]
    return {"ok": all(check["ok"] for check in checks), "checks": checks}


@lru_cache(maxsize=1)
def cached_tier0_report() -> dict[str, Any]:
    return check_tier0()


@lru_cache(maxsize=1)
def cached_adapter_report() -> dict[str, Any]:
    return check_adapter_binaries()
