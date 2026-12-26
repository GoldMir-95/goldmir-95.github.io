# 151-A — 운영 분석 SQL · SEO 색인 점검기 · Supabase Auth JWT · 크로스 플랫폼 명함 API · Flag 토글 CLI

- 작업: NEXA `150-A`(운영 분석 SQL·SEO 색인 점검) + `151-A`(Supabase Auth JWT 전환·크로스 플랫폼 게이머 명함·1차 KPI Flag 토글 CLI)
- 담당: 피클 · GitHub Issue #32 · Draft PR (base `source`, 기준 `7fa6f398cd7eceee0bdc5ee1da67885fb737236d`)
- 브랜치: `feat/150a-151a-ops-sql-auth-profile`
- 상태: **Draft — 병합·운영 배포 없음.** 운영 Supabase 프로젝트·Google Search Console·네이버 서치어드바이저 실연결은 하지 않았고, 실제 DB·콘솔 적용 전 승인이 필요하다.

## 0. 산출물

| 파일 | 내용 |
|---|---|
| `nextjs-app/supabase/analytics_daily_ops.sql` | 일일 운영 분석 통합 쿼리 **6종**(SELECT 전용): ① 일별 UV/PV ② 유입경로 6채널 ③ 인기 공략 TOP 20 ④ 실측 0건 검색어 TOP 20(+④-b 요약) ⑤ 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI |
| `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | 크로스 플랫폼 명함 테이블 `public.gamer_identity_cards` — PII 컬럼 0 · 기본 거부 RLS · service_role 전용 · 자가 인증 차단 트리거 |
| `scripts/check_seo_indexing.py` | 색인 누락 0건 점검기 — `robots.txt` · `sitemap.xml` · `dist/` HTML canonical/title/meta description 중복 0 · GSC/네이버 내보내기 대조 |
| `scripts/toggle_ugc_flag.py` | 1차 KPI 판정 결과(`evaluate_kpi_gate.py --format json`, 지시서 별칭 `evaluate_phase1_kpi.py`) → `ugc_enabled_games` 안전 토글 CLI (dry-run 기본 · PASS 미달 게임 활성화 차단) |
| `nextjs-app/src/lib/supabase-auth.ts` | Supabase Auth JWT 검증 헬퍼 (Discord · Google · Kakao OAuth 대비 · HS256/JWKS RS256/ES256 · fail-closed 401) |
| `nextjs-app/src/app/api/profile/cross-platform/route.ts` | `GET/PUT/POST /api/profile/cross-platform` — 미인증 쓰기 401 · 타인 핸들 403 · 스팀·라이엇·모바일 UID 통합 명함 · PII 감사 |
| `tests/151a/test_151a_ops_auth_profile.py` | 회귀 테스트 (pglast · 합성 dist · CLI · Node 22 런타임 하네스) |
| `tests/113a/test_113a_migration_map.py` | `*.sql` 스냅샷 1블록 갱신 — 정본 3개 유지 + `nextjs-app/supabase/`·`supabase/migrations/` 신규 SQL 허용 |

무수정: `dist/**`(커밋 안 함) · `site/**` · `data/**` · `scripts/build.py` · `CHANGELOG.md` · `HANDOFF.md` · 뮤즈 독점 파일(`nextjs-app/src/components/**`, `**/page.tsx`, `layout.tsx`, `globals.css`) · 병렬 PR(147/148-A `auth-adapter.ts`·`/api/reports`·`/api/tips`, 149-A `nextjs-app/` 001·lib, 152-A `overlay-app/desktop/`·`004_…sql`) 파일 0건.

---

## 1. `nextjs-app/supabase/analytics_daily_ops.sql` — 일일 운영 분석 6종

원천은 149-A `nextjs-app/supabase/migrations/001_init_production.sql` 의 `public.page_views`(익명 페이지 조회, append-only) · `public.search_events`(익명 검색 로그)다. 122-A `supabase/analytics_reports_5.sql` 과 같은 **KST 반열린 창** `[D-13 00:00:00 KST, D+1 00:00:00 KST)` 14일 · `is_test=true` 제외 · `results<0`(unknown) 제외 규칙을 쓰고, 파라미터는 `$1::date`(기준일 D, KST)다.

| 절 | 내용 | 원천 |
|---|---|---|
| ① | **일별 UV/PV** — KST 달력일 14개(`generate_series(0,13)`), 빈 날 0행 포함, `pv=count(*)`, `uv=count(distinct browser_id)` | `page_views` |
| ② | **유입경로 6채널** — `google` · `naver` · `dcinside` · `arca_live` · `direct` · `utm` (+ `internal` · `other` 잔여 버킷, 항상 8행 고정 순서) · `share_pct`(전체 PV 대비, round 2) | `page_views` |
| ③ | **인기 공략 TOP 20** — `^/(ko\|en\|zh-hant)/guides/<slug>/?$` 경로→`guide_slug`, 언어 합산, `views DESC, unique_browsers DESC, guide_slug C` 정렬, `rank <= 20` | `page_views` |
| ④ | **실측 0건 검색어 TOP 20** — `results = 0` 이 실제 기록된 검색어(unknown·test·PII 마스킹 제외), 1자 검색어 제외, `zero_results DESC, n DESC, last_at DESC, query_norm C`, `limit 20`, `zero_then_researched`(그 검색어의 0건 이벤트 뒤 +1~+14일 KST 재검색 여부) | `search_events` |
| ④-b | 0건 TOP 20 제외·분리 요약 — `masked_events_excluded` · `unknown_results_events` · `test_events_excluded` · `zero_result_events` · `one_char_terms`/`one_char_n`/`one_char_zero_results` | `search_events` |
| ⑤ | **14일 KST 재검색률 코호트**(관찰 완료 브라우저 = 전체 이력 `first_seen <= D-14`) + **첫 검색 브라우저 KPI**(`first_search_browsers` · `new_first_seen_browsers`) — `zero_result_events` · `researched_events` · `researched_rate_pct` · 제외 건수 4종 | `search_events` |

유입경로 판정 순서(결정적): ① `utm_source` 또는 `utm_medium` 있음 → `utm` ② referrer 없음 → `direct` ③ 운영 도메인(`goldmir-95.github.io`, `internal`) → `internal` ④ `google.*`/`*.google.*` → `google` ⑤ `naver.*`/`*.naver.*` → `naver` ⑥ `dcinside.*`/`*.dcinside.*` → `dcinside` ⑦ `arca.live` → `arca_live` ⑧ 그 외 → `other`. `referrer_host` 는 방어적으로 소문자·스킴·경로·포트·선행 `www.` 를 한 번 더 제거한다.

검증: `pglast` 로 **6개 Statement 모두 `SelectStmt`** 파싱 확인 · `insert/update/delete/create/drop/alter/grant/revoke` 토큰 0(읽기 전용) · PII 컬럼 참조 0 · 경계값(199/200 · 14.9/15.0 · +1/+15일 · D-14) Python 레퍼런스 교차 확인. **실제 Postgres 서버 실행은 미검증**(로컬 서버 바이너리 없음) — 운영 DB 에서 `$1::date` 를 리터럴로 바꿔 실행 전 승인 필요.

> Supabase SQL Editor 에서는 `$1` 바인딩이 없으므로 `$1::date` 를 `date '2026-12-26'` 같은 리터럴로 바꿔 절별로 실행한다.

---

## 2. `005_gamer_identity_cards.sql` — 크로스 플랫폼 명함 테이블

`nextjs-app/src/app/api/profile/cross-platform/route.ts` 가 service_role 로만 쓰는 명함 저장소다. 144-A `003_lfg_and_profiles.sql` 의 `gamer_profiles`(핸들·표시 이름·고정 게임 등 최소 프로필)와 역할이 달라 **별도 마이그레이션(005)** 으로 분리했다(파일 충돌 0).

- 컬럼: `handle`(PK) · `auth_user_id`(uuid unique — JWT `sub`) · `provider` · `display_name` · `preferred_langs` · `timezone` · `pinned_game` · `favorite_games` · `daily_routine` · `owned_characters`(jsonb ≤30) · `linked_accounts`(jsonb ≤10) · `visibility` · `consent_version` · `deletion_requested_at` · `created_at`/`updated_at`
- **PII 미수집 감사**: 실명·전화번호·이메일·주소·주민번호·생년월일·IP·User-Agent·비밀번호·토큰 컬럼 **0개**. 자유 텍스트는 `display_name` 하나(PII/XSS CHECK + 트리거). `owned_characters`/`linked_accounts` jsonb 안에 금지 PII 키(`email`·`phone`·`real_name`·`full_name`·`name`·`address`·`rrn`·`resident_number`·`birthdate`·`birthday`·`password`·`token`·`access_token`·`refresh_token`·`oauth_token` 등)가 있으면 `gamer_identity_cards_no_pii_keys` CHECK 위반.
- **자가 인증 금지**: BEFORE 트리거가 모든 `linked_accounts[*].verificationStatus` 를 `'unverified'` 로 덮어쓰고 `verifiedAt`·PII 키를 제거한다. `platform` 은 `steam`·`riot`·`mobile_game` 3종만.
- `deletion_requested_at` 값이 있으면 `visibility='private'` 강제(CHECK + 트리거).
- **기본 거부 RLS**: `enable row level security` · `public, anon, authenticated` 테이블 권한 전부 회수 · `service_role` 에만 select/insert/update/delete · `RESTRICTIVE deny` 정책(`using (false)` / `with check (false)`).
- 멱등 DDL · 파일 끝에 검증 SQL ①~⑨(RLS 활성 · 정책 · anon/authenticated 차단 · service_role 허용 · PII 컬럼 0 · 자가 인증 차단 · PII 필드 거부 · anon 실차단 · 삭제 요청 비공개 강제) 주석 블록.

적용 순서: `001_init_production.sql` → (선택) `003` → `005`(이 파일). **미적용 · pglast 구문 검증만**(CHECK 제약 안에 서브쿼리 없음 — 플랫폼 검증은 트리거 루프).

---

## 3. `scripts/check_seo_indexing.py` — 색인 누락 0건 점검기

```
python3 scripts/check_seo_indexing.py
python3 scripts/check_seo_indexing.py --json-out reports/151a-seo-index-check.json --md-out reports/151a-seo-index-check.md
python3 scripts/check_seo_indexing.py --gsc-export gsc-url-inspection.json
python3 scripts/check_seo_indexing.py --naver-export naver-indexed.json
python3 scripts/check_seo_indexing.py --gsc-credentials sa.json --gsc-site https://goldmir-95.github.io/ --gsc-limit 10
```

- **A. `robots.txt`** — `User-agent: *` · `Allow: /` · `Disallow: /api/` · `Sitemap: <origin>/sitemap.xml` · 전체 차단(`Disallow: /`) 금지 · 사이트맵 URL 을 막는 규칙 금지 · 네이버 크롤러(`Yeti`) 전용 그룹 전체 차단 금지
- **B. `sitemap.xml`** — XML 파싱 · `loc` 중복 0 · 운영 오리진 일치 · 쿼리/해시 없음 · `lastmod` · `loc → dist 파일` 존재 · `xhtml:link(hreflang)` 대상 존재
- **C. `dist/` HTML** — 색인 가능 HTML 의 `<title>` 존재·중복 0 · `meta description` 존재·1개·중복 0 · `canonical` 1개·자기 URL 일치·대상 존재·중복 0 · `og:url` = `canonical` · **색인 가능 HTML ↔ sitemap 상호 누락 0**
- **D. 외부 콘솔(선택)** — Google Search Console 은 `--gsc-export`(URL Inspection 내보내기 JSON) 또는 `--gsc-credentials`+`--gsc-site`(URL Inspection API, `cryptography` 있을 때), 네이버 서치어드바이저는 공개 색인 API 가 없어 `--naver-export`(JSON/TXT) 대조. 입력이 없으면 `not_checked_login_required` 로 정직하게 기록한다. 대조에서 sitemap URL 이 색인되지 않았으면 `gsc_index_missing` / `naver_index_missing` 오류로 `index_missing_total > 0`.
  - Google 소유확인 HTML 파일(`google<hex>.html`)은 색인 페이지 메타 점검 대상에서 제외하고 `verification_file` info 로 남긴다.
  - `noindex` 페이지는 색인 가능 HTML 에서 빼고, 사이트맵에 들어 있으면 `sitemap_url_not_indexable` 오류.
- 종료 코드: 오류 0 → 0 · 오류 있음 → 1 · 입력 형식 오류 → 2 (`--strict-warnings` 면 경고도 1). 리포트는 `--json-out`/`--md-out` 지정 경로에만 쓴다.

### 실측 결과 (기준 `source` 빌드)

`python3 scripts/build.py --clean` 뒤 실행 결과:

```
[151-A] 색인 누락 점검 — 오리진 https://goldmir-95.github.io
  sitemap_urls=155 indexable_html=155 errors=0 warnings=0
  index_missing: static=0 external=0 total=0
  GSC=not_checked_login_required NAVER=not_checked_login_required
