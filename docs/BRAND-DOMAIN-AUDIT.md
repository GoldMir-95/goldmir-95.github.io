# 브랜드명·도메인 하드코딩 전수 조사와 공통 설정 정리 (P1-5)

> 목적: `config.json` 의 **`site_name` 과 `site_origin`** 을 바꾸면 사이트 전체의 표시 브랜드명과 주소가 따라가게 한다.
> 조사 기준: 2026-12-23, `integration/026-home-tools` `740598e6` (+ 이 PR).

## 1. 공통 설정 (단일 진입점)

`config.json`

| 키 | 현재 값 | 효과 |
|---|---|---|
| `site_name` | `NEXA` | 헤더·타이틀·OG·JSON-LD·매니페스트·문의/정책 문구의 브랜드명, `data/*.json`·`site/extra/*`·정적 JS/CSS 안의 표시용 독립 단어 `NEXA` |
| `site_origin` | `https://goldmir-95.github.io` | canonical·hreflang·og:url·sitemap·robots·feed·JSON-LD 절대 주소 **그리고 AdSense 운영 호스트 가드(089)** 도 이 호스트를 따름 |
| `base_path` | `""` | 서브패스 배포 접두사 |
| `contact_email` | `goldmir100@gmail.com` | 문의·개인정보 문의처 |
| `analytics.{enabled,ga4_id,cloudflare_token}` | 꺼짐/빈 값 | P1-6. 켤 때만 작성 |
| `adsense.{client,enabled}` | `ca-pub-…`, `true` | ads.txt·애드센스 메타·호스트 가드 로더 |

## 2. 이번에 공통 설정 참조로 바꾼 것

| 위치 | 이전 | 이후 |
|---|---|---|
| `scripts/build.py` AdSense 운영 호스트 | `ADSENSE_PROD_HOST = "goldmir-95.github.io"` 고정 | `config.site_origin` 의 호스트에서 파생(`origin_hostname()`), `DEFAULT_ORIGIN` 은 파일 없을 때 폴백 1곳뿐. `Site.adsense_prod_host` 로 전달 |
| `scripts/build.py` `adsense_loader_snippet(client)` | 전역 상수 호스트 | `host` 인자(기본 파생값). 렌더 결과물의 가드 문자열(`location.hostname==='<호스트>'`)은 동일 |
| `scripts/build.py` 독립 허브 인라인 로더(14종, 089) | 각 `site/extra/*/index.html` 에 하드코딩된 `location.hostname==='goldmir-95.github.io'` 그대로 출력 | `unify_brand_assets()` 가 빌드 결과에서 `config.site_origin` 호스트로 치환(원본 무수정) |
| `scripts/build.py` `BRAND_MARK_NEW` 로고 alt | `alt="NEXA"` 고정 | `brand_mark_new(site_name)` — `config.site_name` |
| `scripts/build.py` `extra_social_meta()` fallback alt·RSS title | `"NEXA"` 고정 | `self.site_name` |
| `scripts/build.py` `ads.txt` 주석 | `# NEXA — ads.txt` | `# {site_name} — ads.txt` |
| `scripts/build.py` `app_name_en()` fallback | `EXTRA_APPS[...].title_en` 그대로 | `brandify(..., self.site_name)` |
| `scripts/build.py` 데이터 로드 | `data/{i18n,apps,seo-related,pages}.json`, `data/guides/*.json`, 게임 데이터 문구의 `NEXA` 고정 | `brandify()` — **독립 단어 `NEXA`** 만 `site_name` 으로 치환(경계 규칙 `(?<![A-Za-z0-9_])NEXA(?![A-Za-z0-9_])`). `site_name=="NEXA"` 이면 아무것도 바뀌지 않음(결정적 빌드 유지) |
| `scripts/build.py` 독립 허브 HTML 출력 | `site/extra/*` 안의 `NEXA` 표시 문구 그대로 | `brandify(text, site_name)` (원본 무수정) |
| `scripts/build.py` 정적 JS/CSS 복사 | 원문 그대로 | `copy_static()` 에서 `.js`/`.css` 표시 문구도 `brandify`(예: `nexa-image-system.js` Riot 고지문) |
| `scripts/check_build.py` `ADSENSE_GUARD_TOKEN` | `location.hostname==='goldmir-95.github.io'` 고정 | `builder.ADSENSE_PROD_HOST` 에서 파생 |
| `tests/089/test_adsense_guard_089.py` | 상수 리터럴 검사 | `origin_hostname()` 파생 + `config.site_origin` 호스트 일치 검사. **가드 동작(로컬 요청 0·운영 호스트 로드·메타 정적)은 그대로 검증** |
| `config.json` `_notes.analytics` | (없음) | P1-6 설정 설명 추가 |

### 089 AdSense 가드와의 충돌 처리 (중요)

- 089 는 "로컬 미리보기에서 `adsbygoogle.js` 가 로드되지 않게" 하려고 **호스트 리터럴**을 빌드·검사·테스트에 박아 두었습니다.
- 이 PR은 그 리터럴을 **`config.json site_origin` 호스트에서 파생**하도록 바꾸되, 다음을 그대로 보장합니다.
  1. 현재 설정(`https://goldmir-95.github.io`)에서는 산출물의 가드 문자열·로더 구조·`google-adsense-account` 정적 메타·`ads.txt` 가 089 직후와 **바이트 단위로 같습니다**.
  2. `tests/089/test_adsense_guard_089.py` 40개 검사와 `scripts/check_build.py check_adsense_host_guard()` 가 계속 통과합니다.
  3. 도메인을 바꿀 때는 `config.json site_origin` 한 줄만 바꾸면 base.html 페이지·독립 허브 14종 인라인 로더·검사 토큰이 함께 따라갑니다. (단, 실제 AdSense 승인·ads.txt 유효성은 도메인 루트 기준이므로 **도메인 전환 시 AdSense 계정 쪽 사이트 주소 갱신은 별도 작업**입니다.)
