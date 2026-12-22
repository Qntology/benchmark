"""Bootstrap the two official-candidate suites in a Colab runtime.

Mind2Web 2 upstream defects are defended explicitly: AST-scan the upstream
``eval_scripts/`` tree (never execute it), fail closed on findings unless a
compatible overlay ``.patch`` is applied to a work overlay (upstream originals
are never modified), freeze the evaluation reference date, reject retired
judge models, and block OFFICIAL_LOOP_R promotion when the target checkout is
dirty.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterable

from ..manifest import REPO_ROOT
from ..upstream_guard import (
    RECOMMENDED_JUDGE,
    RETIRED_JUDGES,
    UpstreamGuardError,
    apply_buy_monitor_overlay,
    eval_reference_date,
    load_patch_contract,
    normalize_judge_model,
    patch_buy_monitor_source,
    upstream_patch_manifest,
)
from .checkpoint import RunStore
from .preflight import collect_preflight

SUITE_PINS: dict[str, dict[str, Any]] = {
    "mind2web2": {
        "repo": "https://github.com/OSU-NLP-Group/Mind2Web-2",
        "commit": "1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee",
        "dataset": "osunlp/Mind2Web-2",
        "dataset_revision": "54f5b2546c30b86812d9564f4800c0c6f77deb45",
        "checkout": "Mind2Web-2",
    },
    "online-mind2web": {
        "repo": "https://github.com/OSU-NLP-Group/Online-Mind2Web",
        "commit": "1a8db93168d5d7870402b7f453160e1c557153c8",
        "dataset": "osunlp/Online-Mind2Web",
        "dataset_revision": None,
        "checkout": "Online-Mind2Web",
    },
}

MIND2WEB2_AST_AUDIT_SCHEMA = "mind2web2_upstream_ast_audit_v1"
ONLINE_MIND2WEB_REVISION_ENV = "BENCHLOOP_ONLINE_MIND2WEB_REVISION"


class BootstrapBlockedError(RuntimeError):
    """Raised when bootstrap fails closed (dirty checkout/audit/patch issue)."""


def suite_pin(suite: str) -> dict[str, Any]:
    if suite not in SUITE_PINS:
        raise ValueError(
            f"Colab track supports {sorted(SUITE_PINS)}; "
            "OSWorld v2.1 needs KVM/AWS and Minecraft needs the official game harness"
        )
    return dict(SUITE_PINS[suite])


def resolve_dataset_revision(
    suite: str,
    *,
    explicit: str | None = None,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve a dataset revision without ever inventing one.

    Preference order: pinned SUITE_PINS revision, explicit argument,
    ``BENCHLOOP_ONLINE_MIND2WEB_REVISION`` env var.  When none is supplied the
    result records ``revision_must_be_resolved=True`` and revision None.
    """
    pin = suite_pin(suite)
    environment = dict(env) if env is not None else dict(os.environ)
    pinned = pin.get("dataset_revision")
    if pinned:
        revision = str(pinned).strip()
        if revision:
            return {
                "suite": suite,
                "revision": revision,
                "source": "suite_pin",
                "revision_must_be_resolved": False,
            }
    for candidate, source in (
        (explicit, "explicit"),
        (environment.get(ONLINE_MIND2WEB_REVISION_ENV), "env"),
    ):
        if candidate is not None and str(candidate).strip():
            return {
                "suite": suite,
                "revision": str(candidate).strip(),
                "source": source,
                "revision_must_be_resolved": False,
            }
    return {
        "suite": suite,
        "revision": None,
        "source": "unresolved",
        "revision_must_be_resolved": True,
    }


def benchmark_commit() -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return completed.stdout.strip() if completed.returncode == 0 else "unknown"


def plan_bootstrap(
    suite: str,
    *,
    work_root: Path | str = "/content/work",
    drive_root: Path | str = "/content/drive/MyDrive/benchmark-runs",
    run_id: str,
) -> dict[str, Any]:
    pin = suite_pin(suite)
    work = Path(work_root)
    run_dir = Path(drive_root) / run_id
    checkout = work / pin["checkout"]
    commands = [
        ["git", "clone", pin["repo"], str(checkout)],
        ["git", "-C", str(checkout), "checkout", "--detach", pin["commit"]],
    ]
    return {
        "suite": suite,
        "pin": pin,
        "work_root": str(work),
        "run_dir": str(run_dir),
        "checkout": str(checkout),
        "directories": [
            str(work),
            str(run_dir),
            str(run_dir / "logs"),
            str(run_dir / "answers"),
            str(run_dir / "cache"),
            str(run_dir / "trajectories"),
            str(run_dir / "scorer"),
            str(run_dir / "artifacts"),
        ],
        "commands": commands,
    }


# ---------------------------------------------------------------------------
# Dirty-worktree guard
# ---------------------------------------------------------------------------


