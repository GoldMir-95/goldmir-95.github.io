# 116-A — Supabase search_events · 14일 KST 재검색률 경계 검증 · 결과 0건 검색어 PII 차단 규칙

> 116-A · 2026-12-25 KST · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/116a-supabase-search-events-and-pii`
> 산출물: `supabase/schema.sql` · `supabase/analytics.sql` · `scripts/search_pii_guard.py` · `tests/116a/test_116a_supabase_and_pii.py` · 이 문서
> **제안 초안입니다. 실제 Supabase 계정/DB 에 연결하지 않았고 실제 Postgres 실행 미검증 상태입니다(실행·검증하지 않음). 병합·배포하지 않습니다.**

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| 기존 상태 | 저장소에 `supabase/` **없음** · `*.sql` 0파일 · 백엔드·DB 연결 0건(정적 사이트). 113-A(PR #197) 이관 매핑 §7이 제안 DDL·쿼리를 문서로만 정리한 상태 |
| 만든 것 (전부 신규 파일) | `supabase/schema.sql`(제안 DDL) · `supabase/analytics.sql`(제안 쿼리) · `scripts/search_pii_guard.py`(PII 가드) · 이 문서 · `tests/116a/test_116a_supabase_and_pii.py` |
| 14일 KST 재검색률 경계 | 반열린 창 `[D-13 00:00:00 KST, D+1 00:00:00 KST)` · 재검색은 **+1일~+14일 포함**(+1일 00:00:00 KST 포함 · +14일 23:59:59 KST 포함) · **당일(0일) 제외 · +15일 00:00:00 KST 제외** · `is_test=true` 제외 · `results < 0` 제외 |
| 결과 0건 검색어 TOP 20 | 같은 창 · `is_test=false` · `results >= 0` · 0건 ≥1 · **1자 검색어는 TOP 20에서 빼고 `기타(1자)`로 분리**(재검색률 분모에는 포함) |
| PII 차단 | 이메일 · 전화(국내/국제) · URL(`http://`, `https://`, `www.`) · 주민번호 · 카드번호 감지 시 `None`(저장 안 함) · 공백 축약·trim · **80자 초과는 절단(truncate)** — PII 검사 뒤에 절단 |
| 검증 | 정적 SQL 검사 + SQLite 시뮬레이터(+ Python 레퍼런스) 합성 24행 · `pytest` **40 passed** · `build.py --clean` · `check_build.py` 오류 0·경고 0 · `run_js_tests.py` 통과 |
| 미검증 | **실제 Postgres 실행·Supabase 프로젝트 적용·RLS 실제 동작·Edge Function 수집 경로** — 모두 별도 승인·외부 설정 필요(§7) |

---

## 2. 현재 상태 (근거)

- `git ls-files '*.sql'` 0개, `supabase` 디렉터리·`schema.sql`·`analytics.sql` 없음 → 이번 작업에서 **제안 초안**으로 신규 생성.
- 정적 사이트에는 DB·백엔드가 없다. `chrome.js` 계측 계약(112-A·113-A 확인):
  - GA4 로는 검색어 원문 `q` 를 보내지 않는다(`SAFE_KEYS` 에 `q` 없음 → `has_q`·`q_len` 만).
  - 검색어 원문은 브라우저 `localStorage["nexa:analytics:v1"]` (최대 120건·40종)에만 남는다.
  - GA4·로컬 모두 14일 재검색률을 사이트 전체로 자동 집계할 수 없다 → Supabase 테이블 제안의 배경.
