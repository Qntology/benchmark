---
doc_id: archive-online-mind2web-local-scenarios-2026-12-22
title: Online-Mind2Web v2 — 로컬 reference trajectory 실행 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# Online-Mind2Web v2 — 로컬 reference trajectory 실행 (2026-12-22)

## 한 줄 결과

- **reviewed 158/158 passed**, score 1.0 — `omwlocal-20261222T120812`.
- `official:false`, `official_score:null`, `scoring_mode:internal_scenario`,
  `trajectory_mode:public_reference_replay`.
- 라이브 웹·WebJudge·gated `osunlp/Online-Mind2Web` trajectory를 쓰지 않았다.
  따라서 공식 리더보드 점수가 아니다.

## 왜 이 트랙인가

기존 상태는 "로컬 trajectory 실행 없음(WebJudge API 키·trajectory 없음 → blocked)"였다.
공식 트랙은 여전히 막혀 있지만, 로컬에서 실행할 수 있는 **공개 reference trajectory**
를 확보해 벤치마크 내용을 실제로 돌렸다.

- task 텍스트·난이도: `suites/online-mind2web/difficulty_catalog.json`
- 수동 검수: `label_audit_v1.json`에서 의미가 달라진 15개를 제외한 **158개**
  (easy 66 / medium 80 / hard 12)
- action sequence: 공개 `osunlp/Mind2Web` `test.zip`
  (revision `17ece8eb89862368edc0cc806acee6fca5163474`, 문서화된 비밀번호 `mind2web`)
- 매칭: `reference_length_matches_v1.json`의 `source_split` +
  `source_annotation_id`로 원본 action을 찾아왔다. 새로 만든 action이 아니다.

## 추출

```powershell
uv --cache-dir .uvcache run --no-project --with remotezip --with ijson `
  python scripts\extract_online_mind2web_reference_trajectories.py
```

- 15개 test split JSON을 스트리밍으로 읽고, 검수 통과 158개의
  `action_reprs`·website·도메인·원본 task·매칭 점수를
  `suites/online-mind2web/reference_trajectories.json`에 고정했다.
- 각 trajectory는 `len(action_reprs) == reference_length`를 검증한다.
- 이 단계만 네트워크를 쓴다. 일반 테스트는 커밋된 JSON만 읽는다.

## 로컬 replay

```powershell
$env:PYTHONPATH = "src"
python scripts\run_online_mind2web_local_scenarios.py
```

`src/benchloop/online_local.py`의 `LocalWebReplay`가 다음을 수행한다.

1. `[tag] target -> CLICK/TYPE/SELECT/HOVER/ENTER[: value]` 문법 파싱
2. 로컬 web state(클릭·입력·선택·hover·enter·URL)에 순차 실행
3. 모든 action 실행, 상태 변화, terminal action 도달 확인
4. 원본 split/annotation id provenance와 공개 human baseline 존재 확인

시나리오당 8개 체크가 모두 통과해야 `passed`다. 결과는
`ledger/task_results.jsonl`에 `suite:online-mind2web`,
`metric:local_reference_replay_pass`, `official:false`로 기록하고,
aggregate는 `ledger/online_mind2web_local_runs.jsonl`에 남긴다.
시나리오 정의는 `suites/online-mind2web/local_scenarios.json`이다.

## 경계

- 실제 사이트를 방문하지 않는다. 로컬 web state model이다.
- WebJudge/GPT-6 Luna를 호출하지 않는다. 공식 채점이 아니다.
- 공개 human baseline은 참고 evidence일 뿐 우리 agent의 성공률이 아니다.
- 공식 트랙은 계속 `blocked_gated_dataset_and_webjudge_key`이며,
  `official_scorer_preflight`는 procedure에 그대로 남아 있다.

## 테스트

- `tests/test_online_mind2web_local.py` — 158 시나리오, 제외 라벨,
  실제 action sequence, easy/medium/hard replay, ledger 무결성.
- 전체 `python -m unittest discover -s tests` 통과.