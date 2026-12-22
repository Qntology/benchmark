---
doc_id: two-track-local-colab-2026-12-22
title: Local and Colab two-track reorganization
doc_type: architecture
status: active
authority: normative
scoring_tiers: [L4_INTERNAL_SCENARIO, OFFICIAL_LOOP_R]
contracts_bound: [contracts/rust_pin_manifest_v1.json]
rust_crates_bound: [premium-discount, logis-center, louis-vision]
---
# 로컬 · Colab 2트랙 개편 (2026-12-22)

> 목적: **로컬에서는 빠르게 개발·검증하고, Colab에서는 AI로 어댑터를 다듬어
> 공식 후보를 실행한다.** 두 트랙은 같은 저장소·같은 계약을 쓰지만 점수의
> 성격은 섞지 않는다.

## 1. 두 트랙

| 구분 | 로컬 트랙 | Colab 트랙 |
| :--- | :--- | :--- |
| 목적 | 단위 테스트, 로컬 시나리오, 공개 dev judge 실험 | AI 보조 개발, 공식 후보 샤드 실행, 공식 scorer |
| 환경 | Windows 11 + 기존 빌드/모델 | Colab Pro Linux, H100은 선택 |
| 점수 성격 | `official:false`, `official_score:null` | 완료 전까지 `official_score:null`, 공식 scorer 증거 후에만 기록 |
| 네트워크 | 대부분 불필요 | HF/API/라이브 웹 필요 |
| 비밀값 | 로컬 환경변수 | Colab Secrets |
| 산출물 | `ledger/task_results.jsonl`, `ledger/local_judge_runs.jsonl` | Drive `benchmark-runs/<run_id>/` |
| 금지 | private task를 로컬 judge/외부 AI에 투입 | 공식 scorer/task 수정, private test의 AI 프롬프트 유출 |

두 트랙은 코드베이스를 둘로 나누지 않는다. `src/benchloop`, `contracts/`,
task catalog, 테스트, manifest/ledger 규칙을 공유한다.

## 2. 이번 개편으로 추가된 것

### 2.1 로컬 트랙 — 공개 dev judge 실험

`src/benchloop/local_judge.py`와 `scripts/local_judge.py`,
`python -m benchloop local-judge`를 추가했다.

- 허용 suite/task:
  - Mind2Web 2: 공개 dev catalog 10개
  - Online-Mind2Web: 검수 통과 공개 reference subset 158개
- private/gated/unknown task는 **백엔드 호출 전에 거부**한다.
- 모든 기록은 `ledger/local_judge_runs.jsonl`에 `official:false`,
  `official_score:null`, `public_dev:true`로 남는다.
- 백엔드:
  - `conversation`: 사람이/이 대화에서 판정한 verdict를 기록
  - `command`: 사용자가 지정한 비대화형 명령을 shell 없이 실행하고 JSON verdict를
    파싱. OpenCode CLI를 쓰려면 그 CLI의 **비대화형 JSON 출력 명령**을
    `LOCAL_JUDGE_COMMAND` 또는 `--command`로 명시한다. 기본 명령은 없다.
- 명령은 stdin으로 프롬프트를 받고, stdout에서
  `{"verdict":"pass|fail","score":0..1,"evidence":"..."}`를 기대한다.
- 명령 자체는 저장하지 않고 label과 hash만 남긴다.

예:

```powershell
# 공개 dev 목록
python -m benchloop local-judge --suite mind2web2 --list

# 대화 판정 기록 (공식 아님)
python -m benchloop local-judge --suite mind2web2 --task ad_patent `
  --answer answers/deepseek-harness/ad_patent/answer_1.md --verdict pass

# 명령 백엔드 (예: OpenCode CLI 래퍼). private task는 거부된다.
$env:LOCAL_JUDGE_COMMAND = "<non-interactive JSON-producing command>"
python -m benchloop local-judge --suite mind2web2 --task ad_patent `
  --answer answers/deepseek-harness/ad_patent/answer_1.md --backend command
```

이 실험은 공식 judge API를 대체하지 않는다. 공식 점수가 필요하면 공식 scorer를
써야 한다.

### 2.2 Colab 트랙 — AI 개발 + 공식 후보 샤드

`src/benchloop/colab/` 패키지와 얇은 launcher 노트북을 추가했다.

