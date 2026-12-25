# 122-A — Supabase RLS 정책 검증 · analytics 5종 리포트 경계 케이스 테스트

> 122-A · 2026-12-26 KST · Pickle
> 기준 `source` `95b1014f30880dfbe59691e417007196c70eb476` (PR #211 통합 배포본) → 작업 브랜치 `feat/122a-supabase-rls-and-analytics-reports`
> 산출물: `supabase/analytics_reports_5.sql`(신규) · `supabase/schema.sql`(122-A 가산: `page_events` + sequence revoke) · `tests/122a/test_122a_rls_and_5_reports.py`(신규) · `docs/122a-supabase-rls-and-5-reports.md`(이 문서) · `tests/113a/test_113a_migration_map.py`(`*.sql` 파일 수 스냅샷 1줄)
> **제안 초안입니다. 실제 Supabase 프로젝트에 적용하지 않았고, 실제 Postgres 서버에서 실행하지 못했습니다(서버 바이너리 부재 — §8). 병합·배포하지 않습니다.**

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| RLS 정책 검증 | `search_events` · `page_events` 2테이블 — `anon` · `authenticated` 는 **select/insert/update/delete 4작업 전면 차단**, `service_role` 만 **INSERT 허용**(`page_events` 는 append-only: select·insert 만) |
| 5종 리포트 | `supabase/analytics_reports_5.sql` 신규 — ① 일별 UV/PV · ② 유입 경로 · ③ 인기 공략 TOP 20 · ④ 14일 KST 재검색률(관찰 완료 브라우저 코호트) · ⑤ 결과 0건 검색어 TOP 20(+⑤-b 제외·분리 요약). 읽기 전용 SELECT 6개 |
| 회귀 테스트 | `tests/122a/test_122a_rls_and_5_reports.py` **66 tests** — pglast 미설치 환경 64 passed · 2 skipped, pglast 설치 시 66 passed |
| PR #217(`analytics.sql`) 충돌 | **0** — `supabase/analytics.sql` 무수정(sha256 `ea9f36d4…` 기준과 동일), 새 파일 `supabase/analytics_reports_5.sql` 로 독립 |
| 열린 PR #212~#220 충돌 | **0** — 파일 교집합 0, `git merge-tree --write-tree` 전부 무충돌(§7) |
| 실제 Postgres 실행 | **미검증(한계)** — `postgres`·`initdb`·`pg_ctl` 서버 바이너리 없음(psql 18.7 클라이언트만, 연결 서버 없음) → 정적 SQL 파싱 + pglast(PostgreSQL 파서) 구문 검사 + SQLite 시뮬레이터 + Python 레퍼런스 교차 검증으로 대체 |
| 로컬 검증 | `build.py --clean` ✅ · `check_build.py` 오류 0·경고 0 ✅ · `run_js_tests.py` ✅ · `pytest tests/122a` ✅ · `pytest tests/116a tests/113a` ✅ |

---

## 2. 배경과 범위

- 지시(122차 로드맵 · 122-A): "`supabase/schema.sql` RLS 정책(공개 조회/쓰기 차단, `service_role` 전용 INSERT) 검증, `analytics.sql` 5종 리포트(일별 UV/PV, 유입 경로, 인기 공략 TOP 20, 14일 재검색률, 0건 TOP 20) 경계 케이스 테스트 확장."
- 기준 `source` 에 있던 `supabase/schema.sql` · `supabase/analytics.sql` 은 **116-A 제안 초안**(실제 Postgres 미연결)이고 `search_events`(검색 이벤트 7열)만 다룬다.
- ①②③(일별 UV/PV · 유입 경로 · 인기 공략)은 **페이지 조회**가 원천인데 `search_events` 에는 경로·유입 호스트·UTM·브라우저 키가 없다 → 122-A 에서 **`public.page_events` 를 최소 가산**했다(§3). ④⑤는 기존 `search_events` 를 그대로 쓴다.
- PR #217(120-A)이 `supabase/analytics.sql` 에 ④ 절(관찰 완료 브라우저 코호트)을 가산 중이므로, `analytics.sql` 은 **건드리지 않고** 5종 리포트를 `supabase/analytics_reports_5.sql` 로 독립 작성했다(충돌 0 — §7).
- 1회 수행 후 종료 · Draft PR 만 생성 · 병합·배포 없음.

---

## 3. `supabase/schema.sql` — 122-A 최소 가산

### 3.1 `search_events` 보강 (가산 1줄)

기존(116-A) `search_events` RLS 블록:

```sql
alter table public.search_events enable row level security;
revoke all on table public.search_events from anon, authenticated;
-- 122-A 가산:
revoke all on sequence public.search_events_id_seq from anon, authenticated;
grant select, insert, update, delete on table public.search_events to service_role;
grant usage, select on sequence public.search_events_id_seq to service_role;
create policy search_events_deny_public ... as restrictive for all to anon, authenticated
  using (false) with check (false);
```

- 테이블 권한은 회수됐지만 **시퀀스(`search_events_id_seq`)에 대한 `anon`/`authenticated` 회수 문이 없었다.** Supabase 는 `public` 스키마 기본 권한(default privileges)으로 anon·authenticated 에게 시퀀스 권한도 주므로, `nextval` 사용 가능성을 닫기 위해 시퀀스 revoke 를 가산했다. 나머지 `search_events` 구문은 116-A 그대로 **무수정**.

### 3.2 신규 테이블 `public.page_events` (10열 · 최소 컬럼)

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | `bigserial primary key` | 행 번호 |
| `created_at` | `timestamptz not null default now()` | 페이지 조회 시각(UTC 저장, KST 해석은 조회 시 `AT TIME ZONE 'Asia/Seoul'`) |
| `browser_id` | `uuid not null` | 익명 브라우저 UUID(localStorage 익명 ID). 개인 식별 정보 아님 |
| `path` | `text not null` | 정규화 경로: `/` 시작 · 소문자 · 쿼리·해시 없음 · 1~200자 |
| `referrer_host` | `text` (nullable) | 유입 호스트만(스킴·경로·포트 없음, 소문자). null = 직접 유입 |
| `utm_source` | `text` (nullable) | UTM 소문자 정규화. null = 없음 |
| `utm_medium` | `text` (nullable) | 〃 |
| `utm_campaign` | `text` (nullable) | 〃 |
| `lang` | `text not null default 'ko'` | `ko` · `en` · `zh-Hant` |
| `is_test` | `boolean not null default false` | 테스트·QA 트래픽. 모든 집계에서 제외 |

- **PII·검색어 컬럼 없음**: `query_norm`·`email`·`phone`·`ip_address`·`user_agent`·`address` 를 두지 않는다. `path` 는 쿼리 스트링·해시를 금지(`path !~ '[?#]'`)해 검색어·토큰이 경로로 새지 않게 한다.

CHECK 제약:

| 제약 | 내용 |
|---|---|
| `page_events_path_format` | `char_length(path) between 1 and 200` · `path ~ '^/[^[:space:]]*$'` · `path !~ '[?#]'` · `path = lower(path)` |
| `page_events_lang_allowed` | `lang in ('ko', 'en', 'zh-Hant')` |
| `page_events_referrer_host_format` | null 허용 · 1~253자 · 소문자 · `[\s/?#:@]` 금지(스킴·경로·포트·공백·인증정보 금지) |
| `page_events_utm_source_format` / `utm_medium_format` / `utm_campaign_format` | null 허용 · 1~100자 · 소문자 · 공백 금지 |

인덱스 3종: `page_events_created_idx (created_at)` · `page_events_browser_created_idx (browser_id, created_at)` · `page_events_path_created_idx (path, created_at)`.

RLS(기본 거부 · default deny):

```sql
alter table public.page_events enable row level security;
revoke all on table public.page_events from anon, authenticated;
revoke all on sequence public.page_events_id_seq from anon, authenticated;
grant select, insert on table public.page_events to service_role;
grant usage, select on sequence public.page_events_id_seq to service_role;
create policy page_events_deny_public on public.page_events
  as restrictive for all to anon, authenticated using (false) with check (false);
```

- `page_events` 는 append-only — `service_role` 에도 `update`/`delete` 권한을 주지 않는다.
- 수집은 Edge Function 이 `service_role` 키로만 INSERT(service_role 은 RLS 우회). 브라우저는 Supabase 를 직접 호출하지 않는다.

---

## 4. RLS 역할×작업 매트릭스 (정적 검증 결과)

`tests/122a` 의 `parse_rls_model()` 이 `schema.sql` 에서 `create table`·`enable row level security`·`grant`/`revoke`(등장 순서)·`create policy`(permissive/restrictive · for · to · using · with check)를 파싱하고, `RlsModelEvaluator.effective_allow = table_privilege ∧ rls_allows` 로 산출한 매트릭스다.

| 테이블 | 역할 | select | insert | update | delete |
|---|---|---|---|---|---|
| `search_events` | `anon` | ❌ | ❌ | ❌ | ❌ |
| `search_events` | `authenticated` | ❌ | ❌ | ❌ | ❌ |
| `search_events` | `service_role` | ✅ | ✅ | ✅ | ✅ |
| `page_events` | `anon` | ❌ | ❌ | ❌ | ❌ |
| `page_events` | `authenticated` | ❌ | ❌ | ❌ | ❌ |
| `page_events` | `service_role` | ✅ | ✅ | ❌ | ❌ |

근거(정적 토큰):

- **공개 조회/쓰기 차단**: 두 테이블 모두 `alter table … enable row level security` + `revoke all on table … from anon, authenticated` + `revoke all on sequence … from anon, authenticated` + `create policy … as restrictive for all to anon, authenticated using (false) with check (false)`.
- **service_role 전용 INSERT**: 두 테이블의 모든 `grant … to` 대상은 `service_role` 뿐(테스트 `test_every_table_grant_targets_only_service_role`). INSERT 가능 역할 = `["service_role"]`(테스트 `test_service_role_only_role_allowed_to_insert`).
- **방어층 이중화 검증**: ① 가상으로 permissive 공개 SELECT 정책을 추가해도 RESTRICTIVE deny(`using (false)`)가 여전히 막고, ② 가상으로 `anon` 에 테이블 ALL 권한을 되돌려도 RLS deny 정책이 SELECT·INSERT 를 막는다(테스트 2건).
- **SQLite 정책 식 시뮬레이터**: `create policy … using (false)` 에서 뽑은 USING 식을 그대로 `select count(*) … where (0)` 필터로 실행 → `anon`/`authenticated` 행 0건, `service_role` 은 RLS 우회(BYPASSRLS 모델링)로 5행 전체 가시. permissive 정책이 없는 테이블은 default deny.
- **Python 레퍼런스(`rls_reference`) 교차**: "anon/authenticated 는 권한 회수 + RESTRICTIVE deny 로 4작업 불허, service_role 은 grant 된 작업만" 독립 서술과 시뮬레이터 매트릭스가 완전 일치.

**한계**: 위 매트릭스는 SQL 텍스트의 정적 파싱·모델 평가 결과다. 실제 Postgres 의 RLS 런타임 동작(`anon` 역할 보유 여부, Supabase 기본 권한, `BYPASSRLS` 속성)은 **실제 Postgres 실행 미검증**이다(§8).

---

## 5. 5종 리포트 — `supabase/analytics_reports_5.sql`

공통 규약(analytics.sql 과 동일):

- 파라미터 `$1` = 기준일 D(`date`, KST 달력일). 예: `date '2026-12-26'`.
- 창(반열린 구간): **`[D-13 00:00:00 KST, D+1 00:00:00 KST)`** = UTC **`[D-14 15:00:00Z, D 15:00:00Z)`**, 시작 정각 포함 · 끝 정각 미포함.
- `is_test = true` 는 5종 모두에서 제외(일부 별도 건수만 표기). `results < 0`(unknown)은 ④·⑤ 계산에서 제외하고 별도 건수로 표기.
- 파일에는 SELECT 6개(①~④, ⑤, ⑤-b)만 있고 쓰기 구문(INSERT/UPDATE/DELETE 등)이 없다.

### 5.1 ① 일별 UV/PV — 원천 `page_events`

| 출력 컬럼 | 의미 |
|---|---|
| `kst_date` | `(created_at at time zone 'Asia/Seoul')::date` — KST 달력일 |
| `pv` | 그 날짜의 `page_events` 행 수(`is_test = false`) |
| `uv` | 그 날짜의 고유 `browser_id` 수(`count(distinct browser_id)`) |

- 창 안 14개 KST 날짜를 `generate_series(0, 13)` 로 모두 내고 이벤트 없는 날은 `pv = 0`, `uv = 0`(빈 테이블 → 14행 전부 0).
- 자정 경계: KST `23:59:59` 는 그 날, KST `00:00:00`(UTC 전날 15:00:00)은 다음 날.
- 정렬 `kst_date ASC`.

### 5.2 ② 유입 경로 — 원천 `page_events`

| 출력 컬럼 | 의미 |
|---|---|
| `channel_group` | `utm` · `direct` · `internal` · `referral` |
| `channel` | `utm:<source>[/<medium>]` · `direct` · `internal` · 정규화 호스트 |
| `page_views` | 이벤트 수 |
| `unique_browsers` | 고유 `browser_id` 수 |
| `share_pct` | `round(page_views * 100 / 전체 page_views, 2)` — 분모 0 → null |

채널 정규화(우선순위 고정):

1. `utm_source` 또는 `utm_medium` 이 있으면 `utm` — `utm_source`/`utm_medium` 을 소문자·trim 후 `utm:<source>`(+ medium 있으면 `/<medium>`, source 없으면 `(none)`). `utm_campaign` 만 있는 행은 UTM 채널로 보지 않는다.
2. `referrer_host` 가 null/빈 문자열/공백/`-`/`(none)` → `direct`.
3. `referrer_host` 정규화 결과가 운영 도메인(`goldmir-95.github.io` 또는 `*.goldmir-95.github.io`) → `internal`.
4. 그 외 → `referral`, `channel` = 정규화 호스트.

`referrer_host` 정규화: 소문자 → 스킴(`https://` 등) 제거 → `/` 경로 제거 → `:` 포트 제거 → 선행 `www.` 제거. (앱 스킴 `android-app://com.google.android.gm` → `com.google.android.gm`.)

정렬(결정적): `page_views DESC, unique_browsers DESC, channel collate "C" ASC`. 운영 도메인이 바뀌면 `own_hosts(host)` CTE 값만 갱신.

### 5.3 ③ 인기 공략 TOP 20 — 원천 `page_events`

| 출력 컬럼 | 의미 |
|---|---|
| `rank` | `row_number()` 1..20 |
| `guide_slug` | 공략 slug(3개 언어 합산 `group by guide_slug`) |
| `views` | 조회수 `count(*)` |
| `unique_browsers` | 고유 `browser_id` 수 |
| `last_view_kst` | 마지막 조회 시각 KST `'YYYY-MM-DD HH24:MI:SS'` |

- 공략 경로 판정: `split_part(split_part(path, '#', 1), '?', 1)` 로 해시·쿼리 뒤를 잘라낸 뒤 `substring(… from '^/(?:ko|en|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$')`. 끝 슬래시 선택.
- 제외: 대문자 lang(`/KO/…`), 공략 목록(`/ko/guides/`), 다른 경로, 잘못된 slug(`-bad`, `bad-`), 하위 경로, `is_test = true`, 창 밖.
- 동률 정렬(결정적): `views DESC, unique_browsers DESC, guide_slug collate "C" ASC` → `rank <= 20` 만 반환(20순위 동률 절단도 C 코드포인트 순으로 결정적).

### 5.4 ④ 14일 KST 재검색률 — 관찰 완료 브라우저 코호트 — 원천 `search_events`

| 출력 컬럼 | 의미 |
|---|---|
| `zero_result_events` | 분모 — 창 안 `results = 0` · `is_test = false` · **관찰 완료 브라우저** 이벤트 |
| `researched_events` | 분자 — 그중 같은 `query_norm` 재검색이 있는 이벤트 |
| `researched_rate_pct` | `round(분자 ÷ 분모 × 100, 2)` · 분모 0 → null |
| `excluded_incomplete_events` | 관찰 미완료 브라우저의 0건 이벤트 수(분모 제외) |
| `incomplete_browsers` | 그 관찰 미완료 브라우저 수 |
| `unknown_results_events` | 관찰 완료 브라우저의 `results < 0` 이벤트 수 |
| `test_events_excluded` | 창 안 `is_test = true` 이벤트 수 |

- 브라우저 대리 키 = `session_id`. `first_seen` = 그 브라우저의 **비테스트 검색 전체 이력** 중 가장 이른 KST 날짜(`is_test = true` 는 무시).
- 관찰 기간 = `[first_seen+1일 00:00 KST, first_seen+15일 00:00 KST)` = +1~+14일.
- **관찰 완료 ⇔ `first_seen <= report_date - 14`**
  - `first_seen = D-14` → 포함 (관찰 [D-13, D] 가 D+1 00:00 에 끝남)
  - `first_seen = D-13` → 제외 (관찰 미완료), `first_seen = D` → 제외
- 재검색 경계(0건 날짜 `d0` 기준): `[d0+1일 00:00 KST, d0+15일 00:00 KST)` — **당일(0일) 제외 · +1일 00:00:00 포함 · +14일 23:59:59 포함 · +15일 00:00:00 제외**. 재검색 이벤트 조건: 같은 `query_norm` · `is_test = false` · `results >= 0` · 자기 자신(`id`) 제외. 창 밖(미래) 재검색도 오프셋 범위 안이면 인정.

### 5.5 ⑤ 결과 0건 검색어 TOP 20 (+⑤-b 요약) — 원천 `search_events`

| 출력 컬럼 | 의미 |
|---|---|
| `rank` | 1..20 |
| `query_norm` | 방어 정규화한 검색어(공백류 1칸 축약·trim) |
| `n` | 창 안 유효 검색 수(`results >= 0`) |
| `zero_results` | 그중 `results = 0` 수(≥1) |
| `zero_rate_pct` | `round(zero_results ÷ n × 100, 2)` |
| `last_kst` | 마지막 검색 시각 KST |
| `zero_then_researched` | 그 검색어의 0건 이벤트 중 +1~+14일 KST 재검색이 있는지 |

- **방어 정규화 `query_safe`**: `null` · 공백뿐 · PII 패턴(이메일·URL·전화(국내/국제/대표번호)·주민번호·카드·13~19자리 긴 숫자열 — 스키마 CHECK·트리거와 같은 8종) → `null`(마스킹, 제외). 그 외에는 `btrim(regexp_replace(query_norm, '[[:space:]]+', ' ', 'g'))`. 대소문자·구두점은 바꾸지 않는다.
- 제외: `is_test = true` · `query_safe` null(PII 마스킹/null/빈 값) · `results < 0`(unknown) · 창 밖.
- **1자 검색어 분리**: `char_length(query_norm) = 1` 은 TOP 20 개별 행에서 빼고 ⑤-b `one_char_*` 로 합산.
- 정렬(결정적): `zero_results DESC, n DESC, last_at DESC, query_norm collate "C" ASC`, `limit 20`.

⑤-b 제외·분리 요약: `masked_events_excluded`(PII·null·빈 값 마스킹 이벤트) · `unknown_results_events` · `test_events_excluded` · `zero_result_events` · `one_char_terms` · `one_char_n` · `one_char_zero_results`.

---

## 6. 경계 케이스 검증 결과 (SQLite 시뮬레이터 ↔ Python 레퍼런스 교차)

테스트는 각 리포트의 PG SQL 로직을 SQLite 판으로 옮긴 시뮬레이터(`DAILY_SQLITE` · `REFERRAL_SQLITE` · `GUIDES_SQLITE` · `RESEARCH_SQLITE` · `ZERO_TOP20_SQLITE` · `ZERO_SUMMARY_SQLITE`)와 독립 Python 레퍼런스(`reference_reports`)를 합성 데이터로 교차 검증한다. PG 정규식은 SQLite UDF(`regexp` · `regexp_capture` · `regexp_replace` · `split_part` · `collapse_ws` · `btrim`)로 같은 식을 실행한다.

| 경계 케이스 | 결과 |
|---|---|
| ① 빈 테이블 | 14개 KST 날짜 전부 `pv=0 · uv=0` |
| ① KST 자정 `23:59:59` vs `00:00:00` | 12-13 23:59:59 → 12-13(pv 2·uv 1), 12-14 00:00:00(UTC 12-13 15:00:00) → 12-14(pv 2·uv 2) |
| ① 창 반열린 경계 | 12-13 00:00:00 포함 · 12-27 00:00:00 제외 · `is_test=true` 제외 |
| ② direct 정규화 | null·빈 문자열·공백·`-`·`(none)` → `direct` 5건 · 고유 4 · share 29.41% |
| ② 호스트 정규화 | `https://www.google.com:443/search?q=x` · `google.com` · `WWW.GOOGLE.COM` → `google.com` 3건(share 17.65%) |
| ② internal | `goldmir-95.github.io` · `app.goldmir-95.github.io` · `www.goldmir-95.github.io` → `internal` 3건 |
| ② UTM 우선 | `utm_source=Naver, utm_medium=CPC` + referrer → `utm:naver/cpc` 2건(11.76%); medium 만 → `utm:(none)/email`; campaign 만 → referral |
| ② 빈 테이블 | 0행 |
| ③ 언어 합산·경로 정규화 | `/ko/`·`/en/` 같은 slug 합산, 끝 슬래시 유무·`?query`·`#hash` 제거 후 판정; `/KO/…`·`/ko/guides/`·잘못된 slug·하위 경로·`is_test`·창 밖 제외 |
| ③ 동률 TOP 20 절단 | 22개 slug(동률 포함) → rank 1..20 만, views 동률 → unique_browsers desc → slug C 코드포인트 asc; `tie-21`·`tie-22` 제외, rank 20 = `tie-20` |
| ④ `D-14` 포함 vs `D-13`·`D` 제외 | `first_seen = 2026-12-12`(D-14) 포함(rate 100.0), D-13·D 브라우저 0건은 `excluded_incomplete_events` 2 · `incomplete_browsers` 2 |
| ④ is_test 는 first_seen 무시 | 12-01 is_test 만 있고 비테스트 첫 검색이 12-15 → 미완료, `test_events_excluded` 1 |
| ④ 오프셋 0~15일 | 당일 23:59:59 ❌ · +1일 00:00:00 ✅ · +14일 23:59:59 ✅ · +15일 00:00:00 ❌ · is_test 재검색 ❌ · results=-1 재검색 ❌ · results=0 재검색 ✅ |
| ④ 합성 시나리오 | `zero_result_events` **5** · `researched_events` **4** · `researched_rate_pct` **80.0** · excluded 2 · incomplete 2 · unknown 1 · test 2 |
| ④ 빈 테이블 / 전부 미완료 | 분모 0 → `researched_rate_pct` null(0% 아님) |
| ⑤ PII·null·빈 값 마스킹 | 이메일·전화·URL·주민번호·카드·null·빈 문자열·공백 → `masked_events_excluded` 8, TOP 20 제외 |
| ⑤ 정규화 | `'  실버   팰리스 '` + `'실버 팰리스'` → `실버 팰리스` n=2 · zero=1 |
| ⑤ 1자 분리 | `롤` → TOP 20 제외, `one_char_terms` 1 · `one_char_n` 2 · `one_char_zero_results` 1 |
| ⑤ is_test·results<0·창 밖 | 제외 + `test_events_excluded` 2 · `unknown_results_events` 3 · `zero_result_events` 9 |
| ⑤ 정렬·절단 | `zero_results desc, n desc, last_at desc, query_norm C asc`; 22개 동률 → C 코드포인트 순 `term-01`..`term-20` 만 |
| ⑤ 빈 테이블 | 0행 · 요약 전부 0 |

---

## 7. PR #217 및 열린 PR 충돌 0 근거

- 이번에 만지거나 새로 만든 파일: `supabase/schema.sql`(수정) · `supabase/analytics_reports_5.sql`(신규) · `tests/122a/test_122a_rls_and_5_reports.py`(신규) · `docs/122a-supabase-rls-and-5-reports.md`(신규) · `tests/113a/test_113a_migration_map.py`(스냅샷 1줄).
- `supabase/analytics.sql` 은 **읽기만** 했다(sha256 `ea9f36d4865b4eaa935c6272d99962b66cb61fbd2df79129178e63a791643582`, 기준 `source` 와 동일). PR #217(120-A)은 `analytics.sql` ④ 절만 가산하므로 **충돌 0**. 이 파일의 ④ 는 별도 파일 `analytics_reports_5.sql` 에 같은 규칙으로 독립 작성했다.
- 열린 PR #212~#220 의 변경 파일 목록과 파일 교집합 **0**(`supabase/schema.sql` · `analytics_reports_5.sql` · `tests/122a` · `tests/113a` · `docs/122a-…` 어느 것도 다른 열린 PR 이 건드리지 않음).
- `git merge-tree --write-tree` 실측:

| 상대 PR | `git merge-tree --write-tree` rc | 결과 tree |
|---|---|---|
| #212 (119-B) | 0 | `ce53dc3f2016d6910ef78f06bd2fa81e10915d54` |
| #213 (119-C) | 0 | `5c001affac16fd69d2efb3a8a387d42d9547f2f6` |
| #214 (119-A) | 0 | `f2d09a3d5dd649918f0c2605358ea2195fb6259b` |
| #215 (120-C) | 0 | `a46e58cd385f8596a273b0854302b1caeee01f94` |
| #216 (120-B) | 0 | `d75b721953d5df8a94b991db7349f85180a05d7a` |
| **#217 (120-A)** | **0** | `7e4dbe3f332ba170fd316e2e596fbe60bb294257` |
| #218 (121-C) | 0 | `b9118e844088d0dabe8d0287655cdff4a897bf45` |
| #219 (122-C) | 0 | `06e97644dcdf26051f665fcc61c66f10764e1a8c` |
| #220 (121-A) | 0 | `cdf00b76d4a7e06d7054336dbb0e67ec7fa1726c` |

- #217 병합 트리(`7e4dbe3f…`)를 로컬 임시 커밋으로 열어 `pytest tests/122a tests/116a tests/120a` 실행 → **144 passed · 3 skipped**(pglast 2건 + 샘플 미병합 skip 1건), `tests/113a` 134 passed · 0 failed · 1 skipped. 두 PR 의 `supabase/` 3파일(`schema.sql` · `analytics.sql` · `analytics_reports_5.sql`)이 공존해도 테스트 충돌 0.

---

## 8. 한계 및 미검증

- **실제 Postgres 실행 미검증**: 이 환경에는 PostgreSQL **서버** 바이너리(`postgres` · `initdb` · `pg_ctl`)가 없다. `psql` 18.7 클라이언트만 있고 연결할 서버도 없다(`pg_isready` → `/var/run/postgresql:5432 - no attempt`). 따라서 RLS 런타임 동작 · Supabase 프로젝트 적용 · Edge Function INSERT 경로 · 시퀀스 기본 권한은 실제로 확인하지 못했다.
- **구문 검사**: PostgreSQL 파서 `pglast` 8.9 로 `schema.sql`(35 statements) · `analytics_reports_5.sql`(SelectStmt 6개) · `analytics.sql`(3) 구문을 파싱 확인했다. 단 `pglast` 는 `tests/requirements-dev.txt`·CI 에 넣지 않았으므로(로컬 `/workspace/tmp/pglast_pkg` 에만 설치) 미설치 환경에서는 해당 테스트 2건이 skip 된다.
- **SQLite 시뮬레이터 한계**: PG `lower()` 는 유니코드 소문자 변환, SQLite `lower()` 는 ASCII 만 → 테스트 데이터의 호스트·UTM 은 ASCII, 한글 검색어는 대소문자 규칙이 없어 결과 동일. PG `~*`/`substring(... from …)` POSIX 정규식 → Python `re` 로 옮겨 실행(대소문자 무시 `~*`, 대소문자 구분 `substring`). PG `round(numeric, 2)` 반올림(0에서 먼 쪽)은 Python `Decimal` 레퍼런스로 대조. SQLite 기본 BINARY 정렬은 UTF-8 바이트 순 = 유니코드 코드포인트 순으로 PG `collate "C"` 와 같다.
- **수집 코드 없음**: `page_events` 를 실제로 채우는 Next.js API/Edge Function 은 이 작업 범위 밖(`supabase/` 제안 DDL·리포트·테스트만).
- **운영 도메인**: ② 의 `own_hosts` 는 현재 운영 호스트 `goldmir-95.github.io` 하드코딩 — 도메인 이전 시 갱신 필요.

---

## 9. 로컬 검증 실행 결과

- `python3 scripts/build.py --clean` ✅ rc 0
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅ 모든 스크립트 동작 확인
- `python3 -m pytest tests/122a/` ✅ **66 passed**(pglast 설치 로컬) / pglast 미설치 시 **64 passed · 2 skipped**
- `python3 -m pytest tests/116a tests/113a` ✅ 통과(116a 40 passed · 113a 스냅샷 `*.sql` 파일 3개 갱신)
- `dist/**` 는 커밋하지 않는다. 열린 PR 브랜치·`source` 는 수정·병합·배포하지 않는다.
