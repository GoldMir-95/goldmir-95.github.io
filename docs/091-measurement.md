# 091-A 운영 트래픽·검색 성과 측정 준비 — 무료 수동 연결·지표 정의·체크리스트

> **상태**: 코드·검증 준비 완료 (2026-12-23 KST). **실제 분석 계정 연결·인증값 입력·운영 배포는 하지 않았습니다.**
> 목표는 [091-A] **일 방문자 1,000명** 판정에 필요한 지표를, 무료 도구만으로 재현 가능하게 모으는 것입니다.
> 이 문서에는 **어떤 트래픽 수치도 추정으로 적지 않았습니다.** 연결 전이라 현재 값은 "없음(측정 전)"입니다.
>
> - 기준: `feat/p1-launch-seo-foundation` `b1a75e7bf81977570b093db7f193a84403ccefa3` (#152)
> - 작업 브랜치: `feat/091a-measurement-prep`
> - 관련 코드: `scripts/build.py` · `site/static/js/chrome.js` · `config.json`(`_notes`·예시 키) · `tests/091a/`

---

## 1. 지금 상태 (2026-12-23)

| 항목 | 상태 | 근거 |
|---|---|---|
| 운영 주소 / 호스트 | `https://goldmir-95.github.io` (호스트 `goldmir-95.github.io`) | `config.json site_origin` |
| GA4 | **기본 비활성** · 측정 ID 없음 (`analytics.enabled=false`, `ga4_id=""`) | `config.json` · `dist` HTML 135개에 `googletagmanager`·`gtag(` 0건 |
| Cloudflare Web Analytics | 미연결 (`cloudflare_token=""`) | `config.json` |
| Google 소유확인 | HTML 파일만 있음 (`google_html_file: googlee88fcb860325bbc7` → `dist/googlee88fcb860325bbc7.html`) · **메타 값은 비어 있음** | `config.json verification` · `tests/091a` |
| Naver 소유확인 | **값 없음** (`verification.naver=""`) | `config.json` |
| Bing 소유확인 | **값 없음** (`verification.bing=""`) | `config.json` |
| robots.txt | 있음 — `User-agent: *` · `Allow: /` · `Sitemap: https://goldmir-95.github.io/sitemap.xml` | `dist/robots.txt` |
| sitemap.xml | 있음 — 128 URL, 전부 `lastmod`·`hreflang` 포함 | `dist/sitemap.xml` |
| canonical | 소유확인 HTML 파일을 뺀 dist HTML **134개 모두 정확히 1개**, 전부 운영 origin 절대 URL, `og:url`과 일치 | `tests/091a/test_measurement_091a.py` |
| 개인정보처리방침 | 운영 본문(`data/pages.json`)은 **미수정** · 수정 초안만 `docs/privacy-policy-draft.md` | #152 |
| 현재 측정값 | **없음 (측정 전)** — GA4·Search Console·네이버 모두 미연결. 추정 금지 | — |

---

## 2. 이번 작업(091-A)으로 보강한 것

### 2.1 GA4 호스트 가드 (089 AdSense 가드와 같은 원칙)

기존 #152 의 GA4 스니펫은 `enabled=true` + 유효한 `ga4_id` 면 **정적 `<script async src="https://www.googletagmanager.com/gtag/js?...">`** 를 모든 HTML에 그대로 넣어서, 로컬 미리보기에서도 로더가 요청될 수 있었습니다. 091-A 에서 다음처럼 바꿨습니다.

- `scripts/build.py`
  - `GA4_SCRIPT_URL` · `GA4_ID_RE` (`G-[A-Z0-9]{4,}`) · `ANALYTICS_PROD_HOST`(= `config.site_origin` 호스트) · `NON_PROD_HOST_SUFFIXES` · `is_production_hostname()`
  - `ga4_loader_snippet(ga4_id, host)` — **인라인 호스트 가드·동의 우선 로더**(092-A 반영):
    1. `window.__NEXA_ANALYTICS_HOST__ = '<운영 호스트>'` · `window.__NEXA_ANALYTICS_CONFIGURED__ = true` (chrome.js 게이트용 계약)
    2. `location.protocol === 'file:' || location.hostname !== '<운영 호스트>'` → **즉시 종료** (로더 스크립트·`dataLayer`·`gtag`·배너 모두 만들지 않음 → 요청 0건)
    3. `navigator.doNotTrack === '1'` · `window.doNotTrack === '1'` · `navigator.globalPrivacyControl === true` → **배너도 없이 종료**
    4. `localStorage` 없음 → 종료. `nexa:analytics:consent` 가 `"granted"` 가 아니면(미선택·`"denied"`) gtag.js 0건. `nexa:analytics:optout === '1'` 인 사람도 0건
    5. 선택 전에는 하단 선택 배너(`#nx-consent`, 허용 `#nx-consent-allow` / 거부 `#nx-consent-deny`)를 보여줍니다. 선택이 저장되면 배너를 닿고 작은 `통계 설정` 버튼(`#nx-consent-open`)만 남기며, 다시 열어 허용·거부를 바꿀 수 있습니다(철회 경로)
    6. `consent === "granted"` 일 때만 `dataLayer`/`gtag` 생성 → `gtag('js', new Date())` → `gtag('config', ID, {send_page_view:false})` → `document.head.appendChild(script)`
    7. **기본 OFF 그간(`analytics.enabled=false`)에는 스니펫 자체가 없어 배너·버튼·`nx-consent` 문자열 0건**
  - `Site.ga4_snippet()` — `enabled is True` + 유효 `ga4_id` + **운영 호스트가 `is_production_hostname()` 일 때만** 로더를 반환. `site_origin` 이 `localhost`·`127.0.0.1`·`::1`·`*.test`·IP 리터럴 등이면 경고만 남기고 **빌드 단계에서도 넣지 않음**.
  - `analytics_snippet()` 은 `ga4_snippet()` + `cloudflare_token` + AdSense 가드 로더 순서로 합칩니다.
  - **독립 허브 14종(`site/extra/*`)에도** 같은 GA4 로더를 `</body>` 앞에 주입합니다(운영 호스트 가드 동일, `enabled=false`면 빈 문자열이라 산출물 변화 0). 독립 허브에는 기존 자체 AdSense 로더가 있으므로 AdSense 로더는 중복 주입하지 않습니다.
  - 루트 `index.html`(언어 리디렉트)은 중복 page_view를 만들 수 있어 GA4 로더를 넣지 않고, 소유확인 메타만 주입합니다.

- `site/static/js/chrome.js`
  - `ga4HostAllowed()` — `window.__NEXA_ANALYTICS_HOST__` 가 있으면 `location.hostname` 과 **같을 때만** gtag 로 전달. (마커가 없는 기존 테스트·임베드 환경은 예전처럼 `gtag` 존재만 봄.) 로컬 호스트에서 어떤 이유로든 `gtag` 함수가 생겨 있어도 전달 0건.
  - `cleanPageLocation()` — gtag 로 넘기는 `page_location` 을 **쿼리·해시를 뺀 `origin + pathname`** 으로 명시 지정(GA4 가 자동으로 붙이는 `document.location` 전체 URL 덮어쓰기).
  - `forward()` — gtag 이벤트 payload 에 `page_location`(정제된 주소) 과 `page_referrer: ""` 를 함께 넣어, 자동 수집되는 referrer 원문(쿼리·토큰·이메일 포함 가능)을 덮어씁니다.
  - 기존 안전장치 유지: `sanitizeForForward()` · `SAFE_KEYS` · `scrubPII()` · `window.__NEXA_PV_SENT__`(로컬 문서당 page_view 1회) · `nexa:analytics:optout` · DNT/GPC · `nexa:analytics:v1`(브라우저 로컬 통계).
  - **092-A 명시적 동의**: `analyticsConsentGranted()` — 로더가 있는 페이지(`__NEXA_ANALYTICS_CONFIGURED__`)에서는 `nexa:analytics:consent === "granted"` 이고 `optout !== "1"` 이며 `__NEXA_ANALYTICS_REVOKED__` 가 아닐 때만 gtag 전달(동의 전·거부·철회 0건). `__NEXA_PV_FORWARDED__` 로 문서당 외부 page_view 1회 보장. `onConsentGranted()` — 페이지를 연 뒤 배너에서 허용을 누른 경우 그 문서의 page_view 를 1회 보정 전송(이미 보냈으면 0건).
  - `window.NEXA_ANALYTICS.sink`(개발자 훅)와 `window.NEXA_TRACK(name, params)` 동작은 그대로이며, sink 로 가는 값도 sanitize 후 값만 갑니다.

### 2.2 구글·네이버 소유 확인 지원 (기존 보존 + 보강)

- 기존 `verify_tags()` 는 `verification.google` → `<meta name="google-site-verification">`, `verification.naver` → `<meta name="naver-site-verification">`, `verification.bing` → `<meta name="msvalidate.01">` 을 **이미 지원**하고 있었습니다(보존).
- 보강: `verify_meta_items()` / `verify_tags()` 가 **앞뒤 공백을 제거한 값만** 출력합니다 — `"   "` 같은 공백만 있는 값은 **빈 content 메타를 만들지 않음**. 기본 dist 에는 `google-site-verification`·`naver-site-verification`·`msvalidate.01` 0건, `content=""` 인증 메타 0건.
- 보강: `inject_verify_tags()` — `base.html` 을 쓰지 않는 **루트 `index.html` 과 독립 허브 14종 `<head>`** 에도 같은 메타를 넣습니다(운영 호스트 `/`·`/codes/` 등에서 메타 방식 소유확인이 되게). 원본에 같은 이름의 메타가 이미 있으면 그대로 두고 중복 주입하지 않습니다.
- 기존 Google HTML 파일 방식도 그대로 보존: `verification.google_html_file = googlee88fcb860325bbc7` → `dist/googlee88fcb860325bbc7.html` 본문 `google-site-verification: googlee88fcb860325bbc7.html`.
- **인증값은 비밀값에 가깝습니다.** 실제 값은 `config.json`(로컬)에만 넣고, 공개 PR·이슈·채팅 본문에는 붙이지 마세요. 테스트는 더미 값(`dummy-google-091a` 등)만 씁니다.

### 2.3 GA4 로 보내는 이벤트와 값 (모의 전송으로 확인한 실제 payload)

모든 gtag 이벤트에는 공통으로 `page_location`(쿼리·해시 제거한 `https://goldmir-95.github.io/<path>`)과 `page_referrer: ""` 가 붙습니다.

| 이벤트 | 발생 시점 | 전송되는 안전 필드(원문은 전송 안 함) |
|---|---|---|
| `page_view` | 문서 로드 시 **문서당 1회** (`__NEXA_PV_SENT__`, 이중 초기화도 1회) | `path` · `lang` · `page` · `game` · `page_location` · `page_referrer` |
| `search` / `search_no_result` | 검색 입력 800ms 정지 또는 Enter (결과 0건은 `search_no_result`) | `results` · `lang` · `has_q` · `q_len`(검색어 원문 `q` **미전송**) |
| `search_select` | 검색 결과(`a.quick-result`) 클릭 | `has_title` · `title_len` · `has_q` · `q_len` · `path` · `lang` |
| `select_game` | 게임 카드(`[data-slug]`) 클릭 | `slug` · `path` · `lang` |
| `select_item` | 도구·타일 링크 클릭 | `has_item` · `item_len` · `has_label` · `label_len` · `path` · `lang` |
| `favorite_toggle` | 즐겨찾기 토글 | `slug` · `on` |
| `tool_complete` | 완료 행동 — 현재는 복사 버튼(`[data-copy]`) 클릭 시 `copy/copy`. 도구에서 `NEXA_ANALYTICS.trackComplete(tool, action)` 로 호출 | `tool` · `action` · `game` · `lang` |
| (직접) | `window.NEXA_TRACK('custom_event', {...})` | 화이트리스트(`SAFE_KEYS`)만 |

**보내지 않는 것(코드로 보장, 모의 전송 테스트 확인)**:
- 검색어 원문 `q`, 제목·라벨·항목명 원문(존재/길이 버킷으로만), 이메일·전화번호 형태(`scrubPII`), 허용 목록 밖 키(`ref`·`memo`·`email` 등), `href`/`path` 의 쿼리·해시, 전체 URL(`?q=...`·`#...`), `document.referrer` 원문.
- GA4 의 자동 수집(향상된 측정)을 피하기 위한 **GA4 속성 설정 필수 항목**은 5.3 절 참고.

### 2.4 로컬 통계(`nexa:analytics:v1`) — 기존 기능 확인

- 브라우저 `localStorage` 에만 남는 기존 통계입니다(서버 전송 없음). 기록: `pageviews.paths/langs`, `searches.terms`(원문 검색어는 **로컬에만** 저장), `clicks.items`, `favorites`, 최근 이벤트 120건, 세션 수.
- 끄기/지우기: `window.NEXA_ANALYTICS.setEnabled(false)` → `nexa:analytics:optout="1"` 저장 + `nexa:analytics:v1` 삭제 → 다음 로드부터 수집·gtag 로더 0건. `setEnabled(true)` → 옵트아웃 제거(092-A 부터는 **동의(`consent=granted`)도 함께 있어야** gtag 로더가 동작). DNT/GPC 가 켜져 있으면 자동 수집 안 함.
- 방문 통계 동의(092-A): 배너에서 **허용** → `nexa:analytics:consent="granted"` · **거부/철회** → `consent="denied"` + `optout="1"` + 로컬 통계 삭제(이미 로드한 gtag 스크립트는 이후 이벤트 전달 정지). 선택 전·거부·철회·DNT·GPC·로컬에서는 gtag.js 요청 0건.
- 브라우저별 수치는 집계값이 아니므로 **사이트 전체 비율·방문자 수로 쓸 수 없습니다**. 사이트 전체 지표는 GA4·Search Console·네이버에서만 읽습니다.

---

## 3. 무료 수동 연결 절차 (운영자가 직접)

> 아래 작업은 **계정 로그인·소유확인·운영 배포**가 필요하므로 이 작업(091-A)에서는 대행하지 않았습니다.
> 운영 배포(`source` 병합·배포)는 메인/사용자 승인 몫입니다.

### 3.1 Google Search Console (무료)

1. https://search.google.com/search-console → **속성 추가** → **URL 접두어** → `https://goldmir-95.github.io/`.
2. 소유확인 — 둘 중 하나:
   - **HTML 파일(현재 설정됨)**: `config.json verification.google_html_file` 값이 `googlee88fcb860325bbc7` 이면 빌드가 `dist/googlee88fcb860325bbc7.html` 을 만듭니다. 배포 후 `https://goldmir-95.github.io/googlee88fcb860325bbc7.html` 이 정확히 한 줄(`google-site-verification: googlee88fcb860325bbc7.html`)로 열리는지 확인하고 콘솔에서 **확인**.
   - **HTML 태그(선택)**: 콘솔이 준 `content` 값만 복사 → 로컬 `config.json verification.google` 에 넣음 → 빌드·배포 → `<head>` 에 `<meta name="google-site-verification" content="...">` 출력 확인 → 콘솔에서 **확인**. (루트 `/`·독립 허브 `/codes/` 등에도 091-A 로 자동 주입됩니다.)
3. **사이트맵**: 색인 → 사이트맵 → `https://goldmir-95.github.io/sitemap.xml` 제출. `robots.txt` 의 `Sitemap:` 줄도 같은 주소입니다.
4. 색인·실적 데이터는 수집·처리에 시간이 걸립니다(실적 보고서는 보통 2–3일 지연).

### 3.2 Naver 서치어드바이저 (무료)

1. https://searchadvisor.naver.com → 로그인 → **웹마스터 도구 → 사이트 등록** → `https://goldmir-95.github.io/`.
2. 소유확인 — **HTML 태그(메타) 방식 권장**: 화면의 `content` 값(또는 `naver-site-verification` 메타의 content)을 로컬 `config.json verification.naver` 에 넣음 → 빌드·배포 → `<head>` 출력 확인 → **확인**.
   - Naver 는 HTML 파일 업로드 방식도 제공하지만 이 빌더는 Google 용 파일만 자동 생성합니다. 메타 방식으로 하면 base.html 페이지·루트·독립 허브에 자동 적용됩니다.
3. **요청 → 사이트맵 제출**: `https://goldmir-95.github.io/sitemap.xml`. `robots.txt` 도 함께 확인.
4. 리포트 → **콘텐츠 노출 및 클릭**: 노출수·클릭수·CTR(클릭수 ÷ 노출수 × 100)·검색어·웹문서 상위 30(클릭수 기준) 제공. 기간 1/7/30/60/90일, 보관 90일, 업데이트 기준일이 1주 전(실제로는 2–3주 전 검색 데이터)입니다.

### 3.3 Google Analytics 4 (무료)

1. https://analytics.google.com → 관리(Admin) → **계정·속성 만들기** → 측정 기준:
   - **속성 시간대: Asia/Seoul (대한민국 표준시)** — "일별(KST)" 지표의 날짜 경계를 KST 로 맞추기 위해 처음에 정확히 설정합니다.
   - 통화: KRW(원) (참고용).
2. **데이터 스트림** → 웹 → 사이트 URL `https://goldmir-95.github.io` → **측정 ID `G-XXXXXXXXXX`** 확인.
3. 속성 설정 (권장·필수 항목):
   - **향상된 측정(Enhanced measurement)**: 아래 두 항목을 **끄기**.
     - "브라우저 기록 이벤트에 따른 페이지 변경"(Page changes based on browser history events) — 이 사이트는 필터·검색에서 `history.replaceState` 를 쓰므로 `send_page_view:false` 여도 GA4 가 **자동 page_view 를 중복 전송**하고, 그때 `page_location` 은 쿼리가 포함된 전체 URL 이 됩니다.
     - "사이트 검색"(Site search) — GA4 가 URL 의 `q` 같은 검색 파라미터를 자동으로 `search_term` 으로 수집할 수 있어 **검색 원문 유출** 위험이 있습니다.
     - 자동 `page_view`·`scroll`·`outbound click` 등도 우리가 보내는 이벤트만 쓰려면 향상된 측정 자체를 끄는 것을 권장합니다(최소한 위 2개는 반드시 끔).
   - **데이터 보관(Data retention)**: 무료 등급 최대 14개월로 설정(=14 months) — 90일 기본값이면 추세 비교가 어렵습니다.
   - **맞춤 정의(Custom definitions) → 맞춤 측정기준(이벤트 범위)**: 다음을 등록해야 보고서에서 쓸 수 있습니다 — `path`, `page`, `game`, `tool`, `action`, `lang`, `results` (선택: `has_q`, `q_len`, `slug`, `on`). 등록 전 이벤트는 소급되지 않으므로 **GA4 를 켜기 전에** 만들어 둡니다.
   - **데이터 수집 및 수정 → 데이터 필터**: 내부 트래픽(개발자 IP) 제외·테스트 데이터 필터 설정(6.4 절).
4. 로컬 `config.json`:
   ```json
   "analytics": { "enabled": true, "ga4_id": "G-XXXXXXXXXX", "cloudflare_token": "" }
   ```
   실제 ID는 공개 PR·이슈·채팅에 쓰지 않고 로컬 설정에만 넣습니다. 저장소에 커밋할 때는 `enabled=false`·빈 ID 상태(기본)를 유지하세요 — **켜는 것은 운영자가 배포 시점에 결정**합니다.
5. `python3 scripts/build.py --clean` → `python3 scripts/check_build.py`(오류 0·경고 0) → `python3 tests/run_js_tests.py` → `python3 tests/091a/*.py` → `python3 tests/092a/*.py` → 배포(메인/사용자 승인).
6. 확인: GA4 **실시간(Realtime)**·**DebugView** 에서 `page_view` 확인. 브라우저 DevTools Network 에서 `googletagmanager.com/gtag/js?id=G-...` 요청이 **운영 호스트 + 동의 후에만 1회**인지 확인.

### 3.4 Bing Webmaster Tools (선택, 무료)

- `config.json verification.bing` 에 `msvalidate.01` 값 → 빌드·배포. `<meta name="msvalidate.01">` 이 자동 출력됩니다(값이 있을 때만).

### 3.5 Cloudflare Web Analytics (선택)

- `config.json analytics.cloudflare_token` 에 토큰을 넣으면 `static.cloudflareinsights.com/beacon.min.js` 가 추가됩니다. 현재는 미연결 비어 있음.

### 3.6 미연결 항목 (현재)

| 항목 | 상태 |
|---|---|
| GA4 계정·속성·측정 ID | **미연결** (`analytics.enabled=false`, `ga4_id=""`) |
| Search Console 속성 등록·소유확인 승인 | **미확인/미연결** (`verification.google=""`, HTML 파일은 빌드에 있음) |
| Naver 소유확인 | **미연결** (`verification.naver=""`) |
| Bing 소유확인 | **미연결** (`verification.bing=""`) |
| Cloudflare 토큰 | **미연결** (`cloudflare_token=""`) |
| 동의 배너/동의 관리 | **구연됨(092-A, 기본 OFF에서는 배너 0건)** — 운영자가 GA4를 켜면 첫 방문에 허용/거부 배너·`통계 설정` 버튼 제공. 키: `nexa:analytics:consent`·`nexa:analytics:optout` · DNT/GPC 존중 |
| 개인정보처리방침 본문 반영 | **미반영** — 3언어 변경안은 `docs/092-privacy-and-integration.md` 2장 (운영자 확인 후 반영) |
| 검색 성과 수치(노출·클릭·CTR)·일 방문자 | **측정 전 — 수치 없음** (추정 금지) |

---

## 4. 개인정보 안내·동의 선행 조건

GA4 를 켜기 **전에** 아래가 먼저 맞춰져야 합니다.

1. **개인정보처리방침 반영**: 현재 운영 방침(`data/pages.json` `pages.privacy`, 수정일 2026-12-15)은 "방문 통계를 켜면 Google Analytics 또는 호스팅 통계로 페이지 조회 수 같은 집계 값만 확인" 수준입니다. `docs/privacy-policy-draft.md` 의 수정 초안(방문 통계 문단·쿠키·브라우저 저장소·외부 스크립트·이용자 선택)을 운영 방침에 반영하고 수정일·3개 언어를 갱신해야 합니다(반영 여부·시점은 메인/사용자 결정).
2. **쿠키와 동의 (092-A 반영됨)**: GA4 는 기본적으로 `_ga` 계열 제3자 쿠키를 사용합니다. **현재 구현은 "기본 OFF + 명시적 동의"** — 운영 호스트에서 GA4 가 켜졌을 때만 선택 배너를 보이고, 이용자가 허용(`nexa:analytics:consent="granted"`)한 경우에만 gtag.js 를 로드합니다. 거부(`"denied"`)·철회(`optout="1"`)·DNT/GPC·로컬 0건. EEA·영국 등 사전 동의 지역에는 이 구조가 호환되지만, 추가 법적 문구·Consent Mode 가 필요한지는 운영자·법률 판단입니다(`docs/092-privacy-and-integration.md` 2.3).
3. **데이터 최소화 (이미 코드로 보장)**:
   - 보내는 값: `path`·`lang`·`page`·`game`·`tool`·`action`·`slug`·`on`·`results` + 존재/길이 버킷(`has_*`·`*_len`) + 정제된 `page_location`(쿼리·해시 없음) + 빈 `page_referrer`.
   - 보내지 않는 값: 검색어 원문, 제목·라벨 원문, 이메일·전화번호, `href`/`path` 쿼리·해시, 전체 URL, referrer 원문, 허용 목록 밖 키.
4. **이용자 선택**: 동의 전·거부(`consent="denied"`)·철회(`nexa:analytics:optout="1"`)·DNT/GPC 면 gtag.js 조차 받지 않음. 허용 후에도 화면 아래 `통계 설정` 버튼에서 언제든 바꿀 수 있음. `NEXA_ANALYTICS.setEnabled(false)` 로 옵트아웃·로컬 데이터 삭제.
5. **문의 창구**: `config.contact_email`(goldmir100@gmail.com) 이 방침에 표시됩니다.

---

## 5. 지표 정의 (수치 추정 금지)

### 5.1 KST 일별 전체 사용자(중복 제거)

- **정의**: 해당 **KST 달력일 00:00:00–23:59:59**(Asia/Seoul) 에 사이트에서 이벤트를 1회 이상 보낸 **고유 사용자 수**(GA4 의 **Total users / 전체 사용자** 지표).
  - 같은 사용자가 그날 여러 세션·여러 페이지를 봐도 **1명**으로 중복 제거됩니다.
  - GA4 의 사용자 구분은 로그인이 없으므로 **브라우저·기기 단위**(GA4 가 발급한 클라이언트 식별)입니다. 같은 사람이 PC·폰을 쓰면 2명으로 셀 수 있습니다 — **사람 단위 완전 중복 제거는 아닙니다**(한계).
- **어디서**: GA4 → **탐색(Explore)** → 행 = `Date`, 값 = `Total users` (또는 보고서 → 참여도 → 개요 일별 그래프). GA4 날짜 차원은 **속성 시간대(Asia/Seoul)** 기준입니다. (표준 보고서는 24–48시간 지연으로 마무리될 수 있고, 즉시 확인은 실시간·DebugView.)
- **목표 판정**: [091-A] **일 방문자 1,000명** = 이 지표의 KST 일별 값 ≥ 1,000. 판정 시 그날의 연결·배포·이벤트 등 유입 요인을 함께 기록합니다.
- **보조 확인**: 참여 세션(Engaged sessions)·Active users 는 같은 날 따로 병기할 수 있으나 목표 판정은 Total users 기준으로 고정합니다.

### 5.2 검색별 노출·클릭·CTR

- **Google Search Console → 실적(Performance) → 검색 결과 → 쿼리(검색어)**:
  - 노출수(Impressions) · 클릭수(Clicks) · CTR · 평균 게재순위.
  - **CTR = Clicks ÷ Impressions × 100** (Search Console 화면 표시 값 그대로 기록, 반올림·추정 금지).
  - 날짜 경계: Search Console 실적의 일별 날짜는 **태평양 시간(PT)** 기준(24시간 보기는 브라우저 현지 시간)이므로 5.1 의 KST 일별 사용자와 하루 경계가 정확히 일치하지 않습니다. 데이터는 보통 2–3일 지연 후 보이며, 소량 검색어는 개인정보 보호로 일부 생략됩니다.
- **Naver 서치어드바이저 → 리포트 → 콘텐츠 노출 및 클릭**:
  - 웹 검색 영역의 노출수·클릭수·CTR(클릭수 ÷ 노출수 × 100). 1/7/30/60/90일, 최근 90일 데이터만, 업데이트 기준일이 1주 전(2–3주 지연).
  - 검색어별 전수 표는 없고 **클릭수 상위 30개 검색어·웹문서**만 제공합니다. 전수 CTR 은 **추정하지 말고** 상위 30 표와 합계(노출·클릭·CTR)를 기록합니다.
- **주의**: GA4 의 `search`/`search_no_result` 이벤트는 **사이트 내부 검색**이고 "노출"이 없으므로 위 검색 성과 지표가 아닙니다. 또한 검색 원문 `q` 는 GA4 로 전송하지 않으므로 사이트 내 검색어 순위는 집계할 수 없습니다(로컬 통계에서만 브라우저별로 볼 수 있음).
- **기록 양식(주간)**: 날짜 | 구글 노출 | 구글 클릭 | 구글 CTR | 네이버 노출 | 네이버 클릭 | 네이버 CTR | 눈에 띈 검색어(상위) | 그 주 변경사항.

### 5.3 랜딩별 도구 이용률

- **랜딩 페이지**: 그 세션의 **첫 `page_view` 의 `path`** (GA4 기본 제공 "랜딩 페이지 / Landing page" 세션 차원과 같은 개념). 이 사이트는 `path` 가 `/codes/`·`/lol/`·`/silver-palace/`·`/pokemon/` 처럼 쿼리·해시 없는 안정 주소입니다.
- **도구 이용(완료 행동)**: 세션 안에서 `tool_complete` 이벤트를 1회 이상 보낸 것. **현재 `tool_complete` 는 복사 버튼(`[data-copy]`) 클릭 시 `tool=copy`·`action=copy`** 로만 발생합니다. 도구별로 더 세밀히 재려면 그 도구가 `NEXA_ANALYTICS.trackComplete('<tool>', '<action>')` 를 호출하도록 각 담당 영역에서 추가하면 됩니다(이 작업 범위 밖).
- **정의(사용자 기준, 일별)**:
  - 랜딩 P 의 도구 이용률(%) = (랜딩이 P 인 세션을 가진 **고유 사용자** 중 그 세션에서 `tool_complete` 를 1회 이상 보낸 **고유 사용자** 수) ÷ (랜딩이 P 인 **고유 사용자** 수) × 100
- **보조 정의(세션 기준)**: (랜딩이 P 인 세션 중 `tool_complete` 를 1회 이상 보낸 세션 수) ÷ (랜딩이 P 인 세션 수) × 100 — 분모·분자 정의를 표에 항상 함께 적습니다.
- **어디서**: GA4 → 탐색(Explore) — 맞춤 측정기준 등록 후 행 = 랜딩 페이지(또는 첫 page_view 의 `path`), 값 = Total users, 필터로 이벤트 이름 `tool_complete`(사용자 기준은 세션 내 발생 여부). 등록 차원: `path`·`page`·`game`·`tool`·`action`·`lang`·`results`(이벤트 범위).
- **한계**: 현재 `tool_complete` 가 복사 완료만 잡으므로 다른 도구(계산기·지도·쿠폰 확인 등)는 이용률이 0%에 가깝게 보일 수 있습니다. 0% 를 "사용 없음"으로 단정하지 말고 "`tool_complete` 미계측 도구"로 주석합니다.

### 5.4 개발자·로컬 트래픽 제외 방법

1. **코드 차단(이미 구현·테스트됨)**: GA4 로더는 **운영 호스트(`config.site_origin` 호스트)에서만** 실행됩니다. `localhost`·`127.0.0.1`·`[::1]`·`file:`·미리보기 도메인·IP 리터럴에서는 로더 스크립트·`dataLayer`·`gtag`·수집 요청 **0건**. `chrome.js` 도 호스트가 다르면 gtag 로 전달하지 않습니다.
2. **GA4 내부 트래픽 필터**: 운영 호스트(live)에서 개발자가 직접 사이트를 보는 트래픽은 코드로 걸러지지 않으므로, GA4 **관리 → 데이터 수집 및 수정 → 데이터 필터 → 내부 트래픽(Internal traffic)** 에 개발자 기기 IP 를 등록하고, **테스트 데이터 필터**도 함께 둡니다. (모바일·VPN 로 IP 가 자주 바뀌면 IP 필터는 한계가 있습니다.)
3. **Search Console · Naver**: 운영 URL 속성만 등록하므로 로컬·미리보기 방문은 검색 성과에 섞이지 않습니다.
4. **로컬 통계(`nexa:analytics:v1`)**: 개발 브라우저에서는 `NEXA_ANALYTICS.setEnabled(false)` 또는 localStorage 삭제로 끕니다. (로컬 통계는 어차피 브라우저 밖으로 나가지 않음.)

---

## 6. 실측 전후 체크리스트

### 6.1 연결(실측) 전

- [ ] 개인정보처리방침 반영 범위·시점 확정 (`docs/092-privacy-and-integration.md` 2장 3언어 변경안 · 2.3 운영자 확인 항목).
- [ ] 동의 방식 확정 — 092-A 배너(허용/거부/철회)·DNT/GPC 기본 구현 유지 여부, EEA 등 추가 문구·Consent Mode 필요 여부.
- [ ] Search Console 소유확인 값 또는 파일 확인, Naver `verification.naver` 값 입력 (**로컬 `config.json` 에만**, 채팅·PR 본문에 값 미기재).
- [ ] GA4 속성 생성: 시간대 **Asia/Seoul** · 향상된 측정의 **브라우저 기록 페이지 변경·사이트 검색 끄기** · 데이터 보관 14개월 · 맞춤 측정기준(`path`·`page`·`game`·`tool`·`action`·`lang`·`results`) 등록 · 내부 트래픽 필터.
- [ ] `analytics.enabled=true`·`ga4_id="G-..."` 는 배포 시점에만 로컬 설정으로(저장소 기본값은 비활성 유지).
- [ ] `python3 scripts/build.py --clean` → `python3 scripts/check_build.py` **오류 0·경고 0**.
- [ ] `python3 tests/run_js_tests.py` → `python3 tests/091a/test_measurement_091a.py` → `python3 tests/091a/test_ga4_runtime_091a.py` → `python3 tests/091a/e2e_measurement_091a.py` → `python3 tests/092a/test_privacy_consent_092a.py` → `python3 tests/092a/test_meta_order_092a.py` 전부 통과.
- [ ] dist 확인: 비활성 상태에서 `googletagmanager`·`nx-consent` 0건 · 활성 상태에서 동의 전 로더 0건·배너 1개, 허용 후 로더 1회(정적 `<script async src>` 0).
- [ ] 배포(`source` 병합·배포는 메인/사용자 승인) 후 `https://goldmir-95.github.io/robots.txt`·`/sitemap.xml`·소유확인 파일 열림 확인.
- [ ] Search Console 사이트맵 제출 · Naver 사이트맵/수집 요청.
- [ ] **기준선 기록**: 연결일(KST)·그날 이전 값은 "없음(측정 전)"으로 명시.

### 6.2 연결(실측) 후

- [ ] 운영 호스트 DevTools Network: **동의 전** `googletagmanager.com` 요청 0건 + 하단 배너 표시 → **허용** 클릭 후 `googletagmanager.com/gtag/js?id=G-...` **1회**, `google-analytics.com` 수집은 GA4 기본 전송으로만 발생(수동 이벤트로 쿼리·검색어 원문 없음).
- [ ] 페이지 로드 1회당 `page_view` **1회**, `page_location` 에 `?`·`#` 없음, `page_referrer` 빈 값.
- [ ] `localhost`·`127.0.0.1`·`file:` 에서 gtag.js 요청 **0건**·배너 0건(`tests/091a/e2e_measurement_091a.py` 와 동일 절차).
- [ ] 배너 **거부** → `consent=denied`·`optout=1`·gtag.js 0건 유지. 허용 후 `통계 설정` → 거부(철회) → 리로드 시 0건, `통계 설정` → 허용 → 리로드 시 1회.
- [ ] GA4 실시간/DebugView: `page_view`·`search`·`tool_complete` 표시, `search` 에 `q` 원문 없음.
- [ ] GA4 24–48시간 후: `Date`(Asia/Seoul) × `Total users` 일별 표 → **일 방문자 1,000명 목표 판정**.
- [ ] Search Console 실적: 쿼리별 노출·클릭·CTR(PT 날짜 기준 주의) 기록. Naver 콘텐츠 노출 및 클릭: 합계·상위 30 검색어 기록.
- [ ] 랜딩별 도구 이용률 표 작성(5.3 정의·분모/분자 명시, `tool_complete` 미계측 도구 주석).
- [ ] 수치 기록 시 콘솔에서 읽은 값만 적고, 비어 있으면 **"확인 불가/데이터 없음"**으로 적기(추정 금지).

---

## 7. robots · sitemap · canonical · 소유확인 전수 점검 결과 (2026-12-23 빌드)

`tests/091a/test_measurement_091a.py` 가 dist 전체를 매번 검사합니다. 이번 빌드 결과:

- `dist/robots.txt`: `User-agent: *` · `Allow: /` · `Sitemap: https://goldmir-95.github.io/sitemap.xml`, `Disallow: /` 없음.
- `dist/sitemap.xml`: XML 파싱 정상, **128 URL**(중복 0). 모든 URL 이 운영 origin 절대 URL(쿼리·해시 0), 해당 dist HTML 존재, 각 페이지 `canonical` 과 정확히 일치, 모두 indexable(`noindex` 0), 전부 `lastmod` 와 `hreflang`(단일 언어 문서는 `x-default` 포함) 보유.
- `canonical`: 소유확인 HTML 파일(`googlee88fcb860325bbc7.html`)을 제외한 **dist HTML 134개 모두 정확히 1개**. 모두 `https://goldmir-95.github.io/...` 절대 URL, 쿼리·해시 없음, 대상 파일 존재, `og:url` 과 일치.
- **noindex 6페이지**(sitemap 미등재, 정상): `404.html`, 루트 `index.html`(언어 리디렉트), 출시 전 바로가기 4개(`ananta/`·`dednet/`·`gta-6/`·`palworld-mobile/`).
- 페이지 구성: HTML 135개 = sitemap 128 + noindex 6 + Google 소유확인 HTML 파일 1.
- 소유확인: `dist/googlee88fcb860325bbc7.html` = `google-site-verification: googlee88fcb860325bbc7.html`. 메타 인증은 설정값이 빈 기본 상태에서 **0건**(빈 `content` 출력도 0건). 더미 값 테스트에서 구글·네이버·빙 메타가 base 템플릿 페이지·루트·독립 허브 14종에 정상 출력되고 기존 메타와 중복되지 않음을 확인.
- 기본 dist(GA4 비활성): `googletagmanager.com`·`google-analytics.com`·`gtag(` 문자열 **0건** / HTML 135개 전부.

---

## 8. 공통 빌드·검증·회귀 테스트 결과 (2026-12-23 KST, 로컬 · 092-A 반영 후)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | 성공(결정적: 2회 빌드 dist 해시 동일) |
| `python3 scripts/check_build.py` | **콘텐츠 페이지 114개 · HTML 135개 · 오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | 전체 통과 (`모든 스크립트 동작 확인`, 기존 22종 + GA4 선택 연결 포함) |
| `python3 tests/091a/test_measurement_091a.py` | **49 passed · 0 failed** — 설정 게이트·호스트 가드·소유확인 메타·robots/sitemap/canonical 전수 |
| `python3 tests/091a/test_ga4_runtime_091a.py` (quickjs 모의 전송) | **59 passed · 0 failed** — 동의 전·허용·거부·철회·DNT/GPC·리로드·이중 초기화·PII 미전송·호스트 게이트 |
| `python3 tests/091a/e2e_measurement_091a.py` (Playwright, 더미 `G-TEST091A`) | **38 passed · 0 failed** — 동의 전 배너(로더 0)·허용 클릭 후 gtag 1회·page_view 1회·거부/철회·재허용·`/codes/` 포함·로컬/DNT/GPC 0건. 외부 요청은 전부 route 에서 차단/모의 응답(제3자 실통신 0) |
| `python3 tests/092a/test_privacy_consent_092a.py` (신규, quickjs) | **31 passed · 0 failed** — 기본 OFF 0건·미리보기 0건·제어된 동의/거부/철회·유출 점검 |
| `python3 tests/092a/test_meta_order_092a.py` (신규, 더미값) | **12 passed · 0 failed** — 루트 `index.html` naver 메타가 언어 리디렉트 스크립트보다 앞·`<head>` 안·1회 |
| `python3 tests/092a/test_privacy_policy_092a.py` (신규) | **18 passed · 0 failed** — 3언어 변경안·방침 데이터 3언어 완전성·실제 값 미입력 |
| 회귀: `tests/089/test_adsense_guard_089.py` | 40 passed · 0 failed |
| 회귀: `tests/090/test_p1_launch_seo.py` | 35 passed · 0 failed |
| 회귀: `tests/082/test_home_dock_404_082.py` | 63 passed · 0 failed |
| 회귀: `tests/083/test_polish_083.py` | 32 passed · 0 failed |
| 회귀: `tests/088c/test_chrome_088c.py` | 54 passed · 0 failed |
| 회귀: `tests/085a/test_codes_compact_085a.py` | 25 passed · 0 failed |
| 회귀: `tests/085b/test_calendar_085b.py` | 18 passed · 0 failed |
| 회귀: `tests/086a/test_chrome_lede_crumb_086a.py` | 16 passed · 0 failed |
| 회귀: `tests/087c/test_home_guides_087c.py` | 81 passed · 0 failed |
| 회귀: `tests/076/test_brand_logo_076.py` | 100 passed · 0 failed |
| 회귀: `tests/077/test_redeem_oneclick_077.py` | 35 passed · 0 failed |

- 로컬 Playwright 실행 환경: `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu FONTCONFIG_PATH=/workspace/.deblibs/root/etc/fonts PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright`.
- `node` 가 없는 환경이라 `tests/036/analytics/test_analytics_safety.js` 는 실행하지 않았습니다. 같은 안전 규칙(원문 미전송·page_view 1회)은 `run_js_tests.py run_ga4_optional()` 과 `tests/091a/test_ga4_runtime_091a.py`·`tests/092a/test_privacy_consent_092a.py` 에서 quickjs 로 검증했습니다. Node 가 있는 환경에서 `node tests/036/analytics/test_analytics_safety.js` 를 실행해 주세요.

---

## 9. 남은 결정·한계

1. **GA4 를 실제로 켤지** — 현재 기본 비활성. 켤 경우 GA4 속성 ID(`G-...`)와 운영자 계정, 동의 방식(4장)을 먼저 결정해야 합니다. 켜는 것은 운영 배포 시점의 결정입니다.
2. **개인정보처리방침 반영** — 3언어 변경안은 `docs/092-privacy-and-integration.md` 2장(운영 본문 미반영). 수정일·번역·운영자 확인 항목 확정은 메인/사용자 결정입니다.
2-1. **방문 통계 동의** — 092-A 배너(허용/거부/철회)가 기본 구현입니다. GA4를 켤 때 배너 문구·EEA 등 추가 문구·Consent Mode 필요 여부를 확정합니다.
3. **검색 소유확인 값** — `verification.google`(선택)·`verification.naver` 실제 값은 저장소에 쓰지 않고 로컬 설정에만 넣습니다.
4. **도구 이용률 계측 범위** — 현재 `tool_complete` 는 복사 완료(`copy/copy`)뿐입니다. 계산기·지도·쿠폰 도구의 실제 이용률을 재려면 각 도구 담당 영역에서 `NEXA_ANALYTICS.trackComplete(tool, action)` 호출을 추가해야 합니다(이 작업의 담당 파일 범위 밖).
5. **GA4 자동 수집** — 향상된 측정의 "브라우저 기록 페이지 변경"·"사이트 검색"을 끄지 않으면 중복 `page_view` 와 검색 파라미터 자동 수집 위험이 남습니다(속성 설정으로만 끌 수 있어 5.3 절·체크리스트에 필수 항목으로 기록).
6. **수치 추정 금지** — 이 문서·테스트·PR 어디에도 트래픽 수치 추정은 없습니다. 실제 수치는 연결 후 GA4·Search Console·네이버 콘솔에서 읽은 값만 기록합니다.
