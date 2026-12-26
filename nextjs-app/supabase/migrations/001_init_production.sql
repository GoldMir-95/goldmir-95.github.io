-- ============================================================================
-- [149-A] NEXA nextjs-app 프로덕션 초기 마이그레이션 001 — public.search_events · public.page_views
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 Supabase 프로젝트 미적용 · 정적 검증만)**
--   * 기준 DDL: supabase/schema.sql(116-A search_events · 122-A page_events 규칙)과
--     nextjs-app/src/lib/analytics.ts · sheets.ts 의 컬럼 화이트리스트.
--   * 001 은 단일 nextjs-app/ 이 쓰는 프로덕션 정본 스키마다.
--     - search_events : 익명 검색 로그(검색 이벤트 수집 POST /api/events/search)
--     - page_views    : 익명 페이지 조회 로그(149-A 명칭 · 122-A page_events 와 같은 규칙·컬럼)
--       · 호환: 122-A 5종 리포트(supabase/analytics_reports_5.sql)가 읽는 public.page_events 이름은
--         아래 `page_events` 호환 뷰(page_views 를 그대로 select · security_invoker)로 유지한다.
--         ⚠ 122-A schema.sql 을 먼저 적용해 '테이블 page_events' 가 이미 있는 DB 라면 이 뷰 생성이
--            이름 충돌하므로, page_events 테이블을 rename 후 적용하거나 뷰 블록을 건너뛴다.
--
-- 원칙 (default deny RLS)
--   · anon / authenticated: 테이블·시퀀스 권한 회수 + RESTRICTIVE deny 정책(using false · with check false)
--     → select · insert · update · delete 전부 차단. 브라우저는 Supabase 를 직접 호출하지 않는다.
--   · service_role 전용 write:
--       search_events = select, insert, update, delete (운영자 정정·정리용)
--       page_views    = select, insert 만 — append-only(update·delete 권한 없음)
--   · PII 컬럼 없음: 이메일·전화·이름·IP·User-Agent·주소 컬럼을 두지 않는다.
--   · PII 차단은 defense-in-depth: 애플리케이션 가드(nextjs-app/src/lib/search.ts sanitizeQuery)
--     → DB CHECK 제약 → BEFORE 트리거(search_events_guard_pii_trg) 순서.
--     순서: ① 공백 정규화 → ② 빈 값 거부 → ③ **PII 검사(80자 절단 전)** → ④ 80자 절단.
--
-- 적용 순서 (Supabase SQL Editor 또는 psql · 1회):
--   1) nextjs-app/supabase/migrations/001_init_production.sql (이 파일)
--   2) (읽기 전용 리포트가 필요하면) supabase/analytics_reports_5.sql — page_events 호환 뷰 사용
--   3) 검증: 맨 아래 [검증 SQL] 블록을 하나씩 실행해 주석의 기대값과 비교한다.
--
-- 멱등성: 두 번 실행해도 안전하다(if not exists · drop ... if exists 후 재생성).
-- ============================================================================


