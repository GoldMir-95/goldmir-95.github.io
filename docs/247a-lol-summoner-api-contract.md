# 247-A — LoL 전적검색 입구 MVP API 계약 — `GET /api/lol/summoner` (v1)

> 247-A · 2026-12-31 KST · 기준 `origin/source` `bf275f0d6c60ab188d6ad5d61f0c7a228a7b01df` (이후 `5c3e74c5` 로 rebase)
> 작업 브랜치 `feat/247a-tft-daily-rolling-1216-zero-lol-api`
> 구현: `nextjs-app/src/app/api/lol/summoner/route.ts` · `nextjs-app/src/lib/riot-lol.ts` · 회귀 테스트 `tests/247a/`
> 짝 문서: `docs/246a-tft-live-meta-contract.md` (Queue 1 — TFT 메타 계약 v1.1 `delta_baseline_date`)

LoL 전적검색 화면(TIERQ LoL 허브)의 **입구 MVP 백엔드**다. Riot 공식 API(Account-v1 → Summoner-v4 → League-v4)를 서버에서 대리 호출하고, `RIOT_API_KEY` 가 없으면 **추측·가짜 전적을 만들지 않고** `configured:false` 로 정직하게 답한다.

---

## 1. 요청

```
GET /api/lol/summoner?riotId=Hide%20on%20bush%23KR1&region=kr
```

| 파라미터 | 필수 | 형식 | 설명 |
|---|---|---|---|
| `riotId` | 예 | `게임이름#태그` (URL 에서 `#` 은 `%23`) | `gameName` 1~16자 · `tagLine` 1~8자 영숫자 · 제어문자 금지 · 전체 40자 이하. 공백 포함 이름 허용 |
| `region` | 아니오 | 플랫폼 지역 16종(기본 `kr`) | `kr` `jp1` `na1` `br1` `la1` `la2` `euw1` `eun1` `tr1` `ru` `oc1` `ph2` `sg2` `th2` `tw2` `vn2` — 대소문자·공백 무시 |

- Account-v1 의 **지역 라우팅은 서버가 매핑한다**: `kr`/`jp1` → `asia` · `na1`/`br1`/`la1`/`la2` → `americas` · `euw1`/`eun1`/`tr1`/`ru` → `europe` · `oc1`/`ph2`/`sg2`/`th2`/`tw2`/`vn2` → `sea`
- 허용 메서드는 **`GET` · `OPTIONS` 뿐**이다. `POST`/`PUT`/`PATCH`/`DELETE` → `405 method_not_allowed` + `Allow: GET, OPTIONS`

### CORS

- 정확한 Origin 화이트리스트 **2곳**: `https://tierq.pages.dev` · `https://tierq.vercel.app` (와일드카드 금지)
- 허용 Origin 에만 `Access-Control-Allow-Origin: <origin>` — 모든 응답에 `Vary: Origin`
- `OPTIONS` preflight: 허용 Origin → `204` + `Access-Control-Allow-Methods: GET, OPTIONS` · `Access-Control-Allow-Headers: Content-Type` · `Access-Control-Max-Age: 86400`. 그 밖(또는 Origin 없음) → `403 origin_not_allowed` (ACAO 없음)

---

## 2. 응답 — `200 configured:true` (Riot 실측)

```json
{
  "ok": true,
  "configured": true,
  "region": "kr",
  "regional_routing": "asia",
  "riot_id": { "gameName": "Hide on bush", "tagLine": "KR1", "display": "Hide on bush#KR1" },
  "account": { "game_name": "Hide on bush", "tag_line": "KR1" },
  "summoner": { "level": 512, "profile_icon_id": 4321, "revision_date": 1798700000000 },
  "leagues": [
    { "queue_type": "RANKED_SOLO_5x5", "tier": "DIAMOND", "rank": "II", "league_points": 74, "wins": 120, "losses": 98, "hot_streak": true }
  ],
  "source": "riot-api",
  "fetched_at": "2026-12-31T05:00:00.000Z",
  "cache_ttl_sec": 300,
  "stale_while_revalidate_sec": 600,
  "note": "Riot API 실측 응답 그대로 — 가공·추정 0. PUUID 는 응답에 넣지 않습니다."
}
```

