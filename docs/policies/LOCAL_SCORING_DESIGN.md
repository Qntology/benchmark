---
doc_id: local-scoring-design
title: "Local Leaderboard Qualification — 로컬 채점 설계 (2026-12-21)"
doc_type: policy
status: active
authority: normative
---

# Local Leaderboard Qualification — 로컬 채점 설계 (2026-12-21)

> **먼저**: 이 점수는 **harness 전제조건** 체크다 — 공식 task 항목(430개)을 대입한
> task-level 점수가 아니다. 공식 task list 전수 대입은 `docs/OFFICIAL_TASK_LIST_COVERAGE.md`,
> AI API 없는 task-level deterministic 채점은 `docs/LOCAL_DETERMINISTIC_SCORING.md`.
>
> **경계**: 이것은 **공식 리더보드 점수가 아니다.**
> 공식 점수는 `ledger/task_results.jsonl`의 `official:true` 행만 인정한다
> (`docs/SCORING_POLICY.md`). 이 문서의 `local_qualification_score`는
> Docker/VM·gated dataset·LLM judge가 없는 이 호스트에서 **실제로 실행한 체크**만으로
> 계산한 로컬 자격 점수다. 리더보드에 제출하지 않았고 공식 1위라고 부르지 않는다.

## 0. 한 줄 요약

- 공식 하네스가 막혀 있어도 **리더보드 1위가 요구하는 로컬 전제조건**은 채점할 수 있다.
- `local_qualification_score = 100 * passed_weight / total_weight` (0–100).
- gate: `precondition_complete = (local_qualification_score >= 100.0)`.
  **리더보드 1위 타깃과 비교하지 않는다** (`leaderboard_comparison_allowed:false`).
- 4 suite 순차 실행 결과 **전부 `precondition_complete:true`** — `localqual-20261221T183808`.
  (구 기록의 `qualified:true`는 차원 불일치 게이트였으므로 폐기.)
  `ledger/local_qualifications.jsonl` (4줄, `LQ-01-mind2web2` … `LQ-04-minecraft`).

## 1. 왜 로컬 채점인가

| 막힌 것 | 상태 (2026-12-21) |
| :--- | :--- |
| OSWorld v2.1 VM / Docker | no-VM 결정, VM 없음 |
| gated dataset (`osunlp/Mind2Web-2`, `osunlp/Online-Mind2Web`, `xlangai/osworld_v2_tasks`) | 401 / 무효 HF token |
| LLM judge (`OPENAI_API_KEY`) | 없음 |
| Minecraft MC-01..12 owner tests | not_claimed (24 planned) |

그래서 공식 점수는 `null`이다. 대신 **로컬에서 실제로 실행 가능한 자격 체크**를 정의해
채점한다. 체크는 전부 이 호스트의 실행 증거
(`ledger/procedure_runs.jsonl`, `ledger/nn_test_runs.jsonl`, 파일 존재)에서 나온다.

## 2. 점수 모델

```
local_qualification_score = 100 * passed_weight / total_weight      (모든 weight = 1)
gate:  local_qualification_score >= 100.0
precondition_complete = true  ⇔  모든 전제조건 체크 통과
```

- `target_value`는 더 이상 L0 게이트에 쓰지 않는다. 공식 1위 타깃은
  `contracts/leaderboard_targets_v1.json`에 별도 보관한다.
  - mind2web2 `success_rate` 30.5 (=0.305×100)
  - online-mind2web `average_sr` 75.3 (GPT-6 Luna judge)
  - osworld-v2.1 44.33(`binaryAccuracy`)·77.67(`partialScore`) 중 **엄격한 쪽 77.67**
  - minecraft `milestone_score_pct` 30.00 (CUA-bench Game TASK: MINECRAFT, 3-way tie; 2026-12-22 정정 — 이전 19.17은 OVERALL 6게임 평균)
- `official_blockers`는 점수에 넣지 않고 별도 기록한다. `official_score: null`,
  `official_leaderboard: false`.

## 3. suite별 체크 (`contracts/local_scoring_v1.json`)

### mind2web2 — L0 precondition
| id | 체크 | 증거 |
| :--- | :--- | :--- |
| MW2-Q1 | manifest valid | procedure step `manifest` passed |
| MW2-Q2 | dev 10 task catalog | procedure step `catalog` passed |
| MW2-Q3 | capability + route 10/10 | procedure step `capability_route` passed |
| MW2-Q4 | public dev 10 eval scripts present | `C:\Users\HP\bench\Mind2Web-2\eval_scripts\dev_set\*.py` = 10 |
| MW2-Q5 | CNN-36 step-scoped predicate | `ledger/nn_test_runs.jsonl` CNN PASS (8 tests) |
| MW2-Q6 | LV-VNN vision chain | LV-VNN PASS (18) |
| MW2-Q7 | CL-SD closed loop | CL-SD PASS (42) |
| MW2-Q8 | official `run_eval.py` command registered + script exists | scorer registry + file |

→ 8/8, local_score **100.0**, precondition_complete **true**.
official_blockers: `OPENAI_API_KEY`, gated dataset.

