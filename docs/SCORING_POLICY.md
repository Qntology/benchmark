# Scoring Policy — native official only

2026-12-21 확정. 이 저장소의 1차 점수는 **벤치마크 공식 scorer의 출력**뿐이다.

## 규칙

1. **Primary = official native scorer.** 자체 Tri-Modal Evaluator(L1 상태·L2 루브릭·L3 심판)는 primary score가 아니다.
2. 공식 scorer를 돌리지 않은 숫자는 "공식 점수"라고 부르지 않는다.
3. 내부 신호(Tri-Modal, route_marks_v2 등)를 쓰려면 **보조 진단**으로만 기록한다.
4. 루프 엔지니어링의 신호는 공식 per-task 결과 + 공식 evaluator의 세부 출력 + 실행 메타데이터(스텝 수·시간·env error)에서 얻는다.
5. official 트랙 `manifest.json`의 `scoring_mode`는 `native_official`이다. 예외: OSWorld 2.1은 비공식 로컬 시나리오(`suites/osworld-local`, `official:false`, `scoring_mode: internal_scenario`)로 진행한다.
6. 로컬 LLM 심판(예: logis-llm Qwen3.5)으로 평가한 결과는 `local_judge_dev`로 라벨링하며 공식 점수와 섞지 않는다.

## 벤치마크별 official scorer

| suite | official scorer | 비고 |
| :--- | :--- | :--- |
| Mind2Web 2 | `run_eval.py` → `eval_scripts/*` VerificationNode + Agent-as-a-Judge | `eval_runner.py:144`가 모델 `o4-mini` 하드코딩 → 설정값으로 바꾸거나 alias 어댑터 필요 |
| Online-Mind2Web v2 | `script/eval.sh` → `src/run.py --mode WebJudge_Online_Mind2Web_eval` | WebJudge (VLM), threshold 3, 최대 50장 |
| OSWorld v2.1 | `BaseTask.evaluate()` (Python) | 대부분 결정론, 일부 시맨틱 과제만 LLM |
| Minecraft | 프로그램적 L1(마일스톤·상태) | 설계만; MC-01..12 not_claimed |

## 비공식 트랙 (OSWorld 2.1 local)

- `suites/osworld-local/`는 OSWorld 2.1 공식 task/VM/evaluator를 쓰지 않는다. `official:false`, `scoring_mode: internal_scenario`.
- premium-discount 어플리케이션 로직(`apps/core`·`apps/desktop`)의 e2e 시나리오를 OSWorld 스타일 task로 재구성하고, 자체 결정론적 상태 검사로 채점한다.
- 결과는 "OSWorld 2.1 점수"가 아니며 리더보드와 비교하지 않는다.

## 증거 요구

공식 점수를 주장하려면 다음을 함께 남긴다:

- 실행 명령과 사용한 manifest/freeze 해시
- 공식 scorer가 만든 원본 결과 파일(경로·해시)
- per-task 점수 표와 aggregate
- env error(`unscored_env_error`)의 별도 집계

## 하드웨어

내부 채점을 빼도 벤치마크 환경 요구는 그대로다(루트 `README.md` 표 참조). OSWorld는 KVM VM, Online-Mind2Web은 라이브 브라우저+VLM, Mind2Web 2는 캐시+LLM 심판이 필요하다.
