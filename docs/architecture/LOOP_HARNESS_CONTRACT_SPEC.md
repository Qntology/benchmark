---
doc_id: loop-harness-contract-spec
title: Loop harness contract specification
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L1_SPEC_AUDIT, L2_INVARIANT_GATE, L4_INTERNAL_E2E]
contracts_bound: [contracts/loop_wiring_v1.json, contracts/capability_taxonomy_v1.json, contracts/task_capability_tags_v1.json, contracts/project_routing_v1.json, contracts/loop_card.schema.json]
rust_crates_bound: [premium-discount, louis-vision, logis-center]
---

# Loop Harness Contract Specification

결과 → 역량 태그 → 프로젝트 라우팅 → 단일 엔지니어링 레버 → 동일 eval_slice 재평가 → 원장 귀속의 정준 계약 통합본. 하네스 배선, 역량 매칭, 프로젝트 교차검증을 한 문서로 병합했다.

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


---

## 부록 A — CAPABILITY_MATCHING

자연어 검색·비전·문서 전처리·로봇 시뮬레이션은 서로 다른 능력이다.
한 벤치마크에 모든 Rust 프로젝트를 억지로 붙이지 않고, **task capability tag ↔ route capability_tag**로 매칭한다.

## 1. capability taxonomy

`contracts/capability_taxonomy_v1.json`

| tag | 뜻 |
| :--- | :--- |
| `nl_search` | 자연어 질의 → 검색 스코프·랭킹·근거 선택 |
| `vision` | 스크린샷·이미지·영상·공간 이해, ROI·키프레임 |
| `doc_preprocess` | 문서 파싱·천공·긴 문맥 선택 |
| `llm_task_decomposition` | LLM 판단을 여러 단계로 분해·라우팅 (`logis-center lang_route`) |
| `sds_verdict` | SDS 판정·마찰 크레딧·route marks |
| `distill` | 합성 증류 코퍼스·학생 헤드 |
| `app_e2e` | 앱 e2e 워크플로·상태 전이 |
| `robot_simulation` | 로봇·게임 시뮬레이션 제어·환경 어댑터 |
| `harness` | 벤치마크 루프·채점·원장 |
| `official_scorer` | upstream Python 공식 채점기 |
| `unclassified` | gated 등으로 아직 분류 불가 |

## 2. 프로젝트별 능력 (요약)

| 프로젝트 | 능력 |
| :--- | :--- |
| `premium-discount` | app_e2e, nl_search, vision, sds_verdict, distill |
| `louis-vision` | nl_search, vision, doc_preprocess |
| `logis-center` | nl_search, vision, doc_preprocess, llm_task_decomposition |
| `benchloop` | harness |
| `upstream-python` | official_scorer |

**적합도 해석**

- `premium-discount` — OSWorld-local의 app-under-test; 횡단해서 SDS 판정·합성 증류를 담당.
- `logis-center` — Mind2Web 2의 자연어 검색·스코프, 문서 천공; `lang_route` 단계 분해.
- `louis-vision` — Online-Mind2Web 스크린샷 비전, 공유 `lv-core` 임베딩; 문서 전처리.
- `Minecraft` — `robot_simulation` 태그가 붙는 유일한 트랙. louis-vision의 공간 vision과
  `upstream-python` 환경 adapter 후보를 매칭.
- 모든 공식 트랙의 1차 채점은 `official_scorer`(Python)이며 Rust 프로젝트는 점수를 대체하지 않는다.

## 3. task capability tag 결과

`contracts/task_capability_tags_v1.json` (suite default + override)

| suite | 기본 tag | 특이사항 |
| :--- | :--- | :--- |
| mind2web2 (10) | nl_search, doc_preprocess | 전 task |
| online-mind2web (300) | vision | 전 task (라이브 웹 스크린샷) |
| osworld-v2.1 (108) | unclassified | instruction gated → 분류 불가 |
| osworld-local (7) | app_e2e | `OSWL-03`은 nl_search 추가 |
| minecraft (12) | robot_simulation | track별 vision(4)·sds_verdict(4)·distill(4) 추가 |

## 4. 검증 결과

```powershell
python scripts/validate_capability_routes.py
```

```
mind2web2        route_coverage=10/10
online-mind2web  route_coverage=300/300
osworld-v2.1     route_coverage=0/108   (instructions gated — expected gap)
osworld-local    route_coverage=7/7
minecraft        route_coverage=12/12
capability route validation: OK (static desk-check)
```

검증 내용:

