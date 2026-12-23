# 독립 도구 URL — 선언형 빌드 구조 (P1-2 · P1-4)

게임별 도구는 지금까지 **허브 한 장 안의 탭 + `#tab-...` 해시**로만 있었습니다.
검색 유입을 위해 도구마다 독립 URL·고유 메타·sitemap·구조화 데이터를 가질 수 있도록,
`scripts/build.py` 가 **`data/tool-pages.json` 선언 하나로** 페이지를 만드는 공통 구조를 마련했습니다.
실제 도구 화면(인터랙션·데이터)은 각 허브 담당이 소유하고, 빌더는 **주소·메타·등록**만 공통 규칙으로 생성합니다.

## 1. 한 줄 요약

```
data/tool-pages.json (선언)
   └─ build.py resolve_tool_pages()  → 검증(허브·앵커·중복·언어·날짜)
        └─ status=published 만:
             · dist/<hub>/<slug>/index.html   ← base.html 공통 템플릿으로 생성
             · 고유 title / description / canonical / og:* / twitter:* / hreflang(lang+x-default)
             · JSON-LD  WebApplication + BreadcrumbList (dateModified = updated)
             · sitemap.xml 등록 (lastmod = updated, 이미지 = 허브 공유 카드)
             · 검색 색인(/assets/data/search-<build_id>.json) 등록
             · 허브 페이지 '관련 링크' 맨 앞에 독립 URL 내부링크 자동 주입
```

## 2. 스키마 (`data/tool-pages.json`)

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-23",
  "notice": "설명 문구",
  "tools": [
    {
      "id": "pokemon-type-calculator",
      "hub": "pokemon",
      "slug": "type-calculator",
      "anchor": "#tab-type",
      "status": "published",
      "lang": "ko",
      "title": {"ko": "포켓몬 타입 상성 계산기", "en": "Pokemon type calculator"},
      "description": {"ko": "160자 이내 설명 — 검색 스니펫에 쓰이며 사이트 전체에서 고유해야 합니다."},
      "lede": {"ko": "본문 첫 문단(선택). 없으면 description을 씁니다."},
      "keywords": ["포켓몬", "타입 상성", "계산기"],
      "aliases": ["타입 상성표"],
      "updated": "2026-12-23",
      "cat": "tool",
      "content": { "renderer": "pokemon-type-chart",
                   "source": { "hub": "pokemon", "block": "pkm-data" } }
    }
  ]
}
```

| 필드 | 필수 | 규칙 |
|---|---|---|
| `id` | 예 | `[a-z0-9-]` 소문자·숫자·하이픈, 전체에서 고유 |
| `hub` | 예 | `build.py` `EXTRA_APPS` 에 있는 허브 slug (`lol`, `tft`, `pokemon`, `silver-palace`, …) |
| `slug` | 아니오 | URL 마지막 조각(기본 = `id`). 기존 게임·허브·언어·정적 페이지 slug 와 겹치면 빌드 중단 |
| `anchor` | published 예 | 허브 안 도구의 기존 해시(`#tab-type`). `site/extra/<hub>/index.html` 에 그 `id` 가 실제로 있어야 함 |
| `status` | 아니오 | `draft`(기본) \| `published`. **published 만** 페이지·sitemap·색인·내부링크에 반영 |
| `lang` | 아니오 | 기본 = 허브 언어(`EXTRA_APPS[hub].lang`, 보통 `ko`). `config.languages` 안의 값 |
| `title` / `description` | published 예 | 문자열 또는 `{ko,en,zh-Hant}` 사전. `lang`(없으면 ko·en) 값 사용. 사이트 전체에서 **고유**해야 함(`check_seo_uniqueness`) |
| `lede` | 아니오 | 본문 첫 문단 |
| `keywords` / `aliases` | 아니오 | JSON-LD `keywords`·검색 색인 keys 에 들어감 |
| `updated` | published 예 | `YYYY-MM-DD`. sitemap `lastmod`·JSON-LD `dateModified`·화면 갱신일이 같은 값 |
| `cat` | 아니오 | `tool`(기본) \| `stats` \| `guide` — 검색 배지에 사용 |
| `content` | published 예 | `{renderer, source:{hub, block}}`. 본문 표·예시·계산기를 허브 원본 JSON 블록에서 빌드 시 생성(094-B). 없으면 published 빌드 중단 |

## 3. 생성되는 URL과 주소 규칙

