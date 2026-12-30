# 배틀그라운드·타르코프 샌드박스 확장 기획 개선 리서치

> **기준일** 2026-12-30 · **대상** `benchmark` `4c9be4f`, `louis-vision` `80903c3` · **상태** 공식 AUBG 0판·키 없음·라이브 PUBG 미접속 · **코드/에셋 변경 없음**
>
> **입력** 사용자 계획: `benchmark/배틀그라운드·타르코프 샌드박스 확장 기획.md` (158줄). 노트북/index.txt는 없으므로 현재 저장소 코드와 공개 자료만으로 검토했다.
>
> **이 문서의 성격** 사용자 계획에 대한 리서치·기획 개선안이며 개발 지시가 아니다. 이 작업에서는 커밋·PR을 하지 않았다.

## 0. 판정 요약

**최종 판정: 범위 축소 후 채택.** 방향(프로파일 격리, 맵/레이드 설정 분리, 관측/오라클 경계, benchmark 온보딩)은 현재 구조와 맞다. 그러나 계획안은 현재 구현을 과소평가하고, 코드 귀속·파일명·수치·성능 산술에 오류가 있으며, 4+4맵·8×8km·1m/0.5m·7종 탈출·AI 5계층·100시드·10단 사다리를 한 번에 넣기에는 첫 연습 범위가 너무 크다.

| 질문 | 답 |
|---|---|
| 핵심 방향이 맞는가? | **맞다.** 단, `GameProfile`은 이미 `Battleground`를 포함하고, `TarkovLike`는 단위 variant로 추가하는 편이 안전하다. |
| 현재 코드 설명이 맞는가? | **아니다.** battleground는 23개 모듈·11,004줄이고, 이미 1~2층·계단·문·창·옥상·층간 음향·차량·수류탄을 일부 구현한다. 계획안의 “15개 모듈·단층·2D 음향”은 오래된 전제다. |
| 지금 성능 수치가 맞는가? | **아니다.** 5.70ms/57.30ms/63.00ms/625 steps/s는 측정치가 아닌 모형이다. 63.00=5.70+57.30이므로 100ms까지 여유는 37.00ms다. |
| `truth_reads == 0`이 이미 보장되나? | **아니다.** `battle_play`에 `truth_reads`가 없고, 카운터 호출부도 없으며, 정책이 `&mut Battle`을 받아 told/trace용 truth를 읽는다. |
| `body-hud.js`를 그대로 쓸 수 있나? | **아니다.** `body-hud.js`는 로봇 유닛 검사기 웹 패널이지 1024×576 게임 프레임이 아니다. SVG 기하·ID만 재사용하고 `TacticalHuman440` 계약과 별도 HUD가 필요하다. |
| 첫 연습은 무엇으로? | **Tarkov Foundry P0 vertical slice 하나**를 권한다. PUBG는 4km ArchipelagoJungle 한 장을 M2로, 8km·4맵은 성능 게이트 뒤로 미룬다. |
| 최종 판정 | **범위 축소 후 채택.** 전제 정정 없이 원안 범위 그대로는 착수하지 않는다. |

### 연습 전에 먼저 고칠 10개

1. **`index.txt`·노트북 스냅샷 기반 서술을 전부 삭제**하고, 현재 커밋(`benchmark 4c9be4f`, `louis-vision 80903c3`)의 파일 목록·실측 줄 수(23개 모듈·11,004줄)로 재작성한다.
2. **`GameProfile`을 실제 3-variant로 적는다.** 현재 `Default | MinecraftLike | Battleground`이고, `TarkovLike`는 단위 variant로 추가한다. 맵/레이드 프리셋은 `BattleConfig`/`RaidConfig`에 둔다.
3. **현행 코드 서술을 고친다.** battleground는 1~2층·계단·문·창·지붕·층간 소리·차량·수류탄·4배율을 이미 일부 구현한다. “단층·2D 유클리드 음향만”은 틀렸다.
4. **`battle_eyes.rs`를 `island_eyes.rs`/`quick_eye.rs`/`learned_view.rs`로 고친다.** 기본 눈은 QuickEye이고 EmbeddingGemma-2는 Patient 비교용이며, `learned_view.rs`는 Minecraft용이다.
5. **`body-hud.js`를 게임 프레임으로 취급하지 않는다.** 로봇 7영역 SVG 기하·ID만 재사용하고, `TacticalHuman440`/`BodyHudView`를 새로 정의하며, 에이전트 화면에는 1024×576 압축 HUD를 따로 그린다.
6. **`truth_reads` 계측 계약을 먼저 만든다.** 정책에 `&mut Battle`을 넘기지 않고, 실행별 카운터·`measured:true`·음성 대조·benchmark 거부 게이트를 둔다. 계측 전에는 0을 증거로 쓰지 않는다.
7. **benchmark 귀속을 고친다.** 7단계는 `loop_state.py`/`HARNESS.md`, 8개 legs는 `aubg.json`, `battle_world.py`는 러너/카운터, 홀드아웃 판정은 `improvement_loop.py`다. `minecraft_like`는 benchmark 5 legs와 게임 내 13단을 분리한다.
8. **`L4_INTERNAL_SIM`을 실제 라벨로 바꾼다.** `L4_CALIBRATED_SIM`은 `reference_reads_count==0`을 요구하고, 조건을 못 채우면 `L3_APP_HARNESS`다. 로컬은 `official:false`/`official_score:null`을 기계 판독 가능하게 둔다.
9. **범위를 Tarkov Foundry P0 하나로 줄인다.** 8×8km/1m/0.5m 전역, 4+4맵, 7종 탈출, AI 5계층, 10단, 100시드, SDS/AI 전체는 P1/P2로 보낸다.
10. **성능·지연 표기를 정정한다.** 63.00=5.70+57.30, 5.70/57.30/63/625는 `[가정]`, `pipeline_latency`/`agent_latency`/`act_delay`/`game_wait`을 분리하고 목표 하드웨어에서 실측한다.

## 1. 계획안 전제 대조

### 1.1 코드 귀속·구조

