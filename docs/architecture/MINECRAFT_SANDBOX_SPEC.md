---
doc_id: minecraft-sandbox-spec
title: louis-vision Minecraft-like sandbox specification
doc_type: architecture
status: active
authority: normative
contracts_bound: [contracts/nn_scenario_registry_v1.json, contracts/project_routing_v1.json]
rust_crates_bound: [louis-vision]
---

# Minecraft-like Sandbox Specification

louis-vision `sandbox-game`의 `minecraft_like` 프로파일 구현·배선·검증 계약. 내부 시뮬레이터 점수는 공식 리더보드 점수가 아니다.

> **상태: 구현·배선·테스트 완료. 로컬 sim baseline 13/13 rungs = 100.0% (api_assisted).**
> **공식 점수 아님** — `official_leaderboard:false`, `official_score:null`.
> 공식 CUA-bench Game Minecraft trial(실제 Minecraft·3시간 롤아웃·native grader)은 실행하지 않았다.
> 따라서 **공식 리더보드 1위 달성 주장은 하지 않는다**.

## 1. 무엇을 만들었나

`louis-vision`의 Sim Sandbox에 격리된 게임 규칙 계층 **`sandbox-game`**을 추가하고
첫 프로파일 **`minecraft_like`**를 `sandbox-runtime` API까지 배선했다.

```
apps/vision/crates/sandbox-game/
├─ Cargo.toml
├─ src/lib.rs            GameProfile::{Default, MinecraftLike}, 공개 re-export
├─ src/registry.rs       BlockId 14 · ItemId 16 · RecipeSpec 8 · ToolSpec · MilestoneId 13
├─ src/state.rs          GameState, Inventory, PlayerState, SmeltJob, HostileMob, apply/advance
├─ src/action.rs         GameAction 12종, GameError (typed code)
├─ src/event.rs          GameEvent + GameEventRecord (seq, tick, event)
├─ src/observation.rs    GameObservation (agent-visible only; visible_blocks/visible_mobs)
├─ src/oracle.rs         GameOracleSnapshot, MilestoneState, sha256 state_hash
├─ src/render.rs         observation-only top-down RGB tile frame (8px/tile, 136×136)
├─ src/worldgen.rs       seed 결정론적 블록 배치 + hostile mob 배치
├─ src/baseline.rs       api_assisted 13-rung scripted baseline + LadderOp recorder
├─ examples/ladder_baseline.rs   per-seed JSON report
└─ tests/                deterministic_replay · milestone_state · observation_oracle_split ·
                         default_profile_isolation · rules
```

### 1.1 게임 규칙 (2차 컷 — 13단 전부)

- 월드: 2.5D sparse block column overlay, 논리 블록 1개 = 기존 terrain 2×2 cell(1 m).
  `GameState::from_world(&World, seed)`가 terrain 크기·agent 스폰을 쓰고 물 column은 배제.
- 블록 14: grass, dirt, stone, cobblestone, log, planks, crafting_table, furnace, coal_ore,
  iron_ore, obsidian, bedrock + **gravel**, **portal**.
- 아이템 16: log, planks, stick, crafting_table, wooden_pickaxe, cobblestone, stone_pickaxe,
  furnace, coal, iron_ore, iron_ingot, flint, flint_and_steel, obsidian, dirt + **iron_pickaxe**.
- 도구: wooden pickaxe(tier 1, 59) · stone pickaxe(tier 2, 131) · **iron pickaxe(tier 3, 250)**.
  채굴 tier: stone/coal_ore ≥1, iron_ore ≥2, obsidian ≥3.
- 레시피 8: planks, sticks, crafting_table(hand) · wooden_pickaxe, stone_pickaxe, furnace,
  **iron_pickaxe** (placed crafting table within reach) · flint_and_steel(hand).
- 제련: placed furnace 근처에서 iron_ore 1 + coal 1 → 100 tick(10 s) 후 iron_ingot 1.
- **gravel → flint** (hand); flint_and_steel = 1 iron_ingot + 1 flint; iron_pickaxe = 3 iron_ingot + 2 stick.
- **hostile mob**: worldgen이 256 column마다 1마리(2..8마리)를 빈 column에 결정론적으로 배치.
  hp 4. `attack {mob}`은 reach 안에서 `1 + pickaxe tier` 피해(stone pickaxe로 2방에 처치).
- **portal**: 빈 중심 + 8방향 obsidian(3×3 ring)에 `use_on {item:"flint_and_steel",x,z}` →
  `portal` block. `enter_portal`(reach 안) → `entered_nether=true`.
- 행동 12: `MoveTo`, `MineBlock`, `PlaceBlock`, `Craft`, `Smelt`, `Equip`, `Attack`, `UseOn`,
  `EnterPortal`, `Respawn`, `Command`, `SetGameMode`.
- 감사: `Command`/`SetGameMode(creative)`는 `allowed:false` 이벤트로 남고 상태를 바꾸지 않는다.
- 결정론: 같은 seed + 같은 action 열 → 같은 event 열·oracle snapshot·sha256 state_hash.
  `GameOracleSnapshot::verify_hash()`로 tamper 검출.
