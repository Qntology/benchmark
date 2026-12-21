# 벤치마크 테스트 시나리오 커버리지 재점검 (2026-12-21)

`scripts/check_task_coverage.py` 실행 결과와 공개 접근 범위를 기록한다.

## 결과 요약

| suite | catalog | 개수 | 확인 |
| :--- | :--- | ---: | :--- |
| Mind2Web 2 dev | `suites/mind2web2/task_catalog.json` | 10 | 전부 `task_description` 존재 |
| Online-Mind2Web v2 | `suites/online-mind2web/task_catalog.json` | 300 | id 300개 고유, instruction 전부 존재 |
| OSWorld v2.1 | `suites/osworld/task_catalog.json` | 108 | id 001..108, sha256·size 전부, offline 82 |
| OSWorld v1 legacy | `suites/osworld/legacy_examples_index.json` | 369 | id·app·instruction 인덱스 |
| Minecraft | `suites/minecraft/task_catalog.json` | 12 | MC-01..12 |
| OSWorld-local | `suites/osworld-local/scenarios.json` | 7 | **비공식** OSWL-01..07 |

명령:

```powershell
python scripts/check_task_coverage.py
```

출력 요지: `coverage check: OK (public catalogs)`.

## "전부 반영되었는가" — 아직 아닌 부분

### 1. OSWorld v2.1 (공식)

`suites/osworld/task_catalog.json`에는 **공개된 것만** 있다.

- 있음: 108개 task id, `task_001.py`..`task_108.py` 이름, sha256, size, offline 82 목록.
- 없음: task instruction, 초기 상태 setup, evaluator 코드.
- 위치: gated HF `xlangai/osworld_v2_tasks`
  (`source_revision 0a1aadad95aa79b00b3783e717d865089ab06e26`).
  공개 `xlang-ai/OSWorld-V2` repo에는 hash manifest와 ID 목록만 있다.
- 따라서 "OSWorld v2.1 108개 테스트 시나리오 전부 반영"은 아니다.
  task **목록·무결성 해시**는 전부 반영, **내용**은 gated.

### 2. Mind2Web 2 (공식)

- 있음: 공개 dev 10개의 `TASK_DESCRIPTION`, script sha256, example answer 존재 여부.
- 없음: dev eval script의 루브릭 상세(스크립트 본문은 upstream clone에 있음),
  비공개 120과제, 전체 130과제 task CSV.
- HF `osunlp/Mind2Web-2`는 gated(auto), 무인증 401.

### 3. Online-Mind2Web v2 (공식)

- 있음: 공개 `human_label.json`의 300개 `task_id` + `confirmed_task`.
- 없음: 전체 dataset의 사이트·URL·정답·궤적 등. HF `osunlp/Online-Mind2Web`은 gated.
- `task_id`·instruction 300개는 전부 반영.

### 4. OSWorld v1 legacy 369

- 있음: 공개 `evaluation_examples/examples/*/*.json`의
  id·app·snapshot·instruction·related_apps·evaluator_func 인덱스.
- 이 369개는 **v2.1 task class가 아니다**. 참고용 legacy로만 라벨링.

### 5. OSWorld-local

- `OSWL-01..07`은 `premium-discount` e2e를 시드로 만든 **비공식** 시나리오다.
  공식 OSWorld task가 아니다. `official:false`, `scoring_mode: internal_scenario`.

## 재현

```powershell
python scripts/build_task_catalogs.py   # 공개 소스에서 재생성
python scripts/check_task_coverage.py   # 수치·누락 재점검
```

`build_task_catalogs.py`는 다음을 읽는다.

- `C:\Users\HP\bench\OSWorld-V2` (공개 repo clone, 2026-12-21 `d1f4b375`)
- `C:\Users\HP\bench\Mind2Web-2` (공개 repo clone, `1fcbfda9`)
- Online-Mind2Web `human_label.json` (GitHub raw)
- `premium-discount/contracts/benchmark_mc_harness_v1.json`
