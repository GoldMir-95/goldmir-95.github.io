# 118-A — PR #185~#207 통합 정합성 점검(안전 병합 시퀀스) · 결과 0건 TOP 20 별칭·가이드 초안

> 118-A · 2026-12-25 KST · Pickle
> 기준 `origin/source` **`4a7389f62a09511ebd1393aa850c6cc98f063689`** (PR #184 병합본) → 작업 브랜치 `feat/118a-pr185-207-audit-and-zero-result-drafts`
> 이 작업은 **신규 3파일만 추가**합니다 — `docs/118a-pr185-207-integration-and-zero-result-drafts.md` · `data/drafts/118a-zero-result-aliases.json` · `tests/118a/test_118a_integration_and_aliases.py`.
> 기존 코드·데이터·`config.json`·워크플로 수정 **0건**, 열린 PR #185~#207 브랜치 무수정(특히 #205·#206 뮤즈 담당 파일 무수정), **병합(`gh pr merge`)·운영 배포·`source` push 없음**, `dist/**` 미커밋, **1회 수행 후 종료**.
> 병합 시뮬레이션은 `origin/source` 에서 만든 detached 워크트리 `/workspace/work/118a-sim` 에서 로컬 커밋(`--no-ff`)만으로 수행했고 push 하지 않았습니다(`origin/` 반영 0건).

---

## 0. 결론 요약

1. **열린 PR #185~#207 = 23개, 전부 Draft · open · GitHub mergeable `MERGEABLE`**. base 는 19개가 `source`, 4개가 스택 브랜치다 — `#198→feat/112b-browser-regression`, `#203→feat/114b-jump-chip-share-audit`, `#205→feat/115b-silver-palace-ux`, `#206→feat/116b-search-optout-zero-cta`. 2026-12-25 19:0x KST 기준 head CI 는 **#205·#206 만 `Build and test` FAILURE**(둘 다 같은 원인, §6), 나머지는 성공(단 #201·#203 은 동시성 취소 중복 run 때문에 GitHub mergeStateStatus 가 `UNSTABLE`).
2. **git ancestry(실측)**: `#196 → #198`, `#201 → #203 → #205 → #206` 두 줄기가 유일한 스택이다. `#196`(112-B)은 `source` 위 단일 커밋(`760823ee`)이고 `#186·#188·#189~#194` 의 변경을 **내용으로 포함(대체, superseded)** 한다. `#201`(114-B)은 `#195·#197` 의 문서·테스트 4파일을 **갱신본으로 포함(대체)** 한다(#195/#197 원 브랜치는 114-A 갱신 전 스냅샷). `#201·#203·#205·#206` 은 git ancestry 상 `#196` 을 **포함하지 않는다** — 서로 다른 스냅샷 커밋이다.
3. **대체·제외(따로 병합하지 않음)**: `#186·#188·#189·#190·#191·#192·#193·#194`(→ #196 으로 대체), `#195·#197`(→ #201 로 대체). **병합 후보 13개**: `#185 · #187 · #196 · #198 · #199 · #200 · #201 · #202 · #203 · #204 · #205 · #206 · #207`.
4. **안전한 `source` 병합 후보 시퀀스(실측)**:
   `① #185 → ② #187 → ③ #196 → ④ #198 → ⑤ #199 → ⑥ #200 → ⑦ #202 → ⑧ #204 → ⑨ #207 → ⑩ #201* → ⑪ #203 → ⑫ #205 → ⑬ #206*`
   detached 워크트리 실제 `git merge --no-ff` 13단계 중 **11단계 충돌 0**, **2단계는 각 1파일 CSS 줄 충돌**뿐 — ⑩ `site/static/css/style.css`(2헝크, #201 버전=theirs 채택), ⑬ `site/static/css/tool-pages.css`(1줄, #206 버전=theirs 채택)로 해소하면 rc 0, 최종 tree `570c5389c623c3e24dd9096be37f7436ab4227dd`. 최종 트리에서 `build.py --clean` ✅ · `check_build.py` 오류 0·경고 0 ✅ · `run_js_tests.py` ✅.
   - 순서를 바꿔 #201 스택을 #196 앞에 두면 #196 병합에서 3파일(`scripts/build.py`·`style.css`·`tool-pages.css`) 충돌이 난다 → **결합본(#196) 먼저, 114-B 스택 나중**이 맞다.
5. **#205·#206 CI 실패 원인(읽기만, 수정 안 함 — 118-B 뮤즈 몫)**: `Build site (dist/)` 단계에서 `[build] 오류: i18n 키가 없습니다: search.empty_cta.codes` 로 즉시 중단. #205 커밋이 110-A 의 `SEARCH_EMPTY_CTAS`·`search_empty_ctas()`·`data-empty-ctas`·`search.empty_pii` 코드를 `scripts/build.py` 에 들여왔는데, 그 4개 키(`search.empty_cta.codes/silver/lol`, `search.empty_pii`)는 **PR #191(→#196)의 `data/i18n.json` 에만 있고** #205/#206 스택(#201→#203→#205→#206)에는 없다. 로컬에서 #205 head 로 같은 오류를 그대로 재현했다. #196 병합 후에는 이 스택이 정상 빌드된다(시뮬레이션 최종 트리에서 확인).
6. **시맨틱 스냅샷 주의 항목(최종 병합 트리 실측, git 충돌 아님)**: `tests/109a` 1 FAIL(114-A 문서의 알려진 1건 그대로) · `tests/112a` **0 FAIL**(#201 갱신 반영) · `tests/113a` **3 FAIL**(#202 missions 별칭 141개 추가, #204 `*.sql` 2개·`supabase/` 추가로 113-A 스냅샷 노후) · `tests/110a` pytest **2 FAIL**(#205 가 0건 CTA 링크에 `data-empty-cta` 속성을 끼워 넣어 `class="quick-chip quick-chip--lg" href=` 문자열 단정이 깨짐 — 동작 회귀 아님). 상세는 §7.
7. **결과 0건 TOP 20 초안**: 117-A(PR #207) §4.3 의 합성 표본 TOP 20(보석 건틀릿·명조 핫픽스·10m1ntrnr·포켓몬 챔피언스 쿠폰·글로벌 챌린지 …)을 20개 별칭 항목으로 매핑해 `data/drafts/118a-zero-result-aliases.json` 에 초안으로 남겼고(대상 허브 slug 는 `data/apps.json` 5개 허브 `lol·wuwa·pokemon·codes·calendar` 로 대조), 신규 가이드 3편의 아웃라인·팩트/출처 기준·미확인 분리를 §9 에 적었다. **실제 라이브 0건 원문은 미수집**이며 이 수치들은 실측이 아니라고 §8·§10 에 명시했다.

---

## 1. 기준 상태 · 검증 방법

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본, 2026-12-24 16:34 KST) — 작업 시작~종료 변동 없음 |
| 작업 브랜치 | `feat/118a-pr185-207-audit-and-zero-result-drafts` (기준 `4a7389f6`) |
| 이 작업의 산출물 | `docs/118a-pr185-207-integration-and-zero-result-drafts.md` · `data/drafts/118a-zero-result-aliases.json` · `tests/118a/test_118a_integration_and_aliases.py` — 기존 파일 수정 0 |
| 확인 시각 | 2026-12-25 18:5x~19:xx KST (`gh pr list/view/checks`·`git fetch`·`merge-tree`) |
| 병합 시뮬레이션 | `/workspace/work/118a-sim` (detached worktree, `origin/source` 부터 `git merge --no-ff`, 로컬 커밋만·push 없음) |
| 검증 환경 | Python 3.12 · pytest 9.2.0(`tests/118a`) · quickjs(`tests/run_js_tests.py`) |
| 원격에 남긴 것 | **없음** — 병합·배포·push 0건(이 PR 브랜치 push 만 별도, §11) |

- 열린 PR 23개 상세는 2026-12-25 18:52~19:0x KST `gh pr view <n> --json number,title,headRefName,baseRefName,headRefOid,mergeable,state,isDraft,additions,deletions,changedFiles,commits,files` 로 수집했고, ancestry 는 로컬 `git merge-base --is-ancestor`·`git rev-list` 로, 포함 관계는 blob/tree 대조(`git rev-parse <ref>:<path>`, `git diff <A> <B>`)로 확인했다.

---

## 2. 열린 PR #185~#207 현황 (23개 — 전부 Draft·open·MERGEABLE)

| # | 차수 (담당) | 브랜치 | HEAD(10) | base | 파일 | +/− | head CI (19:0x KST) | 비고 |
|---|---|---|---|---|---|---|---|---|
| #185 | 107-A (Pickle) | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f35` | `source` | 14 | +568/−174 | Build ✅ · screenshots ✅ | **#196 미포함 — 선행** |
| #186 | 107-B (Muse) | `feat/107b-mobile-ux` | `dee2e9e4ed` | `source` | 5 | +102/−0 | Build ✅ · screenshots ✅ | **#196 대체** |
| #187 | 108-A (Pickle) | `feat/108a-pr-check-and-coupon-refresh` | `bc110c30fb` | `source` | 1 | +112/−0 | Build ✅ · screenshots ✅ | **#196 미포함 — 선행** |
| #188 | 108-B (Muse) | `feat/108b-tool-guide-hub-links` | `4b10872bab` | `source` | 6 | +137/−7 | Build ✅ · screenshots ✅ | **#196 대체** |
| #189 | 109-B (Muse) | `feat/109b-regression-audit` | `da9a650239` | `source` | 9 | +286/−7 | Build ✅ · screenshots ✅ | **#196 대체** |
| #190 | 109-A (Pickle) | `feat/109a-final-pr-audit-measurement` | `22b0498991` | `source` | 2 | +506/−0 | Build ✅ · screenshots ✅ | **#196 대체** |
| #191 | 110-A (Pickle) | `feat/110a-search-aliases-and-core-game-data` | `97ac758ccd` | `source` | 7 | +615/−10 | Build ✅ · screenshots ✅ | **#196 대체** (i18n `search.empty_cta.*` 키 원천) |
| #192 | 110-B (Muse) | `feat/110b-first-screen-tool-share` | `6fe0e54901` | `source` | 4 | +133/−1 | Build ✅ · screenshots ✅ | **#196 대체** |
| #193 | 111-B (Muse) | `feat/111b-mobile-nav-favs` | `06ff83384e` | `source` | 3 | +23/−2 | Build ✅ · screenshots ✅ | **#196 대체** |
| #194 | 111-A (Pickle) | `feat/111a-sync-dates-and-coupon-audit-rules` | `29beb4fc0f` | `source` | 10 | +1352/−14 | Build ✅ · screenshots ✅ | **#196 대체** (명조 12-24 핫픽스 동기화 포함) |
| #195 | 112-A (Pickle) | `feat/112a-zero-result-search-and-pr189-194-audit` | `839d169f4d` | `source` | 2 | +1568/−0 | Build ✅ · screenshots ✅ | **#201 대체** (112a 문서·테스트 갱신본) |
| #196 | 112-B (Muse) | `feat/112b-browser-regression` | `760823eee4` | `source` | 31 | +2930/−34 | Build ✅ · screenshots ✅ | **누적 결합본** (#186·#188·#189~#194) |
| #197 | 113-A (Pickle) | `feat/113a-pr195-196-audit-and-migration-map` | `1d80358e77` | `source` | 2 | +1126/−0 | Build ✅ · screenshots ✅ | **#201 대체** (113a 문서·테스트 갱신본) |
| #198 | 113-B (Muse) | `feat/113b-ui-a11y-finish` | `3e0846d622` | `feat/112b-…` | 4 | +54/−2 | Build ✅ (screenshots 없음) | **#196 위 스택 (git ancestry)** |
| #199 | 114-A (Pickle) | `fix/114a-feed-badges-search-skeleton-and-audit` | `8c7070f1b4` | `source` | 4 | +744/−2 | Build ✅ · screenshots ✅ | **후보** |
| #200 | 114-A (Pickle) | `docs/114a-release-ops-checklist` | `77d79d4896` | `source` | 2 | +799/−0 | Build ✅ · screenshots ✅ | **후보** |
| #201 | 114-B (Muse) | `feat/114b-jump-chip-share-audit` | `89e809b1f6` | `source` | 9 | +2827/−3 | Build ✅ · screenshots ✅ (취소 중복 run → UNSTABLE) | **114-B 스택 맨 아래** |
| #202 | 115-A (Pickle) | `feat/115a-silver-palace-missions-schema` | `24f1f6386b` | `source` | 4 | +1272/−11 | Build ✅ · screenshots ✅ | **후보** |
| #203 | 115-B (Muse) | `feat/115b-silver-palace-ux` | `3aa150d20e` | `feat/114b-…` | 3 | +55/−10 | Build ✅ (취소 중복 run → UNSTABLE) | **#201 위 스택** |
| #204 | 116-A (Pickle) | `feat/116a-supabase-search-events-and-pii` | `a5ab4fb509` | `source` | 5 | +1507/−0 | Build ✅ · screenshots ✅ | **후보** |
| #205 | 116-B (Muse) | `feat/116b-search-optout-zero-cta` | `cbdda3fa9e` | `feat/115b-…` | 4 | +121/−12 | **Build ❌** (run 51741408078) | **#203 위 스택 — CI 실패 (§6)** |
| #206 | 117-B (Muse) | `feat/117b-home-favs-recent-chips` | `1ed3afb433` | `feat/116b-…` | 6 | +106/−8 | **Build ❌** (run 51741510591) | **#205 위 스택 — CI 실패 (§6)** |
| #207 | 117-A (Pickle) | `feat/117a-lol-pokemon-wuwa-sync-and-priorities` | `009b25b460` | `source` | 3 | +2265/−0 | Build ✅ · screenshots ✅ | **후보** (TOP 20 원천) |

- **CI 상태 해석**: #201·#203 은 `pull_request`/`push` run 이 성공(`51732430940`·`51736552954`)했고, 같은 브랜치에 나중에 겹친 push run(`51736495632`·`51741388422`)이 동시성 설정으로 `cancelled` 됐다. GitHub rollup 은 취소 run 을 실패처럼 보여 `mergeStateStatus=UNSTABLE` 이지만 실제 최신 빌드는 성공이다. #205·#206 은 Build and test 실제 FAILURE 이며 base 가 `source` 가 아니라 `screenshots` 워크플로가 트리거되지 않았다(base 조건 `branches: [source]`).
- 범위 밖: PR #129(SSOT 스키마)·#127 이하 `integration/026-home-tools` 계열은 118-A 범위가 아니므로 집계·시뮬레이션에서 제외했다.

---

## 3. 스택 구조 — 실측 git ancestry

### 3.1 ancestry (실측 결과)

```
source 4a7389f6 ── #196 ── #198           (#198 이 #196 을 부모로 가진다, ahead 2)
source 4a7389f6 ── #201 ── #203 ── #205 ── #206   (#206 이 #205→#203→#201 를 모두 포함, ahead 4)
그 밖의 #185·#187·#195·#197·#199·#200·#202·#204·#207 — 모두 source 위 단일 커밋(스택 없음)
```

| 관계 (실측 `git merge-base --is-ancestor`) | 내용 |
|---|---|
| `#196` ⊂ `#198` | #198 은 #196 위 2커밋(#196 head `760823ee` + 113-B `3e0846d6`) |
| `#201` ⊂ `#203` ⊂ `#205` ⊂ `#206` | 4단계 스택(각 ahead 1커밋 누적). **#206 하나만 병합해도 #201·#203·#205 커밋이 함께 들어온다** |
| 그 밖의 9개 | `source`(`4a7389f6`) 위 ahead 1커밋, 어느 PR과도 조상 관계 없음 |

### 3.2 내용 포함(대체) 근거 — blob·tree 대조

- **#196 ⊃ #186·#188·#189·#190·#191·#192·#193·#194** (114-A 문서 §3.2와 동일 결론을 이번에 blob 단위로 재확인):
  - #190(문서·테스트 2파일)은 #196 과 **바이트 동일**, #186(`tests/107b`·`tests/107b_mobile_jump.py`)·#188(`tests/108b`·`data/tool-pages.json` 일부)·#189(`tests/109b`)·#194(`docs/111a`·`scripts/coupon_audit.py`·`tests/111a` 등 9/10파일)는 #196 과 동일하거나 뒤 차수가 같은 파일을 더 고친 누적 상태(#196 이 결합본).
  - #196 에 **없는** 파일은 **#185(14파일) + #187(1파일: `docs/108a-pr-integration-and-coupon-audit.md`) = 15파일**뿐 — 그래서 #185·#187 는 #196 앞에 따로 병합해야 한다.
  - #195(112a 문서·테스트 2파일)·#197(113a 문서·테스트 2파일)은 #196 시점엔 아직 없었고, **#201 이 그 4파일을 갱신본으로 포함**한다.
- **#201 ⊃ #195·#197 (갱신본)**: blob 비교에서 4파일 모두 다르지만 내용 차이는 갱신뿐이다.
  - `docs/112a-…`·`tests/112a/…`: 114-A(#199)가 `/feed/` 배지 7.3·4.8 로 고친 실물에 맞춰 `current_version 7.2→7.3`·`4.7→4.8` 스냅샷 갱신(테스트 4곳 단정 동시 갱신).
  - `docs/113a-…`·`tests/113a/…`: `i18n_strings 731→739`, `localstorage_key_literals 78→79`(114-A 결합본 실측), `search_build_id` 리터럴 고정 대신 10-hex 형식 검증 + 문서 비교에서 제외. `tests/113a` 의 `<!-- 113A-MISSIONS -->` JSON·`*.sql`·`supabase` 단정은 **#202·#204 이전 값 그대로**라 §7 의 3건 FAIL 이 남는다.
  - 정리: #195·#197 을 먼저 병합한 뒤 #201 을 병합하면 `docs/112a`·`docs/113a`·`tests/112a`·`tests/113a`·`style.css` 5파일이 충돌한다(실측). **#195·#197 은 #201 로 대체(따로 병합하지 않음)**.
- **#201·#203·#205·#206 은 #196 을 git ancestry 로 포함하지 않는다**: #201 트리에는 #196 의 나머지 파일들(tests/107b·108b·109a·109b·110a·110b·111a·111b·112b·113b·114a 등)이 없다. #201 은 `style.css` 한 파일만 114-A 결합본(=`#196` 포함) 위에서 편집한 스냅샷이라 **#196 위에 병합할 때 그 파일에서만 줄 충돌**이 난다(§5).

### 3.3 대체·제외 목록 (확정)

| 구분 | PR | 이유 |
|---|---|---|
| **#196 으로 대체 — 병합 안 함** | #186 · #188 · #189 · #190 · #191 · #192 · #193 · #194 | #196 이 내용을 모두 포함(누적 결합본). 뒤에 따로 병합하면 중복·충돌 위험 |
| **#201 로 대체 — 병합 안 함** | #195 · #197 | #201 이 문서·테스트 4파일의 갱신본을 포함(#195/#197 원본은 114-A 갱신 전) |
| **병합 후보 13개** | #185 · #187 · #196 · #198 · #199 · #200 · #201 · #202 · #203 · #204 · #205 · #206 · #207 | 아래 §5 순서 |
| **CI 실패로 수정 대기 (118-B)** | #205 · #206 | §6 — 병합 순서상 #196 뒤에 오므로 #196 병합 후에는 빌드 성공(시뮬레이션 확인) |
| **범위 밖** | #129 이하 `integration/026-home-tools` 계열 | 118-A 범위 아님 |

---

## 4. 파일 교집합 · 충돌 매트릭스 (병합 후보 13개)

후보 13개 PR 의 변경 파일 목록을 2쌍씩 교차한 결과(겹치는 조합만):

| 조합 | 겹치는 파일 | 병합 결과(실측) |
|---|---|---|
| #196 × #198 | `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` | 충돌 0 (#198 이 #196 위 후속) |
| #196 × #199 | `site/extra/feed/index.html` | 충돌 0 (#194=1152행 TFT 19.2 / #199=1147·1149행 원신·스타레일) |
| #196 × #201 | `site/static/css/style.css` | **충돌 1파일** — 2헝크(`.guide-toc ol`, `.nh-jump`). #201 버전(= #196 변경 + 114-B 편집) 채택으로 해소 |
| #196 × #205 | `scripts/build.py` · `site/static/js/search.js` | 충돌 0 (양쪽이 같은 110-A 블록을 같은 내용으로 추가) |
| #196 × #206 | `scripts/build.py` · `site/static/css/nexa-home-dark.css` · `site/static/css/tool-pages.css` | `tool-pages.css` **충돌 1줄** (`.tc-recent` font-size .92em→.95em 줄). #206 버전 채택으로 해소 |
| #198 × #206 | `site/static/css/tool-pages.css` | 위와 같은 1줄 충돌(동일 해소) |
| #201 × #206 | `site/static/js/hub.js` | 충돌 0 (#206 이 #201 위 후속) |
| #205 × #206 | `scripts/build.py` | 충돌 0 (#206 이 #205 위 후속) |
| 그 밖의 조합 | 없음(0) | — |
| 후보 13개 × 이번 작업(신규 3파일) | 없음(0) — `data/drafts/**`·`tests/118a/**`·`docs/118a-*.md` 는 기존 어느 경로와도 겹치지 않음 | — |

- 23개 PR 모두 GitHub 기준 `source` 와 `MERGEABLE` 이지만, 그 판정은 **각 PR 단독**의 mergeability 이고 스택 결합 상태를 말해 주지 않는다. 위 충돌 2건은 결합 시퀀스에서만 드러난다.

---

## 5. 안전한 `source` 병합 후보 시퀀스 — 실측 시뮬레이션

### 5.1 권장 순서

```
① #185 → ② #187 → ③ #196 → ④ #198 → ⑤ #199 → ⑥ #200 → ⑦ #202 → ⑧ #204 → ⑨ #207
→ ⑩ #201* → ⑪ #203 → ⑫ #205 → ⑬ #206*      (* = 1파일 CSS 줄 충돌, theirs 채택으로 해소)
```

| 순서 | PR | 이유 |
|---|---|---|
| ① | #185 (107-A) | #196 에 **없는** 선행분(원신 `TSARITSASCALLTOARMS` official 정정 + 레거시 테스트 정리 14파일) |
| ② | #187 (108-A) | #196 에 **없는** 문서 1파일(`docs/108a-…`) |
| ③ | #196 (112-B) | #186·#188·#189~#194 누적 결합본 + `docs/112b`·`tests/112b`. #198 의 부모이자 **#205/#206 빌드에 필요한 i18n 키(`search.empty_cta.*`·`search.empty_pii`)의 원천** |
| ④ | #198 (113-B) | base 가 #196 — 반드시 #196 뒤 |
| ⑤ | #199 (114-A 후속) | `/feed/` 배지 7.3·4.8 + `chrome.js` 스켈레톤 수정 + `tests/114a` |
| ⑥ | #200 (114-A 운영 체크리스트) | 신규 문서·테스트 2파일, 교집합 0 |
| ⑦ | #202 (115-A) | 실버 팰리스 `missions.json` 별칭 141개 + `scripts/validate_missions_sheet.py` + `tests/115a`, 교집합 0 |
| ⑧ | #204 (116-A) | `supabase/` 제안 SQL 2개 + `scripts/search_pii_guard.py` + `tests/116a`, 교집합 0 |
| ⑨ | #207 (117-A) | `docs/117a` + `scripts/unverified_code_audit.py` + `tests/117a`, 교집합 0 |
| ⑩ | #201 (114-B) | **114-B 스택 맨 아래**. `style.css` 2헝크 충돌 → #201 버전 채택. #195·#197 대체 |
| ⑪ | #203 (115-B) | #201 위 후속 — 충돌 0 |
| ⑫ | #205 (116-B) | #203 위 후속 — 충돌 0 |
| ⑬ | #206 (117-B) | #205 위 후속 — `tool-pages.css` 1줄 충돌 → #206 버전 채택 |

### 5.2 단계별 실제 병합 결과 (`/workspace/work/118a-sim`, detached · `--no-ff` · 로컬 커밋만)

| 단계 | 병합 대상 | 결과 | 결과 tree |
|---|---|---|---|
| 1 | #185 | ✅ rc 0 | `fe4048490f8e` |
| 2 | #187 | ✅ rc 0 | `988086e5d756` |
| 3 | #196 | ✅ rc 0 | `752d453ed5c3` |
| 4 | #198 | ✅ rc 0 | `7d805e77ceef` |
| 5 | #199 | ✅ rc 0 | `56c709dffbb6` |
| 6 | #200 | ✅ rc 0 | `1ea127cca984` |
| 7 | #202 | ✅ rc 0 | `4921a5a6b322` |
| 8 | #204 | ✅ rc 0 | `c8bf2e68ebb6` |
| 9 | #207 | ✅ rc 0 | `6e76634f8d6c` |
| 10 | #201 | ⚠ **CONFLICT 1파일** `site/static/css/style.css` → `git checkout --theirs`(= #201 버전) 후 commit rc 0 | `6df1e276d4ba` |
| 11 | #203 | ✅ rc 0 | `c40383fe2678` |
| 12 | #205 | ✅ rc 0 | `af97e910eeb4` |
| 13 | #206 | ⚠ **CONFLICT 1파일** `site/static/css/tool-pages.css` → `git checkout --theirs`(= #206 버전) 후 commit rc 0 | **`570c5389c623`** (로컬 sim head `c8a9fabf2a33`) |

- **최종 병합 트리 `570c5389c623c3e24dd9096be37f7436ab4227dd` 검증**

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | ✅ `[js] 모든 스크립트 동작 확인` |
| `scripts/build.py` `SEARCH_EMPTY_CTAS`·`search_empty_ctas`·`data-component="SearchBox"` 블록 중복 여부 | ✅ 각 1회(중복 0) |
| 워크트리 정리 | 시뮬레이션 워크트리는 로컬 전용 — 원격 push 0건 |

- **대안 순서 실측(채택 안 함)**: `#185 → #187 → #201 → #203 → #205 → #206 → #196 …` 로 114-B 스택을 먼저 두면 #196 병합에서 `scripts/build.py`·`site/static/css/style.css`·`site/static/css/tool-pages.css` **3파일 충돌**. → 결합본 먼저가 맞다.
- **#195·#197 을 끼워 넣는 변형(채택 안 함)**: #195·#197 병합 후 #201 병합 시 5파일 충돌(`docs/112a`·`docs/113a`·`tests/112a`·`tests/113a`·`style.css`). → #195·#197 은 #201 로 대체.
- **#205·#206 의 CI 실패가 병합 후 해소되는지**: §6 의 원인 키 4개가 #196 의 `data/i18n.json` 에 있고, 최종 병합 트리에서 빌드·체크·JS 테스트가 모두 통과했다. 즉 **#196 이 먼저 들어가면 #201→#206 스택은 빌드 가능**하다(단 #205·#206 단독 PR checks 는 그들 브랜치 기준이라 빨간불로 남는다 — 뮤즈 118-B 가 브랜치를 고치거나 #196 병합 뒤 재실행해야 초록불이 된다).

---

## 6. PR #205 · #206 CI 실패 요약 (읽기만 — 수정하지 않음, 118-B 뮤즈 몫)

### 6.1 실패한 run (2026-12-25 06:41~06:42 UTC = 15:41~15:42 KST)

| PR | 브랜치 / head | run | 이벤트 | 결과 |
|---|---|---|---|---|
| #205 | `feat/116b-search-optout-zero-cta` / `cbdda3fa9e` | **51741408078** | push | Build and test **failure** (19s) |
| #206 | `feat/117b-home-favs-recent-chips` / `1ed3afb433` | **51741510591** | push | Build and test **failure** (19s) |

- 두 브랜치에 나중에 겹친 run(`51741388422`·`51741483725`)은 동시성 취소(`cancelled`)이며 실패가 아니다. #205·#206 은 base 가 `source` 가 않이라 `screenshots` 워크플로가 아예 돌지 않았다.
- 실패 단계: 둘 다 `Build site (dist/)` (steps: Checkout·Python 설정·pip 설치까지 success, Build site failure, 이후 Check build·Run JS tests 등 skipped).

### 6.2 실패 로그 (발췌, `gh run view <id> --log-failed`)

```
#205 (run 51741408078, job 159953181574):
  ##[group]Run python3 scripts/build.py --clean
  [build] 오류: i18n 키가 없습니다: search.empty_cta.codes
  ##[error]Process completed with exit code 1.

#206 (run 51741510591, job 159953263329):
  ##[group]Run python3 scripts/build.py --clean
  [build] 오류: i18n 키가 없습니다: search.empty_cta.codes
  ##[error]Process completed with exit code 1.
```

### 6.3 원인 분석 (실측)

- #205 커밋(`cbdda3fa`)의 diff 를 base(#203)와 비교하면 `scripts/build.py` 에 110-A 코드가 들어온다 — `SEARCH_EMPTY_CTAS = (("search.empty_cta.codes","codes"),("search.empty_cta.silver","silver-palace"),("search.empty_cta.lol","lol"))`, `search_empty_ctas()`, `data-empty-ctas=…`, `search.empty_pii` 문구 조회.
- 그런데 4개 i18n 키의 존재 여부(실측):

| 브랜치 | `search.empty_cta.codes` | `.silver` | `.lol` | `search.empty_pii` |
|---|---|---|---|---|
| `source` | ❌ | ❌ | ❌ | ❌ |
| `feat/114b-…`(#201) | ❌ | ❌ | ❌ | ❌ |
| `feat/115b-…`(#203) | ❌ | ❌ | ❌ | ❌ |
| `feat/116b-…`(#205) | ❌ | ❌ | ❌ | ❌ |
| `feat/117b-…`(#206) | ❌ | ❌ | ❌ | ❌ |
| `feat/112b-…`(**#196**) | ✅ | ✅ | ✅ | ✅ |

- 즉 **키는 PR #191(110-A)이 `data/i18n.json` 에 넣었고 #196 결합본에만 있다**. #205 브랜치는 #196 없이 `source` 위 스택(#201→#203→#205)이라 키가 없다. 117-A(PR #207)가 이미 이 조합을 "교집합 0"으로만 보았고(파일 기준), 파일 내용 의존 관계(키 누락)는 잡지 못했다.
- **로컬 재현**: `feat/116b-…` head 를 detached 워크트리에 체크아웃해 `python3 scripts/build.py --clean` → 동일하게 `[build] 오류: i18n 키가 없습니다: search.empty_cta.codes` 로 종료.
- #196 의 i18n 키 값(참고): `codes`=리딤 코드 센터/Redeem Code Center/兌換碼中心, `silver`=실버 팰리스 DB/Silver Palace DB/白銀之城資料庫, `lol`=LoL 증바람 3택 비교기/LoL Mayhem augment picker/大亂鬥強化三選一.

### 6.4 해결 방향 (권고만 — 이 작업에서 수정 0)

1. **(권장) #196 을 먼저 병합하고 #205/#206 체크를 재실행** — 시뮬레이션 최종 트리에서 빌드 성공 확인(§5). 또는 #205·#206 브랜치를 `source`(또는 #196) 위로 rebase.
2. (대안) #205 브랜치의 `data/i18n.json` 에 4개 키를 직접 추가 — 단 #196 에 있는 같은 키와 값이 같아야 하며 병합 시 충돌·중복 위험이 있어 권하지 않는다.
3. 두 PR 다 Draft 이고 base 가 스택 브랜치이므로, 뮤즈 118-B 가 수정한 뒤 #205→#206 순서로 재확인 필요.

---

## 7. 시맨틱 스냅샷 충돌 · 주의 항목 (최종 병합 트리 실측 — git 충돌 아님)

> 최종 병합 트리(`570c5389c623`, 로컬 sim)에서 빌드 후 각 테스트를 실행한 실측값이다. CI(`Build and test`)는 `build.py`·`check_build.py`·`run_js_tests.py` 만 돌리므로 아래는 CI 와 별개이며, 병합 뒤 후속 PR 에서 갱신해야 한다. **원 PR 브랜치는 수정하지 않았다.**

| 테스트 | 실측 결과 | FAIL 이름 · 원인 | 갱신 방향 |
|---|---|---|---|
| `tests/109a/test_109a_readiness.py` | **131 passed · 1 failed** | `dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)` — 114-A 문서 §3.5① 과 동일(110-A 별칭이 이미 생겼는데 "아직 없음"으로 고정) | 114-A 문서에 첨부된 diff 그대로(241~242행을 "110-A 로 반영됨"으로 반전) |
| `tests/112a/test_112a_search_and_integration.py` | **180 passed · 0 failed** | — (#201 이 7.3/4.8 로 스냅샷을 갱신해 해소) | 없음 |
| `tests/113a/test_113a_migration_map.py` | **138 passed · 3 failed** | ① `missions: 문서 <!-- 113A-MISSIONS --> JSON == 실측 완전 일치 diff=alias_len` — #202(115-A)가 초반 11개 행에 별칭 141개 추가(358→499) ② `repo: *.sql 파일 0개` — #204(116-A)가 `supabase/schema.sql`·`analytics.sql` 추가 ③ `repo: supabase/postgres 참조 0건(미정의 — repo 내 부재) refs=1` — #204 문서가 `supabase/postgres` 를 언급 | 113-A 문서·테스트의 `113A-MISSIONS` 스냅샷(alias_len 358→499)과 `*.sql`/`supabase` 부재 단정을 #202·#204 반영 실측으로 갱신 |
| `tests/110a/test_110a_search_aliases.py` (pytest) | **8 passed · 2 failed** | `test_zero_result_fixed_cta_and_pii`·`test_zero_result_fallback_without_ctas` — 단정 `html.count('class="quick-chip quick-chip--lg" href=') == 3` 이 0 이 됨. #205(116-B)가 0건 CTA 링크에 `data-empty-cta="N"` 속성을 끼워 넣어 실제 마크업이 `class="quick-chip quick-chip--lg" data-empty-cta="0" href="…"` 로 바뀐 것(동작 회귀 아님, 문자열 단정 노후) | 단정을 속성 순서 무관(정규식 또는 `data-empty-cta=` 개수 3)으로 바꾸거나 `class="quick-chip quick-chip--lg" data-empty-cta=` 로 갱신 |
| `tests/114a/…` · `tests/114a_ops/…` · `tests/114b` · `tests/115a` · `tests/115b` · `tests/116a` · `tests/116b` · `tests/117a` · `tests/117b` · `tests/111a` | ✅ 전부 통과 (67 · 14 · all · 106 · all · 40 · all · 13 · all · 9) | — | — |

- **요약**: 병합 후 수동 회귀 FAIL 은 **총 6건**(109a 1 · 113a 3 · 110a 2). 전부 "스냅샷/문자열 단정 노후" 이며 기능 회귀는 발견되지 않았다(빌드·`check_build`·`run_js_tests` 통과, §5).

---

## 8. 결과 0건 검색어 TOP 20 — 신규 별칭 매핑 초안

### 8.1 데이터 원천과 한계 — **실제 라이브 0건 원문 미수집**

- **미수집(실측 아님)**: 실제 라이브 GA4/Supabase 결과 0건 원문은 아직 수집하지 못했다. GA4 `search`/`search_no_result` 이벤트는 `has_q`·`q_len` 만 보내고 **검색어 원문을 전송하지 않으며**(112-A 문서), Supabase(116-A)는 제안 DDL 뿐 적재 행 0건이다.
- 이 문서의 TOP 20 과 n 수치는 **117-A(PR #207) §4.3·§4.5 의 합성 표본**(58건 · 24검색어, 14일 KST `2026-12-11~12-25`, 정렬 `empty↓→n↓→last↓→key↑`)을 그대로 계승한 **가설·우선순위**다. 실측 수치로 인용하지 마세요.
- 117-A 가 `source` 재빌드 색인(399항목)으로 실제 확인한 "현재 색인 0건" 결과만 실측이다(20행 모두 `index_hits: 0`).

### 8.2 TOP 20 → 별칭 매핑 초안 (기계 판독: `data/drafts/118a-zero-result-aliases.json`)

| 순위 | 0건 검색어(표본 n) | 대상 허브 | 대상 URL(앵커) | 제안 별칭(ko / en / zh-Hant) | 유형 · 상태 |
|---|---|---|---|---|---|
| 1 | 보석 건틀릿 (5) | `lol` | `/lol/#tab-augments` | 보석 건틀릿 / Jeweled Gauntlet / 寶石護手 | `index_expansion` · proposed |
| 2 | 명조 핫픽스 (4) | `wuwa` | `/wuwa/` | 핫픽스 / hotfix / 熱修復 (+업데이트·패치노트) | `alias` · proposed |
| 3 | 10m1ntrnr (4) | `codes` | `/codes/` | 10M1NTRNR / 10M1NTRNR / 10M1NTRNR | `index_expansion` · proposed · **미검증 표기 유지** |
| 4 | 포켓몬 챔피언스 쿠폰 (4) | `pokemon` | `/pokemon/` | 쿠폰 / coupon / 兌換碼 (+포켓몬 챔피언스 쿠폰·코드) | `alias` · proposed |
| 5 | 글로벌 챌린지 (3) | `pokemon` | `/ko/guides/pokemon-champions-global-challenge-guide/` | 글로벌 챌린지 / Global Challenge / 全球挑戰賽 | `new_guide`(초안 A) · proposed |
| 6 | 명조 안나 (3) | `wuwa` | `/wuwa/#tab-roster` | 안나 / Anna / 安娜 | `new_data`(도감 등재) · proposed |
| 7 | 증바람 탱커 (3) | `lol` | `/lol/#tab-mayhem` | 탱커 / tank / 坦克 (+증바람 탱커) | `alias` · proposed |
| 8 | 명조 등급표 (3) | `wuwa` | `/wuwa/#tab-roster` | 등급표 / tier list / 梯度表 (+성능표·캐릭터 순위) | `alias` · proposed |
| 9 | 포켓몬 챔피언스 이상한 소포 (3) | `pokemon` | `/pokemon/` | 이상한 소포 / Mystery Gift / 神秘禮物 | `alias` · proposed |
| 10 | 양손잡이 (2) | `lol` | `/lol/#tab-augments` | 양손잡이 / Dual Wield / 雙持 | `index_expansion` · proposed |
| 11 | 증바람 신규 증강 (2) | `lol` | `/ko/guides/lol-aram-mayhem-patch-27-1-guide/` | 증바람 신규 증강 / ARAM Mayhem new augments / 大亂鬥新強化 | `reserved_guide` · **reserved** |
| 12 | 되풀이 (2) | `lol` | `/lol/#tab-augments` | 되풀이 / Recursion / 循環 | `index_expansion` · proposed |
| 13 | 증바람 27.1 (2) | `calendar` | `/calendar/#tab-list` | 증바람 27.1 / ARAM Mayhem patch 27.1 / 大亂鬥 27.1 版本 (+27.1) | `alias` · proposed |
| 14 | 증바람 메이지 (2) | `lol` | `/lol/#tab-mayhem` | 메이지 / mage / 法師 (+증바람 메이지) | `alias` · proposed |
| 15 | 롤 증바람 공략 (2) | `lol` | `/ko/guides/lol-aram-mayhem-augment-guide/` | 롤 증바람 공략 / LoL ARAM Mayhem guide / 英雄聯盟大亂鬥攻略 | `alias`(가이드 tags '공략') · proposed |
| 16 | 명조 루시엘 (2) | `wuwa` | `/wuwa/#tab-roster` | 루시엘 / Lucille / 露希爾 | `new_data`(도감 등재) · proposed |
| 17 | 명조 에코 (2) | `wuwa` | `/ko/guides/wuwa-echo-build-guide/` | 명조 에코 / Wuthering Waves Echo / 鳴潮聲骸 | `blocked_guide` · **blocked** |
| 18 | 포켓몬 챔피언스 티어표 (2) | `pokemon` | `/pokemon/#tab-rank` | 티어표 / tier list / 梯度表 (+등급표) | `alias` · proposed |
| 19 | 레귤레이션 M-D (2) | `pokemon` | `/pokemon/` | 레귤레이션 M-D / Regulation M-D / 規則 M-D | `alias` · proposed (+가이드 초안 C) |
| 20 | 명조 지도 (2) | `wuwa` | `/ko/guides/wuwa-new-federation-map-guide/` | 명조 지도 / Wuthering Waves map / 鳴潮地圖 (+신 연방 지도·버팔로 산맥) | `new_guide`(초안 B) · proposed |

- 게임별 분포: **LoL 증바람 8 · 포켓몬 챔피언스 6 · 명조 6**(117-A 표본과 동일).
- **3언어 라벨의 성격**: `alias` 객체는 `ko`/`en`/`zh-Hant` 세 키가 모두 비어 있지 않은 문자열이어야 한다(테스트 강제). 각 항목의 `alias_basis` 에 **repo(기존 허브·데이터 표기) / official(117-A 가 공식 출처로 확인) / proposed(의역 제안 — 공식 영·중문명 미확인)** 를 표시했다. 공식 표기가 확인되지 않은 것(증강 영·중문명, 안나·루시엘 영문명, 熱修復 같은 의역)은 `proposed` 로만 두었고, 실제로 색인에 반영할 때는 우선 `ko` 별칭을 넣고 `en`/`zh-Hant` 는 공식 표기 확인 후 넣는 것을 전제로 한다.

### 8.3 적용 경로(병합 후 별도 PR)

| 제안 유형 | 실제 반영 위치(참고 — 이 PR 에서 수정 0) |
|---|---|
| 허브 별칭 | `data/apps.json` → `apps.<hub>.aliases` (허브 검색 항목 `keys` 에 붙음, build.py `app_search_entries`) |
| 허브 탭(도구) 별칭 | `data/apps.json` → `apps.<hub>.tools[href="#…"].aliases` |
| 도구 페이지 별칭 | `data/tool-pages.json` → `tools[].aliases` |
| 가이드 키워드 | `data/guides/<slug>.json` → `tags`/`title` (색인 키 = 제목·tags·게임명 + '가이드/guide/指南') — `search_blob` 확인 |
| 증강 83종·리딤 코드 색인 확장 | `site/extra/lol/index.html` 증강 데이터 / `/codes/` 리딤 코드를 검색 색인 항목으로 만드는 빌드 확장(별도 작업) |
| 공명자 도감 4.0 신규 2명 | `wuwa` 허브 공명자 데이터(도감 61명 → 4.0 기준) 등재 — 공식 4.0 안내 확인 후 |
| 검색 매칭 참고 | `site/static/js/search.js`: 질의를 소문자·NFKC 정규화 후 공백 단위 토큰 AND 매칭, 키는 공백 제거 substring(`squish`) 비교 → '명조 핫픽스'(명조=허브 제목, 핫픽스=별칭)처럼 게임명+키워드 조합이 통한다 |

- `apply_policy.apply_after_merge` = `["#196","#201","#203","#205","#206"]` — 이 PR 들이 `data/apps.json`·`data/tool-pages.json`·`search.js`·`build.py` 를 수정 중이므로 **병합 전에는 손대지 않는다**(초안 JSON 만 남김).
- 초안 파일 경로 안전성: `data/drafts/118a-zero-result-aliases.json` 은 build.py·check_build.py 어디도 **읽지 않는다**(실측: build.py 는 `data/*.json` 을 `build_id` 해시 입력으로만 씁니다 — `scripts/build.py` 1271행 `assets = … + list(DATA.rglob("*.json")) + [config.json]`). 그 때문에 이 파일을 추가하면 `build_id` 해시 값이 바뀌지만, 소스 기준으로 `build_id` 리터럴을 고정 검증하는 테스트는 없다(113-A 계열은 #201 에서 10-hex 형식 검증으로 변경됨). `tests/096a-consistency` 의 `data/**/*.json` 스캔은 특정 오타 코드(`STARRAILZZERO`)만 검사하며 이 초안은 해당 없음. `build.py --clean`·`check_build.py` 통과 확인(§11).

---

## 9. 신규 가이드 초안 3편 (핵심 아웃라인 · 팩트/출처 기준 · 미확인 분리)

> 모두 **초안(outline-draft)** 이며 `data/guides/*.json` 으로 옮기지 않았다(기존 파일 수정 0). 팩트는 PR #207(117-A, 2026-12-25 17:00 KST 확인) 문서와 공식 출처 링크만 사용했다. 슬러그가 기존 28편 가이드와 겹치지 않음을 확인했다.

### <a id="guide-a"></a>Guide A — 포켓몬 챔피언스 2027 글로벌 챌린지 가이드 (대응: 5위 글로벌 챌린지, 19위 레귤레이션 M-D)

- **slug**: `pokemon-champions-global-challenge-guide` · **game/hub**: `pokemon` · **제목(후보)**: ko `포켓몬 챔피언스 2027 글로벌 챌린지 가이드` / en `Pokémon Champions 2027 Global Challenge guide` / zh-Hant `寶可夢冠軍 2027 全球挑戰賽指南`
- **확인된 팩트(1차 출처)**:
  - 공식 소식 887 "Take On the 2027 Global Challenge III" — 기간 **2026-12-25 11:00 ~ 2026-12-28 10:59 KST**, **더블 배틀 · 레귤레이션 M-D**, **3전 이상 참가 시 Sneasler 지급** (117-A §2.3, 2026-12-25 17:00 KST 열람). 출처: <https://champions-news.pokemon-home.com/en/page/887.html>
  - 캘린더 일정 `k-gc` 가 같은 기간(12-25 11:00~12-28 10:59 KST, checked 2026-12-21 16:00)과 일치
  - 같은 시기 공식 소식 번호: 888(Beginner Pack) · 886(MCS December) · 885(배틀패스 M-9) · 884(랭크배틀 시즌 M-9) · 883(레귤레이션 M-D 로스터) — 117-A §2.3 공식 목록
- **섹션 아웃라인**: ① quick-answers(기간·규제·보상 3줄 요약) ② 글로벌 챌린지란 무엇인가(공식 소식 887 기준) ③ 일정·마감 KST 표 ④ 레귤레이션 M-D 핵심(공식 878 재확인 후 상세) ⑤ 참가·보상(3전 이상 → Sneasler) ⑥ 준비 체크리스트(캘린더 `k-gc`·`k-code` 연결) ⑦ FAQ ⑧ sources(공식 887·878 링크 + 확인일)
- **팩트/출처 기준**: 모든 수치·문구에 출처 URL 과 확인 날짜 표기. 공식(887·878)과 커뮤니티·추적기 정보를 라벨로 분리하고, 커뮤니티 정보는 표에 넣더라도 "커뮤니티" 열을 남긴다. 확인되지 않은 값은 빈칸 또는 "미확인"(추정 금지). 발행 시점에 일정 변동 여부를 공식 페이지에서 재확인.
- **미확인 — 작성 보류(본문에 단정 금지)**: 참가 자격 세부(지역·계정 조건), 매칭·라운드 방식, 라운드별·순위별 보상표, 규제 M-D 의 전체 허용 목록(공식 878 원문 재확인 전에는 표로 단정하지 않음), 한국 계정 참가 가능 여부.
- **발행 조건**: 공식 878 원문에서 레귤레이션 M-D 내용 확인 + 발행 당일 887 일정 재확인.

### <a id="guide-b"></a>Guide B — 명조 4.0 신 연방·버팔로 산맥 지역 가이드 (대응: 20위 명조 지도)

- **slug**: `wuwa-new-federation-map-guide` · **game/hub**: `wuwa` · **제목(후보)**: ko `명조 4.0 신 연방·버팔로 산맥 지역 가이드` / en `Wuthering Waves 4.0 new region map guide` / zh-Hant `鳴潮 4.0 新地區地圖指南` *(영·중문 고유지명 표기 미확인 → 일반 표현, 본문의 지역명은 공식 KR 표기 그대로)*
- **확인된 팩트(1차 출처)**:
  - 4.0 「저물어 가는 고향, 아물지 않은 상처」: **2026-12-22 05:00~12:00 KST 점검 후 12:00 개막** (117-A §2.1·§2.4)
  - 공식 KR 뉴스 2026-12-21 「4.0 버전 업데이트 내용 안내」(`detail/6066`), EN 패치 노트 `detail/6037` — <https://wutheringwaves.kurogames.com/kr/main/news>
  - 인게임 공지(2026-12-24 17:00 UTC+8 = **18:00 KST**) 핫픽스: 메카슈트 스턴트 동력 용량 소모 속도 오류 수정 + **별의 소리 ×80 보상**(연각 Lv.2 이상·우편 해금, 4.1 업데이트 점검 전까지) 등 — 공식 웹 뉴스가 아니라 인게임 공지이며 **일본 위키 `wikiwiki.jp/w-w/更新情報` 경유로 확인**된 값(117-A §2.4). 이 핫픽스는 PR #194(#196 대체분)가 `site/extra/wuwa/index.html` 에 1줄로 동기화한다
  - 117-A §4.3: "신 연방·버팔로 산맥 지역 정보가 허브에만 있고 지도 페이지가 없다" → 이 가이드가 그 빈자리
- **섹션 아웃라인**: ① quick-answers(4.0 지역·개막 시각·핫픽스 보상) ② 4.0 업데이트 개요(공식 12-21 뉴스) ③ 신 연방 지역 정리 ④ 버팔로 산맥 지역 정리 ⑤ 지역별 수집·보상 ⑥ 기존 파밍 루틴(`/wuwa/#tab-routine`·일일/주간 가이드)과 연결 ⑦ FAQ(지도·지역명 검색어 포함) ⑧ sources(공식 KR 뉴스·EN 패치 노트·확인일)
- **팩트/출처 기준**: 지역 설명·보상은 공식 4.0 업데이트 내용(`detail/6066`/`detail/6037`)에서만 인용. 인게임 공지 인용은 "인게임 공지 · 2차 확인(일본 위키)" 라벨로 분리. 지도 이미지는 자체 제작(동선·구획 도식)만 사용하고 게임 캡처·외부 지도 이미지는 저작권 확인 전 사용하지 않는다. 미확인은 빈칸.
- **미확인 — 작성 보류**: 지역별 보상표·에코 목록·좌표·필드 보스 수치, 지역별 추천 파티, 지도 그림 원본. 발행 전에 공식 4.0 안내에서 직접 확인.
- **발행 조건**: 공식 4.0 업데이트 내용에서 지역별 항목을 재확인 + 12-24 핫픽스 반영 여부 재확인.

### <a id="guide-c"></a>Guide C — 포켓몬 챔피언스 레귤레이션 M-D 가이드 (대응: 19위 레귤레이션 M-D)

- **slug**: `pokemon-champions-regulation-m-d-guide` · **game/hub**: `pokemon` · **제목(후보)**: ko `포켓몬 챔피언스 레귤레이션 M-D 가이드` / en `Pokémon Champions Regulation M-D guide` / zh-Hant `寶可夢冠軍 規則 M-D 指南`
- **확인된 팩트(1차 출처)**:
  - 공식 소식 887 이 Global Challenge III 를 "더블 · 레귤레이션 M-D" 로 명시 (117-A §4.3 표)
  - 공식 소식 883(레귤레이션 M-D 로스터)·878 이 117-A §4.4 에서 공식 878 기반 규제 요약 자료로 지목됨 — **원문 세부는 이 작업에서 열람하지 않았으므로 발행 전 재확인 필요**
- **섹션 아웃라인**: ① quick-answers(레귤레이션 M-D 한 줄 정의·기간) ② 규제란 무엇인가(기존 대비) ③ 허용 규칙·제한(공식 878 원문 기준) ④ 팀 구성 참고(공식·확인 자료만) ⑤ Global Challenge III 와의 관계(초안 A 연결) ⑥ FAQ ⑦ sources(공식 878·887)
- **팩트/출처 기준**: 허용 포켓몬 목록·금지 요소·기간은 공식 878/883 원문에서만. 데이터 시트를 옮길 때는 출처·확인일을 표 머리에 표기. 추정·커뮤니티 티어는 "커뮤니티" 라벨과 별도 표로 분리.
- **미확인 — 작성 보류**: 레귤레이션 M-D 허용 포켓몬 목록, 금지 포켓몬·기술, 적용 기간, 883 로스터 세부 — 전부 공식 원문 확인 후.
- **발행 조건**: 공식 878·883 원문 확보(117-A 는 878 을 지목만 했고 원문 내용을 인용하지 않음).

### 9.4 예약 · 보류 (가이드로 아직 쓰지 않음)

| 검색어(순위) | 상태 | 사유 · 조건 |
|---|---|---|
| 증바람 신규 증강 (11) · 증바람 27.1 (13) | **reserved** | 27.1 패치 = 2027-01-06(PT, 수) → KST 01-07(목) 예정, 27.1 에 ARAM: Mayhem 업데이트 예고만 있고 **패치 노트 미공개**(117-A §2.2). 공개 후 증강 변경을 `lol-aram-mayhem-augment-guide`·`augScores` 에 반영하고 요약 글 작성. 캘린더 `l-next` 노트에 예고 한 줄 추가는 병합 후 별도 제안 |
| 명조 에코 (17) | **blocked** | 공식 수치 확인 전에는 근거 없는 추정 금지 — 공식 4.0 자료에서 에코 세팅 수치가 확인되면 작성 |

---

## 10. 미수집 · 미검증 한계 (정직한 경계)

1. **실제 라이브 결과 0건 검색어 원문은 미수집**이다. GA4 는 검색어 원문을 보내지 않고(설계상 `has_q`·`q_len` 만), Supabase `search_events` 는 제안 스키마만 있고 행이 없다. TOP 20 의 n·구성은 117-A 의 **합성 표본**이며 실측 우선순위가 아니다.
2. **3언어 별칭의 en/zh-Hant 상당수는 `proposed`**(의역 제안)다. 공식 영·중문 표기가 확인된 것만 `official` 로 표시했다(Global Challenge, Mystery Gift, Regulation M-D 등). 실제 색인 반영 시에는 `ko` 별칭부터 넣고 en/zh-Hant 는 공식 표기 확인 후 넣는다.
3. **`10M1NTRNR` 은 끝까지 미검증(제보만)** — 공식 원문 미확인(117-A §2.3). 별칭·색인을 추가해도 공식 승격 금지, 만료 12-31 표기 유지.
4. **시뮬레이션의 한계**: detached 워크트리 로컬 병합 결과이며 실제 GitHub 병합·재빌드는 하지 않았다. 2건의 CSS 줄 충돌은 "theirs(=스택 PR 버전) 채택"으로 해소했고, 이 해소가 시맨틱하게 옳다는 근거는 #201/#206 의 해당 파일이 각각 114-A 결합본 위에서 편집된 버전이라는 점(§3.2)이다. 병합 담당자가 실제 병합 시 같은 선택을 해야 한다.
5. **실브라우저 실측 없음**: 이 작업의 검증은 정적 빌드·`check_build.py`·`run_js_tests.py`·pytest 이며 브라우저 360/390/1280 렌더는 측정하지 않았다(이 PR 은 문서·초안·테스트만 추가해 화면 변경 0).
6. **시각 한계**: 확인 시각 2026-12-25 18:5x~19:xx KST. #205/#206 수정·새 커밋·추가 PR 이 이 시각 뒤에 생기면 이 문서의 HEAD·CI 값은 달라진다.

---

## 11. 변경 파일과 검증

| 파일 | 내용 |
|---|---|
| `docs/118a-pr185-207-integration-and-zero-result-drafts.md` | 신규 — 이 문서(PR #185~#207 현황·스택·충돌 매트릭스·병합 시퀀스 시뮬레이션·#205/#206 CI 실패 요약·시맨틱 스냅샷 주의·TOP 20 별칭 초안·가이드 초안 3편·한계) |
| `data/drafts/118a-zero-result-aliases.json` | 신규 — TOP 20 별칭 매핑 초안(20항목 · `alias{ko,en,zh-Hant}` · `hub` · `target{url,anchor}` · `action` · `status` · `alias_basis`/`also_ko`/`caution`), 가이드 초안 3편 메타. **build.py 가 읽지 않는 초안 경로** |
| `tests/118a/test_118a_integration_and_aliases.py` | 신규 — 초안 JSON 스키마·중복 금지·3언어 필수 키·허브 slug 실재성(`data/apps.json` 대조)·앵커 실재성·TOP 20 커버리지, 문서 필수 섹션(#185~#207 시퀀스·#205/#206 CI 실패·TOP 20 별칭/가이드 초안·미수집/미검증 한계) 회귀 |

- **이 PR 브랜치에서 실행한 검증(실측, 2026-12-25 KST)**

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 (초안 JSON 추가로 `build_id` 해시 값만 바뀜 — `dist/**` 는 커밋하지 않고 원복) |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | ✅ `[js] 모든 스크립트 동작 확인` |
| `python3 -m pytest tests/118a/test_118a_integration_and_aliases.py -v` | ✅ **13 passed** (스키마·TOP 20 완전성·중복 금지·3언어 키·허브/앵커 실재성·가이드 초안·문서 필수 섹션·시퀀스 순서·빌드 미연결·PII 0) |
- **범위 밖(하지 않음)**: `gh pr merge`·운영 배포·`source` push·#205/#206 브랜치 수정·기존 파일 수정·`dist/**` 커밋.
