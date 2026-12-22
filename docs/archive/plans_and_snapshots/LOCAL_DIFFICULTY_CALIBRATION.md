---
doc_id: archive-local-difficulty-calibration
title: 로컬 난이도 보정 — 기존 벤치마크 테스트 과정 반영 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/DATASET_REVIEW_2026-12-22.md
authority: historical_snapshot
---

# 로컬 난이도 보정 — 기존 벤치마크 테스트 과정 반영 (2026-12-22)

> **2026-12-22 검수 후속**: 자동 복원 라벨 173개를 수동 검수한 결과 의미가
> 달라진 15개를 거부하고 reviewed 158개(easy 66/medium 80/hard 12)를
> 채택했다. reviewed replay는 평균 3.52pp/최대 6.01pp. 이 문서의 173개
> 수치는 **자동 보정 원본 스냅샷**이며, 실행에는
> `docs/DATASET_REVIEW_2026-12-22.md`의 reviewed subset을 사용한다.

> 목적: 로컬 테스트가 "명세가 존재한다"는 쉬운 체크로 100점이 되는 상태를 넘어,
> **각 벤치마크의 기존 테스트 과정이 가진 난이도 분포를 로컬에서도 유지**하게 한다.
>
> 경계: 여기서 계산하는 것은 **난이도 보정·캘리브레이션 지표**다.
> 우리 에이전트의 공식 리더보드 점수가 아니며 `official_leaderboard:false`,
> `official_score:null`, `local_agent_score:null`이다.

## 1. 공식 난이도 기준

| suite | 공식 기준 | 공식 분포/복잡도 | 로컬 반영 |
| :--- | :--- | :--- | :--- |
| Mind2Web 2 | rubric tree 복잡도 + 사람 수행 노력. long-horizon(평균 50+ actions) | leaf 34 · total nodes 50 · depth 4 평균. 사람 18분·8 websites·110 webpages 평균 | 공개 dev rubric을 구조 프로브해 같은 평균 복잡도의 4과제 subset 선택 |
| Online-Mind2Web | 사람 reference length `Ns`: easy ≤5, medium 6–10, hard ≥11 | easy 83 / medium 143 / hard 74 | 공개 action sequence에서 173과제 난이도 복원, 공식 83:143:74 가중 replay |
| OSWorld v2.1 | 사람 예상 시간: easy <30m, medium 30m–2h, hard >2h. 5개 time bin | easy 9 / medium 61 / hard 38. time bin 25/21/24/21/17. 500 step budget | per-task 사람 시간은 비공개이므로 108개 라벨을 만들지 않음. 집계 프로필 + 공개 showcase 9과제만 반영 |
| Minecraft | CUA-bench Game TASK: MINECRAFT 13-step milestone ladder | 13 milestones. Claude Opus 5.5 30.00% (3-way tie; 2026-12-22 정정) 참고 | 내부 MC-01..12는 design_only라 공식 난이도·점수 주장 없음. 로컬 minecraft_like sim baseline 13/13 (official:false) |

기계 판독 원본: `contracts/difficulty_profile_v1.json`.

## 2. Online-Mind2Web — 실제 난이도 분포를 로컬에 반영

### 2.1 reference length 복원

공개 `osunlp/Mind2Web` train 1,009 + test 1,341의 `confirmed_task`와
`action_reprs`를 사용해 Online-Mind2Web 300과제를 매칭했다.

- task text 정규화 후 best match score **0.80 이상**만 채택.
- 2025–2026 live update로 교체된 task ID는 reference가 달라질 수 있어 제외.
- 결과: **173/300 라벨** — easy 70 / medium 83 / hard 20.
  나머지 127은 gated reference·신규/rewrite·live update 때문에 `null`이다.
  0점이나 easy로 간주하지 않는다.
- 원본 매칭 근거: `suites/online-mind2web/reference_length_matches_v1.json`
- 로컬 catalog: `suites/online-mind2web/difficulty_catalog.json`

복원 난이도는 실제 사람 평가 성공률과 단조 감소한다:

| 복원 난이도 | 평균 human success |
| :--- | ---: |
| easy | 69.8% |
| medium | 36.4% |
| hard | 22.9% |

### 2.2 공식 분포 가중 replay

로컬 subset의 easy/medium/hard 개수(70/83/20)를 그대로 평균 내면 공식 분포와 다르다.
따라서 **tier별 성공률을 먼저 구한 뒤 공식 83/143/74로 가중**한다.

공개 `human_label.json`의 6개 baseline을 이 방식으로 다시 채점한 결과:

| agent | easy | medium | hard | 로컬 가중 | 공개 리더보드 가중 | 차이 |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Operator | 88.6 | 60.2 | 50.0 | 65.55 | 61.29 | +4.26pp |
| SeeAct | 62.9 | 30.1 | 10.0 | 34.21 | 30.67 | +3.55pp |
| Browser Use | 61.4 | 28.9 | 10.0 | 33.25 | 30.00 | +3.24pp |
| Claude Computer Use 3.5 | 58.6 | 20.5 | 15.0 | 29.67 | 29.01 | +0.66pp |
| Claude Computer Use 3.7 | 91.4 | 54.2 | 30.0 | 58.54 | 56.36 | +2.18pp |
| Agent-E | 57.1 | 26.5 | 5.0 | 29.68 | 28.02 | +1.65pp |

