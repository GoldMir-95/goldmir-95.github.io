# 160-A — 최종 릴리스 병합 순서 · 구형 PR 정리 원샷 런북

> 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`)
> PR 목록 조회: **2026-12-27 16:22 KST** (`gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 200`) → **열린 PR 61건**
> 이 PR(160-A = **PR #294**) Draft PR 생성 후에는 **62건**이 된다. 160-B · 160-C 는 아직 PR 이 없다(이 런북의 병합 순서에 자리만 잡아 둠).
>
> **이 문서는 명령·순서만 확정한다 — 실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다.**
> 모든 병합·close 는 **사용자 명시 승인 후**에만 실행한다. `source` 로의 push(병합)는 곧 `deploy-pages.yml` 운영 배포다.

---

## 0. 분류 요약 (열린 PR 61건 전부)

| 분류 | 건수 | PR 번호 | 근거 |
|---|---|---|---|
| **A. `source` 반영 완료 — close 후보** | 32 | `#252`~`#281`(30) · `#284` · `#286` | #282(`0d3ed756`)·`c47f9d6c` 통합 배포본에 반영. 158-A(PR #291)가 `d6fb7c82` 트리에서 추가 라인 실측 **95.7~100%** 반영 확인 — `source` 가 그 뒤 바뀌지 않아(기준 `d6fb7c82` 동일) 판정 유효 |
| **B. 구 통합 사이클 stale — close 후보** | 22 | `integration/026-home-tools` base 21건(`#69` `#76` `#77` `#79` `#85` `#87` `#89` `#90` `#99` `#101` `#103` `#104` `#106` `#109` `#111` `#115` `#117` `#118` `#121` `#122` `#127`) + `#129` | 12-19~22 구 사이클 Draft. 현 `source` 와 공통 조상이 아니어서 적용 불가·대체 완료. `#129`(Gemini Sprint 1, base source)는 이력 분리 + 대상 파일(`data/ssot/redeem_codes.json`·`scripts/validate_ssot.py`·`site/static/js/nexa-metrics.js`) 부재 |
| **C. 유효 최신 PR — 검토 후 병합** | 6 | `#288` `#287` `#289` `#290` `#291` `#292` | 아직 `source` 미반영. `#288`·`#289`·`#290`·`#291`·`#292` `mergeable=MERGEABLE`, `#287` 은 `CONFLICTING` — **충돌 1파일 `site/static/css/tool-pages.css`** (§3 해소 가이드) |
| **D. 158-A 가 대체 — 병합 후 superseded close 후보** | 1 | `#283` (156-A) | 회귀 3종 호환·150-A 런북 `K1:M1` 정정은 158-A(#291)가 최신 `d6fb7c82` 기준으로 반영. 남는 고유 자산 `docs/156a-final-merge-runbook-v2.md`·`tests/156a/*` 만 별도 판단해 close |
| **E. 이번 작업(160-A)** | — | 이 PR = **PR #294** (`feat/160a-tft-sync-094b-day1-ops-kit`) | Draft · base `source`. PR 생성 후 C 로 합산(61 → 62건) |
| **F. 진행 중(PR 미생성)** | — | 160-B · 160-C | 이 런북의 병합 순서 끝자리 — PR 이 열리면 C 로 합산 |

합계 검산: 32 + 22 + 6 + 1 = **61** (조회된 열린 PR 전부 — 부록 A 표).
A·B 분류는 158-A 의 추가 라인 실측(`docs/158a-pr-cleanup-and-merge-plan.md`, 같은 기준 `d6fb7c82`)을 근거로 하며,
이 런북 작성 시점의 `gh pr list` 61건과 번호가 일치한다.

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
| 7 | **160-A** (이 PR · **#294**) | `feat/160a-tft-sync-094b-day1-ops-kit` | `scripts/sync_tft_meta.py` 094-B 수리 · `docs/159a-auto-sync-meta.workflow.yml` 게이트 보강 · `tests/149a_meta` 동기화 호환 · `docs/160a-day1-ops-kit/` · `docs/160a-release-merge-commands.md` · `tests/160a/` | **#291 · #292 병합 후** (같은 파일 `tests/149a_meta/test_149a_meta_deltas.py` · `docs/159a-auto-sync-meta.workflow.yml` 을 #291·#292 의 최신본 위에서 수정) | `pytest tests/160a tests/149a_meta -q` · `build.py --clean` · `check_build.py` · `tests/run_js_tests.py` |
| 8 | 160-B | (PR 생성 후) | — | 160-A 병합 후 | 해당 PR 테스트 |
| 9 | 160-C | (PR 생성 후) | — | 160-B 병합 후 | 해당 PR 테스트 |

- `#288`~`#292` 와 160-A 의 파일 교집합은 0에 가깝지만, **160-A 는 #291 · #292 와 두 파일이 겹친다**:
  - `tests/149a_meta/test_149a_meta_deltas.py` — 160-A 는 **#291 의 버전을 base 로** 그 위에 160-A 호환(스키마·불변식 / 고정 날짜 스냅샷 분리)을 얹었다.
  - `docs/159a-auto-sync-meta.workflow.yml` — 160-A 는 **#292 의 파일을 그대로 가져와** `build.py --clean` + `check_build.py` 게이트 · `data/tool-pages.json` add-paths · no-op `updated` 키를 보강했다.
  → 두 PR 이 먼저 병합되면 160-A 는 그 위에서 깨끗하게 병합된다. 순서를 바꾸면 충돌·누락이 생긴다.
- `#287` 만 rebase 가 선행돼야 한다(§3). 나머지는 현재 `mergeable=MERGEABLE`.

---

## 2. 병합 전 사전 점검 (읽기 전용)

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git log -1 --format='%H %s' origin/source          # d6fb7c82... 기대

# 각 PR 의 mergeable · head SHA · Draft 여부
for n in 288 287 289 290 291 292; do
  gh pr view "$n" -R "$REPO" --json number,mergeable,isDraft,headRefOid,baseRefName \
    --jq '[.number, .mergeable, .isDraft, .headRefOid[0:8], .baseRefName] | @tsv'
done
```

- 기준 `source` 가 `d6fb7c82` 에서 더 전진했다면: ① 이 런북 §0 분류를 다시 조회하고 ② 160-A PR 은 `origin/source` 를 rebase(또는 merge)한 뒤 `pytest tests/160a tests/149a_meta` · `build.py --clean` · `check_build.py` 를 다시 돌린다.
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
for n in 288 287 289 290 291 292 294; do   # 294 = 160-A
  gh pr ready "$n" -R "$REPO"
  gh pr merge "$n" -R "$REPO" --merge        # --delete-branch 는 쓰지 않는다(역추적 보존)
  git fetch origin source
  git checkout -B source origin/source
  python3 scripts/build.py --clean && python3 scripts/check_build.py
  python3 tests/run_js_tests.py
done
```

- PR 번호별로 확인할 추가 게이트는 §1 표의 "병합 후 확인" 열에 있다.
- 160-A 병합 후: `pytest tests/160a tests/149a_meta -q` · `python3 scripts/compute_meta_deltas.py --check` ·
  `python3 scripts/build_overlay_bundle.py --check` · `python3 scripts/sync_tft_meta.py --check`.
- 병합 후 재생성 확인: `compute_meta_deltas.py --check` · `build_overlay_bundle.py --check` 가 FAIL 이면
  그 PR 안에서 재생성해야 한다(#291 이 이미 재생성함).
- 160-B · 160-C PR 이 열리면 같은 방식(ready → merge → 게이트)으로 §1 순서 8·9번에 잇는다.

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
- `#127` 은 Draft 가 아닌 open PR 이라 close 시 사유 코멘트가 특히 필요하다(위 루프에 포함).
- 실행 전 미리보기(원격 무변경):

```bash
gh pr list -R "$REPO" --state open --limit 200 --json number,baseRefName,mergeable,isDraft \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .isDraft] | @tsv'
```

---

## 부록 A — 열린 PR 61건 실측 표 (2026-12-27 16:22 KST, `gh pr list --state open --limit 200`)

| # | base | mergeable | 상태 | 분류 | 제목 |
|---|---|---|---|---|---|
| #69 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][039-E] 최근 도구 이어하기 · 가이드 정정 접수 · 정보에서 커뮤니티로 (#22) |
| #76 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][040-E] 캘린더·피드·MY 가독성·동선 개선 — 고정 날짜 헤더·임박/읽음 구분·이어보기 |
| #77 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][041-E] MY '오늘 할 것' 요약 · 캘린더 24시간 임박 배지 통일 · 피드 읽음 즉 |
| #79 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][042-E] 후속 — 쿠폰 대조(NS4DU8AAGXBP 만료·원신 허브 동기화) + 캘린더/ |
| #85 | `integration/026-home-tools` | CONFLICTING | Draft | B | [Pickle][043-E] 후속 — 원신 i18n/허브 7.3 버전 일치·전 게임 메타 대조·/my/#ta |
| #87 | `integration/026-home-tools` | CONFLICTING | Draft | B | [048-E] 허브 쿠폰 SSOT 단일화 · calendar/MY 일정 단일화(코드 만료일 파생) |
| #89 | `integration/026-home-tools` | CONFLICTING | Draft | B | [053-E] calendar·feed·MY 화면 UI 대폭 개선 — 오늘 할 것 히어로·이어보기·stick |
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
| #118 | `integration/026-home-tools` | CONFLICTING | Draft | B | [071-E] 홈·calendar·feed·MY 모바일 한 손 조작 대개선 — 첫 화면 핵심·하단 바 통일  |
| #121 | `integration/026-home-tools` | CONFLICTING | Draft | B | [072-E] 홈·calendar·feed·MY 첫 화면 4요소 스크롤 0 대개선 — 도구 화면 압축·첫 카 |
| #122 | `integration/026-home-tools` | CONFLICTING | Draft | B | [073-E] 전 화면 하단 이동 바·오늘 핵심 순서 통일 — codes·게임 허브 첫 화면 압축·하단 바  |
| #127 | `integration/026-home-tools` | CONFLICTING | Open | B | 075 경쟁 브랜드 전면 표기 정리 — 종합 점수·추천순·메타 집계 |
| #129 | `source` | MERGEABLE | Open | B | [Gemini][Sprint 1 PR 1] SSOT 스키마·데이터 6종·공용 집계기(nexa-metrics) |
| #252 | `source` | CONFLICTING | Draft | A | feat(automation): [135-A] 0건 검색어 큐레이션 정교화 및 쿠폰·패치 배너 자동화 |
| #253 | `source` | CONFLICTING | Draft | A | feat(audit): [134-A] 3대 주력 허브 스키마·출처 표준화 및 외부 링크 전수 감사 |
| #254 | `source` | CONFLICTING | Draft | A | fix(ux): [140-B] 실측 결함 소탕 — CLS 예약·AA 토큰·첫 화면 3초·홈 배너 배선 |
| #255 | `source` | MERGEABLE | Draft | A | feat(proto): [141~144-B] 게이트 뒤 Next 껍데기·og/제보 draft·한줄팁·LFG/ |
| #256 | `source` | CONFLICTING | Draft | A | feat(v1-freeze): [140-A] 3대 허브 스키마 통일·LoL 최신화·배너 빌드 연동·Next. |
| #257 | `source` | MERGEABLE | Draft | A | [141-C] 정적 v1 Freeze 5대 패키지 — 8매트릭스 게이트·162페이지 크롤링·6대 여정·보안/ |
| #258 | `source` | MERGEABLE | Draft | A | [142~146-C] 플랫폼 v2 · UGC · LFG · 인게임 오버레이 풀 검증 스위트 및 기준선 보고서 |
| #259 | `source` | CONFLICTING | Draft | A | feat(proto): [145-B·146-B] 파티/프로필·오버레이 게이트 프로토타입 |
| #260 | `source` | MERGEABLE | Draft | A | feat(seo): [142-A] 색인 누락 점검 자동화·0건 큐레이션 런북·에버그린 FAQ 초안 5편 |
| #261 | `source` | CONFLICTING | Draft | A | feat(migration): [141-A] Next.js·Supabase·Google Sheets 실서비스 |
| #262 | `source` | MERGEABLE | Draft | A | feat(ugc): [143-A] 14일 KPI 게이트 판정기·한줄 팁/추천 스키마·방어 모듈 |
| #263 | `source` | MERGEABLE | Draft | A | test(freeze): [140-C] 정적 v1 최종 Freeze CLS·AA·3초 컷·홈 배너 E2E |
| #264 | `source` | CONFLICTING | Draft | A | feat(overlay): [146-A] 경량 오버레이 API(<50KB·ETag 304) 및 패치 델타 피 |
| #265 | `source` | MERGEABLE | Draft | A | feat(lfg): [144-A] 목적 기반 파티(Duo/LFG)·프로필 스키마·API 및 안전장치 |
| #266 | `source` | CONFLICTING | Draft | A | feat: [141~146-B] 세부계획 명세 경로 최적화 통합 (PR #255·#259 대체) |
| #267 | `source` | MERGEABLE | Draft | A | [147~150-C] Freeze 재검증 · 도구 15종/서브허브 E2E · Next.js 프로덕션 E2E  |
| #268 | `source` | CONFLICTING | Draft | A | fix(freeze): [140-D] 140-C 차단 3건(B-1·B-2·B-3) 수리 — 정적 v1 최종  |
| #269 | `source` | MERGEABLE | Draft | A | feat(launch): [150-A] 실서비스 런칭 최종 런북·시트 템플릿·Feature Flag 격리 |
| #270 | `source` | CONFLICTING | Draft | A | feat(data): [148-A] 멀티게임 계산기·포켓몬·아크 무결성 검증 및 dist 전환/병합 계획 |
| #271 | `source` | CONFLICTING | Draft | A | feat(nextjs): [149-A] 단일 nextjs-app 백엔드 코어·API·SEO 라우트·001 S |
| #272 | `source` | MERGEABLE | Draft | A | [151~152-C] Auth·프로필·UGC 보안 E2E 및 실시간 LFG 동시성·인게임 오버레이 v1 최종 |
| #273 | `source` | CONFLICTING | Draft | A | feat(v3): [152-A] LFG Realtime·매너 점수·pg_cron·Tauri v2 오버레이 패 |
| #274 | `source` | MERGEABLE | Draft | A | feat(meta): [149-A] 패치 변동 델타 엔진·LoL 빌드·실버 로드맵·아크 비교 v2 |
| #275 | `source` | CONFLICTING | Draft | A | feat(auth): [150-A/151-A] 운영 분석 SQL·SEO 점검기·Auth JWT·크로스 프로필 |
| #276 | `source` | CONFLICTING | Draft | A | feat(core): [147-A/148-A] ANANTA EXTRA_APPS 편입·PR 통합 계획·API  |
| #277 | `source` | CONFLICTING | Draft | A | [154-A] PR #274 빌드 복사 파이프라인 · LoL 기준선 스냅샷 · 오버레이 50KB 유지 |
| #278 | `source` | MERGEABLE | Draft | A | [153~155-C] 풀스택 Next E2E · 4대 허브 8매트릭스 · 최종 릴리스 벤치마크 및 GO/HO |
| #279 | `source` | MERGEABLE | Draft | A | feat(release): [155-A] 최종 통합 릴리스 원클릭 게이트·10분 런칭 체크리스트 |
| #280 | `source` | CONFLICTING | Draft | A | feat(153a): [153-A] 통합 회귀 3종 수리 · ANANTA i18n · Auth/매너/웹훅 A |
| #281 | `source` | MERGEABLE | Draft | A | [156-C] 최종 UNCONDITIONAL GO 판정 게이트 (피클 #277·#279·#280 반영 7게이 |
| #283 | `source` | MERGEABLE | Draft | D | feat(156a): [156-A] 통합 회귀 3건 환경 호환 · 150-A 런북 K1:M1 정정 · 최종  |
| #284 | `source` | CONFLICTING | Draft | A | fix(site): 사이트 전수 감사 결함 수리 — onerror 크래시 가드 3건 · /tft/ & /my |
| #286 | `source` | CONFLICTING | Draft | A | perf(site): 8개 허브 그리드 minmax(0,1fr) 38건 · PatchBanner CLS 제거 |
| #287 | `source` | CONFLICTING | Draft | C(충돌1) | perf(tools,cal,feed): 독립 도구 15종 CLS 해소(0.13→0.02) · /calenda |
| #288 | `source` | MERGEABLE | Draft | C | feat(dx): 다음 작업자용 원클릭 검증기(preflight.py) · 정적 품질 가드 · 실수 방지 가 |
| #289 | `source` | MERGEABLE | Draft | C | [157-C] PR #282 반영 최신 source(9566438) 54회 실측 · 7게이트 감사 · 구형  |
| #290 | `source` | MERGEABLE | Draft | C | [158~159-C] 최종 UNCONDITIONAL GO 풀 스위트 게이트 & 실서비스 런칭 직전 벤치마크 |
| #291 | `source` | MERGEABLE | Draft | C | [158-A] 번들·델타 재생성 · 최신 source 7게이트 7/7 PASS · LoL 솔로 무결성 테스트 |
| #292 | `source` | MERGEABLE | Draft | C | [159-A] 런칭 10분 시드·검증기 및 LoL·TFT 자동 메타 워크플로 초안 |
