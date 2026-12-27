# 174-A — Supabase 백업 · 마이그레이션 001~006 롤백 · Google Sheets 장애 복구 런북

> 174-A · 2026-12-27 KST · Pickle · Issue #32
> 기준 `origin/source` `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` → 작업 브랜치 `feat/174a-stale-hubs-rich-seo-rollback` (**Draft PR · 병합·운영 배포 없음**)
> 산출물: `docs/174a-supabase-backup-and-rollback.md` (이 문서) · `scripts/auto_refresh_stale_hubs.py` · `scripts/audit_seo_schema_rich.py` · `tests/174a/`

**상태 배너 — 이 런북의 명령은 실행하지 않았다.**

- 저장소의 마이그레이션(001·003·004·005·006)과 리포트 SQL 은 전부 **Draft / 제안 단계**다. 실제 Supabase 프로젝트에 적용된 이력이 없고, 저장소 안 어디에도 운영 DB 연결 정보가 없다(`docs/141a-nextjs-supabase-sheets-runbook.md` §0: "실제 적용은 하지 않았다. Supabase 프로젝트 적용 0").
- 검증은 `pglast` 구문·AST 검사와 정적 테스트뿐이다(149-A·144-A·151-A·152-A·173-A). **실제 Postgres/Supabase 실행은 미검증**이다.
- 따라서 이 문서는 "실제 적용을 승인받아 시작할 때" 쓰는 절차서다. 여기 적힌 `pg_dump` · `psql` · `drop ...` 는 한 줄도 이번 작업에서 실행하지 않았다.

---

## 0. 핵심 요약 5줄

