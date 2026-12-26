# 142-A — SEO 색인 누락 점검 자동화 · 0건 검색어 큐레이션 런북 · 에버그린 FAQ 초안 5편

> 142-A · 2026-12-26 (KST) · Pickle
> 기준 `origin/source` **`7fa6f398cd7eceee0bdc5ee1da67885fb737236d`** (12-26 15:50 KST 통합 배포본) → 작업 브랜치 `feat/142a-seo-indexing-and-curation-ops`
> 이 작업은 **신규 파일 5개만 추가**합니다 — `scripts/audit_seo_indexing.py` · `scripts/run_zero_result_curation_pipeline.py` · `data/drafts/142a-evergreen-faq-drafts.json` · `docs/142a-seo-and-evergreen-pack.md` · `tests/142a/test_142a_seo_and_drafts.py`.
> 기존 `data/`·`site/`·`scripts/build.py`·`scripts/check_build.py`·`scripts/zero_result_curator.py`·`dist/**` 미수정 → 병렬 PR과 **파일 충돌 0건**. **Draft PR만 생성 · 무단 병합·`source`/`main` 푸시·운영 배포 없음.**

---

## 0. 요약

1. **색인 누락 0건 점검 자동화** — `python3 scripts/audit_seo_indexing.py` 를 추가했습니다. `build.py --clean` 뒤 `dist/sitemap.xml` · `dist/robots.txt` · 전체 HTML 162개를 읽어 **35개 체크**를 수행합니다. 2026-12-26 빌드 실측: **오류 0 · 경고 18(권고) · 체크 35/35 통과**. HTML 162(본문 161 + Google 소유확인 1) 중 색인 가능 155 · noindex 6(404 + 바로가기 5) · 사이트맵 155 URL(중복 0 · lastmod 155 · hreflang 155 · 대상 누락 0) · `robots.txt` 에 `Disallow: /api/` 차단 확인 · 초안 slug 13개 미유출.
2. **외부 콘솔과 구분** — Google Search Console·네이버 서치어드바이저는 로그인 없이 확인할 수 없어 리포트의 `external_console` 에 `not_checked_login_required` 로 분리했습니다. **로컬 산출물 기준 검증 완료 / 외부 콘솔 실색인 수는 사용자 확인 필요** — 실제 색인 생성 수·사이트맵 제출 상태·URL 검사 결과는 이 작업에서 확인하지 않았습니다.
3. **0건 검색어 TOP 20 큐레이션 파이프라인** — `supabase/analytics_reports_5.sql` ⑤ 결과(CSV/JSON)를 그대로 입력받아 기존 `scripts/zero_result_curator.py` 를 호출하는 운영 어댑터 `scripts/run_zero_result_curation_pipeline.py` 와 주간 런북을 작성했습니다. **실측 0건 원문은 아직 미수집이라 가짜 실측 로그·수치를 만들지 않았고**, 합성 표본(`data/drafts/*`, 118-A top20)은 운영 입력으로 거부합니다.
4. **에버그린 FAQ 초안 5편** — `data/drafts/142a-evergreen-faq-drafts.json` (`status: draft`, `auto_publish: false`, `wired_into_build: false`). 스타레일 워프 천장 · 포켓몬 18타입 상성 · 롤토체스 아이템 조합 · 원신 원소 반응 · 게임 리딤 코드 입력 방법. 3언어(`ko`/`en`/`zh-Hant`), 124-A 초안 5편·기존 발행 가이드 28편·118-A 초안 3편과 slug·제목·주제가 겹치지 않습니다. 검증되지 않은 임의 수치 없이 **공식 규칙·용어·탐색 흐름** 중심으로 썼습니다.
5. **검증·제출** — `build.py --clean` · `check_build.py`(오류 0·경고 0) · `run_js_tests.py` · `pytest tests/142a/`(전부 통과) · Draft PR(`base: source`) · CI `Build and test`·`screenshots` 통과 · Issue #32 완료 댓글.

---

