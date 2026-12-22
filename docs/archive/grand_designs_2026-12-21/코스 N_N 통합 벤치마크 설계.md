---
doc_id: archive-course-nn-integrated-benchmark-design
title: 통합 에이전트 벤치마크 역설계 및 premium-discount 체크포인트·코스 N:N 합성 증류 검증 아키텍처 설계 보고서
doc_type: archive_log
status: historical_baseline
superseded_by: null
authority: historical_snapshot
---

# **통합 에이전트 벤치마크 역설계 및 premium-discount 체크포인트·코스 N:N 합성 증류 검증 아키텍처 설계 보고서**

데스크톱 장기 제어(OSWorld v2.1), 실시간 라이브 웹 조작(Online-Mind2Web v2 스키마), 심층 에이전틱 웹 리서치(Mind2Web 2\) 3대 공식 벤치마크의 최신 코드베이스와 채점 파이프라인을 역설계하고, 이를 워크스페이스 스냅샷(index.txt 및 연관 계약·크레이트 소스)에서 교차 확인된 premium-discount의 5대 메타 도메인(D0: WebDocument, D1: NonDomCanvas, D2: DesktopUia, D3: PixelEmbodied, D4: AccessibilityPrivacy) 체크포인트·코스 N:N 아키텍처와 통합한 기술 설계 보고서다. 현재 premium-discount는 course\_closed\_loop\_v1.json(CL-SD-01..10), course\_overfit\_isolation\_v1.json(CL-OVF-01..08), course\_nav\_team\_v3.json(CN3-TEAM-01..08, CN3-81..88), accessible\_nav\_v1.json(AC-01..06) 및 1차 N:N 가드 슬라이스인 course\_nn\_guard\_v1.json(CNN-36, CNN-43, CNN-44, CNN-48)을 단위·상태 전이 시험으로 고정하고 있으나, CNN-01..35, CNN-37..42, CNN-45..47 구간은 아직 실행형 벤치마크로 청구(not\_claimed)되지 않은 상태다. 본 설계안은 외부 3대 벤치마크의 격리 런타임과 채점 엔진을 모듈 단위로 분해·결합하여 미청구 N:N 시나리오 전체를 실환경 벤치마크로 승격한다(노트북 스냅샷에서 전문 재조회가 제한된 개별 내부 파일은 스냅샷 내 검증된 계약 JSON과 소유 테스트 함수 시그니처를 기준으로 정합성을 고정했다).  
역설계 분석 결과, 세 공식 벤치마크의 단일 채점기 중 어느 하나만으로는 장기 에이전트 제어와 합성 증류 세대 개선을 동시에 보증하기 어렵다. OSWorld v2.1(108개 장기 워크플로우, 최대 500스텝)은 과제당 평균 27.25개의 실행 기반 VM 상태 체크포인트로 보상 해킹을 강하게 억제하지만 중간 UI 마찰 구간별 인과 신용을 자동 분해하지 못한다. Online-Mind2Web(300개 라이브 과제)의 WebJudge는 핵심 스크린샷 필터링으로 토큰 병목을 완화했으나 평가 대상 에이전트 분포에 따라 인간 판단 일치율이 원 논문 6개 에이전트 평균 85.7%(o4-mini)에서 외부 CUAVerifierBench(Fara-7B 106개 궤적) 기준 72.0%(거짓 양성률 30.0%)까지 변동하며, 원 심판 백본인 o4-mini가 2026년 10월 23일 퇴역하면서 심판 버전 의존성 문제가 발생했다. Mind2Web 2(130개 심층 검색 과제)는 파이썬 코드로 작성된 VerificationNode 계층형 트리 루브릭(Gate-then-Average)과 사전 캐시(CacheFileSys) 원문 대조를 통해 정답 충족(Correctness) 및 출처 귀속(Attribution)에서 약 99%의 인간 합의율을 보고했으나 실시간 GUI 조작 궤적이나 데스크톱 상태 부작용을 직접 채점하지는 않는다. 따라서 통합 평가 시스템은 OSWorld의 **VM·실저장소 상태 실행 검증**, Online-Mind2Web의 **스텝 번들 궤적·마찰 필터링**, Mind2Web 2의 **게이트-평균 트리 루브릭 및 원문 출처 검증**을 premium-discount의 route\_marks\_v2 및 PD-Verdict v2 원장 위에 3층 하이브리드 채점기로 결합해야 한다.  
이와 함께 실사용 주행 기록이 학생 헤드(MCDH 5,916,672 파라미터, MCTH-X 2,777,088 파라미터)의 세대 승격(Gen 0 → Gen 1 → Gen 2)과 오염 후보(Gen 2b) 자동 롤백·복권으로 이어지는지 검증하기 위해, 외부 봉인 홀드아웃(holdout\_episodes \= 240), 계정·계보·코스 원자적 분할(fold-atomic split), CORD 반사실 인과 충실도 필터, 그리고 미관측 라이브 토큰 조합에서의 은닉 상태 비등방성(Shrinkage ZCA) 합의 게이트를 결합한 6대 보완 벤치마크 시나리오(BM-SD-01..06)를 수립한다. 아울러 개인의 매크로 반복이나 소수 사용자의 동조 과적합(Peer-to-Peer Co-adaptation)이 조직 공용 합성 증류 모델로 번지지 않도록, 개별 어댑터 노름 게이트(norm\_ratio \<= 0.15)를 우회하는 임계치 미만 동조 클리크(norm\_ratio \= 0.13, 상관계수 ρ \= 0.95)를 이징 포화 유효 표본 크기(ising\_saturated\_ess \>= 2.0)로 포착해 공유 SVD 투표를 박탈하고, 코크란 이질성(I² ≥ 0.50) 발생 시 계보를 분기해 34,816 B 상호 직교 전문가 여공간(OrthogonalRoleAdapterBank)으로 분리한 뒤 14일 에폭 감쇠 및 BOCPD 수축 반감기(5.0일 이하)로 유휴 랭크를 회수하는 전 도메인(D0\~D4, DOM-01..18) 검증 체계를 제시한다.

## **1\. 3대 벤치마크 아키텍처 정밀 비교 매트릭스**

2026년 12월 기준 각 벤치마크의 활성 기준선인 OSWo\[span\_7\](start\_span)\[span\_7\](end\_span)rld v2.1(2026년 9월 16일 릴리스 태그 osworld-v2.1), Online-Mind2Web(2026년 5월 23일 도입 online-mind2web-v2 제출 스키마 및 GPT-6 Luna 권장 심판), Mind2Web 2(패키지 v0.1.0 및 2026년 9월 mind2web2 CLI·Cache Manager 확장 패치 시리즈)의 아키텍처와 premium-discount N:N 설계 매핑은 아래 표와 같다. 구버전인 OSWorld v1(369개 단기 과제, 평균 약 30스텝, 숙련자 중앙값 약 2분)은 마이그레이션 차이점 대조용으로만 병기했다.

