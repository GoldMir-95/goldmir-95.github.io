# 184-A — 오늘 당장 라이브 오픈: 5단계 15분 가이드 (Google Sheets → Supabase → Vercel → 검색엔진 → Day 1~14)

> **기준**: `source` `d6fb7c82` + `docs/184a-minimal-merge-list.md` ① 최소 11건 병합 후 · 실측 2026-12-27 23:12 KST.
> **이 문서는 안내서다** — 시트·Supabase·Vercel·GSC/네이버 계정은 하나도 건드리지 않았다(변경 0건 · 값 입력 0건).
> **비밀값 규칙**: 키 이름과 상태만 적는다. 값은 Vercel Environment Variables · Supabase Dashboard · 로컬 `.env.local`(커밋 금지)에만 넣는다. `NEXT_PUBLIC_` 접두는 브라우저 번들에 그대로 노출된다 — `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `NEXT_PUBLIC_SITE_URL` 외에는 붙이지 않는다.
> **사전 점검(한 줄)**: 병합 후 `python3 scripts/prelaunch_preflight_final.py --require-all --json` — 아래 1~5단계의 누락을 6게이트로 잡아 준다(`docs/179a-prelaunch-preflight.md`).

---

## 1단계 — Google Sheets 연결 (3분)

1. **비공개 스프레드시트 1개** 생성 → 탭 이름 **`missions`**.
2. `A1` 에 **`docs/templates/150a-missions-sheet-10col.tsv`** 를 붙여넣는다(헤더 1줄 + 실버 팰리스 검증 답변 52행 = 53줄 · 10열 `A~J`: `status` `slug` `title` `aliases` `next_action` `location_or_requirement` `steps` `game_version` `verified_at` `source_url` — `nextjs-app/src/lib/sheets.ts` 의 `BASE_SHEET_COLUMNS` 와 같은 순서).
3. **⚠ 확장 3열 필수** — `K1:M1` 에 `category` `tip` `likes` 헤더를 넣는다(`MISSIONS_COLUMNS` 13열 · 기본 조회 범위 `missions!A1:M`). 10열만 넣으면 `필수 헤더 누락: category` 로 공개 목록이 통째로 비워진다(fail closed). 값은 저장소의 같은 52행(`data/game-data/silver-palace/missions.json` 의 `rows` — `docs/templates/150a-missions-sheet-10col.tsv` 와 행 순서 동일 실측)에서 그대로 만든다:

```bash
python3 - <<'EOF'
import csv, json, sys
rows = json.load(open("data/game-data/silver-palace/missions.json", encoding="utf-8"))["rows"]
w = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
w.writerow(["category", "tip", "likes"])
for r in rows:
    w.writerow([r.get("category", ""), r.get("tip", ""), r.get("likes", 0)])
EOF
# → 표준출력을 복사해 시트 K1 에 붙여넣기 → A1:M53 (53줄 · 13열) 확인
```

   초기 검증 답변 예(1번째 행 · 시트에 그대로 들어 있는 값): `status`=`published` · `slug`=`constabulary-safe` · `title`=`강당 금고 비밀번호 — 1209` · `next_action`=`증거실 금고 옆 기록관 메모를 읽고 1209를 입력합니다. 메모의 힌트는 '기록 보관소가 세워진 해'입니다.` · `game_version`=`1.0` · `verified_at`=`2026-12-15` · `source_url`=`https://www.silverpalacebuild.com/quests` · `category`=`자물쇠` · `likes`=`0`.
4. **서비스 계정 읽기 전용 공유**: Google Cloud Console → IAM & Admin → Service Accounts → 키 새로 만들기(JSON) → Google Sheets API 사용 설정 → 시트 **공유 → 보기 전용(뷰어)** 에 서비스 계정 이메일 추가 → 시트 ID 확보(`/spreadsheets/d/<ID>/` 의 `<ID>`).
5. 확인: 헤더 행에 **빈 셀 0** · `K1:M1` = `category` `tip` `likes` · `A1:M53`.

