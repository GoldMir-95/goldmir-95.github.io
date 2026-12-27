# 150-A — NEXA 실서비스 런칭 최종 런북 · 1차 KPI · Feature Flag(`ugc_enabled_games`) 격리

> 150-A · 2026-12-26 KST · Pickle · Issue #32
> 기준 `source` `7fa6f39` → 작업 브랜치 `feat/150a-launch-runbook-and-flags` (**Draft PR · 병합·운영 배포 없음**)
> 산출물(신규 4파일 · 기존 파일 수정 0 · `dist/**` 미커밋):
> - `docs/150a-launch-runbook.md` — 이 런북
> - `docs/templates/150a-missions-sheet-10col.tsv` — Google Sheets `missions` 10열 복붙 템플릿 (실제 52행)
> - `nextjs-app/src/lib/feature-flags.ts` — 1차 KPI · Feature Flag(`ugc_enabled_games`) 단일 판정/차단 헬퍼
> - `tests/150a/test_150a_launch_and_flags.py` — 검증 테스트
>
> **이 PR 은 실제 외부 연결을 하지 않았다.** Google Sheets 생성·공유 0 · Supabase 적용 0 · Vercel 프로젝트/도메인/DNS 변경 0 · 환경변수 값 입력 0.
> 계정 로그인·승인이 필요한 일은 **§6 사용자 몫 체크리스트**에 분리했고, AI·개발 몫은 §6-B 에 적었다.

---

## 0. 핵심 요약 5줄

