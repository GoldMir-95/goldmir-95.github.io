# 107-A — 쿠폰 출처·상태 일관성 점검 · config/SEO 누락 점검 · 레거시 실패 테스트 분류

> 107-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/107a-coupons-seo-legacy-tests`
> 회귀 테스트: `tests/107a/test_107a_audit.py` (34 checks) · 분류표: 이 문서 3장

---

## 1. 쿠폰 출처·상태 표기 일관성 전수 점검

### 1.1 기준 데이터 (공용 SSOT `site/static/js/nexa-shared-data.js`, 2026-12-24 18:30 KST)

| 구분 | 값 |
|---|---|
| 활성(`ACTIVE`) | **38건** — official_active **15** · user_reported_success 1 · unverified **16** · verifying_expiry **6** |
| 만료(`EXPIRED`) | **37건** |
| 공식 확인(official_active) | 원신 8 · 스타레일 6 · 명조 1 = **15** (포켓몬 공식 확인 0) |
| 만료 확인 중(verifying_expiry) | 실버 `SILVERPALACESPB` · 원신 `CDOF4X83H7X2` · 명조 `DVME2MOHOQJT` · 스타레일 `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F` |
| `pokemon:10M1NTRNR` | `s:"reported"` → **unverified(미검증·제보만)**, `expireDate` 2026-12-31, `src` Serebii (103-A 유지) |

### 1.2 표면별 대조 결과 (점검 시점 2026-12-24)

| 표면 | 무엇을 보여 주나 | 대조 결과 |
|---|---|---|
| `/codes/` (`site/extra/codes/index.html`) | JSON-LD FAQ 첫 답변(공식 확인 15종 나열) · noscript 주요 코드 | **일치** — 15종 전부 열거(원신 8·스타레일 6·명조 1), `10M1NTRNR`은 "미검증(제보만) 코드로 분류"(사용 성공 제보 아님)·`STARRAILZZZERO` 영문 코드 표기 일치 |
| `/codes/genshin/`·`/codes/wuwa/`·`/codes/starrail/` (빌드 산출물) | `scripts/coupon_pages.py` 가 SSOT 에서 직접 생성 | **일치** — 원신 공식 8·미확인 12·만료 14 / 명조 1·1·6 / 스타레일 6·3·11, 페이지 설명·JSON-LD·카드 모두 SSOT 파생(손으로 쓴 수치 없음) |
| 원신 허브 (`site/extra/genshin/index.html`) | `CODES_OK`(공식·확인) `CODES_SOFT`(제보) `CODES_DEAD`(만료) + 정적 9개 표기 + FAQ | **수정 1줄** — `TSARITSASCALLTOARMS` 가 허브에서 `src:"event"`(배지 "이벤트 확인"·‘확인됨’ 목록)였으나 SSOT 는 `s:"official"`(공식 공지 `genshin.hoyoverse.com/ko/news/detail/167688`), `/codes/genshin/` 도 공식 확인 8개에 포함 → **`src:"official"` 로 정정**(배지 "공식 확인 · 2027-01-16 00:59(KST)까지"). 이제 허브 공식 확인 8 = `/codes/genshin/` 유효 8. 노트에 허브 페이지 확인일 형식(`· 12-23 확인`)을 맞춰 추가. 활성 수 9(공식 8 + 확인 1 `ULBBS93Q1I7R`)는 그대로 |
| | `CODES_OK`+`CODES_SOFT` = SSOT 활성 원신 20, `CODES_DEAD` = SSOT 만료 원신 14 | **일치** |
| 명조 허브 (`site/extra/wuwa/index.html`) | `CODES_ACTIVE` 1 · `CODES_EXPIRED` 6 | **일치**(공식 확인 1 `WUTHERINGGIFT` = SSOT, 만료 6 = SSOT). **알려진 간극**: SSOT 활성의 `DVME2MOHOQJT`(만료 확인 중)는 허브에 별도 ‘확인 중’ 목록이 없어 미표시 — `/codes/wuwa/`(미확인 1)에만 표시. UI 추가가 필요해 107-A 에서는 수정하지 않고 기록 |
| 스타레일 허브 (`site/extra/starrail/index.html`) | `CODES_ACTIVE` 6 · `CODES_EXPIRED` 8(“최근 만료된 코드”) | **일치**(공식 확인 6 = SSOT). 만료 표는 최근 8건만 싣고 4.7 방송 만료 3종(`NEVERGONNAGIVE`·`NEVERGONNAMAKE`·`AHABLESSYOU`, 2026-11-01)은 생략 — 제목 그대로 ‘최근’ 기준. **알려진 간극**: `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F`(만료 확인 중 3)은 명조와 같은 이유로 허브 미표시 — `/codes/starrail/`(미확인 3)에만 표시 |
| 실버 팰리스 허브 (`site/extra/silver-palace/index.html`) | 정적 카드 + `data-coupon-expiry="2026-12-22T00:59+09:00"` + 만료 강등 스크립트 | **일치** — SSOT `silver:SILVERPALACE1214` 는 `s:"dead"`(EXPIRED), 허브는 시각 경계로 만료 강등(062-A/069-E~073-E 런타임 훅) |
| 포켓몬 허브 (`site/extra/pokemon/index.html`) | 쿠폰 섹션 없음 | 쿠폰 코드 문구 0건 → 충돌 없음. `10M1NTRNR` 은 `/codes/`(미검증)에만 표시 |
| 캘린더·MY 만료 일정 (`site/extra/calendar/index.html`·`site/extra/my/index.html`) | `t:"code"` 일정(코드 만료) | `k-code`(포켓몬 `10M1NTRNR`) `start:"2026-12-31"` = SSOT `expireDate` 와 일치(날짜만 일정은 그날 끝까지 유효 → 2027-01-01 00:00 만료). `g-code2`(원신 `PJ2KEBRAYSRM`) `start:"2026-12-30"` 은 SSOT `expireDate:"2026-12-29"` 와 **하루 차이** — 일정 note 에 "추적기마다 12-29~30으로 하루 차이 표기"로 공개되어 있고 `tests/034d`·`tests/094a` 가 12-30 경계를 고정 사용하므로 107-A 에서는 변경하지 않고 기록(후속 판단) |
| 관련 테스트 | 094a·096a·096a-consistency·097b·099a·101a·103a 등 | 모두 통과. 096a-consistency 의 원신 허브 확인일 검사(`공식 확인 행 노트에 12-23 확인`)는 107-A 수정 뒤에도 통과. `tests/072e` 는 합성 입력 테스트로 데이터 상태를 주장하지 않음(node 미설치로 이 환경 실행 불가) |

### 1.3 남긴 간극·판단 근거

- 명조·스타레일 허브의 ‘만료 확인 중’ 코드 4종 미표시: 허브에는 `확인 중` 버킷 UI 가 없고 `CODES_ACTIVE`/`CODES_EXPIRED` 2배열 구조(구버전)입니다. 추가하려면 허브 코드 탭 마크업·096a-consistency 의 개수 기대(6/8)까지 손대야 해 **최소 범위**를 넘어서므로 기록만 남겼습니다(대안: 두 허브 코드 탭에 "만료 확인 중" 목록 추가 + 096a-consistency 갱신).
- 원신 허브 `ULBBS93Q1I7R` 은 허브 `src:"found"`(‘확인됨’ 목록, 배지 "확인 · 만료 불명확") vs SSOT `s:"reported"`(미검증). 공식 확인 수(8)에는 양쪽 다 넣지 않아 **상태 충돌은 아님**(추적기 확인 vs 미검증 표현 차이) — 유지.
- 허브·SSOT 노트의 확인일 표기 차이(예: 원신 `GS73XOQOTQ` 허브 12-23 / SSOT 12-21, `ULBBS93Q1I7R` 허브 12-16 / SSOT 12-21, 명조 `WUTHERINGGIFT` 보상 표기 "특급 공명 촉진제" vs "상급 공명 약제") — 허브 페이지 확인일(2026-12-23)·보상 번역 차이로 상태·출처 판정에는 영향 없음. 근거 없이 날짜를 바꾸지 않고 기록.

---

## 2. config.json · SEO 메타 누락 점검

### 2.1 config.json (`config.json`)

- 필수 키 13종(`site_name`·`site_origin`·`base_path`·`contact_email`·`default_language`·`languages`·`lang_slugs`·`registry_path`·`search_index_path`·`og_image_path`·`analytics`·`adsense`·`verification`) **모두 존재**.
- `scripts/build.py`·`check_build.py`·`coupon_pages.py` 가 참조하는 키 누락 0, 참조되지 않는 키는 `_notes` 뿐.
- 참조 파일 존재: `data/registry.json`, `site/static/img/og-default.png`(og_image_path `/assets/img/og-default.png`), `dist/ads.txt`·`dist/robots.txt`·`dist/sitemap.xml`(155 URL = 색인 대상 HTML 162 − 리다이렉트 5 − 소유확인 1 − 404).
- 비어 있는 값(`analytics.enabled=false`, `analytics.ga4_id=""`, `verification.google/naver/bing=""`)은 의도된 미설정 상태(P1 결정·CI 시크릿 주입)로 **수정 없음**.

### 2.2 주요 페이지 SEO 메타 (dist 162 HTML 전수)

| 항목 | 결과 |
|---|---|
| `title`·`description`·`canonical`·`og:title/description/image/url/type`·`twitter:card`·JSON-LD | **누락 0** — 리다이렉트 5쪽(`/index.html`·`/ananta/`·`/dednet/`·`/gta-6/`·`/palworld-mobile/`)과 Search Console 소유확인 파일 `googlee88fcb860325bbc7.html` 제외. 리다이렉트 쪽은 `meta refresh`+`canonical`(→ `/en/...`)만 둔 의도된 쪽 |
| `og:site_name`·`og:locale`·`og:image:width/height/alt`·`twitter:title/description/image`·`robots`·`theme-color`·`favicon`·`apple-touch-icon`·`viewport`·`charset` | **전 페이지 존재** |
| JSON-LD 유효성 | 전부 JSON 파싱 성공. 타입: BreadcrumbList 152 · FAQPage 128 · Article 84 · WebApplication 32 · VideoGame 21 · WebPage 13 · ItemList 7 · CollectionPage 3 · Organization 3 · WebSite 3. FAQPage 문항 전부 `name`·`acceptedAnswer.text` 존재, WebApplication `name/url/description` 존재 |
| `og:url` = `canonical` | 전 페이지 일치 · `og:image` 전부 https·파일 존재 |
| 중복 | `title` 중복 **0**. `description` 중복 5건은 리다이렉트 5쪽이 해당 `/en/` 페이지와 같은 문구를 쓰는 경우뿐(색인 대상 중복 0) |
| 다국어 | `/ko/`·`/en/`·`/zh-hant/` 각 41쪽 `hreflang` ko/en/zh-Hant/x-default 4종 완비 · `lang`·`og:locale`(ko_KR/en_US/zh_TW) 일치. 한국어 전용 허브·도구(`/genshin/`·`/codes/` 등 32쪽)는 ko+x-default 로 의도된 구성 |

→ **누락 항목 없음 — SEO 메타 수정 0건**. 회귀 방지용 점검을 `tests/107a/test_107a_audit.py` 6~7장에 넣었습니다(dist 가 있으면 빌드 산출물까지 확인).

---

## 3. 레거시 실패 테스트 분류 (PR #184 통합 시 실패 목록)

환경 메모: 로컬 Playwright Chromium 은 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu` 필요(HANDOFF.md 132행과 동일). `node` 미설치 → `tests/072e` 등 node 의존 테스트는 이 환경에서 실행 불가(환경 이슈, 코드 문제 아님).