1. **SQL 자산은 두 폴더에 나뉘어 있다** — `nextjs-app/supabase/migrations/` 의 프로덕션 정본 001·003·004·005(+ PR #316 173-A 의 006)와, `supabase/` 의 122-A 레거시 `schema.sql` · 읽기 전용 리포트 2종 · `143a_ugc_tips.sql`. **002 는 저장소 어디에도 없다(결번)**.
2. **적용 전 백업은 필수** — Supabase 대시보드 백업(플랜 확인 필요) + `pg_dump --schema=public` 논리 백업을 `backups/`(커밋 금지)에 남기고 `pg_restore --list` 로 객체 수를 검증한다. 이 저장소의 테이블은 전부 `public` 스키마다.
3. **롤백은 006 → 005 → 004 → 003 → 001 역순** — 파일마다 만든 객체(테이블·뷰·함수·트리거·정책·인덱스·cron job·publication)를 정확히 되돌리는 SQL 을 §5 에 고정했다. 004 는 `cron.unschedule('nexa_lfg_expire_cleanup')` 과 `alter publication supabase_realtime drop table public.lfg_posts` 를 먼저 뗀다.
4. **DB 와 앱 배포 순서를 섞지 않는다** — 006 을 쓰는 173-A 코드(`analytics.ts` 의 `game_slug`·`device_class` INSERT)는 006 컬럼이 없는 DB 에서 실패한다. 롤백은 **① 앱 코드 되돌리기 → ② 006 롤백**, 적용은 **① 006 적용 → ② 앱 배포** 순서다.
5. **Google Sheets 장애는 정적 사이트에 영향이 없다** — 시트를 읽는 것은 Next.js 앱의 `nextjs-app/src/lib/sheets.ts` 뿐이다. TTL 300초 캐시 + Stale 폴백(`stale_cache_fallback`) → 콜드 스타트 실패(`cold_start_upstream_failure`, 빈 목록 fail closed) 순으로 자동 완화되고, `/api/health` 와 `127a-ops-log-v1` 로그로 복구 상태를 확인한다.

---

## 1. 저장소 SQL 자산 지도 (실제 파일 기준 · 2026-12-27 `d6fb7c82`)

### 1.1 프로덕션 정본 마이그레이션 — `nextjs-app/supabase/migrations/`

| 버전 | 파일 | 줄 | 성격 | 만든 객체(실제 DDL) |
|---|---|---:|---|---|
| 001 | `001_init_production.sql` | 316 | DDL · 멱등 | 테이블 `public.search_events`(id·created_at·session_id·query_norm·results·lang·is_test) · `public.page_views`(id·created_at·browser_id·path·referrer_host·utm_source·utm_medium·utm_campaign·lang·is_test) · 호환 뷰 `public.page_events`(`security_invoker=true`, `page_views` select) · 함수 `public.search_events_guard_pii()`(BEFORE INSERT PII 가드 트리거) · 트리거 `search_events_guard_pii_trg` · 인덱스 8개(`search_events_created_idx`·`..._query_created_idx`·`..._session_created_idx`·`..._zero_created_idx`(부분, `results=0 and is_test=false`)·`..._research_lookup_idx`(부분) · `page_views_created_idx`·`..._browser_created_idx`·`..._path_created_idx`) · RLS deny 정책 `search_events_deny_public`·`page_views_deny_public`(둘 다 `as restrictive`, `using(false) with check(false)`, anon·authenticated) · 권한(`service_role` 전용 — `search_events` select/insert/update/delete, `page_views` select/insert 만(update·delete·truncate 회수 = append-only), `page_events` select) |
| 002 | **(없음)** | — | 결번 | 저장소 어느 브랜치에도 `002_*.sql` 이 없다. 롤백 대상으로 가정하지 않는다. |
| 003 | `003_lfg_and_profiles.sql` | 662 | DDL · 제안(144-A) | 테이블 `public.lfg_posts`·`public.gamer_profiles`·`public.lfg_reports`·`public.user_blocks` · 함수 `public.nexa_contains_pii(text)`·`lfg_posts_guard()`·`gamer_profiles_guard()`·`lfg_reports_guard()`·`lfg_reports_apply()`·`user_blocks_guard()`·`lfg_list_visible(text,text,timestamptz)`·`lfg_join_slot(uuid,smallint,text,timestamptz)`·`lfg_report_post(uuid,text,text,timestamptz)`·`cleanup_lfg_posts(interval,timestamptz)` · 트리거 5(`lfg_posts_guard_trg`·`gamer_profiles_guard_trg`·`lfg_reports_guard_trg`·`lfg_reports_apply_trg`·`user_blocks_guard_trg`) · 인덱스 7(`lfg_posts_active_game_idx`·`lfg_posts_expiry_idx`·`lfg_posts_author_created_idx`·`lfg_reports_post_idx`·`lfg_reports_reporter_idx`·`user_blocks_blocker_idx`·`user_blocks_blocked_idx`) · deny 정책 4(`*_deny_public`) · 시퀀스 `lfg_reports_id_seq`·`user_blocks_id_seq` |
| 004 | `004_lfg_realtime_and_manner.sql` | 526 | DDL · 제안(152-A) | 테이블 `public.lfg_manner_votes` · 뷰 `public.lfg_manner_scores` · 함수 `lfg_manner_votes_guard()`·`lfg_manner_vote(uuid,text,text,timestamptz)`·`lfg_posts_broadcast()` · 트리거 `lfg_manner_votes_guard_trg`·`lfg_posts_broadcast_trg` · 인덱스 2(`lfg_manner_votes_target_idx`·`..._voter_idx`) · 정책 `lfg_manner_votes_deny_public` · `realtime.messages` RLS 정책 `nexa_lfg_feed_read`(10개 게임 토픽만) · publication `supabase_realtime` 에 `public.lfg_posts` 추가(있을 때만) · pg_cron job `nexa_lfg_expire_cleanup`(있을 때만, `cron.schedule`) |
| 005 | `005_gamer_identity_cards.sql` | 287 | DDL · Draft(151-A) | 테이블 `public.gamer_identity_cards` · 함수 `gamer_identity_cards_guard()` · 트리거 `gamer_identity_cards_guard_trg` · 인덱스 2(`gamer_identity_cards_provider_idx`·`..._updated_idx`) · 정책 `gamer_identity_cards_deny_public` |
| 006 | `006_analytics_dimensions.sql` | — | DDL · **PR #316(173-A) 전용** | `public.page_views.device_class text`(+ CHECK `page_views_device_class_allowed`: `mobile`·`tablet`·`desktop`·`unknown`) · `public.search_events.game_slug text`(+ CHECK `search_events_game_slug_format`: null 또는 1~40자 `^[a-z0-9-]+$`) · 인덱스 `search_events_game_slug_created_idx (game_slug, created_at)` · 컬럼 코멘트 2개. **기존 컬럼·제약·트리거·RLS·권한은 무수정.** |

> **006 은 기준 `source`(`d6fb7c82`)에 아직 없다.** PR #316(`feat/173a-analytics-dimensions-006`)에만 있고, 병합 전에는 `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` 이 그 트리에만 존재한다. 006 롤백 절(§5.1)은 PR #316 병합 후에만 적용 대상이다.

### 1.2 레거시 · 부속 SQL — `supabase/` 와 `nextjs-app/supabase/`

| 파일 | 줄 | 성격 | 만든/읽는 객체 | 주의 |
|---|---:|---|---|---|
| `supabase/schema.sql` | 248 | DDL(122-A 레거시) | `public.search_events` + `public.page_events` **테이블**(001 의 `page_views` 와 다른 이름) · `search_events_guard_pii()` · 인덱스 8 · RLS deny 정책 2 | 001 주석 경고 그대로 — `schema.sql` 을 먼저 적용해 `page_events` **테이블**이 있는 DB 에 001 을 그대로 실행하면 `create or replace view public.page_events` 가 이름 충돌한다. 001 적용 전에 page_events 테이블 rename 또는 뷰 블록 건너뛰기. |
| `supabase/migrations/143a_ugc_tips.sql` | 325 | DDL · Draft(143-A) | `public.game_tip_features`·`public.game_tips`·`public.game_tip_votes` · 함수 `game_tips_normalize_body()`·`game_tips_enforce_feature_enabled()`·`game_tip_votes_require_published()`·`game_tip_votes_sync_helpful_count()`·`game_tip_features_touch()` · 트리거 5 · 인덱스 4(`game_tips_published_idx`·`game_tips_game_status_created_idx`·`game_tips_author_created_idx`·`game_tip_votes_voter_created_idx`) · deny 정책 3 | 001~006 과 독립(참조 없음). 저장소 루트 `supabase/migrations/` 에 있는 유일한 파일. |
| `supabase/analytics.sql` | 319 | 읽기 전용 SELECT | 122-A 리포트 | DML/DDL 없음 — 롤백 대상 아님(삭제해도 스키마 무영향). |
| `supabase/analytics_reports_5.sql` | 543 | 읽기 전용 SELECT 5종 | `public.page_events`(122-A 테이블 또는 001 호환 뷰) · `public.search_events` | 001 적용 후에는 호환 뷰 `page_events` 를 그대로 읽는다. |
| `nextjs-app/supabase/analytics_daily_ops.sql` | 570 | 읽기 전용 SELECT 6종(150-A/151-A) | `public.page_views`·`public.search_events` 직접 읽음 | 004·005·006 과 무관. |
| `nextjs-app/supabase/analytics_weekly_executive.sql` | — | 읽기 전용 SELECT 6종 · **PR #311(172-A) 전용** | `page_views`·`search_events`·`game_tip_features`·`game_tips`·`lfg_posts` | 기준 `source` 에 없다. 읽기 전용이라 롤백 대상 아님. |

### 1.3 앱 코드가 기대는 스키마 (롤백 순서 판단에 필요)

| 코드 | 테이블·컬럼 | 근거 |
|---|---|---|
| `nextjs-app/src/lib/analytics.ts` `insertSearchEvent()` | `search_events` — 컬럼 화이트리스트 `query_norm`·`results`·`lang`·`is_test`, PR #316(173-A)부터 `game_slug` 추가 | 006 이 추가한 컬럼을 INSERT 대상으로 쓴다 |
| `nextjs-app/src/lib/analytics.ts` `insertPageView()` | `page_views` — PR #316 부터 `device_class` 추가 | 006 컬럼 없이 이 코드가 배포되면 INSERT 가 컬럼 오류로 실패 |
| `nextjs-app/src/lib/sheets.ts` | 시트(Google Sheets)만 읽는다 — Supabase 테이블 무관 | §6 |
| `nextjs-app/src/app/api/health/route.ts` | 업스트림 호출 0 · 환경변수 존재 여부(`NEXT_PUBLIC_SUPABASE_URL`·`NEXT_PUBLIC_SUPABASE_ANON_KEY`·`SUPABASE_SERVICE_ROLE_KEY`)와 시트 캐시 상태만 반환 | §6.3 |

### 1.4 환경변수 이름 (값은 절대 문서·로그에 쓰지 않는다)

`nextjs-app/.env.example` 기준 — Supabase: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_AUTH_JWKS_URL`(선택). `SUPABASE_SERVICE_ROLE_KEY`·DB 비밀번호는 `NEXT_PUBLIC_` 접두 금지.
DB 직결 문자열(`postgresql://postgres:<DB_PASSWORD>@db.<project-ref>.supabase.co:5432/postgres`)은 Supabase Dashboard → Project Settings → Database → Connection string 에서 확인하고 **셸 환경변수나 vault 로만** 넘긴다 — 저장소·PR·로그·스크린샷 금지.

---

## 2. Supabase 백업 런북

### 2.1 백업 대상 (이 저장소가 만든다면 존재할 객체)

- 스키마 DDL: §1.1·§1.2 의 테이블 2 + 4 + 1 + 1 + 3(ugc_tips) = **11개**(`search_events`, `page_views`, `lfg_posts`, `gamer_profiles`, `lfg_reports`, `user_blocks`, `lfg_manner_votes`, `gamer_identity_cards`, `game_tip_features`, `game_tips`, `game_tip_votes`) + 뷰 2(`page_events`, `lfg_manner_scores`) + 함수 20(001 1 · 003 10 · 004 3 · 005 1 · 143a 5) + 트리거 14(1 · 5 · 2 · 1 · 5) + 정책 12(2 · 4 · 2 · 1 · 3) + 인덱스 23(8 · 7 · 2 · 2 · 4) — 전부 `public` 스키마(+ `realtime.messages` 정책 1 · cron job 1 · publication 등록 1 · bigserial 시퀀스 7).
- 데이터: `search_events`·`page_views`(수집 로그), 003~005 LFG·프로필·명함, 143a UGC 팁.
- 설정: RLS 정책·권한(GRANT/REVOKE)·`realtime.messages` 정책·pg_cron job·publication 등록.

### 2.2 사전 백업 (마이그레이션 적용·롤백 직전마다 1회)

**A. Supabase 대시보드 백업 상태 확인**

- Dashboard → Project Settings → Database → Backups: 일별 자동 백업 보관 기간과 PITR(Point-in-Time Recovery) 사용 가능 여부를 확인한다. **플랜·보관 기간은 저장소로 확인할 수 없다 — 적용 전 사용자/운영자가 확인할 항목.**
- 백업 복원 리허설은 프로덕션이 아닌 별도 프로젝트/브랜치에서 한다.

**B. 논리 백업 (`pg_dump`) — 스키마 + 데이터**

```bash
# DB 직결 문자열은 셸 환경변수로만 받는다 (저장소·로그 금지)
# export SUPABASE_DB_URL='postgresql://postgres:<DB_PASSWORD>@db.<project-ref>.supabase.co:5432/postgres'
mkdir -p backups
STAMP=$(date +%Y%m%d-%H%M)

# 1) custom 포맷 전체(스키마+데이터) — 복구용
pg_dump "$SUPABASE_DB_URL" --schema=public --format=custom \
  --file="backups/nexa-public-${STAMP}.dump"

# 2) 사람이 읽는 스키마 DDL — 대조·감사용
pg_dump "$SUPABASE_DB_URL" --schema=public --schema-only \
  --file="backups/nexa-public-schema-${STAMP}.sql"

# 3) 주의: realtime·cron 스키마는 Supabase 관리 스키마라 --schema=public 만으로는 빠진다.
#    publication·cron job 은 아래 "설정 스냅샷"으로 따로 남긴다.
```

**C. 설정 스냅샷 (public 밖 상태) — 읽기 전용 SQL**

```sql
-- publication 등록
select pubname, schemaname, tablename from pg_publication_tables where pubname = 'supabase_realtime';
-- pg_cron job
select jobid, jobname, schedule, command from cron.job where jobname = 'nexa_lfg_expire_cleanup';
-- RLS·정책
select tablename, policyname, roles, cmd, permissive, qual, with_check from pg_policies where schemaname in ('public','realtime');
-- 권한 요약
select grantee, table_name, privilege_type from information_schema.role_table_grants
 where table_schema = 'public' and grantee in ('anon','authenticated','service_role') order by 2,1,3;
-- 함수 목록(서명 포함)
select n.nspname, p.proname, pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' order by 2;
```

**D. 백업 검증 (복구 전에 반드시)**

```bash
# dump 안의 객체 나열 — 표 §1.1 의 객체 수와 대조
pg_restore --list "backups/nexa-public-${STAMP}.dump" | grep -E 'TABLE |VIEW |FUNCTION |TRIGGER |POLICY |INDEX ' | wc -l
ls -la backups/nexa-public-${STAMP}.dump
sha256sum "backups/nexa-public-${STAMP}.dump" > "backups/nexa-public-${STAMP}.dump.sha256"
```

- 보관: `backups/` 는 커밋하지 않는다(개인정보·DB 내용이 들어갈 수 있음). 오프사이트 사본은 사용자의 승인된 저장소에만 둔다.
- **복구 리허설(분기 1회 또는 롤백 전)**: 별도 Supabase 프로젝트에 `pg_restore --no-owner --no-privileges --schema=public -f backups/...dump` 또는 `psql "$STAGING_DB_URL" -f backups/nexa-public-schema-${STAMP}.sql` 후 §3.2 검증 SQL 로 객체 수를 확인한다.

### 2.3 적용 후 백업

- 마이그레이션 적용 직후 같은 `pg_dump` 를 한 번 더 떠서 "적용 후 기준선"으로 남긴다. 006 적용 직후라면 `device_class`·`game_slug` 컬럼과 인덱스가 dump 에 보여야 한다.

### 2.4 백업에서 복구할 때 (전체 되돌리기)

```bash
# ⚠ 운영 DB 전체 복구는 최후 수단 — 부분 롤백은 §5 의 역순 DDL 을 먼저 쓴다.
# 빈 프로젝트에서 검증된 dump 를 복원하는 예시(운영 프로젝트 덮어쓰기는 사용자 승인 후):
pg_restore "$SUPABASE_DB_URL" --schema=public --no-owner --no-privileges --clean --if-exists \
  --file=backups/nexa-public-${STAMP}.dump || true
# --clean 은 public 스키마의 기존 객체를 지운다 — 데이터 손실. 먼저 §2.2 B 로 현재 상태를 백업할 것.
```

> Supabase 대시보드의 "Restore" 또는 PITR 은 플랜·시점 선택이 필요하다(운영자 작업). PITR 시점은 마이그레이션 직전으로 잡는다.

---

## 3. 적용 순서와 사후 검증

### 3.1 순서 (파일 주석의 적용 순서 그대로)

1. `nextjs-app/supabase/migrations/001_init_production.sql` — 기준 테이블·RLS·PII 가드.
   - ⚠ 122-A `supabase/schema.sql` 을 먼저 적용해 `page_events` **테이블**이 이미 있으면 001 의 호환 뷰 이름이 충돌한다(§1.2). 대안: `alter table public.page_events rename to page_events_122a;` 후 001 실행, 또는 001 의 `create or replace view public.page_events` 블록을 건너뛰고 122-A 경로를 폐기.
2. `003_lfg_and_profiles.sql` → `004_lfg_realtime_and_manner.sql` (004 는 003 의 `lfg_posts`·`nexa_contains_pii`·`cleanup_lfg_posts` 를 참조한다).
3. `005_gamer_identity_cards.sql` (001 다음이면 어디든 독립 — 003·004 와 참조 없음).
4. `006_analytics_dimensions.sql` — **PR #316 병합 후에만 존재**. 001 의 `page_views`·`search_events` 에 컬럼 2 + 인덱스 1.
5. (별개) `supabase/migrations/143a_ugc_tips.sql` — UGC 팁 기능을 켤 때만, 001~006 과 독립.
6. 읽기 전용 리포트(`supabase/analytics.sql`·`analytics_reports_5.sql`·`nextjs-app/supabase/analytics_daily_ops.sql`)는 DDL 이 아니므로 적용 "대상"이 아니다 — SQL Editor 에서 돌리기만 한다.

- 각 파일은 멱등(`if not exists` · `drop ... if exists` 후 재생성 · `do $$` 로 제약 존재 확인)이지만, **트랜잭션으로 묶여 있지 않다**. SQL Editor 에서 파일 전체를 실행하고 실패하면 중간 상태를 §3.2 와 §5 로 점검·정리한다.
- Supabase CLI 마이그레이션 이력(`supabase_migrations.schema_migrations`)을 쓰려면: CLI 기본 경로는 `supabase/migrations/` 인데 001~006 은 `nextjs-app/supabase/migrations/` 에 있고 파일명도 `001_…`·`143a_…` 로 번호 규칙이 섞여 있다. **이력 테이블 방식은 아직 검증하지 않았다** — 지금은 SQL Editor 수동 1회 실행 + §2 백업 + §3.2 검증을 권장한다.

### 3.2 사후 검증 SQL (읽기 전용)

```sql
-- ① 테이블·뷰
select table_name, table_type from information_schema.tables
 where table_schema = 'public' and table_name in
   ('search_events','page_views','page_events','lfg_posts','gamer_profiles','lfg_reports','user_blocks',
    'lfg_manner_votes','lfg_manner_scores','gamer_identity_cards','game_tip_features','game_tips','game_tip_votes')
 order by 1,2;
-- 기대: 001 적용 → search_events·page_views(BASE TABLE) + page_events(VIEW) …
--       003 → +4 TABLE, 004 → +1 TABLE +1 VIEW, 005 → +1 TABLE(006 은 테이블을 만들지 않는다)

-- ② 함수
select p.proname, pg_get_function_identity_arguments(p.oid) as args
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
 where n.nspname = 'public' and p.proname in
   ('search_events_guard_pii','nexa_contains_pii','lfg_posts_guard','gamer_profiles_guard',
    'lfg_reports_guard','lfg_reports_apply','user_blocks_guard','lfg_list_visible','lfg_join_slot',
    'lfg_report_post','cleanup_lfg_posts','lfg_manner_votes_guard','lfg_manner_vote','lfg_posts_broadcast',
    'gamer_identity_cards_guard','game_tips_normalize_body','game_tips_enforce_feature_enabled',
    'game_tip_votes_require_published','game_tip_votes_sync_helpful_count','game_tip_features_touch')
 order by 1;

-- ③ 트리거(내부 트리거 제외)
select tgname, tgrelid::regclass as table_name, tgenabled
  from pg_trigger where not tgisinternal
   and tgrelid::regclass::text like 'public.%' order by 2,1;

-- ④ RLS 켜짐 + 정책
select c.relname, c.relrowsecurity as rls_enabled, count(p.policyname) as policies
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  left join pg_policies p on p.schemaname = 'public' and p.tablename = c.relname
 where n.nspname = 'public' and c.relkind = 'r'
   and c.relname in ('search_events','page_views','lfg_posts','gamer_profiles','lfg_reports','user_blocks',
                     'lfg_manner_votes','gamer_identity_cards','game_tip_features','game_tips','game_tip_votes')
 group by 1,2 order by 1;  -- 기대: 전부 rls_enabled = true

-- ⑤ anon·authenticated 에 테이블 권한이 없어야 한다(default deny)
select table_name, grantee, privilege_type from information_schema.role_table_grants
 where table_schema = 'public' and grantee in ('anon','authenticated') order by 1,2,3;  -- 기대: 0행

-- ⑥ 인덱스
select tablename, indexname from pg_indexes
 where schemaname = 'public' and tablename in ('search_events','page_views','lfg_posts','gamer_profiles',
       'lfg_reports','user_blocks','lfg_manner_votes','gamer_identity_cards','game_tips','game_tip_votes')
 order by 1,2;

-- ⑦ 006 적용 확인(006 은 [검증 SQL] ①~⑦ 블록을 파일 안에 직접 갖고 있다)
select table_name, column_name, data_type, is_nullable from information_schema.columns
 where table_schema = 'public'
   and ((table_name='page_views' and column_name='device_class')
     or (table_name='search_events' and column_name='game_slug')) order by 1,2;
-- 기대: 2행(text · YES)
```

- 001 파일 끝의 `[검증 SQL]` 블록과 006 파일 끝의 `[검증 SQL]` ①~⑦ 도 그대로 실행한다(둘 다 읽기 전용 select + `begin; insert …; rollback;` 트랜잭션 시험).

---

## 4. 롤백 원칙 (공통)

1. **먼저 백업** — §2.2 B·C. 롤백 DDL 은 데이터를 지운다(테이블 drop = 행 전체 상실).
2. **트랜잭션 드라이런** — 아래 각 절의 SQL 을 `begin;` … `rollback;` 으로 먼저 실행해 오류가 없는지 본다. `drop ... if exists` 는 이미 없는 객체도 오류 없이 넘어간다.
3. **역순 의존성** — 006 → 005 → 004 → 003 → 001. 004·003 은 서로 참조(004 가 003 의 `nexa_contains_pii`·`lfg_posts`·`cleanup_lfg_posts` 를 쓴다)하므로 004 를 먼저 내린다. 003 을 먼저 내리면 004 의 함수가 깨진다.
4. **DB 보다 앱을 먼저 되돌린다** — 006 은 예외: 173-A 앱 코드가 `game_slug`·`device_class` 를 INSERT 하므로, DB 에서 컬럼을 내린 뒤 그 코드가 배포돼 있으면 로그 수집이 오류를 낸다. 롤백 순서: ① 앱 배포를 006 이전 커밋으로 되돌림(또는 PR #316 revert) → ② §5.1 006 롤백. 반대로 006 을 다시 적용할 때는 ① 006 적용 → ② 앱 배포.
5. **읽기 전용 리포트 파일은 롤백 대상이 아니다** — `analytics.sql`·`analytics_reports_5.sql`·`analytics_daily_ops.sql`·`analytics_weekly_executive.sql` 은 DDL 이 없으므로 지울 스키마 객체가 없다. 원천 테이블을 내리면 그 리포트는 당연히 오류를 낸다.
6. **삭제 대신 보존이 필요하면** — `alter table public.xxx rename to xxx_rollback_YYYYMMDD;` 후 백업 확인 뒤 별도 승인으로 drop. (기본 롤백 SQL 은 drop 이다.)

---

## 5. 마이그레이션 001~006 롤백 SQL (역순)

> 전부 SQL Editor(service_role/DB 소유자)에서 실행한다. 각 블록 앞에 `begin;` … 뒤에 `rollback;`(검토) 또는 `commit;`(실행).
> 함수 서명은 §1.1 의 실제 정의(기본값 인자는 `drop function` 에 적지 않는다)와 같다.

### 5.1 006 `006_analytics_dimensions.sql` (173-A · PR #316)

만든 것: `page_views.device_class` + CHECK `page_views_device_class_allowed` · `search_events.game_slug` + CHECK `search_events_game_slug_format` · 인덱스 `search_events_game_slug_created_idx` · 컬럼 코멘트 2개.
데이터 손실: `device_class`·`game_slug` 값 전체(001/003~005 객체는 무영향).

```sql
begin;
-- 1) 인덱스 → 2) 제약 → 3) 컬럼 순. (컬럼 drop 시 그 컬럼 제약·인덱스는 자동 drop 이지만 명시한다)
drop index if exists public.search_events_game_slug_created_idx;
alter table public.search_events drop constraint if exists search_events_game_slug_format;
alter table public.search_events drop column if exists game_slug;
alter table public.page_views   drop constraint if exists page_views_device_class_allowed;
alter table public.page_views   drop column if exists device_class;
-- 컬럼 코멘트는 컬럼 drop 과 함께 사라진다.
-- 검증: 아래가 0행이어야 한다.
select table_name, column_name from information_schema.columns
 where table_schema='public' and table_name in ('page_views','search_events')
   and column_name in ('device_class','game_slug');
rollback;  -- 검토 후 commit;
```

- 확인: 001 의 PII 가드 트리거 `search_events_guard_pii_trg` 는 건드리지 않는다(006 이 무수정이었으므로 006 롤백도 무수정).
- 재적용: `006_analytics_dimensions.sql` 전체가 멱등이다(§5.1 의 drop 후 다시 실행해도 `add column if not exists`·`pg_constraint` 확인·`create index if not exists`).

### 5.2 005 `005_gamer_identity_cards.sql` (151-A)

```sql
begin;
drop policy if exists gamer_identity_cards_deny_public on public.gamer_identity_cards;
drop trigger if exists gamer_identity_cards_guard_trg on public.gamer_identity_cards;
drop function if exists public.gamer_identity_cards_guard();
drop table if exists public.gamer_identity_cards;  -- 인덱스 2개(gamer_identity_cards_provider_idx·_updated_idx)도 함께 drop
rollback;  -- 검토 후 commit;
```

### 5.3 004 `004_lfg_realtime_and_manner.sql` (152-A)

만든 것: `public.lfg_manner_votes` · 뷰 `public.lfg_manner_scores` · 함수 3 · 트리거 2 · 인덱스 2 · 정책 `lfg_manner_votes_deny_public` · `realtime.messages` 정책 `nexa_lfg_feed_read` · cron job `nexa_lfg_expire_cleanup` · publication `supabase_realtime` 의 `public.lfg_posts`.
순서: cron job → publication 등록 → realtime 정책 → public 쪽 트리거·함수·뷰·테이블.

```sql
begin;
-- 1) pg_cron job (cron 스키마가 없으면 아무 것도 하지 않는다 — 004 가 만든 가드와 같은 조건)
do $$
declare v_job_id bigint;
begin
  if to_regclass('cron.job') is not null then
    for v_job_id in select jobid from cron.job where jobname = 'nexa_lfg_expire_cleanup' loop
      perform cron.unschedule(v_job_id);
    end loop;
  end if;
end $$;

-- 2) publication 등록 (publication 이 있을 때만)
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and exists (select 1 from pg_publication_tables
                  where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'lfg_posts') then
    alter publication supabase_realtime drop table public.lfg_posts;
  end if;
end $$;

-- 3) realtime.messages 정책 (Supabase 전용 스키마)
drop policy if exists nexa_lfg_feed_read on realtime.messages;

-- 4) public 쪽 (참조 역순)
drop policy if exists lfg_manner_votes_deny_public on public.lfg_manner_votes;
drop trigger if exists lfg_posts_broadcast_trg on public.lfg_posts;
drop function if exists public.lfg_posts_broadcast();
drop trigger if exists lfg_manner_votes_guard_trg on public.lfg_manner_votes;
drop function if exists public.lfg_manner_votes_guard();
drop function if exists public.lfg_manner_vote(uuid, text, text, timestamptz);
drop view if exists public.lfg_manner_scores;
drop table if exists public.lfg_manner_votes;  -- 인덱스 2개 함께 drop
rollback;  -- 검토 후 commit;
```

- `realtime.messages` 나 `publication supabase_realtime` 는 Supabase 관리 스키마다. 순수 PostgreSQL 테스트 DB 면 2)·3) 은 건너뛴다(004 도 같은 가드로 만든다).

