# 253-A — 타 주력 허브 바닥 점프 스크롤 CLS 스캔 · `/maplestory/` 수리

## 1. 측정 방법

- 도구: Playwright(Chromium 160) · 뷰포트 **390×844**(모바일) · **1280×720**(데스크톱) · `device_scale_factor=1`.
- 대상: 로컬 `dist/` fresh 빌드(`python3 scripts/build.py --clean`, 기준 `origin/source` `59e93ffe`)와 라이브 `https://tierq.pages.dev`(수리 전 배포본 = `59e93ffe`).
- 절차(252-A `/tft/` 선례와 동일):
  1. `load` 완료 후 2.5초 정착 대기 → **초기 정착 CLS** 기록 (`PerformanceObserver {type:'layout-shift', buffered:true}`, `hadRecentInput` 제외).
  2. `window.scrollTo(0, document.body.scrollHeight)` 원샷 점프 → 1.6초 대기 → **바닥 점프 스크롤 CLS** 기록(문서 높이·푸터 y 변화 포함).
  3. 맨 위로 → 다시 바닥 점프(2회차)까지 CLS 누적 확인.
- URL 매핑 메모: `/guides/` 는 404 이고 `/ko/guides/`(다국어 `/{lang}/guides/`)가 허브다. `/wuthering-waves/` 는 404 이고 `/wuwa/`(`/ko/wuthering-waves/` → 301)가 명조 허브다. `/` 는 언어 진입 랜딩(프리렌더 요약 없음), `/ko/` 는 한국어 홈이다.
- `/lol/` 은 **스캔만** 했다 — 뮤즈 251-B 독점 파일(`site/extra/lol/index.html` · `tierq-250b-*`)이므로 수정하지 않았다.

## 2. 스캔 결과 (CLS 수치)

### 2-1. 로컬 fresh `dist/` — 수리 전 → 수리 후

| 허브 | 390 초기 | 390 점프 | 1280 초기 | 1280 점프 | 판정 |
|---|---:|---:|---:|---:|---|
| `/` | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.05 미만 · 무수정 |
| `/ko/` | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.05 미만 · 무수정 |
| `/maplestory/` | 0 → 0 | **0.10501 → 0** | 0 → 0 | 0 → 0 | **≥0.05 수리** |
| `/wuwa/` (wuthering-waves) | 0 → 0 | 0 → 0 | 0.00299 → 0.00299 | 0 → 0 | 0.05 미만 · 무수정 |
| `/silver-palace/` | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.05 미만 · 무수정 |
| `/calendar/` | 0 → 0 | 0.00255 → 0.00255 | 0.00020 → 0.00020 | 0 → 0 | 0.05 미만 · 무수정 |
| `/ko/guides/` | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.05 미만 · 무수정 |
| `/en/guides/` (참고) | 0 → 0 | 0 → 0 | 0 → 0 | 0 → 0 | 0.05 미만 · 무수정 |
| `/lol/` (참고 · **수정 금지**) | 0 → 0 | **0.46086** | 0.01066 | 0 → 0 | ≥0.05 이나 뮤즈 251-B 독점 → 미수정·전달 |

### 2-2. 라이브 `https://tierq.pages.dev` (수리 전 배포본 · 253-A 착수 시점)

| 허브 | 390 초기 | 390 점프 | 1280 초기 | 1280 점프 | 비고 |
|---|---:|---:|---:|---:|---|
| `/` | 0 | 0 | 0.00222 | 0 | `NAV.nh-nav` 미세 시프트 |
| `/ko/` | 0 | 0 | 0 | 0 | |
| `/maplestory/` | 0 | **0.10501** | 0 | **0.00785** | 390 만 ≥0.05 (`FOOTER.foot.nx-footer` y 117→220) |
| `/wuwa/` | 0 | 0 | 0.00299 | 0 | `DIV.d69-check` 등 |
| `/silver-palace/` | 0 | 0 | 0 | 0 | |
| `/calendar/` | 0 | 0.00255 | 0 | 0 | `FOOTER.foot.nx-footer` y 433→428 |
| `/ko/guides/` | 0 | 0 | 0 | 0 | |
| `/en/guides/` | 0 | 0 | 0 | 0 | |
| `/lol/` (수정 금지) | 0 | **0.46086** | 0.01066 | **0.21753** | `FOOTER.foot.nx-footer` y 0→204(390) · 191→570(1280) |

## 3. `/maplestory/` 원인 · 수리

### 원인 (390×844 로컬 · 라이브 동일)

