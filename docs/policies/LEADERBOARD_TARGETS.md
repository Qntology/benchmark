---
doc_id: leaderboard-targets
title: Leaderboard targets
doc_type: reference
status: active
authority: non_normative
scoring_tiers: [OFFICIAL_LOOP_R]
contracts_bound: [contracts/leaderboard_targets_v1.json]
rust_crates_bound: []
---
# 리더보드 1위 타깃 스냅샷 · 1위 달성 루프 (2026-12-21, minecraft 2026-12-22 정정)

> 2026-12-21 조회 스냅샷. 리더보드는 수시로 변한다.
> **2026-12-22 정정: Minecraft 타깃은 30.00%(3-way tie)다. 19.17%는 CUA-bench Game
> OVERALL(6게임 평균) 값이었다.** 상세 §2.4·§8.
> 기계 판독 원본: `contracts/leaderboard_targets_v1.json`.
> 우리 공식 점수는 `ledger/task_results.jsonl`의 `official:true` 행에서만 읽는다
> (`python -m benchloop leaderboard`).
> 루프 기록: `ledger/leaderboard_loops.jsonl`.

## 1. 1위 타깃 한눈에

| suite | 리더보드 (기본 뷰) | 1위 | 주 지표 | 1위 값 | 2위 | 우리 공식 점수 |
| :--- | :--- | :--- | :--- | ---: | ---: | :--- |
| mind2web2 | Mind2Web 2 Leaderboard | **QUEST-35B** | Success Rate | **0.305** | 0.28 | 없음 |
| online-mind2web | Online-Mind2Web — GPT-6 Luna judge | **MolmoWeb2** | Average SR | **75.3%** | 50.3% | 없음 |
| osworld-v2.1 | OSWorld v2.1 Leaderboard | **Claude Opus 5** (max) | Binary accuracy | **44.33%** | 39.25% | 없음 |
| minecraft | CUA-bench Game (Vals AI) **TASK: MINECRAFT** 13-step ladder | **Claude Opus 5.5** (3-way tie) | milestone score | **30.00%** | 25.00% (Claude Fable 5.1) | 없음 |

- "우리 공식 점수 없음"은 **0점이 아니다** — 아직 공식 scorer를 돌리지 못한 blocked 상태다.
  `benchloop leaderboard`의 `state`는 모두 `no_official_score`.
- N:N 시나리오 통과나 internal_scenario(OSWorld-local) 점수는 리더보드 타깃에 넣지 않는다.

## 2. 스냅샷 상세 (출처 · 기준 뷰)

### 2.1 Mind2Web 2

- 출처: `https://osu-nlp-group.github.io/Mind2Web-2/leaderboard_data.json` (2026-12-21 조회, 14행)
- 리더보드 기본 정렬: **success_rate**. `Human`은 Reference 행으로 순위에서 제외.
- **#1 QUEST-35B** (2026-05-17): success **0.305**, partial 0.548, pass3 0.454.
- 지표별 #1: partial_completion **Tencent Youtu Deep Research 0.60** (2025-10-23) ·
  pass3 **QUEST-35B 0.454**.
- top5 success_rate: QUEST-35B 0.305 → OpenAI Deep Research 0.28 → Tencent Youtu 0.27 →
  Grok DeeperSearch 0.27 → TongAgents 0.2501.
- Human reference: success 0.54 · partial 0.79 · pass3 0.83.
- **타깃 게이트**: success_rate ≥ 0.305. 세 지표 모두 1위를 주장하려면 partial ≥ 0.60,
  pass3 ≥ 0.454도 필요.

### 2.2 Online-Mind2Web v2

- 출처: `https://huggingface.co/spaces/osunlp/Online_Mind2Web_Leaderboard`
  (Auto Evaluation 탭, **GPT-6 Luna** judge)
- judge: **GPT-6 Luna** — o4-mini가 2026-10-23 퇴역한 뒤 공식 README의 WebJudge Model Update가
  권장하는 대체 백본. (기본 탭은 여전히 legacy o4-mini — 그 탭의 1위는 Hark Handoff 95.3.)
