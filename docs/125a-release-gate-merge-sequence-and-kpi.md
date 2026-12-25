# 125-A — 누적 PR #212~#227 통합 충돌 검증 · 안전 병합 시퀀스 확정 · 1차 검증 KPI 리포트 템플릿 최종 점검

> 125-A · 2026-12-26 (KST) · Pickle
> 기준 `origin/source` **`95b1014f30880dfbe59691e417007196c70eb476`** (PR #211 통합 배포본) → 작업 브랜치 `feat/125a-release-gate-and-kpi-template` (워크트리 `/workspace/work/125a-wt`)
> 산출물(신규 4파일): `docs/125a-release-gate-merge-sequence-and-kpi.md`(이 문서) · `data/templates/125a-kpi-report-template.json` · `scripts/kpi_report_125a.py` · `tests/125a/test_125a_kpi_template.py`
> **Draft PR만 생성 · 병합·운영 배포·`source` push 없음(무단 병합 금지).** 1회 수행 후 종료. 누적 병합 시뮬레이션은 별도 detached 워크트리(`/workspace/work/125a-sim`)에서만 수행했고 원격에 아무것도 남기지 않았습니다.

---

## 0. 요약

| 항목 | 결과 |
|---|---|
| 열린 PR 전수 | **39개** — 병합 후보 **16개(#212~#227, 전부 Draft · base `source` · `MERGEABLE/CLEAN` · CI `Build and test`·`screenshots` SUCCESS)** · 정리 후보 **#210** · 보류 **#129** · 구 세대(`integration/026-home-tools` base) **21개** |
| 파일 교집합 | 16개 PR 합계 **69개 고유 파일** 중 **6개 파일만 2개 PR이 공유** → 겹침 쌍 **4쌍** (#212×#215 · #212×#216 · #212×#221 · #213×#221) |
| 텍스트 충돌 (누적 시뮬레이션) | **2개 지점 · 3개 파일** — `#216`→`site/static/css/tool-pages.css`, `#221`→`CHANGELOG.md`·`HANDOFF.md` (모두 **양쪽 추가 항목 병존**으로 해소, 다른 14개 PR은 무충돌 병합) |
| 시맨틱 테스트 충돌 | **5건 / 5개 스위트** — #214×#217(120a 1건) · #217×#220(121a 1건) · #215×source(109a·114a_ops·091a 각 1건). 해소 diff 확정(§4.5, 5파일 +14/-8) |
| 누적 트리 검증 | 해소 전: build ✅ · check_build 오류 0·경고 0 ✅ · JS ✅ · 신규 스위트 282 passed·2 failed·2 skipped / 109a 1 failed / 091a 1 failed / 114a_ops 1 failed. **해소 커밋 후: 신규 스위트 284 passed·2 skipped·58 subtests · 109a 132 passed · 091a 49 passed · 114a_ops 14 passed — 전부 그린** |
| 안전 병합 시퀀스 | **16단계 확정** — §4.3 (`214 → 217 → 220 → 224 → 226 → 223 → 227 → 218 → 219 → 222 → 225 → 213 → 215 → 212 → 216 → 221` + 릴리스 정합성 커밋 1개) |
| KPI 템플릿 | `data/templates/125a-kpi-report-template.json` — `status: "template_pending_live_data"`, 실측 칸 전부 `null`(PENDING) / 합성 예시 분리. 창 `[D-13 00:00 KST, D+1 00:00 KST)` · `first_seen <= report_date - 14` · `is_test`·`results<0`·PII 마스킹 제외. PR #224 `analytics_reports_5.sql` ④ · PR #217 `analytics.sql` ④ 와 **정합**(공백 정규화 시 SQL 본문 완전 일치) |
| 로컬 검증 | `build.py --clean` ✅ · `check_build.py` **오류 0 · 경고 0** ✅ · `run_js_tests.py` ✅ · `pytest tests/125a/` **49 passed · 1 skipped** (누적 병합 트리 50 passed) ✅ (§6) |

---

## 1. 기준 상태

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `95b1014f30880dfbe59691e417007196c70eb476` (PR #211, 2026-12-25) — 확인 중 변동 없음 |
| 작업 브랜치 | `feat/125a-release-gate-and-kpi-template` (별도 워크트리 `/workspace/work/125a-wt`) |
| 시뮬레이션 워크트리 | `/workspace/work/125a-sim` (`--detach` at `95b1014f`, 원격 push 없음) |
| 신규 파일 | `docs/125a-release-gate-merge-sequence-and-kpi.md` · `data/templates/125a-kpi-report-template.json` · `scripts/kpi_report_125a.py` · `tests/125a/test_125a_kpi_template.py` |
| 기존 파일 수정 | **0** (`dist/**` 미커밋 — 빌드 후 되돌림) |
| 원격에 남긴 것 | 본 브랜치 push 와 Draft PR 1건뿐. **병합·배포 없음** |

---

## 2. 열린 PR 전수 조회 및 분류

`gh pr list --state open --limit 200` 실측(2026-12-26 03:xx KST): **열린 PR 39개**.

### 2.1 병합 후보 — #212~#227 (16개 · 119~124차 + 125-B/C 포함)

전부 `isDraft=true` · `baseRefName=source` · `mergeable=MERGEABLE` / `mergeStateStatus=CLEAN` · CI **`Build and test` SUCCESS · `screenshots` SUCCESS**(Pages Prepare/Deploy 는 Draft 라 SKIPPED).

| PR | 차수 | head 브랜치 | HEAD | 파일 | +/− | 비고 |
|---|---|---|---|---|---|---|
| #212 | 119-B | `feat/119b-ui-ux-tools` | `152c9837d8` | 9 | +63/−5 | `scripts/build.py`·tool-pages css/js 수정 |
| #213 | 119-C | `feat/119c-e2e-audit-i18n-gate` | `ae04dac461` | 3 | +88/−0 | `check_build.py` i18n 게이트 · nexa-chrome.css |
| #214 | 119-A | `feat/119a-zero-result-data-coupons-and-tests` | `93c7753c63` | 16 | +1237/−55 | `data/apps.json` 별칭 · 기존 테스트 8종 갱신 |
| #215 | 120-C | `feat/120c-seo-perf-security-audit` | `488a518ae8` | 2 | +78/−1 | ⚠ merge-base `4a7389f6`(33커밋 뒤·stale base) · robots `/api/`·404 소문자 |
| #216 | 120-B | `feat/120b-ui-ux-tools-accessibility` | `28fba2cd80` | 5 | +56/−4 | tool-pages css/js · style.css |
| #217 | 120-A | `feat/120a-cms-cache-supabase-and-ananta-schema` | `3b8448a0cb` | 7 | +2511/−0 | `analytics.sql` ④ 가산 · ananta schema |
| #218 | 121-C | `feat/121c-dual-hub-missions-stale-e2e` | `54900d3816` | 1 | +296/−0 | ⚠ stale base · 테스트만 |
| #219 | 122-C | `feat/122c-search-events-pii-fuzz` | `b6623ee6c1` | 1 | +230/−0 | ⚠ stale base · 테스트만 |
| #220 | 121-A | `feat/121a-missions-audit-and-puzzles` | `e0239b4413` | 7 | +1900/−18 | missions.json · puzzle-guides.json · 스크립트 |
| #221 | 121~125-B | `feat/121-125b-integrated-ux` | `c330ce9526` | 5 | +80/−0 | nexa-chrome.css · CHANGELOG/HANDOFF |
| #222 | 123-C | `feat/123c-4hubs-cross-nav-cls-e2e` | `7204c932a1` | 1 | +46/−0 | ⚠ stale base · 테스트만 |
| #223 | 124-C | `feat/124c-full-site-crawl-seo-audit` | `4f46b1ae3e` | 2 | +171/−1 | ⚠ stale base · 가이드 1건 수정 + 테스트 |
| #224 | 122-A | `feat/122a-supabase-rls-and-analytics-reports` | `08b91e5e7e` | 5 | +2875/−2 | `analytics_reports_5.sql` 신규(④ 포함) |
| #225 | 125-C | `feat/125c-rc-full-regression-ga4-gate` | `28e797d026` | 1 | +147/−0 | ⚠ stale base · 테스트만 |
| #226 | 123-A | `feat/123a-four-core-games-sync-and-audit` | `a83d1e61cf` | 7 | +1790/−8 | 4대 게임 감사 · `tests/m1c-arc/test_arc_m1c.js` |
| #227 | 124-A | `feat/124a-evergreen-drafts-and-seo-checklist` | `92e3b327ea` | 3 | +4368/−0 | 에버그린 초안 5편 · 체크리스트 |

합계 16개 PR: **+15,936 / −94**, 69개 고유 파일.

- **stale base 주의**: #215·#218·#219·#222·#223·#225 6개는 merge-base 가 옛 `source`(`4a7389f6`, PR #184 시점 · 33커밋 뒤)다. GitHub 상 `MERGEABLE/CLEAN` 이고 시뮬레이션에서도 자동 병합에 성공했지만, 시퀀스에서 **최신-base PR(§4.3 앞 7개) 뒤에 배치**해 3-way 병합 범위를 좁혔다.

### 2.2 범위 밖/오래된 PR 분류 (23개)

| 분류 | PR | 근거 |
|---|---|---|
| **중복/대체 close 후보** | **#210** (`feat/118b-ci-i18n-fix`, base `feat/117b-home-favs-recent-chips`) | 118-B "누락 i18n 키 7종 추가" — 추가한 7키(`search.empty_cta.{codes,silver,lol}`, `search.empty_pii`, `guides.tools`, `toolpage.guides`, `toolpage.guides_all`)가 **현 `source` `data/i18n.json` 에 이미 전부 존재**(실측 True×7). base 도 옛 기능 브랜치라 `source` 대상이 아님 → **닫기(대체됨)** 후보. |
| **보류 (범위 밖)** | **#129** (`feat/sprint1-ssot-schema`, base `source`) | 12-22 Gemini Sprint 1 SSOT 스키마(16개 신규 파일 +5522). Draft 아님 · `screenshots` **FAILURE** · 4일째 갱신 없음 · 대상 16개 PR 과 파일 교집합 **0** · `source` 상대 `merge-tree` 무충돌. 125차 범위 밖 → 별도 판단까지 **보류**. |
| **보류/정리 (구 세대)** | **21개** (#69·#76·#77·#79·#85·#87·#89·#90·#99·#101·#103·#104·#106·#109·#111·#115·#117·#118·#121·#122·#127) | base 가 전부 `integration/026-home-tools`(source 와 다른 계보) · 20개 `CONFLICTING`(그중 19개 Draft) · 1개(`#101`)만 MERGEABLE · `#127`만 비Draft. 12-20~22 이후 갱신 없음 → 125차 대상 아님. |

---

## 3. 파일 교집합 매트릭스 (16개 PR × 69개 고유 파일)

`gh api .../pulls/{n}/files --paginate` 실측. 16개 PR 중 **파일을 공유하는 쌍은 4쌍**뿐이고, 6개 고유 파일만 2개 이상 PR 이 건드립니다(나머지 63개 파일은 단일 PR 소유).

### 3.1 2개 이상 PR 이 공유하는 파일 (6개)

| 파일 | 겹치는 PR | 판정 (merge-tree 실측) |
|---|---|---|
| `scripts/build.py` | #212, #215 | 다른 영역(toolpage 컴포넌트 경계 vs robots/404) → **자동 병합(무충돌)** |
| `site/static/js/tool-pages.js` | #212, #216 | 다른 영역(빠른 이동 컴포넌트 vs 복사 실패 안내) → **자동 병합(무충돌)** |
| `site/static/css/nexa-chrome.css` | #213, #221 | 서로 다른 위치(1320px 미디어쿼리 vs 파일 끝 121~125-B 블록) → **자동 병합(무충돌)** |
| `site/static/css/tool-pages.css` | #212, #216 | **둘 다 파일 끝에 블록 추가 → 텍스트 충돌 1건** (양쪽 유지로 해소) |
| `CHANGELOG.md` | #212, #221 | **둘 다 제목 바로 아래에 항목 추가 → 텍스트 충돌** (양쪽 유지) |
| `HANDOFF.md` | #212, #221 | **둘 다 제목 바로 아래에 항목 추가 → 텍스트 충돌** (양쪽 유지) |

### 3.2 겹침 쌍 4쌍 (파일 교집합)

| 쌍 | 공유 파일 수 | 공유 파일 | 결과 |
|---|---|---|---|
| #212 × #215 | 1 | `scripts/build.py` | 자동 병합 |
| #212 × #216 | 2 | `tool-pages.css`, `tool-pages.js` | css 1건 충돌 · js 자동 병합 |
| #212 × #221 | 2 | `CHANGELOG.md`, `HANDOFF.md` | 2건 충돌 |
| #213 × #221 | 1 | `nexa-chrome.css` | 자동 병합 |

- 정적 교집합이 0인 나머지 116개 쌍은 파일 단계에서 충돌할 수 없다(단, **시맨틱 테스트 충돌은 파일 교집합 없이도 발생** — §4.5).
- `git merge-tree --write-tree <A> <B>` 120쌍 전수: **충돌 2쌍**(#212×#216, #212×#221)뿐 — 위 표와 일치.

---

## 4. 안전 병합 시퀀스 & 누적 병합 시뮬레이션 (실측)

### 4.1 방법

- 별도 **detached 워크트리** `/workspace/work/125a-sim` 을 `95b1014f` 에서 시작(`git reset --hard 95b1014f && git clean -fd`).
- 시퀀스대로 `git merge --no-commit --no-ff <PR head>` → 결과가 clean 이면 시뮬레이션 커밋, 충돌이면 파일·해소안 적용 후 커밋 → 다음 PR. **원격 push·`source` 반영 없음**(로컬 시뮬레이션 커밋 SHA 는 비공개·임시).
- 누적 트리에서 `build.py --clean` → `check_build.py` → `run_js_tests.py` → pytest(신규 16개 스위트 + 기존 스냅샷 주의 스위트) 실행.

### 4.2 시퀀스 설계 원칙

1. **데이터·계약 PR 먼저** — 최신 base(95b1014f)를 쓰는 7개(#214·#217·#220·#224·#226·#223·#227)을 먼저 넣어 `data/apps.json`·`missions.json`·`analytics.sql`·`analytics_reports_5.sql` 같은 SSOT 가 자리 잡게 한다.
2. **테스트 전용(stale base) 다음** — #218·#219·#222·#225 (신규 파일만, 4a7389f6 기반).
3. **게이트·보안** — #213(i18n 게이트, `check_build.py`) → #215(robots `/api/`·404 소문자 리다이렉트). #213 을 먼저 넣어 i18n 게이트가 이후 모든 커밋을 감시하게 한다.
4. **공용 UI/CSS 겹침은 마지막** — #212 → #216 → #221. 겹침 4쌍이 이 세 PR 에 몰려 있어 앞 단계의 무충돌 병합을 방해하지 않는다.
5. **마지막에 릴리스 정합성 커밋 1개** — 누적에서만 드러나는 시맨틱 테스트 충돌 5건을 한 번에 해소(§4.5).

### 4.3 확정 시퀀스 16단계 (실측 결과)

| 단 | PR | 차수 | 결과 | 로컬 시뮬레이션 커밋(미push) |
|---|---|---|---|---|
| 1 | #214 | 119-A | clean | `d7890741` |
| 2 | #217 | 120-A | clean | `af5e387a` |
| 3 | #220 | 121-A | clean | `a6a22df7` |
| 4 | #224 | 122-A | clean | `a443b307` |
| 5 | #226 | 123-A | clean | `81a3a611` |
| 6 | #223 | 124-C | clean | `490375b9` |
| 7 | #227 | 124-A | clean | `c2fabd58` |
| 8 | #218 | 121-C | clean | `be302472` |
| 9 | #219 | 122-C | clean | `177f7c46` |
| 10 | #222 | 123-C | clean | `10bf48f3` |
| 11 | #225 | 125-C | clean | `96ecd7b4` |
| 12 | #213 | 119-C | clean | `3faf7222` |
| 13 | #215 | 120-C | clean | `64aae7b9` |
| 14 | #212 | 119-B | clean | `743f08e0` |
| 15 | #216 | 120-B | ⚠ **충돌 1파일 해소** — `site/static/css/tool-pages.css` | `4256d12d` |
| 16 | #221 | 121~125-B | ⚠ **충돌 2파일 해소** — `CHANGELOG.md`, `HANDOFF.md` | `5d3f3db2` |
| — | (정합성 커밋) | — | 5개 테스트 단언 해소(§4.5) | `595587e9` |

- 16개 중 **14개는 `git merge --no-commit` rc 0**(무충돌), 2개만 충돌(3파일) → 아래 해소안으로 각 단 커밋.
- 이 순서는 "한 PR 씩 병합 → 매 단 clean/해소" 가 유지된다. 다른 순서(PR 번호 오름차순 #212→#227)도 동일한 2지점에서만 충돌하지만, `#212` 가 먼저 들어가면 `#216`·`#221` 충돌이 초반에 나고 `#215` 같은 stale PR 의 3-way 범위가 커지므로 위 순서를 권장한다.

### 4.4 텍스트 충돌 2지점 — 파일·원인·해소안

#### (1) 단 15 · #216 × #212 — `site/static/css/tool-pages.css`

- 원인: 두 PR 모두 파일 **끝**(기존 마지막 줄 `.tc-share-bar .tc-btn { min-width: 44px; … }` 뒤)에 CSS 블록을 **추가(additive)** 했다.
- 충돌 블록(양쪽 모두 유효한 추가 규칙):
  - HEAD(#212, 119-B): `/* 119-B: 도구 상단 빠른 이동… */ .tc-quicknav … @media (prefers-reduced-motion: reduce) { .tc-pick, .tc-btn, .tc-quicknav a, .tc-jump a, .tc-recent a { transition: none; } }`
  - incoming(#216, 120-B): `/* 120-B: 결과 요약·복사 버튼 첫 화면 위계 */ .tc-result … .tc-answer … @media (prefers-reduced-motion: reduce) { .tc * { transition: none !important; animation: none !important; } }`
- **해소**: 충돌 마커만 제거하고 **양쪽 블록 모두 유지** (119-B 블록 → 빈 줄 → 120-B 블록). 서로 다른 셀렉터라 우선순위 충돌 없음. 120-B 의 `prefers-reduced-motion` 규칙이 `.tc *` 로 더 넓어 두 규칙이 공존해도 무해.
- (같은 쌍의 `site/static/js/tool-pages.js` 는 자동 병합됨 — #212 는 `data-component` 속성/스크롤 behavior, #216 은 클립보드 실패 안내.)

#### (2) 단 16 · #221 × #212 — `CHANGELOG.md` · `HANDOFF.md`

- 원인: 두 PR 모두 문서 제목(`# CHANGELOG …` / `# HANDOFF.md …`) 바로 아래 빈 줄 위치에 항목을 **추가**했다.
  - #212: `## 2026-12-25 · 119-B UI/UX·도구 고도화` (+ HANDOFF `## 2026-12-25 · 119-B UI/UX·도구 고도화 (Draft PR · 병합·배포 안 함)`)
  - #221: `## 2026-12-26 · 121~125-B 통합 UX 마감 (Draft)` (+ HANDOFF `## 2026-12-26 · 121~125-B 통합 (Draft PR · 병합·배포 안 함)`)
- **해소**: 두 항목 모두 유지, 파일 관례(최신 날짜가 위)대로 **`2026-12-26 · 121~125-B` 를 위**에, `2026-12-25 · 119-B` 를 그 아래에 둔 뒤 기존 `## 2026-12-24 · 104-B` 으로 이어간다.
- (`nexa-chrome.css` 의 #213×#221 겹침은 자동 병합 — 1320px 미디어쿼리와 파일 끝 블록이 서로 떨어져 있음.)

### 4.5 시맨틱 테스트 충돌 5건 (누적 트리에서만 드러남) — 원인·해소안

텍스트 충돌은 없지만 **한 PR 의 테스트가 다른 PR 병합 전 상태를 "사실 고정"으로 단언**하거나, 이전 스냅샷이 새 기능을 "미구현"으로 단언해 실패하는 경우입니다. 모두 125-A 시뮬레이션에서 실측했고, 해소안을 누적 트리에 적용해 전부 통과를 확인했습니다(§4.6).

| # | 발생 조합 | 테스트 (파일::단언) | 실패 원인 | 해소(릴리스 정합성 커밋) |
|---|---|---|---|---|
| S1 | #214(119-A) × #217(120-A) | `tests/120a/test_120a_cms_ananta_and_retention.py` :: `InitialConsonantAndI18nTests::test_initial_consonant_search_simulation` | 120-A 테스트가 "119-A 미병합(source 기준)" 전제로 `ㄹㅌㅊ`·`ㄹㄷㅋㄷ` 가 `APPS` 별칭에 **없다**고 `assertNotIn` → #214 병합 후 존재 | `assertNotIn` → **`assertIn`(존재 검증)으로 전환** |
| S2 | #217(120-A) × #220(121-A) | `tests/121a/test_121a_missions_integrity_and_puzzles.py` :: `test_actual_missions_sheet_cli_rc_zero` | 121-A CLI 테스트가 자동 스캔 **targets 1개 · rows 52** 고정 → #217 의 `data/schemas/ananta-missions.sample.json`(3행)이 생기자 자동 스캔이 **targets 2 · rows 55** | `ANANTA_SAMPLE.is_file()` 로 조건화: `targets = 1 + extra`, `rows = 52 + 3*extra` (파일 있으면 2/55) |
| S3 | #215(120-C) × source(109-A 스냅샷) | `tests/109a/test_109a_readiness.py` (dist 404 체크) | "dist 404: 대소문자 소문자 리다이렉트 **미구현**(사실 고정)" 단언 — #215 가 `location.replace(lower…)` 구현 | 단언을 **"구현(120-C)" 존재 검증**으로 전환 (`"location.replace" in t404 and "toLowerCase" in t404`) |
| S4 | #215(120-C) × source(114-A ops 스냅샷) | `tests/114a_ops/test_114a_ops_checklist.py` :: `test_robots_txt` | `Disallow` 줄 없음 + robots 원문 완전 일치 단언 — #215 가 `Disallow: /api/` 추가 | `disallow in ([], ["Disallow: /api/"])` 허용 + 기대 원문에 `Disallow: /api/\n` 반영(병합 전/후 모두 통과) |
| S5 | #215(120-C) × source(091-A 스냅샷) | `tests/091a/test_measurement_091a.py` (`ROBOTS_CASES`) | `"Disallow: /" not in robots_txt` 부분 문자열 검사가 `Disallow: /api/` 를 오탐 | 정규식 `^Disallow:\s*/(?!api/)` 가 없을 것(전체 차단만 금지)으로 교체 |

- 해소 diff 규모: **5파일 +14/−8** (테스트 단언만 수정, 제품 코드·데이터 무수정).
- 이 커밋은 릴리스 PR(또는 병합 직전 정합성 커밋)에 넣는다. **본 125-A PR 은 위 테스트 파일들이 속한 다른 PR 브랜치를 수정하지 않는다**(충돌 회피 원칙).
- 124-A(#227)의 `tests/124a` 는 `Disallow: /api/` 가 있으면 `/api/` 만 허용하도록 이미 조건화돼 있어 통과(시뮬레이션 확인). 120-C (#215) 자신의 `tests/120c` 도 통과.

### 4.6 누적 트리 검증 결과 (실측)

**공통 (해소 전·후 동일)**
- `python3 scripts/build.py --clean` → rc **0**
- `python3 scripts/check_build.py` → **`콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0`** (119-C i18n 게이트 포함)
- `python3 tests/run_js_tests.py` → **`모든 스크립트 동작 확인`** (rc 0)

**해소 전(단 16 병합 직후, HEAD `5d3f3db2`)** — 신규 16개 스위트(`tests/119a … tests/125c`)

| 스위트 | 결과 |
|---|---|
| `pytest tests/119a … tests/125c` (16 dirs) | **282 passed · 2 failed · 2 skipped · 58 subtests** — FAILED: `tests/120a::…::test_initial_consonant_search_simulation` · `tests/121a::…::test_actual_missions_sheet_cli_rc_zero` (2 skipped = pglast 미설치 122-A 파서 검사) |
| `tests/109a/test_109a_readiness.py` | 131 passed · **1 failed** (S3) |
| `tests/091a/test_measurement_091a.py` | 48 passed · **1 failed** (S5) |
| `pytest tests/114a_ops` | 13 passed · **1 failed** (S4) |

**해소 커밋 적용 후(HEAD `595587e9`)** — 전부 그린

| 검증 | 결과 |
|---|---|
| `pytest tests/119a … tests/125c` (16 dirs) | **284 passed · 2 skipped · 58 subtests passed** |
| `tests/109a/test_109a_readiness.py` | **132 passed · 0 failed** |
| `tests/091a/test_measurement_091a.py` | **49 passed · 0 failed** |
| `pytest tests/114a_ops` | **14 passed** |
| 기존 스냅샷 스크립트: `tests/064/test_freshness_064f.py` | 0 failed |
| `tests/094a/test_coupon_pages_094a.py` | 174 passed · 0 failed |
| `tests/095a/test_095a_regression.py` | 모두 통과 |
| `tests/097a/test_097a_seo_data.py` | 265 passed · 0 failed |
| `tests/099a/test_099a_seo_data.py` | 395 passed · 0 failed |
| `tests/104a`(pytest) · `tests/104b` · `tests/107a` · `tests/110a` · `tests/111a` · `tests/112a` · `tests/115a` · `tests/116a` · `tests/117a` · `tests/118a` | 전부 통과 (104a 14 · 110a 10 · 111a 9 · 115a 106 · 116a 40 · 117a 13 · 118a 13 passed) |
| `tests/113a/test_113a_migration_map.py` | 통과 (122-A 가 `*.sql` 3개 스냅샷 갱신 반영) |

**결론**: 누적 PR 16개는 **텍스트 충돌 2지점(3파일) + 시맨틱 테스트 단언 5건**만 해소하면 데이터·테스트 충돌 0 으로 누적 병합·전체 그린이 확인됩니다.

---

## 5. 1차 검증 KPI 리포트 템플릿 최종 점검

### 5.1 KPI 목표 (내부 기준 · 사이트 미표시)

| # | KPI | 목표 | 단위 | 판정 |
|---|---|---|---|---|
| ① | 첫 검색 브라우저 (`first_search_browsers`) | **200 이상** | 고유 브라우저(session_id) | ≥200 PASS · <200 FAIL · null PENDING |
| ② | 14일 KST 재검색률 (`research_rate_14d_pct`) | **15% 이상** | % (소수 2자리) | ≥15.0 PASS · <15.0 FAIL · null PENDING |

- 두 KPI 모두 **내부 기준이며 사이트 화면에 표시하지 않는다** (`site_visible: false`).
- **정의 해석(명시)**: 지시 보드 125차 문구 "첫 검색 브라우저 200개 이상 / 14일 KST 재검색률 15% 이상" 중 ① 은 현 스키마에 맞춰
  **"측정 창 안에 비테스트 검색을 1건 이상 남긴 고유 브라우저 키(session_id) 수"** 로 운영 해석했고, 보조 지표 `new_first_seen_browsers`(전체 이력의 `first_seen` 이 창 안인 신규 브라우저 수)를 함께 기록합니다.
  브라우저 단위는 120-A·122-A ④ 절과 같은 **`session_id`(30분 anchor 세션 UUID) 대리 키**의 한계를 그대로 명시합니다.
- ② 는 **④ 절 SQL 의 `researched_rate_pct` 와 같은 값**을 씁니다.

### 5.2 측정 창 · 관찰 완료 · 제외 규칙 (템플릿에 고정)

| 규칙 | 값 |
|---|---|
| 측정 창 | **`[D-13 00:00:00 KST, D+1 00:00:00 KST)`** = 14개 KST 달력일 · 반열린 구간(시작 포함 · 끝 미포함) · UTC 로는 `[D-14 15:00:00Z, D 15:00:00Z)` |
| 예시(D=2026-12-26) | `2026-12-13T00:00:00+09:00` ~ `2026-12-27T00:00:00+09:00` (UTC `2026-12-12T15:00:00Z` ~ `2026-12-26T15:00:00Z`) |
| first_seen | 그 브라우저의 **비테스트 검색 전체 이력** 중 가장 이른 KST 날짜(`is_test=true` 무시 · 창 밖 포함) |
| 관찰 기간 | `[first_seen+1일 00:00 KST, first_seen+15일 00:00 KST)` = first_seen+1일 ~ +14일 |
| **관찰 완료** | **`first_seen <= report_date - 14`** — D-14 포함 / **D-13·D 제외**(관찰 미완료 → 분모 제외, `excluded_incomplete_events`·`incomplete_browsers` 로만 집계) |
| 재검색 인정 | `[zero_date+1일 00:00 KST, zero_date+15일 00:00 KST)` 안 같은 `query_norm` · `results >= 0` · `is_test=false` · 자기 자신 제외 — **당일(0일) 제외 · +14일 23:59:59 포함 · +15일 00:00:00 제외** |
| 공식 | `researched_rate_pct = round(researched_events / zero_result_events × 100, 2)` · 분모 0 → `null`(PENDING) |
| `is_test=true` 제외 | 모든 계산에서 제외, 창 안 건수만 `test_events_excluded` |
| `results<0`(unknown) 제외 | 분모·분자에서 제외, 관찰 완료 브라우저의 것만 `unknown_results_events` |
| PII 마스킹 제외 | 이메일·URL·전화·주민번호·카드·긴 숫자열 검색어는 `query_norm` 없음(마스킹) → 집계 제외(`pii_masked_events`), `scripts/search_pii_guard.py` (`sanitize_query` · 80자 절단은 PII 검사 뒤) |

### 5.3 PR #224(122-A) · PR #217(120-A) ④ 절과의 정합성 (실측)

| 항목 | PR #224 (122-A) `supabase/analytics_reports_5.sql` ④ | PR #217 (120-A) `supabase/analytics.sql` ④ | 일치 |
|---|---|---|---|
| 창 | `(p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start` ~ `(p.report_date + 1)::timestamp at time zone 'Asia/Seoul' as win_end` | 동일 | ✅ |
| 관찰 완료 경계 | `bf.first_seen <= p.report_date - 14` | 동일 | ✅ |
| 제외 | `is_test = false` · `z.results = 0` · `r.results >= 0` · `r.id <> z.id` | 동일 | ✅ |
| 출력 컬럼 7종 | `zero_result_events` · `researched_events` · `researched_rate_pct` · `excluded_incomplete_events` · `incomplete_browsers` · `unknown_results_events` · `test_events_excluded` | 동일 7종 | ✅ |
| SQL 본문 | ④ `with params as ( … from researched;` | 같은 본문 | ✅ **공백 정규화 시 완전 일치(2,290자)** |

- 두 파일의 ④ 절 SQL 본문을 공백 정규화(`\s+`→1칸)해 비교: **완전히 같음**(줄바꿈·정렬 공백만 다름). 템플릿의 `sql_alignment.tokens` 에 위 토큰 14개를 고정해 두었고 `tests/125a` 가 문서·템플릿·SQL 파일(병합된 경우)과 대조합니다.
- 125-A 시점에서 두 SQL 파일은 **열린 PR(#224·#217) 브랜치에만 있고 `source` 미병합**입니다 → 템플릿 `state_at_125a: "open_pr_not_merged"`.
- ① `first_search_browsers` 는 ④ 절에 없는 보조 지표라 `search_events` 에 같은 창·같은 제외로 distinct `session_id` 를 세는 규칙으로 정의했습니다(템플릿 `kpis[0].sql_source`).

### 5.4 템플릿 · 헬퍼 · 실측 상태

- **`data/templates/125a-kpi-report-template.json`** (`schema: nexa-kpi-report-template`, `schema_version: 1.0.0`)
  - `status: "template_pending_live_data"` · `data_status.live_data_available: false` · `site_visible: false`
  - `live_report`: 수치 칸 **전부 `null`**, `decision_*: "PENDING"` — **실측 데이터가 아직 없음**을 명시.
  - `synthetic_sample`: `is_synthetic: true` · "합성 예시 — 실측 아님. live_report 로 옮기지 말 것." 라벨로 **실측 칸과 분리**. 31개 이벤트(경계·제외 전 케이스)와 `expected`.
  - 그 외: `kpis`(2종 목표·연산자·정의·판정 규칙) · `measurement_window` · `observation_cohort` · `exclusions` · `pii_masking` · `sql_alignment`.
  - `live_report` 의 `decision_*` 는 `scripts/kpi_report_125a.py: evaluate()` 로 그대로 재판정할 수 있게 같은 키를 씁니다.
- **`scripts/kpi_report_125a.py`** (순수 함수 레퍼런스 구현 · SQL 미실행 · 실제 DB 실행 미검증)
  - `kst_window(report_date)` → `[D-13 00:00 KST, D+1 00:00 KST)`
  - `observation_cutoff(report_date)` → `D-14` · `complete_browsers(events, report_date)`
  - `count_first_search_browsers(events, report_date)` → `{first_search_browsers, new_first_seen_browsers}`
  - `compute_research_rate(events, report_date)` → `{zero_result_events, researched_events, researched_rate_14d_pct, excluded_incomplete_events, incomplete_browsers, unknown_results_events, test_events_excluded, pii_masked_events, complete_browsers, browsers_total}`
  - `evaluate_kpi(metric, value)` / `evaluate(first_search_browsers, research_rate_14d_pct)` → `PASS` / `FAIL` / `PENDING` (하나라도 `null` 이면 종합도 **PENDING** — 미측정을 FAIL 로 보지 않는다; 둘 다 PASS → PASS; 값이 있는데 하나라도 미달 → FAIL)
  - `load_template()` · `run_synthetic_sample()`
- **합성 예시 계산 결과(실측 재현)** — D=2026-12-26:

| 지표 | 값 | 판정 |
|---|---|---|
| first_search_browsers | **9** (new_first_seen_browsers 2) | <200 → **FAIL** |
| zero_result_events (관찰 완료 분모) | **7** | — |
| researched_events | **3** | — |
| researched_rate_14d_pct | **42.86** | ≥15.0 → **PASS** |
| excluded_incomplete_events / incomplete_browsers | 2 / 2 | 분모 제외 확인 |
| unknown_results_events / test_events_excluded / pii_masked_events | 1 / 3 / 1 | 제외 확인 |
| complete_browsers / browsers_total | 7 / 9 | — |
| 종합 | — | **FAIL** (① 미달 · ② 통과) |

- 합성 예시가 검증하는 경계: 창 시작 `12-13 00:00` 포함·직전 `12-12 23:59:59` 제외·끝 `12-27 00:00` 제외 · `first_seen = D-14` 포함 / `D-13`·`D` 제외 · 당일 재검색 제외 · `+1일 00:00:00` 포함 · `+14일 23:59:59` 포함 · `+15일 00:00:00` 제외 · `is_test` 재검색 무시 · `results=-1`(unknown) 재검색 불인정 · PII 마스킹 행 분모 제외.
- **실측 채우기 절차(수집 붙은 뒤)**: `live_report.report_date`(KST 달력일)와 ④ 절 결과 값을 채우고 → `kpi_report_125a.evaluate(first_search_browsers, researched_rate_14d_pct)` 로 `decision_*` 를 다시 계산 → `status` 를 `live_measured` 로 바꾼다(현재는 `template_pending_live_data`).
- **`tests/125a/test_125a_kpi_template.py`**: 템플릿 JSON 스키마 · 임계치 경계(199/200/201 · 14.99/15.0/15.01 · None → PENDING) · 합성 표본 계산·경계 규칙 · 관찰 미완료 제외 · SQL 토큰 정합(파일 존재 시) · 문서 필수 항목 검증.

---

## 6. 로컬 검증 (`feat/125a-release-gate-and-kpi-template`)

- `python3 scripts/build.py --clean` → rc 0
- `python3 scripts/check_build.py` → **오류 0 · 경고 0** (`콘텐츠 페이지 123개 · HTML 162개`)
- `python3 tests/run_js_tests.py` → 모든 스크립트 동작 확인
- `python3 -m pytest tests/125a/ -v` → **49 passed · 1 skipped** (50개 — skip 1개는 `test_sql_section4_bodies_equal_when_both_merged`: PR #224/#217 SQL 이 이 브랜치에 아직 없어 skip; 두 PR 이 병합된 누적 트리에서는 **50 passed** — §4.6) 
- **누적 병합 트리와의 정합 재확인**: §4.6 의 시뮬레이션 트리(`595587e9`)에 이 PR 의 신규 4파일을 얹고 `build.py --clean`(rc 0) · `check_build.py`(오류 0·경고 0) · `run_js_tests.py` ✅ · `pytest tests/119a…tests/125a/125c` **334 passed · 2 skipped · 58 subtests** · `tests/113a` 141 passed·0 failed 확인 — 125-A 파일은 어느 열린 PR 과도 겹치지 않는다.
- **기존 113-A 스냅샷 주의**: `tests/113a` 는 `scripts/`·`site/`·`data/` 전체에서 "supabase·postgres" 단어가 있는 파일 수가 **1개**(`scripts/search_pii_guard.py`)인지 검사한다. 125-A 신규 파일(`data/templates/125a-kpi-report-template.json`·`scripts/kpi_report_125a.py`)에는 그 단어를 **쓰지 않았고**(SQL 파일명만 표기), 이 PR 기준 `tests/113a` 는 통과한다. `*.sql` 파일 수도 늘리지 않는다.
- `dist/**` 는 커밋하지 않는다(빌드 후 되돌림).

---

## 7. 미확인 / 한계

- **실측 KPI 데이터 없음** — 정적 사이트는 이벤트 저장소에 연결돼 있지 않다(analytics 기본 비활성). 리포트의 실측 칸은 모두 `null`·`PENDING` 이며, 합성 예시 수치(9 / 42.86%)는 **실측이 아니다**. 실제 200/15% 달성 여부는 미확인.
- **실제 Postgres/Supabase 실행 미검증** — ④ 절 SQL 은 정적 검증(120-A·122-A 테스트)만 된 제안이며, 125-A 는 SQL 을 실행하지 않았다. ④ SQL 두 판본(120-A·122-A)의 본문 일치는 문자열 대조로 확인.
- **브라우저 대리 키 한계** — `session_id`(30분 anchor 세션)가 브라우저 ID 가 아니므로 "브라우저 수"는 상한 성격이다(120-A·122-A 문서와 같은 한계). 실서비스의 브라우저 단위 익명 ID 는 122차 스키마 변경 사항.
- **"첫 검색 브라우저" 정의** — 지시 보드 문구를 운영 해석(창 안 검색 고유 session_id)으로 고정했고 `new_first_seen_browsers` 를 보조로 병기했다. 차주 정의 확정이 필요하면 `kpis[0].definition` 만 바꾸면 된다.
- **누적 시뮬레이션은 로컬 detached 워크트리 결과** — 원격 PR 상태는 시뮬레이션 후에도 변하지 않았고(병합·push 없음), PR head 가 바뀌면 시뮬레이션 재실행이 필요하다. 시뮬레이션 커밋 SHA 는 로컬 임시 값이다.
- **GitHub Actions 에서 pytest 는 돌지 않는다** — CI 는 build/check_build/JS/배포 산출물 검증만 수행한다. 위 pytest 결과는 로컬 실행 기록이다.
- **stale base 6개 PR**(#215·#218·#219·#222·#223·#225)은 현재 병합 성공하지만, 기준이 옛 `source`(33커밋 뒤)라 이후 `source` 가 더 움직이면 재검증이 필요하다.

---

## 8. 재현 명령

```bash
# 기준
git fetch origin source && git rev-parse origin/source     # 95b1014f30880dfbe59691e417007196c70eb476

# 별도 detached 워크트리에서 누적 병합 시뮬레이션 (push 없음)
git worktree add --detach /workspace/work/125a-sim origin/source
cd /workspace/work/125a-sim && git reset --hard 95b1014f && git clean -fd
for pr in 214 217 220 224 226 223 227 218 219 222 225 213 215 212 216 221; do
  git merge --no-commit --no-ff <PR head SHA> || echo "conflict at #$pr"
done
# 216: site/static/css/tool-pages.css 양쪽 블록 유지 / 221: CHANGELOG.md·HANDOFF.md 양쪽 유지 → 각각 commit
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
python3 -m pytest tests/119a tests/119b tests/119c tests/120a tests/120b tests/120c tests/121a tests/121c tests/121_125b tests/122a tests/122c tests/123a tests/123c tests/124a tests/124c tests/125c -q
```

---

## 부록 A — 이 PR 의 파일

| 파일 | 내용 |
|---|---|
| `docs/125a-release-gate-merge-sequence-and-kpi.md` | 이 문서 |
| `data/templates/125a-kpi-report-template.json` | 1차 검증 KPI 리포트 템플릿 (`status: template_pending_live_data` · 실측 null / 합성 예시 분리) |
| `scripts/kpi_report_125a.py` | KPI 계산·임계치 판정 레퍼런스 헬퍼 (순수 함수) |
| `tests/125a/test_125a_kpi_template.py` | 템플릿 스키마 · 임계치 경계 · 합성 표본 · 관찰 미완료 제외 · SQL 정합 · 문서 검증 |
