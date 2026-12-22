---
doc_id: minecraft-rust-sim-research-2026-12-22
title: "ADR-0005: Minecraft — Rust/MIT·Apache 오픈소스와 louis-vision sim 고도화 검토 (2026-12-22)"
doc_type: decision
status: active
authority: normative
contracts_bound: []
rust_crates_bound: []
---
# ADR-0005: Minecraft — Rust/MIT·Apache 오픈소스와 louis-vision sim 고도화 검토 (2026-12-22)

> **결론: 라이선스상 가능하며, 권장 경로는 sim 모드 복제가 아니라 `louis-vision` sim의 격리된 Minecraft-like 모드 확장이다.**
> 단, 현재 sim은 Minecraft가 아니라 2.5D 자원 채취 시뮬레이터다. 간단한 마일스톤·제작·설치 벤치마크는 확장으로 가능하지만,
> 완전한 3D 복셀·바닐라 호환까지 목표로 하면 별도 복셀 백엔드가 필요하다.
> 이 문서는 **구현 경로 조사**이며 MC-01..12 실행 완료나 공식 CUA-bench 점수를 주장하지 않는다.

## 1. 질문과 판정 기준

검토 질문은 두 가지다.

1. Rust Minecraft 오픈소스를 **MIT 또는 Apache-2.0 조건**으로 벤치마크에 활용할 수 있는가?
2. 기존 `louis-vision` sim을 **복제**하는 편이 나은가, **Minecraft 모드를 확장**하는 편이 나은가?

판정 기준:

- 코드 라이선스가 MIT, Apache-2.0 또는 `MIT OR Apache-2.0`일 것.
- 저장소 루트·패키지 매니페스트의 표기뿐 아니라 **LICENSE 원문**을 확인할 것.
- 결정론적 시드, headless 실행, RGB/ID/depth 상태 오라클, 기존 손·발·몸 모델과의 결합을 유지할 것.
- Minecraft 코드 라이선스와 별개로 **게임 자산·추출 데이터·상표·로고는 번들하지 않을 것**.
- 공식 CUA-bench Game과 내부 MC-01..12를 혼동하지 않을 것.

## 2. 현재 sim 모드의 실제 범위

여기서 sim 모드는 `louis-vision/apps/vision`의 **Sim Sandbox**를 뜻한다.

| 구성 | 현재 구현 | Minecraft 확장에 주는 의미 |
| :--- | :--- | :--- |
| 월드 | `sandbox-world::Terrain`: 0.5 m 셀, 높이 5 cm 양자화의 heightmap | 빠른 지형·자원 배치는 가능하지만 임의의 3D 블록 쌓기·굴착과는 다르다 |
| 자원 | `NodeKind`: 나무·바위·석탄·철, `ItemKind`: 원목·돌·석탄·철광석·택배 | 광석·채취·드롭은 이미 있다 |
| 행동 | `Action`: 이동·회전·응시·채취·줍기·운반·버리기·분할·밀기 | 제작·설치·파괴·도구 사용·전투 행동은 새로 필요하다 |
| 인벤토리 | `Agent.carried: Vec<(ItemKind, f32)>` | 수량형 자원에는 충분하지만 슬롯·내구도·제작법은 없다 |
| 렌더링 | CPU software raycaster, RGB/ID/depth 동시 출력 | 벤치마크용 정답 영상은 유리하다. 복셀 메시·청크·면 컬링은 새로 필요하다 |
| 물리 | 로봇 손·발, 하중, 균형, 지형 통과, 배터리 | Minecraft식 단순 충돌보다 무겁지만 기존 검증 자산을 재사용할 수 있다 |
| 런타임 | `sandbox-runtime`의 명령·퀘스트·SDS·시계열·기록 | 결정론적 상태 오라클과 벤치마크 기록으로 연결하기 좋다 |
| UI | Sim Sandbox / XR Stage Live 분리, `world_new`·`sim_step` 폴링 | 모드 선택과 패널을 추가할 수 있다. 신규 명령은 API·서버 shim·Tauri·mock을 함께 고쳐야 한다 |

