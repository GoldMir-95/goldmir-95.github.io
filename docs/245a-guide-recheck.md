# 245-A — 아난타 허브 크로스플레이·지원 언어 정합 + `12-16` TOP 4 가이드 실출처 대조

> 245-A · 2026-12-30 UTC 기록 (실제 열람 2026-12-31 05:06~05:45 KST = 2026-12-30 20:06~20:45 UTC) · 기준 `origin/source` `a2d1a01f30b511d7f752abfaf04b1693177bd5a9` (PR #416 244-A 병합·실배포 완료)
> 작업 브랜치 `feat/245a-ananta-steam-meta-and-1216-top4` · 워크트리 `work/tierq-245a-wt`
> **날짜 기준**: 실제 열람은 2026-12-31 05:06~05:45 KST(= 2026-12-30 20:06~20:45 UTC)지만, `scripts/build.py` 의 `build_date` 가 UTC 날짜(`datetime.now(timezone.utc)`)이고 `_real_lastmod = min(max(날짜), build_date)` · 066-G(dateModified ↔ sitemap lastmod 일치) 게이트 때문에 UTC 기준일 **2026-12-30** 을 `verified_at`·`updated_at` 으로 채택했다(날짜 날조 0).
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처는 날짜를 올리지 않는다.

## 1. 결과 요약

### Queue 1 — 아난타 허브 크로스플레이·음성 언어 확인값 정합 (`data/games/ananta/*`)

| 항목 | 이전(허브) | Steam 공식 페이지 재확인(2026-12-31 05:07 KST = 2026-12-30 20:07 UTC) | 조치 |
|---|---|---|---|
| 크로스플레이 | 개요 행 "발표되지 않음 · 미확인(wait)" · `game_meta.open_questions[crossplay] = unconfirmed` | Steam 상점 페이지(app 4814120, `https://store.steampowered.com/app/4814120/`) 기능 목록 **`Cross-Platform Multiplayer`** · Steam `appdetails` categories `크로스 플랫폼 멀티플레이어` · 크로스세이브 문구는 없음 | `home.json` 개요 행 값 교체·`kind: ok`·status "확인" 3언어 · `game_meta.open_questions` 에서 제거 · `facts[crossplay]` 추가(출처 Steam, verified_at 2026-12-30) |
| 음성·자막 지원 언어 | 개요 행 "발표되지 않음 · 미확인(wait)" · `open_questions[voice_languages] = unconfirmed` | `See all 16 supported languages` · Steam `appdetails` `supported_languages` 16종, `*음성이 지원되는 언어` = **영어·일본어·중국어 간체·한국어** | `home.json` 개요 행 값 교체·`kind: ok` 3언어 · `facts[voice_languages]` 추가 |
| 개요 섹션 제목 | "아직 확인되지 않은 항목" (7행) | 두 행이 확인값으로 바뀌어 제목이 더는 맞지 않음 | "출시 전 확인 상태" / "Pre-launch status" / "上市前確認狀態" 로 3언어 교체(행 7개 유지 — 086c 계약) |

→ 허브 개요 7행 중 크로스플레이·음성 언어 2행이 `wait/미확인` → `ok/확인` 으로 바뀌었고, `game_meta.facts`("확인된 사실")에 같은 2행이 추가됐다. `facts` 출처 URL 은 기존 `official_links` 의 Steam URL 과 같은 값이라 고유 URL 수는 21 그대로, 참조 수만 57→59.

### Queue 2 — `12-16` TOP 4 가이드 실출처 대조 (`docs/229a` TOP 10 최상위 4편)

| 순위(245-A 전) | slug | 다시 연 출처 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `silver-palace-characters-free` | 공식 사이트(브라우저 렌더)·공식 정식 출시 FAQ(246)·공식 뉴스 목록·Prydwen 캐릭터 DB(12-28)·silpal.gg 한국어 이름 대조표 · **신규** Silver Palace Meta 전투 메커니즘(12-30 인게임 확인) | **정정 4건** — 속성 소개 문단의 "보스 저항을 피한다"는 1.0 동일 저항 모델로 교체 · "부식 약점 보스" note 교체 · "약점 속성 맞추기" 문장 교체 · FAQ "무료 캐릭터 3명" → 본문과 같은 6명(+첫 뽑기 알프)으로 정렬 | 6곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (21순위) |
| 2 | `silver-palace-boss-gate-guide` | 공식 「탐정 실전 매뉴얼 I」(220)·「II」(236)·공식 사이트(브라우저) · Tooltip.gg 게이트 목록·엔드게임 가이드(12-30 갱신) · Prydwen Implements(12-08)·게임 모드(12-08) · Game8 임플리먼트(12-18)·일일(12-19) · Silver Palace Wiki(12-22) · Silver Palace Codex 보스·스턴처형(12-15/12-11) · GachaDex(10-24) · SilverPalaceTools(12-17) · Hako 장비 · SilverPalace.life 게이트(12-17) · Silver Palace Meta 적 DB(구리 손가락·장검 전문가, 12-14) · GM Treks(12-26) · **신규** Silver Palace Meta 전투 메커니즘(12-30) | **속성 저항 모델 전면 정정** — 요약·3분 요약·전투 규칙 절(표·문단·note)·보스 12종 표 머리/대응 2칸·게이트 8종 표·파밍 실수·사건 회고·게이트 보스 4종 출처표·확인 못한 것·FAQ 3언어. CBT2 40% 표는 "CBT2 내성(참고)" 열로만 남기고 1.0 인게임 확인(일곱 속성 동일 저항, 야외 0%·상시 구간/훈련 10%·임플리먼트 보스 13.6%)을 본문 기준으로 삼음 | 19→20곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (14순위) |
| 3 | `silver-palace-daily-vitality-farming-guide` | 공식 사이트·공식 뉴스 목록 · Game8 초보자 가이드(12-29)·일일(12-19) · AllThingsHow(12-17) · Prydwen 활력·자유 시간(12-08)·팁(12-28)·성장(12-08) · Tooltip.gg 엔드게임(12-30) · GachaDex · Silver Palace Meta 호텔 · SilverPalaceCalc(12-26) · SilverPalaceBuild(12-30) · Silver Palace Wiki · SilverPalace.life 규칙 화면(12-17) | 본문 충돌 0건 — 수치(활력 240·6분당 1·리필 60/120 결정·하루 6회·주 3회 60·체크인 60·메리트 3,000·900 결정) 모두 일치. **출처 URL 오류 1건 교정**: source 2 라벨("Game8 초보자 가이드")과 URL(`651064` = 임플리먼트 목록)이 어긋나 URL 을 `648851`(Game8 초보자 가이드 12-29 갱신)로 교정 | 16곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (16순위) |
| 4 | `silver-palace-endgame-hotel-guide` | 공식 사이트·공식 뉴스 목록 · Tooltip.gg 엔드게임(12-30)·게이트 · SilverPalace.life 호텔(12-26)·게이트(12-17) · GachaDex · Silver Palace Fan Site(12-22) · Kaiden.gg(12-30) · Hideout Guides · Silver Palace Meta 엔드게임 모드 가이드 · Game8 일일(12-19) · Prydwen 게임 모드(12-08) · SPBUILD 게임 모드(12-14) · **신규** Silver Palace Meta 전투 메커니즘(12-30) | **정정 5건** — 사건 회고 보스의 "정화/연소 40% 내성" 표기 제거 · "40% 내성 겹치면 60%" 문장 교체 · 두 팀 표 "40% 내성에 맞춰 속성만 바꾸면 됨" 교체 · "두 번째 팀 다른 속성 = 40% 내성 분담" 문장 교체 · 실수 표·확인 못한 것의 40% 내성 항목 정리. 호텔 수치(3갈래 16난이도·3,000 메리트·1회차 보상·에피파니 목록)는 모두 일치 | 13→14곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (17순위) |

→ 분포: **2026-12-15 0편 · 2026-12-16 4편 · 2026-12-24 3편 · 2026-12-30 21편**. 출처 합계 251→**254곳**(`silver-palace-characters-free` 5→6 · `silver-palace-boss-gate-guide` 19→20 · `silver-palace-endgame-hotel-guide` 13→14).
→ 새 TOP 10: 1~4순위 12-16 4편(`silver-palace-thinking-experiment-guide` 1위 → `silver-palace-weapons-implements-guide` 4위) · 5~7순위 12-24 3편 · 8~10순위 12-30 3편(`silver-palace-equipment-build-guide`·`gta-6-release-map-characters-guide`·`silver-palace-district-exploration-guide`).

---

## 2. 1순위 `silver-palace-characters-free` — 실버 팰리스 캐릭터 20명

### 2.1 실제로 열어 확인한 출처 (6곳 전부 2026-12-30 갱신)

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더 2026-12-31 05:44 KST) | `/ko-kr/home` 리다이렉트 | 다운로드 버튼 6종(PC 다운로드·Google Play·Epic Store·App Store·PS5·Google Play Games) — 생존 확인 |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246` (공식 정식 출시 FAQ) | 2026-12-11 | 2026-12-14 12:00 KST 출시 · PC/iOS/Android/PS5 · 서버 4개 · 사전예약 달성 보상 4종(4성 코델리아 등) · 동일 서버 내 플랫폼 간 데이터 연동 — **일치** |
| 3 | `https://silverpalace.elementagames.com/ko-kr/news` | 2026-12-31 열람 | 최신 소식 목록: 12-31 「가벼운 여행 가이드」 이벤트 · 12-29 제재 · 12-24 수정사항 · 12-19 스튜디오 편지 — 1.0 버전 일정 외 캐릭터 추가 공지 없음 |
| 4 | `https://www.prydwen.gg/silver-palace/characters` | Last updated **28/December/2026** | 20명 목록(Alf … Tinsley, Red Rose 1.0 표기) — **일치** (라벨 날짜 12-14 → **12-28** 교정) |
| 5 | `https://silpal.gg/ko/characters/` | 2026-12-31 열람 | 20명 · 7속성 분포(연소 4 · 응결 3 · 전격 3 · 중력 3 · 방사 3 · 정화 3 · 부식 1) · 등급(5성 8·4성 12) · 역할 표 — **일치** |
| 6 | `https://www.silverpalacemeta.com/guides/combat-mechanics` (**신규 소스**) | checked in game on **December 30, 2026** | 일곱 속성 공통 저항(야외 0% · Ongoing Project·훈련 10% · Implement Overhaul bosses 13.6%) · "No element beats another" · "Every enemy has seven gauges" |

