# 109-A — PR #185~#188 통합 배포 전 최종 점검 · 운영 측정·검색 품질 준비

> 109-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/109a-final-pr-audit-measurement`
> 읽기 전용 통합 점검(임시 detached 워크트리, 검증 후 삭제) · #185~#188 브랜치 수정 없음 · 병합·운영 배포 없음
> 산출물: 이 문서 + `tests/109a/test_109a_readiness.py` (읽기 전용 회귀 테스트). **코드·데이터·워크플로·`config.json` 키값 수정 0건.**
> 109-B(뮤즈 실브라우저 UI 미세 수정)·110차(검색 별칭 데이터/0건 안내 UI 문구) 범위는 건드리지 않았습니다.

---

## 1. PR #185 · #186 · #187 · #188 통합 배포 전 최종 점검 (읽기 전용)

### 1.1 기준 상태 (2026-12-24 20:2x KST, `origin/source` fetch 후)

| PR | 담당 | 브랜치 | HEAD | base(공통) | 변경 파일 | GitHub mergeable | CI (head) |
|---|---|---|---|---|---|---|---|
| #185 | 107-A 피클 | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f354500c9320265d37d7b94c764c5363c` | `4a7389f6` | 14 | MERGEABLE | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |
| #186 | 107-B 뮤즈 | `feat/107b-mobile-ux` | `dee2e9e4ed6e936b0b52fb1911921549f7a90f83` | `4a7389f6` | 5 | MERGEABLE | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |
| #187 | 108-A 피클 | `feat/108a-pr-check-and-coupon-refresh` | `bc110c30fbbbbee66c4cb0af1e8eef617c511247` | `4a7389f6` | 1 | MERGEABLE | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |
| #188 | 108-B 뮤즈 | `feat/108b-tool-guide-hub-links` | `4b10872bab6e9c3da11ef4d6f390f95149e8ba36` | `4a7389f6` | 6 | MERGEABLE | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |

- 네 PR 모두 `origin/source` `4a7389f6` 에서 갈라졌고, 작업 시작·종료 시점 모두 `origin/source` 변동 없음.
- 네 PR 모두 Draft → 병합 전까지 운영 Pages 배포(Prepare/Deploy)는 skipped.

### 1.2 변경 파일 교집합 · 충돌

- 4개 PR 파일 합집합 23개(합계 26, 중복 3). **쌍별 교집합은 `#186 ∩ #188` 3개뿐**이고 나머지 5개 쌍은 0개.

| 쌍 | 교집합 | 파일 |
|---|---|---|
| #186 ∩ #188 | **3** | `scripts/build.py` · `site/static/css/style.css` · `site/static/css/tool-pages.css` |
| #185 ∩ (#186/#187/#188) | 0 | — |
| #187 ∩ (#186/#188) | 0 | #187은 `docs/108a-pr-integration-and-coupon-audit.md` 1개(문서 전용) |

- 개별 `git merge-tree --write-tree origin/source <head>` → 4건 모두 exit 0(충돌 0).
- 임시 detached 워크트리(`work/109a-wt`)에서 **#185 → #186 → #187 → #188 순서로 4중 순차 `--no-ff` 병합** → **충돌 0**, 병합 커밋 4개는 로컬에만 있고 push 안 함. 검증 후 `git worktree remove`로 삭제.
- 교집합 3파일의 결합 diff 확인: #186은 홈 점프 칩(`<nav class="nh-jump">`)·가이드 목차 모바일 가로 칩 CSS·`tool-pages.js` 섹션 점프, #188은 가이드→도구(`data-guide-tools`)·도구→가이드(`data-tool-guides`) 블록과 `data/i18n.json` 키(`guides.tools`·`toolpage.guides` 계열)·`data/tool-pages.json` guides 선언. `build.py` 안에서 서로 다른 함수/위치를 수정하며 CSS 셀렉터(`.guide-tools` vs `.guide-toc`/`.nh-jump`)도 겹치지 않음. 합친 `dist`에서 두 기능이 모두 출력됨(`nh-jump` 3파일 · `data-guide-tools` 3파일 · `data-tool-guides` 15파일).

