-- ============================================================================
-- [제안 초안 · 152-A] 실시간 LFG(Supabase Realtime) · 매너 점수 · pg_cron 만료 청소
--   public.lfg_manner_votes · public.lfg_manner_scores · lfg_posts broadcast 트리거
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(실제 Supabase 프로젝트 미적용 · 실제 Postgres/Supabase 실행 미검증)**
--   * 144-A(nextjs-app/supabase/migrations/003_lfg_and_profiles.sql)의 **후속 마이그레이션**이다.
--     003 을 먼저 적용한 뒤 이 파일을 실행한다. 004 의 트리거·함수·뷰는 003 이 만든
--     public.lfg_posts · public.nexa_contains_pii(text) · public.cleanup_lfg_posts(interval, timestamptz)
--     를 참조한다.
--   * Supabase 전용 스키마(realtime · cron)를 쓴다. 순수 PostgreSQL 에서는
--     realtime/cron 블록이 no-op 으로 건너뛰도록 가드했다(아래 2.2 · 3장 참조).
--   * KPI 게이트(docs/130a-kpi-gate-and-lfg-profile-schema.md)는 PENDING 이라 이 스키마를 쓰는
--     UI·라우트는 운영에 노출하지 않는다. 실제 프로젝트 적용 전 별도 승인이 필요하다.
--
-- 설계 원칙 (144-A 003 의 원칙을 그대로 잇는다)
--   1) 기본 거부 RLS — 새 테이블 public.lfg_manner_votes 도 anon/authenticated 테이블·시퀀스·뷰 권한
--      회수 + RESTRICTIVE deny 정책. 읽기·쓰기는 service_role(Next.js 서버 라우트)만.
--   2) 익명 핸들만 — voter_handle·target_handle 은 ^[a-z0-9_]{3,24}$ + public.nexa_contains_pii 차단.
--      실명·전화·이메일·계좌·주소·비밀번호·토큰 컬럼은 두지 않는다.
--   3) 자기 투표·중복 투표는 **DB 에서** 차단 —
--      · CHECK (voter_handle <> target_handle) + BEFORE 트리거(자기 투표 거부)
--      · UNIQUE (post_id, voter_handle, target_handle) + RPC lfg_manner_vote() 의 멱등 응답
--        (동시 중복 INSERT 는 UNIQUE 예외를 잡아 duplicate=true 로 돌려준다)
--   4) 파티 완료 후에만 투표 — lfg_posts.status in ('full','closed') 일 때만 허용.
--      open(모집 중) · expired · removed 거부. 투표 쌍은 항상 파티 작성자(contact_handle)를
--      한쪽에 포함한다(참여자 → 작성자, 작성자 → 참여자). 참여자 명단 테이블은 144-A 범위 밖이라
--      "작성자 반대편 = 같은 파티 참여자" 로 근사한다 — [한계] 참조.
--   5) 실시간 구독 계약 (2장)
--      · (A) postgres_changes — publication `supabase_realtime` 에 public.lfg_posts 등록(멱등).
--            기본 거부 RLS 라서 anon/authenticated 에는 전달되지 않는다(service_role 모니터링 전용).
--      · (B) Broadcast from Database — lfg_posts AFTER INSERT/UPDATE/DELETE 트리거가
--            realtime.send(payload, event, topic, true) 로 **최소 필드만** private 채널
--            `lfg:feed:<game_slug>` 에 보낸다. payload 에 contact_handle·report_count 를 넣지 않는다.
--            구독 권한은 realtime.messages RLS 정책(nexa_lfg_feed_read)으로 10개 게임 slug 토픽만 허용.
--      · 채널·이벤트·payload 계약은 2.3 주석표와 docs/152a-lfg-realtime-and-tauri-overlay.md 에 있다.
--   6) pg_cron — public.cleanup_lfg_posts()(144-A 003)를 5분 간격으로 실행하는 작업
--      `nexa_lfg_expire_cleanup` 을 멱등 등록한다(pg_cron 확장이 켜져 있을 때만).
--      pg_cron 활성화는 프로젝트 설정(승인)이라 이 파일이 확장을 만들지 않는다 — 3장 주석 가이드.
--   7) security definer 금지 — 003 과 같은 원칙. 트리거·함수는 호출자(service_role) 권한으로 실행된다.
--
-- 멱등성: 두 번 실행해도 안전하다(if not exists · create or replace · drop ... if exists ·
--         publication/cron 은 이미 있으면 건너뛴다).
-- 적용 순서:
--   1) 003_lfg_and_profiles.sql (144-A)
--   2) 이 파일 004_lfg_realtime_and_manner.sql (152-A)
--   3) 5장 [검증 SQL] 을 하나씩 실행해 주석의 기대값과 비교한다.
-- ============================================================================


