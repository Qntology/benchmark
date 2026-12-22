#!/usr/bin/env python3
"""Generate thin Colab launcher notebooks (no secrets, no embedded outputs)."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks"


def notebook(cells: list[tuple[str, str]]) -> dict:
    return {
        "cells": [
            {
                "cell_type": kind,
                "metadata": {},
                "source": [line + "\n" for line in source.splitlines()],
                **({"outputs": [], "execution_count": None} if kind == "code" else {}),
            }
            for kind, source in cells
        ],
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


COMMON = """import json
import os
import subprocess
import sys
from pathlib import Path


def _ensure_repo(url, path, branch=None):
    path = Path(path)
    if (path / '.git').is_dir():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    slug = url.removeprefix('https://github.com/').removesuffix('.git')
    try:
        from google.colab import github
        github.clone_repo(slug, str(path), branch=branch)
        return path
    except Exception:
        pass
    command = ['git', 'clone']
    if branch:
        command += ['--branch', branch]
    command += [url, str(path)]
    subprocess.run(command, check=True)
    return path


REPO = Path(os.environ.get('BENCHMARK_REPO', '/content/work/benchmark'))
_ensure_repo('https://github.com/Qntology/benchmark.git', REPO, 'main')
sys.path.insert(0, str(REPO / 'src'))
DRIVE_ROOT = Path('/content/drive/MyDrive/benchmark-runs')
RUN_ROOT = Path(
    os.environ.get(
        'BENCHMARK_RUN_ROOT',
        str(DRIVE_ROOT if DRIVE_ROOT.exists() else Path('/content/benchmark-runs')),
    )
)
"""

NOTEBOOKS = {
    "00_preflight.ipynb": [
        (
            "markdown",
            "# 00 · Preflight\n\n측정만 한다. 비밀값은 출력하지 않는다. "
            "기본 표준 shard/로컬 WebJudge-7B 실행 런타임은 **NVIDIA L4 (24GB VRAM)**이며, "
            "A100-40GB, A100-80GB, Pro+ H100은 30B 로컬 코딩 모델 서빙·특수 개발용 상위 폴백이다. "
            "H100/Colab Pro는 보장이 아니므로 실제 자원을 확인한다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.preflight import write_preflight

report = write_preflight(RUN_ROOT / 'preflight.json', workdir=REPO)
print(json.dumps({
    'is_colab': report['is_colab'],
    'cpu_count': report['cpu_count'],
    'ram_gb': report['ram_gb'],
    'disk_free_gb': report['disk_free_gb'],
    'gpu': report['gpu'],
    'precision_policy': report['precision_policy'],
    'secrets_present': report['secrets_present'],
    'standard_runtime': report['recommendation']['standard_runtime'],
    'recommended_runtime': report['recommendation']['recommended_runtime'],
    'recommendation': report['recommendation'],
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "01_bootstrap.ipynb": [
        (
            "markdown",
            "# 01 · Bootstrap\n\nDrive를 마운트하고 Secrets를 환경변수로 주입한 뒤, "
            "suite별 upstream을 고정 커밋으로 clone한다. `RUN_ID`를 정해 재개에 쓴다. "
            "기본은 계획 모드(execute=False)다. 대상 저장소가 dirty이면 official:false로 "
            "OFFICIAL_LOOP_R 승격이 차단된다. overlay `.patch`는 work overlay에만 적용된다.",
        ),
        (
            "code",
            """from google.colab import drive, userdata
drive.mount('/content/drive')

import os
for name in ('HF_TOKEN', 'OPENAI_API_KEY'):
    try:
        os.environ[name] = userdata.get(name)
    except Exception:
        pass