- **#1 MolmoWeb2** (MolmoWeb2-27B, Allen AI, 2026-12-02, Verified): Average SR **75.3%**
  (Easy 85.0 · Medium 76.6 · Hard 63.3).
- 2위 Operator 50.3% · 3위 Claude Computer Use 3.7 46.0%.
- Human Evaluation 탭 1위: Hark Handoff 97.7% (참고 상한).
- **타깃 게이트**: GPT-6 Luna judge에서 average_sr ≥ 75.3%.

### 2.3 OSWorld v2.1

- 출처: `https://osworld-v2.xlang.ai/static/data/leaderboard/official-results.json`
  (updatedAt 2026-12-01; releaseVersions v2026.06.24 / v2026.08.08 / v2.1)
- 기본 뷰: `releaseVersion=all`, `datasetScope=full`, `stepBudget=500`, `modelScope=e2e`,
  default metric **binaryAccuracy**.
- **#1 Claude Opus 5** (reasoning max, batch tool, 500 steps, releaseVersion **v2.1**,
  official true): binary **44.33%**, partial **77.67%**.
- top5: Claude Opus 5 max 44.33 → MuseSpark 1.3 max 39.25 → Claude Opus 5 high 36.89 →
  Claude Opus 5 xhigh 33.33 → Claude Opus 5 medium 33.01.
- offline scope #1: Claude Opus 5 max 48.65 / 79.2.
- `modelScope=all`(agent 포함)에서는 NOCA w/ Claude Opus 5.5 44.44/83.0(official=false),
  Darwinx w/ Claude Opus 4.8 44.44/75.97(official=null), Sai 41.67/79.38이 더 위에 보인다.
  **공식(verified) 1위는 Claude Opus 5 max**.
- **타깃 게이트**: binaryAccuracy ≥ 44.33 **그리고** partialScore ≥ 77.67.

### 2.4 Minecraft — 2026-12-22 정정

- 단일 공식 리더보드는 없다. 공개 기준 뷰는 Vals AI **CUA-bench Game**의
  **TASK: MINECRAFT** 탭이다: `https://www.vals.ai/benchmarks/cua_bench?task=minecraft_nether`
  (page UPDATED 10/13/2026; 2026-12-22 브라우저 재확인).
- **#1 = 30.00%** — **Claude Opus 5.5 · Claude Opus 5 · GPT-6 Astra** 3-way tie.
  다음: Claude Fable 5.1 25.00% → GPT-5.6 Sol 20.00% → Wonder 15.00% ·
  Muse Spark 1.3 Max 15.00% · Gemini 4 Argon 15.00% → Gemini 3.8 Flash 5.00% (9 systems).
- **정정**: 2026-12-21 스냅샷의 **19.17%(GPT-6 Astra)는 CUA-bench Game OVERALL
  accuracy(6게임 평균)** 이었다 — Minecraft 탭이 아니다. 2026-12-22 computer-use
  브라우저로 TASK: MINECRAFT 탭을 읽어 타깃을 30.00%로 정정했다
  (`ledger/leaderboard_rechecks.jsonl` correction record ·
  `ledger/evidence/minecraft_leaderboard_recheck_2026-12-22.md`).
- 13단 ordered ladder: log, crafting table, wooden pickaxe, cobblestone, stone pickaxe,
  furnace, iron ore, iron ingot, kill a hostile mob, flint and steel, obsidian, portal,
  enter the Nether. “Milestones are credited in order: a later rung never pays before
  the rungs under it.”
- 참고(비교 불가): minecraftbench.com: Claude Opus 5.5(max) 네더 진입 2.0% ·
  LiveCraft: Claude Opus 5.5 stage 30.3 / 10.8 Lite.
- 우리 `MC-01..12`(`contracts/benchmark_mc_harness_v1.json`)는 **내부 하네스 계약**이며
  리더보드 제출용이 아니다. 현재 `not_claimed` / `design_only`.
- **우리 로컬 `minecraft_like` sim baseline** — `louis-vision` `sandbox-game` 크레이트
  (`official:false`): 13/13 supported rungs = **100.0%**, api_assisted, seeds 1..30 + 20261222
  (`ledger/minecraft_local_runs.jsonl`). **공식 점수 아님**; 공식 our_best는 여전히 null.
