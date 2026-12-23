# ARCHITECTURE.md — NEXA 구조와 데이터 흐름

이 문서는 **실제 코드(`scripts/build.py` 4,512줄, `site/static/js/*`)를 읽고 확인한 내용**만 적습니다.
여기 없는 기능은 없습니다.

---

## 1. 한눈에 보는 파이프라인

```
config.json ─┐
data/*.json ─┼─▶  scripts/build.py  ─▶  dist/  ─▶  source push → GitHub Actions  ─▶  GitHub Pages (루트)
site/templates/base.html ─┤         (HTML 135 · 220 files)                             goldmir-95.github.io
site/static/{css,js,img} ─┤
site/extra/<slug>/index.html ─┘
                                     ▲
                    scripts/check_build.py (오류 0/경고 0 게이트)
                    tests/run_js_tests.py (QuickJS 17종)
```
> 기능별 파일·함수·테스트 빠른 조회는 **[FILE_MAP.md](FILE_MAP.md)**를 참고하세요.

- **서버·DB·API 없음.** 런타임은 정적 파일 + 브라우저 `localStorage` 뿐입니다.
- 사이트 JS가 바깥으로 보내는 요청은 **단 하나**: `search.js` 가 자기 검색 인덱스 JSON을 `fetch` 하는 것
  (`credentials: "same-origin"`). 그 외 네트워크 코드는 없습니다.
- 외부 스크립트는 2종: AdSense(`pagead2.googlesyndication.com`) 와 `config.json` 의 `analytics.enabled=true`
  + 유효한 `ga4_id` 를 넣었을 때만 붙는 GA4(`googletagmanager.com`). **기본값은 둘 다 비활성**이고 현재 GA4 는 꺼져 있음.
  giscus 댓글(GitHub Discussions)은 P1-1 로 전면 제거했습니다(외부 `giscus.app` 요청 0).
  AdSense `adsbygoogle.js` 는 **운영 호스트(`goldmir-95.github.io`)에서만** `location.hostname` 가드를 둔 인라인 로더가 `<head>`에 주입합니다(089) — 로컬 미리보기(`127.0.0.1`·`localhost`·`[::1]`·`file:`)에서는 요청이 0건입니다.
  소유권 확인용 `<meta name="google-adsense-account" content="ca-pub-...">` 와 `ads.txt` 는 호스트와 무관하게 정적으로 남습니다.

## 2. 빌드 순서 (`main()`)

```python
site = Site(origin, base_path)     # config·registry·apps·i18n·pages·guides 로드, build_id 계산
site.validate()                    # 언어 누락·slug 중복·장르 누락 등이면 즉시 중단(die)
site.build_pages()                 # /{lang}/{slug}/… 콘텐츠 24페이지 (base.html 렌더)
site.build_static_pages()          # 가이드 목록·25편·정책 5종 × 3언어 (90페이지)
site.build_root()                  # / = 브라우저 언어 리다이렉트
site.build_game_shortcuts()        # /ananta·/silver-palace … 짧은 주소 4+14개
site.build_sitemap()               # 실제 생성된 페이지 + 독립 허브 + 독립 도구 URL
site.build_robots()  build_feed()  build_404()  build_headers()  build_ads_txt()  build_nojekyll()
site.build_google_verification_file()   # config.verification.google_html_file → dist/google<token>.html
site.copy_static()                 # site/static → dist/assets (에셋 78개) + og.png 별칭
site.build_extra()                 # site/extra/<slug>/ → dist/<slug>/ (14개 허브)
site.build_tool_pages()            # data/tool-pages.json published 항목 → dist/<hub>/<slug>/ (기본 0개, P1-2)
site.build_search_index()          # dist/assets/data/search-<build_id>.json (354항목)
```

`build_id` 는 `site/static/**` + `data/**/*.json` + `config.json` 의 내용 해시 앞 10자입니다
(현재 `9fd5aaa4a0`). CSS·JS 링크에 `?v=<build_id>` 로 붙어 캐시를 무효화하고,
검색 인덱스 파일 이름에도 들어갑니다.

