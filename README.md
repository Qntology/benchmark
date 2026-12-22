# Qntology/benchmark (private)

비공개 벤치마크 루프 엔지니어링 저장소.
실행 순서: **1) Mind2Web 2 → 2) Online-Mind2Web v2 → 3) OSWorld v2.1 → 4) Minecraft**.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Qntology/benchmark/blob/main/notebooks/05_candle_gpu_backend.ipynb)

Colab 링크를 열면 노트북이 `benchmark`와 `candle-rocm-vulkan`을 자동으로
clone하고 CUDA/ROCm/Vulkan 백엔드를 빌드·검증한다. 비공개 저장소는 Colab에서
GitHub 접근 권한이 필요하다.

## 목표 모드 (2026-12-21 사용자 결정)

| suite | 목표 | VM | 비고 |
| :--- | :--- | :--- | :--- |
| Mind2Web 2 | 리더보드 (official) | 없음 | HF gated dataset·LLM 심판 필요 |
| Online-Mind2Web v2 | 리더보드 (official) | 없음 | 라이브 브라우저·WebJudge(VLM) |
| OSWorld 2.1 | **비공식 로컬 (official:false)** | **없음** | `suites/osworld-local/` — premium-discount app logic 기반 local scenario. 공식 OSWorld 아님 |
| Minecraft | 리더보드 (official) | OS VM 없음(에뮬레이터) | local sim 구현 (`sandbox-game` `minecraft_like`), 공식 trial 없음 |

- OSWorld 2.1은 공식 VM 트랙을 중단하고 **비공식 로컬 시나리오**로 진행한다. 공식 점수·리더보드 비교 불가.
- 나머지 세 벤치마크는 리더보드 목적의 official 트랙이며 VM 없이 진행한다.

## 확정한 방향 (2026-12-21)

1. **채점은 벤치마크 공식(native) 채점만 사용한다.** 이 저장소는 자체 Tri-Modal Evaluator(L1/L2/L3)를 1차 점수로 쓰지 않는다.
2. 루프 엔지니어링 신호는 **공식 per-task 결과 + 공식 evaluator 출력 + 실행 메타데이터**에서 얻는다.
3. 공식 scorer를 돌리지 않은 숫자는 "공식 점수"라고 부르지 않는다.
4. 내부 점수(Tri-Modal)가 필요하면 보조 진단으로만 붙인다(primary 아님).
5. 하드웨어 요구는 **벤치마크 환경 자체**가 결정한다. 내부 채점을 빼도 줄지 않는다 (아래 표).

## 하드웨어 요구 — 내부 채점을 빼도 그대로

| suite | 벤치마크 자체 요구(설계 문서 기준) | 이 노트북 (7.3GB RAM / RTX 3050 4GB) |
| :--- | :--- | :--- |
| Mind2Web 2 | 4 vCPU·8–16GB, patchright 캐시, LLM 심판 | dev 10과제 정도만 가능. 공식 130과제는 dataset 접근·LLM 필요 |
| Online-Mind2Web v2 | 최소 4 vCPU·16GB, 8워커 16 vCPU·32GB, 라이브 웹, WebJudge(VLM) | 최소 사양 미달 |
| OSWorld v2.1 | 최소 12 vCPU·28–32GB, 8워커 40–48 vCPU·56–64GB, KVM/Docker | 불가 → 원격 Linux/AWS 필요 |
| Minecraft | 환경 어댑터 의존 (설계만) | 미정 |

즉, "내부 채점 제거"로 줄어드는 것은 LLM 심판 호출·내부 Rust 테스트 정도이고 **VM/브라우저 롤아웃 비용은 그대로**다. 공식 scorer도 Mind2Web 2·Online-Mind2Web은 LLM 심판을 쓴다.

## 현재 상태 (2026-12-22, Windows host)

