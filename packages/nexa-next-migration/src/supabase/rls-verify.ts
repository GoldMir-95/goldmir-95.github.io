/**
 * 141-A Supabase 프로덕션 적용 순서 · RLS 적용/검증 SQL 체크리스트.
 *
 * · SQL 파일은 저장소에 새로 만들지 않는다(*.sql 은 supabase/ 3개 그대로 — tests/113a 스냅샷 가드).
 *   적용 순서는 docs/141a-nextjs-supabase-sheets-runbook.md §3 과 이 상수가 같은 값을 쓴다.
 * · 검증 SQL 은 모두 읽기 전용 SELECT 이며, 마지막 수동 차단 확인은 Postgres 에서 직접 실행한다.
 * · 실제 Supabase 프로젝트에는 아직 적용하지 않았다(정적 검증만 — 127-A 와 같은 한계).
 */
export const SUPABASE_APPLY_ORDER = [
  "supabase/schema.sql",
  "supabase/analytics.sql",
  "supabase/analytics_reports_5.sql",
] as const;

export const SUPABASE_TABLES = ["search_events", "page_events"] as const;

/** 역할 × 작업 기대값 — supabase/schema.sql 의 grant·revoke·RESTRICTIVE 정책에서 나온다. */
export const RLS_EXPECTED_MATRIX = {
  search_events: {
    anon: { select: false, insert: false, update: false, delete: false },
    authenticated: { select: false, insert: false, update: false, delete: false },
    service_role: { select: true, insert: true, update: true, delete: true },
  },
  page_events: {
    anon: { select: false, insert: false, update: false, delete: false },
    authenticated: { select: false, insert: false, update: false, delete: false },
    service_role: { select: true, insert: true, update: false, delete: false }, // append-only
  },
} as const;

export const RLS_DENY_POLICIES = ["search_events_deny_public", "page_events_deny_public"] as const;
export const PII_GUARD_TRIGGER = "search_events_guard_pii_trg" as const;

export const RLS_VERIFY_SQL: Readonly<Record<string, string>> = {
  tables_rls_enabled: `-- ① RLS 활성 — 기대: search_events · page_events 2행 모두 rls_enabled = true
select c.relname as table_name, c.relrowsecurity as rls_enabled
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relname in ('search_events', 'page_events')
order by c.relname;`,

  restrictive_deny_policies: `-- ② 기본 거부 정책 — 기대: search_events_deny_public · page_events_deny_public
--    permissive = 'RESTRICTIVE' · roles = {anon,authenticated} · qual = 'false' · with_check = 'false'
select tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies
where schemaname = 'public'
  and tablename in ('search_events', 'page_events')
order by tablename, policyname;`,

  public_role_privileges: `-- ③ anon · authenticated 효력 — 기대: 4행 모두 false (select·insert·update·delete 전면 차단)
select t.tbl as table_name, r.role as role,
       has_table_privilege(r.role, 'public.' || t.tbl, 'select') as can_select,
       has_table_privilege(r.role, 'public.' || t.tbl, 'insert') as can_insert,
       has_table_privilege(r.role, 'public.' || t.tbl, 'update') as can_update,
       has_table_privilege(r.role, 'public.' || t.tbl, 'delete') as can_delete
from (values ('search_events'), ('page_events')) as t(tbl)
cross join (values ('anon'), ('authenticated')) as r(role)
order by 1, 2;`,

  service_role_privileges: `-- ④ service_role 효력 — 기대: search_events = t,t,t,t · page_events = t,t,f,f (append-only)
select t.tbl as table_name,
       has_table_privilege('service_role', 'public.' || t.tbl, 'select') as can_select,
       has_table_privilege('service_role', 'public.' || t.tbl, 'insert') as can_insert,
       has_table_privilege('service_role', 'public.' || t.tbl, 'update') as can_update,
       has_table_privilege('service_role', 'public.' || t.tbl, 'delete') as can_delete
from (values ('search_events'), ('page_events')) as t(tbl)
order by 1;`,

  sequence_privileges: `-- ⑤ 시퀀스 — 기대: anon·authenticated 모두 false · service_role 모두 true
select r.role, s.seq as sequence_name,
       has_sequence_privilege(r.role, 'public.' || s.seq, 'usage') as can_usage,
       has_sequence_privilege(r.role, 'public.' || s.seq, 'select') as can_select
from (values ('search_events_id_seq'), ('page_events_id_seq')) as s(seq)
cross join (values ('anon'), ('authenticated'), ('service_role')) as r(role)
order by 2, 1;`,

  pii_guard_trigger: `-- ⑥ PII 차단 BEFORE 트리거 — 기대: search_events_guard_pii_trg 1행 (tgenabled = 'O')
select tgname, tgrelid::regclass as table_name, tgenabled
from pg_trigger
where not tgisinternal
  and tgrelid in ('public.search_events'::regclass, 'public.page_events'::regclass)
order by tgname;`,

  effective_grants: `-- ⑦ 실효 grant — 기대: grantee 는 service_role 만 (anon·authenticated·PUBLIC 행 0)
select table_name, grantee, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in ('search_events', 'page_events')
  and grantee in ('anon', 'authenticated', 'PUBLIC', 'service_role')
order by table_name, grantee, privilege_type;`,

  negative_public_access: `-- ⑧ 수동 차단 확인 — 기대: 각각 ERROR: permission denied (anon 차단 확인)
set role anon;
select count(*) from public.search_events;
insert into public.page_events (browser_id, path) values (gen_random_uuid(), '/141a-check');
reset role;`,

  service_role_smoke: `-- ⑨ service_role INSERT 스모크 — is_test = true 행만 넣고 즉시 삭제한다(집계 제외 플래그)
insert into public.search_events (session_id, query_norm, results, lang, is_test)
values (gen_random_uuid(), '141a-rls-check', -1, 'ko', true);
select id, query_norm, is_test from public.search_events where query_norm = '141a-rls-check';
delete from public.search_events where query_norm = '141a-rls-check' and is_test = true;`,

  analytics_report_smoke: `-- ⑩ 리포트 스모크 — analytics.sql · analytics_reports_5.sql 은 $1::date 바인딩이 필요하다.
--    Supabase SQL Editor 처럼 바인딩이 없는 곳에서는 $1::date 를 date '2026-12-26' 리터럴로 바꿔 실행한다.
--    기대: 5종 리포트(일별 UV/PV · 유입 경로 · 인기 공략 TOP 20 · 14일 재검색률 · 0건 검색어 TOP 20)가
--          오류 없이 반환된다(빈 테이블이어도 일별 리포트는 14행 0).
select $1::date as report_date;`,
};

export const RLS_CHECKLIST_IDS = Object.keys(RLS_VERIFY_SQL);