- `site/extra/*` 의 `github.com/.../issues` 링크·GitHub 저장소 URL 은 **사이트 도메인이 아니라 외부 참조 링크**라 치환하지 않았습니다.

## 3. 남아 있는 하드코딩 — 분류와 처리

### 3-1. 식별자·내부 이름 (바꾸지 않음 · 사용자에게 보이지 않음)

- JS 전역/객체 이름: `NEXA_ANALYTICS`, `NEXA_TRACK`, `NEXA_CODES`, `NEXA_ONEFLOW`, `__NEXAHUB__`, `__NEXAGENRE__`, `__NEXATODAY__` 등 — 코드 계약(테스트·화면 간 호출)이라 브랜드명 변경 대상이 아닙니다.
- 파일·CSS 클래스·저장 키 접두사: `nexa-chrome.css`, `.nx-*`, `nexa:favs:v1` 등 — 사용자 데이터·동기화 감시와 연결되어 `AGENTS.md` 규칙상 이름을 유지합니다.
- `scripts/build.py` 의 주석·독스트링, `ARCHITECTURE.md`·`README.md`·`HANDOFF.md`·`CHANGELOG.md`·`DESIGN.md`·`PROJECT.md`·`BUGS.md` 문서 예시 → 문서라서 그대로 둡니다(필요하면 별도 문서 정리).
- `scripts/build.py` `EXTRA_APPS[...]["title_en"] = "My NEXA"` → 사용 시 `brandify` 적용(§2). 상수 자체는 메타데이터.
- `config.json` `_notes` 안의 `goldmir-95.github.io` 예시 문구 → 설명 주석.
- `data/image-registry.json`·`data/source-labels.json` 의 `NEXA` 4+3건 → 화면에 직접 출력되지 않는 레지스트리/출처 라벨(출처 표기). `source-labels.json` 은 `brandify` 대상에 포함 가능하나 현재 코드가 표시 라벨로 직접 쓰지 않아 미변경.

### 3-2. 콘텐츠 파일의 `NEXA` (빌더가 읽을 때 치환)

| 파일 | 독립 단어 `NEXA` 수 | 처리 |
|---|---|---|
| `data/i18n.json` | 35 | `brandify` (Site 초기화) |
| `data/pages.json` | 75 | `brandify` |
| `data/apps.json` | 4 | `brandify` |
| `data/seo-related.json` | 4 | `brandify` |
| `data/guides/*.json` (6편) | 17 | `brandify` (Guide 재구성) |
| `site/extra/*/index.html` 14종 | 310 (lol 113·my 29·codes 25·calendar 22 …) | 빌드 출력에서 `brandify` (원본은 뮤즈 소유라 무수정) |
| `site/static/js`·`css` 표시 문구 | 59 (거의 주석, `nexa-image-system.js` Riot 고지문 포함) | `copy_static()` 에서 `.js`/`.css` 만 `brandify` |

→ `config.json site_name` 을 바꾸면 위 표시 문구가 모두 새 이름으로 나갑니다. `NEXA_CODES` 처럼 밑줄이 붙은 식별자는 경계 규칙으로 보존됩니다.

### 3-3. 외부 참조 링크 (치환 대상 아님)

| 위치 | 링크 | 비고 |
|---|---|---|
| `site/extra/{arc-raiders,genshin,silver-palace,starrail,wuwa,codes}` | `https://github.com/GoldMir-95/goldmir-95.github.io/issues` (및 `issues/new`) | 문의·정정 제보용 **GitHub 저장소** 링크(사이트 도메인 아님) |
| `site/extra/lol/index.html` | `https://github.com/GoldMir-95/Partner/issues/new` → `https://github.com/GoldMir-95/goldmir-95.github.io/issues/new` | 옛 저장소 이슈 링크(레거시)였음 — 123-A(2026-12-26)에서 다른 6개 허브와 같은 현 저장소 이슈 링크로 정리 |
| `data/image-registry.json` 등 | 외부 위키·공식 사이트 URL | 게임사·위키 출처 링크 |

### 3-4. 테스트·검사의 호스트 리터럴 (의도적)

- `tests/089/*`, `tests/090/test_p1_launch_seo.py`, 기타 e2e 테스트의 `goldmir-95.github.io` 는 "현재 운영 도메인"을 고정해 회귀를 잡는 값입니다. `config.site_origin` 과 어긋나면 `tests/090` 의 P1-5 검사가 실패해 알려 줍니다.

## 4. 검증 방법

- `tests/090/test_p1_launch_seo.py`
  - `ADSENSE_PROD_HOST == origin_hostname(config.site_origin) == "goldmir-95.github.io"`
  - `brandify("NEXA 는 NEXA_CODES …", "테스트브랜드")` → 독립 단어만 치환
  - `site_name` 이 `NEXA` 일 때 데이터 문구 무변경
  - `site_name` 을 `테스트브랜드` 로 바꿨을 때 i18n 문구가 따라서 치환
  - `build.py` 도메인 하드코딩은 `DEFAULT_ORIGIN` 폴백 1곳뿐, `base.html` 에 리터럴 없음
- `scripts/check_build.py`: `ADSENSE_GUARD_TOKEN` 파생값으로 089 가드·독립 허브 로더 검사.
- `tests/089/test_adsense_guard_089.py` 40 checks OK.

> 실제로 브랜드·도메인을 바꿀 때의 절차: `config.json` 의 `site_name` / `site_origin`(+ 필요 시 `base_path`)만 수정 → `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` → AdSense/Search Console/GitHub Pages 도메인 설정은 소유자가 별도로 갱신.
