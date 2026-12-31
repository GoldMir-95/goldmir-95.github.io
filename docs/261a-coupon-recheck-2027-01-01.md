# 261-A — 쿠폰 활성 38종 2027-01-01 실출처 재점검 · VERIFIED_AT 갱신

> 작업: 261-A Queue 1·2 · 재점검 시각 **2027-01-01 03:00–03:05 KST** (UTC 2026-12-31 18:00–18:05)
> SSOT: `site/static/js/nexa-shared-data.js`
> sha256 `2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f` → **`f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1`**
> `VERIFIED_DATE` `2026-12-21` → **`2027-01-01`** · `VERIFIED_AT` `2026-12-21 16:00 KST` → **`2027-01-01 03:00 KST`**
> `coupon_audit.py --as-of "2027-01-01 03:00" --strict` → **error 0 · warn 18 · info 4 · exit 0** (활성 35 / 만료 44)

## 1. 요약 (변동 내역)

| 구분 | 건수 | 내용 |
| --- | --- | --- |
| 활성 → 만료 이동 | **5** | 원신 `QYJWFB784MFL` · `QYJW92K1DS3X` · `QYJW21ZVV5Z8` · `QYJWQVRI39BE` · `KHTQ9H12ZRJO` (제보 → EXPIRED `s:"dead"`) |
| 신규 추가(공식) | **2** | 원신 `TSARITSA` · `HAPPYNEWYEAR` (공식 게시 원문·만료일·보상 명확) |
| 유지 | **33** | 기존 활성 38 − 이동 5 = 33종 모두 현행 유지(메모에 `12-31 확인(UTC)` 재점검 근거 추가) |
| 활성/만료 | **35 / 44** | 이전 38 / 39 (총 79종 유지) |
| 상태 구성 | 공식 확인 16 · 사용 성공 제보 1 · 미검증 12 · 만료 확인 중 6 · 만료 0 | 이전 14 · 1 · 17 · 6 · 0 |

**추측·날조 0건**: 만료가 여러 추적기·코드 DB에서 일치 확인된 5종만 만료 이동. 새 코드는 공식 원문과 만료 시각·보상이 명확한 2종만 추가. 공식·만료 정보가 갈리거나 불확실한 코드는 기존 상태 그대로 두고 메모에 판정 갈림을 기록(아래 5절).

## 2. 확인 시각과 메모 표기 규칙

- 실제 확인은 2026-12-31 18:00–18:05 UTC = **2027-01-01 03:00–03:05 KST**.
- 코드 메모 기준일 파서(`scripts/coupon_pages.py` `note_date_ms`, `site/extra/codes/index.html` `noteDateMs`)는 **월-일(MM-DD)을 2026년으로만 해석**하고 연도가 붙은 ISO 날짜(`2027-01-01`)는 건너뛴다. 그래서 메모의 재점검 표기는 UTC 달력일을 쓴 **`12-31 확인(UTC)`** 로 통일했다(= 2027-01-01 03:00 KST). 페이지 머리의 전체 점검 시각은 `VERIFIED_AT`(2027-01-01 03:00 KST)이며 두 값은 같은 시점이다.
- 새 코드의 만료는 공식 원문 표기를 한국 시간으로 환산해 `expireAt`/`ends`에 기록했다.

## 3. 실제 열람 출처 (URL)

