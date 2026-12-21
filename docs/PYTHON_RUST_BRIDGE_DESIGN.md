# Python ↔ Rust 브리지 설계 (`benchbridge_v1`)

## 1. 경계

```
Python (benchloop)                                  Rust
──────────────────────────────────────────────────────────────────
task catalog / suite manifest                       premium-discount-app
scenario runner / official scorer subprocess  ──JSONL──►  logis-center adapter (planned)
loop card / ledger                                   louis-vision adapter (planned)
```

- **Python이 오케스트레이션과 공식 채점을 소유한다.** 공식 점수는 upstream Python
  harness가 낸다.
- **Rust는 capability provider**다. 프로세스를 새로 띄우고 JSONL로 요청한다.
- 대용량 산출물(answers, 스크린샷, trajectory)은 파일로 주고받는다.
- PyO3/FFI는 쓰지 않는다. 빌드·ABI·스레드 결합을 피하고, 타임아웃·로그·격리를 쉽게 한다.

## 2. `benchbridge_v1` 프로토콜

한 줄 = JSON 객체 하나. UTF-8. **stdout은 프로토콜 전용, 로그는 stderr.**

요청:

```json
{"id": 1, "cmd": "cmd_submit_evaluation", "args": {"text": "...", "cc": "example.com"}}
```

응답(성공):

```json
{"id": 1, "ok": true, "result": {"status": "accepted"}}
```

응답(실패):

```json
{"id": 2, "ok": false, "error": {"kind": "storage", "message": "..."}}
```

- `id`: Python이 단조 증가 정수로 발급. 응답 id가 다르면 무시(지연 응답 방어).
- `cmd`/`args`: Rust 앱의 기존 명령 체계를 그대로 쓴다.
- 호출마다 timeout(기본 300초)을 둔다. timeout 시 그 호출은 실패로 기록.
- `close()`는 stdin을 닫고, 제한 시간 안에 끝나지 않으면 terminate → kill.
- stderr는 백그라운드 스레드로 계속 수집 (`stderr_lines`, `stderr_text`).
- **자동 재시도 없음.** 평가에서는 동일 호출을 조용히 반복하지 않는다.

## 3. 구현된 Python API

`src/benchloop/bridge/process.py`

```python
from benchloop.bridge.process import JsonLineProcess

proc = JsonLineProcess(["premium-discount-app.exe"], env=env).start()
try:
    response = proc.call("cmd_app_status", {}, timeout=120)
finally:
    proc.close()
```

`src/benchloop/bridge/premium_discount.py`

```python
from benchloop.bridge.premium_discount import PremiumDiscountBridge

bridge = PremiumDiscountBridge(
    model_dir=r"C:\Users\HP\bench\models\embeddinggemma-2",
    data_dir=r"C:\Users\HP\bench\osworld-local\data",
    server_url="http://127.0.0.1:18787",
).start()
try:
    print(bridge.app_status())
    print(bridge.submit_evaluation("배송이 빨라요", "example.com"))
    print(bridge.search_local("배송", top_k=3))
finally:
    bridge.close()
```

환경 변수는 `PD_MODEL_DIR`·`PD_DATA_DIR`·`PD_SERVER_URL`를 자동 설정한다.

| bridge method | Rust command | 용도 |
| :--- | :--- | :--- |
| `app_status()` | `cmd_app_status` | 준비 상태 확인 |
| `submit_evaluation(text, cc, bcc)` | `cmd_submit_evaluation` | 평가 제출 |
| `search_local(query, top_k)` | `cmd_search_local` | 로컬 검색 |
| `search_merged(query, top_k)` | `cmd_search_merged` | 병합 검색 |
| `sync_cache(since)` | `cmd_sync_cache` | 캐시 동기화 |
| `flush_outbox()` | `cmd_flush_outbox` | 오프라인 큐 flush |

## 4. 라우팅 매트릭스

`contracts/project_routing_v1.json`

```json
{
  "id": "OSWL-RUST-01",
  "project": "premium-discount",
  "role": "app_under_test",
  "lever_ids": ["LE-12"],
  "owner_layer": "ACT",
  "interface": "jsonl_stdin",
  "status": "implemented"
}
```

- `project`: `premium-discount` | `louis-vision` | `logis-center` | `benchloop` | `upstream-python`
- `status`: `implemented` | `implemented_shared_dependency` | `planned` | `blocked_gated` | `design_only`
- 조회:

```powershell
python -m benchloop routes osworld-local
python -m benchloop routes --lever LE-04
python -m benchloop routes mind2web2
```

## 5. suite별 연결 방식

