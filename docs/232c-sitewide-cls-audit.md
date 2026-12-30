# 232-C — 전 사이트 잔여 페이지 CLS·404·UX 지뢰 전수 스캔 (`111ac10`)

- **기준 `source` 커밋**: `111ac10` (`c210706` + `16b7387` ARC `1280` 폴드 `854→746px` 수리 + PR `#402` `229-A` 병합 완료)
- **측정 일시**: `2026-12-30 16:28~16:31 KST` (로컬 fresh `dist/` · Playwright Chromium · `1280×800` & `390×844`)
- **측정 프로필** (`228-C`와 동일 기준):
  - **Profile A (`P-A`)**: clean `localStorage`
  - **Profile B (`P-B`)**: `nexa:favs:v1=["tft","lol","maplestory","pokemon","genshin","starrail","silver-palace"]`, `nexa:codes:used:v1=["GENSHINGIFT","STARRAILGIFT"]`, `nexa:recent:v1=["/pokemon/","/genshin/","/starrail/","/silver-palace/"]`
- **회차 규칙**: 조합별 기본 2회, **`CLS > 0.05` 감지 시 즉시 +3회 추가(총 5회)** 재현성 확인
- **선행 UX 표준 게이트 (`111ac10`)**: `python3 tests/verify_ux_standards.py` → **`UX_STANDARDS_OK (errors=[])`** (`1280:/arc-raiders/ firstRowTop=746`, 라이브 `200`, `CLS 0.006185`)
- **참고 (기존 `228-C` 측정 완료분)**: `/`, `/ko/`, `/tft/`, `/lol/`, `/arc-raiders/`, `/wuwa/` PASS · `/maplestory/` `390` `0.150103` & `/calendar/` `1280` `0.610665` / `390` `0.811611` (`232-B` 수리 대상)

## 1. 심각도 순 결함 요약 (차기 수리 백로그 — `232-B` 이후 진행)

> **전수 결과**: 10개 경로 × 2뷰포트 × 2프로필 = **40개 조합** 전수 **`HTTP 200` · `ovf <= 0` · `local_404 = 0` · `console_err = 0` · `page_err = 0`**. 발견된 결함은 **모두 순수 CLS(4개 경로 · 8개 조합)**이며, `/feed/`·`/my/`(및 기존 `/calendar/`)는 **공통 oneflow 주입 UI(`SECTION.of-card.of-today`, `DIV.of-controls`, `DIV#of-actions`, `DIV#of-patches`, `NAV#of-dock`)**가 주요 이동 요소로 공통 지목된다.

| 심각도 | 경로 | 최악 조합 (`111ac10`) | Max CLS (재현) | 발생 시각 · 핵심 이동 요소 (`sources`) | 원인 가설 · 권장 수리 |
|---|---|---|---|---|---|
| **P0** | `/feed/` | `390×844` P-A (`1280` P-A · `390` P-B) | **`0.811611`** (`3/5`) / `0.667858` (`3/5`) / `0.594691` (`3/5`) | `t=309~351ms` · `SECTION#feed-panel.nx-panel`, `SECTION.of-card.of-today`, `DIV.nx-card`, `DIV.of-controls`, `DIV#of-actions.of-actions`, `NAV#of-dock.of-dock`, `ASIDE.nx-rail`, `SECTION.nx-card.fd-rail-card` | 초기 HTML에 피드 목록 및 oneflow 슬롯 높이가 비어 있어 `nexa-oneflow.js`·피드 렌더 시 전체 패널이 밀림(`/calendar/` `0.61/0.81`과 동일 계열). 공통 oneflow 슬롯 `min-height` 예약 + `#feed-panel` 초기 높이 예약 필요 |
| **P1** | `/my/` | `390×844` P-B (`1280` P-B · `390` P-A) | **`0.171523`** (`4/5`) / `0.071887` (`5/5`) / `0.066768` (`5/5`) | `t=286~459ms` · `SECTION.of-card.of-today`, `DIV#panel-overview.nx-panel`, `DIV#of-patches.of-sub`, `DIV#of-actions.of-actions`, `SECTION.nx-card`, `BUTTON#tab-advisor.nx-tab` *(부차 `t=272ms` `DIV.nx-utils` `0.005823`)* | 즐겨찾기·코드 사용 기록이 있는 P-B에서 `.of-today` 카드가 뒤늦게 확장되며 `#panel-overview` 전체를 밀어냄. `/feed/`·`/calendar/`와 동일하게 oneflow 영역 고정 슬롯 예약 권장 |
| **P2** | `/sts2/` | `1280×800` P-A | **`0.067132`** (`1/5` 간헐) | `t=512ms` · `P.nx-note`, `DIV.nx-card`, `FIGURE.st-hero-shot` | 히어로 이미지/카드(`FIGURE.st-hero-shot`) 높이 확정 지연에 따른 간헐 시프트 (`P-B` 및 `390`은 `0 ×2`). `aspect-ratio`/`min-height` 명시 권장 |
| **P2** | `/starrail/` | `1280×800` P-A (`1280` P-B) | **`0.05518`** (`5/5` · `3/5`) | `t=554~623ms` · `DIV.d69-check`, `DIV.nx-shell.nx-layout`, `svg`, `OL.d72-steps`, `BUTTON.sr-btn.sm` | `1280`에서만 재현(`390`은 `0.029497` PASS). 상단 체크리스트(`DIV.d69-check`) 주입 또는 크기 확정이 레이아웃을 밀어냄. `.d69-check` `min-height` 예약 권장 |

