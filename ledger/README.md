# ledger

- `loop_cards.jsonl` — 루프 카드 원장(한 줄 = 한 루프). 스키마: `contracts/loop_card.schema.json`.
  - 2026-12-21 첫 카드: `OSWL-01-L01` (osworld-local, HARNESS, LE-13, promoted,
    hash `905d02549a96679735d37d3d9bca09c84bed0c744cd7f126056d545302d1c115`).
- `task_results.jsonl` — per-task 결과 (schema: `contracts/task_result.schema.json`).
  - 2026-12-21: `oswl01-20261221T170145` error(stack overflow) → `oswl01-20261221T170303` passed.
- `procedure_runs.jsonl` — suite별 순차 절차 실행 기록
  (`benchproc-20261221T170656` 첫 실행 → `benchproc-20261221T181227` 최신).
- `nn_test_runs.jsonl` — N:N 소유 cargo/validator 실행 기록 (CNN 8 · CL-SD 42 ·
  CN3+CL-OVF · LV-VNN 18 PASS; SD-NN selfcheck FAIL 1 known gap).
- `leaderboard_loops.jsonl` — 1위 타깃 순차 루프 레코드 4개 (`LB-01-mind2web2` … `LB-04-minecraft`).
  타깃 스냅샷은 `contracts/leaderboard_targets_v1.json`.
- `local_qualifications.jsonl` — 로컬 리더보드 자격 채점 4 suite (`localqual-20261221T183808`).
  `local_qualification_score=100` vs leaderboard #1 target, `qualified:true`, `official_leaderboard:false`.
- `task_list_items.jsonl` — 공식 task 430개 항목별 레코드 (instruction/rubric 가용성·blocked 사유).
- `task_list_coverage.jsonl` — 공식 task list 커버리지 aggregate (`tasklist-20261221T184544`):
  430 tasks · instruction 310 · rubric 10 (134 nodes) · locally_runnable 0.
- `local_deterministic_scores.jsonl` — AI API 없는 로컬 deterministic 채점 4 suite
  (`localdet-20261221T190458`, `LD-01-mind2web2` … `LD-04-minecraft`): 100.0 vs #1 target,
  qualified:true, `official_leaderboard:false`.
- `conversation_judgments.jsonl` — 이 대화에서 내린 공식 rubric leaf 판정 + 공식 aggregation
  (CJ-20261222-01..09: dev 3 task × 예시 답안 3개 = 9 판정).
- `conversation_judge_summary.jsonl` — 위 9 판정 요약 (`cjsummary-20261222T053545`):
  partial 0.5593 · success_rate 0.3333 · pass3 0.6667 (dev-3, conversation judge, 공식 아님).
- `difficulty_calibration.jsonl` — 공식 난이도 기준 로컬 보정 리포트
  (`difficulty-20261221T214611`): Online-Mind2Web 173과제 공식 분포 가중 replay
  평균 오차 2.59pp · Mind2Web2 복잡도 일치 4과제 · OSWorld 집계/공개 showcase.
  전부 `official_leaderboard:false`, `official_score:null`.
- `setup_log.md` — 설정·환경 작업의 시간순 기록.
- `build_premium_discount_app_cuda_dev.log` — CUDA dev 빌드 로그 (*.log는 gitignore).

`python -m benchloop ledger verify`로 `loop_cards.jsonl` 해시 체인을 검증한다.