| 출처 | URL | 이 시점에 보인 내용 |
| --- | --- | --- |
| hoyo-codes API (실교환 검증 DB) | https://hoyo-codes.seria.moe/codes?game=genshin | status `OK` 7종: HAPPYNEWYEAR · TSARITSA · TSARITSASCALLTOARMS · ULBBS93Q1I7R · IVYY41SS212I · BDDXLL2RKD9S · ANASTASYA (그 밖의 코드는 미등재 = NOT_OK) |
| GachaFeed 원신 (ko/en) | https://gachafeed.moe/genshin/codes/ | Checked Dec 31 2026 15:59 UTC · 활성 10(GENSHIN2026RADIO·TSARITSA·HAPPYNEWYEAR·IVYY41SS212I·ULBBS93Q1I7R·AMONGSNEZHNAYA·TSARITSASCALLTOARMS·GS73XOQOTQ·ANASTASYA·BDDXLL2RKD9S) · GS73XIABBB·QYJWFB784MFL·CDOF4X83H7X2 등 만료 |
| GachaFeed 스타레일 | https://gachafeed.moe/hsr/codes/ | Checked Dec 31 2026 15:59 UTC · 활성 10 = 당사 활성 10종과 정확히 일치(2026HYFXOXO·REDVELVETFR1·AEONAHA 등 만료) |
| GachaFeed 명조 | https://gachafeed.moe/wuwa/codes/ | Checked Dec 31 2026 15:59 UTC · 활성 1 WUTHERINGGIFT(일부 실패 제보 표기) · MECHREADY·NEWFEDERATION·CHAPTEROFTHEYEAR 만료 |
| GachaFeed 실버 팰리스 | https://gachafeed.moe/silverpalace/codes/ | Checked Dec 31 2026 15:59 UTC · 활성 6(SHIBUYA·JPOOH·SP1214·SP777·SP888·SILVERGIFT) · SILVERPALACESPB·SILVERPALACE1214 만료 |
| GachaFeed 월간 CSV | https://gachafeed.moe/stats/2026-12.csv | JPOOH 사용 성공 탭 31 · SILVERPALACESPB 4 · SILVERGIFT 42 · SP1214 68 · SP777 69 · SP888 64 · SILVERPALACE1214 ended_at 2026-12-21 |
| Prydwen 원신 | https://www.prydwen.gg/genshin-impact/codes | Updated 30 Dec 2026 · TSARITSA(Expires 30 Jan 2027 11:00 UTC-5) · HAPPYNEWYEAR(Expires 9 Jan 2027 23:59 UTC+8) · TsaritsasCallToArms · AmongSnezhnaya · GS73XOQOTQ 등 Active |
| GachaFans 원신 | https://gachafans.com/genshin/codes | Checked Dec 31 04:15 UTC · Working: TSARITSA(2027-01-30 16:00 UTC) · HappyNewYear(2027-01-09 16:00 UTC) · TsaritsasCallToArms · AmongSnezhnaya 등 |
| GachaHaven 스타레일 | https://www.gachahaven.com/honkai/codes | Last updated 31 Dec 2026 · 활성 8(4TKSX77Y58QK·5A5VAMGNBAV3·CREATIONNYMPH·FAREWELL·IFYOUAREREADINGTHIS·OMEGA·STARRAILGIFT·STARRAILZZZERO) |
| KodeGG 명조 | https://kodegg.com/en/game/wuthering-waves/ | Checked 1 Jan 2027 01:12 GMT+7 · ACTIVE 2: WUTHERINGGIFT(다수 소스) · DVME2MOHOQJT(1 SOURCE, Seen 16 Dec 2026) |
| GamsGo 실버 팰리스 | https://www.gamsgo.com/blog/silver-palace-codes | 2026/12/31 갱신 · SHIBUYA·SP1214·SP777·SP888·SILVERGIFT 작업 5종 · "JPOOH and SILVERPALACESPB have conflicting redemption reports" |
| Fandom 원신 위키 | https://genshin-impact.fandom.com/wiki/Promotional_Code | Active Codes 표(TSARITSA·HAPPYNEWYEAR·GS73X 4종·ANASTASYA·BDDXLL2RKD9S·ULBBS93Q1I7R·AMONGSNEZHNAYA·TSARITSASCALLTOARMS) |
| Fandom 원신 위키 만료 이력 | https://genshin-impact.fandom.com/wiki/Promotional_Code/History | QYJWFB784MFL: Discovered 2026-11-08 · **Expired 2026-12-29** |
| HoYoLAB 공식 글(TSARITSA) | https://www.hoyolab.com/article/47989075 | 공식 〈And the Snow Falls〉 MV 글 — "Redemption Code: TSARITSA / Rewards: Primogems ×30, Hero's Wit ×2, Mora ×20,000 / expire January 30, 2027 11:00:00 (UTC-5)" |
| 원신 공식 공지(HAPPYNEWYEAR) | https://genshin.hoyoverse.com/en/news/detail/168500 | 공식 X @GenshinImpact 12-28 "Redemption Code: HappyNewYear" · 보상 7종 · "valid until January 10, 2027, 00:00:00 (UTC+8)" |
| Ennead 코드 API | https://api.ennead.cc/mihoyo/genshin/codes | 활성: BDDXLL2RKD9S(+변형 묶음 YSUQJBOHAYII·QIZSPTZEZGVG·IVYY6F3FI6ZM·IVYY41SS212I 등) · ANASTASYA · TSARITSASCALLTOARMS · ULBBS93Q1I7R · HAPPYNEWYEAR · TSARITSA. KHTQ9H12ZRJO·QYJW 4종·CDOF4X83H7X2 등은 inactive |

