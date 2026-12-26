-- ============================================================================
-- [제안 초안 · 144-A] 목적 기반 파티 모집(Duo/LFG) · 크로스 플랫폼 게이머 프로필
--   public.lfg_posts · public.gamer_profiles · public.lfg_reports · public.user_blocks
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(미적용 · 실제 Postgres 실행 미검증 · 운영 미노출)**
--   * 이 저장소의 정적 사이트는 Supabase/PostgreSQL 에 연결된 적이 없다(백엔드·DB 없음).
--   * KPI 게이트(docs/130a-kpi-gate-and-lfg-profile-schema.md)는 실측 미수집 PENDING 이라
--     이 스키마를 쓰는 UI·라우트는 운영에 노출하지 않는다.
--   * 실제 프로젝트에 적용하기 전 별도 승인이 필요하다.
--     (Supabase 프로젝트/리전/요금제, 모더레이션 운영자·처리 SLA, 보존 기간, 동의 문구)
--
-- 설계 원칙
--   1) 최소 컬럼: 실명·전화·이메일·계좌·주소·비밀번호·토큰 컬럼을 두지 않는다.
--      작성자·조회자 식별은 익명 핸들(^[a-z0-9_]{3,24}$)만 쓴다 — 프로필 handle 과 같은 형식.
--   2) 만료 필수: lfg_posts.expires_at 은 NOT NULL. created_at < expires_at <= created_at + 24h.
--      기본 TTL 2시간(허용 30분~24시간, 30분 하한은 API 검증 계층 scripts/lfg_safety_and_cleanup.py).
--      expires_at <= now() 인 글은 노출 제외 + cleanup_lfg_posts() 가 status='expired' 로 전환.
--   3) 신고: 서로 다른 신고자 1명당 1건(UNIQUE post_id, reporter_handle) · 자기 신고 거부 ·
--      서로 다른 신고자 3명 이상 누적 시 status='removed' 자동 숨김(트리거 + lfg_report_post RPC).
--   4) 차단: 단방향 저장(blocker -> blocked) · 조회 시 양방향 제외(내가 차단한 사람 + 나를 차단한 사람).
--   5) 동시 정원: lfg_join_slot() 이 slots_filled 비교 후 교체(optimistic compare-and-set)로
--      마지막 한 자리를 두 요청이 동시에 차감하지 못하게 한다(slots_filled <= slots_total CHECK 이중 방어).
--   6) 기본 거부 RLS: anon/authenticated 는 테이블·시퀀스·함수 권한 전부 회수 + RESTRICTIVE deny 정책.
--      INSERT/UPDATE/DELETE/SELECT 는 service_role 전용(Next.js 서버 라우트). security definer 금지.
--
-- 정규화·PII 판정의 레퍼런스 구현: scripts/lfg_safety_and_cleanup.py (validate_post / scan_text)
--   레퍼런스 TS 구현: nextjs-app/src/lib/lfg/safety.ts
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 공용 PII·XSS 판정 헬퍼 — 자유 텍스트에 이메일·전화·주민번호·카드·계좌·외부 링크·HTML 태그가 있으면 true
--   (scripts/search_pii_guard.py · supabase/schema.sql 의 search_events 패턴과 같은 범주 + XSS)
-- ----------------------------------------------------------------------------
create or replace function public.nexa_contains_pii(p_text text)
returns boolean
language sql
immutable
as $$
  select coalesce(
    p_text ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'                                -- 이메일
    or p_text ~* '(https?://|www\.|discord\.gg/|discord\.com/invite|open\.kakao\.com|pf\.kakao\.com|t\.me/|wa\.me/|bit\.ly/|tinyurl\.com/)'
    or p_text ~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'                                      -- 국제·일반 전화
    or p_text ~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'  -- 국내 전화
    or p_text ~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'                                -- 주민등록번호
    or p_text ~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'                 -- 카드번호
    or p_text ~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){9,18}([^0-9]|$)'                      -- 계좌·긴 숫자열(10자리 이상)
    or p_text ~* '<[[:space:]]*/?[[:alpha:]][^>]*>'                                          -- HTML 태그(XSS)
    or p_text ~* 'javascript[[:space:]]*:'                                                   -- javascript: 스킴
    or p_text ~* 'data[[:space:]]*:[[:space:]]*text/html'                                    -- data:text/html
  , false);
