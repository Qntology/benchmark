---
doc_id: official-task-list-coverage
title: "공식 task list 전수 대입 — task-level 커버리지 (2026-12-21)"
doc_type: policy
status: active
authority: normative
---

# 공식 task list 전수 대입 — task-level 커버리지 (2026-12-21)

> 이전 `docs/LOCAL_SCORING_DESIGN.md`의 `local_qualification_score`는 **harness 전제조건**
> 체크였고 공식 task 항목이 아니었다. 이 문서는 **공식 task catalog 430개를 전부 대입**해
> 항목별로 로컬 채점 가능 여부를 기록한다.
>
> **공식 점수는 아직 `null`이다.** 여기서 만든 것은 점수가 아니라 **task-level 커버리지**다.
> 이 430개에 deterministic 체크포인트 채점을 적용한 것은 `docs/LOCAL_DETERMINISTIC_SCORING.md`.

## 0. 한눈에

| suite | 공식 task | instruction | 공식 rubric | 로컬 채점 가능 | 차단 사유 |
| :--- | ---: | ---: | ---: | ---: | :--- |
| mind2web2 | 10 | 10 | **10** (rubric node 134) | 0 | `OPENAI_API_KEY` (Agent-as-a-Judge) |
| online-mind2web | 300 | 300 | 0 | 0 | trajectory 없음 · `OPENAI_API_KEY` (WebJudge) · gated dataset |
| osworld-v2.1 | 108 | **0** (gated) | 0 | 0 | instruction gated · VM 없음 |
| minecraft | 12 | 0 (axis만) | 0 | 0 | MC-01..12 not_claimed · 환경 어댑터 |
| **합계** | **430** | **310** | **10** | **0** | |

- `ledger/task_list_items.jsonl` — **430줄** 항목별 레코드
  (`suite`, `task_id`, `instruction_available`, `rubric_available`, `local_status`, `blocked_by`).
- `ledger/task_list_coverage.jsonl` — aggregate 기록 (`tasklist-20261221T184544`).
- `python -m benchloop task-list [suite] [--json] [--run]`.

## 1. 왜 이전 local qualification으로는 부족했나

이전 `local_qualification_score=100`은 manifest/catalog/capability/N:N cargo 테스트 같은
**전제조건**만 채점했다. 공식 리더보드의 metric은 task-level 결과(성공률 등)에서 나오므로,
그 점수는 **공식 task list를 대입한 것이 아니었다.** 이 문서는 430개 task를 실제로 읽어
각 항목의 instruction·rubric·차단 사유를 기록한다.

## 2. suite별 task-level 상세

### 2.1 Mind2Web 2 — dev 10 (공식 rubric 있음)

- task catalog: `suites/mind2web2/task_catalog.json` — 10 items, 각 `task_description`·`script`·`script_sha256`.
- eval script: `C:\Users\HP\bench\Mind2Web-2\eval_scripts\dev_set\<task_id>.py` —
  **10/10 존재, sha256 10/10 일치**.
- rubric 구조(정적 파싱 `evaluator.add_*` 호출): **134 nodes** —
  `add_leaf` 47 · `add_custom_node` 41 · `add_parallel` 36 · `add_sequential` 6 ·
  `add_custom_info` 2 · `add_ground_truth` 2.
- 공식 scorer는 `run_eval.py` → VerificationNode 트리 + **LLM judge**(Agent-as-a-Judge).
  로컬 채점에는 `OPENAI_API_KEY`가 필요해 **10/10 blocked_llm_judge**.

| task_id | rubric nodes | add_leaf | add_custom_node | add_parallel | add_sequential | 기타 |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| ad_patent | 19 | 7 | 5 | 6 | 1 | |
| animation_movies | 25 | 9 | 7 | 8 | 1 | |
| buy_monitor | 10 | 3 | 2 | 3 | 1 | custom_info 1 |
| find_parks | 12 | 3 | 8 | 1 | 0 | |
| llava_commit | 16 | 7 | 3 | 4 | 1 | ground_truth 1 |
| lol_sylas | 12 | 4 | 4 | 4 | 0 | |
| nyc_sport_event | 20 | 7 | 6 | 6 | 1 | |
| overleaf_template | 4 | 1 | 1 | 1 | 0 | custom_info 1 |
| spotify_artists | 11 | 4 | 4 | 2 | 1 | |
| yu_lineage | 5 | 2 | 1 | 1 | 0 | ground_truth 1 |

