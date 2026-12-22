# ledger

- `loop_cards.jsonl` — 루프 카드 원장(한 줄 = 한 루프). 스키마: `contracts/loop_card.schema.json`.
  - 2026-12-21 첫 카드: `OSWL-01-L01` (osworld-local, HARNESS, LE-13, promoted,
    hash `905d02549a96679735d37d3d9bca09c84bed0c744cd7f126056d545302d1c115`).
- `task_results.jsonl` — per-task 결과 (schema: `contracts/task_result.schema.json`).
  - 2026-12-21: `oswl01-20261221T170145` error(stack overflow) → `oswl01-20261221T170303` passed.
  - 2026-12-22: `oswl02-20261222T102106` passed (11 checks, offline queue/reconnect flush) ·
    `oswl03-20261222T102252` passed (21 checks, local/merged search ordering) ·
    `oswl04-20261222T105242` passed (17 checks, QR login session persistence) ·
    `oswl05-20261222T105502` passed (8 checks, missing model guidance) ·
    `oswl06-20261222T110118` passed (6 checks, UI submit flow) ·
    `oswl07-20261222T112238` passed (11 checks, Tauri window IPC) → **OSWorld-local 7/7**.
    `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md`.
- `procedure_runs.jsonl` — suite별 순차 절차 실행 기록
  (`benchproc-20261221T170656` 첫 실행 → `benchproc-20261222T120828` 최신:
  mind2web2 `local_subset_target_met` · online-mind2web
  `local_scenarios_executed` · osworld-v2.1 `local_scenarios_executed` ·
  osworld-local `executed` · minecraft `local_sim_executed`).
- `nn_test_runs.jsonl` — N:N 소유 cargo/validator 실행 기록 (CNN 8 · CL-SD 42 ·
  CN3+CL-OVF · LV-VNN 18 PASS; SD-NN selfcheck FAIL 1 known gap).
- `leaderboard_loops.jsonl` — 1위 타깃 순차 루프 레코드 4개 (`LB-01-mind2web2` … `LB-04-minecraft`).
  타깃 스냅샷은 `contracts/leaderboard_targets_v1.json`.
- `local_qualifications.jsonl` — 로컬 리더보드 자격 채점 4 suite (`localqual-20261221T183808`).
  `local_qualification_score=100`, L0 `precondition_complete:true`, `official_leaderboard:false` (구 기록의 `qualified:true`는 폐기된 리더보드 비교 게이트).
- `task_list_items.jsonl` — 공식 task 430개 항목별 레코드 (instruction/rubric 가용성·blocked 사유).
- `task_list_coverage.jsonl` — 공식 task list 커버리지 aggregate (`tasklist-20261221T184544`):
  430 tasks · instruction 310 · rubric 10 (134 nodes) · locally_runnable 0.
- `local_deterministic_scores.jsonl` — AI API 없는 로컬 deterministic 채점 4 suite
  (`localdet-20261221T190458`, `LD-01-mind2web2` … `LD-04-minecraft`): 100.0 vs #1 target,
  L1 `schema_complete:true`, `leaderboard_comparison_allowed:false`, `official_leaderboard:false` (구 기록의 `qualified:true`는 폐기).
- `conversation_judgments.jsonl` — 이 대화에서 내린 공식 rubric leaf 판정 + 공식 aggregation
  (CJ-20261222-01..09: dev 3 task × 예시 답안 3개 = 9 판정;
  CJ-20261222-10..13: 난이도 보정 dev-4 × deepseek-harness 답안 1개 = 4 판정, 모두 1.0).
- `conversation_judge_summary.jsonl` — 위 판정 요약. 예시 답안 9개
  (`cjsummary-20261222T053545`: partial 0.5593 · success 0.3333 · pass3 0.6667),
  그리고 보정 dev-4 (`cjsummary-20261221T223320`: 1.0/1.0/1.0, 공식 아님).
- `difficulty_calibration.jsonl` — 공식 난이도 기준 로컬 보정 리포트
  (`difficulty-20261221T214611`): Online-Mind2Web 173과제 공식 분포 가중 replay
  평균 오차 2.59pp · Mind2Web2 복잡도 일치 4과제 · OSWorld 집계/공개 showcase.
  전부 `official_leaderboard:false`, `official_score:null`.
