# 243-A — 잔여 12-15 가이드 마지막 4편 실출처 대조 (228-A §4 기준) + PR #414 검수·병합

> 243-A · 2026-12-30 UTC 기록 (실제 열람 2026-12-31 03:29~03:40 KST = 2026-12-30 18:29~18:40 UTC) · 기준 `origin/source` `db9a197fdea7bf1b6e10801555065e54974cb7ed` (PR #414 병합 후)
> **날짜 기준**: 실제 열람은 2026-12-31 03:29~03:40 KST(= 2026-12-30 18:29~18:40 UTC)지만, `scripts/build.py` 의 `build_date` 가 UTC 날짜(`datetime.now(timezone.utc)`)이고 `_real_lastmod = min(max(날짜), build_date)` · 066-G(dateModified ↔ sitemap lastmod 일치) 게이트 때문에 UTC 기준일 **2026-12-30** 을 `verified_at`·`updated_at` 으로 채택했다(날짜 날조 0).
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처는 날짜를 올리지 않는다.
> 대상: 243-A 전 228-A 우선순위 1~4순위(모두 lastmod 2026-12-15) — `ananta-characters-explained` · `ananta-preregistration-guide` · `silver-palace-team-attributes-stamina` · `ananta-combat-damage-basics`.

## 1. 결과 요약

| 순위(243-A 전) | slug | 다시 연 출처 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `ananta-characters-explained` | anantagame.com(브라우저 렌더) · PR TIMES 2026-08-26 · Gamers Together 2026-11-09 · Wikipedia | **확인 · 정정 0건**(공식 6명 프로필·표 내용 일치) | 4곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (25순위) |
| 2 | `ananta-preregistration-guide` | **anantagame.com 공식 카운터(브라우저 렌더 34,313,089명 · 마일스톤 타임라인)** · PR TIMES 2026-08-26 · **Steam 상점 페이지(appdetails API 16개 언어·Cross-Platform Multiplayer)** · NetEase Q3 2026 실적 · PocketGamer.biz | **정정 7건**(카운터 26,450,491→34,313,089 · 마일스톤 보상 '미공개'→공개 6단계 · 3,000만 달성 · Steam 언어·크로스플레이 반영 · 사양 TBD · `evergamer.com` 미러 안내 추가) | 5곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (24순위) |
| 3 | `silver-palace-team-attributes-stamina` | 공식 사이트(ko-kr · 브라우저 렌더) · 공식 정식 출시 FAQ(246) · 공식 뉴스 목록 · ZDNet 코리아 2026-12-14 | **확인 · 정정 0건**(12-24 수정사항·12-19 서한과도 충돌 없음) | 4곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (26순위) |
| 4 | `ananta-combat-damage-basics` | anantagame.com 공식 사이트 · NEXA 계산기(`goldmir-95.github.io/ko/ananta/tools/calculator/`) | **확인 · 정정 0건**(샘플 모드·방어 상수 K 1000·가상 프리셋 유지) | 2곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (27순위) |

→ **2026-12-15 lastmod 잔여 0편**(243-A 로 4편 모두 12-30). 분포: **2026-12-15 0편 · 2026-12-16 11편 · 2026-12-24 3편 · 2026-12-30 14편**.
→ 새 TOP 10 은 12-16 11편 중 1~10순위, 12-30 14편은 15~28순위(243-A 4편 = 24~26순위, 27~28순위는 `ananta-combat-damage-basics`·`ananta-nova-city-map-guide`).
→ 출처 합계 248→**249곳**(`ananta-preregistration-guide` 4→5곳 · `ananta.evergamer.com` 제거, `anantagame.com`·Steam 추가).

---

## 2. 1순위 `ananta-characters-explained` — 아난타 캐릭터 정리

### 2.1 실제로 열어 확인한 출처

| # | 출처 | 확인한 사실 |
|---|---|---|
| 1 | `https://www.anantagame.com/` (공식 사이트 · 브라우저 렌더 2026-12-31 03:31 KST) | Characters 6명 = Captain · Shi Ye · Taffy · Richie · Yinglong · Seymour(문구 "Lingyun's 21st Director, Wei Yinglong" · RV·mask의 Seymour · founding member of the Yeet Squad Taffy · NCCA의 Richie · A.C.D. Captain) — 표와 **일치**. 플랫폼 목록 6종(PlayStation 5·Steam·Google Play Games·Google Play·App Store·NetEase Games). 지역 카드 5곳(Weilan Lake·Mingpu District·Downtown·Longqi Village·Veluxity Zone) |
| 2 | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` (2026-08-26) | 2027-01-15 세계 동시 출시 · 110개국 1,700만 · 두 번째 도시 重霄 최초 공개 · 직업별 플레이어블 교체(巡察官·天才ハッカー·配達員·コンテンツクリエイター) — **일치** |
| 3 | `https://gamerstogether.cz/en/ananta-characters/` (2026-11-09) | 공식 6명 = Captain·Shi Ye·Taffy·Richie·Yinglong·Seymour · no gacha/"every playable character unlocks through play" · Alan·Bansy·Dila·Mechanika(Meg)·Ringo는 사이트에서 내려간 이름(보도·트레일러 출처) · Aileen·MIMIKO·Lykaia는 공식 뉴스·트레일러 — **일치** |
| 4 | `https://en.wikipedia.org/wiki/ANANTA` | 플랫폼 Android·iOS·PlayStation 5·Windows · 출시 January 15, 2027 · A.C.D.(Anti-Chaos Directorate) · Captain의 남/여 전환(24시간 쿨다운) — **일치** |

- 정정 0건. 표의 6명 프로필·소속·역할, 보도 8명, 세력 5곳(A.C.D.·NCCA·Lingyun·Yeet Squad·DPA), FAQ(가챠 없음=보도 기준) 모두 오늘 열람한 출처와 충돌 없음.
- 공식 홈은 텍스트 렌더에서 지역 카드의 NPC 2명(빅터=Downtown, 티에샨=Longqi Village) 이름을 싣지 않아 오늘 텍스트 재확인은 불가(기존 12-15 근거 유지). 팬 위키 2곳(ananta.cafe/wiki/characters·anantarian.com/database/characters)이 같은 공식 지역 카드 등장을 교차 확인해 본문 서술은 그대로 둔다.
- 경미 메모: 시예를 "어린 시절 친구"로 쓴 표현은 공식 영문 문구 `this old friend of yours`(오랜 친구)보다 좁다. 공식 근거가 "childhood"라고 말하지 않으므로 차기 편집 때 `오랜 친구`로 완화 권장(이번 차수 수정 보류 — 근거 부족).
- 날짜: 출처 4곳 모두 2026-12-30 갱신 · `updated_at` 2026-12-30.

---

## 3. 2순위 `ananta-preregistration-guide` — 아난타 사전예약 현황

### 3.1 실제로 열어 확인한 출처

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://www.anantagame.com/` (공식 사이트 · 브라우저 렌더 2026-12-31 03:31~03:34 KST) | 2026-12-31 03:31 KST DOM 실측 | **사전예약 카운터 34,313,089명**(reserve-number DOM `34,31` + `3,089`). **Pre-Registration Milestones 공개**: 15,000,000 → 10K Golvent · 20,000,000 → 10 Clothing Dye · 25,000,000 → 1 Profile Card · 30,000,000 → 100 Jillion Vouchers · 35,000,000 → Character Outfit(타임라인 `is-passed`, 15M~30M `active`·35M 미달) · 7,000,000 Social Media Followers → 1 Car Paint Selector(달성 표시 미렌더) |
| 2 | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` (2026-08-26) | 2026-08-26 | 1,700만·110개국 · 2027-01-15 세계 동시 출시 — **일치** |
| 3 | `https://store.steampowered.com/app/4814120/` + `api/appdetails?appids=4814120` | 2026-12-30 18:36 UTC 조회 | 지원 언어 **16종**(전체 음성: 영어·일본어·중국어 간체·한국어) · 기능 **Cross-Platform Multiplayer** · Free To Play · release_date `Jan 14, 2027`(미국 표시) — 신규 소스 |
| 4 | `https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd` (2026-11-19) | 2026-11-19 | "Ananta is scheduled for a global multiplatform launch on January 15, 2027" — **일치** |
| 5 | `https://www.pocketgamer.biz/ananta-sets-january-2027-launch-date-as-pre-registration-passes-17m/` | 2026-08-27 | 17M·110개국 · 2027-01-15 · mobile·PC·PS5 — **일치** |

- 참고(기존 소스 대체): `https://ananta.evergamer.com/` 는 2026-12-31 확인 시 `https://mgn.gg/ananta`(비공식 안내 사이트)로 301/리다이렉트된다. "공식 사전예약 카운터" 라벨을 단 소스로 더 이상 쓸 수 없어 **소스에서 제거**하고, 공식 카운터가 있는 `anantagame.com — 공식 사이트` 로 대체했다. 이 사실은 본문 `how-to-verify` 에도 안내를 추가했다.

### 3.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 사전예약 수치 | "2026년 11월 9일 04:28 UTC 기준 26,450,491명 … 그 이전 기록 2026-08-26 1,700만, 세 달 남짓 약 945만 명" | 공식 사이트 카운터 **34,313,089명**(2026-12-31 03:31 KST = 2026-12-30 18:31 UTC) · 이전 2026-08-26 1,700만(110개국) | 숫자·기준 시각 교체, "약 네 달 동안 1,700만 명 이상"으로 재계산 |
| 마일스톤 표 | 1,500만·2,000만·2,500만 달성/3,000만 미달 · 보상 전부 "미공개" | 공식 타임라인: 1,500만~3,000만 달성(파란 활성), 3,500만 미달 · 보상 10K Golvent / 10 Clothing Dye / 1 Profile Card / 100 Jillion Vouchers / Character Outfit + SNS 700만 1 Car Paint Selector | 6행 표로 교체(상태·보상 이름 3언어) |
| 마일스톤 해설·FAQ | "보상 내용은 아직 공개되지 않았습니다" | 공식 「Pre-Registration Milestones」에 단계별 보상 공개 | 해설·FAQ 1번을 공개 보상 목록으로 교체 |
| 플랫폼 | "PC(공식 클라이언트·Steam), PS5, iOS, Android" | 공식 사이트 플랫폼 6종(Google Play Games 포함) · Steam Cross-Platform Multiplayer 표시 · 크로스세이브 미발표 | 플랫폼 항목 갱신 |
| 지원 언어 | "한국어 음성·자막 지원 범위" 가 미확인 목록에 있음 | Steam 지원 언어 16종(전체 음성 한국어 포함) | 미확인 목록에서 제거, 지역 항목에 Steam 언어 표기 추가 |
| 사양 | "사양과 설치 용량이 공개되지 않았으니" | Steam 사양란 OS만, Processor·Graphics **TBD** | "OS만 있고 프로세서·그래픽 TBD" 병기 |
| 속도 계산 | 8-26 1,700만→11-09 2,645만, 75일 약 945만(하루 약 12만) | 8-26 1,700만→12-31 3,431만, 127일 약 1,731만(하루 약 13만 6천) | 재계산 |
| 사전예약 카운터 출처 | `ananta.evergamer.com` "공식 사전예약 카운터" | 공식 사이트 `anantagame.com` 카운터 + 리다이렉트 안내 | 소스 교체(4→5곳) · 안내 문단 추가 |
| 요약 | "2,645만 명이 넘는 … 마일스톤 보상이 왜 비어 있는지" | 3,431만 명 · 보상은 어느 단계까지 열렸는지 | 요약 3언어 교체 |

- 유지한 것: 사전예약은 무료·중복 계정 가능(공식 값이어도 실제 인원과 다름) · 전세계 동시 출시·중국 판호 보도 · 무료 플레이 · 봇/중복 계정 약관 주의.
- 미확인으로 남긴 것: 마일스톤 보상 지급 시점·방식, 출시 시각·사전 다운로드 일정, 크로스세이브, 최소·권장 사양(프로세서·그래픽 TBD)·설치 용량.
- 후속 메모(범위 밖): `data/games/ananta/home.json`·`game_meta.json`·`updates.json` 의 사전예약 표시는 아직 2026-11-09 값(26,450,491)이다. 이번 차수 대상(가이드 4편)이 아니어서 손대지 않았고, 본문에는 허브 표시가 11-09 값임을 명시했다. 허브 데이터 갱신은 별도 차수 후보.

---

## 4. 3순위 `silver-palace-team-attributes-stamina` — 실버 팰리스 속성·파티·활력 기초

### 4.1 실제로 열어 확인한 출처

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` (공식 사이트 · 브라우저 렌더) | 2026-12-31 03:35 KST 열람 | `/ko-kr/home` 리다이렉트 · 다운로드 버튼 6종(PC 다운로드·Google Play·Epic Store·App Store·PS5·Google Play Games) — 생존 확인 |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246` (공식 정식 출시 FAQ, 2026-12-11) | 2026-12-11 | 출시 2026-12-14 12:00 KST · PC/iOS/Android/PS5 · 서버 4개 · 요구 사양 · 로그인 5종 · 사전예약 보상 4종(4성 코델리아·재연의 탄환 ×20·만물 연구 확장편 ×10·온스 ×80,000) — 가이드와 **일치** |
| 3 | `https://silverpalace.elementagames.com/ko-kr/news` (공식 공지·뉴스 목록) | 2026-12-31 03:34 KST 열람 | 최신 2026-12-29 제재 공지 · 12-24 「수정사항 및 최적화 안내」 · 12-19 스튜디오 편지 · 12-16 안정제 특별 보급 — 목록 생존 확인 |
| 4 | `https://zdnet.co.kr/view/?no=20261214165215` | 2026-12-14 | 사전예약 3,500만 · Android·iOS·PC·PS5 동시 출시 · 언리얼 엔진 5 · 146회 이상 뽑기 재화 · 5성 신시아 2세+전용 5기 동기 카드 · 개막 출석 7일 판별 탄환 10개 — **일치** |

- 교차 확인(가이드 `sources[]` 밖): 12-24 「수정사항 및 최적화 안내」(390)의 "기간 한정 공연·기간 한정 독백의 다음 확정 획득 주기 카운트가 90회·70회로 변경되는 문제 수정"은 **버그 수정**이며 천장 규칙(한정 캐릭터 100회·한정 모티브 80회)을 바꾸지 않는다. 12-19 스튜디오 서한(376)도 "guaranteed at least one current limited 5-star character within 100 Revelations" 로 같은 값 — 가이드 표(초보자 50·상설 80·한정 캐릭터 100·한정 모티브 80)와 **충돌 없음**.
- 정정 0건. 날짜: 출처 4곳 모두 2026-12-30 · `updated_at` 2026-12-30.

---

## 5. 4순위 `ananta-combat-damage-basics` — 아난타 전투 수치 기초

### 5.1 실제로 열어 확인한 출처

| # | 출처 | 확인한 사실 |
|---|---|---|
| 1 | `https://www.anantagame.com/` (공식 사이트 · 브라우저 렌더) | 공식 사이트 어디에도 피해 공식·무기 수치가 없음(캐릭터 프로필·지역 카드·사전예약 마일스톤만) — "공식 피해 공식을 공개하지 않았다"는 전제 **일치** |
| 2 | `https://goldmir-95.github.io/ko/ananta/tools/calculator/` (HTTP 200 · 2026-12-31 03:36 KST 조회) | 페이지에 "샘플 모드"·가상 프리셋("샘플 돌격소총 A"·"샘플 기관단총 B"·"샘플 경기관총 F") · "방어 상수 K … 기본 1000" · TTK 차트 — 가이드 서술과 **일치**. 저장소 `data/games/ananta/weapons_sample.json` `sample_mode: true` |

- 정정 0건. 날짜: 출처 2곳 모두 2026-12-30 · `updated_at` 2026-12-30.

---

## 6. 부수 정합(같은 PR 포함)

- `docs/228a-guide-lastmod-priority.md`: 28행 우선순위표·상세 순서 재정렬(12-16 11편 = 1~11순위, 12-24 3편 = 12~14순위, 12-30 14편 = 15~28순위 · 243-A 4편 = 24~26순위), 분포(0·11·3·14편), 출처 합계 249곳, 243-A 갱신 노트.
- `docs/229a-guide-freshness-and-ops-sql.md`: TOP 10 표 재계산(전부 12-16) · 분포 토큰(0·11·3·14편) · 12-30 14편 · 243-A 노트.
- `tests/229a`: 분포 토큰(0·11·3·14편) 정합.
- `tests/237a`: `test_docs_228a_229a_recomputed` — TOP10 끝 slug(`silver-palace-reroll-tier-guide`)·분포 토큰·228a 1~11순위(12-16)·24~28순위 최소 정합.
- `tests/242a`: 242-A 자체 회귀 테스트의 분포·최하위 4편 단언을 243-A 현행 분포로 최소 정합(과거 242-A 정정 내용 단언은 그대로 유지).
- `tests/243a`: 이번 차수 정정·갱신 회귀 테스트 신규.
- `data/source-labels.json`: 새 라벨 없음(`anantagame.com — 공식 사이트`·`Steam — app 4814120`·`PR TIMES 2026-08-26 — 1,700만·110개국`·`NetEase Q3 2026 실적`·`PocketGamer.biz — 사전예약 1,700만 돌파 시점 보도` 모두 기존 번역 재사용).
- 금지 파일 무수정: `site/static/js/nexa-shared-data.js` sha256 `eb063335…` 불변 · `scripts/build.py`·`scripts/audit_seo_schema_rich.py`·`data/tool-pages.json`·`docs/099a*`·`docs/100a*`·`tests/122b/**`·`tests/202b/**`·`docs/237a-*`·`docs/113a-*`·졸업 5대 게임 허브·`codes`·`feed`·`my`·`starrail`·`sts2`·`dist/**`·`.github/workflows/**` 수정 0건.

## 7. Queue 1 — PR #414 독립 검수 · 병합

- `PR #414` (`feat/237b-delta-coupon-labels-tests`, Draft, base `142b09bf`) — 변경 12파일: 졸업 게임 허브 6편(`site/extra/arc-raiders|feed|genshin|maplestory|starrail|wuwa/index.html`) 쿠폰·표기 정합 + 테스트 6파일(`tests/094a`·`203a`·`205a`·`219a`·`next_b2`·`night-b`).
- **동결 규칙**: `site/static/js/nexa-shared-data.js` 변경 0건(파일 목록에 없음) — 위반 없음.
- 금지 경로(`dist/**`·`.github/workflows/**`·`scripts/build.py`·`docs/235b` 등) 변경 0건 · 충돌 없음(MERGEABLE/CLEAN).
- CI: Build and test ×2 · screenshots · Cloudflare Pages · Vercel · Vercel Preview Comments 모두 SUCCESS(초기 `screenshots` IN_PROGRESS → 완료 대기 후 확인).
- 로컬 트라이얼 머지(`origin/source` + `pr414`): 영향 pytest 35 passed(`tests/203a 205a 219a next_b2 night-b`) · `tests/094a/test_coupon_pages_094a.py` 80 passed(dist 미빌드 E1 1건은 산출물 필요라 정상).
- 판정: **병합 진행** — Draft 해제(`gh pr ready 414`) 후 `gh pr merge 414 --merge` → `origin/source` `db9a197fdea7bf1b6e10801555065e54974cb7ed`. 이 기준에서 `feat/243a-guides-last4-finish` 리베이스.
