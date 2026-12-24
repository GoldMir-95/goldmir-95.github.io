# 114-A 후속 수정 3건 — `/feed/` 허브 배지 · 검색 로딩 스켈레톤 `results` 과소집계 · `tests/109a` 패치 검증

> 기준 `origin/source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본, 2026-12-24 16:34 KST) — 작업 중 `origin/source` 변동 없음
> 작업 브랜치 `fix/114a-feed-badges-search-skeleton-and-audit` — 코드 커밋 `abc8c78d27560f840817189573039a746628977c` + 문서 커밋 (본 문서 시점의 브랜치 head)
> 최종 head `6b40cf4dc4c2f36768b63c5e9129fd61a157df02` 로 같은 7단계 병합을 재실행해 병합 head **`6fa28f33773a617c4530d4403442e0e1ef48266e`** (tree `ec40c9e43020ddf4acbd6103ab78cf40fc908658`)에서 `build.py --clean` ✅ · `check_build.py` 0/0 ✅ · `run_js_tests.py` ✅ · `verify_images.py` 0/0 ✅ · `tests/114a` **67 passed · 0 failed · 0 skipped** ✅ · `tests/109a` 패치 전 131/1 → 패치 후 132/0 ✅ 를 다시 확인했다(§4.4).
> 변경 파일 4개 — `site/extra/feed/index.html` · `site/static/js/chrome.js` (수정 2) + `docs/114a-followup-fixes.md` · `tests/114a/test_114a_followup_fixes.py` (신규 2)
> `dist/**`·`work/` 미커밋 · 원 PR(#185~#198) 브랜치 무수정 · 병합·운영 배포 없음(1회 수행)
> 병합 검증은 detached 워크트리 `work/114a-merge-check` 에서 로컬 커밋(`--no-ff`)만 만들고 push 없이 수행한 뒤 `git worktree remove` 로 정리했다.

---

## 0. 결론 요약

1. **`/feed/` 구버전 허브 배지** — `site/extra/feed/index.html` 1147행 `원신 허브 7.2` → **7.3**, 1149행 `스타레일 허브 4.7` → **4.8** 로 수정했다(허브 페이지 본문의 현행 버전과 대조). 나머지 4종(실버 팰리스 1.0 · 명조 4.0 · 포켓몬 챔피언스 M-9 · LoL 증바람 26.24)은 이미 허브 현행 버전과 일치했다. **TFT `19.1 → 19.2` 는 PR #194(111-A)가 이미 수정**하고 #194가 #196에 포함되므로 source 기준으로 **중복 수정하지 않았다** — 전부 병합하면 배지는 7.3 · 4.8 · 19.2 가 된다.
2. **검색 로딩 스켈레톤 `results` 과소집계** — `site/static/js/chrome.js` `countResults()` 가 목록(`[data-search-results]`)의 `children.length` 를 그대로 세어, 색인 로딩 중·로드 실패 시 목록에 남는 `<li class="quick-skeleton">` 3개를 결과 3건으로 집계했다(112-A §2.3.8 ③). `[data-search-status]` 노출 또는 `.quick-skeleton` 존재 시 **-1(unknown)**, 결과는 `role="option"` 항목 수로 세도록 최소 수정(+10줄). 실제 0건(`search_no_result`, `results:0`)과 결과 N건은 그대로다.
3. **`tests/109a/test_109a_readiness.py` 241~242행** — `source` 에는 `tests/109a/` 가 **없다**(git ls-tree 0개, #190·#196에만 존재). 브리프대로 파일을 새로 만들지 않고, **정확한 unified diff**와 병합 트리에서의 실측(`131 passed · 1 failed` → 패치 후 `132 passed · 0 failed`)만 이 문서 §3에 기록했다.
4. **병합 순서·충돌** — `PR #185 → #187 → #195 → #196(+#198) → #197 → 본 PR` 순서로 `merge-tree` 3건(개별·쌍별·누적) 모두 exit 0, 단계별 `git merge --no-ff` 7단계 모두 rc 0 (**충돌 0**). 최종 병합 head `913648ca14adbaea1e12250f71d44e388a9fd320` 에서 `build.py --clean` ✅ · `check_build.py` 오류 0·경고 0 ✅ · `run_js_tests.py` ✅ · `verify_images.py` 오류 0·경고 0 ✅.
5. **병합 후 상태 주의(시맨틱 스냅샷, git 충돌 아님)** — 본 PR이 배지를 7.3·4.8로 고치면 **#195(112-A) 테스트의 스냅샷 검사 2건**(`7.2`·`4.7` 고정)이 병합 트리에서 FAIL 한다. 원 PR 무수정 원칙으로 #195 브랜치는 손대지 않았고(변경안 §4.5). **#197(113-A) 테스트 4건**은 #196 병합 시점부터의 스냅샷 불일치(본 PR과 무관).

---

## 1. `/feed/` 구버전 허브 배지 수정

### 1.1 수정 결과

| 줄(`site/extra/feed/index.html`) | 배지 | 수정 전 | 수정 후 | 대조 근거(허브 페이지, `source` 기준) |
|---|---|---|---|---|
| 1147 | 원신 허브 | `7.2` | **`7.3`** | `site/extra/genshin/index.html` 6행 `<title>원신 공략 \| 7.3 …`, 974행 `7.3 전반 기원 · 12/16~1/5` |
| 1149 | 스타레일 허브 | `4.7` | **`4.8`** | `site/extra/starrail/index.html` 6행 `<title>붕괴: 스타레일 공략 \| 4.8 개막 …`, 1000행 `4.8 개막 · 엘렌 · 아스트라 야오` |
| 1146 | 실버 팰리스 허브 | `1.0` | (그대로) | `site/extra/silver-palace/index.html` 7행 meta description `실버 팰리스(Silver Palace) 1.0 공략 허브` |
| 1148 | 명조 허브 | `4.0` | (그대로) | `site/extra/wuwa/index.html` 921행 `4.0 개막 · 전반 안나` |
| 1150 | 포켓몬 챔피언스 허브 | `M-9` | (그대로) | `site/extra/pokemon/index.html` 649행 `시즌 M-9 · 레귤 M-D 기준` |
| 1151 | LoL 증바람 허브 | `26.24` | (그대로) | `site/extra/lol/index.html` 6행 `… 리그 오브 레전드 26.24</title>`, 1591행 `패치 26.24` |
| 1152 | 롤토체스 허브 | `19.1` | **(미수정)** | `site/extra/tft/index.html` 6행 `… 현재 패치 19.2</title>` — **PR #194(111-A)가 `19.1→19.2`를 이미 수정**해 #196에 포함. source 기준 중복 수정 안 함(중복 충돌 회피). |

- `site/extra/feed/index.html` 의 바로가기 배지는 이 7개 앵커가 전부다(`grep '허브 <span>'`).
- 빌드 후 `dist/feed/index.html`(이 브랜치): 1159행 `원신 허브 <span>7.3</span>` · 1161행 `스타레일 허브 <span>4.8</span>` · 1164행 `롤토체스 허브 <span>19.1</span>`(source 기준). 전체 병합 트리에서는 1164행이 `19.2`(#194).
- 이 브랜치 diff(1144~1152행 문맥): `-원신 허브 <span>7.2</span>` → `+…7.3…`, `-스타레일 허브 <span>4.7</span>` → `+…4.8…` 2줄만 변경.

---

## 2. 검색 로딩 스켈레톤 `results` 과소집계 — 점검·수정

### 2.1 원인 (코드 근거)

- `site/static/js/search.js` 1178~1180행: 색인이 아직 없을 때(`!cache`) 첫 검색이면 `runQuery` 가 목록에 로딩 스켈레톤을 3개 넣고 `[data-search-status]` 를 보이며 empty 를 숨긴다.
  ```js
  list.innerHTML = '<li class="quick-skeleton" aria-hidden="true"></li>' +
    '<li class="quick-skeleton" aria-hidden="true"></li>' +
    '<li class="quick-skeleton" aria-hidden="true"></li>';
  ```
- `site/static/js/chrome.js` `countResults()` (수정 전): `[data-search-results]` 의 `children.length` 를 그대로 반환 → 로딩 중 **3**. 입력이 800ms 멈추면(`SEARCH_IDLE`) `trackSearch` 가 `search` 이벤트를 `results:3` 으로 기록 → **실제 0건이 결과 3건으로 집계(0건 과소집계)**. 로드 실패 때도 스켈레톤 3개가 남아 같은 현상(112-A §2.3.8 ③).
- `search.js` `render()` 는 렌더가 끝나면 `status.hidden = true`, `list.innerHTML = ""`, 무결과면 `empty.hidden = false` 로 되돌린다. 즉 **`[data-search-status]` 가 보이면 결과가 아직 확정되지 않은 상태**다.

### 2.2 수정 diff (`site/static/js/chrome.js`, +10줄)

```diff
@@ -558,6 +558,16 @@
         if (!list || !list.children) return -1;
         var empty = document.querySelector("[data-search-empty]");
         if (empty && empty.hidden === false) return 0;
+        /* 114-A: 색인 로딩·로드 실패 중에는 결과 건수를 모릅니다(-1 = unknown).
+           이때 목록에는 로딩 스켈레톤(li.quick-skeleton) 3개가 들어 있어 그대로 세면 0건이 결과 3건으로 집계됩니다. */
+        var status = document.querySelector("[data-search-status]");
+        if (status && status.hidden === false) return -1;
+        if (typeof list.querySelectorAll === "function") {
+          var skeletons = list.querySelectorAll(".quick-skeleton");
+          if (skeletons && skeletons.length) return -1;
+          var items = list.querySelectorAll('li[role="option"]');
+          if (items && typeof items.length === "number") return items.length;
+        }
         return list.children.length;
       } catch (error) { return -1; }
     }
