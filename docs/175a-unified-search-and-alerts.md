# 175-A — 3대 허브 통합 초성 검색 API · 비PII 알림 설정(007)

- 작업: NEXA `175-A` · GitHub Issue #32 · **Draft PR** (base `source`, 기준 `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`)
- 브랜치: `feat/175a-unified-search-and-alerts-007`
- 상태: **Draft — 병합·운영 배포·PR close 없음.** 실제 Supabase 프로젝트에 007 을 적용하지 않았고 `pglast` 구문 검증 + Node 22 런타임 하네스까지만 확인했다. 운영 DB 적용·Next.js 운영 배포는 별도 승인 사항이다.

## 0. 산출물

| 파일 | 내용 |
|---|---|
| `nextjs-app/src/lib/unified-search.ts` | **[P0]** 멀티 게임 통합 초성 검색 엔진(서버/클라이언트 공용 순수 함수 + 서버 전용 `data/**` 로더) — 실버 팰리스 임무/캐릭터 · LoL 챔피언/듀오 · TFT 메타 덱 · 쿠폰 · 도구 15종 · 한글 초성 · 띄어쓰기 무시 · 3단계 랭킹 |
| `nextjs-app/src/app/api/search/unified/route.ts` | **[P0]** `GET /api/search/unified?q=...&game=...&limit=...` — 레이트 리밋(분당 30 · 일당 3000 · 429+`Retry-After`) · 보안 헤더 · 캐시 헤더 · PII 미저장 |
| `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` | **[P1]** `public.alert_subscriptions` — 신원(Auth JWT sub UUID 또는 브라우저 SHA-256 해시 64 hex) · 관심 게임/엔티티 ID · 패치/쿠폰 알림 토글. PII 컬럼 0 · RLS 전면 차단(FORCE) · `service_role` 전용 |
| `nextjs-app/src/app/api/alerts/preferences/route.ts` | **[P1]** `GET/PUT /api/alerts/preferences` — 비PII 계약 화이트리스트 검증 · 금지 필드 차단 · fail-closed |
| `tests/175a/test_175a_unified_search_and_alerts.py` | 회귀 테스트 — pglast AST · 정적 계약 · 80+ PII 변형 · Node 22 런타임 하네스(엔진·두 라우트) |
| `docs/175a-unified-search-and-alerts.md` | 이 문서 |

