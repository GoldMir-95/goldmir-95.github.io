-- ============================================================================
-- [181-A] NEXA 성장 추이 비교 — 주간 UV/PV 증감률 · 유입경로별 전환(검색 실행률) ·
--         0건 검색어 해소율 — 읽기 전용 SELECT
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 운영 DB 미적용 · 정적 검증만)**
--   * 이 파일은 읽기 전용 SELECT(CTE 포함) 만 포함한다(INSERT/UPDATE/DELETE/DDL 없음).
--   * 원천 테이블 — `nextjs-app/supabase/migrations/001_init_production.sql` (source d6fb7c82 기준):
--       · public.page_views    : id, created_at, browser_id, path, referrer_host,
--                                utm_source, utm_medium, utm_campaign, lang, is_test
--       · public.search_events : id, created_at, session_id, query_norm, results, lang, is_test
--     source 에 있는 migrations 001·003·004·005 를 전수 확인했다.
--     · 006(device_class · game_slug)은 열린 Draft PR #316 에만 있고 source 에는 없다
--       → 이 파일은 그 컬럼들을 읽지 않는다. 기기별·게임별 분해 자리는 `null::text` + 주석이다.
--     · 스키마에 없는 값(채널별 검색 귀속 등)은 추정·비례 배분하지 않고
--       `null` + 상태 열/주석으로 정직하게 표기한다.
--
-- 파라미터: $1 = 기준일 D (date, KST 달력일). 예: date '2026-12-27'
--   (Supabase SQL Editor 처럼 $1 바인딩이 없는 곳에서 직접 돌릴 때는
--    `$1::date` 를 `date '2026-12-27'` 같은 리터럴로 바꿔 실행한다.)
--   KST = UTC+9 (DST 없음): KST 00:00 = 전날 UTC 15:00.
--   공통 제외: is_test = true · search_events.results < 0(unknown → 비율 계산 제외).
--
-- 리포트 목록
--   ① 전주 대비 UV/PV 증감률 — 이번 주 [D-6, D] vs 전주 [D-13, D-7] (7 KST 일씩)
--   ② 유입경로별 전환(검색 실행률) — 14일 KST 창 [D-13, D] · 채널 8종 고정 행
--      ②-a 채널별 방문(측정 가능) + 채널별 검색 실행률(NULL + unavailable_schema)
--      ②-b 사이트 전체 검색 실행 밀도(참고 — 채널 귀속 아님)
--   ③ 0건 검색어 해소율 — 기준일 D 전 7일 [D-7, D) vs 후 7일 [D, D+7)
--      0건 검색 비율 변화(pp) + 기준일 전 0건 검색어가 후 창에서 결과를 얻은 비율(%)
-- ============================================================================


-- ----------------------------------------------------------------------------
-- ① 전주 대비 UV/PV 증감률 (7 KST 일 vs 직전 7 KST 일 · is_test=true 제외)
--    * 이번 주 = [D-6 00:00 KST, D+1 00:00 KST) · 전주 = [D-13 00:00 KST, D-6 00:00 KST)
--    * pv = page_views 행 수 · uv = count(distinct browser_id)
--    * 증감률(%) = round((이번 주 − 전주) × 100 / nullif(전주, 0), 2) — 전주가 0/빈 창이면 null
--      (0으로 나누거나 ∞·0% 로 꾸미지 않는다).
--    * 이벤트가 없는 주도 1행으로 나온다(빈 테이블 → 전주·이번 주 0 · 증감률 null).
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    p.report_date                                              as report_date,
    (p.report_date - 13)::date                                 as prev_week_start,
    (p.report_date - 7)::date                                  as prev_week_end,
    (p.report_date - 6)::date                                  as this_week_start,
    p.report_date                                              as this_week_end,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul'  as prev_start_at,
    (p.report_date - 6)::timestamp  at time zone 'Asia/Seoul'  as prev_end_at,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul'  as this_end_at
  from params p
),
prev_week as (
  select
    count(*)                       as pv,
    count(distinct e.browser_id)   as uv
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.prev_start_at
    and e.created_at <  b.prev_end_at
    and e.is_test = false
),
this_week as (
  select
    count(*)                       as pv,
    count(distinct e.browser_id)   as uv
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.prev_end_at
    and e.created_at <  b.this_end_at
    and e.is_test = false
)
select
  b.report_date,
  b.prev_week_start,
  b.prev_week_end,
  b.this_week_start,
  b.this_week_end,
  pw.pv                                                        as prev_week_pv,
  tw.pv                                                        as this_week_pv,
  (tw.pv - pw.pv)                                              as pv_delta,
  round((tw.pv - pw.pv)::numeric * 100 / nullif(pw.pv, 0), 2)  as pv_change_pct,
  pw.uv                                                        as prev_week_uv,
  tw.uv                                                        as this_week_uv,
  (tw.uv - pw.uv)                                              as uv_delta,
  round((tw.uv - pw.uv)::numeric * 100 / nullif(pw.uv, 0), 2)  as uv_change_pct
