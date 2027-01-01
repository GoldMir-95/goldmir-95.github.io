# 262-A — 캘린더 일정 23건 2027-01-01 실출처 재점검

> 작업: 262-A Queue 1 · 재점검 시각 **2027-01-01 18:00–18:10 KST**
> 대상: `scripts/auto_refresh.py` 의 `NEEDS_REVIEW=1` 경고 — **캘린더 일정 `checked` 7일 초과 23건** (가장 오래된 2026-12-16)
> 수정 파일: `site/extra/calendar/index.html` (일정 데이터 `EVENTS` 의 `checked`·`note`·`src` 만)
> 결과: **23건 전부 실출처 재확인 · `checked` 23건 `2027-01-01 18:05 KST` 갱신 · 미확인 유지 0건 · 날짜(시작/종료) 필드 변경 0건**
> `auto_refresh.py --dry-run` (2027-01-01 18:06 KST): `WARNINGS 1 → 0` · `NEEDS_REVIEW 1 → 0` · `FINGERPRINT cbe5b32fac7b/none`

## 1. 요약

| 구분 | 건수 | 내용 |
| --- | ---: | --- |
| 확인 · `checked` 갱신 | **23** | 23건 모두 실출처에서 일정·종료일·만료 시각을 재확인 → `checked: "2027-01-01 18:05 KST"` |
| 시작/종료 날짜 필드 정정 | **0** | `start`·`end` 는 전부 기존 값이 확인됨(변경 0) |
| 종료일 표기 정정(비고) | **1** | `g-open` 비고의 원신 7.3 종료일 `2027-01-27` → 공식 2차 픽업 종료 **`2027-01-26 14:59`(서버 시간=UTC+8, 한국 15:59)** |
| 공식 출처 URL 교체 | **9** | `g-maint`·`g-open`·`s-maint`·`s-open`·`s-gift`·`w-open`·`k-gc`·`k-go`·`k-bp` → 공식 공지/공식 뉴스 |
| 비고 정밀화 | **14** | 오프닝 기프트 이름 표기(`단항•음월`), 추적기 기반 만료 시각 명시, 보상·기간 공식 표기 반영 등 |
| 미확인 유지 | **0** | — (코드 `g-code1` 은 만료 확인 · 정확 시각 출처 갈림만 비고에 명시) |
| 부가 관찰 · 종료 표기 | **1** | `g-quest`(경고 대상 아님 · `checked` 2026-12-30 유지) 비고 "진행 중 · 종료 임박" → "종료(2026-12-31 00:59 KST)" |

**추측·날조 0건 원칙**: 공식 공지가 확인된 값만 비고에 반영했고, 시작/종료 날짜 필드는 공식·교차 출처와 어긋난 항목이 없어 한 건도 바꾸지 않았다. `g-code1`(POYMANSXF877)은 추적기마다 만료 표기가 갈려(`12-15` / `12-16 00:00 UTC+8` = `12-16 01:00 KST`) 기존 `start: "2026-12-16T01:00"`(DIGWOW 표기)을 유지하고 비고에 갈림을 적었다.

## 2. 23건 재점검 표

`checked` 는 23건 모두 `2026-12-16~12-24` → **`2027-01-01 18:05 KST`**. 아래 "판정" 은 날짜 필드 유지/비고 정정 구분.

