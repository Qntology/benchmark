---
doc_id: nn-test-scenarios
title: "N:N 테스트 시나리오 인벤토리 — 3개 프로젝트 (2026-12-21)"
doc_type: runbook
status: active
authority: normative
---

# N:N 테스트 시나리오 인벤토리 — 3개 프로젝트 (2026-12-21)

`logis-center` · `premium-discount` · `louis-vision`의 N:N 테스트 시나리오를
**계약 JSON / 시나리오 데이터 / 소유 테스트** 기준으로 전수 확인한 기록이다.

- 이 문서는 **벤치마크 공식 점수가 아니다.** 정적 인벤토리 + 계약 검증기 실행 결과다.
- 원본 계약이 바뀌면 이 문서보다 원본이 우선한다. 기계 판독용 요약은
  `contracts/nn_scenario_registry_v1.json` (검증: `python -m benchloop nn verify`).
- 벤치마크 절차와의 연결은 `docs/NN_BENCHMARK_PROCEDURE_MAP.md`.

## 1. 요약

### 1.1 N:N 코어 (설계 문서의 CNN / LV-VNN / SD-NN / MC)

| # | 프로젝트 | 계열 | 원본 | 케이스 | 청구(claimed) | 소유 테스트 |
| :--- | :--- | :--- | :--- | ---: | :--- | ---: |
| A1 | premium-discount | **CNN** 코스 N:N 가드 | `contracts/course_nn_guard_v1.json` | 48 중 4 | 부분 — CNN-36/43/44/48 | 8 (존재) |
| A6 | premium-discount | **MC** 마인크래프트 하네스 | `contracts/benchmark_mc_harness_v1.json` | 12 | **not_claimed** MC-01..12 | 24 planned (0 존재) |
| B1 | louis-vision | **LV-VNN** 비전 N:N 합성 증류 | `contracts/vision_nn_distill_v1.json` | 18 | claimed | 18 (존재) |
| C1 | logis-center | **SD-NN** 합성 데이터 N:N | `SyntheticData/nn/scenarios.py` | 12 | 생성·selfcheck 가능 | selfcheck + 앱 게이트 |
| C2 | logis-center | **N:N relay** 실저장소 시나리오 | `apps/core/tests/it/nn_relay_scenarios.rs` | 19 tests | 존재 | 19 |

### 1.2 N:N 코스를 지지하는 폐루프·격리·접근성 계약 (premium-discount)

| # | 계열 | 원본 | 케이스 | 소유 테스트 | 상태 |
| :--- | :--- | :--- | ---: | ---: | :--- |
| A2 | **CL-SD** 폐루프 | `contracts/course_closed_loop_v1.json` | 10 | 44 | PASS |
| A3 | **CL-OVF** 과적합 격리 | `contracts/course_overfit_isolation_v1.json` | 8 | 8 | PASS |
| A4 | **CN3** 팀 증류 v3 | `contracts/course_nav_team_v3.json` | 16 | 16 | PASS (owner path drift 2) |
| A5 | **AC** 접근성 내비게이션 | `contracts/accessible_nav_v1.json` | 6 | 6 | PASS (raon-zena 소유 3) |

### 1.3 louis-vision 표면 N:N (계약 외 데이터 suite)

| # | 계열 | 원본 | 규모 | 소유 테스트 |
| :--- | :--- | :--- | ---: | :--- |
| B2 | Docs N:N | `apps/louis/data/docs_nn_scenarios.json` | 108셀 (18 pack × 6 axis) + sealed ZH 36 | `apps/louis/tests/docs_nn_scenarios.rs` (10 tests) |
| B3 | UI N:N | `apps/shared-ui/data/ui_nn_scenarios.json` | 36 diag + 12 holdout (6 surface × 6 axis) | `apps/shared-ui/tests/run_playwright_ui_nn.mjs` |
| B4 | Vision sim N:N | `apps/vision/data/vision_sim_nn_scenarios.json` | 12 (S01..S12) | `apps/vision/crates/sandbox-core/tests/nn_scenarios.rs` |
| B5 | Vision phase | `apps/vision/data/nn_scenarios.json` | 22 | `apps/vision/crates/sandbox-runtime/tests/stage6_nn.rs` |
| B6 | Vision 7×7 증거 행렬 | `apps/vision/crates/sandbox-runtime/src/progress.rs` | 7×7 | 통합 문서 기준 |

