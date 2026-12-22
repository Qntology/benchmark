---
doc_id: rust-pin-and-adapter-contracts
title: Rust pin and adapter contracts
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L0_PRECOND, L4_INTERNAL_SCENARIO]
contracts_bound: [contracts/rust_pin_manifest_v1.json, contracts/project_routing_v1.json, contracts/adapters/logis_center_v1.json, contracts/adapters/louis_vision_v1.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---

# Rust 핀·어댑터 계약 (2026-12-22)

## 1. 실효 핀

`contracts/rust_pin_manifest_v1.json`가 세 저장소의 실제 HEAD와 Cargo.toml
`rev`를 기록한다. 핀은 자동으로 올리지 않는다. 드리프트는 L0 게이트 신호다.

| 소비 workspace | 의존 | 핀 | 현재 HEAD 대비 |
| :--- | :--- | :--- | ---: |
| logis-center | premium-discount | `39fa4f31` | 29 commits behind |
| logis-center | louis-vision | `8f4cf10` | 19 commits behind |
| louis-vision / apps/vision | premium-discount | `05b61481` | 3 commits behind |
| premium-discount/apps | louis-vision | `3225c8a6` | 6 commits behind |

검증:

```powershell
python scripts/verify_project_pins.py
```

## 2. 구현된 benchbridge_v1 어댑터

| 프로젝트 | 바이너리 | 명령 |
| :--- | :--- | :--- |
| logis-center | `target/release/logis-center-bench-adapter.exe` | `bench_capabilities`, `bench_search_scope`(BM25 probe), `bench_perforate_text` |
| louis-vision | `target/release/louis-vision-bench-adapter.exe` | `bench_capabilities`, `bench_embed_text`, `bench_embed_image`, `bench_embed_score`, `bench_perforate_text`, `bench_sandbox_step`(minecraft_like probe) |

- logis-center 검색은 caller-provided documents 또는 내장 scope corpus에 대한
  BM25 probe다. LanceDB 전체 앱 검색을 대체하지 않는다.
- louis-vision 임베딩은 `BENCH_LOUIS_VISION_MODEL` 또는 `PD_MODEL_DIR`가 있으면
  실제 GemmaEmbedder를 쓰고, 없으면 `deterministic_768`을 명시적으로 보고한다.
- 두 어댑터 모두 `bench_capabilities`·라운드트립 테스트를 갖는다.
- premium-discount는 기존 `premium-discount-app.exe` JSONL을 유지한다.

## 3. L0 가드

- `tier0_airgap`: Tier 0 루트/크레이트에 lv-*/lancedb/reqwest 의존이 없고
  금지 디렉터리가 없어야 한다.
- `rust_pins`: 위 핀 매니페스트와 실제 HEAD/Cargo.toml/드리프트가 일치해야 한다.
- `rust_adapters`: 두 release 어댑터 바이너리가 존재해야 한다.
- premium-discount 자체에도 `crates/premium-discount-vision-eval/tests/check_tier0.rs`
  회귀 테스트를 추가했다.

## 4. 임베딩·DOM 계약 차이

세 프로젝트가 `google/embeddinggemma-2`(768d, MRL 256d)를 공유하지만 실행
모드는 다르다. `rust_pin_manifest_v1.json`의 `embed_contract`에 다음을 기록한다.

- premium-discount: desktop F32 fallback, htmlparser2 비-HTML5 트리
- logis-center: tiered text pyramid, scraper HTML5 트리
- louis-vision: canonical full, scraper HTML5(선택적 html-pug)

이 차이를 무시한 채 벡터를 섞지 않는다.