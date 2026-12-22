# contracts

- `loop_card.schema.json` — 루프 카드 **v1.2** 스키마. `scoring_tier`(L0–L5/OFFICIAL_LOOP_R), `validation_track`, `rust_effective_pins`, `situation_topology`, `eval_reference_date`, `judge_calibration`, `statistical_gate`, `postmortem_id`, 최대 5개 `debt_ids`를 포함한다.
- `scoring_tiers_v1.json` — 직교 6계층 채점과 공식 봉인 계층의 단일 정의. L0–L3는 `leaderboard_comparison_allowed: false`이며 official 점수를 만들지 않는다.
- `local_deterministic_scoring_v1.json` / `local_scoring_v1.json` — 비공식 로컬 명세 감사·자격 점수 계약. 공식 리더보드 타깃과 대소 비교하지 않는다.
- `rust_pin_manifest_v1.json`, `project_routing_v1.json`, `contracts/adapters/*.json` — 3대 Rust 저장소의 실효 핀·라우팅·`benchbridge_v1` JSONL 어댑터 계약.
- `upstream_patches_v1.json` — 업스트림 무수정 원칙과 호환 패치의 SHA-256·기준일·심판 설정 증적 계약.
- 공식 scorer 원본 출력과 evidence 해시는 루프 카드의 `artifacts`에 둔다. 공식 점수는 업스트림 native scorer 출력만 인정한다.
