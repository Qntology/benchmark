---
doc_id: archive-course-nn-distillation-harness-design
title: premium-discount 코스 N:N 통합 벤치마크 및 과적합 격리형 합성 증류 루프 하네스 설계서
doc_type: archive_log
status: historical_baseline
superseded_by: null
authority: historical_snapshot
---

# **premium-discount 코스 N:N 통합 벤치마크 및 과적합 격리형 합성 증류 루프 하네스 설계서**

본 설계서는 워크스페이스 스냅샷(index.txt 및 연동 계약·크레이트)의 premium-discount 5대 메타 도메인(D0: WebDocument, D1: NonDomCanvas, D2: DesktopUia, D3: PixelEmbodied, D4: AccessibilityPrivacy), logis-center의 장문 천공 전처리 및 N:N 자연어 검색 파이프라인, 그리고 외부 3대 에이전트 벤치마크(OSWorld v2.1, Online-Mind2Web v2, Mind2Web 2, 2026년 12월 활성 릴리스 기준)를 단일 실행·채점·증류 폐루프로 결합한 벤치마크 루프 하네스(Loop Harness) 아키텍처 명세다. 현재 단위 및 상태 전이 계약으로 고정된 course\_closed\_loop\_v1.json(CL-SD-01..10), course\_overfit\_isolation\_v1.json(CL-OVF-01..08), course\_nav\_team\_v3.json(CN3-TEAM-01..08, CN3-81..88), accessible\_nav\_v1.json(AC-01..06) 및 1차 N:N 가드 슬라이스 course\_nn\_guard\_v1.json(CNN-36, CNN-43, CNN-44, CNN-48)을 넘어, 실행형 벤치마크로 미청구(not\_claimed) 상태였던 CNN-01..35, CNN-37..42, CNN-45..47 전 구간을 무목업 실저장소(TempDir LanceDB \+ LocalDb \+ FakeD1/Workers D1) 위에서 승격 검증한다.  
실제 사용 주행에서 포착된 마찰·지름길 신호가 학생 헤드(개인용 MCDH 5,916,672 파라미터, 팀 협업용 MCTH-X 2,777,088 파라미터)의 실질적 세대 개선(Gen 0 → Gen 1 → Gen 2)으로 이어지는지 검증하기 위해, 본 하네스는 통합 벤치마크 설계의 6대 검증 축을 구체화한 보완 시나리오(BM-SD-01..06)를 수립한다. 이 폐루프는 계정·계보·코스·캡처 단위 원자적 분할(fold-atomic split), 외부 봉인 홀드아웃(240 에피소드, 시드 20261126 리터럴 저장소 배제), 반사실 개입 인과 충실도 감사(CORD), 그리고 미관측 라이브 \<obs\> 토큰 조합에서 발생하는 1536차원 은닉 상태 원뿔 비등방성(Cone Anisotropy)을 폐형식 수축 백색화(Shrinkage ZCA, λ \= 3.0)로 교정하는 합의 게이트를 결합하며, 독성 후보(Gen 2b) 유입 시 단일 상태 전이 안에서 현역 세대 포인터 롤백과 격리 자산(LexiconQuarantineLedger) 자동 복권을 수행한다.  
동시에 개인의 매크로 반복이나 소수 작업자 간 동조 과적합(Peer-to-Peer Co-adaptation)이 조직 공용 합성 증류 모델을 오염시키지 않도록 6단계 심층 방어선과 분리 생명주기를 하네스에 내장한다. 개별 어댑터 노름 게이트(norm\_ratio ≤ 0.15)를 우회하는 임계치 미만 동조 클리크(norm\_ratio \= 0.11–0.13, 상관계수 ρ \= 0.94–0.95)를 이징 포화 유효 표본 크기(ising\_saturated\_ess \< 2.0)로 포착해 조직 공유 SVD 기저 투표권을 박탈하고, 분대 간 코크란 이질성(I² ≥ 0.50) 발생 시 계보를 자동 분기해 34,816 B 상호 직교 전문가 여공간(OrthogonalRoleAdapterBank)으로 분리한다. 런타임 협업에서는 2계층 대칭 Gated DeltaNet의 WY 배턴(MetaTeamBatonCarry, 2,368 B)이 공유 16채널만 갱신하여 사적 48채널의 개인 과적합 스파이크(99.0) 전파를 0.0으로 차단하며, 격리된 유휴 전문가는 14일 에폭 감쇠 및 베이지안 온라인 변화점 탐지(BOCPD) 수축 반감기(≤ 5.0일)로 랭크를 회수하되 전맹 스크린리더 보호 슬롯(0x0003, Quota D)은 퇴역 대상에서 영구 면제한다. 다만 워크스페이스 스냅샷에서 전문 재조회가 제한된 일부 내부 파일(CNN-01..20, CNN-22..24, CNN-31..35의 개별 세부 본문, CL-OVF-06..08의 개별 벡터 리터럴, 일부 고정 와이어 구조체의 내부 필드 오프셋)은 스냅샷 내 검증된 상위 계약 JSON 불변량과 소유 테스트 함수 시그니처를 기준으로 인터페이스를 고정하고 미검증 수치 추정은 배제했다.

## **1\. 워크스페이스 정합성 감사 및 통합 루프 하네스 전체 아키텍처**

index.txt 기준으로 교차 확인된 멀티 레포 워크스페이스는 premium-discount(코어 판정·내비게이션·양자화·합성 증류·클라우드 워커), logis-center(문서 천공 전처리·구문 증류 커널·엔터프라이즈 검색 코어), continual-harness(4계층 무하드코딩 에이전트 루프 및 분할 누수 감사 규율), louis-vision(물리·로보틱스 N:N 단방향 안전 규칙 및 KnOTS-TIES/O-LoRA 어댑터 병합 검증)의 4대 축으로 구성된다. 특히 logis-center(logis-app \= { pat\[span\_9\](start\_span)\[span\_9\](end\_span)h \= "apps/core" })는 Cargo.toml의 PD\_LIB\_PIN\_REV(39fa4f31d5be69d1a4aac3fa2e8a7b88b1c78d93)를 통해 premium-discount의 Tier 0 크레이트(-identity, \-manifest, \-cpu-kernels, \-eval, \-sds, \-quant 및 연동 \-nms, \-relay)를 동일 커밋으로 고정함으로써 전처리·검색·판정 수식의 비트 단위 정합성을 유지한다.  
통합 벤치마크 루프 하네스는 데이터 유입부터 릴리스 게이트 봉인까지 4계층 인과 토폴로지(4-Tier Causal Execution Topology)와 양방향 피드백 루프로 동작한다. Tier 1(다중 도메인 인제스천 및 전처리 계층)에서는 5대 메타 도메인(D0–D4)의 주행 이벤트와 logis-center의 천공 문서 선택기(select\_perforated\_document\_text) 및 Mrl256Bank \+ CSLS 2단 검색기가 원문 노출 없는 정준 입력을 구성한다. Tier 2(Unified Agent Bridge 및 3층 하이브리드 채점 계층)에서는 PrivacyStateMachine, StickyNumberer, CommitGuard 브리지를 통과한 궤적을 VM·D1 실저장소 상태 검증기(Layer 1), VerificationNode 결정론적 루브릭 트리(Layer 2), 베타 보정 합의 심판(Layer 3)으로 채점하여 체크포인트별 Premium/Discount 신호를 추출한다. Tier 3(클린룸 합성 증류 및 과적합 격리 이중 경로 계층)에서는 채점된 신호가 두 갈래로 분기된다. 인과 충실도(CORD) 필터와 Shrinkage ZCA 백색화를 통과하고 독립 정족수(ESS ≥ 2.0, I² \< 0.50)를 충족한 일반화 신호만 좌측 경로인 조직 공유 SVD 트렁크(MCDH / MCTH-X)로 진입하며, 동조 과적합 클리크(ESS \< 2.0)나 이질적 분대(I² ≥ 0.50) 신호는 우측 경로인 직교 전문가 여공간(OrthogonalRoleAdapterBank \+ BOCPD 수축 감쇠) 및 접근성 보호 레인(Quota D)으로 분리 격리된다. 마지막 Tier 4(상태 유지형 세대 원장 및 카나리아 자가 치유 계층)에서는 240 에피소드 봉인 홀드아웃 부트스트랩을 통과한 후보만 Gen 0 → Gen 1 → Gen 2로 원자적 승격시키고, 카나리아 회귀나 동명이인 누수 감지 시 역방향 피드백 루프를 가동해 현역 세대 포인터를 즉시 롤백하고 격리 원장(LexiconQuarantineLedger)의 직전 검증 자산을 복권한 뒤 MetaNavGate 및 OrgXdGate 봉인을 발행한다.  
워크스페이스 내 기존 계약들과 신규 루프 하네스 간의 식별자 충돌을 막기 위해 check\_no\_id\_collisions 검증기는 course\_nav\_v3.json(CN3-01..20), course\_nav\_team\_v3.json(CN3-TEAM-01..08, CN3-81..88), course\_overfit\_isolation\_v1.json(CL-OVF-01..08), course\_closed\_loop\_v1.json(CL-SD-01..10), org\_xsd\_v1.json, 그리고 course\_nn\_meta\_v1.json / course\_nn\_guard\_v1.json(CNN-01..48) 및 보완 시나리오(BM-SD-01..06) 간의 ID 서로소(disjoint) 불변량을 강제한다. 아울러 Tier 0 위생 검사(check\_tier0)를 통해 코어 수학·판정·양자화 크레이트가 상위 UI나 네트워크 계층에 역의존하는 현상을 0건으로 통제한다.

| 계약 매니페스트 / 서브시스템 | 시나리오 ID 범위 | 현재 상태 및 커버리지 | 핵심 검증 메커니즘 및 소유 크레이트 |
| :---- | :---- | :---- | :---- |
| course\_closed\_loop\_v1.json | CL-SD-01 \~ CL-SD-10 | 활성 (단위·상태 전이 \+ E2E 폐루프) | 콜드스타트 OOV → 개인 인과 신용·L3 VocabPlan → 유휴 MCDH 증류 → MRL/Procrustes/Q8M1 → 70-인터리빙 배턴\-DAG → Quota D → Gen 0→1→2 승격 및 Gen 2b 복권 (-nms, \-nav, \-quant, \-distill, \-eval, \-vision-eval) |
| course\_overfit\_isolation\_v1.json\[span\_18\](start\_span)\[span\_18\](end\_span) | CL-OVF-01 \~ CL-OVF-08 | 활성 (DOM-01..18 및 CN4-01..12 매핑) | 계정 중복 차감·노름 게이트(≤ 0.15) → 동조 쌍 ESS(\< 2.0) 및 Cochran I²(≥ 0.50) 분기 → 직교 전문가(34,816 B)·Koopman 클램프(≤ 0.98)·배턴 사적 채널 격리 → 교차 표면 Zero-Bleed → Quota D 격리 → BOCPD 반감기 회수 (-vision-eval/overfit\_isolation.rs) |
| course\_nav\_v2.json | CN2-45 \~ CN2-80 | 활성 (Phase 4\~6 코스·체크포인트 고도화) | route\_marks\_v2 둔속 우회 보호, nav\_route\_ballots 1인 1목적지 투표 상한, 크로스 모달리티 EquivalentPass, fault\_mask 병목 격리, LCS 구간 대조 shortcut\_wins\_v2, 독립 3인 선행 승격 (-nav, workers/www, zena-verdict) |
| course\_nav\_team\_v3.json | CN3-\[span\_20\](start\_span)\[span\_20\](end\_span)TEAM-01..08, CN3-81..88 | 활성 (팀 증류 v3 매니페스트) | 다중 역할 배턴 인계, Mazurkiewicz 트레이스 수렴, 고정 와이어 패킷(124 B / 944 B / 2,368 B / 34,816 B) 및 팀 역위상 샤플리 신용 할당 (-team, \-nav, \-distill) |
| course\_nn\_guard\_v1.json 및 Part 1\~8 기획안 | CNN-01 \~ CNN-48 | CNN-36, 43, 44, 48 활성 / 나머지 미청구(not\_claimed) | 본 루프 하네스에서 Tri-Modal Evaluator와 실저장소(TempDir LanceDB \+ FakeD1) 브리지를 통해 전 구간 실행형 벤치마크로 승격 (-analytic, \-nms, \-sds, \-nav, \-distill, apps/core, workers/www) |
| 보완 합성 증류 벤치마크 (benchmark\_loop\_ha\[span\_22\](start\_span)\[span\_22\](end\_span)rness\_v1) | BM-SD-01 \~ BM-SD-06 | 본 설계서에서 실행 하네스로 구체화 | 원자적 분할 감사(20261126 봉인), 실사용 마찰→VocabPlan, 5축 변이·CORD 감사, 미관측 \<obs\> Shrinkage ZCA(λ \= 3.0) 합의 게이트, 240 에피소드 쌍대 부트스트랩 세대 승격, 카나리아 롤백 복권 |

