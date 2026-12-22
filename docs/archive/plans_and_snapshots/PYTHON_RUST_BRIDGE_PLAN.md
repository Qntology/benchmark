---
doc_id: archive-python-rust-bridge-plan
title: Python 벤치마크 ↔ Rust 프로젝트 브리지 계획 (2026-12-21)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/PYTHON_RUST_BRIDGE_DESIGN.md
authority: historical_snapshot
---

# Python 벤치마크 ↔ Rust 프로젝트 브리지 계획 (2026-12-21)

## 문제

- 공식 벤치마크 하네스·채점기(Mind2Web 2 `run_eval.py`, Online-Mind2Web WebJudge,
  OSWorld v2.1 task class)는 **Python**이다.
- 우리 프로젝트(`premium-discount`, `louis-vision`, `logis-center`)는 **Rust**이고,
  각 프로젝트가 서로 다른 레버(LE-01..13)를 담당한다.
- 따라서 (1) 벤치마크와 Rust 프로젝트를 잇는 **언어 경계**와
  (2) 한 벤치마크 안에서 **어느 Rust 프로젝트를 어떤 레버로 부를지 정하는 라우팅**이 필요하다.

## 목표 / 비목표

- 목표: Python은 오케스트레이션·공식 채점, Rust는 능력(capability) 제공이라는 경계를 고정한다.
- 목표: suite × lever → project → interface → status 매트릭스를 만들고 코드로 조회한다.
- 목표: 가장 직접적인 경로인 `osworld-local` → `premium-discount` JSONL 브리지를 구현·검증한다.
- 비목표: 공식 scorer를 대체하지 않는다. VM을 띄우지 않는다. 세 Rust 프로젝트 소스를 수정하지 않는다.

## 설계 선택

1. **프로세스 경계 (stdin/stdout JSON Lines)** — PyO3/FFI를 쓰지 않는다.
   - Rust 프로젝트의 기존 CLI/JSONL 프로토콜을 그대로 쓴다.
   - Python은 `subprocess`로 실행하고 한 줄 요청·한 줄 응답을 주고받는다.
   - 빌드·ABI·스레드 결합이 없고, 타임아웃·로그·종료를 Python이 통제한다.
2. **Python = 오케스트레이터, Rust = capability provider**
   - Python: task catalog, 공식 scorer 호출, 결과 기록, loop card/ledger.
   - Rust: 임베딩·검색·천공·증류 헤드·SDS·app 실행.
3. **routing matrix** — `contracts/project_routing_v1.json`.
   - suite마다 route: `id`, `project`, `role`, `lever_ids`, `owner_layer`, `interface`, `status`.
4. **한 루프 = 한 레버 = 한 프로젝트 라우트**
   - 실패 신호 → `lever_id` → `find_routes(suite, lever=...)` → 하나 선택 → 호출 → gate → ledger.

## Phase

| Phase | 내용 | 산출물 | 상태 |
| :--- | :--- | :--- | :--- |
| B0 | 경계 조사: Python 공식 하네스 3종 vs Rust 프로젝트 3종 | 이 문서 | 완료 |
| B1 | 프로토콜 `benchbridge_v1` 확정 (JSONL 요청/응답·timeout·stderr) | `PYTHON_RUST_BRIDGE_DESIGN.md` | 완료 |
| B2 | `JsonLineProcess` + `PremiumDiscountBridge` 구현 | `src/benchloop/bridge/` | 완료 |
| B3 | 라우팅 매트릭스 + 조회 CLI | `contracts/project_routing_v1.json`, `benchloop routes` | 완료 |
| B4 | 테스트: fake JSONL child, timeout, routing validation | `tests/test_benchloop.py` (12 tests OK) | 완료 |
| B5 | 실제 app probe: `cmd_app_status` via bridge | `scripts/probe_premium_discount_bridge.py` | 완료(ready=false, storage error) |
| B6 | suite별 어댑터: OSWorld-local scenario runner | `src/benchloop/bridge/osworld_local.py` (예정) | 대기 |
| B7 | logis-center / louis-vision JSONL adapter bin | 각 repo에 adapter 예정 | 대기 |
| B8 | loop card·ledger 연결, 공식 scorer subprocess 연결 | `benchloop` CLI | 대기 |

## 완료 기준 (Definition of Done)

- [x] 프로토콜 문서화: 요청/응답 스키마, 에러, timeout, stdout/stderr 규칙.
- [x] Python 브리지 클래스 1개 이상 동작 (fake child 테스트 + real app probe).
- [x] suite×lever→project 라우팅 매트릭스가 manifest의 suite와 정합.
- [x] `python -m benchloop routes <suite>`로 라우트 조회.
- [ ] OSWorld-local OSWL-01을 bridge로 실행하고 pass/fail 기록 (현재 app storage 오류로 blocked).
- [ ] logis-center·louis-vision의 JSONL adapter bin 추가.

## 다음 순서

1. `premium-discount` app의 `staging write failed: 액세스 거부` 원인 조사 → OSWL-01 bridge 실행.
2. OSWorld-local scenario runner를 `benchloop.bridge` 위에 구현.
3. `logis-center` adapter(검색·천공) → Mind2Web 2 retrieval loop.
4. `louis-vision` adapter(embed scorer·vision ROI) → Online-Mind2Web/OSWorld.
5. 공식 scorer는 Python subprocess로 호출하고, 결과를 loop card + ledger에 기록.
