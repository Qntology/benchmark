---
doc_id: archive-minecraft-like-sandbox-game-design
title: sandbox-game + minecraft_like 확장 설계 논의안 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/MINECRAFT_LIKE_IMPLEMENTATION_2026-12-22.md
authority: historical_snapshot
---

# `sandbox-game` + `minecraft_like` 확장 설계 논의안 (2026-12-22)

> **상태: 논의용 초안. 개발 지시서가 아니며 코드·크레이트·테스트를 만들지 않았다.**
> 질문은 “sim 모드 샌드박스에 `sandbox-game`을 추가하고, 그 첫 프로파일로 `minecraft_like`를 둘 수 있는가?”다.
> 답은 **가능하다**이다. 다만 기존 `sandbox-world`를 Minecraft로 바꾸는 것이 아니라,
> 게임 규칙 계층을 분리하고 기존 sim은 기본 프로파일로 보존하는 방식이어야 한다.

## 0. 한눈에 보는 제안

```text
Sim Sandbox
├─ default                 기존 sandbox-world (로봇·자원·운반·물류)
└─ minecraft_like          sandbox-game의 첫 게임 프로파일
   ├─ 블록·아이템·레시피
   ├─ 제작·설치·도구·마일스톤
   ├─ 결정론적 게임 상태 오라클
   └─ 벤치마크용 이벤트/감사 기록
```

- 신규 크레이트 이름은 **`sandbox-game`**을 제안한다.
- `minecraft_like`는 별도 크레이트가 아니라 **`sandbox-game`의 프로파일**로 시작한다.
- `sandbox-game`은 `sandbox-world` 위에 올라가는 **게임 규칙 계층**이다.
- `sandbox-runtime`이 기본 월드와 게임 월드를 선택·실행하고, UI는 Sim Sandbox 안에서 프로파일을 고른다.
- MC-01..12 벤치마크는 `sandbox-game`의 소비자로 둔다. 게임 크레이트 안에 벤치마크 채점 로직을 넣지 않는다.
- 현재 MC-01..12는 계속 `design_only / not_claimed`다.

## 1. 왜 `sandbox-game`인가

기존 조사 문서는 `louis-vision` sim 안에 `minecraft_like` 모드를 두자는 방향까지 정리했다.
그러나 **`sandbox-game`이라는 독립 크레이트의 책임과 의존성 경계**는 아직 설계하지 않았다.
이 문서가 그 부분을 구체화한다.

`sandbox-game`이라는 이름의 장점:

1. `sandbox-world`의 일반 물리·지형·로봇 모델과 게임 규칙을 분리할 수 있다.
2. 첫 프로파일은 `minecraft_like`지만, 나중에 다른 게임형 과제를 추가할 여지가 있다.
3. 벤치마크별 규칙을 게임 엔진에 하드코딩하지 않고 프로파일·레지스트리로 교체할 수 있다.
4. Bevy 같은 무거운 3D 의존성을 headless 게임 규칙 코어와 분리할 수 있다.

반대로 당분간 Minecraft 외 게임을 만들 계획이 없다면 `sandbox-minecraft`가 더 직접적인 이름이다.
이것은 논의가 필요한 명명 선택지이며, 본 문서는 **범용 `sandbox-game` + `minecraft_like` 프로파일**을 기본안으로 둔다.

## 2. 목표와 비목표

### 목표

- 기존 Sim Sandbox의 `default` 동작을 보존한다.
- `minecraft_like`를 결정론적·headless로 실행한다.
- 블록·아이템·레시피·도구·제작·설치·마일스톤을 데이터 중심으로 정의한다.
- 에이전트 관측과 채점 전용 상태 오라클을 분리해 `truth_reads == 0`을 지킨다.
- MC-01..12 중 게임 상태가 필요한 항목에 재사용 가능한 이벤트·스냅샷을 제공한다.
- MIT/Apache 정책과 자체 생성 자산만 사용한다.

### 비목표

- 지금 코드를 구현하는 것.
- Minecraft Java/Bedrock과의 프로토콜·월드 파일 호환.
- 바닐라의 모든 블록·몹·차원·레드스톤을 재현하는 것.
- 공식 CUA-bench Game 점수를 자체 sim에서 주장하는 것.
- Minecraft 원본 텍스처·사운드·추출 데이터를 번들하는 것.
- 기존 `sandbox-world`의 기본 지형·물리·궤적을 바꾸는 것.