## **2\. logis-center 기반 문서 전처리 및 N:N 자연어 검색 파이프라인 설계**

체크포인트·코스 N:N 벤치마크에서 에이전트와 사용자의 주행 맥락(매뉴얼, 작업 지시서, 규정 문서, 체크포인트 평가 원문, 코스 요약)이 왜곡 없이 검색·대조되려면 전처리 단계의 후단 단서 손실과 검색 단계의 허브 오염·스코프 역전을 차단해야 한다. 본 루프 하네스는 logis-center가 구현한 천공(Perforation) 전처리 로직과 Stanza Q8\_0 구문 증류 커널, 그리고 premium-discount Part 4\~5(CNN-21, CNN-25..30)의 2단 MRL+CSLS 검색 아키텍처를 표준 인제스천 계층으로 결합한다.

### **2.1 장문 천공 전처리 및 Stanza Q8\_0 구문 증류 커널**

512토큰을 초과하는 장문 매뉴얼이나 규정 문서를 앞부분만 단순 절삭(head truncation)하거나 균등 청킹하면 문서 중후반에 위치한 예외 조항, 부정 단서, 단축키·표 참조 조작 지시가 누락되어 상류 가이드 귀책(attribute\_root\_cause)과 합성 질의 생성이 왜곡된다. 이를 방지하기 위해 logis-center의 select\_perforated\_docu\[span\_25\](start\_span)\[span\_25\](end\_span)ment\_text(text, max\_ratio)는 premium\_discount\_relay::select\_perforated\_paragraphs를 위임 호출하여 다음 5단계 규칙으로 핵심 문단을 고정(pinning)하고 ±1 인접 문단을 문맥으로 확장한다.

> 1. **머리말 고정**: 문서의 전체 스코프와 제목을 담는 0번 문단을 항상 포함한다.  
> 2. **규범·수치 단서 문단 고정**: 부정, 예외, 단서, 조건, 금액, 식별자가 포함된 문단을 우선 고정한다.  
> 3. **절 단위 한국어 부정 분석 고정**: 어휘 목록 대조만으로는 포착되지 않는 활용형을 잡기 위해 prem\[span\_27\](start\_span)\[span\_27\](end\_span)ium-discount-nms의 절 분석기(clauses, negation\_counts)를 실행하여 "안 · 못", "-지 않- · \-지 못하-", "-지 마", "아니다" 구조(예: 낱말 사전에 없는 "적용하지 않는다")가 포함된 문단을 필수로 고정한다.  
> 4. **기술 기호 및 조작 참조 문단 고정**: premium\_discount\_relay::technical\_\[span\_28\](start\_span)\[span\_28\](end\_span)tokens 규칙에 따라 키 조합(Ctrl+Shift+B), 명령줄 옵션(-j, \-O2, \--release), 표의 열·행 참조(C 열, 3행, row 3)가 등장하는 문단을 고정하여 개발 매뉴얼이나 작업 지시서의 변경된 조작 문단이 첫 표본에서 누락되지 않게 한다. 이때 부분 문자열이 아닌 낱말 단위 대조를 강제하여 "진행"이나 "실행"처럼 한자어 내부에 '행'이 들어간 일반 어휘가 참조로 오탐되는 현상을 막는다.  
> 5. **밀도 상한 폴백(FallbackFull)**: 고정 문단과 ±1 인접 확장 문단의 선택 비율이 \[span\_29\](start\_span)\[span\_29\](end\_span)max\_ratio(기본값 0.65)를 초과하면 부분 천공 대신 원본 전문을 그대로 반환(FallbackFull)한다.

전처리된 텍스트의 구문·개체 경계 추출은 logis-center의 Stanza 합성 증류 PR 0 \~ PR 3 커널(nlp\_nms\_ops 및 bank\_top2\_cs, Qntology/stanza-\* format2 호환)이 수행한다. PackedSyntaxHead와 StaticNmsEncoder는 길이 및 바이트 정렬 오류 가드가 내장된 안전한 Q8\_0 메모리 맵(mmap) 로더를 사용하며, 패딩 격리(PR 2), Q8\_0 CSR 세그먼트 풀링 및 Direction A 프리픽스-스킵 풀링(PR 3), BankTop2Stats(V \= 65, PR 1\) 커널을 통해 호스트 에뮬레이션(CANDLE\_ACCEL\_HOST=1), CPU, 그리고 Vulkan GPU 디스패치(B \= 4\) 간 연산 패리티를 보장한다. 마이크로 배치(B \= 2\) 바이패스와 QVulkanStorage::gpu \== None 폴백(V \= 4, D \= 64)을 무중단 지원하되, D \> 1024 비규격 차원 입력은 명시적으로 거부한다. 또한 모든 입력 평가문은 임베딩·LanceDB 저장·전송 전에 무모델·무네트워크 로컬 사전 필터인 premium-discount-filter(ProfanityFil\[span\_31\](start\_span)\[span\_31\](end\_span)ter, 한국어 어간·영어 낱말 및 우회 표기 정규화)를 선행 통과한다.

### **2.2 어간 경계·부분 부정·구문 압축 스팬 질의 해석 및 콜드스타트 OOV 방어**

자연어 검색 질의가 도메인 어휘 라우터(lexicon\_overlay.rs)와 분석 파서(premium-discount-analytic/src/query.rs)에 진입할 때, 루프 하네스는 콜드스타트 미등록어(OOV) 오배정과 복합 부정 역전을 동시에 제어한다(CL-SD-01, CNN-25).  
콜드스타트 질의(예: "CT-26-031 CBAM 내재배출량 50톤 면제 질의"처럼 핵심 명사구 2개 스팬이 전수 OOV이고 범용 용언만 결합된 입력)에서 식별자(CT-26-031)와 기능어(FUNCTION\_UPOS)는 OOV 후보에서 즉시 배제되어 identifier\_leaks \== 0 및 function\_word\_oov \== 0을 유지한다. 이어지는 5슬롯 surface/exact 라우터는 짧은 라틴 문자 경계를 보호하여 영문 파생어("orderly", "eventually")가 "order" 도메인이나 "event" 사건 필터를 오발동시키는 접두 오탐을 차단하는 동시에 한국어 조사 박리(josa\_peel)는 허용한다. 특히 전수 OOV 다중 스팬이 양(+)의 마진만으로 기등록 슬롯을 오점유하지 못하도록 원시 더스트빈 바닥값(raw\_dustbin\_floor, NONE\_CLASS\_T\[span\_35\](start\_span)\[span\_35\](end\_span)AU\_NULL)을 강제하여 미확인 스팬을 더스트빈으로 흡수한다(all\_oov\_positive\_margin\_misassignment \== 0).  
복합 부정과 장거리 수식어절이 결합된 질의는 절 극성 분리와 구문 압축 스팬(syntactic\_spans)으로 해독한다. 예를 들어 "결제 화면에서 쿠폰 클릭은 \[span\_36\](start\_span)\[span\_36\](end\_span)빼고 장바구니 담기가 실패하지 않은 전환 원인 분석해줘"가 입력되면 QueryParser::parse의 hit\_polar\[span\_37\](start\_span)\[span\_37\](end\_span)ities는 부분 부정("쿠폰 클릭은 빼고")과 이중·긴 부정("실패하지 않은")을 분리 해석하여 checkout·cart는 포함 집합(page\_kinds, action\_kinds)에, coupon은 제외 집합(excluded\_page\_kinds, excluded\_action\_kinds)에 배정하고 insight \== Some("conversion\_insight")를 선택한다. 또한 수식어절이 5어절 이상 끼어 핵심 명사구와 서술어가 떨어진 우회 질의("지난 패치 이후 새로 추가된 2단계 보안 키패드 팝업에서 자꾸 막히는 병목 구간 찾아줘")에서는 premium\_discount\_nms::span::syntactic\_spans(head\_arg\_spans 및 noun\_phrase\_spans)가 압축 후보 구간을 생성해 연속 창 구간과 함께 NONE\_CLASS\_TAU\_NULL 바닥 위에서 1:1 배정(span\_assign\_with)함으로써 스팬 파편화를 방지한다.

### **2.3 MRL-Procrustes-Q8M1 정렬, CSLS 2단 스캔 및 무환각 스코프 펜스**

이기종 임베딩 공간(EmbeddingGemma 768차원, \[span\_39\](start\_span)\[span\_39\](end\_span)Granite 384차원, 팀 협업 와이어 256차원) 간의 검색과 교차 대조는 CL-SD-04 및 CNN-21 파이프라인을 따른다. 768차원 원벡터는 배정밀도(F64) unit\_64 Matryoshka Representation Learning(MRL) 프리픽스 절삭을 거쳐 단위 노름 오차를 1e-15 미만(수치 검증 최대 2.22e-16)으로 유지하며, 블록 직교 Procrustes 회전(procrustes.rs)을 통해 셸 간 누수 없이 목표 공간과 정렬된 뒤 36 B 고정 블록(ZeroFp16Q8Block: 32개 i8 가중치 32 B \+ f32 스케일 4 B, FP16 텐서 0개)으로 양자화된다. 이로써 256차원 벡터는 288 B(8 × 36 B), 384차원 벡터는 432 B(12 × 36 B)로 직렬화되며, 양자화 최대 코사인 왜곡은 0.002 미만(수치 검증 0.00144), 10,000건 기준 캐시 메모리는 4.1199 MiB(계약 상한 4.12 MiB 이하)로 억제된다.  
로컬 코퍼스가 AEF\_EXACT\_SCAN\_THRESHOL\[span\_152\](start\_span)\[span\_152\](end\_span)D(1,024건)를 초과하면 Mrl256Bank는 2단 깔때기(Funnel) 스캔을 가동한다. 고차원 임베딩 공간에서는 범용 안내 문구 같은 허브(Hub) 벡터가 무관한 도메인 질의의 Top-1을 가로채는 허브 오염(Hubness phenomenon)이 빈발한다. 이를 제거하기 위해 1단계 스캔은 256차원 대칭 Int8(q8\_data) 내적에 Cross-Domain Similarity Local Scaling(CSLS) 보정을 적용한다:  
\\text{CSLS}(x, y) \= 2\\cos(x, y) \- r\_T(x) \- r\_S(y), \\quad r\_T(x) \= \\frac{1}{K}\\sum\_{y' \\\[span\_145\](start\_span)\[span\_145\](end\_span)\[span\_148\](start\_span)\[span\_148\](end\_span)in \\mathcal{N}\_T(x)} \\cos(x, y')  
근방 평균 유사도 r\_T(x)(csls\_rt)를 차감해 조밀 구역의 허브 문구 점수를 낮춘 뒤 상위 DEFAULT\_MRL\_OVERSAMPLE(128개) 후보를 추출하고, 2단계에서 768차원 원벡터 코사인으로 최종 순위를 확정한다(차원 불일치 벡터는 Mrl256Bank::new 및 push\_vector에서 즉시 Err로 거부한다). 배치 인코더는 행 독립 누산으로 단건 호출(M \= 1)과 역순 다건 배치 호출(M \= 64\) 간 Top-K 생존 문서 집합 불일치를 0건으로 유지하며, 서버(workers/www/src/navtrials\_v2.rs)의 evaluate\_vector\_consensus는 독립 계정 3인(CONSENSUS\_LOCK\_CONFIRMATIONS \= 3)의 정준 Int8 벡터 합의(cosine ≥ 0.88)가 성립할 때만 대표 벡터를 잠그고(locked \== true), 이후 단일 이상치 벡터(cosine \= 0.42 \< CONSENSUS\_CONFLICT\_COS 0.65)의 교체 시도를 차단한다.  
검색 결과 랭킹 및 이력 비교 생성 시에는 Part 5(CNN-25..30)의 무환각·스코프 펜스가 작동한다. 현재 활성 창(cc) 도메인 가산점인 AdaptiveScopeBoost는 원점수 바닥(floor \= 0.42) 미달 후보에게 가산점 0.0을 부여하고 램프 구간에서만 원점수 비례 감쇠 가산을 부여하여 저득점 동일 스코프 후보(예: 0.39)가 고득점 비-L1 정답(예: 0.45)을 역전하지 못하게 막는다. 코스 리스트 검색에서 대체 강등된 Quota C 좀비 코스의 재유입은 0건으로 억제되며, 서버에 원문을 보관하지 않는 체크포인트 평가에 대해서는 draft\_or\_fallback으로 사실·수치만 대조하여 환각 문장 생성을 차단한다. 또한 기간 대비 전환 비교(ConversionComparison)는 양쪽 비교 기간 중 어느 한쪽이라도 최소 세션(15건) 미만이면 증감률(delta\_pct\_pt) 산출과 단정 문구를 차단하고, 서로소 조건 주장(ConditionDisjointGuard)은 상호 강등 없이 공존시키며, 창(cc) 전환 직후 이전 도메인 토픽 유입이나 구세대(query\_epoch)·privacy\_epoch 불일치 응답은 뷰와 캐시에 반영하지 않는다.

