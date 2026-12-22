---
doc_id: archive-mind2web2-colab-official-attempt-2026-12-23
title: Mind2Web 2 — Colab 공식 트랙 시도 (2026-12-23) — 감사·게이트 차단
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/STATUS_AND_WIP.md
authority: historical_snapshot
---

# Mind2Web 2 — Colab 공식 트랙 시도 (2026-12-23)

> **공식 점수 아님.** `official:false`, `official_score:null`. 공식 scorer는 실행되지 않았다.
> 이 문서는 컴퓨터 유즈(Brave → Google Colab)로 공식 트랙의 실행 게이트까지 실제로
> 시도한 기록이다. 아래 환경 수치는 Colab 런타임 실측값이다.

## 0. 요약

- Colab 노트북: <https://colab.research.google.com/drive/1CN96QZUES_bwJjxug9JxQUtrDbWZe9jm>
  (`Untitled3.ipynb`, 사용자 Google Drive에 저장됨)
- run_id: `colab-mw2-20261222T230506`
- runtime: Colab **CPU** (Python 3.13.18, 2 vCPU, 12.67 GB RAM, 107.6 GB free disk, GPU 없음)
- 진행: Colab 런타임 연결 → benchmark 코드 반입 → preflight → `bootstrap(execute=True)`
  → official prerequisite gate
- 결과: **공식 트랙은 게이트에서 차단**. `audit_passed:false`,
  `official_loop_r_blocked:true`, `official_score:null`. 공식 task manifest·심판 API
  키·정답 답안이 없어 공식 scorer는 실행하지 않았다.
- 증거: `ledger/evidence/colab_mind2web2_20261222T230506/` (zip·preflight·run_manifest·attempt_summary)

## 1. 환경 실측 (`preflight.json`)

| 항목 | 값 |
| :--- | :--- |
| is_colab | true |
| platform | Linux-6.6.159+-x86_64-with-glibc2.39 |
| python | 3.13.18 |
| cpu_count | 2 |
| ram_gb | 12.67 |
| disk_free_gb | 107.6 |
| gpu | `[]` (nvidia-smi not found) |
| gpu_backends | cuda false, rocm false, vulkan true (tools/loader만, GPU 아님) |
| storage_mount_mode | local_nvme_staged |
| secrets_present | HF_TOKEN false, OPENAI_API_KEY false |

- `recommend_runtime`: `mind2web2.feasible=true`, `recommended_workers=1`
  ("official judge can use API; local GPU is optional").
- 설계 문서 §4.2의 Mind2Web 2 최소 권장은 4 vCPU·8–16 GB RAM·25–50 GB
  디스크인데, 실측은 **2 vCPU**로 CPU가 미달한다(RAM·디스크는 충족).
  `preflight.recommend_runtime`은 CPU 수를 보지 않고 RAM/disk만으로
  `feasible=true`를 냈다.
- 런타임 유형 변경 대화상자에서 선택 가능한 것은 CPU·T4 GPU·v5e-1 TPU뿐이고
  H100/A100/L4/G4/v6e-1 TPU는 **disabled**였다. "프리미엄 GPU는 Colab Pro+
  업그레이드 필요" 안내가 떴다. → 이 계정에서는 **Colab Pro(H100) 가정이
  성립하지 않는다**.
- 리소스 패널: "현재 사용 가능한 컴퓨팅 단위가 없습니다. 무료 제공 리소스는
  사용이 보장되지 않습니다", 현재 런타임 최대 65시간 40분 유지 가능.
- 네트워크 프로브: `github 200`, `hf 200`, `openai 421` (HEAD), `raw 301`.
- Google Drive는 마운트되지 않았다(`/content/drive/MyDrive` 없음). run 상태는
  `/content/benchmark-runs/colab-mw2-20261222T230506`에 두었고 세션 종료 시 소멸 가능.
  증거 zip은 브라우저 다운로드로 로컬 `ledger/evidence/`에 보존했다.
- `COLAB_RELEASE_TAG=release-colab-external-images_20261217-060052_RC01`.

## 2. 코드 반입

- benchmark repo는 private라서 Colab에서
  `git clone https://github.com/Qntology/benchmark.git`이
  `fatal: could not read Username ... terminal prompts disabled`로 실패했다.
- 이 Colab 이미지에는 `google.colab.github` 모듈이 없다(`ImportError`).
- 로컬에서 `git bundle create ... main` → Colab `google.colab.files.upload()`
  (브라우저 파일 선택 대화상자)로 1,597,325 byte bundle 업로드 →
  `git clone /content/benchmark-b0ce95a.bundle` → `git checkout main`.
- 결과: `HEAD=b0ce95a31ea3dfcd7803a0d6e0729092658aa489` (clean).
- `bootstrap(execute=True)`가 upstream `OSU-NLP-Group/Mind2Web-2`를 pin
  `1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee`으로 clone·checkout했고,
  `pin_verification.verified=true`.