### 5.4 003 `003_lfg_and_profiles.sql` (144-A) — 004 롤백 뒤에만

만든 것: 테이블 4(`lfg_posts`·`gamer_profiles`·`lfg_reports`·`user_blocks`) · 함수 10 · 트리거 5 · 인덱스 7 · 정책 4 · 시퀀스 2.

```sql
begin;
-- 정책
drop policy if exists lfg_posts_deny_public      on public.lfg_posts;
drop policy if exists gamer_profiles_deny_public on public.gamer_profiles;
drop policy if exists lfg_reports_deny_public    on public.lfg_reports;
drop policy if exists user_blocks_deny_public    on public.user_blocks;

-- 트리거 → 함수
drop trigger if exists lfg_posts_guard_trg     on public.lfg_posts;
drop trigger if exists gamer_profiles_guard_trg on public.gamer_profiles;
drop trigger if exists lfg_reports_guard_trg   on public.lfg_reports;
drop trigger if exists lfg_reports_apply_trg   on public.lfg_reports;
drop trigger if exists user_blocks_guard_trg   on public.user_blocks;

drop function if exists public.lfg_reports_apply();
drop function if exists public.lfg_reports_guard();
drop function if exists public.lfg_posts_guard();
drop function if exists public.gamer_profiles_guard();
drop function if exists public.user_blocks_guard();
drop function if exists public.lfg_list_visible(text, text, timestamptz);
drop function if exists public.lfg_join_slot(uuid, smallint, text, timestamptz);
drop function if exists public.lfg_report_post(uuid, text, text, timestamptz);
drop function if exists public.cleanup_lfg_posts(interval, timestamptz);

-- 테이블(자식 → 부모 순: lfg_reports 가 lfg_posts 를 참조한다)
drop table if exists public.lfg_reports;    -- 인덱스 lfg_reports_post_idx·_reporter_idx·시퀀스 lfg_reports_id_seq 함께 drop
drop table if exists public.user_blocks;    -- 인덱스 2개·시퀀스 user_blocks_id_seq 함께 drop
drop table if exists public.lfg_posts;      -- 인덱스 3개 함께 drop
drop table if exists public.gamer_profiles;

-- 마지막: PII 판별 함수(003 이 만들고 004 도 쓰던 것 — 004 를 이미 내렸으므로 안전)
drop function if exists public.nexa_contains_pii(text);
rollback;  -- 검토 후 commit;
```

