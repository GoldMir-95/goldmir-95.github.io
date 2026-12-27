-- ============================================================================
-- [160-A] NEXA 실서비스 런칭 1일차 운영 분석 쿼리팩 — Supabase SQL Editor 복사·실행용 (SELECT 1문)
-- ----------------------------------------------------------------------------
-- 사용법: 이 파일 전체를 Supabase SQL Editor 에 붙여넣고 Run 한 번 — 5종 리포트가
--         한 결과표(section · row_no · data jsonb)로 한 번에 출력된다.
--         · 읽기 전용 SELECT 1문 — INSERT/UPDATE/DELETE/DDL 없음.
--         · 기준일(report_date) = 아래 params CTE 의 KST 오늘 날짜. 특정 날짜를 보려면
--           `select date '2026-12-28' as report_date` 처럼 그 한 줄만 리터럴로 바꾼다.
--         · section 값으로 5종을 구분하고, data jsonb 의 키가 각 리포트의 열 이름이다.
--
-- 원천 스키마 (nextjs-app/supabase/migrations/001_init_production.sql · 149-A 정본)
--   · public.page_views    (created_at, browser_id, path, referrer_host,
--                           utm_source, utm_medium, utm_campaign, lang, is_test)  — append-only
--   · public.search_events (id, created_at, session_id, query_norm, results, lang, is_test)
--   ※ 두 테이블 모두 이메일·전화·IP·User-Agent·기기(모바일/PC) 컬럼이 없다 (PII 미저장 원칙).
--
-- 공통 창(반열린 구간 — 116-A·122-A·150-A·151-A 와 동일):
--   [report_date-13 00:00:00 KST, report_date+1 00:00:00 KST) = 14 KST 달력일
--   = UTC [report_date-14 15:00:00Z, report_date 15:00:00Z)  (KST = UTC+9, DST 없음)
-- 공통 제외: is_test = true (모든 집계) · results < 0 (unknown — 검색 비율·TOP20 계산에서 제외)
-- 개인정보: 검색어는 방어적으로 PII 패턴을 한 번 더 마스킹한 query_safe 로만 집계한다.
--
-- 출력 5종 (section)
--   1_daily_uv_pv          일별 UV/PV · 모바일 비중(아래 ⚠ 참고)      — 원천: public.page_views
--   2_referrer_channels    유입경로 6채널(google·naver·dcinside·arca_live·direct·utm)
--                          + internal · other (항상 8행 고정 순서)      — 원천: public.page_views
--   3_top_guides           인기 공략 TOP 20 (언어 합산 guide_slug)      — 원천: public.page_views
--   4_zero_result_queries  결과 없는 상위 검색어 TOP 20                 — 원천: public.search_events
--   5_research_rate_cohort 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI(200명/15% 해석)
--                                                                        — 원천: public.search_events
--
-- ⚠ 모바일 비중 — 현재 스키마로는 측정 불가 (값을 지어내지 않는다)
--   public.page_views 에는 기기·뷰포트(device / is_mobile / viewport) 컬럼이 없다.
--   IP·User-Agent 를 저장하지 않는 원칙(001 마이그레이션) 때문에 모바일 비중을 파생할 근거가 없다.
--   → 1_daily_uv_pv 의 data 에 mobile_share_pct = null, mobile_note 로 이유를 표기한다.
--   → 측정하려면 클라이언트가 계산한 최소 플래그(예: is_mobile boolean) 컬럼 추가 +
--     001 스키마·개인정보처리방침·동의 검토가 선행돼야 한다(별도 승인·결정 사항).
--
-- ⚠ 14일 KST 재검색률 내부 기준 해석 (143-A·125-A·151-A 와 동일 — 값을 지어내지 않는다)
--   · KPI ① 첫 검색 브라우저(first_search_browsers): 내부 기준 200명 이상 PASS
--       — 199 FAIL / 200 PASS (경계값 >= 200). 고유 session_id 수.
--   · KPI ② 14일 KST 재검색률(researched_rate_pct): 내부 기준 15.0% 이상 PASS
--       — 14.9 FAIL / 15.0 PASS (경계값 >= 15.0). 분모 0·관찰 미완료 → PENDING_DATA.
--   · 런칭 1일차에는 first_seen <= report_date-14 인 '관찰 완료 브라우저'가 아직 없어
--     zero_result_events = 0 · researched_rate_pct = null(PENDING_DATA) 이 정상이다.
--   · 관찰 기간: 0건 검색일의 +1일 00:00:00 KST ~ +14일 23:59:59 KST(+15일 00:00:00 KST 미포함).
--     당일(0일) 재검색은 제외. 0건 뒤 같은 query_norm 재검색(results >= 0 · is_test=false)만 분자.
--   · verdict 는 SQL 이 수치와 임계치로 직접 계산한다 — PASS/FAIL/PENDING_DATA 를 그대로 읽는다.
-- ============================================================================