```

- 112-A(PR #195)가 고정한 `chrome.js` 정적 토큰(`document.querySelector("[data-search-results]")` · `document.querySelector("[data-search-empty]")` · `if (!list || !list.children) return -1;` · `if (empty && empty.hidden === false) return 0;` · `return list.children.length;`)은 **그대로 유지**했다 → #195 테스트의 정적 검사와 충돌하지 않는다.
- `-1` 은 112-A §2.3.4 의 확정 기준(`results < 0` → 비율 제외 + `unknown_results_events` 별도 표기)의 **unknown** 이며, 0건(`results:0`, `search_no_result`)으로 새지 않는다.
- `typeof list.querySelectorAll === "function"` 가드 덕분에 `children.length` 만 가진 기존 목(mock)(091a·092a·`run_js_tests` 등)은 종전과 같은 값을 낸다.

### 2.3 상태별 동작

| 상태 | DOM 근거 | 수정 전 `results` | 수정 후 `results` |
|---|---|---|---|
| 색인 로딩 중 (첫 검색) | `status.hidden === false`, 목록에 `.quick-skeleton` 3개 | `3` ❌ | **`-1` (unknown)** |
| 로드 실패 | `status.hidden === false`(role=alert), `.quick-skeleton` 3개 잔존 | `3` ❌ | **`-1` (unknown)** |
| `status` 없이 스켈레톤만 남은 경우(방어) | `.quick-skeleton` ≥ 1 | `3` ❌ | **`-1`** |
| 무결과 | `empty.hidden === false`, 목록 비어 있음 | `0` ✅ | `0` ✅ |
| 결과 N건 | `li[role="option"]` N개 | `N` ✅ | `N` ✅ |
| 구형 mock(목록에 `querySelectorAll` 없음) | `children.length` | `N` | `N`(하위 호환) |

- **범위 밖(고치지 않음)**: 112-A §2.3.8 ① — `countResults()` 가 문서 전체의 **첫** `[data-search-results]`·`[data-search-status]` 를 읽어 홈 오버레이 검색이 인라인 목록을 보는 문제. 이번 브리프(스켈레톤 과소집계) 밖이라 그대로 두었다.

### 2.4 회귀 테스트 (`tests/114a/test_114a_followup_fixes.py`, 결정론)

quickjs 로 **실제 `chrome.js` + `search.js`** 를 한 컨텍스트에서 실행하고 `input`(search.js 40ms) + 문서 `input`(chrome.js 800ms) 타이머를 함께 돌려 확인한다(고정 시계·가짜 DOM, 외부 의존 0):

| 시나리오 | 확인 |
|---|---|
| 로딩 중(색인 미도착) 첫 검색 | search.js 가 스켈레톤 3개·`status` 노출·`empty` 숨김 → 기록 `results == -1`, `searches.empty == 0`, `search`. **수정 전 코드에서는 `results:3` 재현(검증함)** |
| 색인 도착 → 무결과 렌더 | 스켈레톤 제거·`empty` 표시 → 새 검색어 기록 `results == 0`, `search_no_result`, `searches.empty == 1` |
| 결과 있는 검색 | `results == list.children.length`(`role="option"` 수) |
| 로드 실패(`fetch` reject) | alert 상태·스켈레톤 3개 → 기록 `results == -1`; Enter 즉시 기록도 `-1` |
| `status` 요소 없이 스켈레톤만 | `-1` |
| 구형 mock(`children.length` 2, `querySelectorAll` 없음) | `2` 그대로 |

---

## 3. `tests/109a/test_109a_readiness.py` 241~242행 — 정확한 패치 diff

### 3.1 현황

- `source`(`4a7389f6`)에 `tests/109a/` **없음** (`git ls-tree -r --name-only origin/source | grep '^tests/109a/'` = 0). `tests/112a`·`tests/113a` 도 0.
- 이 파일은 **#190(109-A, `22b0498991116446f73907cf2c035effc127cc5b`)** 에 있고 **#196(112-B 결합본, `760823eee4851739fb18317476270c550db550c6`)** 에 포함된다 — 두 브랜치의 blob 은 동일(`6ac7c894cc78e1acf6549718156392da61a1c120`).
- 브리프대로 `source` 에 파일을 **새로 만들지 않았다**(이 브랜치에 `tests/109a` 미생성, 원 PR 브랜치 무수정).

### 3.2 241~242행 원문 (110-A 별칭 반영 전)

```python
        check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)",
              not any(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
```

- #191(110-A)의 `data/apps.json` 별칭이 `dist/assets/data/search.json` 에 세 토큰을 넣기 때문에, 두 PR이 함께 들어가면 이 검사가 반드시 FAIL 한다.

### 3.3 정확한 패치 diff (110-A 별칭 반영 후 기준 — 병합 트리 실측)

```diff
diff --git a/tests/109a/test_109a_readiness.py b/tests/109a/test_109a_readiness.py
index 6ac7c89..3ceb1ff 100644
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
 
 # ================================================================== 8. 091·092 문서 대조
 d091 = (ROOT / "docs/091-measurement.md").read_text(encoding="utf-8")
```

### 3.4 검증 (병합 트리 `913648ca…`, 7단계 병합 뒤)

| 상태 | 실행 | 결과 |
|---|---|---|
| 패치 전 | `python3 tests/109a/test_109a_readiness.py` | **131 passed · 1 failed · 0 skipped** — FAIL `dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)` 1종 |
| §3.3 diff 적용 후(검증용 임시 워크트리에서만, 커밋 안 함) | 같은 명령 | **132 passed · 0 failed · 0 skipped** |

- #190·#196·다른 원 PR 브랜치는 수정하지 않았다. 병합 뒤 실제 적용은 #190/#196 소유자가 이 diff를 반영하면 된다.

---

## 4. 병합 순서 · 충돌 검증

### 4.1 권장 병합 순서 (기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689`)

