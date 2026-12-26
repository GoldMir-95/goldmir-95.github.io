# 155-A — NEXA 10분 실서비스 런칭 체크리스트 (운영자용)

> 155-A · 2026-12-26 KST · 기준 `source` `7fa6f398` + 열린 Draft PR(#271·#262·#265·#273·#275·#269·#274·#264·#253/#256)
> 대상: 운영자(현집 님). 계정 로그인·승인이 필요한 일만 모았다 — 명령·URL·확인값은 그대로 복사해 붙여넣는다.
> **비밀값 규칙**: 키·비밀번호·JWT·개인키 **값**은 이 문서·채팅·커밋·PR 에 적지 않는다. 이름과 발급 위치만 적는다.

## 0. 10분 타임라인

| 분 | 단계 | 끝났다는 확인 |
|---:|---|---|
| 0–2 | **1. Google Sheets** `missions` 13열(A:J 10열 + K:M 확장 3열) 생성·서비스 계정 공유 | `A1:M53` · `validate_missions_sheet.py` 정합성 OK |
| 2–5 | **2. Supabase** SQL 001 → 143a → 003 → 004 → 005 순서 적용 | 오류 0 · `feature_enabled=true` 행 0 |
| 5–6 | **3. Vercel** 환경변수 입력 + Redeploy | `/api/health` 200 · 필수 env 누락 0 |
| 6–8 | **4. Cloudflare DNS** 무중단 전환 (구 GitHub Pages 유지) | `dig`·`curl` 200 · 인증서 Valid |
| 8–9 | **5. Search Console / 네이버 서치어드바이저** `sitemap.xml` 제출 | 제출 `성공` · `check_seo_indexing.py` 오류 0 |
| 9–10 | **6. 첫날 검증** `analytics_daily_ops.sql` SELECT 6종 + 게이트 `--require-all` | 6종 오류 0 · 게이트 `GO` (exit 0) |
| — | **7. 롤백** (장애 시) | 5분 내 `goldmir-95.github.io` 정적 복귀 |

**런칭 전제 (병합 확인)** — 아래 6개 파일이 `source` 에 있어야 한다. 없으면 해당 PR 이 아직 Draft 라 런칭하지 않는다.

```bash
git fetch origin source && git checkout origin/source
ls -1 \
  nextjs-app/supabase/migrations/001_init_production.sql \
  supabase/migrations/143a_ugc_tips.sql \
  nextjs-app/supabase/migrations/003_lfg_and_profiles.sql \
  nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql \
  nextjs-app/supabase/migrations/005_gamer_identity_cards.sql \
  nextjs-app/supabase/analytics_daily_ops.sql
# 6줄 모두 출력돼야 한다 (없는 줄은 "No such file" → 그 PR 병합 대기)
```

---

## 1. Google Sheets — `missions` 10열(+ 확장 3열) 생성 [2분]

1. <https://sheets.new> → 새 스프레드시트 이름 `NEXA missions (prod)`.
2. 첫 시트 탭 이름을 정확히 `missions` (소문자)로 바꾼다.
3. 아래 10열 헤더를 복사해 `A1` 에 붙여넣는다 (`A1:J1`):

```tsv
status	slug	title	aliases	next_action	location_or_requirement	steps	game_version	verified_at	source_url
```

4. 52행 데이터를 만든다 — 둘 중 하나:
   - (권장) 병합된 `source` 의 `docs/templates/150a-missions-sheet-10col.tsv` (PR #269 150-A, 헤더 포함 53행) 전체를 복사 → `A1` 에 붙여넣기.
   - 파일이 없으면 아래 명령이 같은 TSV 2개(10열 · 확장 3열)를 만든다 (`docs/150a-launch-runbook.md` §7.1 부록 A 와 같은 데이터):

```bash
python3 scripts/validate_missions_sheet.py        # 기대: "정합성 OK" (종료 코드 0)
python3 - <<'PY'
import csv, json, sys
sys.path.insert(0, "scripts")
from validate_missions_sheet import SHEET_COLUMNS, EXTRA_COLUMNS, to_sheet_row
rows = json.load(open("data/game-data/silver-palace/missions.json", encoding="utf-8"))["rows"]
def dump(cols, path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            sr = to_sheet_row(r)
            w.writerow([sr.get(c, "") for c in cols])
dump(SHEET_COLUMNS, "/tmp/missions-A1-J.tsv")   # A1 에 붙여넣기 — 53행 × 10열
dump(EXTRA_COLUMNS, "/tmp/missions-K1-M.tsv")   # K1 에 붙여넣기 — 53행 × 3열
print(len(rows), "rows → /tmp/missions-A1-J.tsv, /tmp/missions-K1-M.tsv")
PY
```

5. `A1` 선택 → `/tmp/missions-A1-J.tsv` 전체를 붙여넣는다 (헤더 포함 53행 × 10열 · `steps` 셀은 여러 줄).
6. **확장 3열(`category`, `tip`, `likes`)**: `K1` 선택 → `/tmp/missions-K1-M.tsv` 전체를 붙여넣는다 (헤더 포함 53행 × 3열).
   - ⚠️ 150-A 런북 초안은 `M1:O1` 이라고 적었지만, 141-A/149-A 시트 파서(`nextjs-app/src/lib/sheets.ts` `parseSheet`)는 **빈 헤더 이름을 구조 오류로 차단**하고 기본 조회 범위가 `missions!A1:M`(13열)이다. `M:O` 로 두면 K·L 헤더가 비어 공개 목록이 fail closed 로 비어 버린다 → 반드시 **J열 바로 오른쪽 `K1:M1`** (K=`category` · L=`tip` · M=`likes`).
7. 확인: 데이터 범위는 **`A1:M53`** — 53행 · 13열 · 헤더 13개가 모두 비어 있지 않다. `N`·`O` 열은 비워 둔다.
8. 서비스 계정 공유 (Google Cloud Console):
   - <https://console.cloud.google.com/apis/library/sheets.googleapis.com> → **Google Sheets API** 사용 설정
   - <https://console.cloud.google.com/iam-admin/serviceaccounts> → 서비스 계정 생성 → 키 → JSON 키 만들기 (키 파일은 비밀번호 관리자·Vercel 에만)
   - 스프레드시트 **공유** → 서비스 계정 이메일(`client_email`)을 **뷰어**로 추가 (편집 권한 금지)
9. 시트 ID 복사: 주소 `https://docs.google.com/spreadsheets/d/<SHEET_ID>/edit` 의 `<SHEET_ID>` → 3단계 `NEXA_MISSIONS_SHEET_ID`.

**확인값**: `validate_missions_sheet.py` → `행 52 · published 52 · draft 0 · 10열 충족 52/52 · 13필드 충족 52/52 · 왕복 변환 OK` / `정합성 OK`. 5분 ISR(300초) 뒤 `/silver-palace/` 목록이 52건 그대로면 통과. 목록이 비면 로그에서 `필수 헤더 누락: category`·`빈 헤더 이름` 을 찾고 K1:M1 배치를 다시 확인한다.

---

## 2. Supabase — SQL `001~005` 순서 적용 [3분]

1. <https://supabase.com/dashboard> → **New project** (리전 Northeast Asia (Seoul) 권장 · DB 비밀번호 보관).
2. SQL Editor <https://supabase.com/dashboard/project/_/sql/new> 에서 **한 파일씩** 붙여넣고 Run → 오류 0 확인 뒤 다음으로 넘어간다.
   `psql` 을 쓸 때: `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f <파일>` (연결 문자열은 일회용, 기록·스크린샷 금지).

| 순서 | 실제 파일 경로 | 출처 PR | 만드는 것 | 기대 |
|---:|---|---|---|---|
| 1 | `nextjs-app/supabase/migrations/001_init_production.sql` | #271 (149-A) | `search_events` · `page_views`(+`page_events` 호환 뷰) · PII 트리거 · RLS default deny | 오류 0 |
| 2 | `supabase/migrations/143a_ugc_tips.sql` | #262 (143-A) | `game_tip_features` · `game_tips` · `game_tip_votes` (한줄 팁 UGC) | 오류 0 · `feature_enabled=true` 0행 |
| 3 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | #265 (144-A) | `lfg_posts` · `gamer_profiles` · `lfg_reports` · `user_blocks` · `nexa_contains_pii()` · `cleanup_lfg_posts()` | 오류 0 |
| 4 | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | #273 (152-A) | `lfg_manner_votes` · 매너 점수 · Realtime broadcast · pg_cron 만료 청소 — **3번에 의존** | 오류 0 |
| 5 | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | #275 (151-A) | `gamer_identity_cards` (크로스 플랫폼 명함) | 오류 0 |

- **`002` 번호 파일은 저장소에 없다** — 두 번째 순서가 143-A 파일(`supabase/migrations/143a_ugc_tips.sql`)이다. 143-A 만 루트 `supabase/migrations/`, 나머지는 `nextjs-app/supabase/migrations/` 에 있다.
- `nextjs-app/supabase/analytics_daily_ops.sql`(#275)은 **마이그레이션이 아니라 읽기 전용 분석 SQL** — 적용하지 말고 6단계에서 실행한다.
- 004 의 `pg_cron`·`realtime` 블록은 Supabase 전용 스키마 가드가 있어 확장이 없으면 건너뛴다 (pg_cron 은 Dashboard → Database → Extensions 에서 선택 활성화).
- 모두 멱등 DDL(`if not exists`·`create or replace`)이라 두 번 실행해도 안전하다.

**적용 직후 확인 SQL** (SQL Editor):

```sql
-- ① 모든 public 테이블 RLS 켜짐 (relrowsecurity 전부 true)
select c.relname as table_name, c.relrowsecurity as rls_enabled
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r' order by 1;

-- ② UGC 플래그는 전부 닫힘 (기대: 0 · 0)
select count(*) as enabled_rows from public.game_tip_features where feature_enabled = true;
select count(*) as tip_rows from public.game_tips;

-- ③ anon 은 아무것도 못 읽는다 (기대: ERROR: permission denied · SQLSTATE 42501)
set role anon; select count(*) from public.search_events; reset role;

-- ④ service_role 스모크 — is_test=true 행 1건 넣고 즉시 삭제 (기대: 1행 → 삭제 후 0)
insert into public.search_events (session_id, query_norm, results, lang, is_test)
values (gen_random_uuid(), '155a-rls-check', -1, 'ko', true) returning id;
delete from public.search_events where query_norm = '155a-rls-check' and is_test = true;
select count(*) as leftover from public.search_events where query_norm = '155a-rls-check';
```

---

## 3. Vercel — 환경변수 입력 [1분]

1. <https://vercel.com/new> → `GoldMir-95/goldmir-95.github.io` Import → Framework **Next.js** · Root Directory **`nextjs-app`** · Production Branch **`source`** (Node 20 이상).
2. Project → Settings → Environment Variables. 아래 이름만 쓴다 (값은 Vercel 에만; 이름·값을 PR·로그·채팅에 남기지 않는다).

| 이름 | Production | 발급 위치 / 비고 |
|---|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` | 필수 | Supabase → Project Settings → API → Project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | 필수 | 같은 화면 → anon public |
| `SUPABASE_SERVICE_ROLE_KEY` | 필수 · 서버 전용 | 같은 화면 → service_role · `NEXT_PUBLIC_` 금지 |
| `SUPABASE_JWT_SECRET` | Auth(OAuth) 쓸 때 필수 · 서버 전용 | Supabase → Project Settings → API → JWT Secret (HS256). 없으면 JWKS 검증으로 폴백, 둘 다 없으면 Auth 라우트 401 `auth_unconfigured` |
| `SUPABASE_AUTH_JWKS_URL` | 선택 | 비대칭 서명 키 프로젝트에서 JWKS URL 수동 지정 (기본 `{NEXT_PUBLIC_SUPABASE_URL}/auth/v1/.well-known/jwks.json`) |
| `NEXT_PUBLIC_SITE_URL` | 필수 | `https://<NEXA_DOMAIN>` (끝 슬래시 없이) — 비우면 `https://goldmir-95.github.io` |
| `GOOGLE_SERVICE_ACCOUNT_EMAIL` | 필수 · 서버 전용 | 1단계 서비스 계정 이메일 |
| `GOOGLE_PRIVATE_KEY` | 필수 · 서버 전용 | 서비스 계정 JSON 의 `private_key` (`\n` 이스케이프 포함 한 줄) |
| `GOOGLE_APPLICATION_CREDENTIALS` | — | 로컬 키 파일 경로 대체(선택) · Vercel 에는 넣지 않음 |
| `NEXA_MISSIONS_SHEET_ID` | 필수 | 1단계 스프레드시트 ID |
| `NEXA_MISSIONS_SHEET_TAB` | 선택 (기본 `missions`) | |
| `NEXA_MISSIONS_SHEET_RANGE` | 선택 (기본 `missions!A1:M`) | **바꾸지 않는다** — K1:M1 배치가 이 범위 |
| `NEXA_ANANTA_SHEET_ID` · `NEXA_ANANTA_SHEET_TAB` · `NEXA_ANANTA_SHEET_RANGE` | 무한대(ANANTA) 시트 오픈 시 | 기본 범위 `ananta_missions!A1:R` |
| `NEXA_SHEET_CACHE_TTL_SECONDS` · `NEXA_SHEET_FETCH_TIMEOUT_MS` | 선택 (기본 300 / 5000) | |
| `ugc_enabled_games` | **빈 값으로 반드시 생성** | 마스터 킬 스위치. 쉼표 구분 slug, 빈 값이면 tips·lfg·profile·overlay 전부 닫힘. KPI PASS 뒤 게임별 추가 |

- **Vercel 에 넣지 않는다**: `SUPABASE_PROJECT_REF` · `SUPABASE_ACCESS_TOKEN` · `SUPABASE_DB_PASSWORD` · `CLOUDFLARE_API_TOKEN` · `CLOUDFLARE_ZONE_ID` (마이그레이션·DNS 일회용 로컬 전용).
- `NEXT_PUBLIC_` 접두는 `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `NEXT_PUBLIC_SITE_URL` **3개만**. `SUPABASE_SERVICE_ROLE_KEY`·`GOOGLE_PRIVATE_KEY`·`SUPABASE_JWT_SECRET` 에는 절대 붙이지 않는다.
- Preview 환경에도 같은 이름을 따로 넣는다(값은 Preview 격리 프로젝트 권장; 운영 `SUPABASE_SERVICE_ROLE_KEY` 는 Preview 에 넣지 않는다). Preview 배포는 `noindex`/Deployment Protection 으로 검색 노출을 막는다.
- 저장 뒤 Deployments → 최신 → **Redeploy** (환경변수는 새 Deployment 부터 적용).

**확인값**:

```bash
curl -s https://<NEXA_DOMAIN>/api/health | python3 -m json.tool | head -40
```

- HTTP 200 · `"ok": true` · `"env": {"present": [...], "missing": [...]}` 의 `missing` 에 **필수 이름이 없어야** 한다 (`status` 가 `"degraded"` 여도 선택 항목이 비어서일 수 있으니 `missing` 목록으로 판단).
- 시트 자격증명·Supabase 가 모두 잡히면 `"mode": "production_ready"` (아니면 `"fallback_safe"`).
- 응답 어디에도 키·비밀값 문자열이 없어야 한다 (`no-store`).

---

## 4. Cloudflare DNS — 무중단 연결 [2분]

원칙: 지금 운영은 GitHub Pages(`https://goldmir-95.github.io`, `source` push → Actions 배포)다. 전환 중에도 **구 주소는 그대로 살려 둔다**(이중 운영 = 롤백 경로). `goldmir-95.github.io` 도메인은 Vercel 에 붙이지 않는다.

### 4-1. 전환 전 (최소 1시간 전 — TTL 전파 시간)

1. **기존 레코드 기록 (롤백용)**: apex A `185.199.108.153` · `185.199.109.153` · `185.199.110.153` · `185.199.111.153`, `www` CNAME `goldmir-95.github.io`.
2. <https://dash.cloudflare.com> → 해당 zone → DNS → Records → 기존 레코드 TTL 을 **60초**로 내린다.
3. Vercel → Project → Settings → Domains → Add Domain: `<NEXA_DOMAIN>` + `www.<NEXA_DOMAIN>` → **Vercel Domains 화면이 안내하는 DNS 값**을 확인 (apex A 예 `76.76.21.21`, www CNAME 예 `cname.vercel-dns.com`; `_vercel` TXT 검증값이 나오면 함께 적어 둔다). 인증서가 `Valid` 로 바뀌는지 확인 — **DNS 전환 전에** 인증서가 먼저 준비돼야 무중단이다.

### 4-2. 전환 (DNS 레코드 최종 변경)

| 이름 | 유형 | 값 | Proxy |
|---|---|---|---|
| `@` (apex) | A | Vercel Domains 표시값 (예 `76.76.21.21`) 또는 CNAME flattening | DNS only (회색 구름) 권장 |
| `www` | CNAME | Vercel Domains 표시값 (예 `cname.vercel-dns.com`) | DNS only (회색 구름) 권장 |
| `_vercel` | TXT | Vercel 검증값 (요청 시) | — |

주황 구름(프록시)을 쓰면 Cloudflare SSL/TLS 를 `Full (strict)` 로 둔다. 값은 항상 Vercel 화면 표시가 우선.

### 4-3. 무중단 확인 (전환 직후 순서대로)

```bash
dig +short <NEXA_DOMAIN>                              # 기대: Vercel A (76.76.21.x). 전파 중에는 185.199.x 가 잠시 보일 수 있음
dig +short www.<NEXA_DOMAIN>                          # 기대: cname.vercel-dns.com → Vercel A
curl -sI https://<NEXA_DOMAIN>/ko/ | head -1          # 기대: HTTP/2 200
curl -sI https://<NEXA_DOMAIN>/sitemap.xml | head -1  # 기대: 200 · content-type: application/xml
curl -s  https://<NEXA_DOMAIN>/robots.txt             # 기대: Allow: / · Disallow: /api/ · Sitemap: https://<NEXA_DOMAIN>/sitemap.xml
curl -sI https://goldmir-95.github.io/ko/ | head -1   # 기대: 200 — 전환 기간 내내 구 주소 유지
```

- Vercel Domains 에서 `<NEXA_DOMAIN>`·`www` 둘 다 인증서 `Valid`.
- 전환 중 어느 시점에도 `https://goldmir-95.github.io/` 가 200 이어야 한다 (정적 사이트는 `source` 빌드 그대로).
- 도메인 전환 뒤 별도 PR(승인 후): `config.json` `site_origin` · `OWN_HOSTS` · `supabase/analytics_reports_5.sql` `own_hosts` · AdSense 사이트 주소 갱신.

---

## 5. Search Console / 네이버 서치어드바이저 — `sitemap.xml` 제출 [1분]

### Google Search Console (<https://search.google.com/search-console>)

1. 속성 추가 → 도메인(`<NEXA_DOMAIN>`) 또는 URL 접두어(`https://<NEXA_DOMAIN>/`) → 소유 확인(DNS TXT 또는 HTML 메타).
2. Sitemaps → `sitemap.xml` 입력 → **제출** → 상태 `성공`.
3. 확인값: `https://<NEXA_DOMAIN>/sitemap.xml` 200 · XML 파싱 · `<loc>` 가 모두 `https://<NEXA_DOMAIN>/...` 로 시작. Next.js(`nextjs-app/src/app/sitemap.ts`)는 핵심 라우트 `/`·`/tft`·`/lol` + 시트의 `published` 행 `/silver-palace/missions/<slug>` 를 담는다 (draft 제외).
4. 기존 정적 속성 `https://goldmir-95.github.io/` 는 그대로 둔다 (구 주소 색인 유지).

### 네이버 서치어드바이저 (<https://searchadvisor.naver.com>)

1. 웹마스터 도구 → 사이트 추가 → `https://<NEXA_DOMAIN>/` → 소유 확인.
2. 요청 → 사이트맵 제출 → `sitemap.xml`.
3. `robots.txt` 확인: `User-agent: *` · `Allow: /` · `Disallow: /api/` · `Sitemap: https://<NEXA_DOMAIN>/sitemap.xml` — 네이버 크롤러(Yeti)를 전체 차단(`Disallow: /`)하지 않는다.

### 정적 점검기 (PR #275 병합 후)

```bash
python3 scripts/check_seo_indexing.py --json-out reports/155a-seo-indexing.json
# 기대: errors=0 · warnings=0 · 색인 누락(정적) 0 · sitemap URL == 색인 가능 HTML
```

- GSC·네이버 **실제** 색인 대조는 로그인이 필요해 `--gsc-export`/`--gsc-credentials`/`--naver-export` 없이는 `not_checked_login_required` 로 정직하게 표기된다 (정적 점검 오류 0 과 구분).
- `source` 에 커밋된 `dist/` 는 오래된 스냅샷이라 `check_seo_indexing.py` 가 `robots_no_api_disallow` 로 실패할 수 있다 — `python3 scripts/build.py --clean` 뒤에 실행한다.

---

## 6. 첫날 검증 — `analytics_daily_ops.sql` SELECT 6종 + 게이트 `--require-all` [2분]

### 6-1. 운영 분석 SQL 6종 (Supabase SQL Editor)

`nextjs-app/supabase/analytics_daily_ops.sql` (#275 · 읽기 전용 SELECT 만) 을 열고 **`$1::date` 를 오늘 날짜 리터럴로 바꿔** 6개 SELECT 를 하나씩 실행한다 (파일 전체 Run 은 마지막 결과만 보이므로 섹션별로). 예: `$1::date` → `date '2026-12-26'`.

| # | 결과 | 확인값 |
|---|---|---|
| ① | 일별 UV/PV | **14행** (KST 날짜 ASC · `pv`·`uv`; 데이터 없어도 14행 전부 0) |
| ② | 유입경로 6채널 | **8행** 고정 순서 (`google`·`naver`·`dcinside`·`arca_live`·`direct`·`utm`·`internal`·`other`) · `share_pct` |
| ③ | 인기 공략 TOP 20 | 0~20행 · `guide_slug` · `pv` · `unique_browsers` |
| ④ | 실측 0건 검색어 TOP 20 | 0~20행 · `query_norm` · `n` · `zero_results` · `zero_rate_pct` |
| ④-b | 제외·분리 요약 | 1행 · `masked_events_excluded` · `unknown_results_events` · `test_events_excluded` · `zero_result_events` · `one_char_terms` |
| ⑤ | 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI | 1행 · `researched_rate_pct` (분모 0 → null) · `first_search_browsers` (임계치 200 이상 PASS) |

- 6개 모두 오류 0 이면 정상. `is_test = true` 스모크 행(2단계 ④)은 ①~⑤ 어느 집계에도 잡히지 않는다.
- KPI 가 `PASS` 여도 오픈은 자동이 아니다 — `ugc_enabled_games` 는 빈 값(전부 닫힘)을 유지하고, 게임별 오픈은 운영자 결정(150-A 런북 §5.5).
- 운영에서는 이 6종을 매일 1회 SQL Editor 에서 돌려 기록한다 (DML/DDL 0 · 실제 Postgres 실행은 첫날 이 확인으로 검증).

### 6-2. 원클릭 릴리스 게이트 (`--require-all`)

```bash
git fetch origin source && git checkout origin/source
python3 scripts/verify_full_release_gate.py --require-all --json-out reports/155a-release-gate.json
echo $?
```

- **기대: 종료 코드 `0` · `판정: GO (exit 0) — 모든 게이트 통과`** — 7개 게이트(static_build · link_audit · seo_indexing · migration_ready · overlay_bundle · meta_deltas · nextjs) 전부 `PASS`.
- `--require-all` 은 7개 중 하나라도 `NOT_PRESENT_SKIP`(미병합) · `SKIPPED` · `NOT_INSTALLED` · `PARTIAL` 이면 **종료 코드 1 (NO-GO)**. `미병합/누락 도구:` 줄에 없는 스크립트·`nextjs-app/package.json` 이 찍힌다 → 해당 PR 이 `source` 에 병합될 때까지 런칭하지 않는다.
- `nextjs-app` 검증은 Node 20+ 가 필요하다 (`npx tsc --noEmit`, `npm run build`). Node 가 없으면 `NOT_INSTALLED` (exit 2) 로 정직하게 표기된다.
- 게이트는 `dist/` 를 새로 빌드하므로 실행 뒤 `dist/` 가 바뀐다 — 커밋하지 말고 `git checkout HEAD -- dist && git clean -fd -- dist` 로 되돌린다 (또는 명령에 `--restore-dist` 를 붙이면 자동 복원).
- 빠른 사전 점검(빌드 생략): `python3 scripts/verify_full_release_gate.py --skip-build` → 실패 0 이면 exit 2 (스킵·미병합 안내). 실패가 있으면 exit 1.
- 첫날 모니터링: `/api/health` 200 · 비활성 게임 `/api/overlay/v1/<game>` 404 · `ugc_enabled_games` 빈 값 유지.

---

## 7. 롤백 — 5분 내 정적 복귀 [장애 시]

원칙: 코드·DB 보다 **기능 플래그 먼저 닫고**, 그 다음 앱 → 도메인 → 데이터 순. 모든 조치의 KST 시각 · 배포 URL · HEAD SHA · 원인을 이슈 #32 에 남긴다.

| # | 상황 | 즉시 조치 | 확인 |
|---:|---|---|---|
| 1 | 새 기능(팁·LFG·프로필·오버레이) 이상 콘텐츠·오작동 | Vercel env `ugc_enabled_games` 비우기 → **Redeploy** · 필요 시 DB `update public.game_tip_features set feature_enabled = false where game_slug = '<slug>';` | `/api/overlay/v1/<game>` 404 · 해당 UI DOM 0건 |
| 2 | Vercel 배포 회귀(500·깨진 화면·API 오류) | Vercel → Deployments → 직전 정상 → **Instant Rollback** (또는 `vercel rollback <deployment-url>`) | `/ko/` · `/api/health` 200 |
| 3 | **도메인·TLS·전체 장애 → 5분 내 정적 복귀** | Cloudflare → DNS → Records: `@` A 를 `185.199.108.153` · `185.199.109.153` · `185.199.110.153` · `185.199.111.153` 로, `www` CNAME 을 `goldmir-95.github.io` 로 되돌리고 TTL 60초. **Vercel Domains 에서 도메인은 제거하지 않는다** (재전환 대비) | 아래 명령 |
| 4 | 시트 데이터 오염·잘못된 행 공개 | Google Sheets → 파일 → 버전 기록 → 복원 (또는 해당 행 `status = draft`) → 최대 300초(ISR) 대기 | 사이트 목록에서 오염 행 사라짐 |
| 5 | Supabase 키 유출 의심·수집 중단 | Supabase → API → `service_role` 키 회전 → Vercel 새 값 + Redeploy | 이전 키 401 |
| 6 | 환경변수·시크릿 값 오류 | Vercel Environment Variables 를 직전 값으로 되돌리고 Redeploy | `/api/health` `env.missing` 에 필수 0 |

**정적 복귀 확인 명령 (복사·붙여넣기)** — DNS 되돌린 뒤 TTL 60초 → 전파는 수 분:

```bash
dig +short <NEXA_DOMAIN> | sort                      # 기대: 185.199.108.153 185.199.109.153 185.199.110.153 185.199.111.153
dig +short www.<NEXA_DOMAIN>                         # 기대: goldmir-95.github.io. (+ 185.199.x)
curl -sI https://<NEXA_DOMAIN>/ko/ | head -1         # 기대: HTTP 200 (GitHub Pages / server: GitHub.com)
curl -sI https://<NEXA_DOMAIN>/sitemap.xml | head -1 # 기대: HTTP 200
curl -sI https://goldmir-95.github.io/ko/ | head -1  # 기대: HTTP 200
```

- 정적 사이트는 `source` 의 GitHub Pages 빌드가 그대로 살아 있으므로 코드 변경 0 으로 복귀된다. 2번(Vercel Rollback)과 3번(Cloudflare DNS 복귀)을 같이 하면 Vercel 장애여도 도메인은 즉시 정적으로 응답한다.
- 롤백 뒤 `python3 scripts/verify_full_release_gate.py` 로 정적 게이트가 통과(또는 부분 검증)인지 확인하고, 원인 해소 전에는 재전환하지 않는다.

---

## 부록 — 이 문서가 참조한 실제 파일·PR (2026-12-26 KST 기준)

| 종류 | 경로 | PR |
|---|---|---|
| 원클릭 게이트 | `scripts/verify_full_release_gate.py` | 155-A (이 PR) |
| SQL 001 | `nextjs-app/supabase/migrations/001_init_production.sql` | #271 (149-A) |
| SQL 2번째 | `supabase/migrations/143a_ugc_tips.sql` | #262 (143-A) |
| SQL 003 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | #265 (144-A) |
| SQL 004 | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | #273 (152-A) |
| SQL 005 | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | #275 (151-A) |
| 분석 SQL 6종 | `nextjs-app/supabase/analytics_daily_ops.sql` | #275 (151-A) |
| SEO 점검기 | `scripts/check_seo_indexing.py` | #275 (151-A) |
| 시트 10열 템플릿 | `docs/templates/150a-missions-sheet-10col.tsv` · `docs/150a-launch-runbook.md` §7.1 | #269 (150-A) |
| 시트 파서 | `nextjs-app/src/lib/sheets.ts` (`parseSheet` · `MISSIONS_REQUIRED_COLUMNS` · 기본 범위 `missions!A1:M`) | #271 (149-A) |
| env 이름 단일 목록 | `nextjs-app/src/lib/env.ts` (`ENV_NAMES`) · `nextjs-app/.env.example` · `nextjs-app/src/lib/supabase-auth.ts` (`AUTH_ENV_NAMES`) | #271 · #275 |
| 라우트 | `/api/health` · `/api/events/search` · `/sitemap.xml` · `/robots.txt` | #271 (149-A) |
