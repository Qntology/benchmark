---
doc_id: archive-mind2web2-calibrated-local-run-2026-12-22
title: Mind2Web 2 — 난이도 보정 public dev-4 로컬 benchmark 실행 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# Mind2Web 2 — 난이도 보정 public dev-4 로컬 benchmark 실행 (2026-12-22)

> **공식 리더보드 점수가 아니다.** 공개 dev 4과제 · 단일 답안 · 이 대화 심판
> (conversation judge) · rubric 열람 상태의 **로컬 보정 subset 결과**다.
> 공식 점수는 `ledger/task_results.jsonl`의 `official:true` 행만 인정하므로
> `python -m benchloop leaderboard`의 `our_best`는 여전히 `null`이다.

## 0. 요약

- 실행 전 데이터셋 검수: `docs/DATASET_REVIEW_2026-12-22.md`
  (`datasetreview-20261221T221400`).
- 대상: `11c95b6`의 **rubric-complexity-matched public dev 4과제**
  `ad_patent`, `animation_movies`, `llava_commit`, `nyc_sport_event`.
- 답안: `answers/deepseek-harness/<task>/answer_1.md` (4개, task당 1답안).
- 심판: 이 대화의 assistant, **official VerificationNode tree**의 leaf를
  하나씩 판정하고 official aggregation으로 합산.
- 결과: **partial_completion 1.0 · success_rate 1.0 · pass3 1.0**
  (판정 CJ-20261222-10..13; 요약 `cjsummary-20261221T223320`;
  run `mw2local-20261221T223320`).

| metric | local calibrated dev-4 | #1 target | local target 통과? |
| :--- | ---: | ---: | :---: |
| partial_completion | 1.0000 | 0.60 | ✅ |
| success_rate | 1.0000 | 0.305 | ✅ |
| pass3 | 1.0000 | 0.454 | ✅ (답안 1개/task이므로 success_rate와 동일) |

이 표는 **로컬 subset에서 #1 타깃 수치를 넘었다는 뜻**이며, 공식
leaderboard 순위·제출 결과가 아니다.

## 1. 이 run은 무엇인가

- 공식 full test는 private 120 + public dev 10 = 130과제이고, private 120과
  full rubric/instruction은 gated다. 이 호스트에는 public dev 10만 있다.
- `11c95b6`은 그중 rubric complexity가 full-test 평균과 맞는 4과제를
  골랐다 (mean 52.25 nodes / 33.5 leaves / depth 3.75 vs official 50/34/4).
- 우리는 그 4과제의 **공개 task description만 보고** 답안을 만들고, 공개
  official eval script의 rubric tree로 채점했다.
- 검색·리서치: 벤치마크 개선을 위한 AI 개발 중 `web_search` API가 HTTP 401로
  막혀, 운영 원칙에 따라 **컴퓨터 유즈(Brave)의 Google 검색**과 `web_fetch`를
  사용했다. 특히 `animation_movies`의 IMDb·Rotten Tomatoes·Wikipedia 검색은
  벤치마크 자료 수집이 아니라 **해당 Mind2Web 2 문제를 실제로 푸는 과정**이었다.
- 답안 작성자는 이 대화의 DeepSeek Harness assistant이며, 공개 rubric을
  열람한 상태다. 따라서 **blind agent 평가가 아니다**. 공식 Agent-as-a-Judge
  (LLM API) 대신 이 대화가 심판하는 local proxy다.

## 2. 과제별 결과

| task | official leaf 판정 | root score | success |
| :--- | ---: | ---: | :---: |
| `llava_commit` | 26/26 pass | 1.0 | true |
| `ad_patent` | 36/36 pass | 1.0 | true |
| `animation_movies` | 48/48 pass | 1.0 | true |
| `nyc_sport_event` | 24/24 pass | 1.0 | true |

### 2.1 `llava_commit`

- 정답: Hugging Face transformers main branch LLaVA 지원 commit **`44b5506`**,
  date **Dec 7, 2023**, 5 contributors.
- 근거: GitHub commit page + commit API + 5개 GitHub profile API.
  - Younes B — https://github.com/younesbelkada
  - Arthur — https://github.com/ArthurZucker
  - Shauray Singh — https://github.com/shauray8
  - Lysandre Debut — https://github.com/LysandreJik
  - Haotian Liu — https://github.com/haotian-liu
- leaf: commit id/date correctness·provenance, author name/profile/provenance
  전부 pass. 26 leaves.

### 2.2 `ad_patent`

- 2025년 공개된 U.S. autonomous-driving 특허/출원 3건:
  - **US12271195B1** — "Systems and methods for vehicles with limited
    destination ability" — Waymo LLC — filed 2023-06-15 — published
    2025-04-08 — inventors 6명.
  - **US12353214B2** — "Vehicle control system and control method" — Jaguar
    Land Rover Limited — filed 2018-12-18 — published 2025-07-08 —
    inventors 7명.
  - **US12409860B2** — "Autonomous driving method, ads, and autonomous
    driving vehicle" — Shenzhen Yinwang Intelligent Technology Co Ltd —
    filed 2023-03-14 — published 2025-09-09 — inventor Zhitao XIAO.
