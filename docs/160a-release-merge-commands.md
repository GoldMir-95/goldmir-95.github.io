# 160-A → 165-A — 최종 릴리스 병합 순서 · 구형 PR 정리 원샷 런북 (164-A 통합 최신화)

> 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`)
> PR 목록 조회: **2026-12-27 17:11 KST** (`gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 200`) → **열린 PR 67건** (PR #299 작성 시점)
> **164-A(PR #302) 갱신 (2026-12-27 KST)**: 이 판본은 **PR #299(162-A 마무리)의 판본을 기반**으로 164-A 가 이어받아 최신화했다. 그 사이 **#300**(163-A) · **#301**(164~165-C 결합 실측)가 열려 열린 PR 은 **70건**이 됐고, 이 PR(164-A) Draft 생성 후 **71건**이 된다. 165-A(LoL 카운터 상성·실버 육성 빌드·스모크 검증기)는 PR 생성 후 합산한다.
> **병합 순서 끝머리**: `… → #298 → #300(163-A) → 164-A → 165-A → #301(164~165-C)` — **#299(162-A 마무리) 다음에 #300, 그 다음 164-A, 그 다음 165-A** 다.
> **⚠ 병합 전 필수 선행 수정**: PR #295 `site/extra/ananta/index.html` 의 **`og:image:alt` 1줄**(§6) — 안 고치면 #299 병합 순간 `check_build.py` 오류 1 → CI 실패.
> #294 작성(16:22 KST) 뒤 새로 열린 PR: **#293**(160~162-C) · **#294**(160-A, 이 런북 원본) · **#295**(158~159-B) · **#296**(161-A) · **#297**(162-A) · **#298**(162~163-C) · **#299**(162-A 마무리) · **#300**(163-A) · **#301**(164~165-C).
>
> **이 문서는 명령·순서만 확정한다 — 실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다.**
> 모든 병합·close 는 **사용자 명시 승인 후**에만 실행한다. `source` 로의 push(병합)는 곧 `deploy-pages.yml` 운영 배포다.

---

## 0. 분류 요약 (열린 PR 67건 전부)

