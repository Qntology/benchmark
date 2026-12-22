---
doc_id: adr-0006-local-runtime-sds-hybrid
title: "ADR-0006: 자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토"
doc_type: decision
status: active
authority: normative
---

# ADR-0006: 자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토

> 작성일: 2026-12-21
> 범위: `logis-center`(`logis-llm`, `logis-sds`) + `louis-vision`(`lv-core` Qwen3.5, `lv-sds`)의 자체 LLM 런타임과 SDS(점수 동역학)를 벤치마크 에이전트·심판의 하이브리드 추론에 쓸 수 있는지 검토.
> 상태: **정적 코드·문서 검토**(실행 검증 아님). logis-center HEAD `28bdb2d`, louis-vision HEAD `1e243f6`.

## 0. 결론 요약

- **기술적으로 가능하다.** 두 저장소는 이미 로컬 LLM 런타임과 SDS 라우팅을 갖고 있고, 외부 API 없이 동작한다.
- **단, drop-in 은 아니다.**
  1. **OpenAI 호환 HTTP 서버가 없다** → 벤치마크 하네스(Python)에서 쓰려면 어댑터(`/v1/chat/completions`)가 필요하다.
  2. 모델이 commerce·trade·logistics·OCR 특화 → 일반 웹 에이전트/심판 품질은 **미검증**.
  3. 이 노트북: RTX 3050 Laptop **4GB VRAM**, 7.3GB RAM. README 게이트상 4B 라우팅은 어려울 수 있다.
  4. 두 저장소의 `premium-discount`/`louis-vision` 핀 리비전이 서로 다르다 → 합치려면 핀 통일 필요.
- **벤치마크별 가능성**: Mind2Web 2(텍스트, 가장 적합) > Minecraft(프로그램적 채점, LLM 심판 불필요) > Online-Mind2Web v2(VLM 필요) > OSWorld v2.1(KVM VM 필요, 이 노트북 불가).

## 1. 보유 자산 인벤토리

### 1.1 logis-center — `logis-llm`

| 항목 | 내용 |
| :--- | :--- |
| 런타임 | Candle 기반 `crates/logis-llm`. crate 설명: Qwen(2.5-VL·3·3.5·3-VL·4-Exp)·granite 생성 루프, 임베딩, KV 배치(VRAM·RAM·SSD), 어휘 잘라내기, GGUF Q4_K_M 변환, 토크나이저·채팅 템플릿·위치 임베딩. **"Tauri · DB 없음"** → headless로 쓸 수 있음 |
| 모델 | Qwen3 0.6B(~600MB Q8), Qwen3.5 2B(~2.0GB Q8+mmap), Qwen3.5-4B(~2.3GB Q4_K_M), embeddinggemma-2(768d, MRL 256d), `gemma_dense_patch_head`, Stanza(ONNX) |
| OpenAI 타입 | `crates/logis-llm/src/openai_types.rs`에 `ChatCompletionParameters` 등 타입이 있음. 단, **HTTP 서버 라우트는 없음**(`Router::new`·`axum::serve` 검색 0건) |
| SDS 라우팅 | `ModelManager::lang_route` → `lang_llm::route_verdict`가 게이트를 통과할 때만 4B로 보냄. 게이트: step contract / script / tokenizer fit / resources(GPU only, list_field·detail_field는 >6GB free RAM, VRAM에 4B 런타임 상주) / quality(SDS: 최근 4B pass rate ≥ Qwen3 pass rate −0.10 또는 ≥0.55) / session |
| SDS 원장 | `crates/logis-sds`: 스코프(팀·트랙·1차·2차 키)별 기준선·감쇠 형상·필드 거절·혼동·카테고리·공간 통계. `SDS_RECIPE = "sds-v4:..."`. `premium-discount-sds`를 사용하고 `premium_discount_distill::causal_distill`의 safe-learn 게이트도 연결 |
| headless | `apps/core`의 `logis-app`(모델 상주·LanceDB·스케줄러·검색, Tauri 없음)이 어댑터 기반 |
| 빌드 | Rust nightly 1.99.0(CI 핀), feature: `cuda`(기본)·`rocm`·`vulkan`·`metal`. README: "All inference, embedding, and storage are performed locally on the client, with no external API calls" |
| 핀 | `premium-discount` `39fa4f31…`, `louis-vision` `8f4cf10…` (`Cargo.toml`) |

