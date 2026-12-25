-- ============================================================================
-- [제안 초안 · 116-A] NEXA 검색 분석 — 14일 KST 재검색률 · 결과 0건 검색어 TOP 20
-- ----------------------------------------------------------------------------
-- 상태: **제안 초안(미적용 · 실제 Postgres 실행 미검증)**
--   * 이 파일은 읽기 전용 SELECT·WITH 뿐이다(INSERT/UPDATE/DELETE 없음).
--   * 저장소의 정적 사이트는 Supabase/PostgreSQL 에 연결되어 있지 않다.
--   * 로컬 검증은 정적 SQL 검사 + SQLite 시뮬레이터(+ Python 레퍼런스)로 했다.
--     → tests/116a/test_116a_supabase_and_pii.py · docs/116a-supabase-search-events-and-pii.md
--
-- 파라미터: $1 = 기준일 D (date, KST 달력일). 예: date '2026-12-25'
--   (Supabase SQL Editor 처럼 $1 바인딩이 없는 곳에서 직접 돌릴 때는 $1::date 를
--    date '2026-12-25' 같은 리터럴로 바꾼다.)
--
-- 14일 KST 창(반열린 구간):
--   [D-13 00:00:00 KST, D+1 00:00:00 KST)  = 14개 KST 달력일
--   = UTC [D-14 15:00:00Z, D 15:00:00Z)      (KST = UTC+9, DST 없음)
--   * 시작 정각 포함, 끝 정각 미포함.
--
-- 재검색 경계(0건 검색이 있던 KST 날짜 d0 기준):
--   +1일 00:00:00 KST <= 재검색 시각 < +15일 00:00:00 KST
--   → 날짜 오프셋 +1일 ~ +14일 포함 (+14일 23:59:59 KST 포함)
--     / 당일(0일) 제외 / +15일 00:00:00 KST 제외
--   * 창은 분모(0건 검색 이벤트)의 범위다. 재검색 이벤트는 창 밖(미래)이어도
--     위 오프셋 범위 안이면 인정한다.
--   * 재검색 이벤트 조건: 같은 query_norm · is_test=false · results >= 0 · 자기 자신 제외.
--
-- 제외 규칙:
--   * is_test = true — 창·재검색·TOP20 어디에서도 제외(별도 건수만).
--   * results < 0 (unknown) — 비율·TOP20 계산에서 제외, unknown_results_events 로 별도 표기.
--   * 1자 검색어 — 재검색률 분모에는 포함(112-A 기준), TOP 20 개별 행에서는 빼고
--     '기타(1자)' 1행으로 분리(③).
--
-- 표기: 비율은 소수 둘째 자리 반올림(round(numeric, 2)), 분모 0 → null(N/A).
-- ============================================================================


-- ----------------------------------------------------------------------------
-- ① 14일 KST 재검색률 (0건 검색 이벤트 기준)
--    분모 = 창 안 results = 0 이벤트 (is_test=false)
--    분자 = 그 0건 이벤트의 KST 날짜 d0 에 대해 +1~+14일 안에
--           같은 query_norm · results >= 0 · is_test=false 재검색이 1건 이상 있는 이벤트
--    비율 = 분자 ÷ 분모 × 100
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
win as (
  select e.id, e.created_at, e.session_id, e.query_norm, e.results
  from public.search_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
zero_events as (
  select
    z.id,
    z.query_norm,
    z.created_at,
    (z.created_at at time zone 'Asia/Seoul')::date as zero_date   -- KST 달력일 d0
  from win z
  where z.results = 0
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
        -- 재검색 경계: +1일 00:00:00 KST 이상 ~ +15일 00:00:00 KST 미만
        and r.created_at >= ((z.zero_date + 1)::timestamp  at time zone 'Asia/Seoul')
        and r.created_at <  ((z.zero_date + 15)::timestamp at time zone 'Asia/Seoul')
    ) as is_researched
  from zero_events z
)
select
  (select count(*) from zero_events)                   as zero_result_events,
  count(*) filter (where is_researched)                as researched_events,
  round(
    (count(*) filter (where is_researched))::numeric * 100
    / nullif(count(*), 0), 2
  )                                                    as researched_rate_pct,
  (select count(*) from win where results < 0)        as unknown_results_events,
  (select count(*)
     from public.search_events e
     cross join bounds b
    where e.created_at >= b.win_start
      and e.created_at <  b.win_end
      and e.is_test = true)                            as test_events_excluded