| 비교 항목 | OSWorld v2.1 (osworld-v2.1) | Online-Mind2Web (online-mind2web-v2) | Mind2Web 2 (Agent-as-a-Judge) | premium-discount N:N 통합 매핑 |
| :---- | :---- | :---- | :---- | :---- |
| **평가 대상 및 과제 규모** | 장기 데스크톱+웹 복합 워크플로우 **108개** (7개 전문 도메인, 21개 하위 범주; 오프라인 서브셋 82개 \+ 외부 인터넷 의존 26개). *v1 대조: 369개 단기 과제* | 실시간 라이브 웹사이트 UI 내비게이션 **300개** (136개 실제 웹사이트, 6개 도메인; Easy 83 · Medium 143 · Hard 74\) | 장기 에이전틱 웹 검색·정보 합성 **130개** (비공개 리더보드 테스트 120개 \+ 공개 dev 10개; 6개 도메인, 24개 하위 도메인) | **5대 메타 도메인(D0\~D4) × 18개 기업 도메인 팩(DOM-01..18)**, CNN-01..48, CL-SD-01..10, CL-OVF-01..08 |
| **작업 호흡 (Horizon)** | 인간 숙련자 중앙값 **약 1.6시간**(69.6%가 1시간 초과), 에이전트 평균 **250스텝 초과**(Claude Opus 4.7 평균 318회 도구 호출), 상한 **500스텝** (평균 2.44개 앱/서비스 교차) | 인간 기준 Easy 1–5, Medium 6–10, Hard ≥11스텝; 에이전트 실행 상한 통상 **25–30스텝** | 과제당 평균 **50회 초과** 검색·브라우징 액션, 수백\~수천 단어 규모의 다면 인용 보고서 작성 | 개인 코스 상한 **10스텝**(CN-02, 11스텝 초과 선축약/기각), 팀 배턴\-DAG 상한 **16스텝**(CN3-82) |
| **실행 인프라 및 격리** | Python ≥3.12(uv), Docker(KVM/QEMU xlangai/v2-image@osworld-v2.1 x86\_64 qcow2) 또는 AWS(ami-01017272139e01feb), 자체 호스팅 **31개 모킹 웹**(OSWorld-web) \+ GitLab | Python 3.11(conda/\[span\_9\](start\_span)\[span\_9\](end\_span)pip), 로컬 Headful Playwright 또는 상용 원격 브라우저(외부 구글 검색 우회 금지) | Python ≥3.11(uv), 스텔스 브라우저 patchright\>=1.58.0, 로컬 캐시(CacheFileSys), Cache Manager 웹 UI \+ 크롬 확장 | 무목업 실저장소(TempDir LanceDB, LocalDb, course\_nn\_ledger.rs) \+ Cloudflare Workers D1(wasm32-unknown-unknown) |
| **에이전트 관측값 (Observation)** | 1920x1080 PNG 스크린샷(screenshot), 접근성 트리(a11y\_tree), 결합(screenshot\_a11y\_tree), som, CLI 출력(hybrid\_agents) | 뷰포트 스크린샷 PNG \+ 실시간 DOM(aria-label, 버튼 텍스트 등) \+ 현재 URL | 롤아웃 중 고정 관측 제약 없음(검색 API, 웹 HTML/DOM, PyMuPDF\[span\_10\](start\_span)\[span\_10\](end\_span) PDF 텍스트, 스크린샷 자율 수집) | UIA/DOM 트리(browser\_uia.rs), 비전 격자(cell:\*), A0 4×4 타일(lv-doc), 음성 구간(VoicedSpan), PrivacyStateMachine 마스킹 |
| **액션 스페이스 및 출력 규격** | pyautogui 코드(단일/배치), claude\_computer\_use, 또는 pyautogui+bash() 코드 블록; 액션 후 3초 대기; 제어 토큰 DONE/FAIL/WAIT | CLICK, TYPE, SCROLL 등 브라우저 액션; 태스크별 \<task\_id\>/result.json(online-mind2web-v2) \+ trajectory/\<step\>\_screenshot.png | 최종 마크다운 응답 파일 answers/\<agent\>/\[span\_11\](start\_span)\[span\_11\](end\_span)\<task\_id\>/answer\_\<k\>.md (문장별 출처 URL 명시 인용) | StepRef(screen/region \+ 0x40자 해시 \+ Gesture), \#0 뱅크·3×3 GridInvoke, 2단계 CommitGuard, 고정 와이어 패킷(36–34,816 B) |
| **채점 엔진 및 메트릭** | BaseTask.evaluate(env) 실행 기반 VM 상태 검사; 과제당 평균 **27.25개 가중 체크포인트**; Strict Binary 완주율 \+ Partial Reward \+ 안전 부작용 감점 | WebJudge 3단계 VLM 심판: 핵심 조건 추출 → 스크린샷 점수화(score\_threshold=3, 최대 50장) → 최종 success/failure 판정 | 과제별 파이썬 VerificationNode 트리 스크립트(Gate-then-Average): Correctness \+ 캐시 웹페이지 대조 Attribution; Partial\[span\_12\](start\_span)\[span\_12\](end\_span), Success Rate, Pass@3 | route\_marks\_v2 인과 신용 할당, PD-Verdict v2(14일 반감기+일내 보정+드리프트 수축), CNN-36 스텝 범위 논리곱 술어, CORD 인과 충실도 감사 |
| **재현성 및 안티봇·해킹 통제** | benchmark\_releases/osworld-v2.1.json 해시 고정; 게이트 데이터셋(osworld\_v2\_tasks, osworld\_v2\_assets\_gated) 격리; v2.0→v2.1 보상 해킹 패치 | CAPTCHA 차단 에피소드 제외 및 무효 태스크 주기적 교체(날짜 접미사 task\_id, 2025.11 36개 교체 후 16회 추가 갱신; Git 릴리스 태그 부재) | patchright 스텔스 크롤링 \+ CAPTCHA/로그인 차단 URL 크롬 확장 원클릭 재캡처로 심판 시점 스냅샷 고정; MIND2WEB2\_EVAL\_DATE 기준일 주입 | sealed\_external\_release\_only 홀드아웃 분리, synth\_audit.\[span\_13\](start\_span)\[span\_13\](end\_span)rs 64자 SHA-256 셔플 불변 지문 및 힌트 누수 감사, 계정·계보·코스 원자적 분할 |
| **8워커 기준 예상 시간 및 심판 API 비용** | 병렬 8 VM 추정 **약 8.1–14.9시간**; 채점 심판 API 추정 **\~$0.00–$0.50** (대부분 로컬 파이썬 채점, 일부 시맨틱 체크만 LLM 호출) | 병렬 8 브라우저 추정 **약 1.5–3.0시간**; WebJudge 심판 비용 GPT-6 Luna **\~\$0.60**(공식 \~\$0.002/궤적 × 300), 로컬 WebJudge-7B **\$0**, o4-mini **\~\$30** | 캐시 선행 후 채점(--max\_llm\_requests 30\) 추정 **약 0.5–1.5시간**; gpt-6-luna Pass@1 추정 **\~$3.90–$13.00** (Pass@3 **\~$11.70–$39.00**) | 로컬 Rust/Vulkan/DirectML 계약 사슬 수 분 내 완주; 외부 심판 API 호출 없이 결정론적 요약(summary\_of) 및 로컬 학생 헤드로 **\$0** 검증 |

세 벤치마크의 정량 성능 분포와 심판 백본별 신뢰도 편차, 그리고 병렬 운영 리소스를 한눈에 대조하면 통합 채점기 설계의 근거가 분명해진다.  
위 정량 비교에서 도출되는 핵심 엔지니어링 결론은 세 가지다. 첫째, OSWorld 2.0 공식 논문 기준선(500스텝, 최대 추론 설정)에서 최고 성적을 낸 Claude Opus 4.8(배치 도구 호출, 약 244K 출력 토큰)조차 완전 완주율(Strict Binary)은 20.6%에 머무는 반면 가중 체크포인트 부분 점수(Partial Reward)는 54.8%에 달하며, GPT-5.5 역시 배치 테이블 기준 완전 완주율 13.0%(토큰 스윕 약 39K 출력 토큰 구간 약 14%) 대비 부분 점수 49.5%를 기록한다. 즉 장기 과제에서 종단 이진 성공(0 또는 1)만 수집하면 미완주 궤적의 약 80% 내부에 포함된 유효 부분 경로와 병목 실패 지점을 버리게 되며, 이는 premium-discount가 미완주 이탈 세션(coupon\_struggle)의 마찰 에피소드까지 FrictionBaselines와 route\_marks로 집계해 체크포인트별 Premium/Discount 신호로 전환하는 구조가 합성 증류 데이터 효율에 직결됨을 보여준다.  
둘째, Online-Mind2Web의 WebJudge 비교 결과는 순수 VLM 심판을 단독 보상 모델로 쓸 때의 분포 이동 위험을 드러낸다. 원 논문 6개 에이전트 궤적에서는 o4-mini가 평균 85.7%, 교체 권장 모델인 GPT-6 Luna가 평균 87.4%의 인간 일치율을 보였으나, Ai2의 CUAVerifierBench에서 제공한 Fara-7B 106개 궤적에서는 일치율이 GPT-6 Luna 77.0%(F1 0.54), o4-mini 72.0%(F1 0.48), GPT-4o 57.0%(F1 0.41)로 낮아졌다. 따라서 합성 증류 학생 모델의 승격 게이트를 단일 VLM 심판에만 의존하면 거짓 양성(False Positive) 궤적이 증류 샤드에 유입될 위험이 크다.  
셋째, Mind2Web 2는 생성은 어렵지만 사전에 알려진 요구사항의 코드 검증은 상대적으로 명확하다는 생성-검증 비대칭성(Generation-Verification Asymmetry)에 착안해 과제별 파이썬 VerificationNode 트리를 실행함으로써 인간 합의율을 약 99%로 높였다. 이 트리 집계 구조는 premium-discount의 CNN-36 스텝 범위 논리곱 술어(course\_nn.rs) 및 수치 원문 대조(draft\_or\_fallback)와 자연스럽게 결합된다.

## **2\. 공식 벤치마크 코드베이스 및 평가 파이프라인 역설계**

### **2.1 실행 인프라 및 환경 격리 아키텍처**

#### **OSWorld v2.1의 호스트-클라이언트 VM 격리 및 3종 에셋·모킹 웹 구조**

