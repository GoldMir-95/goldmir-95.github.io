-- ============================================================================
-- [제안 초안 · 116-A] NEXA 익명 검색 로그 — public.search_events
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(미적용 · 실제 Postgres 실행 미검증)**
--   * 저장소의 정적 사이트는 Supabase/PostgreSQL 에 연결된 적이 없다(백엔드·DB 없음).
--   * 이 파일은 113-A 이관 매핑(§7.2) 제안을 116-A 에서 "최소 컬럼 · is_test ·
--     query_norm 80자 · PII 차단" 규칙으로 정리한 초안이다.
--   * 실제 프로젝트에 적용하기 전 별도 승인이 필요하다.
--     (Supabase 채택·프로젝트/리전/요금제, 수집 경로, 보존 기간, 동의/DNT/GPC 처리)
--
-- 정규화·PII 판정의 레퍼런스 구현: scripts/search_pii_guard.py — sanitize_query()
--   1) 공백류 연속 → 1칸, 앞뒤 trim
--   2) 비면 폐기(None)
--   3) PII(이메일·전화·URL·주민번호·카드) 검사 — 80자 절단 **전** 전체 문자열
--   4) 80자 초과는 절단(truncate). PII 가 걸리면 None → 로그를 남기지 않는다(건수만).
-- DB 의 CHECK 제약과 BEFORE 트리거는 방어층(defense-in-depth)이다.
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

  -- PII 차단 CHECK (scripts/search_pii_guard.py 패턴과 같은 범주)
  constraint search_events_query_norm_no_email
    check (query_norm !~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'),
  constraint search_events_query_norm_no_url
    check (query_norm !~* '(https?://|www\.)'),
  constraint search_events_query_norm_no_phone
    check (
      -- 국제·일반: 숫자 9개 이상이 공백·괄호·점·하이픈으로 이어진 형태 (+82 10-1234-5678 등)
      query_norm !~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
      -- 국내 지역·휴대: 0으로 시작 (02-123-4567, 010-1234-5678, 01012345678)
      and query_norm !~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
      -- 국내 대표번호: 1588-1234 등 8자리
      and query_norm !~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
    ),
  constraint search_events_query_norm_no_rrn_card
    check (
      -- 주민등록번호: 6자리-7자리 (900101-1234567 / 9001011234567)
      query_norm !~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
      -- 카드번호: 4자리 묶음 3개 + 1~4자리 (4111-1111-1111-1111 등)
      and query_norm !~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
      -- 긴 숫자열: 13~19자리 (구분자 허용) — 주민번호·카드번호·계좌류 포괄 차단
      and query_norm !~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
    )
);

comment on table  public.search_events            is '[제안 116-A] 익명 검색 로그. 원문 PII 미저장. 실제 적용 전 승인 필요.';
comment on column public.search_events.query_norm is '정규화 검색어(sanitize_query 결과). 1~80자 · PII 금지.';
comment on column public.search_events.results    is '결과 수. -1 = 목록 없음(unknown) → 비율·TOP20 계산에서 제외.';
comment on column public.search_events.is_test    is '테스트 트래픽 여부. true 는 모든 집계에서 제외.';

-- ----------------------------------------------------------------------------
-- 인덱스 — 창(created_at) 조회 · 검색어별 재검색 조회 · 세션별 조회 · 0건 부분 인덱스
-- ----------------------------------------------------------------------------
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
-- PII 차단 BEFORE 트리거(설계) — CHECK 와 같은 규칙을 INSERT/UPDATE 입구에서 다시 강제.
--   순서가 중요하다:
--     ① 공백 정규화 → ② 빈 값 거부 → ③ **PII 검사(80자 절단 전)** → ④ 80자 절단
--   절단을 먼저 하면 80자 밖으로 잘려 나갈 이메일·전화번호 조각이 검사를 빠져나간다.
--   PII 가 걸리면 행을 저장하지 않는다(raise exception).
--   클라이언트/Edge Function 은 scripts/search_pii_guard.sanitize_query() 가 None 을
--   돌려준 검색어를 아예 보내지 않는다(제외 건수만 별도 카운터).
--   길이 정책: 80자 초과는 절단(truncate) — None(폐기)이 아니다.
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
-- RLS 원칙 — 기본 거부(default deny)
--   * anon / authenticated: 공개 정책 없음 + 명시적 제한(RESTRICTIVE) 정책으로 차단.
--   * 수집은 Edge Function 이 service_role 키로만 INSERT (service_role 은 RLS 우회).
--   * 원문 검색어 조회는 운영자(서비스 롤·대시보드)만. 공개 읽기 정책은 만들지 않는다.
--   * 클라이언트(브라우저)는 Supabase 를 직접 호출하지 않는다 — anon 키로는 읽기도 쓰기도 불가.
-- ----------------------------------------------------------------------------
alter table public.search_events enable row level security;
revoke all on table public.search_events from anon, authenticated;
revoke all on sequence public.search_events_id_seq from anon, authenticated;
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

