---
doc_id: dataset-review-2026-12-22
title: 데이터셋 검수 — 난이도 보정 로컬 벤치마크 (2026-12-22)
doc_type: policy
status: active
authority: normative
contracts_bound: []
rust_crates_bound: []
---
# 데이터셋 검수 — 난이도 보정 로컬 벤치마크 (2026-12-22)

> 실행 전 검수. `11c95b6`의 난이도 보정 자료를 그대로 신뢰하지 않고,
> 공식 난이도 정의·원본 공개 자료와 대조해 로컬 benchmark에 쓸 수 있는
> slice를 확정했다. **여기의 모든 값은 로컬 난이도 보정 근거이며 공식 점수가 아니다**
> (`official_leaderboard: false`, `official_score: null`).

## 0. 결과 한눈에

| suite | 검수 결과 | 로컬 benchmark slice | 판정 |
| :--- | :--- | ---: | :--- |
| Mind2Web 2 | 공개 dev rubric 복잡도 일치 subset 4과제, 검사 7/7 통과 | 4 | 로컬 실행 가능 (복잡도 보정 subset) |
| Online-Mind2Web | 173개 복원 라벨 수동 검수 → **15개 오매칭 제외, 158개 채택** | 158 (replay) | 로컬 replay subset; 실제 브라우저 trajectory는 아직 없음 |
| OSWorld v2.1 | 집계 human 분포·공개 showcase 9만 있고 per-task 라벨 0 | 0 | task-level 로컬 slice 없음 |
| Minecraft | 내부 MC-01..12는 design_only, 공식 task set 아님 | 0 | 실행 불가 (참고용) |

- 실행: `python -m benchloop dataset-review --run`
  (`datasetreview-20261221T221400`).
- 레코드: `ledger/dataset_reviews.jsonl`.
- 수동 검수 원본: `suites/online-mind2web/label_audit_v1.json`.
- 기준: `contracts/difficulty_profile_v1.json` (`11c95b6`).

## 1. 왜 검수했나

`11c95b6`은 자동 매칭으로 로컬 난이도를 보정했다. 그런데 Online-Mind2Web의
reference-length 라벨은 공개 Mind2Web task text와의 rapidfuzz 유사도 ≥ 0.80
으로 복원됐다. **0.80 문턱은 "같은 과제"를 보장하지 않는다.** 실제로
국가(Italy→United States), 램 용량(12GB→16GB), 예약 시간(2주→내일),
위치(Jackson→New York), 가격·연식(2013/$4000→2011/$30000)이 바뀐 쌍이
포함돼 있었다. 이런 라벨로 replay하면 난이도 분포가 아니라 오염된
표본을 측정하게 된다.

그래서 benchmark를 돌리기 전에:

1. 복원 라벨 173개를 공개 원문 task와 전수 대조했다.
2. 의미가 달라진 라벨 15개를 **거부**하고 reviewed subset을 158개로 줄였다.
3. Mind2Web 2 subset·OSWorld·Minecraft의 경계도 함께 재확인했다.

## 2. Mind2Web 2 — rubric complexity-matched dev-4

공식 논문 Table 2(a): full 130과제 평균 **total nodes 50 · leaf nodes 34 · depth 4**.

| selected task | total nodes | leaf nodes | depth |
| :--- | ---: | ---: | ---: |
| `ad_patent` | 58 | 36 | 4 |
| `animation_movies` | 76 | 48 | 4 |
| `llava_commit` | 36 | 26 | 3 |
| `nyc_sport_event` | 39 | 24 | 4 |
| **subset mean** | **52.25** | **33.5** | **3.75** |
| **공식 full mean** | **50** | **34** | **4** |
| 상대오차 | +4.50% | −1.47% | −6.25% |

검수 통과 (7/7):

- 선택 task 4개는 모두 public dev catalog에 있고, rubric probe `status=ok` +
  eval-script sha256 일치.
- 세 지표 모두 공식 평균의 ±10% 이내.
- subset 선택 알고리즘을 다시 돌려도 같은 4개가 선택됨.
- public dev 10개 중 정상 probe 9개. `buy_monitor`의 `TypeError: 'int' object
  is not iterable`는 기록된 예외.
- 실제 `C:\Users\HP\bench\Mind2Web-2`의 eval script 4개 sha256도 일치.

주의:

- public dev 4/10만 사용. **private test 120은 gated**라 대표성 없음.
- rubric node/leaf/depth만 맞춘 **구조 복잡도 proxy**다. 논문의 사람 수행
  노력(평균 18분·8 websites·110 webpages)은 측정하지 못했다.
- `ad_patent.py`의 `LAST_YEAR = datetime.utcnow().year - 1`은 실행 시점
  기준으로 **2025**다. `nyc_sport_event.py`의 event window도 실행 시점부터
  60일이다. time-sensitive task이므로 실행일을 기록해야 한다.
- 정적 probe는 synthetic complete extraction 기반이다.

## 3. Online-Mind2Web — 자동 라벨 173 → 검수 후 158

기본 검사 (9/9 통과):

- task 300개, id/instruction 각각 300개 unique.
- labeled 173 / unlabeled 127. unlabeled 사유: 공개 match 없음 78,
  live update로 task 변경 49. **unlabeled를 easy나 0점으로 세지 않는다.**
