# 141-A — Next.js · Supabase · Google Sheets 실서비스 이관 1단계 런북

> 141-A · 2026-12-26 KST · Pickle · Issue #32
> 기준 `source` `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` → 작업 브랜치 `feat/141a-nextjs-migration-pack` (**Draft PR · 병합·운영 배포 없음**)
> 산출물(전부 신규 · 기존 파일 수정 0 · `dist/**` 미커밋):
> - `packages/nexa-next-migration/**` — Next.js App Router용 시트 어댑터·캐시·Supabase 가드·RLS 체크리스트 초안
> - `docs/141a-nextjs-supabase-sheets-runbook.md` — 이 런북
> - `tests/141a/test_141a_migration_pack.py` — 자체 검증 테스트
>
> **실제 적용은 하지 않았다.** Google Sheets 실조회 0 · Supabase 프로젝트 적용 0 · Vercel/Cloudflare 연결 0.
> 이 문서는 그 실행을 위한 순서와 검증 체크리스트이며, 모든 산출물은 `wired_into_build: false` 초안이다.

---

## 0. 핵심 요약 5줄

1. **시트 어댑터 초안**: `missions`(10열+확장 3열=13필드) · `ananta_missions`(공통 10열+확장 8열=18필드) 를 TypeScript App Router용으로 옮겼다 — `status === "published"` 만 노출, `draft` · 중복 `slug` · 검증 실패 행 제외, 구조 오류 시 공개 목록 비움(fail closed).
2. **5분 ISR + Stale 폴백**: 라우트 `export const revalidate = 300` · 인메모리 TTL 300초(`age < 300` 신선) — 만료 후 업스트림 실패(타임아웃 504·5xx·형식 오류 502) 시 **직전 정상 스냅샷 유지**(`stale_cache_fallback`), 콜드 스타트 실패는 빈 목록 + `cold_start_upstream_failure` 로 예외를 밖으로 던지지 않는다.
3. **Supabase 단일 적용 순서**: `supabase/schema.sql` → `supabase/analytics.sql` → `supabase/analytics_reports_5.sql`. 앞의 1개만 DDL·RLS·트리거이고 뒤 2개는 읽기 전용 SELECT 리포트다. RLS 는 `anon`·`authenticated` 4작업 전면 차단 + `service_role` INSERT 전용(`page_events` append-only).
4. **환경변수는 이름과 발급 위치만**: `packages/nexa-next-migration/.env.example` 에 값 없이 정리(비밀값 패턴 0) — `SUPABASE_SERVICE_ROLE_KEY`·구글 개인키·DB 비밀번호는 `NEXT_PUBLIC_` 접두 금지.
5. **Vercel + 독립 도메인 + Cloudflare DNS**: 연결 단계와 **롤백 절차**(DNS TTL 사전 하향 → 레코드 복귀, Vercel Instant Rollback, 도메인 전환 시 `config.json site_origin`·`own_hosts`·AdSense 주소 갱신)를 §4 에 고정했다. 실제 전환은 사용자 승인 뒤 별도 실행이다.

**충돌 회피**: `140-A`(`data/` · `scripts/build.py` · `scripts/verify_nextjs_migration_ready.py`), PR #254(`140-B`), `140-C`(`tests/140c/`) 와 파일 교집합 **0**. `*.sql` 파일도 새로 만들지 않았다(`supabase/` 3개 그대로 — `tests/113a` 스냅샷 가드 유지).

---

## 1. 산출물 목록

| 경로 | 역할 |
|---|---|
| `packages/nexa-next-migration/.env.example` | 환경변수 이름·발급 위치 (값 없음 · 비밀값 0) |
| `packages/nexa-next-migration/package.json` · `tsconfig.json` | 초안 패키지 메타(의존성은 optional peer) |
| `packages/nexa-next-migration/README.md` | 패키지 파일 지도·계약 요약 |
| `packages/nexa-next-migration/src/env.ts` | 환경변수 이름 단일 목록 · 공개/서버 전용 구분 · 서버 런타임 가드 |
| `packages/nexa-next-migration/src/site-config.ts` | `NEXT_PUBLIC_SITE_URL` · `OWN_HOSTS` |
| `packages/nexa-next-migration/src/sheets/columns.ts` | 10열·18열 계약 · 115-A 셀 직렬화 이스케이프 · ANANTA 어휘 |
| `packages/nexa-next-migration/src/sheets/validate.ts` | 디코드·검증·published 필터·중복 slug 제외 |
| `packages/nexa-next-migration/src/sheets/cache.ts` | TTL 300초 Stale 캐시 · 오류 분류 · 운영 로그(`127a-ops-log-v1`) |
| `packages/nexa-next-migration/src/sheets/google-sheets.ts` | Sheets API v4 `values.get` 어댑터 · 연결 상태(환경변수 존재 여부만) |
| `packages/nexa-next-migration/src/sheets/missions.ts` | 실버 팰리스 `missions` 로더 |
| `packages/nexa-next-migration/src/sheets/ananta-missions.ts` | ANANTA `ananta_missions` 로더 · `/ananta/missions/[slug]` 경로 계약 |
| `packages/nexa-next-migration/src/supabase/env.ts` | Supabase 공개/서버/마이그레이션 환경변수 가드 |
| `packages/nexa-next-migration/src/supabase/ingest.ts` | `search_events`·`page_events` service_role INSERT 만 (서버 전용) |
| `packages/nexa-next-migration/src/supabase/rls-verify.ts` | 적용 순서 상수 · 역할×작업 매트릭스 · RLS 검증 SQL 10종 |
| `packages/nexa-next-migration/src/app-router/segment-config.ts` | `ISR_REVALIDATE_SECONDS = 300` 등 세그먼트 계약 |
| `packages/nexa-next-migration/src/app-router/examples/silver-palace-page.example.tsx` | `/silver-palace/` 라우트 예시(운영 미연결) |
| `packages/nexa-next-migration/src/app-router/examples/ananta-mission-page.example.tsx` | `/ananta/missions/[slug]` 라우트 예시(운영 미연결) |
| `tests/141a/test_141a_migration_pack.py` | `.env.example`·SQL/문서 정합성·TS 계약 문자열 가드 |
| `docs/141a-nextjs-supabase-sheets-runbook.md` | 이 런북 |