- Windows 11, 12 logical CPU, 7.3GB RAM, RTX 3050 Laptop 4GB.
- Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1.
- `premium-discount` app **CUDA dev build**: `..\premium-discount\target\debug\premium-discount-app.exe`
  (325MB, `--features cuda`, `PD_DEVICE=cuda`, `editbin /STACK:33554432` 적용).
  EmbeddingGemma 모델: `C:\Users\HP\bench\models\embeddinggemma-2` (1.49GB).
- Mind2Web 2: **Windows host에서 `scripts/setup_mind2web2.ps1`로 셋업 필요**.
- `osunlp/Mind2Web-2` HF dataset: `gated=auto`, 무인증 401 → dev eval script 10개만 있고 task CSV/전체 130과제 스크립트 없음.
- LLM API 키 없음. (자체 런타임 검토는 `docs/자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md` 참조.)
- OSWorld-local **7/7 passed** — OSWL-01 `oswl01-20261221T170303` (17) · OSWL-02 `oswl02-20261222T102106` (11) · OSWL-03 `oswl03-20261222T102252` (21) · OSWL-04 `oswl04-20261222T105242` (17) · OSWL-05 `oswl05-20261222T105502` (8) · OSWL-06 `oswl06-20261222T110118` (6) · OSWL-07 `oswl07-20261222T112238` (11) — internal_scenario (official:false).
  `ledger/loop_cards.jsonl` `OSWL-01-L01` promoted. 상세 `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md`.
- 순차 절차 실행 `benchproc-20261222T120828`: mind2web2
  `local_subset_target_met` → online-mind2web `local_scenarios_executed` →
  osworld-v2.1 `local_scenarios_executed` → osworld-local `executed` →
  minecraft `local_sim_executed`, **`all_local_tracks_passed=True`**.
  공식 VM/WebJudge/gated 트랙은 각 suite의 preflight step에 blocked로 남는다.
  과거 기록 `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md`.
- 리더보드 1위 타깃: `python -m benchloop leaderboard
python -m benchloop qualify
python -m benchloop task-list
python -m benchloop det-score` · `docs/LEADERBOARD_TARGETS.md`.
- **로컬 난이도 보정**: Online-Mind2Web 공개 참조 173과제(easy 70/medium 83/hard 20)를
  공식 83:143:74로 가중 replay(평균 오차 2.59pp) · Mind2Web2 rubric 복잡도 일치 4과제
  (52.25 nodes/33.5 leaves/3.75 depth vs 공식 50/34/4) · OSWorld 집계 시간대+공개 showcase 9.
  `python -m benchloop difficulty` · `docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md` (공식 점수 아님).
- **데이터셋 검수 → 로컬 실행 (2026-12-22)**: Online-Mind2Web 자동 라벨 173개를
  수동 대조해 의미가 달라진 15개를 제외, reviewed 158개(easy 66/medium 80/hard 12).
  Mind2Web2 dev-4 검수 7/7 통과. 이어서 `11c95b6`의 public dev-4에서
  conversation judge로 partial 1.0 · success 1.0 · pass3 1.0 vs #1 target
  0.60/0.305/0.454. **로컬 subset만 통과, 공식 점수 아님** (`official_score:null`,
  `state:local_subset_target_met_not_official`). 공식 our_best는 여전히 null.
  `docs/DATASET_REVIEW_2026-12-22.md` · `docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md`.
- **Minecraft `minecraft_like` Sim Sandbox 구현 (2026-12-22)**: `louis-vision`
  `apps/vision/crates/sandbox-game` + `sandbox-runtime` 배선(`RuntimeConfig.profile`,
  `world_new profile=`, `game_action`/`game_snapshot`/`game_oracle_snapshot`).
  로컬 api_assisted baseline **13/13 rungs = 100.0%** (seeds 1..30 + 20261222) —
  **official:false, official_score:null**. 공식 CUA-bench Game trial 없음 → 공식 1위 주장 없음.
  `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md` · `ledger/minecraft_local_runs.jsonl`.
  procedure `benchproc-20261222T085549`: minecraft outcome `local_sim_executed`.
  **리더보드 타깃 정정**: CUA-bench Game TASK: MINECRAFT #1 **30.00%**
  (Claude Opus 5.5·Claude Opus 5·GPT-6 Astra 3-way tie). 이전 19.17%는 OVERALL(6게임 평균).
