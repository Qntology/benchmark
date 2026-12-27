"""Documentation SSOT index checks and auto-sync.

The reports that motivated this module found that docs/README.md and the root
README.md linked only a subset of the markdown corpus.  This module makes the
full corpus discoverable from both entry points while keeping the existing
hand-written sections intact.  Generated links live between marker comments:

    <!-- AUTO-DOC-INDEX:START -->
    ...
    <!-- AUTO-DOC-INDEX:END -->
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

START = "<!-- AUTO-DOC-INDEX:START -->"
END = "<!-- AUTO-DOC-INDEX:END -->"
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
GENERATED_TIP_RE = re.compile(
    r"^source_ledger_tip_sha256:\s*(\S+)\s*$", re.MULTILINE
)
LOCAL_TARGET_COMPARE_RE = re.compile(
    r"local_(?:deterministic|qualification)_score\s*(?:>=|>|<=|<)\s*[^;)]*?"
    r"(?:leaderboard|target_value|target\b)",
    re.IGNORECASE,
)
LOCAL_TARGET_COMPARE_REVERSED_RE = re.compile(
    r"(?:leaderboard[\w-]*|target_value)\s*(?:>=|>|<=|<)\s*[^;)]*?"
    r"local_(?:deterministic|qualification)_score",
    re.IGNORECASE,
)
DATE_REPORT_RE = re.compile(r"_20\d{2}-\d{2}-\d{2}\.md$")
WINDOWS_REF_RE = re.compile(r"\.(?:exe|ps1)\b", re.IGNORECASE)


def _all_markdown_files(root: Path) -> list[Path]:
    files = [path for path in (root / "docs").rglob("*.md") if path.is_file()]
    files.extend(path for path in root.glob("*.md") if path.is_file())
    excluded = {root / "README.md", root / "docs" / "README.md"}
    return sorted(path for path in files if path not in excluded)


def _is_historical_doc(path: Path, root: Path) -> bool:
    """Return True for frozen snapshots which must stay out of active indexes."""
    try:
        relative = path.resolve().relative_to((root / "docs").resolve())
    except ValueError:
        return False
    if relative.parts and relative.parts[0] == "archive":
        return True
    try:
        meta = _frontmatter(path.read_text(encoding="utf-8"))
    except OSError:
        return False
    return bool(meta and meta.get("authority") == "historical_snapshot")


def _markdown_files(root: Path) -> list[Path]:
    """Return the active markdown corpus discovered from disk."""
    return [
        path
        for path in _all_markdown_files(root)
        if not _is_historical_doc(path, root)
    ]


def _strip_generated(text: str) -> str:
    if START not in text or END not in text:
        return text
    before, rest = text.split(START, 1)
    _, after = rest.split(END, 1)
    return before + after


def _linked_paths(
    text: str, base: Path, root: Path, *, include_generated: bool = True
) -> set[Path]:
    linked: set[Path] = set()
    source = text if include_generated else _strip_generated(text)
    for raw in LINK_RE.findall(source):
        target = raw.split("#", 1)[0].strip()
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if target.startswith("/"):
            continue
        for candidate in ((base / target).resolve(), (root / target).resolve()):
            try:
                candidate.relative_to(root.resolve())
            except ValueError:
                continue
            linked.add(candidate)
    return linked


def _relative_link(path: Path, base: Path) -> str:
    return Path(os.path.relpath(path.resolve(), base.resolve())).as_posix()


def _generated_section(text: str) -> str:
    if START not in text or END not in text:
        return ""
    _, rest = text.split(START, 1)
    section, _ = rest.split(END, 1)
    return section


def _auto_index_paths(text: str, base: Path, root: Path) -> list[Path]:
    """Return the active corpus from disk, not links already in the index.

    The previous implementation parsed the existing AUTO-DOC-INDEX section.
    That made newly created documents invisible to duplicate/orphan checks
    until a human edited the generated block.  The generated block is only
    a view; disk plus frontmatter is the source of truth.
    """
    del text, base
    return _markdown_files(root)


def _index_link_paths(text: str, base: Path, root: Path) -> list[Path]:
    """Collect link occurrences from the generated block (duplicates included)."""
    paths: list[Path] = []
    section = _generated_section(text)
    if not section:
        return paths
    for raw in LINK_RE.findall(section):
        target = raw.split("#", 1)[0].strip()
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        if target.startswith("/"):
            continue
        candidates: set[Path] = set()
        for candidate in ((base / target).resolve(), (root / target).resolve()):
            try:
                candidate.relative_to(root.resolve())
            except ValueError:
                continue
            candidates.add(candidate)
        paths.extend(candidates)
    return paths


def _duplicate_paths(
    docs: list[Path], linked: list[Path], root: Path
) -> list[str]:
    counts: dict[Path, int] = {}
    for path in linked:
        resolved = path.resolve()
        counts[resolved] = counts.get(resolved, 0) + 1
    return sorted(
        path.relative_to(root).as_posix()
        for path in docs
        if counts.get(path.resolve(), 0) > 1
    )


def _walk_pairs(value: Any):
    if isinstance(value, dict):
        for key, item in value.items():
            yield str(key), item
            yield from _walk_pairs(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_pairs(item)


def _iter_strings(value: Any) -> list[str]:
    strings: list[str] = []
    if isinstance(value, dict):
        for item in value.values():
            strings.extend(_iter_strings(item))
    elif isinstance(value, list):
        for item in value:
            strings.extend(_iter_strings(item))
    elif isinstance(value, str):
        strings.append(value)
    return strings


def _is_local_scoring_contract(path: Path, data: Any) -> bool:
    name = path.name.lower()
    if "local_scoring" in name or "local_deterministic_scoring" in name:
        return True
    if isinstance(data, dict):
        schema = str(data.get("schema", "")).lower()
        contract_name = str(data.get("name", "")).lower()
        if "local_scoring" in schema or "local_deterministic_scoring" in schema:
            return True
        if "local_scoring" in contract_name or "local_deterministic_scoring" in contract_name:
            return True
        if "leaderboard_comparison_allowed" in data:
            return True
        if str(data.get("score_name", "")).startswith("local_"):
            return True
    return any(
        "local_deterministic_score" in value
        or "local_qualification_score" in value
        for value in _iter_strings(data)
    )


def _dimensional_confusion_errors(root: Path) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    contracts_dir = root / "contracts"
    if not contracts_dir.is_dir():
        return errors
    for path in sorted(contracts_dir.glob("*.json")):
        relative = path.relative_to(root).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            errors.append({"path": relative, "error": f"invalid contract JSON: {exc}"})
            continue
        local_contract = _is_local_scoring_contract(path, data)
        for key, value in _walk_pairs(data):
            if key == "leaderboard_comparison_allowed" and (
                value is True
                or (isinstance(value, str) and value.strip().lower() == "true")
            ):
                errors.append(
                    {
                        "path": relative,
                        "error": "leaderboard_comparison_allowed must be false",
                    }
                )
            if local_contract and key in ("target_value", "target_metric"):
                if value not in (None, ""):
                    errors.append(
                        {
                            "path": relative,
                            "error": f"{key} must be null for local scoring contracts",
                        }
                    )
        for value in _iter_strings(data):
            if LOCAL_TARGET_COMPARE_RE.search(value) or LOCAL_TARGET_COMPARE_REVERSED_RE.search(value):
                errors.append(
                    {
                        "path": relative,
                        "error": f"local score compared to leaderboard target: {value[:160]}",
                    }
                )
    return errors


def _pin_errors(root: Path) -> list[dict[str, Any]]:
    workspace = root.parent
    required = ("premium-discount", "logis-center", "louis-vision")
    if not all((workspace / name).is_dir() for name in required):
        return []
    from . import rust_pins

    try:
        report = rust_pins.verify_pins(workspace)
    except Exception as exc:  # fail closed on pin verification errors
        return [{"check": "rust_pins", "error": str(exc)}]
    if report.get("ok"):
        return []
    errors: list[dict[str, Any]] = []
    for check in report.get("checks", []):
        if check.get("ok"):
            continue
        entry: dict[str, Any] = {"check": str(check.get("name", "rust_pins"))}
        if "detail" in check:
            entry["error"] = str(check["detail"])
        else:
            entry["error"] = "pin check failed"
            for key in (
                "expected",
                "actual",
                "expected_pin",
                "actual_pins",
                "expected_drift",
                "actual_drift",
            ):
                if key in check:
                    entry[key] = check[key]
        errors.append(entry)
    if not errors:
        errors.append({"check": "rust_pins", "error": "pin verification failed"})
    return errors


def _generated_view_errors(root: Path) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    generated_dir = root / "docs" / "generated"
    if not generated_dir.is_dir():
        return errors
    from .render_docs import latest_ledger_tip_sha256

    try:
        expected = latest_ledger_tip_sha256(root)
    except Exception as exc:
        return [
            {
                "path": "ledger/loop_cards.jsonl",
                "error": f"cannot read ledger tip: {exc}",
            }
        ]
    for path in sorted(generated_dir.glob("*.md")):
        if path.name.lower() == "readme.md":
            continue
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        match = GENERATED_TIP_RE.search(text)
        if not match:
            errors.append(
                {"path": relative, "error": "missing source_ledger_tip_sha256"}
            )
        elif match.group(1) != expected:
            errors.append(
                {
                    "path": relative,
                    "error": (
                        "source_ledger_tip_sha256 mismatch: "
                        f"expected {expected}, found {match.group(1)}"
                    ),
                }
            )
    return errors


FRONTMATTER_REQUIRED = ("doc_id", "title", "doc_type", "status", "authority")
DOC_TYPES = {
    "tutorial",
    "how-to",
    "reference",
    "explanation",
    "decision",
    "runbook",
    "policy",
    "architecture",
    "generated",
    "archive_log",
}
STATUSES = {"active", "superseded", "historical_baseline", "illustrative"}
AUTHORITIES = {"normative", "non_normative", "generated_view", "historical_snapshot"}


def _frontmatter(text: str) -> dict[str, Any] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    block = text[4:end]
    data: dict[str, Any] = {}
    last = ""
    for line in block.splitlines():
        if item := re.match(r"\s*-\s+(.+)$", line):  # a list below its key; it was read as an empty text, so no file it names was looked for
            if last and data[last] in ("", None) or isinstance(data.get(last), list):
                data[last] = [*(data[last] or []), item.group(1).strip().strip("\"'")]
            continue
        if not line.strip() or line.startswith(" "):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            data[key.strip()] = [
                item.strip() for item in value[1:-1].split(",") if item.strip()
            ]
        else:
            data[key.strip()] = value
        last = key.strip()
    return data


def validate_frontmatter(root: Path | str) -> list[dict[str, str]]:
    root = Path(root).resolve()
    errors: list[dict[str, str]] = []
    for zone in ("adr", "architecture", "policies", "runbooks"):
        for path in (root / "docs" / zone).glob("*.md"):
            if path.name == "README.md":
                continue
            meta = _frontmatter(path.read_text(encoding="utf-8"))
            relative = path.relative_to(root).as_posix()
            if meta is None:
                errors.append({"path": relative, "error": "missing frontmatter"})
                continue
            for field in FRONTMATTER_REQUIRED:
                if field not in meta:
                    errors.append({"path": relative, "error": f"missing {field}"})
            if meta.get("doc_type") and meta["doc_type"] not in DOC_TYPES:
                errors.append({"path": relative, "error": "invalid doc_type"})
            if meta.get("status") and meta["status"] not in STATUSES:
                errors.append({"path": relative, "error": "invalid status"})
            if meta.get("authority") and meta["authority"] not in AUTHORITIES:
                errors.append({"path": relative, "error": "invalid authority"})
            for contract in meta.get("contracts_bound", []) or []:
                if not (root / contract).exists():
                    errors.append(
                        {"path": relative, "error": f"missing contract: {contract}"}
                    )
            for crate in meta.get("rust_crates_bound", []) or []:
                if not (root.parent / crate).exists():
                    errors.append(
                        {"path": relative, "error": f"missing crate repo: {crate}"}
                    )
    archive_dir = root / "docs" / "archive"
    if archive_dir.is_dir():
        for path in sorted(archive_dir.rglob("*.md")):
            if path.name == "README.md":
                continue
            relative = path.relative_to(root).as_posix()
            meta = _frontmatter(path.read_text(encoding="utf-8"))
            if meta is None:
                errors.append({"path": relative, "error": "missing frontmatter"})
                continue
            for field in FRONTMATTER_REQUIRED:
                if field not in meta:
                    errors.append({"path": relative, "error": f"missing {field}"})
            if meta.get("authority") != "historical_snapshot":
                errors.append(
                    {
                        "path": relative,
                        "error": "archive authority must be historical_snapshot",
                    }
                )
            if meta.get("doc_type") and meta["doc_type"] not in DOC_TYPES:
                errors.append({"path": relative, "error": "invalid doc_type"})
            if meta.get("status") and meta["status"] not in STATUSES:
                errors.append({"path": relative, "error": "invalid status"})
    return errors


def _date_report_errors(root: Path) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    docs_dir = root / "docs"
    if not docs_dir.is_dir():
        return errors
    for path in sorted(docs_dir.rglob("*.md")):
        if not path.is_file():
            continue
        try:
            relative_parts = path.relative_to(docs_dir).parts
        except ValueError:
            continue
        if relative_parts and relative_parts[0] == "archive":
            continue
        if not DATE_REPORT_RE.search(path.name):
            continue
        relative = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            errors.append({"path": relative, "error": f"cannot read file: {exc}"})
            continue
        meta = _frontmatter(text)
        if meta is None:
            errors.append(
                {
                    "path": relative,
                    "error": (
                        "date-suffixed doc outside docs/archive requires "
                        "frontmatter with authority: normative and status: active"
                    ),
                }
            )
            continue
        if meta.get("authority") != "normative":
            errors.append({"path": relative, "error": "authority must be normative"})
        if meta.get("status") != "active":
            errors.append({"path": relative, "error": "status must be active"})
    return errors


def _adapter_symmetry_errors(root: Path) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    adapters_dir = root / "contracts" / "adapters"
    if adapters_dir.is_dir():
        for path in sorted(adapters_dir.glob("*.json")):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                errors.append(
                    {"path": relative, "error": f"cannot read adapter contract: {exc}"}
                )
                continue
            if ".exe" in text and "colab_linux_x86_64_cuda" not in text:
                errors.append(
                    {
                        "path": relative,
                        "error": (
                            ".exe entrypoint declared without "
                            "colab_linux_x86_64_cuda"
                        ),
                    }
                )
    runbooks_dir = root / "docs" / "runbooks"
    if runbooks_dir.is_dir():
        for path in sorted(runbooks_dir.glob("*.md")):
            if not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                errors.append(
                    {"path": relative, "error": f"cannot read runbook: {exc}"}
                )
                continue
            lines = text.splitlines()
            for index, line in enumerate(lines):
                if not WINDOWS_REF_RE.search(line):
                    continue
                start = max(0, index - 2)
                end = min(len(lines), index + 3)
                nearby = "\n".join(lines[start:end]).lower()
                if "colab" in nearby or "linux" in nearby:
                    continue
                errors.append(
                    {
                        "path": relative,
                        "error": (
                            f"line {index + 1}: Windows-only reference without "
                            f"nearby Colab/Linux mention: {line.strip()[:120]}"
                        ),
                    }
                )
    return errors


def lint_docs(root: Path | str, *, strict: bool = False) -> dict[str, Any]:
    root = Path(root).resolve()
    docs = _markdown_files(root)
    docs_readme = root / "docs" / "README.md"
    root_readme = root / "README.md"
    docs_text = docs_readme.read_text(encoding="utf-8") if docs_readme.exists() else ""
    root_text = root_readme.read_text(encoding="utf-8") if root_readme.exists() else ""
    docs_linked = _linked_paths(docs_text, docs_readme.parent, root, include_generated=True)
    root_linked = _linked_paths(root_text, root, root, include_generated=True)
    missing_docs = [
        path.relative_to(root).as_posix()
        for path in docs
        if path.resolve() not in docs_linked
    ]
    missing_root = [
        path.relative_to(root).as_posix()
        for path in docs
        if path.resolve() not in root_linked
    ]
    duplicate_docs = _duplicate_paths(
        docs, _index_link_paths(docs_text, docs_readme.parent, root), root
    )
    duplicate_root = _duplicate_paths(
        docs, _index_link_paths(root_text, root, root), root
    )
    frontmatter_errors = validate_frontmatter(root) if strict else []
    pin_errors = _pin_errors(root) if strict else []
    dimensional_confusion_errors = _dimensional_confusion_errors(root)
    generated_view_errors = _generated_view_errors(root)
    date_report_errors = _date_report_errors(root)
    adapter_symmetry_errors = _adapter_symmetry_errors(root)
    return {
        "root": str(root),
        "documents": len(docs),
        "missing_docs_readme": missing_docs,
        "missing_root_readme": missing_root,
        "duplicate_docs_readme": duplicate_docs,
        "duplicate_root_readme": duplicate_root,
        "frontmatter_errors": frontmatter_errors,
        "pin_errors": pin_errors,
        "dimensional_confusion_errors": dimensional_confusion_errors,
        "generated_view_errors": generated_view_errors,
        "date_report_errors": date_report_errors,
        "adapter_symmetry_errors": adapter_symmetry_errors,
        "ok": not (
            missing_docs
            or missing_root
            or duplicate_docs
            or duplicate_root
            or frontmatter_errors
            or pin_errors
            or dimensional_confusion_errors
            or generated_view_errors
            or date_report_errors
            or adapter_symmetry_errors
        ),
    }


def _render_section(paths: list[str], *, base: Path, root: Path) -> str:
    lines = [START, "", "## 자동 문서 색인 (generated)", ""]
    for relative in paths:
        path = root / relative
        link = _relative_link(path, base)
        lines.append(f"- [{relative}]({link})")
    lines.extend(["", END])
    return "\n".join(lines)


def _upsert_section(text: str, section: str) -> str:
    if START in text and END in text:
        before, rest = text.split(START, 1)
        _, after = rest.split(END, 1)
        return before.rstrip() + "\n\n" + section + after
    return text.rstrip() + "\n\n" + section + "\n"


def sync_indexes(root: Path | str) -> dict[str, Any]:
    """Link every markdown document from both README entry points."""
    root = Path(root).resolve()
    docs_readme = root / "docs" / "README.md"
    root_readme = root / "README.md"
    docs_readme.parent.mkdir(parents=True, exist_ok=True)
    if not docs_readme.exists():
        docs_readme.write_text("# docs\n", encoding="utf-8")
    if not root_readme.exists():
        root_readme.write_text("# README\n", encoding="utf-8")

    docs_text = docs_readme.read_text(encoding="utf-8")
    root_text = root_readme.read_text(encoding="utf-8")
    docs = _markdown_files(root)
    docs_linked = _linked_paths(docs_text, docs_readme.parent, root, include_generated=False)
    root_linked = _linked_paths(root_text, root, root, include_generated=False)
    missing_docs = [
        path.relative_to(root).as_posix()
        for path in docs
        if path.resolve() not in docs_linked
    ]
    missing_root = [
        path.relative_to(root).as_posix()
        for path in docs
        if path.resolve() not in root_linked
    ]
    docs_readme.write_text(
        _upsert_section(
            docs_text,
            _render_section(missing_docs, base=docs_readme.parent, root=root),
        ),
        encoding="utf-8",
    )
    root_readme.write_text(
        _upsert_section(
            root_text,
            _render_section(missing_root, base=root, root=root),
        ),
        encoding="utf-8",
    )
    return lint_docs(root)