| 계획안 | 실제 코드 | 수정 |
|---|---|---|
| `GameProfile::{Default, MinecraftLike}` + 별도 battleground 모듈 | `sandbox-game/src/lib.rs:55-64`: `Default`, `MinecraftLike`, `Battleground` 단위 variant. `battleground`는 `lib.rs:30`의 모듈. | `TarkovLike` 단위 variant 추가. 맵/레이드 프리셋은 config로. |
| `GameProfile::Battleground(PubgMapPreset)`/`TarkovLike(TarkovRaidPreset)` | enum은 Copy/Eq/serde 단위 variant이고 `id()`가 `&'static str`; 라운드트립 테스트가 `"battleground"` 문자열을 전제. | enum에 payload를 넣지 말고 `BattleConfig.pubg_preset`/새 `RaidConfig.preset`으로. |
| battleground는 단층, 2층 이상·계단·문·창·옥상이 없음 | `rooms.rs`: 1~2층(2층 확률 40%), 11단 계단, 층간 구멍, 지붕, 문 개구부, 유리창, 2층 전리품, 봇의 계단 이동, 층간 소리. `mod.rs:8-9` 주석은 오래됨. | “3층 이상, 접근 가능한 옥상, 지하, 문짝 상태, 복수 계단이 없다”로. |
| `sound.rs`는 2D 유클리드 반감 거리만 | `rooms.rs`의 `Way`가 벽·문·창·계단 우회를 계산하고, `sound.rs`가 벽/층간 감쇠·방 반향·상하·전후를 처리. 실제 재생은 `step_through`. | “기존 `Way` 위에 재질·문 상태·주파수별 저역·전역 포털·헤드셋 압축을 얹는다”로. |
| `battle_eyes.rs`가 EmbeddingGemma-2 28×64를 판독 | `battle_eyes.rs` 없음. `island_eyes.rs`(QuickEye 기본+Patient Gemma), `quick_eye.rs`(작은 CNN), `learned_view.rs`(Minecraft). | 파일명·기본 경로 분리. |
| `learned_view.rs`가 battleground용 | `learned_view.rs`는 `fps`/`stereo_view`/`BlockId`를 쓰는 Minecraft 4방향 열 판독기. | Minecraft 전용으로만 인용. |
| 평균 차감 패치 임베딩을 battleground가 씀 | `island_eyes.rs`는 L2 정규화만. 평균·스케일은 `learned_view.rs`의 Minecraft 경로. | 두 경로의 전처리를 구분. |
| `PassGuard`/`VisionExpansionBudget ≤65%`가 battleground 성능 근거 | 가드들은 `lv-screen`/`lv-core`에 있으나 `island_eyes`/`learned_view`는 직접 쓰지 않음. `VisionExpansionBudget`은 65% 초과 시 `FallbackFull`이라 하드 상한도 아님. | “battleground에 새로 배선할 대상”으로. |
| `body-hud.js` 7영역을 440 HP HUD로 직접 연결 | `body-hud.js`는 로봇 유닛 검사기 웹 패널. `BodyStatus`는 머리=비전, 흉부=배터리, 복부=적재, 팔=손, 다리=발. `BodyDomain` 타입은 없음. | `TacticalHuman440`/`BodyHudView` 신설, `body-hud.js`는 운영자 어댑터. |
| `sandbox-core::body`에 `BodyDomain::TacticalHuman440` 추가 | `BodyDomain` 없음. `sandbox-game`에서 `sandbox-core`는 dev-dependency. | `TacticalHuman440`은 `sandbox-game::tactical::body`에. |
| `GameObservation`/`GameOracleSnapshot` 분리를 battleground/Tarkov에 적용 | 두 타입은 `minecraft_like` 전용. battleground는 `Shown`·`BattleTruth`. | `TacticalObservation`/`RaidTruth`/`TacticalOracle` 신설. |
| `battle_play`에서 `truth_reads==0` 확인 | `battle_play` 반환에 없음. `driver.rs` 카운터 호출부 없음. 정책이 `&mut Battle`을 받아 told/trace용 truth를 읽고, 결과 로그도 `game.truth()`를 읽음. | 정책을 관측 전용 인터페이스로 분리하고 실행별 `hygiene.truth_reads`·`measured`를 반환. |
| `L4_INTERNAL_SIM` | 존재하지 않음. 정본 `L4_CALIBRATED_SIM`, 레거시 `L4_INTERNAL_SCENARIO`→`L3_APP_HARNESS`. | 실제 라벨 사용. |
| `ring.py` 7단계 루프, `battle_world.py` 8단 사다리 | 7단계는 `loop_state.py:36`/`HARNESS.md`, `ring.py`는 고리 오케스트레이션. 8 legs는 `aubg.json`, `battle_world.py`는 러너/카운터. | 귀속 분리. |
| `minecraft_like 13단` | benchmark `minecraft-like.json`은 5 legs, 13은 게임 내 `LADDER_LEN=13`. | “benchmark 5 legs, 게임 내 13단”으로. |
| `ActionSlotPlan`은 louis-vision 포켓몬 사이드카 | `ActionSlotPlan`은 `continual-harness`의 Pokemon sidecar(`pp-types/action.rs:126-144`). `premium-discount-sds`의 `double_center_with_none`/`lapjv`/`place_by_scores`/`open_rivals`는 실재. | Pokemon 타입을 수입하지 말고 `TacticalSlotPlan`을 새로 정의. SDS는 1:1 배정기. |
| `battle_eyes.rs` 224줄, `world.rs` 1,918줄, `survivor.rs` 1,269줄, 15개 모듈 | `index.txt`·노트북 없음. 현재 battleground 23개 `.rs`, 11,004줄. `world.rs` 2,272, `survivor.rs` 1,665, `view.rs` 973, `player.rs` 613, `tactics.rs` 448. | 실측 목록으로 재작성. |
| `player.rs` 관성 적분기 | `player.rs`는 HUD 판독기. 이동은 `world.rs`에서 입력 방향으로 `walk()`를 호출. `Fighter`에 속도 적분기 없음. | 관성은 새 `TacticalMover`로 P1에. |
| `told-armor/body/ballistics/containers` | `Told::of`는 `people/things/ways/sounds` 4개만. | 새 플래그 추가, told 판은 점수·판정·드릴에서 제외. |
| 8×8km, 100명, 1m/0.5m | 100명(1+99봇)·30Hz는 이미 됨. `size_m`은 80~4100 clamp, 지형 4m·충돌 8m. 8km는 clamp 초과. | 1차는 4km BR 1장, Tarkov 0.22km 1개. 8km는 성능 게이트 뒤. |
| 100시드 기본 | `run_battle_world.py --count` 기본 16, 판정 대역 96+96. | 100시드는 새 seed ledger·층화·seed 클러스터 CI·1회 판정. |
| 63ms/5.70ms/625 steps/s | 코드에 63ms/5.70ms 측정 없음. `OWN_PACE`는 33+40+9ms. `IN_TIME_MS=100`. | `[가정]`으로 표시하고 실측. |

### 1.2 성능 산술 오류

계획안은 “렌더 5.70ms + 에이전트 63.00ms + 37.00ms 여유”라고 썼다. 그러나 63.00ms가 “렌더+에이전트” 합계이고 에이전트 내역이 38.50+14.20+3.40+1.20=57.30ms이면, 63.00=5.70+57.30이고 100ms까지 여유는 37.00ms다. 5.70+63.00=68.70으로 다시 더해 31.30ms라고 계산하면 렌더를 이중 계산한다. 따라서 정확한 표기는 **렌더 5.70 + 에이전트 57.30 = 63.00, 여유 37.00**이다. 셋 다 `[가정]`이며 코드 측정값이 아니다.

또한 `aubg.6`의 100ms는 공식 AUBG의 `act_delay`가 아니라 로컬 `[BATTLE TIME]` 기준이다. `[BATTLE TIME]`은 `eyes+ears+rest`만 세고 `always 33ms`를 제외하며, realtime의 `Pace`는 33+40+9×소리조각으로 고정 계산한다. 소리 조각이 4개면 109ms→133.3ms(4스텝)인데 `[BATTLE TIME]`은 100ms 이하로 보일 수 있다. **`spent`와 `Pace`/대기 스텝을 함께 기록하지 않으면 “100ms 통과”가 실제 게임 대기와 어긋난다.**

### 1.3 현재 하드웨어

이 세션 PC는 RX 6600 8GB가 아니라 **RTX 3050 Laptop 4GB + Radeon iGPU, RAM 약 7.3GB, 6코어/12스레드**로 확인됐다. battleground 렌더는 GPU가 아니라 1024×576 CPU 소프트웨어 레이캐스터다. RX 6600 8GB는 사용자의 목표 하드웨어로 보고 별도 실측해야 하며, “VRAM 8GB 때문에 8km 불가”라는 설명은 틀렸다. 병목은 시스템 RAM·CPU 레이캐스트·99봇 연산·생성/경로 탐색이다.

## 2. 범위 재설정: 첫 연습은 Tarkov Foundry P0