- **Online-Mind2Web 로컬 reference replay 158/158 passed** —
  `omwlocal-20261222T120812`. 공개 Mind2Web test.zip의 reviewed 158개
  action sequence를 로컬 web state에서 실행. 라이브 웹·WebJudge 아님
  (`official:false`, `official_score:null`).
  `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md`.
- **OSWorld v2.1 로컬 시나리오 9/9 passed** — `osw21local-20261222T120038`.
  공개 showcase 8과제 + 108 task hash manifest 무결성. VM/gated task 아님
  (`official:false`, `official_score:null`).
  `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md`.
  공식 VM 트랙은 계속 보류.
- **Colab Pro(H100) 공식 후보 실행 설계** — Mind2Web2/Online-Mind2Web을
  샤드·과제 단위 재개로 실행하고, Colab 안에서 AI로 어댑터를 개발하되 공식
  scorer/task/private test를 격리하는 설계. `official_score`는 공식 scorer 완료
  후에만 기록. `docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md`.
- Online-Mind2Web 공식 라이브 trajectory·OSWorld v2.1 공식 VM 트랙은
  각각 WebJudge 키/gated dataset, KVM/gated task 때문에 보류.

## 로컬 · Colab 2트랙 (2026-12-22 개편)

| 트랙 | 하는 일 | 점수 성격 |
| :--- | :--- | :--- |
| 로컬 | 단위 테스트 183개, 로컬 시나리오, 공개 dev judge 실험 | `official:false` |
| Colab | AI 보조 어댑터/테스트 개발, preflight·bootstrap, 공식 후보 샤드 | 공식 scorer 증거 전까지 `official_score:null` |

- 로컬 공개 dev judge: `python -m benchloop local-judge --suite mind2web2 --list`
  (공개 dev만 허용, private/gated task는 백엔드 호출 전 거부).
  `src/benchloop/local_judge.py` · `ledger/local_judge_runs.jsonl`.
- Colab 실행 기반: `src/benchloop/colab/` · `scripts/colab_*.py` ·
  `notebooks/*.ipynb`. 기본은 계획 모드이며 `--execute`로만 실제 clone/scorer 실행.
- 승격: 로컬 테스트 → 공개 dev 실험 → Colab preflight/bootstrap →
  gated/API 확인 → 공식 scorer 샤드 → 공식 점수 기록.
- 상세 `docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md` ·
  `docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md`.

## 구조

| 경로 | 내용 |
| :--- | :--- |
| `docs/` | 설계 문서 스냅샷(원본: `_benchmark/`) |
| `suites/<name>/manifest.json` | 핀·상태·채점 모드 |
| `suites/<name>/README.md` | 진행 메모·다음 작업 |
| `contracts/` | 루프 카드 스키마(제안) |
| `ledger/` | 루프 카드 원장(`loop_cards.jsonl`)·설정 로그 |
| `src/benchloop/` | manifest·loop card·ledger CLI 소스 |
| `suites/<name>/DESIGN.md` | 벤치마크별 설계 |
| `scripts/` | Windows PowerShell 셋업·재현 스크립트 |

## Task catalogs — 실제 벤치마크 테스트 시나리오