```

- sitemap URL **155** = 색인 가능 HTML **155** = `dist/` HTML 162 − noindex 6 − Google 소유확인 파일 1. `title`·`meta description`·`canonical` 중복 **0**, canonical 불일치 **0**, hreflang 깨진 대상 **0**.
- 외부 콘솔 실색인 수는 **미확인**(로그인 필요) — 사용자가 GSC/네이버 서치어드바이저에서 내보내거나, 서비스 계정으로 `--gsc-credentials` 조회하면 같은 스크립트가 누락 URL 을 `index_missing` 으로 판정한다.
- 참고로 `<title>` 60자 초과 7건 · `meta description` 50자 미만 11건은 **info**(색인 무관 권고)로 분리했다.
- `source` 에 커밋된 `dist/` 는 12-18 스냅샷(sitemap 128 · robots 에 `/api/` 차단 없음)이라 fresh 빌드와 다르다 — 이 스크립트는 stale dist 에서 `robots_no_api_disallow` 를 잡아낸다(CI 는 `build.py --clean` 뒤 항상 fresh). `dist/**` 는 커밋하지 않았다.

---

## 4. `scripts/toggle_ugc_flag.py` — `ugc_enabled_games` 안전 토글 CLI

150-A `nextjs-app/src/lib/feature-flags.ts` 의 `ugc_enabled_games`(기본 `[]` · 빈 값 = 킬 스위치) 를 1차 KPI 판정 결과에 따라 안전하게 바꾸는 운영 CLI 다.

### 안전 규칙 (fail closed)

1. **PASS 게임만 활성화** — FAIL · PENDING_DATA · 측정값 없음 · 리포트에 없는 게임은 목록에 못 들어간다. `--enable` 에 그런 게임이 있으면 **어떤 파일도 쓰지 않고 종료 코드 3** 으로 차단한다(`blocked[]` 에 `kpi_fail`/`kpi_pending_data`/`unknown_game`/`not_in_report`).
2. **보수적 재계산** — 리포트의 `decision` 문자열만 믿지 않고 수치를 임계치로 다시 계산해 더 보수적인 쪽을 쓴다(첫 검색 브라우저 **199 FAIL / 200 PASS**, 14일 KST 재검색률 **14.9 FAIL / 15.0 PASS**, 비율 0~100 밖·NaN/Inf·비수치 → PENDING_DATA, 값 없이 PASS 라는 리포트 → PENDING_DATA).
3. **현재 목록 정리** — 현재 목록(`--current` 또는 환경변수 `ugc_enabled_games`)에 PASS 가 아닌 게임이 남아 있으면 다음 목록에서 뺀다(`removed_not_pass`). 결과가 비면 `ugc_enabled_games=`(킬 스위치, `action: clear`).
4. **기본 dry-run** — `--apply` 와 출력 대상(`--out` JSON / `--env-file` dotenv / `--github-env` GITHUB_ENV)을 함께 줘야만 파일을 쓴다. `--apply` 만 주면 종료 코드 2.
5. 게임 slug 는 `^[a-z0-9]+(?:-[a-z0-9]+)*$` 만, 중복 제거·정렬.

### 입력 리포트 형태

- A. `evaluate_kpi_gate.py --format json` (143-A · 지시서 별칭 `evaluate_phase1_kpi.py`):
  `{"report_date":"2026-12-26","games":{"tft":{"decision":"PASS","kpis":{"first_search_browsers":{"value":210,"decision":"PASS"},"research_rate_14d_pct":{"value":15.0,"decision":"PASS"}}}}}`
- B. 수치 요약: `{"games":{"tft":{"first_search_browsers":210,"research_rate_14d_pct":15.0}}}` — CLI 가 같은 임계치로 판정
- `--report -` 이면 표준 입력: `python3 scripts/evaluate_kpi_gate.py --format json | python3 scripts/toggle_ugc_flag.py --report -`

### 사용 예

```bash
python3 scripts/toggle_ugc_flag.py --report kpi.json                      # dry-run: PASS 게임 전체 제안
python3 scripts/toggle_ugc_flag.py --report kpi.json --enable tft,lol     # 요청 목록 (PASS 미달이면 차단·종료 3)
python3 scripts/toggle_ugc_flag.py --report kpi.json --current tft --disable tft
python3 scripts/toggle_ugc_flag.py --report kpi.json --clear              # 킬 스위치
python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --out reports/ugc-flag-payload.json
python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --env-file .env.local
python3 scripts/toggle_ugc_flag.py --report kpi.json --apply --github-env "$GITHUB_ENV"
```

출력 예(리포트에 PASS `tft` 뿐일 때): `ugc_enabled_games=tft` · 페이로드 JSON `{schema:"nexa-ugc-flag-toggle", key:"ugc_enabled_games", value:"tft", games:["tft"], previous:[], changed:true, action:"update", blocked:[], eligible:["tft"], games_report:{...}, dry_run, applied}`.

종료 코드: `0` 정상(dry-run 포함) · `2` 입력 오류 · `3` PASS 미달 게임 활성화 시도 차단 · `1` 쓰기 실패.

---

## 5. Supabase Auth JWT 전환 — `nextjs-app/src/lib/supabase-auth.ts`

144-A 프로토타입의 개발용 `x-nexa-handle` 헤더 신원 전달을 Supabase Auth JWT 세션으로 대체한다. **이 모듈은 헤더 핸들을 절대 신뢰하지 않는다**(`LEGACY_HANDLE_HEADER_TRUSTED = false`, 요청에서 읽는 코드 0).

| 환경변수 | 용도 |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | 프로젝트 URL — `iss` 기대값(`${url}/auth/v1`) · JWKS URL(`${url}/auth/v1/.well-known/jwks.json`) 유도 |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | JWKS 조회 시 `apikey` 헤더(선택) |
| `SUPABASE_JWT_SECRET` | HS256(레거시 프로젝트 JWT secret) 서명 검증 — **서버 전용, `NEXT_PUBLIC_` 금지** |
| `SUPABASE_AUTH_JWKS_URL` | JWKS URL 수동 지정(선택) |

### 검증 순서

1. 토큰 추출 — `Authorization: Bearer <access token>` 우선, 없으면 Supabase 세션 쿠키(`sb-<ref>-auth-token[.N]`, `base64-` 접두 포함)·URL 인코딩 값 폴백. 토큰 없음 → `401 unauthenticated`.
2. 설정 확인 — **fail-closed**: `SUPABASE_JWT_SECRET` 도 없고 `NEXT_PUBLIC_SUPABASE_URL`(JWKS) 도 없으면 어떤 토큰도 통과시키지 않고 `401 auth_unconfigured`.
3. JWT 3분할 파싱 · `alg` 검사 — `none`/미지원 alg 거부. `HS256` = HMAC-SHA256(`timingSafeEqual`), `RS256`/`ES256` = JWKS 공개키(`createPublicKey` + `crypto.verify`, ES256 `ieee-p1363`) · JWKS 10분 캐시 · 조회 실패 → `401 invalid_token`(fail closed).
4. 클레임 검사 — `exp` 필수(30초 시계 오차 허용, 만료 → `401 token_expired`) · `nbf` · `sub` · `aud='authenticated'` · `role='authenticated'`(anon·service_role 토큰 거부) · `iss='{url}/auth/v1'` · `is_anonymous=true` 거부(`anonymous_session`).
5. **provider 허용 목록** — `app_metadata.provider`(또는 `providers[]`) ∈ **Discord(`discord`) · Google(`google`) · Kakao(`kakao`)**. 그 외(이메일·GitHub 등) → `401 provider_not_allowed`.
6. **세션 투영** — `{ sub, provider, handle, displayName }` 만(SAFE_SESSION_FIELDS). JWT 에 들어 있는 `email`·`phone`·`name`·`full_name` 등 PII 클레임은 세션으로 옮기지 않는다(FORBIDDEN_SESSION_CLAIMS 목록).
7. **익명 핸들 파생**(결정적) — ① `user_metadata.nexa_handle`(이미 `^[a-z0-9_]{3,24}$`) ② `preferred_username`/`user_name`/`nickname` 을 소문자·`[a-z0-9_]` 로 정규화(이메일·전화·URL·HTML 이 섞인 닉네임은 거부) ③ `u_` + `sha256("nexa-handle:"+sub)` 앞 12자.

`resolveOwnHandle(session, requested)` — 미지정이면 세션 핸들 · 형식 오류 `400 invalid_handle` · **다른 사람 핸들 `403 forbidden`**.

---

## 6. 크로스 플랫폼 명함 API — `nextjs-app/src/app/api/profile/cross-platform/route.ts`

### 엔드포인트

| 메서드 | 경로 | 인증 | 결과 |
|---|---|---|---|
| `GET` | `/api/profile/cross-platform[?handle=<handle>]` | Bearer JWT(또는 세션 쿠키) | 본인 명함 200 `{ok:true, card}` · 미인증 **401** · 타인 핸들 **403** · 형식 오류 400 · 핸들 충돌 403 · 없음 404 · 저장소 미설정 503 |
| `PUT` / `POST` | `/api/profile/cross-platform` | Bearer JWT | 본인 명함 UPSERT 200 `{ok:true, card, created, visibilityForcedPrivate}` · 미인증 쓰기 **401** · 타인 핸들 **403** · 422 검증 · 413 본문 16KB 초과 · 503 저장소 미설정 |

`runtime = "nodejs"`, `dynamic = "force-dynamic"`, 모든 응답 `Cache-Control: no-store`.

### 본문 (허용 필드)

```
handle?            생략/세션 핸들만 허용 (다르면 403)
displayName        필수 · 닉네임 1~32자 · PII/XSS 금지
preferredLangs?    ko · en · zh-Hant (기본 ["ko"], 1~3개)
timezone?          IANA 시간대 (기본 "Asia/Seoul")
pinnedGame?        게임 slug 1개 또는 null
favoriteGames?     주력 게임 slug ≤10 (중복 제거)
dailyRoutine?      일일 루틴 순서 ≤6 (중복 제거)
ownedCharacters?   [{game, name}] ≤30 — game slug · name 1~32자 PII/XSS 금지
linkedAccounts?    [{platform, uid, game?, region?, visibleOnProfile?}] ≤10
visibility?        private(기본) · friends · public
consentVersion     필수 · YYYY-MM-DD
deletionRequestedAt?  null 또는 ISO 오프셋 시각 — 값이 있으면 visibility='private' 강제
```

### UID 형식 (스팀 · 라이엇 · 모바일 게임 통합 명함)

| platform | uid 형식 | 비고 |
|---|---|---|
| `steam` | SteamID64 `^\d{17}$` | `game` 선택(예: `arc-raiders`), `region` 선택 |
| `riot` | Riot ID `^[A-Za-z0-9_]{3,16}#[A-Za-z0-9]{2,8}$` | `game` 선택(`lol`·`tft` 등) |
| `mobile_game` | 숫자 `^\d{6,12}$` | **`game` 필수**(`genshin`·`starrail`·`wuwa`·`maplestory`·`sts2` 등 10종 slug) |

- 같은 `platform+game` 중복 → `422 duplicate_linked_account`.
- `verificationStatus` 는 클라이언트가 보낼 수 없다(`422 server_managed_field`) — 서버·DB 트리거가 `unverified` 고정.

### 상태 코드 · 오류 코드

- `401` `unauthenticated` / `auth_unconfigured` / `invalid_token` / `token_expired` / `provider_not_allowed` / `anonymous_session`
- `403` `forbidden` — 타인 핸들 조회/수정, 다른 인증 사용자의 명함 덮어쓰기
- `400` `invalid_handle` / `invalid_json` / `pii_blocked_*` / `xss_blocked_*`
- `413` `payload_too_large` (16KB 상한)
- `422` `invalid_body` / `unknown_field` / **`pii_field_rejected`** / `server_managed_field` / `invalid_display_name` / `invalid_preferred_langs` / `invalid_timezone` / `invalid_pinned_game` / `invalid_favorite_games` / `invalid_daily_routine` / `invalid_owned_characters` / `invalid_linked_accounts` / `invalid_linked_account_uid` / `duplicate_linked_account` / `invalid_visibility` / `invalid_consent_version` / `invalid_deletion_requested_at`
- `503` `storage_not_configured` / `service_unavailable` · `500` `query_failed` / `upsert_failed`

### PII 감사 — 실명·전화·이메일 미수집

- **금지 입력 필드**(130-A `cross-platform-profile.schema.json` 의 `pii_policy.forbidden_fields` 와 동일 집합) — `real_name` · `full_name` · `name` · `phone` · `phone_number` · `tel` · `email` · `e_mail` · `address` · `home_address` · `resident_number` · `rrn` · `ssn` · `social_security_number` · `birthdate` · `birthday` · `ip` · `ip_address` · `password` · `password_hash` · `token` · `access_token` · `refresh_token` · `api_key` · `cookie` · `session_token` · `oauth_token`. 들어오면 `422 pii_field_rejected`(대소문자·`_`·`-` 정규화 후 매칭 — `phoneNumber` 도 차단).
- 자유 텍스트(`displayName` · `ownedCharacters[].name`)는 이메일·URL(`discord.gg`·`open.kakao.com`·`t.me` 등)·전화(국내/국제)·주민번호·카드번호·긴 숫자열·HTML 태그·`javascript:`·`data:text/html`·`on*=` 패턴이면 `400 pii_blocked_*` / `xss_blocked_*`.
- 저장 행(`toCardRow`)·응답(`toCardResponse`)에는 `email`·`phone`·`real_name`·`address`·`password`·`token` 류 키가 없다. `gamer_identity_cards` 테이블에도 PII 컬럼 0 + jsonb 금지 키 CHECK.
- 저장: `NEXT_PUBLIC_SUPABASE_URL` + 서버 전용 `SUPABASE_SERVICE_ROLE_KEY` 로 `gamer_identity_cards` UPSERT(`onConflict: "handle"`). 환경변수가 없으면 인증 통과 뒤 `503 storage_not_configured`(401 아님). service_role 키 이름은 `NEXT_PUBLIC_` 접두를 쓰지 않는다.

---

## 7. 검증 결과

| 검증 | 결과 |
|---|---|
| `pytest tests/151a/test_151a_ops_auth_profile.py` | **61 passed** (fresh `dist` 빌드 상태 · Node 22 하네스 포함) — 커밋된 오래된 `dist` 스냅샷 복원 상태에서는 stale 가드로 1 skip |
| pglast 구문 파싱 | `analytics_daily_ops.sql` Statement 6개 전부 `SelectStmt` · `005_gamer_identity_cards.sql` Statement 20개 파싱 OK |
| `tsc --noEmit` | 149-A `nextjs-app/` + 이 PR 파일 결합 트리(tsconfig strict) **오류 0** |
| Node 22 런타임 하네스 | 테스트 내장 **37/37** + 확장 **90/90** checks PASS (401/403/422/413/503 · 폴백 쿠키 · HS256/RS256/ES256 · fail-closed · 핸들 파생 · PII 세션 미노출) |
| `check_seo_indexing.py` 실 dist | 오류 0 · 경고 0 · 색인 누락(정적) 0 · sitemap 155 = 색인 가능 HTML 155 · 중복 0 |
| `toggle_ugc_flag.py` | PASS `tft` 만 활성 · FAIL/PENDING 차단(종료 3) · dry-run 무기록 · env/JSON 기록 · 경계 199/200 · 14.9/15.0 |
| `python3 scripts/build.py --clean` · `check_build.py` · `tests/run_js_tests.py` | 모두 통과 (CI `Build and test` 와 같은 단계) |
| `tests/113a/test_113a_migration_map.py` | `*.sql` 스냅샷 검사 PASS — 단, source 기준 기존 실패 2건(localStorage 키 리터럴 79→85)은 148-A PR #270 이 동기화하는 기존 스냅샷 차이(이 PR 무관) |

---

## 8. 미검증 · 사용자 몫 (다음 단계)

- **운영 Supabase 프로젝트 연결·마이그레이션(001·003·`005_gamer_identity_cards.sql`) 적용은 미실행.** pglast 구문 검증만 했고 실제 Postgres 실행은 하지 않았다(로컬 서버 없음). `005` 는 Draft 승인 뒤 Supabase SQL Editor 에서 검증 SQL ①~⑨로 확인한다.
- **Supabase Auth OAuth provider(Discord · Google · Kakao) 설정** — 각 개발자 콘솔에서 OAuth 앱 생성·redirect URL(`https://<project-ref>.supabase.co/auth/v1/callback`) 등록·Supabase Dashboard Auth Providers 활성화는 사용자 몫이다. 코드는 provider 허용 목록·JWT 클레임(`app_metadata.provider`) 검증까지 준비돼 있다.
- **Vercel 환경변수**: `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · (서버 전용) `SUPABASE_SERVICE_ROLE_KEY` · `SUPABASE_JWT_SECRET` (또는 JWKS 경로는 URL 만). 값은 저장소·문서·PR·로그에 싣지 않았다.
- **Google Search Console · 네이버 서치어드바이저 실색인 수** — 로그인이 필요해 이 작업에서는 확인하지 못했다. `check_seo_indexing.py --gsc-export` / `--naver-export`(또는 `--gsc-credentials`) 로 대조하면 누락 URL 이 0건인지 같은 형식으로 판정된다.
- **실제 UGC 오픈** — `ugc_enabled_games` 는 기본 `[]`(전부 비활성). 1차 KPI 실측 리포트가 PASS 를 내면 `toggle_ugc_flag.py --apply` 로 켠다. 현재 실측 KPI 데이터 0(전 게임 `PENDING_DATA`) — 활성 게임 없음.
- **PR 병합 순서**: 149-A(`001`·`nextjs-app` 코어)·144-A(`003`·`/api/profile/sync`)·143-A(`evaluate_kpi_gate.py`) 와 함께 병합될 때 `tests/113a` 의 `*.sql` 스냅샷 블록은 이 PR 의 허용 목록(nextjs-app/supabase/** · supabase/migrations/**)으로 함께 해소된다. `005` 는 003 다음, 152-A `004` 와는 무관.
- 실브라우저 E2E(로그인 모달 · 명함 UI)는 151-B/151-C(뮤즈·Antigravity) 몫이고, 이 PR 은 API·보안 계약까지다.
