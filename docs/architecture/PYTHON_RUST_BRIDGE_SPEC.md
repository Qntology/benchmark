---
doc_id: python-rust-bridge-spec
title: Python-Rust bridge specification (benchbridge_v1)
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L0_PRECOND, L2_INVARIANT_GATE, L3_ARTIFACT_REPLAY]
contracts_bound: [contracts/adapters/louis_vision_v1.json, contracts/adapters/logis_center_v1.json, contracts/adapters/premium_discount_v1.json, contracts/project_routing_v1.json, contracts/loop_card.schema.json]
rust_crates_bound: [premium-discount, louis-vision, logis-center]
---

# Python ↔ Rust Bridge Specification (benchbridge_v1)

Python이 오케스트레이션·공식 채점을 소유하고 Rust가 관측·검색·임베딩 capability provider가 되는 JSONL 프로세스 브리지의 정준 명세. 기존 설계, louis-vision 연결, logis-center 연결을 한 문서로 병합하고 구현 상태를 현행화했다.

## 1. 경계

```
Python (benchloop)                                  Rust
──────────────────────────────────────────────────────────────────
task catalog / suite manifest                       premium-discount-app
scenario runner / official scorer subprocess  ──JSONL──►  logis-center adapter (planned)
loop card / ledger                                   louis-vision adapter (planned)
```

- **Python이 오케스트레이션과 공식 채점을 소유한다.** 공식 점수는 upstream Python
  harness가 낸다.
- **Rust는 capability provider**다. 프로세스를 새로 띄우고 JSONL로 요청한다.
- 대용량 산출물(answers, 스크린샷, trajectory)은 파일로 주고받는다.
- PyO3/FFI는 쓰지 않는다. 빌드·ABI·스레드 결합을 피하고, 타임아웃·로그·격리를 쉽게 한다.

## 2. `benchbridge_v1` 프로토콜

한 줄 = JSON 객체 하나. UTF-8. **stdout은 프로토콜 전용, 로그는 stderr.**

요청:

```json
{"id": 1, "cmd": "cmd_submit_evaluation", "args": {"text": "...", "cc": "example.com"}}
```

응답(성공):

```json
{"id": 1, "ok": true, "result": {"status": "accepted"}}
```

응답(실패):

```json
{"id": 2, "ok": false, "error": {"kind": "storage", "message": "..."}}
```

- `id`: Python이 단조 증가 정수로 발급. 응답 id가 다르면 무시(지연 응답 방어).
- `cmd`/`args`: Rust 앱의 기존 명령 체계를 그대로 쓴다.
- 호출마다 timeout(기본 300초)을 둔다. timeout 시 그 호출은 실패로 기록.
- `close()`는 stdin을 닫고, 제한 시간 안에 끝나지 않으면 terminate → kill.
- stderr는 백그라운드 스레드로 계속 수집 (`stderr_lines`, `stderr_text`).
- **자동 재시도 없음.** 평가에서는 동일 호출을 조용히 반복하지 않는다.

## 3. 구현된 Python API

`src/benchloop/bridge/process.py`

```python
from benchloop.bridge.process import JsonLineProcess

proc = JsonLineProcess(["premium-discount-app.exe"], env=env).start()
try:
    response = proc.call("cmd_app_status", {}, timeout=120)
finally:
    proc.close()
```

`src/benchloop/bridge/premium_discount.py`

```python
from benchloop.bridge.premium_discount import PremiumDiscountBridge

bridge = PremiumDiscountBridge(
    model_dir=r"C:\Users\HP\bench\models\embeddinggemma-2",
    data_dir=r"C:\Users\HP\bench\osworld-local\data",
    server_url="http://127.0.0.1:18787",
).start()
try:
    print(bridge.app_status())
    print(bridge.submit_evaluation("배송이 빨라요", "example.com"))
    print(bridge.search_local("배송", top_k=3))
finally:
    bridge.close()
```

환경 변수는 `PD_MODEL_DIR`·`PD_DATA_DIR`·`PD_SERVER_URL`를 자동 설정한다.

| bridge method | Rust command | 용도 |
| :--- | :--- | :--- |
| `app_status()` | `cmd_app_status` | 준비 상태 확인 |
| `submit_evaluation(text, cc, bcc)` | `cmd_submit_evaluation` | 평가 제출 |
| `search_local(query, top_k)` | `cmd_search_local` | 로컬 검색 |
| `search_merged(query, top_k)` | `cmd_search_merged` | 병합 검색 |
| `sync_cache(since)` | `cmd_sync_cache` | 캐시 동기화 |
| `flush_outbox()` | `cmd_flush_outbox` | 오프라인 큐 flush |

