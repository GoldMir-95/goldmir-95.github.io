# 147-A / 148-A 보강 — ANANTA `EXTRA_APPS` 예약 등록 가드 · UGC API 3종 · 세션 어댑터

> 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` · 브랜치 `feat/147a-148a-ananta-and-api6` · **Draft PR #276(병합·운영 배포 없음)**
> 함께 본 문서: `docs/147a-pr252-266-merge-plan.md` (열린 PR 중복 정리·`--no-ff` 병합 순서)

이 PR 은 147-A 의 남은 두 항목 — ① PR #266 의 ANANTA 미니멀 허브를 정적 빌드에 **안전하게** 편입할 준비,
② 148-A API 6종 중 아직 없던 `/api/reports` · `/api/tips` · `/api/tips/[id]/helpful` 와 공용 `auth-adapter.ts` —
를 맡는다. (147-A 의 배너 `code` 필드·113-A localStorage 스냅샷·6대 계산기 데이터 테스트는 각각 PR #268·#270 이 이미 처리했다.)

---

## 1. ANANTA `EXTRA_APPS` 예약 등록 + 빌드 안전 가드

### 1.1 확인한 사실

| 확인 | 결과 |
|---|---|
| PR #266 에 `site/extra/ananta/index.html` 이 있나 | **있다** — 39줄 미니멀 허브. 계산기·지도·캐릭터 3개 카드가 `/ko/ananta/tools/calculator/`·`/ko/ananta/map/`·`/ko/ananta/characters/`(기존 registry 모듈 페이지)로 연결 |
| 지금 `source` 에 그 파일이 있나 | **없다** (PR #266 은 아직 Draft) |
| 그대로 `EXTRA_APPS` 에 넣으면? | `build.py --clean` 이 **die**. `unify_extra_chrome` 이 `<button data-nx-nav-toggle>` 를 요구하는데 이 페이지엔 공통 크롬(`data-nx-lang`/토글)이 없다. `check_build` 독립 허브 검사도 미충족(계약 표지만 채운 시험 페이지로 실측 시 오류 13건: canonical·og·hreflang·JSON-LD `dateModified`·AdSense 소유확인/로더·루트 홈 링크·검색 색인 하위 `#tab` 도구 등) |
| ANANTA 상태 | `data/registry.json` `status: active`(모듈 노출) · `data/games/ananta/game_meta.json` `states.game: prereg`·`data: preview` · 발매 2027-01-15 → **출시 예정** |
| 이미 있는 자산 | `site/static/img/games/ananta.webp` 커버 · `img/og/ananta.jpg` OG 카드 · i18n `nav.ananta` 3언어 |

### 1.2 구현 — `scripts/build.py`

- **`PENDING_EXTRA_APPS = {"ananta": ANANTA_EXTRA_HUB}`** — 예약 정의(아직 `EXTRA_APPS` 아님).
  `lang: ko`, `sitemap: True`, `label_key: nav.ananta`, `title_en: ANANTA`, `accent: #1d4ed8`, `mark: A`, `mods: []`, `status: "upcoming"`.
- **`extra_app_contract_missing(slug)`** — 편입 가능 여부를 판정해 아직 못 채운 조건 목록을 돌려준다(빈 목록 = 편입 가능):
  1. `site/extra/ananta/index.html` 실재
  2. 공통 크롬 계약 — `data-nx-lang` 또는 `<button … data-nx-nav-toggle …>` (`unify_extra_chrome` 이 die 하지 않을 조건)
  3. `check_build` 독립 허브 표지 — canonical · og:title · og:image · `hreflang="ko"` · JSON-LD · JSON-LD `dateModified` · `google-adsense-account` 메타 · `{{BASE}}/ko/` 홈 링크 · `id="tab-…"` 앵커
  4. 미지의 `{{PLACEHOLDER}}` 없음
  5. `data/apps.json pending_apps.ananta` — `name`·`aliases`·`tools`·`states`·`status` + `#tab-` 앵커 도구 ≥1
  6. `data/i18n.json` `hub.ananta.card` 또는 `.desc` 3언어 키 (120-A I18nCoverageTests)
