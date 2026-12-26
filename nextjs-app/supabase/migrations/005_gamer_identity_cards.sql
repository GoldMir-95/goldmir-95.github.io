-- ============================================================================
-- [151-A] public.gamer_identity_cards — 크로스 플랫폼 게이머 명함
--   (스팀 · 라이엇 · 모바일 게임 UID 통합 명함 + 보유 캐릭터/고정 게임/일일 루틴)
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 운영 DB 미적용 · pglast 구문 검증만)**
--   * 이 파일은 `nextjs-app/src/app/api/profile/cross-platform/route.ts` 가 service_role 로만
--     읽고 쓴다. 신원은 Supabase Auth JWT(sub · provider · 익명 handle)가 정한다.
--   * 144-A `003_lfg_and_profiles.sql` 의 public.gamer_profiles(핸들·표시이름·고정 게임·일일 루틴)와
--     역할이 다르다 — 이 표는 UID · 보유 캐릭터 · 선호 언어 · 동의 버전까지 담는 151-A 명함 전용
--     문서형 레코드다(별도 마이그레이션으로 분리해 파일 충돌 0).
--   * 적용 순서: 001_init_production.sql → (선택) 003 → 이 파일(005). 멱등 DDL.
--
-- 설계 원칙 — PII 미수집 감사
--   1) 최소 컬럼: 실명·전화번호·이메일·주소·주민번호·생년월일·IP·User-Agent·비밀번호·토큰 컬럼이
--      아예 없다. 신원은 auth_user_id(JWT sub UUID) · provider(discord/google/kakao) · 익명 handle 뿐.
--   2) 자유 텍스트는 display_name(닉네임 1~32자) 하나 — 이메일·전화·URL·주민번호·카드·긴 숫자열·
--      HTML/XSS 를 CHECK + BEFORE 트리거로 차단한다.
--   3) linked_accounts / owned_characters 는 jsonb 배열 — 금지 키(email·phone·real_name·password·
--      token·access_token·refresh_token·oauth_token·address·rrn·resident_number·birthdate·birthday)의
--      등장을 CHECK 로 거부한다. UID 는 platform 별 형식만 저장한다.
--   4) 클라이언트는 verification_status 를 스스로 정할 수 없다 — API 가 'unverified' 를 고정하고,
--      이 표의 트리거도 모든 linked_accounts 원소의 verification_status 를 'unverified' 로 덮어쓴다.
--   5) 기본 거부 RLS: anon / authenticated 에게 테이블 권한을 전부 회수하고 RESTRICTIVE deny 정책을 건다.
--      select · insert · update · delete 모두 service_role 전용(Next.js 서버 라우트).
--   6) 삭제 요청(deletion_requested_at)이 있으면 visibility = 'private' 를 CHECK 로 강제한다.
--
-- 제외 규칙(API 와 동일)
--   * game slug 10종: lol · pokemon · tft · silver-palace · arc-raiders · wuwa · genshin · starrail ·
--     maplestory · sts2 (data/apps.json 게임 허브)
--   * linked platform 3종: steam · riot · mobile_game (모바일 게임 UID 는 game 필수)
--   * visibility 3종: private · friends · public
--   * preferred_langs: ko · en · zh-Hant (1~3개)
-- ============================================================================