| # | 테스트 | 분류 | 실패 원인(실제 실행) | 조치 | 대체 검증 |
|---|---|---|---|---|---|
| 1 | `tests/035e/e2e_035e.py` | ② 대체됨(폐기 표시) | Part B 에서 `TypeError: …reading 'disabled'` — `#favs-toggle` 가 066-E 이후 없어짐. 데이터도 12-19~22 스냅샷(`SILVERPALACE1214` 12-22 만료·JSON-LD ‘2026-12-21 14:12’ 고정) | 머리말 SUPERSEDED 주석 + `--legacy-run` 없으면 안내 후 exit 0 | `tests/035e/verify_coupon_timer_035e.py`(48)·`verify_feed_read_035e.py`(58)·`tests/094a/`·`tests/run_js_tests.py` |
| 2 | `tests/036e/e2e_036e.py` | ② 대체됨(폐기 표시) | 80검사 중 20실패 — MY 탭·레이아웃 재구성(087-A·089·102-B)으로 클릭 경로(`.first` 버튼이 다른 탭 패널에 있어 클릭 무반응) 불성립. 캘린더 7→8 게임 | SUPERSEDED + `--legacy-run` | `tests/036e/verify_fav_edit_036e.py`·`verify_old_slug_036e.py`·`verify_reset_scope_036e.py`·`tests/087a/` (모두 통과) |
| 3 | `tests/037e/e2e_037e.py` | ② 대체됨(폐기 표시) | 52검사 중 24실패 — 12-17~21 스냅샷(활성 37·기준일 12-21 16:00·확인 필요 5건·일정 24건) vs 현재(활성 38·일정 26·8게임) | SUPERSEDED + `--legacy-run` | `tests/094a/`·`tests/037e/verify_*`(아래 4~7)·`tests/run_js_tests.py` |
| 4 | `tests/037e/verify_freshness_codes_037e.py` | ② 폐기(103-A 처리 완료) | 12-21 스냅샷 고정 | 변경 없음 — 이미 SUPERSEDED 안내 후 exit 0 | `tests/094a/test_coupon_pages_094a.py`·`tests/035e/verify_coupon_timer_035e.py`·`run_js_tests.py` |
| 5 | `tests/037e/verify_freshness_calendar_037e.py` | ① 수정 | 41검사 중 13실패 — 12-21 데이터 스냅샷(id·확인 시각·코드·24건 고정) | **데이터 기반으로 재작성(19검사 통과)**: 현재 EVENTS 에서 기대값 계산(checked 존재·3/7일·stale 불변량·72h/168h 경계 정각/1분 뒤·확인 필요 배지 수·공식 링크=EVENTS 기존 URL·없으면 ‘공식 링크 없음(확인 필요)’·지난 일정 미표시·staleRule 3/7) | 자체 |
| 6 | `tests/037e/verify_feed_empty_037e.py` | ① 수정 | 65검사 중 3실패 — 카드 마크업에 `data-read="0"` 속성이 끼어 들어 정규식 `<article class="fd…" data-id=…>` 불일치 | 정규식 `[^>]*data-id` 로 완화 → 65검사 통과 | 자체 |
| 7 | `tests/037e/verify_priority_my_037e.py` | ① 수정 | 31검사 중 8실패 — 12-16 10:00 기준 만료 임박 코드(`code:starrail`)가 데이터에서 사라져 인덱스(acts[3]/[4]/[5])가 한 칸씩 밀림 | 키 기반 조회로 바꿔 규칙 검증(단계 비내림차순·1단계는 daily/code 만·관심 게임 순서·dateonly 위치·48h 밖 주간=3단계·코드 항목은 있을 때만) → 32검사 통과 | 자체 |
| 8 | `tests/test_hub_scroll_browser.py` | ① 통과(환경 조건만) | 컨테이너에 `libnspr4` 부재로 Chromium 실행 실패 → `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu` 로 6허브×3해상도(360·390·1280) **통과** | 머리말에 실행 메모 추가(내용 수정 없음) | 자체 |
| 9 | `tests/064/test_freshness_064f.py` | ① 수정 | 3실패 — 활성 40→38(096-A·097-B·101-A), 명조 버전 라벨 "버전 4.7 기준"→"4.8 개막 · 티어 4.7 기준", 메이플 "1.2.422(2)"→"1.2.422(4)" | 상수 3개 갱신 → 0 failed | 자체 |
| 10 | `tests/034d/verify_advisor_date_only.py` | ① 수정 | 테스트 훅 주입 앵커(`loadAll(); renderAll(); startTabFromHash();`)가 현재 MY 초기화 순서(`loadAll(); loadMyScope(); wireLaunch(); initMyOneFlow(); renderAll(); startTabFromHash();`)와 불일치 | 앵커 갱신 → 통과(로직 무변경 확인) | 자체 |
| 11 | `tests/verify_feed_scope_029a.py` | ① 수정 | 766검사 중 161오류 — 캘린더 게임이 7→8(`lol` 추가)이 되어 7비트 Gray 경로·기대 집계가 어긋남. 메시지 문구도 "채울 게임을 먼저 체크하세요."로 바뀜 | `CAL_KEYS` 에 `lol` 추가·`FAV_SLUG` 보완, Gray 경로 8비트(256상태)·기대값을 `len(CAL_KEYS)` 기반으로, 0개 체크 문구 갱신 → **1409검사 OK** | 자체 |
| 12 | `tests/verify_my_tasks_027a.py` | ① 수정 | 3실패 — ‘쿠폰 ★’ 검증에 쓰던 실버 팰리스 공식 코드 `SILVERPALACE1214` 가 12-22 만료돼 실버 범위 유효 코드 0건 → all-done 빈 상태 도달 불가 | 쿠폰 범위·all-done 검증 즐겨찾기를 공식 코드가 있는 **원신**으로 교체(주석에 사유) → 모두 통과 | 자체 |

