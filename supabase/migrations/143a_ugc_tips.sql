-- ============================================================================
-- [제안 초안 · 143-A] NEXA 미니멀 UGC — 한줄 팁 · 추천 카운터(helpful_count) 최소 스키마
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(미적용 · 실제 Postgres 실행 미검증)**
--   * 기준: 116-A supabase/schema.sql(public.search_events) · 지시 보드 §4 143-A
--   * 1차 검증 KPI 게이트(첫 검색 브라우저 >= 200 · 14일 KST 재검색률 >= 15.0%)를
--     통과한 게임에만 선택적으로 오픈한다 → public.game_tip_features.feature_enabled
--     (기본 false · KPI PASS 일 때만 true 허용).
--   * 클라이언트는 Supabase 를 직접 호출하지 않는다. 읽기·쓰기는 Edge Function/서버의
--     service_role 전용이며 anon/authenticated 는 기본 거부(RESTRICTIVE deny)다.
--   * 방어 모듈 레퍼런스: scripts/ugc_moderation_guard.py
--     (길이 120자 · XSS · PII · 금칙어 · 슬라이딩 윈도우 레이트 리밋 분당 3/일당 10)
--   * 공개 UGC 이므로 원문 IP·브라우저 ID·이메일·이름 컬럼은 두지 않는다.
--     author_hash / voter_hash 는 서버가 만든 비가역 SHA-256 해시만 저장한다.
--   * 실측 데이터 시드(INSERT)는 이 파일에 없다 — 게임 플래그는 기본 닫힘(false)이다.
-- ============================================================================


-- ----------------------------------------------------------------------------
-- 1) public.game_tip_features — 게임별 선택 오픈 플래그 (기본 닫힘)
-- ----------------------------------------------------------------------------
create table if not exists public.game_tip_features (
  game_slug        text        primary key,
  feature_enabled  boolean     not null default false,
  kpi_decision     text        not null default 'PENDING_DATA',
  updated_at       timestamptz not null default now(),

  constraint game_tip_features_slug_format
    check (char_length(game_slug) between 1 and 40
           and game_slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  constraint game_tip_features_decision_allowed
    check (kpi_decision in ('PASS', 'FAIL', 'PENDING_DATA')),
  -- KPI PASS 게임만 오픈할 수 있다 (미측정 PENDING_DATA · 미달 FAIL 은 강제 닫힘).
  constraint game_tip_features_open_requires_kpi_pass
    check (not feature_enabled or kpi_decision = 'PASS')
);

comment on table  public.game_tip_features               is '[제안 143-A] 게임별 한줄 팁 기능 선택 오픈 플래그. 기본 false(닫힘). KPI PASS 게임만 켤 수 있다.';
comment on column public.game_tip_features.feature_enabled is 'true 인 게임에만 game_tips INSERT 허용. 기본 false.';
comment on column public.game_tip_features.kpi_decision    is 'scripts/evaluate_kpi_gate.py 판정값(PASS/FAIL/PENDING_DATA).';


-- ----------------------------------------------------------------------------
-- 2) public.game_tips — 한줄 팁 (1~120자 · HTML 금지 · PII 금지)
-- ----------------------------------------------------------------------------
create table if not exists public.game_tips (
  id             bigserial   primary key,
  game_slug      text        not null,
  body           text        not null,
  status         text        not null default 'pending',
  author_hash    text        not null,
  helpful_count  integer     not null default 0,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),

  constraint game_tips_game_slug_fk
    foreign key (game_slug) references public.game_tip_features (game_slug) on delete restrict,

  -- 길이 제한: 1~120자 · 앞뒤 공백 없음 (정규화는 BEFORE 트리거가 먼저 한다)
  constraint game_tips_body_len
    check (char_length(body) between 1 and 120),
  constraint game_tips_body_trimmed
    check (body = btrim(body)),

  -- XSS 차단: HTML 태그 괄호·스크립트 스킴·이벤트 핸들러·제어문자 금지 (평문 한 줄만)
  constraint game_tips_body_no_html
    check (body !~ '[<>]'),
  constraint game_tips_body_no_script_scheme
    check (body !~* '(javascript|vbscript|data)[[:space:]]*:'),
  constraint game_tips_body_no_event_handler
    check (body !~* '(^|[^a-z0-9])on(click|dblclick|load|error|mouseover|mouseout|mousemove|mousedown|mouseup|focus|blur|input|change|submit|keydown|keyup|keypress|pointerdown|pointerover|pointerup|touchstart|touchmove|touchend|scroll|wheel|animationstart|animationend|transitionend|toggle|contextmenu|copy|cut|paste|drag|drop)[a-z]*[[:space:]]*='),
  constraint game_tips_body_no_control_chars
    check (body !~ '[[:cntrl:]]'),

  -- PII 차단 CHECK (scripts/ugc_moderation_guard.py · 116-A search_events 와 같은 범주)
  constraint game_tips_body_no_email
    check (body !~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'),
  constraint game_tips_body_no_url
    check (body !~* '(https?://|www\.)'),
  constraint game_tips_body_no_phone
    check (
      -- 국제·일반: 숫자 9개 이상 (010-1234-5678 · +82 10-1234-5678 · +1 (415) 555-2671)
      body !~* '(^|[^0-9])\+?[0-9]([-.[:space:]()]{0,2}[0-9]){8,}'
      -- 국내 지역·휴대: 0으로 시작 (02-123-4567 · 010-1234-5678 · 01012345678)
      and body !~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
      -- 국내 대표번호: 1588-1234 등
      and body !~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
    ),
  constraint game_tips_body_no_rrn_card
    check (
      -- 주민등록번호: 6자리-7자리 (900101-1234567 / 9001011234567)
      body !~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
      -- 카드번호: 4자리 묶음 3개 + 1~4자리 (4111-1111-1111-1111)
      and body !~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
      -- 긴 숫자열: 13~19자리 (구분자 허용)
      and body !~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
    ),

  constraint game_tips_status_allowed
    check (status in ('pending', 'published', 'hidden', 'rejected')),
  constraint game_tips_author_hash_format
    check (author_hash ~ '^[a-f0-9]{32,64}$'),
  constraint game_tips_helpful_count_nonneg
    check (helpful_count >= 0)
);

