# 168-A — Next.js API 레이트리밋·보안 헤더 · 0건 검색어 클러스터링 · 정적 데이터 매니페스트

- **작업 번호**: 168-A (2026-12-27 KST)
- **기준 `source`**: `d6fb7c8` (`d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`)
- **브랜치**: `feat/168a-api-ratelimit-zero-cluster-manifest`
- **허용 영역**: `nextjs-app/src/lib/rate-limit.ts` · `nextjs-app/src/lib/cache-headers.ts` ·
  `nextjs-app/src/app/api/**`(존재하는 4개 라우트) · `scripts/cluster_zero_queries.py` ·
  `scripts/build_data_manifest.py` · `tests/168a/**` · `docs/168a-*`
- **무수정**: `site/**` · `data/**` · `scripts/build.py` · `nextjs-app/src/components/**` ·
  `nextjs-app/src/app/**/page.tsx` · `overlay-app/ui/**` · `.github/workflows/**` · `CHANGELOG.md` ·
  `HANDOFF.md` · `dist/**` (로컬 빌드 산출물은 커밋하지 않음)

---

## 1. [P0] Next.js API 공통 레이트 리밋 · 보안/캐시 헤더

### 1.1 산출 파일

| 구분 | 경로 |
|---|---|
| 레이트 리밋 유틸 | `nextjs-app/src/lib/rate-limit.ts` |
| 보안·캐시 헤더 유틸 | `nextjs-app/src/lib/cache-headers.ts` |
| 라우트 적용 | `nextjs-app/src/app/api/events/search/route.ts` · `reports/route.ts` · `tips/route.ts` · `lfg/route.ts` |
| 계약·런타임 테스트 | `tests/168a/test_168a_api_guards.py` |

두 유틸 모두 `next/server` 에 의존하지 않는 순수 모듈(Node 런타임 · `node:crypto`)이라
`node --experimental-strip-types` 로 그대로 단위 실측한다.

### 1.2 정책 표 — `RATE_LIMIT_POLICIES`

| 정책 이름 | 적용 라우트 | limit | 창 |
|---|---|---:|---:|
| `events_search` | `POST /api/events/search` | 120 / 분 | 60초 |
| `reports` | `POST /api/reports` | 20 / 분 | 60초 |
| `tips_read` | `GET /api/tips` | 120 / 분 | 60초 |
| `tips_write` | `POST /api/tips` | 30 / 분 | 60초 |
| `lfg_read` | `GET /api/lfg` | 120 / 분 | 60초 |
| `lfg_write` | `POST /api/lfg` | 30 / 분 | 60초 |
| `lfg_join` | `PATCH /api/lfg` | 60 / 분 | 60초 |

- 버킷 이름은 정책 키와 같고, 저장소 키는 `<bucket>:<신원 해시 64-hex>` 다.
- 메모리 키 상한 `MAX_TRACKED_KEYS = 5000` — 넘으면 가장 오래 갱신되지 않은 키부터 버린다(LRU).

### 1.3 키 — IP/브라우저 해시 (원문 IP 미저장)

`deriveClientIdentity(request)` 가 요청 헤더만으로 **SHA-256 64-hex 해시 키**를 만든다.

1. **브라우저 해시 우선** — `x-nexa-browser-id` · `x-nexa-device-hash` · `x-browser-id`
   (소문자 `[a-z0-9._:-]{8,128}`) 이 있으면 그 해시(`kind: "browser"`).
2. **아니면 IP + User-Agent** — `cf-connecting-ip` → `x-real-ip` → `x-forwarded-for`(첫 값) →
   `true-client-ip` 순서로 IP 정규화(IPv4 · IPv6 · `[::1]:443` · `1.2.3.4:8080` · zone id 제거).
   IP 해시 64-hex + UA 해시 앞 16자(`kind: "ip_ua"`).
3. **둘 다 없으면** UA 해시(`kind: "anon"`).

원문 IP·브라우저 ID 는 어디에도 저장·반환하지 않는다(`ipHash`·`browserHash` 는 해시).
`hashRateLimitIdentity(value, scope)` 는 `sha256(scope + "\0" + value)` 로 도메인을 분리한다.

