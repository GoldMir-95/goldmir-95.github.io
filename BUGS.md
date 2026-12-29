# BUGS.md — 알려진 이슈 · 함정 · 손대면 안 되는 것

## 2026-12-29 · 211-B 메모

- **[주의] 재료 도구 중복**: 211-B 신규 도구와 기존 b069 보유 재료(`#b069-inv`)·b071 첫 재료 추천이 공존한다. 저장 키 `nexa:tft:inv:v1`는 공유하지만 b069에 storage 리스너가 없어 같은 탭 내 개수 변경이 b069 화면에 즉시 반영되지 않을 수 있다. 후속 통합 시 한 진입점으로 합치고 회귀 테스트를 함께 옮길 것.
- **[주의] TIERQ 브랜드**: TFT 페이지 구 브랜드 잔존은 210-A 범위라 211-B에서 건드리지 않았고 `tests/211b`에 xfail로 명시했다.

## 2026-12-26 · LoL 솔로 스크린샷 문제 수정·배포

- 원인: 포지션 비율 소스(championrates)에 CORS 헤더가 없어 브라우저 조회가 막혔고, 폴백이 편집 추천 9명씩(탑은 키 없음 0명)만 분류해 승률·픽률·밴률·비율이 전부 빈칸, 추천순이 사실상 가나다순이었다.
- 수정: 비율 내장본 `site/static/js/lol-solo-data.js`(sync_lol_meta.py가 스냅샷과 함께 생성)로 즉시 렌더, 포지션 분류 플레이 비율 0.5% 이상(탑47·정글46·미드39·원딜25·서폿36), 정렬 플레이 비율순/이름순, 표에서 승률·픽률·밴률·등급 빈칸 열 제거(실측 탑 TOP10은 상세에서만), 편집 추천 배지는 이름 옆 표기, 패치 표기 26.24 환산.
- 검증: build/check 오류0·경고0, JS 전체, verify_images 0·0, tests/lol_solo 4종, 헤드리스 크로미엄 1280·390 스크린샷 검수(카운트·정렬·빈칸 없음 확인, 아이콘은 헤드리스 네트워크 차단으로 플레이스홀더).

## 2026-12-26 · LoL 솔로 개편 메모

- **[주의] 포지션 픽 비율 패치**: 공개 소스 rates_patch가 Data Dragon보다 늦을 수 있어 화면에 패치를 함께 표기한다. 승률·픽률·밴률 실측은 탑 TOP10만 존재 — 전 포지션 실측은 Riot API 키/표본 수집이 필요해 미포함.
- **[해결] 상세 모달 겹침**: 스플래시 위 제목 절대배치 제거(lol-solo.css 오버라이드).

## 2026-12-26 · 최신 통합 메모

- **[해결] #266 TS 오류**: missions og-meta 상대경로 1단계 부족 + LfgBoardClient React KeyboardEvent 섀도잉. prototypes 밖 import는 `nextjs-app/src/lib|components` 이관으로 제거, overlay JSON은 `turbopack.root`=저장소 루트 필요.
- **[주의] ANANTA 허브**: `site/extra/ananta/`는 EXTRA_APPS 예약이라 빌드·sitemap 미편입이 정상(147-A 가드). 편입 조건 충족 전 등록 금지.

## 2026-12-26 · 122-B 메모

- **[미검증] 실브라우저 360/390/1280**: playwright 미설치로 스크린샷 검수 못 함. 병합 전 전술 맵·LoL 3택 3열·가이드 sticky 목차 확인 필요.
- **[주의] 포켓몬 선물 카드**: 공용 코드 `active`에서 `g=pokemon`·미만료만 표시한다. 마감일이 지나면 카드가 자동으로 숨겨지므로 테스트는 특정 코드 존재를 단언하지 않는다.

## 2026-12-25 · 119-B 메모

- **[해결] 모바일 즐겨찾기 40px**: 44px로 복원. **[미검증] 실브라우저 360/390/1280**.

## 2026-12-24 · 104-B 홈 압축 메모

- **[해결] 홈 도구 7번째 타일·배지 겹침**: 리딤 코드 타일과 모노그램/예정 배지를 제거해 도구 6개·카드 상단 겹침 해소. 리딤 코드는 헤더 링크로 접근 유지.
- **[미검증] 실브라우저 360/390**: playwright 미설치로 스크린샷 검수 못 함. 병합 전 확인 필요.

## 2026-12-24 · 099-C 스크린샷 검수 수정 3건 · 신규 쿠폰 대기 메모

- **[해결] `#maple-data` 패치 키 불일치**: `patch.ver` 대신 `patch.current`를 사용해 `.tc-meta`에 빈 `패치 ` 표기가 나오지 않게 수정(`1.2.422(4)` 출력, `tests/099c` 회귀 검증 추가).
- **[해결] `#lol-data` `dataChecked` dict 원문 노출**: `str(lol_data.get("dataChecked"))`가 Python dict 전체를 `.tc-meta`에 출력하던 문제를 `date`/`patch` 추출로 수정(`패치 26.24 (16.24.1) · 허브 확인 2026-12-15`, `tests/099c`에서 `{'date':` 금지 단언 추가).
- **[해결] 모바일 390px 검색창 placeholder 잘림**: `.tc-grow`를 `<=640px`에서 `flex: 1 1 100%`로 전환해 `예: 진 힐라, 루시드, 하드` 전폭 표시.
- **[후속 데이터 대기]** `docs/099a-next-seo-data.md` 감사 결과 스타레일 신규 공식 코드 **`STARRAILZZERO`**(HoYoLAB `47913275`)가 `nexa-shared-data.js`에 미반영 상태 — 이번 `099-C` 범위에서는 건드리지 않았으며 다음 데이터 갱신 사이클에서 승인 후 반영.

## 2026-12-23 · 098-C TFT 아이템 열 겹침 해결 + 장문 밀도 조사 기록

- **[해결] TFT 데스크톱 `.dk-items` ↔ `.dk-stats` 겹침**: `92px` 고정 폭에 아이콘 3개(`28px×3`+간격+좌패딩 `10px`+`.dk-ct` 배지 `~106px`)가 들어가 `평균 등수` 와 겹쳤다 → `118px` 확보 + `<=1200px` 2줄 카드 전환으로 해결(Playwright 전 행 최소 간격 `10px`).
- **[기존 실패 참고]** `tests/087b/test_hubs_087b.py` `#tab-aug` 문구 1건과 `tests/070b/test_lol_tft_070b.py` `window.m1aJump` 스텁 누락 1건은 `41b784b` 기준선부터 동일.
- **[후속 UX 정리 후보(전 사이트 스캔)]** 겹침 0건 확인. 세로 스크롤(`1280` / `390`): `/codes/` `10,842 / 13,608px` · `/lol/` `9,706 / 13,220px` · `/tft/item-combiner/` `7,899 / 13,094px` · `/starrail/` `6,779 / 14,018px` · `/wuwa/` `6,118 / 11,406px` · `/genshin/` `5,759 / 11,533px` · `/maplestory/` `4,253 / 8,068px` (서브탭/접기 정리 후보).

## 2026-12-23 · 095-B 쿠폰 등록 플래그 함정

- build.py 훅이 _coupon_pages_registered를 먼저 세우면 register_coupon_pages가 빈 목록을 반환해
  쿠폰 3종·sitemap·검색·허브 링크가 조용히 사라진다. 빈 레코드는 이제 빌드 중단으로 드러난다.
## 2026-12-23 · 095-A 쿠폰 데이터·테스트 함정