with
params as (
  select (now() at time zone 'Asia/Seoul')::date as report_date
),
bounds as (
  select
    p.report_date                                                 as report_date,
    (p.report_date - 13)::date                                    as first_day,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul'     as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul'     as win_end
  from params p
),

-- ---------------------------------------------------------------------------- --
-- ① 일별 UV/PV (KST 달력일 · 최근 14일 창 · is_test=true 제외)
--    * pv = 그 KST 날짜의 page_views 행 수 · uv = 고유 browser_id 수
--    * 이벤트가 없는 날도 0 으로 14행을 모두 낸다 (kst_date ASC)
--    * mobile_share_pct = null + mobile_note (위 ⚠ 모바일 비중 참고 — 컬럼 없음)
-- ---------------------------------------------------------------------------- --
days as (
  select (b.first_day + g.n)::date as kst_date
  from bounds b
  cross join generate_series(0, 13) as g(n)
),
daily_agg as (
  select
    (e.created_at at time zone 'Asia/Seoul')::date as kst_date,
    count(*)                                       as pv,
    count(distinct e.browser_id)                   as uv
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
  group by 1
),
daily_rows as (
  select d.kst_date, coalesce(a.pv, 0) as pv, coalesce(a.uv, 0) as uv
  from days d
  left join daily_agg a on a.kst_date = d.kst_date
),

