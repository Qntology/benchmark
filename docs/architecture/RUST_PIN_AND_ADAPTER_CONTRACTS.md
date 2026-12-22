---
doc_id: rust-pin-and-adapter-contracts
title: Rust pin and adapter contracts
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L0_PRECOND, L3_APP_HARNESS]
contracts_bound: [contracts/rust_pin_manifest_v1.json, contracts/project_routing_v1.json, contracts/adapters/logis_center_v1.json, contracts/adapters/louis_vision_v1.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---

# Rust 핀·어댑터 계약 (2026-12-23)

## 1. 실효 핀

`contracts/rust_pin_manifest_v1.json`가 세 저장소의 실제 HEAD와 Cargo.toml
`rev`를 기록한다. 핀은 자동으로 올리지 않는다. 드리프트는 L0 게이트 신호다.

| 소비 workspace | 의존 | 핀 | 현재 HEAD 대비 |
| :--- | :--- | :--- | ---: |
| logis-center | premium-discount | `71250282` | 1 commit behind `e98c91a0` |
| logis-center | louis-vision | `40c43e2f` | 1 commit behind `799b398b` |
| louis-vision / apps/vision | premium-discount | `71250282` | 1 commit behind `e98c91a0` |
| premium-discount/apps | louis-vision | `40c43e2f` | 1 commit behind `799b398b` |

어댑터 작업 커밋으로 세 저장소의 HEAD가 각각 한 커밋씩 전진했다. Cargo.toml의
`rev` 핀은 직전 검토 HEAD(`71250282` / `40c43e2f`)에 남아 있고, 이 차이는
`drift_commits=1`로 명시한다. 새 premium-discount 커밋은 핀 검증·워크스페이스
메타데이터만 바꾸며, louis-vision·logis-center 커밋은 어댑터 변경이다. 현재
로컬 HEAD는 premium-discount `e98c91a0`, louis-vision `799b398b`,
logis-center `8dcf6287`이다. `verify_project_pins.py`는 manifest의 HEAD·pin·drift를
실제 Git 상태와 대조해 통과해야 한다.

`logis-center/Cargo.toml`에는 명시적 `[patch."https://github.com/Qntology/premium-discount"]`
로컬 sibling overlay가 있다. `louis-vision@40c43e2f`가 자신의 매니페스트에 기록한
과거 premium rev가 workspace 직접 핀과 두 벌로 링크되지 않게 하기 위한 것이며,
원격 git rev 핀은 그대로 권위 있다. `verify-pins.py`는 이 블록만 허용하고,
다른 교차 저장소 로컬 path는 계속 차단한다.

검증:

```powershell
python scripts/verify_project_pins.py
```

## 2. 구현된 benchbridge_v1 어댑터

| 프로젝트 | 바이너리 | 명령 |
| :--- | :--- | :--- |
| logis-center | `target/release/logis-center-bench-adapter.exe` | `bench_capabilities`, `bench_search_scope`(하이브리드 스코프 검색), `bench_perforate_text`, `bench_pug_extract`, `cmd_shutdown`/`bench_shutdown` |
| louis-vision | `target/release/louis-vision-bench-adapter.exe` | `bench_capabilities`, `bench_embed_text`, `bench_embed_image`, `bench_embed_score`, `bench_perforate_text`, `bench_sandbox_step`(minecraft_like probe) |

- logis-center 검색은 Mrl256Bank + CSLS 허브니스 보정 + AdaptiveScopeBoost +
  `indexing_leaf_label` 단일 의미 구 결합과 SD-NN-05 중첩 행 술어를 사용한다.
  모델이 없는 호스트에서는 결정론적 벡터 폴백을 응답 메타에 명시하며 LanceDB
  전체 앱 검색을 대체하지 않는다.
- louis-vision 임베딩은 `BENCH_LOUIS_VISION_MODEL` 또는 `PD_MODEL_DIR`가 있으면
  실제 GemmaEmbedder를 쓰고, 없으면 `deterministic_768`을 명시적으로 보고한다.
- 두 어댑터 모두 `bench_capabilities`·라운드트립 테스트를 갖고
  `cmd_shutdown`/`bench_shutdown`으로 상주 임베더·런타임 상태를 즉시 해제한다.
- premium-discount는 기존 `premium-discount-app.exe` JSONL을 유지한다.

## 3. L0 가드

- `tier0_airgap`: Tier 0 루트/크레이트에 lv-*/lancedb/reqwest 의존이 없고
  금지 디렉터리가 없어야 하며, `premium_check_tier0_test_present`와
  `louis_reference_reads_zero`(DECISION_FILES 6개의 REFERENCE_READS 누수 0)을
  함께 검사한다.
- `rust_pins`: 위 핀 매니페스트와 실제 HEAD/Cargo.toml/드리프트가 일치해야 한다.
  `scripts/verify_project_pins.py`가 `benchloop procedure`의 L0_PRECOND에서
  fail-closed로 강제된다.
- `rust_adapters`: 두 release 어댑터 바이너리가 존재해야 한다.
- premium-discount 자체의 `crates/premium-discount-vision-eval/tests/check_tier0.rs`
  회귀 테스트 3건과 louis-vision의 `decisions_never_read_reference_axes`를
  실제 Cargo 테스트로 확인했다. CN3-TEAM-05/07 owner-test 공백은 은폐하지 않고
  `nn verify`의 명시적 경고 상태로 남긴다.

## 4. 임베딩·DOM 계약 차이

세 프로젝트가 `google/embeddinggemma-2`(768d, MRL 256d)를 공유하지만 실행
모드는 다르다. `rust_pin_manifest_v1.json`의 `embed_contract`에 다음을 기록한다.

- premium-discount: desktop F32 fallback, htmlparser2 비-HTML5 트리
- logis-center: tiered text pyramid, scraper HTML5 트리
- louis-vision: canonical full, scraper HTML5(선택적 html-pug)

이 차이를 무시한 채 벡터를 섞지 않는다.
