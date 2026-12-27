# scripts — Windows PowerShell

모든 실행은 Windows host에서 한다.

## 재귀 개선 루프 (먼저 볼 것: `CLAUDE.md`)

```powershell
python scripts\loop.py next                 # 지금 할 일. 하네스가 먼저, 그다음 차례인 프로젝트
python scripts\loop.py show logis-center.pages
python scripts\loop.py show benchmark.one-world   # 벤치마크도 갈래처럼 같은 명령으로 걷는다
python scripts\loop.py ring                 # 세 프로젝트의 고리: 층, 이음매, 뒤처진 버전, 다시 볼 갈래
python scripts\loop.py journey              # 개선마다 어디까지 갔나: 커밋, 앱, 머지, 위 프로젝트, 다시 답한 벤치마크
python scripts\loop.py join louis-vision.find --commits a1b2c3d   # 바퀴 없이 고친 것을 바퀴에 넣는다
python scripts\loop.py health               # 하네스가 보는 범위와 안 보이는 곳
python scripts\loop.py test                 # 하네스 자신의 시험을 네 묶음으로 나란히
python scripts\run_judge_world.py           # premium-discount의 판정하는 자를 참 이득을 아는 세계로 시험
```

- `check_round.py` — 바퀴 카드 한 장을 단계별로 확인한다. `loop.py`가 안에서 쓴다.
- `run_offline.py` — 앱을 네트워크와 열쇠 없이, 빈 자료 폴더로 돌리고 기록을 남긴다. `--repo`를 주면 고친 소스보다 오래된 프로그램을 거부하고, 그 프로젝트의 프로필이 정한 설정(`steady`, 모델의 정밀도)으로 돌린다. 다른 프로젝트의 로컬 폴더로 지은 프로그램이면 그 폴더의 버전도 `VERSION`으로 적는다.
- `gather_run.py` — 실행 기록과 세는 프로그램의 결과를 근거 파일 하나로 모아 카드에 넣는다. 모델이 어느 정밀도로 몇 번 답했는지도 센다(`PRECISION`). 이 갈래에 없는 단계에서 틀린 것이 세어졌으면 어느 갈래의 것인지 알려 준다. 숫자를 손으로 옮기지 않는다.
- `test_small_dictionary.py` — `logis-center`의 라이브러리 시험을 GitHub의 디버그 빌드가 쓰는 작은 사전(한국어 · 영어)으로 한 번 더 돌린다. 다시 짓지 않는다. 결과를 `gather_run.py --tests`에 준다.

앱의 기록을 세계의 정답으로 세는 프로그램. 모두 `STAGE 단계: 맞은 수 of 전체`를 낸다. 그 아래에 `FAILS 단계: 이름 | 이름`이 있으면 하네스는 전에 맞던 것이 틀렸는지 이름으로 견주고, `EACH 단계: 맞은 수/전체 …`가 있으면 세계마다 짝지어 견준다(스스로 걷는 앱은 검사 수가 달라진다):