### 5.5 001 `001_init_production.sql` (149-A) — 가장 마지막

만든 것: `search_events`·`page_views` 테이블, 뷰 `page_events`, 함수 `search_events_guard_pii()`, 트리거 `search_events_guard_pii_trg`, 인덱스 8, 정책 2, 권한. **검색·페이지 분석 로그 전체가 사라진다 — 먼저 §2.2 B 로 백업.**

```sql
begin;
-- 뷰가 테이블 page_views 를 참조하므로 뷰 먼저
drop policy if exists search_events_deny_public on public.search_events;
drop policy if exists page_views_deny_public    on public.page_views;
drop view if exists public.page_events;
drop trigger if exists search_events_guard_pii_trg on public.search_events;
drop table if exists public.page_views;   -- 인덱스 3개·시퀀스 page_views_id_seq·정책 함께 drop
drop table if exists public.search_events; -- 인덱스 5개·시퀀스 search_events_id_seq·트리거·정책 함께 drop
drop function if exists public.search_events_guard_pii();
rollback;  -- 검토 후 commit;
```

- 122-A `supabase/schema.sql` 로 되돌아갈 거라면: 위 001 롤백 뒤 `supabase/schema.sql` 을 다시 실행한다(`search_events`·`page_events` 테이블 + `search_events_guard_pii()` 재생성, 멱등). 둘은 상호 배타 — `page_events` 이름이 테이블(122-A)과 뷰(001)로 충돌한다(§1.2).
- 001 롤백 전에 006 을 먼저 내려야 한다(006 롤백 §5.1 의 `drop column if exists` 는 컬럼이 없어도 안전하지만, 순서는 006 → 001).

