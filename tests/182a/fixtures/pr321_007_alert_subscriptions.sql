-- ============================================================================
-- [175-A] NEXA 비PII 알림 설정 마이그레이션 007 — public.alert_subscriptions
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 Supabase 프로젝트 미적용 · pglast 구문 검증만)**
--   * nextjs-app/src/app/api/alerts/preferences/route.ts 가 service_role 로만 읽고 쓴다.
--   * 적용 순서: 001_init_production.sql → (003·004·005·006) → 이 파일(007). 멱등 DDL.
--
-- 무엇을 저장하나 — 즐겨찾기(★) 기반 알림 설정만
--   · 관심 게임(game_slug) · 관심 엔티티 ID(entity_ids: 챔피언·듀오·덱·임무·도구·쿠폰 코드)
--     · 패치 알림 토글(patch_alerts) · 쿠폰 알림 토글(coupon_alerts).
--   · 신원은 두 가지뿐이다: Supabase Auth JWT 의 sub(auth_user_id uuid) 또는 브라우저가 만든
--     익명 ID 의 SHA-256 해시(browser_hash 64 hex 소문자). 둘 중 정확히 하나만 있어야 한다(XOR CHECK).
--   · 이메일·전화번호·실명·주소·주민번호·생년월일·IP·User-Agent·비밀번호·토큰 컬럼은 **0개** — 만들지 않는다.
--     browser_hash 는 원문 브라우저 ID 가 아니라 되돌릴 수 없는 해시이고 어떤 연락처도 담지 않는다.
--
-- 기본 거부 RLS · service_role 전용
--   1) anon / authenticated 에게 테이블 권한을 전부 회수하고 RESTRICTIVE deny 정책
--      (using false · with check false)을 건다. RLS 활성 + FORCE 로 소유자 외 접근도 정책을 따른다.
--   2) select · insert · update · delete 는 service_role(Next.js 서버 라우트) 전용.
--   3) 트리거 alert_subscriptions_guard() 가 browser_hash·game_slug 를 소문자로 정규화하고,
--      entity_ids 중복 제거·개수 상한(100)·형식(PII·HTML 금지)을 다시 검증하며 updated_at 을 갱신한다.
--
-- 멱등성: create table if not exists · create index if not exists ·
--         drop policy if exists / drop trigger if exists · create or replace function.
-- ============================================================================


-- ============================================================================
-- 1. public.alert_subscriptions — 비PII 알림 설정(신원 1 + 게임 1 = 행 1)
-- ============================================================================
create table if not exists public.alert_subscriptions (
  id            uuid        not null default gen_random_uuid() primary key,
  auth_user_id  uuid,                                       -- Supabase Auth auth.users.id(JWT sub) — 로그인 사용자
  browser_hash  text,                                       -- 익명 브라우저 ID 의 SHA-256 64 hex — 원문 ID 저장 금지
  game_slug     text        not null,                       -- 관심 게임 허브 slug ^[a-z0-9-]+$ · 1~40자
  entity_ids    text[]      not null default '{}'::text[],  -- 관심 엔티티 ID ≤100 (챔피언·듀오·덱·임무·도구·쿠폰 코드)
  patch_alerts  boolean     not null default true,          -- 패치 변동 알림 토글
  coupon_alerts boolean     not null default true,          -- 마감 임박 쿠폰 알림 토글
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),

  -- 신원은 auth_user_id 또는 browser_hash 중 정확히 하나(XOR)
  constraint alert_subscriptions_identity_one_of
    check ((auth_user_id is not null) <> (browser_hash is not null)),
  constraint alert_subscriptions_browser_hash_format
    check (browser_hash is null or browser_hash ~ '^[a-f0-9]{64}$'),
  constraint alert_subscriptions_game_slug_format
    check (char_length(game_slug) between 1 and 40 and game_slug ~ '^[a-z0-9-]+$'),
  constraint alert_subscriptions_entity_ids_limit
    check (cardinality(entity_ids) <= 100),
  constraint alert_subscriptions_entity_ids_format
    check (
      cardinality(entity_ids) = 0
      or array_to_string(entity_ids, ' ') ~ '^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}( [A-Za-z0-9][A-Za-z0-9:_.-]{0,63})*$'
    ),
  -- 값 자체가 연락처·URL·HTML 형태인 엔티티 ID 를 거부한다(이메일·전화번호·태그).
  constraint alert_subscriptions_entity_ids_no_pii
    check (
      array_to_string(entity_ids, ' ') !~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
      and array_to_string(entity_ids, ' ') !~* '(https?://|www\.|<[^>]*>)'
      and array_to_string(entity_ids, ' ') !~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
    )
);

