# FILE_MAP.md — 기능별 탐색 매핑표 (AI 토큰 절약 기준)

> 전체 소스를 반복해서 읽지 않고 **작업 대상 파일만 바로 열기 위한 인덱스**입니다.
> 작업 시작 순서: **[AGENTS.md](AGENTS.md) → [HANDOFF.md](HANDOFF.md) → 이 문서(`FILE_MAP.md`)**

---

## 1. 빌드 · 검증 · 전역 설정

| 기능명 | 담당 파일 경로 | 핵심 함수 | 관련 데이터 | 연관된 다른 기능 | 필수 테스트 | 수정 시 주의사항 |
|---|---|---|---|---|---|---|
| 정적 사이트 빌드 | `scripts/build.py` (4,512줄) | `Site.validate`, `build_pages`, `build_static_pages`, `build_extra`, `build_search_index`, `build_sitemap`, `main` | `config.json`, `data/**`, `site/templates/base.html`, `site/extra/**` | 전체 페이지·검색 색인·SEO·`dist/` | `build.py --clean` + `check_build.py` | 결정적 빌드 유지. `EXTRA_APPS` 누락 시 허브 배포 제외. `dist/` 직접 수정 금지 |
| 게임 자료 SSOT 로더 | `scripts/game_data.py` (신규, 2026-12-18) | `load`, `validate`, `derive_facts`, `resolved_facts`, `bundle_payload`, `bundle_js`, `write_bundles`, `FACT_RULES` | `data/game-data/<slug>/{meta,characters,attributes,bosses,missions,facts}.json` → `dist/assets/data/game-data/<slug>.{js,json}`·`index.json` | 허브 14종·가이드·`check_build.py`·`verify_game_data_v1.py` | `python3 scripts/game_data.py --check` · `tests/verify_game_data_v1.py` | 허브 HTML 에 값을 다시 적지 말 것(빌드가 오류) · `facts.json` 에 파생값(인원·행 수) 금지 · 설계 [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md) |
| 독립 도구 본문 렌더러 | `scripts/tool_content.py` (094-B) | `render_tft`, `render_genshin`, `render_pokemon`, `extract_json_block` | 허브 JSON 블록(`tft-data`/`genshin-data`/`pkm-data`) + `data/tool-pages.json` content 선언 | 도구 3종 초기 HTML·인페이지 계산(`tool-pages.js`/`.css`), 쿠폰 연결점(`coupon_pages.register_coupon_pages`) | `tests/094b` · `check_build.py check_tool_content` | 선언에 데이터 복사 금지 · published+content 필수 · 원본 깨지면 빌드 중단 |
| 산출물·품질 게이트 | `scripts/check_build.py` (879줄) | `check_html_shell`, `check_internal_links`, `check_extra_apps`, `check_search_index`, `check_track3`, `check_brand_and_locale`, `check_today_stats`, `check_game_data` | `dist/**`, `data/*.json`, `data/game-data/**`, `config.json` | CI `build-and-test`, 모든 페이지/데이터 | `python3 scripts/check_build.py` | 오류 0·경고 0 기준 완화 금지. 정상 0건(`[]`)과 파싱 오류 구분 유지 |
| 멀티언어 공통 셸 | `site/templates/base.html` | 자리표시자(`{{NAV}}`, `{{BODY}}`, `{{SCRIPTS}}`, `{{BUILD_ID}}` 등) | `config.json`, `data/i18n.json` | 언어별 게임·가이드·정책·검색 오버레이 | `check_build.py` (`check_html_shell`) | 치환되지 않은 `{{…}}` 잔존 시 빌드 실패. `<meta name="search-index">` 유지 |
| 전역 설정 | `config.json` | — (정적 설정) | 사이트 origin, `base_path`, 언어, 공개 ID | canonical·sitemap·`ads.txt`·소유확인 | `build.py --clean` + `check_build.py` | `site_origin`/`base_path` 임의 변경 금지. 시크릿/개인정보 금지 |
| 자동 배포 워크플로 | `.github/workflows/deploy-pages.yml` | `build-and-test` → `prepare-pages` → `deploy` | `dist/`, `tests/requirements-dev.txt` | `source` push·PR CI·GitHub Pages | GitHub Actions 실행 확인 | 작업 브랜치 배포 차단 조건 유지. 임의 수정 금지(필요 시 승인 후 변경) |