- **타깃 게이트**: CUA-bench Game TASK: MINECRAFT accuracy ≥ 30.00%.

## 3. 1위 달성 루프 게이트 규칙

1. 점수는 **official native scorer**가 같은 eval slice에서 낸 것만 인정한다
   (`official:true`, `scoring_mode:native_official`).
2. `gate_rule`: `official_score >= target_value` — 동점이면 1위, 초과면 단독 1위.
3. blocked는 0점이 아니라 **점수 없음**이다. `our_best:null` / `gap:null` /
   `state:no_official_score`.
4. Human reference(0.54 등)는 타깃이 아니라 상한 참고값이다.
5. `loop_card.gate.result = promoted`는 target 이상일 때만. 그 전에는 `pending`/`rejected`.
6. N:N 시나리오·internal_scenario(OSWorld-local) 점수는 리더보드 타깃으로 쓰지 않는다.

## 4. 순차 1위 달성 루프 (현재 상태와 다음 레버)

기록: `ledger/leaderboard_loops.jsonl` — `LB-01-mind2web2` → `LB-02-online-mind2web` →
`LB-03-osworld-v2.1` → `LB-04-minecraft`.

### 4.1 `LB-01-mind2web2` — state `no_official_score`
- blocked_by: `OPENAI_API_KEY`, gated dataset `osunlp/Mind2Web-2`.
- next_lever: **LE-13** (평가 하네스 전제: eval date 고정, W11 새니타이징, `buy_monitor` 크래시).
- candidate levers: LE-13 → LE-12 (answer scaffold·인용 강제) → LE-03/04 (천공·검색) →
  LE-05 (CNN-36 스텝 범위 술어) → LE-07/08 (증류) → LE-11 (홀드아웃·부트스트랩).
- 1위 조건: success_rate ≥ 0.305, partial ≥ 0.60, pass3 ≥ 0.454.

### 4.2 `LB-02-online-mind2web` — state `no_official_score`
- blocked_by: `OPENAI_API_KEY` (WebJudge GPT-6 Luna), gated dataset `osunlp/Online-Mind2Web`.
- next_lever: **LE-13** (scorer 등록 완료 → key/dataset 확보 → baseline).
- candidate levers: LE-13 → LE-09 (WebJudge 키프레임·보정) → LE-01 (키프레임 ROI) →
  LE-05/06 (frozen_spans·PaceScale) → LE-03 (장문 천공) → LE-07/08 → LE-11.
- 1위 조건: GPT-6 Luna judge average_sr ≥ 75.3%.

### 4.3 `LB-03-osworld-v2.1` — state `no_official_score`
- blocked_by: gated task classes `xlangai/osworld_v2_tasks`, OSWorld v2.1 VM (no-VM 결정으로 보류).
- next_lever: **LE-13** (VM/gated 해제 → baseline).
- candidate levers: LE-13 → LE-01/02 (관측·정체성) → LE-05/06 (L1/L2 채점) → LE-03 →
  LE-07/08 → LE-09/10/11/12.
- 1위 조건: binaryAccuracy ≥ 44.33% + partialScore ≥ 77.67%.

### 4.4 `LB-04-minecraft` — state `no_official_score` (local_sim_implemented)
- blocked_by: 공식 CUA-bench Game Minecraft trial + native grader 미실행,
  `MC-01..12 not_claimed` (planned owner tests 24개 없음), continual-harness 환경 어댑터(후속).
- 2026-12-22: `louis-vision` `sandbox-game` 크레이트에 `minecraft_like` 프로파일 구현.
  블록/아이템/레시피/도구 레지스트리 · 슬롯 인벤토리 · MineBlock/PlaceBlock/Craft/Smelt/Equip ·
  ordered 13단 마일스톤 상태 오라클(**13단 전부 실행형** — mob 처치·flint_and_steel·obsidian·
  3×3 흑요석 portal·enter_nether 포함) · observation/oracle 분리 ·
  명령어·게임모드 감사 이벤트 · `sandbox-runtime` `RuntimeConfig.profile` + `world_new profile=` +
  `game_action`/`game_snapshot`/`game_oracle_snapshot` · UI 프로파일 선택.
  상세 `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md`.
