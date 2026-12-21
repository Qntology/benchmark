# 프로젝트 × 벤치마크 교차 체크 (2026-12-21)

`contracts/project_routing_v1.json`·`contracts/task_capability_tags_v1.json`·
`contracts/capability_taxonomy_v1.json`을 교차 검증한 결과.

## 1. 교차 매트릭스

● = 주 담당, ○ = 조건부·보조, – = 해당 없음/미배선

| suite | premium-discount | louis-vision | logis-center | 공식 Python |
| :--- | :--- | :--- | :--- | :--- |
| Mind2Web 2 | ○ 합성 증류 LE-07/08 (`MW2-RUST-03`) | ○ 문서 천공 LE-03 (`MW2-RUST-02`) | ● 검색·스코프 LE-04 (`MW2-RUST-01`) | `run_eval.py` (`MW2-PY-01`) |
| Online-Mind2Web v2 | ○ SDS 판정 LE-05/06 (`OMW-RUST-02`) | ● 스크린샷 비전 LE-01 (`OMW-RUST-01`) | ○ 장문 천공 LE-03 (`OMW-RUST-03`) | WebJudge (`OMW-PY-01`) |
| OSWorld v2.1 | ○ SDS 판정 (`OSW-RUST-02`) | ○ vision ROI (`OSW-RUST-01`) | ○ 문서 천공 (`OSW-RUST-03`) | Task.evaluate (`OSW-PY-01`, gated) |
| OSWorld-local | ● app under test (`OSWL-RUST-01`) | ○ 공유 lv-core 임베딩 (`OSWL-RUST-02`) | – | 내부 채점 (`OSWL-PY-01`) |
| Minecraft | ○ SDS·증류 (`MC-RUST-02/03`) | ○ 공간 vision (`MC-RUST-01`) | – | 환경 adapter (`MC-PY-01`, design only) |

- logis-center는 **OSWorld-local·Minecraft에 배선하지 않았다** (다른 앱/도메인이라 억지 매칭하지 않음).
- OSWorld-local·Minecraft에 없는 것은 결함이 아니라 의도된 "해당 없음"이다.

## 2. route 수 (참고용, task coverage 아님)

| suite | premium-discount | louis-vision | logis-center |
| :--- | ---: | ---: | ---: |
| mind2web2 | 1 | 1 | 1 |
| online-mind2web | 1 | 1 | 1 |
| osworld-v2.1 | 1 | 1 | 1 |
| osworld-local | 1 | 1 | 0 |
| minecraft | 2 | 1 | 0 |

## 3. task-level Rust-route coverage

`python scripts/validate_project_benchmark_matrix.py` 결과:

```
mind2web2        rust_route_coverage=10/10
online-mind2web  rust_route_coverage=300/300
osworld-v2.1     rust_route_coverage=0/108   ← gated instruction 없음
osworld-local    rust_route_coverage=7/7
minecraft        rust_route_coverage=12/12
project benchmark matrix: OK
```

추가로 `python scripts/validate_capability_routes.py`로
task capability tag ↔ route capability_tags 매칭도 확인한다.

## 4. 교차 체크에서 확인된 경계

- 모든 non-gated task에 최소 1개의 Rust route가 있다.
- 모든 Rust 프로젝트가 최소 1개 suite에 route를 가진다.
- `osworld-v2.1`은 instruction이 gated라 capability tag를 `unclassified`로 두고
  **허위 매칭하지 않는다**.
- `robot_simulation` 태그(Minecraft)는 upstream-python 환경 adapter route에만 붙는다.
  louis-vision은 `vision`, premium-discount는 `sds_verdict`/`distill` route로 맡는다.

## 5. 참고 문서

- [LOUIS_VISION_BENCHMARK_INTEGRATION.md](LOUIS_VISION_BENCHMARK_INTEGRATION.md)
- [LOGIS_CENTER_BENCHMARK_INTEGRATION.md](LOGIS_CENTER_BENCHMARK_INTEGRATION.md)
- [CAPABILITY_MATCHING.md](CAPABILITY_MATCHING.md)
- [HARNESS_LOOP_WIRING.md](HARNESS_LOOP_WIRING.md)
