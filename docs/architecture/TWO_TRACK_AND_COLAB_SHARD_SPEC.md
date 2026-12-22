---
doc_id: two-track-and-colab-shard-spec
title: Local and Colab two-track shard specification
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L0_PRECOND, L5_CALIBRATED_JUDGE, OFFICIAL_LOOP_R]
contracts_bound: [contracts/rust_pin_manifest_v1.json, contracts/candle_gpu_backend_v1.json, contracts/loop_card.schema.json, contracts/official_scorer_v1.json]
rust_crates_bound: [premium-discount, louis-vision, logis-center, candle-rocm-vulkan]
---

# Local · Colab Two-Track and Official Shard Specification

Windows No-VM 로컬 루프와 Colab L4 공식 후보 샤드의 경계, 승격 게이트, GPU 백엔드 검증을 통합한 정준 아키텍처. Colab 기본 런타임은 L4 24GB이며 A100/H100은 상위 폴백이다.

> 목적: **로컬에서는 빠르게 개발·검증하고, Colab에서는 AI로 어댑터를 다듬어
> 공식 후보를 실행한다.** 두 트랙은 같은 저장소·같은 계약을 쓰지만 점수의
> 성격은 섞지 않는다.

## 1. 두 트랙

| 구분 | 로컬 트랙 | Colab 트랙 |
| :--- | :--- | :--- |
| 목적 | 단위 테스트, 로컬 시나리오, 공개 dev judge 실험 | AI 보조 개발, 공식 후보 샤드 실행, 공식 scorer |
| 환경 | Windows 11 + 기존 빌드/모델 | Colab Pro Linux, H100은 선택 |
| 점수 성격 | `official:false`, `official_score:null` | 완료 전까지 `official_score:null`, 공식 scorer 증거 후에만 기록 |
| 네트워크 | 대부분 불필요 | HF/API/라이브 웹 필요 |
| 비밀값 | 로컬 환경변수 | Colab Secrets |
| 산출물 | `ledger/task_results.jsonl`, `ledger/local_judge_runs.jsonl` | Drive `benchmark-runs/<run_id>/` |
| 금지 | private task를 로컬 judge/외부 AI에 투입 | 공식 scorer/task 수정, private test의 AI 프롬프트 유출 |

두 트랙은 코드베이스를 둘로 나누지 않는다. `src/benchloop`, `contracts/`,
task catalog, 테스트, manifest/ledger 규칙을 공유한다.

## 2. 이번 개편으로 추가된 것

### 2.1 로컬 트랙 — 공개 dev judge 실험

`src/benchloop/local_judge.py`와 `scripts/local_judge.py`,
`python -m benchloop local-judge`를 추가했다.

- 허용 suite/task:
  - Mind2Web 2: 공개 dev catalog 10개
  - Online-Mind2Web: 검수 통과 공개 reference subset 158개
- private/gated/unknown task는 **백엔드 호출 전에 거부**한다.
- 모든 기록은 `ledger/local_judge_runs.jsonl`에 `official:false`,
  `official_score:null`, `public_dev:true`로 남는다.
- 백엔드:
  - `conversation`: 사람이/이 대화에서 판정한 verdict를 기록
  - `command`: 사용자가 지정한 비대화형 명령을 shell 없이 실행하고 JSON verdict를
    파싱. OpenCode CLI를 쓰려면 그 CLI의 **비대화형 JSON 출력 명령**을
    `LOCAL_JUDGE_COMMAND` 또는 `--command`로 명시한다. 기본 명령은 없다.
- 명령은 stdin으로 프롬프트를 받고, stdout에서
  `{"verdict":"pass|fail","score":0..1,"evidence":"..."}`를 기대한다.
- 명령 자체는 저장하지 않고 label과 hash만 남긴다.

예:

