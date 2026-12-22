---
doc_id: archive-procedure-run-2026-12-21
title: 벤치마크 순차 절차 실행 기록 — 2026-12-21
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# 벤치마크 순차 절차 실행 기록 — 2026-12-21

실행 순서: **1) Mind2Web 2 → 2) Online-Mind2Web v2 → 3) OSWorld v2.1 (official, on hold)
→ OSWorld-local (unofficial) → 4) Minecraft**.

기록: `ledger/procedure_runs.jsonl` — `benchproc-20261221T170656`(첫 실행) ·
`benchproc-20261221T171403`(manifest status 갱신 후) · `benchproc-20261221T181227`
(Online-Mind2Web WebJudge scorer 등록 후, 최신).
절차 정의: `src/benchloop/procedure.py` (`PROCEDURE_ORDER`).
대입표: `docs/NN_BENCHMARK_PROCEDURE_MAP.md`.

## 1. 한눈에

| 순서 | suite | official | outcome | 이번에 확인한 것 |
| ---: | :--- | :---: | :--- | :--- |
| 1 | mind2web2 | ✅ | **blocked** | manifest·catalog 10·capability_route 10/10·`run_eval.py` 존재. `OPENAI_API_KEY` 없음 |
| 2 | online-mind2web | ✅ | **blocked** | catalog 300·capability_route 300/300. WebJudge scorer 등록(commit 1a8db93), `OPENAI_API_KEY` 없음 |
| 3 | osworld-v2.1 | ✅ | **blocked** | `official_on_hold_vm_required`; capability_route 0/108 expected_gap (gated) |
| 3 | osworld-local | ❌ | **executed** | **OSWL-01 passed** (17 checks, score 1.0) — CUDA dev 빌드 + 스택 예약 |
| 4 | minecraft | ✅ | **design_only** | MC-01..12 `not_claimed`; planned owner tests 24개 |

`nn_registry_ok: true` — N:N 레지스트리 8 families.
공식 점수는 하나도 만들지 않았다(공식 scorer 미실행). blocked는 0점이 아니라 **점수 없음**이다.

## 2. N:N 레지스트리 검증

```
$ python -m benchloop nn verify
CNN     premium-discount claimed=4/48  owner_tests=8/8 planned=0 missing=0
CL-SD   premium-discount claimed=10/10  owner_tests=44/44 planned=0 missing=0
CL-OVF  premium-discount claimed=8/8   owner_tests=8/8 planned=0 missing=0
CN3     premium-discount claimed=16/16  owner_tests=14/16 planned=0 missing=2
AC      premium-discount claimed=6/6   owner_tests=6/6 planned=0 missing=0
MC      premium-discount claimed=0/12  owner_tests=0/24 planned=24 missing=0
LV-VNN  louis-vision     claimed=18/18  owner_tests=18/18 planned=0 missing=0
SD-NN   logis-center     claimed=12/12  owner_tests=19/19 planned=0 missing=0
WARN  CN3: owner test missing in source: CN3-TEAM-05:symmetric_gdn_contracts_over_no_write_horizon
WARN  CN3: owner test missing in source: CN3-TEAM-07:coach_compiler_enforces_team_gate_and_revocation
nn registry ok (8 families)
```

WARN 2건은 알려진 owner path drift다(테스트는 다른 파일에 존재, `docs/NN_TEST_SCENARIOS.md` §2.4).

추가 실행: `check_course_nn_guard_v1.py --run-cargo` → `cargo_tests_executed: 8`, status PASS
(CNN-36/43/44/48 소유 테스트 8개 전부 passed).
`check_closed_loop_contracts.py --run-cargo` → `cargo_tests_executed: 42`, status PASS.
`check_team_distill_contracts_v3.py --run-cargo` → `cargo_executed: true`, status PASS
(CN3 16 + CL-OVF 8). `check_vision_nn_distill_v1.py --pd-root .. --run-tests` →
`[PASS] Tier 0 air-gap + all 18 owning Rust & Python closed-loop tests passed.`
나머지 N:N 계약(AC 등)의 cargo 실행은 하지 않았다. 기록: `ledger/nn_test_runs.jsonl`.

## 3. OSWorld-local OSWL-01 — 실행 상세

### 3.1 CUDA dev 빌드

이전 턴에서 `ledger/build_premium_discount_app_cuda_dev.log`가 중간에 끊겨
`premium-discount/target`이 비어 있었다. 같은 명령으로 재개했다.

- 명령: `scripts/_env_cuda.bat` → `cd apps` → `PD_DEVICE=cuda` →
  `cargo build -p premium-discount-app --bin premium-discount-app --features cuda`
- 결과: `Finished dev profile [unoptimized] target(s) in 10m 30s`
- 산출물: `premium-discount/target/debug/premium-discount-app.exe`
  (325,596,672 B, 2026-12-21 17:00)
- 빌드 중 `zstd-sys`의 `lib.exe`가 Temp 파일을 못 연 `LNK1104`가 두 번 났다.
  원인은 workspace의 Low Mandatory Level → 자식 프로세스가 low integrity →
  일반 Temp에 못 씀. **low integrity로 표시한 전용 TEMP**(`_benchmark/_tmp/buildtmp`,
  `icacls /setintegritylevel (OI)(CI)L`)를 쓰자 통과했다. (workspace ACL은 건드리지 않음.)