- 초기 정착 CLS 는 0. `window.scrollTo(0, document.body.scrollHeight)` 점프 시 **layout-shift 0.10501**(t≈2.65s, shift 원소 `footer.foot.nx-footer`, 뷰포트 y 117→220) 1건.
- 지연 이미지가 아니라 **prerender 요약 카드(`section.prerender-summary[data-seo-related="maplestory"]`)** 였다.
  - `site/static/css/nexa-chrome.css` 의 전역 `.prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px; }` + 이 페이지 인라인 보정 `section[data-seo-related]{contain-intrinsic-size:auto 576px}` 가 화면 밖 SEO 요약 카드를 **578px** 로 예약.
  - 바닥 점프로 카드가 뷰포트에 들어오면 실높이 **681px**(+103px)로 커지며 아래 푸터가 103px 밀림 → 문서 높이 6739→6842 · 푸터 y 6115→6218.
  - 1280×720 은 예약 578px → 실높이 656px(+78) 이지만 다른 카드가 −60px 줄어 순증 +18px → shift 0.00785(라이브 실측)로 0.05 미만.
- 같은 원인의 문서 높이 변화가 `/wuwa/`(390 10535→10855 · 1280 5816→6107)와 `/silver-palace/`(390 6422→6684 · 1280 3786→4058)에서도 보이지만, 원샷 점프에서 **layout-shift 엔트리 0**(리빌이 스크롤과 같은 프레임에 일어나 이전 화면에 없던 원소의 이동으로 잡히지 않음)이고, 600px 스텝 스크롤(120ms 간격)에서도 CLS 0 이었다 → 이번 기준(0.05 이상)에선 무수정.

### 수리 (최소 1줄 · 252-A `/tft/` · 225-A ARC 와 같은 방식)

`site/extra/maplestory/index.html` 의 두 번째 인라인 `<style>`(nexa-chrome.css 링크 뒤) 끝, `</style>` 바로 앞에 고특이도 오버라이드 1줄 + 253-A 주석 3줄:

```css
/* 253-A: nexa-chrome.css의 `.prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px }` 와
   위 576px 예약 때문에 화면 밖 요약 카드가 바닥 점프 스크롤 때 실높이로 커져(390 578→681px) 푸터가 밀리는
   CLS 0.105(390)가 났다 — 이 페이지에서는 처음부터 실높이로 렌더한다(252-A tft · 225-A ARC 와 같은 방식). */
html[data-nxs-game="maplestory"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }
```

- 특이도: `html[data-nxs-game="maplestory"] .prerender-summary` (0,2,1) > `section[data-seo-related]` (0,1,1) · `.nx-main>.prerender-summary` (0,2,0) · `.prerender-summary` (0,1,0). 전역 `nexa-chrome.css` 와 기존 페이지 예약 규칙은 그대로 둔다(다른 페이지 영향 0 · `tests/230b` 의 `auto 336px` 규칙 유지).
- `/lol/` 은 파일을 열지 않았다(수정 0).

### 수리 후 (로컬 fresh 빌드 실측)

| 지표 | 수리 전 (로컬) | 수리 후 (로컬) |
|---|---|---|
| `/maplestory/` 초기 정착 CLS 390 / 1280 | 0 / 0 | 0 / 0 |
| `/maplestory/` 바닥 점프 스크롤 CLS 390 / 1280 | **0.10501** / 0 | **0** / 0 |
| 문서 높이 390 (전→후) | 6739→6842 | 6818→6818 (불변) |
| 문서 높이 1280 (전→후) | 3882→3899 | 3899→3899 (불변) |
| 푸터 y 390 / 1280 | 6115→6218 / 3404→3422 | 6194→6194 / 3422→3422 (불변) |
| 재점프(위→아래 2회차) CLS | 0.10501 | 0 |

- 수리 후 다른 허브 수치는 표 2-1 과 동일(변화 없음).
- 라이브 재실측(배포 후)은 Issue #32 보고 댓글에 남긴다.

## 4. 회귀 가드

`tests/253a/test_253a_hub_scroll_cls.py` — ① maplestory 인라인 `<style>` 안에 고특이도 오버라이드 규칙이 있고 `</style>` 앞·`nexa-chrome.css` 링크 뒤에 위치하며 주석에 `253-A` 가 있음 ② 기존 페이지 예약 규칙(`auto 336px` · `auto 576px`)은 유지 ③ 전역 `nexa-chrome.css` 의 `content-visibility: auto` 규칙은 유지 ④ `/lol/` 파일에는 253-A 손대지 않음(수정 금지 파일).

## 5. 측정 스크립트·원자료 (워크스페이스 · 커밋 아님)

- `/workspace/work/tierq-253a-scan.py` (로컬/라이브 공용 스캐너) · `/workspace/work/tierq-253a-debug.py` (요소 높이 추적) · `/workspace/work/tierq-253a-step.py` (스텝 스크롤 비교)
- `/workspace/work/253a-scan-local-before.json` · `253a-scan-local-after.json` · `253a-scan-live-before.json`
