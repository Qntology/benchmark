# OSWorld-local — 비공식 로컬 시나리오 설계 (official:false, no VM)

## 목적

OSWorld 2.1 공식 task·VM·`BaseTask.evaluate()`를 쓰지 않는다.
premium-discount 어플리케이션 로직(`apps/core`·`apps/desktop`)의 e2e 흐름을 OSWorld 스타일 시나리오로 재구성해 **비공식**으로 채점한다.

## 시나리오

- 기계 판독 목록: `scenarios.json` (7개: OSWL-01..07).
- 서술 목록: `scenarios.md`.
- 시드: `premium-discount/apps/core/tests/e2e/` (`e2e_main.py`, `ui_e2e.mjs`, `ui_login_e2e.mjs`, `ui_model_e2e.mjs`, `tauri_e2e.mjs`, `mock_server.py`).

## 채점

- 시나리오별 결정론적 종료 상태 검사(pass/fail).
- `official:false`, `scoring_mode: internal_scenario`.
- 결과는 OSWorld 2.1 점수가 아니며 리더보드와 비교하지 않는다.

## 실행에 필요한 것

- `premium-discount-app` debug 바이너리: `..\premium-discount\target\debug\premium-discount-app.exe` (빌드 완료).
- EmbeddingGemma 모델: `C:\Users\HP\bench\models\embeddinggemma-2` (다운로드 완료).
- Node/Playwright: `web/desktop/node_modules`·`dist` 존재, Playwright 전역 설치는 미확인.

## 현재 차단요인

- `OSWL-01` 실행 시 app `staging write failed: 액세스 거부 (os error 5)` (데이터 디렉터리 수동 쓰기는 가능) → 원인 조사 필요.
- VM 사용하지 않음.

## 루프

1. OSWL-01 스모크 → pass/fail 기록.
2. 실패 시 귀인(owner_layer) → 레버 선택 → 수정 → 재시도.
3. 통과 시 loop card·ledger 기록.
