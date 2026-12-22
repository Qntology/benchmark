---
doc_id: nn-benchmark-procedure-map
title: "N:N 테스트 시나리오 → 벤치마크 절차 대입 (2026-12-21)"
doc_type: runbook
status: active
authority: normative
---

# N:N 테스트 시나리오 → 벤치마크 절차 대입 (2026-12-21)

입력: `docs/NN_TEST_SCENARIOS.md` · `contracts/nn_scenario_registry_v1.json`
실행 결과: `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` · `ledger/procedure_runs.jsonl`

이 문서는 세 프로젝트의 N:N 시나리오를 **각 벤치마크 절차의 어느 단계에 대입하는지**
고정한다. 공식 점수는 항상 upstream scorer가 내고, N:N 시나리오는 절차의 게이트·전처리·
채점 불변량으로만 쓴다.

- **명시** = 설계 문서(`docs/archive/grand_designs_2026-12-21/벤치마크 종합 설계.md`, `docs/archive/grand_designs_2026-12-21/벤치마크별 루프 엔지니어링 하네스 설계.md`,
  `벤치마크별 루프 엔지니어링 태스크 워크스루.md`)가 이미 연결한 것.
- **후보** = 이번 인벤토리에서 같은 불변량을 근거로 제안한 것 (아직 실행 안 함).

## 1. 공통 절차 8단계 (loop harness)

| # | 단계 | 하네스 (2026-12-21 기준) | N:N 시나리오가 들어오는 자리 |
| ---: | :--- | :--- | :--- |
| 0 | manifest | `python -m benchloop validate`, `procedure.py` step `manifest` | suite 공식/비공식·scoring_mode |
| 1 | catalog | `python -m benchloop tasks <suite>` | task / 시나리오 id |
| 2 | capability | `contracts/task_capability_tags_v1.json` | capability tag |
| 3 | route | `python -m benchloop plan <suite> <task>` | route → project → lever 1개 |
| 4 | observe | `src/benchloop/bridge/*` (adapter) | LV-VNN, SD-NN, CNN 전처리 |
| 5 | score | `contracts/official_scorer_v1.json` | CNN-36 술어 등 L2 불변량 |
| 6 | gate | `loop_record.build_loop_card`, `loopcard.validate_loop_card` | CL-SD·CL-OVF·CN3 격리 |
| 7 | ledger | `python -m benchloop ledger verify` | `ledger/loop_cards.jsonl` 해시 체인 |

추가된 하네스 조회:

```powershell
python -m benchloop nn list      # N:N 패밀리 목록
python -m benchloop nn verify    # 원본 계약·소유 테스트와 대조
python -m benchloop procedure    # 마지막 순차 실행 기록
python -m benchloop procedure --run   # 4+1 suite 순차 실행
```

## 2. suite별 대입

### 2.1 Mind2Web 2 — official, dev 10

이번 실행 상태: **blocked** — `official_scorer_preflight`에서
`missing_env: ["OPENAI_API_KEY"]`. `run_eval.py` 파일은 존재.
정적: manifest OK · catalog 10 · capability_route 10/10.

| 절차 단계 | N:N | 프로젝트 | lever / route | 근거 | 상태 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| P2 L2 채점 predicate | **CNN-36** | premium-discount | LE-05 (설계) — **현 routing에 없음** | 종합 설계 §3.2 L2; 워크스루 §3.3 | 명시(설계) |
| P1 문맥 — 검색 스코프 | **SD-NN-05**, SD-NN-02 | logis-center | LE-04 / `MW2-RUST-01` | SD-NN-05 oracle "교차 행 거짓 양성 0건"; `layer_b_s5_nested_line_predicates_prevent_cross_row_leak` | 후보 |
| P1 문맥 — 문서 천공 | **LV-VNN-10** | louis-vision | LE-03 / `MW2-RUST-02` | LV-VNN-10 = TIPSv2·MRL·Procrustes·Q8M1 브리지 | 후보 |
| P5 증류 | **CL-SD-01..10**, **CL-OVF-01..08**, **CN3** | premium-discount | LE-07/08 / `MW2-RUST-03` | 설계 P5·P6; LV-VNN-13/14와 같은 ESS·I² | 후보 |
| P1 답변 | — | — | LE-12 (route 없음) | 워크스루 §3.4 (인용 강제) | 후보 |