## 3. bootstrap 결과 (차단)

- `run_id`: `colab-mw2-20261222T230506`
- `track`: `official_candidate`
- manifest: `audit_passed:false`, `official_loop_r_blocked:true`, `official:false`,
  `official_score:null`, `status:running` (blocked before terminal status update)
- `bootstrap(execute=True)` raised `BootstrapBlockedError`:
  `unresolved Mind2Web 2 AST audit findings or overlay patch failure`
- AST audit: `scanned=true`, `file_count=10`, blocking findings **14**:

| kind | count |
| :--- | ---: |
| retired_judge_o4_mini | 11 |
| dynamic_year_period_window | 2 |
| for_in_len_typeerror | 1 |

- `unresolved_gaps` 16건 (14 findings + "no overlay .patch supplied" + summary line).
- patch는 전혀 적용되지 않았다: `applied_harness_patches=[]`,
  `apply_builtin_overlays` 미사용.
- `judge.model`은 manifest에서 `gpt-6-luna`, `eval_reference_date`는 `2026-12-21`로
  기록됐지만, upstream script 자체의 retired judge 상수·벽시계 날짜 사용은 그대로다.

## 4. official prerequisite gate

`python scripts/colab_mind2web2_official.py gate --run-dir ... --json` →
`passed:false`, errors:

1. `bootstrap audit_passed is not true; run bootstrap and resolve audit findings first`
2. `official task manifest not prepared: .../task_ids.json is missing; run
   prepare_official_task_manifest() with the gated private-120/full-130 ids`

공식 task manifest가 없어 나머지 게이트(답안 3개/task, `OPENAI_API_KEY`, upstream pin,
benchmark clean)는 검사 전에 멈춘다. 별도로 확인한 사실:

- HF `osunlp/Mind2Web-2` @ `54f5b2546c30b86812d9564f4800c0c6f77deb45`: `gated:auto`,
  metadata의 `sha`가 pin과 일치.
- 인증 없이 `test_set.csv` resolve → **401**; datasets-server rows → **401**.
  `README.md`만 200. → gated dataset 접근은 토큰 없이는 불가.
- Colab Secrets·환경변수에 `HF_TOKEN`/`HUGGING_FACE_HUB_TOKEN`/`OPENAI_API_KEY` 없음
  (`userdata.get` → `SecretNotFoundError`).
- 공식 task manifest(120 또는 130개 id) 없음. 답안 없음(`agent.name` null).

## 5. 다음에 공식 트랙을 계속하려면

1. 위 14개 AST finding을 해소하는 **overlay `.patch`**를 사람이 검토·승인하고
   `bootstrap(..., patches=[...], apply_builtin_overlays=True, execute=True)`로
   `audit_passed:true`를 만든다.
   (retired judge `o4-mini`→`gpt-6-luna`, `MIND2WEB2_EVAL_DATE` 고정,
   buy_monitor for-in-len 수정)
2. gated dataset에서 private-120/full-130 task id 목록을 받아
   `prepare_official_task_manifest`에 넣는다.
3. `HF_TOKEN`과 `OPENAI_API_KEY`(공식 judge)를 Colab Secrets에 등록한다.
4. 120/130 task × 3 answer를 생성·채점한다. 그 전에는 `official_score:null`.

이번 시도 기록으로 `suites/mind2web2/manifest.json`의 `official_track_status`를
`blocked_audit_gated_dataset_and_judge_key`로 갱신하고 `colab_official_attempt`
블록을 추가했다.

## 6. 증거 파일

`ledger/evidence/colab_mind2web2_20261222T230506/`

- `colab-mind2web2-run-evidence.zip` — Colab에서 받은 원본 zip
  (sha256 `4f953a6516be2b47284f0c16fdb14d7de2a76d49b882a92fe87a4dbe17aa3452`)
- `preflight.json` (sha256 `ed6186af065424fcebe0d96de3383be628e8e5a9b6b95c42261b4226508819ab`)
- `colab-mw2-20261222T230506/run_manifest.json`
  (sha256 `289f7b6b6127eaf0fa9e6c8378ad1e16f800a1349054c0c35dbf55f2a0f4a466`)
- `attempt_summary.json` — 이번 시도의 요약 레코드 (`official:false`, `official_score:null`)

## 7. 경계

- 이 시도는 **공식 점수도, 공식 리더보드 제출도 아니다.** 공식 scorer가 실행되지 않았다.
- `bootstrap` 계획·실행(게이트 확인용)만 진행했고, task manifest·답안·심판 호출은
  하지 않았다.
- 로컬 트랙의 공개 dev-4 결과(`mw2local-20261221T223320`)는 여전히 `official:false`다.
