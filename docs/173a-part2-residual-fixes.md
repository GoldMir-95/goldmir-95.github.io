# 173-A 보완 — `/api/events/pageview` device_class 화이트리스트 · 결합 트리 잔여 테스트 정합 diff

- 작업: NEXA `173-A 보완` · GitHub Issue #32 · **Draft PR** (base `source`, 기준 `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`)
- 브랜치: `feat/173a-pageview-device-class-and-residuals`
- 상태: **Draft — 병합·운영 배포·PR close 없음.** PR #306/#305/#291 은 건드리지 않았다 — 그 브랜치 파일은
  `tests/173a_part2/patches/*.patch` 와 이 문서의 diff 로만 제안한다. 패치 적용은 각 PR 소유자 검토 · **사용자 승인 후**에만 한다.
- 배경: PR #316(`feat/173a-analytics-dimensions-006`, HEAD `aeb02ccc1134d388b2de8efbb7da7215a7296371`)이 이미
  `006_analytics_dimensions.sql` · `/api/events/search` `game_slug` · `analytics.ts`/`types.ts` 의 `device_class`
  통로 · `tests/149a` 호환을 끝냈다. 이 보완은 그 파일들과 겹치지 않는다(중복 0).

## 0. 산출물

| 파일 | 내용 |
|---|---|
| `nextjs-app/src/app/api/events/pageview/route.ts` | **[P0 신규]** `POST /api/events/pageview` — `device_class` 4값(`mobile`·`tablet`·`desktop`·`unknown`) 화이트리스트 + 서버 UA 분류. UA 원문·IP 저장 0. (부록 A) |
| `tests/173a_part2/test_173a_part2_pageview_route.py` | 정적 계약 + Node 22 런타임 하네스(90 checks) + #316 병합 판본 `insertPageView` 검증 |
| `tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch` | PR #306 `scripts/test_disaster_recovery.py` 패치 (§1) |
| `tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch` | PR #305 `tests/166a/test_166a_ops_health_digest.py` 패치 (§2) |
| `tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch` | PR #291 `tests/158a/test_158a_lol_solo_and_gate.py` 패치 (§3) |
| `tests/173a_part2/patches/173a_316_node_harness_307_imports.patch` | PR #316 `tests/173a/test_173a_analytics_dimensions.py` 패치 — `#307` 병합 판본 route import (§3-2) |
| `tests/173a_part2/test_173a_part2_residual_patches.py` | 패치 4종 정적·ref 적용·문서 정합 회귀 테스트 |
| `tests/173a_part2/verify_residual_fixes.py` | 패치 검증 CLI — `--check-refs` · `--combined-tree <스크래치 워크트리> --run-tests` |
| `docs/173a-part2-residual-fixes.md` | 이 문서 — 원인 · 정확한 diff · 검증법 · 실측 결과 |

무수정: PR #306/#305/#291/#316 브랜치(원격 그대로) · `tests/169a/**` · `tests/166a/**` · `tests/158a/**` · `tests/149a/**` ·
`tests/173a/**` · `nextjs-app/src/lib/**` · `nextjs-app/supabase/**` · `site/**` · `data/**` · `scripts/**` ·
`overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`.

> **왜 `nextjs-app/src/lib/analytics.ts`·`types.ts` 를 안 고치나** — PR #316 이 이미 `PageViewInput.device_class` 와
> `insertPageView` 의 `device_class: normalizeDeviceClass(input.device_class)` 를 넣는다. 이 PR 의 라우트는
> `type PageViewPayload = PageViewInput & { device_class?: DeviceClassValue | null }` 교집합 타입으로 넘겨서
> **source 단독에서도, #316 병합 트리에서도** 같은 코드로 동작한다(tsc 오류 0 · 양쪽 실측).

---

## 1. PR #306 (169-A) — `tests/169a` 4 failed → 0 (`#307` 병합 뒤 202 응답 헤더 `headers: okHeaders`)