### 3.1 분류 요약

- **① 현행 스펙과 맞고 테스트만 깨짐 → 수정·통과(8건)**: #5, #6, #7, #8, #9, #10, #11, #12
- **② 대체됨 → 폐기 표시(4건)**: #1, #2, #3 (e2e 3종, `--legacy-run` 으로 원본 실행 가능) · #4 (103-A 처리분 유지)
- **③ 실제 제품 버그 → 0건**: 이번 목록에서 제품 결함은 발견되지 않음(발견한 데이터 간 1일 차이는 1.3절·1.2절에 기록)

### 3.2 범위 밖 관찰 (수정하지 않음)

- `tests/102a/test_102a_seo_data.py` 3실패: PR #175(102-A) 단독 브랜치용 범위 가드가 `BASE_SHA`~현재 `source` 변경을 전부 ‘범위 밖’으로 잡습니다(`feat/release-*` 브랜치에서만 SKIP). 102-A 소관 파일이라 건드리지 않았습니다.
- `tests/035e/verify_personalization_035e.py` 등 035-E~073-E 시기 스냅샷 테스트 다수가 여전히 실패(7개 게임 상수·옛 문구 등). 107-A 지시 목록 밖이라 보류.
- `node` 미설치로 `tests/072e`·`tests/m1b` 등 node 테스트 실행 불가(환경 이슈).