| suite | catalog | 개수 | 비고 |
| :--- | :--- | ---: | :--- |
| Mind2Web 2 | `suites/mind2web2/task_catalog.json` | 10 | 공개 dev eval script의 TASK_DESCRIPTION. 전체는 HF gated |
| Online-Mind2Web v2 | `suites/online-mind2web/task_catalog.json` | 300 | 공개 `human_label.json`의 task_id + confirmed_task |
| OSWorld v2.1 | `suites/osworld/task_catalog.json` | 108 | task_class명·sha256·size·offline 여부(offline 82) |
| OSWorld v1 legacy | `suites/osworld/legacy_examples_index.json` | 369 | 공개 evaluation_examples JSON 인덱스. **v2.1 task class 아님** |
| Minecraft | `suites/minecraft/task_catalog.json` | 12 | MC-01..12 (내부 계약, not_claimed) |

로컬 실행 시나리오(공식 task catalog와 별도, `official:false`):

| suite | local scenario | 개수 | 실행 결과 |
| :--- | :--- | ---: | :--- |
| Online-Mind2Web | `suites/online-mind2web/local_scenarios.json` | 158 | 공개 reference trajectory replay 158/158 passed |
| OSWorld v2.1 | `suites/osworld/local_scenarios.json` | 9 | 공개 showcase 8 + task manifest 무결성 9/9 passed |

- OSWorld v2.1의 108개 task class는 공개 GitHub가 아니라 gated HF `xlangai/osworld_v2_tasks`에 있다. 공개 repo에는 task hash manifest와 ID 목록만 있다.
- Docker/VM은 **환경(VM 이미지·스냅샷)** 이며 task 목록이 아니다. task 정의는 repo/HF dataset에 있다.
- task catalog는 `python -m benchloop tasks <suite> --limit N`으로 조회한다.

## 임베딩 · 합성 증류 · 피라미드 로직

- [docs/EMBEDDING_DISTILL_PYRAMID_GUIDE.md](docs/EMBEDDING_DISTILL_PYRAMID_GUIDE.md) —
  세 프로젝트의 멀티모달 임베딩(`google/embeddinggemma-2`, 768d/MRL 256d) 사용법,
  합성 증류 헤드, 피라미드 용어 분해, 벤치마크 시나리오 매칭, 정합성 체크.
- [docs/archive/plans_and_snapshots/EMBEDDING_LOGIC_ALIGNMENT_PLAN.md](docs/archive/plans_and_snapshots/EMBEDDING_LOGIC_ALIGNMENT_PLAN.md) — 정렬 계획·Phase.
- [docs/TASK_COVERAGE_CHECK.md](docs/TASK_COVERAGE_CHECK.md) — task catalog 커버리지 재점검.

## Python ↔ Rust 브리지

- [docs/archive/plans_and_snapshots/PYTHON_RUST_BRIDGE_PLAN.md](docs/archive/plans_and_snapshots/PYTHON_RUST_BRIDGE_PLAN.md) — 브리지 계획·Phase.
- [docs/PYTHON_RUST_BRIDGE_DESIGN.md](docs/PYTHON_RUST_BRIDGE_DESIGN.md) — `benchbridge_v1` JSONL 프로토콜,
  suite별 연결, 라우팅 매트릭스, 다중 Rust 프로젝트 매칭.