### 3.2 첫 실행 → 스택 오버플로

- `python scripts/run_osworld_local_scenario01.py --device cuda --timeout 600`
- `run_id=oswl01-20261221T170145` → `status=error`, `score=0.0`
- `app_status_ready` OK → `cmd_submit_evaluation`에서
  `BridgeClosed("... thread 'main' has overflowed its stack")`
- 런북에 적힌 대로 `editbin.exe /STACK:33554432` 적용(2026-12-21 17:02:40).

### 3.3 재실행 → 통과

- `run_id=oswl01-20261221T170303` → **status=passed, score=1.0, checks 17/17**
- `server_saves=3`, `vector_lens=[768]`, `norms=[1.0,1.0,1.0]`,
  `bcc_preserved=true`, `profane_not_sent=true`, `profane_blocked` OK
- 결과 기록: `ledger/task_results.jsonl` (2줄: error 1 + passed 1)

### 3.4 loop card

`ledger/loop_cards.jsonl`에 `OSWL-01-L01` append, `ledger verify` OK.

| 필드 | 값 |
| :--- | :--- |
| suite | `osworld-local` |
| validation_track | `D` |
| owner_layer | `HARNESS` |
| situation_topology | `osworld_local_submit_stack_overflow_and_low_integrity_storage` |
| lever_ids | `["LE-13"]` |
| changed_component | `src/benchloop/bridge/premium_discount.py::make_runnable_copy; premium-discount-app.exe stack reserve (editbin /STACK:33554432)` |
| eval_slice | `{"task_id":"OSWL-01","run_id":"oswl01-20261221T170303"}` |
| primary_metric | `internal_scenario_pass` |
| scoring_mode | `internal_scenario` |
| gate.result | `promoted` (score 1.0, checks 17/17, official false) |
| ledger_prev | `GENESIS` |
| ledger_hash | `905d02549a96679735d37d3d9bca09c84bed0c744cd7f126056d545302d1c115` |

## 4. procedure run record에서 발췌

`ledger/procedure_runs.jsonl` 마지막 줄 = `benchproc-20261221T181227` (Online-Mind2Web scorer 등록 후).

- mind2web2: `official_scorer_preflight` blocked —
  `script=C:\Users\HP\bench\Mind2Web-2\run_eval.py` exists, `missing_env=["OPENAI_API_KEY"]`
- online-mind2web: `official_scorer_preflight` blocked —
  `script=C:\Users\HP\bench\Online-Mind2Web\src\run.py` exists,
  `missing_env=["OPENAI_API_KEY"]`, `judge_model="gpt-6-luna"`
- osworld-v2.1: `official_task_runtime` blocked — official_on_hold_vm_required
- osworld-local: `internal_scenario_results` passed —
  `passed=["OSWL-01"]`, `latest_run={"OSWL-01":"oswl01-20261221T170303"}`,
  scenarios 7 (1 passed / 6 pending)
- minecraft: `mc_harness_contract` design_only — `not_claimed=MC-01..MC-12`,
  planned_owner_tests 24

## 5. 이번에 추가/변경한 하네스

| 파일 | 내용 |
| :--- | :--- |
| `contracts/nn_scenario_registry_v1.json` | 3개 프로젝트 N:N 8 family 스냅샷 (claimed/not_claimed·owner test) |
| `src/benchloop/nn_scenarios.py` | 레지스트리 로더·원본 대조 검증 (`verify_registry`) |
| `src/benchloop/procedure.py` | suite별 절차 precondition 순차 실행기 (`run_all_procedures`) |
| `scripts/build_nn_scenario_registry.py` | 레지스트리 재생성 |
| `scripts/run_benchmark_procedures.py` | 순차 절차 실행 CLI |
| `src/benchloop/cli.py` | `nn list`, `nn verify`, `procedure [--run]` |
| `tests/test_benchloop.py` | N:N·procedure 테스트 추가 |
| `docs/NN_TEST_SCENARIOS.md` | N:N 시나리오 인벤토리 |
| `docs/NN_BENCHMARK_PROCEDURE_MAP.md` | suite별 절차 대입표 |
| `ledger/procedure_runs.jsonl` | 순차 실행 기록 |
| `ledger/task_results.jsonl` | OSWL-01 error + passed |
| `ledger/loop_cards.jsonl` | `OSWL-01-L01` |

## 6. 남은 것 (blocked 그대로)

1. mind2web2 — `OPENAI_API_KEY` + gated dataset. dev 10은 정적 검증만.
2. online-mind2web — WebJudge GPT-6 Luna scorer 등록 완료; `OPENAI_API_KEY` + gated dataset 필요.
3. osworld-v2.1 — gated task class + VM. no-VM 결정으로 보류.
4. osworld-local — OSWL-02..07 (6개) pending.
5. minecraft — MC-01..12 not_claimed (planned owner tests 24).
6. louis-vision / logis-center adapter binary — 아직 planned.
