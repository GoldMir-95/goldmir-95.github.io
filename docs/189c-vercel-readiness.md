# 189-C `nextjs-app/` Vercel 배포 직전 원샷 스모크 점검 & 환경변수 감사 보고서

- **작성 시각**: 2026-12-28 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `eac6b19`
- **점검 범위**: `nextjs-app/` 정적 계약 감사(`66` TS/TSX · API `15`종) · 5대 핵심 엔드포인트 · Vercel 환경변수 누락/오타 교차 점검 · `prelaunch_preflight_final.py` 실측 소견

> **⚠️ 환경 제약 투명 고지 (VM 오프라인)**
> 본 원격 실행 VM은 `registry.npmjs.org` DNS 해석이 차단(`curl: (6) Could not resolve host: registry.npmjs.org`)되어 있고 `nextjs-app/node_modules` 및 `~/.npm` 캐시가 비어 있어 **`npm ci && npx tsc --noEmit && npm run build && npm run start` 실실행은 불가**했다. 임의 성공 수치를 기재하지 않으며, 오프라인 정적 감사 결과와 운영자 로컬/Vercel Preview 실행 명령을 그대로 분리 제공한다.

---

## 1. 정적 TypeScript / Next.js 계약 감사 결과 (`PASS`)

| 항목 | 기준 | 실측 결과 | 판정 |
|---|---|---|---|
| `nextjs-app/src/` 전체 TS/TSX 파일 | — | **`66`개** (`app/api/**/route.ts` **`15`개**) | ✅ 확인 |
| `prototypes/` 금지 import | `0`건 | **`0`건** | ✅ PASS |
| `@/*` 경로 별칭 import 실존 해석 | 미해석 `0`건 | **`0`건** (전수 실존 확인) | ✅ PASS |
| `next.config.ts` 설정 | 보안 헤더·루트·no-store | `reactStrictMode: true` · `poweredByHeader: false` · `serverExternalPackages: ["google-auth-library"]` · `turbopack.root` & `outputFileTracingRoot` = 저장소 루트 · `/api/:path*` `Cache-Control: no-store` · 4대 보안 헤더 확인 | ✅ PASS |
| `env.ts` ↔ `.env.example` 동기화 | 차이 `0`건 | 양방향 차이 **`0`건** (18개 키 완전 일치) | ✅ PASS |
| `PUBLIC_ENV_NAMES` ↔ `SERVER_ONLY_ENV_NAMES` 겹침 | `0`건 | **`0`건** (공개 `3`종 · 서버 전용 `15`종 엄격 분리) | ✅ PASS |
| `package.json` 엔진/버전 | Node `>=20.9.0` | `next: 16.5.3` · `react: 19.3.1` · `typescript: ^5.9.3` · `@supabase/supabase-js: ^2.121.0` · `google-auth-library: ^11.4.1` | ✅ 확인 |

### 5대 핵심 엔드포인트 정적 점검표

| 엔드포인트 | 파일 (줄 수) | 확인된 가드/핸들러 | 판정 |
|---|---|---|---|
| `GET /api/health` | `src/app/api/health/route.ts` (49L) | `envPresenceReport(ALL_ENV_NAMES)` (값 무노출·boolean만), `getSheetHealthStates()`, `supabaseConfigStatus()`, `Cache-Control: no-store`, `force-dynamic` | ✅ PASS |
| `GET /api/search/unified` | `src/app/api/search/unified/route.ts` (253L) | 초성 검색 · 30/분 & 3000/일 레이트리밋(`429` + `Retry-After`) · `UNIFIED_SECURITY_HEADERS` 5종(CSP 포함) · `POST`/`PUT`/`PATCH`/`DELETE` `405` | ✅ PASS |
| `POST /api/events/search` | `src/app/api/events/search/route.ts` (153L) | `containsPii()` + `sanitizeQuery()` · 잘못된 요청 `400` 차단 · `GET`/`PUT`/`DELETE` `405` | ✅ PASS |
| `GET /sitemap.xml` | `src/app/sitemap.ts` (56L) | `resolveSiteUrl()` · `getPublishedMissions()` (`status === "published"` 이중 필터) · `revalidate = 300` (5분 ISR) | ✅ PASS |
| `GET /robots.ts` | `src/app/robots.ts` (22L) | `allow: "/"` · `disallow: ["/api/"]` · `sitemap: {origin}/sitemap.xml` · `resolveSiteUrl()` | ✅ PASS |