- `tests/verify_codes_b19.py`의 `inline_script()`는 `/codes/` 인라인 스크립트가 2개(083 보조 `co-top` 포함)가 되며 깨졌다. `len(picked) != 1`을 다시 요구하지 말고 `(function ()` 중 가장 긴 스크립트를 고르되 10,000자 미만이면 실패시킨다.
- `verify_codes_b19.py`의 UI 어서션은 085-A 개편 이후 구조를 따른다: 미터 `#rail-meter-txt`(활성 사용 완료 %), 미사용 집계 `#state-counts`/`#kpi-unused`, `#active-count`는 범위가 있을 때만 표시. `meter-txt`(없는 id)는 JS 예외를 낸다.
- `nexa-shared-data.js`의 `ACTIVE`/`EXPIRED`는 한 줄에 JSON 하나 형식이다(마지막 줄 쉼표 유무 혼재). 파싱·수정 시 줄 단위로 다루고 `VERIFIED_AT`(전체 점검 시각)와 개별 `note`의 확인일(12-23)은 구분한다.
- 공식 확인 코드의 `src`는 `/codes/`의 `isOfficialCodeUrl()`(hoyoverse.com·hoyolab.com·kurogames.com·elementagames.com 등 + `game.naver.com/lounge/WutheringWaves`)만 '공식 링크'로 표시된다. x.com 게시물은 공식 근거 메모로만 적고 `src`는 공식 교환 페이지(`?code=`)를 쓴다.
- `GENSHINGIFT`는 오래 알려진 상시 코드지만 Genshin Wiki 기록상 2026-05-20 사용 한도 도달로 만료다. 되돌리지 말 것. 스타레일 `7B4VU9SSYEVT`·`AEONAHA`는 12-22 추적기 만료 분류다.
- `data/apps.json` updated와 `VERIFIED_AT`는 `tests/run_js_tests.py`·기존 정적 테스트가 값으로 고정한다(앱 updated는 2026-12-20/21, 전체 점검 시각은 2026-12-21 16:00 KST). 날짜만 바꾸면 CSS/JS 테스트가 깨진다.
- `dist/**`는 추적되고 있지만 최근 PR 커밋에는 넣지 않는다. `build.py --clean` 실행 후 `git checkout -- dist`로 원복한다.
- `data/game-data/`에는 silver-palace만 있다. 명조·스타레일·메이플 최신성 문구는 `site/extra/{wuwa,starrail,maplestory}/index.html`(정적 마크업 + phase069 루틴)과 `data/i18n.json`의 `hub.*.release`에 있다.

## 2026-12-23 · GA4 조회 중복 방지

config만으로 자동 조회가 억제되지 않아 수동 조회와 겹쳤습니다. 초기화 전 set을 유지하고 collect에서 페이지당 page_view 한 건인지 검사합니다.
## 2026-12-23 · 094-B 도구 페이지 함정

- published 도구 선언에 `content`가 없거나 renderer가 허용 목록 밖이면 빌드가 중단된다(의도된 게이트).
  더미 선언(check_build·tests/090)도 content를 붙여야 한다.
- TFT 사용처는 독립 페이지가 **유닛 수 + 덱 수**로 고정했다. 허브 계산기/매트릭스의 칸 수 표기와
  숫자가 다를 수 있다(예: 가고일 돌갑옷 유닛 11·덱 10·칸 12). 허브 라벨 통일은 후속 작업.
- 원신 허브 정적 달빛·별빛 표와 `genshin-data.lunar_stellar`는 두 곳에 있다. check_build가 이름 대조로
  어긋남을 잡지만, 내용을 고칠 때는 양쪽을 같이 고쳐야 한다.
- 쿠폰 모듈(`scripts/coupon_pages.py`)이 생기면 빌더가 `register_coupon_pages(site)`를 1회 호출한다.
  모듈 import/실행 오류는 빌드를 멈춘다(숨기지 않음). 렌더러는 `site.tool_content_renderers["redeem-codes"]`에 등록.
- 실브라우저 390/1280 검수 미실행 상태로 공개 전환됐다. 배포 전 확인 필요(오버플로·콘솔·대표 입력).
## 2026-12-23 · 094-A 쿠폰 전용 리딤코드 페이지 함정

- `register_coupon_pages(site)` 는 `site.build_sitemap`·`build_extra`·`search_index` 를 감싸는 방식이라, 반드시 `DIST.mkdir`(clean) 뒤 `build_pages()` 전에 1회 호출해야 한다. 페이지 렌더는 `build_sitemap` 호출 시점에도 멱등 재렌더한다.
- 통합 시 `check_build.py` 를 같이 고쳐야 한다: `check_sitemap` 은 기대 개수 = `pages + extra_apps + tool_pages` 고정이고 `check_expected` 는 예상 HTML 밖 파일을 경고한다. `coupon_page_records(site)` 의 3개 URL·`html_rel` 을 각각 기대 목록에 더하면 오류·경고 0 이 된다(임시 연결로 확인).
- `site/extra/codes/<game>/index.html` 정적 파일을 두면 안 된다. `build_extra` 가 그대로 복사해 모듈이 만든 페이지와 덮어쓰기 경합한다 — 페이지는 `site/templates/coupon-page.html` + `scripts/coupon_pages.py` 로만 만든다.
- `nexa-shared-data.js` 의 `var ACTIVE = [...]`·`var EXPIRED = [...]` 는 JSON 리터럴이어야 `load_shared_data()` 가 읽는다(현재 형식). 작은따옴표·주석을 도입하면 모듈이 ValueError 로 멈춘다(조용히 넘기지 않음).
- 쿠폰 템플릿에서 공용 `.nx-lede` 를 쓰면 `nexa-chrome.css` 의 3줄 말줄임(`-webkit-line-clamp`)에 걸린다 → `.cp-lede` 를 따로 쓴다.
- 쿠폰 페이지 e2e 는 `navigator.clipboard` 차단을 `Object.defineProperty` 로 덮은 뒤 `reload` 로 복구한다. 같은 페이지에서 계속 복사 테스트를 하지 말 것.
- 데이터 검증 리포트: `'공식 확인'` 으로 분류된 코드 중 공식 도메인 URL·‘공식’ 표기가 함께 확인되지 않는 코드 17건(원신 9·명조 1·스타레일 7). 공용 데이터 분류 규칙·표시는 그대로 따르고 코드는 수정하지 않았다.
- 보존: 기존 `/codes/` 필터·`?game=` 딥링크·`nexa:codes:used`·`nexa:codes:reportedExpired` 키, `build.py`·`check_build.py`·`data/tool-pages.json`·`dist/**`(무커밋), GA4·워크플로·공통 통계 JS.

## 2026-12-23 · P1 서비스 출시 기반 함정

- `data/tool-pages.json` 에 published 항목을 넣으면 `title`·`description` 이 사이트 전체에서 고유해야 한다(`check_seo_uniqueness`). 허브 내부링크가 `extra_seo_links()` 를 통해 들어가므로 별도 링크를 또 넣으면 중복이다.
- 독립 도구 페이지는 `lang` 단일 언어라 `hreflang` 이 `lang + x-default` 2줄이다. `render_page(hreflang=...)` 를 쓰지 않고 기본 3언어 hreflang 을 내보내면 없는 언어 페이지를 가리키게 된다.
- `brandify()` 는 `(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])` 경계 규칙으로 `NEXA_CODES` 같은 식별자를 보존한다. 이 규칙을 느슨하게 바꾸면 JS 전역 이름이 깨진다. `site_name == "NEXA"` 이면 무치환(결정적 빌드).
- AdSense 가드 호스트는 `config.site_origin` 에서 파생한다. 도메인을 바꾸면 `tests/089`·e2e 의 `goldmir-95.github.io` 기대값도 함께 갱신해야 한다(현재는 같은 값이어야 통과).
- `site/extra/{codes,calendar,feed,my}` 원본에 아직 `.nx-comments-foot` CSS 가 남아 있지만(뮤즈 소유 파일 무수정) 빌드가 `strip_dead_comments_css()` 로 결과물에서 제거한다. 원본을 직접 정리하면 이 함수와 무관하게 된다.
- `chrome.js` 분석은 `window.__NEXA_PV_SENT__` 로 문서당 page_view 1회만 보낸다. 테스트 sandbox 는 매번 새 context 라 문제없지만, 같은 window 에서 재평가하는 테스트는 page_view 가 1회인 것을 기대해야 한다.

## 2026-12-23 · GTA 6 허브 정리 함정

- `body[data-game="gta-6"][data-page="home"]` 스코프 없이 `.g6-*`나 공통 클래스(`.nx-strip`, `.nx-kpis` 등)를 고치면 아난타 허브·테스트가 깨진다. `gta6-hub.css`는 gta-6 홈에서만 로드(`PAGE_CSS`)되고 모든 규칙이 body 스코프다.
- 라이트 테마에서 `html[data-theme="light"]`의 `:root`(--accent)와 `theme_css()`의 `:root{--accent:#a855f7}`가 충돌해 gta-6만 빨간 강조색이 됐다. 해결은 `body[...]`에 `--accent/--gold`를 직접 선언(상속값을 body 선언으로 덮음). `:root`만 만지면 `html[data-theme=light]`가 이기니 주의.
- 모바일(≤640px·coarse)에서는 `nexa-chrome.css`의 `nav a { min-height: 44px !important }`가 걸려 브레드크럼 링크 높이가 44px다(터치 타깃 정책). 한 줄 검증은 높이가 아니라 자식 top 정렬로 할 것.
- `home.json`의 `kpis`·i18n의 `home.title/home.sub/home.kicker`(긴 슬로건)는 gta-6 커스텀 경로에서 쓰지 않는다. 다시 공용 `game_home_body`로 돌리면 슬로건·중복 KPI가 되살아난다.
- 보존: 076 A안 로고·파비콘, 074-E 다크 홈, `.github/workflows/*`, 아난타 허브(`nx-strip`·`nx-seg`), gta-6 FAQ JSON-LD.