### 클린 PASS 경로 (6개 경로 · 24개 조합 전수 PASS)
- `/pokemon/`: `1280` `<= 0.000388`, `390` **`0 ×4`** (`ovf=-15`, `404=0`)
- `/genshin/`: `1280` `0.003998`, `390` `0.00229` (`ovf=0`, `404=0`)
- `/silver-palace/`: `1280` `<= 0.000172`, `390` `0.002021` (`ovf=0`, `404=0`)
- `/ko/guides/`: 전 조합 **`0 ×8`**
- `/ko/guides/maplestory-weekly-boss-crystal-guide/`: 전 조합 **`0 ×8`**
- `/ko/guides/lol-aram-mayhem-augment-guide/`: 전 조합 **`0 ×8`**

## 2. 전수 실측 표 (10개 경로 × 2뷰포트 × Profile A/B · 40조합)

| 경로 | 뷰포트 | 프로필 | 회차 CLS | Max CLS | `ovf` | `local_404` | `cerr`/`perr` | 판정 / 비고 |
|---|---|---|---|---:|---:|---:|---:|---|
| `/pokemon/` | `1280×800` | P-A | `[0, 0.000388]` | `0.000388` | `-15` | `0` | `0/0` | PASS |
| `/pokemon/` | `1280×800` | P-B | `[0, 0.000388]` | `0.000388` | `-15` | `0` | `0/0` | PASS |
| `/pokemon/` | `390×844` | P-A | `[0, 0]` | `0` | `-15` | `0` | `0/0` | PASS |
| `/pokemon/` | `390×844` | P-B | `[0, 0]` | `0` | `-15` | `0` | `0/0` | PASS |
| `/genshin/` | `1280×800` | P-A | `[0.003998, 0.003998]` | `0.003998` | `0` | `0` | `0/0` | PASS |
| `/genshin/` | `1280×800` | P-B | `[0.003998, 0.003998]` | `0.003998` | `0` | `0` | `0/0` | PASS |
| `/genshin/` | `390×844` | P-A | `[0.00229, 0.00229]` | `0.00229` | `0` | `0` | `0/0` | PASS |
| `/genshin/` | `390×844` | P-B | `[0.00229, 0.00229]` | `0.00229` | `0` | `0` | `0/0` | PASS |
| `/starrail/` | `1280×800` | P-A | `[0.05518, 0.05518, 0.05518, 0.05518, 0.05518]` | **`0.05518`** | `0` | `0` | `0/0` | **FAIL** (`t=554ms` `DIV.d69-check`) |
| `/starrail/` | `1280×800` | P-B | `[0, 0.05518, 0.05518, 0.05518, 0]` | **`0.05518`** | `0` | `0` | `0/0` | **FAIL** (`t=623ms` `DIV.d69-check`) |
| `/starrail/` | `390×844` | P-A | `[0.029497, 0.029497]` | `0.029497` | `0` | `0` | `0/0` | PASS (`t=509ms` `DIV.sr-hero-side`, `.d69-check`) |
| `/starrail/` | `390×844` | P-B | `[0.029497, 0.029497]` | `0.029497` | `0` | `0` | `0/0` | PASS (`t=569ms` `DIV.sr-hero-side`, `.d69-check`) |
| `/silver-palace/` | `1280×800` | P-A | `[0.000172, 0]` | `0.000172` | `0` | `0` | `0/0` | PASS |
| `/silver-palace/` | `1280×800` | P-B | `[0, 0.000172]` | `0.000172` | `0` | `0` | `0/0` | PASS |
| `/silver-palace/` | `390×844` | P-A | `[0.002021, 0.002021]` | `0.002021` | `0` | `0` | `0/0` | PASS |
| `/silver-palace/` | `390×844` | P-B | `[0.002021, 0.002021]` | `0.002021` | `0` | `0` | `0/0` | PASS |
| `/my/` | `1280×800` | P-A | `[0.033749, 0.033749]` | `0.033749` | `0` | `0` | `0/0` | PASS (`t=315ms` `#panel-overview`, `#of-patches`) |
| `/my/` | `1280×800` | P-B | `[0.071887, 0.071887, 0.071887, 0.071887, 0.071887]` | **`0.071887`** | `0` | `0` | `0/0` | **FAIL** (`t=346ms` `.of-today`, `#panel-overview`) |
| `/my/` | `390×844` | P-A | `[0.066768, 0.066768, 0.066768, 0.066768, 0.066768]` | **`0.066768`** | `0` | `0` | `0/0` | **FAIL** (`t=286ms` `#panel-overview`, `#of-patches`) |
| `/my/` | `390×844` | P-B | `[0, 0.1657, 0.1657, 0.171523, 0.1657]` | **`0.171523`** | `0` | `0` | `0/0` | **FAIL** (`t=459ms` `.of-today` `0.1657` + `t=272ms` `.nx-utils`) |
| `/sts2/` | `1280×800` | P-A | `[0, 0.067132, 0, 0, 0]` | **`0.067132`** | `0` | `0` | `0/0` | **FAIL** (`t=512ms` `P.nx-note`, `FIGURE.st-hero-shot`) |
| `/sts2/` | `1280×800` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/sts2/` | `390×844` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/sts2/` | `390×844` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/feed/` | `1280×800` | P-A | `[0.594691, 0, 0, 0.594691, 0.594691]` | **`0.594691`** | `0` | `0` | `0/0` | **FAIL** (`t=351ms` `#feed-panel`, `.of-controls`, `.fd-rail-card`) |
| `/feed/` | `1280×800` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/feed/` | `390×844` | P-A | `[0.811611, 0.811611, 0, 0, 0.811611]` | **`0.811611`** | `0` | `0` | `0/0` | **FAIL** (`t=309ms` `#feed-panel`, `.of-today`, `#of-dock`, `.nx-rail`) |
| `/feed/` | `390×844` | P-B | `[0.667858, 0.667858, 0, 0.667858, 0]` | **`0.667858`** | `0` | `0` | `0/0` | **FAIL** (`t=343ms` `#feed-panel`, `.fd-body`, `#of-actions`, `#of-dock`) |
| `/ko/guides/` | `1280×800` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/` | `1280×800` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/` | `390×844` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/` | `390×844` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/maplestory-weekly-boss-crystal-guide/` | `1280×800` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/maplestory-weekly-boss-crystal-guide/` | `1280×800` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/maplestory-weekly-boss-crystal-guide/` | `390×844` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/maplestory-weekly-boss-crystal-guide/` | `390×844` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/lol-aram-mayhem-augment-guide/` | `1280×800` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/lol-aram-mayhem-augment-guide/` | `1280×800` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/lol-aram-mayhem-augment-guide/` | `390×844` | P-A | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |
| `/ko/guides/lol-aram-mayhem-augment-guide/` | `390×844` | P-B | `[0, 0]` | `0` | `0` | `0` | `0/0` | PASS |

