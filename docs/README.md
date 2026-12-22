# docs

`_benchmark/` 원본 설계 문서의 스냅샷(2026-12-21). 원본이 바뀌면 여기도 갱신한다.

| 파일 | 내용 |
| :--- | :--- |
| `벤치마크 종합 설계.md` | 트랙 V/E/P/X 총람, 외부 3대 벤치마크, 게이트·예산 |
| `벤치마크 루프 엔지니어링 하네스 설계.md` | 4-구역 토폴로지, CI/CD, 로드맵 |
| `코스 N_N 통합 벤치마크 설계.md` | 3대 벤치마크 역설계, 3층 채점기, 스키마 |
| `코스 N_N 증류 하네스 설계.md` | 합성 증류 폐루프, 과적합 격리 |
| `마인크래프트 벤치마크 설계.md` | Minecraft 트랙(MC-01..12) 설계 |
| `벤치마크별 루프 엔지니어링 하네스 설계.md` | v1.1 — 레버 LE-01..13, P0–P8, 게이트 G0–G7, continual-harness 교차검증 |
| `벤치마크별 루프 엔지니어링 태스크 워크스루.md` | 태스크 단위 예시 워크스루 |
| `자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md` | logis-center·louis-vision 자체 LLM/SDS 적용 검토 |
| `비공개 벤치마크 레포 운영 개편.md` | 비공개 레포·공식 채점만 사용 결정, 하드웨어 사양 영향 |
| `NN_TEST_SCENARIOS.md` | 3개 프로젝트 N:N 테스트 시나리오 전수 인벤토리 (2026-12-21) |
| `NN_BENCHMARK_PROCEDURE_MAP.md` | N:N 시나리오 → suite별 벤치마크 절차 대입 |
| `PROCEDURE_RUN_2026-12-21.md` | 순차 절차 실행 기록 (OSWL-01 passed, 나머지 blocked/design_only) |
| `LEADERBOARD_TARGETS.md` | 리더보드 1위 타깃 스냅샷(Mind2Web2/OMW/OSWorld v2.1/Minecraft)과 1위 달성 루프 — **Minecraft 타깃 30.00%로 정정 (2026-12-22)** |
| `LOCAL_SCORING_DESIGN.md` | Local Leaderboard Qualification — 로컬 채점 설계 (공식 점수 아님) |
| `OFFICIAL_TASK_LIST_COVERAGE.md` | 공식 task 430개 전수 대입 — task-level 커버리지·차단 사유 |
| `LOCAL_DETERMINISTIC_SCORING.md` | AI API 없이 공식 task 430개 deterministic 체크포인트 채점 (공식 아님) |
| `CONVERSATION_JUDGE_PROTOCOL.md` | 이 대화에서 수행하는 LLM judge 프로토콜과 막힐 때 컴퓨터 유즈 브라우저 검색을 사용하는 리서치 원칙 |
| `PRIVATE_TEST_PROCEDURE_RESEARCH.md` | private test 생성 절차 리서치 — 공식 private test는 우리가 만들 수 없음 |
| `LOCAL_DIFFICULTY_CALIBRATION.md` | 공식 난이도 분포를 로컬 subset·가중 replay에 반영한 보정 결과 |
| `DATASET_REVIEW_2026-12-22.md` | 실행 전 데이터셋 검수 — Mind2Web2 dev-4, Online-Mind2Web 173→158 라벨, OSWorld/MC 경계 |
| `MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md` | 난이도 보정 public dev-4 로컬 실행 — conversation judge 4/4 pass (공식 아님) |
| `MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md` | Rust Minecraft MIT/Apache 라이선스 조사와 louis-vision sim 복제·확장 경로 비교 |
| `MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md` | `sandbox-game` 크레이트와 `minecraft_like` 프로파일 확장 설계 논의안 (구현 전) |
| `MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md` | `sandbox-game`/`minecraft_like` 구현·runtime 배선·테스트·로컬 13/13 baseline, 리더보드 타깃 30.00% 정정 |
| `OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md` | OSWorld-local OSWL-02/03 실행 — offline queue·reconnect flush, local/merged search ordering (internal_scenario) |
| `OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` | OSWorld-local OSWL-04/05/06 실행 — QR login session, missing model guidance, Chromium UI submit flow |
| `OSWORLD_LOCAL_OSWL_07_2026-12-22.md` | OSWorld-local OSWL-07 — Tauri WebView2 CDP: window IPC·command round trip·session restore |
| `ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md` | Online-Mind2Web 공개 reference trajectory 158개 로컬 replay — 158/158 passed (공식 아님) |
| `OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md` | OSWorld v2.1 공개 showcase 8과제 + task hash manifest 로컬 시나리오 9/9 passed (공식 아님) |
| `WORK_IN_PROGRESS.md` | 현재 진행 상태와 다음 작업 |
| `VALIDATION_RUNBOOK.md` | suite별 검증 순서·명령 |
| `HARNESS_LOOP_WIRING.md` | 결과 → 프로젝트 변경 → 재평가 → ledger |

> 이 저장소는 **공식(native) 채점만** 1차 점수로 쓴다. 위 설계 문서의 Tri-Modal Evaluator·내부 루프는 참고 문서이며, primary score로 채택하지 않는다.