### 2.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 속성 소개 | "속성은 보스의 저항을 피하고 목표 공명을 맞추는 데 쓰이며…" | 12-30 인게임 확인: 모든 적이 일곱 속성에 같은 저항 — 저항 차등 없음 | 속성 절 P 3언어 교체(같은 속성 공명 게이지·공명 효과 목적 + 1.0 동일 저항 문장) |
| 부식 note | "부식 약점을 가진 보스를 상대할 때 선택지가 좁습니다" | 약점 모델 없음 — 부식은 모르가네 1명뿐이라 공명 구성 선택지가 좁은 것 | note 3언어 교체 |
| 역할 절 P | "보스의 약점 속성을 맞추는 것은 역할을 갖춘 다음 문제입니다" | 1.0은 속성 저항이 같아 속성은 공명 3+1·공명 효과로 맞추는 문제 | P 3언어 교체 |
| FAQ "무료로 받는 캐릭터" | 탐정·신시아 2세·코델리아 3명만 열거(본문은 무료 6명 + 첫 뽑기 알프) | 본문 `free-characters` 절과 같은 6명(탐정·신시아 2세·벤담·코델리아·로른·퍼소) + 알프 | FAQ 답변 3언어 정렬 |

- 확인된 일치 항목(20명·등급 8/12·속성별 인원·역할 표기·무료 캐릭터 경로·신데렐라 2027-01-04 한정·붉은 장미 2027-01-04·다음 버전 2027-01-25)은 수정 없음.