---

## 4. 변경 파일

| 파일 | 변경 |
|---|---|
| `site/extra/genshin/index.html` | `CODES_OK` `TSARITSASCALLTOARMS` `src:"event"`→`"official"`, note 에 `〈여왕의 소집령〉`·`공식 공지`·`12-23 확인` 보강 (1줄) |
| `tests/037e/verify_freshness_calendar_037e.py` | 데이터 기반 재작성(19검사) |
| `tests/037e/verify_feed_empty_037e.py` | 카드 정규식 완화(1줄) |
| `tests/037e/verify_priority_my_037e.py` | 키 기반 규칙 검증으로 갱신(32검사) |
| `tests/037e/e2e_037e.py`·`tests/036e/e2e_036e.py`·`tests/035e/e2e_035e.py` | SUPERSEDED 안내 + `--legacy-run` 가드 |
| `tests/064/test_freshness_064f.py` | 활성 38·버전 라벨 2건 갱신 |
| `tests/034d/verify_advisor_date_only.py` | MY 테스트 훅 앵커 갱신 |
| `tests/verify_feed_scope_029a.py` | 8게임(256상태)·문구 갱신(1409검사) |
| `tests/verify_my_tasks_027a.py` | 쿠폰 ★ 검증 즐겨찾기 실버→원신 |
| `tests/test_hub_scroll_browser.py` | 실행 메모(Playwright 라이브러리 경로) 주석 |
| `tests/107a/test_107a_audit.py` | 신규 — 쿠폰 일관성·config.json·SEO 메타 회귀(34 checks) |
| `docs/107a-legacy-tests-and-audit.md` | 이 문서 |
| `dist/**` | 커밋하지 않음 |

## 5. 검증 결과 (2026-12-24)

- `python3 scripts/build.py --clean` ✅
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅ 전체 통과
- `python3 tests/verify_images.py` ✅ 허브 14종 · 오류 0 · 경고 0
- 수정·점검 테스트 재실행 ✅: `test_107a_audit`(34) · `verify_freshness_calendar_037e`(19) · `verify_feed_empty_037e`(65) · `verify_priority_my_037e`(32) · `verify_freshness_codes_037e`(SUPERSEDED 0) · `test_freshness_064f`(0 failed) · `verify_advisor_date_only` · `verify_my_tasks_027a` · `verify_feed_scope_029a`(1409) · e2e 3종(SUPERSEDED 0) · `test_hub_scroll_browser`(6허브×3해상도)
- 관련 회귀 ✅: `tests/096a-consistency` · `096a` · `094a` · `103a` · `099a` · `101a` · `104a` · `102b` · `099b` · `105b` · `106b` · `087a` · `036e/verify_*` · `035e/verify_coupon_timer`·`verify_feed_read`