단일 출처(수정하지 않음): `scripts/validate_missions_sheet.py` · `scripts/validate_ananta_missions_sheet.py` · `data/schemas/ananta-missions.schema.json` · `data/games/ananta/locations.json` · `data/games/ananta/game_meta.json` · `supabase/schema.sql` · `supabase/analytics.sql` · `supabase/analytics_reports_5.sql`.

---

## 2. Google Sheets 실연결 어댑터 초안 (TypeScript · App Router)

### 2.1 열 계약 — 단일 출처는 저장소의 Python 검증기·스키마 JSON

| 구분 | 열 수 | 열(순서 = 시트 헤더 순서) |
|---|---:|---|
| 공통 10열 (`BASE_SHEET_COLUMNS`) | 10 | `status`, `slug`, `title`, `aliases`, `next_action`, `location_or_requirement`, `steps`, `game_version`, `verified_at`, `source_url` |
| 실버 팰리스 확장 3열 | +3 | `category`, `tip`, `likes` → **`missions` 13필드** |
| ANANTA 확장 8열 | +8 | `category`, `region`, `district`, `chapter`, `open_world_elements`, `official_source_url`, `tip`, `likes` → **`ananta_missions` 18필드** |

- 목록 열 구분자(115-A 셀 직렬화): `aliases` = `|`, `steps` = 줄바꿈(`\n`), `open_world_elements` = `|`.
- 이스케이프: `\` → `\\`, 줄바꿈 → `\n`, `\r` → `\r`, (구분자가 `|` 이면) `|` → `\|` — `escapeListPart` / `splitEscaped` / `encodeList` / `decodeList` 가 Python `_escape_part` / `_split_escaped` 를 그대로 옮겼다.
- 필수 열: 공통 `status, slug, title, next_action, location_or_requirement, steps, game_version, verified_at` + `category`(실버) + `region`(ANANTA). 옵션: `aliases`, `source_url`(외 확장 옵션 열).
- 기본 시트 범위: `missions!A1:M`(13열) · `ananta_missions!A1:R`(18열).

### 2.2 모듈 흐름

```
route page (export const revalidate = 300)
   └─ getPublishedMissions() / getPublishedAnantaMissions()
        ├─ 시트 대상 없음 → notConnectedResult()  (외부 호출 0 · not_connected_mock_contract_only)
        └─ StaleWhileErrorCache(ttlSeconds = 300, timeoutMs = 5000)
             ├─ 신선(age < 300) → 캐시 반환 (cache_hit_fresh)
             └─ 만료 → load*Snapshot(signal)
                  ├─ getGoogleAccessToken()  ← google-auth-library (동적 import)
                  ├─ fetchSheetValues()      ← Sheets API v4 values.get (ROWS · FORMATTED_VALUE)
                  ├─ parseMissionsSheet() / parseAnantaMissionsSheet()
                  │     ├─ 헤더 정규화·구조 검사 → blocked(공개 목록 비움)
                  │     ├─ 행 디코드 → validateSheetRow()
                  │     └─ published 만 + draft/중복 slug/검증 실패 제외
                  └─ 성공 fresh / 실패 시 stale(직전 정상 스냅샷) 또는 empty(cold_start_upstream_failure)
