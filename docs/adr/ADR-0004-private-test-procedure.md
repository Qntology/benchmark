---
doc_id: adr-0004-private-test-procedure
title: "ADR-0004: Private-test 절차 리서치 — 4 suite (2026-12-22)"
doc_type: decision
status: active
authority: normative
---

# ADR-0004: Private-test 절차 리서치 — 4 suite (2026-12-22)

> 질문: "리더보드 private test 생성 절차를 리서치해서, 그 기준으로 각 벤치마크 1위를 통과하는
> 방식으로 개편해 전체 벤치마크를 진행할 수 있는가?"
>
> 결론: **공식 private test는 우리가 "생성"할 수 있는 것이 아니다.** Mind2Web 2만 private test
> split(120)이 있고 나머지 suite는 dev/test 구분이 없다. 리서치로 확인한 작성 절차를 로컬
> holdout으로 재현하는 것은 가능하지만, 그것은 공식 리더보드 점수가 아니다.

## 1. 요약표

| suite | split | private test | 접근 | 공식 채점 |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | dev 10 + **private test 120** | 있음 (120) | HF `osunlp/Mind2Web-2` **gated** | 제출 답안 → 주최측 judge agent |
| Online-Mind2Web v2 | 300 전체 (split 없음) | 없음 | HF gated / `human_label.json` 공개 | WebJudge(VLM) 또는 human |
| OSWorld v2.1 | 108 전체 (split 없음) | 없음 | HF `xlangai/osworld_v2_tasks` **gated** | VM 안 `BaseTask.evaluate()` |
| Minecraft | 공식 리더보드 없음 | 없음 | — (CUA-bench Game은 별도 task set) | CUA-bench Game milestone |

## 2. Mind2Web 2 — 유일하게 private test가 있음