comment on table  public.game_tips              is '[제안 143-A] 한줄 팁(1~120자·평문·PII 금지). 상태 pending→published 검수 후 노출.';
comment on column public.game_tips.game_slug    is '게임 slug (public.game_tip_features.game_slug FK). feature_enabled=true 인 게임만 INSERT 가능.';
comment on column public.game_tips.body         is '정규화된 한 줄 팁. 1~120자 · HTML/PII 금지.';
comment on column public.game_tips.status       is 'pending | published | hidden | rejected. 기본 pending.';
comment on column public.game_tips.author_hash  is '작성자 브라우저/IP 의 비가역 SHA-256 해시(원문 저장 금지). 레이트 리밋·중복 판정용.';
comment on column public.game_tips.helpful_count is '중복 추천 방지 UNIQUE(game_tip_votes.tip_id, voter_hash)를 통과한 추천 수. AFTER INSERT/DELETE 트리거가 증감한다.';


-- ----------------------------------------------------------------------------
-- 3) public.game_tip_votes — 추천(도움이 됐어요) · 중복 추천 방지 UNIQUE
-- ----------------------------------------------------------------------------
create table if not exists public.game_tip_votes (
  id          bigserial   primary key,
  tip_id      bigint      not null,
  voter_hash  text        not null,
  created_at  timestamptz not null default now(),

  constraint game_tip_votes_tip_fk
    foreign key (tip_id) references public.game_tips (id) on delete cascade,
  -- 중복 추천 방지: 같은 팁에 같은 투표자 해시는 1회만
  constraint game_tip_votes_one_per_voter
    unique (tip_id, voter_hash),
  constraint game_tip_votes_voter_hash_format
    check (voter_hash ~ '^[a-f0-9]{32,64}$')
);

comment on table  public.game_tip_votes            is '[제안 143-A] 한줄 팁 추천. UNIQUE(tip_id, voter_hash)로 중복 추천을 DB에서 막는다.';
comment on column public.game_tip_votes.voter_hash is '추천자 브라우저/IP 의 비가역 SHA-256 해시(원문 저장 금지).';


-- ----------------------------------------------------------------------------
-- 4) 인덱스
-- ----------------------------------------------------------------------------
-- 게임별 published 목록(추천순·최신순)
create index if not exists game_tips_published_idx
  on public.game_tips (game_slug, helpful_count desc, created_at desc)
  where status = 'published';
-- 게임별 상태 필터(검수 큐 pending)
create index if not exists game_tips_game_status_created_idx
  on public.game_tips (game_slug, status, created_at desc);
-- 작성자 해시별 최근 작성(레이트 리밋·중복 점검)
create index if not exists game_tips_author_created_idx
  on public.game_tips (author_hash, created_at desc);
-- 추천자 해시별 최근 추천(레이트 리밋)
create index if not exists game_tip_votes_voter_created_idx
  on public.game_tip_votes (voter_hash, created_at desc);