- 평균 절대 오차 **2.59pp**, 최대 **4.26pp**.
- 즉 300개 전체를 돌리지 않고도 173개 복원 subset이 공식 난이도 구성과
  baseline 순위·수준을 재현한다.
- 이 수치는 **공개 baseline의 replay**이지 우리 에이전트 점수가 아니다.

## 3. Mind2Web 2 — dev 평균이 아니라 full-test 복잡도에 맞춤

`eval_scripts/dev_set/*.py`의 `Evaluator`를 구조용 fake로 대체하고
synthetic complete extraction을 넣어 LLM 없이 rubric tree를 구성했다.
root 포함, upstream `get_summary()`와 같은 방식이다.

| 범위 | total nodes | leaf nodes | depth |
| :--- | ---: | ---: | ---: |
| 공개 dev 9개 정상 스크립트 평균 | 36.44 | 24.22 | 3.00 |
| **공식 130과제 평균** | **50** | **34** | **4** |
| **로컬 난이도 보정 subset 4 평균** | **52.25** | **33.50** | **3.75** |

선택된 로컬 subset:

- `ad_patent`
- `animation_movies`
- `llava_commit`
- `nyc_sport_event`

선택은 정상 스크립트의 3개 이상 조합을 전수 탐색해 공식 평균과의 상대 오차를
최소화한 결과다. 세 지표 모두 공식 평균의 ±10% 이내다.

예외:

- `buy_monitor`는 `for website_index in len(...)`에서 `TypeError`가 발생해
  구조 프로브가 실패했다. 정상 subset에서 제외하고 오류를 기록했다.
- 이 subset은 **복잡도 보정**이다. 답안·공식 LLM judge가 없으므로
  `local_agent_score:null`이며 실행 점수를 만들지 않는다.

원본: `suites/mind2web2/rubric_complexity.json`.

## 4. OSWorld v2.1 — 집계 난이도와 공개 showcase만 사용

- 사람 난이도 분포: easy 9 / medium 61 / hard 38 (논문 Figure 11 행 비율에서 복원).
- 5개 time bin: `[0,45)` 25, `[45,90)` 21, `[90,137)` 24,
  `[137,163)` 21, `[163,360]` 17 (Appendix G.2).
- per-task 사람 시간은 공개되지 않았으므로 **108개 라벨을 추정하지 않는다**.
- 공개 showcase 9과제 × 6모델의 step/score를 저장했다.
  논문의 illustrative agent-difficulty 기준으로 medium 5 / hard 4다.
- OSWorld-local 7개 시나리오는 여전히 비공식 내부 시나리오이며,
  공식 108과제의 장시간·다중 앱 난이도를 대체했다고 주장하지 않는다.

원본: `suites/osworld/difficulty_evidence.json`.

## 5. 실행

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONPATH = "src"

# 난이도 보정 리포트
python -m benchloop difficulty
python -m benchloop difficulty online-mind2web --json

# ledger에 기록
python -m benchloop difficulty --run

# catalog 재생성 (커밋된 공개 매칭 스냅샷 사용)
python scripts/build_difficulty_catalog.py

# (선택) 공개 Mind2Web 원본에서 reference 매칭 자체를 재생성 — 대용량 네트워크
uv run --with pyarrow --with rapidfuzz --with remotezip --with ijson `
  python scripts/build_reference_length_matches.py

# Mind2Web2 rubric 구조 프로브 재생성 (LLM 호출 없음)
uv run --project C:\Users\HP\bench\Mind2Web-2 python scripts/extract_mind2web2_rubric_complexity.py

# 테스트
python -m unittest discover -s tests -v
```

## 6. 산출물

- `contracts/difficulty_profile_v1.json` — 4개 suite 공식 난이도 기준·분포
- `suites/online-mind2web/reference_length_matches_v1.json` — 300과제 공개 참조 매칭 근거
- `suites/online-mind2web/difficulty_catalog.json` — 173개 로컬 난이도 라벨
- `suites/online-mind2web/baseline_outcomes.json` — 공개 human baseline 6종 replay 입력
- `suites/mind2web2/rubric_complexity.json` — dev rubric 구조 프로브
- `suites/osworld/difficulty_evidence.json` — 집계 human profile + showcase 9과제
- `src/benchloop/difficulty.py` — 분류·subset 선택·가중 replay·리포트
- `ledger/difficulty_calibration.jsonl` — 실행 기록
- `tests/test_difficulty.py` — 임계값·분포·캘리브레이션·비공식 경계 테스트

## 7. 하지 않는 것

- gated `reference_length` 300개를 받았다고 주장하지 않는다.
- 매칭되지 않은 127과제를 easy나 0점으로 채우지 않는다.
- OSWorld 108과제의 per-task 사람 시간을 추정해 공식 라벨처럼 쓰지 않는다.
- baseline replay·rubric 복잡도 일치를 우리 에이전트의 공식 점수로 부르지 않는다.
- 기존 `det-score` 100.0은 명세 체크포인트 충족률일 뿐 수행 난이도 점수가 아니다.
