---
doc_id: colab-pro-h100-official-benchmark-design-2026-12-22
title: Colab Pro H100 official benchmark design
doc_type: runbook
status: active
authority: normative
scoring_tiers: [L4_INTERNAL_SCENARIO, OFFICIAL_LOOP_R]
contracts_bound: [contracts/official_scorer_v1.json]
rust_crates_bound: []
---
# Colab Pro(H100) 공식 벤치마크 실행 · AI 개발 설계

> 작성일: 2026-12-22
>
> 대상: **Mind2Web 2**, **Online-Mind2Web** 공식 트랙 후보 실행
>
> 전제: **H100이 실제 할당되는 Colab Pro 런타임**을 가정한다. Colab Pro 플랜이
> H100·CPU·RAM·디스크·실행 시간을 보장한다는 뜻은 아니다. 런타임마다 실제 자원을
> 측정하고, 부족하면 워커 수를 줄이거나 실행을 중단한다.
>
> 제외: **OSWorld v2.1 공식**(KVM/Docker VM + gated task/asset + 자체 호스팅 웹),
> **Minecraft 공식 CUA-bench Game trial**(공식 환경 어댑터·native grader)은
> 이 문서의 실행 대상이 아니다. 각각 원격 KVM/AWS, 공식 게임 하네스가 필요하다.
>
> **구현 업데이트 (2026-12-22)**: 로컬/Colab 2트랙 개편이
> `docs/TWO_TRACK_LOCAL_COLAB_2026-12-22.md`에 반영됐다. 실제 구현 경로는
> `src/benchloop/colab/`이며, `preflight.py`·`checkpoint.py`·`bootstrap.py`·
> `runners.py`, `scripts/colab_*.py`, `notebooks/*.ipynb`로 구성된다. 기본은 계획 모드이고 `--execute`를 줘야 실제 clone/scorer를 실행한다.

---

## 1. 목적

1. Colab Pro를 **일회성 노트북이 아니라 재개 가능한 벤치마크 실행기**로 쓴다.
2. 공식 점수를 낼 수 있는 트랙(Mind2Web 2, Online-Mind2Web)을 **공식 scorer·공식
   task·공식 결과 형식**으로 실행한다.
3. Colab 안에서도 AI로 코드를 개발하되, **공식 채점기·task·private test의 무결성**을
   AI 개발 편의보다 우선한다.
4. 세션이 끊겨도 과제 단위로 이어서 실행하고, 최종적으로 공식 scorer 출력과
   실행 메타데이터를 남긴다.

### 1.1 비목표

- Colab에서 OSWorld v2.1 공식 VM을 억지로 부팅하지 않는다.
- Minecraft `minecraft_like` 13/13을 공식 CUA-bench 점수로 승격하지 않는다.
- 로컬 시나리오·로컬 deterministic 점수·로컬 reference replay를 공식 점수로
  이름 바꾸지 않는다.
- AI가 공식 evaluator, task 정답, 리더보드 제출물을 임의 수정하게 하지 않는다.
- Colab 세션을 며칠씩 유지하는 무인 상시 서버로 취급하지 않는다.

---

## 2. 현재 출발점

| 항목 | 현재 상태 | Colab 실행에 필요한 것 |
| :--- | :--- | :--- |
| Mind2Web 2 | 공개 dev 10, 난이도 보정 dev-4 로컬 통과 | HF gated dataset 접근, 공식 private 120, judge API 키, patchright/캐시 |
| Online-Mind2Web | 공개 reference replay 158/158 통과 | 라이브 브라우저 300과제, WebJudge 키 또는 로컬 VLM, trajectory/스크린샷 저장 |
| OSWorld-local | Windows local 7/7 통과 | Colab 대상 아님. Windows/Tauri/WebView2 유지 |
| Minecraft local sim | `minecraft_like` 13/13 | CPU Rust 빌드는 가능하나 H100 불필요. 공식 trial과 무관 |
| 공식 리더보드 | 4개 suite 모두 `our_best=null` | 공식 scorer를 실제로 끝까지 실행해야 함 |