---

## 3. 2순위 `silver-palace-boss-gate-guide` — 실버 팰리스 보스 12종·게이트 공략

### 3.1 실제로 열어 확인한 출처 (20곳 전부 2026-12-30 갱신)

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220` (공식 「탐정 실전 매뉴얼 I」) | 2026-12-11 | 스턴 게이지·취약(최대 150%)·처형(Stunned 적)·공명 7종 정의 — **일치**. 처형이 파티 버프를 준다는 문장 없음 |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236` (공식 「탐정 실전 매뉴얼 II」) | 2026-12-12 | 노랑 패링·빨강 회피·파랑 끊기 · Striker/Breaker/Support/Healer 4역할 — **일치** |
| 3 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더) | 2026-12-31 05:44 KST | 다운로드 버튼 6종 — 생존 확인 |
| 4 | `https://tooltip.gg/silver-palace/gauntlets/` | 2026-12-31 열람 | 게이트 30 활력·사건 회고 60·주 3회 · 게이트 8종 보스·드롭 세트 2종 쌍 · 사건 회고 두 보스(병 속의 배아 / 영원히 타오르는 체인소드)·적 레벨 32 — **일치** |
| 5 | `https://tooltip.gg/silver-palace/guides/endgame/` | **Updated Dec 30, 2026** | 힐베르트 호텔 3갈래 16난이도 · 권장 레벨 20·30·40·50·60·80 · 1회차 보상 · 메리트 200/500/1,000/1,000/1,500/1,500 · 에피파니 7권 목록 |
| 6 | `https://www.prydwen.gg/silver-palace/guides/implements-guide` | Last updated 08/December/2026 | 임플리먼트 4슬롯·최대 Lv 70·슬롯별 주능력치 — **일치** |
| 7 | `https://www.prydwen.gg/silver-palace/guides/game-modes-guide` | Last updated 08/December/2026 | Daily/Potential/Implement Overhaul 30 활력 · Case Review 60 — **일치** |
| 8 | `https://game8.co/games/Silver-Palace/archives/651064` | Last updated **December 18, 2026** | 세트 16종 4세트 효과 · 게이트 8종 ↔ 세트 2종 쌍 · 위기 등급 2 글러튼 처치 후 해금(S.T.A.T.S. 2층 거울·명성 20) — **일치** (라벨 12-15→12-18) |
| 9 | `https://game8.co/games/Silver-Palace/archives/649906` | Last updated December 19, 2026 | 사건 회고 주 3회·활력 60 — **일치** |
| 10 | `https://silverpalacegame.wiki/guides/boss-guide-silver-palace/` | Updated December 22, 2026 | CBT2 관측: 스턴 8,000/600 14회 · Vita et Mors 4,000/7회 · 보스별 40% 내성(베타) — 스턴 수치 **일치**, 40% 는 CBT2 값 |
| 11 | `https://silverpalaces.wiki/guides/silver-palace-bosses` | Last Updated 2026-12-15 | 40% 내성표·"Execution buffs the party / Weakened" — 12-30 인게임 확인과 **충돌**(출처 쪽이 CBT2 기준) |
| 12 | `https://silverpalaces.wiki/guides/silver-palace-stun-execution-guide` | Last Updated 2026-12-11 | 40% 모델·파티 버프·약화 서술 — 12-30 인게임 확인과 **충돌** |
| 13 | `https://www.gachadex.gg/silver-palace/guides/boss-guide/` | Updated Oct 24, 2026 | 출시 전 40% 내성표 — 베타 자료 |
| 14 | `https://silverpalacetools.com/boss-guide` | **December 17, 2026** | "beta data, subject to change" 명시 · 40% 내성표 — 베타 기준 (라벨 12-12→12-17) |
| 15 | `https://hakosilverpalace.com/gear-guide` | Creator Test Server | Implement Perfection 4피스 200,000 Oz → +23%(탐정)·+26%(신데렐라)·+27%(Rex) · Epiphany Perfection +4~7% — **일치** |
| 16 | `https://silverpalace.life/database/gauntlets/` | Updated **Dec 17, 2026** | 게이트 8종 적 레벨 32·39·45·57·66·80 · 활력 30·온스 500·명성 150 · 사건 회고 적 레벨 32/42/49/62/70/80·오운스 8,750~20,000 — **일치** (라벨 12-15→12-17) |
| 17 | `https://www.silverpalacemeta.com/enemies/arms-smuggler-copper-finger` | last checked **14 December 2026** | **No weakness, no raised resistance** · 일곱 속성 동일 저항(야외 0%·Ongoing Project/훈련 10%·Implement Overhaul bosses 13.6%) · 인게임 설명 "No Intel" · 출시 신규 — **일치** |
| 18 | `https://www.silverpalacemeta.com/enemies/longblade-specialist` | last checked 14 December 2026 | **No weakness, no raised resistance** · Faction MISS · Brainstorm 5 · 인게임 설명(Young samurai from the East…) — **일치** |
| 19 | `https://gmtreks.com/silver-palace/page/01M9T2GQ81YG6HG2J56HN197XK` | Last Updated **December 26, 2026** | "Bosses have no attribute weakness… Every enemy takes 10% less damage from all seven Reactor Attributes" · 정신 돌파 보스 I~VI(글러튼·렉스·헤비클램·무혼 경·훈장 기사·리드&치프) — 1.0 동일 저항 모델 **일치** (라벨 12-15→12-26) |
| 20 | `https://www.silverpalacemeta.com/guides/combat-mechanics` (**신규 소스**) | checked in game on **December 30, 2026** | 일곱 속성 공통 저항(0%·10%·13.6%) · Weakened = 힐베르트 호텔 전용(16초) · "Gauges do not drain" · 스턴 11초 + 최대 5초 · 처형 = 실버드립·그 속성 공명 게이지 충전 |

