# 182-A — PR #327 결합 실측 소견 2건 완결: `007_alert_subscriptions` 롤백 절 보강 · ANANTA 검증기 기준선 패치

> 기준 `origin/source` `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` → 작업 브랜치 `feat/182a-007-rollback-and-ananta-patch` (**Draft PR · 병합·운영 배포·PR close 없음**)
> 지시서: 2026-12-27 22:48 KST 갱신 180~182차 — `[Phase A3 · 182-A]` (PR #327 결합 실측 소견 2건 완결)
> 산출물: 이 문서 · `tests/182a/patches/176a_ananta_home_link_compat.patch` · `tests/182a/fixtures/pr320_validate_ananta_launch_ready.py` · `tests/182a/fixtures/pr321_007_alert_subscriptions.sql` · `tests/182a/snapshot_pr_refs.json` · `tests/182a/test_182a_rollback_and_ananta_patch.py`
> 수정 범위: `docs/182a-*` · `tests/182a/**` 뿐이다. `site/**` · `data/**` · `scripts/**`(특히 `scripts/build.py`) · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` 는 수정하지 않았다(빌드 산출물 `dist/**` 는 검증 후 HEAD 로 복원).

## 0. 핵심 요약 (5줄)

1. **007 롤백 절 누락을 공식 보완했다** — PR #321(175-A) `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` 이 만든 객체(테이블 1 · 제약 7 · 코멘트 7 · 인덱스 3 · 트리거 함수 1 · 트리거 1 · RLS 정책 1 · 권한 3종)를 이름·타입까지 PR #321 원문에서 대조하고, 역순 롤백 SQL(§3)과 롤백 후 검증 체크리스트(§3.3)를 고정했다.
2. **롤백 SQL 은 `pglast` 구문 검증을 통과한다** — `begin; drop trigger/policy/index/table/function … if exists …; rollback;` 형태이고, 모든 문장에 `IF EXISTS`가 붙어 재실행에도 안전하다(§3.2).
3. **ANANTA 검증기 기준선 1건을 1-헝크 패치로 제출한다** — PR #320(176-A) `scripts/validate_ananta_launch_ready.py` 의 `ananta_hub.html_basics` 가 NEXA 홈 링크로 `href="{{BASE}}/ko/"` 만 요구하던 줄을 `href="{{BASE}}/"` 와 `href="{{BASE}}/ko/"` 양쪽 허용으로 바꾼다(`tests/182a/patches/176a_ananta_home_link_compat.patch`).
4. **양쪽 허용 근거(실측)** — 실제 계약 `scripts/build.py::EXTRA_APP_PENDING_CONTRACT` 의 "허브 홈 링크"는 `href="{{BASE}}/"` 이고 PR #295 의 `/ananta/` 페이지도 `href="{{BASE}}/"` 를 쓴다. 반면 현재 `source` 의 `/ananta/` 페이지는 `href="{{BASE}}/ko/"` 다 → 결합 트리에서 한쪽만 기대하면 반드시 FAIL 1(177-A §6-1·§7-6 기록).
5. **실제 DB·PR 소스는 건드리지 않았다** — Supabase 프로젝트 적용·롤백 실행 0건(구문 검증만), PR #318·#320·#321·#327·#295 의 파일과 브랜치는 읽기만 했다. 패치 적용·병합·배포는 운영자 승인 사항이다.

---

## 1. 소견의 출처와 실측 대상 (2026-12-27 23:00 KST · 읽기 전용)

| PR | 트랙 | head SHA | 이 작업이 읽은 파일(blob SHA) | 이 작업이 하는 일 |
|---|---|---|---|---|
| #318 | 174-A | `99edb771c3757651cd9ae6d01087bbeac2529f8f` | `docs/174a-supabase-backup-and-rollback.md` (`d1ce82f9de35c706e7c8e56e4216beab7f977d9c`) | 001~006 롤백 절(§5.1~§5.6)만 있고 **007 절은 없다** — 문서는 수정하지 않고 이 문서 §3·§4가 보완한다 |
| #320 | 176-A | `60f6f7652e989d967c68fc9968170a8403c2a0c4` | `scripts/validate_ananta_launch_ready.py` (`f9a01152c776688fb8b531f0962be9caea98d542`, 966줄) | 545~546줄 `{{BASE}}/ko/` 단일 기대 → §5 패치로 양쪽 허용 (원본 무수정) |
| #321 | 175-A | `008ca0fef9d29602be57851db0e2584e51c50833` | `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` (`cc68f74ace7491b3fd1fe34c5cc0845b14f25f58`, 229줄) | §2 DDL 객체 지도 · §3 역순 롤백 SQL의 유일한 기준 원문 |
| #327 | 177-A | `c8c530dd6bce7227bc9350c675ef4edac58d507d` | `docs/177a-master-merge-runbook-vfinal.md` §6-1 · §7-6 · §9 | 소견 기록 원문: "176-A 검증기는 `href=\"{{BASE}}/ko/\"` 기대, 실제 허브·`build.py` 계약은 `{{BASE}}/` → FAIL 1", "174-A 롤백 문서는 007 을 포함하지 않는다" |
| #295 | 158~159-B | `bc3350a1fac515f75cb9ae216273c1a3e95b0de0` | `site/extra/ananta/index.html` (`cf293a550b5540ba90ebc7a5b78f24a1d49420ab`) | 57·77줄 NEXA 홈 링크가 `href="{{BASE}}/"` — 병합되면 `ananta` 가 `EXTRA_APPS` 로 편입된다 |
| `source` | 기준 | `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` | `site/extra/ananta/index.html` (34줄 `href="{{BASE}}/ko/"`) · `scripts/build.py` (686~698줄 계약, 696줄 "허브 홈 링크") | 두 링크 형태가 모두 실제 저장소에 존재함을 확인 |

- 이 표의 SHA·blob·줄 수·해시는 `tests/182a/snapshot_pr_refs.json` 에 고정했고, `tests/182a/test_182a_rollback_and_ananta_patch.py` 가 fixture·패치·문서를 그 값과 대조한다.
- 위 PR 들은 모두 Draft 이고 이 작업 시점에 `source` 에 병합되지 않았다. 182-A 는 어느 PR 도 병합·수정·close 하지 않는다.

---

## 2. `007_alert_subscriptions.sql` DDL 객체 지도 (PR #321 원문 그대로)

원문: `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` — 175-A · PR #321 · **Draft, 실제 Supabase 프로젝트 미적용**.

### 2.1 만든 객체 (정확한 이름)

| 종류 | 이름 | 원문 위치 | 내용 |
|---|---|---|---|
| 테이블 | `public.alert_subscriptions` | 31~63줄 | 컬럼 9: `id`(uuid PK, `gen_random_uuid()`) · `auth_user_id`(uuid) · `browser_hash`(text) · `game_slug`(text not null) · `entity_ids`(text[] not null default `'{}'`) · `patch_alerts`(boolean not null default true) · `coupon_alerts`(boolean not null default true) · `created_at`(timestamptz not null default now()) · `updated_at`(timestamptz not null default now()) |
| 제약(테이블 내장) | `alert_subscriptions_pkey` | 32줄 | `primary key (id)` — 이름은 PostgreSQL 자동 명명 |
| 제약 | `alert_subscriptions_identity_one_of` | 43~44줄 | `auth_user_id` 와 `browser_hash` 중 정확히 하나(XOR) |
| 제약 | `alert_subscriptions_browser_hash_format` | 45~46줄 | `browser_hash` 는 null 또는 `^[a-f0-9]{64}$` |
| 제약 | `alert_subscriptions_game_slug_format` | 47~48줄 | `game_slug` 1~40자 · `^[a-z0-9-]+$` |
| 제약 | `alert_subscriptions_entity_ids_limit` | 49~50줄 | `cardinality(entity_ids) <= 100` |
| 제약 | `alert_subscriptions_entity_ids_format` | 51~55줄 | 빈 배열 또는 `^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}( …)*$` |
| 제약 | `alert_subscriptions_entity_ids_no_pii` | 57~62줄 | 이메일·URL/HTML·전화번호 형태 거부 |
| 코멘트 | 테이블 1 + 컬럼 6 (`auth_user_id` · `browser_hash` · `game_slug` · `entity_ids` · `patch_alerts` · `coupon_alerts`) | 65~71줄 | `comment on table/column` 7개 |
| 인덱스 | `alert_subscriptions_auth_game_uidx` | 74~76줄 | `unique (auth_user_id, game_slug) where auth_user_id is not null` |
| 인덱스 | `alert_subscriptions_browser_game_uidx` | 78~80줄 | `unique (browser_hash, game_slug) where browser_hash is not null` |
| 인덱스 | `alert_subscriptions_game_updated_idx` | 82~83줄 | `(game_slug, updated_at desc)` |
| 함수 | `public.alert_subscriptions_guard()` | 89~144줄 | `returns trigger` · `language plpgsql` · 인자 0개. 소문자 정규화 · `entity_ids` 중복 제거/상한/형식 재검증 · `updated_at` 갱신 |
| 트리거 | `alert_subscriptions_guard_trg` | 146~149줄 | `before insert or update on public.alert_subscriptions for each row execute function public.alert_subscriptions_guard()` |
| RLS | `alter table … enable row level security` + `force row level security` | 155~156줄 | 기본 거부 + 소유자 외 강제 |
| 정책 | `alert_subscriptions_deny_public` | 160~167줄 | `as restrictive for all to anon, authenticated using (false) with check (false)` |
| 권한 | 테이블 | 157~158줄 | `revoke all on table public.alert_subscriptions from public, anon, authenticated;` · `grant select, insert, update, delete … to service_role;` |
| 권한 | 함수 | 169줄 | `revoke all on function public.alert_subscriptions_guard() from public, anon, authenticated;` |

- **외래키 0 · 다른 스키마 참조 0** — 원문에 `references`/`foreign key` 가 없고 `auth_user_id` 도 `auth.users` FK 가 아니다(값 형식만 CHECK·트리거로 검증). 따라서 001~006·143a·`auth` 스키마 어느 객체와도 의존 관계가 없다.
- 007 의 객체를 참조하는 앱 코드는 PR #321 트리 안에서 `nextjs-app/src/app/api/alerts/preferences/route.ts` 1곳(`ALERT_TABLE = "alert_subscriptions"` 상수)뿐이다. 이 라우트는 테이블이 없거나 DB 오류면 `503 storage_error` 로 fail-closed 한다(원문 269~270·344~346줄 주석 계약 — 저장 못 하면 성공을 꾸미지 않음).
- 002 는 저장소 어디에도 없다(결번 · 174-A §1.1). 007 앞 번호는 `001 · 003 · 004 · 005 · 006` 이다.

### 2.2 롤백 순서 판단 근거

- 트리거는 테이블과 함수 **둘 다**에 의존한다 → 트리거를 먼저 내린 뒤 테이블·함수를 내린다.
- 정책·인덱스·제약·코멘트·RLS 플래그·테이블 권한은 모두 테이블에 붙어 있어 `drop table` 과 함께 사라진다. 그래도 역순과 의도를 드러내기 위해 정책·인덱스는 명시적으로 먼저 내린다.
- `drop table` 뒤에 `drop function` 을 둔다 — 함수를 먼저 내리면 트리거 의존(RESTRICT)으로 오류가 난다. 트리거가 사라진 뒤면 함수는 의존 객체가 없다.
- 다른 마이그레이션(001~006·143a)이나 `auth` 스키마는 `drop` 하지 않는다.

---

## 3. 007 역순 롤백 SQL (174-A 문서의 §5.0 에 해당하는 공식 보완 절)

> **사용법** — Supabase SQL Editor(DB 소유자 또는 `service_role`)에서 실행한다. 먼저 아래 블록을 `begin;` … `rollback;` 그대로 실행해 오류가 없는지 드라이런하고, 문제가 없으면 마지막 줄만 `commit;` 으로 바꿔 한 번 실행한다.
> **먼저 백업** — `drop table` 은 행 전체를 지운다. `docs/174a-supabase-backup-and-rollback.md` §2.2(대시보드 백업 + `pg_dump --schema=public`)를 먼저 수행한다.
> **앱 먼저** — 175-A 앱(`/api/alerts/preferences`)이 배포돼 있으면 먼저 되돌리거나, 테이블이 없는 동안 `503 storage_error`(fail-closed) 응답을 정상 상태로 받아들인다.
> **실행 이력 없음** — 007 은 아직 실제 Supabase 프로젝트에 적용된 적이 없다(175-A 문서 명시). 이 블록은 저장소 원문 구조와 `pglast` 구문 검증만 거친 계획이며 실제 Postgres 실행은 미검증이다(§7).

<!-- 182a:007-rollback-sql:start -->
```sql
begin;
-- 1) 트리거 — 테이블·함수 의존을 먼저 끊는다 (drop table 이 트리거를 함께 지우지만 명시)
drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions;
-- 2) RLS 정책
drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions;
-- 3) 인덱스 3개 (drop table 이 함께 지우지만 명시 — 역순: auth_game → browser_game → game_updated)
drop index if exists public.alert_subscriptions_auth_game_uidx;
drop index if exists public.alert_subscriptions_browser_game_uidx;
drop index if exists public.alert_subscriptions_game_updated_idx;
-- 4) 테이블 — 컬럼 9 · 제약 7(PK 1 + CHECK 6) · 코멘트 7 · FORCE RLS · 정책 · 권한(revoke/grant)이 함께 사라진다
drop table if exists public.alert_subscriptions;
-- 5) 트리거 함수 — 트리거를 내린 뒤라 안전 (함수를 먼저 내리면 트리거 의존으로 오류)
drop function if exists public.alert_subscriptions_guard();
rollback;  -- 검토 후 commit;
```
<!-- 182a:007-rollback-sql:end -->

### 3.1 문장별 의미

| # | 문장 | 지우는 객체 | 없을 때 |
|---|---|---|---|
| 1 | `drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions` | 트리거 1 (BEFORE INSERT/UPDATE) | NOTICE 후 넘어감 |
| 2 | `drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions` | RESTRICTIVE deny 정책 1 | NOTICE 후 넘어감 |
| 3 | `drop index if exists public.alert_subscriptions_auth_game_uidx` / `…_browser_game_uidx` / `…_game_updated_idx` | 부분 UNIQUE 2 + 일반 인덱스 1 | NOTICE 후 넘어감 |
| 4 | `drop table if exists public.alert_subscriptions` | 테이블(컬럼 9) + PK·CHECK 6 + 코멘트 7 + RLS enable/force + 권한(revoke/grant) + 남은 정책·인덱스·트리거 | NOTICE 후 넘어감 |
| 5 | `drop function if exists public.alert_subscriptions_guard()` | 트리거 함수 1(인자 0개 — `drop function` 에 인자 목록 `()` 를 쓴다) | NOTICE 후 넘어감 |

### 3.2 멱등성 · 안전 확인

- **모든 문장이 `IF EXISTS`** 다. PostgreSQL 15 의 `DROP TRIGGER/POLICY IF EXISTS … ON 테이블` 은 소유 테이블이 이미 없어도 오류 없이 "does not exist, skipping" NOTICE 로 넘어간다(`src/backend/commands/dropcmds.c` 의 `owningrel_does_not_exist_skipping` — `IF EXISTS` 를 넘기면 `relation_openrv_extended(..., missing_ok=true)` 가 NULL 을 돌려주고 InvalidOid 로 스킵). `DROP INDEX/TABLE/FUNCTION IF EXISTS` 도 같은 방식이다. → **이미 한 번 롤백한 뒤 다시 실행해도 오류가 나지 않는다.**
- **의존 역순** — 트리거(1) → 정책(2) → 인덱스(3) → 테이블(4) → 함수(5). 함수(5)가 마지막인 이유는 트리거(1)가 함수에 의존하기 때문이다. `drop table`(4)은 1~3 이 이미 지운 트리거·정책·인덱스가 없어도 안전하다.
- **한 트랜잭션** — `begin;` … `rollback;`/`commit;` 로 묶었으므로 중간에 어느 문장이 실패하면 전체가 되돌아가 반쪽 상태가 남지 않는다. 드라이런은 마지막 줄을 `rollback;` 으로 둔 그대로 실행한다.
- **데이터 손실 범위는 `public.alert_subscriptions` 뿐** — 007 에는 외래키·타 스키마 참조가 없고, 175-A 앱 라우트는 테이블 부재 시 `503 storage_error`(fail-closed)로 응답한다. 001~006·143a 객체와 `auth.users` 는 무영향이다.
- **짧은 동치형** — 이름을 일일이 명시하지 않아도 되면 `drop table if exists public.alert_subscriptions cascade;` → `drop function if exists public.alert_subscriptions_guard();` 두 줄로도 같은 결과다(`cascade` 가 트리거·의존 객체를 함께 지운다). 기본 절차는 위의 역순 명시형을 쓴다.
- **재적용** — 007 원문 자체가 멱등 DDL(`create table if not exists` · `create index if not exists` · `drop policy/trigger if exists` · `create or replace function`)이므로, 위 롤백 뒤 007 파일을 그대로 다시 실행하면 원래 상태로 돌아온다. 재적용 후에는 007 파일 끝의 `[검증 SQL]` ①~⑨를 실행해 확인한다.

### 3.3 롤백 후 검증 체크리스트 (읽기 전용)

| # | 확인 항목 | SQL | 기대값 |
|---|---|---|---|
| 1 | 테이블 사라짐 | `select to_regclass('public.alert_subscriptions') as tbl;` | `tbl` = NULL |
| 2 | 인덱스 3개 사라짐 | `select count(*) from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relname in ('alert_subscriptions_auth_game_uidx','alert_subscriptions_browser_game_uidx','alert_subscriptions_game_updated_idx');` | 0 |
| 3 | 정책 사라짐 | `select count(*) from pg_policies where schemaname = 'public' and tablename = 'alert_subscriptions';` | 0 |
| 4 | 트리거 사라짐 | `select count(*) from pg_trigger where tgname = 'alert_subscriptions_guard_trg';` | 0 |
| 5 | 함수 사라짐 | `select count(*) from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname = 'alert_subscriptions_guard';` | 0 |
| 6 | 제약·코멘트·권한 | 테이블이 없으면 제약·코멘트·권한은 함께 사라진다. `select count(*) from pg_constraint where conrelid = 'public.alert_subscriptions'::regclass;` 는 테이블 부재 시 오류가 나므로 쓰지 않는다(1번 NULL 확인으로 갈음). | — |
| 7 | 001~006 무영향 | `docs/174a-supabase-backup-and-rollback.md` §3.2 검증 SQL ①~⑦ 재실행 · `select to_regclass('public.search_events') is not null as t1, to_regclass('public.page_views') is not null as t2;` | 001~006 객체는 롤백 전과 동일하게 남아 있음 |
| 8 | 앱 동작 | 테이블이 없고 175-A 라우트가 떠 있으면 `GET/PUT /api/alerts/preferences` → `503` · `storage_error` (fail-closed · PII 노출 없음). 앱을 되돌렸으면 `404`/미노출. | 의도한 상태와 일치 |
| 9 | 재적용 가능 | 007 파일 끝 `[검증 SQL]` ① RLS enable/force · ② 정책 · ③ anon/authenticated 4권한 false · ④ service_role 4권한 true · ⑤ PII 컬럼 0행 · ⑥ XOR · ⑦ 거부 · ⑧ 중복 제거 · ⑨ anon 차단 | ①~⑨ 주석의 기대값과 동일 |
| 10 | 기록 | 무엇을·언제·왜 되돌렸는지 이슈 #32 에 남긴다. PR #321 은 close 하지 않고 상태만 기록한다(174-A §5.7 과 같은 원칙). | — |

---

## 4. 전체 마이그레이션 롤백 순서 (007 → 006 → 005 → 004 → 003 → 143a → 001)

적용 순서는 177-A §9 그대로 **001 → 143a → 003 → 004 → 005 → 006 → 007**(002 결번)이다. 롤백은 그 정확한 역순이다.

| 단계 | 파일 | PR·트랙 | 롤백 SQL 위치 | 핵심 메모 |
|---:|---|---|---|---|
| 1 | `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` | PR #321 · 175-A | **이 문서 §3** | `alert_subscriptions_guard_trg` → 정책 → 인덱스 3 → `alert_subscriptions` → `alert_subscriptions_guard()`. 다른 마이그레이션과 독립 |
| 2 | `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` | PR #316 · 173-A | 174-A §5.1 | `device_class`·`game_slug` 컬럼·CHECK·인덱스 1. 173-A 앱 코드를 먼저 되돌린다(174-A §4-4) |
| 3 | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | 151-A | 174-A §5.2 | `gamer_identity_cards` 정책·트리거·함수·테이블 |
| 4 | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | 152-A | 174-A §5.3 | cron job `nexa_lfg_expire_cleanup` → publication `supabase_realtime` 에서 `lfg_posts` → `realtime.messages` 정책 → public 트리거·함수·뷰·테이블. 003 보다 먼저 |
| 5 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | 144-A | 174-A §5.4 | 테이블 4 · 함수 10 · 트리거 5 · 인덱스 7 · 정책 4 · 시퀀스 2. 004 가 참조하므로 004 뒤 |
| 6 | `supabase/migrations/143a_ugc_tips.sql` | 143-A | 174-A §5.6 | 켰을 때만. 001~007 과 독립 |
| 7 | `nextjs-app/supabase/migrations/001_init_production.sql` | 149-A | 174-A §5.5 | `page_events` 뷰 → `page_views`·`search_events`·`search_events_guard_pii()` — 가장 마지막 |

- 174-A 문서(`docs/174a-supabase-backup-and-rollback.md`)는 **수정하지 않았다**. 그 문서의 제목·§3.1·§5 모두 001~006 까지만 다루고 007 은 PR #321 이후 추가된 파일이라 절이 없다(177-A §9 기록). 이 문서 §3 이 그 007 절의 공식 보완본이고, §4 표의 "174-A §5.x" 는 그대로 유효하다.
- 174-A §4 롤백 원칙(먼저 백업 · 트랜잭션 드라이런 · 역순 의존성 · DB 보다 앱 먼저 · 읽기 전용 리포트 제외 · 보존이 필요하면 rename)이 007 에도 그대로 적용된다.

---

## 5. ANANTA 검증기 기준선 패치 — `tests/182a/patches/176a_ananta_home_link_compat.patch`

### 5.1 대상과 원인 (실측)

- **대상**: PR #320(176-A) `scripts/validate_ananta_launch_ready.py` · blob `f9a01152c776688fb8b531f0962be9caea98d542` · head `60f6f7652e989d967c68fc9968170a8403c2a0c4` · 966줄.
- 문제는 `check_ananta_hub()` 안 `ananta_hub.html_basics` 검사(PR #320 원문 545~546줄):

```python
        if not re.search(r'href="\{\{BASE\}\}/ko/"', html):
            probs.append("NEXA 홈 링크({{BASE}}/ko/) 없음")
```

- 실측 대조:
  - `source` 의 `site/extra/ananta/index.html` 34줄: `href="{{BASE}}/ko/"` → 현재 통과.
  - PR #295(`158~159-B`)의 `site/extra/ananta/index.html` 57·77줄: `href="{{BASE}}/"` → 이 페이지가 병합·`EXTRA_APPS` 편입되면 위 검사가 **FAIL 1** ("NEXA 홈 링크({{BASE}}/ko/) 없음").
  - `scripts/build.py` 696줄 — 계약 단일 기준 `EXTRA_APP_PENDING_CONTRACT` 의 "허브 홈 링크" 패턴은 `r'href="\{\{BASE\}\}/"'` 즉 **`href="{{BASE}}/"`** 이다.
- 177-A §6-1·§7-6 이 "176-A 검증기는 `href=\"{{BASE}}/ko/\"` 기대, 실제 허브·`build.py` 계약은 `{{BASE}}/` → 결합 트리 FAIL 1, 176-A 검증기 기준선 갱신 대상"으로 기록한 그 1건이다.

### 5.2 패치 내용 (1 헝크 · 2줄 → 2줄)

```diff
@@ -542,8 +542,8 @@ def check_ananta_hub(root: Path, build_mod, config: dict) -> list[dict]:
         probs.extend(_placeholder_problems(html))
         if "{{NAV}}" not in html:
             probs.append("{{NAV}} (공통 내비) 없음")
-        if not re.search(r'href="\{\{BASE\}\}/ko/"', html):
-            probs.append("NEXA 홈 링크({{BASE}}/ko/) 없음")
+        if not re.search(r'href="\{\{BASE\}\}/(?:ko/)?"', html):
+            probs.append("NEXA 홈 링크({{BASE}}/ 또는 {{BASE}}/ko/) 없음")
         if "anantagame.com" not in html:
             probs.append("ANANTA 공식 사이트 출처 링크 없음")
         # 이미 있는 것: 허브 바로가기 3개 카드
```

- 정규식 `href="\{\{BASE\}\}/(?:ko/)?"` 는 **닫는 큰따옴표까지** 요구한다 → `href="{{BASE}}/"` 와 `href="{{BASE}}/ko/"` 둘만 허용하고, `href="{{BASE}}/assets/…"` · `href="{{BASE}}/lol/"` 같은 다른 경로는 홈 링크로 인정하지 않는다(음성 대조 실측).
- 바꾸는 줄은 이 두 줄뿐이다(1 헝크 · −2/+2 · 다른 함수·상수 무변경). 실패 메시지도 두 형태를 함께 안내하도록 바꿨다(#176a 테스트는 메시지 문구를 고정하지 않는다 — `tests/176a` 원문 확인).
- **양쪽 허용 근거**: `build.py` 계약("허브 홈 링크" = `href="{{BASE}}/"`)과 PR #295 이후의 실제 `/ananta/` 페이지가 `{{BASE}}/` 를 쓰고, 현재 `source` 페이지·언어별 홈(`/ko/`) 링크는 `{{BASE}}/ko/` 를 쓴다. 둘 다 같은 "NEXA 홈(루트) 링크"이므로 검증기가 한쪽만 기대하면 안 된다.

### 5.3 적용 시점 · 대상 · 방법

- **시점**: PR #320 병합 전(브랜치 `feat/176a-ananta-launch-and-gacha-math` 위에서) 또는 병합 직후 결합 트리에서 `validate_ananta_launch_ready.py` 가 FAIL 1 을 낼 때. PR #295 병합 여부와 무관하게 두 형태를 모두 허용하므로 미리 적용해도 안전하다.
- **대상**: `scripts/validate_ananta_launch_ready.py` — **PR #320 판본(blob `f9a01152…`)에만 적용된다.** 현재 `source` 에는 이 파일이 없어서 `source` 에서는 `git apply --check` 가 "No such file" 로 실패하는 것이 정상이다. 176-A 가 이 파일을 고쳐 blob 이 바뀌면 재베이스가 필요하다(`git apply --check` 먼저).
- **방법**(승인 후, PR #320 판본이 있는 트리 루트에서):

```bash
git apply --check tests/182a/patches/176a_ananta_home_link_compat.patch
git apply tests/182a/patches/176a_ananta_home_link_compat.patch
git add scripts/validate_ananta_launch_ready.py && git commit -m "fix(176a): ananta_hub.html_basics NEXA 홈 링크 {{BASE}}/ 허용 (182-A 패치)"
```

- **원본 무수정** — 182-A 는 `scripts/**` 와 PR #320 브랜치를 직접 고치지 않았다(177-A §7-3 의 `tests/149a` 1줄 패치와 같은 "패치 파일만 제출" 방식).

### 5.4 검증 (실측 · `tests/182a/test_182a_rollback_and_ananta_patch.py` 가 재현)

| 검증 | 방법 | 결과 |
|---|---|---|
| fixture 이 PR #320 원문과 동일 | `git show <PR #320>:scripts/validate_ananta_launch_ready.py \| sha256sum` = fixture sha256 `cdd05362…` (966줄 · blob `f9a01152…`) | 일치 |
| 패치 형식 | unified diff · `diff --git a/scripts/validate_ananta_launch_ready.py b/scripts/validate_ananta_launch_ready.py` · 헝크 1 · `@@ -542,8 +542,8 @@` · −2/+2 · 컨텍스트 6줄 | 통과 |
| 적용 가능 | 임시 git 저장소에 PR #320 판본을 두고 `git apply --check` → `git apply` → `python compile()` | `--check` OK · 적용 후 컴파일 OK |
| 동작(핵심) | 패치 전/후 모듈의 `check_ananta_hub()` 를 같은 픽스처 HTML 로 실행 | 아래 표 |
| 원본 파일 무변경 | `source` 의 `scripts/**`·`site/**`·`data/**` diff 0 | 통과 |

HTML 링크 형태별 `ananta_hub.html_basics` 판정(다른 표지 — title·description·canonical·og:title/og:image/og:image:alt·hreflang·JSON-LD dateModified·AdSense·`{{NAV}}`·`anantagame.com`·카드 3개·`id="tab-…"` — 는 모두 채운 같은 픽스처):

| 홈 링크 | 패치 전(PR #320 원문) | 패치 후(182-A) |
|---|---|---|
| `href="{{BASE}}/"` | **FAIL** — `NEXA 홈 링크({{BASE}}/ko/) 없음` | **PASS** |
| `href="{{BASE}}/ko/"` | PASS | **PASS** |
| `href="{{BASE}}/lol/"` | FAIL | FAIL — `NEXA 홈 링크({{BASE}}/ 또는 {{BASE}}/ko/) 없음` |
| `href="{{BASE}}/assets/x"` | FAIL | FAIL — 같은 메시지 |

---

## 6. 검증 결과 (이 작업 `feat/182a-007-rollback-and-ananta-patch`)

| 검증 | 명령 | 결과 |
|---|---|---|
| 182-A 회귀 테스트 | `pytest tests/182a/ -q` | **21 passed** (아래 3파일 — pglast·git apply·동적 PASS 실측) |
| 007 DDL ↔ 롤백 대상 대조 | §2 객체(테이블 1·제약 7·코멘트 7·인덱스 3·함수 1·트리거 1·정책 1·권한 3문) 이 문서 §3 롤백 SQL 과 1:1 | 누락 0 |
| pglast 구문 검증 | 문서 마커 `182a:007-rollback-sql` 블록의 문장 9개(`begin`·`rollback` 포함) `pglast.parse_sql` | 오류 0 |
| 사이트 빌드 | `python3 scripts/build.py --clean` | exit 0 |
| 빌드 검사 | `python3 scripts/check_build.py` | 오류 0 · 경고 0 (검증 후 `dist/**` HEAD 복원) |
| JS 테스트 | `python3 tests/run_js_tests.py` | 통과 |

---

## 7. 이번 작업에서 하지 않은 것 (미검증 · 한계)

- **실제 Supabase/Postgres 실행 0건.** 007 DDL 적용·백업·롤백 드라이런·재적용 왕복은 실제 DB 에서 돌려 보지 않았다(175-A·174-A 와 같은 한계). 이 문서의 롤백 SQL 은 `pglast` 구문 파싱과 PostgreSQL 15 소스의 `IF EXISTS` 동작 근거까지만 확인했다.
- **PR #318·#320·#321·#327·#295 및 그 브랜치는 읽기만 했다** — `docs/174a-supabase-backup-and-rollback.md` 에 007 절을 직접 넣지 않았고(그 문서는 174-A 소유), 176-A 원본 스크립트도 패치 파일로만 제출했다.
- **패치의 실제 적용·커밋·병합 0건.** 운영 배포 0건. PR close 0건. Draft PR 로만 제출한다.
- **006·175-A 앱 코드의 결합 실측과 182-C·183-C 로컬 실행은 이 작업 범위 밖**이다(177-A §7-6 · 지시서 Phase C).
- 176-A 가 나중에 `scripts/validate_ananta_launch_ready.py` 를 수정하면 패치 재베이스가 필요하다 — `git apply --check` 로 먼저 확인한다.