**결정적 빌드**: 같은 입력이면 결과가 바이트 단위로 같습니다. `build.py --clean` 후에도 `git status` 가 비어 있는 것을
2026-12-16 13:44에 확인했습니다. (그래서 "빌드했더니 diff가 생겼다" = 입력이 실제로 바뀐 것)

## 3. 데이터 → 페이지 매핑

### 3-1. 언어별 게임 (registry 경로)

```
data/registry.json          games[].slug / status / modules / theme / search_keywords / data_dir
data/games/<slug>/
  game_meta.json            titles{ko,en,zh-Hant}·status·developer·release·card·tagline   (필수)
  home.json                 게임 랜딩 패널 정의 (kpis·panels·rail). 없으면 facts/guides 패널로 대체
  characters.json           characters 모듈 (없으면 페이지 안 만듦)
  weapons.json              calculator 모듈. 없으면 weapons_sample.json 사용(“샘플” 배지)
  locations.json            map 모듈
  updates.json              소식 수집 소스 (steam_news / official_site 어댑터)
  i18n.json                 게임 전용 문구 (data/i18n.json 의 같은 키를 덮어씀)
```

`home.json` 의 `panels[].type` 은 `overview · checklist · regions · facts · guides · roster · cities` 중 하나이고,
모든 텍스트는 `{ko, en, zh-Hant}` 사전입니다. 체크리스트 상태·탭 전환은 `hub-tools.js` 가 브라우저에만 저장합니다.

### 3-2. 독립 허브 (`site/extra/`)

```
site/extra/<slug>/index.html      완성된 단일 HTML (자체 <style>·<script>·데이터 인라인)
  ├─ {{NAV}}                       상단 내비게이션 — build.py 의 nav() 결과로 치환
  ├─ {{ORIGIN}} {{BASE}} {{SITE_NAME}} {{BUILD_DATE}} {{BUILD_ID}}   치환 후 남으면 빌드 중단
  ├─ <script type="application/json" id="...-data">   화면 데이터(카드·표·티어 등)를 인라인 JSON으로
  └─ (댓글 카드 없음)               P1-1: giscus·GitHub Discussions 안내 전면 제거 — 빌드는 댓글을 넣지 않음
```

빌드는 `site/extra/` **원본을 고치지 않고** 산출물만 바꿉니다:
글자 로고 → NEXA 심볼 `<img>`, favicon + apple-touch-icon 링크, 옛 OG 주소(`og.png`) → `og-default.png`.

`EXTRA_APPS`(build.py 123행~) 에 없는 폴더는 "EXTRA_APPS 에 없어 건너뜁니다" 안내만 남기고 **배포되지 않습니다**
(다른 작업이 만들던 중인 허브가 반쯤 올라가는 것을 막는 장치).

허브를 화면에 연결하는 4종 세트(하나라도 빠지면 카드/검색/사이트맵에서 사라짐):

| 파일 | 추가할 것 |
|---|---|
| `scripts/build.py` `EXTRA_APPS` | `slug: {lang, sitemap, label_key, title_en, accent, mark, mods[], release(_note_key)}` |
| `data/apps.json` `apps.<slug>` | `name{3언어}·image·states{game,data}·since·updated·aliases[]·tools[{label,href,cat,aliases}]` |
| `data/genres.json` | 해당 장르 `games` 에 `{"slug": "<slug>"}` |
| `data/i18n.json` | `nav.<slug>` · `hub.<slug>.*` · `hub.<slug>.mod.*` (3언어) |

## 4. 검색

- 빌더가 검색 인덱스를 JSON으로 굽습니다: `dist/assets/data/search-<build_id>.json`
  `{generated_at, build_id, entries[]}`, 항목 키 = `kind·cat·lang·title·sub·url·badge·img·color·genre·keys`.
- 354항목 = 언어 3 × 118. 종류 분포: `tool` 150 · `guide` 75 · `game` 54 · `character` 48 · `page` 24 · `hub` 3.
- 페이지 `<head>` 의 `<meta name="search-index" content="…">` 를 `search.js` 가 읽어 지연 로드합니다.
- 검색 규칙(`search.js`): 초성(ㄹ·ㅇㅅ)·띄어쓰기 무시·간단한 오타 보정·별칭 사전.
  별칭은 게임별로 `build.py` 의 `GAME_SEARCH_ALIASES`(registry 게임) / `data/apps.json` 의 `aliases`·`tools[].aliases`(독립 허브)에 있습니다.
