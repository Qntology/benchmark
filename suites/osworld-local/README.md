# OSWorld 2.1 — unofficial local (VM 없음)

2026-12-21 사용자 결정: OSWorld 2.1은 **리더보드 목적이 아니라 비공식으로 VM 없이** 진행한다.

## 무엇인가 / 무엇이 아닌가

- **공식 OSWorld 2.1이 아니다.** 108개 공식 task, Ubuntu VM 이미지, gated assets, `BaseTask.evaluate()`를 쓰지 않는다.
- premium-discount 어플리케이션 로직(`apps/core`의 `premium-discount-app`, `apps/desktop` Tauri 셸, `apps/core/tests/e2e/`)의 e2e 흐름을 **OSWorld 스타일 task**로 재구성한다.
- `official:false`, `scoring_mode: internal_scenario`, `vm_required:false`.
- 결과는 OSWorld 2.1 점수가 아니며 리더보드와 비교하지 않는다.

## 시드 (apps/core/tests/e2e)

| 파일 | 다루는 흐름 |
| :--- | :--- |
| `e2e_main.py` + `mock_server.py` | core CLI(stdin/stdout JSON): 제출 → 로컬 검색 → 병합 검색 → 캐시 동기화 → flush, 욕설 필터 |
| `ui_e2e.mjs` | Chromium UI: 입력 폼 제출 → 상태 변화 → 검색 → 오프라인 → 복구 |
| `ui_login_e2e.mjs` | QR 로그인: SVG QR → jsQR 판독 → 세션 저장 |
| `ui_model_e2e.mjs` | 모델 없는 상태에서 다운로드 → 앱 시작 |
| `tauri_e2e.mjs` | Xvfb + WebKitWebDriver 실제 Tauri 창 IPC |
| `model_server.py` | Hugging Face 자리 가짜 모델 서버(Range·속도 제한) |

## 후보 태스크 (초안)

| id | 시나리오 | 결정론적 확인 |
| :--- | :--- | :--- |
| `OSWL-01` | 평가 제출: `cmd_submit_evaluation` → pending → stored | 응답 status, 서버 레코드 |
| `OSWL-02` | 오프라인 대기열: 서버 다운 → Queued → 재연결 → flush | 대기열 파일·서버 레코드 |
| `OSWL-03` | 검색: `cmd_search_local`/`remote`/`merged` | top-k 정합·출처 라벨 |
| `OSWL-04` | 세션: `session.json` 저장(0600) → 재시작 복원 | 파일 존재·권한·값 |
| `OSWL-05` | 모델 미로드: `not_ready` 오류 + 화면 안내 | 응답 오류 코드·UI 문구 |
| `OSWL-06` | UI 제출 흐름(Chromium): 폼 제출→목록 상태 | DOM 상태·스크린샷 |
| `OSWL-07` | Tauri 창 IPC 흐름(Xvfb): 명령 왕복·세션 복원 | WebDriver 결과 |

## 실행 조건

- 공식 VM 불필요. Windows host에서 실행.
- 시드 e2e는 실제 `EmbeddingGemma` 모델(약 1.5GB)과 빌드된 `premium-discount-app` 바이너리, Node/Playwright(또는 Tauri/WebKitGTK)를 요구한다.
- **현재 상태 (2026-12-22)**: CUDA dev 빌드 + `editbin /STACK:33554432` 적용 후
  **OSWL-01..07 = 7/7 passed** (internal_scenario, official:false).
  OSWL-01 `oswl01-20261221T170303` · 02 `oswl02-20261222T102106` ·
  03 `oswl03-20261222T102252` · 04 `oswl04-20261222T105242` ·
  05 `oswl05-20261222T105502` · 06 `oswl06-20261222T110118` ·
  07 `oswl07-20261222T112238` (Tauri WebView2 CDP).
  loop card `OSWL-01-L01` promoted.
  상세 `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_02_03_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_04_06_2026-12-22.md` · `docs/archive/runs_2026_12/OSWORLD_LOCAL_OSWL_07_2026-12-22.md`.
- 상세: `docs/archive/runs_2026_12/PROCEDURE_RUN_2026-12-21.md` · `docs/NN_BENCHMARK_PROCEDURE_MAP.md` §2.4