> tier 구분(1.1 / 1.2 / 1.3)은 이 문서가 정리한 분류다. 원본 계약의 `contract`·`scenario` 이름과
> `not_claimed` 표기는 그대로 인용했다.

## 2. premium-discount

### 2.1 CNN — `contracts/course_nn_guard_v1.json` (N:N 48의 첫 실행 슬라이스)

`scope`: "First executable slice of the course N:N plan: step-scoped course predicates,
peer-coadaptation audit, durable ballot ledger, and canary rollback."

- `not_claimed`: `CNN-01..CNN-35`, `CNN-37..CNN-42`, `CNN-45..CNN-47` (44개)
- `holdout_policy`: `sealed_external_release_only`

| 케이스 | 제목 | 소유 파일 (test) |
| :--- | :--- | :--- |
| CNN-36 | Conjunctive step-scoped predicate blocks cross-step attribute leakage and applies CBAM/CoA thresholds | `crates/premium-discount-eval/src/course_nn.rs` (4) |
| CNN-43 | Per-wallet ballot deduplication and generation pointer persist across ledger reopen | `apps/core/src/course_nn_ledger.rs` (1) |
| CNN-44 | Peer-coadaptation audit quarantines small cliques and rejects account/lineage/course split leaks | `crates/premium-discount-eval/src/synth_audit.rs` (2) |
| CNN-48 | Failed canary leaves the generation pointer unchanged and reinstates the displaced standard course | `apps/core/src/course_nn_ledger.rs` (1) |

소유 테스트 8개 전부 소스에서 확인됐다. `python contracts/check_course_nn_guard_v1.py` →
`verified_cases: 4, owner_tests: 8, status: PASS`.
`--run-cargo` 실행: `cargo_tests_executed: 8` — **8개 전부 passed** (2026-12-21).

### 2.2 CL-SD — `contracts/course_closed_loop_v1.json` (10)

`CL-SD-01` 콜드스타트 OOV → `CL-SD-02` 개인 체크포인트 신용 할당 → `CL-SD-03` 반사실 합성 감사
→ `CL-SD-04` MRL/Procrustes/Q8M1 정렬 → `CL-SD-05` 70 인터리빙 배턴-DAG → `CL-SD-06` Quota D
→ `CL-SD-07` 봇·비잔틴 방어 → `CL-SD-08` 팀 MCTH·34KiB 어댑터 → `CL-SD-09` N2SF 반출 봉인
→ `CL-SD-10` 신구 규정 병존·자동 복권.

- 소유 테스트 44개, 파일 20+개 (`premium-discount-vision-eval`, `premium-discount-sds`,
  `premium-discount-distill`, `premium-discount-nav`, `premium-discount-quant`, `apps/core` …).
- `python contracts/check_closed_loop_contracts.py` → `verified_cases: 10, status: PASS`.
- `--run-cargo` 실행: `cargo_tests_executed: 42`, status PASS (2026-12-21).

### 2.3 CL-OVF — `contracts/course_overfit_isolation_v1.json` (8)

DOM-01..18 · CN4 게이트 0..11 전수 매핑. 8개 케이스 모두
`crates/premium-discount-vision-eval/src/overfit_isolation.rs` 소유.
`python contracts/check_team_distill_contracts_v3.py` → `verified_overfit_cases: 8, status: PASS`.

### 2.4 CN3 — `contracts/course_nav_team_v3.json` (16)

`CN3-TEAM-01..08` + `CN3-81..88` (메타코스 CN3-01..20과 ID 비충돌).
`check_team_distill_contracts_v3.py` → `verified_team_cases: 16, status: PASS`.
`--run-cargo` 실행: `cargo_executed: true`, status PASS (2026-12-21).

