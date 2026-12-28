# 195-A — Vercel 통합검색 `8개 소스 missing` 근본 수리

- 작업: NEXA `195-A` (195차 마스터 지시서 · 2026-12-28 19:27 KST) · GitHub Issue #32 · **Draft PR** (base `source`, 기준 `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`)
- 브랜치: `feat/195a-vercel-unified-search-fix`
- 상태: **Draft — 병합·운영 배포·PR close 없음.** 비밀값 0건 · `site/**` · `data/**` · `scripts/build.py` · `nextjs-app/src/app/**/page.tsx` · `nextjs-app/src/components/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` 무수정.
- 허용 범위만 수정: `nextjs-app/package.json` · `nextjs-app/scripts/sync-search-data.mjs`(신규) · `nextjs-app/src/lib/unified-search.ts` · `nextjs-app/next.config.ts` · `nextjs-app/.gitignore` · `tests/195a/**` · `docs/195a-*`.

---

## 1. 원인 (실서버 실측 근거)

- Vercel 프로덕션 `https://goldmir-95-github-io.vercel.app` 은 **Root Directory 가 `nextjs-app/`** 이다.
- `GET /api/search/unified?q=ㅅㄱㅌ` (PR #344 · 191-A 실측, 2026-12-28)는 HTTP 200 이지만 **8개 소스 전부 `status: "missing"` · 0건**이었다.
- `nextjs-app/src/lib/unified-search.ts` 의 로더는 `NEXA_DATA_DIR` → `cwd/data` → `cwd/../data` 만 후보로 두었는데,
  Vercel 서버리스 함수 번들에는 저장소 상위 `../data/**` 가 포함되지 않는다(함수는 `nextjs-app/` 프로젝트의 추적 파일만 가진다).
  `outputFileTracingIncludes` 도 없어서 `data/**` 파일이 트레이스에 하나도 잡히지 않았다.
- 로컬 `npm run start`(cwd=`nextjs-app`)에서는 `../data` 가 실제로 있어 문제가 재현되지 않았고, 로컬 `next build` 트레이스(route.js.nft.json 112개 파일)에도 `.generated-search-data/**` 나 `../data/**` 가 없었다.

## 2. 변경 사항

### 2.1 `nextjs-app/scripts/sync-search-data.mjs` (신규) + `package.json` `prebuild`

- 빌드 직전(`prebuild`)에 `unified-search.ts` `UNIFIED_DATA_FILES` 8개 **경량 JSON 만** `../data/**` 에서 `nextjs-app/.generated-search-data/` 로 복사한다(전체 `data/**` 아님 · 합계 약 440KB).
- 대상 8개는 `data/` 기준 상대 경로를 그대로 유지한다.

| 구분 | 파일 (`data/` 기준) | 원본에 없을 때 |
|---|---|---|
| 필수 6 | `game-data/silver-palace/missions.json` · `game-data/silver-palace/characters.json` · `lol/solo-snapshot.json` · `tft/meta.json` · `generated/home-alerts-banner.json` · `tool-pages.json` | **빌드 실패(exit 1)** — 조용한 0건 회귀 방지 |
| 선택 2 | `game-data/silver-palace/attributes.json` · `lol/duo-synergy.json` | 실패시키지 않고 `skipped` 에 **정직하게 기록** |

- `lol/duo-synergy.json` 은 기준 `source` 에 없는 미병합 파일이라 실제 실행 결과 `skip 1(lol/duo-synergy.json)` 로 기록된다(런타임 `lol-duos` 는 `missing` · 0건으로 정직하게 유지).
- 매 실행마다 대상 디렉터리를 비우고 다시 복사하며, `manifest.json`(파일별 `bytes` · `sha256` · `skipped` · `errors`, 절대경로 없음)을 남긴다.
- 원본 `../data` 가 없는 빌드 컨텍스트에서는 **이미 필수 6개가 갖춰진 복사본이 있을 때만** 재사용하고, 아니면 `source_data_missing` 오류로 실패한다(원인 메시지 · 확인한 후보 경로 출력). 원본 `data/**` 는 읽기 전용이다.
- `package.json`: `"prebuild": "node scripts/sync-search-data.mjs"` · `"predev"` · `"sync:search-data"` 추가, `"build": "next build"` 유지.
- `nextjs-app/.gitignore`: `.generated-search-data/` 추가(빌드 산출물 — 커밋하지 않는다 · 원본은 `data/**` 하나만 둔다).

### 2.2 `nextjs-app/next.config.ts` — `outputFileTracingIncludes`

```ts
outputFileTracingIncludes: {
  "/api/search/unified": ["./.generated-search-data/**/*"],
},
```

- Next.js 문서 기준 이 패턴은 **프로젝트 루트(`nextjs-app`)** 기준으로 해석된다. `outputFileTracingRoot: path.join(__dirname, "..")`(저장소 루트)는 기존 오버레이 import 호환 때문에 유지했다.
- 빌드 후 `.next/server/app/api/search/unified/route.js.nft.json` 실측: **112 → 120개 파일**. 추가된 8개는 아래와 같다(모두 `.generated-search-data/` 내부 · 저장소 루트 기준 `../../../../../../.generated-search-data/...`).

```
.generated-search-data/game-data/silver-palace/attributes.json
.generated-search-data/game-data/silver-palace/characters.json
.generated-search-data/game-data/silver-palace/missions.json
.generated-search-data/generated/home-alerts-banner.json
.generated-search-data/lol/solo-snapshot.json
.generated-search-data/manifest.json
.generated-search-data/tft/meta.json
.generated-search-data/tool-pages.json
```

### 2.3 `nextjs-app/src/lib/unified-search.ts` — 로더 탐색 순서

`resolveUnifiedDataDir` 후보 순서(명시 경로는 기존과 동일하게 그것만 본다):

1. `NEXA_DATA_DIR` (기존)
2. `cwd/.generated-search-data` — 로컬 `npm run start`(cwd=`nextjs-app`)
3. `cwd/nextjs-app/.generated-search-data` — Vercel 함수(cwd=`/var/task`=저장소 루트 미러 · 앱은 `nextjs-app/`)
4. `cwd/data` — 저장소 루트에서 실행할 때(기존)
5. `cwd/../data` — 로컬 개발 `next dev`(cwd=`nextjs-app` · 기존 폴백)

- 기존 마커 검사(`tool-pages.json` 또는 `game-data/silver-palace/missions.json`) · 정직한 `ok/missing/invalid` 상태 · API 계약(보안 헤더 · 분당 30/일당 3000 `429`+`Retry-After` · PII 차단 · 초성 3단계 랭킹 · 결정론 정렬)은 **변경 없음**.
- `route.ts` · `search.ts` · `types.ts` 는 수정하지 않았다.

## 3. Vercel 동작 근거와 배포 후 기대 효과

- **빌드 환경의 `../data` 접근 근거**: 이 프로젝트는 이미 `nextjs-app/src/app/api/overlay/v1/[game]/route.ts` 가 저장소 루트의 `overlay-app/api/generated/*.json` 을 정적 import 하고 있고, Vercel Preview/Production 빌드가 성공해 왔다(PR #344·#345 Vercel ✅). 즉 Vercel 빌드 체크아웃에는 Root Directory 밖 저장소 루트가 존재하며 `prebuild` 의 `../data` → `.generated-search-data/` 복사가 동작한다. **이 PR(#349)의 Vercel Preview 배포도 `Vercel` 상태 success(빌드 완료)** 로, Vercel 실제 빌드 환경에서 `prebuild` → `next build` 가 오류 없이 통과했음을 확인했다(Preview URL 은 Vercel SSO 보호로 302 → 응답 본문 직접 조회는 불가).
- **런타임 번들 경로 근거(@vercel/next 43.0.1 소스 확인)**: 람다 파일 키와 핸들러는 `baseDir`=저장소 루트 기준으로 생성된다(핸들러 `nextjs-app/___next_launcher.cjs`). 그래서 함수 안에서 앱 루트는 `nextjs-app/` 아래에 있고, 추적된 `.generated-search-data/**` 도 함께 들어간다. 로더가 `cwd/.generated-search-data` 와 `cwd/nextjs-app/.generated-search-data` **둘 다** 확인하므로 cwd 가 어느 쪽이어도 찾는다.
- **배포 후 기대 효과**: `8개 소스 전부 missing` 해소 — `/api/search/unified` 응답의 `sources` 는 다음 7개 `ok` + `lol-duos` `missing`(정직한 폴백)이 된다.

| source key | 기대 status | count |
|---|---|---:|
| `silver-palace-missions` | ok | 52 |
| `silver-palace-characters` | ok | 20 |
| `silver-palace-attributes` | ok | 7 |
| `lol-champions` | ok | 173 |
| `lol-duos` | missing(정직) | 0 |
| `tft-decks` | ok | 11 |
| `coupons` | ok | 2 |
| `tools` | ok | 15 |

- `X-Search-Items`: `273` (챔피언 173 · 임무 52 · 캐릭터 20 · 도구 15 · 덱 11 · 쿠폰 2 · 듀오 0).
- Vercel 배포 후 확인 명령:

```bash
curl -s "https://goldmir-95-github-io.vercel.app/api/search/unified?q=%E3%85%85%E3%84%B1%E3%85%8C"   # ㅅㄱㅌ
curl -s "https://goldmir-95-github-io.vercel.app/api/search/unified?q=%E3%84%B9%E3%85%85%E3%85%87"   # ㄹㅅㅇ
curl -s "https://goldmir-95-github-io.vercel.app/api/search/unified?q=%EC%8B%A4%EB%B2%84"             # 실버
```

기대: HTTP 200 · `sources` 7개 `ok` · `X-Search-Items: 273` · `count` 0건 아님(아래 로컬 실측과 동일).

## 4. PR #346 실버 시트 36행 별칭 120개 즉시 반영 안내

- PR #346(193-A · `feat/193a-search-aliases-coupons-seo-ctr`, 아직 열린 Draft)은 **실버 팰리스 `missions` 시트 52행 감사** 결과를 담고 있다: `docs/193a-missions-aliases-patch.tsv` — **36행 × 13열 · 별칭 120개 추가**(예: `constabulary-safe` 에 `비번·암호·패스워드` 등). 이 PR 은 시트에 붙여넣을 TSV 문서만 제공하며 `data/**` 는 수정하지 않는다.
- 이 195-A 수리로 통합검색이 다시 살아나면, **시트에 36행을 반영하는 즉시** 시트 기반 경로(`/sitemap.xml` 의 `/silver-palace/missions/*` 52건 · 임무 상세 페이지 — 시트 캐시 TTL 300초 · ISR 300초)에 별칭이 반영된다.
- 다만 통합검색 엔진(`/api/search/unified`)은 시트가 아니라 **정적 `data/game-data/silver-palace/missions.json`** 을 읽는다. 그래서 120개 별칭이 통합검색 결과에도 반영되려면 같은 별칭이 그 JSON 에 반영된 뒤 Vercel 이 다시 빌드돼야 한다(prebuild 가 매 빌드마다 `../data` 를 새로 복사하므로 `data/**` 가 갱신되면 자동). 이번 PR 은 `data/**` 무수정 원칙에 따라 시트·JSON 을 건드리지 않았다.
- 현재 `data/game-data/silver-palace/missions.json` 은 52행 모두 `aliases` 를 보유(published 52) · 별칭 120개 추가분만 미반영 상태다.

## 5. 로컬 실측 검증 (2026-12-28 · Node v22.14.0)

### 5.1 타입체크 · 빌드 · 트레이스

- `npx tsc --noEmit` → **rc 0**
- `npm run build` → **rc 0** (`prebuild` 자동 실행: `[sync-search-data] 복사 완료 → .generated-search-data · 필수 6/6 · 선택 1/2 · skip 1(lol/duo-synergy.json)`)
- `.next/server/app/api/search/unified/route.js.nft.json`: **112 → 120개 파일** · `.generated-search-data/**` 8개 포함 확인(위 §2.2).

### 5.2 `next start` 실서버 실측 (`/api/search/unified`)

| 확인 | 결과 |
|---|---|
| `q=ㅅㄱㅌ` | **200** · `count 1` · `total 1` · top `lol:champion:Orianna`(오리아나) · `match: chosung_prefix` · `stage 2` · `groups: lol 1` · `took_ms 50.07`(콜드 인덱스 빌드) |
| `q=ㄹㅅㅇ` | **200** · `count 8` · `total 8` · `groups: lol 2 · tft 1 · silver-palace 5` · top `Lucian`(루시안) · `RekSai`(렉사이) · `tft:deck:jhin`(클래식 진) · `took_ms 2.04` |
| `q=실버` | **200** · `count 9` · `total 9` · 전부 `silver-palace` · top `silver-palace:mission:silvernia-movement`(실버니아 이동 — 리프트웨이·코그니토 핀·페가수스) · `took_ms 1.83` |
| `sources` (3쿼리 동일) | `silver-palace-missions ok 52` · `silver-palace-characters ok 20` · `silver-palace-attributes ok 7` · `lol-champions ok 173` · `lol-duos missing 0` · `tft-decks ok 11` · `coupons ok 2` · `tools ok 15` |
| `X-Search-Items` | `273` |
| `X-Search-Took-Ms` | 콜드 46.65~50.07ms(첫 인덱스 빌드) · 웜 1.83~2.04ms |
| 보안 헤더 | `X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` · `X-Frame-Options: SAMEORIGIN` · `Permissions-Policy: camera=(), microphone=(), geolocation=()` · `Content-Security-Policy: default-src 'none'; frame-ancestors 'self'` |
| 레이트 리밋 헤더 | `X-RateLimit-Limit: 30` · `X-RateLimit-Remaining: 29` · `X-RateLimit-Window: 60` |
| PII 차단 | `q=test@example.com` → **400** `{"ok":false,"error":"pii_not_allowed"}` · 응답에 원문 미반환 |
| 429 회귀 | 같은 IP 로 31번째 요청 → **429** `rate_limited`(`reason: rate_limit_minute`) · `Retry-After: 60` |
| 405 | `POST /api/search/unified` → **405** `method_not_allowed` · `Allow: GET` |
| game 필터 · limit | `q=실버&game=silver-palace&limit=3` → 200 · `count 3` · `total 9` · 전부 silver-palace · `q=Ashe&game=lol&limit=2` → `Ashe`(애쉬) · `limit=999` → **400** `invalid_limit` |

- 참고: `cache-control: no-store` 는 기존 `next.config.ts` 의 `/api/:path*` 보안 헤더 오버레이 때문이며 이번 변경 전후 동일하다(라우트 단위 계약은 `tests/175a` 하네스가 검증).

### 5.3 회귀 테스트

- `pytest tests/195a/` — 신규 단위·회귀 테스트(정적 계약 · sync 스크립트 실행 · Node 22 런타임 탐색 순서/실데이터 검색 · 트레이스 계약 · 문서 토큰).
- `pytest tests/175a/` — 기존 175-A 회귀 스위트 통과(엔진 · 라우트 · 알림 007 · PII 80+ 변형).
- `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` · `python3 tests/run_js_tests.py` — 사이트 빌드/검사/JS 테스트 통과(`dist/**` 는 빌드 후 HEAD 복원 · 커밋 금지).

## 6. 한계 · 미검증

- **실제 Vercel 프로덕션 재배포는 이 작업에서 하지 않았다**(Draft PR · 병합·운영 배포 금지). 따라서 "배포 후 8개 소스 missing 해소"는 로컬 `next start` 실측 + `.next` 트레이스 실측 + `@vercel/next` 43.0.1 번들 키 규칙 근거로 검증한 것이며, 실서버 재확인은 병합·배포 후 위 §3 curl 로 해야 한다. PR #349 Vercel Preview 빌드는 success 였지만 Preview URL 이 Vercel SSO(302)로 보호돼 있어 Preview 함수 응답 본문을 직접 조회하지는 못했다.
- `lol/duo-synergy.json` 은 기준 `source` 에 없어 `lol-duos` 는 계속 `missing` · 0건이 정직하다. 파일이 병합되면 다음 빌드의 prebuild 가 자동으로 복사·색인한다.
- `data/**` 가 바뀌어도 Vercel 은 새 빌드(배포) 때만 복사본을 갱신한다(런타임이 저장소 JSON 을 직접 읽지 않음 · 의도된 번들 방식).
- PR #346 의 시트 별칭 120개는 시트 반영분과 정적 JSON 반영분이 서로 다른 경로임을 §4 에 명시했다.
