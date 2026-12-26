# 143-A — 14일 KST 코호트 KPI 게이트 판정기 · 한줄 팁 UGC 스키마 · 방어 모듈

> 143-A · 2026-12-26 KST · Pickle (Issue #32)
> 기준 `source` `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` → 작업 브랜치 `feat/143a-kpi-evaluator-and-ugc-schema`
> 산출물: `scripts/evaluate_kpi_gate.py` · `supabase/migrations/143a_ugc_tips.sql` · `scripts/ugc_moderation_guard.py` · `tests/143a/test_143a_kpi_and_ugc.py` · 이 문서
> **제안 초안입니다. 실제 Supabase/Postgres 에 연결하지 않았고 실제 Postgres 실행은 미검증 상태(정적 SQL 검사 + SQLite 시뮬레이터만 수행)입니다. Draft PR 까지만 제출하며 병합·운영 배포하지 않습니다.**

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| 만든 것 (전부 신규 파일) | `scripts/evaluate_kpi_gate.py` · `supabase/migrations/143a_ugc_tips.sql` · `scripts/ugc_moderation_guard.py` · `docs/143a-kpi-gate-and-ugc-tips.md` · `tests/143a/test_143a_kpi_and_ugc.py` |
| KPI 게이트 판정 | 게임별 `PASS` / `FAIL` / `PENDING_DATA`. **기본 실행(실측 없음)은 14개 게임 전부 `PENDING_DATA`** — 가짜 실측 수치를 만들지 않는다 |
| 경계값 | `first_search_browsers` **199 FAIL / 200 PASS** · `research_rate_14d_pct` **14.9 FAIL / 15.0 PASS** (`>=`) |
| UGC 최소 스키마 | `public.game_tips` · `public.game_tip_votes` · `public.game_tip_features` — 중복 추천 방지 UNIQUE, 길이 120자·XSS·PII CHECK, `status IN ('pending','published','hidden','rejected')`, 기본 거부 RLS, `service_role` 전용 write, `feature_enabled` 기본 false |
| 방어 모듈 | 길이 120자 · XSS · PII · 금칙어 · 슬라이딩 윈도우 레이트 리밋 **분당 3 / 일당 10** (브라우저/IP 해시 키) |
| 검증 | `pytest tests/143a/` **138 passed** · `build.py --clean` ✅ · `check_build.py` 오류 0 · 경고 0 · `run_js_tests.py` ✅ |
| 미검증 | **실제 Postgres 실행·Supabase 적용·RLS 실제 동작·Edge Function 수집 경로** — 모두 별도 결정·승인 필요(§8) |
| 기존 파일 수정 | **0건** (신규 파일만 · `dist/**` 미커밋 · `site/`·`data/`·`scripts/build.py` 무수정) |

---

## 2. 배경과 범위

- 지시: 지시 보드 §4 143-A — "1차 검증 KPI(첫 검색 브라우저 200개 이상 / 14일 KST 재검색률 15% 이상) 코호트 판정 리포트 발행, 한줄 팁·추천 카운터(`helpful_count`) 최소 DB 스키마 및 레이트 리밋·금칙어 방어 구현".
- 현재 저장소는 정적 사이트로 DB·백엔드 연결이 없다. 116-A(`supabase/schema.sql`·`scripts/search_pii_guard.py`)와 125-A(`scripts/kpi_report_125a.py`)가 제안 단계로 만든 검색 로그 스키마·14일 KST 재검색률 레퍼런스를 그대로 재사용한다.
- 기존 파일과의 충돌을 피하려 **신규 파일만** 추가했다. `site/`, `data/`, `scripts/build.py`, `CHANGELOG.md`, `HANDOFF.md`, `dist/**` 는 수정·커밋하지 않는다.

---

## 3. `scripts/evaluate_kpi_gate.py` — KPI 게이트 판정기

### 3.1 KPI 정의 (125-A 템플릿·116-A와 동일)

| metric key | 라벨 | 임계치 | 연산자 | 단위 |
|---|---|---:|---|---|
| `first_search_browsers` | 첫 검색 브라우저 | 200 | `>=` | browsers |
| `research_rate_14d_pct` | 14일 KST 재검색률 | 15.0 | `>=` | percent |

- 측정 창 `[D-13 00:00:00 KST, D+1 00:00:00 KST)` (14개 KST 달력일·반열린 구간).
- 14일 KST 재검색률 규칙(관찰 완료 브라우저 `first_seen <= D-14`, 0건 이벤트의 `[zero_date+1일 00:00 KST, zero_date+15일 00:00 KST)` 같은 `query_norm` 재검색)은 `scripts/kpi_report_125a.py` 의 순수 함수를 그대로 호출한다.

### 3.2 판정 규칙

- 단일 KPI: 값 없음(null·누락·비수치·NaN·Inf) → `PENDING_DATA` · 임계치 이상(`>=`) → `PASS` · 미만 → `FAIL`.
- 종합: 측정된 KPI 중 하나라도 `FAIL` → **`FAIL`** · `FAIL` 없이 `PENDING_DATA` 가 하나라도 있음 → **`PENDING_DATA`** · 둘 다 `PASS` → **`PASS`**.
- `research_rate_14d_pct` 가 0~100 밖이면 측정 오류로 보고 수치를 싣지 않는다(`PENDING_DATA`).
- **기본 실행(`--input` 없음)**: `data/apps.json` 의 게임 허브 + `data/registry.json` 의 등록 게임 = **14개 게임 전부 `PENDING_DATA`**, 수치 칸 `—`. 가짜 실측 수치를 만들지 않는다.
- `ugc_open_eligible = (decision == PASS)` 는 **후보 표시일 뿐** — 실제 오픈은 `public.game_tip_features.feature_enabled` 를 운영자가 별도로 켠다(기본 false).

### 3.3 입력 형식 (`--input`)

```json
{"report_date": "2026-12-26",
 "games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}
```

또는 이벤트 JSON(각 이벤트에 `game` slug 필수 · `report_date` 필수):

```json
{"report_date": "2026-12-26",
 "events": [{"game": "tft", "id": 1, "created_at": "2026-12-15T10:00:00+09:00",
             "session_id": "browser-0001", "query_norm": "증강3택", "results": 0, "is_test": false}]}
```

이벤트 입력은 `measurements_from_events()` 가 `kpi_report_125a.count_first_search_browsers`·`compute_research_rate` 로 게임별 집계한다. `events` 에 `game` 이 없거나 `report_date` 가 없으면 조용히 버리지 않고 오류(CLI 종료 코드 2)로 낸다.

### 3.4 CLI

```bash
python3 scripts/evaluate_kpi_gate.py                                   # 기본: 전 게임 PENDING_DATA (마크다운)
python3 scripts/evaluate_kpi_gate.py --format json
python3 scripts/evaluate_kpi_gate.py --input kpi-summary.json --games tft,lol
python3 scripts/evaluate_kpi_gate.py --input events.json --report-date 2026-12-26
python3 scripts/evaluate_kpi_gate.py --out reports/143a-kpi-gate.md
```

기본 출력 예시(실측 없음):

| 게임 | 첫 검색 브라우저 (>=200) | 판정 | 14일 KST 재검색률 (>=15.0%) | 판정 | 종합 | UGC 오픈 후보 |
|---|---:|---|---:|---|---|---|
| ananta | — | PENDING_DATA | — | PENDING_DATA | **PENDING_DATA** | 아니오 |
| … (14게임) | — | PENDING_DATA | — | PENDING_DATA | **PENDING_DATA** | 아니오 |

**합계**: 총 14게임 · PASS 0 · FAIL 0 · PENDING_DATA 14 · UGC 선택 오픈 후보 없음.

---

## 4. `supabase/migrations/143a_ugc_tips.sql` — 한줄 팁·추천 최소 스키마

### 4.1 테이블 3종

| 테이블 | 목적 | 핵심 컬럼 |
|---|---|---|
| `public.game_tip_features` | 게임별 선택 오픈 플래그 | `game_slug` PK · `feature_enabled boolean not null default false` · `kpi_decision in ('PASS','FAIL','PENDING_DATA')` |
| `public.game_tips` | 한줄 팁 | `id bigserial` · `game_slug` FK · `body` · `status` · `author_hash` · `helpful_count integer not null default 0` · `created_at` · `updated_at` |
| `public.game_tip_votes` | 추천(도움이 됐어요) | `id bigserial` · `tip_id` FK(cascade) · `voter_hash` · `created_at` |

- **KPI 통과 게임만 오픈**: `check (not feature_enabled or kpi_decision = 'PASS')` — `PENDING_DATA`·`FAIL` 게임은 `feature_enabled=true` 로 바꿀 수 없다.
- **기본 닫힘**: `feature_enabled` 기본 `false`, 시드 INSERT 없음.
- **insert 게이트 트리거** `game_tips_enforce_feature_enabled_trg`: `feature_enabled=true` 가 아닌 게임의 팁 INSERT 를 거부.
- **원문 식별자 미저장**: `author_hash` / `voter_hash` 는 `^[a-f0-9]{32,64}$` 비가역 SHA-256 해시만. IP·브라우저 ID·이메일 컬럼 없음.

### 4.2 CHECK 제약

| 제약 | 내용 |
|---|---|
| `game_tips_body_len` | **`char_length(body) between 1 and 120`** (120자) |
| `game_tips_body_trimmed` | `body = btrim(body)` — BEFORE 트리거가 공백 정규화 후 검사 |
| `game_tips_body_no_html` | `body !~ '[<>]'` — 태그 괄호 금지 |
| `game_tips_body_no_script_scheme` | `javascript:` · `vbscript:` · `data:` 스킴 금지 |
| `game_tips_body_no_event_handler` | `onclick=` · `onerror=` 등 이벤트 핸들러 속성 금지 |
| `game_tips_body_no_control_chars` | `[[:cntrl:]]` 금지 |
| `game_tips_body_no_email` / `_no_url` / `_no_phone` / `_no_rrn_card` | 116-A 와 같은 PII 범주(이메일·URL·전화 국내/국제/대표번호·주민번호·카드·긴 숫자열) |
| `game_tips_status_allowed` | `status in ('pending', 'published', 'hidden', 'rejected')` · 기본 `pending` |
| `game_tip_votes_one_per_voter` | **`unique (tip_id, voter_hash)`** — 중복 추천 방지 |
| `game_tips_helpful_count_nonneg` | `helpful_count >= 0` |

### 4.3 트리거

| 트리거 | 시점 | 동작 |
|---|---|---|
| `game_tips_normalize_body_trg` | BEFORE INSERT/UPDATE OF body | 공백 연속 → 1칸, 앞뒤 trim, `updated_at` |
| `game_tips_enforce_feature_enabled_trg` | BEFORE INSERT | `feature_enabled=true` 게임만 허용 |
| `game_tip_votes_require_published_trg` | BEFORE INSERT | `status='published'` 팁에만 추천 허용 |
| `game_tip_votes_sync_helpful_count_trg` | AFTER INSERT/DELETE | INSERT +1 · DELETE −1(`greatest(…,0)`) — UNIQUE 통과 추천만 카운트 |
| `game_tip_features_touch_trg` | BEFORE UPDATE | `updated_at` 갱신 |

### 4.4 인덱스 · RLS

- 인덱스: 게임별 published(추천순·최신순, 부분 인덱스) · 게임별 상태·작성시각 · 작성자 해시별 최근 작성 · 추천자 해시별 최근 추천.
- **RLS 기본 거부(default deny)** — 세 테이블 모두 `enable row level security`, `revoke all … from anon, authenticated`, `grant select, insert, update, delete … to service_role`(시퀀스 usage 포함), `create policy … as restrictive for all to anon, authenticated using (false) with check (false)` 3개. 공개 허용 정책은 없다 — 모든 접근은 서버(Edge Function)의 **`service_role`** 경유.

---

## 5. `scripts/ugc_moderation_guard.py` — 레이트 리밋·금칙어·XSS·PII 방어

### 5.1 처리 순서

1. **정규화** — 공백류 연속을 1칸으로, 앞뒤 trim.
2. **길이** — 1~120자. **120자 초과는 절단이 아니라 거부**(`too_long`).
3. **제어문자** — NUL 등 위험 제어문자 거부.
4. **XSS** — HTML 태그(`<...>`), 홑 화살괄호(`<`·`>`), `javascript:`/`vbscript:`/`data:` 스킴, `on*=` 이벤트 핸들러 거부. NFKC 사본으로 전각 `＜script＞` 도 검사.
5. **PII** — 이메일·전화(국내/국제/대표번호)·URL(http/https/www)·주민번호·카드번호·긴 숫자열. 116-A `search_pii_guard.pii_kinds` 를 그대로 재사용. 날짜(`2026-12-25`)는 전화로 오인하지 않는다.
6. **금칙어** — 비속어·스팸/광고/거래 유도 토큰. 앞 단어 경계를 항상 요구하고, 한글 3자 이상은 조사가 붙어도(`텔레그램으로`) 잡는다. `ㅅㅂㅍㄹㅅ`(실버 팰리스 초성)·`시발점` 같은 정상 단어는 통과.
7. **레이트 리밋** — 브라우저/IP **해시**당 슬라이딩 윈도우 **분당 3건 · 일당 10건**. `check_submission()` 은 내용 검사보다 먼저 모든 시도를 창에 기록한다.

### 5.2 API

| 함수/클래스 | 내용 |
|---|---|
| `normalize_tip(text)` | 공백 축약·trim · 빈 값 `None` |
| `validate_tip(text)` | `{ok, value, reason, violations}` · reason: `empty`/`too_long`/`control_chars`/`xss`/`pii`/`banned_word` |
| `sanitize_tip(text)` | 통과 시 정규화 본문, 아니면 `None` |
| `xss_kinds` · `pii_kinds` · `banned_words_in` · `control_char_kinds` | 개별 패턴 진단 |
| `escape_html(text)` | 렌더링 방어층(이스케이프) |
| `hash_identity(raw, kind)` | SHA-256 64-hex 비가역 해시 (`nexa-ugc-v1:<kind>:<raw>`) |
| `SlidingWindowRateLimiter(per_minute=3, per_day=10)` | `check`(판정만) · `record` · `hit`(판정+기록) · `remaining` · `reset`. 반열린 창 `now-window < t <= now`, `now` 주입으로 결정론적 시험 |
| `check_submission(text, identity, limiter=None, now=None)` | 레이트 리밋 → 본문 검증 종합. 결과에는 `identity_hash`(64-hex)만 담고 원문은 남기지 않는다 |

---

## 6. `tests/143a/test_143a_kpi_and_ugc.py` — 검증 구성

| 층 | 대표 테스트 |
|---|---|
| KPI 경계 | `199 FAIL / 200 PASS` · `14.9 FAIL / 15.0 PASS` · `PENDING_DATA`(None·비수치·NaN·Inf·measuring 실패+누락) |
| 기본 리포트 | 실측 없음 → 14게임 전부 `PENDING_DATA`·수치 `None`·`live_data_available=false` · JSON 직렬화 · 결정론 |
| 이벤트 연결 | 합성 이벤트 200 브라우저·3/20=15.0% → `PASS` · 199·2/20=10.0% → `FAIL` · 분모 0 → `PENDING_DATA` · 게임 독립 |
| CLI | 기본 마크다운/JSON · `--input` 요약·이벤트 · `--games` · `--out` · 오류 종료 코드 2 |
| SQL 정적 | 3테이블 · UNIQUE(tip_id, voter_hash) · 4상태 CHECK · 120자 · XSS/PII CHECK · `feature_enabled` 기본 false·PASS 제한 · `helpful_count` 트리거 · RLS 기본 거부·`service_role` · 시드 INSERT 없음 · 원문 식별자 컬럼 없음 · 멱등 DDL |
| SQLite 시뮬레이터 | 120자 통과/121자·HTML·빈 값·잘못된 status 거부 · FAIL 게임 오픈 불가 · 중복 추천 UNIQUE 위반 · `helpful_count` +1/−1 · cascade |
| 방어 모듈 | 정규화 · 120/121 경계 · XSS 11종(전각 포함) · PII 9종 · 금칙어 8종 · 정상 팁 8종 · 오탐 경계(시발점·ㅅㅂㅍㄹㅅ) · 해시 도메인 분리 |
| 레이트 리밋 | 분당 3건 슬라이딩 경계(59.9 blocked · 60.0 allowed) · 일당 10건 · 키 격리 · `check` 비기록 · `check_submission` 모든 시도 기록 |
| 문서 | 이 문서 필수 토픽·검증 결과·Draft PR 규칙 |

---

## 7. 검증 결과 (이 브랜치, 2026-12-26 KST)

- `python3 -m pytest tests/143a/ -v` → **138 passed** ✅
- `python3 scripts/build.py --clean` ✅
- `python3 scripts/check_build.py` → **오류 0 · 경고 0** (콘텐츠 페이지 123개 · HTML 162개) ✅
- `python3 tests/run_js_tests.py` ✅
- 기본 실행 `python3 scripts/evaluate_kpi_gate.py` → 14게임 전부 `PENDING_DATA` · 합계 `PASS 0 · FAIL 0 · PENDING_DATA 14` ✅
- 병합·운영 배포 안 함 — **Draft PR** 까지만 제출.

---

## 8. 미검증 · 외부 확인 필요 사항

| # | 항목 | 상태 |
|---|---|---|
| 1 | **실제 Postgres 실행** — `143a_ugc_tips.sql` DDL·CHECK·트리거·RLS | ❌ **미검증** (로컬 Postgres 없음 · 정적 검사 + SQLite 시뮬레이터만) |
| 2 | Supabase 채택 · 프로젝트/리전/요금제 | 미정 — 별도 결정·승인 (116-A 와 동일 선상) |
| 3 | Edge Function 수집 경로 · `service_role` 키 관리 | 미구현 |
| 4 | 게임별 `search_events` 에 `game_slug` 를 붙이는 방법(수집 시 게임 컨텍스트) | 미정 — 이벤트 입력은 `game` 필드를 전제 |
| 5 | 레이트 리밋 공유 저장소(DB/Redis 등) 실제 구현 | 메모리 내 레퍼런스만 — 운영은 공유 저장소로 이식 필요 |
| 6 | 금칙어 목록 운영 정책(언어별 확장·오탐 모니터링) | 초안 목록만 — 운영 결정 필요 |
| 7 | `helpful_count` 동시성(고빈도 추천 시 행 잠금) | 트리거 `UPDATE +1` 원자 연산 — 실부하 검증 미수행 |
| 8 | 1차 검증 KPI 를 공식 KPI 로 확정할지 · 게임별 최소 표본 기준 | 결정 필요 |
| 9 | `feature_enabled` 를 켤 주체·시점(운영 절차) | 미정 — 이 작업은 스키마·판정기·가드까지만 |

---

## 9. 변경 파일

| 파일 | 내용 |
|---|---|
| `scripts/evaluate_kpi_gate.py` | 신규 — 14일 KST 코호트 KPI 게이트 판정기(CLI · JSON/마크다운 리포트 · kpi_report_125a 이벤트 집계 연결) |
| `supabase/migrations/143a_ugc_tips.sql` | 신규 — `game_tip_features` · `game_tips` · `game_tip_votes` DDL·CHECK·트리거·인덱스·RLS |
| `scripts/ugc_moderation_guard.py` | 신규 — 길이·XSS·PII·금칙어·해시·슬라이딩 윈도우 레이트 리밋 방어 모듈 |
| `docs/143a-kpi-gate-and-ugc-tips.md` | 신규 — 이 문서 |
| `tests/143a/test_143a_kpi_and_ugc.py` | 신규 — 회귀 테스트 138건 |

- 기존 코드·데이터·CSS·워크플로·`config.json`·`dist/**` 수정 **0건**.