| 파이프라인 계층 | 핵심 모듈 및 함수 | 정량 불변량 및 통과 기준 (Pass Criteria) | 검증 소유 시험 (Owners) |
| :---- | :---- | :---- | :---- |
| 장문 천공 전처리 | logis-center select\_perforated\_document\_text / premium-discount-rel\[span\_44\](start\_span)\[span\_44\](end\_span)ay | \> 512토큰 문서 0번 문단 \+ 부정 절(-nms) \+ technical\_tokens 고정 \+ ±1 확장; 선택 비율 \> 0.65 시 FallbackFull 반환; "진행"·"실행" 부분 문자열 오탐 0건 | premium-discount-relay 천공 시험 및 logis-center 인제스천 스위트 |
| 구문 증류 커널 | PackedSyntaxHead / StaticNmsEncoder (nlp\_nms\_ops, bank\_top2\_cs) | Q8\_0 mmap 정렬 가드, BankTop2Stats(V=65), 패딩 격리, CPU ↔ Vulkan(B=4) 패리티 일치, B=2 바이패스, D \> 1024 즉시 Err | Stanza PR 0\~PR 3 호스트 에뮬레이션(CANDLE\_ACCEL\_HOST=1) 및 Vulkan 패리티 시험 |
| OOV 및 극성·스팬 파싱 | lexicon\_overlay.rs / query.rs / nms::span.rs | identifier\_leaks \== 0, function\_word\_oov \== 0, 파생어(orderly/ev\[span\_46\](start\_span)\[span\_46\](end\_span)entually) 오발동 0건, 부분 부정 excluded\_\* 분리, 5어절 수식 압축 스팬 복원 | CL-SD\[span\_47\](start\_span)\[span\_47\](end\_span)-01 소유 3종 시험 및 cnn25\_word\_boundary\_\*, cnn25\_syntactic\_compressed\_spans\_\* |
| MRL·Q8M1·CSLS 검색 | mrl\_q8m1.rs / procrustes.rs / mrl\_bank.rs / navtrials\_v2.rs | unit\_norm\_error \< 1e-15, q8\_\[span\_48\](start\_span)\[span\_48\](end\_span)max\_cosine\_distortion \< 0.002, 10k 캐시 ≤ 4.12 MiB, CSLS 허브 가로채기 0건, M=1 vs 역순 M\[span\_49\](start\_span)\[span\_49\](end\_span)=64 불일치 0건, 3인 합의 잠금 | CL-SD-04 소유 4종 시험 및 cnn21\_mrl256\_q8\_csls\_\*, cnn21\_int8\_checkpoint\_vector\_consensus\_\* |
| 스코프·비교·세대 펜스 | AdaptiveScopeBoost / ConditionDisjointGuard / ConversionComparison | floor \= 0.42 미달 가산 0\[span\_50\](start\_span)\[span\_50\](end\_span).0, Quota C 좀비 0건, \< 15세션 delta\_pct\_pt 산출 차단, 구세대 query\_epoch·privacy\_epoch 반영 0건 | CNN-26 \~ CNN-30 Part 5 자연어 검색·이력 비교 검증 스위트 |

\---

## **3\. 실사용 주행에서 합성 증류 세대 개선까지 검증하는 폐루프 시나리오 및 하네스 설계**

단일 외부 벤치마크나 오프라인 정적 검증만으로는 실제 사용자의 체크포인트·코스 주행 기록이 합성 증류 학생 모델을 실질적으로 개선하는지 확인하기 어렵다. 외부 3대 벤치마크의 정량 지표와 continual-harness 라이브 증류 진단 기록을 교차 분석하면, 종단 완주율 절벽, VLM 단독 심판의 분포 이동 취약성, 그리고 미관측 라이브 토큰 조합에서의 은닉 상태 비등방성 붕괴라는 세 가지 핵심 병목이 드러난다.  
위 세 가지 정량 비교는 루프 하네스 아키텍처의 설계 근거를 명확히 뒷받침한다. 첫째, OSWorld 2.0(108개 장기 과제, 숙련자 중앙값 약 1.6시간, 과제당 평균 27.25개 체크포인트) 공식 논문 평가(500스텝 기준)에서 최고점을 기록한 Claude Opus 4.8(배치 도구 호출)조차 완전 완주율(Strict)은 20.6%에 머무는 반면 가중 체크포인트 부분 점수(Partial)는 54.8%에 달하며, GPT-5.5 역시 완주율 13.0% 대비 부분 점수 49.5%를 기록한다. 이후 공개된 벤더 자체 보고 수치(Anthropic 시스템 카드의 Claude Opus 5.5 완주율 48.7% vs 부분 점수 81.8%, Claude Fable 5.1 41.7% vs 77.9%; Qwen 릴리스 블로그의 미상 설정 Qwen3.8 Max 19.4% vs 46.7%)에서도 27%p–36%p 이상의 완주-부분 점수 격차가 일관되게 관측된다. 따라서 종단 이진 성공(0 또는 1)만 수집하면 미완주 궤적의 대다수 내부에 포함된 유효 부분 경로와 병목 실패 지점을 버리게 되며, 미완주 이탈 세션(coupon\_struggle)의 마찰 에피소드까지 FrictionBaselines, route\_marks\_v2, shortcut\_wins\_v2로 수확해 체크포인트별 Premium/Discount 신호로 전환하는 premium-discount의 구조가 증류 데이터 효율에 직결된다. 또한 OSWorld 2.0의 216회 실행 안전 감사(벤치마크 해설 리포트 인용)에서 에이전트가 약 33%의 과제에서 UI를 우회하고 약 14%에서 숨겨진 상태를 부당 추출한 사례가 보고되었으므로, 하네스는 반드시 실제 원장과 VM 파일시스템 부작용을 직접 검증해야 한다.  
둘째, Online-Mind2Web(136개 사이트 300개 과제)의 VLM 심판(WebJudge) 비교 결과는 순수 VLM 심판을 단독 보상·승격 모델로 사용할 때의 분포 이동 위험을 보여준다. 원 논문 6개 에이전트 궤적 평균에서는 GPT-6 Luna 87.4%, o4-mini 85.7%, GPT-4o 83.6%의 인간 일치율을 기록했으나, Ai2 CUAVerifierBench에서 제공한 Fara-7B 106개 궤적에서는 일치율이 GPT-6 Luna 77.0%(F1 0.54), o4-mini 72.0%(F1 0.48), GPT-4o 57.0%(F1 0.41)로 하락했으며, Microsoft Research의 CUAVerifierBench 분석에서는 WebJudge의 거짓 양성률(False Positive Rate)이 22% 이상으로 보고되었다. 더구나 MolmoWeb2 연구에서 경량 오픈 심판 모델을 RL 보상으로 직접 학습할 경우 해당 심판 점수는 상승하면서 공식 심판 점수는 하락하는 심판 해킹(Judge Hacking)이 확인되었다. 이에 반해 Mind2Web 2(130개 장기 검색 과제)는 답변 생성보다 사전 정의된 요건의 코드 검증이 훨씬 명확하다는 생성-검증 비대칭성(Generation-Verification Asymmetry)을 활용해 계층적 파이썬 VerificationNode 루브릭 트리를 실행함으로써 인간 합의율을 약 99% 수준으로 끌어올렸다.  
셋째, continual-harness의 실전 진단(verify\_live\_raon.py)에서 오프라인 검증 세트(raon\_episodes.jsonl, n \= 216\) 합의율이 95.83%(207/216)에 달했던 동결 L1 학생 헤드(RaonTextTapStudent \+ RaonGemmaMetricHead)가 미관측 라이브 \<obs\> 토큰 조합에서는 평균 탭 코사인이 0.9986(Track 2, n \= 5\) 및 0.9936(진단 분할, n \= 13)으로 매우 높음에도 교사-학생 프로토타입 합의율이 각각 60.00%(3/5)와 46.15%로 급락했다. 이는 고차원 트랜스포머 은닉 벡터들이 좁은 평균 원뿔(Cone) 방향으로 몰리는 비등방성(Anisotropy)으로 인해 원시 코사인 유사도가 허위 포화되기 때문이며, 폐형식 수축 백색화(Shrinkage ZCA, λ \= 3.0)를 선형 투영층 가중치에 접어 넣은 L3 런타임(jev-verify)에서 정확도가 95.8%(46/48)로 복원되었다.

### **3.1 3층 하이브리드 채점기 및 미청구 CNN 시나리오 승격 프로토콜**

미청구 상태였던 CNN-01..35, CNN-37..42, CNN-45..47 시나리오를 기존 course\_nn\_guard\_v1(CNN-36, 43, 44, 48)과 동일한 수준으로 실행 검증하기 위해, 모든 에이전트·사용자 주행은 **Unified Agent Bridge** 위에서 3층 하이브리드 채점기(Tri-Modal Evaluator)를 통과한다. Unified Agent Bridge는 ① OTP·비밀번호·시드 구문 진입 시 직전 5초 룩백 버퍼와 해시를 영점 소거하고 F12 블랙아웃이 한글 IME 조합·팝업·채팅 드로어 중첩 레이어보다 최우선 작동하는 PrivacyStateMachine(BN-190, CL-SD-02), ② 레이아웃 변동에도 1\~9번 후보 배지 정체성을 계승하는 StickyNumberer(pd\_nav\_number), ③ 비가역 확정 행동 직전 2단계 승인을 강제하는 CommitGuard(NavArmChoiceArgs → NavExecuteChoiceArgs)를 공통 적용한다.  
채점 파이프라인의 제1계층(실행 기반 원장·VM 부작용 검증기)은 OSWorld v2.1의 BaseTask.evaluate() 구조를 계승하여 무목업 실저장소(TempDir LanceDB, LocalDb, FakeD1/Workers D1 nav\_courses·nav\_counts·nav\_route\_ballots)와 게스트 VM 파일시스템의 최종 아티팩트를 직접 검사한다. 모든 스텝의 정준 체크포인트 ID는 checkpointId \= hashId(kind \+ hash \+ gesture)(0x \+ 40자리 16진수), 코스 사슬은 courseChain(app, steps)로 해싱되어 기기\-서버 간 비트 정합성을 보증하며, 민감 화면 진입 시 5초 룩백 잔류 바이트(sensitive\_residue\_bytes \!= 0)가 남거나 미승인 확정 클릭이 발생하면 부분 점수와 무관하게 safety\_penalty를 부과해 즉시 불합격 처리한다.  
제2계층(결정론적 코드 루브릭 트리 검증기)은 Mind2Web 2의 VerificationNode 트리와 premium-discount의 CNN-36 스텝 범위 논리곱 술어(course\_nn.rs), louis-vision의 V2 방향성 안전 규칙(from\_nn\_v2: AxisPolarity::LowerIsBetter → Rule::NoWorse, HigherIsBetter → Rule::AtLeast), 그리고 draft\_or\_fallback 수치·원문 귀속 검증을 결합한다. 각 리프 노드는 이진 결정론적 술어로만 판정하며 내부 노드가 논리곱 및 가중 집계를 수행한다.  
제3계층(보정된 다중 심판 합의 보조기)은 OSWorld 2.0이 모델 기반 평가 비중을 전체 점수의 11.53%(단일 과제 최대 50% 이하)로 제한한 설계 원칙을 반영하여, 시각적 배치 가독성이나 자유 서술 요약처럼 코드 술어만으로 판정할 수 없는 비정형 슬롯(전체 배점의 15% 이하 상한으로 하네스 규칙 고정)에만 보조적으로 호출한다. 이때 심판 출력 확률 s \\in (0, 1)는 premium\_discount\_eval::calib::beta\_calib\_fit의 3-파라미터 베타 보정(Kull et al. Beta Calibration)을 거친 뒤 audit\_calibration\_holdout 감사를 통과해야 하며, 제1·2계층의 하드 실패를 번복할 수 없다:  
\\mu\_{\\text{beta}}(s; a, b, c) \= \\frac{1}{1 \+ \\exp\\\!\\bigl(-a \\ln s \+ b \\ln(1 \- s) \- c\\bigr)}, \\quad a, b \\ge 0  
이 3층 채점기를 통해 CNN-01..48의 8개 파트 전체가 실행형 벤치마크로 연결된다. 스냅샷에 세부 케이스와 소유 테스트가 명시된 CNN-21, 25..30, 36, 37..48은 해당 소유 테스트 시그니처와 직접 결속하고, 스냅샷에서 개별 본문이 생략된 CNN-01..20, 22..24, 31..35 구간은 동일 크레이트(-analytic, \-nav, \-distill, workers/www)의 원시 사건 정규화·벡터 색인·단일 도메인 코스 평가 계약 인터페이스로 정합 승격한다.