```powershell
# 공개 dev 목록
python -m benchloop local-judge --suite mind2web2 --list

# 대화 판정 기록 (공식 아님)
python -m benchloop local-judge --suite mind2web2 --task ad_patent `
  --answer answers/deepseek-harness/ad_patent/answer_1.md --verdict pass

# 명령 백엔드 (예: OpenCode CLI 래퍼). private task는 거부된다.
$env:LOCAL_JUDGE_COMMAND = "<non-interactive JSON-producing command>"
python -m benchloop local-judge --suite mind2web2 --task ad_patent `
  --answer answers/deepseek-harness/ad_patent/answer_1.md --backend command
```

이 실험은 공식 judge API를 대체하지 않는다. 공식 점수가 필요하면 공식 scorer를
써야 한다.

### 2.2 Colab 트랙 — AI 개발 + 공식 후보 샤드

`src/benchloop/colab/` 패키지와 얇은 launcher 노트북을 추가했다.

| 모듈 | 역할 |
| :--- | :--- |
| `colab/preflight.py` | CPU/RAM/disk/GPU 측정, secret 존재 여부만 기록, 워커/모드 추천 |
| `colab/checkpoint.py` | `run_manifest.json`, `tasks.jsonl`, `resume_token.json`, 원자적 쓰기, 공식 점수 증거 검증 |
| `colab/bootstrap.py` | suite별 upstream 고정 커밋 clone 계획·실행, run 디렉터리/manifest 생성 |
| `colab/runners.py` | 답변/trajectory 준비 상태 확인, 공식 scorer 명령 생성(키 redaction), 샤드 실행 |
| `scripts/colab_*.py` | 위 기능의 CLI |
| `notebooks/*.ipynb` | 비밀값 없는 얇은 launcher. `scripts/create_colab_notebooks.py`로 재생성 |

핵심 규칙:

- `bootstrap`/`scorer_shard`는 **기본이 계획 모드**다. `--execute`를 줘야 clone이나
  공식 scorer를 실행한다.
- `official_score`는 `scorer/` 아래 공식 출력 파일이 실제로 있을 때만
  `record_official_score()`로 기록할 수 있다.
- Online-Mind2Web 명령의 `--api_key` 값은 계획/로그에서 `<redacted>`로 가린다.
- Mind2Web2 공식 private 120과제 ID는 저장소에 없으므로 `--task-ids`로 gated
  dataset에서 확보한 목록을 넘긴다. 공개 dev 10개만 기본 제공한다.
- OSWorld v2.1과 Minecraft 공식은 이 패키지의 suite 선택지에서 제외한다.

예:

```powershell
# 로컬에서 계획만 확인
python scripts/colab_preflight.py --json
python scripts/colab_bootstrap.py --suite mind2web2 --run-id colab-mw2-... --json
python scripts/colab_scorer_shard.py --suite mind2web2 `
  --run-dir <run_dir> --agent-name my-agent --task-ids task_ids.json --json

# Colab에서 실제 실행 (검토 후)
python scripts/colab_bootstrap.py --suite mind2web2 --run-id colab-mw2-... --execute
python scripts/colab_scorer_shard.py --suite mind2web2 `
  --run-dir <run_dir> --agent-name my-agent --task-ids task_ids.json --execute
```

## 3. 승격 흐름

```text
로컬 단위 테스트 183개
   ↓
로컬 시나리오/공개 dev judge 실험 (official:false)
   ↓  코드 리뷰·커밋 고정
Colab preflight + bootstrap (계획 모드)
   ↓  gated 접근·API 키·네트워크 확인
공식 후보 샤드 실행 (execute=True)
   ↓  과제별 checkpoint/resume
공식 scorer 출력 존재 확인
   ↓
공식 점수 기록·리더보드 비교
```

- 로컬 실험이 통과해도 공식 실행을 건너뛰지 않는다.
- Colab에서 AI가 코드를 바꿨다면 테스트를 다시 통과하고 새 커밋으로 고정한다.
- private task/정답/게이트 데이터는 AI 프롬프트·노트북 출력·GitHub에 넣지 않는다.