-- ============================================================================
-- 1. public.search_events — 익명 검색 로그
-- ============================================================================
create table if not exists public.search_events (
  id          bigserial   primary key,
  created_at  timestamptz not null default now(),  -- 검색 시각(UTC 저장, KST 해석은 조회 시 AT TIME ZONE 'Asia/Seoul')
  session_id  uuid        not null,                -- 익명 세션 UUID(30분 anchor). 개인 식별 정보 아님
  query_norm  text        not null,                -- 정규화 검색어. 1~80자 · PII 금지
  results     integer     not null default -1,     -- 결과 수. -1 = 목록 없음(unknown, 비율·TOP20 제외)
  lang        text        not null default 'ko',
  is_test     boolean     not null default false,  -- 테스트·QA 트래픽. 집계에서 항상 제외

  -- 최소 컬럼 화이트리스트: 이메일·전화·이름·IP·User-Agent·주소 컬럼은 두지 않는다.

  constraint search_events_results_range
    check (results >= -1),
  constraint search_events_lang_allowed
    check (lang in ('ko', 'en', 'zh-Hant')),

  -- 80자 제한: 1자 이상 80자 이하, 앞뒤 공백 없음
  constraint search_events_query_norm_len
    check (char_length(query_norm) between 1 and 80),
  constraint search_events_query_norm_trimmed
    check (query_norm = btrim(query_norm)),

  -- PII 차단 CHECK (nextjs-app/src/lib/search.ts PII_PATTERNS 와 같은 범주)
  constraint search_events_query_norm_no_email
    check (query_norm !~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'),
  constraint search_events_query_norm_no_url
    check (query_norm !~* '(https?://|www\.)'),
  constraint search_events_query_norm_no_phone
    check (
      query_norm !~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
      and query_norm !~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
      and query_norm !~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
    ),
  constraint search_events_query_norm_no_rrn_card
    check (
      query_norm !~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
      and query_norm !~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
      and query_norm !~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
    )
);

comment on table  public.search_events            is '[149-A 001] 익명 검색 로그. 원문 PII 미저장. Draft PR · 실제 적용 전 승인 필요.';
comment on column public.search_events.query_norm is '정규화 검색어(sanitize_query 결과). 1~80자 · PII 금지.';
comment on column public.search_events.results    is '결과 수. -1 = 목록 없음(unknown) → 비율·TOP20 계산에서 제외.';
comment on column public.search_events.is_test    is '테스트 트래픽 여부. true 는 모든 집계에서 제외.';

create index if not exists search_events_created_idx
  on public.search_events (created_at);
create index if not exists search_events_query_created_idx
  on public.search_events (query_norm, created_at);
create index if not exists search_events_session_created_idx
  on public.search_events (session_id, created_at);
create index if not exists search_events_zero_created_idx
  on public.search_events (created_at)
  where results = 0 and is_test = false;
create index if not exists search_events_research_lookup_idx
  on public.search_events (query_norm, created_at)
  where results >= 0 and is_test = false;

-- ----------------------------------------------------------------------------
-- PII 차단 BEFORE 트리거 — CHECK 와 같은 규칙을 INSERT/UPDATE 입구에서 다시 강제.
--   순서: ① 공백 정규화 → ② 빈 값 거부 → ③ PII 검사(80자 절단 전) → ④ 80자 절단
--   절단을 먼저 하면 80자 밖으로 잘려 나갈 이메일·전화번호 조각이 검사를 빠져나간다.
--   걸리면 행을 저장하지 않는다(raise exception).
-- ----------------------------------------------------------------------------
create or replace function public.search_events_guard_pii()
returns trigger
language plpgsql
as $$
begin
  new.query_norm := btrim(regexp_replace(new.query_norm, '[[:space:]]+', ' ', 'g'));
  if new.query_norm = '' then
    raise exception 'search_events: empty query_norm' using errcode = '23514';
  end if;

  -- ③ PII 검사 — 80자 절단 전 전체 문자열
  if new.query_norm ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
     or new.query_norm ~* '(https?://|www\.)'
     or new.query_norm ~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
     or new.query_norm ~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
     or new.query_norm ~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
     or new.query_norm ~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
     or new.query_norm ~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
     or new.query_norm ~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)' then
    raise exception 'search_events: PII blocked' using errcode = '23514';
  end if;

  -- ④ 길이 정책: 80자 초과는 절단(truncate). 절단 뒤 끝 공백은 다시 trim.
  if char_length(new.query_norm) > 80 then
    new.query_norm := btrim(left(new.query_norm, 80));
  end if;
  return new;
end;
$$;

drop trigger if exists search_events_guard_pii_trg on public.search_events;
create trigger search_events_guard_pii_trg
  before insert or update of query_norm on public.search_events
  for each row execute function public.search_events_guard_pii();

-- ----------------------------------------------------------------------------
-- search_events RLS — 기본 거부(default deny) · service_role 전용 write
-- ----------------------------------------------------------------------------
alter table public.search_events enable row level security;
revoke all on table public.search_events from public, anon, authenticated;
revoke all on sequence public.search_events_id_seq from public, anon, authenticated;
grant select, insert, update, delete on table public.search_events to service_role;
grant usage, select on sequence public.search_events_id_seq to service_role;

drop policy if exists search_events_deny_public on public.search_events;
create policy search_events_deny_public
  on public.search_events
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);