- **로컬 sim baseline**: 13/13 rungs = **100.0%** (api_assisted, seeds 1..30 + 20261222,
  `ledger/minecraft_local_runs.jsonl`). **official:false** — 공식 점수가 아니다.
- next_lever: **LE-01** (vision_only 트랙 / 실제 CUA-bench Game trial로 확장).
- candidate levers: LE-01 → LE-05/06 → LE-08 → LE-10/11.
- 1위 조건: CUA-bench Game TASK: MINECRAFT accuracy ≥ 30.00% (3-way tie).

## 5. 이번 턴(2026-12-21) 실제로 진행한 것

- `contracts/leaderboard_targets_v1.json` — 4 suite 1위 스냅샷.
- `src/benchloop/leaderboard.py` + CLI `benchloop leaderboard [suite] [--json] [--run]`.
- `ledger/leaderboard_loops.jsonl` — 4개 순차 1위 타깃 루프 레코드.
- `scripts/run_leaderboard_loops.py`.
- **Online-Mind2Web 공식 WebJudge scorer 등록** — repo `OSU-NLP-Group/Online-Mind2Web`
  (commit `1a8db93`, `C:\Users\HP\bench\Online-Mind2Web`)의
  `src/run.py --mode WebJudge_Online_Mind2Web_eval`을 `official_scorer_v1.json`에 등록.
  `judge_model` 기본값 `gpt-6-luna`, `env_required: [OPENAI_API_KEY]`. `.venv` 생성 후
  requirements(openai 1.68.2·backoff 2.2.1·Pillow 11.1.0) 설치, `src/run.py --help` OK.
  command는 `C:\Users\HP\bench\Online-Mind2Web\.venv\Scripts\python.exe` 사용.
  `scorer.render_scorer_command`가 `defaults`·`context` placeholder를 지원.
- procedure 재실행 `benchproc-20261221T181227`: online-mind2web blocked 이유가
  `missing OPENAI_API_KEY (WebJudge GPT-6 Luna)`로 갱신됨.

## 6. 다음 순서 (blocked 해제 → baseline → 1위)

1. `OPENAI_API_KEY` 확보 → mind2web2 dev 10 baseline (`run_eval.py`) ·
   online-mind2web WebJudge baseline (trajectories 필요).
2. gated dataset 접근(HF token) → task instruction·평가 스크립트 확보.
3. OSWorld v2.1은 VM/gated 해제 전까지 no-VM 트랙의 OSWorld-local만 진행.
4. 각 단계마다 `ledger/leaderboard_loops.jsonl`에 같은 loop_id로 재평가 결과를 append.
5. gate는 항상 `official_score >= target_value`.

## 7. 재현

```powershell
python -m benchloop leaderboard
python -m benchloop leaderboard mind2web2 --json
python -m benchloop leaderboard --run
python scripts/run_leaderboard_loops.py --show-last
```

## 8. 2026-12-22 라이브 재확인 · 난이도 보정 로컬 실행

- 라이브 1위 재확인 `lbrecheck-20261221T221543`: Mind2Web2 **QUEST-35B 0.305**
  (partial 0.60은 Tencent Youtu, pass3 0.454는 QUEST-35B) ·
  Online-Mind2Web GPT-6 Luna **MolmoWeb2 75.3** (85.0/76.6/63.3) ·
  OSWorld v2.1 **Claude Opus 5 max 44.33/77.67** · Minecraft 참고
  **GPT-6 Astra 19.17** ← **이 값은 OVERALL(6게임 평균)이었다. 2026-12-22 §9에서
  30.00%로 정정.**
- `web_search` API가 401로 실패해 라이브 확인은 `web_fetch`와 컴퓨터 유즈
  (Brave/Google 검색)로 진행했다. 기록: `ledger/leaderboard_rechecks.jsonl`.
