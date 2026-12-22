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

import os
import re
from pathlib import Path
from typing import Any

START = "<!-- AUTO-DOC-INDEX:START -->"
END = "<!-- AUTO-DOC-INDEX:END -->"
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _markdown_files(root: Path) -> list[Path]:
    files = [path for path in (root / "docs").rglob("*.md") if path.is_file()]
    files.extend(path for path in root.glob("*.md") if path.is_file())
    excluded = {root / "README.md", root / "docs" / "README.md"}
    return sorted(path for path in files if path not in excluded)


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
AUTHORITIES = {"normative", "non_normative", "generated_view"}


def _frontmatter(text: str) -> dict[str, Any] | None:
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    block = text[4:end]
    data: dict[str, Any] = {}
    for line in block.splitlines():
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
    return data


def validate_frontmatter(root: Path | str) -> list[dict[str, str]]:
    root = Path(root)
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
    return errors


def lint_docs(root: Path | str, *, strict: bool = False) -> dict[str, Any]:
    root = Path(root)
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
    frontmatter_errors = validate_frontmatter(root) if strict else []
    return {
        "root": str(root),
        "documents": len(docs),
        "missing_docs_readme": missing_docs,
        "missing_root_readme": missing_root,
        "frontmatter_errors": frontmatter_errors,
        "ok": not missing_docs and not missing_root and not frontmatter_errors,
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
    root = Path(root)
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