- 결과에는 카테고리 배지(`게임`/`도구`/`통계`/`가이드`/`관련 게임`)와 표지가 붙습니다. 최근 검색어는
  `localStorage['nexa:recent-search:v1']`, 인기 검색어 칩은 빌드 시 주입됩니다.
- `check_build.py` `check_track3()` 이 **독립 허브 14종과 그 하위 도구가 색인에 있는지, 모든 항목에 `cat` 이 있는지**를 검사합니다.

## 5. 공통 JS (모두 의존성 없는 IIFE, 전역 1개씩)

| 파일 | 하는 일 | 저장 키 |
|---|---|---|
| `chrome.js` | 상단 내비(메가 드롭다운·모바일 드로어), 검색 오버레이 트리거, 테마, **로컬 행동 집계** | `nexa:analytics:v1`, `nexa:visited:v1` |
| `search.js` | 검색 인덱스 로드·정규화·순위·최근/인기 검색어 | `nexa:recent-search:v1` |
| `hub.js` | 홈 개인화 — 즐겨찾기 토글, 최근 방문, 퀵 패널 펼치기 | `nexa:favs:v1`, `nexa:visited:v1` |
| `hub-tools.js` | 게임 랜딩 패널 체크리스트(진행률) | `nexa:check:<storage-id>` |
| `today.js` | "오늘의 NEXA" 요약 바(미사용 쿠폰·오늘 일정·남은 숙제·신규 소식)를 이 브라우저 기준으로 재계산 | 읽기: `nexa:codes:used`, `nexa:my:tasks:v1`, `nexa:favs:v1` |
| `onboarding.js` | 첫 방문 "어떤 게임을 플레이하시나요?" 모달 → 즐겨찾기 시드 | `nexa:onboarded:v1`, `nexa:favs:v1` |
| `nexa-sync.js` | **탭 간 실시간 동기화** — 읽기·알림 전용, 저장소에 쓰지 않음 | 감시 9키(+별칭 2) |
| `nexa-shared-data.js` | 리딤 코드 **단일 소스**(5게임·활성/만료·사용 완료 키) | `nexa:codes:used` |
| `app.js` `genre.js` `calculator.js` `characters.js` `map.js` | 언어 전환 보조·장르 필터·DPS/TTK 계산·도감 필터·지도 진행률 | `gmeta:ananta:visited:v1` 등 |

### 5-1. 탭 간 동기화 (`nexa-sync.js`)

- 감시 키: `nexa:favs:v1`, `nexa:codes:used`, `nexa:my:tasks:v1`, `nexa:sp:roster:v1`, `nexa:sp:party:v1`,
  `nexa:sp:squad2:v1`, `nexa:cal:games`, `nexa:visited:v1`, `nexa:my:party:note:v1`
- 별칭: `nexa:codes:used:v1` → `nexa:codes:used`, `nexa:tasks:done:v1` → `nexa:my:tasks:v1`
- 수신 경로: `storage` 이벤트(다른 탭) + `focus` / `pageshow` / `visibilitychange` 시 스냅샷 비교(놓친 변경 따라잡기)
- API: `NexaSync.on([keys], cb)`, `onAny(cb)`, `emit(key)`, `refresh()`, `get(key)`, `snapshot()`, `customEvent "nexasync:change"`
- 쓰기는 각 화면이 하고, 이 파일은 **읽기와 알림만** 합니다. 한 콜백의 예외가 다른 콜백을 막지 않게 감쌉니다.

### 5-2. localStorage 키 스키마 (전수)

