-- ============================================================================
-- [172-A] NEXA 운영자 주간 원페이지 종합 리포트 — 읽기 전용 SELECT 6종 (weekly executive)
-- ----------------------------------------------------------------------------
-- 상태: **Draft PR 단계(실제 운영 DB 미적용 · 정적 검증만)**
--   * 이 파일은 읽기 전용 SELECT·WITH 뿐이다(INSERT/UPDATE/DELETE/DDL 없음).
--   * 원천 테이블 — 저장소 스키마 파일의 컬럼명 그대로만 읽는다.
--       - public.page_views        (nextjs-app/supabase/migrations/001_init_production.sql)
--           (id, created_at, browser_id, path, referrer_host, utm_source, utm_medium, utm_campaign, lang, is_test)
--       - public.search_events     (nextjs-app/supabase/migrations/001_init_production.sql)
--           (id, created_at, session_id, query_norm, results, lang, is_test)
--       - public.game_tip_features (supabase/migrations/143a_ugc_tips.sql)
--           (game_slug, feature_enabled, kpi_decision, updated_at)
--       - public.game_tips         (supabase/migrations/143a_ugc_tips.sql)
--           (id, game_slug, body, status, author_hash, helpful_count, created_at, updated_at)
--       - public.lfg_posts         (nextjs-app/supabase/migrations/003_lfg_and_profiles.sql)
--           (id, game_slug, server_region, purpose_tag, mic_required, slots_total, slots_filled,
--            contact_handle, expires_at, status, report_count, created_at)
--     적용 순서(먼저 있어야 이 리포트가 돈다): 001 → 143a_ugc_tips → 003 → 004 → 005.
--   * **스키마에 없는 컬럼은 지어내지 않고 NULL + 주석으로 표기한다**
--       (1) 모바일 비중 — public.page_views 에 기기 구분(device / user_agent) 컬럼이 없다
--           (001 PII 화이트리스트 원칙). → ① 의 mobile_pv · mobile_share_pct 는 NULL.
--       (2) 게임별 검색 KPI — public.search_events 에 게임 귀속 컬럼(game_slug)이 없다
--           (149-A 001 스키마 · 143-A 결정 대기). → ⑤-b 의 게임별 first_search_browsers ·
--           research_rate_14d_pct 는 NULL 이고 computed_kpi_decision 은 'PENDING_DATA'(미측정)다.
--           게임 단위로 확실히 귀속되는 허브 페이지 조회(hub_pv · hub_uv)만 보조 지표로 싣는다.
--           사이트 전체 KPI 달성률은 ⑤-a 에서 실값으로 계산한다.
--   * 개인정보: 집계값만 낸다. 검색어는 151-A analytics_daily_ops.sql 과 같은 PII 패턴
--     마스킹(query_safe)을 한 번 더 거친 뒤 집계한다. 이메일·전화·실명·IP·User-Agent 컬럼은 원천에 없다.
--
-- 파라미터: $1 = 기준일 D (date, KST 달력일). 예: date '2026-12-27'
--   (Supabase SQL Editor 처럼 $1 바인딩이 없는 곳에서 직접 돌릴 때는 $1::date 를
--    date '2026-12-27' 같은 리터럴로 바꾼다.)
--
-- 창(반열린 구간 · KST = UTC+9 고정, DST 없음):
--   * 주간 창 W7  = [D-6 00:00:00 KST, D+1 00:00:00 KST)  — 7개 KST 달력일  → ① ~ ④ · ⑤-b 활동량
--   * KPI 창 W14  = [D-13 00:00:00 KST, D+1 00:00:00 KST) — 14개 KST 달력일 → ⑤-a (116-A·125-A·143-A·151-A 와 동일)
--   * 시작 정각 포함, 끝 정각 미포함. KST 00:00 = 전날 15:00Z.
--
-- 공통 제외 규칙(151-A analytics_daily_ops.sql 과 같다):
--   * is_test = true — 모든 리포트 집계에서 제외(건수만 별도 표기).
--   * results < 0 (unknown) — 검색 비율·TOP20 계산에서 제외.
--   * 1자 검색어(char_length = 1) — ④ 개별 행에서 제외(④ 는 char_length >= 2 만).
--
-- 리포트 목록 — 원페이지 결과 세트 6개
--   ① 주간 UV/PV · 모바일 비중(NULL — 기기 컬럼 없음)                  — 원천: public.page_views
--   ② 유입경로 TOP 6 (google · naver · dcinside · arca_live · direct · utm) — 원천: public.page_views
--   ③ 인기 공략 TOP 20 (경로 → guide_slug)                            — 원천: public.page_views
--   ④ 실측 0건 검색어 TOP 20                                          — 원천: public.search_events
--   ⑤-a 사이트 전체 1차 KPI 달성률(%) — 첫 검색 브라우저 200 · 14일 KST 재검색률 15.0%
--   ⑤-b 게임별 1차 KPI(NULL — 게임 귀속 컬럼 없음) · 2단계(UGC/LFG) 오픈 판정
-- ============================================================================