-- ---------------------------------------------------------------------------- --
-- ② 유입경로 6채널(google·naver·dcinside·arca_live·direct·utm) + internal·other
--    판정 순서(결정적):
--      1) utm_source 또는 utm_medium 있음              → utm
--      2) referrer_host 없음/빈 값/'-'|'(none)'|'none' → direct
--      3) 운영 도메인(goldmir-95.github.io) 또는 internal → internal
--      4) google.* / *.google.*                        → google
--      5) naver.* / *.naver.*                          → naver
--      6) dcinside.* / *.dcinside.*                    → dcinside
--      7) arca.live / *.arca.live                      → arca_live
--      8) 그 외 외부 호스트                             → other
--    share_pct = 전체 PV 대비 % (round 2 · 분모 0 → null)
-- ---------------------------------------------------------------------------- --
own_hosts(host) as (
  values ('goldmir-95.github.io')
),
channels(channel, sort_order) as (
  values
    ('google',     1),
    ('naver',      2),
    ('dcinside',   3),
    ('arca_live',  4),
    ('direct',     5),
    ('utm',        6),
    ('internal',   7),
    ('other',      8)
),
referrer_events as (
  select
    e.browser_id,
    nullif(
      regexp_replace(
        split_part(
          split_part(
            regexp_replace(coalesce(lower(btrim(e.referrer_host)), ''), '^[a-z][a-z0-9+.-]*://', ''),
            '/', 1
          ),
          ':', 1
        ),
        '^www[.]', ''
      ),
      ''
    ) as ref_host,
    nullif(lower(btrim(e.utm_source)), '') as utm_source,
    nullif(lower(btrim(e.utm_medium)), '') as utm_medium
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
referrer_classified as (
  select
    ev.browser_id,
    case
      when ev.utm_source is not null or ev.utm_medium is not null then 'utm'
      when ev.ref_host is null
        or ev.ref_host in ('-', '(none)', 'none') then 'direct'
      when ev.ref_host = 'internal'
        or exists (
          select 1 from own_hosts oh
          where ev.ref_host = oh.host or ev.ref_host like '%.' || oh.host
        ) then 'internal'
      when ev.ref_host = 'google' or ev.ref_host like 'google.%' or ev.ref_host like '%google.%' then 'google'
      when ev.ref_host = 'naver'  or ev.ref_host like 'naver.%'  or ev.ref_host like '%naver.%'  then 'naver'
      when ev.ref_host = 'dcinside' or ev.ref_host like 'dcinside.%' or ev.ref_host like '%dcinside.%' then 'dcinside'
      when ev.ref_host = 'arca.live' or ev.ref_host like '%arca.live' then 'arca_live'
      else 'other'
    end as channel
  from referrer_events ev
),
channel_agg as (
  select
    channel,
    count(*)                   as page_views,
    count(distinct browser_id) as unique_browsers
  from referrer_classified
  group by channel
),
channel_total as (
  select count(*) as total_pv from referrer_classified
),
channel_rows as (
  select
    c.channel,
    c.sort_order,
    coalesce(a.page_views, 0)      as page_views,
    coalesce(a.unique_browsers, 0) as unique_browsers,
    round(coalesce(a.page_views, 0)::numeric * 100 / nullif(t.total_pv, 0), 2) as share_pct
  from channels c
  cross join channel_total t
  left join channel_agg a on a.channel = c.channel
),

-- ---------------------------------------------------------------------------- --
-- ③ 인기 공략 TOP 20 (경로→guide_slug · 최근 14일 창 · is_test=true 제외)
--    * 공략 경로 ^/(ko|en|zh-hant)/guides/<slug>/?$ — 3개 언어의 같은 slug 는 합산
--    * 정렬: views DESC, unique_browsers DESC, guide_slug C 코드포인트 ASC · rank <= 20
-- ---------------------------------------------------------------------------- --
guide_events as (
  select
    e.browser_id,
    e.created_at,
    substring(
      split_part(split_part(e.path, '#', 1), '?', 1)
      from '^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$'
    ) as guide_slug
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
guide_agg as (
  select
    guide_slug,
    count(*)                   as views,
    count(distinct browser_id) as unique_browsers,
    max(created_at)            as last_view_at
  from guide_events
  where guide_slug is not null
  group by guide_slug
),
guide_ranked as (
  select
    row_number() over (
      order by views desc, unique_browsers desc, guide_slug collate "C" asc
    ) as rank,
    guide_slug,
    views,
    unique_browsers,
    last_view_at
  from guide_agg
),
guide_top as (
  select rank, guide_slug, views, unique_browsers, last_view_at
  from guide_ranked
  where rank <= 20
),

-- ---------------------------------------------------------------------------- --
-- ④ 결과 없는 상위 검색어 TOP 20 + ⑤ 코호트용 검색 이벤트 공통 CTE
--    * query_safe: PII 패턴(이메일·URL·전화·주민번호·카드·긴 숫자열)은 null 로 마스킹,
--      그 외는 공백류 연속을 1칸으로 정리
--    * search_scoped = 창 안 · is_test=false 전부 / search_win = 그중 query_safe 있음 · results>=0
--    * "결과 없음"은 results = 0 이 실제 기록된 검색만 (results < 0 unknown 제외)
--    * 1자 검색어(char_length=1)는 TOP 20 개별 행에서 제외
--    * 정렬: zero_results DESC, n DESC, last_at DESC, query_safe C 코드포인트 ASC · rank <= 20
-- ---------------------------------------------------------------------------- --
search_prepared as (
  select
    e.id,
    e.created_at,
    e.session_id,
    e.results,
    e.is_test,
    case
      when e.query_norm is null then null
      when btrim(e.query_norm) = '' then null
      when e.query_norm ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
        or e.query_norm ~* '(https?://|www\.)'
        or e.query_norm ~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
        or e.query_norm ~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
      then null
      else btrim(regexp_replace(e.query_norm, '[[:space:]]+', ' ', 'g'))
    end as query_safe
  from public.search_events e
),
search_valid_all as (
  select id, created_at, session_id, results, query_safe
  from search_prepared
  where is_test = false
    and query_safe is not null
    and results >= 0
),
search_scoped as (
  select p.id, p.created_at, p.session_id, p.results, p.query_safe
  from search_prepared p
  cross join bounds b
  where p.is_test = false
    and p.created_at >= b.win_start
    and p.created_at <  b.win_end
),
search_win as (
  select s.id, s.created_at, s.session_id, s.results, s.query_safe
  from search_scoped s
  where s.query_safe is not null
    and s.results >= 0
),
term_agg as (
  select
    query_safe,
    count(*)                                            as n,
    count(*) filter (where results = 0)                 as zero_results,
    round((count(*) filter (where results = 0))::numeric * 100
          / nullif(count(*), 0), 2)                     as zero_rate_pct,
    max(created_at)                                     as last_at
  from search_win
  group by query_safe
),
term_researched as (
  select
    t.query_safe,
    t.n,
    t.zero_results,
    t.zero_rate_pct,
    t.last_at,
    exists (
      select 1
      from search_win z
      where z.query_safe = t.query_safe
        and z.results = 0
        and exists (
          select 1
          from search_valid_all sv
          where sv.query_safe = z.query_safe
            and sv.id <> z.id
            and sv.created_at >= (((z.created_at at time zone 'Asia/Seoul')::date + 1)::timestamp  at time zone 'Asia/Seoul')
            and sv.created_at <  (((z.created_at at time zone 'Asia/Seoul')::date + 15)::timestamp at time zone 'Asia/Seoul')
        )
    ) as zero_then_researched
  from term_agg t
),
zero_ranked as (
  select
    row_number() over (
      order by zero_results desc, n desc, last_at desc, query_safe collate "C" asc
    ) as rank,
    query_safe,
    n,
    zero_results,
    zero_rate_pct,
    last_at,
    zero_then_researched
  from term_researched
  where zero_results >= 1
    and char_length(query_safe) >= 2
),
zero_top as (
  select rank, query_safe, n, zero_results, zero_rate_pct, last_at, zero_then_researched
  from zero_ranked
  where rank <= 20
),

-- ---------------------------------------------------------------------------- --
-- ⑤ 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI (200명 / 15% 해석은 위 ⚠ 참고)
--    * 브라우저 대리 키 = session_id (30분 anchor UUID)
--    * first_seen = 그 브라우저의 비테스트 검색 전체 이력 중 가장 이른 KST 날짜
--    * 관찰 완료 ⇔ first_seen <= report_date - 14  (관찰 기간 = first_seen+1일 ~ +14일 KST)
--    * 분모 zero_result_events = 창 안 results=0 · 관찰 완료 브라우저 이벤트
--    * 분자 researched_events = 그중 같은 query_safe 재검색(results>=0 · 자기 제외)이
--      [0건일+1일 00:00 KST, 0건일+15일 00:00 KST) 안에 1건 이상 있는 이벤트
--    * researched_rate_pct = round(분자 ÷ 분모 × 100, 2) · 분모 0 → null → PENDING_DATA
--    * first_search_browsers = 창 안 비테스트 검색을 1건 이상 남긴 고유 session_id 수 (>=200 PASS)
-- ---------------------------------------------------------------------------- --
browser_first as (
  select
    e.session_id                                        as browser_key,
    min((e.created_at at time zone 'Asia/Seoul')::date) as first_seen
  from public.search_events e
  where e.is_test = false
  group by e.session_id
),
complete_browsers as (
  select bf.browser_key
  from browser_first bf
  cross join params p
  where bf.first_seen <= p.report_date - 14
),
zero_all as (
  select
    z.id,
    z.created_at,
    z.session_id,
    z.query_safe,
    (z.created_at at time zone 'Asia/Seoul')::date as zero_date
  from search_win z
  where z.results = 0
),
zero_events as (
  select z.id, z.query_safe, z.created_at, z.zero_date
  from zero_all z
  join complete_browsers cb on cb.browser_key = z.session_id
),
cohort_researched as (
  select
    z.id,
    exists (
      select 1
      from public.search_events r
      where r.query_norm = z.query_safe
        and r.is_test = false
        and r.results >= 0
        and r.id <> z.id
        and r.created_at >= ((z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul')
        and r.created_at <  ((z.zero_date + 15)::timestamp at time zone 'Asia/Seoul')
    ) as is_researched
  from zero_events z
),
searched_browsers as (
  select distinct w.session_id as browser_key
  from search_win w
),
cohort as (
  select
    (select count(*) from zero_events)                         as zero_result_events,
    count(*) filter (where is_researched)                      as researched_events,
    round(
      (count(*) filter (where is_researched))::numeric * 100
      / nullif(count(*), 0), 2
    )                                                          as researched_rate_pct,
    (select count(*) from searched_browsers)                   as first_search_browsers,
    (select count(*)
       from searched_browsers sb
       join browser_first bf on bf.browser_key = sb.browser_key
       cross join bounds b
      where bf.first_seen >= b.first_day
        and bf.first_seen <= b.report_date)                    as new_first_seen_browsers,
    (select count(*) from zero_all z
      where z.session_id not in (select browser_key from complete_browsers))
                                                               as excluded_incomplete_events,
    (select count(distinct z.session_id) from zero_all z
      where z.session_id not in (select browser_key from complete_browsers))
                                                               as incomplete_browsers,
    (select count(*) from search_scoped sc
      where sc.results < 0
        and sc.session_id in (select browser_key from complete_browsers))
                                                               as unknown_results_events,
    (select count(*)
       from public.search_events e
       cross join bounds b
      where e.created_at >= b.win_start
        and e.created_at <  b.win_end
        and e.is_test = true)                                  as test_events_excluded
  from cohort_researched
),
cohort_rows as (
  select
    v.row_no,
    v.metric,
    v.value,
    v.threshold,
    v.verdict,
    v.note
  from cohort c
  cross join lateral (
    values
      (1, 'zero_result_events', c.zero_result_events::numeric, null::numeric, null::text,
       '분모: 창 안 results=0 · is_test=false · 관찰 완료 브라우저(first_seen <= report_date-14) 이벤트'),
      (2, 'researched_events', c.researched_events::numeric, null::numeric, null::text,
       '분자: 0건 검색 뒤 같은 검색어 재검색(results>=0)이 +1일~+14일 KST(당일 제외) 안에 1건 이상'),
      (3, 'researched_rate_pct', c.researched_rate_pct, 15.0,
       case
         when c.researched_rate_pct is null then 'PENDING_DATA'
         when c.researched_rate_pct >= 15.0 then 'PASS'
         else 'FAIL'
       end,
       'KPI ② 14일 KST 재검색률 — 내부 기준 15.0% 이상 PASS · 14.9 FAIL / 15.0 PASS · 분모 0·관찰 미완료 → PENDING_DATA'),
      (4, 'first_search_browsers', c.first_search_browsers::numeric, 200,
       case
         when c.first_search_browsers >= 200 then 'PASS'
         else 'FAIL'
       end,
       'KPI ① 첫 검색 브라우저(고유 session_id) — 내부 기준 200명 이상 PASS · 199 FAIL / 200 PASS'),
      (5, 'new_first_seen_browsers', c.new_first_seen_browsers::numeric, null::numeric, null::text,
       '그중 first_seen 이 창 안 날짜(D-13~D)인 신규 브라우저 수'),
      (6, 'excluded_incomplete_events', c.excluded_incomplete_events::numeric, null::numeric, null::text,
       '제외: 관찰 미완료(first_seen > report_date-14) 브라우저의 0건 이벤트 — 런칭 1일차에는 대부분 여기로 분류된다'),
      (7, 'incomplete_browsers', c.incomplete_browsers::numeric, null::numeric, null::text,
       '제외된 관찰 미완료 브라우저(고유 session_id) 수'),
      (8, 'unknown_results_events', c.unknown_results_events::numeric, null::numeric, null::text,
       '제외: 관찰 완료 브라우저의 results<0(unknown) 검색 이벤트'),
      (9, 'test_events_excluded', c.test_events_excluded::numeric, null::numeric, null::text,
       '제외: 창 안 is_test=true(테스트·QA) 검색 이벤트')
  ) as v(row_no, metric, value, threshold, verdict, note)
)

-- ---------------------------------------------------------------------------- --
-- 5종 한 번에 출력 — section 순서, 각 section 안의 row_no 순서
-- ---------------------------------------------------------------------------- --
select
  '1_daily_uv_pv'::text                                         as section,
  row_number() over (order by kst_date)::int                    as row_no,
  jsonb_build_object(
    'kst_date', to_char(kst_date, 'YYYY-MM-DD'),
    'pv', pv,
    'uv', uv,
    'mobile_share_pct', null,
    'mobile_note', 'page_views 에 기기·뷰포트 컬럼 없음(IP·UA 미저장 원칙) — 현재 스키마로 모바일 비중 측정 불가'
  )                                                             as data
from daily_rows

union all

select
  '2_referrer_channels'::text                                   as section,
  sort_order::int                                               as row_no,
  jsonb_build_object(
    'channel', channel,
    'page_views', page_views,
    'unique_browsers', unique_browsers,
    'share_pct', share_pct
  )                                                             as data
from channel_rows

union all

select
  '3_top_guides'::text                                          as section,
  rank::int                                                     as row_no,
  jsonb_build_object(
    'rank', rank::int,
    'guide_slug', guide_slug,
    'views', views,
    'unique_browsers', unique_browsers,
    'last_view_kst', to_char(last_view_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS')
  )                                                             as data
from guide_top

union all

select
  '4_zero_result_queries'::text                                 as section,
  rank::int                                                     as row_no,
  jsonb_build_object(
    'rank', rank::int,
    'query_norm', query_safe,
    'n', n,
    'zero_results', zero_results,
    'zero_rate_pct', zero_rate_pct,
    'last_kst', to_char(last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS'),
    'zero_then_researched', zero_then_researched
  )                                                             as data
from zero_top

union all

select
  '5_research_rate_cohort'::text                                as section,
  row_no::int                                                   as row_no,
  jsonb_build_object(
    'metric', metric,
    'value', value,
    'threshold', threshold,
    'verdict', verdict,
    'note', note
  )                                                             as data
from cohort_rows

order by section, row_no;