### 3.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 요약·3분 요약 | "모든 적이 7속성에 10% 바닥 내성, 보스는 한 속성만 40%까지 올라가 60%로 깎입니다 / 딜러 속성을 바꾸는 것만으로 딜이 1.5배" | 12-30 인게임 확인: 모든 적이 일곱 속성에 **같은** 저항(야외 0%·상시 구간/훈련 10%·임플리먼트 보스 13.6%) — 속성 선택으로 얻는 피해 차이 없음 | 요약·첫 bullet 3언어 교체(역할·같은 속성 공명 기준) |
| 전투 규칙 절 제목·문단·표·note | "약점 속성이 없는 게임 — 대신 '40% 내성'을 피합니다" · 40%/10%/30% 내성표 · "40% 속성을 확인하고 피한 뒤 팀을 짠다" · 보스별 40% 목록 | 12-30 인게임 확인 표: 야외 0% / 상시 구간(사고 실험)·훈련 10% / 임플리먼트 정비 보스 13.6% — 전 속성 공통. CBT2 보스별 40% 는 "1.0에서 확인되지 않음" | 절 제목·P·표(4행)·P·note 3언어 교체. 40% 목록은 "CBT2에서 40%로 기록된 보스" 로만 남김 |
| 보스 12종 표 | 머리 "40% 내성 · 테너시티" · 매니저&감독관 "응결·중력이면 두 내성을 다 피하고" · 무혼 경 "전격·연소 딜러가 답입니다" | 1.0 동일 저항 — 속성으로 고를 대상 없음 | 머리 "CBT2 내성(참고) · 테너시티" · 두 칸의 속성 추천 문장 3언어 교체 · note 추가 |
| 게이트 8종 절 | "40% 속성은 피하고, 출처가 갈리는 네 게이트는 입장 화면 확인" · 표 머리 "보스 · 40% 내성" · 늑대왕의 사냥 "전격(렉스·로른) 주력은 피하세요" · 돌비 포격/외부 도전/가는 등불/도망자의 계략 "출처가 갈립니다" | 1.0 게이트 보스도 일곱 속성 동일 13.6% · tooltip.gg 의 부식·연소 표기는 적 속성 표기 | 절 P·표 머리("보스 · 속성 표기")·5행 클리어 요령 3언어 교체 |
| 게이트 파밍 실수 | "보스 내성을 무시한 팀: 40% 속성 주력이면 피해가 60%" | 속성 저항 차등 없음 | 실수 bullet 3언어 교체("속성 표기만 보고 주력을 바꾸는 실수") |
| 사건 회고 절 | "내성과 테너시티가 같은 규칙으로 다시 적용되니…" | 1.0 동일 저항 | 문장 3언어 교체 |
| 게이트 보스 4종 출처표·note | tooltip.gg "부식 40% / 연소 40%" · meta "전 속성 10%" · stashgg 미확인 → "어느 쪽도 정답으로 적지 않습니다" | silverpalacemeta 적 DB(12-14 확인): 추가로 높은 저항 없음 — 일곱 속성 동일(임플리먼트 보스 13.6%). tooltip.gg 는 적 속성 표기 | 출처표 2행·note 3언어 교체 |
| 확인 못한 것 | "보스별 40% 내성은 CBT2 관측값…" · "야성의 집행자 연소 30% 예외" · "네 보스 40% 내성 속성은 출처가 갈립니다" | 1.0 인게임 확인에서 동일 저항 | 항목 3건 3언어 갱신 |
| FAQ | "약점 속성은 없습니다. 모든 적이 7속성에 10% 기본 내성… 40%를 피해 딜러를 고르는 것이 정답" | 1.0 인게임 확인 기준으로 교체 | FAQ 0 답변 3언어 교체 |
| 출처 | 19곳 · 라벨 "…내성 (2026-12-14 확인)" 등 | — | 20곳(신규 Silver Palace Meta 전투 메커니즘) · 라벨 7건 날짜/표기 교정(en·zh-Hant 번역 추가) |

