# 152-A — 실시간 LFG(Supabase Realtime) · 매너 점수 · pg_cron 만료 청소 · Tauri v2 초경량 PC 오버레이

- **작업 번호**: NEXA `152-A` (Issue #32 · 피클 담당)
- **기준 `source`**: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (12-26 15:50 KST 통합 배포본)
- **작업 브랜치**: `feat/152a-lfg-realtime-and-tauri-overlay` → Draft PR(base `source`)만 생성 · **병합·운영 배포 없음**
- **무수정**: `dist/**` · `site/**` · `data/**` · `scripts/build.py` · `overlay-app/ui/**`(뮤즈 독점) · `CHANGELOG.md` · `HANDOFF.md` · `.github/workflows/**`
- **상태**: 제안 초안 — 실제 Supabase/Postgres 적용·실행 미검증, Rust 빌드 미실행(이 환경에 Rust 툴체인 없음). pglast 구문 파싱·JSON Schema 검증·정적 감사·테스트만 수행했다.

## 산출물 (전부 신규 파일 · 기존 파일 수정 0)

| 구분 | 경로 |
|---|---|
| DB 마이그레이션(004) | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` |
| 운영 스크립트 | `scripts/lfg_ops_maintenance.py` |
| Tauri v2 설정 | `overlay-app/desktop/tauri.conf.json` (+ `src-tauri/tauri.conf.json` → `../tauri.conf.json` 심볼릭 링크 — Tauri CLI 가 `src-tauri/` 에서 읽는다) |
| Rust 크레이트 골격 | `overlay-app/desktop/src-tauri/Cargo.toml` · `src-tauri/build.rs` · `src-tauri/src/main.rs` · `src-tauri/.gitignore`(`target/`·`gen/`) |
| Tauri capability | `overlay-app/desktop/src-tauri/capabilities/default.json` |
| 오버레이 클라이언트 계약 | `overlay-app/desktop/overlay-client-contract.json` |
| 패치/핫픽스 웹훅 델타 스펙(JSON Schema 2020-12) | `overlay-app/api/webhook-delta-spec.json` |
| 문서 · 회귀 테스트 | `docs/152a-lfg-realtime-and-tauri-overlay.md` · `tests/152a/test_152a_lfg_and_overlay.py` |

> `tests/113a/test_113a_migration_map.py` 의 `*.sql` 파일 목록 스냅샷은 **수정하지 않았다**(149-A 가 같은 줄을 001 추가로 고쳐 병렬 PR #271 에 올려 두었다 — 충돌 금지). 149-A(001)·144-A(003)·152-A(004)가 모두 병합되면 스냅샷은 `nextjs-app/supabase/migrations/{001,003,004}` + `supabase/{analytics,analytics_reports_5,schema}.sql` **6개**로 갱신해야 한다(병합 담당 몫).

---

## 1. 실시간 LFG · 매너 점수 · pg_cron (`004_lfg_realtime_and_manner.sql`)

144-A `003_lfg_and_profiles.sql`(public.lfg_posts · nexa_contains_pii · lfg_report_post · cleanup_lfg_posts)의 **후속 마이그레이션**이다. 003 적용 뒤 실행한다. 멱등(`if not exists` · `create or replace` · `drop ... if exists`)이고 `security definer` 는 쓰지 않는다(003 과 같은 원칙).

### 1.1 매너 투표 `public.lfg_manner_votes`

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | bigserial PK | |
| `post_id` | uuid NOT NULL FK → `public.lfg_posts(id)` ON DELETE CASCADE | 대상 파티 글 |
| `voter_handle` | text | 엄지척 보낸 사람(익명 핸들 `^[a-z0-9_]{3,24}$`) |
| `target_handle` | text | 엄지척 받은 사람(익명 핸들) |
| `vote` | smallint NOT NULL DEFAULT 1 | 엄지척 고정 1 (싫어요 없음) |
| `created_at` | timestamptz NOT NULL DEFAULT now() | |

제약(DB 차단):
- `lfg_manner_votes_no_self` — **CHECK (voter_handle <> target_handle)** 자기 투표 차단
- `lfg_manner_votes_unique_vote` — **UNIQUE (post_id, voter_handle, target_handle)** 중복 투표 차단(최종 방어)
- `lfg_manner_votes_vote_thumbs_up` — CHECK (vote = 1)
- `lfg_manner_votes_handle_format` — CHECK (양쪽 핸들 형식)

가드 트리거 `lfg_manner_votes_guard_trg`(BEFORE INSERT/UPDATE → `lfg_manner_votes_guard()`):
1. 핸들 소문자·trim → 정규식 + `public.nexa_contains_pii` (PII/XSS 차단)
2. 자기 투표 거부 `self vote blocked`
3. `lfg_posts.status` 확인 — `expired`/`removed` → `vote closed`, `open` → `party not completed yet` (파티 완료 = `full`·`closed` 일 때만)
4. 투표 쌍은 **항상 파티 작성자(contact_handle)를 한쪽에 포함**(참여자 → 작성자, 작성자 → 참여자)

RPC `public.lfg_manner_vote(p_post_id uuid, p_voter_handle text, p_target_handle text, p_now timestamptz default now()) returns jsonb`:
- 반환 코드: `voted` · `duplicate_vote`(멱등) · `invalid_handle` · `self_vote` · `not_found` · `vote_closed` · `party_not_completed` · `not_party_member`
- 동시 중복 INSERT 는 `exception when unique_violation` 으로 잡아 `duplicate: true` 로 돌려준다 — UNIQUE 제약이 최종 방어.

집계 뷰 `public.lfg_manner_scores` (`with (security_invoker = true)`, service_role 전용):

| 컬럼 | 식 |
|---|---|
| `thumbs_up_received` | 받은 엄지척 수 |
| `thumbs_up_given` | 보낸 엄지척 수 |
| `mutual_pairs` | 같은 글에서 A→B·B→A 가 모두 있는 상호 엄지척 쌍의 수(self-join) |
| `manner_score` | `least(100, 받은 엄지척 × 5 + 상호 쌍 × 5)` (0~100 정수) |

### 1.2 Supabase Realtime 구독 채널 계약

| 방식 | 토픽 / 필터 | 이벤트 | 페이로드 |
|---|---|---|---|
| Broadcast (private) — 클라이언트 실시간 피드 | `lfg:feed:{game_slug}` (게임 slug 10종) | `lfg_post_insert` · `lfg_post_update` · `lfg_post_delete` | `id`·`game_slug`·`server_region`·`purpose_tag`·`mic_required`·`slots_total`·`slots_filled`·`status`·`expires_at`·`created_at` |
| postgres_changes — 서버·운영 모니터링 | `schema=public`, `table=lfg_posts`, `filter=game_slug=eq.{slug}` | INSERT / UPDATE / DELETE | 전체 행 (`service_role` 전용 — anon/authenticated 는 RESTRICTIVE deny RLS 로 0행) |

- **제외 필드**: `contact_handle`(작성자 익명 핸들) · `report_count` — broadcast `jsonb_build_object` 페이로드에 넣지 않는다(테스트가 페이로드 키 집합을 정확히 대조).
- `replica identity full` 설정 후 publication `supabase_realtime` 에 `public.lfg_posts` 를 멱등 등록한다 — `pg_publication` 존재 + `pg_publication_tables` 미등록일 때만 `alter publication supabase_realtime add table public.lfg_posts` 를 `execute`. (publication 이 없는 순수 PostgreSQL 에서는 no-op)
- **Broadcast from Database** — `lfg_posts_broadcast_trg`(AFTER INSERT/UPDATE/DELETE → `lfg_posts_broadcast()`)가 `to_regprocedure('realtime.send(jsonb,text,text,boolean)') is not null` 일 때만 `perform realtime.send(payload, 'lfg_post_' || lower(tg_op), 'lfg:feed:' || game_slug, true)` 를 호출한다(private 채널).
- **구독 RLS** — `realtime.messages` 에 `nexa_lfg_feed_read` 정책(PERMISSIVE · FOR SELECT · TO anon, authenticated):
  `realtime.messages.extension = 'broadcast' AND realtime.topic() ~ '^lfg:feed:(lol|pokemon|tft|silver-palace|arc-raiders|wuwa|genshin|starrail|maplestory|sts2)$'`
  — 게임 slug 10종 토픽의 broadcast 읽기만 허용한다. anon/authenticated 용 INSERT(발행) 정책은 없다(발행은 서버 `realtime.send` 만).

### 1.3 pg_cron — 만료 글 자동 청소 (5분 간격 · 멱등)

- 작업명 `nexa_lfg_expire_cleanup` · 스케줄 `*/5 * * * *` · 명령 `select public.cleanup_lfg_posts(interval '7 days')` (144-A 003: open/full + `expires_at <= now()` → `expired`, 보관 7일 지난 expired/closed/removed 삭제)
- DO 블록은 `pg_extension` 의 `pg_cron` + `to_regclass('cron.job')` 를 확인해 **확장이 켜져 있을 때만** 등록한다(꺼져 있으면 `raise notice` 후 return). 같은 `jobname` 이 있으면 `jobid` 로 `cron.unschedule(v_job_id)` 한 뒤 다시 `cron.schedule(...)` — 멱등.
- 확장 활성화는 이 파일이 하지 않는다(프로젝트 설정·승인). **활성화 가이드**(SQL 주석): Supabase Dashboard → Database → Extensions → pg_cron 활성화(or `create extension if not exists pg_cron;`) → 004 재실행 → `select jobid, jobname, schedule, command, active from cron.job where jobname = 'nexa_lfg_expire_cleanup';`
- 해제: `select cron.unschedule(jobid) from cron.job where jobname = 'nexa_lfg_expire_cleanup';`

### 1.4 기본 거부 RLS · 권한

- `alter table public.lfg_manner_votes enable row level security`
- `lfg_manner_votes_deny_public` — RESTRICTIVE FOR ALL TO anon, authenticated USING(false) WITH CHECK(false)
- `revoke all` on `lfg_manner_votes` · `lfg_manner_scores`(뷰) · `lfg_manner_votes_id_seq` **from anon, authenticated** → `grant ... to service_role` (Supabase 기본 grant 를 되돌린다)
- 함수 3종(`lfg_manner_votes_guard` · `lfg_manner_vote` · `lfg_posts_broadcast`) `revoke all ... from public, anon, authenticated` → `grant execute on function public.lfg_manner_vote(...) to service_role`

### 1.5 적용 후 검증 SQL (파일 5장 주석 ①~⑧)

① `pg_constraint`(제약 5종) ② `pg_class.relrowsecurity`·`pg_policies`(deny 정책) ③ `lfg_manner_scores.reloptions = {security_invoker=true}` ④ `pg_publication_tables`(supabase_realtime · lfg_posts 1행) ⑤ `pg_trigger`(broadcast 트리거) ⑥ `pg_policies`(nexa_lfg_feed_read 1행) ⑦ `cron.job`(nexa_lfg_expire_cleanup 1행 · `*/5 * * * *`) ⑧ 트랜잭션 스모크(투표 → `{"ok":true,"code":"voted"}` → `lfg_manner_scores` received 1 · manner_score 5 → `rollback`)

### 1.6 한계 (정직한 기록)

- **실제 Supabase/Postgres 실행 미검증** — pglast(PostgreSQL 파서 8.9) 구문 파싱(SQL·PL/pgSQL)과 정적 감사만 했다. `realtime.*`·`cron.job` 은 Supabase 에만 있는 스키마다.
- **참여자 명단 테이블 없음** — 144-A 범위 밖이라 "작성자 반대편 = 같은 파티 참여자" 로 근사한다. 명단 테이블이 생기면 가드·RPC 의 작성자 한쪽 조건을 실제 참여자 확인으로 바꾼다.
- 매너 투표는 글에 CASCADE 로 묶여 cleanup(7일)으로 글이 지워지면 함께 사라진다 — 핸들 누적 점수 보존은 별도 집계 테이블(후속 과제).
- `realtime.messages` RLS 정책은 anon/authenticated 도 구독 허용 — 페이로드에 `contact_handle` 을 넣지 않는 것으로 프라이버시를 지킨다. 인증 계층(JWT→핸들)이 생기면 `to authenticated` 로 좁힌다.

---

## 2. 운영 스크립트 `scripts/lfg_ops_maintenance.py`

```
python3 scripts/lfg_ops_maintenance.py --self-test [--json]
python3 scripts/lfg_ops_maintenance.py --state state.json --now 2026-12-26T12:00:00+09:00 --json
python3 scripts/lfg_ops_maintenance.py --audit-sql [nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql] [--json]
```

| 기능 | 규칙 (144-A 와 같은 상수) |
|---|---|
| 3신고 자동 숨김 `enforce_three_report_hide` | 서로 다른 신고자 **3명 이상** → open/full 글을 `removed`. 자기 신고 0회·중복 신고 1회 계산 |
| 24h 쿨다운 `compute_cooldowns` | 24h 안에 removed 된 글 **2건**(`AUTHOR_REMOVED_LIMIT`) → `post_cooldown` until 최신+24h · 24h 안에 거부된 신고 **3건**(`REPORTER_REJECTED_LIMIT`) → `report_cooldown` |
| 매너 점수 `compute_manner_scores` | 004 뷰와 같은 식 `least(100, received×5 + mutual×5)` · 중복 투표·자기 투표 제외 |
| 투표 자격 `validate_manner_vote` | 004 RPC 와 같은 코드 8종(`voted`·`duplicate_vote`·`invalid_handle`·`self_vote`·`not_found`·`vote_closed`·`party_not_completed`·`not_party_member`) |
| 만료 청소 `cleanup_expired` | 003 `cleanup_lfg_posts` 와 같은 규칙(만료 → expired, 보관 7일 경과 → 삭제) |
| `--audit-sql` | 004 를 정적으로 읽어 **54개 체크**(테이블·제약·트리거·RPC·뷰·RLS·publication·broadcast·realtime.messages 정책·pg_cron·security definer 금지·멱등) |

종료 코드 0 정상, 1 감사 high 소견/self-test 실패. DB 연결은 하지 않는다(상태 JSON 입력의 순수 계산 + 정적 감사).

---

## 3. Tauri v2 초경량 PC 오버레이 (`overlay-app/desktop/`)

### 3.1 `tauri.conf.json` (Tauri v2 스키마 `https://schema.tauri.app/config/2`)

| 항목 | 값 |
|---|---|
| `productName` / `mainBinaryName` / `identifier` / `version` | `NEXA Overlay` / `nexa-overlay` / `com.nexa.overlay` / `0.1.0` |
| 창 | `label: overlay` · **360×520**(min=max=360×520) · `resizable:false` · `decorations:false` · `shadow:false` · `center:true` |
| 투명 · 항상 위 | `transparent:true` · `alwaysOnTop:true` |
| 포커스 탈취 방지 | `focus:false`(생성 시 포커스 없음) · `visible:false`(Alt+X 로 표시) · `skipTaskbar:true` · `devtools:false` · `zoomHotkeysEnabled:false` |
| 프런트엔드 | `frontendDist: "../ui"` — 146-B 뮤즈 `overlay-app/ui/{index.html,overlay.css,overlay.js}` (병합 후 로드) · `devUrl: http://localhost:1420` |
| CSP | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' https://goldmir-95.github.io; object-src 'none'; base-uri 'none'; frame-src 'none'` · `freezePrototype:true` · `withGlobalTauri:false` |
| 번들 | `active:true` · targets `nsis`·`deb`·`appimage` · **`windows.webviewInstallMode: {"type":"skip"}`**(WebView2 부트스트래퍼 번들 제외) · `icon: []`(패키징 전 아이콘 추가 필요) |

### 3.2 `src-tauri/Cargo.toml` · `src/main.rs` · `capabilities/default.json`

- 의존성: `tauri = "2"` · `tauri-plugin-global-shortcut = "2"` · `serde` · `serde_json` (Electron/Chromium·tokio·reqwest·shell/fs 플러그인 없음)
- `[profile.release]`: `opt-level = "z"` · `lto = true` · `codegen-units = 1` · `panic = "abort"` · `strip = true` · `incremental = false` — **바이너리 < 15MB** 목표
- `main.rs` 골격:
  - **`Alt+X`** — 표시/숨김 토글. `show()` 만 호출하고 `set_focus` 는 어디에서도 호출하지 않는다(게임 포커스 유지). 열 때마다 클릭 통과(true)로 초기화
  - **`Alt+C`** — 클릭 통과 토글 `window.set_ignore_cursor_events(enabled)` (기본 `AtomicBool::new(true)` = 게임 입력 통과)
  - Alt 조합만 사용(WASD/QWER 비충돌) · `ShortcutState::Pressed` 만 처리
  - `CloseRequested` → `api.prevent_close()` + `hide()` — 창을 닫아도 앱은 게임 위에 상주(Esc 숨김은 146-B UI 의 Esc 처리와 맞춘다)
  - 시작 상태: `hide()` + `set_ignore_cursor_events(true)` — 포커스 탈취 0
- `capabilities/default.json`: `core:default` · `core:window:allow-{show,hide,is-visible,set-ignore-cursor-events,start-dragging}` · `global-shortcut:default` 만 허용(shell/fs/http/process 없음)
- 예산: **바이너리 < 15MB(15,728,640 B) · 상주 메모리 < 80MB(83,886,080 B) · 유휴 CPU ≤ 1%** — 실제 측정은 미실행(이 환경에 Rust 툴체인 없음 · `cargo build` 미실행). 크기 예산은 위 릴리스 프로필 + 시스템 WebView2(skip) + 프런트엔드 40KB 예산(146-B)으로 설계했다.

---

## 4. `overlay-app/desktop/overlay-client-contract.json`

`/api/overlay/v1/{game}`(146-A · `< 50KB = 51,200 B` · ETag 304)을 소비하는 클라이언트 계약.

| 영역 | 계약 |
|---|---|
| 엔드포인트 | `GET https://goldmir-95.github.io/api/overlay/v1/{game}` · 지원 게임 `tft`·`lol`·`silver-palace` · 미지원 404 · `max_response_bytes 51200` |
| 폴링 | 기본 60초 · 활성 30초 · `timeout_ms 4000` · 숨김 시 중지 · `If-None-Match: {cached_etag}` · 백오프 60→×2→최대 900초(±20% 지터) |
| ETag 캐시 | 강한 ETag만(`^"sha256-[0-9a-f]{64}"$`, `W/` 거부) · 304(빈 본문) → 캐시 유지 + `fetched_at` 갱신 · `Cache-Control: public, max-age=60, stale-while-revalidate=300` · `ttl_sec 60` |
| 응답 처리 | 200 교체+checksum 검증 · 304 유지 · 404 폴링 중지(unsupported_game) · 429 백오프+Retry-After · 5xx 백오프 · timeout/network_error → 오프라인 폴백 · checksum 불일치 → 폐기(직전 정상 유지) |
| 오프라인 폴백 | `["memory_cache", "disk_cache", "empty_state"]` — 메모리 `overlay:bundle:{game}` · 디스크 `overlay-cache/{game}.json` + `{game}.meta.json` · `max_stale_sec 86400` · 300초 초과 시 stale 배지 · 캐시 없으면 "오프라인 — 캐시 없음" + 백오프 |
| 무결성 | sha256 · `sha256:<64hex>` · **etag·checksum 제외 정규 JSON(sort_keys·공백 없음·UTF-8)** · etag≡checksum · 200 에서만 검증 |
| 예산 · 단축키 | `binary_bytes_max 15728640` · `resident_memory_bytes_max 83886080` · 창 360×520 투명·항상 위·비확장·태스크바 숨김 · `Alt+X`/`Alt+C`/`Escape` · 클릭 통과 기본 true · 표시 시 포커스 탈취 없음 |

146-A `patch-feed-spec.json` 이 병합된 뒤에는 지원 게임·etag/checksum 정규식·ttl·max bytes·cache-control 을 자동 대조하는 테스트(`test_client_contract_matches_146a_after_merge`)가 실행된다(미병합인 동안 skip).

---

## 5. 패치/핫픽스 웹훅 델타 푸시 스펙 `overlay-app/api/webhook-delta-spec.json`

JSON Schema 2020-12(`$id: https://goldmir-95.github.io/schemas/overlay/webhook-delta-spec.json`) — 웹훅 **본문** 스키마다.

필수 11필드(additionalProperties false): `schema_version("1.0")` · `event_id`(`^evt_<uuid>$`) · `event_type(patch|hotfix)` · `game_slug(tft|lol|silver-palace)` · `patch_version` · `previous_patch_version` · `sequence(≥1)` · `previous_snapshot_etag(etag|null)` · `snapshot_etag(etag)` · `occurred_at(RFC 3339)` · `delta_items[](1~200)`.
`$defs.deltaItem` 는 146-A 와 같은 5필드(`id`·`entity` 7종·`change` 3종·`version`·`summary ≤200`)이다.

`x-nexa` 계약:
- **HMAC-SHA256 서명** — 헤더 `X-Nexa-Signature: sha256=<64 lowercase hex>`, `X-Nexa-Timestamp`(unix 초), 서명 문자열 `<timestamp>.<raw body bytes>`, 비밀 `NEXA_OVERLAY_WEBHOOK_SECRET`, 허용 오차 300초, constant-time 비교, 헤더 `X-Nexa-Event-Id` = 본문 `event_id`. 실패 401 `invalid_signature` / `stale_timestamp` / 400 `event_id_mismatch`.
- **멱등 이벤트 ID** — `event_id` 가 키(`overlay_webhook_events.event_id primary key`). 중복 → 200 `{ok:true, duplicate:true}`, 같은 id 다른 본문 → 409 `event_id_conflict`. 보존 168시간.
- **순번** — 게임별 `sequence` 단조 증가(첫 1). 이전/같음 → 200 `stale:true`(미적용), 건너뜀 → 202 `snapshot_required` + `GET /api/overlay/v1/{game}` 전체 스냅샷 재요청.
- **스냅샷 기준** — 적용 전 `previous_snapshot_etag` = 현재 스냅샷 ETag 여야 한다. 불일치 → delta 미적용 + 전체 스냅샷 재요청. `null` 은 최초 발행(로컬 스냅샷 없음)만 허용, `snapshot_etag` 는 `previous_snapshot_etag` 와 달라야 한다.
- 예시 3건(tft patch · lol hotfix · silver-palace 최초 발행 null) + **HMAC 테스트 벡터**(`examples[0]` 정규 JSON · secret `nexa-152a-test-secret` · timestamp `1798266600` · signature `sha256=5754aeb459fc86f238e1de54e75eca2a606648be09d26af5dbc278cc7251b941`)

---

## 6. 검증 결과 (2026-12-26 · 이 환경)

| 검사 | 결과 |
|---|---|
| `pytest tests/152a/` | **33 passed · 3 skipped** (skip = 144-A 003 / 146-A 파일 미병합 조건부 대조 3건 — 두 파일을 임시로 넣고 돌리면 **36 passed** 로 146-A·144-A 계약과 일치 확인) |
| pglast `parse_sql` + `parse_plpgsql` | 004 **40구문 파싱 OK** (CreateStmt 1 · ViewStmt 1 · CreateFunctionStmt 3 · CreateTrigStmt 2 · CreatePolicyStmt 2 · DoStmt 2 · AlterTableStmt 3 등) · PL/pgSQL OK |
| `scripts/lfg_ops_maintenance.py --self-test` | **17/17 passed** |
| `scripts/lfg_ops_maintenance.py --audit-sql` | **54/54 checks · high 0 → OK** |
| `python3 scripts/build.py --clean` | OK (콘텐츠 123 · HTML 162 · sitemap 155) — 빌드 후 `dist/**` 원복 |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** |
| `python3 -W error tests/run_js_tests.py` | **모든 스크립트 동작 확인** |
| JSON Schema 2020-12 검증 | 예시 3건 유효 · 변조 16종 전부 거부 · HMAC 테스트 벡터 재계산 일치 |

기존 테스트 기준선(이번 변경과 무관):
- `tests/122a/...::test_schema_and_reports_parse_as_postgres_sql` — 150-A 브랜치에서도 동일하게 실패(로컬 pglast 8.9 가 `supabase/analytics.sql` 을 4구문으로 세어 3 기대값과 불일치). 152-A 변경 전부터의 기준선 실패.
- `tests/113a/test_113a_migration_map.py` — `*.sql` 스냅샷이 3개(소스) 기준이라 새 004 로 4개가 되어 실패. 149-A(#271)·144-A(#265)도 같은 이유로 각자 브랜치에서 이 스냅샷을 두고 병렬 상태다 — 충돌 방지를 위해 수정하지 않았다(문서 상단 참조).

---

## 7. 남은 일 · 승인 필요 항목

1. **Supabase 적용**(수동·승인) — 003(144-A) → 004(152-A) 순서. pg_cron 확장 활성화 후 004 재실행(또는 cron 블록), 5장 검증 SQL ①~⑧ 실행.
2. **Realtime 프로젝트 설정** — Supabase Dashboard 에서 Realtime 활성화 · `realtime.messages` RLS 정책이 실제로 반영됐는지 ⑥번 쿼리로 확인.
3. **오버레이 패키징** — Rust 툴체인 환경에서 `cargo tauri build`(오버레이 UI 146-B 병합 후) → 바이너리 < 15MB·상주 메모리 < 80MB 실측, 번들 아이콘(`bundle.icon`) 추가, Windows WS_EX_NOACTIVATE 수준의 포커스 방지는 필요 시 후속 훅.
4. **웹훅 비밀** — `NEXA_OVERLAY_WEBHOOK_SECRET` 은 서버 환경변수(볼트/배포 비밀)로만. 테스트 벡터의 secret 은 테스트 전용.
5. **후속 과제** — 참여자 명단 테이블(매너 투표 자격을 실제 참여자로), 핸들 누적 매너 점수 영구 집계, 146-A 병합 후 §4·§5 조건부 대조 테스트 실행.
