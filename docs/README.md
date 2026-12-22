# docs

`_benchmark/` 원본 설계 문서의 스냅샷(2026-12-21). 원본이 바뀌면 여기도 갱신한다.

| 파일 | 내용 |
| :--- | :--- |
| `docs/archive/grand_designs_2026-12-21/벤치마크 종합 설계.md` | 트랙 V/E/P/X 총람, 외부 3대 벤치마크, 게이트·예산 |
| `docs/archive/grand_designs_2026-12-21/벤치마크 루프 엔지니어링 하네스 설계.md` | 4-구역 토폴로지, CI/CD, 로드맵 |
| `docs/archive/grand_designs_2026-12-21/코스 N_N 통합 벤치마크 설계.md` | 3대 벤치마크 역설계, 3층 채점기, 스키마 |
| `docs/archive/grand_designs_2026-12-21/코스 N_N 증류 하네스 설계.md` | 합성 증류 폐루프, 과적합 격리 |
| `docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md` | Minecraft 트랙(MC-01..12) 설계 |
| `docs/archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md` | v1.1 — 레버 LE-01..13, P0–P8, 게이트 G0–G7, continual-harness 교차검증 |
| `벤치마크별 루프 엔지니어링 태스크 워크스루.md` | 태스크 단위 예시 워크스루 |
| `자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md` | logis-center·louis-vision 자체 LLM/SDS 적용 검토 |
| `비공개 벤치마크 레포 운영 개편.md` | 비공개 레포·공식 채점만 사용 결정, 하드웨어 사양 영향 |
| `NN_TEST_SCENARIOS.md` | 3개 프로젝트 N:N 테스트 시나리오 전수 인벤토리 (2026-12-21) |
| `NN_BENCHMARK_PROCEDURE_MAP.md` | N:N 시나리오 → suite별 벤치마크 절차 대입 |
| `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` | 순차 절차 실행 기록 (OSWL-01 passed, 나머지 blocked/design_only) |
| `LEADERBOARD_TARGETS.md` | 리더보드 1위 타깃 스냅샷(Mind2Web2/OMW/OSWorld v2.1/Minecraft)과 1위 달성 루프 — **Minecraft 타깃 30.00%로 정정 (2026-12-22)** |
| `COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md` | Colab Pro(H100)에서 Mind2Web2/Online-Mind2Web 공식 후보를 샤드·재개 방식으로 실행하고 AI로 개발하는 설계 |
| `TWO_TRACK_LOCAL_COLAB_2026-12-22.md` | 로컬(공개 dev judge·로컬 시나리오)과 Colab(AI 개발·공식 후보 샤드) 2트랙 개편·명령·승격 게이트 |
| `LOCAL_SCORING_DESIGN.md` | Local Leaderboard Qualification — 로컬 채점 설계 (공식 점수 아님) |
| `OFFICIAL_TASK_LIST_COVERAGE.md` | 공식 task 430개 전수 대입 — task-level 커버리지·차단 사유 |
| `LOCAL_DETERMINISTIC_SCORING.md` | AI API 없이 공식 task 430개 deterministic 체크포인트 채점 (공식 아님) |
| `CONVERSATION_JUDGE_PROTOCOL.md` | 이 대화에서 수행하는 LLM judge 프로토콜과 막힐 때 컴퓨터 유즈 브라우저 검색을 사용하는 리서치 원칙 |
| `PRIVATE_TEST_PROCEDURE_RESEARCH.md` | private test 생성 절차 리서치 — 공식 private test는 우리가 만들 수 없음 |
| `docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md` | 공식 난이도 분포를 로컬 subset·가중 replay에 반영한 보정 결과 |
| `DATASET_REVIEW_2026-12-22.md` | 실행 전 데이터셋 검수 — Mind2Web2 dev-4, Online-Mind2Web 173→158 라벨, OSWorld/MC 경계 |
| `docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md` | 난이도 보정 public dev-4 로컬 실행 — conversation judge 4/4 pass (공식 아님) |
| `MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md` | Rust Minecraft MIT/Apache 라이선스 조사와 louis-vision sim 복제·확장 경로 비교 |
| `docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md` | `sandbox-game` 크레이트와 `minecraft_like` 프로파일 확장 설계 논의안 (구현 전) |
| `MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md` | `sandbox-game`/`minecraft_like` 구현·runtime 배선·테스트·로컬 13/13 baseline, 리더보드 타깃 30.00% 정정 |
| `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md` | OSWorld-local OSWL-02/03 실행 — offline queue·reconnect flush, local/merged search ordering (internal_scenario) |
| `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` | OSWorld-local OSWL-04/05/06 실행 — QR login session, missing model guidance, Chromium UI submit flow |
| `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md` | OSWorld-local OSWL-07 — Tauri WebView2 CDP: window IPC·command round trip·session restore |
| `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md` | Online-Mind2Web 공개 reference trajectory 158개 로컬 replay — 158/158 passed (공식 아님) |
| `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md` | OSWorld v2.1 공개 showcase 8과제 + task hash manifest 로컬 시나리오 9/9 passed (공식 아님) |
| `WORK_IN_PROGRESS.md` | 현재 진행 상태와 다음 작업 |
| `VALIDATION_RUNBOOK.md` | suite별 검증 순서·명령 |
| `HARNESS_LOOP_WIRING.md` | 결과 → 프로젝트 변경 → 재평가 → ledger |