- **`register_ready_extra_apps()` → `EXTRA_APP_ACTIVATED`** — 계약을 모두 채운 예약 허브만 모듈 로드 때 `EXTRA_APPS` 에 합친다(멱등). 지금은 빈 목록.
- **빌드 로그 안내** — `main()` 이 `extra_app_urls()`(14개) 뒤에 찍는다: `[build] 안내: 예약 허브 ananta 등록 보류 — site/extra/ananta/index.html 없음 (뮤즈 PR #266 병합 대기)` (편입되면 `예약 허브 ananta 편입됨 — EXTRA_APPS`).
- **`data/apps.json pending_apps.ananta` 병합** — `Site.__init__` 에서 `pending_slug in EXTRA_APPS` 일 때만 `apps_meta` 로 합친다. 그 전에는 기존 소비자(허브 수 14 · 129-A `hubs == 14` · 072-F `apps` 순회 · 검색 색인)가 전혀 흔들리지 않는다.
- **이중 허브 규칙(편입 뒤 작동)** — ANANTA 는 registry 게임(`by_slug`)이면서 독립 허브가 되는 첫 사례다.
  - `hub_tool_href()`: 해시가 아닌 도구 href 는 registry 모듈 페이지(`/ko/ananta/tools/calculator/`)로 보낸다(독립 허브엔 없는 경로).
  - `build_game_shortcuts()`: `slug in EXTRA_APPS` 인 게임은 `/{slug}/` 짧은 주소(meta refresh)를 만들지 않는다 — 안 만들면 `build_extra` 가 쓰는 독립 허브 본편(`dist/ananta/index.html`)을 덮어쓰지 않는다.
  - `check_build.py`: 바로가기 검사 루프에서 같은 경우를 건너뛴다(계약은 `check_extra_apps` 가 본다).

### 1.3 `data/apps.json` — `pending_apps.ananta` (status `"upcoming"`)

```json
"pending_apps": { "ananta": {
  "status": "upcoming",
  "name": { "ko": "무한대(ANANTA)", "en": "ANANTA", "zh-Hant": "無限大" },
  "image": "img/games/ananta.webp",
  "states": { "game": "upcoming", "data": "preview" },
  "since": "2026-12-26", "updated": "2026-12-26", "release_date": "2027-01-15",
  "aliases": ["무한대", "무한대(ANANTA)", "무한대 아난타", "아난타", "ananta", "無限大", "노바시티", "nova city", "project mugen", "mugen", "넷이즈", "netease", "naked rain"],
  "tools": [계산기 "/ko/ananta/tools/calculator/" · 지도 "/ko/ananta/map/" · 캐릭터 "/ko/ananta/characters/"],
  "pending_reason": "147-A 예약 등록 — … 계약을 충족하면 EXTRA_APPS 로 자동 편입 …"
} }
```

정합성: `status: "upcoming"` ↔ `states.game: "upcoming"`(유효값 `live|upcoming|prereg`) ↔ registry `game_meta.states.game: "prereg"`(같은 "출시 전" 의미) ↔ `release_date 2027-01-15` > 빌드일.

### 1.4 편입(활성화) 체크리스트 — 지금은 보류, 요건이 차면 자동

