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

## 난이도 보정 (2026-12-22)

- 공식 130과제 평균 rubric 복잡도: total 50 / leaf 34 / depth 4.
- 공개 dev 9개 정상 스크립트 평균은 36.44 / 24.22 / 3.00이라 그대로 쓰면 쉽다.
- 구조 프로브로 `ad_patent`·`animation_movies`·`llava_commit`·`nyc_sport_event`
  4과제를 선택하면 52.25 / 33.50 / 3.75로 공식 평균의 ±10% 이내다.
- `buy_monitor`는 upstream 스크립트 `TypeError`로 프로브 실패 → 제외·기록.
- 답안/LLM judge가 없으므로 이 보정은 실행 점수가 아니라 테스트 구성 난이도다.
  `rubric_complexity.json`, `docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md` 참조.
