# 194-A — Day 1~7 데일리 3분 점검 카드 (유입경로 · 0건 검색 · 시트 보강 효과)

> 194-A · 2026-12-28 KST · Pickle · **내부 운영 문서**
> 기준 `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`
> 짝 산출물: `docs/194a-hub-ctr-audit.md` · `docs/194a-ananta-sheet-ready.tsv` · `tests/194a/` · Draft PR
> **Draft PR 전용** — 이 문서는 읽기 전용 점검 절차만 적는다. 병합·운영 배포·실제 DB/시트 쓰기는 별도 승인 사항이다.

**표기 규칙**
- **[실측]** 저장소 파일(마이그레이션·`sheets.ts`·빌드된 `dist/`)을 직접 읽어 확인한 값.
- **[제안]** 운영 편의를 위해 이 카드가 제안하는 기준·순서. 공식 기준이 아니며 운영자 승인으로 조정한다.
- **[미확인]** 운영 Supabase/Google Sheets의 실제 적용·실측 상태. 이 카드는 접속·실행하지 않는다. 수치를 지어내지 않는다.

---

## 0. 30초 요약 — 하루 3분, 순서대로

| 순서 | 1분에 할 일 | 도구 | 읽는 법 · 다음 행동 |
|---|---|---|---|
| ① | SQL ① 실행 — 최근 7일 KST 유입경로별 PV·UV | Supabase SQL Editor | `google`·`naver` PV가 0이면 유입이 아니라 색인/사이트맵부터 점검 [제안] |
| ② | SQL ② 실행 — 실측 0건 검색어 TOP 10 | Supabase SQL Editor | 상위 1~3개만 시트 보강 대상으로. 0건 검색어가 없으면 통과 |
| ③ | SQL ③ 실행 — 시트 보강 전후 0건 비율 | Supabase SQL Editor | `after`의 `zero_rate_pct`가 `before_7d`보다 낮으면 보강 효과. 데이터가 없으면 `PENDING_DATA` |
| + | (보강할 때) 휴대폰 Sheets에 1행 추가 | Google Sheets 앱 | 저장 후 **최대 5분(300초)** 안에 사이트 반영 |

- **3분 룰**: SQL ①②③은 복사·붙여넣기 그대로 실행한다. 고칠 값은 **SQL ③의 `sheet_cutoff` 한 곳뿐**이다.
- 표가 비거나 `PENDING_DATA`면 숫자를 지어내지 않고 그대로 적는다. Day 1에는 데이터가 0건인 것이 정상이다.
- 이 문서는 내부 운영 문서다. 공개 사이트 UI·메타·문구에 내부 지표를 노출하지 않는다.

---

## 1. 전제 — 실제 스키마와 컬럼 [실측]

근거는 `nextjs-app/supabase/migrations/001_init_production.sql`(이하 001) · `006_analytics_dimensions.sql`(이하 006) · `007_alert_subscriptions.sql`(이하 007)과 `nextjs-app/src/lib/analytics.ts`·`sheets.ts`다.

- **001**이 `public.search_events`(익명 검색 로그)와 `public.page_views`(익명 페이지 조회 로그 · append-only)를 만든다.
- **006**이 `public.page_views.device_class`(mobile·tablet·desktop·unknown)와 `public.search_events.game_slug`(게임 허브 slug, `^[a-z0-9-]+$`, nullable)를 추가한다.
- **003·004·005·007**은 LFG·프로필·알림 설정 테이블이며 `page_views`·`search_events` 컬럼을 바꾸지 않는다. 마이그레이션 번호는 `001 → 003 → 004 → 005 → 006 → 007`이고 002는 결번이다.
- **저장소 마이그레이션은 Draft PR 단계**다 [문서 근거]. 운영 Supabase에 001~007이 적용돼 실제 데이터가 쌓이는지는 이 카드로 확인하지 않는다 [미확인].

