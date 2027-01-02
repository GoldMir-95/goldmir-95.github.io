# 277-A — 무쿠키 성장 이벤트 계측 & 162 HTML SEO 유입 구멍 전수 감사

> 277-A · 2027-01-02 KST · Pickle
> 기준 `origin/source` `15350dbf86a557402b442f6c2de75245364dc450` → 작업 브랜치 `feat/277a-growth-events-and-seo-audit`
> 산출물(전부 신규 파일, 기존 파일 수정 **0**): `site/static/js/tierq-277a-events.js` · `scripts/audit_seo_growth.py` · `tests/277a/test_277a_events_and_seo.py` · 이 문서
> **Draft PR 전용 — `source` 병합 · direct push · 실배포 · `gh pr ready` 하지 않는다.** (사용자 원칙: "병합 실배포는 하루에 한두번만 재대로 검증하고 하자")

| 항목 | 결과 |
|---|---|
| Queue 1 — 성장 이벤트 모듈 | `window.TIERQ_TRACK` · 허용 이벤트 8종 · 클릭 위임(`data-tq-event`/`data-tq-prop`) · 엔드포인트 미설정 시 **네트워크 0** + `localStorage["tierq:events:v1"]` 카운트 · 쿠키 0 · PII 0 |
| Queue 2 — SEO 전수 감사 | `dist/` HTML **162**개 → 감사 **161**(검색 소유확인 파일 1 제외) · 색인 가능 **156** · sitemap **156** URL |
| 감사 결과 (2027-01-02 빌드) | **errors 0** · **warnings 93** · infos 57 · status `pass` · 통과(0건) 검사 27종 |
| 가장 큰 실결함 | `description_too_long` **44** · `description_truncated` **29** · `multilingual_gap` **32** (ko 전용 허브) |
| 검증 | `pytest tests/277a` ALL GREEN · `build.py --clean` rc 0 · `check_build.py` 오류 0 · 경고 0 · `nexa-shared-data.js` sha256 불변 |

---

## 1. 무쿠키·무광고 경량 성장 이벤트 계측 모듈 — `site/static/js/tierq-277a-events.js`

### 1.1 설계 원칙

- **쿠키 0** — 쿠키 API 를 읽지도 쓰지도 않는다(테스트 하네스가 `document.cookie` getter/setter 접근 횟수 0 을 실행 검증).
- **PII 0** — 이메일·전화·이름·계정·소환사명·검색어·URL 경로/쿼리처럼 개인을 가리킬 수 있는 키/값은 보내기 전에 버린다(§1.4).
- **서드파티 0** — 외부 스크립트·픽셀·GA·광고 SDK 를 부르지 않는다. 수집은 1st-party 엔드포인트 하나뿐이다.
- **기본 네트워크 0** — `window.TIERQ_TRACK_ENDPOINT` 가 비어 있으면 `sendBeacon`·POST 어느 것도 호출하지 않는다.
- **저장은 카운트만** — `localStorage["tierq:events:v1"]` 에 `{ v:1, counts:{이벤트:횟수}, first, last }` 만 둔다. 검색어·문장·식별자는 저장하지 않는다.
- **프라이빗 모드 안전** — `localStorage` 접근은 전부 `try/catch`. 저장소가 throw 해도 에러 0, 메모리 카운트로 계속 동작한다.
- 기존 네트워크 호출 스냅샷(`tests/113a`: `fetch(` 16콜/9파일)과 `localStorage` 키 리터럴 스냅샷(98개)을 깨지 않도록 리터럴 `fetch(` 호출과 `nexa:*` 키를 쓰지 않는다.

### 1.2 이벤트 스키마 (허용 8종)

허용 목록 밖의 이름은 `track()` 이 `false` 를 돌려주고 기록·전송하지 않는다.