- URL: **`/<hub>/<slug>/`** (예: `/pokemon/type-calculator/`). 독립 허브(`/<hub>/`)와 같은 루트 단위라 언어 접두사가 없습니다.
- 페이지 언어는 선언한 `lang`, `hreflang` 은 그 언어 + `x-default` 두 줄(단일 언어 페이지).
- `canonical`·`og:url` = `{site_origin}{base_path}/<hub>/<slug>/`
- `og:image` = 허브의 공유 카드(`/assets/img/og/<hub>.jpg`), `og:image:alt` = 페이지 title.
- 본문에는 `<h1>` 1개, 허브로 돌아가는 빵부스러기, **기존 허브 해시로 가는 "허브에서 도구 열기 →"(`/<hub>/#tab-...`)**, 같은 허브의 다른 독립 도구, 관련 링크(`extra_seo_links`)가 들어갑니다.
- `status=draft` 는 페이지를 만들지 않습니다. 기존 운영 화면에는 전혀 영향이 없습니다(`tools: []` 이면 출력 0줄 변경).

## 4. 기존 해시 호환 (P1-3)

- 독립 도구 URL 은 **기존 해시 동선을 대체하지 않습니다.** 허브의 `#tab-...` 탭과 `data/apps.json` 의 도구 링크, 검색 색인의 `/<hub>/#tab-...` 항목은 그대로입니다.
- 독립 페이지의 CTA 와 허브 내부링크가 서로를 가리켜, 해시로 들어오던 사용자·즐겨찾기(`nexa:favs:v1`)는 아무것도 바뀌지 않습니다.
- `resolve_tool_pages` 가 선언된 `anchor` 가 허브 원본 HTML 에 실제로 있는지 빌드 시 확인합니다(없으면 빌드 중단).

## 5. 검증 장치

- `scripts/check_build.py`
  - `check_tool_pages(site)`: 선언 스키마, published 페이지의 메타·canonical·OG·JSON-LD·sitemap·검색 색인·허브 내부링크 확인 +
    **더미 선언을 메모리에서 빌더에 통과시켜** 구조(페이지 HTML·sitemap 항목·draft 격리)가 동작하는지 매 CI 마다 확인.
  - `check_sitemap`: 독립 도구 URL 수·파일 존재·hreflang(lang+x-default)·lastmod=updated.
  - `check_seo_uniqueness`: title/description 중복, canonical=og:url, 내부링크 0(고아), dateModified=lastmod 가드에 자동 포함.
- `tests/090/test_p1_launch_seo.py`: 임시 DIST 에 더미 도구를 실제로 생성해 파일·메타·JSON-LD·sitemap·내부링크를 검증.
- `tests/run_js_tests.py`: 검색 색인·즐겨찾기 키 호환 회귀(기존 + P1 테스트).

## 6. 도구 담당(뮤즈)이 실제 도구를 공개로 올릴 때

1. `data/tool-pages.json` `tools[]` 에 항목을 추가합니다(위 스키마). 처음에는 `status: "draft"` 로 넣어도 빌드는 그대로입니다.
2. `title`·`description` 이 사이트의 다른 페이지와 겹치지 않는지 확인합니다(체크가 오류로 잡아 줍니다).
3. `anchor` 는 허브에 이미 있는 탭 id 를 적습니다. 아직 도구 화면이 허브 탭에 없다면, 먼저 허브 쪽에 해당 탭을 만든 뒤 공개합니다.
4. `status: "published"` 로 바꾸고 `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` 를 통과시키면 끝입니다.
5. 허브 원본(`site/extra/<hub>/index.html`)은 **고칠 필요가 없습니다.** builder 가 허브 관련 링크에 독립 URL 을 자동 주입합니다.

> 참고: `NEXA_TOOL_PAGES_FILE=<path>` 환경변수는 **구조 테스트용**으로 다른 선언 파일을 먹이는 통로입니다(운영 빌드에서는 쓰지 않습니다).

## 7. 본문 콘텐츠 인터페이스 (094-B)

- 허용 renderer: `tft-item-combiner` · `genshin-reactions` · `pokemon-type-chart`
  (+ 예약 `redeem-codes`: 쿠폰 모듈 `scripts/coupon_pages.py`의 `register_coupon_pages(site)`가
  `site.tool_content_renderers`에 렌더러를 등록하면 같은 통로를 씁니다. 모듈이 없으면 무동작,
  있으면 오류를 숨기지 않고 빌드를 멈춥니다. 호출은 Site당 1회입니다.)
- 렌더러 구현은 `scripts/tool_content.py`(순수 함수). 원본 데이터는 선언에 복사하지 않고
  `content.source`의 허브 JSON 블록(`tft-data`/`genshin-data`/`pkm-data`)만 읽습니다.
  원본 검증 실패 시 빈 표가 아니라 빌드 중단입니다.
- 초기 HTML에 표·대표 예시가 사전 렌더링되고, `site/static/js/tool-pages.js`가 임베드 JSON으로
  인페이지 계산을 합니다(fetch 없음). 전용 CSS는 `site/static/css/tool-pages.css`이며
  content 있는 도구 페이지에만 로드됩니다.
- `check_build.py check_tool_content()`가 원본 대조 건수·예시를 검사하고,
  `tests/094b`가 정답·예외를 고정합니다. 실브라우저 390/1280 검수는 별도 기록이 필요합니다.