- `dataset_reviews.jsonl` — 실행 전 데이터셋 검수
  (`datasetreview-20261221T221400`). Online-Mind2Web 173 라벨 중 의미가 달라진
  15개를 제외한 reviewed subset 158개(easy 66/medium 80/hard 12), 공개 baseline
  replay 평균 오차 3.52pp. Mind2Web2 dev-4 7/7 검사 통과. 공식 점수 아님.
- `leaderboard_rechecks.jsonl` — 2026-12-22 라이브 1위 재확인
  (`lbrecheck-20261221T221543`): Mind2Web2 QUEST-35B 0.305 ·
  Online-Mind2Web MolmoWeb2 75.3 · OSWorld v2.1 Claude Opus 5 max 44.33/77.67 ·
  Minecraft GPT-6 Astra 19.17 ← OVERALL 값이었음.
  + `lbrecheck-20261222-minecraft-correction` (2026-12-22, computer-use 브라우저):
  CUA-bench Game **TASK: MINECRAFT** #1 **30.00%** (Claude Opus 5.5·Claude Opus 5·GPT-6 Astra
  3-way tie). 근거 `evidence/minecraft_leaderboard_recheck_2026-12-22.md`.
- `minecraft_local_runs.jsonl` — **LOCAL** `minecraft_like` sim baseline
  (`mclike-local-20261221T235511`): 13/13 rungs = 100.0%, api_assisted,
  seeds 1..30 + 20261222, `official_leaderboard:false`, `official_score:null`,
  `state:local_sim_target_met_not_official`.
  - `minecraft_like_seed_20261222.json` — default seed 상세 리포트.
  - `minecraft_like_seeds/seed_1..30.json` — 30-seed sweep 리포트.
  - `evidence/minecraft_leaderboard_recheck_2026-12-22.md` — 리더보드 30.00% 재확인 근거.
  - `cargo_test_*.log` — sandbox-game/runtime 테스트 로그 (*.log는 gitignore).
- `local_benchmark_runs.jsonl` — 난이도 보정 public dev-4 로컬 실행
  (`mw2local-20261221T223320`): conversation judge 4/4 pass,
  partial/success/pass3 = 1.0 vs #1 target 0.60/0.305/0.454.
  `state: local_subset_target_met_not_official`, `official_score:null`.
- `online_mind2web_local_runs.jsonl` — **로컬** 공개 Mind2Web reference
  trajectory replay (`omwlocal-20261222T120812`): reviewed 158/158 passed,
  score 1.0, `official:false`, `official_score:null`,
  `trajectory_mode:public_reference_replay`.
  시나리오 정의 `suites/online-mind2web/local_scenarios.json`,
  원본 action `suites/online-mind2web/reference_trajectories.json`.
- `osworld_v21_local_runs.jsonl` — **로컬** OSWorld v2.1 공개 showcase/task
  manifest 시나리오 (`osw21local-20261222T120038`): 9/9 passed, score 1.0,
  `official:false`, `official_score:null`.
  시나리오 정의 `suites/osworld/local_scenarios.json`,
  evidence `evidence/osworld_v21_local/<run_id>/`.
- `run_events.jsonl` — L0–L3 정규화 실행 이벤트 원장
  (`benchloop.loop_record.record_execution`). L4/L5/OFFICIAL_LOOP_R 레버 실행은
  `loop_cards.jsonl`로 승격한다.
- `candle_gpu_backend_runs.jsonl` — candle-rocm-vulkan CUDA/ROCm/Vulkan Python
  백엔드 검증(`official:false`, L0 환경 게이트).
- `local_judge_runs.jsonl` — 공개 dev 전용 비공식 judge 실험
  (`local_judge.py` / `python -m benchloop local-judge`). Mind2Web2 공개 dev
  10개와 Online-Mind2Web reviewed 158개만 허용하고 private/gated task는 거부한다.
  모든 레코드 `official:false`, `official_score:null`.
- Colab 런 원장 — 저장소 밖 Drive `benchmark-runs/<run_id>/`에
  `run_manifest.json`·`tasks.jsonl`·`resume_token.json`·`scorer/`를 보관한다.
  공식 점수는 공식 scorer 출력 파일이 있을 때만 기록한다.
- `setup_log.md` — 설정·환경 작업의 시간순 기록.
- `build_premium_discount_app_cuda_dev.log` — CUDA dev 빌드 로그 (*.log는 gitignore).

`python -m benchloop ledger verify`로 `loop_cards.jsonl` 해시 체인을 검증한다.