```
PR #185 → #187 → #195 → #196(+#198) → #197 → 본 PR(114-A)
```

- **#185**(107-A, 14파일) · **#187**(108-A, 1파일)은 #196에 포함되지 않았다(113-A 확인) → #196 앞에 배치.
- **#196** 은 #189~#194 누적 결합본(#194 111-A의 TFT `19.2` 포함)이고, **#198**(113-B)은 #196 위 후속(tool-pages.css/js). **#197**(113-A)은 문서·테스트만.
- 본 PR은 #194의 TFT 수정과 겹치지 않도록 `/feed/` 에서 7.3·4.8 두 줄만, `chrome.js` `countResults()` 만 손댄다.

### 4.2 대상 PR head (2026-12-25 KST, GitHub API)

| PR | 담당 | 브랜치 | HEAD | Draft |
|---|---|---|---|---|
| #185 | 107-A | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f354500c9320265d37d7b94c764c5363c` | ✅ |
| #187 | 108-A | `feat/108a-pr-check-and-coupon-refresh` | `bc110c30fbbbbee66c4cb0af1e8eef617c511247` | ✅ |
| #195 | 112-A | `feat/112a-zero-result-search-and-pr189-194-audit` | `839d169f4dd665e2ce0b6a21d15ac632351ca7cb` | ✅ |
| #196 | 112-B | `feat/112b-browser-regression` | `760823eee4851739fb18317476270c550db550c6` | ✅ |
| #198 | 113-B | `feat/113b-ui-a11y-finish` | `3e0846d622f77ed6a5de31c5e907fd0755330844` | ✅ |
| #197 | 113-A | `feat/113a-pr195-196-audit-and-migration-map` | `1d80358e77b6a779551b9af46457a852b0bd5dcd` | ✅ |
| **본 PR** | 114-A | `fix/114a-feed-badges-search-skeleton-and-audit` | (이 커밋) | ✅ |

