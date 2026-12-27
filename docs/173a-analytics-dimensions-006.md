# 173-A — 비PII 분석 차원 확장(006) · `/api/events/search` game_slug · tests/149a 호환

- 작업: NEXA `173-A` · GitHub Issue #32 · **Draft PR** (base `source`, 기준 `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`)
- 브랜치: `feat/173a-analytics-dimensions-006`
- 상태: **Draft — 병합·운영 배포·PR close 없음.** 실제 Supabase 프로젝트에 006 을 적용하지 않았고 `pglast` 구문 검증 + Node 22 런타임 하네스까지만 확인했다. 운영 DB 적용은 별도 승인 사항이다.

## 0. 산출물

| 파일 | 내용 |
|---|---|
| `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` | **[P0]** 멱등 마이그레이션 — `public.page_views.device_class` · `public.search_events.game_slug` 컬럼과 `(game_slug, created_at)` 인덱스 |
| `nextjs-app/src/app/api/events/search/route.ts` | **[P0]** 선택 필드 `game_slug` 화이트리스트(`^[a-z0-9-]+$` · 1~40자) + `containsPii` 재검사 후 `recordSearchEvent` 로 전달. 형식 위반·미전달은 `null` 로 안전 저장 |
| `nextjs-app/src/lib/analytics.ts` · `nextjs-app/src/lib/types.ts` | **[최소 연동]** `SEARCH_EVENT_COLUMNS`·`PAGE_VIEW_COLUMNS` 에 새 컬럼 반영, `SearchEventInput.game_slug`·`PageViewInput.device_class`·`DeviceClass` 타입, `insertSearchEvent`·`insertPageView` INSERT 행에 `game_slug`·`device_class` 추가(미전달 시 `null`) |
| `tests/173a/test_173a_analytics_dimensions.py` | 회귀 테스트 — pglast AST · 정적 계약 · 74+ PII 변형 · Node 22 런타임 하네스 · 149a 호환 |
| `tests/149a/test_149a_nextjs_backend.py` | 환경 호환 2곳 — `test_primary_migration_lives_under_nextjs_app_only` 가 `006_analytics_dimensions.sql` 허용 + `analytics_weekly_executive.sql`(PR #311) 선택 허용, 컬럼 화이트리스트 기대값에 `game_slug`·`device_class` 추가 |

무수정: `site/**` · `data/**` · `scripts/build.py` · `overlay-app/**` · `nextjs-app/supabase/analytics_weekly_executive.sql` · `nextjs-app/src/components/**` · `nextjs-app/src/app/**/page.tsx` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`.

> **허용 영역 메모** — `game_slug` 를 실제로 저장하려면 149-A 의 INSERT 헬퍼(`analytics.ts` 의 `insertSearchEvent`)와 입력 타입(`types.ts` 의 `SearchEventInput`)이 이 필드를 받아야 해서 두 파일을 최소(+약 20줄) 수정했다. 둘 다 피클 소유(149-A) 파일이고 열린 PR(#307 이외)과 파일이 겹치지 않으며, 수정 금지 목록에 없는 파일이다. `src/lib/analytics.ts`·`src/lib/types.ts` 의 다른 동작은 그대로다.

---

## 1. `nextjs-app/supabase/migrations/006_analytics_dimensions.sql`

001 이 만든 `public.page_views` · `public.search_events` 를 그대로 두고 **비식별 분석 차원 2개 + 인덱스 1개만** 멱등하게 추가한다. 적용 순서는 `001_init_production.sql` → (003·004·005) → `006_analytics_dimensions.sql`.

| 대상 | DDL | 제약·인덱스 |
|---|---|---|
| `public.page_views` | `alter table public.page_views add column if not exists device_class text;` | `page_views_device_class_allowed` — `check (device_class is null or device_class in ('mobile', 'tablet', 'desktop', 'unknown'))` |
| `public.search_events` | `alter table public.search_events add column if not exists game_slug text;` | `search_events_game_slug_format` — `check (game_slug is null or (char_length(game_slug) between 1 and 40 and game_slug ~ '^[a-z0-9-]+$'))` |
| `public.search_events` | `create index if not exists search_events_game_slug_created_idx on public.search_events (game_slug, created_at);` | 게임별 검색 KPI(게임별 0건 검색어·재검색률) 집계용 |

- **PII 금지 원칙 유지** — `device_class` 는 기기 종류 4값(`mobile`·`tablet`·`desktop`·`unknown`)만 담는다. **User-Agent 원문·IP 주소는 절대 저장하지 않는다** — 그런 컬럼을 만들지 않는다(001 PII 화이트리스트 유지). `game_slug` 는 게임 허브 slug 뿐이라 개인 식별 정보가 아니다.
- **멱등성** — `ADD COLUMN IF NOT EXISTS` · `CREATE INDEX IF NOT EXISTS`, 제약은 PostgreSQL 에 `ADD CONSTRAINT IF NOT EXISTS` 가 없어 `do $$ ... $$` 블록에서 `pg_constraint` 의 제약 이름을 먼저 확인한다. 두 번 실행해도 안전하다.
- **기존 가드 무변경** — 이 파일은 `grant`·`revoke`·정책·트리거·기존 컬럼을 바꾸지 않는다. 001 의 `search_events_guard_pii_trg`(BEFORE 트리거) · PII CHECK 제약 · 기본 거부 RLS(`search_events_deny_public` · `page_views_deny_public`) · `service_role` 전용 권한은 그대로다. `page_views` 는 계속 append-only(update·delete 권한 없음).
- `006` 은 `[검증 SQL]` 주석 블록에 컬럼(①)·제약(②)·인덱스(③)·PII 컬럼 0(④)·잘못된 값 거부(⑤, 예 `device_class='bot'` · `game_slug='LOL'`)·정상 값 통과(⑥)·PII 트리거 유지(⑦) 확인 쿼리를 적어 두었다.
- **검증** — `pglast.parse_sql` 7문: `AlterTableStmt`(page_views.device_class, `missing_ok=True`) → `DoStmt` → `CommentStmt` → `AlterTableStmt`(search_events.game_slug) → `DoStmt` → `CommentStmt` → `IndexStmt`(`search_events_game_slug_created_idx`, `(game_slug, created_at)`, `if_not_exists=True`). AST 뿐 아니라 DO 블록 본문 문자열의 CHECK 정의도 대조했다. **실제 Postgres 실행은 미검증**(로컬 서버 없음 — 운영 DB 적용 전 승인 필요).

---

## 2. `/api/events/search` `game_slug` 안전 저장

### 2.1 계약

| 입력 `game_slug` | 처리 | 저장 | 응답 |
|---|---|---|---|
| 미전달 · `null` · 비문자열(숫자·불리언·배열·객체) | `readGameSlug` → `null` | 이벤트는 정상 저장, `game_slug = null` | 202 |
| 앞뒤 공백만 있는 문자열 | trim 후 빈 값 → `null` | 이벤트 정상 저장, `game_slug = null` | 202 |
| `^[a-z0-9-]+$` · 1~40자 (예 `lol` · `silver-palace` · `gta-6`) | trim 후 그대로 저장 | `game_slug = <slug>` | 202 |
| 형식 위반(대문자 `LOL` · 한글 `원신` · `lol_rank` · `lol/rank` · 41자 이상 · 이메일·URL) | `null` 로 버림 — **400 이 아니다** | 이벤트 정상 저장, `game_slug = null` | 202 |
| 정규식은 통과하지만 PII 형태(`010-1234-5678` · `1588-1234` · `4111-1111-1111-1111` 같은 숫자·하이픈 문자열) | `containsPii()` 가 걸러 `null` — **400 이 아니다** | 이벤트 정상 저장, `game_slug = null` | 202 |

- **왜 400 이 아닌가** — 기존 계약에서 선택 메타 `lang`(미허용 값 → `ko`) · `is_test`(비불리언 → `false`)는 이미 안전 기본값으로 정규화하고, 400 은 페이로드 구조 오류(`missing_query` · `invalid_json` · `invalid_results`)에만 쓴다. `game_slug` 도 선택 게임 차원이므로 같은 원칙으로 `null` 처리해 검색 이벤트 유실을 막는다. (허용된 두 방법 "400 또는 null 안전 처리" 중 기존 계약과 일관된 쪽을 택했다.)
- **PII 차단은 그대로** — `sanitizeQuery(rawQuery)` 가 `query_norm === null` 을 돌려주면(빈 값·PII) 이전과 똑같이 `recordSearchEvent` 호출 전에 `{ ok: true, stored: false, storage: "skipped" }` 202 로 끝난다. `game_slug` 가 와도 PII 질의는 저장되지 않고 `zero_result_query` 도 `null` 이다.
- **`game_slug` 의 PII 방어** — 브리프 지정 정규식 `^[a-z0-9-]+$` 는 이메일·URL·공백·`<>`·`_`·`/`·`?` 는 거부하지만, 숫자와 하이픈만으로 된 전화번호(`010-1234-5678`)는 통과한다. 그래서 `readGameSlug` 는 정규식 통과 뒤 `search.ts` 의 `containsPii(candidate)` 를 한 번 더 적용해 그런 값을 `null` 로 버린다(검색어 PII 가드 12종 그대로 재사용). route 는 User-Agent · IP 헤더를 읽지 않는다.
- 참고: 정규식 `^[a-z0-9-]+$` 은 하이픈 위치를 제한하지 않으므로 `-lol` · `lol-` · `lol--rank` 같은 문자열은 브리프 지정 정규식과 006 CHECK 를 그대로 따르면 통과한다(현재 게임 slug 14종은 모두 일반형이고 PII 는 아니다).

### 2.2 코드 흐름

```
route.ts (POST)
  ├─ const gameSlug = readGameSlug(body.game_slug);      // /^[a-z0-9-]+$/ · 1~40자 · containsPii() · 그 외 null
  ├─ queryNorm = sanitizeQuery(rawQuery)                 // 기존 PII 가드 100% 유지 (변경 없음)
  ├─ if (queryNorm === null) → 202 skipped               // recordSearchEvent 전에 스킵
  └─ recordSearchEvent({ session_id, query_norm, results, lang, is_test, game_slug: gameSlug })
        └─ analytics.ts insertSearchEvent(...)
              └─ insert({ ..., game_slug: input.game_slug ?? null })   // service_role 전용
```

- `analytics.ts`: `SEARCH_EVENT_COLUMNS` 에 `game_slug`, `PAGE_VIEW_COLUMNS` 에 `device_class` 추가(006 컬럼과 정확히 같은 화이트리스트). `insertPageView` 는 `device_class` 를 `normalizeDeviceClass()` 로 4값만 통과시키고 UA 원문·IP 같은 값은 `null` 로 버린다. `page_views` 는 append-only(update·delete 헬퍼 없음) 그대로다.
- `types.ts`: `DeviceClass = "mobile" | "tablet" | "desktop" | "unknown"` · `SearchEventInput.game_slug?: string | null` · `PageViewInput.device_class?: DeviceClass | null`. 응답 타입 `SearchEventResponse` 는 바꾸지 않았다(기존 호출자 계약 유지).

---

## 3. tests/149a 환경 호환

기준 `source`(`d6fb7c82`)의 `tests/149a/test_149a_nextjs_backend.py` 는 `nextjs-app/**/*.sql` 목록을 **정확 일치**로 고정하고 있어 새 SQL 파일에서 실패한다. 두 곳을 갱신했다.

1. `test_primary_migration_lives_under_nextjs_app_only`
   - 필수 집합에 `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` 추가.
   - 병렬 PR #311(172-A)의 `nextjs-app/supabase/analytics_weekly_executive.sql` 은 **선택 허용**(`optional` 집합) — PR #311 병합 전(부재)·병합 후(존재) 어느 상태에서도 통과한다. 그 밖의 SQL 파일이 `nextjs-app/` 아래에 생기면 계속 실패한다.
2. `test_analytics_column_whitelists_match_sql`
   - `SEARCH_EVENT_COLUMNS` 기대값에 `game_slug`, `PAGE_VIEW_COLUMNS` 기대값에 `device_class` 를 추가(006 반영).

**`tests/169a/**` 는 건드리지 않았다** — 기준 `source` 에 `tests/169a` 디렉터리가 아예 없다(PR #306 · `feat/169a-disaster-recovery-and-master-runbook` 전용). PR #306 과 겹칠 일이 없도록 이 작업은 `tests/173a/` 에만 새 테스트를 두고, 이 호환 메모를 남긴다. `tests/169a` 가 PR #306 으로 병합된 뒤에도 173-A 파일과 충돌하지 않는다.

---

## 4. 검증

| 명령 | 결과 |
|---|---|
| `python3 -m pytest tests/173a/ -q` | 통과 (아래 결과 요약 참고) |
| `python3 -m pytest tests/149a/ -q` | 64 passed |
| `cd nextjs-app && npx tsc --noEmit` (Node 22 · typescript 5.9) | 오류 0 |
| `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` | 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | 통과 |

### 4.1 tests/173a 검증 층

1. **SQL 006** — pglast 7문 AST(위 §1) · 멱등 토큰(ADD COLUMN IF NOT EXISTS 2 · CREATE INDEX IF NOT EXISTS 1 · DO $$ 2) · `device_class` 4값 CHECK · `game_slug` 정규식·40자 CHECK · `(game_slug, created_at)` 인덱스 · UA 원문·IP 컬럼 0 · 권한/RLS/트리거 무변경 · `[검증 SQL]` 블록 · 001 과의 정합(001 에는 두 컬럼이 없다).
2. **route.ts 계약** — `GAME_SLUG_PATTERN` `/^[a-z0-9-]+$/` · `MAX_GAME_SLUG_LEN = 40` · `readGameSlug` 구현 토큰(정규식 → `containsPii` → null) · `recordSearchEvent({ ... game_slug: gameSlug })` · UA/IP 헤더 미사용 · TS 화이트리스트 == 006 컬럼 이름.
3. **기존 PII 차단 100% 유지** — `search.ts` `PII_PATTERNS` 12종(email·email_loose·url 4종·phone 3종·rrn·card·long_id) 그대로 + **PII 변형 90종**(74+ 요구 충족: 이메일·URL·전화·주민번호·카드·긴 숫자열·전각·복합 문장·구두점 우회) 모두 차단 + 안전 질의 통과 + PII 검사는 80자 절단 전 + `if (queryNorm === null)` 스킵이 `recordSearchEvent` 앞.
4. **Node 22 런타임 하네스**(`/workspace/tools/node/bin/node --experimental-strip-types`, 없으면 skip) — 실제 `POST /api/events/search` 핸들러 호출:
   - `game_slug` 정상 3종(저장 값 일치) · 미전달·null 2종 → `null` · 형식 위반 20종(전화번호 형태 4종 포함) → `null` 이고 이벤트는 202 로 저장
   - PII 90종 질의 + `game_slug: "lol"` → 모두 `pii_blocked: true` · `storage: "skipped"` · `zero_result_query: null` · `recordSearchEvent` 호출 0
   - 0건 검색 + `game_slug` · 세션 UUID 불량 스킵 · `invalid_results`/`missing_query` 400 · GET 405 · 413 계약 유지
   - 추가 필드(email·user_agent·ip)는 `recordSearchEvent` 입력에 끼지 않음(키 6개 그대로)
   - 실제 `insertSearchEvent`/`insertPageView` INSERT 행에 `game_slug`·`device_class`(미전달 null) · 행 키 == 화이트리스트 · `normalizeDeviceClass` 가 UA 원문·IP 거부
5. **149a 호환** — 149a 파일의 migration 목록 테스트가 006 을 필수로, `analytics_weekly_executive.sql` 을 선택으로 허용하는지 정적 확인 + `pytest tests/149a` 실행 통과.

### 4.2 미확인 · 한계

- **실제 DB 미실행** — 운영 Supabase 프로젝트 연결이 없어 006 이 실 DB 에서 도는 것은 확인하지 못했다(`pglast` 파싱 + AST 대조만). 적용 후 `[검증 SQL]` ①~⑦ 실행이 필요하다.
- **`device_class` 수집 경로는 이번 범위 밖** — 006 으로 컬럼·CHECK 와 `analytics.ts` 통로(`insertPageView`·`normalizeDeviceClass`)만 준비했다. User-Agent 헤더를 받아 4값으로 분류하는 `/api/events/pageview` 라우트는 아직 없다(허용 영역 밖). 그 라우트가 생길 때 서버에서만 UA 를 분류하고 원문은 저장하지 않는다.
- **PR #307(168-A) 과 `route.ts` 파일 교집합** — #307 이 레이트 리밋·보안 헤더를 같은 `route.ts` 에 넣는다. 이 PR 은 기준 `d6fb7c82` 를 그대로 둔 채 173-A 변경만 얹었으므로, 병합 순서가 어느 쪽이든 텍스트 충돌(import·POST 시작부)이 날 수 있어 병합 담당자가 두 변경을 함께 결합해야 한다.
- 참고: 기준선에서 원래 실패하던 `tests/113a` 2건(localStorage 키 수·네트워크 fetch 수)은 이 PR 과 무관하며 그대로다.