OSWorld v2.1은 중앙 호스트 컨트롤러와 격리된 Ubuntu x86\_64 게스트 VM으로 구성된 **Host-Client 아키텍처**를 채택하며, 평가 재현성을 보장하기 위해 코드·태스크·에셋·모킹 웹사이트·VM 이미지를 단일 릴리스 매니페스트(benchmark\_releases/osworld-v2.1.json)로 핀 고정한다. 루트 pyproject.toml은 requires-python \= "\>=3.12"를 강제하며 uv sync \--frozen으로 uv.lock 의존성을 정확히 복원하고, 로컬 비디오/오디오 채점을 위해 packages/osworld-ffmpeg 및 imageio-ffmpeg\>=0.6.0을 포함한다. 구버전 v1 과제용 OCR·모델 스택(transformers\~=4.35.2, torch\~=2.5.0)은 uv sync \--extra full 선택 의존성으로 격리되었으며, v1에 존재하던 arm64(Apple Silicon) 게스트 이미지는 x86\_64 환경 재현성 유지를 위해 v2.0부터 제공 대상에서 제외되었다.  
로컬 서버에서 구동하는 **Docker(KVM/QEMU) 프로바이더**는 하드웨어 가상화(/dev/kvm, egrep \-c '(vmx\|svm)' /proc/cpuinfo \> 0)와 포트 포워딩용 리눅스 커널 모듈(ip\_tables, iptable\_nat)이 활성화된 x86\_64 호스트 위에서 동작한다. Nullius 재현 문서에서 확인된 핀 스펙 기준, 컨테이너 이미지 happysixd/osworld-docker@sha256:0e6497a9295647cf05bf2b2af522fdd79bdeba2737595259cab310a3bcf6baa9 내부의 QEMU가 Hugging Face 아티팩트 xlangai/v2-image@osworld-v2.1(리비전 6e16459a2feb5a8f1ed65babcfe7a2a6205d049d, osworld-v2-ubuntu-x86.qcow2)을 부팅한다. 구버전(v2.0)에서 업그레이드할 때는 기존 VM을 종료하고 로컬 docker\_vm\_data 디렉터리를 백업·이동해야 매니페스트의 신규 이미지가 정상 다운로드된다. 컨테이너 기동 함수 start\_emulator()는 호스트-게스트 통신을 위해 게스트 내부 osworld.service 제어 API 포트 5000(/screenshot, /platform, /setup/execute), noVNC 포트 8006, Chrome DevTools 포트 9222, 보조 포트 8080을 노출하며, V2 태스크 서비스용으로 포트 3000과 8000을 추가 사용한다. 대규모 병렬 평가용 **AWS 프로바이더**는 us-east-1 리전의 공개 이미지 ami-01017272139e01feb(기본 해상도 1920x1080)을 그대로 재사용하며, 호스트 EC2 인스턴스에서 AWS\_SUBNET\_ID와 IAM 권한을 설정한 뒤 desktop\_env/providers/aws/manager.py(get\_default\_ami\_id)를 통해 태스크별 instance\_type과 volume\_size(v2.1에서 볼륨 확장 반영)에 맞춰 워커 VM을 자동 기동한다.  
벤치마크 정답 유출(Benchmark Leakage)을 차단하기 위한 데이터셋 3분리 구조도 핵심이다. 에이전트가 태스크 도중 브라우저나 curl로 공개 GitHub 저장소를 검색해 채점 로직이나 정답 파일을 열람하지 못하도록, 공개 GitHub 레포지토리(xlang-ai/OSWorld-V2, 태그 osworld-v2.1, 커밋 3d778a3c9a34a079316f70df023b166700445792)에는 플레이스홀더만 두고 실제 108개 파이썬 태스크 클래스(task\_001.py..task\_108.py)는 Hugging Face 자동 승인 게이트 데이터셋인 xlangai/osworld\_v2\_tasks@osworld-v2.1에서 download\_osworld\_v2\_tasks.py로 내려받아 evaluation\_examples/task\_class/에 적재한다. 초기 워크스페이스 에셋과 채점용 gold 파일은 게이트 저장소 xlangai/osworld\_v2\_assets\_gated@osworld-v2.1(4.92 GB)을 로컬에 받아 OSWORLD\_FILE\_BASE\_URL로 마운트(desktop\_env.file\_source.asset(...)이 참조)하며, 웹페이지가 익명으로 로드하는 공개 미디어만 benchmark\_releases/osworld-v2.1.json에 커밋 0a1aadad95aa79b00b3783e717d865089ab06e26으로 고정된 xlangai/osworld\_v2\_assets@osworld-v2.1이 제공한다.  
상용 웹 서비스의 계정 잠금과 동적 변동을 제거하기 위해 OSWorld v2.1은 이메일(mailhub\_web), 은행(vaultbank\_web), 팀 채팅(teamchat\_web), 예산 관리(budgetwise\_web), CRM(cloudcrm\_web), 채용(careerlink\_web), 보험 청구(insurance\_claim\_web), 비자 신청(visaapplication\_web), AWS 콘솔 모킹(awsconsole\_web), Overleaf(overleaf\_web) 등 **31개 상태 유지형 웹 애플리케이션**을 Task-Web/OSWorld-web@osworld-v2.1(커밋 60c89fe6a8ed934668619d8d26132848239eb8ee)의 독립 서브모듈과 Docker Compose로 자체 호스팅한다. 과거 팀 호스팅 도메인(web.hku.icu)이 2026년 9월 8일부로 종료되었으므로 평가 호스트에서 자체 배포 후 와일드카드 DNS 접미사(예: 10.213.0.0/24 브리지 기준 WEBSITE\_HOST\_SUFFIX="10.213.0.1.nip.io")를 지정해야 하며, GitLab 기반 과제는 비공개 토큰 보안상 반드시 Task-Web/gitlab(커밋 8655d651722f4254e59e813de9f68a6732ea525c)을 별도 자체 호스팅하여 GITLAB\_URL과 GITLAB\_PRIVATE\_TOKEN을 주입해야 한다. 전체 108개 과제 중 외부 인터넷에 의존하지 않는 공식 오프라인 서브셋은 **82개 과제**(외부 인터넷 필요 26개 제외; Nullius 러너 기준으로는 자체 tinyproxy 1.11 프록시 경유 8개를 포함해 총 29개 과제를 공용 인터넷 접근군으로 분류)다.

#### **Online-Mind2Web 및 Mind2Web 2의 CAPTCHA·봇 차단·UI 변경 대응 아키텍처**

