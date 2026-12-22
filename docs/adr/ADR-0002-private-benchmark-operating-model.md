---
doc_id: adr-0002-private-benchmark-operating-model
title: "ADR-0002: 비공개 벤치마크 레포 운영 개편 — 공식 채점만 사용"
doc_type: decision
status: active
authority: normative
---

# ADR-0002: 비공개 벤치마크 레포 운영 개편 — 공식 채점만 사용

> 2026-12-21. v1.1 설계서의 운영 방식을 개편한 결정을 기록한다.

## 결정

- 비공개 저장소 **`Qntology/benchmark`** 생성(2026-12-21, `private=true`).
- 실행 순서: **Mind2Web 2 → Online-Mind2Web v2 → OSWorld v2.1 → Minecraft**.
- **1차 점수는 벤치마크 공식(native) scorer만 사용한다.** 내부 Tri-Modal Evaluator(L1/L2/L3)는 primary에서 제외하고, 필요하면 보조 진단으로만 붙인다.
- 모든 `suites/*/manifest.json`의 `scoring_mode = "native_official"`.
- 루프 엔지니어링 신호는 공식 per-task 결과 + 공식 evaluator 세부 출력 + 실행 메타데이터(스텝 수·시간·env error)에서 얻는다.
- 공식 scorer를 돌리지 않은 숫자는 "공식 점수"라고 부르지 않는다. 로컬 LLM 심판은 `local_judge_dev` 라벨.

## 하드웨어 사양 — 내부 채점 제거로 줄지 않는다

| suite | 벤치마크 자체 요구(설계 문서 기준) | 이 노트북 (7.3GB / RTX 3050 4GB) |
| :--- | :--- | :--- |
| Mind2Web 2 | 4 vCPU·8–16GB, patchright 캐시, LLM 심판 | dev 10과제 정도 가능. 공식 130과제는 dataset 접근·LLM 필요 |
| Online-Mind2Web v2 | 최소 4 vCPU·16GB, 8워커 16 vCPU·32GB, 라이브 웹, WebJudge(VLM) | 최소 사양 미달 |
| OSWorld v2.1 | 최소 12 vCPU·28–32GB, 8워커 40–48 vCPU·56–64GB, KVM/Docker | 불가 → 원격 Linux/AWS 필요 |
| Minecraft | 환경 어댑터 의존(설계만) | 미정 |

- 내부 채점(Tri-Modal, L3 LLM 심판, Rust 테스트)을 빼면 줄어드는 것은 심판 호출·테스트 비용뿐이다.
- **OSWorld**는 KVM VM이 병목이다: VM 1개당 4 CPU·4GB, 8워커 40–48 vCPU·56–64GB·150–200GB. 내부 채점 유무와 무관.
- **Online-Mind2Web**은 라이브 브라우저 롤아웃 + 공식 WebJudge(VLM)가 필요하다. 공식 scorer도 LLM을 쓴다.
- **Mind2Web 2**는 공식 Agent-as-a-Judge LLM이 필요하다(`eval_runner.py:144`가 `o4-mini` 하드코딩). 현재 dev 10과제만 접근 가능(HF dataset gated 401).
- "검증만"의 의미: task-level smoke/validation만 하면 1개 환경 수준으로 낮아질 수 있으나, **공식 점수·1위 목표의 full rollout은 위 사양 그대로**다.

## 저장소 구조

| 경로 | 내용 |
| :--- | :--- |
| `README.md` | 결정·하드웨어 표·현재 상태 |
| `docs/` | 설계 문서 스냅샷 + `SCORING_POLICY.md` |
| `suites/mind2web2/` | manifest·README(현재 dev 파일럿 준비 상태) |
| `suites/online-mind2web/`, `suites/osworld/`, `suites/minecraft/` | manifest·README(미착수) |
| `contracts/loop_card.schema.json` | 루프 카드 스키마(제안) |
| `ledger/` | `loop_cards.jsonl`(비어 있음), `setup_log.md` |
| `scripts/` | Windows PowerShell 셋업·재현 스크립트 |

## 현재 상태 (2026-12-21)

- Windows 11 host: Python 3.14.6, uv 0.13.15, Node v24.18.0, cargo 1.97.1.
- `premium-discount-app` debug 빌드·EmbeddingGemma 모델 준비(`C:\Users\HP\bench\models\embeddinggemma-2`).
- Mind2Web 2는 Windows host에서 재셋업 필요.
- `osunlp/Mind2Web-2` HF dataset gated(auto) → 무인증 401. dev eval script 10개만 존재.
- LLM API 키 없음. Ollama 미설치.
- Online-Mind2Web v2 / OSWorld v2.1 / Minecraft: 미착수.

## 원본 문서와의 관계

- v1.1 설계서는 "모든 외부 런타임이 Tri-Modal Evaluator를 통과"라고 적고 있으나, 운영 개편으로 **primary 채점은 official native만** 사용한다.
- v1.1의 레버(LE-01..13)·게이트(G0–G7)·루프 카드·원장 구조는 그대로 사용한다. 다만 `primary_metric`은 공식 scorer의 지표명으로 적는다.