| 이벤트 | 언제 | 권장 트리거 예 | 권장 props | 답하는 질문 |
|---|---|---|---|---|
| `quick_copy` | 계산기·티어표 결과를 한 번에 복사 | `data-tq-event="quick_copy"` | `game`, `tool`, `surface` | 어떤 도구가 실제로 쓰이는가 |
| `share_click` | 공유 버튼 클릭 | `data-tq-event="share_click"` | `game`, `surface`, `channel` | 어떤 페이지가 바이럴 원천인가 |
| `coupon_copy` | 리딤 코드 복사 | `data-tq-event="coupon_copy"` | `game`, `surface` | 쿠폰 페이지 → 게임 허브 재방문 훅 |
| `team_code_copy` | TFT 팀 코드 복사 | `data-tq-event="team_code_copy"` | `game`, `surface` | 팀코드 도구의 재사용률 |
| `summoner_search` | LoL 전적 검색 실행 | `data-tq-event="summoner_search"` | `game`, `result`, `surface` | 검색 성공/실패율, 재방문 훅 |
| `calc_use` | 계산기 계산 실행 | `data-tq-event="calc_use"` | `game`, `tool`, `surface` | 계산기 체류·반복 사용 |
| `outbound_click` | 외부 링크 클릭(자동) | `<a href="https://…">` (자동) | `host`, `surface` | 어떤 외부 목적지로 나가는가 |
| `tab_switch` | 허브 탭 전환 | `data-tq-event="tab_switch"` | `game`, `tab`, `surface` | 허브 안에서 어느 콘텐츠가 열리는가 |

> props 는 **화이트리스트가 아니라 차단 목록 + 값 검사**로 방어한다. 새 props 를 붙일 때는 `game`·`surface`·`tool`·`tab`·`result`·`host` 처럼 짧은 열거형 단어만 쓴다.

### 1.3 전송 페이로드 (schema v1)

```json
{"v":1,"e":"quick_copy","p":{"game":"lol","surface":"hub"},"path":"/ko/guides/lol-aram-mayhem-augment-guide/","lang":"ko","ts":1790000000000}
```

| 필드 | 뜻 | 비고 |
|---|---|---|
| `v` | 페이로드 스키마 | 1 고정 |
| `e` | 이벤트 이름 | 허용 8종만 |
| `p` | 정제된 props | 최대 12키 · 키 32자 · 문자열 값 48자 · 숫자/불리언만 |
| `path` | 현재 경로 | `location.pathname` 만 · 쿼리·해시 제거 · 200자 상한 |
| `lang` | `<html lang>` | `ko`·`en`·`zh-Hant` 등 2~12자 |
| `ts` | 호출 시각(ms) | `Date.now()` |

식별자(`browser_id`·`session_id`·쿠키·IP·UA·referrer)는 **필드 자체가 없다**.

### 1.4 개인정보 0 설계

1. **키 차단** — 키 이름에 `email`·`mail`·`phone`·`tel`·`mobile`·`name`·`user`·`uid`·`summoner`·`nick`·`handle`·`account`·`address`·`addr`·`birth`·`ssn`·`rrn`·`card`·`pass`·`pwd`·`secret`·`token`·`auth`·`cookie`·`session`·`device`·`ip`·`query`·`keyword`·`search`·`text`·`content`·`message`·`msg`·`note`·`comment`·`title`·`code`·`q` 가 들어가면 값째 버린다.
2. **값 검사** — `@`(이메일) · `://`·`//`·`/`·`?`(URL 경로·쿼리) · 9자리 이상 숫자열(전화·주민번호·카드번호)이 있으면 버린다. 호스트명(`www.youtube.com`)은 `/`·`?` 가 없어 `outbound_click.host` 로만 허용된다.
3. **타입 제한** — 객체·배열·함수·`null` 은 보내지 않는다. 문자열은 trim 후 48자 절단, 숫자는 ±1e9 범위만.
4. **경로 정규화** — `outbound_click` 은 `host` 만 보내고 URL 경로·쿼리(`watch?v=…`)는 보내지 않는다. `path` 도 `pathname` 만.
5. **서버 재검증** — 수집 라우트(§1.7)에서도 같은 허용 이벤트·PII 검사를 한 번 더 한다(클라이언트 정제를 신뢰하지 않는다).

### 1.5 공개 API 와 클릭 위임

```html
<!-- 클릭 위임: data-tq-event + data-tq-prop(JSON 또는 game=lol;surface=hub 축약형) -->
<button data-tq-event="coupon_copy" data-tq-prop='{"game":"genshin","surface":"code_card"}'>복사</button>
<section data-tq-skip>… 이 하위 트리는 계측하지 않음 …</section>
```