| # | 조건 | 지금 상태 | 담당 |
|---|---|---|---|
| 1 | `site/extra/ananta/index.html` 이 `source` 에 병합(PR #266) | ✗ (PR 대기) | 뮤즈 |
| 2 | 페이지에 공통 크롬(`data-nx-nav-toggle`/`data-nx-lang`) | ✗ | 뮤즈 |
| 3 | canonical·og:title·og:image·`hreflang="ko"`·JSON-LD(`dateModified`)·AdSense 소유확인 메타·`{{BASE}}/ko/` 홈 링크 | ✗ | 뮤즈 |
| 4 | 페이지에 `id="tab-…"` 앵커 + `pending_apps.ananta.tools` 에 `#tab-` 앵커 도구 | ✗ (지금 tools 는 `/ko/ananta/…` 경로 3개) | 뮤즈 페이지 + 피클 data |
| 5 | `data/i18n.json` `hub.ananta.card` 또는 `.desc` 3언어 | ✗ | 피클 data — 추가 시 i18n 키 수 스냅샷 741→742 (`tests/120a`·`tests/119a`·`tests/113a`) 동반 갱신 |
| 6 | 빌드: `build.py --clean`·`check_build.py` **0 오류** (실측: 위 표지를 채운 시험 페이지로 확인) | 시뮬레이션 통과 | — |

→ 1~5 가 모두 차면 다음 빌드부터 `EXTRA_APPS["ananta"]` 가 자동으로 켜지고 `/ananta/`(루트 독립 허브)가 sitemap·검색 색인·홈 카드에 편입된다. 하나라도 비면 지금처럼 안내만 남기고 빌드는 그대로 통과한다.

---

## 2. `nextjs-app/` API 보강 (148-A API 6종 완결분)

기존: `/api/health`·`/api/events/search`(PR #271 149-A) · `/api/lfg`·`/api/lfg/[id]/report`·`/api/profile/sync`(PR #265 144-A) · `/api/overlay/v1/[game]`(PR #264 146-A).
이 PR 이 추가하는 4파일(+공용 2파일):

| 파일 | 역할 |
|---|---|
| `nextjs-app/src/lib/auth-adapter.ts` | **`getSessionHandle(request)`** — 세션 핸들 단일 진입점. 운영(`NODE_ENV === "production"`)은 `Authorization: Bearer <JWT>` + 검증기(`SessionVerifier`)만 신뢰, 검증기 미연결이면 **fail closed**(핸들 없음). **`x-nexa-handle` 은 `NODE_ENV !== "production"` 에서만** 읽고 운영에선 아예 읽지 않는다(`devHeaderIgnored: true`). `setSessionVerifier(verifier)` 한 곳이 151-A Supabase Auth JWT(PR #275 `getSupabaseAuthSession`) 교체 지점. `handleFromClaims`·`normalizeHandle`·`unauthorizedBody` |
| `nextjs-app/src/lib/ugc-guard.ts` | 순수 검증기 — 143-A `ugc_moderation_guard.py`/116-A `search_pii_guard.py`/142-B `sheet-draft.js` 와 같은 규칙: `validateTip`(120자·제어문자·XSS NFKC·PII 8종·금칙어 단어 경계), `buildReportDraft`(draft 행 계약·80/200자·PII 경고·XSS), `hashIdentity`(SHA-256 64-hex · 도메인 분리), `createRateLimiter`(분당 3·일당 10 슬라이딩 윈도우) |
| `nextjs-app/src/lib/ugc-api.ts` | Next 비의존 핸들러 라이브러리 — `handleReportsPost` · `handleTipsList` · `handleTipsCreate` · `handleTipHelpful` · 405 헬퍼 · Supabase `game_tips`/`game_tip_votes` 저장소(`createSupabaseTipsStore`, `@/lib/supabase/service` 동적 import, 미설정이면 `unconfiguredTipsStore`) |
| `nextjs-app/src/app/api/reports/route.ts` | `POST /api/reports` — **3초 제보 → 시트 draft 대기열 검증**. 142-B draft 행 `{status:"draft", source:"zero-search-report", game, query, note, deviceHash, createdAt}`. ReportModal payload(`{title, body}`) 동의어 허용. **PII → 422 `pii_blocked` + 경고 문구**(ReportModal 과 같은 문장, 저장 안 함). **중복 제출 → 같은 기기·게임·검색어·메모 10분 내 200 `duplicate:true`**(새 행 없음). 202 접수 · 400 · 413 · 422 · 405 |
| `nextjs-app/src/app/api/tips/route.ts` | `GET/POST /api/tips` — **Feature Flag 가드**. `getFeatureGateStatus(game, {feature:"tips"})`(150-A 단일 판정, fail closed): 닫힘 → **403 `ugc_feature_disabled`**(`ugcDisabledResponseBody`, KPI 수치 미노출). 없는 게임 → **404 `unknown_game`** · 형식 오류 → 400. POST: 세션 없음 → **401** · 검증 실패 → **422 `invalid_tip`**(reason `empty|too_long|control_chars|xss|pii|banned_word`) · 레이트 리밋 → **429**(+`Retry-After`) · 같은 본문 중복 → **409 `duplicate_tip`** · 저장소 미설정 → **503** · 성공 → 201(pending) |
| `nextjs-app/src/app/api/tips/[id]/helpful/route.ts` | `POST /api/tips/[id]/helpful` — 없는/비공개 팁 → **404 `tip_not_found`** · 그 팁 게임 Flag 닫힘 → **403** · 미인증 → **401** · 중복 추천 → **409 `already_voted`** · 레이트 리밋 → 429 · 503 · 200 `{helpful}`. 파라미터는 Next 15+ `await context.params` |

### 2.1 Feature Flag 403/404 매핑 (150-A 헬퍼 단일 판정)

| 상황 | 상태 | 본문 `code`/`error` |
|---|---:|---|
| 게임 slug 형식 오류 | 400 | `invalid_game` |
| 모르는 게임 | 404 | `unknown_game` |
| 알려진 게임이지만 `ugc_enabled_games`/KPI 게이트 닫힘 (`flag_disabled`·`kpi_pending`·`kpi_fail`) | 403 | `ugc_feature_disabled` (+`reason`, KPI 수치 없음) |
| 세션 핸들 없음(운영에서 `x-nexa-handle` 만 온 경우 포함) | 401 | `unauthorized` (+`dev_header_ignored`) |
| 팁 없음/비공개 | 404 | `tip_not_found` |
| 중복 추천 · 중복 팁 · 레이트 리밋 | 409 · 409 · 429 | `already_voted` · `duplicate_tip` · `rate_limited` |
| Supabase 미설정 | 503 | `storage_not_configured` |

- 150-A `UgcFeatureDisabledError.status` 는 404 관례이지만, 라우트는 151-C 계약("UGC 비활성 게임 403")에 맞춰 **403** 으로 응답한다(본문은 `ugcDisabledResponseBody` 그대로).
- 게이트 판정 근거(`kpiByGame` 등)는 `deps.gateOptions` 로 주입한다 — 지금 기본값은 KPI `PENDING_DATA` 라 **전부 닫힘(403)** 이며, 151-A 운영 CLI/DB 연결 시 주입하면 열린다.
- 운영에서는 `x-nexa-handle` 을 무시한다. 151-A 의 `setSessionVerifier` 연결 예시는 `auth-adapter.ts` 주석에 있다.

### 2.2 저장소·한계

- Supabase `game_tips`/`game_tip_votes`(143-A `supabase/migrations/143a_ugc_tips.sql`, 제안 초안) 기준으로 작성했다. 실제 Supabase 연결·마이그레이션 적용은 미검증(미연결). 환경변수 없으면 안전 폴백.
- `/api/reports` 의 시트 draft 대기열은 서버 인스턴스 메모리(200건 상한·10분 중복 창)다. 실제 Google Sheets append(쓰기 권한)는 운영 연결 시 교체 지점이다.
- 레이트 리밋은 메모리 구현이다(서버리스 다중 인스턴스 공유는 Redis/DB 로 옮긴다).

---

## 3. 검증 (로컬 실측)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ 264파일 · HTML 162 · 오류 0 (`예약 허브 ananta 등록 보류` 안내 1줄) |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 모든 스크립트 동작 확인 |
| `python3 -m pytest tests/147a/ -v` | ✅ 전 항목 PASS (Node 런타임 실측 포함) |
| 병합 스택 시뮬레이션(이 PR + #271 + #269 + #265 + #264 + #266 + #262) `tsc --noEmit` | 이 PR 6파일 **오류 0** (다른 PR 파일의 기존 오류는 `docs/147a-pr252-266-merge-plan.md` §6) |
| 같은 스택 `next build` 후 `next start` 실서버 스모크 | `/api/tips?game=tft` → **403** no-store · `POST /api/reports` PII → **422** · 정상 → **202** · `POST /api/tips` 미인증 → **401** |
| 병합 스택(#271·#269·#265·#264·#266·#262 + 이 PR) `build.py --clean` → `check_build.py` → `run_js_tests.py` | ✅ 265파일 · check **오류 0 · 경고 0** · js OK · 보류 안내 12사유(PR #266 페이지가 있지만 계약 미충족 — 가드가 정상 작동) |

ANANTA 편입 시뮬레이션: 계약 표지를 채운 시험 페이지 + `pending_apps.ananta.tools` `#tab-` 앵커로 `build.py --clean`·`check_build.py` **0 오류** · `run_js_tests.py` 통과를 확인했다(저장소 `site/**` 는 건드리지 않고 별도 worktree 임시본으로만).
