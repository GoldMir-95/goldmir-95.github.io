-- ============================================================================
-- [173-A] NEXA 비PII 분석 차원 확장 마이그레이션 006 — page_views.device_class · search_events.game_slug
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 Supabase 프로젝트 미적용 · pglast 구문 검증만)**
--   * 001_init_production.sql 이 만든 public.page_views · public.search_events 두 테이블에
--     비식별 분석 차원 컬럼 2개와 인덱스 1개만 멱등하게 추가한다(기존 컬럼·제약·트리거·RLS 무수정).
--   * 적용 순서: 001_init_production.sql → (003·004·005) → 이 파일(006).
--
-- 추가 차원
--   · public.page_views.device_class
--       - 기기 종류만 4값으로 줄여 저장한다: 'mobile' · 'tablet' · 'desktop' · 'unknown'.
--       - **User-Agent 원문·IP 주소는 절대 저장하지 않는다** — 컬럼을 만들지 않는다(001 PII 화이트리스트 유지).
--       - null 허용 = 기기 판별 미수집(기존 행·미전달).
--   · public.search_events.game_slug
--       - 검색이 일어난 게임 허브 slug(예: 'lol' · 'silver-palace'). 개인 식별 정보 아님.
--       - 화이트리스트 정규식 ^[a-z0-9-]+$ · 길이 1~40자 · null 허용(게임 허브 밖 검색·미전달).
--       - (game_slug, created_at) 인덱스로 게임별 검색 KPI(게임별 0건 검색어·재검색률) 집계를 지원한다.
--
-- 멱등성: add column if not exists · pg_constraint 존재 확인 뒤 add constraint ·
--         create index if not exists. 두 번 실행해도 안전하다.
--   * PostgreSQL 에는 ADD CONSTRAINT IF NOT EXISTS 가 없어서 do $$ ... $$ 블록으로
--     제약 이름(page_views_device_class_allowed · search_events_game_slug_format)을 먼저 확인한다.
--   * 기존 PII 가드(search_events_guard_pii_trg · CHECK 제약)와 기본 거부 RLS·service_role 전용 권한은
--     001 그대로다 — 이 파일은 권한·정책을 바꾸지 않는다.
-- ============================================================================


-- ============================================================================
-- 1. public.page_views.device_class — 기기 분류 4값만. UA 원문·IP 컬럼은 만들지 않는다.
-- ============================================================================
alter table public.page_views
  add column if not exists device_class text;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.page_views'::regclass
      and conname = 'page_views_device_class_allowed'
  ) then
    alter table public.page_views
      add constraint page_views_device_class_allowed
      check (device_class is null or device_class in ('mobile', 'tablet', 'desktop', 'unknown'));
  end if;
end;
$$;

comment on column public.page_views.device_class is '[173-A 006] 기기 종류 분류값(mobile·tablet·desktop·unknown). User-Agent 원문·IP 주소는 저장하지 않는다. null = 미수집.';


-- ============================================================================
-- 2. public.search_events.game_slug — 검색이 일어난 게임 허브 slug + (game_slug, created_at) 인덱스
-- ============================================================================
alter table public.search_events
  add column if not exists game_slug text;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conrelid = 'public.search_events'::regclass
      and conname = 'search_events_game_slug_format'
  ) then
    alter table public.search_events
      add constraint search_events_game_slug_format
      check (
        game_slug is null
        or (
          char_length(game_slug) between 1 and 40
          and game_slug ~ '^[a-z0-9-]+$'
        )
      );
  end if;
end;
$$;

comment on column public.search_events.game_slug is '[173-A 006] 검색이 일어난 게임 허브 slug(^[a-z0-9-]+$ · 1~40자). null = 게임 허브 밖 검색·미전달.';

create index if not exists search_events_game_slug_created_idx
  on public.search_events (game_slug, created_at);


-- ============================================================================
-- [검증 SQL] — 적용 후 하나씩 실행해 주석의 기대값과 비교한다(모두 읽기 전용 select).
-- ----------------------------------------------------------------------------
-- ① 새 컬럼 2개 — 기대: page_views.device_class(text) · search_events.game_slug(text · nullable)
-- select table_name, column_name, data_type, is_nullable
-- from information_schema.columns
-- where table_schema = 'public'
--   and ((table_name = 'page_views' and column_name = 'device_class')
--     or (table_name = 'search_events' and column_name = 'game_slug'))
-- order by 1, 2;
--
-- ② CHECK 제약 2개 — 기대:
--    page_views_device_class_allowed  ·  search_events_game_slug_format
-- select conrelid::regclass as table_name, conname, pg_get_constraintdef(oid) as definition
-- from pg_constraint
-- where conrelid in ('public.page_views'::regclass, 'public.search_events'::regclass)
--   and conname in ('page_views_device_class_allowed', 'search_events_game_slug_format')
-- order by 1, 2;
--
-- ③ (game_slug, created_at) 인덱스 — 기대: search_events_game_slug_created_idx 1행
-- select indexname, indexdef from pg_indexes
-- where schemaname = 'public' and tablename = 'search_events'
--   and indexname = 'search_events_game_slug_created_idx';
--
-- ④ PII 컬럼이 새로 생기지 않았는지 — 기대: 0행 (user_agent · ip 계열 컬럼 없음)
-- select table_name, column_name from information_schema.columns
-- where table_schema = 'public'
--   and table_name in ('page_views', 'search_events')
--   and (column_name ~* '(user_agent|useragent|ip_addr|remote_addr|client_ip|^ip$)'
--        or column_name ~* '(email|phone|address)')
-- order by 1, 2;
--
-- ⑤ 잘못된 값 거부(트랜잭션 롤백) — 기대: 각각 ERROR: violates check constraint
-- begin; insert into public.page_views (browser_id, path, device_class, is_test)
--        values (gen_random_uuid(), '/173a-check', 'bot', true); rollback;
-- begin; insert into public.search_events (session_id, query_norm, game_slug, is_test)
--        values (gen_random_uuid(), '173a-check', 'LOL', true); rollback;
--
-- ⑥ 정상 값 통과(트랜잭션 롤백) — 기대: ERROR 없이 2행 INSERT
-- begin;
--   insert into public.page_views (browser_id, path, device_class, is_test)
--   values (gen_random_uuid(), '/173a-check', 'mobile', true);
--   insert into public.search_events (session_id, query_norm, results, game_slug, is_test)
--   values (gen_random_uuid(), '173a-check', -1, 'silver-palace', true);
-- rollback;
--
-- ⑦ 001 PII 가드 트리거가 그대로인지 — 기대: search_events_guard_pii_trg 1행 (tgenabled = 'O')
-- select tgname, tgrelid::regclass as table_name, tgenabled from pg_trigger
-- where not tgisinternal and tgrelid = 'public.search_events'::regclass order by tgname;
-- ============================================================================