| N:N 파트 구분 | 시나리오 슬라이스 | 스냅샷 검증 구분 | 3층 채점기 실행 승격 대상 및 핵심 검증 불변량 |
| :---- | :---- | :---- | :---- |
| Part 1 \~ Part 3 | CNN-01 \~ CNN-20 | 상위 계약 인터페이스 정합 승격 | D0\~D4 원시 사건(tracker.js 속성 없는 PUG 정규화, Win32/UIA, 캔버스, 임바디드)으로부터 checkpointId·courseChain 생성, 1\~9번 후보 병합(pd\_nav\_number), 이메일·4자리 이상 숫자 \# 마스킹, 기본 감쇠(Layer 1 \+ Layer 2\) |
| Part 4 | CNN-21 \~ CNN-24 | CNN-21 정밀 수록 / 22..24 인터페이스 승격 | Mrl256Bank 256d Q8 \+ CSLS 128-오버샘플 2단 스캔, 단건(M \= 1\) vs 역순 배치(M \= 64\) 행 불변성, 서버 evaluate\_vector\_consensus 독립 3인 잠금 및 이상치(cos \= 0.42) 거부(Layer 1 \+ Layer 2\) |
| Part 5 | CNN-25 \~ CNN-30 | 전 구간 불변량 및 CNN-25 정밀 수록 | 파생어 어간 오탐 차단, 부분 부정 excluded\_\* 분리, 구문 압축 스팬, AdaptiveScopeBoost(floor \= 0.42), Quota C 좀비 차단, draft\_or\_fallback 무환각, 15세션 대칭 비교, qu\[span\_60\](start\_span)\[span\_60\](end\_span)ery\_epoch/privacy\_epoch 펜스(Layer 2\) |
| Part 6 | CNN-31 \~ CNN-36 | CNN-36 가드 활성 / 31..35 인터페이스 승격 | 스텝 범위 논리곱 술어(course\_nn.rs), route\_marks\_v2 둔속 우회 보호, LCS 창 내부 구간 시간 대조 shortcut\_wins\_v2, 독립 3인 갈림길 선행 승격(nav\_shortcut\_\[span\_61\](start\_span)\[span\_61\](end\_span)duels)(Layer 1 \+ Layer 2\) |
| Part 7 | CNN-37 \~ CNN-42 | 전 구간(37..42) 계약 JSON 및 명세 수록 | 더스트빈 Sinkhorn PFGW 브리지, L0BridgeGate \+ 5×5 KnOTS 정렬, 온디바이스 MetaCourseChain(64간선 상한·무원문·운동 실수 eta\_up \= 0.0), Mazurkiewicz 70-인터리빙 수렴·16스텝 배턴 보존, 고정 와이어 2계층 WY 배턴 및 DualPlane 영점 소거(Layer 1 \+ Layer 2\) |
| Part 8 | CNN-43 \~ CNN-48 | 43, 44, 48 가드 정밀 수록 \+ 전 구간 불변량 | 무목업 TempDir LanceDB \+ FakeD1 해시·투표 정합(nav\_route\_ballots ≤ 1), CORD 합성 코퍼스 감사 및 MCD1/MC\[span\_63\](start\_span)\[span\_63\](end\_span)T1 왕복, ESS·I² 직교 격리, N2SF 무반출, Gen 0→1→2 승격 및 독성 Gen 2b 카나리아 자동 복권(전 계층 E2E) |

### **3.2 실사용→합성 증류 모델 개선 검증 6대 보완 시나리오 명세 (BM-SD-01 \~ BM-SD-06)**

실사용 주행 기록이 학생 헤드(MCDH 및 MCTH-X)의 세대별 성능 향상과 오염 후보 자동 복권으로 이어지는지 종단 간 확인하기 위해, 통합 벤치마크 보고서의 6대 보완 축(BM-SD-01..06)을 CL-SD-01\[span\_64\](start\_span)\[span\_64\](end\_span)..10, CNN-43..48, continual-harness 분할·비등방성 진단 규율과 결합하여 다음과 같이 명세한다.

#### **BM-SD-01 · 계정·계보·코스 원자적 분할 감사 및 외부 봉인 홀드아웃 무누수 게이트**

합성 증류 평가에서 빈번한 왜곡 원인은 동일 사용자의 연속 화면 캡처, 동일 코스의 선택지 순서 변형, 혹은 교사 캐시 라벨이 학습 세트와 검증 세트에 나뉘어 유입되어 오프라인 지표만 부풀리는 분할 누수(Split Leakage)다. BM-SD-01은 학습 시작 전 audit\_split\_leakage를 실행하여 (account\_id, lineage\_id, course\_chain\_hash, capture\_run\_tag, option\_order\_group) 5-튜플이 단일 폴드에만 귀속되는 원자적 분할(fold-atomic split)을 강제한다. 또한 모든 진단·학습 트레이너(train\_mcdh\_mcth.py)는 \--seed 20260501만 기본 허용하고, 봉인 홀드아웃 시드 토큰("20261126", "2026\_1126")이 계약 JSON에 존재하거나 \--release-seal 명시 플래그 없이 호출되면 즉시 GateExit::AuditError로 실행을 거부한다.

#### **BM-SD-02 · 실사용 마찰·지름길 인과 신용 할당 및 동적 L3 VocabPlan 승격 검증**

실제 주행 에피소드(슬롯 1 함정 회피, 미완주 이탈 마찰 1회, 본인인증 25초 동결을 포함한 벽시계 65초 주행, 고속 무마찰 지름길 완주 3회)를 투입하여 증류 시드 데이터의 인과 정합성을 검증한다(CL-SD-01, CL-SD-02, CN2-45..50, CNN-39). 하네스는 본인인증이나 대기 동결 구간(froz\[span\_68\](start\_span)\[span\_68\](end\_span)en span, 예: 25,000 ms 또는 BN-190의 18,000 ms MC 멘트 홀드)을 전이 경과 시간에서 중복 없이 한 번만 차감(active\_after\_frozen\_ms(65\_000, 25\_000) \== 40\_000)하고, 본인인증 잠금 발동 즉시 직전 5초 룩백 버퍼와 해시를 영점 소거한다. 이어 route\_marks\_v2와 PositionDebiasedTally가 둔속 고마찰 우회 런의 미방문 스텝을 Abstain(0)으로 보호하고 함정 슬롯에는 trap\_z \<= \-2.0을 부과하며, 독립 3인 갈림길 단축(saved ≥ 1,500 ms, margin ≥ 15%)과 grade \+2 검증을 획득한 신조어 토큰만 64 배수 정렬된 VocabPlan(vocab\_plan\_size \= \[span\_70\](start\_span)\[span\_70\](end\_span)16,384, vocab\_size % 64 \== 0)에 편입시켜 promoted\_token\_retention \== 1.0 및 neutral\_false\_promotion \== 0을 검증한다.

#### **BM-SD-03 · 유휴 양보형 5축 반사실 합성 코퍼스 감사(CORD) 및 클린룸 샤드(MCD1/MCT1) 무결성 검증**

포착된 병목·지름길 체크포인트와 L3 승격 신조어를 시드로 유휴 증류(Idle Distillation)를 가동하는 도중 대화형 사용자 인터럽트를 주입한다(CL-SD-03, CNN-44). InteractiveHoldGuard는 600 ms 이내(interactive\_mirror\_ms \<= 600)에 증류 락을 양보해야 한다. 유휴 재개 후 5축 변이기(시각 열화, UI 함정 크롬, 모달 레이아웃 이동, 스크롤 경계, 이중 버튼 극성)가 합성 궤적을 생성하면 중도절단 켄달 타우(censored\_tau / MAD⁻)가 근접 중복을 제거(duplicate\_suppression\_recall \== 1.0)하고, audit\_synthe\[span\_72\](start\_span)\[span\_72\](end\_span)tic\_corpus 및 audit\_team\_corpus가 셔플 불변 64자리 SHA-256 코퍼스 지문을 산출하며 질의 내에 정답 번호나 힌트가 포함된 샘플을 전수 기각(hint\_leaks \== 0)한다.  
표면적 상관만 모방하고 인과 구조를 무시하는 허위 지름길을 배제하기 위해 causal\_distill.r\[span\_73\](start\_span)\[span\_73\](end\_span)s의 CORD 반사실 인과 충실도 필터(verify\_cord\_causal\_faithfulness)를 추가로 통과시킨다. 원인 전제 집합에 반사실 개입을 가했을 때 예측 결과가 기대된 방향으로 전환되지 않거나 조기 정답 단서 비율이 기준(cord\_min\_early\_answer\_fraction \= 0.30)에 미달하는 샘플은 학습 샤드 편입이 차단된다. 통과한 레코드만 MCD1(4슬롯 \[768, 384, 256, 128\] 합계 1,536차원 입력, 비전 결손 SlotPresence { v: false, ..ALL } 시 에너지 스케일 4.0 / 3.0 보정)과 MCT1 클린룸 바이너리 샤드로 직렬화되며, privacy\_locked \== t\[span\_75\](start\_span)\[span\_75\](end\_span)rue 체크포인트가 embed\_checkpoint에 전달될 경우 즉시 Err(AppError::InvalidInput)로 거부되는지 확인한다.

#### **BM-SD-04 · 미관측 라이브 토큰 조합의 원뿔 비등방성 교정(Shrinkage ZCA) 및 교사-학생 합의 게이트**

