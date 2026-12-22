# louis-vision × 벤치마크 연결 설계 (2026-12-21)

> **2026-12-22 구현 업데이트**: `apps/vision/crates/bench-adapter` JSONL
> 어댑터를 추가했다. `bench_capabilities`·`bench_embed_text`·
> `bench_embed_image`·`bench_embed_score`·`bench_perforate_text` 구현·테스트·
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
| Online-Mind2Web v2 | **주**: 스크린샷 임베딩·키프레임 | `OMW-RUST-01` | LE-01 | planned |
| Mind2Web 2 | 문서 천공·임베딩 | `MW2-RUST-02` | LE-03 | planned |
| OSWorld v2.1 | vision ROI·키프레임 | `OSW-RUST-01` | LE-01 | planned |
| OSWorld-local | 공유 `lv-core` 임베딩 의존 | `OSWL-RUST-02` | LE-03/04 | implemented_shared_dependency |
| Minecraft | 공간 vision 피라미드 | `MC-RUST-01` | LE-01 | design_only |

task 예시 (catalog의 실제 task_id):

- Online-Mind2Web: `b7258ee0…`(Gamestop 위치·시간), `824eb7bb…`(Kohls 최저가),
  `92a3d423…`(CarMax Tesla), `b320c68b…`(ign 젤다 공략)
- Mind2Web 2: `ad_patent`, `buy_monitor`, `find_parks`, `yu_lineage`
- OSWorld-local: `OSWL-01`(submit), `OSWL-03`(local/merged search), `OSWL-06`(UI submit)

## 3. 어댑터 계약 (`LouisVisionBridge`, planned)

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

## 4. 검증 계획 (빌드 가능해지면)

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

## 6. 현재 차단

- `louis-vision-bench-adapter.exe` Rust binary 미구현 (`status: planned`).
- CUDA dev 빌드는 완료됐지만(OSWL-01 passed) `louis-vision` 어댑터 빌드는 아직.
- Python 클라이언트 `LouisVisionBridge`는 구현·fake JSONL 테스트 완료.