## 1. 기준 상태와 산출물

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (12-26 통합 배포본) |
| 작업 브랜치 | `feat/142a-seo-indexing-and-curation-ops` |
| 신규 파일 (5) | `scripts/audit_seo_indexing.py` · `scripts/run_zero_result_curation_pipeline.py` · `data/drafts/142a-evergreen-faq-drafts.json` · `docs/142a-seo-and-evergreen-pack.md` · `tests/142a/test_142a_seo_and_drafts.py` |
| 기존 파일 수정 | **0** (`build.py`·`check_build.py`·`zero_result_curator.py`·`site/**`·`data/apps.json`·`data/guides/*`·`dist/**` 무수정) |
| 확인 시각 | 2026-12-26 16:xx KST |
| 검증 환경 | Python 3.12 · pytest · quickjs(`tests/run_js_tests.py`) |
| 원격에 남긴 것 | 본 브랜치 push와 Draft PR 1건뿐. **병합·배포 없음** |

### 1.1 열린 PR과의 충돌 점검

- 이 PR의 신규 5파일은 2026-12-26 16:xx KST 열린 PR(#254 `140-B` · #255 `141~144-B` · #256 `140-A` · #257 `141-C` · #258 `142~146-C` · #259 `145-B·146-B` · #253 `134-A` · #252 `135-A` 등)의 변경 파일 목록 어디에도 없습니다(파일 교집합 0).
- 특히 #252(`135-A`, `scripts/curate_zero_results_v2.py`·`data/policies/135a-*`)와 #256(`140-A`, `data/policies/135a-*`·`data/apps.json`)과의 중복을 피하려 이 작업은 **129-A `scripts/zero_result_curator.py` 를 수정하지 않고 호출만 하는 별도 어댑터**를 추가했습니다. #258 의 `tests/142_146c/test_143c_crawl_cwv_ga4_gate.py` 와도 디렉터리·파일명이 겹치지 않습니다(`tests/142a/`).

---

## 2. 색인 누락 0건 점검 자동화 — `scripts/audit_seo_indexing.py`

### 2.1 실행 방법

```bash
python3 scripts/build.py --clean
python3 scripts/audit_seo_indexing.py
# 리포트 파일 저장(선택)
python3 scripts/audit_seo_indexing.py \
  --json-out reports/142a-seo-index-audit.json \
  --md-out reports/142a-seo-index-audit.md
```

- 종료 코드: 오류 0 → `0`, 오류 있음 → `1` (`--strict-warnings` 면 경고도 `1`). `dist/` 가 없으면 안내 후 `1`.
- 옵션: `--dist` · `--repo-root` · `--min-html-pages`(기본 162) · `--json-out` · `--md-out` · `--quiet` · `--strict-warnings`.
- **읽기 전용**: `dist/` · `data/` 를 수정하지 않고 외부 요청도 하지 않습니다. `--json-out`/`--md-out` 으로 지정한 경로에만 씁니다.

### 2.2 점검 항목 (35개 체크)

| 영역 | 체크 내용 |
|---|---|
| 빌드 산출물 | `dist/sitemap.xml`·`dist/robots.txt` 존재, 전체 HTML ≥ 162 |
| `robots.txt` | `User-agent: *` 그룹, `Allow: /`, **`Disallow: /api/` 차단 규칙**, `Disallow: /` 전체 차단 금지, `Sitemap: https://goldmir-95.github.io/sitemap.xml` 지시, 사이트맵 URL 을 막는 규칙 금지 |
| `sitemap.xml` | XML 파싱, `<loc>` 중복 0, 사이트 도메인 밖 0, 쿼리스트링·해시 0, `lastmod` `YYYY-MM-DD` 형식, `<loc>`→`dist` 파일 존재, `/api/` URL 0, `xhtml:link` hreflang 존재·중복 0·self 포함·`x-default` 포함·대상이 사이트맵 URL, noindex/리디렉트 페이지 유입 0, **색인 가능 HTML ⊆ sitemap(누락 0)**, sitemap alternates = HTML hreflang |
| HTML 메타 | `<title>` 존재·색인 가능 페이지 중복 0(60자 초과는 경고), `<meta name="description">` 존재·정확히 1개·중복 0(50~160자 밖은 경고), `canonical` 정확히 1개·색인 가능 페이지는 자기 URL 과 일치·대상 파일 존재·`/api/` 아님, `hreflang` 중복 0·self·`x-default`·도메인·대상 존재·**상호 참조(reciprocal)** |
| JSON-LD | 모든 블록 JSON 파싱 성공, 색인 가능 페이지에 JSON-LD 존재, `@context` schema.org, **최상위 `@type` 중복 0 · `@id` 정의 중복 0 · 같은 블록 중복 0** |
| 리디렉트 | `meta refresh` 대상 해석·대상 파일 존재, noindex 없는 바로가기 경고 |
| 초안 격리 | `data/drafts/*.json` 의 draft slug(현재 13개)가 `sitemap.xml`·`dist/*/guides/<slug>/` 에 없음 |
| 외부 콘솔 | `external_console.local_artifacts` 와 `google_search_console`·`naver_search_advisor` 상태 분리 |

### 2.3 2026-12-26 빌드 실측 결과 — 로컬 산출물 기준 검증 완료

| 항목 | 값 |
|---|---|
| 전체 HTML | **162** (본문 161 + Google 소유확인 `googlee88fcb860325bbc7.html` 1) |
| 색인 가능 HTML | **155** |
| noindex HTML | **6** (`404.html` + 바로가기 5: `/`·`/ananta/`·`/dednet/`·`/gta-6/`·`/palworld-mobile/`) |
| meta refresh 바로가기 | 5 (대상 파일 전부 존재) |
| `dist/sitemap.xml` | **155 URL** · 중복 0 · lastmod 155/155 · hreflang 155/155 · 언어 `ko`/`en`/`zh-Hant`/`x-default` · 대상 파일 누락 0 · `/api/`·쿼리스트링 0 |
| `dist/robots.txt` | `User-agent: *` · `Allow: /` · **`Disallow: /api/`** · `Sitemap: https://goldmir-95.github.io/sitemap.xml` |
| sitemap ↔ HTML | 색인 가능 HTML 중 사이트맵 누락 **0** · 사이트맵에 noindex/리디렉트 **0** · canonical 불일치 **0** · hreflang 비상호 **0** |
| JSON-LD | 파싱 실패 0 · 최상위 `@type` 중복 0 · `@id` 정의 중복 0 · 중복 블록 0 · 색인 가능 페이지 JSON-LD 누락 0 |
| 초안 slug 격리 | 13개(124-A 5 + 118-A 3 + 142-A 5) 미유출 |
| 판정 | **오류 0 · 경고 18 · 체크 35/35 통과 (`status: pass`)** |

- **경고 18건은 모두 권고(advisory)** 이며 기존 콘텐츠에서 발생한 것입니다(이 작업은 콘텐츠 수정 없음): `<title>` 60자 초과 7건(`/en/ananta/`·`/en/ananta/characters/`·`/en/ananta/map/`·`/en/gta-6/`·`/lol/`·`/maplestory/boss-crystal-calculator/`·`/sts2/card-character-tier/`), description 50자 미만 11건(`/zh-hant/` 아난타·연락처·개인정보·약관·가이드 등). 색인 누락 원인이 되는 오류는 아닙니다.
- **`/api/` 차단**: `dist/robots.txt` 에 `Disallow: /api/` 가 포함되어 있고, `robots.txt` 규칙이 사이트맵 URL 어느 것도 막지 않습니다.

### 2.4 외부 콘솔 — 사용자 확인 필요 (로그인 필요)

> **로컬 산출물 기준 검증 완료**(위 2.3). 아래는 외부 콘솔 로그인이 필요해 이 환경에서 확인하지 못한 항목이며, 리포트 JSON 의 `external_console` 에 `status: not_checked_login_required` · `checked: false` 로 기록됩니다. **외부 콘솔 실색인 수는 사용자 확인 필요.**

**Google Search Console** (로그인 후)
1. 속성·소유확인: URL 접두어 `https://goldmir-95.github.io/` 속성의 소유확인 상태 확인(HTML 파일 `dist/googlee88fcb860325bbc7.html` 생성 확인).
2. 사이트맵 보고서: `https://goldmir-95.github.io/sitemap.xml` 제출 상태와 “검색된 페이지 수”를 이번 `sitemap.xml` 155 URL 과 대조.
3. 페이지 색인 생성 보고서: 사유별(크롤링됨-색인 안 됨 / 발견됨-색인 안 됨 / 중복 / noindex / robots 차단 / 404 / 리디렉트) URL 확인.
4. URL 검사: 대표 URL 3~5개(홈 `/ko/`, 허브 1개, 도구 1개 `/genshin/pity-calculator/`, 가이드 1개 `/ko/guides/genshin-starrail-wuwa-stamina-routine-guide/`)로 색인 생성 가능 여부·canonical·마지막 크롤링 확인.
5. 개선사항·Core Web Vitals·수동 조치·보안 문제 확인.

**네이버 서치어드바이저** (로그인 후)
1. 사이트 소유확인·수집 설정 확인(메타 `naver-site-verification` 은 `source` 배포 빌드에서 워크플로 시크릿 주입).
2. `robots.txt`·`sitemap.xml` 제출 상태 확인.
3. 수집 요청·색인 현황에서 사이트맵 155 URL 누락 여부 확인.
4. 수집 제한·품질 저하 알림 확인.

---

## 3. Supabase 실측 0건 검색어 TOP 20 자동 큐레이션 가동 런북

### 3.1 상태와 원칙

- NEXA 정적 사이트는 Supabase/PostgreSQL 에 연결되어 있지 않고, **실트래픽 수집 전이라 실측 0건 원문은 아직 미수집**입니다. 이 문서·스크립트는 **가짜 실측 로그나 수치를 만들지 않습니다.**
- 입력 원천은 `supabase/analytics_reports_5.sql` (제안 초안·실 DB 실행 미검증)의 **⑤ 결과 0건 검색어 TOP 20** 쿼리입니다. 14일 KST 창 · `is_test=true` 제외 · `results<0` 제외 · PII 마스킹 · 1자 검색어 제외 · `zero_results DESC, n DESC, last_at DESC, query_norm` 정렬 · `LIMIT 20` · 출력 열:
  `rank · query_norm · n · zero_results · zero_rate_pct · last_kst · zero_then_researched`
- `data/drafts/118a-zero-result-aliases.json` 의 top20 은 **합성 표본**입니다. 어댑터는 `data/drafts/` 아래 파일을 운영 입력으로 거부합니다.

### 3.2 파이프라인

```
Supabase SQL Editor — analytics_reports_5.sql ⑤ 실행 ($1 기준일 D, 14일 KST 창)
        │ CSV 다운로드 또는 JSON 내보내기 (rank, query_norm, n, zero_results, zero_rate_pct, last_kst, zero_then_researched)
        ▼
python3 scripts/run_zero_result_curation_pipeline.py --input <export.csv|json> --out-dir <dir> --run-id <id> --report-date <D>
        │ 입력 검증(필수 열·행·data/drafts 거부) · 읽기 전용 원본 SHA-256 스냅샷
        ▼
python3 scripts/zero_result_curator.py  (129-A 그대로 호출·수정 없음)
        │ 정규화 → PII 마스킹 → 점수·등급 → 4단계 트리아지(alias_add → faq_add → new_guide_draft → ignore)
        ▼
{run-id}-curation.json · {run-id}-curation.md · {run-id}-run.json  (모두 draft 큐·사람 검수 전용)
        ▼
사람 검수 → 별도 PR 로 별칭·FAQ·가이드 초안 반영 (자동 발행 없음)
```

### 3.3 입력 내보내기 방법 (운영자)

1. Supabase SQL Editor 에서 `supabase/analytics_reports_5.sql` 의 **⑤ 블록만** 실행합니다. `$1` 바인딩이 없으면 `$1::date` 를 `date '2026-12-26'` 같은 기준일 리터럴로 바꿉니다.
2. 결과 그리드에서 **CSV 로 다운로드**합니다(권장 파일명 `weekly-zero-results-<YYYY-MM-DD>.csv`). JSON 이 필요하면 ⑤ 쿼리 전체를 `select coalesce(json_agg(t), '[]'::json) from ( <⑤ 쿼리> ) t;` 로 감싸 배열을 받습니다(`{"rows": [...]}` 형태도 허용).
3. 내보낸 파일은 레포 `data/drafts/` 에 두지 말고 작업 폴더에 둡니다. `--dry-run` 으로 먼저 검증합니다.

> 이 SQL·내보내기 절차는 **실 DB 에서 실행해 확인한 것이 아닙니다**(122-A 와 같은 미적용 제안 초안). 열 이름·행 수가 다르면 어댑터가 필수 열 오류로 멈춥니다.

### 3.4 어댑터 CLI 명세 — `scripts/run_zero_result_curation_pipeline.py`

| 옵션 | 설명 |
|---|---|
| `--input PATH` (필수) | SQL ⑤ 출력 CSV/JSON. `data/drafts/` 아래 경로는 거부(exit 2) |
| `--out-dir DIR` | 결과 디렉터리. 실제 실행 시 필수. 이미 있는 출력 파일은 덮어쓰지 않음(exit 2) |
| `--run-id ID` | 출력 파일 접두사(기본: 현재 KST `YYYYMMDD-HHMMSS`) |
| `--as-of ISO` | 큐레이터 `generated_at` 고정값(재현용) |
| `--report-date YYYY-MM-DD` | SQL `$1` 기준일 D — 매니페스트에 기록 |
| `--repo-root PATH` | 저장소 루트(기본: 스크립트 상위 폴더) |
| `--rules PATH` · `--prior-draft PATH` | 큐레이터에 그대로 전달(기본 129-A 정책·118-A 참고 초안) |
| `--dry-run` | 입력 검증만 수행(엔진 호출·출력 없음) |
| `--json` | 표준출력을 JSON 요약으로 |

**종료 코드**: `0` 성공(또는 0행 no-op) · `1` 큐레이터 실패/가드레일 위반 · `2` 입력·옵션 오류.

**출력 파일**
- `{run-id}-curation.json` — 129-A 큐레이터 결과(큐 4종·excluded·guardrails). 모든 실행 항목 `status: draft`, `auto_publish: false`.
- `{run-id}-curation.md` — 사람이 읽는 Markdown 요약.
- `{run-id}-run.json` — 실행 매니페스트: 입력 파일명·형식·SHA-256·행 수, 열 검증, 컬럼 매핑, 큐레이터 exit code, 결과 요약, `guardrail_check`, `readonly_sources_unchanged`, `report_date`. **검색어 원문은 넣지 않습니다.**

### 3.5 컬럼 매핑과 한계

| SQL ⑤ 열 | 큐레이터(129-A) 처리 |
|---|---|
| `query_norm` | `term` (field_aliases.term) |
| `zero_results` | `zero_count` (field_aliases.zero_count) |
| `rank` | `rank` |
| `n` | 읽지 않음(총 검색 수) |
| `zero_rate_pct` | 읽지 않음 |
| `last_kst` | 읽지 않음 |
| `zero_then_researched` | 읽지 않음 — 불리언(재검색 여부)이라 `researched_rate` 수치로 바꿔 넣지 않음(기본값 0.0) |

- SQL ⑤ 출력에는 `unique_browsers` 가 없어 큐레이터가 `zero_count` 와 같다고 가정하고 항목에 `unique_browsers_assumed: true` 를 남깁니다. 따라서 점수(`zero_count×1.0 + unique_browsers×1.5 + researched_rate×10.0`)는 라이브 입력 첫 회차에서 잠정값입니다. 정확한 점수가 필요하면 129-A 정책 개정 또는 `unique_browsers` 열을 추가한 확장 쿼리를 별도 작업으로 검토합니다.
- 큐레이터 결과의 `input.data_status` 라벨은 129-A 정책에 적힌 문자열(`synthetic-sample`)이 그대로 남습니다. 실입력 여부는 실행 매니페스트의 입력 SHA-256·`report_date` 로 구분합니다(129-A 정책 파일은 이 작업에서 수정하지 않음).
- 점수·등급·분류는 129-A 정책(`data/policies/129a-zero-result-curation-rules.json`)을 따르며 이 작업에서 수정하지 않습니다.

### 3.6 가드레일

- **draft 전용**: 결과 top-level 과 실행 큐 항목 전부 `status: draft` · `auto_publish: false`. 어댑터가 호출 뒤 다시 검사하고 위반 시 exit 1.
- **읽기 전용**: `data/apps.json`·`data/guides/*.json`·`data/tool-pages.json`·`data/game-data/silver-palace/missions.json`·`data/drafts/118a-zero-result-aliases.json` 의 전후 SHA-256 을 비교해 하나라도 바뀌면 실패 처리.
- **PII**: 129-A `search_pii_guard` 가 80자 절단 전 원문에서 검사 → `[PII:kind]` 마스킹 후 큐 제외. 표준출력·매니페스트에는 검색어 원문을 쓰지 않습니다.
- **합성 표본 거부**: `data/drafts/` 경로 입력은 exit 2. 실측 로그를 만들어 넣지 않습니다.

### 3.7 주간 운영 예시

```bash
# 1) 입력 검증
python3 scripts/run_zero_result_curation_pipeline.py \
  --input work/weekly-zero-results-2026-12-26.csv --dry-run

# 2) 큐레이션 실행 (기준일 D = 2026-12-26)
python3 scripts/run_zero_result_curation_pipeline.py \
  --input work/weekly-zero-results-2026-12-26.csv \
  --out-dir reports/142a-curation --run-id 2026-12-26 \
  --report-date 2026-12-26 --as-of "2026-12-26T09:00:00+09:00"
```

- 권장 주기: 매주 월요일 09:00 KST, 직전 14일 KST 창(최소 7일 쌓인 뒤). 자동 스케줄(크론) 등록은 이번 범위 밖이며 사용자 승인이 필요합니다.
- 결과 검수: `alias_add`(기존 별칭 보강) → `faq_add` → `new_guide_draft` 순서로 사람이 공식 출처를 확인한 뒤 별도 PR 로 반영합니다.

---

## 4. 에버그린 FAQ 초안 5편 — `data/drafts/142a-evergreen-faq-drafts.json`

> 스키마 `nexa-evergreen-faq-drafts` · `batch: 142-A` · `status: draft` · `auto_publish: false` · `wired_into_build: false` · `reference_date_kst: 2026-12-26` · `base_source_commit: 7fa6f398cd7eceee0bdc5ee1da67885fb737236d`.
> **발행 전 초안**이며 `data/guides/`·`site/guides/`·`dist/` 사이트맵에 반영되지 않습니다(빌드·검색 색인 변동 0).

| # | slug | 게임 | 제목(ko) | 대상 키워드(ko) | 확인된 공식 출처 |
|---|---|---|---|---|---|
| 1 | `starrail-warp-pity-faq` | starrail | 붕괴: 스타레일 워프 천장·확정·이월 규칙 FAQ | 스타레일 천장·붕괴 스타레일 워프·광추 천장·90천장·확정·성옥 계산기 | `hsr.hoyoverse.com/ko-kr/news/public`(공시 확률) · HoYoverse 고객센터 워프 천장 문서 |
| 2 | `pokemon-type-chart-faq` | pokemon | 포켓몬 챔피언스 18타입 상성·4배 약점 FAQ | 포켓몬 상성표·챔피언스 상성·4배 약점·타입 상성·반감 무효·상성 계산기 | `champions-news.pokemon-home.com/ko/page/878.html`(공식 공지) · PokeAPI 대조표(커뮤니티/데이터) |
| 3 | `tft-item-combining-faq` | tft | 롤토체스 아이템 조합·부품 용어 FAQ (세트 19) | 롤토체스 아이템 조합·아이템 조합표·부품·조합 계산기·세트 19 아이템 | `teamfighttactics.leagueoflegends.com/ko-kr/news/game-updates/teamfight-tactics-patch-19-2/` · 세트 19 개요 |
| 4 | `genshin-elemental-reaction-faq` | genshin | 원신 원소 반응 종류·배율 용어 FAQ | 원신 원소 반응·반응 배율·증발 배율·융해 배율·촉진 계수·원소 반응표 | `genshin.hoyoverse.com/ko/news/detail/168312`(7.3) · `detail/167187`(7.2) · 커뮤니티 계수 교차 확인 |
| 5 | `game-redeem-code-howto-faq` | codes | 게임 리딤 코드 입력 방법·상태 구분 FAQ | 게임 리딤 코드 입력·원신/스타레일/명조/실버 팰리스 쿠폰 입력·이상한 소포·만료 | 실버 팰리스 공식 gift 페이지 · 원신·스타레일 공식 gift 페이지 · 포켓몬코리아 공식 페이지 · 명조 공식 사이트 |

### 4.1 주제 선정 근거 — 중복 없음

- **124-A 초안 5편**과 겹치지 않습니다: 메이플 스타포스 15~22성, 원신 기원 천장·별빛 포착, 스타레일 유물·광추 우선순위, 명조 별의 소리·에코 루틴, 실버 팰리스 초반 막히는 지점.
- **기존 발행 가이드 28편**(102-A 에버그린 3편 포함)과 slug·제목·주제가 겹치지 않습니다. 특히 원신은 기원 천장(124-A)이 아니라 **원소 반응**, 스타레일은 유물·광추(124-A)가 아니라 **워프 천장 규칙**, 실버 팰리스가 아니라 **5게임 공통 리딤 코드 입력 흐름**을 다룹니다.
- **118-A 아웃라인 초안 3편**(포켓몬 챔피언스 2027 글로벌 챌린지 · 명조 4.0 신 연방 지도 · 포켓몬 레귤레이션 M-D)과 주제가 겹치지 않습니다. 포켓몬 편은 규정·기간이 아니라 **18타입 상성 규칙**만 다룹니다.
- 검증되지 않은 임의 수치 없음 — **공식 규칙·용어·탐색 흐름 중심**:
  - 스타레일: 캐릭터 90·0.600%(종합 1.600%)·50:50, 광추 80·0.800%(종합 1.870%)·75:25, 뭇별 90·0.600%, 4성 10회, 1회 160성옥·최악 180/160회 — 공식 확률 공지·고객센터 문서와 허브 계산기 값.
  - 포켓몬: 18타입·2배/0.5배/0배·복합 타입 4배/0.25배 — 허브 상성표(PokeAPI 전수 대조·불일치 0)에서 뽑은 예시만.
  - 롤토체스: 부품 8종·완성 아이템 36종·부품 주 능력치 — 허브 세트 19·패치 19.2(2026-12-26 확인) 데이터. 아이템 효과 수치는 단정하지 않음.
  - 원신: 증폭 1.5/2.0배, 격변·격화 계수 — 허브 데이터(2026-12-23 검증, 격변 계수 5.2 이후 값).
  - 리딤 코드: 게임별 입력 경로·상태 구분·확인 순서만 — `/codes/` 입력 방법 탭과 공식 페이지.
- 모든 초안에 3언어 `title` · `meta_description`(≤160자) · `target_keywords` · `summary_3lines` · `sections`(H2+표+`limits`) · `faq` 5문항 · `related_tools` · `internal_links` · `source_refs` · `unverified` 가 들어 있고, `internal_links`·`related_tools` 는 실제 빌드된 허브·도구·가이드·앵커만 가리킵니다(테스트가 `dist/` 와 `site/extra/<hub>/index.html` 의 `id` 를 확인).

### 4.2 발행(promotion) 전 체크리스트

1. `data/drafts/142a-evergreen-faq-drafts.json` 의 해당 편을 `data/guides/<slug>.json` 으로 옮긴다.
2. `Guide` 필수 필드를 채운다: `published_at`·`updated_at`(YYYY-MM-DD), `tags`, `summary`(3언어 각 1문자열 — `summary_3lines` 를 합쳐 160자 이내 권장), `sources`(`source_refs` 의 공식·커뮤니티 출처).
3. `status`·`auto_publish`·`target_keywords`·`related_tools`·`internal_links`·`unverified` 는 초안 전용 메타로 남겨도 `Guide` 가 읽지 않는다.
4. 발행 직전에 `source_refs` 의 공식 URL·확인일과 버전(스타레일·원신·롤토체스 패치)을 다시 확인하고, `unverified` 에 적은 항목을 해소하거나 그대로 고지한다.
5. `python3 scripts/build.py --clean` → `python3 scripts/check_build.py` → `python3 tests/run_js_tests.py` → `python3 scripts/audit_seo_indexing.py` → `pytest tests/142a/` → 사이트맵에 `/<lang>/guides/<slug>/` 3개가 추가됐는지 확인.

---

## 5. 검증 결과

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 · 전체 HTML 162개 생성 |
| `python3 scripts/check_build.py` | 오류 0 · 경고 0 (기준선과 동일) |
| `python3 tests/run_js_tests.py` | 모든 스크립트 OK |
| `python3 scripts/audit_seo_indexing.py` | **status pass · 오류 0 · 경고 18(권고) · 체크 35/35** |
| `pytest tests/142a/ -q` | 전부 통과 (초안 스키마·링크·출처, 점검 스크립트 현재 dist + 합성 오류 탐지, 파이프라인 어댑터 정상·거부·가드레일, 문서 토큰) |
| CI | PR `Build and test` ✅ · `screenshots` ✅ |

- `tests/142a/test_142a_seo_and_drafts.py` 의 합성 입력은 **테스트 안에서 만드는 픽스처**이며 저장소에 실측 로그로 남기지 않습니다. 합성 dist 로 robots `Disallow: /api/` 누락·전체 차단, sitemap 중복·noindex·누락·쿼리·`/api/`, title·description 중복/누락, canonical 불일치, hreflang 비상호, JSON-LD 파싱 오류·중복 `@type`/블록, meta refresh 대상 누락, 초안 slug 유출이 모두 오류로 잡히는지 확인합니다.

---

## 6. 남은 일·한계

- **외부 콘솔 미확인**: Google Search Console·네이버 서치어드바이저의 실제 색인 수·사이트맵 제출·수집 요청 결과는 로그인 필요 — **사용자 확인 필요**(§2.4). 이 작업은 로컬 `dist/` 기준으로만 검증했습니다.
- **Supabase 실측 미수집**: 0건 검색어 파이프라인은 운영 어댑터·런북까지이며, 실제 14일 KST 데이터가 쌓인 뒤 첫 주간 실행에서 `unique_browsers` 부재(가정값)·`researched_rate` 기본값 0.0·`data_status` 라벨을 검수해야 합니다.
- **발행·스케줄 없음**: FAQ 초안 5편은 `status: draft`, `auto_publish: false` 이며 자동 발행·크론 등록을 하지 않았습니다.
- **병합·운영 배포 없음**: Draft PR 만 생성합니다. 병합·배포는 사용자·메인 승인 몫입니다.
- 권고 경고 18건(긴 title 7 · 짧은 zh description 11)은 이 작업 범위 밖 콘텐츠 수정 사항입니다.
