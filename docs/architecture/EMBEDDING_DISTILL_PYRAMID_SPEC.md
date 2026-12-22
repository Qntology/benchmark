---
doc_id: embedding-distill-pyramid-spec
title: Multimodal embedding, synthetic distillation and pyramid logic
doc_type: architecture
status: active
authority: normative
contracts_bound: [contracts/capability_taxonomy_v1.json, contracts/distill_isolation_v1.json, contracts/project_routing_v1.json]
rust_crates_bound: [premium-discount, louis-vision, logis-center]
---

# Multimodal Embedding, Distillation & Pyramid Specification

세 Rust 프로젝트가 공유하는 embeddinggemma-2 공간, 합성 증류 헤드, 천공·피라미드 로직, 벤치마크 시나리오 매칭의 정준 명세.

이 문서는 `premium-discount`·`louis-vision`·`logis-center`가 공유하는
`google/embeddinggemma-2` 임베딩 모델의 사용법, 합성 증류, 피라미드 로직을
코드 근거로 정리하고 벤치마크 테스트 시나리오와 매칭한 것이다.

검토 스냅샷: `premium-discount@7125028`, `louis-vision@1e243f6`, `logis-center@28bdb2d` (2026-12-22).

## 1. 한 장 요약

- 임베딩 모델은 세 프로젝트 모두 **`lv-core::gemma_embed::GemmaEmbedder` 한 구현**을 쓴다.
  모델 ID는 `google/embeddinggemma-2`, 출력 **768d**, **MRL 256d**, 최대 **8,192 토큰**.
- 임베딩은 텍스트 전용이 아니다. 텍스트·이미지·비디오 프레임·오디오(16 kHz)·
  촉각 곡률·진동 스펙트럼이 같은 768d 공간에 들어간다 (`GemmaPart`).
- 역할은 `Query`·`Document`·`Similarity`·`FactCheck` 4종이고, 각각 고정 prompt prefix를 쓴다.
  질의는 `Role::Query`, 저장 원문은 `Role::Document`다.
- `EmbedMode::CanonicalFull`(정준 전체 경로)와 `LocalPerforated`(512토큰 초과 장문을
  문단 고정+확장으로 천공)가 있다. `EmbedIntent::CanonicalShared`는 항상 전체 경로다.
- **"피라미드"는 코드에서 두 종류다.** (1) 가중치 양자화 정밀도 피라미드
  (`tiered_text_pyramid`, `vision_tiered`, `audio_tiered`) (2) `lv-spatial`의
  1:2:4 공간 vision pyramid. logis-center의 "문제를 쪼개는" 동작은 이 둘이 아니라
  `lang_route`의 단계별 LLM 파이프라인이다.
- **합성 증류**는 base 임베딩 모델을 다시 학습하는 것이 아니다. 임베딩 특징 위에 얹는
  경량 학생 헤드(`GemmaDensePatchHead`, MCDH-X, MCTH-X 등)와 합성 샤드(MCD1/MCT1)의 폐루프다.
- `logis-center`는 GPU 기본 로드에서 `tiered_text_pyramid` + vision/audio tiered를
  실제로 사용한다. `premium-discount`의 기본 `quant=auto`는 desktop F32 / mobile Q8_0이며,
  4계층 피라미드는 실측 불변식(코사인 0.999)을 못 지켜 **기본 채택되지 않았다**.

## 2. 공통 임베딩 계약 (`lv-core`가 단일 원천)

근거: `louis-vision/crates/lv-core/src/gemma_embed.rs`

| 항목 | 값 | 위치 |
| :--- | :--- | :--- |
| 모델 | `google/embeddinggemma-2` | `MODEL_ID` :54 |
| 출력 차원 | 768 | `OUTPUT_DIM` :55 |
| MRL 최소 차원 | 256 | `MRL_256_DIM` :56 |
| 최대 입력 | 8,192 토큰 | `MAX_INPUT_TOKENS` :57 |
| 장문 천공 기준 | 512 토큰 | `LONG_DOC_PERFORATE_THRESHOLD` :87 |
| 역할 | Query, Document, Similarity, FactCheck | `Role` :94–100 |
| 실행 모드 | CanonicalFull, LocalPerforated, Auto | `EmbedMode` :177 |

`EmbedMode::Auto`는 `EmbedIntent`로 고른다.