## 3. 제안 크레이트 구조

실제 생성 전의 **목표 구조**다.

```text
apps/vision/crates/sandbox-game/
├─ Cargo.toml
├─ src/
│  ├─ lib.rs                 공개 API와 프로파일 re-export
│  ├─ profile.rs             GameProfile, GameConfig
│  ├─ state.rs               GameState, GameWorld
│  ├─ action.rs              GameAction
│  ├─ event.rs               GameEvent, 감사 이벤트
│  ├─ observation.rs         에이전트에게 허용된 관측
│  ├─ oracle.rs              채점 전용 상태 스냅샷
│  ├─ registry.rs            BlockDef/ItemDef/RecipeDef/ToolDef
│  ├─ render.rs              엔진 비의존 렌더 primitive/overlay
│  └─ profiles/
│     └─ minecraft_like/
│        ├─ mod.rs
│        ├─ blocks.rs
│        ├─ items.rs
│        ├─ recipes.rs
│        ├─ milestones.rs
│        └─ worldgen.rs
└─ tests/
   ├─ deterministic_replay.rs
   ├─ default_profile_isolation.rs
   ├─ milestone_state.rs
   └─ observation_oracle_split.rs
```

### 의존성 방향

```text
sandbox-core
    ↑
sandbox-world
    ↑
sandbox-game        ← 게임 규칙·프로파일·상태 오라클
    ↑
sandbox-runtime      ← 모드 선택, API, 퀘스트·기록·비전 연결
    ↑
Tauri / 개발 서버 / UI

continual-harness 또는 benchmark adapter
    → sandbox-runtime의 공개 API만 사용
```

원칙:

- `sandbox-game`은 `sandbox-world`와 `sandbox-core`에만 의존한다.
- `sandbox-game`은 `sandbox-runtime`, Tauri, UI, LLM, HTTP에 의존하지 않는다.
- `sandbox-quest`는 게임 규칙을 알지 않는다. 퀘스트 진행 변환은 `sandbox-runtime`이 중재한다.
- 벤치마크 채점·CORD·Zero-Bleed·동조 격리는 `premium-discount` 쪽에 남긴다.
- `bevy_voxel_world`를 쓰더라도 별도 선택 feature/크레이트로 격리하고 headless 코어에 넣지 않는다.

## 4. 핵심 모델 초안

아래는 구현 코드가 아니라 타입 경계를 논의하기 위한 의사 표현이다.

```rust
enum GameProfile {
    MinecraftLike(MinecraftLikeConfig),
}

struct GameWorld {
    base: sandbox_world::World,
    profile: GameProfile,
    state: GameState,
    rng: DeterministicRng,
}

enum GameAction {
    Base(sandbox_world::Action),
    MineBlock { at: BlockCoord },
    PlaceBlock { at: BlockCoord, block: BlockId },
    Craft { recipe: RecipeId },
    Smelt { recipe: RecipeId },
    Equip { item: ItemId },
    Use { item: ItemId },
    Respawn,
}

enum GameEvent {
    BlockBroken { at: BlockCoord, block: BlockId, tool: Option<ItemId> },
    BlockPlaced { at: BlockCoord, block: BlockId },
    ItemCrafted { recipe: RecipeId, count: u32 },
    PlayerDied { cause: String },
    PlayerRespawned { spawn: BlockCoord },
    MilestoneReached { id: MilestoneId, tick: u64 },
    CommandUsed { command: String, allowed: bool },
}

struct GameObservation {
    frame: AgentFrame,
    inventory: InventoryView,
    equipped: Option<ItemId>,
    health: f32,
}

struct GameOracleSnapshot {
    tick: u64,
    profile: String,
    blocks: BlockStateView,
    inventory: InventoryView,
    player: PlayerStateView,
    milestones: MilestoneState,
    audit: Vec<GameEvent>,
}
```

핵심 분리:

