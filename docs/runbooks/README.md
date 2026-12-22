# Runbooks

검증·절차·심판 운영 문서의 진입점. 일회성 실행 결과는 원장에서 생성한
[Generated views](../generated/README.md)를 우선 참조한다.

- [Validation Runbook](VALIDATION_RUNBOOK.md)
- [N:N Test Scenarios](NN_TEST_SCENARIOS.md)
- [N:N Benchmark Procedure Map](NN_BENCHMARK_PROCEDURE_MAP.md)
- [Conversation Judge Protocol](CONVERSATION_JUDGE_PROTOCOL.md)
- [Colab Pro H100 Official Benchmark Design](COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md)
- [Benchmark Loop Engineering Task Walkthrough](벤치마크별%20루프%20엔지니어링%20태스크%20워크스루.md)

Colab 공식 후보의 현행 표준 런타임은 L4 24GB이며 A100/H100은 상위 폴백이다.
실행 전에는 [Two-Track & Colab Shard Specification](../architecture/TWO_TRACK_AND_COLAB_SHARD_SPEC.md)과
[Policies](../policies/README.md)를 함께 확인한다.