### 4.3 `git merge-tree --write-tree` (Git 2.47.3)

- **source × 15개** — #185~#198 각각 + 본 PR: **전부 exit 0 (충돌 0)**.
- **순서 7개 쌍별**(#185·#187·#195·#196·#198·#197·본 PR, 21쌍): **전부 exit 0 (충돌 0)**.
- **본 PR × #185~#198**(14쌍): **전부 exit 0 (충돌 0)**.

### 4.4 단계별 실제 병합 — `work/114a-merge-check` (detached, `--no-ff`, 로컬 커밋만 · push 없음)

| 단계 | 병합 | merge-tree | merge | 결과 head | tree |
|---|---|---|---|---|---|
| 0 | #185 | rc 0 | rc 0 | `6b58137875b9c2b8c05ac9925cfa0eb5bee273ce` | `fe4048490f8e…` |
| 1 | #187 | rc 0 | rc 0 | `c7a89ae1d51fef358ae8c6362d3e2b46fd4edd21` | `988086e5d756…` |
| 2 | #195 | rc 0 | rc 0 | `4811815309d02614276bcf9a1bb9c9b00b2ad31b` | `3b8e57e73f24…` |
| 3 | #196 | rc 0 | rc 0 | `48a6d04afd0151c24d37b1f5aea7a8e7b845345c` | `3f31c9ddc5c5…` |
| 4 | #198 | rc 0 | rc 0 | `24540d5d64e64354910adb370e53886fac964892` | `25fe6aeb7ab8…` |
| 5 | #197 | rc 0 | rc 0 | `5a43ab37b76e3c9902de7d07f23227e8eb481125` | `8382c738929d…` |
| 6 | **본 PR(114-A)** — `abc8c78d` 기준 | rc 0 | rc 0 | **`913648ca14adbaea1e12250f71d44e388a9fd320`** | `316152c7bc66…` |
| 6′ | **본 PR(114-A)** — 최종 head `6b40cf4d` 기준 재병합 | rc 0 | rc 0 | **`6fa28f33773a617c4530d4403442e0e1ef48266e`** | `ec40c9e43020…` |

→ **7단계 연속 충돌 0**. 최종 트리 `site/extra/feed/index.html`: 1147 `원신 허브 7.3` · 1149 `스타레일 허브 4.8` · 1152 `롤토체스 허브 19.2`(#194 반영). `chrome.js` 에도 `countResults()` 수정 반영.

**병합 트리 검증 (최종 head `6fa28f33…`·직전 `913648ca…` 두 번 모두 같은 결과)**

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 오류 0 · 경고 0 (허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장) |
| `dist/feed/index.html` | 1159 `원신 허브 7.3` · 1161 `스타레일 허브 4.8` · 1164 `롤토체스 허브 19.2` ✅ |
| `tests/114a` | ✅ **67 passed · 0 failed · 0 skipped** (feed·스켈레톤 회귀·문서 검사, dist 는 빌드 후라 실제 검사) |
| `tests/109a/test_109a_readiness.py` | 131 passed · 1 failed → §3.3 패치 후 132 passed · 0 failed (§3.4) |

**병합 트리에서 다른 PR 테스트**

| 테스트 | 결과 |
|---|---|
| `tests/112b` · `tests/113b` · `tests/110a` · `tests/110b` · `tests/111a` · `tests/111b` · `tests/109b` · `tests/108b` · `tests/107b` | ✅ 통과 |
| `tests/112a/test_112a_search_and_integration.py` | **178 passed · 2 failed** — 아래 §4.5 |
| `tests/113a/test_113a_migration_map.py` | **137 passed · 4 failed** — 아래 §4.5 |

### 4.5 병합 후 시맨틱 스냅샷 불일치 (git 충돌 아님 — 기록만, 원 PR 무수정)

- **#195 `tests/112a` 2건 FAIL — 본 PR의 배지 수정이 원인**
  - FAIL `feed 바로가기 실물 줄: 1147 원신 허브 7.2 · 1149 스타레일 허브 4.7`
  - FAIL `feed 실물 확인: 1147행 원신·1149행 스타레일`
  - 원인: 112-A 스냅샷(`docs/112a-search-metrics-and-pr189-194-audit.md` `<!-- 112A-INTEG -->` → `followups[].current_version` `7.2`/`4.7`, 테스트 657~659행 `7.2`·`4.7` 문자열 고정)이 **미수정 상태를 기록**한 것이다. 본 PR이 7.3·4.8로 고치면 병합본에서 필연적으로 FAIL.
  - **갱신안(후속, #195 병합 뒤)**: `docs/…112a….md` `followups[0].current_version` `"7.2"` → `"7.3"`, `followups[1].current_version` `"4.7"` → `"4.8"`, 테스트 657행 `1147 원신 허브 7.3 · 1149 스타레일 허브 4.8`, 659행 `"7.2"` → `"7.3"`, `"4.7"` → `"4.8"`. (source 에 없는 파일이라 이 브랜치에서 수정하지 않았다.)
- **#197 `tests/113a` 4건 FAIL — 본 PR과 무관, #196 병합 시점부터의 스냅샷 불일치**
  - FAIL `dist: search.json 399항목 · build_id 2f70ea7b0e` / `MIGRATION: 문서 JSON == 실측 완전 일치 diff=search_build_id,i18n_strings,localstorage_key_literals` / `저장소: i18n … 731키` / `저장소: localStorage 키 리터럴 78`
  - 113-A 문서는 `source` 스냅샷(i18n 731키 · localStorage 78 · build_id `2f70ea7b0e`)을 고정했고, 전체 병합 트리 실측은 i18n **739**키 · localStorage **79**(#196의 `nexa:recent-tools:v1`) · build_id **`651822e098`**(#185/#187/#198 반영). 113-A 문서 자체도 `merged_i18n_strings: 739` · `merged_search_build_id: "b3cd426ae4"`(195+196만)를 별도 기록만 했다.
  - 갱신은 #197(#113-A) 병합 뒤 후속이다.

---

## 5. 이 브랜치 검증 (기준 `source` `4a7389f6` + 커밋 `abc8c78d`·이 문서)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (34개 `[js]` 항목) |
| `python3 tests/verify_images.py` | ✅ 오류 0 · 경고 0 (허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장) |
| `python3 tests/114a/test_114a_followup_fixes.py` | ✅ 통과 — 배지·스켈레톤(실제 스크립트 실행)·문서 검사 |
| 관련 기존 회귀: `tests/091a/test_ga4_runtime_091a.py` · `tests/091a/test_measurement_091a.py` · `tests/092a/test_privacy_consent_092a.py` · `tests/104a/test_104a.py` | ✅ 59/0 · 49/0 · 31/0 · OK |
| `dist/**` | 빌드 산출물은 검증에만 쓰고 **커밋하지 않음**(`git checkout -- dist && git clean -fd dist`) |
| `work/114a-merge-check` | 검증 후 `git worktree remove` 정리 |

- 수정 전 `chrome.js` 로 돌려 114-A 테스트를 실행하면 로딩 중 `results:3`·로드 실패 `results:3` 이 그대로 FAIL 로 재현됨을 확인했다(테스트가 버그를 실제로 잡는다).

---

## 6. 파일 요약

| 파일 | 변경 |
|---|---|
| `site/extra/feed/index.html` | 1147행 `원신 허브 7.3`, 1149행 `스타레일 허브 4.8` (2줄) |
| `site/static/js/chrome.js` | `countResults()` 에 `[data-search-status]`·`.quick-skeleton` 의견 반영 → loading/실패 시 `-1`, 결과는 `li[role="option"]` 수 (+10줄) |
| `docs/114a-followup-fixes.md` | 신규 — 이 문서 |
| `tests/114a/test_114a_followup_fixes.py` | 신규 — 결정론 회귀 테스트(quickjs 로 search.js + chrome.js 실행) |