---

## 2단계 — Supabase 연결 (4분)

1. 프로젝트 생성 → **Project Settings → API** 에서 확보: Project URL → **`NEXT_PUBLIC_SUPABASE_URL`** (브리프의 `SUPABASE_URL` — 코드가 실제로 읽는 키 이름 · `nextjs-app/src/lib/env.ts`) · anon public key → **`NEXT_PUBLIC_SUPABASE_ANON_KEY`** · **`SUPABASE_SERVICE_ROLE_KEY`** (서버 전용). 값은 Vercel 에만 넣는다.
2. **SQL Editor 에서 아래 파일을 이 순서대로 각 1회** 실행한다(`002` 는 저장소에 없다 — **의도된 결번**):

   | 순 | SQL 파일 | 무엇 |
   |---:|---|---|
   | 1 | `nextjs-app/supabase/migrations/001_init_production.sql` | `search_events` · `page_views` · PII 가드 · 기본 거부 RLS |
   | 2 | `supabase/migrations/143a_ugc_tips.sql` | UGC 팁(143-A) — 1단계에서 안 쓰면 건너뛰어도 된다(순서는 001 다음) |
   | 3 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | LFG·프로필 (2단계) |
   | 4 | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | **003 다음 필수**(003 의 함수·테이블 참조) |
   | 5 | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | 게이머 명함 |
   | 6 | `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` | `page_views.device_class` · `search_events.game_slug` (멱등) |
   | 7 | `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` | `public.alert_subscriptions` 알림 설정 · RLS 전면 차단 · service_role 전용 (멱등) |

   실행 순서 한 줄: **`001 → 143a → 003 → 004 → 005 → 006 → 007`** (`002` 결번 · 모두 멱등 DDL 이라 다시 돌려도 안전).
3. **RLS 차단 확인** (SQL Editor · 읽기 전용):

```sql
-- 001 뒤 · 기대: 4행 모두 false (anon·authenticated 의 select/insert/update/delete 전면 차단)
select t.tbl, r.role,
       has_table_privilege(r.role, 'public.' || t.tbl, 'select') as can_select,
       has_table_privilege(r.role, 'public.' || t.tbl, 'insert') as can_insert,
       has_table_privilege(r.role, 'public.' || t.tbl, 'update') as can_update,
       has_table_privilege(r.role, 'public.' || t.tbl, 'delete') as can_delete
from (values ('search_events'), ('page_views')) as t(tbl)
cross join (values ('anon'), ('authenticated')) as r(role) order by 1, 2;

-- 007 뒤 · 기대: alert_subscriptions 1행 · rls_enabled = true · rls_forced = true
select c.relname, c.relrowsecurity as rls_enabled, c.relforcerowsecurity as rls_forced
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relname = 'alert_subscriptions';

-- 수동 차단 확인 · 기대: 각각 ERROR: permission denied (트랜잭션 롤백)
begin; set local role anon; select count(*) from public.search_events; rollback;
begin; set local role anon; select count(*) from public.alert_subscriptions; rollback;
```

4. 적용 전 백업·롤백 절차는 `docs/174a-supabase-backup-and-rollback.md` · 007 역순 롤백 5단계는 `docs/182a-007-rollback-and-ananta-patch.md`.

---

## 3단계 — Vercel 배포 & 독립 도메인 연결 (4분)