- `CanonicalShared`: 서버 제출·정준 원장·짧은 질의·작은 크롭 → 항상 `CanonicalFull`.
- `LocalExplore`: 로컬 탐색·화면/비디오 감시·오디오 구간·장문 초안 → 조건부 `LocalPerforated`.
- 천공은 코사인을 `|Δpeak| 0.16`까지 옮길 수 있어 서버·원장 벡터와 섞으면 안 된다.
  그래서 `LocalPerforated`는 SDS scope에 `+perf` 접미사를 붙인다.

호출 지점:

- `premium-discount/apps/core/src/embeddinggemma.rs` — 앱 어댑터(상주 정책, `SymmetricGemmaEmbedder`).
- `louis-vision/crates/lv-core/src/gemma_embed.rs` — `GemmaEmbedder` 본체.
- `logis-center/crates/logis-llm/src/models/embedding.rs` — `GemmaEmbedder` 래퍼.

## 3. `premium-discount` — 평가 제출·검색의 임베딩

### 3-1. 어디에 쓰나

- 제출: `욕설 필터 → 임베딩 → L2 정규화 → 계약 검사 → 원문 해시 → 전송`
  (`apps/core/README.md` §1).
- 검색: 질의를 임베딩해 로컬/서버 벡터 검색에 사용.
- 계약: 768차원, L2 norm ≈ 1 (`apps/core/src/embedding.rs:6`, `check_contract`).

### 3-2. 입력 규칙 (매우 중요)

`apps/core/README.md:28–31`

- 저장 원문: `title: none | text: ` 접두어 + `Role::Document`.
- 검색 질의: `task: search result | query: ` 접두어 + `Role::Query`.
- 서버로 보내는 `text`·`text_hash`에는 접두어를 붙이지 않는다. 해시는 사용자 원문 기준.

### 3-3. 모달리티·상주

- 텍스트 백본 외 비전 타워(이미지·비디오 프레임)와 오디오 타워(16 kHz)를 지연 로드한다.
- 입력 임베딩 표(262,144 × 512)는 파일 mmap, 필요한 행만 읽는다.
- `PD_MODALITIES=auto|text`로 타워 로드를 제어한다.

### 3-4. 양자화 / 피라미드

- `apps/core/src/lib.rs:25–29`의 `quant::pyramid_v1()`은
  `lv_core::quant::QuantRecipe::tiered_text_pyramid()`를 부른다.
- 레시피(`lv-core/src/quant.rs:378`):
  - Tier 2 `Q8_0`: layer 0 + 전역 어텐션 5·11·17·23의 전 투영 + 전 층 PLE
  - Tier 3 `Q6_K`: 나머지 슬라이딩 층의 attention(q,k,v,o) + MLP down
  - Tier 4 `Q4_K`: 나머지 슬라이딩 층의 MLP gate/up
  - F32 고정: RMSNorm, `layer_scalar`, 출력 투영(512→768), PLE 전역 투영, 입력 임베딩 표
- **그러나 `premium-discount`의 기본은 피라미드가 아니다.**
  `apps/core/README.md:89` — `quant=auto`는 desktop F32, mobile Q8_0.
  `docs/DEVLOG_2026-11.md:939` — 4계층 피라미드는 최소 코사인 0.996975로
  0.999 불변식을 못 지켜 채택하지 않았다.
- 가드(`crates/premium-discount-quant/src/pyramid.rs:1–9`):
  - 원본 BF16/F16/F32에서 **1회만** 양자화(이중 양자화 금지)
  - `tie_word_embeddings=true`면 임베딩 행을 물리 삭제하지 말 것(runtime `TrimmedHead` view)
  - 입력 폭이 block_size 배수인지 preflight

### 3-5. 합성 증류

`crates/premium-discount-distill`과 `tools/distill/`이 담당한다.

| 헤드 | 파라미터 | 특징 |
| :--- | ---: | :--- |
| `GemmaDensePatchHead` | 5,913,600 | 768d, 3×3 average pooling blur/checkerboard 보정, Masked Partial DWConv3x3, NormWatchdog |
| `PdEvalNavHead` | 4,328,960 | 잔차 polarity/condition 보정 |
| `ReflexGmoHead` | 197,376 (+KPM2) | 256d MRL 기반 + scoped Koopman bilinear step |
| `MCDH-X` | 5,916,672 | MetaCheckpointDistillHead-Cross, 3 blocks, input 1536 → output 768 |
| `MCTH-X` | 2,777,088 | MetaCourseTrajectoryHead-Cross, 2-layer gated-delta, max 10 steps |

합성 샤드·트레이너:

- `tools/distill/train_mcdh_mcth.py` — MCDH-X/MCTH-X exact-manifest trainer
- `tools/distill/meta_recursive_synth.py` — 숫자 슬롯 JSONL에서 Slot-V/Slot-X 공생 드롭아웃,
  V-STaR 네거티브 가지로 MCD1/MCT1 재귀 샤드 생성
- `tools/distill/meta_shard_io.py`, `q8_cache.py`, `meta_heads_v1.json`
- `premium-discount-distill`의 `MCD1`/`MCT1` 샤드, `Q8M1` 캐시, MRL 256d F64 unit 정규화

즉 "합성 증류"는 임베딩 모델 자체를 다시 학습하는 것이 아니라,
**임베딩 특징 위의 경량 헤드를 합성 데이터로 학습**하는 것이다.

## 4. `louis-vision` — 임베딩 모델 구현 원천

- `crates/lv-core/src/gemma_embed.rs`가 `GemmaEmbedder`의 단일 구현이다.
- 멀티모달 입력: 텍스트·이미지·비디오 프레임·오디오·촉각 곡률·진동 4 kHz.
  `lv-core/tests/multimodal_tactile_scenarios.rs`가 5개 모달리티를 검증한다.
- `crates/lv-agent/src/embed_scorer.rs`: 768d `GemmaEmbedder`로 축 anchor(양성·편견·반대)
  코사인 마진을 계산한다(`EmbedAxisScorer`).
- `apps/vision/crates/sandbox-runtime/src/embedding.rs`:
  `GemmaEmbedder` + `premium_discount_distill::heads::GemmaDensePatchHead`를
  `TextEmbedder`/`ImageEmbedder`에 연결한다.

양자화 기본값:

- `lv-core/src/quant.rs:493–501` — `QuantSetting::Auto`는 desktop에서 `Off`(F32),
  android/ios에서만 Q8_0. `Tiered`는 명시적으로 골라야 한다.
- `GemmaLoadOptions::cpu_packed()`는 Q8_0 uniform + `Kernel::CpuPacked`.
- 타워 계획: `vision_tiered`(layer 0 F32, attention Q8_0, gate/up Q4K, down Q6K,
  KQuantWeightedLs), `audio_tiered`(layer 8 F32, attention/LightConv Q8_0, FFN Q5K/Q6K).
- `lv-spatial/src/pyramid.rs`의 **공간 피라미드**(1:2:4, L1 ≤ 256 tokens)는
  양자화 피라미드와 무관한 vision localization 구조다.

합성 증류 자산: `tools/distill/` (예: `distill_patch_head_tipsv2.py`,
`distill_qwen35_kopsd_local.py`, `distill_wan21_from_wan22_teacher.py`,
`ess_guarded_knots_ties.py`, `merge_vha_knots_kmix.py`).
`SyntheticData/relational`은 N:N 합성 문서·질의 평가 데이터다.

## 5. `logis-center` — 임베딩 + 단계별 LLM 파이프라인

### 5-1. 임베딩

- `crates/logis-schema/src/embed_space.rs`: `EMBED_DIM=768`, `MRL_DICT_DIM=256`,
  `EMBED_SPACE_TAG="gemma2-distill-768-v1"`.
- `crates/logis-llm/src/models/embedding.rs`: `lv_core::gemma_embed::GemmaEmbedder` 래퍼.
- 사용처: 청크 인덱싱·검색(768d, MRL 256d), 무역 문서 분류의
  `embeddinggemma-2` dense patch scan × text anchor cosine, 문서 vision.
- `crates/logis-vision-doc/src/doc_vision/mod.rs`: `GemmaDensePatchHead`(증류 헤드) 또는
  Option-A `GemmaTowerProbe` 폴백.

### 5-2. 양자화 (여기서는 피라미드가 실제 기본)

`crates/logis-llm/src/models/embedding.rs:58–82`의 `default_load_options`:

- **CPU**: `GemmaLoadOptions::cpu_packed()`(Q8_0 uniform + CpuPacked) +
  vision Q8_0 + audio tiered.
- **GPU**: `QuantRecipe::tiered_text_pyramid()` + `Kernel::Dequant` +
  vision tiered + audio tiered.

`logis-center`의 `apps/core/tests/it/pyramid_quant.rs`는
`premium_discount_quant::kquant`의 블록 인코더와 SigLIP2 정밀도 계획·지문을 검증한다.

### 5-3. "한 번에 판단하지 않고 쪼개는" 구조 (`lang_route`)

`readme.md:294–299`의 파이프라인:

```
Commerce: PUG 변환 → 페이지 분류 → 필드 추출 → 합성(Synthesis) → 음역(Translit)
          → 청크 + sparse 인덱싱
Trading:  PDF 분할 → 문서 분류 → Heatmap → Crop → 정밀 추출 → Grounding 검증
```

각 LLM 스텝은 `lang_route()`로 모델을 고른다.

- Qwen3 0.6B — list/detail 필드 추출, 페이지 분류, 행동 구조화 (매 task)
- Qwen3.5 2B — 정밀 추출, 음역 폴백, 문서 분류 tie-break
- Qwen3.5-4B — 다국어 음역, 합성, 검증, 필드 추출 (on demand, 12 core languages)
- 게이트: 스텝 계약(`search.commerce_verify`는 Qwen3 고정), 스크립트, 토크나이저,
  리소스(VRAM/RAM), SDS 품질, 세션.
- 결과는 `{track}.lang4b_pass.{step}` vs `{track}.qwen3_pass.{step}`로
  `score_dynamics`에 기록되어 라우팅이 관측 품질에 적응한다 (`readme.md:354–368`).

**주의:** 이 "문제를 작게 쪼개는" 구조는 `pyramid`라는 이름의 모듈이 아니라
단계별 파이프라인 + 스텝 라우팅이다. 임베딩은 이 단계들 중
인덱싱/검색·문서 분류·vision에서 입력 특징으로 쓰인다.

## 6. 합성 증류 정리 — 누가 무엇을 소비하나

| 프로젝트 | 증류 자산 | 소비/역할 |
| :--- | :--- | :--- |
| `premium-discount` | `premium-discount-distill`: GemmaDensePatchHead, PdEvalNavHead, ReflexGmoHead, MCDH-X, MCTH-X | 평가·내비게이션·코스 체크포인트 헤드 |
| `louis-vision` | `premium_discount_distill::heads::GemmaDensePatchHead`; `tools/distill/*` | sandbox-runtime의 vision embedder, VHA 등 |
| `logis-center` | `premium_discount_distill::heads::candle_runtime::GemmaDensePatchHead`; `SyntheticData`/`synthetic_eval` | `logis-vision-doc` 문서 vision, 합성 평가 |

헤드의 출력은 공유 임베딩 공간과 이어진다(예: `MCDH_OUTPUT_DIM=768`,
`GemmaDensePatchHead` in/out 768). 그래서 **임베딩 계약(차원·역할·천공)이 바뀌면
증류 헤드·캐시·SDS scope도 같이 바뀌어야 한다**.

## 7. "피라미드" 용어 분해

| 이름 | 뜻 | 코드 |
| :--- | :--- | :--- |
| `tiered_text_pyramid` | 텍스트 백본 4계층 정밀도(Q8_0/Q6_K/Q4_K, 나머지 F32) | `lv-core/src/quant.rs:378` |
| `vision_tiered` | vision tower: layer0 F32, attention Q8_0, gate/up Q4K, down Q6K | `lv-core/src/quant.rs:84` |
| `audio_tiered` | audio Conformer: layer8 F32, attention/LightConv Q8_0, FFN Q5K/Q6K | `lv-core/src/quant.rs:111` |
| `lv-spatial::pyramid` | 1:2:4 multi-rate 공간 vision grid (양자화 아님) | `lv-spatial/src/pyramid.rs:1` |
| `lang_route` 단계 | LLM 판단을 여러 스텝으로 쪼개는 파이프라인 (모듈명 pyramid 아님) | `logis-center/readme.md:294–299`, `:354–368` |

## 8. 코드 ↔ 설계 문서 정합성 체크 (2026-12-21)

### 일치

- 모델 ID·768d·MRL 256d·8,192 토큰: `lv-core`와 `logis-center` 상수 일치.
- 역할·prompt prefix·`EmbedMode`: 세 프로젝트 모두 `lv-core` 것을 재수출/사용.
- `tiered_text_pyramid` 레시피: `lv-core`에 존재, `premium-discount` `pyramid_v1()`이 재수출,
  `logis-center` GPU 기본 로드가 실제 사용.
- MCDH-X `5,916,672` = `5,898,240 + 18,432`; MCTH-X `2,777,088` = `2,764,800 + 12,288`.
- `GemmaDensePatchHead`는 `premium-discount-distill`에서 한 번 정의되고
  `louis-vision`·`logis-center`가 같은 crate를 소비.
- task catalog 수치: 10 / 300 / 108(offline 82) / 12 / legacy 369 —
  `scripts/check_task_coverage.py` 통과.

### 불일치·주의 (문서에 "사실"로 쓰면 안 되는 것)

