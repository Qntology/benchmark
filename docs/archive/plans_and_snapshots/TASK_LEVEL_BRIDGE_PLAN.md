---
doc_id: archive-task-level-bridge-plan
title: 벤치마크 task ↔ Rust 프로젝트 연결 상세 계획·검증 (2026-12-21)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/PYTHON_RUST_BRIDGE_DESIGN.md
authority: historical_snapshot
---

# 벤치마크 task ↔ Rust 프로젝트 연결 상세 계획·검증 (2026-12-21)

## 0. 먼저 용어 정리: "premium-discount가 모든 벤치마크의 메인"은 아니다

suite마다 **메인 Rust 프로젝트가 다르다**.

| suite | 메인 Rust 프로젝트 | 보조 Rust 프로젝트 | 공식 scorer(Python) |
| :--- | :--- | :--- | :--- |
| Mind2Web 2 | **logis-center** (검색·스코프) | louis-vision(천공), premium-discount(합성 증류) | `run_eval.py` Agent-as-a-Judge |
| Online-Mind2Web v2 | **louis-vision** (스크린샷 임베딩·키프레임) | premium-discount(SDS), logis-center(천공) | WebJudge |
| OSWorld v2.1 | 실행 안 함 (gated·no-VM) | louis-vision, premium-discount, logis-center | 공식 `Task.evaluate()` |
| OSWorld-local | **premium-discount** (app under test) | louis-vision(`lv-core` 공유 의존) | benchloop internal scenario |
| Minecraft | 설계만 | louis-vision, premium-discount | programmatic L1 |

`premium-discount`의 진짜 횡단 역할은 **SDS 판정/route marks(LE-05·06)**,
**합성 증류 헤드(LE-07·08)**이고, app-under-test로서 메인인 곳은 OSWorld-local 하나다.
공식 트랙의 1차 점수는 항상 upstream Python scorer가 낸다.

## 1. task-level 정적 검증 결과

```powershell
python scripts/validate_task_routes.py
```

| suite | task 수 | instruction/task 설명 | 샘플 검토 | runtime 검증 |
| :--- | ---: | ---: | ---: | :--- |
| mind2web2 | 10 | 10 | 5 | 아직 (gated) |
| online-mind2web | 300 | 300 | 5 | 아직 (gated) |
| osworld-v2.1 | 108 | **0** | 0 | 불가 (gated·no-VM) |
| osworld-local | 7 | 7 | 7 | 아직 (app storage blocked) |
| minecraft | 12 | 12 (axis) | 3 | 설계만 |

스크립트는 `contracts/task_route_validation_v1.json`의 task_id·route_id가
`suites/*/task_catalog.json`과 `contracts/project_routing_v1.json`에 실제로 있는지 검사한다.
검증 결과: **static desk-check OK**.

## 2. suite별 task 대조

### 2.1 Mind2Web 2 — dev 10

샘플 task와 후보 route:

| task_id | task 요지 | 후보 Rust route |
| :--- | :--- | :--- |
| `ad_patent` | 자율주행 특허 3개 | MW2-RUST-01(검색), MW2-RUST-02(천공) |
| `buy_monitor` | 34인치 커브 모니터 5모델·3사이트 | MW2-RUST-01, MW2-RUST-02 |
| `find_parks` | Dayton→Notre Dame 경유 주립공원 | MW2-RUST-01, MW2-RUST-02 |
| `llava_commit` | LLaVA를 추가한 첫 transformers 커밋 | MW2-RUST-01 |
| `yu_lineage` | Prof. Yu Su 학술 계보 추적 | MW2-RUST-01, MW2-RUST-02 |

계획:

1. logis-center adapter에 `bench_search_scope`를 구현 → `ad_patent`로 검색 결과 스모크.
2. louis-vision adapter `bench_perforate_text`로 장문 문서를 문단 선택.
3. Python agent가 `answers/<agent>/<task_id>/answer_1.md`를 생성.
4. 공식 `run_eval.py`를 subprocess로 실행해 official score를 받는다.
5. `LE-04` → `LE-03` 순으로 루프를 하나씩만 돌린다.

미검증: 공식 dataset/LLM judge는 gated. dev 10 설명이 있다는 정적 검증만 완료.

### 2.2 Online-Mind2Web v2 — 300

샘플 task:

| task_id | task 요지 | 후보 Rust route |
| :--- | :--- | :--- |
| `b7258ee0…` | Gamestop 매장 위치·영업시간 | OMW-RUST-01, 02 |
| `ade4c09a…` | Flightaware AeroAPI 요금제 비교 | OMW-RUST-01, 03 |
| `824eb7bb…` | Kohls 수영복 최저가 | OMW-RUST-01, 02 |
| `92a3d423…` | CarMax 2022 Tesla Model 3 | OMW-RUST-01, 02 |
| `b320c68b…` | ign 젤다 공략 | OMW-RUST-01, 03 |

- `OMW-RUST-01`: louis-vision 스크린샷 임베딩·키프레임(`lv-agent::embed_scorer`) — LE-01
- `OMW-RUST-02`: premium-discount SDS 판정 — LE-05/06
- `OMW-RUST-03`: logis-center 장문 천공 — LE-03

300/300 instruction은 있으나 **공식 점수 검증은 WebJudge/gated 전까지 불가**.
모든 task에 같은 후보 route 세트가 붙는다 (아직 task별 classifier는 없음).

### 2.3 OSWorld v2.1 — 108

- 공개: task id `001`..`108`, `task_*.py` sha256·size, offline 82 목록.
- 없음: instruction·setup·evaluator (gated `xlangai/osworld_v2_tasks`).
- 따라서 **task-level 대조 불가**. `samples=[]`.
- no-VM 결정으로 공식 실행도 하지 않는다.

### 2.4 OSWorld-local — 7

| 시나리오 | 관련 route |
| :--- | :--- |
| OSWL-01 evaluation submit | OSWL-RUST-01(app), OSWL-RUST-02(lv-core embedding) |
| OSWL-02 offline queue | OSWL-RUST-01 |
| OSWL-03 local/merged search | OSWL-RUST-01, OSWL-RUST-02 |
| OSWL-04 QR login/session | OSWL-RUST-01 |
| OSWL-05 missing model | OSWL-RUST-01, OSWL-RUST-02 |
| OSWL-06 UI submit flow | OSWL-RUST-01, OSWL-RUST-02 |
| OSWL-07 Tauri IPC/session | OSWL-RUST-01 |

현재 상태: `PremiumDiscountBridge` 구현, 실제 `cmd_app_status` probe는 성공 응답했으나
`ready:false` (storage os error 5). OSWL-01 런타임 검증은 아직 blocked.

### 2.5 Minecraft — 12

MC-01..12는 design only (`not_claimed`). 샘플 MC-01..03은 vision 축이며
후보 route는 `MC-RUST-01`(louis-vision spatial pyramid)뿐이다. 실행 하네스 없음.

## 3. 이번 턴 연결 개발

- `contracts/adapters/premium_discount_v1.json` — 구현된 JSONL 명령 6개
- `contracts/adapters/logis_center_v1.json` — 예정: `bench_capabilities`,
  `bench_search_scope`, `bench_perforate_text`
- `contracts/adapters/louis_vision_v1.json` — 예정: `bench_capabilities`,
  `bench_embed_text`, `bench_embed_image`, `bench_embed_score`
- `src/benchloop/bridge/logis_center.py` — `LogisCenterBridge`
- `src/benchloop/bridge/louis_vision.py` — `LouisVisionBridge`
- `src/benchloop/bridge/specs.py` — adapter spec 로더·검증
- `contracts/task_route_validation_v1.json` — task 샘플·route 매칭 기록
- `scripts/validate_task_routes.py` — task catalog ↔ routing 정적 검증

`LogisCenterBridge`/`LouisVisionBridge`는 **Python 클라이언트만** 구현된 상태다.
실제 Rust adapter binary는 아직 없다 (`status: planned`).

## 4. 다음 개발 순서 (상세)

1. **logis-center adapter binary**
   - 명령: `bench_capabilities`, `bench_search_scope`, `bench_perforate_text`
   - 위치(예): `logis-center/apps/core/src/bin/bench_adapter.rs`
   - 완료 기준: JSONL 요청 1건 → 응답 1건, Python `LogisCenterBridge`로 roundtrip.
   - 첫 검증: Mind2Web 2 `ad_patent`.
2. **louis-vision adapter binary**
   - 명령: `bench_embed_text`, `bench_embed_image`, `bench_embed_score`
   - 완료 기준: 768d vector·norm≈1, role prefix 계약.
   - 첫 검증: Online-Mind2Web 샘플 1건 스크린샷 임베딩.
3. **Mind2Web 2 dry-run**
   - 검색 → 천공 → answer 파일 → `run_eval.py` subprocess.
4. **OSWorld-local**
   - app storage 오류 조사 → OSWL-01 bridge 실행 → internal pass/fail 기록.
5. **loop 연결**
   - route 선택 → bridge call → gate → `loop_card` → `ledger`.
