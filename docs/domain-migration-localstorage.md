# 도메인 이전 시 localStorage 기록 내보내기·복원 설계 (P1-8)

> 현 상태(2026-12-23): 사이트는 `https://goldmir-95.github.io` 에서 운영됩니다.
> 주소가 바뀌면(커스텀 도메인·Cloudflare Pages 등) 브라우저는 **origin 이 다르므로** 기존 `localStorage` 를 새 주소에서 읽을 수 없습니다.
> 이 문서는 현재 실제로 쓰고 있는 키 전수 목록, 내보내기 파일 스키마, 검증·충돌 정책, 사용자 UX 흐름을 설계합니다.
> (이 PR에서는 **설계 문서만** 추가하며 사이트 동작·방침 본문은 바꾸지 않습니다.)

## 1. 원칙

1. **서버 없음** — 기록은 그 브라우저에만 있습니다. 내보내기는 브라우저 안에서 JSON 파일/문자열을 만들고, 불러오기도 브라우저 안에서 검증·적용합니다. 어디에도 업로드하지 않습니다.
2. **원본 보존** — 불러오기 전에 현재 키 값을 `<key>:backup` 에 남기고, 적용 결과를 되돌릴 수 있게 합니다.
3. **손상·모르는 키는 버리지 않는다** — 알 수 없는 키는 무시(건너뜀)하되 보고서에 남기고, 파싱이 깨진 값은 적용하지 않고 백업만 남깁니다(기존 `backupCorrupt` 규칙과 같음).
4. **키 이름은 그대로** — `nexa:*:v1` 접미사 규칙을 지키고 이름을 바꾸지 않습니다. 값 안의 버전(v)만 각 화면이 기존 마이그레이션대로 올립니다.
5. **호환 별칭** — `nexa-sync.js` 의 별칭(`nexa:codes:used:v1` → `nexa:codes:used`, `nexa:tasks:done:v1` → `nexa:my:tasks:v1`)과 옛 지도 키는 불러오기 때 정규화합니다.

## 2. 실제 사용 중인 localStorage 키 전수 (2026-12-23 코드 기준)

값의 모양은 "원문 문자열 그대로 보존"이 기본이므로(§3) 스키마 파악은 검증·병합 정책에만 씁니다.

### 2-1. 전 화면 공통 개인화

| 키 | 값(JSON) | 쓰는 곳 |
|---|---|---|
| `nexa:favs:v1` | 배열 `[{slug, name, url, color, img, feat?}]` 최대 12 | `hub.js`·`genre.js`·`onboarding.js`·`today.js`·`search.js`·`nexa-oneflow.js`·`codes`·`calendar`·`feed`·`my` |
| `nexa:visited:v1` | 배열 `[{slug, title, url, t}]` 최대 8(최근 순, `url` 에 `#tab-...` 포함 가능) | `chrome.js`·`hub.js`·`search.js`·`today.js`·`my` |
| `nexa:recent-search:v1` | 문자열 배열(최근 검색어) | `search.js` |
| `nexa:pinned-search:v1` | 문자열 배열(고정 검색어) | `search.js` |
| `nexa:onboarded:v1` | 완료 표시(문자열/`true`) | `onboarding.js` |
| `nexa:theme:v1` | `"light"` \| `"dark"` | `app.js`(base.html 페이지) |
| `nexa:hub-view:v1` · `nexa:hub-sort:v1` · `nexa:hub-mine:v1` | 홈 보기/정렬/내 게임 필터 상태 | `genre.js` |
| `nexa:analytics:v1` | 객체 `{v:1, first, last, sessions, session_start, pageviews{total,paths,langs}, searches{total,empty,terms}, clicks{total,items}, favorites{add,remove,items}, events[≤120]}` | `chrome.js` |
| `nexa:analytics:optout` | `"1"` 이면 수집 끔 | `chrome.js`·`nexa-community-demand.js` |
| `nexa:community-demand:v1` · `nexa:community-demand:optout` | 로컬 수요 집계 / 끄기 | `nexa-community-demand.js` |

### 2-2. 리딤 코드 · 숙제 · 파티

