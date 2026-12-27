# NEXA 런칭 1일차 운영 킷 (160-A)

실서비스 런칭 직후 첫날에 운영자가 그대로 쓰는 2종 도구(쿼리팩 · 스모크 체커)와 실행 가이드입니다.
실제 운영 DB(Supabase) · 실배포 도메인에 대한 실행은 **운영자 승인 후** 하며, 이 문서의 명령은
읽기 전용(SQL SELECT · HTTP GET)뿐입니다.

| 파일 | 용도 |
|---|---|
| `analytics_day1.sql` | Supabase SQL Editor 복사·실행용 **SELECT 1문** — 5종 리포트를 한 결과표로 출력 |
| `day1_launch_verify.py` | 실배포 도메인 **7경로 스모크 체커** (HTTP 200 · 메타태그 · JSON-LD · PII 미노출, 기본 예산 10초) |
| `README.md` | 이 파일 — 운영자 실행 가이드 |

---

## 1. `analytics_day1.sql` — 1일차 운영 분석 쿼리팩

### 실행법 (Supabase SQL Editor)

1. Supabase 프로젝트 → **SQL Editor** → **New query**.
2. 이 폴더의 `analytics_day1.sql` **파일 전체**를 그대로 복사해 붙여넣는다.
3. **Run** 한 번. → 결과표 1개에 `section` · `row_no` · `data`(jsonb) 열로 5종이 한 번에 나온다.
4. 기준일은 기본 **KST 오늘**(`(now() at time zone 'Asia/Seoul')::date`). 특정 날짜를 보려면
   파일 안 `params` CTE 한 줄만 `select date '2026-12-28' as report_date` 처럼 리터럴로 바꾼다.

- 파일은 **읽기 전용 SELECT 1문**이다(INSERT/UPDATE/DELETE/DDL 없음, 쓰기 토큰 0).
- 원천은 `nextjs-app/supabase/migrations/001_init_production.sql` 의 `public.page_views` ·
  `public.search_events` 뿐이다(스키마 밖 컬럼 참조 없음).
- SQL Editor 는 프로젝트 owner(`postgres`)로 실행되므로 기본 거부 RLS 와 무관하게 읽는다.
  앱 런타임(service_role)에 이 쿼리를 노출하지 않는다.

### 출력 5종 (`section` 값으로 구분 · `data` jsonb 키가 각 리포트의 열)

| section | 내용 | data 키 |
|---|---|---|
| `1_daily_uv_pv` | 일별 UV/PV (KST 달력일 14개 · 빈 날 0 포함) · 모바일 비중 | `kst_date` `pv` `uv` `mobile_share_pct` `mobile_note` |
| `2_referrer_channels` | 유입경로 6채널(`google` `naver` `dcinside` `arca_live` `direct` `utm`) + `internal` `other` — 항상 8행 고정 순서 | `channel` `page_views` `unique_browsers` `share_pct` |
| `3_top_guides` | 인기 공략 TOP 20 (3개 언어 같은 slug 합산) | `rank` `guide_slug` `views` `unique_browsers` `last_view_kst` |
| `4_zero_result_queries` | 결과 없는 상위 검색어 TOP 20 (실측 `results = 0`, 1자 검색어 제외) | `rank` `query_norm` `n` `zero_results` `zero_rate_pct` `last_kst` `zero_then_researched` |
| `5_research_rate_cohort` | 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI (지표 9행) | `metric` `value` `threshold` `verdict` `note` |

### ⚠ 모바일 비중은 현재 스키마로 측정 불가 (값을 지어내지 않는다)

`public.page_views` · `public.search_events` 에는 **기기·뷰포트 컬럼이 없다**
(IP·User-Agent 미저장 원칙, 001 마이그레이션). 파생할 근거가 없으므로
`1_daily_uv_pv` 의 `mobile_share_pct` 는 항상 `null`, `mobile_note` 에 이유를 적는다.

- 측정하려면 클라이언트가 계산한 최소 플래그(예: `is_mobile boolean`) 컬럼 추가 +
  001 스키마·개인정보처리방침·동의 검토가 **선행돼야 한다** (별도 결정·승인 사항).
- 이 쿼리팩은 스키마를 바꾸지 않는다.

### 14일 KST 재검색률 · 내부 기준 200명 / 15% 해석

`5_research_rate_cohort` 의 각 행(`metric`)은 수치(`value`)·임계치(`threshold`)·판정(`verdict`)·해석(`note`)을
함께 내고, `verdict` 는 SQL 이 직접 계산한다.

| metric | 의미 | 임계치 | verdict 규칙 |
|---|---|---|---|
| `first_search_browsers` | 창 안 비테스트 검색을 1건 이상 남긴 고유 `session_id` 수 | **200** | `>= 200` PASS · `< 200` FAIL (199 FAIL / 200 PASS) |
| `researched_rate_pct` | 0건 검색 뒤 +1~+14일 KST 재검색률 (`researched_events / zero_result_events`) | **15.0%** | `>= 15.0` PASS · `< 15.0` FAIL · null(분모 0) `PENDING_DATA` (14.9 FAIL / 15.0 PASS) |
| `zero_result_events` | 분모 — 창 안 `results = 0` · `is_test=false` · **관찰 완료** 브라우저 이벤트 | — | — |
| `researched_events` | 분자 — 그중 같은 검색어 재검색(`results>=0`, 자기 제외)이 +1일~+14일 KST 안에 1건 이상 | — | — |
| `new_first_seen_browsers` | 그중 `first_seen` 이 창 안(D-13~D)인 신규 브라우저 | — | — |
| `excluded_incomplete_events` · `incomplete_browsers` | 관찰 미완료(`first_seen > report_date-14`) 브라우저의 0건 이벤트·브라우저 수 | — | — |
| `unknown_results_events` | 관찰 완료 브라우저의 `results < 0`(unknown) 이벤트 | — | — |
| `test_events_excluded` | 창 안 `is_test = true` 이벤트 | — | — |

