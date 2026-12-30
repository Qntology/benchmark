# 배틀그라운드·타르코프 차량·IFF·아이템·생존 공통 확장 리서치

> **기준일** 2026-12-30 · **대상** `benchmark` `4c9be4f`, `louis-vision` `80903c3` · **상태** 공식 AUBG 0판·키 없음·라이브 PUBG/Tarkov 미접속 · **코드/에셋 변경 없음**
>
> **입력** 사용자 요청, `benchmark/배틀그라운드·타르코프 샌드박스 확장 기획.md`, 이전 리서치 `docs/BATTLEGROUND_TARKOV_SANDBOX_EXPANSION_RESEARCH_2026-12-30.md`, 현재 두 저장소 코드, 공개 PUBG/Tarkov 자료.
>
> **성격** 이 문서는 리서치·기획 문서이며 개발 지시가 아니다. 차량·IFF·아이템·생존을 한 번에 개발하지 않고, 첫 연습 범위를 Tarkov Foundry P0로 줄인 뒤 차량 V0, IFF/장갑차, 멀티맵 순으로 넓히는 것을 권한다. 이 작업에서 커밋·PR은 하지 않았다.

## 0. 판정 요약

**최종 판정: 범위 축소 후 채택.** 공통 `ProgressionSpec`·`VehicleKernel`·`ItemDef`·`Treatment`·관측/오라클 경계는 현재 구조와 맞다. 그러나 “차량 그래픽·장갑차가 이미 공통으로 있다”, “Tarkov에 플레이어 차량·UCAV가 있다”, “Mumble이 IFF다”, “Blackout이 라이브 상태다”는 전제는 현재 코드·공개 자료와 다르다.

| 질문 | 답 | 근거 |
|---|---|---|
| 자기장(BR)과 탈출(Extraction) 진행을 공통으로 반영할 수 있나? | **구조는 가능하다. 현재 공통 구현은 없다.** `ProgressionSpec`이 `ZonePlan`과 `RaidPlan`/`ExtractionPlan`을 같은 기계로 컴파일한다. | `Battle`은 `Zone`/`phase`를 직접 보유한다. `RaidConfig`·`ExtractionPlan`이 없다. `[코드 확인]` |
| 탈것·장갑차·그래픽 디테일이 공통으로 있나? | **없다.** 현재는 2.5D 차 1종, 플레이어 0번 전용, 운전 중 1인칭 고정이다. 3D 차체·실내·좌석·포탑·장갑·연료·내구도·소리·피격·폭발·자율주행이 없다. | `cars.rs:23-29`, `world.rs:981-986,1140-1145`, `view.rs:293,937-955` `[코드 확인]` |
| 1인칭·3인칭 차량 시점을 공통으로 할 수 있나? | **새로 만들어야 한다.** FPP `DriverEye`와 TPP `Chase`를 같은 `CameraRig`에 둘 수 있다. 현재 운전은 1인칭만 가능하고 자기 차체를 그리지 않는다. TPP는 Tarkov 공식이 아니라 PUBG/벤치마크 확장이다. | `world.rs:1140-1145` `[코드 확인]`, PUBG TPP/FPP `[공개 문서]` |
| 자율주행 두 트랙이 필요한가? | **그렇다.** Track A(장애물·충돌 회피)는 항상 켜고, Track B(팀/적 인지·IFF·ROE)는 Extraction에서만 게이트한다. 현재 `drive_on`은 지도 추종 스크립트다. | `survivor.rs:436-466` `[코드 확인]` |
| Tarkov의 PMC·Scav·UCAV 구분을 쓸 수 있나? | **PMC·Scav·Raider·Rogue·Cultist·Boss/Guard·BTR은 공식 세력이다. UCAV는 공식 진영 목록에서 확인되지 않는다.** 한국 커뮤니티 `U-Cav`는 Player Scav를 뜻한다. 무인차를 원하면 `Unmanned/Drone`을 별도 확장으로 둔다. | Tarkov Player Scav 공지, Scav karma 공지 `[공개 문서]` |
| “멈블”로 벽·문 뒤 아군을 확인할 수 있나? | **Mumble은 Tarkov 공식 IFF/음성 채널이 아니다.** 요구는 벤치마크 확장 `IffChannel::Voice`로 재정의한다. Tarkov 공식 음성은 레이드 내 push-to-talk VOIP다. | Tarkov VOIP 공지, Mumble 공식 사이트 `[공개 문서]` |
| Tarkov식 아이템 수집·저장을 쓸 수 있나? | **방향은 맞다. 현재는 자동 적용 카운터다.** P0는 10종 아이템, 8×6 배낭+2×2 보안, 90° 회전, 슬롯당 0.6초 수색 `[가정]`, FIR은 Survived에서만. | `world.rs:146-172,1534-1560` `[코드 확인]` |
| 배고픔·갈증·골절·출혈·블랙아웃 치료를 넣을 수 있나? | **가능하다. 용어를 먼저 고친다.** Tarkov 공식은 **Energy/Hydration**이고, **Blacked**는 0 HP 부위다. **Blackout(의식 소실)**은 라이브 1.4.0.0 공개 자료에서 확인되지 않는다. P0는 7부위 440, 경·중출혈, 통증, CAT/붕대/IFAK/Analgin, 최소 E/H. | `world.rs:183-243,1514-1519` `[코드 확인]`, Tarkov Health/Medical `[공개 문서]` |
| 첫 연습은 무엇으로? | **Tarkov Foundry P0 하나.** 차량 V0는 M1b, IFF/ROE·장갑차는 M3, 4+4맵·8km·UCAV/무인차·전체 생존은 P2. | `[제안]` |
| 최종 판정 | **범위 축소 후 채택.** “연습 전에 고칠 10개”와 M0/M1 착수 조건을 충족하지 못하면 보류한다. | `[해석]` |

## 1. 현재 코드와 요청의 차이

### 1.1 확인된 현재 구현

현재 `battleground`는 **23개 모듈·11,004줄**이다. 차량·아이템·생존은 별도 시스템이 아니라 기존 `Fighter`·`Loot`·`Signs`·`world.rs`에 붙어 있다. `[코드 확인]`

| 영역 | 현재 코드 | 확인 |
|---|---|---|
| 프로파일 | `GameProfile::{Default, MinecraftLike, Battleground}` 3개 단위 variant다. `TarkovLike`가 없다. | `sandbox-game/src/lib.rs:55-64` `[코드 확인]` |
| 진행 | `Battle`이 `Zone`/`phase`를 직접 들고 자기장을 진행한다. `RaidConfig`·`ExtractionPlan`·`ProgressionSpec`이 없다. | `battleground/world.rs:411-412,443-445` `[코드 확인]` |
| 차량 | `Car { x, z, yaw, speed }` 4필드뿐이다. 플레이어 0번만 운전하고 봇은 운전하지 않는다. | `cars.rs:23-29`, `world.rs:981-986` `[코드 확인]` |
| 차량 표현 | 운전 중 `camera()`는 항상 눈 시점으로 고정되고, `cards()`는 운전 중 자기 차를 그리지 않는다. 다른 차는 2D 빌보드다. | `world.rs:1140-1145`, `view.rs:293,937-955` `[코드 확인]` |
| 차량 기능 | 좌석·동승자·포탑·장갑·차량 체력·연료·소리·피격·폭발·자율주행이 없다. | `cars.rs:1-5`, `sound.rs:19-32` `[코드 확인]` |
| 자율주행 | `Survivor::drive_on`은 지도 위 다음 구역을 향해 키를 누르고 막히면 후진하는 스크립트다. 지각·경로 계획·IFF/ROE·차량 정책이 아니다. | `survivor.rs:436-466` `[코드 확인]` |
| 팀/IFF | `Fighter`에 팀 필드가 없고 `fire()`는 모든 다른 생존자를 맞힌다. `FactionRelation`·`IffQuery`·`RulesOfEngagement`가 없다. | `world.rs:183-243,1634` `[코드 확인]` |
| 아이템 | `LootKind` 9종(Scope 포함), `ALL`은 Scope 제외 8종이다. `Loot`은 6필드 스폰 표식이고 `pick_up()`이 1.8m 내 최근접 1개를 즉시 적용한다. | `world.rs:146-172,1534-1560` `[코드 확인]` |
| 저장 | 인벤토리 그리드·컨테이너·보안 컨테이너·중량·FIR·수색 지연·버리기·아이템 사용 선택이 없다. `fall()`은 총/예비탄만 드롭한다. | `world.rs:1534-1560,1884-1890` `[코드 확인]` |
| 생존 | `Fighter.health: f32`, `medkits`, `heal_left`가 전부다. `start_to_heal()`은 기본 4초, `real` 6초이고 80/100까지 회복한다. 7부위·출혈·골절·blacked·통증·E/H·수술·음식·음료가 없다. | `world.rs:62-63,183-243,1514-1519` `[코드 확인]` |
| 사망 | `DeathCause::{Shot, Zone, Fall}`뿐이다. 차량 하차 사망은 `Shot`으로 기록되고, 고속 충돌은 HP 1로 남긴다. | `world.rs:174-180`, `cars.rs:70-75,100-103` `[코드 확인]` |
| HUD | `Signs`에는 health·medkits·hurt·can_drive·speed 등이 있다. 체력은 240×10 단일 바다. `blind`는 섬광 실명, `hurt`는 붉은 테두리다. | `player.rs:12-38`, `view.rs:50,588-609` `[코드 확인]` |
| 신체 HUD | `body-hud.js`는 로봇 유닛 검사기 웹 패널이다. 7개 ID는 머리=비전, 흉부=배터리, 복부=적재, 팔=손, 다리=발이다. 440 HP 인간 HUD가 아니다. | `sandbox-core/src/body.rs:48-50,191-217`, `apps/vision/ui/js/body-hud.js:8-22,125-160` `[코드 확인]` |
| benchmark | `aubg.json` 8 legs, `battle_world.py` 러너/카운터, 드릴 4종, 기본 16시드, 판정 대역 96+96이다. `battle_play`에 `truth_reads`가 없고 정책이 `&mut Battle`을 받는다. | `aubg.json:28-77`, `battle_world.py:15-29`, `battle.rs:248-255`, `survivor.rs:1124` `[코드 확인]` |
| 공간·음향 | `rooms.rs`는 이미 1~2층, 40% 2층, 11단 계단, 문·창·지붕, 층간 음향을 일부 구현한다. 3층 이상·접근 가능한 옥상·지하·문짝 상태는 없다. `sound.rs`는 벽·문·창·층간 경로와 반향을 모델링하지만 차량·수색·치료·IFF 소리는 없다. | `rooms.rs`, `sound.rs:19-32,161-210` `[코드 확인]` |

### 1.2 사용자 전제 중 먼저 고칠 것

| 전제 | 실제 | 수정 문장 |
|---|---|---|
| “탈것 그래픽 디테일과 장갑차가 공통으로 있다” | 현재 코드에는 3D 차체·실내·장갑차·포탑이 없다. PUBG에는 BRDM-2 같은 장갑차가 있고, Tarkov에는 AI BTR-82A가 있다. | “공통 커널과 3D 표현은 **새로 만들 공통 목표**이며, 현재 공통 자산이 아니다.” |
| “Tarkov는 PMC·Scav·UCAV로 구분된다” | UCAV는 Tarkov 공식 진영 목록에서 확인되지 않는다. 한국 커뮤니티 `U-Cav`는 Player Scav다. | “`PlayerScav`와 `Unmanned/Drone`을 분리한다. PMC·Scav·Raider·Rogue·Cultist·Boss/Guard·BTR은 공식 세력으로 둔다.” |
| “Mumble로 IFF 질의” | Mumble은 별도 음성 채팅 소프트웨어다. Tarkov 공식은 레이드 내 PTT VOIP다. | “벤치마크 확장 `IffChannel::Voice`로 재정의하고, Tarkov 공식 IFF라고 부르지 않는다.” |
| “블랙아웃 치료” | Tarkov의 Blacked는 0 HP가 된 부위다. 의식 소실(Blackout/Unconsciousness)은 라이브 1.4.0.0 공개 자료에서 확인되지 않는다. | “Blacked(부위 0 HP)를 P0에 넣고, 의식 소실은 라이브 근거가 생길 때까지 별도로 두지 않는다.” |
| “배틀그라운드 모드에서는 전부 적” | AUBG는 솔로 1+99봇이라 전원 적대가 맞다. 일반 PUBG 스쿼드·팀 모드는 전원 적이 아니다. | “`all_hostile`은 AUBG형 솔로 BR의 프로파일 규칙으로 두고, 팀 BR은 `FactionConfig`로 분리한다.” |
| “배고픔·갈증” | Tarkov 공식 용어는 Energy/Hydration이다. Hunger/Thirst는 설계 라벨이다. | “공식 용어는 Energy/Hydration, UI·설명에는 배고픔·갈증을 병기한다.” |
| “100ms가 공식 act_delay” | 100ms는 `aubg.6`의 로컬 `[BATTLE TIME]` 기준이다. `spent`는 always 33ms를 제외한다. | “로컬 정책 지연과 공식 act_delay를 분리하고, 대기·통신·치료·수색 시간을 따로 기록한다.” |
| “Tarkov에 플레이어가 운전하는 차량이 있다” | 공개 자료에서 확인되는 것은 AI BTR-82A 서비스와 V-Ex 유료 탈출이다. 플레이어 운전 차량은 확인되지 않는다. | “TarkovLike 차량은 기본 `Disabled`, `Extended` 옵션으로만 연다.” |
| “8×8km를 바로 늘린다” | 현재 `size_m` clamp는 4100이고, 8km 맵은 스트리밍·경로·봇 비용을 다시 재야 한다. | “M2는 4km 한 장, 8km는 P2 성능 게이트 뒤로 보낸다.” |

