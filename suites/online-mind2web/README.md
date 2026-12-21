# Online-Mind2Web v2 — order 2

## 상태 (2026-12-21)

- 미착수. 저장소 clone·데이터 pin·실행 없음.
- upstream: `https://github.com/OSU-NLP-Group/Online-Mind2Web`
- dataset: HF `osunlp/Online-Mind2Web` (커밋 SHA는 받을 때 박제)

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
