"""L0 guards for the premium-discount Tier 0 air-gap and adapter presence."""
from __future__ import annotations

import re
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