### 5.6 143a `supabase/migrations/143a_ugc_tips.sql` (143-A) — 켰다면

```sql
begin;
drop policy if exists game_tip_votes_deny_public    on public.game_tip_votes;
drop policy if exists game_tips_deny_public         on public.game_tips;
drop policy if exists game_tip_features_deny_public on public.game_tip_features;
drop trigger if exists game_tip_votes_sync_helpful_count_trg on public.game_tip_votes;
drop trigger if exists game_tip_votes_require_published_trg  on public.game_tip_votes;
drop trigger if exists game_tips_enforce_feature_enabled_trg on public.game_tips;
drop trigger if exists game_tips_normalize_body_trg          on public.game_tips;
drop trigger if exists game_tip_features_touch_trg           on public.game_tip_features;
drop function if exists public.game_tip_votes_sync_helpful_count();
drop function if exists public.game_tip_votes_require_published();
drop function if exists public.game_tips_enforce_feature_enabled();
drop function if exists public.game_tips_normalize_body();
drop function if exists public.game_tip_features_touch();
drop table if exists public.game_tip_votes;
drop table if exists public.game_tips;
drop table if exists public.game_tip_features;
rollback;  -- 검토 후 commit;
```

### 5.7 롤백 후 확인 체크리스트

- §3.2 검증 SQL ①~⑦ 재실행: 남아 있으면 안 되는 객체 0행, 남길 객체는 정상.
- `GET /api/health`(Next.js 앱이 떠 있을 때): `supabase.configured`·`analytics.storage_ready` 값이 기대와 같은지. 환경변수를 지우면 `mode: "fallback_safe"` 로 안전 폴백한다.
- 롤백 뒤 앱: 006 롤백이면 173-A 이전 배포가 떠 있는지 확인(§4-4). 실패 로그가 없어야 한다.
- 롤백 기록: 무엇을·언제·왜 되돌렸는지 PR/이슈에 남긴다. PR #316 은 close 하지 않고 상태만 기록한다.