## 2. 공통 진행: 자기장과 탈출을 같은 상태 기계로

### 2.1 공통과 프로파일별 책임

| 요소 | 공통으로 둘 것 | BR 프로파일 | Extraction 프로파일 | 현재 |
|---|---|---|---|---|
| 시간·틱 | 30Hz 고정 틱, 시드, 리플레이, 이벤트 로그 | 자기장 페이즈 타이머 | 레이드 제한 시간·탈출 채널 | `Battle`만 있음 `[코드 확인]` |
| 지형·공간 | `MapSpec`, LOS·충돌·포털·계단·차량 형상 질의 | 4km/4m, 8km는 P2 | Foundry 0.22km, 1~2층 | 4m 지형·8m 블록·1~2층 `[코드 확인]` |
| 진행 | `ProgressionSpec`/`ProgressionMachine` | `ZonePlan`, `Survive`·`Eliminate`·`Zone` | `RaidPlan`/`ExtractionPlan`, `Extract`·`ReachAndHold`·제한 시간 | `Zone`/`phase` 하드코딩 `[코드 확인]` |
| 차량 | `VehicleKernel`·`VehicleSpec`·`AutonomousDriver`·`VehiclePolicy` | 스폰·연료·폭발·전원 적대 | 기본 비활성, `Extended` 시 IFF/ROE | `Car` 4필드 `[코드 확인]` |
| IFF·피해 | `FactionRelation`·`IffQuery`·`RulesOfEngagement`·`DamagePolicy` | AUBG 솔로: 자기 외 전원 Hostile | 팀/진영 매트릭스, `NoFriendlyDamage` | 팀·IFF 없음 `[코드 확인]` |
| 아이템 | `ItemDef`·`ItemInstance`·`Placement`·`Inventory`·`Container`·`ItemUse` | 자동 적용·집계, 선택적 그리드 | 8×6 배낭+2×2 보안, 수색, FIR | `Loot` 즉시 적용 `[코드 확인]` |
| 생존 | `Treatment`·효과 어휘·관측/정답 계약 | 단일 체력+boost | 7부위 440, 경·중출혈, 통증, 최소 E/H | 단일 `health`+메디킷 `[코드 확인]` |
| HUD·관측 | 1024×576, `TacticalSigns`, `TacticalObservation`, `RaidTruth` | `Signs`·`BattleTruth` 동결 | 새 `TacticalSigns`·`RaidTruth` | `Signs`·`BattleTruth` `[코드 확인]` |
| 오디오 | 음향 질의·포털·이벤트 어휘 | 차량·자기장 | 차량·치료·수색·IFF | `SoundKind` 7종 `[코드 확인]` |
| benchmark | 8 legs+gate+holdout, seed 원장, seed-cluster CI | `aubg` 동결, `pubg_maps` 신설 | `tarkov_like` 신설 | `aubg.json` 8 legs `[코드 확인]` |

### 2.2 공통 진행 인터페이스

`ZonePlan`과 `ExtractionPlan`을 별도 엔진으로 만들지 말고 공통 `ProgressionSpec`으로 컴파일한다. BR은 시간표·자기장 효과·생존/제거 목표가 중심이고, Extraction은 제한 시간·탈출/거점 점령 목표가 중심이다.

```rust
enum ProgressionKind { Zone, RaidExtract }

struct ProgressionSpec {
    kind: ProgressionKind,
    time_limit_s: Option<f32>,
    phases: Vec<PhaseSpec>,
    objectives: Vec<ObjectiveSpec>,
    fail: Vec<FailRule>,
}

struct PhaseSpec {
    id: PhaseId,
    start: PhaseStart,          // After(sec), OnObjective(id), OnAllInside, Manual
    duration_s: Option<f32>,
    effects: Vec<PhaseEffect>,  // Zone, OpenExtract, CloseExtract, SpawnWave
}

enum ObjectiveSpec {
    Survive { until: PhaseId },
    ReachAndHold { area: AreaId, seconds: f32, requires: Vec<Condition> },
    Extract { id: ExtractId, requires: Vec<Condition>, channel_s: f32 },
    Eliminate { faction: FactionId, count: u32 },
}
```

`ZonePlan::compile(map) -> ProgressionSpec`는 BR의 대기·축소·피해를, `RaidPlan { time_limit_s, extraction: ExtractionPlan, progression }`은 EX의 제한 시간·탈출 조건·아이템/점수 계약을 만든다. `ProgressionMachine::tick`은 `PhaseChanged`, `ZoneDamage`, `ExtractOpened`, `RaidWarning`, `ObjectiveProgress`, `Outcome`을 낸다. 에이전트에는 공개 타이머·구역·탈출 가능 여부·목표 진행률만 `ProgressionObservation`으로 가고, `Outcome`과 월드 상태는 시뮬레이션·채점기만 읽는다. `[제안]`

### 2.3 공통 내용 단계 C1~C8 + 지연 게이트 G

| 공통 단계 | AUBG 현재 | Tarkov 8 legs | 정렬 |
|---|---|---|---|
| C1 시작·초기 상태 | `aubg.1` 시작하기 | T2 스폰·초기 장비 | BR은 비행기/낙하/초기 무장, EX는 스폰/장비 |
| C2 자기·HUD·지도 | `aubg.2` 화면의 글자와 지도 | T1 자기 상태·HUD·지도 | 판독기·HUD 계약은 공통, 필드는 프로파일별 |
| C3 대상 인식 | `aubg.3` 사람과 물건 보기 | T3 표적·장비·가시성 | BR people/things, EX 표적/장비/팀 단서 |
| C4 공간·통행 | `aubg.4` 걸어갈 쪽 보기 | T4 공간·포털·수직성 | 문·창·계단·벽·층간 |
| C5 청각·방위 | `aubg.5` 소리 듣기 | T5 청각·방위·층 | 공통 오디오, EX는 층·문 상태 추가 |
| G 제때 답하기 | `aubg.6` 제때 답하기 | 공통 latency gate | 100ms는 내용 단계가 아니라 게이트 |
| C6 이동·탈것 | `aubg.7` 길 찾아 가기 | T6 기동·경로 | 차량/자율주행은 C6 하위 |
| C7 목표 실행 | `aubg.8`의 자기장 위치 | T7 전리품·인벤토리·탈출 | BR은 zone, EX는 extract |
| C8 교전·생존 | `aubg.8`의 교전/생존 | T8 교전·외상·생존 | `aubg.8`은 C7+C8 복합 |

`aubg.1~8`은 역사 ID로 보존한다. 새 공통 스키마에서 `aubg.6`은 `G`, `aubg.8`은 C7+C8로 정렬하지만 `aubg.json`의 8 legs 자체는 바꾸지 않는다. Tarkov는 C1~C8을 모두 채운다. `[제안]`

### 2.4 API 경계

- **`TarkovLike`는 단위 variant로 추가한다.** 현재 `GameProfile`은 `Copy/Eq` 단위 variant이고 `id()`/`from_id()`가 문자열을 왕복한다. 맵/레이드 프리셋을 enum payload로 넣지 않고 `BattleConfig.pubg_preset`과 `RaidConfig.preset`에 둔다. 기존 `"battleground"` 라운드트립 테스트를 유지한다. `[코드 확인]` `[제안]`
- **`battle_*`는 battleground 전용으로 동결하고 `raid_*`를 분리한다.** 현재 `battle_play`는 `GameProfile::Battleground`가 아니면 `NOT_HERE`를 반환한다. Tarkov는 `raid_begin`, `raid_act`, `raid_play`, `raid_truth`, `raid_drill`, `raid_curve`를 새로 둔다. `battle_play`/`battle_begin`/`battle_curve`/`battle_drill`에 Tarkov를 밀어 넣지 않는다. `[제안]`
- **`BattleConfig` 11필드는 보존한다.** 순서·의미·기본값을 바꾸지 않고 새 필드는 `#[serde(default)]`로 추가한다. `Battle`은 BR에 남기고 `Raid`를 새로 두며, 두 월드가 `sandbox-game::tactical` 커널을 공유한다. `[제안]`
- **`world_new`의 선택적 `preset`은 세션 기본값으로만 쓴다.** 실제 판 설정은 `raid_begin { preset }`이 확정한다. 프로파일과 맞지 않는 `preset`은 거부하고, `preset`이 없는 기존 호출은 그대로 동작하게 한다. `[제안]`
- **`TacticalSimKernel`은 `sandbox-game::tactical` 모듈로 둔다.** `progression`, `spatial`, `vehicle`, `iff`, `items`, `body`, `observation` 하위 모듈이 `Battle`/`Signs`/`GameProfile`/`LootKind`를 모르게 한다. 별도 crate는 API가 안정되고 두 번째 소비자가 생길 때 추출한다. `[제안]`

## 3. 탈것·1인칭/3인칭·자율주행·IFF

### 3.1 현재 차량의 정확한 수준

현재 차량은 **플레이어 0번 전용 2.5D 프로토타입**이다. `Car`는 `x`, `z`, `yaw`, `speed`만 갖고, `drive()`는 플레이어 0번만 처리한다. 봇은 운전하지 않는다. 운전 중에는 1인칭으로 고정되고 자기 차체를 그리지 않으며, 다른 차는 2D 빌보드다. 차량 소리·피격·폭발·좌석·동승자·포탑·장갑·연료·내구도·자율주행이 없다. `[코드 확인]`

`drive_on`은 자율주행이 아니다. 지도 위 다음 구역을 향해 키를 누르고 막히면 후진하는 스크립트이므로, 자율주행의 기준선이 아니라 “스크립트 기준선”으로만 비교한다. `[코드 확인]`

### 3.2 PUBG·Tarkov 공개 사실

| 항목 | PUBG | Tarkov |
|---|---|---|
| 플레이어 차량 | 다수 차종. UAZ·Dacia·버기·오토바이·자전거·보트·수상비행정·BRDM-2 등 | **플레이어가 운전하는 차량은 공개 자료에서 확인되지 않는다.** BTR-82A는 AI 운전 서비스다. |
| 장갑차 | BRDM-2: 공수 장갑 상륙 차량, 2500 HP, 4인승, 플레이어 조작 포탑 없음, 타이어 피해 면역. Haven에는 AI Pillar Tactical 무장 차량이 있다. | BTR-82A: 정류장 순회, 택시·창고 배송·엄호 사격 서비스. 공격 전 중립, 엄호 사격 구매 시 적대. |
| 시점 | TPP/FPP 모드. TPP는 `V` 토글, FPP는 고정. FPP 차량은 실내 표현. | Tarkov는 1인칭. 플레이어 차량이 확인되지 않으므로 차량 TPP/FPP는 공식 비교 대상이 아니다. |
| 차량 사격 | 운전자는 보트·BRDM-2를 제외하고 손총기 사용 가능. 동승자는 창문 밖으로 몸을 빼고 사격, 속도 비례 탄퍼짐·반동. | BTR의 엄호 사격은 AI 서비스다. 플레이어 포탑은 확인되지 않는다. |
| 차량 피해 | 엔진 100%/차체 75%/지붕 50% 피해 구역, 일부 차종만 적용. 차량 체력·폭발·연료가 있다. | BTR은 서비스·차량이며 플레이어 차량 내구도 시스템은 없다. |
| UCAV·Mumble | 해당 없음 | UCAV는 공식 진영 목록에서 확인되지 않는다. Mumble은 별도 음성 SW이고, 공식 음성은 레이드 내 PTT VOIP다. |