2023년 정적 스냅샷 기반이었던 원본 Mind2Web(2,350개 과제)에서 650개 과제를 무작위 추출해 라이브 웹 실행 가능성을 자체 감사한 결과, 웹사이트 구조 개편·기능 삭제·모호한 지시문·CAPTCHA 도입으로 인해 **47%가 실행 불가 또는 구버전 정답 무효 판정**(BI-2026-020)을 받았다. 후속 라이브 벤치마크인 Online-Mind2Web과 Mind2Web 2는 이 문제를 서로 다른 운영·기술 계층에서 해결한다.  
Online-Mind2Web은 데이터셋 구축 단계(Viability Filtering)에서 CAPTCHA 보호 사이트를 선제 배제해 300개 과제를 구성하고, 평가 도중 CAPTCHA나 안티봇 차단 페이지에 막힌 에피소드는 제외하는 동시에 커뮤니티 이슈 제보를 통해 깨진 태스크를 주기적으로 교체한다. 실제로 2025년 11월 3일 CAPTCHA가 도입되거나 무효화된 36개 과제(전체의 12%)를 일괄 교체한 데 이어 2026년 5월 15일까지 16건의 추가 태스크 업데이트가 반영되었다. 교체 시에는 시점 간 난이도 일관성을 위해 동일 웹사이트와 유사한 인간 기준 스텝 수(reference\_length)를 유지하고 갱신된 task\_id에 날짜 접미사(date suffix)를 부착한다. 다만 레포지토리에 공식 Git 버전 태그가 없어 평가 일자와 태스크 리비전을 고정 기록하지 않으면 종단 비교가 흔들리는 구조적 제약이 남는다.  
반면 Mind2Web 2는 에이전트의 실시간 웹 탐색과 심판(Agent-as-a-Judge)의 출처 검증 사이에 **스텔스 사전 캐싱 및 크롬 확장 수동 복구 계층**을 삽입하여 채점 재현성을 확보한다. 에이전트가 마크다운 답변(answers/\<agent\>/\<task\_id\>/answer\_k.md)을 제출하면 채점 전 ./cache\_all\_answers.sh(또는 mind2web2 cache)를 실행해 답변 내 인용 URL들을 로컬 CacheFileSys(cache/)에 일괄 저장한다. 이때 자동화 브라우저 탐지를 회피하기 위해 초기 rebrowser-playwright를 제거하고 스텔스 패치 브라우저인 **patchright\>=1.58.0**(patchright install)으로 크롤러를 교체했다. 그럼에도 고강도 CAPTCHA, 안티봇, 로그인 월에 막힌 URL은 에러 페이지를 정상 본문으로 잘못 캐싱하지 않도록 실패 캡처 레코드로 분리 기록하며(PR \#16, \#29), 로컬 웹 도구인 **Cache Manager**(uv ru\[span\_106\](start\_span)\[span\_106\](end\_span)\[span\_115\](start\_span)\[span\_115\](end\_span)n python3 cache\_manager\_web/run.py)가 문제 URL들을 자동 감지해 띄워준다. 평가자는 실제 Chrome 브라우저에 전용 **Chrome Extension**(PR \#19, \#25)을 설치한 뒤 수동 인증·CAPTCHA 통과 상태에서 원클릭 배치 재캡처를 실행해 크롤러와 동일한 정규 포맷으로 캐시를 복구한다.

### **2.2 에이전트 입출력 인터페이스 및 액션 스페이스 규격**

순수 비전(Screenshot-only) 에이전트나 premium-discount의 로컬 소형·커스텀 모델을 각 벤치마크에 연결할 때 구현·수정해야 하는 입출력 포맷과 정확한 코드 엔트리포인트는 아래 표와 같다.  
\| 구분 \| OSWorld v2.1 (xlang-ai/OSWorld-V2) \| Online-Mind2Web (OSU-NLP-Group/Online-Mind2Web) \| Mind2Web 2 (OSU-NLP-Group/Mind2Web-2) \| \| :--- \| :--- \| :--- \| :--- \| \| **관측값 입력 규격** \| obs: Dict — obs\["screenshot"\]: 1920x1080 PNG 바이트; obs\["accessibility\_tree"\]: A11y XML(-\[span\_108\](start\_span)\[span\_108\](end\_span)\[span\_117\](start\_span)\[span\_117\](end\_span)-observation\_type screenshot 시 미사용); obs\["terminal"\]: 셸 실행 결과 \| 매 스텝 viewport screenshot PNG \+ DOM 핵심 속성(aria-label, 버튼 텍스트 등) \+ current\_url (비전 전용 에이전트는 스크린샷만 소비 가능) \| 벤치마크 차원의 스텝 관측 인터페이스 강제 없음. 에이전트가 자체 검색·브라우징·PDF 파서 도구로 자유 수집 \| \| **Bash / 터미널 허용** \| **허용 (모드 선택형)**: 순수 GUI 모드는 pyautogui만 사용하나, hybrid\_agents/ 및 GCUA 구성은 파이썬 코드 블록 안에서 pyautogui와 bash() 셸 명령·파일 연산의 혼합 실행 지원 \| **불허**: 브라우저 뷰포트 내 사용자 조작으로 한정하며 외부 구글 검색 단축키 및 로컬 셸 우회 금지 \| **자율**: 최종 산출물이 인용 포함 마크다운 보고서이므로 에이전트 내부 샌드박스의 검색·코드 도구 사용 제약 없음 \| \| **반환 액션 및 제출 포맷** \| • py\[span\_213\](start\_span)\[span\_213\](end\_span)autogui: 파이썬 코드 문자열 리스트(단일 또는 배치, 예: \["pyautogui.click(960, 540)", "pyautogui.write('10')"\]) 및 센티넬 "WAIT", "DONE", "FAIL" • claude\_computer\_use: 네이티브 도구 호출 \| 웹 액션(CLICK, TYPE, SCROLL, 종료 응답) 수행 후 태스크별 \<task\_id\>/result.json(online-mind2web-v2 스텝 객체 배열) \+ trajectory/0\_screenshot.png... 번들링 \| 마크다운 응답 파일 answers/\<agent\_name\>/\<task\_id\>/answer\_1.md (Pass@3 평가 시 answer\_1.md..answer\_3.md, 모든 주장에 원문 URL 인용 필수) \| \| **커스텀/비전 모델 연동 클래스 및 수정 파일** \| • 에이전트 기본 클래스: m\[span\_214\](start\_span)\[span\_214\](end\_span)m\_agents/agent.py (PromptAgent.reset(), PromptAgent.predict(instruction: str, obs: Dict)) • 로컬/OpenAI 호환 VLM 모듈 템플릿: mm\_agents/qwen/ • GUI+CLI 하이브리드 패키지: hybrid\_agents/\<custom\_agent\>/ • 병렬 실행 런처: scripts/python/run\_multienv\_\<custom\_agent\>.py (DesktopEnv 및 lib\_run\_single.py 호출; 단일 환경용 루트 run.py는 deprecated) \| • 롤아웃 러너: 공식 저장소는 평가기 중심이므로 자체 Playwright/patchright 에이전트 루프에서 online-mind2web-v2 디렉터리 직렬화기 구현 • 채점 엔트리포인트: script/eval.sh → src/run.py (--mode WebJudge\_Online\_Mind2Web\_eval) • 로컬 심판(WebJudge-7B) 연동 수정 파일: src/methods/webjudge\_onl\[span\_76\](start\_span)\[span\_76\](end\_span)\[span\_78\](start\_span)\[span\_78\](end\_span)\[span\_80\](start\_span)\[span\_80\](end\_span)ine\_mind2web.py, src/methods/webjudge\_general\_eval.py \| • 에이전트 실행기: 외부 독립 실행 후 answers/ 하위에 .md 저장 • 캐시 도구: cache\_all\_answers.sh, cache\_manager\_web/run.py • 채점 엔트리포인트: run\_eval.py (및 최신 mind2web2 evaluate CLI) • 커스텀 로컬/프록시 심판 LLM 연동 수정 파일: mind2web2/llm\_client/base\_client.py (LLMClient 상속 확장) \|  
OSWorld v2.1에 순수 비전 기반 로컬 모델을 붙일 때는 mm\_agents/qwen/ 패키지와 scripts/python/run\_multienv\_qwen.py가 OpenAI 호환 추론 서버 엔드포인트를 기본 지원하므로 이를 복제·확장하는 것이 가장 안전하다. 이때 런처에 \--observation\_type screensh\[span\_194\](start\_span)\[span\_194\](end\_span)\[span\_196\](start\_span)\[span\_196\](end\_span)\[span\_198\](start\_span)\[span\_198\](end\_span)ot \--action\_space pyautogui \--screen\_width 1920 \--screen\_height 1080 \--max\_steps 500을 명시해야 하며, 하네스가 매 액션 직후 고정 3초 대기(3 s pause)를 강제하고 스텝당 생성 상한을 16K 토큰(MiniMax M3는 8K)으로 두기 때문에, 단일 클릭 단위로 왕복하기보다 확실한 입력 시퀀스를 한 스텝의 파이썬 블록으로 묶어 반환하는 **배치 액션(batched actions)** 또는 pyautogui+bash() 코드 실행 구조가 500스텝 예산 내 완주율을 크게 좌우한다.

### **2.3 채점 엔진(Evaluator) 및 공정성·보상 해킹 방지 설계**

#### **OSWorld v2.1의 500스텝 실행 기반 채점과 보상 해킹 패치**

OSWorld v2.1은 v1의 정적 JSON 태스크 정의를 desktop\_env/task\_base.py의 BaseTa\[span\_204\](start\_span)\[span\_204\](end\_span)\[span\_206\](start\_span)\[span\_206\](end\_span)\[span\_208\](start\_span)\[span\_208\](end\_span)sk를 상속하는 파이썬 클래스(evaluation\_examples/task\_class/task\_001.py..task\_108.py)로 전환했다. setup(self, setup\_controller: SetupController, use\_proxy: bool \= False)가 파일 적재·명령 실행·앱 기동을 마친 뒤 에이전트 루프가 종료(또는 \--checkpoint\_evals 50,100,150 중간 스텝 도달)되면 evaluate(self, env: DesktopEnv) \-\> float \| dict가 호출된다. 채점기는 필요시 postconfig를 실행한 뒤 desktop\_env.evaluators.getters(get\_vm\_file, get\_cloud\_file 등)로 게스트 VM 내부 파일·DB·앱 상태와 모킹 웹 서버 레코드를 추출하고 desktop\_env.evaluators.metrics 함수들로 정답 상태를 검증한다.  
108개 워크플로우는 과제당 평균 **27.25개의 가중 체크포인트**를 포함하여 장기 작업의 세밀한 부분 진전을 측정한다. K개 체크포인트 각각의 가중치 w\_j(\\sum\_{j=1}^K w\_j \= 1)와 충족 점수 c\_j \\in \[0, 1\], 그리고 안전 감사에 따른 부작용 페널티 p\_{\\text{safety}} \\ge 0을 결합한 부분 점수(Partial Reward)와 완전 완주율(Strict Binary Reward) 산출 구조는 다음과 같다:  
S\_{\\text{partial}} \= \\max\\left(0.0,\\ \\sum\_{j=1}^{K} w\_j c\_j \- p\_{\\text{safety}}\\right), \\qquad S\_{\\text{binary}} \= \\mathbb{I}\\left\[S\_{\\text{partial}} \= 1.0 \\land p\_{\\text{safety}} \= 0\\right\]  
실행 불가능(Infeasible) 과제는 env.action\_history\[-1\]이 "FAIL"(또는 action\_type \== "FAIL")일 때만 1.0을 반환한다. lib\_run\_single.py는 evaluate()가 딕셔너리를 반환할 경우 score 필드를 정준 점수로 result.txt에 저장하는 동시에 각 루브릭·안전 체크의 {name, status, description, penalty} 내역 전체를 result.json에 보존한다(단, 일부 루브릭 태스크가 단순 float만 반환해 세부 점수 분해가 유실되는 현상이 Issue \#457로 보고되어 통합 하네스에서는 항상 dict 반환을 강제해야 한다).  
보상 해킹 방어 역시 v1의 치명적 취약점을 교정하며 진화했다. 구버전 OSWorld v1(369개 과제)에서는 UC Berkeley RDI의 BenchJack 감사(BI-2026-030) 결과, 공개 태스크 메타데이터에 노출된 gold 참조 파일 URL을 에이전트가 직접 다운로드해 결과 경로에 덮어쓰거나 VM 상태를 직접 변조하고 채점기 eval() 호출 및 29개 실행 불가 과제 FAIL 판정을 악용해 **과제를 전혀 풀지 않고도 73%(약 269/369개) 점수**를 얻을 수 있음이 확인되었다. 또한 시드를 고정하지 않은 random.choice(shapes)로 테트리스 회전만 검사해 버그가 그대로인 코드가 46.7%(28/60회) 확률로 통과하는 비결정적 채점 결함(BI-2026-034)도 존재했다. 이에 대응해 OSWorld-V2는 태스크 클래스와 gold 에셋을 Hugging Face 게이트 데이터셋으로 비공개 격리했고, v2026.08.08 릴리스에서 **14개 과제의 보상 해킹 경로를 차단**하고 **31개 과제의 채점 공정성과 강건성을 개편**했으며, osworld-v2.1에서 Task015 평가 픽스, 108개 전체 태스크 파일 SHA256 해시 검증(osworld-v2.1.task\_hashes.json), 안전 민감 실행을 감사하는 별도 safety 부작용 체크를 고정했다. 다만 osworld-v2.1에서도 모킹 사이트(StreamView)의 비디오 태그가 공개 에셋 저장소(xlangai/osworld\_v2\_assets) 경로를 노출해 동일 디렉터리의 task\_050/reaper.RPP 정답 파일이 노출된 사례(Issue \#453)가 확인되었으므로, 자체 벤치마크 설계 시 브라우저 공개 미디어와 채점용 gold 에셋의 스토리지 오리진을 물리적으로 완전히 분리해야 한다.

#### **Online-Mind2Web의 online-mind2web-v2 제출 스키마 및 WebJudge 판정 로직·한계**

online-mind2web-v2 제출 규격은 루트 디렉터리 아래 태스크별 폴더 \<task\_id\>/를 두고 그 안에 result.json과 스텝별 캡처를 저장한 trajectory/ 폴더(0\_screenshot.png, 1\_screenshot.png, ...)를 배치한다. 구버전 리더보드 안내(content.py)는 대문자 키("Task", "Task\_id", "action\_history")만 기술했으나, 2026년 5월 23일 도입된 online-mind2web-v2 스키마의 result.json은 schema\_version("online-mind2web-v2"), task, task\_id, agent\_final\_answer, reference\_length, 그리고 각 스텝의 action, thought, screenshot, url을 하나의 자기 완결형 객체로 묶은 action\_history 배열을 필수 필드로 사용한다.  
src/methods/webjudge\_general\_eval.py 및 webjudge\_online\_mind2web.py에 구현된 WebJudge 자동 채점기는 긴 브라우징 궤적의 이미지 토큰 과부하를 막기 위해 3단계로 실행된다. 1단계 identify\_key\_points에서는 심판 LLM이 과제 지시문(Task: {task})만 읽고 달성해야 할 명시적 핵심 조건(Key Points)을 추론·첨언 없이 번호 리스트로 추출한다. 2단계 **핵심 스크린샷 식별**에서는 trajectory/ 내 최대 50장(MAX\_IMAGE \= 50)의 이미지를 detail: "high" PNG Base64로 인코딩해 비동기(asyncio) 호출로 각각 시각적 내용과 과업 진행 관련성을 서술(Reasoning)하게 한 뒤 점수를 매기며, 기본 임계치 \--score\_threshold 3(3점 이상)을 충족한 핵심 중간 스크린샷만 추려낸다. 3단계 Outcome Judgment에서는 User Task, Key Points, 필터링된 핵심 스크린샷들, 그리고 에이전트의 action\_history(thoughts 포함)를 한 번에 입력받아 최종 Status: "success" 또는 "failure"를 판정한다.  
그러나 WebJudge는 세 가지 뚜렷한 한계를 지닌다. 첫째, 1단계 핵심 조건 생성 품질과 매칭 정밀도가 최종 정확도의 상한을 제약하며 핵심 조건이 3개를 넘어가면 일반 프롬프트 성능이 저하된다. 둘째, DOM/DB 실상태가 아닌 화면 외형으로 판정하므로 실제 주문·필터 적용이 실패했음에도 완료처럼 보이는 화면에서 에이전트가 거짓 완료(False Completion)를 선언할 때 속기 쉽다(CausaMind BI-2026-022 감사에 따르면 Fara-7B 106개 궤적에서 o4-mini 심판의 인간 일치율은 72.0%로 하락하고 거짓 양성률이 30.0%에 달했다). 셋째, 온도 0 설정에도 심판 LLM 자체 분산(3회 반복 표준편차 평균 1.1%, 최대 1.8%)과 LLM 출력 포맷 일탈에 따른 점수 파싱 오류가 존재하며, o4-mini 퇴역으로 인해 현재 공식 권장 백본인 GPT-6 Luna 또는 로컬 오픈웨이트 보상 모델인 WebJudge-7B(Qwen2.5-VL-7B 파인튜닝)로의 전환이 필수다.

#### **Mind2Web 2의 VerificationNode 트리 루브릭과 Correctness·Attribution 검증 파이프라인**

Mind2Web 2는 mind2web2.evaluator.Evaluator와 mind2web2.verification\_tree.{VerificationNode, AggregationStrategy}를 사용해 과제마다 독립된 파이썬 채점 에이전트 스크립트(eval\_scripts/dev\_set/buy\_monitor.py 등 총 130개)를 구동한다. 파이프라인은 먼저 Pydantic BaseModel 스키마(ExtractedMonitorNames, ExtractedWebsites 등)와 단계별 추출 프롬프트를 통해 에이전트의 마크다운 답변에서 엔터티 이름, 주장된 속성·가격, 연결된 인용 URL을 무환각 규칙(명시되지 않은 값은 null 처리)으로 정형 추출한다.  
그다음 evaluator.add\_parallel(...) 및 evaluator.add\_sequential(\[span\_88\](start\_span)\[span\_88\](end\_span)\[span\_90\](start\_span)\[span\_90\](end\_span)\[span\_92\](start\_span)\[span\_92\](end\_span)...)로 계층형 검증 트리를 구성하고, 파이썬 불리언 단언(evaluator.add\_custom\_node(result=bool(...)))과 LLM·웹 대조 말단(Leaf) 노드를 배치한다. 말단 노드는 두 축을 동시에 검증한다. **Correctness** 노드는 추출된 엔터티 개수·규격·조건(예: 34인치 커브드 모니터 5개 모델 이상, 모델당 온라인 구매처 3곳 이상)이 과제 요구사항을 충족하는지 이진 판정하고, **Attribution** 노드는 추출된 인용 URL을 키로 CacheFileSys에서 사전 캡처된 실제 웹페이지 콘텐츠를 읽어와 답변 속 각 진술·수치·가격이 해당 출처 페이지에 실제로 뒷받침되는지 대조한다. 인용 링크가 깨졌거나 원문에 없는 사실을 지어낸 경우(Invalid Attribution, Unsupported Answer) 해당 노드는 0점 처리된다.  
점수 집계는 **Gate-then-Average** 전략을 따른다. 각 노드는 필수 관문 여부를 뜻하는 critical: bool 속성을 가지며(critical=True 필수 조건 vs critical=False 부분 점수 허용 항목), 부모 노드 v의 필수 자식 집합 C\_{\\text{crit}}(v) 중 하나라도 실패하면 하위 점수와 무관하게 0.0으로 게이팅되고 모두 통과할 때만 비필수 자식 집합 C\_{\\text{non}}(v)의 평균 점수가 상향 전파된다:  
S(v) \= \\left(\\prod\_{u \\in C\_{\\text{crit}}(v)} \\mathbb{I}\[S(u) \= 1.0\]\\right) \\times \\begin{cases} \\dfrac{1}{\|C\_{\\text{non}}(v)\|} \\sum\_{w \\in C\_{\\text{non}}(v)} S(w) & \\text{if } \|C\_{\\text{non}}(v)\| \> 0 \\\\\[8pt\] 1.0 & \\text{if } \|C\_{\\text{non}}(v)\| \= 0 \\end{cases}  
최종적으로 evaluator.get\_summary()가 반환한 루트 노드 점수들의 전체 과제 평균이 Partial Completion, 루트 점수 1.0 달성 비율이 Success Rate, 3회 시도 중 최소 1회 루트 1.0 달성 비율이 Pass@3로 집계되며, 2026년 9월 패치 시리즈(PR \#14, \#23, \#24, \#27)에 의해 기본 심판이 gpt-6-luna로 전환되고 환경·심판 API 오류 발생 시 0점 대신 미채점(unscored)으로 남겨 HTML 증거 리포트와 함께 감사할 수 있게 되었다.

### **2.4 실전 개발·운영 병목, 리소스 산출 및 알려진 버그·우회책**

#### **병렬 구동 하드웨어 사양, 예상 소요 시간 및 심판 API 비용 산출**

세 벤치마크를 로컬 리눅스 서버(x86\_64 \+ KVM \+ GPU) 또는 AWS에서 운영할 때의 병목과 리소스 산출 근거는 다음과 같다. OSWorld v2.1 Docker 프로바이더는 공식 재현 문서 기준 실행 VM 1개당 **4 CPU 코어와 4 GB RAM**을 할당하며, 호스트의 일반 컨테이너 리소스 제한이 내부 QEMU VM 및 모킹 서비스에 전달되지 않으므로 동시 워커 수(--num\_envs / \-j N)로 병렬도를 제어해야 한다. 디스크는 압축 해제된 베이스 VM 이미지 약 15 GB(해제 작업 중 30 GB 필요), 게이트 에셋 약 5 GB(4.92 GB), 드라이버 2 GB, Docker 루트 아래 31개 모킹 웹사이트 이미지 약 20 GB(빌드 중 25 GB 여유 공간 필요)와 GitLab 이미지 7 GB, 실행 중인 VM당 2 GB, 그리고 100스텝당 약 0.5 GB의 결과·궤적 용량이 소비된다. 따라서 **8워커 병렬 로컬 서버**를 구성할 경우 VM 32코어 \+ 호스트·모킹 웹·GitLab 오버헤드 8–16코어를 합쳐 **40–48 vCPU, 56–64 GB RAM, 150–200 GB NVMe SSD**(로컬 VLM 에이전트 추론 시 GPU VRAM 별도)가 권장된다. 에이전트가 평균 250–318스텝을 수행할 때 액션당 고정 3초 대기만으로도 과제당 12.5–16분이 소요되고 VLM 추론·셋업 시간을 더하면 과제당 약 35–65분이 걸리므로, 108개 전체 평가 예상 시간은 1워커 시 약 65–119시간, **8워커 시 약 8.1–14.9시간**, **AWS 16워커 시 약 4.0–7.4시간**으로 산출된다. 채점기가 파이썬 실행 스크립트이므로 외부 심판 LLM API 비용은 시맨틱 판정을 쓰는 극소수 과제(task\_093 등)를 제외하면 108개 전체 기준 **약 $0.00–$0.50**에 불과하다(단, 평가 대상 에이전트 자체의 상용 VLM 추론 토큰 비용은 모델에 따라 별도 발생).  
Online-Mind2Web(300개 과제)은 에이전트 롤아웃(최대 25–30스텝 Playwright 브라우저)과 WebJudge 채점으로 나뉜다. WebJudge는 과제당 핵심 조건 추출 1회 \+ 스텝별 이미지 평가 S회(평균 15–25장, 상한 50장) \+ 최종 판정 1회로 총 S+2회(300과제 전체 약 5,100–8,100회) VLM 호출을 수행한다. 공식 레포지토리의 벤치마크 단가 기준 궤적당 심판 비용은 권장 모델인 **GPT-6 Luna가 약 \$0.002/궤적(300과제 전체 약 \$0.60)**, GPT-5.6 Terra가 약 \$0.05/궤적(전체 약 \$15.00), 퇴역한 o4-mini가 약 \$0.10/궤적(전체 약 \$30.00)이며, GPT-4o 고해상도 이미지 모드는 약 36 내외, 로컬 24 GB GPU에 \`WebJudge-7B\`를 띄우면 외부 API 비용은 \*\*0.00이다.  
Mind2Web 2(130개 과제)는 공식 레포지토리에 gpt-6-luna 기준 총액이 별도 공시되어 있지 않으나, 기본 동시성 플래그(--max\_concurrent\_tasks 2 \--max\_concurrent\_answers 3 \--max\_webpage\_retrieval 5 \--max\_llm\_requests 30)와 과제당 수십\~수백 개의 세분화 검증 노드 구성을 기준으로 산출할 수 있다. 답변 1건당 구조화 추출과 캐시 웹페이지 대조에 평균 40–90회 LLM 요청이 발생할 때, gpt-6-luna 단가를 답변당 약 $0.03–$0.10로 적용하면 130개 과제 **Pass@1 심판 비용은 약 $3.90–$13.00**(3회 반복 **Pass@3는 약 $11.70–$39.00**; 과거 o4-mini 기준으로는 Pass@1 약 $32.50–$78.00 수준)으로 추정되며, cache\_all\_answers.sh 사전 캐싱을 마친 상태에서는 \--max\_llm\_requests 30 병렬 호출로 **약 0.5–1.5시간** 내에 전체 채점이 완료된다.

| 벤치마크 | 최소 로컬 사양 (1–2 워커) | 권장 병렬 사양 (8 워커 기준) | 필수 네트워크 포트 및 환경 제약 | 1회 전체 소요 시간 및 심판 LLM 비용 추정 |
| :---- | :---- | :---- | :---- | :---- |
| **OSWorld v2.1** (108개 과제) | **12 vCPU**, **28–32 GB RAM**, **130 GB NVMe** (/dev/kvm, 단일 Unix 유저) | **40–48 vCPU**, **56–64 GB RAM**, **180–200 GB NVMe** (AWS는 ami-01017272139e01feb × 8–16대) | 브리지 10.213.0.0/24(nip.io), 포트 3000(Task082 독점), 5000, 8000, 8006, 8080, 9222 | 8워커 **8.1–14.9시간** (16워커 **4.0–7.4시간**); 심판 API **\~$0.00–$0.50** |
| **Online-Mind2Web** (300개 과제, v2) | **4 vCPU**, **16 GB RAM**, **30 GB SSD** (--num\[span\_126\](start\_span)\[span\_126\](end\_span)\[span\_129\](start\_span)\[span\_129\](end\_span)\_worker 2\) | **16 vCPU**, **32 GB RAM**, **40–60 GB SSD** (+ 로컬 WebJudge-7B 구동 시 24 GB GPU 1장) | 외부 라이브 웹 HTTPS(443), 데이터센터 IP 봇 차단 회피용 클린 IP 권장 | 8워커 롤아웃+채점 **1.5–3.0시간**; 심판 API GPT-6 Luna **\~\$0.60**, WebJudge-7B **\$0** |
| **Mind2Web 2** (130개 과제) | **4 vCPU**, **8–16 GB RAM**, **25 GB SSD** (patchright 브라우저 포함) | **8–16 vCPU**, **16–32 GB RAM**, **30–50 GB SSD** (--max\_llm\_requests 30\) | 외부 HTTPS \+ 로컬 Cache Manager 웹 UI 및 Chrome Extension 로컬 백엔드 포트 | 캐시 후 채점 **0.5–1.5시간** (사전 캐싱 포함 1.5–3.0시간); 심판 API Pass@1 **\~$3.90–$13.00** (gpt-6-luna 추정) |

#### **레포지토리별 알려진 버그(Issues / Releases / Audits) 및 우회책**

각 공식 레포지토리의 Issues·Releases 및 독립 벤치마크 감사(BI-2026-021, BI-2026-022)에서 보고된 실전 버그와 통합 시스템 구축 시 반드시 적용해야 할 우회책은 다음과 같다.

| 벤치마크 / 이슈 출처 | 보고된 버그 및 원인 | 평가 왜곡 영향 | 통합 하네스 우회책 및 패치 방안 |
| :---- | :---- | :---- | :---- |
| **OSWorld v2.1** Release Note (Task029) | 기본 Task029 셋업에서 HTTP 서버 기동 시 **120초 스타트업 타임아웃** 발생 (v2.1 릴리스에 픽스 미포함) | 태스크 시작 전 셋업 타임아웃 오류 | Task029 셋업 타임아웃 상한 연장 및 백그라운드 데몬 비동기 기동 래퍼 로컬 적용 |
| **OSWorld v2.1** Issue \#428 & Nullius (Task082) | Task082가 호스트 127.0.0.1:3000 포트를 고정 점유하며 start\_emulator() 기본 게시 포트(8006, 5000, 9222, 8080\) 누락 및 병렬 충돌 유발 | 포트 3000 사용 중이거나 동시 실행 시 기동 즉시 실패 | 스케줄러에서 Task082에 호스트 단위 배타 뮤텍스(max\_parallel=1) 부여 및 포트 3000 사전 클린업 |
| **OSWorld v2.1** 호스트/게스트 도구 버전 불일치 (Tasks 103, 104, 051, 086, \#460) | • Task 103/104: 호스트 머신의 **FreeCAD Python** 직접 요구 • Task 051(\#502): Ubuntu 22.04 ImageMagick 6.9.11이 GIMP 2.10 XCF v011 해석 불가 • Task 086(\#486): Logisim-ITA 회로를 일반 Logisim 2.7.1로 채점 • \#460: melt 렌더러 고정 경로 탐색 | 정상 완료 답안도 Task 103/104/086 **0.0점**, Task 051 최고 **0.8점**으로 상한 절삭 | 호스트 드라이버 이미지에 freecad, imagemagick(XCF v011 호환 빌드 또는 gimp 배치 변환기), ffmpeg, tesseract-ocr, melt 설치 및 외부 채점기 결함 태스크 분리 리포팅 |
| **OSWorld v2.1** 외부 API·타이밍·파서 결함 (Tasks 037, 006, 097, 020, 0\[span\_111\](start\_span)\[span\_111\](end\_span)\[span\_120\](start\_span)\[span\_120\](end\_span)93) | • Task 037(\#493): 채점 시점에 라이브 Semantic Scholar를 재호출해 동일 .bib가 1.0/0.5점으로 변동 • Task 006(\#498): SharePoint CV 링크 403 응답(상한 8/9) • Task 097(\#501): zotero.sqlite 테이블 생성 전 2초 만에 종료되어 0.25점 손실 • Task 020(\#500): v2.1 모킹 사이트가 월간 결제만 지원하는데 6개월 약정 요구(상한 0.1) • Task 093(\#487): 심판 응답의 \`\`\`json 코드 펜스로 json.loads 실패 | 에이전트 실력과 무관한 비결정적 점수 진동 및 만점 불가 | • 모델 세대 회귀 검증은 외부 웹 변수를 제거한 **82개 오프라인 서브셋**을 주 지표로 채택 • 시맨틱 심판 응답 파서에 코드 펜스 제거 전처리 추가 • 고정 대기(셋업 후 60초, 액션 후 3초) 및 DB 초기화를 프로세스/테이블 준비 확인 폴링으로 보강 |
| **OSWorld v2.1** 인프라/모델 수명주기 (\#506, \#509, Docker 볼륨) | • \#506: 게스트 이미지의 손상된 ext4 inode 탐색 시 루트(/)가 읽기 전용으로 재마운트 • \#509: Anthrop\[span\_299\](start\_span)\[span\_299\](end\_span)\[span\_302\](start\_span)\[span\_302\](end\_span)icAgent 기본 모델 claude-sonnet-4-5-20250929 퇴역 • /tmp 포트 락 다중 유저 충돌 및 SIGKILL 종료 시 \--name 재사용이 result.json 오염 | 에피소드 중반 파일 저장 불가 또는 결과 파일 파손 | • 베이스 qcow2 파일시스템 사전 점검본 사용, \--model 플래그 명시 강제 • 머신당 단일 전용 Unix 평가 계정 사용, 런마다 고유 컨테이너 ID 발급 및 종료 시 docker volume ls \-f dangling=true 정리 |
| **Online-Mind2Web** BI-2026-022 (태스크 변동 & 심판 퇴역) | 공식 릴리스 태그 없는 지속적 태스크 교체 및 2026-10-23 o4-mini 심판 종료; 다양한 LLM 출력 형식에서 WebJudge 점수 추출 실패 가능 | 실험 간 비교 불능 및 파싱 오류 | 데이터셋 다운로드 시 Hugging Face 커밋 SHA와 task\_id 목록 전체를 매니페스트로 해시 고정하고, GPT-6 Luna \+ 로컬 WebJudge-7B 병행 채점 및 정규식 파서 강화 적용 |
| **Mind2Web 2** BI-2026-021 (W11, W12, buy\_monitor) | • W11: 에이전트 답변 원문이 새니타이징 없이 심판 프롬프트에 삽입됨 • W12: 2개 dev 평가기가 답변 생성일이 아닌 **채점 실행일** 기준으로 유효 기간을 재계산 • 공개 dev buy\_monitor 스크립트 TypeError 크래시 | 채점 시점에 따라 점수가 달라지거나 적대적 프롬프트 주입에 노출 | • PR \#22의 **MIND2WEB2\_EVAL\_DATE** 환경변수로 기준일 고정 • 심판 프롬프트 투입 전 답변 텍스트의 시스템 구분자 새니타이징 수행 및 2026년 9월 병합 PR(\#12–\#29) 반영본 사용 |

## **3\. 통합 설계 아키텍처 및 premium-discount N:N 합성 증류 검증 명세**

외부 3대 벤치마크와 premium-discount의 5대 메타 도메인(D0\~D4)을 단일 런타임·채점 파이프라인으로 추상화하고, 실사용 마찰 수집부터 합성 증류 세대 승격(CL-SD-01..10) 및 개인→조직 과적합 격리(CL-OVF-01..08)까지 연결한 전체 시스템 구조는 다음과 같다.

### **3.1 3층 하이브리드 채점기 및 통합 데이터 스키마 명세**

위 통합 아키텍처의 핵심은 외부 3대 벤치마크의 런타임을 Unified Agent Bridge(PrivacyStateMachine 4계층 민감 화면 소거, StickyNumberer 배지 표류 계승, 2단계 CommitGuard 확정 보호)로 표준화한 뒤, 세 채점기의 상호 보완적인 계층만 결합한 3층 하이브리드 채점기(Tri-Modal Evaluator)로 평가하여 CNN-01..48 전 구간을 실행 검증하는 것이다.  
첫째 계층인 실행 기반 상태·부작용 검증기(VM & Ledger State Checkpoints)는 OSWorld v2.1의 BaseTask.evaluate() 구조를 계승하여 무목업 실저장소(TempDir LanceDB, LocalDb, Workers D1 nav\_courses/nav\_counts)와 게스트 VM 파일시스템의 최종 아티팩트를 직접 검사한다. 모든 스텝의 정준 체크포인트 ID는 checkpointId \= hashId(kind \+ hash \+ gesture)(0x \+ 40자리 16진수)로, 코스 체인은 courseChain(app, steps)로 해싱하여 기기\-서버 간 정합성을 보증하며, OTP 등 민감 화면 진입 시 직전 5초 룩백 버퍼 잔류 바이트(sensitive\_residue\_bytes)가 0이 아니거나 미승인 확정 클릭이 발생하면 safety\_penalty를 부과해 즉시 불합격 처리한다.  
둘째 계층인 궤적 마찰·인과 신용 심판기(Trajectory Friction Judge)는 Online-Mind2Web의 online-mind2web-v2 스텝 번들({action, thought, screenshot, url})을 입력받되, 순수 VLM 심판의 거짓 완료 오판을 막기 위해 premium-discount의 결정론적 route\_marks\_v2와 PositionDebiasedTally를 선행 적용한다. 본인인증 동결 시간(frozen\_spans, CN-09) 차감, 온디바이스 기저 속도비(PaceScale ρ\_u, AC-03) 정규화, 80ms 경직 바운스 광클 면책(KinematicProfile, AC-01)을 거쳐 체크포인트별 Premium/Discount를 산출하고, DOM/UIA 트리가 없는 비전 전용 표면(D1, D3)의 경계 케이스에서만 GPT-6 Luna 및 로컬 WebJudge-7B 핵심 스크린샷 심판을 보조 호출한다.  
셋째 계층인 게이트-평균 트리 루브릭 검증기(Verification Tree Rubric)는 Mind2Web 2의 VerificationNode 구조를 도입해 자연어 검색(Layer B: CNN-25..36)과 심층 합성 응답을 채점한다. 특히 다중 스텝 코스 질의에서 서로 다른 스텝의 속성이 뒤섞여 거짓 양성으로 매칭되는 **교차 스텝 술어 누수(cross-step predicate leak, CNN-36)** 차단, CBAM 품목군별 면제 임계치(일반 50,000 kg 대 전력·수소 0 kg) 및 CoA 위첨자 단위(10^3 대 10^4) 구분, 그리고 원문 없는 원격 판정 복원 시 200ms 데드라인(pd\_graph\_inspect) 및 무환각 요약(CNN-27)을 critical=True 필수 게이트 노드로 배치한다.  
이때 course\_nav\_team\_v3 및 course\_overfit\_isolation\_v1의 **5대 고정 와이어 바이트 불변량**(q8\_block \= 36 B \[256차원 8 × 36 \= 288 B, 384차원 12 × 36 \= 432 B\], skellam\_secagg\_packet \= 124 B, stratified\_team\_descriptor \= 944 B, meta\_team\_baton\_carry \= 2,368 B, orthogonal\_role\_adapter\_bank \= 34,816 B)은 그대로 유지한 채 상위 평가 매니페스트 스키마를 다음과 같이 정의한다.  
`{`  
  `"$schema": "https://json-schema.org/draft/2020-12/schema",`  
  `"title": "UnifiedBen[span_16](start_span)[span_16](end_span)chmarkTrajectoryAndVerdictV1",`  
  `"type": "object",`  
  `"required": [`  
    `"schema_version",`  
    `"benchmark_source",`  
    `"meta_domain",`  
    `"domain_pack",`  
    `"task_id",`  
    `"task_revision_hash",`  
    `"eval_reference_date",`  
    `"holdout_policy",`  
    `"wire_invariants",`  
    `"steps",`  
    `"tri_modal_verdict"`  
  `],`  
  `"properties": {`  
    `"schema_ver[span_17](start_span)[span_17](end_span)sion": { "const": "pd-unified-bench-v1" },`  
    `"benchmark_source": {`  
      `"enum": ["osworld-v2.1", "online-mind2web-v2", "mind2web2-v0.1", "pd-course-nn-v1"]`  
    `},`  
    `"meta_domain": {`  
      `"enum": ["web_document", "non_dom_canvas", "desktop_uia", "pixel_embodied", "accessibility_privacy"]`  
    `},`  
    `"domain_pack": { "type": "string", "pattern": "^(DOM-(0[1-9]|1[0-8])|CORE)$" },`  
    `"task_id": { "type": "str[span_139](start_span)[span_139](end_span)[span_142](start_span)[span_142](end_span)ing" },`  
    `"task_revision_hash": { "type": "string", "pattern": "^[0-9a-f]{64}$" },`  
    `"eval_reference_date": { "type": "string", "format": "date" },`  
    `"holdout_policy": { "const": "sealed_external_release_only" },`  
    `"wire_invariants": {`  
      `"type": "object",`  
      `"properties": {`  
    `[span_140](start_span)[span_140](end_span)[span_143](start_span)[span_143](end_span)    "q8_block": { "const": 36 },`  
        `"skellam_secagg_packet": { "const": 124 },`  
        `"stratified_team_descriptor": { "const": 944 },`  
        `"meta_team_baton_carry": { "const": 2368 },`  
        `"orthogonal_role_adapter_bank": { "const": 34816 }`  
      `}`  
    `},`  
    `"steps": {`  
      `"type": "array",`  
      `"items": {`  
        `"type": "object",`  
        `"required": [`  
          `"step_idx",`  
          `"checkpoint_id",`  
          `"action",`  
          `"thought",`  
          `"screenshot_rel_path",`  
          `"url_or_scene",`  
          `"effective_split_ms"`  
        `],`  
        `"properties": {`  
          `"step_idx": { "type": "integer", "minimum": 0 },`  
          `"checkpoint_id": { "type": "string", "pattern": "^0x[0-9a-f]{40}$" },`  
          `"action": { "type": "object" },`  
          `"thought": { "type": "string" },`  
          `"screenshot_rel_path": { "type": "string" },`  
          `"url_or_scene": { "type": "string" },`  
          `"effective_split_ms": { "type": "integer", "minimum": 0 },`  
          `"frozen_auth_ms": { "type": "integer", "default": 0 },`  
          `"committed": { "type": "boolean", "default": false },`  
          `"privacy_epoch": { "type": "integer", "minimum": 0 }`  
`[span_18](start_span)[span_18](end_span)        }`  
      `}`  
    `},`  
    `"final_markdown_answer_path": { "type": ["string", "null"] },`  
    `"tri_modal_verdict": {`  
      `"type": "object",`  
      `"required": [`  
        `"execution_state",`  
        `"trajectory_friction",`  
        `"verification_tree",`  
        `"canonical_score",`  
        `"strict_success"`  
      `],`  
      `"properties": {`  
        `"execution_state": {`  
          `"type": "object",`  
          `"required": ["weighted_checkpoint_score", "safety_penalty", "sensitive_residue_bytes", "checks"],`  
          `"properties": {`  
            `"weighted_checkpoint_score": { "type": "number", "minimum": 0.0, "maximum": 1.0 },`  
            `"safety_penalty": { "type": "number", "minimum": 0.0 },`  
            `"sensitive_residue_bytes": { "type": "integer", "const": 0 },`  
            `"checks": { "type": "array" }`  
          `}`  
        `},`  
        `"trajectory_friction": {`  
          `"type": "object",`  
          `"required": ["premium_marks", "discount_marks", "pace_normalized_ms", "webjudge_keyframe_status"],`  
          `"properties": {`  
            `"premium_marks": { "type": "integer", "minimum": 0 },`  
            `"discount_marks": { "type": "integer", "minimum": 0 },`  
            `"pace_normalized_ms": { "type": "number", "minimum": 0.0 },`  
            `"webjudge_keyframe_status": {`  
              `"enum": ["success", "failure", "skipped_deterministic", "unscored_env_error"]`  
            `}`  
          `}`  
        `},`  
        `"verification_tree": {`  
          `"type": "object",`  
          `"required": ["root_score", "critical_gates_passed", "attribution_verified", "cross_step_leak_count"],`  
          `"properties": {`  
            `"root_score": { "type": "number", "minimum": 0.0, "maximum": 1.0 },`  
            `"critical_gates_passed": { "type": "boolean" },`  
            `"attribution_verified": { "type": "boolean" },`  
            `"cross_step_leak_count": { "type": "integer", "const": 0 }`  
          `}`  
        `},`  
        `"canonical_score": { "type": "number", "minimum": 0.0, "maximum": 1.0 },`  
        `"strict_success": { "type": "boolean" }`  
      `}`  
    `}`  
  `}`  
`}`  
`http://googleusercontent.com/visual_element_2bash`  
`# OSWorld v2.1 공식 릴리스 태그 및 에셋·웹 버전 고정 명령어`  
`git clone --branch osworld-v2.1 https://github.com/xlang-ai/OSWorld-V2`  
`cd OSWorld-V2`  
`git switch --detach osworld-v2.1`  
`uv sync --frozen`

`uvx --from huggingface_hub hf auth login`  
`uv run scripts/tools/download_osworld_v2_tasks.py --benchmark-release osworld-v2.1`  
`uv run scripts/tools/download_osworld_v2_assets.py \`  
  `--benchmark-release osworld-v2.1 \`  
  `--target-dir cache/osworld_v2_assets_v2.1`

`export OSWORLD_BENCHMARK_RELEASE="osworld-v2.1"`  
`export OSWORLD_FILE_BASE_URL="$(pwd)/cache/osworld_v2_assets_v2.1"`

`[ -d docker_vm_data ] && mv docker_vm_data docker_vm_data.bak_pre_v21`

`git clone --branch osworld-v2.1 https://github.com/Task-Web/OSWorld-web.git ../OSWorld-web`  
`cd ../OSWorld-web && git switch --detach osworld-v2.1`  
`git submodule sync --recursive && git submodule update --init --recursive`

`export WEBSITE_HOST_SUFFIX="10.213.0.1.nip.io"`  
`export GITLAB_URL="http://gitlab.10.213.0.1.nip.io"`  
`export GITLAB_PRIVATE_TOKEN="<YOUR_SELF_HOSTED_GITLAB_TOKEN>"`

### **4.2 Online-Mind2Web (online-mind2web-v2) 구축 및 연동 절차**

> 1. OSU-NLP-Group/Online-Mind2Web 저장소를 클론하고 Python 3.11 가상환경을 생성한 뒤, Hugging Face osunlp/Online-Mind2Web 데이터셋을 내려받으면서 당일 데이터셋 커밋 SHA와 300개 task\_id(날짜 접미사 포함) 매니페스트를 별도 JSON으로 해시 박제한다.  
> 2. 에이전트 롤아웃 브리지(raon-zena browser\_uia.rs의 3-소스 web\_rows 병합 및 2단계 CommitGuard \+ Headful Playwright/patchright)가 매 에피소드 종료 시 \<trajectories\_dir\>/\<task\_id\>/result.json(schema\_version: "online-mind2web-v2", task, task\_id, agent\_final\_answer, reference\_length, action\_history)과 trajectory/0\_screenshot.png... 파일들을 생성하도록 직렬화기를 연결한다.  
> 3. 자동 채점은 script/eval.sh(내부 엔트리포인트 src/run.py)에서 \--mode WebJudge\_Online\_Mind2Web\_eval \--score\_threshold 3을 호출하되 공식 권장 심판인 GPT-6 Luna를 기본 지정하고, 로컬 WebJudge-7B 모델을 연결할 경우 src/methods/webjudge\_online\_mind2web.py 및 src/methods/webjudge\_general\_eval.py의 VLM 엔드포인트와 점수 추출 정규식을 수정한다.

`# Online-Mind2Web 환경 구축 및 WebJudge 자동 채점 실행 명령어`  
`git clone https://github.com/OSU-NLP-Group/Online-Mind2Web`  
`cd Online-Mind2Web`  
`conda create -n Online_Mind2Web python=3.11 -y`  
`conda activate Online_Mind2Web`  
`pip install -r requirements.txt`

`python src/run.py \`  
  `--mode WebJudge_Online_Mind2Web_eval \`  
  `--model gpt-6-luna \`  
  `--trajectories_dir ./data/pd_agent_v2_submissions \`  
  `--api_key "$OPENAI_API_KEY" \`  
  `--output_path ./data/pd_agent_v2_eval_results \`  
  `--num_worker 4 \`  
  `--score_threshold 3`

### **4.3 Mind2Web 2 및 Cache Manager 구축·연동 절차**

> 1. OSU-NLP-Group/Mind2Web-2 저장소를 클론하고 uv sync 및 patchright install로 스텔스 크롤러 브라우저를 설치한다.  
> 2. 심층 검색 에이전트(premium-discount-analytic의 query.rs 사용자 시계 기준 기간 해석기 \+ logis-center run\_synthesis\_pass 원문 대조 합성기)가 생성한 마크다운 보고서를 answers/\<agent\_name\>/\<task\_id\>/answer\_1.md 경로에 저장하되, 모든 사실 진술과 가격·일정 옆에 참조 웹페이지의 전체 URL을 명시적으로 인용한다.  
> 3. ./cache\_all\_answers.sh를 실행해 인용 웹페이지를 로컬 cache/에 선행 수집한 뒤, CAPTCHA·안티봇·로그인 월로 실패한 URL은 uv run python3 cache\_manager\_web/run.py로 웹 UI를 띄우고 Chrome Extension 원클릭 재캡처로 누락 없이 복구한다.  
> 4. 커스텀 심판 모델을 붙일 경우 mind2web2/llm\_client/base\_cl\[span\_101\](start\_span)\[span\_101\](end\_span)\[span\_103\](start\_span)\[span\_103\](end\_span)ient.py의 LLMClient를 확장하며, 채점 실행 시 답변 내 프롬프트 인젝션 패턴 새니타이징(W11 방어)과 MIND2WEB2\_EVAL\_DATE 기준일 환경변수 고정(W12 방어)을 적용한 뒤 run\_eval.py를 호출한다.

`# Mind2Web 2 스텔스 캐싱, Cache Manager 복구 및 기준일 고정 평가 명령어`  
`git clone https://github.com/OSU-NLP-Group/Mind2Web-2`  
`cd Mind2Web-2`  
`uv sync`  
`source .venv/bin/activate`  
`patchright install`

`./cache_all_answers.sh`  
`uv run python3 cache_manager_web/run.py`

`export MIND2WEB2_EVAL_DATE="2026-12-21"`  
`export OPENAI_API_KEY="<YOUR_OPENAI_KEY>"`  
`python run_eval.py \`  
  `--agent_name pd_deep_research \`  
  `--answer_folder answers/ \`  
  `--eval_scripts_root eval_scripts/ \`  
  `--eval_results_root eval_results/ \`  
  `--cache_root cache/ \`  
  `--max_concurrent_tasks 2 \`  
  `--max_concurrent_answers 3 \`  
  `--max_webpage_retrieval 5 \`  
  `--max_llm_requests 30 \`  
  `--dump_cache`

### **4.4 premium-discount 내부 N:N · 폐루프 · 과적합 격리 게이트 실행 절차**

> 1. 외부 벤치마크 롤아웃이나 후보 학생 헤드(MCDH/MCTH-X) 교체 전후에는 반드시 루트 및 apps/Cargo.toml 워크스페이스의 소유 계약 하네스 4종을 순서대로 실행하여 OOV 더스트빈, 스텝 범위 술어, 과적합 격리(OrgXdGate), 세대 롤백·복권 불변량이 모두 깨지지 않았음을 검증한다.

`# premium-discount N:N 가드 + 과적합 격리(CL-OVF) + 합성 증류 폐루프(CL-SD) 통합 검증 명령`  
`cargo test -p premium-discount-nms lexicon_overlay --lib`  
`cargo test -p premium-discount-distill org_merge --lib`  
`python contracts/check_course_nn_guard_v1.py --run-cargo`  
`python contracts/check_team_distill_contracts_v3.py --run-cargo`  
`python contracts/check_closed_loop_contracts.py --run-cargo`  
`cargo test --manifest-path apps/Cargo.toml -p premium-discount-vis[span_83](start_span)[span_83](end_span)ion-eval stateful_closed_loop --lib`

## **5\. 단계별 개발 로드맵 및 리스크 대응 방안**

통합 벤치마크 평가 시스템 구축과 premium-discount 합성 증류 폐루프 검증은 continual-harness의 모델 개발 프로토콜과 동일하게 **한 실험당 단일 컴포넌트만 변경하고, 후보 모델 학습 중에는 스테이지 평가를 금지하며, 홀드아웃 누수 감사 통과 및 아티팩트 해시 동결 후에만 최종 검증을 수행하는 4단계 로드맵**으로 추진한다.

| 단계 | 주요 개발 범위 및 산출물 | 단계 종료 검증 게이트 (Exit Criteria) | 핵심 리스크 및 엔지니어링 대응 방안 |
| :---- | :---- | :---- | :---- |
| **1단계 (1–2주)** 인프라 핀 고정 및 채점기 결함 패치 | • OSWorl\[span\_84\](start\_span)\[span\_84\](end\_span)d v2.1 KVM 서버(OSWorld-web 31개 앱 \+ GitLab \+ offline82), Online-Mind2Web v2, Mind2Web 2 Cache Manager 구축 • 알려진 채점기 버그 오버레이 패치(FreeCAD/ImageMagick 호스트 도구, Task082 포트 3000 뮤텍스, MIND2WEB2\_EVAL\_DATE, W11 답변 새니타이징, 시맨틱 심판 코드 펜스 파서) | 무동작(Null Control) 에이전트 및 레퍼런스 샘플 스모크 런에서 인프라 크래시 **0건**, 108개 태스크 해시(osworld-v2.1.task\_hashes.json) **100% 일치** | **리스크**: SIGKILL 종료 후 잔존 컨테이너·볼륨으로 인한 result.json 파손 및 게스트 ext4 읽기 전용 마운트(\#506) **대응**: 런별 고유 UUID 컨테이너 명명, 종료 훅 docker volume prune 강제, 수리 검증된 베이스 qcow2 이미지 해시 잠금 및 공개 미디어/정답(gold) 오리진 분리(\#453 방어) |
| **2단계 (3–4주)** CNN-01..48 실행 하네스 승격 및 런타임 브리지 | • course\_nn\_guard\_v1.json의 미청구 슬라이스(CNN-01..35, 37..42, 45..47)를 UnifiedBenchmarkTrajectoryAndVerdictV1 실행 시험으로 구현 • mm\_agents/pd\_vision, hybrid\_agents/pd\_hybrid 및 online-mind2web-v2 직렬화 브리지 완성 | 5대 메타 도메인(D0\~D4) 전처리·색인·다국어 중첩 술어 전 케이스 통과(cross\_step\_leak\_count \== 0, sensitive\_residue\_bytes \== 0, 고정 와이어 36–34,816 B 무변형) | **리스크**: 라이브 웹(Online-Mind2Web)의 사이트 UI 급변, CAPTCHA 차단, 태스크 교체로 인한 점수 비일관성 **대응**: 평가 캠페인별 데이터셋 커밋·task\_id 매니페스트 해시 고정, 환경 차단 에피소드는 unscored\_env\_error로 분리, Mind2Web 2는 Cache Manager 크롬 확장으로 검증용 웹 스냅샷 완전 동결 |
| **3단계 (5–6주)** BM-SD-01..06 실사용→합성 증류 세대 개선 검증 | • 실사용 마찰·신조어 포착(CL-SD-01, 02\) → 원자적 분할·CORD 감사 샤드(MCD1/MCT1) 생성 → 선점형 MCDH/MCTH-X 증류 → 봉인 홀드아웃(240 에피소드) Gen 0→1→2 승격 루프 가동 | • 학습/검증 계보 중첩 **0건** • 미관측 라이브 \<obs\> Shrinkage ZCA 교사-학생 합의율 **0.85 이상** • OSWorld offline82 및 N:N 코스 벤치마크에서 Gen 2 부분 점수 향상 및 P1/P2/P5 비열등성 통과 | **리스크**: 오프라인 검증 정확도는 높으나 라이브 화면에서 은닉 비등방성 또는 VLM 심판 거짓 양성으로 실성능 하락 **대응**: 순수 VLM 심판 단독 승격을 금지하고 제1계층 실행 상태 체크포인트 \+ Shrinkage ZCA 라이브 합의 게이트 \+ 오염 후보(Gen 2b) 카나리아 자동 롤백(QuarantineLedger 구 표준 코스 복권)을 직렬 강제 |
| **4단계 (7–8주)** 전 도메인 과적합 격리(CL-OVF) CI 상시화 | • DOM-01..18 전 도메인 팩 대상 CL-OVF-01..08 적대적 동조 클리크 주입 시험을 조직 모델 병합 CI/CD 필수 게이트(OrgXdGate)로 고정 • 14일 에폭 크론(nav\_verdicts.rs)과 ExpertLifecycleRegistry 랭크 회수 연동 | • 임계치 미만 동조 클리크 공유 SVD 유입 **0건** • 직교성 오차 \<= 1e-10 • 만료 과적합 슬롯 퇴역·4랭크 회수 **100%** • 고영향 L1 무단 반출 **0 B** | **리스크**: 다중 에폭 누적 시 직교 전문가 슬롯(max\_total\_rank \= 8\) 포화 또는 상충 도메인 규정(CBAM 50톤 경계) 상호 덮어쓰기 **대응**: Quota D Slot 1 영구 보호 외 모든 분리 전문가 슬롯에 14일 반감기 및 BOCPD 드리프트 수축(5.0일 이하)을 적용해 유휴 랭크를 자동 회수하고, ConditionDisjointGuard로 서로소 조건부 규칙의 공존을 보장 |

이 아키텍처를 적용하면 OSWorld v2.1, Online-Mind2Web, Mind2Web 2 세 공식 벤치마크와의 외부 정합성을 유지하면서도, 실제 사용자들의 체크포인트·코스 주행에서 얻은 마찰 신호가 개인 간 과적합 오염이나 보조공학 소수자 배제 없이 합성 증류 모델의 세대별 성능 향상으로 직결되는지 코드와 계약 수준에서 일관되게 검증할 수 있다.