# logis-center × 벤치마크 연결 설계 (2026-12-21)

> **2026-12-22 구현 업데이트**: `apps/bench-adapter` JSONL 어댑터를 추가했다.
> `bench_capabilities`·`bench_perforate_text`·`bench_search_scope`(BM25 probe)
> 구현·테스트·release 빌드 완료. 계약 `contracts/adapters/logis_center_v1.json`
> 상태 `implemented`. 전체 LanceDB 앱 검색은 후속 과제다.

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
| Mind2Web 2 | **주**: 자연어 검색·스코프 | `MW2-RUST-01` | LE-04 | planned |
| Online-Mind2Web v2 | 장문 천공 | `OMW-RUST-03` | LE-03 | planned |
| OSWorld v2.1 | 문서 천공 | `OSW-RUST-03` | LE-03 | planned |
| OSWorld-local | – (미배선) | – | – | – |
| Minecraft | – (미배선) | – | – | – |

task 예시:

- Mind2Web 2: `ad_patent`, `buy_monitor`, `find_parks`, `llava_commit`, `yu_lineage`
- Online-Mind2Web: `ade4c09a…`(Flightaware 요금제 비교), `b320c68b…`(ign 젤다 공략)
- OSWorld v2.1: instruction gated — task-level 매칭 불가

## 3. 어댑터 계약 (`LogisCenterBridge`, planned)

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

## 4. 검증 계획 (빌드 가능해지면)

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

## 6. 현재 차단

- `logis-center-bench-adapter.exe` Rust binary 미구현 (`status: planned`).
- CUDA 빌드 중이지만 logis-center 어댑터 빌드는 아직.
- Python 클라이언트 `LogisCenterBridge`는 구현·fake JSONL 테스트 완료.