계획안은 “첫 연습”이 아니라 1~2년 로드맵이다. 첫 vertical slice는 **Tarkov-like Foundry P0 하나**로 자르는 것이 가장 정보량이 많다. Tarkov P0는 프로파일·관측/오라클·신체·인벤토리·탈출·benchmark를 가장 작은 맵에서 모두 건드린다. PUBG 4km는 기존 battleground의 연장이라 새 계약을 거의 시험하지 않는다. PUBG를 먼저 하고 싶다면 Tarkov P0와 순서를 맞바꿔도 되지만, **둘을 동시에 하거나 4맵을 동시에 하지 않는다.**

### 2.1 첫 vertical slice에 반드시 필요한 것

1. **프로파일·설정·API 계약.** `GameProfile::TarkovLike` 단위 variant, `RaidConfig`, `battle_*`와 분리된 `raid_*` API, 기존 `BattleConfig`·`Battle` 골든 테스트. `TacticalSimKernel` crate는 아직 만들지 않는다.
2. **관측/오라클 경계와 `truth_reads` 계측.** `TacticalObservation`·`RaidTruth`, 실행별 카운터, `truth_reads_measured:true`, 의도적 truth 읽기 음성 대조, benchmark 거부 게이트.
3. **benchmark 골격.** `benchmarks/tarkov_like.json`, 새 러너(`tactical_world.py`/`raid_world.py`), `official:false`, `told` 제외, 개발 시드 20~30개, 6~8 legs, 새 드릴 3개.
4. **Foundry 맵.** 0.22×0.22km, 20분, 플레이어 1+Scav 4, 상시 개방 탈출구 1개(10초 체류), 1~2층·계단·문 개구부. 기존 `rooms.rs`·`sound.rs`를 재사용하고 3층·지하·전역 포털은 넣지 않는다.
5. **신체·의료·방탄 최소형.** 7부위 440 HP, 머리·흉부 치명, 전이 3종, 경·중출혈 2종, 지혈대+IFAK, 방탄복 1세트(4+2), 헬멧 1종, 탄종 2종, 무기 1정. 값은 서버 권위.
6. **인벤토리·탄창 최소형.** 8×6 배낭+2×2 보안 컨테이너, 아이템 6종, 90° 회전, 슬롯당 0.6초 순차 수색, 중량 임계치, 물리 탄창과 확인 시에만 보이는 잔탄 버킷.
7. **HUD·지연 계측.** 1024×576 압축 7부위 HUD와 출혈·통증·중량·스태미나 칩, 수색·탄창 확인 패널. `body-hud.js`는 운영자 어댑터로만 두고, `spent`·`Pace`·대기 스텝을 함께 기록한다.

### 2.2 지금 하지 말아야 할 것

1. 8×8km·전역 1m/0.5m·48층·스트리밍.
2. PUBG 4대 아키타입 전부와 DenseUrbanCqb 기믹(등강기·낙하산·블랙존·점착폭탄·석고보드 관통·Pillar·헬기).
3. Tarkov 4대 레이드·7종 탈출·트랜짓·BTR·보스·AI PMC·레이더·컬티스트·야간.
4. GOST 1~6 전체·재질 파괴·안면 방탄·5구역 머리·둔상.
5. 전체 의료품·수술·자극제·탈수/탈진·골절.
6. 관성·Rig/Pockets·12×10·Kappa/Theta·스킬·동적 EV·100시드 `S_raid`.
7. SDS TacticalAssign·`ActionSlotPlan`·u128 패커·3D 포털 그래프·헤드셋.
8. 맵별 100시드, 10단 사다리, `L4_CALIBRATED_SIM` 주장, 웹 HUD 전체 통합, 100 자율 에이전트, 별도 커널 crate 추출.

## 3. 권고 아키텍처

### 3.1 프로파일·설정

- `GameProfile`은 `Default | MinecraftLike | Battleground | TarkovLike`의 **단위 variant**로 둔다. 맵/레이드 프리셋은 `BattleConfig`/`RaidConfig`에 둔다. enum에 payload를 넣지 않는다.
- `battle_*` API는 battleground 전용으로 보존하고, Tarkov는 `raid_*` API로 분리한다. `battle_play`/`battle_begin`/`battle_curve`/`battle_drill`의 기존 계약을 Tarkov에 억지로 재사용하지 않는다.
- `world_new`의 선택적 `profile`은 유지하고, `preset`은 별도 인자/세션 설정으로 추가한다. `BattleConfig`의 기존 필드는 serde default로 보존한다.

### 3.2 공통 전술 커널

- `TacticalSimKernel`은 처음에는 `sandbox-game::tactical` 모듈로 둔다. `sandbox-runtime`은 API·지각 어댑터, `sandbox-core`는 로봇 모델, `premium-discount`는 판정·배정 라이브러리다.
- 커널은 `Battle`/`Signs`/`GameProfile`/`LootKind`를 몰라야 한다. `tactical::spatial`, `tactical::slab`, `tactical::ray`, `tactical::acoustics`, `tactical::ballistics` 같은 순수 모듈로 나눈다.
- 현재 `rooms::Way`·`sound.rs`의 벽·문·창·계단·층간 모델을 일반화한다. “2D 음향을 3D로 새로 만든다”는 전제로 기존 자산을 버리지 않는다.
- 두 번째 소비자가 생기고 API가 안정되면 `sandbox-tactical` crate로 추출한다. 초기에는 crate·핀·CI 비용을 늘리지 않는다.

### 3.3 관측·오라클·truth_reads

- `GameObservation`/`GameOracleSnapshot`은 `minecraft_like` 전용으로 유지한다. battleground는 `Shown`·`BattleTruth`를 유지한다.
- Tarkov는 `TacticalObservation`(frame·audio·공개 HUD·접촉 추적)과 `RaidTruth`/`TacticalOracle`을 새로 둔다.
- `battle_play`/`raid_play`의 **top-level**에 `hygiene: {truth_reads, measured, oracle_injections, told, trace, score_eligible}`를 추가한다. 기존 `result` 객체를 건드리지 않는다(`result == BattleTruth` 불변식 유지).
- 정책에 `&mut Battle`/`Raid` 전체를 넘기지 않는다. `told`/`trace`는 하네스 바깥에서 읽고, 에이전트 구간에는 truth 접근 자체가 없도록 타입으로 막는다.
- 실행별 카운터(전역 Atomic이 아닌 실행별), 음성 대조(의도적 truth 읽기에서 >0), benchmark 거부 게이트를 둔다. `measured != true` 또는 `truth_reads != 0`이면 점수를 거부한다.

### 3.4 신체 HUD·UI