## 4. 라우팅 매트릭스

`contracts/project_routing_v1.json`

```json
{
  "id": "OSWL-RUST-01",
  "project": "premium-discount",
  "role": "app_under_test",
  "lever_ids": ["LE-12"],
  "owner_layer": "ACT",
  "interface": "jsonl_stdin",
  "status": "implemented"
}
```

- `project`: `premium-discount` | `louis-vision` | `logis-center` | `benchloop` | `upstream-python`
- `status`: `implemented` | `implemented_shared_dependency` | `planned` | `blocked_gated` | `design_only`
- 조회:

```powershell
python -m benchloop routes osworld-local
python -m benchloop routes --lever LE-04
python -m benchloop routes mind2web2
```

## 5. suite별 연결 방식

| suite | Python 쪽(공식/오케스트레이션) | Rust 쪽 capability | 경계 | 현재 상태 |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | `run_eval.py` Agent-as-a-Judge, answers 제출 | logis-center 검색(LE-04), louis-vision 천공(LE-03), premium-distill 헤드(LE-07/08) | answers 파일 + JSONL adapter(예정) | gated |
| Online-Mind2Web v2 | WebJudge, browser driver | louis-vision screenshot embedding(LE-01), premium SDS(LE-05/06), logis-center 천공(LE-03) | trajectory 파일 + JSONL adapter(예정) | gated |
| OSWorld v2.1 | 공식 `Task.evaluate()` (gated) | louis-vision ROI(LE-01), premium SDS(LE-05/06), logis-center 천공(LE-03) | Python task class | no-VM·gated |
| OSWorld-local | `benchloop` scenario runner·내부 채점 | **premium-discount app JSONL**, louis-vision `lv-core` 공유 의존 | **JSONL stdin/stdout** | 브리지 구현, app probe ready=false |
| Minecraft | 환경 adapter (설계) | louis-vision spatial pyramid, premium SDS/헤드 | 미정 | design only |

### Mind2Web 2

- 공식 Python: `run_eval.py`가 `answers/<agent>/<task_id>/answer_1.md`를 읽고
  VerificationNode로 채점한다.
- 우리 쪽: Python agent loop가 검색이 필요할 때 logis-center adapter를 호출하고,
  답변 파일을 쓴 뒤 공식 `run_eval.py`를 subprocess로 실행한다.
- 공식 점수는 `run_eval.py` 결과만 사용. 임베딩 유사도는 보조 신호.

### Online-Mind2Web v2

- 공식 Python: 브라우저 driver가 `<task_id>/result.json` + `trajectory/`를 만들고
  WebJudge가 채점한다.
- 우리 쪽: louis-vision `lv-agent::embed_scorer`로 screenshot/keyframe 임베딩
  보조 신호를 만들고, premium-discount SDS로 루프 신호를 기록한다.
- 공식 점수는 WebJudge만 사용.

### OSWorld v2.1

- 공식 task class는 gated이며 VM이 필요하다. no-VM 결정에 따라 **실행하지 않는다**.
- 라우팅 매트릭스에는 설계 후보만 둔다. `blocked_gated` / `planned`.

### OSWorld-local

- `PremiumDiscountBridge` → `premium-discount-app.exe`의 stdin/stdout JSONL.
- 시나리오 01의 `cmd_submit_evaluation` → `cmd_search_local` → `cmd_search_merged` →
  `cmd_sync_cache` → `cmd_flush_outbox`를 그대로 호출할 수 있다.
- **현재 실제 probe**: `cmd_app_status`가 `ready:false`이고
  `storage failed: lance error ... (os error 5)`를 반환한다. 브리지 자체는 동작.

### Minecraft

- 설계만. louis-vision spatial pyramid/vision과 premium SDS를 후보로 둔다.

## 6. 한 벤치마크 안에서 Rust 프로젝트 여러 개 매칭하기

