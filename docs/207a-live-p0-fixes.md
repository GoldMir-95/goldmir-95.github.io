# 207-A 라이브 P0 3종 + GA 동의 배너 닫기 수리

- 기준: `origin/source` `950748b4` → 브랜치 `feat/207a-live-p0-fixes` (Draft PR · 병합·배포 없음)
- 범위: P0-1 라이브 헤더 통합검색 연결 · P0-2 `POST /api/events/pageview` `storage:"error"` 원인 규명·수리 ·
  P0-3 Vercel 호스트 이원화(404 링크·placeholder noindex) · P1-1 GA 동의 배너 「닫기」 무동작 수리
- 금지 영역 무수정: `site/extra/**` · `site/templates/**` · `site/static/css/**` · `CHANGELOG.md` ·
  `HANDOFF.md` · `dist/**`(빌드 후 HEAD 복원) · `.github/workflows/**`
- 기존 Draft PR과 중복 0: `#359`(204-A) `events/{pageview,search}` CORS · `#360`(205-A) `data/**` ·
  `#361`(205-B) `site/static/js/chrome.js` 배선

## P0-1 — 라이브 헤더 통합검색 연결 (705건 자산 실전 구동)

### 변경
1. `nextjs-app/src/app/api/search/unified/route.ts`
   - `UNIFIED_CORS_ALLOWED_ORIGINS` = 정확한 3곳(`https://goldmir-95.github.io` ·
     `https://goldmir-95-github-io.vercel.app` · `http://localhost:3000`)만. `*` 0건 ·
     `Access-Control-Allow-Credentials` 미사용.
   - `OPTIONS`: 허용 Origin → **204** + `Access-Control-Allow-Origin: <Origin>` +
     `Access-Control-Allow-Methods: GET, OPTIONS` + `Access-Control-Allow-Headers: Content-Type` +
     `Access-Control-Max-Age: 86400` + `Vary: Origin` + `Cache-Control: no-store` + 보안 헤더.
     비허용 Origin·Origin 없음 → **403 `origin_not_allowed`** + ACAO 없음.
   - `GET`: 모든 응답(200·400·429·500)에 허용 Origin 일 때만 ACAO, 항상 `Vary: Origin`.
     기존 레이트 리밋(분당 30·일 3000)·캐시(200 public 30+SWR 120초)·보안 헤더·405 계약 그대로.
2. `scripts/build.py`
   - `SEARCH_API_META_NAME = "nexa-search-api"` · `SEARCH_API_PROD_URL =
     "https://goldmir-95-github-io.vercel.app/api/search/unified"`.
   - `Site.inject_search_api_meta()` 로 `<head>` 에 1회만 주입(이미 있으면 그대로).
     호출: `render_page`(홈·게임 허브·가이드·정책 등 base.html 전 페이지) · `build_root` ·
     `build_extra`(독립 허브 index).
   - 운영 호스트가 아닌 `--origin`(localhost 등) 빌드에서는 심지 않는다(기존 089·091-A 호스트 가드 패턴).
   - 소비자 확인: `site/static/js/nexa-175-176b.js` `metaContent("nexa-search-api")` —
     값이 있으면 절대 URL 사용, 없으면 상대경로 `/api/search/unified` → 로컬 색인 폴백(기존 그대로).

### 검증 (로컬 `next start` + `build.py`)
- `OPTIONS` 허용 3곳 → 204 + ACAO/Allow-Methods/Headers/Max-Age/Vary. 비허용 5종·Origin 없음 → 403 + ACAO 없음.
- `GET /api/search/unified?q=루시안` 허용 Origin → 200 · `Access-Control-Allow-Origin` · `X-Search-Items: 705`.
  비허용·무Origin → ACAO 없음.
- `python3 scripts/build.py --clean` → HTML 162개 중 154개에 meta 1회(나머지는 404·리다이렉트 스텁),
  `dist/ko/index.html` · `dist/lol/index.html` · 가이드 페이지 등 확인 · `scripts/check_build.py` 오류 0·경고 0.

## P0-2 — `POST /api/events/pageview` `storage:"error"` 원인과 수리

