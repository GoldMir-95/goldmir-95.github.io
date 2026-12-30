# 232-A — tierq.pages.dev Googlebot UA 엣지 실측 · 운영 분석 SQL 참조 · 메이플 통합검색 11번째 소스(831→902)

> 232-A · 2026-12-30 KST · 기준 `origin/source` `111ac10c0535562c9b4fc056324c7d7498043c3d` · 브랜치 `feat/232a-sitemap-edge-stale-tests-maple-search`
> 짝 문서: `docs/229a-guide-freshness-and-ops-sql.md` (229-A · PR #402 · 운영 분석 SQL 2종과 현행 스키마 검증)
> 이 문서는 실측 기록 1건과 참조만 적는다. `data/guides/**`·운영 SQL·`site/extra/**`·`site/static/**`·`scripts/build.py` 는 수정 0건.

## 0. 요약

1. **Googlebot UA 엣지 실측** — 2026-12-30 16:34 KST(07:34 UTC) 외부 네트워크에서 `https://tierq.pages.dev/sitemap.xml` · `robots.txt` 를 Googlebot UA 로 요청: 둘 다 **HTTP/2 200** · `content-type` 정상(XML / text/plain) · `server: cloudflare` · `cf-ray` 존재 · **WAF 차단 헤더(`cf-mitigated`) 없음**. sitemap 은 90,598 B · `<url>` **155개**.
2. **운영 분석 SQL 2종은 복사하지 않고 참조한다** — ① 결과 0건 검색어 TOP 20 ② 14일 KST 재검색률(관찰 완료 브라우저 코호트)의 본문·검증은 `docs/229a-guide-freshness-and-ops-sql.md` §2 에 그대로 두고, 이 문서에는 SQL 코드 블록을 두지 않는다(`tests/232a` 가 이 문서에 SQL 펜스 블록이 0개임을 확인).
3. **통합검색 10 → 11소스** — 메이플스토리 보스 56행·직업 15행(71항목)을 `data/maplestory/maple-data.json`(허브 `#maple-data` 추출 사본)으로 편입, 기존 831건 → **902건**. 보스 줄임말(카벨·스데·루윌·검마·세렌·칼로스·카링 등)과 TFT 아이템 약어 보충을 함께 넣었다(§3).

---

## 1. tierq.pages.dev Googlebot UA 엣지 실측

### 1.1 요청 (2026-12-30 07:34:00 UTC · 16:34 KST)

```bash
curl -sSI -A "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" \
  https://tierq.pages.dev/sitemap.xml
curl -sSI -A "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" \
  https://tierq.pages.dev/robots.txt
```

### 1.2 응답 헤더 실측

| URL | 상태 | `content-type` | `server` | `cf-ray` | WAF 차단 | 그 밖의 헤더 |
|---|---|---|---|---|---|---|
| `/sitemap.xml` | `HTTP/2 200` | `application/xml; charset=utf-8` | `cloudflare` | `a71f5c0ebf0a96ba-PDX` | **없음**(`cf-mitigated` 헤더 0) | `cache-control: public, max-age=0, must-revalidate` · `etag: "4e51ab3980d806dada63ee977e543a16"` · `access-control-allow-origin: *` · `x-content-type-options: nosniff` · `x-frame-options: SAMEORIGIN` · `referrer-policy: strict-origin-when-cross-origin` · `report-to`(cf-nel) · `alt-svc: h3=":443"; ma=86400` |
| `/robots.txt` | `HTTP/2 200` | `text/plain; charset=utf-8` | `cloudflare` | `a71f5c0f399a4afe-PDX` | **없음**(`cf-mitigated` 헤더 0) | `cache-control: public, max-age=0, must-revalidate` · `etag: "5dd0482e5630bcc40516939dcbdd3bb2"` · `access-control-allow-origin: *` · `x-content-type-options: nosniff` · `x-frame-options: SAMEORIGIN` · `referrer-policy: strict-origin-when-cross-origin` · `report-to`(cf-nel) · `alt-svc: h3=":443"; ma=86400` |

### 1.3 본문 실측 (GET · 같은 Googlebot UA)

- **`/sitemap.xml`** — `200` · `90,598` B · `application/xml; charset=utf-8` · `<url>` **155개** · 첫 URL 은 `https://tierq.pages.dev/silver-palace/`(lastmod `2026-12-28`). `xmlns:xhtml`·`xmlns:image` 선언 정상.
- **`/robots.txt`** — 5줄:

  ```text
  User-agent: *
  Allow: /
  Disallow: /api/

  Sitemap: https://tierq.pages.dev/sitemap.xml
  ```

- **판정** — Googlebot UA 가 Cloudflare 엣지에서 차단(403·`cf-mitigated`)되지 않고 `200` + 올바른 MIME 으로 내려온다. robots.txt 의 `Sitemap:` 이 `https://tierq.pages.dev/sitemap.xml` 을 가리킨다.
- **한계** — 이 실측은 이 작업 환경에서 나가는 외부 네트워크 1곳(Cloudflare `PDX` 엣지)의 1회 관찰이다. Google 검색엔진 실제 크롤러의 접근 로그·GSC 색인 결과는 아니다(그 확인은 GSC 에서 한다).

---

## 2. 운영 분석 SQL 2종 — `docs/229a-guide-freshness-and-ops-sql.md` 참조 (복사 없음)

229-A(PR #402)에서 완료한 운영 분석 SQL 은 **아래 위치를 그대로 본다**. 이 문서에는 같은 SQL 을 다시 적지 않는다.

| SQL | 229-A 문서 위치 | 검증 |
|---|---|---|
| ① 결과 0건 검색어 TOP 20 (최근 14일 KST 창 · `is_test = false` · `results = 0`) | `docs/229a-guide-freshness-and-ops-sql.md` §2.2 | `tests/229a/test_229a_ops_sql_and_guide_freshness.py` — pglast 단일 SelectStmt · `public.search_events` 8열 대조 |
| ② 14일 KST 재검색률 (관찰 완료 브라우저 코호트 · `is_test = false`) | `docs/229a-guide-freshness-and-ops-sql.md` §2.3 | 같은 테스트 · 스키마 기준선은 §2.1 |
| 현행 스키마 기준선(`001` + `006`) · 읽는 법 계약 | `docs/229a-guide-freshness-and-ops-sql.md` §2.1 · §2.4 | — |

- 실행 한계도 229-A 문서와 같다: 이 환경에는 PostgreSQL 서버가 없어 **정적 파싱 + 마이그레이션 컬럼 대조**까지 검증했고 실제 실행 결과는 이 문서로 확인하지 않는다.

---

## 3. 이번 232-A 실행 메모 (같은 PR)

### 3.1 메이플스토리 통합검색 편입 — 10 → 11소스 · 831 → 902건

- **원본 확인** — `data/maplestory/**` 는 기준 커밋에 존재하지 않았다. 메이플 데이터의 실제 원본은 `site/extra/maplestory/index.html` 의 `<script id="maple-data">`(`bosses` 56행 · `jobs` 15행 · `classes` 5 · `routine` 9 · `patch 1.2.422(5)`)이며, 기존 문서(`docs/099a-next-seo-data.md`·`docs/218a-arc-search-and-lol-maple-ssot.md`)도 "지금은 허브 `#maple-data`의 `bosses`가 SSOT"라고 적고 있다. `site/extra/**` 는 병렬 작업 중이라 수정하지 않고, **읽기 전용 추출 사본**을 `data/maplestory/maple-data.json`(21,753 B)으로 새로 두었다(`source: "site/extra/maplestory/index.html#maple-data"` · `extracted_at: "2026-12-30"`). `tests/232a` 가 이 사본의 `bosses`·`jobs`·`patch` 가 허브 `#maple-data` 와 **깊은 동등**임을 검사해 드리프트를 잡는다(허브가 바뀌면 사본을 다시 뽑는다).
- **소스·필드** — `UnifiedSourceKey` `"maplestory"` · `UNIFIED_DATA_FILES.maplestory = "maplestory/maple-data.json"` · `UNIFIED_GAMES` 에 `"maplestory"`(라벨 `메이플스토리`) · `UNIFIED_TYPES` 에 `"maple"`(라벨 `메이플스토리`) · 빌더 `buildMaplestoryItems(bosses, jobs, patch)`.
  - 보스 56행: `id = maplestory:boss:<보스명>-<난이도>` · `title = 보스명` · `subtitle = 메이플스토리 · 보스 · <난이도> · Lv.<lv>` · `href = /maplestory/#tab-boss` · `meta = { cat:"boss", difficulty, difficulty_key, lv, crystal, max_party, cycle, patch }`.
  - 직업 15행: `id = maplestory:job:<id 슬러그>`(f/p→f-p · i/l→i-l) · `title = 직업명` · `subtitle = 메이플스토리 · 직업 · <계열> · <주스탯>` · `href = /maplestory/#tab-jobs` · `meta = { cat:"job", job_id, class, class_key, patch }`.
  - 같은 보스의 난이도 행은 별도 아이템이다(결정석 `v`·파티 인원 `max`·월간 `cyc` 가 난이도별로 다르다). 56 + 15 = **71항목** → 831 + 71 = **902건 · 11/11 ok**.
- **동반 갱신** — `unified-search-bundled.ts` 정적 import · `sync-search-data.mjs` `EXTRA_SEARCH_DATA_FILES` 3번째 항목 · 테스트 `175a`·`195a`·`201a`·`202a`·`212a`·`213a`·`214a`·`218a`·`228a` 의 고정 건수/소스 수(831→902 · 10→11소스).

### 3.2 한국 게이머 줄임말 별칭

- **보스**(`MAPLESTORY_BOSS_KO_ALIASES`, 키 `<보스명>|<난이도>`, 실제 편입된 행에만): `카벨`(카오스 벨룸) · `카쿰`(카오스 자쿰) · `카파풀`(카오스 파풀라투스) · `하매`(하드 매그너스) · `가엔슬`(가디언 엔젤 슬라임) · `스데`(하드 스우·하드 데미안 두 행에 기신) · `루윌`·`하루윌`(하드 루시드·하드 윌 두 행) · `검마`(하드 검은 마법사) · `익검마`(익스트림 검은 마법사) · `세렌`(선택받은 세렌 3난이도) · `칼로스`(감시자 칼로스 4난이도). `카링`·`자쿰`·`스우` 등 제목 자체가 짧은 이름은 적지 않는다(초성·접두는 엔진이 자동 파생).
- **직업**(`MAPLESTORY_JOB_KO_ALIASES`): `불독`·`썬콜`·`닼나`·`팔라`·`보마`·`패파`·`나로`·`섀도`·`듀블`·`캐논`.
- **TFT 아이템**(`TFT_ITEM_KO_ALIASES`): `구인수`·`인피`·`쇼진`·`워모그`·`가갑` 은 이미 `data/tft/items.json` 의 `aliases` 에 있어 그대로 1단계 정확 일치로 잡힌다(재기재 없음). items.json 에 없어 2단계 접두로만 잡히거나 빠져 있던 `무한`(무한의 대검) · `구인`(구인수의 격노검) · `워모`(워모그의 갑옷) · `레드`(붉은 덩굴정령) · `데스캡`(라바돈의 죽음모자) 5건만 보충했다.
- **무회귀** — `퀸`(1위 `arc-raiders:enemy:queen` → 2위 `lol:champion:Quinn`) · `케틀`(1위 `arc-raiders:weapon:kettle`) · 초성 `ㅋㅌ` 상위 2(ARC 케틀·칸토) · `블츠`·`트페`·초성 `ㅂㅊ` 1위 Blitzcrank · 초성 `ㅇㅅ` 1위 Ashe · 초성 `ㅌㅈ` 1위 탐정 · 초성 `ㄹㅅㅇ` 30건 유지.

### 3.3 스테일 테스트 4종(069e·071e·072e·073e) 정합

- 12-22 만료 쿠폰이 실버 팰리스 허브에서 정적 만료 상태로 정리되면서(활성 쿠폰 코드 `SILVERPALACE1214` 0건 · `data-coupon-expiry` 만료 카드 2장 · 메타/JSON-LD 쿠폰 문구 제거) 아래 4종의 기대값이 현행 마크업과 어긋났다.
  - `069e`: `data-coupon-expiry` 3→2(만료 카드 2장) · 칩 강등 문자열 `쿠폰 (만료) <코드>`.
  - `071e`: 메타 강등 셀렉터(코드에서 제거) → 정적 메타·본문 쿠폰 코드 잔존 0 검사로 대체 · 하네스의 메타 만료 항목 제거.
  - `072e`: JSON-LD 강등(코드에서 제거) → 정적 JSON-LD 유지 + 정적 만료 상태 검사 · 은 카드 강등 경계·멱등 하네스로 축소.
  - `073e`: 정적 활성 표기 기대 → 정적 만료 상태 검사 · LD 설명 강등 항목 제거.
- 4종 모두 **모듈 레벨 `sys.exit` 제거**: 본문을 `run_checks()` 로 감싸고 `test_<id>_aligned()` pytest 함수 + `if __name__ == "__main__": sys.exit(...)` 로 바꿨다. `pytest` 수집 가능 · 직접 실행 PASS · node 경로는 `NEXA_NODE` → `PATH` → `/workspace/tools/node/bin/node` 순으로 찾는다.

---

## 4. 한계 · 후속

- `scripts/build.py` 는 수정 금지라 `data/maplestory/maple-data.json` 은 정적 `dist/` 로 복사되지 않는다(통합검색은 Next.js `/api/search/unified` 가 `data/**` 또는 `nextjs-app/.generated-search-data/` 를 읽는다). 정적 빌드에 메이플 데이터가 필요해지면 `build.py` 쪽 별도 작업이 필요하다.
- 허브 `#maple-data` 가 바뀌면(보스 추가·난이도 변경·패치 갱신) `data/maplestory/maple-data.json` 을 다시 추출해야 한다 — `tests/232a` 의 허브 동등 검사가 불일치를 잡는다.
- Googlebot 엣지 실측은 1회·1지역(PDX) 관찰이며 GSC 색인 결과가 아니다.