```js
TIERQ_TRACK.track("calc_use", { game: "genshin", tool: "resin", surface: "calculator" }); // → true/false
TIERQ_TRACK.snapshot();        // { version, counts:{...}, total, first, last }
TIERQ_TRACK.reset();           // 로컬 카운트 비우기
TIERQ_TRACK.sanitizeProps(o);  // 전송 가능한 props 사본
TIERQ_TRACK.isAllowedEvent(n); // boolean
TIERQ_TRACK.events;            // ["quick_copy", … 8종]
```

- 문서 클릭 리스너 1개(캡처 단계)로 `data-tq-event` 요소를 찾아 기록·전송한다.
- `data-tq-event` 가 없는 외부 `<a href="https://…">` 클릭은 자동으로 `outbound_click { host, surface:"link" }` 이 된다. 같은 사이트 링크·`mailto:`·`tel:` 는 무시한다.
- `data-tq-event` 가 있으면 그 이벤트만 기록한다(자동 `outbound_click` 과 중복되지 않음).
- 조상에 `data-tq-skip` 이 있으면 그 클릭은 통째로 무시한다.

### 1.6 엔드포인트 동작

| 상황 | 동작 |
|---|---|
| `window.TIERQ_TRACK_ENDPOINT` 미설정/빈 문자열 | **네트워크 호출 0** · `localStorage` 카운트만 증가 |
| `https://…` 또는 `/…` 또는 `http://localhost…` | `navigator.sendBeacon(url, Blob(text/plain;charset=UTF-8))` 1회 |
| `sendBeacon` 이 없거나 `false` 반환 | `POST` `keepalive:true` · `credentials:"omit"` · `Content-Type: application/json` 1회(`fetch` 리터럴 호출은 변수 경유) |
| `javascript:` 등 잘못된 스킴 | 전송하지 않음(이벤트 카운트는 유지) |
| `localStorage` 가 throw(프라이빗 모드·쿼터) | 예외 없음 · 메모리 카운트로 계속 |

> `sendBeacon` 본문을 `text/plain` JSON 으로 보내는 이유: 교차 출처 `application/json` Blob 은 CORS preflight 를 유발하지만 `text/plain` 은 safelisted 라 preflight 없이 도달한다. 수집 라우트는 Content-Type 과 무관하게 원문 본문을 JSON 으로 파싱하면 된다.

### 1.7 Vercel / Supabase 수집 연결 방법 (제안 — **이 PR 에서는 파일 추가·적용하지 않음**)

이 PR 은 "기존 파일 수정 0" 경계 때문에 라우트·스키마 파일을 만들지 않았고 `window.TIERQ_TRACK_ENDPOINT` 도 켜지 않았다. 연결은 별도 차수(승인 후)에서 다음 순서로 한다.

1. **Vercel Route Handler 제안** — `nextjs-app/src/app/api/events/growth/route.ts` (`POST`, Node runtime)
   - CORS: 기존 `204-A` 패턴 그대로 정확한 Origin 화이트리스트(`https://tierq.pages.dev`, `https://tierq-api.vercel.app`, 로컬)만 `Access-Control-Allow-Origin` 반환 · `OPTIONS` preflight 통과 · `*` 금지.
   - 검증: 본문 ≤ 2KB · `e` 가 허용 8종인지 · `p` 는 키/값 PII 규칙 재검사 · `path` 정규화(`/` 시작·쿼리·해시 없음·200자) · `lang` 3값.
   - 저장: Supabase **service_role** INSERT 만. DB 미설정·타임아웃이어도 5xx 없이 `202 {ok:true, stored:false}` 안전 폴백(기존 `/api/events/pageview` 와 같은 규칙).
   - 응답·로그에 본문 원문·IP·UA·비밀키를 남기지 않는다.
2. **Supabase 테이블 초안** — `public.growth_events` (제안 DDL, 미적용)

   ```sql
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
   alter table public.growth_events enable row level security;
   revoke all on public.growth_events from anon, authenticated;
   -- RLS 기본 거부(default deny) · INSERT 는 service_role(Edge/Route) 만
   ```
   - 보존: 원본 30일 후 삭제 또는 일별 집계 테이블만 유지(제안).