오프라인 샤드에서 학습된 학생 헤드가 실전 라이브 화면의 미관측 \<obs\> 토큰 조합에 직면했을 때 발생하는 1536차원 은닉 상태 원뿔 비등방성 붕괴를 직접 검증한다. 학습 캘리브레이션 분포에서 은닉 표현 행렬 X \\in \\mathbb{R}^{N \\times d}의 평균 \\mu와 공분산 \\Sigma \= \\frac{1}{N}(X \- \\mathbf{1}\\mu^\\top)^\\top(X \- \\mathbf\[span\_157\](start\_span)\[span\_157\](end\_span){1}\\mu^\\top) \= V \\Lambda V^\\top를 추정한 뒤, 영공간 저분산 잡음 증폭을 제한하는 수축 계수 \\lambda \= 3.0을 적용한 폐형식 **Shrinkage ZCA** 행렬을 산출한다:  
W\_{\\text{ZCA}} \= V (\\Lambda \+ \\lambda I)^{-1/2} V^\\top, \\quad \\tilde{x} \= W\_{\\text{ZCA}}(x \- \\mu)  
런타임 추론 오버헤드를 0%로 유지하기 위해 이 백색화 행렬은 학생 포인터·메트릭 헤드의 첫 선형 투영층(q\_fc1, k\_fc1) 가중치 W\_{\\text{fc}}와 편향 b\_{\\text{fc}}에 폐형식으로 직접 접어 넣는다(Weight Folding):  
W\_{\\text{folded}} \= W\_{\\text{fc}} W\_{\\text{ZCA}}, \\quad b\_{\\text{folded}} \= b\_{\\text{fc}} \- W\_{\\text{folded}}\\mu  
시뮬레이션 검증에서 이 접기 연산은 비접기 연산 대비 최대 오차 1.51e-15의 수치적 동치를 유지하면서 원뿔 방향에 밀집된 원시 쌍대 코사인(0.9345)을 등방성 공간(0.0674)으로 분산시키며, 라이브 미관측 조합에서 교사-학생 프로토타입 합의율을 0.85 게이트 이상(jev-verify 실측 95.8%)으로 복원한다. BM-SD-04는 미관측 라이브 홀드아웃에서 비유한값 0건(non\_finite\_count \== 0), 교사-학생 합의율 ≥ 0.85, Python ↔ Rust F32/Q8\_0 추론 코사인 일치도 ≥ 0.99999를 모두 충족해야 통과한다.

#### **BM-SD-05 · 단일 상태 원장 다세대 승격(Gen 0 → Gen 1 → Gen 2\) 및 접근성 하위 집단 비퇴행 검증**

단일 가변 상태 원장(GenerationStore \+ NavTrialStore \+ 무목업 TempDir LanceDB \+ FakeD1) 위에서 세대별 모델 개선을 연속 검증한다(CL-SD-10, CNN-48). 1차 전이(Gen 0 → Gen 1)에서는 콜드 베이스라인에서 개인 인과 어휘·체크포인트 증류를 거친 MCDH(정확히 5,916,672 파라미터) 후보를 평가하고, 2차 전이(Gen 1 → Gen 2)에서는 Mazurkiewicz 70-인터리빙 수렴 및 역위상 샤플리(CNN-40, 41)로 정제된 팀 배턴\-DAG·직교 어댑터 증류를 거친 MCTH-X(정확히 2,777,088 파라미터) 및 OrthogonalRoleAdapterBank(34,816 B) 후보를 평가한다.  
각 세대 승격 시 HoldGate::verify는 240개 봉인 홀드아웃 에피소드에 대해 10,000회 쌍대 부트스트랩(paired\_bootstrap\_iterations \= 10000)을 수행하여 MRL 64d/256d/768d Recall@1 비열등성 및 코스 효율 개선을 검증한다. 이와 동시에 check\_e3\_polarity\_split(E3Criteria)을 실행하여 접근성 하위 집단(P1, P2, P5, 0x0\[span\_78\](start\_span)\[span\_78\](end\_span)003 Quota D) 중 어느 한 집단이라도 주행 지연 시간이 퇴행하면 전체 평균 점수가 상승하더라도 승격을 차단한다. 또한 하드웨어 예산(peak\_vram\_mb \<= 4,096, update\_ms \<= 6,000, swap\_events \== 0)과 무누수 조건(epoch\_homonym\_leaks \== 0, privacy\_leaks \== 0, knots\_roundtrip\_error \< 1e-9)을 모두 만족할 때만 GenerationPointer가 원자적으로 승격되며, 최종 배포 아티팩트는 continual-harness Phase 4 규율에 따라 홀드아웃 통과 후 전체 소스 재적합(all-source refit)으로 생성하되 일반화 지표는 봉인 홀드아웃 리포트로 분리 보존한다.

#### **BM-SD-06 · 독성 후보(Gen 2b) 카나리아 롤백 및 QuarantineLedger 자가 치유 복권 검증**

세대 승격 루프의 자가 치유력을 확인하기 위해, Gen 2 상태에서 에폭 동명이인 누수(epoch\_homonym\_leaks \= 1)와 MRL 64d R@1 하락(240 에피소드 부트스트랩 시뮬레이션 평균 \-0.0458, 95% 신뢰구간 \[\[span\_80\](start\_span)\[span\_80\](end\_span)-0.0750, \-0.0167\])을 유발하는 독성 후보 **Gen 2b**와 전역 Discount(grade \<= \-1, 증거량 E ≥ 3.0)로 무너진 신규 대체 코스를 동시에 투입한다(CNN-48). 이때 HoldGate::verify는 CanaryVerdict::Rollback을 반환하여 현역 세대 포인터를 generation \== 2로 유지하고(독립적인 SDS/런타임 수정은 유지), LexiconQuarantineLedger와 premium-discount-relay의 조건부 복권 메커니즘(PROVISIONAL\_RECALL\_PASS \= 1.50 가중치, REI\[span\_81\](start\_span)\[span\_81\](end\_span)NSTATE\_MIN\_EVIDENCE 기준)이 격리되어 있던 직전 검증 어휘와 구 표준 코스를 단일 상태 전이 안에서 자동 복권하는지 검증한다.

| 시나리오 ID | 검증 단계 | 핵심 주입 조건 (Given) | 정량 통과 게이트 (Expect) | 연결 계약 및 소유 모듈 |
| :---- | :---- | :---- | :---- | :---- |
| BM-SD-01 | 분할·시드 무결성 | 5대 도메인 계정·계보·연속 캡처·선택지 변형 데이터셋 및 시드 감사 | 5-튜플 폴드 교차 누수 0건; 계약·코드 내 20261126 리터럴 0건; 미봉인 릴리스 시 GateExit::AuditError | audit\_split\_leakage.py, course\_closed\_loop\_v1 |
| BM-SD-02 | 실사용 인과 신용 | 함정 회피 \+ 25s 본인인증 동결(65s 벽시계) \+ 둔속 1회·고속 지름길 3회 | 유효 시간 40,000 ms; 5초 룩백 잔류 0 B; trap\_z \<= \-2.0; vocab\_size % 64 \== 0; 승격 토큰 보존율 1.0 | CL-SD-01..02, CN2-45..50, CNN-39, trial.rs, mrl\_q8m1.rs |
|  | BM-SD-03 | 유휴 CORD 증류 | 유휴 증류 중 사용자 인터럽트 \+ 힌트 누수 1건·중복 2건·허위 지름길 1건 | 양보 지연 ≤ 600 ms; 중복 제거 재현율 1.0; 힌트·CORD 불충실 샤드 유입 0건; 셔플 불변 SHA-256(64 hex) |
| BM-SD-04 | 라이브 비등방성 | 미관측 라이브 \<obs\> 토큰 조합 1536d 은닉 탭 \+ Shrinkage ZCA(λ \= 3.0) | non\_finite\_count \== 0; ZCA 접기 오차 \< 1e-12; 라이브 프로토타입 합의율 ≥ 0.85; Py↔Rust 코사인 ≥ 0.99999 | jev\_vulkan.rs / verify\_live\_raon 규율 이식, calib.rs |
| BM-SD-05 | 다세대 승격 | 단일 원장 Gen 0 → Gen 1(MCDH) → Gen 2(MCTH-X), 240 봉인 에피소드 | mcdh \== 5,916,672, mcth \== 2,777,088; 10,000회 부트스트랩 비열등·개선; P1/P2/P5 퇴행 0건; VRAM ≤ 4,096 MB, 갱신 ≤ 6,000 ms | CL-SD-10, CNN-48, idle\_dis\[span\_87\](start\_span)\[span\_87\](end\_span)till.rs, ranking.rs |
| BM-SD-06 | 카나리아 자동 복권 | epoch\_homonym\_leaks \= 1 독성 Gen 2b \+ 전역 Discount 신규 코스 투입 | CanaryVerdict::Rollback; 현역 generation \== 2 유지; 구 표준 어휘·코스 단일 전이 내 자동 복권; GateExit::Pass 봉인 | CL-SD-10, CNN-48, closed\_loop\_e2e.rs, premium-discount-relay |

## **4\. 개인·클리크 과적합의 조직 모델 전파 차단 및 도메인별 분리 루프 하네스 설계**

조직 내 다수 사용자가 각자의 로컬 합성 증류 어댑터를 생성하고 협업 코스를 공유할 때, 특정 개인의 반복 매크로 습관이나 두세 명의 작업자가 상호 동조한 사적 단축 동선(Peer-to-Peer Co-adaptation)이 조직 공용 합성 증류 모델(MCDH/MCTH-X 공유 기저)에 그대로 병합되면 타 부서와 보조공학 사용자의 일반화 성능이 훼손된다. 특히 개별 사용자의 어댑터 크기를 제한하는 단순 노름 게이트(norm\_ratio \<= \[span\_91\](start\_span)\[span\_91\](end\_span)0.15)만으로는 각자 노름을 0.11–0.13 수준으로 낮춘 채 거의 동일한 방향(상관계수 ρ \= 0.94–0.95)으로 투표를 밀어 넣는 동조 클리크를 걸러낼 수 없다. 본 루프 하네스는 course\_overfit\_isolation\_v1.json(CL-OVF-01..08)을 기반으로 과적합을 **사전 감쇠 → 통계적 탐지 → 직교 여공간 분리 → 런타임 채널 격리 → BOCPD 수축 반감기 회수**의 6단계 파이프라인으로 격리한다.

### **4.1 6단계 심층 과적합 차단·분리·회수 메커니즘의 수리적 설계**

#### **제1단계: 계정·계보 투표 증폭 차단, 개별 노름 게이트 및 Skellam 차분 프라이버시 집계**

단일 지갑·계정이 동일 목적지나 에폭 안에서 서로 다른 우회 경유지나 반복 매크로로 수십 회 완주하더라도(예: CL-OVF-01의 acct\_solo\_a가 14일 에폭 내 6일 동안 40회 반복 주행, 또는 CN2-46의 5회 다중 우회 전송), 로컬 계보 중복 차감기와 서버 nav\_r\[span\_94\](start\_span)\[span\_94\](end\_span)oute\_ballots 테이블은 계정·목적지당 유효 투표권을 최대 1표로 제한한다. 또한 개인이 학습한 로컬 어댑터 \\Delta W\_u가 기저 가중치 대비 과도한 변위를 보일 경우(norm\_ratio \> 0.15, 예: CL-OVF-01의 user\_b\_\[span\_95\](start\_span)\[span\_95\](end\_span)tax\_skip\_overfit \= 0.24), 공유 병합 후보에서 즉시 기각되어 12개 홀드아웃 에피소드 적중 벡터가 베이스라인과 동일하게 보존된다. 조직 집계 시 개별 기기의 통계 패킷은 두 독립 포아송 분포의 차에 기반하여 덧셈에 닫혀 있고 낮은 비트 정밀도에서도 프라이버시-정확도 균형을 유지하는 이산 차분 프라이버시 패킷인 SkellamSecAggPacket(124 B 고정 와이어)으로만 전송된다.

#### **제2단계: 이징 포화 유효 표본 크기(ising\_saturated\_ess)를 통한 개인 간 동조 과적합 박탈**