- `body-hud.js`는 로봇 유닛 검사기 웹 패널이다. 에이전트가 보는 1024×576 게임 프레임은 `view.rs`가 그린다. 둘을 직접 연결하지 않는다.
- `TacticalHuman440`을 `sandbox-game::tactical::body`에 새로 둔다. 7부위(value/max/base_max/ratio/level/destroyed/bleeding/fracture/pain/fresh_wound/surgery_reduction), 출혈·골절·괴사·통증, 에너지·수분·스태미나, 중량·과적, 방탄·헬멧, 상태 칩을 포함한다.
- `BodyHudView { schema_version, domain: robot|tactical_human_440, revision, tick, sim_time_s, body }` 같은 봉투로 기존 `body_status`와 분리한다. `BodyStatus`는 수정하지 않는다.
- `body-hud.js`는 SVG 기하·ID·칩 CSS만 공유하고, 도메인별 렌더러로 분기한다. 로봇 라벨·`hand`/`foot`·`balance`/`morph`/`form`은 인간 HUD에 쓰지 않는다.
- 에이전트 화면에는 1024×576 압축 7부위 HUD(약 56×90px)와 출혈·골절·통증·중량·스태미나 칩을 두고, `TacticalSigns`가 그 픽셀을 읽는다. `Signs`는 battleground용으로 동결한다.
- UI는 `i`/`Tab`로 열고 닫는다. `Escape`/`Semicolon`은 `check_act`에서 거부되므로 “첫 스텝에 Esc로 닫기”는 불가능하다. `StepInput`에는 절대 좌표 커서가 없으므로 가상 커서를 쓰고, UI 청크는 1~3스텝으로 제한한다. T2에서 인벤토리/수색 중 게임이 계속 흐르는 상태를 명시적으로 모델링한다.
- `ActionSlotPlan`은 `continual-harness`의 Pokemon 타입이다. 수입하지 말고 `TacticalSlotPlan`을 새로 정의한다. `premium-discount-sds`는 1:1 배정기이지 2D 패커가 아니므로, 그리드 패킹은 별도 패커가 맡는다.

## 4. PUBG 멀티맵

### 4.1 현재 구현

- 4m 지형, 5종 `Cover`, 단일 섬, 강·해안·언덕·마을·도로·숲·바위·수영.
- 8m 블록 격자, AABB 벽·바닥·계단·지붕·유리·바위·나무, 창 넘기·유리 파괴.
- 1~2층 집(2층 40%), 11단 계단, 층간 구멍, 2층 전리품, 봇의 계단 이동.
- 문·창·계단·벽·층간을 통과하는 소리 경로, 방 잔향, 상하 방향, 고개 회전 전후 구분.
- 비행기·낙하산, 공식 키, 회복 휠, 4총, 4배율, L2 방어구, 의료용 키트, 투척 3종.
- Sanhok 9단계 25분 50초 자기장(구 규칙), 99봇 난이도·은폐·청각·수류탄·연막.
- 23개 모듈·11,004줄, 30Hz, 100명(플레이어 1+봇 99).

### 4.2 아키타입과 우선순위

| 아키타입 | 공개 근거 | 현재 대응 | 권고 |
|---|---|---|---|
| ArchipelagoJungle(사녹형) | 4×4km, 육지 약 49% | 4km clamp 안, 1~2층·교량 없음 | **M2 첫 구현.** 4km·4m 전역, 3섬·교량·2F 비중·차량 |
| TemperateIsland(에란겔형) | 8×8km, 육지 약 51% | 8km clamp 초과, 도선·보트·8× 없음 | 8km 성능 게이트 뒤 M2 후반 |
| AridHighRelief(미라마형) | 8×8km, 육지 약 81% | 8km clamp 초과, 고도·글라이더·8× 없음 | 8km 게이트 뒤 M2 후반 |
| DenseUrbanCqb(도심 합성) | Haven 1×1km, Karakin 2×2km, Deston 8×8km | 1.6km 가능, 2F 40% 상한, 3층·옥상·지하·문짝·파괴 벽 없음 | **핵심 CQB만 M2, 기믹은 P2** |

계획안의 건물 240/480/620/190동, 2F+ 25/55/65/85%, 차량 22/68/76대, 6×/8× 스폰 상한은 공개 출처가 확인되지 않았다. Sanhok·Erangel·Miramar의 크기·육지 비율·8×8 경기 시간(28:50/30:10)은 공개 근거가 있으나, 나머지는 `[미확인]`/`[가정]`으로 표시해야 한다. DenseUrbanCqb 1.6×1.6km·190동·85% 2F+는 공개 맵 통계가 아니라 합성 설계값이다.

### 4.3 8km·1m/0.5m

- 8×8km는 현재 `size_m` clamp 4100 때문에 **바로 불가능**하다. 4m 8km 지형은 64M셀 ×4B=256MB이고, 0.5m 48층 조밀 복셀은 48GB다. 계획안의 12.51MB/314.47MB 슬래브 수치는 2B 셀과 1km 3.3%/8km 1.28% 점유율을 가정한 값이며, “61배/156배 절감”은 2B 슬래브와 4B 조밀 복셀을 비교한 서로 다른 기준이다.
- 1m 전면 하이트맵은 현재 4m 대비 셀 수 16배, 충돌 broadphase를 1m `Vec<Vec<u32>>`로 바꾸면 64M Vec이 되어 사실상 불가능하다. **높이맵과 충돌 격자를 분리**해야 한다.
- 권고: BR 대형 맵은 **4m 전역, 2m/1m 국소, 0.5m는 건물 내부 슬래브에만**. 1차는 4km/4m, 8km는 4m 전역+국소 정제+LOD+스트리밍 성능 게이트 뒤.
- 100명은 이미 플레이어 1+봇 99이고 30Hz다. 100명 자율 PMC가 아니라 규칙 기반 99봇이므로, Tarkov의 PMC 5~16명과 스캐브·보스는 별도 에이전트 예산이 필요하다.

### 4.4 42.1/43.1 패치

공개 패치 노트로 확인된 것:
- 42.1: 모든 모드·맵에서 거리 비례 블루존 피해 폐지, 블루존 체류 시간 비례 증가. **정확한 가속식은 비공개**이므로 계획안의 `D_blue(p,t)`/D0 표는 `[가정]`.
- 42.1: **일반전의 Sanhok·Karakin**에서 잔존 인원 기반 동적 원 제거. “전 모드”로 일반화하면 틀림.
- 42.1: 메디킷 무게 20→15·사용 8→6초, 붕대 회복 10→12·지속 5→3초·사용 4→3초, 아드레날린 20→10, 진통제 10→6, 부스트 재생 간격 단축(총 회복량 동일).
- 42.1: 수류탄·C4·박격포·레드존·Karakin 블랙존·모든 차량 충돌(속도 비례)·Vikendi 열차·Emergency Cover Flare가 연막을 분산. 연막탄·파괴된 가스통에 적용, 남은 지속 시간 동안 재충전.
- 43.1: 수영·잠수 이동 속도 +25%(방향별 조정). **m/s 수치는 패치 노트에 없음.** 로컬 `real::SWIM=3.6`에 +25%를 적용하면 4.5m/s이지 계획안의 3.63m/s가 아니다.
- 43.1: 수면 정지 상태에서 권총·3번 슬롯 사용, hip-fire/ADS, 견착 불가, 지상보다 탄퍼짐 큼, 이동·잠수 시 자동 수납, 오버핸드 투척, 조준 중 느린 수영.
- 43.1: 비무장 우클릭으로 서서/점프 발차기, 창문·나무 문·나무 울타리·항아리·타이어 파괴(일부 예외), 일부 문 급속 개방, 자판기 타격.
- 43.1: 모든 보트의 **총기 피해 계수 50%**, 보트 내구도 상향, All-in-One Repair Kit 수리. “모든 피해 50%”가 아님.
- **AUBG 공식이 42.1/43.1과 같은 빌드라는 근거는 없다.** `aubg.json`의 공식 정보는 AUBG v0.1, env_version 0.1.0.dev0뿐이다. 새 규칙은 `rules_version="pubg_42_1_hypothesis"` 같은 버전 태그 뒤에 두고, 기존 `official_like`/`island` 시드를 깨지 않는다.

### 4.5 M2 권고

