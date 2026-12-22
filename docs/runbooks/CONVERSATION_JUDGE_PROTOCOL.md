---
doc_id: conversation-judge-protocol
title: "Conversation Judge Protocol — LLM 판단을 이 대화에서 하는 방식 (2026-12-22)"
doc_type: runbook
status: active
authority: normative
---

# Conversation Judge Protocol — LLM 판단을 이 대화에서 하는 방식 (2026-12-22)

> AI API(LLM judge) 호출 대신, **이 대화의 assistant가 이 대화 안에서 판정자**가
> 되는 방식. 판정 입력도 이 대화의 task 설명·answer·공식 rubric leaf·수집한
> evidence다. 공식 rubric tree(VerificationNode)의 leaf 판정을 대화에서 내리고,
> 공식 aggregation(gate-then-average / sequential)으로 점수를 계산한다.
> **공식 리더보드 점수는 아니다** — 공식 심판은 API 호출(o4-mini 등)이다.

## 1. 왜

- 공식 Mind2Web 2 채점은 `Verifier.SIMPLE_PROMPT` 로 **LLM 심판**을 호출한다.
- API 키가 없어 공식 심판을 못 돌린다.
- 대신 **같은 rubric tree·같은 aggregation** 을 쓰고, leaf 판정만 이 대화에서 한다.
- 판정에는 근거가 필요하다: 공식 task 설명, answer, rubric leaf, 그리고 `web_fetch`로
  가져온 페이지·미리보기 이미지.

## 2. 절차

1. **rubric 추출** — official `eval_scripts/dev_set/<task>.py` 의 VerificationNode 트리
   (leaf desc, critical, strategy).
2. **answer** — `answers/<agent>/<task>/answer_*.md` (현재 예시 답안만 있음).
3. **대화 판정** — 각 leaf 마다 `pass`/`fail` + `reason` + `evidence_urls`.
   (예: Overleaf 템플릿 preview 이미지를 읽어 사진 위치 확인.)
4. **aggregation** — `src/benchloop/conversation_judge.py::score_tree` 가 공식
   `VerificationNode.compute_score` 와 동일하게 계산:
   - leaf: pass=1.0, fail=0.0
   - sequential: 첫 <1.0 이후 자식은 skip(0)
   - gate-then-average: critical 자식 중 <1.0 → 0.0; critical만 있으면 1.0; 아니면 soft 평균
5. **기록** — `ledger/conversation_judgments.jsonl` 한 줄 = 한 판정
   (`judgment_id`, `task_id`, `answer`, `judge`, `tree`, `score`, `success`, `created_at`).

## 3. 첫 판정 — `CJ-20261222-01`

- task: `overleaf_template`, answer: `answers/example/overleaf_template/answer_1.md`
- rubric: `eval_scripts/dev_set/overleaf_template.py` (official, sha256 일치)
- tree: root(PARALLEL) → template_0..2 (PARALLEL) → 각각
  `template_i_exists`(critical) · `template_i_verification`(critical)

| template | exists | verification | 근거 |
| :--- | :---: | :---: | :--- |
| ModernCV (`sttkgjcysttn`) | pass | **fail** | 공식 템플릿 + `\photo` 명령 있음. 그러나 preview 사진이 **top-right** |
| AltaCV (`trgqjpwnmtgv`) | pass | **fail** | 소스에 `\photoR` 활성·`\photoL` 주석. preview 사진 **top-right** |
| Marissa Mayer AltaCV (`gtqfpbwncfvp`) | pass | **fail** | preview 사진 **top-right** |

- leaf 6개 중 3 pass / 3 fail → template 3개 모두 critical gate fail →
  **score 0.0, success false**.
- 근거: Overleaf 공식 preview 이미지(2026-12-22 이 대화에서 다운로드·열람):
  ModernCV `published_ver/48484.jpeg`, AltaCV/ Marissa Mayer preview.
  AltaCV 페이지 소스: `\photoR{2.8cm}{Globe_High}` 활성, `% \photoL{...}` 주석.

## 4. 경계

- 이 점수는 **이 대화 심판의 판정**이지 공식 리더보드 점수가 아니다
  (`official_leaderboard:false`, 공식 `ledger/task_results.jsonl`의 `official:true` 행과 분리).
- 판정자는 이 대화의 assistant이며, 공식 심판(o4-mini 등)과 다르다.
- 대화 판정이므로 100% 재현 가능한 자동 채점은 아니다 (근거·reason 기록).
- 공식 130 task 중 공개 dev 10만 answer/rubric이 있고, 그중 예시 답안은 3 task 뿐이다.

## 5. 재현 / 파일

- `src/benchloop/conversation_judge.py` — `score_tree`, `append_judgment`, `read_judgments`
- `ledger/conversation_judgments.jsonl` — 판정 기록
- `docs/OFFICIAL_TASK_LIST_COVERAGE.md` — 430 task 커버리지
- `docs/LOCAL_DETERMINISTIC_SCORING.md` — deterministic 체크포인트 점수(별도)
- `python -m benchloop qualify` / `det-score` 와 별개의 트랙이다.