1. suite manifest를 읽어 `official`·`scoring_mode`를 확인한다.
2. 실패 신호를 기존 레버 표의 `lever_id`에 귀인한다 (예: `LE-04` 검색 스코프).
3. `find_routes(suite, lever=lever_id)`로 후보 route를 얻는다.
4. 한 루프에서는 **route 하나만** 고른다 (`primary`가 있으면 우선, 없으면 status 우선).
5. 그 route의 interface로 호출한다 (`jsonl_stdin`, `rust_library`, `subprocess`).
6. 결과를 gate로 판정하고 `loop_card` → `ledger`에 남긴다.

예시 (Mind2Web 2):

- `LE-04` → logis-center retrieval scope (`MW2-RUST-01`)
- `LE-03` → louis-vision document perforation (`MW2-RUST-02`)
- `LE-07`·`LE-08` → premium-discount synthetic distillation (`MW2-RUST-03`)
- `LE-09` → upstream-python official judge (`MW2-PY-01`, gated)

같은 루프에서 여러 레버를 섞지 않는다. `owner_layer`(OBS/SCORE/ACT/DISTILL/HARNESS)는
루프 카드에 그대로 기록한다.

## 7. 다음 개발 작업

1. **OSWorld-local runner**: `PremiumDiscountBridge`로 OSWL-01 스모크를 재시도하고,
   app storage 오류(`staging write failed: 액세스 거부`)를 조사한다.
2. **logis-center adapter**: JSONL commands `search`, `perforate_text` 후보.
   (현재는 rust_library interface만 계획 상태)
3. **louis-vision adapter**: JSONL commands `embed_text`, `embed_image`, `embed_score`.
4. **loop 연동**: `benchloop`에서 route 선택 → bridge 호출 → 결과 → loop card append.
5. **공식 scorer subprocess**: Mind2Web 2 `run_eval.py`·WebJudge를 호출하는 adapter.


---

## 부록 A — LOUIS_VISION_BENCHMARK_INTEGRATION

> **2026-12-22 구현 업데이트**: `apps/vision/crates/bench-adapter` JSONL
> 어댑터를 추가했다. `bench_capabilities`·`bench_embed_text`·
> `bench_embed_image`·`bench_embed_score`·`bench_perforate_text`·`bench_sandbox_step` 구현·테스트·
> release 빌드 완료. 모델 디렉터리가 없으면 `deterministic_768`을 명시적으로
> 보고한다. 계약 `contracts/adapters/louis_vision_v1.json` 상태 `implemented`.

## 1. 역할

`louis-vision`은 공유 멀티모달 임베딩 코어
(`crates/lv-core/src/gemma_embed.rs`의 `GemmaEmbedder`, `google/embeddinggemma-2`,
768d / MRL 256d / 8,192토큰)의 구현 원천이다.

- 비전: `crates/lv-agent/src/embed_scorer.rs`(768d anchor scoring),
  `apps/vision/crates/sandbox-runtime/src/embedding.rs`(`GemmaEmbedder` +
  `GemmaDensePatchHead`), `crates/lv-spatial/src/pyramid.rs`(1:2:4 공간 피라미드)
- 문서 전처리: `lv_core::gemma_embed::select_perforated_document_text(text, max_ratio)`
- 자연어 검색: `apps/louis/src/eval_nn/nl_search_engine.rs` 등
- 합성 증류: `premium_discount_distill::heads::GemmaDensePatchHead` 소비

## 2. suite별 매칭

| suite | 역할 | route | lever | 상태 |
| :--- | :--- | :--- | :--- | :--- |
| Online-Mind2Web v2 | **주**: 스크린샷 임베딩·키프레임 | `OMW-RUST-01` | LE-01 | implemented |
| Mind2Web 2 | 문서 천공·임베딩 | `MW2-RUST-02` | LE-03 | implemented |
| OSWorld v2.1 | vision ROI·키프레임 | `OSW-RUST-01` | LE-01 | implemented |
| OSWorld-local | 공유 `lv-core` 임베딩 의존 | `OSWL-RUST-02` | LE-03/04 | implemented_shared_dependency |
| Minecraft | 공간 vision 피라미드 | `MC-RUST-01` | LE-01 | design_only |

task 예시 (catalog의 실제 task_id):

- Online-Mind2Web: `b7258ee0…`(Gamestop 위치·시간), `824eb7bb…`(Kohls 최저가),
  `92a3d423…`(CarMax Tesla), `b320c68b…`(ign 젤다 공략)