### 원인 (정확히 확인)
1. **스키마·제약 위반이 아니다.** 라이브 `nexa-prod` `page_views` 를 읽기 전용 조회한 결과:
   - `device_class` 컬럼이 존재(006 마이그레이션 적용됨) — `?select=id,device_class` 200.
   - 전수 감사 당시의 정상 본문 그대로의 행 **id=3** 이 `2026-12-29T04:31:10.01936+00:00`
     (KST 13:31:10, 감사 시간대)에 저장돼 있었다: `browser_id a0000000-0000-4000-8000-000000000001` ·
     `path /ko/` · `device_class desktop` · `is_test false` · `referrer_host/utm_* null`.
   - 즉 응답은 `stored:false, storage:"error"` 였지만 **INSERT 는 커밋됐다**. CHECK/NOT NULL 위반이면
     행이 생길 수 없다. 감사 본문(`/ko/`, `ko`, `desktop`, UUID v4)은 001·006 의 모든 CHECK
     (경로 소문자 1~200·`lang` 3값·`device_class` 4값·UTM null)를 통과한다.
2. **진짜 원인은 1500ms 클라이언트 타임아웃 레이스.**
   - `analytics.ts` `recordPageView()` 는 `withTimeout(insertPageView(input), ANALYTICS_TIMEOUT_MS=1500)` 으로
     INSERT 프로미스를 경쟁시켰다. 그 프로미스 안에는 `@supabase/supabase-js` 동적 import + `createClient`
     (서버리스 콜드스타트)까지 포함돼 있었다.
   - 2026-12-29 라이브 `POST /api/events/pageview`(동일 본문, `is_test:true`, 5회 연속) 실측 응답 시간은
     **0.92~1.06초**. 남은 여유가 0.4~0.6초뿐이라 콜드 인스턴스나 일시 지연에 1500ms 가 먼저 터졌고,
     INSERT 는 백그라운드에서 커밋된 뒤 응답만 `storage:"error"` 가 됐다(행 id=3 실증).
   - 라우트 응답은 `error_code` 를 싣지 않아 타임아웃인지 제약 위반인지 구분할 수 없었다.

### 수리 (`nextjs-app/src/lib/analytics.ts` · `events/pageview/route.ts`)
- `ANALYTICS_INSERT_TIMEOUT_MS = 4000` 신설해 실제 INSERT 대기에 사용. 149-A 계약 상수
  `ANALYTICS_TIMEOUT_MS = 1500` 은 하위 호환으로 유지(기존 테스트 계약).
- `recordSearchEvent`·`recordPageView` 는 `await createServiceRoleClient()` 로 클라이언트 초기화를
  **상한 밖에서 먼저** 끝낸 뒤 `withTimeout(..., 4000)`.
- INSERT 에러에 PostgREST `code` 를 보존(`page_views insert failed [23514]: ...`)하고
  `classifyInsertError()` 가 `supabase_timeout` · `supabase_check_violation`(23514) ·
  `supabase_not_null_violation`(23502) · `supabase_unique_violation`(23505) ·
  `supabase_undefined_column`(42703) · `supabase_undefined_table`(42P01) ·
  `supabase_permission_denied`(42501) · `supabase_pgrst204` · `supabase_http_<status>` ·
  `supabase_pg_<code>` · `supabase_error` 로 분류.
- 실패 시 서버 로그 1줄: `{"event":"analytics_insert_error","table":...,"error_code":...,"pg_code":...,
  "constraint":...}` — 원문 메시지·PII·비밀값·키는 남기지 않는다.
- `POST /api/events/pageview` 202 응답에 `error_code` 추가(성공 시 null). 기존 상태 코드·필드·PII 가드 그대로.
- `ANALYTICS_TIMEOUT_MS = 1500` · 클라이언트 초기화 상한 밖 · `error_code` 분류 · 진단 로그 · 1700ms 지연 INSERT 도
  `stored:true` 가 되는지 Node 22 하네스로 회귀 고정(`tests/207a`).

### 검증
- 라이브 재실측(2026-12-29 14:03 KST): `202 {"ok":true,"device_class":"desktop","stored":true,"storage":"supabase"}`
  5/5 · 응답 0.92~1.06초. 이 검증으로 들어간 행은 전부 `is_test:true`(집계 제외).