def _run_command(
    command: list[str],
    *,
    cwd: Path | str | None = None,
    timeout: float = 60.0,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            command,
            cwd=str(cwd) if cwd is not None else None,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None


def git_worktree_status(repo: Path | str) -> dict[str, Any]:
    """Return ``git status --porcelain`` state for a target checkout."""
    path = Path(repo)
    if not path.exists():
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "checkout_missing",
        }
    top = _run_command(["git", "-C", str(path), "rev-parse", "--show-toplevel"], timeout=30)
    if top is None:
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "git_unavailable",
        }
    if top.returncode != 0:
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "not_a_git_worktree",
            "error": (top.stderr or top.stdout).strip()[-1000:],
        }
    try:
        is_repo_root = Path(top.stdout.strip()).resolve() == path.resolve()
    except OSError:
        is_repo_root = False
    if not is_repo_root:
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "not_a_git_worktree_root",
        }
    completed = _run_command(["git", "-C", str(path), "status", "--porcelain"], timeout=30)
    if completed is None:
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "git_unavailable",
        }
    if completed.returncode != 0:
        return {
            "checked": False,
            "available": False,
            "clean": None,
            "porcelain": [],
            "entries": [],
            "reason": "not_a_git_worktree",
            "error": (completed.stderr or completed.stdout).strip()[-1000:],
        }
    entries = [line for line in completed.stdout.splitlines() if line.strip()]
    return {
        "checked": True,
        "available": True,
        "clean": not entries,
        "porcelain": entries,
        "entries": entries,
        "reason": "clean" if not entries else "dirty",
    }


def clean_git_worktree(repo: Path | str) -> dict[str, Any]:
    """Explicitly reset/clean a dirty checkout (only when caller allows it)."""
    path = Path(repo)
    reset = _run_command(["git", "-C", str(path), "reset", "--hard", "HEAD"], timeout=60)
    clean = _run_command(["git", "-C", str(path), "clean", "-fd"], timeout=60)
    ok = bool(
        reset is not None
        and reset.returncode == 0
        and clean is not None
        and clean.returncode == 0
    )
    return {
        "cleaned": ok,
        "reset_returncode": None if reset is None else reset.returncode,
        "clean_returncode": None if clean is None else clean.returncode,
        "reset_stdout": "" if reset is None else reset.stdout[-1000:],
        "clean_stdout": "" if clean is None else clean.stdout[-1000:],
        "error": None
        if ok
        else (
            (reset.stderr if reset is not None else "git reset unavailable")
            + (clean.stderr if clean is not None else "git clean unavailable")
        )[-1000:],
    }


def enforce_dirty_worktree_guard(
    repo: Path | str,
    *,
    allow_clean_worktree: bool = False,
    execute: bool = False,
    is_colab: bool = False,
) -> dict[str, Any]:
    """Detect dirty target checkout; never silently reset user/OpenCode edits."""
    status = git_worktree_status(repo)
    result: dict[str, Any] = {
        "repo": str(repo),
        "checked": status["checked"],
        "clean": status["clean"],
        "dirty": bool(status["checked"] and not status["clean"]),
        "porcelain": list(status["porcelain"]),
        "entries": list(status["entries"]),
        "reason": status.get("reason"),
        "is_colab": bool(is_colab),
        "allow_clean_worktree": bool(allow_clean_worktree),
        "cleaned": False,
        "pre_clean_entries": [],
        "blocked": False,
        "note": "",
    }
    if status.get("error"):
        result["error"] = status["error"]
    if not result["dirty"]:
        if status["checked"]:
            result["note"] = "worktree clean"
        else:
            result["note"] = f"dirty-worktree guard not evaluated: {status.get('reason')}"
        return result

    result["pre_clean_entries"] = list(status["entries"])
    if allow_clean_worktree:
        cleaning = clean_git_worktree(repo)
        result["cleaning"] = cleaning
        recheck = git_worktree_status(repo)
        result["cleaned"] = bool(cleaning["cleaned"] and recheck.get("clean"))
        result["clean"] = recheck.get("clean")
        result["porcelain"] = list(recheck.get("porcelain") or [])
        result["entries"] = list(recheck.get("entries") or [])
        result["dirty"] = bool(recheck.get("checked") and not recheck.get("clean"))
        result["blocked"] = bool(result["dirty"] or not result["cleaned"])
        if result["blocked"]:
            result["note"] = "explicit clean failed; worktree remains dirty"
        else:
            result["note"] = "worktree explicitly cleaned after detecting pre-existing edits"
        return result

    result["blocked"] = True
    result["note"] = (
        "dirty worktree detected in target repo; OpenCode/user edits are not "
        "cleaned or reset automatically and OFFICIAL_LOOP_R promotion is blocked"
    )
    return result


# ---------------------------------------------------------------------------
# Mind2Web 2 upstream eval_scripts AST audit (never executes upstream code)
# ---------------------------------------------------------------------------


def _dotted_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _dotted_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return ""


def _is_len_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    name = _dotted_name(node.func)
    return name == "len" or name.endswith(".len")


DYNAMIC_CALL_SUFFIXES = (
    "datetime.now",
    "datetime.today",
    "datetime.utcnow",
    "date.today",
    "time.time",
    "time.localtime",
    "time.gmtime",
    "timestamp.now",
    "timestamp.today",
)


