# 246-A TFT 실시간 메타 — API 계약 v1.1 · 폴백 · 캐시 · Riot API 가이드

> `GET https://tierq-api.vercel.app/api/tft/meta` (Vercel · Node 런타임)
> 정적 폴백 `https://tierq.pages.dev/assets/data/tft/live-meta.json` · `…/assets/data/tft/meta-deltas.json`
> 소비: 뮤즈 `246-B` (`/tft/` 실시간 하이드레이션 · 변동 배지) · 생성: `scripts/refresh_tft_live.py`
> **247-A 갱신**: 계약 **v1.1** — `delta_baseline_date` 추가(하위 호환 100%: v1.0 응답도 유효) + 오늘자 일별 스냅샷 `data/meta-snapshots/tft-YYYY-MM-DD.json` 자동 저장·직전일 기준 자동 선택

## 1. 한눈에

| 구분 | 내용 |
|---|---|
| 계약 스키마 | `schema_version` **"1.1"** — v1.0 필드명·타입 그대로 + `delta_baseline_date` additive. **v1.0 응답도 하위 호환으로 유효**(아래 §2.1) |
| 수집 우선순위 | ① `RIOT_API_KEY` 있으면 공식 Riot TFT API 어댑터 → ② 서버사이드 OP.GG 라이브 수집(타임아웃 6.5초) → ③ 직전 유효 스냅샷 폴백 |
| 캐시 | `Cache-Control: public, s-maxage=1800, stale-while-revalidate=3600` (30분) · 서버 메모리 라이브 TTL 30분 |
| `?fresh=1` | 서버 단기 쿨다운 **5분**이 지난 경우에만 재수집 · 응답은 `no-store`(CDN 캐시 회피) · 쿨다운 중이면 `X-TFT-Fresh-Cooldown-Sec` 로 남은 초 안내 |
| CORS | `GET, OPTIONS` · 정확한 Origin 화이트리스트(`https://tierq.pages.dev` · `https://tierq-api.vercel.app` · 기존 `goldmir-95.github.io`·`goldmir-95-github-io.vercel.app` · `http://localhost:3000`) — 와일드카드 금지, 밖은 ACAO 없음, OPTIONS 는 403 |
| 정직 규칙 | 추측·가짜 수치 **0건**. 미제공 지표는 `null`. 수집 실패 시 `is_live:false`, `stale_fallback:true`, `source` 는 데이터 출처 그대로 |
| 정적 스냅샷 | `source:"static-snapshot"` · `is_live:false` · `stale_fallback:false` (build.py 가 `dist/assets/data/tft/live-meta.json` 로 복사) |
| 자동 갱신 | 3시간 주기 워크플로 패치 `/workspace/work/tierq-246a-tft-live-cron.patch` (`0 */3 * * *`) → `docs/246a-tft-live-cron.workflow.yml` |

## 2. 공통 JSON 응답 계약 (v1.1)

```json
{
  "schema_version": "1.1",
  "source": "opgg-live",
  "is_live": true,
  "stale_fallback": false,
  "is_stale": false,
  "patch": "19.2b",
  "data_dragon_version": "16.24.1",
  "region_tier": "KR/PL+",
  "as_of": "2026-12-31T12:47:48+09:00",
  "as_of_kst": "2026-12-31 12:47 KST",
  "checked_age_min": 0,
  "delta_baseline_date": "2026-12-26",
  "boards": 5507688,
  "tier_counts": { "S": 4, "A": 7 },
  "decks": [
    {
      "id": "qiyana",
      "name_ko": "True Damage 키아나 리롤",
      "tier": "S",
      "prev_tier": "S",
      "avg": 4.12,
      "prev_avg": 4.27,
      "delta_avg": -0.15,
      "delta_rank": 3,
      "games": 358314,
      "pick_rate": 0.0052,
      "top4_rate": 0.578,
      "win_rate": 0.1402,
      "units": ["키아나", "그라가스"],
      "traits": ["True Damage", "무법자"],
      "items": ["정의의 손길", "밤의 끝자락"],
      "confidence": "low",
      "is_new": false,
      "comp_id": "4852cfb894cbd33aa7a0de965c9e15fd"
    }
  ],
  "deltas": [
    { "id": "qiyana", "name_ko": "True Damage 키아나 리롤", "kind": "avg_up", "summary": "평균 4.27 → 4.12 (▲0.15) · 4위 → 1위" }
  ],
  "meta_checked_note": "실측 출처 기준 · OP.GG TFT 메타 트렌드 · Data Dragon 16.24.1 · 패치 19.2b · 지역/티어 KR/PL+ · 미제공 지표는 null(추정치 0)"
}
```

