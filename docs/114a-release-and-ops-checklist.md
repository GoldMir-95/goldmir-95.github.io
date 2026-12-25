# 114-A — PR #189~#196 통합 병합 후보 최종 정리 · GA4/sitemap/robots/config 운영 측정 체크리스트

> 114-A · 2026-12-25 (KST) · Pickle
> 기준 `origin/source` **`4a7389f62a09511ebd1393aa850c6cc98f063689`** (PR #184 병합본, 2026-12-24 16:34 KST) — 작업 시작·종료 시 변동 없음
> 작업 브랜치 `docs/114a-release-ops-checklist` — **신규 2파일만 추가**: `docs/114a-release-and-ops-checklist.md` · `tests/114a_ops/test_114a_ops_checklist.py`
> 기존 코드·데이터·`config.json`·워크플로 수정 **0건**, `dist/**`·`work/` 미커밋, PR #185~#199 원브랜치 무수정, **병합·운영 배포 없음**(1회 수행).
> 병합 시뮬레이션은 detached 워크트리 `work/114a-ops-merge-check` 에서 로컬 커밋(`--no-ff`)만 만들고 push 없이 검증한 뒤 `git worktree remove` 로 정리했다.

---

## 0. 결론 요약

1. **최신 `origin/source` = `4a7389f62a09511ebd1393aa850c6cc98f063689`** (변동 없음). 열린 PR #185~#199는 모두 Draft · open · base `source`(단 #198은 base `feat/112b-browser-regression`) 이고 GitHub mergeable **MERGEABLE/CLEAN**, 각 PR head CI **Build and test 통과**.
2. **병합 후보 최종 정리** — `#196`(112-B)은 #186·#188·#189~#194 8개 PR의 변경을 **전부 포함하는 누적 결합본**이다. 따라서 #186·#188·#189~#194는 **#196으로 대체(superseded)** 되어 따로 병합하지 않는다. #196에 **없는** 것은 **#185 · #187**(선행 2개)뿐이므로 #196 앞에 배치한다.
   - **권장 병합 순서(최종)**: `#185 → #187 → #195 → #196 → #198 → #197 → #199 → 본 PR(114-A 운영 체크리스트)`
   - 이 순서 7단계를 detached 워크트리에서 실제 `git merge --no-ff` 로 재현 — **7단계 모두 rc 0(충돌 0)**, 최종 tree `f4fe2b2f289563a1429e37b9eb66adbc1206885b` 에서 `build.py --clean` ✅ · `check_build.py` 오류 0·경고 0 ✅ · `run_js_tests.py` ✅ · `verify_images.py` 0/0 ✅.
   - `git merge-tree --write-tree`: `source × 15개 PR` 전부 rc 0, 후보 7개 쌍별 21쌍 전부 rc 0, 본 PR(신규 2파일)과 #185~#199 교집합 **0**.
3. **병합 후 수동 회귀의 알려진 FAIL 7건(전부 시맨틱 스냅샷 불일치, git 충돌 아님)** — 병합 트리 실측: `tests/109a` **131 passed · 1 failed**(241~242행, 110-A 별칭), `tests/112a` **178 passed · 2 failed**(#199의 `/feed/` 배지 7.3·4.8), `tests/113a` **137 passed · 4 failed**(#196 이후 i18n 739키·localStorage 79·build_id). CI(`Build and test`)는 이 세 테스트를 돌리지 않으므로 CI 초록불과 별개다. §3.5에 정확한 FAIL 이름·갱신안·`tests/109a` 패치 diff를 기록했다.
4. **운영 측정 — 코드·빌드 검증 완료**: `dist/` 기준 `sitemap.xml` **155 URL**(유효 XML · 중복 0 · 도메인 불일치 0 · 대상 파일 누락 0 · canonical 불일치 0 · sitemap 내 noindex 0 · lastmod·hreflang 누락 0), 허브 **14/14** · 공개 도구 **15/15** · 가이드 **28×3=84/84** 포함. `robots.txt` = `User-agent: *` · `Allow: /` · `Disallow` 없음 · `Sitemap: https://goldmir-95.github.io/sitemap.xml`. HTML 162개 중 canonical 정확히 1개 161개(1개는 Google 소유확인 HTML 파일), noindex 6개(404·루트 리디렉트·출시 전 바로가기 4개), 기본 빌드 GA4·소유확인 메타 0건, `dist/googlee88fcb860325bbc7.html` 정상.
5. **`config.json` 상태**: `site_origin=https://goldmir-95.github.io` · `base_path=""` · 3언어(ko·en·zh-Hant, 기본 en) · `analytics.enabled=false`·`ga4_id=""`(저장소 기본값) · `verification.{google,naver,bing}=""`(값 미기재 원칙, `google_html_file=googlee88fcb860325bbc7`). **운영 GA4 ID·네이버 소유확인 값은 저장소가 아니라 배포 워크플로의 GitHub Actions secret(`GA4_MEASUREMENT_ID`·`NAVER_SITE_VERIFICATION`)으로 `source` 배포 빌드에만 주입**된다(`deploy-pages.yml`).
6. **공개 URL 실측(로그인 불필요)**: 라이브 `/robots.txt`·`/sitemap.xml`(155 URL)·`/googlee88fcb860325bbc7.html`(HTTP 200) 확인. 라이브 `/ko/`·`/en/`·`/genshin/`·`/tft/item-combiner/` HTML에 GA4 로더(`googletagmanager`)·`__NEXA_ANALYTICS_HOST__`·`naver-site-verification` 메타·canonical 1개가 출력돼 있어 **운영 배포본은 측정 스니펫이 켜진 상태**다(측정 ID·인증값 원문은 이 문서에 적지 않음).
7. **외부 콘솔 확인 필요(로그인 필요 — 이번 작업에서 미확인)**: GA4 실시간/DebugView 수신·속성 설정(Asia/Seoul, 향상된 측정 끄기, 데이터 보관 14개월, 맞춤 측정기준, 내부 트래픽 필터), Search Console 속성 등록/소유확인 승인/사이트맵 제출 상태, 네이버 서치어드바이저 등록·소유확인·사이트맵·리포트. **실측 트래픽 수치는 없음(추정 금지)** — §5.2에 분리 표기.

---

## 1. 기준 상태 · 검증 방법

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `4a7389f62a09511ebd1393aa850c6cc98f063689` (`Merge pull request #184 …, 2026-12-24 16:34 KST`) |
| 작업 브랜치 | `docs/114a-release-ops-checklist` (기준 `4a7389f6`) |
| 이 작업의 산출물 | `docs/114a-release-and-ops-checklist.md`(신규) · `tests/114a_ops/test_114a_ops_checklist.py`(신규) — 기존 파일 수정 0 |
| 병합 시뮬레이션 | `git merge-tree --write-tree`(Git 2.47.3) + detached 워크트리 `work/114a-ops-merge-check` 실제 `git merge --no-ff`(로컬 커밋만, push 없음) |
| 검증 환경 | Python 3.12 · quickjs(`tests/run_js_tests.py`) · pytest 9.2(로컬 설치) |
| 공개 URL 실측 | 2026-12-25 13:3x KST, `curl`(로그인 불필요한 공개 페이지) |

---

## 2. PR #185~#199 현황 (2026-12-25 13:3x KST, GitHub API)

| PR | 차수·담당 | 브랜치 | HEAD | 파일 | +/− | Draft | mergeable | CI(head) | #196 포함 |
|---|---|---|---|---|---|---|---|---|---|
| #185 | 107-A Pickle | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f354500c9320265d37d7b94c764c5363c` | 14 | +568/−174 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ❌ **별도 선행** |
| #186 | 107-B Muse | `feat/107b-mobile-ux` | `dee2e9e4ed6e936b0b52fb1911921549f7a90f83` | 5 | +102/−0 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #187 | 108-A Pickle | `feat/108a-pr-check-and-coupon-refresh` | `bc110c30fbbbbee66c4cb0af1e8eef617c511247` | 1 | +112/−0 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ❌ **별도 선행** |
| #188 | 108-B Muse | `feat/108b-tool-guide-hub-links` | `4b10872bab6e9c3da11ef4d6f390f95149e8ba36` | 6 | +137/−7 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #189 | 109-B Muse | `feat/109b-regression-audit` | `da9a65023944fff6662e875ac8af0a0f0a528bea` | 9 | +286/−7 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #190 | 109-A Pickle | `feat/109a-final-pr-audit-measurement` | `22b0498991116446f73907cf2c035effc127cc5b` | 2 | +506/−0 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #191 | 110-A Pickle | `feat/110a-search-aliases-and-core-game-data` | `97ac758ccd0325ce277cee12c7b76de0e9ec353c` | 7 | +615/−10 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #192 | 110-B Muse | `feat/110b-first-screen-tool-share` | `6fe0e54901ebd5ffad29c2e6cfc2d34dfd5d3741` | 4 | +133/−1 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #193 | 111-B Muse | `feat/111b-mobile-nav-favs` | `06ff83384e2eb7b370c2199a04ca7a2c13d1560b` | 3 | +23/−2 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #194 | 111-A Pickle | `feat/111a-sync-dates-and-coupon-audit-rules` | `29beb4fc0f45be6e31046a33bb559a425f755c74` | 10 | +1352/−14 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ✅ 포함 |
| #195 | 112-A Pickle | `feat/112a-zero-result-search-and-pr189-194-audit` | `839d169f4dd665e2ce0b6a21d15ac632351ca7cb` | 2 | +1568/−0 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ❌ **후보** |
| #196 | 112-B Muse | `feat/112b-browser-regression` | `760823eee4851739fb18317476270c550db550c6` | 31 | +2930/−34 | ✅ | CLEAN | Build ✅ · screenshots ✅ | **누적 결합본** |
| #197 | 113-A Pickle | `feat/113a-pr195-196-audit-and-migration-map` | `1d80358e77b6a779551b9af46457a852b0bd5dcd` | 2 | +1126/−0 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ❌ **후보** |
| #198 | 113-B Muse | `feat/113b-ui-a11y-finish` | `3e0846d622f77ed6a5de31c5e907fd0755330844` | 4 | +54/−2 | ✅ | CLEAN | Build ✅ | base=#196 브랜치 |
| #199 | 114-A Pickle | `fix/114a-feed-badges-search-skeleton-and-audit` | `8c7070f1b4968f928dabd822e4c480ad5f3dedd7` | 4 | +744/−2 | ✅ | CLEAN | Build ✅ · screenshots ✅ | ❌ **후보** |

- 모든 PR head 는 `4a7389f6`(source)에서 갈라진 단일/소수 커밋이며 #198만 #196(`760823ee`) 위에 있다. PR #129(SSOT 스키마, base `source`, UNSTABLE)는 114-A 범위 밖이라 후보에서 제외했다.
- 병합 시뮬레이션 시점의 각 PR head 는 위 표와 같았다(변동 없음).

---

## 3. 통합 병합 후보 최종 정리

### 3.1 후보 집합과 권장 순서

**병합 후보(8개, 본 PR 포함)**: `#185 · #187 · #195 · #196 · #198 · #197 · #199 · 본 PR`
**#196으로 대체되는 PR(병합하지 않음)**: `#186 · #188 · #189 · #190 · #191 · #192 · #193 · #194` — 이미 #196에 포함돼 있어 뒤에 따로 병합하면 중복·충돌 위험만 생긴다. (닫거나 #196 병합 후 superseded 처리.)

```
① #185 → ② #187 → ③ #195 → ④ #196 → ⑤ #198 → ⑥ #197 → ⑦ #199 → ⑧ 본 PR(114-A 운영 체크리스트)
```

| 순서 | PR | 이유 |
|---|---|---|
| ① | #185 (107-A) | #196에 **없는** 선행분(원신 `TSARITSASCALLTOARMS` `src:"official"` 정정 + 레거시 테스트 정리 14파일). #196 앞에 넣어야 유실 없음 |
| ② | #187 (108-A) | #196에 **없는** 문서(`docs/108a-…`, 1파일) |
| ③ | #195 (112-A) | 신규 2파일(문서·테스트), #196과 교집합 0 |
| ④ | #196 (112-B) | #186·#188·#189~#194 누적 결합본 + `docs/112b`·`tests/112b` |
| ⑤ | #198 (113-B) | base가 #196 브랜치 — **반드시 #196 뒤**. #196과 `tool-pages.css/js` 2파일 겹침(같은 base 위 후속이라 충돌 0) |
| ⑥ | #197 (113-A) | 신규 2파일(문서·테스트), 교집합 0. #196 병합 후 스냅샷 불일치 4건은 §3.5(후속 갱신 대상) |
| ⑦ | #199 (114-A 후속) | `/feed/` 배지 7.3·4.8 + `chrome.js` `countResults()` 스켈레톤 수정 + `tests/114a` 신규. #196과 `site/extra/feed/index.html` 1파일 겹침(줄이 달라 충돌 0) |
| ⑧ | 본 PR (114-A 운영 체크리스트) | 신규 2파일(문서·테스트)만 — #185~#199 전부와 교집합 0 |

### 3.2 #196 포함 관계 (superseded 근거)

- 113-A 문서의 대조: 112-A B 누적 결합본 tree `68f850302f4a77bae844e9999f151a648090b454` ↔ #196 tree `7e11560e456270c538b293a768f1e716b07e0d69` 차이는 4파일뿐 — `docs/112b-release-candidate.md`(신규) · `tests/112b/test_112b.py`(신규) · `site/static/css/tool-pages.css` 빈 줄 1삭제 · `site/static/js/tool-pages.js` 빈 줄 1삭제. → #189~#194 변경 전부 포함.
- 이번 작업 재확인: #186(`tests/107b/test_107b_mobile_jump.py`) · #188(`tests/108b/test_108b_tool_guide_links.py`, `data/tool-pages.json`) · #189(`tests/109b/test_109b_regression_audit.py`) · #190(`docs/109a`·`tests/109a`)은 #196의 같은 파일과 **바이트 동일**(`git diff --quiet` 0)이다. #191·#192·#193·#194의 파일은 뒤 차수가 같은 파일을 더 고쳤기 때문에(#196이 최종 누적본) 파일 목록·tree 대조로 포함을 확인했다.
- #196에 없는 파일 = **#185(14파일) + #187(1파일) = 15파일** 뿐이다(113-A 표와 동일).
- **#199와 #196의 경계**: #196의 `site/extra/feed/index.html` 1152행 TFT `19.2`(#194)는 있고, 1147행 원신 `7.2`·1149행 스타레일 `4.7`은 아직 구버전 그대로다 → #199가 7.3·4.8로 고친다.

### 3.3 파일 교집합 (후보 7개 + 본 PR)

- `git merge-tree --write-tree`: **`source ×` #185~#199 15개 전부 rc 0**, **후보 7개(#185·#187·#195·#196·#198·#197·#199) 쌍별 21쌍 전부 rc 0**, **본 PR(신규 2파일) ∩ #185~#199 = 0**.
- 후보 간 실제 겹치는 파일은 아래뿐:

| 조합 | 겹치는 파일 | 충돌 |
|---|---|---|
| #196 × #198 | `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` | 0 — #198의 base가 #196 브랜치 위 후속 |
| #196 × #199 | `site/extra/feed/index.html` | 0 — #194는 1152행(TFT 19.2), #199는 1147/1149행(원신·스타레일) |
| 그 외 후보 쌍 | 없음(0) | 0 |
| #185~#199 × 본 PR | 없음(0) | 0 |

### 3.4 단계별 실제 병합 시뮬레이션 — `work/114a-ops-merge-check` (detached · `--no-ff` · 로컬 커밋만 · push 없음)

| 단계 | 병합 | merge-tree | merge rc | 결과 head | tree |
|---|---|---|---|---|---|
| 0 | #185 | rc 0 | rc 0 | `1984c883544b55305912dca2ef645cef71b372d0` | `fe4048490f8efe1dac508822a9ddfac6cc1e50fd` |
| 1 | #187 | rc 0 | rc 0 | `1988dfa07ea647889440b331cfa08e519b73312c` | `988086e5d756e4023a7a20d204e96b9d54c04f8e` |
| 2 | #195 | rc 0 | rc 0 | `2392d218d495161f6f0be5462d29efc244cdbbc7` | `3b8e57e73f24c375930d0f3debb71e8f4ee9c291` |
| 3 | #196 | rc 0 | rc 0 | `21d162204c1710bdfd2fbc8ea7eaf91fb504cd1c` | `3f31c9ddc5c5df113dc737eb7fa12d62f56cd052` |
| 4 | #198 | rc 0 | rc 0 | `bc1f1efc7d9753ddd2dc8f8f132b5ff757e32028` | `25fe6aeb7ab8d01c787a5412e8fba8273bce272c` |
| 5 | #197 | rc 0 | rc 0 | `9bd3947068a55ee0f88961a0bbe557161f2249ec` | `8382c738929dd9565d7233da71a1133344995583` |
| 6 | #199 | rc 0 | rc 0 | `ad36818249b0ff9e9f418abf5d16c737e7a07f45` | `f4fe2b2f289563a1429e37b9eb66adbc1206885b` |
| 7 | 본 PR(114-A 운영 체크리스트) — 커밋 `b08f48c7f4bee989cc62e8646bd44874210fc5fe` | rc 0 | rc 0 | `99b6a80bbba64c9da30ded474ceba26ad3ce2af4` | `3e821396e865b626a511ef2d41e367371224d42f` |

- 단계 7 병합 트리에서 `python3 -m pytest tests/114a_ops/test_114a_ops_checklist.py -q` → **14 passed** (측정 체크리스트 테스트가 병합본에서도 통과).

**병합 트리(`f4fe2b2f…`) 검증**

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 오류 0 · 경고 0 (허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장) |
| `python3 tests/091a/test_measurement_091a.py` | ✅ 49 passed · 0 failed |
| `python3 tests/091a/test_ga4_runtime_091a.py` | ✅ 59 passed · 0 failed |
| `python3 tests/092a/test_privacy_consent_092a.py` | ✅ 31 passed · 0 failed |
| `python3 tests/092a/test_meta_order_092a.py` | ✅ 12 passed · 0 failed |
| `python3 tests/092a/test_privacy_policy_092a.py` | ✅ 18 passed · 0 failed |
| `python3 tests/114a/test_114a_followup_fixes.py` (#199) | ✅ 통과 |
| `python3 tests/109a/test_109a_readiness.py` | ⚠ **131 passed · 1 failed** (§3.5-①) |
| `python3 tests/112a/test_112a_search_and_integration.py` | ⚠ **178 passed · 2 failed** (§3.5-②) |
| `python3 tests/113a/test_113a_migration_map.py` | ⚠ **137 passed · 4 failed** (§3.5-③) |
| `python3 -m pytest tests/114a_ops/test_114a_ops_checklist.py -v` | ✅ 전부 통과 (이 테스트를 병합 트리에서도 실행) |
| 병합 트리 측정 산출물 | sitemap 155 URL · HTML 162 · GA4 파일 0(로컬 기본 빌드) · 소유확인 메타 0 · `dist/google…html` 존재 · `chrome.js` 스켈레톤 수정 반영 |

- 워크트리 정리: `git worktree remove /workspace/work/114a-ops-merge-check` (검증 후 삭제). 로컬 병합 커밋은 어떤 원격에도 push 하지 않았다.

### 3.5 알려진 테스트 주의사항 — 병합 후 수동 회귀 FAIL 7건 (git 충돌 아님 · 기록만, 원 PR 무수정)

> CI의 `Build and test` 는 `build.py --clean → check_build.py → run_js_tests.py` 만 돌리므로 아래 7건은 CI와 무관하다. 병합 뒤 후속 PR(#190/#195/#197 소유자 또는 별도 후속)에서 갱신이 필요하다.

**① `tests/109a/test_109a_readiness.py` 241~242행 — 1건 FAIL (110-A 별칭)**
- FAIL 이름: `dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)`
- 원인: 109-A 작성 시점엔 없던 별칭을 "아직 없음"으로 고정했는데 #196에 포함된 #191(110-A)이 `data/apps.json` 별칭으로 `dist/assets/data/search.json` 에 세 토큰을 넣는다.
- 정확한 패치 diff(#199 문서 §3.3과 동일):

```diff
diff --git a/tests/109a/test_109a_readiness.py b/tests/109a/test_109a_readiness.py
--- a/tests/109a/test_109a_readiness.py
+++ b/tests/109a/test_109a_readiness.py
@@ -238,8 +238,8 @@ else:
               all(e.get("lang") in ("ko", "en", "zh-Hant") for e in entries))
         check("dist search.json: title·keys·url 에 이메일 형태 PII 없음",
               not any(EMAIL_RE.search(f"{e.get('title', '')} {e.get('keys', '')} {e.get('url', '')}") for e in entries))
-        check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)",
-              not any(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
+        check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 이 110-A 로 반영됨",
+              all(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
```

- #199 문서 기준 패치 후 병합 트리 실측 **132 passed · 0 failed**. `source` 에는 `tests/109a/` 가 없어(이 PR에서도 미생성) #190/#196 소유자가 반영한다.

**② `tests/112a/test_112a_search_and_integration.py` — 2건 FAIL (#199 배지 수정 원인)**
- FAIL 이름:
  - `feed 바로가기 실물 줄: 1147 원신 허브 7.2 · 1149 스타레일 허브 4.7`
  - `feed 실물 확인: 1147행 원신·1149행 스타레일`
- 원인: 112-A 스냅샷(`docs/112a-search-metrics-and-pr189-194-audit.md` `<!-- 112A-INTEG -->` `followups[].current_version` `7.2`/`4.7`, 테스트 657~659행 문자열 고정)이 **미수정 상태를 기록**했고 #199가 7.3·4.8로 고치면 병합본에서 필연적으로 FAIL.
- 갱신안(후속, #195 병합 뒤): 문서 `followups[0].current_version "7.2"→"7.3"`, `followups[1].current_version "4.7"→"4.8"`, 테스트 657행 `1147 원신 허브 7.3 · 1149 스타레일 허브 4.8`, 659행 `"7.2"→"7.3"`·`"4.7"→"4.8"`.
- #199 이전 114-A 머지 트리(배지 미수정)에서는 `178 passed · 0 failed` 였고, #199를 포함한 이번 병합 트리에서 2건 FAIL로 재현됐다.

**③ `tests/113a/test_113a_migration_map.py` — 4건 FAIL (#196 병합 시점부터의 스냅샷 불일치, #199와 무관)**
- FAIL 이름:
  - `dist: search.json 399항목 · build_id 2f70ea7b0e`
  - `MIGRATION: 문서 JSON == 실측 완전 일치 diff=search_build_id,i18n_strings,localstorage_key_literals`
  - `저장소: i18n 3언어(ko/en/zh-Hant) · 기본 en · 731키`
  - `저장소: localStorage 키 리터럴 78`
- 원인: 113-A 문서는 `source` 스냅샷(i18n 731키 · localStorage 78 · build_id `2f70ea7b0e`)을 고정했고, 병합 트리 실측은 i18n **739**키 · localStorage **79**(#196의 `nexa:recent-tools:v1`) · build_id **`651822e098`**(#185/#187/#196/#198 반영)다. 113-A 문서 자체도 `merged_i18n_strings: 739` · `merged_search_build_id` 를 별도 기록만 했다.
- 갱신은 #197(#113-A) 병합 뒤 후속이다.

---

## 4. 운영 측정 체크리스트 최종 점검 — 코드·빌드 검증 완료

> 기준 빌드: `origin/source` `4a7389f6` + 이 PR(코드 변경 0)에서 `python3 scripts/build.py --clean` (2026-12-25 KST). 아래 수치는 **실측 값만** 기록했고 트래픽 수치 추정은 없다.

### 4.1 `config.json` 필수 키

| 키 | 현재 값(저장소) | 판정 · 근거 |
|---|---|---|
| `site_name` | `NEXA` | ✅ 헤더·타이틀·OG |
| `site_origin` | `https://goldmir-95.github.io` | ✅ 끝 슬래시 없음 · https · canonical/sitemap/robots/GA4 호스트 가드 기준 |
| `base_path` | `""` | ✅ 사용자 사이트 루트(GitHub Pages `goldmir-95.github.io`) |
| `default_language` | `en` | ✅ `languages` 에 포함 |
| `languages` / `lang_slugs` | `ko·en·zh-Hant` / `ko·en·zh-hant` | ✅ 3언어 매핑 완비 |
| `contact_email` | `goldmir100@gmail.com` | ✅ 문의·개인정보 페이지 표시 |
| `registry_path` | `data/registry.json` | ✅ 파일 존재 |
| `search_index_path` | `/assets/data/search.json` | ✅ 절대 경로 |
| `og_image_path` | `/assets/img/og-default.png` | ✅ |
| `adsense.client` / `enabled` | `ca-pub-5619557886268899` / `true` | ✅ `ads.txt`·AdSense 메타 생성 |
| `analytics.enabled` | **`false`** | ✅ 저장소 기본값(비활성) — 운영 배포 빌드에서만 env로 켬(아래) |
| `analytics.ga4_id` | **`""`** | ✅ 저장소 기본값 — 실제 ID는 배포 secret (`GA4_MEASUREMENT_ID`)으로 주입 |
| `analytics.cloudflare_token` | `""` | ⚪ 미사용(선택) |
| `verification.google` / `naver` / `bing` | `""` / `""` / `""` | ✅ 값 미기재 원칙(빈 값→메타 미출력). naver는 배포 secret으로 주입 |
| `verification.google_html_file` | `googlee88fcb860325bbc7` | ✅ `dist/googlee88fcb860325bbc7.html` 생성(본문 `google-site-verification: googlee88fcb860325bbc7.html`) |

**배포 워크플로(`.github/workflows/deploy-pages.yml`)** — `source` push/수동 실행일 때만 운영 측정 env로 **다시 빌드**한다:
- `NEXA_ANALYTICS_ENABLED=true`, `NEXA_GA4_ID=secrets.GA4_MEASUREMENT_ID`, `NEXA_NAVER_SITE_VERIFICATION=secrets.NAVER_SITE_VERIFICATION`
- 스텝 조건: `NEXA_NAVER_SITE_VERIFICATION` 비어 있으면 exit 1 · 빌드 후 `dist/index.html` 에 `naver-site-verification`, `dist/ko/index.html` 에 `__NEXA_ANALYTICS_CONFIGURED__` grep.
- 최근 `source` 배포 실행: `2026-12-24T07:34:30Z` push(`4a7389f6`) **success** → 이 워크플로 스텝이 통과했다는 뜻(시크릿 2종이 GitHub에 설정돼 있음). **시크릿 실제 값·GA4 속성 상태는 저장소로 확인 불가(외부 확인 필요)**.

### 4.2 `dist/sitemap.xml`

| 검사 | 결과 |
|---|---|
| XML 파싱 | ✅ 오류 0 (`urlset` · `xhtml` · `image` 네임스페이스) |
| URL 수 | **155** |
| 중복 URL | **0** |
| 절대 URL · 도메인 일치 | **155/155** `https://goldmir-95.github.io/…` (쿼리·해시 0) |
| 대상 파일 존재 | **155/155** (`<loc>` 경로 → `dist/…/index.html`) |
| `<loc>` ↔ 페이지 canonical 일치 | **155/155** |
| sitemap 내 noindex 페이지 | **0** |
| `lastmod` 누락 | **0** |
| `hreflang` 누락 | **0** (전부 `x-default` 포함) |
| 주요 허브 누락 | **0** — 허브 14/14 (`arc-raiders · calendar · codes · feed · genshin · lol · maplestory · my · pokemon · silver-palace · starrail · sts2 · tft · wuwa`) + `/codes/{genshin,starrail,wuwa}/` 3 |
| 공개 도구 누락 | **0** — `data/tool-pages.json` `status=published` 15/15 |
| 가이드 누락 | **0** — `data/guides/*.json` 28편 × 3언어 = 84/84 |

**구성(155)**: 허브 14 + 리딤 코드 하위 3 + 독립 도구 15 + 언어 페이지 123(ko 41 · en 41 · zh-hant 41 — 각 홈 1 · 게임 8[ananta 4 · palworld-mobile · dednet · gta-6] · 가이드 28 + `/guides/` 목차 1 · 정적 4[about·contact·privacy·terms]).

### 4.3 `dist/robots.txt`

```
User-agent: *
Allow: /

Sitemap: https://goldmir-95.github.io/sitemap.xml
```
- ✅ `User-agent: *` · `Allow: /` · **`Disallow` 0건** · `Sitemap:` 절대 URL 이 `site_origin + base_path + /sitemap.xml` 과 일치.
- 생성: `scripts/build.py` `build_robots()`.

### 4.4 HTML — canonical · robots meta · 소유확인 · GA4

| 검사 | 결과 |
|---|---|
| dist HTML 수 | **162** = sitemap 155 + noindex 6 + Google 소유확인 HTML 1 |
| canonical | **161/162 정확히 1개** (예외 1 = `googlee88fcb860325bbc7.html`, 소유확인 파일). 전부 `https://goldmir-95.github.io/…` 절대 URL, 쿼리·해시 없음, `og:url` 과 161/161 일치 |
| robots meta | `index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1` **155** · `noindex,follow` **6** · 메타 없음 1(Google 파일) |
| noindex 6 | `404.html` · 루트 `index.html`(언어 리디렉트) · `ananta/` · `dednet/` · `gta-6/` · `palworld-mobile/` (전부 sitemap 미등재 — 정상) |
| 소유확인 메타(기본 빌드) | **0건** (google/naver/msvalidate 모두 빈 값 → 태그 미출력) · `dist/googlee88fcb860325bbc7.html` 본문 1줄 정확 |
| GA4 스니펫(기본 빌드) | **0건** — `googletagmanager` · `gtag(` 문자열 162개 HTML 전부 0 |
| GA4 로더 코드(운영 빌드) | `scripts/build.py` `ga4_loader_snippet()` — `__NEXA_ANALYTICS_HOST__`(=`site_origin` 호스트) · `__NEXA_ANALYTICS_CONFIGURED__` · `file:`/비운영 호스트 즉시 종료 · DNT/GPC 종료 · `nexa:analytics:consent==="granted"` 이고 `optout!=="1"` 일 때만 `send_page_view:false` 로 gtag.js 1회 로드 · 선택 배너(`#nx-consent`)·`통계 설정`/철회 경로 |
| 허브·루트 적용 | 독립 허브 14종 `</body>` 앞 같은 GA4 로더, 루트 `index.html` 은 중복 page_view 방지 위해 로더 미주입(소유확인 메타만) |

### 4.5 검색·도구 이벤트 계측 기준 · Opt-Out · PII 금지 (코드 계약)

`site/static/js/chrome.js` — `SAFE_KEYS` · `sanitizeForForward()` · `scrubPII()` · `forward()` · `record()`:

| 이벤트 | 발생 시점 | 외부로 보내는 안전 필드 |
|---|---|---|
| `page_view` | 문서 로드 **문서당 1회** (`__NEXA_PV_SENT__`/`__NEXA_PV_FORWARDED__`) | `path`·`lang`·`page`·`game`·`page_location`(origin+pathname)·`page_referrer:""` |
| `search` / `search_no_result` | 검색 입력 800ms 정지(`SEARCH_IDLE`) 또는 Enter, 결과 0건은 `search_no_result` | `results`·`lang`·`has_q`·`q_len` (검색어 원문 `q` **미전송**) |
| `search_select` | 검색 결과(`a.quick-result`) 클릭 | `has_title`·`title_len`·`has_q`·`q_len`·`path`·`lang` |
| `select_game` | 게임 카드(`[data-slug]`) 클릭 | `slug`·`path`·`lang` |
| `select_item` | 도구·타일 링크 클릭 | `has_item`·`item_len`·`has_label`·`label_len`·`path`·`lang` |
| `favorite_toggle` | 즐겨찾기 토글 | `slug`·`on` |
| `tool_complete` | 완료 행동 — 복사 버튼(`[data-copy]`) 클릭 시 `copy/copy`, 도구는 `NEXA_ANALYTICS.trackComplete(tool, action)` 호출 | `tool`·`action`·`game`·`lang` |

- **PII·원문 금지(코드 보장)**: `q`·`title`·`label`·`item` → `has_*`(존재 불리언)+`*_len`(길이 버킷)만. `href`/`path` → 쿼리·해시 제거(`pathOnly`) 후 이메일·전화 형태 `scrubPII` 로 제거. 허용 목록(`SAFE_KEYS`: slug·game·lang·page·results·on·tool·action·result·count) 밖 키(`ref`·`memo`·`email` 등) 폐기. `page_location` 은 `location.origin + pathname`, `page_referrer` 는 빈 문자열로 자동 수집 URL·referrer 원문을 덮어씀. 로컬 통계(`nexa:analytics:v1`)에는 검색어 원문이 브라우저에만 남고 외부로 나가지 않음.
- **Opt-Out·동의**: `nexa:analytics:consent`(`"granted"` 만 로드) · `nexa:analytics:optout==="1"` · 배너 거부/철회(`consent="denied"`+`optout="1"`+로컬 통계 삭제) · `NEXA_ANALYTICS.setEnabled(false)` · DNT(`navigator.doNotTrack`/`window.doNotTrack`) · GPC(`navigator.globalPrivacyControl`) · 운영 호스트 외(localhost·127.0.0.1·file:·미리보기) 0건.
- **검색 결과 건수(`results`) 주의 — #199 병합 후 해소**: `source`(`4a7389f6`)의 `countResults()` 는 목록 `children.length` 를 그대로 세어 색인 로딩 중 스켈레톤 3개를 결과 3건으로 집계한다(0건 과소집계). **#199**(114-A 후속)가 `[data-search-status]` 노출·`.quick-skeleton` 존재 시 `-1`(unknown)로 보내도록 고치고 `tests/114a` 로 검증했다 → §3.1 순서대로 병합하면 `search` 이벤트의 과소집계가 사라진다.

### 4.6 공개 URL 실측 (2026-12-25 13:3x KST, 로그인 불필요 · 운영 배포본 `4a7389f6`)

| 조회 | 결과 |
|---|---|
| `GET https://goldmir-95.github.io/robots.txt` | ✅ 200 — `User-agent: *` · `Allow: /` · `Sitemap: https://goldmir-95.github.io/sitemap.xml` (dist와 동일) |
| `GET https://goldmir-95.github.io/sitemap.xml` | ✅ XML 파싱 · **155 URL** · 중복 0 |
| `GET https://goldmir-95.github.io/googlee88fcb860325bbc7.html` | ✅ HTTP 200 · `google-site-verification: googlee88fcb860325bbc7.html` 1줄 |
| `GET /ko/` · `/en/` · `/genshin/` · `/tft/item-combiner/` | ✅ HTML에 GA4 로더(`googletagmanager`) · `__NEXA_ANALYTICS_HOST__` · `naver-site-verification` 메타 · canonical 1개 출력(측정 ID·인증값 원문은 미기재) |

→ 라이브 배포본에는 GA4 스니펫과 네이버 소유확인 메타가 **실제로 출력**돼 있다(코드·공개 URL 검증). GA4 속성으로 이벤트가 실제 수신되는지·Search Console/네이버 콘솔 상태는 로그인이 필요해 미확인이다.

---

## 5. 체크리스트 — "코드 검증 완료" 와 "외부 콘솔 확인 필요" 분리

### 5.1 ✅ 코드·빌드 검증 완료 (이번 작업 실측)

- [x] `config.json` 필수 키 존재·형식 (`site_origin`·`base_path`·`languages`/`lang_slugs`·`analytics` 3키·`verification` 4키·`adsense`·`search_index_path`·`og_image_path`) — §4.1
- [x] 저장소 기본값: `analytics.enabled=false`·`ga4_id=""`·소유확인 메타 값 없음(빈 값 → 태그 0) — 기본 빌드 GA4·소유확인 태그 **0건**
- [x] 운영 전환 경로: `deploy-pages.yml` 이 `source` 배포에서만 `NEXA_ANALYTICS_ENABLED=true`·`secrets.GA4_MEASUREMENT_ID`·`secrets.NAVER_SITE_VERIFICATION` 로 재빌드, `__NEXA_ANALYTICS_CONFIGURED__`·`naver-site-verification` grep — 최근 배포 success
- [x] `sitemap.xml` 유효 XML · 155 URL · 중복 0 · 도메인 일치 155/155 · 대상 파일 155/155 · canonical 일치 155/155 · noindex 0 · lastmod·hreflang 0 누락 — §4.2
- [x] 주요 허브 14/14 · 공개 도구 15/15 · 가이드 28×3=84/84 누락 0 — §4.2
- [x] `robots.txt` `Allow: /` · `Disallow` 0 · `Sitemap` 절대 URL 일치 — §4.3
- [x] canonical 161/162 정확히 1개(예외 = Google 소유확인 파일) · `og:url` 161/161 일치 · robots meta index 155 / noindex 6(정상 6페이지) — §4.4
- [x] Google 소유확인 HTML 파일 생성·본문 정확 · 라이브 200 — §4.4·§4.6
- [x] GA4 호스트 가드·동의(`nexa:analytics:consent`)·철회/옵트아웃(`nexa:analytics:optout`)·DNT/GPC·문서당 page_view 1회·`page_location` 정제·`page_referrer` 공백 — §4.4·§4.5 (`tests/091a` 49/59, `tests/092a` 31/12/18 통과)
- [x] 검색·도구 이벤트 7종 + PII 금지(`has_*`·`*_len`·`SAFE_KEYS`·`scrubPII`·쿼리/해시 제거) 코드 계약 — §4.5
- [x] 검색 결과 건수 스켈레톤 과소집계 수정은 #199(병합 후보)에 포함 — §4.5·§3.1 ⑦
- [x] 병합 시뮬레이션 7단계 충돌 0 · 병합 트리 build/check/js/images 통과 — §3.4
- [x] 공개 URL 실측: robots·sitemap(155)·Google 소유확인 200, 라이브 HTML에 GA4 로더·`__NEXA_ANALYTICS_HOST__`·naver 메타 출력 — §4.6

### 5.2 ⚠ 외부 콘솔 확인 필요 (로그인 필요 — 이번 작업 미확인 · 추정 금지)

| 항목 | 확인된 것 | 확인 필요(미확인) |
|---|---|---|
| **GA4 실시간 수신** | 라이브 HTML에 GA4 로더·측정 ID 형식·`__NEXA_ANALYTICS_CONFIGURED__` 출력(공개 URL) | GA4 **실시간(Realtime)/DebugView** 에 `page_view`·`search`·`tool_complete` 수신 여부, `search` 에 `q` 원문 없음 |
| **GA4 속성 설정** | 코드가 보내는 필드·동의 게이트는 테스트 완료 | 속성 시간대 **Asia/Seoul** · 향상된 측정의 **"브라우저 기록 페이지 변경"·"사이트 검색" 끄기** · 데이터 보관 14개월 · 맞춤 측정기준(`path`·`page`·`game`·`tool`·`action`·`lang`·`results`) 등록 · 내부 트래픽/테스트 데이터 필터 |
| **Search Console** | `google_html_file` 파일 라이브 200·소유확인 HTML 정상 | 속성 등록·소유확인 **승인 상태**, `https://goldmir-95.github.io/sitemap.xml` **제출 상태**, 색인/실적(쿼리·노출·클릭·CTR) — 12-15 인증 파일 배포·안내 후 확인 기록 없음 |
| **네이버 서치어드바이저** | 라이브 HTML에 `naver-site-verification` 메타 출력(배포 secret 주입) | 사이트 등록·소유확인 승인·사이트맵 제출·콘텐츠 노출/클릭 리포트 |
| **Bing Webmaster** | `verification.bing=""` (미설정) | 선택 항목 — 쓸 경우 `msvalidate.01` 값 필요 |
| **Cloudflare Web Analytics** | `cloudflare_token=""` (미사용) | 선택 항목 |
| **트래픽 수치** | — | GA4 일별 Total users(KST)·Search Console·네이버 리포트 실측값. **측정 전/미확인 — 수치 추정 금지** |
| **개인정보처리방침 본문** | 3언어 변경안 `docs/092-privacy-and-integration.md`·`docs/privacy-policy-draft.md` 존재, `data/pages.json` `updated_at 2026-12-15` | 운영 본문 반영 여부·시점(운영자/메인 결정) — 반영 전 방침은 구 문구 |

---

## 6. 이 브랜치 검증 결과 (`source` `4a7389f6` + 신규 2파일)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 |
| `python3 tests/verify_images.py` | ✅ 오류 0 · 경고 0 |
| `python3 -m pytest tests/114a_ops/test_114a_ops_checklist.py -v` | ✅ **전부 통과** (아래) |
| `python3 tests/091a/test_measurement_091a.py` · `test_ga4_runtime_091a.py` | ✅ 49/0 · 59/0 |
| `python3 tests/092a/test_privacy_consent_092a.py` · `test_meta_order_092a.py` · `test_privacy_policy_092a.py` | ✅ 31/0 · 12/0 · 18/0 |

`tests/114a_ops/test_114a_ops_checklist.py` 검사 범위(결정론 · 읽기 전용, dist 없으면 dist 검사만 skip):
1. 문서 존재·섹션 구성(병합 순서·#185~#199 표·알려진 FAIL 3종·코드/외부 콘솔 분리·측정 수치).
2. `config.json` 필수 키·형식·기본 비활성 상태·`google_html_file` 패턴.
3. `scripts/build.py` 측정 가드 토큰(GA4 상수·호스트 가드·동의/옵트아웃 키·`verify_meta_items`·`build_robots`·`build_google_verification_file`).
4. `site/static/js/chrome.js` 계측 계약(PII 금지·SAFE_KEYS·Opt-Out/동의/DNT/GPC·이벤트 이름·`page_view` 1회·`page_location`/`page_referrer`).
5. `deploy-pages.yml` 운영 측정 env·grep 검사.
6. `dist/sitemap.xml`(유효 XML·155·중복 0·도메인·대상·canonical·noindex·lastmod·hreflang·허브/도구/가이드 누락 0) · `dist/robots.txt`.
7. `dist/**/*.html` canonical·robots meta·GA4 0건·소유확인 메타 0건·Google 파일 본문.

- `dist/**` 는 검증에만 쓰고 **커밋하지 않았다**.
- 로컬 pytest 는 `python3 -m pip install --user pytest` 로 설치했다(저장소 `tests/requirements-dev.txt` 외 추가 아님).

---

## 7. 남은 결정 · 한계

1. **병합·배포** — 이 작업은 병합·운영 배포를 하지 않았다. §3.1 순서로 운영자가 병합하고, 병합 후 §3.5의 스냅샷 갱신(7건)을 후속으로 처리한다.
2. **#186·#188·#189~#194 정리** — #196 병합 뒤 close/superseded 처리(따로 병합하지 않음).
3. **GA4 속성 설정·실시간 확인** — 라이브 스니펫은 켜져 있으나 속성 설정(향상된 측정 끄기·맞춤 측정기준·보관 14개월·내부 트래픽 필터)과 실시간 수신은 콘솔 로그인으로만 확인된다(§5.2).
4. **Search Console·네이버 서치어드바이저** — 소유확인 승인·사이트맵 제출·색인 상태는 콘솔 미확인. 12-15 Google 인증 파일 배포 뒤 사용자 확인 안내만 있었고 이후 확인 기록이 없다.
5. **개인정보처리방침 본문 반영** — 3언어 초안만 있고 운영 `data/pages.json` 은 미수정(§5.2).
6. **트래픽 수치 없음** — 측정값은 연결 후 콘솔에서 읽은 값만 기록하며, 이 문서에는 어떤 추정 수치도 적지 않았다.