| 모듈 | 역할 |
| :--- | :--- |
| `colab/preflight.py` | CPU/RAM/disk/GPU 측정, secret 존재 여부만 기록, 워커/모드 추천 |
| `colab/checkpoint.py` | `run_manifest.json`, `tasks.jsonl`, `resume_token.json`, 원자적 쓰기, 공식 점수 증거 검증 |
| `colab/bootstrap.py` | suite별 upstream 고정 커밋 clone 계획·실행, run 디렉터리/manifest 생성 |
| `colab/runners.py` | 답변/trajectory 준비 상태 확인, 공식 scorer 명령 생성(키 redaction), 샤드 실행 |
| `scripts/colab_*.py` | 위 기능의 CLI |
| `notebooks/*.ipynb` | 비밀값 없는 얇은 launcher. `scripts/create_colab_notebooks.py`로 재생성 |

핵심 규칙:

- `bootstrap`/`scorer_shard`는 **기본이 계획 모드**다. `--execute`를 줘야 clone이나
  공식 scorer를 실행한다.
- `official_score`는 `scorer/` 아래 공식 출력 파일이 실제로 있을 때만
  `record_official_score()`로 기록할 수 있다.
- Online-Mind2Web 명령의 `--api_key` 값은 계획/로그에서 `<redacted>`로 가린다.
- Mind2Web2 공식 private 120과제 ID는 저장소에 없으므로 `--task-ids`로 gated
  dataset에서 확보한 목록을 넘긴다. 공개 dev 10개만 기본 제공한다.
- OSWorld v2.1과 Minecraft 공식은 이 패키지의 suite 선택지에서 제외한다.

예:

```powershell
# 로컬에서 계획만 확인
python scripts/colab_preflight.py --json
python scripts/colab_bootstrap.py --suite mind2web2 --run-id colab-mw2-... --json
python scripts/colab_scorer_shard.py --suite mind2web2 `
  --run-dir <run_dir> --agent-name my-agent --task-ids task_ids.json --json

# Colab에서 실제 실행 (검토 후)
python scripts/colab_bootstrap.py --suite mind2web2 --run-id colab-mw2-... --execute
python scripts/colab_scorer_shard.py --suite mind2web2 `
  --run-dir <run_dir> --agent-name my-agent --task-ids task_ids.json --execute
```

## 3. 승격 흐름

```text
로컬 단위 테스트 107개
   ↓
로컬 시나리오/공개 dev judge 실험 (official:false)
   ↓  코드 리뷰·커밋 고정
Colab preflight + bootstrap (계획 모드)
   ↓  gated 접근·API 키·네트워크 확인
공식 후보 샤드 실행 (execute=True)
   ↓  과제별 checkpoint/resume
공식 scorer 출력 존재 확인
   ↓
공식 점수 기록·리더보드 비교
```

- 로컬 실험이 통과해도 공식 실행을 건너뛰지 않는다.
- Colab에서 AI가 코드를 바꿨다면 테스트를 다시 통과하고 새 커밋으로 고정한다.
- private task/정답/게이트 데이터는 AI 프롬프트·노트북 출력·GitHub에 넣지 않는다.

## 4. 디렉터리 지도

```text
src/benchloop/
  local_judge.py          # 공개 dev 전용 비공식 judge
  colab/
    preflight.py          # 자원/접근 측정
    checkpoint.py         # run manifest·task ledger·resume
    bootstrap.py          # 고정 커밋 clone 계획/실행
    runners.py            # 공식 scorer 샤드 계획/실행
scripts/
  local_judge.py
  colab_preflight.py
  colab_bootstrap.py
  colab_scorer_shard.py
  create_colab_notebooks.py
notebooks/
  00_preflight.ipynb
  01_bootstrap.ipynb
  02_mind2web2_shard.ipynb
  03_online_mind2web_shard.ipynb
  04_aggregate.ipynb
tests/
  test_local_judge.py
  test_colab_preflight.py
  test_colab_checkpoint.py
  test_colab_runners.py
```

## 5. 현재 상태

- 로컬 트랙: 구현·테스트 완료. 공개 dev judge는 비공식 실험으로만 기록된다.
- Colab 트랙: 부트스트랩·preflight·checkpoint·scorer 샤드·노트북 launcher 구현.
  기본은 계획 모드이며 실제 공식 실행은 하지 않았다.
- 공식 리더보드: 여전히 `our_best=null`. 이번 개편은 실행 기반을 나눈 것이지
  공식 점수를 만든 것이 아니다.

상세 Colab 실행 설계는
`docs/COLAB_PRO_H100_OFFICIAL_BENCHMARK_DESIGN_2026-12-22.md`를 따른다.