---

## 6. Google Sheets 장애 복구 런북

### 6.1 시트에 의존하는 것은 Next.js 앱뿐

- **정적 사이트(`goldmir-95.github.io`)는 시트에 의존하지 않는다.** 데이터는 저장소의 JSON(`data/game-data/silver-palace/*.json`, `data/tft/meta.json` 등) → `scripts/build.py` → `dist/` 정적 생성(SSG)이다. 시트가 죽어도 정적 사이트·검색·허브는 정상이다.
- 시트를 읽는 어댑터: `nextjs-app/src/lib/sheets.ts` (149-A — 141-A `packages/nexa-next-migration/src/sheets/*` 를 one module 로 통합).
  - `missions` 시트 = 실버 팰리스 — 공통 10열 + 확장 3열 = **13열**(`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url, category, tip, likes`), 기본 범위 `missions!A1:M`.
  - `ananta_missions` 시트 = ANANTA — 공통 10열 + 확장 8열 = **18열**, 기본 범위 `ananta_missions!A1:R`.
  - 공개 노출은 `status === "published"` 행만. 헤더·행 구조가 깨지면 공개 목록을 비운다(fail closed).
- 환경변수(이름만): `GOOGLE_SERVICE_ACCOUNT_EMAIL`·`GOOGLE_PRIVATE_KEY`(또는 `GOOGLE_APPLICATION_CREDENTIALS`), `NEXA_MISSIONS_SHEET_ID`·`NEXA_MISSIONS_SHEET_TAB`·`NEXA_MISSIONS_SHEET_RANGE`, `NEXA_ANANTA_SHEET_ID`·`NEXA_ANANTA_SHEET_TAB`·`NEXA_ANANTA_SHEET_RANGE`, `NEXA_SHEET_CACHE_TTL_SECONDS`(기본 300), `NEXA_SHEET_FETCH_TIMEOUT_MS`.
- 검증 도구(모두 오프라인 · 네트워크 0): `scripts/cms_cache_sim.py`(캐시 5시나리오) · `scripts/validate_missions_sheet.py`(실버 13열, 기본 경로 `data/game-data/silver-palace/missions.json`) · `scripts/validate_ananta_missions_sheet.py`(ANANTA 18열) · `scripts/ananta_sheet_connector_check.py`(CSV/TSV/JSON 응답 검사 · `--selftest`).

