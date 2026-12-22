---
doc_id: colab-cli-t4-automation-2026-12-23
title: Colab CLI + T4 automation for the Mind2Web 2 official-track environment
doc_type: runbook
status: active
authority: normative
scoring_tiers: [L0_PRECOND]
contracts_bound: [contracts/official_scorer_v1.json]
rust_crates_bound: []
---

# Colab CLI + T4 자동화 실행 환경 (Mind2Web 2)

2026-12-23. 컴퓨터 유즈(Brave)로 하던 Colab 작업을 **google-colab-cli + T4 GPU**로
자동화한 실행 환경과 재현 절차다. **공식 점수가 아니다**: `official:false`,
`official_score:null`. 공식 scorer는 실행되지 않았다.

## 0. 결과 요약

- CLI: `google-colab-cli` **0.8.1**, WSL2 Ubuntu 26.04.1 (Windows native 미지원)
- 세션: `mw2-t4` — `Hardware: T4`, Shape Standard, Variant GPU
- GPU: **Tesla T4, 15,360 MiB, compute_cap 7.5**, CUDA 사용 가능
  (`torch 2.14.1+cu130`, `torch.cuda.is_available() == True`)
- 런타임: **2 vCPU, 12.67 GB RAM, 112.52 GB free disk**, Python 3.13.18
- run_id: `colab-mw2-t4-20261222T234634`
- benchmark HEAD: `30065bdd44ce43dd94afdd62a242fb3c108d7c40` (clean)
- `bootstrap(execute=True, apply_builtin_overlays=True)`:
  - built-in overlay로 `buy_monitor` for-in-len finding 1건을 해소 → 남은 finding 13건
    (`retired_judge_o4_mini` 11, `dynamic_year_period_window` 2)
  - `audit_passed:false`, `official_loop_r_blocked:true`, `official:false`,
    `official_score:null`
- official gate: `passed:false` — audit 미통과 + official task manifest 없음
- **GPU를 붙여도 게이트는 그대로다.** 이 환경은 실행 기반이지 공식 점수 증거가 아니다.

## 1. WSL2 설치·인증 (1회)

```bash
# WSL Ubuntu (2026-12-23 실측: Ubuntu 26.04.1, Python 3.14.4, uv 0.13.15)
uv tool install google-colab-cli        # 0.8.1
~/.local/bin/colab version
```

- Colab CLI는 Linux/macOS만 지원한다. Windows native에서는 실행 불가 → WSL2 Ubuntu 사용.
- OAuth: `colab new`가 원격 copy-paste flow URL을 출력한다. 브라우저에서 Google
  로그인·동의 후 표시되는 authorization code를 터미널에 붙여넣는다. 이 code는
  비밀번호급 자격증명이므로 로그·커밋·노트북에 남기지 않는다. 토큰은 OS keyring에
  저장된다.
- 이 WSL2에는 OS keyring이 없어서 `keyrings.alt`를 CLI tool venv에 설치하고
  `PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring`을 지정해 파일 기반
  keyring(`~/.local/share/python_keyring/keyring_pass.cfg`)을 사용했다. 이 파일은
  로컬 자격증명이므로 커밋하지 않는다.
  ```bash
  ~/.local/bin/uv pip install \
    --python ~/.local/share/uv/tools/google-colab-cli/bin/python keyrings.alt
  export PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring
  ```
- `colab whoami`로 계정 확인. 이번 실행: `contact@oauth.network` (oauth2).
- Windows native가 필요하면 WSL 안에서 위 명령을 실행하면 된다.

## 2. 자동화 실행

```bash
cd /mnt/c/Users/HP/Documents/GitHub/benchmark   # WSL path
export PYTHON_KEYRING_BACKEND=keyrings.alt.file.PlaintextKeyring
COLAB_CLI_EVIDENCE="$PWD/ledger/evidence/colab_cli_t4_20261223" \
  bash scripts/colab_cli_t4_flow.sh
```

`scripts/colab_cli_t4_flow.sh`:

1. `colab status -s mw2-t4`가 없으면 `colab new -s mw2-t4 --gpu T4`로 만든다.
2. 현재 `main`을 `git bundle`로 묶어 `colab upload ... /content/benchmark.bundle`.
3. `colab exec -s mw2-t4 --timeout 1800 -f scripts/colab_cli_t4_driver.py`.
4. `/content/colab_t4_evidence.zip`, `/content/benchmark-runs/colab_cli_t4_summary.json`
   다운로드.