-- ============================================================================
-- 1. public.lfg_manner_votes — 파티 완료 후 상호 엄지척(매너 투표)
-- ============================================================================
create table if not exists public.lfg_manner_votes (
  id             bigserial   primary key,
  post_id        uuid        not null references public.lfg_posts (id) on delete cascade,
  voter_handle   text        not null,                    -- 엄지척을 보내는 사람(익명 핸들)
  target_handle  text        not null,                    -- 엄지척을 받는 사람(익명 핸들)
  vote           smallint    not null default 1,          -- 엄지척 고정값 1 (싫어요 없음)
  created_at     timestamptz not null default now(),

  -- 최소 컬럼 화이트리스트: 실명·전화·이메일·계좌·주소·비밀번호·토큰 컬럼은 두지 않는다.

  constraint lfg_manner_votes_vote_thumbs_up
    check (vote = 1),
  constraint lfg_manner_votes_handle_format
    check (voter_handle ~ '^[a-z0-9_]{3,24}$' and target_handle ~ '^[a-z0-9_]{3,24}$'),
  -- 자기 투표 차단(DB CHECK) — BEFORE 트리거에서 한 번 더 거부한다.
  constraint lfg_manner_votes_no_self
    check (voter_handle <> target_handle),
  -- 중복 투표 차단(DB UNIQUE) — 같은 글에서 같은 사람이 같은 사람에게 1번만.
  constraint lfg_manner_votes_unique_vote
    unique (post_id, voter_handle, target_handle)
);

comment on table  public.lfg_manner_votes is '[제안 152-A] 파티 완료 후 상호 엄지척(매너 투표). 자기 투표 CHECK·중복 UNIQUE 로 DB 차단. 실제 적용 전 승인 필요.';
comment on column public.lfg_manner_votes.post_id       is '대상 파티 모집글(lfg_posts.id). 글 삭제 시 CASCADE.';
comment on column public.lfg_manner_votes.voter_handle  is '엄지척을 보낸 사람의 익명 핸들(^[a-z0-9_]{3,24}$).';
comment on column public.lfg_manner_votes.target_handle is '엄지척을 받은 사람의 익명 핸들(^[a-z0-9_]{3,24}$).';
comment on column public.lfg_manner_votes.vote          is '엄지척 고정 1. (싫어요·부정 투표 없음)';

create index if not exists lfg_manner_votes_target_idx
  on public.lfg_manner_votes (target_handle, created_at desc);
create index if not exists lfg_manner_votes_voter_idx
  on public.lfg_manner_votes (voter_handle, created_at desc);

-- ----------------------------------------------------------------------------
-- lfg_manner_votes BEFORE INSERT/UPDATE 트리거
--   핸들 정규화·PII 차단 · 자기 투표 거부 · 파티 완료(status full/closed) 확인 ·
--   작성자 한쪽 포함(참여자 ↔ 작성자) 확인
-- ----------------------------------------------------------------------------
create or replace function public.lfg_manner_votes_guard()
returns trigger
language plpgsql
as $$
declare
  v_author text;
  v_status text;
