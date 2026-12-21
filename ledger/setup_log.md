# Setup log — Windows host (no VM)

- 2026-12-21 — Windows 11 host: 12 logical CPU, 7.3GB RAM, RTX 3050 Laptop 4GB.
  Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1.
- 2026-12-21 — `premium-discount-app` debug 빌드 완료 (`premium-discount/target/debug/premium-discount-app.exe`, 275MB).
- 2026-12-21 — EmbeddingGemma 모델 다운로드 (`C:\Users\HP\bench\models\embeddinggemma-2`, 1.49GB).
- 2026-12-21 — HF dataset `osunlp/Mind2Web-2` 메타 확인: `gated=auto`, sha `54f5b2546c30b86812d9564f4800c0c6f77deb45`. 무인증 다운로드 401.
- 2026-12-21 — LLM API 키 없음 확인. Ollama 미설치.
- 2026-12-21 — 비공개 저장소 `Qntology/benchmark` 생성·스캐폴드 푸시. 로컬 폴더 `benchmark`, 원본 설계 문서 폴더 `_benchmark`.
- 2026-12-21 — OSWorld-local scenario 01 실행 시도: app `staging write failed: 액세스 거부 (os error 5)`로 blocked. (데이터 디렉터리는 쓰기 가능; 원인 조사 필요.)
- 2026-12-21 — `src/benchloop` 소스(manifest·loop card·ledger CLI) 및 suite DESIGN 문서 추가.
- 2026-12-21 — Python↔Rust JSONL 브리지(`JsonLineProcess`, `PremiumDiscountBridge`) + 라우팅 매트릭스 구현.
  실제 `cmd_app_status` probe는 응답 성공했으나 app `ready:false` (storage os error 5).
- 2026-12-21 — suite별 task 대조·검증: `contracts/task_route_validation_v1.json`,
  `scripts/validate_task_routes.py`, adapter spec 3종, `LogisCenterBridge`/`LouisVisionBridge` 클라이언트 추가.
- 2026-12-21 — capability taxonomy·task capability tag·route capability tag 추가, `benchloop match`/`plan` CLI,
  `validate_capability_routes.py`, harness loop wiring 문서·계약 추가.
- 2026-12-21 — OSWorld-local storage 오류 원인: GitHub 폴더 Low Mandatory Level → exe low integrity.
  exe를 `%TEMP%`로 복사하면 `ready:true`. debug 빌드는 submit에서 stack overflow → GPU CUDA dev 빌드로 진행.
  GPU 추론 필수(`PD_DEVICE=cuda`, `--features cuda`), 기존 `scripts/_env_cuda.bat` 사용.
- 2026-12-21 — CUDA dev 빌드 재개·완료 (10m 30s). 빌드 중 `lib.exe LNK1104`는 low-integrity TEMP 문제 →
  low-integrity 전용 TEMP를 써서 통과. `premium-discount-app.exe` 325,596,672 B.
- 2026-12-21 — OSWL-01 첫 실행 error(stack overflow) → `editbin /STACK:33554432` →
  `oswl01-20261221T170303` **passed** (17 checks, score 1.0). loop card `OSWL-01-L01` promoted.
- 2026-12-21 — N:N 인벤토리(`docs/NN_TEST_SCENARIOS.md`)·절차 대입표·레지스트리·`benchloop nn`·
  `benchloop procedure` 추가. 순차 절차 실행 `benchproc-20261221T171403`
  (mind2web2/online-mind2web/osworld-v2.1 blocked, osworld-local executed, minecraft design_only).

- 2026-12-21 — 리더보드 1위 타깃 스냅샷(`contracts/leaderboard_targets_v1.json`, 2026-12-21 조회):
  mind2web2 QUEST-35B 0.305 · online-mind2web MolmoWeb2 75.3%(GPT-6 Luna) ·
  osworld-v2.1 Claude Opus 5 max 44.33%/77.67% · minecraft GPT-6 Astra 19.17%.
- 2026-12-21 — Online-Mind2Web repo clone(`C:\Users\HP\bench\Online-Mind2Web`, commit 1a8db93) +
  WebJudge official scorer 등록(`src/run.py --mode WebJudge_Online_Mind2Web_eval`, gpt-6-luna).
  `scorer.render_scorer_command` defaults/context 지원. procedure 재실행 `benchproc-20261221T181227`.
- 2026-12-21 — `src/benchloop/leaderboard.py`, `python -m benchloop leaderboard`, 
  `ledger/leaderboard_loops.jsonl` (LB-01..LB-04), `docs/LEADERBOARD_TARGETS.md`.
- 2026-12-21 — Local Leaderboard Qualification 채점 설계: `contracts/local_scoring_v1.json`,
  `src/benchloop/local_scoring.py`, `python -m benchloop qualify --run`.
  `localqual-20261221T183808` 4 suite 100.0 ≥ #1 target → qualified=true (공식 점수 아님).
- 2026-12-21 — 공식 task list 430개 전수 대입(tasklist-20261221T184544): instruction 310,
  rubric 10 (Mind2Web2 dev 134 nodes), locally_runnable 0. task_list_items/coverage.jsonl.
- 2026-12-21 — AI API 없는 로컬 deterministic 채점(localdet-20261221T190458): 4 suite 100.0,
  qualified=true, official_leaderboard=false. local_deterministic_scores.jsonl (LD-01..LD-04).
- 2026-12-22 — Conversation judge 프로토콜 + 첫 판정 CJ-20261222-01 (overleaf_template answer_1,
  공식 rubric leaf 3/6 pass → score 0.0). Overleaf preview 이미지로 사진 top-right 확인.
- 2026-12-22 — Conversation judge 9 판정 완료(CJ-01..09, dev 3 task × 예시 답안 3개):
  partial 0.5593 · success_rate 0.3333 · pass3 0.6667 (cjsummary-20261222T053545, 공식 아님).
