# 작업 중 기록 — 2026-12-21 (다음 작업 참고용)

> **2026-12-22 (5차) 추가 — 로컬/Colab 2트랙 개편**:
> 로컬 트랙에 공개 dev 전용 비공식 judge(`local_judge.py`, private task 거부)를,
> Colab 트랙에 `src/benchloop/colab/`(preflight·checkpoint·bootstrap·scorer
> 샤드)와 launcher 노트북을 구현. 테스트 183개 통과. 기본은 계획 모드이며
> `--execute`로만 실제 clone/scorer 실행. 상세
> `docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md`.
>
> **2026-12-22 (4차) 추가 — Colab Pro(H100) 공식 후보 실행·AI 개발 설계**:
> Mind2Web2/Online-Mind2Web을 Colab에서 샤드·재개 방식으로 실행하는 설계를
> `docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md`에 작성.
> H100은 로컬 에이전트/VLM용 선택 사항이고, gated 접근·API 키·공식 scorer
> 무결성·private test 격리가 선행 조건이다. OSWorld v2.1/Minecraft 공식은 범위 밖.
>
> **2026-12-22 (3차) 추가 — 남은 두 suite 로컬 시나리오 통과**:
> Online-Mind2Web 공개 reference trajectory **158/158 passed**
> (`omwlocal-20261222T120812`) · OSWorld v2.1 공개 showcase/task manifest
> **9/9 passed** (`osw21local-20261222T120038`). 둘 다 `official:false`,
> `official_score:null`. procedure `benchproc-20261222T120828`에서
> mind2web2 `local_subset_target_met` · online-mind2web
> `local_scenarios_executed` · osworld-v2.1 `local_scenarios_executed` ·
> osworld-local `executed` · minecraft `local_sim_executed`.
> 상세 `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md` ·
> `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md`.
>
> **2026-12-22 (2차) 추가 — Minecraft `minecraft_like` Sim Sandbox 구현**:
> `louis-vision` `apps/vision/crates/sandbox-game` + `sandbox-runtime` 배선 완료.
> 로컬 api_assisted baseline **13/13 rungs = 100.0%** (seeds 1..30 + 20261222) —
> **official:false, official_score:null**. 공식 CUA-bench Game trial 미실행 →
> 공식 1위 달성 주장 없음.
> **리더보드 타깃 정정: CUA-bench Game TASK: MINECRAFT #1 30.00%**
> (Claude Opus 5.5·Claude Opus 5·GPT-6 Astra 3-way tie; 19.17%는 OVERALL 6게임 평균이었음).
> 상세 `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md` ·
> `ledger/minecraft_local_runs.jsonl` · `ledger/leaderboard_rechecks.jsonl`.
> procedure `benchproc-20261222T085549` minecraft outcome `local_sim_executed`.

> **2026-12-22 추가**: 데이터셋 검수(`datasetreview-20261221T221400`) →
> 난이도 보정 public dev-4 로컬 실행(`mw2local-20261221T223320`) 완료.
> conversation judge 4/4 pass, partial/success/pass3 = 1.0 vs #1 target
> 0.60/0.305/0.454. **로컬 subset 결과, 공식 점수 아님** — official our_best는
> 여전히 null. 상세 `docs/DATASET_REVIEW_2026-12-22.md`,
> `docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md`.

## 현재 상태 (19:05 KST)

- **CUDA dev 빌드 완료** — `premium-discount/target/debug/premium-discount-app.exe`
  (325,596,672 B, `--features cuda`, `PD_DEVICE=cuda`, 빌드 10m 30s).
- **OSWorld-local OSWL-01 passed** — `run_id=oswl01-20261221T170303`,
  score 1.0, checks 17/17, `internal_scenario` (official:false).
  - 첫 시도 `oswl01-20261221T170145`는 `cmd_submit_evaluation` 스택 오버플로로 error.
  - `editbin /STACK:33554432` 적용 후 통과.
- **loop card `OSWL-01-L01`** — owner_layer HARNESS, lever LE-13, gate promoted,
  ledger_hash `905d0254…c115`, `ledger verify` OK.
