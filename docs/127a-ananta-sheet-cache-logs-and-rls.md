# 127-A — ananta_missions 연결 계약 · 5분 캐시/Stale 폴백 운영 로그 · RLS 재검증

> 127-A · 2026-12-26 KST · Pickle
> 기준 `source` `1e2b9de7753bf704cdb3435886089874c719a83d` (PR #230 통합 배포본) → 작업 브랜치 `feat/127a-ananta-sheet-cache-logs-and-rls`
> 산출물(신규 5개, 기존 파일 수정 0 · `dist/**` 미커밋):
> `scripts/ananta_sheet_connector_check.py` · `scripts/cms_cache_log_audit.py` · `scripts/rls_policy_audit.py` ·
> `tests/127a/test_127a_connector_logs_and_rls.py` · `docs/127a-ananta-sheet-cache-logs-and-rls.md`(이 문서)
> **실연결 검증이 아닙니다.** 실제 Google Sheets 시트 ID·서비스 계정 자격증명이 없고 실제 Postgres 서버도 없다 →
> 계약 어댑터는 합성 샘플 응답으로만, RLS 는 정적 SQL 감사로만 검증했습니다(§4.4 · §6.5).

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| `ananta_missions` 연결 계약 어댑터 | `scripts/ananta_sheet_connector_check.py` 신규 — CSV · TSV · JSON values · JSON records 4형식 응답을 18열 계약(`validate_ananta_missions_sheet.py` · `data/schemas/ananta-missions.schema.json`)으로 변환·검증 → `published` 필터 · `slug 중복` 차단 · 필수값 누락 차단 · `official_source_url` 호스트 검증 → Next.js `/ananta/missions/[slug]` 소비 구조(`params` · `canonical` · `alternates` · `mission`) |
| 연결 상태 | `not_connected_mock_contract_only` — 실제 시트 ID·서비스 계정 자격증명 없음(환경변수 **이름만** 확인, 값 미출력). 실연결 미검증 |
| 5분 캐시/Stale 폴백 운영 로그 | `scripts/cms_cache_log_audit.py` 신규 — `cms_cache_sim.py` 결과를 JSONL 1줄(`ts` · `tab` · `event` · `cache_age_s` · `upstream_status` · `fallback_used` · `error_code`, **PII 없음**)로 변환·검증·경보 판정. 시뮬레이션 21레코드(hit 9 · refresh 5 · stale 5 · cold 2, 연속 실패 3, critical 3종) / healthy 12레코드 경보 0 |
| RLS 정책 재검증 (`1e2b9de7`) | `scripts/rls_policy_audit.py` 신규 — `supabase/schema.sql`(sha256 `d0f75e611f732473…`) 정적 감사 **검사 29 · 소견 0(high 0 · warning 0)**. `search_events` · `page_events` 모두 `anon` · `authenticated` 4작업 전면 차단, `service_role` 만 INSERT(`page_events` 는 append-only). 122-A 평가기와 매트릭스 교차 일치 |
| 회귀 테스트 | `tests/127a/test_127a_connector_logs_and_rls.py` **44 tests** — 44 passed |
| 로컬 검증 | `build.py --clean` ✅ · `check_build.py` 오류 0·경고 0 ✅ · `run_js_tests.py` ✅ · `pytest tests/127a tests/122a tests/120a` **149 passed · 2 skipped**(pglast 미설치 선택 검사 2건 skip) · 기준선(build 전) `pytest tests/122a tests/120a` 104 passed · 3 skipped / build 후 105 passed · 2 skipped · `tests/113a/test_113a_migration_map.py` 134 passed · 0 failed · 1 skipped(build 전) / 141 passed · 0 failed(build 후) |
| 충돌 | 열린 PR #231(126-A — `docs/126a-post-release-integrity-gate.md` 1개)과 파일 교집합 **0** → 충돌 0. 기존 파일 수정 0, 새 파일 5개만 |

---

## 2. 배경과 범위

- 지시(126차 보드 · 127차 로드맵 · **127-A**): "`ananta_missions` 탭 실데이터 연결 검증, 5분 캐시/Stale 폴백 운영 로그 점검, RLS 정책 재검증."
- 120-A(PR #217)가 `ananta_missions` 18열 스키마와 `scripts/validate_ananta_missions_sheet.py`, 5분 TTL 캐시 시뮬레이터 `scripts/cms_cache_sim.py` 를 제안으로 남겼고, 122-A(PR #224)가 `supabase/schema.sql` 에 `page_events` 와 RLS 정책을 가산했다. 127-A 는 그 세 축을 **배포본 `1e2b9de7` 기준으로 실제 입력 형태에 붙이고, 운영 로그로 감사 가능하게 만들고, 다시 검증**한다.
- 원칙: 1회 수행 후 종료 · **Draft PR 만 생성(병합·배포 없음)** · 실제 자격증명이 없으므로 **모의·계약 검증만** 수행하고 미연결 한계를 명시한다(가짜 실연결 주장 금지).

---

## 3. `ananta_missions` 시트 탭 연결 검증 (계약 어댑터)

### 3.1 입력 형식 — 실제 Google Sheets 응답 그대로 받는다

`run_connector(payload, fmt="auto")` 은 아래 4형식을 받는다. 헤더 이름은 소문자·밑줄로 정규화해서 18열(`x-nexa-columns.sheet_order`)과 맞춘다.

| 형식 (`format`) | 입력 | 비고 |
|---|---|---|
| `csv` | CSV 텍스트 | 셀 안 줄바꿈·쉼표는 큰따옴표로 감싼 표준 CSV. `steps` 셀의 줄바꿈(목록 구분자) 왕복 보존 |
| `tsv` | 탭 구분 텍스트 | Google Sheets 붙여넣기/내보내기 형태. 같은 따옴표 규칙 |
| `json_values` | `{"range": …, "majorDimension": "ROWS"/"COLUMNS", "values": [[…], …]}` | Sheets 값 응답(API v4 형태). 첫 행이 헤더. COLUMNS 는 자동 전치 |
| `json_records` | `[{"status": …, "slug": …}, …]` 또는 `{"rows": [dict, …]}` | 120-A 샘플 시트(`ananta-missions.sample.json`)와 같은 JSON 행 레코드 |

셀 행은 `validate_ananta_missions_sheet.from_sheet_row()` 로 JSON 행(18필드)으로 디코드한다
(`aliases`·`open_world_elements` 는 `|`, `steps` 는 줄바꿈 목록 — 120-A 스키마 그대로).

### 3.2 계약 매핑 — 18열 시트 → JSON 행 → Next.js 소비 구조

| 시트 열 (`sheet_order`) | JSON 행 필드 | `/ananta/missions/[slug]` 소비 |
|---|---|---|
| `status` | 같은 이름 | `published` 만 공개 산출물 · `draft` 는 조용히 제외 |
| `slug` | 같은 이름 | `params: {"slug": slug}` · `canonical: /ananta/missions/{slug}` · `alternates` |
| `title` | 같은 이름 | `title`(메타데이터) · `mission.title` |
| `aliases` | 문자열 배열(`\|`) | `mission.aliases` |
| `next_action` | 같은 이름 | `mission.next_action` (메타 설명 원천) |
| `location_or_requirement` | 같은 이름 | `mission.location_or_requirement` |
| `steps` | 문자열 배열(줄바꿈) | `mission.steps` |
| `game_version` · `verified_at` | 같은 이름 | `verified_at` · `lastmod`(sitemap) |
| `source_url` | 같은 이름(옵션) | `mission.source_url` |
| `category` | 같은 이름(필수) | `mission.category` |
| `region` · `district` · `chapter` | 같은 이름 | `mission.*` (district 는 region 도시의 구역 id 만) |
| `open_world_elements` | 문자열 배열(`\|`) | `mission.open_world_elements` |
| `official_source_url` | 같은 이름 | `mission.official_source_url` — published 행 필수 · 공식 호스트만 |
| `tip` · `likes` | 같은 이름 | `mission.tip` · `mission.likes` |
| (스키마 밖 열) | 그대로 통과 | `unknown_columns` 에 기록 · `mission` 에 손실 없이 보존 |

`to_nextjs_mission(row)` 이 만드는 소비 구조 1건:

```json
{
  "params": {"slug": "mission-one"},
  "route": "/ananta/missions/[slug]",
  "canonical": "/ananta/missions/mission-one",
  "alternates": {"ko": "/ananta/missions/mission-one",
                 "en": "/en/ananta/missions/mission-one",
                 "zh-Hant": "/zh-hant/ananta/missions/mission-one"},
  "title": "첫 번째 임무",
  "verified_at": "2026-12-25",
  "lastmod": "2026-12-25",
  "mission": {"…18필드 정본 JSON…": "…"}
}
```

- `nextjs_consumer`: `route`(`/ananta/missions/[slug]`) · `schema_route_pattern`(`{lang_prefix}/ananta/missions/{slug}`, 스키마 `x-nexa.route.pattern` 그대로) · `param`(`slug`) · `static_params`(generateStaticParams 용 `[{"slug": …}]`) · `alternates_langs`(`ko` · `en` · `zh-Hant`) · `wired_into_build: false`(빌드 미연결 — 120-A 와 동일).
- URL 은 `slug` 로만 결정된다 — 제목을 바꿔도 같은 `slug` 면 같은 `canonical`/`alternates`.

### 3.3 차단 규칙 — 문제가 하나라도 있으면 공개 산출물을 비운다

`validate_ananta_missions_sheet.validate_ananta_rows()` 를 그대로 쓰고, 여기에 구조(헤더·행 폭) 검사를 더한다.
문제가 1건이라도 있으면 `contract_ok=false` · `blocked=true` · `missions=[]` · `route_manifest=[]` · `static_params=[]` 로 돌려준다(깨진 시트가 일부만 노출되는 일을 막는다).

| 차단 사유 | 어디서 | 예 |
|---|---|---|
| `status` 가 `published`/`draft` 밖 | 행 검증 | `Published` |
| `slug 중복`(초안 포함 시트 전체) | 행 검증 + `duplicate_slugs` | 같은 slug 가 published·draft 에 모두 존재 → `{"slug": [0, 3]}` |
| 필수 열 누락·빈 값 | 헤더 검사(`missing_required_columns`) + 행 검증 | `region` 열 없음 · `title` 공백 |
| `steps` 빈 목록 · `aliases` 중복 · `verified_at` 날짜 오류 | 행 검증 | — |
| `region`/`district`/`open_world_elements` 허용 어휘 위반 | 행 검증 | `region: seoul` · district 가 region 도시 밖 |
| `category` 누락 | 행 검증 | 로더 필수 확장 열 |
| `official_source_url` 호스트 위반 | 행 검증 | `example.com` · `anantagame.com.evil.com` · `quartr.com` · `wikipedia.org` 차단 |
| `published` 인데 `official_source_url` 없음 | 행 검증 | `draft` 는 옵션 |
| 헤더 중복 · 빈 헤더 이름 · 헤더보다 긴 행 · JSON 해석 실패 · 빈 응답 | 구조 검사 | `헤더 열 이름 중복: ['title']` |

`official_source_url` 허용 호스트는 `data/games/ananta/game_meta.json#official_links`(official_site·steam·press_release)와 `*.anantagame.com` — 120-A 와 같은 단일 출처다.

### 3.4 연결 상태 — `not_connected_mock_contract_only`

`connection_status(environ)` 은 환경변수의 **존재 여부(boolean)만** 본다. 값은 읽어 어떤 출력에도 남기지 않는다(테스트로 고정).

| 항목 | 값 |
|---|---|
| `connection.status` | 환경변수 없음 → **`not_connected_mock_contract_only`** · 이름만 있고 값이 비면 같은 값 · 시트 ID + 자격증명 이름이 있으면 `credentials_present_live_unverified`(이 스크립트는 여전히 외부 API 를 호출하지 않는다) |
| `connection.live_fetch_attempted` | `false` — 외부 호출 0 |
| `connection.note` | "실제 시트 ID·서비스 계정 자격증명이 없어 실연결 검증은 하지 못했다. 합성 샘플 응답으로만 어댑터 계약(E2E)을 검증했다." |

실연결을 위해 사용자가 준비할 환경변수(**이름만** — 값은 절대 문서·PR·로그에 남기지 않는다):

| 환경변수 이름 | 필수 | 설명 |
|---|---|---|
| `NEXA_ANANTA_SHEET_ID` | 필수 | `ananta_missions` 탭을 가진 스프레드시트 ID |
| `GOOGLE_SERVICE_ACCOUNT_EMAIL` | 필수 | 서비스 계정 이메일(또는 아래 키 파일로 대체) |
| `GOOGLE_PRIVATE_KEY` | 필수 | 서비스 계정 개인키(PEM) — 시크릿 저장소에만 |
| `GOOGLE_APPLICATION_CREDENTIALS` | 선택 | 키 파일 경로로 대체할 때(위 이메일·키 대신) |
| `NEXA_ANANTA_SHEET_TAB` | 선택 | 기본 `ananta_missions` |
| `NEXA_ANANTA_SHEET_RANGE` | 선택 | 예: `ananta_missions!A1:R` |

### 3.5 아직 하지 않은 것

- 실제 시트에서 받아온 응답으로 검증하지 못했다 — 응답 파일(`--input FILE`)이나 합성 샘플로만 계약을 검증했다(`wired_into_build: false`).
- 시트 → 사이트 빌드/라우트 연결은 하지 않았다(120-A 제안 유지). `validate_ananta_missions_sheet.py` · `ananta-missions.schema.json` · `cms_cache_sim.py` 는 **무수정**(기존 파일 수정 0).
- `--input` 파일을 넣으면 운영자가 그대로 계약 점검할 수 있다: `python3 scripts/ananta_sheet_connector_check.py --input response.csv --format csv --json`.

---

## 4. 5분(300초) 캐시/Stale 폴백 운영 로그 점검

### 4.1 JSONL 필드 스키마 (`127a-ops-log-v1`)

`record_from_result(CmsResult)` → JSONL 1줄. 필수 7필드 + 선택 1필드, **자유 텍스트·원문 검색어·오류 메시지 필드는 없다**.

| 필드 | 타입 | 설명 | 예 |
|---|---|---|---|
| `ts` | ISO-8601 UTC 문자열 | 조회 시각(타임존 필수) | `2026-12-26T04:00:00Z` |
| `tab` | 문자열 `^[a-z][a-z0-9_]{0,40}$` | 시트 탭 이름 | `ananta_missions` |
| `event` | enum 4종 | 아래 표 | `cache_hit_fresh` |
| `cache_age_s` | 숫자 ≥ 0 또는 null | 제공한 캐시의 나이(초). 콜드 스타트 실패는 null | `299.0` |
| `upstream_status` | 100~599 정수 또는 null | 200 성공 · 504 타임아웃 · 502 잘못된 응답 · 5xx. 캐시 히트(업스트림 미호출)는 null | `504` |
| `fallback_used` | boolean | Stale 폴백 제공 여부 — `stale_cache_fallback` 만 true | `true` |
| `error_code` | enum 5종(null 포함) | `null` · `upstream_timeout` · `upstream_5xx` · `upstream_invalid_payload` · `upstream_error` | `upstream_timeout` |
| `rows_served` (선택) | 정수 ≥ 0 | 제공한 행 수(비PII 카운트) | `2` |

### 4.2 이벤트 4종 ← `cms_cache_sim.py` 결과

| `event` | CmsResult | `cache_age_s` | `upstream_status` | `fallback_used` | `error_code` |
|---|---|---|---|---|---|
| `cache_hit_fresh` | `source == "cache"` (TTL 300초 안 히트) | 0 ≤ age < 300 | `null` | false | `null` |
| `upstream_refresh_ok` | `source == "fresh"` (만료 후 성공 갱신) | `0.0` | `200` | false | `null` |
| `stale_cache_fallback` | `source == "stale"` · `warning == stale_cache_fallback` | age ≥ 300 | 502/504/5xx | **true** | 4종 중 하나 |
| `cold_start_upstream_failure` | `source == "empty"` · `warning == cold_start_upstream_failure` | `null` | 502/504/5xx | false | 4종 중 하나 |

오류 분류(`error_code_for`): `TimeoutError`/timeout → `upstream_timeout` · 목록이 아닌 응답/`ValueError` → `upstream_invalid_payload` · `\b5\d\d\b` → `upstream_5xx` · 그 밖 → `upstream_error`.
`upstream_status_for`: 성공 200 · timeout 504 · invalid_payload 502 · 본문의 5xx 숫자 · 그 밖 500.

### 4.3 PII 없음 — 스키마로 강제한다

- 허용 필드는 `ts` · `tab` · `event` · `cache_age_s` · `upstream_status` · `fallback_used` · `error_code`(+`rows_served`) 뿐이다. 그 밖의 키(`query_norm` · `email` · `message` · `url` 등)는 `validate_log_record()` 가 **"허용되지 않은 필드"** 로 거부한다.
- 모든 문자열 값에 `scripts/search_pii_guard.py` 의 `pii_kinds()` 를 돌려 이메일·전화·URL·주민번호·카드번호 패턴이 섞이면 **"PII 패턴"** 으로 거부한다. 오류 메시지에 값 원문은 적지 않는다(테스트로 고정).
- 이벤트별 정합성도 검증한다 — 예: `cache_hit_fresh` 인데 `cache_age_s ≥ 300` 이거나 `upstream_status` 가 non-null → 오류 · `stale_cache_fallback` 인데 age < 300 · `fallback_used ≠ true` → 오류 · `cold_start_upstream_failure` 인데 age 가 숫자 → 오류.

### 4.4 경보 임계치 (`THRESHOLDS`) 와 코드

| 코드 | 심각도 | 조건 |
|---|---|---|
| `cold_start_served_empty` | critical | `cold_start_upstream_failure` ≥ 1건 (빈 목록 제공) |
| `upstream_failure_burst` | critical | 연속 실패(stale 폴백·콜드) **3회** 이상 — 5분 TTL 기준 약 15분 장애 |
| `stale_fallback_ratio_critical` | critical | stale 폴백 비율 ≥ **0.20** |
| `stale_fallback_ratio_warn` | warning | stale 폴백 비율 ≥ **0.05** (critical 미만) |
| `stale_cache_age_over_3x_ttl` | warning | stale 제공 `cache_age_s` > **900** (3 × TTL 300초) |
| `cache_hit_ratio_low` | warning | 캐시 히트 비율 < 0.50 · 표본(히트+갱신) ≥ 10회 |
| `pii_in_log` | critical | 위반 레코드에서 PII 패턴 1건 이상 |
| `invalid_log_records` | warning | 스키마 위반·JSON 해석 실패 레코드 존재 |

- `blocking = invalid_records > 0 or critical ≥ 1` · `ok = not blocking and warning == 0`.
- CLI 종료 코드: 기본은 `blocking` 이면 1 · `--strict` 는 warning 도 1.
- 기존 `scripts/cms_cache_sim.py` 는 **무수정**(TTL 300초 · `stale_cache_fallback` · `cold_start_upstream_failure` 상수 그대로 참조).

### 4.5 시뮬레이션 타임라인 실측 (`simulate_ops_log`)

| 시나리오 | 레코드 | hit | refresh | stale | cold | 연속 실패 최대 | stale 비율 | 경보 |
|---|---|---|---|---|---|---|---|---|
| `mixed` | **21** | **9** | **5** | **5** | **2** | **3** | 23.81% | critical 3 (`cold_start_served_empty` · `upstream_failure_burst` · `stale_fallback_ratio_critical`) · warning 0 |
| `healthy` | 12 | 10 | 2 | 0 | 0 | 0 | 0% | 0 · `ok=true` |

`mixed` 타임라인 실측값 — t=0(갱신) → 100·200(히트) → 300(갱신) → 400·500(히트) →
600·601·602(타임아웃 3연속 stale, age 300·301·302 · 504 · `upstream_timeout`) → 603(복구 갱신) →
700·800(히트) → 903(잘못된 응답 stale, age 300 · 502 · `upstream_invalid_payload`) → 904(갱신) →
1000·1100(히트) → 1204(5xx stale, age 300 · 503 · `upstream_5xx`) → 1205(갱신) → 1305(히트) →
콜드 스타트 2000·2005(503 · `cold_start_upstream_failure`).
`cache_hit_ratio` = 9/14 = 0.6429 · `max_stale_cache_age_s` = 302.0 · 레코드 21개 전부 `validate_log_record()` 통과.

---

## 5. RLS 정책 재검증 (`1e2b9de7` 배포본)

대상: `supabase/schema.sql` — sha256 **`d0f75e611f7324734f582237bb97793e23f413c8ad4910f47a67d3eaf3c2c8ca`** (122-A 마지막 변경 `08b91e5e` 이후 무수정, 배포본 `1e2b9de7` 과 동일).

### 5.1 역할 × 작업 실효 권한 매트릭스 (권한 AND RLS 평가)

| 테이블 | 역할 | select | insert | update | delete |
|---|---|---|---|---|---|
| `search_events` | `anon` | ✗ | ✗ | ✗ | ✗ |
| `search_events` | `authenticated` | ✗ | ✗ | ✗ | ✗ |
| `search_events` | `service_role` | ✓ | ✓ | ✓ | ✓ |
| `page_events` | `anon` | ✗ | ✗ | ✗ | ✗ |
| `page_events` | `authenticated` | ✗ | ✗ | ✗ | ✗ |
| `page_events` | `service_role` | ✓ | ✓ | **✗** | **✗** |

- INSERT 가능 역할은 두 테이블 모두 `service_role` 뿐이다. `page_events` 는 append-only(update/delete grant 없음).
- `tests/122a` 의 `parse_rls_model()` · `RlsModelEvaluator.matrix()` · `rls_reference()` 결과와 **완전 일치**를 교차 검증했다.
- `pytest tests/122a/`(66 tests) 그대로 통과 — 배포본 기준 재검증 완료.

### 5.2 정적 감사 — 검사 29 · 소견 0 (high 0 · warning 0)

`audit_schema(sql)` 가 테이블별로 확인하는 항목:

| 검사 code | 내용 | 결과 |
|---|---|---|
| `rls_enabled:<table>` | `alter table public.<t> enable row level security` | ✓ 2/2 |
| `table_revoke_public:<table>` | `revoke all on table … from anon, authenticated` | ✓ 2/2 |
| `sequence_revoke_public:<table>` | `revoke all on sequence public.<t>_id_seq from anon, authenticated` | ✓ 2/2 |
| `grants_only_to_service_role` | 모든 `grant` 대상 역할이 `service_role` 뿐 (`PUBLIC`·`anon`·`authenticated` 잔존 금지) | ✓ |
| `revokes_target_public_roles_only` | 모든 revoke 대상이 `anon`/`authenticated` | ✓ |
| `no_schema_wide_grant` | `on all tables/sequences in schema` grant 없음 | ✓ |
| `no_default_privileges_grant` | `alter default privileges … grant` 없음 | ✓ |
| `no_security_definer` | `SECURITY DEFINER` 함수 없음(트리거 함수 `search_events_guard_pii` 는 invoker) | ✓ |
| `no_bypassrls` | `bypassrls` 지정 없음 | ✓ |
| `restrictive_deny_policy:<table>` | `as restrictive for all to anon, authenticated using (false) with check (false)` 정책 | ✓ 2/2 |
| `no_permissive_public_policy` | 공개 역할 대상 permissive 허용 정책 없음(public 대상 정책 없음) | ✓ |
| `columns_whitelist:<table>` | 컬럼이 최소 화이트리스트와 정확히 일치 | ✓ 2/2 |
| `no_pii_columns:<table>` | email·phone·ip·user_agent·address 등 PII 컬럼 없음 | ✓ 2/2 |
| `service_role_insert_grant:<table>` | `service_role` INSERT grant 존재 | ✓ 2/2 |
| `append_only_no_update_delete:page_events` | `page_events` service_role grant 에 update/delete 없음 | ✓ |
| `sequence_service_role_grant:<table>` | 시퀀스 usage·select grant | ✓ 2/2 |
| `search_events_pii_guard_trigger` | `before insert or update of query_norm` PII 차단 트리거·함수 존재 | ✓ |
| `no_dml_in_schema` | 스키마 파일에 DML 없음 | ✓ |

### 5.3 위험 요소 주입 시 탐지 (음성 검증)

테스트가 배포본 SQL 에 위험 문장을 주입하거나 보호 문장을 지워 감사기가 잡는지 확인한다 — 모두 `high` 로 검출:

- `grant … to anon` / `to authenticated` / `to public` / `on all tables in schema … to anon` → `grants_only_to_service_role` (일부 `no_schema_wide_grant`)
- `alter default privileges … grant` → `no_default_privileges_grant`
- `security definer` 함수 추가 → `no_security_definer`
- `alter role anon bypassrls` → `no_bypassrls`
- `as permissive for select to anon using (true)` · `to public using (true)` → `no_permissive_public_policy`
- `grant update on table public.page_events to service_role` → `append_only_no_update_delete:page_events` (매트릭스 update 도 true 로 변함)
- `enable row level security` 삭제 → `rls_enabled:search_events`
- 테이블 revoke / 시퀀스 revoke 삭제 → `table_revoke_public:*` · `sequence_revoke_public:page_events`
- `page_events_deny_public` 정책 삭제 → `restrictive_deny_policy:page_events`
- PII 트리거 삭제 → `search_events_pii_guard_trigger`
- `service_role` INSERT grant 제거 → `service_role_insert_grant:page_events`
- `page_events` 에 `email text` 컬럼 추가 → `columns_whitelist:page_events` · `no_pii_columns:page_events`
- warning 계열: 시퀀스 service_role grant 누락 · 해석 불가 정책 식 · DML 삽입

### 5.4 한계 — 실제 Postgres 실행은 미검증

이 환경에는 `postgres` · `initdb` · `pg_ctl` 서버 바이너리가 없고 `psql` 클라이언트만 있다(연결할 서버 없음).
실제 Postgres 에 적용·실행한 적이 없고, Supabase 프로젝트에도 적용하지 않았다.
따라서 127-A 의 RLS 재검증은 **정적 SQL 파싱 + 권한/정책 평가기 + 122-A SQLite 정책 시뮬레이터 교차 검증** 범위다.
실제 RLS 런타임 동작은 프로젝트 적용 승인 후 확인이 필요하다.

---

## 6. 파일 · 충돌 · 로컬 검증

### 6.1 신규 파일 5개 (기존 파일 수정 0 · `dist/**` 미커밋)

| 파일 | 내용 |
|---|---|
| `scripts/ananta_sheet_connector_check.py` | ananta_missions 연결 계약 어댑터·체커 (`--selftest` · `--input` · `--json`) |
| `scripts/cms_cache_log_audit.py` | CmsResult → JSONL 운영 로그 변환·검증·경보 (`--input` · `--json` · `--strict` · `--selftest`) |
| `scripts/rls_policy_audit.py` | `supabase/schema.sql` 정적 RLS 감사 (`--path` · `--json`) |
| `tests/127a/test_127a_connector_logs_and_rls.py` | 44 tests — 커넥터 계약 · 로그 감사 · RLS 재검증 · 문서 |
| `docs/127a-ananta-sheet-cache-logs-and-rls.md` | 이 문서 |

`scripts/validate_ananta_missions_sheet.py` · `data/schemas/ananta-missions.schema.json` · `scripts/cms_cache_sim.py` · `supabase/schema.sql` · `tests/120a` · `tests/122a` · `tests/113a` 는 **무수정**.

### 6.2 충돌 0

- 열린 PR #231(126-A)은 `docs/126a-post-release-integrity-gate.md` 1개만 추가 — 이 작업 파일과 파일 교집합 0 → **충돌 0**.
- 새 파일 5개 모두 저장소 내 기존 파일과 경로가 겹치지 않는다. `scripts/` 에서 `supabase`/`postgres` 단어를 쓰지 않아 113-A 저장소 스냅샷 가드(`tests/113a/test_113a_migration_map.py` 134 passed · 0 failed)도 그대로 통과.

### 6.3 로컬 검증

| 명령 | 결과 |
|---|---|
| `python3 scripts/ananta_sheet_connector_check.py --selftest` | OK — 4형식 · published 1/draft 2 · slug 중복 차단 · 공식 호스트 차단 · `not_connected_mock_contract_only` |
| `python3 scripts/cms_cache_log_audit.py --selftest` | OK — mixed 21레코드(hit 9/refresh 5/stale 5/cold 2) · 연속 실패 3 · critical 3종 · healthy 12레코드 경보 0 |
| `python3 scripts/rls_policy_audit.py` | 테이블 2 · 검사 29 · 소견 0 (high 0 · warning 0) · sha256 `d0f75e611f73…` · OK |
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | 모든 스크립트 동작 확인 |
| `python3 -m pytest tests/127a tests/122a tests/120a` | **149 passed · 2 skipped** (pglast 미설치 선택 검사 2건 skip; build 후 dist 존재로 120a 검색 시뮬레이션 1건이 pass 로 전환) — 기준선 build 전 `tests/122a tests/120a` 104 passed · 3 skipped → build 후 105 passed · 2 skipped |
| `python3 tests/113a/test_113a_migration_map.py` | 134 passed · 0 failed · 1 skipped(build 전) / **141 passed · 0 failed**(build 후) — 저장소 스냅샷 가드 유지 |

---

## 7. 실연결을 위해 남은 것 (사용자 준비 사항 · 이름만)

1. `ananta_missions` 탭이 있는 스프레드시트를 만들고 18열 헤더를 `sheet_order` 순서로 둔다.
2. 서비스 계정을 발급해 시트를 **보기 전용**으로 공유한다.
3. 비밀 저장소(또는 배포 시크릿)에 `NEXA_ANANTA_SHEET_ID` · `GOOGLE_SERVICE_ACCOUNT_EMAIL` · `GOOGLE_PRIVATE_KEY` 만 넣는다(값은 문서·로그·PR 에 남기지 않는다). 키 파일 방식이면 `GOOGLE_APPLICATION_CREDENTIALS` 하나로 대체.
4. 시트 응답(CSV/TSV/JSON)을 받아 `python3 scripts/ananta_sheet_connector_check.py --input FILE --json` 으로 계약을 확인한다.
5. 실제 DB 적용은 별도 승인 후 — `supabase/schema.sql` 적용 뒤 RLS 런타임(anon·authenticated 차단 · service_role INSERT)을 확인한다.

**미완(한계)**: 실제 시트 연결·빌드 연결(`wired_into_build: false`) · 실제 Postgres/Supabase 적용·런타임 검증 · 운영 로그 실수집(현재는 시뮬레이션 타임라인으로만 생성) · CRM 대시보드 연동.