### 1.4 슬라이딩 윈도우 · 429 + `Retry-After`

`createSlidingWindowLimiter({ limit, windowSec, maxKeys })`:

- 키마다 최근 `windowSec` 초 안의 요청 시각(ms) 목록을 유지한다(창 밖 값은 앞에서 잘라낸다).
- `check()` 는 판정만, `record()` 는 기록만, `consume()` 은 판정 → 허용이면 기록까지.
- 허용: `{ allowed: true, limit, remaining, total, retryAfterSec: 0, resetAfterSec }`.
- 초과: `allowed: false`, `remaining: 0`, `retryAfterSec = ceil((가장 오래된 요청 + 창 - now)/1000)`(최소 1).
- 창이 지나면 가장 오래된 요청이 빠지면서 자동으로 다시 허용된다(고정 창 리셋이 아니다).

`enforceRateLimit(request, policyName, { nowMs?, limiter?, identity? })` 가 라우트 진입점이다.

- 허용 → `allowed: true`, 헤더 `X-RateLimit-Limit` · `X-RateLimit-Remaining` · `X-RateLimit-Reset`,
  `body: null`.
- 초과 → `allowed: false`, 헤더에 **`Retry-After: <초>`** + 위 `X-RateLimit-*`,
  본문 `rateLimitBody(decision)` = `{ ok: false, error: "rate_limited", code: "rate_limited", retry_after_s }`.

### 1.5 라우트 배선 (대상 4개 전부 존재 → 전부 적용)

| 라우트 | 메서드 | 정책 | 429 응답 |
|---|---|---|---|
| `/api/events/search` | `POST` | `events_search` | `fail(429, "rate_limited", limit.headers)` → `{ ok:false, error:"rate_limited" }` + `Retry-After` |
| `/api/reports` | `POST` | `reports` | `respond({ status: 429, body: rateLimitBody(...), headers: limit.headers })` |
| `/api/tips` | `GET` / `POST` | `tips_read` / `tips_write` | 위와 같은 429 본문·헤더 |
| `/api/lfg` | `GET` / `POST` / `PATCH` | `lfg_read` / `lfg_write` / `lfg_join` | `json(rateLimitBody(...), 429, limit.headers)` |

- 모든 응답 헤더를 `withSecurityHeaders(...)` 로 감싼다(아래 §1.7). 라우트의 기존 문자열 계약
  (`"Cache-Control": "no-store"` · `handleReportsPost` · `rpc("lfg_list_visible"` · 149-A/147-A/144-A
  테스트 토큰)은 그대로 유지한다. 라우트 파일의 export 는 HTTP 메서드 + `runtime`·`dynamic` 뿐이다.
- `POST /api/events/search` 성공(202) 응답에는 `X-RateLimit-*` 헤더를 함께 싣는다.
- 기존 신원 기반 리밋(`/api/tips` POST 의 분당 3·일당 10 · `/api/lfg` 의 악성 쿨다운 429)은 그대로다 —
  새 리밋은 그 **앞단의 공통 HTTP 가드**다.

### 1.6 미적용 라우트 계약

이번 트랙은 위 4개 라우트만 대상이다. 나머지 API 라우트(`/api/tips/[id]/helpful`,
`/api/lfg/[id]/report`, `/api/lfg/[id]/manner`, `/api/profile/sync`, `/api/profile/cross-platform`,
`/api/health`, `/api/overlay/*`)는 **미적용**(무수정)이며 `tests/168a` 가 그 사실을 고정한다.
새 라우트에 적용할 때는 `enforceRateLimit(request, "<정책 이름>")` 한 줄을 핸들러 앞에 두고
`RATE_LIMIT_POLICIES` 에 정책을 추가하면 된다.

### 1.7 보안 헤더 · Cache-Control · ETag (`cache-headers.ts`)

- `SECURITY_HEADERS` — `X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` ·
  `X-Frame-Options: DENY` · `Permissions-Policy: camera=(), microphone=(), geolocation=()` ·
  `X-DNS-Prefetch-Control: off`.