---

## 2. 공통 UI · 검색 · 개인화 · 동기화

| 기능명 | 담당 파일 경로 | 핵심 함수 / 전역 | 관련 데이터 / 저장 키 | 연관된 다른 기능 | 필수 테스트 | 수정 시 주의사항 |
|---|---|---|---|---|---|---|
| 전역 내비·테마·행동 집계 | `site/static/js/chrome.js` (476줄) | `recordVisit`, `nexaAnalytics`, `NEXA_ANALYTICS`, `NEXA_TRACK` | `nexa:visited:v1`, `nexa:analytics:v1`, `nexa:analytics:optout` | 홈 최근 방문(`hub.js`), 상단 드로어, 모든 페이지 | `run_visit_recorder`, `run_analytics` | `localStorage` 키명(`v1`) 변경 금지. 390px 모바일 드로어 확인 |
| 통합 검색 엔진·UI | `site/static/js/search.js` (590줄) | `normalize`, `initials`, `levenshtein`, `fuzzyHit`, `window.__MIRSEARCH__` | `dist/assets/data/search-<build_id>.json`, `nexa:recent-search:v1` | `build.py` 검색 색인, `apps.json` 별칭, `app.js` 단축키 | `run_search_filter`, `run_search_index`, `run_search_ui` | 색인 경로 하드코딩 금지(`<meta name="search-index">` 사용) |
| 홈 개인화(즐겨찾기·최근방문) | `site/static/js/hub.js` (292줄) | `cardIndex`, `favorites`, `toggle`, `renderFavorites`, `renderRecent` | `nexa:favs:v1`, `nexa:visited:v1`, 홈 카드 `[data-fav-toggle]` | `today.js`, `onboarding.js`, `nexa-sync.js`, `/my/`, `/feed/` | `run_hub_personal`, `run_ux_regressions` | ko/en/zh-Hant 언어별 표시 유지 + 기존 `localStorage` 데이터 호환 유지 |
| 오늘의 NEXA 요약 바 | `site/static/js/today.js` (237줄) | `payload`, `periodDay`, `periodWeek`, `window.__NEXATODAY__` | 페이지 내 `today_stats` JSON, `nexa:codes:used`, `nexa:my:tasks:v1`, `nexa:favs:v1` | `build.py` `today_stats`, `check_today_stats`, `nexa-shared-data.js` | `run_today`, `check_build.py` | 0건과 `null`/파싱 오류 구분 유지. 확인 시각 정합성 유지 |
| 첫 방문 온보딩 모달 | `site/static/js/onboarding.js` (186줄) | `open`, `close`, `finish`, `favourites` | `nexa:onboarded:v1`, `nexa:favs:v1` | `hub.js`, `today.js`, `nexa-sync.js` | `run_onboarding` | 재방문 시 재노출 금지, 스토리지 예외 복구 유지 |
| 탭 간 실시간 동기화 | `site/static/js/nexa-sync.js` (221줄) | `canonical`, `handleStorageEvent`, `refresh`, `on`, `emit` | 감시 9키 + 별칭 2키 (`nexa:codes:used:v1` 등) | `hub.js`, `today.js`, `/codes/`, `/my/`, `/calendar/`, `/silver-palace/` | `run_nexa_sync` | 읽기·알림 전용 유지(직접 쓰기 금지). 콜백 예외 격리 유지 |
| 리딤 코드 단일 데이터 소스 | `site/static/js/nexa-shared-data.js` (341줄) | `expiryInfo`, `kstParts`, `sortTime` | 활성/만료 코드 배열, `nexa:codes:used` | `/codes/`, `/my/`, `today.js` | `run_shared_data` | 수치 이중 하드코딩 금지. 시각 미공지 코드에 분 단위 카운트다운 금지 |
| 게임 랜딩 탭·체크리스트 | `site/static/js/hub-tools.js` (139줄) | `setupTabs`, `activate`, `setupChecklist`, `refresh` | `nexa:check:<storage-id>` | 멀티언어 게임 홈(`home.json`) | `run_hub_tools` | 키보드 내비게이션·해시 진입 동작 유지 |
| 전역 보조(내비·카운트다운·단축키) | `site/static/js/app.js` (95줄) | `openSearch`, `closeSearch`, `window.__MIRUI__` | DOM `[data-countdown]` 등 | `base.html`, `search.js` | `run_app` | 전역 단축키(`/`, `Esc`) 및 입력창 포커스 예외 유지 |
| 공통 스타일·테마 | `site/static/css/nexa-chrome.css`, `site/static/css/style.css` | CSS 토큰, `.nx-strip-art`, `.nx-tab`, `.today-label` | 다크/라이트 테마 변수 | 전체 페이지 및 독립 허브 | `run_ux_regressions` + 390/1280px 검수 | `1fr` 대신 `minmax(0,1fr)` 사용. `scrollWidth === clientWidth` 유지 |
| 공통 이미지 시스템(NXS v1.1.0) · 커버 슬롯 | `site/static/js/nexa-image-system.js`, `site/static/css/nexa-image-system.css`, `data/image-registry.json` | `NXS.portrait`, `NXS.media`, `NXS.coverFail`, `NXS.sweepCovers`, `NXS.hueOf`, `NXS.resolveColor`, `.cover-fallback` | `data-cover-slot`, `data-cover-name`, `data-cover-fallback`, `--cover-accent`; 레지스트리 `games[].assets[]`, `cover_slots` | 홈 카드(`build.py` `card_cover`/`pop-cover`/`tool-cover`/`qt-cover`/`onboard-thumb`), 검색 결과(`search.js` `thumbHtml`), 내 게임 카드(`hub.js` `chip()`), 허브 14종 초상 | `verify_images.py`, 390/1280px 검수, 커버 강제 실패 시나리오 | 외부 CDN·공식 이미지 무단 복제 금지. 대표 커버는 자체 제작 720×405 webp. NXS JS는 홈(`page == hub`)에서만 로드, CSS는 전 페이지 공통(018-B). `data-cover-slot`은 이미지 실패 시 `.cover-fallback` 타일로 대체 |