### 1.2 louis-vision — `lv-core` / `lv-sds`

| 항목 | 내용 |
| :--- | :--- |
| Qwen3.5 엔진 | `crates/lv-core/src/qwen35.rs`: `QwenTier` = Nano08B·Base2B·Heavy4B, 2-Phase VLM OCR 어댑터, 2-tier HybridSnapshotCache, Q8_0 vs Q4_K_M 정밀도 선택기 |
| SDS | `crates/lv-sds`: `premium-discount-sds` 위의 Layer 0 제로네트워크 SDS facade(+audit·geometry·temporal), 선택적 Granite TTM-R3 Candle forecaster |
| 비전 | `lv-screen` 천공(K10·halo BFS)·AnchorBank·`lv-planar` readability gate·`VlmReadAdmission` 등(설계서 §2) |
| 핀 | `premium-discount` `05b61481…` (로컬 HEAD) |

### 1.3 핀 불일치 (통합 전에 해결해야 함)

| 저장소 | premium-discount rev | louis-vision rev |
| :--- | :--- | :--- |
| logis-center | `39fa4f31…` | `8f4cf10…` |
| louis-vision (로컬 HEAD) | `05b61481…` | self `3225c8a` |

같은 프로세스에서 두 크레이트를 함께 쓰려면 **단일 리비전**으로 통일해야 한다. Cargo는 서로 다른 git rev를 별도 크레이트 인스턴스로 컴파일할 수 있지만, 타입 불일치·이중 인스턴스·수식 중복을 피하려면 종합 설계 §6.1의 "단일 크레이트 인스턴스" 규율대로 `[patch]`로 하나의 rev를 강제하는 것이 맞다.

## 2. 하이브리드 추론 구조 (제안)

```
관측/문맥 → [천공·ROI] → [SDS 라우터] → [로컬 LLM tier] → [결정론 검증] → [SDS 원장]
```

1. **입력 정규화** — logis-center `select_perforated_document_text`(문서), louis-vision `lv-screen` 천공·`lv-planar` 가독성 게이트·`VlmReadAdmission`(화면).
2. **모델 라우팅(SDS)** — `lang_route`/`route_verdict`의 스코프·통과율·자원 게이트. 벤치마크용 스코프(예: `bench.mind2web2.judge.extract`)를 새로 정의하고 워밍업 기준선을 쌓는다.
3. **로컬 LLM 실행** — Qwen3.5 2B/4B. `ChatCompletionParameters` → `Qwen3_5GenerateModel::generate`(logis-llm) 또는 lv-core Qwen3.5 VLM.
4. **검증** — VerificationNode·`route_marks_v2`·SDS. LLM 출력은 결정론 검증 없이 점수로 인정하지 않는다.
5. **원장** — SDS 원장에 기록하고 라우팅이 관측 통과율로 적응.

**어댑터가 필요한 이유**: 벤치마크 하네스(Mind2Web 2는 Python OpenAI SDK)는 HTTP `/v1/chat/completions`를 호출한다. logis-center에는 그 서버가 없다. `logis-llm`의 `openai_types`를 받아 `generate()`로 넘기는 **새 headless 바이너리**(예: `logis-bench-serve`)를 만들면 된다. Mind2Web 2 `eval_runner.py:144`는 모델명 `o4-mini`를 하드코딩하므로 어댑터에서 alias하거나 한 줄을 설정값으로 바꿔야 한다.

## 3. 제약과 리스크

- **하드웨어**: RTX 3050 Laptop 4GB VRAM, 7.3GB RAM. README 게이트: GPU only, `list_field`/`detail_field`는 >6GB free RAM, 4B는 VRAM에 상주해야 함 → 이 노트북은 0.6B·2B 위주, 4B는 조건부.
- **빌드 비용**: Rust nightly 1.99.0 + CUDA/Vulkan. Windows host에는 cargo 1.97.1이 있으나 nightly 툴체인 요구 여부는 확인 필요.
- **품질**: commerce/trade/logistics·OCR용으로 조정된 모델. 일반 웹 검색 에이전트·심판으로의 품질은 **미검증**. 먼저 소규모 평가 필요.
- **공식 비교 가능성**: 로컬 심판 점수는 공식 리더보드 점수가 아니다(공식은 o4-mini 계열 심판). 로컬은 개발 루프용, 공식 점수는 별도 보존.
- **SDS 스코프 오염**: 기존 `logis-sds` 스코프·recipe(`sds-v4`, `zena-sds-v1` 등)에 벤치마크 키를 섞지 말고 새 스코프를 만든다.
- **데이터 게이트**: Mind2Web 2 HF 데이터셋(`osunlp/Mind2Web-2`)은 gated(auto) — 현재 401. 저장소에는 dev eval 스크립트 10개만 있고 task CSV·전체 130개 스크립트는 없다.