| 키 | 값 | 쓰는 곳 |
|---|---|---|
| `nexa:favs:v1` | `[{slug, …}]` 즐겨찾기 | hub·onboarding·today·my·feed·calendar |
| `nexa:visited:v1` | 최근 방문 목록 | hub·chrome |
| `nexa:recent-search:v1` | 최근 검색어 | search |
| `nexa:onboarded:v1` | 온보딩 완료 표시 | onboarding |
| `nexa:analytics:v1` / `nexa:analytics:optout` | 로컬 행동 버퍼 / 수집 끄기 | chrome |
| `nexa:codes:used` | 사용 완료 코드 집합 | nexa-shared-data·codes·my·today |
| `nexa:my:tasks:v1` | 숙제 체크 | my·today |
| `nexa:my:party:note:v1` | 파티 메모 | my |
| `nexa:sp:roster:v1` / `nexa:sp:party:v1` / `nexa:sp:squad2:v1` | 실버 팰리스 보유·저장 파티·2팀 편성 | silver-palace·my |
| `nexa:cal:games` | 캘린더 관심 게임 | calendar·feed·today |
| `nexa:check:<storage-id>` | 게임 랜딩 체크리스트 | hub-tools |
| `nexa:my:theme` `nexa:codes:theme` `nexa:feed:theme` `nexa:cal:theme` `nexa:tft:theme` `nexa:lol:theme` `nexa:pkm:theme` `nexa:maple:theme` `nexa:sts2:theme` `nexa:arc:theme` `sp_theme` `gi_theme` | 허브별 테마(light/dark) | 각 허브 |
| `gmeta:<game>:visited:v1` | 지도 진행률(예: `gmeta:ananta:visited:v1`) | map |

- 모두 **브라우저 로컬**입니다. 계정·서버 저장이 없으므로 기기 간 동기화도 없습니다.
- 키 이름을 바꾸면 사용자 데이터가 끊깁니다. `v1` 접미사 규칙을 지킬 것.
- 위 표는 핵심 키만 요약한 것입니다. **화면별 테마·필터·도구 상태까지 포함한 전수 목록과 도메인 이전 시
  내보내기/복원 설계는 [docs/domain-migration-localstorage.md](docs/domain-migration-localstorage.md)** (P1-8).

## 6. 페이지 셸과 SEO

- `site/templates/base.html` 자리표시자: `{{TITLE}} {{DESC}} {{CANONICAL}} {{HREFLANG}} {{OG_*}} {{JSONLD}}
  {{THEME_CSS}} {{NAV}} {{SUBNAV}} {{BODY}} {{FOOTER_*}} {{LANG_SWITCH}} {{SCRIPTS}} {{BUILD_ID}} {{ADSENSE_META}}` 등 (P1-1 로 `{{COMMENTS}}` 제거).
- 모든 페이지: canonical, `hreflang` 3언어 + `x-default`, OG, Twitter 카드, JSON-LD, `h1` 정확히 1개.
  가이드 글 JSON-LD = `Article` + `BreadcrumbList`(+`about: VideoGame`), 허브 = `ItemList`(허브 내 가이드 목록).
- **독립 도구 URL(P1-2·P1-4)**: `data/tool-pages.json` 에 선언한 `published` 도구마다 `dist/<hub>/<slug>/` 를
  base.html 공통 템플릿으로 생성하고 고유 title·description·canonical·og:*·hreflang(lang+x-default)·JSON-LD
  (`WebApplication`+`BreadcrumbList`, `dateModified`=updated)·sitemap·검색 색인·허브 내부링크를 자동으로 붙입니다.
  스키마는 [docs/TOOL-PAGES.md](docs/TOOL-PAGES.md). 기본 선언은 `tools: []` 라 기존 화면 변화는 0입니다.
- `sitemap.xml` 은 **실제 생성된 페이지 + 독립 허브 + 독립 도구 URL**만 담습니다. `lastmod` 는 모든 항목이 **빌드 날짜**(`build_date`)입니다
  — 가이드의 `updated_at` 을 쓰지 않으므로, 검색엔진에 "언제 바뀌었나"를 정확히 알리려면 이 부분을 개선해야 합니다.
- `feed.xml` 은 최신 가이드 20건. `robots.txt` 는 `Sitemap:` 절대 주소.
- `_headers`(캐시·보안 헤더)는 **Cloudflare Pages/Netlify 규약**이라 GitHub Pages에서는 무시됩니다.
  지금은 파일만 생성·커밋되고 효력은 없습니다.