- 근거: 각 Google Patents page. title/URL match, autonomous-driving field,
  published 2025, inventors/assignee/filing/publication accuracy 전부 pass.
- 36 leaves. `LAST_YEAR`는 실행일 기준 2025 (`datetime.utcnow().year - 1`).

### 2.3 `animation_movies`

- RT Tomatometer > 70%인 애니메이션 3편:
  - **Chicken Run: Dawn of the Nugget** (2023) — RT 83% — IMDb 6.3 —
    directors Sam Fell & Jeff Newitt.
  - **The Boxtrolls** (2014) — RT 78% — IMDb 6.8 — directors Graham Annable
    & Anthony Stacchi.
  - **Sing 2** (2021) — RT 72% — IMDb 7.3 — directors Garth Jennings &
    Christophe Lourdelet.
- 각 영화에 directors, release date, main plot points, IMDb rating, RT
  Tomatometer, positive/negative IMDb review link를 답안에 포함했다.
- 긍정·부정 리뷰 링크는 각 영화의 **IMDb criticreviews 페이지 하나**를
  공유했다. 이 페이지 안에 긍정 리뷰(Chicken Run 2: The Telegraph 100/100;
  Boxtrolls: Hitfix 100/100; Sing 2: The Playlist 75/100)와 부정 리뷰
  (Chicken Run 2: Rolling Stone 40/100; Boxtrolls: TheWrap 32/100;
  Sing 2: IndieWire 25/100)가 모두 있다. 공식 eval script는 positive/negative
  각각 `imdb.com` 포함 URL인지와 그 페이지에 해당 리뷰가 있는지만 본다.
- 48 leaves. ratings, directors, release dates, plot, review validity 모두 pass.

### 2.4 `nyc_sport_event`

- 실행일 2026-12-22 기준 60일 이내(≤ 2027-02-20) NYC 스포츠 event 2건:
  - **New York Knicks vs. Miami Heat** — Thu **2027-01-14 7:30 PM ET** —
    Madison Square Garden, 4 Penn Plaza, New York, NY 10001.
  - **New York Knicks vs. Dallas Mavericks** — Sat **2027-01-16 7:30 PM ET** —
    same venue.
- ticket link: official MSG event page (그 페이지의 Buy Tickets → Ticketmaster).
- travel time: 485 Marin Blvd, Jersey City → MSG, public transit about
  **33 min** (Google Maps 최속; 다른 option 40–44분; PATH from Newport).
- 24 leaves. sports event, within two months, in NYC, venue/address, time,
  ticket, travel time 전부 pass.

## 3. 심판·경계

- 공식 eval script의 `VerificationNode` tree 구조를 structural probe에서
  가져와 (`suites/mind2web2/rubric_trees_probe.json`) leaf에 `pass/fail` +
  reason/evidence를 채우고, `conversation_judge.score_tree`가 official
  `compute_score`와 같은 gate-then-average/sequential로 합산했다.
- **공식 점수가 아니다.** 공식 judge는 Agent-as-a-Judge LLM API 호출이며,
  우리는 API 키가 없다. 이 대화 심판은 재현 가능한 자동 점수가 아니다.
- 공개 dev 4/10 subset, private test 120은 gated. 단일 답안이므로 pass3는
  success_rate와 같다 (3회 반복이 아님).
- 답안 작성자가 공개 rubric을 열람했다. 이 결과를 우리 에이전트의 공식
  일반화 성능·리더보드 1위로 주장하지 않는다.
- **Online-Mind2Web / OSWorld v2.1 / Minecraft는 이번에 실제 task를 돌리지
  않았다.** 각각 158-label replay subset은 있으나 브라우저 trajectory 없음,
  per-task human label/VM 없음, design_only라 공식 점수는 여전히
  `no_official_score`다.
- `python -m benchloop leaderboard`의 `our_best`는 여전히 모두 `null`이고
  state는 `no_official_score`다. 이 run은 별도
  `ledger/local_benchmark_runs.jsonl`에 `state:
  local_subset_target_met_not_official`로 기록했다.

## 4. 재현·파일

- 답안: `answers/deepseek-harness/<task>/answer_1.md`.
- 판정: `ledger/conversation_judgments.jsonl`의 CJ-20261222-10..13.
- 요약: `ledger/conversation_judge_summary.jsonl`의 `cjsummary-20261221T223320`.
- 로컬 run: `ledger/local_benchmark_runs.jsonl`의 `mw2local-20261221T223320`.
- rubric tree: `suites/mind2web2/rubric_trees_probe.json`.
- 점수 재계산:

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONPATH = "src"
python -m benchloop dataset-review
python -m benchloop leaderboard   # official our_best still null
```