로컬 통과 기록은 **실행 파이프라인 검증**에는 쓸 수 있지만 공식 점수의 증거는
아니다. 이 문서의 모든 신규 실행도 완료 전까지 `official_score:null`로 둔다.

---

## 3. 전체 아키텍처

```text
 GitHub                         Google Drive                    Hugging Face
 (코드·패치·manifest·테스트)     (run ledger·결과·캐시 스냅숏)    (gated dataset/model)
        \                            |                              /
         \                           |                             /
          └────────────── Colab Pro 런타임 (임시) ─────────────────┘
                           │
                           ├─ 00 preflight: GPU/CPU/RAM/disk/network/secrets
                           ├─ 01 bootstrap: repo clone·pin·uv/venv·브라우저
                           ├─ 02 AI 개발 작업대: src/benchloop/colab/*.py + 단위 테스트
                           ├─ 03 shard runner: 과제 N개 또는 T분 단위 실행
                           ├─ 04 official scorer: upstream 원본·고정 커밋
                           └─ 05 checkpoint/export: Drive에 원자적 기록
                                      │
                                      └─ 다음 세션이 같은 run_id로 재개
```

원칙:

- **코드는 GitHub**, **대용량 상태는 Drive**, **데이터/모델은 HF 고정 리비전**.
- 노트북은 얇은 launcher로 유지하고 실제 로직은 `.py` 모듈에 둔다.
- 공식 scorer는 upstream checkout에서 실행하고, 우리 코드는 어댑터·실행·기록만
  담당한다.
- 모든 실행은 `run_id`와 `resume_token`을 갖고, 과제 단위로 idempotent하게
  재개한다.

---

## 4. 런타임 프로파일과 Go/No-Go 사전 점검

### 4.1 측정 항목

노트북 첫 셀에서 다음을 출력하고 `preflight.json`으로 저장한다.

```bash
nvidia-smi
nproc
free -h
df -h /content
python --version
curl -I https://huggingface.co
curl -I https://api.openai.com
```

추가로 다음을 기록한다.

- `HF_TOKEN`, `OPENAI_API_KEY` 존재 여부(값은 출력하지 않음)
- 대상 HF dataset 접근 성공 여부와 고정 revision
- 외부 라이브 웹 접근 가능 여부, 필요 시 egress IP의 해시
- Google Drive 마운트 여부와 남은 용량
- benchmark repo 커밋, upstream repo 커밋, 공식 scorer 파일 해시

### 4.2 모드 선택

| 조건 | Mind2Web 2 | Online-Mind2Web |
| :--- | :--- | :--- |
| 최소 권장 | 4 vCPU, 8–16GB RAM, 25–50GB 디스크 | 4 vCPU, 16GB RAM, 30GB 디스크, 1–2 워커 |
| 전체 실행 권장 | 8–16 vCPU, 16–32GB RAM, 30–50GB 디스크 | 16 vCPU, 32GB RAM, 40–60GB 디스크, 최대 8 워커 |
| H100이 필요한 경우 | 로컬 대형 에이전트/심판 모델을 직접 돌릴 때 | 로컬 VLM 에이전트 또는 WebJudge-7B를 직접 돌릴 때 |
| API 모드 | judge API 사용 시 GPU 불필요 | WebJudge GPT-6 Luna API 사용 시 GPU 불필요 |

### 4.3 Go/No-Go

| 게이트 | 통과 조건 | 실패 시 |
| :--- | :--- | :--- |
| G0 자원 | 선택 모드에 필요한 CPU/RAM/disk 확보 | 워커 축소 또는 중단. OSWorld/Minecraft 공식으로 확장하지 않음 |
| G1 저장소 | Drive 마운트, GitHub clone/pin 성공 | 장시간 실행 금지 |
| G2 접근 | HF gated 접근·revision 고정·API 키 확인 | 공개 dev/로컬 시나리오만 실행 |
| G3 네트워크 | HF/API/대상 웹 접근 | Online-Mind2Web은 clean IP의 persistent VM으로 이동 |
| G4 무결성 | 공식 scorer·task 해시가 manifest와 일치 | 실행 중단, 원인 조사 |
| G5 스모크 | 공개 dev/로컬 테스트와 scorer help/preflight 통과 | 전체 실행 금지 |