class _EvalScriptAuditVisitor(ast.NodeVisitor):
    def __init__(self, relative_path: str, source: str) -> None:
        self.relative_path = relative_path
        self.source = source
        self.findings: list[dict[str, Any]] = []

    def _add(self, kind: str, node: ast.AST, detail: str) -> None:
        segment = ast.get_source_segment(self.source, node) or ast.unparse(node)
        self.findings.append(
            {
                "kind": kind,
                "path": self.relative_path,
                "line": getattr(node, "lineno", None),
                "column": getattr(node, "col_offset", None),
                "detail": detail,
                "code": " ".join(segment.split())[:240],
                "severity": "blocking",
            }
        )

    def visit_For(self, node: ast.For) -> None:
        if _is_len_call(node.iter):
            self._add(
                "for_in_len_typeerror",
                node,
                "for-loop iterates len(...) (TypeError: 'int' object is not iterable)",
            )
        self.generic_visit(node)

    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, str) and "o4-mini" in node.value.lower():
            self._add(
                "retired_judge_o4_mini",
                node,
                "hardcoded retired judge model 'o4-mini' (retired 2026-10-23; use gpt-6-luna)",
            )
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = _dotted_name(node.func)
        if any(name == suffix or name.endswith("." + suffix) for suffix in DYNAMIC_CALL_SUFFIXES):
            self._add(
                "dynamic_year_period_window",
                node,
                f"wall-clock call {name}() can drift dynamic year/period windows; freeze via MIND2WEB2_EVAL_DATE / eval_reference_date",
            )
        self.generic_visit(node)


def audit_mind2web2_eval_scripts(checkout: Path | str) -> dict[str, Any]:
    """AST-scan ``<checkout>/eval_scripts/**/*.py`` without executing it."""
    checkout_path = Path(checkout)
    eval_root = checkout_path / "eval_scripts"
    report: dict[str, Any] = {
        "schema": MIND2WEB2_AST_AUDIT_SCHEMA,
        "root": str(eval_root),
        "scanned": False,
        "executed_upstream_code": False,
        "file_count": 0,
        "files": [],
        "findings": [],
        "errors": [],
        "unresolved_gaps": [],
        "builtin_overlay_preview": [],
        "ok": False,
        "blocking": False,
    }
    if not eval_root.is_dir():
        report["unresolved_gaps"].append(
            "upstream eval_scripts directory not found; AST scan not performed"
        )
        return report
    files = sorted(path for path in eval_root.rglob("*.py") if path.is_file())
    report["files"] = [
        path.relative_to(checkout_path).as_posix() for path in files
    ]
    report["file_count"] = len(files)
    report["scanned"] = True
    findings: list[dict[str, Any]] = []
    errors: list[str] = []
    for path in files:
        relative = path.relative_to(checkout_path).as_posix()
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            errors.append(f"{relative}: read error: {exc}")
            continue
        if path.name == "buy_monitor.py":
            try:
                patched, changed = patch_buy_monitor_source(text)
                report["builtin_overlay_preview"].append(
                    {
                        "path": relative,
                        "upstream_guard_function": "benchloop.upstream_guard.patch_buy_monitor_source",
                        "available": bool(changed),
                        "patched_sha256": hashlib.sha256(patched.encode("utf-8")).hexdigest(),
                    }
                )
            except Exception as exc:  # pragma: no cover - defensive
                errors.append(f"{relative}: upstream_guard preview failed: {exc}")
        try:
            tree = ast.parse(text, filename=relative)
        except SyntaxError as exc:
            errors.append(f"{relative}: AST parse error at line {exc.lineno}: {exc.msg}")
            continue
        visitor = _EvalScriptAuditVisitor(relative, text)
        visitor.visit(tree)
        findings.extend(visitor.findings)
    findings.sort(key=lambda item: (item["path"], item["line"] or 0, item["column"] or 0, item["kind"]))
    report["findings"] = findings
    report["errors"] = errors
    report["unresolved_gaps"].extend(
        f"{item['kind']} at {item['path']}:{item['line']}" for item in findings
    )
    report["unresolved_gaps"].extend(errors)
    report["ok"] = bool(report["scanned"] and not findings and not errors)
    report["blocking"] = bool(findings or errors)
    return report


# ---------------------------------------------------------------------------
# Compatible overlay .patch application (upstream originals untouched)
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _patch_target_paths(patch_text: str) -> list[str]:
    targets: list[str] = []
    for line in patch_text.splitlines():
        if not (line.startswith("+++ ") or line.startswith("--- ")):
            continue
        token = line[4:].strip().split("\t", 1)[0].strip()
        if not token or token == "/dev/null":
            continue
        if token.startswith("a/") or token.startswith("b/"):
            token = token[2:]
        token = token.strip('"')
        if token not in targets:
            targets.append(token)
    return targets


def _patch_creates_file(patch_text: str, relative: str) -> bool:
    lines = [line.strip() for line in patch_text.splitlines()]
    creates = "--- /dev/null" in lines
    for line in lines:
        if not line.startswith("+++ "):
            continue
        token = line[4:].split("\t", 1)[0].strip()
        if token.startswith("b/"):
            token = token[2:]
        if token == relative and creates:
            return True
    return False


