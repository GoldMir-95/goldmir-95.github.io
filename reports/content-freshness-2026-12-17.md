# 콘텐츠 최신성 점검 기록 — 2026-12-17 09:20 KST (전체 페이지 점검)

점검 범위: 리딤 코드(`site/static/js/nexa-shared-data.js`), 게임 캘린더(`site/extra/calendar/index.html`),
업데이트 피드(`site/extra/feed/index.html`), 게임 메타(`data/apps.json`, `data/i18n.json`), 자동 수집(`scripts/fetch_updates.py`).
원칙: 확인한 것만 고친다. 확인하지 못한 값은 손대지 않고 "미확인"으로 남긴다.
**확인 시각 구분**: `2026-12-17 09:20 KST`는 **전체 페이지 점검 시각**(이번 점검을 시작한 시점)이다.
개별 데이터·항목의 **마지막 확인 시점**은 그 항목을 실제로 재확인한 날짜이며, 이번에 재확인하지 않은 항목은 직전 확인 시점
(`2026-12-16 10:00 KST`)을 그대로 둔다. 게임 메타(`data/games/*/game_meta.json`)의 `verified_at`(2026-12-03/12-15)과
가이드 25편의 `verified_at`(2026-12-15)은 이번 PR에서 변경하지 않았다.

## 1. 게임별 확인 결과 (개별 재확인 시점 기준)

| 게임 | 리딤 코드 | 일정·업데이트 | 이번에 재확인한 출처 (2026-12-17) |
|---|---|---|---|
| 원신 | 7.3 배포 코드 3종 신규 확인(TSARITSASCALLTOARMS·AMONGSNEZHNAYA·ULBBS93Q1I7R). TSARITSASCALLTOARMS는 공식 공지에 만료 표기(2027-01-15 23:59 UTC+8)가 있어 정확 시각으로 등록 | 7.3이 12-16 12:00에 열린 것 확인(공식 12-17 공지 "7.3이 오픈되었습니다"). 12-17 시작한 7.3 Discord Quest를 캘린더·피드에 추가 | genshin.hoyoverse.com/ko/news, /news/detail/167688, /news/detail/168399, HoYoLAB 47822476, GachaFeed(12-17 00:01 UTC 확인) |
| 스타레일 | 2026HYFXOXO·REDVELVETFR1 만료를 "12-17(날짜만)"에서 **12-18 00:59 KST**로 정정 — 공식 표기 "Valid until December 17, 2026, at 23:59 (UTC+8)" | 활성 12종이 추적기 목록과 일치(12-17 기준). 4.8 일정(12-23)은 이번에 재확인하지 않음 | HoYoLAB 47760658(12-11), GachaFeed ko/hsr/codes |
| 명조 | WUTHERINGGIFT 상시 코드 유지 — 12-17 추적기 3곳 모두 사용 가능 표기. 출처를 실제 표기 페이지로 교체 | **4.0 점검 시각 05:00~12:00(KST) 확인** — 한국어 공식 공지(12-15) 05:00~12:00(시간대 미표기) + 영문 공식 공지(12-14) "2026-12-22 04:00~11:00 (UTC+8)" → UTC+9 환산 05:00~12:00으로 일치. 기존 주석의 "06:00~13:00"은 시간대 환산 오류였음. 사전 다운로드 12-20 11:00 KST(영문 10:00 UTC+8) | game.naver.com/lounge/WutheringWaves/board/detail/8585476, wutheringwaves.kurogames.com/en/main/news/detail/5930, wuwabase, pickupcal, GachaFeed ko/wuwa/codes, Lawod, wudamage |
| 실버 팰리스 | SILVERPALACE1214 만료 12-22 00:59 KST 유지(공식·매체 일치). 추가 코드 6종은 매체 보도만 — 상태 그대로 | 12-14 출시·한정 공연 종료(2027-01-04)는 이번에 재확인하지 않음(기존 기록 유지) | silverpalace.elementagames.com/ko-kr/news(12-16까지 공지 확인), GamesRadar+(12-15 갱신), silverpalace.run(12-16) |
| 포켓몬 챔피언스 | 10M1NTRNR 2026-12-31 유지(활성 유일 코드) | 월간 챌린지 12-18 11:00~12-21 10:59(KST) 재확인. Global Challenge 2027 III(12-25~)는 미재확인 | pokebase.app/pokemon-champions/mystery-codes, news.pokemon-home.com 886, Serebii |
| 롤토체스 | — | 19.2는 12-15(PT)/12-16(KST) 적용. 공식 패치 노트(12-15 게시) 확인 — "공식 노트 미게시" 주석을 피드·캘린더 모두 정정. 연말까지 다음 패치 없음(19.3은 1월) | teamfighttactics.leagueoflegends.com 19.2 패치 노트, tftanalytics, Liquipedia, esports.gg |
| 메이플스토리 | — | 1.2.422 패치 **완료** 확인(공식 공지 제목 [패치완료]) — 피드 상태를 "예정"에서 "적용 완료"로 | maplestory.nexon.com/News/Notice/150629 |
| 아크 레이더스 / 슬더스2 / LoL | — | **이번 점검에서 재확인하지 않음** — 2026-12-16 10:00 KST 확인값 유지 | — |
| 무한대(ANANTA) | — | **재확인하지 않음** — 2027-01-15 출시 유지. `updates.json` 14건은 12-03 수집분 | 기존 기록 |
| GTA 6 / 팰월드 모바일 / DED.NET | — | **재확인하지 않음** — `game_meta.json` verified_at(2026-12-03/12-15) 변경 없음 | 내부 데이터 확인만 |