- `example_answers` 필드는 전 task `false` (catalog 기준). repo의 `answers/example`에
  `lol_sylas`·`overleaf_template`·`yu_lineage` 3 task의 예시 답안 3개씩이 있음(공식 점수 아님).
- **로컬 채점 설계**: 공식 rubric node(134개)를 그대로 checklist로 쓰고, leaf 판정은 공식
  evaluator의 LLM judge 호출을 그대로 써야 한다 → key 없이는 0/10 실행.

### 2.2 Online-Mind2Web v2 — 300

- task catalog: `suites/online-mind2web/task_catalog.json` — 300 items, 모두 `instruction` 있음.
- 공식 scorer: `src/run.py --mode WebJudge_Online_Mind2Web_eval` (등록 완료, GPT-6 Luna).
  WebJudge는 **trajectory(result.json) + 스크린샷**을 입력으로 받는다.
- 현재 이 호스트에는 300개 task의 trajectory가 **없다** → 300/300 `blocked_no_trajectory`.
- `instruction_available` 300/300, `rubric_available` 0/300 (WebJudge key point는 채점 시 생성).
- **다음**: trajectory 생성(브라우저 에이전트) → WebJudge 실행(`OPENAI_API_KEY`).

### 2.3 OSWorld v2.1 — 108

- task catalog: `suites/osworld/task_catalog.json` — `id`·`task_class`·`sha256`·`size`·`offline`.
- **instruction 0/108** — `xlangai/osworld_v2_tasks` gated (공개 repo에는 hash manifest만).
- offline 82 / online 26 (catalog 기준).
- instruction이 없으므로 task-level rubric도 설계할 수 없다 → 108/108 `blocked_gated_instruction`.

### 2.4 Minecraft — 12

- task catalog: `suites/minecraft/task_catalog.json` — `axis`·`track`·`meta_domain`·`owners(planned_test)`.
- `instruction_available` 0 (axis 이름만), `rubric_available` 0.
- `contracts/benchmark_mc_harness_v1.json`의 MC-01..12가 계약이지만 `not_claimed`,
  소유 planned test 24개가 아직 없다 → 12/12 `design_only_not_claimed`.

## 3. 이번에 실제로 돌린 것

| 명령 | 결과 |
| :--- | :--- |
| `python -m benchloop task-list --run` | 430 items 기록, `tasklist-20261221T184544` |
| `python -m benchloop task-list` | 위 표 |
| sha256 대조 | Mind2Web2 dev eval script 10/10 일치 |
| rubric node 파싱 | 134 nodes (10 scripts) |

`official_score`는 여전히 `null`. task-level 공식 점수는 아직 하나도 없다.

## 4. 다음 (task-level을 실제로 돌리려면)

1. **Mind2Web 2 dev 10** — `OPENAI_API_KEY` 확보 → `run_eval.py --task_id <id> --agent_name <name>`
   (답안 `answers/<agent_name>/<task_id>/answer_1.md` 필요). 지금은 rubric 134 nodes만 준비됨.
2. **Online-Mind2Web 300** — 300 trajectory 생성 → WebJudge GPT-6 Luna.
3. **OSWorld v2.1 108** — gated task instruction 확보 + VM.
4. **Minecraft 12** — MC-01..12 owner tests 구현(not_claimed 해제).

## 5. 재현

```powershell
python -m benchloop task-list
python -m benchloop task-list mind2web2 --json | Select-Object -First 40
python -m benchloop task-list --run
python scripts/run_task_list_coverage.py
```

## 6. 관련 파일

- `src/benchloop/task_list.py` — 공식 task list 로더·커버리지 계산
- `ledger/task_list_items.jsonl` — 430 items
- `ledger/task_list_coverage.jsonl` — aggregate
- `docs/LOCAL_SCORING_DESIGN.md` — 이전 전제조건 채점 (task-level 아님)
- `docs/LEADERBOARD_TARGETS.md` — 1위 타깃

