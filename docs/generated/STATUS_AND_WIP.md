# STATUS AND WIP (generated)

> 2026-12-21~23의 원장만 보여 주는 기록이다. **지금의 상태는 `python scripts/loop.py next`와 `loops/*.json`이 답한다**([HARNESS.md](../../HARNESS.md) 11장).

Generated at: `2026-12-26T12:42:54.528063+00:00`.
source_ledger_tip_sha256: 905d02549a96679735d37d3d9bca09c84bed0c744cd7f126056d545302d1c115

이 문서는 `python -m benchloop render-docs`가 생성한다. 수동 편집하지 않는다.

## Suite status

| suite | manifest status | official | scoring mode | latest local outcome |
| :--- | :--- | :--- | :--- | :--- |
| mind2web2 | local_subset_target_met | True | native_official | local_subset_target_met |
| minecraft | local_sim_implemented | True | native_official | local_sim_executed |
| online-mind2web | local_scenarios_passed | True | native_official | local_scenarios_executed |
| osworld-v2.1 | local_scenarios_passed | True | native_official | local_scenarios_executed |
| osworld-local | local_scenarios_passed | False | internal_scenario | executed |

## Latest procedure

- run_id: `benchproc-20261222T194413`
- all_local_tracks_passed: `True`

## Local run ledgers

| ledger | records | latest run_id |
| :--- | ---: | :--- |
| `online_mind2web_local_runs.jsonl` | 3 | omwlocal-20261222T120812 |
| `osworld_v21_local_runs.jsonl` | 2 | osw21local-20261223T072436 |
| `minecraft_local_runs.jsonl` | 2 | mclike-local-20261222T005216 |
| `local_benchmark_runs.jsonl` | 1 | mw2local-20261221T223320 |
| `local_judge_runs.jsonl` | 0 | - |
| `run_events.jsonl` | 45 | oswl03-20261223T154120 |