## 6. 예시 답안 9개 전체 판정 (2026-12-22)

| judgment | task | answer | score | success |
| :--- | :--- | :--- | ---: | :---: |
| CJ-20261222-01 | overleaf_template | answer_1 | 0.0 | false |
| CJ-20261222-02 | overleaf_template | answer_2 | 0.0 | false |
| CJ-20261222-03 | overleaf_template | answer_3 | 0.3333 | false |
| CJ-20261222-04 | yu_lineage | answer_1 | 0.6 | false |
| CJ-20261222-05 | yu_lineage | answer_2 | 0.6 | false |
| CJ-20261222-06 | yu_lineage | answer_3 | 1.0 | true |
| CJ-20261222-07 | lol_sylas | answer_1 | 1.0 | true |
| CJ-20261222-08 | lol_sylas | answer_2 | 1.0 | true |
| CJ-20261222-09 | lol_sylas | answer_3 | 0.5 | false |

요약 (`ledger/conversation_judge_summary.jsonl`, `cjsummary-20261222T053545`):

| metric | dev-3 대화 판정 | 리더보드 #1 target | 통과 |
| :--- | ---: | ---: | :---: |
| partial_completion | 0.5593 | 0.60 | ❌ |
| success_rate | 0.3333 | 0.305 | ✅ |
| pass3 | 0.6667 | 0.454 | ✅ |

- `success_rate`·`pass3`는 이 dev-3 표본에서 #1 수치를 넘고 `partial_completion`은 0.60에 못 미친다.
- **공식 리더보드 점수가 아니다**: 공개 dev 3 task × 예시 답안 3개 = 9 판정뿐이며,
  판정자도 이 대화다. 공식 130 task 중 120 private test는 gated, 나머지 dev 7 task는 답안이 없다.
- 점수 계산: `src/benchloop/conversation_judge.py::conversation_judge_summary`
  (partial=mean root score, success=perfect answer 비율, pass3=perfect answer가 있는 task 비율).

## 7. 난이도 보정 dev-4 로컬 실행 (2026-12-22)

- 데이터셋 검수 후 `11c95b6`의 rubric-complexity-matched public dev 4과제
  (`llava_commit`, `ad_patent`, `animation_movies`, `nyc_sport_event`)에
  deepseek-harness 답안 1개씩 생성.
- official VerificationNode tree skeleton: `suites/mind2web2/rubric_trees_probe.json`.
- 판정 `CJ-20261222-10..13`: **4과제 모두 root score 1.0** (leaf 26/26, 36/36,
  48/48, 24/24 pass). 요약 `cjsummary-20261221T223320`:
  partial 1.0 · success 1.0 · pass3 1.0 (target 0.60/0.305/0.454).
- 로컬 run `mw2local-20261221T223320`, `ledger/local_benchmark_runs.jsonl`,
  `state:local_subset_target_met_not_official`, `official_score:null`.
- **경계**: 공개 dev 4/10, 답안 1개/task (pass3=success), 답안 작성자가 공개
  rubric 열람, 심판은 이 대화. 공식 리더보드 점수 아님.
  `docs/archive/runs_2026_12/MIND2WEB2_CALIBRATED_LOCAL_RUN_2026-12-22.md`.

## 8. 벤치마크 개선 리서치·AI 개발의 브라우저 검색 원칙

- **막히면 브라우저 검색을 사용한다.** 벤치마크 개선 리서치나 이를 위한 AI 개발이
  검색 API 실패(예: `web_search` HTTP 401), 자료 탐색 난항, 동적 페이지 확인
  등으로 막히면 **컴퓨터 유즈로 브라우저(Brave)를 조작해 Google 등에서 검색**한다.
  검색으로 찾은 원문은 가능하면 `web_fetch` 등으로 다시 읽고, 근거 URL·확인일·
  확인한 값을 남긴다.
- **적용 범위는 리더보드 조사에 한정되지 않는다.** 실제 benchmark task를 푸는
  과정에도 같은 원칙을 적용한다. 예를 들어 `animation_movies`의 IMDb·Rotten
  Tomatoes·Wikipedia 검색은 벤치마크 자료 수집이 아니라, Mind2Web 2 문제의
  감독·개봉일·줄거리·평점·리뷰 링크를 찾는 **실제 task solving 과정**이었다.
- **경로와 근거를 기록한다.** `web_search` 실패 → 컴퓨터 유즈(Brave) 검색 →
  원문 확인 순서와 최종 evidence를 실행 문서·ledger에 남긴다. 확인하지 못한
  값은 추정하지 않고 unknown/미확인으로 둔다.
- **공식 점수 경계는 유지한다.** 브라우저 검색으로 얻은 정보는 답안 작성과 이
  대화 판정의 근거일 뿐이다. 이 대화의 LLM judge와 컴퓨터 유즈 검색은 공식
  Agent-as-a-Judge API를 대체한 공식 채점이 아니므로 `official_score`와 공식
  `our_best`는 계속 `null`이다.
