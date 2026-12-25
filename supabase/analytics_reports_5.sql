-- ============================================================================
-- [제안 초안 · 122-A] NEXA 분석 5종 리포트 — 경계 케이스 검증용 독립 SQL
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(미적용 · 실제 Postgres 서버 실행 미검증)**
--   * 이 파일은 읽기 전용 SELECT·WITH 뿐이다(INSERT/UPDATE/DELETE 없음).
--   * 저장소의 정적 사이트는 Supabase/PostgreSQL 에 연결되어 있지 않다.
--   * PR #217(120-A)이 supabase/analytics.sql 에 ④ 절을 가산하므로 이 파일은
--     analytics.sql 을 건드리지 않는 **별도 파일**로 5종 리포트를 독립 작성한다(충돌 0).
--   * 로컬 검증은 정적 SQL 검사 + pglast(PostgreSQL 파서) 구문 검사 + SQLite
--     시뮬레이터(+ Python 레퍼런스) 교차 검증으로 했다.
--     → tests/122a/test_122a_rls_and_5_reports.py · docs/122a-supabase-rls-and-5-reports.md
--
-- 파라미터: $1 = 기준일 D (date, KST 달력일). 예: date '2026-12-26'
--   (Supabase SQL Editor 처럼 $1 바인딩이 없는 곳에서 직접 돌릴 때는 $1::date 를
--    date '2026-12-26' 같은 리터럴로 바꾼다.)
--
-- 공통 창(반열린 구간) — analytics.sql 과 같은 규칙:
--   [D-13 00:00:00 KST, D+1 00:00:00 KST)  = 14개 KST 달력일
--   = UTC [D-14 15:00:00Z, D 15:00:00Z)      (KST = UTC+9, DST 없음)
--   * 시작 정각 포함, 끝 정각 미포함.
--
-- 공통 제외 규칙:
--   * is_test = true — 5종 리포트 모두에서 제외(일부 별도 건수만 표기).
--   * results < 0 (unknown) — ④·⑤ 계산에서 제외, 별도 건수(unknown_results_events)로 표기.
--
-- 리포트 목록:
--   ① 일별 UV/PV (KST 달력일)                         — 원천: public.page_events
--   ② 유입 경로 (referrer_host / UTM 채널)            — 원천: public.page_events
--   ③ 인기 공략 TOP 20 (경로→slug · 조회수·고유 브라우저) — 원천: public.page_events
--   ④ 14일 KST 재검색률 (관찰 완료 브라우저 코호트)    — 원천: public.search_events
--   ⑤ 결과 0건 검색어 TOP 20 (+ ⑤-b 제외·분리 요약)   — 원천: public.search_events
-- ============================================================================


-- ----------------------------------------------------------------------------
-- ① 일별 UV/PV (KST 달력일 기준 · 최근 14일 창 · is_test=true 제외)
--    * kst_date = (created_at at time zone 'Asia/Seoul')::date
--      → UTC 저장 시각을 KST 달력일로 해석한다. 자정 경계:
--        KST 23:59:59 는 그 날, KST 00:00:00(UTC 15:00:00 전날) 은 다음 날.
--    * pv = 그 KST 날짜의 page_events 행 수 (is_test=false)
--    * uv = 그 KST 날짜의 고유 browser_id 수 (count distinct)
--    * 창 안 14개 KST 날짜를 generate_series 로 모두 내고, 이벤트가 없는 날은
--      pv=0 · uv=0 (빈 테이블 → 14행 전부 0). 정렬: kst_date ASC.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 13)::date                                   as first_day,
    p.report_date                                                as last_day,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul'    as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul'    as win_end
  from params p
),
days as (
  select (b.first_day + g.n)::date as kst_date
  from bounds b
  cross join generate_series(0, 13) as g(n)
),
daily as (
  select
    (e.created_at at time zone 'Asia/Seoul')::date as kst_date,
    count(*)                                       as pv,
    count(distinct e.browser_id)                   as uv
  from public.page_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
  group by 1
)
select
  d.kst_date,
  coalesce(x.pv, 0) as pv,
  coalesce(x.uv, 0) as uv
from days d
left join daily x on x.kst_date = d.kst_date
order by d.kst_date asc;