comment on table  public.alert_subscriptions is '[175-A 007] 즐겨찾기 기반 비PII 알림 설정(관심 게임·엔티티 ID·패치/쿠폰 토글). 연락처 컬럼 0 · 기본 거부 RLS · service_role 전용 · Draft(미적용).';
comment on column public.alert_subscriptions.auth_user_id  is 'Supabase Auth auth.users.id(JWT sub). 로그인 사용자의 비PII 신원 — browser_hash 와 동시에 값이 있으면 CHECK 위반.';
comment on column public.alert_subscriptions.browser_hash  is '익명 브라우저 ID 의 SHA-256 해시(64 hex 소문자). 원문 브라우저 ID·IP·연락처는 저장하지 않는다.';
comment on column public.alert_subscriptions.game_slug    is '관심 게임 허브 slug(^[a-z0-9-]+$ · 1~40자). 예: lol · tft · silver-palace.';
comment on column public.alert_subscriptions.entity_ids   is '관심 엔티티 ID 배열(≤100). 챔피언·듀오·덱·임무·도구·쿠폰 코드. 이메일·전화번호·URL·HTML 금지.';
comment on column public.alert_subscriptions.patch_alerts is '패치 변동(▲/▼) 알림 토글. 기본 true.';
comment on column public.alert_subscriptions.coupon_alerts is '마감 임박(D-3) 쿠폰 알림 토글. 기본 true.';

-- 신원+게임 유일성 — 부분 UNIQUE 인덱스 2개(신원 종류별)
create unique index if not exists alert_subscriptions_auth_game_uidx
  on public.alert_subscriptions (auth_user_id, game_slug)
  where auth_user_id is not null;

create unique index if not exists alert_subscriptions_browser_game_uidx
  on public.alert_subscriptions (browser_hash, game_slug)
  where browser_hash is not null;

create index if not exists alert_subscriptions_game_updated_idx
  on public.alert_subscriptions (game_slug, updated_at desc);


-- ============================================================================
-- 2. BEFORE INSERT/UPDATE 트리거 — 정규화 · entity_ids 중복 제거 · 형식 재검증 · updated_at
-- ============================================================================
create or replace function public.alert_subscriptions_guard()
returns trigger
language plpgsql
as $$
declare
  cleaned text[];
  elem    text;
begin
  new.game_slug := lower(btrim(coalesce(new.game_slug, '')));
  if new.game_slug !~ '^[a-z0-9-]+$' or char_length(new.game_slug) > 40 then
    raise exception 'alert_subscriptions: game_slug must match ^[a-z0-9-]+$ (1~40)' using errcode = '23514';
  end if;

  if new.browser_hash is not null then
    new.browser_hash := lower(btrim(new.browser_hash));
    if new.browser_hash !~ '^[a-f0-9]{64}$' then
      raise exception 'alert_subscriptions: browser_hash must be 64 lowercase hex' using errcode = '23514';
    end if;
  end if;

  if new.auth_user_id is not null then
    if new.auth_user_id::text !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$' then
      raise exception 'alert_subscriptions: auth_user_id must be a UUID' using errcode = '23514';
    end if;
  end if;

  if new.entity_ids is null then
    new.entity_ids := '{}'::text[];
  end if;
  if cardinality(new.entity_ids) > 100 then
    raise exception 'alert_subscriptions: entity_ids max 100' using errcode = '23514';
  end if;

  cleaned := array[]::text[];
  foreach elem in array new.entity_ids loop
    elem := btrim(coalesce(elem, ''));
    if elem = '' then
      continue;
    end if;
    if elem !~ '^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$' then
      raise exception 'alert_subscriptions: entity_id format rejected' using errcode = '23514';
    end if;
    if elem = any(cleaned) then
      continue;
    end if;
    cleaned := array_append(cleaned, elem);
  end loop;
  new.entity_ids := cleaned;

  if tg_op = 'INSERT' then
    new.created_at := coalesce(new.created_at, now());
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions;
create trigger alert_subscriptions_guard_trg
  before insert or update on public.alert_subscriptions
  for each row execute function public.alert_subscriptions_guard();


-- ============================================================================
-- 3. RLS — 기본 거부(default deny) · service_role 전용
-- ============================================================================
alter table public.alert_subscriptions enable row level security;
alter table public.alert_subscriptions force row level security;
revoke all on table public.alert_subscriptions from public, anon, authenticated;
grant select, insert, update, delete on table public.alert_subscriptions to service_role;

drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions;
create policy alert_subscriptions_deny_public
  on public.alert_subscriptions
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