PUBG의 BRDM-2는 “장갑차”의 좋은 참조지만 **플레이어 조작 포탑은 없다.** 포탑 장갑차를 원하면 PUBG 재현이 아니라 `Extended` 요소다. Tarkov의 BTR은 **AI 서비스**이므로 플레이어가 모는 장갑차와 같은 타입으로 합치지 않는다. `[공개 문서]` `[제안]`

### 3.3 공통 차량 커널과 프로파일별 규칙

| 계층 | 공통 인터페이스 | BR | Extraction |
|---|---|---|---|
| 차량 정의 | `VehicleSpec` (차종·질량·좌석·장갑·연료·무장·시점·오디오) | 일반 차·BRDM-2 | 기본 비활성, `Extended` 시 플레이어 차량 |
| 물리 | `VehicleKernel` (가속·조향·제동·충돌·연료·내구도·탑승자) | 도로/오프로드·폭발 | 확장 차량·탈출 호송 |
| 좌석 | `Occupant`, `SeatGraph` | 솔로 1석, BRDM-2 4석 | 팀 좌석·동승자 사격·하차 |
| 무장 | `WeaponMount` (운전자 손총기·동승자 사격·포탑) | BRDM-2은 플레이어 포탑 없음. 포탑은 확장 | BTR AI 엄호, 플레이어 포탑은 확장 |
| 피해 | `DamageEvent` → `FactionRelation` → `DamagePolicy` → `VehicleRules` → `Health` | 전원 적대, 모든 피해 허용 | IFF/ROE가 피해 허용 여부 결정 |
| 시점 | `CameraRig` (`DriverEye`, `Chase`, `PassengerEye`, `Turret`, `Exit`) | FPP/TPP 선택 | 기본 FPP, TPP는 실험 옵션 |
| 정책 | `VehiclePolicy` (Track A/B, 모드, 상호 거부권) | Track A + all-hostile Track B | Track A + IFF/ROE Track B |
| 관측 | `VehicleSigns` (속도·연료·체력·장갑·좌석·탑승자·포탑·IFF 신뢰도·자율 상태) | HUD | HUD·운영자 패널 |

**공통 목표와 canonical을 분리한다.**

| 요소 | BR | Extraction | 판정 |
|---|---|---|---|
| `UtilityCar` | PUBG 일반 차 canonical | TarkovLike 기본 `Disabled`, `Extended` 시 플레이어 차량 | 공통 커널, 프로파일별 규칙 |
| `ArmoredCar` | BRDM-2 canonical (M2) | 플레이어 장갑차는 `Extended` (M3) | 공통 커널, canonical 분리 |
| BTR AI 서비스 | 없음 | Tarkov canonical (M3/P2) | 플레이어 차량과 별도 타입 |
| `Turret` | BRDM-2은 플레이어 포탑 없음 | `Extended` 장갑차·포탑 (M3) | 확장 기능 |
| `Unmanned/Drone` | 없음 | `Extended` (P2) | UCAV와 U-Cav를 혼동하지 않음 |

`VehicleSpec.origin = Canonical` 또는 `Extended`, `RaidConfig.vehicle_policy = Disabled` 또는 `Extended`를 둔다. TarkovLike 기본값은 `Disabled`다. 켜면 결과에 `canonical:false`, `extended_features:["player_driven_vehicle","autonomy","iff_query"]`를 남기고 UI에 “Extraction(확장)”으로 표시한다. `[제안]`

### 3.4 1인칭·3인칭 차량 시점

- **FPP `DriverEye`**: 실내·대시보드·핸들·거울·자기 차체·계기판. 운전석 시야가 차체와 실내에 가려지는 것을 실제로 렌더링한다. `[제안]`
- **TPP `Chase`**: 차체·좌석·바퀴를 보여주고, 벽·건물에 닿으면 카메라를 당긴다. TPP는 코너 관찰 이점이 커서 FPP와 점수를 합산하지 않는다. `[제안]`
- **`Turret`/`PassengerEye`/`Exit`**: 포탑 조준 원점, 동승자 시점, 하차 위치. M3 확장이다. `[제안]`
- **현재와 차이**: `camera()`는 운전 중 항상 눈 시점이고 `cards()`는 자기 차를 그리지 않는다. 3D 차체·실내·TPP 카메라는 새 작업이다. `[코드 확인]`
- **TarkovLike**: 공식 Tarkov는 1인칭이므로 TPP는 “실험 옵션”으로 표시한다. BR은 PUBG처럼 FPP/TPP를 모두 지원할 수 있다. `[해석]` `[제안]`

### 3.5 자율주행 두 트랙

| 트랙 | 파이프라인 | 활성 조건 | 입력·출력 | 거부권 |
|---|---|---|---|---|
| Track A 장애물·충돌 회피 | Sense → Localize → GlobalRoute → LocalRollout → Speed/Steer → SafetyStop → Recover | **항상** | `VehicleObservation` → `VehicleCommand` (가속·조향·제동) | 충돌 임박 시 Track B 사격 중단·비상정지 |
| Track B 팀/적 인지·IFF·ROE | ObserveEntities → IFFQuery → Classify → ROE → Hold/Engage/Evade → Report | Extraction 또는 `profile.iff` | `VehicleObservation` → `VehicleCommand` (포탑각·사격·질의·하차) | 정지 후 교전·중립 회피, 아군 보호 |

- Track A는 나무·건물·차량·보행자·지형을 구분하고, 충돌 예측 시 속도를 줄이거나 정지한다. `[제안]`
- Track B는 적만 사격하고 아군·중립·Unknown은 사격하지 않는다. BR은 `FactionConfig=all_hostile`이므로 같은 코드를 쓰되 질의를 생략하거나 즉시 Hostile로 분류한다. `[제안]`
- 두 트랙은 **하나의 정책** 안에서 상호 거부권을 갖는다. Track A는 충돌 위험 시 Track B의 사격을 막고, Track B는 정지 후 교전하거나 중립을 회피한다. `[제안]`
- 정책에는 `&mut Battle`/`&mut Raid`나 `FactionRelation` 정답을 넘기지 않고 `VehicleObservation`만 넘긴다. `[제안]`

**V-slice 단계.**

| 단계 | 범위 | 통과 기준 | 시기 |
|---|---|---|---|
| V0 | BR Track A만. 차 1대, 직선 도로 150m, 장애물 1개, 목적지 1개, 봇 없음. FPP/TPP 각각 실행. | 충돌 0·완주·도달 시간·차량 피해. `drive_on` 스크립트와 비교. | M1b |
| V1 | 비적대 보행자 1명, 차량 1대 추가, 정지선·비상정지. | 사람 앞 정지, 차량 회피. | M1b/P2 |
| V2 | EX Track B 정적. 같은 차 1대, 벽/문 뒤 아군 1·적 1, 목적지 1, `Voice` 1채널. | 질의→응답→정지/교전. 아군 피해 0, Unknown 사격 0, IFF 오분류 0. | M3 |
| V3 | 적 이동·사격·기만 응답, 아군 사선 진입. | 포탑/운전자 사격 ROE, 아군 피해 0. | M3/P2 |
| V4 | 다차량·연료·피해·폭발·자율 호송. | BR/EX 같은 `VehicleKernel`, 규칙만 교체. | P2 |

V-slice의 최소 자산은 “일반 차 1대, 직선 도로 150m, 장애물 1개, 목적지 1개, 문 뒤 아군 1·적 1, `Voice` 1개, FPP/TPP 각각”이다. BR 변형은 전원 적대(질의 생략), EX 변형은 같은 차·도로에서 IFF/ROE를 켠다. `[제안]`

### 3.6 진영·IFF·벽/문 뒤 확인

| 이름 | 공식 여부 | 벤치마크 모델 |
|---|---|---|
| USEC/BEAR PMC | 공식 PMC 진영 | 플레이어 진영. 같은 진영이라도 파티가 아니면 자동 아군으로 간주하지 않는다. `[제안]` |
| Scav (AI/Player) | 공식. Player Scav = 한국 커뮤니티 `U-Cav` | `ScavAi`와 `PlayerScav`를 분리. PMC에게 AI Scav는 기본 적대, Player Scav는 조건부 비적대. |
| Raider/Rogue/Cultist | 공식 AI 세력 | `FactionConfig` 관계 매트릭스. Rogue의 USEC/BEAR 관계는 버전 의존. |
| Boss/Guard | 공식 | 보스·경호원 별도 진영/관계. |
| BTR | 공식 AI 차량 서비스 | `NeutralService`. 공격·엄호 사격 구매 시 적대. |
| UCAV/UAV | **공식 진영 목록에서 확인되지 않음.** `U-Cav`는 Player Scav이고 UAV는 퀘스트 소품·배경 | `PlayerScav`와 `Unmanned/Drone`을 절대 같은 타입으로 합치지 않는다. |
| 중립 민간인 | Tarkov 공식 진영으로 확인되지 않음 | 필요하면 `Civilian`을 합성 진영으로 새로 정의. `[제안]` |

요청의 “UCAV”는 문맥상 `U-Cav`(Player Scav)일 가능성이 높다. 만약 무인 전투기를 뜻하면 Tarkov 공식 진영 목록에서 확인되지 않으므로 `Unmanned/Drone`을 별도 확장으로 모델링한다. 두 개념을 한 이름으로 섞으면 “Player Scav에게 IFF 질의”와 “무인기 통신 두절”이 같은 규칙으로 오염된다. `[해석]`

**질의 채널.**

| 채널 | 벽/문 가림 | 응답 지연 `[가정]` | 스푸핑 | 용도 |
|---|---|---|---|---|
| `Voice` | 문·얇은 벽 통과, 두꺼운 벽·거리 감쇠 | 0.4~1.5초 | 쉬움(보이스·언어 위장) | **V-slice 1개 채널**, 문 뒤 확인 |
| `Radio` | 벽 무시, 재밍 시 단절 | 0.2~1.0초 | 중간(채널 혼선·도청) | P1 |
| `Transponder` | 금속·콘크리트 차폐, 중계 필요 | 0.1~0.5초 | 중간(장비 탈취·코드 유출) | P1 |
| `TeamOrder` | 무관, 갱신 지연 | 1~3초 | 낮음 | 권위·보류 명령 |

`IffQuery { id, channel, target_hint, nonce, step }`와 `IffResponse { id, claimed, auth, latency_steps, signal, occluded }`를 둔다. 응답은 `Ally`·`Hostile`·`Unknown`·`None` 같은 참 관계가 아니라 **주장과 인증 결과**다. 적은 무응답·거짓 `Friendly` 주장·재밍·매복을 선택할 수 있고, 아군도 침묵할 수 있다. `[제안]`

**분류 기본값.**

- `Verified + Friendly` → Ally 후보.
- `Claimed`만 있으면 Suspect.
- 무응답·시야 단서 없음 → Unknown. 사격하지 않고 엄폐·재질의한다.
- 명확한 적대 행동·표식 → Hostile.
- 시각·음성·인증이 모순 → Suspect로 보류.

질의 쿨다운 2초·최대 2회/10초, 음성 30m, 라디오 150m, 트랜스폰더는 금속·콘크리트에 차폐된다는 값은 모두 `[가정]`이며 `rules_version`에 묶는다. `[제안]`

**IFF 응답은 관측이다.** 응답 생성기와 채점기만 `FactionRelation` 참값을 읽고, 정책에는 `IffResponse`와 자신의 팀 명단·차량 상태만 간다. 정책이 `FactionRelation`/`RaidTruth`를 읽으면 `truth_reads`가 증가해야 하며, 음성 대조에서 의도적으로 참값을 읽는 정책이 `truth_reads>0`을 검출하지 못하면 계측은 미완성이다. `[제안]`

### 3.7 피해 규칙과 아군 피해 금지

`DamageEvent { source, target, kind: Bullet/Explosion/Collision/Turret/Fall, amount, vehicle, direct }` → `FactionConfig.relation(source_owner, target_owner)` → `RulesOfEngagement`/`DamagePolicy.admit()` → `VehicleRules.modify()`(장갑·피해 구역·탑승자 전이) → `Health.apply()`. `VehicleKernel` 안에 프로파일 분기를 넣지 않는다. `[제안]`