## 2. 확인 시각 복원·구분 (12-17 일괄 갱신분 전수 점검)

이전 PR에서 `2026-12-17 09:20 KST`로 바꾼 곳은 `nexa-shared-data.js`(VERIFIED_AT), `codes`·`calendar`·`feed` 페이지의
메타·헤더·푸터·근거 문구, `i18n.json`의 허브 카드 3개, `apps.json`의 updated 4개다. 아래와 같이 구분·수정했다.

1. **피드 카드별 확인 시각 (복원)**: 렌더러가 모든 카드에 일괄 `확인 2026-12-17 09:20 KST`를 찍고 있었다.
   항목에 `checked` 필드를 두고, 이번에 재확인한 7건(신규 Discord Quest·POYMANSXF877 만료·원신 7.3·메이플 1.2.422·TFT 19.2·SILVERPALACE1214 만료·명조 4.0)만
   `2026-12-17 09:20 KST`, 나머지 9건(아크 레이더스 2.10.0·실버 1.0 출시·TFT 19.1·슬더스2 v0.115.0·LoL 26.24·포켓몬 M-D·포켓몬 M-9·스타레일 4.8·무한대 출시)은
   직전 확인 시점 `2026-12-16 10:00 KST`로 복원했다. 페이지 상단·푸터는 "전체 페이지 점검 시각 2026-12-17 09:20"으로 표기한다.
2. **캘린더**: 일정별 확인 시각 필드는 원래 없으므로(UI 변경 필요 — 별도 과제) 페이지 문구를 "전체 페이지 점검 시각"과
   "개별 일정은 항목 메모·출처의 원문 게시일 기준, 미재확인 일정은 2026-12-16 10:00 기준 유지"로 구분했다.
   미재확인 항목: 실버 한정 공연 종료(2027-01-04), 아크 레이더스·슬더스2·LoL 다음 패치(현재 캘린더에 LoL·슬더스2 일정 없음), 포켓몬 Global Challenge 2027 III(12-25~), 무한대 2027-01-15, 스타레일 4.8(12-23).
3. **리딤 코드**: `VERIFIED_AT`은 전체 데이터셋 점검 시각으로만 쓰고, 개별 코드의 확인 시점은 각 코드 `note`의 날짜
   (예: AZHGG7H2ZQZS "11-25 확인", CDOF4X83H7X2 "11-04 확인")를 그대로 유지한다. 코드 센터 KPI 라벨을 "확인 시각"에서
   "전체 점검 시각"으로 바꿨다.
4. **MY NEXA**: 정적 문구 3곳과 JS 폴백에 남아 있던 `2026-12-16 10:00`을 `2026-12-17 09:20`(전체 페이지 점검 시각)로 정정하고,
   "개별 항목은 각 메모·카드의 확인 시점 유지"를 명시했다.
   MY 내부 일정 목록(`EVENTS`)의 오래된 값도 정정: 스타레일 코드 만료 12-17 → **12-18 00:59**, 명조 4.0 점검 제목·시작 시각 "06:00~13:00" → **05:00~12:00(KST) / 2026-12-22T05:00**, 원신 7.3 Discord Quest(12-17 01:00) 추가.
5. `data/games/*/game_meta.json`·`data/guides/*.json`의 `verified_at`은 변경분 없음(복원 대상 없음).