## 4. 디렉터리 지도

```text
src/benchloop/
  local_judge.py          # 공개 dev 전용 비공식 judge
  colab/
    preflight.py          # 자원/접근 측정
    checkpoint.py         # run manifest·task ledger·resume
    bootstrap.py          # 고정 커밋 clone 계획/실행
    runners.py            # 공식 scorer 샤드 계획/실행
scripts/
  local_judge.py
  colab_preflight.py
  colab_bootstrap.py
  colab_scorer_shard.py
  create_colab_notebooks.py
notebooks/
  00_preflight.ipynb
  01_bootstrap.ipynb
  02_mind2web2_shard.ipynb
  03_online_mind2web_shard.ipynb
  04_aggregate.ipynb
tests/
  test_local_judge.py
  test_colab_preflight.py
  test_colab_checkpoint.py
  test_colab_runners.py
```

## 5. 현재 상태

- 로컬 트랙: 구현·테스트 완료. 공개 dev judge는 비공식 실험으로만 기록된다.
- Colab 트랙: 부트스트랩·preflight·checkpoint·scorer 샤드·노트북 launcher 구현.
  기본은 계획 모드이며 실제 공식 실행은 하지 않았다.
- 공식 리더보드: 여전히 `our_best=null`. 이번 개편은 실행 기반을 나눈 것이지
  공식 점수를 만든 것이 아니다.

상세 Colab 실행 설계는
`docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md`를 따른다.


---

## 부록 A — CANDLE_GPU_BACKEND_PYTHON

## 1. 목적과 경계

Colab/Linux에서 Python 벤치마크를 실행하기 전에 `candle-rocm-vulkan`이
CUDA·ROCm·Vulkan GPU를 실제로 사용하는지 확인한다. 이 검증은 **L0 환경
게이트**이며 공식 벤치마크 점수나 리더보드 수치가 아니다.

- `candle-accel-ffi`: Rust cdylib + C ABI + CLI (`candle-accel-probe`)
- `candle_accel`: `ctypes` Python 패키지 (numpy 연동)
- 검증 기준: GPU matmul 결과를 CPU reference와 비교해 `max_abs_err <= 1e-3`,
  실제 백엔드가 `cuda:*`/`rocm:*`/`vulkan:*`인지, `device_type`이 `cpu`가
  아닌지 확인 (lavapipe/SwiftShader 소프트웨어 Vulkan 제외)
- `auto`가 CPU로 폴백하면 `gpu_verified:false`로 명시한다. `--require-gpu`로
  실패시킬 수 있다.

## 2. 지원 매트릭스

| 백엔드 | Cargo feature | 필요 런타임 | Python 선택 |
| :--- | :--- | :--- | :--- |
| CUDA | `cuda` | NVIDIA driver, CUDA toolkit/nvcc | `backend="cuda"` |
| ROCm/HIP | `rocm` | ROCm/HIP SDK, rocBLAS | `backend="rocm"` |
| Vulkan | `vulkan` | Vulkan 1.1+ loader/driver | `backend="vulkan"` |
| CPU | 없음 | 없음 | `backend="cpu"` |

`auto`는 CUDA → ROCm → Vulkan → CPU 순으로 시도한다.

## 3. Linux/Colab 빌드

```bash
cd /content/work/candle-rocm-vulkan

# NVIDIA Colab/H100
cargo build --release -p candle-accel-ffi --features cuda

# AMD ROCm
cargo build --release -p candle-accel-ffi --features rocm

# Vulkan (NVIDIA/AMD/Intel)
cargo build --release -p candle-accel-ffi --features vulkan

# CPU fallback
cargo build --release -p candle-accel-ffi

export PYTHONPATH="$PWD/python"
export CANDLE_ACCEL_LIB="$PWD/target/release/libcandle_accel_ffi.so"
```