revoke all on function public.alert_subscriptions_guard() from public, anon, authenticated;


-- ============================================================================
-- [검증 SQL] — 적용 후 하나씩 실행해 주석의 기대값과 비교한다(모두 읽기 전용 select).
-- ----------------------------------------------------------------------------
-- ① 테이블 RLS 활성 + FORCE — 기대: alert_subscriptions 1행 · rls_enabled = true · rls_forced = true
-- select c.relname, c.relrowsecurity as rls_enabled, c.relforcerowsecurity as rls_forced
-- from pg_class c join pg_namespace n on n.oid = c.relnamespace
-- where n.nspname = 'public' and c.relname = 'alert_subscriptions';
--
-- ② 기본 거부 정책 — 기대: alert_subscriptions_deny_public · RESTRICTIVE · {anon,authenticated} · false/false
-- select tablename, policyname, permissive, roles, cmd, qual, with_check
-- from pg_policies where schemaname = 'public' and tablename = 'alert_subscriptions';
--
-- ③ anon · authenticated 효력 — 기대: 2행 모두 select/insert/update/delete = false
-- select r.role,
--        has_table_privilege(r.role, 'public.alert_subscriptions', 'select') as can_select,
--        has_table_privilege(r.role, 'public.alert_subscriptions', 'insert') as can_insert,
--        has_table_privilege(r.role, 'public.alert_subscriptions', 'update') as can_update,
--        has_table_privilege(r.role, 'public.alert_subscriptions', 'delete') as can_delete
-- from (values ('anon'), ('authenticated')) as r(role);
--
-- ④ service_role 효력 — 기대: select/insert/update/delete 모두 true
-- select has_table_privilege('service_role', 'public.alert_subscriptions', 'select') as can_select,
--        has_table_privilege('service_role', 'public.alert_subscriptions', 'insert') as can_insert,
--        has_table_privilege('service_role', 'public.alert_subscriptions', 'update') as can_update,
--        has_table_privilege('service_role', 'public.alert_subscriptions', 'delete') as can_delete;
--
-- ⑤ PII 컬럼 부재 — 기대: 0행 (email·phone·real_name·address·rrn·birth·password·token·ip·user_agent 류 없음)
-- select column_name from information_schema.columns
-- where table_schema = 'public' and table_name = 'alert_subscriptions'
--   and column_name ~* '(email|phone|tel|real_name|full_name|address|rrn|resident|birth|password|token|cookie|user_agent|^ip$)';
--
-- ⑥ 신원 XOR — 기대: 첫 INSERT 는 성공, 두 번째(auth_user_id+browser_hash 동시)는 ERROR: violates check constraint
-- begin;
-- insert into public.alert_subscriptions (browser_hash, game_slug, entity_ids)
-- values (repeat('a', 64), 'lol', array['Ashe', 'bot_duo:lucian-yuumi']);
-- insert into public.alert_subscriptions (auth_user_id, browser_hash, game_slug)
-- values (gen_random_uuid(), repeat('b', 64), 'lol');
-- rollback;
--
-- ⑦ 잘못된 값 거부 — 기대: 각각 ERROR: violates check constraint / trigger
-- begin; insert into public.alert_subscriptions (browser_hash, game_slug) values ('not-a-hash', 'lol'); rollback;
-- begin; insert into public.alert_subscriptions (browser_hash, game_slug) values (repeat('c', 64), 'LOL!'); rollback;
-- begin; insert into public.alert_subscriptions (browser_hash, game_slug, entity_ids)
--        values (repeat('c', 64), 'lol', array['user@example.com']); rollback;
-- begin; insert into public.alert_subscriptions (browser_hash, game_slug, entity_ids)
--        values (repeat('c', 64), 'lol', array['010-1234-5678']); rollback;
--
-- ⑧ 중복 제거 · updated_at 갱신 — 기대: entity_ids = {Ashe,bot_duo:lucian-yuumi}
-- insert into public.alert_subscriptions (browser_hash, game_slug, entity_ids)
-- values (repeat('d', 64), 'lol', array['Ashe', 'Ashe', 'bot_duo:lucian-yuumi'])
-- on conflict do nothing;
-- select entity_ids, updated_at from public.alert_subscriptions
-- where browser_hash = repeat('d', 64) and game_slug = 'lol';
-- delete from public.alert_subscriptions where browser_hash = repeat('d', 64);
--
-- ⑨ anon 차단 확인 — 기대: ERROR: permission denied for table alert_subscriptions (트랜잭션 롤백)
-- begin; set local role anon; select count(*) from public.alert_subscriptions; rollback;
-- ============================================================================