## 2026-12-23 · 083 404 언어 크롬·검색 오버레이·/codes/ 맨 위로·코드 복사 함정

- 404 언어 치환 스크립트는 반드시 `render_page(..., scripts=lang_script)`(문서 끝, defer 스크립트 **앞**)에서 실행해야 한다. `body` 안 `<main>`에서 바로 실행하면 아직 파싱되지 않은 footer·overlay를 못 찾고, DOMContentLoaded로 미루면 `search.js`가 영문 data-label을 먼저 읽는다. 082 static test가 `path.indexOf("/ko/") === 0 ? "ko"` 문자열을 검사하므로 이 식은 그대로 둔다.
- 404 `<template data-nf-variant>` 안에는 헤더·skip·푸터·오버레이·맨 위로 버튼만 넣는다(본문 nf-*·h1은 하나만 유지해야 082/073-F 테스트의 단일 `<h1>` 검사가 통과).
- 검색 오버레이 활성 행 규칙은 `body[data-page] .search-overlay .quick-result.is-active`로 둔다. `.search-overlay .quick-result.is-active`만 쓰면 허브(404 포함) `nexa-home-dark.css`의 `body[data-page="hub"] .quick-result.is-active { background:#1D2334 }`가 뒤에서 이겨 프리즘 배경이 사라진다.
- 390px 오버레이 칩 `.quick-chip-wrap`에 `max-width:100%`와 `.quick-chip { min-width:0; white-space:normal }`이 없으면 44px 핀·삭제 버튼을 붙인 순간 패널을 가로로 넘친다.
- `/codes/` 전용 맨 위로 버튼은 `class="nx-back-top codes-top"`을 둔다. `.nx-back-top` 존재로 `chrome.js`가 중복 주입하지 않고, 081 프리즘 스타일을 그대로 상속한다. 인라인 `<style>`이 `nexa-chrome.css`보다 먼저 로드되므로 위치 오버라이드는 `.codes-top.nx-back-top`(특이도 0,2,0)로 써야 이긴다. 토스트/복귀 배너와 겹침 방지 오프셋(116/230px)을 빼면 390px에서 겹친다.
- 코드 복사 버튼은 `document.addEventListener("click")`가 아니라 각 버튼에만 리스너를 붙인다(081과 같은 이유: `run_js_tests.py` 스텁의 document click 덮어쓰기 방지). `pre`에 `padding-top` 여백이 없으면 390px에서 버튼이 첫 줄 코드를 가린다.
- 보존: 076 A안 로고·파비콘, 074-E 다크 홈 4섹션, 077~082 기능, 만료 확정 코드 2종(`AZHGG7H2ZQZS`, `2BJ64QRZ7RT8`), `.github/workflows/*`.

## 2026-12-22 · 082 홈 리딤 뱃지·독 활성·404·접근성 함정

- 074-E `tests/run_js_tests.py` 회귀는 홈 HTML의 `class="nh-tool"`(정확히 이 문자열) 개수 = 6을 기대한다. 082의 `'리딤 코드'` 타일은 `class="nh-tool nh-tool--codes"`(전체 폭, `grid-column: 1/-1`)로 두어 6개 게임 도구 카운트를 깨지 않는다 — 클래스를 `class="nh-tool"`로 바꾸면 074-E 테스트가 실패한다.
- 홈 미사용 뱃지 수는 `NEXA_CODES.summarize(used, now, "all", reported).eligible`(공식 확인 기준 미사용, `/codes/` KPI·`/my/` 와 같은 값)을 쓴다. `unused`(제보·미검증 포함)로 바꾸면 `/codes/` 수치와 달라진다. 홈은 `nexa-shared-data.js`를 `hub.js`보다 먼저 로드해야 한다.
- `nexa-sync.js` `WATCHED` 9키는 테스트 고정 — `nexa:codes:reportedExpired`는 홈·`/my/`처럼 `window.addEventListener("storage")`로 직접 받는다.
- `.nh-tool-badge`는 `display:inline-flex`라 `[hidden]`이면 UA `display:none`을 덮는다. `body[data-page="hub"] .nh-tool-badge[hidden] { display: none; }` 규칙을 빼면 초기 숨김이 깨진다.
- `#of-dock` 활성 스타일은 `nexa-oneflow.css` 082 블록이 080 블록 뒤에서 `border-top-color: var(--nx-prism-ring)`·`color: var(--nx-prism-ink)`로 덮는다. `min-height: 54px`·2px `border-top`·5열 그리드는 건드리지 않는다(모바일 실제 높이는 nexa-chrome `nav a { min-height: 44px !important }`로 48px대). `.is-active`와 `aria-current="page"` 둘 다 같은 표시여야 한다.
- 404는 `render_page(page="hub")`라 `nexa-home-dark.css`(082 `.nf-*` 포함)를 함께 쓴다. 073-F 테스트가 `href="/lol/"` 등 인기 허브 링크·`href="/ko/guides/"`·`href="/en/ananta/"`·`data-notfound-lang` 3개·`<h1>` 1개·`noindex,follow`를 검사하므로 링크·단일 h1을 깨지 않는다.
- 푸터 게임 링크는 모바일에서 한 줄 가로 스크롤(`overflow-x:auto`)이다. `.footer-games-wrap/.footer-games`의 `min-width: 0`을 빼면 UL이 내용 폭(1000px+)으로 커져 390px에서 페이지 밖으로 잘린다.
- 보존: 076 A안 로고/파비콘, 074-E 다크 홈 4섹션, 077~081 기능, 만료 확정 코드 2종(`AZHGG7H2ZQZS`, `2BJ64QRZ7RT8`), `.github/workflows/*`.

## 2026-12-22 · 081 허브 복사 피드백·진행률 바·모바일 표 함정

- `chrome.js` 081 복사 피드백 리스너는 **`document.documentElement`**에 붙인다. `document.addEventListener("click", ...)`로 바꾸면 `tests/run_js_tests.py`의 분석 스텁(`document.addEventListener`가 타입별 단일 핸들러 덮어쓰기)에서 즐겨찾기 집계가 깨진다. 허브 코드 목록은 DOMContentLoaded 이후에 그려지므로 로드 시점 `querySelector` 가드로 리스너 설치를 건너뛰지 말 것.
- 허브 390px에서 리딤코드는 `.gi-code-main b` 등이 `text-overflow: ellipsis`라 `TSARITSASCALLTOARMS` 같은 긴 코드가 잘렸다. 081의 `@media(max-width:640px)` 줄바꿈 규칙(`text-overflow: clip; word-break: break-all`)을 되돌리지 말 것.
- 실버 팰리스는 탭이 7개 — 390px에서 `.nx-tab small` 숨김만으로는 54px 넘쳤다. `html[data-nxs-game="silver-palace"] .nx-tab { white-space: normal }` 두 줄 규칙이 있어야 탭 잘림이 0이 된다. `.db-add/.db-own`의 44px 터치 영역을 되돌리면 24px/21px가 된다(보이는 알약은 ::before 26px).
- 가이드 `.prose table.data`는 062 모바일 규칙(`table-layout:fixed; .table-wrap{overflow-x:hidden}`)을 081의 `@media(max-width:620px)` 규칙이 뒤에서 덮는다(nexa-chrome.css가 style.css 뒤 로드). 순서를 되돌리면 5~6열 표가 61~73px로 찌그러진다.
- 진행률 바는 `body[data-page="guide"]`에만 — 홈/도구 페이지에 생기면 080·079 레이아웃 검사에 오탐이 난다. 076 로고, 074-E 다크 홈, 077 `?code=`, 078/079 기능, 만료 확정 코드 2종(`AZHGG7H2ZQZS`, `2BJ64QRZ7RT8`)은 보존.

## 2026-12-22 · 080 프리즘 토큰·MY 만료 제보·피드 390px 함정