- 113-A(PR #197, 미병합) §7.2·§7.3 제안(10열 `search_events`, `term_key`/`term_display`, 60자)을 116-A 브리프에 맞춰 **최소 컬럼 · `query_norm` · 80자 · `is_test` · PII CHECK/트리거**로 정리했다.
  - 113-A 와 다른 점: 60자 → **80자**, `term_key`/`term_display` → **`query_norm`** 하나, `event_name` 컬럼 없이 `results` 로 판정(0=0건, <0=unknown), **`is_test boolean default false`** 추가, 재검색을 **날짜 오프셋 +1~+14일**로 명시.

---

## 3. `supabase/schema.sql` — 제안 테이블 `public.search_events`

### 3.1 최소 컬럼 (7열)

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | `bigserial primary key` | 행 번호 |
| `created_at` | `timestamptz not null default now()` | 검색 시각(UTC 저장, 조회 시 `AT TIME ZONE 'Asia/Seoul'`) |
| `session_id` | `uuid not null` | 익명 세션 UUID(30분 anchor). 개인 식별 정보 아님 |
| `query_norm` | `text not null` | 정규화 검색어. **1~80자** · PII 금지 · 앞뒤 공백 없음 |
| `results` | `integer not null default -1` | 결과 수. **`-1` = 목록 없음(unknown)** → 비율·TOP20 제외 |
| `lang` | `text not null default 'ko'` | `ko`·`en`·`zh-Hant` |
| `is_test` | `boolean not null default false` | 테스트·QA 트래픽. **집계에서 항상 제외** |

- 이메일·전화·이름·IP·User-Agent·주소 컬럼은 두지 않는다(화이트리스트 7열).

### 3.2 제약 (CHECK)

| 제약 | 내용 |
|---|---|
| `search_events_results_range` | `results >= -1` |
| `search_events_lang_allowed` | `lang in ('ko','en','zh-Hant')` |
| `search_events_query_norm_len` | **`char_length(query_norm) between 1 and 80`** (80자 제한) |
| `search_events_query_norm_trimmed` | `query_norm = btrim(query_norm)` |
| `search_events_query_norm_no_email` | 이메일 패턴 `[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+` 금지 |
| `search_events_query_norm_no_url` | `(https?://|www\.)` 금지 |
| `search_events_query_norm_no_phone` | ① 숫자 9개 이상 연결(`+82 10-1234-5678` 등) ② 국내 `0xx` 번호 ③ 국내 대표번호 `1588-1234` |
| `search_events_query_norm_no_rrn_card` | ① 주민번호 `6자리-7자리` ② 카드 `4자리×3+1~4자리` ③ 13~19자리 긴 숫자열 |

### 3.3 PII 차단 트리거 `search_events_guard_pii()`

`BEFORE INSERT OR UPDATE OF query_norm` — CHECK 와 같은 규칙을 입구에서 한 번 더 강제한다.

순서(중요): **① 공백 정규화(`regexp_replace(..., '[[:space:]]+', ' ', 'g')` → `btrim`) → ② 빈 값 거부 → ③ PII 검사(80자 절단 전 전체 문자열) → ④ 80자 초과 절단(`left(..., 80)` → `btrim`)**.

- 절단을 먼저 하면 80자 밖으로 잘려 나갈 이메일·전화번호 조각이 검사를 빠져나갈 수 있어 PII 검사를 **절단 전**에 둔다.
- PII 가 걸리면 `raise exception ... using errcode = '23514'` → 행을 저장하지 않는다.
- 클라이언트/Edge Function 은 `scripts/search_pii_guard.sanitize_query()` 가 `None` 을 돌려준 검색어를 아예 보내지 않는다(제외 건수만 별도 카운터).

### 3.4 인덱스

| 인덱스 | 컬럼·조건 |
|---|---|
| `search_events_created_idx` | `(created_at)` — 창 조회 |
| `search_events_query_created_idx` | `(query_norm, created_at)` — 검색어별 재검색 조회 |
| `search_events_session_created_idx` | `(session_id, created_at)` |
| `search_events_zero_created_idx` | `(created_at) WHERE results = 0 AND is_test = false` — 0건 부분 인덱스 |
| `search_events_research_lookup_idx` | `(query_norm, created_at) WHERE results >= 0 AND is_test = false` — 재검색 조회 부분 인덱스 |

### 3.5 RLS 원칙 — 기본 거부(default deny)

- `alter table public.search_events enable row level security;`
- `revoke all ... from anon, authenticated;` + `grant ... to service_role;`
- `create policy search_events_deny_public ... as restrictive for all to anon, authenticated using (false) with check (false);`
- 수집은 Edge Function 이 **service_role** 키로만 INSERT(service_role 은 RLS 우회). 브라우저가 Supabase 를 직접 호출하지 않는다 → anon 키로는 읽기도 쓰기도 불가. 공개 읽기 정책은 만들지 않는다.
- 보존(제안·미구현): 14일 초과 원본 삭제 배치 또는 집계 테이블만 보관.

---

## 4. `supabase/analytics.sql` — 14일 KST 재검색률 · 결과 0건 검색어 TOP 20

파라미터 `$1` = 기준일 D (`date`, KST 달력일). 예: `date '2026-12-25'`. 읽기 전용 SELECT·WITH 만 있다.

### 4.1 14일 KST 창 (반열린 구간)

- 창: **`[D-13 00:00:00 KST, D+1 00:00:00 KST)`** = 14개 KST 달력일 = UTC **`[D-14 15:00:00Z, D 15:00:00Z)`** (KST = UTC+9, DST 없음).
- 시작 정각 포함 · 끝 정각 미포함.
- D = 2026-12-25 예: `[2026-12-12 00:00:00 KST, 2026-12-26 00:00:00 KST)` = UTC `[2026-12-11 15:00:00Z, 2026-12-25 15:00:00Z)` (1,209,600초 = 14일).
- SQL: `(p.report_date - 13)::timestamp at time zone 'Asia/Seoul'` / `(p.report_date + 1)::timestamp at time zone 'Asia/Seoul'`, `created_at >= win_start and created_at < win_end`.

### 4.2 재검색 경계 — 0건 검색일 `d0`(KST 달력일) 기준

```
+1일 00:00:00 KST  <=  재검색 시각  <  +15일 00:00:00 KST
= 날짜 오프셋 +1일 ~ +14일 포함 / 당일(0일) 제외 / +15일 00:00:00 KST 제외
```

- SQL: `(z.zero_date + 1)::timestamp at time zone 'Asia/Seoul'` 이상, `(z.zero_date + 15)::timestamp at time zone 'Asia/Seoul'` 미만. `zero_date = (z.created_at at time zone 'Asia/Seoul')::date`.
- 재검색 이벤트 조건: 같은 `query_norm` · `is_test = false` · `results >= 0` · `r.id <> z.id`.
- **창은 분모(0건 검색 이벤트)의 범위**다. 재검색 이벤트는 창 밖(미래)이어도 위 오프셋 범위 안이면 인정한다(예: D 날 23:59:59 0건 → D+1 00:00:00 재검색 포함).

| 경계 | 판정 |
|---|---|
| 당일 0일 23:59:59 KST | ❌ 제외 |
| **+1일 00:00:00 KST** | ✅ **포함** |
| **+14일 23:59:59 KST** | ✅ **포함** |
| **+15일 00:00:00 KST** | ❌ **제외** |
| 재검색 이벤트 `is_test = true` | ❌ 제외 |
| 재검색 이벤트 `results = -1` | ❌ 제외 |
| 0건 이벤트 `is_test = true` | ❌ 분모에서 제외 |
| `results < 0` 이벤트 | ❌ 비율·TOP20 제외 · `unknown_results_events` 로 별도 건수 |
| 1자 검색어 | 재검색률 분모·분자에는 포함 · TOP 20 개별 행에서 제외(③ `기타(1자)`로 분리) |

### 4.3 14일 KST 재검색률 (①)

- 분모 `zero_result_events` = 창 안 `results = 0` 이벤트(`is_test=false`).
- 분자 `researched_events` = 그 0건 이벤트의 KST 날짜 `d0` 기준 **+1~+14일** 안에 같은 `query_norm` 으로 `results >= 0`·`is_test=false` 재검색이 1건 이상 있는 이벤트.
- `researched_rate_pct = round(분자 ÷ 분모 × 100, 2)` · 분모 0 → `null`(표시 `N/A`).
- 함께 출력: `unknown_results_events`(`results < 0`, 창 안) · `test_events_excluded`(창 안 `is_test=true` 건수).
- 주: 112-A §2.3.3 의 "서로 다른 세션 2개 이상" 세션 규칙은 이 날짜 오프셋 판정에 추가로 얹지 않았다(당일 0일 제외가 같은 날 반복을 이미 걸러낸다). 세션 구분이 필요하면 `r.session_id <> z.session_id` 한 줄을 재검색 EXISTS 에 추가한다.

### 4.4 결과 0건 검색어 TOP 20 (②) · 기타(1자) (③)

- 대상: 창 안 `is_test=false` · `results >= 0` 이벤트에서 `results = 0` 이 1건 이상인 `query_norm`, **`char_length(query_norm) >= 2`**.
- 정렬: `zero_results DESC → n DESC → last_at DESC → query_norm COLLATE "C" ASC`, `limit 20`.
- 열: `rank` · `query_norm` · `n`(창 안 유효 이벤트 수, `results >= 0`) · `zero_results` · `zero_rate_pct` · `last_kst`(KST `YYYY-MM-DD HH:MM:SS`) · `zero_then_researched`(그 검색어의 0건 이벤트 중 +1~+14일 재검색이 있는지).
- `기타(1자)` ③: `one_char_terms` · `one_char_n` · `one_char_zero_results`.

---

## 5. `scripts/search_pii_guard.py` — 결과 0건 검색어 PII 차단·정규화 규칙

### 5.1 처리 순서와 정책

1. **정규화** — 공백류(`\s+`: 스페이스·탭·개행 등) 연속을 1칸으로, 앞뒤 trim. (chrome.js `clean()` 과 같은 규칙. 대소문자·구두점은 바꾸지 않음.)
2. **빈 값** — 빈 문자열·공백만 → `None` (저장 안 함).
3. **PII 검사 — 80자 절단 전 전체 문자열** — 패턴이 하나라도 걸리면 `None`. 검사용 사본에만 NFKC 를 적용해 전각 숫자(`０１０-…`)도 잡는다.
4. **80자 제한 = 절단(truncate)** — 80자까지 저장한다. `None`(폐기)이 **아니다**. 절단 뒤 끝 공백은 다시 trim.
   - 이 순서라서 80자 밖으로 잘려 나갈 이메일·전화번호 조각이 검사를 빠져나갈 수 없다(예: `"a"*75 + "@example.com"` → `None`).
   - chrome.js `clean(term, 60)` 의 절단과 같은 방향.

### 5.2 PII 패턴 (`PII_PATTERNS`)

| 이름 | 패턴 | 예 |
|---|---|---|
| `email` | `[^\s@]+@[^\s@]+\.[^\s@]+` | `hong@naver.com` |
| `url` | `(?:https?://\|www\.)` (대소문자 무시) | `https://example.com`, `www.naver.com` |
| `phone` | `\+?[0-9](?:[-.\s()]{0,2}[0-9]){8,}` — 숫자 9개 이상 | `010-1234-5678`, `+82 10-1234-5678`, `+1 (415) 555-2671` |
| `phone_kr` | `0[0-9]{1,2}[-.\s]?[0-9]{3,4}[-.\s]?[0-9]{4}` | `02-123-4567`, `01012345678` |
| `phone_kr_rep` | `1[5-9][0-9]{2}[-.\s]?[0-9]{4}` | `1588-1234` |
| `rrn` | `[0-9]{6}[- ]?[0-9]{7}` | `900101-1234567` |
| `card` | `(?:[0-9]{4}[- ]?){3}[0-9]{1,4}` | `4111-1111-1111-1111` |
| `long_id` | `[0-9](?:[- ]?[0-9]){12,18}` — 13~19자리 | `4111111111111111` |

- 전화 검사 전에 `YYYY-MM-DD`·`YYYY.MM.DD`·`YYYY/MM/DD` 날짜만 잠시 지운다 → 날짜 검색어(`2026-12-25`)는 전화로 오인하지 않는다.
- 보수적 차단: 날짜 형식이 아닌 9자리 이상 숫자열(예: `2026 12 25 13 00`)은 전화로 보고 막는다. PII 를 놓치는 것보다 과차단을 택했다.
- 정상 통과 예: `실버 팰리스` · `실버팰리스` · `ㅅㅂㅍㄹㅅ` · `ㅍㅋㅁ` · `10M1NTRNR` · `LoL 26.24` · `TFT 19.2` · `증강3택` · `원신 7.3` · `활력240` · `2026-12-25` · `디아4 시즌10`.

### 5.3 API

- `MAX_LEN = 80`
- `normalize_term(term) -> str | None` — 공백 축약·trim
- `pii_kinds(text) -> list[str]` · `contains_pii(text) -> bool`
- `sanitize_query(term) -> str | None` — 정규화 → PII → 80자 절단 (로그 저장용 최종값)

---

## 6. 합성 시나리오 검증 (SQLite 시뮬레이터 + Python 레퍼런스)

- 합성 로그 **24행** · 기준일 D = `2026-12-25` · 창 `[2026-12-12 00:00, 2026-12-26 00:00)` KST(= UTC `[2026-12-11 15:00:00Z, 2026-12-25 15:00:00Z)`).
- 로컬 SQLite 에 같은 컬럼·같은 규칙을 옮긴 시뮬레이터와 Python 순수 레퍼런스가 **같은 값**을 내는지 교차 검사한다(실제 Postgres 실행 아님).

### 6.1 14일 KST 재검색률 결과

| 지표 | 값 |
|---|---|
| `zero_result_events` (분모) | **8** |
| `researched_events` (분자) | **4** (보석건틀릿 · 활력240 · 롤 · 원신) |
| `researched_rate_pct` | **50.00** |
| `unknown_results_events` (`results < 0`, 창 안) | **2** (증강3택 1 · 로딩검색 1) |
| `test_events_excluded` (창 안 `is_test=true`) | **3** |

### 6.2 경계 케이스 (합성 데이터)

| 검색어 | 0건 시각 (KST) | 재검색 후보 (KST) | 판정 |
|---|---|---|---|
| 보석건틀릿 | 2026-12-12 00:00:00 (창 시작 정각 포함) | 당일 00:00:01 ❌ / **+14일 2026-12-26 23:59:59 ✅** | 재검색 O |
| 활력240 | 2026-12-16 12:00:00 | **+1일 2026-12-17 00:00:00 ✅** | 재검색 O |
| 시계탑 | 2026-12-15 10:00:00 | 당일 2026-12-15 23:59:59 ❌ | 재검색 X |
| 상성표 | 2026-12-13 09:00:00 | +15일 2026-12-28 00:00:00 ❌ | 재검색 X |
| 명조 | 2026-12-18 14:00:00 | +1일 15:00 이지만 `is_test=true` ❌ | 재검색 X |
| 증강3택 | 2026-12-20 09:00:00 | +2일 이지만 `results=-1` ❌ · 0건 이전 결과 있음 이벤트 무관 | 재검색 X |
| 롤 (1자) | 2026-12-20 09:00:00 | +1일 10:00 ✅ | 재검색 O · TOP 20 분리 |
| 원신 | 2026-12-25 23:59:59 | **+1일 2026-12-26 00:00:00 ✅** (창 밖 재검색 인정) | 재검색 O |
| 테스트검색 | 2026-12-13 09:00:00 (`is_test=true`) | — | 분모·TOP 20 제외 |
| 옛검색 | 2026-12-11 23:59:59 (창 밖) | — | 제외 |

### 6.3 결과 0건 검색어 TOP 20 스냅샷 (7행)

| rank | query_norm | n | zero_results | zero_rate_pct | last_kst | zero_then_researched |
|---|---|---|---|---|---|---|
| 1 | 증강3택 | 2 | 1 | 50.00 | 2026-12-20 09:00:00 | false |
| 2 | 활력240 | 2 | 1 | 50.00 | 2026-12-17 00:00:00 | true |
| 3 | 시계탑 | 2 | 1 | 50.00 | 2026-12-15 23:59:59 | false |
| 4 | 보석건틀릿 | 2 | 1 | 50.00 | 2026-12-12 00:00:01 | true |
| 5 | 원신 | 1 | 1 | 100.00 | 2026-12-25 23:59:59 | true |
| 6 | 명조 | 1 | 1 | 100.00 | 2026-12-18 14:00:00 | false |
| 7 | 상성표 | 1 | 1 | 100.00 | 2026-12-13 09:00:00 | false |

- `기타(1자)`: `one_char_terms = 1`, `one_char_n = 2`, `one_char_zero_results = 1` (롤).
- TOP 20 밖: `테스트검색`(is_test) · `로딩검색`(results < 0) · `실버 팰리스`(0건 없음) · `옛검색`(창 밖).

---

## 7. 미적용 · 외부 Supabase 확인 필요 사항

| # | 항목 | 상태 |
|---|---|---|
| 1 | **실제 Postgres 실행** — `schema.sql`·`analytics.sql` 구문·제약·트리거·쿼리 결과 | ❌ **미검증** (로컬에 Postgres 없음. 정적 검사 + SQLite 시뮬레이터만 수행) |
| 2 | Supabase 채택·프로젝트/리전·요금제 | 미정 — 별도 결정·승인 |
| 3 | 수집 경로(Edge Function INSERT vs 배치 import) 와 service_role 키 관리 | 미구현 |
| 4 | RLS 실제 동작(anon 차단·service_role 우회) 확인 | 미검증 (SQL 정적만) |
| 5 | `is_test` 판정 기준(내부 QA 트래픽을 어떻게 표시할지) | 미정 |
| 6 | `session_id` 발급·회전, 보존 기간(14일 삭제 vs 집계 보관) | 미정 |
| 7 | 동의·DNT·GPC 처리(현행 092-A 동의 구조와 정합) | 미구현 |
| 8 | 클라이언트 연결 — 현재 정적 사이트에 DB 연결 **없음**(`chrome.js`·`search.js` 수정 0건) | 미적용 |
| 9 | 14일 KST 재검색률을 공식 KPI 로 확정할지, 세션 구분(112-A §2.3.3)을 함께 요구할지 | 결정 필요 |
| 10 | 113-A(PR #197)·112-A(PR #195) 문서와의 관계 — 두 PR 미병합, 이 파일들은 신규 파일만 추가해 충돌 0 | 별도 병합 판단 |

---

## 8. 변경 파일

| 파일 | 내용 |
|---|---|
| `supabase/schema.sql` | 신규 — 제안 초안 DDL·CHECK·트리거·인덱스·RLS |
| `supabase/analytics.sql` | 신규 — 제안 쿼리 ① 재검색률 ② TOP 20 ③ 기타(1자) |
| `scripts/search_pii_guard.py` | 신규 — PII 차단·정규화 가드(레퍼런스 구현) |
| `docs/116a-supabase-search-events-and-pii.md` | 신규 — 이 문서 |
| `tests/116a/test_116a_supabase_and_pii.py` | 신규 — 정적 SQL·SQLite 경계 시뮬레이션·PII 가드·문서 회귀 테스트 |

- 기존 코드·데이터·CSS·워크플로·`config.json`·`dist/**` 수정 **0건**.

---

## 9. 검증 결과 (이 브랜치, 2026-12-25 KST)

- `python3 scripts/build.py --clean` ✅
- `python3 scripts/check_build.py` → **오류 0 · 경고 0** ✅
- `python3 tests/run_js_tests.py` ✅
- `python3 -m pytest tests/116a/test_116a_supabase_and_pii.py -v` → **40 passed** ✅
- 병합·배포 안 함(Draft PR).
