# 161-A — Day 1~14 실트래픽 운영 자동화 (0건 검색어→시트 초안 · 주간 KPI 리포트)

> - **저장소**: `GoldMir-95/goldmir-95.github.io` · base `source`
> - **산출물**: `scripts/export_zero_query_drafts.py` · `scripts/weekly_kpi_digest.py` · `tests/161a/test_161a_ops_automation.py` · 이 문서
> - **초안 전용 · 읽기 전용** — 자동 공개·자동 병합·시트 쓰기·운영 배포 없음 (`auto_publish=false`)

매주 실서비스 운영 분석(Supabase `analytics_day1.sql` 5종 리포트)에서 나온 결과를 받아 두 가지를 자동화한다.

| 번호 | 스크립트 | 입력 | 출력 |
|---:|---|---|---|
| 1 | `scripts/export_zero_query_drafts.py` | `4_zero_result_queries` 결과 CSV/JSON (+ 기존 시트 slug 목록) | Google Sheets `missions` **10열 붙여넣기용 TSV**(`status=draft` 강제) + 요약 리포트 JSON |
| 2 | `scripts/weekly_kpi_digest.py` | `search_events` · `page_views` 이벤트 CSV/JSON | **주간 KPI 마크다운 리포트** (게임별 첫 검색 브라우저 · 14일 KST 재검색률 · 유입경로 비중 · 2단계(UGC/LFG) 판정) |

---

## 1. `export_zero_query_drafts.py` — 0건 검색어 → `missions` 10열 `draft` 초안

### 1.1 실행

```bash
# 1) Supabase SQL Editor 에서 analytics_day1.sql 실행 → 4_zero_result_queries 행을 CSV 또는 JSON 으로 저장
# 2) 기존 시트의 slug 열을 텍스트/csv/json 으로 저장 (선택)
python3 scripts/export_zero_query_drafts.py \
    --input zero_result_queries.json \
    --existing-slugs existing_slugs.txt \
    --output reports/161a-zero-query-drafts.tsv \
    --report reports/161a-zero-query-drafts-report.json \
    --as-of 2026-12-27T16:00:00+09:00 --strict
```

| 옵션 | 설명 |
|---|---|
| `--input PATH` | 0건 검색어 CSV/JSON (필수). `analytics_day1.sql` 의 `section,row_no,data` 3열 내보내기와 평탄화 행 모두 지원 |
| `--format auto\|json\|csv` | 입력 형식 (기본 `auto` — 확장자로 판단) |
| `--existing-slugs PATH` | 기존 시트 slug 목록 — txt(줄바꿈) · csv/tsv(`slug` 열) · json(배열/`slugs`/행) · 쉼표 목록 |
| `--output PATH` | 출력 TSV 경로. 없으면 표준출력 |
| `--report PATH` | 요약 리포트 JSON 경로 (PII 원문 미포함) |
| `--as-of ISO` | 기준 시각(KST). 초안 `verified_at` = 이 날짜(초안 생성일) |
| `--pii-mode exclude\|mask` | `exclude`(기본 — PII 행 제외) / `mask`(PII 구간만 `[PII:<kind>]` 로 치환 후 유지) |
| `--limit N` | 초안 최대 행 수 (선택) |
| `--strict` | 검증·가드레일 위반 시 exit 1 (기본도 위반이 있으면 exit 1) |

### 1.2 `missions` 10열 규격 (단일 출처 = `scripts/validate_missions_sheet.py` `SHEET_COLUMNS` · `nextjs-app/src/lib/sheets.ts` `BASE_SHEET_COLUMNS`)

| # | 열 | 초안 값 |
|---:|---|---|
| 1 | `status` | **항상 `draft`** (입력 `status` 무시 · `published`/`live`/`released` 금지) |
| 2 | `slug` | `zero-draft-<hub\|query>-<sha1(term_key)[:8]>` · `^[a-z0-9]+(-[a-z0-9]+)*$` · 기존 시트 slug 와 중복이면 제외 |
| 3 | `title` | `"<검색어> 가이드"` |
| 4 | `aliases` | 검색어 원문(+ 입력에 aliases 가 있으면 PII 없는 것만) · `\|` 구분 |
| 5 | `next_action` | `공식 출처 확인 후 초안 작성·검토 (자동 생성 draft)` |
| 6 | `location_or_requirement` | `미정 — 공식 출처 확인 필요` (입력에 있으면 그 값) |
| 7 | `steps` | 검토 안내 3줄 (공식 출처 확인 → 확인된 내용만 작성 → 사람 검토 후 published) · 실제 줄바꿈 |
| 8 | `game_version` | `미정` (입력에 있으면 그 값) |
| 9 | `verified_at` | 초안 생성일 `YYYY-MM-DD` (KST) — **실제 검증일 아님**, 검증 후 사람이 갱신 |
| 10 | `source_url` | 입력에 유효한 http(s) URL 이 있을 때만 (없으면 빈 셀) |