- `contracts/project_routing_v1.json` — suite × lever → project → interface → status.
- `contracts/task_route_validation_v1.json` — task 샘플 ↔ route 정적 매칭.
- `contracts/adapters/` — 프로젝트별 JSONL adapter 명령 명세(구현/예정).
- `src/benchloop/bridge/` — `JsonLineProcess`, `PremiumDiscountBridge`, routing loader.
- `python -m benchloop routes <suite>` / `python -m benchloop routes --lever LE-04`
- `python -m benchloop match <suite> --task <task_id>` / `python -m benchloop plan <suite> <task_id>`
- [docs/archive/plans_and_snapshots/TASK_LEVEL_BRIDGE_PLAN.md](docs/archive/plans_and_snapshots/TASK_LEVEL_BRIDGE_PLAN.md) — suite별 task 대조·상세 계획·검증.
- [docs/CAPABILITY_MATCHING.md](docs/CAPABILITY_MATCHING.md) — capability taxonomy·프로젝트별 적합 task 매칭.
- [docs/HARNESS_LOOP_WIRING.md](docs/HARNESS_LOOP_WIRING.md) — 결과 → Rust 프로젝트 변경 → 재평가 → ledger 선순환.
- [docs/WORK_IN_PROGRESS.md](docs/WORK_IN_PROGRESS.md) — 현재 진행 중인 빌드·검증 상태와 다음 작업 방향.
- [docs/VALIDATION_RUNBOOK.md](docs/VALIDATION_RUNBOOK.md) — suite별 실제 검증 순서·명령·성공 기준.
- [docs/PROJECT_BENCHMARK_CROSSCHECK.md](docs/PROJECT_BENCHMARK_CROSSCHECK.md) — 프로젝트 × 벤치마크 교차 체크.
- [docs/NN_TEST_SCENARIOS.md](docs/NN_TEST_SCENARIOS.md) — 3개 프로젝트 N:N 테스트 시나리오 전수 인벤토리.
- [docs/NN_BENCHMARK_PROCEDURE_MAP.md](docs/NN_BENCHMARK_PROCEDURE_MAP.md) — N:N 시나리오 → suite별 벤치마크 절차 대입.
- [docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md](docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md) — 순차 절차 실행 기록.
- [docs/LEADERBOARD_TARGETS.md](docs/LEADERBOARD_TARGETS.md) — 리더보드 1위 타깃 스냅샷·1위 달성 루프.
- [docs/LOCAL_SCORING_DESIGN.md](docs/LOCAL_SCORING_DESIGN.md) — 로컬 리더보드 자격 채점 설계 (공식 점수 아님).
- [docs/OFFICIAL_TASK_LIST_COVERAGE.md](docs/OFFICIAL_TASK_LIST_COVERAGE.md) — 공식 task 430개 전수 대입·task-level 커버리지.
- [docs/LOCAL_DETERMINISTIC_SCORING.md](docs/LOCAL_DETERMINISTIC_SCORING.md) — AI API 없이 공식 task 430개 deterministic 채점 (공식 점수 아님).
- [docs/CONVERSATION_JUDGE_PROTOCOL.md](docs/CONVERSATION_JUDGE_PROTOCOL.md) — 이 대화에서 수행하는 LLM judge 프로토콜과 막힐 때 컴퓨터 유즈 브라우저 검색을 사용하는 리서치 원칙.
- [docs/PRIVATE_TEST_PROCEDURE_RESEARCH.md](docs/PRIVATE_TEST_PROCEDURE_RESEARCH.md) — private test 생성 절차 리서치.
- [docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md](docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md) — 공식 테스트 난이도를 로컬 subset·가중 replay에 반영한 보정 결과.
- [docs/DATASET_REVIEW_2026-12-22.md](docs/DATASET_REVIEW_2026-12-22.md) — 실행 전 데이터셋 검수 (Online-Mind2Web 173→158, Mind2Web2 dev-4, 경계).
- [docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md](docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md) — 난이도 보정 dev-4 로컬 실행 (conversation judge, 공식 아님).
- [docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md](docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md) — 로컬/Colab 2트랙 개편·명령·승격 게이트.
- [docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md](docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md) — Colab Pro(H100) 공식 후보 실행·AI 개발 설계.
- [docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md](docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md) — Rust Minecraft MIT/Apache 라이선스 조사, sim 복제보다 louis-vision sim 모드 확장 권장.
- [docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md](docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md) — Sim Sandbox에 `sandbox-game`을 추가하고 `minecraft_like` 프로파일을 두는 설계 논의안 (구현 전).
- [docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md](docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md) — `sandbox-game`/`minecraft_like` 구현·runtime 배선·테스트·로컬 13/13 baseline, 리더보드 타깃 30.00% 정정.
- [docs/LOUIS_VISION_BENCHMARK_INTEGRATION.md](docs/LOUIS_VISION_BENCHMARK_INTEGRATION.md)
- [docs/LOGIS_CENTER_BENCHMARK_INTEGRATION.md](docs/LOGIS_CENTER_BENCHMARK_INTEGRATION.md)