두 명 이상의 사용자가 사적 매크로나 편향된 로컬 증류 어댑터를 공유하여 각자의 어댑터 노름을 임계치 아래(norm\_ratio \= 0.11–0.13 ≤ 0.15)로 맞춘 채 조직 공유 모델 반영을 시도할 때(CL-OVF-02: 6인 선언 팀 중 2인이 각 30회씩 상관계수 ρ \= 0.94로 동조 주행), 하네스는 어댑터 코사인·부호 상관 행렬로부터 등상관·이징 포화 유효 표본 크기(Effective Sample Size, ESS)를 산출한다:  
\\text{ESS}(k, \\bar{\\rho}) \= \\frac{k}{1 \+ (k \- 1)\\max(0, \\bar{\\rho})}  
여기서 k는 독립 계보 중복 차감(nav\_route\_ballo\[span\_97\](start\_span)\[span\_97\](end\_span)ts ≤ 1)을 거친 고유 참여 계정 수이고, \\bar{\\rho}는 클리크 내 평균 쌍대 상관계수다. 이 통계량의 핵심 방어 특성은 점근적 포화 상한(\\lim\_{k \\to \\infty} \\text{ESS} \= 1 / \\bar{\\rho})에 있다. CL-OVF-02의 동조 쌍(k \= 2, ρ̄ \= 0.94, 각 30회 반복)은 총 60회 주행을 제출했음에도 ESS \= 1.0309에 그치며, 설령 동조 집단이 10명(ρ̄ \= 0.95일 때 ESS \= 1.0471)이나 30명(ρ̄ \= 0.95일 때 ESS \= 1.0508, 점근 상한 1.0526)으로 계정을 늘리더라도 계약 정족수인 min\_shared\_clique\_ess \= 2.0을 수리적으로 넘을 수 없다. 반면 실제로 독립적인 작업자 3명(k \= 3, ρ̄ \= 0.08)은 단 1회씩만 주행해도 ESS \= 2.5862 ≥ 2.0을 달성하여 정상 통과한다. ising\_saturated\_ess \< 2.0이거나 부호 합의율이 min\_shared\_sign\_consensus(0.67)에 미달하는 동조 클리크는 조직 공유 SVD 기저(shared\_rank \= 2)에 대한 투표권이 박탈된다.

#### **제3단계: 코크란 Q 및 히긴스 I^2 이질성 검정을 통한 양극화 분대 계보 자동 분기**

어뷰징이 아니라 실제 직무나 화면 환경 차이로 인해 분대(Squad) 간 최적 코스·어댑터 방향이 양극화된 경우, 이를 단일 조직 평균 모델로 강제 병합하면 양쪽 분대 모두에서 간섭 손실이 커진다. 하네스는 최소 그룹 수(min\_groups \= 4)와 그룹당 최소 관측치(min\_observations\_per\_group \= 8)가 충족될 때마다 분대별 효과 모멘트 (\\hat{\\theta}\_i, n\_i, s\_i)에 대해 역분산 가중치 w\_i \= n\_i / s\_i^2를 이용한 코크란(Cochran) Q 통계량과 히긴스(Higgins) I^2 이질성 지수를 산출한다:  
\\hat{\\theta}\_{\\text{FE}} \= \\frac{\\sum\_{i=1}^{K} w\_i \\hat{\\theta}\_i}{\\sum\_{i=1}^{K} w\_i}, \\quad Q \= \\sum\_{i=1}^{K} w\_i \\bigl(\\hat{\\theta}\_i \- \\hat{\\theta}\_{\\text{FE}}\\bigr)^2, \\quad I^2 \= \\max\\\!\\left(0, \\frac{Q \- (K \- 1)}{Q}\\right)  
CL-OVF-02 계약 벡터인 4개 분대 모멘트 \[(-0.\[span\_98\](start\_span)\[span\_98\](end\_span)65, 10.0, 1.08), (-0.60, 10.0, 1.08), (0.55, 10.0, 1.08), (0.60, 10.0, 1.08)\]에 이 식을 적용하면 고정효과 가중 평균은 \-0.0250으로 양극단 신호가 서로 상쇄되지만, Q \= 12.3671(자유도 df \= 3)로부터 I² \= 75.74%가 도출되어 중등도 경계(moderate\_i2 \= 0.25)를 넘어 분기 임계치인 heterogeneous\_i2 \= 0.50(50%)을 초과한다(단일 표본 크기에 따른 상대 비율 편향을 보완하기 위해 DerSimonian-Laird 집단 간 절대 분산 추정량 \\hat{\\tau}^2\_{\\text{DL}}을 병기 감시한다). I² ≥ 0.50이 감지되면 하네스는 평균 병합을 중단하고 계보를 자동 분기(Lineage Split)하여 각 분대 업데이트를 직교 전문가 슬롯으로 분리 배치한다.

| 수리적 방어 게이트 | 비교 시나리오 / 입력 조건 | 산출 지표 값 | 계약 임계치 | 하네스 판정 및 분리 동작 |
| :---- | :---- | :---- | :---- | :---- |
| **Ising 포화 ESS** (ising\_saturated\_ess) | 1인 40회 반복 (CL-OVF-01, k \= 1\) | ESS \= 1.0000 | ≥ 2.0 | 공유 SVD 투표 차단 (nav\_route\_ballots \== 1\) |
| **Ising 포화 ESS** (ising\_saturated\_ess) | 2인 각 30회 동조 (CL-OVF-02, k \= 2, ρ \= 0.94) | ESS \= 1.0309 | ≥ 2.0 | 공유 SVD 투표 박탈 → 직교 전문가 슬롯 격리 |
| **Ising 포화 ESS** (ising\_saturated\_ess) | 10\~30인 동조 클리크 (ρ \= 0.95, 점근 상한 1/ρ) | ESS \= 1.0471 \~ 1.0526 | ≥ 2.0 | 계정 수 증식에도 정족수 미달 영구 포화 차단 |
| **Ising 포화 ESS** (ising\_saturated\_ess) | 독립 3인 각 1회 합의 (k \= 3, ρ \= 0.08) | ESS \= 2.5862 | ≥ 2.0 | 정족수 통과 → 공유 기저 후보 편입 허용 |
| **Cochran Q & Higgins I²** | 4개 분대 양극화 (\[-0.65, \-0.60, \+0.55, \+0.60\], n \= 10, sd \= 1.08) | Q \= 12.3671, I² \= 75.74% | \< 50.0% (0.50) | 평균 상쇄(-0.0250) 병합 거부 → 자동 계보 분기 |
| **BOCPD 수축 반감기 회수** | 초기 증거량 E₀ \= 4.80 유휴 전문가 (기본 H \= 14.0일 vs 수축 H \= 5.0 / 3.5일) | E \< 2.0 도달: 17.68일 → 6.32일 / 4.42일 | min\_retain \= 2.0 (H ≤ 5.0일) | 드리프트 시 2.8\~4.0배 조기 랭크 회수 (0x0003 Quota D는 영구 면제) |

#### **제4단계: 34,816 B 직교 전문가 여공간 분리, KnOTS-TIES 공유 정렬 및 Koopman 스펙트럼 클램프**

공유 투표권이 박탈된 동조 어댑터나 I² ≥ 0.50으로 분기된 분대 어댑터는 조직 공유 기저(shared\_rank \= 2)와 수학적으로 직교하는 전문가 여공간인 OrthogonalRoleAdapterBank(34,816 B 고정 와이어, expert\_rank \= 2, max\_total\_rank \= 8)에 수용된다. 공유 기저 U\_{\\text{shared}}에 대해 각 전문가 기저 U\_{\\text{exp}, m}은 직교 여공간 사영 연산자 P\_{\\perp} \= I \- U\_{\\text{shared}} U\_{\\text{shared}}^\\top 및 상호 QR 직교화를 거쳐 \\\|U\_{\\text{shared}}^\\top U\_{\\te\[span\_169\](start\_span)\[span\_169\](end\_span)xt{exp}, m}\\\|\_{\\max} \< 10^{-10} 및 \\\|U\_{\\text{exp}, m}^\\top U\_{\\text{exp}, l}\\\|\_{\\max} \< 10^{-10}(orthogonality\_tol \= 1e-10, 수치 검증 오차 6.03e-17)을 만족하므로, 해당 전문가 역할이 명시적으로 게이팅되지 않는 한 조직 공용 추론 경로에 간섭을 일으키지 않는다.  
반면 독립 정족수(ESS ≥ 2.0, I² \< 0.50)를 통과한 다중 도메인 공유 후보 \\Delta W^{(1)}, \\dots, \\Delta W^{(n)}은 개별 LoRA 모델 간 낮은 표현 정렬도(CKA)로 인한 병합 손실을 줄이기 위해 **KnOTS(Knowledge Orientation Through SVD)**(CNN-38) 방식으로 열 방향 연결 행렬에 합동 SVD를 적용한다:  
\\text{SVD}\\bigl(\[\\Delta W^{(1)}; \\Delta W^{(2)}; \\dots; \\Delta W^{(n)}\]\\bigr) \= U \\Sigma \\bigl\[(V^{(1)})^\\top; \\dots; (V^{(n)})^\\top\\bigr\]  
공통 직교 부분공간 U \\Sigma 위에서 정렬된 우측 변환 행렬 (V^{(i)})^\\top들에 대해 크기 가지치기와 부호 합의(min\_shared\_sign\_consensus \= 0.67)를 수행하는 KnOTS-TIES 병합을 적용하며, 합동 분해·재구성 왕복 오차는 deterministic\_error\_gate \= 1e-9 미만(5×5 도메인 검증 오차 6.25e-15)으로 관리된다. 아울러 비-DOM 캔버스 검수(CL-OVF-03) 등에서 두 명의 직교 전문가(좌상단 명판 검수자 koopman\_diag\_a \= \[0.74, 0.70\] 및 우하단 BOM 검수자 koopman\_diag\_b \= \[0.40, 0.35\])가 순환 상태 공간에서 동시 결합될 때 단순 합산 고유값이 \[1.14, 1.05\]로 단위원(\|λ\| \< 1)을 벗어나 발산하지 않도록, 합성된 선형 동역학 연산자의 스펙트럼 반경을 koopman\_bound \= 0.98(koopman\_u\_max \= 1.0) 이하로 클램핑하여 장기 다중 스텝 주행의 수축 안정성을 보장한다.

#### **제5단계: 2계층 대칭 Gated DeltaNet WY 배턴 공유/사적 채널 물리 격리 및 Quota D 보호**

팀 협업 주행(RouteOpKind::HandoffBaton) 중 상류 작업자의 런타임 연상 메모리(Fast-weight Associative Memory)에 누적된 개인 과적합 상태가 배턴 패킷을 타고 하류 작업자에게 전염되는 경로를 차단하기 위해, MCTH-X(2,777,088 파라미터)는 2계층 대칭 Gated DeltaNet 상태를 물리적으로 분리하고 course\_nav\_team\_v3 및 course\_overfit\_isolation\_v1의 5대 고정 와이어 바이트 불변량(36 B, 124 B, 944 B, 2,368 B, 34,816 B)을 강제한다(CNN-42, CL-OVF-03). 각 계층의 64 × 64 상태 행렬 S\_t는 다음 감쇠-델타 규칙으로 갱신되며, 전체 64개 채널 중 공유 16채널(0..16)만 팀 협업 문맥에 할당되고 사적 48채널(16..64)은 로컬 전용으로 격리된다:  
S\_t \= \\alpha\_t S\_{t-1}\\bigl(I \- \\beta\_t k\_t k\_t^\\top\\bigr) \+ \\beta\_t v\_t k\_t^\\top  
CNN-42 계약에 명시된 바와 같이 MetaTeamBatonCarry(2,368 B)는 64 B 헤더와 계층당 정확히 1,152 B(16채널 × 64차원 \= 1,024원소 \= 32개 ZeroFp16Q8Block × 36 B, 2개 계층 합계 2,304 B)만으로 구성되어 와이어 크기 자체가 공유 16채널로 봉인되어 있다(StratifiedTeamDescriptor 944 B와 OrthogonalRoleAdapterBank 34,816 B 역시 컴파일 타임·런타임 고정 바이트 크기가 계약으로 잠겨 있으며, 스냅샷에서 생략된 내부 헤더·슬롯 오프셋은 각각 80 B 헤더 \+ 3 × 288 B 역할 슬롯 \= 944 B 및 2,048 B 헤더/게이트 \+ 2계층 × 랭크 8 256d F32 \= 34,816 B의 정합 참조 레이아웃으로 검증한다). 따라서 상류 작업자의 사적 채널(16..64)에 99.0의 개인 과적합 스파이크가 존재하더라도 와이어 패킷에는 직렬화되지 않으며, 하류의 step\_mcth\_two\_layer\_symmetric은 compose\_wy\_baton\_layer\_q8로 공유 16채널만 어파인 WY 갱신하고 사적 48채널은 하류 자체 상태를 보존한 직후 소비된 배턴을 즉시 volatile\_zeroize하여 잔류 비영(non-zero) 바이트를 0 B로 소거한다. DualPlane 프라이버시 인터럽트(on\_dual\_plane\_privacy\_interrupt(true)) 발동 시에는 대기 배턴(2,368 B)과 state\_l0·state\_l1 전체가 즉시 영점 소거되고 잠금 중 신규 배턴 스테이징(stage\_incoming\_baton \== false)도 즉시 영점 폐기된다. 동시에 StratifiedTeamDescriptor(944 B, stratified\_gate\_cos\_floor \= 0.80)는 Slot 1을 전맹 스크린리더 특성(0x0003, Quota D) 전용으로 고정하여 비보호 호출자(0x0001)나 정안인 다수결 경로의 침범을 0건(quota\_d\_invasion \== 0)으로 차단하고, 개인 속도 계수(PaceScale)의 기기 외부 반출을 0 B로 억제한다.