- 확인된 일치 항목(공식 매뉴얼의 스턴·취약 150%·처형 정의·신호 3색, 게이트 8종 드롭 세트 쌍, 활력 30·온스 500·명성 150, 임플리먼트 4세트만 유효·2세트 효과 없음·레벨 20/40/60/70, 위기 등급 2 해금 경로(정신 돌파 I 글러튼·S.T.A.T.S. 2층 거울), 사건 회고 주 3회·활력 60·적 레벨 32~80, 4피스 강화 비용 200,000·딜러 피해 23~27%)은 수정 없음.

---

## 4. 3순위 `silver-palace-daily-vitality-farming-guide` — 실버 팰리스 일일·주간 루틴

### 4.1 실제로 열어 확인한 출처 (16곳 전부 2026-12-30 갱신)

| # | 출처 (`sources[]` 순서) | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 0 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더) | 2026-12-31 05:44 KST | 다운로드 버튼 6종 — 생존 확인 |
| 1 | `https://silverpalace.elementagames.com/ko-kr/news` | 2026-12-31 열람 | 최신 소식 목록(12-31 이벤트·12-24 수정사항·12-19 스튜디오 편지) — 1.0 이후 루틴 수치 변경 공지 없음 |
| 2 | `https://game8.co/games/Silver-Palace/archives/648851` (**URL 교정**: 이전 `651064`) | Last updated **December 29, 2026** | 메인 스토리 첫 메이저 케이스가 Agenda·Phase Plan·Challenges·City Property 해금 · Reputation → Crisis Level — 라벨 "Game8 초보자 가이드"와 일치 |
| 3 | `https://game8.co/games/Silver-Palace/archives/649906` | Last updated December 19, 2026 | 사건 회고 주 3회·활력 60 · 활력 240·6분당 1 · 리필 1~2회 60 결정·3회부터 120 결정·하루 6회·04:00 초기화 |
| 4 | `https://game8.co/games/Silver-Palace/archives/649906` (같은 페이지·별칭 라벨) | Last updated December 19, 2026 | 일일 도시 순찰 10개 과제 스텝표(접속 20·활력 150 소모 60·궁극기 3회 20·선물 20·호텔 1회 80·주식 30·재료 3개 20·자유 시간 10 소모 30·소모품 1회 20·위장 적 40, 합계 340) — **일치** |
| 5 | `https://allthings.how/silver-palace-vitality-guide-what-to-spend-it-on-and-the-daily-routine-agenda/` | Updated **Dec 17, 2026** | 240·30·Case Review 60·안정제 60 · 결정 리필 하루 6회(1~2회 60, 나머지 4회 120) · Agenda 04:00 서버(=아시아 20:00 UTC) — **일치** (라벨 12-15→12-17) |
| 6 | `https://www.prydwen.gg/silver-palace/guides/vitality-free-time-guide` | Last updated 08/December/2026 | 활력 6분당 1·상한 240·24시간 · 자유 시간 상한 300·24분당 1 · 안정제 60 — **일치** |
| 7 | `https://www.prydwen.gg/silver-palace/guides/tips-tricks` | Last updated 28/December/2026 | 활력 240·6분당 1·안정제 후반용 · 주력 4인 · 패시브 전원 개방 — **일치** |
| 8 | `https://www.prydwen.gg/silver-palace/guides/character-progression-guide` | Last updated 08/December/2026 | 잠재 돌파 20·30·40·50·60·70 · 최대 80 · 메서드 4종 최대 10 · 9→10 에 보스 재료·Twin Argent Sands — **일치** |
| 9 | `https://tooltip.gg/silver-palace/guides/endgame/` | **Updated Dec 30, 2026** | 호텔 3갈래 16난이도 · 60 활력 인센티브(레벨 30부터) · 월요일 04:00 초기화 · 메리트 3,000 — **일치** (라벨 12-15→12-30) |
| 10 | `https://www.gachadex.gg/silver-palace/guides/hilberts-hotel/` | Updated Oct 18, 2026 | 메리트 500 단위 6단계 → 결정 900·오운스 300,000·인사이트 책 23권 · 체크인 40·80(베타) — 합계 **일치** |
| 11 | `https://www.silverpalacemeta.com/hilberts-hotel` | 2026-12-31 열람 | 3갈래 16난이도 · 주간 메리트 상한 3,000(상위 2판) · 체크인 인센티브 60 활력(난이도 II 이상 = 레벨 30부터) — **일치** |
| 12 | `https://silverpalacecalc.com/daily-reset/` | Last updated **2026-12-26** | 04:00 서버 일일 · 월요일 04:00 주간(호텔 메리트) · 활력 240·6분당 1·24시간 — **일치** (라벨 12-15→12-26) |
| 13 | `https://www.silverpalacebuild.com/guides/gearing-guide` | **Updated 30 December 2026** | 임플리먼트 Lv 20·40·60·70 드롭 · 16세트 4세트만(2세트 효과 없음) · 8단계 드롭 쌍 — **일치** (라벨 12-14→12-30) |
| 14 | `https://silverpalacegame.wiki/guides/boss-guide-silver-palace/` | Updated December 22, 2026 | 게이지·내성 데이터마인(CBT2) — 참고 |
| 15 | `https://silverpalace.life/database/rules/` | Updated Dec 17, 2026 | 게임 내 "About…" 규칙 화면 모음(카탈리스트·에피파니·페가수스 등) — 참고 |