begin
  new.voter_handle  := lower(btrim(coalesce(new.voter_handle, '')));
  new.target_handle := lower(btrim(coalesce(new.target_handle, '')));

  if new.voter_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.voter_handle)
     or new.target_handle !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(new.target_handle) then
    raise exception 'lfg_manner_votes: anonymous handles only (no PII)' using errcode = '23514';
  end if;

  if new.voter_handle = new.target_handle then
    raise exception 'lfg_manner_votes: self vote blocked' using errcode = '23514';
  end if;

  if new.vote is null then
    new.vote := 1;
  end if;

  select p.contact_handle, p.status
    into v_author, v_status
    from public.lfg_posts p
   where p.id = new.post_id;
  if v_author is null then
    raise exception 'lfg_manner_votes: post not found' using errcode = '23503';
  end if;

  if v_status in ('expired', 'removed') then
    raise exception 'lfg_manner_votes: vote closed (status=%)', v_status using errcode = '23514';
  end if;
  if v_status not in ('full', 'closed') then
    raise exception 'lfg_manner_votes: party not completed yet (status=%)', v_status using errcode = '23514';
  end if;
  if new.voter_handle <> v_author and new.target_handle <> v_author then
    raise exception 'lfg_manner_votes: one side must be the party author' using errcode = '23514';
  end if;

  if new.created_at is null then
    new.created_at := now();
  end if;
  return new;
end;
$$;

comment on function public.lfg_manner_votes_guard() is '[제안 152-A] 매너 투표 가드. 익명 핸들만·자기 투표 거부·파티 완료(full/closed) 후에만·작성자 한쪽 포함.';

drop trigger if exists lfg_manner_votes_guard_trg on public.lfg_manner_votes;
create trigger lfg_manner_votes_guard_trg
  before insert or update on public.lfg_manner_votes
  for each row execute function public.lfg_manner_votes_guard();

-- ----------------------------------------------------------------------------
-- lfg_manner_vote() RPC — 서버 라우트가 호출하는 투표 진입점(멱등)
--   반환: {ok, duplicate, code, voter_handle, target_handle, target_received}
--   code: voted · duplicate_vote · invalid_handle · self_vote · not_found ·
--         vote_closed · party_not_completed · not_party_member
-- ----------------------------------------------------------------------------
create or replace function public.lfg_manner_vote(
  p_post_id       uuid,
  p_voter_handle  text,
  p_target_handle text,
  p_now           timestamptz default now()
) returns jsonb
language plpgsql
as $$
declare
  v_voter    text := lower(btrim(coalesce(p_voter_handle, '')));
  v_target   text := lower(btrim(coalesce(p_target_handle, '')));
  v_post     public.lfg_posts%rowtype;
  v_received integer;
begin
  if v_voter !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(v_voter)
     or v_target !~ '^[a-z0-9_]{3,24}$' or public.nexa_contains_pii(v_target) then
    return jsonb_build_object('ok', false, 'code', 'invalid_handle');
  end if;
  if v_voter = v_target then
    return jsonb_build_object('ok', false, 'code', 'self_vote');
  end if;

  select * into v_post from public.lfg_posts p where p.id = p_post_id;
  if not found then
    return jsonb_build_object('ok', false, 'code', 'not_found');
  end if;
  if v_post.status in ('expired', 'removed') then
    return jsonb_build_object('ok', false, 'code', 'vote_closed', 'status', v_post.status);
  end if;
  if v_post.status not in ('full', 'closed') then
    return jsonb_build_object('ok', false, 'code', 'party_not_completed', 'status', v_post.status);
  end if;
  if v_voter <> v_post.contact_handle and v_target <> v_post.contact_handle then
    return jsonb_build_object('ok', false, 'code', 'not_party_member');
  end if;

  if exists (
    select 1
      from public.lfg_manner_votes v
     where v.post_id = p_post_id
       and v.voter_handle = v_voter
       and v.target_handle = v_target
  ) then
    select count(*) into v_received
      from public.lfg_manner_votes v where v.target_handle = v_target;
    return jsonb_build_object('ok', true, 'duplicate', true, 'code', 'duplicate_vote',
                              'voter_handle', v_voter, 'target_handle', v_target,
                              'target_received', v_received);
  end if;

  begin
    insert into public.lfg_manner_votes (post_id, voter_handle, target_handle, vote, created_at)
    values (p_post_id, v_voter, v_target, 1, coalesce(p_now, now()));
  exception when unique_violation then
    -- 동시 중복 투표 — UNIQUE 제약이 최종 방어. 멱등 응답으로 돌려준다.
    select count(*) into v_received
      from public.lfg_manner_votes v where v.target_handle = v_target;
    return jsonb_build_object('ok', true, 'duplicate', true, 'code', 'duplicate_vote',
                              'voter_handle', v_voter, 'target_handle', v_target,
                              'target_received', v_received);
  end;

  select count(*) into v_received
    from public.lfg_manner_votes v where v.target_handle = v_target;
  return jsonb_build_object('ok', true, 'duplicate', false, 'code', 'voted',
                            'voter_handle', v_voter, 'target_handle', v_target,
                            'target_received', v_received);