## 4. 가능한 벤치마크 리스트업

| 벤치마크 | 현재 상태 | 자체 LLM 런타임 적합도 | 판정 | 비고 |
| :--- | :--- | :--- | :--- | :--- |
| **Mind2Web 2** | 저장소 clone·`uv sync` 완료(`1fcbfda`), dev eval 스크립트 10개, HF 데이터셋 gated | ★★★ 텍스트 LLM이면 심판·에이전트 모두 가능 | **1순위. dev 10과제 파일럿 가능** | 공식 130과제 dataset 접근 필요, `o4-mini` 모델명 패치 |
| **Minecraft** | 설계만. MC-01..12 전부 `not_claimed` | ★★★ 심판 LLM 불필요(프로그램적 L1). vision_only 정책은 louis-vision | 설계상 가능, 구현 선행 | 3D 천공·courseChain·VocabPlan |
| **Online-Mind2Web v2** | 설계만 | ★★ VLM 필요(WebJudge가 스크린샷 판독). lv-core Qwen3.5 VLM 가능성 | 조건부 | 라이브 웹·CAPTCHA, WebJudge-7B는 24GB GPU 권장 |
| **OSWorld v2.1** | 설계만 | ★★ CUA VLM 필요. 채점은 Python 결정론 | **이 노트북 불가** → Linux/KVM 호스트 | 최소 12 vCPU·28–32GB, 8워커 40–48 vCPU |
| 내부 CNN/CL-SD/CL-OVF/BM-SD/LV-VNN | 일부 구현(CNN-36/43/44/48 등) | LLM 불필요 | 즉시 가능(구현된 일부) | 44개 CNN `not_claimed` |

### 4.1 사용자가 지정한 순서 기준 권장 판정

1. **Mind2Web 2** — 텍스트 LLM만으로 심판·에이전트가 가능해 자체 런타임과 가장 궁합. 단 공식 전체는 HF 데이터 접근 필요.
2. **Online-Mind2Web v2** — VLM이 필수라 louis-vision Qwen3.5 VLM 또는 별도 VLM이 필요. 라이브 웹·차단 이슈.
3. **OSWorld v2.1** — KVM VM(최소 12 vCPU·28–32GB)이 이 노트북에 안 맞음. 원격 Linux/AWS 필요.
4. **Minecraft** — LLM 심판 없이 프로그램적 채점이 가능해 자체 런타임 의존이 가장 낮음(단 구현 전).

## 5. 권장 다음 단계

1. **핀 통일** — `premium-discount`·`louis-vision` 단일 rev 결정.
2. **`logis-bench-serve` 어댑터** — `logis-app`/`logis-llm`로 `/v1/chat/completions`(필요 시 `/v1/models`)를 노출하고, Qwen3.5 2B로 curl 스모크.
3. **Mind2Web 2 dev 10과제** — 예시 답변(`answers/example`, 3과제)으로 평가 러너 스모크 → 자체 에이전트 답변 생성 → 로컬 심판 baseline.
4. **SDS 스코프 추가** — `bench.mind2web2.*` 스코프로 pass rate 기록·라우팅.
5. **공식 점수 분리** — 로컬 심판(개발)과 공식 심판(리더보드) 결과를 별도 필드로 보존.

## 6. 검증 경계

- 이 검토는 정적 코드·문서 읽기 기준이며, 자체 LLM 런타임을 실제로 빌드·실행해 벤치마크 점수를 측정한 것이 아니다.
- logis-center·louis-vision 저장소는 수정하지 않았다.
- 외부 벤치마크 하네스(OSWorld v2.1 / Online-Mind2Web v2 / Mind2Web 2 전체)는 아직 미구현이다. Mind2Web 2 저장소·uv·patchright Chromium만 설치된 상태다.