| 사건 | BR(AUBG 솔로) | EX 기본 | EX 하드코어 옵션 |
|---|---|---|---|
| 사격→아군 | 아군 없음(스쿼드 시 `NoDamage`) | 피해 0·사격 차단 | 피해 허용+평판 페널티 |
| 사격→적군 | 허용 | 허용 | 허용 |
| 사격→중립 | 해당 없음(전원 적) | 선공 전 금지, 선공 후 적대 | 동일 |
| 포탑→아군/적/중립 | 아군 없음, 적 허용 | 아군 발사 금지, 적 허용, 중립 보류 | 아군 피해 허용+페널티 |
| 차량 돌진→아군 | 아군 없음 | 피해 0+자동 제동 | 피해 허용+페널티 |
| 차량 돌진→적군 | 허용 | 속도·질량 비례 허용 | 허용 |
| 차량 0 HP→폭발 | 5초 발화 후 폭발 | 동일, 아군 폭발 피해 0 | 아군 피해 허용 |

Tarkov 공식에서 팀 피해를 자동으로 막는 규칙은 확인되지 않았으므로 “아군 피해 금지”를 Tarkov 재현이라고 부르지 않는다. `NoFriendlyDamage`는 **벤치마크 안전 규칙**이고 `FullWithKarma`는 별도 옵션이다. `[공개 문서]` `[미확인]` `[제안]`

`VehicleSigns`에는 속도, 연료, 차량 HP, 장갑, 좌석, 탑승자, 포탑 탄약/열, `relation_belief`(정답이 아닌 믿음), `iff_confidence`, 질의 쿨다운, 충돌 경고, 자율 모드/상태, 목적지/ETA, 링크 상태(무인기)를 둔다. 현재 `Signs`는 `can_drive`와 `speed`만 있으므로 `Signs`는 동결하고 `VehicleSigns`를 새로 둔다. `[코드 확인]` `[제안]`

## 4. 아이템 수집·저장: Tarkov식 그리드·컨테이너·FIR

### 4.1 현재 아이템 코드

현재 `battleground`는 별도 인벤토리가 아니라 **BR용 자동 적용 카운터**에 가깝다. `LootKind` 9종(Scope 포함)과 `Loot` 스폰 표식이 있고, `pick_up()`이 1.8m 이내 가장 가까운 1개를 `taken=true`로 만들고 즉시 적용한다. 수량·내구도·크기·중량·소유자·그리드·회전·FIR가 없다. `[코드 확인]`

| 요소 | 현재 코드 | Tarkov 공개 근거 | 판정 |
|---|---|---|---|
| 아이템 정의 | `LootKind::{Rifle,Ammo,Vest,Helmet,Medkit,Grenade,Smoke,Stun,Scope}`, `ALL`은 Scope 제외 8종 | 무기·탄약·방어구·의료·음식·열쇠·부착물 등 범주와 아이템별 크기·중량·스택 | 공통 `ItemDef`, 프로파일별 허용 범주 |
| 인스턴스 | `Loot { kind, x, y, z, taken, gun }` | 수량·내구도·FIR·위치·회전 | `ItemInstance`+`Placement` |
| 줍기 | 1.8m 내 최근접 1개 즉시 적용 | 컨테이너/시체를 열어 슬롯을 수색하고 그리드로 이동·장착 | BR 자동, EX 명시적 |
| 저장 | 없음 | 2D 그리드, 컨테이너별 레이아웃, 수색 지연, 보안 컨테이너, 중량, 내구도, FIR | P0에 그리드·수색·보안·중량 읽기 |
| 사용 | Medkit 카운터, 재장전, 수류탄·연막·섬광 | 의료·음식·음료·자극제·수술 등 아이템별 채널 | `ItemUse`+`Treatment` |

### 4.2 Tarkov 아이템 구성과 P0·P1·P2

Tarkov의 저장 방식은 “아이템 ID 목록”이 아니라 **정적 정의(`ItemDef`) + 인스턴스 상태(`ItemInstance`) + 배치(`Placement`) + 컨테이너(`Container`)**의 조합이다. P0는 이 구조를 최소한으로 구현한다.

| 범주 | P0 | P1 | P2 |
|---|---|---|---|
| 무기·탄약 | 소총 1, 탄약 1 | 두 번째 탄종, 부착물, 물리 탄창·잔탄 확인 | 전체 무기·탄종·부착물 |
| 방어구 | 방탄복 1 | 헬멧·플레이트·바이저·탄도 등급표 | 전체 방어구·내구도 |
| 저장 | 8×6 배낭, 2×2 보안 | 리그·주머니, 보안 확장, Kappa/Theta 일부 | 전체 케이스·특수 슬롯 |
| 의료 | CAT, 붕대, IFAK, Analgin | Salewa/AFAK/Grizzly, 부목, CMS/Surv12, 추가 진통제 | 전체 의료·자극제 |
| 음식·음료 | 음식 1, 음료 1 (최소 E/H) | 물·Aquamari·통조림 등 4종 이상, E/H 고갈 | 전체 식품·알코올·부분 섭취 |
| 열쇠·귀중품 | 열쇠 1 | 잠긴 상자·문 1~2 | 열쇠·키카드·퀘스트·바터 |
| 기타 | — | — | 보험, 케이스, 퀘스트, 바터, 특수 슬롯 |

P0 통합 10종은 **소총, 탄약, 방탄복, 지혈대(CAT), 붕대, IFAK, Analgin, 음식, 음료, 열쇠**다. 02의 8종(소총·탄약·방탄복·지혈대·IFAK·음식·음료·열쇠)에 03의 붕대·Analgin을 합친 것이다. `[제안]`

> **클린룸 표기.** 위 CAT·IFAK·Analgin·M4A1·6B43 등은 조사 참조용 Tarkov 명칭이다. 공개 UI·에셋에는 일반명(지혈대·붕대·구급키트·진통제·소총·방탄복)과 절차적 모델을 쓴다.

**예시 크기·중량.** M4A1 5×2·2.849kg, AK-74N 5×2·3.42kg, 5.45×39 PS 1×1·0.01kg/발, 6B43 4×4·10.8kg(플레이트 포함 20kg), LBT-1961A 18칸, 6Sh118 6×7 외형/6×8 내부 48칸. 이 값은 `[공개 문서]`이며 P0에는 소총 1·탄약 1·방탄복 1만 쓴다. `[제안]`

**보안 컨테이너 예시.** Alpha 2×2·4칸·0.6kg, Beta 3×2·6칸·0.8kg, Epsilon 4×2·8칸·1.1kg, Gamma 3×3·9칸·1.2kg, Theta 4×2+1×2·10칸·1.4kg, Kappa 3×4·12칸·2.0kg. P0는 2×2만 쓰고, 허용 목록은 버전에 따라 달라지므로 `secure_policy_version`과 아이템별 `secure_allowed`로 둔다. “탄약은 항상 보안 금지”처럼 하드코딩하지 않는다. `[공개 문서]` `[제안]`

### 4.3 공통 아이템 스키마

```rust
struct ItemDef {
    id: ItemId,
    category: ItemCategory,
    grid_w: u8,
    grid_h: u8,
    weight_kg: f32,
    stack_max: u32,
    durability_max: Option<f32>,
    use_time_s: Option<f32>,
    container_slots: Option<ContainerSpec>,
    secure_allowed: bool,
    fir_eligible: bool,
    rarity: Rarity,
    value: u32,
    tags: Vec<Tag>,
}

struct ItemInstance {
    instance_id: InstanceId,
    item_id: ItemId,
    count: u32,
    durability: Option<f32>,
    found_in_raid: bool,
    owner: EntityId,
    team: Option<TeamId>,
    bound: bool,
    quest: bool,
    insured: bool,
    custom: Option<CustomData>,
}

struct Placement {
    container_id: ContainerId,
    compartment: CompartmentId,
    x: u8,
    y: u8,
    rotated: bool,
}

struct Inventory {
    equipment: EquipmentSlots,
    containers: Vec<ContainerId>,
    weight_kg: f32,
    capacity_kg: f32,
    used_cells: u32,
    max_cells: u32,
    revision: u64,
}

struct Container {
    id: ContainerId,
    kind: ContainerKind,
    compartments: Vec<Compartment>,
    search_delay_s: f32,
    search_state: SearchState,
    access: Access,
    secure: bool,
    owner: EntityId,
    loot_table: LootTableId,
}

struct ItemUse {
    kind: ItemUseKind,
    use_time_s: f32,
    channel: UseChannel,
    cancel_on: CancelMask,
    target_limb: Option<LimbId>,
    effects: Vec<Effect>,
    consume: ConsumeRule,
    requirements: Vec<Requirement>,
}
```

그리드는 `GridMask { w, h, rows: [u64; N] }` 또는 `Vec<u64>`로 일반화한다. 12×12=144칸은 `u128`을 넘고, Theta·리그는 단일 사각형이 아니므로 `Compartment` 목록으로 표현한다. P0 8×6=48칸은 `u64` 하나로 충분하지만, 일반화를 처음부터 둔다. `[제안]`

### 4.4 그리드·수색·보안·중량·FIR 규칙

| 규칙 | P0 | P1/P2 | 근거·비고 |
|---|---|---|---|
| 그리드 | 8×6 배낭, 2×2 보안, 36px 셀(288×216px), 90° 회전 | 리그·주머니·Kappa/Theta·다중 구획 | `[제안]` |
| 수색 | 슬롯별 순차 공개, 슬롯당 0.6초 `[가정]`, 이동·피격 시 취소 | 문·잠금 상자·검색 스킬 | 0.6초는 공식 수치가 아니라 P0 가정 |
| 보안 | 사망 시 보존, 2×2 허용 목록 | 전체 컨테이너·허용 목록 버전 | 사망·MIA에도 보안 가치는 남는다 |
| FIR | Survived 탈출에서만 FIR. 입장 시 FIR 상실, 사망·Run Through·MIA·Left the Action은 FIR 상실. 보안 내용물도 Survived에서만 FIR | 보험·퀘스트·바터 | Run Through는 200 EXP 또는 7분(위키, 버전 민감) |
| 중량 | `capacity_kg=76.9` `[가정]`, 과적 33.77%·치명 100%, 읽기 전용+HUD+임계치 플래그 | 이동·스태미나 페널티, M.U.L.E. | 100kg은 Strength 엘리트 상한. PvE 0.16.9.5는 임계치 +50% |
| 관측 | 자신의 인벤토리, 연 컨테이너의 **공개된 슬롯**만 | 적 인벤토리는 레이드 종료 후 | 미공개 슬롯은 `null`이 아니라 아예 없어야 한다 |
| 오라클 | 모든 아이템·컨테이너·가치·적 인벤토리·레이드 결과 | — | 정책에 넘기지 않는다 |

FIR은 “아이템을 주웠는가”가 아니라 “레이드에서 살아서 반출했는가”다. 보안 컨테이너에 넣어도 사망하면 FIR이 아니다. 보안 컨테이너가 점수를 지배하지 않도록 Survived에 45점 이상, KIA/MIA 보안 가치는 최대 15점, Run Through는 낮은 점수·FIR 0으로 두는 안을 `[제안]`한다. `[공개 문서]` `[제안]`

### 4.5 `pick_up`에서 인벤토리로

| 안 | BR 30Hz·100명 | `aubg.1~8` | Extraction | 판정 |
|---|---|---|---|---|
| A. BR 자동 적용 어댑터 + EX 전체 인벤토리 | 봇 99명은 이벤트당 O(1), 틱마다 그리드 없음. 현재 속도·행동 보존 | 기존 점수·행동 보존 | 플레이어 1+Scav 4만 그리드·수색, 이벤트 구동 | **권고** |
| B. BR도 전원 그리드 | 99봇의 `wander`→`pick_up` 경로가 매번 그리드·관측 비용을 냄 | 봇 전리품·`picked_up` 시점이 바뀌어 비교 불가 | 동일 | 비권고 |
| C. BR 플레이어만 선택적 그리드 | 플레이어 1명만 이벤트 구동, 비용 작음 | 기본 `Auto`면 보존, 새 모드만 별도 | 동일 | P1/P2 선택 |

`pick_up()` 자체는 1.8m 내 최근접 1개를 찾는 O(loot) 연산이고, 100ms 예산을 직접 먹는 것은 인벤토리 **대기·수색·사용 시간**이다. BR 자동 적용을 유지하면 기존 `aubg.1~8`과 30Hz/100명 비용을 보존한다. `[코드 확인]` `[해석]`

