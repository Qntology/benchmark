---
doc_id: local-deterministic-scoring
title: L1_SPEC_AUDIT — local deterministic task scoring
doc_type: policy
status: active
authority: normative
scoring_tiers: [L1_SPEC_AUDIT]
contracts_bound: [contracts/local_deterministic_scoring_v1.json]
rust_crates_bound: []
---
# L1_SPEC_AUDIT — AI API 없이 공식 task 430개 명세 감사 (2026-12-21, 2026-12-22 개편)

> **경계**: AI API(LLM judge) 없이 만든 **L1 사양 감사**다.
> 공식 리더보드 점수가 아니며 `official_leaderboard:false`, `official_score:null`이다.
> **리더보드 1위 타깃과 대소 비교하지 않는다** (`leaderboard_comparison_allowed:false`).
> 공식 채점은 아래 1절처럼 LLM judge / gated evaluator가 필수다.

## 0. 요약

- 공식 task 430개(10 + 300 + 108 + 12)에 **deterministic 체크포인트**를 적용했다.
- `local_deterministic_score = 100 * passed_checkpoints / total_checkpoints` (0–100).
- gate: `schema_complete = (local_deterministic_score >= 100.0)`.
  **성능·리더보드 게이트가 아니다.**
- 실행 `localdet-20261221T190458` — 4 suite 전부 **100.0**, `schema_complete:true`.
  (구 기록의 `qualified:true`는 차원 불일치 게이트였으므로 폐기.)
- `ledger/local_deterministic_scores.jsonl` — `LD-01-mind2web2` … `LD-04-minecraft`.

## 1. 왜 "로컬 deterministic"인가 (공식 채점과의 차이)

공식 scorer의 핵심 판정은 **AI API(LLM/VLM judge)** 를 전제로 한다:

| suite | 공식 scorer | AI API 의존 (코드 근거) |
| :--- | :--- | :--- |
| mind2web2 | `run_eval.py` → VerificationNode | `mind2web2/eval_toolkit.py` `class Verifier` — `SIMPLE_PROMPT` 로 LLM 심판 |
| online-mind2web | `src/run.py --mode WebJudge_Online_Mind2Web_eval` | WebJudge = VLM judge (GPT-6 Luna), `score_threshold=3` |
| osworld-v2.1 | `BaseTask.evaluate()` | task evaluator (일부 LLM) + gated instruction + VM |
| minecraft | programmatic L1 | MC-01..12 not_claimed (owner test 없음) |

그래서 `OPENAI_API_KEY` 없이 공식 점수를 만드는 것은 불가능하다.
이 문서는 대신 **API 없이 계산 가능한 deterministic 체크포인트**로 채점을 개편한 결과다.

## 2. 체크포인트 설계 (`contracts/local_deterministic_scoring_v1.json`)

| suite | task당 체크포인트 | 체크포인트 총수 |
| :--- | :--- | ---: |
| mind2web2 | 4: `instruction` · `rubric_sha` · `rubric_nodes` · `leaf_criteria` | 40 |
| online-mind2web | 2: `instruction` · `instruction_length`(≥20자) | 600 |
| osworld-v2.1 | 2: `task_class` · `task_sha256` | 216 |
| minecraft | 2: `axis` · `track` | 24 |

- **mind2web2**: `rubric_sha` = 공식 dev eval script 존재 + sha256 일치(10/10),
  `rubric_nodes` = VerificationNode > 0, `leaf_criteria` = `add_leaf` > 0.
- **online-mind2web**: instruction 존재 + 비자명(≥20자) — 300/300.
- **osworld-v2.1**: task_class·sha256 존재 (instruction은 gated로 채점 불가).
- **minecraft**: axis·track 존재.

## 3. 실행 결과 — `localdet-20261221T190458`

| 순서 | suite | checkpoints | local_deterministic_score | schema_complete |
| ---: | :--- | ---: | ---: | :---: |
| 1 | mind2web2 | 40/40 | **100.0** | ✅ |
| 2 | online-mind2web | 600/600 | **100.0** | ✅ |
| 3 | osworld-v2.1 | 216/216 | **100.0** | ✅ |
| 4 | minecraft | 24/24 | **100.0** | ✅ |

- 기록: `ledger/local_deterministic_scores.jsonl` (`LD-01-mind2web2` … `LD-04-minecraft`),
  `official_leaderboard:false`, `official_score:null`,
  `leaderboard_comparison_allowed:false`.
- 각 레코드에 `per_task` (task별 passed/total) 포함.
- **주의**: 이 표의 100.0은 리더보드 1위 타깃(30.5/75.3/77.67/30.0)과
  비교하는 값이 아니다. 비교 게이트는 폐기했다.

## 4. 무엇을 채점했나 / 안 했나

- **채점함**: 공식 task 430개의 명세·루브릭 구조가 deterministic 체크포인트를 충족하는지
  (instruction 존재, rubric sha 일치, node/leaf 존재 등).
- **채점 안 함**: 답안 정확도, VerificationNode leaf 판정, WebJudge 성공 여부,
  OSWorld task 수행 결과 — 전부 LLM judge·trajectory·gated instruction·VM이 필요하다.
- 따라서 이 100.0은 **"task 명세·루브릭 체크포인트 충족률"**이지 성능 점수가 아니다.
  공식 점수(`official:true` `ledger/task_results.jsonl`)는 여전히 `null`.

## 5. 재현

```powershell
python -m benchloop det-score
python -m benchloop det-score mind2web2 --json
python -m benchloop det-score --run
python scripts/run_local_deterministic_scoring.py --show-last
```

## 6. 관련 파일

- `contracts/local_deterministic_scoring_v1.json` — 체크포인트 정의
- `src/benchloop/local_deterministic.py` — deterministic 채점기
- `ledger/local_deterministic_scores.jsonl` — 실행 기록
- `docs/OFFICIAL_TASK_LIST_COVERAGE.md` — 공식 task 430개 task-level 커버리지
- `docs/LOCAL_SCORING_DESIGN.md` — (이전) harness 전제조건 자격 채점
- `docs/SCORING_POLICY.md` — 공식 점수 정책
