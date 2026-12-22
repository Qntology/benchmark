---
doc_id: candle-gpu-backend-python
title: candle-rocm-vulkan Python GPU backend
doc_type: runbook
status: active
authority: normative
scoring_tiers: [L0_PRECOND]
contracts_bound: [contracts/candle_gpu_backend_v1.json]
rust_crates_bound: [candle-rocm-vulkan]
---

# candle-rocm-vulkan Python GPU 가속 검증 (Linux/Colab)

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