| 필드 | 형식 | 설명 |
|---|---|---|
| `ok` | `true` | 성공 |
| `configured` | `true` | `RIOT_API_KEY` 가 설정돼 Riot 을 실제 호출함 |
| `region` | 문자열 | 요청 지역(소문자 정규화) |
| `regional_routing` | 문자열 | Account-v1 라우팅 값(`asia`·`americas`·`europe`·`sea`) |
| `riot_id` | `{gameName, tagLine, display}` | 응답의 `account.gameName/tagLine` 이 있으면 그 정본 표기 |
| `account` | `{game_name, tag_line}` | Account-v1 응답 값 |
| `summoner` | `{level, profile_icon_id, revision_date}` | Summoner-v4 `summonerLevel`·`profileIconId`·`revisionDate` (없으면 `null`) |
| `leagues[]` | `{queue_type, tier, rank, league_points, wins, losses, hot_streak}` | League-v4 — 랭크가 없으면 빈 배열 `[]`(오류 아님). `queueType`·`tier`·`rank` 가 없는 항목은 버린다 |
| `source` | `"riot-api"` | 출처 표시(고정) |
| `fetched_at` | ISO 8601 | 조회 시각(캐시 히트 시 최초 조회 시각) |
| `cache_ttl_sec` | `300` | 5분 |
| `stale_while_revalidate_sec` | `600` | 10분 |
| `note` | 문자열 | 사람이 읽는 설명 |

**넣지 않는 것(정직 규칙)**: `puuid`(서버 조회 키로만 사용) · `RIOT_API_KEY` 값 · MMR·숨은 레이팅 등 Riot 이 주지 않는 지표 · 응답에 없는 값의 추정치.

### 성공 응답 헤더

- `Cache-Control: public, s-maxage=300, stale-while-revalidate=600`
- `X-LoL-Summoner-Status: ok | cache-hit`
- `X-LoL-Summoner-Configured: 1`
- 보안 헤더: `X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` · `X-Frame-Options: SAMEORIGIN` · `Permissions-Policy` · `Content-Security-Policy: default-src 'none'; frame-ancestors 'self'`

### 캐시

- CDN: 위 `Cache-Control` (5분 신선 · 10분 stale-while-revalidate)
- 서버 메모리 캐시: TTL 5분(인스턴스별 · 최선 노력 · 최대 200항목 LRU-ish) — 같은 `(region, 소문자 Riot ID)` 반복 조회는 Riot 을 다시 부르지 않는다
- 오류·미설정 응답: `Cache-Control: no-store`

---

## 3. 응답 — `200 configured:false` (키 미설정 폴백)

`RIOT_API_KEY` 가 없거나 공백이면 **fetch 를 한 번도 호출하지 않고** 아래를 돌려준다.

```json
{
  "ok": true,
  "configured": false,
  "region": "kr",
  "riot_id": { "gameName": "Hide on bush", "tagLine": "KR1", "display": "Hide on bush#KR1" },
  "account": null,
  "summoner": null,
  "leagues": [],
  "source": null,
  "reason": "riot_api_key_missing",
  "note": "RIOT_API_KEY 가 설정되지 않아 Riot API 를 호출하지 않았습니다 — 소환사 정보·전적은 제공하지 않습니다(추측 0)."
}
```

- 헤더: `Cache-Control: no-store` · `X-LoL-Summoner-Status: not-configured`
- **가짜 전적 0건** — 화면은 이 응답을 보고 "전적 조회 준비 중(키 미설정)" 안내만 표시한다

---

## 4. 오류 응답

본문은 항상 `{ "ok": false, "error": "<code>" }` · `Cache-Control: no-store` · `X-LoL-Summoner-Status: error`.