로컬 근거:

- `louis-vision/apps/vision/crates/sandbox-world/src/terrain.rs` — `CELL_M = 0.5`, `HEIGHT_QUANT_CM = 5`, `TerrainKind::{Open,Rugged}`.
- `.../src/kinds.rs` — 4종 노드, 5종 아이템, 경도·드롭.
- `.../src/world.rs` — `WorldConfig`, `Action`, `Agent.carried`, 노드 생성·채취·드롭·결정론적 시뮬레이션.
- `.../src/render.rs` — CPU raycaster와 RGB/ID/depth 프레임.
- `louis-vision/apps/vision/crates/sandbox-runtime/src/api.rs` — `world_new`, `sim_step`, 인벤토리·월드 API.
- `louis-vision/apps/vision/docs/PLAN.md` §4 — 이미 “이 월드는 Minecraft가 아니다”라고 명시하고 자체 경량 월드를 선택했다.

즉 현재 sim은 **Minecraft의 자원 채취 루프와 블록풍 표현을 참조한 자체 시뮬레이터**다. 실제 Minecraft 프로토콜·월드·제작 시스템을 내장한 것이 아니다.

## 3. Rust 오픈소스 라이선스 조사

확인은 2026-12-22에 GitHub 저장소 메타데이터, `Cargo.toml`, LICENSE 원문으로 했다. 아래 revision은 당시 확인한 HEAD다.