---

## 5. 저장소·상태·재개 설계

### 5.1 디렉터리

```text
/content/
  work/                         # 임시 작업, 세션 종료 시 소멸 가능
    benchmark/                  # 이 저장소 checkout
    Mind2Web-2/                 # 공식 upstream, 고정 커밋
    Online-Mind2Web/            # 공식 upstream, 고정 커밋
    hf/                         # HF dataset/model cache
    browser/                    # playwright/patchright cache
  drive/MyDrive/benchmark-runs/
    <run_id>/
      run_manifest.json         # 코드·데이터·모델·런타임·공식 여부
      preflight.json
      tasks.jsonl               # 과제별 상태 원장 (append-only)
      logs/
      answers/                  # Mind2Web 2 answer_k.md
      cache/                    # Mind2Web 2 CacheFileSys 스냅숏
      trajectories/             # Online-Mind2Web result.json + PNG
      scorer/                   # 공식 scorer 출력 원본
      artifacts/                # 최종 요약·제출물
      resume_token.json
```

원칙:

- 브라우저 캐시·HF 캐시처럼 작은 파일이 많은 것은 `/content`에 두고, 샤드 종료
  시점에 압축해 Drive로 옮긴다.
- 결과·스크린샷·답안은 **과제 단위로 Drive에 복사**한 뒤 완료 표시를 쓴다.
  완료 표시가 없는 산출물은 다음 세션에서 재생성한다.
- GitHub에는 코드·설계·작은 manifest만 올린다. 대용량 trajectory·cache·비밀값은
  올리지 않는다.

### 5.2 실행 manifest 예시

```json
{
  "schema": "colab_benchmark_run_v1",
  "run_id": "colab-mw2-20261222T140000",
  "suite": "mind2web2",
  "track": "official_candidate",
  "created_at": "2026-12-22T14:00:00+09:00",
  "code": {
    "benchmark_commit": "<실행 시점 커밋>",
    "upstream_repo": "https://github.com/OSU-NLP-Group/Mind2Web-2",
    "upstream_commit": "1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee"
  },
  "dataset": {
    "hf_repo": "osunlp/Mind2Web-2",
    "revision": "54f5b2546c30b86812d9564f4800c0c6f77deb45"
  },
  "runtime": {
    "provider": "colab-pro",
    "gpu": "H100",
    "cpu_count": null,
    "ram_gb": null,
    "disk_gb": null
  },
  "agent": {
    "name": "<agent>",
    "mode": "api_or_local",
    "answers_per_task": 3
  },
  "judge": {
    "mode": "official_api",
    "model": "<공식 scorer 설정값>"
  },
  "official_score": null,
  "status": "running"
}
```

`official_score`는 공식 scorer가 끝까지 성공한 뒤에만 채운다. 그 전에는
`track`이 `official_candidate`여도 `official_score:null`이다.

### 5.3 과제 원장과 재개 규칙

`tasks.jsonl` 한 줄은 다음 정보를 갖는다.

```json
{
  "task_id": "<id>",
  "attempt": 1,
  "status": "passed|failed|error|blocked|unscored_env_error",
  "started_at": "...",
  "ended_at": "...",
  "code_commit": "...",
  "dataset_revision": "...",
  "artifacts": ["상대 경로"],
  "error": null
}
```

재개 규칙:

1. `(suite, task_id, attempt, code_commit, dataset_revision)`를 idempotency
   키로 쓴다.
2. `passed/failed`는 건너뛰고, `error`는 최대 횟수 내에서 재시도한다.
3. `unscored_env_error`는 에이전트 실패와 분리한다. CAPTCHA·사이트 장애·네트워크
   차단이 확인된 경우에만 사용하고, 사유를 남긴다.
4. 이전 세션의 `running` 상태는 `error(interrupted)`로 간주하고 산출물을 검증한
   뒤 재실행한다.
5. 샤드 종료 시 `resume_token.json`에 다음 task index와 누적 카운터를 기록한다.

---

## 6. 장시간 실행 설계