-- ----------------------------------------------------------------------------
-- ① 주간 UV/PV · 모바일 비중 (주간 창 W7 7개 KST 달력일 · is_test=true 제외)
--    * pv = 주간 창 page_views 행 수 · uv = 주간 창 고유 browser_id 수
--    * avg_daily_pv = pv ÷ 7 · pv_per_uv = pv ÷ uv (uv 0 → null)
--    * mobile_pv · mobile_share_pct = **NULL**:
--        public.page_views 에 device · user_agent · viewport 컬럼이 없다(001 PII 화이트리스트).
--        측정 불가이므로 수치를 지어내지 않고 NULL 로 둔다. 기기 컬럼이 추가되면 이 두 칸만 바꾼다.
--    * test_pv_excluded = 주간 창의 is_test=true 행 수(집계 제외).
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::date                                 as first_day,
    p.report_date                                             as last_day,
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul'  as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul'  as win_end
  from params p
),
win_pv as (
  select
    count(*)                   as pv,
    count(distinct e.browser_id) as uv
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
),
test_pv as (
  select count(*) as test_pv_excluded
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = true
)
select
  b.first_day                                            as week_start_kst,
  b.last_day                                             as week_end_kst,
  7                                                      as days,
  w.pv                                                   as pv,
  w.uv                                                   as uv,
  round(w.pv::numeric / 7, 2)                            as avg_daily_pv,
  round(w.pv::numeric / nullif(w.uv, 0), 2)              as pv_per_uv,
  null::bigint                                           as mobile_pv,        -- 컬럼 없음(device/user_agent) → NULL
  null::numeric                                          as mobile_share_pct, -- 컬럼 없음 → NULL (측정 불가)
  t.test_pv_excluded                                     as test_pv_excluded
from bounds b
cross join win_pv w
cross join test_pv t;