자동 빌드·검증 스크립트:

```bash
scripts/build_and_test_python.sh --features cuda
scripts/build_and_test_python.sh --features rocm
scripts/build_and_test_python.sh --features vulkan
```

### WSL2 (Windows 11 + WSLg)

관리자 권한이 없는 WSL2에서도 사용자 홈에 툴체인을 설치해 검증할 수 있다.
`/mnt/c`는 DrvFS이므로 Linux 빌드 산출물은 `$HOME/candle-target`에 둔다.

```bash
# 예: micromamba/conda로 rust, gxx, cuda-toolkit, python, numpy 설치 후
cd /mnt/c/Users/HP/Documents/GitHub/candle-rocm-vulkan
scripts/wsl2_gpu_validate.sh --features cuda --backend cuda --size 1024 --iters 20
```

스크립트는 다음을 설정한다.

- `CARGO_TARGET_DIR=$HOME/candle-target`
- `CUDA_PATH`/`CUDA_HOME` (기본 `$HOME/mamba`)
- `NVCC_CCBIN` (conda `x86_64-conda-linux-gnu-g++`)
- `LIBRARY_PATH`/`LD_LIBRARY_PATH`에 `/usr/lib/wsl/lib` 추가
  (WSL의 `libcuda.so`)
- `CUDA_COMPUTE_CAP` (RTX 3050은 86)

WSL2에서 Vulkan은 컴파일·실행되지만, 이 호스트에서는 하드웨어 ICD가 노출되지
않고 CPU Vulkan 장치(lavapipe/gfxstream)만 보였다. 따라서 `--require-gpu`는
실패하고 `gpu_verified:false`가 된다. 이는 의도된 구분이다.

## 4. Python 사용

```python
import numpy as np
import candle_accel

info = candle_accel.backend_info()
print(info["compiled_features"])
print(info["backends"])

a = np.random.default_rng(0).standard_normal((512, 512), dtype=np.float32)
b = np.random.default_rng(1).standard_normal((512, 512), dtype=np.float32)
c = candle_accel.matmul(a, b, backend="auto")

report = candle_accel.benchmark_matmul(
    backend="auto", m=1024, iters=20, warmup=3, verify=True
)
assert report["verified"]
assert report["max_abs_err"] <= 1e-3
```

CLI:

```bash
python -m candle_accel info
python -m candle_accel benchmark --backend cuda --size 1024 --iters 20 --require-gpu
python -m candle_accel benchmark --backend vulkan --size 1024 --iters 20 --require-gpu
```

## 5. benchmark 저장소 연동

```powershell
python scripts\colab_gpu_backend_check.py --backend auto --size 512 --iters 10
python scripts\colab_gpu_backend_check.py --build --features cuda --json
```

결과는 `ledger/candle_gpu_backend_runs.jsonl`에 추가된다. 레코드에는
`compiled_features`, 런타임 장치, `backend`, `gflops`, `max_abs_err`,
`gpu_verified`, `correctness_verified`가 남고 `official:false`다.

Colab 노트북 `notebooks/05_candle_gpu_backend.ipynb`가 clone → Rust 설치 →
빌드 → Python 검증 → Drive 기록을 수행한다.

## 6. Colab에서 git 링크로 자동 연결

두 저장소 README의 **Open in Colab** 배지를 사용한다.

- benchmark: `notebooks/05_candle_gpu_backend.ipynb`
- candle-rocm-vulkan: `notebooks/colab_gpu_check.ipynb`

노트북은 실행 시 다음을 자동으로 수행한다.

1. `google.colab.github.clone_repo`로 저장소를 clone하고, 실패하면
   `git clone`으로 폴백한다.
2. benchmark 노트북은 `benchmark`(main)와 `candle-rocm-vulkan`(master)을 모두
   `/content/work` 아래에 준비한다.