| 프로그램 | 세는 것 |
|---|---|
| `count_shop_pages.py` | `logis-center` 상세 화면과 섞인 화면: 언어, 유형, 행, 틀, 쌍, 필드, 저장된 값. `--lost 단계`로 잃은 것을 본다 |
| `count_lists.py` | `logis-center` 목록 96장: 행마다 기록 하나, 열마다 제 필드 |
| `unsaid_pages.py` | 같은 합성 화면을 상자가 저를 밝히지 않게 다시 쓴다: nav · footer · main 이 모두 div 이고 이름은 기계가 지은 것. 정답은 원래 화면에서 온다 |
| `count_lines.py` | 화면에 그려진 글이 한 줄에 온전히 남는가 |
| `count_labels.py` | 라벨을 필드에 배정하는 방법들(`premium-discount`의 `place_labels`) |
| `count_documents.py` | 업무 문서 200건과 진짜 날짜 칸이 든 엑셀 두 권에서 읽은 글과 라벨. `--stage 형식_풀기`로 `louis-vision`의 단계 이름을 쓴다. `--cleaned`는 위험한 주소가 지워지고 그와 닮은 이름표("Data: 15/09/2026")는 남는지도 센다 |
| `count_fields.py` | `louis-vision`이 라벨을 바꾼 문서에서 채운 필드(`count`)와, 문서를 말로 찾은 답(`search`). 문항의 절반(`check`)은 판정용으로 남겨 둔다 |
| `run_meaning_world.py` | `premium-discount` 앱의 12개 언어 보관함: 거르기, 뜻 벡터, 저장하고 보내기, 찾기. 처음에는 서버가 닿지 않고, 나중에 프로젝트의 서버가 돌아오며, 다른 사람도 그 서버에서 찾는다 |
| `run_vote_world.py` | 석 달 동안의 표를 `premium-discount`의 서버에 누르고 앱으로 평결을 읽는다. 모든 사람을 아는 판정자가 뚜렷하다고 보는 것만 견준다 |
| `pd_server.mjs` | `premium-discount`의 서버(www, cron, D1)를 이 PC 안에서 돌린다. 벡터 저장소, 요청 제한, 욕설을 묻는 바깥 서비스만 흉내 낸다. 파이썬에서는 `benchloop/pd_server.py`로 쓴다 |
| `run_passages.py` | Belebele를 `premium-discount` 앱이 직접 답한다: 12개 언어의 문단이 한 보관함에. 나눔은 `explore`, `confirm`, `held-out` |
| `run_play_world.py` | `louis-vision`의 놀이꾼을 앱의 명령(`world_new`, `game_play`)으로 놀게 하고, 본 것과 오른 단을 센다 |
| `one_world.py` | 세 프로젝트의 이어달리기: 두 가게의 화면을 읽어 저장한 기록에 말로 묻고, 화면이 이어 준 두 기록을 앱도 이었는지 세고(`links`), 정답 기록에 물은 것과의 차이(읽기의 몫)를 잰다(`share`). 무역 서류는 값과 서로 가리키는 번호(`papers`), 앱의 판독기가 읽은 줄(`read`), 줄마다의 쪽(`pages`)을 센다. `--shops komorebi,sorae`로 다른 두 가게를 고르고, 이어달리기에서는 `--stage 저장과_색인`으로 서류의 값을 `logis-center`의 마디로 센다 |
| `count_papers.py` | `logis-center`가 읽은 무역 서류 55장(영어를 뺀 11개 언어, 저장소의 `SyntheticData/trading/ml`). 서식을 맞혔는지, 인쇄된 값마다 제 필드(품목의 값은 제 줄, 당사자는 제 역할)에 있는지 1,695가지, 필드마다 인쇄된 값만 있는지 13,365가지를 센다. 표(`FIELDS`)에 없는 이름이 나오면 멈춘다. 고칠 때 보지 않은 언어에서도 되는지 가리는 데 쓴다. `--little 폴더 --plan 파일`은 그 55장에 없는 모양의 작은 서류 열네 장을 그리고, `--little 폴더`는 그것을 읽은 결과를 센다 |
| `run_filter_texts.py` | 열두 언어의 거친 글과 점잖은 글을 `premium-discount` 앱에 하나씩 저장한다. 막아야 할 것을 막았는지, 막은 글이 서버에 가지 않았는지 센다. `--ordinary`는 영어 목록의 욕설과 글자가 닮은 우리의 평범한 문장 24개 |
| `run_webmainbench_ways.py` | WebMainBench의 개발용 쪽을 여러 방법(본문 고르기, 쪽 전체)으로 풀어 `weigh_ways.py`에 준다 |
| `run_mind2web1_rerank.py`, `count_elements.py` | Mind2Web 1의 요소를 낱말, 뜻, 둘을 섞은 것으로 줄 세우고, 정답이 몇 번째인지 센다 |
| `weigh_ways.py` | 같은 문항을 여러 방법으로 푼 점수에서, 잃은 것이 방법을 고른 부모의 몫인지 방법 자체의 몫인지 가른다 |
| `count_search.py` | `logis-center` 검색: 무엇을 묻는지 안 질문, 질문이 말한 달을 읽었는지, 화면에 오른 답, 첫 답 |
| `count_odd_questions.py` | 질의 틀에 없는 질문 40가지를 말한 대로 읽었는지: 뺀 달, 견준 두 달, 날짜 뒤의 앞말, 달과 이름이 같은 도시, 리뷰로 말한 상품. `--plan 파일`이 물을 것을 적고, 채워 둔 보관함에 묻는다 |
- `run_improvement_loop.py` — 판정용 과제로 한 번 판정하고 원장에 적는다. 카드와 `premium-discount`의 `judge`가 모두 있어야 한다.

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