- Mind2Web 2: `ad_patent`, `buy_monitor`, `find_parks`, `yu_lineage`
- OSWorld-local: `OSWL-01`(submit), `OSWL-03`(local/merged search), `OSWL-06`(UI submit)

## 3. 어댑터 계약 (`LouisVisionBridge`, implemented)

`contracts/adapters/louis_vision_v1.json`

```json
{"cmd":"bench_capabilities","args":{}}
{"cmd":"bench_embed_text","args":{"text":"...","role":"document"}}
{"cmd":"bench_embed_image","args":{"path":"...","role":"document"}}
{"cmd":"bench_embed_score","args":{"anchors":{},"candidate":"..."}}
{"cmd":"bench_perforate_text","args":{"text":"...","max_ratio":0.65}}
```

응답 최소 형태:

- `bench_embed_text`/`bench_embed_image` → `{"vector":[768],"norm":1.0,"dim":768,"role":"..."}`
- `bench_embed_score` → `{"score":<number>, "axis":...}`
- `bench_perforate_text` → `{"text":"...", "ratio":<number>}`
  (`select_perforated_document_text`의 `max_ratio` 기본 0.65;
  선택 비율이 max_ratio를 넘으면 원문 FallbackFull)
- `bench_capabilities` → `{"model_id":"google/embeddinggemma-2","output_dim":768,
  "mrl_dim":256,"max_input_tokens":8192,"roles":["query","document","similarity","fact_check"]}`

## 4. 검증 절차

1. `bench_capabilities` → model_id·dim·MRL·max tokens 확인.
2. `bench_embed_text("...", "query")` vs `"document"`:
   - vector 768, norm≈1, 같은 text라도 role prefix 차이로 다른 벡터.
   - `F16`은 거부(F32/BF16만).
3. `bench_embed_image`에 Online-Mind2Web 샘플 스크린샷 1장 → 768d, norm≈1.
4. `bench_embed_score` anchor 세트로 점수 유한성·재현성 확인.
5. `bench_perforate_text` — 512토큰 초과 문서에서만; max_ratio 0.65;
   초과 시 FallbackFull.
6. 결과는 official scorer가 아니다. **OBS 보조 신호**로만 기록.

## 5. loop 배선

- `owner_layer = OBS`.
- Online-Mind2Web 첫 후보: `b7258ee0…` → `OMW-RUST-01` → LE-01.
- Mind2Web 2 첫 후보: `ad_patent` → `MW2-RUST-02` → LE-03.
- gate는 공식 scorer(WebJudge / VerificationNode) 기준.

## 6. 현행 구현과 후속 검증

- `louis-vision` `bench-adapter` JSONL binary는 Windows release와 Linux/Colab
  `target/release/louis-vision-bench-adapter` 경로로 빌드한다.
- `bench_capabilities`, 임베딩 명령, `bench_perforate_text`, `bench_sandbox_step` 및
  `cmd_shutdown`/`bench_shutdown`을 `benchbridge_v1` 계약으로 제공한다.
- 모델 디렉터리가 없으면 `deterministic_768`을 명시 보고한다. CPU 추론 폴백으로
  공식 점수를 만들지 않으며, 공식 점수는 업스트림 native scorer 결과만 사용한다.
- Python 클라이언트는 구현·fake JSONL 테스트 완료.


---

## 부록 B — LOGIS_CENTER_BENCHMARK_INTEGRATION

> **2026-12-22 구현 업데이트**: `apps/bench-adapter` JSONL 어댑터를 추가했다.
> `bench_capabilities`·`bench_perforate_text`·`bench_search_scope`(하이브리드 스코프 검색; 무모델 호스트 결정론적 벡터 폴백)
> 구현·테스트·release 빌드 완료. 계약 `contracts/adapters/logis_center_v1.json`
> 상태 `implemented`. 어댑터 로컬 검색 경로와 전체 LanceDB 앱 검색은 분리한다.

## 1. 역할

`logis-center`는 **자연어 검색 스코프·문서 천공·단계별 LLM 분해**의 담당이다.

- 임베딩: `crates/logis-llm/src/models/embedding.rs`가
  `lv_core::gemma_embed::GemmaEmbedder`를 래핑
  (`google/embeddinggemma-2`, 768d, MRL 256d, 8,192토큰).
- 공간 태그: `crates/logis-schema/src/embed_space.rs` —
  `EMBED_SPACE_TAG = "gemma2-distill-768-v1"`.
