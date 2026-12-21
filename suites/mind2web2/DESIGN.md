# Mind2Web 2 — 설계 (official, no VM)

## 목표

리더보드 목적. VM 없이 공식 `run_eval.py`·`eval_scripts/*`로 채점한다.

## 벤치마크

- 130개 심층 검색 과제(비공개 120 + 공개 dev 10). dev eval script 10개는 repo에 존재.
- 답변: `answers/<agent_name>/<task_id>/answer_1.md` (Pass@3면 answer_2/3).
- 채점: Agent-as-a-Judge(VerificationNode, Gate-then-Average).
- upstream: `OSU-NLP-Group/Mind2Web-2` @ `1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee`.
- dataset: HF `osunlp/Mind2Web-2` @ `54f5b2546c30b86812d9564f4800c0c6f77deb45`, gated(auto), 무인증 401.

## 실행 (공식)

```powershell
cd $env:USERPROFILE\bench\Mind2Web-2
uv run python run_eval.py --agent_name pd_local --task_id buy_monitor
```

- `run_eval.py`는 `LLMClient(provider="openai")`를 사용하고 `eval_runner.py:144`에서 모델 `o4-mini`를 넘긴다.
- 공식 평가: `OPENAI_API_KEY` 필요. 로컬 심판은 `OPENAI_BASE_URL` + 모델명 설정 변경(별도 라벨).

## 루프

1. dev 10과제로 official eval runner 동작 확인(예: example answers).
2. 답변 에이전트(검색→수집→인용 답변) 구성 → per-task 점수 기록.
3. 실패 node 분석 → 레버(LE-03 문서 천공, LE-04 검색, LE-05 루브릭, LE-09 심판, LE-12 답변 스캐폴드) 선택.
4. 게이트 통과 시 loop card·ledger 기록.

## 차단요인

- HF dataset gated(401) → dev 10 외 전체 task 스크립트·task CSV 없음.
- LLM API 키 없음 → 로컬 심판/에이전트 어댑터 필요.
- Windows host에서 repo 재셋업 필요(`scripts/setup_mind2web2.ps1`).
