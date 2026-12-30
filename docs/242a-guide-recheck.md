# 242-A — 가이드 우선순위 1·2·3순위 실출처 대조 (228-A §4 기준)

> 242-A · 2026-12-30 UTC 기록 (실제 열람 2026-12-31 02:22~02:44 KST = 2026-12-30 17:22~17:44 UTC) · 기준 `origin/source` `7a86d042ac5d287fbf9c0566bf6b6aae2da3dbf4` (PR #412 241-A 병합)
> **날짜 기준**: 실제 열람은 2026-12-31 02:22~02:44 KST(= 2026-12-30 17:22~17:44 UTC)지만, `scripts/build.py` 의 `build_date` 가 UTC 날짜(`datetime.now(timezone.utc)`)이고 `_real_lastmod = min(max(날짜), build_date)` · 066-G(dateModified ↔ sitemap lastmod 일치) 게이트 때문에 UTC 기준일 **2026-12-30** 을 `verified_at`·`updated_at` 으로 채택했다(날짜 날조 0).
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처는 날짜를 올리지 않는다.
> 대상: 242-A 전 228-A 우선순위 1순위 `ananta-beginner-guide` · 2순위 `silver-palace-launch-platform-checklist` · 3순위 `silver-palace-world-detective-combat` (모두 lastmod 2026-12-15 · 229-A TOP 10 표 1~3순위).

## 1. 결과 요약

| 순위(242-A 전) | slug | 다시 연 출처 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `ananta-beginner-guide` | anantagame.com 공식 사이트(en·kr·zh-cht) · PR TIMES 2026-08-26 · **Steam 상점 페이지(app 4814120)+appdetails API** · Quartr NetEase Q3 2026 · Gamers Together 2026-11-09 | **확인 + 갱신 4건**(사전 예약 달성 보상 공개 · Steam 지원 언어 16종 · `크로스 플랫폼 멀티플레이` 기능 · 사양란 프로세서/그래픽 TBD) | 5곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (27순위) |
| 2 | `silver-palace-launch-platform-checklist` | 공식 사이트(ko-kr) · 공식 정식 출시 FAQ(246) · 공식 쿠폰 교환 코드 페이지 · 공식 영문 출시 FAQ(244) · **공식 「탐정님께 드리는 환영 선물」(318, 신규 소스)** · ZDNet 코리아 2026-12-14 | **확인 + 정정 1건**(출시 기념 우편: 1월 25일 05:59 UTC+8 은 *수령* 기한이 아니라 *지급 조건* 마감 06:59:59 KST · 우편 유효 기간은 수령 후 30일) + 공식 다운로드 버튼 6종 안내 추가 | 6곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (26순위) |
| 3 | `silver-palace-world-detective-combat` | 공식 사이트(ko-kr)·공식 FAQ(246)·공식 뉴스 목록 · **공식 「탐정 실전 매뉴얼 I」(220)·「II」(236)** · **공식 「개미의 복수」 오프닝(258)** · **공식 버전 일정표(210)** · **스튜디오 서한(376)** · ZDNet · 비즈트리뷴 | **확인 + 정정 3건**(섬광 신호 공식 매뉴얼 확인 · 다음 버전 공식 명칭·개막 시각·01-04 중간 갱신 · 1.0 명칭 통일) + 공식 문서 5곳 신규 소스 | 10곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (25순위) |

→ 242-A 로 `lastmod 2026-12-30` 가이드가 **3편** 늘어 12-30 이 **10편**(240-A·234-A·237-A·240-A·241-A 7편 + 242-A 3편) — 12-24 이후 갱신 **10편**.
→ 분포: **2026-12-15 4편 · 2026-12-16 11편 · 2026-12-24 3편 · 2026-12-30 10편**. 새 TOP 10 은 1~4순위가 12-15, 5~10순위가 12-16(10순위 `silver-palace-daily-vitality-farming-guide`).
→ 228-A 우선순위표·상세 순서·229-A TOP 10 표·분포·출처 합계(242→248곳)를 재계산해 정합(tests/229a · tests/237a).

---

## 2. 1순위 `ananta-beginner-guide` — 아난타 초보자 가이드

### 2.1 실제로 열어 확인한 출처

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://www.anantagame.com/` (en) · `https://www.anantagame.com/kr/index.html` · `https://www.anantagame.com/zh-cht/index.html` | 2026-12-31 02:22~02:44 KST 열람 | 출시 2027-01-15 · 플랫폼 PlayStation 5·Steam·Google Play Games·Google Play·App Store·NetEase Games · 캐릭터 6명(캡틴·시야·타피·리키·영롱·세이머) · 지역 5곳 · **「사전 예약 달성 보상 / Pre-Registration Milestones / 預約里程碑」** 공개 — 글로벌 예약자 15,000,000·20,000,000·25,000,000·30,000,000·35,000,000 + 공식 SNS 팔로워 7,000,000 단계, 보상 **골벤 코인 ×10,000 · 코스튬 염색제 ×10 · 개인 공간 명함 ×1 · 만상권 ×100 · 캐릭터 코스튬 세트 · 페인팅 커스텀패키지 ×1** (en: 10K Golvent · 10 Clothing Dye · 1 Profile Card · 100 Jillion Vouchers · Character Outfit · 1 Car Paint Selector / zh-Hant: 金約幣 × 10,000 · 服飾染色劑 ×10 · 個人空間名片 × 1 · 萬象券 × 100 · 角色服裝套件 · 痛車塗裝自選包 × 1) |
| 2 | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` (NetEase 보도자료, 2026-08-26) | 2026-08-26 | 2027-01-15(금) 세계 동시 출시 · 공식 PC 클라이언트·PC(Steam)·PS5·모바일 · 사전등록 110개국 1,700만 · 제2 도시 重霄 첫 공개 — 가이드 전제와 **일치** |
| 3 | `https://store.steampowered.com/app/4814120/` + `store.steampowered.com/api/appdetails?appids=4814120` | 2026-12-31 02:22~02:44 KST 열람 | 개발 Naked Rain Studio · 퍼블리셔 NetEase Games · Free To Play · **지원 언어 16종(전체 음성: 영어·일본어·중국어 간체·한국어)** · 기능에 **Cross-Platform Multiplayer** · 사양: OS Windows 10/11 64-bit or later, **Processor TBD · Graphics TBD** · 출시 표기 Jan 14, 2027(Steam 미국 기준 표시, coming soon) |
| 4 | `https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd` | 2026-11-19 | "Ananta is scheduled for a global multiplatform launch on January 15, 2027" — **일치** |
| 5 | `https://gamerstogether.cz/en/ananta-characters/` | 2026-11-09 | 공식 사이트 캐릭터 6명(Captain·Shi Ye·Taffy·Richie·Yinglong·Seymour) · "every playable character unlocks through play, with no gacha and no payments" — 가이드의 '보도 기준' 서술과 **일치** |

- 공식 사이트 뉴스(참고 열람): `news/activity/20261208/…` 오프라인 시연회(상하이, 모집 12-08~12-18, 시연 2027-01-08~09) · `news/official/20260827/…` DLSS 4.5 · `news/official/20261228/…` 트레일러 재게시 당첨자 발표. → 출시 시각·사전 다운로드·사양에 관한 새 공식 발표는 **없음**.

### 2.2 본문 갱신 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 사전예약 보상 | "보상 공지가 나오면 조건을 확인한다 (2026년 12월 기준 보상 내용은 미공개)" | 공식 사이트 「사전 예약 달성 보상」: 예약자 1,500만~3,500만 5단계 + SNS 팔로워 700만, 보상 6종 공개 | 체크리스트 1항을 공식 단계·보상 목록으로 교체 |
| 지원 언어 | "음성·자막 지원 언어 … 확인되지 않아 비워 두었습니다" · "확인되지 않은 것: … 음성·자막 언어" | Steam 상점 페이지: 지원 언어 16종, 전체 음성 영어·일본어·중국어 간체·한국어 | 확인된 것/모르는 것 절과 FAQ(한국) 답변 갱신 |
| 크로스플레이 | "콘솔·PC·모바일을 한 계정으로 넘나드는지(크로스플레이·크로스세이브)는 아직 공식 발표가 없습니다" | Steam 기능 목록에 `Cross-Platform Multiplayer`. 크로스세이브(계정 이어하기) 발표는 없음 | 문단·확인된 것 노트·'아직 모르는 것'을 "크로스 플랫폼 멀티플레이는 표시, 크로스세이브는 미발표"로 정정 |
| 사양 | "최소·권장 사양과 설치 용량은 아직 공개되지 않았습니다" | Steam 사양란: OS만 있고 Processor·Graphics **TBD** | 문장 보강(OS만 공개, 프로세서·그래픽 TBD) — 미공개 판정은 유지 |
| 플랫폼 목록 | "PC(공식 클라이언트와 Steam), PlayStation 5, iOS, Android" | 공식 사이트 플랫폼 목록에 Google Play Games 포함 6종 | 문단에 공식 목록 병기(갱신) |

- 확인된 일치 항목(출시일 2027-01-15 · 전세계 동시 · 무료 플레이 · PC 공식 클라이언트/Steam·PS5·iOS·Android · Steam 앱 4814120 · 캐릭터 6명 프로필 · 넷이즈 퍼블리싱·Naked Rain 개발 · 가챠 없음 보도)은 수정 없음.
- 미확인으로 남긴 것: 출시 로스터 · 사양(프로세서·그래픽 TBD) · 설치 용량 · 크로스세이브 · 출시 시각 · 사전 다운로드 일정.
- 참고: Steam의 출시 표기 `Jan 14, 2027` 은 미국 태평양 기준 표시로 공식 2027-01-15(KST)와 같은 시각대여서 충돌 아님(본문 유지).

---

## 3. 2순위 `silver-palace-launch-platform-checklist` — 실버 팰리스 출시·플랫폼 정리

### 3.1 실제로 열어 확인한 출처

| # | 출처 | 페이지 갱신일 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` (공식 사이트) | 2026-12-31 02:22~02:44 KST 열람(브라우저 렌더) | 메인 다운로드 버튼 6종: PC 다운로드 · Google Play · Epic Store · App Store · PS5 · Google Play Games(`is-googleplaypc`) |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246` (공식 정식 출시 FAQ, 2026-12-11) | 2026-12-11 | 출시 2026-12-14 12:00 KST · PC/iOS/Android/PS5 · 서버 4개(Americas, Asia, Europe, HK,MO,TW) · 요구 사양(PC 115GB·i7-8700/GTX1060 6GB/RAM 12GB·권장 i7-12700/RTX3060/RAM 16GB · iOS 40GB·iOS16/A15급·권장 iOS26/A17급 · Android 35GB·Android12/8 Gen1급·권장 Android15/8 Gen3급 · PS5 75GB) · 로그인 5종(Elementa 통행증·Google·PlayStation·Facebook·Apple ID) · Google Play 스토어 50.x 권장 · 이분법 테스트 클라이언트 삭제 · 사전예약 달성 보상 4성 코델리아·재연의 탄환 20·만물 연구 확장편 10·온스 80,000 — 가이드와 **일치** |
| 3 | `https://silverpalace.elementagames.com/special/gift/` (공식 쿠폰 교환 코드 페이지) | 2026-12-31 02:22~02:44 KST 열람 | 교환 코드 입력·Redeem·Redemption History 페이지(로그인 전) — 페이지 생존 확인. 코드 만료 안내는 페이지에 없음(2026-12-22 00:59 KST 만료 서술은 기존 근거 유지) |
| 4 | `https://silverpalace.elementagames.com/en-us/newsDetail?id=244` (공식 영문 출시 FAQ, 2026-12-11) | 2026-12-11 | 위 한국어 FAQ와 같은 내용(출시 2026/12/14 11:00 UTC+8 · 요구 사양 · 저장 공간) — **일치** |
| 5 | `https://zdnet.co.kr/view/?no=20261214165215` | 2026-12-14 | 사전예약 3,500만 · Android·iOS·PC·PS5 동시 출시 · 언리얼 엔진 5 · 146회 이상 뽑기 재화 · 5성 신시아 2세+전용 5성 동기 카드 · 개막 출석 7일 판별 탄환 10개 — **일치** |
| 6 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=318` (**신규 소스**, 공식 「탐정님께 드리는 환영 선물」, 2026-12-14) | 2026-12-14 | 지급 내용 「판별 탄환」×20·「추리 탄환」×10 · 지급 기간 2026/12/15 10:00(서버 시간)~버전 업데이트 점검 전 · 지급 조건 **2027년 1월 25일 06:59:59(KST)** 이전 캐릭터 생성·[우편함] 해제 · 일정 12/15 10:00 판별 10·12/16 10:00 추리 10·12/17 10:00 판별 10 · 연속 로그인 불필요 · **우편 유효 기간 30일** |

### 3.2 본문 정정·갱신 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 출시 기념 우편 기한 | "우편 수령 기한은 2027년 1월 25일 05:59(UTC+8)입니다" · FAQ "2027년 1월 25일 05:59(UTC+8) 전에 캐릭터를 만들고 우편함을 열면…" | 공식 318: 2027-01-25 06:59:59 KST(05:59 UTC+8)는 **지급 조건**(캐릭터 생성·우편함 해제) 마감이고, 우편 **유효 기간은 수령 후 30일**. 지급 기간은 12/15 10:00(서버 시간)~버전 업데이트 점검 전 | 본문·FAQ를 지급 조건 06:59:59(KST) + 수령 후 30일 + 10:00 지급 시각으로 정정 |
| 공식 다운로드 경로 | 플랫폼 표에 PC(공식 PC 런처, Epic Games Store)·PS5·iOS·Android | 공식 홈페이지 다운로드 버튼 6종(PC 다운로드·Epic Store·Google Play·App Store·PS5·Google Play Games) | 플랫폼 표 아래에 공식 다운로드 버튼 6종 안내 노트 추가 |

- 확인된 일치 항목(출시 2026-12-14 12:00 KST·플랫폼 4종·사전예약 3,500만·1.0 「잿더미 신데렐라」·서버 4개·요구 사양·로그인 5종·이분법 테스트 클라이언트 삭제·안드로이드 검은 화면 대응·압축 풀기 실패·다운로드 캐시·사전예약 보상 4종·14일 추론 신시아 2세)은 수정 없음.

---

## 4. 3순위 `silver-palace-world-detective-combat` — 실버 팰리스 세계관·전투 시스템

### 4.1 실제로 열어 확인한 출처 (10곳 → 모두 `verified_at` 2026-12-30)

| # | 출처 | 페이지 갱신일 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` | 2026-12-31 02:22~02:44 KST 열람(브라우저 렌더) | 메인 다운로드 버튼 6종(PC 다운로드·Google Play·Epic Store·App Store·PS5·Google Play Games) — 페이지 생존·구성 확인 |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246` (공식 정식 출시 FAQ) | 2026-12-11 | 출시 2026-12-14 12:00 KST·PC/iOS/Android/PS5·서버 4개 — **일치** |
| 3 | `https://silverpalace.elementagames.com/ko-kr/news` (공식 공지·뉴스 목록) | 2026-12-31 02:22~02:44 KST 열람 | 최신 2026-12-29 제재 공지 · 12-24 「수정사항 및 최적화 안내」(390) · 12-19 스튜디오 편지(376) · 12-16 안정제 특별 보급 — 목록 생존 확인 |
| 4 | `https://zdnet.co.kr/view/?no=20261214165215` | 2026-12-14 | 언리얼 엔진 5 · 오픈월드 탐정 ARPG · 12-14 출시 · 캐릭터 교체 전투 — **일치** |
| 5 | `https://biztribune.co.kr/news/articleView.html?idxno=364309` | 2026-12-14 | 1.0 「잿더미 신데렐라」가 2027-01-25 후속 버전 업데이트까지 약 6주간 운영 · 멀티플레이 '탐욕의 저택' 예정 — **일치** |
| 6 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220` (**신규 소스**, 엘리멘타 「탐정 실전 매뉴얼 I」, 2026-12-11) | 2026-12-11 | 스턴 게이지가 차면 Stunned → 처형(Execution), 취약(Vulnerability)이 처형 피해를 최대 150%까지 상승 · 공명 효과 7종 · **리액터 에너지가 가득 찬 상태의 교대 = 기습기(Tactical Assault)** · 궁극기 — 가이드 전투 절과 **일치** |
| 7 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236` (**신규 소스**, 「탐정 실전 매뉴얼 II」, 2026-12-12) | 2026-12-12 | **노랑 섬광=패링 · 빨강 섬광=회피(패링 불가) · 파랑 섬광=더 강한 공격으로 인터럽트** · 역할 Striker(딜러)·Breaker(스턴)·Support(버프)·Healer(회복·보호막) — 가이드 전투 절과 **일치** |
| 8 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=258` (**신규 소스**, 「개미의 복수」 기간 한정 공연 오프닝, 2026-12-14) | 2026-12-14 | 오픈 기간 서버 오픈 후 ~ **2027/1/4 11:59:59 (서버 시간)** · 한정 5성 「신데렐라」 0.4%·종합 1.4%·최대 100회 최소 1명 · 기간 한정 공연끼리 확정 카운트 공유·계승 · 상설 공연 미추가 — 가이드와 **일치** |
| 9 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=210` (**신규 소스**, 공식 버전 일정표, 2026-12-12) | 2026-12-12 | 12/14 잿더미 신데렐라 → **01/04** 「핏빛 성상에 피어난 장미」·「장미 전쟁」·「사랑과 낙화」 → **01/25** 「지난날의 소망과 첫눈」·「황혼의 샛별」(분젠)·「소망 없는 귀로」·「강령술 수수께끼」·「마음꽃 피는 밤」·「뫼비우스 회랑」·「브레인스토밍: 인지 청소」 · 01/30 「종이 속 애니팝 모험」 · 02/08 「브레인스토밍: 조수 효과」 · 02/10 「일상 조달」 |
| 10 | `https://silverpalace.elementagames.com/en-us/newsDetail?id=376` (**신규 소스**, 실버 스튜디오 서한, 2026-12-19) | 2026-12-19 | 24일 특별 버전 "Of Bygone Dreams and First Snow" · **버전 업데이트 점검 2027/01/25 05:59 (UTC+8)** · 확률·천장 규칙(한정 100회·모티브 80회·상시 80회) · 카운터 90·70 오설정 수정 · 보상 |

### 4.2 본문 정정·갱신 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 섬광 신호 | "노란 섬광은 패링, 붉은 섬광은 회피, 파란 섬광은 강공격으로 대응하는 것으로 정리돼 있습니다(테스트·커뮤니티 기준)" | 공식 「탐정 실전 매뉴얼 II」(2026-12-12): 노랑 패링 · 빨강 회피 · 파랑은 더 강한 공격으로 인터럽트 | "(테스트·커뮤니티 기준)" 제거, 공식 매뉴얼 인용으로 정정 |
| 다음 버전 | "다음 버전은 2027년 1월 25일에 시작됩니다" | 공식 일정표·서한: 「지난날의 소망과 첫눈」(Of Bygone Dreams and First Snow) · 2027-01-25 05:59(UTC+8)=06:59(KST) 업데이트 점검 뒤 · 24일 특별 버전 | 버전 절·FAQ에 명칭·시각·기간 반영 |
| 1.0 중간 갱신 | 없음 | 공식 일정표: 01/04 「사랑과 낙화」·「핏빛 성상에 피어난 장미」(붉은 장미)·「장미 전쟁」 | 버전 절에 1월 4일 항목 반영 |
| '아직 확인되지 않은 것' | "다음 버전의 세부 콘텐츠, 신규 캐릭터 명단, 멀티플레이 콘텐츠의 일정은 공식 공지로 확인되지 않았습니다" | 공식 일정표에 01/25 항목 공개(분젠·「황혼의 샛별」·「소망 없는 귀로」·「강령술 수수께끼」·「뫼비우스 회랑」·「마음꽃 피는 밤」) | 절을 다시 씀 — 남은 미확인은 세부 확률·보상과 '탐욕의 저택' 일정 |
| 확률 근거 문구 | "공식 1.0 론칭 프리뷰 방송과 출시 FAQ" | + 2026-12-19 스튜디오 서한 | 근거 문구 갱신 |
| 도입 안내 | "공식 사이트와 2026년 12월 11일 정식 출시 FAQ, 1.0 업데이트 공지로 확인한 내용만" | + 탐정 실전 매뉴얼 I·II · 버전 일정표(12-12) · 스튜디오 서한(12-19) | 문구 갱신 |
| 1.0 명칭 표기 | en "Ashen Cinderella" · zh-Hant "灰燼仙蒂瑞拉 / 灰燼仙履奇緣 / 灰燼Cinderella" 혼용 | 공식 영문 서한 "Burned to Cinders" · zh-TW 미디어(Ludens Media 2026-12-17) "焚盡灰姑娘" | 3언어 표기를 한 이름으로 통일(en: Burned to Cinders / zh-Hant: 焚盡灰姑娘) |

- 확인된 일치 항목(엘레멘타·언리얼 엔진 5·2026-12-14 12:00 KST 출시·실버니아·LS·1.0 캐릭터 20명·초보자 50/상설 80/한정 모티브 80/한정 캐릭터 100회 이월·4인 교대·리액터 에너지·스턴/처형·공명·역할 4종)은 수정 없음.
- zh-Hant 고유명사 메모: 공식 zh-tw 페이지(`/zh-tw/newsDetail?id=210`·`318`)는 한국어·영어 원문만 제공해, 「焚盡灰姑娘」「舊願與新雪」「愛與凋零」「血色聖像枝頭的玫瑰」「薔薇戰爭」「絆生」은 대만 매체 Ludens Media(2026-12-17) 표기를 따랐다(2026-12-12 공식 일정표 이미지 자체는 한국어 표기).
- 참고 열람(가이드 `sources[]` 밖): 12-24 「수정사항 및 최적화 안내」(390) — 12-19 카운터 90·70 수정, 12-24 수정·최적화 목록. 가이드 주장과 충돌 없음.

---

## 5. 부수 정합(같은 PR 포함)

- `docs/228a-guide-lastmod-priority.md`: 28행 우선순위표·상세 순서 재정렬(12-30 10편 = 19~28순위, 242-A 3편 = 25~27순위 · `ananta-nova-city-map-guide` 28순위), 분포(4·11·3·10편), 출처 합계 242→248곳, 242-A 갱신 노트, 242-A 3편 상세 블록(출처 10/6/5곳).
- `docs/229a-guide-freshness-and-ops-sql.md`: TOP 10 표 재계산(1~4위 12-15, 5~10위 12-16) · 분포 토큰 · 12-30 10편.
- `tests/229a`: 분포 토큰(4·11·3·10편).
- `tests/237a`: `test_docs_228a_229a_recomputed` — TOP10 끝 slug(`silver-palace-daily-vitality-farming-guide`)·분포 토큰·228a 19~28순위(25~27순위 = 세계관·전투 / 출시·플랫폼 / 아난타 초보자 가이드, 28순위 = 노바시티 지도).
- `data/source-labels.json`: 새 라벨 4개(`Steam — app 4814120` · 공식 「탐정님께 드리는 환영 선물」 · 공식 「개미의 복수」 오프닝 · 공식 버전 일정표) en/zh-Hant 번역 추가(탐정 실전 매뉴얼 I·II · 스튜디오 서한 라벨은 기존 번역 재사용).
- `tests/242a`: 이번 차수 정정·갱신 회귀 테스트 추가.
- 금지 파일 무수정: `nexa-shared-data.js` sha256 `eb063335…` 불변 · `scripts/build.py`·`scripts/audit_seo_schema_rich.py`·뮤즈 241-B 영역 수정 0건.

## 6. 재현

```bash
python3 scripts/build.py --clean && python3 -m pytest tests/229a tests/237a tests/241a tests/242a -q
python3 scripts/check_build.py
```
