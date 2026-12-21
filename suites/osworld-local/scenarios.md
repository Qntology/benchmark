# OSWorld-local scenario catalog (draft)

공식 OSWorld 2.1이 아닌 **비공식 로컬 시나리오** 목록. premium-discount `apps/core/tests/e2e/`의 흐름을 시드로 한다.

## 공통 채점 원칙

- 시나리오 = 시작 상태(임시 `PD_DATA_DIR`, 가짜 서버 포트) → 지시/행동 → **결정론적 종료 상태 검사**.
- 결과는 pass/fail. `official:false`, 리더보드 비교 불가.
- 실행 harness는 기존 e2e(`e2e_main.py`, `ui_e2e.mjs`, `ui_login_e2e.mjs`, `ui_model_e2e.mjs`, `tauri_e2e.mjs`)를 재사용한다.
- 모델이 필요한 시나리오는 `EmbeddingGemma`(약 1.5GB)와 빌드된 `premium-discount-app` 바이너리를 요구한다.

## 시나리오

| id | 지시(요약) | 시드 | 종료 상태 검사 | 우선순위 |
| :--- | :--- | :--- | :--- | :---: |
| `OSWL-01` | 평가 문장을 제출하고 등록 상태를 확인하라 | `e2e_main.py` | 정상 문장 `accepted`, 욕설 `blocked`(서버 미전송), sync 후 상태 일관 | 1 |
| `OSWL-02` | 오프라인에서 제출한 평가가 재연결 후 전송되는지 확인하라 | `ui_e2e.mjs` | 대기열 파일 존재 → flush 후 서버 레코드 | 3 |
| `OSWL-03` | 로컬·병합 검색의 순위와 출처를 확인하라 | `e2e_main.py` | top-1 정합, `source` 라벨, remote_error 처리 | 2 |
| `OSWL-04` | QR 로그인 세션을 저장하고 재시작 후 복원하라 | `ui_login_e2e.mjs` | `session.json` 존재·0600, 재로드 후 로그인 유지 | 4 |
| `OSWL-05` | 모델이 없을 때 앱의 안내와 오류를 확인하라 | `tauri_e2e.mjs` A | `not_ready` 오류, UI 안내 문구 | 5 |
| `OSWL-06` | UI에서 평가를 제출하고 목록 상태 변화를 확인하라 | `ui_e2e.mjs` | DOM 상태 전이(제출→검수→등록), 스크린샷 | 6 |
| `OSWL-07` | 실제 Tauri 창에서 IPC와 세션 복원을 확인하라 | `tauri_e2e.mjs` | WebDriver 결과, 명령 왕복 | 7 |

## 실행에 필요한 것 (현재 상태)

- `premium-discount-app` 바이너리 — 빌드 시도 중(Windows MSVC). `zstd-sys` 링크 LNK1104로 1차 실패, TMP 리다이렉트로 재시도.
- `EmbeddingGemma` 모델 — `google/embeddinggemma-2` (public, model.safetensors 1.49GB) 다운로드 중.
- Node/Playwright — `web/desktop/node_modules`·`dist` 존재. Playwright 전역 설치 여부 확인 필요.
