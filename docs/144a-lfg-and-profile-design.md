# 144-A — 목적 기반 파티 모집(Duo/LFG) · 크로스 플랫폼 게이머 프로필 스키마 · API · 안전장치

> 144-A · 2026-12-26 (KST) · Pickle (Issue #32)
> 저장소 `GoldMir-95/goldmir-95.github.io` · 기준 `source` **`7fa6f398cd7eceee0bdc5ee1da67885fb737236d`**
> 작업 브랜치 `feat/144a-lfg-and-profile-schema` · **Draft PR만 생성 · 병합·운영 배포 없음** · `dist/**` 미커밋 · 기존 파일 수정 **0**
> 상태: **제안 초안 · 운영 미노출 · 실제 DB(Postgres)·Next.js 실행 미검증.** KPI 게이트(`docs/130a-kpi-gate-and-lfg-profile-schema.md`)는 실측 미수집 **`PENDING`** 이라 진입 UI 를 열지 않는다.

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| DB 스키마 초안 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` — `public.lfg_posts` · `public.gamer_profiles` · `public.lfg_reports` · `public.user_blocks` + 공용 PII 헬퍼 + 트리거 5종 + 함수 4종 |
| LFG 모집글 | `purpose_tag`(랭크 듀오/증바람 파티/보스 협동/초반 퀘스트/레이드 협동/기타) · `mic_required` · `slots_total` 2~10 · `slots_filled <= slots_total` · `contact_handle`(익명 핸들만) · `expires_at`(기본 2시간 · 최대 24시간) · `status` 5종 · `report_count` |
| 크로스 플랫폼 프로필 | `gamer_profiles` — `handle` · `display_name`(닉네임) · `pinned_game`(고정 게임 1) · `favorite_games`(≤10) · `daily_routine`(≤6) · `platform_tags`(≤10) · `visibility` · `deletion_requested_at`. **실명·전화·이메일·계좌·주소·비밀번호·토큰 컬럼 없음** |
| 신고·차단 | `lfg_reports` UNIQUE(`post_id`, `reporter_handle`) · 자기 신고 거부 · 서로 다른 신고자 **3명 이상 → `removed` 자동 숨김** · `user_blocks` UNIQUE(`blocker_handle`, `blocked_handle`) · 노출 조회는 **차단 양방향 제외** |
| RLS·권한 | 4개 테이블 모두 `enable row level security` · `anon`/`authenticated` 는 테이블·시퀀스·함수 권한 전부 회수 + **RESTRICTIVE deny(`using (false) with check (false)`)** · **`service_role` 전용** SELECT/INSERT/UPDATE/DELETE·RPC · `security definer` 없음 |
| 만료 자동 청소 | `cleanup_lfg_posts(p_retention default interval '7 days', p_now default now())` — `expires_at <= now` 인 `open`/`full` → `expired`, 보관 기간(기본 7일) 지난 `expired`/`closed`/`removed` 행 삭제 |
| 동시 정원 초과 방지 | `lfg_join_slot(p_post_id, p_expected_filled, p_viewer_handle)` — `slots_filled = p_expected_filled` 일 때만 1 증가(**compare-and-set**, 0행 = 409) + `slots_filled <= slots_total` CHECK 이중 방어 |
| 안전장치 스크립트 | `scripts/lfg_safety_and_cleanup.py` — 만료 제외·청소, 신고 3명 자동 숨김, 중복·자기 신고, PII/XSS 필터, 차단 양방향, 동시 정원, 악성 유저 쿨다운(자동 숨김 2건/24h → 24h 작성 제한 · 거부 신고 3건/24h → 24h 신고 제한), `--audit-sql` 정적 감사 |
| Next.js API 초안 | `GET/POST/PATCH /api/lfg` · `POST /api/lfg/[id]/report` · `GET/POST /api/profile/sync` + 공용 검증기 `nextjs-app/src/lib/lfg/safety.ts` · 서버 클라이언트 `nextjs-app/src/lib/supabase/service.ts` |
| 검증 | `pytest tests/144a/` **85 passed** · `lfg_safety_and_cleanup.py --self-test` 통과 · `--audit-sql` high 0 · `pglast` 로 마이그레이션 91문 파싱 성공 · TS 5파일 `tsc --noEmit`(strict · 모듈 스텁) 오류 0 · `build.py --clean` rc 0 · `check_build.py` 오류 0 · 경고 0 · `run_js_tests.py` 통과 |
| 미검증 | 실제 Postgres 실행(서버 없음) · 실제 Next.js 프로젝트 편입·빌드·런타임(`tsc` 스텁 검사만 통과) · Supabase 프로젝트·Auth 연결 · `x-nexa-handle` 헤더는 **초안 한정** 신원 전달 · KPI 게이트 `PENDING` |

---

## 2. DB 스키마 — `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql`

제안 초안이며 **실제 프로젝트에 적용된 적이 없다.** 기존 `supabase/schema.sql`(116-A `search_events` · 122-A `page_events`)의 최소 컬럼·기본 거부 RLS·`service_role` 전용·PII CHECK/트리거 패턴을 그대로 따른다.

### 2.1 `public.lfg_posts` — 목적 기반 파티 모집(Duo/LFG)

| 컬럼 | 타입 | 규칙 |
|---|---|---|
| `id` | uuid PK | `gen_random_uuid()` — 공개용 익명 글 ID |
| `game_slug` | text | 게임 10종 slug: `lol`·`pokemon`·`tft`·`silver-palace`·`arc-raiders`·`wuwa`·`genshin`·`starrail`·`maplestory`·`sts2` (`data/apps.json#apps`) |
| `server_region` | text | `^[a-z0-9]+(-[a-z0-9]+)*$` · 2~32자 (예: `kr`, `na-east`) |
| `purpose_tag` | text | `rank-duo`(랭크 듀오) · `mayhem-party`(증바람 파티) · `boss-coop`(보스 협동) · `early-quest`(초반 퀘스트) · `raid-coop`(레이드 협동) · `other`(기타) |
| `mic_required` | boolean | 기본 `false` |
| `slots_total` | smallint | **2~10** (작성자 포함) |
| `slots_filled` | smallint | 기본 1 · **`0 <= slots_filled <= slots_total`** · `status='open'` 이면 `< slots_total`, `status='full'` 이면 `= slots_total` |
| `contact_handle` | text | **익명 핸들만** `^[a-z0-9_]{3,24}$` — 실명·전화·이메일·링크 금지(정규식 + 트리거 + `nexa_contains_pii`) |
| `expires_at` | timestamptz | NOT NULL · 기본 `now() + interval '2 hours'` · **`created_at < expires_at <= created_at + interval '24 hours'`** (허용 입력 30~1440분 — 30분 하한은 API·스크립트 검증 계층, DB 는 상한·정방향만 강제해 insert 시각 오차로 인한 경계 실패를 피한다) |
| `status` | text | `open` / `full` / `closed` / `expired` / `removed` · 기본 `open` |
| `report_count` | integer | 기본 0 · 0~1000 · 서로 다른 신고자 수(INSERT 시 트리거가 0 강제 — 위조 불가) |
| `created_at` | timestamptz | 기본 `now()` |

- **최소 컬럼 화이트리스트** — 실명·전화·이메일·계좌·주소·IP·User-Agent·비밀번호 컬럼은 두지 않는다(테스트가 정확한 컬럼 목록을 고정).
- 인덱스: `(game_slug, server_region, expires_at)` partial `where status in ('open','full') and report_count < 3` · `(expires_at)` partial open/full · `(contact_handle, created_at desc)`.
- 트리거 `lfg_posts_guard` (BEFORE INSERT/UPDATE): 핸들 소문자·정규식·PII 검사, `created_at`/`expires_at` 기본값, `expires_at > created_at`, 24시간 상한, 상태 기본값, **INSERT 시 `report_count := 0`**.
- 신고 외에 `status` 를 바꾸는 경로: `lfg_join_slot`(full 전환), `cleanup_lfg_posts`(expired 전환), `lfg_report_post`/`lfg_reports_apply`(removed 전환).

### 2.2 `public.gamer_profiles` — 최소 크로스 플랫폼 게이머 프로필

| 컬럼 | 타입 | 규칙 |
|---|---|---|
| `handle` | text PK | `^[a-z0-9_]{3,24}$` — 익명 핸들(LFG `contact_handle` 과 같은 형식) |
| `display_name` | text | 닉네임 1~32자 · PII·XSS 패턴 거부(트리거) |
| `pinned_game` | text null | 고정 게임 1개 — 게임 slug 또는 null |
| `favorite_games` | text[] | 즐겨찾기 게임 slug · ≤10 · 게임 10종 부분집합 · 중복 제거(트리거) |
| `daily_routine` | text[] | 일일 루틴 순서(게임 slug) · ≤6 · 중복 제거(트리거) — `prototypes/community-gate/lfg.js` 의 "루틴 순서 최대 6개"와 같은 상한 |
| `platform_tags` | text[] | 플랫폼 태그 · ≤10 · `steam`·`epic`·`riot`·`xbox`·`playstation`·`nintendo`·`battlenet`·`kakao`·`naver`·`discord`·`google`·`apple` (130-A 프로필 스키마 `linked_accounts[].platform` 과 같은 enum) — **계정 연동·자격증명 아님** |
| `visibility` | text | `private` / `friends` / `public` · 기본 `private` |
| `deletion_requested_at` | timestamptz null | 값이 있으면 `visibility = 'private'` **강제**(CHECK + 트리거) |
| `created_at` / `updated_at` | timestamptz | 트리거가 `updated_at := now()` |

- **PII 컬럼 금지**: `real_name`·`full_name`·`phone`·`email`·`address`·`account`·`resident_number`·`password`·`token` 등 컬럼이 **아예 없다.** 자유 텍스트는 `display_name` 하나뿐이고 `nexa_contains_pii` 로 거부한다.
- 트리거 `gamer_profiles_guard`: 핸들·닉네임 PII/XSS, 길이 1~32, 배열 중복 제거(순서 유지), 삭제 요청 시 비공개 강제, `updated_at` 갱신.
- 130-A JSON Schema(`data/schemas/cross-platform-profile.schema.json`, `wired_into_build: false`)의 최소 하위 집합을 DB 컬럼으로 옮긴 것 — 130-A 스키마 파일 자체는 수정하지 않는다(병렬 작업 파일 충돌 금지).

### 2.3 `public.lfg_reports` · `public.user_blocks`

| 테이블 | 컬럼 | 안전 규칙 |
|---|---|---|
| `lfg_reports` | `id` bigserial PK · `post_id` uuid FK→`lfg_posts(id)` ON DELETE CASCADE · `reporter_handle` · `reason`(`spam`/`abuse`/`pii`/`scam`/`off_topic`/`other`) · `created_at` | **`UNIQUE (post_id, reporter_handle)`** = 같은 신고자 1글 1신고 · BEFORE 트리거: 핸들 정규화·PII, **자기 신고 거부**(`self-report blocked`) · AFTER 트리거 `lfg_reports_apply`: `count(distinct reporter_handle)` 재계산 → **3명 이상이면 `lfg_posts.status = 'removed'`** |
| `user_blocks` | `id` bigserial PK · `blocker_handle` · `blocked_handle` · `created_at` | **`UNIQUE (blocker_handle, blocked_handle)`** · `blocker_handle <> blocked_handle` · 단방향 저장(차단 목록은 비공개 — 글에 저장하지 않음) · 트리거: 핸들 정규화·PII·자기 차단 거부 |

### 2.4 RLS · 권한 — 기본 거부(default deny)

| 테이블 | `anon` / `authenticated` | `service_role` |
|---|---|---|
| `lfg_posts` | `revoke all` + RESTRICTIVE deny `using (false) with check (false)` → SELECT/INSERT/UPDATE/DELETE **전부 불가** | SELECT·INSERT·UPDATE·DELETE (`grant`) |
| `gamer_profiles` | 동일 | 동일 |
| `lfg_reports` | 동일 | 동일 |
| `user_blocks` | 동일 | 동일 |

- 시퀀스(`lfg_reports_id_seq`, `user_blocks_id_seq`)도 `anon`/`authenticated` 권한 회수 후 `service_role` 에 `usage, select` 만 부여.
- `PUBLIC`/`anon`/`authenticated` 대상 `grant`·permissive 정책·`using (true)`·`security definer`·`bypassrls`·스키마 전체 grant·최상위 DML **0건** (`scripts/lfg_safety_and_cleanup.py --audit-sql` + 테스트가 고정).
- 함수 4종(`lfg_list_visible`, `lfg_join_slot`, `lfg_report_post`, `cleanup_lfg_posts`)은 `revoke all ... from public, anon, authenticated` 후 `service_role` 에만 `execute` 부여.
- 즉 클라이언트는 Supabase 를 직접 호출하지 못하고, **Next.js 서버 라우트가 서버 환경변수 `SUPABASE_SERVICE_ROLE_KEY` 로만** 쓴다.

### 2.5 함수 계약

| 함수 | 입력 | 하는 일 | 반환 |
|---|---|---|---|
| `nexa_contains_pii(p_text text)` | 텍스트 | 이메일·전화(국내/국제)·주민번호·카드·계좌(10자리 이상)·URL/외부 연락 링크·HTML 태그·`javascript:`·`data:text/html` 검출 (immutable, `search_events` PII 패턴과 같은 범주 + XSS) | boolean |
| `lfg_list_visible(p_viewer_handle, p_game_slug null, p_now now())` | 조회자 핸들 | `status in ('open','full')` **and** `expires_at > p_now` **and** `report_count < 3` **and** 게임 필터 **and** `user_blocks` **양방향 제외**(내가 차단한 글 + 나를 차단한 글) · 최신순 | `setof lfg_posts` |
| `lfg_join_slot(p_post_id, p_expected_filled, p_viewer_handle, p_now now())` | 글·기대 인원·참여자 | `status='open'` · `expires_at > p_now` · `report_count < 3` · `slots_filled = p_expected_filled` · `slots_filled < slots_total` · 자기 글 아님 · 차단 양방향 아님 일 때만 `slots_filled + 1`, 다 차면 `status='full'` (단일 UPDATE = **원자적 compare-and-set**) | `setof lfg_posts` · **0행 = 409 Conflict** |
| `lfg_report_post(p_post_id, p_reporter_handle, p_reason, p_now now())` | 글·신고자·사유 | 핸들·사유 검증 → `for update` 로 글 잠금 → 자기 신고 `self_report` → 종료 글 `post_closed` → 중복 `duplicate_report` → INSERT → 서로 다른 신고자 재계산 → 3명 이상 `removed` | jsonb `{ok, code, duplicate, report_count, status, auto_removed}` |
| `cleanup_lfg_posts(p_retention default interval '7 days', p_now default now())` | 보관 기간(0~30일 검증) | ① `open`/`full` + `expires_at <= p_now` → `status='expired'` ② `expired`/`closed`/`removed` + `expires_at <= p_now - p_retention` → DELETE | table(`expired_count`, `purged_count`) |

- **만료 경계**: `expires_at <= now`(정각 포함)이면 유효 상태는 `expired`. 노출 필터는 `expires_at > now` 만 통과시킨다.
- **청소 호출 예** (외부 스케줄러 — Supabase Scheduled Function 등, 5~10분 간격):
  `select * from public.cleanup_lfg_posts();` · `select * from public.cleanup_lfg_posts(interval '3 days');`
  `pg_cron` 은 이 마이그레이션에서 활성화하지 않는다(프로젝트 설정·승인 필요).
- `lfg_reports` CASCADE: 글 행이 보관 기간 경과로 삭제되면 해당 신고 행도 함께 정리된다.

---

## 3. 안전장치 로직 — `scripts/lfg_safety_and_cleanup.py`

DB 없이도 검증·계산할 수 있는 **순수 Python 레퍼런스 구현**(상수·정규식·경계값은 `nextjs-app/src/lib/lfg/safety.ts`·SQL 방어층과 동일). CLI:

```
python3 scripts/lfg_safety_and_cleanup.py --self-test [--json]
python3 scripts/lfg_safety_and_cleanup.py --state state.json --now 2026-12-26T12:00:00+09:00 --viewer viewer_1 --json
python3 scripts/lfg_safety_and_cleanup.py --audit-sql [nextjs-app/supabase/migrations/003_lfg_and_profiles.sql] --json
```

| 영역 | 규칙 |
|---|---|
| 만료 자동 제외 | `effective_status(post, now)`: `open`/`full` 이고 `expires_at <= now` → `expired` · `visible_posts()` 는 `open`/`full` 만 반환 |
| 만료 자동 청소 | `cleanup_expired(posts, now, retention_days=7)` — 만료 `open`/`full` → `expired`, `expired`/`closed`/`removed` 이고 `expires_at <= now - 7일` → 삭제 (경계 포함 `<=`) |
| 신고 자동 숨김 | 서로 다른 신고자 `REPORT_REMOVE_THRESHOLD = 3` 명 이상 → `status = 'removed'` · `report_count` = distinct 신고자 수 |
| 무결 신고 | 같은 신고자 재신고 → `duplicate: true`, 카운트 증가 없음 · 자기 글 신고 → `self_report` · 종료/만료 글 신고 → `post_closed` |
| 악성 유저 쿨다운 | ① 작성: 최근 24시간 내 자동 숨김(`auto_removed`) **2건**(`AUTHOR_REMOVED_LIMIT`) 이상 → 마지막 숨김 + 24시간 작성 제한(`can_post` = `cooldown` → API 429) ② 신고: 최근 24시간 내 거부된 신고 **3건**(`REPORTER_REJECTED_LIMIT`) 이상 → 24시간 신고 제한(`reporter_cooldown`) |
| PII 필터 | `email` · `phone_kr`(`010-1234-5678`/`01012345678` 등) · `phone_intl` · `rrn`(주민등록번호) · `card` · `account`(계좌·10자리 이상 숫자열) · `url`(`http(s)://`, `www.`) · `contact_link`(`discord.gg/`, `open.kakao.com`, `t.me/`, `bit.ly/` 등) |
| XSS 필터 | HTML 태그(`<script>`·`<img onerror=…>` 등) · `</script` · `javascript:` · `data:text/html` · 이벤트 핸들러(`on…=`) |
| 익명 핸들 | `^[a-z0-9_]{3,24}$` 소문자 정규화 · PII/XSS 검사 통과 시에만 허용 |
| 입력 화이트리스트 | 모집글 허용 필드 8개 · 프로필 허용 필드 8개 · 신고 허용 필드 1개. 그 밖의 키(`email`·`phone` 등)는 `unknown_field:<key>` 로 거부 |
| TTL 경계 | 기본 120분 · `< 30` → `ttl_too_short` · `30`·`1440` 허용 · `> 1440` → `ttl_too_long` |
| 정원 경계 | `slots_total` 2~10 · `slots_filled > slots_total` → `slots_filled_exceeds_total` · 가득 차면 생성 시 `status='full'` |
| 동시 정원 초과 방지 | `join_slot(posts, id, expected_filled, viewer, now, blocks)` — `slots_filled == expected_filled` 일 때만 +1(compare-and-set). 같은 기대값으로 동시에 두 요청 → 하나만 `joined`, 나머지는 `full`/`conflict` · `slots_filled <= slots_total` 불변 |
| 차단 양방향 | `block_user()` 단방향 저장 · `visible_posts(viewer)` / `join_slot(viewer)` 는 **내가 차단한 사람 + 나를 차단한 사람** 글 모두 제외(자기 글은 유지) · 자기 차단·중복 차단 거부 |
| 정적 SQL 감사 | `audit_sql()` — 테이블·컬럼 화이트리스트, PII 컬럼 부재, RLS enable/revoke/deny 정책, `service_role` 전용 grant, permissive 정책·`security definer`·최상위 DML 부재, 정원·TTL·상태·목적 제약, 신고/차단 UNIQUE, 함수 계약, 함수 실행 권한. `high` 소견 0 이면 통과 |

---

## 4. Next.js API 계약 초안

공용 검증기 `nextjs-app/src/lib/lfg/safety.ts` · 서버 클라이언트 `nextjs-app/src/lib/supabase/service.ts`(서버 전용 `SUPABASE_SERVICE_ROLE_KEY`, `persistSession: false`) ·
세 라우트 모두 `runtime = "nodejs"`, `dynamic = "force-dynamic"`, 응답 `Cache-Control: no-store`. JSON 본문은 **camelCase**, DB 행은 snake_case 로 매핑한다.

### 4.1 `GET / POST / PATCH /api/lfg` — `nextjs-app/src/app/api/lfg/route.ts`

| 메서드 | 요청 | 동작 | 응답 |
|---|---|---|---|
| `GET /api/lfg?game=lol` | 헤더 `x-nexa-handle`(조회자, 선택) | RPC `lfg_list_visible(p_viewer_handle, p_game_slug)` — 만료·removed·신고 3명 이상·차단 양방향 제외 | 200 `{ok:true, posts:[{id, gameSlug, serverRegion, purposeTag, micRequired, slotsTotal, slotsFilled, contactHandle, expiresAt, status, createdAt}]}` · 400 `invalid_game_slug` · 500 · 503 |
| `POST /api/lfg` | 헤더 `x-nexa-handle`(작성자) · 본문 `{gameSlug, serverRegion, purposeTag, micRequired, slotsTotal, slotsFilled?, ttlMinutes?}` | `validateLfgInput` → 쿨다운(최근 24h 내 `status='removed'` 글 ≥ 2 → **429 `cooldown`**) → `buildLfgRow` → `lfg_posts` INSERT(`report_count: 0`) | **201** `{ok:true, post}` · **400** `pii_blocked:*`/`xss_blocked:*`/`invalid_handle`/`invalid_json` · **422** 필드 오류(`invalid_game_slug`·`invalid_purpose_tag`·`invalid_slots_total`·`slots_filled_exceeds_total`·`ttl_too_short`·`ttl_too_long`·`unknown_field:*` …) · **429** `cooldown` · 503 |
| `PATCH /api/lfg` | 헤더 `x-nexa-handle`(참여자) · 본문 `{id, expectedFilled}` | RPC `lfg_join_slot(p_post_id, p_expected_filled, p_viewer_handle)` — compare-and-set | 200 `{ok:true, post}` · **409 `conflict`**(0행 = 다른 요청이 먼저 차감 · 마감 · 만료 · 차단 · 자기 글) · 400 `invalid_post_id`/`invalid_expected_filled` · 503 |

### 4.2 `POST /api/lfg/[id]/report` — `nextjs-app/src/app/api/lfg/[id]/report/route.ts`

- 요청: Next 15 `params: Promise<{id}>`(async) · `id` UUID 검증(아니면 400 `invalid_post_id`) · 헤더 `x-nexa-handle`(신고자) · 본문 `{reason}`(`validateReportInput`).
- RPC `lfg_report_post(p_post_id, p_reporter_handle, p_reason)` 결과 매핑:

| `result.code` | HTTP | 응답 |
|---|---|---|
| `reported` (신고 접수) | 201 | `{ok:true, duplicate:false, reportCount, status, autoRemoved}` |
| `reported` + `auto_removed:true` (3명째 → 숨김) | 200 | `{ok:true, duplicate:false, reportCount:3, status:"removed", autoRemoved:true}` |
| `duplicate_report` | 200 | `{ok:true, duplicate:true, reportCount, status}` |
| `self_report` | **403** | `{ok:false, code:"self_report"}` |
| `not_found` | **404** | `{ok:false, code:"not_found"}` |
| `post_closed` (removed/closed/expired) | **409** | `{ok:false, code:"post_closed", status}` |
| `invalid_handle` / `invalid_reason` | 400 | `{ok:false, code}` |
| RPC 오류 | 500 / 503 | `report_failed` / `service_unavailable` |

### 4.3 `GET / POST /api/profile/sync` — `nextjs-app/src/app/api/profile/sync/route.ts`

| 메서드 | 요청 | 동작 | 응답 |
|---|---|---|---|
| `GET /api/profile/sync?handle=` | 헤더 `x-nexa-handle`(본인) | 초안은 **본인만** 조회(타인 `handle` → **403 `forbidden`**) · `handle` 생략 시 헤더 핸들 | 200 `{ok:true, profile:{handle, displayName, pinnedGame, favoriteGames, dailyRoutine, platformTags, visibility, deletionRequestedAt, updatedAt}}` · 404 `not_found` |
| `POST /api/profile/sync` | 헤더 `x-nexa-handle` · 본문 `{handle, displayName, pinnedGame?, favoriteGames?, dailyRoutine?, platformTags?, visibility?, deletionRequestedAt?}` | `validateProfileInput` → 헤더 핸들 ≠ 본문 `handle` → **403 `handle_mismatch`** → `buildProfileRow` → `gamer_profiles` **UPSERT `onConflict: "handle"`** | 200 `{ok:true, profile}` · 400 `pii_blocked:*`/`xss_blocked:*` · 422 `invalid_display_name`·`duplicate_*`·`too_many_*`·`invalid_*`·`unknown_field:*` · 403 · 503 |

- `PROFILE_COLUMNS` 는 `handle, display_name, pinned_game, favorite_games, daily_routine, platform_tags, visibility, deletion_requested_at, created_at, updated_at` 만 select 한다(PII 컬럼 없음).
- **신뢰 경계(초안 한정)**: 작성자·조회자 핸들은 `x-nexa-handle` 헤더로 받는다. **운영에서는 이 헤더를 신뢰하지 않고 Supabase Auth 세션(JWT → 핸들 매핑)으로 대체해야 한다.** 이 초안은 Auth 미연결 상태의 계약 초안일 뿐이다.

---

## 5. 운영 게이트 · 미노출 원칙

- 130-A KPI 게이트는 실측 미수집 **`PENDING`** — 파티 UI·라우트는 **운영에 노출하지 않는다**(`prototypes/community-gate/lfg.js` 의 `gatePassed` 기본 닫힘과 같은 원칙). 이 PR 은 스키마·안전장치·라우트 **초안 파일만** 추가하며 `site/`·빌드 산출물(`dist/`)을 건드리지 않는다.
- 142-B 게이트 통과 조건(전부 충족 시에만 hidden 해제): ① KPI 실측 판정 PASS ② 모더레이션·신고 처리 경로 확정 ③ 개인정보 최소 수집(닉네임 외 금지) 확정.
- 실제 적용 전 별도 승인 필요: Supabase 프로젝트/리전/요금제 · `SUPABASE_SERVICE_ROLE_KEY` 서버 환경변수 설정 · Supabase Auth 전환(핸들 매핑) · 운영자 모더레이션 계정·처리 SLA · `cleanup_lfg_posts()` 스케줄러 등록 · 보존 기간(기본 7일)·동의 문구 확정.

---

## 6. 검증

| 검증 | 명령 | 결과 |
|---|---|---|
| 144-A 테스트 | `python3 -m pytest tests/144a/ -q` | **85 passed** |
| 스크립트 자체 시험 | `python3 scripts/lfg_safety_and_cleanup.py --self-test --json` | `ok: true` · 10개 체크(만료 제외·3명 자동 숨김·중복/자기 신고·PII·XSS·차단 양방향·compare-and-set·청소·쿨다운) |
| SQL 정적 감사 | `python3 scripts/lfg_safety_and_cleanup.py --audit-sql --json` | `ok: true` · findings 0 |
| SQL 문법 파싱 | `pglast.parse_sql(003_lfg_and_profiles.sql)` | 91문 파싱 성공(구문 오류 0 · PL/pgSQL 본문은 파서 검증 아님) |
| TS 구문·타입 검사 | `tsc --noEmit`(strict · `next/server`·`@supabase/supabase-js`·`process` 모듈 스텁) + `ts.transpileModule` | TS 5파일 오류 0 (실제 Next.js 프로젝트 편입·빌드는 미검증) |
| 사이트 빌드 | `python3 scripts/build.py --clean` | rc 0 |
| 빌드 검사 | `python3 scripts/check_build.py` | 오류 0 · 경고 0 |
| JS 테스트 | `python3 tests/run_js_tests.py` | 통과 |

`tests/144a/test_144a_lfg_and_profiles.py` 가 고정하는 것:

1. **DDL 정적 감사** — 테이블 4종·컬럼 화이트리스트 정확 일치, PII 컬럼 부재, RLS enable/revoke/RESTRICTIVE deny, `service_role` 외 grant 없음, `security definer`·`bypassrls`·최상위 DML 없음, 정원(`2~10`, `<= slots_total`)·TTL(`> created_at`, `<= 24h`, 기본 2h)·상태 enum·목적 태그, 신고 UNIQUE·3명 트리거·자기 신고, 차단 UNIQUE·자기 차단, 청소 함수, 노출 함수 양방향 차단, `lfg_join_slot` compare-and-set, 함수 execute 권한, RLS 실효 권한 매트릭스.
2. **만료 자동 제외** — `expires_at == now` 정각 제외(경계 포함), 만료 글·removed·closed·신고 3건 글 노출 제외, 게임 필터·최신순.
3. **신고 자동 숨김** — 1·2명째는 `open` 유지, 3명째 `removed` + `auto_removed`, 노출 목록에서 제외 · 중복 신고 1회 계산 · 자기 신고 거부 · 종료/만료 글 신고 거부 · 잘못된 사유/없는 글.
4. **PII 차단** — 핸들·닉네임의 이메일·국내/국제 전화·URL·디스코드/카카오 링크·주민번호·카드·계좌, `unknown_field`(email·phone·real_name·account 등) 거부.
5. **XSS 차단** — `<script>`·`<img onerror>`·`javascript:`·`data:text/html`.
6. **동시 정원 초과 방지** — 마지막 한 자리에 같은 기대값으로 두 요청 → 하나만 성공, 나머지 `full`; 오래된 기대값은 `conflict`; 반복 시도에도 `slots_filled <= slots_total` 불변; 차단·자기 글·만료·closed 참여 거부.
7. **차단 양방향 필터** — 차단한 사람·차단당한 사람 모두 서로의 글 제외, 제3자·자기 글은 유지, 비로그인 조회자는 필터 없음, 자기 차단·중복 차단 거부.
8. **만료 청소·보관 기간** — 만료 전환, 7일 경계(`<=`) 삭제, 1초 전 유지, removed 유지 기간, 활성 글 보존.
9. **악성 유저 쿨다운** — 자동 숨김 2건/24h → 24h 작성 제한 · 24h 창 밖 이벤트 무시 · 24h 후 해제 · 거부된 신고 3건 → 신고 쿨다운.
10. **CLI** — `--self-test --json` · `--audit-sql --json` · `--state`(만료 청소 + 노출 목록).
11. **API 계약(정적)** — 라우트 3종·lib 2종 존재, `service_role` 전용(anon 키 직접 사용 0), 상태 코드(201/200/400/403/404/409/422/429), RPC 이름, `x-nexa-handle`, `params: Promise<{id}>`, `upsert onConflict:"handle"`, `handle_mismatch`/`forbidden`, `PROFILE_COLUMNS`, TS 상수 = Python 상수.
12. **문서** — 본 문서 존재·핵심 절·산출물 경로 목록.

---

## 7. 미검증 · 한계

- **실제 Postgres 실행 미검증** — 이 저장소·작업 환경에 DB 서버가 없다. SQL 은 `pglast` 구문 파싱 + 정적 감사만 했고, PL/pgSQL 함수·트리거 본문은 서버에서 실행해 보지 않았다. 실제 적용 전 Supabase staging 에서 `003_lfg_and_profiles.sql` 적용 → 제약·트리거·RPC·RLS 실측이 필요하다.
- **Next.js 빌드·런타임 미검증** — `nextjs-app/` 은 아직 Next.js 프로젝트 뼈대가 아니다(이 PR 은 초안 파일만 추가). TS 5파일은 `next/server`·`@supabase/supabase-js`·`process` 를 스텁으로 둔 `tsc --noEmit`(strict) 과 `transpileModule` 로 구문·타입 오류 0 을 확인했지만, 실제 Next.js 프로젝트에 편입했을 때의 실제 모듈 타입 정합·린트·라우트 런타임은 확인하지 않았다.
- **신원 전달 초안** — `x-nexa-handle` 헤더는 클라이언트가 보낼 수 있는 값이다. 초안은 "헤더 핸들 = 본인" 가정 하의 계약이며, 운영에서는 Supabase Auth 세션(JWT → 서버에서 핸들 확정)으로 반드시 대체해야 한다. 그 전에는 악성 클라이언트가 다른 핸들을 사칭할 수 있으므로 **운영 노출 금지**.
- **모더레이션 운영 미정** — 신고 검토 큐·운영자 권한·이의 제기·복구 절차는 이 초안 범위 밖(서비스 롤 수동 처리만 전제).
- **쿨다운 시각 근사** — `POST /api/lfg` 쿨다운은 `lfg_posts.created_at` 기준 `status='removed'` 글 수로 계산한다(별도 `removed_at` 컬럼·이벤트 테이블 없음). 글 생성 직후 숨김이라는 전제의 근사이며, 정밀하게는 운영 이벤트 테이블이 필요하다.
- **TTL 30분 하한** — DB 는 최대 24시간·정방향만 강제하고 30분 하한은 API·스크립트 검증 계층에 둔다(insert 시각 오차로 경계가 깨지지 않게).
- **`pg_cron` 미활성** — 만료 청소는 외부 스케줄러가 `cleanup_lfg_posts()` 를 호출해야 동작한다. 스케줄러 미등록 시 만료 글은 노출 필터(`expires_at > now`)로는 즉시 숨겨지지만 DB 행은 남는다.
- **KPI 게이트 `PENDING`** — 실측 수집 전이므로 이 기능은 운영에 노출되지 않는다.

---

## 8. 파일 목록 · 변경 없음 확인

| 구분 | 경로 | 내용 |
|---|---|---|
| 신규 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | LFG·프로필·신고·차단 스키마, PII 헬퍼, 트리거, RPC 4+1종, RLS·권한 |
| 신규 | `scripts/lfg_safety_and_cleanup.py` | 만료 청소·신고/차단/PII/XSS/동시 정원/쿨다운 순수 로직 + `--audit-sql` 정적 감사 CLI |
| 신규 | `nextjs-app/src/lib/lfg/safety.ts` | TS 공용 검증기(상수·정규식·`validateLfgInput`/`validateReportInput`/`validateProfileInput`/`buildLfgRow`/`buildProfileRow`) |
| 신규 | `nextjs-app/src/lib/supabase/service.ts` | `service_role` 서버 클라이언트 초안 · `UUID_RE` |
| 신규 | `nextjs-app/src/app/api/lfg/route.ts` | `GET/POST/PATCH /api/lfg` |
| 신규 | `nextjs-app/src/app/api/lfg/[id]/report/route.ts` | `POST /api/lfg/[id]/report` |
| 신규 | `nextjs-app/src/app/api/profile/sync/route.ts` | `GET/POST /api/profile/sync` |
| 신규 | `tests/144a/test_144a_lfg_and_profiles.py` | 144-A 검증 테스트 85건 |
| 신규 | `docs/144a-lfg-and-profile-design.md` | 이 문서 |
| 수정 | — | **없음** — `site/`·`data/`·`scripts/build.py`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**` 및 병렬 작업 `140-C`/`142-A`/`143-A` 파일과 교집합 0 |
