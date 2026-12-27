# 172-A — 신규 게임 허브 1-Click 스캐폴더 · 운영자 주간 원페이지 종합 리포트 SQL

> 172-A · 2026-12-27 (KST) · Pickle
> 기준 `origin/source` **`d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`** → 작업 브랜치 `feat/172a-game-scaffolder-and-exec-sql` (워크트리 `/workspace/work/nexa-172a`)
> 신규: `scripts/scaffold_new_game_hub.py` · `nextjs-app/supabase/analytics_weekly_executive.sql` · `tests/172a/test_172a_scaffolder.py` · `tests/172a/test_172a_weekly_sql.py` · `docs/172a-game-scaffolder-and-weekly-executive-sql.md`(이 문서)
> **Draft PR만 생성 · 병합·운영 배포·PR close 없음.** 허용 영역 밖 파일(`site/**`·`data/**`·`scripts/build.py`·`nextjs-app/src/**`·`overlay-app/ui/**`·`.github/workflows/**`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**`) 무수정.

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| **[P0] 신규 게임 허브 1-Click 스캐폴더** | `python3 scripts/scaffold_new_game_hub.py --slug <id> --ko <이름> --en <Name> [--zh <繁體>] [--out-dir <dir>] [--dry-run] [--force] [--date YYYY-MM-DD]` — 1명령으로 ① `data/games/<slug>/` SSOT 템플릿 ② Google Sheets 10열 draft TSV 시드 ③ ko/en/zh-Hant i18n 키 초안 ④ 기본 무결성 테스트 스캐폴드 + 10분 온보딩 체크리스트(SCAFFOLD.md) 생성 |
| 슬러그 검증 | `^[a-z0-9-]+$` (`SLUG_RE`) — 소문자·숫자·하이픈만. 위반 시 exit 2 · 아무것도 쓰지 않음 |
| 덮어쓰기 가드 | 대상 6파일 중 하나라도 있으면 `--force` 없이 **exit 2 · 한 파일도 쓰지 않음**(부분 충돌도 사전 검사). `--force` 시 덮어쓰기 · `--dry-run` 은 목록·크기만 출력하고 무쓰기(충돌 검사는 동일) |
| **[P1] 운영자 주간 원페이지 SQL** | `nextjs-app/supabase/analytics_weekly_executive.sql` — 읽기 전용 `SELECT` 6종: ① 주간 UV/PV(+모바일 비중 NULL) ② 유입경로 TOP 6 ③ 인기 공략 TOP 20 ④ 0건 검색어 TOP 20 ⑤-a 사이트 전체 1차 KPI 달성률(%) ⑤-b 게임별 1차 KPI(NULL) + 2단계(UGC/LFG) 오픈 판정 |
| 스키마 정합 | 실제 마이그레이션 DDL(001·003·004·005·143a)에서 `pglast` 로 테이블·컬럼을 파싱해 `public.<table>`·`별칭.컬럼` 참조 전부 실재 확인 · **없는 컬럼은 NULL + 주석**(모바일 기기 · 게임 귀속) · PII 컬럼 참조 0 |
| 로컬 검증 | `pytest tests/172a/` (아래 §5) · `build.py --clean` · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` |

---

## 2. [P0] 신규 게임 허브 1-Click 스캐폴더 — `scripts/scaffold_new_game_hub.py`

### 2.1 사용법

```bash
# 실제 저장소 루트에 생성 (기본 --out-dir = 스크립트 상위 폴더)
python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --zh "黑帝斯 II"

# 다른 폴더에 생성 / 미리보기 / 덮어쓰기
python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --out-dir /tmp/nexa-new-game
python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --dry-run
python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --force

# 날짜 고정(초안의 verified_at·updated_at · 기본 오늘 KST)
python3 scripts/scaffold_new_game_hub.py --slug hades-2 --ko "하데스 2" --en "Hades II" --date 2026-12-27
```

| 옵션 | 설명 |
|---|---|
| `--slug` (필수) | 게임 slug · `^[a-z0-9-]+$` 만 허용 · 경로 조합 공격(`/`·`.`·`..`)은 정규식에서 차단 |
| `--ko` · `--en` (필수) | 한국어·영어 게임 이름(공백만·제어문자·120자 초과 거부) |
| `--zh` (선택) | 번체 중국어 이름. 없으면 en 값으로 임시 채우고 `zh_fallback: true` + stdout 안내 |
| `--out-dir` (기본 저장소 루트) | 출력 기준 폴더. 없는 폴더는 만든다 |
| `--dry-run` | 쓸 파일 6개 목록·바이트 수만 출력(무쓰기). 충돌이 있으면 동일하게 exit 2 |
| `--force` | 기존 파일 덮어쓰기 허용(없으면 기존 파일이 하나라도 있을 때 exit 2) |
| `--date` | 초안 날짜 `YYYY-MM-DD`(기본 오늘 KST) |

종료 코드: `0` 성공 · `2` 입력 오류/충돌(무쓰기) · `1` 예기치 못한 I/O 오류.

### 2.2 생성물 6개 (모두 **초안**)

| # | 파일 (out-dir 기준) | 내용 |
|---|---|---|
| ① | `data/games/<slug>/game_meta.json` | SSOT 템플릿 — `schema_version 2.0.0` · `slug` · `status: upcoming` · `states {game: upcoming, data: preview}`(build.py `STATE_GAME_VALUES`/`STATE_DATA_VALUES` 안의 값) · 3언어 `titles`·`tagline`·`card.summary`·`card.cta`·`status_label` · `release_date: null` · `data_policy` · `scaffold {task: 172-A, status: draft}` |
| ① | `data/games/<slug>/registry_entry.draft.json` | `data/registry.json` `games[]` 에 붙일 `registry_entry`(status·order 99·modules `["home"]`·data_dir·theme(마크 = en 첫 글자)·search_keywords) + `data/genres.json` 등록 체크리스트 + 표지 경로(`site/static/img/games/<slug>.webp` 720×405). 빌드가 읽지 않는 초안 파일 |
| ① | `data/games/<slug>/SCAFFOLD.md` | 10분 온보딩 체크리스트 — 메타 채우기 → registry/genres/표지 등록 → i18n 반영 → 시트 시드 → 검증 명령 |
| ② | `data/games/<slug>/missions_sheet.draft.tsv` | **Google Sheets 10열 draft TSV 시드** — 헤더 10열은 115-A `scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 와 같은 순서(단일 출처 import). `status=draft` 1행 · `slug=<slug>-first-mission` · `verified_at=<date>` · `TODO` 자리표시 · 셀에 탭/줄바꿈 0 |
| ③ | `data/games/<slug>/i18n.draft.json` | **ko / en / zh-Hant i18n 키 초안** — `nav.<slug하이픈제거>`(build.py `Game.nav_label` 규칙: `nav.gta6`·`nav.ananta`) · `nav.short.<slug>` · `home.kicker`·`home.title_name`·`home.title`·`home.sub`·`meta.game.home.title`·`meta.game.home.desc`, 각 키에 3언어 값. `placement` 에 `data/i18n.json`(플랫폼) 와 `data/games/<slug>/i18n.json`(게임 덮어쓰기) 로 나눠 적음 |
| ④ | `tests/<slug>/test_<slug>_integrity.py` | **기본 무결성 테스트 스캐폴드**(stdlib `unittest` · pytest 호환) — game_meta 3언어 titles·status·states·card.summary, i18n 초안 3언어·placement↔strings 일치, TSV 10열 헤더·열 수·draft 행·날짜, registry 초안 data_dir·modules, `data/registry.json`·`data/genres.json` 등록 시 1:1 확인(미등록이면 skip) |

정합 메모
- 10열 순서: `status` · `slug` · `title` · `aliases` · `next_action` · `location_or_requirement` · `steps` · `game_version` · `verified_at` · `source_url` (115-A 109-A 운영팩 10열).
- TSV 초안 행은 115-A `from_sheet_row()` → `validate_rows(require_category=False)` 를 **통과**한다(테스트로 고정). `category` 확장 열은 시트 밖 확장 필드라 시드에 넣지 않는다.
- 생성된 `tests/<slug>/` 테스트는 실제로 실행해 통과를 확인한다(`python3 -m pytest <out>/tests/<slug>` · `unittest`).

### 2.3 안전장치 (테스트로 고정)

- **덮어쓰기 차단**: 대상 6파일 중 하나라도 존재하면 `--force` 없이 exit 2 로 끝나고 **어떤 파일도 쓰지 않는다**(기존 바이트 동일 · 부분 충돌 시에도 다른 파일 미생성).
- **`--force`**: 덮어쓰고 내용 갱신(초안 날짜·이름 변경 테스트).
- **`--dry-run`**: 폴더·파일을 만들지 않는다. 기존 파일과 충돌하면 exit 2.
- **슬러그 검증**: `^[a-z0-9-]+$` — 대문자·언더스코어·한글·공백·`/`·`.`·빈 값 거부(exit 2 · 무쓰기).
- 생성은 **결정론적**(같은 입력 → 같은 바이트). 파일시스템은 쓰기 직전에만 만진다(`build_outputs()` 는 순수 함수).

---

## 3. [P1] 운영자 주간 원페이지 종합 리포트 SQL — `nextjs-app/supabase/analytics_weekly_executive.sql`

### 3.1 읽기 전용 · 원천 스키마

- `SELECT` **6개** 뿐이다(`pglast.parse_sql` → `SelectStmt` 6 · DML/DDL 키워드 0 · `select *` 0).
- 원천 테이블(실제 마이그레이션 DDL 의 컬럼명 그대로):
  - `public.page_views` — `001_init_production.sql`: `created_at · browser_id · path · referrer_host · utm_source · utm_medium · utm_campaign · lang · is_test`
  - `public.search_events` — `001_init_production.sql`: `id · created_at · session_id · query_norm · results · lang · is_test`
  - `public.game_tip_features` — `143a_ugc_tips.sql`: `game_slug · feature_enabled · kpi_decision · updated_at`
  - `public.game_tips` — `143a_ugc_tips.sql`: `game_slug · status · …`
  - `public.lfg_posts` — `003_lfg_and_profiles.sql`: `game_slug · status · expires_at · created_at · …`
- 적용 순서: 001 → 143a_ugc_tips → 003 → 004 → 005.
- 파라미터: `$1` = 기준일 **D** (date, KST 달력일). SQL Editor 에서는 `$1::date` 를 `date '2026-12-27'` 로 치환해 실행한다.
- 집계값만 낸다 — 검색어는 151-A `analytics_daily_ops.sql` 과 **같은 PII 마스킹 패턴**(이메일·URL·전화·주민번호·카드·긴 숫자열)을 거친 `query_safe` 로만 집계한다.

### 3.2 창 규칙 (반열린 구간 · `at time zone 'Asia/Seoul'` · KST = UTC+9 고정)

| 창 | 범위 | 쓰는 리포트 |
|---|---|---|
| **W7 (주간 창)** | `[D-6 00:00:00 KST, D+1 00:00:00 KST)` = 7개 KST 달력일 | ① ② ③ ④ · ⑤-b 활동량 |
| **W14 (KPI 창)** | `[D-13 00:00:00 KST, D+1 00:00:00 KST)` = 14개 KST 달력일 | ⑤-a (116-A·125-A·143-A·151-A 와 동일) |

- 시작 정각 포함 · 끝 정각 미포함(`>= b.win_start` · `< b.win_end`).
- 모든 집계에서 `is_test = false` 제외(① 은 `is_test = true` 건수도 `test_pv_excluded` 로 표기).

### 3.3 결과 세트 6개

| # | 결과 세트 | 핵심 열 | 규칙 |
|---|---|---|---|
| ① | 주간 UV/PV · 모바일 비중 | `week_start_kst` · `week_end_kst` · `pv` · `uv` · `avg_daily_pv` · `pv_per_uv` · `mobile_pv`(NULL) · `mobile_share_pct`(NULL) · `test_pv_excluded` | `pv=count(*)` · `uv=count(distinct browser_id)`. **모바일 비중 = NULL** — `page_views` 에 기기 구분(`device`/`user_agent`/`viewport`) 컬럼이 없다(001 PII 화이트리스트). 측정 불가이므로 수치를 지어내지 않고 NULL+주석. 기기 컬럼이 생기면 이 두 칸만 바꾼다 |
| ② | 유입경로 TOP 6 | `rank` 1..6 · `channel` · `page_views` · `unique_browsers` · `share_pct` | 채널 = `google` · `naver` · `dcinside` · `arca_live` · `direct` · `utm` (151-A 와 같은 판정 순서: utm → direct → 내부 → google → naver → dcinside → arca.live → other). 6채널을 0행 포함 고정 출력, `page_views DESC`(동률 고정 순서) 순위. `share_pct` 분모는 **전체 PV**(internal·other 포함) |
| ③ | 인기 공략 TOP 20 | `rank` · `guide_slug` · `views` · `unique_browsers` · `last_view_kst` | 경로 정규식 151-A 와 동일 `^/(?:ko|en\|zh-hant)/guides/([a-z0-9]+(?:-[a-z0-9]+)*)/?$` · 3언어 slug 합산 · 동률 `collate "C"` · `where rank <= 20` |
| ④ | 실측 0건 검색어 TOP 20 | `rank` · `query_norm` · `n` · `zero_results` · `zero_rate_pct` · `last_kst` | `results = 0` 실측만 · `results < 0`(unknown) 제외 · `char_length(query_norm) >= 2`(1자는 제외) · `limit 20` · PII 마스킹 |
| ⑤-a | 사이트 전체 1차 KPI 달성률(%) | `first_search_browsers` · `first_search_target` 200 · `first_search_attainment_pct` · `first_search_decision` · `research_rate_14d_pct` · `research_rate_target_pct` 15.0 · `research_rate_attainment_pct` · `research_rate_decision` · `overall_kpi_decision` · `zero_result_events` · `researched_events` | 임계치 143-A 와 동일(**200**·**15.0**). 달성률 = 첫 검색 브라우저 ÷ 200 × 100, 14일 KST 재검색률 ÷ 15.0 × 100 (소수 1자리). 판정 `PASS` / `FAIL` / `PENDING_DATA` — 분모 0·이벤트 0건이면 `PENDING_DATA`(미측정을 FAIL 로 단정하지 않는다). 코호트 = `first_seen <= D-14` 관찰 완료 브라우저 · `[zero_date+1일, zero_date+15일)` KST 재검색 |
| ⑤-b | 게임별 1차 KPI · 2단계(UGC/LFG) 오픈 판정 | `game_slug` · `recorded_kpi_decision` · `first_search_browsers`(NULL) · `first_search_attainment_pct`(NULL) · `research_rate_14d_pct`(NULL) · `research_rate_attainment_pct`(NULL) · `computed_kpi_decision` `'PENDING_DATA'` · `hub_pv` · `hub_uv` · `tips_published_total` · `tips_pending_total` · `lfg_posts_week` · `lfg_active_posts` · `lfg_post_allowed` · `stage2_flag_enabled` · `ugc_open` · `lfg_open` · `stage2_decision` | 게임 14종 = `data/apps.json` 게임 10 + `data/registry.json` 4 (도구 codes·calendar·my·feed 제외 · 테스트가 SSOT 와 대조). **게임별 KPI = NULL** — `search_events` 에 `game_slug` 컬럼이 없다(001). 게임 단위로 확실히 귀속되는 `/{lang}/{slug}` 허브 조회(hub_pv·hub_uv)만 보조 지표. `recorded_kpi_decision` = `game_tip_features.kpi_decision`(143-A 판정기가 게임 입력으로 기록한 값). 2단계 판정 = 150-A `feature-flags.ts` 와 같은 식: `feature_enabled AND kpi_decision = 'PASS'` → `OPEN` · KPI FAIL → `HOLD_KPI_FAIL` · PENDING_DATA → `HOLD_PENDING_DATA` · PASS 인데 플래그 꺼짐 → `READY_NOT_ENABLED` · 플래그 행 없음 → `HOLD_NO_FLAG_ROW` |

- ⑤-b `lfg_post_allowed` 는 003 `lfg_posts_game_slug_allowed` CHECK 의 게임 10종과 같은 목록(테스트가 DDL 에서 파싱해 대조). `lfg_active_posts` = `status in ('open','full') and expires_at > now()`.

---

## 4. 없는 컬럼 처리 (지어낸 값 금지)

| 없는 것 | 원인 | 이 파일의 처리 |
|---|---|---|
| 모바일 기기 비중 | `page_views` 에 `device`·`user_agent`·`viewport` 컬럼 없음(001 PII 원칙) | `mobile_pv` · `mobile_share_pct` = `NULL` + 주석(코드에 식별자 0) |
| 게임별 검색 KPI | `search_events` 에 `game_slug` 컬럼 없음(001 · 143-A 결정 대기) | ⑤-b 게임별 KPI 4칸 = `NULL` · `computed_kpi_decision = 'PENDING_DATA'` · 사이트 전체 값은 ⑤-a 실값 |

---

## 5. 로컬 검증

| 명령 | 결과 |
|---|---|
| `python3 -m pytest tests/172a/ -q` | **44 passed** (스캐폴더 25 · 주간 SQL 19) |
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | rc 0 — 모든 스크립트 동작 확인 |
| 생성된 무결성 테스트 실실행(테스트 안에서 tmp out-dir) | `pytest` 10 passed · 1 skipped (registry 미등록 skip) / `unittest` OK · `pglast` 파싱 SELECT 6 · DDL 스키마 대조 문제 0 |

### 5.1 `tests/172a/` 구성

- `test_172a_scaffolder.py` — 스캐폴더 CLI 계약 · 생성물 6종 · 115-A 10열 정합 · 슬러그 검증 · 덮어쓰기 가드 · `--force` · `--dry-run` · 결정론 · 생성된 무결성 테스트 실실행(unittest · pytest) · 113-A `supa_refs` 보호(스크립트에 supabase/postgres 참조 0).
- `test_172a_weekly_sql.py` — `pglast` 구문 파싱(SELECT 6) · 읽기 전용 · `select *` 금지 · 마이그레이션 DDL 파싱 스키마 대조(테이블·별칭 컬럼) · PII 컬럼 참조 0 · W7/W14 창 규칙 · 리포트별 계약(6채널 · TOP 20 · KPI 달성률 · 2단계 판정) · 게임 14종 SSOT 대조 · LFG 허용 목록 DDL 대조 · 143-A 임계치 상수 대조 · 문서 필수 기록.

---

## 6. 미확인 · 한계

- **실제 DB 미실행** — 운영 Postgres/Supabase 연결이 없어 이 SQL 은 pglast 파싱 + 스키마 정합(DDL 파싱 대조) 정적 검증만 했다. 실제 실행 결과(행 값)는 운영 DB 에서 확인해야 한다.
- **모바일 비중 · 게임별 KPI 는 NULL** — 원천 스키마에 필요한 컬럼이 없어 측정하지 않았다(초안). 컬럼 추가 전까지는 ⑤-a 사이트 전체 값만 실측 가능하다.
- **게임 목록 하드코딩** — ⑤-b `games` VALUES 14종과 `lfg_post_allowed` 10종은 스키마/레지스트리의 현재 목록을 옮긴 것이다. 게임 추가 시 갱신이 필요하며, 테스트가 현재 SSOT 와 어긋나면 실패한다.
- **기존 스냅샷 테스트** — `tests/149a/test_149a_nextjs_backend.py::test_primary_migration_lives_under_nextjs_app_only` 는 `nextjs-app/**/*.sql` 목록을 정확 일치로 고정하고 있어, 이번에 지시대로 추가한 `nextjs-app/supabase/analytics_weekly_executive.sql` 때문에 로컬에서 실패한다(허용 영역 밖이라 이 PR 에서 수정하지 않았다 — 병합 시 목록 1줄 추가 필요).
- **스캐폴더가 만드는 초안은 검증된 사실이 아니다** — `TODO` 자리표시와 초안 문구가 들어 있으므로 공식 출처로 교체한 뒤 `scaffold.status` 를 `verified` 로 바꿔야 한다(생성 테스트가 verified 인데 TODO 가 남으면 실패).