- 셀 직렬화는 `validate_missions_sheet.to_sheet_row()` 를 그대로 재사용 — `aliases` `|` · `steps` 실제 줄바꿈,
  TSV 는 RFC 4180(csv writer · 탭 구분 · 줄바꿈 든 셀은 큰따옴표)로 `docs/templates/150a-missions-sheet-10col.tsv` 와 같은 규격.
- **가짜 사실 0** — 공식 출처로 확인되지 않은 수치·날짜·버전을 채우지 않는다.
- ⚠️ 149-A 시트 어댑터는 `category`(확장 3열 `M:O`)를 필수로 본다. 붙여넣을 때는 `A1:J…` 10열을 먼저 넣고 `M` 열
  `category` 를 채워야 한다(`docs/150a-launch-runbook.md` §2.2). `status=draft` 행은 공개 목록에서 조용히 제외된다.

### 1.3 PII 35+ 패턴 재필터링

- 기본 8패턴(`scripts/search_pii_guard.py`: email · url · phone · phone_kr · phone_kr_rep · rrn · card · long_id)을
  그대로 재사용하고, 이 스크립트의 **확장 53패턴**을 더해 **총 61패턴**으로 다시 검사한다(`PII_PATTERN_COUNT = 61`).
- 확장 카테고리: 이메일 변형(3) · 전화번호(6) · 주민/외국인등록번호·여권·운전면허·SSN(5) · 카드·계좌(9) ·
  URL·URL 토큰(6) · IP v4/v6·MAC(6) · API 키·비밀 토큰(13) · 생년월일(5).
- 검사 순서는 129-A·135-A 와 같다 — 공백 정규화 → **80자 절단 전 원문 전체**에 PII 검사 → 통과한 검색어만 80자 절단.
- PII 검출 시 기본은 **제외**하고 원문은 어떤 출력에도 남기지 않는다(리포트에는 `by_kind`·`by_pattern` 건수와
  마스킹 토큰 `[PII:<kind>]` 만). `--pii-mode mask` 는 PII 구간만 치환하고 남은 글자가 2자 이상일 때만 초안으로 남긴다.
- 과차단 0 대조군: `실버 팰리스`, `ㅅㅂㅍㄹㅅ`, `10M1NTRNR`, `LoL 26.24`, `TFT 19.2`, `증강3택`, `원신 7.3`,
  `활력240`, `2026-12-25`, `디아4 시즌10`, `스타레일 4.8` 등은 통과한다.

### 1.4 입력 필드 별칭

| 의미 | 허용 필드 |
|---|---|
| 검색어 | `query_norm` · `query_safe` · `query` · `term` · `search_term` · `keyword` |
| 0건 건수 | `zero_results` · `zero_count` · `zero_result_count` · `zeros` · `empty_count` (없으면 1) |
| 보조 | `n` · `zero_rate_pct` · `last_kst` · `zero_then_researched` · `hub` · `game` · `is_test` · `status` · `rank` |

`{"section":"4_zero_result_queries","row_no":1,"data":{"query_norm":…,"zero_results":…}}` (JSON/CSV 모두) 형태면
`section` 이 0건 검색어가 아닌 행은 자동으로 건너뛴다.

### 1.5 요약 리포트 JSON (`--report`)

`schema` · `task` · `status=draft` · `auto_publish=false` · `columns`(10열) · `pii`(pattern_count · by_kind · by_pattern ·
masked_previews) · `summary`(draft_rows · excluded_pii · excluded_existing_slug · duplicates_merged …) · `drafts` · `guardrails` · `validation`.

---

## 2. `weekly_kpi_digest.py` — 주간 KPI 리포트

### 2.1 실행

```bash
python3 scripts/weekly_kpi_digest.py --input events.json --as-of 2026-12-27T16:00:00+09:00
python3 scripts/weekly_kpi_digest.py --input events.csv --out reports/161a-weekly-kpi.md
python3 scripts/weekly_kpi_digest.py --input events.json --format json --out reports/161a-weekly-kpi.json
```

| 옵션 | 설명 |
|---|---|
| `--input PATH` | 검색 이벤트(+페이지뷰) CSV/JSON (필수) |
| `--page-views PATH` | 페이지뷰를 따로 줄 때 (선택) |
| `--input-format auto\|json\|csv` | 입력 형식 (기본 `auto`) |
| `--as-of ISO` | 기준 시각(KST) — 기준일 D = 이 KST 날짜. 생략하면 지금 KST |
| `--games a,b` | 입력에 없는 게임도 `PENDING_DATA` 로 포함 (선택) |
| `--format markdown\|json` | 출력 형식 (기본 markdown) |
| `--out PATH` | 출력 파일 (없으면 표준출력) |

### 2.2 입력

- JSON: `{"search_events": [...], "page_views": [...]}` (별칭 `events` · `views`) 또는 두 종류가 섞인 행 배열
  (`event_type`/`type`/`kind` = `search` | `page_view`).
- CSV: `event_type`/`type`/`kind` 열로 구분하거나, 열 구성으로 자동 판별(`query_norm`·`results` → 검색 이벤트 /
  `referrer_host`·`utm_source`·`path` → 페이지뷰).
