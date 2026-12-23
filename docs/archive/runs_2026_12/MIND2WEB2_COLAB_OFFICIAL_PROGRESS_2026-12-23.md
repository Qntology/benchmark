---
doc_id: archive-mind2web2-colab-official-progress-2026-12-23
title: Mind2Web 2 — Colab CLI T4 공식 트랙 진행 (2026-12-23) — audit/manifest 통과, 1 task scorer smoke
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/STATUS_AND_WIP.md
authority: historical_snapshot
---

# Mind2Web 2 — Colab CLI T4 공식 트랙 진행 (2026-12-23)

> **공식 점수 아님.** `official:false`, `official_score:null`. 공식 scorer가 한 task에 대해
> 실행됐지만 full-run `finalize_mind2web2_official_run`은 하지 않았다. 이 문서는
> `.env` 키 투입 후의 진행 기록이다.

## 0. 요약

- 사용자가 `.env`에 `HF_TOKEN`·coralbricks 키/URL/model을 채웠다.
- HF gated dataset 접근 허용 → `test_set.csv` 120 rows, eval scripts 130개,
  official task manifest(120 task, 7 shards) 준비.
- overlay patch로 AST audit 통과: `audit_passed:true`, `official_loop_r_blocked:false`,
  `unresolved_gaps:0`.
- judge model = `deepseek-v4.1-flash-value` (coralbricks OpenAI-compatible endpoint).
  coralbricks는 `gpt-6-luna`를 제공하지 않는다.
- gate는 `passed:false` — 오류는 **missing 357 answers** 하나뿐이다
  (120 task × 3 = 360개 중 boston_celtics 3개만 존재).
- official scorer smoke: `boston_celtics` 3 answers → **avg_score 1.0,
  success_rate 1.0, pass_at_3 1.0**.
- run_id `colab-mw2-t4-20261223T010644`, agent_name `opencode-deepseek-v41`.

## 1. HF gated dataset 접근

- HF token identity: `flankton`. 브라우저에서 `osunlp/Mind2Web-2` 페이지의
  "Agree and access repository"를 눌러 gated 약관 동의 → "You have been granted access".
- 이후 `test_set.csv` 다운로드 200. 120 rows, unique 120.
- `evaluation_scripts/2025_10_23/*.py` 130개 다운로드(dev 10 + test 120).
  test task id 120개 전부 스크립트 존재.
- `prepare_official_task_manifest(source, run_dir, coverage='private_120')` →
  `task_ids.json`, `shard_plan.json` (7 shards), `task_count=120`.
- gated dataset 파일은 `/content/work/mind2web2_gated/`에만 두고 repo에는 넣지 않았다.

## 2. Audit overlay

- patch: `contracts/overlays/mind2web2_eval_guard_2026-12-23.patch`
  (sha256 `4dceb787fc679c61419e50d4d348cecf34e358bff4cfc63158b5379b92c0e8aa`)
- dev eval script 10개:
  - `"o4-mini"` 11곳 → `os.environ.get("MIND2WEB2_JUDGE_MODEL", "deepseek-v4.1-flash-value")`
  - `datetime.utcnow()` / `datetime.now()` 2곳 → `MIND2WEB2_EVAL_DATE` 기반 고정
  - `buy_monitor.py` for-in-len 1곳 → `range(len(...))`
- 함께 패치한 module: `mind2web2/eval_runner.py` (model="o4-mini" → env),
  `evaluator.py`, `eval_toolkit.py`.
- `bootstrap(execute=True, judge_model="deepseek-v4.1-flash-value", patches=[patch],
  apply_builtin_overlays=False)` → `audit_passed:true`, `official_loop_r_blocked:false`,
  `unresolved_gaps:0`, upstream checkout unchanged.
- gated test eval script 130개도 scoring copy에서 같은 model/date 변환(+ date call
  17건 추가) 적용 → AST audit findings 0.
- Colab 환경 호환: `patchright install-deps chromium` 후, X server가 없어
  `headless=False`가 실패 → scoring copy `eval_toolkit.py`의 `headless=False` 2곳을
  `headless=True`로 변경. 이는 `/content/work/Mind2Web-2-scoring`에만 적용했고
  gate가 검증하는 pinned checkout은 그대로다.

## 3. Gate 상태

- manifest 준비 직후: `passed:false`, 오류는 missing 360 answers 하나.
- boston_celtics 3 answers 업로드 후: `passed:false`, 오류는 **missing 357 answers**.
- 나머지 체크 통과: audit_passed true, env_present(OPENAI_API_KEY) true,
  judge_model `deepseek-v4.1-flash-value`, eval_reference_date `2026-12-21`,
  upstream pin 일치, benchmark clean 등.
- `official_score:null` (full-run finalize 전).

## 4. Official scorer smoke — boston_celtics

- `subagent_opencode` (name `mw2-boston-celtics`)가 web research 후 3 answers 생성.
- `run_scorer_shard(execute=True, task_ids=['boston_celtics'], ...)` → gate passed,
  `executed:true`, task status `scored`.
- 결과: **num_runs 3, avg_score 1.0, success_rate 1.0, pass_at_3 1.0**
  (answer_1/2/3 모두 1.0).
- 첫 시도는 Chrome shared library(`libatk-1.0.so.0`) 부재로 page fetch가 실패해
  0.0이었고, `patchright install-deps chromium` + scoring copy headless=True 후
  재채점에서 1.0이 됐다.
- 이건 **single-task official-scorer smoke**이지 full-run official score가 아니다.

## 5. subagent_opencode 사용

- `t4-log-audit`: T4 evidence/log를 읽고 상태를 요약(읽기 전용).
- `mw2-boston-celtics`: gated task 하나의 3 answers를 web research로 생성.
- (다음 단계에서 나머지 task/다른 suite 로그 읽기에도 사용)

## 6. 남은 일

1. 119 task × 3 = **357 answers** 생성 (answer_1..3.md).
2. 전체 답안에 대한 공식 scorer 실행 → `summary.json` 확인.
3. `finalize_mind2web2_official_run(execute=True)` 로 official_score 기록(그 전까지 null).
4. judge model이 `deepseek-v4.1-flash-value`라는 점은 repo 권장 `gpt-6-luna`와 다르다
   (coralbricks는 gpt-6-luna를 제공하지 않음). official leaderboard 비교 시 명시 필요.

## 7. 증거

`ledger/evidence/colab_cli_t4_20261223_overlay/`

- `colab_t4_evidence.zip` — audit-pass run의 preflight/manifest (sha256
  `e15c0570208eb514132fe5191f3091c9eaaf580d90a055b34b298aec2b7aa100`)
- `colab_t4_summary.json` — audit-pass 직후 summary (sha256
  `5d5882bc76fa4f1746408bd0ac55e0e73bd62b325f18a7dec085e036fcd3aec8`)
- `colab_t4_official_progress.json` — HF manifest·gate·scorer smoke 요약 (sha256
  `bd62b60d41c16aa85e6af0a321dddd07088e5cb3656a23611af448ed4b15d42f`)
