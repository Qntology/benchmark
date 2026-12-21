# Minecraft — 설계 (official, no VM)

## 목표

리더보드 목적. OS VM 없이 에뮬레이터/게임 서버 기반으로 진행한다.

## 상태

- 설계만. `premium-discount/contracts/benchmark_mc_harness_v1.json`의 MC-01..12는 전부 `not_claimed`.
- 하네스 구현·환경 어댑터 없음.
- 설계 문서: `docs/마인크래프트 벤치마크 설계.md`.

## 채점

- 프로그램적 L1(마일스톤 사다리·상태). LLM 심판 불필요.
- vision_only / api_assisted 인터페이스 모드 분리.

## 다음

1. `continual-harness`에 `mc_env` 어댑터(설계 문서 §4.1).
2. MC-01..12 계약을 실행형으로 승격(planned_test → test).
3. 프로그램적 L1 baseline → 루프.
