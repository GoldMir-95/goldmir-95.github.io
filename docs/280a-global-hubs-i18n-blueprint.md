# 280-A — 글로벌 TOP 3 허브(`/lol/` · `/tft/` · `/genshin/`) `en/` · `zh-Hant/` 확장 블루프린트

> **280-A · 2027-01-02 KST · Pickle**
> 기준 `origin/source` **`15350dbf86a557402b442f6c2de75245364dc450`** → 작업 브랜치 `feat/280a-global-hubs-and-tracking-plan`
> 산출물(신규 3파일 · **기존 파일 수정 0 · `dist/**` 미포함**): 이 문서 · `docs/280a-growth-tracking-rollout-map.md` · `tests/280a/test_280a_blueprint.py`
> **설계 문서 전용 — 구현·병합·배포·`gh pr ready` 없음.** 실행은 281~285차(PR1~PR3) 몫이다.
> 모든 수치·줄번호는 기준 커밋의 저장소를 2027-01-02 KST 에 빌드(`TZ=UTC python3 scripts/build.py --clean`)해 실측한 **스냅샷**이다. 줄번호가 옮겨지면 `python3 tests/280a/test_280a_blueprint.py --measure` 로 다시 잰다(문서 수치를 만든 것과 같은 함수).

---

## 0. 결론 요약

| 항목 | 결론 |
|---|---|
| 대상 | 277-A 감사 `multilingual_gap` 32개 ko 전용 URL 중 **TOP 3 허브 클러스터 = 8 URL** (`/lol/` 2 · `/tft/` 2 · `/genshin/` 4) |
| 허브 3종의 번역 필요 고유 문자열(인라인) | `/lol/` **1,987** · `/tft/` **1,061** · `/genshin/` **972** (허브 전용 외부 JS 포함 시 2,400 · 1,291 · 972) |
| **1순위 MVP** | **`/en/tft/`** — 인라인 번역 키 1,061(lol 1,987의 절반) · 데이터가 `#tft-data` JSON 한 덩어리로 경계 명확 · 3언어 재료(`data/i18n.json`·`data/apps.json`) 최대(8키 + 도구 라벨 4종) · 라이브 `meta-light.json` 갱신이 있는 유일한 허브 |
| MVP 클러스터(허브 루트만) | URL 3개(`/tft/`·`/en/tft/`·`/zh-hant/tft/`) · sitemap 156→**157(PR2 en)**→**158(PR3 zh)** · `xhtml:link` 560→**564**→**570** (`tests/113a` 스냅샷 2회 갱신) |
| 3허브 루트 전부 | sitemap **156→162** · `xhtml:link` **560→590** |
| 3허브 + 하위 도구 8개까지 전부 | sitemap **156→172** · `xhtml:link` **560→640** |
| PR 분할 | **PR1** 기반(추출·오버레이·테스트, ko 산출물 바이트 동일) → **PR2** `/en/tft/` 렌더 ON → **PR3** `/zh-hant/tft/` + 라이브 메타 + 커버리지 게이트 |

---

## 1. 지금 코드가 허브 언어를 다루는 방식 (실측 근거)

### 1.1 허브 3종 = `site/extra/<slug>/index.html` 단일 파일(ko 전용)

| 허브 | `EXTRA_APPS` 정의 | 원본 파일 | 바이트 · 행 | `<html lang>` | head 메타 줄 |
|---|---|---|---|---|---|
| `/lol/` | `scripts/build.py:398` | `site/extra/lol/index.html` | 581,880 B · 6,617행 | L2 `lang="ko"` | title L6 · desc L7 · canonical L8 · hreflang ko L9 / x-default L10 · og L14~L21 · ld+json L24 · `<h1>` L1731 |
| `/tft/` | `scripts/build.py:424` | `site/extra/tft/index.html` | 368,456 B · 7,409행 | L2 `lang="ko"` | title L6 · desc L7 · canonical L8 · hreflang ko L9 / x-default L10 · og L14~L21 · ld+json L24 · `<h1>` L1518 |
| `/genshin/` | `scripts/build.py:463` | `site/extra/genshin/index.html` | 248,587 B · 4,154행 | L2 `lang="ko"` | title L6 · desc L7 · canonical L9 · hreflang ko L10 / x-default L11 · og L15~L22 · ld+json L816 · `<h1>` L946 |

- `EXTRA_APPS`(정의 시작 `scripts/build.py:385`)의 각 허브는 `"lang": "ko"` 하나만 갖는다 → 빌드는 ko판 1장만 만든다.
- 소스 안에 `{{NAV}}`(lol L1705 · tft L1495 · genshin L913) · `<!--PRERENDER:SUMMARY-->`(lol L2313 · tft L1826 · genshin L1421) 자리표시자가 있고, `build_extra()`(`scripts/build.py:7670`)가 빌드 때 채운다:
  - `{{NAV}}` → `self.nav(lang, slug, None)` (`scripts/build.py:7695` → `nav()` `scripts/build.py:2274`, lang = `EXTRA_APPS[slug]["lang"]` = ko)
  - `unify_extra_chrome()`(`scripts/build.py:7569`, 호출 `7704`) → 언어 전환기(`extra_lang_urls()` `2401`)·검색 링크·푸터 정책 링크 주입
  - `prerender_summary()`(`scripts/build.py:7193`, 호출 `7720`) → `data/i18n.json`·`data/apps.json` 3언어 라벨로 요약 섹션 생성
  - `extra_seo_inject()`(`scripts/build.py:7385`, 호출 `7727`) → 관련 링크·FAQ(한국어 고정) 주입
  - `inject_search_api_meta()`(`scripts/build.py:2699`, 호출 `7728`) → `<meta name="nexa-events-api">`(`scripts/build.py:205`) 포함
  - GA4 로더(`scripts/build.py:7734`~`7736`)처럼 `</body>` 앞 주입 지점이 이미 있다
  - `/lol/` 만 빌드 산출물에서 `externalize_lol_hub()`(`scripts/build.py:7759`, 호출 `7749`~`7753`)가 인라인 `<style>` 2·`#lol-data`·메인 `<script>` 를 `dist/assets/` 로 분리한다