| 테이블 | 실제 컬럼 (001 + 006 기준) | 이 카드가 쓰는 컬럼 |
|---|---|---|
| `public.page_views` | `id` · `created_at` · `browser_id` · `path` · `referrer_host` · `utm_source` · `utm_medium` · `utm_campaign` · `lang` · `is_test` · `device_class`(006) | `created_at`, `browser_id`, `referrer_host`, `utm_source`, `utm_medium`, `is_test` |
| `public.search_events` | `id` · `created_at` · `session_id` · `query_norm` · `results` · `lang` · `is_test` · `game_slug`(006) | `id`, `created_at`, `query_norm`, `results`, `is_test`, `game_slug` |

**없는 컬럼을 쓰지 않는다** — `page_views`에는 `device`·`user_agent`·`ip` 컬럼이 없고(006의 `device_class`만 존재), `search_events`에는 `query`·`search_term`·`device` 컬럼이 없다. `is_test = true`는 모든 집계에서 제외하고, `results < 0`(목록 없음/unknown)은 비율·순위에서 제외한다.

**검증 [실측]** — 아래 SQL 3종은 `pglast` 구문 파싱(각각 단일 SELECT)과 001~007 마이그레이션의 실제 컬럼 대조(모든 테이블·CTE 컬럼 참조)를 `tests/194a/` 에서 통과한다.

---

## 2. 복붙용 Supabase SQL 3종

> Supabase SQL Editor에는 `$1` 바인딩이 없다. 아래 SQL은 전부 그대로 실행 가능한 SELECT이며, 창(창 구간)은 **KST = UTC+9 고정 · 반열린 구간 `[start, end)`** 이다. `is_test = true`는 전부 제외한다.

### 2-1. SQL ① — 유입경로별 UV·PV (최근 7일 KST)

**언제**: 매일 09:00 KST 첫 번째. **무엇을**: 어느 채널에서 몇 번(PV) · 몇 명(UV)이 왔는지. 채널은 `analytics_daily_ops.sql` ②와 같은 결정적 판정 순서(`utm → direct → internal → google → naver → dcinside → arca_live → other`)다. 8개 채널을 항상 0행 포함해 내므로 `pv_share_pct` 합이 전체 PV와 맞는다.

```sql
-- ① 유입경로별 UV·PV (최근 7일 KST · is_test=true 제외)
with params as (
  select (now() at time zone 'Asia/Seoul')::date as report_date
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
    ('google', 1), ('naver', 2), ('dcinside', 3),
    ('arca_live', 4), ('direct', 5), ('utm', 6),
    ('internal', 7), ('other', 8)
),
events as (
  select
    pv.browser_id,
    nullif(
      regexp_replace(
        split_part(
          split_part(
            regexp_replace(coalesce(lower(btrim(pv.referrer_host)), ''), '^[a-z][a-z0-9+.-]*://', ''),
            '/', 1
          ),
          ':', 1
        ),
        '^www[.]', ''
      ),
      ''
    ) as ref_host,
    nullif(lower(btrim(pv.utm_source)), '') as utm_source,
    nullif(lower(btrim(pv.utm_medium)), '') as utm_medium
  from public.page_views pv
  cross join bounds b
  where pv.created_at >= b.win_start
    and pv.created_at < b.win_end
    and pv.is_test = false
),
classified as (
  select
    ev.browser_id,
    case
      when ev.utm_source is not null or ev.utm_medium is not null then 'utm'
      when ev.ref_host is null or ev.ref_host in ('-', '(none)', 'none') then 'direct'
      when ev.ref_host = 'internal' or exists (
        select 1 from own_hosts oh
        where ev.ref_host = oh.host or ev.ref_host like '%.' || oh.host
      ) then 'internal'
      when ev.ref_host = 'google' or ev.ref_host like 'google.%' or ev.ref_host like '%google.%' then 'google'
      when ev.ref_host = 'naver' or ev.ref_host like 'naver.%' or ev.ref_host like '%naver.%' then 'naver'
      when ev.ref_host = 'dcinside' or ev.ref_host like 'dcinside.%' or ev.ref_host like '%dcinside.%' then 'dcinside'
      when ev.ref_host = 'arca.live' or ev.ref_host like '%arca.live' then 'arca_live'
      else 'other'
    end as channel
  from events ev
),
agg as (
  select
    c.channel,
    count(*) as page_views,
    count(distinct c.browser_id) as unique_browsers
  from classified c
  group by c.channel
),
total as (
  select count(*) as total_pv from classified
)
select
  ch.channel,
  coalesce(a.page_views, 0) as pv,
  coalesce(a.unique_browsers, 0) as uv,
  round(coalesce(a.page_views, 0)::numeric * 100 / nullif(t.total_pv, 0), 2) as pv_share_pct
from channels ch
left join agg a on a.channel = ch.channel
cross join total t
order by ch.sort_order asc;
```