Colab은 전용 상시 서버가 아니다. 따라서 **한 셀에서 전체를 끝내는 방식**이 아니라
**짧은 샤드의 연쇄**로 설계한다.

### 6.1 샤드 원칙

- 기본 샤드: **30–60분 또는 과제 5–20개** 중 먼저 도달하는 쪽.
- 샤드 시작 시 `run_manifest`와 `resume_token`을 읽고, 종료 시 원자적으로 갱신한다.
- 남은 시간이 부족하면 새 과제를 시작하지 않고 현재 과제만 마무리한다.
- `tmux`/`nohup`은 로그 편의일 뿐 세션 종료를 막는 수단으로 쓰지 않는다.
- 다음 노트북 세션은 같은 `run_id`로 부트스트랩하고 `resume_token`부터 이어간다.

### 6.2 suite별 샤드

**Mind2Web 2**

- 과제별 독립 샤드. Pass@3가 필요하면 `answer_1..3.md`를 모두 만든 뒤 채점한다.
- 답변 인용 URL 캐시는 과제 단위로 묶어 보존한다. 캐시 실패 URL은 실패 레코드로
  분리하고, 공식 Cache Manager/수동 복구가 필요한 항목은 `blocked`로 남긴다.
- 공식 `run_eval.py`는 고정 upstream checkout에서 실행하고, 출력 원본을
  `scorer/`에 보관한다.

**Online-Mind2Web**

- 브라우저 워커별로 독립 과제를 할당한다. 워커 수는 RAM에 맞춰 1–2에서 시작하고
  안정적일 때만 늘린다.
- 과제별로 `result.json`(schema `online-mind2web-v2`)과 `trajectory/*.png`를
  먼저 완성한 뒤 WebJudge를 실행한다.
- 라이브 사이트 UI 변화·CAPTCHA·사이트 장애는 에이전트 실패와 분리해
  `unscored_env_error`로 기록한다. 이런 과제가 많으면 Colab 공유 IP를 고집하지
  않고 clean IP의 persistent VM으로 옮긴다.

### 6.3 예상 시간·비용 (설계 문서 추정, 보장 아님)

| 트랙 | 실행 시간 추정 | 심판 비용 추정 | 비고 |
| :--- | :--- | :--- | :--- |
| Mind2Web 2 | 캐시 후 채점 0.5–1.5h, 캐싱 포함 1.5–3h | Pass@1 약 $3.90–$13, Pass@3 약 $11.70–$39 | 8–16 vCPU·16–32GB 가정 |
| Online-Mind2Web | 8워커 롤아웃+채점 1.5–3h | GPT-6 Luna 약 $0.60, 로컬 WebJudge-7B는 $0 | 16 vCPU·32GB 가정, H100은 로컬 VLM 시 |
| Colab 런타임 | 별도 | Colab compute unit/구독 | 세션·할당에 따라 변동 |

이 수치는 계획용 추정치다. 실제 실행 시간을 `tasks.jsonl`에 기록해 다음 샤드
크기와 워커 수를 보정한다.

---

## 7. Colab 안에서의 AI 개발 워크플로

### 7.1 역할 분리

| AI가 해도 되는 일 | AI가 하면 안 되는 일 |
| :--- | :--- |
| `src/benchloop/colab/*.py` 어댑터·부트스트랩·체크포인트 코드 작성 | 공식 evaluator/task/scorer 로직 수정 |
| 테스트 작성, 로그 요약, 실패 분류 초안 | private test·정답·gated task를 외부 AI 프롬프트에 전송 |
| 환경 오류 재현 스크립트와 문서화 | API 키·HF 토큰·개인정보를 노트북/커밋에 출력 |
| 공식 scorer 출력의 스키마 검증 보조 | 공식 점수 수치를 임의 보정하거나 `official:true`로 수동 변경 |

### 7.2 개발 절차

1. AI에게 이 문서, 해당 suite manifest, `contracts/`, 관련 테스트만 컨텍스트로
   준다. private task 원문은 주지 않는다.
2. AI는 `src/benchloop/colab/` 아래 `.py` 파일과 `tests/test_colab_*.py`를 수정한다.
   노트북은 함수 호출과 출력만 담당한다.