### 4.6 HUD·조작·T2

| 영역 | 제안 배치 | 표시 |
|---|---|---|
| 좌상단 상태 | x=12..260, y=10..88 | 체력·출혈·blacked·통증 칩(P0), 골절(P1) |
| 좌하단 생존 | x=12..260, y=468..564 | 무게 비율·과적, E/H(P0는 `h` 패널만), 스태미나(P1) |
| 중앙 하단 | x=300..724, y=520..568 | 무기·탄약·방어구·퀵슬롯 |
| 우측 인벤토리 | x=580..1012, y=44..504 | 8×6 배낭(36px 셀), 2×2 보안, 장비 슬롯, 툴팁 |
| 좌측 수색 | x=12..560, y=64..504 | 컨테이너 그리드, 미공개 슬롯 `?`, 진행바 |
| 중앙 채널 | x=332..692, y=300..340 | 아이템 사용·수색 진행바, 취소 조건 아이콘 |

키는 `i`/`Tab` 열기·닫기, `h` 상세, `f`/`0` 확정, `r` 회전, `g` 버리기, `x` 취소로 둔다. `Escape`/`Semicolon`은 `check_act`에서 거부된다. `StepInput`에는 절대 좌표 커서가 없으므로 가상 커서를 그리고 `dx/dy`로 움직인다. UI 청크는 **1~3스텝**으로 제한한다. `[코드 확인]` `[제안]`

T2에서는 인벤토리·수색·사용 중에도 세계가 계속 흐른다. 0.6초 수색은 18스텝, 3초 IFAK는 90스텝이므로 한 번의 긴 `wait` 대신 1~3스텝씩 반응한다. CMS 16초·Surv12 20초는 300스텝 한도를 넘으므로 `Treatment`가 호출을 넘어 지속되는 상태여야 한다. `[코드 확인]` `[제안]`

## 5. 생존·의료: Energy/Hydration, Blacked, 출혈, 골절, 치료

### 5.1 현재 생존 코드

현재는 PUBG형 단일 체력 + 단일 메디킷만 있다. `Fighter.health: f32`, `medkits`, `heal_left`가 전부이며 7부위·출혈·골절·blacked·통증·Energy/Hydration·수술·음식·음료·자극제가 없다. `start_to_heal()`은 기본 120스텝=4초, `real`은 180스텝=6초이고 80/100까지 회복한다. 봇은 60, 플레이어는 80, 생존자는 75 미만일 때 회복을 시작한다. `[코드 확인]`

`blind`는 섬광 실명이고 `hurt`는 붉은 테두리다. 의식 소실이 아니다. `DeathCause`는 `Shot`/`Zone`/`Fall`뿐이고, 차량 하차 사망은 `Shot`으로 기록된다. 새 프로필에서는 `RaidDeathCause`를 별도로 둔다. `[코드 확인]` `[제안]`

### 5.2 용어 정정

| 사용자 표현 | Tarkov 공개 용어 | 처리 |
|---|---|---|
| 배고픔 | Energy | 공식 용어는 Energy. UI·설명에 배고픔을 병기. |
| 갈증 | Hydration | 공식 용어는 Hydration. UI·설명에 갈증을 병기. |
| 블랙아웃 | Blacked(부위 HP 0)와 Blackout/Unconsciousness(의식 소실)를 구분 | Blacked는 P0. 의식 소실은 라이브 1.4.0.0 공개 자료에서 확인되지 않으므로 P0/P1에서 제외. ETS knockdown/revive 보도는 `[미확인]`. |
| 출혈 | Light/Heavy Bleeding, Fresh Wound | 경·중출혈 P0, Fresh Wound P1. |
| 골절 | Fracture | P1. P0는 단순화한다고 명시. |
| 체온·감염 | 표준 코어 체온·감염·혈액량 없음. Frostbite/Heatwave는 계절 이벤트 | P0/P1 제외. 필요하면 P2 선택. |

`Blacked`는 “의식 소실”이 아니라 “부위가 0 HP가 된 상태”다. 머리·흉부가 직접 피해로 0이 되면 즉사하고, 출혈·자극제로 0이 되면 즉시 죽지 않지만 다음 피해에 죽는다. 이 구분을 HUD와 사망 원인에 반영한다. `[공개 문서]`

### 5.3 7부위 440 HP

| 부위 | HP | 치명 | blacked 전이 배율 | 비고 |
|---|---:|---|---:|---|
| 머리 | 35 | 예 | — | 직접 피해 0=즉사, 외과 불가 |
| 흉부 | 85 | 예 | — | 직접 피해 0=즉사, 외과 불가 |
| 복부 | 70 | 아니오 | 1.05 | 전이·통증, P1에서 대사 페널티 정교화 |
| 팔(좌/우) | 60 각 | 아니오 | 0.49 | P0 기본 페널티, P1 정확한 페널티 |
| 다리(좌/우) | 65 각 | 아니오 | 0.70 | P0 기본 페널티, P1 정확한 페널티 |
| 합계 | 440 | — | — | — |

전이 배율은 공개 자료로 확인되지만, blacked 부위의 추가 피해를 남은 부위에 **어떤 가중치로 분배하는지**는 공개되지 않았다. 최대 HP 비례 분배는 `[가설]`이다. 수술은 1 HP를 회복하고, 최대 HP는 CMS 25~45%, Surv12 60~72% 감소한다. P0에서는 수술을 넣지 않고, P1에서 CMS/Surv12와 함께 넣는다. `[공개 문서]` `[미확인]`

### 5.4 출혈·Energy/Hydration·골절·중량

| 상태 | 공개 수치 | P0/P1 | 비고 |
|---|---|---|---|
| 경출혈 | 1.36 HP/6초, 부위별, Energy −5/분 | P0 | 비-blacked 부위마다 |
| 중출혈 | 1.53 HP/4초, 부위별, Energy −6/분. Fresh Wound 480초는 P1 | P0 | 중출혈 1개만으로 머리 35 HP가 약 91.5초에 소진 |
| 중출혈 2+경출혈 1 | 머리 35 HP가 약 35.3초에 소진 | P0 테스트 | 출혈 우선순위 검증 |
| 탈수 | Hydration 0 후 50초, 1 HP/부위/15초, 통증·손 떨림 | P1 | 정확한 기본 감소율은 `[미확인]` |
| 에너지 고갈 | Energy 0 후 30초, 1 HP/부위/5초(2026 위키) 또는 2초(2022 BSG) | P1 | `rules_version`으로 고정 |
| 과적 | 33.77% 초과, Critical Overweight 100% 초과 | P0 읽기 전용, P1 이동 페널티 | 100kg은 Strength 엘리트 상한 |
| 다리 골절 | 이동 −45%, 진통제 없이 전력질주 제한 | P1 | — |
| 팔 골절 | 팔별 50%/67% 페널티 | P1 | — |
| 통증 | 조준·시야·이동 페널티, Analgin 95초 무시 | P0 | 정확한 조준 흔들림·시야 배율은 `[가정]` |

P0는 경·중출혈, 통증, CAT/붕대/IFAK/Analgin, blacked 전이·기본 페널티, 최소 Energy/Hydration만 넣는다. 탈수·에너지 고갈 피해, Fresh Wound, 골절, 수술, 전체 E/H는 P1로 미룬다. `[제안]`

### 5.5 의료 아이템

| 아이템 | 사용 시간 | 용량·사용 | 효과 | P0/P1 |
|---|---:|---|---|---|
| CAT 지혈대 | 3초 | 1회 | 중출혈 제거. Fresh Wound 상태는 P1 | P0 |
| 붕대(Aseptic/Army) | 2초 | 1/2회 | 경출혈 제거 | P0 |
| IFAK | 3초 | 300 HP 풀, 50 회복/사용 | 경출혈 30, 중출혈 210 | P0 |
| Analgin | 3초 | 4회 | 통증 95초 무시 | P0 |
| CALOK-B | 3초 | 3회 | 중출혈 | P1 |
| Esmarch | 5초 | 1회 | 중출혈 | P1 |
| 부목 | 5/3/3초 | 1회 | 골절 | P1 |
| Salewa | — | 400 풀, 85 회복, 경 45, 중 175 | 출혈·회복 | P1 |
| AFAK | — | 400 풀, 60 회복, 경 30, 중 170 | 출혈·회복 | P1 |
| Grizzly | — | 1800 풀, 175 회복, 경 40, 중 130, 골절 50 | 광범위 치료 | P1 |
| CMS | 16초 | 3회 | 수술, 최대 HP 25~45% 감소 | P1 |
| Surv12 | 20초 | 9회 | 수술, 최대 HP 60~72% 감소 | P1 |

IFAK으로 중출혈을 멈추면 300 중 210이 소모되어 90이 남는다. “흉부를 못 살린다”보다 “흉부 하나를 겨우 살리고 추가 치료 여력이 거의 없다”가 정확하다. 중출혈을 멈춘 뒤 남은 90으로 50 회복 한 번과 35 회복을 더해 85를 쓰고 5를 남길 수도 있다. `[공개 문서]`

### 5.6 음식·음료와 자극제

| 아이템 | 사용 | Energy | Hydration | 비고 |
|---|---|---:|---:|---|
| 물 | 3초 | 0 | +60 | P0 음료의 기준 |
| Aquamari | 3초 | +20 | +100 | P1 |
| 사과주스 | 4초 | +5 | +25 | P1 |
| Army crackers | 4초 | +10 | −5 | P1 |
| 연유 | 4초 | +75 | −65 | P1 |
| 마요네즈 | 4초 | +100 | −99 | P1 |
| MRE | 5초 | +70 | 0 | P1 |
| 보드카 | 5초 | 0 | −50 | 통증 250초, P2 |

음식·음료가 출혈·골절을 직접 악화한다는 공개 근거는 없다. 공개 표에는 Energy/Hydration·회복률·떨림·통증 부작용만 있다. P0는 “음식 1종·음료 1종”으로 섭취 채널과 E/H 표시를 검증하고, 전체 식품·알코올·부분 섭취는 P1/P2로 둔다. `[공개 문서]` `[미확인]` `[제안]`

| 자극제 | 사용 | 효과 | 지연 부작용 | P1/P2 |
|---|---:|---|---|---|
| Propital | 2초 | 통증 245초, HP +1/초 300초 | 270초 후 30초 떨림·터널 | P1 |
| Zagustin | 2초 | 출혈 정지 180초 | 170초 후 40초 Hydration −1.4/초·떨림 | P1 |
| SJ6 | 2초 | 스태미나 +30, 회복 +2/초 240초 | 200초 후 40초 떨림·터널 | P2 |
| M.U.L.E. | 2초 | 중량 +50% 900초, 회복 −0.1/초 | — | P2 |

### 5.7 치료 채널·취소·HUD

- **지속 채널.** `Treatment`는 30Hz 스텝에서 진행되는 상태다. CAT/IFAK/Analgin 3초=90스텝, 붕대 2초=60스텝은 한 호출 안에 끝날 수 있지만, CMS 16초=480스텝·Surv12 20초=600스텝은 300스텝 상한을 넘는다. 따라서 `Treatment`는 호출을 넘어 지속되어야 한다. `[코드 확인]` `[제안]`
- **취소.** 사격·조준·재장전·이동은 취소한다. 인벤토리 열기는 취소하지 않고, 아이템 상호작용은 취소한다. 피격 시 자동 취소 여부는 공개 근거가 엇갈려 `[미확인]`이다. P0 기본값은 “피격만으로 자동 취소하지 않음, 사망 시 종료”로 두고 `cancel_on_hit` 플래그로 벤치마크별 고정한다. `[공개 문서]` `[미확인]` `[제안]`
- **UI 청크.** 1~3스텝씩 입력하고, 긴 사용은 `wait`로 세계 시간을 보낸다. T2에서 세계는 계속 흐른다. `[제안]`
- **HUD.** 1024×576에 56×90 압축 실루엣, 7부위 아이콘, Weight 막대, 치료 진행, `h` 상세, 인벤토리 오버레이를 그린다. Energy/Hydration은 P0에서 `h` 패널에만 표시한다. 240×10 단일 체력 바는 Tarkov에서 숨기고 BR은 유지한다. `[제안]`
- **아이콘.** blacked 검은 X, 중출혈 빨간 방울, 경출혈 빨간 점, 골절 지그재그, 통증 보라 테두리, Fresh Wound 점선. P0는 blacked·출혈·통증, P1은 골절·Fresh Wound. `[제안]`
- **`body-hud.js` 금지.** `body-hud.js`는 로봇 검사기 패널이고, 효과가 없어도 fatigue/load/slip 칩을 항상 렌더한다. 게임 HUD로 직접 쓰지 않는다. `BodyHudView { schema_version, domain: robot/br_scalar/tactical_human_440, revision, tick, sim_time_s, body }`를 별도로 둔다. `[코드 확인]` `[제안]`