| 프로젝트 | 확인된 라이선스 | 역할과 한계 | 판정 |
| :--- | :--- | :--- | :--- |
| [valence-rs/valence](https://github.com/valence-rs/valence) `c4177ca` | **MIT** — [LICENSE.txt](https://raw.githubusercontent.com/valence-rs/valence/main/LICENSE.txt), [Cargo.toml](https://raw.githubusercontent.com/valence-rs/valence/main/Cargo.toml) | Bevy ECS 기반 Minecraft Java 서버 프레임워크. `0.2.0-alpha.1+mc.1.20.1`. 서버 프로토콜·청크·인벤토리 등은 있으나 바닐라 mechanics와 렌더러는 직접 구현해야 하고 초기 개발 단계 | **조건부 활용 가능** — 외부 서버 백엔드/프로토콜 참고. 로고는 CC BY-NC-ND 4.0이므로 사용하지 않음 |
| [azalea-rs/azalea](https://github.com/azalea-rs/azalea) `d2625ea` | **MIT** — [LICENSE.md](https://raw.githubusercontent.com/azalea-rs/azalea/main/LICENSE.md), [Cargo.toml](https://raw.githubusercontent.com/azalea-rs/azalea/main/Cargo.toml) | `0.18.0+mc26.4.1`의 Rust 봇·클라이언트·프로토콜 크레이트. 서버나 월드 렌더러가 아니다 | **조건부 활용 가능** — 실제 서버에 접속하는 에이전트 어댑터. 별도 서버 필요 |
| [feather-rs/feather](https://github.com/feather-rs/feather) `4b15222` | **Apache-2.0** — [LICENSE.md](https://raw.githubusercontent.com/feather-rs/feather/main/LICENSE.md) | Rust 서버지만 README가 **inactive**를 명시하고 Valence를 권장. Minecraft 1.16.5, 기능 미완성 | **신규 기반으로는 비권장** |
| [splashdust/bevy_voxel_world](https://github.com/splashdust/bevy_voxel_world) `37ec0b5` | **MIT OR Apache-2.0** — [LICENCE-MIT](https://raw.githubusercontent.com/splashdust/bevy_voxel_world/main/LICENCE-MIT), [LICENCE-APACHE](https://raw.githubusercontent.com/splashdust/bevy_voxel_world/main/LICENCE-APACHE), [Cargo.toml](https://raw.githubusercontent.com/splashdust/bevy_voxel_world/main/Cargo.toml) | Bevy 0.20 복셀 월드 플러그인. 청크·메싱·복셀 편집을 제공하지만 게임 규칙·벤치마크 상태 오라클은 없다 | **선택적 3D 렌더러 후보** — Bevy/GPU 의존과 관찰·행동 API 구현 비용 감수 |
| [horizon-rust/horizon](https://github.com/horizon-rust/horizon) `448b9ed` | **LGPL-3.0** — [LICENSE 원문](https://raw.githubusercontent.com/horizon-rust/horizon/main/LICENSE). GitHub API는 `NOASSERTION` | Rust Minecraft 재구현이지만 현재 라이선스가 과거 계획서의 MIT 표기와 다르다 | **엄격한 MIT/Apache 조건에서는 제외** |
| [Pumpkin-MC/Pumpkin](https://github.com/Pumpkin-MC/Pumpkin) `95f537e` | **GPL-3.0** — [LICENSE](https://raw.githubusercontent.com/Pumpkin-MC/Pumpkin/blob/master/LICENSE) | 활발한 Rust 서버지만 copyleft | **엄격한 MIT/Apache 조건에서는 제외** |

### 3.1 기존 계획서에서 바로잡을 점

`louis-vision/apps/vision/docs/PLAN.md` §2.3·§4에는 Horizon이 `MIT(코드)`로 적혀 있다.
그러나 2026-12-22 현재 `horizon-rust/horizon`의 LICENSE 원문은 **LGPL-3.0**이다.
따라서 과거 표기를 근거로 Horizon을 허용 후보에 넣으면 안 된다.
또한 `WorldBackend` 트레이트는 계획서에 언급됐지만 현재 소스에서 해당 트레이트 구현을 찾지 못했다.

### 3.2 라이선스상 가능한 것과 불가능한 것

- **가능**: 기존 Apache-2.0 sim을 확장하고, 필요한 경우 MIT/Apache 코드를 별도 의존성으로 사용.
- **가능**: MIT 코드를 복사·수정·배포. 단 저작권 표시와 MIT 허가 문구를 사본의 substantial portion에 포함.
- **가능**: Apache-2.0 코드를 사용·수정·배포. 단 라이선스 사본, 저작권·귀속 고지 유지, 수정 파일의 변경 표시, 해당 시 NOTICE 유지.
- **불가/비권장**: GPL·LGPL 코드를 엄격한 MIT/Apache 전용 코어에 섞는 것.
- **별도 권리 필요**: Minecraft 이름, 로고, 텍스처, 사운드, 추출한 원본 게임 데이터. 코드 라이선스가 이 권리까지 주지 않는다.
- **의존성 전체 확인 필요**: 루트 저장소 라이선스만으로 전이 의존성·예제 자산까지 보증되지 않는다. 채택 전 고정 커밋에서 `cargo deny`/`cargo about`과 수동 자산 검토를 수행한다.

현재 `benchmark` 저장소에는 루트 `LICENSE`/`NOTICE`가 없다. sim 소스를 이 저장소로 복사한다면
Apache-2.0 라이선스 사본과 출처·변경 고지를 함께 추가해야 한다. 반면 `louis-vision` 안에서 확장하면
기존 Apache-2.0 루트 라이선스와 고지 체계를 그대로 쓸 수 있다.

## 4. 세 가지 구현 경로 비교

| 경로 | 라이선스 | 기술적 평가 | 유지보수 | 판정 |
| :--- | :--- | :--- | :--- | :--- |
| **A. sim 소스 복제/포크** | 같은 Apache-2.0이라 가능. 단 고지·변경 표시 필요 | 복사 즉시 Minecraft 기능이 생기지는 않는다. 현재 한계가 그대로 복제된다 | 매우 나쁨. 세계·물리·렌더러·런타임·UI가 갈라져 원본 개선을 다시 이식해야 함 | **비권장**. 짧은 일회성 실험 외에는 부적합 |
| **B. 기존 sim에 Minecraft-like 모드 확장** | 가장 단순. 기존 Apache-2.0 유지 | 자원·채취·인벤토리·CPU 렌더러·결정론·퀘스트를 재사용. 제작·설치·도구·마일스톤 오라클을 추가 | 모드 격리와 기본 궤적 회귀 테스트가 필요하지만 장기적으로 유리 | **권장** |
| **C. 외부 Rust 엔진/서버를 별도 백엔드로 연결** | MIT/Apache 후보 선택 가능. Horizon·Pumpkin은 제외 | 실제 프로토콜/복셀 생태계를 쓸 수 있으나 결정론·headless·RGB/ID/depth·기존 로봇 모델 연결을 새로 만들어야 함 | 외부 버전·프로토콜 변화에 민감 | **선택적 후속 경로** |

참고로 현재 `sandbox-world`·`sandbox-runtime`·`sandbox-quest`·UI만 합쳐도 약 10만 줄이다
(2026-12-22 단순 집계: 각각 약 20,001 / 56,565 / 1,165 / 23,387줄, `sandbox-core`와 Tauri 제외).
전체 복제는 기능 고도화보다 중복과 검증 비용을 먼저 키운다.

### 4.1 “모드 화면만 복사”하는 경우

Sim Sandbox 탭과 UI 패널을 복제해 `Minecraft Sim` 탭을 만드는 것은 가능하다.
다만 이것은 **표현 계층 복제**일 뿐이며, 월드·행동·제작·상태 판정은 별도로 구현해야 한다.
UI만 복사하고 백엔드를 공유하는 것은 가능하지만, 소스 전체를 포크하는 것과는 구분한다.

## 5. 권장 구현안

### 5.1 1단계 — `minecraft_like` 프로파일을 기존 sim 안에 격리

전체 복셀 엔진을 바로 만들지 말고, 벤치마크에 필요한 최소 mechanics부터 추가한다.

> 후속 설계 논의: `sandbox-game` 크레이트의 책임·의존성·MC-01..12 연결을 구체화한
> `docs/archive/plans_and_snapshots/MINECRAFT_LIKE_SANDBOX_GAME_DESIGN_2026-12-22.md`를 참조한다. 이 문서는 구현 지시가 아니다.

- `WorldProfile` 또는 `GameMode`를 `default`와 `minecraft_like`로 분리.
- `minecraft_like` 전용 상태:
  - 블록/아이템/레시피 레지스트리
  - 슬롯형 인벤토리, 도구 등급, 내구도
  - `MineBlock`·`PlaceBlock`·`Craft`·`Smelt`·`Use` 행동
  - 13단계 마일스톤과 사망·리스폰·명령어 사용 감사
  - 결정론적 `MilestoneState`/상태 오라클
- 좌표는 우선 **논리 블록 1개 = 기존 셀 2×2(1 m)** 로 매핑해 기존 이동·충돌을 재사용한다.
  임의 높이 쌓기가 필요해지면 별도 희소 복셀 저장소를 추가한다.
- 렌더러는 기존 CPU raycaster에 블록 OBB/청크 primitive와 객체 ID를 추가한다.
  이 단계에서는 Bevy를 코어에 넣지 않는다.

### 5.2 2단계 — 기본 sim과 비트 단위로 분리

- `default` 프로파일의 월드 생성·렌더·궤적은 기존과 **bit-identical**이어야 한다.
- `stage5_ui`의 `traj_digests()` 비교와 렌더 결정론 테스트를 회귀 게이트로 유지한다.
- Minecraft 모드 코드는 `sandbox-world/src/minecraft/`처럼 모듈 경계를 두고,
  런타임·UI도 모드별 분기로 제한한다.
- 신규 API가 필요하면 `api.rs` 명령 목록, 개발 서버 shim, Tauri handler, mock backend를 함께 갱신한다.

### 5.3 3단계 — 외부 백엔드는 트레이트 경계 뒤에 선택적으로 연결

실제 Minecraft 호환성이 필요할 때만 `WorldBackend`를 새로 정의한다.

- `LocalSimBackend`: 현재 `sandbox-world` + `minecraft_like` 프로파일.
- `ValenceBackend`: MIT 서버 프레임워크를 쓰는 외부 프로세스. 게임 규칙·상태 오라클은 별도 구현.
- `AzaleaBotAdapter`: MIT 봇/클라이언트 라이브러리로 서버에 접속하는 에이전트 측 어댑터.
- `VoxelRenderBackend`: 필요 시 `bevy_voxel_world`를 쓰는 선택적 시각화. 코어 채점은 이 렌더러에 의존하지 않음.
- Horizon/Pumpkin은 엄격한 MIT/Apache 정책에서는 후보에서 제외.

실제 Minecraft 클라이언트·서버가 필요한 외부 정합 트랙은 사용자가 합법적으로 보유한 게임·데이터를 쓰는
**로컬 선택 기능**으로만 두고, 저장소에 게임 자산을 번들하지 않는다.

## 6. MC-01..12에 대한 의미

- MC-01..04(복셀 프레임 정준화·가독성·시점 정체성·프라이버시)는 `minecraft_like` 프로파일과 결정론적 렌더 ID로 착수 가능하다.
- MC-05..08(마일스톤 부분 신용·동결 구간·반복 동조·명령어/크리에이티브 우회 감사)은 게임 상태 오라클과 감사 이벤트를 추가하면 착수 가능하다.
- MC-09..12(Zero-Bleed·동조 격리·스킬 승격·세대 원장)는 기존 `premium-discount` 소유 테스트가 여전히 필요하다.
- 따라서 이번 조사로 **구현 경로와 라이선스 경로는 확보**했지만, 현재 실행 상태는 계속 `design_only` / `not_claimed`다.
- 자체 sim 결과는 어디까지나 **로컬 내부 벤치마크**이며 CUA-bench Game 공식 점수로 보고하지 않는다.

## 7. 최종 권고

1. **sim 전체 복제는 하지 않는다.**
2. **`louis-vision` sim 안에 격리된 `minecraft_like` 모드를 확장한다.** 이것이 가장 빠르고 라이선스·검증 리스크가 낮다.
3. **완전한 3D 복셀/바닐라 호환은 별도 백엔드로 분리**하고, MIT/Apache 후보만 검토한다.
4. **Horizon의 현재 LGPL-3.0 표기를 반영**하고, Pumpkin과 함께 엄격한 허용 목록에서 제외한다.
5. 외부 코드를 채택할 때는 고정 커밋, LICENSE/NOTICE, 전이 의존성, 자산·상표를 다시 검사한다.

## 8. 조사 출처

- 로컬 sim 설계: `louis-vision/apps/vision/docs/PLAN.md` §2.3, §4, §13.
- 로컬 sim 코드: `louis-vision/apps/vision/crates/sandbox-world/`, `sandbox-runtime/`, `apps/vision/ui/`.
- [Valence](https://github.com/valence-rs/valence) · [MIT LICENSE](https://raw.githubusercontent.com/valence-rs/valence/main/LICENSE.txt)
- [Azalea](https://github.com/azalea-rs/azalea) · [MIT LICENSE](https://raw.githubusercontent.com/azalea-rs/azalea/main/LICENSE.md)
- [Feather](https://github.com/feather-rs/feather) · [Apache-2.0 LICENSE](https://raw.githubusercontent.com/feather-rs/feather/main/LICENSE.md)
- [bevy_voxel_world](https://github.com/splashdust/bevy_voxel_world) · [MIT](https://raw.githubusercontent.com/splashdust/bevy_voxel_world/main/LICENCE-MIT) / [Apache-2.0](https://raw.githubusercontent.com/splashdust/bevy_voxel_world/main/LICENCE-APACHE)
- [Horizon](https://github.com/horizon-rust/horizon) · [현재 LGPL-3.0 LICENSE](https://raw.githubusercontent.com/horizon-rust/horizon/main/LICENSE)
- [Pumpkin](https://github.com/Pumpkin-MC/Pumpkin) · [GPL-3.0 LICENSE](https://raw.githubusercontent.com/Pumpkin-MC/Pumpkin/blob/master/LICENSE)
