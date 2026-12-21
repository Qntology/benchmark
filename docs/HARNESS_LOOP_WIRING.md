# 하네스 루프 배선 — 벤치마크 결과 → 원래 Rust 프로젝트 성능 개선 (2026-12-21)

## 1. 선순환 흐름

```
benchmark task (suite, task_id)
   │  task_capability_tags_v1
   ▼
capability tag ──► route (project, capability_tags) ──► lever (LE-xx, owner_layer)
   │                                                          │
   │                                                          ▼
   │                                             Rust 프로젝트 변경
   │                                             (premium-discount / louis-vision / logis-center)
   ▼                                                          │
per-task result ◄──── same eval_slice 재실행 ◄───────────────┘
   │
   ├─ 공식 scorer(Python) 점수 비교 (primary)
   ├─ gate: promoted / rejected / rolled_back
   └─ loop_card → ledger (hash chain) → 다음 loop
```

핵심은 **결과가 문서로 끝나지 않고 Rust 프로젝트 변경의 근거로 되돌아가는 것**이다.

## 2. owner_layer → 책임 프로젝트

`contracts/loop_wiring_v1.json`

| owner_layer | 담당 | 예시 |
| :--- | :--- | :--- |
| OBS | louis-vision, logis-center | 스크린샷 ROI·키프레임, 문서 천공, 검색 스코프 |
| SCORE | premium-discount | SDS 판정·route marks |
| ACT | premium-discount, benchloop | app under test, 시나리오 러너 |
| DISTILL | premium-discount | 합성 증류 코퍼스·학생 헤드 |
| HARNESS | benchloop | task catalog, 라우팅, loop card, ledger |

## 3. 한 loop의 절차

1. **관측** — suite task 실행 결과(per-task)를 저장한다.
2. **귀인** — 실패 신호를 capability tag와 `owner_layer`에 연결한다.
3. **route 조회** — `python -m benchloop plan <suite> <task_id>`.
4. **lever 1개 선택** — route의 `lever_ids` 중 하나만 고른다.
5. **Rust 프로젝트 변경** — `changed_component`에 실제 파일·모듈을 적는다.
6. **재평가** — 같은 eval_slice(같은 task_id 집합)를 다시 돌린다.
7. **gate** — 공식 scorer 지표가 개선되고 guardrail을 통과하면 `promoted`.
8. **loop_card → ledger** — `ledger/loop_cards.jsonl` 해시 체인에 append.
9. `promoted`일 때만 Rust 프로젝트 변경을 유지한다. `rejected`/`rolled_back`이면 되돌린다.

## 4. loop_card 필드 ↔ 실제 코드

`contracts/loop_card.schema.json` / `src/benchloop/loopcard.py`

| 필드 | 이 루프에서의 값 |
| :--- | :--- |
| `suite`, `eval_slice` | 예: `mind2web2`, `{"task_id": "ad_patent"}` |
| `capability` (tag) | `task_capability_tags_v1.json` |
| `lever_ids` | route의 `lever_ids` 중 1개 |
| `owner_layer` | route의 `owner_layer` |
| `changed_component` | Rust 프로젝트의 실제 모듈/파일 |
| `primary_metric` | 공식 scorer 지표명 (osworld-local은 internal_scenario) |
| `gate.result` | `pending` → `promoted` / `rejected` / `rolled_back` |
| `ledger_prev`, `ledger_hash` | `benchloop ledger append`가 자동 계산 |

## 5. 현재 연결된 것

- task → capability tag → route: `benchloop match` / `benchloop plan`
- suite × lever → project: `contracts/project_routing_v1.json`, `benchloop routes`
- project capability/route 검증: `scripts/validate_capability_routes.py`
- loop card 검증·해시 체인: `src/benchloop/ledger.py`, `loopcard.py`
- adapter 경계: `contracts/adapters/*.json`, `src/benchloop/bridge/`
- **N:N 레지스트리**: `contracts/nn_scenario_registry_v1.json`, `src/benchloop/nn_scenarios.py`,
  `python -m benchloop nn list|verify` (3개 프로젝트 N:N 8 family)
- **순차 절차 실행**: `src/benchloop/procedure.py`, `python -m benchloop procedure --run`
  → `ledger/procedure_runs.jsonl` (blocked 이유를 남기고 점수를 만들지 않음)
- 첫 promoted 카드: `OSWL-01-L01` (osworld-local, HARNESS, LE-13) → `ledger/loop_cards.jsonl`
- **리더보드 1위 타깃**: `contracts/leaderboard_targets_v1.json`, `python -m benchloop leaderboard`,
  `ledger/leaderboard_loops.jsonl` — `docs/LEADERBOARD_TARGETS.md`
- **로컬 리더보드 자격 채점(공식 아님)**: `contracts/local_scoring_v1.json`,
  `python -m benchloop qualify`, `ledger/local_qualifications.jsonl` — `docs/LOCAL_SCORING_DESIGN.md`

## 6. 아직 연결해야 할 것 (다음 개발)

1. **per-task result 저장 포맷**: suite runner가 `result` JSON을 남기고,
   `plan`으로 만든 route/lever를 결과에 붙인다.
2. **공식 scorer subprocess**: Mind2Web 2 `run_eval.py`·WebJudge를 호출하고
   per-task official score를 읽어 gate에 전달.
3. **Rust 프로젝트 변경 기록**: `changed_component`와 재평가 결과를 loop card에 채운다.
4. **project ledger**: promoted loop를 각 Rust 프로젝트의 변경 이력과 연결.
5. 실제 adapter binary: logis-center / louis-vision (현재 Python 클라이언트만 구현).

## 7. 첫 loop 후보 (실행 전)

| suite | task | lever | project | 상태 |
| :--- | :--- | :--- | :--- | :--- |
| mind2web2 | `ad_patent` | LE-04 검색 스코프 | logis-center | adapter 필요 |
| mind2web2 | `ad_patent` | LE-03 문서 천공 | louis-vision | adapter 필요 |
| online-mind2web | `b7258ee0…` | LE-01 비전 ROI | louis-vision | adapter 필요 |
| osworld-local | OSWL-01 | LE-12 스캐폴드 | premium-discount | app storage 오류로 blocked |
| minecraft | MC-01 | LE-01 vision | louis-vision | design only |