### 2.2 Online-Mind2Web v2 — official, 300

이번 실행 상태: **blocked** — WebJudge scorer 등록(commit 1a8db93) 후 `missing OPENAI_API_KEY`,
dataset gated. 정적: manifest OK · catalog 300 · capability_route 300/300.

| 절차 단계 | N:N | 프로젝트 | lever / route | 근거 | 상태 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| P1 관측 — 스크린샷 비전 | **LV-VNN-01..18** | louis-vision | LE-01 / `OMW-RUST-01` | 6 surface × 5 meta domain 비전 N:N | 명시(설계) |
| P2 L2 결정론 루브릭 | **CNN-36** | premium-discount | LE-05/06 / `OMW-RUST-02` | 종합 설계 §3.2 L2 (Online-Mind2Web v2 스텝 번들) | 명시(설계) |
| P1 문맥 — 장문 천공 | **SD-NN-05** 등 SD-NN | logis-center | LE-03 / `OMW-RUST-03` | 장문 천공·스코프 | 후보 |
| P5 증류 | CL-SD · CL-OVF · CN3 | premium-discount | 설계 LE-07/08 — OMW route 없음 | 공통 증류 | 후보 |

### 2.3 OSWorld v2.1 — official, 108 (on hold)

이번 실행 상태: **blocked** — `official_on_hold_vm_required` (gated task classes + VM).
정적: manifest OK · catalog 108 · capability_route **0/108 expected_gap** (instruction gated).

| 절차 단계 | N:N | 프로젝트 | lever / route | 근거 |
| :--- | :--- | :--- | :--- | :--- |
| P1 관측 — ROI·가독성 | **LV-VNN-01..18** (특히 LV-VNN-03) | louis-vision | LE-01 / `OSW-RUST-01` | 설계 P1 관측, LV-VNN-03 field3d 가독성 |
| P2 L2 루브릭 | **CNN-36** | premium-discount | LE-05/06 / `OSW-RUST-02` | 종합 설계 §3.2 L2 |
| P1 문맥 — 문서 천공 | SD-NN | logis-center | LE-03 / `OSW-RUST-03` | 설계 P1 문맥 |
| P5 증류 | CL-SD · CL-OVF · CN3 | premium-discount | 설계 LE-07/08 | 공통 증류 |

> instruction이 gated이므로 **task-level N:N 매칭은 하지 않는다**(허위 매칭 금지).

### 2.4 OSWorld-local — unofficial `internal_scenario`, 7

이번 실행 상태: **executed** — OSWL-01 **passed** (17 checks, score 1.0).
정적: manifest OK · catalog 7 · capability_route 7/7 · scorer `available_internal`.

| 절차 | 대입 | 비고 |
| :--- | :--- | :--- |
| OSWL-01 submit/status | 결과 `oswl01-20261221T170303` passed | CUDA dev 빌드 + `editbin /STACK:33554432` + `%TEMP%` 실행 사본 |
| OSWL-02 offline queue | 결과 `oswl02-20261222T102106` passed (11 checks) | `scripts/run_osworld_local_scenario02.py` |
| OSWL-03 search ordering | 결과 `oswl03-20261222T102252` passed (21 checks) | `scripts/run_osworld_local_scenario03.py` |
| OSWL-04 login session | 결과 `oswl04-20261222T105242` passed (17 checks) | `scripts/run_osworld_local_scenario04.py` |
| OSWL-05 missing model | 결과 `oswl05-20261222T105502` passed (8 checks) | `scripts/run_osworld_local_scenario05.py` |
| OSWL-06 UI submit flow | 결과 `oswl06-20261222T110118` passed (6 checks) | `scripts/run_osworld_local_scenario06.py` |
| OSWL-07 Tauri window IPC | 결과 `oswl07-20261222T112238` passed (11 checks) | `scripts/run_osworld_local_scenario07.py` |
| 참고 N:N | CNN-43 (ballot ledger), CNN-48 (canary rollback), AC-01..06 (접근성 nav) | 공식 대입 아님 — 같은 premium-discount 앱 코드의 앱 레벨 계약 |