**읽는 법**
- `pv` = 기간 내 조회 행 수, `uv` = 기간 내 고유 `browser_id` 수.
- `google`·`naver`가 0이면 검색 유입이 없는 것이다. 사이트맵·색인 상태(GSC·네이버 서치어드바이저)를 먼저 본다 [제안].
- `internal`은 사이트 내 이동, `direct`는 직접 유입, `other`는 분류 밖 외부 호스트다. 6개 채널(google·naver·dcinside·arca_live·direct·utm)만 보려면 `where ch.channel not in ('internal', 'other')`를 추가한다.
- 기기별로 나눠 보려면 `select`에 `device_class`를 추가할 수 있다(006에 실제 컬럼 존재). 단 `device_class`는 null일 수 있다.

### 2-2. SQL ② — 실측 0건 검색어 TOP 10 (최근 7일 KST)

**언제**: 매일 09:00 KST 두 번째. **무엇을**: 검색은 있었는데 결과가 0건(`results = 0`)인 검색어 상위 10개. `analytics_daily_ops.sql` ④와 같은 `query_safe` 방어 마스킹·제외 규칙을 쓰되, 상위 20 대신 **TOP 10**만 본다.

```sql
-- ② 실측 0건 검색어 TOP 10 (최근 7일 KST · is_test=true 제외)
with params as (
  select (now() at time zone 'Asia/Seoul')::date as report_date
),
bounds as (
  select
    (p.report_date - 6)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end
  from params p
),
prepared as (
  select
    se.id,
    se.created_at,
    se.results,
    se.is_test,
    se.game_slug,
    case
      when se.query_norm is null then null
      when btrim(se.query_norm) = '' then null
      when se.query_norm ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
        or se.query_norm ~* '(https?://|www\.)'
        or se.query_norm ~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
        or se.query_norm ~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or se.query_norm ~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or se.query_norm ~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
        or se.query_norm ~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
        or se.query_norm ~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
      then null
      else btrim(regexp_replace(se.query_norm, '[[:space:]]+', ' ', 'g'))
    end as query_safe
  from public.search_events se
),
win as (
  select pr.id, pr.created_at, pr.results, pr.query_safe, pr.game_slug
  from prepared pr
  cross join bounds b
  where pr.is_test = false
    and pr.query_safe is not null
    and pr.results >= 0
    and pr.created_at >= b.win_start
    and pr.created_at < b.win_end
),
terms as (
  select
    w.query_safe,
    count(*) as n,
    count(*) filter (where w.results = 0) as zero_results,
    round((count(*) filter (where w.results = 0))::numeric * 100 / nullif(count(*), 0), 2) as zero_rate_pct,
    max(w.created_at) as last_at,
    string_agg(distinct coalesce(w.game_slug, '-'), ',') as hubs
  from win w
  group by w.query_safe
)
select
  row_number() over (order by t.zero_results desc, t.n desc, t.last_at desc, t.query_safe collate "C" asc) as rank,
  t.query_safe as query_norm,
  t.hubs,
  t.n,
  t.zero_results,
  t.zero_rate_pct,
  to_char(t.last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI') as last_kst
from terms t
where t.zero_results >= 1
  and char_length(t.query_safe) >= 2
order by rank asc
limit 10;
```