### 1.2 왜 `multilingual_gap 32` 에 들어가나

- 277-A 감사(`scripts/audit_seo_growth.py` — PR #466 산출물, 기준 커밋에는 없음)의 규칙: **색인 가능 페이지의 hreflang 집합이 `{ko, x-default}` 뿐이면 `multilingual_gap`(info)**.
- 기준 커밋 실측: `python3 scripts/audit_seo_growth.py --dist dist --json` → `errors 0 · warnings 93 · infos 57`, `multilingual_gap 32`.
- 그 32개 중 이번 대상 8개:

| 허브 | ko 전용 URL(현재) | 원본 |
|---|---|---|
| lol | `/lol/`, `/lol/aram-augment-tier/` | `site/extra/lol/index.html` · 도구 페이지(`data/tool-pages.json:342` `lol-aram-augment-tier`) |
| tft | `/tft/`, `/tft/item-combiner/` | `site/extra/tft/index.html` · 도구 페이지(`data/tool-pages.json:7` `tft-item-combiner`) |
| genshin | `/genshin/`, `/genshin/resin-calculator/`, `/genshin/pity-calculator/`, `/genshin/elemental-reactions/` | `site/extra/genshin/index.html` · 도구 페이지(`data/tool-pages.json:127` 등) |

- 나머지 24개는 `/arc-raiders/`·`/codes/`·`/maplestory/`·`/starrail/`·`/sts2/`·`/wuwa/`·`/pokemon/`·플랫폼(`/calendar/`·`/feed/`·`/my/`·`/codes/`) — 이 문서 범위 밖(후속 차수).

### 1.3 언어별 페이지가 만들어지는 두 경로 — 지금의 차이

| | base.html 페이지(홈·가이드·g2 등) | 독립 허브(`site/extra/*`) |
|---|---|---|
| 생성 | `build_pages()` `scripts/build.py:5744` · `build_static_pages()` `5795` · `render_page()` `2507` | `build_extra()` `scripts/build.py:7670` |
| 주소 | `/{lang}/…` — `site_url()` `1904` (`config.json` `lang_slugs`: ko→`ko`, en→`en`, zh-Hant→`zh-hant`) | `/{slug}/` 1개 — `extra_app_href()` `6732` |
| hreflang | `hreflang_links()` `scripts/build.py:2411` → 3언어 + `x-default`=`default_language`(en) | 원본 `<head>` 에 손으로 쓴 `ko` + `x-default` 2줄 |
| sitemap | `url_groups()` `6127` → `build_sitemap()` `6172` (그룹당 3 `<url>` × 4 `xhtml:link`) | `extra_app_urls()` `6720` → `build_sitemap()` 의 extra 루프(`6189`~`6203`) 1 `<url>` × 2 `xhtml:link` |
| 언어 전환기 | `lang_switch()` `2375` 가 언어별 같은 페이지 URL 로 이동 | `extra_lang_urls()` `2401` → 현재 언어만 허브 URL, 나머지는 그 언어 홈(`/{lang}/`)으로 보냄 |
| 목록 카드 | — | `extra_game_card()` `2979` · `game_href()` `2021` → 비한국어 방문자에겐 `kr_badge()` `2969` "KR" 배지 |

### 1.4 이미 3언어로 있는 재료 (재사용 — 새 번역 0)

| 재료 | 위치 | 내용 |
|---|---|---|
| `data/i18n.json` `hub.<slug>.*` | `data/i18n.json` `strings` | lol 9키(`nav.lol`·`nav.short.lol`·`hub.lol.card`·`genre`·`release`·`mod.`×4) · tft 8키 · genshin 7키 — **전부 ko/en/zh-Hant 3언어** |
| `data/apps.json` | `apps.<slug>.name` · `apps.<slug>.tools[].label` | `{"ko","en","zh-Hant"}` 3언어 (예: tft name `Teamfight Tactics`/`聯盟戰棋`, tools 4종 라벨 3언어) |
| `config.json` | `languages` · `lang_slugs` · `default_language: "en"` | 3언어·슬러그·x-default 기준 |
| `OG_LOCALES` · `HTML_LANGS` | `scripts/build.py:707` · `708` | ko→`ko_KR`/`ko`, en→`en_US`/`en`, zh-Hant→`zh_TW`/`zh-Hant` |
| `prerender_summary()` | `scripts/build.py:7193` | `lang` 인자를 받아 이미 3언어 요약을 만든다 → en/zh 판에서 그대로 `prerender_summary("tft","en")` 호출 가능 |
| `extra_seo_block()` 의 `lang` 인자 | `scripts/build.py:7329` | `_seo_anchor()` 만 lang 분기. **본문 라벨("함께 보면 좋아요"·"데이터 갱신일"·"자주 묻는 질문")과 `data/seo-related.json` FAQ 는 한국어 고정** → §5.4 의 추가 번역 대상 |

### 1.5 확장 시 건드릴 코드 접점 지도 (기준 커밋 줄번호)

| 기능 | 함수·줄 | 지금 동작 | en/zh-Hant 확장 시 |
|---|---|---|---|
| 허브 정의 | `EXTRA_APPS` `scripts/build.py:385` (lol `398` · tft `424` · genshin `463`) | `"lang": "ko"` | `"languages": ["ko","en","zh-Hant"]` 같은 선택 키 + 렌더 언어 목록 |
| 허브 링크 | `game_href()` `2021` · `extra_app_href()` `6732` | 항상 `/{slug}/` | lang 별 `/{lang}/{slug}/` 반환(로컬라이즈된 허브만) |
| 언어 전환기 | `extra_lang_urls()` `2401` | 비ko → 언어 홈 | 비ko → `/{lang}/{slug}/` |
| 카드 배지 | `kr_badge()` `2969` · `extra_game_card()` `2979` | 글로벌 허브 카드에 "KR" 배지 | 로컬라이즈 허브는 배지 제외 + `url` 을 lang 별로 |
| 크롬 주입 | `unify_extra_chrome()` `7569` · `lang_switch()` `2375` | ko 고정 | lang 인자 그대로 이미 지원(`self.P` 3언어) |
| hreflang | `hreflang_links()` `2411` | base.html 전용 | 독립 허브용 헤드 재작성(3언어 + x-default) |
| sitemap | `build_sitemap()` `6172` extra 루프 `6189`~`6203` | 허브당 1 URL·2 link | 언어별 `<url>` 루프, 클러스터당 4 link |
| 이미지 | `sitemap_image()` `6154` | `EXTRA_APPS` 파트 발견 시 OG 카드 | `/en/tft/` 도 파트 루프에 `tft` 가 있어 그대로 동작 |
| 링크 감사 | `scripts/check_build.py:227` `check_extra_apps()` · `302` | `extra_app_urls()` 순회 | 언어별 URL 도 같은 규칙으로 점검해야 함 |
| 정적 스냅샷 | `tests/113a/test_113a_migration_map.py:443`~`445` | `(sitemap_urls, sitemap_hreflang, feed_items) == (156, 560, 20)` | PR2 → `(157, 564, 20)` · PR3 → `(158, 570, 20)` (같은 커밋에서 갱신) |
| 로컬 링크 | 허브 원문의 `{{BASE}}/ko/…` (lol: `ko/contact` 2·`ko` 2·`ko/privacy` 1, tft: `ko/privacy`·`ko/contact`·`ko` 각 1, genshin: `ko` 2·`ko/terms`·`ko/privacy`·`ko/contact`·`ko/about` 각 1) | ko 고정 | en/zh 판에서 `{{BASE}}/{lang}/…` 로 치환하지 않으면 한국어 정책 페이지로 샌다 |
| 브랜드 링크 | 각 허브 `nx-brand` `href="{{BASE}}/ko/"` (lol L1699 · tft L1489 · genshin L907) | ko 홈 | lang 홈으로 치환 |

> `unify_extra_chrome()` 의 푸터 정책 링크 보충은 `/{slug(lang)}/{page}/` 가 푸터에 없을 때만 주입한다(`scripts/build.py:7625`~`7628`). en 판에서 원문의 `/ko/privacy/` 링크를 그대로 두면 **ko 링크 + 보충된 en 링크가 중복**으로 보인다 → §1.5 의 로컬 링크 치환이 먼저다.

---

## 2. 허브별 실측 규모 (3대 허브)

### 2.1 측정 정의 (같은 함수가 `tests/280a/test_280a_blueprint.py --measure` 로 다시 잰다)

| 층 | 정의 |
|---|---|
| 정적 텍스트 노드 | `<script>`·`<style>` 밖 마크업의 `>텍스트<` 노드 중 한글 포함, 공백 정규화 후 **중복 제거 개수** |
| 정적 속성값 | 같은 마크업의 `attr="…"` 값 중 한글 포함(대표: `aria-label`, `placeholder`) 중복 제거 |
| 인라인 JSON | `<script type="application/json" id="…">` 의 문자열 leaf 중 한글 포함, 중복 제거(lol `#lol-data` · tft `#tft-data` · genshin `#genshin-data`) |
| JSON-LD | `<script type="application/ld+json">` 의 한글 문자열, 중복 제거 |
| 인라인 JS | `<script src>` 없는 인라인 `<script>` 의 문자열 리터럴(`"…"`·`'…'`·`` `…` ``) 중 한글 포함, 중복 제거 |
| 허브 전용 외부 JS | 그 허브만 싣는 `site/static/js/*.js` 리터럴 중 인라인 집합에 **없던** 문자열 수 |
| 인라인 합계 | 위 5층(정적 텍스트·속성·인라인 JSON·JSON-LD·인라인 JS)의 **합집합** 개수 |

### 2.2 실측 규모 표

| 측정 항목 | `/lol/` | `/tft/` | `/genshin/` |
|---|---:|---:|---:|
| 원본 `site/extra/<slug>/index.html` | 581,880 B · 6,617행 | 368,456 B · 7,409행 | 248,587 B · 4,154행 |
| 정적 텍스트 노드(중복제거) | 348 | 191 | 366 |
| 정적 속성값(중복제거) | 72 | 35 | 23 |
| └ **정적 합계** | **420** | **226** | **389** |
| 인라인 JSON leaf(중복제거) | 847 | 555 | 81 |
| JSON-LD 한글 문자열 | 17 | 3 | 11 |
| 인라인 JS 리터럴(중복제거) | 824 | 341 | 566 |
| **인라인 합계(합집합 · 번역 필요 키)** | **1,987** | **1,061** | **972** |
| 허브 전용 외부 JS(신규 문자열) | +413 → 2,400 | +230 → 1,291 | ±0 → 972 |
| 한글 글자 수(정적 / JSON / JS) | 6,218 / 15,435 / 8,266 | 2,917 / 12,591 / 2,862 | 5,413 / 1,441 / 5,908 |
| 25자 이상 산문 문장 수(합집합) | 620 | 435 | 263 |

### 2.3 허브별 상세

#### `/lol/` — `site/extra/lol/index.html`
- head: title L6 · description L7 · canonical L8 · hreflang L9~L10 · og:title L14 · og:description L15 · og:url L16 · og:locale L21 · JSON-LD L24.
- 인라인 JSON `#lol-data` **L2381**, 101,522자 → 키 `version` · `cdn` · `champs[24]` · `augments` · `solo` · `lck` · `dataChecked`.
  - `champs[24]`: 593 고유(발생 1,203 · 14,065자). 각 항목에 `id`(Data Dragon id, 예 `"Ashe"`)·`en`·`name`(한글명 `"애쉬"`)·`title`·`role`·`builds`·등.
  - `augments`: 247 고유(4,580자) — `name`·`grade`·`tier`·`pick`·`cat`·`effect`·`aliases`·`why`·`when`·`active`·`patch`·`source`.
  - `solo` 10 · `lck` 3 · `dataChecked` 4 — 합 17 고유(한글 팀명 표기 등).
- 인라인 JS 메인 스크립트 **L2382**(220,476자), 리터럴 1,064 발생 / **824 고유**. 그 밖 L1744 작은 스크립트 1.
- **빌드 산출물에서 `externalize_lol_hub()`(`scripts/build.py:7759`)가 `#lol-data` → `dist/assets/js/lol-data.js`(`window.__LOL_DATA__`), 메인 스크립트 → `dist/assets/js/lol-hub.js`, CSS 2블록 → `assets/css/lol-hub*.css` 로 분리**한다(경로 `dist/lol/index.html` 하드코딩). 언어별 렌더를 넣을 때 이 함수가 `dist/lol/index.html` 만 본다는 점이 함정 — 언어별 출력 전에 로컬라이즈하거나 경로를 인자화해야 한다.
- 허브 전용 외부 모듈: `site/static/js/tierq-251b-lol-summoner.js`(247행 · 34 고유) · `site/static/js/lol-solo.js`(753행 · 146 고유) · `site/static/js/lol-solo-data.js`(3행 · 358 고유).
- 정적 chrome: `<header class="nx-top">` L1697 · 탭바 `#tab-mayhem`~`#tab-lck` L1718~L1721 · `<footer class="foot">` L2330.

#### `/tft/` — `site/extra/tft/index.html`
- head: title L6 · desc L7 · canonical L8 · hreflang L9~L10 · og:title L14 · og:desc L15 · og:url L16 · og:locale L21 · JSON-LD L24.
- 인라인 JSON `#tft-data` **L1862**, 90,468자 → 키 `patch` · `cdn` · `dd` · `components[8]` · `items[36]` · `decks[11]` · `augments[20]` · `augFit[4]` · `portraitsNote` · `guideNote` · `traits_meta{21}`.
  - `decks` 383 고유(발생 712 · 12,899자) · `items` 108 · `augments` 80 · `traits_meta` 18 · `components` 16 · `augFit` 11 · 안내문 2.
- 인라인 JS 메인 스크립트 **L5187**(116,854자), 리터럴 442 발생 / **341 고유**.
- **라이브 레이어**: 메인 스크립트 L7378~L7400 이 `fetch('/assets/data/tft/meta-light.json')`(L7382)로 덱별 `recommended_augments` 를 런타임 병합·재렌더한다. `meta-light.json` 은 `build_tft_meta_light()`(`scripts/build.py:1328`)·`copy_tft_meta_light_json()`(`1383`)가 `data/tft/meta.json`(104,927자 SSOT, 스케줄러 갱신)에서 만들어 `dist/assets/data/tft/meta-light.json`(48,293 B · 한글 8,302자)으로 복사. `meta.json`(`copy_tft_meta_json()` `1289`)·`live-meta.json`·`meta-deltas.json`(`copy_tft_live_meta_json()` `1246`)도 공개 경로.
- 허브 전용 외부 모듈: `site/static/js/tierq-211b-tft.js`(1,537행 · 137 고유) · `site/static/js/nexa-166-167b.js`(208행 · 180 고유 — arc-raiders·pokemon 과 공용).
- 정적 chrome: header L1487 · 탭바 `#tab-decks`~`#tab-guide` L1508~L1511 · `{{NAV}}` L1495 · footer L1831.

#### `/genshin/` — `site/extra/genshin/index.html`
- head: title L6 · desc L7 · canonical L9 · hreflang L10~L11 · og:title L15 · og:desc L16 · og:url L17 · og:locale L22 · JSON-LD L816.
- 인라인 JSON `#genshin-data` **L1597**, 5,474자 → `meta` · `elements` · `element_order` · `reactions`(50 발생/39 고유) · `resonance`(24) · `lunar_stellar`(15) · `em_bonus`. 합 81 고유.
- 인라인 JS 메인 스크립트 **L1930**(105,867자), 리터럴 878 발생 / **566 고유**. 안에 데이터 배열이 있다:
  - `ROSTER` **L1967~L2182** — 캐릭터 **50명**, 항목마다 `id`·`icon`·`ko`(한글명)·`en`(영문명 **이미 있음**)·`r`·`el`·`wp`·`role`·`tier`·`ver`·`w`(무기)·`wa`·`set`(성유물)·`main`·`tg`·`team`·`note`·`alt`. ROSTER 구간만 440 발생 / **203 고유**.
  - `ROUTINE` L2201 · `PRESETS` L2221 — 37 고유.
  - 작은 사전: `EL` L1941 · `WP` L1951 · `ROLE` L1955 · `SERVER_REGIONS` L3364.
- 허브 전용 외부 모듈 없음(`site/static/js/genshin-icons.js` 7행 · 한글 0). `site/static/js/nexa-shared-data.js`(615행 · 160 고유)를 리딤코드 탭에서 소비(전 허브 공용).
- 정적 chrome: header L905 · 탭바 `#tab-roster`~`#tab-codes` L928~L934 · `{{NAV}}` L913 · footer L1536.

### 2.4 공용 모듈(허브 전용 아님) — 참고 실측

| 모듈 | 행 | 고유 한글 리터럴 | 로드하는 페이지 | 메모 |
|---|---:|---:|---|---|
| `site/static/js/chrome.js` | 1,379 | 10 | 전 페이지 | lang 분기 일부 있음 |
| `site/static/js/nexa-132b.js` | 1,417 | 178 | lol·tft·arc-raiders·pokemon·silver-palace·codes | **PR #463(262-B)이 런타임 3언어 분기(`NX132B_I18N`) 추가 — 미머지** |
| `site/static/js/nexa-164-165b.js` | 273 | 264 | lol·tft·silver-palace | 미분기 |
| `site/static/js/nexa-166-167b.js` | 208 | 180 | tft·arc-raiders·pokemon | 미분기 |
| `site/static/js/nexa-shared-data.js` | 615 | 160 | genshin·codes·calendar·feed·my 등 | 리딤 코드 SSOT(동결 파일, sha256 불변) |
| `site/static/js/nexa-image-system.js` | 594 | 25 | 전 페이지 | |

> 공용 모듈은 `document.documentElement.lang` 을 보는 분기가 PR #463(262-B)부터 일부 들어간다. 허브 en 판이 `<html lang="en">` 이 되면 그 분기가 자동으로 도는 모듈이 있고, 아직 안 도는 모듈(`nexa-164-165b.js` 등)은 **허브 en 판 범위에서 별도 차수**로 남긴다(이 문서의 MVP 범위 밖 — §5.1 PR2 는 "ko 문자열이 새로 새지 않는 것"을 기준선으로 삼는다).

---

## 3. 동적 JSON 분리 전략 (허브별)

### 3.1 공통 3층 원칙 — 구조 / 고유명사 / 산문

| 층 | 예 | 언어별 처리 |
|---|---|---|
| **① 구조** | id·icon·수치(tier·pick·win)·날짜·URL·`patch`·`version` | **번역하지 않는다.** 모든 언어가 같은 값(단일 SSOT) |
| **② 고유명사(용어집)** | 챔피언·유닛·아이템·특성·무기·성유물·원소 이름 | `data/hubs/<slug>/glossary.json` `{"ko": {"en":"…","zh-Hant":"…"}}` — ko 원문 키 1개로 3언어 매핑. LoL/TFT 는 Data Dragon `id` 가 있어 공식 로케일 표기와 교차검증 가능 |
| **③ 산문** | 덱 이름·운영 팁·증강 효과 설명·`why`·`note` | `data/hubs/<slug>/i18n/{en,zh-Hant}.json` **경로(or id) 키 오버레이**: `{"decks": {"ashe": {"name": "…", "early": "…"}}}`. 빌드 시 ko 원문에 병합 |

- **정적 HTML 문구(§2.2 "정적 합계")와 인라인 JS 리터럴**은 별도 표 `data/hubs/<slug>/i18n/ui.{lang}.json` — 키 = 공백 정규화한 **ko 원문 문자열**. 같은 원문은 같은 번역(문맥이 다르면 그때만 `data-i18n-key` 로 예외).
- **커버리지 게이트**: en/zh-Hant 산출물에 한글 `[\uac00-\ud7a3]` 이 남으면 실패(허용 목록: 고유명사 원문 유지가 의도된 필드만 `allow_hangul_paths` 로 선언). 번역이 없으면 **빌드를 멈추지 않고 ko 로 폴백**하되 `dist/data/hubs-coverage.json` 에 미번역 키 목록을 남긴다(라이브 메타가 갱신될 때 조용히 ko 가 새는 걸 잡는다).

### 3.2 `/tft/` — `#tft-data` + 라이브 `meta-light.json` (2겹)

| 블록 | 위치 | 규모 | 분리 전략 |
|---|---|---|---|
| `#tft-data` | `site/extra/tft/index.html:1862` | 90,468자 · 한글 leaf 968 발생/555 고유 | **구조만 남기고 산문은 오버레이**. 오버레이 키는 안정 id: `decks[].id`(예 `ashe`), `items[].i`(예 `tft_item_deathblade`), `traits_meta` 의 `id`(예 `DA_Juggernaut19`), `components[].k`(예 `bf`), `augments[].n`(고유명 → 용어집) |
| 라이브 `meta-light.json` | `fetch` L7382 · 생성 `build_tft_meta_light()` `scripts/build.py:1328` · 쓰기 `1383` | 48,293 B · 한글 8,302자 · `decks[11]` | 빌드가 `dist/assets/data/tft/meta-light.{lang}.json` 도 함께 출력(같은 오버레이·용어집 적용). en/zh 판의 `fetch` 리터럴(L7382)을 언어별 파일명으로 치환. 새 덱이 생겨 오버레이가 없으면 **ko 폴백 + 커버리지 목록** |
| `data/tft/meta.json`·`live-meta.json`·`meta-deltas.json` | `copy_tft_meta_json()` `1289` · `copy_tft_live_meta_json()` `1246` | 공개 정적 파일 | **건드리지 않는다**(ko SSOT 그대로) |

- 항목별 번역 부담(고유): `decks` 383 · `items` 108 · `augments` 80 · `traits_meta` 18 · `components` 16 · `augFit` 11 · 안내문 2.
- TFT 는 덱·유닛·아이템 이름이 `meta.json`(스케줄러 갱신)과 `#tft-data`(빌드 시점 스냅샷) **양쪽에 중복**으로 산다 → 오버레이 키를 **id 기준**으로 두면 두 층이 같은 번역을 공유한다(원문 문자열 키로 두면 드리프트에 취약).

### 3.3 `/lol/` — `#lol-data` + `externalize_lol_hub()` + `lol-solo-*` (3겹)

| 블록 | 위치 | 규모 | 분리 전략 |
|---|---|---|---|
| `#lol-data` | `site/extra/lol/index.html:2381` | 101,522자 · 847 고유 (`champs` 593 · `augments` 247 · 기타 17) | 구조(`id`·`tier`·`pick`·`stats`·`mod`) 유지 + `data/hubs/lol/i18n/{lang}.json` 오버레이. 챔피언 한글명은 `champs[].id`(Data Dragon id) 기준 **용어집 자동 생성**(ddragon `champion.json` 의 `en_US`/`zh_TW` 로케일 — `cdn` 필드 L2381 의 `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/` 과 같은 버전) |
| 빌드 분리 | `externalize_lol_hub()` `scripts/build.py:7759` (`dist/lol/index.html` 하드코딩) | `dist/assets/js/lol-data.js` · `lol-hub.js` · `lol-hub.css`·`lol-hub-2.css` | 언어별 렌더는 **분리 전 HTML**(`text`)에 적용하거나, 함수를 `(rel, lang)` 인자화해 `dist/en/lol/…` 에도 같은 분리를 적용 |
| `lol-solo-data.js` | `site/static/js/lol-solo-data.js` | 3행 · 358 고유 한글 리터럴 | 라인 티어 데이터(JS 배열) — 고유명(챔피언명) 위주 → **용어집**으로 처리, `lol-solo.js`(146 고유)는 UI 라벨 → `ui.{lang}.json` |
| `tierq-251b-lol-summoner.js` | `site/static/js/tierq-251b-lol-summoner.js` | 247행 · 34 고유 | 소환사 검색 UI 라벨 → `ui.{lang}.json` (소환사명·태그는 데이터에 없음 → 번역 대상 아님) |

### 3.4 `/genshin/` — `#genshin-data` + 인라인 JS 배열 `ROSTER` (데이터가 JSON 이 아닌 경우)

| 블록 | 위치 | 규모 | 분리 전략 |
|---|---|---|---|
| `#genshin-data` | `site/extra/genshin/index.html:1597` | 5,474자 · 81 고유 (`reactions` 39 · `resonance` 24 · `lunar_stellar` 15 · `elements` 7 …) | 오버레이 `data/hubs/genshin/i18n/{lang}.json`, 키는 `reactions[].id` 등 구조 id |
| `ROSTER` | 인라인 JS `L1967~L2182` | 50명 · 14,881자 · 203 고유 | **JS 배열을 JSON 블록으로 옮기는 것이 1단계**(`<script id="genshin-roster" type="application/json">`) → `#genshin-data` 와 같은 오버레이 방식으로. 이미 `ko`·`en` 두 이름은 있으나 `w`·`set`·`tg`·`team`·`note`·`main` 은 한국어 산문 |
| `ROUTINE`·`PRESETS` | L2201 · L2221 | 37 고유 | 오버레이(키 = `id`) |
| 소사전 | `EL` L1941 · `WP` L1951 · `ROLE` L1955 | 원소·무기·역할 | **용어집** (원신 7원소·5무기·역할 — 3언어 고정표) |
| 공용 `nexa-shared-data.js` | `site/static/js/nexa-shared-data.js` | 160 고유 | 허브 밖 공용(리딤코드) — 이번 범위 밖, 동결 파일 |

- genshin 은 정적 텍스트가 3허브 중 가장 많고(366) 데이터가 **JS 배열 안에 숨어 있어** JSON 경계가 없다 → MVP 대상에서 제외하는 이유(§5.1).
- genshin 은 진행 중인 `#464`(segv2 CSS)·`#465`(CLS)가 같은 파일을 만질 수 있어 충돌 위험도 가장 높다.

---

## 4. `sitemap.xml` · hreflang 3언어 클러스터 (URL 수 실측)

### 4.1 기준선 (기준 커밋 빌드 실측)

- `dist/sitemap.xml`: **156 `<url>` · `xhtml:link` 560** — `{ko,en,zh-hant}` 그룹 41×3=123 URL × 4 link = 492 + 루트 4 + 독립 허브 14×2=28 + 도구 18×2=36 = 560.
- TOP 3 허브 8 URL 은 모두 `hreflang` 이 `ko` + `x-default` 2줄(`dist/tft/index.html` 실측).

### 4.2 클러스터 URL · 링크 수 예상

| 클러스터 | ko | en | zh-Hant | 클러스터 URL 수 | sitemap `<url>` 증감 | `xhtml:link` 증감 |
|---|---|---|---|---|---|---:|---:|
| `/tft/` (루트만 · **MVP**) | `/tft/` | `/en/tft/` | `/zh-hant/tft/` | 3 | +2 | +10 (2→4 × 3) |
| `/lol/` (루트만) | `/lol/` | `/en/lol/` | `/zh-hant/lol/` | 3 | +2 | +10 |
| `/genshin/` (루트만) | `/genshin/` | `/en/genshin/` | `/zh-hant/genshin/` | 3 | +2 | +10 |
| `/tft/` + `item-combiner` | 2 URL | 2 | 2 | 6 | +4 | +20 |
| `/lol/` + `aram-augment-tier` | 2 URL | 2 | 2 | 6 | +4 | +20 |
| `/genshin/` + 도구 3(`resin-calculator`·`pity-calculator`·`elemental-reactions`) | 4 URL | 4 | 4 | 12 | +8 | +40 |
| **MVP 합계(3 허브 루트)** | | | | **9** | **+6 → 162** | **+30 → 590** |
| **허브 클러스터 전부(도구 포함)** | | | | **24** | **+16 → 172** | **+80 → 640** |

- **PR2(`/en/tft/` 만)**: sitemap **157 URL · 564 link** (`tests/113a` 스냅샷 `(156,560)` → `(157,564)`).
- **PR3(`/zh-hant/tft/` 추가)**: sitemap **158 URL · 570 link** (`(158,570)`).

### 4.3 hreflang 규칙 (277-A 감사가 0건으로 통과하는 모양)

1. **세 페이지 모두 같은 `(lang→url)` 집합**을 선언한다 — `ko→/…{slug}/` · `en→/en/…` · `zh-Hant→/zh-hant/…` · `x-default→…`. 감사 `hreflang_not_reciprocal` 은 `dict(링크) != dict(대상)` 이면 경고 → x-default 한 줄이라도 페이지마다 다르면 경고.
2. **자기 언어 링크 = 자기 canonical**. `<html lang>` 은 en 판 `en` · zh 판 `zh-Hant`(`HTML_LANGS` `scripts/build.py:708`), self hreflang href == canonical (`hreflang_lang_mismatch` 0 유지).
3. **x-default** 는 사이트 기본 규칙(`config.json` `default_language: "en"`)을 따라 **`/en/{slug}/`**. (단, 현재 ko 허브 원문 head 는 `x-default`=`/tft/` 이다 — 유지하려면 세 페이지 모두 ko URL 로 통일하면 된다. 어느 쪽이든 **클러스터 내부에서 동일**해야 하고, 감사는 값 자체를 보지 않는다. 권장은 사이트 규칙 통일 = en.)
4. `<head>` 의 `ko`·`en`·`zh-Hant` 대체 링크는 **ko 원문 head 의 하드코딩 2줄(L9~L10 등)을 재작성**한다 — `hreflang_links()` 는 base.html 전용이므로 독립 허브용 소형 함수(또는 `hreflang_links(url_by_lang)`)를 재사용.
5. sitemap 의 `xhtml:link` 는 HTML 과 **문자열까지 같아야** 한다(`sitemap_hreflang_mismatch` 0). `build_sitemap()` extra 루프(`scripts/build.py:6189`~`6203`)를 클러스터 언어 루프로 바꾸고 같은 dict 로 만든다.

### 4.4 함께 갱신해야 하는 기존 검사

- `tests/113a/test_113a_migration_map.py:443`~`446` — `(sitemap_urls, sitemap_hreflang, feed_items) == (156, 560, 20)`.
- `scripts/check_build.py:227` · `302` — `extra_app_urls()` 순회 → 언어별 URL 도 `extra_app_urls()` 에 넣으면 자동 점검.
- `scripts/audit_seo_growth.py`(PR #466) — `hreflang_not_reciprocal`·`sitemap_hreflang_mismatch` 는 0 유지해야 한다. `multilingual_gap` 은 **32 → 31(en/tft) → 30(zh-hant/tft) → 28(lol en·zh) → 26(genshin en·zh)** — `ko` 전용 URL 목록에서 빠지는지로 확인.

---

## 5. MVP `/en/tft/` — 최소 변경 · 무회귀 PR 분할 (PR1 ~ PR3)

### 5.1 왜 `/en/tft/` 1순위인가

| 후보 | 인라인 번역 키 | 인라인 JSON | JSON 경계 | 3언어 재료 | 진행 중 수정(#461~#468) | 판정 |
|---|---:|---:|---|---|---|---|
| `/tft/` | **1,061** | 555 | `#tft-data` JSON 1덩어리 + 라이브 `meta-light` | tft 8키 + 도구 라벨 4종 3언어 | `#462`(+7/-2) · `#463`(+6/-2) `site/extra/tft/index.html` | **MVP 1순위** |
| `/lol/` | 1,987 | 847 | `#lol-data` JSON + `externalize_lol_hub()` 분리 | lol 9키 + 도구 라벨 3종 3언어 | `#462`(+2) `site/extra/lol/index.html` | 2순위(분리 함수 인자화 선행) |
| `/genshin/` | 972 | 81 (+ROSTER 203) | 데이터 대부분이 **JS 배열**(ROSTER) — JSON 경계 없음 | genshin 7키 + 도구 라벨 3종 3언어 | `#464`(+11/-10) · `#465`(+3/-1) `site/extra/genshin/index.html` | 3순위(ROSTER JSON 분리 선행) |

- `/tft/` 는 인라인 키가 **두 번째로 적다**(1,061 — genshin 972 보다 89 많지만 lol 1,987 의 절반). genshin 은 키 수가 가장 적어도 그 4분의 1(203 고유)이 **JSON 이 아닌 인라인 JS 배열 `ROSTER`** 안에 있어 추출이 선행돼야 하고, 진행 중 `#464`·`#465` 가 같은 파일의 CSS/CLS 를 건드린다. `/tft/` 는 `#tft-data` 라는 JSON 경계가 이미 있고 `data/i18n.json`·`data/apps.json` 3언어 재료가 가장 완전하며, **라이브 `meta-light.json` 갱신이 있는 유일한 허브**라 "오버레이가 갱신을 견디는가"를 MVP 로 증명하기에 좋다.

### 5.2 PR1 — 기반(추출·오버레이·테스트), **ko 산출물 변경 0**

- 신규: `scripts/hub_i18n.py` — `load_overlay(slug, lang)` · `apply_html(html, slug, lang)` · `apply_data(obj, slug, lang)` · `coverage(slug)` · `localized_head(...)`. 동작은 순수 함수(입출력 문자열·dict) — 빌더와 테스트가 같이 쓴다.
- 신규: `data/hubs/tft/i18n/en.json` · `data/hubs/tft/i18n/zh-Hant.json`(키: `ui`·`data`·`meta`) · `data/hubs/tft/glossary.json`.
- `scripts/build.py` **수정 0**(불러오지도 않는다 — 모듈은 테스트가 먼저 소비하고 PR2 에서 빌더가 import). `EXTRA_APPS["tft"]` 에 `"languages"` 키 추가 없음.
- 신규 테스트 `tests/280a/test_280a_hub_i18n.py` — 오버레이 적용 결과의 문자열 잔존 0 · ko 원문 불변(빌드 `dist/` 해시 before==after) · 용어집 키가 `#tft-data` id 에 실존.
- **수용 기준**: `git diff --stat` 에 `dist/` 0 · 기존 HTML 162장 해시 전부 동일 · `pytest tests/113a tests/280a` GREEN.

### 5.3 PR2 — `/en/tft/` 렌더 ON (ko 페이지 head 1~2줄 변경 허용)

| 파일 | 변경 |
|---|---|
| `scripts/build.py` | ① `EXTRA_APPS["tft"]` 에 `"languages": ["ko", "en"]`(또는 `"languages": ["ko","en","zh-Hant"]` + 빌드 대상 lang 목록) ② `build_extra()` 에서 slug 에 languages 가 있으면 언어별 `text = hub_i18n.apply_html(...)` 후 `dist/en/tft/index.html` 로 쓰기(`self.write(rel, text)`) — 기존 ko 흐름은 그대로 ③ `localized_head`: `<html lang>`·title·description·canonical·hreflang 3줄(ko·en·x-default)·og:locale(`OG_LOCALES` `707`)·og:url·JSON-LD `url`/`inLanguage`/`name`/`description` ④ `extra_lang_urls()` `2401` — 로컬라이즈 허브는 `/{lang}/tft/` ⑤ `build_sitemap()` extra 루프 `6189` — 클러스터 2 `<url>` × 3 link |
| `site/extra/tft/index.html` | head hreflang: `ko` L9 유지 + `en` 링크 1줄 추가 + `x-default` 를 `/en/tft/` 로(L10) — **이 파일에서 바뀌는 줄은 head 2줄뿐**(본문 ko 무수정) |
| `scripts/check_build.py` | `check_extra_apps()` `227` 이 언어별 URL 도 순회(자동) |
| `tests/113a/…:443`~`446` | `(156, 560)` → `(157, 564)` |
| 신규 `tests/280a/test_280a_hub_i18n.py` | `/en/tft/` 산출물: `html lang="en"` · self hreflang==canonical · 3언어 클러스터 상호참조 · 한글 잔존 0(허용 목록 제외) · sitemap 링크 일치 |

- 이 시점 `/en/tft/` 는 **영어 셸 + 영어 데이터**로 완성된다(PR1 이 넣은 오버레이가 소비됨).
- **수용 기준**: `build --clean` rc0 · `check_build` 오류 0·경고 0 · 277-A 감사 errors 0 · `hreflang_*` warning 0 · `pytest tests/113a tests/280a` GREEN · `nexa-shared-data.js` sha256 불변.

### 5.4 PR3 — `/zh-hant/tft/` + 라이브 메타 + 커버리지 게이트

| 파일 | 변경 |
|---|---|
| `data/hubs/tft/i18n/zh-Hant.json` · `glossary.json` | 번체자 번역 추가(키 집합은 en 과 1:1) |
| `scripts/build.py` | ① `languages` 에 zh-Hant 추가 ② `build_tft_meta_light()` `1328`/`copy_tft_meta_light_json()` `1383` — `meta-light.en.json`·`meta-light.zh-Hant.json` 도 출력 ③ en/zh 판의 `fetch` 리터럴(L7382)을 언어 파일명으로 치환 ④ `data/seo-related.json` FAQ(6 Q&A) + `extra_seo_block()` 고정 라벨("함께 보면 좋아요"·"데이터 갱신일"·"자주 묻는 질문" — `scripts/build.py:7354`~`7380`)에 lang 키 추가 ⑤ `build_sitemap()` 클러스터 3 `<url>` × 4 link |
| `tests/113a` 스냅샷 | `(157, 564)` → `(158, 570)` |
| 커버리지 게이트 | en/zh 산출물에 한글 잔존 시 `pytest` 실패 + `dist/data/hubs-coverage.json` 미번역 키 목록(라이브 메타 신규 덱 대응) |

- PR3 이후 **같은 패턴을 `/lol/` → `/genshin/` 순으로 반복**(285차+). `/lol/` 은 `externalize_lol_hub()` 인자화가 선행, `/genshin/` 은 ROSTER JSON 분리가 선행.
- **수용 기준**: 3언어 클러스터 상호참조 0경고 · `sitemap_hreflang_mismatch` 0 · en/zh 페이지 한글 잔존 0 · 라이브 메타 신규 덱 시뮬레이션에서 ko 폴백 + 커버리지 목록 확인.

### 5.5 완료 후 예상 결과(3허브 루트 기준)

- `multilingual_gap` 32 → **26** (3허브 도구 5개는 별도 차수).
- sitemap **162 URL · 590 link** (MVP 3허브) → 도구까지 하면 **172 · 640**.
- 새로 색인 가능한 언어 URL 6개(루트만) — `/en/tft/`·`/zh-hant/tft/`·`/en/lol/`·`/zh-hant/lol/`·`/en/genshin/`·`/zh-hant/genshin/`.

---

## 6. 리스크 · 가드레일

| 리스크 | 가드 |
|---|---|
| ko 페이지 회귀 | PR2 는 `site/extra/tft/index.html` head 2줄 외 무수정 · 빌드 후 ko `dist/tft/index.html` 본문 해시 비교 · 277-A 감사 errors 0 |
| 진행 중 PR 과 충돌 | PR1 은 기존 파일 수정 0(신규 파일만) → `#461`~`#468` 과 교집합 0. PR2 착수 전 rebase 후 `--measure` 로 줄번호 재확인 |
| 라이브 메타 드리프트 | 오버레이 키를 **id 기준** + ko 폴백 + `dist/data/hubs-coverage.json` 미번역 목록(CI 테스트에서 목록 비면 통과) |
| 같은 원문 다른 문맥 | 기본은 원문 키 1:1. 문맥 충돌이 실제로 나온 문자열만 `data-i18n-key` 예외(예: "초기화"·"S") |
| 로컬 링크가 ko 로 샘 | `{{BASE}}/ko/…`·`nx-brand href="{{BASE}}/ko/"` 를 `{{BASE}}/{lang}/…` 치환(§1.5 표) |
| 공용 모듈 한국어 잔존 | PR #463(262-B) 머지 전이면 `nexa-132b.js` 등 공용 모듈 문구는 한국어로 남을 수 있음 → MVP 수용 기준은 "허브 소스·데이터의 한글 0" 까지(공용 모듈은 후속) |
| hreflang 불일치 | 세 페이지의 `(lang→url)` dict 를 **한 함수에서** 만들어 HTML·sitemap 에 같은 값 사용. `x-default` 포함 동일 |
| `externalize_lol_hub()` 하드코딩 | lol 확장 PR 에서 경로 인자화(`dist/lol/index.html` → 언어별 rel) 전에는 lol en 를 켜지 않는다 |
| x-default 의미 변경 | ko 허브 head 의 `x-default` 가 `/tft/`→`/en/tft/` 로 바뀌는 점을 PR 본문에 명시. 되돌리기 쉬움(한 줄) |

---

## 7. 검증 · 재현

```bash
# 실측(문서 수치를 만든 같은 함수)
python3 tests/280a/test_280a_blueprint.py --measure

# 이 PR(문서 전용) 검증
python3 -m pytest tests/280a -q
TZ=UTC python3 scripts/build.py --clean && TZ=UTC python3 scripts/check_build.py

# 277-A 감사(#466 머지 후) — multilingual_gap 실측
python3 scripts/audit_seo_growth.py --dist dist --json
```

- 이 문서의 모든 경로·앵커는 `tests/280a/test_280a_blueprint.py` 가 **기준 커밋 저장소**(실존 경로·id·함수·상수)에 대해 자동 검증한다. 신규 제안 경로(§0 "신규" 표기·`data/hubs/*`·PR #466 산출물)는 검사 예외 목록에 명시한다.
- 277-A 감사 스크립트·이벤트 모듈은 PR #466(미머지) 산출물이라 기준 커밋에 없다 — 이 문서에서 그 파일들을 인용한 곳은 "PR #466" 이라고 표시했고, 테스트는 존재를 요구하지 않는다.