| # | id | 일정 (KST) | 판정 | 확인한 실출처와 내용 |
| ---: | --- | --- | --- | --- |
| 1 | `g-maint` | 원신 7.3 점검 12-16 07:00~12:00 | 유지 · 출처 공식 교체 | [원신 공식 7.3 점검 미리보기(168312)](https://genshin.hoyoverse.com/en/news/detail/168312): `2026/12/16 06:00 (UTC+8)` 시작 · 약 5시간 예정 → 07:00~12:00 KST. [업데이트 상세(168359)](https://genshin.hoyoverse.com/en/news/detail/168359) 점검 보상 원석 300·iOS 15 최소 사양 |
| 2 | `g-open` | 원신 7.3 개막 12-16 12:00 | **비고 정정** · 출처 공식 교체 | [원신 공식 7.3 업데이트 상세(168359)](https://genshin.hoyoverse.com/en/news/detail/168359) 12-16 개막 · [2차 픽업 공지(168565)](https://genshin.hoyoverse.com/en/news/detail/168565) `2027/01/05 18:00—2027/01/26 14:59`(서버 시간) → **기존 "2027-01-27까지" 를 2027-01-26 14:59(UTC+8, 한국 15:59)로 정정** · 7.4 일정 미공지 |
| 3 | `g-code1` | POYMANSXF877 만료 12-16 01:00 | 유지 · 비고 보강 | [DIGWOW](https://www.digwow.net/) `2026년 12월 16일 01시 만료` · [Fyba](https://www.fyba.app/genshin/codes)/[GachaStatus](https://gachastatus.online/codes/genshin-impact/)/[OyunQurdu](https://oyunqurdu.az/en/redeem-codes/genshin-impact/) `Expired 15 Dec 2026` · 다른 추적기 `12-16 00:00 UTC+8`(= 01:00 KST). HoYoverse 별도 공지 없음 → 시각 출처 갈림을 비고에 기록 |
| 4 | `s-code` | 스타레일 HYFXOXO·REDVELVETFR1 만료 12-18 00:59 | 유지 · 비고 정정 | [GachaFeed](https://gachafeed.moe/hsr/codes/) `Expired 15 days ago`(01-01 기준) · [AAYYY](https://www.aayyy.com/honkai-star-rail/honkai-codes-expire-dec-17-at-59-am/)/[gamizm](https://gamizm.com/en/honkai-star-rail-codes) `December 17, 2026` 23:59 UTC+8 = **12-18 00:59 KST** · HoYoverse 별도 만료 공지 없음(추적기 공통 표기) |
| 5 | `s-maint` | 스타레일 4.8 점검 12-23 07:00~12:00 | 유지 · 비고 정정 · 출처 공식 교체 | [스타레일 공식 4.8 업데이트 상세(168353)](https://hsr.hoyoverse.com/en-us/news/168353): `2026/12/23 06:00 (UTC+8)` 시작 · 약 5시간 → 07:00~12:00 KST · 4.8 기간 `2027/02/01 06:00 (UTC+8)` 까지 · 기존 "공식 미공지" 비고를 공식 시각으로 정정 |
| 6 | `s-open` | 스타레일 4.8 개막 12-23 12:00 | 유지 · 출처 공식 교체 | [스타레일 공식 4.8 업데이트 상세(168353)](https://hsr.hoyoverse.com/en-us/news/168353): 4.8 기간 2027-02-01 06:00(UTC+8)까지 · 젠레스 존 제로 콜라보 |
| 7 | `s-gift` | 오프닝 기프트 마감 12-23 06:59 | 유지 · 비고 정정 · 출처 공식 교체 | [HoYoLAB 공식 "Grab Your Opening Gifts"](https://www.hoyolab.com/article/47252072): `2026/11/11 – 2026/12/23 05:59 (UTC+8)` = 06:59 KST · 개척 레벨 4 이상 · 아케론·단항•음월·경원 중 1명(+기연 성혼) → 제목의 `단항·음월` 을 공식 표기 `단항•음월` 로 정리 |
| 8 | `w-maint` | 명조 4.0 점검 12-22 05:00~12:00 | 유지 | [명조 공식 유지보수 공지(5930)](https://wutheringwaves.kurogames.com/en/main/news/detail/5930)·[4.0 패치 노트(6037)](https://wutheringwaves.kurogames.com/en/main/news/detail/6037): `2026-12-22 04:00 - 11:00 (UTC+8)` = 05:00~12:00 KST |
| 9 | `w-open` | 명조 4.0 개막 12-22 12:00 | 유지 · 출처 공식 교체 | [명조 공식 4.0 패치 노트(6037)](https://wutheringwaves.kurogames.com/en/main/news/detail/6037): 유지보수 종료 11:00 UTC+8 = 12:00 KST 개막 |
| 10 | `p-code` | SILVERPALACE1214 만료 12-22 00:59 | 유지 · 비고 보강 | [AllThingsHow](https://allthings.how/silver-palace-codes-silverpalace1214-and-how-to-redeem-it/)/[SilverPalaceHQ](https://silverpalacehq.com/silver-palace-codes/)/[CipherPalace](https://cipherpalace.com/codes)/[Hypewire](https://hypewire.fyi/silver-palace/silver-palace-codes/): Elementa 공식 `2026-12-21 23:59 (UTC+8)` = **12-22 00:59 KST** 만료 |
| 11 | `p-banner` | 신데렐라 픽업 종료 2027-01-04 11:59 | 유지 · 비고 보강 | [실버 팰리스 공식 공지(newsDetail 256)](https://silverpalace.elementagames.com/en-us/newsDetail?id=256): `From server launch until 2027/01/04 11:59:59 (server time)` |
| 12 | `k-mc` | 포켓몬 Monthly Challenge 12-18 11:00~12-21 10:59 | 유지 | [포켓몬 공식 뉴스 886](https://news.pokemon-home.com/ko/page/886.html) (기존 출처) · [Serebii](https://www.serebii.net/pokemonchampions/onlinecompetitions.shtml)/[pokemon-france](https://www.pokemon-france.com/en/news/pokemon-champions-greninja-battle-bond-monthly-challenge-december-global-challenge-iii/): 12-18 02:00 UTC~12-21 01:59 UTC = 11:00~10:59 KST · 개굴닌자(유대변화)·퀵 쿠폰 100장·칭호 |
| 13 | `k-gc` | 포켓몬 Global Challenge 2027 III 12-25 11:00~12-28 10:59 | 유지 · 비고 정정 · 출처 공식 교체 | [포켓몬 공식 뉴스 887](https://news.pokemon-home.com/en/page/887.html): 엔트리 12-18 02:00~12-28 01:59 UTC · 대회 12-25 02:00~12-28 01:59 UTC = 11:00~10:59 KST · 참가 보상 `Sneasler`(포푸니크) · 상위 챔피언십 포인트. 공식에 없는 "칭호" 를 비고에서 제거 |
| 14 | `k-go` | 포켓몬 챔피언스 × GO 연동 종료 12-18 23:59 | 유지 · 비고 보강 · 출처 공식 교체 | [포켓몬 챔피언스 공식 879](https://champions-news.pokemon-home.com/en/page/879.html): `2026-12-08 01:00 UTC ~ 2026-12-18 14:59 UTC` = 12-08 10:00~12-18 23:59 KST · 윌로우박사 복장 세트·트레이닝 티켓 최대 10장 |
| 15 | `k-bp` | 배틀패스 시즌 M-9 종료 2027-01-06 10:59 | 유지 · 비고 보강 · 출처 공식 교체 | [포켓몬 챔피언스 공식 885](https://champions-news.pokemon-home.com/en/page/885.html): `2026-12-02 02:00 UTC ~ 2027-01-06 01:59 UTC` = 12-02 11:00~2027-01-06 10:59 KST |
| 16 | `t-patch` | TFT 19.2 패치 12-16 (한국) | 유지 | [롤토체스 공식 19.2 패치 노트(한국어)](https://teamfighttactics.leagueoflegends.com/ko-kr/news/game-updates/teamfight-tactics-patch-19-2/): 2026-12-15 19:00 UTC 게시(= 12-16 04:00 KST) · 19.2b 미드패치 12-18(애니·잭스 너프) |
| 17 | `t-next` | TFT 다음 패치 2027-01-06 | 유지 | [Riot 19.2 노트 인용 — TFT Analytics](https://tftanalytics.com/en/patch-notes/teamfight-tactics-patch-19-3)/[SenseOS](https://senseos.gg/guides/tft/patch-schedule/): 다음 패치 `January 6, 2027 (PT)` · 한국 서버 적용일·점검 시각 미공지 |
| 18 | `l-next` | LoL 27.1 패치 2027-01-07 · 시즌 3 종료 2027-01-06 | 유지 · 비고 보강 | [Riot 공식 26.24 패치 노트(한국어)](https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/): 랭크 시즌 3 `2027-01-06 23:59:00`(현지 서버 시각) 종료 · [Riot Support 2027 패치 일정](https://support-leagueoflegends.riotgames.com/hc/zh-tw/articles/360018987893) `27.01 = 2027-01-06(PT)` · [u.gg](https://u.gg/lol/news/lol-patch-schedule-2027) 유럽 등 01-07 적용 |
| 19 | `a-release` | 무한대(ANANTA) 출시 2027-01-15 | 유지 · 비고 보강 | [공식 사이트](https://www.anantagame.com/) `Global Release on January 15th, 2027` · [PlayStation Blog](https://blog.playstation.com/2026/12/07/ananta-launches-on-ps5-january-15-2027-new-gameplay-revealed/) · [PS Store](https://store.playstation.com/sv-se/concept/10009022) `15-1-2027 02:00 AM UTC`(= 11:00 KST) |
| 20 | `past-p-launch` | 실버 팰리스 출시 2026-12-14 | 유지 | [실버 팰리스 공식](https://silverpalace.elementagames.com/ko-kr/)·[공식 12/14 GLOBAL LAUNCH](https://silverpalace.elementagames.com/en-us/newsDetail?id=256) |
| 21 | `past-g-code` | 원신 7.3 방송 코드 3종 만료 12-07 13:00 | 유지 · 비고 보강 | [GachaFans](https://gachafans.com/genshin/news/version-7-3-livestream-codes)/[timesaver.gg](https://timesaver.gg/blog/genshin-7-1-livestream-codes): HoYoverse 공식 `December 7, 2026, 12:00 (UTC+8)` = 13:00 KST · 원석 100×3 + 재료 |
| 22 | `past-w-code` | 명조 4.0 방송 코드 3종 만료 12-14 01:00 | 유지 · 비고 보강 | [Prydwen](https://www.prydwen.gg/wuthering-waves/codes)/[Game8](https://game8.co/games/Wuthering-Waves/archives/645664)/[wuwabuild](https://www.wuwabuild.com/news/wuthering-waves-4-0-livestream-codes-banners-rewards): `December 13, 2026 at 08:00 PT` = 12-14 00:00 UTC+8 = 01:00 KST |
| 23 | `past-s-code` | 스타레일 4.8 방송 코드 3종 만료 12-14 01:00 | 유지 · 비고 보강 | [GachaFans](https://gachafans.com/hsr/news/version-4-8-special-program-recap-codes)/[Nisu](https://nisu.io/guides/hsr-livestream-codes/)/[Polygon](https://www.polygon.com/honkai-star-rail-version-4-8-livestream-codes-redeem/): 공식 `December 14, 2026, 00:00 (UTC+8)` = 01:00 KST |

## 3. 부가 관찰 (경고 23건 밖)

- `g-quest`(원신 7.3 Discord Quest, `end: 2026-12-31T00:59`)는 `checked: "2026-12-30 00:50 KST"` 로 경고 대상이 아니었지만, 비고가 아직 "진행 중 · 12-31 00:59(KST) 종료 임박" 이어서 **"종료(2026-12-31 00:59 KST)"** 로 바로잡았다. `checked` 는 2026-12-30 유지.
- `k-code`(10M1NTRNR)도 `checked: "2027-01-01 00:00 KST"` 로 경고 대상 아님 · 무수정.

## 4. `auto_refresh.py` 드라이런 전 → 후

명령: `python3 scripts/auto_refresh.py --dry-run --fixture-dir tests/048/fixtures --now "2027-01-01T18:0x:00+09:00" --json-out …`
(동일 조건 비교 · 픽스처의 Data Dragon 16.25.1 때문에 표시되는 패치 ACTIONABLE 1건은 실네트워크 드라이런에서는 0건)

| 항목 | 전 (18:05 KST) | 후 (18:06 KST) |
| --- | --- | --- |
| `WARNINGS` | **1** | **0** |
| 캘린더 경고 | `calendar:2026-12-16:23` — "캘린더 일정 checked 7일 초과 23건 (가장 오래된 2026-12-16) 재확인 필요" | **없음** |
| `NEEDS_REVIEW` | 1 | 0 (실네트워크 드라이런 `FINGERPRINT=none`) |
| `CHANGED` / `MOVED` | 0 / 0 | 0 / 0 |
| 쿠폰 만료 경과 | 0건 | 0건 |

실네트워크 드라이런(`--now 2027-01-01T18:06:00+09:00`, 픽스처 없음):
`CHANGED=0 MOVED=0 DETECTIONS=3 ACTIONABLE=0 WARNINGS=0 URGENT=0 NEEDS_REVIEW=0 FINGERPRINT=none` — "상태: 이상 없음 — 조치 불필요".

## 5. 검증

- `TZ=UTC python3 scripts/build.py --clean` → rc 0
- `TZ=UTC python3 scripts/check_build.py` → 오류 0 · 경고 0
- `python3 tests/verify_images.py` · `python3 scripts/audit_seo_schema_rich.py` → 오류 0
- `python3 tests/run_js_tests.py` → 통과
- `pytest tests/262a -q` → 통과 (신규 가드: `tests/262a/test_262a_calendar_recheck.py`)
- `site/static/js/nexa-shared-data.js` sha256 `f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1` 불변