- 관찰 기간 = 0건 검색일의 **+1일 00:00:00 KST ~ +14일 23:59:59 KST** (`+15일 00:00:00 KST` 미포함, 당일 제외).
- 관찰 완료 ⇔ `first_seen <= report_date - 14`.
- **런칭 1일차 정상값**: 관찰 완료 브라우저가 아직 없어 `zero_result_events = 0`,
  `researched_rate_pct = null` → `verdict = PENDING_DATA` 가 정상이다. 이 값을 0% FAIL 로 읽지 않는다.
- 창 경계(반열린 구간): `[report_date-13 00:00:00 KST, report_date+1 00:00:00 KST)` = 14 KST 달력일.
- 제외 규칙: `is_test = true`(전체) · `results < 0`(검색 비율·TOP20) · 1자 검색어(④ 개별 행) ·
  PII 패턴 검색어(마스킹 후 제외).

---

## 2. `day1_launch_verify.py` — 런칭 직후 스모크 체커

### 실행법

```bash
# 실배포 도메인 (기본 예산 10초)
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io

# 기계 판독용 JSON (파이프라인·기록용)
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io --timeout 10 --json

# 로컬 목 서버 등에서 짧은 예산으로
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url http://127.0.0.1:8000 --timeout 2 --json
```

| 옵션 | 기본 | 설명 |
|---|---|---|
| `--url` (필수) | — | `http(s)://...` 실배포 도메인 |
| `--timeout` | `10` | **전체 점검 시간 예산(초)** — 7경로를 병렬(ThreadPool 7)로 요청하고 각 요청의 소켓 타임아웃을 남은 예산으로 묶는다 |
| `--json` | off | `{ok, url, elapsed_ms, timeout_sec, summary, checks[]}` JSON 1줄 출력 |
| `--user-agent` | `NEXA-Day1-Smoke/160A (...)`. | 요청 UA |

종료 코드: **0 = 7/7 통과** · **1 = 하나 이상 실패** · **2 = 사용법/URL 오류**.

### 점검 항목 (7경로)

| 경로 | 확인 |
|---|---|
| `/robots.txt` | HTTP 200 · `User-agent:` · `Sitemap: https://...` · 전체 차단(`Disallow: /`) 금지 |
| `/sitemap.xml` | HTTP 200 · XML 파싱 · `<urlset>` · `<loc>` http(s) URL 1개 이상 |
| `/api/health` | HTTP 200 · JSON · `ok=true` · `status`(ok\|degraded) · `mode`(production_ready\|fallback_safe) · `env.present/missing` 형식(값이 섞이지 않음) |
| `/ko/` `/silver-palace/` `/tft/` `/lol/` | HTTP 200 · `<title>` · `meta description` · `canonical`(절대 URL · 같은 경로) · `og:url`=`canonical` · `og:title` · `og:image` · `<html lang>` · JSON-LD(`application/ld+json` 파싱 성공 + schema.org `@context` + `@type`/`@graph`) |
| 전체 응답 | **PII·비밀값 미노출** — 이메일 · 휴대폰/유선 전화 · 주민등록번호 · 카드번호 · JWT · 비밀키 패턴 |

- **허용 공개 이메일 1개**: 사이트 제보 모달에 공개된 운영 연락처 `goldmir100@gmail.com` 은
  PII 패턴에서 예외다(그 외 이메일이 보이면 실패).
- 리포트에 PII 원문은 다시 싣지 않는다(마스킹된 `pii_hits[].masked` 만 기록).
- canonical 호스트가 `--url` 호스트와 다르면 **경고**(실패 아님) — 커스텀 도메인 대비.

### 런칭 직후 사용 순서 (예시)

1. 배포 직후 — `--url https://<도메인>` 1회: 7/7 PASS 확인.
2. 첫 30분·1시간에 한 번씩 같은 명령: HTTP 200 · `/api/health` · PII 미노출 확인.
3. 실패가 있으면 출력의 `✗` 경로와 `- 사유` 를 그대로 기록하고, 원인 경로(정적 Pages vs Next.js 배포)를
   구분해 대응한다. JSON 리포트는 파일로 남겨도 된다:
   `python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://<도메인> --json > day1-smoke.json`.

### 한계 (정직하게)

- 스모크 체커는 **읽기 전용 GET** 만 한다 — 로그인·폼 제출·결제 등은 점검하지 않는다.
- 10초 예산은 7요청 병렬 기준이며, 서버가 응답하지 않으면 예산만큼 기다린 뒤 실패로 끝난다.
- 본문은 2MB 까지만 읽는다(초과 시 경고).

---

## 3. 자동 검증 (저장소 테스트)

```bash
python3 -m pytest tests/160a/ -q
```

- `tests/160a/test_160a_analytics_sql.py` — `analytics_day1.sql` pglast 파싱(SELECT 1문)·쓰기 토큰 0·
  실제 마이그레이션(001) 테이블/컬럼 정합성·5종 섹션·200/15% 기준·모바일 비중 null 처리.
- `tests/160a/test_160a_launch_verify.py` — 로컬 HTTP 목 서버로 정상 / 404 / PII 노출 / 메타 누락 / 타임아웃 케이스.
- `tests/160a/test_160a_tft_sync_094b.py` — `sync_tft_meta.py` 의 `data/tool-pages.json` `updated`
  동기화(의미 있는 변경 시) · no-op 미변경 · `docs/159a-auto-sync-meta.workflow.yml` YAML·게이트 편입.
