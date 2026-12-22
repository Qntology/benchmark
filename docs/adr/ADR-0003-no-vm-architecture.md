---
doc_id: no-vm-architecture
title: "ADR-0003: No-VM 및 로컬·Colab 2트랙/L4 런타임 경계"
doc_type: decision
status: active
authority: normative
scoring_tiers: [L3_APP_HARNESS, OFFICIAL_LOOP_R]
contracts_bound: [contracts/project_routing_v1.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---
# ADR-0003: No-VM 및 로컬·Colab 2트랙/L4 런타임 경계

## 결정

- **Windows 로컬 트랙에서는 VM·Docker·KVM을 사용하지 않는다.** 헤드리스 Rust 사이드카와 Windows host Python/CLI만 사용한다.
- **Colab 공식 후보 트랙은 비특권 Linux 컨테이너에서 실행한다.** 기본 표준 런타임은 NVIDIA L4 24GB이며, A100-40GB/80GB와 Pro+ H100은 상위 폴백이다. Colab 컨테이너 안에서 중첩 VM·Docker를 사용하지 않는다.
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

## 로컬·Colab 2트랙 / L4 런타임 경계

- Windows 로컬 `Loop_D`는 공개 dev 슬라이스, 공개 로컬 시나리오, 헤드리스 Rust 어댑터 검증만 수행한다. 결과는 `official:false`이며 공식 리더보드 점수와 비교하지 않는다.
- Colab 공식 후보 트랙은 승인된 고정 커밋의 클린 체크아웃에서만 실행한다. 기본 표준 샤드 런타임은 L4 24GB VRAM·약 53GiB 호스트 RAM이며, 30B급 로컬 모델 병행 서빙 같은 특수 개발 세션에서만 A100-40GB/80GB 또는 Pro+ H100을 상위 폴백으로 선택한다.
- Colab 컨테이너는 중첩 가상화·Docker가 없으므로 OSWorld 공식 VM을 내부에서 돌리지 않는다. Mind2Web 2와 Online-Mind2Web v2만 native_official 샤드 대상으로 두고, 내부 Minecraft 시뮬레이터는 공식 점수를 주장하지 않는다.
- `OFFICIAL_LOOP_R` 승격은 `opencode.jsonc` 정책, `bench-airgap.ts` 훅, `colab.bootstrap`의 더티 워크트리 차단을 모두 통과해야 한다. 세부 정본은 `docs/architecture/TWO_TRACK_AND_COLAB_SHARD_SPEC.md`다.