### 최상위 필드 (타입 고정)

| 필드 | 타입 | 의미 |
|---|---|---|
| `schema_version` | `"1.1"` (또는 하위 호환 `"1.0"`) | 계약 버전 — v1.1 = v1.0 + `delta_baseline_date` |
| `source` | `"riot-api"` \| `"opgg-live"` \| `"static-snapshot"` | 데이터 출처. 폴백이어도 **데이터가 실제로 온 출처**를 적는다 |
| `is_live` | `boolean` | 이번 응답이 실시간 수집(요청 시 OP.GG/Riot) 성공 데이터인지 |
| `stale_fallback` | `boolean` | 수집을 시도했지만 실패해 직전 유효 스냅샷으로 폴백했는지 |
| `is_stale` | `boolean` | `checked_age_min ≥ 1440` (24시간) — UI "지연(24h+)" 배지용 |
| `patch` | `string` | OP.GG 패치 라벨(`19.2b`) · 없으면 `patch_version`(`19.2`) |
| `data_dragon_version` | `string` | `16.24.1` |
| `region_tier` | `string` | `"KR/PL+"` — OP.GG TFT 추천 조합 기준(지역 KR · 플래티넘+ · 최근 72시간 집계) |
| `as_of` | `string` | 데이터 기준 시각, KST ISO(`+09:00`) |
| `as_of_kst` | `string` | `"YYYY-MM-DD HH:MM KST"` 표시용 |
| `checked_age_min` | `int ≥ 0` | 응답 생성 시점 기준 `as_of` 경과 분 |
| `delta_baseline_date` | `string \| null` | **247-A · v1.1 추가** — 델타 기준 스냅샷의 날짜(`"YYYY-MM-DD"`, 예 `"2026-12-26"`). 비교 기준 스냅샷이 없으면 `null`. v1.0 응답에는 없을 수 있다(소비 측은 없으면 `null` 로 읽는다) |
| `boards` | `int \| null` | OP.GG 가 집계한 분석 보드 수(예 `5507688`) |
| `tier_counts` | `Record<string,int>` | 현재 덱 티어 집계(`{"S":4,"A":7}`) — `decks[].tier` 실제 집계와 항상 일치 |
| `decks` | `Deck[]` | 덱 11종(허브 `#tft-data` 와 같은 id·순서) |
| `deltas` | `Delta[]` | 직전 비교 기준(스냅샷) 대비 변동 항목만. 변동 없으면 `[]` |
| `meta_checked_note` | `string` | 출처·패치·지역/티어·"미제공 지표는 null(추정치 0)" 고지 |

### `decks[]`