$$;

comment on function public.nexa_contains_pii(text) is '[제안 144-A] 자유 텍스트 PII·XSS 판정 헬퍼(트리거 방어층).';

-- ============================================================================
-- 1. public.lfg_posts — 목적 기반 파티 모집 글 (Duo/LFG)
-- ============================================================================
create table if not exists public.lfg_posts (
  id             uuid        primary key default gen_random_uuid(),
  game_slug      text        not null,                         -- data/apps.json 게임 10종 slug
  server_region  text        not null,                         -- 서버/지역 코드 (예: kr, na-east, asia)
  purpose_tag    text        not null,                         -- 목적 태그: 랭크 듀오/증바람 파티/보스 협동/초반 퀘스트 등
  mic_required   boolean     not null default false,           -- 마이크 필수 여부
  slots_total    smallint    not null,                         -- 정원 2~10 (작성자 포함)
  slots_filled   smallint    not null default 1,               -- 현재 인원 0 <= slots_filled <= slots_total
  contact_handle text        not null,                         -- 익명 핸들만(^[a-z0-9_]{3,24}$). 실명·전화·이메일·링크 금지
  expires_at     timestamptz not null default (now() + interval '2 hours'),  -- 기본 2시간 · 최대 24시간
  status         text        not null default 'open',          -- open/full/closed/expired/removed
  report_count   integer     not null default 0,               -- 서로 다른 신고자 수 (3 이상이면 removed)
  created_at     timestamptz not null default now(),

  -- 최소 컬럼 화이트리스트: 실명·전화·이메일·계좌·주소·IP·User-Agent·비밀번호 컬럼은 두지 않는다.

  constraint lfg_posts_game_slug_allowed
    check (game_slug in ('lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                         'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2')),
  constraint lfg_posts_region_format
    check (server_region ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and char_length(server_region) between 2 and 32),
  constraint lfg_posts_purpose_allowed
    check (purpose_tag in ('rank-duo', 'mayhem-party', 'boss-coop', 'early-quest', 'raid-coop', 'other')),
  constraint lfg_posts_slots_total_bounds
    check (slots_total between 2 and 10),
  constraint lfg_posts_slots_filled_bounds
    check (slots_filled >= 0 and slots_filled <= slots_total),
  constraint lfg_posts_status_allowed
    check (status in ('open', 'full', 'closed', 'expired', 'removed')),
  constraint lfg_posts_status_slots_consistent
    check (
      status in ('closed', 'expired', 'removed')
      or (status = 'open' and slots_filled < slots_total)
      or (status = 'full' and slots_filled = slots_total)
    ),
  constraint lfg_posts_contact_handle_format
    check (contact_handle ~ '^[a-z0-9_]{3,24}$'),
  constraint lfg_posts_expires_after_created
    check (expires_at > created_at),
  constraint lfg_posts_ttl_max_24h
    check (expires_at <= created_at + interval '24 hours'),
  constraint lfg_posts_report_count_bounds
    check (report_count between 0 and 1000)
);

comment on table  public.lfg_posts                is '[제안 144-A] 목적 기반 파티 모집(Duo/LFG). 만료 필수·익명 핸들만·PII 컬럼 없음. 실제 적용 전 승인 필요.';
comment on column public.lfg_posts.purpose_tag    is 'rank-duo(랭크 듀오)·mayhem-party(증바람 파티)·boss-coop(보스 협동)·early-quest(초반 퀘스트)·raid-coop(레이드 협동)·other.';
comment on column public.lfg_posts.slots_total    is '파티 정원(작성자 포함) 2~10. slots_filled <= slots_total CHECK 필수.';
comment on column public.lfg_posts.contact_handle is '작성자 익명 핸들만. 실명·전화·이메일·외부 링크 금지(정규식 + 트리거).';
comment on column public.lfg_posts.expires_at     is '만료 시각. 기본 2시간 · 최대 24시간(API 허용 30분~1440분). 지나면 노출 제외·자동 expired.';
comment on column public.lfg_posts.status         is 'open·full·closed·expired·removed. 서로 다른 신고자 3명 이상이면 removed 자동 전환.';
comment on column public.lfg_posts.report_count   is '서로 다른 신고자 수(중복 신고 1회 계산). 3 이상이면 removed.';

create index if not exists lfg_posts_active_game_idx
  on public.lfg_posts (game_slug, server_region, expires_at)
  where status in ('open', 'full') and report_count < 3;
create index if not exists lfg_posts_expiry_idx
  on public.lfg_posts (expires_at)
  where status in ('open', 'full');
create index if not exists lfg_posts_author_created_idx
  on public.lfg_posts (contact_handle, created_at desc);

-- ----------------------------------------------------------------------------
-- lfg_posts BEFORE INSERT/UPDATE 트리거 — 기본값·TTL 상한·익명 핸들·PII·신고수 위조 방지
-- ----------------------------------------------------------------------------
create or replace function public.lfg_posts_guard()
returns trigger
language plpgsql
as $$
begin
  new.contact_handle := lower(btrim(coalesce(new.contact_handle, '')));
  if new.contact_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.contact_handle) then
    raise exception 'lfg_posts: contact_handle must be an anonymous handle (no PII)' using errcode = '23514';
  end if;

  if new.created_at is null then
    new.created_at := now();
  end if;
  if new.expires_at is null then
    new.expires_at := new.created_at + interval '2 hours';
  end if;
  if new.expires_at <= new.created_at then
    raise exception 'lfg_posts: expires_at must be after created_at' using errcode = '23514';
  end if;
  if new.expires_at > new.created_at + interval '24 hours' then
    raise exception 'lfg_posts: expires_at exceeds 24h max TTL' using errcode = '23514';
  end if;

  if new.status is null then
    new.status := case when new.slots_filled >= new.slots_total then 'full' else 'open' end;
  end if;

  -- 클라이언트가 신고 수를 위조해 넣지 못하게 한다(신고 수는 lfg_reports 트리거/RPC 만 올린다).
  -- INSERT 시 정원이 이미 가득 찼는데 기본값 'open' 이 남아 있으면 'full' 로 맞춘다.
  if tg_op = 'INSERT' then
    new.report_count := 0;
    if new.status = 'open' and new.slots_filled >= new.slots_total then
      new.status := 'full';
    end if;
  end if;

  return new;
end;
$$;

drop trigger if exists lfg_posts_guard_trg on public.lfg_posts;
create trigger lfg_posts_guard_trg
  before insert or update on public.lfg_posts
  for each row execute function public.lfg_posts_guard();

-- ============================================================================
-- 2. public.gamer_profiles — 최소 크로스 플랫폼 게이머 프로필
--    고정 게임 1 · 즐겨찾기 게임(최대 10) · 일일 루틴 순서(최대 6) · 플랫폼 태그(최대 10)
--    실명·전화·이메일·계좌·주소·비밀번호·토큰 컬럼 금지! 자유 텍스트는 display_name(닉네임) 1개뿐.
-- ============================================================================
create table if not exists public.gamer_profiles (
  handle                 text        primary key,                     -- 익명 핸들 ^[a-z0-9_]{3,24}$
  display_name           text        not null,                        -- 닉네임 1~32자 · 연락처 패턴 금지
  pinned_game            text,                                        -- 고정 게임 1개(게임 slug) · null 허용
  favorite_games         text[]      not null default '{}'::text[],   -- 즐겨찾기 게임 slug · 최대 10 · 중복 금지
  daily_routine          text[]      not null default '{}'::text[],   -- 일일 루틴 순서(게임 slug) · 최대 6 · 중복 금지
  platform_tags          text[]      not null default '{}'::text[],   -- 플랫폼 태그 · 최대 10 · 중복 금지
  visibility             text        not null default 'private',      -- private / friends / public
  deletion_requested_at  timestamptz,                                 -- 값이 있으면 비공개 강제(삭제 요청)
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now(),

  -- 최소 컬럼 화이트리스트: 실명(full_name/real_name)·전화·이메일·계좌·주소·주민번호·비밀번호·토큰 컬럼 없음.

  constraint gamer_profiles_handle_format
    check (handle ~ '^[a-z0-9_]{3,24}$'),
  constraint gamer_profiles_display_name_len
    check (char_length(display_name) between 1 and 32),
  constraint gamer_profiles_pinned_game_allowed
    check (pinned_game is null or pinned_game in ('lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                                   'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2')),
  constraint gamer_profiles_favorite_games_allowed
    check (cardinality(favorite_games) <= 10
           and favorite_games <@ array['lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                       'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2']::text[]),
  constraint gamer_profiles_daily_routine_allowed
    check (cardinality(daily_routine) <= 6
           and daily_routine <@ array['lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                                      'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2']::text[]),
  constraint gamer_profiles_platform_tags_allowed
    check (cardinality(platform_tags) <= 10
           and platform_tags <@ array['steam', 'epic', 'riot', 'xbox', 'playstation', 'nintendo',
                                      'battlenet', 'kakao', 'naver', 'discord', 'google', 'apple']::text[]),
  constraint gamer_profiles_visibility_allowed
    check (visibility in ('private', 'friends', 'public')),
  constraint gamer_profiles_deletion_forces_private
    check (deletion_requested_at is null or visibility = 'private')
);

comment on table  public.gamer_profiles                    is '[제안 144-A] 최소 크로스 플랫폼 게이머 프로필. 게임 slug·플랫폼 태그만 — PII 컬럼 없음. 실제 적용 전 승인 필요.';
comment on column public.gamer_profiles.pinned_game        is '고정 게임 1개(game slug). null = 미설정.';
comment on column public.gamer_profiles.favorite_games     is '즐겨찾기 게임 slug 배열. 최대 10 · 중복 금지(트리거에서 제거).';
comment on column public.gamer_profiles.daily_routine      is '일일 루틴 순서(게임 slug). 최대 6 · 중복 금지(트리거에서 제거).';
comment on column public.gamer_profiles.platform_tags      is '플랫폼 태그(steam·riot·xbox…). 최대 10 · 계정 연동·자격증명 아님.';
comment on column public.gamer_profiles.visibility         is 'private(본인만)·friends·public. 기본 private.';
comment on column public.gamer_profiles.deletion_requested_at is '값이 있으면 visibility=private 강제(삭제 요청 상태).';

-- ----------------------------------------------------------------------------
-- gamer_profiles BEFORE INSERT/UPDATE 트리거 — 핸들·닉네임 PII/XSS · 배열 중복 제거 · updated_at
-- ----------------------------------------------------------------------------
create or replace function public.gamer_profiles_guard()
returns trigger
language plpgsql
as $$
declare
  v_favorite_games text[];
  v_daily_routine  text[];
  v_platform_tags  text[];
begin
  new.handle := lower(btrim(coalesce(new.handle, '')));
  if new.handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.handle) then
    raise exception 'gamer_profiles: handle must be an anonymous handle (no PII)' using errcode = '23514';
  end if;

  new.display_name := btrim(regexp_replace(coalesce(new.display_name, ''), '[[:space:]]+', ' ', 'g'));
  if char_length(new.display_name) not between 1 and 32 then
    raise exception 'gamer_profiles: display_name length must be 1..32' using errcode = '23514';
  end if;
  if public.nexa_contains_pii(new.display_name) then
    raise exception 'gamer_profiles: PII/XSS blocked in display_name' using errcode = '23514';
  end if;

  -- 배열 중복 제거(순서는 유지)
  select coalesce(array_agg(g order by first_pos), '{}'::text[])
    into v_favorite_games
    from (select g, min(ord) as first_pos
            from unnest(coalesce(new.favorite_games, '{}'::text[])) with ordinality as t(g, ord)
           group by g) s;
  select coalesce(array_agg(g order by first_pos), '{}'::text[])
    into v_daily_routine
    from (select g, min(ord) as first_pos
            from unnest(coalesce(new.daily_routine, '{}'::text[])) with ordinality as t(g, ord)
           group by g) s;
  select coalesce(array_agg(g order by first_pos), '{}'::text[])
    into v_platform_tags
    from (select g, min(ord) as first_pos
            from unnest(coalesce(new.platform_tags, '{}'::text[])) with ordinality as t(g, ord)
           group by g) s;
  new.favorite_games := v_favorite_games;
  new.daily_routine  := v_daily_routine;
  new.platform_tags  := v_platform_tags;

  if new.deletion_requested_at is not null then
    new.visibility := 'private';
  end if;
  if new.created_at is null then
    new.created_at := now();
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists gamer_profiles_guard_trg on public.gamer_profiles;
create trigger gamer_profiles_guard_trg
  before insert or update on public.gamer_profiles
  for each row execute function public.gamer_profiles_guard();

-- ============================================================================
-- 3. public.lfg_reports — 신고 (중복 신고 방지 UNIQUE · 자기 신고 거부 · 3명 이상 자동 숨김)
-- ============================================================================
create table if not exists public.lfg_reports (
  id               bigserial   primary key,
  post_id          uuid        not null references public.lfg_posts (id) on delete cascade,
  reporter_handle  text        not null,                       -- 익명 핸들만
  reason           text        not null,                       -- spam/abuse/pii/scam/off_topic/other
  created_at       timestamptz not null default now(),

  constraint lfg_reports_reason_allowed
    check (reason in ('spam', 'abuse', 'pii', 'scam', 'off_topic', 'other')),
  constraint lfg_reports_reporter_handle_format
    check (reporter_handle ~ '^[a-z0-9_]{3,24}$'),
  -- 같은 신고자는 같은 글을 1번만 신고할 수 있다(중복 신고 카운트 방지).
  constraint lfg_reports_one_per_reporter_key
    unique (post_id, reporter_handle)
);

comment on table  public.lfg_reports is '[제안 144-A] LFG 모집글 신고. 서로 다른 신고자 3명 이상이면 lfg_posts.status=removed. 중복 신고는 UNIQUE 로 차단.';

create index if not exists lfg_reports_post_idx on public.lfg_reports (post_id);
create index if not exists lfg_reports_reporter_idx on public.lfg_reports (reporter_handle, created_at desc);

-- ----------------------------------------------------------------------------
-- lfg_reports BEFORE INSERT 트리거 — 핸들 정규화·PII 차단·자기 신고 거부
-- ----------------------------------------------------------------------------
create or replace function public.lfg_reports_guard()
returns trigger
language plpgsql
as $$
declare
  v_author text;
begin
  new.reporter_handle := lower(btrim(coalesce(new.reporter_handle, '')));
  if new.reporter_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.reporter_handle) then
    raise exception 'lfg_reports: reporter_handle must be an anonymous handle' using errcode = '23514';
  end if;

  select p.contact_handle into v_author from public.lfg_posts p where p.id = new.post_id;
  if v_author is null then
    raise exception 'lfg_reports: post not found' using errcode = '23503';
  end if;
  if v_author = new.reporter_handle then
    raise exception 'lfg_reports: self-report blocked' using errcode = '23514';
  end if;

  if new.created_at is null then
    new.created_at := now();
  end if;
  return new;
end;
$$;

drop trigger if exists lfg_reports_guard_trg on public.lfg_reports;
create trigger lfg_reports_guard_trg
  before insert on public.lfg_reports
  for each row execute function public.lfg_reports_guard();

-- ----------------------------------------------------------------------------
-- lfg_reports AFTER INSERT 트리거 — 서로 다른 신고자 수 재계산 · 3명 이상이면 자동 removed
--   (직접 INSERT 경로의 방어층. API 는 lfg_report_post() RPC 를 쓴다.)
-- ----------------------------------------------------------------------------
create or replace function public.lfg_reports_apply()
returns trigger
language plpgsql
as $$
declare
  v_count integer;
begin
  select count(distinct r.reporter_handle) into v_count
    from public.lfg_reports r
   where r.post_id = new.post_id;

  update public.lfg_posts p
     set report_count = v_count,
         status = case
                    when v_count >= 3 and p.status in ('open', 'full') then 'removed'
                    else p.status
                  end
   where p.id = new.post_id;

  return new;
end;
$$;

drop trigger if exists lfg_reports_apply_trg on public.lfg_reports;
create trigger lfg_reports_apply_trg
  after insert on public.lfg_reports
  for each row execute function public.lfg_reports_apply();

-- ============================================================================
-- 4. public.user_blocks — 사용자 차단 (단방향 저장 · 조회 시 양방향 제외)
-- ============================================================================
create table if not exists public.user_blocks (
  id              bigserial   primary key,
  blocker_handle  text        not null,                 -- 차단한 사람(익명 핸들)
  blocked_handle  text        not null,                 -- 차단된 사람(익명 핸들)
  created_at      timestamptz not null default now(),

  constraint user_blocks_handle_format
    check (blocker_handle ~ '^[a-z0-9_]{3,24}$' and blocked_handle ~ '^[a-z0-9_]{3,24}$'),
  constraint user_blocks_no_self
    check (blocker_handle <> blocked_handle),
  constraint user_blocks_unique_pair
    unique (blocker_handle, blocked_handle)
);

comment on table  public.user_blocks is '[제안 144-A] 사용자 차단(단방향 저장). 노출 조회(lfg_list_visible·lfg_join_slot)에서 양방향(내가 차단 + 나를 차단)으로 제외한다.';
comment on column public.user_blocks.blocked_handle is '차단 목록은 조회자 비공개이며 모집글에 저장하지 않는다.';

create index if not exists user_blocks_blocker_idx on public.user_blocks (blocker_handle);
create index if not exists user_blocks_blocked_idx on public.user_blocks (blocked_handle);

create or replace function public.user_blocks_guard()
returns trigger
language plpgsql
as $$
begin
  new.blocker_handle := lower(btrim(coalesce(new.blocker_handle, '')));
  new.blocked_handle := lower(btrim(coalesce(new.blocked_handle, '')));
  if new.blocker_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.blocker_handle)
     or new.blocked_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.blocked_handle) then
    raise exception 'user_blocks: anonymous handles only' using errcode = '23514';
  end if;
  if new.blocker_handle = new.blocked_handle then
    raise exception 'user_blocks: self-block blocked' using errcode = '23514';
  end if;
  if new.created_at is null then
    new.created_at := now();
  end if;
  return new;
end;
$$;

drop trigger if exists user_blocks_guard_trg on public.user_blocks;
create trigger user_blocks_guard_trg
  before insert or update on public.user_blocks
  for each row execute function public.user_blocks_guard();

-- ============================================================================
-- 5. 노출·참여·신고·청소 함수 (SECURITY DEFINER 금지 · 호출 권한은 service_role 전용)
-- ============================================================================

-- 5.1 노출 목록 — 만료(expires_at <= p_now) · removed · 신고 3명 이상 · 차단 양방향 제외
create or replace function public.lfg_list_visible(
  p_viewer_handle text,
  p_game_slug     text default null,
  p_now           timestamptz default now()
) returns setof public.lfg_posts
language sql
stable
as $$
  select p.*
    from public.lfg_posts p
   where p.status in ('open', 'full')
     and p.expires_at > p_now
     and p.report_count < 3
     and (p_game_slug is null or p.game_slug = p_game_slug)
     and not exists (
       select 1
         from public.user_blocks b
        where (b.blocker_handle = coalesce(p_viewer_handle, '') and b.blocked_handle = p.contact_handle)
           or (b.blocker_handle = p.contact_handle and b.blocked_handle = coalesce(p_viewer_handle, ''))
     )
   order by p.created_at desc;
$$;

comment on function public.lfg_list_visible(text, text, timestamptz) is '[제안 144-A] 공개 목록. 만료·removed·신고 3명 이상·차단(양방향)을 제외한다.';

-- 5.2 한 자리 참여 — 낙관적 동시성(compare-and-set): slots_filled 가 기대값과 같을 때만 1 증가.
--     0행 반환 = 409 Conflict (다른 요청이 먼저 차감 · 마감 · 만료 · 차단).
create or replace function public.lfg_join_slot(
  p_post_id         uuid,
  p_expected_filled smallint,
  p_viewer_handle   text,
  p_now             timestamptz default now()
) returns setof public.lfg_posts
language sql
as $$
  update public.lfg_posts p
     set slots_filled = p.slots_filled + 1,
         status = case when p.slots_filled + 1 >= p.slots_total then 'full' else 'open' end
   where p.id = p_post_id
     and p.status = 'open'
     and p.expires_at > p_now
     and p.report_count < 3
     and p.slots_filled = p_expected_filled
     and p.slots_filled < p.slots_total
     and p.contact_handle <> coalesce(p_viewer_handle, '')
     and not exists (
       select 1
         from public.user_blocks b
        where (b.blocker_handle = coalesce(p_viewer_handle, '') and b.blocked_handle = p.contact_handle)
           or (b.blocker_handle = p.contact_handle and b.blocked_handle = coalesce(p_viewer_handle, ''))
     )
  returning p.*;
$$;

comment on function public.lfg_join_slot(uuid, smallint, text, timestamptz) is '[제안 144-A] 한 자리 참여. slots_filled = p_expected_filled 일 때만 1 증가(동시 정원 초과 방지). 0행 = 409.';

-- 5.3 신고 — 중복 신고 1회 처리 · 자기 신고 거부 · 서로 다른 신고자 3명 이상이면 removed
--     반환: {ok, code, duplicate, report_count, status, auto_removed}
create or replace function public.lfg_report_post(
  p_post_id         uuid,
  p_reporter_handle text,
  p_reason          text,
  p_now             timestamptz default now()
) returns jsonb
language plpgsql
as $$
declare
  v_handle text := lower(btrim(coalesce(p_reporter_handle, '')));
  v_post   public.lfg_posts%rowtype;
  v_count  integer;
  v_status text;
begin
  if v_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(v_handle) then
    return jsonb_build_object('ok', false, 'code', 'invalid_handle');
  end if;
  if p_reason is null or p_reason not in ('spam', 'abuse', 'pii', 'scam', 'off_topic', 'other') then
    return jsonb_build_object('ok', false, 'code', 'invalid_reason');
  end if;

  select * into v_post from public.lfg_posts p where p.id = p_post_id for update;
  if not found then
    return jsonb_build_object('ok', false, 'code', 'not_found');
  end if;
  if v_post.contact_handle = v_handle then
    return jsonb_build_object('ok', false, 'code', 'self_report');
  end if;
  if v_post.status in ('removed', 'closed', 'expired') or v_post.expires_at <= coalesce(p_now, now()) then
    return jsonb_build_object('ok', false, 'code', 'post_closed', 'report_count', v_post.report_count, 'status', v_post.status);
  end if;
  if exists (
    select 1 from public.lfg_reports r
     where r.post_id = p_post_id and r.reporter_handle = v_handle
  ) then
    return jsonb_build_object('ok', true, 'duplicate', true, 'code', 'duplicate_report',
                              'report_count', v_post.report_count, 'status', v_post.status, 'auto_removed', false);
  end if;

  insert into public.lfg_reports (post_id, reporter_handle, reason, created_at)
  values (p_post_id, v_handle, p_reason, coalesce(p_now, now()));

  select count(distinct r.reporter_handle) into v_count
    from public.lfg_reports r where r.post_id = p_post_id;
  v_status := case when v_count >= 3 then 'removed' else v_post.status end;

  update public.lfg_posts
     set report_count = v_count,
         status = case when v_count >= 3 then 'removed' else status end
   where id = p_post_id;

  return jsonb_build_object('ok', true, 'duplicate', false, 'code', 'reported',
                            'report_count', v_count, 'status', v_status, 'auto_removed', (v_count >= 3));
end;
$$;

comment on function public.lfg_report_post(uuid, text, text, timestamptz) is '[제안 144-A] 신고 처리 RPC. 중복 신고는 duplicate=true, 서로 다른 신고자 3명 이상이면 status=removed.';

-- 5.4 만료 자동 청소 — ① expires_at <= p_now 인 open/full 글을 expired 로 전환
--                        ② expired/closed/removed 이고 expires_at <= p_now - 보관 기간 인 행 삭제
--   호출 예(외부 스케줄러, 예: Supabase Scheduled Function 5~10분 간격):
--     select * from public.cleanup_lfg_posts();                       -- 기본 7일 보관
--     select * from public.cleanup_lfg_posts(interval '3 days');      -- 보관 3일
--   ※ pg_cron 은 이 마이그레이션에서 활성화하지 않는다(프로젝트 설정·승인 필요).
create or replace function public.cleanup_lfg_posts(
  p_retention interval  default interval '7 days',
  p_now       timestamptz default now()
) returns table (expired_count integer, purged_count integer)
language plpgsql
as $$
declare
  v_expired integer := 0;
  v_purged  integer := 0;
begin
  if p_retention < interval '0 days' or p_retention > interval '30 days' then
    raise exception 'cleanup_lfg_posts: retention must be 0..30 days' using errcode = '22023';
  end if;

  update public.lfg_posts p
     set status = 'expired'
   where p.status in ('open', 'full')
     and p.expires_at <= p_now;
  get diagnostics v_expired = row_count;

  delete from public.lfg_posts p
   where p.status in ('expired', 'closed', 'removed')
     and p.expires_at <= p_now - p_retention;
  get diagnostics v_purged = row_count;

  return query select v_expired, v_purged;
end;
$$;

comment on function public.cleanup_lfg_posts(interval, timestamptz) is '[제안 144-A] 만료 청소. open/full + expires_at <= now → expired, 보관 기간(기본 7일) 지난 expired/closed/removed 행 삭제.';

-- ============================================================================
-- 6. 기본 거부 RLS · 권한 (anon/authenticated 직접 write 차단 · service_role 전용)
-- ============================================================================
alter table public.lfg_posts      enable row level security;
alter table public.gamer_profiles enable row level security;
alter table public.lfg_reports    enable row level security;
alter table public.user_blocks    enable row level security;

-- 테이블·시퀀스 권한 전부 회수 후 service_role 전용 부여
revoke all on table public.lfg_posts      from anon, authenticated;
revoke all on table public.gamer_profiles from anon, authenticated;
revoke all on table public.lfg_reports    from anon, authenticated;
revoke all on table public.user_blocks    from anon, authenticated;
revoke all on sequence public.lfg_reports_id_seq from anon, authenticated;
revoke all on sequence public.user_blocks_id_seq from anon, authenticated;

grant select, insert, update, delete on table public.lfg_posts      to service_role;
grant select, insert, update, delete on table public.gamer_profiles to service_role;
grant select, insert, update, delete on table public.lfg_reports    to service_role;
grant select, insert, update, delete on table public.user_blocks    to service_role;
grant usage, select on sequence public.lfg_reports_id_seq to service_role;
grant usage, select on sequence public.user_blocks_id_seq to service_role;

-- 기본 거부(deny-all) 정책: anon / authenticated 는 어떤 행도 읽고 쓸 수 없다.
drop policy if exists lfg_posts_deny_public on public.lfg_posts;
create policy lfg_posts_deny_public
  on public.lfg_posts
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

drop policy if exists gamer_profiles_deny_public on public.gamer_profiles;
create policy gamer_profiles_deny_public
  on public.gamer_profiles
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

drop policy if exists lfg_reports_deny_public on public.lfg_reports;
create policy lfg_reports_deny_public
  on public.lfg_reports
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

drop policy if exists user_blocks_deny_public on public.user_blocks;
create policy user_blocks_deny_public
  on public.user_blocks
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

-- 함수 실행 권한: PUBLIC/anon/authenticated 회수 → service_role 전용
revoke all on function public.nexa_contains_pii(text) from public, anon, authenticated;
revoke all on function public.lfg_posts_guard() from public, anon, authenticated;
revoke all on function public.gamer_profiles_guard() from public, anon, authenticated;
revoke all on function public.lfg_reports_guard() from public, anon, authenticated;
revoke all on function public.lfg_reports_apply() from public, anon, authenticated;
revoke all on function public.user_blocks_guard() from public, anon, authenticated;
revoke all on function public.lfg_list_visible(text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.lfg_join_slot(uuid, smallint, text, timestamptz) from public, anon, authenticated;
revoke all on function public.lfg_report_post(uuid, text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.cleanup_lfg_posts(interval, timestamptz) from public, anon, authenticated;

grant execute on function public.lfg_list_visible(text, text, timestamptz) to service_role;
grant execute on function public.lfg_join_slot(uuid, smallint, text, timestamptz) to service_role;
grant execute on function public.lfg_report_post(uuid, text, text, timestamptz) to service_role;
grant execute on function public.cleanup_lfg_posts(interval, timestamptz) to service_role;

-- ============================================================================
-- 7. 보존·운영 메모(제안 · 미구현)
--   * cleanup_lfg_posts() 는 service_role 또는 운영 스케줄러가 5~10분 간격으로 호출한다.
--   * 삭제된 글의 신고 행(lfg_reports)은 ON DELETE CASCADE 로 함께 정리된다.
--   * user_blocks 는 보존 기간 정책 확정 전까지 자동 삭제하지 않는다.
--   * lfg_reports·user_blocks·gamer_profiles 에 대한 운영자 조회는 service_role(서버)만 가능하다.
-- ============================================================================