- 새 `analytics.ts` 로 라이브 `nexa-prod` 스모크 1회: `stored:true, storage:"supabase"` · **1215ms**
  (이전 1500ms 상한이면 위험권).

## P0-3 — Vercel 호스트 이원화

- `nextjs-app/src/app/_external-links.ts` 신설(`SILVER_PALACE_HUB_URL = "https://goldmir-95.github.io/silver-palace/"`).
  142-B 계약(`*.tsx` 도메인 하드코딩 금지)을 지키려고 상수는 `.ts` 모듈에 둠.
- 깨진 `/silver-palace` 404 링크 수리: `page.tsx`(홈 주력 허브) · `_shell.tsx`(헤더 허브 전환 →
  외부 URL 은 `window.location.assign`) · `not-found.tsx`(404 CTA) · 미션 상세 브레드크럼.
  `/codes` 등 다른 상대경로 깨진 링크는 `nextjs-app/src/app/**` 에 없음 확인.
- placeholder noindex:
  - `lol/page.tsx` · `tft/page.tsx` → `metadata` 에 `robots: { index: false, follow: false }`.
  - `silver-palace/missions/[slug]/page.tsx` · `guide/[slug]/page.tsx` → `generateMetadata` 에서
    데이터(`mission`/`guide` prop)가 없으면 `robots: { index: false, follow: false }`.
- 검증 (`npx tsc --noEmit` 통과 · `npm run build` rc 0 · 로컬 `next start` curl):
  `/lol` · `/tft` · `/silver-palace/missions/constabulary-safe` · `/guide/test-guide` →
  `<meta name="robots" content="noindex, nofollow"/>` · 홈 링크 `href="https://goldmir-95.github.io/silver-palace/"`.

## P1-1 — GA 동의 배너 「닫기」 무동작 수리 (`scripts/build.py`)

- 원인: 배너 닫기 버튼이 `on(c, render)` → `state()` 가 `undecided` 그대로라 `render()` 가 즉시 배너를 재부착.
- 수리: `sessionStorage` 키 `nexa:analytics:dismissed` + 인메모리 폴백 `dismissedMem`.
  - 닫기 → `dismiss()` (`dismissedMem=true; sessionStorage['nexa:analytics:dismissed']='1'; render()`).
  - `render()` 는 `undecided && !dismissed()` 일 때만 배너, 그 외에는 작은 「통계 설정」 런처만.
  - 허용/거부(`grant`/`deny`) 시 `sdel(DK)` + `dismissedMem=false` 로 동의 상태 초기화.
  - 런처 클릭으로 패널 다시 열기·재닫기·허용/거부 모두 기존 흐름 유지.
- 검증: `tests/207a` quickjs 하네스(닫기 → 배너 숨김+런처 · 같은 세션 새 문서 배너 0 ·
  다시 열기 · 허용 시 gtag 1회+dismissed 초기화 · 거부 · sessionStorage 없는 기존 092-A 하네스 호환),
  기존 `tests/092a/test_privacy_consent_092a.py` **31 passed · 0 failed**.

## 검증 요약

| 항목 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | pass (rc 0) |
| `python3 scripts/check_build.py` | 오류 0 · 경고 0 (HTML 162) |
| `cd nextjs-app && npx tsc --noEmit` | pass (rc 0) |
| `cd nextjs-app && npm run build` | pass (rc 0) |
| `pytest tests/207a/` | 26 passed |
| `pytest tests/142b tests/149a tests/173a tests/173a_part2 tests/175a tests/195a` | 147 passed · 2 skipped · 기존 stale 2건 실패(아래) |
| `tests/092a` (consent) | 31 passed · 0 failed |

기존 stale 실패 2건(이번 변경과 무관, `source` `950748b4` 시점부터):
1. `tests/175a::NodeRuntimeHarnessTests::test_search_route_runtime` — 하네스가 `@/lib/unified-search-bundled`
   import 를 치환하지 않아 `ERR_MODULE_NOT_FOUND`(308c9b5d 에서 추가된 import).
2. `tests/195a::BuildTraceTests::test_trace_includes_generated_search_data` — `.next` 가 있을 때 기대 목록에
   `lol/duo-synergy.json`(202-A 추가)이 빠져 실패.