- 데이터셋 검수 `datasetreview-20261221T221400`: Mind2Web2 dev-4 rubric
  복잡도 검수 7/7 · Online-Mind2Web 173 라벨 → 15개 semantic mismatch 제외
  reviewed 158 · OSWorld/Minecraft는 당시 로컬 task slice 없음
  (후속 로컬 시나리오는 §9 Minecraft, §10 OSWorld v2.1 참조).
  `docs/DATASET_REVIEW_2026-12-22.md`.
- 로컬 실행 `mw2local-20261221T223320`: 난이도 보정 public dev-4에서
  conversation judge로 **partial 1.0 · success 1.0 · pass3 1.0**
  (target 0.60/0.305/0.454). **로컬 subset 결과이며 공식 점수 아님** —
  `official_leaderboard:false`, `official_score:null`,
  `state:local_subset_target_met_not_official`.
  `docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md`.
- 공식 점수 상태는 바뀌지 않았다: `python -m benchloop leaderboard`의
  `our_best`는 4 suite 모두 `null`, state는 `no_official_score`.

## 9. 2026-12-22(2차) Minecraft 타깃 정정 · minecraft_like sim 구현

- `web_search` 401 → 컴퓨터 유즈 브라우저(Brave → Google → vals.ai)로
  CUA-bench Game 페이지 재확인. **TASK: MINECRAFT** 탭(9 systems):
  **Claude Opus 5.5 30.00% · Claude Opus 5 30.00% · GPT-6 Astra 30.00%** (3-way tie) →
  Claude Fable 5.1 25.00% → GPT-5.6 Sol 20.00% → Wonder/Muse Spark 1.3 Max/Gemini 4 Argon 15.00%
  → Gemini 3.8 Flash 5.00%.
- 기본 **TASK: OVERALL** 뷰의 #1 19.17%(GPT-6 Astra)는 6게임 평균이었다. 2026-12-21
  스냅샷은 이 OVERALL 값을 Minecraft 타깃으로 잘못 기록했다 → **타깃 30.00%로 정정**
  (`contracts/leaderboard_targets_v1.json` `snapshot_correction`,
  `ledger/leaderboard_rechecks.jsonl`, `ledger/evidence/minecraft_leaderboard_recheck_2026-12-22.md`).
- `louis-vision` `sandbox-game` + `sandbox-runtime`에 `minecraft_like` Sim Sandbox
  프로파일 구현·배선·테스트 완료. 로컬 baseline 13/13 rungs = **100.0%**
  (api_assisted, seeds 1..30 + 20261222; `ledger/minecraft_local_runs.jsonl`).
  **official:false, official_score:null** — 공식 CUA-bench Game 점수가 아니다.
  `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md`.
- procedure 재실행 `benchproc-20261222T085549`: minecraft outcome `local_sim_executed`,
  blocked_reason `official CUA-bench Game Minecraft trial + native grader not run`.
  `python -m benchloop leaderboard`: minecraft target=30.0, leader=Claude Opus 5.5,
  our_best=null, state=no_official_score (공식 점수는 여전히 없음).

## 10. 2026-12-22(3차) Online-Mind2Web · OSWorld v2.1 로컬 시나리오 통과

- Online-Mind2Web: 공개 Mind2Web `test.zip`의 reviewed 158개 reference action
  sequence를 로컬 web state에서 replay → **158/158 passed**
  (`omwlocal-20261222T120812`). `official:false`, `official_score:null`,
  `trajectory_mode:public_reference_replay`. 라이브 웹·WebJudge 아님.
  `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md`.
- OSWorld v2.1: 공개 showcase 8과제 + 108 task hash manifest 무결성 →
  **9/9 passed** (`osw21local-20261222T120038`). `official:false`,
  `official_score:null`. VM/gated task 아님.
  `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md`.
- procedure `benchproc-20261222T120828`: 다섯 suite 모두 로컬 실행 outcome
  (`local_subset_target_met` / `local_scenarios_executed` / `executed` /
  `local_sim_executed`). 공식 `leaderboard`의 `our_best`는 여전히 4 suite
  모두 null이다.
