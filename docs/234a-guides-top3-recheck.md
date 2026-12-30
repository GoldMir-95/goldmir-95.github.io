# 234-A — 가이드 TOP 3 실출처 재확인 (228-A 우선순위 1~3순위)

> 234-A · 2026-12-30 KST · Draft PR 전용 (병합·배포 없음)
> 기준: `origin/source` `5814fa22ef053854131e53d22a4a6dfc7ae2557f` · `docs/228a-guide-lastmod-priority.md` §4 우선순위 1~3순위
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처·항목은 날짜를 올리지 않고 "미확인"으로 남긴다.

## 1. 결과 요약

| 순위(228-A 기준) | slug | 공식 출처 확인 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `silver-palace-equipment-build-guide` | 공식 사이트(`silverpalace.elementagames.com/ko-kr/`)·공식 공지 목록만 확인 가능(본문 수치는 비공식 트래커·인게임 정리) | **미확인 — 날짜 미갱신** | 0건 |
| 2 | `gta-6-release-map-characters-guide` | 록스타·테이크투·플레이스테이션·엑스박스 공식 페이지 7곳 확인 | **확인 + 본문 인물 이름 5건 정정** | 공식 출처 7곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** |
| 3 | `silver-palace-district-exploration-guide` | 공식 사이트만 확인 가능 · 수치 출처(tooltip.gg)는 **현재 값이 바뀜** | **미확인 — 날짜 미갱신 · 본문 수치 재점검 필요 기록** | 0건 |

→ `lastmod`(= `max(updated_at, sources[].verified_at)`)가 바뀐 가이드는 **1편**(`gta-6-release-map-characters-guide` 2026-12-15 → **2026-12-30**)뿐이다. 날짜만 올린 출처는 0곳이다.
→ 228-A 우선순위표·229-A TOP 10 표에서 이 가이드는 28순위로 내려갔다(229-A 문서 분포: 12-15 13편 · 12-16 11편 · 12-24 3편 · 12-30 1편).

---

## 2. 1순위 `silver-palace-equipment-build-guide` — 실버 팰리스 장비 세팅

- **열어 본 공식 출처**
  - `https://silverpalace.elementagames.com/ko-kr/` (2026-12-30 열람) — 타이틀·출시 문구 "〈실버 팰리스〉 - 2026년 12월 14일 글로벌 정식 출시"만 정적 HTML로 노출. 본문(임플리먼트·모티브·에피파니 수치)은 JS 앱 영역이라 이 fetch 로는 확인 불가.
  - `https://silverpalace.elementagames.com/ko-kr/news` (2026-12-30 열람) — 최신 공지: 2026-12-29 규정 위반 계정 제재 공지 · 2026-12-24 「수정사항 및 최적화 안내」 · 2026-12-19 「스튜디오 편지」.
  - `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390` (2026-12-24 「수정사항 및 최적화 안내」, 웹 검색 인덱스로 전문 확인) — 12-14 ~ 12-24 업데이트 내역. 장비(임플리먼트·에피파니·모티브·촉매) 드롭·수치·비용 변경은 없고, UI 최적화(「리액터」 화면 장착 촉매제 표시 개선, 「동기」 일러스트 표시 수정)와 버그 수정만 있다. 12-19 「기간 한정 공연/독백 다음 확정 획득 주기 카운트 90/70회 변경」 수정 항목은 뽑기 천장 동작 관련 수정으로 기록됐다(본문의 "5성 80회·4성 10회" 확정 수치는 모티브 '독백' 기준이라 직접 충돌하지 않음 — 다만 공식 문구로 재확인한 값은 아님).
- **판정**
  - 가이드의 핵심 수치(임플리먼트 등급·레벨·강화 비용, 세트 16종, 게이트 활력 30, 잉크 비용 등)는 **공식 출처에 정적 텍스트로 없어 확인 불가**. 출처 목록의 나머지 11곳(Prydwen·Game8·Tooltip.gg·커뮤니티 사이트)은 비공식이라 이번 "공식 출처 재확인" 대상이 아니다.
  - 공식 공지로 **반박되는 내용은 발견되지 않았다**(12-15~12-24 패치 공지에 장비 수치 변경 없음).
  - 따라서 `sources[].verified_at`(12-15)·`updated_at`(12-15) **그대로 유지**. 날짜만 올리지 않는다.
