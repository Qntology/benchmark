---
doc_id: archive-osworld-local-oswl-04-06-2026-12-22
title: OSWorld-local OSWL-04 · 05 · 06 실행 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# OSWorld-local OSWL-04 · 05 · 06 실행 (2026-12-22)

> **official:false / internal_scenario** — OSWorld 2.1 공식 task·VM이 아니다.
> premium-discount 앱 e2e 흐름을 OSWorld 스타일 로컬 시나리오로 재구성한 것.

## 결과

| id | 시나리오 | run_id | checks | score |
| :--- | :--- | :--- | ---: | ---: |
| OSWL-04 | QR login session persistence | `oswl04-20261222T105242` | 17/17 | 1.0 |
| OSWL-05 | missing model guidance and error | `oswl05-20261222T105502` | 8/8 | 1.0 |
| OSWL-06 | UI evaluation submit flow | `oswl06-20261222T110118` | 6/6 | 1.0 |

OSWorld-local 통과: OSWL-01..06 = **6/7**. OSWL-07(Tauri)은 `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md` → 7/7.
`suites/osworld-local/scenarios.json` status 갱신, `ledger/task_results.jsonl` append.

## OSWL-04 — QR login session persistence (`scripts/run_osworld_local_scenario04.py`)

JSONL bridge만으로(브라우저 불필요) 로그인 세션 수명주기를 확인한다.

1. `cmd_session` anonymous, `session.json` 없음.
2. `cmd_login_start` → address(`<40hex>.premium.discount@oauth.email`) · mailto 일치 ·
   mock `/__sessions` 에 등록됨 · `cmd_login_status` pending.
3. `/__control {verified:true}` → poll → `signed_in`.
4. `data_dir/session.json` 존재, hash 일치, mode 기록(Windows `0o666`;
   unix 계약은 `session.rs #[cfg(unix)]`의 0o600 — Windows는 default ACL).
5. 앱 프로세스 재시작 → `cmd_session` → signed_in 복원, `verify:true` → 서버 확인.
6. `cmd_logout` → anonymous, session.json 삭제, 이후 `cmd_session` anonymous.

17 checks: app_status_ready, anonymous_before_login, session_file_absent_before_login,
login_start_ok, address_format, mailto_matches_address, server_session_registered,
login_status_pending, login_status_signed_in, session_file_exists, session_file_hash_matches,
session_file_mode_owner_only_contract, restored_after_restart, server_verified_session,
logout_anonymous, session_file_removed_after_logout, anonymous_after_logout.

## OSWL-05 — missing model guidance and error (`scripts/run_osworld_local_scenario05.py`)

- `PD_MODEL_DIR` 를 없는 폴더로 두고 앱 시작 → `cmd_app_status` `ready:false` + `error`,
  `cmd_search_local` → `error.kind == "not_ready"`.
- `scripts/osworld_local_ui_startup_check.mjs` (Playwright Chromium + dev-server) 로 같은
  상태의 UI 로드 → `#setup` 표시, `#layout` 숨김, 제목 `모델이 필요합니다`,
  `#setupHints` 에 모델 경로와 `PD_MODEL_DIR` 안내. 스크린샷 `oswl05-startup-guidance.png`.

8 checks: app_status_not_ready, app_status_error_present, model_command_not_ready_error,
ui_check_script_ok, ui_setup_screen_visible, ui_title_guides_model, ui_error_text_present,
ui_hints_mention_model_and_env.

## OSWL-06 — UI evaluation submit flow (`scripts/run_osworld_local_scenario06.py`)

premium-discount `apps/core/tests/e2e/ui_e2e.mjs` 의 12단계 Chromium UI 흐름을
dev-server + Playwright Chromium 으로 실행한다 (빈 상태 → 도메인 오류 → 9,000바이트 →
욕설 차단 → 3건 등록 → 지금 확인(등록3·거부1) → 답글(ref) → 검색 → 오프라인 큐 →
재연결 자동 전송 → 새로고침 후 유지 → 다크 테마). `UI E2E OK` + 12 OK steps,
스크린샷 10장(`01-empty.png` … `10-dark.png`).

Windows 적응(시나리오·단언은 동일):
- dev 브라우저는 오버레이 알약 stage 0 으로 부팅 → UI 자체 preview 파라미터 `?stage=2` 로 서랍 열기
- `<details id="composeBox">` 닫힘 → `#composeBox summary` 클릭
- Playwright 설치(`NODE_PATH`), `python3` shim(PATH), `PYTHONUTF8=1`(mock server 로그 UTF-8),
  `PYTHONHOME=C:\Python314`, `PD_DEVICE=cuda`

6 checks: ui_e2e_completed, ui_steps_12, dom_state_transition, reply_ref_and_search,
offline_and_reconnect, screenshot_evidence.

## 재현

```powershell
cd C:\Users\HP\Documents\GitHub\benchmark
$env:PYTHONIOENCODING='utf-8'
python scripts\run_osworld_local_scenario04.py
python scripts\run_osworld_local_scenario05.py
python scripts\run_osworld_local_scenario06.py
```

- 앱 바이너리: `premium-discount\target\debug\premium-discount-app.exe` (CUDA dev, stack 32MB)
- 모델: `C:\Users\HP\bench\models\embeddinggemma-2`
- Playwright: `C:\Users\HP\Documents\GitHub\_pwtools\node_modules` (NODE_PATH)
- `python3` shim: `%TEMP%\pwtools\python3.exe` (C:\Python314\python.exe 복사 + PYTHONHOME)
