-- ============================================================================
-- [150-A / 151-A] NEXA 일일 운영 분석(Daily Ops) 통합 리포트 — 읽기 전용 SELECT 6종
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 운영 DB 미적용 · 정적 검증만)**
--   * 이 파일은 읽기 전용 SELECT·WITH 뿐이다(INSERT/UPDATE/DELETE/DDL 없음).
--   * 원천 테이블: 149-A `nextjs-app/supabase/migrations/001_init_production.sql`
--       - public.page_views    : 익명 페이지 조회 로그(append-only)
--           (created_at, browser_id, path, referrer_host, utm_source, utm_medium, utm_campaign, lang, is_test)
--       - public.search_events : 익명 검색 로그
--           (id, created_at, session_id, query_norm, results, lang, is_test)
--     호환 뷰 public.page_events(→ page_views)도 있지만 이 파일은 001 정본을 직접 읽는다.
--   * 122-A `supabase/analytics_reports_5.sql` 과 같은 창·제외·경계 규칙을 쓰되
--     ① 유입경로를 150-A 지시서의 6개 채널(google·naver·dcinside·arca_live·direct·utm)로
--     묶고, ⑤ 14일 KST 재검색률 코호트에 KPI ①(첫 검색 브라우저)을 함께 싣는다.
--
-- 파라미터: $1 = 기준일 D (date, KST 달력일). 예: date '2026-12-26'
--   (Supabase SQL Editor 처럼 $1 바인딩이 없는 곳에서 직접 돌릴 때는 $1::date 를
--    date '2026-12-26' 같은 리터럴로 바꾼다.)
--
-- 공통 창(반열린 구간) — 116-A·122-A·125-A·143-A 와 동일:
--   [D-13 00:00:00 KST, D+1 00:00:00 KST)  = 14개 KST 달력일
--   = UTC [D-14 15:00:00Z, D 15:00:00Z)      (KST = UTC+9, DST 없음)
--   * 시작 정각 포함, 끝 정각 미포함.
--
-- 공통 제외 규칙:
--   * is_test = true — 모든 리포트 집계에서 제외(별도 건수만 표기).
--   * results < 0 (unknown) — 검색 비율·TOP20 계산에서 제외, unknown_results_events 로 별도 표기.
--   * 1자 검색어(char_length = 1) — 재검색률 분모에는 포함, TOP 20 개별 행에서는 빼고
--     ④-b 의 기타(1자) 합계로 분리.
--
-- 개인정보: 이 파일은 집계값만 낸다. 이메일·전화·실명·IP·User-Agent 컬럼은 원천에 없고,
--   검색어는 방어적으로 PII 패턴을 한 번 더 마스킹한 뒤(query_safe) 집계한다.
--
-- 리포트 목록
--   ① 일별 UV/PV (KST 달력일 · 최근 14일)                  — 원천: public.page_views
--   ② 유입경로 6채널(google·naver·dcinside·arca_live·direct·utm) — 원천: public.page_views
--   ③ 인기 공략 TOP 20 (경로→guide_slug)                     — 원천: public.page_views
--   ④ 실측 0건 검색어 TOP 20 (+ ④-b 제외·분리 요약)          — 원천: public.search_events
--   ⑤ 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI         — 원천: public.search_events
-- ============================================================================


-- ----------------------------------------------------------------------------
-- ① 일별 UV/PV (KST 달력일 기준 · 최근 14일 창 · is_test=true 제외)
--    * kst_date = (created_at at time zone 'Asia/Seoul')::date
--      → UTC 저장 시각을 KST 달력일로 해석한다. 자정 경계:
--        KST 23:59:59 는 그 날, KST 00:00:00(UTC 15:00:00 전날) 은 다음 날.
--    * pv = 그 KST 날짜의 page_views 행 수 (is_test=false)
--    * uv = 그 KST 날짜의 고유 browser_id 수 (count distinct)
--    * 창 안 14개 KST 날짜를 generate_series 로 모두 내고, 이벤트가 없는 날은
--      pv=0 · uv=0 (빈 테이블 → 14행 전부 0). 정렬: kst_date ASC.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 13)::date                                as first_day,
    p.report_date                                             as last_day,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end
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
  from public.page_views e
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
-- ② 유입경로 6채널 (google · naver · dcinside · arca_live · direct · utm)
--    + 자사 내 이동(internal) · 기타(other) 를 함께 내어 합계가 전체 PV 와 맞는다.
--    * 최근 14일 창 · is_test=true 제외.
--    * 채널 판정 순서(결정적):
--        1) utm_source 또는 utm_medium 이 있으면            → channel='utm'
--        2) referrer_host 가 null/빈 값/'-'/'(none)'        → channel='direct'
--        3) referrer_host 가 운영 도메인(또는 internal)      → channel='internal'
--        4) Google 계열 호스트 (google.*, news.google.com)   → channel='google'
--        5) Naver 계열 호스트 (naver.*, search.naver.com 등) → channel='naver'
--        6) DC Inside 계열 (dcinside.*)                      → channel='dcinside'
--        7) Arca Live (arca.live)                            → channel='arca_live'
--        8) 그 외 외부 호스트                                → channel='other'
--      * referrer_host 방어 정규화: 소문자 · 앞뒤 공백 제거 · 스킴 제거 · '/' 뒤(경로)와
--        ':' 뒤(포트) 제거 · 선행 'www.' 제거 (001 CHECK 를 이미 통과한 값이면 그대로다).
--    * 출력: channel · page_views · unique_browsers · share_pct(전체 PV 대비 %,
--      round 2자리, 분모 0 → null). 채널 8종을 항상 0행 포함해 고정 순서로 낸다.
--    * 운영 도메인이 바뀌면 own_hosts 목록만 갱신한다.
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
    e.created_at,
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
    nullif(lower(btrim(e.utm_source)), '')   as utm_source,
    nullif(lower(btrim(e.utm_medium)), '')   as utm_medium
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
  coalesce(a.page_views, 0)      as page_views,
  coalesce(a.unique_browsers, 0) as unique_browsers,
  round(coalesce(a.page_views, 0)::numeric * 100 / nullif(t.total_pv, 0), 2) as share_pct,
  c.sort_order