end;
$$;

comment on function public.lfg_manner_vote(uuid, text, text, timestamptz) is '[제안 152-A] 매너 투표 RPC. 자기 투표 거부·중복 멱등·파티 완료 후에만·작성자 한쪽 포함.';

-- ----------------------------------------------------------------------------
-- public.lfg_manner_scores — 핸들별 매너 점수 집계 뷰(service_role 전용 · security_invoker)
--   · thumbs_up_received : 받은 엄지척 수
--   · thumbs_up_given    : 보낸 엄지척 수
--   · mutual_pairs       : 같은 글에서 서로 엄지척한 쌍의 수(상호 엄지척)
--   · manner_score       : 0~100 정수 = least(100, 받은 엄지척×5 + 상호 쌍×5)
-- ----------------------------------------------------------------------------
create or replace view public.lfg_manner_scores
with (security_invoker = true) as
with received as (
  select v.target_handle as handle, count(*)::integer as thumbs_up_received
    from public.lfg_manner_votes v
   group by v.target_handle
), given as (
  select v.voter_handle as handle, count(*)::integer as thumbs_up_given
    from public.lfg_manner_votes v
   group by v.voter_handle
), mutual as (
  select a.target_handle as handle, count(*)::integer as mutual_pairs
    from public.lfg_manner_votes a
    join public.lfg_manner_votes b
      on b.post_id = a.post_id
     and b.voter_handle = a.target_handle
     and b.target_handle = a.voter_handle
   group by a.target_handle
), handles as (
  select handle from received
  union
  select handle from given
)
select
  h.handle,
  coalesce(r.thumbs_up_received, 0) as thumbs_up_received,
  coalesce(g.thumbs_up_given, 0)    as thumbs_up_given,
  coalesce(m.mutual_pairs, 0)       as mutual_pairs,
  least(100, coalesce(r.thumbs_up_received, 0) * 5 + coalesce(m.mutual_pairs, 0) * 5)::integer as manner_score
from handles h
left join received r on r.handle = h.handle
left join given    g on g.handle = h.handle
left join mutual   m on m.handle = h.handle;

comment on view public.lfg_manner_scores is '[제안 152-A] 핸들별 매너 점수 집계 뷰(security_invoker · service_role 전용). manner_score = least(100, 받은 엄지척×5 + 상호 쌍×5).';


-- ============================================================================
-- 2. Supabase Realtime — lfg_posts 실시간 구독 계약
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 2.1 postgres_changes — publication supabase_realtime 에 public.lfg_posts 등록(멱등)
--   · UPDATE/DELETE 의 old 레코드를 보내려면 replica identity full 이 필요하다.
--   · publication 이 없으면(순수 PostgreSQL) 아무 것도 하지 않는다.
--   · 구독 예(서버·운영 모니터링, service_role):
--       channel('lfg-db').on('postgres_changes',
--         { event: '*', schema: 'public', table: 'lfg_posts', filter: 'game_slug=eq.lol' }, cb)
--     anon/authenticated 는 1장의 RESTRICTIVE deny RLS 때문에 행을 받지 못한다.
-- ----------------------------------------------------------------------------
alter table public.lfg_posts replica identity full;

do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (
       select 1
         from pg_publication_tables
        where pubname = 'supabase_realtime'
          and schemaname = 'public'
          and tablename = 'lfg_posts'
     ) then
    execute 'alter publication supabase_realtime add table public.lfg_posts';
  end if;
end
$$;

