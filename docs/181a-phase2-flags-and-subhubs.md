# 181-A — 2단계(UGC·LFG) Feature Flag 안전 토글 · 서브 허브 신선도 감시 · 성장 추이 SQL

- **작성**: 2026-12-27 (KST) · Pickle `181-A` (지시서 181차 · Issue #32)
- **기준 `source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`
- **Draft PR 브랜치**: `feat/181a-phase2-flags-and-subhubs` (병합·운영 배포 없음)

## 0. 산출물 (이 5개 파일만 신규 — 그 외 파일 수정 0)

| 파일 | 내용 |
|---|---|
| `scripts/toggle_phase2_flags.py` | 1차 KPI 판정 JSON → `ugc_enabled_games` / `lfg_enabled_games` 안전 토글 CLI (기본 dry-run) |
| `scripts/check_subhubs_freshness.py` | 서브 허브 3종(포켓몬 챔피언스 · 아크 레이더스 · ANANTA) 신선도 · 공식 출처 · 쿠폰 D-day 점검 (JSON/마크다운) |
| `nextjs-app/supabase/analytics_growth_trend.sql` | 주간 UV/PV 증감률 · 유입경로별 전환(검색 실행률) · 0건 검색어 해소율 — 읽기 전용 SELECT 4문 |
| `docs/181a-phase2-flags-and-subhubs.md` | 이 문서(사용법 · 경계값 차단 규칙 · 실측 신선도 · SQL 스키마 주석) |
| `tests/181a/test_181a_phase2_and_subhubs.py` | 위 산출물 회귀 테스트 (unittest/pytest) |
| `tests/181a/patches/149a_allow_181a_analytics_growth_trend.patch` | `tests/149a` 의 `nextjs-app/*.sql` 허용 목록에 새 SQL 1줄 추가 패치 (`tests/149a` 는 181-A 독점 수정 허용 영역 밖이라 직접 고치지 않음 · `git apply` 로 적용) |

---

## 1. `scripts/toggle_phase2_flags.py` — 2단계(UGC·LFG) 허용 목록 안전 토글

1차 KPI 판정 리포트(`--kpi-json`)를 읽어, **1차 KPI 를 통과한 게임만** 2단계 선택 오픈 Flag 허용 목록
`ugc_enabled_games` · `lfg_enabled_games` 에 반영하는 운영 CLI 다.

### 1.1 1차 KPI 임계치와 경계값 (143-A `evaluate_kpi_gate.py` · 150-A `feature-flags.ts` 와 동일)

| KPI | 임계 | 경계 처리 |
|---|---|---|
| 첫 검색 브라우저 | `>= 200` | **199 FAIL · 200 PASS** (Decimal 비교 · 반올림 없음) |
| 14일 KST 재검색률 | `>= 15.0%` | **14.9 FAIL · 15.0 PASS** |

- 측정값 없음 · 비수치 · NaN/Inf · 비율 0~100 밖 → `PENDING_DATA`(차단). 값 없이 `PASS` 라고만 적힌 리포트도 `PENDING_DATA`.
- 리포트의 `decision` 문자열만 믿지 않고 **수치를 임계치로 다시 계산해 더 보수적인 쪽**을 쓴다
  (예: 수치 250/20.0 이어도 리포트 `decision=FAIL` 이면 FAIL).

### 1.2 경계값 · 차단 규칙 (No bypass)

1. **1차 KPI PASS 게임만 허용 목록에 들어간다.** FAIL · PENDING_DATA · 리포트에 없는 게임 · 알 수 없는 slug 는
   어떤 목록에도 못 들어간다.
2. **미통과 게임 강제 활성화 시도 → `exit 3`** — `--enable-ugc` / `--enable-lfg` 에 그런 게임이 있으면 작업 전체를
   차단하고 **어떤 파일도 쓰지 않는다**(`--apply` 를 함께 줬어도 쓰지 않는다). `blocked[]` 에
   `kpi_fail` · `kpi_pending_data` · `not_in_report` 사유와 `blocking_reasons` 가 남는다.
   `--force` 같은 우회 옵션은 없다(argparse 미지원 = `exit 2`).
3. **1단계 수익화 플래그는 0% · 비활성 강제 유지** — `phase1_monetization_enabled=false`, `phase1_monetization_pct=0`.
   - 설정 파일에 0/false 가 아닌 수익화 값이 있으면(예: `phase1_monetization_pct: 25` · `phase1_monetization_enabled: true` ·
     중첩 `phase1_monetization: {enabled: true, rollout_pct: 50}`) → **`exit 4` 차단**, 파일 쓰지 않음.
   - `--monetization-pct 10` · `--enable-monetization` 같은 CLI 시도도 **`exit 4` 차단** (`--monetization-pct 0` 은 허용).
   - 정상 적용 시에도 기록되는 설정은 항상 `enabled=false · rollout_pct=0` 으로 정규화된다.
4. **현재 목록 정리(fail closed)** — 설정의 현재 목록에 1차 KPI PASS 가 아닌 게임이 남아 있으면 다음 목록에서 뺀다
   (`removed_not_pass`). 결과가 비면 킬 스위치(`[]`, 값 `""`)다. `--clear` 는 명시적 킬 스위치다.
5. **기본은 dry-run** — `--apply` 와 `--config <파일>` 을 함께 줘야만 그 설정 파일 **하나만** 원자적으로(임시 파일 → 교체)
   갱신한다. `--apply` 만 주면 `exit 2`. `--dry-run` 과 `--apply` 는 동시 지정 불가(`exit 2`).
6. 게임 slug 는 `^[a-z0-9]+(?:-[a-z0-9]+)*$` 만 허용(위반 시 `exit 2`), 중복 제거 · 정렬.

### 1.3 종료 코드

| 코드 | 의미 |
|---:|---|
| 0 | 정상 (dry-run 포함) |
| 2 | 입력 오류 (KPI JSON 없음/파싱 실패 · 잘못된 slug · `--apply` 에 `--config` 없음 등) |
| 3 | 1차 KPI 미통과 게임 **강제 활성화 차단** — exit 3 · 종료 코드 3 |
| 4 | **1단계 수익화 플래그(0% 비활성) 위반 차단** — exit 4 · 종료 코드 4 |
| 1 | 설정 파일 쓰기 실패 |

### 1.4 입력 리포트 `--kpi-json` (여러 형태 지원)

- A. 143-A `evaluate_kpi_gate.py --format json` (지시서 별칭 `evaluate_phase1_kpi.py`) 형태:

```json
{"report_date": "2026-12-27", "schema": "nexa-kpi-gate-report",
 "games": {"tft": {"decision": "PASS",
                   "kpis": {"first_search_browsers": {"value": 210, "decision": "PASS"},
                            "research_rate_14d_pct": {"value": 15.0, "decision": "PASS"}}}}}
```

- B. 수치 요약: `{"games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}` — 같은 임계치로 이 CLI 가 판정.
- C. `games` 가 목록(`[{"slug": "tft", ...}]`)이거나 slug→객체 맵만 있는 형태도 지원. 키 별칭(`firstSearchBrowsers`,
  `researched_rate_14d_pct` 등)도 정규화한다.
- `--kpi-json -` 이면 표준 입력:

```bash
python3 scripts/evaluate_kpi_gate.py --format json \
  | python3 scripts/toggle_phase2_flags.py --kpi-json -
```

### 1.5 `--config` 설정 파일 형식 (운영자용 Flag 매니페스트)

```json
{
  "schema": "nexa-phase2-flags",
  "schema_version": "1.0.0",
  "ugc_enabled_games": ["tft"],
  "lfg_enabled_games": ["tft"],
  "phase1_monetization_enabled": false,
  "phase1_monetization_pct": 0
}
```

- `ugc_enabled_games` / `lfg_enabled_games` 는 배열 또는 쉼표 문자열(`"tft,lol"`)을 읽고 항상 정렬된 배열로 쓴다.
  파일이 없으면 빈 목록(`[]`)에서 시작한다.
- **런타임 참고(정직 표기)**: 이 `source` 의 `nextjs-app/src/lib/feature-flags.ts` 는 서버 전용 환경변수
  `ugc_enabled_games`(쉼표 구분 slug) 만 읽는다. `lfg_enabled_games` 는 2단계 LFG 허용 목록 이름으로 이 CLI 가
  함께 관리하는 Flag 매니페스트 키이며, 현재 `source` 의 런타임 코드에서 이 이름을 읽는 곳은 아직 없다(181-B 계약 예정).
  배포 환경변수에는 `ugc_enabled_games` 값을 그대로 복사한다. 환경변수를 빈 문자열로 두면 `[]`(킬 스위치)다.

### 1.6 사용 예

```bash
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json                          # dry-run(전체 PASS)
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --config flags.json      # dry-run + 현재 목록 대조
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --enable-ugc tft,lol     # 요청 목록(미통과면 exit 3)
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --flags ugc              # ugc 만 갱신
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --disable-ugc lol
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --clear                  # 킬 스위치
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --apply --config flags.json
python3 scripts/toggle_phase2_flags.py --kpi-json kpi.json --json                   # JSON 출력
```

출력 JSON 주요 필드: `status`(`ok` | `blocked` | `blocked_monetization`) · `dry_run` · `applied` · `eligible[]` ·
`blocked[]` · `phase1_monetization{enabled:false, rollout_pct:0, forced:true, violations[]}` ·
`ugc_enabled_games{previous,next,value,changed,action,removed_not_pass}` · `lfg_enabled_games{...}` ·
`next_config` · `written}` · `games_report{slug:{decision,eligible,kpis,blocking_reasons}}`.

---

## 2. `scripts/check_subhubs_freshness.py` — 서브 허브 3종 신선도 · 공식 출처 · 쿠폰 D-day

### 2.1 읽는 실제 저장소 파일 (네트워크 요청 0 · 추측 값 0)

| 파일 | 읽는 값 |
|---|---|
| `site/extra/pokemon/index.html` | 인라인 JSON `#pkm-data` 의 `meta.official`(확인 시각) · `sources[][2]`(출처 URL) · 공식 링크 |
| `site/extra/arc-raiders/index.html` | 허브 존재 확인 · 공식 링크(href) |
| `site/extra/ananta/index.html` | 허브 존재 확인 · 공식 링크(href) |
| `data/apps.json` | `apps.<slug>.updated` / `pending_apps.ananta.updated` — **허브 갱신일** (072-F 와 같은 의미) |
| `data/patch-pipeline.json` | `games.arc-raiders.checked_at` · `source_url` · `stale_after_days` |
| `data/games/arc-raiders/loadout-compare-v2.json` | `patch_checked_at` |
| `data/games/ananta/*.json` | `updated_at` · `official_links[]`(공식 사이트) |
| `site/static/js/nexa-shared-data.js` | 리딤 코드(쿠폰) SSOT `ACTIVE`/`EXPIRED` · `GAMES` — 111-A `coupon_audit.py` 와 같은 원본 |

- 공식 출처 URL 은 **공식 도메인만** 채택한다: `pokemon-home.com` · `pokemonkorea.co.kr` · `pokemon.com` /
  `arcraiders.com` · `embark.games` / `anantagame.com`. 제3자 매체 URL 은 공식 출처로 세지 않는다.
- 대표 데이터 확인일 우선순위: `data/apps.json updated` → `data/patch-pipeline.json checked_at` →
  허브 인라인 기준일 → `data/games/*.json updated_at`. 근거 날짜가 서로 다르면 `SF10` 경고를 남긴다.
- 신선도: `age = 기준일(KST) − 확인일`. `age > 14` → `stale`, `age >= 14−7(7)` → `due_soon`, 그 외 `fresh`.
- 쿠폰 D-day: `D-day = 만료일(KST) − 기준일`. `0 <= D-day <= 7` → `expiring`, `D-day < 0` → `expired`, 그 외 `ok`.
  **활성 쿠폰 레코드가 없으면 추측하지 않고 `null` + `status: "unverified"`** 로 표기한다.
- 미확인 값은 모든 필드에서 `value: null` + `status: "unverified"` 규칙을 따른다.

### 2.2 점검 규칙 (findings)

| 규칙 | 수준 | 내용 |
|---|---|---|
| SF1 | error | 허브 HTML 없음/읽기 실패 |
| SF2 | warn | 데이터 확인일 미확인 → `null` + `unverified` |
| SF3 | warn | 공식 출처 URL 미확인 → `null` + `unverified` |
| SF4 | warn | 쿠폰 만료일 미확인 → `null` + `unverified` |
| SF5 | warn | 확인일 경과 `> 14일` → `stale` |
| SF6 | warn | 확인일 경과 `>= 7일` → `due_soon`(14일 경계 임박) |
| SF7 | warn | 확인일이 기준일보다 미래 |
| SF8 | warn | 활성 쿠폰 만료 임박 `0 <= D-day <= 7` |
| SF9 | warn | 활성 쿠폰 만료(`D-day < 0`) — ACTIVE 목록 정리 필요 |
| SF10 | warn | 확인일 근거 날짜가 서로 다름(conflict) |
| SF11 | warn | 허브 인라인 JSON 블록을 읽지 못함 |
| SF12 | warn | `data/apps.json` · `data/patch-pipeline.json` 읽기 실패 |
| SF13 | info | 쿠폰 코드가 `s=reported`(제보·미확인) — '미검증' 분류 유지 |

### 2.3 CLI · 종료 코드

```bash
python3 scripts/check_subhubs_freshness.py                       # 요약 텍스트
python3 scripts/check_subhubs_freshness.py --json                # JSON 하나만
python3 scripts/check_subhubs_freshness.py --markdown            # 마크다운 리포트
python3 scripts/check_subhubs_freshness.py --as-of 2026-12-27    # 기준일(KST) 지정
python3 scripts/check_subhubs_freshness.py --as-of 2026-12-31 --json
python3 scripts/check_subhubs_freshness.py --strict              # 오류/경고 있으면 exit 2
```

- `--json` 과 `--markdown` 은 서로 배타. `--root <dir>` 는 테스트용 저장소 루트 대체.
- 종료 코드: `0` 정상(리포트 전용 · 경고가 있어도 0) · `2` 입력 오류 또는 `--strict` 에서 오류/경고 존재.

### 2.4 실측 신선도 결과 (2026-12-27 KST · `source d6fb7c82` 파일 기준)

| 서브 허브 | 데이터 확인일 (근거) | 경과 / 임계 | 상태 | 공식 출처 URL | 쿠폰 만료일 | D-day | 쿠폰 상태 |
|---|---|---:|---|---|---|---:|---|
| 포켓몬 챔피언스 (`pokemon`) | **2026-12-15** (`data/apps.json#apps.pokemon.updated` · 허브 인라인 `pkm-data.meta.official` "2026-12-15 20:09 KST" 일치) | 12 / 14일 | **due_soon** (경계까지 2일) | `https://champions-news.pokemon-home.com/ko/page/878.html` | **2026-12-31** | **D-4** | **expiring** — 코드 `10M1NTRNR` (s=reported → 미검증 분류 유지) |
| 아크 레이더스 (`arc-raiders`) | **2026-12-22** (`data/apps.json#apps.arc-raiders.updated` = `data/patch-pipeline.json checked_at` = `loadout-compare-v2.json patch_checked_at`) | 5 / 14일 | **fresh** | `https://arcraiders.com/news/store-update-2-11-0` | `null` | — | **unverified** (활성 쿠폰 레코드 없음 · 추측 금지) |
| ANANTA (`ananta`) | **2026-12-26** (`data/apps.json#pending_apps.ananta.updated`) | 1 / 14일 | **fresh** | `https://www.anantagame.com/` | `null` | — | **unverified** (활성 쿠폰 레코드 없음 · 추측 금지) |

- 요약: `states` fresh 2 · due_soon 1 · stale 0 / `coupons` expiring 1 · unverified 2 / 필드 verified 7 · unverified 2.
- 발견(경고 5 · 참고 1):
  - `SF6` 포켓몬 챔피언스 — 확인일 2026-12-15 경과 12일, 14일 경계까지 2일(`due_soon`).
  - `SF8` 포켓몬 챔피언스 — 쿠폰 `10M1NTRNR` 만료 **2026-12-31 · D-4** (`expiring`).
  - `SF13`(info) 포켓몬 챔피언스 — `10M1NTRNR` 은 `s=reported`(제보·미확인)로 **'미검증' 분류 유지**(공식 승격 금지, 117-A·118-A 규칙).
  - `SF4` 아크 레이더스 · ANANTA — `site/static/js/nexa-shared-data.js` ACTIVE 에 해당 게임 쿠폰 레코드가 없어 만료일 `null` · `unverified`.
  - `SF10` ANANTA — 앱 메타 `2026-12-26` 과 데이터 파일(`home.json 2026-12-15` · `game_meta.json` 등 `2026-12-03`)의 근거 날짜가 서로 다름.
- `--strict` 기준일 2026-12-27: 경고가 있으므로 **exit 2** (위 항목을 해소·갱신하면 0).
- `--as-of` D-day 경계 실측(포켓몬 쿠폰 2026-12-31):

| `--as-of` | D-day | 쿠폰 상태 | 포켓몬 경과일 | 신선도 상태 |
|---|---:|---|---:|---|
| 2026-12-27 | 4 | expiring | 12 | due_soon |
| 2026-12-29 | 2 | expiring | 14 | due_soon (`age == 14` 은 아직 stale 아님) |
| 2026-12-30 | 1 | expiring | 15 | stale (`age > 14`) |
| 2026-12-31 | 0 | expiring (당일 만료) | 16 | stale |
| 2027-01-01 | -1 | expired | 17 | stale |

---

## 3. `nextjs-app/supabase/analytics_growth_trend.sql` — 성장 추이 비교 (읽기 전용 SELECT 4문)

### 3.1 리포트 구성 (파라미터 `$1` = 기준일 `D`, KST 달력일)

| # | 리포트 | 창 · 정의 |
|---|---|---|
| ① | **전주 대비 UV/PV 증감률** | 이번 주 `[D-6, D]` vs 전주 `[D-13, D-7]` (7 KST 일씩, `is_test=false`) · `pv_change_pct` · `uv_change_pct` · 전주 0 이면 `null` |
| ②-a | **유입경로별 전환(검색 실행률)** | 14일 KST 창 `[D-13, D]` · 채널 8종 고정 행(g `google`·`naver`·`dcinside`·`arca_live`·`direct`·`utm`·`internal`·`other`) · `page_views` · `unique_browsers` · `pv_share_pct` · **`search_execution_rate_pct` = NULL + `conversion_status='unavailable_schema'`** |
| ②-b | 사이트 전체 검색 실행 밀도(참고) | 같은 14일 창 · `search_events_per_100_page_views` · `zero_result_rate_pct` — 채널 귀속 아님(전환율 대체 아님) |
| ③ | **0건 검색어 해소율** | 기준일 전 7일 `[D-7, D)` vs 후 7일 `[D, D+7)` · `before_zero_rate_pct` · `after_zero_rate_pct` · `zero_rate_change_pp`(pp 변화) · `zero_query_resolution_rate_pct`(전 창 0건 검색어 중 후 창에서 `results>=1` 을 얻은 비율) |

- 공통 제외: `is_test = true`, `search_events.results < 0`(unknown). `query_norm` PII 마스킹은 151-A `analytics_daily_ops.sql` ④ 와 같은 규칙.
- 실행: Supabase SQL Editor 처럼 `$1` 바인딩이 없으면 `$1::date` 를 `date '2026-12-27'` 같은 리터럴로 바꿔 실행한다.

### 3.2 스키마 주석 (실제 `nextjs-app/supabase/migrations/**` 확인 결과 — source `d6fb7c82`)

source 에 있는 마이그레이션은 `001_init_production.sql` · `003_lfg_and_profiles.sql` · `004_lfg_realtime_and_manner.sql` ·
`005_gamer_identity_cards.sql` 네 개다. 이 파일이 읽는 원천 테이블은 001 의 두 개뿐이다.

| 테이블 | 실제 컬럼 (001) | 이 SQL 에서 읽는 컬럼 |
|---|---|---|
| `public.page_views` | `id`, `created_at`, `browser_id`, `path`, `referrer_host`, `utm_source`, `utm_medium`, `utm_campaign`, `lang`, `is_test` | `created_at`, `browser_id`, `referrer_host`, `utm_source`, `utm_medium`, `is_test` |
| `public.search_events` | `id`, `created_at`, `session_id`, `query_norm`, `results`, `lang`, `is_test` | `created_at`, `session_id`, `query_norm`, `results`, `is_test` |

**스키마에 없는 컬럼 — 추정하지 않고 NULL + 주석으로 정직 표기**

| 없는 값 | 관련 마이그레이션 | 이 SQL 의 표기 |
|---|---|---|
| 채널별 검색 실행 수 · 채널별 검색 실행률 | `search_events` 에 `channel`·`referrer_host`·`path` 컬럼이 **없다**(001~005 전부) · `page_views.browser_id`(방문 브라우저 UUID)와 `search_events.session_id`(30분 anchor 세션 UUID)는 서로 다른 익명 UUID 라 조인 불가 | ②-a `null::bigint as search_events_attributed` · `null::numeric as search_execution_rate_pct` · `'unavailable_schema'::text as conversion_status` — 사이트 전체 검색 이벤트를 채널 수로 비례 배분하는 추정은 하지 않는다 |
| `device_class`(기기 분류) | 006 `006_analytics_dimensions.sql` 은 **열린 Draft PR #316 에만 있고 source 에 없다**(`add column if not exists device_class` 미반영) | ②-a `null::text as device_class` |
| `game_slug`(게임별 분해) | 같음 — 006 Draft PR #316 에만 있음(source 마이그레이션에 없음) | ③ `null::text as game_slug` + 주석 "게임별 분해 불가" |

- `search_events` 의 `session_id` 와 `page_views` 의 `browser_id` 는 서로 비교·조인하지 않는다(②-b 도 각각 별도 값으로만 표기).
- 006 이 `source` 에 합류하면 ②-a · ③ 의 NULL 자리를 그 컬럼으로 채울 수 있다 — 지금은 추정 금지 원칙에 따라 NULL 이다.

### 3.3 구문 검증

- `pglast.parse_sql` 결과 **4개 문장 전부 `SelectStmt`** (`intoClause` 없음 = `SELECT INTO` 아님).
- 주석을 제거한 SQL 텍스트에서 `INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE` 검출 **0건**.
- SQL 이 참조하는 `e.<col>` 은 모두 001 마이그레이션에 실제로 있는 컬럼이다(없는 컬럼 참조 0 — 테스트가 자동 대조).

---

## 4. 회귀 테스트 `tests/181a/test_181a_phase2_and_subhubs.py`

```bash
python3 -m pytest tests/181a/ -v
```

- `toggle_phase2_flags.py`: 경계값 **199/200 · 14.9/15.0** · 보수적 재계산(리포트 FAIL 우선 · 값 없는 PASS → PENDING_DATA) ·
  미통과 게임 강제 활성화 차단(**exit 3**, `--apply` 여도 미기록) · PENDING_DATA/미보고 게임 차단 · **1단계 수익화 플래그 차단(exit 4)** ·
  `--monetization-pct 0` 허용 · **dry-run 기본** · `--apply --config` 시 그 파일 하나만 갱신 · 현재 목록의 비-PASS 게임 제거 ·
  킬 스위치(`--clear`) · `--flags ugc` · `--disable-ugc` · stdin(`-`) · 잘못된 입력 exit 2 · `--force` 우회 옵션 없음(exit 2).
- `check_subhubs_freshness.py`: **실제 저장소 스모크**(3종 · 2026-12-27 값) · `--as-of` D-day/경과일 경계(12-27·12-29·12-30·12-31·2027-01-01) ·
  미확인 값 `null` + `status: "unverified"` · `--markdown` · `--strict` 종료 코드(실저장소 2 · 깨끗한 픽스처 0 · 만료/stale 픽스처 2) ·
  파일이 없는 픽스처에서 SF1/SF2/SF4 검출 · 잘못된 `--as-of` exit 2.
- `analytics_growth_trend.sql`: `pglast` 전 문장 SelectStmt(읽기 전용 · `SELECT INTO` 없음) · 변이 키워드 0 ·
  필수 리포트 열 · 001 스키마 실제 컬럼만 참조 · 없는 컬럼 `null::text/numeric` + 주석 표기 · 006 미반영 확인.
- 산출물: 필수 파일 존재 · 문서 토큰(사용법·경계값·실측 결과·SQL 스키마 주석) · 평문 비밀값 0.

---

## 5. 검증 기록 (로컬 · source `d6fb7c82` 기준)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 (빌드 성공) — 빌드 후 `dist/**` 는 HEAD 로 복원 |
| `python3 scripts/check_build.py` | `콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0` |
| `python3 tests/run_js_tests.py` | rc 0 — `모든 스크립트 동작 확인` |
| `python3 -m pytest tests/181a/ -q` | **40 passed** |

## 6. 한계 · 남은 일 (정직 표기)

- 이 SQL 은 **읽기 전용 리포트**이며 실제 운영 Supabase DB 에 적용·실행하지 않았다(Draft PR 단계).
- 서브 허브 쿠폰은 리딤 코드가 정의된 게임(포켓몬 챔피언스)만 데이터가 있고, 아크 레이더스 · ANANTA 는 쿠폰 레코드가
  없어 `null` · `unverified` 로 남는다. 새 쿠폰이 SSOT(`site/static/js/nexa-shared-data.js`)에 등록되면 자동으로 잡힌다.
- 기존 `tests/149a/test_149a_nextjs_backend.py` 의 `nextjs-app/*.sql` 정확 목록 검사는 새 SQL 파일 이름을 하드코딩해 두어, 이 PR 만으로는 그 1건이 실패한다.
  `tests/149a` 는 181-A 독점 수정 허용 영역 밖이라 고치지 않고 1줄 패치(`tests/181a/patches/149a_allow_181a_analytics_growth_trend.patch`)로 함께 제출한다 —
  병합 시 `git apply tests/181a/patches/149a_allow_181a_analytics_growth_trend.patch` 를 적용하면 된다.
- 181-A 는 Draft PR 제출까지만 한다 — 병합 · 운영 배포 · `gh pr close` 없음.