from channels c
cross join total t
left join agg a on a.channel = c.channel
order by c.sort_order asc;


-- ----------------------------------------------------------------------------
-- ③ 인기 공략 TOP 20 (경로→guide_slug · 조회수·고유 브라우저 수 · 최근 14일 창 · is_test=true 제외)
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
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
agg as (
  select
    guide_slug,
    count(*)                   as views,
    count(distinct browser_id) as unique_browsers,
    max(created_at)            as last_view_at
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
-- ④ 실측 0건 검색어 TOP 20 (같은 14일 KST 창 · is_test=true 제외)
--    "실측" = results = 0 이 실제로 기록된 검색 이벤트만. results < 0(unknown) 은 제외한다.
--    * 방어 정규화 query_safe:
--        - null · 공백뿐 · PII 패턴(이메일·URL·전화·주민번호·카드·긴 숫자열) → null(마스킹)
--        - 그 외: 공백류 연속 → 1칸, 앞뒤 trim (대소문자·구두점은 바꾸지 않는다)
--    * 제외: is_test=true · query_safe null · results<0(unknown) · 빈 검색어
--    * 대상: 창 안 results=0 이 1건 이상인 query_safe 중 char_length >= 2 (1자는 ④-b 로 분리)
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
-- ④-b 실측 0건 TOP 20 제외·분리 요약 (같은 14일 KST 창)
--    * masked_events_excluded = is_test=false 이고 PII·null·빈 값으로 마스킹된 이벤트 수
--    * unknown_results_events  = is_test=false · query_safe 있음 · results<0 이벤트 수
--    * test_events_excluded    = 창 안 is_test=true 이벤트 수
--    * zero_result_events      = 유효 이벤트 중 results=0 이벤트 수
--    * one_char_terms / one_char_n / one_char_zero_results
--         = 0건이 1건 이상인 1자 검색어(char_length = 1)의 검색어 수·전체 검색 수·0건 수
--           (④ TOP 20 개별 행에서 제외한 몫)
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


-- ----------------------------------------------------------------------------
-- ⑤ 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI (같은 14일 KST 창)
--    * 브라우저 대리 키 = session_id(30분 anchor UUID).
--    * first_seen = 그 브라우저의 비테스트 검색 **전체 이력** 중 가장 이른 KST 날짜
--      (is_test=true 는 무시).
--    * 관찰 기간 = [first_seen+1일 00:00 KST, first_seen+15일 00:00 KST) = +1~+14일
--    * 관찰 완료 ⇔ first_seen <= report_date - 14
--        · first_seen = D-14 → 포함 (관찰 [D-13, D] 가 D+1 00:00 에 끝남)
--        · first_seen = D-13 → 제외 (관찰 [D-12, D+1] 미완료)
--    * 분모 zero_result_events = 창 안 results=0 · is_test=false · 관찰 완료 브라우저 이벤트
--    * 분자 researched_events = 그중 같은 query_norm 재검색(results>=0 · is_test=false ·
--      자기 자신 제외)이 [zero_date+1, zero_date+15) KST 안에 1건 이상 있는 이벤트
--        → 당일(0일) 제외 · +1일~+14일 포함 · +15일 00:00:00 KST 제외
--    * researched_rate_pct = round(분자 ÷ 분모 × 100, 2) · 분모 0 → null
--    * KPI ①(143-A·125-A 와 같은 해석):
--        - first_search_browsers = 창 안 비테스트 검색을 1건 이상 남긴 고유 session_id 수
--          (임계치 200 이상 PASS)
--        - new_first_seen_browsers = 그중 first_seen 이 창 안 날짜(D-13~D)인 신규 브라우저 수
--    * 제외 건수: excluded_incomplete_events(관찰 미완료 브라우저의 0건 이벤트) ·
--      incomplete_browsers · unknown_results_events(관찰 완료 브라우저의 results<0) ·
--      test_events_excluded(창 안 is_test=true)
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
),
searched_browsers as (
  select distinct w.session_id as browser_key
  from win w
)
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
      and bf.first_seen <= b.last_day)                       as new_first_seen_browsers,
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