**읽는 법**
- `n` = 그 검색어의 유효 검색 수(`results >= 0`), `zero_results` = 그중 0건 수, `zero_rate_pct` = `zero_results ÷ n × 100`.
- `hubs` = 검색이 일어난 게임 허브 `game_slug`(006 실제 컬럼). `-`는 허브 밖 검색·미전달이다. 특정 허브만 보려면 `where pr.game_slug = 'lol'`처럼 실제 컬럼으로 거른다.
- 1자 검색어(`char_length < 2`)와 PII 마스킹 값은 개별 행에서 빠진다. 0건 검색어가 없으면 결과 0행이 정상이다.
- 상위 1~3개만 다음 절의 휴대폰 Sheets에 `status=draft`로 추가한다. 공식 출처 확인 전에는 `published`로 바꾸지 않는다.

### 2-3. SQL ③ — 시트 보강 전후 0건 비율 변화

**언제**: 매일 09:00 KST 세 번째. **무엇을**: 시트 보강 시각(`sheet_cutoff`) **직전 7일**과 **보강 시각 이후**(최대 7일, `min(now(), cutoff+7일)`)의 0건 비율을 비교한다. **고칠 값은 `sheet_cutoff` 한 곳뿐**이다 — 아래 예시 `'2026-12-28 18:00:00+09'::timestamptz`를 실제 시트 보강 시각(KST)으로 바꾼다.

```sql
-- ③ 시트 보강 전후 0건 비율 변화 (보강 시각 전 7일 vs 보강 후 경과 · is_test=true 제외)
with params as (
  -- ↓ 실제 시트 보강 시각(KST)으로 바꾸는 유일한 값. +09 타임존을 빠뜨리지 않는다.
  select '2026-12-28 18:00:00+09'::timestamptz as sheet_cutoff
),
bounds as (
  select
    p.sheet_cutoff - interval '7 days' as before_start,
    p.sheet_cutoff as before_end,
    p.sheet_cutoff as after_start,
    least(now(), p.sheet_cutoff + interval '7 days') as after_end
  from params p
),
periods(period, sort_order, win_start, win_end) as (
  select 'before_7d', 1, b.before_start, b.before_end from bounds b
  union all
  select 'after', 2, b.after_start, b.after_end from bounds b
),
valid as (
  select se.id, se.created_at, se.results
  from public.search_events se
  where se.is_test = false
    and se.results >= 0
),
agg as (
  select
    pd.period,
    pd.sort_order,
    pd.win_start,
    pd.win_end,
    count(v.id) as valid_events,
    count(*) filter (where v.results = 0) as zero_result_events
  from periods pd
  left join valid v
    on v.created_at >= pd.win_start
   and v.created_at < pd.win_end
  group by pd.period, pd.sort_order, pd.win_start, pd.win_end
),
rates as (
  select
    a.period,
    a.sort_order,
    a.win_start,
    a.win_end,
    a.valid_events,
    a.zero_result_events,
    round(a.zero_result_events::numeric * 100 / nullif(a.valid_events, 0), 2) as zero_rate_pct
  from agg a
)
select
  r.period,
  to_char(r.win_start at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI') as window_start_kst,
  to_char(r.win_end at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI') as window_end_kst,
  r.valid_events,
  r.zero_result_events,
  r.zero_rate_pct,
  round(
    r.zero_rate_pct - first_value(r.zero_rate_pct) over (order by r.sort_order),
    2
  ) as delta_vs_before_pp,
  case when r.valid_events = 0 then 'PENDING_DATA' else 'OK' end as data_status
from rates r
order by r.sort_order asc;
```

**읽는 법**
- `zero_rate_pct` = 유효 검색 이벤트(`is_test=false` · `results >= 0`) 중 `results = 0` 비율. `delta_vs_before_pp` = `after` − `before_7d`의 퍼센트포인트 차이(음수면 0건 비율이 내려간 것).
- `valid_events = 0`이면 `zero_rate_pct`는 `null`, `data_status`는 `PENDING_DATA`다. **Day 1·보강 직후에는 after 데이터가 0인 것이 정상**이다 — 수치를 0%로 적지 않는다.
- `after` 창은 보강 시각부터 최대 7일까지만 본다(반열린 구간). `before_7d`는 보강 시각 직전 7일이다. 보강을 여러 번 했다면 가장 최근 보강 시각으로 다시 실행한다.
- 보강 전후를 게임별로 쪼개려면 `valid`·`agg`에 `game_slug`를 넣어 `group by`에 추가한다(006 실제 컬럼).