---

## 2. Vercel 환경변수 복붙 표 (운영자 즉시 입력용)

> 값은 **Vercel Dashboard → Project Settings → Environment Variables** 에만 입력한다. `.env.example`·PR·채팅·로그에 비밀값 절대 금지.

### A. 1단계 필수 / 운영 가드

| 구분 | 변수명 (정확한 철자) | 노출 범위 | 비고 / 입력값 안내 |
|---|---|---|---|
| 필수 | `NEXA_MISSIONS_SHEET_ID` | Server | Google Sheets 주소 `/d/<ID>/` |
| 필수 | `GOOGLE_SERVICE_ACCOUNT_EMAIL` | Server | 서비스 계정 이메일 (시트에 보기 전용 공유) |
| 필수 | `GOOGLE_PRIVATE_KEY` | Server | JSON `private_key` 값 (**줄바꿈 `\n` 이스케이프 주의**) |
| 필수 | `NEXT_PUBLIC_SUPABASE_URL` | Public | Supabase Project URL (**`SUPABASE_URL` 오타 금지**) |
| 필수 | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Public | Supabase anon public key (**`SUPABASE_ANON_KEY` 오타 금지**) |
| 필수 | `SUPABASE_SERVICE_ROLE_KEY` | Server | **절대 `NEXT_PUBLIC_` 붙이지 말 것** |
| 운영 가드 | `USE_DEV_SAMPLE_DATA` | Server | **`false`** (179-A 프리플라이트 체크 항목) |
| 운영 가드 | `ANALYTICS_IS_TEST` | Server | **`false`** (179-A 프리플라이트 체크 항목) |
| 사이트 | `NEXT_PUBLIC_SITE_URL` | Public | 독립 도메인 정본 URL (끝 슬래시 제외; 비우면 `https://goldmir-95.github.io`) |

### B. 선택 (기본값 있음)

- `NEXA_MISSIONS_SHEET_TAB` (기본 `missions`) · `NEXA_MISSIONS_SHEET_RANGE` (기본 `missions!A1:M`)
- `NEXA_ANANTA_SHEET_ID` · `NEXA_ANANTA_SHEET_TAB` (기본 `ananta_missions`) · `NEXA_ANANTA_SHEET_RANGE` (기본 `ananta_missions!A1:R`)
- `NEXA_SHEET_CACHE_TTL_SECONDS` (기본 `300`) · `NEXA_SHEET_FETCH_TIMEOUT_MS` (기본 `5000`)
- `SUPABASE_JWT_SECRET` (HS256 검증용) · `SUPABASE_AUTH_JWKS_URL` (RS256/ES256, 비우면 URL 기준 자동 조합)
- `NEXA_OVERLAY_WEBHOOK_SECRET` (오버레이 웹훅 HMAC 비밀)

### C. 2단계 잠금 플래그 (1단계 오픈 시 **미설정 유지**)

- `ugc_enabled_games` (별칭 `UGC_ENABLED_GAMES`) — 미설정 시 `[]` (전부 잠김, `src/lib/feature-flags.ts`)
- `NEXT_PUBLIC_NEXA_LFG_ENABLED` — `1`이 아니면 비활성 (`src/app/lfg/page.tsx`)

