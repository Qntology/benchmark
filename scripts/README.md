# scripts — Windows PowerShell

모든 실행은 Windows host에서 한다.

## Mind2Web 2 dev 환경

```powershell
pwsh -File scripts/setup_mind2web2.ps1
```

- 클론 위치: `%USERPROFILE%\bench\Mind2Web-2`
- `uv sync`, `uv run patchright install chromium` 수행
- HF dataset `osunlp/Mind2Web-2`는 gated → HF 토큰이 없으면 dev eval script 10개만 사용 가능

## 현재 host 도구

- Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1
- EmbeddingGemma 모델: `C:\Users\HP\bench\models\embeddinggemma-2`
- premium-discount-app (debug): `..\premium-discount\target\debug\premium-discount-app.exe`

## N:N · 순차 절차

```powershell
python scripts\build_nn_scenario_registry.py   # contracts/nn_scenario_registry_v1.json 재생성
python scripts\run_benchmark_procedures.py     # 4+1 suite 순차 precondition 실행 → ledger/procedure_runs.jsonl
```

- `build_nn_scenario_registry.py` — 세 프로젝트의 N:N 계약·시나리오에서 레지스트리를 만든다.
- `run_benchmark_procedures.py` — manifest → catalog → capability → scorer preflight →
  suite별 runtime precondition. blocked는 이유를 남기고 점수를 만들지 않는다.
- `run_leaderboard_loops.py` — 리더보드 1위 타깃 대비 gap을 `ledger/leaderboard_loops.jsonl`에 기록.
- `run_local_qualification.py` — 로컬 리더보드 자격 채점(공식 아님) → `ledger/local_qualifications.jsonl`.
- `run_task_list_coverage.py` — 공식 task 430개 전수 대입 → `ledger/task_list_items.jsonl`·`task_list_coverage.jsonl`.
- `run_local_deterministic_scoring.py` — AI API 없는 deterministic 체크포인트 채점 → `ledger/local_deterministic_scores.jsonl`.
- OSWorld-local 실행: `python scripts\run_osworld_local_scenario01.py --device cuda`.
- 검증: `python -m benchloop nn verify`, `python -m benchloop procedure`.

## 로컬 · Colab 2트랙 (2026-12-22)

```powershell
# 로컬 공개 dev judge (official:false)
python -m benchloop local-judge --suite mind2web2 --list
python scripts\local_judge.py --suite mind2web2 --task ad_patent `
  --answer answers\deepseek-harness\ad_patent\answer_1.md --verdict pass

# Colab preflight / bootstrap / scorer shard (기본은 계획 모드)
python scripts\colab_preflight.py --json
python scripts\colab_bootstrap.py --suite mind2web2 --run-id colab-mw2-... --json
python scripts\colab_scorer_shard.py --suite mind2web2 --run-dir <run_dir> `
  --agent-name my-agent --task-ids task_ids.json --json
python scripts\create_colab_notebooks.py
```

- `local_judge.py` — 공개 dev 전용 비공식 judge. private/gated task는 거부.
- `colab_preflight.py` — 자원·secret 존재 여부 측정(값은 기록하지 않음).
- `colab_bootstrap.py` — 고정 upstream clone 계획/실행, run manifest 생성.
- `colab_scorer_shard.py` — 답변/trajectory 준비 확인 후 공식 scorer 샤드.
- `create_colab_notebooks.py` — 비밀값 없는 얇은 launcher 노트북 6개 생성.
- `colab_gpu_backend_check.py` — candle-rocm-vulkan CUDA/ROCm/Vulkan Python
  백엔드 검증. `--build --features cuda`로 빌드 후 `ledger/candle_gpu_backend_runs.jsonl`에 기록.
  WSL2에서는 candle 저장소의 `scripts/wsl2_gpu_validate.sh`로 먼저 빌드·검증한다.
- 실제 clone/scorer 실행은 `--execute`를 명시해야 한다.

### Colab CLI + T4 자동화 (2026-12-23)

Colab CLI는 Linux/macOS/WSL에서 실행한다(Windows native 미지원). WSL2 Ubuntu에서
`uv tool install google-colab-cli`로 설치하고 OAuth를 마친 뒤:

```bash
COLAB_CLI_EVIDENCE="$PWD/ledger/evidence/colab_cli_t4_20261223" \
  bash scripts/colab_cli_t4_flow.sh
```