### 5.8 생존 P0·P1·P2

| 시스템 | P0 | P1 | P2 |
|---|---|---|---|
| 7부위 440·vital·blacked·전이 3종 | 전부 | — | — |
| blacked 페널티 | 팔·다리 기본 페널티, 복부 전이·통증 | 정확한 페널티·대사 | — |
| 출혈 | 경·중출혈, CAT+붕대+IFAK | Fresh Wound 재출혈, 혈흔 | 중독 |
| 통증 | 통증+Analgin 1종 | 진통제 효과 정교화 | Ibuprofen·Vaseline·Morphine |
| 치료 채널·취소 | 사용 시간·진행·취소·자원 소모 | 수술·식사까지 확장 | 부분 섭취·취소 애니메이션 |
| 골절 | 없음(단순화 명시) | 부목 3종, Grizzly, 낙하·피격 골절 | 반복 골절·스킬 |
| 수술 | 없음(blacked는 탈출 시 회복) | CMS·Surv12, 1 HP, 최대 HP 감소 | 반복 수술 누적 |
| Energy/Hydration | 최소 값·섭취·`h` 표시 | 0~100, 음식·물 4종, 탈수·탈진 | 전체 식품·알코올·부분 섭취 |
| 자극제 | 없음 | Propital·Zagustin | SJ6·M.U.L.E. |
| 중량·스태미나 | 읽기 전용+HUD+임계치 플래그 | 과적 이동·스태미나 | M.U.L.E. 연동 |
| BR | 기존 단일 health·메디킷 유지 | boost·붕대·아드레날린·진통제 | 7부위/E/H는 별도 실험 |
| 의식 소실·체온·감염 | 없음 | 없음 | 미래 ETS·계절 이벤트가 확인될 때 선택 |

**BR과 Extraction의 분리.** BR은 `ScalarVitals { health, boost }`와 자동 적용·집계 카운터를 유지한다. Extraction은 7부위·수색·보안·FIR·중량·E/H를 켠다. 공통은 스키마·`Treatment` 채널·효과 어휘·관측/정답 경계까지다. `Fighter`/`Signs`/`BodyStatus`는 건드리지 않는다. `[제안]`

## 6. 통합 아키텍처와 P0 경계

### 6.1 02·03·04의 P0 충돌 해소

02는 음식·음료·섭취·중량 임계치·열쇠를 P0에 넣고, 03은 Energy/Hydration·음식·음료·골절·수술을 P1로 보낸다. 04는 이를 다음처럼 조정한다.

| 쟁점 | 02 P0 | 03 P0 | 통합 P0 |
|---|---|---|---|
| 음식·음료 | 섭취 포함 | P1 | **최소 Energy/Hydration 수치와 섭취 채널만 P0**. 고갈 피해는 P1, 수치는 `h` 패널에만 표시 |
| 중량 | 33.77%/100% 임계치 | 읽기 전용+HUD | **읽기 전용+HUD+임계치 플래그**. 이동·스태미나 페널티는 P1 |
| 의료 | CAT+IFAK 2종 | CAT+붕대+IFAK+Analgin 4종 | **4종 채택**. 경출혈 차등과 통증 치료를 P0에서 시험 |
| 골절·수술 | P1 | P1 | P1 |
| 방탄·헬멧 | 방탄복 1, 헬멧 P1 | 언급 없음 | **방탄복 1만 P0**, 헬멧·탄도 등급표는 P1 |
| 아이템 수 | 8종 | 식품·의료 일부 P1 | **10종**: 소총·탄약·방탄복·지혈대·붕대·IFAK·Analgin·음식·음료·열쇠 |
| 드릴 | container_search·grid_pack·trauma_extract·overweight_extract | room_clear·trauma_extract·overweight_extract | **room_clear·container_search·grid_pack·trauma_extract** 4종. `overweight_extract`는 P1 |

따라서 Foundry P0는 7부위 440, 머리·흉부 치명, 전이 3종, 경·중출혈, 통증, CAT/붕대/IFAK/Analgin, 8×6 배낭+2×2 보안, 36px 셀, 90° 회전, 슬롯당 0.6초 수색 `[가정]`, 잠긴 상자 1개, FIR은 Survived에서만, 최소 Energy/Hydration, 10종 아이템으로 자른다. `[제안]`

### 6.2 새 모듈·API

- `ItemDef`/`ItemInstance`/`Placement`/`Inventory`/`Container`/`ItemUse`와 `Vitals`/`Injury`/`SurvivalEffects`/`Treatment`는 `sandbox-game::tactical::{items, inventory, body, treatment}`에 둔다.
- `TacticalHuman440`은 `tactical::body`에, `BodyHudView`는 운영자 UI용 봉투로 둔다. `TacticalSigns`는 1024×576 프레임의 픽셀에서 읽고, `TacticalHuman440`에서 직접 복사하지 않는다.
- `Battle`은 BR에 남기고 `Raid`를 새로 둔다. `BattleConfig` 11필드는 유지하고 `RaidConfig`·`VehicleConfig`·`FactionConfig`를 추가한다.
- `GameProfile::TarkovLike`는 단위 variant다. `battle_*`는 동결하고 `raid_begin/act/play/truth/drill/curve`를 새로 둔다. `world_new`의 선택적 `preset`은 세션 기본값으로만 쓰고, 실제 판 설정은 `raid_begin`이 확정한다.
- `sandbox-game::tactical`은 `progression`, `spatial`, `vehicle`, `iff`, `items`, `body`, `observation`을 포함한다. 별도 crate는 API가 안정되고 두 번째 소비자가 생길 때 추출한다.
- `ActionSlotPlan`은 continual-harness 소유이므로 수입하지 않고 `TacticalSlotPlan`을 새로 둔다. SDS는 1:1 배정기이지 2D 패커가 아니므로 그리드 패킹은 별도 패커가 맡는다. `[해석]` `[제안]`

### 6.3 HUD·운영자 UI 분리

- `body-hud.js`는 로봇 검사기 웹 패널이다. 150×240 SVG는 게임 프레임에 넣지 않는다. 게임 프레임에는 56×90 압축 HUD만 둔다. `[코드 확인]` `[제안]`
- `BodyHudView`의 `domain`은 `robot`, `br_scalar`, `tactical_human_440`을 구분한다. `body-hud.js`는 `robot`만 읽는다.
- `TacticalSigns`는 체력·출혈·통증·무게·E/H·탄약·좌석·차량 상태를 프레임에서 읽는다. 오라클의 `RaidTruth`를 복사하지 않는다.
- HUD는 1024×576 기준으로 56×90 실루엣, 7부위 아이콘, Weight 막대, 치료 진행, `h` 상세, 인벤토리 오버레이를 그린다. Energy/Hydration은 P0에서 `h` 패널에만 표시한다.
- 키는 `i`/`Tab` 열기·닫기, `h` 상세, `f`/`0` 확정, `r` 회전, `g` 버리기, `x` 취소다. `Escape`/`Semicolon`은 `check_act`에서 거부된다. `[코드 확인]` `[제안]`

### 6.4 첫 P0: Foundry 하나

| 항목 | P0 값 |
|---|---|
| 맵 | `Foundry` (내부 클린룸 이름). 0.22×0.22km, 1~2층, 20분 |
| 인원 | 플레이어 PMC 1 + Scav AI 4. 팀/IFF는 M3까지 켜지 않는다. |
| 출구 | 상시 출구 1개, 잠긴 상자 1개. 조건부·유료·신호탄·협동 탈출은 P1/P2 |
| 아이템 | 10종: 소총·탄약·방탄복·CAT·붕대·IFAK·Analgin·음식·음료·열쇠 |
| 저장 | 8×6 배낭+2×2 보안, 36px 셀, 90° 회전, 슬롯당 0.6초 수색 `[가정]`, FIR은 Survived에서만 |
| 생존 | 7부위 440, 머리·흉부 치명, blacked 전이 3종, 경·중출혈, 통증, 4종 의료, 최소 E/H, 읽기 전용 중량 |
| 드릴 | `room_clear`, `container_search`, `grid_pack`, `trauma_extract` 4종 |
| benchmark | `tarkov_like` L1~L8, 지연 게이트 G, 봉인 홀드아웃 H, `official:false`, `L3_APP_HARNESS` |
| 제외 | 플레이어 차량·장갑차·UCAV·BTR, 3층 이상·옥상·지하, 8km, 전체 E/H, 골절·수술, 헬멧·탄도표 |

차량 V0는 M1b, IFF/ROE·Track B·장갑차는 M3, 4+4맵·8km·UCAV/무인차·전체 생존은 P2다. P0에 차량·IFF를 넣지 않는 이유는 “기능이 나쁘다”가 아니라 “생존·아이템·benchmark 계약을 먼저 검증해야 하기 때문”이다. `[제안]`

## 7. Benchmark·지연·성능

### 7.1 현재 구조

| 요소 | 현재 | 근거 | 설계 함의 |
|---|---|---|---|
| legs | `aubg.json` 8 legs, `official` 리더보드 블록, `scenario.family`에 `official:false` | `aubg.json:28-77,78-117` | `aubg.1~8` 동결, 새 benchmark는 별도 파일 |
| 러너 | `battle_world.py`는 `SENSED` 6종·`PARTS` 10종·드릴 4종을 세는 러너/카운터 | `battle_world.py:15-29,58-76,133-184` | 차량·IFF·인벤토리·생존은 새 러너 `tactical_world.py`/`raid_world.py` |
| 루프 귀속 | 7단계는 `loop_state.py:36`과 `HARNESS.md:46-58`, `ring.py`는 고리 오케스트레이션, 홀드아웃은 `improvement_loop.py` | `loop_state.py:36,232-254`, `improvement_loop.py:69-136` | `ring.py`를 7단계 루프로 부르지 않는다 |
| 지연 | `aubg.6` 100ms는 로컬 `[BATTLE TIME]`, `IN_TIME_MS=100`, `OWN_PACE=33+40+9`, `spent`는 `always` 제외 | `battle.rs:23-24,36-37,59-70` | 공식 `act_delay`와 분리 |
| `told` | `people/things/ways/sounds` 4개 | `survivor.rs:43-69` | `armor`, `containers`, `body`, `ballistics`, `factions`, `vehicles` 확장 |
| `truth_reads` | `battle_play` 반환에 없음, 정책이 `&mut Battle` 수신 | `battle.rs:248-255`, `survivor.rs:1124,1335` | 관측/정답 분리, 실행별 카운터, `hygiene` |
| 시드 | `run_battle_world.py --count` 기본 16, 기존 판정 대역 96+96 | `run_battle_world.py:47`, `harness/seeds.json:131-142` | 개발 16~30, 판정 100 seed-cluster, 96+96 재사용 금지 |
| 등급 | `loopcard.SUITES`에 aubg/tarkov_like 없음, L4는 `reference_reads_count==0` 요구 | `loopcard.py:22,118-125` | `L3_APP_HARNESS`, `official:false`, `official_score:null` |

### 7.2 새 benchmark 계약

10단 사다리를 만들지 않는다. **8개 진단 legs + 공통 지연 게이트 + 봉인 홀드아웃**으로 줄이고, 차량·자율주행·IFF는 새 leg를 만들지 않고 기존 leg의 하위 단계·드릴로 넣는다. `[제안]`