- 검색 이벤트: `id` · `created_at`(KST ISO 또는 `YYYY-MM-DD HH:MM:SS`, naive 는 KST) · `session_id` · `query_norm` ·
  `results` · `is_test` · `game`(게임 slug — 없으면 `unattributed`).
- 페이지뷰: `created_at` · `browser_id` · `referrer_host`(또는 `referrer` URL) · `utm_source` · `utm_medium` · `is_test`.

### 2.3 지표 규칙 (125-A·143-A·160-A `analytics_day1.sql` 과 같은 경계)

| 항목 | 규칙 |
|---|---|
| 측정 창 | `[D-13 00:00:00 KST, D+1 00:00:00 KST)` = 14 KST 달력일 (반열린) |
| KPI ① 첫 검색 브라우저 | 창 안 비테스트(`is_test=false`)·`query_norm` 있는 검색을 1건 이상 남긴 고유 `session_id` 수. **199 `NOT_MET` / 200 `MET`** · 창 안 이벤트 없음 → `PENDING_DATA` |
| KPI ② 14일 KST 재검색률 | 관찰 완료(`first_seen <= D-14`) 브라우저의 창 안 0건 이벤트 중 `[0건일+1일 00:00 KST, 0건일+15일 00:00 KST)` 안에 같은 `query_norm` 재검색(`results>=0` · 자기 제외)이 1건 이상 있는 비율. **당일(0일) 제외 · +1일 00:00 포함 · +14일 23:59:59 포함 · +15일 00:00 제외** · 관찰 미완료 0건 이벤트는 분모에서 분리 · `is_test=true` 제외 · `results<0` 제외 · 분모 0 → `PENDING_DATA` · **14.9% `NOT_MET` / 15.0% `MET`** (round half-up 2자리) |
| 유입경로 | `page_views` 창 안 · `is_test=false` · 판정 순서 `utm` → `direct` → `internal` → `google` → `naver` → `dcinside` → `arca_live` → `other` · 비중 = 채널 PV ÷ 전체 PV × 100 (round 2 · 분모 0 → null) |
| 2단계(UGC/LFG) | 두 KPI 모두 `MET` → **`READY`** · 하나라도 `NOT_MET` → **`HOLD`** · `NOT_MET` 없이 `PENDING_DATA` → **`PENDING_DATA`** |

- `READY` 는 오픈 **후보**일 뿐이다 — 실제 UGC/LFG 오픈은 운영 플래그(`feature_enabled`, 기본 닫힘)를 사람이 수동 전환한다.
- 게임별 귀속은 입력의 `game`/`game_slug`/`hub` 필드로만 한다(추측 귀속 없음). 게임 필드가 없으면 `unattributed`(게임 미지정).
- 리포트에는 검색어 원문을 출력하지 않는다(건수만).

### 2.4 마크다운 출력 4부

1. 게임별 첫 검색 브라우저 수 (KPI ①, `>= 200`)
2. 14일 KST 재검색률 (KPI ②, `>= 15.0%`) + 2.1 모수 분리·제외 건수(관찰 미완료 · unknown · `is_test` · PII 마스킹)
3. 유입경로 비중 (6채널 `google`·`naver`·`dcinside`·`arca_live`·`direct`·`utm` + `internal`·`other`)
4. 2단계(UGC/LFG) 오픈 가능 여부 판정 (게임별 `READY`/`HOLD`/`PENDING_DATA` + 사유)

---

## 3. 테스트

```bash
python3 -m pytest tests/161a/ -v
```

`tests/161a/test_161a_ops_automation.py` 가 다룬다:

- PII 35+ 패턴 수(61) · 카테고리 커버리지 · 차단/마스킹 · 정상 게임 검색어 과차단 0 · 리포트에 PII 원문 0
- `status=draft` 강제 · slug 정규화 · 기존 slug/중복 제거 · CSV/JSON 양쪽 입력 · `missions` 10열 헤더 일치
- KPI 경계: 당일(0일) / +1일 / +14일 / +15일 / 관찰 미완료 / `is_test` / `results<0`
- 임계치 경계: `199/200` · `14.9%/15.0%` · `200/15.0%` → `NOT_MET`/`HOLD` · `MET`/`READY` · `PENDING_DATA`

## 4. 한계

- 이 도구들은 로컬 파일만 읽는다 — Supabase·Google Sheets 에 직접 쓰지 않는다(TSV 를 사람이 붙여넣는다).
- 게임별 KPI 는 입력 이벤트의 `game` 필드가 있어야 분리된다(현 `search_events` 스키마에는 game 열이 없다 — 143-A 와 같은 전제).
- `analytics_day1.sql` 은 160-A(병렬 Draft PR) 산출물이다. 병합 전에는 같은 형태의 결과 파일을 직접 준비해야 한다.
- PII 확장 패턴은 정규식 기반이라 문맥 의미를 판단하지 못한다 — 과차단(예: 게임 버전 `1.2.3.4` 를 IP 로 봄) 가능성을
  알고, 제외 건수 리포트(`by_kind`·`by_pattern`)로 확인한다.