| 필드 | 타입 | 의미 |
|---|---|---|
| `id` | `string` | 덱 슬러그(`ashe`·`jhin`·`kayle`·`qiyana`·`morde`·`draven`·`jax`·`viego`·`malzahar`·`ahri`·`vayne`) |
| `name_ko` | `string` | 덱 한글 이름 |
| `tier` | `"S"` \| `"A"` | 평균 등수 < 4.30 → S, 그 외 A (편집 규칙 · `data/tft/README.md`) |
| `prev_tier` | `"S"` \| `"A"` \| `null` | 직전 비교 기준 티어 · 비교 불가면 null |
| `avg` | `number(2자리) \| null` | 평균 등수(작을수록 좋음) |
| `prev_avg` | `number \| null` | 직전 평균 등수 |
| `delta_avg` | `number \| null` | `avg − prev_avg` (음수 = 개선 · 0.01 단위 반올림) |
| `delta_rank` | `int \| null` | `prev_rank − rank` (양수 = 순위 상승 · 순위는 평균 오름차순 → top4 내림차순 → id) |
| `games` | `int \| null` | 표본 게임 수 |
| `pick_rate` | `number 0~1 \| null` | 픽률(소수 — `0.0052` = 0.52%) |
| `top4_rate` | `number 0~1 \| null` | 순방률(4위 이상 비율) |
| `win_rate` | `number 0~1 \| null` | 1등 확률(OP.GG "승률" 표기) — 항상 `≤ top4_rate` |
| `units` | `string[]` | 덱 유닛 한글 이름(덱 순서) |
| `traits` | `string[]` | 시너지 이름 |
| `items` | `string[]` | 덱 유닛이 쓰는 아이템 이름(중복 제거·등장 순) |
| `confidence` | `"high"` \| `"low"` | 로컬 덱 ↔ OP.GG 조합 매칭 신뢰도(현재 `qiyana` 만 low 잠정) |
| `is_new` | `boolean` | 직전 비교 기준이 없어 신규로 표시(현재 항상 false) |
| `comp_id` | `string \| null` | **부가 필드(계약 필수 아님)** — 서버사이드 OP.GG 라이브 병합의 덱↔조합 매칭 키. 소비 측은 무시해도 된다 |

### `deltas[]`

| 필드 | 타입 | 의미 |
|---|---|---|
| `id` | `string` | 덱 id |
| `name_ko` | `string` | 덱 이름 |
| `kind` | `"avg_up"` \| `"avg_down"` \| `"tier_up"` \| `"tier_down"` \| `"new"` | `avg_up` = 덱 상승(평균 등수 개선, `delta_avg < 0`) · `avg_down` = 덱 하락(`delta_avg > 0`) · `tier_up`/`tier_down` = 티어 상승/하락 · `new` = 기준 없음. 우선순위 `new` → 티어 변동 → 평균 변동 |
| `summary` | `string` | 사람이 읽는 요약 (예 `평균 4.25 → 4.39 (▼0.14) · 3위 → 8위 · S → A`) |

> 비율 표기는 전부 **0~1 소수**다(`data/tft/meta.json` 과 같은 단위). UI 표시는 `×100` 해서 `%` 로 그린다.

### 2.1 v1.1 변경점 · 하위 호환 (247-A)

- v1.1 = v1.0 의 모든 필드·타입·의미를 **그대로** 두고 최상위 `delta_baseline_date` 하나만 더했다(additive).
- `delta_baseline_date` = 델타 비교 기준이 된 직전 스냅샷의 날짜(`data/meta-snapshots/tft-YYYY-MM-DD*.json` 의 날짜). 기준 스냅샷이 없으면 `null`.
  - 예: 2026-12-31 응답은 12-26 스냅샷이 기준이라 `"2026-12-26"` → 내일(2027-01-01)부터는 12-31 일별 스냅샷이 기준이 되어 `"2026-12-31"`.
  - 라이브 응답(`opgg-live`)도 정적 폴백과 같은 기준을 이어가므로 같은 값이 실린다.
- **하위 호환 100%**
  - 옛 소비자(v1.0): 모르는 필드 하나가 늘 뿐이라 그대로 동작한다.
  - 새 소비자/검증기(v1.1): `schema_version` 이 `"1.0"` 이고 `delta_baseline_date` 가 없어도 유효로 읽는다(없으면 `null`). `"1.1"` 이면 필드가 반드시 있어야 하고 값은 `"YYYY-MM-DD"` 또는 `null`.
  - 서버 모듈 `isValidTftLiveMetaPayload` 는 `["1.0","1.1"]` 둘 다 통과시킨다.