-- ----------------------------------------------------------------------------
-- 2.2 Broadcast from Database — 클라이언트 실시간 피드(private 채널)
--   AFTER INSERT/UPDATE/DELETE 트리거가 realtime.send(payload, event, topic, private=true) 로
--   최소 필드만 보낸다. contact_handle(작성자 익명 핸들) · report_count 는 넣지 않는다.
--   realtime.send 가 없는 순수 PostgreSQL 에서는 to_regprocedure 가 null 이라 no-op.
-- ----------------------------------------------------------------------------
create or replace function public.lfg_posts_broadcast()
returns trigger
language plpgsql
as $$
declare
  v_game_slug text;
  v_event     text := 'lfg_post_' || lower(tg_op);
  v_payload   jsonb;
begin
  if tg_op = 'DELETE' then
    v_game_slug := old.game_slug;
    v_payload := jsonb_build_object(
      'id', old.id,
      'game_slug', old.game_slug,
      'server_region', old.server_region,
      'purpose_tag', old.purpose_tag,
      'mic_required', old.mic_required,
      'slots_total', old.slots_total,
      'slots_filled', old.slots_filled,
      'status', old.status,
      'expires_at', old.expires_at,
      'created_at', old.created_at
    );
  else
    v_game_slug := new.game_slug;
    v_payload := jsonb_build_object(
      'id', new.id,
      'game_slug', new.game_slug,
      'server_region', new.server_region,
      'purpose_tag', new.purpose_tag,
      'mic_required', new.mic_required,
      'slots_total', new.slots_total,
      'slots_filled', new.slots_filled,
      'status', new.status,
      'expires_at', new.expires_at,
      'created_at', new.created_at
    );
  end if;

  if to_regprocedure('realtime.send(jsonb,text,text,boolean)') is not null then
    perform realtime.send(v_payload, v_event, 'lfg:feed:' || v_game_slug, true);
  end if;

  return null;
end;
$$;

comment on function public.lfg_posts_broadcast() is '[제안 152-A] lfg_posts 변경을 private 채널 lfg:feed:<game_slug> 로 브로드캐스트. contact_handle·report_count 제외.';

drop trigger if exists lfg_posts_broadcast_trg on public.lfg_posts;
create trigger lfg_posts_broadcast_trg
  after insert or update or delete on public.lfg_posts
  for each row execute function public.lfg_posts_broadcast();

-- ----------------------------------------------------------------------------
-- 2.3 채널·이벤트·페이로드 계약 (docs/152a-lfg-realtime-and-tauri-overlay.md 와 같은 표)
--
--   방식                  | 토픽 / 필터                                  | 이벤트                                 | 페이로드
--   ----------------------+----------------------------------------------+----------------------------------------+-------------------------------------------
--   Broadcast (private)   | lfg:feed:{game_slug}  (게임 slug 10종)        | lfg_post_insert / _update / _delete    | id·game_slug·server_region·purpose_tag·mic_required·slots_total·slots_filled·status·expires_at·created_at
--   postgres_changes      | schema=public · table=lfg_posts · filter=game_slug=eq.{slug} | INSERT / UPDATE / DELETE | 전체 행 (service_role 전용 · anon/authenticated 는 RLS 로 0행)
--
--   · 제외 필드: contact_handle · report_count — broadcast 페이로드에 넣지 않는다.
--   · private = true — 구독자는 realtime.messages RLS 정책 nexa_lfg_feed_read 를 통과해야 한다.
--   · game_slug 10종: lol · pokemon · tft · silver-palace · arc-raiders · wuwa · genshin · starrail · maplestory · sts2
-- ----------------------------------------------------------------------------

-- 2.4 realtime.messages RLS — private 채널 lfg:feed:<게임 slug> 구독만 허용
--   · anon/authenticated 는 broadcast 메시지 읽기만 허용(같은 토픽에 publish 는 정책 없음 → 불가).
--   · 토픽 정규식은 파일 맨 위 game_slug 10종과 정확히 같다.
alter table realtime.messages enable row level security;

drop policy if exists nexa_lfg_feed_read on realtime.messages;
create policy nexa_lfg_feed_read
  on realtime.messages
  as permissive
  for select
  to anon, authenticated
  using (
    realtime.messages.extension = 'broadcast'
    and realtime.topic() ~ '^lfg:feed:(lol|pokemon|tft|silver-palace|arc-raiders|wuwa|genshin|starrail|maplestory|sts2)$'
  );