| 키 | 값(JSON) | 쓰는 곳 |
|---|---|---|
| `nexa:codes:used` | 객체 `{"<game>:<code>": true, ...}` (구형 배열/문자열도 `normalizeUsed` 가 읽음) | `nexa-shared-data.js`·`codes`·`my`·`today`·`hub.js`·`nexa-oneflow.js` |
| `nexa:codes:reportedExpired` | 객체 `{"<game>:<code>": true, ...}` (사용자가 "만료됨" 제보) | `codes`·`nexa-shared-data.js`·`my`·`nexa-oneflow.js` |
| `nexa:my:tasks:v1` | 객체 `{v:2, games{}, region, dayKeys{}, weekKeys{}, dailyDone{}, weeklyDone{}, autoInit?, userConfigured?}` (v1 `dailyKey`/`weeklyKey` 호환) | `my`·`today` |
| `nexa:my:tasks:left:v1` | `"1"` \| `"0"` (남은 숙제만 보기) | `my` |
| `nexa:my:scope:v1` | MY 범위 필터 상태 | `my` |
| `nexa:my:party:note:v1` | 파티 메모 | `my` |
| `nexa:cal:games` | 캘린더 관심 게임(맵/목록) — `feed`·`my`·`today` 가 함께 읽음 | `calendar`·`feed`·`my`·`nexa-sync.js`·`today.js` |
| `nexa:cal:month` · `nexa:cal:range:v1` · `nexa:cal:view:v1` | 달력 월·기간 필터·보기 | `calendar` |
| `nexa:sp:roster:v1` · `nexa:sp:party:v1` · `nexa:sp:squad2:v1` · `nexa:sp:recent-chars:v1` | 실버 팰리스 보유 캐릭터·저장 파티·2팀 편성·최근 캐릭터 | `silver-palace`·`my`·`nexa-sync.js` |
| `nexa:check:<storage-id>` | 게임 랜딩 체크리스트 상태 | `hub-tools.js` |
| `gmeta:<game>:visited:v1` | 지도 진행률(체크한 핀 등) — 예: `gmeta:ananta:visited:v1` | `map.js` (`build.py` 가 `window.__MAP__.storageKey`) |

### 2-3. 화면별 설정·도구 상태

| 화면 | 키 |
|---|---|
| `/codes/` | `nexa:codes:theme` · `nexa:codes:fav` · `nexa:codes:game` · `nexa:codes:pending` · `nexa:codes:unusedonly` |
| `/calendar/` | `nexa:cal:theme` · `nexa:cal:games` · `nexa:cal:month` · `nexa:cal:range:v1` · `nexa:cal:view:v1` |
| `/feed/` | `nexa:feed:theme` · `nexa:feed:filters:v1` · `nexa:feed:read:v1` · `nexa:feed:seen:v1` · `nexa:feed:scope:v1` · `nexa:feed:density:v1` |
| `/my/` | `nexa:my:theme` · `nexa:my:scope:v1` · `nexa:my:tasks:left:v1` (공용 키 포함) |
| LoL 허브 | `nexa:lol:theme` · `nexa:lol:roster-fav:v1` · `nexa:lol:roster-recent:v1` |
| TFT 허브 | `nexa:tft:theme` · `nexa:tft:inv:v1` · `nexa:tft:deck-fav:v1` · `nexa:tft:deck-recent:v1` |
| 포켓몬 허브 | `nexa:pkm:theme` · `nexa:pkm:favs:v1` · `nexa:pkm:recent:v1` · `nexa:pkm:cmp:v1` · `nexa:pkm:party:v1` |
| 실버 팰리스 허브 | `sp_theme` · `sp_favs` · `sp_routine` · `sp_steps` · `sp_clues` · `sp_board` · `sp_squad` (+ `nexa:sp:*`) |
| ARC Raiders 허브 | `nexa:arc:theme` · `nexa:arc:view:v1` · `nexa:arc:rounds:v1` · `nexa:arc:recent:v1` · `nexa:arc:planner:v1` · `nexa:arc:plan-slots:v1` · `nexa:arc:owned:v1` · `nexa:arc:cmp:v1` · `nexa:arc:checks:v1` |
| 메이플 허브 | `nexa:maple:theme` · `nexa:maple:boss` · `nexa:maple:my-job` · `nexa:maple:recent-jobs` · `nexa:maple:routine` · `nexa:maple:sf` |
| Slay the Spire 2 허브 | `nexa:sts2:theme` · `nexa:sts2:deck` · `nexa:sts2:card-marks` |
| 원신 허브 | `gi_theme` |
| 붕괴: 스타레일 허브 | `sr_theme` |
| 명조 허브 | `wu_theme` |

### 2-4. 보조 키

