# capability 매칭 — 프로젝트 × 벤치마크 세부 task (2026-12-21)

자연어 검색·비전·문서 전처리·로봇 시뮬레이션은 서로 다른 능력이다.
한 벤치마크에 모든 Rust 프로젝트를 억지로 붙이지 않고, **task capability tag ↔ route capability_tag**로 매칭한다.

## 1. capability taxonomy

`contracts/capability_taxonomy_v1.json`

| tag | 뜻 |
| :--- | :--- |
| `nl_search` | 자연어 질의 → 검색 스코프·랭킹·근거 선택 |
| `vision` | 스크린샷·이미지·영상·공간 이해, ROI·키프레임 |
| `doc_preprocess` | 문서 파싱·천공·긴 문맥 선택 |
| `llm_task_decomposition` | LLM 판단을 여러 단계로 분해·라우팅 (`logis-center lang_route`) |
| `sds_verdict` | SDS 판정·마찰 크레딧·route marks |
| `distill` | 합성 증류 코퍼스·학생 헤드 |
| `app_e2e` | 앱 e2e 워크플로·상태 전이 |
| `robot_simulation` | 로봇·게임 시뮬레이션 제어·환경 어댑터 |
| `harness` | 벤치마크 루프·채점·원장 |
| `official_scorer` | upstream Python 공식 채점기 |
| `unclassified` | gated 등으로 아직 분류 불가 |

## 2. 프로젝트별 능력 (요약)

| 프로젝트 | 능력 |
| :--- | :--- |
| `premium-discount` | app_e2e, nl_search, vision, sds_verdict, distill |
| `louis-vision` | nl_search, vision, doc_preprocess |
| `logis-center` | nl_search, vision, doc_preprocess, llm_task_decomposition |
| `benchloop` | harness |
| `upstream-python` | official_scorer |

**적합도 해석**

- `premium-discount` — OSWorld-local의 app-under-test; 횡단해서 SDS 판정·합성 증류를 담당.
- `logis-center` — Mind2Web 2의 자연어 검색·스코프, 문서 천공; `lang_route` 단계 분해.
- `louis-vision` — Online-Mind2Web 스크린샷 비전, 공유 `lv-core` 임베딩; 문서 전처리.
- `Minecraft` — `robot_simulation` 태그가 붙는 유일한 트랙. louis-vision의 공간 vision과
  `upstream-python` 환경 adapter 후보를 매칭.
- 모든 공식 트랙의 1차 채점은 `official_scorer`(Python)이며 Rust 프로젝트는 점수를 대체하지 않는다.

## 3. task capability tag 결과

`contracts/task_capability_tags_v1.json` (suite default + override)

| suite | 기본 tag | 특이사항 |
| :--- | :--- | :--- |
| mind2web2 (10) | nl_search, doc_preprocess | 전 task |
| online-mind2web (300) | vision | 전 task (라이브 웹 스크린샷) |
| osworld-v2.1 (108) | unclassified | instruction gated → 분류 불가 |
| osworld-local (7) | app_e2e | `OSWL-03`은 nl_search 추가 |
| minecraft (12) | robot_simulation | track별 vision(4)·sds_verdict(4)·distill(4) 추가 |

## 4. 검증 결과

```powershell
python scripts/validate_capability_routes.py
```

```
mind2web2        route_coverage=10/10
online-mind2web  route_coverage=300/300
osworld-v2.1     route_coverage=0/108   (instructions gated — expected gap)
osworld-local    route_coverage=7/7
minecraft        route_coverage=12/12
capability route validation: OK (static desk-check)
```

검증 내용:

- 모든 route.capability_tags와 task tag가 taxonomy에 존재.
- non-gated suite의 모든 task에 최소 1개의 route가 매칭됨.
- task tag 파일의 task_ids와 실제 task catalog가 일치.
- OSWorld v2.1 108개는 gated이므로 unclassified 그대로 (허위 매칭하지 않음).

## 5. 조회

```powershell
python -m benchloop match mind2web2 --task ad_patent
python -m benchloop match osworld-local --limit 3
python -m benchloop plan mind2web2 ad_patent
```

`match`는 task tag와 route 매칭을, `plan`은 loop 후보(route·lever·owner_layer)를 JSON으로 보여준다.