## 3. 리딤 코드 신뢰성 — 37개 상태 분류와 화면 집계

2026-12-17 09:40 KST 기준 `ACTIVE` 37개의 실제 상태:

| 상태 | 개수 | 코드 |
|---|---:|---|
| ① 공식 공지 확인 및 기한 내 | 20 | official & !verify (SILVERPALACE1214, PJ2KEBRAYSRM, TSARITSASCALLTOARMS, AMONGSNEZHNAYA, GENSHINGIFT, BDDXLL2RKD9S, GS73XOQOTQ, GS73XIABBB, ANASTASYA, QYJWFB784MFL, WUTHERINGGIFT, REDVELVETFR1, 7B4VU9SSYEVT, STARRAILGIFT, OMEGA, CREATIONNYMPH, FAREWELL, IFYOUAREREADINGTHIS, AEONAHA, 10M1NTRNR) |
| ② 이용자 사용 성공 제보 | 1 | JPOOH (아시아 서버 교환 사례·'동작 확인' 소개) |
| ③ 미검증 신규 제보 | 10 | SP1214, SP777, SP888, SILVERGIFT, ULBBS93Q1I7R, YSUQJBOHAYII, QYJW92K1DS3X, QYJW21ZVV5Z8, QYJWQVRI39BE, KHTQ9H12ZRJO |
| ④ 만료 확인 중 (`verify:true`) | 6 | AZHGG7H2ZQZS, CDOF4X83H7X2, 2026HYFXOXO, 5S6ZHRWTDNJB, 4TKSX77Y58QK, CTK5DRQVT48F |
| ⑤ 만료 확정 | 0 | (활성 목록 내 0건. 별도 `EXPIRED` 29건은 만료 확정으로 참고용 보관) |

- 홈 '오늘의 NEXA'의 "미사용 쿠폰"은 `scripts/build.py` `today_stats()`가 `ACTIVE` 전체(ends가 지나지 않은 코드 37개)를 `data-today-data.codes`로 심고,
  `today.js`가 `data.codes` 길이에서 사용 완료만 빼서 센다 → **37**. 상태(`s`)·`verify`를 보지 않으므로 ③ 10 + ④ 6 = 16개가 함께 포함된다.
- MY NEXA는 `nexa-shared-data.js`의 `summarize()`가 센 `unused`(37)를 쓰고 `kpi-codes`·`tab-n-codes`·`codes-count`에 `37 / 37`으로 표시한다.
  `summarize()`도 expired 여부만 보므로 ③·④ 16개가 포함된다. 코드 센터의 "미사용 37 / 37"도 같은 함수라 같은 값이다.
- 데이터만으로는 해결 불가: 홈 카운트는 `build.py`(`today_stats`)와 공통 JS `today.js`, MY/코드 센터는 `nexa-shared-data.js`의 `summarize()`
  로직을 바꿔야 한다(공통 JS·홈 UI 변경 금지 범위 → 별도 보고). 이번 PR에서는 데이터 쪽에 상태별 분류 주석과 화면 안내 문구
  ("활성 37개 중 공식 확인 20 · 성공 제보 1 · 미검증 10 · 만료 확인 중 6")만 추가했다.

### 011-B 후속 조치 — 2026-12-17 10:06 KST (`fix/content-freshness-20261217`, PR #6)
- `nexa-shared-data.js`에 5단계 상태 판정 `classifyCodeStatus(code, now)`와 `states`/`stateOrder` 메타를 추가하고, JPOOH를 `report:"success"`(사용 성공 제보)로 표시했다.
- `summarize(used, now)`에 기본 미사용 집계 `eligible`/`eligibleCount`(official_active만)·`eligibleTotal`·`userReportedSuccess`·`unverified`·`verifyingExpiry`·`excluded`·`notCounted`·`byStatus`를 추가했다(기존 `total`·`unused`·`official`·`reported`는 호환용 유지). `getEligibleCodes()`, `getCodesByStatus()` 추가.
- 코드 센터·MY 모두 기본 '미사용/안 쓴 코드' 수를 `eligible / eligibleTotal` = 20/20으로 표시하고, 상태별(사용 성공 제보 1 · 미검증 10 · 만료 확인 중 6 · 만료 0)을 별도 문구로 보여 준다. 코드 센터는 5단계 배지·상태 우선 정렬, MY는 공식 확인 코드만 기본 목록 + 기타 상태는 접기 목록.
- 홈 '오늘의 NEXA'는 `build.py`/`today.js` 변경 금지 범위라 그대로 37을 표시한다 → `BUGS.md` B-17을 "진행 중(데이터·판정 준비 완료, 후속 `today.js`/`build.py` 연동 대기)"으로 기록.
- 정적 문구의 "37개" 등 하드코딩과 "지금 바로 쓸 수 있는" 같은 단정 표현을 제거하고, 공식 확인 코드도 서버·계정·선착순·기간 등 조건에 따라 교환이 불가할 수 있다는 안내로 바꿨다.