1. **운영 런북 확정** — Google Sheets `missions` 10열 복붙 템플릿(52행 · `validate_missions_sheet.py` 로더·직렬화 규칙 그대로) · Supabase `001_init_production.sql` 적용 순서와 RLS 검증 SQL 체크리스트 · Vercel 환경변수(Production/Preview/Development) · 독립 도메인/Cloudflare DNS · **즉시 롤백 절차**를 한 문서로 고정했다.
2. **Feature Flag 격리 계약** — `nextjs-app/src/lib/feature-flags.ts` 에 `ugc_enabled_games`(환경변수/DB, **기본값 전부 비활성 `[]`**)와 단일 판정/차단 헬퍼 `getFeatureGateStatus` · `isUgcEnabledForGame` · `assertUgcFeatureEnabled` 를 구현했다. 외부 의존성 0(Next.js·Supabase import 없음).
3. **선택 오픈 조건** — `첫 검색 브라우저 >= 200 AND 14일 KST 재검색률 >= 15.0%`(143-A 경계 그대로 199 FAIL/200 PASS · 14.9 FAIL/15.0 PASS · 측정 없음 `PENDING_DATA`) **그리고** `ugc_enabled_games` 목록에 선택된 게임만 `tips`(PR #262) · `lfg`/`profile`(PR #265) · `overlay`(PR #264, `tft`·`lol`·`silver-palace` 만) 이 열린다.
4. **기본은 항상 닫힘(fail closed)** — 환경변수 미설정 → `[]`, KPI 미제공 → `PENDING_DATA`, 잘못된 slug → `invalid_game`, 차단 오류는 `UgcFeatureDisabledError`(status 404)로 라우트에서 비밀·수치 없이 응답한다.
5. **사용자 몫 분리** — Google Cloud/Sheets 공유 · Supabase 프로젝트/마이그레이션 · Vercel 프로젝트/env 값 입력 · 도메인/Cloudflare DNS · PR 병합·운영 배포 승인 · KPI PASS 뒤 플래그 켜기(운영자 결정)는 모두 §6 에 체크박스로 분리했다.

**충돌 회피**: 기존 `site/**`·`data/**`·`scripts/build.py`·`CHANGELOG.md`·`HANDOFF.md` 수정 0, 신규 파일 4개만 · 새 `*.sql` 0개(`supabase/` 3개 그대로) · `nextjs-app/src/lib/feature-flags.ts` 는 PR #261·#264·#265·149-A 어느 파일과도 경로가 겹치지 않는다.

---

## 1. 전제와 기준 산출물

| 구분 | 현재 상태 (기준 `source` `7fa6f39` + 열린 Draft PR) |
|---|---|
| 정적 사이트 (현재 운영) | GitHub Pages · `https://goldmir-95.github.io` (`config.json site_origin`) · `source` push 시 Actions 배포 |
| 실서비스 Next.js 앱 | 149-A(`nextjs-app/` 백엔드·설정·API·SEO) + 149-B(`components/`·페이지) 조립 중 — 이 PR 은 파일을 수정하지 않는다 |
| 시트 어댑터 | PR #261(141-A) `packages/nexa-next-migration/src/sheets/**` → 149-A 가 `nextjs-app/` 으로 통합. `missions` 는 10열 + 확장 3열 = **13열**, 기본 범위 `missions!A1:M` |
| 1차 KPI 판정기 · 한줄 팁 UGC | PR #262(143-A) `scripts/evaluate_kpi_gate.py` · `supabase/migrations/143a_ugc_tips.sql` · `scripts/ugc_moderation_guard.py` |
| LFG · 프로필 | PR #265(144-A) `nextjs-app/src/app/api/lfg/**` · `profile/sync` · `nextjs-app/src/lib/lfg/safety.ts` · `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` |
| 오버레이 경량 API | PR #264(146-A) `nextjs-app/src/app/api/overlay/v1/[game]/route.ts` · `nextjs-app/src/lib/overlay.ts` |
| Supabase 마이그레이션 | 149-A `nextjs-app/supabase/migrations/001_init_production.sql` (수집 테이블 + RLS) · 122-A `supabase/schema.sql`(제안 정본) · 143-A `143a_ugc_tips.sql` · 144-A `003_lfg_and_profiles.sql` |

- 이 런북의 SQL·명령은 **쓰기 전에 실제 파일을 열어 확인**하고 실행한다. 149-A 가 만든 `001_init_production.sql` 의 테이블명(`search_events` + 페이지 조회 테이블 — 122-A 정본은 `page_events`, 149-A 지시서 표기는 `page_views`)에 따라 이름을 치환한다. §3 의 검증 SQL 은 이름을 하드코딩하지 않아 어느 쪽이어도 그대로 쓸 수 있다.
- PR 번호·파일 경로는 2026-12-26 KST 시점 열린 Draft PR 기준이다. 병합 순서가 바뀌면 해당 PR 의 최종 경로를 따른다.

---

## 2. Google Sheets `missions` 10열 복붙 템플릿

### 2.1 템플릿 파일 — `docs/templates/150a-missions-sheet-10col.tsv`

- **1행 = 헤더(10열, 순서 고정)**, 2행~53행 = 실제 실버 팰리스 `data/game-data/silver-palace/missions.json` 52행(`published` 52 · `draft` 0)을 `scripts/validate_missions_sheet.py` 의 `to_sheet_row()` 직렬화 규칙으로 변환한 값이다. 지어낸 행·수치 0.
- 열 순서 단일 출처: `scripts/validate_missions_sheet.py` `SHEET_COLUMNS` (109-A 운영팩 10열).

| # | 열 | 필수 | 셀 규칙 |
|---:|---|---|---|
| 1 | `status` | 필수 | `published` \| `draft` — 공개 노출은 `published` 만 |
| 2 | `slug` | 필수 | `^[a-z0-9]+(-[a-z0-9]+)*$` · 시트 전체(초안 포함) 중복 금지 |
| 3 | `title` | 필수 | 비어 있지 않은 문자열 |
| 4 | `aliases` | 옵션 | `\|` 구분 · 값 안의 `\`·`\|`·줄바꿈은 `\\`·`\\\|`·`\n` 이스케이프 |
| 5 | `next_action` | 필수 | 비어 있지 않은 문자열 |
| 6 | `location_or_requirement` | 필수 | 비어 있지 않은 문자열 |
| 7 | `steps` | 필수 | 실제 줄바꿈(`\n`) 구분 · 1개 이상 · 값 안의 `\`·줄바꿈은 `\\`·`\n` 이스케이프 |
| 8 | `game_version` | 필수 | 비어 있지 않은 문자열 |
| 9 | `verified_at` | 필수 | `YYYY-MM-DD` 실제 달력 날짜 |
| 10 | `source_url` | 옵션 | 있으면 `http(s)://` URL(공백 금지) |

- TSV 인용: `steps` 처럼 줄바꿈이 든 셀은 큰따옴표로 감쌌다(RFC 4180 TSV). Google Sheets 에 붙여넣으면 한 셀 안의 줄바꿈으로 들어간다. 스프레드시트에서 직접 열 때는 **파일 → 가져오기 → 업로드 → 탭 교체/새 시트** 후 구분자를 `탭`으로 고른다.
- 붙여넣기 확인: 시트 탭 이름을 `missions` 로 두고 `A1` 선택 → 파일 전체 내용을 복사·붙여넣기 → `A1:J53` 53줄 · 헤더 10열 · `steps` 셀이 여러 줄인지 확인.

### 2.2 ⚠️ 확장 3열(`category`·`tip`·`likes`) — 시트 어댑터가 요구한다

> **정정(156-A → 158-A 통합)**: 확장 3열은 10열(`A:J`) 바로 뒤 **`K1:M1`** 이다 — 시트 어댑터 기본 조회 범위가 `missions!A1:M`(13열)이고 `nextjs-app/src/lib/sheets.ts` `parseSheet` 가 중간 빈 헤더를 구조 오류로 막으므로, 확장 열을 `M` 열부터 두면 `K·L` 이 빈 헤더가 되어 공개 목록이 비워진다(fail closed).

141-A/149-A 시트 어댑터의 `MISSIONS_REQUIRED_COLUMNS` 는 공통 8필수 + **`category`** 이고 기본 조회 범위는 `missions!A1:M`(13열)이다. 즉 10열만 붙여넣고 끝내면 헤더 구조 검사에서 `필수 헤더 누락: category` 로 **공개 목록이 비어 버린다(fail closed)**.

1. `A1:J53` 10열을 먼저 붙여넣는다(위 템플릿).
2. `K1:M1` 에 헤더 `category`, `tip`, `likes` 를 적는다.
3. **부록 A(§7.1)** 의 3열 TSV(헤더 포함 53줄)를 복사해 `K1` 에 붙여넣는다 — 10열 템플릿과 **같은 행 순서**라 `K2:M53` 이 그대로 대응한다.
4. `A1:M53` 53줄 · 13열이 됐는지 확인한다. `A1:J53` 과 부록 A 는 같은 `missions.json` 에서 같은 순서로 뽑았으므로 이어 붙이면 정적 JSON 13필드와 완전히 같은 행이 된다.

- `python3 scripts/validate_missions_sheet.py` 로 로컬 정적 JSON 이 계속 문제 0인지 먼저 확인한다(템플릿은 그 데이터의 사본이다).
- 확장 열을 쓰지 않는 소비자는 `A:J` 10열만 읽어도 된다. 반대로 시트에서 행을 추가·수정할 때는 `category` 를 반드시 채운다.
- 값 변경은 편집 즉시 ISR `revalidate = 300`(최대 5분) 안에 반영된다. 급히 막아야 하면 해당 행 `status` 를 `draft` 로 바꾼다(초안은 공개 목록에서 제외).

### 2.3 서비스 계정 공유 (사용자 로그인 필요)

- Google Cloud Console → 서비스 계정 생성 → JSON 키 발급 → **Google Sheets API** 활성화.
- 스프레드시트 **공유 → 서비스 계정 이메일(`client_email`) 보기 권한** 추가. 편집 권한은 주지 않는다.
- Vercel env 에 `GOOGLE_SERVICE_ACCOUNT_EMAIL` · `GOOGLE_PRIVATE_KEY`(또는 파일 경로 `GOOGLE_APPLICATION_CREDENTIALS`) · `NEXA_MISSIONS_SHEET_ID` 를 넣는다(§4.2). 시트 ID 는 문서 주소 `/spreadsheets/d/<ID>/` 부분이다.
- 실연결 확인: 시트에서 아무 행의 `title` 을 고쳐 5분 안에 사이트에 반영되는지 · 잘못된 헤더(예: `category` 삭제)를 넣었을 때 공개 목록이 비고 `stale_cache_fallback`/`cold_start_upstream_failure` 로그가 찍히는지 · 헤더를 원복하면 복구되는지.

---

## 3. Supabase `001_init_production.sql` 적용 · RLS 검증 SQL 체크리스트

### 3.1 적용 전 확인

- [ ] `nextjs-app/supabase/migrations/001_init_production.sql` 파일이 병합된 `source` 에 있고, **운영 Supabase 프로젝트**가 1개만 선택돼 있는지 확인(Development/Preview 와 운영 프로젝트 분리 권장).
- [ ] `001_init_production.sql` 은 idempotent(`create table if not exists`·`create index if not exists`·`create or replace function`·`drop trigger if exists`·`drop policy if exists`)인지 읽어서 확인한다.
- [ ] 적용 전 백업: Supabase Dashboard → Database → Backups(또는 `pg_dump`) 로 현재 상태를 보관한다(첫 적용이면 빈 DB).
- [ ] 선택 기능 스키마는 해당 PR 이 병합된 뒤에만 함께 적용한다: `supabase/migrations/143a_ugc_tips.sql`(PR #262, 한줄 팁 UGC·`game_tip_features`) · `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql`(PR #265, LFG·프로필).
- [ ] `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `SUPABASE_SERVICE_ROLE_KEY` 는 Supabase Dashboard → Project Settings → API 에서 복사해 Vercel env 에만 넣는다(문서·커밋·로그 금지). `SUPABASE_ACCESS_TOKEN`·`SUPABASE_DB_PASSWORD`·`SUPABASE_PROJECT_REF` 는 로컬 일회용이며 Vercel env 에 넣지 않는다.

### 3.2 적용 순서 (하나씩, 오류 0 확인 뒤 다음)

| 순서 | 대상 | 방법 (택 1) | 기대 |
|---:|---|---|---|
| 1 | `nextjs-app/supabase/migrations/001_init_production.sql` | Supabase Dashboard → SQL Editor 에 파일 전체 붙여넣고 Run **또는** `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f nextjs-app/supabase/migrations/001_init_production.sql` | 오류 0 · 수집 테이블 생성 |
| 2 | §3.3 ①~⑧ 검증 SQL | SQL Editor / `psql` | 전 항목 기대값 일치 |
| 3 | §3.3 ⑨ `service_role` 스모크 (`is_test = true`) · ⑩ 리포트 스모크 | SQL Editor | 테스트 행 잔존 0 · 리포트 오류 0 |
| 4 | (병합 후) `supabase/migrations/143a_ugc_tips.sql` → `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | 같은 방법 | 오류 0 · `game_tip_features` 전 행 `feature_enabled = false` · `game_tips` 0행 |
| 5 | §3.3 ⑪ 구현 상태 확인 | SQL Editor | `feature_enabled = true` 행 0 · `ugc_enabled_games` 비어 있음 |

- `psql` 접속 문자열은 일회용 셸 변수/비밀번호 프롬프트로만 다루고, 명령 기록·스크린샷·PR·채팅에 남기지 않는다. `-v ON_ERROR_STOP=1` 필수.
- `$1::date` 바인딩을 쓰는 `supabase/analytics_reports_5.sql` 등 읽기 전용 리포트는 SQL Editor 처럼 바인딩이 없는 곳에서 `date '2026-12-26'` 같은 리터럴로 치환해 실행한다(파일에 쓰기 구문은 없다).

### 3.3 RLS 검증 SQL 체크리스트

전부 **읽기 전용 SELECT** 이며, ⑧⑨ 만 `set role` 로 차단·허용을 실제 시도한다. `001_init_production.sql` 의 테이블 이름이 무엇이든 `public` 스키마 전체를 검사하도록 썼다.

**① 테이블 RLS 활성 — 모든 `public` 테이블 `rls_enabled = true` (최소 `search_events` 와 페이지 조회 테이블 존재)**

```sql
select c.relname as table_name,
       c.relrowsecurity as rls_enabled,
       c.relforcerowsecurity as force_rls
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relkind = 'r'
order by c.relname;
```

- [ ] 행이 1개 이상이고 **`rls_enabled = false` 인 행 0건**. `search_events` 와 페이지 조회 테이블(`page_views` 또는 `page_events`)이 목록에 있다.

**② 정책 — 공개(`anon`/`authenticated`) 허용(permissive) 정책 0건 · RESTRICTIVE `false` 거부 정책 존재**

```sql
select tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies
where schemaname = 'public'
order by tablename, policyname;
```

- [ ] `permissive = 'PERMISSIVE'` 이면서 `roles` 에 `anon`·`authenticated`·`public` 이 하나라도 들어간 행 **0건**.
- [ ] 수집 테이블마다 `permissive = 'RESTRICTIVE'` · `cmd = 'ALL'` · `qual = 'false'` · `with_check = 'false'` 정책이 1건 이상(122-A 이름 예: `search_events_deny_public`, `page_events_deny_public`).

**③ 테이블 권한 — `anon`·`authenticated` 의 select/insert/update/delete 가 모두 `false`**

```sql
select t.tablename as table_name, r.role,
       has_table_privilege(r.role, format('public.%I', t.tablename), 'select') as can_select,
       has_table_privilege(r.role, format('public.%I', t.tablename), 'insert') as can_insert,
       has_table_privilege(r.role, format('public.%I', t.tablename), 'update') as can_update,
       has_table_privilege(r.role, format('public.%I', t.tablename), 'delete') as can_delete
from pg_tables t
cross join (values ('anon'), ('authenticated')) as r(role)
where t.schemaname = 'public'
order by 1, 2;
```

- [ ] `can_select`·`can_insert`·`can_update`·`can_delete` 전부 `false` (한 행도 `true` 없음).

**④ `service_role` 권한 — 수집 테이블 insert 허용 · 페이지 조회 테이블은 append-only(update/delete `false`)**

```sql
select t.tablename as table_name,
       has_table_privilege('service_role', format('public.%I', t.tablename), 'select') as can_select,
       has_table_privilege('service_role', format('public.%I', t.tablename), 'insert') as can_insert,
       has_table_privilege('service_role', format('public.%I', t.tablename), 'update') as can_update,
       has_table_privilege('service_role', format('public.%I', t.tablename), 'delete') as can_delete
from pg_tables t
where t.schemaname = 'public'
order by 1;
```

- [ ] `search_events`: `can_insert = true`(122-A 계약은 select/insert/update/delete 모두 `true`).
- [ ] 페이지 조회 테이블(`page_views`/`page_events`): `can_select = true` · `can_insert = true` · `can_update = false` · `can_delete = false` (append-only).
- [ ] `service_role` 이 아닌 다른 역할에 수집 테이블 INSERT 권한이 없어야 한다(⑤·⑥ 과 함께 확인).

**⑤ 시퀀스 권한 — `anon`·`authenticated` 는 usage/select `false`, `service_role` 은 `true`**

```sql
select s.sequencename as sequence_name, r.role,
       has_sequence_privilege(r.role, format('public.%I', s.sequencename), 'usage') as can_usage,
       has_sequence_privilege(r.role, format('public.%I', s.sequencename), 'select') as can_select
from pg_sequences s
cross join (values ('anon'), ('authenticated'), ('service_role')) as r(role)
where s.schemaname = 'public'
order by 1, 2;
```

- [ ] `anon`·`authenticated` 행 전부 `false` · `service_role` 행 전부 `true` (시퀀스가 없는 테이블은 해당 없음).

**⑥ 유효 권한(grantee) — `anon`·`authenticated`·`PUBLIC` 행 0건, `service_role` 만**

```sql
select table_name, grantee, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and grantee in ('anon', 'authenticated', 'PUBLIC', 'service_role')
order by table_name, grantee, privilege_type;
```

- [ ] `grantee` 에 `anon`·`authenticated`·`PUBLIC` 이 나오는 행 **0건** · 모든 행이 `service_role`.

**⑦ 트리거 — PII 차단 트리거(있으면) 활성**

```sql
select tgname, tgrelid::regclass as table_name, tgenabled
from pg_trigger
where not tgisinternal
  and tgrelid::regclass::text like 'public.%'
order by tgname;
```

- [ ] `search_events_guard_pii_trg` 가 있다면 `tgenabled = 'O'`. (001 에 PII 가드 트리거가 포함된 경우 기대. 없으면 이 항목은 해당 없음으로 기록한다.)

**⑧ 공개 접근 차단(수동) — `anon`·`authenticated` 로 SELECT/INSERT 시도 → `ERROR: permission denied`**

```sql
set role anon;
select count(*) from public.search_events;
reset role;

set role authenticated;
select count(*) from public.search_events;
reset role;
```

- [ ] 두 SELECT 모두 **권한 오류(SQLSTATE 42501)**. 오류가 아니라 `0` 이 나오면 RLS 는 막았지만 grant 가 남아 있다는 뜻이므로 ③·⑥ 을 다시 확인한다.
- [ ] (선택) `set role anon;` 뒤 페이지 조회 테이블에 `insert` 시도도 `permission denied` 인지 확인.

**⑨ `service_role` 스모크 — `is_test = true` 테스트 행 1건 삽입 후 즉시 삭제(집계 제외 플래그)**

```sql
insert into public.search_events (session_id, query_norm, results, lang, is_test)
values (gen_random_uuid(), '150a-rls-check', -1, 'ko', true)
returning id;

select id, is_test from public.search_events where query_norm = '150a-rls-check';

delete from public.search_events where query_norm = '150a-rls-check' and is_test = true;
```

- [ ] 1행 삽입 · `is_test = true` 확인 · 삭제 후 `select count(*) ... where query_norm = '150a-rls-check'` = 0. (`001` 의 열 이름이 다르면 그 파일의 `insert` 예시대로 바꾼다.)
- [ ] 이 스모크는 SQL Editor(서비스 권한 세션)에서 실행한다 — 브라우저에서 `anon` 키로 직접 호출 0건.

**⑩ 리포트 스모크 — 읽기 전용 리포트가 오류 0으로 반환**

```sql
-- supabase/analytics_reports_5.sql 의 $1::date 를 date '2026-12-26' 로 치환해 실행 (①~⑤)
select date '2026-12-26' as report_date;
```

- [ ] 일별 리포트 14행(빈 날 0 포함) · 나머지 리포트 오류 0.

**⑪ 기능 플래그 기본 닫힘 확인 (143-A 테이블이 있을 때)**

```sql
select game_slug, feature_enabled, kpi_decision
from public.game_tip_features
where feature_enabled = true;
```

- [ ] **0행** — 런칭 시점에는 모든 게임의 `feature_enabled` 가 `false` 여야 한다. 켜는 것은 KPI PASS 확인 후 운영자 결정(§5.5).

### 3.4 Supabase 롤백 (즉시 차단)

- 수집 중단: `SUPABASE_SERVICE_ROLE_KEY` 를 Supabase Dashboard → API → Rotate/Reveal 로 **회전**하고 Vercel env 에 새 값을 넣어 재배포한다(이전 키는 즉시 무효). 서버 라우트에서 `service_role` 호출 경로를 끈다.
- 스키마 되돌리기(`drop table`)는 **마지막 수단** — `pg_dump` 백업이 있고 사용자 승인이 있을 때만 한다. 페이지는 Supabase 비의존이라 조회 화면에는 영향이 없고, 수집 로그만 끊긴다.
- `143a`/`003` 신규 테이블은 기능 플래그를 끄면(DOM 노출 0) 함께 잠긴다.

---

## 4. Vercel 환경변수 · 독립 도메인 · Cloudflare DNS · 즉시 롤백

> 독립 도메인은 아직 확정되지 않았다. 아래 `<NEXA_DOMAIN>` 을 실제 도메인으로 치환해 읽는다.
> 현재 운영 정본은 `https://goldmir-95.github.io` 이며, 이 절차는 **사용자 승인 뒤 별도 작업**이다. 구 도메인(GitHub Pages)은 전환 기간에 유지한다(이중 운영 → 롤백 대상).

### 4.1 Vercel 프로젝트 설정

1. Vercel Dashboard → Add New → Project → GitHub 저장소 `GoldMir-95/goldmir-95.github.io` 가져오기.
2. Framework Preset **Next.js** · **Root Directory `nextjs-app`** · Install `npm ci` · Build `next build` · Node.js 20 이상(저장소 `package.json engines`·`.nvmrc` 기준).
3. **Production Branch `source`** — 병합 전 Draft PR 브랜치는 Preview 로만 배포된다(운영 도메인에 붙이지 않는다).
4. Preview 배포는 검색 노출을 막는다: Vercel Deployment Protection 또는 `x-robots-tag: noindex` 확인.
5. Domains → Add Domain → `<NEXA_DOMAIN>` · `www.<NEXA_DOMAIN>` 추가. **DNS 레코드는 Vercel Domains 화면이 안내하는 값이 우선**이다.

### 4.2 환경변수 — Production / Preview / Development

값은 **Vercel Project Settings → Environment Variables**(과 로컬 `.env.local`, 커밋 금지)에만 넣는다. 이름·발급 위치는 141-A `packages/nexa-next-migration/.env.example` · 149-A `nextjs-app/.env.example` 과 같고, 150-A 가 **`ugc_enabled_games`** 를 더한다. `NEXT_PUBLIC_` 접두는 브라우저 번들에 노출되므로 **`NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `NEXT_PUBLIC_SITE_URL` 외에는 붙이지 않는다**.

| 이름 | Production | Preview | Development (`.env.local`) | 비고 |
|---|---|---|---|---|
| `GOOGLE_SERVICE_ACCOUNT_EMAIL` | 필수 | 권장(읽기 전용 시트) | 필수 | 서버 전용 |
| `GOOGLE_PRIVATE_KEY` | 필수 | 권장 | 필수 | 서버 전용 · Vercel 에선 `\n` 이스케이프 |
| `GOOGLE_APPLICATION_CREDENTIALS` | — | — | 로컬 대체(선택) | 키 파일 경로 |
| `NEXA_MISSIONS_SHEET_ID` | 필수 | 권장 | 필수 | 10열+확장 3열 시트 |
| `NEXA_MISSIONS_SHEET_TAB` / `_RANGE` | 선택(기본 `missions` / `missions!A1:M`) | 선택 | 선택 | |
| `NEXA_ANANTA_SHEET_ID` / `_TAB` / `_RANGE` | 필수(무한대 오픈 시) | 선택 | 선택 | `ananta_missions!A1:R` |
| `NEXA_SHEET_CACHE_TTL_SECONDS` / `NEXA_SHEET_FETCH_TIMEOUT_MS` | 선택(기본 300 / 5000) | 선택 | 선택 | |
| `NEXT_PUBLIC_SUPABASE_URL` | 필수 | 필수 | 필수 | 공개 가능 |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 필수 | 필수 | 필수 | 브라우저에서 DB 직접 호출 0(RLS 차단) |
| `SUPABASE_SERVICE_ROLE_KEY` | 필수 | **격리 프로젝트일 때만** | 선택 | 서버 전용 · `NEXT_PUBLIC_` 금지 · 운영 키를 Preview 에 넣지 않는다 |
| `NEXT_PUBLIC_SITE_URL` | `https://<NEXA_DOMAIN>` | Preview URL(또는 도메인) | `http://localhost:3000` | canonical·sitemap |
| `ugc_enabled_games` | **빈 값(기본 `[]`)** → KPI PASS 후 게임별 추가 | **빈 값** | **빈 값** | 서버 전용 · 쉼표 구분 slug · §5 |
| `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ZONE_ID` | 넣지 않음 | 넣지 않음 | 일회용 로컬만 | DNS 작업용 · 런타임 불필요 |
| `SUPABASE_PROJECT_REF` / `SUPABASE_ACCESS_TOKEN` / `SUPABASE_DB_PASSWORD` | **넣지 않음** | **넣지 않음** | 일회용 셸만 | 마이그레이션 전용 |

- **`ugc_enabled_games` 는 이 런칭의 마스터 킬 스위치다** — 빈 문자열이면 "설정됨 = `[]`" 으로 읽어 모든 게임에서 `tips`·`lfg`·`profile`·`overlay` 가 닫힌다(대문자 `UGC_ENABLED_GAMES` 도 별칭으로 읽는다).
- 환경변수 변경은 **새 Deployment 부터** 적용된다. 바꾼 뒤 즉시 반영하려면 Vercel → Deployments → 최신 배포 → Redeploy 하거나 새 커밋을 올린다(Preview 환경에도 같은 이름을 따로 넣어야 한다).

### 4.3 Cloudflare DNS 연결

| 이름 | 유형 | 값 | Proxy | 비고 |
|---|---|---|---|---|
| `www` | CNAME | Vercel 안내값(`cname.vercel-dns.com` 계열) | **DNS only**(회색) 권장 | 프록시(주황)를 쓰면 SSL/TLS `Full (strict)` 필요 |
| `@` (apex) | A | Vercel 안내값(예: `76.76.21.21`) 또는 CNAME flattening | DNS only | **Vercel Domains 화면 표시값 우선** |
| `_vercel` | TXT | Vercel 검증 값 | — | 도메인 소유 검증 요청 시 |

- **전환 24시간 전** Cloudflare 레코드 TTL 을 `60`초(또는 Auto 300초)로 낮춘다. 롤백 전파를 빠르게 하기 위함이다.
- **기존 GitHub Pages 레코드를 지우기 전에 값을 기록해 둔다(롤백용)**: apex A `185.199.108.153` · `185.199.109.153` · `185.199.110.153` · `185.199.111.153`, `www` CNAME `goldmir-95.github.io`.
- 확인: `dig +short <NEXA_DOMAIN>` · `dig +short www.<NEXA_DOMAIN>` · Vercel Domains 인증서 `Valid` · `curl -I https://<NEXA_DOMAIN>/ko/` 200 · `/sitemap.xml` 200 · `/robots.txt` 에 `Disallow: /api/` · 구 도메인 `https://goldmir-95.github.io` 도 200 유지.
- 도메인 전환 뒤 정적 빌드 쪽 갱신(별도 PR·승인): `config.json` `site_origin`, `OWN_HOSTS`, `analytics_reports_5.sql` `own_hosts`, AdSense 사이트 주소, Search Console·네이버 서치어드바이저 소유 확인.

### 4.4 즉시 롤백 절차 (장애 등급별)

**원칙**: 코드·DB 를 되돌리기 전에 **기능 플래그부터 닫는다**(코드 변경 0 · 재배포 1회). 그다음 앱 → 도메인 → 데이터 순서로 확대한다. 어떤 조치든 KST 시각·배포 URL·HEAD SHA·원인을 Issue #32 에 남긴다.

| # | 상황(트리거) | 즉시 조치 (목표 시간) | 확인 |
|---:|---|---|---|
| 1 | UGC·LFG·프로필·오버레이에서 잘못된 콘텐츠/오작동, KPI 미달 게임 노출 | Vercel env `ugc_enabled_games` 에서 해당 게임 삭제(전체면 빈 값) → **Redeploy** (수 분). DB `update public.game_tip_features set feature_enabled = false where game_slug = '<slug>';` (즉시) | `/api/overlay/v1/<game>` 404 · `ugc_feature_disabled` 응답 · 150-B UI 에 해당 게임 한줄 팁·LFG·오버레이 DOM 0건 |
| 2 | Vercel 배포 회귀(500·깨진 페이지·API 오류) | Vercel → Deployments → **직전 정상 배포** → **Instant Rollback** (또는 `vercel rollback <deployment-url>`) (1~2분). 필요 시 `vercel promote <deployment-url>` | Production URL 200 · 주요 라우트 `/ko/`·`/api/health` 200 |
| 3 | 도메인·TLS·전체 다운 (DNS/인증서 문제) | Cloudflare DNS 를 **이전 GitHub Pages 레코드로 복귀**: apex A `185.199.108.153`·`.109.153`·`.110.153`·`.111.153`, `www` CNAME `goldmir-95.github.io`, TTL 60초 (전파는 TTL 내 수 분) | `dig +short <NEXA_DOMAIN>` 가 이전 값 · `https://<NEXA_DOMAIN>` 이 GitHub Pages 응답 200 · Vercel Domains 에서 도메인을 **제거하지 않는다**(재전환 대비) |
| 4 | 시트 데이터 오염·잘못된 행 공개 | Google Sheets **파일 → 버전 기록 → 기록 보기 → 복원** 또는 해당 행 `status = draft` → 최대 300초(ISR) 대기 · 급하면 재배포 | 사이트 목록에서 해당 행/오염 값 사라짐 · `stale_cache_fallback` 로그 0 또는 정상 |
| 5 | Supabase 키 유출 의심·수집 중단 | Supabase 대시보드에서 `service_role` 키 회전 → Vercel env 새 값 + Redeploy, 필요 시 수집 라우트 비활성 | 이전 키 401 · 새 수집 `is_test = false` 행 정상 · 사이트 조회는 영향 없음 |
| 6 | 환경변수·시크릿 값 오류 | Vercel Environment Variables 를 직전 값으로 되돌리고 Redeploy | `/api/health` 환경변수 누락 0 · 오류 로그 0 |

- **롤백 후 검증 체크리스트**: `curl -sI https://<NEXA_DOMAIN>/ko/` 200 · `/robots.txt` 200 · `/sitemap.xml` 200 · `/api/health` 200(비밀값 미노출) · 오버레이 비활성 게임 404 · 브라우저 콘솔 오류 0 · 정적 사이트(GitHub Pages `source`) 무변경 확인.
- **재전환 전에** 원인 불일치가 해소됐는지 확인한다. DNS 전파 대기 중 Vercel 도메인 설정은 그대로 둔다.
- 이 절차는 문서화만 한 상태다 — 실제 롤백 실행·소요 시간 실측은 하지 않았다(운영 승인 뒤 첫 전환 때 확인).

---

## 5. 1차 KPI · Feature Flag(`ugc_enabled_games`) 격리 계약

구현: `nextjs-app/src/lib/feature-flags.ts` (외부 의존성 0 · 서버 전용 · `NEXT_PUBLIC_` 사용 0 · 기본값 항상 닫힘).

### 5.1 1차 검증 KPI (143-A 와 같은 임계치·경계)

| metric | 임계치 | 연산자 | 경계 (검증됨) |
|---|---:|---|---|
| 첫 검색 브라우저 (`firstSearchBrowsers`) | 200 | `>=` | **199 FAIL / 200 PASS** |
| 14일 KST 재검색률 (`researchRate14dPct`) | 15.0% | `>=` | **14.9 FAIL / 15.0 PASS** |
| 측정 창 | `[D-13 00:00 KST, D+1 00:00 KST)` — 14개 KST 달력일 | — | `KPI_WINDOW_DAYS = 14`, `KPI_TIMEZONE = "Asia/Seoul"` |
| 측정값 없음 · 비수치 · NaN/Inf · 비율 0~100 밖 | `PENDING_DATA` (차단) | — | 가짜 수치로 PASS 하지 않는다 |

- `evaluateGameKpi(input)` 은 143-A `evaluate_kpi_gate.py` 의 리포트 항목(`kpis.first_search_browsers.value`, `kpis.research_rate_14d_pct.value`, `decision`)과 평면 측정값(`firstSearchBrowsers`, `researchRate14dPct`, snake_case 허용) 둘 다 받는다.
- 수치는 이 함수가 다시 계산하며, 143-A `decision` 이 더 보수적이면(`FAIL`/`PENDING_DATA`) 그쪽을 따른다. `ugc_open_eligible: false` 인데 수치가 PASS 면 `PENDING_DATA` 로 내려 닫는다.
- 실측 수치가 없으면 기본은 전 게임 `PENDING_DATA` 이다.

### 5.2 `ugc_enabled_games` — 선택 목록 (기본 `[]`)

| 항목 | 내용 |
|---|---|
| 이름 | 환경변수 `ugc_enabled_games` (별칭 `UGC_ENABLED_GAMES`) · 서버 전용 |
| 형식 | 쉼표 구분 게임 slug. 예: `ugc_enabled_games=tft,lol` — trim·소문자·`^[a-z0-9]+(-[a-z0-9]+)*$` 외 값은 버림 · 중복 제거 · 정렬 |
| 기본값 | **미설정 = `[]` → 전부 비활성.** 빈 문자열(`ugc_enabled_games=`)도 "설정됨 = `[]`"(킬 스위치) |
| DB 기반 | `dbEnabledGames`: `select game_slug from public.game_tip_features where feature_enabled = true` 결과를 그대로 넘긴다 |
| 우선순위 | 명시 `enabledGames`(최우선 킬 스위치) > 환경변수 > `dbEnabledGames` > 없음(`[]`) |
| 게임 정규화 | `normalizeGameSlug()` — `" TFT "` → `tft`, `"tft/extra"`·`""` → `invalid_game` |

`game_tip_features` 의 CHECK(`not feature_enabled or kpi_decision = 'PASS'`, 143-A)가 DB 단에서 KPI 미달 게임을 막지만, 헬퍼는 **다시 KPI 를 계산해** 이중으로 막는다.

### 5.3 판정식과 공개 API

```
enabled(game, feature)
  = feature ∈ {tips, lfg, profile, overlay}
    AND (feature ≠ overlay OR game ∈ {tft, lol, silver-palace})
    AND game ∈ ugc_enabled_games (env 또는 DB)
    AND evaluateGameKpi(game).decision === "PASS"
```

| export | 역할 | 반환 |
|---|---|---|
| `getFeatureGateStatus(game, options?)` | 게임×기능 게이트 상태 + 사유(`reason`) | `{ feature, game, enabled, flagListed, flagSource, kpiDecision, kpi, reason }` |
| `isUgcEnabledForGame(game, options?)` | 불리언 판정 (`getFeatureGateStatus().enabled` 와 항상 같음) | `boolean` |
| `assertUgcFeatureEnabled(game, options?)` | 열림이면 상태 반환 · 닫힘이면 **`UgcFeatureDisabledError` (status 404, code `ugc_feature_disabled`)** throw | `FeatureGateStatus` / throw |
| `ugcDisabledResponseBody(gate)` | 차단 응답 본문 — 비밀·KPI 수치 미포함 | `{ ok:false, error, code, feature, game, reason }` |
| `getEnabledGames(options?)` | 현재 열린 게임 목록(정렬) — 150-B UI 가 비활성 게임 DOM 0건 판단에 사용 | `string[]` |
| `evaluateGameKpi(input)` | 1차 KPI 2종 게이트 재계산 | `{ firstSearchBrowsers, researchRate14dPct, firstSearchBrowsersPass, researchRatePass, decision }` |
| `kpiByGameFromReport(report)` | 143-A 리포트 JSON(`games`) → `kpiByGame` | `Record<string, GameKpiInput>` |
| `parseUgcEnabledGames(raw)` · `readUgcEnabledGames(env?)` · `resolveUgcEnabledGames(options?)` · `normalizeGameSlug(value)` | 목록 정규화·읽기 | — |

`FeatureGateOptions`: `{ feature?, env?, enabledGames?, dbEnabledGames?, kpiByGame?, kpiReport? }` — `feature` 기본 `"tips"`, `env` 기본 `process.env`, `kpiByGame` 은 `kpiByGameFromReport(kpiReport)` 로 변환 가능.

**`reason` 우선순위**: `unknown_feature` > `invalid_game` > `feature_unsupported` > `flag_disabled` > `kpi_fail` > `kpi_pending` > `enabled`.

### 5.4 기능별 연결 계약 (PR #262 · #265 · #264)

| 기능 | 연결 PR | 대상 게임 | 연결 지점 (라우트 진입부) |
|---|---|---|---|
| `tips` (한줄 팁 UGC) | #262 (143-A) | 모든 게임 | 팁 작성·조회 API/서버 컴포넌트 — `assertUgcFeatureEnabled(game, { feature: "tips", kpiByGame })` · UI 는 `getEnabledGames({ feature: "tips", kpiByGame })` 에 없으면 DOM 0건 |
| `lfg` (목적 기반 파티) | #265 (144-A) | 모든 게임 | `/api/lfg` GET `game` 쿼리 · POST `body.gameSlug` → `assertUgcFeatureEnabled(game, { feature: "lfg", kpiByGame })` |
| `profile` (게이머 프로필) | #265 (144-A) | 모든 게임 | `/api/profile/sync` — `pinnedGame` 기준 게이트 + `favoriteGames` 는 `getEnabledGames({ feature: "profile", kpiByGame })` 로 필터 |
| `overlay` (경량 오버레이 API) | #264 (146-A) | `tft` · `lol` · `silver-palace` 만 | `/api/overlay/v1/[game]/route.ts` — `isOverlayGame(game)`(404) 다음 줄에 게이트(비활성도 404, `Cache-Control: no-store`) |

> 이 PR 은 위 PR 들의 파일을 수정하지 않는다(파일 충돌 금지). 병합 순서에 따라 각 라우트 진입부에 아래 3~4줄을 연결하면 계약이 완성된다 — 이 PR 의 테스트가 헬퍼 쪽 계약(기본 비활성·경계·차단 오류)을 검증한다.

```ts
// 예 1) 오버레이 라우트 (PR #264)
import {
  getFeatureGateStatus,
  ugcDisabledResponseBody,
} from "@/lib/feature-flags";

const gate = getFeatureGateStatus(game, { feature: "overlay", kpiByGame });
if (!gate.enabled) {
  return Response.json(ugcDisabledResponseBody(gate), {
    status: 404,
    headers: { "Cache-Control": "no-store" },
  });
}
```

```ts
// 예 2) LFG·프로필 라우트 (PR #265) — try/catch 로 404 차단
import {
  UgcFeatureDisabledError,
  assertUgcFeatureEnabled,
  ugcDisabledResponseBody,
} from "@/lib/feature-flags";

try {
  assertUgcFeatureEnabled(gameSlug, { feature: "lfg", kpiByGame });
} catch (error) {
  if (error instanceof UgcFeatureDisabledError) {
    return NextResponse.json(ugcDisabledResponseBody(error.gate), { status: error.status });
  }
  throw error;
}
```

- `kpiByGame` 준비: `python3 scripts/evaluate_kpi_gate.py --format json --out reports/150a-kpi-gate.json`(143-A) 결과를 `kpiByGameFromReport(report)` 로 넘기거나 `kpiReport` 옵션에 그대로 넘긴다. **런칭 시점에는 이 값을 넘기지 않아도 전부 닫혀 있다**(`PENDING_DATA`). 값 로더 배선은 149-A/150-B 후속이다.
- 차단 응답은 **404** 이고 `Cache-Control: no-store` — 미오픈 기능의 존재·KPI 수치를 노출하지 않는다.

### 5.5 게임별 오픈·닫기 절차 (운영자)

1. 143-A 판정기로 기준일 D 리포트를 만든다 → 게임이 `PASS` 인지 확인한다(첫 검색 브라우저 ≥ 200 **그리고** 14일 KST 재검색률 ≥ 15.0%).
2. `ugc_enabled_games` 에 그 게임 slug 를 추가한다(예: `tft,silver-palace`) **또는** DB `update public.game_tip_features set feature_enabled = true, kpi_decision = 'PASS' where game_slug = '<slug>';`(143-A CHECK 로 PASS 만 가능).
3. Redeploy 후 확인: 해당 게임만 오버레이 200·팁 노출, 나머지 게임 404·DOM 0건. `getFeatureGateStatus` 로그/진단에 `reason=enabled`.
4. 모니터링 중 문제가 생기면 1단계(목록에서 제거 → Redeploy)로 즉시 닫는다.
- **오픈 결정은 자동이 아니다** — KPI PASS 는 후보 조건이고 실제 오픈은 운영자(사용자)가 판단한다. 실측 데이터가 없으면 아무 게임도 열지 않는다.

---

## 6. 사용자 몫 체크리스트 (실제 외부 계정·승인 필요)

> 아래는 계정 소유자 로그인·결제·승인·도메인 권한이 있어야만 할 수 있는 일이다. AI 는 대신 로그인하지 않는다.

### 6-A. 사용자(계정 소유자) 몫

- [ ] **Google Cloud**: 프로젝트 선택/생성 → Google Sheets API 활성화 → 서비스 계정 생성 → JSON 키 발급 → (키는 비밀번호 관리자·Vercel 에만 보관)
- [ ] **Google Sheets**: 새 스프레드시트 생성 → 탭 `missions` → §2.1 10열 TSV 붙여넣기 → §7.1 확장 3열(`K:M`) 붙여넣기 → 서비스 계정 이메일에 **보기 전용** 공유 → 시트 ID 확보
- [ ] **Supabase**: 프로젝트 생성(리전·요금제·보존 기간 결정 — 예: Northeast Asia 서울) → API 키(URL·anon·service_role) 확보 → §3.2 순서대로 마이그레이션 적용 → §3.3 RLS 검증 실행·증적 보관
- [ ] **Vercel**: GitHub 계정 연동·프로젝트 생성(`nextjs-app` 루트) → §4.2 환경변수 **값**을 Production/Preview/Development 에 입력(`ugc_enabled_games` 는 빈 값) → Preview 배포 확인
- [ ] **도메인·Cloudflare**: 도메인 구입/이전 → Cloudflare zone 추가·네임서버 위임 → 전환 24시간 전 TTL 60초 → §4.3 레코드 입력(기존 GitHub Pages 값 기록) → Vercel Domains 에 도메인 추가·인증서 Valid 확인
- [ ] **SEO·광고**: 새 도메인 기준 Search Console · 네이버 서치어드바이저 소유 확인 · AdSense 사이트 주소 갱신(별도 PR 의 `config.json`·`own_hosts` 반영 승인)
- [ ] **PR 병합·운영 배포 승인**: #261(141-A) · #262(143-A) · #264(146-A) · #265(144-A) · 149-A · 149-B · 150-A … 병합 순서와 운영 배포는 **별도 명시 승인** 후에만 한다(이 PR 은 Draft 유지).
- [ ] **기능 오픈 승인**: KPI `PASS` 리포트 확인 후 `ugc_enabled_games` 에 넣을 게임을 결정한다(기본은 전부 닫힘).
- [ ] **롤백 권한 확인**: Vercel Rollback·Cloudflare DNS·Supabase 키 회전 권한이 본인 계정에 있는지 확인.

### 6-B. AI·개발 몫 (이번 PR 이후)

- [x] 150-A: 이 런북 · 10열 템플릿 · `feature-flags.ts` · `tests/150a` (Draft PR)
- [ ] 149-A/B/C: `nextjs-app/` 조립 · `001_init_production.sql` · `next build` 통과
- [ ] 150-B: 한줄 팁·LFG·오버레이 비활성 게임 DOM 0건 · OG·제보 모달 마감
- [ ] 150-C: 실배포 기준 깨진 링크 0 · CWV/GA4 게이트
- [ ] 병합 후 후속: 각 라우트에 §5.4 연결 코드 반영 · `kpiByGame` 로더 배선 · 실측 KPI 리포트 발행

---

## 7. 부록

### 7.1 확장 3열(`category`·`tip`·`likes`) — `K1` 에 붙여넣기 (10열 템플릿과 같은 행 순서, 헤더 포함 53줄)

```tsv
category	tip	likes
자물쇠	금고 코드는 화면에 숫자로 표시되지 않습니다. 메모를 읽지 않고 코드를 먼저 넣으면 진행이 막힙니다.	0
자물쇠	튜토리얼 보스는 패링·스턴·처형 루프를 익히는 구간입니다. 게이지가 일반 보스의 절반이라 한 번 익히면 빨리 끝납니다.	0
단서	현장 조사는 강조 표시만 따라가면 카운터가 채워집니다. 단서를 다 모으기 전에 다음 구역으로 넘어가면 다시 돌아와야 합니다.	0
단서	가설은 셋입니다 — 주인이 거짓말했다 / 열쇠가 복제됐다 / 은이 액체였다. 시작점을 먼저 다 이은 뒤에 골라야 합니다.	0
단서	원자로 잔여물은 리빌러 없이는 보이지 않습니다. 조사 지점이 남아 있는데 진행이 안 되면 리빌러로 다시 훑어보세요.	0
단서	추론 선택지에서 죄를 단정하는 쪽을 고르면 사건 결론이 달라집니다. 노트북은 사무소를 나가기 전에 책상 위에서 확인해야 합니다.	0
단서	재추론은 첫 사용이 무료입니다. 단서를 다 모으지 않고 판을 열면 진엔딩이 막힙니다.	0
전투	이 보스의 스턴 게이지는 4,000으로 일반 보스(8,000)의 절반입니다. 패링만 익혀도 7회 경직으로 처형이 열립니다.	0
전투	저항·게이지 수치는 커뮤니티 DB(CBT2 관측) 기준입니다. 1.0에서 달라졌다면 제보해 주세요.	0
전투	수치는 CBT2 클라이언트 스냅숏에서 관측된 값입니다. 1.0에서 조정되면 이 항목부터 고칩니다.	0
자물쇠	도전자의 금고는 하나에 리액터 크리스탈 20개로 일반 금고(10개)의 두 배입니다. 북부 교회구는 코드 금고가 4곳으로 가장 많은 구역 중 하나입니다.	0
자물쇠	추리 게임 메모는 자리까지 맞는 숫자와 자리만 틀린 숫자를 구분해 읽어야 합니다. 739가 전부 틀렸다는 줄에서 7·3·9를 먼저 지우면 빨리 풀립니다.	0
자물쇠	그림 카드 메모는 두 장의 그림을 짝지어 표에서 찾고, 왼쪽 그림을 먼저 읽는 규칙입니다.	0
자물쇠	2026 금고는 수식을 푸는 대표 금고입니다. 합을 앞 두 자리, 차를 뒤 두 자리에 넣는 규칙만 알면 나머지 예시도 맞아떨어집니다.	0
자물쇠	코드가 있는 금고는 31곳, 일반 금고는 35곳입니다. 코드 금고가 리액터 크리스탈을 두 배로 주니 크리스탈이 급하면 코드 금고부터 도세요.	0
자물쇠	잡고 있는 동안 당기고, 놓으면 밀리는 조작입니다. 패스트 트래블을 먼저 열고 구역 하나씩 도는 편이 동선이 짧습니다.	0
자물쇠	정답 지점의 크기는 난이도가 달라도 같습니다. 떨림이 잦아드는 자리를 손으로 기억해 두면 다음 자물쇠가 빨라집니다.	0
단서	잘못 놓인 단서에 페널티는 없습니다. 다만 진행을 막는 스토리 필수 금고(1209)가 있으니, 추론이 열리지 않으면 단서와 금고를 함께 확인하세요.	0
단서	장면 순서는 고정입니다. 목표가 안 뜨면 커미션 화면에서 현재 사건을 열어 다음 목표를 확인하세요.	0
단서	이 장면에서 아르고스와 코델리아를 처음 만납니다. 둘 다 4성이라 초반 파티 후보로 기억해 두세요.	0
전투	패턴과 수치는 CBT2 관측 정리입니다. 1.0에서 달라졌다면 제보해 주세요.	0
전투	CBT2 공략에서는 몰이 담당으로 신시아 2세를 추천했습니다. 전격 딜러(렉스·로른)를 주력으로 데려가면 딜이 60%만 들어갑니다. 내성·Tenacity 수치는 CBT2 관측 기준입니다.	0
전투	2인 보스는 사이에 끼면 양쪽에서 동시에 맞습니다. 원을 그리며 도는 동선을 먼저 익히세요. 내성 수치는 CBT2 관측 기준입니다.	0
전투	정화 파티를 쓰고 있다면 이 보스만 다른 속성 딜러로 바꾸는 편이 빠릅니다. 패턴·내성은 CBT2 관측 기준입니다.	0
전투	보스 저항 표와 같은 규칙입니다 — 모든 적은 7속성에 10% 바닥 저항을 갖고, 한 속성만 40%까지 올라갑니다. Tenacity·내성 값은 CBT2 관측 기준입니다.	0
육성	커미션 화면은 종류별로 묶여 있고 각 줄에 구역과 거리가 나옵니다. 가까운 심부름을 한 바퀴로 도는 편이 효율적입니다.	0
육성	명성 20 전에 정신적 돌파를 찾지 마세요. 게이트는 레벨로만 열립니다.	0
육성	수배 1·10·20회에 각각 업적(Helping Hand·Model Citizen·Neighbourhood Saint)이 있습니다.	0
전투	1.0 인게임에서도 제한 시간이 그대로인지는 확인하지 못했습니다. 입장 화면의 표시가 우선입니다.	0
전투	위기 등급 1에서 세트를 맞추면 레벨이 고정이라 40·60·70에서 통째로 다시 맞춰야 합니다. 해금 순서를 먼저 확인하세요.	0
전투	붉은 거미와 연달아 상대하면 같은 팀으로는 한쪽이 반드시 답답해집니다. 전자는 브레이커 포함, 후자는 제외가 정답입니다.	0
전투	정예 중 스턴 고정이 가장 쉬운 상대라, 브레이커 육성 상태를 시험하기 좋습니다.	0
전투	CBT2 관측값입니다. 1.0에서 게이지가 올라갔다면 브레이커를 다시 넣으세요.	0
전투	패링보다 회피가 편한 상대입니다. 스태미나를 회피에 몰아 쓰고 노란 신호에만 패링하세요.	0
전투	테너시티 등급과 보스별 수치는 CBT2 관측값입니다. 1.0에서 바뀐 값은 인게임 적 정보 화면이 우선입니다.	0
전투	5번 방이 첫 번째 벽입니다. 한 명만 키운 계정은 1~4번 방까지 통과하고 여기서 멈춥니다.	0
육성	게이트 활력 비용은 1.0 인게임 표기 기준 30입니다. 출시 전 자료의 40은 패치 전 값으로 보입니다.	0
육성	세트별 파밍표는 「1.0 루틴」 탭의 게이트 8종 표에 한 번에 정리해 두었습니다.	0
육성	서포터 세트는 조건(궁극 충전 효율 125% 이상)을 못 맞추면 4세트를 끼고도 효과가 켜지지 않습니다.	0
육성	서포터 세트는 주력 딜러 세트를 끝낸 뒤에 손대는 것이 순서입니다. 4세트 효과가 값의 대부분입니다.	0
육성	세트를 고를 때는 숫자보다 조건을 보세요. 서포터 세트 둘은 '궁극 충전 효율 125% 이상'이 조건입니다.	0
육성	4피스 강화와 모티브·에피파니 강화가 겹치면 오운스가 먼저 바닥납니다. 캐릭터 레벨과 모티브를 먼저 올리세요.	0
육성	잉크 비용은 자료마다 갈립니다(서플러스 머티리얼 600 / 잉크 1 + 오운스 10,000). 어느 쪽이든 '주력 책에만' 원칙은 같습니다.	0
육성	낮은 위기 등급에서 장비를 맞추고 강화하면 강화 오운스가 돌아오지 않습니다. 위기 등급을 올린 뒤 파밍을 시작하세요.	0
육성	활력 60·주 3회·위기 등급 2 해금은 1.0 인게임 표기(2026-12-14 확인)를 따랐습니다.	0
육성	별 30개를 한 번에 채우려면 두 팀을 함께 굴려야 합니다. 한 팀만 키운 계정은 5번 방에서 멈춥니다.	0
단서	지도 사이트마다 전체 지점 수가 1,000~2,300개로 다르게 표시됩니다. 인게임 탐험도 패널의 구역별 퍼센트가 실제 기준입니다.	0
단서	회화 21·축음기 16은 지도에는 표시되지만 100% 집계에는 들어가지 않습니다. 100%는 핀·상자·우편함·유실물·도시 과제·거리 소문입니다.	0
단서	나중에 몰아서 표시하면 이미 연 상자를 다시 열러 가는 헛걸음이 생깁니다.	0
단서	탐험은 일일 루틴에 얹는 것이지, 따로 큰 시간을 내야 하는 일이 아닙니다. 20분이면 구역 하나가 정리됩니다.	0
단서	비행을 가장 먼저 찍어야 높은 곳에서 이륙할 수 있습니다. 코그니토 핀은 보이는 즉시 찍으세요.	0
자물쇠	인게임 힌트와 다르면 인게임 쪽이 맞습니다. 4자리 자물쇠 탭에서 바로 계산해 볼 수도 있습니다.	0
```

### 7.2 런칭 D-day 순서 (통합 타임라인)

| 시점 | 사용자 | AI·개발 | 확인 |
|---|---|---|---|
| D-7 | Google Cloud·Sheets 생성·공유 · Supabase 프로젝트 | 시트 13열 어댑터 검증 대기 | §2 · §3 |
| D-5 | Supabase `001` 적용·RLS 검증 | 결과 기록 확인 | §3.3 ①~⑪ |
| D-3 | Vercel 프로젝트·env 입력 | Preview 배포 로그 확인 | §4.2 · `/api/health` |
| D-2 | Search Console/네이버 소유 확인 · AdSense 주소 | `config.json`·`own_hosts` 갱신 PR | 별도 PR |
| D-1 | Cloudflare TTL 60초 · 기존 레코드 기록 | 도메인 전환 PR/DNS 값 대조 | §4.3 |
| D-0 | DNS 레코드 전환 · Vercel 도메인 Valid | `dig`·`curl`·페이지·sitemap·robots 확인 · 150-C 게이트 | §4.3 · §4.5 |
| D+1 | `ugc_enabled_games` 는 계속 빈 값 · 모니터링 | KPI 수집 확인(실측 전 PENDING_DATA) | §5 |
| KPI PASS 후 | 오픈 게임 결정 · 플래그 설정 | 라우트 배선 확인 | §5.5 |

### 7.3 검증 명령 (이 브랜치에서 실행)

```bash
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
python3 -m pytest tests/150a/ -v
```

- 결과·실측값은 §9 · PR 본문에 기록한다.

---

## 8. 비밀값 규칙

- 이 런북·템플릿·`feature-flags.ts`·테스트에는 실제 키·토큰·비밀번호·JWT·개인키·이메일·실제 프로젝트 URL 이 **0건**이다(테스트가 패턴 검사). 환경변수는 **이름과 발급 위치만** 적는다.
- `.env` · `.env.local` · 서비스 계정 JSON 키는 커밋하지 않는다. `nextjs-app/.gitignore` 에 `.env*` 를 둔다(149-A 소관).
- `SUPABASE_SERVICE_ROLE_KEY` · `GOOGLE_PRIVATE_KEY` · `SUPABASE_DB_PASSWORD` 는 `NEXT_PUBLIC_` 접두 금지 · 서버 런타임 전용.

---

## 9. 미검증 · 남은 일

| # | 항목 | 상태 |
|---:|---|---|
| 1 | Google Sheets 실제 생성·서비스 계정 조회·5분 ISR 반영 | ❌ 미실행(계정 로그인 필요) — 템플릿 행은 실제 `missions.json` 52행과 기계 대조만 완료 |
| 2 | Supabase 실제 적용 · RLS 런타임 동작 | ❌ 미실행 — §3.3 SQL 체크리스트로 적용 시 확인 |
| 3 | Vercel 배포·도메인/Cloudflare DNS·롤백 실측 | ❌ 미실행 — §4 절차 문서화만 |
| 4 | 149-A `001_init_production.sql` 실제 파일과의 열 이름 1:1 대조 | ⏳ 149-A 병렬 PR 완료 후(검증 SQL 은 테이블명 비의존) |
| 5 | TypeScript `tsc` 컴파일 | ⏳ 이 환경에 `node`·`tsc` 없음 — 테스트가 타입 표기를 걷어낸 런타임을 quickjs 로 실행해 동작을 검증 |
| 6 | PR #262/#265/#264 라우트에 헬퍼 실배선 | ⏳ 병합 순서에 따라 후속(파일 충돌 금지로 이 PR 은 헬퍼·계약만) |
| 7 | 실측 KPI 수치 | ❌ 없음 — 기본 전 게임 `PENDING_DATA` (가짜 수치 없음) |
| 8 | 도메인 이름 확정 | ❌ 미정 — `<NEXA_DOMAIN>` 치환 |

---

## 10. 변경 파일 (신규 4 · 기존 수정 0)

| 파일 | 내용 |
|---|---|
| `docs/150a-launch-runbook.md` | 이 런북 |
| `docs/templates/150a-missions-sheet-10col.tsv` | 10열 헤더 + 실제 52행 TSV · 헤더 포함 53줄 |
| `nextjs-app/src/lib/feature-flags.ts` | 1차 KPI · `ugc_enabled_games` · `getFeatureGateStatus` · `isUgcEnabledForGame` · `assertUgcFeatureEnabled` |
| `tests/150a/test_150a_launch_and_flags.py` | 템플릿·KPI 경계·기본 비활성·런북 섹션·비밀값 0건 검증 |