""",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.bootstrap import bootstrap

SUITE = 'mind2web2'  # or 'online-mind2web'
RUN_ID = 'colab-mw2-20261222T140000'
EXECUTE = False  # planning mode by default (execute=False); review before enabling
PATCHES = []  # optional [{'path': '/path/to/overlay.patch', 'reason': 'compatible overlay'}]
result = bootstrap(
    SUITE,
    run_id=RUN_ID,
    work_root=Path('/content/work'),
    drive_root=RUN_ROOT,
    execute=EXECUTE,
    patches=PATCHES,
)
print(json.dumps({
    'manifest': result['manifest'],
    'dirty_worktree': result.get('dirty_worktree'),
    'audit': result.get('audit'),
    'patches': result.get('patches'),
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "02_mind2web2_shard.ipynb": [
        (
            "markdown",
            "# 02 · Mind2Web 2 official scorer shard\n\n"
            "official private-120/full-130 task manifest를 검증해 7개 shard(각 최대 20개)로 나눈 뒤, "
            "3개 비어 있지 않은 답변(answer_1..3.md)이 준비된 shard만 공식 scorer로 채점한다. "
            "기본은 계획만 출력한다(execute=False). manifest의 감사 findings, overlay patch, "
            "eval_reference_date, gpt-6-luna judge 설정, upstream pin/clean commit을 확인한다. "
            "에이전트 rollout은 실제 명령이 있을 때만 실행되며, 없으면 명시적으로 차단된다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import RunStore
from benchloop.colab.mind2web2_official import (
    MIND2WEB2_ANSWERS_PER_TASK,
    load_run_official_task_manifest,
    prepare_official_task_manifest,
)
from benchloop.colab.mind2web2_rollout import run_mind2web2_rollout
from benchloop.colab.runners import run_scorer_shard

RUN_DIR = RUN_ROOT / 'colab-mw2-20261222T140000'
AGENT_NAME = 'my-agent'
# Supplied gated task-ID manifest (private 120 or full 130); never invent ids.
TASK_MANIFEST_JSON = os.environ.get('MIND2WEB2_TASK_MANIFEST_JSON', '')
if TASK_MANIFEST_JSON:
    prepare_official_task_manifest(TASK_MANIFEST_JSON, RUN_DIR)
official = load_run_official_task_manifest(RUN_DIR)  # fails closed if missing/invalid
SHARD_INDEX = int(os.environ.get('MIND2WEB2_SHARD_INDEX', '0'))
shard = official['shard_plan']['shards'][SHARD_INDEX]
TASK_IDS = shard['task_ids']
print(json.dumps({
    'coverage': official['coverage'],
    'task_count': official['task_count'],
    'shard_count': official['shard_plan']['shard_count'],
    'shard_index': shard['shard_index'],
    'shard_task_count': len(TASK_IDS),
}, ensure_ascii=False, indent=2))

# Optional generic rollout bridge: requires a real agent command (never fabricated).
ROLLOUT_EXECUTE = False
rollout = run_mind2web2_rollout(
    RUN_DIR,
    agent_name=AGENT_NAME,
    task_ids=TASK_IDS,
    command=os.environ.get('BENCHLOOP_MIND2WEB2_AGENT_COMMAND', ''),
    execute=ROLLOUT_EXECUTE,
)
print(json.dumps({'rollout': {k: rollout.get(k) for k in ('executed', 'ok', 'blocked', 'reason', 'command')}}, ensure_ascii=False, indent=2))

store = RunStore(RUN_DIR)
result = run_scorer_shard(
    store,
    suite='mind2web2',
    task_ids=TASK_IDS,
    artifacts_root=RUN_DIR,
    agent_name=AGENT_NAME,
    answers_per_task=MIND2WEB2_ANSWERS_PER_TASK,
    shard_size=20,
    execute=False,  # 검토 후 True
)
print(json.dumps(result, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "03_online_mind2web_shard.ipynb": [
        (
            "markdown",
            "# 03 · Online-Mind2Web v2 official shard\n\n"
            "official 300-task manifest를 6개 shard(각 50개)로 검증한 뒤, "
            "trajectory/<task_id>/result.json(과제당 1개)이 online-mind2web-v2 사전검증과 "
            "expected human reference_length를 통과한 shard만 WebJudge로 한 번에 채점한다"
            "(upstream에 task filter가 없으므로 shard 디렉터리를 staging해 1회 호출). "
            "기본은 계획만 출력한다(execute=False). 롤아웃은 실제 agent 명령과 "
            "clean-egress/live-web 준비 확인(BENCHLOOP_ONLINE_CLEAN_EGRESS_OK=1)이 있을 때만 실행된다. "
            "Dillard's/DMV/BBB형 결제·개인정보 POST 쓰기는 선언적 write interception 정책으로 차단하고 "
            "최종 상태를 캡처한다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import RunStore
from benchloop.colab.online_official import (
    ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    load_run_online_official_task_manifest,
    prepare_online_official_task_manifest,
    resolve_online_reference_lengths,
)
from benchloop.colab.online_rollout import run_online_mind2web_rollout
from benchloop.colab.preflight import online_clean_egress_readiness
from benchloop.colab.runners import (
    build_write_interception_config,
    run_scorer_shard,
    task_ids_for_suite,
    validate_online_mind2web_artifact,
)

RUN_DIR = RUN_ROOT / 'colab-omw-20261222T140000'
AGENT_NAME = 'my-agent'
# Supplied official 300-task manifest; never invent ids or dataset revision.
TASK_MANIFEST_JSON = os.environ.get('ONLINE_MIND2WEB_TASK_MANIFEST_JSON', '')
if TASK_MANIFEST_JSON:
    prepare_online_official_task_manifest(TASK_MANIFEST_JSON, RUN_DIR)
try:
    official = load_run_online_official_task_manifest(RUN_DIR)  # fails closed if missing/invalid
    SHARD_INDEX = int(os.environ.get('ONLINE_MIND2WEB_SHARD_INDEX', '0'))
    shard = official['shard_plan']['shards'][SHARD_INDEX]
    TASK_IDS = shard['task_ids']
    print(json.dumps({
        'coverage': official['coverage'],
        'task_count': official['task_count'],
        'shard_count': official['shard_plan']['shard_count'],
        'shard_size': official['shard_plan']['shard_size'],
        'shard_index': shard['shard_index'],
        'shard_task_count': len(TASK_IDS),
    }, ensure_ascii=False, indent=2))
except ValueError as exc:
    print(json.dumps({'official_manifest_blocked': str(exc)}, ensure_ascii=False, indent=2))
    TASK_IDS = task_ids_for_suite('online-mind2web')

REFERENCE_LENGTHS = resolve_online_reference_lengths(env=os.environ)
print(json.dumps({
    'reference_lengths_loaded': len(REFERENCE_LENGTHS),
    'reference_lengths_complete': all(task_id in REFERENCE_LENGTHS for task_id in TASK_IDS),
}, ensure_ascii=False, indent=2))

write_policy = build_write_interception_config(
    'dillards-dmv-bbb-policy-example',
    task="Complete a Dillard's checkout payment or DMV/BBB personal-information form",
)
print(json.dumps({
    'block_methods': write_policy['block_methods'],
    'risk': write_policy['risk'],
    'final_state_capture': write_policy['final_state_capture'],
    'clean_egress': online_clean_egress_readiness(env=os.environ),
}, ensure_ascii=False, indent=2))

# Optional generic rollout bridge: requires a real agent command + clean egress.
ROLLOUT_EXECUTE = False
rollout = run_online_mind2web_rollout(
    RUN_DIR,
    agent_name=AGENT_NAME,
    task_ids=TASK_IDS,
    command=os.environ.get('BENCHLOOP_ONLINE_MIND2WEB_AGENT_COMMAND', ''),
    execute=ROLLOUT_EXECUTE,
    expected_reference_lengths=REFERENCE_LENGTHS,
)
print(json.dumps({
    'rollout': {k: rollout.get(k) for k in ('executed', 'ok', 'blocked', 'reason', 'command')},
}, ensure_ascii=False, indent=2))
if TASK_IDS:
    first_result = RUN_DIR / 'trajectories' / TASK_IDS[0] / 'result.json'
    print(json.dumps(validate_online_mind2web_artifact(TASK_IDS[0], first_result), ensure_ascii=False, indent=2))

store = RunStore(RUN_DIR)
result = run_scorer_shard(
    store,
    suite='online-mind2web',
    task_ids=TASK_IDS,
    artifacts_root=RUN_DIR,
    agent_name=AGENT_NAME,
    answers_per_task=ONLINE_MIND2WEB_ANSWERS_PER_TASK,
    shard_size=len(TASK_IDS),
    expected_reference_lengths=REFERENCE_LENGTHS,
    execute=False,  # 검토 후 True
)
print(json.dumps({
    'executed': result.get('executed'),
    'blocked': result.get('blocked'),
    'reason': result.get('reason'),
    'plan_tasks': len(result.get('plan', [])),
    'results': result.get('results'),
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "05_candle_gpu_backend.ipynb": [
        (
            "markdown",
            "# 05 · candle-rocm-vulkan GPU backend\n\n"
            "CUDA/ROCm/Vulkan 중 사용 가능한 백엔드를 빌드하고, Python ctypes 바인딩으로 "
            "matmul을 실행해 CPU reference와 대조한다. 이 결과는 환경 검증이며 공식 "
            "벤치마크 점수가 아니다. 기본 표준 런타임은 L4 24GB이며 A100/H100은 상위 폴백이다.",
        ),
        (
            "code",
            COMMON
            + """