-- ----------------------------------------------------------------------------
-- [122-A 가산] 페이지 조회 이벤트 — public.page_events
--   * 5종 리포트 중 ① 일별 UV/PV · ② 유입 경로 · ③ 인기 공략 TOP 20 의 원천 테이블.
--     (④ 14일 재검색률 · ⑤ 결과 0건 검색어 TOP 20 은 public.search_events 를 쓴다.)
--   * search_events 와 같은 최소 컬럼·기본 거부(default deny) RLS 원칙을 따른다.
--   * 검색어·쿼리 파라미터·해시·IP·User-Agent 는 저장하지 않는다(path 는 정규화 경로만).
--   * 수집은 Edge Function 이 service_role 키로만 INSERT 한다(append-only: update/delete 권한 없음).
-- ----------------------------------------------------------------------------
create table if not exists public.page_events (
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

  constraint page_events_path_format
    check (
      char_length(path) between 1 and 200
      and path ~ '^/[^[:space:]]*$'
      and path !~ '[?#]'
      and path = lower(path)
    ),
  constraint page_events_lang_allowed
    check (lang in ('ko', 'en', 'zh-Hant')),
  constraint page_events_referrer_host_format
    check (
      referrer_host is null
      or (char_length(referrer_host) between 1 and 253
          and referrer_host = lower(referrer_host)
          and referrer_host !~ '[\s/?#:@]')
    ),
  constraint page_events_utm_source_format
    check (
      utm_source is null
      or (char_length(utm_source) between 1 and 100
          and utm_source = lower(utm_source)
          and utm_source !~ '[[:space:]]')
    ),
  constraint page_events_utm_medium_format
    check (
      utm_medium is null
      or (char_length(utm_medium) between 1 and 100
          and utm_medium = lower(utm_medium)
          and utm_medium !~ '[[:space:]]')
    ),
  constraint page_events_utm_campaign_format
    check (
      utm_campaign is null
      or (char_length(utm_campaign) between 1 and 100
          and utm_campaign = lower(utm_campaign)
          and utm_campaign !~ '[[:space:]]')
    )
);

comment on table  public.page_events            is '[제안 122-A] 익명 페이지 조회 로그. 정규화 경로·유입 호스트·UTM 만 저장. 실제 적용 전 승인 필요.';
comment on column public.page_events.path          is '정규화 경로(소문자 · 쿼리·해시 없음). 예: /ko/guides/silver-palace-boss-combat-guide/';
comment on column public.page_events.referrer_host is '유입 호스트만. null 이면 직접 유입(direct). 운영 도메인 호스트는 internal 로 정규화.';
comment on column public.page_events.is_test       is '테스트 트래픽 여부. true 는 모든 집계에서 제외.';

create index if not exists page_events_created_idx
  on public.page_events (created_at);
create index if not exists page_events_browser_created_idx
  on public.page_events (browser_id, created_at);
create index if not exists page_events_path_created_idx
  on public.page_events (path, created_at);

-- ----------------------------------------------------------------------------
-- page_events RLS — search_events 와 같은 기본 거부(default deny)
--   * anon / authenticated: 테이블·시퀀스 권한 회수 + RESTRICTIVE deny 정책(using/with check false).
--   * INSERT 는 service_role 전용(수집 Edge Function). append-only 라 update/delete 권한은 주지 않는다.
-- ----------------------------------------------------------------------------
alter table public.page_events enable row level security;
revoke all on table public.page_events from anon, authenticated;
revoke all on sequence public.page_events_id_seq from anon, authenticated;
grant select, insert on table public.page_events to service_role;
grant usage, select on sequence public.page_events_id_seq to service_role;

drop policy if exists page_events_deny_public on public.page_events;
create policy page_events_deny_public
  on public.page_events
  as restrictive
  for all
  to anon, authenticated
  using (false)
  with check (false);

-- ----------------------------------------------------------------------------
-- 보존(제안 · 미구현): 운영 정책 확정 전.
--   예) 14일 초과 원본 행 삭제 배치, 또는 집계 테이블만 보관.
-- ============================================================================