-- ----------------------------------------------------------------------------
-- ② 유입경로 TOP 6 (google · naver · dcinside · arca_live · direct · utm) — 주간 창 W7
--    * 151-A analytics_daily_ops.sql ② 와 같은 판정 순서(결정적):
--        1) utm_source 또는 utm_medium 이 있으면            → channel='utm'
--        2) referrer_host 가 null/빈 값/'-'/'(none)'/'none' → channel='direct'
--        3) referrer_host 가 운영 도메인(또는 internal)      → internal (6채널 밖 · 여기서는 제외)
--        4) Google 계열 호스트 (google.*, *.google.*)        → channel='google'
--        5) Naver 계열 호스트 (naver.*, *.naver.*)           → channel='naver'
--        6) DC Inside 계열 (dcinside.*, *.dcinside.*)        → channel='dcinside'
--        7) Arca Live (arca.live, *.arca.live)               → channel='arca_live'
--        8) 그 외 외부 호스트                                → other (6채널 밖 · 여기서는 제외)
--      * referrer_host 방어 정규화: 소문자 · 앞뒤 공백 제거 · 스킴 제거 · '/' 뒤(경로)와
--        ':' 뒤(포트) 제거 · 선행 'www.' 제거 (001 CHECK 를 이미 통과한 값이면 그대로다).
--    * 출력: rank(1..6 · page_views DESC, 동률이면 고정 채널 순서) · channel · page_views ·
--      unique_browsers · share_pct(6채널 합이 아니라 **전체 PV** 대비 % — internal·other 포함 분모).
--    * 6채널을 항상 0행 포함해 고정 목록으로 낸다(이벤트가 없으면 page_views 0).
--    * 운영 도메인이 바뀌면 own_hosts 목록만 갱신한다.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end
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
    ('utm',        6)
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
),
top6 as (
  select
    c.channel,
    c.sort_order,
    coalesce(a.page_views, 0)      as page_views,
    coalesce(a.unique_browsers, 0) as unique_browsers
  from channels c
  left join agg a on a.channel = c.channel
)
select
  row_number() over (order by t.page_views desc, t.sort_order asc) as rank,
  t.channel,
  t.page_views,
  t.unique_browsers,
  round(t.page_views::numeric * 100 / nullif(tot.total_pv, 0), 2) as share_pct
from top6 t
cross join total tot
order by rank asc;


