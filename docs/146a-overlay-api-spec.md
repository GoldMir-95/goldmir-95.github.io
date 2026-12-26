# 146-A 오버레이 경량 JSON API · 패치 델타 피드 스펙

인게임 초경량 오버레이(146-B)가 최소 네트워크 비용으로 소비하는 **게임별 경량 JSON 엔드포인트**와
**패치/핫픽스 변경 델타 피드**의 계약입니다. 이 문서의 값은 2026-12-26 `source`(`7fa6f39`) 기준
실측값이며, `python3 -m pytest tests/146a/ -v` 가 매번 다시 검증합니다.

## 1. 산출물 한눈에 보기

| 파일 | 역할 |
| --- | --- |
| `overlay-app/api/patch-feed-spec.json` | 패치/핫픽스 **변경 델타 피드** JSON 스펙(JSON Schema 2020-12) + 번들 봉투 정의 + 예시 |
| `scripts/build_overlay_bundle.py` | 원천 데이터 → 게임별 경량 JSON 번들 **결정론적 빌더** (크기 계약·ETag·`--check`) |
| `overlay-app/api/generated/{tft,lol,silver-palace}.json` | 빌더가 생성한 **실제 번들 3종** (응답 크기 `< 50KB` 실측 통과) |
| `nextjs-app/src/lib/overlay.ts` | 공용 상수(`50 * 1024`, `Cache-Control`, `ttl_sec`, 지원 게임) + `If-None-Match` 평가 순수 함수 |
| `nextjs-app/src/app/api/overlay/v1/[game]/route.ts` | Next.js App Router **경량 API 라우트 초안** (`GET /api/overlay/v1/{game}`) |
| `tests/146a/test_146a_overlay_api.py` | 크기·ETag·304·404·스펙 무결성·원천 데이터 정합성 회귀 테스트 |
| `docs/146a-overlay-api-spec.md` | 이 문서 |

> 범위 밖(수정하지 않음): `site/**`, `data/**`, `scripts/build.py`, `CHANGELOG.md`, `HANDOFF.md`,
> `dist/**`, `overlay-app/ui/**`(146-B), `nextjs-app/src/components/**`·`page.tsx`(146-B).
> 병합·운영 배포는 하지 않습니다(Draft PR만).

## 2. 엔드포인트 계약 — `GET /api/overlay/v1/{game}`

### 2.1 지원 게임

| `game` | 패치 버전 | 기준 시각(`updated_at`) | 번들 비압축 | 번들 gzip | 데이터 요약 |
| --- | --- | --- | ---: | ---: | --- |
| `tft` | 19.2 (증강 19.1, DDragon 16.24.1) | 2026-12-26T15:08:02+09:00 | 33,776 B | 8,674 B | 덱 11 · 시너지/유닛/아이템, 재료 8 · 완성템 36, 증강 20 |
| `lol` | 26.24 (DDragon 16.24.1) | 2026-12-15T00:00:00+09:00 | 33,090 B | 7,608 B | 증강 도감 83종(3택 비교기), 대표 챔피언 24명 추천 점수 |
| `silver-palace` | 1.0 | 2026-12-15T00:00:00+09:00 | 31,380 B | 10,533 B | 공개 임무 52개(초성 검색 1줄 답변), 로스터 20명, 보스 속성 13, 확정 수치 |

- 위 세 슬러그 외의 값은 **`404`**(`{"error":"unsupported_game","supported_games":[...]}`)입니다. 대소문자를 구분합니다(`TFT` → 404).
- **응답 크기 계약: `< 50KB` (51,200 bytes)** — 비압축과 gzip 모두. 라우트는 직렬화 바이트가 `51,200` 이상이면 `500`
  (`overlay_bundle_too_large`)을 반환하고, 빌더는 한도 이상이면 파일을 쓰지 않고 실패합니다.
  현재 최대값은 33,776 B 로 한도의 66.0% 입니다.

### 2.2 상태 코드·헤더