---

## 3. 휴대폰 Google Sheets 5분 루틴 (1페이지)

**왜 5분인가**: `nextjs-app/src/lib/sheets.ts`의 시트 어댑터는 `TTL_SECONDS = 300`(300초) 인메모리 캐시 + `ISR_REVALIDATE_SECONDS = 300`(Next.js `revalidate = 300`)을 쓴다 [실측]. 시트에 저장한 내용은 **최대 5분 뒤 다음 요청/재생성 때** 반영된다. 단, 구조가 깨지면 공개 목록을 비우는 **fail closed** 동작이므로 아래 3-3을 지킨다.

### 3-1. 5단계 (휴대폰)

1. **열기** — Google Sheets 앱에서 운영 시트(비공개 · 서비스 계정에 '보기' 권한)를 열고 아래 탭을 고른다: 실버 팰리스 `missions` · 무한대(ANANTA) `ananta_missions`.
2. **빈 행에 입력** — 마지막 데이터 행 바로 아래에 1행을 추가한다. 열 순서는 탭 헤더 1행을 그대로 따른다.
3. **필수 열 채우기** — `status=draft`로 먼저 저장한다. `slug`는 소문자·숫자·하이픈(`^[a-z0-9]+(?:-[a-z0-9]+)*$`) · 시트 전체(초안 포함)에서 중복 금지. `verified_at`은 `YYYY-MM-DD` 실제 날짜.
4. **검증 후 공개** — 공식 출처를 확인한 뒤 `status`를 `published`로 바꾼다. **공개 노출은 `published` 행만**이고 `draft`는 조용히 제외된다. `ananta_missions`는 `published` 행에 **`official_source_url`이 필수**다.
5. **반영 확인** — 저장 후 **최대 5분(300초)** 기다렸다가 해당 허브/공략 페이지를 새로고침한다. 안 보이면 3-3의 체크리스트(헤더·중복 slug·status·공식 URL)를 본다.

### 3-2. 열 계약 — 공통 10열 vs `missions` 13열 vs `ananta_missions` 18열 [실측]

`sheets.ts`의 `BASE_SHEET_COLUMNS`(공통 10열) · `MISSIONS_EXTRA_COLUMNS`(3열) · `ANANTA_EXTRA_COLUMNS`(8열)이 단일 출처다. `.env.example`의 기본 범위와도 일치한다.

| 구분 | 열 수 | 실제 헤더 순서 | 시트 범위 |
|---|---|---|---|
| **공통 10열** (`BASE_SHEET_COLUMNS`) | 10 | `status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url` | — |
| 실버 팰리스 `missions` | **13** = 공통 10 + 확장 3열 | 공통 10 + `category, tip, likes` (`MISSIONS_EXTRA_COLUMNS`) | `missions!A1:M` |
| ANANTA `ananta_missions` | **18** = 공통 10 + 확장 8 | 공통 10 + `category, region, district, chapter, open_world_elements, official_source_url, tip, likes` (`ANANTA_EXTRA_COLUMNS`) | `ananta_missions!A1:R` |

**10열 공통과 18열 확장 계약의 차이 (반드시 구분)**
- **공통 10열은 두 시트가 함께 쓰는 기본 계약**이다. `status·slug·title·aliases·next_action·location_or_requirement·steps·game_version·verified_at·source_url`.
- **ANANTA는 공통 10열에 확장 8열을 더해 총 18열**이다. 확장 8열(`category·region·district·chapter·open_world_elements·official_source_url·tip·likes`)은 공통 10열에 없는 ANANTA 전용 칸이다. 특히 **`official_source_url`은 ANANTA 확장 열**이며, 공통 10열의 `source_url`과 다른 열이다. `ananta_missions`의 `published` 행은 `official_source_url`이 비면 검증 실패한다.
- `ananta_missions` 필수 열 = 공통 필수 8열(`status·slug·title·next_action·location_or_requirement·steps·game_version·verified_at`) + `category` + `region` = **10개**. `published`는 여기에 `official_source_url`이 추가로 필수다.
- `region`은 `nova-city` 또는 `chongxiao`만, `district`는 `region`의 구역 목록과 맞아야 한다(`nova-city`: `downtown`·`residential`·`financial`·`nightlife` / `chongxiao`: `longqi-village`·`temple-district`).
- `missions`(실버)는 공통 10열 + 3열 = **13열**이지 18열이 아니다. 실버 필수 열 = 공통 필수 8열 + `category` = 9개.
- 빈 `ananta_missions` 헤더 템플릿은 `docs/194a-ananta-sheet-ready.tsv` 1행 그대로 복사한다(18열 · 데이터 0건).