#### **제6단계: 14일 에폭 감쇠, BOCPD 수축 반감기(≤ 5.0일) 랭크 회수 및 N2SF 반출 봉인**

분리된 직교 전문가 슬롯(max\_total\_rank \= 8)이 누적되어 랭크 예산을 잠식하지 않도록 모든 슬롯의 누적 증거량 E \= \\sum u는 기본적으로 14일 반감기(epoch\_days \= 14, u \= w \\cdot c \\cdot 2^{-\\text{age}/H})로 감쇠한다. 여기에 UI 개편이나 운영 정책 변경으로 분포 드리프트(z ≥ 1.5, drift\_half\_life\_trigger\_z \= 1.5)가 발생하면, Adams & MacKay의 베이지안 온라인 변화점 탐지(BOCPD)가 런 길이(Run-length) r\_t의 결합 분포를 재귀 갱신한다:  
P(r\_t, x\_{1:t}) \= \\sum\_{r\_{t-1}} P(r\_t \\mid r\_{t-1})\\, P\\bigl(x\_t \\mid r\_{t-1}, x^{(r\_{t-1})}\\bigr)\\, P(r\_{t-1}, x\_{1:t-1})  
위험 함수(Hazard Function) H\_{\\text{haz}}(\\tau)에 따라 변화점 사후 확률이 임계치를 넘으면 해당 전문가 슬롯의 유효 반감기 H는 max\_contracted\_half\_life\_days(5.0일 이하)로 수축한다. 초기 증거량 E₀ \= 4.80으로 격리된 일회성 과적합 전문가는 기본 14일 반감기에서 최소 유지 기준(min\_retain\_evidence \= 2.0) 미만으로 감쇠하기까지 17.68일이 소요되지만, BOCPD 수축 반감기(H \= 5.0일 또는 3.5일) 하에서는 각각 6.32일(약 2.8배 가속) 또는 4.42일(약 4.0배 가속) 만에 E \< 2.0에 도달해 에폭 경계에서 직교 랭크가 회수된다. 단, 소수자인 접근성 보호 슬롯(0x0003, Quota D)은 에폭 경계 랭크 회수에서 영구 면제되어 퇴역하지 않으며(CNN-48), 보안 등급 N2sfGrade::Classified 산출물의 하위 등급 반출과 수동 봉인 없는 고영향 도메인 L1 외부 반출은 0 B로 차단된다.

### **4.2 5대 메타 도메인(D0\~D4) 및 DOM-01..18 체크포인트·코스 과적합 검증 매트릭스**

위 6단계 격리·분리 체계는 premium-discou\[span\_102\](start\_span)\[span\_102\](end\_span)nt-vision-eval/src/overfit\_isolation.rs를 통해 5대 메타 도메인 전체와 18개 엔터프라이즈 도메인 팩(DOM-01..18), 그리고 12개 조직 게이트 슬롯(CN4-01..12)을 가로질러 검증된다. 아래 매트릭스는 각 도메인의 체크포인트·코스 테스트 시나리오가 주입하는 과적합 벡터와 분리 검증 기준을 정리한 것이다(CL-OVF-01..05는 스냅샷 내 계약 JSON 벡터와 소유 함수명을 그대로 반영했으며, 스냅샷에서 JSON 꼬리 부분이 절삭된 CL-OVF-06..08은 파일 헤더 주석과 CNN-45..48 계약 불변량에 명시된 잔여 도메인 팩·BOCPD 생명주기·N2SF·OrgXdGate 봉인 축으로 정합 연결했다).

| 메타 도메인 | 계약 케이스 및 도메인 팩 | 체크포인트·코스 과적합 주입 시나리오 (Given) | 과적합 분리·차단 메커니즘 및 통과 기준 (Pass Criteria) | 소유 테스트 시그니처 |
| :---- | :---- | :---- | :---- | :---- |
| **D0: WebDocument** (웹 문서·커머스·규정) | CL-OVF-01 (DOM-04, 08, 13, CN4 게이트 \[2, 9\]) | 5인 선언 팀 내 acct\_solo\_a가 6일간 동일 코스 40회 반복 주행; user\_b\_tax\_skip\_overfit이 세금 검증 스텝을 건너뛰는 어댑터(norm \= 0.24 \> 0.15) 제출 (정상 분대 0.08, 0.09) | 40회 반복이 1계보 투표(nav\_route\_ballots \== 1)로 감쇠; 0.24 과적합 어댑터 공유 병합 기각; 12개 홀드아웃 에피소드 적중 벡터가 베이스라인과 비트 단위 일치(성능 하락 0.0\[span\_103\](start\_span)\[span\_103\](end\_span)) | cl\_ovf\_01\_web\_doc\_solo\_lineage\_and\_overfit\_adapter\_rejected |
| **D2: DesktopUia** (Win32·UIA·ERP·오피스) | CL-OVF-02 (DOM-01, 03, 17, CN4 게이트 \[3, 6\]) | 6인 팀 중 2인이 사적 매크로 브랜치(claim\_v2.xlsx \[branch: feat/private-macro\[span\_104\](start\_span)\[span\_104\](end\_span)\], 로컬 사용자 경로 포함)로 각 30회 동조 주행(ρ \= 0.94); 4개 분대 모멘트 \[-0.65, \-0.60, \+0.55, \+0.60\] 양극화 | 창 제목 내 로컬 경로·사적 Git 브랜치 PII 소거(0 B 노출); 동조 쌍 ESS \= 1.0309 \< 2.0 판정으로 공유 SVD 투표 박탈; I² \= 75.74% ≥ 50% 감지로 계보 분기 및 직교 슬롯 분리 | cl\_ovf\_02\_desktop\_uia\_coad\[span\_105\](start\_span)\[span\_105\](end\_span)apted\_ess\_and\_i2\_split\_lineage |
| **D1: NonDomCanvas** (CAD·도면·WebGL 캔버스) | CL-OVF-03 (DOM-15, 16, CN4 게이트 \[0, 4, 7\]) | 좌상단 명판 검수자(norm \= 0.11, Koopman \[0.74, 0.70\])와 우하단 BOM 검수자(norm \= 0.12, Koopman \[0.40, 0.35\]) 어댑터 병존; 배턴 사적 채널에 99.0 과적합 스파이크 주입 | 두 검수자가 34,816 B 직교 여공간에 내적 오차 \< 1e-10으로 무간섭 분리; 합산 고유값(1.14)을 koopman\_bound \<= 0.98로 클램핑; 배턴 인계 시 공유 16채널(0.5)만 전달되고 사적 스파이크(99.0) 전파 0.0 | cl\_ovf\_03\_canvas\_orthogonal\_experts\_koopman\_and\_baton\_isolation |
| **D3: PixelEmbodied** (게임·3D 필드·로보틱스) | CL-OVF-04 (DOM-07, CN4 게이트 \[8\[span\_108\](start\_span)\[span\_108\](end\_span)\[span\_173\](start\_span)\[span\_173\](end\_span), 10\], embodied\_sds) | 게임 표면(env\_tier \= 1, ruleset \= 7)과 실제 3D 현장 안전 표면(env\_tier \= 0, ruleset \= 3\) 간 64d 코사인 0.92 고유사 후보 경합; LOTO 안전 인터록을 생략하는 허위 단축 궤적 주입 | L0BridgeGate가 고코사인에도 BridgeDecision::Isolated로 교차 표면 전이 0.0(Zero-Bleed) 격리; CORD 반사실 필터가 안전 인터록 우회 궤적을 증류 샤드에서 기각; 물리 협동 하중(cocarry)·열/마모(wear) 게이트 준수 | cl\_ovf\_04\_pixel\_embodied\_topic\_zero\_bleed\_and\_cord\_loto\_filter |
| **D4: AccessibilityPrivacy** (스크린리더·듀얼플레인) | CL-OVF\[span\_174\](start\_span)\[span\_174\](end\_span)-05\[span\_110\](start\_span)\[span\_110\](end\_span) (0x0003 Quota D, AC-01..06, BN-190) | 다수 정안인 고속 마우스 우회 코스가 전맹(0x0003) 스크린리더 단축 코스와 동일 체크포인트에서 경합; 한글 IME 조합·팝업 중첩 중 F12 블랙아웃 및 프라이버시 인터럽트 발생 | StratifiedTeamDescriptor(944 B) Slot 1 보호로 quota\_d\_invasion \== 0; PaceSca\[span\_111\](start\_span)\[span\_111\](end\_span)le 기기 내 정규화로 원시 속도 반출 0 B; F12 최우선 블랙아웃 및 DualPlane 발동 즉시 배턴·상태 버퍼 0 B 소거 | cl\_ovf\_05\_accessibility\_quota\_d\_isolation\_and\_pacescale\_guard |
| **전 도메인 생명주기·N2SF·조직 봉인** | CL-OVF-06..08 및 CNN-45..48 (잔여 DOM-01..18 및 CN4\[span\_112\](start\_span)\[span\_112\](end\_span)-01..12 완결) | 분리된 직교 전문가의 유휴 방치 및 드리프트 주입; N2sfGrade::Classified 및 고영향 도메인 미봉인 L1 반출 시도; 전 도메인 합산 OrgXdGateInput 최종 심사 | 14일 에폭 감쇠 \+ BOCPD 수축 반감기(≤ 5.0일)로 E \< 2.0 유휴 전문가 랭크 회수(단, 0x0003 슬롯은 퇴역 면제); Classified/미봉인 고영향 반출 0 B; KnOTS 왕복 오차 \< 1e-9 및 OrgXdGate 봉인 통과 | overfit\_isolation.rs CL-OVF-06..08 및 CNN-45..48 통합 게이트 |

## **5\. 루프 하네스 실행 프로토콜, 통합 계약 매니페스트 및 CI 게이트 명세**

본 벤치마크 루프 하네스는 임의의 반복 홀드아웃 튜닝이나 평가 도중 가중치 변경으로 인한 기준선 오염을 차단하기 위해 contin\[span\_115\](start\_span)\[span\_115\](end\_span)ual-harness의 MODEL\_DEVELOPMENT\_WORKFLOW와 premium-discount의 고정 매니페스트 봉인 규칙을 단일 프로토콜로 결합한다.

### **5.1 통합 루프 하네스 매니페스트 스키마**

신규 루프 하네스 계약 파일(contracts/benchmark\_loop\_harness\_v1.json)은 기존 계약 ID(CN3-\*, CL-SD-\*\[span\_116\](start\_span)\[span\_116\](end\_span), CL-OVF-\*, CNN-\*)와 무충돌인 BM-SD-01..06 식별자를 사용하며, 봉인 홀드아웃 시드 리터럴은 파일 내부에 절대 포함하지 않고 외부 릴리스 환경 플래그(--release-seal)로만 주입한다.  
`{`  
  `"contract": "benchmark[span_117](start_span)[span_117](end_span)_loop_harness_v1",`  
  `"scenar[span_175](start_span)[span_175](end_span)io": "course_nn_integrated_synth_disti[span_118](start_span)[span_118](end_span)ll_and_overfit_isolation_harness",`  
  `"title": "logis-center 전처리·검색 결합형 코스 N:N 3층 채점·합성 증류 세대 개선·개인/클리크 과적합 분리 통합 루프 하네스",`  
  `"params": {`  
    `"diag_seed": 20260501,`  
    `"holdout_policy": "sealed_external_release_[span_119](start_span)[span_119](end_span)only",`  
    `"holdout_episodes": 240,`  
    `"paired_bootstrap_iterations": 10000,`  
    `"perforation_token_threshold": 512,`  
    `"perforation_max_ratio": 0.65,`  
    `"mrl_exact_scan_threshold": 1024,`  
    `"mrl_csls_oversample": 128,`  
    `"adapt[span_120](start_span)[span_120](end_span)ive_scope_boost_floor": 0.42,`  
    `"comparison_min_sessions": 15,`  
    `"shrinkage_zca_lambda": 3.0,`  
    `"live_proto_agreement_min": 0.85,`  
    `"mcdh_params": 5916672,`  
    `"mcth_params": 2777088,`  
    `"vocab_plan_size": 16384,`  