- `withSecurityHeaders(headers)` — `mergeHeaderRecords` 로 보안 헤더 + 호출자 헤더를 합친다.
  헤더 이름은 대소문자 무시로 합치고(같은 이름은 호출자 값이 이김), 먼저 나온 표기를 유지한다.
- `buildCacheControl({ visibility, maxAge, sMaxAge, staleWhileRevalidate, immutable })` —
  예: `public, max-age=60, s-maxage=300, stale-while-revalidate=30, immutable`. 기본은 `public, max-age=0`.
- `NO_STORE_CACHE_CONTROL = "no-store"` · `NO_STORE_HEADERS` — 개인·쓰기 응답 기본값.
- `computeEtag(payload)` — 본문 SHA-256 의 base64url 27자 강한 ETag(`"..."`, 29자).
- `ifNoneMatchMatches(header, etag)` — 쉼표 목록 · `*` · 약한 비교(`W/` 제거) 허용.
- `evaluateConditional(request, payload, { cacheControl?, etag?, extra? })` — `If-None-Match` 가 맞으면
  `status: 304 · notModified: true` 와 빈 본문용 헤더(ETag·Cache-Control·보안 헤더), 아니면 `200`.
- `apiHeaders({ cacheControl?, etag?, extra? })` — 일반 JSON 응답용 헤더 묶음(기본 no-store).

### 1.8 검증

- `npx tsc --noEmit` (Node 22.14 · nextjs-app `npm ci` 후) → **exit 0**.
- `tests/168a/test_168a_api_guards.py` — 정적 계약 + Node 런타임 실측(§5).

---

## 2. [P0] 0건 검색어 자동 클러스터링 & `missions` 시트 draft 우선순위 스코어러

### 2.1 산출 파일

| 구분 | 경로 |
|---|---|
| 클러스터링·draft 스코어러 | `scripts/cluster_zero_queries.py` |
| 계약·CLI 테스트 | `tests/168a/test_168a_zero_query_clusters.py` |
| 표본 입력 | `tests/168a/fixtures/zero_queries_sample.json` |

### 2.2 입력 (`--input`, `--format auto|json|csv`)

운영 SQL 결과(`section,row_no,data`) · `{rows|data|items|top20|...: [...]}` · 행 배열을 모두 받는다.
행에서 읽는 필드(이름 별칭):

- 검색어 `query_norm` · `query_safe` · `query` · `term` · `search_term` · `keyword` · `term_key` · `q`
- 건수 `zero_results` · `zero_count` · `zero_result_count` · `zeros` · `empty_count` · `empty` · `count` · `n` · `hits` · `searches` (없으면 1)
- 보조 `hub` · `hub_slug` · `game_slug` · `game` (한국어 게임명 → 허브 slug 매핑표 `HUB_ALIASES`)

### 2.3 병합 규칙 (띄어쓰기 · 초성 · 유사어)

정규화는 `search.js`·129-A 와 같은 규칙 — 소문자 · NFKC · 자모 복원 · 구두점→공백 · 공백 1칸.
유니온-파인드로 아래 관계를 합친다.

| 규칙 | 예 | 판정 |
|---|---|---|
| spacing | `첫 신호` ↔ `첫신호`, `보석 건틀릿` ↔ `보석건틀릿` | 공백 제거형(`squish`)이 같음 |
| choseong | `ㅅㄱㅌ` ↔ `시계탑` | 초성만으로 이뤄진 검색어 == 다른 검색어의 초성열 |
| choseong(토막) | `ㅅㄱㅌ 공략` ↔ `시계탑 공략` | 토막 수가 같고 초성 토막이 맞음 |
| fuzzy(오타) | `시게탑` ↔ `시계탑`, `실바팰리스 쿠폰` ↔ `실버팰리스 쿠폰` | 같은 길이 · 첫 초성 같음 · 편집거리 ≤ 3~5자 1 / 6자 이상 2 |
| fuzzy(접두) | `포켓몬챔피언` ↔ `포켓몬챔피언스` | 길이 차 1 · 짧은 쪽 4자 이상 접두 |
| synonym | `--synonyms` JSON 묶음 | `{"groups": [["a","b"]]}` 또는 `{"a": ["b"]}` |