---

## 3. 멀티언어 게임 · 가이드 · 콘텐츠 파이프라인

| 기능명 | 담당 파일 경로 | 핵심 함수 | 관련 데이터 | 연관된 다른 기능 | 필수 테스트 | 수정 시 주의사항 |
|---|---|---|---|---|---|---|
| 멀티언어 게임 등록 | `data/registry.json`, `data/genres.json`, `data/games/<slug>/*.json` | `build.py` `Game`, `Site.build_pages` | `game_meta`, `home`, `characters`, `weapons`, `locations`, `updates`, `i18n` | 홈 카드, 검색 색인, 사이트맵 | `build.py --clean` + `check_build.py` | `registry.json`과 `genres.json` 항상 동시 수정. 3언어 누락 시 빌드 중단 |
| 캐릭터 도감 필터 | `site/static/js/characters.js` (48줄) | `apply` | `data/games/<slug>/characters.json` | `/{lang}/<slug>/characters/` | `run_characters_filter` | 필터 조합 시 빈 결과 처리 유지 |
| 피해 계산기(DPS/TTK) | `site/static/js/calculator.js` (194줄) | `readInputs`, `compute`, `render`, `renderTable` | `data/games/<slug>/weapons*.json` | `/{lang}/<slug>/tools/calculator/` | `run_calculator` | 샘플 데이터는 "샘플" 표기 유지 |
| 인터랙티브 지도 | `site/static/js/map.js` (148줄) | `load`, `save`, `toggleVisited`, `apply`, `refreshProgress` | `data/games/<slug>/locations.json`, `gmeta:ananta:visited:v1` | `/{lang}/<slug>/map/` | `run_map_filter` | 기존 저장 키 호환 유지 |
| 홈 장르 탭 필터 | `site/static/js/genre.js` (72줄) | 탭 필터 IIFE | `data/genres.json` | `/{lang}/` 홈 카드 목록 | `run_genre_filter` | 전체 탭 복귀 및 카드 수 정합성 유지 |
| 가이드·정책 페이지 | `data/guides/*.json` (25편), `data/pages.json`, `data/source-labels.json` | `build.py` `Guide`, `build_static_pages` | `data/i18n.json` | 목록·검색·sitemap·`feed.xml`·허브 가이드 카드 | `build.py --clean` + `check_build.py` | ko/en/zh-Hant 3언어 필수. `sources[].url`+`verified_at` 필수. en/zh 한글 0자 |
| 소식 수집(수동) | `scripts/fetch_updates.py` (464줄) | `fetch_steam`, `fetch_official_site`, `merge`, `run_game` | `data/games/*/updates.json`, `reports/last_run.json` | 업데이트 피드/소식 반영 | 수동 실행 후 `check_build.py` | 실패 격리·원자적 파일 교체 유지 |
| 가이드 번역 보조(수동) | `scripts/translate_guides.py` (163줄) | `collect`, `call_gemini`, `main` | `data/guides/*.json`, 환경변수 `GEMINI_API_KEY` | 다국어 가이드 | 번역 후 `check_build.py` | API 키 파일/로그 기록 금지. 기존 번역 덮어쓰기 금지 |
| OG/아이콘 생성(선택) | `scripts/make_og.py`, `scripts/nexa_mark.py` | `draw_mark`, `write_assets`, `main` | `site/static/img/*` | OG 이미지·파비콘 | 수동 실행(Pillow 필요) | 일반 빌드에는 불필요 |

