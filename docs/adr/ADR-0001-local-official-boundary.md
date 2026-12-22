---
doc_id: adr-0001-local-official-boundary
title: 로컬 시나리오와 공식 점수의 경계
doc_type: decision
status: active
authority: normative
scoring_tiers: [L4_INTERNAL_SCENARIO, OFFICIAL_LOOP_R]
contracts_bound: [contracts/task_result.schema.json, contracts/loop_card.schema.json]
last_verified_commit: 63e2e3539ff54ea676f96f7c585e3e0f54752f9d
---

# ADR-0001: 로컬 시나리오와 공식 점수의 경계

## 상태

Accepted (2026-12-22).

## 맥락

VM·gated dataset·LLM judge가 없는 호스트에서도 많은 로컬 검증을 실행할 수
있다. 그러나 L0–L5 로컬 신호를 공식 리더보드 점수와 같은 축으로 비교하면
차원 불일치와 잘못된 승격이 발생한다.

## 결정

1. 공식 점수는 **공식 native scorer 출력**만 인정한다.
2. 로컬 시나리오·사양 감사·리플레이·보정 심판은 각각 L1–L5로 라벨링하고
   `official:false`, `official_score:null`을 유지한다.
3. L1_SPEC_AUDIT은 리더보드 타깃과 비교하지 않는다.
4. `official_candidate` 실행도 공식 scorer 출력 파일이 생기기 전까지
   `official_score:null`이다.
5. L4/L5/OFFICIAL_LOOP_R에서 레버가 개입된 실행은 해시 체인 루프 카드로
   귀속한다.

## 결과

- `contracts/local_deterministic_scoring_v1.json`에서 리더보드 대소 비교 폐기.
- `contracts/loop_card.schema.json` v1.2에 scoring tier·통계 게이트·핀 잠금 추가.
- `ledger/run_events.jsonl`(L0–L3)과 `ledger/loop_cards.jsonl`(L4+)의 2계층
  원장으로 실행을 모은다.
- `docs/generated/`는 원장에서 렌더링하며 수동 편집하지 않는다.