from bounds b
cross join prev_week pw
cross join this_week tw;


-- ----------------------------------------------------------------------------
-- ②-a 유입경로 8채널별 방문 추이 + 전환(검색 실행률) — 14일 KST 창 [D-13, D]
--    * 채널 분류는 151-A analytics_daily_ops.sql ② 와 같은 결정적 8채널 순서다:
--        google · naver · dcinside · arca_live · direct · utm · internal · other
--    * 측정 가능(001 page_views): 채널별 page_views · unique_browsers · share_pct
--      (채널 8종은 이벤트가 없어도 0행으로 고정 출력).
--    * 채널별 전환(검색 실행률)은 **측정 불가 → NULL 정직 표기**:
--        001 search_events 에는 channel · referrer_host · path 컬럼이 없다.
--        방문 브라우저(page_views.browser_id)와 검색 세션(search_events.session_id)은
--        서로 다른 익명 UUID 로 저장돼 조인할 수 없다(세션 30분 anchor UUID).
--        따라서 채널별 검색 실행 수를 만들지 않고 null::bigint 로 두며,
--        conversion_status = 'unavailable_schema' 로 이유를 밝힌다
--        (사이트 전체 검색 이벤트를 채널 수로 균등 배분하는 추정은 하지 않는다).
--    * device_class 도 006(열린 Draft PR #316)에만 있어 source 스키마에는 없다 → null::text.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end
  from params p
),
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
events as (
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
classified as (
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
  from events ev
),
agg as (
  select
    channel,
    count(*)                   as page_views,
    count(distinct browser_id) as unique_browsers
  from classified
  group by channel
),
total as (
  select count(*) as total_pv from classified
)
select
  c.channel,
  c.sort_order,
  coalesce(a.page_views, 0)                                         as page_views,
  coalesce(a.unique_browsers, 0)                                    as unique_browsers,
  round(coalesce(a.page_views, 0)::numeric * 100 / nullif(t.total_pv, 0), 2) as pv_share_pct,
  null::bigint                                                      as search_events_attributed,
  null::numeric                                                     as search_execution_rate_pct,
  null::text                                                        as device_class,
  'unavailable_schema'::text                                        as conversion_status
from channels c
cross join total t
left join agg a on a.channel = c.channel
order by c.sort_order asc;


-- ----------------------------------------------------------------------------
-- ②-b 사이트 전체 검색 실행 밀도 — 참고용 (채널 귀속 아님 · 전환율 대체 아님)
--    * ②-a 의 채널별 검색 실행률이 스키마 한계로 NULL 이므로, 같은 14일 KST 창의
--      사이트 전체 값만 함께 낸다.
--    * search_events_per_100_page_views = 유효 검색 이벤트(results>=0 · is_test=false)
--      × 100 / page_views — "페이지뷰 100회당 검색 실행 수"(채널별 전환율이 아니다).
--    * zero_result_rate_pct = results=0 이벤트 × 100 / 유효 검색 이벤트.
--    * search_sessions 와 unique_browsers 는 서로 다른 익명 UUID 기준이라 비교·조인하지
--      않는다(각각 별도 값으로만 표기).
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end
  from params p
),
pv as (
  select
    count(*)                     as page_views,
    count(distinct e.browser_id) as unique_browsers
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
se as (
  select
    count(*)                                             as search_events,
    count(distinct e.session_id)                         as search_sessions,
    count(*) filter (where e.results = 0)                as zero_result_events
  from public.search_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
    and e.results >= 0
)
select
  pv.page_views,
  pv.unique_browsers,
  se.search_events,
  se.search_sessions,
  se.zero_result_events,
  round(se.search_events::numeric * 100 / nullif(pv.page_views, 0), 2)      as search_events_per_100_page_views,
  round(se.zero_result_events::numeric * 100 / nullif(se.search_events, 0), 2) as zero_result_rate_pct
from pv
cross join se;


-- ----------------------------------------------------------------------------
-- ③ 0건 검색어 해소율 — 기준일 D 전 7일 vs 후 7일 (KST)
--    * 기준일 $1 = D = 시트/별칭 반영(해소 조치) 기준일.
--      전 창 before = [D-7 00:00 KST, D 00:00 KST) · 후 창 after = [D 00:00 KST, D+7 00:00 KST)
--    * 유효 이벤트 = is_test=false · query_safe 있음(PII 마스킹 통과) · results >= 0
--      (마스킹 규칙은 151-A analytics_daily_ops.sql ④ 와 같다).
--    * before_zero_rate_pct / after_zero_rate_pct = results=0 인 유효 검색 이벤트 비율(%)
--      → zero_rate_change_pp = after − before (퍼센트 포인트, 음수면 0건 비율 감소).
--    * 0건 검색어 해소율 zero_query_resolution_rate_pct:
--        기준일 전 창에서 results=0 이 1회 이상 관측된 고유 query_norm(분모) 중
--        기준일 후 창에서 results>=1 이 관측된 검색어(분자)의 비율(%).
--        후 창에서 아예 검색되지 않은 검색어(not_seen_after_queries)는 미해소로 센다.
--        분모 0 → null.
--    * game_slug: 001 search_events 에 game_slug 컬럼이 없다(006 은 source 미반영)
--      → 게임별 분해 불가. 게임별 값은 추정하지 않고 null::text 로 정직 표기한다.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    p.report_date                                            as report_date,
    (p.report_date - 7)::date                                as before_start_date,
    (p.report_date - 1)::date                                as before_end_date,
    p.report_date                                            as after_start_date,
    (p.report_date + 6)::date                                as after_end_date,
    (p.report_date - 7)::timestamp at time zone 'Asia/Seoul' as before_start_at,
    p.report_date::timestamp        at time zone 'Asia/Seoul' as cutoff_at,
    (p.report_date + 7)::timestamp  at time zone 'Asia/Seoul' as after_end_at
  from params p
),
prepared as (
  select
    e.id,
    e.created_at,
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
    end as query_norm
  from public.search_events e
),
valid as (
  select id, created_at, results, query_norm
  from prepared
  where is_test = false
    and query_norm is not null
    and results >= 0
),
before_events as (
  select v.query_norm, v.results
  from valid v
  cross join bounds b
  where v.created_at >= b.before_start_at
    and v.created_at <  b.cutoff_at
),
after_events as (
  select v.query_norm, v.results
  from valid v
  cross join bounds b
  where v.created_at >= b.cutoff_at
    and v.created_at <  b.after_end_at
),
before_stats as (
  select
    count(*)                              as searches,
    count(*) filter (where results = 0)   as zero_searches
  from before_events
),
after_stats as (
  select
    count(*)                              as searches,
    count(*) filter (where results = 0)   as zero_searches
  from after_events
),
before_zero_terms as (
  select distinct query_norm
  from before_events
  where results = 0
),
after_terms as (
  select
    query_norm,
    bool_or(results = 0)  as still_zero,
    bool_or(results >= 1) as has_results
  from after_events
  group by query_norm
),
resolution as (
  select
    count(*)                                                                        as zero_queries_before,
    count(*) filter (where aft.has_results is true and coalesce(aft.still_zero, false) = false) as resolved_queries,
    count(*) filter (where aft.still_zero is true)                                   as still_zero_queries,
    count(*) filter (where aft.query_norm is null)                                   as not_seen_after_queries
  from before_zero_terms bz
  left join after_terms aft on aft.query_norm = bz.query_norm
),
rates as (
  select
    bs.searches                                                                     as before_searches,
    bs.zero_searches                                                                as before_zero_searches,
    round(bs.zero_searches::numeric * 100 / nullif(bs.searches, 0), 2)              as before_zero_rate_pct,
    af.searches                                                                     as after_searches,
    af.zero_searches                                                                as after_zero_searches,
    round(af.zero_searches::numeric * 100 / nullif(af.searches, 0), 2)              as after_zero_rate_pct
  from before_stats bs
  cross join after_stats af
)
select
  b.report_date,
  b.before_start_date,
  b.before_end_date,
  b.after_start_date,
  b.after_end_date,
  r.before_searches,
  r.before_zero_searches,
  r.before_zero_rate_pct,
  r.after_searches,
  r.after_zero_searches,
  r.after_zero_rate_pct,
  round(r.after_zero_rate_pct - r.before_zero_rate_pct, 2)                          as zero_rate_change_pp,
  res.zero_queries_before,
  res.resolved_queries,
  res.still_zero_queries,
  res.not_seen_after_queries,
  round(res.resolved_queries::numeric * 100 / nullif(res.zero_queries_before, 0), 2) as zero_query_resolution_rate_pct,
  null::text                                                                        as game_slug
from bounds b
cross join rates r
cross join resolution res;