### 2.4 점수 · 순위

- 클러스터 수요 `total` = 변형별 건수 합. 동률 → 변형 수 많은 쪽 → 대표어 사전순.
- 대표어 = 클러스터 안 건수 최다(동률: 표시어 짧은 쪽 → 사전순).
- 상위 `--top`(기본 20, 최대 20) 개만 TOP N · draft 로 낸다. 각 클러스터에 `rank` 1..N.

### 2.5 PII 가드 — 74개 명명 패턴

- `scripts/search_pii_guard.py` 기본 8패턴 + 이 파일의 확장 66패턴 = **74개**(`PII_PATTERN_COUNT`).
- 범주(74): email 4 · phone 11 · 신원(주민 rrn 1·외국인 1·면허/번호 2·여권 1·운전면허 1·SSN 1·사업자 1) 8 ·
  card 6 · account 4 · long_id 1 · url 4 · url_token 4 · ip 5 · mac 1 · api_key 10 · secret 2 ·
  password 4 · birthdate 6 · vehicle 1 · address 1 · wallet 2.
- 검사는 **80자 절단 전 원문 전체**에 NFKC 사본으로 한다(날짜 `YYYY-MM-DD` 는 전화 검사에서만 제거).
- 걸린 검색어는 클러스터·draft 어디에도 넣지 않는다 — 종류별·패턴별 **건수만** 리포트에 남긴다.
- 과차단 0 확인: 149-A 안전 검색어 목록(`op.gg` · `버전 1.0.0` · `2026-12-25` · `증바람 ㅈㅂㄹ` 등)과
  `ㅅㄱㅌ` · `첫 신호` · `op.gg 가이드` 가 통과한다. `op.gg` 같은 안전 게임 도메인만 url 패턴에서 뺀다.

### 2.6 `missions` 10열 draft TSV

열 순서는 `scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 가 단일 출처다(헤더 1줄 포함 · 탭 구분 ·
따옴표 이스케이프는 RFC 4180).

```
status	slug	title	aliases	next_action	location_or_requirement	steps	game_version	verified_at	source_url
```

- `status` 는 언제나 `draft`(자동 공개 없음).
- `slug` = `zero-cluster-<hub|q>-<sha1(term_key)[:8]>` · `^[a-z0-9]+(-[a-z0-9]+)*$` · 중복 금지 ·
  `--existing-slugs` 로 이미 시트에 있는 slug 는 건너뛴다.
- `title` = `"<대표 검색어> 가이드"` · `aliases` = 병합된 변형(대표 제외 · 최대 10 · `|` 구분).
- `next_action`·`location_or_requirement`·`steps` 는 **검토 안내 문구뿐**(가짜 수치·날짜·버전 0).
  `game_version` 은 `미정`, `source_url` 은 빈 셀, `verified_at` 은 초안 생성일(KST · `--as-of`).
- 출력은 `validate_missions_sheet.to_sheet_row` → `from_sheet_row` → `validate_row` 왕복을 통과해야 한다
  (`check_guardrails` · `--strict`).

### 2.7 CLI

```
python3 scripts/cluster_zero_queries.py \
    --input zero_results.json \
    --out-json reports/168a-zero-clusters.json \
    --out-tsv reports/168a-missions-drafts.tsv \
    --out-md reports/168a-zero-clusters.md \
    --top 20 --as-of 2026-12-27T18:00:00+09:00 --strict