1. Vercel **Add New → Project** → GitHub 저장소 `GoldMir-95/goldmir-95.github.io` → **Root Directory `nextjs-app`** · Framework Preset **Next.js** · Install `npm ci` · Build `next build` · Node.js 20+ · **Production Branch `source`**. (세부는 `docs/150a-launch-runbook.md` §4.1)
2. **Production 환경변수** — 실제 코드 기준(`nextjs-app/.env.example` · `nextjs-app/src/lib/env.ts`):

   | 구분 | 키 | 비고 |
   |---|---|---|
   | 필수 | `NEXA_MISSIONS_SHEET_ID` | 1단계 시트 ID |
   | 필수 | `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `SUPABASE_SERVICE_ROLE_KEY` | 2단계 값 |
   | 필수(택1) | `GOOGLE_SERVICE_ACCOUNT_EMAIL` + `GOOGLE_PRIVATE_KEY` (Vercel 에선 `\n` 이스케이프) **또는** `GOOGLE_APPLICATION_CREDENTIALS` | 서비스 계정 자격 |
   | 운영 가드 | **`USE_DEV_SAMPLE_DATA=false`** · **`ANALYTICS_IS_TEST=false`** | 179-A 프리플라이트가 `true` 면 FAIL. 소스 코드가 직접 읽는 곳은 0건(실측) — Vercel 에서 관리하는 스위치 |
   | 사이트 | `NEXT_PUBLIC_SITE_URL=https://<도메인>` | 비우면 `https://goldmir-95.github.io` |
   | 선택 | `NEXA_MISSIONS_SHEET_TAB` · `NEXA_MISSIONS_SHEET_RANGE` · `NEXA_ANANTA_SHEET_ID` · `NEXA_ANANTA_SHEET_TAB` · `NEXA_ANANTA_SHEET_RANGE` · `NEXA_SHEET_CACHE_TTL_SECONDS` · `NEXA_SHEET_FETCH_TIMEOUT_MS` · `SUPABASE_JWT_SECRET` · `SUPABASE_AUTH_JWKS_URL` · `NEXA_OVERLAY_WEBHOOK_SECRET` | 기본값 있음 |
   | 2단계 킬 스위치 | `ugc_enabled_games`(빈 값) | `nextjs-app/src/lib/feature-flags.ts` — 비우면 전부 닫힘 |

   저장 후 **Redeploy**(환경변수는 새 Deployment 부터 적용).
3. **독립 도메인**: Vercel → Domains → Add Domain → DNS 레코드는 **Vercel 화면이 안내하는 값이 우선**. 도메인을 붙였으면 `NEXT_PUBLIC_SITE_URL` 을 그 도메인으로 바꾸고 Redeploy.
4. **확인**:

```bash
npx vercel env pull .env.production --environment=production
python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all --json   # decision GO · exit 0 기대
curl -s -o /dev/null -w '%{http_code}\n' https://<도메인>/api/health                       # 200
curl -sI https://<도메인>/sitemap.xml | head -1 ; curl -sI https://<도메인>/robots.txt | head -1
```

---

## 4단계 — 검색엔진 등록 (2분)

1. 정적 사이트(병합 후 자동 배포)와 Vercel 도메인 중 **정본 도메인**을 정한다. `sitemap.xml` · `robots.txt` 는 `nextjs-app/src/app/sitemap.ts` · `nextjs-app/src/app/robots.ts` 가 서빙한다.
2. **Google Search Console** → 속성 추가(도메인 또는 URL 접두어) → 소유 확인 → **Sitemaps** 에 `sitemap.xml` 제출(`https://<도메인>/sitemap.xml`).
3. **네이버 서치어드바이저** → 사이트 등록 → 소유 확인 → 요청 → **사이트맵 제출**(`sitemap.xml`) → **웹페이지 수집 요청**.
4. **상위 20 URL 수동 색인 요청** — `scripts/export_gsc_indexing_urls.py` 로 우선순위 `P1`(1~20위) 목록을 뽑는다:

```bash
python3 scripts/build.py --clean
python3 scripts/export_gsc_indexing_urls.py --limit 20 --out reports/180a-top20.tsv
head -21 reports/180a-top20.tsv   # 상위 20 URL
```

   → 앞 20개 URL 을 GSC **URL 검사 → 색인 생성 요청**, 네이버 **웹페이지 수집 요청**에 하나씩 넣는다. (`--strict` 로 canonical 경고 0 도 함께 확인.) 남은 21위 이하(`P2`/`P3`)는 다음 날 이어서 한다.