그 밖에 추적기·매체(12-30~12-31 확인)는 이름과 날짜만 메모에 남겼다: gacha.gg(12-30) · Kaption(12-31 14:30 UTC) · gamertagmythras(12-30) · dogdrip · Fyba · KodeGG 원신 · tooltip.gg · Hypewire(12-30) · silverpalace.life(12-29) · GamesRadar+(12-23) · Game8(12-21) · badge 목록은 채점에 사용하지 않고 교차 증거로만 썼다.

## 4. 코드별 판정 (활성 35 + 이동 5)

### 4-1. 신규 추가 — 원신 공식 2종

| 코드 | 보상 | 만료 | 근거 |
| --- | --- | --- | --- |
| `TSARITSA` | 원석 30 · 영웅의 경험 2 · 모라 20,000 | 2027-01-31 01:00 KST (공식: January 30, 2027 11:00 UTC-5) | HoYoLAB 공식 글 47989075 · hoyo-codes `OK` · Prydwen/GachaFeed/GachaFans/kaption 활성 |
| `HAPPYNEWYEAR` | 모라 20,000 · 영웅의 경험 3 · Grace of Everwinter 1 · Order of the Morning 1 · Hoarfrost Soup 1 · Iridescent Aria 1 · Energy-Replenishing Meal 1 | 2027-01-10 01:00 KST (공식: January 10, 2027 00:00 UTC+8) | 공식 X 12-28 · 공식 공지 168500 · hoyo-codes `OK` · Prydwen/GachaFeed/GachaFans/kaption 활성 |

### 4-2. 만료 확정 이동 — 원신 제보 5종 → EXPIRED (`s:"dead"`, `ends:""`)

| 코드 | 판정 근거(12-31 UTC 확인) | 비고 |
| --- | --- | --- |
| `QYJWFB784MFL` | GachaFeed 만료 목록 · Kaption "Expired 29 December 18:00 UTC" · gacha.gg 12-30 중단 · Fandom History "Expired December 29, 2026" · gamertagmythras 12-30 만료 이동 · ennead inactive · dogdrip 만료 · hoyo-codes 미등재 | 6개 이상 출처 일치 — 만료 확정 |
| `QYJW92K1DS3X` | ennead inactive · dogdrip 만료 목록 · Fyba 12-25 만료 · KodeGG 12-30 만료 · hoyo-codes 미등재 | 같은 묶음(QYJW) — 만료 확정 |
| `QYJW21ZVV5Z8` | 위와 같음 | 위와 같음 |
| `QYJWQVRI39BE` | 위와 같음 | 위와 같음 |
| `KHTQ9H12ZRJO` | ennead inactive · dogdrip 만료 목록 · Fyba 12-25 만료 · KodeGG 12-30 만료 · hoyo-codes 미등재 | 만료 확정 |

만료일은 추적기마다 달라(`ends`·`expireAt` 비움) 임의 날짜를 만들지 않았다. 만료 확정(dead)으로 옮겼고 메모에 근거를 남겼다.

### 4-3. 유지 — 원신 (17)