3. 모든 변경은 브랜치/커밋으로 남기고, 실행 전 `python -m unittest discover -s
   tests`를 통과시킨다.
4. 공식 실행 직전에 upstream scorer 디렉터리의 `git diff --exit-code`와 파일
   해시를 확인한다. 환경 호환 패치가 필요하면 별도 `.patch`와 사유를 남기고
   공식 채점 의미가 바뀌지 않았음을 검토한다.
5. 공식 실행은 **사람이 승인한 커밋**으로만 한다. AI가 실행 중 코드를 바꾸면
   해당 샤드를 무효로 표시하고 새 `run_id`로 다시 시작한다.
6. 실패 분석은 AI가 도와도 되지만, `unscored_env_error` 판정과 공식 제출은
   사람이 최종 확인한다.

### 7.3 노트북 위생

- 노트북 출력에 토큰·개인 경로·private task가 남지 않게 한다.
- 커밋 전 노트북 출력을 비우거나, 아예 얇은 launcher만 커밋한다.
- `print(os.environ)` 류의 디버그 코드를 금지하고, 비밀값은 존재 여부만 출력한다.
- AI가 생성한 코드도 일반 코드와 동일하게 테스트·리뷰·핀 고정 대상이다.

---

## 8. 보안·공식 규정 준수

- `HF_TOKEN`, `OPENAI_API_KEY` 등은 Colab Secrets(`userdata`)로만 주입한다.
- gated dataset을 Google Drive 공개 링크, GitHub, 외부 AI 프롬프트로 유출하지
  않는다.
- 공식 private test는 평가용으로만 쓰고, AI 학습·프롬프트 튜닝·정답 검색에 쓰지
  않는다.
- 공식 task/evaluator/scorer의 해시를 실행 전후에 기록한다.
- 리더보드 제출이 요구하는 agent 이름·결과 형식·평가일을 지킨다.
- 공식 scorer가 실패했거나 일부 과제만 끝났으면 점수를 제출하지 않는다.

---

## 9. 구현 파일 (2026-12-22 반영)

```text
src/benchloop/colab/
  __init__.py
  bootstrap.py              # 고정 커밋 clone 계획/실행 + run manifest
  preflight.py              # 자원·secret·GPU 백엔드 존재 여부 측정 → preflight.json
  gpu_backend.py            # candle-rocm-vulkan CUDA/ROCm/Vulkan Python 검증
  checkpoint.py             # run_manifest/tasks.jsonl/resume_token/공식 점수 증거
  runners.py                # 답변/trajectory 준비 확인 + 공식 scorer 샤드
src/benchloop/
  local_judge.py            # 공개 dev 전용 비공식 judge (로컬 트랙)
scripts/
  colab_preflight.py
  colab_gpu_backend_check.py
  colab_bootstrap.py
  colab_scorer_shard.py
  local_judge.py
  create_colab_notebooks.py
notebooks/
  00_preflight.ipynb
  01_bootstrap.ipynb
  02_mind2web2_shard.ipynb
  03_online_mind2web_shard.ipynb
  04_aggregate.ipynb
  05_candle_gpu_backend.ipynb
tests/
  test_local_judge.py
  test_colab_preflight.py
  test_colab_checkpoint.py
  test_colab_runners.py
  test_candle_gpu_backend.py
```

노트북은 `scripts/create_colab_notebooks.py`가 생성한다. 예시:

```python
from benchloop.colab.bootstrap import bootstrap
from benchloop.colab.checkpoint import RunStore
from benchloop.colab.runners import run_scorer_shard

result = bootstrap('mind2web2', run_id='colab-mw2-20261222T140000')
store = RunStore(result['plan']['run_dir'])
plan = run_scorer_shard(
    store,
    suite='mind2web2',
    task_ids=['ad_patent'],
    artifacts_root=result['plan']['run_dir'],
    agent_name='my-agent',
    execute=False,
)
```

---

## 10. 단계별 실행 계획

