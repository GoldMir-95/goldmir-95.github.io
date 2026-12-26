# 140-A — 정적 v1 최종 마감: 3대 허브 스키마 통일 · LoL 기준일 최신화 · 배너 빌드 연동 · Next.js 이관 게이트

- 작업: NEXA `140-A` (피클 담당 · Issue #32, 140차 지시 보드 §2)
- 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 15:50 KST `PR #248·#249·#250·#251` 통합 배포본)
- 작업 브랜치: `feat/140a-schema-sync-banner-build-and-gate` (base `source`)
- 스택: **PR #253(`134-A`, 스키마·링크 감사) + PR #252(`135-A`, 큐레이션·배너 자동화)를 브랜치에 merge 해 포함**했다(원본 브랜치 무수정 · Draft PR 본문에 `#252·#253 포함 스택` 명시).
- 원칙: **Draft PR 생성까지만** — 병합·운영 배포 없음 · `dist/**` 커밋 없음 · 140-B(`PR #254`)의 UI 레이아웃/CSS(`nexa-132b.*`·`site/extra/*` CSS) 무수정.

---

## 0. 요약 (5줄)

1. **패키지 1 — 스키마 불일치 D-1~D-12 정리**: `core-hub-meta v1.0` 기준으로 3대 허브 원본에 표준 필드를 추가/정렬했다 — TFT `meta.json` `checked_at`+상위 `sources[]` 6개(OP.GG·DDragon base 4·패치 노트), 실버 팰리스 `meta.json` `schema_version "1.0"`·`patch_version`·`sources[]`·`name.zh-Hant`·`sections_checked_at`, `attributes.json` `checked_at`, `facts.json` `checked_at`+`sources`, `missions.json` `checked_at`+`sources[]`(고유 22), `puzzle-guides.json` `checked_at`. 실버 팰리스를 `data/patch-pipeline.json` 에 정식 등재(1.0 · 2026-12-15 · 공식 뉴스 · stale 14일)하고 `patch_pipeline_check.py` 에 편입, LoL 가이드 `game: null → "lol"` 보정(`build.py` Guide 가 EXTRA_APPS slug 허용).
2. **패키지 2 — LoL 증바람 기준일 최신화**: 공식 26.24 패치 노트가 2026년 마지막 패치이고 다음 패치 27.1은 2027-01-06(PT)=2027-01-07(KST) 예정임을 재확인(변동 없음) → `dataChecked.date` `2026-12-15 → 2026-12-26`(+표준 `checked_at`·`patch_version`), 허브 본문 데이터 확인일 5곳·앱 `updated`·`tool-pages.json`·`patch-pipeline.checked_at`·`docs/099a` 스냅샷을 연쇄 동기화. 14일 stale 임박(11일 경과) 해소 — 경과 0일.
3. **패키지 3 — 배너 빌드 연동 & 링크 재감사**: `scripts/build.py` 에 `build_generated_data()` 를 추가해 `data/generated/home-alerts-banner.json` 을 `dist/data/generated/home-alerts-banner.json` 으로 노출(140-B `nexa-132b.js` 가 홈에서 `../data/generated/home-alerts-banner.json` 으로 읽는 경로와 일치). 누락·손상(kind 불일치·banners 배열 없음·JSON 파싱 오류)이면 경고 + **빈 배너 안전 폴백**을 쓰고, `check_build.py` 도 이 산출물을 점검한다. `audit_core_hub_links.py --strict` 재실측: **고유 URL 472개 · 200 OK 457 · 리다이렉트→200 1 · 봇 차단 6 · CDN 디렉터리 접두사 403 8 · 깨진 링크 0**(PR #248 시너지 아이콘 21 URL 포함 21/21 200 OK).
4. **패키지 4 — Next.js 이관 사전 게이트**: `scripts/verify_nextjs_migration_ready.py` 단일 명령이 4개 영역 **56개 검사 전부 통과(READY/GO)** — Google Sheets 10열 스키마(missions 52행 · ananta_missions 18열) 14/14 · Supabase RLS(`search_events`·`page_events` anon/authenticated 전 권한 차단) 17/17 · 14일 KST 재검색률 6대 경계 16/16 · PII 37개 변형 차단·정상 검색어 과차단 0 9/9.
5. **검증**: `build.py --clean` rc 0 · `check_build.py` 오류 0·경고 0(콘텐츠 123 · HTML 162) · `run_js_tests.py` 통과 · `pytest tests/140a tests/134a tests/135a tests/128a tests/126a tests/133a` 전수 통과 · `verify_nextjs_migration_ready.py` rc 0 · `audit_core_hub_links.py --strict` rc 0. `dist/**` 미커밋 · `CHANGELOG.md`/`HANDOFF.md` 미수정(140-B 충돌 회피).

---

## 1. 패키지 1 — 134-A 스키마 불일치 D-1~D-12 일괄 정리

표준: `data/schemas/core-hub-meta.schema.json` (`core-hub-meta v1.0`, 134-A). 기존 UI 호환 필드는 **유지**하고 표준 필드를 추가/정렬해 회귀 0을 보장했다(`x-nexa.resolved_in_140a` 에 항목별 처리 기록).

| ID | 처리 (140-A) | 파일 |
|---|---|---|
| D-1 확인일 필드명 4종 → `checked_at` | TFT `checked_at`(= `meta_checked`), 실버 `missions.json`·`puzzle-guides.json` `checked_at`(= `verified_at`), LoL `dataChecked.checked_at`(= `date`) 추가 — 기존 필드 유지 | `data/tft/meta.json` · `data/game-data/silver-palace/{missions,puzzle-guides}.json` · `site/extra/lol/index.html` |
| D-2 TFT `updated_at_kst` 표시문자열 이중 저장 | `updated_at_kst` 제거 — ISO `updated_at` 하나만 저장(`sync_tft_meta.py` 도 동일하게 생성) | `data/tft/meta.json` · `scripts/sync_tft_meta.py` |
| D-3 실버 스키마 버전 표기 | `meta.json` 에 `schema_version: "1.0"` 문자열 추가(숫자 `schema: 1` 은 `game_data.py` 로더 호환으로 유지) | `data/game-data/silver-palace/meta.json` |
| D-4 실버 누락 출처·확인일 | `meta.json` `sources[]`(공식 사이트·위키 보스 가이드), `attributes.json` `checked_at`, `facts.json` `checked_at`+`sources`, `missions.json` `sources[]`(행별 출처 52건의 고유 URL 22개) | `data/game-data/silver-palace/{meta,attributes,facts,missions}.json` |
| D-5 TFT 상위 출처 없음 | `meta.json` 상위 `sources[]` 6개: OP.GG · Data Dragon `champion`/`tft-champion`/`tft-item`/`tft-trait` base 4종 · TFT 19.2 공식 패치 노트. `sync_tft_meta.py::_standard_sources()` 가 생성 | `data/tft/meta.json` · `scripts/sync_tft_meta.py` |
| D-6 실버 날짜 4갈래 | 대표 확인일은 `meta.checked_at`(2026-12-15) 하나로 고정하고 **섹션별 확인일**을 `meta.sections_checked_at` 에 명시(character/attribute/boss/missions 12-15 · 게이트 보스 4행 12-16 · 퍼즐 확장 12-26). 허브 문구·`apps.json` `updated` 12-16 은 140-B 소유 파일이라 유지 — 게이트 보스 4행 재확인일과 일치. 표준 레코드 `notes` 에 요약 | `data/game-data/silver-palace/meta.json` · `scripts/audit_core_hub_links.py` |
| D-7 LoL 날짜 차이·신선도 | **패키지 2** 에서 12-15 → 12-26 동기화 | 아래 §2 |
| D-8 버전 의미 차이 | 표준 `patch_version` = 게임 패치(TFT 19.2 · 실버 1.0 · LoL 26.24). 실버 `patch_version: "1.0"` 별칭 추가(기존 `game_version` 유지), LoL `dataChecked.patch_version: "26.24"` 별칭 추가(기존 `patch` 유지). DDragon·증강 보조 버전은 보조 필드 유지 | 위 파일들 |
| D-9 실버 팰리스 패치 파이프라인 미등재 | `data/patch-pipeline.json` `games.silver-palace` 등재 — `version 1.0` · `checked_at 2026-12-15` · `source_url https://silverpalace.elementagames.com/ko-kr/news`(HTTP 200 실측) · `next_patch_at null`+`next_patch_note`(추정 금지) · `stale_after_days 14`. `patch_pipeline_check.py` 의 `HUBS`·`PIPELINE_GAMES` 편입(허브 인라인 JSON 이 없어 SSOT `meta.json` 을 원본으로 읽음). `audit_core_hub_links.py` 매니페스트에도 `patch_pipeline: ["silver-palace"]` 추가 | `data/patch-pipeline.json` · `scripts/patch_pipeline_check.py` · `scripts/audit_core_hub_links.py` |
| D-10 LoL 가이드 `game: null` | `game: "lol"` 보정. `build.py` `Guide` 가 `EXTRA_APPS` slug 도 허용하고, 가이드 게임 라벨/RSS 카테고리/검색 색인에서 `by_slug` 에 없는 독립 허브 slug 를 안전 처리(`guide_game_label`) | `data/guides/lol-aram-mayhem-augment-guide.json` · `scripts/build.py` |
| D-11 실버 `name` 2언어 | `meta.json` `name.zh-Hant: "白銀之城"` 추가(`apps.json` 3언어 기준과 통일) | `data/game-data/silver-palace/meta.json` |
| D-12 실버 허브 인라인 메타 없음 | 140-B UI 파일(`site/extra/silver-palace/index.html`) 소유 — 손대지 않았다. 기계 판독 값은 번들 `dist/assets/data/game-data/silver-palace.js` 의 `meta.checked_at`·`patch_version`·`sections_checked_at` 로 제공(140-B 인계) | — (문서화) |

표준 레코드 투영(`python3 scripts/audit_core_hub_links.py --meta`): TFT `19.2 · 2026-12-26 · sources 6` · 실버 `1.0 · 2026-12-15 · sources 35`(+`notes` 섹션 확인일) · LoL `26.24 · 2026-12-26 · sources 6` — **스키마 검증 0 errors**.

---

## 2. 패키지 2 — LoL 증바람 기준일 최신화 (`2026-12-15 → 2026-12-26`)

- **공식 변동 없음 확인(2026-12-26 KST)**: Riot 공식 26.24 패치 노트(`leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/`, HTTP 200)는 "Welcome to the **last patch of 2026**" 이며 다음 패치 **27.1 은 2027-01-06(PT) → KST 2027-01-07** 예정(26.24 Ranked 시즌 종료 2027-01-06 23:59 로컬). 26.24 이후 새 패치·핫픽스 공지 없음 → 기존 패치 26.24·증강 데이터는 그대로 유효하므로 `dataChecked.date` 만 재확인일로 동기화.
- 변경:
  - `site/extra/lol/index.html` — `#lol-data.dataChecked.date` `2026-12-26` + 표준 `checked_at`·`patch_version` 별칭 추가, 데이터 확인일 본문 **5곳**(탭바 메타·데이터 노트·증강 출처 노트·FAQ·푸터)과 JSON-LD 확인일, JS 폴백 날짜 갱신. (LCK 순위 스냅샷 3곳은 2026-12-15 그대로 — 별도 스냅샷 날짜. CSS·레이아웃 수정 0.)
  - `data/apps.json` `apps.lol.updated` → `2026-12-26`
  - `data/tool-pages.json` `updated_at` · `lol-aram-augment-tier.updated` → `2026-12-26` (도구 페이지 dateModified·sitemap lastmod·"업데이트" 표기 연쇄)
  - `data/patch-pipeline.json` `games.lol.checked_at` → `2026-12-26`
  - `docs/099a-next-seo-data.md` LoL 블록 `data_meta.hub_checked` → `2026-12-26`(source note 문구 포함)
  - `data/generated/home-alerts-banner.json` — 15:00 KST 스냅샷 재생성(LoL 최근 72시간 업데이트 배너 1건 추가 → **배너 7개**)
  - `reports/134a-core-hub-link-audit.json` — 16:21 KST 재실측 스냅샷
  - `docs/128a-…md` `<!-- 128A-PIPELINE -->` · `docs/123a-…md` `<!-- 123A-AUDIT -->` 스냅샷 재생성(실버 팰리스 등재·LoL 기준일 반영)
- 회귀 테스트 갱신: `tests/099a`(독립 실행) · `tests/099c` · `tests/123a` · `tests/127a` · `tests/128a` · `tests/134a` · `tests/135a` · `tests/087b`(LoL 탭바 메타 날짜 1줄) · `tests/run_js_tests.py`(045-C — 실버`updated`는 12-16 유지).

---

## 3. 패키지 3 — `home-alerts-banner.json` 빌드 파이프라인 연동 & 외부 링크 재감사

### 3.1 빌드 연동 (`scripts/build.py` · `scripts/check_build.py`)

- `Site.build_generated_data()` (main 에서 `build_search_index()` 뒤 호출):
  - 원본 `data/generated/home-alerts-banner.json` → **`dist/data/generated/home-alerts-banner.json`** 로 **원본 바이트 그대로** 복사. 140-B(PR #254) `nexa-132b.js` 가 홈(`/ko/`)에서 fetch 하는 `../data/generated/home-alerts-banner.json` 과 같은 표준 경로다.
  - 무결성 검사 `validate_home_alerts_banner(payload)`: JSON 객체 · `kind == "nexa-home-alerts-banner"` · `banners` 배열(각 항목 `id` 있는 객체) · `sections` 객체.
  - **빌드 가드**: 누락·JSON 파싱 오류·kind 불일치·banners 배열 없음이면 `Site.warnings` 에 사유를 남겨 `[build] 경고:` 로 출력하고, `empty_home_alerts_banner()` **빈 배너 안전 폴백**(같은 kind · `banners: []` · 빈 sections · `status: "fallback-empty"` · `fallback.reason`)을 써서 140-B 가 fetch 해도 404·파싱 오류가 나지 않게 한다(빌드는 계속 진행).
  - `check_build.py::check_generated_data()` — `dist/data/generated/home-alerts-banner.json` 존재·파싱·kind·`banners` 배열 점검(빌드 산출물 누락을 오류로 잡음).
- 빌드 로그: `생성 데이터 1개` · `check_build.py` 오류 0 · 경고 0.

### 3.2 외부 링크 재감사 (`audit_core_hub_links.py --strict`, 2026-12-26 16:21 KST 실측)

| 구분 | 전체 | TFT | 실버 팰리스 | LoL 증바람 |
|---|---|---|---|---|
| 고유 URL | **472** | 139 | 63 | 287 |
| 200 OK(직접) | **457** | 134 | 60 | 280 |
| 리다이렉트→200 | 1 | 0 | 0 | 1 |
| 봇 차단(Cloudflare 403) | 6 | 1 | 3 | 2 |
| CDN 디렉터리 접두사(403) | 8 | 4 | 0 | 4 |
| **깨진 링크**(404·DNS·invalid) | **0** | 0 | 0 | 0 |
| 5xx / 타임아웃 / 잘못된 URL | 0 / 0 / 0 | 0 | 0 | 0 |

- 134-A 스냅샷(450 URL) 대비 +22: **PR #248 공식 시너지 아이콘 21 URL**(`ddragon…/16.24.1/img/tft-trait/DA_*.png`) **21/21 200 OK** + `tft-trait` base 접두사 1개(403 S3 디렉터리 목록 비공개 — 정상 base, `prefix_dir_denied`). 실버 공식 뉴스 URL(patch-pipeline `source_url`)도 200 OK 로 감사 대상에 포함됐다(기존 실버 URL 중복 1건과 상쇄).
- 비-200 15건 = Cloudflare 봇 차단 6 + S3 디렉터리 접두사 403 8 + GitHub 로그인 리다이렉트 1 — 전부 정상(깨진 링크 아님). `--strict` exit 0.

---

## 4. 패키지 4 — Next.js 실서비스 이관 사전 게이트 (`scripts/verify_nextjs_migration_ready.py`)

단일 명령 `python3 scripts/verify_nextjs_migration_ready.py [--json] [--verbose]` — 오프라인·읽기 전용. 결과 **56/56 검사 통과 · READY(GO)**.

| 영역 | 검사 | 내용 |
|---|---|---|
| 1) Google Sheets 10열 스키마 | 14/14 | 실버 `missions` 52행 10열(109-A) 검증·왕복 무손실·published/draft 필터 / ANANTA `ananta_missions` 18열(공통 10 + 확장 8) sample 검증·왕복 무손실·slug 불변·published `official_source_url` 필수 / 두 시트 `base_10` 이름·순서 일치(단일 출처 대조) |
| 2) Supabase RLS | 17/17 | `rls_policy_audit.audit_schema()` high 0 · `search_events`·`page_events` RLS 활성 · anon/authenticated × select/insert/update/delete **전부 false** · service_role INSERT 만 허용(`page_events` 는 append-only: update/delete false) · 공개 permissive 정책 0 · RESTRICTIVE deny 정책(using/with check false) · revoke/grant·PII 트리거 원문 대조 |
| 3) 14일 KST 재검색률 6대 경계 | 16/16 | `kpi_report_125a.compute_research_rate()` 로 ① 당일(0일) 제외 ② +1일 00:00:00 KST 포함 ③ +14일 23:59:59 KST 포함 ④ +15일 00:00:00 KST 제외 ⑤ 관찰 미완료 브라우저(first_seen > D-14) 분모 제외(+ first_seen = D-14 경계 포함) ⑥ `is_test=true` 제외(0건·재검색) ⑦ `results<0` 제외(분모·재검색·unknown 별도 집계). 합성 종합 분모 6·재검색 2·33.33%·제외 건수 일치 + `analytics.sql`·`analytics_reports_5.sql` 경계식 정적 대조 |
| 4) PII 30+ 변형 차단 | 9/9 | `search_pii_guard` 로 **37개 변형** 전부 차단(sanitize_query → None): 이메일 7(대문자·태그·전각@·전각문자·문장 속·80자 밖) · URL 6 · 전화 13(하이픈·공백·점·괄호·전각·국내/대표/국제) · 주민번호 4 · 카드 5 · 긴 숫자열 2. 정상 게임 검색어 16개 과차단 0 · 80자 절단 정책 유지 |

