# 콘텐츠 최신성 점검 기록 — 2026-12-17 09:20 KST

점검 범위: 리딤 코드(`site/static/js/nexa-shared-data.js`), 게임 캘린더(`site/extra/calendar/index.html`),
업데이트 피드(`site/extra/feed/index.html`), 게임 메타(`data/games/*/game_meta.json`, `data/apps.json`),
자동 수집(`scripts/fetch_updates.py`).
원칙: 확인한 것만 고친다. 확인하지 못한 값은 손대지 않고 "미확인"으로 남긴다.

## 1. 게임별 확인 결과 (2026-12-17 09:20 KST)

| 게임 | 리딤 코드 | 일정·업데이트 | 이번에 확인한 출처 |
|---|---|---|---|
| 원신 | 7.3 배포 코드 3종 신규 확인(TSARITSASCALLTOARMS·AMONGSNEZHNAYA·ULBBS93Q1I7R). TSARITSASCALLTOARMS는 공식 공지에 만료 표기(2027-01-15 23:59 UTC+8)가 있어 정확 시각으로 등록 | 7.3이 12-16 12:00에 열린 것 확인(공식 12-17 공지 "7.3이 오픈되었습니다"). 12-17 시작한 7.3 Discord Quest를 캘린더·피드에 추가 | genshin.hoyoverse.com/ko/news, /news/detail/167688, /news/detail/168399, HoYoLAB 47822476, GachaFeed(12-17 00:01 UTC 확인) |
| 스타레일 | 2026HYFXOXO·REDVELVETFR1 만료를 "12-17(날짜만)"에서 **12-18 00:59 KST**로 정정 — 공식 표기 12-17 23:59(UTC+8) | 활성 12종이 추적기 목록과 일치(12-17 기준) | HoYoLAB 47760658(12-11), GachaFeed ko/hsr/codes |
| 명조 | WUTHERINGGIFT 상시 코드 유지 — 12-17 추적기 3곳 모두 사용 가능 표기. 출처를 실제로 이를 표기하는 페이지로 교체 | **캘린더 4.0 점검 시각 오류 수정**: 05:00~12:00(KST)이 원문·한국어 공지 기준. 기존 주석의 "06:00~13:00"은 시간대 환산 오류 | game.naver.com 공식 라운지 8585476, wuwabase, pickupcal, GachaFeed ko/wuwa/codes, Lawod |
| 실버 팰리스 | SILVERPALACE1214 만료 12-22 00:59 KST 유지(공식·매체 일치). 추가 코드 6종은 매체 보도만 — 상태 그대로. SILVERPALACESPB는 "만료"로 두되 GamesRadar+가 12-15 사용 가능 목록에 넣은 상충 근거를 주석에 병기 | 12-14 출시, 한정 공연 종료 2027-01-04 유지 | silverpalace.elementagames.com/ko-kr/news(12-16까지 공지 확인), GamesRadar+(12-15 갱신), silverpalace.run(12-16) |
| 포켓몬 챔피언스 | 10M1NTRNR 2026-12-31 유지(활성 유일 코드) | 월간 챌린지 12-18 11:00~12-21 10:59(KST) 재확인 | pokebase.app/mystery-codes, news.pokemon-home.com 886, Serebii |
| 롤토체스 | — | 19.2는 12-15(PT)/12-16(KST) 적용. 공식 패치 노트가 이미 게시돼 "공식 노트 미게시" 주석을 정정. 연말까지 다음 패치 없음(19.3은 1월) | teamfighttactics.leagueoflegends.com 19.2 패치 노트, Liquipedia, esports.gg |
| 메이플스토리 | — | 1.2.422 패치 **완료** 확인(공식 공지 제목 [패치완료]) — 피드 상태를 "예정"에서 "적용 완료"로 | maplestory.nexon.com/News/Notice/150629 |
| 아크 레이더스 / 슬더스2 / LoL | — | 이번 점검에서 새 공지 없음(직전 항목 유지). 12-17 신규 공지 미확인 | — |
| 무한대(ANANTA) | — | 2027-01-15 출시 유지. `updates.json` 14건은 12-03 수집분 | prtimes, PlayStation.Blog(기존 기록) |
| GTA 6 / 팰월드 모바일 / DED.NET | — | 출시·상태 문구에 지난 날짜 노출 없음(변경 없음) | 내부 데이터 재확인 |

