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
    'secrets_present': report['secrets_present'],
    'recommendation': report['recommendation'],
}, ensure_ascii=False, indent=2))
""",
        ),
    ],
    "01_bootstrap.ipynb": [
        (
            "markdown",
            "# 01 · Bootstrap\n\nDrive를 마운트하고 Secrets를 환경변수로 주입한 뒤, "
            "suite별 upstream을 고정 커밋으로 clone한다. `RUN_ID`를 정해 재개에 쓴다.",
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
result = bootstrap(
    SUITE,
    run_id=RUN_ID,
    work_root=Path('/content/work'),
    drive_root=RUN_ROOT,
    execute=True,
)
print(result['manifest'])
""",
        ),
    ],
    "02_mind2web2_shard.ipynb": [
        (
            "markdown",
            "# 02 · Mind2Web 2 scorer shard\n\n"
            "답변/캐시가 준비된 과제만 공식 scorer로 채점한다. 기본은 계획만 출력한다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import RunStore
from benchloop.colab.runners import load_task_ids, run_scorer_shard

RUN_DIR = RUN_ROOT / 'colab-mw2-20261222T140000'
TASK_IDS = load_task_ids(RUN_DIR / 'task_ids.json')  # gated 120 ids
store = RunStore(RUN_DIR)
result = run_scorer_shard(
    store,
    suite='mind2web2',
    task_ids=TASK_IDS,
    artifacts_root=RUN_DIR,
    agent_name='my-agent',
    answers_per_task=3,
    shard_size=8,
    execute=False,  # 검토 후 True
)
print(result)
""",
        ),
    ],
    "03_online_mind2web_shard.ipynb": [
        (
            "markdown",
            "# 03 · Online-Mind2Web scorer shard\n\n"
            "trajectory/<task_id>/result.json이 준비된 과제만 WebJudge로 채점한다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import RunStore
from benchloop.colab.runners import run_scorer_shard, task_ids_for_suite

RUN_DIR = RUN_ROOT / 'colab-omw-20261222T140000'
store = RunStore(RUN_DIR)
result = run_scorer_shard(
    store,
    suite='online-mind2web',
    task_ids=task_ids_for_suite('online-mind2web'),
    artifacts_root=RUN_DIR,
    agent_name='my-agent',
    shard_size=8,
    execute=False,  # 검토 후 True
)
print(result)
""",
        ),
    ],
    "05_candle_gpu_backend.ipynb": [
        (
            "markdown",
            "# 05 · candle-rocm-vulkan GPU backend\n\n"
            "CUDA/ROCm/Vulkan 중 사용 가능한 백엔드를 빌드하고, Python ctypes 바인딩으로 "
            "matmul을 실행해 CPU reference와 대조한다. 이 결과는 환경 검증이며 공식 "
            "벤치마크 점수가 아니다.",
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
            "official_score는 공식 scorer 증거가 있을 때만 기록한다.",
        ),
        (
            "code",
            COMMON
            + """
from benchloop.colab.checkpoint import RunStore

for run_dir in sorted(RUN_ROOT.iterdir()):
    if not (run_dir / 'run_manifest.json').is_file():
        continue
    store = RunStore(run_dir)
    manifest = store.load_manifest()
    tasks = store.read_tasks()
    print(run_dir.name, manifest['suite'], manifest['status'],
          'official_score=', manifest['official_score'],
          'tasks=', len(tasks))
""",
        ),
    ],
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for filename, cells in NOTEBOOKS.items():
        path = OUT / filename
        path.write_text(
            json.dumps(notebook(cells), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {path}")


if __name__ == "__main__":
    main()