| suite | Python 쪽(공식/오케스트레이션) | Rust 쪽 capability | 경계 | 현재 상태 |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | `run_eval.py` Agent-as-a-Judge, answers 제출 | logis-center 검색(LE-04), louis-vision 천공(LE-03), premium-distill 헤드(LE-07/08) | answers 파일 + JSONL adapter(예정) | gated |
| Online-Mind2Web v2 | WebJudge, browser driver | louis-vision screenshot embedding(LE-01), premium SDS(LE-05/06), logis-center 천공(LE-03) | trajectory 파일 + JSONL adapter(예정) | gated |
| OSWorld v2.1 | 공식 `Task.evaluate()` (gated) | louis-vision ROI(LE-01), premium SDS(LE-05/06), logis-center 천공(LE-03) | Python task class | no-VM·gated |
| OSWorld-local | `benchloop` scenario runner·내부 채점 | **premium-discount app JSONL**, louis-vision `lv-core` 공유 의존 | **JSONL stdin/stdout** | 브리지 구현, app probe ready=false |
| Minecraft | 환경 adapter (설계) | louis-vision spatial pyramid, premium SDS/헤드 | 미정 | design only |

### Mind2Web 2

- 공식 Python: `run_eval.py`가 `answers/<agent>/<task_id>/answer_1.md`를 읽고
  VerificationNode로 채점한다.
- 우리 쪽: Python agent loop가 검색이 필요할 때 logis-center adapter를 호출하고,
  답변 파일을 쓴 뒤 공식 `run_eval.py`를 subprocess로 실행한다.
- 공식 점수는 `run_eval.py` 결과만 사용. 임베딩 유사도는 보조 신호.

### Online-Mind2Web v2

- 공식 Python: 브라우저 driver가 `<task_id>/result.json` + `trajectory/`를 만들고
  WebJudge가 채점한다.
- 우리 쪽: louis-vision `lv-agent::embed_scorer`로 screenshot/keyframe 임베딩
  보조 신호를 만들고, premium-discount SDS로 루프 신호를 기록한다.
- 공식 점수는 WebJudge만 사용.

### OSWorld v2.1

- 공식 task class는 gated이며 VM이 필요하다. no-VM 결정에 따라 **실행하지 않는다**.
- 라우팅 매트릭스에는 설계 후보만 둔다. `blocked_gated` / `planned`.

### OSWorld-local

- `PremiumDiscountBridge` → `premium-discount-app.exe`의 stdin/stdout JSONL.
- 시나리오 01의 `cmd_submit_evaluation` → `cmd_search_local` → `cmd_search_merged` →
  `cmd_sync_cache` → `cmd_flush_outbox`를 그대로 호출할 수 있다.
- **현재 실제 probe**: `cmd_app_status`가 `ready:false`이고
  `storage failed: lance error ... (os error 5)`를 반환한다. 브리지 자체는 동작.

### Minecraft

- 설계만. louis-vision spatial pyramid/vision과 premium SDS를 후보로 둔다.

## 6. 한 벤치마크 안에서 Rust 프로젝트 여러 개 매칭하기

1. suite manifest를 읽어 `official`·`scoring_mode`를 확인한다.
2. 실패 신호를 기존 레버 표의 `lever_id`에 귀인한다 (예: `LE-04` 검색 스코프).
3. `find_routes(suite, lever=lever_id)`로 후보 route를 얻는다.
4. 한 루프에서는 **route 하나만** 고른다 (`primary`가 있으면 우선, 없으면 status 우선).
5. 그 route의 interface로 호출한다 (`jsonl_stdin`, `rust_library`, `subprocess`).
6. 결과를 gate로 판정하고 `loop_card` → `ledger`에 남긴다.

예시 (Mind2Web 2):

- `LE-04` → logis-center retrieval scope (`MW2-RUST-01`)
- `LE-03` → louis-vision document perforation (`MW2-RUST-02`)
- `LE-07`·`LE-08` → premium-discount synthetic distillation (`MW2-RUST-03`)
- `LE-09` → upstream-python official judge (`MW2-PY-01`, gated)

같은 루프에서 여러 레버를 섞지 않는다. `owner_layer`(OBS/SCORE/ACT/DISTILL/HARNESS)는
루프 카드에 그대로 기록한다.

## 7. 다음 개발 작업

1. **OSWorld-local runner**: `PremiumDiscountBridge`로 OSWL-01 스모크를 재시도하고,
   app storage 오류(`staging write failed: 액세스 거부`)를 조사한다.
2. **logis-center adapter**: JSONL commands `search`, `perforate_text` 후보.
   (현재는 rust_library interface만 계획 상태)
3. **louis-vision adapter**: JSONL commands `embed_text`, `embed_image`, `embed_score`.
4. **loop 연동**: `benchloop`에서 route 선택 → bridge 호출 → 결과 → loop card append.
5. **공식 scorer subprocess**: Mind2Web 2 `run_eval.py`·WebJudge를 호출하는 adapter.
