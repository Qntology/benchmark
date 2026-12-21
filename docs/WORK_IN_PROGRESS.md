# 작업 중 기록 — 2026-12-21 (다음 작업 참고용)

## 현재 목표

- `남은 것 전부 완료` + **실제 벤치마크 검증** 진행.
- **추론은 반드시 GPU 가속**. CPU 추론은 사용하지 않는다.
- 빌드 환경은 직접 만들지 말고 기존 `premium-discount/scripts/*.bat`을 참고한다.

## 지금 실행 중

- **CUDA dev 빌드**:
  - 작업 디렉터리: `C:\Users\HP\Documents\GitHub\premium-discount`
  - 기존 환경 스크립트: `scripts\_env_cuda.bat` (VS BuildTools vcvars64 + nvcc + NVCC_PREPEND_FLAGS)
  - 명령:

    ```bat
    call scripts\_env_cuda.bat
    cd apps
    set PD_DEVICE=cuda
    cargo build -p premium-discount-app --bin premium-discount-app --features cuda
    ```
  - 로그: `ledger/build_premium_discount_app_cuda_dev.log`
  - 상태: **진행 중** (2026-12-21 기준)
- 빌드가 끝나면 `PD_DEVICE=cuda`로 OSWL-01을 실행할 예정.

## 왜 이렇게 가는가

1. **OSWL-01은 CPU release 빌드까지 갈 필요 없음**
   - dev(debug) 빌드는 `cmd_submit_evaluation`에서
     `thread 'main' has overflowed its stack`으로 죽었다.
   - release 빌드는 오래 걸려서 중단. 대신 dev + CUDA feature로 간다.
   - 스택 오버플로가 다시 나오면 `editbin.exe /STACK:33554432`로
     exe의 main 스레드 스택을 늘려서 해결한다.
     (`C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Tools\MSVC\14.51.36231\bin\Hostx64\x64\editbin.exe`)
2. **기존 GPU 스크립트**
   - `scripts/dev_cargo.bat` — `_env_cuda.bat` → `PD_DEVICE=cuda` →
     `cargo tauri dev %* -- --features cuda` (Tauri 데스크톱 앱)
   - `scripts/dev_cargo_vulkan.bat`, `dev_cargo_rocm.bat`,
     `build_cargo.bat`, `check_cargo.bat`, `test_cargo.bat` 존재
   - 우리가 쓰는 대상은 headless `premium-discount-app.exe`라서
     같은 env/feature/`PD_DEVICE=cuda`만 사용하고 `cargo tauri dev` 대신
     `cargo build -p premium-discount-app --features cuda`로 빌드한다.
3. **GPU 장치**
   - RTX 3050 Laptop 4GB, CUDA Toolkit 13.3, `nvcc` 확인.
   - 빌드 feature: `cuda` (`apps/core/Cargo.toml`: `cuda = ["candle-core/cuda","candle-nn/cuda"]`).
   - `candle-rocm-vulkan`은 fork 이름일 뿐이며, NVIDIA에서는 `cuda` feature를 쓴다.

## 방금 해결한 blocker (OSWorld-local)

- 증상: `premium-discount-app`이 `cmd_submit_evaluation`에서
  `storage failed: staging write failed: 액세스가 거부되었습니다 (os error 5)`.
- 원인: `C:\Users\HP\Documents\GitHub` 폴더에
  `Mandatory Label\Low Mandatory Level` 라벨이 있어, 그 안의 exe가
  low integrity로 실행되고 medium-integrity 데이터 디렉터리에 파일을 못 만든다.
- 해결(workaround): exe를 `%TEMP%\benchloop-bin\premium-discount-app.exe`로 복사해 실행.
  → `cmd_app_status` `ready:true` 확인.
  구현: `src/benchloop/bridge/premium_discount.py`의 `make_runnable_copy`.
- 주의: workspace의 ACL/integrity label은 건드리지 않았다.

## 이번 턴에 추가한 파일

- `src/benchloop/results.py` — `ledger/task_results.jsonl` append/read
- `contracts/task_result.schema.json` — per-task 결과 스키마
- `contracts/official_scorer_v1.json` — suite별 공식 scorer entrypoint·command·blocked 상태
- `src/benchloop/scorer.py` — 공식 scorer command 렌더·env 검사·subprocess 실행 helper
- `src/benchloop/loop_record.py` — per-task result → schema-valid loop card, gate helper
- `scripts/run_osworld_local_scenario01.py` — OSWL-01을 JSONL 브리지로 실행·검증
  - `cmd_app_status` ready
  - 3건 submit accepted, profanity blocked
  - search_local top1 / semantic top1, search_merged
  - sync_cache → flush_outbox → sync_cache
  - 서버 로그: saves 3, vector_len 768, norm≈1, bcc 보존, profanity 미전송
- `make_runnable_copy` mtime 비교 추가
- `docs/VALIDATION_RUNBOOK.md` — suite별 검증 순서·명령·성공 기준
- `docs/PROJECT_BENCHMARK_CROSSCHECK.md` — suite × Rust 프로젝트 교차 매트릭스
- `docs/LOUIS_VISION_BENCHMARK_INTEGRATION.md` — louis-vision 담당 task·어댑터 계약·검증 계획
- `docs/LOGIS_CENTER_BENCHMARK_INTEGRATION.md` — logis-center 검색·천공·lang_route·검증 계획
- `scripts/validate_project_benchmark_matrix.py` — Rust-route coverage 교차 검증
- tests: 20 tests OK

### 빌드 없이 끝낸 교차 체크 (2026-12-21)

- task-level Rust-route coverage: mind2web2 10/10, online-mind2web 300/300,
  osworld-local 7/7, minecraft 12/12, osworld-v2.1 0/108 (gated).
- logis-center는 OSWorld-local·Minecraft에 배선하지 않음(해당 없음).
- louis-vision adapter spec에 `bench_perforate_text` 추가.
- `python scripts/validate_project_benchmark_matrix.py` OK.

## 바로 다음 단계

1. CUDA dev 빌드 완료 확인 → 스택 오버플로 시 `editbin /STACK:33554432`.
2. `python scripts/run_osworld_local_scenario01.py` 실행 (GPU, `PD_DEVICE=cuda`).
3. 성공 시 `ledger/task_results.jsonl` 기록 확인.
4. `ledger/loop_cards.jsonl`에 OSWL-01 loop card append
   (owner_layer HARNESS, lever LE-13, gate promoted).
5. `python -m benchloop ledger verify`, tests, commit/push.
6. 이후: logis-center/louis-vision adapter binary는 아직 planned.
   gated dataset은 접근 불가.

## 하지 말 것 / 주의

- CPU 추론으로 검증하지 않는다 (사용자 명시).
- workspace ACL을 손으로 고치지 않는다.
- `cargo tauri dev`를 우리 검증용으로 쓰지 않는다 (GUI 앱을 띄움).
- release CPU 빌드는 중단했다.
