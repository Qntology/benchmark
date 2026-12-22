# `louis-vision` Sim 모드 확장 — `sandbox-game` / `minecraft_like` 구현 기록 (2026-12-22)

> **상태: 구현·배선·테스트 완료. 로컬 sim baseline 8/13 rungs = 61.54% (api_assisted).**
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
├─ src/registry.rs       BlockId 12 · ItemId 15 · RecipeSpec 7 · ToolSpec · MilestoneId 13
├─ src/state.rs          GameState, Inventory, PlayerState, SmeltJob, apply/advance
├─ src/action.rs         GameAction 9종, GameError (typed code)
├─ src/event.rs          GameEvent + GameEventRecord (seq, tick, event)
├─ src/observation.rs    GameObservation (agent-visible only)
├─ src/oracle.rs         GameOracleSnapshot, MilestoneState, sha256 state_hash
├─ src/worldgen.rs       seed 결정론적 블록 배치 (log/stone/coal_ore/iron_ore)
├─ src/baseline.rs       api_assisted 8-rung scripted baseline + action recorder
├─ examples/ladder_baseline.rs   per-seed JSON report
└─ tests/                deterministic_replay · milestone_state · observation_oracle_split ·
                         default_profile_isolation · rules
```

### 1.1 게임 규칙 (1차 컷)

- 월드: 2.5D sparse block column overlay, 논리 블록 1개 = 기존 terrain 2×2 cell(1 m).
  `GameState::from_world(&World, seed)`가 terrain 크기·agent 스폰을 쓰고 물 column은 배제.
- 블록 12: grass, dirt, stone, cobblestone, log, planks, crafting_table, furnace, coal_ore,
  iron_ore, obsidian, bedrock.
- 아이템 15: log, planks, stick, crafting_table, wooden_pickaxe, cobblestone, stone_pickaxe,
  furnace, coal, iron_ore, iron_ingot, flint, flint_and_steel, obsidian, dirt.
- 도구: wooden pickaxe(tier 1, 59 uses) · stone pickaxe(tier 2, 131 uses).
  채굴 tier: stone/coal_ore ≥1, iron_ore ≥2, obsidian ≥3(이 컷에 tier 3 도구 없음), log/흙 = hand.
- 레시피 7: planks, sticks, crafting_table(hand) · wooden_pickaxe, stone_pickaxe, furnace
  (placed crafting table within reach) · flint_and_steel(hand, 제작만; 사용 predicate 없음).
- 제련: placed furnace 근처에서 iron_ore 1 + coal 1 → 100 tick(10 s) 후 iron_ingot 1.
- 행동 9: `MoveTo`, `MineBlock`, `PlaceBlock`, `Craft`, `Smelt`, `Equip`, `Respawn`,
  `Command`, `SetGameMode`.
- 감사: `Command`/`SetGameMode(creative)`는 `allowed:false` 이벤트로 남고 상태를 바꾸지 않는다.
- 결정론: 같은 seed + 같은 action 열 → 같은 event 열·oracle snapshot·sha256 state_hash.
  `GameOracleSnapshot::verify_hash()`로 tamper 검출.
- 관측/오라클 분리: `GameObservation`은 player·inventory·view radius(8 m) 안의 block만 담는다.
  `milestones`·전체 `blocks`·`events`·`smelts`·`state_hash`·`seen`·`smelted` 없음
  (`observation_oracle_split` 테스트가 JSON 키로 검증).

### 1.2 13단 마일스톤 사다리

공개 CUA-bench Game Minecraft 13 rungs(순서 고정, 앞 rung 없이는 뒤 rung 지급 안 함)를
그대로 정의하고 **앞 8단만 실행형 predicate**를 둔다. 나머지 5단은 `supported:false`,
`reached:false`로 남으며 절대 점수를 내지 않는다.

| # | rung | predicate (supported) |
| ---: | :--- | :--- |
| 0 | log | log를 1개 이상 획득 |
| 1 | crafting_table | crafting_table 제작 |
| 2 | wooden_pickaxe | wooden_pickaxe 제작 |
| 3 | cobblestone | cobblestone 1개 이상 획득 |
| 4 | stone_pickaxe | stone_pickaxe 제작 |
| 5 | furnace | furnace 제작 |
| 6 | iron_ore | iron_ore 획득 |
| 7 | iron_ingot | iron_ingot 제련 완료 |
| 8 | kill_hostile_mob | **unsupported** (mob 없음) |
| 9 | flint_and_steel | **unsupported** (제작 레시피만 있고 사용 predicate 없음) |
| 10 | obsidian | **unsupported** (물·용암 상호작용 없음) |
| 11 | portal | **unsupported** |
| 12 | enter_nether | **unsupported** |

`MilestoneState::score_pct = reached_count / 13 * 100` (8/13 = **61.538…**).
`reached_count`는 연속 prefix만 센다. evidence가 있어도 앞 rung이 비면 지급하지 않는다.

## 2. `sandbox-runtime` 배선

- `RuntimeConfig.profile: sandbox_game::GameProfile` (serde default `default`).
- `Runtime.game: Option<GameState>` — `default`에서는 `None` (기존 경로 무변경).
- `world_new` API에 선택적 `profile` 인자: `"default"` | `"minecraft_like"`.
  (`api_world_new_profile`; 기존 `api_world_new` 시그니처는 유지)
- 신규 명령 3개 (`COMMANDS` 88 → 91):
  - `game_action` — `GameAction` JSON을 적용, 새 events + agent-visible observation 반환.
  - `game_snapshot` — `GameObservation` (에이전트 제어 경로용).
  - `game_oracle_snapshot` — `GameOracleSnapshot` (채점 전용; 제어 경로가 읽으면 `truth_reads` 위반).
- `sim_step` 응답에 `game` 요약(profile·tick·milestones_reached·score_pct·next) 추가; default는 `null`.
- 매 `tick()`마다 `GameState::advance(1)` → 게임 tick이 world tick과 동기, 제련 완료 처리.
- `reset_with`/`reset_world`에서 프로파일에 따라 `GameState::from_world(&world, seed)` 재생성.
- 4-way 갱신: `api.rs` COMMANDS/dispatch · `examples/serve.rs` WORLD set ·
  `ui/js/api.js` RT_CALL · `ui/js/mock-backend.js` handlers.
  (신규 명령은 기존 generic Tauri `sim::rt_call` 경로를 쓰므로 `generate_handler!` 추가 불필요.)
- UI 프로파일 선택 패널은 **미구현**(후속). API로는 `world_new {"profile":"minecraft_like"}`.

## 3. 검증 (실제 실행)

| gate | command | result |
| :--- | :--- | :--- |
| sandbox-game 단위·통합 | `cargo test --offline -p sandbox-game` | **39 passed** (lib 12 + replay 4 + milestone 5 + split 4 + isolation 4 + rules 10) |
| runtime minecraft_like 통합 | `cargo test --offline -p sandbox-runtime --test minecraft_like_profile` | **6 passed** |
| runtime lib 회귀 | `cargo test --offline -p sandbox-runtime --lib` | **299 passed** |
| default 궤적 회귀 게이트 | `cargo test --offline -p sandbox-runtime --test stage5_ui` | **9 passed** (`forecast_off_is_bit_identical` 포함) |
| benchmark repo tests | `python -m unittest discover -s tests -q` | **69 OK** |

runtime 통합 테스트가 증명하는 것:

- `default` 프로파일: `game` state 없음, `game_*` API 오류, `sim_step.game = null`,
  profile을 `minecraft_like` → `default`로 되돌린 뒤 world snapshot·`traj_digests`가
  plain default runtime과 **bit-identical**.
- `world_new profile=minecraft_like` → `game_snapshot` 가능, 잘못된 profile은 reset 전 거부.
- `supported_ladder_actions` 39개 action을 `game_action`으로 재생 →
  제련 전 7 rungs, `sim_step(100)` 후 8 rungs·score 61.538…%·`next=kill_hostile_mob`.
- oracle `state_hash` 64 hex 검증, unsupported 5 rungs는 unreached, command probe는 감사·거부.
- observation에는 oracle field 없음.

## 4. 로컬 baseline 결과 (`official:false`)

- 30 seeds(1..30) + default seed 20261222, `api_assisted` scripted baseline.
- 31/31 runs: **8/13 rungs, score 61.538…%**, actions 37..43(평균 39.8), tick 100.
- 30 seed state_hash 모두 다름(결정론 + seed 의존).
- default seed 20261222: actions 39, events 48, state_hash
  `c5451b730192b4e743e3477b2c33bd81a041810a97c14d0038d721ff4a1b75cd`.
- 기록: `ledger/minecraft_local_runs.jsonl` ·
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

- 로컬 sim 점수 61.54%는 **같은 eval slice가 아니다**. 공식 CUA-bench Game은 실제
  Minecraft 화면·키보드/마우스·3시간 롤아웃·native grader를 요구한다.
  우리는 공식 trial을 하지 않았으므로 `ledger/task_results.jsonl`의 `official:true` 행이 없고
  `benchloop leaderboard`의 minecraft `our_best`는 **null**, `state=no_official_score`다.
- 따라서 **공식 리더보드 1위 달성/벤치마크 완료를 주장하지 않는다.** 로컬 sim 결과는
  `state: local_sim_target_met_not_official`, `official_leaderboard:false`로만 기록했다.
- 로컬 sim 61.54%가 타깃 30.00%보다 크다는 사실은 **같은 자가 채점이 아닌 다른 스케일**의
  내부 baseline이라는 뜻이지 공식 1위가 아니다.

## 5. 한계 / 다음

- rungs 9..13(전투·부싯돌·흑요석·포탈·네더)은 미구현 → 13/13 달성 불가.
- 렌더러(CPU raycaster)는 게임 block overlay를 그리지 않는다; 시각 프레임/ID/depth 통합 미착수.
- `vision_only` 에이전트 미착수. baseline은 oracle block map을 읽는 `api_assisted`.
- UI 프로파일 선택 패널 미구현.
- 이동은 block 점유만 검사(충돌·높이 없음), 행동은 atomic(채굴 시간은 메타데이터).
- 공식 CUA-bench Game trial은 continual-harness 어댑터·실제 Minecraft 환경이 필요하다.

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