- 일별 스냅샷 롤링(247-A): `scripts/refresh_tft_live.py` 가 실행될 때마다 오늘(KST) 날짜의 `data/meta-snapshots/tft-YYYY-MM-DD.json` 을 자동 저장한다(같은 날 재실행하면 그날 최신 값으로 덮어씀). `compute_meta_deltas.py` 는 **오늘 날짜 이전의 가장 최신 스냅샷**만 비교 기준으로 고른다(오늘 날짜 스냅샷은 기준에서 제외 → 내일의 기준).

## 3. 폴백 정책 (정직 규칙)

| 상황 | `source` | `is_live` | `stale_fallback` | 비고 |
|---|---|---|---|---|
| 요청 시 OP.GG 라이브 수집 성공 | `opgg-live` | `true` | `false` | `as_of` = 수집 시각 |
| Riot API 키 있고 어댑터가 결과를 만들면 | `riot-api` | `true` | `false` | 현재 Riot 공식 API 는 조합 통계 미제공 → 실질적으로 OP.GG 경로 |
| 메모리 라이브 캐시(30분 내) 그대로 응답 | `opgg-live` | `true` | `false` | `checked_age_min` 은 `as_of` 기준으로 증가 |
| 수집 시도 실패 → 메모리 캐시 폴백 | `opgg-live` | `false` | `true` | 직전 유효 스냅샷 그대로 |
| 수집 시도 실패 → 정적 폴백 파일 | `static-snapshot` | `false` | `true` | `data/generated/tft-live-meta.json` |
| cold 인스턴스 + 수집 미시도 + 정적 파일만(쿨다운 등) | `static-snapshot` | `false` | `false` | build.py 가 복사한 정적 폴백 |
| 스냅샷 파일 자체가 없음 | — | — | — | HTTP 503 `{ok:false,error:"snapshot_unavailable"}` |

- 수집 실패 시 **값을 새로 지어내지 않는다** — 직전 유효 스냅샷을 그대로 돌려주고 `is_live:false`·`stale_fallback:true` 로 표시한다.
- 라이브 병합에서 OP.GG 조합과 매칭되지 않은 덱은 스냅샷 값을 유지하고 `prev_*`·`delta_*` 를 `null` 로 둔다. 매칭 비율이 70% 미만이면 수집 실패로 본다.
- `is_stale` 은 `checked_age_min ≥ 1440`(24시간)일 때 `true`.
- **델타 기준**: 정적 스냅샷과 라이브 응답이 **같은 직전 기준**을 이어간다 — `prev_avg`·`prev_tier`(그리고 `delta_rank` 의 직전 순위)는 `compute_meta_deltas.py` 기준 스냅샷(`data/meta-snapshots/tft-*` — 현재 2026-12-26) 대비 값이다. 라이브 응답은 오늘의 `avg`·`tier` 로 `delta_avg`·`delta_rank`·`deltas[]` 를 다시 계산하므로, 평균·티어·순위가 기준과 다르면 `deltas` 에 들어가고 같으면 `delta_avg` 는 `0`×`deltas` 에서 빠진다(정적 폴백 파일과 같은 목록 규칙). 변동이 없는 덱은 `deltas[]` 에 나오지 않는다.

## 4. CORS · 캐시 정책

- **CORS**: `unified-search`·`events` API 와 같은 정확한 Origin 화이트리스트/헤더.
  - `Access-Control-Allow-Origin` 은 화이트리스트 Origin 에만, 모든 응답에 `Vary: Origin`.
  - `OPTIONS` preflight: 화이트리스트 → `204` + `Allow-Methods: GET, OPTIONS` / `Allow-Headers: Content-Type` / `Max-Age: 86400`, 그 외 → `403 origin_not_allowed`(ACAO 없음).
  - 그 밖 메서드(POST·PUT·PATCH·DELETE) → `405 method_not_allowed`.
  - 모든 응답에 `X-Content-Type-Options`·`Referrer-Policy`·`X-Frame-Options`·`Permissions-Policy`·`Content-Security-Policy: default-src 'none'; frame-ancestors 'self'`.