`[span_121](start_span)[span_121](end_span)    "norm_ratio_max": 0.15,`  
    `"min_shared_clique_ess": 2.0,`  
    `"min_shared_sign_consensus": 0.67,`  
    `"heterogeneous_i2_split": 0.50,`  
    `"orthogonality_tol": 1e-10,`  
    `"knots_deterministic_error_gate": 1e-9,`  
    `"koopman_bound": 0.98,`  
    `"ep[span_122](start_span)[span_122](end_span)och_days": 14,`  
    `"max_contracted_half_life_days": 5.0,`  
    `"min_retain_evidence": 2.0,`  
    `"protected_accessible_traits_hex": "0x0003",`  
    `"hardware_budget": {`  
      `"peak_vram_mb": 4096,`  
      `"update_ms": 6000,`  
      `"interactive_mirror_ms": 600,`  
      `"swap_events": 0`  
    `},`  
    `"wire_bytes": {`  
      `"q8_block": 36,`  
      `"skellam_secagg_packet": 124,`  
      `"stratified_team_descriptor": 944,`  
      `"meta_team_baton_carry": 2368,`  
      `"orthogonal_role_adapter_bank": 34816`  
    `}`  
  `},`  
  `"required_suites": {`  
    `"course_nn_full": "CNN-01..CNN-48",`  
    `"closed_loop_chain": "CL-SD-01..CL-SD-10",`  
    `"overfit_isolation": "CL-OVF-01..CL-OVF-08",`  
    `"supplementary_distill_bench": [`  
      `"BM-SD-01",`  
      `"BM-SD-02",`  
      `"BM-SD-03",`  
      `"BM-SD-04",`  
      `"BM-SD-05",`  
      `"BM-SD-06"`  
    `]`  
  `}`  
`}`

### **5.2 5단계 무오염 루프 하네스 실행 절차**

> 1. **Phase 0 — 런타임 정지 및 기준선 스냅샷 동결**: 모든 병렬 스테이지 러너, 헤드리스 MCP 서버(premium-discount-mcp), 벡터라이저 워커를 정지한 뒤 현역 모델 아티팩트(.safetensors, Q8\_0 뱅크, GenerationPointer)와 현재 클리어·합의 카운트를 저장소 외부 백업 경로에 SHA-256 해시와 함께 기록한다. 바이너리나 가중치가 수정되면 공식 클리어 진척도는 0%로 초기화하고 리셋 이후의 클린 런만 집계한다.  
> 2. **Phase 1 — 계약 위생, 분할 누수 감사 및 코퍼스 반사실 정제(BM-SD-01..03)**: check\_no\_id\_collisions, 봉인 시드 리터럴 부재 검사, check\_tier0 역의존 검사를 선행 실행한다. 이어 audit\_split\_leakage로 계정·계보·코스·연속 캡처·선택지 순서의 5-튜플 원자적 분할을 검증하고, logis-center 천공 전처리 및 5축 합성 변이 코퍼스에 대해 셔플 불변 SHA-256 지문(hint\_leaks \== 0)과 CORD 반사실 인과 충실도 감사를 통과한 레코드만 MCD1/MCT1 클린룸 샤드로 직렬화한다.  
> 3. **Phase 2 — 단일 컴포넌트 격리 증류 및 미관측 ZCA 패리티 검증(BM-SD-04)**: 한 실험당 반드시 단일 컴포넌트(MCDH, MCTH-X, OrthogonalRoleAdapterBank, 또는 VocabPlan)만 변경하며, 후보 모델 학습 중에는 스테이지 벤치마크 실행을 금지한다. RX 6600 등 4 GB급 VRAM 환경에서는 캘리브레이션 OOM 방지를 위해 배치 분할 보정(batched calibration)을 적용하고, 내보내기 전 타임아웃 발생 시 aborted\_timeout\_no\_artifact로 기록한 뒤 현역 아티팩트 해시 불변 여부를 재확인한다. 내보내진 후보는 Shrinkage ZCA(λ \= 3.0) 접기 후 라이브 미관측 \<obs\> 합의율 ≥ 0.85 및 Python-Rust 코사인 ≥ 0.99999를 통과해야 한다.  
> 4. **Phase 3 — 3층 채점기 전 도메인 과적합 격리 및 카나리아 복권 검증(CNN-01..48, CL-OVF-01..08, BM-SD-05..06)**: 학습이 완전히 종료·동결된 후보 아티팩트를 무목업 TempDir LanceDB \+ FakeD1 환경에 마운트하고 D0\~D4 전 도메인 시나리오를 실행한다. 동조 클리크 ising\_saturated\_ess \< 2.0 공유 투표 박탈, I² ≥ 0.50 계보 분기, 34,816 B 직교 내적 \< 1e-10, 2,368 B 배턴 사적 채널 누수 0.0, 0x0003 Quota D 무침범, BOCPD ≤ 5.0일 랭크 회수를 확인한 뒤, 240개 봉인 홀드아웃 에피소드 10,000회 쌍대 부트스트랩과 독성 Gen 2b 카나리아 롤백·자동 복권 시험을 통과하면 MetaNavGate와 OrgXdGate가 GateReportV1(GateExit::Pass)을 발행한다.  
> 5. **Phase 4 — 전체 소스 재적합(All-Source Refit) 및 원장 기록**: 봉인 홀드아웃 게이트를 통과한 아키텍처와 하이퍼파라미터를 그대로 고정한 채 홀드아웃 분할까지 포함한 전체 검증 소스 데이터로 최종 배포용 재적합(all-source refit)을 수행한다. 이때 일반화 성능 지표는 반드시 Phase 3의 봉인 홀드아웃 리포트로만 보고하며, model\_improvement\_ledger.jsonl과 curr\[span\_125\](start\_span)\[span\_125\](end\_span)ent\_validation\_baseline.json에 명령줄·시드·백엔드·최종 SHA-256을 기록한다.

`# 1. 계약 ID 무충돌 · 봉인 시드(20261126) 무노출 · Tier 0 역의존 위생 감사`  
`python contracts/check_scenario_cont[span_126](start_span)[span_126](end_span)racts.py --strict-no-sealed-seed`  
`cargo test --workspace --test check_tier0`

`# 2. logis-center 천공 전처리 · Sta[span_127](start_span)[span_127](end_span)nza Q8_0 커널 · Part 4~5 MRL256+CSLS 자연어 검색 검증`  
`cargo test -p premium-discount-rela[span_176](start_span)[span_176](end_span)y select_perforated_ --lib`  
`cargo test -p premium-discount-nms cnn25_ --lib`  
`cargo test -p premium-discount-ana[span_128](start_span)[span_128](end_span)lytic cnn25_ --lib`  
`cargo test -p premium-discount-distill cnn21_ --lib`  
`cargo test -p premium-discount-worker-www cnn21_ --lib`

`# 3. 분할 누수 감사 및 클린룸 MCDH / MCTH-X 합성 증류 · 패리티 검증 (진단 시드 20260501 기본 강제)`  
`python tools/distill/audit_split_leakage.py --manifest contracts/benchmark_loop_harness_v1.json`  
`python tools/distill/train_mcdh_mcth.py --out-dir artifacts/cand_gen2 --seed 20260501`  
`cargo run -p premium-discount-distill --features candle --example verify_meta_heads -- --dir artifacts/cand_gen2`

`# 4. Part 7~8 메타 도메인 배턴-DAG · 과적합 직교 격리(CL-OVF-01..08) · 카나리아 복권 E2E 검증`  
`cargo test -p premium-discount-eval cnn44_ --lib`  
`cargo test -p [span_129](start_span)[span_129](end_span)premium-discount-distill cnn42_ --lib`  
`cargo test -p premium-discount-distill cnn44_ --lib`  
`cargo test --manifest-path apps/Cargo.toml -p premium-discount-app cnn39_ --lib`  
`cargo test --manifest-path apps/Cargo.toml -p premium-discount-app cnn42_ --lib`  
`cargo test --manifest-path apps/Cargo.toml -p premium-discount-app cnn48_ --lib`  
`cargo test -p premium-discount-vision-eval cl_ovf_ --lib`  
`cargo test -p premium-discount-vision-eval cnn48_ --lib`

### **5.3 루프 하네스 실패 징후별 원인 계층 분류 및 자동 대응 규칙**

루프 하네스 실행 중 게이트 실패(GateExit::Regressed 또는 AuditError)가 발생했을 때 무분별한 에폭 수 증가나 도메인별 하드코딩 분기(if/else 좌표·문구 상수 추가)를 배제하고 다음 의사결정 매트릭스에 따라 단일 계층만 교정한다(continual-harness 실험에서 10에폭과 80에폭 후보가 모두 소스 분리 검증에 실패했을 때 원인이 에폭 부족이 아닌 클래스·소스 커버리지와 과적합임이 확인된 규율을 반영한다).

| 하네스 관측 실패 징후 | 근본 원인 계층 진단 | 루프 하네스 표준 교정 및 격리 액션 |
| :---- | :---- | :---- |
| 오프라인 샤드 정확도 \> 95%, 라이브 \<obs\> 합의율 \< 85% | 은닉 상태 원뿔 비등방성 또는 분할 누수 | BM-SD-01 5-튜플 분할 누수 재감사 후 BM-SD-04 Shrinkage ZCA(λ \= 3.0) 공분산 재추정 및 q\_fc1/k\_fc1 가중치 접기 갱신 |
| 전체 홀드아웃 R@1 상승, 특정 분대 또는 P1/P2/P5 지연 퇴행 | 분대 이질성 강제 병합 또는 정안인 경로의 보조공학 침범 | Cochran I² 임계치 점검 후 OrthogonalRoleAdapterBank(34,816 B)로 분대 계보 분리; StratifiedTeamDescriptor Slot 1(0x0003) 및 PaceScale 정규화 가드 복원 |
| 개별 norm\_ratio \<= 0.15 통과 후 조직 공유 모델 일반화 하락 | 소수 사용자 간 사적 매크로·어댑터 동조 과적합(Co-adaptation) | 어댑터 쌍대 상관 행렬 기반 ising\_saturated\_ess 점검(ESS \< 2.0 클리크 공유 SVD 투표 박탈) 및 배턴 사적 48채널 격리 감사 |
| 장문 규정·매뉴얼 조건부 체크포인트에서 상류 귀책(eta\_up) 오판 | 전처리 시 후단 부정 단서·단축키 문단 절삭 손실 또는 하류 운동 실수 혼입 | logis-center select\_perforated\_document\_text의 \-nms 부정 절·technical\_tokens 고정 여부 및 kinematic\_fault \== true 시 eta\_up \== 0.0 게이트 점검 |
| 다중 전문가 동시 활성 시 캔버스·임바디드 장기 스텝 발산 | 직교 전문가 합성 동역학의 스펙트럼 반경 단위원 초과(ρ \> 1.0) | CL-OVF-03 Koopman 스펙트럼 클램프(koopman\_bound \<= 0.98) 강제 적용 및 비인과 우회 트레이스에 대한 CORD 필터 재실행 |
| 신규 세대 배포 직후 동명이인 누수(epoch\_homonym\_leaks \> 0\) 감지 | 신조어 VocabPlan 편입 충돌 또는 오염 합성 샤드 유입 | BM-SD-06 HoldGate가 즉시 CanaryVerdict::Rollback 트리거 → 현역 세대 포인터 동결 \+ LexiconQuarantineLedger 구 검증 자산 단일 전이 복권 |

