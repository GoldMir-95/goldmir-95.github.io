# 280-A — 성장 이벤트 계측(`#466`) 실배포 직후 1-PR 부착 맵

> **280-A · 2027-01-02 KST · Pickle**
> 기준 `origin/source` **`15350dbf86a557402b442f6c2de75245364dc450`** · 작업 브랜치 `feat/280a-global-hubs-and-tracking-plan`
> 전제: **PR #466**(`277-A` — `site/static/js/tierq-277a-events.js` · `scripts/audit_seo_growth.py` · `docs/277a-growth-events-and-seo-audit.md` · `tests/277a/…`, HEAD `ea314dc9b739a2ef24fdd06c635bcf6a75ae5bdc`)이 먼저 실배포된 뒤, 이 문서대로 **다음 1개 PR**에서 계측을 켠다.
> **이 문서는 지도(설계) 전용 — 기준 커밋에 이벤트 모듈은 없다(기존 파일 수정 0).** 277-A 산출물이라는 표시가 붙은 경로는 기준 커밋에 없다.

---

## 0. 한 장 요약

| 항목 | 값 |
|---|---|
| 모듈 | `site/static/js/tierq-277a-events.js`(PR #466) — `window.TIERQ_TRACK` · 클릭 위임(`data-tq-event` / `data-tq-prop`) · `data-tq-skip` |
| 허용 이벤트 8종 | `quick_copy` · `share_click` · `coupon_copy` · `team_code_copy` · `summoner_search` · `calc_use` · `outbound_click` · `tab_switch` (목록 밖 이름은 기록·전송 0) |
| 부착 지점 | **25곳**(표 §2) — 그중 정적 HTML 14 · JS 템플릿 문자열 8 · 생성 페이지 템플릿(파이썬) 3 |
| 부착 불필요(자동) | 외부 `<a href="https://…">` 클릭은 모듈이 알아서 `outbound_click {host, surface:"link"}` 로 기록(표 §2.4) |
| 전송 | `window.TIERQ_TRACK_ENDPOINT` 미설정 → **네트워크 0** · `localStorage["tierq:events:v1"]` 카운트만 |
| 켜는 법 | ① `site/templates/base.html` 스크립트 1줄 ② `scripts/build.py` `build_extra()`가 독립 허브에 같은 스크립트 주입(GA4 주입 자리) ③ endpoint 부트스트랩 1줄(기존 `<meta name="nexa-events-api">` 재사용) ④ `POST /api/events/growth` 라우트 + `growth_events` 테이블 |
| 개인정보 | 소환사명(`riotId`)·검색어·코드 값·덱 이름·챔피언 검색어를 **prop 값으로 절대 넣지 않는다**(전부 열거형). 상세 §3 |

---

## 1. 1-PR 스위치 ON — 파일·줄·할 일

| # | 파일 | 위치(기준 커밋) | 할 일 |
|---|---|---|---|
| 1 | `site/templates/base.html` | L170(`nexa-168-169b.js`) 다음, L171 `{{SCRIPTS}}` 앞 | `<script src="{{BASE}}/assets/js/tierq-277a-events.js?v={{BUILD_ID}}" defer></script>` 1줄 |
| 2 | `scripts/build.py` | `build_extra()` 안 GA4 주입 **L7734~L7736** 옆 | 독립 허브 HTML `</body>` 앞에 같은 `<script defer src="…/assets/js/tierq-277a-events.js?v={build_id}">` 주입 (새 메서드 1개, GA4 와 같은 자리) |
| 3 | `scripts/build.py` | `events_api_meta()` **L2693** · `EVENTS_API_META_NAME` **L205** · `events_api_prod_origin()` **L219** | endpoint 부트스트랩을 스크립트 앞에 1줄 — 아래 스니펫. **운영 호스트 빌드에서만** meta 가 심어지므로 로컬·미리보기는 endpoint `""` → 네트워크 0 |
| 4 | `nextjs-app/src/app/api/events/growth/route.ts` | 신규 | `POST /api/events/growth` — `nextjs-app/src/app/api/events/pageview/route.ts`(278행) 패턴 그대로(Origin 화이트리스트·본문 ≤2KB·서버 재검증·202 폴백) |
| 5 | `nextjs-app/src/lib/analytics.ts` | `recordPageView()` **L282** 옆 | `GROWTH_EVENTS_TABLE = "growth_events"` · `recordGrowthEvent(input)` (service_role INSERT, 같은 `withTimeout` 안전 폴백) |
| 6 | `supabase/growth_events.sql` | 신규(제안 DDL) | `public.growth_events` + RLS 기본 거부 + 인덱스(§4.2) |
| 7 | 표 §2 의 25곳 | 아래 표 | `data-tq-event` / `data-tq-prop` 속성 부착 |

**③ endpoint 부트스트랩(스크립트 1줄 앞에)**

```html
<script>window.TIERQ_TRACK_ENDPOINT=(function(m){return m&&m.content?String(m.content).replace(/\/+$/,"")+"/api/events/growth":"";})(document.querySelector('meta[name="nexa-events-api"]'));</script>
<script src="{{BASE}}/assets/js/tierq-277a-events.js?v={{BUILD_ID}}" defer></script>
```

- `meta[name="nexa-events-api"]` 는 `events_api_meta()`(`scripts/build.py:2693`)가 운영 호스트 빌드에서만 심는다(`is_production_hostname`, `inject_search_api_meta()` `2699` → `build_extra()` 호출 `7728`). 값은 `API_ORIGIN` 또는 `https://goldmir-95-github-io.vercel.app`(`scripts/build.py:210`~`220`); 12-29 전환 뒤 `API_ORIGIN=https://tierq-api.vercel.app`.
- 그래서 **API 호스트의 단일 소스는 meta** — 라우트 주소를 빌드에 하드코딩하지 않는다(기존 `chrome.js` `eventsApiOriginMeta()` `site/static/js/chrome.js:576`~`596` 과 같은 규칙).
- 모듈은 `defer` → 문서 파싱 뒤 실행, 클릭 위임 리스너는 캡처 단계(`onClick`)라 인라인 `onclick="setTab(...)"` 보다 먼저 잡는다.

---

## 2. 부착 맵 25곳 (전환 · 재방문 핵심 버튼)

> `data-tq-prop` 은 모듈 허용 축약형 `k=v;k=v`(또는 JSON). 값은 **열거형 단어만** — `game` · `tab` · `tool` · `surface`(4개). 금지 키·값 규칙은 §3.
> "소스" 는 기준 커밋 줄번호. `JS 템플릿` = 인라인 `<script>` 안 문자열 리터럴로 버튼을 만드는 곳(그 리터럴에 속성 추가), `생성 템플릿` = 파이썬 f-string.

### 2.1 표 — 25곳

| # | 페이지 | 셀렉터 | 소스(파일:줄) | 이벤트 | `data-tq-prop` | 부착 |
|---|---|---|---|---|---|---|
| T1 | `/tft/` 탭 4종 | `#tab-decks` `#tab-items` `#tab-aug` `#tab-guide` | `site/extra/tft/index.html:1508`~`1511` | `tab_switch` | `game=tft;tab=decks;surface=hub_tab` (각 버튼 `tab=` 만 교체: `items`·`aug`·`guide`) | 정적 |
| T2 | `/tft/` 아이템 조합 — 조합 링크 복사 | `#m1a-share-calc` | `site/extra/tft/index.html:1638` | `share_click` | `game=tft;tool=item_combiner;surface=calc_bar` | 정적 |
| T3 | `/tft/` 덱 상세 — 팀 플래너 코드 복사 | `.t257-copy[data-t257-copy]` | `site/extra/tft/index.html:5632` | `team_code_copy` | `game=tft;surface=deck_modal` | JS 템플릿 |
| T4 | `/tft/` 덱 상세 — 한줄 요약 복사 | `#dg-quick-copy` | `site/extra/tft/index.html:6366` | `quick_copy` | `game=tft;tool=deck;surface=deck_modal` | JS 템플릿 |
| T5 | `/tft/` 덱 상세 — 공유 패널 열기 | `#dg-share` | `site/extra/tft/index.html:6368` | `share_click` | `game=tft;surface=deck_modal` | JS 템플릿 |
| T6 | `/tft/` 덱 상세 — 공유문 복사 | `#dg-share-copy` | `site/extra/tft/index.html:6382` | `share_click` | `game=tft;surface=deck_share` | JS 템플릿 |
| T7 | `/tft/` 아이템 조합 — 완성템 선택 | `.combo[data-n]` | `site/extra/tft/index.html:6117` | `calc_use` | `game=tft;tool=item_combiner;surface=combo_list` | JS 템플릿 |
| T8 | `/tft/` 아이템 조합 — 재료 선택 | `.comp-btn[data-k]` | `site/extra/tft/index.html:5929` | `calc_use` | `game=tft;tool=item_combiner;surface=component` | JS 템플릿 |
| T9 | `/tft/` 덱 비교 — 비교 링크 복사 | `button[onclick="m1aShareCompare(this)"]` | `site/extra/tft/index.html:5440` | `share_click` | `game=tft;tool=deck_compare;surface=compare_bar` | JS 템플릿 |
| L1 | `/lol/` 탭 4종 | `#tab-mayhem` `#tab-solo` `#tab-roster` `#tab-lck` | `site/extra/lol/index.html:1718`~`1721` | `tab_switch` | `game=lol;tab=mayhem;surface=hub_tab` (각 버튼 `tab=` 만 교체: `solo`·`roster`·`lck`) | 정적 |
| L2 | `/lol/` 소환사 전적검색 — 조회 | `.t251b-submit` (form `#tierq-251b-summoner` L1755 안, input `name="riotId"` L1758) | `site/extra/lol/index.html:1760` | `summoner_search` | `game=lol;surface=summoner_form` — **입력값·소환사명 넣지 않음** | 정적 |
| L3 | `/lol/` 증바람 비교기 — 결과 요약 복사 | `button[onclick="copyCompareSummary()"]` | `site/extra/lol/index.html:1879` | `quick_copy` | `game=lol;tool=augment_compare;surface=pick` | 정적 |
| L4 | `/lol/` 증바람 비교기 — 공유하기 | `button[onclick="shareCompare()"]` | `site/extra/lol/index.html:1880` | `share_click` | `game=lol;tool=augment_compare;surface=pick` | 정적 |
| L5 | `/lol/` 팀 조합 도구 — 보기 전환 4종 | `.c074-seg [data-c074-seg]` (`team`·`counter`·`ally`·`flex`) | `site/extra/lol/index.html:1945`~`1948` | `tab_switch` | `game=lol;tab=team_builder;surface=c074_seg` (각 버튼 `tab=` 는 `team`/`counter`/`ally`/`flex` 중 — 공통 `surface=c074_seg` 유지) | 정적 |
| L6 | `/lol/` 솔로 랭크 — 포지션 칩 5종 | `button[data-solo-pos]` (`top`·`jungle`·`mid`·`adc`·`support`) | `site/extra/lol/index.html:2104`~`2108` | `tab_switch` | `game=lol;tab=solo_position;surface=solo_tab` | 정적 |
| G1 | `/genshin/` 탭 4종 | `#tab-roster` `#tab-guide` `#tab-reactions` `#tab-codes` | `site/extra/genshin/index.html:928`~`934` | `tab_switch` | `game=genshin;tab=roster;surface=hub_tab` (각 버튼 `tab=` 만 교체: `guide`·`reactions`·`codes`) | 정적 |
| G2 | `/genshin/` 파티 빌더 — 파티 구성 복사 | `button[onclick="copyParty()"]` | `site/extra/genshin/index.html:1285` | `quick_copy` | `game=genshin;tool=party;surface=party_builder` | 정적 |
| G3 | `/genshin/` 파티 빌더 — 파티 링크 복사 | `button[onclick="copyPartyLink()"]` | `site/extra/genshin/index.html:1288` | `share_click` | `game=genshin;tool=party;surface=party_builder` | 정적 |
| G4 | `/genshin/` 파티 빌더 — 파티 결과 공유 | `button[onclick="shareParty()"]` | `site/extra/genshin/index.html:1289` | `share_click` | `game=genshin;tool=party;surface=party_builder` | 정적 |
| G5 | `/genshin/` 리딤 코드 — 확인된 코드 전부 복사 | `button[onclick="copyAllCodes()"]` | `site/extra/genshin/index.html:1332` | `quick_copy` | `game=genshin;tool=codes;surface=codes_panel` | 정적 |
| C1 | `/codes/` 탭 3종 | `#tab-active` `#tab-expired` `#tab-howto` | `site/extra/codes/index.html:943`~`945` | `tab_switch` | `game=codes;tab=active;surface=hub_tab` (각 버튼 `tab=` 만 교체: `expired`·`howto`) | 정적 |
| C2 | `/codes/` 코드 카드 복사(런타임 생성) | `.code-btn[data-copy]` | `site/extra/codes/index.html:1831` | `coupon_copy` | `game=<g>;surface=codes_hub` (`<g>` 는 카드의 `c.g` — `genshin`·`starrail`·`wuwa`·`silver-palace`·`pokemon`) | JS 템플릿 |
| P1 | `/codes/{genshin,starrail,wuwa}/` 코드 카드 복사 | `.cp-code-btn[data-copy]` | `scripts/coupon_pages.py:780` | `coupon_copy` | `game=<g>;surface=cp_page` (`<g>` 는 이 페이지의 게임) | 생성 템플릿 |
| M1 | `/maplestory/boss-crystal-calculator/` 프리셋 3종 | `button[data-tc-maple-preset]` (`ex13`·`top12`·`clear`) | `scripts/tool_content.py:1412`~`1414` | `calc_use` | `game=maplestory;tool=boss_crystal;surface=preset_ex13` (`preset_top12`·`preset_reset` 로 교체) | 생성 템플릿 |
| M2 | `/maplestory/boss-crystal-calculator/` 보스 체크박스 | `input[type="checkbox"][data-tc-maple-boss]` | `scripts/tool_content.py:1351` | `calc_use` | `game=maplestory;tool=boss_crystal;surface=boss_check` | 생성 템플릿 |

**행 수 = 25** (T 9 · L 6 · G 5 · C 2 · P 1 · M 2).

### 2.2 정확한 HTML/템플릿 스니펫 (속성 부착 예시)

```html
<!-- T1: 정적 탭 (site/extra/tft/index.html:1509) -->
<button type="button" class="nx-tab" role="tab" id="tab-items" … aria-controls="view-items" onclick="setTab('items')"
        data-tq-event="tab_switch" data-tq-prop="game=tft;tab=items;surface=hub_tab">…</button>
```

```js
/* T3: JS 템플릿 (site/extra/tft/index.html:5632) */
if (code) return '<button type="button" class="t257-copy" data-t257-copy="' + esc(d.id) + '" data-tq-event="team_code_copy" data-tq-prop="game=tft;surface=deck_modal"'
```

```python
# P1: 생성 템플릿 (scripts/coupon_pages.py:780)
f'<button type="button" class="cp-code-btn" data-copy="{_esc(ccode)}" data-tq-event="coupon_copy" data-tq-prop="game={_esc(g)};surface=cp_page" …>'
```

```python
# M1: 생성 템플릿 (scripts/tool_content.py:1412)
<button type="button" class="tc-btn" data-tc-maple-preset="ex13" data-tq-event="calc_use" data-tq-prop="game=maplestory;tool=boss_crystal;surface=preset_ex13">예시 13종</button>
```

- **동적 props 가 필요한 곳**: C2(`game=<g>`)·P1(`game=<g>`)·L5(`tab=` 4종)·L6·T1/G1/L1(탭별 `tab=`) 만. 정적 HTML 에서는 `data-tq-prop` 문자열을 버튼마다 직접 쓴다.
- **같은 요소에 `data-tq-event` 가 있으면 자동 `outbound_click` 은 발동하지 않는다**(모듈 `onClick`: `data-tq-event` 요소를 먼저 찾고 `return`). 그래서 외부로 나가는 버튼은 §2.4 예외를 빼고 `data-tq-event` 를 붙이지 않는다.
- `data-tq-prop` 문자열은 모듈 `parsePropAttr()` 이 `;`/`,` 로 나눠 `k=v` 로 읽는다(JSON `{…}` 도 가능).

### 2.3 붙이지 말아야 할 곳 (의도 제외)

| 대상 | 이유 |
|---|---|
| 소환사 검색 입력 `input[name="riotId"]`(`site/extra/lol/index.html:1758`) · 결과 영역 `.t251b-out`(L1763) | 입력값 = 개인정보(라이엇 ID). 클릭 대상도 아니다 |
| 챔피언 검색 `#champ-q`(L1786) · 로스터 검색 `#roster-q`(L2015) | 검색어 텍스트 |
| 코드 값 `[data-copy]` 의 값 자체 | prop 에는 `game` 만. 코드 문자열은 DOM 속성에만 |
| `#theme-btn`(tft L1500) · `.nx-nav-toggle`(L1498) · `#b069-top`(L1861) | 탐색/UI 보조 — 신호 잡음 |
| `data-tq-skip` 추천 | 민감 영역(소환사 검색 폼 전체 `#tierq-251b-summoner` L1755)에 `data-tq-skip` 을 둘 필요는 없다(클릭 자식에 `data-tq-event` 없음 → 기록 0). 다만 나중에 그 안에 이벤트를 붙일 때를 대비해 **`data-tq-skip` 을 입력·결과 컨테이너에 미리 박아 두는 것은 안전**하다 |

### 2.4 자동 `outbound_click` (부착 불필요 — 참고 예)

모듈이 문서 캡처 클릭에서 `a[href^=http]` 중 **다른 호스트**만 `outbound_click {host, surface:"link"}` 로 자동 기록한다(같은 호스트·`mailto:`·`tel:` 무시). 예:

| 예시 셀렉터 | 소스 | 클릭 시 |
|---|---|---|
| `a[href^="https://jeungba.gg"]` | `site/extra/lol/index.html:1888` · `2088` · `2217` | `host=jeungba.gg` |
| `a[href^="https://op.gg"]` | `site/extra/tft/index.html:1801` · `1852` | `host=op.gg` |
| `a[href^="https://teamfighttactics.leagueoflegends.com"]` | `site/extra/tft/index.html:1521` · `1849` | `host=teamfighttactics.leagueoflegends.com` |
| `a.cp-redeem` (공식 교환 페이지) | `scripts/coupon_pages.py:764` | `host` 만(경로·코드 없음) |

---

## 3. 개인정보 가드 — 절대 금지 props

모듈 자체가 막지만(키 차단 + 값 검사), **부착하는 쪽이 먼저 지킨다**.

### 3.1 금지 키(모듈 `PII_KEY` 와 동일) — 이름 일부라도 걸리면 값째 버림

`email` `e_mail` `mail` `phone` `tel` `mobile` `name` `user` `uid` `summoner` `nick` `handle` `account` `address` `addr` `birth` `ssn` `rrn` `card` `pass` `pwd` `secret` `token` `auth` `cookie` `session` `device` `ip` `query` `keyword` `search` `text` `content` `message` `msg` `note` `comment` `title` `code` `q`

### 3.2 금지 값 — 값 안에 있으면 버림

- `@`(이메일) · `://` · `//` · `/` · `?`(URL·경로·쿼리)
- 9자리 이상 숫자열(전화·주민·카드)
- 문자열은 48자 절단 전에 위 검사 — 그래도 **넣지 않는다**

### 3.3 쓸 수 있는 prop(이 문서의 전부)

| 키 | 허용 값(열거형) |
|---|---|
| `game` | `tft` · `lol` · `genshin` · `codes` · `genshin`/`starrail`/`wuwa`/`silver-palace`/`pokemon`(쿠폰 페이지) · `maplestory` · `unknown` |
| `tab` | `decks` `items` `aug` `guide` · `mayhem` `solo` `roster` `lck` · `team_builder` `solo_position` · `reactions` `codes` · `active` `expired` `howto` |
| `tool` | `item_combiner` · `deck` · `deck_compare` · `augment_compare` · `party` · `codes` · `boss_crystal` |
| `surface` | `hub_tab` `calc_bar` `deck_modal` `deck_share` `combo_list` `component` `compare_bar` `summoner_form` `c074_seg` `solo_tab` `party_builder` `codes_panel` `codes_hub` `cp_page` `preset_ex13` `preset_top12` `preset_reset` `boss_check` |

- **절대 금지 예**: `data-tq-prop="summoner=Hide on bush#KR1"` · `q=애쉬` · `code=HAPPYNEWYEAR` · `deck=전쟁기계 애쉬 리롤` · `title=…`. (모듈이 버리긴 하지만, 속성에 적는 순간 DOM·리포트에 남는다)
- 소환사 검색의 **성공/실패(`result`)** 는 clicks 로 못 얻는다 → 원하면 `site/static/js/tierq-251b-lol-summoner.js` 의 `search()` 결과 분기(`tierq-251b-lol-summoner.js:205`~`228`)에서 `TIERQ_TRACK.track("summoner_search",{game:"lol",result:"ok|not_found|error",surface:"summoner_form"})` 를 한 번 더 호출(2번째 이벤트). 이 경우 L2 의 `data-tq-event` 는 떼고 JS 호출로 일원화한다(중복 카운트 방지). **MVP 는 L2 클릭만.**

---

## 4. 수집: `POST /api/events/growth` (Vercel) + Supabase `growth_events`

### 4.1 라우트 (권장 = Vercel, 이유: API 호스트가 이미 Vercel·CORS 패턴 존재)

- 파일: `nextjs-app/src/app/api/events/growth/route.ts` (**신규 제안**)
- 기준 패턴: `nextjs-app/src/app/api/events/pageview/route.ts` — `CORS_ALLOWED_ORIGINS`(tierq.pages.dev·tierq-api.vercel.app·localhost 포함) · `OPTIONS` preflight · `withCors()` · `dynamic = "force-dynamic"` · `runtime = "nodejs"` · 5xx 금지 202 안전 폴백.
- 검증: `v === 1` · `e` 가 허용 8종 · `p` 키/값 PII 규칙 재검사(§3.1·§3.2) · `path` `^/[^\s]*$`·`?`/`#` 없음·≤200자 · `lang` ∈ `ko`/`en`/`zh-Hant` · 본문 ≤ 2KB.
- 저장: `recordGrowthEvent()` (`nextjs-app/src/lib/analytics.ts` — 신규 함수) → Supabase service_role INSERT 만. 실패 시 `202 { ok:true, stored:false }`.
- **Cloudflare Pages Functions 대안은 지금 쓰지 않는다**: 저장소에 `functions/`·`wrangler.*` 가 없다(실측 0). Pages 가 `dist/` 정적 배포만 하고 API 는 Vercel(`tierq-api.vercel.app`)이 단일 창구 — `nexa-events-api` meta 도 그 호스트를 가리킨다.

### 4.2 Supabase DDL (제안 · 미적용)

```sql
-- supabase/growth_events.sql  (신규 제안)
create table if not exists public.growth_events (
  id         bigserial   primary key,
  created_at timestamptz not null default now(),
  event_name text        not null check (event_name in
    ('quick_copy','share_click','coupon_copy','team_code_copy',
     'summoner_search','calc_use','outbound_click','tab_switch')),
  props      jsonb       not null default '{}'::jsonb check (pg_column_size(props) <= 1024),
  path       text        not null check (char_length(path) between 1 and 200 and path ~ '^/[^\s]*$' and path !~ '[?#]'),
  lang       text        not null default 'ko' check (lang in ('ko','en','zh-Hant')),
  is_test    boolean     not null default false
);
create index if not exists growth_events_day_event_idx on public.growth_events (created_at, event_name);
create index if not exists growth_events_props_game_idx on public.growth_events ((props->>'game'));
alter table public.growth_events enable row level security;
revoke all on public.growth_events from anon, authenticated;
-- RLS 기본 거부(default deny) · INSERT 는 service_role(Route) 만
```

- 277-A `docs/277a-growth-events-and-seo-audit.md` §1.7 초안과 같은 컬럼 + 인덱스 2개(대시보드 쿼리 §5 용) 추가.
- 보존: 원본 30일 뒤 삭제 또는 일별 집계만 유지(제안).
- 개인식별 컬럼 없음(`browser_id`·`session_id` 없음 — `growth_events` 는 이벤트 단위 카운트).

---

## 5. 최소 일일 KPI 대시보드 쿼리 3개 (Postgres · KST 일자)

> 아래 쿼리는 §4.2 DDL 과 기준 커밋에 이미 있는 `page_views`(`nextjs-app/src/lib/analytics.ts:243` `insertPageView()` 컬럼: `browser_id`·`path`·`referrer_host`·`utm_*`·`lang`·`is_test`·`device_class`)를 같은 날짜·같은 정규화 경로로 잇는다. **미실행 제안**(Supabase 에 growth_events 없음).

### Q1 — 상위 이벤트 (일별 · 최근 7일)

```sql
select (created_at at time zone 'Asia/Seoul')::date as day,
       event_name,
       count(*) as events,
       round(100.0 * count(*) / sum(count(*)) over (
             partition by (created_at at time zone 'Asia/Seoul')::date), 1) as share_pct
from public.growth_events
where not is_test
  and created_at >= now() - interval '7 days'
group by 1, 2
order by day desc, events desc;
```

### Q2 — 게임별 전환 (일별 · `props.game`): 탭·계산 → 복사·공유

```sql
with e as (
  select (created_at at time zone 'Asia/Seoul')::date as day,
         coalesce(props->>'game', 'unknown') as game,
         event_name
  from public.growth_events
  where not is_test and created_at >= now() - interval '7 days'
)
select day, game,
       count(*) filter (where event_name = 'tab_switch') as tab_switches,
       count(*) filter (where event_name in ('calc_use','quick_copy','coupon_copy','team_code_copy')) as copies_calcs,
       count(*) filter (where event_name = 'share_click') as shares,
       round(100.0 * count(*) filter (where event_name in
               ('calc_use','quick_copy','coupon_copy','team_code_copy','share_click'))
             / nullif(count(*) filter (where event_name = 'tab_switch'), 0), 1) as action_per_tab_pct
from e
group by 1, 2
order by day desc, copies_calcs desc;
```

### Q3 — 유입 대비 클릭 (`page_views` × `growth_events` · 일별 정규화 경로)

```sql
with pv as (
  select (created_at at time zone 'Asia/Seoul')::date as day,
         regexp_replace(path, '^/(ko|en|zh-hant)/', '/') as path_n,
         count(*) as pageviews,
         count(distinct browser_id) as visitors
  from public.page_views
  where not is_test and created_at >= now() - interval '7 days'
  group by 1, 2
), ev as (
  select (created_at at time zone 'Asia/Seoul')::date as day,
         regexp_replace(path, '^/(ko|en|zh-hant)/', '/') as path_n,
         count(*) filter (where event_name in
               ('quick_copy','coupon_copy','team_code_copy','share_click','calc_use','summoner_search')) as key_actions
  from public.growth_events
  where not is_test and created_at >= now() - interval '7 days'
  group by 1, 2
)
select pv.day, pv.path_n, pv.pageviews, pv.visitors,
       coalesce(ev.key_actions, 0) as key_actions,
       round(1000.0 * coalesce(ev.key_actions, 0) / nullif(pv.pageviews, 0), 1) as actions_per_1k_pv
from pv
left join ev using (day, path_n)
where pv.pageviews >= 5
order by pv.day desc, actions_per_1k_pv desc nulls last;
```

**읽는 법**
- Q1: `tab_switch` 가 압도적이면 탭 UI 가 잘 읽히고 있다는 뜻 — `quick_copy`/`share_click`/`team_code_copy` 비중이 "전환" 의 크기.
- Q2: `action_per_tab_pct` 가 게임별로 다르면 **어느 허브가 체류 후 행동으로 이어지는가**가 보인다. `game=unknown` 은 `props.game` 없는 자동 `outbound_click`(호스트만) 몫.
- Q3: `actions_per_1k_pv` = 유입 1,000 페이지뷰당 핵심 행동 수(검색 트래픽→행동 프록시). `pageviews < 5` 는 노이즈 제외. `path_n` 으로 `/ko/`·`/en/`·`/zh-hant/` 같은 페이지를 합쳐 언어 간 비교.

---

## 6. 가드 · 검증 (계측이 페이지를 깨지 않는다)

| 확인 | 근거 |
|---|---|
| endpoint 미설정 → 네트워크 0 | 모듈 `transmit()` 이 `readEndpoint()` 빈 값이면 즉시 false. 로컬·미리보기 빌드는 `nexa-events-api` meta 가 없어 endpoint `""` |
| 리터럴 `fetch(` 0 | 모듈은 `fn.call(global, …)` 경유(PR #466) → `tests/113a` fetch 스냅샷 불변 |
| `localStorage` 키 | `tierq:events:v1` 뿐, `nexa:*` 키 0 |
| `<button type="submit">` L2 | 모듈 캡처 리스너가 기본 동작·폼 `submit` 처리보다 먼저 클릭을 봄. `e.preventDefault()`(`tierq-251b-lol-summoner.js:237`) 뒤에도 카운트 유지 |
| 자동 `outbound_click` 중복 | `data-tq-event` 가 있는 요소는 자동 기록을 건너뜀(§2.2) |
| 쿠키 | 모듈에 쿠키 API 0 |
| 데이터 한정 | `props` ≤ 12키 · 키 32자 · 값 48자 · 숫자 ±1e9 — §3.3 열거형은 모두 통과 |
| 회귀 | 부착 PR 후 `python3 -m pytest tests/277a tests/280a -q` · `TZ=UTC python3 scripts/build.py --clean` · `TZ=UTC python3 scripts/check_build.py` 오류 0 경고 0 |

---

## 7. 검증 · 재현

```bash
# 이 문서(지도) 검증 — 표의 셀렉터·줄이 기준 커밋 소스에 실존하는지 + 이벤트·prop 규칙
python3 -m pytest tests/280a -q
python3 tests/280a/test_280a_blueprint.py
```

- 277-A 모듈·감사 스크립트·문서(`site/static/js/tierq-277a-events.js` · `scripts/audit_seo_growth.py` · `docs/277a-growth-events-and-seo-audit.md`)는 **PR #466 산출물**이라 기준 커밋에 없다 — 이 문서에서 그 경로는 모두 "PR #466" 표시가 붙어 있고, 테스트는 존재를 요구하지 않는다.
- 부착 대상(§2.1)은 전부 기준 커밋의 실제 파일·줄이다.
- 미검증: 실제 이벤트 수집·Supabase INSERT·KPI 쿼리 실행(테이블 미적용) · 실트래픽 효과(배포 후 측정 필요).
