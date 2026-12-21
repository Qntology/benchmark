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
