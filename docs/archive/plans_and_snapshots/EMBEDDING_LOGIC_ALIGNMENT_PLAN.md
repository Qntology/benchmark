---
doc_id: archive-embedding-logic-alignment-plan
title: 임베딩 모델 · 합성 증류 · 피라미드 로직 정렬 계획 (2026-12-21)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/EMBEDDING_DISTILL_PYRAMID_GUIDE.md
authority: historical_snapshot
---

# 임베딩 모델 · 합성 증류 · 피라미드 로직 정렬 계획 (2026-12-21)

## 목표

1. `premium-discount`·`louis-vision`·`logis-center`가 **멀티모달 임베딩 모델
   (`google/embeddinggemma-2`)을 실제로 어떻게 사용하는지** 코드 근거로 정리한다.
2. **합성 증류**와 **피라미드 로직**이 어느 프로젝트의 어느 코드에 있는지, 그리고
   실제 기본값으로 켜져 있는지 구분한다.
3. 벤치마크 task catalog 반영 상태를 다시 점검하고, gated 데이터로 남은 공백을 기록한다.
4. 벤치마크 테스트 시나리오 ↔ 프로젝트 로직 **매칭표**를 만든다.
5. 위 내용을 `benchmark` 저장소 문서로 남기고, 정합성(일치/불일치)을 명시한다.

## 스냅샷 (읽기 전용 검토)

| repo | HEAD | 날짜 |
| :--- | :--- | :--- |
| `premium-discount` | `7125028` | 2026-12-22 |
| `louis-vision` | `1e243f6` | 2026-12-22 |
| `logis-center` | `28bdb2d` | 2026-12-22 |

세 프로젝트 소스는 이번 작업에서 수정하지 않는다. `benchmark` 저장소의 문서·스크립트만 수정한다.

## Phase

| Phase | 내용 | 산출물 | 상태 |
| :--- | :--- | :--- | :--- |
| P0 | 스냅샷 고정: 세 repo HEAD, Cargo pin, 데이터 revision | 이 문서 | 완료 |
| P1 | 임베딩 모델 사용 지도: 모델·차원·역할·모달리티·모드·호출 지점 | `EMBEDDING_DISTILL_PYRAMID_GUIDE.md` §2–5 | 완료 |
| P2 | 합성 증류 지도: 헤드·샤드·트레이너·소비 프로젝트 | 같은 문서 §6 | 완료 |
| P3 | "피라미드" 용어 분해: 양자화 / 공간 / 다단계 과제 분해 | 같은 문서 §7 | 완료 |
| P4 | task catalog 커버리지 재점검 | `TASK_COVERAGE_CHECK.md`, `scripts/check_task_coverage.py` | 완료 |
| P5 | 코드 ↔ 설계 문서 정합성 체크(일치/불일치/주의) | 같은 문서 §8 | 완료 |
| P6 | 벤치마크 시나리오 ↔ 프로젝트 로직 매칭 | 같은 문서 §9 | 완료 |
| P7 | 다음 실행 단계: 임베딩 probe/OSWL 실행, pin 정렬 검토 | 아직 | 대기 |

## 이번 턴에 확인한 핵심

- 임베딩 모델은 세 프로젝트 모두 **`lv-core::gemma_embed::GemmaEmbedder` 한 구현**을 공유한다.
  모델은 `google/embeddinggemma-2`, 출력 768d, MRL 256d, 최대 8,192토큰.
- 역할(`Query`·`Document`·`Similarity`·`FactCheck`)과 `EmbedMode`(CanonicalFull·LocalPerforated)
  계약도 `lv-core`가 단일 원천이다.
- "피라미드"는 코드에서 **양자화 정밀도 피라미드**(4계층 텍스트 / vision·audio 타워)와
  **공간 피라미드**(1:2:4 vision grid)로 쓰인다. logis-center의 "여러 번 쪼개서 판단"은
  `lang_route`의 단계별 파이프라인이며 `pyramid` 모듈 이름이 아니다.
- `logis-center` GPU 기본 로드는 `tiered_text_pyramid` + vision/audio tiered를 **실제로 쓴다**.
  반면 `premium-discount`의 기본 `quant=auto`는 desktop F32 / mobile Q8_0이며,
  4계층 피라미드는 **실측 0.999 불변식을 못 지켜 기본 채택되지 않았다** (DEVLOG 16-2).
- 합성 증류는 임베딩 모델 자체를 다시 학습하는 것이 아니라, 임베딩 특징을 입력으로 받는
  **경량 학생 헤드**(`GemmaDensePatchHead`, MCDH-X, MCTH-X 등)와 그 합성 샤드의 폐루프다.
- pin 불일치: `logis-center`는 `lv-core` `8f4cf10`(main보다 20커밋 뒤)·
  `premium-discount` `39fa4f31`(32커밋 뒤)을 pin, `louis-vision`은 `premium-discount`
  `05b61481`(6커밋 뒤)을 pin. "같은 코드"라고 단정하기 전에 diff 확인 필요.

## 다음 단계 (P7, 실행은 별도)

1. HF gated 접근 확보 시: `xlangai/osworld_v2_tasks` 108개, `osunlp/Mind2Web-2` 130개,
   `osunlp/Online-Mind2Web` 전체를 받아 task catalog에 instruction·evaluator 추가.
2. OSWL-01 실행 차단(`staging write failed: 액세스 거부`) 조사 후,
   시나리오별 임베딩 probe(제출 1건 → 768d·norm·역할 prefix 검증)를 붙인다.
3. pin 정렬: logis-center가 최신 `lv-core`/`premium-discount`와 어떤 임베딩·양자화 차이를
   가지는지 diff를 확인하고, 필요하면 pin 갱신 PR을 만든다.
4. 벤치마크 루프에서 `primary_metric`은 공식 scorer만 사용하고, 임베딩 유사도는
   진단 신호(보조)로만 기록한다.