| 분류 | 건수 | PR 번호 | 근거 |
|---|---|---|---|
| **A. `source` 반영 완료 — close 후보** | 32 | `#252`~`#281`(30) · `#284` · `#286` | #282(`0d3ed756`)·`c47f9d6c` 통합 배포본에 반영. 158-A(PR #291)가 `d6fb7c82` 트리에서 추가 라인 실측 **95.7~100%** 반영 확인 — `source` 가 그 뒤 바뀌지 않아(기준 `d6fb7c82` 동일) 판정 유효 |
| **B. 구 통합 사이클 stale — close 후보** | 22 | `integration/026-home-tools` base 21건(`#69` `#76` `#77` `#79` `#85` `#87` `#89` `#90` `#99` `#101` `#103` `#104` `#106` `#109` `#111` `#115` `#117` `#118` `#121` `#122` `#127`) + `#129` | 12-19~22 구 사이클 Draft. 현 `source` 와 공통 조상이 아니어서 적용 불가·대체 완료. `#129`(Gemini Sprint 1, base source)는 이력 분리 + 대상 파일(`data/ssot/redeem_codes.json`·`scripts/validate_ssot.py`·`site/static/js/nexa-metrics.js`) 부재 |
| **C. 유효 최신 PR — 검토 후 병합** | 12 | `#287` `#288` `#289` `#290` `#291` `#292` `#293` `#294` `#295` `#296` `#297` `#298` | 아직 `source` 미반영. `#287` 만 `CONFLICTING` — **충돌 1파일 `site/static/css/tool-pages.css`** (§3 해소 가이드). 나머지 11건 `mergeable=MERGEABLE` |
| **D. 158-A 가 대체 — 병합 후 superseded close 후보** | 1 | `#283` (156-A) | 회귀 3종 호환·150-A 런북 `K1:M1` 정정은 158-A(#291)가 최신 `d6fb7c82` 기준으로 반영. 남는 고유 자산 `docs/156a-final-merge-runbook-v2.md`·`tests/156a/*` 만 별도 판단해 close |
| **E. 이번 작업(162-A 마무리)** | — | 이 PR = **PR #299** (`feat/162a-ananta-href-and-merge-runbook`) | Draft · base `source`. PR 생성 후 C 로 합산(67 → 68건) |
| **F. 진행 중(PR 미생성)** | — | `163-A` (`feat/163a-account-optimizer-and-tft-pivot`) | 병렬 진행 중. `data/tft/meta.json` · `data/game-data/silver-palace/account-optimizer.json` · `scripts/validate_account_optimizer.py` · `tests/163a/` · `docs/163a-*`. PR 이 열리면 C 로 합산 |

합계 검산: 32 + 22 + 12 + 1 = **67** (PR #299 작성 시점 조회된 열린 PR 전부 — 부록 A 표).
> **164-A 갱신 시점 분류(2026-12-27 KST · 열린 PR 70건 = 67 + #299 + #300 + #301)**:
> · C군(유효 최신 PR)에 **#299**(162-A 마무리 · `feat/162a-ananta-href-and-merge-runbook`) · **#300**(163-A · `feat/163a-account-optimizer-and-tft-pivot`) · **#301**(164~165-C · `feat/164c-165c-zero-defect-go-and-live-rehearsal`) 이 더해진다.
> · **164-A**(이 PR · `feat/164a-patch-digest-and-ananta-tests`)는 Draft 생성 후 C군 합산 → 71건.
> · **165-A**(`feat/165a-lol-matchups-sp-builds-live-smoke` — `data/lol/matchup-counters.json` · `character-builds.json` · `verify_live_deployment.py` · `tests/165a/`)는 PR 생성 후 C군 합산.
> · #299 · #300 · #301 모두 `MERGEABLE` · Draft (2026-12-27 KST `gh pr list --state open` 실측).
A·B 분류는 158-A 의 추가 라인 실측(`docs/158a-pr-cleanup-and-merge-plan.md`, 같은 기준 `d6fb7c82`)을 근거로 하며,
이 런북 작성 시점의 `gh pr list` 67건과 번호가 일치한다.
C군 12건의 교차 충돌 실측(`git merge-tree`, `origin/source` 기준): **`#287` × 전 PR 1파일(`site/static/css/tool-pages.css`)** · **`#291` × `#294` 1파일(`tests/149a_meta/test_149a_meta_deltas.py`)** · **`#292` × `#294` 1파일(`docs/159a-auto-sync-meta.workflow.yml`)** 뿐이고, 나머지 쌍은 충돌 0 이다.

---

## 1. 최종 병합 순서 (`d6fb7c82` 기준 · 승인 후)

| 순서 | PR | 브랜치 | 변경 요약 | 선행 조건 | 병합 후 확인 |
|---|---|---|---|---|---|
| 1 | `#288` | `feat/dx-preflight-and-quality-guard` | `docs/DEV-PREFLIGHT-GUIDE.md` · `scripts/preflight.py` · `tests/verify_site_quality.py` | 충돌 0 (그대로) | `python3 scripts/preflight.py --help` · `pytest tests/verify_site_quality.py` |
| 2 | `#287` | `perf/feed-calendar-tools-cls-hardening` | `site/static/css/tool-pages.css` · `site/extra/calendar/index.html` · `site/extra/feed/index.html` | **§3 충돌 해소(rebase/cherry-pick) 선행** | `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` |
| 3 | `#289` | `feat/157c-pr282-unconditional-go` | `docs/157c-pr282-unconditional-go.md` · `tests/157c/` | 충돌 0 | `python3 -m pytest tests/157c/ -q` |
| 4 | `#290` | `feat/158-159c-final-go-and-prelaunch-benchmark` | `docs/158c-*` · `docs/159c-*` · `tests/158c/` · `tests/159c/` | 충돌 0 | `python3 -m pytest tests/158c/ tests/159c/ -q` |
| 5 | `#291` | `feat/158a-bundle-gate-lol-solo-cleanup` | `data/generated/meta-deltas.json`·`overlay-app/api/generated/*.json` 재생성 · `tests/149a_meta` 156-A 호환 · `docs/158a-*` · 구형 PR 정리표 | 충돌 0 | `python3 scripts/compute_meta_deltas.py --check` · `python3 scripts/build_overlay_bundle.py --check` · `pytest tests/149a_meta tests/158a -q` |
| 6 | `#292` | `feat/159a-launch-seed-and-auto-sync-workflow` | `docs/159a-auto-sync-meta.workflow.yml` 초안 · `docs/159a-vercel-supabase-sheets-seed/` 시드·검증기 · `tests/159a/` | 충돌 0 | `pytest tests/159a/ -q` |
| 7 | `#294` (**160-A**) | `feat/160a-tft-sync-094b-day1-ops-kit` | `scripts/sync_tft_meta.py` 094-B 수리 · `docs/159a-auto-sync-meta.workflow.yml` 게이트 보강 · `tests/149a_meta` 동기화 호환 · `docs/160a-day1-ops-kit/` · `docs/160a-release-merge-commands.md`(원본 — 이 PR 판본이 대체) · `tests/160a/` | **#291 · #292 병합 후** (같은 파일 `tests/149a_meta/test_149a_meta_deltas.py` · `docs/159a-auto-sync-meta.workflow.yml` 을 #291·#292 의 최신본 위에서 수정) | `pytest tests/160a tests/149a_meta -q` · `build.py --clean` · `check_build.py` · `tests/run_js_tests.py` · `python3 scripts/sync_tft_meta.py --check` |
| 8 | `#296` (**161-A**) | `feat/161a-zero-query-drafts-and-weekly-kpi` | 신규 4파일 — `scripts/export_zero_query_drafts.py` · `scripts/weekly_kpi_digest.py` · `docs/161a-ops-automation.md` · `tests/161a/` | 충돌 0 (신규 파일만 · 기존 수정 0) | `pytest tests/161a/ -q` |
| 9 | `#297` (**162-A**) | `feat/162a-lol-duo-synergy-pipeline` | `data/lol/duo-synergy.json`(실측 432쌍) · `scripts/sync_lol_duo_synergy.py` · `scripts/build.py` +52줄 · `docs/162a-lol-duo-synergy.md` · `tests/162a/` | 충돌 0 | `pytest tests/162a tests/lol_solo -q` · `python3 scripts/sync_lol_duo_synergy.py --check` |
| 10 | `#295` (**158~159-B**) | `feat/158-159b` | `site/extra/ananta/index.html` ANANTA 계약 보강 · `site/extra/tft/index.html` · `site/static/css/{lol-solo,nexa-132b}.css` · `overlay-app/ui/` · `docs/158b·159b` · `tests/158b·159b` | 충돌 0 — **⚠ 병합 전 `site/extra/ananta/index.html` 의 `og:image:alt` 1줄 선수정 필수(§6)** | `pytest tests/158b tests/159b -q` · `build.py --clean` · `check_build.py` · `run_js_tests.py` |
| 11 | **162-A 마무리** (이 PR · **#299**) | `feat/162a-ananta-href-and-merge-runbook` | `data/apps.json` 1줄(`pending_apps.ananta.tools[0].href` → `#tab-calc`) · 이 런북 최신화 · `docs/162a-ananta-finish.md` · `tests/162a_ananta/` | **#295 · #294 병합 후** — #294 가 먼저 들어가면 `docs/160a-release-merge-commands.md` 1파일 add/add 충돌 → **이 PR 최신본 채택** | `pytest tests/162a_ananta -q` · `build.py --clean`(로그 `예약 허브 ananta 편입됨 — EXTRA_APPS`) · `check_build.py` **오류 0** · `run_js_tests.py` |
| 12 | `#293` (**160~162-C**) | `feat/160-162c-go-day1-and-lol-duo-e2e` | `docs/160c·161c·162c` · `tests/160c·161c·162c` (신규 6파일) — UNCONDITIONAL GO 게이트 · Day 1 라이브/GA4 게이트 · LoL 듀오 8매트릭스 E2E | **#297 · #295 · 본 PR 병합 후** (결합 실측 대상을 검증) | `python3 -m pytest tests/160c tests/161c tests/162c -q` |
| 13 | `#298` (**162~163-C**) | `feat/162c-163c-go-confirmed-and-personalization` | `docs/162c-unconditional-go-confirmed.md`(source + #288·#291·#292·#294·#295·#296·#297 결합 54회 CLS 재측정) · `docs/163c-personalization-e2e-report.md` · `tests/163c/` (신규 3파일) | **#295 · #297 · 본 PR 병합 후** (결합 실측 리포트) | `python3 -m unittest tests/163c/test_163c_personalization_e2e.py -v` |
| 14 | **#300** (**163-A**) | `feat/163a-account-optimizer-and-tft-pivot` | `data/game-data/silver-palace/account-optimizer.json` · `scripts/validate_account_optimizer.py` · `data/tft/meta.json`(`aug_tags`·`core_augments` 확장) · `tests/163a/` · `docs/163a-*` | **#299 뒤** (PR #300 생성됨 · MERGEABLE) | `pytest tests/163a tests/126a tests/133a -q` · `scripts/validate_account_optimizer.py` · `build_overlay_bundle.py --check`(<50KB) · `build.py --clean` 로그 `164-A 선택 데이터 복사 — 2종` |
| 15 | **164-A** (이 PR · **#302**) | `feat/164a-patch-digest-and-ananta-tests` | `data/generated/patch-digest.json` · `scripts/build_patch_digest.py` · `scripts/build.py`(`copy_optional_static_data` `if path.exists():` 가드) · `tests/147a/`(ANANTA 환경 호환) · `tests/164a/` · 이 런북 최신화 · `docs/164a-*` | **#299 · #300 병합 후** — #299 와 이 문서 add/add 1파일 충돌 → **164-A 판본 채택** | `python3 scripts/build_patch_digest.py --check` · `pytest tests/147a tests/164a -q` · `build.py --clean` · `check_build.py` 오류 0 · `dist/data/generated/patch-digest.json` 존재 · `run_js_tests.py` |
| 16 | **165-A** (PR 생성 후) | `feat/165a-lol-matchups-sp-builds-live-smoke` | `data/lol/matchup-counters.json` · `scripts/sync_lol_matchups.py` · `data/game-data/silver-palace/character-builds.json` · `scripts/validate_account_optimizer.py` 확장 · `scripts/verify_live_deployment.py` · `tests/165a/` · `docs/165a-*` | **164-A 뒤** (PR 생성 후 이 자리 — `build.py` 는 건드리지 않는다) | `pytest tests/165a -q` · `build.py --clean` 로그 `164-A 선택 데이터 복사 — 3종`(+`matchup-counters.json`) · `python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io` |
| 17 | `#301` (**164~165-C**) | `feat/164c-165c-zero-defect-go-and-live-rehearsal` | `docs/164c-*` · `docs/165c-*` · `tests/164c/` · `tests/165c/` (신규 4파일) — 164~165-A 결합 실측 무결점 GO · 카운터/빌드/실배포 모의 리허설 | **#299 · #300 · 164-A · 165-A 병합 후** (결합 실측 대상) | `pytest tests/164c tests/165c -q` |

- `#288`~`#298` 와 160-A 의 파일 교집합은 0에 가깝지만, **160-A 는 #291 · #292 와 두 파일이 겹친다**:
  - `tests/149a_meta/test_149a_meta_deltas.py` — 160-A 는 **#291 의 버전을 base 로** 그 위에 160-A 호환(스키마·불변식 / 고정 날짜 스냅샷 분리)을 얹었다.
  - `docs/159a-auto-sync-meta.workflow.yml` — 160-A 는 **#292 의 파일을 그대로 가져와** `build.py --clean` + `check_build.py` 게이트 · `data/tool-pages.json` add-paths · no-op `updated` 키를 보강했다.
  → 두 PR 이 먼저 병합되면 160-A 는 그 위에서 깨끗하게 병합된다. 순서를 바꾸면 충돌·누락이 생긴다.
- `#287` 만 rebase 가 선행돼야 한다(§3). 나머지는 현재 `mergeable=MERGEABLE`.
- **162-A 마무리(이 PR)는 #295 · #294 뒤에 온다** — ① `#295` 의 `site/extra/ananta/index.html` 이 있어야 `extra_app_contract_missing("ananta")` 가 0건이 되어 ANANTA 가 자동 편입된다. ② 이 PR 의 `docs/160a-release-merge-commands.md` 는 #294 원본을 최신화한 판본이라 #294 와 add/add 1파일 충돌한다 → 이 PR 쪽을 채택한다.
- **#295 병합 전에 `og:image:alt` 1줄을 반드시 먼저 고쳐야 한다**(§6). 안 고치고 이 PR 까지 병합하면 `check_build.py` 오류 1 로 CI 가 실패한다.
  → 병합 체크: `#295` 의 `site/extra/ananta/index.html` 에서 `grep -n 'og:image:alt\|og:title' site/extra/ananta/index.html` — `og:image:alt` 가 `ANANTA(무한대) 허브 | NEXA`(= `og:title`) 이거나 줄이 삭제돼 있어야 통과(`build.py` 가 `og:title` 로 자동 주입).
- **#299 → #300 → 164-A → 165-A 순서**: #300(163-A)은 신규 5파일(`account-optimizer.json`·`data/tft/meta.json` 확장 등) — #299 와는 충돌 0. 164-A 는 `scripts/build.py` 의 `copy_optional_static_data()` 가드로 #300 의 `account-optimizer.json` · 165-A 의 `matchup-counters.json` 을 존재할 때만 복사한다. #299 의 `docs/160a-release-merge-commands.md` 와 164-A 의 같은 파일은 add/add 충돌 1파일(164-A 판본 채택).
- `#293` · `#298` 은 결합 실측 리포트라 위 PR 들이 모두 들어간 뒤에 온다(충돌은 0). #301(164~165-C)도 그 뒤다.

---

## 2. 병합 전 사전 점검 (읽기 전용)

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git log -1 --format='%H %s' origin/source          # d6fb7c82... 기대

# 각 PR 의 mergeable · head SHA · Draft 여부
for n in 288 287 289 290 291 292 294 296 297 295 299 293 298; do
  gh pr view "$n" -R "$REPO" --json number,mergeable,isDraft,headRefOid,baseRefName \
    --jq '[.number, .mergeable, .isDraft, .headRefOid[0:8], .baseRefName] | @tsv'
done
```

- 기준 `source` 가 `d6fb7c82` 에서 더 전진했다면: ① 이 런북 §0 분류를 다시 조회하고 ② 병합 대상 PR 은 `origin/source` 를 rebase(또는 merge)한 뒤 해당 테스트 · `build.py --clean` · `check_build.py` 를 다시 돌린다. 특히 `data/apps.json` 이 바뀌었다면 이 PR 의 `#tab-calc` 1줄과 `tests/162a_ananta/` 를 먼저 확인한다.
- 로컬 병합 시뮬레이션(원격 무변경):

```bash
cd <repo>
git worktree add --detach /tmp/nexa-merge-sim origin/source
cd /tmp/nexa-merge-sim
git -c user.email=t@t -c user.name=t cherry-pick <PR head SHA>   # 또는 git merge --no-commit --no-ff <br>
# 충돌 없이 적용되면: git cherry-pick --abort; cd -; git worktree remove --force /tmp/nexa-merge-sim
```

---

## 3. PR #287 충돌 해소 가이드 — `site/static/css/tool-pages.css` 1파일

**실측** (`origin/source` `d6fb7c82` 위에 `#287` 커밋 `07fb5a41` cherry-pick):

- `site/extra/calendar/index.html` · `site/extra/feed/index.html` → **자동 병합 성공**
- `site/static/css/tool-pages.css` → **CONFLICT 1파일**
  - `HEAD`(최신 `source`): 파일 끝에 141-B~148-B 블록(결과 고대비 카드·복사 토스트·44px·모바일 1화면·`prefers-contrast`·`prefers-reduced-motion`)이 있다.
  - `#287`(incoming): 같은 자리에 아래 **2줄**만 추가한다.

    ```css
    /* CLS & paint optimization: reserve calculator body height before JS mount across all 15 standalone tools */
    .tc { min-height: 380px; contain: layout style; }
    ```

- **해소 원칙**: `HEAD` 블록을 그대로 두고, 파일 끝에 `#287` 의 2줄을 **덧붙인다**(양쪽 다 보존). 충돌 마커(`<<<<<<<` `=======` `>>>>>>>`)는 지운다.

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin source perf/feed-calendar-tools-cls-hardening

# 방법 A — cherry-pick 로 새 브랜치 (prefer)
git worktree add /tmp/pr287-rebase -b fix/pr287-rebase origin/source
cd /tmp/pr287-rebase
git -c user.email="$USER@local" -c user.name="$USER" cherry-pick 07fb5a41
#  → CONFLICT (content): site/static/css/tool-pages.css 1파일
#  → 편집기로 위 "해소 원칙" 대로 HEAD 블록 유지 + 끝에 .tc 두 줄 추가 (마커 제거)
git add site/static/css/tool-pages.css
git -c user.email="$USER@local" -c user.name="$USER" cherry-pick --continue

# 검증 (여기까지는 로컬)
python3 scripts/build.py --clean
python3 scripts/check_build.py        # 오류 0 · 경고 0 기대
python3 tests/run_js_tests.py

# (승인 후) PR #287 브랜치 갱신 — force-with-lease 만 사용
git push --force-with-lease origin HEAD:perf/feed-calendar-tools-cls-hardening
```

- 방법 B — 원 브랜치를 직접 rebase: `git checkout perf/feed-calendar-tools-cls-hardening && git rebase --onto origin/source 7fa6f398` 후 같은 1파일 해소 → `git push --force-with-lease origin perf/feed-calendar-tools-cls-hardening`.
- 해소 후 GitHub 에서 `#287` `mergeable` 이 `MERGEABLE` 로 바뀐 것을 확인한 다음 §1 순서 2번으로 병합한다.
- 주의: `#287` 은 `7fa6f398`(다른 이력 체인)에서 갈라져 나와 `origin/source` 와 공통 조상이 없다 — `git merge --allow-unrelated-histories` 로 합치면 전 파일 add/add 충돌이 쏟아진다. **반드시 cherry-pick 또는 `rebase --onto`** 로 1커밋만 얹는다.

---

## 4. 병합 실행 (승인 후에만 · 지금 실행 금지)

Draft PR 은 그대로 병합할 수 없으므로 `gh pr ready` 로 Draft 를 먼저 해제한다.
`source` 로의 병합은 `deploy-pages.yml` 운영 배포를 유발한다.

```bash
REPO=GoldMir-95/goldmir-95.github.io

# 승인 후, §1 순서대로 하나씩:
for n in 288 287 289 290 291 292 294 296 297 295 299 300 293 298; do
  # 294 = 160-A · 296 = 161-A · 297 = 162-A · 295 = 158~159-B · 299 = 162-A 마무리 · 300 = 163-A · 293 = 160~162-C · 298 = 162~163-C
  # ⚠ 295 는 병합 전에 og:image:alt 1줄 선행 수정(§6)을 먼저 확인한다.
  gh pr ready "$n" -R "$REPO"
  gh pr merge "$n" -R "$REPO" --merge        # --delete-branch 는 쓰지 않는다(역추적 보존)
  git fetch origin source
  git checkout -B source origin/source
  python3 scripts/build.py --clean && python3 scripts/check_build.py
  python3 tests/run_js_tests.py
done
# 그 다음 164-A(이 PR) → 165-A(PR 생성 후) → #301(164~165-C) 를 같은 방식으로 잇는다.
```

- **#294 병합 뒤 #299(162-A 마무리) 병합 시 `docs/160a-release-merge-commands.md` 1파일 add/add 충돌**이 난다. 이 문서(162-A 마무리 최신본)를 채택하면 된다:
  `git checkout --theirs docs/160a-release-merge-commands.md && git add docs/160a-release-merge-commands.md`
  (또는 GitHub 웹 충돌 해소에서 162-A 마무리 쪽 내용을 남긴다.)

- PR 번호별로 확인할 추가 게이트는 §1 표의 "병합 후 확인" 열에 있다.
- 160-A 병합 후: `pytest tests/160a tests/149a_meta -q` · `python3 scripts/compute_meta_deltas.py --check` ·
  `python3 scripts/build_overlay_bundle.py --check` · `python3 scripts/sync_tft_meta.py --check`.
- 병합 후 재생성 확인: `compute_meta_deltas.py --check` · `build_overlay_bundle.py --check` 가 FAIL 이면
  그 PR 안에서 재생성해야 한다(#291 이 이미 재생성함).
- 295(158~159-B) 병합 뒤: `pytest tests/158b tests/159b -q` · `build.py --clean` · `check_build.py`.
- **#299(162-A 마무리) 병합 뒤**: `pytest tests/162a_ananta -q` · `build.py --clean` 로그에 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` 가 찍히는지 · `check_build.py` **오류 0** · `run_js_tests.py` · dist `ananta/index.html` 이 21KB 독립 허브인지 · `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` 가 있는지 확인한다. 오류가 나면 §6 을 먼저 본다.
- 296(161-A) 병합 뒤 `pytest tests/161a/ -q` · 297(162-A) 병합 뒤 `pytest tests/162a tests/lol_solo -q` · `python3 scripts/sync_lol_duo_synergy.py --check` · 293(160~162-C) 병합 뒤 `pytest tests/160c tests/161c tests/162c -q` · 298(162~163-C) 병합 뒤 `python3 -m unittest tests/163c/test_163c_personalization_e2e.py -v`.
- `163-A` PR(#300) 이 열렸다: `gh pr ready 300` → `gh pr merge 300 --merge` → `pytest tests/163a -q` · `python3 scripts/validate_account_optimizer.py` · `python3 scripts/build_overlay_bundle.py --check` · `build.py --clean` 후 로그 `164-A 선택 데이터 복사 — 2종`(`patch-digest.json` + `account-optimizer.json`) 확인.
- **164-A 병합 뒤**: `python3 scripts/build_patch_digest.py --check` · `pytest tests/147a tests/164a -q` · `build.py --clean` → `dist/data/generated/patch-digest.json` 존재 · `check_build.py` 오류 0 · `run_js_tests.py`. 이때 `tests/147a` 는 ANANTA 편입 상태(계약 0건 → 자동 편입)에서도 0 failed 여야 한다(164-A 가 기대값 갱신).
- **165-A 병합 뒤**: `pytest tests/165a -q` · `build.py --clean` 로그 `164-A 선택 데이터 복사 — 3종`(+`data/lol/matchup-counters.json`) · `python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io`.
- `#301`(164~165-C) 병합 뒤: `pytest tests/164c tests/165c -q`.

> ⚠ 160-A 이후 할 일(병합과 별개 · 사람이 GitHub 웹에서):
> ① `.github/workflows/auto-sync-meta.yml` 설치 — `docs/159a-auto-sync-meta.workflow.yml` 내용을 GitHub 웹에서 복사·붙여넣기
>   (연결된 GitHub App 에 `workflows` 권한이 없어 커밋·push 하지 않는다).
> ② 운영 DB 적용: `nextjs-app/supabase/migrations/001_init_production.sql` → Supabase SQL Editor → 그다음 `analytics_day1.sql` 실행.

---

## 5. 구형 PR close 명령 (승인 후에만 · 지금 실행 금지)

`gh pr close` 는 코드·커밋을 지우지 않으며 브랜치 ref 도 남는다(`--delete-branch` 쓰지 않음).

```bash
REPO=GoldMir-95/goldmir-95.github.io

# A군 — source 반영 완료 (32건: #252~#281 · #284 · #286)
for n in $(seq 252 281) 284 286; do
  gh pr close "$n" -R "$REPO" \
    --comment "source(d6fb7c82)에 이미 통합·반영 완료됨(PR #282 0d3ed756 / c47f9d6c). 160-A 최종 정리 런북(docs/160a-release-merge-commands.md)에 따라 close합니다."
done

# B군 — 구 통합 사이클 stale (22건)
for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do
  gh pr close "$n" -R "$REPO" \
    --comment "구 통합 사이클(integration/026-home-tools, 12-19~22) 대상 stale Draft 입니다. 현 source(d6fb7c82) 기준으로 대체 완료되어 160-A 최종 정리 런북(docs/160a-release-merge-commands.md)에 따라 close합니다."
done

# (선택) D군 — 160-A 병합 확인 후 #283 superseded close
gh pr close 283 -R "$REPO" \
  --comment "회귀 3종 호환·150-A 런북 K1:M1 정정은 158-A(#291)·160-A 가 최신 source(d6fb7c82) 기준으로 반영했습니다. 남은 고유 문서(docs/156a-final-merge-runbook-v2.md·tests/156a)는 별도 확인 후, superseded 로 close 합니다."
```

- 권장: **A·B군 54건 먼저 close** → C군(유효 PR)과 D군(`#283`)에는 손대지 않는다.
- A·B군 close 후 남는 열린 PR = **C군 12건**(`#287`~`#298`) + **D군 1건**(`#283`) + **162-A 마무리**(#299) + **163-A**(PR 생성 후). 67 − 54 = 13 (+ 본 PR = 14) 검산 일치.
- `#127` 은 Draft 가 아닌 open PR 이라 close 시 사유 코멘트가 특히 필요하다(위 루프에 포함).
- 실행 전 미리보기(원격 무변경):

```bash
gh pr list -R "$REPO" --state open --limit 200 --json number,baseRefName,mergeable,isDraft \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .isDraft] | @tsv'
```

---

## 6. ⚠ ANANTA 자동 편입(PR #295 + 162-A 마무리) 결합 실측 — 병합 전 남은 선행 결함

**실측 환경**: detached 임시 워크트리 — `origin/source`(`d6fb7c82`) + `#295`(`bc3350a1`, `feat/158-159b`) 병합 + 이 PR 의 `data/apps.json` 1줄(`/ko/ananta/tools/calculator/` → `#tab-calc`).
원격·본 PR 브랜치의 `site/**` 는 건드리지 않았고, 결합은 임시 워크트리에서만 만들었다.

| 확인 항목 | 결과 |
|---|---|
| `build.extra_app_contract_missing("ananta")` | **`[]` (0건)** — 편입 조건 충족 |
| `python3 scripts/build.py --clean` | exit 0 · 로그 `예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` |
| `/ananta/` 산출물 | 3.2KB noindex 레지스트리 바로가기 → **21KB ANANTA 독립 허브**(`site/extra/ananta/index.html`)로 교체. `dist/sitemap.xml` 에 `https://goldmir-95.github.io/ananta/` **신규 등재** |
| `dist` HTML 수 | **162 (변동 없음)** — 기존 `/ananta/index.html` 바로가기 페이지를 독립 허브가 대체하므로 163+ 로 늘지 않는다 |
| 검색 색인 | 계산기 도구 3언어 항목이 `url: /ananta/#tab-calc` 로 실림(ko/en/zh-Hant). 지도·캐릭터는 기존 `/ko/ananta/map/`·`/ko/ananta/characters/` 그대로 |
| `python3 tests/run_js_tests.py` | exit 0 (통과) |
| `python3 scripts/check_build.py` | ❌ **오류 1** — `ananta/index.html: og:image:alt가 페이지 제목과 다름 → 'NEXA ANANTA 허브' (071-F)` |

### 남은 선행 결함 1 — PR #295 `site/extra/ananta/index.html` `og:image:alt` 1줄 (필수 · #295 에서 선수정)

- 원인: #295 의 HTML 은 `og:title` = `ANANTA(무한대) 허브 | NEXA` 인데 `og:image:alt` = `NEXA ANANTA 허브` 로 다르다. `build.py` 는 `og:image:alt` 가 `NEXA` 또는 사이트명일 때만 제목으로 바꿔 주므로 그대로 남는다. `check_build.py::check_seo_071f` 는 모든 HTML 에 `og:image:alt == og:title` 을 요구한다.
- #295 단독으로는 ANANTA 가 아직 EXTRA_APPS 에 편입되지 않아 이 HTML 이 dist 로 복사되지 않으므로 CI 가 통과한다. **이 PR(162-A 마무리)이 병합되는 순간 ANANTA 가 편입돼 `check_build.py` 오류 1 → CI 실패.**
- 수정안(둘 중 하나 · `site/**` 는 이 PR 권한 밖이라 **PR #295 브랜치에서 1줄 수정 필요**):
  - `og:image:alt` 의 content 를 `ANANTA(무한대) 허브 | NEXA` 로 맞춘다. 또는
  - `<meta property="og:image:alt" content="NEXA ANANTA 허브">` 줄을 지운다 → `build.py` 가 `og:title` 로 자동 주입한다.
- 임시 워크트리에서 이 1줄만 고쳐 재빌드 → `check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) 확인.

### 남은 선행 결함 2 — `tests/147a` 기대값 갱신 (권장 · pytest 비대상이라 CI 는 통과) — ✅ 164-A 해소

> **164-A(PR `feat/164a-patch-digest-and-ananta-tests`)에서 해소됨**: ANANTA 기대값을 "계약 미충족 시 보류 · 계약 0건 충족 시 자동 편입" 환경 호환 단언으로 갱신해 **source 단독 · #295 단독 · #299 단독 · #295+#299 결합 4상태 모두 `pytest tests/147a` 26 passed · 0 failed** 를 실측했다(`docs/164a-patch-digest-and-147a.md` §3).

- `tests/147a/test_147a_ananta_and_api6.py` 는 ANANTA 가 아직 예약 상태(비활성 · `tools` href 3개 경로)라는 전제를 고정한 회귀 테스트다.
- 이 PR 단독: **2 failed**
  - `test_apps_json_pending_apps_upcoming_metadata` — hrefs 기대 목록이 옛 3경로(`/ko/ananta/tools/calculator/` …)
  - `test_guard_blocks_pr266_minimal_page_chrome_contract` — 실제 `apps.json` 이 `#tab-` 앵커 도구를 갖게 돼 missing 목록에서 빠짐
- #295 + 이 PR 결합: **5 failed** — 위 2건 + `test_guard_activates_complete_contract_page` · `test_guard_does_not_activate_when_page_present_but_contract_incomplete` · `test_registry_game_meta_states_are_not_live` (ANANTA 활성 상태를 전제하지 않은 단언들)
- `deploy-pages.yml` CI 는 pytest 를 돌리지 않는다(`build.py --clean` · `check_build.py` · `run_js_tests.py` 만) — 그래서 CI 는 차단되지 않지만, 통합 검증(pytest 전체)에서는 실패로 드러나므로 ANANTA 편입 후 기대값을 갱신할 것.

---

## 7. 이 PR(162-A 마무리 · #299) 변경 요약

| 파일 | 내용 |
|---|---|
| `data/apps.json` | `pending_apps.ananta.tools[0].href` **1줄**: `/ko/ananta/tools/calculator/` → `#tab-calc`. 다른 필드는 무수정 — `updated`/`updated_at` 은 2026-12-26 유지(`updated` 를 바꾸면 `site/extra/ananta/index.html` 의 JSON-LD `dateModified` 와 어긋난다) |
| `docs/160a-release-merge-commands.md` | 이 문서 — PR #294 원본을 위 최신 목록(#293~#298 · 본 PR · 163-A)에 맞춰 최신화 |
| `docs/162a-ananta-finish.md` | 1줄 마감 근거 · 결합 실측 기록 |
| `tests/162a_ananta/test_162a_ananta_finish.py` | 최소 회귀 테스트 — `#tab-` 앵커 도구 1건 이상 · `extra_app_contract_missing("ananta")` 도구 조건 해소 · 앵커 대상(`id="tab-calc"`) 정합 |

- `#tab-calc` 의 효과: 검색 색인이 `#` 앵커 도구만 도구 항목으로 싣기 때문에 계산기 도구 항목이 처음으로 색인된다(`/ananta/#tab-calc`). 지도·캐릭터는 기존 registry 모듈 페이지로 직행 그대로(`hub_tool_href` 이중 허브 규칙).
- 부작용(확인됨 · PR #295 문서의 주의사항): 계산기 **검색** 진입이 `/ko/ananta/tools/calculator/` 직행에서 `/ananta/#tab-calc` 카드 경유로 바뀐다(카드의 `href` 는 계산기 페이지 그대로 — 한 번 더 누르면 도착).
- 무수정: `site/**` · `dist/**` · `scripts/**` · `data/lol/**` · `data/tft/**` · `data/game-data/**` · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md`.

---

## 8. 이 PR(164-A · #302) 변경 요약 — 패치 요약 SSOT · tests/147a · 선택 데이터 복사 가드

| 파일 | 내용 |
|---|---|
| `scripts/build_patch_digest.py` + `data/generated/patch-digest.json` | **패치 요약 SSOT** — LoL `16.24`(Riot 26.24 · DDragon 16.24.1) · TFT `19.2`(19.2b 포함) · 실버 팰리스 `1.0` 의 **3줄 요약(`summary_lines`) + ▲/▼/◆ `changes[]` 82건**. 공식 패치 노트(URL 은 저장소 sources 와 동일) 2026-12-27 KST 대조분만 · `status: "verified"` · 미확인은 `unverified[]` |
| `scripts/build.py` | `OPTIONAL_STATIC_DATA_FILES` · `copy_optional_static_data()` — **`if path.exists():` 가드**로 `data/generated/patch-digest.json` · `data/game-data/silver-palace/account-optimizer.json`(PR #300 존재 시) · `data/lol/matchup-counters.json`(165-A 존재 시) 을 `dist/data/` 로 안전 복사. `copy_pr274_meta_data()`(6종) 는 무수정 · `main()` 배선 1줄 |
| `tests/147a/test_147a_ananta_and_api6.py` | ANANTA 기대값 6건 → 환경 호환 단언(계약 미충족 보류 · 계약 0건 자동 편입) · **4상태(단독·#295·#299·#295+#299) 26 passed** |
| `tests/164a/test_164a_patch_digest.py` | SSOT 스키마 · `--check` 결정성 · 실데이터 대조 · 하이라이트 · 날조 가드 · build 복사 가드 · 147a 호환 · 이 런북 회귀 테스트 |
| `docs/164a-patch-digest-and-147a.md` | 164-A 상세 기록(SSOT 구조 · 하이라이트 표 · 147a 4상태 실측 · 검증) |
| `docs/160a-release-merge-commands.md` | 이 문서 — PR #299 판본 기반으로 `#299 → #300 → 164-A → 165-A → #301` 순서 · `og:image:alt` 1줄 선행 체크 반영 |

- 무수정: `site/**` · `data/apps.json`(PR #299 충돌 방지) · `nextjs-app/src/**` · `overlay-app/ui/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` · `data/lol/**` · `data/tft/**` · `data/game-data/**`.
- 이 PR 은 **#302** 로 생성됐다(2026-12-27 KST · Draft · MERGEABLE · base `source`, PR 본문 참조).

---

## 부록 A — 열린 PR 67건 실측 표 (2026-12-27 17:11 KST, `gh pr list --state open --limit 200`)

> **164-A 갱신 시점 추가분(2026-12-27 KST · 총 70건)**: `#299`(162-A 마무리 · `feat/162a-ananta-href-and-merge-runbook` · MERGEABLE · Draft) · `#300`(163-A · `feat/163a-account-optimizer-and-tft-pivot` · MERGEABLE · Draft) · `#301`(164~165-C · `feat/164c-165c-zero-defect-go-and-live-rehearsal` · MERGEABLE · Draft). 이 PR(164-A) Draft 생성 후 71건 · 165-A 는 PR 생성 후 합산.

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

- 이 표는 이 PR(162-A 마무리) 생성 **직전** 실측 67건이다. 이 PR(생성 후 #299, 분류 C)과 `163-A`(PR 생성 후)까지 더하면 최대 69건이 된다.
- 분류 근거: A·B·D 는 PR #294 런북(16:22 KST 실측)과 동일 번호 · C 의 `#293`~`#298` 은 #294 이후 새로 열린 유효 PR 이다.
- `#287` 만 `CONFLICTING`(base 와 다른 이력 체인 — §3), 나머지 C군 11건은 `MERGEABLE`.