comment on policy nexa_lfg_feed_read on realtime.messages is '[제안 152-A] private broadcast 채널 lfg:feed:<게임 slug 10종> 읽기만 허용.';


-- ============================================================================
-- 3. pg_cron — 만료 LFG 글 자동 청소 (5분 간격 · 멱등 등록)
-- ----------------------------------------------------------------------------
-- [활성화 가이드 — 한 번만 · 프로젝트 운영자 승인 후]
--   ① Supabase Dashboard → Database → Extensions → pg_cron 활성화
--      (또는 SQL Editor 에서 `create extension if not exists pg_cron;` — 확장 설치 권한 필요)
--   ② pg_cron 은 Supabase 의 `postgres` 데이터베이스에서만 동작한다.
--   ③ 이 파일을 실행한다. pg_cron 이 꺼져 있으면 아래 DO 블록은 NOTICE 만 남기고 건너뛴다.
--
-- [등록 결과 확인]
--   select jobid, jobname, schedule, command, active
--     from cron.job where jobname = 'nexa_lfg_expire_cleanup';
--   -- 기대: schedule = '*/5 * * * *' · active = true
--   select status, start_time, return_message
--     from cron.job_run_details order by start_time desc limit 5;
--
-- [해제]
--   select cron.unschedule(jobid) from cron.job where jobname = 'nexa_lfg_expire_cleanup';
-- ----------------------------------------------------------------------------
-- 실행 대상: public.cleanup_lfg_posts(interval '7 days') (144-A 003)
--   open/full + expires_at <= now() → expired 전환 · 보관 7일 지난 expired/closed/removed 삭제
-- ----------------------------------------------------------------------------
do $$
declare
  v_job_id bigint;
begin
  if not exists (select 1 from pg_extension where extname = 'pg_cron')
     or to_regclass('cron.job') is null then
    raise notice 'pg_cron 미활성 — nexa_lfg_expire_cleanup 등록을 건너뜁니다(3장 가이드 주석 참조).';
    return;
  end if;

  -- 멱등: 같은 jobname 이 이미 있으면 jobid 로 해제 후 다시 등록한다.
  for v_job_id in
    select j.jobid from cron.job j where j.jobname = 'nexa_lfg_expire_cleanup'
  loop
    perform cron.unschedule(v_job_id);
  end loop;

  perform cron.schedule(
    'nexa_lfg_expire_cleanup',
    '*/5 * * * *',
    'select public.cleanup_lfg_posts(interval ''7 days'')'
  );
end
$$;


-- ============================================================================
-- 4. 기본 거부 RLS · 권한 (anon/authenticated 직접 접근 차단 · service_role 전용)
-- ============================================================================
alter table public.lfg_manner_votes enable row level security;

-- 테이블·시퀀스·뷰 권한 전부 회수 후 service_role 전용 부여
revoke all on table public.lfg_manner_votes    from anon, authenticated;
revoke all on table public.lfg_manner_scores   from anon, authenticated;
revoke all on sequence public.lfg_manner_votes_id_seq from anon, authenticated;

grant select, insert, update, delete on table public.lfg_manner_votes  to service_role;
grant select on table public.lfg_manner_scores to service_role;
grant usage, select on sequence public.lfg_manner_votes_id_seq to service_role;

-- 기본 거부(deny-all) 정책: anon / authenticated 는 어떤 행도 읽고 쓸 수 없다.
drop policy if exists lfg_manner_votes_deny_public on public.lfg_manner_votes;
create policy lfg_manner_votes_deny_public
  on public.lfg_manner_votes
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