## 4. 빌드 산출물 검증

- 기준 `1472421` 깨끗한 worktree 빌드: `find dist -type f` = **220개**, `du -sh dist` = 9.2M.
- PR #6 `d06c01e` 깨끗한 worktree 빌드: **220개**, 9.2M (8,510,804 bytes). 파일 추가·삭제 없음.
- `diff -rq`: 130개 파일 내용 다름(그중 114개는 build id 질의 문자열만 교체: `?v=005d2916fd` → `?v=6e0fa9857e`),
  `search-005d2916fd.json` → `search-6e0fa9857e.json` 1개 교체. 디렉터리별: ko 38 · en 38 · zh-hant 38 · 그 외 루트/허브 16.
- 이전 보고의 "dist 383파일"은 잘못된 집계다. `build.py` 완료 메시지도 "파일 220개, 에셋 78개"(78은 220 안에 포함된 정적 에셋)이며,
  실제 `dist/` 파일 수는 양쪽 모두 220개다. 임시·캐시·백업·테스트 파일은 dist에 없다.

## 5. 명조 4.0 점검 원문 대조

- 한국어 공식 공지(네이버 게임 라운지, 12-15 게시): "업데이트 점검 시간: 2026년 12월 22일 05:00 ~ 2026년 12월 22일 12:00" — 시간대 표기 없음.
  사전 다운로드 2026년 12월 20일 11:00.
- 영문 공식 공지(12-14 게시): "Maintenance Time: 2026-12-22 04:00 - 2026-12-22 11:00 (UTC+8)"; Pre-download 2026-12-20 10:00 (UTC+8).
  UTC+8 → UTC+9(한국)은 +1시간 → 05:00~12:00 KST, 사전 다운로드 11:00 KST. 한국어 공지와 일치.
- 일본어 공식 공지도 "2026年12月22日04:00 ~ 2026年12月22日11:00（UTC+8）". 매체·커뮤니티(픽업캘린더·wudamage·timesaver·GameRant)도 KST 05:00~12:00 / JST 05:00~12:00로 표기.
- 결론: 명조 4.0 점검은 **2026-12-22 05:00~12:00 KST**가 맞고, 기존 주석의 "06:00~13:00"이 오류였다. 캘린더·피드에 영문 공지 기준 환산 근거와 원문 링크를 함께 적었다.

## 6. 자동 갱신(`scripts/fetch_updates.py`) 점검 (요약)

- 마지막 실행: `reports/last_run.json` = 2026-12-03T08:16:39Z(17:16 KST, `no_change`). 현재 워크플로에는 수집 job 없음(deploy-pages뿐), 정각 자동화는 paused.
- 12-17 수동 `--dry-run --verbose`: 동작 정상. ananta에서 신규 2건 감지(공식 사이트 1 + Steam 뉴스에 실린 러시아 제3자 매체 전재 1).
- 함의: `updates.json`이 있는 게임은 ananta 하나뿐, `steam_news`는 제3자 전재를 걸러내지 못하며, 코드·일정은 수집 대상 밖.
- 상세 설계(업무 012)는 별도 보고 문서 참조.

## 7. 남긴 미확인 항목

- 원신 GENSHINGIFT(상시, 12-17 추적기 9종 목록엔 없음), 원신 제보 코드 5종(YSUQJBOHAYII·QYJW...), 실버 추가 코드 5종(JPOOH·SP1214·SP777·SP888·SILVERGIFT), SILVERPALACESPB(소스 상충) — 상태 유지.
- 재확인하지 않은 일정: 실버 한정 공연 종료(2027-01-04 11:59), 스타레일 4.8(12-23), 포켓몬 Global Challenge 2027 III(12-25~), 무한대 출시(2027-01-15) — 기존 확인 시점 유지.
- 가이드 25편 `verified_at`(2026-12-15): 내용 재대조 없음 → 날짜 올리지 않음.
- 어떤 코드도 게임 내에서 직접 입력해 확인하지 않음(사이트 원칙대로 화면에 명시).
