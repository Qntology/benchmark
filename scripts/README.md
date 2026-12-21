# scripts — Windows PowerShell

모든 실행은 Windows host에서 한다.

## Mind2Web 2 dev 환경

```powershell
pwsh -File scripts/setup_mind2web2.ps1
```

- 클론 위치: `%USERPROFILE%\bench\Mind2Web-2`
- `uv sync`, `uv run patchright install chromium` 수행
- HF dataset `osunlp/Mind2Web-2`는 gated → HF 토큰이 없으면 dev eval script 10개만 사용 가능

## 현재 host 도구

- Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1
- EmbeddingGemma 모델: `C:\Users\HP\bench\models\embeddinggemma-2`
- premium-discount-app (debug): `..\premium-discount\target\debug\premium-discount-app.exe`

## N:N · 순차 절차

```powershell
python scripts\build_nn_scenario_registry.py   # contracts/nn_scenario_registry_v1.json 재생성
python scripts\run_benchmark_procedures.py     # 4+1 suite 순차 precondition 실행 → ledger/procedure_runs.jsonl
```

- `build_nn_scenario_registry.py` — 세 프로젝트의 N:N 계약·시나리오에서 레지스트리를 만든다.
- `run_benchmark_procedures.py` — manifest → catalog → capability → scorer preflight →
  suite별 runtime precondition. blocked는 이유를 남기고 점수를 만들지 않는다.
- `run_leaderboard_loops.py` — 리더보드 1위 타깃 대비 gap을 `ledger/leaderboard_loops.jsonl`에 기록.
- `run_local_qualification.py` — 로컬 리더보드 자격 채점(공식 아님) → `ledger/local_qualifications.jsonl`.
- `run_task_list_coverage.py` — 공식 task 430개 전수 대입 → `ledger/task_list_items.jsonl`·`task_list_coverage.jsonl`.
- `run_local_deterministic_scoring.py` — AI API 없는 deterministic 체크포인트 채점 → `ledger/local_deterministic_scores.jsonl`.
- OSWorld-local 실행: `python scripts\run_osworld_local_scenario01.py --device cuda`.
- 검증: `python -m benchloop nn verify`, `python -m benchloop procedure`.