- **다음 단계 제안**: 234-A 이후 차수에서 Prydwen·Game8 1.0 페이지를 실제 열어 수치 대조(비공식 출처 재확인)하거나, 인게임 확인이 가능한 사용자 검증이 필요하다.

## 3. 2순위 `gta-6-release-map-characters-guide` — GTA 6 출시일·지도·주인공 (갱신)

### 3.1 실제로 열어 확인한 공식 출처 (7곳 → `verified_at` 2026-12-30)

| # | 출처 | 확인한 사실 |
|---|---|---|
| 1 | `https://www.rockstargames.com/VI` | Out Now 표시 · PlayStation 5 / Xbox Series X\|S · Leonida·Vice City·Jason & Lucia 소개 · Ultimate Edition·Vintage Vice City Pack·GTA+(콘솔 멤버 혜택) 표기 |
| 2 | `https://www.rockstargames.com/VI/out-now` | "November 19, 2026" · "now available worldwide for PlayStation 5 and XBOX Series X\|S" · ESRB 성인 등급 문구 |
| 3 | `https://www.take2games.com/ir/news/grand-theft-auto-vi-now-available` | 2026-11-19 출시 보도자료 · PS5·Xbox Series X\|S · 최고 평점 게임 소개 · 사운드트랙 34곡 · ESRB M · 판매 채널(PS Store·Microsoft Store·Rockstar Games Store·소매점) |
| 4 | `https://www.take2games.com/ir/news/rockstar-games-announces-pre-orders-grand-theft-auto-vi` | 예약 판매 2026-06-25 00:00 현지 시각 · 스탠더드 $79.99 · 얼티밋 $99.99 · 2026-11-20 이전 구매 시 Vintage Vice City Pack 포함 · 디지털 사전 다운로드 2026-11-12 · 출시 2026-11-19 · 싱글 플레이 |
| 5 | `https://www.playstation.com/en-us/games/grand-theft-auto-vi/` | PS5·PS5 Pro Enhanced · PS4 플레이 불가 · Ultimate Edition $99.99 · 사전 다운로드 2026-11-10 · PS5 최소 212GB · 얼티밋 전용 상점(Rideout Customs·Sara's Unisex Salon·Stock 305·Electric Fang Tattoo·One-Eyed Willie's) · Vintage Vice City Pack('55 Vapid Stanier 등) |
| 6 | `https://www.xbox.com/en-US/games/grand-theft-auto-vi` | Xbox Series X\|S 기본 설치·실행 · Xbox One은 Xbox Cloud Gaming 전용(게임 구매 필요) · Game Pass 미포함 · 출시일 November 19, 2026 |
| 7 | `https://www.rockstargames.com/VI/vice-city` | 공식 인물 소개: Jason Duval · Lucia Caminos · Cal Hampton · Boobie Ike · Dre'Quan Priest · Real Dimez(Bae-Luxe와 Roxy) · Raul Bautista · Brian Heder |

- 미확인으로 남긴 출처 2곳(날짜 미갱신, 2026-12-15 유지): 영문 위키백과 · 코타쿠 보도(익명 소식통). 둘 다 비공식·보도 출처이며 이번엔 열지 않았다.

### 3.2 본문 정정 (공식 인물 페이지와 불일치 5건 — 3언어 모두)

| 항목 | 이전 표기(가이드) | 공식 페이지(2026-12-30) | 조치 |
|---|---|---|---|
| 칼 햄프턴 | `Karl Hampton` | **Cal Hampton** (제이슨의 친구, 브라이언의 동료 · 해안경비대 통신 엿듣기) | 영문·국문 표기 정정 |
| 부비 아익 | `Boobie Aik` | **Boobie Ike** (부동산·스트립 클럽·녹음실) | 이름 정정 |
| 드레콴 프리스트 | `Drequan Priest` · "제이슨의 어릴 적 친구, Only Lo Records 수장" | **Dre'Quan Priest** · 부비와 함께 **Only Raw Records** 운영, Real Dimez 계약 (공식 페이지에 "제이슨의 어릴 적 친구" 서술 없음) | 이름·소속 정정, 근거 없는 "어릴 적 친구" 삭제 |
| 리얼 다임즈 | `Real Dimes (Bay Lux and Roxy)` · Only Lo Records | **Real Dimez (Bae-Luxe and Roxy)** · Only Raw Records · 고등학교 때부터 친구 | 이름·소속 정정 |
| 브라이언 헤더 | `Brian Heather` · "제이슨이 그의 집에 얹혀 삽니다" | **Brian Heder** · 아내 로리와 보트 야드에서 밀수품 취급, 제이슨이 그 밑에서 일함 | 이름·서술 정정(공식 페이지 기준) |

- 그 밖의 확인된 사실(출시일 2026-11-19 · PS5/Xbox Series X\|S · PS4 불가 · Xbox One 클라우드 전용 · Game Pass 미포함 · 스탠더드 $79.99/얼티밋 $99.99 · 사전 다운로드(PS 11-10, Take-Two 보도자료 11-12) · PS5 212GB · 34곡 사운드트랙 · ESRB M · PC 버전 발표 없음)은 본문과 **일치**해 수정 없음.
- 갱신: 위 7개 출처 `verified_at` → `2026-12-30`, `updated_at` → `2026-12-30`. → lastmod **2026-12-30** (sitemap 3언어 URL `lastmod`·JSON-LD `dateModified`·화면 수정일이 같은 값으로 빌드됨).

## 4. 3순위 `silver-palace-district-exploration-guide` — 실버 팰리스 실버니아 탐험

- **열어 본 공식 출처**: 1순위와 동일(`silverpalace.elementagames.com/ko-kr/`·`/news`·12-24 수정사항 공지). 공식 사이트에는 구역별 결정·상자·퍼즐 수치가 정적 텍스트로 없다. 공식 패치 공지에도 12-14~12-24 사이 지역·상자·퍼즐 지점 수 변경 공지는 없다.
- **수치 원출처(tooltip.gg, 비공식 지도 사이트)는 2026-12-30 현재 값이 달라져 있다** — `https://tooltip.gg/silver-palace/map/districts/` (2026-12-30 열람):

| 항목 | 가이드 본문(12-14 확인 기준) | tooltip.gg 2026-12-30 |
|---|---:|---:|
| 전체 지점 수 | 1,044 | 1,037 |
| 전체 리액터 결정 | 7,045 (구역 6,545 + 유실물 500) | 7,145 |
| 센트럴 토로이드 | 600 | 630 |
| 노스 처치 쿼터 | 545 | 575 |
| 펠릭스 | 560 | 550 |
| 브리지헤드 | 505 | 495 |
| 사우스 처치 쿼터 | 480 | 510 |
| 센티널 | 355 | 385 |
| 메도우 상자 | 38 | 37 |
| 코그니토 핀 | 35 (하수도 15) | 35 (하수도 15) — 일치 |
| 우편함·축제 상자 | 64·30 | 64·30 — 일치 |

- **판정**: 공식 출처로는 수치를 확인할 수 없고, 수치 출처(비공식)는 **값이 바뀌었다**. 228-A 절차상 "바뀐 것이 있으면 본문을 먼저 고친 뒤 갱신"해야 하는데 이번 작업은 테스트·문서 정합과 공식 출처 재확인까지가 범위여서 **본문 수치 수정·날짜 갱신은 하지 않았다**(`verified_at` 12-15 · `updated_at` 12-15 유지).
- **다음 단계 제안(우선순위 높음)**: 지도 사이트 수치가 바뀐 만큼 이 가이드(및 같은 수치를 쓰는 `silver-palace-district-*` 관련 데이터·허브 표)는 별도 차수에서 tooltip.gg 최신값으로 재집계해야 한다. `data/`·허브 표·가이드 표가 서로 물려 있어 단독 수정은 회귀 위험이 크다.

---

## 5. 부수 정합(이번 PR에 포함)

- `docs/228a-guide-lastmod-priority.md`: 28행 우선순위표·상세 재확인 순서에서 `gta-6-release-map-characters-guide`를 2순위 → 28순위(2026-12-30)로 이동 · 분포 문구 갱신(12-15 13편 · 12-16 11편 · 12-24 3편 · 12-30 1편).
- `docs/229a-guide-freshness-and-ops-sql.md`: TOP 10 표 재계산(10위 `ananta-preregistration-guide` 진입) · 분포 토큰 갱신.
- `tests/229a`: 분포 토큰 기대값을 새 분포(13·11·3·1편)로 정합.

## 6. 재현 방법

```
python3 scripts/build.py --clean && python3 -m pytest tests/229a -q
python3 scripts/check_build.py
```