3. **집계 예시** — `select date(created_at at time zone 'Asia/Seoul') d, event_name, count(*) from public.growth_events where not is_test group by 1,2;` · 페이지별 `quick_copy`→`share_click` 전환율, `outbound_click.host` 상위 목적지.
4. **클라이언트 연결(후속 PR)** — `site/templates/base.html` 에 `<script defer src="/assets/js/tierq-277a-events.js"></script>` 1줄 + 페이지별 `window.TIERQ_TRACK_ENDPOINT = "https://<수집 호스트>/api/events/growth"` + 복사·공유 버튼에 `data-tq-event`/`data-tq-prop` 부착. **이 작업은 기존 파일 수정이라 277-A 범위 밖이다.**

---

## 2. 162 HTML 검색 유입(SEO) 구멍 전수 감사 — `scripts/audit_seo_growth.py`

### 2.1 실행

```bash
TZ=UTC python3 scripts/build.py --clean
python3 scripts/audit_seo_growth.py                # 사람용 요약
python3 scripts/audit_seo_growth.py --json         # schema_version 1
python3 scripts/audit_seo_growth.py --markdown     # 이 문서 §2 표와 같은 형식
python3 scripts/audit_seo_growth.py --json --out reports/277a-seo-growth.json
```

- 읽기 전용 · 외부 요청 없음. 종료 코드: 치명(error) 0 → 0, error 있음 → 1, `--fail-on-warnings` 면 경고도 1, dist 없음 → 2.
- **표시 폭(display width)**: 전각(한글·CJK)=2, 반각=1. 구글 SERP 잘림은 글자 수가 아니라 픽셀 폭에 가까워 한·중·영을 같은 자로 재려고 이 단위를 쓴다.
  제목 짧음 < 20 · 김 > 90 / 설명 짧음 < 80 · 김 > 200.
- 검색 소유확인 파일(`/googlee88fcb860325bbc7.html`)은 페이지가 아니라 감사에서 제외한다.
- 404·noindex 5페이지는 제목·설명 품질 경고 대상에서 뺀다(검색에 나가지 않음). 대신 색인 관련 검사에는 포함한다.

### 2.2 2027-01-02 실측 요약 (origin/source `15350dbf` · `TZ=UTC build --clean`)

| 구분 | 수치 |
|---|---:|
| `dist/` HTML 파일 | **162** |
| 감사 페이지(제외 1: 검색 소유확인 파일) | 161 |
| 색인 가능(`noindex` 아님) | **156** |
| noindex 페이지(`/404.html` + 언어 분기 4) | 5 |
| 다국어 클러스터 페이지(ko·en·zh-Hant 등) | 129 |
| ko 전용 페이지(en·zh-Hant 대체 없음) | **32** |
| `sitemap.xml` URL | **156** (= 색인 가능 156, 누락 0) |
| 결과 | **errors 0 · warnings 93 · infos 57 · status pass · 통과(0건) 27종** |

### 2.3 치명(error) 0건 — 이미 깨끗한 항목

`title_missing` · `description_missing` · `canonical_missing` · `canonical_mismatch` · `canonical_old_host` · `og_title_missing` · `og_description_missing` · `og_image_missing` · `og_old_host` · `og_url_mismatch` · `hreflang_missing` · `hreflang_old_host` · `hreflang_target_missing` · `h1_missing` · `h1_multiple` · `sitemap_missing_indexable` · `sitemap_noindex_entry` · `sitemap_redirect_entry` · `sitemap_ghost_entry` · `sitemap_duplicate_entry` · `sitemap_old_host` · `title_duplicate` · `description_duplicate` · `hreflang_lang_mismatch` · `hreflang_not_reciprocal` · `sitemap_hreflang_mismatch` · `orphan_page` — **전부 0건**.

- 옛 호스트 `goldmir-95.github.io` 잔존: canonical·og·hreflang·sitemap **0건** (273-A 정리 결과 유지).
- hreflang: 129페이지 4종 세트(ko·en·zh-Hant·`x-default`)와 32페이지 2종 세트(ko·`x-default`) — 클러스터 세트 불일치 **0**. 루트 `/` 의 `/ko/`·`/en/`·`/zh-hant/` 포털 링크 1건은 **240-A·241-A 유지 결정 예외**라 info `root_hreflang_portal` 로만 기록한다.
- sitemap 156 URL ↔ 색인 가능 156페이지 1:1 · noindex/리다이렉트/유령 URL 등재 0 · sitemap↔HTML hreflang 불일치 0.

