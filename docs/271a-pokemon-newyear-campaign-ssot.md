# 271-A — 포켓몬 챔피언스 「New Year's Campaign 2027! Mega Evolve Ampharos!」 캘린더 SSOT 등록 (2027-01-02 KST)

> 작업: 270-A 감사(docs/270a-freshness-audit-2027-01-02.md §1-2 (a))에서 발견한 **신규 공식 캠페인**을
> `site/extra/calendar/index.html` `EVENTS`(SSOT)에 `k-ny2027` 로 등록 · 공식 출처 재확인 시각 **2027-01-02 15:35 KST**
> 기준 브랜치 `origin/source` = `2432558898fc2febce08f0c0e534d7798ea1b908` (PR #451 병합본)
> `site/static/js/nexa-shared-data.js` sha256 `f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1` (무수정)

## 0. 결론 요약

| # | 지시 | 결과 |
| --- | --- | --- |
| 1 | 「New Year's Campaign 2027! Mega Evolve Ampharos!」 `k-ny2027` 등록 | **등록 완료** — 기간 2027-01-01 11:00 ~ 2027-01-14 10:59 KST(EN 기준) · 보상 앰파르·앰파르나이트·2,027 VP · §1·§2 |
| 2 | `k-bp`·`p-banner` 최신성 확인 | **변동 없음 → 무수정 유지** — §3 |
| 3 | 생성 산출물 커밋 규칙 확인·반영 | `calendar-ssot.js` 없음. 커밋 대상은 `data/generated/calendar-events.json` · `/feed/`·`/my/` 마커 블록 → `sync_calendar_ssot.py --write` 로 반영(드리프트 0). 다일 일정 레일 표시 보정 1건 → §4 |

## 1. 공식 출처 직접 재확인 (2027-01-02 15:35 KST)

| 출처 | URL | 이 사이트가 보인 것 |
| --- | --- | --- |
| 공식 공지 EN (897) | https://champions-news.pokemon-home.com/en/page/897.html | 제목 **New Year's Campaign 2027! Mega Evolve Ampharos!** · Campaign Period **Friday, January 1, 2027, at 02:00 UTC to Thursday, January 14, 2027, at 01:59 UTC** · Rewards **Pokémon: Ampharos · Mega Stone: Ampharosite · Other: 2,027 VP** · 캠페인 기간 중 플레이하면 게임 내 **mailbox** 로 수령 · Switch·모바일 모두 수령 가능 · 보유 아이템과 중복 시 VP 전환 가능 · Mystery Gifts 등으로 받은 포켓몬은 Pokémon HOME 예치 불가 |
| 공식 공지 JA (897) | https://champions-news.pokemon-home.com/ja/page/897.html | **ニューイヤーキャンペーン2027！デンリュウをメガシンカさせよう！** · キャンペーン期間 **2027年1月1日（金）11:00 ～ 2027年1月14日（木）23:59** · デンリュウ · デンリュウナイト · 2027 VP |
| 공식 소식 목록·공지 KO (897) | https://champions-news.pokemon-home.com/ko/page/897.html · https://champions-news.pokemon-home.com/ko/list | `ko/page/897.html` 은 한국어 **소식 목록으로 되돌아감**(개별 공지 없음). 한국어 목록 10건 최신은 「점검 종료 알림」(908) · 「비기너즈 팩」(888) 등 그대로 — **한국어 공지 미게시** |

### 1-1. 언어판별 종료 시각 차이 (정직 기재)

| 언어판 | 기간 표기 | KST 환산 | 비고 |
| --- | --- | --- | --- |
| EN | 2027-01-01 02:00 UTC ~ 2027-01-14 01:59 UTC | 01-01 11:00 ~ **01-14 10:59 KST** | 캘린더 `start`/`end` 값의 기준 |
| JA | 2027-01-01 11:00 ~ 2027-01-14 23:59 (JST=KST) | 01-01 11:00 ~ **01-14 23:59 KST** | EN과 **13시간 차이** |
| KO | (공지 없음) | — | **한국 종료 시각 미확정** |

→ `k-ny2027` `note` 에 EN·JA 원문 시각, 13시간 차이, 한국어 공지 미게시(ko/page/897 → 소식 목록), 한국 종료 시각 미확정, 보상 3종과 수령 조건을 그대로 적었다.

## 2. 등록 필드 — `k-ny2027` (`site/extra/calendar/index.html` `EVENTS`, `k-bp` 다음)

| 필드 | 값 |
| --- | --- |
| `id` | `k-ny2027` |
| `g` | `pokemon` |
| `t` | `event` |
| `short` | `뉴이어 캠페인 종료` |
| `title` | `포켓몬 챔피언스 New Year's Campaign 2027! Mega Evolve Ampharos! 캠페인 종료` |
| `start` | `2027-01-01T11:00` |
| `end` | `2027-01-14T10:59` |
| `note` | `캠페인 기간 중 플레이하면 게임 내 우편함으로 보상 수령 · EN 공지(897) 2027-01-01 02:00 UTC ~ 2027-01-14 01:59 UTC = 01-01 11:00 ~ 01-14 10:59 KST · JA 공지(897)는 2027-01-01 11:00 ~ 2027-01-14 23:59(JST)로 EN과 종료 시각이 다름 · 한국어 공지 미게시(ko/page/897 → 소식 목록)로 한국 종료 시각 미확정 · 보상 앰파르·앰파르나이트·2,027 VP(Switch·모바일 모두 수령 가능, 보유 아이템과 중복 시 VP 전환, 미스터리 기프트 포켓몬은 Pokémon HOME에 맡길 수 없음)` |
| `src` | `https://champions-news.pokemon-home.com/en/page/897.html` |
| `srcName` | `포켓몬 챔피언스 공식 — New Year's Campaign 2027 (EN)` |
| `checked` | `2027-01-02 15:35 KST` |

- 2027-01-02 기준 **진행 중**(시작 01-01 11:00 ≤ 지금 < 종료 01-14 10:59) → 캘린더 카드「진행 중 · 종료 D-12」, 1월 달력 01-01~01-14 모든 날에 표시.
- `EVENTS` 26건 → **27건**.

## 3. 기존 1월 1주차 임박 일정 최신성 확인 — 변경 없음(무수정)

| id | 일정 | 확인한 공식 출처 | 결과 |
| --- | --- | --- | --- |
| `k-bp` | 포켓몬 챔피언스 배틀패스 M-9 종료 (2027-01-06 10:59 KST) | https://champions-news.pokemon-home.com/en/page/885.html — Period 2026-12-02 02:00 UTC ~ **2027-01-06 01:59 UTC** | 변동 없음 · `note`·`checked` 그대로 |
| `p-banner` | 실버 팰리스 「개미의 복수」 신데렐라 픽업 종료 (2027-01-04 11:59 KST) | https://silverpalace.elementagames.com/ko-kr/newsDetail?id=258 — 서버 오픈 후 ~ **2027/1/4 11:59:59 (서버 시간)** | 변동 없음 · `note`·`checked` 그대로 |

## 4. 생성 산출물 · 빌드 규칙 반영

- `site/static/js/calendar-ssot.js` 는 없다. 265-A 이후 정본은 `site/extra/calendar/index.html` 의 `EVENTS` 이고, 커밋 대상 생성물은 `scripts/sync_calendar_ssot.py --write` 가 다시 쓰는 세 파일이다.
  1. `data/generated/calendar-events.json` — `count` 26 → **27**, `source_sha256` 갱신, `k-ny2027` 11필드 수록
  2. `site/extra/my/index.html` — `/* calendar-ssot:start key=my-events */` 블록 27건(+k-ny2027 1줄)
  3. `site/extra/feed/index.html` — `feed-rail` 5건(01-14 k-ny2027 추가) · `feed-noscript` 6건(k-ny2027 추가) · `ITEMS` checked 변경 0
- 빌드(`scripts/build.py --clean`)는 빌드일(KST) 기준으로 `/feed/`·`/my/` 마커 블록을 다시 그려 넣는다 → 산출물 드리프트 0.

### 4-1. `scripts/sync_calendar_ssot.py` 보정 (다일 일정 표시 — 271-A)

`k-ny2027` 은 265-A 이후 **처음 레일에 들어온 다일(기간) 일정**이다. 기존 생성기는 레일·noscript 에 `start` 날짜(01-01)와 `end` 시각(10:59)을 붙여 보여줘 **"01-01 … 10:59까지"** 로 읽혔다(이미 지난 날짜가 마감처럼 보임). 세 곳을 보정했고 **단일 시점 일정의 출력은 이전과 동일**하다.

| 위치 | 이전 | 이후 |
| --- | --- | --- |
| `upcoming_events` 정렬 | `start` 순 | **마감(`_until` = data-until) 순** — 기존 단일 시점 일정은 `_until`=`start` 라 순서 동일 |
| `rail_items` 날짜 | `start` 날짜 | **마감일**(`end` 또는 `start`) — `data-until` 날짜와 항상 일치 |
| `noscript_items` | `01-01 … (11:00 KST)` | 다일 일정은 **`01-01~01-14 … (10:59 KST까지)`** 기간 표기 |

2027-01-02 빌드 레일(마감 순): `p-banner`(01-04 11:59) · `k-bp`(01-06 10:59) · `t-next`(01-06) · `l-next`(01-07) · **`k-ny2027`(01-14 10:59)** — 5건. noscript 6건(위 5 + `a-release` 01-15).

## 5. 함께 맞춘 것

- `data/i18n.json` `hub.calendar.card` — 홈 허브 카드 문구 `일정 26건` → **`일정 27건`**(en 27 events · zh-Hant 27 項行程)
- `tests/265a` — EVENTS 27건 · 레일 5건(01-05 → 4건 · 01-08 → 2건) · 마감일 01-14 마지막 줄 확인
- `tests/262a` — EVENTS 27건 · 262-A 재점검 문서 23행 검사에서 `k-ny2027` 은 범위 밖(262-A 이후 등록)
- `tests/104a` — 허브 카드 `일정 27건`·EVENTS 27건
- `tests/085b/test_calendar_085b.py` — pytest 수집 시 모듈 레벨 `SystemExit` 로 INTERNALERROR 가 나던 것을 064f·265-A 방식(`__main__` 가드 + 서브프로세스 pytest 진입점)으로 고침. 스크립트 실행 출력·종료 코드 동일
- `tests/271a/test_271a_pokemon_calendar.py` 신설 — 등록 필드 · note 정직성 · SSOT 드리프트 0 · 레일 마감 순/마감일 표시 · dist 노출 · nexa-shared-data.js sha256 불변 · node JS 파싱 · 이 문서 커버리지

## 6. 금지 영역

`source` 병합 · direct push · `gh pr ready` · 실배포 없음(Draft PR 까지). `dist/**` 커밋 0(검증 후 원복). 열린 Draft PR #453~#457 파일과 동결 파일(`nexa-shared-data.js`·`nexa-chrome.css`·`pages.json`·`.github/workflows/**`) 무수정.