| 상황 | 상태 | 본문 | 헤더 |
| --- | --- | --- | --- |
| 정상 | `200` | 게임 번들 JSON | `Content-Type: application/json; charset=utf-8` · `ETag: "sha256-<64 hex>"` · `Cache-Control: public, max-age=60, stale-while-revalidate=300` · `Content-Length` · `X-Overlay-Bytes` · `X-Content-Type-Options: nosniff` |
| `If-None-Match` 일치 | `304` | 없음(빈 본문) | `ETag` · `Cache-Control` (동일) |
| 미지원 게임 | `404` | `{"error":"unsupported_game","supported_games":[...]}` | `Cache-Control: no-store` |
| 번들이 50KB 이상 | `500` | `{"error":"overlay_bundle_too_large","bytes":...,"max_bytes":51200}` | `Cache-Control: no-store` |

### 2.3 `If-None-Match` / 304 규칙 (`nextjs-app/src/lib/overlay.ts`)

RFC 9110 §13.1.2 의 GET 약한 비교를 따릅니다.

- 헤더가 없거나 빈 문자열이면 → `200`.
- 헤더 값이 `*` 이면 → `304`.
- 쉼표로 나열된 태그(`"a", "b"`) 중 하나라도 현재 ETag 와 같으면 → `304`.
- `W/` 접두사는 무시합니다(`W/"sha256-…"` 도 일치).
- 앞뒤 공백은 무시합니다. 다른 게임의 ETag 는 일치하지 않습니다(게임별 본문이 달라 ETag 가 모두 다름).

### 2.4 번들 봉투(envelope)

`overlay-app/api/generated/{game}.json` 이자 `200` 응답 본문입니다. 키는 정렬·공백 없음(정규 JSON)으로 직렬화하며
파일 끝에 개행 1바이트가 붙습니다.

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `schema_version` | string (`"1.0"`) | 오버레이 피드 스펙 버전 |
| `game_slug` | enum(`tft`·`lol`·`silver-palace`) | 게임 슬러그 |
| `patch_version` | string | 패치/게임 버전 |
| `updated_at` | string(RFC 3339) | 원천 데이터 기준 시각(빌드 시각 아님) |
| `ttl_sec` | integer (`60`) | 클라이언트 로컬 캐시 TTL(초) |
| `etag` | string `"sha256-<64 hex>"` | HTTP `ETag` 헤더와 같은 값 |
| `checksum` | string `sha256:<64 hex>` | 본문 무결성 해시 |
| `data` | object | 게임별 경량 데이터(아래 3장) |

**ETag·checksum 규칙** — `etag`·`checksum` 두 필드를 뺀 봉투를 정규 JSON
(`json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))`, UTF-8)으로 직렬화한 SHA-256 입니다.

```
digest   = sha256( canonical_json(envelope without etag, checksum) )
etag     = "\"sha256-" + digest + "\""     (JSON 문자열에서는 따옴표 포함)
checksum = "sha256:" + digest
```

빌드 시각·랜덤 값이 없으므로 같은 입력이면 언제 다시 빌드해도 바이트 단위로 같은 파일이 나옵니다.

### 2.5 게임별 `data` 구성

- **`tft`** — `data/tft/meta.json` + 허브 `site/extra/tft/index.html#tft-data`
  - `patch`: `{current, augment, ddragon, meta_checked}`
  - `components[8]`: `{key, name, stat, icon}` — 재료 아이템 피벗용
  - `items[36]`: `{name, a, b, icon, effect, why}` — `a`·`b` 는 조합 재료 키(재료 2개 조합 피벗)
  - `decks[11]`: `{id, name, tier, tempo, carry, traits[{name,short,count,icon}], units[{name,cost,star,items[]}], stats}`
  - `augments[20]`: `{name, grade, tier, effect, fit, why}`
- **`lol`** — 허브 `site/extra/lol/index.html#lol-data`
  - `patch`, `version`, `checked_at`, `editorial`
  - `augments[83]`: `{name, grade, tier, pick, cat, effect, aliases(≤4), why, when, active}` — 3택 비교기
  - `champions[24]`: `{id, name, role, tier, nerf, bestAug, augScores, augWhy, positions}`
- **`silver-palace`** — `data/game-data/silver-palace/*.json`
  - `game_version`, `checked_at`, `missions_verified_at`, `sources`
  - `missions[52]` (`status == "published"` 만): `{slug, title, category, aliases(≤8), next_action, location, game_version}`
  - `characters[20]`: `{id, name, en, rarity, attr, role, roleLabel, job, sub, obtain, obtainLabel}`
  - `boss_resist[13]`, `facts`(확정 수치), `sources`