## 2. 고친 것 (이번 브랜치)

1. `nexa-shared-data.js` — 확인 시각 2026-12-17 09:20 KST / 원신 3종 추가(활성 34→37) / 스타레일 2종 만료 시각 정정 / GS73XIABBB·GS73XOQOTQ 중복 보상 제보 주석 / AZHGG7H2ZQZS·CDOF4X83H7X2 "확인 중" 표시(추적기는 만료 분류, 공식 공지 없음) / 명조 상시 코드 출처 교체 / SILVERPALACESPB 상충 근거 병기.
2. `calendar/index.html` — 스타레일 코드 만료 12-18 00:59로 이동, 명조 4.0 점검 시각·출처 정정, TFT 19.2 주석·출처 정정, 원신 7.3 Discord Quest 추가(일정 22→23), 확인 시각 일괄 갱신, noscript·JSON-LD FAQ의 지난 문구("점검 진행 중") 정정.
3. `feed/index.html` — 원신 7.3·메이플 1.2.422 상태를 "예정"에서 "적용 완료"로(지난 일정이 예정처럼 보이던 문제), 12-17 Discord Quest 항목 추가(15→16), 좌측 "이번 주 확인할 것"·noscript 문구 정정, 확인 시각 갱신.
4. `data/i18n.json`·`data/apps.json`·`site/extra/my/index.html` — 활성 코드 수(37)·일정 수(23)·피드 수(16)·확인 날짜 정합화.

## 3. 확인하지 못해 남긴 것

- **원신 GENSHINGIFT**: 상시 코드로 유지. 12-17 추적기 9종 목록에는 없음(추적기별 관리 대상 차이). 공식 만료 공지 없음 → 만료로 옮기지 않고 유지.
- **원신 YSUQJBOHAYII·QYJW92K1DS3X·QYJW21ZVV5Z8·QYJWQVRI39BE·KHTQ9H12ZRJO**(제보 코드 5종): 12-17 추적기 9종에는 없음. 제보 상태 그대로 두고 만료 처리하지 않음.
- **실버 팰리스 JPOOH·SP1214·SP777·SP888·SILVERGIFT**: 매체(GamesRadar+ 12-15)만 나열. 공식 공지 없음 → "제보만" 유지.
- **실버 팰리스 한정 공연 종료(2027-01-04 11:59)**, **아크 레이더스·슬더스2·LoL의 다음 패치**, **포켓몬 Global Challenge 2027 III(12-25~)** 는 이번 점검에서 재확인하지 않음(기존 기록 유지).
- **가이드 25편의 `verified_at`**: 내용을 다시 대조하지 않았으므로 날짜만 올리지 않음(AGENTS.md 7장 — 확인 없이 날짜 일괄 갱신 금지).

## 4. 자동 갱신(`scripts/fetch_updates.py`) 점검 결과

- 마지막 실행: `reports/last_run.json` = **2026-12-03T08:16:39Z**(17:16 KST), 결과 `no_change`. ananta `updates.json`의 `last_run`은 2026-12-03T07:54:51Z.
- 현재 저장소에 정기 실행 수단이 없다: 워크플로(`.github/workflows/`)에는 `deploy-pages.yml`만 있고 수집 job은 없음. 과거 `auto-update.yml`은 저장소에 없다(BUGS B-6). Pickle 정각 자동화는 `paused: true`.
- 2026-12-17 09:2x 수동 `--dry-run --verbose` 실행 결과: **동작함**. ananta에서 신규 2건 감지
  (`Ananta Offline Playtest Recruitment Now Open!` = 공식 사이트, `Показали геймплей Ananta…` = Steam 뉴스에 실린 제3자 러시아 매체 전재).
- 함의: 수집기는 살아 있으나 (a) `updates.json`이 있는 게임이 ananta 하나뿐이고, (b) `steam_news` 어댑터가 공식 발표가 아닌 제3자 전재까지 받아 `dist/feed.xml`에 그대로 실리며, (c) 코드·일정은 수집 대상이 아니다. 그래서 "정기 실행만 켜면 최신성 해결"이 되지 않는다.
- 안전장치(유지할 것): 임시 파일 → 원자적 교체, JSON 파손 시 건너뜀, 모든 소스 실패 시 파일 미변경, 변경 없으면 미기록, `auto` 플래그로 사람이 쓴 항목 보존(최대 80건).
