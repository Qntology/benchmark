---
doc_id: no-vm-architecture
title: No-VM architecture
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L4_INTERNAL_SCENARIO, OFFICIAL_LOOP_R]
contracts_bound: [contracts/project_routing_v1.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---
# No-VM 벤치마크 하네스 아키텍처 (2026-12-21)

## 결정

- **VM을 사용하지 않는다.** 모든 실행은 Windows host에서 한다.
- **Mind2Web 2 / Online-Mind2Web v2 / Minecraft** — 리더보드 목적의 official 트랙, VM 없이 진행.
- **OSWorld 2.1** — 리더보드 목적이 아니다. `official:false` 비공식 로컬 시나리오(VM 없음)로 진행한다. 공식 OSWorld 2.1이 아니며 리더보드와 비교하지 않는다.

## 구성 요소

| 계층 | 경로 | 역할 |
| :--- | :--- | :--- |
| 소스 | `src/benchloop/` | manifest 로더·loop card 검증·ledger 해시 체인·시나리오 목록 CLI |
| suite manifest | `suites/*/manifest.json` | 핀·상태·official/scoring_mode |
| suite 설계 | `suites/*/DESIGN.md` | 태스크·채점·루프·차단요인 |
| 계약 | `contracts/loop_card.schema.json` | loop card 스키마 |
| 원장 | `ledger/loop_cards.jsonl` | 루프 카드 해시 체인 |
| 문서 | `docs/` | 설계 스냅샷 + 정책 |
| 스크립트 | `scripts/` | Windows PowerShell 셋업 |

## 루프 흐름

```
manifest 검증 → 공식 harness 실행 → per-task 결과
    → 실패 귀인(owner_layer / situation_topology) → 가설
    → 레버 1개 선택 → 변경 → 게이트 → loop card → ledger
```

1. `python -m benchloop validate` — suite manifest 검증.
2. `python -m benchloop status` — suite 상태 표시.
3. suite별 공식 harness 실행(official) 또는 `osworld-local` 시나리오 실행.
4. 결과를 per-task로 기록하고, 실패 원인을 `owner_layer`(OBS/SCORE/ACT/DISTILL/HARNESS)로 귀인.
5. `python -m benchloop ledger append <card.json>` — 게이트 결과를 원장에 기록.
6. `python -m benchloop ledger verify` — 해시 체인 검증.

## 채점 정책

- official 트랙: 벤치마크 공식 scorer만 1차 점수로 사용(`scoring_mode: native_official`).
- `osworld-local`: 자체 결정론적 시나리오 채점(`scoring_mode: internal_scenario`, `official:false`).
- 공식 점수를 내지 않은 숫자는 공식 점수라고 부르지 않는다.

## 빠른 시작

```powershell
python -m pip install -e .
python -m benchloop status
python -m benchloop validate
python -m benchloop scenarios
python -m benchloop ledger verify
python -m unittest discover -s tests -v
```
