# Minecraft — 설계 (official, no VM)

## 목표

리더보드 목적. OS VM 없이 에뮬레이터/게임 서버 기반으로 진행한다.

## 상태 (2026-12-22)

- **local sim 구현**: `louis-vision` `apps/vision/crates/sandbox-game` (`minecraft_like` 프로파일) +
  `sandbox-runtime` 배선. 상세 `docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md`.
- 로컬 baseline 13/13 rungs = 100.0% (api_assisted) — **official:false**, 공식 CUA-bench 점수 아님.
- 리더보드 타깃 **30.00%** (CUA-bench Game TASK: MINECRAFT, 3-way tie; 2026-12-22 정정).
- `premium-discount/contracts/benchmark_mc_harness_v1.json`의 MC-01..12는 전부 `not_claimed`.
- continual-harness 환경 어댑터·공식 CUA-bench Game trial 없음.
- 설계 문서: `docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md` ·
  구현 경로 조사: `docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md` ·
  설계 논의안: `docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md`.

## 채점

- 프로그램적 L1(마일스톤 사다리·상태). LLM 심판 불필요.
- 공개 CUA-bench 13단 ordered ladder를 그대로 정의. **13단 전부 실행형 predicate**:
  log → crafting_table → wooden_pickaxe → cobblestone → stone_pickaxe → furnace →
  iron_ore → iron_ingot → kill_hostile_mob → flint_and_steel → obsidian → portal → enter_nether.
  `score_pct = reached_count / 13 * 100` (13/13 = 100.0).
- vision_only / api_assisted 인터페이스 모드 분리. 현재 baseline은 api_assisted만.
- observation(`GameObservation`)과 scoring-only oracle(`GameOracleSnapshot`, sha256 hash) 분리.

## 다음

1. vision_only 트랙 / CPU 렌더러 block overlay (MC-01..04)
2. 실제 Minecraft 호환성이 필요할 때만 `WorldBackend` 뒤에 MIT/Apache 외부 백엔드 연결
3. continual-harness 환경 어댑터 → 공식 CUA-bench Game trial
4. MC-01..12 계약을 실행형으로 승격(planned_test → test)