**owner path drift 2건** (계약의 `path`가 실제 테스트 위치와 다름 — 케이스 자체는 존재):

| 케이스 | 계약 path | 실제 test 위치 |
| :--- | :--- | :--- |
| CN3-TEAM-05 `symmetric_gdn_contracts_over_no_write_horizon` | `tools/distill/distill_team_mcth.py` | `crates/premium-discount-distill/src/team_distill.rs` |
| CN3-TEAM-07 `coach_compiler_enforces_team_gate_and_revocation` | `raon-zena/crates/zena-core/src/coach.rs` | `raon-zena/crates/zena-core/src/team_reflex.rs` |

### 2.5 AC — `contracts/accessible_nav_v1.json` (6)

`AC-01` Press 수렴·바운스 면책 / `AC-02` 배지 뱅크 페이징·GridInvoke / `AC-03` 개인 속도비 정규화 /
`AC-04` 스크린리더·공간 오디오·확대경 / `AC-05` 구음장애 병합기 / `AC-06` Calm Compass.

- 소유 테스트 6개(접두사 `ac01_`…`ac06_`)가 존재.
- AC-04..06은 **raon-zena** 소유다(3개 프로젝트 밖). AC-01..03은 `premium-discount-nav`.

### 2.6 MC — `contracts/benchmark_mc_harness_v1.json` (12, 전부 not_claimed)

`scenario`: `minecraft_embodied_course_nn_and_skill_distill_harness`.
`not_claimed: ["MC-01..MC-12"]`, `claim_note`: 소유 테스트 함수가 아직 없어 실행 청구하지 않는다.
owners 24개는 `planned_test`(louis-vision 6 · premium-discount 18)이며 **실제로 존재하는 함수 0개**.

| track | 케이스 |
| :--- | :--- |
| vision (MC-01..04) | voxel HUD K10 천공, 야간 글레어 가독성 게이트, 시점 회전 정체성, 게임 오버레이 프라이버시 |
| evaluation (MC-05..08) | 마일스톤 사다리 부분 신용, 사망·리스폰 단일 감점, 동일 시드 ballot cap, creative 명령 우회 |
| isolation_distill (MC-09..12) | game→field 0누출, 플레이어 동조 클리크 ESS, 실행형 스킬 라이브러리, 봉인 fresh-spawn 홀드아웃 |

## 3. louis-vision

### 3.1 LV-VNN — `contracts/vision_nn_distill_v1.json` (18)

18대 통합 계약: 6 surface × 5 meta domain × DOM-01..18 × CN4 0..11.
`chain = LV-VNN-01..18` (순서 고정). `holdout_policy: sealed_external_release_only`.
`python contracts/check_vision_nn_distill_v1.py` → `[PASS] 18 cases, 6 surfaces, 5 meta-domains,
DOM-01..18, CN4 0..11, total_eligible_ess & wire invariants verified`.
`--pd-root .. --run-tests` 실행 → `[PASS] Tier 0 air-gap + all 18 owning Rust & Python
closed-loop tests passed.` (2026-12-21).

소유 테스트 18개: `crates/lv-screen/src/vision_course_nn.rs` 8 ·
`tools/distill/ess_guarded_knots_ties.py` 7 · premium-discount
`crates/premium-discount-vision-eval/src/louis_vision_nn_bridge.rs` 3 (LV-VNN-15/16/18).