무수정: `site/**` · `data/**` · `scripts/build.py` · `overlay-app/**` · `nextjs-app/src/components/**` · `nextjs-app/src/app/**/page.tsx` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`.

---

## 1. `nextjs-app/src/lib/unified-search.ts` — 통합 초성 검색 엔진

### 1.1 데이터 출처 (`data/**` 실제 파일만 · 없는 파일은 정직한 빈 배열)

`UNIFIED_DATA_FILES` 는 `data/` 기준 상대 경로다. 로더는 `data/` 디렉터리를
`NEXA_DATA_DIR` → `cwd/data` → `cwd/../data` 순으로 찾는다(Next.js 런타임 cwd 는 `nextjs-app` 이라 `../data` 가 잡힌다).

| 출처 key | 파일 | 아이템 | 기준 `source`(`d6fb7c82`)에서 읽은 수 | 없으면 |
|---|---|---|---:|---|
| `silver-palace-missions` | `data/game-data/silver-palace/missions.json` (`rows[]`, `status=published` 만) | 임무 52 | 52 | `[]` · `missing` |
| `silver-palace-characters` | `data/game-data/silver-palace/characters.json` (`roster[]` + `aka`) | 캐릭터 20 | 20 | `[]` · `missing` |
| `silver-palace-attributes` | `data/game-data/silver-palace/attributes.json` (`info{attr:{ko}}`) | 속성명 표시용(선택) | 7 | 속성명 없이 계속 |
| `lol-champions` | `data/lol/solo-snapshot.json` (`champions[]`) | 챔피언 173 | 173 | `[]` · `missing` |
| `lol-duos` | `data/lol/duo-synergy.json` (`duos[]`) | 듀오 (PR #297 병합 시 432) | **0 — 파일 미수록** | `[]` · `missing` |
| `tft-decks` | `data/tft/meta.json` (`decks[]`) | 메타 덱 11 | 11 | `[]` · `missing` |
| `coupons` | `data/generated/home-alerts-banner.json` (`sections.coupons_expiring` · `coupons_unverified_expiring` · `coupons_expired`) | **수록분 2** (원신 `PJ2KEBRAYSRM` · 포켓몬 `10M1NTRNR`) | 2 | `[]` · `missing` |
| `tools` | `data/tool-pages.json` (`tools[]`, `status=published`) | 도구 15 | 15 | `[]` · `missing` |

- **기준 `source` 총 아이템 = 273개** (챔피언 173 · 임무 52 · 캐릭터 20 · 도구 15 · 덱 11 · 쿠폰 2 · 듀오 0).
- **LoL 듀오** — `data/lol/duo-synergy.json` 은 열린 PR #297(162-A)에만 있고 기준 `source` 에는 없다. 엔진은 이 파일이 생기면
  `duos[]` 를 그대로 읽는다(`id` · `pair_type` · `champ_a{id,ko}` · `champ_b{id,ko}` · `tier` · `duo_win_rate` · `synergy_score` ·
  `games` · `combo_tags` · `one_line_tip` · `patch`). 파일이 없으면 **빈 배열 + `sources` 상태 `missing`** 으로 정직하게 내려가며
  있으며 없는 데이터를 만들어내지 않는다. 링크는 `/lol/#tab-duo/lane=<bottom|jungle-mid|top-jungle>/pick=<챔피언 id>` (162-B 해시 계약).
- **쿠폰** — 쿠폰 코드의 기준 원본은 `site/static/js/nexa-shared-data.js` 지만 브리프에 따라 엔진은 **`data/**` 만 읽는다**.
  `data/**` 에서 쿠폰 코드를 담은 실제 파일은 `data/generated/home-alerts-banner.json` 뿐이고, 그 안에 수록된
  만료 임박·미검증·만료 코드(기준일 2건)만 검색된다. `summary.coupons_active_total`(40)은 참고값으로만 노출하고 만들어 넣지 않는다.
  링크는 `/codes/?game=<game>` (`site/extra/codes/index.html` 의 `?game=` 딥링크).
- 파일이 깨진 JSON 이거나 기대한 배열이 아니면 throw 하지 않고 `[]` + `sources` 상태 `invalid` 로 내려간다. 데이터 디렉터리를
  아예 못 찾아도 빈 색인으로 동작한다(정직한 폴백).

### 1.2 아이템 → 링크

| 타입 | id | title | href |
|---|---|---|---|
| 실버 팰리스 임무 | `silver-palace:mission:<slug>` | 행 제목 | `/silver-palace/missions/<slug>` |
| 실버 팰리스 캐릭터 | `silver-palace:character:<id>` | 한글 이름 | `/silver-palace/#tab-roster` |
| LoL 챔피언 | `lol:champion:<ChampionId>` | 한글 이름 | `/lol/#tab-solo/champ=<ChampionId>` |
| LoL 듀오 | `lol:duo:<pair_id>` | `<A> + <B>` | `/lol/#tab-duo/lane=<lane>/pick=<A id>` |
| TFT 메타 덱 | `tft:deck:<id>` | 덱 이름 | `/tft/#deck-<id>` |
| 쿠폰 | `codes:coupon:<CODE>` | `<게임> 쿠폰 <CODE>` | `/codes/?game=<game>` |
| 도구 | `tools:tool:<tool id>` | `title.ko` | `/<hub>/<slug>/` |

### 1.3 정규화 · 초성

- 검색어: `normalizeTerm`(제어문자→공백·공백 1칸·trim) → **80자 상한** → `containsPii`(12패턴, 80자 절단 전) → `normalize`(소문자·NFKC·호환 자모 정리).
  비교용 문자열은 글자·숫자(한글 음절·호환 자모 포함)만 남기고 **공백·구두점·기호를 모두 제거**한다(`compact`).
  한글 음절은 `search.ts` 의 `initials()` 로 초성(ㄱ~ㅎ)을 뽑는다(149-A 104-A 규칙 재사용).
- `parseUnifiedQuery` 실패 코드: `missing_query`(빈 값·기호만) · `query_too_long`(80자 초과) · `pii_not_allowed`(이메일·전화·URL·주민번호 등).

### 1.4 3단계 랭킹

앞 단계가 맞으면 뒤 단계는 보지 않는다. 점수는 `(4 - stage) * 100000 + subscore * 100 + bonus`
(같은 단계 안에서는 subscore → 짧은 제목 → id 오름차순으로 결정론 정렬).

| 단계 | match | 조건(띄어쓰기·구두점 무시, 소문자·NFKC) | subscore 예 |
|---|---|---|---:|
| **1 정확 일치** | `exact` | 제목 compact == 질의(100) · 별칭 compact == 질의(92) | 100 / 92 |
| **2 접두/초성** | `chosung_exact` · `chosung_prefix` · `chosung_word` | 질의가 초성(ㄱ~ㅎ)만일 때: 제목/별칭 **전체 초성 일치** → **접두** → **단어 하나의 초성 일치** | 84 → 60 |
| | `prefix` | 제목 접두(78) · 별칭 접두(72) · 부제 접두(58) · **토큰별 접두/초성 혼합**(예 `애쉬 ㄹㄹ` → `전쟁기계 애쉬 리롤`, 66) | 78 → 58 |
| **3 부분 일치** | `partial` | 제목 포함(48) · 별칭 포함(42) · 부제 포함(34) · 토큰별 포함(28). 초성 질의는 **단어 하나의 초성 안**의 부분만 인정(104-A: 이어 붙인 초성 부분 일치 금지) | 48 → 28 |

- 예: `ㅇㅅ` → `애쉬`(LoL 챔피언 · `chosung_exact` title) → `ㅇㅅ` 접두(야스오 등) → … → 부분 일치.
  `강당 금고` · `강당금고` · `ㄱㄷㄱㄱ` → `강당 금고 비밀번호 — 1209` 임무. `ㅇㅅ ㄹㄹ`(띄어쓰기) == `ㅇㅅㄹㄹ`(붙여쓰기) 결과.
- `game` 필터(`options.game` / `?game=`): `UNIFIED_GAME_FILTERS` = `lol · tft · silver-palace · codes · tools` + 도구/쿠폰 하위 허브
  (`genshin · starrail · wuwa · pokemon · maplestory · arc-raiders · sts2`). 아이템의 `game` 또는 `hub` 가 같으면 포함(`all`/미전달 = 전체).
- `limit`: 기본 20 · 최대 50. 응답의 `groups` 는 limit 전 매칭 수를 게임 버킷별로 센다.

### 1.5 서버/클라이언트 공용

- `buildUnifiedIndex` · `searchUnifiedIndex` · `searchUnifiedItems` · `unifiedDatasetsToItems` · `build*Items` · `parseUnifiedQuery` 는
  **순수 함수**다(파일·네트워크·Node 전역 없음) — 브라우저에서 `searchUnifiedItems(items, q)` 로 그대로 쓸 수 있다(173-B GlobalSearchModal 연동용).
- `loadUnifiedDatasets` · `getUnifiedSearchIndex` · `resolveUnifiedDataDir` 만 `node:fs/promises` · `node:path` 를 **동적 import** 한다 —
  specifier 를 변수(`NODE_FS_PROMISES`·`NODE_PATH`)로 두고 `/* webpackIgnore: true */ /* turbopackIgnore: true */` 를 붙여
  클라이언트 번들이 `node:` 모듈을 정적으로 끌어오지 않게 했다(서버 런타임에서만 실제로 호출).
- `getUnifiedSearchIndex()` 는 파일 크기·mtime 서명으로 색인을 캐시하고 데이터가 바뀌면 다시 만든다(`resetUnifiedSearchCacheForTests()`).
- 성능(237-A 기준 · 11소스 902항목 · Node 22 실측): 웜 검색 1회 **0.4~3ms** — 웜 응답 `took_ms` **`< 100ms`** 계약 유지. 캐시 리셋 직후 콜드 첫 호출(11소스 JSON 로드 + 색인 구축 포함)은 실측 **~85ms** 로 웜과 분리해 **`< 300ms`** 기준을 둔다(`tests/175a` 하네스: 콜드 `< 300ms` · 웜 `after cold < 100ms` · 웜<콜드 확인).

---

## 2. `GET /api/search/unified` — API 계약

| 파라미터 | 필수 | 규칙 | 오류 |
|---|---|---|---|
| `q` | 예 | 1~80자 · PII 12패턴 차단(stored/로그 없음) | `400 missing_query` · `query_too_long` · `pii_not_allowed` |
| `game` | 아니오 | `all` 또는 `UNIFIED_GAME_FILTERS`(소문자 정규화) | `400 invalid_game` (+ `allowed_games`) |
| `limit` | 아니오 | 정수 1~50(기본 20) | `400 invalid_limit` (+ `min`·`max`) |

### 2.1 200 응답

```json
{
  "ok": true,
  "schema_version": 1,
  "query": "ㅇㅅ",
  "game": null,
  "limit": 20,
  "total": 64,
  "count": 20,
  "took_ms": 1.2,
  "results": [
    { "id": "lol:champion:Ashe", "game": "lol", "type": "champion", "title": "애쉬",
      "subtitle": "서리 궁수 · Marksman / Support", "href": "/lol/#tab-solo/champ=Ashe",
      "hub": "lol", "score": 208063, "stage": 2, "match": "chosung_exact",
      "matched_field": "title", "meta": { "champion_id": "Ashe", "tags": "Marksman, Support", "patch": "16.24" } }
  ],
  "groups": [ { "game": "lol", "count": 13 }, { "game": "tft", "count": 3 } ],
  "sources": [ { "key": "lol-duos", "status": "missing", "count": 0 } ]
}
```

- `sources` 는 어떤 `data/**` 파일이 실제로 읽혔는지(`ok`/`missing`/`invalid` + count) 정직하게 보여준다.
- `total` = limit 전 매칭 수, `count` = `results.length`, `groups` 합 == `total`.

### 2.2 헤더

| 구분 | 헤더 |
|---|---|
| 보안(모든 응답) | `X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` · `X-Frame-Options: SAMEORIGIN` · `Permissions-Policy: camera=(), microphone=(), geolocation=()` · `Content-Security-Policy: default-src 'none'; frame-ancestors 'self'` |
| 캐시 | 200: `Cache-Control: public, max-age=30, stale-while-revalidate=120` (공개 데이터 · PII 거부 응답 아님) · 그 외 전부 `no-store` |
| 레이트 리밋 | `X-RateLimit-Limit: 30` · `X-RateLimit-Remaining` · `X-RateLimit-Window: 60` · 429 는 `Retry-After` 초 + `reason: "rate_limit_minute"`(또는 `rate_limit_day`) |
| 측정 | `X-Search-Took-Ms` · `X-Search-Items` |

### 2.3 레이트 리밋 · PII 미저장

- 슬라이딩 윈도우 **분당 30회 · 일당 3000회**(프로세스 메모리 전용). 버킷 키는 `x-forwarded-for` 첫 홉/`x-real-ip` 원문이 아니라
  **즉시 SHA-256 해시**한 값(`nexa-unified-search-rate:v1:…`)이며 저장·로그하지 않는다. 31번째 요청은 `429 rate_limited` + `Retry-After`
  (다른 IP 는 영향 없음). 5000 버킷 초과 시 하루 창 밖 버킷을 정리한다.
- 이 라우트는 검색어를 **DB·파일·로그 어디에도 쓰지 않는다**(analytics 호출 0 · `console` 0 · 파일 쓰기 0). PII 판정 `q` 는 400 으로 거부하고
  응답에 원문을 되돌려주지 않는다. `POST/PUT/PATCH/DELETE` 는 `405` + `Allow: GET`.
- `runtime = "nodejs"` · `dynamic = "force-dynamic"`.

---

## 3. `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` — 비PII 알림 설정

적용 순서: `001_init_production.sql` → (003·004·005·006) → `007_alert_subscriptions.sql`. **운영 DB 미적용 · pglast 구문 검증만.**

### 3.1 테이블 `public.alert_subscriptions` — 컬럼 9개(화이트리스트)

| 컬럼 | 타입 | 설명 |
|---|---|---|
| `id` | `uuid` PK (`gen_random_uuid()`) | 행 ID |
| `auth_user_id` | `uuid` | Supabase Auth JWT `sub`(로그인 사용자) |
| `browser_hash` | `text` | 익명 브라우저 ID 의 **SHA-256 64 hex 소문자** — 원문 ID·IP 저장 금지 |
| `game_slug` | `text` NOT NULL | 관심 게임 허브 slug `^[a-z0-9-]+$` · 1~40자 |
| `entity_ids` | `text[]` NOT NULL `'{}'` | 관심 엔티티 ID ≤100 (챔피언·듀오·덱·임무·도구·쿠폰 코드) |
| `patch_alerts` | `boolean` NOT NULL `true` | 패치 변동 알림 토글 |
| `coupon_alerts` | `boolean` NOT NULL `true` | 마감 임박 쿠폰 알림 토글 |
| `created_at` · `updated_at` | `timestamptz` | 트리거가 `updated_at` 갱신 |

- **이메일·전화번호·실명·주소·주민번호·생년월일·IP·User-Agent·비밀번호·토큰 컬럼 0개**(DDL 에 존재하지 않음).
- CHECK 6개:
  - `alert_subscriptions_identity_one_of` — `(auth_user_id is not null) <> (browser_hash is not null)` (정확히 하나, XOR)
  - `alert_subscriptions_browser_hash_format` — `browser_hash ~ '^[a-f0-9]{64}$'`
  - `alert_subscriptions_game_slug_format` — `char_length(game_slug) between 1 and 40 and game_slug ~ '^[a-z0-9-]+$'`
  - `alert_subscriptions_entity_ids_limit` — `cardinality(entity_ids) <= 100`
  - `alert_subscriptions_entity_ids_format` — `^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$` 원소만(공백 구분 조인 검사)
  - `alert_subscriptions_entity_ids_no_pii` — 이메일·`http(s)://`·`www.`·태그·전화 형태 값 거부
- 인덱스 3개(모두 `if not exists`): `alert_subscriptions_auth_game_uidx`(UNIQUE, `(auth_user_id, game_slug) WHERE auth_user_id IS NOT NULL`) ·
  `alert_subscriptions_browser_game_uidx`(UNIQUE, `(browser_hash, game_slug) WHERE browser_hash IS NOT NULL`) ·
  `alert_subscriptions_game_updated_idx`(`(game_slug, updated_at DESC)`).
- BEFORE INSERT/UPDATE 트리거 `alert_subscriptions_guard_trg` → `alert_subscriptions_guard()`: `game_slug`·`browser_hash` 소문자 정규화,
  `auth_user_id` UUID 형식 검사, `entity_ids` 공백 제거·중복 제거·형식 재검증·상한 100, `created_at`/`updated_at` 갱신.
- **기본 거부 RLS**: `enable row level security` + `force row level security` → `revoke all on table … from public, anon, authenticated`
  → `grant select, insert, update, delete … to service_role` → `create policy alert_subscriptions_deny_public … as restrictive (RESTRICTIVE) for all to anon, authenticated using (false) with check (false)`
  → `revoke all on function alert_subscriptions_guard() from public, anon, authenticated`.
- 멱등: `create table if not exists` · `create index if not exists` ×3 · `drop policy if exists` · `drop trigger if exists` · `create or replace function`.
- `[검증 SQL]` 주석 블록 ①~⑨: RLS 활성·FORCE, deny 정책, anon/authenticated 권한 false, service_role true, PII 컬럼 0, 신원 XOR,
  잘못된 값 거부, entity_ids 중복 제거·`updated_at` 갱신, anon SELECT 차단.

---

## 4. `GET/PUT /api/alerts/preferences` — 비PII 계약

### 4.1 신원 (fail-closed)

| 요청 | 처리 |
|---|---|
| `Authorization: Bearer <Supabase access token>` | `verifySupabaseAccessToken` 검증 → `auth_user_id = sub`(UUID). 실패 `401 invalid_token` · 미설정 `401 auth_unconfigured` |
| `x-nexa-browser-hash: <64 hex 소문자>` | 그대로 `browser_hash`. 형식 위반 `400 invalid_browser_hash` (대문자·길이·이메일·전화 등 전부 거부) |
| Authorization 없음 + 브라우저 해시 없음 + Supabase 세션 쿠키 | 쿠키 토큰을 Auth JWT 로 검증 |
| 아무것도 없음 | `400 missing_identity` |

- Authorization 헤더가 있으면(브라우저 해시가 함께 있어도) Auth JWT 를 먼저 검증한다. 응답에는 신원 값(`browser_hash`·`auth_user_id`)을 돌려주지 않는다.
- 브라우저 해시는 클라이언트가 만든 익명 ID 의 SHA-256 이며 어떤 연락처도 담지 않는다(원문 브라우저 ID 를 보내지 않는다).

### 4.2 GET

`GET /api/alerts/preferences[?game=<hub slug>]`

→ `200 { ok:true, identity:"browser"|"auth", preferences:[ { game, entity_ids, patch_alerts, coupon_alerts, updated_at } ] }`
(행 없음 = `preferences: []` · `game` 은 `ALERT_GAME_SLUGS` 10종만, 아니면 `400 invalid_game`)

### 4.3 PUT

```json
{ "game": "lol", "entity_ids": ["Ashe", "bot_duo:lucian-yuumi"], "patch_alerts": true, "coupon_alerts": false }
```

| 필드 | 규칙 |
|---|---|
| 허용 필드 | **딱 4개** `game` · `entity_ids` · `patch_alerts` · `coupon_alerts`. 그 밖의 키는 **전부 `400 forbidden_field`** — 이메일·전화번호·실명·주소·주민번호·생년월일·IP·User-Agent·토큰·`browser_id` 등 |
| `game` | 필수 · 문자열 · `ALERT_GAME_SLUGS` 10종(`lol · pokemon · tft · silver-palace · arc-raiders · wuwa · genshin · starrail · maplestory · sts2`) · 소문자 정규화. 누락 `missing_game` · 위반 `invalid_game` |
| `entity_ids` | 선택(생략·null = `[]`) · 문자열 배열 ≤100 · 각 `^[A-Za-z0-9][A-Za-z0-9:_.-]{0,63}$` · 공백 원소 제거 · 중복 제거 · PII(`containsPii`) `pii_not_allowed` · 형식 위반 `invalid_entity_ids` |
| `patch_alerts` · `coupon_alerts` | 선택(생략 = `true`) · boolean 만(`"yes"`·1 등 → `invalid_toggle`) |

- `413 payload_too_large`(> 4096 B) · `400 invalid_json` · `invalid_body`(배열·원시값) · `unreadable_body`.
- 저장은 `service_role` 전용 — 기존 행 확인(`select id … eq identity, game_slug … maybeSingle`) → 있으면 `update by id`, 없으면 `insert`.
  부분 UNIQUE 인덱스라 PostgREST `onConflict` 대신 명시적 2단계이며, INSERT 경합 `23505` 는 한 번만 UPDATE 로 재시도한다.
- `503 storage_not_configured`(Supabase env 없음) · `503 storage_error`(DB 오류) · `500 internal_error` — **fail-closed**: 저장하지 못했으면 성공을 꾸미지 않는다.
- `POST/PATCH/DELETE` → `405` + `Allow: GET, PUT`.
- 응답 헤더(전부): `Cache-Control: no-store` · `X-Content-Type-Options: nosniff` · `Referrer-Policy: no-referrer` · `X-Frame-Options: DENY` ·
  `Permissions-Policy: camera=(), microphone=(), geolocation=()` · `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` ·
  `Vary: Authorization, x-nexa-browser-hash`.

---

## 5. 검증

- `cd nextjs-app && npx tsc --noEmit` → **오류 0**
- `python3 -m pytest tests/175a/` → **통과** (pglast AST · 정적 계약 · 80+ PII 변형 · Node 22 런타임 하네스: 엔진·검색 라우트·알림 라우트)
- `python3 scripts/build.py --clean` → 성공 · `python3 scripts/check_build.py` → 오류 0 · 경고 0 · `python3 tests/run_js_tests.py` → 통과 (`dist/**` 는 검증 후 복원, 커밋 안 함)

### 알려진 한계 · 후속

- **LoL 듀오 432쌍**은 `data/lol/duo-synergy.json`(PR #297) 이 기준 `source` 에 병합된 뒤 자동으로 검색에 편입된다(엔진은 이미 해당 스키마를 지원). 병합 전에는 `sources` 에 `lol-duos: missing` 으로 정직하게 표시된다.
- **쿠폰 전체 목록**은 `data/**` 에 없다 — `home-alerts-banner.json` 수록분(2건)만 검색된다. 전체 40여 코드를 검색에 넣으려면 쿠폰 SSOT 를 `data/` 로 옮기는 별도 작업(데이터 소유 영역)이 필요하다.
- 173-A 가 수정한 `tests/149a/test_149a_nextjs_backend.py` 의 `nextjs-app/**/*.sql` 정확 일치 목록에는 `007_alert_subscriptions.sql` 이 아직 없다 — 173-A 와 결합할 때 149a 목록에 007(과 006)을 허용하는 1줄이 필요하다(이 브랜치의 허용 영역 밖이라 건드리지 않았다).
- 실제 Supabase 프로젝트에 007 미적용 · Next.js 운영 배포 없음(Draft PR 단계). 클라이언트 연동(GlobalSearchModal → `/api/search/unified`, AlertPreferencesDrawer → `/api/alerts/preferences`)은 뮤즈 173-B/174-B 소관.