def apply_overlay_patch(
    patch_path: Path | str,
    checkout: Path | str,
    overlay_root: Path | str,
    *,
    reason: str | None = None,
) -> dict[str, Any]:
    """Apply a compatible ``.patch`` to a work overlay copy only.

    The upstream checkout is never modified.  Uses ``git apply --check`` then
    ``git apply``; if the patch is already present, ``git apply --check
    --reverse`` is recorded as ``already_applied``.  Rejected patches fail
    closed with a recorded error.
    """
    patch = Path(patch_path)
    checkout_path = Path(checkout)
    overlay = Path(overlay_root)
    record: dict[str, Any] = {
        "path": str(patch),
        "reason": reason or f"compatible overlay patch: {patch.name}",
        "sha256": None,
        "applied": False,
        "effective": False,
        "already_applied": False,
        "status": "pending",
        "reverse_check": False,
        "target_files": [],
        "overlay_root": str(overlay),
        "upstream_sha256": {},
        "overlay_sha256": {},
        "upstream_unchanged": None,
        "error": None,
    }
    if not patch.is_file():
        record.update(status="missing_patch", error=f"patch file not found: {patch}")
        return record
    data = patch.read_bytes()
    record["sha256"] = hashlib.sha256(data).hexdigest()
    text = data.decode("utf-8", errors="replace")
    targets = _patch_target_paths(text)
    if not targets:
        record.update(status="invalid_patch", error="no unified-diff target headers found")
        return record
    for relative in targets:
        rel_path = Path(relative)
        if rel_path.is_absolute() or ".." in rel_path.parts:
            record.update(
                status="invalid_patch",
                error=f"unsafe patch target path: {relative}",
            )
            return record
    record["target_files"] = targets
    overlay.mkdir(parents=True, exist_ok=True)
    for relative in targets:
        source = checkout_path / relative
        if source.is_file():
            record["upstream_sha256"][relative] = _sha256_file(source)
            destination = overlay / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        elif not _patch_creates_file(text, relative):
            record.update(
                status="missing_target",
                error=f"upstream target file not found: {source}",
            )
            return record
    patch_abs = str(patch.resolve())
    # Prevent git from discovering an unrelated parent repository (e.g. when
    # work_root is nested under another checkout); apply strictly in overlay.
    apply_env = dict(os.environ)
    apply_env["GIT_CEILING_DIRECTORIES"] = str(overlay.resolve().parent)
    check = _run_command(
        ["git", "apply", "--check", "--whitespace=nowarn", patch_abs],
        cwd=overlay,
        timeout=120,
        env=apply_env,
    )
    if check is None:
        record.update(status="git_unavailable", error="git executable unavailable for git apply --check")
        return record
    if check.returncode != 0:
        reverse = _run_command(
            ["git", "apply", "--check", "--reverse", "--whitespace=nowarn", patch_abs],
            cwd=overlay,
            timeout=120,
            env=apply_env,
        )
        if reverse is not None and reverse.returncode == 0:
            record.update(
                status="already_applied",
                applied=False,
                effective=True,
                already_applied=True,
                reverse_check=True,
            )
        else:
            record.update(
                status="rejected",
                error=(check.stderr or check.stdout).strip()[-2000:],
            )
            return record
    else:
        applied = _run_command(
            ["git", "apply", "--whitespace=nowarn", patch_abs],
            cwd=overlay,
            timeout=120,
            env=apply_env,
        )
        if applied is None or applied.returncode != 0:
            record.update(
                status="apply_failed",
                error=(
                    "git executable unavailable"
                    if applied is None
                    else (applied.stderr or applied.stdout).strip()[-2000:]
                ),
            )
            return record
        record.update(status="applied", applied=True, effective=True)
    unchanged = True
    for relative, expected_hash in record["upstream_sha256"].items():
        source = checkout_path / relative
        if not source.is_file() or _sha256_file(source) != expected_hash:
            unchanged = False
            break
    record["upstream_unchanged"] = unchanged
    if not unchanged:
        record.update(
            applied=False,
            effective=False,
            status="upstream_modified",
            error="upstream original changed during overlay application",
        )
        return record
    for relative in targets:
        candidate = overlay / relative
        if candidate.is_file():
            record["overlay_sha256"][relative] = _sha256_file(candidate)
    return record


def _normalize_patch_specs(
    patches: Iterable[Path | str | dict[str, Any]] | None,
) -> list[tuple[Path, str | None]]:
    specs: list[tuple[Path, str | None]] = []
    for item in patches or []:
        if isinstance(item, dict):
            path = item.get("path") or item.get("patch") or item.get("file")
            reason = item.get("reason") or item.get("description")
            if not path:
                raise ValueError(f"patch specification missing path: {item!r}")
            specs.append((Path(path), str(reason) if reason else None))
        else:
            specs.append((Path(item), None))
    return specs