-- ----------------------------------------------------------------------------
-- ② 유입 경로 (referrer_host / UTM 채널 집계 · 최근 14일 창 · is_test=true 제외)
--    채널 정규화 규칙(결정적):
--      1) utm_source 또는 utm_medium 이 있으면  channel_group='utm'
--         channel = 'utm:' || utm_source(없으면 '(none)')
--                   || (utm_medium 있으면 '/' || utm_medium)
--         * utm_campaign 만 있는 행은 UTM 채널로 보지 않고 아래 2~4 로 보낸다.
--      2) referrer_host 가 null/빈 값/'-'/(none) → channel_group='direct', channel='direct'
--      3) referrer_host 가 운영 도메인(goldmir-95.github.io 또는 그 하위 도메인) → 'internal'
--      4) 그 외 referrer_host → channel_group='referral', channel = 정규화 호스트
--    referrer_host 정규화: 소문자 · 앞뒤 공백 제거 · 스킴(https:// 등) 제거 ·
--      '/' 뒤(경로)와 ':' 뒤(포트) 제거 · 선행 'www.' 제거.
--    출력: channel_group, channel, page_views, unique_browsers,
--          share_pct = round(page_views * 100 / 전체 page_views, 2) (분모 0 → null)
--    정렬: page_views DESC, unique_browsers DESC, channel C 코드포인트 ASC.
--    운영 도메인이 바뀌면 own_hosts 목록만 갱신한다.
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
events as (
  select
    e.browser_id,
    e.created_at,
    nullif(nullif(nullif(btrim(lower(e.referrer_host)), ''), '-'), '(none)') as ref_raw,
    nullif(btrim(lower(e.utm_source)), '')   as utm_source,
    nullif(btrim(lower(e.utm_medium)), '')   as utm_medium,
    nullif(btrim(lower(e.utm_campaign)), '') as utm_campaign
  from public.page_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
hosts as (
  select
    browser_id,
    created_at,
    utm_source,
    utm_medium,
    nullif(
      regexp_replace(
        split_part(
          split_part(
            regexp_replace(coalesce(ref_raw, ''), '^[a-z][a-z0-9+.-]*://', ''),
            '/', 1
          ),
          ':', 1
        ),
        '^www[.]', ''
      ),
      ''
    ) as referrer_host
  from events
),
classified as (
  select
    h.browser_id,
    case
      when h.utm_source is not null or h.utm_medium is not null then 'utm'
      when h.referrer_host is null then 'direct'
      when oh.host is not null then 'internal'
      else 'referral'
    end as channel_group,
    case
      when h.utm_source is not null or h.utm_medium is not null
        then 'utm:' || coalesce(h.utm_source, '(none)')
             || case when h.utm_medium is not null then '/' || h.utm_medium else '' end
      when h.referrer_host is null then 'direct'
      when oh.host is not null then 'internal'
      else h.referrer_host
    end as channel
  from hosts h
  left join own_hosts oh
    on h.referrer_host = oh.host
    or h.referrer_host like '%.' || oh.host
),
agg as (
  select
    channel_group,
    channel,
    count(*)                  as page_views,
    count(distinct browser_id) as unique_browsers
  from classified
  group by channel_group, channel
)
select
  channel_group,
  channel,
  page_views,
  unique_browsers,
  round(page_views::numeric * 100 / nullif(sum(page_views) over (), 0), 2) as share_pct
from agg
order by page_views desc, unique_browsers desc, channel collate "C" asc;


-- ----------------------------------------------------------------------------
-- ③ 인기 공략 TOP 20 (경로→slug · 조회수·고유 브라우저 수 · 최근 14일 창 · is_test=true 제외)
--    * 공략 경로: /{lang}/guides/<slug>/ (lang ∈ ko·en·zh-hant, 슬러그 [a-z0-9-], 끝 슬래시 선택)
--      - 방어 정규화: path 에서 '#' 뒤·'?' 뒤를 잘라낸 경로로 판정한다.
--      - 대문자 lang(/KO/…)·공략 목록(/ko/guides/)·다른 경로는 제외(guide_slug null).
--    * 3개 언어의 같은 slug 는 하나로 합산(group by guide_slug).
--    * views = 조회수(count(*)), unique_browsers = 고유 browser_id 수(count distinct)
--    * 동률 정렬(결정적): views DESC, unique_browsers DESC, guide_slug C 코드포인트 ASC.
--    * rank = row_number() (1..20), rank <= 20 만 반환. limit 대신 rank 조건으로 절단.
--    * last_view_kst = 그 slug 의 마지막 조회 시각(KST 'YYYY-MM-DD HH24:MI:SS').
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
guides as (
  select
    e.browser_id,
    e.created_at,
    substring(
      split_part(split_part(e.path, '#', 1), '?', 1)
      from '^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$'
    ) as guide_slug
  from public.page_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
agg as (
  select
    guide_slug,
    count(*)                  as views,
    count(distinct browser_id) as unique_browsers,
    max(created_at)           as last_view_at
  from guides
  where guide_slug is not null
  group by guide_slug
),
ranked as (
  select
    row_number() over (
      order by views desc, unique_browsers desc, guide_slug collate "C" asc
    ) as rank,
    guide_slug,
    views,
    unique_browsers,
    to_char(last_view_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS') as last_view_kst
  from agg
)
select
  rank,
  guide_slug,
  views,
  unique_browsers,
  last_view_kst
from ranked
where rank <= 20
order by rank asc;


-- ----------------------------------------------------------------------------
-- 4 14일 KST 재검색률 — 관찰 완료 브라우저 코호트(관찰 미완료 브라우저 분모 제외)
--    * 원천: public.search_events · 창 [D-13 00:00, D+1 00:00) KST · is_test=false
--    * 브라우저 대리 키 = session_id(30분 anchor UUID). first_seen = 그 브라우저의
--      비테스트 검색 **전체 이력** 중 가장 이른 KST 날짜(is_test=true 는 무시).
--    * 관찰 기간 = [first_seen+1일 00:00 KST, first_seen+15일 00:00 KST) = +1~+14일
--    * 관찰 완료 ⇔ first_seen <= report_date - 14
--        · first_seen = D-14 → 포함 (관찰 [D-13, D] 가 D+1 00:00 에 끝남)
--        · first_seen = D-13 → 제외 (관찰 [D-12, D+1] 미완료)
--        · first_seen = D    → 제외
--    * 분모 zero_result_events = 창 안 results=0 · is_test=false · 관찰 완료 브라우저 이벤트
--    * 분자 researched_events = 그중 같은 query_norm 재검색(results>=0 · is_test=false ·
--      자기 자신 제외)이 [zero_date+1, zero_date+15) KST 안에 1건 이상 있는 이벤트
--        → 당일(0일) 제외 · +1일~+14일 포함 · +15일 00:00:00 KST 제외
--    * researched_rate_pct = round(분자 ÷ 분모 × 100, 2) · 분모 0 → null
--    * 제외 건수: excluded_incomplete_events(관찰 미완료 브라우저의 0건 이벤트) ·
--      incomplete_browsers · unknown_results_events(관찰 완료 브라우저의 results<0) ·
--      test_events_excluded(창 안 is_test=true)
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
win as (
  select e.id, e.created_at, e.session_id, e.query_norm, e.results
  from public.search_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
zero_all as (
  select
    z.id, z.created_at, z.session_id, z.query_norm,
    (z.created_at at time zone 'Asia/Seoul')::date as zero_date
  from win z
  where z.results = 0
),
zero_events as (
  select z.id, z.query_norm, z.created_at, z.zero_date
  from zero_all z
  join complete_browsers cb on cb.browser_key = z.session_id
),
researched as (
  select
    z.id,
    exists (
      select 1
      from public.search_events r
      where r.query_norm = z.query_norm
        and r.is_test = false
        and r.results >= 0
        and r.id <> z.id
        and r.created_at >= ((z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul')
        and r.created_at <  ((z.zero_date + 15)::timestamp at time zone 'Asia/Seoul')
    ) as is_researched
  from zero_events z
)
select
  (select count(*) from zero_events)                         as zero_result_events,
  count(*) filter (where is_researched)                      as researched_events,
  round(
    (count(*) filter (where is_researched))::numeric * 100
    / nullif(count(*), 0), 2
  )                                                          as researched_rate_pct,
  (select count(*) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers))
                                                             as excluded_incomplete_events,
  (select count(distinct z.session_id) from zero_all z
    where z.session_id not in (select browser_key from complete_browsers))
                                                             as incomplete_browsers,
  (select count(*) from win w
    where w.results < 0
      and w.session_id in (select browser_key from complete_browsers))
                                                             as unknown_results_events,
  (select count(*)
     from public.search_events e
     cross join bounds b
    where e.created_at >= b.win_start
      and e.created_at <  b.win_end
      and e.is_test = true)                                  as test_events_excluded
from researched;


-- ----------------------------------------------------------------------------
-- ⑤ 결과 0건 검색어 TOP 20 (같은 14일 KST 창 · is_test=true 제외)
--    * 원천: public.search_events
--    * 방어 정규화 query_safe:
--        - null · 공백뿐 · PII 패턴(이메일·URL·전화·주민번호·카드·긴 숫자열) → null(마스킹)
--          (스키마 CHECK·트리거가 이미 막지만, 이관·레거시 행 대비 리포트에서 한 번 더 제외)
--        - 그 외: 공백류 연속 → 1칸, 앞뒤 trim (대소문자·구두점은 바꾸지 않는다)
--    * 제외: is_test=true · query_safe null · results<0(unknown) · 빈 검색어
--    * 대상: 창 안 results=0 이 1건 이상인 query_safe 중 char_length >= 2 (1자는 ⑤-b 로 분리)
--    * 정렬(결정적): zero_results DESC, n DESC, last_at DESC, query_norm C 코드포인트 ASC
--    * 열: rank · query_norm · n · zero_results · zero_rate_pct · last_kst ·
--          zero_then_researched(그 검색어의 0건 이벤트 중 +1~+14일 KST 재검색이 있는지)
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
valid_all as (
  select id, created_at, results, query_norm
  from prepared
  where is_test = false
    and query_norm is not null
    and results >= 0
),
win as (
  select v.id, v.created_at, v.results, v.query_norm
  from valid_all v
  cross join bounds b
  where v.created_at >= b.win_start
    and v.created_at <  b.win_end
),
terms as (
  select
    query_norm,
    count(*)                                            as n,
    count(*) filter (where results = 0)                 as zero_results,
    round((count(*) filter (where results = 0))::numeric * 100
          / nullif(count(*), 0), 2)                     as zero_rate_pct,
    max(created_at)                                     as last_at
  from win
  group by query_norm
),
terms_researched as (
  select
    t.query_norm,
    t.n,
    t.zero_results,
    t.zero_rate_pct,
    t.last_at,
    exists (
      select 1
      from win z
      where z.query_norm = t.query_norm
        and z.results = 0
        and exists (
          select 1
          from valid_all r
          where r.query_norm = z.query_norm
            and r.id <> z.id
            and r.created_at >= (((z.created_at at time zone 'Asia/Seoul')::date + 1)::timestamp  at time zone 'Asia/Seoul')
            and r.created_at <  (((z.created_at at time zone 'Asia/Seoul')::date + 15)::timestamp at time zone 'Asia/Seoul')
        )
    ) as zero_then_researched
  from terms t
)
select
  row_number() over (
    order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
  ) as rank,
  query_norm,
  n,
  zero_results,
  zero_rate_pct,
  to_char(last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS') as last_kst,
  zero_then_researched
from terms_researched
where zero_results >= 1
  and char_length(query_norm) >= 2
order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
limit 20;


-- ----------------------------------------------------------------------------
-- ⑤-b 결과 0건 TOP 20 제외·분리 요약 (같은 14일 KST 창)
--    * masked_events_excluded = is_test=false 이고 PII·null·빈 값으로 마스킹된 이벤트 수
--    * unknown_results_events  = is_test=false · query_safe 있음 · results<0 이벤트 수
--    * test_events_excluded    = 창 안 is_test=true 이벤트 수
--    * zero_result_events      = 유효 이벤트 중 results=0 이벤트 수
--    * one_char_terms / one_char_n / one_char_zero_results
--         = 0건이 1건 이상인 1자 검색어(char_length = 1)의 검색어 수·전체 검색 수·0건 수
--           (⑤ TOP 20 개별 행에서는 제외한 몫)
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
scoped as (
  select p.id, p.created_at, p.results, p.is_test, p.query_norm
  from prepared p
  cross join bounds b
  where p.created_at >= b.win_start
    and p.created_at <  b.win_end
),
live as (
  select id, created_at, results, query_norm
  from scoped
  where is_test = false
    and query_norm is not null
    and results >= 0
),
terms as (
  select
    query_norm,
    count(*)                            as n,
    count(*) filter (where results = 0) as zero_results
  from live
  group by query_norm
)
select
  (select count(*) from scoped where is_test = false and query_norm is null)
                                                                    as masked_events_excluded,
  (select count(*) from scoped
    where is_test = false and query_norm is not null and results < 0)
                                                                    as unknown_results_events,
  (select count(*) from scoped where is_test = true)                as test_events_excluded,
  (select count(*) from live where results = 0)                     as zero_result_events,
  count(*) filter (where zero_results >= 1 and char_length(query_norm) = 1)
                                                                    as one_char_terms,
  coalesce(sum(n) filter (where zero_results >= 1 and char_length(query_norm) = 1), 0)
                                                                    as one_char_n,
  coalesce(sum(zero_results) filter (where zero_results >= 1 and char_length(query_norm) = 1), 0)
                                                                    as one_char_zero_results
from terms;
-- ============================================================================