- `colab_cli_t4_flow.sh` — 세션 `mw2-t4`가 없으면 `colab new --gpu T4`로 만들고,
  현재 `main`의 git bundle을 업로드 → `colab exec -f colab_cli_t4_driver.py` →
  증거 zip download. 기본은 세션을 유지한다(`COLAB_CLI_STOP=1`이면 stop).
- `colab_cli_t4_driver.py` — Colab 안에서 clone → preflight → `bootstrap(execute=True,
  apply_builtin_overlays=True)` → official gate → 증거 zip. 공식 점수를 만들지 않고
  게이트 결과만 기록한다.
- 상세: `docs/runbooks/COLAB_CLI_T4_AUTOMATION_2026-12-23.md`

## 로컬 시나리오 (official:false)

```powershell
# Online-Mind2Web: reviewed 158 public reference trajectories
$env:PYTHONPATH = "src"
python scripts\run_online_mind2web_local_scenarios.py

# OSWorld v2.1: public showcase 8 + task manifest integrity = 9 scenarios
python scripts\run_osworld_v21_local_scenarios.py

# 공개 showcase metadata 갱신 (네트워크)
python scripts\build_osworld_v21_showcase_catalog.py

# 공개 Mind2Web reference action 추출 (네트워크, 대용량)
uv --cache-dir .uvcache run --no-project --with remotezip --with ijson `
  python scripts\extract_online_mind2web_reference_trajectories.py
```

- `run_online_mind2web_local_scenarios.py` — 158/158 passed
  (`omwlocal-20261222T120812`), `ledger/online_mind2web_local_runs.jsonl`.
- `run_osworld_v21_local_scenarios.py` — 9/9 passed
  (`osw21local-20261222T120038`), `ledger/osworld_v21_local_runs.jsonl`,
  evidence `ledger/evidence/osworld_v21_local/<run_id>/`.
- 둘 다 공식 점수가 아니다. 상세는 각 `docs/*LOCAL_SCENARIOS_2026-12-22.md`.

## 난이도 보정

```powershell
# 네트워크가 필요한 provenance 재생성 (평소 테스트에는 불필요)
uv run --with pyarrow --with rapidfuzz --with remotezip --with ijson `
  python scripts\build_reference_length_matches.py

# 커밋된 스냅샷으로 로컬 catalog·rubric·리포트 생성
python scripts\build_difficulty_catalog.py
uv run --project C:\Users\HP\bench\Mind2Web-2 python scripts\extract_mind2web2_rubric_complexity.py
$env:PYTHONPATH = "src"; python -m benchloop difficulty --run
```

- `build_reference_length_matches.py` — 공개 Mind2Web train/test action sequence에서
  reference length 매칭을 재생성한다(대용량 다운로드, gated Online-Mind2Web 미사용).
- `build_difficulty_catalog.py` — 커밋된 공개 reference 매칭 스냅샷으로
  Online-Mind2Web 173과제 난이도 catalog를 만든다(네트워크 불필요).
- `extract_mind2web2_rubric_complexity.py` — LLM 없이 공개 dev rubric 구조를 프로브한다.
- `benchloop difficulty` — 공식 난이도 분포와 로컬 보정/replay 결과를 조회·기록한다.

## 문서·핀·통계 게이트 (2026-12-22)

```powershell
python scripts\lint_docs_ssot.py --strict
python scripts\lint_docs_ssot.py --fix --strict
python scripts\verify_project_pins.py
python scripts\build_online_mind2web_split.py
python scripts\render_docs.py
python -m benchloop render-docs
```

- `lint_docs_ssot.py` — docs/README와 루트 README 양쪽에 모든 문서 링크가 있는지
  검사하고 `--fix`로 자동 색인을 동기화한다. `--strict`는 구역 문서 프론트매터·
  계약 바인딩도 검증한다.
- `verify_project_pins.py` — 세 Rust 저장소 HEAD·Cargo 핀·드리프트를
  `contracts/rust_pin_manifest_v1.json`과 대조한다. 핀을 자동 갱신하지 않는다.
- `build_online_mind2web_split.py` — 158 reviewed task를 사이트 서로소
  48/50/60 dev/val/sealed_local_holdout으로 분할하고 공식 난이도 보정 가중치를 기록한다.
- `render_docs.py` / `benchloop render-docs` — 원장에서
  `docs/generated/STATUS_AND_WIP.md`, `LEDGER_RUN_SUMMARY.md`를 생성한다.
- `add_doc_frontmatter.py` — 규범 문서에 doc_id/doc_type/authority/
  contracts_bound 프론트매터를 추가한다(멱등).
