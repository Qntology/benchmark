# benchmark-loop-harness (private)

비공개 벤치마크 루프 엔지니어링 저장소.
실행 순서: **1) Mind2Web 2 → 2) Online-Mind2Web v2 → 3) OSWorld v2.1 → 4) Minecraft**.

## 확정한 방향 (2026-12-21)

1. **채점은 벤치마크 공식(native) 채점만 사용한다.** 이 저장소는 자체 Tri-Modal Evaluator(L1/L2/L3)를 1차 점수로 쓰지 않는다.
2. 루프 엔지니어링 신호는 **공식 per-task 결과 + 공식 evaluator 출력 + 실행 메타데이터**에서 얻는다.
3. 공식 scorer를 돌리지 않은 숫자는 "공식 점수"라고 부르지 않는다.
4. 내부 점수(Tri-Modal)가 필요하면 보조 진단으로만 붙인다(primary 아님).
5. 하드웨어 요구는 **벤치마크 환경 자체**가 결정한다. 내부 채점을 빼도 줄지 않는다 (아래 표).

## 하드웨어 요구 — 내부 채점을 빼도 그대로

| suite | 벤치마크 자체 요구(설계 문서 기준) | 이 노트북 (7.3GB RAM / RTX 3050 4GB) |
| :--- | :--- | :--- |
| Mind2Web 2 | 4 vCPU·8–16GB, patchright 캐시, LLM 심판 | dev 10과제 정도만 가능. 공식 130과제는 dataset 접근·LLM 필요 |
| Online-Mind2Web v2 | 최소 4 vCPU·16GB, 8워커 16 vCPU·32GB, 라이브 웹, WebJudge(VLM) | 최소 사양 미달 |
| OSWorld v2.1 | 최소 12 vCPU·28–32GB, 8워커 40–48 vCPU·56–64GB, KVM/Docker | 불가 → 원격 Linux/AWS 필요 |
| Minecraft | 환경 어댑터 의존 (설계만) | 미정 |

즉, "내부 채점 제거"로 줄어드는 것은 LLM 심판 호출·내부 Rust 테스트 정도이고 **VM/브라우저 롤아웃 비용은 그대로**다. 공식 scorer도 Mind2Web 2·Online-Mind2Web은 LLM 심판을 쓴다.

## 현재 상태 (2026-12-21)

- WSL2 Ubuntu 26.04.1 (WSL 3.0.5). `.wslconfig`: `networkingMode=mirrored`, `dnsTunneling=true`, `autoProxy=true`, `memory=5GB`.
- WSL: uv 0.14.0. `~/bench/Mind2Web-2` clone @ `1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee`; `uv sync` 완료; patchright Chromium 설치.
- `osunlp/Mind2Web-2` HF dataset: `gated=auto`, 무인증 401 → dev eval script 10개만 있고 task CSV/전체 130과제 스크립트 없음.
- LLM API 키 없음. Ollama 미설치. (자체 런타임 검토는 `docs/자체 LLM 런타임·SDS 하이브리드 벤치마크 적용 검토.md` 참조.)
- Online-Mind2Web v2 / OSWorld v2.1 / Minecraft: 미착수.

## 구조

| 경로 | 내용 |
| :--- | :--- |
| `docs/` | 설계 문서 스냅샷(원본: `benchmark/`) |
| `suites/<name>/manifest.json` | 핀·상태·채점 모드 |
| `suites/<name>/README.md` | 진행 메모·다음 작업 |
| `contracts/` | 루프 카드 스키마(제안) |
| `ledger/` | 루프 카드 원장(`loop_cards.jsonl`)·설정 로그 |
| `scripts/` | WSL 셋업·재현 스크립트 |

## 빠른 시작 (WSL)

```powershell
wsl -d Ubuntu -- bash -lc 'cd ~/bench/Mind2Web-2 && ~/.local/bin/uv run python run_eval.py --help'
```

환경 재현은 `scripts/README.md` 참조.
