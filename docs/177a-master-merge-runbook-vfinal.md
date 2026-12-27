# 177-A — 최종 마스터 통합 런북 vFinal (PR #314~#326 + 피클 173~179-A 반영)

> **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`) — 169-A(#306) 이래 변경 없음.
> **PR 목록 실측**: 2026-12-27 22:44 KST · `gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 100` → **열린 PR 96건** (`#69`~`#327` · **177-A #327 포함** — 177-A 제외 95건; Draft 94 · Open 2(`#127`·`#129`); base `source` 75 · `integration/026-home-tools` 21; CLEAN 56 · DIRTY 39 · UNSTABLE 1(`#129`)). 170-A 런북(82건 · #313 포함) 이후 **#314(164~176-B, 22:24:59 KST 갱신 `ea319188`) · #315(170~172-C) · #316(173-A) · #317(173~174-C) · #318(174-A) · #319(173-A 보완) · #320(176-A) · #321(175-A) · #322(175~177-C, 22:27:25 KST 갱신 `47c795e3`)** 9건이 열렸고(22:12~22:27 KST), 22:33~22:42 KST 에 **#323(178~179-C · `8cc91038`) · #324(178-A · `23774dcb`) · #325(180~181-C · `faba6362`) · #326(179-A · `ff199a9f`)** 4건이 더 열려 95건이 됐다. 22:42 KST 177-A 가 **PR #327** 로 열려 총 **96건**(95 + 177-A)이 됐다.
> **선행 런북**: `docs/170a-master-release-runbook-final.md`(PR #313 · 170-A, 수정하지 않음). 이 문서가 그 **최종 후속판(vFinal)** 이며 #314~#322 실측·#307×#316 `route.ts` 결합·#314 갱신분·#322·`007` 마이그레이션·`tests/149a` 007 1줄 패치를 완결한다.
> **⚠ 이 문서는 명령·순서만 확정한다 — 실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다.** 아래 모든 명령은 **사용자 명시 승인 후에만** 실행한다. `source` 로의 push(병합)는 곧 `deploy-pages.yml` 운영 배포다. **Draft PR 유지 · 무단 병합/배포/close 금지.**
> **실측 환경**: 기준 `source` 단독 워크트리(`work/nexa-177a`) + 임시 스크래치 워크트리 `sim/177a-final`(로컬 `sim/177a-final` 브랜치, 원격 무변경 · 작업 후 제거). 모든 수치는 2026-12-27 22:10~22:47 KST 에 이 환경에서 새로 측정한 값이다. PR head 는 수시로 바뀐다 — 병합 직전 `gh pr view <n> --json headRefOid` 로 다시 확인한다.

---

## 0. 분류 요약 — 열린 PR 96건 전부 (22:44 KST 실측 · 177-A #327 포함 · 177-A 제외 95건)

| 분류 | 건수 | PR 번호 | 근거 |
|---|---|---|---|
| **A. `source` 반영 완료 — close 후보** | 32 | `#252`~`#281`(30) · `#284` · `#286` | #282(`0d3ed756`)·`c47f9d6c` 통합 배포본에 반영. 158-A(PR #291) 실측 + 169-A·170-A 재실측. `source` 가 그 뒤 바뀌지 않아(`d6fb7c82`) 판정 유효 |
| **B. 구 통합 사이클 stale — close 후보** | 22 | `#69` `#76` `#77` `#79` `#85` `#87` `#89` `#90` `#99` `#101` `#103` `#104` `#106` `#109` `#111` `#115` `#117` `#118` `#121` `#122` `#127` `#129` | base `integration/026-home-tools` 21건(12-19~22 구 사이클) + `#129`(Gemini Sprint 1, base source, 이력 분리·대상 파일 부재). 현 `source` 와 공통 조상 아님·대체 완료 |
| **C. 유효 최신 PR — 검토 후 병합** | 40 | `#287`~`#326` (목록: `287 288 289 290 291 292 293 294 295 296 297 298 299 300 301 302 303 304 305 306 307 308 309 310 311 312 313 314 315 316 317 318 319 320 321 322 323 324 325 326`) (+ 177-A `#327`) | 아직 `source` 미반영. `source` 대비 병합 상태는 **`#287` 1건만 `CONFLICTING`**(`site/static/css/tool-pages.css` — §3-1), 나머지 39건은 `MERGEABLE` · 전부 Draft. 170-A 이후 새로 열린 13건: **#314**(뮤즈 164~176-B 누적 · `feat/164-169b` · `ea3191885b8a8c241b987036402c0d970313e08d` · 41파일 +2,501/−1 · **22:24:59 KST 갱신**) · **#315**(170~172-C · `22f39298ef02`) · **#316**(173-A 006 · `aeb02ccc1134`) · **#317**(173~174-C · `d1be56095b45`) · **#318**(174-A · `99edb771c375`) · **#319**(173-A 보완 · `a3be710f7824`) · **#320**(176-A · `60f6f7652e98`) · **#321**(175-A 007 · `008ca0fef9d2`) · **#322**(Antigravity 175~177-C · `feat/175-177c-hold-clearance-and-final-go` · `47c795e33943e0ee9401da267e18866958e32b53` · 3파일 +307/−0 · **22:27:25 KST 갱신**) · **#323**(Antigravity 178~179-C · `feat/178-179c-ea319188-retest-and-vfinal` · `8cc91038a76f9fb833cc7bea0410458622f0cf93` · 3파일 +163 · PR #314 `ea319188` 5회 실브라우저 CLS 재측정·최종 사인오프 vFinal) · **#324**(178-A · `feat/178a-s5-genre-and-freshness` · `23774dcbf518473383854c88273352624ef976fb` · 3파일 +1,655 · S5 `VideoGame.genre` 점검기·매핑안·실버 D-2 체크리스트) · **#325**(Antigravity 180~181-C · `feat/180-181c-growth-and-phase2-readiness` · `faba6362608cf5227c302dc256aacdc8b272efea` · 4파일 +211) · **#326**(179-A · `feat/179a-prelaunch-preflight-final` · `ff199a9fbb2493e5b6f112a11db3e8e11f966817` · 3파일 +2,269 · 프로덕션 런칭 직전 6게이트 프리플라이트) · **#327**(177-A 이 PR) |
| **D. superseded — 병합 후 close 후보** | 1 | `#283` (156-A) | 회귀 3종 호환·150-A 런북 `K1:M1` 정정은 158-A(#291)·160-A(#294)가 최신 `d6fb7c82` 기준으로 반영. 추가 줄 반영률 15.0% — 남는 고유 문서(`docs/156a-final-merge-runbook-v2.md`·`tests/156a/*`)만 별도 판단 |
| **E. 진행 중 (차수 · PR 미생성)** | — | 뮤즈 `174-B`(CLS 5대 회귀 + ananta `og:image:alt`) | **미제출 실측**(22:44 KST): 열린 PR `#314`~`#326` 중 `174-B` 단독 PR 없음 · 원격 브랜치에도 `174b` 계열 없음. `#314` 22:24 KST 갱신(`ea319188`)은 **170~176-B 누적 push**(오버레이 미리보기·온보딩·분석 차원·신선도·통합검색 UI)이나 `site/extra/ananta/index.html`·`nexa-164-165b.js` 슬롯 예약 수정은 **없음** → 5대 CLS 회귀·`og:image:alt` 미해소(§6). 열리면 C군에 합산 |

합계 검산: 32(A) + 22(B) + 40(C) + 1(D) = **95** (22:44 KST · 177-A #327 제외). 이 PR(177-A · **#327**)까지 = **96건**.
> `#127`·`#129` 은 Draft 가 아닌 Open PR 이라 close 시 사유 코멘트가 특히 필요하다(§5 루프에 포함).
> 분류별 mergeable(22:44 KST): A MERGEABLE 14/CONFLICTING 18 · B MERGEABLE 2/CONFLICTING 20 · C MERGEABLE 39/CONFLICTING 1(`#287`) · D MERGEABLE 1 · 177-A(#327) MERGEABLE · Draft.
> **170-A 대비 변화**: 열린 PR 82→96 · C군 26(+170-A)→**40**(+177-A #327) · C군 쌍별 충돌 36쌍/351쌍→**50쌍/780쌍**(§1-1) · 수동 충돌 해소 8→**9단계**(신규 `#316×#307` `route.ts` 1단계 · `#314`~`#326` 은 어떤 C군 PR 과도 충돌 0) · 170-A §7-3 `build_data_manifest.py` 수동 1줄 배선은 **#314(168-B)가 `build.py` 가드로 이미 배선**(§7-5) · 170-A `tests/113a` 142/0 → 결합 트리 **138 passed · 4 failed**(#314 170~176-B JS 추가 + #326 179-A `supabase` 참조 — §7-6).

---

## 1. 최종 병합 순서 — C군 40건 + 177-A(#327) (로컬 `git merge` 실측)

**실측 방법**: `origin/source`(`d6fb7c82`) 임시 스크래치 워크트리(`sim/177a-final`, 로컬 전용 · 원격 무변경)에 아래 순서대로 **40건(`#287`~`#326`)을 실제로 `git merge --no-ff --no-commit`** 하며 단계별 충돌을 기록·§3 대로 해소했다(22:32~22:35 KST · #322 후속 4건 `#323`~`#326` 은 22:44 KST 추가 병합). 결과: **자동 병합 31단계 + 수동 해소 9단계(§3 — `287·294·299·302·303·305·309·313·316`)**, 해소 후 최종 트리에서 `build.py --clean` exit 0 · `check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) · `tests/run_js_tests.py` exit 0. 177-A(#327)는 새 파일(`docs/177a-*`·`tests/177a/`)만 더해 **충돌 0**.

**고정 순서 (41단계 · 이대로 실행)**:

```
288 → 287 → 289 → 290 → 291 → 292 → 294 → 296 → 297 → 295 → 299 → 300 → 302 → 303 → 305 → 309 → 314 → 315 → 307 → 308 → 304 → 306 → 293 → 298 → 301 → 310 → 311 → 312 → 313 → 316 → 317 → 318 → 319 → 321 → 320 → 322 → 323 → 324 → 325 → 326 → 177-A(#327)
```

| 순서 | PR | 브랜치 | 변경 요약 | 이 단계 충돌 (실측) | 병합 후 확인 |
|---|---|---|---|---|---|
| 1 | `#288` | `feat/dx-preflight-and-quality-guard` | `docs/DEV-PREFLIGHT-GUIDE.md` · `scripts/preflight.py` · `tests/verify_site_quality.py` | 없음 | `python3 scripts/preflight.py --help` · `pytest tests/verify_site_quality.py` |
| 2 | `#287` | `perf/feed-calendar-tools-cls-hardening` | `site/extra/calendar/index.html` · `site/extra/feed/index.html` · `site/static/css/tool-pages.css` | **⚠ 1파일** `site/static/css/tool-pages.css` → **§3-1** | `build.py --clean` · `check_build.py` 오류 0 |
| 3 | `#289` | `feat/157c-pr282-unconditional-go` | `docs/157c-pr282-unconditional-go.md` · `tests/157c/` | 없음 | `pytest tests/157c/ -q` |
| 4 | `#290` | `feat/158-159c-final-go-and-prelaunch-benchmark` | `docs/158c-*` · `docs/159c-*` · `tests/158c/` · `tests/159c/` | 없음 | `pytest tests/158c/ tests/159c/ -q` |
| 5 | `#291` | `feat/158a-bundle-gate-lol-solo-cleanup` | `data/generated/meta-deltas.json` · `overlay-app/api/generated/*.json` 재생성 · `tests/149a_meta` · `tests/158a` · `tests/113a` 환경 호환 · 구형 PR 정리표 | 없음 | `python3 scripts/compute_meta_deltas.py --check` · `python3 scripts/build_overlay_bundle.py --check` · `pytest tests/149a_meta tests/158a -q` |
| 6 | `#292` | `feat/159a-launch-seed-and-auto-sync-workflow` | `docs/159a-auto-sync-meta.workflow.yml` 초안 · `docs/159a-vercel-supabase-sheets-seed/` · `tests/159a/` | 없음 | `pytest tests/159a/ -q` |
| 7 | `#294` (**160-A**) | `feat/160a-tft-sync-094b-day1-ops-kit` | `scripts/sync_tft_meta.py` 094-B 수리 · `tests/149a_meta` 160-A 호환 · `docs/160a-day1-ops-kit/`(`analytics_day1.sql`) · `docs/160a-release-merge-commands.md`(원본) · `tests/160a/` | **⚠ 2파일** `tests/149a_meta/test_149a_meta_deltas.py` · `docs/159a-auto-sync-meta.workflow.yml` → **§3-2 (`--theirs`)** | `pytest tests/160a tests/149a_meta -q` · `python3 scripts/sync_tft_meta.py --check` |
| 8 | `#296` (**161-A**) | `feat/161a-zero-query-drafts-and-weekly-kpi` | `scripts/export_zero_query_drafts.py` · `scripts/weekly_kpi_digest.py` · `docs/161a-*` · `tests/161a/` | 없음 | `pytest tests/161a/ -q` |
| 9 | `#297` (**162-A**) | `feat/162a-lol-duo-synergy-pipeline` | `data/lol/duo-synergy.json`(432쌍) · `scripts/sync_lol_duo_synergy.py` · `scripts/build.py`(+`copy_lol_duo_synergy_data`) · `tests/162a/` | 없음 | `pytest tests/162a tests/lol_solo -q` · `python3 scripts/sync_lol_duo_synergy.py --check` |
| 10 | `#295` (**158~159-B**) | `feat/158-159b` | `site/extra/ananta/index.html` ANANTA 계약 · `site/extra/tft/index.html` · `site/static/css/{lol-solo,nexa-132b}.css` · `overlay-app/ui/` · `tests/158b·159b` | 없음 — **⚠ 병합 전 §6-1 `og:image:alt` 1줄 선행 수정 필수** | `pytest tests/158b tests/159b -q` · `build.py --clean` · `check_build.py` |
| 11 | `#299` (**162-A 마무리**) | `feat/162a-ananta-href-and-merge-runbook` | `data/apps.json` 1줄(`pending_apps.ananta.tools[0].href` → `#tab-calc`) · `docs/160a-release-merge-commands.md`(162-A 판본) · `tests/162a_ananta/` | **⚠ 1파일** `docs/160a-release-merge-commands.md` add/add → **§3-2 (`--theirs` #299)** | `pytest tests/162a_ananta -q` · `build.py --clean` 로그 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` · `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` |
| 12 | `#300` (**163-A**) | `feat/163a-account-optimizer-and-tft-pivot` | `data/game-data/silver-palace/account-optimizer.json` · `scripts/validate_account_optimizer.py` · `data/tft/meta.json` 확장 · `tests/163a/` | 없음 | `pytest tests/163a -q` · `python3 scripts/validate_account_optimizer.py --check` |
| 13 | `#302` (**164-A**) | `feat/164a-patch-digest-and-ananta-tests` | `data/generated/patch-digest.json` · `scripts/build_patch_digest.py` · `scripts/build.py`(`copy_optional_static_data`) · `tests/147a` ANANTA 환경 호환 · `tests/164a/` · `docs/160a-release-merge-commands.md`(164-A 판본) | **⚠ 2파일** `docs/160a-release-merge-commands.md` → `--theirs`(#302) · `scripts/build.py` content 충돌 → **§3-3 (두 블록 모두 유지)** | `pytest tests/147a tests/164a -q` · `build.py --clean` 후 `dist/data/generated/patch-digest.json` 존재 · ⚠ §7-2 재생성 |
| 14 | `#303` (**165-A**) | `feat/165a-lol-matchups-sp-builds-live-smoke` | `data/lol/matchup-counters.json` · `scripts/sync_lol_matchups.py` · `data/game-data/silver-palace/character-builds.json` · `scripts/validate_account_optimizer.py`(`--builds-check`) · **`scripts/verify_live_deployment.py`** · `tests/165a/` | **⚠ 1파일** `scripts/validate_account_optimizer.py` add/add → **§3-2 (`--theirs` #303)** | `pytest tests/165a -q` · `python3 scripts/validate_account_optimizer.py --builds-check` |
| 15 | `#305` (**166-A**) | `feat/166a-tft-buildup-i18n-ops-digest` | `data/tft/meta.json` · `data/i18n.json`(+79키 = **822키**) · `scripts/validate_account_optimizer.py`(`--tft-check`) · `scripts/audit_i18n_parity.py` · `scripts/ops_health_digest.py` · `tests/166a/` · `docs/166a-*` | **⚠ 2파일** `data/tft/meta.json` · `scripts/validate_account_optimizer.py` → **§3-2 (`--theirs` #305)** | `pytest tests/166a -q` · `python3 scripts/audit_i18n_parity.py --check` · `python3 scripts/validate_account_optimizer.py --tft-check` |
| 16 | `#309` (**161~163-B**) | `feat/161-163b` | `site/extra/{lol,silver-palace,tft}/index.html` · `site/static/css/{lol-solo,nexa-132b}.css` · `site/static/js/{lol-solo,nexa-132b}.js` · `nextjs-app/src/app/profile/page.tsx` · `nextjs-app/src/components/GamerCard.tsx` · `tests/161b·162b·163b` · `docs/161b·162b·163b` | **⚠ 2파일** `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` → **§3-4 (두 블록 모두 유지)** | `pytest tests/161b tests/162b tests/163b -q` · `build.py --clean` · `check_build.py` 오류 0 |
| 17 | `#314` (**뮤즈 164~176-B 누적** · `ea319188`) | `feat/164-169b` | `site/extra/{lol,tft,silver-palace,arc-raiders,pokemon}/index.html` · `site/static/css/nexa-{164-165b,166-167b,168-169b,170-171b,172b,173-174b,175-176b}.css` · `site/static/js/nexa-{164-165b,166-167b,168-169b,170-171b,172b,173-174b,175-176b}.js` · `site/static/js/chrome.js` · `site/templates/base.html` · **`scripts/build.py`(168-B manifest 가드 배선)** · `tests/164b~176b` · `tests/175-176b/` · `docs/164-165b.md`~`docs/175-176b.md` (41파일) | 없음 (실측 22:32 KST · 갱신 `ea319188` 기준) | `pytest tests/164b tests/165b tests/166b tests/167b tests/168b tests/169b tests/170b tests/171b tests/172b tests/173b tests/174b tests/175-176b -q` · `build.py --clean` 후 `dist/data/manifest.json` 존재 · **⚠ CLS 5대 회귀·`og:image:alt` 미해소(§6-2)** |
| 18 | `#315` (**170~172-C**) | `feat/170-172c-final-launch-signoff` | `docs/172c-final-launch-signoff.md` · `tests/170c/` · `tests/171c/` · `tests/172c/test_172c_scaffolder_and_signoff.py` | 없음 | `pytest tests/170c tests/171c tests/172c -q` |
| 19 | `#307` (**168-A**) | `feat/168a-api-ratelimit-zero-cluster-manifest` | `nextjs-app/src/lib/{rate-limit,cache-headers}.ts` · `nextjs-app/src/app/api/{events/search,lfg,reports,tips}/route.ts` · `scripts/build_data_manifest.py` · `scripts/cluster_zero_queries.py` · `tests/168a/` · `docs/168a-*` | 없음 | `pytest tests/168a -q` · `python3 scripts/build_data_manifest.py --check` |
| 20 | `#308` (**167-A**) | `feat/167a-subhub-pokemon-arc-gacha-ssot` | `data/games/pokemon/{type-chart,singles-top10}.json` · `data/games/arc-raiders/weapons-loadouts-maps-v3.json` · `scripts/validate_subhub_data.py` · `tests/167a/` · `docs/167a-subhub-ssot.md` | 없음 | `pytest tests/167a -q` · `python3 scripts/validate_subhub_data.py --check` |
| 21 | `#304` (**166-C**) | `feat/166c-tft-buildup-and-i18n-e2e` | `docs/166c-prelaunch-polish-report.md` · `tests/166c/` | 없음 | `pytest tests/166c -q` |
| 22 | `#306` (**169-A**) | `feat/169a-disaster-recovery-and-master-runbook` | `scripts/test_disaster_recovery.py` · `tests/169a/` · `docs/169a-master-release-runbook.md` | 없음 | `pytest tests/169a/ -q` (⚠ #319 패치 전 4 failed — §7-4) |
| 23 | `#293` (**160~162-C**) | `feat/160-162c-go-day1-and-lol-duo-e2e` | `docs/160c·161c·162c` · `tests/160c·161c·162c` | 없음 | `pytest tests/160c tests/161c tests/162c -q` |
| 24 | `#298` (**162~163-C**) | `feat/162c-163c-go-confirmed-and-personalization` | `docs/162c-*` · `docs/163c-*` · `tests/163c/` | 없음 | `pytest tests/163c -q` |
| 25 | `#301` (**164~165-C**) | `feat/164c-165c-zero-defect-go-and-live-rehearsal` | `docs/164c-*` · `docs/165c-*` · `tests/164c/` · `tests/165c/` | 없음 | `pytest tests/164c tests/165c -q` |
| 26 | `#310` (**167~169-C**) | `feat/167-169c-e2e-security-and-master-go` | `tests/167c/` · `tests/168c/` · `tests/169c/` · `docs/169c-final-master-go-report.md` | 없음 | `pytest tests/167c tests/168c tests/169c -q` |
| 27 | `#311` (**172-A**) | `feat/172a-game-scaffolder-and-exec-sql` | `scripts/scaffold_new_game_hub.py` · `nextjs-app/supabase/analytics_weekly_executive.sql` · `tests/172a/` 2파일 · `docs/172a-*` | 없음 | `pytest tests/172a -q` (44) · `python3 scripts/scaffold_new_game_hub.py --help` |
| 28 | `#312` (**171-A**) | `feat/171a-tauri-v2-spec-and-webhook-sim` | `overlay-app/desktop/**` · `scripts/simulate_patch_webhook.py` · `tests/171a/` 2파일 · `docs/171a-*` | 없음 | `pytest tests/171a -q` (25) · `python3 scripts/simulate_patch_webhook.py --json` (51/51) |
| 29 | `#313` (**170-A**) | `feat/170a-runbook-final-113a-arc-conflicts` | `docs/170a-*` 3파일 · `tests/170a/` 3파일 · `tests/113a/test_113a_migration_map.py` | **⚠ 1파일** `tests/113a/test_113a_migration_map.py` (`#291`×`#313`) → **§3-5 (`--theirs` #313)** | `python3 tests/113a/test_113a_migration_map.py` (결합 트리 139 passed · 3 failed — §7-6) · `pytest tests/170a -q` |
| 30 | `#316` (**173-A**) | `feat/173a-analytics-dimensions-006` | `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` · `nextjs-app/src/app/api/events/search/route.ts` · `nextjs-app/src/lib/analytics.ts` · `nextjs-app/src/lib/types.ts` · `tests/173a/test_173a_analytics_dimensions.py` · `tests/149a/test_149a_nextjs_backend.py` · `docs/173a-*` | **⚠ 1파일** `nextjs-app/src/app/api/events/search/route.ts` (`#307`×`#316`) → **§3-6 (두 PR 결합 — 레이트리밋·보안 헤더 + `game_slug` 검증 양쪽 유지)** | `pytest tests/173a tests/149a -q` (⚠ `tests/149a` 1 failed — §7-3 007 패치 전) · `npx tsc --noEmit` |
| 31 | `#317` (**173~174-C**) | `feat/173-174c-unified-search-and-signoff` | `docs/174c-final-launch-signoff.md` · `tests/172c/test_172c_scaffolder_and_exec_sql.py` · `tests/173c/test_173c_unified_search_and_ops_e2e.py` | 없음 | `pytest tests/172c tests/173c -q` |
| 32 | `#318` (**174-A**) | `feat/174a-stale-hubs-rich-seo-rollback` | `scripts/auto_refresh_stale_hubs.py` · `scripts/audit_seo_schema_rich.py` · `docs/174a-supabase-backup-and-rollback.md` · `tests/174a/` 3파일 | 없음 | `pytest tests/174a -q` (75) · `python3 scripts/auto_refresh_stale_hubs.py --dry-run --json` · `python3 scripts/audit_seo_schema_rich.py --json` |
| 33 | `#319` (**173-A 보완**) | `feat/173a-pageview-device-class-and-residuals` | `nextjs-app/src/app/api/events/pageview/route.ts` · `tests/173a_part2/`(테스트 2 · `verify_residual_fixes.py` · `patches/` 4종) · `docs/173a-part2-residual-fixes.md` | 없음 | `pytest tests/173a_part2 -q` (18 passed · 1 skipped) · **적용: §7-4 패치 4종** |
| 34 | `#321` (**175-A**) | `feat/175a-unified-search-and-alerts-007` | `nextjs-app/src/lib/unified-search.ts` · `nextjs-app/src/app/api/search/unified/route.ts` · `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` · `nextjs-app/src/app/api/alerts/preferences/route.ts` · `tests/175a/` · `docs/175a-*` | 없음 | `pytest tests/175a -q` (결합 트리 2 failed — §7-6) · **적용: §7-3 `tests/149a` 007 1줄 패치** |
| 35 | `#320` (**176-A**) | `feat/176a-ananta-launch-and-gacha-math` | `scripts/validate_ananta_launch_ready.py` · `scripts/verify_gacha_calculators_math.py` · `tests/176a/` 2파일 · `docs/176a-*` | 없음 | `python3 scripts/verify_gacha_calculators_math.py --json` (PASS 28 · UNVERIFIED 2 · FAIL 0) · ⚠ `validate_ananta_launch_ready.py` 결합 트리 FAIL 2 (§7-6) |
| 36 | `#322` (**175~177-C**) | `feat/175-177c-hold-clearance-and-final-go` | `docs/177c-unconditional-go-signoff.md` · `tests/175c/test_175c_hold_cleared_cls_gate.py` · `tests/176c/test_176c_unified_search_and_launch_e2e.py` (3파일 · `47c795e3` 갱신 22:27 KST) | 없음 (실측) | `pytest tests/175c tests/176c -q` (결합 트리 `tests/176c` 1 failed — §7-6) |
| 37 | `#323` (**178~179-C**) | `feat/178-179c-ea319188-retest-and-vfinal` | `docs/178c-ea319188-retest-report.md` · `docs/179c-final-unconditional-go-signoff.md` · `tests/178c/test_178c_ea319188_grand_retest.py` | 없음 | `pytest tests/178c -q` (4) — PR #314 `ea319188` 5회 실브라우저 CLS 재측정: 6/6 경로 HOLD(`/ko/@390 1.0406` · `/lol/@390 0.8927` · `/silver-palace/@360 0.6966` · `/tft/@390 0.4076~0.7754`) — §6-2 |
| 38 | `#324` (**178-A**) | `feat/178a-s5-genre-and-freshness` | `scripts/check_s5_videogame_genre.py` · `docs/178a-s5-genre-and-freshness.md` · `tests/178a/test_178a_s5_genre_and_freshness.py` | 없음 | `pytest tests/178a -q` (16) · `python3 scripts/check_s5_videogame_genre.py --json` |
| 39 | `#325` (**180~181-C**) | `feat/180-181c-growth-and-phase2-readiness` | `docs/180c-growth-readiness-report.md` · `docs/181c-phase2-readiness-report.md` · `tests/180c/` · `tests/181c/` | 없음 | `pytest tests/180c tests/181c -q` (4+4) |
| 40 | `#326` (**179-A**) | `feat/179a-prelaunch-preflight-final` | `scripts/prelaunch_preflight_final.py` · `docs/179a-prelaunch-preflight.md` · `tests/179a/test_179a_prelaunch_preflight.py` | 없음 | `pytest tests/179a -q` (26) · `python3 scripts/prelaunch_preflight_final.py --help` — ⚠ `tests/113a` supabase 참조 9파일(허용 8 초과) 1 failed — §7-6 |
| 41 | **177-A** (**이 PR** · #327) | `feat/177a-master-runbook-vfinal-and-72h-playbook` | `docs/177a-master-merge-runbook-vfinal.md` · `docs/177a-launch-72h-playbook.md` · `tests/177a/`(테스트 · 실측 스냅샷 · `patches/149a_allow_007_alert_subscriptions.patch`) | 없음 (신규 경로만) | `pytest tests/177a/ -q` · `build.py --clean` · `check_build.py` · `run_js_tests.py` |

### 1-1. 쌍별 충돌 실측 (`git merge-tree --write-tree --name-only`, 40 PR(#287~#326) 모든 쌍 780쌍)

780쌍 중 **50쌍**이 충돌한다 — **`#287` × 38건**(`#288` 제외한 나머지 C군 전부, `site/static/css/tool-pages.css`) + **나머지 12쌍**:

| 충돌 쌍 | 충돌 파일 | 비고 |
|---|---|---|
| `#287` × 나머지 34건 (`#288` 제외) | `site/static/css/tool-pages.css` | `#287` 만 `origin/source` 와 다른 이력 체인(`7fa6f398`)에서 갈라져 나옴 — §3-1 대로 해소 |
| `#291` × `#294` | `tests/149a_meta/test_149a_meta_deltas.py` | `#294` 가 `#291` 판본 위에 160-A 호환을 얹은 상위집합 → `--theirs`(#294) |
| `#291` × `#313` | `tests/113a/test_113a_migration_map.py` | 170-A(`#313`) 판본이 `#291` 기반 + 170-A 기준선 상위집합 → `--theirs`(#313) |
| `#292` × `#294` | `docs/159a-auto-sync-meta.workflow.yml` | `#294` 판본이 초안 + 게이트 보강 상위집합 → `--theirs`(#294) |
| `#294` × `#299`, `#294` × `#302`, `#299` × `#302` | `docs/160a-release-merge-commands.md` | 같은 경로 add/add — 항상 **나중에 병합하는 최신 판본**(#299 → #302) 채택 |
| `#295` × `#309` | `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` | 파일 끝 같은 지점에 각각 블록 추가 — **§3-4 대로 둘 다 유지** |
| `#297` × `#302` | `scripts/build.py` | 서로 다른 지점에 함수 추가 — **§3-3 대로 둘 다 유지** |
| `#300` × `#303` | `scripts/validate_account_optimizer.py` | `#303` 이 `#300` 파일에 `--builds-check` 확장한 상위집합 → `--theirs`(#303) |
| `#300` × `#305`, `#303` × `#305` | `data/tft/meta.json` · `scripts/validate_account_optimizer.py` | `#305` 가 `#300` meta + `#303` validator 기반 확장 상위집합 → `--theirs`(#305) |
| **`#307` × `#316` (신규)** | `nextjs-app/src/app/api/events/search/route.ts` | 168-A 레이트리밋·보안 헤더와 173-A `game_slug` 검증이 **같은 헤더·import 블록**에서 충돌 — **§3-6 대로 둘 다 유지** |

그 밖의 쌍은 **충돌 0**. **신규 `#314`(갱신 `ea319188`) · `#315` · `#317` · `#318` · `#319` · `#320` · `#321` · `#322` · `#323` · `#324` · `#325` · `#326` 는 어떤 C군 PR 과도 쌍별 충돌이 없다.** `#314` 는 `scripts/build.py` 를 수정하지만 `#297`·`#302` 가 건드린 지점(함수 2블록·`main()` 호출부)과 다른 지점(파일 끝 `build_data_manifest` 가드)이라 자동 병합된다(실측). `#295` 의 `og:image:alt` 1줄은 *충돌*이 아니라 *빌드 체크*(`check_build.py` 071-F) 문제 — §6-1.
> 순서를 바꿔도 위 9개 수동 단계는 피할 수 없다(같은 파일을 두 PR 이 각각 수정). 위 순서는 **의존 관계(앞 PR 산출물을 뒤 PR 의 테스트·리포트가 검증) + 충돌 최소화** 기준이다. `#305`(166-A)는 `#300`·`#303` 뒤, `#309`(161~163-B)는 `#295` 뒤, `#314`(뮤즈 164~176-B)는 `#309` 뒤(`#315` 170-C 가 `#309`+`#314` 결합을 검증 · 168-B manifest 가드가 `#307` 산출물을 씀), `#315`(170~172-C)는 `#314` 뒤, `#307`(168-A)은 `#314` 뒤(그래야 `build.py` 가드가 `build_data_manifest.py` 를 찾음), `#316`(173-A)은 `#307` 뒤(`route.ts` 결합), `#317`(173~174-C)은 `#316` 뒤, `#319`(173-A 보완)는 `#316` 뒤, `#322`(175~177-C)는 `#316`·`#318`~`#321` 실측이라 그 뒤, `#323`(178~179-C)은 `#314 ea319188`+`#316`·`#318`~`#321` 실측이라 `#322` 뒤, `#324`(178-A)·`#325`(180~181-C)·`#326`(179-A)는 독립 신규 트랙이라 뒤 번호 순으로 맨 뒤에 둔다. `#313`(170-A)은 `#291` 뒤, 나머지 C 실측 리포트(`#304`·`#293`·`#298`·`#301`·`#310`)는 앞 PR 들 뒤.

---

## 2. 병합 전 사전 점검 (읽기 전용 · 원격 무변경)

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git log -1 --format='%H %s' origin/source                      # d6fb7c82... 기대

# 열린 PR 전수 · mergeable · Draft 여부 · head SHA (부록 A·B 와 대조 — 96건 기대 · 177-A #327 포함)
gh pr list -R "$REPO" --state open --limit 100 \
  --json number,baseRefName,mergeable,mergeStateStatus,isDraft,headRefOid,title \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .mergeStateStatus, (.isDraft|tostring), .headRefOid[0:12], .title] | @tsv'

# C군 40건 head SHA 재확인 (부록 B 와 대조 · 병합 직전 필수)
for n in 287 288 289 290 291 292 293 294 295 296 297 298 299 300 301 302 303 304 305 306 307 308 309 310 311 312 313 314 315 316 317 318 319 320 321 322 323 324 325 326; do
  gh pr view "$n" -R "$REPO" --json number,mergeable,isDraft,headRefOid \
    --jq '[.number, .mergeable, .isDraft, .headRefOid[0:12]] | @tsv'
done

# ⚠ 바뀐 head — #314 는 22:24:59 KST 갱신 ea319188(41파일), #322 는 22:27:25 KST 갱신 47c795e3(3파일), #323~#326 은 22:33~22:42 KST 신규.
# 하나라도 부록 B 와 다르면: ① 그 PR 변경 파일을 다시 보고 ② §1 순서로 스크래치 워크트리 재실측.

# 충돌 후보 쌍 미리보기 (원격 무변경 · 게이트 2.38+)
git merge-tree --write-tree --name-only origin/pr/307 origin/pr/316 >/dev/null && echo '307x316 clean' || echo '307x316 CONFLICT'
```

- 로컬 병합 시뮬레이션(원격 무변경):

```bash
cd <repo>
git worktree add --detach ../nexa-177a-sim origin/source
cd ../nexa-177a-sim && git checkout -b sim/177a-final
git -c user.email=sim@local -c user.name=sim-local merge --no-ff --no-commit origin/pr/288 && git commit --no-edit
# ... §1 순서대로 (충돌은 §3 대로 해소)
cd - && git worktree remove --force ../nexa-177a-sim && git branch -D sim/177a-final
```

- 177-A 의 테스트로 이 런북·플레이북·실측 스냅샷 정합성을 회귀 확인(읽기 전용 · 네트워크 0):

```bash
python3 -m pytest tests/177a/ -q
```

---

## 3. 충돌 해소 가이드 (실측 9단계 · 전부 로컬에서 먼저)

### 3-1. `#287` — `site/static/css/tool-pages.css` (1파일)

- 실측: `origin/source`(`d6fb7c82`) 위에 `#287`(`07fb5a41`)를 병합하면 `calendar/index.html` · `feed/index.html` 은 자동 병합, `tool-pages.css` 만 CONFLICT.
- 원인: `#287` 의 base(`7fa6f398`) 파일 끝에 285줄(141-B~148-B 블록)이 현 `source` 에 더 있다.
- **해소 원칙**: `HEAD`(현 `source`) 블록을 그대로 두고, 파일 끝에 `#287` 의 **2줄만 덧붙인다**:

```css
/* CLS & paint optimization: reserve calculator body height before JS mount across all 15 standalone tools */
.tc { min-height: 380px; contain: layout style; }
```

```bash
git worktree add /tmp/pr287-merge -b fix/pr287-merge origin/source
cd /tmp/pr287-merge
git -c user.email="$USER@local" -c user.name="$USER" merge --no-ff --no-commit origin/perf/feed-calendar-tools-cls-hardening
#  → CONFLICT (content): site/static/css/tool-pages.css
git checkout --ours site/static/css/tool-pages.css
printf '/* CLS & paint optimization: reserve calculator body height before JS mount across all 15 standalone tools */\n.tc { min-height: 380px; contain: layout style; }\n' >> site/static/css/tool-pages.css
git add site/static/css/tool-pages.css
git -c user.email="$USER@local" -c user.name="$USER" commit --no-edit
# 검증(로컬)
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
```

> `#287` 은 `origin/source` 와 공통 조상이 아니다 — `--allow-unrelated-histories` 는 쓰지 않는다(전 파일 add/add 충돌). 위처럼 병합 1회 + `--ours` + 2줄 append 로 끝낸다.

### 3-2. `--theirs` 로 끝나는 5단계 (상위집합 채택)

병합 충돌이 나면 **곧바로 상대(병합 대상 PR) 판본을 채택**한다(둘 다 그 PR 이 앞 PR 의 내용을 포함한 상위집합).

```bash
# 7) #294 (160-A) — tests/149a_meta/test_149a_meta_deltas.py · docs/159a-auto-sync-meta.workflow.yml
git checkout --theirs tests/149a_meta/test_149a_meta_deltas.py docs/159a-auto-sync-meta.workflow.yml
git add tests/149a_meta/test_149a_meta_deltas.py docs/159a-auto-sync-meta.workflow.yml

# 11) #299 (162-A 마무리) — docs/160a-release-merge-commands.md (add/add)
git checkout --theirs docs/160a-release-merge-commands.md && git add docs/160a-release-merge-commands.md

# 13) #302 (164-A) — docs/160a-release-merge-commands.md (add/add) — scripts/build.py 는 §3-3 수동
git checkout --theirs docs/160a-release-merge-commands.md && git add docs/160a-release-merge-commands.md

# 14) #303 (165-A) — scripts/validate_account_optimizer.py (add/add, #303 이 --builds-check 확장 상위집합)
git checkout --theirs scripts/validate_account_optimizer.py && git add scripts/validate_account_optimizer.py

# 15) #305 (166-A) — data/tft/meta.json · scripts/validate_account_optimizer.py (#300·#303 판본 기반 상위집합)
git checkout --theirs data/tft/meta.json scripts/validate_account_optimizer.py
git add data/tft/meta.json scripts/validate_account_optimizer.py
```

### 3-3. `#302` — `scripts/build.py` (content 충돌 · 둘 다 유지)

`#297` 은 `copy_pr274_meta_data()` **아래**에 `# 162-A: LoL 듀오 시너지 SSOT` 블록(`LOL_DUO_SYNERGY_REL` + `copy_lol_duo_synergy_data()`)을 추가하고 `main()` 의 `copy_pr274_meta_data()` 호출 다음에 `copy_lol_duo_synergy_data()` 를 넣었다.
`#302` 도 **같은 두 지점**에 `# 164-A: 선택 산출물 정적 복사` 블록(`OPTIONAL_STATIC_DATA_FILES` + `copy_optional_static_data()`)과 `main()` 호출 `copy_optional_static_data()` 를 넣었다.

해소 결과(실측 — 두 충돌 hunk 를 이렇게 합친다):

1. 함수 구역 — 두 블록을 순서대로 **둘 다** 둔다(HEAD `#297` 블록 다음에 `# --------------------------------------------------------------------------- #` 구분선 + `#302` 블록):

```python
# --------------------------------------------------------------------------- #
# 162-A: LoL 듀오 시너지 SSOT — 무결성 검증 후 dist/data/lol/duo-synergy.json 복사
# --------------------------------------------------------------------------- #
LOL_DUO_SYNERGY_REL = "data/lol/duo-synergy.json"
def copy_lol_duo_synergy_data(...): ...
    return {"copied": [rel], "waiting": []}


# --------------------------------------------------------------------------- #
# 164-A: 선택 산출물 정적 복사 — `if path.exists():` 가드(없으면 조용히 건너뜀)
# --------------------------------------------------------------------------- #
OPTIONAL_STATIC_DATA_FILES = (...)
def copy_optional_static_data(...): ...
    return {"copied": copied, "skipped": skipped}
```

2. `main()` 호출부 — 두 줄을 **둘 다** 둔다:

```python
    copy_pr274_meta_data()
    # 162-A: LoL 듀오 시너지 SSOT(duo-synergy.json·champion_reverse_index) 검증 후 복사.
    copy_lol_duo_synergy_data()
    # 164-A: 패치 요약 SSOT 등 선택 산출물 — if path.exists(): 가드로 있는 것만 복사.
    copy_optional_static_data()
    generated = site.build_generated_data()
```

- 해소 후 `python3 -m py_compile scripts/build.py` 로 문법 확인 · `grep -c '^<<<<<<<\|^=======\|^>>>>>>>' scripts/build.py` → 0.
- **177-A 메모**: 이 때 들어간 `generated = site.build_generated_data()` 앵커 다음에, 순서 17 `#314`(168-B)가 이미 `if importlib.util.find_spec("build_data_manifest") is not None: import build_data_manifest; build_data_manifest.write_manifest()` 가드 1줄을 **자동으로 배선**한다(실측: 결합 트리 `scripts/build.py` L7596~7599). 170-A §7-3 의 수동 1줄 배선은 **더 이상 하지 않는다**(§7-5).

### 3-4. `#309` — `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` (2파일 · 둘 다 유지 · 신규)

- 실측: `#295` 병합 뒤 `#309`(`e4ebfd6c`)를 병합하면 `lol-solo.css`(1개 hunk) · `nexa-132b.css`(1개 hunk)만 CONFLICT. `site/extra/{lol,silver-palace,tft}/index.html` · `site/static/js/{lol-solo,nexa-132b}.js` · `nextjs-app/...` 은 자동 병합.
- 원인: 두 PR 모두 `origin/source` 기준 파일 끝에 각자 블록을 덧붙였다(`#295` 158-B/159-B 블록 · `#309` 161-B~163-B 블록).
- **해소 원칙**: **둘 다 유지** — HEAD 블록 다음에 빈 줄 하나와 `#309` 블록을 이어 붙인다(겹치는 선택자 없음 · 순서 무관).

```bash
git merge --no-ff --no-commit origin/feat/161-163b          # → UU lol-solo.css, UU nexa-132b.css
python3 - <<'EOF'
from pathlib import Path
for f in ("site/static/css/lol-solo.css", "site/static/css/nexa-132b.css"):
    p = Path(f); lines = p.read_text(encoding="utf-8").split("\n"); out = []; i = 0
    while i < len(lines):
        if lines[i].startswith("<<<<<<<"):
            head = []; theirs = []; i += 1
            while not lines[i].startswith("======="): head.append(lines[i]); i += 1
            i += 1
            while not lines[i].startswith(">>>>>>>"): theirs.append(lines[i]); i += 1
            i += 1
            out.extend(head); out.append(""); out.extend(theirs)   # 둘 다 유지(HEAD → #309)
        else:
            out.append(lines[i]); i += 1
    p.write_text("\n".join(out), encoding="utf-8")
EOF
grep -c '^<<<<<<<\|^=======\|^>>>>>>>' site/static/css/lol-solo.css site/static/css/nexa-132b.css   # 0 0 이어야 함
git add site/static/css/lol-solo.css site/static/css/nexa-132b.css
git commit --no-edit
```

- 해소 후 확인: `grep -c 'lsx-duo-search' site/static/css/lol-solo.css`(≥1) · `grep -c 'nx163-favbar' site/static/css/nexa-132b.css`(≥1) — 양쪽 블록이 모두 남아야 한다(실측 1·3).

### 3-5. `#313` (170-A) — `tests/113a/test_113a_migration_map.py` (1파일 · `--theirs`)

- 실측: `#291` 병합 뒤 `#313` 을 병합하면 이 파일 1개만 CONFLICT. `#313` 은 `#291`(158-A) 판본을 기반으로 #305(+79키=822)·#299(ANANTA 편입)·#294(docs 운영 SQL)·#303/#306(supabase 참조) 기준선을 얹은 상위집합이다.

```bash
git checkout --theirs tests/113a/test_113a_migration_map.py && git add tests/113a/test_113a_migration_map.py
```

- 해소 후: `python3 tests/113a/test_113a_migration_map.py` — **결합 트리 실측 138 passed · 4 failed**(#314 170~176-B JS 추가 + #326 179-A `supabase` 참조로 스냅샷 드리프트 — §7-6).

### 3-6. `#316` (173-A) — `nextjs-app/src/app/api/events/search/route.ts` (1파일 · **`#307` + `#316` 2 PR 결합**)

- 실측: `#307`(168-A · 레이트리밋·보안 헤더) 병합 뒤 `#316`(173-A · `game_slug`)을 병합하면 **이 파일 1개만** CONFLICT(1개 hunk — 상단 주석 + import 블록). **본문(아래 코드)은 자동 병합**되어 양쪽 기능이 모두 들어온다.
- 원인: 두 PR 이 같은 위치에서 (a) 파일 머리 주석에 각자 1블록을 추가, (b) import 를 각자 추가했다.
  - `#307`(HEAD): `* · 168-A: 공용 레이트 리밋(events_search · 분당 120) … 보안 헤더 …` + `withSecurityHeaders` · `enforceRateLimit` import
  - `#316`: `* · 173-A: 선택 필드 game_slug …` + `containsPii, sanitizeQuery` import
- **해소 원칙(양쪽 모두 유지)**: 머리 주석은 **168-A 2줄 다음에 173-A 3줄**을 둘 다 남기고, import 는 **5줄 모두** 남긴다(아래가 실측 해소 결과 그대로):

```ts
 * · 168-A: 공용 레이트 리밋(events_search · 분당 120) 초과 시 429 rate_limited + Retry-After,
 *   모든 응답에 보안 헤더(X-Content-Type-Options·Referrer-Policy 등)를 붙인다.
 * · 173-A: 선택 필드 `game_slug`(게임 허브 slug) — 화이트리스트 `^[a-z0-9-]+$` · 1~40자만 저장하고,
 *   미전달·비문자열·형식 위반·PII 형태(예: 숫자·하이픈만으로 된 `010-1234-5678`)는 null 로 저장한다
 *   (006_analytics_dimensions.sql CHECK 와 같은 정규식 + search.ts PII 가드 한 번 더).
 *   형식이 잘못돼도 검색 이벤트 자체는 그대로 저장한다 — 게임 차원만 비운다(202 계약 유지).
 */
import { NextResponse } from "next/server";
import { recordSearchEvent } from "@/lib/analytics";
import { withSecurityHeaders } from "@/lib/cache-headers";
import { enforceRateLimit } from "@/lib/rate-limit";
import { containsPii, sanitizeQuery } from "@/lib/search";
```

- 자동 병합으로 유지되는 본문(반드시 확인): `const limit = enforceRateLimit(request, "events_search");` · `fail(429, "rate_limited", limit.headers)` · `const okHeaders = withSecurityHeaders({ ...NO_STORE, ...limit.headers });` · `function readGameSlug(...)`(`GAME_SLUG_PATTERN` · `MAX_GAME_SLUG_LEN` · `containsPii`) · `const gameSlug = readGameSlug(body.game_slug);` · `recordSearchEvent({ …, game_slug: gameSlug })` · `headers: okHeaders` (202 응답 3곳·오류 응답). **`headers: NO_STORE` 202 응답은 이제 없다** — `#307` 레이트리밋·보안 헤더가 202 응답까지 덮는다.
- 자동 병합 뒤 해소 명령 예 (rebase 후 한 번):

```bash
git merge --no-ff --no-commit origin/feat/173a-analytics-dimensions-006
# → CONFLICT (content): nextjs-app/src/app/api/events/search/route.ts  (1 hunk: 머리 주석+import)
python3 - <<'EOF'
from pathlib import Path
p = Path("nextjs-app/src/app/api/events/search/route.ts")
lines = p.read_text(encoding="utf-8").split("\n"); out = []; i = 0
while i < len(lines):
    if lines[i].startswith("<<<<<<<"):
        head = []; theirs = []; i += 1
        while not lines[i].startswith("======="): head.append(lines[i]); i += 1
        i += 1
        while not lines[i].startswith(">>>>>>>"): theirs.append(lines[i]); i += 1
        i += 1
        hdoc  = [l for l in head   if l.startswith(" * · 168-A") or l.startswith(" *   ")]
        tdoc  = [l for l in theirs if l.startswith(" * · 173-A") or l.startswith(" *   ")]
        out.extend(hdoc); out.extend(tdoc); out.append(" */")
        out.append('import { NextResponse } from "next/server";')
        out.append('import { recordSearchEvent } from "@/lib/analytics";')
        out.append('import { withSecurityHeaders } from "@/lib/cache-headers";')
        out.append('import { enforceRateLimit } from "@/lib/rate-limit";')
        out.append('import { containsPii, sanitizeQuery } from "@/lib/search";')
    else:
        out.append(lines[i]); i += 1
p.write_text("\n".join(out), encoding="utf-8")
EOF
grep -c '^<<<<<<<\|^=======\|^>>>>>>>' nextjs-app/src/app/api/events/search/route.ts   # 0
# 양쪽 기능 확인 — 모두 1 이상이어야 함
grep -c 'enforceRateLimit\|withSecurityHeaders\|okHeaders' nextjs-app/src/app/api/events/search/route.ts
grep -c 'readGameSlug\|game_slug: gameSlug\|containsPii' nextjs-app/src/app/api/events/search/route.ts
git add nextjs-app/src/app/api/events/search/route.ts && git commit --no-edit
cd nextjs-app && npx tsc --noEmit        # 오류 0 (Node 의존성 설치 환경)
```

- **실측 메모 1** — `#319`(173-A 보완)의 패치 `tests/173a_part2/patches/173a_316_node_harness_307_imports.patch` 는 `#307` 병합 판본 `route.ts`(위 5 import)를 테스트 하네스가 스텁으로 삼도록 맞춘다 — §7-4 와 함께 적용한다(패치 전 `tests/173a` 2 failed → 패치 후 28 passed · `tests/149a` 007 1줄 패치까지 적용 시).
- **실측 메모 2** — `tests/149a/test_149a_nextjs_backend.py` 는 `#316` 이 006 을 허용 목록에 추가하며 `required`/`optional` 집합 구조로 바꿨고, `#321`(175-A)의 `007_alert_subscriptions.sql` 이 목록 밖이라 `DocsAndGuardTests::test_primary_migration_lives_under_nextjs_app_only` **1 failed** → §7-3 패치로 해소.
- **실측 메모 3** — `tests/169a`(`scripts/test_disaster_recovery.py` 시나리오 ②)가 202 응답 줄을 `headers: NO_STORE` 로 글자 그대로 검사해 `#307`+`#316` 결합 트리에서 4 failed → §7-4 `#319` 패치로 해소(18 passed).

---

## 4. 병합 실행 (승인 후에만 · 지금 실행 금지)

Draft PR 은 그대로 병합할 수 없으므로 `gh pr ready` 로 먼저 해제한다. `source` 로의 병합은 `deploy-pages.yml` 운영 배포를 유발한다.
**순서 고정** — §1 의 41단계: `288 → 287 → 289 → 290 → 291 → 292 → 294 → 296 → 297 → 295 → 299 → 300 → 302 → 303 → 305 → 309 → 314 → 315 → 307 → 308 → 304 → 306 → 293 → 298 → 301 → 310 → 311 → 312 → 313 → 316 → 317 → 318 → 319 → 321 → 320 → 322 → 323 → 324 → 325 → 326 → 177-A(#327)`.

### 4-1. 전체 실행 순서 (한눈에 · 승인 후)

| # | 실행 | 방식 |
|---|---|---|
| 1 | `#288` | `gh pr ready 288` → `gh pr merge 288 --merge` |
| 2 | `#287` | **§3-1 로컬 merge 해소 → `git push origin HEAD:source`** (`gh pr merge` 불가 — 충돌) |
| 3 | `#289` | `gh pr merge 289 --merge` |
| 4 | `#290` | `gh pr merge 290 --merge` |
| 5 | `#291` | `gh pr merge 291 --merge` (저장 오버레이 번들 35,944 / 37,557 / 31,536 정상화) |
| 6 | `#292` | `gh pr merge 292 --merge` |
| 7 | `#294` | **로컬 merge → §3-2 `--theirs` 2파일 → commit → push** |
| 8 | `#296` | `gh pr merge 296 --merge` |
| 9 | `#297` | `gh pr merge 297 --merge` |
| 10 | `#295` | **선행: §6-1 `og:image:alt` 1줄 수정(PR #295 브랜치에 커밋)** → `gh pr merge 295 --merge` |
| 11 | `#299` | **로컬 merge → §3-2 `--theirs` 1파일 → commit → push** |
| 12 | `#300` | `gh pr merge 300 --merge` |
| 13 | `#302` | **로컬 merge → §3-2 doc `--theirs` + §3-3 `build.py` 둘 다 유지 → commit → push** |
| 14 | `#303` | **로컬 merge → §3-2 `--theirs` 1파일 → commit → push** |
| 15 | `#305` | **로컬 merge → §3-2 `--theirs` 2파일(`data/tft/meta.json`·`validate_account_optimizer.py`) → commit → push** |
| 16 | `#309` | **로컬 merge → §3-4 CSS 2파일 둘 다 유지 → commit → push** |
| 17 | `#314` | `gh pr ready 314` → `gh pr merge 314 --merge` (**`ea319188` 갱신분 · 충돌 0** · ⚠ §6-2 CLS 회귀는 **미해소** 상태로 들어온다 — §6-2 확인 후 진행) |
| 18 | `#315` | `gh pr merge 315 --merge` |
| 19 | `#307` | `gh pr merge 307 --merge` (병합 후 `#314` 가드가 manifest 를 자동 생성) |
| 20 | `#308` | `gh pr merge 308 --merge` |
| 21 | `#304` | `gh pr merge 304 --merge` |
| 22 | `#306` | `gh pr merge 306 --merge` |
| 23 | `#293` | `gh pr merge 293 --merge` |
| 24 | `#298` | `gh pr merge 298 --merge` |
| 25 | `#301` | `gh pr merge 301 --merge` |
| 26 | `#310` | `gh pr merge 310 --merge` |
| 27 | `#311` | `gh pr merge 311 --merge` (172-A · `analytics_weekly_executive.sql`) |
| 28 | `#312` | `gh pr merge 312 --merge` (171-A · `overlay-app/desktop/**`) |
| 29 | `#313` | **로컬 merge → §3-5 `--theirs` 1파일(`tests/113a/test_113a_migration_map.py`) → commit → push** |
| 30 | `#316` | **로컬 merge → §3-6 `route.ts` `#307`+`#316` 결합 → commit → push** |
| 31 | `#317` | `gh pr merge 317 --merge` |
| 32 | `#318` | `gh pr merge 318 --merge` (174-A · `auto_refresh_stale_hubs.py`·`audit_seo_schema_rich.py`·`docs/174a-supabase-backup-and-rollback.md`) |
| 33 | `#319` | `gh pr merge 319 --merge` (173-A 보완 · `/api/events/pageview` · 패치 4종) |
| 34 | `#321` | `gh pr merge 321 --merge` (175-A · 통합 검색 · 007) |
| 35 | `#320` | `gh pr merge 320 --merge` (176-A · ANANTA·가챠 검증기) |
| 36 | `#322` | `gh pr merge 322 --merge` (Antigravity 175~177-C · 충돌 0) |
| 37 | `#323` | `gh pr merge 323 --merge` (Antigravity 178~179-C · 충돌 0 · 문서·테스트 3파일) |
| 38 | `#324` | `gh pr merge 324 --merge` (178-A · `scripts/check_s5_videogame_genre.py` · 충돌 0) |
| 39 | `#325` | `gh pr merge 325 --merge` (Antigravity 180~181-C · 문서·테스트 4파일 · 충돌 0) |
| 40 | `#326` | `gh pr merge 326 --merge` (179-A · `scripts/prelaunch_preflight_final.py` · 충돌 0) |
| 41 | 177-A (**#327**) | `gh pr ready 327` → `gh pr merge 327 --merge` (신규 문서·테스트만 · 충돌 0) |
| 42 | §7 후속 패치·재생성 | ① **§7-4 `#319` 패치 4종 적용**(`tests/169a`·`tests/166a`·`tests/158a`·`tests/173a`) → 커밋·push ② **§7-3 `tests/177a/patches/149a_allow_007_alert_subscriptions.patch` 적용** → 커밋·push ③ **§7-2 `python3 scripts/build_patch_digest.py --write`** → 커밋·push — 모두 **병합과 별도 커밋** |
| 43 | §8 배포 검증 | 운영 배포 완료 뒤 `verify_live_deployment.py --url https://goldmir-95.github.io` · `day1_launch_verify.py --url …` → 이후 `docs/177a-launch-72h-playbook.md` 개시 |

- 충돌 9단계(2·7·11·13·14·15·16·29·30)는 모두 **로컬 worktree 에서 `git merge --no-ff --no-commit origin/<pr 브랜치>` → 해소 → `git commit` → `git push origin HEAD:source`** 로 처리한다. push 후 PR 은 자동으로 Closed 된다(`mergedAt` 표시가 필요하면 `gh pr comment <n> --body "로컬 병합 해소 커밋으로 반영(<sha>)"`).
- 충돌 0 단계는 GitHub 병합 루프로 처리한다:

```bash
REPO=GoldMir-95/goldmir-95.github.io
for n in 288 289 290 291 292 296 297 300 314 315 307 308 304 306 293 298 301 310 311 312 317 318 319 321 320 322 323 324 325 326 327; do
  # ⚠ 이 루프만 돌리면 순서가 깨진다 — §4-1 전체 순서표를 그대로 따른다(287/294/299/295/302/303/305/309/313/316 은 별도).
  gh pr ready "$n" -R "$REPO"
  gh pr merge "$n" -R "$REPO" --merge            # --delete-branch 는 쓰지 않는다(역추적 보존)
  git fetch origin source && git checkout -B source origin/source
  python3 scripts/build.py --clean && python3 scripts/check_build.py
  python3 tests/run_js_tests.py
done
```

- 모든 병합 단계 뒤(특히 5 `#291` · 10 `#295` · 11 `#299` · 13 `#302` · 15 `#305` · 16 `#309` · 17 `#314` · 19 `#307` · 30 `#316`)에 로컬 검증 3종을 다시 돌린다:

```bash
git fetch origin source && git checkout -B source origin/source
python3 scripts/build.py --clean && python3 scripts/check_build.py
python3 tests/run_js_tests.py
```

- 10 `#295` 병합 체크: `grep -n 'og:image:alt\|og:title' site/extra/ananta/index.html` — `og:image:alt` == `og:title` == `ANANTA(무한대) 허브 | NEXA` 여야 통과(§6-1).
- 11 `#299` 병합 체크: `build.py --clean` 로그 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` · `check_build.py` 오류 0 · `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` 존재.
- 13 `#302`·14 `#303`·15 `#305` 병합 뒤: `python3 scripts/validate_account_optimizer.py --check` · `--builds-check` · `--tft-check` OK (`#305` tft 체크에 오버레이 3종 < 50KB 포함) · `python3 scripts/audit_i18n_parity.py --check` OK(키 822) · `python3 scripts/build_overlay_bundle.py --check` OK · `python3 scripts/ops_health_digest.py` rc 0.
- 17 `#314` 병합 뒤: `dist/data/manifest.json` 생성 확인(§7-5) · `pytest tests/164b ... tests/175-176b -q` · **CLS 5대 회귀가 남아 있으므로 `tests/175c` 는 HOLD** — 런칭 직전이면 뮤즈 174-B 제출·해소를 먼저 기다린다(§6-2).
- 19 `#307` 병합 뒤: `python3 scripts/build_data_manifest.py --check` OK(11개 JSON) · `pytest tests/168a -q`.
- 30 `#316` 병합 뒤: `pytest tests/173a tests/149a -q` (149a 1 failed → §7-3 패치) · `npx tsc --noEmit` 0 오류 · `pytest tests/169a -q` 4 failed → §7-4 패치.
- 33 `#319` 병합 뒤: `pytest tests/173a_part2 -q` (18 passed · 1 skipped) · `python3 tests/173a_part2/verify_residual_fixes.py --check-refs` → `RESULT: PASS` (실측).
- 36 `#322` 병합 뒤: `pytest tests/175c tests/176c -q`.
- 37~40 `#323`~`#326` 병합 뒤: `pytest tests/178c tests/178a tests/180c tests/181c tests/179a -q` (실측 4+16+4+4+26 = **54 passed**).

> ⚠ 160-A 이후 할 일(병합과 별개 · 사람이 GitHub 웹에서):
> ① `.github/workflows/auto-sync-meta.yml` 설치는 `docs/159a-auto-sync-meta.workflow.yml` 초안을 GitHub 웹에서 복사(연결된 GitHub App 에 `workflows` 권한이 없다).
> ② 운영 DB 적용: **§9 순서**(`001` → `143a` → `003` → `004` → `005` → `006` → `007`). 174-A 문서 기준 **실제 Supabase 프로젝트 적용 이력은 아직 없다(미적용)** — 적용은 운영자 승인 후.
> ③ Next.js/Vercel 라우트(#307 레이트리밋·보안 헤더 · #316 `game_slug` · #319 `pageview` · #321 `unified`·`alerts`)는 Vercel 배포에서만 동작 — 정적 GitHub Pages 는 `/api/health` 등이 404 이므로 §8 폴백 스모크로 판정한다.

---

## 5. 구형 PR close 명령 (승인 후에만 · 지금 실행 금지 · 55건)

`gh pr close` 는 코드·커밋을 지우지 않으며 브랜치 ref 도 남는다(`--delete-branch` 쓰지 않음). 목록은 170-A 와 동일(96건 재실측에서 A 32 · B 22 · D 1 모두 존재 확인).

```bash
REPO=GoldMir-95/goldmir-95.github.io

# A군 — source 반영 완료 (32건: #252~#281 · #284 · #286)
for n in $(seq 252 281) 284 286; do
  gh pr close "$n" -R "$REPO" \
    --comment "source(d6fb7c82)에 이미 통합·반영 완료됨(PR #282 0d3ed756 / c47f9d6c). 177-A 최종 런북 vFinal(docs/177a-master-merge-runbook-vfinal.md)에 따라 close합니다."
done

# B군 — 구 통합 사이클 stale (22건)
for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do
  gh pr close "$n" -R "$REPO" \
    --comment "구 통합 사이클(integration/026-home-tools, 12-19~22) 대상 stale Draft 입니다. 현 source(d6fb7c82) 기준으로 대체 완료되어 177-A 최종 런북 vFinal(docs/177a-master-merge-runbook-vfinal.md)에 따라 close합니다."
done

# (선택) D군 — C군 병합 확인 후 #283 superseded close
gh pr close 283 -R "$REPO" \
  --comment "회귀 3종 호환·150-A 런북 K1:M1 정정은 158-A(#291)·160-A(#294)가 최신 source(d6fb7c82) 기준으로 반영했습니다. 남은 고유 문서(docs/156a-final-merge-runbook-v2.md·tests/156a)는 별도 확인 후 superseded 로 close 합니다."
```

- 목록(55건): **A 32** = `252`~`281`(30) + `284` + `286` · **B 22** = `69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129` · **D 1** = `283`.
- **C군 40건(`#287`~`#326`) + 177-A(`#327`)은 close 루프에 넣지 않는다.** 권장: **A·B군 54건 먼저 close** → C군은 병합, D군 `#283` 은 C군 병합 확인 후 close.
- close 후 남는 열린 PR = C군 40건 + 177-A + D군 `#283` = **42건** (96 − 54 = 42 → D 까지 close 시 41건). C군 40건 + 177-A 병합 후 = **0건**(#283 닫으면 0).
- 실행 전 미리보기(원격 무변경):

```bash
gh pr list -R "$REPO" --state open --limit 100 --json number,baseRefName,mergeable,mergeStateStatus,isDraft \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .mergeStateStatus, .isDraft] | @tsv'
```

---

## 6. ⚠ 선행 필수 체크 2종 (병합 전 반드시)

### 6-1. PR #295 `site/extra/ananta/index.html` `og:image:alt` 1줄 (수정 필수 · **미해소 확인**)

- **현재 상태(22:44 KST 실측 · 170-A 와 동일)**: PR #295(`feat/158-159b`, head `bc3350a1fac515f75cb9ae216273c1a3e95b0de0`)의 `site/extra/ananta/index.html`
  - `og:title` = `ANANTA(무한대) 허브 | NEXA` · `og:image:alt` = `NEXA ANANTA 허브` ← **불일치**
- **뮤즈 174-B 반영 여부 실측(22:44 KST): 미반영.** 열린 PR 중 `174-B` 단독 PR 없음 · `#314` 22:24:59 KST 갱신(`ea319188`, 170~176-B 누적)의 41개 변경 파일에도 `site/extra/ananta/index.html` 은 **없다**(#314 브랜치에는 `#295` 의 ANANTA 페이지 자체가 없다). → `og:image:alt` 는 여전히 1줄 불일치다.
- **가드 규칙(실측)**: `scripts/check_build.py::check_seo_071f` 는 모든 HTML 에서 `og:image:alt` == `og:title` 을 요구한다(불일치 시 `… og:image:alt가 페이지 제목과 다름 … (071-F)` 오류). `scripts/build.py` 의 자동 보정은 `content="NEXA"` 일 때만 `og:title` 로 바꾸므로 `"NEXA ANANTA 허브"` 는 그대로 남는다.
- **왜 지금은 안 터지나**: `#295` 단독으로는 ANANTA 가 아직 `EXTRA_APPS` 에 편입되지 않아 이 HTML 이 `dist` 로 복사되지 않는다 → CI 통과. **`#299`(162-A 마무리 · `data/apps.json` `#tab-calc`)가 병합되는 순간 ANANTA 가 자동 편입 → `check_build.py` 오류 1 → CI 실패.**
- **수정안(둘 중 하나 · `site/**` 는 177-A 권한 밖이라 PR #295 브랜치에서 1줄 수정 필요)**: ① `og:image:alt` content 를 `ANANTA(무한대) 허브 | NEXA` 로 맞춘다 **또는** ② `og:image:alt` 줄을 지운다(→ `build.py` 가 `og:title` 로 자동 주입).
- **검증(177-A 스크래치 워크트리 실측)**: `#295` 병합 직후 1안으로 고친 뒤 C군 40건 전부를 §1 순서로 병합한 트리에서 `python3 scripts/build.py --clean` exit 0 · `python3 scripts/check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) 확인.
- **결합 트리 후속 정합(신규)**: 그 뒤 `validate_ananta_launch_ready.py`(176-A)의 `ananta_hub.html_basics` 는 `href="{{BASE}}/ko/"` 패턴을 기대하지만 실제 허브·`scripts/build.py::extra_app_contract_missing`("허브 홈 링크")의 계약은 `href="{{BASE}}/"` 다 → **결합 트리에서 FAIL 1**. 176-A 검증기의 기준선 갱신 대상(§7-6).

```bash
# (승인 후) PR #295 브랜치에서 1줄 수정 예시 — 1안
git fetch origin feat/158-159b && git checkout -B pr295-fix origin/feat/158-159b
python3 - <<'EOF'
from pathlib import Path
p = Path("site/extra/ananta/index.html")
old = '<meta property="og:image:alt" content="NEXA ANANTA 허브">'
new = '<meta property="og:image:alt" content="ANANTA(무한대) 허브 | NEXA">'
s = p.read_text(encoding="utf-8")
assert s.count(old) == 1
p.write_text(s.replace(old, new, 1), encoding="utf-8")
EOF
git add site/extra/ananta/index.html && git commit -m "fix(ananta): og:image:alt 를 og:title 과 일치(1줄) — #295"
git push origin HEAD:feat/158-159b
```

### 6-2. PR #315가 포착한 후행 JS 위젯 5대 CLS 회귀 (HOLD · **미해소 확인**)

- **실측 출처**: `docs/172c-final-launch-signoff.md` (PR #315 170~172-C · 2026-12-27 19:38 KST · PR `#309`+`#314` 결합 Playwright 14케이스, Dark/Light 동일).

| 경로 | 뷰포트 | CLS (Dark=Light) | 최대 LCP | 판정 |
|---|---:|---:|---:|---|
| `/lol/` | 390px | **`0.6758`** | 860ms | **HOLD (회귀 검출)** |
| `/silver-palace/` | 360px | **`0.6513`** | 552ms | **HOLD (회귀 검출)** |
| `/tft/` | 390px | **`0.4076`** | 492ms | **HOLD (회귀 검출)** |
| `/tft/` | 1280px | **`0.1725`** | 552ms | **HOLD (회귀 검출)** |
| `/lol/` | 1280px | **`0.1410`** | 1,024ms | **HOLD (회귀 검출)** |

  - 참고(회귀 아님): `/silver-palace/` 1280px `0.0988` PASS · `/ko/` 390px `0.1955` 도 HOLD(회귀 5대 외). 오버플로 `0px` · `pageerror 0건` · LCP 최대 `1,024ms` 는 14/14 PASS.
- **원인(실측)**: PR `#309`·`#314`가 추가한 후행 JS 위젯(`nexa-164-165b.js` 의 패치 3줄 요약·킬러 카운터 TOP3·육성 빌드 카드 등)이 첫 페인트 이후 DOM 을 삽입한다 — 결합 트리 `site/static/js/nexa-164-165b.js` **L155~156** 이 `main.insertBefore(wrap, anchor)` / `main.insertBefore(wrap, main.firstChild)` 로 본문 **상단**에 끼워 넣고, 초기 HTML 에 높이 예약 슬롯(`min-height` + `contain: layout style`)이 없다. `nexa-170-171b.js`(L111 `footer.parentNode.insertBefore`) · `nexa-172b.js`(L216~217 `home.insertBefore`)도 같은 패턴이지만 위 5개 경로의 직접 원인은 `#309`+`#314` 위젯이다(#315 원문).
- **뮤즈 174-B 반영 여부 실측(22:44 KST): 미반영.** ① `174-B` 단독 PR 미제출 ② `#314` 갱신 `ea319188` 의 `01060f19..ea319188` diff 20파일(170~176b CSS/JS 신규·`chrome.js`·`base.html`·docs·tests)에는 `site/static/js/nexa-164-165b.js`·CSS 슬롯 예약 수정이 **없다** — 즉 `insertBefore` 코드 그대로다. ③ `#314` 갱신분은 `nexa-170-171b.js`·`nexa-172b.js`·`nexa-175-176b.js` 를 더했을 뿐이라 5대 경로의 기존 회귀는 **그대로 남는다**(재측정은 뮤즈 174-B 합류 후 `tests/175c` 로).
- **해소 규칙(뮤즈 174-B · Issue #22)**: 상단 위젯은 HTML 에 고정 슬롯(`<div class="nx-slot-..." style="min-height:...;contain:layout style">`)을 미리 예약하거나, 기존 본문 아래쪽(하단 섹션/아코디언/드로어 내부)에만 렌더링해 초기 뷰포트 레이아웃 시프트를 0으로 만든다. **목표 DoD: 5개 경로 전수 CLS < 0.05 (실측 기준 < 0.1)**.
- **검증**: 뮤즈 174-B 합류 후 `pytest tests/175c/test_175c_hold_cleared_cls_gate.py -q` + 실브라우저 5회 반복 실측(5개 경로 전수 `CLS < 0.1`) → `docs/177c-unconditional-go-signoff.md` HOLD 해제 후 최종 UNCONDITIONAL GO.
- **177-A 판단**: `#314` 는 이 상태로 (§1 순서 17) 병합 가능하지만 **런칭 배포 GO 조건은 아니다** — 사용자 승인·운영 배포 전에 174-B 해소 여부를 확인한다.

---

## 7. 병합 후 게이트 · 재생성 · 잔여 정합 (C군 40건 + §6-1 1줄 + §7-3·§7-4 패치 결합 실측)

### 7-1. 결합 트리 실측 결과 (`d6fb7c82` + C군 40건 · §3 해소 9단계 · §6-1 1줄 · §7-3·§7-4 패치 적용 · `build_patch_digest.py --write` 후)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | **exit 0** |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 123개 · HTML 162개) |
| `python3 tests/run_js_tests.py` | **exit 0** (`모든 스크립트 동작 확인`) |
| `python3 scripts/build_overlay_bundle.py --check` | OK — `tft.json` 35,944 B · `lol.json` 37,557 B · `silver-palace.json` 31,536 B · 전부 < 51,200 B |
| `python3 scripts/validate_account_optimizer.py --check` / `--builds-check` / `--tft-check` | OK — 캐릭터 20명 · 빌드 verified 19/unverified 1 · 덱 11 · 빌드업 44(33/11) · 초밥 11(2/9) · 오버레이 3종 < 50KB |
| `python3 scripts/audit_i18n_parity.py --check` | OK — 키 **822** · 셀 2466/2466 · 누락 0 |
| `python3 scripts/sync_lol_duo_synergy.py --check` | OK — 432쌍 · verified 432 · 역인덱스 173챔피언 |
| `python3 scripts/sync_lol_matchups.py --check` | OK — 챔피언 173 · 매치업 1038건 · 패치 16.24 |
| `python3 scripts/sync_tft_meta.py --check` / `compute_meta_deltas.py --check` | OK (오류 0건 · `baseline_required=False`) |
| `python3 scripts/build_data_manifest.py --check` | OK — `11개 JSON 일치 (manifest 11항목)` (`dist/data/manifest.json` = #314 168-B 가드가 자동 생성) |
| `python3 scripts/build_patch_digest.py --check` | 적용 전 ❌ FAIL(rc 1) → **§7-2 `--write` 1회** → rc 0 |
| `python3 scripts/auto_refresh_stale_hubs.py --dry-run --json` | rc 0 · `status: dry_run` · ok true · `lol`·`tft` fresh(13일 남음) · **`silver-palace` due_soon(경과 12일 · 남은 2일 · due true · manual_hubs)** — §7-7 |
| `python3 scripts/audit_seo_schema_rich.py --json` | rc 0 · **errors 0 · warnings 1**(S5 `VideoGame` genre) · infos 2 · 161쪽 감사(HTML 162) |
| `python3 scripts/verify_gacha_calculators_math.py --json` | rc 0 · **PASS_WITH_UNVERIFIED** — 계산기 6 · PASS 28 · UNVERIFIED 2 · FAIL 0 |
| `python3 scripts/validate_ananta_launch_ready.py --json` | ❌ rc 1 · **PASS 7 · PENDING 2 · FAIL 2**(결합 트리 — §7-6) |
| `python3 tests/173a_part2/verify_residual_fixes.py --check-refs` | **RESULT: PASS** (169a/166a/158a/173a 4/4 OK) |
| 결합 트리 대상 pytest 스위트 66개 디렉터리 1회 실행 | **1143 passed · 24 failed · 19 skipped · 7 errors** — 잔여 §7-6 (코드 결함 0) · 신규 `#323`~`#326` 스위트 `tests/178a`(16)·`tests/178c`(4)·`tests/179a`(26)·`tests/180c`(4)·`tests/181c`(4) = **54 passed** |
| `python3 tests/113a/test_113a_migration_map.py` (별도 실행) | **138 passed · 4 failed · 0 skipped** — §7-6 |

### 7-2. `build_patch_digest.py --check` FAIL — 원인과 재생성 (실측 · 4줄)

- 원인: `#291` 이 `data/generated/meta-deltas.json` 을 재생성해 `baseline_status.lol.baseline_required` 가 `true → false`, `games.lol.trend_counts` 가 `{new:24, same:0} → {new:0, same:24}` 로 바뀌었는데 **`#302` 의 `data/generated/patch-digest.json` 은 `source` 시점 meta-deltas(기본값 true)로 만든 것**이다(170-A 와 동일). 해소 전 `--check` rc 1 → `--write` 후 `data/generated/patch-digest.json` **4줄(+4/−4)** 갱신:
  - lol `summary_lines[2]` `baseline_required=true→false` · `data_basis.meta_deltas.baseline_required true→false` · `trend_counts.new 24→0` · `trend_counts.same 0→24`
- 해소(병합 후 1회 · **승인 후**):

```bash
python3 scripts/build_patch_digest.py --check     # FAIL 확인(rc 1)
python3 scripts/build_patch_digest.py --write     # data/generated/patch-digest.json 4줄 갱신
python3 scripts/build_patch_digest.py --check     # rc 0 확인
git add data/generated/patch-digest.json && git commit -m "chore(patch-digest): #291 meta-deltas 반영 재생성" && git push origin source
```

- 재생성 뒤 `tests/164a` 는 `test_saved_matches_recomputed`·`test_cli_check_exit_zero` 가 통과하지만 `test_meta_deltas_reflected_in_summary`(LoL `baseline_required is True` 고정)는 **재생성 전제로 후속 갱신 필요**(§7-6).

### 7-3. `tests/149a` SQL 정확 일치 목록에 `007_alert_subscriptions.sql` 1줄 추가 — **`tests/177a/patches/149a_allow_007_alert_subscriptions.patch`**

- **원인**: `#321`(175-A)이 `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` 을 추가했는데 `#316`(173-A)이 바꾼 `tests/149a/test_149a_nextjs_backend.py::DocsAndGuardTests::test_primary_migration_lives_under_nextjs_app_only` 의 `required` 집합에 007 이 없다 → 결합 트리 `tests/149a` **1 failed · 63 passed** (`nextjs-app/ 에 허용 밖 SQL 파일: ['nextjs-app/supabase/migrations/007_alert_subscriptions.sql']`) → `tests/173a::Compat149ATests::test_149a_test_suite_passes` 까지 1 failed.
- **원본 무수정 · 패치 파일만 제출**: `tests/149a/**` 는 177-A 수정 금지 영역이라 **`tests/177a/patches/149a_allow_007_alert_subscriptions.patch`** (정확히 **1줄 추가** · 대상 `tests/149a/test_149a_nextjs_backend.py` · `#316` 병합 판본이 기준)로 제출한다. `#316` 병합 후(006 줄이 있는 파일)에 적용한다.

```diff
--- a/tests/149a/test_149a_nextjs_backend.py
+++ b/tests/149a/test_149a_nextjs_backend.py
@@ -862,6 +862,7 @@ class DocsAndGuardTests(unittest.TestCase):
             "nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql",
             "nextjs-app/supabase/migrations/005_gamer_identity_cards.sql",
             "nextjs-app/supabase/migrations/006_analytics_dimensions.sql",
+            "nextjs-app/supabase/migrations/007_alert_subscriptions.sql",
         }
         optional = {"nextjs-app/supabase/analytics_weekly_executive.sql"}
         self.assertEqual(sorted(required - set(sqls)), [], "nextjs-app/ 필수 migration SQL 누락")
```

- **적용(병합 후 · 승인 후)**:

```bash
# #316·#321 병합 뒤 (tests/149a 가 006 을 포함한 required/optional 집합 판본일 때)
git apply --check tests/177a/patches/149a_allow_007_alert_subscriptions.patch
git apply tests/177a/patches/149a_allow_007_alert_subscriptions.patch
python3 -m pytest tests/149a tests/173a -q      # 실측: 92 passed
git add tests/149a/test_149a_nextjs_backend.py && git commit -m "test(149a): 007_alert_subscriptions.sql 허용 목록 1줄(175-A)" && git push origin source
```

- **실측**: 패치 전 `tests/149a` 1 failed · 63 passed / `tests/173a` 2 failed(그중 1 = 149a 호환) → 패치 후 **`tests/149a` 64 passed · `tests/173a` 28 passed**(`pytest tests/149a tests/173a -q` = **92 passed**). 스크래치 워크트리(`sim/177a-final`) 실측.
- `tests/149a` 의 `optional = {"nextjs-app/supabase/analytics_weekly_executive.sql"}`(#311 172-A)는 그대로 둔다(이미 통과).

### 7-4. `#319`(173-A 보완) 결합 트리 잔여 테스트 정합 패치 4종 적용

`#319` 는 코드를 고치지 않고 **패치 4종**을 `tests/173a_part2/patches/` 에 제출했다. 병합 후 **아래 4개를 순서대로 적용**하고 커밋한다(각 PR 소유 파일은 `#319` 가 건드리지 않았다). 적용 전 결합 트리 실측:

| 패치 파일 | 대상 파일 | 적용 전 (실측) | 적용 후 (실측) |
|---|---|---|---|
| `tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch` | `scripts/test_disaster_recovery.py` (#306) | `tests/169a` **4 failed · 14 passed** | **18 passed** |
| `tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch` | `tests/166a/test_166a_ops_health_digest.py` (#305) | `tests/166a` **2 failed · 32 passed** | **34 passed** |
| `tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch` | `tests/158a/test_158a_lol_solo_and_gate.py` (#291) | `tests/158a` **1 failed · 12 passed** | **13 passed** |
| `tests/173a_part2/patches/173a_316_node_harness_307_imports.patch` | `tests/173a/test_173a_analytics_dimensions.py` (#316) | `tests/173a` **2 failed · 26 passed** | **28 passed** *(149a 1줄 패치 §7-3 동시 적용 시)* |

```bash
# #306·#305·#291·#316 병합 뒤 · 승인 후 (실측: 4/4 git apply --check CHECK_OK)
for p in tests/173a_part2/patches/*.patch; do git apply "$p"; done
python3 -m pytest tests/169a tests/166a tests/158a tests/173a -q   # 실측 93 passed (§7-3 패치 전: 92 passed + 149a 호환 1 failed)
git add -A && git commit -m "test(173a-part2): 결합 트리 잔여 테스트 정합 패치 4종 적용 (#319)" && git push origin source
```

- 실측: 4종 모두 `git apply --check` → `CHECK_OK` · 결합 트리에서 충돌 0. `python3 tests/173a_part2/verify_residual_fixes.py --check-refs` → `RESULT: PASS`.
- 패치 정본은 173-A 보완 문서 `docs/173a-part2-residual-fixes.md` §1~§4.

### 7-5. `build_data_manifest.py` 배선 — **#314(168-B)가 이미 완료** (170-A §7-3 수동 1줄 불필요)

- 177-A 결합 트리 실측: `scripts/build.py` L7596~7599 에 `#314` 가 넣은 가드가 있다:

```python
    if importlib.util.find_spec("build_data_manifest") is not None:
        import build_data_manifest; build_data_manifest.write_manifest()  # 168-A 가이드 1줄
    else:
        print("[build] 안내: scripts/build_data_manifest.py 없음 — 데이터 매니페스트 건너뜀 (168-A 병합 후 자동 생성)")
```

- 그래서 `#307`(168-A) 병합 뒤 `python3 scripts/build.py --clean` 이 **`dist/data/manifest.json` 을 자동 생성**한다(실측: `python3 scripts/build_data_manifest.py --check` → `OK — 11개 JSON 일치 (manifest 11항목)`). **170-A §7-3 의 수동 1줄 배선은 하지 않는다.**
- 부작용: `tests/168a/test_168a_build_data_manifest.py::ManifestDocTests::test_build_py_not_modified_by_this_track` 가 **1 failed** — `build.py` 에 `build_data_manifest` 가 생겼다고 보는 168-A 단독 시절 단언이다(§7-6). 후속 갱신 대상.

### 7-6. 결합 트리 잔여 실패 24 failed + 7 errors (실측 · 코드 결함 0) + `tests/113a` 3 failed

> 결합 트리 스위트 66개 디렉터리 1회 실행: **1143 passed · 24 failed · 19 skipped · 7 errors** (`§7-2`·`§7-3`·`§7-4` 적용 후 · `#323`~`#326` 포함). `tests/113a` 는 스크립트가 import 시 `sys.exit(1)` 이라 별도 실행: **138 passed · 4 failed**.

| 스위트 | 실패/오류 | 원인(실측) | 성격 |
|---|---|---|---|
| `tests/113a` (별도) | 4 failed | ① `#314` 갱신(`ea319188`, 170~176-B JS)이 마커를 늘림 — `localStorage` 리터럴 **93 vs 기대 90** · `fetch` **10 vs 기대 7** (`nexa-168-169b.js`·`nexa-170-171b.js`·`nexa-175-176b.js` 각 +1) · `MIGRATION` 문서 JSON `env_mismatch`(허용 목록 `[79,85,87,90]` 에 93 없음) ② **`#326`(179-A) `scripts/prelaunch_preflight_final.py` 의 `supabase`/`postgres` 참조로 `refs=9`**(허용 7파일 +1 = 최대 8 초과 — 9파일째가 `prelaunch_preflight_final.py`) | 170-A 스냅샷 드리프트 — `tests/113a` 갱신 필요 |
| `tests/170a` | 1 failed (`test_113a_script_passes_in_current_tree`) | 위 `tests/113a` 4 failed 전파 | 동일 |
| `tests/147a` | 1 failed (`test_guard_blocks_pr266_minimal_page_chrome_contract`) | **source 단독(`d6fb7c82`) 기준선 결함**(169-A 때부터 동일 · 170-A 확인) | 기준선 |
| `tests/164a` | 2 failed (`test_meta_deltas_reflected_in_summary`·`Test147aEnvironmentCompat::test_147a_suite_passes_in_current_tree`) | §7-2 재생성 후 LoL `baseline_required` 가 `false` 인데 테스트는 `True` 고정 + 147a 기준선 전파 | 재생성 전제 후속 갱신 |
| `tests/168a` | 1 failed (`test_build_py_not_modified_by_this_track`) | §7-5 `#314`(168-B)가 `build.py` 에 `build_data_manifest` 가드를 배선 | 단언 갱신 |
| `tests/159a` | 1 failed (`VerifyMigrationScriptTests::test_real_repo_passes_default_and_builtin`) | SQL 목록 기대 `[001,003,004,005]` vs 실측 `+006,+007` (`#316`·`#321`) | 스냅샷 갱신 |
| `tests/160a` | 4 failed (`TestReleaseMergeRunbook::*`) | `docs/160a-release-merge-commands.md` 가 `#299`→`#302` 판본으로 대체돼 옛 문서 문구(`열린 PR 61건` 등)가 없음 | 문서 스냅샷 갱신 |
| `tests/lol_solo` | 1 failed (`test_position_counts_and_embedded_data`) | `#309` 의 `site/static/js/lol-solo.js` 가 `has('win') ? '<th>승률</th>' : ''` 를 넣어 `'<th>승률</th>' not in js` 단언과 충돌(실측 있는 챔피언만 표시하는 조건부 열 — source 단독에서는 PASS) | 162-A 테스트 × #309 후속 정합 |
| `tests/175a` | 2 failed (`NodeRuntimeHarnessTests::test_engine_runtime`·`test_search_route_runtime`) | `#297` 병합으로 `data/lol/duo-synergy.json`(432쌍)이 실제 색인에 들어와 항목 **705**(기대 273)·`lol-duos` `status: ok count 432`(기대 `missing 0`) — 하네스 하드코딩이 `#297` 병합 전 기준선. 엔진은 정상 동작(291/294·374/376 통과) | 하드코딩 기준선 갱신 |
| `tests/176a` (7 errors) · `tests/176c` (1 failed) | `validate_ananta_launch_ready.py` 결합 트리 rc 1 — **PASS 7 · PENDING 2 · FAIL 2** | ① `ananta_hub.html_basics`: 176-A 검증기는 `href="{{BASE}}/ko/"` 기대, 실제 허브·`build.py` 계약은 `{{BASE}}/` → FAIL ② `sitemap.ananta_transition`: `#295`+`#299` 로 ANANTA 가 이미 계약 충족·편입돼 "미충족→편입" 전제 시뮬레이션이 FAIL | 176-A 검증기 기준선 갱신 |
| `tests/158b`·`tests/162b`·`tests/163b`·`tests/166b`·`tests/167b` | 10 failed (`node` 10건) | 이 로컬 셸 PATH 에 `node` 없음(`FileNotFoundError: 'node'`) — `tests/175a` 는 `/workspace/tools/node/bin/node` 폴백으로 통과 | 로컬 환경 제한(CI Node 22 에선 실행) |

- 위 14건(비-node) + 10건(node) = 24 failed · 176a 7 errors. **코드 결함 0** — 전부 (a) 앞 PR 산출물로 바뀐 스냅샷/하드코딩 갱신, (b) source 기준선 결함, (c) 로컬 Node PATH.
- 기준선 대비: `tests/147a` 1 failed 는 source 단독(`d6fb7c82`)에서도 동일. `tests/113a` source 단독은 `132 passed · 2 failed · 1 skipped`(실측).
- 신규 `#323`~`#326` (178-A·178~179-C·179-A·180~181-C) 스위트는 결합 트리에서 전부 통과 — `tests/178a` 16 · `tests/178c` 4 · `tests/179a` 26 · `tests/180c` 4 · `tests/181c` 4 = **54 passed**.
- **미검증**: `npx tsc --noEmit`·`npm run build`/`next start` 는 이 환경 네트워크 제약으로 177-C 와 동일하게 미실행(CI/Vercel 확인 필요). `#322` 177-C 도 "VM 오프라인 `EAI_AGAIN` 환경 제약" 으로 기록.

### 7-7. 데이터 신선도 — 실버 팰리스 14일 stale 경계 **`due_soon`(남은 2일)** (실측)

`python3 scripts/auto_refresh_stale_hubs.py --dry-run --json` (2026-12-27 22:33 KST · `as_of 2026-12-27T22:33:35+09:00` · `stale_after_days 14` · `warn_within_days 7`):

| 허브 | 기준일(`checked_at`) | 경과 | 남은 | state | due |
|---|---|---:|---:|---|---|
| `lol` (LoL 증바람 · `site/extra/lol/index.html`) | 2026-12-26 | 1일 | 13일 | `fresh` | false |
| `tft` (TFT · `site/extra/tft/index.html`) | 2026-12-26 | 1일 | 13일 | `fresh` | false |
| **`silver-palace`** (실버 팰리스 · `data/game-data/silver-palace/meta.json`) | **2026-12-15** | **12일** | **2일** | **`due_soon`** | **true** |

- findings(실측): `SH6` — `실버 팰리스: 기준일 2026-12-15 경과 12일 — 14일 경계까지 2일 남음 (경계 임박)` · `SH7` — `자동 동기화 스크립트 없음 — due 상태(silver-palace)라 수동 기준일 확인·갱신이 필요합니다`.
- `trigger`: `refresh_needed: true` · `hubs: ['silver-palace']` · `syncable_hubs: []` · **`manual_hubs: ['silver-palace']`**. 병합 트리에서는 파이프라인 6스크립트 모두 `present: true` 이고 전부 `skipped_hub_fresh`/`skipped_no_upstream_refresh`(실행 0).
- **의미**: 실버 팰리스는 자동 동기화 스크립트가 없어 **수동 확인·갱신**이 필요하다. `2026-12-27` 기준 **남은 2일** → **2026-12-29 에 14일 도달**(`stale`). 런칭 72시간 안에 이 경계를 넘으므로 `docs/177a-launch-72h-playbook.md` 의 T+24h~T+72h 루틴에 **매일 `--dry-run` 1회 + 실버 팰리스 수동 갱신 확인**을 넣는다.
- `--apply` 는 due 허브가 있어도 `manual_hubs` 뿐이면 파이프라인을 실제로 돌지 않는다(`syncable_hubs: []`) — **승인 후** 사용.

### 7-8. 오버레이 저장 번들 · `build_overlay_bundle.py --check`

- `#291` 병합이 저장 번들(`overlay-app/api/generated/*.json`)을 35,944 / 37,557 / 31,536 B 로 재생성 → 결합 트리 `--check` **OK** (`tft.json, lol.json, silver-palace.json`). `#305` `--tft-check` 도 `오버레이 3종 < 50KB (tft 35,944 B, lol 37,557 B, silver-palace 31,536 B)` 확인.
- FAIL 이면 `python3 scripts/build_overlay_bundle.py` 로 재생성 → `overlay-app/api/generated/*.json` 커밋(177-A 권한 밖 · 승인 후).

---

## 8. 배포 직후 검증 — `verify_live_deployment.py` · `day1_launch_verify.py` (승인 후 · 배포 후에만)

`scripts/verify_live_deployment.py`(#303 165-A) · `docs/160a-day1-ops-kit/day1_launch_verify.py`(#294 160-A)는 **병합 후 `source`(= 운영 배포)에서만** 존재한다. 두 도구 모두 표준 라이브러리만 사용 · 외부 의존 0 · 읽기 전용 GET.

```bash
# (승인 후 · 운영 배포가 끝난 뒤에만 실행)
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --json
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --timeout 3 --budget 10

python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io --timeout 10 --json
```

- `verify_live_deployment.py` 옵션(실측 `--help`): `--url`(필수) · `--timeout`(요청 1건 타임아웃 초, 기본 3.0) · `--budget`(전체 마감 예산 초, 기본 10.0) · `--json`. 검증 5묶음: ① `/api/health` 200 JSON `ok:true` ② `/sitemap.xml`·`/robots.txt` ③ 3대 허브 핵심 JSON 5종 ④ `/api/events/search` PII 35+ 차단 + 정상 검색어 ⑤ `/api/overlay/v1/{tft,lol,silver-palace}` 200 · 51,200B 미만 · ETag · 304 · 미지원 404. 종료 코드 0=전부 PASS · 1=FAIL · 2=사용법 오류.
- `day1_launch_verify.py` 7경로: `/robots.txt` · `/sitemap.xml` · `/api/health` · `/ko/` · `/silver-palace/` · `/tft/` · `/lol/` — HTTP 200 · 메타 · canonical · JSON-LD · **PII 미노출**(공개 연락처 `goldmir100@gmail.com` 1개만 예외). 종료 코드 0 = 7/7 PASS · 1 = 실패 · 2 = 사용법 오류.
- ⚠ 이 경로의 `/api/health`·`/api/overlay/...`·`/api/events/search` 는 Next/Vercel 트랙이다. 정적 GitHub Pages 호스트에서 404 가 나오면 정적 폴백 스모크로 대체 판정한다:

```bash
curl -sS -o /dev/null -w 'home %{http_code}\n' https://goldmir-95.github.io/
curl -sS -o /dev/null -w 'sitemap %{http_code}\n' https://goldmir-95.github.io/sitemap.xml
curl -sS -o /dev/null -w 'robots %{http_code}\n' https://goldmir-95.github.io/robots.txt
curl -sS -o /dev/null -w 'ananta %{http_code}\n' https://goldmir-95.github.io/ananta/
curl -sS -o /dev/null -w 'overlay-tft %{http_code}\n' https://goldmir-95.github.io/api/overlay/v1/tft
python3 scripts/verify_full_release_gate.py --require-all
```

- 배포 후 72시간 운영은 **`docs/177a-launch-72h-playbook.md`** 를 그대로 따른다.

---

## 9. Supabase 마이그레이션 최종 적용 순서 (001 → 143a → 003 → 004 → 005 → 006 → 007 · **002 결번**)

- **실측 상태**: `origin/source`(`d6fb7c82`) 에는 `nextjs-app/supabase/migrations/` 의 **001·003·004·005** 와 `supabase/migrations/143a_ugc_tips.sql` 이 있다. **006**(`006_analytics_dimensions.sql`)은 **PR #316(173-A)**, **007**(`007_alert_subscriptions.sql`)은 **PR #321(175-A)** 가 추가한다. **002 는 저장소 어디에도 없다(결번)** — `docs/174a-supabase-backup-and-rollback.md` §1.1 도 "002 는 저장소 어디에도 없다(결번)" 로 명시.
- **최종 적용 순서 (병합 후 · 운영자 승인 후 SQL Editor 에서 파일 전체를 순서대로 1회 실행)**:

| 순 | 파일 | 경로 | 비고 |
|---:|---|---|---|
| 1 | `001` | `nextjs-app/supabase/migrations/001_init_production.sql` | 기준 테이블·RLS·PII 가드 (`page_views`·`search_events` 등) |
| 2 | `143a` | `supabase/migrations/143a_ugc_tips.sql` | UGC 팁(143-A) · 001~007 과 독립 · `analytics_weekly_executive.sql` 의 적용 순서 주석에 따라 001 다음에 둔다(켤 때만 · 미사용이면 건너뜀) |
| 3 | `003` | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | LFG·프로필 |
| 4 | `004` | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | 003 참조(003 다음 필수) |
| 5 | `005` | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | 명함 |
| 6 | `006` | `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` | **PR #316(173-A)** — `page_views.device_class` · `search_events.game_slug` · 인덱스 1 · 멱등 · **006 적용 → 그 코드 배포** 순서 |
| 7 | `007` | `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` | **PR #321(175-A)** — `public.alert_subscriptions` 비PII 알림 설정 · RLS 전면 차단 · service_role 전용 · 트리거 `alert_subscriptions_guard_trg`/함수 `alert_subscriptions_guard()` · 멱등 |

- **002 결번**: `002` 는 적용 순서에서 건너뛴다(파일 없음). "001 → 143a → 003 → 004 → 005 → 006 → 007".
- **적용 전 백업 필수** — `docs/174a-supabase-backup-and-rollback.md` §2(대시보드 백업 + `pg_dump --schema=public` → `backups/` 커밋 금지) · §3.2 사후 검증 SQL · §4 롤백 원칙(앱 먼저 되돌리기 → DB 역순 007→006→005→004→003→001).
- **⚠ 174-A 롤백 문서는 007 을 포함하지 않는다** — `docs/174a-supabase-backup-and-rollback.md` 는 PR #318(174-A) 작성 시점이라 제목·§3.1·§5 모두 **001~006 롤백**까지다. 007 은 #321(175-A) 이후 추가된 파일이라 **174-A 문서에 007 롤백 절이 없다**. 장애 시 007 을 내려야 하면(실행 전 제안 · 미검증 — pglast 구문 검증만): `drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions; drop table if exists public.alert_subscriptions; drop function if exists public.alert_subscriptions_guard();` 순서를 검토하고 `begin; … rollback;` 드라이런을 먼저 한다 — 문서 반영은 별도 후속 작업.
- **적용 이력 미확인**: 174-A 문서 기준 저장소의 마이그레이션과 리포트 SQL 은 **Draft / 제안 단계**이며 실제 Supabase 프로젝트에 적용된 이력이 없다(운영자 확인 필요). 이 문서는 적용을 실행하지 않았다.

---

## 10. 이번 작업(177-A) 변경 요약

| 파일 | 내용 |
|---|---|
| `docs/177a-master-merge-runbook-vfinal.md` | 이 문서 — 열린 PR 96건(177-A #327 포함 · 제외 95건) 실측 분류 · C군 40건 + 177-A 최종 충돌 0 병합 순서(41단계 · 수동 해소 9단계) · 쌍별 50쌍/780쌍 · `#307`×`#316` `route.ts` 2 PR 결합 · `#295` `og:image:alt` 1줄 · `#315` CLS 5대 회귀(미해소 · 174-B 미제출) · `#319` 패치 4종 · `tests/149a` 007 1줄 패치 · 실버 팰리스 `due_soon` 2일 · close 55건 · Supabase 001→143a→003→004→005→006→007(002 결번) |
| `docs/177a-launch-72h-playbook.md` | 런칭 직후 72시간(T+0h~T+72h) 운영 모니터링 · 긴급 대응 플레이북 — Vercel 로그/5xx/429/레이턴시 · Supabase `analytics_weekly_executive.sql`·`analytics_day1.sql` · 0건 검색어 당일 Google Sheets 반영 · `auto_refresh_stale_hubs.py --dry-run` 주기 · 장애/롤백 트리거와 `docs/174a-supabase-backup-and-rollback.md` 연계 · 내부 KPI(200명/15%)·1단계 수익화 노출 0건 재확인 |
| `tests/177a/test_177a_runbook_and_playbook.py` | 두 문서 존재·필수 섹션·수치·PR 번호·파일 경로·SQL·스크립트 경로 정합성 회귀 테스트(실측 스냅샷 대조 · 네트워크 0) |
| `tests/177a/snapshot_pr_measurement.json` | 2026-12-27 22:44 KST 실측 스냅샷 — 열린 PR 95건+177-A #327(그룹·head·mergeable·파일) · C군 파일 목록 · 쌍별 충돌 50쌍 · 병합 순서 · 마이그레이션 목록 · 결합 트리 결과 |
| `tests/177a/patches/149a_allow_007_alert_subscriptions.patch` | `tests/149a/test_149a_nextjs_backend.py` SQL 허용 목록에 `007_alert_subscriptions.sql` **1줄 추가** 패치(`tests/149a` 원본 무수정) |

- **무수정(허용 영역 준수)**: `site/**` · `data/**` · `scripts/**`(특히 `scripts/build.py`) · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`(로컬 빌드 후 HEAD 복원) · `tests/149a/**`(패치 파일로만 제출) · 선행 문서 `docs/170a-*` · `docs/174a-*` 등.
- **실행 없음**: `gh pr ready` · `gh pr merge` · `gh pr close` · `git push origin HEAD:source` · 운영 배포 0건. 테스트용 임시 워크트리(`sim/177a-final`, 로컬)만 사용했다.
- 177-A 검증 실측: `python3 -m pytest tests/177a/ -q` 통과 · `python3 scripts/build.py --clean` exit 0 · `python3 scripts/check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) · `python3 tests/run_js_tests.py` exit 0.

---

## 부록 A — 열린 PR 96건 실측 표 (2026-12-27 22:44 KST · `gh pr list --state open --limit 100` → 95건 + 177-A #327 = 96)

| # | base | mergeable | 상태 | 분류 | 제목 |
|---|---|---|---|---|---|
| #69 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][039-E] 최근 도구 이어하기 · 가이드 정정 접수 · 정보에서 커뮤니티로 (#22) |
| #76 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][040-E] 캘린더·피드·MY 가독성·동선 개선 — 고정 날짜 헤더·임박/읽음 구분·이어보기·44px (#22) |
| #77 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][041-E] MY '오늘 할 것' 요약 · 캘린더 24시간 임박 배지 통일 · 피드 읽음 즉시 연동 (#22) |
| #79 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][042-E] 후속 — 쿠폰 대조(NS4DU8AAGXBP 만료·원신 허브 동기화) + 캘린더/피드/MY/코드 정합성 |
| #85 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][043-E] 후속 — 원신 i18n/허브 7.3 버전 일치·전 게임 메타 대조·/my/#tab-tasks 착지 (047 기준) |
| #87 | `integration/026-home-tools` | CONFLICTING | Draft | B | [048-E] 허브 쿠폰 SSOT 단일화 · calendar/MY 일정 단일화(코드 만료일 파생) |
| #89 | `integration/026-home-tools` | CONFLICTING | Draft | B | [053-E] calendar·feed·MY 화면 UI 대폭 개선 — 오늘 할 것 히어로·이어보기·sticky 날짜 헤더·피드 메타 그리드 |
| #90 | `integration/026-home-tools` | CONFLICTING | Draft | B | [054-E] 홈 개인화 카드·검색 결과 카드형·추천 칩·허브 SEO 메타 점검 (#22) |
| #99 | `integration/026-home-tools` | CONFLICTING | Draft | B | [061] ARC Raiders '같이 할 사람 찾기' 파일럿 카드 |
| #101 | `integration/026-home-tools` | MERGEABLE | Draft | B | [062] LoL·TFT '같이 할 사람 찾기' 공통 카드 확장 |
| #103 | `integration/026-home-tools` | CONFLICTING | Draft | B | [063-E] calendar·feed·MY 즐겨찾기 게임 오늘 마감 쿠폰 카드 |
| #104 | `integration/026-home-tools` | CONFLICTING | Draft | B | [064-E] MY 즐겨찾기 게임별 오늘 할 일 체크리스트 (쿠폰·일정·피드, 체크 시 오늘 숨김) |
| #106 | `integration/026-home-tools` | CONFLICTING | Draft | B | [065-E] calendar 즐겨찾기 게임 패치·점검 임박 카드 (#22) |
| #109 | `integration/026-home-tools` | CONFLICTING | Draft | B | [066-E] feed 전체/내 게임 즐겨찾기 필터 토글 (#22) |
| #111 | `integration/026-home-tools` | CONFLICTING | Draft | B | [067-E] MY 최근 본 게임·최근 검색 큰 카드 — 바로 이동·개별 삭제 (#22) |
| #115 | `integration/026-home-tools` | CONFLICTING | Draft | B | [069-E] 홈 개인화·검색·빠른 이동 한 손 조작 대개선 (#22) |
| #117 | `integration/026-home-tools` | CONFLICTING | Draft | B | [070-E] 전 화면 공통 하단 이동 바·내 게임 바·오늘 핵심 통일 (#22) |
| #118 | `integration/026-home-tools` | CONFLICTING | Draft | B | [071-E] 홈·calendar·feed·MY 모바일 한 손 조작 대개선 — 첫 화면 핵심·하단 바 통일 (#22) |
| #121 | `integration/026-home-tools` | CONFLICTING | Draft | B | [072-E] 홈·calendar·feed·MY 첫 화면 4요소 스크롤 0 대개선 — 도구 화면 압축·첫 카드 노출·#119 정렬 보존 (#22) |
| #122 | `integration/026-home-tools` | CONFLICTING | Draft | B | [073-E] 전 화면 하단 이동 바·오늘 핵심 순서 통일 — codes·게임 허브 첫 화면 압축·하단 바 52px·is-active (#22) |
| #127 | `integration/026-home-tools` | CONFLICTING | Open | B | 075 경쟁 브랜드 전면 표기 정리 — 종합 점수·추천순·메타 집계 |
| #129 | `source` | MERGEABLE | Open | B | [Gemini][Sprint 1 PR 1] SSOT 스키마·데이터 6종·공용 집계기(nexa-metrics)·CI 검증 게이트(validate_ssot) |
| #252 | `source` | CONFLICTING | Draft | A | feat(automation): [135-A] 0건 검색어 큐레이션 정교화 및 쿠폰·패치 배너 자동화 |
| #253 | `source` | CONFLICTING | Draft | A | feat(audit): [134-A] 3대 주력 허브 스키마·출처 표준화 및 외부 링크 전수 감사 |
| #254 | `source` | CONFLICTING | Draft | A | fix(ux): [140-B] 실측 결함 소탕 — CLS 예약·AA 토큰·첫 화면 3초·홈 배너 배선 |
| #255 | `source` | MERGEABLE | Draft | A | feat(proto): [141~144-B] 게이트 뒤 Next 껍데기·og/제보 draft·한줄팁·LFG/루틴 델타 (운영 미노출) |
| #256 | `source` | CONFLICTING | Draft | A | feat(v1-freeze): [140-A] 3대 허브 스키마 통일·LoL 최신화·배너 빌드 연동·Next.js 이관 게이트 |
| #257 | `source` | MERGEABLE | Draft | A | [141-C] 정적 v1 Freeze 5대 패키지 — 8매트릭스 게이트·162페이지 크롤링·6대 여정·보안/PII·판정 리포트 |
| #258 | `source` | MERGEABLE | Draft | A | [142~146-C] 플랫폼 v2 · UGC · LFG · 인게임 오버레이 풀 검증 스위트 및 기준선 보고서 |
| #259 | `source` | CONFLICTING | Draft | A | feat(proto): [145-B·146-B] 파티/프로필·오버레이 게이트 프로토타입 |
| #260 | `source` | MERGEABLE | Draft | A | feat(seo): [142-A] 색인 누락 점검 자동화·0건 큐레이션 런북·에버그린 FAQ 초안 5편 |
| #261 | `source` | CONFLICTING | Draft | A | feat(migration): [141-A] Next.js·Supabase·Google Sheets 실서비스 이관 1단계 팩 |
| #262 | `source` | MERGEABLE | Draft | A | feat(ugc): [143-A] 14일 KPI 게이트 판정기·한줄 팁/추천 스키마·방어 모듈 |
| #263 | `source` | MERGEABLE | Draft | A | test(freeze): [140-C] 정적 v1 최종 Freeze CLS·AA·3초 컷·홈 배너 E2E |
| #264 | `source` | CONFLICTING | Draft | A | feat(overlay): [146-A] 경량 오버레이 API(<50KB·ETag 304) 및 패치 델타 피드 스펙 |
| #265 | `source` | MERGEABLE | Draft | A | feat(lfg): [144-A] 목적 기반 파티(Duo/LFG)·프로필 스키마·API 및 안전장치 |
| #266 | `source` | CONFLICTING | Draft | A | feat: [141~146-B] 세부계획 명세 경로 최적화 통합 (PR #255·#259 대체) |
| #267 | `source` | MERGEABLE | Draft | A | [147~150-C] Freeze 재검증 · 도구 15종/서브허브 E2E · Next.js 프로덕션 E2E · 런칭 최종 게이트 |
| #268 | `source` | CONFLICTING | Draft | A | fix(freeze): [140-D] 140-C 차단 3건(B-1·B-2·B-3) 수리 — 정적 v1 최종 GO |
| #269 | `source` | MERGEABLE | Draft | A | feat(launch): [150-A] 실서비스 런칭 최종 런북·시트 템플릿·Feature Flag 격리 |
| #270 | `source` | CONFLICTING | Draft | A | feat(data): [148-A] 멀티게임 계산기·포켓몬·아크 무결성 검증 및 dist 전환/병합 계획 |
| #271 | `source` | CONFLICTING | Draft | A | feat(nextjs): [149-A] 단일 nextjs-app 백엔드 코어·API·SEO 라우트·001 SQL |
| #272 | `source` | MERGEABLE | Draft | A | [151~152-C] Auth·프로필·UGC 보안 E2E 및 실시간 LFG 동시성·인게임 오버레이 v1 최종 벤치마크 |
| #273 | `source` | CONFLICTING | Draft | A | feat(v3): [152-A] LFG Realtime·매너 점수·pg_cron·Tauri v2 오버레이 패키징 |
| #274 | `source` | MERGEABLE | Draft | A | feat(meta): [149-A] 패치 변동 델타 엔진·LoL 빌드·실버 로드맵·아크 비교 v2 |
| #275 | `source` | CONFLICTING | Draft | A | feat(auth): [150-A/151-A] 운영 분석 SQL·SEO 점검기·Auth JWT·크로스 프로필·Flag CLI |
| #276 | `source` | CONFLICTING | Draft | A | feat(core): [147-A/148-A] ANANTA EXTRA_APPS 편입·PR 통합 계획·API 라우트 보강 |
| #277 | `source` | CONFLICTING | Draft | A | [154-A] PR #274 빌드 복사 파이프라인 · LoL 기준선 스냅샷 · 오버레이 50KB 유지 |
| #278 | `source` | MERGEABLE | Draft | A | [153~155-C] 풀스택 Next E2E · 4대 허브 8매트릭스 · 최종 릴리스 벤치마크 및 GO/HOLD 판정 |
| #279 | `source` | MERGEABLE | Draft | A | feat(release): [155-A] 최종 통합 릴리스 원클릭 게이트·10분 런칭 체크리스트 |
| #280 | `source` | CONFLICTING | Draft | A | feat(153a): [153-A] 통합 회귀 3종 수리 · ANANTA i18n · Auth/매너/웹훅 API · 최종 병합 런북 |
| #281 | `source` | MERGEABLE | Draft | A | [156-C] 최종 UNCONDITIONAL GO 판정 게이트 (피클 #277·#279·#280 반영 7게이트 실측) |
| #283 | `source` | MERGEABLE | Draft | D | feat(156a): [156-A] 통합 회귀 3건 환경 호환 · 150-A 런북 K1:M1 정정 · 최종 병합 런북 v2 |
| #284 | `source` | CONFLICTING | Draft | A | fix(site): 사이트 전수 감사 결함 수리 — onerror 크래시 가드 3건 · /tft/ & /my/ CLS 개선 |
| #286 | `source` | CONFLICTING | Draft | A | perf(site): 8개 허브 그리드 minmax(0,1fr) 38건 · PatchBanner CLS 제거 · 오프스크린 렌더링 최적화 |
| #287 | `source` | CONFLICTING | Draft | C | perf(tools,cal,feed): 독립 도구 15종 CLS 해소(0.13→0.02) · /calendar/ & /feed/ 높이 예약 최적화 |
| #288 | `source` | MERGEABLE | Draft | C | feat(dx): 다음 작업자용 원클릭 검증기(preflight.py) · 정적 품질 가드 · 실수 방지 가이드 |
| #289 | `source` | MERGEABLE | Draft | C | [157-C] PR #282 반영 최신 source(9566438) 54회 실측 · 7게이트 감사 · 구형 PR 정리표 |
| #290 | `source` | MERGEABLE | Draft | C | [158~159-C] 최종 UNCONDITIONAL GO 풀 스위트 게이트 & 실서비스 런칭 직전 벤치마크 |
| #291 | `source` | MERGEABLE | Draft | C | [158-A] 번들·델타 재생성 · 최신 source 7게이트 7/7 PASS · LoL 솔로 무결성 테스트 · 구형 PR 정리표 |
| #292 | `source` | MERGEABLE | Draft | C | [159-A] 런칭 10분 시드·검증기 및 LoL·TFT 자동 메타 워크플로 초안 |
| #293 | `source` | MERGEABLE | Draft | C | [160~162-C] UNCONDITIONAL GO 게이트 · Day 1 라이브/GA4 게이트 · LoL 듀오 8매트릭스 E2E |
| #294 | `source` | MERGEABLE | Draft | C | [160-A] 자동 메타 094-B 근본 수리 · tests/149a_meta 호환성 · 1일차 운영 킷 · 최종 병합 런북 |
| #295 | `source` | MERGEABLE | Draft | C | feat: [158~159-B] CLS 4건 예약·ANANTA 계약·overlay 실번들·LoL 모바일 폴리싱 |
| #296 | `source` | MERGEABLE | Draft | C | [161-A] 0건 검색어→시트 초안 변환기 · 주간 KPI 리포트 생성기 |
| #297 | `source` | MERGEABLE | Draft | C | [162-A] LoL 듀오 시너지 SSOT·수집기·역인덱스·무결성 테스트 |
| #298 | `source` | MERGEABLE | Draft | C | [162~163-C] PR #295 결합 54회 CLS 재측정 리포트 · 163-C 개인화 도구 E2E 게이트 |
| #299 | `source` | MERGEABLE | Draft | C | [162-A 마무리] ANANTA #tab-calc 1줄 마감 · 최종 병합 런북 최신화 |
| #300 | `source` | MERGEABLE | Draft | C | [163-A] 실버 팰리스 계정 최적화 엔진 · TFT 증강+재료 복합 피벗 매핑 |
| #301 | `source` | MERGEABLE | Draft | C | [164~165-C] PR #299·#300 결합 실측 무결점 GO 게이트 · 카운터/빌드/실배포 모의 리허설 |
| #302 | `source` | MERGEABLE | Draft | C | [164-A] 패치노트 3줄 요약 SSOT · tests/147a ANANTA 기대값 갱신 · 병합 런북 |
| #303 | `source` | MERGEABLE | Draft | C | [165-A] LoL 카운터 상성 SSOT · 실버 20인 육성 빌드 · 실배포 스모크 검증기 |
| #304 | `source` | MERGEABLE | Draft | C | [166-C] TFT 4~7렙 빌드업 · 퀵 북마크 · 3언어 패리티 E2E 및 PR #302·#303 실측 보고 |
| #305 | `source` | MERGEABLE | Draft | C | [166-A] TFT 4~7렙 빌드업·초밥 우선순위 SSOT · 3언어 i18n 패리티 · 운영 헬스 다이제스트 |
| #306 | `source` | MERGEABLE | Draft | C | [169-A] 장애 복구 자동 검증기 · 70+ PR 마스터 원샷 병합 런북 |
| #307 | `source` | MERGEABLE | Draft | C | [168-A] Next.js 레이트리밋·보안 헤더 · 0건 검색어 클러스터링 · 데이터 매니페스트 |
| #308 | `source` | MERGEABLE | Draft | C | [167-A] 멀티 게임 허브(포켓몬·아크·6대 가챠) 실데이터 정합화 및 통합 검증 |
| #309 | `source` | MERGEABLE | Draft | C | feat: 161~163-B 듀오 시너지·3줄 복사·실버 최적 파티·TFT 피벗·명함 |
| #310 | `source` | MERGEABLE | Draft | C | [167~169-C] 8매트릭스 핵심 E2E · 보안/PII 60+/AA 감사 · 최종 100% 마스터 보고서 |
| #311 | `source` | MERGEABLE | Draft | C | [172-A] 신규 게임 10분 온보딩 스캐폴더 · 운영자 주간 원페이지 SQL |
| #312 | `source` | MERGEABLE | Draft | C | [171-A] Tauri v2 오버레이 패키징 스펙 · 패치 웹훅 델타 시뮬레이터 |
| #313 | `source` | MERGEABLE | Draft | C | [170-A] PR #305~#310 반영 마스터 병합 런북 최종판 · tests/113a 최신화 · 아크 충돌 9건 대조 |
| #314 | `source` | MERGEABLE | Draft | C | feat: 164~169-B 패치요약·카운터·빌드업·TOP10·매니페스트 UI |
| #315 | `source` | MERGEABLE | Draft | C | [170~172-C] 15개 PR(#295~#314) 그랜드 결합 실측 · 최종 런칭 사인오프 보고서 |
| #316 | `source` | MERGEABLE | Draft | C | [173-A] 비PII 분석 차원 확장(006) — device_class·game_slug·tests/149a 호환 |
| #317 | `source` | MERGEABLE | Draft | C | [173~174-C] PR #316(006) 실측 · 통합 초성 검색 E2E · 최종 런칭 사인오프 보고서 |
| #318 | `source` | MERGEABLE | Draft | C | [174-A] 데이터 신선도 자가 치유 오케스트레이터 · 리치 SEO 감사기 · 롤백 런북 |
| #319 | `source` | MERGEABLE | Draft | C | [173-A 보완] /api/events/pageview device_class 화이트리스트 · 잔여 테스트 정합 diff |
| #320 | `source` | MERGEABLE | Draft | C | [176-A] ANANTA 출시 검증기 · 6대 가챠 계산기 수학 불변식 검증기 |
| #321 | `source` | MERGEABLE | Draft | C | [175-A] 3대 허브 통합 초성 검색 API · 비PII 알림 설정(007) |
| #322 | `source` | MERGEABLE | Draft | C | [175~177-C] 피클 PR #316·#318~#321 실측 · HOLD 게이트 · 최종 마스터 사인오프 |
| #323 | `source` | MERGEABLE | Draft | C | [178~179-C] PR #314(ea319188) 5회 실브라우저 CLS 재측정 · DOM 귀인 · 최종 사인오프 vFinal |
| #324 | `source` | MERGEABLE | Draft | C | [178-A] S5 VideoGame.genre 누락 전수 점검기 · 공식 출처 매핑안 · 실버 팰리스 D-2 신선도 체크리스트 |
| #325 | `source` | MERGEABLE | Draft | C | [180~181-C] 성장·AI 티 0% 게이트 · 2단계 플래그 격리 · 서브 허브 8매트릭스 실측 |
| #326 | `source` | MERGEABLE | Draft | C | [179-A] 프로덕션 런칭 직전 원샷 프리플라이트 — 6게이트 오케스트레이터·문서·테스트 |
| #327 | `source` | — (이 PR) | Draft | 177-A | [177-A] 최종 마스터 통합 런북 vFinal · 런칭 직후 72시간 모니터링 플레이북 · tests/149a 007 1줄 패치 |

- 분류 근거: A·B·D 는 158-A(`docs/158a-pr-cleanup-and-merge-plan.md`)·164-A 런북·169-A·170-A 실측과 동일 번호(96건 재실측에서 존재 확인). C 의 `#287`~`#326` 40건은 `source` 미반영 유효 최신 PR 이다. 177-A(#327)는 이 문서를 더한 C군 마지막 항목.
- `#287` 만 `CONFLICTING`(base 와 다른 이력 체인 — §3-1), 나머지 C군 39건(`#288`~`#326`)은 `MERGEABLE` · 전부 Draft. 177-A(#327)도 `MERGEABLE` · Draft.
- head SHA 는 22:44 KST 실측이다. 병합 직전 `gh pr view <n> --json headRefOid` 로 다시 확인한다(그 사이 push 되면 SHA 가 달라진다).

## 부록 B — C군 40건 Head SHA 실측 (2026-12-27 22:44 KST · `gh pr view <n> --json headRefOid`)

| PR | head SHA | 브랜치 | mergeable | 상태 |
|---|---|---|---|---|
| #287 | `07fb5a41f3cd5ea1ff5de74a99cf9a195ffb2a69` | `perf/feed-calendar-tools-cls-hardening` | CONFLICTING | Draft |
| #288 | `569748345fd1730316aba3c5e4ef7443490dd3e1` | `feat/dx-preflight-and-quality-guard` | MERGEABLE | Draft |
| #289 | `fbb5d2f3b5a9286ac502436bfd6c2ea5bc65e0b9` | `feat/157c-pr282-unconditional-go` | MERGEABLE | Draft |
| #290 | `9449dd1317199b1aba67a09faaa713eea6be5aa8` | `feat/158-159c-final-go-and-prelaunch-benchmark` | MERGEABLE | Draft |
| #291 | `5a8a343cdd58c78adab07d42839907fbfd09c124` | `feat/158a-bundle-gate-lol-solo-cleanup` | MERGEABLE | Draft |
| #292 | `ed75c8086ac5754ee11508d7166837dc73a6a495` | `feat/159a-launch-seed-and-auto-sync-workflow` | MERGEABLE | Draft |
| #293 | `cd0a7cc6633eef95ed7eaf617d8af1c34f7ba4dc` | `feat/160-162c-go-day1-and-lol-duo-e2e` | MERGEABLE | Draft |
| #294 | `dd02ba7301f5b546c1672bbd11e713be012372c0` | `feat/160a-tft-sync-094b-day1-ops-kit` | MERGEABLE | Draft |
| #295 | `bc3350a1fac515f75cb9ae216273c1a3e95b0de0` | `feat/158-159b` | MERGEABLE | Draft |
| #296 | `04e252cde244e81187af6babf1e6b4fbc758f990` | `feat/161a-zero-query-drafts-and-weekly-kpi` | MERGEABLE | Draft |
| #297 | `1e38ae46f41a5d1de2914d304cc9b851b643c62d` | `feat/162a-lol-duo-synergy-pipeline` | MERGEABLE | Draft |
| #298 | `38d798b2fc074e62e1a0e2ad350aab3ebe0936d1` | `feat/162c-163c-go-confirmed-and-personalization` | MERGEABLE | Draft |
| #299 | `106757fce5189c11df0d89701a7b0c8f5bf440d6` | `feat/162a-ananta-href-and-merge-runbook` | MERGEABLE | Draft |
| #300 | `442221c23457e001a2e7a5708a979b645b46db80` | `feat/163a-account-optimizer-and-tft-pivot` | MERGEABLE | Draft |
| #301 | `1d83ffdf03a7f696e447b985aed529c5234f5183` | `feat/164c-165c-zero-defect-go-and-live-rehearsal` | MERGEABLE | Draft |
| #302 | `c9f7105096ee846e274f281fd1d4d06a08928413` | `feat/164a-patch-digest-and-ananta-tests` | MERGEABLE | Draft |
| #303 | `570c8381a5327fd9591059289fb80e77a5af6dc9` | `feat/165a-lol-matchups-sp-builds-live-smoke` | MERGEABLE | Draft |
| #304 | `3df621f555a96189399eef573a487bb6a0d9d9c8` | `feat/166c-tft-buildup-and-i18n-e2e` | MERGEABLE | Draft |
| #305 | `90e69afc0ee83a47060ce41a237f033f816908b1` | `feat/166a-tft-buildup-i18n-ops-digest` | MERGEABLE | Draft |
| #306 | `be637214d3d1c6f3fae784c8060a23a24532914d` | `feat/169a-disaster-recovery-and-master-runbook` | MERGEABLE | Draft |
| #307 | `ae9fef3fdbb4d9a22ea9c8ba16855baedba84198` | `feat/168a-api-ratelimit-zero-cluster-manifest` | MERGEABLE | Draft |
| #308 | `06bae9b5a2a96c01a74b368b1bc8946c2fdbe678` | `feat/167a-subhub-pokemon-arc-gacha-ssot` | MERGEABLE | Draft |
| #309 | `e4ebfd6c40364aad6801ce63731395b112217751` | `feat/161-163b` | MERGEABLE | Draft |
| #310 | `ba7e23618e8a1820b92c3825fac63d5a20a00c58` | `feat/167-169c-e2e-security-and-master-go` | MERGEABLE | Draft |
| #311 | `0f711ede6ef2c735557198252f22c4c1f82648fe` | `feat/172a-game-scaffolder-and-exec-sql` | MERGEABLE | Draft |
| #312 | `3c31b0773cad7ca9a87899dc539544491d6ad58a` | `feat/171a-tauri-v2-spec-and-webhook-sim` | MERGEABLE | Draft |
| #313 | `fa224eb08167835e7f5be4d425c1b52191add775` | `feat/170a-runbook-final-113a-arc-conflicts` | MERGEABLE | Draft |
| #314 | `ea3191885b8a8c241b987036402c0d970313e08d` | `feat/164-169b` | MERGEABLE | Draft |
| #315 | `22f39298ef0273358d3f6743ed6db71aef29900f` | `feat/170-172c-final-launch-signoff` | MERGEABLE | Draft |
| #316 | `aeb02ccc1134d388b2de8efbb7da7215a7296371` | `feat/173a-analytics-dimensions-006` | MERGEABLE | Draft |
| #317 | `d1be56095b45498a24349e996cb3a0350946a68d` | `feat/173-174c-unified-search-and-signoff` | MERGEABLE | Draft |
| #318 | `99edb771c3757651cd9ae6d01087bbeac2529f8f` | `feat/174a-stale-hubs-rich-seo-rollback` | MERGEABLE | Draft |
| #319 | `a3be710f7824e6d9c52edfada2d64804ac54c5c0` | `feat/173a-pageview-device-class-and-residuals` | MERGEABLE | Draft |
| #320 | `60f6f7652e989d967c68fc9968170a8403c2a0c4` | `feat/176a-ananta-launch-and-gacha-math` | MERGEABLE | Draft |
| #321 | `008ca0fef9d29602be57851db0e2584e51c50833` | `feat/175a-unified-search-and-alerts-007` | MERGEABLE | Draft |
| #322 | `47c795e33943e0ee9401da267e18866958e32b53` | `feat/175-177c-hold-clearance-and-final-go` | MERGEABLE | Draft |
| #323 | `8cc91038a76f9fb833cc7bea0410458622f0cf93` | `feat/178-179c-ea319188-retest-and-vfinal` | MERGEABLE | Draft |
| #324 | `23774dcbf518473383854c88273352624ef976fb` | `feat/178a-s5-genre-and-freshness` | MERGEABLE | Draft |
| #325 | `faba6362608cf5227c302dc256aacdc8b272efea` | `feat/180-181c-growth-and-phase2-readiness` | MERGEABLE | Draft |
| #326 | `ff199a9fbb2493e5b6f112a11db3e8e11f966817` | `feat/179a-prelaunch-preflight-final` | MERGEABLE | Draft |

- `#314` 는 `ea3191885b8a8c241b987036402c0d970313e08d` (updatedAt `2026-12-27T13:24:59Z` = 22:24:59 KST · 170~176-B 누적 · 41파일 +2,501/−1) · `#322` 는 `47c795e33943e0ee9401da267e18866958e32b53` (updatedAt `2026-12-27T13:27:25Z` = 22:27:25 KST · 3파일 +307/−0) · `#323`~`#326` 은 22:33~22:42 KST 신규.
- **177-A(#327 · 이 PR)**: head 는 이 PR 의 최신 커밋 — `gh pr view 327 --json headRefOid` 로 확인. (실측 시점 5파일 +4,268/−0 · Draft · MERGEABLE · CLEAN)

## 부록 C — close 대상 구형 PR 55건 (승인 후에만 · §5)

- **A군 32건 (source 반영 완료)**: `252` `253` `254` `255` `256` `257` `258` `259` `260` `261` `262` `263` `264` `265` `266` `267` `268` `269` `270` `271` `272` `273` `274` `275` `276` `277` `278` `279` `280` `281` `284` `286`
- **B군 22건 (구 통합 사이클 stale)**: `69` `76` `77` `79` `85` `87` `89` `90` `99` `101` `103` `104` `106` `109` `111` `115` `117` `118` `121` `122` `127` `129`
- **D군 1건 (superseded · C군 병합 확인 후)**: `283`
- 검산: 32 + 22 + 1 = 55건. 96 − 54(A+B) = 42 → D `#283` 까지 close 시 41 → C 40건 + 177-A 병합 후 0건.