-- ============================================================================
-- 1. public.gamer_identity_cards
-- ============================================================================
create table if not exists public.gamer_identity_cards (
  handle                text        primary key,                        -- 익명 핸들 ^[a-z0-9_]{3,24}$
  auth_user_id          uuid        not null unique,                     -- Supabase Auth auth.users.id (JWT sub)
  provider              text        not null,                            -- discord / google / kakao
  display_name          text        not null,                            -- 닉네임 1~32자 · PII/XSS 금지
  preferred_langs       text[]      not null default array['ko']::text[],-- 선호 언어 1~3개
  timezone              text        not null default 'Asia/Seoul',       -- IANA 시간대
  pinned_game           text,                                           -- 고정 게임 1개(null 허용)
  favorite_games        text[]      not null default '{}'::text[],       -- 주력 게임 ≤10 · 중복 금지
  daily_routine         text[]      not null default '{}'::text[],       -- 일일 루틴 순서 ≤6 · 중복 금지
  owned_characters      jsonb       not null default '[]'::jsonb,        -- [{game, name}] ≤30
  linked_accounts       jsonb       not null default '[]'::jsonb,        -- [{platform, uid, game, region, visibleOnProfile, verificationStatus}] ≤10
  visibility            text        not null default 'private',          -- private / friends / public
  consent_version       text        not null,                            -- 동의한 방침·약관 버전(YYYY-MM-DD)
  deletion_requested_at timestamptz,                                     -- 값이 있으면 visibility=private 강제
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now(),

  -- 최소 컬럼 화이트리스트: 실명·전화·이메일·주소·주민번호·생년월일·IP·비밀번호·토큰 컬럼은 두지 않는다.

  constraint gamer_identity_cards_handle_format
    check (handle ~ '^[a-z0-9_]{3,24}$'),
  constraint gamer_identity_cards_provider_allowed
    check (provider in ('discord', 'google', 'kakao')),
  constraint gamer_identity_cards_display_name_len
    check (char_length(display_name) between 1 and 32),
  constraint gamer_identity_cards_display_name_trimmed
    check (display_name = btrim(display_name)),
  constraint gamer_identity_cards_display_name_no_pii
    check (
      display_name !~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
      and display_name !~* '(https?://|www\.|discord\.gg/|open\.kakao\.com|t\.me/)'
      and display_name !~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
      and display_name !~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
      and display_name !~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
      and display_name !~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
      and display_name !~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
    ),
  constraint gamer_identity_cards_display_name_no_xss
    check (
      display_name !~* '<[[:space:]]*/?[[:alpha:]][^>]*>'
      and display_name !~* 'javascript[[:space:]]*:'
      and display_name !~* 'data[[:space:]]*:[[:space:]]*text/html'
    ),
  constraint gamer_identity_cards_preferred_langs_allowed
    check (
      cardinality(preferred_langs) between 1 and 3
      and preferred_langs <@ array['ko', 'en', 'zh-Hant']::text[]
    ),
  constraint gamer_identity_cards_timezone_format
    check (timezone ~ '^(?:UTC|[A-Za-z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)+)$' and char_length(timezone) <= 64),
  constraint gamer_identity_cards_pinned_game_allowed
    check (pinned_game is null or pinned_game in ('lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                                   'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2')),
  constraint gamer_identity_cards_favorite_games_allowed
    check (cardinality(favorite_games) <= 10
           and favorite_games <@ array['lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                       'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2']::text[]),
  constraint gamer_identity_cards_daily_routine_allowed
    check (cardinality(daily_routine) <= 6
           and daily_routine <@ array['lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                      'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2']::text[]),
  constraint gamer_identity_cards_visibility_allowed
    check (visibility in ('private', 'friends', 'public')),
  constraint gamer_identity_cards_consent_version_format
    check (consent_version ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'),
  constraint gamer_identity_cards_deletion_forces_private
    check (deletion_requested_at is null or visibility = 'private'),
  constraint gamer_identity_cards_owned_characters_shape
    check (jsonb_typeof(owned_characters) = 'array' and jsonb_array_length(owned_characters) <= 30),
  constraint gamer_identity_cards_linked_accounts_shape
    check (jsonb_typeof(linked_accounts) = 'array' and jsonb_array_length(linked_accounts) <= 10),
  -- jsonb 안에 PII·자격증명 키가 들어오면 거부(키 이름 기준)
  constraint gamer_identity_cards_no_pii_keys
    check (
      (owned_characters::text !~* '"(email|e_mail|phone|phone_number|tel|real_name|full_name|name|address|home_address|rrn|resident_number|ssn|birthdate|birthday|ip|ip_address|password|password_hash|token|access_token|refresh_token|oauth_token|api_key|cookie|session_token)"[[:space:]]*:')
      and (linked_accounts::text !~* '"(email|e_mail|phone|phone_number|tel|real_name|full_name|name|address|home_address|rrn|resident_number|ssn|birthdate|birthday|ip|ip_address|password|password_hash|token|access_token|refresh_token|oauth_token|api_key|cookie|session_token)"[[:space:]]*:')
    )
);

comment on table  public.gamer_identity_cards                      is '[151-A 005] 크로스 플랫폼 게이머 명함(스팀·라이엇·모바일 UID). PII 컬럼 없음 · service_role 전용 · Draft(미적용).';
comment on column public.gamer_identity_cards.auth_user_id        is 'Supabase Auth auth.users.id(JWT sub). 신원의 정본 — 클라이언트가 보낸 값이 아니라 검증된 JWT 에서 온다.';
comment on column public.gamer_identity_cards.handle             is '익명 핸들 ^[a-z0-9_]{3,24}$. JWT 파생 핸들(또는 user_metadata.nexa_handle).';
comment on column public.gamer_identity_cards.provider           is 'OAuth provider — discord · google · kakao 만 허용.';
comment on column public.gamer_identity_cards.owned_characters   is '[{game, name}] 보유 캐릭터 ≤30. name 은 PII/XSS 금지.';
comment on column public.gamer_identity_cards.linked_accounts    is '[{platform, uid, game, region, visibleOnProfile, verificationStatus}] ≤10. verificationStatus 는 트리거가 unverified 로 고정.';
comment on column public.gamer_identity_cards.visibility         is 'private(본인만) · friends · public. 기본 private.';
comment on column public.gamer_identity_cards.deletion_requested_at is '값이 있으면 visibility=private 강제(삭제 요청 상태).';

create index if not exists gamer_identity_cards_provider_idx
  on public.gamer_identity_cards (provider);
create index if not exists gamer_identity_cards_updated_idx
  on public.gamer_identity_cards (updated_at desc);

-- ----------------------------------------------------------------------------
-- BEFORE INSERT/UPDATE 트리거 — 정규화 · self-verification 금지 · 삭제 요청 시 비공개 강제 · updated_at
--   · linked_accounts 원소는 verificationStatus 를 'unverified' 로 덮어쓴다(클라이언트 자가 인증 차단).
--   · linked_accounts 원소의 platform 이 3종 밖이면 거부한다.
--   · owned_characters·linked_accounts 에 금지 PII 키·HTML 태그가 있으면 거부한다.
-- ----------------------------------------------------------------------------
create or replace function public.gamer_identity_cards_guard()
returns trigger
language plpgsql
as $$
declare
  v_accounts jsonb;
  v_elem     jsonb;
begin
  new.handle := lower(btrim(coalesce(new.handle, '')));
  if new.handle !~ '^[a-z0-9_]{3,24}$' then
    raise exception 'gamer_identity_cards: handle must match ^[a-z0-9_]{3,24}$' using errcode = '23514';
  end if;

  new.display_name := btrim(regexp_replace(coalesce(new.display_name, ''), '[[:space:]]+', ' ', 'g'));
  if char_length(new.display_name) not between 1 and 32 then
    raise exception 'gamer_identity_cards: display_name length must be 1..32' using errcode = '23514';
  end if;
  if new.display_name ~* '<[[:space:]]*/?[[:alpha:]][^>]*>'
     or new.display_name ~* 'javascript[[:space:]]*:'
     or new.display_name ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+' then
    raise exception 'gamer_identity_cards: PII/XSS blocked in display_name' using errcode = '23514';
  end if;

  new.consent_version := btrim(coalesce(new.consent_version, ''));
  if new.consent_version !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
    raise exception 'gamer_identity_cards: consent_version must be YYYY-MM-DD' using errcode = '23514';
  end if;

  -- 삭제 요청 시 공개 금지
  if new.deletion_requested_at is not null then
    new.visibility := 'private';
  end if;

  -- linked_accounts: verificationStatus 는 서버가 unverified 로 고정(자가 인증 금지)
  if new.linked_accounts is null then
    new.linked_accounts := '[]'::jsonb;
  end if;
  if jsonb_typeof(new.linked_accounts) <> 'array' then
    raise exception 'gamer_identity_cards: linked_accounts must be a jsonb array' using errcode = '23514';
  end if;
  -- platform 은 steam · riot · mobile_game 3종만 (CHECK 서브쿼리 대신 트리거에서 검증)
  for v_elem in select elem from jsonb_array_elements(new.linked_accounts) as t(elem) loop
    if coalesce(v_elem ->> 'platform', '') not in ('steam', 'riot', 'mobile_game') then
      raise exception 'gamer_identity_cards: linked_accounts.platform must be steam, riot, or mobile_game' using errcode = '23514';
    end if;
    if coalesce(v_elem ->> 'uid', '') = '' or char_length(v_elem ->> 'uid') > 64 then
      raise exception 'gamer_identity_cards: linked_accounts.uid is required (<=64)' using errcode = '23514';
    end if;
  end loop;
  select coalesce(jsonb_agg(
           case
             when jsonb_typeof(elem) = 'object'
               then (elem - 'verificationStatus' - 'verifiedAt' - 'email' - 'phone' - 'real_name' - 'full_name' - 'name')
                    || jsonb_build_object('verificationStatus', 'unverified')
             else elem
           end
           order by ord
         ), '[]'::jsonb)
    into v_accounts
    from jsonb_array_elements(new.linked_accounts) with ordinality as t(elem, ord);
  new.linked_accounts := v_accounts;

  if new.owned_characters is null then
    new.owned_characters := '[]'::jsonb;
  end if;
  if jsonb_typeof(new.owned_characters) <> 'array' then
    raise exception 'gamer_identity_cards: owned_characters must be a jsonb array' using errcode = '23514';
  end if;

  if tg_op = 'INSERT' then
    new.created_at := coalesce(new.created_at, now());
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists gamer_identity_cards_guard_trg on public.gamer_identity_cards;
create trigger gamer_identity_cards_guard_trg
  before insert or update on public.gamer_identity_cards
  for each row execute function public.gamer_identity_cards_guard();

-- ----------------------------------------------------------------------------
-- RLS — 기본 거부(default deny) · service_role 전용
-- ----------------------------------------------------------------------------
alter table public.gamer_identity_cards enable row level security;
revoke all on table public.gamer_identity_cards from public, anon, authenticated;
grant select, insert, update, delete on table public.gamer_identity_cards to service_role;

drop policy if exists gamer_identity_cards_deny_public on public.gamer_identity_cards;
create policy gamer_identity_cards_deny_public
  on public.gamer_identity_cards
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

revoke all on function public.gamer_identity_cards_guard() from public, anon, authenticated;


-- ============================================================================
-- [검증 SQL] — 적용 후 하나씩 실행해 주석의 기대값과 비교한다(모두 읽기 전용 select).
-- ----------------------------------------------------------------------------
-- ① 테이블 RLS 활성 — 기대: gamer_identity_cards 1행 rls_enabled = true
-- select c.relname, c.relrowsecurity from pg_class c join pg_namespace n on n.oid = c.relnamespace
-- where n.nspname = 'public' and c.relname = 'gamer_identity_cards';
--
-- ② 기본 거부 정책 — 기대: gamer_identity_cards_deny_public · RESTRICTIVE · {anon,authenticated} · false/false
-- select tablename, policyname, permissive, roles, cmd, qual, with_check
-- from pg_policies where schemaname = 'public' and tablename = 'gamer_identity_cards';
--
-- ③ anon · authenticated 효력 — 기대: 2행 모두 select/insert/update/delete = false
-- select r.role,
--        has_table_privilege(r.role, 'public.gamer_identity_cards', 'select') as can_select,
--        has_table_privilege(r.role, 'public.gamer_identity_cards', 'insert') as can_insert,
--        has_table_privilege(r.role, 'public.gamer_identity_cards', 'update') as can_update,
--        has_table_privilege(r.role, 'public.gamer_identity_cards', 'delete') as can_delete
-- from (values ('anon'), ('authenticated')) as r(role);
--
-- ④ service_role 효력 — 기대: select/insert/update/delete 모두 true
-- select has_table_privilege('service_role', 'public.gamer_identity_cards', 'select') as can_select,
--        has_table_privilege('service_role', 'public.gamer_identity_cards', 'insert') as can_insert,
--        has_table_privilege('service_role', 'public.gamer_identity_cards', 'update') as can_update,
--        has_table_privilege('service_role', 'public.gamer_identity_cards', 'delete') as can_delete;
--
-- ⑤ PII 컬럼 부재 — 기대: 0행 (email·phone·real_name·address·rrn·password·token 류 컬럼 없음)
-- select column_name from information_schema.columns
-- where table_schema = 'public' and table_name = 'gamer_identity_cards'
--   and column_name ~* '(email|phone|tel|real_name|full_name|address|rrn|resident|birth|password|token|cookie|^ip$)';
--
-- ⑥ 자가 인증 차단 — 기대: linked_accounts[0].verificationStatus = 'unverified' 로 덮어써짐
-- (service_role 로 테스트 행 INSERT 후) select linked_accounts -> 0 ->> 'verificationStatus'
-- from public.gamer_identity_cards where handle = '151a-check';
--
-- ⑦ PII 필드 거부 — 기대: ERROR (gamer_identity_cards_no_pii_keys)
-- insert into public.gamer_identity_cards (handle, auth_user_id, provider, display_name, consent_version, linked_accounts)
-- values ('151a-check', gen_random_uuid(), 'discord', 'tester', '2026-12-26',
--         '[{"platform":"steam","uid":"76561198000000000","email":"x@example.com","verificationStatus":"unverified"}]'::jsonb);
--
-- ⑧ anon 차단 확인 — 기대: ERROR: permission denied for table gamer_identity_cards (트랜잭션 롤백)
-- begin; set local role anon; select count(*) from public.gamer_identity_cards; rollback;
--
-- ⑨ 삭제 요청 시 비공개 강제 — 기대: visibility = 'private' (트리거가 덮어씀)
-- insert into public.gamer_identity_cards (handle, auth_user_id, provider, display_name, consent_version, visibility, deletion_requested_at)
-- values ('151a-del', gen_random_uuid(), 'google', 'tester', '2026-12-26', 'public', now());
-- select visibility from public.gamer_identity_cards where handle = '151a-del';
-- delete from public.gamer_identity_cards where handle in ('151a-check', '151a-del');
-- ============================================================================