- `ads.txt` 는 `config.json` 의 `adsense.client`+`enabled` 로 생성. 루트 배포라 유효.
- **브랜드·도메인 공통 설정(P1-5)**: `config.json` 의 `site_name`·`site_origin` 이 단일 진입점입니다.
  `brandify()` 가 데이터·독립 허브·정적 JS/CSS 의 표시용 독립 단어 `NEXA` 를 `site_name` 으로 치환하고,
  AdSense 운영 호스트 가드(089)도 `site_origin` 호스트에서 파생합니다. 전수 조사·남은 하드코딩 분류는
  [docs/BRAND-DOMAIN-AUDIT.md](docs/BRAND-DOMAIN-AUDIT.md).
- **선택적 분석(P1-6)**: `analytics.enabled=false`(기본)·`ga4_id=""` 이면 gtag 스니펫이 없습니다. 켜면 `send_page_view:false` 로 자동
  페이지뷰를 끄고 `chrome.js` 가 문서당 1회만 보내며, `sanitizeForForward`/`scrubPII` 로 검색어 원문·이메일·쿼리스트링·허용 밖 키를 버립니다.
- **개인정보처리방침 초안(P1-7)**: 실제 코드 대조와 수정 초안은 [docs/privacy-policy-draft.md](docs/privacy-policy-draft.md). (운영 방침 본문은 미변경)

## 7. 검사와 테스트

### 7-1. `scripts/check_build.py` — 산출물 게이트 (오류 0 / 경고 0 이 아니면 커밋 금지)

1. 선언된 페이지가 다 있는지 / 예상 밖 HTML이 있는지
2. HTML 태그 짝, 남은 `{{…}}`, canonical·hreflang·OG·JSON-LD·h1 1개
3. 내부 링크·이미지·스크립트 경로와 `#앵커`까지 실제 파일과 대조(`base_path` 제거 후)
4. 게임별 요구사항 — 캐릭터 카드 수, 계산기 요소·`__CALC__` 페이로드, 지도 핀·저장 키, 샘플 표기
5. sitemap 개수·주소·hreflang·lastmod, feed item, robots, `_headers` 존재
6. 검색 인덱스 항목·언어·URL·앵커 유효성
7. JSON 유효성·registry 교차 일관성, 장르 묶음 누락
8. **P1 불변식**(`check_track3`) — 독립 허브·하위 도구가 색인에 있는지, 카드·출시 일정 줄마다 상태 칩 2개,
   게임 상태/데이터 상태 라벨, 플랫폼 도구는 "도구 · 상시 운영" 표기 + 출시 일정 표에서 제외,
   타이틀별 대표 이미지 파일 존재·카드에 사용, `data-hub-personal`·즐겨찾기 버튼 수, 메인 카피 3언어
9. 브랜드·로케일 검사(`check_brand_and_locale`) — 심볼 경로·`lang` 속성·`hreflang` 정합
10. P1 가드 — `check_comments_removed`(giscus 제거) · `check_tool_pages`(독립 도구 선언·메타·sitemap·더미 구조 테스트) ·
    `check_hash_and_favorites_compat`(기존 `#tab-` 해시·`nexa:favs:v1` 호환)

### 7-2. `tests/run_js_tests.py` — QuickJS 실행 검증 (17종)

| 테스트 | 확인 내용 |
|---|---|
| `calculator.js` · `characters.js` · `map.js` · `genre.js` | DPS/TTK·도감 필터·지도 진행률·장르 탭 필터 |
| `search.js` · `search index` · `search ui` | 별칭·초성·오타·354항목 색인·검색 칩 UI |
| `hub.js` · `chrome.js` · `chrome.js 분석` | 즐겨찾기·최근 방문·방문 기록·행동 집계 |
| `nexa-sync.js` · `nexa-shared-data.js` · `today.js` · `onboarding.js` · `hub-tools.js` · `app.js` | 탭 간 동기화·리딤 코드 단일 소스·오늘의 NEXA·온보딩·체크리스트/탭·전역 단축키 |
| `UX 회귀` (`run_ux_regressions`) | 다국어 즐겨찾기·모바일 칩·Today 줄바꿈·MY/Codes/Calendar 스크롤(`scrollRestoration="manual"` 금지)·LoL 대체 UI |

**남은 커버리지 공백**: `site/extra/*` 독립 허브 내부 인라인 스크립트는 자동 테스트가 없습니다.
이들을 고치면 브라우저(390px·1280px)에서 직접 확인하고 결과를 기록해야 합니다. 상세 매핑은 [FILE_MAP.md](FILE_MAP.md) 참고.