-- ============================================================================
-- 2. public.page_views — 익명 페이지 조회 로그 (append-only)
--    규칙·컬럼은 122-A page_events 와 같다(149-A 명칭 = page_views).
--    검색어·쿼리 파라미터·해시·IP·User-Agent 는 저장하지 않는다(path 는 정규화 경로만).
-- ============================================================================
create table if not exists public.page_views (
  id            bigserial   primary key,
  created_at    timestamptz not null default now(),  -- 페이지 조회 시각(UTC 저장, KST 해석은 조회 시 AT TIME ZONE 'Asia/Seoul')
  browser_id    uuid        not null,                -- 익명 브라우저 UUID(localStorage 익명 ID). 개인 식별 정보 아님
  path          text        not null,                -- 정규화 경로: '/' 시작 · 소문자 · 쿼리·해시 없음 · 1~200자
  referrer_host text,                                -- 유입 호스트만(스킴·경로·포트 없음, 소문자). null = 직접 유입
  utm_source    text,                                -- UTM 소문자 정규화 값. null = 없음
  utm_medium    text,
  utm_campaign  text,
  lang          text        not null default 'ko',
  is_test       boolean     not null default false,  -- 테스트·QA 트래픽. 집계에서 항상 제외

  constraint page_views_path_format
    check (
      char_length(path) between 1 and 200
      and path ~ '^/[^[:space:]]*$'
      and path !~ '[?#]'
      and path = lower(path)
    ),
  constraint page_views_lang_allowed
    check (lang in ('ko', 'en', 'zh-Hant')),
  constraint page_views_referrer_host_format
    check (
      referrer_host is null
      or (char_length(referrer_host) between 1 and 253
          and referrer_host = lower(referrer_host)
          and referrer_host !~ '[\s/?#:@]')
    ),
  constraint page_views_utm_source_format
    check (
      utm_source is null
      or (char_length(utm_source) between 1 and 100
          and utm_source = lower(utm_source)
          and utm_source !~ '[[:space:]]')
    ),
  constraint page_views_utm_medium_format
    check (
      utm_medium is null
      or (char_length(utm_medium) between 1 and 100
          and utm_medium = lower(utm_medium)
          and utm_medium !~ '[[:space:]]')
    ),
  constraint page_views_utm_campaign_format
    check (
      utm_campaign is null
      or (char_length(utm_campaign) between 1 and 100
          and utm_campaign = lower(utm_campaign)
          and utm_campaign !~ '[[:space:]]')
    )
);

comment on table  public.page_views            is '[149-A 001] 익명 페이지 조회 로그(append-only). 정규화 경로·유입 호스트·UTM 만 저장. Draft PR · 실제 적용 전 승인 필요.';
comment on column public.page_views.path          is '정규화 경로(소문자 · 쿼리·해시 없음). 예: /ko/guides/silver-palace-boss-combat-guide/';
comment on column public.page_views.referrer_host is '유입 호스트만. null 이면 직접 유입(direct). 운영 도메인 호스트는 internal 로 정규화.';
comment on column public.page_views.is_test       is '테스트 트래픽 여부. true 는 모든 집계에서 제외.';

create index if not exists page_views_created_idx
  on public.page_views (created_at);
create index if not exists page_views_browser_created_idx
  on public.page_views (browser_id, created_at);
create index if not exists page_views_path_created_idx
  on public.page_views (path, created_at);

-- ----------------------------------------------------------------------------
-- page_views RLS — 기본 거부(default deny) · service_role 전용 write · append-only
--   · service_role 에도 select·insert 만 준다 — update·delete 권한 없음.
--   · anon·authenticated: 테이블·시퀀스 권한 회수 + RESTRICTIVE deny 정책.
-- ----------------------------------------------------------------------------
alter table public.page_views enable row level security;
revoke all on table public.page_views from public, anon, authenticated;
revoke all on sequence public.page_views_id_seq from public, anon, authenticated;
grant select, insert on table public.page_views to service_role;
revoke update, delete, truncate on table public.page_views from service_role;
grant usage, select on sequence public.page_views_id_seq to service_role;

drop policy if exists page_views_deny_public on public.page_views;
create policy page_views_deny_public
  on public.page_views
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

-- ----------------------------------------------------------------------------
-- 호환 뷰 public.page_events → public.page_views
--   122-A 5종 리포트(supabase/analytics_reports_5.sql)가 읽는 이름을 그대로 유지한다.
--   security_invoker = true 라서 호출자(service_role)의 권한·RLS 가 그대로 적용된다.
-- ----------------------------------------------------------------------------
create or replace view public.page_events
with (security_invoker = true) as
select id, created_at, browser_id, path, referrer_host, utm_source, utm_medium, utm_campaign, lang, is_test
from public.page_views;

revoke all on table public.page_events from public, anon, authenticated;
grant select on table public.page_events to service_role;