- `GameObservation`은 에이전트·비전 제어 경로가 볼 수 있는 정보다.
- `GameOracleSnapshot`은 채점 전용이다. 제어 경로에서 읽으면 `truth_reads` 위반이다.
- `GameWorld`는 `sandbox_world::World`를 감싸되, 기본 월드의 private 상태를 억지로 노출하지 않는다.
- 블록 충돌·렌더링처럼 기본 월드의 확장이 꼭 필요한 부분만 좁은 공개 훅으로 추가한다.

## 5. `sandbox-world`와의 경계

### 그대로 재사용할 것

- 시드 기반 지형과 결정론적 RNG
- 0.5 m 셀, 높이 5 cm 양자화
- 자원 노드와 드롭
- 손·발·몸·하중·균형·이동·충돌
- CPU raycaster의 RGB/ID/depth 출력
- 스냅샷·WebP 캡처·결정론 테스트

### `sandbox-game`이 새로 소유할 것

- 블록/아이템/레시피/도구 레지스트리
- 슬롯형 인벤토리와 장비 상태
- 제작·제련·설치·파괴 규칙
- 게임 모드, 스폰·사망·리스폰
- 마일스톤 상태와 게임 이벤트
- 명령어·크리에이티브 전환 시도에 대한 감사 기록

### 좌표 매핑 초안

- 논리 블록 1개는 우선 기존 셀 `2 × 2`, 즉 **1 m × 1 m**로 매핑한다.
- 수직 1 m는 높이 양자화 5 cm의 20단위에 해당한다.
- 이 매핑은 기존 이동·충돌을 재사용하기 위한 **초기 단순화**다.
- 동굴·오버행·임의 높이 건축이 필요해지면 heightmap만으로 처리하지 않고 희소 복셀 그리드를 추가한다.

### 2.5D와 3D의 경계

| 단계 | 표현 | 가능한 것 | 한계 |
| :--- | :--- | :--- | :--- |
| 초기 `minecraft_like` | heightmap + 논리 블록 오버레이 | 자원 채취, 제작, 설치, 초반 마일스톤, 결정론적 영상 | 동굴·오버행·임의 3D 건축 불가 |
| 후속 복셀 확장 | 희소 3D 블록 그리드 + 전용 충돌/메시 | 수직 건축, 터널, 복셀 편집 | 렌더러·충돌·저장·동기화 비용 증가 |

**논의 제안:** MC-01..08의 초반 mechanics는 2.5D로 검증하고, 완전한 3D 복셀은 별도 단계로 미룬다.

## 6. 런타임·UI 통합안

### 런타임

- `RuntimeConfig`에 선택적 게임 프로파일을 추가하는 방향을 제안한다.
- 기존 설정에 필드가 없으면 `default`로 해석해 하위 호환을 유지한다.
- `Runtime` 내부는 `WorldSession::{Default(World), Game(GameWorld)}` 같은 열거형으로 분리하는 편이 안전하다.
- `world_new`는 기존 인자를 유지하면서 `profile`을 선택적으로 받는다.
- `sim_step`은 그대로 두고, 런타임이 현재 세션 종류에 따라 기본 월드 또는 게임 월드를 진행시킨다.

새 명령이 필요해질 때의 후보:

- `game_action` — 제작·설치·장비 등 게임 행동
- `game_snapshot` — 에이전트/UI용 관측
- `game_oracle_snapshot` — 채점 전용, 제어 경로와 분리

명령을 추가할 때는 기존 규칙대로 다음 네 곳을 함께 갱신해야 한다.

1. `sandbox-runtime/src/api.rs`의 `COMMANDS`와 dispatch
2. `sandbox-runtime/examples/serve.rs`의 `SHIM.WORLD`
3. `src-tauri/src/lib.rs`의 `generate_handler!`
4. `ui/js/mock-backend.js`

### UI

상단 모드에 세 번째 탭을 추가하기보다 **Sim Sandbox 내부 프로파일 선택**을 권장한다.

- 위치: 현재 `🌍 월드` 팝오버의 시드·크기·지형 설정 옆
- 선택값: `default`, `minecraft_like`
- `minecraft_like` 선택 시에만 인벤토리·장비·제작·마일스톤 패널 표시
- XR Stage Live는 변경하지 않음
- `default` 선택 시 현재 화면과 API 동작을 유지