| 케이스 | stage | surface | meta_domain |
| :--- | :--- | :--- | :--- |
| LV-VNN-01 | l0_canvas_grounding | louis_docs_studio | non_dom_canvas |
| LV-VNN-02 | desktop_uia_pill_canonical | louis_pill_vault | desktop_uia |
| LV-VNN-03 | field3d_readability_physical_veto_zero_bleed | louis_field_3d | pixel_embodied |
| LV-VNN-04 | sim_realspec_course_reduction | vision_sim_sandbox | pixel_embodied |
| LV-VNN-05 | xr_stage_switch_baton_dag | vision_xr_stage | non_dom_canvas |
| LV-VNN-06 | router_oov_step_predicate_and_censored_pfgw | shared_router | web_document |
| LV-VNN-07 | spastic_guard_causal_credit_vocab_overlay | louis_docs_studio | web_document |
| LV-VNN-08 | visual_fold_atomic_synth_audit | vision_sim_sandbox | pixel_embodied |
| LV-VNN-09 | cord_kopsd_dual_causal_filter | louis_field_3d | pixel_embodied |
| LV-VNN-10 | tipsv2_siglino_mrl_procrustes_q8m1_bridge | vision_xr_stage | non_dom_canvas |
| LV-VNN-11 | peer_echo_chamber_guard_and_zero_overhead_heads | shared_router | web_document |
| LV-VNN-12 | solo_spam_norm_gate_isolation | louis_docs_studio | web_document |
| LV-VNN-13 | peer_clique_total_ess_knots_ties_olora | shared_router | web_document |
| LV-VNN-14 | cochran_i2_branch_and_koopman_clamp | vision_sim_sandbox | desktop_uia |
| LV-VNN-15 | accessibility_quota_d_pacescale_pin | louis_field_3d | accessibility_privacy |
| LV-VNN-16 | privacy_lockdown_brewer_nash_dp | louis_pill_vault | accessibility_privacy |
| LV-VNN-17 | epoch_bocpd_decay_rank_reclamation | vision_xr_stage | accessibility_privacy |
| LV-VNN-18 | closed_loop_gen_promotion_canary_reinstatement | louis_docs_studio | web_document |

### 3.2 Docs N:N — 108셀

- 데이터: `apps/louis/data/docs_nn_scenarios.json` (`schema_version: docs_nn_v3_1`)
- `scenarios` 12 (D1..D12) · `axes` 6 · `core_pack_ids` 7 · `all_18_pack_ids` 18 ·
  `holdout_prefix: ZH-`, `holdout_count: 36`
- 셀 수: `18 Enterprise pack × 6 axis = 108` (`eval_nn/mod.rs`: "18 Enterprise = 108 cells").
- 테스트: `apps/louis/tests/docs_nn_scenarios.rs` (10 tests) — `report.total_cells == 108`,
  `passed_cells == 108`, `dsli_18 <= 0.72`
- 봉인 홀드아웃 `build_holdout_zh_36_specs` 36건은 `cargo test`에서 실행하지 않는다
  (`--release-seal` 전용).

### 3.3 UI N:N — 36 diag + 12 holdout

- 데이터: `apps/shared-ui/data/ui_nn_scenarios.json` (`schema: louis-ui-nn/v1`)
- 6 surface (`shared_router`, `louis_pill_vault`, `louis_docs_studio`, `louis_field_3d`,
  `vision_sim_sandbox`, `vision_xr_stage`) × 6 axis
  (`window_dpi_esc`, `omnibar_hybrid_sql`, `async_ingest_bubble`, `spatial_grounding_hud`,
  `privacy_kiosk_interlock`, `concurrency_gpu_60fps`)
- `scenarios` 36 (UI-01..36) + `holdout_scenarios` 12 (UI-ZH-00..11)
- 실행기: `apps/shared-ui/tests/run_playwright_ui_nn.mjs` (zero-npm Layer 2 CDP evaluator)

### 3.4 Vision sim / phase

- `apps/vision/data/vision_sim_nn_scenarios.json`: S01..S12 (경사 들기, 단차, 한 발 지지,
  유막 급제동, 바닥 스펙트럼, 충돌 감쇠, 교대 SLI, 피로, 교행, 광학 저하, 내리막 함몰, 채취)
- `apps/vision/data/nn_scenarios.json`: 22개 phase/sequence/crew 시나리오 (S1..S21 계열)
- `apps/vision/crates/sandbox-core/tests/nn_scenarios.rs` (3 tests),
  `apps/vision/crates/sandbox-runtime/tests/stage6_nn.rs` (8 tests)