- 공식 확인(9): `TSARITSASCALLTOARMS`(2027-01-16 00:59) · `AMONGSNEZHNAYA` · `BDDXLL2RKD9S` · `GS73XOQOTQ` · `GS73XIABBB` · `GS73XDGELU` · `ANASTASYA` + 신규 `TSARITSA` · `HAPPYNEWYEAR`
- 제보·확인 중(8): `ULBBS93Q1I7R` · `CDOF4X83H7X2`(만료 확인 중) · `YSUQJBOHAYII`(expireDate 2027-02-12) · `GS73XANLRT` · `GS73XANALH` · `QIZSPTZEZGVG` · `IVYY6F3FI6ZM` · `IVYY41SS212I`
- 판정 갈림 요약: `GS73XOQOTQ`(GachaFeed·gacha.gg·Fandom·Prydwen 활성 / ennead·Fyba 비활성) · `GS73XIABBB`(gacha.gg·Fandom 활성 / GachaFeed 12-31 만료·Fyba 만료) · `GS73XDGELU`(Fandom·gamertagmythras·Prydwen 활성 / ennead·Fyba 비활성) · `GS73XANLRT`(Fandom·gamertagmythras 활성 / gacha.gg 12-30·dogdrip 만료) · `GS73XANALH`(Fandom·gamertagmythras 활성 / ennead·Fyba 비활성) · `AMONGSNEZHNAYA`(GachaFeed·kaption·gacha.gg·Prydwen 활성 / ennead 비활성) · `CDOF4X83H7X2`(GachaFeed·gacha.gg 만료 / Prydwen 활성) · `YSUQJBOHAYII`·`QIZSPTZEZGVG`·`IVYY6F3FI6ZM`(ennead 활성 묶음 / dogdrip·Fyba 만료). **공식 확인(9건)은 코드 원문·출처가 공식이므로 이 갈림으로 강등하지 않았다.**
- hoyo-codes `OK`: `TSARITSA` · `HAPPYNEWYEAR` · `TSARITSASCALLTOARMS` · `ULBBS93Q1I7R` · `IVYY41SS212I` · `BDDXLL2RKD9S` · `ANASTASYA`

### 4-4. 유지 — 실버 팰리스 (6)

- `JPOOH`(사용 성공 제보·`report:"success"` 유지): GachaFeed·gacha.gg·silverpalace 활성 / GamesRadar+ 12-23·Game8 12-21·Hypewire 12-30·tooltip.gg 12-31 만료 분류 · GamsGo "conflicting reports" → 판정 갈림, 사용 성공 제보 상태 유지.
- `SP1214` · `SP777` · `SP888` · `SILVERGIFT`: GachaFeed·gacha.gg·Prydwen 12-28·GamesRadar+ 12-23·Hypewire 12-30 활성, 엘리멘타 공식 공지에 코드 없음 → 제보 유지.
- `SILVERPALACESPB`(만료 확인 중 유지, `verify:true`): GachaFeed·gacha.gg·tooltip.gg·Hypewire·silverpalace.life 만료 분류 / GamsGo 판정 갈림 / ellementa 공식 발표 없음 → 기존 상태 유지.
- `SHIBUYA`(12-25 발견, 팬 X 계정 출처, GachaFeed·GamsGo·tooltip.gg 활성)는 **공식 게시·만료일이 확인되지 않아 추가하지 않았다.**

### 4-5. 유지 — 명조 (2)

- `WUTHERINGGIFT`(공식·상시): GachaFeed·GachaHaven·tooltip.gg 활성(일부 실패 제보 표기 — GachaFeed "Some players say this code didn't work") → 상태 유지.
- `DVME2MOHOQJT`(만료 확인 중 유지): KodeGG만 활성(단일 출처 beebom, 16 Dec) · GachaFeed·tooltip.gg·GachaHaven 미등재 → 기존 상태 유지.

### 4-6. 유지 — 스타레일 (10)

- 공식 확인(6): `STARRAILZZZERO` · `STARRAILGIFT` · `OMEGA` · `CREATIONNYMPH` · `FAREWELL` · `IFYOUAREREADINGTHIS`
- 제보·확인 중(4): `5A5VAMGNBAV3`(제보) · `5S6ZHRWTDNJB` · `4TKSX77Y58QK` · `CTK5DRQVT48F`(만료 확인 중)
- GachaFeed·gacha.gg·GachaHaven(8종)·dogdrip·Gamizm이 당사 활성 10종과 일치. `5A5VAMGNBAV3` 만료를 "Jan 13, 2027"로 적은 esportport 단일 출처가 있으나 확인되지 않아 만료일을 넣지 않았다.
- 미추가: `PEARLAPPRAISE`·`BladeFitCheck`(만료 — 게시 시점 11월, 추적기 만료), `DSLSPNBREASP`(근거 미확인).

### 4-7. 포켓몬 챔피언스

