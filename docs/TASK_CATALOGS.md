---
doc_id: task-catalogs
title: Task catalogs
doc_type: reference
status: active
authority: normative
scoring_tiers: [L1_SPEC_AUDIT, L2_CATALOG_COVERAGE]
contracts_bound: [suites/mind2web2/task_catalog.json, suites/online-mind2web/task_catalog.json, suites/osworld/task_catalog.json, suites/minecraft/task_catalog.json]
rust_crates_bound: []
---
# Task catalogs — 실제 벤치마크 테스트 시나리오 반영

2026-12-21. 공개 접근 가능한 공식 task 목록을 수집해 suite별 catalog로 반영했다.

| suite | 파일 | 개수 | 출처 |
| :--- | :--- | ---: | :--- |
| Mind2Web 2 dev | `suites/mind2web2/task_catalog.json` | 10 | `OSU-NLP-Group/Mind2Web-2` `eval_scripts/dev_set/*.py`의 `TASK_DESCRIPTION` |
| Online-Mind2Web v2 | `suites/online-mind2web/task_catalog.json` | 300 | `OSU-NLP-Group/Online-Mind2Web` `human_label.json`의 `task_id`·`confirmed_task` |
| OSWorld v2.1 | `suites/osworld/task_catalog.json` | 108 | `xlang-ai/OSWorld-V2` `test_v2.json` + `osworld-v2.1.task_hashes.json` (offline 82) |
| OSWorld v1 legacy | `suites/osworld/legacy_examples_index.json` | 369 | `OSWorld-V2` repo `evaluation_examples/examples/*/*.json` 인덱스 |
| Minecraft | `suites/minecraft/task_catalog.json` | 12 | `premium-discount/contracts/benchmark_mc_harness_v1.json` MC-01..12 |

## 핵심 구분

- **Docker/VM은 환경**이다. task 정의·instruction·evaluator는 repo 또는 HF dataset에 있다.
- OSWorld v2.1 task class(`task_001.py`..`task_108.py`)는 **gated HF `xlangai/osworld_v2_tasks`** (source_revision `0a1aadad95aa79b00b3783e717d865089ab06e26`)에 있다.
  공개 repo에는 task hash manifest·ID 목록·offline82 목록만 있다.
- Mind2Web 2 전체 dataset과 Online-Mind2Web 전체 dataset도 HF gated다. 위 catalog는 공개된 부분만 담는다.
- `suites/osworld-local/scenarios.json`의 7개 OSWL은 **비공식 로컬 시나리오**이지 공식 OSWorld 2.1 task가 아니다.

## 재생성

```powershell
python scripts/build_task_catalogs.py
```

이 스크립트는 `C:\Users\HP\bench\OSWorld-V2`·`C:\Users\HP\bench\Mind2Web-2` 클론과 공개 GitHub raw를 사용한다.