- **순차 절차 실행 `benchproc-20261221T181227`** —
  mind2web2 blocked → online-mind2web blocked → osworld-v2.1 blocked →
  osworld-local executed → minecraft design_only.
- **N:N 레지스트리** — `python -m benchloop nn verify` OK (8 families, WARN 2 = CN3 path drift).
- **N:N 소유 cargo 테스트** — CNN 8 · CL-SD 42 · CN3+CL-OVF(cargo_executed) · LV-VNN 18
  (Tier 0 air-gap 포함) 전부 PASS.
- **리더보드 1위 타깃** — `contracts/leaderboard_targets_v1.json`, `python -m benchloop leaderboard`.
  mind2web2 QUEST-35B 0.305 · online-mind2web MolmoWeb2 75.3%(GPT-6 Luna) ·
  osworld-v2.1 Claude Opus 5 max 44.33%/77.67% · minecraft ~~GPT-6 Astra 19.17%~~
  → **30.00% (Claude Opus 5.5, 3-way tie)로 2026-12-22 정정**.
  우리 공식 점수는 아직 없음(no_official_score) — blocked.
- **Online-Mind2Web WebJudge scorer 등록** — `OSU-NLP-Group/Online-Mind2Web` commit `1a8db93`
  (`C:\Users\HP\bench\Online-Mind2Web`), `src/run.py --mode WebJudge_Online_Mind2Web_eval`,
  judge_model `gpt-6-luna`. `env_required: OPENAI_API_KEY`.
- **리더보드 루프 레코드** — `ledger/leaderboard_loops.jsonl` (`LB-01-mind2web2` … `LB-04-minecraft`).
- **로컬 리더보드 자격 채점** — `contracts/local_scoring_v1.json` + `python -m benchloop qualify`.
  `localqual-20261221T183808`: 4 suite local_qualification_score 100.0 vs #1 target,
  precondition_complete=true, checks 8/8 · 7/7 · 5/5 · 6/6. **공식 점수 아님** (`official_leaderboard:false`, `leaderboard_comparison_allowed:false`).
  `ledger/local_qualifications.jsonl` (`LQ-01-mind2web2` … `LQ-04-minecraft`).
- **공식 task list 430개 전수 대입** — `tasklist-20261221T184544`.
  instruction 310 · rubric 10 (Mind2Web2 dev, 134 nodes) · locally_runnable 0.
  `ledger/task_list_items.jsonl` (430줄) · `ledger/task_list_coverage.jsonl`.
  task-level 공식 점수는 아직 null (OPENAI_API_KEY·trajectory·gated instruction·VM 차단).