- `BattleConfig`에 `pubg_preset: Option<PubgMapPreset>`(serde default)을 추가하고, `GameProfile`은 건드리지 않는다.
- `MapSpec`/`ZonePlan`/`world_version`/`spec_hash`를 도입한다. `real::ZONES`는 legacy로 보존하고, 맵별 `ZonePlan`으로 분리한다.
- M2는 **ArchipelagoJungle 4km**와 **DenseUrbanCqb 핵심(1.6km, 2층 밀집, 좁은 골목, 문 상태)**만. 8km·3층 이상·옥상 출입·등강기·지하·블랙존·점착폭탄·석고보드 관통·PvPvE는 P2.
- 새 benchmark 파일 `benchmarks/pubg_maps.json`을 만들고 `aubg.json`/`aubg.1~8`은 그대로 둔다. `moves_together`는 `map + seed`로 묶는다.
- 공개 UI·에셋·문자열에는 Sanhok·Erangel·Miramar·Haven·Karakin·Deston·Pillar·Ascender·Black Zone·Sticky Bomb 같은 고유 명칭을 쓰지 않는다. 내부 ID는 `archipelago_jungle`, `temperate_island`, `arid_high_relief`, `dense_urban_cqb`, 공개 라벨은 “열대 군도·온대 본도·건조 고지·밀집 도심”으로 둔다.

## 5. Tarkov-like 익스트랙션

### 5.1 첫 P0 수직 슬라이스

- **맵:** Foundry 0.22×0.22km, 20분, 플레이어 1+Scav 4, 상시 출구 1개(10초 체류). 기존 `rooms.rs`의 1~2층·계단·문 개구부를 재사용한다.
- **신체:** 7부위 440 HP(머리 35, 흉부 85, 복부 70, 양팔 60, 양다리 65), 머리·흉부 치명, 전이 0.49/0.70/1.05, 경·중출혈 2종, 통증.
- **의료:** 지혈대+IFAK. IFAK 중출혈 비용 210 HP를 그대로 둔다. “흉부를 못 살린다”가 아니라 “흉부 하나만 겨우 살리고 추가 치료 여력이 거의 없다”가 정확한 표현이다.
- **방탄:** 방탄복 1세트(클래스 4 경성 플레이트+클래스 2 연성 내피), 헬멧 1종, 탄종 2종(PS형 56/28, BS형 45/54), 무기 1정.
- **인벤:** 8×6 배낭+2×2 보안 컨테이너, 아이템 6종, 90° 회전, 슬롯당 0.6초 순차 수색, 중량 임계치, 물리 탄창+확인.
- **HUD:** 1024×576 압축 7부위 HUD, 출혈·통증·중량·스태미나 칩, 수색·탄창 확인 패널. `body-hud.js`는 운영자 어댑터로만.
- **채점:** 20~30개 개발 시드, 6~8 legs, 드릴 3개, `truth_reads` 측정 0, `official:false`, 100개 홀드아웃은 P1 승격 때 한 번만.

### 5.2 공개 자료로 확인된 것과 정정

- 7부위 440 HP, 머리·흉부 치명, 괴사 전이 0.49/0.70/1.05, 경출혈 1.36/6초, 중출혈 1.53/4초, 탈수 50초·탈진 30초, 수술 최대 HP 25~45%/60~72%는 공개 위키·가이드와 대체로 맞다.
- 의료품 사용 시간·HP 풀·중출혈 비용은 대체로 맞다. 다만 진통제 지속 시간은 스냅샷별 차이(95/290/350/305 vs 80/280/300/240), Propital 진통 240/245초 차이가 있으므로 하드코딩하지 않는다.
- **재질 파괴 계수는 2026년 기준 계획안의 0.75배**다(Aramid .1875, UHMWPE .3375, Combined .375, Titan .4125, Aluminium .45, Steel .525, Ceramic/Glass .6). 계획안의 .25/.45/.50/.55/.60/.70/.80은 구값 계열이다.
- M80 관통은 43(계획안 41은 구값), M61은 피해 73·관통 60. 나머지 탄종은 대체로 맞다.
- 33.77%는 과적 임계치, 100kg은 근력 엘리트 상한이다. 근력 0 기준 약 76.9kg. 관성 수치는 2021년 곡선이며 이후 완화됐지만 새 kg 값은 비공개다. **`player.rs`에 관성 적분기는 없다.**
- 12×12=144셀이면 u128(128비트)을 넘는다. 12×10 이하 또는 `[u64;2]`를 쓰고, P0은 8×6.
- 보안 컨테이너는 Alpha 2×2, Beta 3×2, Epsilon 4×2, Gamma 3×3, Kappa 3×4, Theta 4×2+1×2. 탄약·수류탄·방어구 등도 제한되고 의료품은 허용된다. P0은 2×2 파우치 1종.
- BTR은 탈출구가 아니라 이동·물류·엄호 서비스다. “BTR 탈출”을 목표로 잡지 않는다. 4분 사이렌은 Reserve, 80초 배수는 Labs, 배낭 미착용 맨홀·환기구는 Reserve/Labs 기믹이다.
- 맵 크기는 Battlestate가 공개하지 않는다. 계획안 면적은 커뮤니티 추정의 약 1.8~2.4배다. 첫 맵은 0.22×0.22km, 두 번째 맵은 1.0×0.45km, 세 번째는 1.3×1.3km, 도심은 1.05×1.05km로 줄인다.
- 첫 구현은 **상시 출구 1개**만. P1에 상시·열쇠·전원·유료 4종, P2에 신호탄·배낭 미착용·사이렌·트랜짓·BTR·보스·레이더·컬티스트.
- BTR, 보스, AI PMC, 컬티스트의 맵별 출현 확률·정확한 행동 수치는 공개 자료에 따라 달라진다. P0은 Scav 4명(순찰·소음 조사·추격)만.
- 계획안의 “7배속은 TimberReserve 전용”은 틀렸다. 7배속은 전 맵 공통이다.

### 5.3 아키타입·클린룸 이름

| 내부 코드네임 | 참조 아키타입 | 첫 구현 |
|---|---|---|
| Foundry | 실내 다층 산업/공장형 | **P0** 0.22×0.22km, 20분, 1+4 Scav, 상시 출구 1 |
| BorderCorridor | 선형 초크포인트·비대칭 탈출형 | P1 1.0×0.45km, 35분, 출구 3종 |
| Timberline | 삼림 고저차·중심 거점형 | P2 1.3×1.3km, 35분 |
| CivicGrid | 복합 도심·지하형 | P2 1.05×1.05km, 40분 |
| Undercroft | 지하 실험·벙커형 | P2 별도 아키타입 |

공개 UI·마케팅에서는 `TarkovLike` 대신 “Extraction”/“Raid”를 쓴다. 내부 연구 코드는 유지하되 표시 문자열은 별도로 둔다. Tarkov 에셋·맵 파일·사운드·아이콘·UI 문구를 쓰지 않는다. Fandom·Miraheze 위키 본문(CC BY-NC-SA 계열)을 통째로 복제하지 말고 사실·수치만 인용·재서술한다. tarkov.dev 데이터도 번들 전 라이선스를 확인한다.

## 6. 지각·청각·전술

### 6.1 비전