### 2.4 우선순위 TOP 10 수정 타겟

> `scripts/audit_seo_growth.py --json` 의 `priority_targets` 가 같은 표를 계산한다(가중치 = 검색 유입·클릭 기대 효과).

| 순위 | 결함 ID | 영향 페이지 수 | 기대 유입·클릭 효과 | 최소 수정 파일 |
|---:|---|---:|---|---|
| 1 | `description_too_long` | **44** | 높음 — 표시 폭 200 초과 설명은 SERP 에서 뒤가 잘려 핵심 혜택이 안 보임(가이드 30 + 허브·홈 14, 한국어 100자 초과 다수) | `scripts/build.py` — `Site.meta_description()`: 언어별 표시 폭(한글 80~100자 · 영문 150~160자) 기준 절단 |
| 2 | `description_truncated` | **29** | 높음 — 설명이 문장부호 없이 단어 중간에서 끊김(`… and pick`, `… 리딤`). 스니펫 클릭률(CTR) 직격(가이드 22 + 허브·정적 7) | `scripts/build.py` — `Site.meta_description()` 단어 중간 절단 금지(가이드 22) + `data/i18n.json`·`site/extra/<hub>/index.html` 메타 설명 마무리(7) |
| 3 | `multilingual_gap` | **32** | 높음(기회) — `/lol/`·`/tft/`·`/genshin/`·`/maplestory/` 등 트래픽 큰 허브가 한국어뿐. en·zh-Hant 검색 유입을 통째로 놓침 | `site/extra/<hub>/index.html` + `data/i18n.json` (허브 번역 — 페이지 단위 별도 차수) |
| 4 | `title_too_short` | 9 | 중간 — `문의 · TIERQ` 처럼 키워드가 없는 제목(about·contact·privacy·terms 9페이지) | `data/i18n.json` (정적 페이지 제목) |
| 5 | `description_too_short` | 8 | 중간 — 스니펫이 빈약해 클릭 명분이 약함(zh-Hant 번역 페이지 7 + 1) | `data/i18n.json` · `data/guides/*.json` (zh-Hant 설명) |
| 6 | `description_duplicate_with_noindex` | 8 | 낮음 — noindex 언어 분기 4페이지가 `/en/…` 설명을 그대로 씀(색인 중복 아님) | `scripts/build.py` — 언어 분기 페이지 전용 설명 |
| 7 | `title_too_long` | 3 | 중간 — 제목 끝이 SERP 에서 잘림(`/en/gta-6/` · `/maplestory/boss-crystal-calculator/` · `/sts2/card-character-tier/`) | `data/games/gta-6/i18n.json` · `data/tool-pages.json` |
| 8 | `canonical_noindex_delegates` | 5 | 낮음(의도 추정) — noindex 언어 분기 4 + 404 가 `/en/…` 로 canonical 위임 | 변경 불필요(의도 확인만) |
| 9 | `hreflang_external_cluster` | 5 | 낮음 — 404·noindex 언어 분기 5페이지가 자기 URL 없이 `/ko/`·`/en/`·`/zh-hant/` 클러스터를 가리킴 | `scripts/build.py` — 해당 페이지 hreflang 정리(선택) |
| 10 | `noindex_page` | 5 | 낮음 — `/404.html`, `/ananta/`, `/dednet/`, `/gta-6/`, `/palworld-mobile/` 가 `noindex,follow` | 변경 없음 |

(11~12위 정보 항목: `root_hreflang_portal` 1페이지 — 240-A 결정 유지 · `excluded_verification_file` 1파일.)

### 2.5 결함 상세 근거

