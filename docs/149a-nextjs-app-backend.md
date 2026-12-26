# 149-A — 단일 `nextjs-app/` 백엔드 코어 · API · SEO 라우트 · 001 SQL 통합

- **작업**: NEXA `149-A` (피클 담당 · Issue #32) — Phase 3 149차 「단일 nextjs-app/ 백엔드·설정·API·SEO 라우트 통합 구축」
- **저장소**: `GoldMir-95/goldmir-95.github.io`
- **기준 브랜치 / 커밋**: `source` `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (12-26 `[all-20261226b]` 통합 배포본)
- **작업 브랜치**: `feat/149a-nextjs-app-backend-core` (Draft PR · **병합·운영 배포 없음**)
- **참조 원본(수정 금지)**: `packages/nexa-next-migration/`(PR #261 · 141-A) · `prototypes/` · `site/static/js/search.js` · `scripts/search_pii_guard.py` · `supabase/schema.sql`

> ⚠ 이 변경은 Draft PR 까지만 수행한다. `source`/`main` 병합·운영 배포·`dist/**` 커밋·CHANGELOG/HANDOFF 수정은 없다.
> 뮤즈(`149-B`) 독점 영역(`nextjs-app/src/components/**`, `nextjs-app/src/app/**/page.tsx`, `layout.tsx`, `globals.css`)은 **생성·수정하지 않았다**.

---

## 1. 신규 파일 (18개 · 기존 파일 수정 1개: `tests/113a` 스냅샷 1줄)

| 경로 | 역할 |
| --- | --- |
| `nextjs-app/package.json` | 단일 앱 의존성·스크립트 (`dev`·`build`·`start`·`typecheck`) · Node `>=20.9.0` |
| `nextjs-app/package-lock.json` | `npm ci` 재현용 잠금 파일 (149-C `npm ci` 필수) |
| `nextjs-app/tsconfig.json` | strict · `noEmit` · `@/*` → `./src/*` · Next 플러그인 (`jsx: react-jsx` — Next 가 정규화한 값) |
| `nextjs-app/next.config.ts` | 보안 헤더 · `poweredByHeader: false` · `/api/*` `no-store` · `serverExternalPackages: ["google-auth-library"]` |
| `nextjs-app/.env.example` | 환경변수 **이름·발급 위치만** (값 전부 빈 문자열 · 비밀값 0건) |
| `nextjs-app/.gitignore` | `node_modules/`·`.next/`·`*.tsbuildinfo`·`next-env.d.ts`·`.env*` |
| `nextjs-app/src/lib/env.ts` | 환경변수 이름 단일 목록(18개 — 149-A 15개 + 153-A 통합 3개) · 공개/서버전용 분리 · 런타임 가드 · `resolveSiteUrl()` |
| `nextjs-app/src/lib/types.ts` | 시트 행 · 캐시 결과 · 운영 로그 · 검색 · 분석 · API 응답 타입 |
| `nextjs-app/src/lib/sheets.ts` | 시트 어댑터 코어: 열 계약 · 파서 · published 필터 · 중복 slug 차단 · 300초 캐시 + Stale 폴백 · 구조화 로그 · health 상태 |
| `nextjs-app/src/lib/search.ts` | 한글 초성 3단계 검색 · 토큰 랭킹 · PII 12패턴 가드 · `sanitizeQuery` · `searchEvents` |
| `nextjs-app/src/lib/analytics.ts` | Supabase 환경변수 가드 · service_role 클라이언트(지연 import) · `search_events`/`page_views` INSERT · 타임아웃 안전 폴백 |
| `nextjs-app/src/app/api/events/search/route.ts` | `POST /api/events/search` 검색 이벤트 수집 (Node 런타임 · `force-dynamic`) |
| `nextjs-app/src/app/api/health/route.ts` | `GET /api/health` 시트 캐시 상태 · 환경변수 누락 **이름만** (값 미노출) |
| `nextjs-app/src/app/sitemap.ts` | `sitemap.xml` — `status === "published"` 만 (draft 제외) · `revalidate = 300` |
| `nextjs-app/src/app/robots.ts` | `robots.txt` — `allow: /` · `disallow: /api/` · sitemap 절대 URL |
| `nextjs-app/supabase/migrations/001_init_production.sql` | `search_events` · `page_views` + 기본 거부 RLS + `service_role` 전용 write + PII CHECK/트리거 + `page_events` 호환 뷰 |
| `docs/149a-nextjs-app-backend.md` | 이 문서 |
| `tests/149a/test_149a_nextjs_backend.py` | 회귀 테스트 (정적 계약 + Python 교차검증 + TS 추출 정규식 퍼징) |
| `tests/113a/test_113a_migration_map.py` | (수정 1줄) repo `*.sql` 개수 가드 3→4 — 149-A 마이그레이션 1개 추가 반영 |

기존 `site/**`·`data/**`·`scripts/**`·`supabase/**`·`packages/**`·`prototypes/**`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**` 무수정.

---

## 2. 시트 어댑터 계약 (`src/lib/sheets.ts`)

141-A `packages/nexa-next-migration/src/sheets/*` 를 단일 모듈로 통합했다. 상수·규칙은 Python 검증기와 기계 대조한다(`tests/149a`).

- **열 계약**
  - 공통 `BASE_SHEET_COLUMNS` 10열: `status · slug · title · aliases · next_action · location_or_requirement · steps · game_version · verified_at · source_url`
  - `missions`(실버 팰리스) = 10열 + `category · tip · likes` = 13열 (`scripts/validate_missions_sheet.py` 와 동일)
  - `ananta_missions`(ANANTA) = 10열 + `category · region · district · chapter · open_world_elements · official_source_url · tip · likes` = 18열 (`data/schemas/ananta-missions.schema.json` `x-nexa-columns.sheet_order` 와 동일)
  - 목록 구분자: `aliases |`, `steps \n`, `open_world_elements |` (115-A 셀 직렬화 이스케이프 `\`·`\n`·구분자)
  - 필수 열: 공통 8열 + `category`(+ ANANTA `region`). `aliases`·`source_url` 은 옵션.
- **published 필터** — 외부 노출은 `status === "published"` 행만. `draft` 는 조용히 제외(집계만 `draft_excluded`).
- **중복 slug 차단** — 시트 전체(초안 포함)에서 같은 `slug` 가 2행 이상이면 **그 slug 행 전부** 제외(`duplicate_slugs` 에 시트 행 번호 기록).
- **구조 오류 fail-closed** — 빈 응답·헤더 중복·빈 헤더·필수 헤더 누락·행 길이 > 헤더 열 수 → `blocked: true`, 공개 목록 비움.
- **검증** — slug 정규식 `^[a-z0-9]+(?:-[a-z0-9]+)*$` · `verified_at` 실제 날짜(YYYY-MM-DD) · `source_url` http(s) · steps 비어 있지 않은 문자열 배열 · aliases 중복 금지 · ANANTA `region`/`district`/`open_world_elements` 어휘 · `official_source_url` 공식 호스트(`www.anantagame.com` · `store.steampowered.com` · `prtimes.jp` · `*.anantagame.com`) · ANANTA published 는 `official_source_url` 필수.
- **5분 ISR + Stale 폴백** — `ISR_REVALIDATE_SECONDS = 300` · `TTL_SECONDS = 300` · 타임아웃 기본 `5000ms`.
  - `age < 300` → 캐시 히트(업스트림 호출 0).
  - `age >= 300` → 업스트림 시도. 성공 → 새 스냅샷(`source: "fresh"`), 실패(타임아웃·5xx·형식 오류) → **직전 정상 스냅샷 유지**(`source: "stale"`, `stale: true`, `warning: "stale_cache_fallback"`), `fetched_at` 유지(다음 조회에서 재시도).
  - 콜드 스타트 실패 → 예외를 던지지 않고 `value: null`, `source: "empty"`, `warning: "cold_start_upstream_failure"` (페이지 크래시 방지).
  - 동시 만료 요청은 in-flight 프로미스 1개를 공유한다.
- **구조화 운영 로그 (127-A `127a-ops-log-v1`)** — `console.info(JSON.stringify(record))` 1줄. 필드: `ts · tab · event · cache_age_s · upstream_status · fallback_used · error_code · rows_served`. 원문 검색어·자유 텍스트 없음.
  - 이벤트 4종: `cache_hit_fresh` · `upstream_refresh_ok` · `stale_cache_fallback` · `cold_start_upstream_failure`
  - 오류 코드: `upstream_timeout` · `upstream_5xx` · `upstream_invalid_payload` · `upstream_error`
- **환경변수 없음** — 시트 ID 없으면 외부 호출 0 · `source: "empty"`, `error: "<tab>: not_connected_mock_contract_only"`, `upstream_calls: 0` (throw 없음).
- **캐시 전역 레지스트리** — `globalThis.__nexa149aSheetCaches` 로 Next dev HMR·라우트 재평가에도 캐시 유지. `resetSheetCaches()` 로 초기화.
- **ANANTA 경로 헬퍼** — `anantaMissionUrl(slug, lang)` (ko/en/zh-Hant) · `anantaMissionStaticParams(rows)` (published 만) · `anantaMissionStaticParams` 는 `/ananta/missions/[slug]` 라우트가 생길 때 사용.

---

## 3. 검색 코어 (`src/lib/search.ts`)

### 3.1 한글 초성 3단계 검색

질의가 초성(ㄱ~ㅎ = U+3131~U+314E)만일 때 — 앞 단계가 이기면 뒤 단계는 보지 않는다(104-A 규칙, `site/static/js/search.js` 와 동일).

| 단계 | match | 조건 | 점수 |
| --- | --- | --- | --- |
| 1단계 | `chosung_exact` | 제목 전체 초성이 질의와 정확히 같음 (예: `ㅅㅂㅍㄹㅅ` = 실버 팰리스) | 42 |
| 2단계 | `chosung_prefix` | 제목 초성이 질의로 시작(접두) (예: `ㅅㅂ` → 실버 팰리스…) | 34 |
| 3단계 | `chosung_word` | 제목·별칭의 **단어 하나**의 초성이 질의와 같음 (예: `ㄹㅁㅂ` ⊂ "가나다 라마바") | 16 |

- 제목+별칭을 이어 붙인 초성의 부분 일치는 인정하지 않는다(104-A — 오염 방지).
- 초성이 아닌 질의는 일반 토큰 랭킹: `exact 10` · `combo_item 8` · `combo_game 7` · `title 6` · `alias 4` · `partial 3` · `desc 2` (+ 제목 길이·정확 토큰 보너스, 오타 보정 Levenshtein: 2자 이하 0 · 3~5자 1 · 6자 이상 2).
- 정규화: 소문자 · NFKC(호환 자모 → 초성 복원) · 구두점 → 공백 · 공백 1칸.

### 3.2 PII 35+ 변형 차단 (`sanitizeQuery`)

순서: **제어문자 → 공백 정리 → 빈 값 폐기 → NFKC 검사(80자 절단 전) → 80자 절단 → 끝 공백 trim**. 대소문자·구두점은 바꾸지 않는다(116-A).

패턴 12종 (`PII_PATTERNS` · `kind`):

| kind | 범주 | 잡는 예 |
| --- | --- | --- |
| `email` | 이메일 | `user@example.com`, `a.b+c@sub.domain.co.kr` |
| `email_loose` | 공백 낀 이메일 | `user @ example . com` |
| `url_scheme` | http(s):// · www. | `https://a.b`, `WWW.NAVER.COM` |
| `url_any_scheme` | ftp · javascript · data | `javascript:alert(1)`, `data:text/html,hi` |
| `url_protocol_relative` | `//host.tld` | `//evil.example.com` |
| `url_domain_path` | 도메인/경로 | `bit.ly/abc123`, `naver.com/a` |
| `phone` | 국제·일반 | `+82 10-1234-5678`, `+1 (415) 555-2671` |
| `phone_kr` | 국내 지역·휴대 | `010-1234-5678`, `02.123.4567`, `01012345678` |
| `phone_kr_rep` | 국내 대표번호 | `1588-1234` |
| `rrn` | 주민등록번호 | `900101-1234567`, `900101 1234567` |
| `card` | 카드번호 | `4111-1111-1111-1111` |
| `long_id` | 긴 숫자열(13~19자리) | `1234567890123` |

- **전각 숫자·문자**(`０１０-１２３４-５６７８`, `user＠example.com`)는 NFKC 검사 사본에서 펴서 잡는다.
- **날짜 예외**: `2026-12-25` 같은 날짜는 **전화 검사에서만** 잠시 지운다(116-A 오탐 방지). `op.gg`·`lol 16.24`·`원신 7.3`·`ㅅㅂㅍㄹㅅ` 같은 게임 검색어는 통과.
- PII·빈 값이면 `null` 을 돌려 "저장하지 않음"을 뜻한다. 80자 초과는 **절단(truncate)** — PII 검사는 절단 **전** 전체 문자열에서 한다(80자 밖으로 잘려 나갈 이메일 조각이 검사를 빠져나가지 못한다).

### 3.3 `searchEvents(index, rawQuery, options)`

- 반환: `query` · `query_norm`(PII/빈 값이면 null) · `pii_blocked` · `zero_result_query`(결과 0건이고 안전한 검색어일 때만 값, 아니면 **항상 null**) · `results[]` · `total`.
- `buildSearchIndex(rows, kind)` 는 `status !== "published"` 를 절대 넣지 않는다. 실버 팰리스 `href="/silver-palace/missions/{slug}"`, ANANTA `href="/ananta/missions/{slug}"`.

---

## 4. API 계약

### 4.1 `POST /api/events/search` — 검색 이벤트 수집

`export const dynamic = "force-dynamic"` · `runtime = "nodejs"` · 응답 `Cache-Control: no-store`.

**요청 (JSON · 최대 4096바이트)**

```json
{
  "query": "실버 팰리스",
  "results": 0,
  "session_id": "11111111-1111-4111-8111-111111111111",
  "lang": "ko",
  "is_test": false
}
```

| 필드 | 형식 | 비고 |
| --- | --- | --- |
| `query` | string **필수** | 원문 검색어. 80자 절단·PII 검사 전에만 쓰고 저장하지 않는다 |
| `results` | int ≥ -1 (기본 -1) | 0 = 결과 0건 · -1 = 목록 없음(unknown). 별칭 `result_count` 허용 |
| `session_id` | UUID | 익명 세션. 별칭 `browser_id` 허용. 없거나 형식이 틀리면 저장만 생략(`storage: "skipped"`) |
| `lang` | `ko` \| `en` \| `zh-Hant` | 그 외 값은 `ko` |
| `is_test` | boolean | true 는 집계 제외 플래그 |

**응답 202 (성공 · 저장 실패·미설정도 202 안전 폴백)**

```json
{
  "ok": true,
  "query_norm": "실버 팰리스",
  "pii_blocked": false,
  "results": 0,
  "zero_result_query": "실버 팰리스",
  "stored": false,
  "storage": "not_configured"
}
```

- `zero_result_query` — 결과 0건이고 PII 가 아닐 때만 `query_norm`, 그 외 `null`. **PII 페이로드(`results: 0` 포함)는 항상 `zero_result_query === null`**, `pii_blocked: true`, `query_norm: null`, `storage: "skipped"`.
- `storage` — `"supabase"`(저장됨·`stored: true`) · `"not_configured"`(SUPABASE 환경변수 없음) · `"skipped"`(PII·빈 검색어·세션 없음) · `"error"`(503·타임아웃·네트워크 오류 — 1.5초 상한 · `stored: false`).
- **이 라우트는 Supabase 장애에도 5xx 를 돌려주지 않는다** — 검색 UI 무중단(149-C 복원력 게이트).

**오류 응답**

| 상태 | `error` | 조건 |
| --- | --- | --- |
| 400 | `invalid_json` · `invalid_body` · `missing_query` · `invalid_results` · `unreadable_body` | 본문 형식 오류 |
| 405 | `method_not_allowed` (헤더 `Allow: POST`) | GET · PUT · DELETE |
| 413 | `payload_too_large` | 본문 4096바이트 초과 |
| 500 | `internal_error` | 예상 밖 예외(내부 메시지 미노출) |

### 4.2 `GET /api/health` — 시트 캐시 상태 · 환경변수 누락 여부

`force-dynamic` · `runtime = "nodejs"` · `Cache-Control: no-store` · **업스트림 호출 없음**.

- 반환 필드: `ok: true` · `status` (`"ok"` \| `"degraded"` — 환경변수가 하나라도 비면 degraded) · `mode` (`"production_ready"` \| `"fallback_safe"`) · `version: "149-a"` · `time` · `env: { present: [이름], missing: [이름] }` · `sheets.missions` / `sheets.ananta_missions` (`configured` · `credentials_present` · `status` · `missing[]` · `cache{ initialized, source, fetched_at, cache_age_s, rows_published, upstream_calls, last_event, last_error_code, stale_fallback_used }`) · `supabase{ configured, missing[] }` · `analytics{ storage_ready, search_events_table: "search_events", page_views_table: "page_views" }` · `site{ url_configured, origin }`.
- **비밀값 값은 절대 반환하지 않는다** — 환경변수는 이름·설정 여부만. 시트 자격증명 값·service_role 키·URL 값은 응답 어디에도 없다.
- 환경변수가 하나도 없어도 **200** JSON 을 돌려준다(실측: `status: "degraded"`, `mode: "fallback_safe"`).

---

## 5. SEO 라우트

### `app/sitemap.ts` (`sitemap.xml`)
- `export const revalidate = 300` (Next 는 리터럴만 인식 · 5분 ISR) · `ISR_REVALIDATE_SECONDS = 300` 과 같은 값.
- 핵심 정적 라우트 `/` · `/tft` · `/lol` + 실버 팰리스 임무 페이지 `/silver-palace/missions/{slug}`.
- **`status === "published"` 행만 포함** — `getPublishedMissions()` 스냅샷은 이미 published 만 담고, 루프에서 `row.status !== "published"` 를 한 번 더 방어 필터한다. `lastmod` = `verified_at`.
- 시트 미설정·실패 시 핵심 라우트 3개만 담아 안전하게 반환(빈 sitemap 아님).
- ANANTA `/ananta/missions/[slug]` 페이지 라우트는 149-B 핵심 라우트 5종에 없어 sitemap 에 넣지 않는다(라우트가 생기면 `getPublishedAnantaMissions` 로 같은 방식으로 추가).

### `app/robots.ts` (`robots.txt`)
- `User-Agent: *` · `Allow: /` · **`Disallow: /api/`** · `Sitemap: {origin}/sitemap.xml` · `Host: {origin}`.
- `{origin}` = `NEXT_PUBLIC_SITE_URL`(끝 슬래시 제거) 또는 기본값 `https://goldmir-95.github.io`.

---

## 6. Supabase `001_init_production.sql`

`nextjs-app/supabase/migrations/001_init_production.sql` — **제안 DDL · 실제 Supabase 프로젝트 미적용(정적 검증만)** · 멱등(`if not exists` / `drop ... if exists`).

- **`public.search_events`** — `id · created_at · session_id(uuid) · query_norm(1~80자) · results(≥ -1) · lang(ko|en|zh-Hant) · is_test`. CHECK 제약: 이메일·URL·전화·주민번호/카드/긴 숫자열 금지 + 80자·trim. PII BEFORE 트리거 `search_events_guard_pii_trg` → `public.search_events_guard_pii()` (① 공백 정규화 → ② 빈 값 거부 → ③ PII 검사(절단 전) → ④ 80자 절단). 인덱스 5종(0건 부분 인덱스 · 재검색 lookup 포함).
- **`public.page_views`** — 익명 페이지 조회 로그. `id · created_at · browser_id(uuid) · path(정규화 경로) · referrer_host · utm_source · utm_medium · utm_campaign · lang · is_test`. 122-A `page_events` 와 같은 CHECK·규칙. 인덱스 3종. **append-only**.
- **기본 거부 RLS (default deny)** — 두 테이블 모두 `enable row level security` · `revoke all ... from public, anon, authenticated`(테이블·시퀀스) · RESTRICTIVE 정책 `search_events_deny_public` / `page_views_deny_public` (`for all to anon, authenticated using (false) with check (false)`).
- **`service_role` 전용 write** — `search_events`: `select, insert, update, delete` grant(+ 시퀀스 `usage, select`). `page_views`: `select, insert` 만 grant, `revoke update, delete, truncate ... from service_role` (append-only).
- **호환 뷰 `public.page_events`** — `create or replace view ... with (security_invoker = true) as select ... from public.page_views`. 122-A 5종 리포트(`supabase/analytics_reports_5.sql`)가 읽는 이름을 유지. `service_role` 에만 select grant. ⚠ 122-A `schema.sql` 의 **테이블** `page_events` 가 이미 있는 DB 라면 이름 충돌 → rename 후 적용하거나 이 뷰 블록을 건너뛴다(파일 주석에 명시).
- **크로스체크** — `tests/149a` 가 pglast 로 SQL 구문 파싱 + 제약 이름·정책·grant 를 `supabase/schema.sql` 과 대조한다.

---

## 7. 환경변수와 미설정 폴백

값은 Vercel Environment Variables 또는 로컬 `.env.local` 에만 둔다. `.env.example` 은 이름·발급 위치만(값 전부 빈 문자열).

| 환경변수 | 필수 | 발급 위치 | 없을 때 동작 |
| --- | --- | --- | --- |
| `GOOGLE_SERVICE_ACCOUNT_EMAIL` | 시트 사용 시 | Google Cloud Console → Service Accounts → 키(JSON) | 시트 `not_connected_mock_contract_only` · 업스트림 호출 0 |
| `GOOGLE_PRIVATE_KEY` | 시트 사용 시 | 위와 같음 (`\n` 문자열 줄바꿈 복원) | 위와 같음 |
| `GOOGLE_APPLICATION_CREDENTIALS` | 선택 | 서비스 계정 키 JSON 파일 경로 | 위 이메일·개인키 대신 단독 사용 가능 |
| `NEXA_MISSIONS_SHEET_ID` | 실버 팰리스 시트 | Google Sheets 주소의 `/spreadsheets/d/<ID>/` | missions 캐시 빈 결과(throw 없음) |
| `NEXA_MISSIONS_SHEET_TAB` | 선택(기본 `missions`) | — | 기본값 사용 |
| `NEXA_MISSIONS_SHEET_RANGE` | 선택(기본 `missions!A1:M`) | — | 기본값 사용 |
| `NEXA_ANANTA_SHEET_ID` | ANANTA 시트 | 위와 같은 방법 | ananta 캐시 빈 결과 |
| `NEXA_ANANTA_SHEET_TAB` | 선택(기본 `ananta_missions`) | — | 기본값 사용 |
| `NEXA_ANANTA_SHEET_RANGE` | 선택(기본 `ananta_missions!A1:R`) | — | 기본값 사용 |
| `NEXA_SHEET_CACHE_TTL_SECONDS` | 선택(기본 300) | — | 300초 |
| `NEXA_SHEET_FETCH_TIMEOUT_MS` | 선택(기본 5000) | — | 5000ms |
| `NEXT_PUBLIC_SUPABASE_URL` | 분석 저장 시 | Supabase Dashboard → Project Settings → API | 수집 `storage: "not_configured"` (202 · throw 없음) |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 선택(공개 값) | 위와 같음 | — (앱은 anon 키로 Supabase 를 호출하지 않는다) |
| `SUPABASE_SERVICE_ROLE_KEY` | 분석 저장 시(서버 전용) | 위와 같음 — **`NEXT_PUBLIC_` 접두 금지(가드)** | 수집 `storage: "not_configured"` |
| `SUPABASE_JWT_SECRET` | 151-A Auth JWT 검증 시(서버 전용) | Supabase Dashboard → Project Settings → API → JWT Settings → JWT Secret | 401 `auth_unconfigured` (fail closed) |
| `SUPABASE_AUTH_JWKS_URL` | RS256/ES256 JWKS 검증 선택(서버 전용) | 비우면 `NEXT_PUBLIC_SUPABASE_URL` + `/auth/v1/.well-known/jwks.json` | JWKS 미설정 → RS/ES 토큰 401 |
| `NEXA_OVERLAY_WEBHOOK_SECRET` | 152-A 오버레이 웹훅 서명(서버 전용) | 운영 비밀 관리에서 만든 난수 값 | 503 `webhook_not_configured` (fail closed) |
| `NEXT_PUBLIC_SITE_URL` | 선택(공개 값) | 도메인 → Cloudflare DNS → Vercel Domains | sitemap·robots 기본 오리진 `https://goldmir-95.github.io` |

**폴백 요약** — 환경변수가 하나도 없어도 `next build` · `next start` 가 성공한다(실측 아래 §8). `/api/health` 200 `degraded/fallback_safe`, `/api/events/search` 202 `storage: "not_configured"`, `/sitemap.xml` 핵심 3 라우트, `/robots.txt` 정상.

---

## 8. 검증 결과 (2026-12-26 · 이 작업 트리 기준)

> 이 작업 환경에는 기본 Node 가 없어 Node v22.14.0 리눅스 바이너리를 작업 공간 도구 경로(`tools/node`, 커밋 대상 아님)에 내려받아 아래 TS·Next 검증을 수행했다. `tsc --noEmit` 은 스텁이 아니라 **실제 TypeScript + Next 타입**으로 돌렸다.

| 검증 | 명령 | 결과 |
| --- | --- | --- |
| 사이트 빌드 | `python3 scripts/build.py --clean` | ✅ rc 0 (dist 변경분은 커밋하지 않고 HEAD 로 원복) |
| 빌드 검사 | `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0 |
| JS 테스트 | `python3 tests/run_js_tests.py` | ✅ rc 0 · 모든 스크립트 동작 확인 |
| 149-A 회귀 테스트 | `python3 -m pytest tests/149a/ -v` | ✅ **64 passed** (0.14s) · `unittest discover -s tests/149a` 도 64 OK (§9) |
| 113-A 스냅샷 | `python3 tests/113a/test_113a_migration_map.py` | ✅ `*.sql` 4개 가드 PASS · 남은 FAIL 1건은 기준 커밋에서도 재현되는 기존 localStorage 스냅샷 지연(79 vs 85 · 147-A 몫, 무수정) |
| 타입 검사 | `npx tsc --noEmit -p tsconfig.json` (typescript 5.9.3) | ✅ rc 0 · 오류 0 |
| 프로덕션 빌드 | `npm run build` (next 16.5.3 · Turbopack) | ✅ Compiled successfully · TypeScript OK · 라우트 `/api/events/search`(ƒ) · `/api/health`(ƒ) · `/robots.txt`(○) · `/sitemap.xml`(○ 5m) · `/_not-found`(○) |
| 런타임 하네스 | `tsc` 로 `src/lib/*.ts` → JS 컴파일 후 Node 22 로 실행 | ✅ **105 checks · pass 105 · fail 0** (PII 47변형·안전 질의 16·초성 3단계 42/34/16·시트 파싱·Stale 로그·timeout·환경변수 미설정 폴백·분석 not_configured) |
| 실서버 프로브 | `next start` 후 curl | ✅ `/api/health` 200(값 미노출·이름만) · `/robots.txt` `Disallow: /api/` · `/sitemap.xml` 3 URL(env 미설정 폴백) |

**실서버 `POST /api/events/search` 실측 (§6 요청 형식 그대로)**

| 시나리오 | 상태 | 응답 요지 |
| --- | --- | --- |
| `{"query":"원신 쿠폰","results":0,"session_id":<uuid>}` (env 미설정) | 202 | `query_norm:"원신 쿠폰"` · `zero_result_query:"원신 쿠폰"` · `stored:false` · `storage:"not_configured"` |
| `{"query":"  실버   팰리스 ","results":12,...}` | 202 | `query_norm:"실버 팰리스"` · `zero_result_query:null` |
| `{"query":"user@example.com","results":0}` | 202 | `pii_blocked:true` · `query_norm:null` · **`zero_result_query:null`** · `storage:"skipped"` |
| `{"query":"010-1234-5678","results":0}` | 202 | `pii_blocked:true` · **`zero_result_query:null`** |
| 깨진 JSON | 400 | `invalid_json` |
| GET | 405 | `method_not_allowed` · `Allow: POST` |
| `query` 누락 | 400 | `missing_query` |
| 5000자 본문 | 413 | `payload_too_large` |
| Supabase URL 을 죽은 포트(`http://127.0.0.1:9`)로 두고 INSERT 시도 | 202 (26ms) | `stored:false` · `storage:"error"` (5xx 없음) · PII 페이로드는 4ms `skipped` |
| 100건 동시 POST (xargs -P 25 · Supabase 오류 상태) | 202 × 100 | 전부 `ok:true` 응답 |

---

## 9. `tests/149a/test_149a_nextjs_backend.py`

Node 없이(CI 와 같은 Python 3.12) 항상 통과하는 정적 계약 테스트 + 실제 TS 소스에서 추출한 값의 교차검증 — **64 tests passed** (8 클래스 · `pytest tests/149a/` · `unittest discover -s tests/149a` 둘 다 OK).

1. **소유권·구조** — 필수 13파일 존재 · 뮤즈 독점 파일(`components/**`, `page.tsx`, `layout.tsx`, `globals.css`) 부재 · 평문 비밀값 패턴 0건.
2. **package.json/tsconfig/next.config.ts** — 의존성·스크립트·strict·`@/*` 경로·`poweredByHeader:false`·보안 헤더·env 미사용.
3. **.env.example** — 값 전부 빈 문자열 · 비밀 패턴 0건 · `env.ts` ENV_NAMES 와 정확히 일치 · TS 가 `process.env.X` 로 읽는 이름 전부 포함 · 비밀 이름에 `NEXT_PUBLIC_` 없음 · 발급 위치 주석 존재.
4. **시트 계약 교차검증** — `BASE_SHEET_COLUMNS` = `validate_missions_sheet.SHEET_COLUMNS` · `MISSIONS_COLUMNS` = `ALL_COLUMNS` · `ANANTA_SHEET_COLUMNS` = schema `sheet_order` · 구분자·필수열·어휘(region/district/open_world/official hosts) = `locations.json`·`game_meta.json` · TTL/ISR 300 · published 필터·중복 slug 차단·fail closed·`not_connected_mock_contract_only`·운영 로그 8필드·이벤트 4종.
5. **검색** — CHO 19자 · 초성 3단계 점수 42/34/16·match 이름 · `PII_PATTERNS` 정규식 원문을 Python `re` 로 옮겨 **PII 변형 47+건 차단 · 안전 질의 20건 통과 · 80자 절단 · NFKC 전각 차단** 실측.
6. **API 라우트** — POST/GET 메서드 · `force-dynamic`·`nodejs` · 4096바이트·405·`zero_result_query`·`pii_blocked`·`storage` 분기 · health 가 이름만 반환(값 미노출)·`Cache-Control: no-store`.
7. **SEO** — sitemap `revalidate = 300`·published 방어 필터·getPublishedMissions 사용 · robots `disallow: "/api/"`.
8. **SQL** — pglast 구문 파싱(가능 시) · `search_events`·`page_views` 테이블 · RLS enable · RESTRICTIVE deny ×2 · revoke anon/authenticated · service_role grant · page_views append-only · PII 트리거·CHECK · 호환 뷰 · `to anon` grant 0건 · `disable row level security` 0건 — 모두 `supabase/schema.sql` 과 대조.
9. **문서·113-A 가드** — 이 문서 필수 토큰 · `tests/113a` `*.sql` 가드가 149-A 파일을 포함.

---

## 10. 149-B / 149-C 인계

- **149-B (뮤즈)** — `nextjs-app/src/components/**` · `app/layout.tsx` · `app/page.tsx` · `app/silver-palace/missions/[slug]/page.tsx` · `app/tft/page.tsx` · `app/lol/page.tsx` · `app/not-found.tsx` · `globals.css` 를 추가한다. 이 앱의 기존 백엔드는:
  - `@/lib/sheets` → `getPublishedMissions()` · `getPublishedAnantaMissions()` · `ISR_REVALIDATE_SECONDS` · `anantaMissionUrl` · `anantaMissionStaticParams` · `getSheetHealthStates`
  - `@/lib/search` → `buildSearchIndex` · `searchEvents` · `sanitizeQuery` · `initials` · `normalize`
  - `@/lib/analytics` → `recordSearchEvent` · `recordPageView` · `supabaseConfigStatus`
  - `@/lib/env` → `resolveSiteUrl`, `ENV_NAMES`, `ALL_ENV_NAMES`
  - 페이지 라우트 세그먼트 설정은 리터럴 export(`export const revalidate = 300;`) 필수(Next 16) — 상수를 import 해 export 하면 `next build` 가 "Invalid segment configuration export" 로 실패한다.
- **149-C (Antigravity)** — `npm ci && npm run build && npm run start` 가 기준이다. 이 브랜치 단독으로도 `next build`·`next start` 가 env 없이 통과하며 `/api/health`·`/api/events/search`·`/robots.txt`·`/sitemap.xml` 실측이 가능하다(draft 미션 상세 404 는 149-B 머지 뒤). `zero_result_query === null` PII 검증은 §4.1 응답을 보면 된다.

---

## 11. 한계 · 미검증

- Supabase 프로젝트에 `001_init_production.sql` **미적용**(Draft 단계 · 정적 파싱·정책 대조만). 실제 Postgres 실행 결과는 미검증.
- Google Sheets·Supabase 실계정 연동 **미검증** — 자격증명이 없어 `not_connected_mock_contract_only` · `not_configured` 폴백 경로만 실측했다. 실연결 시트 파싱·인증 토큰 발급은 150-A 실연결 단계에서 확인한다.
- CI(`Build and test`)는 이 저장소의 정적 사이트 빌드만 실행하므로 `next build`·`tsc` 는 이 작업 환경에서 로컬 실측으로만 확인했다.
- ANANTA `/ananta/missions/[slug]` 페이지 라우트·sitemap 포함은 149-B/후속 범위.