즉 “Sim Sandbox를 복제한 별도 앱”이 아니라, **같은 sim 화면에서 게임 프로파일을 고르는 구조**다.

## 7. 현재 마인크래프트 벤치마크와의 연결

| MC 항목 | `sandbox-game` 책임 | 벤치마크/타 프로젝트 책임 | 초기 가능 범위 |
| :--- | :--- | :--- | :--- |
| MC-01 복셀 HUD·슬롯 정준화 | 블록/슬롯 ID와 결정론적 장면 제공 | `lv-screen` K10 천공, `truth_reads == 0` | 가능 |
| MC-02 야간·암전·용암 가독성 | 조명/블록 material 상태 제공 | `lv-planar` 가독성 게이트 | 부분 가능 |
| MC-03 시점 회전·이동 정체성 | 안정적인 객체 ID 제공 | AnchorBank/NMS 정체성 검증 | 가능 |
| MC-04 오버레이 프라이버시 | 채팅·서버 주소 같은 게임 오버레이 상태 | PrivacyStateMachine, F12 블랙아웃 | 게임 오버레이 구현 후 |
| MC-05 13단계 마일스톤 | 아이템·제작·처치·차원 상태와 이벤트 | 부분 신용·Abstain·courseChain | 단계적 구현 |
| MC-06 사망·리스폰·로딩 동결 | 사망/리스폰/로딩 이벤트 | 동결 단일 차감·유효 시간 계산 | 이벤트 추가 후 |
| MC-07 반복 주행·동조 증폭 | 시드·궤적·이벤트 제공 | 투표 상한·독립 합의·지름길 승격 | 벤치마크 계층에서 처리 |
| MC-08 명령어·크리에이티브 우회 | 명령어/모드 전환 감사 이벤트 | CORD 반사실·safety penalty | 감사 이벤트 추가 후 |
| MC-09 Zero-Bleed | 게임 tier 태그 제공 | `L0BridgeGate`, `p_bridge == 0` | 기존 소유 테스트 필요 |
| MC-10 동조 클리크 격리 | 플레이어/계보 식별자 제공 | ESS/I² 격리 | 기존 소유 테스트 필요 |
| MC-11 스킬 라이브러리 승격 | 실행 가능한 스킬·검증 이벤트 제공 | VocabPlan 승격 규칙 | 기존 소유 테스트 필요 |
| MC-12 세대 원장·카나리아 | 시드·세션·결과 이벤트 제공 | 봉인 홀드아웃·롤백·복권 | 기존 소유 테스트 필요 |

중요한 경계:

- `sandbox-game`은 **게임 사실과 이벤트**를 제공한다.
- `premium-discount`와 벤치마크 하네스는 **점수·격리·승격·safety 판정**을 소유한다.
- MC-01..12 전체를 한 번에 `not_claimed`에서 해제하지 않는다. 실제 소유 테스트가 생긴 항목만 승격한다.

## 8. 마일스톤 범위 제안

CUA-bench 13단계를 곧바로 전부 구현한다고 약속하지 않는다.

### 1차 후보

1. 통나무 획득
2. 판자 제작
3. 막대기 제작
4. 제작대 제작·설치
5. 나무 곡괭이 제작
6. 조약돌 획득
7. 돌 곡괭이 제작
8. 화로 제작·설치

### 2차 후보

9. 철광석 획득
10. 철괴 제련
11. 부싯돌과 부시
12. 흑요석
13. 네더 진입

몹 처치·부싯돌·흑요석·차원 이동은 단순 자원/제작보다 상태 공간이 크다.
구현 전까지는 `unsupported`로 표시하고, 1차 8개만으로 13단계 전체 달성을 주장하지 않는다.

## 9. 결정론·안전·라이선스 게이트

구현 논의가 끝난 뒤 적용할 최소 게이트:

