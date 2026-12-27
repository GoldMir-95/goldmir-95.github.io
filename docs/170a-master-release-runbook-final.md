# 170-A — 마스터 병합 런북 최종판 (PR #305~#310 반영)

> **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`) — 169-A(#306) 작업 이래 변경 없음.
> **PR 목록 실측**: 2026-12-27 19:36:02 KST · `gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 200` → **열린 PR 82건** (`#69`~`#313`; Draft 80 · Open 2(`#127`·`#129`); base `source` 61 · `integration/026-home-tools` 21). 169-A 런북(75건) 이후 **#307(168-A) · #308(167-A) · #309(161~163-B) · #310(167~169-C)** 4건이 열려 79건(19:21:57 KST)이 됐고, 19:23:34·19:28:10 KST 에 **#311(172-A) · #312(171-A)** 2건이 새로 열렸으며, 170-A 가 **PR #313** 으로 열려 82건이 됐다(170-A 제외 81건).
> **선행 런북**: `docs/169a-master-release-runbook.md`(PR #306 · 169-A, 수정하지 않음). 이 문서가 그 최종 후속판이며 #305~#310 실측과 `build_data_manifest.py` 1줄 배선·`build_patch_digest.py --write` 재생성·`verify_live_deployment.py` 커맨드를 완결한다.
> **⚠ 이 문서는 명령·순서만 확정한다 — 실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다.** 아래 모든 명령은 **사용자 명시 승인 후에만** 실행한다. `source` 로의 push(병합)는 곧 `deploy-pages.yml` 운영 배포다.
> **실측 환경**: `work/nexa-170a`(기준 `source` 단독 클론) + 임시 스크래치 워크트리(로컬 `sim/170a` 브랜치, 원격 무변경 · 작업 후 제거). 모든 수치는 이 환경에서 2026-12-27 19:13~19:38 KST 에 새로 측정한 값이다.

---

## 0. 분류 요약 — 열린 PR 82건 전부 (19:36:02 KST 실측 · 170-A #313 포함)

| 분류 | 건수 | PR 번호 | 근거 |
|---|---|---|---|
| **A. `source` 반영 완료 — close 후보** | 32 | `#252`~`#281`(30) · `#284` · `#286` | #282(`0d3ed756`)·`c47f9d6c` 통합 배포본에 반영. 158-A(PR #291) 실측 + 169-A 재실측. `source` 가 그 뒤 바뀌지 않아(`d6fb7c82`) 판정 유효 |
| **B. 구 통합 사이클 stale — close 후보** | 22 | `#69` `#76` `#77` `#79` `#85` `#87` `#89` `#90` `#99` `#101` `#103` `#104` `#106` `#109` `#111` `#115` `#117` `#118` `#121` `#122` `#127` `#129` | base `integration/026-home-tools` 21건(12-19~22 구 사이클) + `#129`(Gemini Sprint 1, base source, 이력 분리·대상 파일 부재). 현 `source` 와 공통 조상 아님·대체 완료 |
| **C. 유효 최신 PR — 검토 후 병합** | 26 | `#287`~`#312` (목록: `287 288 289 290 291 292 293 294 295 296 297 298 299 300 301 302 303 304 305 306 307 308 309 310 311 312`) | 아직 `source` 미반영. `source` 대비 병합 상태는 **`#287` 1건만 `CONFLICTING`**(`site/static/css/tool-pages.css` — §3-1), 나머지 25건은 `MERGEABLE` · 전부 Draft. 169-A 이후 새로 열린 6건: **#307**(168-A, `feat/168a-api-ratelimit-zero-cluster-manifest`) · **#308**(167-A, `feat/167a-subhub-pokemon-arc-gacha-ssot`) · **#309**(161~163-B, `feat/161-163b`) · **#310**(167~169-C, `feat/167-169c-e2e-security-and-master-go`) · **#311**(172-A, `feat/172a-game-scaffolder-and-exec-sql`, 19:23:34 KST) · **#312**(171-A, `feat/171a-tauri-v2-spec-and-webhook-sim`, 19:28:10 KST). `#306`(169-A)이 그대로 C군에 남는다 |
| **D. superseded — 병합 후 close 후보** | 1 | `#283` (156-A) | 회귀 3종 호환·150-A 런북 `K1:M1` 정정은 158-A(#291)·160-A(#294)가 최신 `d6fb7c82` 기준으로 반영. 추가 줄 반영률 15.0% — 남는 고유 문서(`docs/156a-final-merge-runbook-v2.md`·`tests/156a/*`)만 별도 판단 |
| **E. 진행 중 (차수 · PR 미생성)** | — | `164-B`/`166-B` (Muse 트랙) | 169-C 보고서 기준 잔여: `site/extra/ananta/index.html` `og:image:alt` 1줄(§6과 동일 항목) + 모바일 CLS 3건(`/ko/@390` · `/lol/@390` · `/silver-palace/@360` `< 0.1`). PR 미생성 — 열리면 C군에 합산 |

합계 검산: 32(A) + 22(B) + 26(C) + 1(D) = **81** (19:36:02 KST · 170-A 제외). 이 PR(170-A · **#313**)까지 = **82건**.
> `#127`·`#129` 은 Draft 가 아닌 Open PR 이라 close 시 사유 코멘트가 특히 필요하다(§5 루프에 포함).
> 분류별 mergeable(19:36:02 KST): A MERGEABLE 14/CONFLICTING 18 · B MERGEABLE 2/CONFLICTING 20 · C MERGEABLE 25/CONFLICTING 1(`#287`) · D MERGEABLE 1 · 170-A(`#313`) MERGEABLE · Draft.

---

## 1. 최종 병합 순서 — C군 26건 + 170-A (로컬 `git merge` 실측)

**실측 방법**: `origin/source`(`d6fb7c82`) 임시 스크래치 워크트리(`sim/170a`, 로컬 전용 · 원격 무변경)에 아래 순서대로 **26건(`#287`~`#312`) + 170-A(`#313`)을 실제로 `git merge --no-ff`** 하며 단계별 충돌을 기록·§3 대로 해소했다. 결과: **자동 병합 19단계 + 수동 해소 8단계(§3 — C군 7단계 + 170-A×`#291` 1단계)**, 해소 후 최종 트리에서 `build.py --clean` exit 0 · `check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) · `tests/run_js_tests.py` exit 0.

| 순서 | PR | 브랜치 | 변경 요약 | 이 단계 충돌 (실측) | 병합 후 확인 |
|---|---|---|---|---|---|
| 1 | `#288` | `feat/dx-preflight-and-quality-guard` | `docs/DEV-PREFLIGHT-GUIDE.md` · `scripts/preflight.py` · `tests/verify_site_quality.py` | 없음 | `python3 scripts/preflight.py --help` · `pytest tests/verify_site_quality.py` |
| 2 | `#287` | `perf/feed-calendar-tools-cls-hardening` | `site/extra/calendar/index.html` · `site/extra/feed/index.html` · `site/static/css/tool-pages.css` | **⚠ 1파일** `site/static/css/tool-pages.css` → **§3-1** | `build.py --clean` · `check_build.py` 오류 0 |
| 3 | `#289` | `feat/157c-pr282-unconditional-go` | `docs/157c-pr282-unconditional-go.md` · `tests/157c/` | 없음 | `pytest tests/157c/ -q` |
| 4 | `#290` | `feat/158-159c-final-go-and-prelaunch-benchmark` | `docs/158c-*` · `docs/159c-*` · `tests/158c/` · `tests/159c/` | 없음 | `pytest tests/158c/ tests/159c/ -q` |
| 5 | `#291` | `feat/158a-bundle-gate-lol-solo-cleanup` | `data/generated/meta-deltas.json` · `overlay-app/api/generated/*.json` 재생성 · `tests/149a_meta` · `tests/158a` · `tests/113a` 환경 호환 · 구형 PR 정리표 | 없음 (현 `source` 의 `build_overlay_bundle.py --check` FAIL 이 이 병합으로 해소 — 저장 번들 35,944 / 37,557 / 31,536) | `python3 scripts/compute_meta_deltas.py --check` · `python3 scripts/build_overlay_bundle.py --check` · `pytest tests/149a_meta tests/158a -q` |
| 6 | `#292` | `feat/159a-launch-seed-and-auto-sync-workflow` | `docs/159a-auto-sync-meta.workflow.yml` 초안 · `docs/159a-vercel-supabase-sheets-seed/` · `tests/159a/` | 없음 | `pytest tests/159a/ -q` |
| 7 | `#294` (**160-A**) | `feat/160a-tft-sync-094b-day1-ops-kit` | `scripts/sync_tft_meta.py` 094-B 수리 · `tests/149a_meta` 160-A 호환 · `docs/160a-day1-ops-kit/`(`analytics_day1.sql`) · `docs/160a-release-merge-commands.md`(원본) · `tests/160a/` | **⚠ 2파일** `tests/149a_meta/test_149a_meta_deltas.py` · `docs/159a-auto-sync-meta.workflow.yml` → **§3-2 (`--theirs`)** | `pytest tests/160a tests/149a_meta -q` · `python3 scripts/sync_tft_meta.py --check` |
| 8 | `#296` (**161-A**) | `feat/161a-zero-query-drafts-and-weekly-kpi` | `scripts/export_zero_query_drafts.py` · `scripts/weekly_kpi_digest.py` · `docs/161a-*` · `tests/161a/` (신규 4파일) | 없음 | `pytest tests/161a/ -q` |
| 9 | `#297` (**162-A**) | `feat/162a-lol-duo-synergy-pipeline` | `data/lol/duo-synergy.json`(432쌍) · `scripts/sync_lol_duo_synergy.py` · `scripts/build.py`(+`copy_lol_duo_synergy_data`) · `tests/162a/` | 없음 | `pytest tests/162a tests/lol_solo -q` · `python3 scripts/sync_lol_duo_synergy.py --check` |
| 10 | `#295` (**158~159-B**) | `feat/158-159b` | `site/extra/ananta/index.html` ANANTA 계약 · `site/extra/tft/index.html` · `site/static/css/{lol-solo,nexa-132b}.css` · `overlay-app/ui/` · `tests/158b·159b` | 없음 — **⚠ 병합 전 `og:image:alt` 1줄 선행 수정 필수(§6)** | `pytest tests/158b tests/159b -q` · `build.py --clean` · `check_build.py` |
| 11 | `#299` (**162-A 마무리**) | `feat/162a-ananta-href-and-merge-runbook` | `data/apps.json` 1줄(`pending_apps.ananta.tools[0].href` → `#tab-calc`) · `docs/160a-release-merge-commands.md`(162-A 판본) · `tests/162a_ananta/` | **⚠ 1파일** `docs/160a-release-merge-commands.md` add/add → **§3-2 (`--theirs` #299)** | `pytest tests/162a_ananta -q` · `build.py --clean` 로그 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` · `check_build.py` 오류 0 · `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` 존재 |
| 12 | `#300` (**163-A**) | `feat/163a-account-optimizer-and-tft-pivot` | `data/game-data/silver-palace/account-optimizer.json` · `scripts/validate_account_optimizer.py` · `data/tft/meta.json` 확장 · `tests/163a/` | 없음 | `pytest tests/163a tests/126a tests/133a -q` · `python3 scripts/validate_account_optimizer.py --check` |
| 13 | `#302` (**164-A**) | `feat/164a-patch-digest-and-ananta-tests` | `data/generated/patch-digest.json` · `scripts/build_patch_digest.py` · `scripts/build.py`(`copy_optional_static_data`) · `tests/147a` ANANTA 환경 호환 · `tests/164a/` · `docs/160a-release-merge-commands.md`(164-A 판본) | **⚠ 2파일** `docs/160a-release-merge-commands.md` add/add → `--theirs`(#302) · `scripts/build.py` content 충돌 → **§3-3 (두 블록 모두 유지)** | `python3 scripts/build_patch_digest.py --check`(⚠ §7-2 재생성 후) · `pytest tests/147a tests/164a -q` · `build.py --clean` 후 `dist/data/generated/patch-digest.json` 존재 · `check_build.py` 오류 0 |
| 14 | `#303` (**165-A**) | `feat/165a-lol-matchups-sp-builds-live-smoke` | `data/lol/matchup-counters.json` · `scripts/sync_lol_matchups.py` · `data/game-data/silver-palace/character-builds.json` · `scripts/validate_account_optimizer.py`(`--builds-check` 확장) · **`scripts/verify_live_deployment.py`** · `tests/165a/` | **⚠ 1파일** `scripts/validate_account_optimizer.py` add/add → **§3-2 (`--theirs` #303)** | `pytest tests/165a -q` · `python3 scripts/sync_lol_matchups.py --check` · `python3 scripts/validate_account_optimizer.py --builds-check` · `build.py --clean` 로그 `164-A 선택 데이터 복사 — 3종` |
| 15 | `#305` (**166-A**) | `feat/166a-tft-buildup-i18n-ops-digest` | `data/tft/meta.json` (`#300` 판본 기반 확장) · `data/i18n.json`(+79키 = **822키**, 3언어) · `scripts/validate_account_optimizer.py`(`#303` 판본 기반 + `--tft-check`·`validate_tft_buildup`) · `scripts/audit_i18n_parity.py` · `scripts/ops_health_digest.py` · `tests/166a/`(34) · `docs/166a-*` | **⚠ 2파일** `data/tft/meta.json` · `scripts/validate_account_optimizer.py` → **§3-2 (`--theirs` #305 — `#300`·`#303` 판본 기반 상위집합)** | `pytest tests/166a -q` · `python3 scripts/audit_i18n_parity.py --check` · `python3 scripts/validate_account_optimizer.py --tft-check` · `python3 scripts/ops_health_digest.py` |
| 16 | `#309` (**161~163-B**) | `feat/161-163b` | `site/extra/{lol,silver-palace,tft}/index.html` · `site/static/css/{lol-solo,nexa-132b}.css` · `site/static/js/{lol-solo,nexa-132b}.js` · `nextjs-app/src/app/profile/page.tsx` · `nextjs-app/src/components/GamerCard.tsx` · `tests/161b·162b·163b` · `docs/161b·162b·163b` | **⚠ 2파일** `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` — `#295`(`158-B/159-B` 블록)와 add/add → **§3-4 (두 블록 모두 유지)** | `pytest tests/161b tests/162b tests/163b -q`(Node 있는 환경) · `build.py --clean` · `check_build.py` 오류 0 |
| 17 | `#307` (**168-A**) | `feat/168a-api-ratelimit-zero-cluster-manifest` | `nextjs-app/src/lib/{rate-limit,cache-headers}.ts` · `nextjs-app/src/app/api/{events/search,lfg,reports,tips}/route.ts` 4라우트 배선 · `scripts/build_data_manifest.py` · `scripts/cluster_zero_queries.py` · `tests/168a/` · `docs/168a-*` | 없음 | `pytest tests/168a -q` · `python3 scripts/build_data_manifest.py` → `--check` OK (§7-3 배선은 별도) |
| 18 | `#308` (**167-A**) | `feat/167a-subhub-pokemon-arc-gacha-ssot` | `data/games/pokemon/type-chart.json` · `singles-top10.json` · **`data/games/arc-raiders/weapons-loadouts-maps-v3.json`** · `scripts/validate_subhub_data.py` · `tests/167a/` · `docs/167a-subhub-ssot.md` (신규 7파일) | 없음 | `pytest tests/167a -q` · `python3 scripts/validate_subhub_data.py --check` |
| 19 | `#304` (**166-C**) | `feat/166c-tft-buildup-and-i18n-e2e` | `docs/166c-prelaunch-polish-report.md` · `tests/166c/` (신규 2파일) | 없음 | `pytest tests/166c -q` |
| 20 | `#306` (**169-A**) | `feat/169a-disaster-recovery-and-master-runbook` | `scripts/test_disaster_recovery.py` · `tests/169a/` · `docs/169a-master-release-runbook.md` (신규 3경로) | 없음 | `python3 scripts/test_disaster_recovery.py` (⚠ 결합 트리에서 시나리오 2 는 1체크 실패 — §7-5) · `pytest tests/169a/ -q` |
| 21 | `#293` (**160~162-C**) | `feat/160-162c-go-day1-and-lol-duo-e2e` | `docs/160c·161c·162c` · `tests/160c·161c·162c` | 없음 | `pytest tests/160c tests/161c tests/162c -q` |
| 22 | `#298` (**162~163-C**) | `feat/162c-163c-go-confirmed-and-personalization` | `docs/162c-*` · `docs/163c-*` · `tests/163c/` | 없음 | `python3 -m unittest tests/163c/test_163c_personalization_e2e.py -v` |
| 23 | `#301` (**164~165-C**) | `feat/164c-165c-zero-defect-go-and-live-rehearsal` | `docs/164c-*` · `docs/165c-*` · `tests/164c/` · `tests/165c/` | 없음 | `pytest tests/164c tests/165c -q` |
| 24 | `#310` (**167~169-C**) | `feat/167-169c-e2e-security-and-master-go` | `tests/167c/` · `tests/168c/` · `tests/169c/` · `docs/169c-final-master-go-report.md` (신규 4파일) | 없음 | `pytest tests/167c tests/168c tests/169c -q` |
| 25 | `#311` (**172-A**) | `feat/172a-game-scaffolder-and-exec-sql` | `scripts/scaffold_new_game_hub.py` · `nextjs-app/supabase/analytics_weekly_executive.sql` · `tests/172a/` 2파일 · `docs/172a-*` (신규 5파일) | 없음 | `pytest tests/172a -q` (44) · `python3 scripts/scaffold_new_game_hub.py --help` |
| 26 | `#312` (**171-A**) | `feat/171a-tauri-v2-spec-and-webhook-sim` | `overlay-app/desktop/**` 9파일(`tauri.conf.json` 확장 · `shortcuts.json` · `updater-manifest.schema.json` · 아이콘 5종) · `scripts/simulate_patch_webhook.py` · `tests/171a/` 2파일 · `docs/171a-*` | 없음 | `pytest tests/171a -q` (25) |
| 27 | **170-A** (**이 PR** · #313) | `feat/170a-runbook-final-113a-arc-conflicts` | `docs/170a-master-release-runbook-final.md` · `docs/170a-drift-and-conflicts.md` · `docs/170a-arc-conflict-resolution.md` · `tests/113a/test_113a_migration_map.py` · `tests/170a/` (신규 3 + tests/113a 갱신) | **⚠ 1파일(실측)** `tests/113a/test_113a_migration_map.py` — `#291`(158-A)과 같은 파일(둘 다 환경 호환 개정). **#291 병합 뒤이므로 §3-2 `--theirs`(170-A 판본 = #291 판본 + #305/#299/#294/#303/#306 기준선 포함 상위집합) 로 끝낸다** | `python3 tests/113a/test_113a_migration_map.py` **142 passed · 0 failed** · `pytest tests/170a tests/113a tests/171a tests/172a -q` **95 passed** |

### 1-1. 쌍별 충돌 실측 (`git merge-tree --write-tree`, 27 PR(#287~#313) 모든 쌍 351쌍)

351쌍 중 **36쌍**이 충돌한다(287×25쌍 + 나머지 11쌍 · 아래 표):

| 충돌 쌍 | 충돌 파일 | 비고 |
|---|---|---|
| `#287` × 나머지 25건(`#289`~`#313`, `#288` 제외) | `site/static/css/tool-pages.css` | `#287` 만 `origin/source` 와 다른 이력 체인(`7fa6f398`)에서 갈라져 나옴 — §3-1 대로 해소. `#288` 은 이 파일을 건드리지 않아 충돌 0 |
| `#291` × `#294` | `tests/149a_meta/test_149a_meta_deltas.py` | `#294` 가 `#291` 판본 위에 160-A 호환을 얹은 판본 → `--theirs`(#294). ⚠ 단 `#291` 이 추가한 `lol_baseline_state` 헬퍼는 `#294` 판본에 없다 → `tests/158a` 마커 체크 1건 실패(§7-5) |
| `#292` × `#294` | `docs/159a-auto-sync-meta.workflow.yml` | `#294` 판본이 `#292` 초안 + 게이트 보강 상위집합 → `--theirs`(#294) |
| `#294` × `#299`, `#294` × `#302`, `#299` × `#302` | `docs/160a-release-merge-commands.md` | 같은 경로 add/add — 항상 **나중에 병합하는 최신 판본**(#299 → #302 → 170-A 판본은 이 문서를 수정하지 않음) 채택 |
| `#297` × `#302` | `scripts/build.py` | 서로 다른 지점에 함수 추가 — **§3-3 대로 둘 다 유지** |
| **`#295` × `#309` (신규)** | `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` | `#295`(158-B/159-B 블록)과 `#309`(161-B/162-B/163-B 블록)가 파일 끝 같은 지점에 각각 블록 추가 — **§3-4 대로 둘 다 유지**. `.js`·`.html`·`nextjs-app` 파일은 자동 병합 |
| `#300` × `#303` | `scripts/validate_account_optimizer.py` | `#303` 이 `#300` 파일에 `--builds-check` 를 더한 상위집합 → `--theirs`(#303) |
| `#300` × `#305`, `#303` × `#305` | `data/tft/meta.json` · `scripts/validate_account_optimizer.py` | `#305` 는 `#300` meta 판본 + `#303` validator 판본 기반 확장 상위집합 → 순서 15 에서 `--theirs`(#305) |
| **`#291` × 170-A (신규)** | `tests/113a/test_113a_migration_map.py` | 170-A 의 tests/113a 는 **`#291`(158-A) 판본을 기반으로** #305(+79키=822) · #299(ANANTA 편입 405/156/558) · #294(docs 운영 SQL) · #303/#306(supabase 참조 2파일) 기준선을 얹은 상위집합 → 순서 25 에서 `--theirs`(170-A) |

그 밖의 쌍은 **충돌 0** — 새로 열린 `#307` · `#308` · `#310` · `#311` · `#312` 는 어떤 C군 PR 과도 충돌하지 않는다(#287 의 tool-pages.css 제외 — 신규 파일·독립 라우트 · `overlay-app/desktop` 만 수정). 170-A 도 `#291` tests/113a 외에는 충돌 0. `#295` 는 어떤 PR 과도 코드 충돌이 없다(선행 `og:image:alt` 1줄은 *충돌*이 아니라 *빌드 체크* 문제 — §6).
> 순서를 바꿔도 위 C군 7개 수동 단계(+170-A 1단계)는 피할 수 없다(같은 파일을 두 PR 이 각각 수정). 위 순서는 **의존 관계(앞 PR 산출물을 뒤 PR 의 테스트·리포트가 검증) + 충돌 최소화** 기준이다.
> `#305`(166-A)는 `#300`·`#303` 판본 기반 확장이라 반드시 그 뒤에, `#309`(161~163-B)는 `#295` 뒤에 둔다. `#304`·`#293`·`#298`·`#301`·`#310` 은 앞 PR 들의 결합 실측 테스트·리포트라 반드시 그 뒤에 둔다. `#311`(172-A)·`#312`(171-A)는 독립 신규 트랙이라 어디에 둬도 충돌 0 이지만, 뒤 번호·실측 순서대로 #310 뒤에 둔다. `#306`(169-A)은 `#307`·`#309` 병합 뒤에 두면 `tests/169a` 잔여(§7-5)를 바로 확인할 수 있다.

---

## 2. 병합 전 사전 점검 (읽기 전용 · 원격 무변경)

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git log -1 --format='%H %s' origin/source                      # d6fb7c82... 기대

# 열린 PR 전수 · mergeable · Draft 여부 · head SHA (부록 A 와 대조 — 82건 기대 · 170-A 포함)
gh pr list -R "$REPO" --state open --limit 200 \
  --json number,baseRefName,mergeable,isDraft,headRefOid,title \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, (.isDraft|tostring), .headRefOid[0:8], .title] | @tsv'

# C군 26건 head SHA (부록 B 와 대조)
for n in 287 288 289 290 291 292 293 294 295 296 297 298 299 300 301 302 303 304 305 306 307 308 309 310 311 312; do
  gh pr view "$n" -R "$REPO" --json number,mergeable,isDraft,headRefOid \
    --jq '[.number, .mergeable, .isDraft, .headRefOid[0:12]] | @tsv'
done

# #287·#309 등 충돌 후보 쌍 미리보기 (원격 무변경)
git merge-tree --write-tree --name-only pr287 pr289 >/dev/null && echo '287x289 clean' || echo '287x289 CONFLICT'
```

- 기준 `source` 가 `d6fb7c82` 에서 더 전진했다면: ① §0 분류를 다시 조회하고 ② C군 PR 은 `origin/source` 를 rebase/재검증한 뒤 §1 의 충돌 실측(`git merge-tree` / 스크래치 워크트리)을 다시 돌린다.
- 로컬 병합 시뮬레이션(원격 무변경):

```bash
cd <repo>
git worktree add --detach ../nexa-170a-sim origin/source
cd ../nexa-170a-sim && git checkout -b sim/170a
git -c user.email=sim@local -c user.name=sim-local merge --no-ff --no-commit pr288 && git commit --no-edit
# ... §4-1 순서대로 (충돌은 §3 대로 해소)
cd - && git worktree remove --force ../nexa-170a-sim && git branch -D sim/170a
```

- 170-A 의 `tests/170a/` 로 이 런북·드리프트·아크 대조 문서의 필수 항목 존재를 회귀 확인(읽기 전용):

```bash
python3 -m pytest tests/170a/ tests/113a/ -q
```

---

## 3. 충돌 해소 가이드 (실측 8단계 · 전부 로컬에서 먼저)

### 3-1. `#287` — `site/static/css/tool-pages.css` (1파일)

- 실측: `origin/source`(`d6fb7c82`) 위에 `#287`(`07fb5a41`)를 병합하면 `calendar/index.html` · `feed/index.html` 은 자동 병합, `tool-pages.css` 만 CONFLICT.
- 원인: `#287` 의 base(`7fa6f398`) 파일 끝은 `@media (prefers-reduced-motion: reduce) { .tc * { … } }` 인데, 현 `source` 파일 끝에는 141-B~148-B 블록(285줄)이 뒤에 더 있다.
- **해소 원칙**: `HEAD`(현 `source`) 블록을 그대로 두고, 파일 끝에 `#287` 의 **2줄만 덧붙인다**:

```css
/* CLS & paint optimization: reserve calculator body height before JS mount across all 15 standalone tools */
.tc { min-height: 380px; contain: layout style; }
```

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin source perf/feed-calendar-tools-cls-hardening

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

# (승인 후) source 로 push = 병합 + 운영 배포
git push origin HEAD:source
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

# 13) #302 (164-A) — docs/160a-release-merge-commands.md (add/add) — 단 둘째 항목은 §3-3 수동
git checkout --theirs docs/160a-release-merge-commands.md && git add docs/160a-release-merge-commands.md

# 14) #303 (165-A) — scripts/validate_account_optimizer.py (add/add, #303 이 --builds-check 확장 상위집합)
git checkout --theirs scripts/validate_account_optimizer.py && git add scripts/validate_account_optimizer.py

# 15) #305 (166-A) — data/tft/meta.json · scripts/validate_account_optimizer.py (#300·#303 판본 기반 상위집합)
git checkout --theirs data/tft/meta.json scripts/validate_account_optimizer.py
git add data/tft/meta.json scripts/validate_account_optimizer.py

# 27) 170-A (이 PR · #313) — tests/113a/test_113a_migration_map.py (#291 판본 기반 + 170-A 기준선 상위집합)
git checkout --theirs tests/113a/test_113a_migration_map.py && git add tests/113a/test_113a_migration_map.py
```

### 3-3. `#302` — `scripts/build.py` (content 충돌 · 둘 다 유지)

`#297` 은 `copy_pr274_meta_data()` **아래**에 `# 162-A: LoL 듀오 시너지 SSOT` 블록(`LOL_DUO_SYNERGY_REL` + `copy_lol_duo_synergy_data()`)을 추가하고 `main()` 의 `copy_pr274_meta_data()` 호출 다음에 `copy_lol_duo_synergy_data()` 를 넣었다.
`#302` 도 **같은 두 지점**에 `# 164-A: 선택 산출물 정적 복사` 블록(`OPTIONAL_STATIC_DATA_FILES` + `copy_optional_static_data()`)과 `main()` 호출 `copy_optional_static_data()` 를 넣었다.

해소 결과(실측):

1. 함수 구역 — 두 블록을 순서대로 **둘 다** 둔다:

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

- 해소 후 `python3 -m py_compile scripts/build.py` 로 문법 확인. 충돌 마커(`<<<<<<<`/`=======`/`>>>>>>>`)가 남지 않았는지 `grep -n '^<<<<<<<\|^>>>>>>>' scripts/build.py` 로 확인한다.
- **170-A 메모**: 이 `generated = site.build_generated_data()` 줄이 §7-3 `build_data_manifest.py` 1줄 배선의 기준 앵커다.

### 3-4. `#309` — `site/static/css/lol-solo.css` · `site/static/css/nexa-132b.css` (2파일 · 둘 다 유지 · 신규)

- 실측: `#295` 병합 뒤 `#309`(`e4ebfd6c`)를 병합하면 `lol-solo.css`(1개 hunk) · `nexa-132b.css`(1개 hunk)만 CONFLICT. `site/extra/{lol,silver-palace,tft}/index.html` · `site/static/js/{lol-solo,nexa-132b}.js` · `nextjs-app/...` 은 자동 병합.
- 원인: 두 PR 모두 `origin/source` 기준 파일 끝에 각자 블록을 덧붙였다.
  - `lol-solo.css` — HEAD: `#295` 의 `159-B 모바일 폴리싱` + `158-B LoL 솔로 @390 CLS` 블록 / `#309`: `162-B 상단 3모드 세그먼트 · 듀오 시너지 탐색기` 블록(`.lsx-modes*`·`.lsx-duo-*`).
  - `nexa-132b.css` — HEAD: `#295` 의 `158-B 잔여 CLS 4건` 블록(홈·TFT·실버·LoL) / `#309`: `161-B 3줄 요약 복사·토스트` + `163-B 실버 보유 TOP3·TFT 복합 피벗·즐겨찾기 고정 바` 블록(`.nx161-*`·`.nx163-*`).
- **해소 원칙**: **둘 다 유지** — HEAD 블록 다음에 `#309` 블록을 이어 붙인다(겹치는 선택자 없음 · 순서 무관).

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

- 해소 후 확인: `grep -c 'lsx-duo-search' site/static/css/lol-solo.css`(≥1) · `grep -c 'nx163-favbar' site/static/css/nexa-132b.css`(≥1) · `grep -c 'lsx-hero-main' site/static/css/lol-solo.css`(≥1) — 양쪽 블록이 모두 남아야 한다.

---

## 4. 병합 실행 (승인 후에만 · 지금 실행 금지)

Draft PR 은 그대로 병합할 수 없으므로 `gh pr ready` 로 먼저 해제한다. `source` 로의 병합은 `deploy-pages.yml` 운영 배포를 유발한다.
**순서 고정** — `288 → 287 → 289 → 290 → 291 → 292 → 294 → 296 → 297 → 295 → 299 → 300 → 302 → 303 → 305 → 309 → 307 → 308 → 304 → 306 → 293 → 298 → 301 → 310 → 311 → 312 → 170-A(#313)`.

### 4-1. 전체 실행 순서 (한눈에 · 승인 후)

| # | 실행 | 방식 |
|---|---|---|
| 1 | `#288` | `gh pr ready 288` → `gh pr merge 288 --merge` |
| 2 | `#287` | **§3-1 로컬 merge 해소 → `git push origin HEAD:source`** (`gh pr merge` 불가 — 충돌) |
| 3 | `#289` | `gh pr merge 289 --merge` |
| 4 | `#290` | `gh pr merge 290 --merge` |
| 5 | `#291` | `gh pr merge 291 --merge` (저장 오버레이 번들 35,944 / 37,557 / 31,536 으로 정상화) |
| 6 | `#292` | `gh pr merge 292 --merge` |
| 7 | `#294` | **로컬 merge → §3-2 `--theirs` 2파일 → commit → push** |
| 8 | `#296` | `gh pr merge 296 --merge` |
| 9 | `#297` | `gh pr merge 297 --merge` |
| 10 | `#295` | **선행: §6 `og:image:alt` 1줄 수정(PR #295 브랜치에 커밋)** → `gh pr merge 295 --merge` |
| 11 | `#299` | **로컬 merge → §3-2 `--theirs` 1파일 → commit → push** |
| 12 | `#300` | `gh pr merge 300 --merge` |
| 13 | `#302` | **로컬 merge → §3-2 doc `--theirs` + §3-3 `build.py` 둘 다 유지 → commit → push** |
| 14 | `#303` | **로컬 merge → §3-2 `--theirs` 1파일 → commit → push** |
| 15 | `#305` | **로컬 merge → §3-2 `--theirs` 2파일(`data/tft/meta.json`·`validate_account_optimizer.py`) → commit → push** |
| 16 | `#309` | **로컬 merge → §3-4 CSS 2파일 둘 다 유지 → commit → push** |
| 17 | `#307` | `gh pr merge 307 --merge` |
| 18 | `#308` | `gh pr merge 308 --merge` |
| 19 | `#304` | `gh pr merge 304 --merge` |
| 20 | `#306` | `gh pr merge 306 --merge` |
| 21 | `#293` | `gh pr merge 293 --merge` |
| 22 | `#298` | `gh pr merge 298 --merge` |
| 23 | `#301` | `gh pr merge 301 --merge` |
| 24 | `#310` | `gh pr merge 310 --merge` |
| 25 | `#311` | `gh pr merge 311 --merge` (172-A · 독립 신규 5파일) |
| 26 | `#312` | `gh pr merge 312 --merge` (171-A · 독립 — `overlay-app/desktop/**`) |
| 27 | 170-A (**#313**) | **로컬 merge → §3-2 `--theirs` 1파일(`tests/113a/test_113a_migration_map.py`) → commit → push** (또는 docs/tests 만이라 충돌 해소 후 `gh pr merge`) |
| 28 | §7 재생성·배선 | ① `python3 scripts/build_patch_digest.py --write` → 커밋·push (§7-2) ② `build.py` 1줄 배선 (§7-3) ③ `build_data_manifest.py --check` — 모두 **병합과 별도 커밋** |
| 29 | §8 배포 검증 | 운영 배포 완료 뒤 `verify_live_deployment.py --url https://goldmir-95.github.io` |

- 충돌 8단계(2·7·11·13·14·15·16 + 27)는 모두 **로컬 worktree 에서 `git merge --no-ff --no-commit origin/<pr 브랜치>` → 해소 → `git commit` → `git push origin HEAD:source`** 로 처리한다. push 후 PR 은 자동으로 Closed 된다(`mergedAt` 표시가 필요하면 `gh pr comment <n> --body "로컬 병합 해소 커밋으로 반영(<sha>)"`).
- 충돌 0 단계는 GitHub 병합 루프로 처리한다:

```bash
REPO=GoldMir-95/goldmir-95.github.io
for n in 288 289 290 291 292 296 297 300 307 308 304 306 293 298 301 310 311 312; do  # ⚠ 287/294/299/295/302/303/305/309/170-A 는 별도(§4-1)
  gh pr ready "$n" -R "$REPO"
  gh pr merge "$n" -R "$REPO" --merge            # --delete-branch 는 쓰지 않는다(역추적 보존)
  git fetch origin source && git checkout -B source origin/source
  python3 scripts/build.py --clean && python3 scripts/check_build.py
  python3 tests/run_js_tests.py
done
# ⚠ 이 루프만 돌리면 순서가 깨진다 — §4-1 의 전체 순서표를 그대로 따른다.
```

- 모든 병합 단계 뒤(특히 5 `#291` · 10 `#295` · 11 `#299` · 13 `#302` · 14 `#303` · 15 `#305` · 16 `#309`)에 로컬 검증 3종을 다시 돌린다:

```bash
git fetch origin source && git checkout -B source origin/source
python3 scripts/build.py --clean && python3 scripts/check_build.py
python3 tests/run_js_tests.py
```

- 10 `#295` 병합 체크: `grep -n 'og:image:alt\|og:title' site/extra/ananta/index.html` — `og:image:alt` 가 `ANANTA(무한대) 허브 | NEXA`(= `og:title`) 로 일치하거나 줄이 삭제돼 있어야 통과(§6).
- 11 `#299` 병합 체크: `build.py --clean` 로그에 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` · `check_build.py` **오류 0** · `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` 존재 · `python3 tests/113a/test_113a_migration_map.py` 의 search/sitemap 기준선이 405/156/558 로 바뀜(170-A tests/113a).
- 13 `#302`·14 `#303`·15 `#305` 병합 뒤: `python3 scripts/build_patch_digest.py --check` 가 FAIL 이면 §7-2 재생성. `python3 scripts/validate_account_optimizer.py --check` · `--builds-check` · `--tft-check` OK · `python3 scripts/audit_i18n_parity.py --check` OK · `python3 scripts/ops_health_digest.py` OK 확인.
- 16 `#309` 병합 뒤: `python3 scripts/build.py --clean` 로그에 `162-B`·`163-B` 페이지 배선 확인 · `pytest tests/161b tests/162b tests/163b -q`(Node 있는 환경) · CSS 양쪽 블록 존재(§3-4).
- 17 `#307` 병합 뒤: `python3 scripts/build_data_manifest.py` → `--check` OK · `pytest tests/168a -q`.
- 24 `#310` 병합 뒤: `pytest tests/167c tests/168c tests/169c -q` · §7 전수 게이트.

> ⚠ 160-A 이후 할 일(병합과 별개 · 사람이 GitHub 웹에서):
> ① `.github/workflows/auto-sync-meta.yml` 설치는 `docs/159a-auto-sync-meta.workflow.yml` 초안을 GitHub 웹에서 복사(연결된 GitHub App 에 `workflows` 권한이 없다).
> ② 운영 DB 적용: `nextjs-app/supabase/migrations/001_init_production.sql` → Supabase SQL Editor → 그다음 `analytics_day1.sql`(`docs/160a-day1-ops-kit/analytics_day1.sql`) 실행.
> ③ Next.js/Vercel 라우트(#307 레이트리밋·보안 헤더)는 Vercel 배포에서만 동작 — 정적 GitHub Pages 는 `/api/health` 등이 404 이므로 §8 폴백 스모크로 판정한다.

---

## 5. 구형 PR close 명령 (승인 후에만 · 지금 실행 금지 · 55건)

`gh pr close` 는 코드·커밋을 지우지 않으며 브랜치 ref 도 남는다(`--delete-branch` 쓰지 않음).

```bash
REPO=GoldMir-95/goldmir-95.github.io

# A군 — source 반영 완료 (32건: #252~#281 · #284 · #286)
for n in $(seq 252 281) 284 286; do
  gh pr close "$n" -R "$REPO" \
    --comment "source(d6fb7c82)에 이미 통합·반영 완료됨(PR #282 0d3ed756 / c47f9d6c). 170-A 최종 정리 런북(docs/170a-master-release-runbook-final.md)에 따라 close합니다."
done

# B군 — 구 통합 사이클 stale (22건)
for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do
  gh pr close "$n" -R "$REPO" \
    --comment "구 통합 사이클(integration/026-home-tools, 12-19~22) 대상 stale Draft 입니다. 현 source(d6fb7c82) 기준으로 대체 완료되어 170-A 최종 정리 런북(docs/170a-master-release-runbook-final.md)에 따라 close합니다."
done

# (선택) D군 — C군 병합 확인 후 #283 superseded close
gh pr close 283 -R "$REPO" \
  --comment "회귀 3종 호환·150-A 런북 K1:M1 정정은 158-A(#291)·160-A(#294)가 최신 source(d6fb7c82) 기준으로 반영했습니다. 남은 고유 문서(docs/156a-final-merge-runbook-v2.md·tests/156a)는 별도 확인 후 superseded 로 close 합니다."
```

- 목록(55건): **A 32** = `252`~`281`(30) + `284` + `286` · **B 22** = `69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129` · **D 1** = `283`.
- 권장: **A·B군 54건 먼저 close** → C군(26건 + 170-A)과 D군(`#283`)에는 손대지 않는다.
- close 후 남는 열린 PR = C군 26건 + D군 `#283` + 170-A = **28건** (82 − 54 = 28). D군 `#283` 까지 close 시 **27건**(C 26 + 170-A). C군 26건 + 170-A 병합 후 = **0건**.
- 실행 전 미리보기(원격 무변경):

```bash
gh pr list -R "$REPO" --state open --limit 200 --json number,baseRefName,mergeable,isDraft \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .isDraft] | @tsv'
```

---

## 6. ⚠ 선행 필수 체크 — PR #295 `og:image:alt` 1줄 (수정 필수)

- **현재 상태(실측 · 169-A 와 동일)**: PR #295 (`feat/158-159b`, head `bc3350a1fa`) 의 `site/extra/ananta/index.html`
  - `og:title` = `ANANTA(무한대) 허브 | NEXA` · `og:image:alt` = `NEXA ANANTA 허브` ← **불일치**
- **가드 규칙(실측)**: `scripts/check_build.py::check_seo_071f` 는 모든 HTML 에서 `og:image:alt` == `og:title` 을 요구한다(불일치 시 `… og:image:alt가 페이지 제목과 다름 … (071-F)` 오류). `scripts/build.py` 의 자동 보정은 `content="NEXA"` 일 때만 `og:title` 로 바꾸므로 `"NEXA ANANTA 허브"` 는 그대로 남는다.
- **왜 지금은 안 터지나**: `#295` 단독으로는 ANANTA 가 아직 `EXTRA_APPS` 에 편입되지 않아 이 HTML 이 `dist` 로 복사되지 않는다 → CI 통과. **#299(162-A 마무리 · `data/apps.json` `#tab-calc`)가 병합되는 순간 ANANTA 가 자동 편입 → `check_build.py` 오류 1 → CI 실패.**
- **수정안(둘 중 하나 · `site/**` 는 170-A 권한 밖이라 PR #295 브랜치에서 1줄 수정 필요)**: ① `og:image:alt` content 를 `ANANTA(무한대) 허브 | NEXA` 로 맞춘다 **또는** ② `og:image:alt` 줄을 지운다(→ `build.py` 가 `og:title` 로 자동 주입).
- **검증(170-A 스크래치 워크트리 실측)**: `#295` 병합 직후 1안(`content="ANANTA(무한대) 허브 | NEXA"`)으로 고친 뒤 C군 26건 전부를 §1 순서로 병합한 트리에서 `python3 scripts/build.py --clean` exit 0 · `python3 scripts/check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) 확인.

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

---

## 7. 병합 후 게이트 · 재생성 (C군 26건 + 170-A + §6 선행 수정 결합 실측)

### 7-1. 결합 트리 실측 결과 (`d6fb7c82` + C군 26건 + 170-A · §3 해소 · §6 1줄 포함)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | **exit 0** |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | **exit 0** (`모든 스크립트 동작 확인`) |
| `python3 scripts/compute_meta_deltas.py --check` | OK (LoL previous `data/meta-snapshots/lol-2026-12-26.json` · `baseline_required=False`) |
| `python3 scripts/build_overlay_bundle.py --check` | OK — `tft.json` 35,944 B · `lol.json` 37,557 B · `silver-palace.json` 31,536 B (gzip 9,306 / 8,235 / 10,556) · 전부 < 51,200 B (`#291` 재생성 값 = 결합 트리 재계산 값) |
| `python3 scripts/sync_tft_meta.py --check` | OK (오류 0건) |
| `python3 scripts/sync_lol_duo_synergy.py --check` | OK (총 432쌍 · verified 432 · 역인덱스 173챔피언) |
| `python3 scripts/sync_lol_matchups.py --check` | OK (챔피언 173 · 매치업 1038건 · 표본 하한 1000판 · 패치 16.24) |
| `python3 scripts/validate_account_optimizer.py --check` | OK (캐릭터 20명 · 속성 7 · 활력 240 · 구간 3) |
| `python3 scripts/validate_account_optimizer.py --builds-check` | OK (캐릭터 20명 · 빌드 verified 19 · unverified 1 · 필드 verified 76 · 가이드 대조 충돌 12건) |
| `python3 scripts/validate_account_optimizer.py --tft-check` | OK (덱 11 · 증강 20 · 재료 8 · 빌드업 레벨 44 verified 33/unverified 11 · 초밥 우선순위 11 verified 2/unverified 9 · 오버레이 3종 < 50KB) |
| `python3 scripts/audit_i18n_parity.py --check` | OK (`#305` 반영 — 키 **822** · ko/en/zh-Hant · 셀 **2466/2466** · 누락 0 · 빈 문자열 0 · 플레이스홀더 불일치 0) |
| `python3 scripts/ops_health_digest.py` | rc 0 (로컬 파일만 · 마크다운 다이제스트 생성) |
| `python3 scripts/build_patch_digest.py --check` | ❌ **FAIL (rc 1)** → **§7-2 재생성 1회 필요** |
| `python3 scripts/build_data_manifest.py` → `--check` | 생성 OK — `dist/data` JSON **11개 · 1,683,785 bytes** · `--check` OK (원격 무변경 측정) |
| `python3 tests/113a/test_113a_migration_map.py` (170-A 갱신본) | **142 passed · 0 failed** (source 단독 142/0 · C군 24건 결합 134/8 → 170-A 갱신 후 142/0 · 26건+170-A 결합 142/0 — 환경 호환) |
| 결합 트리 대상 pytest 스위트(169a·166a·167a·168a·167c·168c·169c·161b·162b·163b·164a·147a·158a·171a·172a) | **295 passed · 13 failed** (C군 24건 결합 226 passed · 13 failed → #311·#312 추가 후 295 passed · 13 failed) — 잔여는 §7-5 (코드 결함 0 · 결합 호환·환경·레거시) |
| `pytest tests/170a tests/113a tests/171a tests/172a -q` (26건 + 170-A) | **95 passed** |

### 7-2. `build_patch_digest.py --check` FAIL — 원인과 재생성 (실측 · 4줄)

- 원인: `#291` 이 `data/generated/meta-deltas.json` 을 재생성해 `baseline_status.lol.baseline_required` 가 `true → false`, `games.lol.trend_counts` 가 `{new:24, same:0} → {new:0, same:24}` 로 바뀌었는데, **`#302` 의 `data/generated/patch-digest.json` 은 `source` 시점 meta-deltas(기본값 true)로 만든 것**이다. 두 PR 이 모두 들어가면 재계산 결과와 저장본이 4줄 달라진다(LoL 요약 3번째 줄 `baseline_required=true→false` + `data_basis.meta_deltas` 2필드).
- 해소(병합 후 1회 · **승인 후**):

```bash
python3 scripts/build_patch_digest.py --check     # FAIL 확인(rc 1)
python3 scripts/build_patch_digest.py --write     # data/generated/patch-digest.json 4줄 갱신
python3 scripts/build_patch_digest.py --check     # rc 0 확인
git add data/generated/patch-digest.json && git commit -m "chore(patch-digest): #291 meta-deltas 반영 재생성" && git push origin source
```

- 재생성 후 실측 diff: `data/generated/patch-digest.json` **4 lines(+4/−4)** — ① lol `summary_lines[2]` `baseline_required=true→false` ② `data_basis.meta_deltas.baseline_required true→false` ③ `trend_counts.new 24→0` ④ `trend_counts.same 0→24`.
- 재생성 뒤 `tests/164a` 는 `test_saved_matches_recomputed` · `test_cli_check_exit_zero` 가 통과하지만, `test_meta_deltas_reflected_in_summary`(LoL `baseline_required is True` 고정)는 **재생성 전제로 후속 갱신 필요**(§7-5).

### 7-3. `scripts/build.py` 1줄 배선 가이드 — `build_data_manifest.py` (168-A §3.4 · 170-A 권한 밖)

`#307`(168-A)는 `scripts/build.py` 를 수정하지 않았다(`#302` 와의 충돌 회피). 병합 뒤 배선하려면 **`main()` 의 `generated = site.build_generated_data()` 바로 다음 줄**에 아래 **1줄**을 넣는다(`build.py` 가 이미 `scripts/` 를 `sys.path` 에 넣으므로 import 된다). §3-3 해소 뒤 기준으로는 `copy_optional_static_data()` 다음, `generated = site.build_generated_data()` 다음 줄이다.

```python
    import build_data_manifest; build_data_manifest.write_manifest()  # 168-A: dist/data/manifest.json
```

- 그 줄은 `dist/data/**` 를 모두 만든 뒤(복사 6종 + 생성 데이터) 실행되므로 최신 JSON 전체를 담는다.
- `build.py` 에서 호출 가능한 진입점은 `build_data_manifest.write_manifest(data_dir=ROOT/"dist"/"data")` (생성만; `--check` 는 CI·수동에서 `python3 scripts/build_data_manifest.py --check` 로 따로 돌린다).
- `dist/**` 는 커밋하지 않는다 — `manifest.json` 도 빌드 산출물이다.
- 배선 후 검증(실측 기대): `python3 scripts/build.py --clean` → `dist/data/manifest.json` 존재(11개 JSON · 1,683,785 bytes) · `python3 scripts/build_data_manifest.py --check` → `OK — 11개 JSON 일치`.
- ⚠ `scripts/build.py` 는 170-A 허용 영역 밖이라 이 PR 에서는 수정하지 않는다 — **병합 후 별도 커밋**으로 진행한다.

### 7-4. 오버레이 저장 번들 재생성 체크리스트 → `docs/170a-drift-and-conflicts.md` §2

- **source 단독(d6fb7c82)**: `python3 scripts/build_overlay_bundle.py --check` **FAIL** — 저장 `overlay-app/api/generated/*.json` 이 `tft 33,889 / lol 33,318 / silver-palace 31,380` B, 재계산 `36,007 / 37,687 / 31,536` B (저장 번들이 PR #274 요약 데이터 반영 전 생성본).
- **`#291`(순서 5) 병합이 이 번들을 재생성**(`tft 35,944 / lol 37,557 / silver-palace 31,536` B) → 결합 트리 `--check` **OK**. (`#305` 166a 문서가 기록한 36,007/37,687/31,536 은 `#291`·`#300`·`#305` 병합 전 기준선 값이라 결합 트리 값과 다르다 — `tests/166a` 2체크 하드코딩과 함께 §7-5 참조.)
- 병합 직후 체크리스트(승인 후):
  1. `#291` 병합 뒤 `python3 scripts/build_overlay_bundle.py --check` → OK 확인(FAIL 이면 `python3 scripts/build_overlay_bundle.py` 로 재생성 → `overlay-app/api/generated/*.json` 커밋 — `overlay-app/**` 는 170-A 권한 밖).
  2. `#300`·`#305` 병합 뒤 `python3 scripts/validate_account_optimizer.py --tft-check` → 오버레이 3종 < 50KB 확인.
  3. 전체 병합 뒤 `python3 scripts/build_overlay_bundle.py --check` → OK(35,944/37,557/31,536 · gzip 9,306/8,235/10,556) · `python3 scripts/ops_health_digest.py` rc 0.
  4. §7-2 `build_patch_digest.py --write` · §7-3 `build_data_manifest.py`.
  5. `build.py --clean` · `check_build.py` · `run_js_tests.py` · `pytest tests/113a tests/170a -q`.

### 7-5. 결합 트리 테스트 잔여 13건 (실측 · 코드 결함 아님 — 후속 갱신 대상)

> C군 24건 결합에서 226 passed · 13 failed, #311·#312 추가(26건 + 170-A)에서 295 passed · 13 failed — **잔여 13건 구성은 동일**하다(`tests/171a` 25 · `tests/172a` 44 는 전부 통과).

| 스위트 | 실패 | 원인 |
|---|---|---|
| `tests/169a` | 4 (`test_cli_exit_zero_and_stdout_is_pure_json`·`test_json_reports_4_of_4_pass`·`test_text_report_lists_all_scenarios`·`test_run_scenarios_report_is_all_pass`) | `#307`(168-A)이 `nextjs-app/src/app/api/events/search/route.ts` 의 202 응답 줄을 `headers: NO_STORE` → `headers: okHeaders` 로 바꿔 `scripts/test_disaster_recovery.py` 시나리오 2 의 문자열 체크 1/19 실패 → `3/4 PASS`·exit 1. **결합 호환 갱신 필요**(169-A 파일은 수정 금지 범위) |
| `tests/166a` | 2 (`test_overlay_sizes_all_under_50kb`·`test_markdown_is_single_digest_with_four_sections`) | 번들 크기 36,007/37,687/31,536 B 하드코딩 → 결합 트리 실제 35,944/37,557/31,536 B (`#291` 재생성 후 값). **기준선 갱신 필요** |
| `tests/164a` | 2 (`test_meta_deltas_reflected_in_summary`·`Test147aEnvironmentCompat::test_147a_suite_passes_in_current_tree`) | LoL `baseline_required is True` 고정(§7-2 재생성 후 false) · `tests/147a` 기준선 1건 실패 전파 |
| `tests/147a` | 1 (`test_guard_blocks_pr266_minimal_page_chrome_contract`) | **source 단독 기준선 결함** — 임시 i18n 으로 키를 지우고 `ananta_hub_i18n_present()` 는 실제 파일을 읽는 불일치(169-A 와 동일) |
| `tests/158a` | 1 (`test_regression_three_suites_env_compat_markers`) | `#294` `--theirs` 판본에 `#291` 이 넣은 `def lol_baseline_state` 헬퍼가 없음 → 마커 체크 실패. **수동 합집합 또는 마커 갱신 필요** |
| `tests/162b` · `tests/163b` | 3 (`test_normalize_duo_with_fixture`·`test_sp_top3_missing_share_vitality`·`test_tft_composite_pivot`) | 이 환경에 `node` 바이너리 없음(`FileNotFoundError: 'node'`) — CI(Node 22)에서는 실행됨 |

- 기준선 대비(참고): `tests/147a` 1 failed 는 source 단독(`d6fb7c82`)에서도 동일. `tests/113a` 는 **170-A 갱신본으로 결합 트리 142 passed · 0 failed** (갱신 전 `#291` 판본은 134 passed · 8 failed — `docs/170a-drift-and-conflicts.md` §1).

---

## 8. 배포 직후 검증 — `verify_live_deployment.py` (승인 후 · 배포 후에만)

`scripts/verify_live_deployment.py` 는 PR #303(165-A)이 추가한다 — **#303 병합 후**의 `source`(= 운영 배포)에서만 존재한다. 5개 묶음을 `--url` 하나로 10초 예산 안에 검증한다(표준 라이브러리만 사용 · 외부 의존 0).

```bash
# (승인 후 · 운영 배포가 끝난 뒤에만 실행)
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --json
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --timeout 3 --budget 10
```

- CLI 옵션(실측 `--help`): `--url`(필수) · `--timeout`(요청 1건 타임아웃 초, 기본 3.0) · `--budget`(전체 마감 예산 초, 기본 10.0) · `--json`(결과를 JSON 으로 출력).
- 검증 항목: ① `/api/health` 200 JSON `ok:true` ② `/sitemap.xml` · `/robots.txt` ③ 3대 허브 핵심 JSON 5종(`duo-synergy`·`matchup-counters`·`account-optimizer`·`patch-digest`·`meta.json`) ④ `/api/events/search` PII 35+ 차단(`zero_result_query:null`) + 정상 검색어 1건 통과 ⑤ `/api/overlay/v1/{tft,lol,silver-palace}` 200 · 50KB(51,200B) 미만 · ETag · `If-None-Match` 304 · 미지원 게임 404.
- 종료 코드: **0 = 전부 PASS · 1 = 하나라도 FAIL · 2 = 잘못된 URL/옵션**. `--json` 출력은 `{ok, url, checked_at, budget_s, elapsed_s, summary, checks[]}`.
- `--budget`(기본 10초)은 시작 시점부터 전체 마감 — 남은 예산을 넘는 항목은 실행하지 않고 FAIL(예산 초과)로 표시.
- ⚠ 이 경로의 `/api/health` · `/api/overlay/...` · `/api/events/search` 는 Next/Vercel 트랙(#303 병합만으로는 부재할 수 있음)이다. 정적 GitHub Pages 호스트에서 404 가 나오면 ①~⑤ 중 ①④⑤ 는 FAIL 로 뜬다 — 그때는 `verify_full_release_gate.py --require-all` 와 아래 스모크로 대체 판정한다:

```bash
# #303 병합 전 · 정적 호스트 폴백 스모크 (승인 후 · 배포 후)
curl -sS -o /dev/null -w 'home %{http_code}\n' https://goldmir-95.github.io/
curl -sS -o /dev/null -w 'sitemap %{http_code}\n' https://goldmir-95.github.io/sitemap.xml
curl -sS -o /dev/null -w 'robots %{http_code}\n' https://goldmir-95.github.io/robots.txt
curl -sS -o /dev/null -w 'ananta %{http_code}\n' https://goldmir-95.github.io/ananta/
curl -sS -o /dev/null -w 'overlay-tft %{http_code}\n' https://goldmir-95.github.io/api/overlay/v1/tft
python3 scripts/verify_full_release_gate.py --require-all
```

---

## 9. 이번 작업(170-A) 변경 요약

| 파일 | 내용 |
|---|---|
| `docs/170a-master-release-runbook-final.md` | 이 문서 — 열린 PR 82건 실측 분류(170-A 포함) · C군 26건 + 170-A 충돌 8단계 병합 순서 · close 55건 · `og:image:alt` 선행 체크 · `build_patch_digest.py --write` 재생성 · `build_data_manifest.py` 1줄 배선 · `verify_live_deployment.py --url` 배포 검증 |
| `docs/170a-drift-and-conflicts.md` | tests/113a 스냅샷 드리프트(i18n 743→822 · localStorage 87→90 · ANANTA 편입 399→405/155→156/556→558 · SQL docs 1 · supabase 참조 2) · `overlay-app/api/generated/**` 저장 번들 불일치(33,889/33,318/31,380 → 35,944/37,557/31,536) · 병합 직후 재생성 체크리스트 · 결합 트리 잔여 테스트 |
| `docs/170a-arc-conflict-resolution.md` | PR #308 v3 JSON 의 아크 레이더스 무기 수치 충돌 9건(4 numeric_conflict + 5 unit_mismatch_candidate) 출처별 대조표 · 권장안 확정(추측 수정 금지) |
| `tests/113a/test_113a_migration_map.py` | `#291`(158-A) 환경 호환 판본 기반 + 170-A 기준선: `I18N_166A_KEYS`(79키=822) · ANANTA EXTRA_APPS 편입 기준선(search 405·kind 57/189·lang +2·sitemap 156/558) · `STACK_EXTRA_SQL_DOCS`(docs 운영 SQL 1) · supabase 참조 허용 7파일(최대 8건) · MIGRATION 환경 의존 10필드 |
| `tests/170a/` | 이 런북·드리프트·아크 대조 문서의 필수 항목 회귀 테스트 3종(신규) |
| (문서만) | `#311`(172-A)·`#312`(171-A) 반영: C군 26건·열린 PR 82건(170-A #313 포함)·27 PR 쌍별 351쌍 중 36쌍 |

- **무수정(허용 영역 준수)**: `site/**` · `data/**` · `scripts/build.py` · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` · `docs/169a-master-release-runbook.md` · `docs/113a-*`.
- **실행 없음**: `gh pr ready` · `gh pr merge` · `gh pr close` · `git push origin HEAD:source` · 운영 배포 0건. 테스트용 임시 클론(`work/nexa-170a`)과 스크래치 워크트리(`sim/170a`, 로컬)만 사용했다.
- 170-A 검증 실측: `python3 scripts/build.py --clean` exit 0 · `python3 scripts/check_build.py` 오류 0 · 경고 0(콘텐츠 123 · HTML 162) · `python3 tests/run_js_tests.py` exit 0 · `python3 tests/113a/test_113a_migration_map.py` **142 passed · 0 failed** · `python3 -m pytest tests/113a tests/170a -q` 통과.

---

## 부록 A — 열린 PR 82건 실측 표 (2026-12-27 19:36:02 KST · `gh pr list --state open --limit 200` · 170-A #313 포함)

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
| #313 | `source` | MERGEABLE | Draft | ? | [170-A] PR #305~#310 반영 마스터 병합 런북 최종판 · tests/113a 최신화 · 아크 충돌 9건 대조 |

- 분류 근거: A·B·D 는 158-A(`docs/158a-pr-cleanup-and-merge-plan.md`)·164-A 런북·169-A 실측과 동일 번호. C 의 `#287`~`#312` 26건은 `source` 미반영 유효 최신 PR 이다. 170-A(#313)는 이 문서를 더한 C군 마지막 항목.
- `#287` 만 `CONFLICTING`(base 와 다른 이력 체인 — §3-1), 나머지 C군 25건(`#288`~`#312`)은 `MERGEABLE` · 전부 Draft. 170-A(#313)도 `MERGEABLE` · Draft.

## 부록 B — C군 26건 Head SHA 실측 (2026-12-27 19:36:02 KST · `gh pr view <n> --json headRefOid`)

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
| #313 (170-A · 이 PR) | 이 PR 의 head — 갱신 커밋으로 변동: `gh pr view 313 --json headRefOid` 로 확인 | `feat/170a-runbook-final-113a-arc-conflicts` | MERGEABLE | Draft (170-A 이 PR) |

> head SHA 는 19:36:02 KST 실측이다. 병합 직전 `gh pr view <n> --json headRefOid` 로 다시 확인한다(그 사이 push 되면 SHA 가 달라진다).

## 부록 C — close 대상 구형 PR 55건 (승인 후에만 · §5)

- **A군 32건 (source 반영 완료)**: `252` `253` `254` `255` `256` `257` `258` `259` `260` `261` `262` `263` `264` `265` `266` `267` `268` `269` `270` `271` `272` `273` `274` `275` `276` `277` `278` `279` `280` `281` `284` `286`
- **B군 22건 (구 통합 사이클 stale)**: `69` `76` `77` `79` `85` `87` `89` `90` `99` `101` `103` `104` `106` `109` `111` `115` `117` `118` `121` `122` `127` `129`
- **D군 1건 (superseded · C군 병합 확인 후)**: `283`
- 검산: 32 + 22 + 1 = 55건. 82 − 54(A+B) = 28 → D `#283` 까지 close 시 27 → C 26건 + 170-A 병합 후 0건.
