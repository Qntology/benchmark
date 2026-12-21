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