*(주: 모든 조합 `HTTP 200`, `ovf <= 0`, `local_404 = 0`, `console_err = 0`, `page_err = 0`. 외부 오리진은 `ctx.route`로 차단하고 `ERR_FAILED`/`ERR_ABORTED`/`ERR_NAME_NOT_RESOLVED`는 제외.)*

## 3. 다음 액션 연결
1. **뮤즈 (`232-B` 현재 스코프 유지)**: 진행 중인 4파일(`maplestory`·`calendar`·`nexa-chrome.css`·`wuwa`)에 집중해 `5/5` 졸업 게이트를 먼저 마감(ARC `1280` `top=746px`는 `16b7387` 완료, `tests/228b/test_codes_quick_filter_copy.py` 가드만 선택 유지).
2. **차기(`233-B` 권장) 백로그 — 공통 oneflow 단일 수리 시너지**: `/calendar/`(`0.61/0.81`)·`/feed/`(`0.59/0.81/0.67`)·`/my/`(`0.07/0.17`) 3개 플랫폼 페이지의 원인이 `SECTION.of-card.of-today` 등 공통 oneflow 주입 레이아웃 시프트로 수렴한다. 공통 슬롯 예약(`nexa-oneflow.css` / 초기 마크업)을 함께 다루면 3개 페이지가 동시에 안정화되며, 이어 `/starrail/` `DIV.d69-check`·`/sts2/` `FIGURE.st-hero-shot` `min-height`/`aspect-ratio`를 정리한다.
3. **Antigravity (`232-C` 대기)**: `232-B` 도착 즉시 `5/5` 전원 공식 졸업 최종 선언 + `232-A`(엣지 Sitemap · `069e~073e` · 메이플 통합검색 편입) 연속 배포.