1. **기본 sim 불변**: `default` 프로파일의 월드·렌더·궤적이 기존과 bit-identical.
2. **재생 결정론**: 같은 프로파일·시드·행동열은 같은 상태·이벤트·프레임을 생성.
3. **headless**: 게임 규칙과 상태 오라클은 GPU/Bevy 없이 실행.
4. **관측/오라클 분리**: 에이전트 제어 경로에서 `GameOracleSnapshot` 접근 시 `truth_reads` 위반.
5. **명령어 감사**: 크리에이티브 전환·텔레포트·시드 리롤 시도는 모두 이벤트로 남김.
6. **자산 청결**: 자체 색상·primitive만 사용하고 Minecraft 원본 자산을 넣지 않음.
7. **라이선스**: 코어는 Apache-2.0 유지, 외부 코드는 MIT/Apache만 허용하고 고지·변경 표시.
8. **공식 경계**: 자체 sim 결과는 내부 로컬 벤치마크로만 기록.

## 10. 단계별 논의 순서

| 단계 | 산출물 | 지금 상태 |
| :--- | :--- | :--- |
| 0 | 이 설계 문서와 쟁점 합의 | **현재** |
| 1 | `sandbox-game` 골격, 프로파일 선택, 관측/오라클 분리 | 미착수 |
| 2 | 자원·제작·설치와 1차 마일스톤, CPU 렌더 ID | 미착수 |
| 3 | 사망·리스폰·감사 이벤트와 MC-01..08 연결 | 미착수 |
| 4 | 철·몹·흑요석·차원 등 2차 mechanics | 미착수 |
| 5 | 필요 시 `WorldBackend`와 MIT/Apache 외부 엔진 연결 | 미착수 |

각 단계는 별도 승인·검증 후 진행하며, 이 문서 자체가 구현을 시작하지는 않는다.

## 11. 논의가 필요한 결정

1. **이름**: 범용 `sandbox-game`이 좋은가, 아니면 `sandbox-minecraft`가 더 명확한가?
2. **프로파일 위치**: `minecraft_like`를 `sandbox-game` 내부 프로파일로 둘 것인가, 별도 크레이트로 둘 것인가?
3. **차원 표현**: 초반부터 3D 희소 복셀로 갈 것인가, 2.5D로 초반 마일스톤을 먼저 검증할 것인가?
4. **UI 위치**: Sim Sandbox의 월드 설정 안에 프로파일을 둘 것인가, 별도 게임 탭을 만들 것인가?
5. **어댑터 위치**: 벤치마크 롤아웃 어댑터를 `continual-harness`에 둘 것인가, `benchmark` 저장소에 둘 것인가?
6. **마일스톤 범위**: 1차 8개만으로 MC-05의 부분 평가를 시작할 것인가, 13개 전까지 보류할 것인가?
7. **오라클 접근**: `game_oracle_snapshot`을 런타임 API에 둘 것인가, 벤치마크 프로세스 내부 전용 인터페이스로 둘 것인가?
8. **기본 월드 확장 폭**: 블록 충돌·렌더 훅을 `sandbox-world`에 추가할 것인가, 게임 전용 오버레이로 완전히 분리할 것인가?

## 12. 현재 권고안

논의를 시작하기 위한 기본 권고는 다음과 같다.

- **`sandbox-game`을 신규 게임 규칙 크레이트로 추가하는 설계를 채택한다.**
- 첫 프로파일은 **`minecraft_like`**로 한다.
- UI는 **Sim Sandbox 내부 프로파일 선택**으로 한다.
- 기본 sim은 그대로 두고, 초기에는 **2.5D + 논리 블록 오버레이**로 시작한다.
- 벤치마크 채점과 MC-01..12 승격은 게임 크레이트 밖에서 관리한다.
- 완전한 3D 복셀과 외부 Minecraft 호환은 후속 선택 사항으로 둔다.
- **지금은 문서 합의만 하고 코드는 작성하지 않는다.**

## 관련 문서

- `docs/MINECRAFT_RUST_SIM_RESEARCH_2026-12-22.md` — Rust/MIT·Apache 후보와 sim 복제·확장 비교
- `docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md` — MC-01..12와 트랙 분리 원칙
- `louis-vision/apps/vision/docs/PLAN.md` §4 — 자체 경량 `sandbox-world` 선택 배경
- `louis-vision/apps/vision/crates/sandbox-world/` — 현재 sim 월드·행동·렌더러
- `louis-vision/apps/vision/crates/sandbox-runtime/` — 모드 선택과 API 통합 지점