### 4.2 정정·갱신 (3언어 본문 변경 0건)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 출처 2 URL | 라벨 "Game8 실버 팰리스 초보자 가이드 (2026-12-15 갱신)" · URL `…/651064`(임플리먼트 목록) | Game8 초보자 가이드 = `…/648851` (2026-12-29 갱신) | URL·라벨 교정(en·zh-Hant 번역 추가) |
| 라벨 날짜 4건 | 12-15·12-15·12-14 등 | AllThingsHow 12-17 · Tooltip.gg 12-30 · SilverPalaceCalc 12-26 · SilverPalaceBuild 12-30 | 라벨 교정 + 번역 추가 |

- 본문 수치(활력 240·6분 1·서버 04:00/KST 05:00·월요일 04:00·자유 시간 300·안정제 60·리필 60/120 결정 하루 6회·게이트 30·사건 회고 60 주 3회·오운스 8,750~20,000·명성 300·메리트 3,000·결정 900·오운스 300,000·인사이트 책 23권·체크인 60·4피스 200,000·23~27%·에피파니 완성 4~7%)는 모두 출처와 일치해 수정 없음.

---

## 5. 4순위 `silver-palace-endgame-hotel-guide` — 실버 팰리스 엔드게임 공략

### 5.1 실제로 열어 확인한 출처 (14곳 전부 2026-12-30 갱신)