-- ----------------------------------------------------------------------------
-- ③ 인기 공략 TOP 20 (경로 → guide_slug · 주간 창 W7 · is_test=true 제외)
--    * 공략 경로: /{lang}/guides/<slug>/ (lang ∈ ko·en·zh-hant, 슬러그 [a-z0-9-], 끝 슬래시 선택)
--      - 151-A analytics_daily_ops.sql ③ 과 같은 정규식. path 에서 '#' 뒤·'?' 뒤를 잘라낸 경로로 판정한다
--        (001 CHECK 상 path 에 ?·# 은 이미 없다 — 방어 정규화).
--      - 대문자 lang(/KO/…)·공략 목록(/ko/guides/)·다른 경로는 제외(guide_slug null).
--    * 3개 언어의 같은 slug 는 하나로 합산(group by guide_slug).
--    * views = 조회수(count(*)) · unique_browsers = 고유 browser_id 수(count distinct)
--    * 동률 정렬(결정적): views DESC, unique_browsers DESC, guide_slug C 코드포인트 ASC.
--    * rank = row_number() (1..20) · rank <= 20 만 반환.
--    * last_view_kst = 그 slug 의 마지막 조회 시각(KST 'YYYY-MM-DD HH24:MI:SS').
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end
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
-- ④ 실측 0건 검색어 TOP 20 (주간 창 W7 · is_test=true 제외)
--    "실측" = results = 0 이 실제로 기록된 검색 이벤트만. results < 0(unknown) 은 제외한다.
--    * 방어 정규화 query_safe (151-A analytics_daily_ops.sql ④ 와 같은 패턴):
--        - null · 공백뿐 · PII 패턴(이메일·URL·전화·주민번호·카드·긴 숫자열) → null(마스킹)
--        - 그 외: 공백류 연속 → 1칸, 앞뒤 trim (대소문자·구두점은 바꾸지 않는다)
--    * 제외: is_test=true · query_safe null · results<0(unknown) · 빈 검색어 · 1자 검색어(개별 행)
--    * 정렬(결정적): zero_results DESC, n DESC, last_at DESC, query_norm C 코드포인트 ASC
--    * 열: rank · query_norm · n · zero_results · zero_rate_pct · last_kst
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end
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
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
),
win as (
  select p.id, p.created_at, p.results, p.query_norm
  from prepared p
  where p.is_test = false
    and p.query_norm is not null
    and p.results >= 0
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
)
select
  row_number() over (
    order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
  ) as rank,
  query_norm,
  n,
  zero_results,
  zero_rate_pct,
  to_char(last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS') as last_kst
from terms
where zero_results >= 1
  and char_length(query_norm) >= 2
order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
limit 20;


-- ----------------------------------------------------------------------------
-- ⑤-a 사이트 전체 1차 KPI 달성률(%) — KPI 창 W14 (14개 KST 달력일 · is_test=true 제외)
--    * 116-A · 125-A · 143-A scripts/evaluate_kpi_gate.py · 151-A analytics_daily_ops.sql ⑤ 와
--      같은 창·코호트·임계치. 사이트 전체(게임 구분 없음) 값이다 — 게임별 값은 ⑤-b 참고.
--    * 브라우저 대리 키 = session_id(30분 anchor UUID).
--    * first_search_browsers = W14 안 비테스트 검색을 1건 이상 남긴 고유 session_id 수
--        임계치 200 이상 → PASS · 미만 → FAIL · 창 안 검색 이벤트 자체가 0건이면 PENDING_DATA(미측정)
--        달성률 first_search_attainment_pct = first_search_browsers ÷ 200 × 100 (소수 1자리)
--    * 14일 KST 재검색률 researched_rate_pct:
--        first_seen = 그 브라우저의 비테스트 검색 전체 이력 중 가장 이른 KST 날짜.
--        관찰 기간 = [first_seen+1일 00:00 KST, first_seen+15일 00:00 KST) = +1~+14일
--        관찰 완료 ⇔ first_seen <= report_date - 14
--        분모 zero_result_events = W14 안 results=0 · is_test=false · 관찰 완료 브라우저 이벤트
--        분자 researched_events  = 그중 같은 query_norm 재검색(results>=0 · is_test=false ·
--          자기 자신 제외)이 [zero_date+1일, zero_date+15일) KST 안에 1건 이상 있는 이벤트
--        researched_rate_pct = round(분자 ÷ 분모 × 100, 2) · 분모 0 → null
--        임계치 15.0% 이상 → PASS · 미만 → FAIL · null → PENDING_DATA(미측정)
--        달성률 research_rate_attainment_pct = researched_rate_pct ÷ 15.0 × 100 (소수 1자리)
--    * overall_kpi_decision: FAIL 이 하나라도 있으면 FAIL · PENDING_DATA 가 하나라도 있으면
--      PENDING_DATA · 둘 다 PASS → PASS (143-A evaluate() 와 같은 규칙).
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 13)::date                                  as first_day,
    p.report_date                                               as last_day,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul'   as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul'    as win_end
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
    z.id, z.session_id, z.query_norm,
    (z.created_at at time zone 'Asia/Seoul')::date as zero_date
  from win z
  where z.results = 0
),
zero_events as (
  select z.id, z.query_norm, z.zero_date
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
searched as (
  select
    count(distinct w.session_id) as first_search_browsers,
    count(*)                     as search_events_in_window
  from win w
),
rate as (
  select
    (select count(*) from zero_events)                         as zero_result_events,
    count(*) filter (where is_researched)                      as researched_events,
    round(
      (count(*) filter (where is_researched))::numeric * 100
      / nullif(count(*), 0), 2
    )                                                          as researched_rate_pct
  from researched
),
measured as (
  select
    s.first_search_browsers,
    s.search_events_in_window,
    r.zero_result_events,
    r.researched_events,
    r.researched_rate_pct
  from searched s
  cross join rate r
)
select
  m.first_search_browsers,
  200                                                                        as first_search_target,
  case when m.search_events_in_window = 0 then null
       else round(m.first_search_browsers::numeric * 100 / 200, 1) end      as first_search_attainment_pct,
  case when m.search_events_in_window = 0 then 'PENDING_DATA'
       when m.first_search_browsers >= 200 then 'PASS'
       else 'FAIL' end                                                       as first_search_decision,
  m.researched_rate_pct                                                      as research_rate_14d_pct,
  15.0                                                                       as research_rate_target_pct,
  round(m.researched_rate_pct * 100 / 15.0, 1)                              as research_rate_attainment_pct,
  case when m.researched_rate_pct is null then 'PENDING_DATA'
       when m.researched_rate_pct >= 15.0 then 'PASS'
       else 'FAIL' end                                                       as research_rate_decision,
  case
    when (m.search_events_in_window > 0 and m.first_search_browsers < 200)
      or (m.researched_rate_pct is not null and m.researched_rate_pct < 15.0) then 'FAIL'
    when m.search_events_in_window = 0 or m.researched_rate_pct is null then 'PENDING_DATA'
    else 'PASS'
  end                                                                        as overall_kpi_decision,
  m.zero_result_events,
  m.researched_events
from measured m;


-- ----------------------------------------------------------------------------
-- ⑤-b 게임별 1차 KPI(NULL — 게임 귀속 컬럼 없음) · 2단계(UGC/LFG) 오픈 판정
--    * games: data/apps.json 게임 10종 + data/registry.json 4종 = NEXA 게임 14종
--      (도구 codes·calendar·my·feed 제외). 게임이 추가·삭제되면 이 VALUES 만 갱신한다.
--    * 게임별 1차 KPI 값 — **NULL**:
--        public.search_events 에 game_slug 컬럼이 없다(001 스키마). 검색 지표는 사이트 전체
--        단위(⑤-a)로만 측정된다. 게임별 수치를 지어내지 않고 NULL 로 두며, 143-A 규칙상
--        미측정(NULL)의 판정은 'PENDING_DATA' 다.
--        → first_search_browsers · first_search_attainment_pct · research_rate_14d_pct ·
--          research_rate_attainment_pct = NULL · computed_kpi_decision = 'PENDING_DATA'.
--        열이 생기면(search_events.game_slug 등) 이 4개 값만 채우면 된다.
--    * recorded_kpi_decision = public.game_tip_features.kpi_decision (운영자가 143-A
--      evaluate_kpi_gate.py 로 게임 입력을 붙여 기록한 판정값 · 행이 없으면 'PENDING_DATA').
--    * 2단계 오픈 판정(150-A feature-flags.ts 격리 계약과 같은 식 · fail closed):
--        enabled(game, feature) = feature 가 게임을 지원(tips·lfg 는 전 게임)
--                                 AND 게임이 플래그 목록에 있음(game_tip_features.feature_enabled)
--                                 AND 게임 KPI 2개 모두 PASS(game_tip_features.kpi_decision = 'PASS')
--        stage2_decision:
--          HOLD_NO_FLAG_ROW   game_tip_features 행 자체가 없다(플래그 미등록 → 닫힘)
--          HOLD_KPI_FAIL      recorded_kpi_decision = 'FAIL'
--          HOLD_PENDING_DATA  recorded_kpi_decision = 'PENDING_DATA'(미측정)
--          OPEN               feature_enabled = true AND recorded_kpi_decision = 'PASS'
--          READY_NOT_ENABLED  KPI PASS 인데 feature_enabled = false(운영자가 아직 안 켰다)
--        ugc_open · lfg_open = (feature_enabled AND recorded_kpi_decision = 'PASS') — 같은 게이트다.
--        (overlay 는 tft·lol·silver-palace 3게임만 지원 · 이 리포트 범위 밖)
--    * lfg_post_allowed = lfg_posts_game_slug_allowed CHECK 가 허용하는 게임 10종 여부
--      (003 스키마상 4개 registry 게임은 LFG 글을 쓸 수 없다).
--    * 활동량(주간 창 W7 · is_test=true 제외): hub_pv · hub_uv = /{lang}/{slug}(/…) 허브 페이지 조회
--      (게임 단위로 확실히 귀속되는 유일한 원천) · tips_published_total · tips_pending_total =
--      game_tips 전체 상태별 건수 · lfg_posts_week = W7 에 만든 글 · lfg_active_posts =
--      now() 기준 status in (open, full) 이고 expires_at > now() 인 글.
-- ----------------------------------------------------------------------------
with params as (
  select $1::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end
  from params p
),
games(game_slug, sort_order) as (
  values
    ('lol', 1),
    ('pokemon', 2),
    ('tft', 3),
    ('silver-palace', 4),
    ('arc-raiders', 5),
    ('wuwa', 6),
    ('genshin', 7),
    ('starrail', 8),
    ('maplestory', 9),
    ('sts2', 10),
    ('ananta', 11),
    ('palworld-mobile', 12),
    ('dednet', 13),
    ('gta-6', 14)
),
hub_views as (
  select
    substring(
      lower(e.path) from '^/(?:ko|en|zh-hant)/([a-z0-9]+(?:-[a-z0-9]+)*)(?:/|$)'
    ) as game_slug,
    count(*)                   as hub_pv,
    count(distinct e.browser_id) as hub_uv
  from public.page_views e
  cross join bounds b
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
  group by 1
),
tips as (
  select
    t.game_slug,
    count(*) filter (where t.status = 'published') as tips_published_total,
    count(*) filter (where t.status = 'pending')   as tips_pending_total
  from public.game_tips t
  group by t.game_slug
),
lfg as (
  select
    l.game_slug,
    count(*) filter (
      where l.created_at >= b.win_start and l.created_at < b.win_end
    ) as lfg_posts_week,
    count(*) filter (
      where l.status in ('open', 'full') and l.expires_at > now()
    ) as lfg_active_posts
  from public.lfg_posts l
  cross join bounds b
  group by l.game_slug
),
flags as (
  select f.game_slug, f.feature_enabled, f.kpi_decision
  from public.game_tip_features f
)
select
  g.game_slug,
  coalesce(f.kpi_decision, 'PENDING_DATA')                  as recorded_kpi_decision,
  null::bigint                                              as first_search_browsers,         -- game_slug 컬럼 없음 → NULL
  null::numeric                                             as first_search_attainment_pct,   -- 컬럼 없음 → NULL
  null::numeric                                             as research_rate_14d_pct,         -- 게임 귀속 불가 → NULL
  null::numeric                                             as research_rate_attainment_pct,  -- 게임 귀속 불가 → NULL
  'PENDING_DATA'::text                                      as computed_kpi_decision,         -- NULL(미측정) → PENDING_DATA
  coalesce(h.hub_pv, 0)                                     as hub_pv,
  coalesce(h.hub_uv, 0)                                     as hub_uv,
  coalesce(tp.tips_published_total, 0)                      as tips_published_total,
  coalesce(tp.tips_pending_total, 0)                        as tips_pending_total,
  coalesce(lf.lfg_posts_week, 0)                            as lfg_posts_week,
  coalesce(lf.lfg_active_posts, 0)                          as lfg_active_posts,
  (g.game_slug in ('lol', 'pokemon', 'tft', 'silver-palace', 'arc-raiders',
                   'wuwa', 'genshin', 'starrail', 'maplestory', 'sts2')) as lfg_post_allowed,
  coalesce(f.feature_enabled, false)                        as stage2_flag_enabled,
  (coalesce(f.feature_enabled, false)
     and coalesce(f.kpi_decision, 'PENDING_DATA') = 'PASS')  as ugc_open,
  (coalesce(f.feature_enabled, false)
     and coalesce(f.kpi_decision, 'PENDING_DATA') = 'PASS')  as lfg_open,
  case
    when f.game_slug is null then 'HOLD_NO_FLAG_ROW'
    when coalesce(f.kpi_decision, 'PENDING_DATA') = 'FAIL' then 'HOLD_KPI_FAIL'
    when coalesce(f.kpi_decision, 'PENDING_DATA') <> 'PASS' then 'HOLD_PENDING_DATA'
    when f.feature_enabled then 'OPEN'
    else 'READY_NOT_ENABLED'
  end                                                        as stage2_decision
from games g
left join flags f on f.game_slug = g.game_slug
left join hub_views h on h.game_slug = g.game_slug
left join tips tp on tp.game_slug = g.game_slug
left join lfg lf on lf.game_slug = g.game_slug
order by g.sort_order asc;