---

## 5단계 — Day 1~14 실트래픽 검증 루틴 (하루 5분 · 14일차 3분)

**매일 (Day 1~13)**
1. Supabase SQL Editor 에서 `nextjs-app/supabase/analytics_daily_ops.sql` 을 돌려 **④ 실측 0건 검색어 TOP 20** 을 본다(`$1` 은 `date 'YYYY-MM-DD'` 리터럴로 치환).
2. 0건 검색어 중 답이 될 것 **1~2건**을 **휴대폰 Google Sheets 앱**에서 `missions` 시트에 추가한다: `status`=`published` · `slug` · `title` · `next_action` · `location_or_requirement` · `steps` · `game_version` · `verified_at`(오늘 KST) · `source_url`(공식 출처) · **`category`(필수)** · `tip` · `likes`. 5분 ISR(`revalidate = 300`) 안에 사이트에 반영된다.
3. 14일 신선도 경계 확인: `python3 scripts/auto_refresh_stale_hubs.py --dry-run --json` — 실버 팰리스는 `checked_at` 2026-12-15 기준 14일 경계가 **2026-12-29**(실측 23:12 KST `due_soon` · 남은 2일) → 그 전에 `data/game-data/silver-palace/meta.json` 기준일을 수동 갱신한다.

**14일차 — 1차 KPI 판정 (1회)**
4. `nextjs-app/supabase/analytics_weekly_executive.sql` 을 SQL Editor 에서 **1회** 실행한다(`$1::date` → 기준일 KST 리터럴 예: `date '2027-01-10'`). 결과의 **⑤-a** 를 본다:

   | 지표 | 열 | 1차 KPI 기준 | 판정 |
   |---|---|---|---|
   | 첫 검색 브라우저 | `first_search_browsers` | **200 이상** | `first_search_decision` = PASS / FAIL |
   | 14일 KST 재검색률 | `research_rate_14d_pct` | **15.0% 이상** | `research_rate_decision` = PASS / FAIL |

   **둘 다 PASS(AND)** 여야 1차 KPI 달성. 아니면 `docs/180a-day14-kpi-decision-playbook.md` 의 의사결정대로 다음 14일을 조정한다. (게임별 KPI `⑤-b` 는 `PENDING_DATA` — `game_slug` 가 이제 006 으로 저장되므로 이번 14일 창부터 실값이 쌓인다.)
5. **내부 KPI 공개 UI 미노출 재확인** — 배포된 정적 산출물에 내부 지표 문자열이 없어야 한다:

```bash
grep -RIlE "200명|15\.0%|first_search_browsers|research_rate_14d" dist/ | wc -l   # 0 기대
```

---

### 한 장 요약

| 단계 | 핵심 | 완료 확인 |
|---:|---|---|
| 1 | `missions` 시트 10열 + 확장 3열(`K1:M1` `category` `tip` `likes`) + 서비스 계정 보기 전용 공유 | `A1:M53` · 빈 헤더 0 · 시트 ID 확보 |
| 2 | `001 → 143a → 003 → 004 → 005 → 006 → 007` · `002` 결번 | anon 4행 false · 007 `rls_enabled/forced` true |
| 3 | Vercel `nextjs-app/` · Root Directory `nextjs-app` · env(운영 가드 `USE_DEV_SAMPLE_DATA=false` · `ANALYTICS_IS_TEST=false`) · 도메인 | `prelaunch_preflight_final.py --require-all` GO · `/api/health` 200 |
| 4 | GSC · 네이버 서치어드바이저 `sitemap.xml` 제출 + `export_gsc_indexing_urls.py` 상위 20 색인 요청 | P1 20건 요청 기록 |
| 5 | 매일 0건 검색어 → 시트 답 1~2건 · 14일차 `analytics_weekly_executive.sql` → 200 / 15.0% 판정 | ⑤-a PASS · 내부 KPI 노출 0건 |