- labeled는 모두 reference_length ≥1, official threshold
  (≤5 easy / 6–10 medium / ≥11 hard)와 일치, match_score ≥0.80,
  live-updated task 아님, source annotation 173개 모두 distinct.
- 6개 공개 baseline agent의 per-task outcome이 모든 labeled task에 존재.
- 공개 baseline replay: tier 70/83/20, official weight 83/143/74,
  mean abs delta **2.59pp**, max **4.26pp** (수정 전 catalog).

### 3.1 수동 semantic audit — 15개 거부

173개 중 120개는 정규화 후 원문 task와 동일했다. 토큰 차이가 있던 53개를
전부 검토해 38개는 오타·동의어·사이트명 추가 같은 경미한 차이로 채택,
15개는 **제약·개체·수량·시간창·정렬기준이 달라진 것**으로 판단해 거부했다.

| task_id | tier | ref_len | score | 거부 사유 |
| :--- | :--- | ---: | ---: | :--- |
| `d1970c16271496cbbe166ecbecc0a1d8` | hard | 13 | 0.8382 | origin country changed (Italy -> United States); adds age and location constraints |
| `005be9dd91c95669d6ddde9ae667125c` | easy | 3 | 0.8462 | context changed (flight Japan->Iran -> Qatar Airways economy class) |
| `28e7574e7bd6d14f36d2988a5ef2bd23` | hard | 12 | 0.8664 | occupation and industry changed (chef and head cook / hotel and food -> chef / accommodation and food services) |
| `905cb53061c33aa2d77e485fe1fca516` | hard | 11 | 0.8667 | insurance filter changed (Medicare -> Blue Medicare Advantage) |
| `26a0e5c21c145dd8448aa92f35bec5ea` | easy | 3 | 0.8673 | location constraint added (Columbus, OH) |
| `8244409b2c82043f966cad05f9afe132` | hard | 13 | 0.88 | location changed (Jackson, Michigan -> New York, NY) |
| `871e7771cecb989972f138ecc373107b` | easy | 3 | 0.898 | requested attribute changed (hours of sun -> weather) |
| `43a1ca251f11c6b0bdd0379766cc49e6` | medium | 8 | 0.8989 | appointment window changed (within 2 weeks -> tomorrow) |
| `7fff82864f21ddeccf4104a220892824` | medium | 10 | 0.9133 | ranking criterion changed (best reviewed -> lowest) |
| `84ef883a37af638c3bcf7561f28ce80a` | hard | 12 | 0.9249 | interior colour changed (red -> black) |
| `cad62d2be0c53f08a416457486b3db23` | easy | 5 | 0.9333 | animal filter changed (pets -> dogs) |
| `8ae510355d978424f490798f900bfa2c` | medium | 9 | 0.9402 | city changed (Chicago -> Melbourne) |
| `987bad7c6d4726d64232a8a1c3386888` | hard | 11 | 0.9548 | model year and max price changed (2013/$4000 -> 2011/$30000) |
| `a5c87cc1c94a090c9a8dc2c8b6a125d0` | hard | 15 | 0.963 | time window changed (last 24 hours -> past hour) |
| `4464a8421f8bc8786524a499258dfad3` | hard | 12 | 0.9717 | RAM changed (12GB -> 16GB) |

- 거부 후 reviewed distribution: **easy 66 / medium 80 / hard 12 = 158**.
- reviewed subset의 official-distribution-weighted replay:
  - mean abs delta **3.52pp**, max **6.01pp**.
  - (수정 전 173개: 2.59pp / 4.26pp. 나빠진 것은 오염 라벨을 제거한 비용이다.)
- **한계**: 158개만 공개 source로 라벨이 복원됐고, 127개는 unknown이다.
  official weight 83/143/74로 가중하지만 표본 tier별 수가 작다(특히 hard 12).
  이 값은 공개 baseline replay이며 우리 에이전트 점수가 아니다.

## 4. OSWorld v2.1 · Minecraft 경계

- OSWorld v2.1: human difficulty distribution 9/61/38 합 108, time bins 5개
  합 108, step budget 500, avg scoring checkpoints 27.25, showcase 9과제×6회.
  **per-task human difficulty label은 0개**이므로 108개 라벨을 만들지 않는다.
  task-level 로컬 slice 없음. OSWorld-local은 unofficial internal scenario.
- Minecraft: CUA-bench Game 13-step ladder가 참고 기준일 뿐 우리 MC-01..12는
  `design_only` / `not_claimed`이며 공식 task set이 아니다. 로컬 slice 0.

## 5. 재현

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONPATH = "src"
python -m benchloop dataset-review
python -m benchloop dataset-review --json
python -m benchloop dataset-review --run
python -m unittest discover -s tests -p "test_dataset_review.py" -v
```

## 6. 산출물

- `src/benchloop/dataset_review.py` — 검수 로직.
- `suites/online-mind2web/label_audit_v1.json` — 수동 semantic audit overlay.
- `ledger/dataset_reviews.jsonl` — 검수 실행 레코드.
- `tests/test_dataset_review.py` — 검수 회귀 테스트.
- `suites/mind2web2/rubric_trees_probe.json` — 공식 dev rubric 9과제의
  probe tree skeleton (conversation judge 입력).
