# Setup log

- 2026-12-21 — WSL2 Ubuntu 26.04.1 확인(WSL 3.0.5), 기본 NAT 네트워크가 외부 연결 실패 → `.wslconfig`에 `networkingMode=mirrored`, `dnsTunneling=true`, `autoProxy=true`, `memory=5GB` 설정 후 GitHub 200 확인.
- 2026-12-21 — WSL에 uv 0.14.0 설치. `~/bench/Mind2Web-2` clone @ `1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee`. `uv sync`, `uv run patchright install chromium` 완료.
- 2026-12-21 — HF dataset `osunlp/Mind2Web-2` 메타 확인: `gated=auto`, sha `54f5b2546c30b86812d9564f4800c0c6f77deb45`. 파일 다운로드 401.
- 2026-12-21 — LLM API 키 없음 확인. Ollama 설치 시도는 사용자 중단으로 미완료(설치 안 됨).
- 2026-12-21 — 비공개 저장소 `Qntology/benchmark` 생성·스캐폴드 푸시.
- 2026-12-21 — 저장소 URL을 `https://github.com/Qntology/benchmark`로 이전(origin 변경, main push). 이전 임시 저장소 `Qntology/benchmark-loop-harness`는 남아 있음.
- 2026-12-21 — 로컬 폴더명을 `benchmark-loop-harness` → `benchmark`로 변경(원본 설계 문서 폴더는 `_benchmark`). 빌드 로그 파일 핸들 때문에 rename이 막혀 진행 중이던 cargo 빌드를 중단 후 재개.