| # | 출처 (`sources[]` 순서) | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 0 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더) | 2026-12-31 05:44 KST | 다운로드 버튼 6종 — 생존 확인 |
| 1 | `https://tooltip.gg/silver-palace/guides/endgame/` | **Updated Dec 30, 2026** | 3갈래 16난이도 · Glory I~VI 권장 20·30·40·50·60·80 / 1회차 60·60·60·80·80·100 결정 · 메리트 200·500·1,000·1,000·1,500·1,500 · Hardship·Modernity I~V 30·40·50·60·80 · 에피파니 7권 목록(Glory IV+/Hardship·Modernity III+) · Möbius Strip 2027-01-25 — **일치** (라벨 12-15→12-30) |
| 2 | `https://tooltip.gg/silver-palace/gauntlets/` | 2026-12-31 열람 | 사건 회고 60 활력·주 3회·적 레벨 32~·오운스 8,750·명성 300 · 두 보스(삶과 죽음 Alba / 신데렐라)와 재료 — **일치** |
| 3 | `https://silverpalace.life/database/hotel/` | Updated **Dec 26, 2026** | 3갈래 · Glory I 적 레벨 20·메리트 200·스탬프 20·1회차 60 결정/III권 5/25,000 오운스 · 추천 파트너 · 체크인은 상위 난이도에서 — **일치** (라벨 12-15→12-26) |
| 4 | `https://silverpalace.life/database/gauntlets/` | Updated **Dec 17, 2026** | 사건 회고 I~VI 적 레벨 32/42/49/62/70/80 · 오운스 8,750/11,500/14,500/16,800/18,750/20,000 · 명성 300 · 추가 드롭(II권·강철 책갈피 / III권·금빛 책갈피) — **일치** (라벨에 12-17 추가) |
| 5 | `https://www.gachadex.gg/silver-palace/guides/hilberts-hotel/` | Updated Oct 18, 2026 | 메리트 500 단위 6단계 150 결정 합계 900·오운스 300,000·인사이트 책 23권 · 체크인 40·80(베타) — 합계 **일치** |
| 6 | `https://silverpalace.gg/guides/hilberts-hotel/` | Updated **22 Dec 2026** | 메인 1인만 전투 · 체크인 인센티브 = 에피파니 획득처(위기 4부터 7권 중 2권) — **일치** (라벨 12-12→12-22) |
| 7 | `https://www.kaiden.gg/silver-palace/tutorials/hilberts-hotel-combat-200191/` | Last updated **December 30, 2026** | "Only the Main Character can fight… Tactical Assaults" — **일치** (라벨 12-02→12-30) |
| 8 | `https://www.hideoutgacha.com/games/silver-palace/game-modes` | 2026-12-31 열람 | 사고 실험 등 게임 모드 목록 — 참고 |
| 9 | `https://www.silverpalacemeta.com/guides/endgame` | 2026-12-31 열람 | 엔드게임 3모드(호텔 주간·사고 실험·Civic Commissions) — 참고 |
| 10 | `https://game8.co/games/Silver-Palace/archives/649906` | Last updated **December 19, 2026** | 일일 스텝표·호텔 1회 80 스텝·활력 리필·04:00 초기화 — **일치** (라벨 12-15→12-19) |
| 11 | `https://www.prydwen.gg/silver-palace/guides/game-modes-guide` | Last updated 08/December/2026 | 호텔 로그라이트·메인 1인·60 또는 120 활력 — **일치** |
| 12 | `https://silverpalacewikivietnam.com/en/guides/game-modes` | Updated 12/14/2026 | 호텔 무료 입장·체크인만 활력 · 주간 메리트 월요일 04:00 · 사건 회고 주 3회 60 · Thought Experiment 5번 방부터 2팀 — **일치** |
| 13 | `https://www.silverpalacemeta.com/guides/combat-mechanics` (**신규 소스**) | checked in game on **December 30, 2026** | 일곱 속성 공통 저항(0%·10%·13.6%) · Weakened = 힐베르트 호텔 전용(16초) — 속성 저항 정정 근거 |

### 5.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 사건 회고 보스 나열 | "삶과 죽음(정화 40% 내성)" · "신데렐라(연소 40% 내성)" | 1.0 인게임 확인: 모든 적이 일곱 속성에 같은 저항 | 항목 3언어 교체 |
| 사건 회고 대응 | "딜러 속성이 40% 내성과 겹치면 딜이 60%만… 정화 딜러로 「영원과 찰나」를 가는 식의 조합은 피하고" | 속성 저항 차등 없음 | 항목 3언어 교체(같은 60 활력이면 재료 기준으로 보스 선택) |
| 두 팀 표 | "40% 내성에 맞춰 딜러 속성만 바꾸면 됨" | 속성 저항 동일 — 역할 4자리만 | 칸 3언어 교체 |
| 두 팀 목록 | "사고 실험에서는 내성 싸움이 사라집니다. 적이 모든 속성에 10%만 저항하므로…" · "게이트·사건 회고·호텔 보스의 40% 내성을 두 팀으로 나눠 받으면 대응 폭이 두 배" | 1.0 인게임 확인: 모든 적 일곱 속성 동일 저항(야외 0%·상시 구간/훈련 10%·임플리먼트 보스 13.6%) | 항목 2건 3언어 교체 |
| 실수 표 | "사고 실험에서 내성 보고 팀 나누기 / 그 모드 적은 전 속성 10%라…" | 1.0은 일곱 속성 저항이 같음 | 행 3언어 교체 |
| 확인 못한 것 | "호텔 등장 보스의 40% 내성 — 호텔 방 적 정보는 확인하지 못했습니다" | 1.0 인게임 확인 동일 저항 | 항목 3언어 교체 |
| 출처 | 13곳 · 라벨 날짜 12-15·12-14·12-12·12-02 | — | 14곳(신규 Silver Palace Meta 전투 메커니즘) · 라벨 7건 날짜 교정 + 번역 추가 |

