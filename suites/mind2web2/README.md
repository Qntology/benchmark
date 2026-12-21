# Mind2Web 2 — order 1

## 상태 (2026-12-21)

- 저장소: `~/bench/Mind2Web-2` @ `1fcbfda98bf5c669daa2ed0a27f1d2f2499475ee` (2026-02-17)
- `uv sync` 완료 (Python 3.14.4 via uv), `uv run patchright install chromium` 완료
- `eval_scripts/dev_set/` 10개 스크립트 존재, `answers/example/` 3개 과제(9파일) 존재
- HF dataset `osunlp/Mind2Web-2` @ `54f5b2546c30b86812d9564f4800c0c6f77deb45`: **gated(auto), 무인증 401** → task CSV·전체 130개 스크립트 없음
- LLM API 키 없음; 로컬 심판 어댑터 미구축

## 실행 (공식)

```bash
cd ~/bench/Mind2Web-2
uv run python run_eval.py --agent_name <agent_name> --task_id yu_lineage
```

- `run_eval.py`는 `LLMClient(provider="openai")`를 만들고 `eval_runner.py:144`에서 모델 `o4-mini`를 넘긴다.
- 공식 평가를 돌리려면 `OPENAI_API_KEY`(또는 Azure/Bedrock)가 필요하다.
- 로컬 LLM 심판을 쓰려면 `OPENAI_BASE_URL`을 어댑터로 두고 모델명을 설정값으로 바꿔야 한다 → 결과는 `local_judge_dev` 라벨.

## 다음

1. HF token/약관 동의로 dataset 접근 (또는 사용자 제공)
2. 공식 심판 API 키 확보 또는 `logis-bench-serve` 어댑터
3. dev 10과제용 에이전트 답변 생성 → 공식 scorer baseline