## 8. 수집·번역 파이프라인 (수동 실행)

```
scripts/fetch_updates.py            게임별 updates.json 의 sources → 새 항목만 병합
  - 어댑터: steam_news(Steam 뉴스 API) · official_site(공식 뉴스 링크 파싱)
  - 실패해도 다른 소스·다른 게임 계속, 변경 없으면 파일을 건드리지 않음, 임시파일→원자적 교체
  - 기록: reports/last_run.json, reports/diffs/  (마지막 실행 2026-12-03, 그 뒤 수동 실행 없음)
scripts/translate_guides.py <guide.json>…    ko 문자열을 Gemini로 en/zh-Hant 번역해 같은 자리에 채움
  - 환경변수 GEMINI_API_KEY 필요(현재 볼트에 보관 중, 코드/저장소에는 없음)
  - 이미 en·zh-Hant 가 있는 값은 건드리지 않음 (수동 번역 우선)
```

> 12-16 04:00~10:00 사이에는 볼트의 키가 비어 번역 스크립트가 403으로 실패해 **수동 번역**으로 3개 언어를 채운 이력이 있습니다.
> 번역 후에는 반드시 `check_build.py` 의 한국어 잔재 검사를 통과해야 합니다(en/zh 페이지에 한글 0자).

## 9. 구조적 한계 (설계상 그런 것)

1. **허브는 단일 HTML 파일**입니다(`site/extra/<slug>/index.html`, 최대 5,011줄 = 실버 팰리스). 빌드·번들 단계가 없어
   CSS/JS/데이터가 한 파일에 인라인으로 있습니다. 허브끼리 코드를 공유하려면 `site/static/` 으로 빼야 합니다.
2. **허브는 한국어 단일**입니다. 언어별 페이지가 필요한 게임은 `registry` 경로로 옮겨야 합니다.
3. **독립 허브 데이터는 인라인 JSON 블록**입니다. 같은 게임 데이터를 여러 화면이 쓰면
   `nexa-shared-data.js` 처럼 공용 파일로 올려야 수치가 갈라지지 않습니다(리딤 코드가 그 사례).
4. **검색은 클라이언트 즉시 검색**입니다. 페이지가 수천 개가 되면 별도 인덱스·전문 검색이 필요합니다.
5. **이미지 최적화 파이프라인이 없습니다.** 표지는 720×405 webp 한 장, 캐릭터 초상화는 115×115 webp로
   미리 만들어 둔 파일을 그대로 씁니다.

## 10. 빌드에 필요 없는 외부 도구 의존 (에이전트 환경 전용)

| 도구 | 쓰이는 곳 | 빌드·배포에 필요? |
|---|---|---|
| `python3` + 표준 라이브러리 | 빌드·검사 | **필수** |
| `quickjs`(pip) | `tests/run_js_tests.py` | 권장(없으면 테스트만 못 돎) |
| `Pillow`(pip) | `make_og.py`·`nexa_mark.py` | 불필요(이미지 재생성 시만) |
| Gemini API 키(`GEMINI_API_KEY` 환경변수) | `translate_guides.py` (가이드 번역) | 불필요 — **자동화 편의용**. 없으면 수동 번역 |
| GitHub CLI(`gh`) | Discussions 댓글(사용자 피드백) 읽기, Pages 상태 확인 | 불필요 — 운영 보조 |
| 이미지 생성 도구 | 표지 키아트(`site/static/img/games/*.webp`) 제작 | 불필요 — 산출물만 있으면 됨 |
| 브라우저 자동화 | 배포 후 라이브 검수(390px 오버플로·이미지·콘솔) | 불필요 — 검증 단계 |
| 예약(정각) 자동 개발 | 매시 백로그 1건 구현·배포 | 불필요 — 운영 방식 |

요점: **다른 AI가 이 저장소만 복제해도 Python 3.10+ 만으로 빌드·검사하고, quickjs를 설치하면 테스트까지 돌릴 수 있습니다.**
위 표의 나머지는 운영·번역·검수 편의를 위한 것이고, 저장소 어디에도 키·토큰이 들어 있지 않습니다.