- PR #306 브랜치 `feat/169a-disaster-recovery-and-master-runbook` HEAD `be637214d3d1c6f3fae784c8060a23a24532914d`
- 대상 파일: **`scripts/test_disaster_recovery.py`** (PR #306 신규 파일). `tests/169a/test_169a_disaster_recovery.py` 는 수정 불필요.
- **증상 (결합 트리: `#307` 168-A 병합 후)** — `pytest tests/169a` → **4 failed · 14 passed**
  - `TestCliContract::test_cli_exit_zero_and_stdout_is_pure_json`
  - `TestCliContract::test_json_reports_4_of_4_pass`
  - `TestCliContract::test_text_report_lists_all_scenarios`
  - `TestScenarioFacts::test_run_scenarios_report_is_all_pass`
- **원인** — `scripts/test_disaster_recovery.py` 시나리오 ②(`supabase_500_search_fallback`)가
  `nextjs-app/src/app/api/events/search/route.ts` 의 202 응답 줄을 **글자 그대로**
  `return NextResponse.json(response, { status: 202, headers: NO_STORE });` 로 검사한다(check 1/19).
  PR #307(`feat/168a-api-ratelimit-zero-cluster-manifest`, HEAD `ae9fef3fdbb4d9a22ea9c8ba16855baedba84198`)이
  같은 줄을 레이트리밋·보안 헤더를 실은 `headers: okHeaders` 로 바꿔(`const okHeaders = withSecurityHeaders({ ...NO_STORE, ...limit.headers });`)
  이 체크가 실패 → 시나리오 ② `checks_failed 1` → 스크립트 **3/4 PASS · exit 1** → CLI 계약 테스트 3건 +
  `test_run_scenarios_report_is_all_pass` 1건 = **4 failed**.
  (`#316` 173-A 의 `game_slug` 변경은 이 체크들과 충돌하지 않는다 — 19개 체크 중 18개는 그대로 통과.)
  코드 결함 0 — 라우트는 여전히 202 로 응답한다. 169-A 파일은 다른 PR 이라 고치지 않고 패치로 제안한다.
- **패치** — `tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch`
  (적용 대상: PR #306 브랜치 또는 결합 트리. `NO_STORE`·`okHeaders` 두 판본만 허용하고 다른 헤더 이름은 열지 않는다.)

```diff
--- a/scripts/test_disaster_recovery.py
+++ b/scripts/test_disaster_recovery.py
@@ -366,8 +366,13 @@
             "검색 이벤트 라우트가 Supabase 클라이언트를 직접 만들지 않음", "직접 호출 0건")
     c.check("stored: record.stored" in route and "storage: record.storage" in route,
             "응답이 record.{stored,storage} 를 그대로 반영", "stored/storage 매핑")
-    c.check("return NextResponse.json(response, { status: 202, headers: NO_STORE });" in route,
-            "정상·저장 실패 모두 202 로 응답", "status: 202")
+    # 168-A(#307) 병합 뒤 202 응답 줄은 `headers: okHeaders`(보안 헤더 + 레이트리밋 헤더)로 바뀐다.
+    # #169 단독 판본(NO_STORE)과 결합 트리 판본(okHeaders) 어느 쪽이든 202 응답이면 통과한다(173-A 보완).
+    ok_202 = (
+        "return NextResponse.json(response, { status: 202, headers: NO_STORE });" in route
+        or "return NextResponse.json(response, { status: 202, headers: okHeaders });" in route
+    )
+    c.check(ok_202, "정상·저장 실패 모두 202 로 응답", "status: 202")
     c.check(route.count("fail(500") == 1,
             "5xx 경로는 예상 밖 외부 예외 1곳뿐(Supabase 장애는 500 아님)", f"fail(500)={route.count('fail(500')}")
```

- **검증법**
  ```bash
  # PR #306 브랜치 head 단독
  git worktree add --detach /tmp/wt306 origin/feat/169a-disaster-recovery-and-master-runbook
  cd /tmp/wt306 && python3 -m pytest tests/169a -q                      # 패치 전 18 passed
  git apply <repo>/tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch
  python3 -m pytest tests/169a -q                                       # 패치 후 18 passed
  python3 scripts/test_disaster_recovery.py --json                      # 4/4 PASS

  # 결합 트리(§4)
  cd <결합 트리> && git apply <repo>/tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch
  python3 -m pytest tests/169a -q                                       # 패치 전 4 failed → 패치 후 18 passed
  ```
- **실측** — 결합 트리 패치 전 `4 failed · 14 passed`(시나리오 ② `FAIL: 정상·저장 실패 모두 202 로 응답 | status: 202`,
  `3/4 PASS · exit 1`) → 패치 후 **18 passed** · `test_disaster_recovery.py --json` **4/4 PASS**.
  PR #306 브랜치 head 단독: 패치 전 18 passed → 패치 후 18 passed.

---

## 2. PR #305 (166-A) — `tests/166a` 2 failed → 0 (결합 트리 번들 크기 `<51,200B` 하드코딩)

- PR #305 브랜치 `feat/166a-tft-buildup-i18n-ops-digest` HEAD `90e69afc0ee83a47060ce41a237f033f816908b1`
- 대상 파일: **`tests/166a/test_166a_ops_health_digest.py`** (2곳)
- **증상 (결합 트리: `#291` 158-A · `#294` · `#300` · `#305` 병합 후)** — `pytest tests/166a` → **2 failed · 32 passed**
  - `test_overlay_sizes_all_under_50kb` — `assert {r["slug"]: r["raw_bytes"] ...} == {"tft": 36007, "lol": 37687, "silver-palace": 31536}`
  - `test_markdown_is_single_digest_with_four_sections` — `assert "| tft | 33,889 B | 36,007 B | 9,342 B | ✅ OK |" in md`
- **원인** — PR #291(158-A)이 `overlay-app/api/generated/{tft,lol,silver-palace}.json` 을 재생성해 저장 번들이
  **35,944 / 37,557 / 31,536 B**(gzip 9,306 / 8,235 / 10,556)가 됐고, 결합 트리에서 `build_overlay_bundle.py --check` OK ·
  `ops_health_digest.check_overlay()` 실측도 같은 값이다(전부 `< 51,200 B`). #305(166-A) 테스트는 병합 전 기준선
  (재계산 `36,007 / 37,687 / 31,536` · 저장 tft `33,889` · gzip tft `9,342` — 154-A/163-A 실측)을 하드코딩해
  **결합 트리에서만** 실패한다. 안전 한도(`51,200 B`)와 무관한 숫자 불일치다.
- **패치** — `tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch`
  (정확한 두 실측값 집합만 허용 — `tests/149a_meta` 의 `{"2026-12-15", "2026-12-26"}` 이중 허용과 같은 방식.
  #305 단독 판본과 결합 트리 판본 둘 다 통과한다.)

```diff
--- a/tests/166a/test_166a_ops_health_digest.py
+++ b/tests/166a/test_166a_ops_health_digest.py
@@ -108,8 +108,12 @@
         assert r["status"] == "OK"
         assert r["raw_bytes"] < 51200 and r["gzip_bytes"] < 51200
         assert r["stored_bytes"] is not None and r["stored_bytes"] < 51200
-    # 154-A · 163-A 실측값과 같은 크기(tft 36,007 · lol 37,687 · silver-palace 31,536)
-    assert {r["slug"]: r["raw_bytes"] for r in res["rows"]} == {"tft": 36007, "lol": 37687, "silver-palace": 31536}
+    # 154-A · 163-A 실측값(tft 36,007 · lol 37,687 · silver-palace 31,536) 또는
+    # 158-A(#291) 재생성 뒤 결합 트리 실측값(tft 35,944 · lol 37,557 · silver-palace 31,536) — 둘 다 허용(173-A 보완).
+    assert {r["slug"]: r["raw_bytes"] for r in res["rows"]} in (
+        {"tft": 36007, "lol": 37687, "silver-palace": 31536},
+        {"tft": 35944, "lol": 37557, "silver-palace": 31536},
+    )
 
 
 def test_overlay_limit_exceeded_is_fail(mod):
@@ -164,7 +168,11 @@
     assert "종합 ✅ OK" in md
     assert "| TFT (`tft`) | 2026-12-26 | 1일 | ✅ OK |" in md
     assert "472 URL" in md and "깨진 링크 0" in md
-    assert "| tft | 33,889 B | 36,007 B | 9,342 B | ✅ OK |" in md
+    # 154-A/163-A 기준(tft 36,007 B) · 158-A(#291) 재생성 결합 트리 기준(tft 35,944 B) 둘 다 허용(173-A 보완).
+    assert (
+        "| tft | 33,889 B | 36,007 B | 9,342 B | ✅ OK |" in md
+        or "| tft | 35,944 B | 35,944 B | 9,306 B | ✅ OK |" in md
+    )
     assert "키 822 · 언어 ko/en/zh-Hant · 셀 2466/2466 · 문제 0건" in md
     # 한 다이제스트에 모든 점검이 들어간다
     assert md.count("# NEXA 주간 운영 헬스 다이제스트") == 1
```

- **검증법**
  ```bash
  git worktree add --detach /tmp/wt305 origin/feat/166a-tft-buildup-i18n-ops-digest
  cd /tmp/wt305 && python3 -m pytest tests/166a -q                      # 패치 전 34 passed
  git apply <repo>/tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch
  python3 -m pytest tests/166a -q                                       # 패치 후 34 passed

  cd <결합 트리> && python3 - <<'EOF'                                   # 실측값 확인
  import importlib.util, json
  spec = importlib.util.spec_from_file_location("ohd", "scripts/ops_health_digest.py")
  m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
  print(json.dumps(m.check_overlay()["rows"], ensure_ascii=False))
  EOF
  # → raw_bytes/stored_bytes tft 35944 · lol 37557 · silver-palace 31536 / gzip 9306 · 8235 · 10556 (모두 < 51,200)
  git apply <repo>/tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch
  python3 -m pytest tests/166a -q                                       # 패치 전 2 failed → 패치 후 34 passed
  ```
- **실측** — 결합 트리 패치 전 `2 failed · 32 passed` → 패치 후 **34 passed**.
  PR #305 브랜치 head 단독: 패치 전 34 passed → 패치 후 34 passed.

---

## 3. PR #291 (158-A) — `tests/158a` 1 failed → 0 (`lol_baseline_state` 환경 호환)

- PR #291 브랜치 `feat/158a-bundle-gate-lol-solo-cleanup` HEAD `5a8a343cdd58c78adab07d42839907fbfd09c124`
- 대상 파일: **`tests/158a/test_158a_lol_solo_and_gate.py`** (1곳)
- **증상 (결합 트리: `#294` 160-A 병합 후)** — `pytest tests/158a` → **1 failed · 12 passed**
  - `test_regression_three_suites_env_compat_markers` — `assert "def lol_baseline_state" in t149`
- **원인** — `tests/149a_meta/test_149a_meta_deltas.py` 는 `#291`(158-A)과 `#294`(160-A)가 둘 다 고치는 파일이다.
  170-A 런북 §3-2 대로 `#294` 판본(`--theirs`)을 채택하면 `#291` 이 넣은 `def lol_baseline_state(lol, root)` 헬퍼가 사라지고,
  `#294` 판본은 같은 기준선 분기를 `def recorded_previous(deltas, game)` + `PINNED_TFT_AS_OF` 로 한다.
  `tests/158a` 의 환경 호환 마커 테스트는 `def lol_baseline_state` 만 요구해 실패한다
  (`tests/149a_meta` 자체는 결합 트리에서 통과 — 마커만의 불일치). 마지막 `data_checked` 이중 허용 단언은
  `#294` 판본의 `{"2026-12-15", "2026-12-26"}` 로 이미 통과한다.
- **패치** — `tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch`
  (`#291` 판본이면 `lol_baseline_state` 마커를 그대로 요구, `#294` 병합 판본이면 `recorded_previous`·`PINNED_TFT_AS_OF` 를 요구.
  어느 판본에서도 통과한다.)

```diff
--- a/tests/158a/test_158a_lol_solo_and_gate.py
+++ b/tests/158a/test_158a_lol_solo_and_gate.py
@@ -297,9 +297,13 @@
     t147 = (ROOT / "tests" / "147a" / "test_147a_ananta_and_api6.py").read_text(encoding="utf-8")
     assert "ananta_hub_i18n_present" in t147 and "ANANTA_HUB_I18N_KEYS" in t147
     t149 = (ROOT / "tests" / "149a_meta" / "test_149a_meta_deltas.py").read_text(encoding="utf-8")
-    assert "def lol_baseline_state" in t149
-    for token in ("lol_baseline_state",):
-        assert token in t149
+    # #291(158-A) 판본은 `lol_baseline_state`, #294(160-A) 병합 판본은 `recorded_previous`·`PINNED_TFT_AS_OF` 로
+    # LoL 기준선 상태를 분기한다 — 결합 트리 호환(173-A 보완): 두 판본 중 하나의 마커가 있으면 통과.
+    if "def lol_baseline_state" in t149:
+        for token in ("lol_baseline_state",):
+            assert token in t149
+    else:
+        assert "def recorded_previous(" in t149 and "PINNED_TFT_AS_OF" in t149
     # 149a_meta: data_checked 는 source 기준일/최신 기준일 두 값 모두 허용(patch·ddragon 버전 일치는 유지)
     assert '"2026-12-15", "2026-12-26"' in t149 or "{'2026-12-15', '2026-12-26'}" in t149 or \
            '{"2026-12-15", "2026-12-26"}' in t149
```

- **검증법**
  ```bash
  git worktree add --detach /tmp/wt291 origin/feat/158a-bundle-gate-lol-solo-cleanup
  cd /tmp/wt291 && python3 -m pytest tests/158a -q                      # 패치 전 13 passed
  git apply <repo>/tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch
  python3 -m pytest tests/158a -q                                       # 패치 후 13 passed

  cd <결합 트리> && grep -c "def lol_baseline_state" tests/149a_meta/test_149a_meta_deltas.py   # 0 (#294 판본)
  grep -c "def recorded_previous" tests/149a_meta/test_149a_meta_deltas.py                     # 1
  git apply <repo>/tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch
  python3 -m pytest tests/158a -q                                       # 패치 전 1 failed → 패치 후 13 passed
  ```
- **실측** — 결합 트리 패치 전 `1 failed · 12 passed` → 패치 후 **13 passed**.
  PR #291 브랜치 head 단독: 패치 전 13 passed → 패치 후 13 passed.

---

## 3-2. PR #316 (173-A) — `tests/173a` 1 failed → 0 (`#307` 병합 판본 `route.ts` 추가 import)

- PR #316 브랜치 `feat/173a-analytics-dimensions-006` HEAD `aeb02ccc1134d388b2de8efbb7da7215a7296371`
- 대상 파일: **`tests/173a/test_173a_analytics_dimensions.py`** (Node 22 런타임 하네스) — 170-A §7-5 잔여 13건 표에는 없고,
  170-A 결합 뒤 새로 열린 **#316 × #307** 결합에서 나온 잔여다(173-A 자신의 테스트).
- **증상 (결합 트리: `#307` 168-A 병합 후)** — `pytest tests/173a` → **1 failed · 27 passed**
  - `NodeRuntimeHarnessTests::test_route_game_slug_runtime` — `ERR_MODULE_NOT_FOUND: Cannot find package '@/lib' imported from /tmp/.../route.ts`
- **원인** — `tests/173a` 의 Node 하네스는 `events/search/route.ts` 를 임시 디렉터리로 복사하며
  `next/server` · `@/lib/analytics` · `@/lib/search` import 를 스텁으로 바꿔 끼운다. `#307` 병합 판본 `route.ts` 는
  `@/lib/cache-headers`(`withSecurityHeaders`) · `@/lib/rate-limit`(`enforceRateLimit`) 도 import 해서 하네스가 모듈을 못 찾고 죽는다.
  라우트 코드 결함 0(실제 앱에는 두 모듈이 있다).
- **패치** — `tests/173a_part2/patches/173a_316_node_harness_307_imports.patch`
  (하네스가 그 두 import 도 통과 스텁으로 돌린다 — `withSecurityHeaders` 는 헤더 그대로, `enforceRateLimit` 는 `allowed: true`.
  `#307` 이 없는 #316 단독 판본에서는 그 import 자체가 없어 `replace` 가 no-op — 그대로 통과한다.)

```diff
--- a/tests/173a/test_173a_analytics_dimensions.py
+++ b/tests/173a/test_173a_analytics_dimensions.py
@@ -492,6 +492,15 @@
 }
 """
 
+# 168-A(#307) 병합 판본 route.ts 는 보안 헤더·레이트리밋 모듈도 import 한다 — 하네스용 통과 스텁(173-A 보완).
+CACHE_HEADERS_STUB = """export function withSecurityHeaders(headers: Record<string, string>) { return headers; }
+"""
+
+RATE_LIMIT_STUB = """export function enforceRateLimit(_request: Request, _policy: string) {
+  return { allowed: true, headers: {} as Record<string, string> };
+}
+"""
+
 ANALYTICS_STUB = """export const calls: Array<Record<string, unknown>> = [];
 export async function recordSearchEvent(input: Record<string, unknown>) {
   calls.push(input);
@@ -681,12 +690,19 @@
         rewritten = route_src.replace('from "next/server"', 'from "./next-server-stub.ts"')
         rewritten = rewritten.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
         rewritten = rewritten.replace('from "@/lib/search"', 'from "./search.ts"')
+        # 168-A(#307) 병합 판본 route.ts 의 추가 import 도 하네스 스텁으로 돌린다(173-A 보완).
+        rewritten = rewritten.replace('from "@/lib/cache-headers"', 'from "./cache-headers-stub.ts"')
+        rewritten = rewritten.replace('from "@/lib/rate-limit"', 'from "./rate-limit-stub.ts"')
         self.assertNotIn('"@/lib/analytics"', rewritten)
         self.assertNotIn('"next/server"', rewritten)
+        self.assertNotIn('"@/lib/cache-headers"', rewritten)
+        self.assertNotIn('"@/lib/rate-limit"', rewritten)
         with tempfile.TemporaryDirectory() as td:
             tmp = pathlib.Path(td)
             (tmp / "route.ts").write_text(rewritten, encoding="utf-8")
             (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
+            (tmp / "cache-headers-stub.ts").write_text(CACHE_HEADERS_STUB, encoding="utf-8")
+            (tmp / "rate-limit-stub.ts").write_text(RATE_LIMIT_STUB, encoding="utf-8")
             (tmp / "analytics-stub.ts").write_text(ANALYTICS_STUB, encoding="utf-8")
             (tmp / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
             (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
```

- **검증법**
  ```bash
  git worktree add --detach /tmp/wt316 origin/feat/173a-analytics-dimensions-006
  cd /tmp/wt316 && python3 -m pytest tests/173a -q                      # 패치 전 28 passed (316 단독)
  git apply <repo>/tests/173a_part2/patches/173a_316_node_harness_307_imports.patch
  python3 -m pytest tests/173a -q                                       # 패치 후 28 passed

  cd <결합 트리> && python3 -m pytest tests/173a -q                     # 패치 전 1 failed → 패치 후 28 passed
  ```
- **실측** — 결합 트리 패치 전 `1 failed · 27 passed` → 패치 후 **28 passed**.
  PR #316 브랜치 head 단독: 패치 전 28 passed → 패치 후 28 passed.

---

## 4. 검증 방법 — 결합 트리 재현 + `verify_residual_fixes.py`

### 4-1. 결합 트리(로컬 스크래치 전용 · 원격 무변경)

170-A 런북 `docs/170a-master-release-runbook-final.md` §4-1 순서 그대로 `origin/source`(`d6fb7c82`)에
**C군 26건 + 170-A(#313) + 173-A(#316)** 을 `git merge --no-ff` 로 결합한다:

`288 → 287 → 289 → 290 → 291 → 292 → 294 → 296 → 297 → 295 → 299 → 300 → 302 → 303 → 305 → 309 → 307 → 308 → 304 → 306 → 293 → 298 → 301 → 310 → 311 → 312 → 313 → 316`

- 충돌 해소(170-A §3 그대로): `#287` `tool-pages.css` `--ours` + 2줄 append · `#294`(`tests/149a_meta` · `docs/159a-auto-sync-meta.workflow.yml`) `--theirs` ·
  `#299`/`#302` doc `--theirs` · `#302` `scripts/build.py` 두 블록 유지 · `#303`·`#305` `validate_account_optimizer.py`/`data/tft/meta.json` `--theirs` ·
  `#309` CSS 2파일 둘 다 유지 · `#313` `tests/113a` `--theirs` · `#316` `events/search/route.ts` **`#307` 보안 헤더 + `#316` `game_slug` 합집합**
  (헤더 주석·import 6종 모두 유지: `withSecurityHeaders`·`enforceRateLimit`·`containsPii, sanitizeQuery`).
- 이 세션 실측 결합 HEAD: `2a5b4648d44041de886877c41f1cbdc67342c87f` (로컬 브랜치 `sim/173a-combined`, push 안 함) + 이 PR 병합.
- 결합 트리 실패 재현(패치 전): `tests/169a` 4 failed · `tests/166a` 2 failed · `tests/158a` 1 failed · `tests/173a` 1 failed — 170-A §7-5 의 잔여 + #316×#307 결합 1건.

### 4-2. 검증 스크립트

```bash
python3 tests/173a_part2/verify_residual_fixes.py --check-refs
#  - 패치 4종 정적 검사(unified diff 헤더·hunk·필수 토큰)
#  - origin/<브랜치> ref 가 있으면: 그 판본에 git apply --check → 적용 → compile() → 패치 결과 토큰 확인
#    (ref 가 없는 CI 얕은 체크아웃에서는 skip 으로 통과)

python3 tests/173a_part2/verify_residual_fixes.py --combined-tree <결합 트리 워크트리> --run-tests
#  - 결합 트리에 패치 4종 적용 → pytest tests/169a tests/166a tests/158a tests/173a 각각 실행 → git checkout -- 4파일 원상복구
#  - 대상 파일에 이미 변경이 있으면 덮지 않고 중단한다

python3 -m pytest tests/173a_part2/ -q        # 패치·문서 정합 회귀 테스트 + 페이지뷰 라우트 테스트
```

`--json` 을 붙이면 결과를 JSON 하나로 출력한다. 종료 코드 0 = 전부 통과(또는 ref 부재로 skip).

---

## 5. 실측 결과 (2026-12-27 KST · 로컬)

| 단계 | tests/169a | tests/166a | tests/158a | tests/173a | 합계 |
|---|---|---|---|---|---|
| 결합 트리 — 패치 전 | 4 failed · 14 passed | 2 failed · 32 passed | 1 failed · 12 passed | 1 failed · 27 passed | 8 failed |
| 결합 트리 — 패치 후 | **18 passed** | **34 passed** | **13 passed** | **28 passed** | **93 passed** (`pytest tests/169a tests/166a tests/158a tests/173a -q` → `93 passed in 5.04s`) |
| PR #306 / #305 / #291 / #316 각 브랜치 head 단독 (패치 전 → 후) | 18 → 18 passed | 34 → 34 passed | 13 → 13 passed | 28 → 28 passed | 이중 허용·no-op 이라 단독 판본도 그대로 통과 |

- 결합 트리 오버레이 번들 실측(`scripts/ops_health_digest.py check_overlay()` · `build_overlay_bundle.py --check`):

| 게임 | raw = stored (B) | gzip (B) | `#305` 하드코딩 값 (재계산 · 저장 · gzip) |
|---|---|---|---|
| tft | 35,944 | 9,306 | 36,007 · 33,889 · 9,342 |
| lol | 37,557 | 8,235 | 37,687 |
| silver-palace | 31,536 | 10,556 | 31,536 |

  전부 `< 51,200 B` — 한도 초과 아님.
- 169-A 시나리오 ②: 패치 전 `supabase_500_search_fallback FAIL · checks_failed 1 — "정상·저장 실패 모두 202 로 응답 | status: 202"`
  (`total 4 passed 3 failed 1`) → 패치 후 **4/4 PASS** · 체크 47/47.
- `verify_residual_fixes.py --check-refs`: 4/4 패치 정적 OK + 4개 브랜치 ref 판본에 적용·컴파일 OK (로컬).
- `verify_residual_fixes.py --combined-tree <결합 트리> --run-tests`: applied `169a·166a·158a·173a` → suites rc=0 → restored `true`.
- 이 보완(페이지뷰 라우트) 검증: 부록 B.

---

## 6. 범위 밖 결합 트리 잔여 (건드리지 않음)

170-A 런북 §7-5 의 결합 트리 잔여 13건 중 위 **7건**(169a 4 · 166a 2 · 158a 1) + **#316 × #307 결합에서 새로 나온 잔여 1건**(`tests/173a` 1) = **8건** 이 이 보완의 대상이다.
나머지 6건은 그대로 두었다(다른 PR 소유 · 이 보완의 허용 영역 밖):

| 스위트 | 실패 | 원인 (170-A §7-5) | 처리 |
|---|---|---|---|
| `tests/164a` | 2 (`test_meta_deltas_reflected_in_summary` · `Test147aEnvironmentCompat::test_147a_suite_passes_in_current_tree`) | LoL `baseline_required is True` 고정(§7-2 `build_patch_digest.py --write` 재생성 후 false) · `tests/147a` 기준선 실패 전파 | 범위 밖 — 미수정 |
| `tests/147a` | 1 (`test_guard_blocks_pr266_minimal_page_chrome_contract`) | source 단독 기준선 결함(임시 i18n → `ananta_hub_i18n_present()` 실제 파일 읽기 불일치) | 범위 밖 — 미수정 |
| `tests/162b` · `tests/163b` | 3 | 이 환경의 `node` 부재(`FileNotFoundError: 'node'`) — CI(Node 22)에서는 실행 | 환경 사유 — 미수정 |

---

## 부록 A. `/api/events/pageview` — `device_class` 4값 화이트리스트 (이 PR 신규)

`nextjs-app/src/app/api/events/pageview/route.ts` — source 에 없어서 생성했다. 149-A `/api/events/search` 와 같은
Route Handler 계약(`force-dynamic` · `nodejs` · 404/405 · 400/413 · 202 안전 폴백 · `Cache-Control: no-store`)을 따른다.

| 입력 | 처리 | 저장 |
|---|---|---|
| `device_class` ∈ `mobile`·`tablet`·`desktop`·`unknown` | 그대로 | 그 4값 |
| `device_class` 미전달 · `null` · 숫자/불리언/배열/객체 · 4값 밖 문자열(`bot`·`Mobile`·` tablet ` · UA 원문 등) | 서버에서 `User-Agent` 헤더를 4값으로 분류 | 분류값, 못 하면 `unknown` |
| UA 헤더도 없음 | — | `unknown` |

- **UA 분류(서버에서만)** — `ipad`·`tablet`·`playbook`·`silk`·`kindle`·`nexus 7/9/10`·`sm-t###`·`lenovo tab`·`gt-p###`·`touchpad` → `tablet`;
  `android` 인데 `mobi` 없음 → `tablet`; `macintosh`+`mobile`(iPadOS 데스크톱 모드 UA) → `tablet`;
  `mobi`·`iphone`·`ipod`·`android`·`windows phone`·`blackberry`·`bb10`·`opera mini`·`iemobile`·`webos`·`phone` → `mobile`;
  `windows nt`·`windows 9`·`macintosh`·`mac os x`·`x11`·`cros`·`linux`·`freebsd`·`openbsd` → `desktop`; 그 밖(`Googlebot`·`curl`·빈 값 등) → `unknown`.
- **UA 원문·IP 절대 미저장** — 라우트가 `request.headers.get("user-agent")` 를 읽는 곳은 `readDeviceClass(...)` 인자 한 곳뿐이고,
  UA 문자열은 `classifyUserAgent` 안에서만 쓰고 버린다. 기록 행(`pageView`)의 키는
  `browser_id · path · referrer_host · utm_source · utm_medium · utm_campaign · lang · is_test · device_class` 9개뿐이다(화이트리스트).
  `x-forwarded-for`·`x-real-ip`·`cf-connecting-ip`·`true-client-ip`·`x-client-ip`·`forwarded` 헤더는 읽지 않는다. 응답에는 `device_class` 4값만 싣는다.
- **`path`** — trim → `?`/`#` 뒤 제거 → 소문자 → `/` 시작 · 1~200자 · 공백 금지(`^/[^\s]*$`, 001 `page_views_path_format`).
  형식 위반·빈 값이면 202 `stored:false · storage:"skipped"`.
  **PII**(`search.ts` 의 `containsPii` 12종 재사용)가 `path` 에 있으면 **저장하지 않고** `pii_blocked:true · storage:"skipped"` (202).
- **`referrer_host`** — 호스트만 남김(스킴·경로·쿼리·포트 제거 · 소문자 · 1~253자 · `^[a-z0-9.-]+$`) ·
  운영 도메인(`goldmir-95.github.io`)은 `internal` 로 정규화 · 형식 위반·PII 는 `null`.
- **`utm_source`·`utm_medium`·`utm_campaign`** — 소문자 · 1~100자 · `^[a-z0-9._~-]+$` · PII 는 `null`.
- **`lang`** — `ko`·`en`·`zh-Hant` 밖이면 `ko` · **`is_test`** — `=== true` 만 true.
- **`browser_id`** — UUID 필수(없으면 `session_id` 별칭). 불량이면 202 skipped.
- **`#316` 합류** — `import { recordPageView } from "@/lib/analytics"` 그대로, 인자는
  `type PageViewPayload = PageViewInput & { device_class?: DeviceClassValue | null }`.
  source 단독(analytics.ts 에 `device_class` 없음)에서는 `insertPageView` 가 그 컬럼을 버리고,
  PR #316 병합 판본에서는 `device_class: normalizeDeviceClass(input.device_class)` 로 4값만 저장된다 —
  두 트리 모두 `tsc --noEmit` 오류 0. `tests/173a_part2` 의 `AnalyticsDeviceClassMergeTests` 가 병합 판본에서 이 통로를 확인한다.

---

## 부록 B. 이 PR 검증 (로컬 · 2026-12-27 KST)

| 명령 | 결과 |
|---|---|
| `python3 -m pytest tests/173a_part2/ -q` (source 단독) | **17 passed · 2 skipped in 0.97s** (skip: #316 병합 판본 전용 `AnalyticsDeviceClassMergeTests` · `NEXA_173A_P2_COMBINED_TREE` 미설정 시 결합 트리 실측) |
| `NEXA_173A_P2_COMBINED_TREE=<결합 트리> python3 -m pytest tests/173a_part2 -q` (결합 트리 · 깨끗한 트리) | **19 passed in 7.29s** — `AnalyticsDeviceClassMergeTests` 실행 · 결합 트리 검증 1건이 패치 4종 적용 → 4스위트 실행 → 원상복구 |
| `python3 -m pytest tests/169a tests/166a tests/158a tests/173a -q` (결합 트리 + 패치 4종 적용) | **93 passed in 5.04s** (18 + 34 + 13 + 28) |
| `python3 -m pytest tests/149a tests/168a -q` (결합 트리) | **131 passed in 0.93s** |
| `python3 -m pytest tests/173a -q` (결합 트리) | 패치 전 1 failed · 27 passed → 패치 후 **28 passed** |
| `cd nextjs-app && npx tsc --noEmit` (Node 22.14 · typescript 5.9) | 오류 0 — source 단독 + #316 결합 트리 둘 다 |
| `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` | exit 0 · **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | exit 0 (`모든 스크립트 동작 확인`) |
| `python3 -m pytest tests/149a tests/122c tests/153a tests/144a -q` | 180 passed · 41 subtests passed |
| `python3 tests/113a/test_113a_migration_map.py` | 138 passed · 3 failed — source 기준선과 동일(이 PR 무관: localStorage 키 수 · fetch 수 · MIGRATION JSON) |
| `python3 tests/173a_part2/verify_residual_fixes.py --check-refs` | PASS (패치 4/4 정적 · 브랜치 ref 적용·컴파일 OK) |
| `python3 tests/173a_part2/verify_residual_fixes.py --combined-tree <결합 트리> --run-tests` | PASS — applied `169a·166a·158a·173a` · 93 passed · restored `true` |

- `dist/**` 는 빌드 검증 뒤 `git checkout -- dist` 로 복원해 커밋하지 않는다.
- 미확인: 운영 Supabase 에 006/이 라우트를 실제 배포·적용한 실동작(운영 DB 연결 없음 — 별도 승인 사항). Next.js 는 Vercel 배포에서만 이 라우트를 서빙한다.
