#!/usr/bin/env python3
"""Colab CLI + T4 driver for the Mind2Web 2 official-track environment.

Run inside a Colab runtime, normally via:

    colab exec -s mw2-t4 --timeout 1800 -f scripts/colab_cli_t4_driver.py

It expects the benchmark git bundle at ``/content/benchmark.bundle`` (uploaded
with ``colab upload``).  The driver:

1. clones the bundle to /content/work/benchmark (main branch),
2. runs the Colab preflight (writes /content/benchmark-runs/preflight_t4.json),
3. runs ``bootstrap(execute=True, apply_builtin_overlays=True)`` for Mind2Web 2,
4. runs the official prerequisite gate and records its errors,
5. zips the evidence to /content/colab_t4_evidence.zip.

It never fabricates task ids, answers, API keys or an official score.  The
bootstrap audit gate is expected to block until the upstream AST findings are
resolved by reviewed overlay patches; this driver records that outcome instead
of pretending the official track completed.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

WORK = Path(os.environ.get("BENCHLOOP_COLAB_WORK_ROOT", "/content/work"))
RUN_ROOT = Path(os.environ.get("BENCHLOOP_COLAB_RUN_ROOT", "/content/benchmark-runs"))
BUNDLE = Path(os.environ.get("BENCHLOOP_COLAB_BUNDLE", "/content/benchmark.bundle"))
REPO = WORK / "benchmark"
SUMMARY_NAME = "colab_cli_t4_summary.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run(args: list[str], cwd: str | None = None, timeout: int = 1800) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def _prepare_repo() -> dict:
    WORK.mkdir(parents=True, exist_ok=True)
    if not (REPO / ".git").is_dir():
        clone = _run(["git", "clone", str(BUNDLE), str(REPO)])
        if clone.returncode != 0:
            raise RuntimeError(f"git clone from bundle failed: {clone.stderr[-1000:]}")
    # A bundle has no remote HEAD; checkout main explicitly (same as the CUA run).
    checkout = _run(["git", "-C", str(REPO), "checkout", "main"])
    if checkout.returncode != 0:
        raise RuntimeError(f"git checkout main failed: {checkout.stderr[-1000:]}")
    fetch = _run(["git", "-C", str(REPO), "fetch", str(BUNDLE), "main"])
    if fetch.returncode == 0:
        reset = _run(["git", "-C", str(REPO), "reset", "--hard", "FETCH_HEAD"])
        if reset.returncode != 0:
            raise RuntimeError(f"git reset to bundle main failed: {reset.stderr[-1000:]}")
    head = _run(["git", "-C", str(REPO), "rev-parse", "HEAD"]).stdout.strip()
    status = _run(["git", "-C", str(REPO), "status", "--porcelain"]).stdout.strip()
    return {"head": head, "clean": not bool(status), "status_porcelain": status[:1000]}


def main() -> int:
    started = _utc_now()
    RUN_ROOT.mkdir(parents=True, exist_ok=True)
    repo_info = _prepare_repo()

    sys.path.insert(0, str(REPO / "src"))
    os.chdir(REPO)

    from benchloop.colab.bootstrap import BootstrapBlockedError, bootstrap
    from benchloop.colab.preflight import write_preflight

    preflight_path = RUN_ROOT / "preflight_t4.json"
    preflight = write_preflight(preflight_path, workdir=str(WORK))
    recommendation = preflight.get("recommendation", {}).get("mind2web2")
    gpus = preflight.get("gpu") or []
    gpu = gpus[0] if gpus else {}

    run_id = "colab-mw2-t4-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    run_dir = RUN_ROOT / run_id

    overlay_patch = REPO / "contracts" / "overlays" / "mind2web2_eval_guard_2026-12-23.patch"
    patches = [overlay_patch] if overlay_patch.is_file() else []
    judge_model = (
        os.environ.get("CORALBRICKS_MODEL")
        or os.environ.get("MIND2WEB2_JUDGE_MODEL")
        or ""
    ).strip() or None
    use_builtin_overlay = not patches

    bootstrap_error = None
    bootstrap_result = None
    try:
        bootstrap_result = bootstrap(
            "mind2web2",
            run_id=run_id,
            work_root=str(WORK),
            drive_root=str(RUN_ROOT),
            execute=True,
            judge_model=judge_model,
            patches=patches,
            apply_builtin_overlays=use_builtin_overlay,
        )
    except Exception as exc:  # BootstrapBlockedError is the expected gate outcome.
        bootstrap_error = f"{type(exc).__name__}: {exc}"

    manifest_path = run_dir / "run_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    audit = manifest.get("upstream_audit") if isinstance(manifest.get("upstream_audit"), dict) else {}
    findings = audit.get("remaining_findings") or []
    by_kind: dict[str, int] = {}
    for finding in findings:
        kind = str(finding.get("kind") or "unknown")
        by_kind[kind] = by_kind.get(kind, 0) + 1

    gate_proc = _run(
        [sys.executable, str(REPO / "scripts" / "colab_mind2web2_official.py"), "gate", "--run-dir", str(run_dir), "--json"],
        cwd=str(REPO),
    )
    try:
        gate = json.loads(gate_proc.stdout)
    except json.JSONDecodeError:
        gate = {"parse_error": gate_proc.stdout[-1000:], "stderr": gate_proc.stderr[-1000:]}

    summary = {
        "schema": "colab_cli_t4_summary_v1",
        "started_at": started,
        "finished_at": _utc_now(),
        "run_id": run_id,
        "run_dir": str(run_dir),
        "repo": repo_info,
        "runtime": {
            "is_colab": preflight.get("is_colab"),
            "python": preflight.get("python"),
            "cpu_count": preflight.get("cpu_count"),
            "ram_gb": preflight.get("ram_gb"),
            "disk_free_gb": preflight.get("disk_free_gb"),
            "gpu": gpus,
            "gpu_backend": gpu.get("name"),
            "vram_mib": gpu.get("memory_mib"),
            "compute_cap": gpu.get("compute_cap"),
            "runtime_profile": preflight.get("runtime_profile"),
            "precision_policy": preflight.get("precision_policy"),
            "secrets_present": preflight.get("secrets_present"),
            "recommendation_mind2web2": recommendation,
        },
        "bootstrap": {
            "execute": True,
            "apply_builtin_overlays": use_builtin_overlay,
            "overlay_patch": str(overlay_patch) if patches else None,
            "judge_model": judge_model,
            "blocked": bool(bootstrap_error),
            "error": bootstrap_error,
            "audit_passed": manifest.get("audit_passed"),
            "official_loop_r_blocked": manifest.get("official_loop_r_blocked"),
            "official": manifest.get("official"),
            "official_score": manifest.get("official_score"),
            "unresolved_gaps_count": len(manifest.get("unresolved_gaps") or []),
            "remaining_findings_total": len(findings),
            "remaining_findings_by_kind": by_kind,
            "applied_harness_patches": manifest.get("applied_harness_patches") or [],
            "manifest_status": manifest.get("status"),
        },
        "official_gate": {
            "passed": gate.get("passed"),
            "errors": gate.get("errors"),
            "checks_keys": sorted((gate.get("checks") or {}).keys()),
            "returncode": gate_proc.returncode,
        },
        "artifacts": {
            "preflight": str(preflight_path),
            "run_manifest": str(manifest_path),
            "summary": str(run_dir / "artifacts" / SUMMARY_NAME),
            "evidence_zip": "/content/colab_t4_evidence.zip",
        },
    }

    artifacts = run_dir / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    summary_path = artifacts / SUMMARY_NAME
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (RUN_ROOT / SUMMARY_NAME).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    zip_path = Path("/content/colab_t4_evidence.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(RUN_ROOT.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(RUN_ROOT))

    print(json.dumps({
        "run_id": run_id,
        "repo_head": repo_info["head"],
        "repo_clean": repo_info["clean"],
        "gpu": gpu.get("name"),
        "vram_mib": gpu.get("memory_mib"),
        "compute_cap": gpu.get("compute_cap"),
        "cpu_count": preflight.get("cpu_count"),
        "ram_gb": preflight.get("ram_gb"),
        "bootstrap_blocked": bool(bootstrap_error),
        "bootstrap_error": bootstrap_error,
        "audit_passed": manifest.get("audit_passed"),
        "official_loop_r_blocked": manifest.get("official_loop_r_blocked"),
        "unresolved_gaps_count": len(manifest.get("unresolved_gaps") or []),
        "remaining_findings_by_kind": by_kind,
        "gate_passed": gate.get("passed"),
        "gate_errors": gate.get("errors"),
        "evidence_zip": str(zip_path),
        "zip_bytes": zip_path.stat().st_size,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
