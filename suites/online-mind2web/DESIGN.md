# Online-Mind2Web v2 — 설계 (official, no VM)

## 목표

리더보드 목적. VM 없이 라이브 브라우저 + 공식 WebJudge로 채점한다.

## 벤치마크

- 300개 라이브 웹 과제(136 사이트). `online-mind2web-v2` 제출 스키마.
- 산출: `<task_id>/result.json` + `trajectory/*.png` (action, thought, screenshot, url).
- 채점: WebJudge 3단계(`--mode WebJudge_Online_Mind2Web_eval --score_threshold 3`).
- 데이터: HF `osunlp/Online-Mind2Web` (커밋 SHA는 받을 때 박제).

## 요구·위험

- 최소 4 vCPU·16GB, 8워커 16 vCPU·32GB(설계 문서). 이 노트북 7.3GB → 최소 사양 미달.
- 라이브 웹·CAPTCHA → `unscored_env_error` 분리.
- WebJudge는 VLM 필요.

## 루프

1. repo clone·commit pin → HF 커밋 SHA + 300 task_id 매니페스트 해시.
2. 브라우저 롤아웃 브리지 → result.json.
3. 공식 WebJudge → per-task 결과 → 실패 귀인 → 레버 선택 → ledger.

## 차단요인

- 아직 clone·데이터 pin 없음.
- 라이브 웹 + VLM 심판 + 16GB 권장 사양.