- 활성 0 유지. `10M1NTRNR`은 2026-12-31 창구 종료(205-A에서 만료 처리됨). 새해 신규 코드 없음(gamertagmythras 12-30 "no new code" · OP.GG 선물은 Vivillon 뿐).
- `GENSHIN2026RADIO`(12-31 발견, 팬 X 계정, Fandom "Expired December 31, 2026" 최대 사용한도 소진)는 만료돼 제외.

## 5. Queue 2 — `/codes/` 점검일 동기화

- `site/extra/codes/index.html`: 하드코딩 점검일 `2026-12-21 16:00 KST`/`12-21 16:00 KST` → `2027-01-01 03:00 KST`/`01-01 03:00 KST` (요약 타임스탬프 · 근거 헤더 · 본문 안내 · footer) + JS 폴백 `VERIFIED_AT`/`Date.parse` → `2027-01-01T03:00:00+09:00`. JSON-LD FAQ·noscript 주요 코드 목록을 2027-01-01 재점검 기준으로 갱신(신규 공식 2종 추가 · QYJW 5종 만료 기재 · 10M1NTRNR 12-24 재확인 문구는 그대로 보존).
- `site/extra/my/index.html`: `코드 센터와 같은 데이터(…)` · `foot-verified-at` · JS 폴백 → `2027-01-01 03:00 KST`.
- `site/templates/coupon-page.html`: JS 폴백 `Date.parse` → `2027-01-01T03:00:00+09:00`.
- `scripts/coupon_pages.py`: docstring의 점검 시각 예시만 갱신(동작 변경 없음).
- `site/extra/genshin/index.html`(원신 허브, SSOT와 이중 관리): `CODES_OK`에 TSARITSA·HAPPYNEWYEAR(official) 추가 · CODES_SOFT에서 QYJW 5종 제거 · CODES_DEAD에 5종 추가 · 정적 활성 개수 8→10(탭·레일) · 확인일 `2026-12-23 확인`→`2026-12-31 확인` · 공식 코드 노트의 `12-23 확인`→`12-31 확인(UTC)` · FAQ(JSON-LD) 갱신.
- **`sync_tft_meta.py --update-hub` 순서 메모**: 이번 작업에서는 TFT 메타를 갱신하지 않았으므로 `--update-hub`를 실행하지 않았고, 코드 변경도 하지 않았다. TFT 허브를 갱신할 때는 (1) `sync_tft_meta.py --update-hub`로 허브를 먼저 맞추고 (2) `build.py --clean` → `check_build.py` → `tests/run_js_tests.py` 순으로 검증하라는 기존 runbook 순서를 유지한다(261-A는 이 순서에 손대지 않음).
- 건드리지 않은 것: `data/generated/home-alerts-banner.json`(135-A 12-26 스냅샷 동결 · sha 고정) · 캘린더 `checked`(이벤트 단위 기록) · 금지 파일(`nexa-chrome.css`, `tft/index.html`, `tierq-211b-tft.js`, `.github/workflows/**`, `dist/**`, BUGS/CHANGELOG/HANDOFF) · 구형 Draft #305·#307·#334.

## 6. 동반 테스트 정합 (현행 실측값 기준)

| 테스트 | 갱신 내용 |
| --- | --- |
| `tests/064/test_freshness_064f.py` | VERIFIED_AT 2027-01-01 03:00 KST · 활성 35 |
| `tests/094a/test_coupon_pages_094a.py` | A1 35/44 · EXPECT 원신 9/8/20 · C2 데이터셋 기준일 2027-01-01 03:00 · F4 29+8 |
| `tests/096a/test_096a_seo_data.py` | VERIFIED_AT 2027-01-01 03:00 KST |
| `tests/096a-consistency/test_096a_consistency_audit.py` | 공식 16건 · 원신 허브 활성 10 · 확인일 2026-12-31 · FAQ "공식 확인 코드 16건" |
| `tests/099a/test_099a_seo_data.py` | 099-A 스냅샷은 12-21 동결 보존, 현행 2027-01-01 03:00 · 35/44 · 공식 16 · 261-A 추가분/만료 이동분 보정 |
| `tests/107a/test_107a_audit.py` | TSARITSASCALLTOARMS 허브 노트 `12-31 확인(UTC)` |
| `tests/117a/test_117a_audit_and_priorities.py` | 현재 감사 기준 활성 35/만료 44 · 공식 16 · 미검증 12 · warn 36 (117A 스냅샷은 동결 보존) |
| `tests/196a`, `201a`, `205a`, `219a`, `253a` | SSOT sha `f42837a6…` 허용 + 261-A 기준 상태·감사 검증(활성 35/만료 44 · error 0). 옛 196-A·205-A diff 는 이미 적용 완료된 이력이라 문맥이 바뀐 현재 SSOT에 재적용하지 않는다(원문·sha는 무수정) |
| `tests/203a`, `241a`, `246a` | SSOT sha 허용 목록에 `f42837a6…` 추가 |
| `tests/063/test_freshness_063c.py` | 현행 값(2027-01-01 · 활성 35 · 공식 16 · 확인 중 6) |
| `tests/079/test_ux_polish_079.py` | 유지 목록에서 만료 이동 5종 제외(7종) |
| `tests/101a/test_101a_seo_data.py` | codes 페이지 재점검 기준일 `2027-01-01` 문자열 |