| HTTP | `error` | 헤더 | 뜻 |
|---:|---|---|---|
| 400 | `invalid_riot_id` | — | `riotId` 누락·형식 위반 |
| 400 | `invalid_region` | — | 화이트리스트 밖 `region` |
| 403 | `origin_not_allowed` | `Vary: Origin` | `OPTIONS` 의 Origin 이 허용 밖 |
| 404 | `summoner_not_found` | `X-Riot-Upstream-Status: 404` | Riot Account-v1 404 (없는 Riot ID) |
| 405 | `method_not_allowed` | `Allow: GET, OPTIONS` | `GET`·`OPTIONS` 외 메서드 |
| 429 | `rate_limited` | `Retry-After`(있으면) · `X-Riot-Upstream-Status: 429` | Riot 429 |
| 502 | `riot_auth_failed` | `X-Riot-Upstream-Status: 401/403` | Riot 키 무효·권한 |
| 502 | `upstream_http_error` | `X-Riot-Upstream-Status: <status>` | Riot 5xx/기타 비정상 상태 · 응답에 `puuid` 없음 |
| 502 | `upstream_network_error` | — | Riot 네트워크 오류 |
| 504 | `upstream_timeout` | — | Riot 호출 타임아웃(기본 6.5초 · `AbortController`) |
| 500 | `internal_error` | — | 예기치 않은 서버 오류 |

- **League-v4 만 실패**: 오류로 두지 않고 `200 configured:true` + `leagues: []` + `note` 에 "일시 실패로 비어 있음" 문구(부분 폴백). 단 League-v4 의 429/401/403/타임아웃은 위 표대로 오류.
- 429 의 `Retry-After` 는 Riot 이 준 정수 초를 그대로 옮긴다(숫자가 아니면 생략).

---

## 5. Riot 호출 순서 (키가 있을 때만)

| # | API | URL | 쓰는 값 |
|---:|---|---|---|
| 1 | Account-v1 | `https://{regional}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{gameName}/{tagLine}` | `puuid`(내부 전용) · `gameName` · `tagLine` |
| 2 | Summoner-v4 | `https://{region}.api.riotgames.com/lol/summoner/v4/summoners/by-puuid/{puuid}` | `summonerLevel` · `profileIconId` · `revisionDate` |
| 3 | League-v4 | `https://{region}.api.riotgames.com/lol/league/v4/entries/by-puuid/{puuid}` | `queueType` · `tier` · `rank` · `leaguePoints` · `wins` · `losses` · `hotStreak` |

- 헤더: `X-Riot-Token: <RIOT_API_KEY>` · `Accept: application/json` · `User-Agent: TIERQ-LoL-Summoner/247A (https://tierq.pages.dev)` — AI·'Pickle' 문자열 없음
- `gameName`·`tagLine`·`puuid` 는 URL 인코딩해서 넣는다

---

## 6. 환경 변수

| 이름 | 어디서 | 설명 |
|---|---|---|
| `RIOT_API_KEY` | Next.js 서버 런타임(`process.env`) | 없으면 `configured:false` 폴백. 키 값은 응답·헤더·로그에 넣지 않는다 |

- `export const runtime = "nodejs"` · `export const dynamic = "force-dynamic"` — 요청마다 처리(캐시는 CDN·메모리 캐시가 담당)

---

## 7. 하위 호환·확장

- 버전 표기 없는 **v1 계약**이다. 필드 추가는 additive 로만 한다(기존 필드 이름·타입 변경 금지).
- 후속 후보(247-A 범위 밖): 최근 매치 목록·전적 요약은 Riot Match-v5 별도 엔드포인트(`/api/lol/matches`)로 분리한다. 이 MVP 는 소환사 프로필·랭크까지다.

---

## 8. 회귀 테스트

| 파일 | 내용 |
|---|---|
| `tests/247a/test_247a_lol_summoner.py` | 정적 계약(라우트·모듈·문서 토큰) · CORS 화이트리스트 2곳 · 캐시 헤더 · `puuid` 미노출 · Node 하네스 실행 |
| `tests/247a/lol_summoner_node_test.mjs` | `riot-lol.ts` 실제 거동 6그룹 — 파싱·미설정 폴백(fetch 0회)·정상 3단 조회·5분 캐시·오류 매핑·상수 |