- **`description_too_long` 44** — 가이드 30(`/ko/guides/*` 15 · `/zh-hant/guides/*` 15) + 허브·홈 14(`/`, `/ko/`, `/zh-hant/`, `/calendar/`, `/codes/*` 3, `/feed/`, `/genshin/`, `/maplestory/`, `/my/`, `/starrail/`, `/sts2/`, `/wuwa/`). 최대 278폭(`/ko/guides/silver-palace-equipment-build-guide/`). `Site.meta_description(limit=160)` 이 **글자 수**로 자르는데 한글·중문은 글자당 폭이 2라서 160글자 ≈ 320폭이 된다.
- **`description_truncated` 29** — `/en/guides/*` 17 + `/en/`·`/en/about/`·`/en/gta-6/`·`/en/terms/` + `/feed/`·`/genshin/`·`/maplestory/` + `/ko/guides/*` 4 + `/zh-hant/guides/*` 2. 같은 `meta_description()` 이 160자 안에 문장 경계(`. `·`。`·`다. `·`요. `)를 못 찾으면 `cut.rsplit(" ", 1)[0]` 로 **단어 중간을 잘라** 반환하기 때문이다. 예: `/en/guides/lol-aram-mayhem-augment-guide/` 는 `… reference tier (S to D) and pick` 로 끝난다.
- **`title_too_short` 9** — `/en/about/`, `/en/contact/`, `/ko/about/`, `/ko/contact/`, `/ko/terms/`, `/zh-hant/about/`, `/zh-hant/contact/`, `/zh-hant/privacy/`, `/zh-hant/terms/`. 예: `문의 · TIERQ`(12폭).
- **`title_too_long` 3** — `/en/gta-6/`(91폭)·`/maplestory/boss-crystal-calculator/`(93폭)·`/sts2/card-character-tier/`(92폭).
- **`description_too_short` 8** — `/zh-hant/ananta/characters/`, `/zh-hant/ananta/map/`, `/zh-hant/contact/`, `/zh-hant/guides/ananta-characters-explained/`, `/zh-hant/guides/ananta-combat-damage-basics/`, `/zh-hant/guides/ananta-nova-city-map-guide/`, `/zh-hant/guides/new-releases-2027/`, `/zh-hant/terms/`.
- **`multilingual_gap` 32** — `/lol/`·`/lol/aram-augment-tier/`·`/tft/`·`/tft/item-combiner/`·`/genshin/`(+3)·`/starrail/`(+3)·`/wuwa/`(+3)·`/maplestory/`(+3)·`/arc-raiders/`(+2)·`/pokemon/`(+3)·`/sts2/`(+2)·`/silver-palace/`·`/calendar/`·`/codes/`(+3)·`/feed/`·`/my/`. 다국어판 129페이지는 모두 가이드·ananta·정적 페이지 쪽에만 있다.
- **`description_duplicate_with_noindex` 8** — `/ananta/`↔`/en/ananta/`, `/dednet/`↔`/en/dednet/`, `/gta-6/`↔`/en/gta-6/`, `/palworld-mobile/`↔`/en/palworld-mobile/` 4쌍.

### 2.6 한계 (정직하게)

- 실제 검색 노출·클릭(GSC·네이버 서치어드바이저 실색인)은 **로그인이 필요해 보지 않았다**. 이 감사는 로컬 `dist/` 산출물 기준 정적 결함만 본다.
- 표시 폭 임계값(20/90/80/200)은 픽셀 잘림의 **근사**다. SERP 기기·언어별 실제 잘림과는 차이가 있을 수 있다.
- 각 수정의 실제 유입·CTR 개선 폭은 **미측정**이다(배포 후 GSC·네이버 지표로 확인해야 한다).

---

## 3. 검증 기록 & 하지 않은 것

```bash
TZ=UTC python3 scripts/build.py --clean          # rc 0
TZ=UTC python3 scripts/check_build.py            # 오류 0 · 경고 0
python3 -m pytest tests/277a -q                  # ALL GREEN
python3 scripts/audit_seo_growth.py --json       # errors 0 · warnings 93 · status pass
sha256sum site/static/js/nexa-shared-data.js     # f42837a6…68b1 불변
```

- `tests/277a/test_277a_events_and_seo.py` — JS 는 `node` 우선·없으면 `quickjs` 로 실제 실행(둘 다 없으면 skip), SEO 감사는 현재 dist 기준선 + 합성 fixture 로 결함 검출력까지 검증한다.
- **하지 않은 것**: 기존 파일 수정 0 · `source` 병합 0 · direct push 0(작업 브랜치만) · `gh pr ready` 0 · 실배포 0 · Vercel 라우트/Supabase 테이블 적용 0 · `window.TIERQ_TRACK_ENDPOINT` 활성화 0.
