---
doc_id: archive-osworld-local-oswl-07-2026-12-22
title: OSWorld-local OSWL-07 — Tauri window IPC and session restore (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# OSWorld-local OSWL-07 — Tauri window IPC and session restore (2026-12-22)

> **official:false / internal_scenario** — OSWorld 2.1 공식 task·VM이 아니다.

## 결과

| id | 시나리오 | run_id | checks | score |
| :--- | :--- | :--- | ---: | ---: |
| OSWL-07 | Tauri window IPC and session restore | `oswl07-20261222T112238` | 11/11 | 1.0 |

OSWorld-local 통과: **OSWL-01..07 = 7/7** (`official:false`, `internal_scenario`).

## 빌드

`premium-discount` 의 Tauri v2 데스크톱 셸(Windows WebView2)을 오프라인으로 빌드했다.

```powershell
cd C:\Users\HP\Documents\GitHub\premium-discount\apps\desktop
$env:TMP='C:\Users\HP\Documents\GitHub\_tmpbuild'; $env:TEMP=$env:TMP   # LNK1104 회피
cargo build --offline        # 10m 18s → ..\target\debug\premium-discount-desktop.exe (289MB)
```

- `cuda` feature 없이 빌드(CPU 임베딩). WebView2 런타임은 호스트에 이미 있음.
- `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=<cdp>` 로 실행하면
  Playwright `chromium.connectOverCDP('http://127.0.0.1:<cdp>')` 로 WebView에 붙는다
  (Linux WebKitWebDriver 세션의 Windows 대응물).
- 주의: spotlight 창(800x600)도 CDP 페이지로 잡히므로 `document.title === 'premium.discount'`
  인 main 창을 골라야 한다.

## 시나리오 (`scripts/run_osworld_local_scenario07.py` + `scripts/osworld_local_tauri_cdp_check.mjs`)

1. mock server + 데스크톱 앱 기동(임시 data dir, CUDA dev 앱과 같은 모델).
2. CDP 연결 → `window.__TAURI__.core.invoke` 존재, `document.title == premium.discount`.
3. `cmd_app_status` → `ready:true`, `platform:"desktop"` (IPC command round trip).
4. 창 크기: stage 0 inner 360x56 → `#pill` 클릭 → stage 1 inner 360x260
   (`shell.dataset.stage == "1"`) — Tauri window IPC 로 창이 리사이즈됨.
5. `cmd_login_start` → mock `/__control {verified:true}` → `cmd_login_status` signed_in →
   `data/session.json` 생성.
6. 앱 종료 → 같은 data dir 로 재기동 → CDP 재연결 → `cmd_session` → **signed_in 복원**.
7. 스크린샷 4장: `tauri-01-stage0.png` … `tauri-04-restored.png`.

11 checks: cdp_endpoint_up, tauri_page_found, document_title, app_status_round_trip,
window_stage0_size, window_ipc_stage1_resize, login_signed_in_via_ipc, session_round_trip,
cdp_endpoint_up_after_restart, session_restored_after_restart, screenshot_evidence.

## 재현

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONIOENCODING='utf-8'
python scripts\run_osworld_local_scenario07.py
```