### 1.3 합친 트리 검증 결과 (2026-12-24 20:2x KST, 임시 통합 워크트리)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · **오류 0 · 경고 0** |
| `tests/107a/test_107a_audit.py` (#185) | ✅ 34 passed · 0 failed · 0 skipped |
| `tests/107b/test_107b_mobile_jump.py` (#186) | ✅ 2 tests OK |
| `tests/108b/test_108b_tool_guide_links.py` (#188) | ✅ 3 tests OK |
| `tests/094a/test_coupon_pages_094a.py` | ✅ 172 passed · 0 failed |
| `tests/096a-consistency/test_096a_consistency_audit.py` | ✅ 39 passed · 0 failed |
| `tests/103a/test_103a_coupon_source.py` | ✅ 23 passed · 0 failed |
| #185가 손댄 회귀 테스트 7종 (`037e/verify_freshness_calendar`(19) · `037e/verify_feed_empty`(65) · `037e/verify_priority_my`(32) · `verify_feed_scope_029a`(1409) · `verify_my_tasks_027a` · `064/test_freshness_064f` · `034d/verify_advisor_date_only`) | ✅ 전부 통과 |

### 1.4 주의점 · 권장 병합 순서

- **의미 충돌 없음**: #186과 #188이 같은 3파일을 고치지만 다른 위치·다른 셀렉터이고, 4중 병합 뒤 빌드·정적 검사·JS 테스트·이미지 검증·양쪽 신규 테스트가 모두 통과합니다.
- **권장 순서: `#185 → #186 → #187 → #188`** (또는 #187은 문서 전용이라 어느 위치든 무방, #188은 #186 뒤). 이유: ① #185(데이터·테스트 정리)가 먼저 들어가면 #186/#188의 빌드·테스트가 최신 데이터 기준으로 검증되고, ② #186이 공통 3파일을 먼저 고친 뒤 #188이 그 위에서 병합되면 #188 쪽 rebase·재검증 1회로 줄어듭니다. 어느 순서든 충돌은 0.
- **109-A 자신의 PR(이 문서 + `tests/109a` 2파일 신규)** 은 위 4개 PR과 파일 교집합 0 → 어떤 순서로 병합해도 충돌 없음.
- 병합 후 `source` 에서는 CI가 Build and test → Prepare → Deploy 순서로 실행됨(운영 배포는 메인/사용자 승인 몫).

---

## 2. 운영 측정 · 검색 품질 준비 점검

### 2.1 `config.json` · 기본 빌드 현재 상태 (2026-12-24)

| 항목 | 현재 값 | 판정 |
|---|---|---|
| `site_origin` | `https://goldmir-95.github.io` (호스트 `goldmir-95.github.io`) | 운영 호스트 |
| `analytics.enabled` / `ga4_id` | `false` / `""` | **의도된 기본 비활성** (유지) |
| `analytics.cloudflare_token` | `""` | 미연결 (유지) |
| `adsense` | `enabled=true` · `client=ca-pub-5619557886268899` | 게재 중 (무변경) |
| `verification.google` / `.naver` / `.bing` | `""` / `""` / `""` | 미설정 (값은 로컬 설정에만) |
| `verification.google_html_file` | `googlee88fcb860325bbc7` | **설정됨** → `dist/googlee88fcb860325bbc7.html` 생성 |
| 기본 빌드(비활성) HTML 162개 | `googletagmanager` **0** · `nx-consent` **0** · `google-site-verification` 1(소유확인 파일 본문뿐) · `naver-site-verification` **0** · `msvalidate.01` **0** | 091·092 문서와 일치 |
| `dist/googlee88fcb860325bbc7.html` | `google-site-verification: googlee88fcb860325bbc7.html` | 그대로 유효 |
| `dist/404.html` | `noindex` · `nf-page` 복구 동선 · **리다이렉트 스크립트 없음** | 2.2.C 참고 |
| `dist/assets/data/search.json`(+`search-<build_id>.json`) | 399 entry · `generated_at` 2026-12-24 · `build_id` `2f70ea7b0e` | 2.3.5 참고 |

- `docs/091-measurement.md`(293행, 12-23) · `docs/092-privacy-and-integration.md`(214행, 12-23)와 대조: 위 상태는 두 문서의 "기본 비활성·미연결" 표와 **일치**. 091·092 문서의 수치(HTML 135개 등)는 12-23 시점 값이고 현재는 HTML 162개(107차 이후 증가) — 상태 판정에는 영향 없음.
- 이번 작업에서 `config.json`·워크플로·코드의 실제 키값은 **수정하지 않았습니다.**

### 2.2 GA4 · 네이버 인증 설정 가이드 / 체크리스트 (109-A 실전용)

#### A. GA4 (기본 OFF · 명시적 동의 · 운영 호스트 전용)

| # | 할 일 / 확인 항목 | 현재 코드·설정 근거 | 상태 |
|---|---|---|---|
| A1 | GA4 속성 생성: 시간대 **Asia/Seoul** · 데이터 보관 14개월 · **향상된 측정의 "브라우저 기록 페이지 변경"·"사이트 검색" 끄기** · 맞춤 측정기준(이벤트 범위) `path`·`page`·`game`·`tool`·`action`·`lang`·`results`(+`has_q`·`q_len`·`slug`·`on`) · 내부 트래픽 필터 | 091 §3.3 (운영자 콘솔 작업) | 미연결(운영자) |
| A2 | 로컬 `config.json` 에만 `analytics.enabled=true` · `ga4_id="G-..."`. 저장소 기본값은 `false`·`""` 유지 | `config.json` · `build.ga4_snippet()` (`enabled is True` + `GA4_ID_RE` + `is_production_hostname()` 일 때만 스니펫) | 현재 비활성(의도) |
| A3 | **호스트 가드**: 운영 호스트(`__NEXA_ANALYTICS_HOST__` = `goldmir-95.github.io`)가 아니거나 `file:` 이면 인라인 로더가 즉시 종료 → 로더·`dataLayer`·`gtag`·배너 0건. `chrome.js` `ga4HostAllowed()` 도 같은 호스트만 통과 | `build.py` `_GA4_LOADER_TEMPLATE` 2~3행 · `chrome.js` `ga4HostAllowed()` | ✅ 구현·검증됨 (`tests/091a` 49·59·38, `tests/092a` 31) |
| A4 | **동의 전 미전송**: 키 `nexa:analytics:consent` 가 `"granted"` 가 아니면(미선택·`"denied"`) `gtag.js` 0건. `nexa:analytics:optout="1"`(거부·철회) 0건. DNT·GPC 는 배너도 없이 0건. 동의 전에는 하단 선택 배너(`#nx-consent` 허용 `#nx-consent-allow` / 거부 `#nx-consent-deny`)만 표시 | 로더 템플릿 `state()`·`load()`·`if(state()==='granted')load();` · `chrome.js` `analyticsConsentGranted()` | ✅ 구현·검증됨 (`e2e_measurement_091a.py` 38, `test_privacy_consent_092a.py` 31) |
| A5 | **동의 후 1회 집계**: 배너 "허용" 클릭 → `load()` 1회(`__NEXA_GA4_LOADED__` 가드, `send_page_view:false`) + 같은 문서 `page_view` 보정 1회(`__NEXA_PV_FORWARDED__` 가드, `onConsentGranted()`); 리로드해도 문서당 1회. 허용 후 `통계 설정`(`#nx-consent-open`)에서 거부(철회) → `analytics_storage:'denied'`·`optout=1`·로컬 통계 삭제 → 다음 로드부터 0건 | 로더 템플릿 `grant()`·`deny()`·`revoke()`·`sendPv()` · `chrome.js` `forward()` | ✅ 구현·검증됨 (동일 테스트) |
| A6 | **보내는 값**: `page_view`(문서당 1회, `page_location`=origin+pathname, `page_referrer:""`), `search`/`search_no_result`(`results`·`lang`·`has_q`·`q_len`), `search_select`, `select_game`, `select_item`, `favorite_toggle`, `tool_complete` — 검색어 원문 `q`·제목·라벨 원문·이메일·전화번호·쿼리·해시·referrer 원문 미전송(`SAFE_KEYS`·`scrubPII`·`sanitizeForForward`) | `chrome.js` 369~460행 | ✅ 구현·검증됨 (`test_ga4_runtime_091a.py` 59) |
| A7 | **실측 확인**: DevTools Network 에서 ① 동의 전 `googletagmanager.com` 0건 + 배너 표시 → ② 허용 후 `gtag/js?id=G-...` **1회** → ③ `localhost`·`127.0.0.1`·`file:` 0건 → ④ GA4 실시간/DebugView 에서 `page_view` 1건·`search` 이벤트에 `q` 없음 → ⑤ 24~48시간 뒤 GA4 날짜(Asia/Seoul) × Total users | 091 §6.2 체크리스트 | GA4 연결 후(현재 측정 전 — 수치 추정 금지) |
| A8 | 인증값·측정 ID 는 공개 PR·이슈·채팅 본문에 붙이지 않고 로컬 `config.json` 에만 | 091 §2.2 | 유지 |

#### B. Google Search Console · Naver 서치어드바이저 소유확인

| # | 할 일 / 확인 항목 | 근거 | 상태 |
|---|---|---|---|
| B1 | **Google HTML 파일 유지**: `verification.google_html_file=googlee88fcb860325bbc7` → 빌드가 `dist/googlee88fcb860325bbc7.html` 생성. 배포 후 `https://goldmir-95.github.io/googlee88fcb860325bbc7.html` 이 한 줄로 열리는지 확인 후 콘솔 "확인" | `build.py` 5395행 · `tests/091a` | ✅ 파일 존재(운영 콘솔 확인은 운영자) |
| B2 | **메타 방식(선택)**: `verification.google`→`google-site-verification`, `verification.naver`→`naver-site-verification`, `verification.bing`→`msvalidate.01`. 값은 `.strip()` 후 비어 있지 않을 때만 출력(공백만 있는 값은 메타 0건). base 템플릿 페이지 + 루트 `index.html` + 독립 허브 14종 `<head>` 에 주입(기존 동일 meta 있으면 중복 주입 안 함) | `build.py` `VERIFY_META_NAMES`·`verify_meta_items()`·`inject_verify_tags()` | ✅ 지원 (현재 값 비어 메타 0건) |
| B3 | **Naver 설정 절차**: searchadvisor.naver.com → 사이트 등록(`https://goldmir-95.github.io/`) → HTML 태그 방식 `content` 값을 로컬 `config.json verification.naver` 에만 넣음 → `build.py --clean` → `<head>` 의 `naver-site-verification` 출력 확인 → "확인" → 사이트맵 `https://goldmir-95.github.io/sitemap.xml` 제출 | 091 §3.2 | 미연결(운영자) |
| B4 | **소유확인 메타 유지 체크**: `verification.*` 값이나 `google_html_file` 을 지우지 않기 / `config.json` 변경 뒤 `python3 scripts/build.py --clean` 후 `dist/googlee88fcb860325bbc7.html`·`<meta name="naver-site-verification">`(값 설정 시) 존재 확인 / `tests/091a/test_measurement_091a.py` 통과 확인 | 이 문서 2.2.B · `tests/109a/test_109a_readiness.py` | ✅ 회귀 테스트 추가 |

#### C. 대소문자 404 리다이렉트 (109~110차 운영팩 체크 항목) — **미구현 (사실 기록)**

| 확인 | 결과 (2026-12-24 KST) |
|---|---|
| 운영 응답 | `GET https://goldmir-95.github.io/Ko/` → **HTTP 404** · `/Codes/` → **HTTP 404** · `/ko/` → 200 · `/codes/` → 200 (GitHub Pages 는 대소문자를 구분하며 404 시 `404.html` 본문을 반환) |
| 404 페이지 스크립트 | `dist/404.html` 에 `toLowerCase` **0건** · `location.replace` **0건**. 언어 블록 선택 스크립트는 소문자 접두사(`/ko/`·`/zh-hant/`)만 비교. 즉 **대문자 경로를 소문자로 리다이렉트하는 코드는 현재 없음** |
| 운영팩 항목 "대소문자 404: /Ko/ 등 대문자 경로 소문자 리다이렉트 유지" | **미구현** — 유지할 구현이 없음(새로 만들면 기능 추가). 109-A 범위는 "무리한 코드 변경 금지"라 **수정하지 않고 기록만** 합니다 |
| 영향 | 대문자 URL 은 noindex 404 복구 페이지(홈·리딤코드·캘린더·MY·인기 허브 링크)로 응답. 색인·링크 유입 관점에서 소문자 정식 주소로 자동 이동은 안 됨 |
| 후속 제안(110 또는 별도 승인 시, 미구현) | `404.html` 언어 스크립트 **앞에** 소문자 정규화 리다이렉트 한 줄: `var low = path.toLowerCase(); if (low !== path) { location.replace(low + location.search + location.hash); }` — `low === path` 인 요청은 재실행되지 않아 루프 없음. 소문자 경로도 없는 요청은 1홉 뒤 404 페이지 그대로. GitHub Pages 서버 설정으로는 못 하므로 클라이언트 전용이며 `tests/082`(404)·`tests/109a` 갱신 필요 |

#### D. 배포·측정 게이트 요약 (운영팩 4장)

| 게이트 | 충족 여부 | 근거 |
|---|---|---|
| GA4: 동의 전 미전송 유지 | ✅ 충족 | 2.2.A4 · 이번 실행 테스트 전부 통과 |
| GA4: 동의 후 1회 집계 확인 | ✅ 코드·테스트 충족 / 실측은 GA4 연결 후 | 2.2.A5 · `e2e_measurement_091a.py` 38 passed (더미 `G-TEST091A`, 외부 통신 0) |
| 대소문자 404: `/Ko/` 등 대문자 경로 소문자 리다이렉트 유지 | ❌ **미구현** | 2.2.C |
| 릴리스 검증: `build.py --clean` · `check_build.py` 오류/경고 0 · `run_js_tests.py` 통과 | ✅ 충족 | 4장 검증 결과 |

### 2.3 결과 0건 검색어 · 14일 KST 재검색률 집계 기준 (109-A 최초 정의)

> 이전 문서(091·092·108a)에는 "결과 0건 검색어"·"재검색률"의 집계 정의가 없어 109-A에서 아래처럼 기준을 확정해 기록합니다. 수치 추정은 하지 않으며, 현재 측정 전이므로 값은 모두 "없음(측정 전)"입니다.

#### 2.3.1 데이터 원천과 한계 (정직한 범위)

| 원천 | 담는 값 | 할 수 있는 것 | 한계 |
|---|---|---|---|
| **GA4** (`search` / `search_no_result`) | `results`(숫자) · `lang` · `has_q` · `q_len` · `page_location` · `page_referrer:""` — **검색어 원문 `q` 없음** | 일별(KST) **0건 비율**: `zero_result_rate(d) = search_no_result(d) ÷ (search(d) + search_no_result(d)) × 100`. `q_len` 버킷 분포. 검색 실행 건수·0건 건수 추이 | 검색어 원문이 없어 **검색어별 0건 목록·14일 재검색률은 GA4만으로 산출 불가**. `results` 해석 주의(2.3.5) |
| **브라우저 로컬** `localStorage["nexa:analytics:v1"]` | `searches.terms[q] = {n, empty, last}` (최대 **40종**) · `events[]` 최근 **120건** `{e:"search"\|"search_no_result", t:epoch ms, q, results, lang}` · `searches.total/empty` | 0건 검색어 원문·정규화·재검색 판정을 **계산할 수 있는 유일한 원천**(DNT/GPC·옵트아웃이면 비어 있음) | 브라우저 1개에만 존재. 이벤트 120건 상한 → 고빈도 사용자는 14일 창 전체가 안 남을 수 있음. 사이트 전체 자동 집계 불가(백엔드·수집 서버 없음, 원문 미전송 원칙) |
| `dist/assets/data/search.json` | 색인 399 entry (`title`·`keys`·`sub`·`url` 등) | 0건 검색어가 색인 어디에도 없는지 원인 분류(제목·`keys`·부제 매칭 구조) | 사용자 검색 로그가 아님 |

- **결론(현재 구조 한계)**: 사이트 전체 "결과 0건 검색어 TOP 20"·"14일 KST 재검색률"의 **자동 수치 산출은 불가**합니다. 할 수 있는 것은 ① GA4 로그인 후 **일별 0건 비율** 실측, ② 이용자가 브라우저 콘솔에서 `NEXA_ANALYTICS.read()` 값을 **자발적으로 내보낸 표본**에 대한 2.3.2~2.3.6 계산뿐입니다. 사이트 전체 검색어 통계가 필요하면 112-A 전에 수집 방식(익명 집계 엔드포인트 등)을 **별도 결정**해야 하며, 그때도 원문 `q` 미전송 원칙과 충돌하지 않는 설계여야 합니다.

#### 2.3.2 0건 검색어 정규화 · 중복 제거

1. **저장 단계(이미 적용됨)**: `chrome.js trackSearch()` 는 `clean(term, 60).toLowerCase()` — 앞뒤 공백 제거, 연속 공백 1개로 축약, 소문자화, 60자 절단. 800ms 입력 정지(`SEARCH_IDLE`) 또는 Enter 로 1건 기록, **직전과 같은 검색어**는 연속 중복으로 무시(`lastTerm`), 입력창을 비우면 `lastTerm` 초기화.
2. **집계 전 2차 정규화(권장, `search.js normalize()` 와 동일 규칙)**: `toLowerCase → NFKC → 호환용 자모(U+1100~U+1112)를 초성(ㄱ~ㅎ)으로 복원 → 구두점·기호(공백 · `,` `.` `/` `|` `()` `{}` `'` `"` `-` `_` `・` `:` `;` `+`)를 공백 → 연속 공백 1개 → trim`. 초성만 입력한 검색어(`/^[ㄱ-ㅎ]+$/`)는 그대로 별도 키로 유지(초성·약칭은 별도 집계). 검색 매칭은 띄어쓰기를 무시(`squish`)하므로 **0건 판정은 `squish` 기준**으로 해석.
3. **중복 제거 단위**:
   - 같은 세션 안(간격 30분 이하, `SESSION_GAP = 30*60*1000`)에서 같은 정규화 검색어를 다시 친 것은 **재검색이 아니라 "같은 세션 재입력"**(오타·수정)으로 따로 집계.
   - 집계 행 = 정규화 검색어 1개. 한 세션 안에서 여러 번 쳐도 세션 수 `sessions` 는 1.
   - 검색어 종류 상한 40종(`MAX_TERMS`): `terms` 맵에서 오래 안 쓴 항목부터 삭제되므로(최근 사용 `last` 기준) **오래된 0건 검색어가 빠져 표본이 치우칠 수 있음** → 표본 한계에 명시.
4. **0건 검색어 TOP 20 정렬**: `empty` 내림차순 → `n` 내림차순 → `last` 최신순. 표기 열: `검색어(정규화) | n | empty | empty율(%) | sessions | 마지막 KST 날짜 | 0건 후 재검색 여부`. 표본 `n < 3` 은 "표본 적음" 표시, 수치는 읽은 값만 적고 비면 "데이터 없음"(추정 금지).

#### 2.3.3 14일 KST 창 경계와 재검색률 정의

- **KST 창(반열린 구간)**: 기준일 `D`(KST 달력일)의 "14일 창" = **[D−13 00:00:00 KST, D+1 00:00:00 KST)** = 14개 KST 달력일 = UTC **[D−14 15:00:00Z, D 15:00:00Z)** (KST = UTC+9, DST 없음). 경계 포함·제외는 위 반열린 구간을 따르고, 집계 시각은 이벤트 타임스탬프 `t`(로컬 epoch ms) 또는 GA4 이벤트 시각을 **KST 로 변환해 날짜를 판정**합니다. GA4 날짜 차원은 속성 시간대(Asia/Seoul) 기준이므로 A1의 시간대 설정이 전제입니다.
- **세션**: `t` 간격이 30분을 초과하면 새 세션(`SESSION_GAP`; 로컬 `events` 에 세션 id 는 없으므로 `t` 차이로 재구성).
- **재검색**: 같은 정규화 검색어가 14일 창 안에서 **서로 다른 세션**에서 2회 이상 실행된 것. 같은 세션 반복은 제외(2.3.2-3).
- **14일 KST 재검색률 — 주 지표(검색어 기준)**:
  `재검색된 정규화 검색어 수 ÷ 14일 창 안 검색된 정규화 검색어 수 × 100` (소수 둘째 자리 반올림, 분모·분자 수치를 항상 함께 기재).
- **보조 지표(사용자/브라우저 기준)**: `14일 창 안에서 재검색을 1회 이상 한 브라우저 수 ÷ 14일 창 안 검색 이벤트를 1회 이상 보낸 브라우저 수 × 100`.
- **0건 후 재검색률(검색 신뢰 지표)**:
  - 분모: 14일 창 안에 `search_no_result`(0건)가 1회 이상 발생한 정규화 검색어 수.
  - 분자: 그중 같은 검색어가 다른 세션에서 다시 검색되었거나(재검색) 이후 `search`(결과 있음)로 바뀐 검색어 수.
  - `= 분자 ÷ 분모 × 100`.
- **계산 불가 표기**: 각 지표는 원천(GA4 집계 / 로컬 표본)을 반드시 병기하고, 원천이 없으면 "측정 전 — 수치 없음"으로 적습니다.

#### 2.3.4 PII 배제

- 집계·보고서 어디에도 **이메일 형태**(`/[^\s@]+@[^\s@]+\.[^\s@]+/`)·**전화번호 형태**(`/\+?\d[\d\s-]{7,}\d/`) 검색어는 올리지 않음(목록에서 제외). `chrome.js scrubPII()` 와 같은 패턴.
- 1자(자모 1자 포함) 검색어는 "기타(1자)"로 묶거나 제외. 60자에서 잘린 값은 잘린 형태로만 집계(원문 복원 금지).
- 검색어 원문은 기기 밖으로 나가지 않음: GA4 에는 `has_q`·`q_len` 만 전송, `q` 는 `SAFE_KEYS` 에 없음. `page_location` 은 pathname 만(쿼리 `?q=`·해시 `#` 제거), `page_referrer:""`.
- 로컬 통계 표본을 공유할 때도 위 필터·PII 제거 후 정규화 검색어만 옮깁니다. 표본 파일은 `dist/`·저장소에 커밋하지 않습니다.

#### 2.3.5 기존 검색 JSON · 이벤트 스키마와 정합성

| 스키마 | 실제 구조 | 이 기준과의 정합 |
|---|---|---|
| `dist/assets/data/search.json` (고정 주소, `config.search_index_path`) · `search-<build_id>.json` | `{generated_at, build_id, entries[]}` — entry 공통: `kind` · `cat` · `lang` · `title` · `url` · `keys` (선택: `slug` · `sub` · `badge` · `img` · `color` · `genre` · `updated` · `state` · `related_badge` · `ui`). `keys` 는 제목·약칭(`GAME_SEARCH_ALIASES`·tool `keywords`/`aliases`/hub slug·guide `search_blob`+태그)을 공백으로 이은 문자열 | 0건 원인 분류는 `title`·`keys`·`sub` 기준. 검색 비교는 `normalize()`·공백 무시(`squish`)·초성(`initials`) — 2.3.2 와 같은 규칙 |
| 로컬 이벤트 (`nexa:analytics:v1`) | `events[]`: `{e, t, q, results, lang}` (검색 이벤트) · `searches.terms[q]`: `{n, empty, last}` · `searches.total/empty` · 최대 120건·40종 | 2.3.1~2.3.3 계산의 입력과 일치. `t`=epoch ms 이므로 KST 변환 가능 |
| GA4 전송 payload | `search`/`search_no_result`: `{results, lang, has_q, q_len, page_location, page_referrer:""}` | 원문 `q` 없음 → 2.3.1 결론(검색어별 지표는 GA4 불가)과 일치 |
| **`results` 판정 주의 ①** | `chrome.js countResults()` 는 문서의 **첫 번째** `[data-search-results]` 자식 수와 첫 `[data-search-empty]` 표시 여부를 읽음. 홈 허브는 검색창이 2개(`#q-inline` 인라인 + `#q-overlay` 오버레이) → 오버레이로 검색해도 인라인 목록을 읽을 수 있음 | 해당 페이지의 `results`·0건 판정은 참고값. 109-A 미수정(공통 JS 수정은 110/112 후속) |
| **`results` 판정 주의 ②** | 목록 요소가 없으면 `countResults()` 가 `-1` 을 반환하고 `empty=false` 처리 → GA4 에 `results:-1` 이 갈 수 있음 | 집계 시 `results < 0` 은 "판정 불가"로 제외하고 `search` 건수에 넣지 않거나 별도 표기 |
| `search` 이벤트 발생 페이지 | `[data-search-input]` 이 있는 페이지(허브 인라인 + 전 페이지 검색 오버레이). 허브 안내 검색 필터(캐릭터·임무 등)는 별도 이벤트 없음 | 사이트 내부 "빠른 검색" 기준 통계임을 표기 |

#### 2.3.6 0건 검색어 · 14일 KST 재검색률 리포트 양식 (수동, 표본)

```
기준일 D(KST): YYYY-MM-DD · 창: [D-13 00:00 KST, D+1 00:00 KST) · 원천: GA4 집계 / 로컬 표본(브라우저 수)
GA4(집계): 검색 실행 N건 · 0건 M건 · zero_result_rate X.XX% · q_len 버킷 분포 ...
0건 검색어 TOP 20(로컬 표본): 검색어(정규화) | n | empty | empty율 | sessions | 마지막 KST | 0건 후 재검색
14일 KST 재검색률: 검색어 기준 X.XX% (재검색 n / 검색 n) · 사용자 기준 X.XX% (n / n) · 0건 후 재검색률 X.XX% (n / n)
한계: 로컬 표본 브라우저 k대 · events 120건 상한 · terms 40종 상한 · GA4 에는 검색어 원문 없음
```

#### 2.3.7 112-A 전에 결정이 필요한 것

1. 사이트 전체 검색어 통계를 **자동**으로 얻을지(익명 집계 엔드포인트 등 — 현재 백엔드 없음, 원문 q 미전송 원칙과의 정합 필요) 아니면 GA4 0건 비율 + 로컬 표본으로 갈지.
2. `results` 판정 주의 ①(첫 목록 읽기) · ②(`-1`)를 110/112에서 고칠지(공통 `chrome.js` 수정 → 107-B/109-B 뮤즈·본부 승인 범위).
3. "14일 KST 재검색률"의 주 지표(검색어 기준)를 공식 KPI로 확정할지(보조: 사용자 기준·0건 후 재검색률).

### 2.4 109~110차 보조 운영팩(`NEXA 검색·쿠폰·온보딩 개선 운영팩`) 체크 항목 대조

| 운영팩 항목 | 담당·차수 | 현재 코드·데이터 기준 사실 | 판정 |
|---|---|---|---|
| 1. 결과 0건 검색어 대응 별칭 초안 (실버 팰리스 ㅅㅂㅍㄹㅅ·은색궁전·활력240·신시아·시계탑·거울시계 / LoL ㅈㅂㄹ·아수라장·증강3택·보석건틀릿 / 포켓몬 ㅍㅋㅁ·포챔스·상성표·4배약점 / 쿠폰 10M1NTRNR 등) | **110-A(피클)** — 109-A 미변경 | 현재 `dist/assets/data/search.json` 399 entry 문자열에 `신시아`·`아수라장`·`포챔스`·`상성표`·`증바람`은 **있음**. `ㅅㅂㅍㄹㅅ`·`은색궁전`·`활력240`·`시계탑`·`거울시계`·`ㅈㅂㄹ`·`증강3택`·`보석건틀릿`·`ㅍㅋㅁ`·`4배약점`·`10M1NTRNR`은 **`keys` 문자열에 없음**(초성 `ㅍㅋㅁ` 등 일부는 `search.js` 가 제목 초성에서 동적으로 매칭 가능) | 110-A 대기(미반영, 의도) |
| 2. 0건 검색 UI 문구 3언어(1줄 안내 + 고정 CTA 3종 + 제보 링크) | **110-B(뮤즈) / UI** — 109-A 미변경 | 현재 문구는 `data/i18n.json`: `hub.search.empty` "일치하는 게임·페이지가 없습니다." + 추천 칩(`empty_suggest`·`empty_tools`) + `empty_report` "찾는 정보가 없나요? 제보·문의하기". 운영팩의 1줄 안내·고정 CTA 3종(`/codes/`·`/silver-palace/`·`/lol/`)과는 문구·구성이 **다름** | 미반영(110 차수) |
| 3. 비공개 Google Sheets missions **10열 스키마** (`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url`) | 109~110차 운영 체크 | `data/game-data/silver-palace/missions.json` 52행(전부 `status:"published"`)에 **10열 모두 존재** + 현재 스키마의 `category`·`likes`·`tip` 3열 추가(총 13열). 빌드 `scripts/game_data.py`: `slug` 필수·중복 검사, `status ∈ {published, draft}`, `category`·`title` 필수, `steps` 비어 있지 않은 배열 검사 → 문제 있으면 `GameDataError` 로 **빌드 중단(fail-fast, 로그만 남기고 통과 아님)**. 허브 `getPublishedMissions()`: `status==="published"`·필수 6필드(`slug`·`title`·`next_action`·`location_or_requirement`·`game_version`·`verified_at`)·`slug` 중복 제거로 필터(조용히 제외, 로그 없음) | **스키마·published 필터: 충족 / 시트 연동·캐시: 미구현** |
| 3-1. 비공개 Google Sheets 실시간 조회 · `published` 만 노출 · `draft` 즉시 제외 | 〃 | 현재 missions 는 **정적 JSON 을 빌드에 번들**(`SP_SECTION("missions","rows")`) — Google Sheets API 호출·시트 동기화 코드 **0건**(`sheets.googleapis.com` 없음, 서버/백엔드 없음) | **미구현** (정적 번들) |
| 3-2. 300초(5분) 캐시 유지 · 일시 조회 실패 시 직전 유효 캐시(Stale) 폴백 | 〃 | 네트워크 조회 자체가 없어 해당 캐시·폴백 로직 **없음**. `_headers` 의 `/assets/data/*` 는 `Cache-Control: public, max-age=300`(정적 자산 5분 캐시)만 있음 | **미구현** (정적 자산 5분 캐시만 존재) |
| 4-1. GA4 동의 전 미전송 유지 | 〃 | 2.2.A4 · `tests/092a` 31 · `e2e_measurement_091a` 38 통과 | **✅ 충족** |
| 4-2. GA4 동의 후 1회 집계 확인 | 〃 | 2.2.A5 (코드·모의 테스트 충족, 실측은 연결 후) | ✅ 충족(실측 대기) |
| 4-3. 대소문자 404: `/Ko/` 등 대문자 경로 소문자 리다이렉트 유지 | 〃 | 2.2.C — 운영 `/Ko/` 404, 404 페이지에 리다이렉트 스크립트 없음 | ❌ **미구현** |
| 4-4. 릴리스 검증(`build.py --clean` · `check_build.py` 오류/경고 0 · `run_js_tests.py` 통과) | 〃 | 4장 검증 결과 | **✅ 충족** |

---

## 3. 변경 파일

| 파일 | 변경 |
|---|---|
| `docs/109a-integration-and-measurement-readiness.md` | 신규 — 이 문서 (4-PR 통합 점검 + 측정·검색 품질 준비 기준 + 운영팩 대조) |
| `tests/109a/test_109a_readiness.py` | 신규 — 읽기 전용 회귀 테스트 (config·로더 게이트·검색 이벤트/프라이버시·검색 JSON 스키마·missions 스키마·문서 기준·미구현 항목 사실 고정) |

- 코드·데이터·워크플로·`config.json`·`dist/**` 커밋 0건. #185~#188 브랜치·109-B(뮤즈) 범위·110차 데이터/UI 범위 무수정.

## 4. 검증 결과 (109-A 브랜치, 2026-12-24 KST)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · **오류 0 · 경고 0** |
| `python3 tests/109a/test_109a_readiness.py` | ✅ 전 항목 통과 (아래 5장의 검증 기준) |
| `python3 tests/094a/test_coupon_pages_094a.py` | ✅ 172 passed · 0 failed |
| `python3 tests/096a-consistency/test_096a_consistency_audit.py` | ✅ 39 passed · 0 failed |
| `python3 tests/103a/test_103a_coupon_source.py` | ✅ 23 passed · 0 failed |
| `python3 tests/091a/test_measurement_091a.py` | ✅ 49 passed · 0 failed |
| `python3 tests/091a/test_ga4_runtime_091a.py` | ✅ 59 passed · 0 failed |
| `python3 tests/091a/e2e_measurement_091a.py` (Playwright, 더미 `G-TEST091A`, 외부 통신 0) | ✅ 38 passed · 0 failed — 동의 전 로더 0 · 허용 후 1회 · 거부/철회 · DNT/GPC · 로컬 0 |
| `python3 tests/092a/test_privacy_consent_092a.py` | ✅ 31 passed · 0 failed |
| `python3 tests/092a/test_meta_order_092a.py` | ✅ 12 passed · 0 failed |
| `python3 tests/092a/test_privacy_policy_092a.py` | ✅ 18 passed · 0 failed |

- e2e 환경: `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu FONTCONFIG_PATH=/workspace/.deblibs/root/etc/fonts PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright`.
- 4중 통합(임시 트리) 검증 결과는 1.3절.

## 5. 남은 결정 · 후속 (109-A 범위 밖)

1. **110-A(피클)**: 0건 검색어 대응 별칭 데이터(`data/`·`tests/`) 보강 — 2.4의 1번 미반영 항목.
2. **110-B(뮤즈)**: 0건 검색 UI 문구·CTA — 2.4의 2번 미반영 항목.
3. **대소문자 404 소문자 리다이렉트**: 미구현 — 2.2.C 제안(404 스크립트 1줄 + 테스트 갱신)을 110 또는 별도 승인으로 진행.
4. **missions Google Sheets 연동·300초 캐시·Stale 폴백**: 미구현(현재 정적 JSON 번들). 정적 사이트에 서버가 없어 시트 조회는 백엔드/워커 또는 빌드 시 동기화 중 하나를 먼저 결정해야 함.
5. **14일 KST 재검색률 자동 집계 방식**: 2.3.7 결정 필요. 그때까지는 GA4 일별 0건 비율 + 로컬 표본 기준으로만 기록하고 수치 추정 금지.
6. **`results` 판정 주의 ①·②**: 2.3.5 — 공통 `chrome.js` 수정 범위(110/112).