1. **`premium-discount` 기본 양자화는 피라미드가 아니다.** `quant=auto` → desktop F32,
   mobile Q8_0. `DEVLOG_2026-11.md:939`가 4계층 피라미드 미채택(0.996975 < 0.999)을 기록.
   "premium-discount 임베딩은 피라미드 양자화된다"고 쓰면 틀린다. "선택 레시피로 존재"가 맞다.
2. **`lv-core` 기본도 Auto=Off(desktop).** `tiered`는 명시 설정에서만 켜진다.
3. **pin 불일치.** `logis-center/Cargo.toml:67,72,79`:
   `premium-discount@39fa4f31`(main보다 32커밋 뒤), `lv-core@8f4cf10`(20커밋 뒤).
   `louis-vision/Cargo.toml:54,59`: `premium-discount@05b61481`(6커밋 뒤).
   같은 소스 계열이지만 HEAD와 동일하다고 단정하면 안 된다. 임베딩·양자화 관련
   diff 확인 후 pin 갱신 여부를 결정해야 한다.
4. **"피라미드 로직" = task decomposition 이 아니다.** 코드의 `pyramid`는 양자화 또는
   공간 vision grid다. logis-center의 단계 분해는 `lang_route`·파이프라인이다.
5. **합성 증류 ≠ base embedding 재학습.** base는 `google/embeddinggemma-2`이고,
   합성 증류는 그 위의 경량 헤드다.
6. 검토 스냅샷의 `logis-center` HEAD는 `28bdb2d`이며, 실행 기준은 `contracts/rust_pin_manifest_v1.json`을 따른다.

## 9. 벤치마크 테스트 시나리오 매칭

### 9-1. suite별 매칭

| suite | 공식 채점 | 임베딩/증류/피라미드의 관여 | 주의 |
| :--- | :--- | :--- | :--- |
| Mind2Web 2 (dev 10) | Agent-as-a-Judge VerificationNode | 검색 질의·문서 임베딩, 장문 천공, 증류 코퍼스/헤드 | 공식 채점은 LLM 심판. 임베딩 유사도는 보조 진단 |
| Online-Mind2Web v2 (300) | WebJudge(VLM) | 스크린샷·상태 임베딩, anchor scoring(`lv-agent::embed_scorer`), 천공 | 공식 채점은 VLM |
| OSWorld v2.1 (108) | VM 상태 체크포인트 | task class gated. no-VM이라 공식 실행 안 함 | catalog만 반영 |
| OSWorld-local OSWL-01..07 | internal_scenario | 아래 9-2 | 공식 OSWorld task 아님 |
| Minecraft MC-01..12 | programmatic L1 | 임베딩 특화 아님 (설계만) | not_claimed |

### 9-2. OSWorld-local 시나리오 ↔ `premium-discount` 로직

| 시나리오 | 관련 임베딩/로직 | 비고 |
| :--- | :--- | :--- |
| OSWL-01 evaluation submit | `cmd_submit_evaluation` → 필터 → `Role::Document` 임베딩 → L2 정규화 → 768d 계약 → 전송 | 현재 `staging write failed: 액세스 거부`로 blocked |
| OSWL-02 offline queue | outbox 저장·재연결 flush. 제출 임베딩 계약은 OSWL-01과 같은 경로 | 별도 임베딩 로직 없음 |
| OSWL-03 local/merged search | 검색 질의 `Role::Query` 임베딩 → 로컬/원격 벡터 검색 | Query prompt prefix 필수 |
| OSWL-04 QR login/session | 인증·세션. 임베딩 무관 | — |
| OSWL-05 missing model | 모델 없음 → `not_ready`; 임베딩 모델 로드 실패 경로 | — |
| OSWL-06 UI submit flow | OSWL-01과 같은 제출 파이프라인을 UI로 실행 | — |
| OSWL-07 Tauri IPC/session | IPC·세션 복원. 임베딩 무관 | — |

### 9-3. 매칭 원칙

- `primary_metric`은 항상 공식 scorer의 지표명. 임베딩 유사도는 진단 보조에만 쓴다.
- 공식 task ID와 `OSWL-*`를 섞지 않는다. `OSWL`은 `official:false` /
  `scoring_mode: internal_scenario`다.
- 천공(`LocalPerforated`) 벡터는 `CanonicalShared` 서버/원장 벡터와 섞지 않는다.
- task catalog에 없는 gated task를 "반영됨"이라고 쓰지 않는다 (`TASK_COVERAGE_CHECK.md`).