- GPU 기본 로드: `QuantRecipe::tiered_text_pyramid()` + vision/audio tiered.
- 검색: `logis-search`, MRL 256d, CSLS, Hill-2, AdaptiveScopeBoost.
- 문서 천공: `lv_core::gemma_embed::select_perforated_document_text(text, max_ratio)`.
- **단계별 LLM 분해**: `lang_route` — 한 번에 판단하지 않고
  Commerce: PUG → 페이지 분류 → 필드 추출 → 합성 → 음역 → 청크/sparse 인덱싱,
  Trading: PDF 분할 → 문서 분류 → Heatmap → Crop → 정밀 추출 → Grounding 검증.
  각 스텝을 Qwen3 0.6B / Qwen3.5 2B / 4B로 라우팅하고 SDS pass rate로 적응한다.

## 2. suite별 매칭

| suite | 역할 | route | lever | 상태 |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | **주**: 자연어 검색·스코프 | `MW2-RUST-01` | LE-04 | implemented |
| Online-Mind2Web v2 | 장문 천공 | `OMW-RUST-03` | LE-03 | implemented |
| OSWorld v2.1 | 문서 천공 | `OSW-RUST-03` | LE-03 | implemented |
| OSWorld-local | – (미배선) | – | – | – |
| Minecraft | – (미배선) | – | – | – |

task 예시:

- Mind2Web 2: `ad_patent`, `buy_monitor`, `find_parks`, `llava_commit`, `yu_lineage`
- Online-Mind2Web: `ade4c09a…`(Flightaware 요금제 비교), `b320c68b…`(ign 젤다 공략)
- OSWorld v2.1: instruction gated — task-level 매칭 불가

## 3. 어댑터 계약 (`LogisCenterBridge`, implemented)

`contracts/adapters/logis_center_v1.json`

```json
{"cmd":"bench_capabilities","args":{}}
{"cmd":"bench_search_scope","args":{"query":"...","top_k":5}}
{"cmd":"bench_perforate_text","args":{"text":"...","max_ratio":0.65}}
```

- `bench_search_scope` → `{"matches":[{"text":"...","score":0.9,"source":"..."}]}`
  (점수 내림차순, ≤ top_k)
- `bench_perforate_text` → `{"text":"...","ratio":0.4}`
- `bench_capabilities` → 모델·차원·`lang_route` 단계 목록

## 4. 검증 절차

1. `bench_capabilities` → model_id/768/MRL256/8192 확인.
2. Mind2Web 2 `ad_patent`로 `bench_search_scope`:
   - 결과 ≤ top_k, score 내림차순, text 비어있지 않음.
   - 같은 query 재실행 시 동일 결과(결정성).
3. `bench_perforate_text`:
   - 512토큰 이하 문서는 원문 유지.
   - 긴 문서에서 max_ratio 0.65 초과 시 FallbackFull.
4. `lang_route` 단계 목록·스텝 계약은 응답 메타에만 노출하고,
   official scorer(VerificationNode)와 혼동하지 않는다.
5. 결과는 OBS 보조 신호로만 기록.

## 5. loop 배선

- `owner_layer = OBS`.
- Mind2Web 2 첫 후보: `ad_patent` → `MW2-RUST-01` → LE-04.
- `lang_route`는 답변 생성 파이프라인의 **구성 요소**로만 쓰고,
  공식 점수는 `run_eval.py`(MW2-PY-01)가 낸다.

## 6. 현행 구현과 후속 검증

- `logis-center` `bench-adapter` JSONL binary가 Windows release와 Linux/Colab 경로로 빌드된다.
- `bench_search_scope`는 Mrl256Bank + CSLS 허브니스 보정 + AdaptiveScopeBoost +
  `indexing_leaf_label` 단일 의미 구 결합과 SD-NN-05 중첩 행 술어를 사용하는
  하이브리드 경로다. 모델이 없는 호스트에서는 결정론적 벡터 폴백을 응답 메타데이터에
  명시한다.
- `bench_pug_extract`는 `logis-pug`의 scraper HTML5 + `has_data_bearing_descendant`
  보호 경로를 사용하며, `cmd_shutdown`/`bench_shutdown`으로 상주 자원을 해제한다.
- Python 클라이언트는 fake JSONL 테스트 완료. 공식 점수는 업스트림 native scorer만 사용한다.