def _combine_audit_findings(
    original: dict[str, Any],
    overlay: dict[str, Any] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    overlay_findings = list((overlay or {}).get("findings") or [])
    overlay_paths = set((overlay or {}).get("files") or [])
    remaining: list[dict[str, Any]] = []
    resolved: list[dict[str, Any]] = []
    seen_remaining: set[tuple[Any, ...]] = set()
    for finding in original.get("findings") or []:
        rel = finding.get("path")
        if overlay is not None and rel in overlay_paths:
            same_kind = [
                item
                for item in overlay_findings
                if item.get("path") == rel and item.get("kind") == finding.get("kind")
            ]
            if same_kind:
                for item in same_kind:
                    key = (item.get("path"), item.get("line"), item.get("column"), item.get("kind"))
                    if key not in seen_remaining:
                        seen_remaining.add(key)
                        remaining.append({**item, "remaining_after_overlay": True})
            else:
                resolved.append(finding)
        else:
            key = (finding.get("path"), finding.get("line"), finding.get("column"), finding.get("kind"))
            if key not in seen_remaining:
                seen_remaining.add(key)
                remaining.append(finding)
    original_keys = {
        (item.get("path"), item.get("kind")) for item in original.get("findings") or []
    }
    for item in overlay_findings:
        key = (item.get("path"), item.get("line"), item.get("column"), item.get("kind"))
        if key in seen_remaining:
            continue
        if (item.get("path"), item.get("kind")) not in original_keys:
            seen_remaining.add(key)
            remaining.append({**item, "introduced_by_overlay": True})
    return remaining, resolved


def _judge_settings(
    judge_model: str | None,
    *,
    allow_retired_judge: bool = False,
    existing: dict[str, Any] | None = None,
) -> dict[str, Any]:
    requested = judge_model
    if requested is None and isinstance(existing, dict):
        requested = existing.get("model")
    model = normalize_judge_model(
        requested or RECOMMENDED_JUDGE, allow_retired=allow_retired_judge
    )
    settings = {
        "mode": "official_api",
        "model": model,
        "recommended_judge": RECOMMENDED_JUDGE,
        "retired_judges": dict(RETIRED_JUDGES),
        "guard": "benchloop.upstream_guard.normalize_judge_model",
        "sanitize_answers": "benchloop.upstream_guard.sanitize_answer_for_judge",
        "settings": {
            "judge_model": model,
            "recommended_model": RECOMMENDED_JUDGE,
            "allow_retired": bool(allow_retired_judge),
        },
    }
    if isinstance(existing, dict):
        merged = dict(existing)
        merged.update(settings)
        return merged
    return settings


def _reference_date_metadata(
    suite: str,
    environment: dict[str, str],
):
    reference_date = eval_reference_date(suite, environment)
    if environment.get("LOGIS_EVAL_NOW_MS"):
        source = "LOGIS_EVAL_NOW_MS"
    elif environment.get("MIND2WEB2_EVAL_DATE"):
        source = "MIND2WEB2_EVAL_DATE"
    else:
        source = "upstream_guard.DEFAULT_EVAL_DATE"
    return reference_date, source


def verify_upstream_pin_before_audit(
    checkout: Path | str,
    pin: dict[str, Any],
    *,
    execute: bool = False,
    allow_checkout: bool = True,
) -> dict[str, Any]:
    """Verify/checkout the pinned upstream commit before audit/patch.

    In execute mode a mismatch is checked out (detached) and re-verified; any
    failure fails closed.  A non-git checkout is allowed only in plan mode for
    declarative fixture tests and is recorded as unverified.
    """
    path = Path(checkout)
    expected = str(pin["commit"])
    report: dict[str, Any] = {
        "checkout": str(path),
        "expected_commit": expected,
        "head": None,
        "head_before_checkout": None,
        "verified": False,
        "checked_out": False,
        "blocked": False,
        "status": "pending",
        "reason": None,
    }
    if not path.exists():
        report.update(
            status="not_checked_out",
            reason="checkout not present yet",
            blocked=bool(execute),
        )
        return report
    status = git_worktree_status(path)
    if not status.get("checked"):
        report.update(
            status="not_git_worktree",
            reason=f"checkout is not a git worktree: {status.get('reason')}",
            blocked=bool(execute),
        )
        return report
    head_cmd = _run_command(["git", "-C", str(path), "rev-parse", "HEAD"], timeout=30)
    if head_cmd is None or head_cmd.returncode != 0:
        report.update(
            status="head_unreadable",
            reason="unable to read checkout HEAD",
            blocked=bool(execute),
        )
        return report
    head = head_cmd.stdout.strip()
    report["head"] = head
    if head == expected:
        report.update(
            verified=True,
            status="verified",
            reason="HEAD matches pinned commit",
        )
        return report
    report["head_before_checkout"] = head
    if not execute or not allow_checkout:
        report.update(
            status="mismatch",
            blocked=True,
            reason=f"HEAD {head} != pinned commit {expected}",
        )
        return report
    checkout_cmd = _run_command(
        ["git", "-C", str(path), "checkout", "--detach", expected],
        timeout=300,
    )
    if checkout_cmd is None or checkout_cmd.returncode != 0:
        tail = "" if checkout_cmd is None else (checkout_cmd.stderr or checkout_cmd.stdout)[-1000:]
        report.update(
            status="checkout_failed",
            blocked=True,
            reason=f"failed to checkout pinned commit {expected}: {tail.strip()}",
        )
        return report
    report["checked_out"] = True
    head_after = _run_command(["git", "-C", str(path), "rev-parse", "HEAD"], timeout=30)
    after = head_after.stdout.strip() if head_after is not None and head_after.returncode == 0 else None
    report["head"] = after
    if after != expected:
        report.update(
            status="head_mismatch_after_checkout",
            blocked=True,
            reason=f"HEAD after checkout {after!r} != pinned commit {expected}",
        )
        return report
    report.update(
        verified=True,
        status="checked_out",
        reason="checked out and verified pinned commit",
    )
    return report


def bootstrap(
    suite: str,
    *,
    run_id: str,
    work_root: Path | str = "/content/work",
    drive_root: Path | str = "/content/drive/MyDrive/benchmark-runs",
    execute: bool = False,
    runtime: dict[str, Any] | None = None,
    patches: Iterable[Path | str | dict[str, Any]] | None = None,
    env: dict[str, str] | None = None,
    judge_model: str | None = None,
    allow_clean_worktree: bool = False,
    allow_retired_judge: bool = False,
    apply_builtin_overlays: bool = False,
    dataset_revision: str | None = None,
) -> dict[str, Any]:
    """Create the run layout and manifest; optionally clone upstream repos.

    ``execute=False`` is planning mode.  ``execute=True`` may promote a clean,
    audited run toward OFFICIAL_LOOP_R; a dirty target checkout, unresolved
    Mind2Web 2 audit finding, or unresolved Online-Mind2Web dataset revision
    fails closed with ``BootstrapBlockedError``.
    """
    plan = plan_bootstrap(
        suite, work_root=work_root, drive_root=drive_root, run_id=run_id
    )
    for directory in plan["directories"]:
        Path(directory).mkdir(parents=True, exist_ok=True)
    environment = dict(env) if env is not None else dict(os.environ)
    is_colab = bool(environment.get("COLAB_RELEASE_TAG")) or Path("/content").is_dir()
    pin = plan["pin"]
    checkout = Path(plan["checkout"])
    store = RunStore(plan["run_dir"])
    existing_manifest = store.load_manifest() if store.manifest_path.exists() else None
    reference_date, reference_date_source = _reference_date_metadata(suite, environment)
    judge = _judge_settings(
        judge_model,
        allow_retired_judge=allow_retired_judge,
        existing=(existing_manifest or {}).get("judge"),
    )
    revision_resolution = resolve_dataset_revision(
        suite, explicit=dataset_revision, env=environment
    )
    revision_must_be_resolved = bool(revision_resolution["revision_must_be_resolved"])
    dataset_record = {
        "hf_repo": pin["dataset"],
        "revision": revision_resolution["revision"],
        "revision_must_be_resolved": revision_must_be_resolved,
        "revision_source": revision_resolution["source"],
    }
    answers_per_task = 3 if suite == "mind2web2" else 1
    if existing_manifest is None:
        manifest = store.create_run(
            run_id=run_id,
            suite=suite,
            track="official_candidate",
            code={
                "benchmark_commit": benchmark_commit(),
                "upstream_repo": pin["repo"],
                "upstream_commit": pin["commit"],
            },
            dataset=dataset_record,
            runtime=runtime or collect_preflight(workdir=work_root),
            agent={"name": None, "mode": "api_or_local", "answers_per_task": answers_per_task},
            judge=judge,
        )
    else:
        manifest = existing_manifest

    code = dict(manifest.get("code") or {})
    code.setdefault("benchmark_commit", benchmark_commit())
    code.setdefault("upstream_repo", pin["repo"])
    code.setdefault("upstream_commit", pin["commit"])
    code["upstream_pin_evidence"] = {
        "repo": pin["repo"],
        "commit": pin["commit"],
        "dataset": pin["dataset"],
        "dataset_revision": revision_resolution["revision"],
        "checkout": str(checkout),
        "pin_source": "benchloop.colab.bootstrap.SUITE_PINS",
        "overlay_never_changes_upstream_pin": True,
    }

    base_update: dict[str, Any] = {
        "code": code,
        "dataset": dataset_record,
        "revision_must_be_resolved": revision_must_be_resolved,
        "judge": judge,
        "judge_settings": judge.get("settings"),
        "eval_reference_date": reference_date.isoformat(),
        "MIND2WEB2_EVAL_DATE": reference_date.isoformat(),
        "reference_date_source": reference_date_source,
        "is_colab": is_colab,
    }
    revision_gap = (
        "online-mind2web dataset revision unresolved; set "
        f"{ONLINE_MIND2WEB_REVISION_ENV} or pass dataset_revision "
        "(revision_must_be_resolved=true)"
        if suite == "online-mind2web" and revision_must_be_resolved
        else None
    )

    dirty_guard = enforce_dirty_worktree_guard(
        checkout,
        allow_clean_worktree=allow_clean_worktree,
        execute=execute,
        is_colab=is_colab,
    )
    if dirty_guard["blocked"]:
        reason = (
            "dirty worktree in target repo; OpenCode/user modifications block "
            "OFFICIAL_LOOP_R promotion"
        )
        manifest = store.update_manifest(
            **base_update,
            dirty_worktree=dirty_guard,
            official_candidate=True,
            audit_passed=False,
            official=False,
            promoted=False,
            official_loop_r={
                "tier": "OFFICIAL_LOOP_R",
                "candidate": True,
                "candidate_passed": False,
                "promoted": False,
                "blocked": True,
                "reason": reason,
                "official_score_required": True,
            },
            official_loop_r_blocked=True,
            unresolved_gaps=[dirty_guard["note"]],
        )
        if execute:
            raise BootstrapBlockedError(reason)
        return {"plan": plan, "manifest": manifest, "store": store, "dirty_worktree": dirty_guard}

    if execute and revision_gap:
        reason = revision_gap
        manifest = store.update_manifest(
            **base_update,
            dirty_worktree=dirty_guard,
            official_candidate=True,
            audit_passed=False,
            official=False,
            promoted=False,
            official_loop_r={
                "tier": "OFFICIAL_LOOP_R",
                "candidate": True,
                "candidate_passed": False,
                "promoted": False,
                "blocked": True,
                "reason": reason,
                "official_score_required": True,
            },
            official_loop_r_blocked=True,
            unresolved_gaps=[reason],
        )
        raise BootstrapBlockedError(reason)

    if execute and not checkout.exists():
        for command in plan["commands"]:
            completed = _run_command(command, timeout=900)
            if completed is None or completed.returncode != 0:
                stderr = "" if completed is None else completed.stderr[-2000:]
                raise RuntimeError(f"bootstrap command failed: {command}\n{stderr}")
        dirty_guard = enforce_dirty_worktree_guard(
            checkout,
            allow_clean_worktree=allow_clean_worktree,
            execute=execute,
            is_colab=is_colab,
        )
        if dirty_guard["blocked"]:
            reason = (
                "dirty worktree in target repo; OpenCode/user modifications block "
                "OFFICIAL_LOOP_R promotion"
            )
            manifest = store.update_manifest(
                **base_update,
                dirty_worktree=dirty_guard,
                official_candidate=True,
                audit_passed=False,
                official=False,
                promoted=False,
                official_loop_r={
                    "tier": "OFFICIAL_LOOP_R",
                    "candidate": True,
                    "candidate_passed": False,
                    "promoted": False,
                    "blocked": True,
                    "reason": reason,
                    "official_score_required": True,
                },
                official_loop_r_blocked=True,
                unresolved_gaps=[dirty_guard["note"]],
            )
            raise BootstrapBlockedError(reason)

    # Verify/checkout the upstream pin BEFORE any overlay patch or AST audit.
    pin_guard = verify_upstream_pin_before_audit(
        checkout,
        pin,
        execute=execute,
        allow_checkout=True,
    )
    base_update["pin_verification"] = pin_guard
    if pin_guard["blocked"]:
        reason = f"upstream pin verification failed: {pin_guard['reason']}"
        manifest = store.update_manifest(
            **base_update,
            dirty_worktree=dirty_guard,
            official_candidate=True,
            audit_passed=False,
            official=False,
            promoted=False,
            official_loop_r={
                "tier": "OFFICIAL_LOOP_R",
                "candidate": True,
                "candidate_passed": False,
                "promoted": False,
                "blocked": True,
                "reason": reason,
                "official_score_required": True,
            },
            official_loop_r_blocked=True,
            unresolved_gaps=[reason],
        )
        if execute:
            raise BootstrapBlockedError(reason)
        return {
            "plan": plan,
            "manifest": manifest,
            "store": store,
            "dirty_worktree": dirty_guard,
            "pin_verification": pin_guard,
        }

    overlay_root = Path(work_root) / "overlays" / run_id
    patch_records: list[dict[str, Any]] = []
    for patch_path, reason in _normalize_patch_specs(patches):
        patch_records.append(
            apply_overlay_patch(patch_path, checkout, overlay_root, reason=reason)
        )
    if apply_builtin_overlays and suite == "mind2web2":
        buy_monitor = checkout / "eval_scripts" / "dev_set" / "buy_monitor.py"
        if buy_monitor.is_file():
            destination = overlay_root / "eval_scripts" / "dev_set" / "buy_monitor.py"
            try:
                overlay_result = apply_buy_monitor_overlay(buy_monitor, destination)
                record = {
                    "path": str(buy_monitor),
                    "reason": "built-in upstream_guard overlay BI-2026-021 (buy_monitor for-in-len)",
                    "sha256": _sha256_file(buy_monitor),
                    "applied": bool(overlay_result.get("changed")),
                    "effective": True,
                    "already_applied": not bool(overlay_result.get("changed")),
                    "status": "applied" if overlay_result.get("changed") else "no_change",
                    "reverse_check": False,
                    "target_files": ["eval_scripts/dev_set/buy_monitor.py"],
                    "overlay_root": str(overlay_root),
                    "overlay_sha256": {
                        "eval_scripts/dev_set/buy_monitor.py": overlay_result.get("sha256")
                    },
                    "upstream_unchanged": True,
                    "error": None,
                }
            except Exception as exc:  # pragma: no cover - defensive
                record = {
                    "path": str(buy_monitor),
                    "reason": "built-in upstream_guard overlay BI-2026-021",
                    "sha256": _sha256_file(buy_monitor),
                    "applied": False,
                    "effective": False,
                    "status": "apply_failed",
                    "error": str(exc),
                }
            patch_records.append(record)

    original_audit: dict[str, Any] | None = None
    overlay_audit: dict[str, Any] | None = None
    remaining_findings: list[dict[str, Any]] = []
    resolved_findings: list[dict[str, Any]] = []
    unresolved_gaps: list[str] = []
    patch_errors: list[str] = []
    audit_blocked = False
    if suite == "mind2web2":
        original_audit = audit_mind2web2_eval_scripts(checkout)
        overlay_has_files = overlay_root.is_dir() and any(
            overlay_root.rglob("*.py")
        )
        if overlay_has_files:
            overlay_audit = audit_mind2web2_eval_scripts(overlay_root)
        remaining_findings, resolved_findings = _combine_audit_findings(
            original_audit, overlay_audit
        )

        def _non_finding_gaps(report: dict[str, Any] | None) -> list[str]:
            if not report:
                return []
            finding_gaps = {
                f"{item.get('kind')} at {item.get('path')}:{item.get('line')}"
                for item in report.get("findings") or []
            }
            return [
                gap
                for gap in report.get("unresolved_gaps") or []
                if gap not in finding_gaps
            ]

        unresolved_gaps.extend(_non_finding_gaps(original_audit))
        unresolved_gaps.extend(_non_finding_gaps(overlay_audit))
        unresolved_gaps.extend(
            f"{item.get('kind')} at {item.get('path')}:{item.get('line')}"
            for item in remaining_findings
        )
        patch_errors = [
            f"{record.get('path')}: {record.get('status')}: {record.get('error')}"
            for record in patch_records
            if not record.get("effective")
        ]
        if not patch_records and original_audit.get("findings"):
            unresolved_gaps.append(
                "no overlay .patch supplied; "
                f"{len(original_audit['findings'])} audited finding(s) remain unresolved"
            )
        if remaining_findings:
            unresolved_gaps.append(
                f"{len(remaining_findings)} Mind2Web 2 AST audit finding(s) remain after overlay"
            )
        unresolved_gaps.extend(patch_errors)
        unresolved_gaps = sorted(dict.fromkeys(unresolved_gaps))
        audit_blocked = bool(
            remaining_findings
            or patch_errors
            or (execute and not original_audit.get("scanned"))
        )
    else:
        original_audit = {
            "schema": MIND2WEB2_AST_AUDIT_SCHEMA,
            "applicable": False,
            "suite": suite,
            "executed_upstream_code": False,
            "findings": [],
            "unresolved_gaps": [],
        }

    try:
        guard_contract = upstream_patch_manifest()
        patch_contract = load_patch_contract()
        guard_contract["loaded_entries"] = len(patch_contract.get("entries") or [])
    except Exception as exc:  # pragma: no cover - defensive
        guard_contract = {"error": str(exc)}

    integrity_blocked = bool(audit_blocked)
    if revision_gap:
        unresolved_gaps = sorted(dict.fromkeys([*unresolved_gaps, revision_gap]))
    official_blocked = bool(integrity_blocked or revision_gap)
    if suite == "mind2web2":
        audit_scanned = bool(
            (original_audit or {}).get("scanned")
            or (overlay_audit or {}).get("scanned")
        )
        audit_passed = bool(
            audit_scanned
            and not integrity_blocked
            and not unresolved_gaps
        )
    else:
        audit_passed = not integrity_blocked
    if audit_blocked:
        reason = "unresolved Mind2Web 2 AST audit findings or overlay patch failure"
    elif revision_gap:
        reason = revision_gap
    elif audit_passed:
        reason = "audit passed; official score not recorded yet (requires full official scorer run)"
    else:
        reason = "audit not completed yet; official score not recorded"
    upstream_audit = dict(original_audit or {})
    if suite == "mind2web2":
        upstream_audit.update(
            {
                "overlay_root": str(overlay_root),
                "overlay_audit": overlay_audit,
                "remaining_findings": remaining_findings,
                "resolved_findings": resolved_findings,
                "patch_errors": patch_errors,
                "unresolved_gaps": unresolved_gaps,
            }
        )
    manifest = store.update_manifest(
        **base_update,
        applied_harness_patches=patch_records,
        upstream_audit=upstream_audit,
        upstream_guard_contract=guard_contract,
        dirty_worktree=dirty_guard,
        unresolved_gaps=unresolved_gaps,
        official_candidate=True,
        audit_passed=audit_passed,
        official=False,
        promoted=False,
        official_loop_r={
            "tier": "OFFICIAL_LOOP_R",
            "candidate": True,
            "candidate_passed": bool(audit_passed and not revision_gap),
            "promoted": False,
            "blocked": official_blocked,
            "reason": reason,
            "official_score_required": True,
        },
        official_loop_r_blocked=official_blocked,
    )
    if execute and official_blocked:
        raise BootstrapBlockedError(reason)
    if execute and checkout.exists():
        head = _run_command(["git", "-C", str(checkout), "rev-parse", "HEAD"], timeout=30)
        current = head.stdout.strip() if head is not None and head.returncode == 0 else None
        if current != pin["commit"]:
            raise BootstrapBlockedError(
                f"upstream pin changed after audit/patch: HEAD {current!r} != {pin['commit']}"
            )
    return {
        "plan": plan,
        "manifest": manifest,
        "store": store,
        "audit": upstream_audit,
        "patches": patch_records,
        "dirty_worktree": dirty_guard,
        "pin_verification": pin_guard,
    }