```

### 2.3 5분 ISR(`revalidate = 300`) + 인메모리 Stale 캐시 상태 전이

TTL 300초 반열린 경계 — `age = now - fetched_at < 300` 이면 신선(업스트림 호출 0), `age >= 300` 이면 만료.

| 시점 `now` | 캐시 | 업스트림 | 결과 `source` | `stale` | `warning` | 비고 |
|---|---|---|---|---|---|---|
| t=0 | 없음 | 성공 | `fresh` | false | null | `upstream_status=200` · `fetched_at=0` |
| t=299 | age 299 < 300 | **호출 0** | `cache` | false | null | `cache_hit_fresh` · `upstream_status=null` |
| t=300 (경계) | age 300 ≥ 300 | 호출 | 성공 시 `fresh` / 실패 시 `stale` | | | 반열린 경계 |
| t=301 | age 301 | 성공 | `fresh` | false | null | 새 스냅샷으로 교체, `fetched_at=301` |
| t=301 | age 301 | 실패(타임아웃 504·5xx·형식 오류 502) | `stale` | **true** | **`stale_cache_fallback`** | **직전 정상 스냅샷 유지**, `fetched_at` 그대로 → 다음 조회 재시도 |
| 콜드 스타트 | 없음 | 실패 | `empty` | false | **`cold_start_upstream_failure`** | `value=null` · 페이지 크래시 없음(예외 던지지 않음) |

- 타임아웃: `AbortController` + `NEXA_SHEET_FETCH_TIMEOUT_MS`(기본 5000ms) → `upstream_timeout` / 504.
- 동시 요청이 만료를 만나면 in-flight 프로미스 하나를 공유한다(업스트림 폭주 방지).
- 라우트 매핑: Next.js App Router 는 라우트 파일의 리터럴 `export const revalidate = 300;` 을 요구하므로 두 예시 페이지(`src/app-router/examples/*.example.tsx`)가 직접 선언한다. `dynamic = "force-static"`, `dynamicParams = false`.
- 이 인메모리 캐시는 ISR 재검증 사이를 받치는 방어층이다(인스턴스별 캐시 — 다중 인스턴스면 각자 시트를 조회한다. 공유 캐시(Upstash/Redis 등)는 141-B 후속 후보).

### 2.4 공개 필터 · 제외 규칙 (`src/sheets/validate.ts`)

| 규칙 | 처리 | 기록 |
|---|---|---|
| `status === "published"` | **노출** | — |
| `status === "draft"` | 조용히 제외 | `draft_excluded` |
| `slug` 이 시트 전체(초안 포함)에서 중복 | 그 slug 행 **모두 제외** | `duplicate_slugs` · `duplicate_slug_excluded` |
| 행 검증 실패(필수 열 빈 값·slug 형식·날짜·URL·steps 빈 목록·aliases 중복·likes 음수 등) | 그 행 제외 | `problems` · `invalid_excluded` |
| 헤더 없음·빈 헤더 이름·헤더 중복·필수 헤더 누락 | **전체 차단(fail closed)** — `published = []` | `structural_errors` · `blocked = true` |
| 행 길이 > 헤더 열 수 | 그 행 제외 | `problems` |
| `status` 가 `published`/`draft` 밖 | 그 행 제외 | `problems` |

- `ok = problems.length === 0 && !blocked` · `blocked` 이면 공개 목록은 비어 있다.
- `slug` 규칙 `^[a-z0-9]+(?:-[a-z0-9]+)*$` · `verified_at` 은 `YYYY-MM-DD` 실제 달력 날짜 · `source_url` 은 있으면 `http(s)://`(공백 금지).
- ANANTA 확장 검증: `region` 은 `nova-city` · `chongxiao` 중 하나, `district` 는 그 도시의 구역 id 만, `open_world_elements` 는 `exploration`/`puzzle` + marker_types(`collectible`·`shop`·`vehicle`·`quest`·`boss`·`npc`) + `layer:ground`·`layer:sky`·`layer:underground`, `official_source_url` 은 `published` 필수 · 허용 호스트 `www.anantagame.com` · `store.steampowered.com` · `prtimes.jp` · `*.anantagame.com`(접미 우회 예 `anantagame.com.evil.com` 차단).
- 이 어휘·호스트 상수는 `data/games/ananta/locations.json` · `data/games/ananta/game_meta.json` 에서 동결한 값이며 `tests/141a` 가 원본과 대조한다.

### 2.5 ANANTA 라우트 계약

- 라우트: `/ananta/missions/[slug]` (`ko`) · `/en/ananta/missions/[slug]` · `/zh-hant/ananta/missions/[slug]`.
- `anantaMissionPaths(slug)` → `{ params: { slug }, route, canonical, alternates: { ko, en, "zh-Hant" } }` — **URL 은 slug 로만 결정**(제목을 바꿔도 같은 slug 면 URL 불변).
- `generateStaticParams` 는 published 행의 `slug` 만 반환(`anantaMissionStaticParams`) · `dynamicParams = false` → 목록 밖 slug 는 `notFound()`.
- 실버 팰리스는 현재 허브 `/silver-palace/` 안 검색·목록이라 개별 임무 URL 은 없다 — 예시 페이지는 허브가 `getPublishedMissions()` 를 5분 ISR 로 소비하는 형태다.

### 2.6 환경변수 — 이름 · 기본값 · 발급 위치 (`.env.example` 과 동일)

| 이름 | 필수 | 기본값 | 발급 위치 |
|---|---|---|---|
| `GOOGLE_SERVICE_ACCOUNT_EMAIL` | 예(또는 키 파일) | — | Google Cloud Console → IAM & Admin → Service Accounts → 키 만들기(JSON)의 `client_email` |
| `GOOGLE_PRIVATE_KEY` | 예(또는 키 파일) | — | 같은 JSON 의 `private_key` (Vercel 에선 `\n` 문자열) |
| `GOOGLE_APPLICATION_CREDENTIALS` | 대체 | — | 키 JSON 파일 경로(위 둘 대신 하나만) |
| `NEXA_MISSIONS_SHEET_ID` | 예 | — | Google Sheets 문서 주소의 `/spreadsheets/d/<ID>/` |
| `NEXA_MISSIONS_SHEET_TAB` | 아니오 | `missions` | 시트 탭 이름 |
| `NEXA_MISSIONS_SHEET_RANGE` | 아니오 | `missions!A1:M` | A1 범위 |
| `NEXA_ANANTA_SHEET_ID` | 예 | — | Google Sheets 문서 주소의 스프레드시트 ID |
| `NEXA_ANANTA_SHEET_TAB` | 아니오 | `ananta_missions` | 시트 탭 이름 |
| `NEXA_ANANTA_SHEET_RANGE` | 아니오 | `ananta_missions!A1:R` | A1 범위 |
| `NEXA_SHEET_CACHE_TTL_SECONDS` | 아니오 | `300` | 5분 ISR 과 같은 값 |
| `NEXA_SHEET_FETCH_TIMEOUT_MS` | 아니오 | `5000` | 업스트림 타임아웃 |
| `NEXT_PUBLIC_SUPABASE_URL` | 예 | — | Supabase Dashboard → Project Settings → API → Project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 예 | — | 같은 화면 → anon public key |
| `SUPABASE_SERVICE_ROLE_KEY` | 예 | — | 같은 화면 → service_role secret key (**서버 전용**) |
| `SUPABASE_PROJECT_REF` | 마이그레이션 | — | Project Settings → General → Reference ID |
| `SUPABASE_ACCESS_TOKEN` | 마이그레이션 | — | Account → Access Tokens (**일회용**) |
| `SUPABASE_DB_PASSWORD` | 마이그레이션 | — | Project Settings → Database → Database password (**일회용**) |
| `NEXT_PUBLIC_SITE_URL` | 예(도메인 전환) | — | 도메인 등록기관 → Cloudflare DNS → Vercel Domains |
| `CLOUDFLARE_API_TOKEN` | 아니오 | — | Cloudflare Dashboard → My Profile → API Tokens (Zone:DNS:Edit) |
| `CLOUDFLARE_ZONE_ID` | 아니오 | — | Cloudflare 대시보드 사이트 Overview |

- 시트는 서비스 계정 이메일에 **보기 전용**으로 공유한다.
- `NEXT_PUBLIC_` 접두는 `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `NEXT_PUBLIC_SITE_URL` 뿐이다. `SUPABASE_SERVICE_ROLE_KEY` 를 `NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY` 로 쓰면 `assertNotPublicEnvName` 이 즉시 실패한다.
- 연결 상태 확인(`getMissionsSheetConnectionStatus()` / `sheetsConnectionStatus`)은 환경변수의 **존재 여부만** 본다. 값이 없으면 `not_connected_mock_contract_only`, 이름만 있으면 `credentials_present_live_unverified` 이며 이 어댑터가 자동으로 외부 호출을 시작하지는 않는다(`live_fetch_attempted: false`).

### 2.7 운영 로그 — 127-A `127a-ops-log-v1` 필드 그대로

`StaleWhileErrorCache.toOpsLogRecord()` → `ts` · `tab` · `event` · `cache_age_s` · `upstream_status` · `fallback_used` · `error_code` · `rows_served`.

| event | 언제 | `cache_age_s` | `upstream_status` | `fallback_used` | `error_code` |
|---|---|---|---|---|---|
| `cache_hit_fresh` | TTL 안 캐시 히트 | 0 ≤ age < 300 | null | false | null |
| `upstream_refresh_ok` | 만료 후 성공 갱신 | 0 | 200 | false | null |
| `stale_cache_fallback` | 만료 후 실패 → 직전 스냅샷 | age ≥ 300 | 504·502·5xx | **true** | 4종 중 하나 |
| `cold_start_upstream_failure` | 캐시 없이 실패 | null | 504·502·5xx | false | 4종 중 하나 |

`error_code` 분류: timeout → `upstream_timeout`(504) · 형식 오류 → `upstream_invalid_payload`(502) · HTTP 5xx → `upstream_5xx`(실제 상태) · 그 밖 → `upstream_error`(500).

### 2.8 실연결 절차 (141-B 에서 앱 골격이 생긴 뒤)

1. Google Cloud 프로젝트 → 서비스 계정 생성 → JSON 키 발급 → Google Sheets API 활성화.
2. `missions` 스프레드시트(헤더 13열) · `ananta_missions` 스프레드시트(헤더 18열)를 서비스 계정 이메일에 **보기 전용** 공유.
3. Vercel Environment Variables(Production/Preview/Development)에 §2.6 의 시트 환경변수를 넣는다(값은 커밋·문서·로그에 남기지 않는다).
4. `packages/nexa-next-migration/src` 를 Next.js 앱(141-B)으로 옮기고 `google-auth-library` 를 설치한다(초안은 optional peer).
5. 시트 편집 → 5분 안에 반영 확인(ISR `revalidate = 300`) · 시트를 일시적으로 잘못된 헤더로 바꿔 Stale 폴백(`stale_cache_fallback`)과 직전 스냅샷 유지를 확인한다.

### 2.9 하지 않은 것 (한계)

- 실제 시트 ID·서비스 계정 자격증명이 없어 실조회 검증 0 (`not_connected_mock_contract_only`).
- TypeScript 컴파일(`tsc`) 미실행 — 이 환경에 `node`·`tsc` 가 없다. 계약 문자열·상수·문서 정합성은 `tests/141a` 가 기계 검증한다.
- 빌드·라우트 미연결(`wired_into_build: false`).

---

## 3. Supabase 프로덕션 적용 런북

### 3.1 파일 3종 (수정 없음 · sha256 실측)

| 순서 | 파일 | sha256 | 성격 |
|---:|---|---|---|
| 1 | `supabase/schema.sql` | `d0f75e611f7324734f582237bb97793e23f413c8ad4910f47a67d3eaf3c2c8ca` | **DDL** — `search_events` · `page_events` 테이블 · CHECK · 인덱스 · PII 차단 BEFORE 트리거 · RLS · grant/revoke |
| 2 | `supabase/analytics.sql` | `2ad6cee9583034d10694faa099c3f05644f2cfdaa9f726f23220fdd112232ad3` | **읽기 전용 SELECT** — ① 14일 KST 재검색률 ② 0건 검색어 TOP 20 ③ 기타(1자) ④ 관찰 완료 브라우저 코호트 재검색률 |
| 3 | `supabase/analytics_reports_5.sql` | `0935045fac3f928fc796630f817ffa8a9122e8974703f9c942270d3e4ddf8829` | **읽기 전용 SELECT** — ① 일별 UV/PV ② 유입 경로 ③ 인기 공략 TOP 20 ④ 관찰 완료 브라우저 재검색률 ⑤ 0건 검색어 TOP 20 |

- `analytics.sql` · `analytics_reports_5.sql` 에는 `INSERT/UPDATE/DELETE/CREATE/ALTER/DROP/GRANT/REVOKE` 문이 없다(읽기 전용 — `tests/141a` 가 확인).
- 두 리포트 파일은 `$1::date`(기준일 D, KST 달력일) 바인딩을 쓴다. Supabase SQL Editor 처럼 바인딩이 없는 곳에서는 `$1::date` 를 `date '2026-12-26'` 같은 리터럴로 바꿔 실행한다.
- `schema.sql` 은 idempotent 하게 작성돼 있다(`create table if not exists`, `create index if not exists`, `create or replace function`, `drop trigger if exists`, `drop policy if exists`).

### 3.2 단일 적용 순서 (Supabase SQL Editor 또는 `psql`)

| 단계 | 할 일 | 확인 |
|---:|---|---|
| 0 | Supabase 프로젝트 생성(리전은 사용자 거주·트래픽 기준 — 예: Northeast Asia 서울). 요금제·보존 기간·동의/DNT/GPC 정책은 **사용자 승인 사항** | Project Settings → API 에서 URL·anon·service_role 확인(값은 문서에 남기지 않음) |
| 1 | `supabase/schema.sql` 전체 실행 | 오류 0 · 테이블 2개(`search_events`, `page_events`) 생성 |
| 2 | §3.4 RLS 검증 체크리스트 ①~⑧ 실행 | 전 항목 기대값 일치 · ⑧ `anon` ERROR: permission denied |
| 3 | `supabase/analytics.sql` 실행 (`$1::date` 치환) | ①~④ 결과 반환(빈 테이블이면 0건·null 비율) |
| 4 | `supabase/analytics_reports_5.sql` 실행 (`$1::date` 치환) | ① 일별 리포트 **14행**(빈 날 0) · ②~⑤ 정상 반환 |
| 5 | §3.4 ⑨ service_role INSERT 스모크(테스트 행 `is_test = true` 넣고 즉시 삭제) · ⑩ 리포트 재확인 | 테스트 행 잔존 0 |
| 6 | 수집 경로(Edge Function / Route Handler)에서 `insertSearchEvent` · `insertPageEvent` 를 service_role 로 호출 | `is_test=false` 행이 들어오는지 · 브라우저에서 직접 호출 0 |

- 실행 순서 상수: `packages/nexa-next-migration/src/supabase/rls-verify.ts` 의 `SUPABASE_APPLY_ORDER = ["supabase/schema.sql", "supabase/analytics.sql", "supabase/analytics_reports_5.sql"]` (이 문서 §3.1 표와 같은 순서).
- CLI 로 적용할 때(선택): `SUPABASE_ACCESS_TOKEN` · `SUPABASE_PROJECT_REF` · `SUPABASE_DB_PASSWORD` 를 일회용 셸 환경에만 넣고 `psql "postgresql://postgres:<DB_PASSWORD>@db.<PROJECT_REF>.supabase.co:5432/postgres" -v ON_ERROR_STOP=1 -f supabase/schema.sql`. 비밀번호를 명령 기록·로그에 남기지 않는다.

### 3.3 RLS 정책 요약 · 역할×작업 실효 권한 매트릭스

`schema.sql` 의 정책(수정 없음):

- `alter table public.search_events enable row level security;` / `alter table public.page_events enable row level security;`
- `revoke all on table public.search_events from anon, authenticated;` · `revoke all on sequence public.search_events_id_seq from anon, authenticated;`
- `revoke all on table public.page_events from anon, authenticated;` · `revoke all on sequence public.page_events_id_seq from anon, authenticated;`
- `grant select, insert, update, delete on table public.search_events to service_role;` · `grant usage, select on sequence public.search_events_id_seq to service_role;`
- `grant select, insert on table public.page_events to service_role;` · `grant usage, select on sequence public.page_events_id_seq to service_role;` (**append-only — update/delete grant 없음**)
- 두 테이블 각각 `create policy ..._deny_public on public.<table> as restrictive for all to anon, authenticated using (false) with check (false);`

| 테이블 | 역할 | select | insert | update | delete |
|---|---|---|---|---|---|
| `search_events` | `anon` | ✗ | ✗ | ✗ | ✗ |
| `search_events` | `authenticated` | ✗ | ✗ | ✗ | ✗ |
| `search_events` | `service_role` | ✓ | ✓ | ✓ | ✓ |
| `page_events` | `anon` | ✗ | ✗ | ✗ | ✗ |
| `page_events` | `authenticated` | ✗ | ✗ | ✗ | ✗ |
| `page_events` | `service_role` | ✓ | ✓ | **✗** | **✗** |

- INSERT 가능 역할은 두 테이블 모두 `service_role` 뿐이다.
- 브라우저(anon key)는 Supabase 를 직접 호출하지 않는다 — RLS RESTRICTIVE deny 가 읽기·쓰기를 모두 막는다.

### 3.4 RLS 적용·검증 SQL 체크리스트

`src/supabase/rls-verify.ts` 의 `RLS_VERIFY_SQL` 10종과 같은 SQL. 전부 읽기 전용 SELECT 이며 마지막 둘만 수동 차단 확인이다.

- [ ] ① `tables_rls_enabled` — RLS 활성 2행 모두 `rls_enabled = true`

```sql
select c.relname as table_name, c.relrowsecurity as rls_enabled
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relname in ('search_events', 'page_events')
order by c.relname;
```

- [ ] ② `restrictive_deny_policies` — `search_events_deny_public` · `page_events_deny_public` 2정책, `permissive = 'RESTRICTIVE'`, `roles = {anon,authenticated}`, `qual = 'false'`, `with_check = 'false'`

```sql
select tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies
where schemaname = 'public'
  and tablename in ('search_events', 'page_events')
order by tablename, policyname;
```

- [ ] ③ `public_role_privileges` — anon · authenticated 4행 모두 false (4작업 전면 차단)

```sql
select t.tbl as table_name, r.role as role,
       has_table_privilege(r.role, 'public.' || t.tbl, 'select') as can_select,
       has_table_privilege(r.role, 'public.' || t.tbl, 'insert') as can_insert,
       has_table_privilege(r.role, 'public.' || t.tbl, 'update') as can_update,
       has_table_privilege(r.role, 'public.' || t.tbl, 'delete') as can_delete
from (values ('search_events'), ('page_events')) as t(tbl)
cross join (values ('anon'), ('authenticated')) as r(role)
order by 1, 2;
```

- [ ] ④ `service_role_privileges` — `search_events` = t,t,t,t · `page_events` = t,t,f,f (append-only)

```sql
select t.tbl as table_name,
       has_table_privilege('service_role', 'public.' || t.tbl, 'select') as can_select,
       has_table_privilege('service_role', 'public.' || t.tbl, 'insert') as can_insert,
       has_table_privilege('service_role', 'public.' || t.tbl, 'update') as can_update,
       has_table_privilege('service_role', 'public.' || t.tbl, 'delete') as can_delete
from (values ('search_events'), ('page_events')) as t(tbl)
order by 1;
```

- [ ] ⑤ `sequence_privileges` — anon · authenticated 모두 false · service_role 모두 true

```sql
select r.role, s.seq as sequence_name,
       has_sequence_privilege(r.role, 'public.' || s.seq, 'usage') as can_usage,
       has_sequence_privilege(r.role, 'public.' || s.seq, 'select') as can_select
from (values ('search_events_id_seq'), ('page_events_id_seq')) as s(seq)
cross join (values ('anon'), ('authenticated'), ('service_role')) as r(role)
order by 2, 1;
```

- [ ] ⑥ `pii_guard_trigger` — `search_events_guard_pii_trg` 1행, `tgenabled = 'O'` (`before insert or update of query_norm`)

```sql
select tgname, tgrelid::regclass as table_name, tgenabled
from pg_trigger
where not tgisinternal
  and tgrelid in ('public.search_events'::regclass, 'public.page_events'::regclass)
order by tgname;
```

- [ ] ⑦ `effective_grants` — grantee 는 `service_role` 만 (`anon` · `authenticated` · `PUBLIC` 행 0)

```sql
select table_name, grantee, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('search_events', 'page_events')
  and grantee in ('anon', 'authenticated', 'PUBLIC', 'service_role')
order by table_name, grantee, privilege_type;
```

- [ ] ⑧ `negative_public_access` (수동) — 각각 `ERROR: permission denied` 여야 한다

```sql
set role anon;
select count(*) from public.search_events;
insert into public.page_events (browser_id, path) values (gen_random_uuid(), '/141a-check');
reset role;
```

- [ ] ⑨ `service_role_smoke` (수동) — `is_test = true` 테스트 행 1건을 넣고 즉시 삭제한다(집계 제외 플래그)

```sql
insert into public.search_events (session_id, query_norm, results, lang, is_test)
values (gen_random_uuid(), '141a-rls-check', -1, 'ko', true);
select id, query_norm, is_test from public.search_events where query_norm = '141a-rls-check';
delete from public.search_events where query_norm = '141a-rls-check' and is_test = true;
```

- [ ] ⑩ `analytics_report_smoke` — `analytics.sql` · `analytics_reports_5.sql` 을 `$1::date` 치환해 실행, 5종 리포트가 오류 없이 반환(일별 리포트 14행)

```sql
select $1::date as report_date;
```

### 3.5 Supabase 환경변수 체크리스트

| 이름 | 노출 | 용도 | 확인 |
|---|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | 공개 가능 | 프로젝트 URL | Vercel Production/Preview/Development 동일 값 |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 공개 가능 | anon public key — 브라우저에서 직접 호출하지 않음 | RLS 로 차단되지만 코드상 호출 0 |
| `SUPABASE_SERVICE_ROLE_KEY` | **서버 전용** | 수집 INSERT · 운영자 조회 | `NEXT_PUBLIC_` 접두 아님 · Preview 환경에도 넣을지 결정 |
| `SUPABASE_PROJECT_REF` | 서버/CI 일회용 | CLI 마이그레이션 | 앱 런타임 env 에 넣지 않음 |
| `SUPABASE_ACCESS_TOKEN` | 일회용 | Management API | 앱 런타임 env 에 넣지 않음 |
| `SUPABASE_DB_PASSWORD` | 일회용 | `psql` 접속 | 앱 런타임 env 에 넣지 않음 |

### 3.6 Supabase 롤백 절차

- 이 스키마는 **새 테이블 2개만 만든다** — 정적 사이트는 Supabase 에 의존하지 않으므로 롤백해도 사이트에는 영향이 없다.
- 수집 중단: Edge Function / Route Handler 의 `insertSearchEvent` · `insertPageEvent` 호출 경로를 끄거나 `SUPABASE_SERVICE_ROLE_KEY` 를 회전한다.
- 스키마 되돌리기(필요 시, **백업 확인 뒤에만**): `drop table if exists public.page_events; drop table if exists public.search_events;` — 되돌리면 수집 로그가 사라지므로 먼저 `pg_dump` 로 보관한다.
- `schema.sql` 은 `if not exists`/`or replace` 라 재실행해도 안전하다.

### 3.7 미검증 한계

- 실제 Supabase 프로젝트에 적용한 적이 없다. 이 환경에는 `postgres` 서버 바이너리가 없어(127-A 와 같은 조건) 실제 RLS 런타임 동작은 **적용 시점에 §3.4 체크리스트로 확인**해야 한다.
- 로컬 검증은 정적 SQL 검사(`tests/141a` · 기존 `tests/122a` · `tests/127a`)까지다.

---

## 4. Vercel + 독립 도메인 + Cloudflare DNS 연결 · 롤백

> 독립 도메인은 아직 정해지지 않았다. 아래 `<NEXA_DOMAIN>` 을 실제 도메인(예: `nexa.example`)으로 치환해 읽는다.
> 현재 운영 도메인은 `https://goldmir-95.github.io` (`config.json site_origin`) 이며 이 절차는 **사용자 승인 뒤 별도 작업**이다.

### 4.1 사전 조건

- 141-B 에서 Next.js 앱 골격(`package.json` · `next.config.*` · `app/`)이 저장소에 들어와 `next build` 가 통과해야 Vercel 프로젝트를 만들 수 있다(이번 141-A 는 초안 패키지만).
- 도메인 등록기관에서 도메인을 구입했거나 이전할 수 있어야 한다. Cloudflare 계정에 zone(`<NEXA_DOMAIN>`)이 추가돼 **네임서버(NS)가 Cloudflare 로 위임**돼 있어야 한다.
- 전환 전 TTL 을 미리 낮춘다 — 전환 **24시간 전** Cloudflare DNS 레코드 TTL 을 `Auto`(300초) 또는 `60`초로 둔다(롤백 전파를 빠르게).
- Vercel·Cloudflare·Supabase·Google 의 계정 작업은 사용자 계정 소유자가 로그인해 승인한다(자동 로그인 시도 금지).

### 4.2 Vercel 프로젝트 연결 단계

1. Vercel Dashboard → Add New → Project → GitHub 저장소 `GoldMir-95/goldmir-95.github.io` 가져오기(또는 141-B 앱 저장소).
2. Framework Preset: **Next.js** · Root Directory: 앱 루트(141-B 에서 정한 위치) · Install Command `npm ci` · Build Command `next build`.
3. Node.js Version: 저장소 `.nvmrc`·`package.json engines` 와 맞춘다(초안 패키지는 `node >=20`).
4. Environment Variables — Production / Preview / Development 각각에 §2.6 · §3.5 목록을 넣는다.
   - `SUPABASE_SERVICE_ROLE_KEY` · 구글 개인키 · 시트 ID 는 **Production/Preview 서버 env** 에만 — `NEXT_PUBLIC_` 접두 금지.
   - `SUPABASE_ACCESS_TOKEN` · `SUPABASE_DB_PASSWORD` · `SUPABASE_PROJECT_REF` 는 Vercel env 에 넣지 않는다(로컬·CI 일회용).
5. Git branch: Production Branch 를 `source` 로 둔다(현재 저장소 규칙 — 병합 전 초안은 Preview 배포로만 확인).
6. 첫 Preview 배포 후 — Preview URL 은 외부 검색 노출이 안 되도록 Vercel Deployment Protection(또는 `x-robots-tag: noindex`)을 확인한다.
7. Domains 탭 → Add Domain → `<NEXA_DOMAIN>` 와 `www.<NEXA_DOMAIN>` 를 추가한다. Vercel 이 요구하는 DNS 레코드를 그대로 Cloudflare 에 넣는다.

### 4.3 Cloudflare DNS 레코드

| 이름 | 유형 | 값 | Proxy | 비고 |
|---|---|---|---|---|
| `www` | CNAME | `cname.vercel-dns.com` | **DNS only**(회색) 권장 | Vercel 은 프록시(주황) 대신 DNS only 를 권장. 프록시를 쓸 때는 Cloudflare SSL/TLS `Full (strict)` 가 필요하다 |
| `@`(apex) | A | `76.76.21.21` | DNS only | 또는 Cloudflare CNAME flattening 으로 `@` → `cname.vercel-dns.com` (Vercel 이 도메인 화면에서 프로젝트별 레코드를 안내하므로 **Vercel 표시값이 우선**) |
| `_vercel` | TXT | Vercel 도메인 화면의 검증 값 | — | 도메인 소유 검증이 요청될 때만 |

- 기존 GitHub Pages 레코드(`CNAME`/apex A `185.199.108.153` · `.109.153` · `.110.153` · `.111.153`, `www` CNAME `goldmir-95.github.io`)는 **전환 시점까지 유지**하고, 롤백용으로 값을 기록해 둔다.
- Cloudflare 레코드 TTL: 전환 전 `60`초(또는 Auto 300초).
- 전파 확인: `dig +short <NEXA_DOMAIN>` · `dig +short www.<NEXA_DOMAIN>` · Vercel Domains 화면의 인증서 상태 `Valid` 확인. HTTPS 응답 200 · `https://<NEXA_DOMAIN>/ko/` 200 · 구 `https://goldmir-95.github.io/` 도 전환 기간에는 살아 있게 둔다(이중 운영).
- 전환 뒤 저장소에서 함께 바꿀 것:
  - `config.json` 의 `site_origin` (한 줄 — canonical·hreflang·og:url·sitemap·robots·feed·JSON-LD·AdSense 호스트 가드가 파생된다)
  - `packages/nexa-next-migration/src/site-config.ts` 의 `OWN_HOSTS`
  - `supabase/analytics_reports_5.sql` 의 `own_hosts(host)` 값(운영 도메인 정규화) — 새 도메인과 되돌릴 도메인을 함께 검토
  - AdSense 계정 사이트 주소 · Search Console · Naver 서치어드바이저 소유 확인(도메인 소유자가 별도 작업)
  - `tests/089` · `tests/090` 등 운영 호스트 고정 테스트(§BRAND-DOMAIN-AUDIT 절차: `config.json` → `build.py --clean` → `check_build.py` → `run_js_tests.py`)

### 4.4 롤백 절차

**사전 준비**: 전환 24시간 전에 Cloudflare 레코드 TTL 을 60초로 낮추고, 전환 직전 GitHub Pages 레코드 값을 기록하고, Vercel 에서 이전 성공 배포의 Deployment ID·URL 을 적어 둔다.

| 상황 | 조치 | 확인 |
|---|---|---|
| Vercel 배포 자체가 문제 | Vercel → Deployments → 직전 정상 배포 → **Instant Rollback** (또는 `vercel rollback <deployment-url>`) | Preview/Production URL 200 |
| 도메인 연결이 문제(전체 사이트 다운) | Cloudflare DNS 레코드를 **이전 값으로 복귀** — apex A `185.199.108.153` · `.109.153` · `.110.153` · `.111.153` · `www` CNAME `goldmir-95.github.io`(GitHub Pages) · TTL 60초 | `dig` 전파 후 `https://<NEXA_DOMAIN>` 이 GitHub Pages 를 가리키는지 · GitHub Pages 커스텀 도메인 설정에 `<NEXA_DOMAIN>` 이 남아 있는지 |
| 환경변수·시크릿 문제 | Vercel Environment Variables 를 직전 값으로 되돌리고 Redeploy · `SUPABASE_SERVICE_ROLE_KEY` 를 회전 | 수집 경로 오류 0 |
| Supabase 문제 | §3.6 — 수집 경로 끄기 → (필요 시) 테이블 drop(백업 뒤) | 사이트는 Supabase 비의존이라 영향 없음 |
| 새 도메인 SEO·AdSense 문제 | `config.json site_origin` 을 `https://goldmir-95.github.io` 로 되돌려 재빌드·재배포 | `check_build.py` 오류 0 · `tests/089` · `tests/090` 통과 |

- DNS 롤백은 TTL 60초 기준 수 분 내 전파된다. DNS 전파를 기다리는 동안 Vercel 에서는 **도메인을 제거하지 않는다**(제거하면 재전환이 처음부터 다시 필요).
- 위 조치는 정적 사이트(`source` 브랜치·GitHub Pages)를 건드리지 않고 도메인 레코드·Vercel 배포만 되돌리는 것이 기본이다.

### 4.5 전환 체크리스트

- [ ] TTL 60초(전환 24시간 전) · 기존 레코드 값 기록 · TTL 하향 전파 확인
- [ ] Vercel Preview 빌드 성공(141-B) · Preview Protection 확인
- [ ] Production env 목록 대조(`NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `SUPABASE_SERVICE_ROLE_KEY` · 시트 5종 · `NEXT_PUBLIC_SITE_URL`)
- [ ] Vercel Domains 에 apex · www 추가 · 인증서 Valid
- [ ] Cloudflare 레코드 입력 · `dig` 확인 · `https://<NEXA_DOMAIN>/ko/` 200 · `/sitemap.xml` 200
- [ ] 구 도메인 200 유지(이중 운영) · 7일 뒤 구 도메인 리다이렉트 방향 결정
- [ ] `config.json site_origin` · `OWN_HOSTS` · `own_hosts(host)` · AdSense/Search Console 갱신은 별도 PR·승인

---

## 5. 비밀값 · 보안 규칙

- `.env.example` 에는 **값이 하나도 없다** — 이름과 발급 위치만. `tests/141a` 가 JWT(`eyJ…`) · PEM 개인키 · API 토큰 접두(`sk_`·`ghp_`·`AIza` 등) · 32자 이상 hex/긴 base64 · `password=` 류 패턴 0건을 확인한다.
- 실제 `.env` · `.env.local` · 서비스 계정 JSON 키는 커밋하지 않는다(이 저장소 `.gitignore` 에는 `.env` 규칙이 없으므로 Next.js 앱을 만들 때 `.gitignore` 에 추가한다 — 이번 141-A 는 기존 파일 충돌 회피를 위해 `.gitignore` 를 수정하지 않았다).
- `packages/nexa-next-migration` 하위는 `dist/` 에 복사되지 않는다(`build.py` 는 `site/` 만 빌드) — `.env.example` 이 배포물에 들어가지 않는다.
- service_role 키 · 구글 개인키 · DB 비밀번호는 **서버 런타임 전용**. `assertNotPublicEnvName` · `requireServerRuntime` 가 브라우저 번들 경로를 차단한다.

---

## 6. 로컬 검증

이 브랜치에서 실행한 명령과 결과(실측).

| 명령 | 결과 |
|---|---|
| `python3 -m pytest tests/141a/ -q` | **34 passed** |
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | 콘텐츠 페이지 123개 · HTML 162개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | rc 0 — 모든 스크립트 동작 확인 |
| `python3 -m pytest tests/115a tests/120a tests/122a tests/127a -q` | 294 passed · 2 skipped (pglast 미설치 선택 검사) — 기존 계약 회귀 없음 |
| `python3 tests/113a/test_113a_migration_map.py` | 139 passed · 2 failed — `localStorage 키 리터럴 79 vs 85` 스냅샷 지연(기준 `source` 에서도 같은 실패, 이 브랜치 무관). `*.sql` 3개 가드는 통과 |

- `tests/140_146b` 의 3건은 이 환경에 `node` 가 없어(기존 테스트가 `node -e` 사용) 실패한다 — 이 브랜치 파일과 무관하다.
- `python3 -m pytest tests/113a` 는 스크립트가 import 시점에 `sys.exit(1)` 하므로 그대로 실행해 결과를 확인했다.

---

## 7. 미완 · 다음 단계

- **141-B**: Next.js 앱 골격(`app/` · `package.json` · `next.config.*`)을 만들고 `packages/nexa-next-migration/src` 를 옮긴다. `google-auth-library`·`@supabase/supabase-js` 설치 · `tsc` 검증 · Preview 배포.
- **141-C**: 실제 시트(보기 전용 공유)로 `getPublishedMissions` E2E · 5분 ISR 실측 · Stale 폴백 실측(시트 권한 회수·잘못된 헤더로 유도).
- **Supabase 실제 적용**: §3.2~3.4 순서대로 사용자 승인 뒤 실행 — 이 문서 시점에는 미적용.
- **Vercel·도메인 전환**: §4 — 141-B Preview 가 준비된 뒤 사용자 승인으로 실행.
- 공유 캐시(Redis 등) · 시트 편집 알림(Drive watch) · 운영 로그 수집 파이프라인은 후속 후보.