- 확인된 일치 항목(3갈래 16난이도 · 3,000 주간 메리트와 V·VI 1,500 · 1회차 보상표 · 에피파니 7권 목록과 선택 시작 난이도 · 체크인 60 활력·레벨 30부터 · 호텔 메인 1+사이드 3 · 사건 회고 난이도별 적 레벨/오운스/명성/추가 드롭 · Möbius Strip 2027-01-25)은 수정 없음.

---

## 6. 부수 정합(같은 PR 포함)

- `data/games/ananta/home.json`·`game_meta.json`: 크로스플레이·지원 언어 확인값 3언어 + facts 2건(verified_at 2026-12-30) + 개요 섹션 제목 "출시 전 확인 상태".
- `docs/228a-guide-lastmod-priority.md`: 245-A 갱신 노트 · 분포(0·4·3·21편) · 12-30 21편 상세 · 출처 합계 254곳 · 28행 우선순위표·상세 순서 재정렬(12-16 4편 = 1~4순위 · 12-24 3편 = 5~7순위 · 12-30 21편 = 8~28순위 · 245-A 4편 = 14·16·17·21순위).
- `docs/229a-guide-freshness-and-ops-sql.md`: 245-A 갱신 노트 · TOP 10 표 재계산(1~4위 12-16 · 5~7위 12-24 · 8~10위 12-30) · 분포 토큰 · 12-30 21편 순위 목록.
- `data/source-labels.json`: 바뀐 라벨 20건의 en·zh-Hant 번역 추가(기존 라벨 키는 다른 가이드가 쓰므로 유지). 가이드 28편의 모든 `sources[].label` 에 en·zh-Hant 번역이 있는지 확인(누락 0).
- `tests/229a` · `tests/237a` · `tests/242a` · `tests/243a` · `tests/244a`: 분포·순위 단언을 245-A 현행(0·4·3·21편, 출처 254곳, 245-A 4편 순위)으로 최소 정합.
- `tests/086c`: 아난타 개요 그리드 `kind` 허용에 `ok` 추가(행 7개·항목 라벨 계약은 그대로).
- `tests/121a`: ananta 데이터 URL 참조 수 57→59(facts 2건 추가, 고유 21 그대로).
- `tests/245a`: 이번 차수 회귀 테스트 신규.
- 금지 파일 무수정: `site/static/js/nexa-shared-data.js` sha256 `eb063335…` 불변 · `scripts/build.py`·`scripts/audit_seo_schema_rich.py`·`data/tool-pages.json`·`docs/099a*`·`docs/100a*`·`tests/122b/**`·`tests/202b/**`·`docs/237a-*`·`docs/113a-*`·졸업 5대 게임 허브·`codes`·`feed`·`my`·`starrail`·`sts2`·`dist/**`·`.github/workflows/**` 수정 0건.

## 7. 범위 밖 메모 — 남은 충돌 (다음 차수 후보)

- 12-16 잔여 4편(`silver-palace-thinking-experiment-guide` · `silver-palace-party-synergy-guide` · `silver-palace-reroll-tier-guide` · `silver-palace-weapons-implements-guide`)에 CBT2 40% 내성 서술이 남아 있다. 특히 `silver-palace-party-synergy-guide` 는 "파티 전체 피해 증가"·"약화 구간"·"보스별 40% 내성" 이 함께 남아 1.0 인게임 확인(처형 파티 버프 없음 · 약화는 힐베르트 호텔 전용 · 일곱 속성 동일 저항)과 가장 크게 어긋난다.
- `silver-palace-equipment-build-guide` 에는 "약화 구간에 네 명이 모두 기습기를 씁니다" 류의 약화 구간 서술이 남아 있다(처형 뒤 교대로 정합 필요).
- 위키·커뮤니티 출처(Silver Palace Wiki·Codex·GachaDex·SilverPalaceTools)는 여전히 CBT2 40% 내성표를 싣고 있어, 1.0 인게임 확인과 문장이 엇갈린다 — 245-A 에서 대조한 4편은 1.0 확인값을 기준으로 정정하고 CBT2 표는 "참고" 로 표시했다.

## 8. 검증과 재현

```bash
python3 scripts/build.py --clean && python3 scripts/check_build.py   # 오류 0 · 경고 0
python3 tests/verify_images.py
python3 tests/run_js_tests.py
python3 scripts/sync_maple_data.py --check
python3 scripts/audit_seo_schema_rich.py --json
python3 -m pytest tests/086c tests/113a tests/121a tests/135a tests/140a tests/229a tests/237a tests/241a tests/242a tests/243a tests/244a tests/245a -q
```

- 결과: `check_build` 오류 0/경고 0 · `verify_images` 0/0 · JS 테스트 통과 · `sync_maple --check` · `audit_seo_schema_rich --json` errors 0/warnings 0 · 지정 pytest 통과(최종 보고 참조).