### 3-3. 셀 규칙과 흔한 실수 [실측]

| 열 | 규칙 |
|---|---|
| `aliases` | `|` 구분. 각 값 공백 불가·중복 불가. |
| `steps` | 줄바꿈(`\n`) 구분. **빈 목록 불가**(1개 이상, 빈 항목 불가). 휴대폰에서 두 줄 이상이 어려우면 1줄로 저장 후 PC 웹에서 다듬는다. |
| `open_world_elements` | ANANTA 전용. `|` 구분 · 허용 목록만: `exploration, puzzle, collectible, shop, vehicle, quest, boss, npc, layer:ground, layer:sky, layer:underground` · 중복 불가. |
| `likes` | 0 이상의 정수. 비우면 생략된다. |
| `source_url` | 선택. 넣으면 `http(s)` URL이어야 하고 빈 문자열은 안 된다. |
| `official_source_url` | ANANTA 전용. 공식 호스트만(`www.anantagame.com`·`*.anantagame.com`·`store.steampowered.com`·`prtimes.jp`). `published`면 필수. |
| `status` | `published` 또는 `draft`만. 다른 값은 검증 실패 행으로 제외된다. |

**구조가 깨지면 사이트가 비워진다(fail closed)** — 헤더 이름 중복·빈 헤더·필수 헤더 누락이 있으면 파서가 시트 전체를 차단한다. 헤더 1행은 절대 지우거나 순서를 바꾸지 말고, **열을 A~M(`missions`) / A~R(`ananta_missions`) 밖으로 늘리지 않는다**. 행이 헤더 열 수보다 길어도 그 행은 제외된다.

---

## 4. Day 1~7 기록표 (매일 1줄)

| Day | 날짜(KST) | ① google/naver PV · UV | ② 0건 검색어 1위 | ③ before → after 0건 비율 | 오늘 한 행동 1줄 |
|---|---|---|---|---|---|
| D1 | | | | | |
| D2 | | | | | |
| D3 | | | | | |
| D4 | | | | | |
| D5 | | | | | |
| D6 | | | | | |
| D7 | | | | | |

- `PENDING_DATA`는 그대로 적는다. 실측이 없는 칸은 비워 둔다.
- ③의 `delta_vs_before_pp`가 음수이고 ②의 상위 검색어가 줄었으면 시트 보강이 효과를 낸 것으로 본다 [제안].

---

## 5. 가드레일

1. **읽기 전용** — SQL 3종은 SELECT뿐이며 INSERT·UPDATE·DELETE·DDL이 없다. Supabase에서도 SQL Editor에서 읽기만 한다.
2. **비밀값·PII 0건** — 이 문서에는 키·비밀번호·JWT·개인키·실제 시트 ID·연락처를 적지 않는다. SQL②는 `query_safe` 마스킹을 거치고 집계 값만 낸다.
3. **수치 날조 0건** — 데이터가 0이면 `PENDING_DATA`/0행으로 둔다. `is_test=true`·`results<0`은 비율에서 제외한다.
4. **승인 경계** — 시트 쓰기·DB 변경·배포·병합은 운영자(사용자/메인) 승인 후에만 한다.
5. **공개 UI 노출 0건** — 내부 점검 지표·임계치를 사이트 화면·메타·문구에 쓰지 않는다.