| 단계 | 작업 | 산출물 | 통과 기준 |
| :--- | :--- | :--- | :--- |
| P0 | 이 설계 검토·범위 확정 | 승인된 설계 | Mind2Web2/Online만 공식 후보로 확정 |
| P1 | `src/benchloop/colab/` 부트스트랩·preflight·checkpoint 구현 | 코드+테스트 | 단위 테스트 통과, 비밀값 미노출 |
| P2 | 공개 dev/로컬 스모크 | `preflight.json`, 스모크 로그 | G0–G5 통과 |
| P3 | gated 접근·API 키·공식 task revision 확보 | 접근 확인 기록 | G2 통과, 없으면 공식 실행 보류 |
| P4 | Mind2Web 2 샤드 실행 | answers/cache/scorer 출력 | 120과제 종료, 공식 `run_eval.py` 완료 |
| P5 | Online-Mind2Web 샤드 실행 | result.json/trajectory/WebJudge 출력 | 300과제 종료 또는 env_error 분리, 공식 채점 완료 |
| P6 | 집계·리더보드 비교·제출 판단 | 최종 리포트 | 공식 출력 검증, 목표 대비 우열 확인 |

P4/P5는 서로 독립이므로 병렬 진행할 수 있지만, Colab 런타임과 API rate limit을
공유하므로 실제로는 한 번에 한 suite를 권장한다.

---

## 11. 리스크와 대응

| 리스크 | 영향 | 대응 |
| :--- | :--- | :--- |
| Colab 세션 종료·자원 회수 | 샤드 중단 | 30–60분 샤드, 과제 단위 checkpoint, `resume_token` |
| H100 미할당 | 로컬 대형 모델 불가 | API 심판/에이전트로 전환하거나 실행 보류 |
| RAM/CPU 부족 | 브라우저·워커 crash | 워커 1–2로 축소, 불필요한 탭/캐시 정리 |
| 공유 IP CAPTCHA·차단 | Online-Mind2Web env error 증가 | clean IP persistent VM으로 이동, env error 분리 |
| Drive 동기화 지연 | 결과 유실/중복 | 로컬 스테이징 후 과제 단위 복사, 완료 표시는 마지막에 기록 |
| AI가 공식 코드/정답 훼손 | 점수 무효·규정 위반 | scorer 읽기 전용 취급, 해시 검증, private 데이터 프롬프트 금지 |
| 토큰/비밀값 유출 | 계정·데이터 위험 | Colab Secrets, 출력 redaction, 노트북 출력 제거 |
| 부분 실행을 공식 점수로 오인 | 잘못된 1위 주장 | `official_score`는 공식 scorer 완료 후에만 기록 |

---

## 12. 완료 기준

- [ ] `preflight.json`에 실제 GPU/CPU/RAM/disk/네트워크/접근 결과가 있다.
- [ ] 코드·upstream·dataset·judge가 고정 revision으로 `run_manifest.json`에 있다.
- [ ] 모든 과제가 `passed/failed/blocked/unscored_env_error` 중 하나로 끝났고
      `running/pending`이 없다.
- [ ] 공식 scorer 원본 출력이 `scorer/`에 있고 스키마 검증을 통과했다.
- [ ] `official_score`는 공식 실행이 끝난 경우에만 채워졌고, 아니면 `null`이다.
- [ ] 리더보드 목표(Mind2Web2 success 0.305, Online-Mind2Web 75.3)와 비교한
      결과가 기록됐다.
- [ ] 비밀값·private task·대용량 trajectory가 GitHub/노트북 출력에 없다.
- [ ] 다음 세션이 `run_id`와 `resume_token`만으로 재개할 수 있다.

---

## 13. 결론

Colab Pro(H100)는 **두 벤치마크를 샤드 단위로 실행하기에 현실적인 후보**다.
특히 API 심판을 쓰면 H100은 필수가 아니며, H100은 로컬 에이전트/VLM을 돌릴 때
의미가 있다. 성공 조건은 GPU보다 **게이트 접근·공식 scorer 무결성·과제 단위
재개·네트워크 안정성·AI 개발 시 private 데이터 격리**다. 이 다섯 가지가 갖춰지지
않으면 Colab에서 오래 돌려도 공식 1위 도전 결과가 되지 않는다.