기존에 이미 실패하던 무관한 레거시 테스트(062·078·080·082·083·095a·102a 등)는 손대지 않았고, 261-A로 새로 깨진 테스트는 없다(재실행 결과: 261-A 관련 테스트 전부 PASS).

## 7. 검증 결과

- `python3 scripts/build.py --clean` → exit 0
- `python3 scripts/check_build.py` → `콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0` (무광고 클린 모드 포함 오류 0)
- `python3 tests/verify_images.py` → `허브 15종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · 오류 0 · 경고 0`
- `python3 scripts/audit_seo_schema_rich.py` → `pass — 오류 0 · 경고 0 · 정보 3`
- `python3 tests/run_js_tests.py` → exit 0 (nexa-shared-data.js: 활성 35 · 만료 44 · 중복 0)
- `python3 scripts/coupon_audit.py --as-of "2027-01-01 03:00" --strict` → `활성 35 / 만료 44` · `공식 확인 16 · 사용 성공 제보 1 · 미검증 12 · 만료 확인 중 6 · 만료 0` · **error 0 · warn 18 · info 4 · exit 0**
- pytest/스크립트 테스트: `064f` 0 failed · `094a` 171 passed 0 failed · `096a` 165 passed 0 failed · `096a-consistency` 39 passed 0 failed · `099a` 395 passed 0 failed · `103a` 23 passed · `107a` 34 passed 0 failed · `119a` OK · `196a` 9 passed · `201a` 10 passed · `205a` 9 passed · `219a` 5 passed · `241a` 10 passed · `246a` 21 passed · `253a` 11 passed · `203a` 14 passed · `117a` 13 passed · `m1f-wuwa` 15 passed · `123a` 14 passed · `201a(unified)` OK · `189a` 23 passed · `127a` 34 passed
- `dist/` 는 빌드 후 `git checkout -- dist` + 미추적 산출물 정리로 원복(커밋 제외).
- **부수 수정 1건(CI 시간대 경계)**: `scripts/check_build.py` 의 sitemap `lastmod` 미래 날짜 검사가 `date.today()`(러너 UTC 기준)를 써서, 00:00~09:00 KST(=UTC 15:00~24:00) 창에 빌드된 `lastmod = 2027-01-01`(KST 기준일·`build_date`)을 "미래 날짜"로 오탐하고 CI 가 실패했다(로컬 KST 에서는 통과). 같은 파일 안 다른 미래 검사(`build_date` 기준)와 기준을 맞춰 `site.build_date`(KST 기준일)와 비교하도록 1줄 고쳤다(형식 검사·`066-G` `build_date` 초과 검사 그대로 유지 · `TZ=UTC` 에서도 오류 0 확인 · `065g` 62 passed · `066g` 26 passed · `089` 26 passed).

## 8. 남은 확인

- 라이브 `https://tierq.pages.dev/codes/` 실측(새 점검일 · 활성 35/만료 44 · 콘솔 에러 0)은 `source` 병합·배포 후 별도 기록.
- warn 18건은 모두 R7(판정 갈림 — 만료 확인 중 6종)과 R8(공식 출처 없는 미검증 제보 12종)이며 error 는 0이다. 미확인 코드를 임의로 승격·만료 처리하지 않았다.