comment on view public.page_events is '[149-A 001] 호환 뷰 — public.page_views 를 그대로 select(122-A analytics_reports_5.sql 전용 · security_invoker).';


-- ============================================================================
-- [검증 SQL] — 적용 후 하나씩 실행해 주석의 기대값과 비교한다(모두 읽기 전용 select).
-- ----------------------------------------------------------------------------
-- ① 테이블 RLS 활성 — 기대: page_views · search_events 2행 모두 rls_enabled = true
-- select c.relname as table_name, c.relrowsecurity as rls_enabled
-- from pg_class c join pg_namespace n on n.oid = c.relnamespace
-- where n.nspname = 'public' and c.relname in ('search_events', 'page_views') order by c.relname;
--
-- ② 기본 거부 정책 — 기대: search_events_deny_public · page_views_deny_public
--    permissive = 'RESTRICTIVE' · roles = {anon,authenticated} · qual = 'false' · with_check = 'false'
-- select tablename, policyname, permissive, roles, cmd, qual, with_check
-- from pg_policies where schemaname = 'public' and tablename in ('search_events', 'page_views') order by 1, 2;
--
-- ③ anon · authenticated 효력 — 기대: 4행 모두 false (select·insert·update·delete 전면 차단)
-- select t.tbl, r.role,
--        has_table_privilege(r.role, 'public.' || t.tbl, 'select') as can_select,
--        has_table_privilege(r.role, 'public.' || t.tbl, 'insert') as can_insert,
--        has_table_privilege(r.role, 'public.' || t.tbl, 'update') as can_update,
--        has_table_privilege(r.role, 'public.' || t.tbl, 'delete') as can_delete
-- from (values ('search_events'), ('page_views')) as t(tbl)
-- cross join (values ('anon'), ('authenticated')) as r(role) order by 1, 2;
--
-- ④ service_role 효력 — 기대: search_events = t,t,t,t · page_views = t,t,f,f (append-only)
-- select t.tbl,
--        has_table_privilege('service_role', 'public.' || t.tbl, 'select') as can_select,
--        has_table_privilege('service_role', 'public.' || t.tbl, 'insert') as can_insert,
--        has_table_privilege('service_role', 'public.' || t.tbl, 'update') as can_update,
--        has_table_privilege('service_role', 'public.' || t.tbl, 'delete') as can_delete
-- from (values ('search_events'), ('page_views')) as t(tbl) order by 1;
--
-- ⑤ PII 차단 BEFORE 트리거 — 기대: search_events_guard_pii_trg 1행 (tgenabled = 'O')
-- select tgname, tgrelid::regclass as table_name, tgenabled from pg_trigger
-- where not tgisinternal and tgrelid = 'public.search_events'::regclass order by tgname;
--
-- ⑥ 실효 grant — 기대: grantee 는 service_role 만 (anon·authenticated·PUBLIC 행 0)
-- select table_name, grantee, privilege_type from information_schema.role_table_grants
-- where table_schema = 'public' and table_name in ('search_events', 'page_views', 'page_events')
--   and grantee in ('anon', 'authenticated', 'PUBLIC', 'service_role') order by 1, 2, 3;
--
-- ⑦ 수동 차단 확인 — 기대: 각각 ERROR: permission denied (anon 차단 확인 · 트랜잭션 롤백)
-- begin; set local role anon; select count(*) from public.search_events; rollback;
-- begin; set local role anon; select count(*) from public.page_views; rollback;
--
-- ⑧ service_role INSERT 스모크 — is_test = true 행만 넣고 즉시 삭제(집계 제외 플래그)
-- insert into public.search_events (session_id, query_norm, results, lang, is_test)
-- values (gen_random_uuid(), '149a-rls-check', -1, 'ko', true);
-- insert into public.page_views (browser_id, path, lang, is_test)
-- values (gen_random_uuid(), '/149a-check', 'ko', true);
-- select id, query_norm, is_test from public.search_events where query_norm = '149a-rls-check';
-- delete from public.search_events where query_norm = '149a-rls-check' and is_test = true;
-- (page_views 는 append-only 라 service_role delete 권한이 없다 — 테스트 행은 is_test = true 로 집계 제외.)
--
-- ⑨ PII 트리거 확인 — 기대: ERROR: search_events: PII blocked (롤백)
-- begin; insert into public.search_events (session_id, query_norm) values (gen_random_uuid(), 'test@example.com'); rollback;
-- ============================================================================
