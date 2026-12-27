# docs — 단일 문서 진입점

이 디렉터리는 **디스크 스캔 + YAML 프론트매터**를 기준으로 자동 색인되는 단일
문서 체계다. 수동 목차와 자동 목차를 따로 관리하지 않는다.

## 5-구역 지도

1. **루트 진입점** — [README.md](../README.md)와 이 문서. 활성 문서 전체가
   `AUTO-DOC-INDEX` 블록에서 자동 동기화된다.
2. **정준 규범 구역** — [ADR](adr/README.md), [architecture](architecture/README.md),
   [policies](policies/README.md), [runbooks](runbooks/README.md).
3. **비규범 워크스루** — 실행 절차를 설명하는 활성 문서. 정책 수치의 SSOT가 아니다.
4. **자동 생성 뷰** — [generated](generated/README.md). 원장 해시 체인에서
   `python -m benchloop render-docs`가 생성하며 수동 편집하지 않는다.
5. **동결 아카이브** — [archive](archive/README.md). 모든 문서 상단에
   `authority: historical_snapshot`을 둔다. 현행 정책으로 인용하지 않는다.

## 정준 문서

- [Rust 핀·어댑터 계약](architecture/RUST_PIN_AND_ADAPTER_CONTRACTS.md)
- [Loop Harness Contract Specification](architecture/LOOP_HARNESS_CONTRACT_SPEC.md)
- [Python ↔ Rust Bridge Specification](architecture/PYTHON_RUST_BRIDGE_SPEC.md)
- [Embedding & Distillation Specification](architecture/EMBEDDING_DISTILL_PYRAMID_SPEC.md)
- [Minecraft Sandbox Specification](architecture/MINECRAFT_SANDBOX_SPEC.md)
- [Two-Track & Colab Shard Specification](architecture/TWO_TRACK_AND_COLAB_SHARD_SPEC.md)
- 지금의 상태: `python scripts/loop.py next`, 구조는 [HARNESS.md](../HARNESS.md), 일하는 법은 [CLAUDE.md](../CLAUDE.md)
- [2026-12-21~23 원장의 자동 뷰](generated/STATUS_AND_WIP.md) (지금의 상태가 아니다)
- [원장 실행 요약 자동 뷰](generated/LEDGER_RUN_SUMMARY.md)

> 공식 점수는 업스트림 native scorer 출력만 인정한다. 로컬 시나리오·리플레이·
> 보정 심판 결과는 `official:false`이며 공식 리더보드 점수와 비교하지 않는다.

<!-- AUTO-DOC-INDEX:START -->

## 자동 문서 색인 (generated)

- [docs/adr/ADR-0001-local-official-boundary.md](adr/ADR-0001-local-official-boundary.md)
- [docs/adr/ADR-0002-private-benchmark-operating-model.md](adr/ADR-0002-private-benchmark-operating-model.md)
- [docs/adr/ADR-0003-no-vm-architecture.md](adr/ADR-0003-no-vm-architecture.md)
- [docs/adr/ADR-0004-private-test-procedure.md](adr/ADR-0004-private-test-procedure.md)
- [docs/adr/ADR-0005-minecraft-rust-sim.md](adr/ADR-0005-minecraft-rust-sim.md)
- [docs/adr/ADR-0006-local-runtime-sds-hybrid.md](adr/ADR-0006-local-runtime-sds-hybrid.md)
- [docs/policies/DATASET_REVIEW_2026-12-22.md](policies/DATASET_REVIEW_2026-12-22.md)
- [docs/policies/LEADERBOARD_TARGETS.md](policies/LEADERBOARD_TARGETS.md)
- [docs/policies/LOCAL_DETERMINISTIC_SCORING.md](policies/LOCAL_DETERMINISTIC_SCORING.md)
- [docs/policies/LOCAL_SCORING_DESIGN.md](policies/LOCAL_SCORING_DESIGN.md)
- [docs/policies/OFFICIAL_TASK_LIST_COVERAGE.md](policies/OFFICIAL_TASK_LIST_COVERAGE.md)
- [docs/policies/SCORING_POLICY.md](policies/SCORING_POLICY.md)
- [docs/policies/TASK_CATALOGS.md](policies/TASK_CATALOGS.md)
- [docs/policies/TASK_COVERAGE_CHECK.md](policies/TASK_COVERAGE_CHECK.md)
- [docs/runbooks/COLAB_CLI_T4_AUTOMATION_2026-12-23.md](runbooks/COLAB_CLI_T4_AUTOMATION_2026-12-23.md)
- [docs/runbooks/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md](runbooks/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md)
- [docs/runbooks/CONVERSATION_JUDGE_PROTOCOL.md](runbooks/CONVERSATION_JUDGE_PROTOCOL.md)
- [docs/runbooks/NN_BENCHMARK_PROCEDURE_MAP.md](runbooks/NN_BENCHMARK_PROCEDURE_MAP.md)
- [docs/runbooks/NN_TEST_SCENARIOS.md](runbooks/NN_TEST_SCENARIOS.md)
- [docs/runbooks/VALIDATION_RUNBOOK.md](runbooks/VALIDATION_RUNBOOK.md)
- [docs/runbooks/벤치마크별 루프 엔지니어링 태스크 워크스루.md](runbooks/벤치마크별 루프 엔지니어링 태스크 워크스루.md)
- [루프 하네스 로컬·Colab 벤치마크 설계.md](../루프 하네스 로컬·Colab 벤치마크 설계.md)

<!-- AUTO-DOC-INDEX:END -->