---

## 4. 독립 허브 (`site/extra/`, 14종 단일 HTML)

| 분류 | 담당 파일 경로 | 주요 기능 / 연동 데이터 | 필수 테스트 | 수정 시 주의사항 |
|---|---|---|---|---|
| 플랫폼 도구 4종 | `site/extra/{codes,calendar,my,feed}/index.html` | `nexa-shared-data.js`, `nexa-sync.js`, `nexa:favs:v1`, `nexa:my:tasks:v1`, `nexa:cal:games` | `run_js_tests.py`(#11~#17) + 390/1280px 브라우저 검수 | `my`/`codes`/`calendar`에 `scrollRestoration="manual"` 재도입 금지(`skipHash` 유지). `feed` 관심 게임 합산 이슈(B-1) 참고 |
| 대형 게임 허브 | `site/extra/silver-palace/index.html` (최대 규모), `site/extra/lol/index.html`, `site/extra/tft/index.html` | 자체 인라인 CSS/JS + `{{NAV}}` (댓글 카드 없음 — P1-1) 자동 삽입. **silver-palace 는 자료를 `data/game-data/silver-palace/*.json` 에서 읽음**(`SP_DATA`/`SP_SECTION`) · `lol`은 `.lol-img-fb` CDN 실패 대체 UI 포함 | `check_build.py`(`check_game_data`) + `verify_game_data_v1.py` + `run_ux_regressions` + 390/1280px 브라우저 검수 | 인라인 JS 조작 코드 자동 테스트 공백(B-5). `lol`·`tft` 등 6개 허브는 `B-15` 스크롤 복원 결함 참고 |
| 기타 게임 허브 7종 | `site/extra/{pokemon,maplestory,arc-raiders,sts2,wuwa,genshin,starrail}/index.html` | 자체 인라인 CSS/JS/JSON + `data/apps.json`·`data/genres.json`·`data/i18n.json`·`EXTRA_APPS` | `check_build.py` (`check_extra_apps`, `check_track3`) + 390/1280px 브라우저 검수 | 새 허브 추가 시 4종 세트(`build.py` `EXTRA_APPS`, `apps.json`, `genres.json`, `i18n.json`) + `site/static/img/games/<slug>.webp` 필수 |

---

## 5. 테스트 스위트 (`tests/run_js_tests.py` 22종 + 브라우저 회귀)

| 테스트 함수 / 스크립트 | 검증 대상 | 실행 명령 |
|---|---|---|
| `run_calculator`, `run_characters_filter`, `run_map_filter`, `run_genre_filter` | 멀티언어 게임 모듈 4종 | `python3 -W error tests/run_js_tests.py` |
| `run_search_filter`, `run_search_index`, `run_search_ui` | 검색 엔진·354항목 색인·검색 UI | (상동) |
| `run_hub_personal`, `run_visit_recorder`, `run_analytics` | 홈 개인화·방문 기록·행동 집계 | (상동) |
| `run_nexa_sync`, `run_shared_data`, `run_today`, `run_onboarding`, `run_hub_tools`, `run_app` | 공통 JS 핵심 회귀 6종 | (상동) |
| `run_ux_regressions`, `run_hub_scroll_restoration` | 다국어 즐겨찾기·모바일 칩·Today 줄바꿈·LoL 대체 UI·허브 9종(`my`/`codes`/`calendar` + 6개 게임 허브) 스크롤/탭 회귀 | (상동) |
| `tests/test_hub_scroll_browser.py` | 6개 독립 허브 × 360·390·1280px 실브라우저 스크롤·탭·해시·`localStorage` 회귀 (Playwright) | `python3 tests/test_hub_scroll_browser.py` |
| `run_game_data_v1` (`run_js_tests.py` 내부) | 게임 자료 번들(quickjs) — 로스터·보스 표·임무 건수, 게임별 키 분리, 번들==SSOT, 허브 무하드코딩 | `python3 -W error tests/run_js_tests.py` |
| `tests/verify_game_data_v1.py` | 자료 정합성+음성 테스트 11종 · 보스 표 행 id·속성 ↔ `bosses.json` · 번들 최신성 · 문장 숫자 ↔ SSOT · 저장 키 존재 (빌드 후 실행) | `python3 tests/verify_game_data_v1.py` |

---

## 6. 작업 유형별 바로 열기 (최소 파일 경로)

- **리딤 코드 추가/만료 수정**: `site/static/js/nexa-shared-data.js` → `build.py --clean` → `check_build.py` + `run_js_tests.py`
- **게임 자료 수정(캐릭터·보스·임무·확정 수치)**: `data/game-data/<slug>/*.json` → `build.py --clean` → `check_build.py` + `verify_game_data_v1.py` (허브 HTML 에 값을 쓰지 않음)
- **가이드 1편 추가**: `data/guides/<slug>.json` (+ 허브 카드 연동 시 해당 `site/extra/<slug>/index.html`) → `build.py --clean` → `check_build.py`
- **다국어 UI 문구 수정**: `data/i18n.json` (또는 `data/games/<slug>/i18n.json`) → `build.py --clean` → `check_build.py`
- **모바일 레이아웃·헤더 수정**: `site/static/css/nexa-chrome.css`, `site/static/css/style.css` → `build.py --clean` → `run_js_tests.py` + 390/1280px 브라우저 검수
- **게임 이미지·카드 슬롯 수정**: `scripts/build.py`(`card_cover`·`cover_fallback`·`cover_img`·`fav_button`·`tools_section`·`quick_panel`) → `site/static/js/nexa-image-system.js`/`.css` → `data/image-registry.json` → `build.py --clean` → `check_build.py` + `verify_images.py` + 커버 강제 실패 검증
- **신규 독립 허브 추가**: `site/extra/<slug>/index.html` + `scripts/build.py`(`EXTRA_APPS`) + `data/apps.json` + `data/genres.json` + `data/i18n.json` + `site/static/img/games/<slug>.webp`
- **신규 멀티언어 게임 추가**: `data/games/<slug>/game_meta.json` + `data/registry.json` + `data/genres.json` (+ 선택 모듈 JSON)