## 3. 패치/핫픽스 변경 델타 피드 스펙 — `overlay-app/api/patch-feed-spec.json`

폴링 또는 웹훅 푸시로 "무엇이 바뀌었는지"만 받는 피드입니다. JSON Schema draft 2020-12 이며
`additionalProperties: false`, 필수 8필드는 다음과 같습니다.

| 필드 | 설명 |
| --- | --- |
| `schema_version` | `"1.0"` 고정 |
| `game_slug` | `tft`·`lol`·`silver-palace` |
| `patch_version` | 이 델타가 속한 패치/핫픽스 버전 |
| `updated_at` | RFC 3339 기준 시각 |
| `etag` | `"sha256-<64 hex>"` — `If-None-Match` 에 그대로 보내면 변경 없을 때 `304` |
| `delta_items` | 변경 항목 배열(≤200). 비면 변경 없음(하트비트) |
| `ttl_sec` | `60` 고정(HTTP `max-age=60` 과 동일) |
| `checksum` | `sha256:<64 hex>` — `etag`·`checksum` 제외 본문 정규 JSON 해시 |

`delta_items[]` 항목(`$defs.deltaItem`)은 `id`, `entity`(`deck`·`item`·`augment`·`mission`·`character`·`boss`·`fact`),
`change`(`added`·`updated`·`removed`), `version`, `summary`(≤200자) 5개 필수입니다.
`removed` 는 클라이언트 캐시에서 해당 `id` 를 지우라는 뜻입니다.

스펙 파일에는 검증된 `examples[0]` (TFT 19.2 덱·아이템 델타 2건)과 운영 계약 메타(`x-nexa`: 엔드포인트,
지원 게임, `max_response_bytes=51200`, `cache_control`, `ttl_sec`, 상태 코드)가 들어 있으며,
`$defs.bundleEnvelope` 가 2.4장의 번들 봉투를 정의합니다. 테스트가 예시의 `etag`/`checksum` 재계산과
1글자 변조 탐지까지 확인합니다.

## 4. 빌더 — `scripts/build_overlay_bundle.py`

```bash
python3 scripts/build_overlay_bundle.py                 # 기본 출력 overlay-app/api/generated/
python3 scripts/build_overlay_bundle.py --out-dir DIR   # 다른 폴더에 생성
python3 scripts/build_overlay_bundle.py --check         # 저장된 번들이 최신인지(불일치 시 exit 1)
python3 scripts/build_overlay_bundle.py --json          # 크기·ETag 요약 JSON
python3 scripts/build_overlay_bundle.py --max-bytes 1000  # 한도 초과 시 exit 1, 파일 미기록
```

- 표준 라이브러리만 사용(Python 3.12). 입력은 읽기만 하며 기존 파일을 수정하지 않습니다.
- gzip 크기는 `gzip.compress(raw, compresslevel=9, mtime=0)` 실측입니다(결정론).
- 종료 코드: `0` 성공, `1` 입력 누락·크기 초과·`--check` 불일치.
- 데이터가 바뀌면(예: `data/tft/meta.json` 갱신) 빌더를 다시 돌려 `overlay-app/api/generated/*.json` 을
  같은 커밋에서 갱신합니다. `--check` 로 CI/리뷰에서 드리프트를 잡을 수 있습니다.

## 5. Next.js 라우트 통합 메모

- `nextjs-app/` 디렉터리는 이 브랜치 기준 `source` 에 아직 없어 **신규 파일만** 추가했습니다
  (`package.json`·`tsconfig.json` 등은 다른 트랙 소유라 만들지 않았습니다).
- `route.ts` 는 `overlay-app/api/generated/*.json` 을 **정적 JSON import** 합니다. `tsconfig.json` 에
  `resolveJsonModule: true` 가 필요합니다(Next.js 기본 템플릿 포함). 배포 번들에 JSON 이 인라인되어
  서버리스 파일시스템 의존이 없습니다.