### D. 누락·오타 위험 함정 체크리스트 (전수 교차 발견)
1. **`SUPABASE_URL` → `NEXT_PUBLIC_SUPABASE_URL`**: 브리프/문서 약칭 그대로 쓰면 `service.ts`·`supabase-auth.ts`에서 못 읽음.
2. **`SUPABASE_ANON_KEY` → `NEXT_PUBLIC_SUPABASE_ANON_KEY`**: 동일.
3. **`SUPABASE_SERVICE_ROLE_KEY`**: `NEXT_PUBLIC_` 접두 시 브라우저 번들 유출 사고 — 반드시 서버 전용.
4. **`GOOGLE_APPLICATION_CREDENTIALS`**: 로컬 JSON 파일 경로 방식은 Vercel 서버리스에 부적합 → `GOOGLE_SERVICE_ACCOUNT_EMAIL` + `GOOGLE_PRIVATE_KEY` 조합 사용.
5. **`.env.example` / `env.ts` 미등재 키 5종** (실제 코드·프리플라이트에서 참조):
   - `USE_DEV_SAMPLE_DATA`, `ANALYTICS_IS_TEST` (`scripts/prelaunch_preflight_final.py`) — Vercel에 명시적으로 `false` 입력 권장.
   - `ugc_enabled_games` (`src/lib/feature-flags.ts`) — 1단계는 미설정(또는 빈 문자열) 유지.
   - `NEXT_PUBLIC_NEXA_LFG_ENABLED` (`src/app/lfg/page.tsx`) — 1단계는 미설정 유지.
   - `NEXA_DATA_DIR` (`src/lib/unified-search.ts`) — 기본값 자동 탐색, 특수 배치 시에만 지정.

---

## 3. `prelaunch_preflight_final.py --json` 현재 실측 소견 (`eac6b19`)

| 게이트 ID | 상태 | 실측 요약 |
|---|---|---|
| `supabase_migration` | `not_present` | `001, 003, 004, 005, 006, 007` 존재 (`002` 파일 없음 — 의도된 결번 여부 확인 후 실행) |
| `vercel_env` | `not_present` | `USE_DEV_SAMPLE_DATA=unset`, `ANALYTICS_IS_TEST=unset` (현재 VM 기준) |
| `stale_hubs` | `warn` | `lol=fresh(2일)`, `tft=fresh(2일)`, **`silver-palace=due_soon(13일, D-1)`** → 피클 `189-A` 해소 대상 |
| `seo_schema_rich` | `pass` (신선 빌드 기준) | 이전 stale `dist/` 실행 시 `fail(129/70)` 표시됐으나, `python3 scripts/build.py --clean` 후 `audit_seo_schema_rich.py --json` 재실측 결과 **`status: "pass", errors: 0, warnings: 0, infos: 2, min_html_pages: 162`** 확인 |
| `gacha_math` | `warn` | `PASS_WITH_UNVERIFIED` (`PASS 28 · UNVERIFIED 2 · FAIL 0 · 6종`) |
| `overlay_bundle` | `fail` | 3종 전부 50KB 미만이나 바이트 불일치 (`tft 33,889 vs 36,007`, `lol 33,318 vs 37,680`, `silver-palace 31,380 vs 31,536`) → `python3 scripts/build_overlay_bundle.py` 재생성 필요 |

---

## 4. 운영자 로컬 / Vercel Preview 1회 실행 검증 명령

```bash
cd nextjs-app
npm ci && npx tsc --noEmit && npm run build
npm run start &
NEXT_PID=$!
sleep 3

curl -sS -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1:3000/api/health
curl -sS -o /dev/null -w "unified=%{http_code}\n" "http://127.0.0.1:3000/api/search/unified?q=ㅇㅅ"
curl -sS -o /dev/null -w "events_pii=%{http_code}\n" -X POST -H "Content-Type: application/json" \
  -d '{"query":"test@example.com","results":0}' http://127.0.0.1:3000/api/events/search
curl -sS -o /dev/null -w "sitemap=%{http_code}\n" http://127.0.0.1:3000/sitemap.xml
curl -sS -o /dev/null -w "robots=%{http_code}\n" http://127.0.0.1:3000/robots.txt

kill "$NEXT_PID"
```
- Vercel 프로젝트 설정 시 **Root Directory = `nextjs-app`** 지정 필수.