import shutil
import subprocess
from benchloop.colab.gpu_backend import detect_gpu_backends

print(json.dumps(detect_gpu_backends(), ensure_ascii=False, indent=2))
if shutil.which('cargo') is None:
    subprocess.run(
        'curl --proto "=https" --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y',
        shell=True,
        check=True,
    )
    os.environ['PATH'] = str(Path.home() / '.cargo/bin') + ':' + os.environ['PATH']
""",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.gpu_backend import detect_gpu_backends, run_candle_accel_check

CANDLE = _ensure_repo(
    'https://github.com/sungu-che/candle-rocm-vulkan.git',
    os.environ.get('CANDLE_REPO', '/content/work/candle-rocm-vulkan'),
    'master',
)
detection = detect_gpu_backends()
# Colab GPU 런타임은 CUDA 우선. ROCm/Vulkan만 있으면 해당 feature를 쓴다.
if detection['cuda']['available']:
    features = 'cuda'
elif detection['rocm']['available']:
    features = 'rocm'
elif detection['vulkan']['available']:
    features = 'vulkan'
else:
    features = None
report = run_candle_accel_check(
    CANDLE,
    backend='auto',
    size=1024,
    iters=20,
    warmup=3,
    build=True,
    features=features,
    output_path=RUN_ROOT / 'candle_gpu_backend_runs.jsonl',
    timeout=1800,
)
print(json.dumps({
    'ok': report['ok'],
    'gpu_verified': report['gpu_verified'],
    'correctness_verified': report.get('correctness_verified'),
    'benchmark': report.get('benchmark', {}).get('result'),
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "04_aggregate.ipynb": [
        (
            "markdown",
            "# 04 · Aggregate\n\n공식 scorer 출력과 실행 상태만 모은다. "
            "Mind2Web 2 official_score는 120/130 전체 task manifest, 3답변, 7-shard plan, "
            "전체 task coverage가 있는 raw summary.json, 증거 파일 해시, clean/pinned commit이 "
            "모두 검증될 때만 기록한다. Online-Mind2Web v2 official_score는 300개 검증된 "
            "result.json+스크린샷, expected human reference_length 300개, 300개 전체를 덮는 "
            "raw WebJudge 출력, pinned dataset revision/clean upstream, clean benchmark commit, "
            "clean-egress 확인이 모두 검증될 때만 기록한다. 기본은 검증/계획만 수행한다"
            "(execute=False). checkpoint 승격은 `/content/work/<run_id>` → Drive `.part` → "
            "fsync → os.replace 순서로 하며, 검증된 Online-Mind2Web v2 300개 폴더만 "
            "`submission.zip`으로 묶는다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import (
    RunStore,
    package_submission_zip,
    package_verified_submission,
    promote_run_checkpoint,
)
from benchloop.colab.mind2web2_official import finalize_mind2web2_official_run
from benchloop.colab.online_official import (
    finalize_online_mind2web_official_run,
    package_online_mind2web_full_submission,
)

PROMOTE_CHECKPOINT = False  # review before promoting local work to Drive
PACKAGE_SUBMISSION = False
RECORD_OFFICIAL = False  # execute=False dry-run by default; review before recording
RUN_ID = os.environ.get('BENCHMARK_RUN_ID', '')
for run_dir in sorted(RUN_ROOT.iterdir()):
    if not (run_dir / 'run_manifest.json').is_file():
        continue
    store = RunStore(run_dir)
    manifest = store.load_manifest()
    tasks = store.read_tasks()
    print(run_dir.name, manifest['suite'], manifest['status'],
          'official_score=', manifest['official_score'],
          'official=', manifest.get('official'),
          'official_candidate=', manifest.get('official_candidate'),
          'audit_passed=', manifest.get('audit_passed'),
          'official_loop_r_blocked=', manifest.get('official_loop_r_blocked'),
          'tasks=', len(tasks))
    if manifest.get('suite') == 'mind2web2':
        official = finalize_mind2web2_official_run(
            store,
            agent_name=os.environ.get('MIND2WEB2_AGENT_NAME', ''),
            execute=RECORD_OFFICIAL,
        )
        print(json.dumps({
            'recorded': official.get('recorded'),
            'would_record': official.get('would_record'),
            'official': official.get('official'),
            'official_score': official.get('official_score'),
            'blocked': official.get('blocked'),
            'reason': official.get('reason'),
            'metrics': official.get('metrics'),
        }, ensure_ascii=False, indent=2))
    if manifest.get('suite') == 'online-mind2web':
        official = finalize_online_mind2web_official_run(
            store,
            agent_name=os.environ.get('ONLINE_MIND2WEB_AGENT_NAME', ''),
            expected_reference_lengths=(
                os.environ.get('BENCHLOOP_ONLINE_REFERENCE_LENGTHS', '') or None
            ),
            execute=RECORD_OFFICIAL,
        )
        print(json.dumps({
            'recorded': official.get('recorded'),
            'would_record': official.get('would_record'),
            'official': official.get('official'),
            'official_score': official.get('official_score'),
            'blocked': official.get('blocked'),
            'reason': official.get('reason'),
            'metrics': official.get('metrics'),
            'raw_output_path': official.get('raw_output_path'),
        }, ensure_ascii=False, indent=2))
    if PACKAGE_SUBMISSION and manifest.get('suite') == 'online-mind2web':
        print(package_online_mind2web_full_submission(
            run_dir,
            expected_reference_lengths=(
                os.environ.get('BENCHLOOP_ONLINE_REFERENCE_LENGTHS', '') or None
            ),
        ))
if PROMOTE_CHECKPOINT and RUN_ID:
    print(promote_run_checkpoint('/content/work', RUN_ROOT, RUN_ID))
""",
        ),
    ],
    "06_colab_osworld_local.ipynb": [
        (
            "markdown",
            "# 06 · OSWorld v2.1 local scenarios (NON-OFFICIAL)\n\n"
            "**official: false · official_score: null · scoring_mode: internal_scenario** — "
            "이 노트북은 공식 OSWorld v2.1이 아니며 전체 공식 task 실행도 아니다. "
            "공개 showcase 기반 로컬 시나리오 9개(쇼케이스 8 + task-hash manifest 무결성 1)만 "
            "순수 Python으로 실행한다. VM/KVM/Docker/외부 네트워크/공식 `BaseTask.evaluate()`를 "
            "사용하지 않으며 리더보드 비교도 하지 않는다. OSWL-07(Windows/Tauri WebView2)은 "
            "이 Colab 대상이 아니다. 기본은 계획 모드(`EXECUTE = False`)이며, 실행 시 기존 "
            "`osworld_v21_local.run_local_scenarios`가 repo-local `ledger/evidence/`와 "
            "ledger 파일을 기록한다(결과의 `writes` 참고).",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.nonofficial import run_osworld_local

EXECUTE = False  # plan mode by default; review before enabling
RUN_ID = os.environ.get('BENCHLOOP_OSWORLD_LOCAL_RUN_ID', '') or None
SCENARIO_IDS = None  # optional subset list, e.g. ['OSW21-000', 'OSW21-004']
result = run_osworld_local(
    execute=EXECUTE,
    run_id=RUN_ID,
    scenario_ids=SCENARIO_IDS,
)
print(json.dumps({
    'non_official': result['non_official'],
    'official': result['official'],
    'official_score': result['official_score'],
    'scoring_mode': result['scoring_mode'],
    'leaderboard_comparison': result['leaderboard_comparison'],
    'not_official_osworld': result['not_official_osworld'],
    'full_official_run': result['full_official_run'],
    'executed': result['executed'],
    'ok': result['ok'],
    'blocked': result.get('blocked'),
    'run_id': result.get('run_id'),
    'scenario_count': result.get('scenario_count'),
    'scenario_ids': result.get('scenario_ids'),
    'passed_count': result.get('passed_count'),
    'failed_count': result.get('failed_count'),
    'plan': result.get('plan') if not result['executed'] else None,
    'writes': result.get('writes'),
    'record': result.get('record'),
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "07_colab_minecraft_sim.ipynb": [
        (
            "markdown",
            "# 07 · Minecraft `minecraft_like` simulator sweep (NON-OFFICIAL)\n\n"
            "**official: false · official_score: null · official_leaderboard: false** — "
            "이 노트북은 공식 CUA-bench Game 점수가 아니다. 형제 `louis-vision` 체크아웃의 "
            "`apps/vision` `sandbox-game` 예제 `ladder_baseline`을 명시적 시드마다 "
            "순차적으로 실행해 로컬 `minecraft_like` 시뮬레이터 기준선만 검증/정규화/기록한다. "
            "GPU/CUDA/네트워크/사이드카가 필요 없고 병렬 실행도 하지 않는다. "
            "기본은 계획 모드(`EXECUTE = False`)이며 `cargo`를 실행하지 않는다. "
            "`BENCHLOOP_LOUIS_VISION_ROOT` 또는 sibling 경로(`/content/work/louis-vision`)를 "
            "지정한다. 체크아웃/예제/시드 출력이 없으면 fail-closed로 차단된다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.nonofficial import run_minecraft_sim_sweep

EXECUTE = False  # plan mode by default; no cargo run until reviewed
LOUIS_VISION_ROOT = os.environ.get(
    'BENCHLOOP_LOUIS_VISION_ROOT',
    str(REPO.parent / 'louis-vision'),
)
RUN_DIR = RUN_ROOT / 'colab-minecraft-sim'
SEEDS = None  # None -> default 1..30 + 20261222 (or explicit list, e.g. [1, 2, 3])
result = run_minecraft_sim_sweep(
    execute=EXECUTE,
    louis_vision_root=LOUIS_VISION_ROOT,
    run_dir=RUN_DIR,
    seeds=SEEDS,
)
print(json.dumps({
    'non_official': result['non_official'],
    'official': result['official'],
    'official_score': result['official_score'],
    'official_leaderboard': result['official_leaderboard'],
    'leaderboard_comparison': result['leaderboard_comparison'],
    'not_cua_bench_official': result['not_cua_bench_official'],
    'scoring_mode': result['scoring_mode'],
    'executed': result['executed'],
    'ok': result['ok'],
    'blocked': result.get('blocked'),
    'reason': result.get('reason'),
    'seed_count': result.get('seed_count'),
    'seeds': result.get('seeds'),
    'louis_vision_root': result.get('louis_vision_root'),
    'run_dir': result.get('run_dir'),
    'parallel': result.get('parallel'),
    'max_concurrency': result.get('max_concurrency'),
    'gpu_required': result.get('gpu_required'),
    'cuda_required': result.get('cuda_required'),
    'sidecar_required': result.get('sidecar_required'),
    'network_required': result.get('network_required'),
    'plan': result.get('plan') if not result['executed'] else None,
    'record': result.get('record'),
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
}


def validate_notebooks(out_dir: Path = OUT) -> list[str]:
    """Return validation errors for generated notebooks (JSON/no outputs/no secrets)."""
    import re

    errors: list[str] = []
    secret_patterns = [
        re.compile(r"sk-[A-Za-z0-9_\-]{12,}"),
        re.compile(r"hf_[A-Za-z0-9]{12,}"),
    ]
    for filename in sorted(NOTEBOOKS):
        path = out_dir / filename
        if not path.is_file():
            errors.append(f"{filename}: missing")
            continue
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{filename}: invalid JSON: {exc}")
            continue
        for cell in document.get("cells", []):
            if cell.get("cell_type") == "code":
                if cell.get("outputs") not in ([], None):
                    errors.append(f"{filename}: code cell has outputs")
                if cell.get("execution_count") is not None:
                    errors.append(f"{filename}: code cell has execution_count")
            text = "".join(cell.get("source", []))
            for pattern in secret_patterns:
                if pattern.search(text):
                    errors.append(f"{filename}: embedded secret-like value")
    return errors


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, cells in NOTEBOOKS.items():
        path = OUT / filename
        path.write_text(
            json.dumps(notebook(cells), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {path}")
    errors = validate_notebooks(OUT)
    if errors:
        raise SystemExit("notebook validation failed: " + "; ".join(errors))


if __name__ == "__main__":
    main()