- 논문: [arXiv:2506.21506](https://arxiv.org/abs/2506.21506) (NeurIPS 2025 D&B), 2025-07-03 v2.
- 130 tasks = **public dev 10** (task description + eval script) + **private test 120**
  (task description만; 원 논문 시점엔 rubric·eval script·script generation pipeline hidden).
- README update 2025-10-23: "all evaluation scripts are released for both public dev set and
  test set" — 단 HF dataset은 **gated** (로그인 + 조건 동의 필요, 2026-12-22 확인).
- **작성 절차(논문 §3/부록)**:
  - 1000+ 시간 human labor. annotator 3그룹: **task proposers → refinement experts →
    validation experts**.
  - task는 실시간 웹 브라우징·광범위 정보 합성·long-horizon, time-varying.
  - rubric은 tree-structured VerificationNode design + Extractor/Verifier 모듈,
    **LLM 기반 agentic code generation pipeline**으로 eval script 생성.
  - dev/test split 이유: contamination 완화 + judge agent를 reward model로 악용하는 것 방지.
- **제출 절차(README)**: agent answer를 `answers/<agent>/<task>/answer_N.md` 로 제출 →
  주최측이 webpage cache와 함께 평가 → leaderboard. 또는 직접 `run_eval.py` 로 돌려 결과 제출.
  제출: `m2w2-leaderboard@googlegroups.com`.
- **지표**: partial completion · full-task success rate · Pass@3 · avg time · answer length.
- 우리 상태: HF gated (401). dev 10만 로컬 보유 (eval script sha 10/10 일치). private 120은
  task description 자체를 못 받음.

## 3. Online-Mind2Web v2 — split 없음, live 유지보수

- 논문: [arXiv:2504.01382](https://arxiv.org/abs/2504.01382) (COLM 2025).
- 300 tasks / 136 websites. **dev/private 구분 없음** (300 전부 공개 대상).
- 구성: 650개 Mind2Web 후보 중 viability 필터(47% invalid) → 167개 선택 + 24개 rewrite +
  34개 Mind2Web-Live + 75개 신규. 난이도 easy 83 / medium 143 / hard 74 (reference length).
- **live**: 2025-11-03 36개 task 교체(유효성·CAPTCHA), 같은 website·비슷한 난이도로 갱신.
- **채점**: human evaluation(≥2명 + 제3자 중재) 또는 WebJudge(VLM; GPT-6 Luna 권장,
  human agreement ~85%). 지표 success rate.
- 데이터: HF `osunlp/Online-Mind2Web` gated. `human_label.json`(300 task_id+confirmed_task)은
  GitHub에 공개 — 우리 catalog의 300 instruction 출처.
- **private test 생성 절차 없음**: task 갱신 절차만 공개 (issue → task replacement).

## 4. OSWorld v2.1 — split 없음, gated release

- 논문: [arXiv:2606.29537](https://arxiv.org/abs/2606.29537) (OSWorld 2.0, 2026-06).
- 108 long-horizon tasks, 31 self-hosted web services, median human ~1.6h, 평균 318 tool calls.
- **작성 절차**: 내부 훈련 annotator가 task design→input artifact→env setup→evaluation
  function까지 end-to-end; expert interview 포함 4 collection strategy; 10 phenomena annotation;
  사람 시간 기준 5개 time bin(25/21/24/21/17).
- **split 없음**: release `osworld-v2.1` 고정 (task commit `0a1aadad…`, 108 task hash manifest 공개).
  task 파일·assets는 HF gated (`xlangai/osworld_v2_tasks`, `xlangai/osworld_v2_assets_gated`).
- **채점**: VM 안 task-specific evaluator `BaseTask.evaluate()` → binary + partial.
- 우리 상태: id·sha256·size·offline 82만 있고 instruction/setup/evaluator 0/108 (gated).

## 5. Minecraft — 공식 리더보드 없음

- 단일 공식 리더보드가 없다. 참고: CUA-bench Game (Vals AI) TASK: MINECRAFT 13-step
  milestone ladder (1위 Claude Opus 5.5 30.00%, 3-way tie — 2026-12-22 정정) — task set은 별개.
- 우리 MC-01..12는 `premium-discount/contracts/benchmark_mc_harness_v1.json` 내부 설계 계약
  (design_only, not_claimed). private test 없음.

## 6. "private test를 생성해서 1위 통과"가 가능한가

**아니다.** 이유:
1. 공식 private test는 벤치마크 저자가 보유한 고정 task set이다 — 우리가 만드는 것이 아니다.
   Mind2Web 2 private 120의 task description은 gated; 2026-12-22 현재 접근 불가.
2. 저자가 공개한 "작성 절차"를 따라 우리가 task를 새로 만들면 그것은 **우리 로컬 holdout**이지
   리더보드 private test가 아니다. 다른 task set으로 1위를 "통과"할 수는 없다.
3. 리더보드 등재는 제출 → 주최측 judge agent 평가로만 가능하다.
4. Online-Mind2Web·OSWorld v2.1은 private split 자체가 없다(전체 300/108이 평가 대상).
   Minecraft는 공식 리더보드가 없다.

## 7. 가능한 것 / 필요한 것

**가능(로컬, 공식 아님)**
- 위 절차를 본뜬 **로컬 holdout** 제작: task proposer → refiner → validator 역할,
  rubric tree + eval script (공개 dev 스크립트 형식), conversation judge로 채점.
  → 우리 프로젝트 개선용 dev 신호로는 쓸 수 있으나 leaderboard 점수 아님.

**공식 1위를 위해 필요한 것**
- HF gated 접근 (Mind2Web-2, osworld_v2_tasks, Online-Mind2Web) — 계정/조건 동의.
- 공식 judge API key (OPENAI_API_KEY: Mind2Web 2 Verifier o4-mini, WebJudge GPT-6 Luna).
- OSWorld VM (KVM/Docker) + assets.
- 답안 제출(또는 로컬 실행 후 결과 제출) → 주최측 평가.

## 8. 출처

- Mind2Web 2 paper: https://arxiv.org/abs/2506.21506 · README: https://github.com/OSU-NLP-Group/Mind2Web-2
- Mind2Web 2 dataset (gated): https://huggingface.co/datasets/osunlp/Mind2Web-2
- Online-Mind2Web paper: https://arxiv.org/abs/2504.01382 · repo: https://github.com/OSU-NLP-Group/Online-Mind2Web
- OSWorld 2.0 paper: https://arxiv.org/abs/2606.29537 · release: `benchmark_releases/osworld-v2.1.json`
- CUA-bench / Minecraft: `docs/archive/grand_designs_2026-12-21/마인크래프트 벤치마크 설계.md` §2.2, `contracts/leaderboard_targets_v1.json`