5. 기본은 세션 유지. `COLAB_CLI_STOP=1`이면 마지막에 `colab stop -s mw2-t4`.

`scripts/colab_cli_t4_driver.py`:

1. bundle clone → `checkout main` (bundle에는 remote HEAD가 없음) → HEAD·clean 확인.
2. `write_preflight` → `/content/benchmark-runs/preflight_t4.json`.
3. `bootstrap('mind2web2', run_id='colab-mw2-t4-<UTC>', execute=True,
   apply_builtin_overlays=True)`.
4. `scripts/colab_mind2web2_official.py gate --run-dir ... --json`.
5. summary JSON + zip `/content/colab_t4_evidence.zip`.

현재 `mw2-t4` 세션은 IDLE로 유지 중이다. 브라우저로 붙으려면
`colab url -s mw2-t4 --open`을 쓰고, 정리하려면 `colab stop -s mw2-t4`를 쓴다.

## 3. T4 실측

| 항목 | 값 |
| :--- | :--- |
| GPU | Tesla T4 (15,360 MiB, compute_cap 7.5) |
| CUDA | `torch 2.14.1+cu130`, `torch.cuda.is_available() == True` |
| CPU | 2 vCPU |
| RAM | 12.67 GB |
| disk free | 112.52 GB |
| Python | 3.13.18 |
| precision | `fp16_f32_q8` (sm_75, BF16 커널 없음) |
| secrets | `HF_TOKEN:false`, `OPENAI_API_KEY:false` |
| Drive | 마운트하지 않음 (`local_nvme_staged`) |

- T4는 설계상 표준 런타임 L4(24GB)보다 낮고, **2 vCPU는 설계 최소 권장 4 vCPU 미달**이다.
- 이 계정의 런타임 유형 대화상자에서 H100·A100·L4·G4·v6e-1 TPU는 disabled였다
  (CPU·T4·v5e-1 TPU만 활성). “Colab Pro H100” 가정은 성립하지 않는다.
- CUA 첫 시도(2026-12-23 CPU, `colab-mw2-20261222T230506`)는
  `docs/archive/runs_2026_12/MIND2WEB2_COLAB_OFFICIAL_ATTEMPT_2026-12-23.md`에 기록돼 있다.

## 4. 이번 실행 결과 (run `colab-mw2-t4-20261222T234634`)

- `bootstrap(execute=True, apply_builtin_overlays=True)` → `BootstrapBlockedError`:
  `unresolved Mind2Web 2 AST audit findings or overlay patch failure`
- built-in overlay: `eval_scripts/dev_set/buy_monitor.py` applied (BI-2026-021).
  `applied_harness_patches` 1건, `upstream_unchanged:true`.
- remaining findings 13건: `retired_judge_o4_mini` 11, `dynamic_year_period_window` 2.
- `unresolved_gaps` 14건, `audit_passed:false`, `official_loop_r_blocked:true`.
- gate: `passed:false` — errors 2:
  1. `bootstrap audit_passed is not true; run bootstrap and resolve audit findings first`
  2. `official task manifest not prepared: .../task_ids.json is missing; run
     prepare_official_task_manifest() with the gated private-120/full-130 ids`
- `secrets_present` 둘 다 false, official task manifest 없음, 답안 없음.
- 다음 단계: 13개 finding의 검토된 overlay patch, gated task id, `HF_TOKEN`·`OPENAI_API_KEY`,
  task당 3개 답안. GPU로 해결되는 것은 없다.

## 5. 증거

`ledger/evidence/colab_cli_t4_20261223/`

- `colab_t4_evidence.zip`
  (sha256 `76723cc64d8751348bdc274d5d0c670672b4acbbda1a9aa41026514d4d8813de`)
- `colab_t4_summary.json`
  (sha256 `9ca70a368a299f0d1910926ce52582fa39992831b8843cdc6181860a40b77bed`)
- `preflight_t4.json`
  (sha256 `a790fac0b83b8e696b9aa9eb46d56a2d6b5ff5e181b22018dffdd5932a462674`)
- `colab-mw2-t4-20261222T234634/run_manifest.json`
  (sha256 `a6582bcc9c2d9667e19d0c36b84edd0edb0c930362cd1b3f3ddca2dc4f4faf42`)
- `flow_run.txt` — `scripts/colab_cli_t4_flow.sh` 실행 로그