- **캐시 헤더**
  - 일반 `GET /api/tft/meta`: `Cache-Control: public, s-maxage=1800, stale-while-revalidate=3600`.
  - `GET /api/tft/meta?fresh=1`: 재수집은 서버 쿨다운 5분이 지났을 때만. 응답은 `Cache-Control: no-store` (명시 갱신이 CDN 캐시에 물리지 않게). 쿨다운 중이면 직전 유효 스냅샷 + `X-TFT-Fresh-Cooldown-Sec`.
  - 응답 헤더 진단값: `X-TFT-Meta-Status`(`live-collected`/`live-fresh`/`fresh-cooldown`/`static-snapshot`/`stale-fallback`), `X-TFT-Meta-Source`, `X-TFT-Meta-Live`(`1`/`0`).
- **서버 메모리**: 라이브 TTL 30분 · 쿨다운 5분(인스턴스별 · 서버리스에서는 최선 노력 방어). 요청 본문·IP·쿠키 저장 없음 · 로그 없음.
- **정적 폴백**: `https://tierq.pages.dev/assets/data/tft/live-meta.json` (같은 스키마 · `source:"static-snapshot"` · `is_live:false` · `stale_fallback:false`) 와 `…/meta-deltas.json`(149-A 델타 엔진 산출). API 실패/404 시 이 파일을 쓰면 화면이 100% 같게 동작한다.

## 5. 정적 스냅샷 갱신 파이프라인

```bash
python3 scripts/refresh_tft_live.py --json      # 수집(sync --write) → 델타(--write) → tft-live-meta.json 원자적 교체
python3 scripts/refresh_tft_live.py --offline   # 캐시만(네트워크 없음 · 테스트)
python3 scripts/refresh_tft_live.py --build-only  # 수집 없이 현재 meta·deltas 로 live-meta 만 재생성
python3 scripts/refresh_tft_live.py --check-payload  # 저장된 tft-live-meta.json 계약 검증
```

- 247-A 일별 스냅샷 롤링: 실행 1회마다 `data/meta-snapshots/tft-YYYY-MM-DD.json`(그날 KST 날짜 · `kind:"daily-snapshot"` · `source:"data/tft/meta.json"` 그대로)을 자동 저장한다.
  - 기준 선택(`compute_meta_deltas.py::find_previous`): **오늘(KST · 현재 데이터 `as_of` 날짜) 이전** 날짜의 스냅샷 중 가장 최신 하나. 같은 날짜 스냅샷은 비교 기준이 아니다(내일의 기준).
  - 그래서 12-31 이 하루 여러 번 갱신돼도 그날 델타는 12-26 기준이고, 2027-01-01 부터는 12-31 스냅샷이 기준이 된다. 기준이 없으면 `delta_baseline_date: null` · `is_new:true`(추측 0).
  - 3시간 cron 워크플로(`docs/246a-tft-live-cron.workflow.yml`)의 커밋 대상에 `data/meta-snapshots` 가 포함된다.

- `scripts/sync_tft_meta.py --write` 는 **`--update-hub` 없이** 실행된다 — `site/extra/tft/index.html`(뮤즈 246-B 독점)은 건드리지 않는다.
  그래서 `data/tft/meta.json`(라이브)이 허브 `#tft-data`(정적 SSR)보다 먼저 갱신될 수 있다 → `sync_tft_meta.py --check` 는 meta 자체만 검증하고, 허브 일치까지 보려면 `--check --with-hub`.
- 실패(수집·검증·델타 어느 단계든)하면 시작 전 백업한 `data/tft/meta.json`·`data/generated/meta-deltas.json`·`data/generated/tft-live-meta.json` 을 그대로 복원하고 종료 코드 2.
- 쓰기는 임시 파일 → `fsync` → `os.replace` 원자적 교체 — 반쪽 JSON 이 남지 않는다.

## 6. Riot API 키 발급 · Vercel 환경변수 등록 (1분 가이드)