-- 함수 실행 권한: PUBLIC/anon/authenticated 회수 → service_role 전용
revoke all on function public.lfg_manner_votes_guard() from public, anon, authenticated;
revoke all on function public.lfg_manner_vote(uuid, text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.lfg_posts_broadcast() from public, anon, authenticated;

grant execute on function public.lfg_manner_vote(uuid, text, text, timestamptz) to service_role;


-- ============================================================================
-- 5. 검증 SQL (적용 후 SQL Editor 에서 하나씩 실행 · 기대값과 비교)
-- ----------------------------------------------------------------------------
-- ① 매너 투표 테이블·제약
--   select conname, contype from pg_constraint where conrelid = 'public.lfg_manner_votes'::regclass order by conname;
--   -- 기대: lfg_manner_votes_no_self(check) · lfg_manner_votes_unique_vote(unique) ·
--   --       lfg_manner_votes_vote_thumbs_up(check) · lfg_manner_votes_handle_format(check) ·
--   --       lfg_manner_votes_post_id_fkey(f)
-- ② RLS · 기본 거부 정책
--   select relname, relrowsecurity from pg_class
--    where oid in ('public.lfg_manner_votes'::regclass, 'public.lfg_posts'::regclass);
--   -- 기대: 둘 다 relrowsecurity = true
--   select tablename, policyname, permissive, roles, cmd
--     from pg_policies where tablename in ('lfg_manner_votes', 'lfg_posts') order by tablename, policyname;
--   -- 기대: lfg_manner_votes_deny_public·lfg_posts_deny_public = RESTRICTIVE · {anon,authenticated} · ALL
-- ③ 뷰 security_invoker
--   select c.relname, c.reloptions from pg_class c where c.oid = 'public.lfg_manner_scores'::regclass;
--   -- 기대: reloptions = {security_invoker=true}
-- ④ publication 등록
--   select pubname, schemaname, tablename from pg_publication_tables
--    where pubname = 'supabase_realtime' and tablename = 'lfg_posts';
--   -- 기대: 1행 (public · lfg_posts)
-- ⑤ broadcast 트리거
--   select tgname, tgfoid::regproc from pg_trigger
--    where tgrelid = 'public.lfg_posts'::regclass and not tgisinternal order by tgname;
--   -- 기대: lfg_posts_broadcast_trg → lfg_posts_broadcast · lfg_posts_guard_trg
-- ⑥ realtime.messages 정책
--   select policyname, cmd, roles from pg_policies
--    where schemaname = 'realtime' and tablename = 'messages' and policyname = 'nexa_lfg_feed_read';
--   -- 기대: 1행 (SELECT · {anon,authenticated})
-- ⑦ pg_cron 등록
--   select jobname, schedule, command, active from cron.job where jobname = 'nexa_lfg_expire_cleanup';
--   -- 기대: 1행 · schedule '*/5 * * * *' · active true
-- ⑧ 스모크(트랜잭션 안에서 실행 후 ROLLBACK)
--   begin;
--   insert into public.lfg_posts (game_slug, server_region, purpose_tag, mic_required, slots_total, slots_filled,
--                                 contact_handle, status, expires_at, created_at)
--   values ('lol', 'kr', 'rank-duo', true, 2, 2, 'host_alpha', 'full', now() + interval '30 minutes', now() - interval '10 minutes');
--   select public.lfg_manner_vote((select id from public.lfg_posts where contact_handle = 'host_alpha' order by created_at desc limit 1),
--                                 'guest_beta', 'host_alpha');
--   -- 기대: {"ok": true, "code": "voted", "duplicate": false, ...}
--   select * from public.lfg_manner_scores where handle = 'host_alpha';
--   -- 기대: thumbs_up_received 1 · manner_score 5
--   rollback;
-- ============================================================================

-- ============================================================================
-- 6. 보존·운영 메모(제안 · 미구현)
--   * 매너 투표는 글(lfg_posts)에 CASCADE 로 묶인다 — 글 영구 삭제(cleanup 7일 뒤) 시 함께 지워진다.
--     핸들 누적 점수를 보존하려면 별도 집계 테이블이 필요하다(후속 과제).
--   * 참여자 명단 테이블이 없어(144-A 범위 밖) "작성자 반대편 = 참여자" 로 근사한다.
--     명단 테이블이 생기면 lfg_manner_votes_guard()·lfg_manner_vote() 의 작성자 한쪽 조건을
--     "실제 참여자" 확인으로 바꾼다.
--   * 3신고 자동 숨김(lfg_report_post·lfg_reports_apply)과 24h 쿨다운은 144-A 003·152-A 운영 스크립트
--     scripts/lfg_ops_maintenance.py 가 담당한다(이 파일은 매너 투표·Realtime·pg_cron 만 추가).
-- ============================================================================