실행 결과(요약):

```
[PASS] Google Sheets 10열 스키마 (missions · ananta_missions) (14/14)
[PASS] Supabase RLS 정책 (search_events · page_events anon/authenticated 차단) (17/17)
[PASS] 14일 KST 재검색률 6대 경계 조건 (16/16)
[PASS] PII 30+ 변형 차단 (이메일·전화·URL·주민번호·카드·하이픈/공백/전각 변형) (9/9)
결과: 56/56 검사 통과 · READY(GO)
```

---

## 5. 변경 파일 · 충돌 경계

- 데이터: `data/tft/meta.json`, `data/game-data/silver-palace/{meta,attributes,facts,missions,puzzle-guides}.json`, `data/patch-pipeline.json`, `data/apps.json`, `data/tool-pages.json`, `data/guides/lol-aram-mayhem-augment-guide.json`, `data/schemas/core-hub-meta.schema.json`, `data/generated/home-alerts-banner.json`
- 스크립트: `scripts/build.py`, `scripts/check_build.py`, `scripts/sync_tft_meta.py`, `scripts/patch_pipeline_check.py`, `scripts/audit_core_hub_links.py`, 신규 `scripts/verify_nextjs_migration_ready.py`
- 허브 HTML: `site/extra/lol/index.html` **데이터 확인일(JSON 블록·본문 5곳·JSON-LD·JS 폴백)만** — CSS·레이아웃 무수정(140-B PR #254 변경 영역과 겹치지 않음)
- 문서·리포트: 신규 이 문서, `docs/099a-next-seo-data.md`(LoL 확인일), `docs/123a-…md`·`docs/128a-…md` 스냅샷 재생성, `docs/135a-…md` 배너 7개 반영, `reports/134a-core-hub-link-audit.json`, `reports/135a-alert-banners-2026-12-26.md`
- 테스트: 신규 `tests/140a/`, 갱신 `tests/134a`(비-URL 텍스트 라벨 `_walk_url_fields` 구분 · 실버 파이프라인 등재 반영) · `tests/135a` · `tests/128a` · `tests/099a` · `tests/099c` · `tests/123a` · `tests/127a` · `tests/087b` · `tests/run_js_tests.py`
- **미수정**: `dist/**`(커밋 안 함) · `site/static/css/nexa-132b.css` · `site/static/js/nexa-132b.js` · `site/extra/{tft,my,silver-palace}/index.html` · `CHANGELOG.md` · `HANDOFF.md` · PR #252/#253 원본 브랜치

---

## 6. 검증 로그 (이 브랜치)

```
python3 scripts/build.py --clean                     → rc 0 (생성 데이터 1개 · 파일 265개)
python3 scripts/check_build.py                       → 오류 0 · 경고 0 (콘텐츠 123 · HTML 162)
python3 tests/run_js_tests.py                        → 모든 스크립트 동작 확인
pytest tests/140a tests/134a tests/135a tests/128a tests/126a tests/133a → 전수 통과
python3 tests/099a/test_099a_seo_data.py             → 395 passed · 0 failed
python3 scripts/verify_nextjs_migration_ready.py     → 56/56 READY(GO) · rc 0
python3 scripts/audit_core_hub_links.py --strict     → 고유 472 · 깨진 링크 0 · rc 0
python3 scripts/audit_core_hub_links.py --meta       → core-hub-meta v1.0 검증 OK (3허브)
python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --strict → error 0 · warn 0 · info 5 · rc 0
```