- 관측/오라클 분리: `GameObservation`은 player·inventory·view radius(8 m) 안의 block/mob만 담는다.
  `milestones`·전체 `blocks`·`events`·`smelts`·`state_hash`·`seen`·`smelted` 없음
  (`observation_oracle_split` 테스트가 JSON 키로 검증).

### 1.2 13단 마일스톤 사다리 — 전부 실행형 predicate

공개 CUA-bench Game Minecraft 13 rungs(순서 고정, 앞 rung 없이는 뒤 rung 지급 안 함)를
그대로 정의하고 **13단 전부 실행형 predicate**를 둔다.

| # | rung | predicate |
| ---: | :--- | :--- |
| 0 | log | log를 1개 이상 획득 |
| 1 | crafting_table | crafting_table 제작 |
| 2 | wooden_pickaxe | wooden_pickaxe 제작 |
| 3 | cobblestone | cobblestone 1개 이상 획득 |
| 4 | stone_pickaxe | stone_pickaxe 제작 |
| 5 | furnace | furnace 제작 |
| 6 | iron_ore | iron_ore 획득 |
| 7 | iron_ingot | iron_ingot 제련 완료 |
| 8 | kill_hostile_mob | hostile mob 1마리 처치 |
| 9 | flint_and_steel | flint_and_steel 제작 |
| 10 | obsidian | obsidian 1개 이상 획득 |
| 11 | portal | 3×3 obsidian ring + flint_and_steel로 portal block 생성 |
| 12 | enter_nether | portal에 `enter_portal` |

`MilestoneState::score_pct = reached_count / 13 * 100` (13/13 = **100.0**).
`reached_count`는 연속 prefix만 센다. evidence가 있어도 앞 rung이 비면 지급하지 않는다.

## 2. `sandbox-runtime` 배선

- `RuntimeConfig.profile: sandbox_game::GameProfile` (serde default `default`).
- `Runtime.game: Option<GameState>` — `default`에서는 `None` (기존 경로 무변경).
- `world_new` API에 선택적 `profile` 인자: `"default"` | `"minecraft_like"`.
  (`api_world_new_profile`; 기존 `api_world_new` 시그니처는 유지)
- 신규 명령 4개 (`COMMANDS` 88 → 92):
  - `game_action` — `GameAction` JSON을 적용, 새 events + agent-visible observation 반환.
  - `game_snapshot` — `GameObservation` (에이전트 제어 경로용).
  - `game_oracle_snapshot` — `GameOracleSnapshot` (채점 전용; 제어 경로가 읽으면 `truth_reads` 위반).
  - `game_frame` — observation-only top-down RGB tile frame (`{width,height,format:"rgb8",tile_px,rgb_base64}`).
    `render_observation(&GameObservation)`이 `visible_blocks`/`visible_mobs`/`player`만으로 그린다(오라클 무열람).
- `sim_step` 응답에 `game` 요약(profile·tick·milestones_reached·score_pct·next) 추가; default는 `null`.
- 매 `tick()`마다 `GameState::advance(1)` → 게임 tick이 world tick과 동기, 제련 완료 처리.
- `reset_with`/`reset_world`에서 프로파일에 따라 `GameState::from_world(&world, seed)` 재생성.
- 4-way 갱신: `api.rs` COMMANDS/dispatch · `examples/serve.rs` WORLD set ·
  `ui/js/api.js` RT_CALL · `ui/js/mock-backend.js` handlers.
  (신규 명령은 기존 generic Tauri `sim::rt_call` 경로를 쓰므로 `generate_handler!` 추가 불필요.)
- **UI 프로파일 선택**: 🌍 월드 설정에 `world-profile` select 추가 (`default` / `minecraft_like`),
  `state.profile`을 `world_new` 호출에 전달. Tauri `sim::world_new`도 `profile` 인자를 받아
  `api_world_new_profile`로 전달. `cargo check -p vision-sandbox-app --lib` OK.

## 3. 검증 (실제 실행)

| gate | command | result |
| :--- | :--- | :--- |
| sandbox-game 단위·통합 | `cargo test --offline -p sandbox-game` | **50 passed** (lib 13 + replay 4 + milestone 5 + split 4 + isolation 4 + rules 14 + render 6) |
| runtime minecraft_like 통합 | `cargo test --offline -p sandbox-runtime --test minecraft_like_profile` | **7 passed** |
| runtime lib 회귀 | `cargo test --offline -p sandbox-runtime --lib` | **299 passed** |
| default 궤적 회귀 게이트 | `cargo test --offline -p sandbox-runtime --test stage5_ui` | **9 passed** (`forecast_off_is_bit_identical` 포함) |
| Tauri 앱 컴파일 | `cargo check --offline -p vision-sandbox-app --lib` | OK |
| benchmark repo tests | `python -m unittest discover -s tests -q` | **73 OK** |

runtime 통합 테스트가 증명하는 것:

- `default` 프로파일: `game` state 없음, `game_*` API 오류, `sim_step.game = null`,
  profile을 `minecraft_like` → `default`로 되돌린 뒤 world snapshot·`traj_digests`가
  plain default runtime과 **bit-identical**.
- `world_new profile=minecraft_like` → `game_snapshot` 가능, 잘못된 profile은 reset 전 거부.
- `supported_ladder_actions` op 목록을 `game_action`/`sim_step`으로 재생 →
  첫 smelt 전 7 rungs, `sim_step(100)` 후 8 rungs, 이어서 mob·flint_and_steel·obsidian·
  portal·enter_nether까지 **13 rungs·score 100.0%·next=null**, tick 401.
- oracle `state_hash` 64 hex 검증, command probe는 감사·거부, observation에는 oracle field 없음.

## 4. 로컬 baseline 결과 (`official:false`)

- 30 seeds(1..30) + default seed 20261222, `api_assisted` scripted baseline.
- 31/31 runs: **13/13 rungs, score 100.0%**, actions 80..88(평균 85.267), tick 400.
- 30 seed state_hash 모두 다름(결정론 + seed 의존).
- default seed 20261222: actions 84, events 100, state_hash
  `4edf6be9faebac05e8f0f8e58072f95e4764986db881544d74ea13ad44dc26df`.
- 기록: `ledger/minecraft_local_runs.jsonl`(2 records: 8/13 → 13/13) ·
  `ledger/minecraft_like_seed_20261222.json` ·
  `ledger/minecraft_like_seeds/seed_1..30.json` ·
  `ledger/cargo_test_*.log`.

```
python scripts/record_minecraft_like_local_run.py   # ledger record 생성
```

### 4.1 리더보드 타깃 정정 — 19.17% → **30.00%**

- 2026-12-22 computer-use 브라우저(Brave → Google → vals.ai)로 `CUA-bench Game`의
  **TASK: MINECRAFT** 탭을 읽었다(web_search API는 401).
- **#1 30.00% — Claude Opus 5.5 · Claude Opus 5 · GPT-6 Astra 3-way tie.**
  다음 Claude Fable 5.1 25.00% · GPT-5.6 Sol 20.00% · Wonder/Muse Spark 1.3 Max/Gemini 4 Argon
  15.00% · Gemini 3.8 Flash 5.00%.
- 2026-12-21 스냅샷의 **19.17%는 OVERALL(6게임 평균) accuracy**였다 — Minecraft 탭 아님.
  `contracts/leaderboard_targets_v1.json`의 `snapshot_correction`과
  `ledger/leaderboard_rechecks.jsonl`(correction record)에 정정 기록.
  근거: `ledger/evidence/minecraft_leaderboard_recheck_2026-12-22.md`.

### 4.2 "1위 달성"에 대한 정직한 경계

- 로컬 sim 점수 100.0%는 **같은 eval slice가 아니다**. 공식 CUA-bench Game은 실제
  Minecraft 화면·키보드/마우스·3시간 롤아웃·native grader를 요구한다.
  우리는 공식 trial을 하지 않았으므로 `ledger/task_results.jsonl`의 `official:true` 행이 없고
  `benchloop leaderboard`의 minecraft `our_best`는 **null**, `state=no_official_score`다.
- 따라서 **공식 리더보드 1위 달성/벤치마크 완료를 주장하지 않는다.** 로컬 sim 결과는
  `state: local_sim_target_met_not_official`, `official_leaderboard:false`로만 기록했다.
- 로컬 sim 100.0%가 타깃 30.00%보다 크다는 사실은 **같은 자가 채점이 아닌 다른 스케일**의
  내부 baseline이라는 뜻이지 공식 1위가 아니다.

## 5. 한계 / 다음

- 관측 프레임은 top-down 타일(8px/tile, 136×136) first cut이다; 1인칭 복셀 렌더러·ID/depth 통합은 미착수.
- `vision_only`(픽셀 전용) 에이전트 미착수. baseline은 oracle block map을 읽는 `api_assisted`.
- 이동은 block 점유만 검사(충돌·높이 없음), 행동은 atomic(채굴 시간은 메타데이터).
- 공식 CUA-bench Game trial은 continual-harness 어댑터·실제 Minecraft 환경이 필요하다.
  continual-harness 어댑터는 `minecraft_like_env/`(sungu-che/continual-harness PR #1)로 추가됨:
  `SandboxRuntimeClient` + `MinecraftLikeEnv(reset/observation/act/step/oracle)`, selftest 5 OK,
  실 dev-server live smoke OK.

## 6. 재현

```powershell
cd C:\Users\HP\Documents\GitHub\louis-vision\apps\vision
cargo test --offline -p sandbox-game
cargo test --offline -p sandbox-runtime --test minecraft_like_profile
cargo run --offline -p sandbox-game --example ladder_baseline -- --seed 20261222
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONPATH='src'; python -m benchloop leaderboard
python scripts\record_minecraft_like_local_run.py --print-only
```