```

- 옵션: `--input`(필수) · `--format auto|json|csv` · `--top 1..20` · `--out-json` · `--out-tsv` · `--out-md` ·
  `--as-of` · `--synonyms` · `--existing-slugs` · `--strict`.
- 종료 코드: 0 성공 · 1 가드레일 위반(`--strict`) · 2 입력·인자 오류.
- 리포트 JSON: `schema_version` · `kind: nexa-zero-query-clusters` · `input` · `pii` · `normalization` ·
  `clusters` · `top[]` · `drafts[]` · `guardrails{ok,problems,columns,auto_publish:false}`.

### 2.8 표본 실측 (`tests/168a/fixtures/zero_queries_sample.json`)

- 행 24 → 용어 19 → 클러스터 10 · TOP 10 · draft 10 · PII 차단 3(email·phone·birthdate / 이벤트 15) · 가드레일 OK.
- 1위 **시계탑** total 9 (시계탑 5 · ㅅㄱㅌ 2 choseong · 시게탑 1 fuzzy · 시계 탑 1 spacing, hub `silver-palace`).
- `첫 신호`+`첫신호`=7 · `포켓몬챔피언`+`포켓몬챔피언스`=6(fuzzy) · `ㅅㄱㅌ 공략`+`시계탑 공략`=3(choseong 토막).
- `원신`(6)과 `원신 쿠폰`(3)은 별개 클러스터, `op.gg`(2)는 PII 차단 없이 통과.

### 2.9 한계

- 실제 라이브 0건 검색어 원문은 아직 수집 전 — 표본 입력으로만 검증했다.
- fuzzy 병합은 오타를 전제한 규칙이다(길이 3~5 편집거리 1 · 6+ 2 · 접두 길이 차 1). 사전에 없는 동의어는
  `--synonyms` 로만 합친다.

---

## 3. [P1] 정적 데이터 번들 매니페스트 (`scripts/build_data_manifest.py`)

### 3.1 스캔 · 엔트리

- 스캔 루트(기본 `dist/data`) 아래 **모든 `*.json`**(재귀 · 경로 사전순). 루트의 `manifest.json` 자신만 제외.
- 엔트리 필드:

| 필드 | 내용 |
|---|---|
| `path` | 스캔 루트 기준 상대 경로(posix) |
| `sha256` | 파일 바이트 SHA-256 64-hex |
| `bytes` | 바이트 크기 |
| `updated` | 최종 갱신일 `YYYY-MM-DD` |
| `updated_source` | `content:<키>` → `git` → `mtime` |
| `schema_version` | 내용의 `schema_version`/`schemaVersion` (없으면 `null`) |

- 최상위: `schema_version: "1.0"` · `kind: "nexa-data-manifest"` · `generated_at` · `generator` ·
  `algorithm: "sha256"` · `count` · `total_bytes` · `files[]`.
- **최종 갱신일 우선순위**: ① 내용의 날짜 필드(`generated_at` → `updated_at` → `updated` → `as_of` →
  `data_checked` → `verified_at` → … → `date`) ② git 마지막 커밋 날짜(`data/<rel>`) ③ 파일 mtime(UTC).
- JSON 파싱 실패는 `ValueError`(CLI exit 2) — 손상 데이터를 매니페스트에 넣지 않는다.

### 3.2 `--check` 모드

현재 파일과 `manifest.json` 을 대조해 아래를 오류로 돌려준다(전부 0건이면 exit 0).

- 매니페스트 없음 · JSON 파싱 실패 · `kind`/`schema_version` 불일치
- `files` 항목 누락(path·sha256·bytes) · path 중복
- **미등재 JSON**(디스크에는 있는데 매니페스트에 없음) · **사라진 파일**(매니페스트에만 있음)
- **변경됨**(sha256 또는 bytes 불일치) · `count`/`total_bytes` 불일치

### 3.3 CLI

```
python3 scripts/build_data_manifest.py                       # dist/data/manifest.json 생성
python3 scripts/build_data_manifest.py --check               # 대조 (0 일치 · 1 불일치)
python3 scripts/build_data_manifest.py --out-dir /tmp/data --as-of 2026-12-27T18:00:00+09:00
python3 scripts/build_data_manifest.py --check --json
```

- 옵션: `--out-dir`(기본 `dist/data`) · `--manifest`(기본 `<out-dir>/manifest.json`) · `--check` ·
  `--as-of` · `--no-git` · `--json`.
- 종료 코드: 0 생성 성공/대조 일치 · 1 `--check` 불일치 · 2 입력·스캔 오류.
- 기준 `source` 빌드 실측: `dist/data` JSON **7개 · 320,788 bytes** → `manifest.json` 생성 · `--check` OK.

### 3.4 `scripts/build.py` 1줄 배선 가이드 (이번 트랙에서는 수정하지 않음)

이 트랙은 PR #302(164-A)와의 충돌을 피하려고 `scripts/build.py` 를 수정하지 않는다.
병합 후 배선하려면 `scripts/build.py` 의 `main()` 에서 `generated = site.build_generated_data()`
바로 다음 줄(기준 `source` 7493행 뒤)에 아래 **1줄**을 넣으면 된다
(`build.py` 가 이미 `scripts/` 를 `sys.path` 에 넣으므로 import 가 된다).

```python
    import build_data_manifest; build_data_manifest.write_manifest()  # 168-A: dist/data/manifest.json