| Leg | 공통 내용 | AUBG 현재 | Tarkov P0 | 차량/IFF 삽입 | 우선 |
|---|---|---|---|---|---|
| L1 자기 상태·HUD·지도 | 체력·HUD·지도·차량/신체 계기 | `aubg.2` | 활성 | `VehicleSigns`·`TacticalSigns` | M0/M1 |
| L2 스폰·초기 장비·좌석 | 시작·장비·탑승 위치 | `aubg.1` | 활성 | 좌석·하차 | M1/M1b |
| L3 표적·장비·가시성·IFF | 사람·물건·장비·관계 믿음 | `aubg.3` | 기존 감각에 얹음 | IFF belief·문 뒤 아군/적 | M1/M3 |
| L4 공간·포털·수직성 | 벽·문·창·계단·층 | `aubg.4` | 활성 | 차량 충돌 형상 | M1/M1b |
| L5 청각·방위·층 | 소리·방위·층·차량/치료음 | `aubg.5` | 기존 감각에 얹음 | 차량·수색·치료·IFF 소리 | M1/M1b |
| L6 기동·경로 | 도보·차량 경로 | `aubg.7` | 활성 | Track A·Track B | M1/M1b/M3 |
| L7 전리품·인벤토리·탈출 | 수색·패킹·보안·탈출 | `aubg.8`(C7) | 활성 | 차량 화물·탈출 호송 | M1 |
| L8 교전·외상·생존 | 전투·치료·생존 | `aubg.8`(C8) | 활성 | 차량 피해·포탑·아군 피해 0 | M1/M3 |
| G `latency_gate` | 결정 지연·대기·통신 분리 | `aubg.6` | 공통 | Track A/B·IFF·UI·치료 | M0 |
| H `final_holdout` | 봉인 100시드 1회 판정 | 기존 96+96과 분리 | P1 승격 | M3 | M1/M3 |

`aubg.json`의 8 legs는 바꾸지 않고, 새 공통 스키마에서 `aubg.6`을 G, `aubg.8`을 L7+L8로 정렬한다. `tarkov_like.json`은 L1~L8을 모두 얇게 활성화하되 L3/L5는 기존 감각 leg에 얹고, P0 드릴은 `room_clear`·`container_search`·`grid_pack`·`trauma_extract` 4종으로 둔다. `overweight_extract`는 P1, 차량 드릴은 `vehicle_slalom`, `iff_door`, `extract_convoy`, `friendly_fire`를 드릴 뱅크로 둔다. `[제안]`

### 7.3 `truth_reads`·`told`·시드·등급

- **`hygiene` top-level.** `battle_play`/`raid_play` 반환에 `hygiene { truth_reads, measured, oracle_injections, told, trace, score_eligible, rules_hash, world_version }`을 추가한다. 현재 `battle_play`의 `result`는 `BattleTruth`이므로 `result == BattleTruth` 불변식을 유지하고 `hygiene`을 형제 필드로 둔다. `[제안]`
- **정책 경계.** 정책에는 `TacticalObservation`만 넘기고 `&mut Battle`/`&mut Raid`를 넘기지 않는다. `told`/`trace`는 바깥 루프에서 처리하고, 정책 구간에는 truth 접근 타입이 없게 한다. `[코드 확인]` `[제안]`
- **카운터.** `driver.rs`의 전역 `AtomicU64`는 실행별 카운터로 바꾸고, 현재 `battle_play`에서 호출되지 않는 상태를 먼저 배선한다. 별도 음성 대조에서 참값을 읽는 정책이 `truth_reads>0`을 검출해야 하며, `measured!=true`, `truth_reads!=0`, `told`, `trace` 중 하나라도 있으면 점수·판정·드릴을 거부한다. `[코드 확인]` `[제안]`
- **`told` 확장.** 기존 4개에 `armor`, `containers`, `body`, `ballistics`, `factions`, `vehicles`를 추가한다. 하나라도 켜지면 진단 전용이며 `score_eligible=false`, `points()`는 `None`, `scores()`는 예외, `judge`는 0, 드릴은 실패, `--judge`와 함께 쓰면 거부한다. `[제안]`
- **시드.** 개발 16~30, 판정 100. 기존 AUBG 판정 대역 96+96은 재사용하지 않는다. `moves_together`는 `aubg=seed`, `pubg_maps=map+preset+seed`, `tarkov_like=preset+seed`로 둔다. 현재 `improvement_loop.decide`는 사례 단위 paired bootstrap이므로 판정 전에 seed별 평균 또는 **seed-cluster bootstrap**을 추가하고, 4맵 주장은 4맵×25=100 seed cluster로 한다. `final_holdout`은 한 번만 연다. `[코드 확인]` `[제안]`
- **등급·공식성.** `loopcard.SUITES`는 `mind2web2/online-mind2web/osworld-v2.1/osworld-local/minecraft`뿐이고, `osworld-local`을 제외한 suite는 `native_official`을 요구한다. aubg/tarkov_like를 추가하려면 로컬 suite용 검증 분기를 먼저 고쳐야 한다. 새 sim은 reference calibration이 없으므로 **`L3_APP_HARNESS`**, `official:false`, `official_score:null`, `local_only:true`로 둔다. `L4_CALIBRATED_SIM`은 `reference_reads_count==0`을 요구하지만, 그것만으로 승격하지 않는다. `L4_INTERNAL_SIM`은 존재하지 않는다. `[코드 확인]` `[제안]`

### 7.4 지연 측정과 성능 산술

| 지표 | 정의 | 기록 |
|---|---|---|
| `agent_ms`/`[BATTLE TIME]` | 정책의 지각·판단·명령. 현재 `eyes+ears+rest`, `always 33ms` 제외 | `spent` |
| `pace_ms` | realtime에서 시뮬레이션한 대기. `33+40+9×소리조각` | `Pace` |
| `game_wait_steps/ms` | 수색·사용·IFF 응답·차량 채널이 세계에서 소비한 시간 | 별도 타임스탬프 |
| `pipeline_ms` | 캡처→인코딩→전송→디코딩→프레임 준비 | 별도 |
| `act_delay_ms` | 관측→입력 적용. 공식 수치 없음 | 별도, 공식과 비교 금지 |
| `iff_response_s` | 채널 지연·차폐·재밍 | 정책 지연과 분리 |
| `search_s`/`treatment_s` | 수색·치료 채널 지속 시간 | `game_wait` |

`latency_gate`는 “로컬 정책 결정 p95 ≤ 100ms, `measured:true`, `truth_reads==0`”으로 두고, 공식 `act_delay`라고 부르지 않는다. 소리 조각이 4개면 `Pace`가 133.3ms(4스텝)가 되어도 `[BATTLE TIME]`은 100ms 이하로 보일 수 있으므로, `spent`와 대기 스텝을 함께 기록하지 않은 “100ms 통과”는 인정하지 않는다. `[코드 확인]` `[제안]`

**성능 산술.** 계획안의 모형은 `렌더 5.70ms + 에이전트 57.30ms = 63.00ms`이고, 100ms까지 여유는 **37.00ms**다. `5.70+63.00=68.70`으로 다시 더해 31.30ms라고 쓰면 렌더를 이중 계산한다. 5.70/57.30/63.00/37.00/625 steps/s는 코드 측정값이 아니라 `[가정]`이다. `[해석]`

**현재 PC.** 이 세션 PC는 RX 6600 8GB가 아니라 RTX 3050 Laptop 4GB + Radeon iGPU, RAM 약 7.3GB, 6C/12T다. 목표 하드웨어 실측은 별도 작업으로 잡는다. `[환경 확인]`

1차 게이트는 30Hz 스텝 p95 < 33.3ms, 로컬 정책 p95 < 100ms, `truth_reads==0`, 기존 `aubg` 회귀 0으로 두고 모두 `[가정]`으로 표시한다. 측정은 ① BR 100봇 기준 `sim_step_ms`·`render_ms`·RSS·steps/s, ② 차량 1/4/16대 Track A 스텝·충돌 broadphase·오디오 이벤트, ③ IFF 1/10/100 질의/초, ④ 인벤토리 플레이어 1명 그리드 vs 봇 99명 집계, ⑤ 생존 1/100 개체의 틱·직렬화, ⑥ `pipeline_ms`/`agent_ms`/`act_delay_ms`/`game_wait_ms` 분리로 한다. `[제안]`

## 8. 클린룸·라이선스

| 항목 | 확인 | 처리 |
|---|---|---|
| PUBG/Tarkov 고유 지명·맵·아이콘·사운드·UI 문구·차량 모델 | 공개 UI·에셋에 사용 금지 | 내부 코드네임 `Foundry`·`BorderCorridor`·`Timberline`·`CivicGrid`·`Undercroft`, `archipelago_jungle`·`temperate_island`·`arid_high_relief`·`dense_urban_cqb`; 공개 라벨 “Extraction”/“Raid” |
| Tarkov 플레이어 운전 차량 | 공식 공개 자료에서 확인되지 않음. BTR은 AI 서비스, V-Ex는 유료 탈출 | `VehicleSpec.origin=Canonical/Extended`, `RaidConfig.vehicle_policy=Disabled/Extended`, TarkovLike 기본 `Disabled`. 켜면 `canonical:false`, `extended_features:["player_driven_vehicle","autonomy","iff_query"]`, UI “Extraction(확장)” |
| BTR/장갑차 | BTR AI 서비스만 canonical, 플레이어가 BTR을 모는 것은 확장 | 일반 `ArmoredCar`와 BTR AI 서비스를 분리. BTR/BRDM 모델·명칭 복제 금지 |
| UCAV/U-Cav | UCAV는 공식 진영 목록에서 확인되지 않음. U-Cav는 Player Scav 용례 | `PlayerScav`와 `Unmanned/Drone`을 분리. 한 타입으로 합치지 않음 |
| Mumble | Tarkov 공식 IFF/음성 채널 아님. 공식은 레이드 내 PTT VOIP | `IffChannel::Voice`를 벤치마크 확장으로 정의. 코드·UI·benchmark에 `Mumble` 표기 금지 |
| AUBG Terms | 본인 Game Output만, 외부 배포 금지, 다른 참가자/공개 AUBG 영상 학습 금지, 라이브 PUBG 금지, 실제 에셋 추출 금지 | 공개 PUBG 영상은 수동 관찰만. 프레임·오디오 추출·학습·재배포 금지. 공식 0판·키 없음 |
| benchmark 라이선스 | 루트 목록에 `LICENSE`/`NOTICE` 없음 | 새 JSON·러너 추가 전에 라이선스·출처·AUBG 약관·위키 인용 범위를 정하고 `LICENSE`/`NOTICE` 또는 출처 매니페스트를 둔다 |
| `index.txt`/노트북 | 없음 | 옛 줄 수·스냅샷·`battle_eyes.rs`·`L4_INTERNAL_SIM`·`battle_world.py` 8단·`body-hud.js` 게임 프레임 전제를 쓰지 않음 |
| `ActionSlotPlan`/SDS | `ActionSlotPlan`은 continual-harness 소유, SDS는 1:1 배정기 | `ActionSlotPlan` 수입 금지, `TacticalSlotPlan` 신설. SDS를 2D 패커로 부르지 않고 그리드 패커를 별도로 둔다 |

## 9. 로드맵·비용·첫 2주

### 9.1 M0~P2

| 단계 | 내용 | 기간 `[가정]` | 완료 기준 |
|---|---|---:|---|
| M0 | 계약·측정 준비. 사실 정정, naming lint, `TarkovLike`/`RaidConfig`/`raid_*`, `truth_reads` 음성 대조, seed-cluster CI, benchmark 골격, 라이선스 | 2~3인주 | 기존 테스트 통과, 음성 대조 `truth_reads>0` 검출, 개발 루프 1회전 |
| M1 | Tarkov Foundry P0. 7부위·2출혈·통증·의료 4종·10종 아이템·8×6+2×2·최소 E/H·HUD·탈출 | 7~12인주 | 개발 16~30시드, 8 legs+4 드릴, `truth_reads==0`, p95 기록, 100시드 봉인 |
| M1b | 차량 V0: 일반 차 1종·Track A·FPP/TPP·차량 HUD/소리/피격 최소 | 5~7인주 | 도로 150m·장애물 1·충돌 0·완주, FPP/TPP 분리 보고 |
| M2 | BR `archipelago_jungle` 4km 한 장 + 차량/IFF(BR 전원 적대) 통합, `pubg_maps` 8 legs | 6~9인주 | 4km·100명 생성/스텝/렌더/RSS 측정, 개발 30시드, 홀드아웃 등록 |
| M3 | Tarkov P1: `BorderCorridor`, IFF/ROE·Track B·`ArmoredCar`/포탑, 아이템·생존 확장 | 12~18인주 | 두 번째 레이드, 100시드 1회 판정, 회귀 0, `official:false` |
| P2 | 4+4맵, 8km, 전체 생존, 호송·UCAV/무인차, 전체 시스템 | 43~86인주 | 8km 성능 게이트 통과 후에만 |

