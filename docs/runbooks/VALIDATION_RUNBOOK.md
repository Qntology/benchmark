---
doc_id: validation-runbook
title: Benchmark validation runbook
doc_type: runbook
status: active
authority: normative
scoring_tiers: [L0_PRECOND, L3_APP_HARNESS, OFFICIAL_LOOP_R]
contracts_bound: [contracts/task_result.schema.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---
# 벤치마크 검증 런북 (2026-12-21)

## 원칙

- official 트랙: **upstream Python scorer 결과만** 1차 점수로 기록한다.
  임베딩 유사도·SDS는 보조 신호.
- `osworld-local`은 `official:false` / `scoring_mode: internal_scenario`.
- 추론은 **GPU** (`PD_DEVICE=cuda`), 빌드 환경은 기존
  `premium-discount/scripts/_env_cuda.bat`를 사용한다.
- per-task 결과는 `ledger/task_results.jsonl` (schema:
  `contracts/task_result.schema.json`).

## 1. OSWorld-local — OSWL-01 (2026-12-21 passed) · OSWL-02..07 (2026-12-22 passed → 7/7)

- OSWL-02/03: `scripts/run_osworld_local_scenario02.py` / `...03.py` (JSONL bridge + mock_server).
  상세 `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md`.

### 빌드 (CUDA dev)

```bat
cd C:\Users\HP\Documents\GitHub\premium-discount
call scripts\_env_cuda.bat
cd apps
set PD_DEVICE=cuda
cargo build -p premium-discount-app --bin premium-discount-app --features cuda
```

- Windows host dev 빌드가 `cmd_submit_evaluation`에서 `thread 'main' has overflowed its stack`이면(Colab/Linux는 CUDA release 경로 사용):

```powershell
# Windows host only. Colab/Linux uses the CUDA release path instead.
& 'C:\Program Files (x86)\Microsoft Visual Studio\18\BuildTools\VC\Tools\MSVC\14.51.36231\bin\Hostx64\x64\editbin.exe' /STACK:33554432 'C:\Users\HP\Documents\GitHub\premium-discount\target\debug\premium-discount-app.exe'
```

Windows host 전용 `editbin` 절차다. Colab/Linux에서는 CUDA release 빌드 경로를 사용하며 이 단계가 필요 없다.

- `%TEMP%`로 exe 복사는 `make_runnable_copy`가 자동으로 한다.
  (workspace의 Low Mandatory Level 때문에 exe를 workspace에서 바로 실행하면
  low integrity가 되어 데이터 디렉터리에 파일을 못 만든다.)
- Windows host 빌드 중(Colab/Linux는 해당 없음) `zstd-sys`의 `lib.exe`가 `LNK1104: ...Temp\lnk{...}.tmp 파일을 열 수 없습니다`
  로 실패하면 자식 프로세스도 low integrity인 것이다. low-integrity로 표시한 전용 TEMP
  (`icacls <dir> /setintegritylevel "(OI)(CI)L"`, 그 디렉터리를 `TEMP`/`TMP`로 지정)을 쓰면
  통과한다. Colab/Linux 빌드에는 이 Windows ACL 절차가 필요 없다. workspace ACL은 건드리지 않는다.
- 첫 실행이 `cmd_submit_evaluation`에서 `thread 'main' has overflowed its stack`으로
  죽으면 위 `editbin /STACK:33554432`를 적용한 뒤 다시 실행한다. **rebuild 후에는 다시 적용.**

### 실행

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
python scripts/run_osworld_local_scenario01.py --device cuda
```

이 스크립트가 하는 일:

1. mock server 시작 (`premium-discount/apps/core/tests/e2e/mock_server.py`)
2. exe를 `%TEMP%\benchloop-bin`으로 복사해 `PremiumDiscountBridge`로 실행
3. `cmd_app_status` ready 확인
4. 제출 3건 accepted, profanity blocked
5. `cmd_search_local` top1 / semantic top1, `cmd_search_merged`
6. `cmd_sync_cache` → `cmd_flush_outbox` → `cmd_sync_cache`
7. 서버 로그: saves 3, vector_len 768, norm≈1, bcc 보존, profanity 미전송
8. 결과를 `ledger/task_results.jsonl`에 기록

성공 기준: 종료 코드 0, `status: passed`, `score: 1.0`.
실패 시 `details.failed_check`·`details.stderr_tail` 확인.

2026-12-21 실행 결과:

- 첫 실행 `oswl01-20261221T170145` → `error` (stack overflow).
- `editbin /STACK:33554432` 후 `oswl01-20261221T170303` → **passed, score 1.0, 17 checks**.
- loop card `OSWL-01-L01` promoted (owner_layer HARNESS, lever LE-13).
- 전체 기록: `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md`.

### 성공 후

1. OSWL-01 loop card를 `ledger/loop_cards.jsonl`에 append
   (`owner_layer: HARNESS`, `lever_ids: ["LE-13"]`, `gate.result: promoted`).
2. `python -m benchloop ledger verify`.

## 2. Mind2Web 2 — official scorer 준비

`contracts/official_scorer_v1.json`에 entrypoint를 고정했다.

```python
from benchloop.scorer import run_official_scorer, render_scorer_command
render_scorer_command("mind2web2", agent_name="pd_local", task_id="ad_patent")
# ['uv','run','python','run_eval.py','--agent_name','pd_local','--task_id','ad_patent']
run_official_scorer("mind2web2", agent_name="pd_local", task_id="ad_patent")
```

- cwd: `C:\Users\HP\bench\Mind2Web-2`
- 필요한 env: `OPENAI_API_KEY` (없으면 결과가 `blocked: missing_env`로 반환)
- dataset이 gated이므로 실제 실행은 아직 불가.
- `run_eval.py`는 `answers/<agent_name>/<task_id>/answer_1.md`를 읽는다.

## 3. Online-Mind2Web v2 — 공식 scorer

- WebJudge(Python) 공식 scorer — `src/run.py --mode WebJudge_Online_Mind2Web_eval`.
- `contracts/official_scorer_v1.json` 등록 완료: repo `OSU-NLP-Group/Online-Mind2Web`
  commit `1a8db93`, cwd `C:\Users\HP\bench\Online-Mind2Web`, judge_model `gpt-6-luna`
  (o4-mini 퇴역 → GPT-6 Luna 권장), `env_required: [OPENAI_API_KEY]`,
  status `blocked_gated`.
- dataset `osunlp/Online-Mind2Web` gated.
- `.venv` + requirements 설치 완료, `src/run.py --help` OK (2026-12-21).
- `python -m benchloop leaderboard`로 1위 타깃(75.3, MolmoWeb2) 대비 gap 확인.

### 로컬 reference replay (2026-12-22, official:false)

```powershell
$env:PYTHONPATH = "src"
python scripts\run_online_mind2web_local_scenarios.py
```

- reviewed 158개 공개 Mind2Web reference action sequence를 로컬 web state에서
  실행 → **158/158 passed**, `omwlocal-20261222T120812`.
- 상세 `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md`.

## 4. OSWorld v2.1 — 공식

- gated task class(`xlangai/osworld_v2_tasks`) + VM 필요 → no-VM 결정에 따라 미실행.
- 공개 task hash/ID 108개만 catalog에 있음.

### 로컬 공개 showcase 시나리오 (2026-12-22, official:false)

```powershell
$env:PYTHONPATH = "src"
python scripts\run_osworld_v21_local_scenarios.py
```

- 공개 showcase 8과제 + 108 task hash manifest 무결성 → **9/9 passed**,
  `osw21local-20261222T120038`.
- 상세 `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md`.

## 5. loop card 자동 작성

```python
from benchloop.loop_record import build_loop_card
from benchloop.ledger import append_card
```

`build_loop_card(result, loop_id=..., hypothesis=..., changed_component=...,
situation_topology=..., gate_result="promoted")`가 `lever_ids` 1개·`scoring_mode`
일관성을 검증한 뒤 `append_card`로 해시 체인에 넣는다.

## 6. N:N 시나리오 · 순차 절차 (2026-12-21 추가)

```powershell
python -m benchloop nn list      # 3개 프로젝트 N:N 8 family
python -m benchloop nn verify    # 원본 계약·소유 테스트 대조
python -m benchloop procedure --run   # 4+1 suite 순차 precondition 실행
```

- 인벤토리: `docs/NN_TEST_SCENARIOS.md`
- 절차 대입: `docs/NN_BENCHMARK_PROCEDURE_MAP.md`
- 실행 기록: `ledger/procedure_runs.jsonl` · `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md`