### 6.2 자동 완화 동작 (코드에 이미 있는 것 — `nextjs-app/src/lib/sheets.ts`)

| 상태 | `source` | `warning` / `error_code` | 사용자에게 보이는 것 | 비고 |
|---|---|---|---|---|
| TTL(기본 300초) 안 캐시 | `cache`/`fresh` | `null` | 직전 성공 행 | 업스트림 호출 0 (`cache_hit_fresh`) |
| 업스트림 성공 | `fresh` | `null` | 새 행 | `upstream_refresh_ok` · `fetched_at` 갱신 |
| 만료 후 업스트림 실패 — 캐시 있음 | `stale` | `warning: "stale_cache_fallback"` | **직전 정상 스냅샷 유지** (stale=true) | `error_code`: `upstream_timeout`(504)·`upstream_5xx`·`upstream_invalid_payload`(502)·`upstream_error`. `fetched_at` 은 그대로 → 다음 조회가 다시 업스트림 시도 |
| 만료 후 업스트림 실패 — 캐시 없음(콜드 스타트) | `empty` | `warning: "cold_start_upstream_failure"` | 빈 목록(예외 안 던짐) | fail closed — 틀린 데이터보다 빈 목록 |
| 환경변수 없음 | — | `not_connected_mock_contract_only` | 빈 목록, 외부 호출 0 | 비밀값 누락과 장애를 혼동하지 않는다 |

- 운영 로그 `127a-ops-log-v1` (1줄 JSON, `console.info`): `ts` · `tab` · `event`(`cache_hit_fresh`·`upstream_refresh_ok`·`stale_cache_fallback`·`cold_start_upstream_failure`) · `cache_age_s` · `upstream_status` · `fallback_used` · `error_code` · `rows_served`. 자유 텍스트·원문 검색어·비밀값 없음.
- 캐시는 **인메모리**다 — 서버리스 인스턴스마다 따로다. 콜드 스타트가 잦거나 인스턴스가 새로 뜨면 stale 폴백할 스냅샷이 없다(한계).

### 6.3 장애 감지 → 분류 → 복구 절차

**1) 감지 — `GET /api/health`** (`nextjs-app/src/app/api/health/route.ts` · `force-dynamic` · `Cache-Control: no-store` · 업스트림 호출 0 · 200 JSON · 비밀값은 이름과 존재 여부만)

```json
{
  "ok": true, "status": "ok | degraded", "mode": "production_ready | fallback_safe",
  "env": {"present": ["..."], "missing": ["..."]},
  "sheets": {"missions": {"configured": true, "credentials_present": true,
      "status": "credentials_present_live_unverified | not_connected_mock_contract_only",
      "cache": {"initialized": true, "source": "fresh | cache | stale | empty | uninitialized",
                "fetched_at": 0, "cache_age_s": 0, "rows_published": 0, "upstream_calls": 0,
                "last_event": "stale_cache_fallback", "last_error_code": "upstream_timeout",
                "stale_fallback_used": true}}},
  "supabase": {"configured": true},
  "analytics": {"storage_ready": true, "search_events_table": "search_events", "page_views_table": "page_views"},
  "site": {"url_configured": true, "origin": "https://goldmir-95.github.io"}
}
```

- `sheets.*.cache.last_event` 가 `stale_cache_fallback` / `cold_start_upstream_failure` 이면 시트 업스트림 장애다.
- `mode: "fallback_safe"` 는 Supabase 또는 시트가 준비 안 됨(환경변수 누락 포함)이라는 뜻 — 장애와 구분하려면 `env.missing` 과 `sheets.*.configured` 를 본다.
- `status: "degraded"` = `env.missing` 이 비어 있지 않음.

**2) 분류 — `error_code` 별**

| `error_code` | HTTP 성격 | 원인 후보 | 확인 |
|---|---|---|---|
| `upstream_timeout` | 504 | Sheets API 지연·네트워크·`NEXA_SHEET_FETCH_TIMEOUT_MS` 너무 짧음 | 로그 `upstream_status`·`cache_age_s`; 타임아웃 값 확인 |
| `upstream_5xx` | 5xx | Google Sheets 장애·할당량 초과(429 포함 시 status 기록) | Google Workspace 상태 페이지·시트 편집 잠금 여부 |
| `upstream_invalid_payload` | 502 | 시트 범위(`!A1:M` / `!A1:R`) 변경·헤더/행 구조 깨짐·탭 이름 변경·빈 응답 | 시트 탭 이름(`NEXA_*_SHEET_TAB`)과 범위·헤더 행 확인 |
| `upstream_error` | 500 | 권한(서비스 계정 보기 전용 공유 해제)·키 만료·기타 | 서비스 계정 이메일에 시트 공유 유지 여부·Google Cloud 키 상태 |
| `not_connected_mock_contract_only` | — | 환경변수 누락(오류 아님) | `/api/health` 의 `env.missing` |