M0~M3 합계는 **32~49인주**, P2를 더한 전체는 **75~135인주**다. 이전 45~90인주에서 **+30~45인주(약 +50~67%)** 늘어난다. 증가분은 차량·IFF·아이템·생존의 새 작업 때문이다. 모두 `[가정]`이며 목표 하드웨어 실측·밸런싱·라이선스 검토는 별도다.

### 9.2 첫 2주 최소 준비

| 기간 | 작업 |
|---|---|
| 1~2일 | 사실·용어·클린룸 표, naming lint, benchmark 라이선스/출처 결정, 범위를 Foundry P0로 고정 |
| 2~4일 | `GameProfile::TarkovLike`, `RaidConfig`, `raid_*`, `world_new preset`, legacy `aubg` 골든 테스트 |
| 3~6일 | `truth_reads` 감사와 배선. 정책 경계, 실행별 카운터, `hygiene`, 음성 대조, 거부 게이트, `result == BattleTruth` 확인 |
| 4~7일 | `tarkov_like.json`/`tactical_world.py` 골격, 8 legs+gate+holdout, `official:false`, `told` 확장, seed 원장, `loopcard` 로컬 suite 검증 수정 |
| 5~8일 | `ItemDef`/`Inventory`/`Container`/`ItemUse`, `TacticalHuman440`/`Treatment`, `BodyHudView`, 10종 아이템 카탈로그 계약 |
| 7~10일 | Foundry 0.22km·1~2층·상시 출구 1개·플레이어 1+Scav 4, 1024×576 압축 HUD, 가상 커서, T2 규칙 |
| 10~14일 | 개발 16~30시드로 8 legs+4 드릴 실행, seed-cluster bootstrap 시험, go/no-go 검토, 100시드 홀드아웃 봉인. 차량 V-slice는 이 기간에 **설계만** 한다 |

## 10. 최종 권고

### 연습 전에 고칠 10개

1. **사실·용어부터 고친다.** Tarkov 공개 자료에서 플레이어 운전 차량이 확인되지 않고 BTR은 AI 서비스·V-Ex는 유료 탈출이며, UCAV는 공식 진영 목록에서 확인되지 않고 Mumble은 공식 IFF가 아니다. `Blacked`와 의식 소실, Energy/Hydration을 분리하고, 공개 UI에는 TarkovLike 대신 Extraction/Raid를 쓴다. `[공개 문서]`
2. **프로파일·API 경계를 고정한다.** `TarkovLike` 단위 variant, `BattleConfig`/`RaidConfig`/`VehicleConfig`/`FactionConfig`, `battle_*` 동결, `raid_*` 신설, `world_new` 선택적 `preset`, 기존 `aubg` 골든 테스트를 먼저 둔다. `[제안]`
3. **`truth_reads` 계측을 먼저 배선한다.** `TacticalObservation`/`RaidTruth`/`TacticalOracle`, 실행별 카운터, `hygiene` top-level, 음성 대조, `measured:true`, 점수 거부 게이트를 만들고 정책에서 `&mut Battle`을 제거한다. `[제안]`
4. **benchmark를 8 legs+gate+holdout으로 고정한다.** 10단을 만들지 않고 `aubg.1~8`을 동결하며, 새 benchmark는 `official:false`, `official_score:null`, `local_only:true`, `L3_APP_HARNESS`로 둔다. `loopcard.SUITES`와 로컬 suite 검증 분기를 먼저 고치고 L4를 주장하지 않는다. `[제안]`
5. **시드·판정을 정직하게 바꾼다.** 개발 16~30, 판정 100 seed-cluster, `map/preset+seed` 묶음, seed-cluster bootstrap, 홀드아웃 1회. 기존 96+96 대역과 튜닝에 쓴 시드는 재사용하지 않는다. `[제안]`
6. **P0 범위를 Foundry 하나로 줄이고 02/03 충돌을 해소한다.** 7부위·2출혈·통증·의료 4종·10종 아이템·8×6+2×2·최소 E/H·읽기 전용 중량으로 자르고, 골절·수술·전체 E/H·헬멧·탄도표는 P1로 보낸다. 차량 V-slice는 M1b다. `[제안]`
7. **BR 동작을 동결한다.** `pick_up()` 자동 적용은 BR 어댑터로 유지하고 `Signs`/`BattleTruth`/`aubg.1~8`을 건드리지 않는다. 99봇에게 전체 그리드를 돌리지 않고, Extraction 플레이어 1+Scav 4만 이벤트 구동 그리드를 쓴다. `[코드 확인]` `[제안]`
8. **HUD/UI를 분리한다.** `body-hud.js`는 로봇 검사기 패널로 남기고, 게임 프레임에는 56×90 실루엣·`TacticalSigns`·`h` 상세·인벤토리 오버레이를 새로 둔다. `Escape` 금지, `i`/`Tab` 닫기, 가상 커서, 1~3스텝 청크, T2에서 세계가 계속 흐르는 규칙을 명시한다. `[코드 확인]` `[제안]`
9. **성능 표기를 정정한다.** 5.70/57.30/63.00/37.00/625는 `[가정]`이고, 100ms는 로컬 `[BATTLE TIME]`이다. 이 PC가 RX 6600이 아님을 전제로 목표 하드웨어와 분리해 스텝·렌더·정책·대기·통신을 실측한다. `[해석]`
10. **소유권·라이선스를 정리한다.** `ActionSlotPlan`은 continual-harness 소유이므로 `TacticalSlotPlan`을 새로 두고, SDS를 2D 패커로 부르지 않는다. benchmark 루트 `LICENSE`/`NOTICE` 부재를 확인했으므로 새 JSON·러너 전에 라이선스·출처 표기를 정한다. `[코드 확인]` `[제안]`

### 연습 전에 하지 말 것 7개

1. 8×8km·4+4맵·3층+·옥상·지하·전역 포털을 Foundry P0 전에 만들지 않는다.
2. Foundry P0에 플레이어 운전 차량·장갑차·UCAV·BTR을 넣지 않는다. TarkovLike 차량은 기본 `Disabled`, `Extended` opt-in으로만 연다.
3. BR 100명/30Hz에 전체 그리드·수색·7부위 생존을 밀어 넣거나 `Fighter`/`Signs`/`BodyStatus`를 수정하지 않는다.
4. `body-hud.js`를 게임 프레임으로 쓰거나 7영역을 440 HP에 직접 매핑하지 않는다. `Escape`로 닫거나 T2에서 긴 `wait` 한 번으로 수색·치료를 처리하지 않는다.
5. 계측·음성 대조 없이 `truth_reads==0`, `L4_CALIBRATED_SIM`, `official` 점수를 주장하지 않는다. 정책에 `&mut Battle`을 넘기지 않는다.
6. 10단 사다리, 개발 기본 100시드, 기존 96+96 재사용, 사례 단위 부트스트랩을 seed 증거로 쓰기, 홀드아웃 튜닝을 하지 않는다.
7. PUBG/Tarkov 고유 지명·맵·아이콘·사운드·UI 문구·차량 모델을 복제하지 않는다. AUBG/PUBG 영상으로 학습하거나 라이브 PUBG에 접속하지 않으며, `index.txt`·옛 줄 수·`battle_eyes.rs`·`L4_INTERNAL_SIM` 전제를 반복하지 않는다.

### 최종 권고 5문장

1. 방향은 맞다. 공통 `tactical` 커널, 단위 `GameProfile`, 설정 분리, 관측/정답 경계, benchmark 온보딩은 현재 구조와 맞는다.
2. 그러나 현재 차량·자율주행·IFF·아이템·생존은 요구 수준이 아니라 프로토타입이므로, 첫 연습은 Foundry P0로 줄이고 차량은 M1b, IFF/장갑차는 M3, UCAV·4+4맵은 P2로 보내야 한다.
3. benchmark는 `aubg`를 동결한 채 8 legs+`latency_gate`+`final_holdout`, `L3_APP_HARNESS`, `official:false`, `truth_reads` 거부 게이트, 100 seed-cluster 판정으로 설계하라.
4. Tarkov 플레이어 차량·Mumble·UCAV를 공식 요소로 쓰지 말고, 플레이어 차량·IFF 질의·무인차는 `Extended`/벤치마크 확장으로 표시하며, 상용 명칭·에셋·영상 학습을 배제하라.
5. 전체 계획은 75~135인주 `[가정]`으로 커지므로, 전제 수정과 M0/M1 착수 조건 없이 원안을 한 번에 채택하지 않는다.

**최종 판정: 범위 축소 후 채택.** 단, 위 “연습 전에 고칠 10개”와 M0/M1 착수 조건을 충족하지 못하면 보류한다.

## 부록 A. 공개 출처

### PUBG

- 차량 목록: https://pubg.com/en/game-info/vehicles
- BRDM-2 공지: https://pubg.com/en/news/1723
- BRDM-2 위키: https://pubg.fandom.com/wiki/BRDM-2
- Update 7.3 차량 피해 구역: https://pubg.com/en-us/2020/06/08/update-7-3
- Update 9.2 운전자 사격: https://pubg.com/en-us/2020/11/10/update-9-2
- Update 18.2 연료: https://pubg.com/en/news/1741
- Update 42.1: https://pubg.com/en/news/10179
- Update 42.3 차량 사격: https://pubg.com/en/news/10885
- Update 43.1 수상: https://pubg.com/en/news/11057
- Console Update 10.1 Haven AI Pillar Tactical: https://pubg.com/2020/12/14/console-update-10-1-patch-notes
- TPP/FPP 안내: https://support.pubg.com/hc/en-us/articles/115004198834-How-to-play-PUBG

### Tarkov 공식

- BTR-82A 0.14.0.0: https://escapefromtarkov.com/news/id/277
- Woods BTR 0.14.5.0: https://escapefromtarkov.com/news/id/286
- Scav karma: https://escapefromtarkov.com/news/id/205?lang=en
- VOIP 0.12.12: https://escapefromtarkov.com/news/id/218?lang=en
- Player Scav: https://escapefromtarkov.com/news/id/53?lang=en
- 1.4.0.0: https://www.escapefromtarkov.com/news/id/428
- Health system 지원 문서: https://www.escapefromtarkov.com/support/knowledge/442

### Tarkov 위키·커뮤니티 가이드

- Health system: https://escapefromtarkov.miraheze.org/wiki/Health_system
- Medical: https://escapefromtarkov.miraheze.org/wiki/Medical
- Provisions: https://escapefromtarkov.miraheze.org/wiki/Provisions
- IFAK: https://escapefromtarkov.miraheze.org/wiki/IFAK_individual_first_aid_kit
- Events: https://escapefromtarkov.miraheze.org/wiki/Events
- TarkovKit Medkits: https://tarkovkit.com/en/health-injectors/medkits
- TarkovKit Survival: https://tarkovkit.com/en/guides/beginner/survival
- TarkovProject Health: https://www.tarkovproject.app/en/guides/health
- Tarkov 포럼, 인벤토리 조작 중 치료 취소: https://forum.escapefromtarkov.com/topic/120395-meds-interrupts-on-left-click-when-in-inventory/
- V-Ex 차량 탈출(커뮤니티 가이드): https://onlyfarms.gg/wiki/escape-from-tarkov/car-extract-what-does-it-mean

### 기타

- Mumble 공식: https://www.mumble.info/
- AUBG 공식 계약·점수 블록: `benchmarks/aubg.json` `[공식 확인]`. 로컬 7단계 루프·가드레일: `HARNESS.md`, `CLAUDE.md`.

## 부록 B. 표기

- `[공식 확인]` AUBG README·API·Terms·benchmark 공식 블록에서 확인.
- `[코드 확인]` `louis-vision`/`benchmark` 현재 커밋 코드에서 확인.
- `[공개 문서]` PUBG/Tarkov 공개 패치 노트·위키·커뮤니티 자료.
- `[환경 확인]` 이 세션 PC 조회.
- `[미확인]` 공식/공개 자료로 확정하지 못함.
- `[해석]` 위 근거로부터의 판단.
- `[제안]` 기획·설계 제안.
- `[가정]` 검증 전 임시 수치·전제.

> **조사 방법.** 이 문서는 `louis-vision`·`benchmark` 코드를 읽기 전용으로 대조하고, 공개 PUBG/Tarkov 자료를 조사한 4개 OpenCode 세션(공통 진행·차량·IFF, 아이템 저장, 생존·의료, 통합·benchmark·레드팀)의 결과를 순차적으로 통합했다. 공식 AUBG는 0판·키 없음이며, 라이브 PUBG/Tarkov에 접속하지 않았다.