OSWorld-local은 공식 OSWorld가 아니므로 `official:false` / `scoring_mode:internal_scenario`다.
`ledger/loop_cards.jsonl`에 `OSWL-01-L01` (owner_layer HARNESS, lever LE-13, gate promoted)을
append했다.

### 2.5 Minecraft — official, 12, design only

이번 실행 상태: **design_only** — `benchmark_mc_harness_v1.json`의 `not_claimed: MC-01..12`,
`planned_test` 24개가 아직 없다. 정적: manifest OK · catalog 12 · capability_route 12/12.

**MC-01..12가 이 벤치마크의 N:N 시나리오 그 자체다** (premium-discount 계약
`benchmark_mc_harness_v1.json`, vision 6 + premium-discount 18 planned owners).

| track | MC | 대입 |
| :--- | :--- | :--- |
| vision | MC-01..04 | louis-vision `lv-screen`·`lv-planar` (LE-01 / `MC-RUST-01`) |
| evaluation | MC-05..08 | premium-discount `eval`·`nav`·`trial` (LE-05/06 / `MC-RUST-02`) |
| isolation_distill | MC-09..12 | premium-discount `vision-eval`·`distill` (LE-08 / `MC-RUST-03`) |

## 3. 순차 실행 결과 (2026-12-21, `benchproc-20261221T181227`)

| 순서 | suite | outcome | 근거 |
| ---: | :--- | :--- | :--- |
| 1 | mind2web2 | blocked | `missing OPENAI_API_KEY`; gated dataset |
| 2 | online-mind2web | blocked | WebJudge scorer registered; missing OPENAI_API_KEY; gated dataset |
| 3 | osworld-v2.1 | blocked | official_on_hold_vm_required (gated + VM) |
| 3 | osworld-local | executed | OSWL-01 passed (`oswl01-20261221T170303`), 1/7 |
| 4 | minecraft | design_only | MC-01..12 not_claimed (24 planned owner tests absent) |

- `nn_registry_ok: true` (8 families)
- 전체 상세는 `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md`.

## 4. 대입에서 드러난 배선 갭

1. **mind2web2에 LE-05(sds_verdict) route가 없다** — 설계 문서는 CNN-36 → LE-05로
   적지만 `project_routing_v1.json`의 mind2web2 route는 `LE-04`, `LE-03`, `LE-07/08`,
   `LE-09/13`뿐이다. Online-Mind2Web에는 `OMW-RUST-02`(LE-05/06)가 있다.
2. **N:N 레지스트리·검증기가 없었다** — 이번에 `nn_scenario_registry_v1.json` +
   `benchloop nn list|verify`를 추가했다.
3. **순차 절차 실행기가 없었다** — 이번에 `procedure.py` + `benchloop procedure --run`을
   추가했다 (blocked 이유를 남기고 점수를 만들지 않는다).
4. **CNN 미청구 44개 · MC 12개 전부 not_claimed** — 계약대로 실행하지 않는다.
5. **CN3 owner path drift 2건** — `docs/NN_TEST_SCENARIOS.md` §2.4 참조.
6. **louis-vision·logis-center adapter는 아직 planned** — official 트랙의 관측 브리지가
   없어 N:N 대입은 모두 정적(후보) 단계다.

## 5. 하지 않는 것

- N:N 시나리오 통과를 공식 벤치마크 점수로 부르지 않는다.
- blocked suite를 0점으로 기록하지 않는다 (점수 없음 / blocked).
- gated task에 capability tag를 임의로 붙이지 않는다 (`osworld-v2.1`은 `unclassified`).
- 소유 테스트가 없는 MC를 실행 청구하지 않는다.