**3) 복구**

- **일시 장애(5xx·타임아웃)**: 사용자 조치 불필요. 캐시가 있으면 `stale_cache_fallback` 으로 직전 스냅샷을 계속 서빙하고, TTL(300초)이 지나면 다음 조회가 업스트림을 다시 시도해 성공 시 자동으로 `fresh` 로 돌아온다(`upstream_refresh_ok`). 인스턴스 재시작도 불필요하다.
- **콜드 스타트 실패(`cold_start_upstream_failure`)**: 그 인스턴스는 빈 목록(fail closed)을 낸다. 업스트림이 회복되면 다음 요청에서 다시 시도해 성공하면 채워진다 — **캐시를 인위적으로 채우는 우회로는 없다**(빈 응답을 정상 데이터로 넣지 않는다).
- **시트 내용·구조 문제(`upstream_invalid_payload`)**: 시트에서 직접 고친다(운영자/사용자 Google 계정 작업).
  1. 탭 이름·범위 확인: 실버는 `missions!A1:M`(13열), ANANTA 는 `ananta_missions!A1:R`(18열). 탭 이름을 바꿨다면 환경변수(`NEXA_MISSIONS_SHEET_TAB`·`NEXA_MISSIONS_SHEET_RANGE` 등)를 함께 맞춘다.
  2. 헤더 순서 = 열 계약 순서(`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url, category, tip, likes` / ANANTA 는 10열 + `category, region, district, chapter, open_world_elements, official_source_url, tip, likes`).
  3. `status` 는 `published` 만 노출. `slug` 는 소문자·숫자·하이픈, 시트 전체(초안 포함) 중복 금지(중복 slug 는 전부 제외).
  4. 고친 시트를 내보내 **오프라인 검증기로 먼저 검사**한다:
     ```bash
     python3 scripts/validate_missions_sheet.py --json                 # 기본 data/game-data/silver-palace/missions.json (13열)
     python3 scripts/validate_missions_sheet.py <내보낸 missions.json> --json
     python3 scripts/validate_ananta_missions_sheet.py --json <내보낸 ananta_missions.json>
     python3 scripts/ananta_sheet_connector_check.py <응답.csv|tsv|json> --tab ananta_missions --json
     ```
     `ok: true`·`problems: []` 를 확인한 뒤 시트를 저장한다.
  5. 시트 저장 뒤 TTL 300초 이내 자동 반영. 즉시 확인이 필요하면 `/api/health` 의 `cache.source`·`last_event` 가 `upstream_refresh_ok` 로 바뀌는지 본다.
- **권한·키 문제(`upstream_error`)**: 서비스 계정 이메일이 시트에 '보기 전용'으로 공유돼 있는지, Google Cloud 콘솔에서 키가 비활성/만료가 아닌지 확인한다. 키를 재발급했다면 Vercel Project Settings → Environment Variables 에서 `GOOGLE_PRIVATE_KEY`·`GOOGLE_SERVICE_ACCOUNT_EMAIL` 을 갱신하고 **Vercel 재배포** 후 `/api/health` 로 확인한다(값은 로그·PR·채팅에 남기지 않는다 — vault/환경변수 패널에만).
- **환경변수 누락(`not_connected_mock_contract_only`)**: `/api/health` 의 `env.missing` 목록을 채운다. 하나도 없어도 앱은 빌드·기동된다(안전 폴백).

**4) 오프라인 회귀 확인 (네트워크 0)**

```bash
python3 scripts/cms_cache_sim.py
# [cms-cache-sim] 자체 점검 5종 OK — TTL 300초 · 신선 1 · 캐시 히트 0회 · 갱신 · Stale 폴백 · 콜드 스타트 실패
```

- `scripts/cms_cache_sim.py` 는 주입된 시계로 신선→캐시 히트→갱신→Stale 폴백→콜드 스타트 실패 5시나리오를 결정적으로 재현한다(실제 시트 API·네트워크 안 씀).

### 6.4 예방 체크리스트

- 시트 열·탭을 바꿀 때는 **한 번에 세 곳**을 맞춘다: 시트 헤더 · Python 검증기(`scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` / ANANTA 스키마 JSON) · `nextjs-app/src/lib/sheets.ts` 의 열 계약(`MISSIONS_COLUMNS`·`ANANTA_SHEET_COLUMNS`). 하나만 바꾸면 `upstream_invalid_payload` 또는 행 전량 제외로 조용히 목록이 빈다.
- 정기 점검(주 1회): `cms_cache_sim.py` + `validate_missions_sheet.py --json` + `/api/health` 확인.
- 시트 서비스 계정 키·시트 ID 는 사용자 계정 소유다 — 재발급·권한 변경은 사용자 승인 후에만 한다.

---

## 7. 이번 작업에서 하지 않은 것 (미검증 · 한계)

- **Supabase 프로젝트 연결·적용·백업·롤백 실행 0건.** 이 문서의 SQL 은 저장소 파일 구조(객체 이름·서명·순서)에서 정리한 절차이며 실제 Postgres 에서 돌려 보지 않았다.
- 006 은 기준 `source`(`d6fb7c82`)에 없다(PR #316 173-A). 006 관련 서술은 `feat/173a-analytics-dimensions-006` 의 `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` 내용을 근거로 한다.
- 002 마이그레이션은 존재하지 않는다(결번).
- Supabase 자동 백업 보관 기간·PITR 가능 여부·플랜은 저장소로 알 수 없다(사용자 확인 항목).
- `supabase` CLI 마이그레이션 이력 테이블 방식은 경로·파일명 불일치로 미검증이다.
- Google Sheets 실제 조회·OAuth·서비스 계정은 이 저장소에 연결된 적이 없다. §6 의 확인 명령은 모두 오프라인 도구(`cms_cache_sim.py` 자체 점검 5/5 OK · `validate_missions_sheet.py --json` ok=true 실측)만 검증했다.
- 롤백 SQL 은 `drop ... if exists` 멱등 형태지만 실제 DB 실행·재적용 왕복은 미검증이다.