> 이 저장소는 **공식(native) 채점만** 1차 점수로 쓴다. 위 설계 문서의 Tri-Modal Evaluator·내부 루프는 참고 문서이며, primary score로 채택하지 않는다.

<!-- AUTO-DOC-INDEX:START -->

## 자동 문서 색인 (generated)

- [Colab 루프 하네스 벤치마크 개선.md](../Colab 루프 하네스 벤치마크 개선.md)
- [docs/adr/ADR-0001-local-official-boundary.md](adr/ADR-0001-local-official-boundary.md)
- [docs/adr/README.md](adr/README.md)
- [docs/architecture/README.md](architecture/README.md)
- [docs/architecture/RUST_PIN_AND_ADAPTER_CONTRACTS.md](architecture/RUST_PIN_AND_ADAPTER_CONTRACTS.md)
- [docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md](archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크 루프 엔지니어링 하네스 설계.md](archive/grand_designs_2026-12-21/벤치마크 루프 엔지니어링 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크 종합 설계.md](archive/grand_designs_2026-12-21/벤치마크 종합 설계.md)
- [docs/archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md](archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/코스 N_N 증류 하네스 설계.md](archive/grand_designs_2026-12-21/코스 N_N 증류 하네스 설계.md)
- [docs/archive/grand_designs_2026-12-21/코스 N_N 통합 벤치마크 설계.md](archive/grand_designs_2026-12-21/코스 N_N 통합 벤치마크 설계.md)
- [docs/archive/plans_and_snapshots/EMBEDDING_LOGIC_ALIGNMENT_PLAN.md](archive/plans_and_snapshots/EMBEDDING_LOGIC_ALIGNMENT_PLAN.md)
- [docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md](archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md)
- [docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md](archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md)
- [docs/archive/plans_and_snapshots/PYTHON_RUST_BRIDGE_PLAN.md](archive/plans_and_snapshots/PYTHON_RUST_BRIDGE_PLAN.md)
- [docs/archive/plans_and_snapshots/TASK_LEVEL_BRIDGE_PLAN.md](archive/plans_and_snapshots/TASK_LEVEL_BRIDGE_PLAN.md)
- [docs/archive/README.md](archive/README.md)
- [docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md](archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md)
- [docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md](archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md](archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md](archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md](archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md)
- [docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md](archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md)
- [docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md](archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md)
- [docs/CANDLE_GPU_BACKEND_PYTHON.md](CANDLE_GPU_BACKEND_PYTHON.md)
- [docs/CAPABILITY_MATCHING.md](CAPABILITY_MATCHING.md)
- [docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md](COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md)
- [docs/CONVERSATION_JUDGE_PROTOCOL.md](CONVERSATION_JUDGE_PROTOCOL.md)
- [docs/DATASET_REVIEW_2026-12-22.md](DATASET_REVIEW_2026-12-22.md)
- [docs/EMBEDDING_DISTILL_PYRAMID_GUIDE.md](EMBEDDING_DISTILL_PYRAMID_GUIDE.md)
- [docs/generated/LEDGER_RUN_SUMMARY.md](generated/LEDGER_RUN_SUMMARY.md)
- [docs/generated/README.md](generated/README.md)
- [docs/generated/STATUS_AND_WIP.md](generated/STATUS_AND_WIP.md)
- [docs/HARNESS_LOOP_WIRING.md](HARNESS_LOOP_WIRING.md)
- [docs/LEADERBOARD_TARGETS.md](LEADERBOARD_TARGETS.md)
- [docs/LOCAL_DETERMINISTIC_SCORING.md](LOCAL_DETERMINISTIC_SCORING.md)
- [docs/LOCAL_SCORING_DESIGN.md](LOCAL_SCORING_DESIGN.md)
- [docs/LOGIS_CENTER_BENCHMARK_INTEGRATION.md](LOGIS_CENTER_BENCHMARK_INTEGRATION.md)
- [docs/LOUIS_VISION_BENCHMARK_INTEGRATION.md](LOUIS_VISION_BENCHMARK_INTEGRATION.md)
- [docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md](MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md)
- [docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md](MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md)
- [docs/NN_BENCHMARK_PROCEDURE_MAP.md](NN_BENCHMARK_PROCEDURE_MAP.md)
- [docs/NN_TEST_SCENARIOS.md](NN_TEST_SCENARIOS.md)
- [docs/NO_VM_ARCHITECTURE.md](NO_VM_ARCHITECTURE.md)
- [docs/OFFICIAL_TASK_LIST_COVERAGE.md](OFFICIAL_TASK_LIST_COVERAGE.md)
- [docs/policies/README.md](policies/README.md)
- [docs/PRIVATE_TEST_PROCEDURE_RESEARCH.md](PRIVATE_TEST_PROCEDURE_RESEARCH.md)
- [docs/PROJECT_BENCHMARK_CROSSCHECK.md](PROJECT_BENCHMARK_CROSSCHECK.md)
- [docs/PYTHON_RUST_BRIDGE_DESIGN.md](PYTHON_RUST_BRIDGE_DESIGN.md)
- [docs/runbooks/README.md](runbooks/README.md)
- [docs/SCORING_POLICY.md](SCORING_POLICY.md)
- [docs/TASK_CATALOGS.md](TASK_CATALOGS.md)
- [docs/TASK_COVERAGE_CHECK.md](TASK_COVERAGE_CHECK.md)
- [docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md](TWO_TRACK_LOCAL_COLAB_2026-12-22.md)
- [docs/VALIDATION_RUNBOOK.md](VALIDATION_RUNBOOK.md)
- [docs/WORK_IN_PROGRESS.md](WORK_IN_PROGRESS.md)
- [docs/벤치마크별 루프 엔지니어링 태스크 워크스루.md](벤치마크별 루프 엔지니어링 태스크 워크스루.md)
- [docs/비공개 벤치마크 레포 운영 개편.md](비공개 벤치마크 레포 운영 개편.md)
- [docs/자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md](자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md)
- [루프 하네스 벤치마크 마크다운 개선.md](../루프 하네스 벤치마크 마크다운 개선.md)
- [루프 하네스 벤치마크 설계 개선.md](../루프 하네스 벤치마크 설계 개선.md)

<!-- AUTO-DOC-INDEX:END -->