- `/my/`의 코드 집계는 반드시 `state.codesReported`(=`nexa:codes:reportedExpired`, `NEXA_CODES.loadReportedExpired()`)를 `getEligibleCodes/getCodesByStatus/unusedList/summarize`에 넘겨야 `/codes/`의 `만료됨` 제보와 수치가 같아진다. `summarize(used, now, gameFilter, reportedMap)`·`getEligibleCodes(used, now, reportedMap)`의 인자를 빠뜨리면 MY만 숫자가 크게 남는다. `NexaSync` `WATCHED` 9키는 테스트 고정이므로 reported 키는 `window.addEventListener("storage")`로 직접 받는다.
- `/codes/` 빈 상태 버튼처럼 빈 문자열 속성(`data-x`)을 `getAttribute` 불리언으로 판정하지 말 것 — `data-co-reset-filter="1"`처럼 값을 둔다.
- `/feed/` 054 블록의 `@media (max-width:640px) { .fd { grid-template-columns:54px ... } }`가 앞선 `@media (max-width:520px)` 1열 규칙을 덮어써 390px에서 날짜 기둥(54px)이 배지·제목 위로 넘쳤다. 080에서 `@media (max-width:520px)` 1열 규칙을 파일 끝에 다시 두어 해결 — 같은 순서를 되돌리지 말 것.
- 프리즘 라이트 토큰(`--nx-prism-cyan: #0C4A6E`)은 프리즘 틴트 배경(약 #bdcdf0) 위 AA 4.5:1(5.9)을 지키는 값이다. `#0369A1`로 되돌리면 틴트 위 소형 글자가 3.7:1로 떨어진다. `#38BDF8`은 다크 전용.
- 076 A안 로고·파비콘 파일, 074-E 다크 홈 4섹션, 077 `?code=` 딥링크, 078/079 기능은 그대로 보존한다.

## 2026-12-22 · 079 만료 제보·단축키·탭 함정

- `nexa:codes:reportedExpired`(만료됨 제보, 로컬)는 `nexa:codes:used`(사용 완료)와 반드시 분리한다. 합치면 사용 기록·사용률·MY 집계가 오염된다. 만료 제보 코드는 `splitCodes/summarize/getEligibleCodes(..., reportedMap)` 로 활성 목록·미사용 집계에서 빼고 만료 목록으로 보낸다(초기 데이터의 ACTIVE 코드를 직접 지우지 않는다).
- 원신 `AZHGG7H2ZQZS`·`2BJ64QRZ7RT8` 은 2026-12-22 사용자 실측으로 만료 확정(`EXPIRED`, `s:"dead"`)이다. 다시 ACTIVE 로 올리지 말 것. 반대로 사용자가 “이미 사용됨”을 본 13개 코드(계정당 1회 제한)는 만료로 내리지 않는다.
- `CODE_DATA.getEligibleCodes()` 는 `{code, info, status}` 래퍼 배열을 돌려준다. `.filter(matchesGame)` 처럼 래퍼를 직접 넘기면 게임 스코프에서 항상 빈 배열이 된다 — `x.code` 로 필터해야 한다(079에서 수정).
- `search.js` 의 `<input type="search">` Esc 는 브라우저 기본 ‘값 지우기’가 input 이벤트를 일으켜 방금 닫은 패널을 다시 연다. 패널을 닫을 때는 `event.preventDefault()` 를 반드시 둔다.
- 061-B 글자 하한 검사(`run_js_tests.py`)가 `font-size < 11.5px` 를 실패로 본다. 새 CSS 는 11.5px 이상만 쓴다(079의 10.5px·11px 표기는 제거됨). NexaSync `WATCHED` 키 수(9키)도 테스트가 고정하므로 새 키는 브라우저 `storage` 이벤트로 직접 받는다.

## 2026-12-22 · 078 캘린더 카운트다운·실버 쿠폰 만료 함정

- `/calendar/`의 `upcomingEvents()`는 반드시 `nextActionMs`(진행 중=종료, 시작 전=시작)로 정렬해야 한다. 시작 시각 정렬로 되돌리면 이미 진행 중인 다일 일정의 `종료 D-9`가 진짜 `D-1` 일정보다 `다음 일정` 앞에 올라간다.
- 캘린더 회귀 테스트는 `종료 D-n`·`오늘 종료` 문자열을 기대한다. 진행 중 일정의 `eventDdayText`를 바꾸지 말고, 단일 시점 일정만 `eventCountdownText`의 유형 명사(만료/마감/종료/시작)를 입힌다.
- 실버 팰리스 쿠폰 `SILVERPALACE1214`(만료 2026-12-22 00:59)은 만료 시 `applyCouponExpiry`가 `[data-coupon-redeem]` 링크를 숨겨야 한다(href 제거 + display none). 정적 링크만 남기면 만료 쿠폰에 교환 버튼이 노출된다.
- 073-E 테스트는 `applyCouponExpiry` 함수 소스만 잘라 node 로 실행한다. 이 함수와 `(function scheduleCouponExpiry` 사이에 새 top-level 코드를 넣지 말 것.

## 2026-12-22 · 077 리딤코드 공식 교환 URL 함정

- 스타레일 공식 교환 페이지는 **언어 경로 없는 `https://hsr.hoyoverse.com/gift`** 만 살아 있다(2026-12-22 확인). `https://hsr.hoyoverse.com/ko/gift` 는 `/ko-kr/gift` 로 리다이렉트 후 404, `/en-us/gift` 도 404. 되돌리면 공식 교환 버튼이 깨진다.
- 원신은 `genshin.hoyoverse.com/ko/gift`·`/en/gift`·`/zh-tw/gift` 에서 `?code=` 자동입력이 동작한다. `/zh-hant/gift` 는 존재하지 않는 경로(영문 홈으로 이동).
- 실버 팰리스는 `silverpalace.elementagames.com/special/gift/?code=` 로 입력칸이 채워지고(대문자 자동 변환), 명조·포켓몬 챔피언스는 웹 교환 페이지가 없어 `?code=` 를 붙이면 안 된다.

## 2026-12-20 · 050 ARC 허브에서 확인한 남은 항목

- 무기 자체 무게는 현재 위키 표 데이터에 없어 표시하지 않는다(Rascal 4.0·Hullcracker 7.0만 note에 있어 일관성 위해 제외). 전 무기 무게 출처를 확인하면 핵심 스펙에 추가할 것.
- 050 변경분 실브라우저(390/1280) 육안·콘솔 미검증: 무기 행 높이 증가, 빠른 진입 카드 2열, 가이드 앵커 스크롤 위치는 배포 전 확인 필요.

## 2026-12-20 · 047 통합에서 확인한 남은 항목

- 원신 사전 렌더링 섹션·홈 카드 메타가 i18n `hub.genshin.release` 기준 "버전 7.2 기준"인데 허브 히어로는 "Ver 7.3" — i18n 단일 소스가 낡았다. 데이터 신선도 담당에서 함께 갱신 필요(047-A 관찰, 본 범위에서 수정 안 함).
- 스타레일 쿠폰 공용 데이터↔허브 자체 목록 불일치 후속 확인이 남아 있다(공식 출처 대조 전 단정 금지).
- 성능 잔여: NXS.portrait/media 동기 호출 7허브(genshin·maplestory·pokemon·silver-palace·starrail·tft·wuwa)는 `nexa-image-system.js` 블로킹 유지, silver-palace 데이터 번들 약 99KB·`nexa-shared-data.js` 43,874B도 인라인 동기 의존이라 지연 로딩 보류 — 초기화 구조 변경이 필요한 별도 과제.
- 047 변경분 실브라우저(390/1280) 육안·콘솔·네트워크 타이밍 미검증: 홈 칩 페이드 잘림, ARC 아이콘 스왑 레이아웃 흔들림, 사전 렌더링 카드 간격은 배포 전 확인 필요.

## 2026-12-18 통합 릴리스 #37

파티 저장·코드 초기화 수정의 회귀 검사는 tests/034a 및 tests/e2e/034c에서 확인합니다. 외부 광고와 댓글 요청이 차단되면 브라우저 콘솔 검사가 실패할 수 있습니다. 격리 검사 결과와 외부 의존성 검사를 구분하세요. 실제 모바일 IME와 원신 지역별 초기화 시간은 추가 점검 대상입니다.

## 2026-12-18 게임 허브 점검

12/16이 지난 뒤에도 원신 기원 공백과 개방 타이머가 남던 문제, 홈 활성 코드 37개 고정 표기 제거. check_build에 고정 문구 회귀 검사 추가.

## 2026-12-18 TFT

TFT 이전 패치를 현재로 오인하는 카드와 공통 재료 타일 수정. 390/1280px 조합 계산 확인. CDN 차단 시 글자 타일 유지.

## 2026-12-18 · #20 홈 인라인 검색

상위 .hero의 overflow:hidden 때문에 검색 결과가 잘렸습니다. 인라인 패널이 열린 동안만 overflow와 쌓임 순서를 변경합니다. 원신 첫·마지막 링크, 게임 검색 후 끝까지 스크롤, Esc 및 오버레이를 검증했습니다.

## 2026-12-18 · #25 모바일 첫 화면

ARC 비교 버튼의 Enter가 상위 행 상세를 열던 문제를 수정했다. 회귀 확인은 Anvil 검색 후 비교 버튼에 포커스를 두고 Enter를 눌러 비교 표에 추가되는지 검사한다.

마지막 확인: 2026-12-18 11:20 KST. 여기 적힌 것은 코드·라이브·git 상태를 직접 확인한 사실입니다.
"검증 필요"라고 적힌 항목은 아직 재현·수정하지 않은 **후보** 입니다.

---

## 0. 먼저 읽기 — 손대면 사이트가 깨지는 것

| 하지 말 것 | 이유 | 대신 |
|---|---|---|
| `dist/` 안의 HTML/CSS/JS 직접 수정 | 다음 `build.py --clean` 에서 전부 사라짐. `dist/` 는 산출물 | 원본(`data/`, `site/`, `scripts/`)을 고치고 다시 빌드 |
| `main`(`5ca217a`)에 직접 push·변경 | `main` 은 **롤백 기준 아카이브**(`5ca217a` 빌드 결과물)다. 소스나 낡은 dist를 올리면 복구 수단이 사라진다. 현재 Pages는 `workflow` 모드라 `main` push로는 배포되지도 않는다 | `source` 에만 반영 → Actions가 배포. `main` 은 그대로 보존 |
| `https://github.com/GoldMir-95/Partner.git`(`origin` 별칭)으로 push | 레거시 저장소. `/Partner/` 서브패스 기준 구버전이 되살아남 | 작업 전 `git remote -v`로 URL 확인 — `https://github.com/GoldMir-95/goldmir-95.github.io.git` 에만 push(별칭은 환경마다 다름) |
| `scripts/assemble_lol.py` 실행 | 일회성 재조립 스크립트. 참조하는 `lol_body.new.html` 이 저장소에 **없음** → `SystemExit` | LoL 허브는 `site/extra/lol/index.html` 을 직접 수정 |
| `site/extra/<slug>/` 폴더만 추가하고 빌드 | `EXTRA_APPS` 에 없으면 "건너뜁니다" 안내만 남고 배포 안 됨 | `EXTRA_APPS`+`apps.json`+`genres.json`+`i18n.json` 4종 세트 등록([AGENTS.md](AGENTS.md)) |
| `data/registry.json` 에 게임 추가하고 `genres.json` 방치 | 빌드가 **멈춤**(장르 없는 게임) | 두 파일을 같은 커밋에서 |
| 검색 인덱스 URL 하드코딩 | 파일명이 `search-<build_id>.json` 으로 매 빌드마다 바뀜 | `<meta name="search-index">` 를 읽기 |
| `localStorage` 키 이름 변경(예: `nexa:favs:v1` → v2) | 사용자 저장 데이터가 끊기고 `nexa-sync` 감시 목록과 어긋남 | 새 키를 병행 기록하고 이전 후 마이그레이션 경로 유지 |

---

## 1. 열린 이슈 (우선순위 순)

### B-1. `/feed/` 관심 게임 집계 오류 및 출처 불명확 — **해결 완료 (2026-12-18, `feat/feed-personalization-v2`)**

- PR #18 추가 수정 — 입력할 때마다 앞뒤 공백을 제거한 검색어를 입력창에 다시 쓰면 단어 사이 공백이 사라진다. 입력 중에는 표시 값을 유지하고 검색과 저장에만 정리한 값을 사용한다.
- 증상(해결 전): 홈·MY 즐겨찾기(`nexa:favs:v1`)와 캘린더 게임 선택(`nexa:cal:games`)의 합산 출처가 불명확했고, 우측 레일 문구가 합집합 개수를 `즐겨찾기(N개)`로 오표기했다. 관심 게임 0개 시 설정 바로가기도 없었다.
- 해결: `site/extra/feed/index.html`에 `loadInterestSummary()`를 도입해 두 저장소를 `GAME_ORDER` 기준으로 중복 제거 합산하고, 출처별 수치(`즐겨찾기 X · 캘린더 Y · 중복 Z 제외`)와 배지(`★`·`일정`·`★·일정`)를 정확히 분리 표기했다. 기존 저장 데이터는 변형하지 않으며, 손상 JSON 무시·`pageshow`/`focus`/타 탭 동기화·미설정 시 설정 링크(`홈에서 선택`·`MY 즐겨찾기`·`캘린더 설정`)를 추가하고 `tests/run_js_tests.py`(`run_feed_personalization`) 회귀 테스트를 구축했다.

### B-2. 게임별 데이터가 허브 HTML 안 인라인 JSON·JS 상수로 흩어져 있다 — **1차 적용 완료(2026-12-18): 실버 팰리스 1종, 나머지 13종 남음**
- **현재 상태(1차)** — `silver-palace` 는 자료를 허브 안에 들지 않습니다. `data/game-data/silver-palace/*.json`
  (meta·characters·attributes·bosses·missions·facts)이 유일한 원본이고, `scripts/game_data.py` + `build.py` 가
  `dist/assets/data/game-data/silver-palace.js`(`window.NEXA_GAME_DATA["silver-palace"]`)를 만들어 허브가 그것만 읽습니다.
  인라인 자료 14종 103,054 B 제거(HTML -28.2%) · 설계·전수 조사·확장 계획은 [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md).
- **드리프트 방지(검사로 강제)** — `check_build.py check_game_data` 가 ⑴ dist 번들 ↔ JSON 바이트 일치 ⑵ 허브에
  `inline_guard` 이름(ROSTER·BOSS_RESIST·CHAR_GUIDE·sheetRows·ATTR_* 등)이 리터럴로 다시 들어오면 오류
  ⑶ 문장 속 숫자(`캐릭터 N명`·`보스 N종`·`N속성`·`게이트 N종`·`활력 상한`·`한정 천장`)가 SSOT 계산값과 다르면 오류를 냅니다.
  `tests/verify_game_data_v1.py` 는 보스 표 행 id·속성 ↔ `bosses.json` 까지 대조합니다.
- **남은 것** — ① lol·tft·pokemon·sts2·maplestory·arc-raiders(JSON 섬형)와 genshin·starrail·wuwa(인라인 상수형)를
  같은 규칙으로 이전 ② 가이드 18편의 문장 숫자를 빌드 치환(`{{fact:…}}`)으로 바꿔 대조 규칙을 없애기
  ③ `my`·`calendar`·`feed` 가 서로 들고 있는 게임 목록·일정·소식 통합(플랫폼 자료).
- 원래 기록: 실버 팰리스 `ROSTER`·`BOSS_RESIST`·게이트/보스 표가 `index.html`(5,143줄) 안에, LoL·포켓몬·TFT·메이플·슬더스2도
  각 `index.html` 의 `<script type="application/json">` 블록에, 같은 수치가 `data/guides/*.json` 본문에도 있어 **이중 관리** 상태였다.
  실제로 '읽기 시간 12분→18분', '무료 캐릭터 3명→6명' 같은 드리프트가 있었다.

### B-3. sitemap `lastmod` 가 모든 URL에서 빌드 날짜
- `Site.build_sitemap()` 이 `<lastmod>{build_date}</lastmod>` 를 전 항목에 쓴다. 가이드 `updated_at` 을 쓰지 않는다.
- 영향: 검색엔진에 "언제 바뀌었는지" 신호가 없음(순위에 불리할 수 있지만 오류는 아님).
- 할 일: 가이드는 `updated_at`, 허브는 데이터 확인일을 쓰도록 항목별 lastmod 계산.

### B-4. `_headers` 는 GitHub Pages 에서 효력이 없다
- `dist/_headers` 는 Cloudflare Pages·Netlify 규약. 현재 호스팅(GitHub Pages)은 무시한다.
- 캐시·보안 헤더를 실제로 적용하려면 Cloudflare Pages 로 옮기거나 메타 태그/CSP를 HTML에 넣어야 한다.

### B-5. 자동 테스트 공백 — 공통 JS·UX·허브 스크롤·홈 V3·피드 개인화·게임 자료 회귀 해소(2026-12-18), 허브 조작 코드 잔여
- `tests/run_js_tests.py` 는 기존 10종 + 공통 JS 6종 + UX 회귀 + 6허브 스크롤 회귀 + 홈 V2/V3 최종 UX 회귀 + `/feed/` 개인화 회귀
  + **게임 자료 단일화(`run_game_data_v1`)** 로 **총 22종**이며, `scripts/check_build.py` 에 `check_today_stats`·`check_game_data` 게이트가 있다.
- 2026-12-18 업무 019-A 로 실버 팰리스 **자료**는 DOM 없이 검증됩니다(`tests/verify_game_data_v1.py` + `run_game_data_v1`:
  스키마·참조·중복, 검사기 음성 테스트 11종, 보스 표 ↔ 자료 대조, 번들==SSOT, 게임별 키 분리).
- **남은 테스트 공백**: `site/extra/*` 14개 허브의 **화면 조작 인라인 스크립트**(탭·필터·모달·계산기 클릭 경로).
  자료가 JSON 으로 나간 뒤에도 이 부분은 브라우저에서 직접 확인해야 한다(최소 390px·1280px, 콘솔 오류 0).
  1차에서는 전/후 dist 를 같은 질문으로 찍는 Playwright 대조로 대신했다(`docs/UNIFIED-GAME-DATA.md` 4.3).

### B-6. 콘텐츠 신선도가 수동이다 — **2026-12-17 재확인**
- `scripts/fetch_updates.py` 는 살아 있지만 **마지막 실행 기록이 2026-12-03**(`reports/last_run.json`)이고,
  과거 매일 06:00 자동 수집 워크플로(`auto-update.yml`)는 저장소에 없다.
- 2026-12-17 `--dry-run --verbose` 로 직접 돌려 보니 네트워크·파싱은 정상(ananta에서 신규 2건 감지). 다만
  ① `updates.json` 이 있는 게임이 **ananta 하나뿐**이고 ② `steam_news` 어댑터가 공식 발표가 아닌 **제3자 전재(예: 러시아 매체)** 까지 받아 `dist/feed.xml` 에 그대로 싣는다.
  → 정기 실행만 켜면 해결되지 않는다. 소스 화이트리스트(공식 도메인)·언어 필터를 먼저 넣어야 한다.
- 코드·일정은 수집 대상이 아니다(공식 API 없음). 확인 시각은 여전히 사람이 올린다. 2026-12-17 점검분은
  [reports/content-freshness-2026-12-17.md](reports/content-freshness-2026-12-17.md) 에 출처·시각까지 남겼다.

### B-7. `README_KR.md` 아카이브화 안내 추가(2026-12-16)
- 이 문서는 12-15 `/Partner/` 시점 기준이라 현재 구조와 다르다(페이지 75개, 가이드 6편 등).
- 삭제하지 않고 상단에 최신 기준 문서(`AGENTS.md`·`HANDOFF.md`·`FILE_MAP.md`·`README.md`) 안내 배너를 추가해 오인을 방지했다.

### B-8. 루트 잔여 파일 2개 (빌드 미참조)
- `lol-data.new.json`(57KB), `lol_add.css`(7.5KB) — `assemble_lol.py` 전용이었고 빌드에서 참조하지 않는다.
  삭제해도 사이트에 영향 없음. 히스토리 보존 목적으로 남아 있음.

### B-9. 번역 파이프라인은 키가 있어야 돈다
- `scripts/translate_guides.py` 는 `GEMINI_API_KEY` 환경변수가 없거나 빈 값이면 403으로 실패한다
  (12-16 04:00~10:00 사이 실제로 발생 → 수동 번역으로 대체).
- 수동 번역 후에는 `check_build.py` 의 한국어 잔재 검사(en/zh 페이지에 한글 0자)를 통과해야 한다.
  태그는 영문 slug 형식으로 넣어야 검사에 걸리지 않는다.

### B-10. 좁은 표를 `data--fit` 로 억지로 맞추면 글자가 쪼개진다
- 390px 실측에서 `Fulme n` 처럼 단어 중간이 끊긴 사례가 있어 fit을 되돌린 이력이 있다(12-16 04:00).
- 규칙: 열이 많은 표는 **카드형 스택(`data--matrix`+`data-label`)** 또는 **내부 가로 스크롤**을 선택하고,
  페이지 전체 가로 오버플로만 0으로 만든다(`scrollWidth === clientWidth`).

### B-11. 정각 자동 개발 스케줄이 **일시정지(paused)** 상태다
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/action.md` 의 frontmatter 가 `paused: true`
  (2026-12-16 13:26 갱신). 마지막 실행 기록은 2026-12-16 10:00(KST).
- 2026-12-16 CI 보완에서 `action.md` 4~5단계를 **`source` 브랜치에만 push → GitHub Actions `Build & Deploy to GitHub Pages` 성공 확인 → 라이브 확인** 방식으로 미리 정비했다(`main` push 문구 삭제). **`paused: true` 는 그대로 유지**.
- 이 상태에서는 매시 업그레이드가 돌지 않는다. 재개 여부·시점은 **사용자(또는 메인 에이전트)의 별도 승인 사항**이며,
  문서 작업자가 임의로 되돌리지 않는다.

### B-12. 레거시 리모트 상태 (정보)
- `origin/main` = `e0715e8`(12-16 08:14) 로컬 `main` 보다 4커밋 뒤. `origin/gh-pages` = `653bcbb`(12-15 10:15),
  `/Partner/` 서브패스 빌드. 둘 다 현재 라이브와 무관하며 **동기화하지 않는다**.
- `deploy-main` 로컬 브랜치도 `root-pages/main` 을 추적하도록 설정돼 있고, `deploy-next`·`gh-pages` 는 추적이 없다.
  이름이 비슷해 혼동하기 쉬우므로 **배포는 `deploy-root` 만** 쓴다.

### B-13. 해결됨(2026-12-16, `010eed5` · Run `49743905846`) — GitHub Actions 배포 전환 완료
- PR #1(`ci/github-actions-pages` → `source`) 병합 및 `github-pages` 환경 `source` 허용 후 첫 운영 자동 배포(3-job: `build-and-test` → `prepare-pages` → `deploy`) 성공. `.nojekyll` 포함 확인 완료. `main` = `5ca217a` 롤백 아카이브 유지.
- **비차단 참고(경고)**: Run `49743905846` 3개 job 모두에 `Node.js 20 is deprecated`(actions/checkout@v4, setup-python@v5, upload/download-artifact@v4, configure-pages@v5, deploy-pages@v4 → 현재 Node.js 24 강제 실행) 경고가 출력됨. 추후 워크플로 액션 버전 업그레이드 권장.

### B-14. 해결됨(2026-12-16, PR #3 `a8a0d1f` · Run `49757267029` 운영 배포 완료) — 010eed5 빌드 390px·1280px 브라우저 검수 경미 UI 이슈 4건
- 4개 항목 모두 수정 및 360·390·768·1280·1920px·다크/라이트 모드·뒤로가기 스크롤 복원·자동 회귀 테스트(`run_ux_regressions` #17) 검증 후 운영 배포 완료:
  1. **390px 요약 칩 게임명 미표시** → `nexa-chrome.css` `≤520px` `.nx-strip-art li` `font-size: 0` 제거·줄바꿈 적용.
  2. **`/en/` 390px 카드 문구 말줄임 & 즐겨찾기 언어** → `style.css` `.today-label` 줄바꿈 허용 + `hub.js` 현재 페이지 언어(`ko`/`en`/`zh-Hant`) 이름·링크 동적 해석(`localStorage` 호환 유지).
  3. **`/my/` 초기 해시 스크롤 오프셋** → `/my/`(및 `/codes/`·`/calendar/`) `setTab(name, skipHash)`·`/my/` `hashchange`·`.nx-tab scroll-margin-top` 적용(브라우저 기본 `scrollRestoration="auto"` 뒤로가기 스크롤 복원 유지).
  4. **`/lol/` 챔피언 썸네일 외부 CDN 의존** → `lol/index.html`에 capture-phase `error` 대체 UI(`.lol-img-fb` 모노그램 배지) 추가(정상 환경은 기존 이미지 유지).

### B-15. 해결됨(2026-12-17, PR #5 `1472421` · Run `49939338860` 운영 배포 완료) — 6개 독립 게임 허브 뒤로가기·새로고침 시 스크롤 위치 소실
- **대상**: `site/extra/{lol,pokemon,maplestory,arc-raiders,tft,sts2}/index.html` (6개 허브 전부)
- **조치**:
  - 6개 허브에서 `history.scrollRestoration = 'manual'` 및 `resetTop()`(`window.scrollTo(0, 0)`) 제거, 초기 빈 해시 진입 시 기본 `#tab-*` 강제 기록 제거(`skipHash` / `keepHash`), `hashchange` 빈 해시 복귀 지원.
  - `tests/run_js_tests.py`에 실제 `setTab` 동작 검증(#18 `run_hub_scroll_restoration`) 추가 및 `tests/test_hub_scroll_browser.py`(Playwright Chromium 360·390·1280px 실브라우저 회귀 테스트) 추가.
- **검증**: 360px·390px·1280px × 6개 허브 통과, PR #5 병합 후 라이브 6개 허브 HTTP 200·MD5 6/6 일치 확인.

### B-18. `/my/` 숙제 체크(v2 스키마)가 홈 `오늘의 NEXA` 남은 숙제 수에 차감되지 않는다 — **2026-12-17 실브라우저 재현 확인 · ✅ 홈 측 해결(PR #7)**
- **재현 조건**: 홈에서 `실버 팰리스` 즐겨찾기(`남은 숙제 7`) → `/my/#tab-tasks`에서 일일 숙제 1건 체크 → 홈 복귀 시 `남은 숙제`가 여전히 `7`로 표시됨.
- **근거**: `/my/` 는 `nexa:my:tasks:v1` 에 `v: 2` 스키마(`dayKeys: { "<slug>": "YYYY-MM-DD" }`, `weekKeys: { "<slug>": "YYYY-MM-DD" }`)로 저장하지만, `site/static/js/today.js`(179~180행)는 구 v1 필드(`store.dailyKey` / `store.weeklyKey`)만 검사해 `dailyDone`/`weeklyDone`을 항상 `{}`로 읽음.
- **영향 범위**: 홈 `오늘의 NEXA` 남은 숙제 타일 전체(단, `/my/` 내부 체크 상태 자체는 새로고침 후에도 정상 유지됨).
- **해결 방향**: `today.js`가 v2 `store.dayKeys[slug]`·`store.weekKeys[slug]`와 v1 `store.dailyKey`·`store.weeklyKey`를 모두 지원하도록 보강 + 회귀 테스트 추가.
- **해결(PR #7)**: `today.js` 가 v2 `dayKeys`/`weekKeys`(게임별 초기화 시각 — LoL/TFT 00시·지역 기준 04시 등)와 v1 `dailyKey`/`weeklyKey` 를 모두 판정, 손상 저장소 안전 복구, 즐겨찾기 우선 범위. `storage`/`pageshow`/`visibilitychange` 에서 재집계. 회귀: `run_today` 7항(체크·해제·경계·다른 게임 기록 보존·손상 5종·즐겨찾기).
- **업무 014-B 추가 보강(PR #7)**: 구형(v1) `dailyKey`/`weeklyKey` 판정도 MY `loadTasks()+rollPeriods()` 이관 규칙과 동일하게 게임별 서버 초기화 시각(`resetHourForGame`: 아시아 실버 팰리스 `05:00 KST`, 유럽 `12:00`, 아메리카 `18:00`, LoL/TFT `00:00`, 미등록 `05:00`)으로 통일하고 `localStorage` 원본을 변경하지 않음. 고정 시각 회귀(`run_today` 7-B) 및 Playwright 실브라우저로 월요일 `2026-12-21 04:30 KST`(MY 방문 전 `5` = MY `2/7` = MY 방문 후 `5` = 새로고침 `5`), `05:00 KST`(`7` = `0/7` = `7` = `7`), 탭 간 동기화(`5→4→5`), 관심 게임 변경(`5→13→5`) 검증 완료.

### B-19. PR #6·#7 통합 시 홈 실시간 만료 시각 미반영 및 `/codes/` `#kpi-soon`·`summarize()` 만료 임박 집계 불일치 — **2026-12-17 임시 worktree 통합 검증 확인 · ✅ 양쪽 통합 검증 완료(PR #7 + PR #6 `7c2a144`) · ✅ 업무 015 통합 릴리스 반영(#6+#7+#12)**
- **현상 1 (실시간 만료 시각)**: `2026-12-18 01:30 KST` 시뮬레이션에서 `/codes/`·`/my/`는 `REDVELVETFR1`(12-18 00:59 만료)을 자동 제외(`20→19`)하지만, 홈 `today.js`는 `build.py`가 `ends[:10]`으로 시각을 절삭해 심어 둔 `data-today-data`를 `data.date` 기준으로만 계산해 재빌드 전까지 `20`으로 고정됨.
- **현상 2 (7일 내 만료 임박 수)**: 초기 상태에서 홈은 `2건`(`official_active`만), `/my/`와 `/codes/` `#kpi-soon`은 `3건`(`verifying_expiry`인 `2026HYFXOXO` 포함). 만료 임박 코드를 사용 완료 처리한 뒤에도 `/codes/` `#kpi-soon`은 `state.used`를 차감하지 않아 계속 `3`으로 남음.
- **현상 3 (`s` 필드 누락 폴백)**: `scripts/build.py:1991`은 `s`가 비어 있으면 통과시키나, PR #6 `classifyCodeStatus()`는 `unverified`(제외)로 판정.
- **해결 방향**: PR #6·#7 병합 후 단일 판정 통합 패치에서 ① `build.py` `status == "official"` 엄격화 및 `expireAt` 원문 보존 ② 홈 `today.js`가 `window.NEXA_CODES.getEligibleCodes(used, new Date())` 또는 동일 KST 시각 비교 사용 ③ `summarize()`/`/codes/` `#kpi-soon`을 `official_active` 미사용 기준으로 통일.
- **업무 015 통합(2026-12-17 14:50 KST)**: PR #6·#7·#12를 `source` `fab1188` 기준 통합 브랜치에 병합해 두 해결분이 한 릴리스로 묶였다. 통합 빌드에서 `run_js_tests.py`(20종)·`verify_codes_b19.py`가 홈·`/codes/`·`/my/` 동일 기준을 통과.
- **해결(PR #7, ①② + PR #6 `7c2a144`, ③)**: `build.py` 가 `s=="official"`·`verify` 없음 행만 `[tag,slug,code,만료 원문(시각 보존),"official"]` 로 심고, `today.js` 가 `classifyCodeStatus` 와 동일 규칙(정확 시각 `<=0` 만료, 날짜형 `<0`, 48h/7일 임박, 상태 누락=미확인)으로 현재 시각에 재판정. PR #6 `7c2a144` 와 임시 worktree 통합 검증에서 동일 게임 필터(`★ 내 즐겨찾기`) 기준 홈·`/codes/`·`/my/` 수치 일치 확인(`silver-palace` `1/1·임박1`, `silver-palace+genshin` `10→사용9·임박0→취소10`, `starrail` `00:58` `8/8·임박1` → `01:00` `7/7·임박0`).

### B-16. 해결됨(2026-12-17, `fix/content-freshness-20261217`) — 지난 일정이 "예정"으로 남고, 화면마다 점검 시각이 어긋나던 문제
- **증상 1(상태 고착)**: `feed` ITEMS 의 `status: "soon"` 은 날짜가 지나도 그대로라 원신 7.3(12-16 12:00)·메이플 1.2.422(12-17 03:00)가 지난 뒤에도 "예정 · D+"로 보였다.
  → 확인한 일정만 `done` 으로 바꾸고, 확인 전에는 `status` 를 비워 날짜 계산으로 넘겼다.
- **증상 2(시각 불일치)**: 명조 4.0 점검을 캘린더는 "한국 시간 06:00~13:00", 피드는 "05:00~12:00"로 적었다. 공식 한국어 공지·한국 채널은 **05:00~12:00(KST)**이며 기존 환산이 틀렸다.
- **증상 3(정적 문구)**: JSON-LD FAQ·noscript 목록에 "점검 진행 중" 같은 지난 시점 문구가 남았다. 12-17 기준으로 정정.
- 재발 방지: 일정 상태를 직접 적었다면 그 날짜가 지난 뒤 반드시 확인해 바꿀 것. `check_build` 는 이 어긋남을 검사하지 않는다.

### B-17. [해결 — 2026-12-17 업무 015 통합(PR #6 + PR #7)] 홈 '오늘의 NEXA'·MY NEXA의 "사용 가능한 코드" 수가 미검증 제보·만료 확인 중 코드까지 포함한다
- 2026-12-17 09:40 KST 기준 `nexa-shared-data.js`의 활성 37개는 ① 공식 공지 확인·기한 내 20 · ② 이용자 사용 성공 제보 1 · ③ 미검증 신규 제보 10 · ④ 만료 확인 중 6 · ⑤ 만료 확정 0이다.
- 홈: `scripts/build.py` `today_stats()`가 `ACTIVE` 전체(만료일 지난 것만 제외)를 `data-today-data.codes`에 심고 `today.js`가 길이를 세므로 37로 표시(③+④ 16개 포함).
- MY·코드 센터: 기존 `nexa-shared-data.js` `summarize()`가 `unused`를 셀 때 `s`·`verify`를 보지 않아 `37 / 37`로 표시했다(③+④ 16개 포함).
- **011-B 조치(2026-12-17 10:06 KST, `fix/content-freshness-20261217` PR #6 — 데이터·판정 함수·MY/코드 센터 화면만)**:
  - `nexa-shared-data.js`: 5단계 상태(`official_active`·`user_reported_success`·`unverified`·`verifying_expiry`·`expired`)와 판정 함수 `classifyCodeStatus()` 추가. `summarize()`에 기본 미사용 수 `eligible`/`eligibleCount`(official_active 전용), `eligibleTotal`, `userReportedSuccess`, `unverified`, `verifyingExpiry`, `excluded`, `notCounted`, `byStatus` 추가(기존 `unused` 등은 호환용 유지). `getEligibleCodes()`, `getCodesByStatus()` 추가. JPOOH에 `report:"success"` 표시.
  - 코드 센터·MY: 기본 '미사용/안 쓴 코드' 수를 `eligible / eligibleTotal`(공식 확인 기준)로 변경. 코드 센터 배지는 5단계, MY 목록은 공식 확인 코드만 기본 표시하고 사용 성공 제보·미검증·만료 확인 중은 별도 접기 목록으로 분리. 특정 코드 개수 하드코딩("37개" 등) 제거, "사용 가능 보장·100% 작동" 같은 단정 표현 대신 조건부 안내 문구 사용. 기존 `nexa:codes:used` 기록·localStorage 키·코드/과거 기록은 그대로 보존.
- **B-19(2026-12-17 11:14 KST, PR #6 리뷰 반영)**: `summarize()`의 `urgent`·`soon`이 `verifying_expiry`·`unverified`·`user_reported_success` 코드까지 세던 문제를 `official_active`·미사용·기한 내 코드만으로 한정. 코드 센터 KPI '7일 내 만료'·'마감 임박' 목록과 MY 임박 배지도 같은 기준으로 맞춤. 회귀 검증 `tests/verify_codes_b19.py`(사용/취소·7일/2일 경계·만료 전후·상태 제외·코드 센터/MY UI).
- **B-17 남은 해결 항목(후속 작업 필요)**:
  1. 홈 '오늘의 NEXA' — `scripts/build.py` `today_stats()`가 여전히 `ACTIVE` 전체를 `data-today-data.codes`에 심고 `today.js`가 길이를 세어 37을 표시한다. `build.py`에서 `official_active`(+만료)만 payload에 심거나 `today.js`가 `window.NEXA_CODES.getEligibleCodes()`/`summarize().eligible`을 읽도록 연동해야 한다(둘 다 PR #6 변경 금지 영역).
  2. `today_counts()` 서버 초기 숫자와 `data/i18n.json` 라벨 문구를 같은 기준(공식 확인 기준)으로 맞춰야 한다.
  3. 홈·MY·코드 센터 세 화면 수치 정합성 검증과 회귀 테스트는 위 연동 후 완료 표시한다.
- **해결 확인(2026-12-17 14:50 KST, 업무 015 통합 빌드)**: PR #7의 `build.py`가 `official`·`verify` 없음 행만 `data-today-data`에 심고 `today.js`가 `classifyCodeStatus` 규칙으로 현재 시각에 재판정한다. 통합 `dist/ko/index.html`의 `data-today-data` 확인 결과 코드 **20건 전부 `official`**(미검증·확인 중 16건 제외) — 홈 '오늘의 NEXA' 표시도 같은 기준이 된다. MY·코드 센터는 PR #6의 `eligible / eligibleTotal` 기준 유지.

---

## 2. 증상별 빠른 진단

| 증상 | 먼저 볼 것 |
|---|---|
| 빌드가 `die(...)` 로 멈춤 | 메시지에 파일·키가 찍힌다. 대부분 3언어 누락(`require_langs`)·`genres.json` 누락·slug 중복 |
| `check_build.py` 오류 | ① 예상 밖 HTML(EXTRA_APPS 미등록) ② 내부 링크·앵커 404 ③ 상태 칩 개수 ④ 검색 색인 누락 ⑤ 이미지 경로 |
| 새 허브가 404 | `EXTRA_APPS` 등록 여부 → `dist/<slug>/index.html` 존재 여부 → 사이트맵 |
| 홈 카드에 표지가 안 나옴 | `site/static/img/games/<slug>.webp` 존재 여부(없으면 글자 마크 타일로 대체됨) |
| 검색에서 안 잡힘 | `apps.json` 의 `aliases`/`tools[].aliases`, `GAME_SEARCH_ALIASES`, 색인 354항목 확인 |
| 즐겨찾기가 탭 간에 안 맞음 | `nexa-sync.js` 로드 여부, 감시 키 목록, `storage` 이벤트(같은 오리진) |
| 숫자가 화면마다 다름 | 단일 소스(`nexa-shared-data.js`)를 읽는지, 하드코딩된 수치가 남았는지 |
| 모바일에서 가로 스크롤 | `1fr` → `minmax(0,1fr)`, 표가 `.table-wrap` 안에 있는지, `scrollWidth===clientWidth` 실측 |
| 라이브가 로컬과 다름 | 배포 커밋 해시와 `?v=` 캐시버스터, md5 대조 |

## 3. 이 문서의 갱신 규칙

- 이슈를 **고쳤으면 항목을 지우지 말고 "해결됨(날짜·커밋)"으로 바꿔 남긴다**(같은 실수 반복 방지).
- 새 이슈는 **재현 조건 + 근거 파일/줄 + 영향 범위**를 함께 적는다.
- 추측은 "후보"로 표시하고, 확인되면 사실로 승격한다.

## PR 검수 관련 이슈

- #8 · MY의 게임별 숙제 키와 홈 today.js의 기존 공통 키 차이로 홈에 완료 상태가 반영되지 않는다.
- #9 · 만료 경계와 사용 처리 후 홈, 코드센터 및 MY 집계가 달라진다. PR #6과 #7의 최신 커밋을 함께 검증한다.
  - 해결됨(2026-12-17, PR #6): 코드 센터·MY 의 게임 선택 범위 집계(요약·KPI·`#rail-soon`)와 저장값 변화 없는 만료 후 탭 복귀 재집계. 홈(`today.js`) 쪽 집계는 #7 담당으로 남음.
- #10 · 기존 PR 검사에는 캡처가 없다. 신규 워크플로의 실제 PNG 4장 확인 전까지 검증 대기.
- #21 · 코드 센터 활성 목록에 기한이 지난 쿠폰이 남고 만료 목록에는 없어 탭·칩 수치와 카드 수가 어긋났다(`site/extra/codes/index.html` 의 `renderActive`·`renderExpired` 가 고정 배열 사용).
  - 해결(2026-12-18, 브랜치 `fix/codes-expired-filter-022a` — 병합 승인 대기): 공용 `NEXA_CODES.splitCodes()` 로 같은 시각 기준 활성·만료 목록을 나누고(중복 0), 모든 랜더가 한 번의 `now` 를 사용. 만료 카드의 `공식 교환` 링크는 `만료 · 교환 불가` 안내로 교체(복사·사용 기록 보존). 회귀 `tests/verify_codes_issue21.py` + `run_js_tests.py`(splitCodes).
  - 남음: 홈 ‘오늘의 NEXA’·MY 의 만료 경계 재판정은 #9 범위로 그대로(이번 변경은 코드 센터·공용 데이터 함수만).