3. Rust가 없으면 rustup으로 설치하고, 감지된 CUDA/ROCm/Vulkan feature를
   빌드한다.
4. `candle_accel` Python 테스트와 `--require-gpu` 벤치마크를 실행한다.
5. 결과는 `/content/benchmark-runs` 또는 마운트된 Drive에 저장한다.

경로/브랜치를 바꾸려면 노트북 첫 셀의 환경변수를 사용한다.

| 환경변수 | 기본값 |
| :--- | :--- |
| `BENCHMARK_REPO` | `/content/work/benchmark` |
| `CANDLE_REPO` | `/content/work/candle-rocm-vulkan` |
| `BENCHMARK_RUN_ROOT` | Drive가 있으면 `MyDrive/benchmark-runs`, 없으면 `/content/benchmark-runs` |
| `CANDLE_ENABLE_VULKAN` | `1`이면 candle 단독 노트북에 Vulkan도 빌드 |

**주의**: 배지는 각 저장소의 원격 `main`/`master`를 가리킨다. 로컬 변경을
푸시하기 전에는 Colab이 이전 버전을 clone한다. 비공개 `benchmark` 저장소는
Colab에서 GitHub 접근 권한이 필요하며, 권한이 없으면 공개 미러/토큰을 설정해야
한다.

## 7. 구현상 주의

- `CANDLE_VULKAN_NATIVE=1`을 Python 바인딩이 기본 설정한다. Vulkan의 이산 GPU
  CPU-heuristic 폴백을 막기 위해서다. 업스트림 휴리스틱을 쓰려면 import 전에
  `CANDLE_VULKAN_NATIVE=0`을 설정한다.
- Vulkan은 SDK 없이 빌드되지만 런타임 로더(`libvulkan.so.1`/`vulkan-1.dll`)와
  Vulkan 1.1+ 드라이버가 필요하다.
- ROCm은 `hipcc`, `amdhip64`, `rocblas` 및 Tensile 라이브러리가 필요하다.
- CUDA는 `nvcc`와 호스트 컴파일러가 필요하다. Windows에서는 MSVC `cl.exe`를
  `NVCC_CCBIN`으로 지정해야 할 수 있다. Linux/Colab에서는 배포판 CUDA와
  드라이버 조합을 사용한다.
- GFLOPS는 측정값일 뿐 합격 기준이 아니다. 작은 행렬에서는 CPU가 더 빠를 수
  있으며, GPU 가속 여부는 `backend`와 `verified`로 판정한다.

## 8. 현재 호스트 검증 상태

- Windows + Vulkan: `candle-accel-ffi --features vulkan` 빌드, Python 바인딩
  4개 테스트 통과, RTX 3050에서 `vulkan:0` matmul 검증 완료.
- **WSL2 Ubuntu 26.04 + CUDA 12.4**: `cuda` 및 `cuda,vulkan` 빌드 성공.
  RTX 3050(`compute_capability 8.6`)에서 `cuda:0` matmul 검증,
  `max_abs_err=0.0`, 1024³ 기준 약 **3.73 TFLOPS**, `gpu_verified:true`.
  Python 테스트 4/4 통과.
- **WSL2 Vulkan**: `vulkan` feature 컴파일·matmul 실행 성공. 다만 노출된 장치가
  CPU Vulkan(`device_type=cpu`, lavapipe/gfxstream)이라 하드웨어 GPU 가속으로
  계상하지 않는다(`gpu_verified:false`). CUDA가 하드웨어 가속 경로다.
- ROCm: AMD GPU가 없어 실행하지 않았다. ROCm SDK가 있는 Linux에서
  `--features rocm`으로 같은 검증을 수행해야 한다.
- Windows 네이티브 CUDA 빌드는 MSVC/CUDA 툴체인 설정 문제로 증거에서 제외했다.
  Linux/WSL2 CUDA 빌드가 성공했으므로 Colab 경로와 동일한 코드 경로다.
