# OSWorld v2.1 — order 3

## 상태 (2026-12-22)

- 공식 VM 트랙: 보류(`official_on_hold_vm_required`). clone/pin 완료
  (`d1f4b37`), gated task/asset·KVM 없음.
- **로컬 트랙: OSW21 9/9 passed** (`osw21local-20261222T120038`,
  `official:false`) — 공개 showcase 8과제 + 108 task hash manifest 무결성.
  상세 `docs/archive/runs_2026_12/OSWORLD_V21_LOCAL_SCENARIOS_2026-12-22.md`.
- upstream: `https://github.com/xlang-ai/OSWorld-V2` tag `osworld-v2.1`
- 자체 호스팅: Task-Web/OSWorld-web@osworld-v2.1 (31개 웹앱), GitLab
- gated: `xlangai/osworld_v2_tasks@osworld-v2.1`, `xlangai/osworld_v2_assets_gated@osworld-v2.1`

## 로컬 시나리오 (2026-12-22)

- `suites/osworld/showcase_catalog.json` — 공개 showcase 8과제의
  instruction·category·rubric.
- `suites/osworld/local_scenarios.json` — `OSW21-000` + showcase 8과제,
  모두 passed.
- `scripts/run_osworld_v21_local_scenarios.py` — PPTX/XLSX/PDF/DOCX/PNG/AVI/STL
  로컬 artifact를 만들고 loopback HTTP 앱을 실행한다.
- `ledger/osworld_v21_local_runs.jsonl` · `task_results.jsonl` ·
  `ledger/evidence/osworld_v21_local/<run_id>/`.
- 공식 VM/task class/evaluator를 쓰지 않으며 `official_score:null`이다.

## 요구 (설계 문서 기준)

- x86_64 Linux + KVM/Docker (또는 AWS)
- 최소 12 vCPU·28–32GB·130GB, 8워커 40–48 vCPU·56–64GB·150–200GB
- **이 노트북(7.3GB RAM) 불가** → 원격 Linux/AWS 호스트 필요

## 다음

1. KVM 리눅스 호스트 확보
2. tag/에셋 해시 고정, 108 task hash 검증
3. 공식 `BaseTask.evaluate()` baseline

## 임베딩 합성 증류 모델로 진행 가능한가 (2026-12-21 검토)

- **그 모델만으로는 불가.** OSWorld v2.1은 1920×1080 스크린샷·A11y 트리·터미널을 보고 최대 500스텝의 pyautogui 코드를 생성하는 CUA 에이전트가 필요하다. 설계 문서의 MCDH(5,916,672)·MCTH-X(2,777,088) 학생 헤드는 임베딩 기반 보조 헤드로, 액션을 생성하지 못한다.
- **보조 신호로는 가능**: 후보 랭킹·체크포인트 인식·ABSTAIN/게이트·ZCA 학생 헤드. 액션 생성은 VLM/LLM이 담당한다.
- **무거운 것은 프로그램이 아니라 VM**: VM 1개당 4 CPU·4GB, 8워커 40–48 vCPU·56–64GB·150–200GB NVMe, 8.1–14.9h. VM 이미지 ~15GB(해제 중 30GB), 31개 모킹 웹 ~20GB, GitLab ~7GB, gated assets ~5GB.
- 이 노트북 7.3GB RAM으로는 최소 사양(1–2워커 12 vCPU·28–32GB) 미달 → 원격 Linux/KVM 또는 AWS 필요.

## OSWorld v1 (osworld-v1.xlang.ai) 가능성 검토 (2026-12-21)

- 사이트 https://osworld-v1.xlang.ai/ HTTP 200. upstream `xlang-ai/OSWorld` HEAD `ecd798e` (2026-12-20).
- 369개 단기 과제(Google Drive 8개 제외 시 361개 허용). 설계 문서 기준 평균 약 30스텝·숙련자 중앙값 약 2분 → v2.1(최대 500스텝)보다 훨씬 가볍다.
- Docker provider 기본값: `DISK_SIZE=32G`, `RAM_SIZE=4G`, `CPU_CORES=4` (VM 1개당). KVM 권장, Python ≥3.10, Docker 필요.
- (공식 VM 트랙은 보류 — no-VM 결정. 위 v1 가능성 검토도 VM 트랙을 전제로 한 참고 메모이며, 현재 host에서는 VM을 띄우지 않는다.)
- 대안 provider: modal, daytona, aws, azure, gcp, aliyun, volcengine, fastvm, pyromind, vmware, virtualbox (대부분 계정·키 필요).
- 판정: **조건부 가능** — v2.1보다 훨씬 현실적. 다음: Docker 설치 → Ubuntu.qcow2 다운로드 → 1워커 스모크.

## 난이도 프로필 (2026-12-22)

- 사람 난이도: easy <30분 / medium 30분–2시간 / hard >2시간.
  공개 논문 Figure 11에서 easy 9 / medium 61 / hard 38 분포를 복원.
- 5개 time bin: 25/21/24/21/17 (0–45, 45–90, 90–137, 137–163, 163–360분).
- per-task 사람 시간은 공개되지 않아 108개 라벨을 추정하지 않는다.
- 공개 showcase 9과제 × 6모델의 실제 step/score를 `difficulty_evidence.json`에 저장.
  agent 난이도는 medium 5 / hard 4이며, OSWorld-local 7개가 공식 난이도를
  대체한다는 뜻은 아니다.
- 임베딩 합성 증류 학생 헤드는 v1에서도 CUA 에이전트를 대체하지 못한다(보조). 다만 과제 호흡이 짧아 소형 VLM/로컬 모델의 첫 파일럿 가능성은 더 높다.
