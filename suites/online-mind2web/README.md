# Online-Mind2Web v2 — order 2

## 상태 (2026-12-22)

- 공식 트랙: clone/pin 완료(`1a8db93`), WebJudge 등록. 라이브 trajectory·
  `OPENAI_API_KEY`·gated dataset이 없어 공식 점수는 여전히 없음.
- **로컬 트랙: reviewed 158/158 passed** (`omwlocal-20261222T120812`,
  `official:false`, `public_reference_replay`). 상세
  `docs/archive/runs_2026_12/ONLINE_MIND2WEB_LOCAL_SCENARIOS_2026-12-22.md`.
- upstream: `https://github.com/OSU-NLP-Group/Online-Mind2Web`
- dataset: HF `osunlp/Online-Mind2Web` (gated; 로컬은 공개 Mind2Web reference 사용)

## 설계 문서 기준 요구

- Python 3.11, Playwright/patchright, 라이브 웹(클린 IP)
- 최소 4 vCPU·16GB, 8워커 16 vCPU·32GB (+WebJudge-7B 시 24GB GPU)
- 산출: `<task_id>/result.json` (schema_version `online-mind2web-v2`) + `trajectory/*.png`
- 채점: WebJudge 3단계 (`--mode WebJudge_Online_Mind2Web_eval --score_threshold 3`)

## 다음

1. clone + commit pin
2. HF 데이터셋 커밋 SHA + 300 task_id 매니페스트 해시 박제
3. 에이전트 롤아웃 브리지 + 공식 WebJudge
4. `unscored_env_error` 분리 규칙 적용

## 로컬 reference trajectory (2026-12-22)

- `suites/online-mind2web/reference_trajectories.json` — 공개 Mind2Web
  `test.zip`에서 추출한 reviewed 158개 실제 action sequence.
- `suites/online-mind2web/local_scenarios.json` — 158개 시나리오, 모두 passed.
- `scripts/run_online_mind2web_local_scenarios.py` — 결정론적 로컬 web state
  replay. `ledger/online_mind2web_local_runs.jsonl`·`task_results.jsonl` 기록.
- 추출 재현: `uv --cache-dir .uvcache run --no-project --with remotezip
  --with ijson python scripts/extract_online_mind2web_reference_trajectories.py`.
- 공식 WebJudge/라이브 웹이 아니며 `official_score:null`이다.

## 난이도 보정 (2026-12-22)

- 공식 기준: human reference length easy ≤5 / medium 6–10 / hard ≥11,
  분포 83/143/74.
- 공개 Mind2Web train/test action sequence 매칭으로 173과제 reference length 복원
  (easy 70 / medium 83 / hard 20). live update task는 제외.
- tier별 baseline 성공률을 공식 83:143:74로 가중 replay하면 공개 리더보드와
  평균 2.59pp 차이. 난이도 분포를 유지한 로컬 테스트가 가능하다.
- 상세: `docs/archive/plans_and_snapshots/LOCAL_DIFFICULTY_CALIBRATION.md`, `difficulty_catalog.json`,
  `baseline_outcomes.json`.
- 나머지 127과제는 난이도 미상(`null`)이며 공식 점수를 만들지 않는다.