-- ----------------------------------------------------------------------------
-- 5) 트리거 — 본문 정규화 · 기능 오픈 게이트 · published 추천만 · helpful_count 증감
-- ----------------------------------------------------------------------------
-- 5.1 본문 공백 정규화(연속 공백 → 1칸, 앞뒤 trim) + updated_at 갱신.
--     길이·HTML·PII CHECK 는 정규화 뒤 값에 대해 검사된다.
create or replace function public.game_tips_normalize_body()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if new.body is not null then
    new.body := btrim(regexp_replace(new.body, '[[:space:]]+', ' ', 'g'));
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists game_tips_normalize_body_trg on public.game_tips;
create trigger game_tips_normalize_body_trg
  before insert or update of body on public.game_tips
  for each row execute function public.game_tips_normalize_body();

-- 5.2 기능 오픈 게이트: feature_enabled=true 인 게임에만 팁 INSERT 허용(기본 거부).
create or replace function public.game_tips_enforce_feature_enabled()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  is_enabled boolean;
begin
  select coalesce(bool_or(f.feature_enabled), false)
    into is_enabled
    from public.game_tip_features f
   where f.game_slug = new.game_slug;
  if not is_enabled then
    raise exception 'game tips are not enabled for game %', new.game_slug
      using errcode = '23514';
  end if;
  return new;
end;
$$;

drop trigger if exists game_tips_enforce_feature_enabled_trg on public.game_tips;
create trigger game_tips_enforce_feature_enabled_trg
  before insert on public.game_tips
  for each row execute function public.game_tips_enforce_feature_enabled();

-- 5.3 추천은 published 상태인 팁에만 허용.
create or replace function public.game_tip_votes_require_published()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  tip_status text;
begin
  select t.status into tip_status
    from public.game_tips t
   where t.id = new.tip_id;
  if tip_status is null then
    raise exception 'tip % does not exist', new.tip_id
      using errcode = '23503';
  end if;
  if tip_status <> 'published' then
    raise exception 'tip % is not published (status=%)', new.tip_id, tip_status
      using errcode = '23514';
  end if;
  return new;
end;
$$;

drop trigger if exists game_tip_votes_require_published_trg on public.game_tip_votes;
create trigger game_tip_votes_require_published_trg
  before insert on public.game_tip_votes
  for each row execute function public.game_tip_votes_require_published();

-- 5.4 helpful_count 증감 — UNIQUE 를 통과한 INSERT 마다 +1, DELETE 마다 -1(0 미만 금지).
create or replace function public.game_tip_votes_sync_helpful_count()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  if tg_op = 'INSERT' then
    update public.game_tips
       set helpful_count = helpful_count + 1,
           updated_at = now()
     where id = new.tip_id;
    return new;
  elsif tg_op = 'DELETE' then
    update public.game_tips
       set helpful_count = greatest(helpful_count - 1, 0),
           updated_at = now()
     where id = old.tip_id;
    return old;
  end if;
  return null;
end;
$$;

drop trigger if exists game_tip_votes_sync_helpful_count_trg on public.game_tip_votes;
create trigger game_tip_votes_sync_helpful_count_trg
  after insert or delete on public.game_tip_votes
  for each row execute function public.game_tip_votes_sync_helpful_count();

-- 5.5 feature 플래그 updated_at 갱신.
create or replace function public.game_tip_features_touch()
returns trigger
language plpgsql
set search_path = public
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists game_tip_features_touch_trg on public.game_tip_features;
create trigger game_tip_features_touch_trg
  before update on public.game_tip_features
  for each row execute function public.game_tip_features_touch();


-- ----------------------------------------------------------------------------
-- 6) RLS — 기본 거부(default deny) · service_role 전용 write
--    anon/authenticated 는 읽기도 쓰기도 불가. 모든 접근은 서버(service_role) 경유.
-- ----------------------------------------------------------------------------
alter table public.game_tip_features enable row level security;
alter table public.game_tips         enable row level security;
alter table public.game_tip_votes    enable row level security;

revoke all on table public.game_tip_features from anon, authenticated;
revoke all on table public.game_tips         from anon, authenticated;
revoke all on table public.game_tip_votes    from anon, authenticated;
revoke all on sequence public.game_tips_id_seq      from anon, authenticated;
revoke all on sequence public.game_tip_votes_id_seq from anon, authenticated;

grant select, insert, update, delete on table public.game_tip_features to service_role;
grant select, insert, update, delete on table public.game_tips         to service_role;
grant select, insert, update, delete on table public.game_tip_votes    to service_role;
grant usage, select on sequence public.game_tips_id_seq      to service_role;
grant usage, select on sequence public.game_tip_votes_id_seq to service_role;

create policy game_tip_features_deny_public
  on public.game_tip_features
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

create policy game_tips_deny_public
  on public.game_tips
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

create policy game_tip_votes_deny_public
  on public.game_tip_votes
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

-- 끝 — 143-A 한줄 팁 UGC 최소 스키마 (제안 초안).