> 선택 사항이다. **키가 없어도** 서버사이드 OP.GG 라이브 수집 + 3시간 Cron 으로 실시간급 반영이 된다.
> 키를 넣으면 어댑터가 먼저 시도되지만, 2026-12 기준 Riot 공식 TFT API 는 조합별 평균 등수·순방률·승률 집계를 제공하지 않아
> **정직하게 OP.GG 경로로 폴백**한다(가짜 수치 0). 훗날 Riot 이 조합 통계 엔드포인트를 공개하면 `nextjs-app/src/lib/tft-live-meta.ts` 의 `collectFromRiotApi` 에서 페이로드를 만들면 된다.

1. https://developer.riotgames.com → 로그인 → **REGENERATE API KEY**(Development 키는 24시간마다 만료 · Personal/Production 키는 승인 필요).
2. Vercel → 프로젝트 `goldmir-95-github-io` → **Settings → Environment Variables** → `RIOT_API_KEY` = 발급 키, Environments 는 **Production**(필요 시 Preview) 선택 → Save.
3. **Redeploy**(Deployments → 최신 → ⋯ → Redeploy) — 환경변수는 다음 배포부터 반영된다.
4. 확인: `curl -s https://tierq-api.vercel.app/api/tft/meta | head -c 300` → `source`·`is_live`·`as_of_kst` 가 오늘 KST 시각인지 본다.
   (키가 만료·401 이면 어댑터는 조용히 OP.GG 경로로 폴백하며 응답은 정상 200 이다.)

## 7. 3시간 주기 자동 갱신 (워크플로 패치)

- 패치 파일: `/workspace/work/tierq-246a-tft-live-cron.patch` → `.github/workflows/tft-live-meta-cron.yml` 신설 (`cron: "0 */3 * * *"` = 매 3시간 정각 UTC).
- 내용 사본: `docs/246a-tft-live-cron.workflow.yml` (GitHub App 에 `workflows` 권한이 없어 `.github/workflows/**` 직접 push 금지 → 운영자가 적용).
- 하는 일: `refresh_tft_live.py` → `build.py --clean` · `check_build.py` · `run_js_tests.py` · `pytest tests/246a tests/149a_meta` → 변경이 있으면 `auto/tft-live-YYYYMMDD-HHMM` 브랜치 → PR 생성.
- 자동 병합(→ source push → 배포)까지 원하면 저장소 **Settings → Variables → Actions → New repository variable** `TFT_LIVE_AUTOMERGE = true` 를 추가한다. 기본값은 사람 검토 후 병합이다.
- PR 생성을 위해 **Settings → Actions → General → Workflow permissions → Allow GitHub Actions to create and approve pull requests** 체크가 필요하다(미체크 시 브랜치 push 까지만 된다).

## 8. 검증 명령

```bash
python3 scripts/refresh_tft_live.py --check-payload     # 계약 검증
python3 -m pytest tests/246a tests/149a_meta tests/211a tests/212a -q
node --experimental-strip-types tests/246a/tft_live_meta_node_test.mjs   # 서버 모듈 거동(폴백·쿨다운·Riot 우선)
curl -sI https://tierq-api.vercel.app/api/tft/meta      # Cache-Control·CORS 헤더 실측
curl -s  https://tierq.pages.dev/assets/data/tft/live-meta.json | head -c 200
```

## 9. 알려진 한계 (후속 후보)

- ~~델타 비교 기준 스냅샷은 12-26 하나~~ → **247-A 해소**: 일별 스냅샷 롤링(`tft-YYYY-MM-DD.json`)으로 "직전 날짜 대비" 기준이 매일 넘어간다. 2026-12-31 현재 기준은 여전히 `tft-2026-12-26T1320.json`(그 사이 일별 스냅샷이 없었음)이고, 이날 저장된 `tft-2026-12-31.json` 이 2027-01-01 의 기준이 된다.
- 라이브 OP.GG 병합은 통계·티어만 갱신하고 로컬 편집 덱 정의(units·items·traits·보드)는 스냅샷 값을 유지한다.
- Vercel 서버리스 메모리 캐시·쿨다운은 인스턴스별이라 멀티 인스턴스에서는 최선 노력 방어다(CDN `s-maxage=1800` 이 1차 방어).