- **`<key>:backup`** — `/calendar/`·`/feed/`·`/my/` 의 `backupCorrupt()` 가 깨진 원본 값을 보관하는 백업 키(예: `nexa:my:tasks:v1:backup`). 원본을 덮어쓰지 않고 여기 남깁니다.
- **읽기 호환 별칭**(`nexa-sync.js` WATCHED): `nexa:codes:used:v1` → `nexa:codes:used`, `nexa:tasks:done:v1` → `nexa:my:tasks:v1`. 실제로 쓰이는 키는 정본이며, 별칭은 옛 탭·옛 기록이 남아 있을 때만 의미가 있습니다.
- `map.js` 의 기본값 `ananta-hub:visited:v1` 은 설정(`window.__MAP__.storageKey`)이 없을 때만 쓰는 폴백입니다(빌드는 `gmeta:<game>:visited:v1` 을 넣음).
- `nexa:favs`·`nexa:visited`·`nexa:today` 같은 문자열은 **커스텀 이벤트 이름**(storage 키 아님)입니다.

> 키 합계: 위 표 기준 **약 60개**(화면별 테마·필터·도구 상태 포함) + 동적 키(`nexa:check:<id>`, `gmeta:<game>:visited:v1`, `*:backup`).

## 3. 내보내기 파일 스키마 (`nexa-local-backup/v1`)

```json
{
  "format": "nexa-local-backup",
  "schema_version": 1,
  "exported_at": "2026-12-23T01:23:45.000Z",
  "source_origin": "https://goldmir-95.github.io",
  "source_build": "9fd5aaa4a0",
  "keys": {
    "nexa:favs:v1": "[{\"slug\":\"lol\",\"name\":\"리그 오브 레전드\",\"url\":\"/lol/\",\"color\":\"#22d3ee\",\"img\":\"/assets/img/games/lol.webp\"}]",
    "nexa:codes:used": "{\"genshin:ABC123\":true}",
    "nexa:my:tasks:v1": "{\"v\":2,\"games\":{\"silver-palace\":true}, ...}"
  },
  "meta": {
    "count": 3,
    "bytes": 512,
    "app_version": "NEXA"
  },
  "checksum": "sha256:<hex of canonical JSON of keys>"
}
```

- **`keys`**: `localStorage` 의 **원문 문자열 그대로**(문자열). 파싱·재직렬화하지 않아 값 안의 형식(구형 v1·배열/객체)까지 그대로 보존합니다.
- **대상 키 규칙**: 아래 접두사로 시작하는 키만 내보냅니다.
  `nexa:`, `gmeta:`, `sp_`, `gi_`, `sr_`, `wu_`, 그리고 이름이 정확히 `*:backup` 규칙에 맞는 키.
  (사이트가 모르는 다른 키는 넣지 않습니다.)
- **`checksum`**: `keys` 객체를 키 이름 사전순으로 정렬해 `JSON.stringify` 한 문자열의 SHA-256(브라우저 `crypto.subtle.digest`, 없으면 생략 가능). 불러오기 때 무결성 확인용.
- **크기 상한**: 총 512KB(실사용 최대 ~100KB 추정). 초과 시 내보내기 거부·오류 메시지.

## 4. 검증 · 충돌 정책

### 4-1. 불러오기 검증 순서 (하나라도 실패하면 아무 키도 쓰지 않음)

1. JSON 파싱 → `format === "nexa-local-backup"`, `schema_version === 1` 확인.
2. `keys` 가 객체이고 모든 값이 문자열인지, 키 이름이 허용 접두사/패턴인지 확인. 허용 밖 키는 **건너뛰고 보고서에 기록**(전체 실패 아님).
3. 파일 크기·키 개수 상한(512KB·200키) 확인.
4. `checksum` 이 있으면 재계산해 일치 확인. 다르면 "파일이 손상되었거나 일부가 바뀌었습니다"로 중단.
5. 키별 **모양 검사**(적용 전 사본 기준):
   - JSON 이어야 하는 키(`nexa:favs:v1`, `nexa:visited:v1`, `nexa:my:tasks:v1`, `nexa:codes:used`, `nexa:codes:reportedExpired`, `nexa:sp:*`, `nexa:analytics:v1`, …): `JSON.parse` 성공 + 기대한 최상위 타입(배열/객체).
   - 단순 문자열 키(테마·플래그): `"1"`/`"0"`/`"light"`/`"dark"` 등 허용 값.
   - 실패한 키는 **적용하지 않고** `skipped` 보고서에 이유와 함께 남김.
6. `source_origin` 이 현재 origin 과 다르면 안내만 표시(이전 목적이므로 정상). `source_build` 가 달라도 스키마가 같으면 허용.

### 4-2. 적용(병합) 정책 — 사용자가 고른 모드