from researched;


-- ----------------------------------------------------------------------------
-- ② 결과 0건 검색어 TOP 20 (같은 14일 KST 창)
--    대상: 창 안 is_test=false · results >= 0 이벤트에서 results = 0 이 1건 이상인 query_norm
--          단, 1자 검색어(char_length = 1)는 제외하고 ③에서 분리 집계.
--    정렬: zero_results DESC, n DESC, last_at DESC, query_norm(C 코드포인트) ASC
--    열  : rank · query_norm · n · zero_results · zero_rate_pct · last_kst · zero_then_researched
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
win as (
  select e.id, e.created_at, e.query_norm, e.results
  from public.search_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
    and e.results >= 0              -- results < 0 (unknown) 제외
),
terms as (
  select
    query_norm,
    count(*)                                                as n,
    count(*) filter (where results = 0)                     as zero_results,
    round((count(*) filter (where results = 0))::numeric * 100
          / nullif(count(*), 0), 2)                         as zero_rate_pct,
    max(created_at)                                         as last_at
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
          from public.search_events r
          where r.query_norm = z.query_norm
            and r.is_test = false
            and r.results >= 0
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
-- ③ 기타(1자) — TOP 20 개별 행에서 뺀 1자 검색어 합계 (창·제외 조건 동일)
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
win as (
  select e.query_norm, e.results
  from public.search_events e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
    and e.results >= 0
),
terms as (
  select
    query_norm,
    count(*)                             as n,
    count(*) filter (where results = 0)  as zero_results
  from win
  group by query_norm
)
select
  count(*)                        as one_char_terms,
  coalesce(sum(n), 0)             as one_char_n,
  coalesce(sum(zero_results), 0)  as one_char_zero_results
from terms
where zero_results >= 1
  and char_length(query_norm) = 1;


-- ----------------------------------------------------------------------------
-- ④ 관찰 완료 브라우저 코호트 기준 14일 KST 재검색률 — 관찰 미완료 브라우저 분모 제외
--    * ①의 0건 검색 이벤트 기준 비율은 그대로 두고, 같은 14일 창에서 '브라우저 코호트' 기준
--      분모(관찰 완료 브라우저만)를 쓰는 실험 지표를 따로 둔다.
--    * 브라우저의 first_seen = 그 브라우저의 비테스트 검색이 있던 가장 이른 KST 날짜(전체 이력).
--      현 search_events 에는 30분 anchor 세션 UUID(session_id)만 있으므로 이 초안은 session_id 를
--      브라우저 대리 키로 둔다 — 실서비스에서는 브라우저 단위 익명 ID로 바꾼다(스키마 변경은 122차).
--    * 관찰 기간 = [first_seen + 1일 00:00 KST, first_seen + 15일 00:00 KST)
--                 = first_seen+1일 ~ first_seen+14일 (14개 KST 달력일)
--    * 관찰 완료(cohort complete) = 관찰 기간이 보고 경계(D+1일 00:00 KST)까지 끝남:
--        first_seen + 15 <= report_date + 1   <=>   first_seen <= report_date - 14
--      - first_seen = D-14 : 관찰 [D-13, D]    → 끝남 → 분모 포함
--      - first_seen = D-13 : 관찰 [D-12, D+1]  → 미완료 → 분모 제외
--      - first_seen = D    : 관찰 [D+1, D+14]  → 미완료 → 분모 제외
--    * 분모 = 창 [D-13 00:00, D+1 00:00) KST 안 results=0 · is_test=false · 관찰 완료 브라우저 이벤트
--    * 분자 = 그중 [zero_date+1, zero_date+15) KST 안 같은 query_norm 재검색
--             (results>=0 · is_test=false · 자기 자신 제외) — ①과 같은 경계
--    * 제외: is_test=true · results<0(unknown) · 관찰 미완료 브라우저의 0건 이벤트(별도 건수로 표기)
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
  select z.id, z.created_at, z.session_id, z.query_norm,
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
  (select count(*) from zero_events)                          as zero_result_events,
  count(*) filter (where is_researched)                       as researched_events,
  round(
    (count(*) filter (where is_researched))::numeric * 100
    / nullif(count(*), 0), 2
  )                                                           as researched_rate_pct,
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
      and e.is_test = true)                                   as test_events_excluded
from researched;
-- ============================================================================
