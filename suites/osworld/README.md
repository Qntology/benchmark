# OSWorld v2.1 — order 3

## 상태 (2026-12-21)

- 미착수. clone·데이터·실행 없음.
- upstream: `https://github.com/xlang-ai/OSWorld-V2` tag `osworld-v2.1`
- 자체 호스팅: Task-Web/OSWorld-web@osworld-v2.1 (31개 웹앱), GitLab
- gated: `xlangai/osworld_v2_tasks@osworld-v2.1`, `xlangai/osworld_v2_assets_gated@osworld-v2.1`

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
