# Minecraft — order 4

## 상태 (2026-12-22)

- **구현 완료 (local sim)**: `louis-vision` `sandbox-game` 크레이트의 `minecraft_like` 프로파일 +
  `sandbox-runtime` 배선 (`RuntimeConfig.profile`, `world_new profile=`, `game_action` /
  `game_snapshot` / `game_oracle_snapshot`). 상세 `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md`.
- 로컬 baseline: **13/13 rungs = 100.0%** (api_assisted, seeds 1..30 + 20261222) — **official:false**.
  `ledger/minecraft_local_runs.jsonl`. 공식 점수 아님.
- **리더보드 타깃 (2026-12-22 정정)**: Vals AI CUA-bench Game **TASK: MINECRAFT** #1 **30.00%**
  (Claude Opus 5.5 · Claude Opus 5 · GPT-6 Astra 3-way tie). 이전 19.17%는 OVERALL(6게임 평균) 값.
- 공식 CUA-bench Game trial/native grader 미실행 → our_best `null`, `state=no_official_score`.
  **공식 1위 달성 주장 없음.**
- MC-01..12는 여전히 `not_claimed` (내부 계약, 리더보드 제출용 아님). continual-harness 환경 어댑터 없음.
- 배경: `docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md` ·
  `docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md` (설계 논의안).

## 다음

1. vision_only 트랙 / CPU 렌더러 block overlay (MC-01..04)
2. rungs 9..13 (전투·부싯돌·흑요석·포탈·네더) mechanics
3. UI 프로파일 선택 패널
4. continual-harness 환경 어댑터 → 공식 CUA-bench Game trial
5. MC-01..12 계약을 실행형으로 승격 (planned_test → test)