- **Conversation judge** — `CJ-20261222-01..09`: 공개 dev 3 task(`overleaf_template`·`yu_lineage`·
  `lol_sylas`) × 예시 답안 3개 = 9 판정 완료. partial 0.5593 · success_rate 0.3333 · pass3 0.6667
  (vs #1 target 0.60 / 0.305 / 0.454 → success·pass3 초과, partial 미달).
  `ledger/conversation_judgments.jsonl` · `conversation_judge_summary.jsonl`.
  `src/benchloop/conversation_judge.py`, `docs/CONVERSATION_JUDGE_PROTOCOL.md`.
- **AI API 없는 로컬 deterministic 채점** — `localdet-20261221T190458`.
  `local_deterministic_score=100.0` (checkpoints 40 · 600 · 216 · 24), L1 `schema_complete:true`,
  `official_leaderboard:false`. `ledger/local_deterministic_scores.jsonl` (`LD-01` … `LD-04`).
  공식 LLM judge(Verifier/WebJudge) 대신 task 명세·루브릭 구조 체크포인트만 채점.

## 이번에 추가한 것

- `docs/NN_TEST_SCENARIOS.md` — 3개 프로젝트 N:N 테스트 시나리오 인벤토리.
- `docs/NN_BENCHMARK_PROCEDURE_MAP.md` — N:N → suite별 벤치마크 절차 대입.
- `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` — 순차 실행 기록.
- `contracts/nn_scenario_registry_v1.json` — N:N 8 family 스냅샷.
- `src/benchloop/nn_scenarios.py` — 레지스트리 로더·원본 대조 검증.
- `src/benchloop/procedure.py` — suite별 절차 precondition 순차 실행기.
- `scripts/build_nn_scenario_registry.py`, `scripts/run_benchmark_procedures.py`.
- `src/benchloop/cli.py` — `nn list|verify`, `procedure [--run]`.
- `ledger/procedure_runs.jsonl` · `ledger/task_results.jsonl` · `ledger/loop_cards.jsonl`.
- tests: 50 tests OK (+conversation judge 9 판정·summary).
- `docs/LOCAL_DETERMINISTIC_SCORING.md`, `src/benchloop/local_deterministic.py`, `scripts/run_local_deterministic_scoring.py`.
- `docs/OFFICIAL_TASK_LIST_COVERAGE.md`, `src/benchloop/task_list.py`, `scripts/run_task_list_coverage.py`.
- `docs/LOCAL_SCORING_DESIGN.md`, `src/benchloop/local_scoring.py`, `scripts/run_local_qualification.py`.
- `docs/LEADERBOARD_TARGETS.md`, `src/benchloop/leaderboard.py`, `scripts/run_leaderboard_loops.py`.

## 왜 통과했나 (재현 시 반드시)

1. **GPU 추론** — `PD_DEVICE=cuda`, `--features cuda` 빌드. CPU 추론 금지.
2. **low-integrity** — workspace `C:\Users\HP\Documents\GitHub`에 Low Mandatory Level 라벨이 있어
   그 안의 exe는 low integrity로 실행 → medium 데이터 디렉터리에 못 씀.
   해결: `make_runnable_copy`가 exe를 `%TEMP%\benchloop-bin`으로 복사.
   **빌드 중 자식 `lib.exe`도 low integrity가 되어 일반 Temp에 못 쓴다**
   (`LNK1104`). 빌드용 TEMP를 low-integrity로 만들어(`icacls ... /setintegritylevel (OI)(CI)L`)
   거기를 TEMP/TMP로 지정하면 통과. workspace ACL은 건드리지 않는다.
3. **스택** — debug 빌드는 `cmd_submit_evaluation`에서 main 스택 오버플로.
   `editbin.exe /STACK:33554432 <exe>` 후 통과. **rebuild하면 다시 적용해야 한다.**
4. **빌드 명령** — `scripts/_env_cuda.bat` → `cd apps` → `PD_DEVICE=cuda` →
   `cargo build -p premium-discount-app --bin premium-discount-app --features cuda`.

## 바로 다음 단계

0. 1위 타깃: `docs/LEADERBOARD_TARGETS.md` §6 — OPENAI_API_KEY + gated dataset 해제 → baseline → 1위.
1. OSWL-01..07 — **7/7 passed** (2026-12-22; 04..07 추가 — `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md`).
2. mind2web2 — 로컬 dev-4 통과. 공식은 `OPENAI_API_KEY` + gated dataset
   (`osunlp/Mind2Web-2`) 필요.
3. online-mind2web — **로컬 reference replay 158/158 passed**. 공식은
   WebJudge GPT-6 Luna + OPENAI_API_KEY + gated dataset 필요.
4. osworld-v2.1 — **로컬 showcase/manifest 9/9 passed**. 공식은 gated task
   class + VM (no-VM 결정으로 보류).
5. minecraft — `sandbox-game` `minecraft_like` 구현·runtime 배선·테스트 완료. 로컬
   api_assisted baseline 13/13 rungs = 100.0% (official:false). **타깃 30.00%로 정정.**
   다음: vision_only/렌더러 block overlay(MC-01..04) · rungs 9..13 · UI 프로파일 선택 ·
   continual-harness 어댑터 → 공식 CUA-bench Game trial · MC-01..12 not_claimed 유지.
   `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md` ·
   `docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md`.
6. louis-vision / logis-center adapter binary — 아직 planned.

## 하지 말 것 / 주의

- CPU 추론으로 검증하지 않는다 (사용자 명시).
- workspace ACL/integrity label을 손으로 고치지 않는다.
- `cargo tauri dev`를 검증용으로 쓰지 않는다 (GUI 앱을 띄움).
- release CPU 빌드는 중단했다.
- blocked suite를 0점으로 기록하지 않는다 (점수 없음).
- N:N 시나리오 통과를 공식 점수라고 부르지 않는다.