```

- 그 줄은 `dist/data/**` 를 모두 만든 뒤(복사 6종 + 생성 데이터) 실행되므로 최신 JSON 전체를 담는다.
- `build.py` 에서 호출 가능한 진입점은 `build_data_manifest.write_manifest(data_dir=ROOT/"dist"/"data")`
  (생성만; `--check` 는 CI·수동에서 `python3 scripts/build_data_manifest.py --check` 로 따로 돌린다).
- `dist/**` 는 커밋하지 않는다 — `manifest.json` 도 빌드 산출물이다.

---

## 4. 운영 한계 · 미검증

- **레이트 리밋 저장소는 인스턴스 메모리**다. 서버리스 인스턴스가 여러 개면 인스턴스마다 따로 센다 —
  전역 제한이 필요하면 Redis/DB 같은 공유 저장소로 `SlidingWindowLimiter` 를 교체한다(인터페이스 유지).
- **프록시 신뢰 경계**: `x-forwarded-for` 첫 값은 신뢰하는 프록시(플랫폼 엣지)가 덮어쓴다는 전제다.
  자체 프록시가 없는 배포에서는 클라이언트가 헤더를 위조할 수 있으므로 `x-real-ip`·플랫폼 헤더
  (예: `cf-connecting-ip`)를 우선한다는 점을 배포 설정에서 확인해야 한다.
- **HTTP E2E 미실행**: Next.js 서버를 띄워 실제 429 응답을 받아 보는 E2E 는 하지 않았다.
  `npx tsc --noEmit` 통과 + 유틸 Node 런타임 실측 + 라우트 정적 배선 검사까지가 이 트랙의 범위다.
- 클러스터링은 합성 표본(fixture)만 실측 — 실제 트래픽 0건 원문 미수집.
- `build.py` 배선(§3.4)은 하지 않았다(문서만).

---

## 5. 검증 결과

(아래 값은 이 브랜치 HEAD 에서 로컬 실행한 결과다 — PR 본문·Issue #32 댓글과 같은 값.)

- `pytest tests/168a/` → **67 passed** (API 가드 14 · 클러스터·draft 36 · 매니페스트 17).
  Node 런타임 실측 **68 체크 통과**(Node 22.14 `--experimental-strip-types`) · Node 가 없는 환경은 자동 skip.
- `python3 scripts/build.py --clean` → exit 0 · `python3 scripts/check_build.py` → **오류 0 · 경고 0**
  (콘텐츠 페이지 123개 · HTML 162개).
- `python3 tests/run_js_tests.py` → 모든 스크립트 동작 확인.
- `npx tsc --noEmit` (nextjs-app · Node 22.14 · `npm ci` 후) → exit 0.
- `python3 scripts/build_data_manifest.py` → `dist/data/manifest.json` 7개 JSON · 320,788 bytes ·
  `python3 scripts/build_data_manifest.py --check` → OK (exit 0).
- 관련 기존 테스트 `pytest tests/149a tests/147a tests/144a tests/150a tests/148a tests/116a tests/122c tests/146a`
  → 310 passed · 1 failed. 실패 1건은 기준선에 원래 있던 `tests/147a` `hub.ananta.card`
  (PR #295 가 해소하는 기준선 결함 — 이 PR 무관).
- `dist/**` 는 로컬 빌드 후 되돌려 커밋하지 않았습니다.