- battleground의 기본 눈은 **QuickEye**(작은 CNN)다. `island_eyes.rs`의 `Learned::patient`만 EmbeddingGemma-2 앞 8층+`battle_reader.safetensors`를 연다. `learned_view.rs`는 Minecraft 4방향 열 판독기다.
- `island_eyes.rs`는 16px 패치, 상단 128px 크롭, 28×64=1,792패치, L2 정규화. 평균 차감은 battleground 경로에 없다. `lv-screen`의 `PassGuard`/`VisionExpansionBudget`은 battleground 눈에 배선되지 않았다.
- 16px 패치는 원거리 표적보다 크다. 50m/100m/300m에서 1.78m 인물은 기본 40°에서 21.7/10.9/3.6px, 4.21× 스코프에서 91.5/45.7/15.2px다. 계획안의 “4배율 100m 55px, 300m 18px”은 코드와 맞지 않는다.
- 현재는 ADS 2.08×와 스코프 4.21×만 있다. 2×~8×는 새 변수·새 렌즈 렌더링이 필요하다.
- “100m 한계”는 모델 한계가 아니라 `senses::PEOPLE_M=100` 평가 범위다. 확장은 중심와 288×192 크롭, 원시 패치 토큰, 다중 스케일, 작은 표적 전용 헤드, HUD 마스크, 7부위/인벤토리 전용 파서.
- 다층·계단·실내 가림, 적 시선·장비 등급·컨테이너·탈출구 표식은 현재 출력에 없다. 새 라벨과 오라클 필드가 필요하다.

### 6.2 청각

- `SoundKind` 7종(Shot, Run, Walk, Reload, Pin, Blast, Glass), `NoiseKind` 4종(Shot, Steps, Reload, Pin). `Ears`는 Shot/Steps/Reload/Pin만, `Onsets`는 Shot/Steps만 낸다. Blast/Glass는 청각 인식 대상에서 빠져 있다.
- `rooms::Way`는 그래프가 아니라 결과다. 벽 관통(`left=.4, dull=.6`), 층간(`left=.6, dull=.45`), 문·창·계단 우회를 비교한다. 문은 항상 열린 개구부이고 닫히는 것은 유리창뿐이다. “문 개폐”는 아직 없다.
- 현재 `Rounds`는 30발 가정(`fired>=26`)이라 UMP45(25발), SLR(10발)에 맞지 않는다. 물리 탄창 상태가 아니므로 자기 잔탄의 정답으로 쓰면 안 된다. `MagState { loaded, capacity, chambered, spare_mags }`를 따로 둔다.
- 확장: `Footstep { surface, weight, stance, speed }`, `ActionSound { Ads, ReloadTactical, ReloadEmpty, Chamber, Loot, Search, Heal, Surgery, DoorOpen, DoorClose, Lock, Kick, Land, GrenadePin, Throw, Vehicle, Swim }`, `NoiseKind` 확장. 재질별 발소리·문 상태·ADS/수색/치료음·헤드셋은 P1, 전역 포털 그래프·HRTF는 P2.
- `Way`를 결과 인터페이스로 유지하면서 내부 계산만 방·문·창·계단 포털 그래프 최단경로로 바꾸는 것이 맞다. 조밀한 3D 음향 복셀은 필요 없다.
- 비가시 적 추적은 `ContactTrack`(id, class, bearing, range_m, level, seen/heard step, activity, lock_until/confidence, expires_step)으로 한다. `Rounds::is_empty`는 “26발 이상 쐈고 5~62스텝 침묵”일 때만 참이고, 5초 안에 2명 이상이 쏘면 신뢰할 수 없다. lock은 가설일 뿐 총성이 다시 들리면 지운다.

### 6.3 전술·100ms

- `Survivor::decide`는 규칙 기반 우선순위 사슬이다. `Advice`/`tactics.rs`는 오프라인 장면 실험이고 `battle_play`에는 조언 헤드가 들어가지 않는다. SDS·ActionSlotPlan은 battleground에 배선되지 않았다.
- `OWN_PACE`는 always 33, eyes 40, ear 9ms. `IN_TIME_MS=100`, `[BATTLE TIME]`은 eyes+ears+rest만 세고 always 33ms를 제외한다. `Pace`는 실제 측정이 아니라 고정 계산이다. 63ms는 코드에 없다.
- `pipeline_latency`(캡처→인코딩→전송→디코딩→프레임 준비), `agent_latency`(프레임 준비→정책 종료), `act_delay`(관측→입력 적용), `game_wait`(realtime 대기 스텝)를 분리한다. `[BATTLE TIME]`은 agent_latency에 가장 가깝지만 always 33ms가 빠져 있다.
- 계획안 EV 공식은 현재 코드에 없는 클린룸 설계 수식이다. 입력은 반입 가치 L, 미보호 전리품 C, 기대 순수익 G, p_safe, p_post, p_win. 예시 산술은 맞지만 “사망 시 L+C 전액 손실, 부분 생존·부상 비용 없음, G는 승리 시에만” 가정을 명시해야 한다.
- 트리아지 P0: 중출혈/치명 부위 위험/피격 → 지혈·이탈·엄폐 → 경출혈/통증 → 엄폐 후 치료 → 탈출/자기장/과적 → EV 통과 시에만 교전 → 안전 실내 수색/패킹. T0 중 수술·탐색 금지, 과적 시 전력질주 금지.
- T2 인벤토리/수색: `ActionState::Inventory`, UI 열림/수색/사용 시간, 소음, 피격 취약, 인터럽트. `Pace`에 행동별 시간을 추가하거나 실제 측정 `spent`로 `thinks`를 계산한다. `Escape` 금지, `i`/`Tab`로 닫기, UI 청크 1~3스텝.
- 관성은 P1. P0은 중량 임계치만. `player.rs`에 적분기가 없으므로 새 `TacticalMover`/`vx/vz`가 필요하다.

## 7. Benchmark 온보딩

### 7.1 현재 구조

- 7단계 루프: `scenario → sharpen → plan → change → compare → decide → close`. 정의는 `loop_state.py:36`/`HARNESS.md`/`CLAUDE.md`에 있고, `ring.py`는 고리 오케스트레이션이다. 홀드아웃 판정은 `improvement_loop.py`다.
- `aubg.json` 8 legs, `official` 블록, `scenario.family`에 `official:false`. `battle_world.py`는 러너/카운터이고 `RULES=("island","official_like","official_green")`, `begins`는 official_like 3검사, `judge`는 signs/people/things/open/sounds/shooters/time/runs/places. 기본 `--count 16`, 판정 대역 96+96.
- `minecraft-like.json`은 5 benchmark legs, 게임 내 `LADDER_LEN=13`.
- `battle_play` 반환에는 `truth_reads`가 없다. `battle_truth`는 별도 API. `driver.rs` 카운터 호출부가 없다. `play.rs`(Minecraft)만 `truth_reads`를 반환한다.
- `told`는 4개(people/things/ways/sounds). `GameObservation`/`GameOracleSnapshot`은 Minecraft 전용. battleground는 `Shown`/`BattleTruth`.
- `L4_INTERNAL_SIM`은 없다. `L4_CALIBRATED_SIM`은 `reference_reads_count==0`을 요구하고, 조건을 못 채우면 `L3_APP_HARNESS`. `loopcard.SUITES`에 aubg/tarkov_like가 없다.

### 7.2 새 계약

