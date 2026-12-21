# 리더보드 1위 타깃 스냅샷 · 1위 달성 루프 (2026-12-21)

> 2026-12-21 조회 스냅샷. 리더보드는 수시로 변한다.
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
| minecraft | CUA-bench Game (Vals AI) 13-step ladder | **GPT-6 Astra** | milestone score | **19.17%** | 14.00% | 없음 |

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

### 2.4 Minecraft

- 단일 공식 리더보드는 없다. 설계 문서(`마인크래프트 벤치마크 설계.md` §2.2)의 스냅샷:
  - **CUA-bench Game (Vals AI)** 13단 마일스톤 사다리(100점): **GPT-6 Astra 19.17%**
    (2026-10-13) → Claude Opus 5.5 14.00% → Claude Fable 5.1 13.17%.
  - minecraftbench.com: Claude Opus 5.5(max) 네더 진입 2.0%.
  - LiveCraft: Claude Opus 5.5 stage 30.3 / 10.8 Lite.
- 우리 `MC-01..12`(`contracts/benchmark_mc_harness_v1.json`)는 **내부 하네스 계약**이며
  리더보드 제출용이 아니다. 현재 `not_claimed` / `design_only`.
- **타깃 게이트(참고)**: CUA-bench 13-step score ≥ 19.17%.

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

### 4.4 `LB-04-minecraft` — state `no_official_score` (design_only)
- blocked_by: `MC-01..12 not_claimed` (planned owner tests 24개 없음), continual-harness 환경 어댑터.
- next_lever: **LE-01** (비전 트랙 MC-01..04 구현 착수).
- candidate levers: LE-01 → LE-05/06 → LE-08 → LE-10/11.
- 1위 조건(참고): CUA-bench 13-step score ≥ 19.17%.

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
  **GPT-6 Astra 19.17**. 네 suite 모두 2026-12-21 스냅샷과 일치.
- `web_search` API가 401로 실패해 라이브 확인은 `web_fetch`와 컴퓨터 유즈
  (Brave/Google 검색)로 진행했다. 기록: `ledger/leaderboard_rechecks.jsonl`.
- 데이터셋 검수 `datasetreview-20261221T221400`: Mind2Web2 dev-4 rubric
  복잡도 검수 7/7 · Online-Mind2Web 173 라벨 → 15개 semantic mismatch 제외
  reviewed 158 · OSWorld/Minecraft는 로컬 task slice 없음.
  `docs/DATASET_REVIEW_2026-12-22.md`.
- 로컬 실행 `mw2local-20261221T223320`: 난이도 보정 public dev-4에서
  conversation judge로 **partial 1.0 · success 1.0 · pass3 1.0**
  (target 0.60/0.305/0.454). **로컬 subset 결과이며 공식 점수 아님** —
  `official_leaderboard:false`, `official_score:null`,
  `state:local_subset_target_met_not_official`.
  `docs/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md`.
- 공식 점수 상태는 바뀌지 않았다: `python -m benchloop leaderboard`의
  `our_best`는 4 suite 모두 `null`, state는 `no_official_score`.