- 7×7 증거 행렬: `apps/vision/crates/sandbox-runtime/src/progress.rs`
  ("N:N loss decomposition, 7×7 evidence matrix")

## 4. logis-center

### 4.1 SD-NN — `SyntheticData/nn/scenarios.py` (12)

| ID | 제목 | domain |
| :--- | :--- | :--- |
| SD-NN-01 | 커머스 주문·번들·반품 N:N | commerce |
| SD-NN-02 | 커머스↔무역 리라우팅·파서 이중성·대소문자 경계 | cross |
| SD-NN-03 | 59종 무역 서식 전량 커버리지 & 혼합 패킷 PDF | trade |
| SD-NN-04 | 계약↔선적 N:M 그래프·MT707 대체·숨김 시트 방어 | trade |
| SD-NN-05 | 혼적 콘솔 3계층 격리 & 중첩 품목 행 스코프 | trade |
| SD-NN-06 | 물류 DCSA v2.2·Dwell·FMC Part 541 & 수기 정정 | logistics |
| SD-NN-07 | 보세창고·위험물 인터록 & 도어 스텐실/비가독 게이트 | logistics |
| SD-NN-08 | 교차 모드 종단 수량 보존 리콜 & 클레임 역추적 | cross |
| SD-NN-09 | 보안·프라이버시 은닉 채널 & 출구 무에코 방어 | cross |
| SD-NN-10 | 250건 버스트 동시 인입 & 로컬↔WASM 동기화 동치성 | cross |
| SD-NN-11 | 저사양 VRAM 강등·다국어 인사이트 폴백·WebRTC v2 | cross |
| SD-NN-12 | 웹 행동 분석(analytic) 동기화 가드 & 12언어 이중부정 퍼널 | commerce |

- 생성기: `SyntheticData/nn/generate.py`, 검증: `SyntheticData/nn/selfcheck.py`
- 산출물 `SyntheticData/nn/out/{diag,holdout}` (커밋 안 함, 고정 시드로 재생성)
- 시드 `diag_seed=20260501`, `holdout_seed=20261126` (ZH- 접두)

### 4.2 N:N relay — `apps/core/tests/it/nn_relay_scenarios.rs` (19 tests)

Layer A(전처리) 6 · Layer B(검색) 8 · Layer C(E2E) 5. 실저장소 TempDir LanceDB, mock 없음.
`layer_b_s5_nested_line_predicates_prevent_cross_row_leak` 등 CNN-36과 같은 취지의
교차 행 거짓 양성 차단 시험이 이미 있다.

## 5. 이번 확인에서 실제로 돌린 검증

| 검증 | 명령 | 결과 |
| :--- | :--- | :--- |
| CNN 계약 | `python premium-discount/contracts/check_course_nn_guard_v1.py` | PASS — cases 4, owner_tests 8 |
| CNN 소유 cargo 테스트 | `... check_course_nn_guard_v1.py --run-cargo` | PASS — `cargo_tests_executed: 8` (전부 passed) |
| CL-SD 계약 | `python premium-discount/contracts/check_closed_loop_contracts.py` | PASS — cases 10 |
| CL-SD 소유 cargo 테스트 | `... check_closed_loop_contracts.py --run-cargo` | PASS — `cargo_tests_executed: 42` |
| CN3+CL-OVF 계약 | `python premium-discount/contracts/check_team_distill_contracts_v3.py` | PASS — team 16, overfit 8 |
| CN3+CL-OVF 소유 cargo 테스트 | `... check_team_distill_contracts_v3.py --run-cargo` | PASS — `cargo_executed: true` |
| AC 계약(v2) | `python premium-discount/contracts/check_scenario_contracts_v2.py` | exit 0 — 43 v2 owner tests checked |
| LV-VNN 계약 | `python louis-vision/contracts/check_vision_nn_distill_v1.py` | PASS — 18 cases |
| LV-VNN 소유 테스트 | `... check_vision_nn_distill_v1.py --pd-root .. --run-tests` | PASS — Tier 0 air-gap + 18/18 owner tests |
| SD-NN diag selfcheck | `python logis-center/SyntheticData/nn/selfcheck.py --split diag` | **PASS 253 · FAIL 1 · NEEDS-APP 6** |
| owner 테스트 존재 스캔 | `python -m benchloop nn verify` | 레지스트리 기준 (아래 6절) |