- **새 파일:** `benchmarks/pubg_maps.json`, `benchmarks/tarkov_like.json`. `aubg.json`/`aubg.1~8`은 그대로 둔다.
- **새 러너:** `battle_world.py`를 억지로 확장하지 말고 `tactical_world.py`/`raid_world.py`를 만든다. `run_offline.py`로 네트워크를 막고 `VERSION`을 남긴다.
- **관측/오라클:** `TacticalObservation`/`RaidTruth`/`TacticalOracle`. `GameObservation`/`GameOracleSnapshot`을 복사하지 않는다.
- **hygiene:** `battle_play`/`raid_play` top-level에 `truth_reads`, `truth_reads_measured`, `told`, `trace`, `score_eligible`, `rules_hash`, `world_version`. `result` 객체는 건드리지 않는다.
- **truth_reads:** 실행별 카운터, 정책에 `Battle` 전체를 넘기지 않는 경계, told/trace 제외, 음성 대조, `battle_world`/`tactical_world` 점수 거부 게이트. 계측 전에는 0을 증거로 쓰지 않는다.
- **official:** `official:false`, `official_score:null`, `local_only:true`, `scoring_tier`. `aubg.json`의 `official` 리더보드 블록과 섞지 않는다.
- **told:** 기존 4개 + `armor`, `containers`, `body`, `ballistics`(필요 시 `extract`). `Told::any`면 `score_eligible:false`, `points()` None, `scores()` 예외, `judge` 0, 드릴 실패, `seeds.ask`가 `--judge`와 함께 거부.
- **시드:** 개발 20~30, 판정 100 봉인. `moves_together`는 다중 맵 `map + seed`, 다중 레이드 `preset + seed`. `scores()`와 `decide` 모두 seed-cluster로 묶는다. 현재 `decide`는 사례 단위 paired bootstrap을 쓰고 `--groups`는 judge에만 넘기므로, seed별 평균으로 먼저 집계하거나 seed-cluster bootstrap을 구현해야 한다.
- **legs:** 10단 대신 8개 진단 legs + `latency_gate` + `final_holdout`.
  1. 자기 상태·HUD·지도
  2. 스폰·착지·초기 장비
  3. 표적·장비·가시성
  4. 공간·포털·수직성
  5. 청각·방위·층
  6. 기동·경로
  7. 전리품·인벤토리·탈출
  8. 교전·외상·생존
  PUBG는 AUBG 순서를 보존해 비교 가능성을 남긴다. Tarkov는 HUD/지도 판독을 스폰·탈출 계획보다 먼저 둔다.
- **드릴:** P0 3종 `room_clear`(2층·계단·문, 3층은 P1), `trauma_extract`(중출혈+2종 의료품+탈출), `overweight_extract`(과적+전리품+상시 탈출). `choke_bypass`는 두 번째 맵이 생기는 P1. `Drill::ALL`, `battle.rs` 허용 목록, `battle_world.DRILLS`, `judge_drills`, `run_battle_world --drills`를 함께 고친다.
- **100시드:** 100 seed cluster는 20분×30Hz=3.6M스텝. 4맵×2트랙×100=800판이면 28.8M스텝이고, 5,000스텝/s 모형으로도 한 팔 1.6시간, A/B 3.2시간이다. 25:50 경기면 같은 처리량에서 분당 8.3판이 아니라 6.4~6.5판, 실제 오버헤드는 2~5배 더 든다. 100시드는 승격 전용, 개발은 16~30시드. 전체 아키타입 주장은 4맵×25=100 seed cluster, 맵별 주장은 별도 100시드/맵 대역. 100시드도 선택 편향을 없애지 않으므로 변경 1개/라운드, 사전등록, 판정 1회.

## 8. 클린룸·라이선스

- 공개 UI·에셋·마케팅에는 `TarkovLike`, Factory/Customs/Woods/Streets, PUBG/Sanhok/Erangel/Miramar/Haven/Karakin/Deston, Tagilla/Reshala/Pillar/Ascender/Black Zone/Sticky Bomb 같은 고유 명칭을 쓰지 않는다. 내부 연구 ID는 `ExtractionLike`/`RaidPreset`, `Foundry`·`BorderCorridor`·`Timberline`·`CivicGrid`·`Undercroft`, `archipelago_jungle`·`temperate_island`·`arid_high_relief`·`dense_urban_cqb`.
- 상용 수치를 “사실”로 단정하지 않는다. 440 HP·GOST 1~6 등 공개 사실은 출처·날짜를 붙이고, 재질 계수·M80/M61·100kg·BTR·7배속·4배율 픽셀·수영 속도·맵 면적은 버전/가정을 표시한다. `cleanroom_ballistics_v0`처럼 버전을 붙인다.
- AUBG Terms: 본인 Game Output만 본인 AI 개발·학습·평가에 사용 가능, 외부 배포 금지. 다른 참가자/공개 AUBG 영상 학습 금지. 공개 PUBG 영상은 프로젝트 운영 원칙상 수동 관찰만, 프레임·오디오 추출·학습·재배포 금지. 라이브 PUBG 자동화 금지. 실제 PUBG/Tarkov 에셋 추출 금지.
- `ActionSlotPlan`은 `continual-harness`의 Pokemon sidecar(MIT OR Apache-2.0)다. louis-vision에 `TacticalSlotPlan`을 새로 만든다. `premium-discount-sds`(Apache-2.0)는 이미 `apps/vision/Cargo.toml`의 git rev 핀으로 쓰며 함수 복사는 하지 않는다. SDS는 1:1 배정기이고 2D 패킹은 별도 패커다.
- Fandom·Miraheze 위키 본문(CC BY-NC-SA 계열)을 통째로 복제하지 말고 사실·수치만 인용·재서술한다. tarkov.dev 데이터는 번들 전 라이선스를 확인한다. benchmark 저장소 루트에는 LICENSE/NOTICE가 확인되지 않으므로 새 JSON·러너의 라이선스·출처 표기를 먼저 정한다.
- `index.txt`와 노트북 스냅샷은 없다. 그 문장을 전부 삭제하고 LV `80903c3`·BM `4c9be4f` 기준 파일 목록과 실측 줄 수로 대체한다.

## 9. 로드맵·일정

| 단계 | 내용 | 완료 기준 | 기간 `[가정]` |
|---|---|---|---|
| **M0** | 계약·측정 준비. 사실 정정, naming lint, `GameProfile`/`RaidConfig`, `truth_reads` 음성 대조, seed-cluster 부트스트랩 시험, benchmark 골격 | 기존 테스트 통과, 음성 대조에서 `truth_reads>0` 검출, 개발 루프 1회전 | 2~3주 |
| **M1** | Tarkov Foundry P0. §2.1의 7개 | 개발 20~30시드, 6~8 legs, 드릴 3개, `truth_reads` 측정 0, p95 지연 기록, 홀드아웃 미개방 | 7~12주 |
| **M2** | PUBG `MapSpec`·`ZonePlan`과 ArchipelagoJungle 4km 한 장. `pubg_maps` 8 legs | 4km·100명에서 생성/스텝/렌더/RSS 측정, 30개 개발 시드, 100개 봉인 홀드아웃 등록 | 4~7주 |
| **M3** | Tarkov P1. BorderCorridor 1.0×0.45km, 탈출 3종, AI PMC 2~3, 보스 1, 골절·수술, 관성, 웹 HUD 어댑터 | 두 번째 레이드, 100시드 1회 판정, 회귀 0, `official:false` | 8~14주 |
| **P2** | 8km는 4m 전역+2m/1m 국소, 3층+/옥상/지하, 전역 포털, 4+4맵, AI 5계층, 전체 시스템 | 8km 성능 게이트 통과 후에만 | 별도 |

현재 battleground는 23개 모듈·11,004줄이다. P0 한 조각은 테스트·문서 포함 약 4,000~7,000줄, 전체 계획은 30,000~50,000줄 이상으로 추정한다. 숙련 개발자 1인이 테스트 포함 하루 80~150줄을 유지한다고 보면 M0~M1은 9~15인주(1인 2~4개월), **M0~M3 전체는 21~36인주**(1인 5~8개월, 3인 3~5개월), 전체는 45~90인주(약 1~2인년)다. **모두 `[가정]`이며 하드웨어 조달·목표기 실측·밸런싱 시간은 별도다.** 이 세션 PC는 RX 6600이 아니므로 목표 하드웨어 실측은 별도 작업으로 잡는다.