- `nextjs-app/` 이 저장소 루트의 하위 폴더라 `overlay-app/` 이 Next 프로젝트 루트 밖에 있습니다.
  Monorepo 루트에서 실행할 때는 `next.config.*` 의 `outputFileTracingRoot`(Turbopack 사용 시 `turbopack.root`)를
  저장소 루트로 두어야 합니다. `nextjs-app/` 을 독립 프로젝트로 빌드할 때는 `overlay-app/api/generated` 를
  같은 경로에 두거나 `scripts/build_overlay_bundle.py --out-dir` 로 해당 경로에 생성하면 됩니다.
  (원천 번들은 한 곳 `overlay-app/api/generated/` 에만 두고 복제하지 않습니다.)
- `runtime = "nodejs"`, `dynamic = "force-dynamic"` — `If-None-Match` 를 요청마다 읽습니다.
  캐시 정책은 응답 헤더(`Cache-Control: public, max-age=60, stale-while-revalidate=300`)로 지정합니다.
- Next 15 의 `context.params` 가 `Promise` 이므로 `await context.params` 로 읽습니다(Next 14 에서도 동작).
- `overlay-app/api/patch-feed-spec.json` 은 웹훅/폴링 피드의 소비자(오버레이 앱)와 서버 구현이 함께 쓰는
  스펙이며, 실제 푸시 엔드포인트·시그니처 검증은 후속 범위입니다.

## 6. 검증

```bash
python3 scripts/build_overlay_bundle.py --check
python3 -m pytest tests/146a/ -v
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 -W error tests/run_js_tests.py
```

`tests/146a/test_146a_overlay_api.py` 가 확인하는 것:

1. 3개 게임 번들 비압축·gzip `< 50KB` 실측, 빌더 재실행 바이트 동일(결정론), `--check` 드리프트 탐지, 한도 초과 시 미기록.
2. 봉투 키·타입·`updated_at` RFC 3339·ETag/checksum 재계산 일치·게임별 ETag 고유.
3. 원천 데이터 일치(TFT 덱 11·재료 8·완성템 36·증강 20 / LoL 증강 83·챔피언 24 / 실버 팰리스 공개 임무 52·로스터 20, draft 제외).
4. `patch-feed-spec.json` 필수 8필드·`deltaItem`·예시 유효성·변조 탐지·`x-nexa` 계약 = 라우트 상수.
5. `overlay.ts` 순수 함수를 quickjs 로 실제 실행한 `If-None-Match` 평가(없음·정확·약한 `W/`·목록·`*`·불일치)
   및 `isOverlayGame`(대소문자·미지원 404 대상).
6. `route.ts` 계약 정적 검사(번들 import, 404, 304 빈 본문, ETag/Cache-Control, 50KB 가드, Next 15 params).
7. `docs/146a-overlay-api-spec.md` 핵심 계약 문구 존재.

### 실측 결과 (2026-12-26, `source` `7fa6f39` 기준)

| 게임 | raw bytes | gzip bytes | 한도 대비 | ETag |
| --- | ---: | ---: | ---: | --- |
| `tft` | 33,776 | 8,674 | 66.0% | `"sha256-ca4e72de03c7b6e010214227ebf9ea26b598749529aa73db8e2913e0464b9a58"` |
| `lol` | 33,090 | 7,608 | 64.6% | `"sha256-085e4371dc51ddc6e2fb40f674e6580e9797022543f51ce2d740cdedfa13cb77"` |
| `silver-palace` | 31,380 | 10,533 | 61.3% | `"sha256-55a3f0abf7074fe16aee6c54a75b4eba784e374003a180992c807c03670631c5"` |

## 7. 남은 일 / 후속

- Next.js 실제 툴체인(`next build`·`tsc`)은 이 브랜치에 `nextjs-app` 패키지가 없어 실행하지 못했습니다 —
  Next.js 이관 패키지(141-A 등)에 이 라우트를 얹는 시점에 타입체크가 필요합니다.
- 패치/핫픽스 **푸시(웹훅) 서버**와 이전 스냅샷 대비 `delta_items` 자동 산출, 서명 검증은 후속 작업입니다.
- 146-B 오버레이 UI(`overlay-app/ui/**`)의 실데이터 연결과 146-C 성능 기준선(< 50KB 페이로드 예산)이 이 번들을 소비합니다.
- 병합·운영 배포는 별도 승인 전까지 보류합니다.