| 모드 | 동작 |
|---|---|
| **병합(기본 권장)** | 배열형(즐겨찾기·최근 방문·최근 검색)은 "현재 우선 + 파일의 항목 추가", 중복은 키(slug/url/검색어) 기준으로 현재 값 유지. 객체형(코드 사용 기록 `{"g:code":true}`)은 합집합. 설정형(테마·필터·플래그)은 **현재 값이 없을 때만** 파일 값 적용(현재 설정을 덮지 않음). |
| **덮어쓰기** | 허용 키 전부를 파일 값으로 교체. |
| **파일에서 비우기(선택)** | 파일에 없는 허용 키는 손대지 않음(기본). "파일에 없는 현재 기록 삭제" 옵션은 제공하지 않음(실수 방지). |

공통 규칙:
- 적용 직전 현재 키 값을 `<key>:backup` 에 저장(이미 같은 값이면 갱신).
- 보완 키(`<key>:backup`)는 내보내기에는 포함하되 불러오기에서는 **병합 대상에서 제외**(참고용 보관).
- 적용 후 `nexa-sync.js` 의 `emit(key)` 로 같은 탭의 다른 화면·다른 탭에 변경을 알립니다(각 화면이 `storage`/`nexasync:change` 를 받아 즉시 갱신). 화면이 없는 키는 다음 방문 때 읽힙니다.
- 실패한 키가 하나라도 있으면 결과 화면에 "적용 n개 · 건너뜀 m개(사유)"를 보여 주고, 되돌리기 버튼(`복원 전으로`)으로 백업에서 복구합니다.
- 날짜가 지난 숙제(`dayKeys`·`weekKeys`)는 기존 `my` 의 자동 초기화 규칙이 다음 열람 때 정리하므로 병합에서 특별 처리하지 않습니다.

## 5. 사용자 UX 흐름

```
[이전 도메인 goldmir-95.github.io]
 1) 이전 공지 배너(홈 상단, 닫기 가능)
    "주소가 바뀝니다. 내 즐겨찾기·숙제·쿠폰 기록을 새 주소로 옮기려면 지금 내보내세요."
    [기록 내보내기(JSON 파일)]  [복사해서 옮기기(한 줄 코드)]
 2) 내보내기 → 브라우저에서 nexa-local-backup-YYYYMMDD.json 다운로드(서버 전송 없음)
    또는 압축된 문자열을 클립보드에 복사(파일을 못 옮기는 환경용)

[새 도메인]
 3) 첫 방문 시(로컬 기록이 비어 있고, 이전 기록 파일이 있다고 알려 온 경우) 부드러운 안내
    "이전 주소에서 쓰던 기록이 있나요? 파일을 고르거나 붙여 넣으면 불러옵니다." [나중에]
 4) 파일 선택 / 붙여넣기 → 미리보기
    "즐겨찾기 8개 · 코드 사용 기록 21개 · 숙제 1개 화면 … (총 n개 키, mm KB)"
    대상을 고르고 [병합(권장)] [덮어쓰기] 선택 → [불러오기]
 5) 결과: "적용 n개 · 건너뜀 m개 · 백업 저장됨" + [복원 전으로] [확인]
 6) 언제든 설정(또는 MY 화면 하단)에서 [기록 내보내기] / [기록 불러오기] 다시 가능
```

보조 흐름:
- **같은 origin 안에서 경로만 바뀌는 경우**(예: `goldmir-95.github.io/Partner/` → 루트)는 localStorage 가 자동 공유되므로 내보내기 불필요.
- **이전 도메인을 계속 열 수 있는 기간**: 배너를 30~90일 두고, 내보내기 버튼을 누르기 전까지 새 도메인의 같은 화면이 로컬 기록이 비어 있음을 감지하면 안내합니다(로컬 기록에 플래그 `nexa:onboarded:v1` 이 없음 = 신규 판정).
- **개인정보**: 파일에는 광고 ID·IP·계정이 없습니다. 검색어(최근 검색어)·즐겨찾기 같은 취향 정보가 들어 있으므로 "이 파일은 내 기록이며 남에게 주지 마세요" 한 줄을 안내합니다.

## 6. 구현 시 손대는 곳 (후속 작업용 메모)

- 새 파일 `site/static/js/nexa-backup.js` (IIFE, 의존성 없음): `NEXA_BACKUP.export()`, `.parse(text)`, `.apply(pack, {mode})`, `.restoreBackup()`.
- 내보내기/불러오기 UI: 공통 설정 영역(예: `/my/` 하단 카드) 또는 이전 공지에서 링크. `site/extra/*` 편집이 필요하면 도구 담당과 조율.
- 회귀: `tests/run_js_tests.py` 에서 sandbox `localStorage` 로 내보내기→초기화→불러오기 왕복, 손상 파일 거부, 병합/덮어쓰기, 허용 밖 키 무시 테스트.
- 방침 문구 반영: `docs/privacy-policy-draft.md` §2 "도메인 주소가 바뀌면…" 문단.