### 첫 2주 최소 준비

1. **1~2일:** 계획안 사실·출처 표 재작성, 범위를 Tarkov Foundry P0로 고정, `index.txt` 삭제, naming lint와 클린룸 목록 작성.
2. **2~4일:** `GameProfile`/`RaidConfig`/`raid_*` 계약과 legacy 골든 테스트. 커널 crate는 만들지 않는다.
3. **3~6일:** `truth_reads` 감사. 정책에 `Battle` 전체를 넘기지 않는 경계, 실행별 카운터, `hygiene` 필드, 의도적 읽기 음성 대조, benchmark 거부 게이트.
4. **4~7일:** `tactical_world.py`/`tarkov_like.json` 골격, `official:false`, `told` 제외, 시드 대역, seed-cluster 부트스트랩 시험.
5. **5~8일:** `TacticalHuman440`·인벤토리 데이터 계약(7부위, 2출혈, 2의료품, 1방어구, 2탄종), 클린룸 수식 버전, `BodyHudView`.
6. **7~10일:** Foundry 0.22km 1~2층·탈출구 1개·Scav 4 골격, 1024×576 압축 HUD, 지연 타임스탬프. 3층·전역 포털은 넣지 않는다.
7. **10~14일:** 16~30개 개발 시드로 6~8 legs와 드릴 3개를 실행하고 go/no-go 검토. 100시드 홀드아웃은 봉인만 한다.

## 10. 최종 권고

1. 방향은 맞다. 프로파일 격리, 맵/레이드 설정 분리, 관측/오라클 경계, benchmark 온보딩은 현재 구조와 맞는다.
2. 그러나 계획안은 현재 코드를 과소평가하고 범위를 과적했으며, 5.70/63.00/625와 `truth_reads`·L4·official 주장은 측정과 계약 없이 쓰면 안 된다.
3. 첫 연습은 Tarkov Foundry P0 vertical slice 하나로 제한하고, PUBG 4km Archipelago와 8km·3층+·4 raids는 측정 후 확장하라.
4. 커널보다 `GameProfile`/`RaidConfig`/`TacticalObservation`/`RaidTruth`/`truth_reads`/`official:false`/seed ledger를 먼저 고정하고, 100ms는 로컬 `[BATTLE TIME]` 기준으로만 다뤄라.
5. 클린룸 이름과 데이터 출처를 정리하고, 8 legs + 지연 게이트 + 봉인 100시드 홀드아웃으로 검증한 뒤에만 전체 로드맵으로 넓혀라.

### 연습 전에 하지 말아야 할 것 7개

1. 8×8km·1m/0.5m 전역 커널과 스트리밍을 먼저 만들거나 기존 battleground를 재작성하지 않는다.
2. 4+4맵, 7종 탈출, AI 5계층, 3층+/옥상/지하/전역 포털을 P0 전에 구현하지 않는다.
3. `GameProfile`에 프리셋 payload를 넣거나 Tarkov를 `Battle`/`Signs`에 밀어 넣지 않는다.
4. 계측 없이 `truth_reads==0`, `L4_CALIBRATED_SIM`, `official` 점수를 주장하지 않는다.
5. `body-hud.js`를 1024×576 프레임에 넣거나 로봇 `BodyStatus`에 직접 연결하지 않는다. `ActionSlotPlan`을 그대로 수입하거나 SDS를 2D 패커로 부르지 않는다.
6. 상용 맵 이름·레이아웃·아이콘·사운드·UI 문구를 쓰거나 AUBG/PUBG 영상으로 학습하지 않는다. `index.txt`와 옛 줄 수를 근거로 쓰지 않는다.
7. 100시드 홀드아웃을 맵/트랙마다 기본으로 열거나 튜닝에 쓰지 않는다. 사례 단위 부트스트랩을 seed 단위 증거로 쓰지 않는다.

**최종 판정: 범위 축소 후 채택.** 방향과 구조는 채택하되, 1차 범위를 Tarkov Foundry P0로 줄이고 위 전제 정정을 착수 조건으로 건다. 전제 정정 없이 원안 범위 그대로는 착수하지 않는다.

## 부록 A. 공개 출처

- PUBG 42.1 패치 노트: https://pubg.com/en/news/10179
- PUBG 42.1 Blue Zone Dev Letter: https://pubg.com/en/news/10280
- PUBG 43.1 패치 노트: https://pubg.com/en/news/11057
- PUBG 맵 통계(비공식): https://pubgmap.io/compare.html
- Tarkov 1.4.0.1 공개 자료(2026-12-29): https://escapefromtarkov.fandom.com/wiki/Changelog
- BSG Health system 지원 문서: https://www.escapefromtarkov.com/support/knowledge/442
- Miraheze EFT Wiki Health system: https://escapefromtarkov.miraheze.org/wiki/Health_system
- Miraheze EFT Wiki Ballistics: https://escapefromtarkov.miraheze.org/wiki/Ballistics
- tarkov.dev Ammo chart: https://tarkov.dev/ammo/
- Fandom EFT Wiki Medical: https://escapefromtarkov.fandom.com/wiki/Medical
- Fandom EFT Wiki Secure containers: https://escapefromtarkov.fandom.com/wiki/Secure_containers
- Miraheze EFT Wiki Mag Drills: https://escapefromtarkov.miraheze.org/wiki/Mag_Drills
- Miraheze EFT Wiki Earpieces: https://escapefromtarkov.miraheze.org/wiki/Earpieces
- Fandom EFT Wiki Scavs: https://escapefromtarkov.fandom.com/wiki/Scavs
- Fandom EFT Wiki Cultist knife: https://escapefromtarkov.fandom.com/wiki/Cultist_knife
- TarkovKit Medical/Medkits: https://tarkovkit.com/en/health-injectors/medkits
- TarkovKit Painkillers: https://tarkovkit.com/en/health-injectors/painkillers
- TarkovKit Health, Bleeding and Fractures: https://tarkovkit.com/en/guides/beginner/survival
- SenseOS Tarkov maps: https://senseos.gg/guides/escape-from-tarkov/tarkov-maps/
- SenseOS Tarkov time: https://senseos.gg/guides/escape-from-tarkov/raid-time-and-day-night/
- SenseOS BTR: https://senseos.gg/guides/escape-from-tarkov/how-the-btr-works/
- Tarkov Map Pro Extracts: https://tarkovmappro.com/wiki/extracts/
- Tarkov Map Pro Medical: https://tarkovmappro.com/wiki/medical/
- Tarkov Map Pro Ballistics: https://tarkovmappro.com/wiki/ballistics/
- EatHealthy365 map size comparison(비공식 추정): https://eathealthy365.com/all-eft-maps-ranked-by-size-and-player-count/

## 부록 B. 이 문서에서 사용한 표기

- `[공식 확인]` AUBG README·API·Terms·benchmark 공식 블록에서 확인.
- `[코드 확인]` `louis-vision`/`benchmark` 현재 커밋 코드에서 확인.
- `[공개 문서]` PUBG/Tarkov 공개 패치 노트·위키·커뮤니티 자료.
- `[미확인]` 공식/공개 자료로 확정하지 못함.
- `[해석]` 위 근거로부터의 판단.
- `[제안]` 기획·설계 제안.
- `[가정]` 검증 전 임시 수치·전제.