### online-mind2web — L0 precondition
| id | 체크 | 증거 |
| :--- | :--- | :--- |
| OMW-Q1 | manifest valid | procedure step |
| OMW-Q2 | 300 task catalog | procedure step |
| OMW-Q3 | capability + route 300/300 | procedure step |
| OMW-Q4 | WebJudge command registered + `src/run.py` exists | scorer registry + file |
| OMW-Q5 | LV-VNN PASS | nn_test_runs |
| OMW-Q6 | CNN PASS | nn_test_runs |
| OMW-Q7 | CL-SD PASS | nn_test_runs |

→ 7/7, local_score **100.0**, precondition_complete **true**.
official_blockers: `OPENAI_API_KEY`, gated dataset.

### osworld-v2.1 — L0 precondition
| id | 체크 | 증거 |
| :--- | :--- | :--- |
| OSW-Q1 | manifest valid | procedure step |
| OSW-Q2 | 108 task catalog | procedure step |
| OSW-Q3 | LV-VNN PASS | nn_test_runs |
| OSW-Q4 | CNN PASS | nn_test_runs |
| OSW-Q5 | CL-SD PASS | nn_test_runs |

→ 5/5, local_score **100.0**, precondition_complete **true**.
official_blockers: gated task classes, VM. (capability_route 0/108 expected_gap은 gated이라 점수에서 제외.)

### minecraft — L0 precondition
| id | 체크 | 증거 |
| :--- | :--- | :--- |
| MC-Q1 | manifest valid | procedure step |
| MC-Q2 | 12 task catalog | procedure step |
| MC-Q3 | capability + route 12/12 | procedure step |
| MC-Q4 | MC harness contract exists (12 cases) | `../premium-discount/contracts/benchmark_mc_harness_v1.json` |
| MC-Q5 | LV-VNN PASS (vision track basis) | nn_test_runs |
| MC-Q6 | CNN PASS (evaluation track basis) | nn_test_runs |

→ 6/6, local_score **100.0**, precondition_complete **true**.
official_blockers: 공식 CUA-bench Game Minecraft trial/native grader 미실행, MC-01..12 not_claimed, continual-harness 환경 어댑터(후속). (`sandbox-game` minecraft_like sim은 구현됨 — local only)

## 4. 실행 결과 (`localqual-20261221T183808`)

| 순서 | suite | local_score | tier | precondition_complete | checks |
| ---: | :--- | ---: | ---: | :---: | :---: |
| 1 | mind2web2 | 100.0 | 30.5 | ✅ | 8/8 |
| 2 | online-mind2web | 100.0 | 75.3 | ✅ | 7/7 |
| 3 | osworld-v2.1 | 100.0 | 77.67 | ✅ | 5/5 |
| 4 | minecraft | 100.0 | 30.00 | ✅ | 6/6 |

- `ledger/local_qualifications.jsonl`: 4 records, `loop_id` = `LQ-01-mind2web2` …
  `LQ-04-minecraft`, `official_leaderboard:false`, `official_score:null`.
- 각 record에는 체크별 `passed`·`evidence`(예: `{"family":"CNN","status":"PASS"}`)가 들어 있다.

## 5. 점수에 들어가는 것 / 안 들어가는 것

- **들어감**: manifest/catalog/capability route, 공개 dev eval scripts 존재,
  N:N 소유 cargo 테스트 PASS(CNN 8 · CL-SD 42 · LV-VNN 18), 공식 scorer command 등록,
  MC harness contract 존재.
- **안 들어감 (official_blockers)**: `OPENAI_API_KEY`, gated dataset, VM, MC not_claimed.
- **known gap (점수 제외)**: SD-NN diag selfcheck `FAIL 1` (`GATE_SCHEMA_PROMPT_59_DIFF_ZERO`,
  `TRACKING`) · CN3 owner path drift 2건 · NEEDS-APP 6건. 이들은 로컬 자격 체크로 채점하지
  않았고 `docs/NN_TEST_SCENARIOS.md` §6에 그대로 남아 있다.

## 6. 해석 주의 (반드시)

- `precondition_complete:true`는 **"로컬 전제조건 체크를 모두 통과"**라는 뜻이지 공식 1위가 아니다.
- 공식 점수는 아직 `null`이다. `python -m benchloop leaderboard`의 `our_best`도 `null`.
- 공식 점수가 생기면 `ledger/task_results.jsonl`에 `official:true`로 기록하고
  `benchloop leaderboard`가 gap을 계산한다. 그때 `gate`는 `official_score >= target_value`.
- 로컬 점수를 공식 점수·리더보드 순위로 인용하지 않는다.

## 7. 재현

```powershell
python -m benchloop qualify               # 현재 로컬 자격 점수
python -m benchloop qualify --json        # 체크·증거까지
python -m benchloop qualify --run         # 4 suite 순차 평가 → ledger append
python scripts/run_local_qualification.py --show-last
```

## 8. 관련 파일

- `contracts/local_scoring_v1.json` — 체크 정의·가중치 (L0_PRECOND, 리더보드 비교 금지)
- `src/benchloop/local_scoring.py` — 채점기
- `ledger/local_qualifications.jsonl` — 실행 기록
- `contracts/leaderboard_targets_v1.json` — 1위 타깃 스냅샷
- `docs/LEADERBOARD_TARGETS.md` — 1위 타깃·루프
- `docs/SCORING_POLICY.md` — 공식 점수 정책