`cargo` 소유 테스트 실행 결과: CNN 8 · CL-SD 42 · CN3+CL-OVF(`cargo_executed`) ·
LV-VNN 18 — 모두 PASS. 기록은 `ledger/nn_test_runs.jsonl`.
AC는 계약 검증기(정적, 43 owner tests checked)만 돌렸고 cargo 실행은 하지 않았다.

### SD-NN selfcheck FAIL 1 (기존 알려진 갭)

```
FAIL  GATE_SCHEMA_PROMPT_59_DIFF_ZERO (PP-06)
      스키마 59 · prompts.rs 암 58 · 차집합 ['TRACKING']
```

`logis-center`의 `prompts.rs` 58종과 스키마 59종의 차집합 1건(`TRACKING`)이다.
README에 이미 기록된 **알려진 갭**이며, 이번 확인에서 새로 생긴 것이 아니다.
NEEDS-APP 6건은 앱 실행이 필요해 selfcheck가 SKIP으로 분리한 것이다
(`GATE_MODE_CASE_CONTAMINATION_ZERO`, `GATE_VERY_HIDDEN_SHEET_LEAK_ZERO`,
`GATE_CROSS_ROW_FALSE_POSITIVE_ZERO`, `GATE_DECOY_JOIN_CONTAMINATION_ZERO`,
`GATE_OUTBOUND_FORBIDDEN_ECHO_ZERO`, `GATE_LOCAL_WASM_DIGEST_PARITY`).

## 6. 갭 정리 (청구 전에 알아야 할 것)

1. **CNN 미청구 44개** (CNN-01..35, 37..42, 45..47) — 계약이 명시적으로 `not_claimed`.
2. **MC 12개 전부 not_claimed** — 소유 `planned_test` 24개가 아직 없다.
3. **CN3 owner path drift 2건** — 테스트는 존재하나 계약의 `path`가 낡았다(2.4).
4. **AC-04..06은 raon-zena 소유** — 3개 프로젝트 밖. 계약 검증기는 raon-zena가 옆에
   있을 때만 확인한다.
5. **SD-NN selfcheck FAIL 1** — `TRACKING` 1건(5절). NEEDS-APP 6건은 앱 실행 필요.
6. **N:N 시나리오는 공식 벤치마크 task가 아니다** — 공식 점수는 항상 upstream scorer가
   낸다. N:N은 루프 절차의 게이트·전처리·채점 보조 불변량으로만 쓴다.

## 7. 재현

```powershell
# (1) 계약 검증기
python C:\Users\HP\Documents\GitHub\premium-discount\contracts\check_course_nn_guard_v1.py
python C:\Users\HP\Documents\GitHub\premium-discount\contracts\check_closed_loop_contracts.py
python C:\Users\HP\Documents\GitHub\premium-discount\contracts\check_team_distill_contracts_v3.py
python C:\Users\HP\Documents\GitHub\louis-vision\contracts\check_vision_nn_distill_v1.py

# (2) SD-NN selfcheck
python C:\Users\HP\Documents\GitHub\logis-center\SyntheticData\nn\selfcheck.py --split diag

# (3) 이 저장소의 N:N 레지스트리 검증
python -m benchloop nn list
python -m benchloop nn verify
```

## 8. 관련 문서

- `docs/NN_BENCHMARK_PROCEDURE_MAP.md` — suite별 절차 대입
- `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` — 순차 실행 결과
- `docs/PROJECT_BENCHMARK_CROSSCHECK.md` — 프로젝트 × 벤치마크 교차 체크
- `docs/CAPABILITY_MATCHING.md`, `docs/HARNESS_LOOP_WIRING.md`
