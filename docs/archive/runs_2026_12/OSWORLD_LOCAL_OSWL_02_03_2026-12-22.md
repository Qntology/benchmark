---
doc_id: archive-osworld-local-oswl-02-03-2026-12-22
title: OSWorld-local OSWL-02 · OSWL-03 실행 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# OSWorld-local OSWL-02 · OSWL-03 실행 (2026-12-22)

> **official:false / internal_scenario** — OSWorld 2.1 공식 task·VM이 아니다.
> premium-discount 앱 e2e 흐름을 OSWorld 스타일 로컬 시나리오로 재구성한 것.

## 결과

| id | 시나리오 | run_id | checks | score |
| :--- | :--- | :--- | ---: | ---: |
| OSWL-02 | offline queue and reconnect flush | `oswl02-20261222T102106` | 11/11 | 1.0 |
| OSWL-03 | local and merged search ordering | `oswl03-20261222T102252` | 21/21 | 1.0 |

- OSWorld-local 통과: OSWL-01 · 02 · 03 = **3/7** (이후 04..07 추가 → 7/7, `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md`).
- `suites/osworld-local/scenarios.json` status 갱신, `ledger/task_results.jsonl` append.
- procedure 재실행 `benchproc-20261222T102322`: osworld-local outcome `executed`.

## OSWL-02 — offline queue and reconnect flush (`scripts/run_osworld_local_scenario02.py`)

JSONL bridge(`PremiumDiscountBridge`)로 서버가 없는 포트에서 앱을 시작한다.

1. `cmd_app_status` → ready.
2. 서버 없는 상태에서 `cmd_submit_evaluation` → `status: queued` (local_id).
3. `cmd_sync_cache` → row state `queued` (outbox persisted), 서버 기록 0.
4. mock server 기동 → `cmd_flush_outbox` → `sent >= 1`.
5. 서버 request 로그에 텍스트 도착, cache state가 queued에서 벗어남.
6. 서버 중지 → 두 번째 제출 → queued → 재기동 → flush → 서버 기록 2개.

검사 11개: app_status_ready, submit_offline_queued, outbox_persisted_queued_row,
no_server_received_while_offline, flush_after_reconnect_sent, server_received_after_reconnect,
cache_after_flush_no_queued, second_offline_submit_queued, second_flush_after_reconnect_sent,
server_received_total_2, final_cache_no_queued.

## OSWL-03 — local and merged search ordering (`scripts/run_osworld_local_scenario03.py`)

1. 3개 평가 제출(한국어/영어/가격) → flush → `stored`.
2. `cmd_search_local` — exact query top1 == 같은 문장(score>0.9, 차이>0.15),
   의미 질의("배터리 오래가고 화면이 선명해요") top1 == 영어 배터리 문장.
3. `cmd_search_merged` — `source` 라벨 존재(`both`), top1 == 가격 문장,
   online `remote_error` null.
4. 서버 중지 → `cmd_search_merged` 재호출 → `remote_error` 문자열 + 로컬 결과 유지.

검사 21개: app_status_ready, seed_submit_accepted×3, flush_ok×3, three_rows_synced,
rows_stored_or_pending, search_local_ok, top1_exact_match, top1_margin_gt_0_15,
semantic_top1_english_battery, search_merged_ok, source_labels_present,
merged_top1_is_price_text, merged_has_both_after_flush, merged_remote_error_none_online,
offline_merged_still_ok, offline_remote_error_is_string, offline_local_result_kept 등.

## 재현

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONIOENCODING='utf-8'
python scripts\run_osworld_local_scenario02.py
python scripts\run_osworld_local_scenario03.py
```

- 앱 바이너리: `premium-discount\target\debug\premium-discount-app.exe` (CUDA dev, stack 32MB)
- 모델: `C:\Users\HP\bench\models\embeddinggemma-2`
- 같은 날짜의 이전 결과: `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` (OSWL-01, 17 checks).