- 모든 route.capability_tags와 task tag가 taxonomy에 존재.
- non-gated suite의 모든 task에 최소 1개의 route가 매칭됨.
- task tag 파일의 task_ids와 실제 task catalog가 일치.
- OSWorld v2.1 108개는 gated이므로 unclassified 그대로 (허위 매칭하지 않음).

## 5. 조회

```powershell
python -m benchloop match mind2web2 --task ad_patent
python -m benchloop match osworld-local --limit 3
python -m benchloop plan mind2web2 ad_patent
```

`match`는 task tag와 route 매칭을, `plan`은 loop 후보(route·lever·owner_layer)를 JSON으로 보여준다.


---

## 부록 B — PROJECT_BENCHMARK_CROSSCHECK

`contracts/project_routing_v1.json`·`contracts/task_capability_tags_v1.json`·
`contracts/capability_taxonomy_v1.json`을 교차 검증한 결과.

## 1. 교차 매트릭스

● = 주 담당, ○ = 조건부·보조, – = 해당 없음/미배선

| suite | premium-discount | louis-vision | logis-center | 공식 Python |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | ○ 합성 증류 LE-07/08 (`MW2-RUST-03`) | ○ 문서 천공 LE-03 (`MW2-RUST-02`) | ● 검색·스코프 LE-04 (`MW2-RUST-01`) | `run_eval.py` (`MW2-PY-01`) |
| Online-Mind2Web v2 | ○ SDS 판정 LE-05/06 (`OMW-RUST-02`) | ● 스크린샷 비전 LE-01 (`OMW-RUST-01`) | ○ 장문 천공 LE-03 (`OMW-RUST-03`) | WebJudge (`OMW-PY-01`) |
| OSWorld v2.1 | ○ SDS 판정 (`OSW-RUST-02`) | ○ vision ROI (`OSW-RUST-01`) | ○ 문서 천공 (`OSW-RUST-03`) | Task.evaluate (`OSW-PY-01`, gated) |
| OSWorld-local | ● app under test (`OSWL-RUST-01`) | ○ 공유 lv-core 임베딩 (`OSWL-RUST-02`) | – | 내부 채점 (`OSWL-PY-01`) |
| Minecraft | ○ SDS·증류 (`MC-RUST-02/03`) | ○ 공간 vision (`MC-RUST-01`) | – | 환경 adapter (`MC-PY-01`, design only) |

- logis-center는 **OSWorld-local·Minecraft에 배선하지 않았다** (다른 앱/도메인이라 억지 매칭하지 않음).
- OSWorld-local·Minecraft에 없는 것은 결함이 아니라 의도된 "해당 없음"이다.

## 2. route 수 (참고용, task coverage 아님)

| suite | premium-discount | louis-vision | logis-center |
| :--- | ---: | ---: | ---: |
| mind2web2 | 1 | 1 | 1 |
| online-mind2web | 1 | 1 | 1 |
| osworld-v2.1 | 1 | 1 | 1 |
| osworld-local | 1 | 1 | 0 |
| minecraft | 2 | 1 | 0 |

## 3. task-level Rust-route coverage

`python scripts/validate_project_benchmark_matrix.py` 결과:

```
mind2web2        rust_route_coverage=10/10
online-mind2web  rust_route_coverage=300/300
osworld-v2.1     rust_route_coverage=0/108   ← gated instruction 없음
osworld-local    rust_route_coverage=7/7
minecraft        rust_route_coverage=12/12
project benchmark matrix: OK
```

추가로 `python scripts/validate_capability_routes.py`로
task capability tag ↔ route capability_tags 매칭도 확인한다.

## 4. 교차 체크에서 확인된 경계

- 모든 non-gated task에 최소 1개의 Rust route가 있다.
- 모든 Rust 프로젝트가 최소 1개 suite에 route를 가진다.
- `osworld-v2.1`은 instruction이 gated라 capability tag를 `unclassified`로 두고
  **허위 매칭하지 않는다**.
- `robot_simulation` 태그(Minecraft)는 upstream-python 환경 adapter route에만 붙는다.
  louis-vision은 `vision`, premium-discount는 `sds_verdict`/`distill` route로 맡는다.

## 5. 참고 문서

- [LOUIS_VISION_BENCHMARK_INTEGRATION.md](PYTHON_RUST_BRIDGE_SPEC.md)
- [LOGIS_CENTER_BENCHMARK_INTEGRATION.md](PYTHON_RUST_BRIDGE_SPEC.md)
- [CAPABILITY_MATCHING.md](LOOP_HARNESS_CONTRACT_SPEC.md)
- [HARNESS_LOOP_WIRING.md](LOOP_HARNESS_CONTRACT_SPEC.md)
