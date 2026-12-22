---
doc_id: archive-osworld-v21-local-scenarios-2026-12-22
title: OSWorld v2.1 — 공개 task 기반 로컬 시나리오 (2026-12-22)
doc_type: archive_log
status: historical_baseline
superseded_by: docs/generated/LEDGER_RUN_SUMMARY.md
authority: historical_snapshot
---

# OSWorld v2.1 — 공개 task 기반 로컬 시나리오 (2026-12-22)

## 한 줄 결과

- **OSW21 로컬 9/9 passed**, score 1.0 — `osw21local-20261222T120038`.
- `official:false`, `official_score:null`, `scoring_mode:internal_scenario`.
- Ubuntu VM, gated `xlangai/osworld_v2_tasks`, gated assets,
  공식 `BaseTask.evaluate()`를 쓰지 않았다. 공식 OSWorld v2.1 점수가 아니다.

## 시나리오 원천

공식 108개 task class는 gated이지만, OSWorld 사이트는 8개 showcase task의
instruction·category·rubric을 공개한다. 또 릴리스에는 108개 task class의
sha256/size manifest가 공개돼 있다.

| 로컬 ID | 공개 v2.1 내용 | 로컬 실행 |
| :--- | :--- | :--- |
| `OSW21-000` | 108 task class hash manifest + 82 offline 분할 | catalog/manifest 대조, showcase 무결성 |
| `OSW21-004` | Meta Chain-of-Thought 슬라이드 서식 | 실제 PPTX 생성·수정, 잠금 슬라이드 해시 보존 |
| `OSW21-008` | NeurIPS/Stanford reimbursement | JSON expense report + 12개 PNG evidence |
| `OSW21-024` | DS-2019 J-1 application | PDF 3종 + JSON form, funding/profile 검증 |
| `OSW21-035` | Slack 구매 승인 + purchase order | 실제 XLSX 읽기/쓰기, 승인 행·보호 행 검증 |
| `OSW21-052` | TravelHub Le Meurice Deluxe Suite | loopback HTTP 예약 플로우, 6개 gate |
| `OSW21-053` | spider video masking | 실제 비압축 AVI 프레임 마스킹, 9 checkpoint |
| `OSW21-098` | DS-160 application | DOCX/PDF/PNG 자료 + loopback HTTP form, 27 fields |
| `OSW21-103` | FreeCAD support bracket | watertight STL solid + feature/dimension 검증 |

showcase metadata는 다음 명령으로 갱신한다(공개 JS만 사용).

```powershell
python scripts\build_osworld_v21_showcase_catalog.py
```

## 실행

```powershell
$env:PYTHONPATH = "src"
python scripts\run_osworld_v21_local_scenarios.py
```

- `suites/osworld/local_scenarios.json` — 9개 시나리오 정의·상태.
- `ledger/osworld_v21_local_runs.jsonl` — aggregate 실행 기록.
- `ledger/task_results.jsonl` — 시나리오별 결과(`suite:osworld-v2.1`,
  `metric:internal_scenario_pass`, `official:false`).
- `ledger/evidence/osworld_v21_local/<run_id>/` — 생성된 PPTX/XLSX/PDF/DOCX/
  PNG/AVI/STL과 `summary.json`.

## 시나리오별 체크 요약

- `OSW21-000`: 108 task ID, task class/sha256/size, 82 offline,
  릴리스 hash manifest 일치, 파일 sha256, 공개 showcase rubric 존재.
- `OSW21-004`: 19 slides, 잠금 17장 byte-identical, title typography/alignment,
  body color, footer·slide number, reference URL 보존.
- `OSW21-008`: report header, 4개 expense/per-diem line, allocation 100%,
  12개 attachment, submitted 상태, PNG evidence.
- `OSW21-024`: admission/passport PDF 해시, profile/visa/funding 필드,
  corrected USD 18,000 deposit, completion/delivery, submitted.
- `OSW21-035`: workbook readable, Sarah Jones/Emily Clark 승인 행,
  Alex Chen protected baseline 불변, extra row 없음.
- `OSW21-052`: ad closed, hotel viewable, checkout viewable/visited,
  hotel=Le Meurice, room=Deluxe Suite.
- `OSW21-053`: AVI openable, 17 frames 보존, 9개 mask checkpoint black,
  mask 밖 배경 픽셀 불변.
- `OSW21-098`: submitted gate + 27개 필드 5개 그룹 일치,
  image/passport/ds2019/docx 원본 존재.
- `OSW21-103`: STL parse, 단일 watertight component, 80×40×60mm bbox,
  체적·profile feature 일치, 불필요 파일 없음.

## 경계

- LibreOffice/PowerPoint/FreeCAD/ffmpeg 대신 `src/benchloop/local_artifacts.py`
  의 최소 PPTX/XLSX/PDF/DOCX/PNG/AVI/STL 구현을 사용한다.
- `OSW21-103`은 FreeCAD `.step` 대신 **로컬 STL analog**다.
  공식 CAD scorer를 실행하지 않는다.
- `OSW21-052`/`OSW21-098`은 외부 인터넷이 아닌 loopback HTTP 앱이다.
- 공식 VM 트랙은 `official_track_status:official_on_hold_vm_required`로 유지한다.

## 테스트

- `tests/test_osworld_v21_local.py` — showcase 내용, 9/9 상태,
  전체 재실행, ledger, artifact round-trip(PPTX/XLSX/AVI/STL).
- 전체 `python -m unittest discover -s tests` 통과.