## 빠른 시작 (Windows PowerShell)

```powershell
python -m benchloop status
python -m benchloop ledger verify
python -m benchloop nn verify
python -m benchloop procedure
python -m benchloop leaderboard
python -m benchloop difficulty
python -m benchloop dataset-review
python -m benchloop routes osworld-local
python -m benchloop local-judge --suite mind2web2 --list
python scripts/run_online_mind2web_local_scenarios.py
python scripts/run_osworld_v21_local_scenarios.py
python scripts/colab_preflight.py --json
python scripts/validate_task_routes.py
python scripts/validate_capability_routes.py
```

소스 설치·테스트는 `pyproject.toml`과 `tests/` 참조.

<!-- AUTO-DOC-INDEX:START -->

## 자동 문서 색인 (generated)

- [Colab 루프 하네스 벤치마크 개선.md](Colab 루프 하네스 벤치마크 개선.md)
- [docs/adr/ADR-0001-local-official-boundary.md](docs/adr/ADR-0001-local-official-boundary.md)
- [docs/adr/README.md](docs/adr/README.md)
- [docs/architecture/README.md](docs/architecture/README.md)
- [docs/architecture/RUST_PIN_AND_ADAPTER_CONTRACTS.md](docs/architecture/RUST_PIN_AND_ADAPTER_CONTRACTS.md)
- [docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md](docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크 루프 엔지니어링 하네스 설계.md](docs/archive/grand_designs_2026-12-21/벤치마크 루프 엔지니어링 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크 종합 설계.md](docs/archive/grand_designs_2026-12-21/벤치마크 종합 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md](docs/archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/코스 N_N 증류 하네스 설계.md](docs/archive/grand_designs_2026-12-21/코스 N_N 증류 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/코스 N_N 통합 벤치마크 설계.md](docs/archive/grand_designs_2026-12-21/코스 N_N 통합 벤치마크 설계.md)
- [docs/archive/README.md](docs/archive/README.md)
- [docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md](docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md](docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md](docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md](docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md](docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md)
- [docs/CANDLE_GPU_BACKEND_PYTHON.md](docs/CANDLE_GPU_BACKEND_PYTHON.md)
- [docs/generated/LEDGER_RUN_SUMMARY.md](docs/generated/LEDGER_RUN_SUMMARY.md)
- [docs/generated/README.md](docs/generated/README.md)
- [docs/generated/STATUS_AND_WIP.md](docs/generated/STATUS_AND_WIP.md)
- [docs/NO_VM_ARCHITECTURE.md](docs/NO_VM_ARCHITECTURE.md)
- [docs/policies/README.md](docs/policies/README.md)
- [docs/runbooks/README.md](docs/runbooks/README.md)
- [docs/SCORING_POLICY.md](docs/SCORING_POLICY.md)
- [docs/TASK_CATALOGS.md](docs/TASK_CATALOGS.md)
- [docs/벤치마크별 루프 엔지니어링 태스크 워크스루.md](docs/벤치마크별 루프 엔지니어링 태스크 워크스루.md)
- [docs/비공개 벤치마크 레포 운영 개편.md](docs/비공개 벤치마크 레포 운영 개편.md)
- [docs/자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md](docs/자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md)
- [루프 하네스 벤치마크 마크다운 개선.md](루프 하네스 벤치마크 마크다운 개선.md)
- [루프 하네스 벤치마크 설계 개선.md](루프 하네스 벤치마크 설계 개선.md)

<!-- AUTO-DOC-INDEX:END -->
