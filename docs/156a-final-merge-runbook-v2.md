# 156-A — PR #252~#280 (29건) 최종 통합 병합 런북 v2

> 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 20:39 KST)
> 작업 브랜치: `feat/156a-final-regressions-and-runbook-v2` · **Draft PR** (156-A · 156-A 는 항상 마지막에 병합)
> 작성: 2026-12-26 · **이 문서는 계획과 검증 명령만 확정한다 — `source` 병합·`gh pr close`·운영 배포는 하지 않았다(사용자 명시 승인 대기).**
> 실행 원칙: `--no-ff` 병합 커밋만 · squash/rebase 금지 · **`source` push 는 곧 운영 배포(`deploy-pages.yml`)** 이므로 통합 브랜치(`integ/final-156a`)에서 검증을 끝낸 뒤 **사용자 승인**이 있을 때만 `source` 로 간다.
> 이전 런북: `docs/153a-final-merge-runbook.md` (PR #252~#276 · 153-A) · `docs/147a-pr252-266-merge-plan.md` · `docs/148a-dist-gitignore-and-pr-merge-plan.md`
> 이 문서는 153-A 런북을 **PR #277(154-A) · #278(153~155-C) · #279(155-A) · #280(153-A) · 156-A 까지 포함한 최종판**으로 대체한다.

---

## 0. 요약

> **현황 갱신 (2026-12-26 20:58 KST)** — PR #282(`integ: PR #257~#281(23개) + 147~152-B 최신 통합`)가 `source` 에 병합·배포됨(`0d3ed756 release: [all-20261226c] PR #282 통합 배포`). 그래서 §3.2 의 22건 병합은 **#282 통합으로 이미 `source` 에 반영됐고**, 이 156-A 브랜치는 `origin/source`(`0d3ed756`)를 병합해(`d066f1b7`, 6파일 156-A 최종본 채택) 그 위에 올라간다. **남은 작업 = 이 156-A 병합 + §3.3 재생성**(#282 시점에도 `meta-deltas.json`·오버레이 번들이 갱신되지 않아 게이트 5·6 FAIL 상태 — 156-A 가 재생성 산출물을 함께 커밋함). #281·#282 원래 메모는 §9.

- 열린 Draft PR **#252~#280 = 29건**(#282 병합 전 기준 분류). 이 중 **7건은 중복 정리로 close**, **22건은 `--no-ff` 병합**, 그리고 **156-A(이 PR)를 마지막에 병합**한다.
- 최종 순서는 `#268 → #266 → #271 → #269 → #262 → #265 → #264 → #275 → #273 → #274 → #270 → #276 → #257 → #258 → #260 → #261 → #267 → #272 → #277 → #278 → #279 → #280 → 156-A` — **156-A 는 항상 마지막**이다.
- 156-A 는 ① 통합 스택 잔여 회귀 3건(147a·149a_meta·113a)의 **환경 호환 정합화**, ② 150-A 런북 확장 열 **`K1:M1` 정정**, ③ 이 최종 병합 런북 v2, ④ `tests/156a/` 검증을 담는다.
- **병합 후 재생성 절차가 필수다**: `python3 scripts/compute_meta_deltas.py --write` · `python3 scripts/build_overlay_bundle.py` → 두 산출물 커밋 → `python3 scripts/verify_full_release_gate.py --require-all` (미실행 시 게이트 5·6 FAIL — §3.4·§5).
- 156-A 와 선행 PR 이 겹치는 파일(6개)은 **156-A 최종본을 채택**한다(§2.3). 156-A 는 그 외 어떤 뮤즈 독점 파일(`nextjs-app/src/components/**`·`**/page.tsx`·`layout.tsx`·`globals.css`·`overlay-app/ui/**`)·`site/**`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**` 도 수정하지 않았다.
- **후속 확인 PR(이 29건 집계 밖 · 2026-12-26 20:45~20:51 KST 신규)**: PR #281 `[156-C] 최종 UNCONDITIONAL GO 판정 게이트` (`feat/156c-unconditional-go-gate`) · PR #282 `integ: PR #257~#281(23개) + 147~152-B 최신 통합 (Draft)` (`integ/latest-257-276-147-152b`). 아래 병합 순서·게이트는 이 29건 + 156-A 기준이며, #281·#282 는 **병합 전에 상태를 다시 확인**하고 별도 판단한다(§9).

---

## 1. 열린 Draft PR 현황 (#252~#280 = 29건)

### 1.1 close 대상 7건 (중복 정리 — 병합하지 않는다)

| PR | 내용 | 최종본(포함처) | 근거 |
|---:|---|---|---|
| #252 | 135-A 0건 검색어 큐레이션·배너 자동화 | #256 → #268 | 자체 변경 9/9 가 #256 에 포함 |
| #253 | 134-A 3대 허브 스키마·외부 링크 감사 | #256 → #268 | 자체 변경 5/5 가 #256 에 포함 |
| #254 | 140-B 실측 결함 소탕 | #268 | 9/9 포함 |
| #255 | 141~144-B 게이트 뒤 프로토타입 | #266 | 14/14 바이트 동일 대체 |
| #256 | 140-A 3대 허브 스키마 통일·배너 빌드 | #268 | 41/41 포함(#252·#253 포함) |
| #259 | 145-B·146-B 파티/프로필·오버레이 프로토타입 | #266 | 11/11 포함 · **#266 과 add/add 충돌하므로 close** |
| #263 | 140-C 정적 v1 Freeze E2E (NO-GO) | #268 | 2/2 바이트 동일 포함(GO 보고서는 #268 갱신본) |

```bash
REPO=GoldMir-95/goldmir-95.github.io
# close 대상 7건 — 병합 전에 먼저 닫는다(#259×#266 충돌 방지). 내용은 최종본에 모두 있다.
gh pr close 252 -R "$REPO" --comment "PR #256(140-A) → PR #268(140-D)에 포함됨(9/9). 중복 정리로 종료."
gh pr close 253 -R "$REPO" --comment "PR #256(140-A) → PR #268(140-D)에 포함됨(5/5). 중복 정리로 종료."
gh pr close 254 -R "$REPO" --comment "PR #268(140-D)에 포함됨(9/9). 중복 정리로 종료."
gh pr close 255 -R "$REPO" --comment "PR #266(141~146-B 통합)에 14/14 동일 포함. 중복 정리로 종료."
gh pr close 256 -R "$REPO" --comment "PR #268(140-D)에 포함됨(41/41 · #252·#253 포함). 중복 정리로 종료."
gh pr close 259 -R "$REPO" --comment "PR #266 에 11/11 포함(테스트 최신본 포함). #266 과 충돌하므로 병합하지 않고 종료."
gh pr close 263 -R "$REPO" --comment "PR #268(140-D)에 포함됨(2/2). 중복 정리로 종료."
```

### 1.2 병합 대상 22건 + 156-A (순서는 §3)

| 단계 | PR | 브랜치 | 내용 / 역할 |
|---:|---:|---|---|
| 1 | #268 | `fix/140d-freeze-blockers-go` | 140-D 정적 v1 최종 GO(#252~#256·#263 포함 · LoL `dataChecked.date` 2026-12-26) |
| 2 | #266 | `feat/141-146b-detailed-plan` | 141~146-B 뮤즈 UI 통합(#255·#259 대체 · `site/extra/ananta/` 추가) |
| 3 | #271 | `feat/149a-nextjs-app-backend-core` | 149-A `nextjs-app/` 백엔드 코어 · `/api/events/search`·`/api/health` · 001 SQL |
| 4 | #269 | `feat/150a-launch-runbook-and-flags` | 150-A 런칭 런북 · Feature Flag(`feature-flags.ts`) · 10열 TSV 템플릿 |
| 5 | #262 | `feat/143a-kpi-evaluator-and-ugc-schema` | 143-A KPI 판정기 · `supabase/migrations/143a_ugc_tips.sql` |
| 6 | #265 | `feat/144a-lfg-and-profile-schema` | 144-A LFG·프로필 스키마 · `/api/lfg`·`/api/lfg/[id]/report` · `lib/supabase/service.ts` · 003 SQL |
| 7 | #264 | `feat/146a-overlay-light-api` | 146-A `/api/overlay/v1/[game]`(<50KB·ETag 304) · `patch-feed-spec.json` |
| 8 | #275 | `feat/150a-151a-ops-sql-auth-profile` | 151-A Auth JWT(`supabase-auth.ts`) · 005 SQL · `analytics_daily_ops.sql` · **tests/113a 충돌 → #275 규칙 채택** |
| 9 | #273 | `feat/152a-lfg-realtime-and-tauri-overlay` | 152-A 004 SQL · `webhook-delta-spec.json` · Tauri v2 오버레이 |
| 10 | #274 | `feat/149a-meta-deltas-and-reference-data` | 149-A 메타 변동 델타 엔진 · LoL 빌드 · 실버 로드맵 · 아크 비교 v2 |
| 11 | #270 | `feat/148a-multigame-data-and-dist-prep` | 148-A 멀티게임 데이터 검증 · `tests/dist_guard.py` · tests/113a localStorage 85 |
| 12 | #276 | `feat/147a-148a-ananta-and-api6` | 147-A/148-A ANANTA `PENDING_EXTRA_APPS` 가드 · UGC API 3종 · `auth-adapter.ts` |
| 13 | #257 | `feat/141c-static-v1-freeze-gate` | 141-C 정적 v1 Freeze E2E (QA·문서) |
| 13 | #258 | `feat/142-146c-v2-e2e-security-overlay-suite` | 142~146-C v2·UGC·LFG·오버레이 검증 스위트 |
| 13 | #260 | `feat/142a-seo-indexing-and-curation-ops` | 142-A SEO 색인 점검 자동화·FAQ 초안 |
| 13 | #261 | `feat/141a-nextjs-migration-pack` | 141-A Next.js·Supabase 이관 1단계 팩 |
| 13 | #267 | `feat/147-150c-freeze-tools-nextjs-launch` | 147~150-C Freeze 재검증·도구 E2E |
| 13 | #272 | `feat/151-152c-auth-lfg-overlay-benchmark` | 151~152-C Auth·LFG·오버레이 벤치마크 |
| **14** | **#277** | `feat/154a-meta-data-build-copy-and-overlay-cap` | **154-A** PR #274 빌드 복사 파이프라인 · LoL 기준선 스냅샷(`lol-2026-12-26.json`) · 오버레이 50KB 유지 |
| **15** | **#278** | `feat/153-155c-fullstack-killer-ux-final-gate` | **153~155-C** 풀스택 Next E2E · 4대 허브 8매트릭스 · 최종 릴리스 벤치마크 GO/HOLD 판정 |
| **16** | **#279** | `feat/155a-full-release-gate-and-launch-checklist` | **155-A** `scripts/verify_full_release_gate.py` · 10분 런칭 체크리스트 |
| **17** | **#280** | `feat/153a-regressions-ananta-auth-webhooks` | **153-A** 통합 회귀 3종 수리 · ANANTA i18n(`hub.ananta.card/desc`) · Auth/매너/웹훅 API · 153-A 런북 |
| **18** | **156-A** | `feat/156a-final-regressions-and-runbook-v2` | **이 PR — 잔여 회귀 3건 환경 호환 · 150-A 런북 K1:M1 · 최종 병합 런북 v2 (항상 마지막)** |

---

## 2. 충돌 예상 파일과 해소 규칙 (실측: `integ/156a-sim` 워크트리 · 2026-12-26)

`source` `7fa6f398` 위에 §3 순서대로 22건을 실제 `--no-ff` 병합해 기록한 결과다.

### 2.1 선행 PR 끼리

| 단계 | 충돌 파일 | 해소 |
|---|---|---|
| #271 × #275 | `tests/113a/test_113a_migration_map.py` (modify/modify) | **theirs = #275** SQL 허용 규칙 채택 → 다음 #270 의 localStorage 85 는 다른 줄이라 clean |
| #259 × #266 | `tests/145b/test_145b.py` | #259 를 close 해서 발생하지 않음(§1.1) |
| **#277 × 스택(#264 등)** | `scripts/build.py` (modify/modify) · `scripts/build_overlay_bundle.py` (add/add) · `overlay-app/api/generated/tft.json` · `lol.json` (add/add) | **`build_overlay_bundle.py`·`tft.json`·`lol.json` = theirs(#277)**(561줄 확장본·#274 요약 포함 번들). **`scripts/build.py` 는 양쪽 유지** — HEAD 의 `generated = site.build_generated_data()` 다음 줄에 #277 의 `copy_pr274_meta_data()` 를 둔다(§3.2 코드) |
| #278 · #279 · #280 (선행 기준) | 없음(clean) | — |

- 그 밖의 쌍(예: #268×#266 · #266×#268/#271/#275 · #274×#277 외)은 실측 시뮬레이션에서 충돌 0 이었다.
- 153-A 런북의 `#271 × #275`, `#280 × #270·#271·#275·#276` 7파일 충돌도 그대로 같은 결과다(§2.3).

### 2.2 #277 의 `scripts/build.py` 해소 (양쪽 유지)

```python
    generated = site.build_generated_data()
    # 154-A: PR #274 데이터 산출물 6종을 검증 후 dist/data/... 로 복사(없으면 안내만).
    copy_pr274_meta_data()
```

### 2.3 156-A × 선행 PR — 충돌 6파일 (156-A 최종본 채택) + 신규 2파일(clean)

| 파일 | 충돌 상대 | 이유 | 해소 |
|---|---|---|---|
| `tests/113a/test_113a_migration_map.py` | #270 · #271 · #275 · #280 | 4중 편집 + 156-A 환경 호환(741/743 · 14/15 · 79/85/87 · 1/6 · fetch 1/2 · missions 4/6키) | **156-A 최종본** |
| `tests/149a_meta/test_149a_meta_deltas.py` | #274 | 156-A 환경 호환(LoL 기준선 스냅샷 채택/건너뜀 · data_checked 12-15/12-26) | **156-A 최종본** |
| `tests/147a/test_147a_ananta_and_api6.py` | #276 | 156-A 환경 호환(`hub.ananta.card/desc` 존재 시 `assertNotIn`) | **156-A 최종본** |
| `tests/153a/test_153a_ananta_auth_manner_webhook.py` | #280 | 156-A 113a 텍스트 단언 토큰(743→expected_i18n_strings · 85→expected_localstorage) | **156-A 최종본** |
| `docs/150a-launch-runbook.md` | #269 | 156-A 확장 3열 `M1:O1` → **`K1:M1`** 정정 | **156-A 최종본** |
| `tests/150a/test_150a_launch_and_flags.py` | #269 | 156-A K1:M1/K:M 단언 + 낡은 표기 0건 검증 추가 | **156-A 최종본** |
| `docs/156a-final-merge-runbook-v2.md` | (신규) | — | clean |
| `tests/156a/test_156a_final_regressions_and_runbook.py` | (신규) | — | clean |

> `tests/153a`·`tests/150a` 충돌은 「add/add」로 git 이 표시하지만 해소는 **`git checkout --theirs`(병합 중 ours=스택, theirs=156-A)** 로 156-A 최종본을 채택한다. 충돌 목록이 위 6파일과 다른 경우 `git diff --name-only --diff-filter=U` 로 확인하고 임의로 덮지 말고 멈춘다.

---

## 3. 최종 `--no-ff` 병합 시퀀스 (사용자 명시 승인 후에만)

권장: `source` 에 바로 병합하지 말고 **통합 브랜치 `integ/final-156a`** 를 만들어 모은 뒤, 최종 게이트와 사용자 **운영 배포 승인** 후에만 `source` 로 `--no-ff` 병합한다.

### 3.1 공통 함수

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git checkout -b integ/final-156a origin/source

merge_pr() {  # $1=PR번호, $2=브랜치, $3=충돌 해소(none|theirs|ours)
  git merge --no-ff --no-edit "origin/$2" -m "merge: PR #$1 ($2) → integ/final-156a"
  if [ $? -ne 0 ]; then
    echo "충돌 파일:"; git diff --name-only --diff-filter=U
    [ "$3" = "theirs" ] && git checkout --theirs -- $(git diff --name-only --diff-filter=U)
    [ "$3" = "ours" ]   && git checkout --ours   -- $(git diff --name-only --diff-filter=U)
    git add -A && git commit --no-edit
  fi
}
```

### 3.2 전체 순서 (22건 → 156-A)

```bash
# 0) close 대상 7건 먼저 종료(§1.1 의 gh pr close 명령) — #259×#266 충돌 방지

merge_pr 268 fix/140d-freeze-blockers-go none
merge_pr 266 feat/141-146b-detailed-plan none
merge_pr 271 feat/149a-nextjs-app-backend-core none
merge_pr 269 feat/150a-launch-runbook-and-flags none
merge_pr 262 feat/143a-kpi-evaluator-and-ugc-schema none
merge_pr 265 feat/144a-lfg-and-profile-schema none
merge_pr 264 feat/146a-overlay-light-api none
merge_pr 275 feat/150a-151a-ops-sql-auth-profile theirs      # tests/113a → #275 규칙
merge_pr 273 feat/152a-lfg-realtime-and-tauri-overlay none
merge_pr 274 feat/149a-meta-deltas-and-reference-data none
merge_pr 270 feat/148a-multigame-data-and-dist-prep none
merge_pr 276 feat/147a-148a-ananta-and-api6 none
merge_pr 257 feat/141c-static-v1-freeze-gate none
merge_pr 258 feat/142-146c-v2-e2e-security-overlay-suite none
merge_pr 260 feat/142a-seo-indexing-and-curation-ops none
merge_pr 261 feat/141a-nextjs-migration-pack none
merge_pr 267 feat/147-150c-freeze-tools-nextjs-launch none
merge_pr 272 feat/151-152c-auth-lfg-overlay-benchmark none

# 19) #277 — 4파일 충돌(§2.1): build_overlay_bundle.py·tft.json·lol.json=theirs(#277), build.py=양쪽 유지
merge_pr 277 feat/154a-meta-data-build-copy-and-overlay-cap none   # ← 충돌로 멈춤(정상)
git checkout --theirs -- scripts/build_overlay_bundle.py overlay-app/api/generated/tft.json overlay-app/api/generated/lol.json
python3 - <<'PY'
from pathlib import Path
p = Path("scripts/build.py"); s = p.read_text(encoding="utf-8")
old = ("<<<<<<< HEAD\n    generated = site.build_generated_data()\n=======\n"
       "    # 154-A: PR #274 데이터 산출물 6종을 검증 후 dist/data/... 로 복사(없으면 안내만).\n"
       "    copy_pr274_meta_data()\n>>>>>>> origin/feat/154a-meta-data-build-copy-and-overlay-cap\n")
new = ("    generated = site.build_generated_data()\n"
       "    # 154-A: PR #274 데이터 산출물 6종을 검증 후 dist/data/... 로 복사(없으면 안내만).\n"
       "    copy_pr274_meta_data()\n")
assert old in s
p.write_text(s.replace(old, new), encoding="utf-8")
PY
git add -A && git commit --no-edit -m "merge: PR #277 (feat/154a-meta-data-build-copy-and-overlay-cap) [conflict resolved: theirs + build.py 양쪽 유지]"

merge_pr 278 feat/153-155c-fullstack-killer-ux-final-gate none
merge_pr 279 feat/155a-full-release-gate-and-launch-checklist none
merge_pr 280 feat/153a-regressions-ananta-auth-webhooks theirs   # 7파일 → #280 최종본

# 23) 156-A — 항상 마지막. 충돌 6파일은 156-A 최종본(theirs)을 채택한다(§2.3).
merge_pr 156 feat/156a-final-regressions-and-runbook-v2 theirs   # 156 = 이 PR 번호로 바꾼다
git diff --name-only --diff-filter=U   # 비어 있으면 해소 완료
```

### 3.3 병합 직후 재생성 (필수 · 커밋)

```bash
# PR #268 이 LoL dataChecked.date 를 2026-12-26 으로 올려 #277 스냅샷(as_of 2026-12-15)이 직전 기준으로 채택됨
# → 저장본 meta-deltas.json 이 낡음(게이트 6·tests/149a FAIL 원인). PR #274 데이터가 들어와 오버레이 번들도 낡음(게이트 5).
python3 scripts/compute_meta_deltas.py --write
python3 scripts/build_overlay_bundle.py
python3 scripts/compute_meta_deltas.py --check     # 기대: [check] OK
python3 scripts/build_overlay_bundle.py --check    # 기대: overlay bundles up to date
git add data/generated/meta-deltas.json overlay-app/api/generated/
git commit -m "chore(integ): PR #268/#274 결합 후 meta-deltas·overlay 번들 재생성 (156-A 런북 v2 §3.3)"
```

### 3.4 최종 게이트 (`--require-all`)

```bash
# ① 정적 빌드 (반드시 신선 dist)
python3 scripts/build.py --clean
python3 scripts/check_build.py            # 기대: 콘텐츠 123 · HTML 162 · 오류 0 · 경고 0
python3 tests/run_js_tests.py             # 기대: 모든 스크립트 동작 확인

# ② 최종 통합 릴리스 게이트 7종 — 하나라도 FAIL/누락/스킵이면 NO-GO(exit 1)
python3 scripts/verify_full_release_gate.py --require-all --json-out reports/release-gate.json --restore-dist

# ③ 156-A 포함 통합 회귀 (실측 결과는 §5)
python3 tests/113a/test_113a_migration_map.py                # 기대: 142 passed · 0 failed · 0 skipped (신선 dist)
python3 -m pytest tests/147a/ tests/149a_meta/ tests/150a/ tests/153a/ tests/155a/ tests/156a/ -q
#   기대: 147a 26 · 149a_meta 52 · 150a/153a/155a 85 + 70 subtests · 156a 16 passed (전부 PASS)
python3 -m pytest tests/154a/ -q          # ⚠ 2건 FAIL 잔존 — §6 참고 (PR #277 후속 갱신 필요)

# ④ nextjs-app (Node 22 필요 · 게이트 7번과 동일)
cd nextjs-app && npm ci && npx tsc --noEmit && npm run build && cd ..
#    ⚠ #266 뮤즈 파일의 기존 TS 오류(KeyboardEvent·prototypes 밖 import)는 153-B/153-C 몫 — 156-A 파일은 TS 0건
```

- `--require-all` 은 7개 게이트(정적 빌드 · 링크 감사 · SEO 색인 · 이관 준비 · 오버레이 번들 · 패치 델타 · nextjs-app)의 **FAIL·미실행·미설치(NOT_INSTALLED)·스킵을 모두 NO-GO** 로 본다. `node`/`npm`/`npx` 가 PATH 에 없으면 게이트 1·2·3·4·5·6 은 통과해도 **게이트 7 이 NOT_INSTALLED → exit 1** 이므로 Node 22 를 먼저 준비한다(`--skip-nextjs` 는 `--require-all` 에서 쓰지 않는다).
- `--restore-dist` 로 실행 후 `dist/` 를 HEAD 로 되돌린다(빌드 산출물을 커밋하지 않는다).
- 통과 후 사용자 운영 배포 승인이 나면:
  ```bash
  git checkout source && git merge --no-ff --no-edit integ/final-156a -m "release: PR #252~#280 + 156-A 통합 (2026-12-26)"
  git push origin source      # ← 운영 배포 트리거(deploy-pages.yml) · 승인 전 금지
  ```

---

## 4. 실측 시뮬레이션 결과 (스택 `04a17186` + 재생성 + 156-A 테스트 반영)

| 검증 | 결과 |
|---|---|
| 병합 충돌 | #275 단계 1파일(theirs=#275) · #277 단계 4파일(theirs + build.py 양쪽 유지) · #280 단계 7파일(theirs=#280) · 156-A 단계 6파일(theirs=156-A) — **그 외 0** |
| `build.py --clean` | ✅ exit 0 · HTML 162 |
| `check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `run_js_tests.py` | ✅ 모든 스크립트 동작 확인 |
| `audit_core_hub_links.py --strict` | ✅ exit 0 (외부 403 bot_blocked 는 경고성, 실패 아님) |
| `check_seo_indexing.py` | ✅ sitemap 155 · indexable 155 · errors 0 · warnings 0 |
| `verify_nextjs_migration_ready.py` | ✅ 56/56 READY(GO) |
| `compute_meta_deltas.py --check` | 재생성 **전** FAIL → `--write` **후** OK |
| `build_overlay_bundle.py --check` | 재생성 **전** FAIL(3번들 불일치) → `build_overlay_bundle.py` **후** up to date |
| `tests/113a/test_113a_migration_map.py` (신선 dist) | ✅ **142 passed · 0 failed · 0 skipped** |
| `pytest tests/147a/ tests/149a_meta/` | ✅ 78 passed (147a 26 · 149a_meta 52) |
| `pytest tests/150a/ tests/153a/ tests/155a/` | ✅ 85 passed · 70 subtests |
| `pytest tests/156a/` | ✅ 16 passed (런북 v2·K1:M1·3종 회귀 양상태) |
| `pytest tests/154a/` | ⚠ **2 failed** — §6 |

### 4.1 113-A 환경 호환 기준선 (실측)

| 항목 | source 단독 `7fa6f398` | 통합 스택 (#268·#266·#270·#275·#280 …) | 원인 PR |
|---|---:|---:|---|
| `missions.json` `top_level_keys` | 4키 (`verified_at·status·note·rows`) | 6키 (`verified_at·checked_at·sources·status·note·rows`, 행 52·13필드 유지) | #268 |
| supabase/postgres 참조 | 1건 (`scripts/search_pii_guard.py`) | 6건 (+`run_zero_result_curation_pipeline.py`·`lfg_ops_maintenance.py`·`verify_nextjs_migration_ready.py`·`lfg_safety_and_cleanup.py`·`ugc_moderation_guard.py`) | #260·#273·#271·#265·#262 |
| 허브 수 (`site/extra/*`) | 14 | 15 (+`ananta`) | #266 |
| i18n 문자열 | 741키 | 743키 (+`hub.ananta.card`·`hub.ananta.desc`) | #280 |
| localStorage 키 리터럴 | 85 | 87 (+`nexa:home-banner-dismiss:v1` · `nexa:patch-banner:lol:`) | #268·#266 |
| 네트워크 fetch | 1 (`search.js`) | 2 (+`nexa-132b.js`) | #268 |
| `*.sql` | 정본 3 + 0 | 정본 3 + `nextjs-app/supabase/`·`supabase/migrations/` 6 | #271·#265·#275·#273·#262 |

### 4.2 LoL 기준선 스냅샷 (실측 · 156-A 승인 방침)

- PR #277 `data/meta-snapshots/lol-2026-12-26.json` 은 `as_of: 2026-12-15` 이고 24챔프 필드가 현재 허브와 **차이 0**.
- PR #268 이 `site/extra/lol/index.html#lol-data` 의 `dataChecked.date` 를 **2026-12-15 → 2026-12-26** 으로 바꿔, `find_previous("lol", "2026-12-26")` 가 스냅샷을 **직전 기준으로 채택**한다.
  - 재생성 후: `previous_available: true` · `baseline_required: false` · `previous_source: data/meta-snapshots/lol-2026-12-26.json` · LoL `trend_counts: same 24` (new 24 아님) · `hotfix_detected: false`.
  - #268 없이 #274+#277 만 있으면(같은 `as_of` 라 건너뜀): `previous_available: false` · `baseline_required: true` · `new 24` — 156-A 는 **두 상태 모두**를 디스크 실측으로 검증한다(데이터는 건드리지 않음).
- 부작용 1건: `data/lol/synergy-counter-meta.json` 의 `patch_badge`(149-A 작성 시점 스냅샷)는 `trend: new · baseline_required: true` 로 남아 재생성된 deltas(`same · false`)와 다르다 → 156-A 테스트는 두 상태를 구분해 검증하고, 배지 갱신은 다음 패치 데이터 몫으로 남긴다.

### 4.3 `source` 0d3ed756(#282 통합 배포) 병합 후 156-A 실측

- `origin/source` 를 156-A 브랜치에 병합(`d066f1b7`): 충돌 6파일(`tests/113a` · `tests/149a_meta` · `tests/147a` · `tests/153a` · `docs/150a-launch-runbook.md` · `tests/150a`) → **156-A 최종본 채택**.
- #282 의 `source` 는 이미 "통합 상태"(허브 15·i18n 743·localStorage 87·supabase 6·fetch 2, `missions.json` 6키)지만 **재생성은 안 된 상태** — `compute_meta_deltas --check`·`build_overlay_bundle --check` FAIL(§3.3 으로 해소).
- #282 통합이 `docs/113a...md` 스냅샷을 `extra_hubs 15 · localstorage 87 · merged_localstorage 87` 로 갱신해 둠 → 156-A `MIGRATION_DOC_ALLOWED` 에 `merged_localstorage_key_literals 87` 를 추가({79, 85, 87}), `expected_merged_localstorage` 도 87(마커 있을 때).
- §3.3 재생성 후: `compute_meta_deltas --check` OK · `build_overlay_bundle --check` up to date · `tests/113a` **142 passed · 0 failed** · `pytest tests/147a/ tests/149a_meta/ tests/150a/ tests/153a/ tests/155a/ tests/156a/ -q` → **179 passed · 70 subtests** · `tests/154a` 2 failed(§6 ①).
- 재생성 산출물(`data/generated/meta-deltas.json`·`overlay-app/api/generated/{tft,lol,silver-palace}.json`)은 156-A PR 에 포함한다.

---

## 5. 검증 순서 한눈에 보기

```bash
# 0) close 7건 → §3.2 병합 22건 → §3.3 재생성·커밋 → §3.2 156-A
# 1) 빌드·기본 검사
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
# 2) 최종 게이트 7종 (필수)
python3 scripts/verify_full_release_gate.py --require-all --json-out reports/release-gate.json --restore-dist
# 3) 156-A 회귀
python3 tests/113a/test_113a_migration_map.py
python3 -m pytest tests/147a/ tests/149a_meta/ tests/150a/ tests/153a/ tests/155a/ tests/156a/ -q
# 4) 사용자 운영 배포 승인 후에만: source --no-ff 병합 + push
```

---

## 6. 알려진 차이·후속 (156-A 범위 밖 · 정직하게 남김)

1. **`tests/154a/test_154a_meta_pipeline.py` 2건 FAIL (스택)** — `TestLolBaselineSnapshot::test_header_fields`(`snapshot["as_of"] == dataChecked["date"] == "2026-12-15"`) · `test_same_as_of_is_skipped_today_and_used_next_patch`(`snapshot["as_of"] == current_as_of`). 원인: PR #268 이 LoL `dataChecked.date` 를 2026-12-26 으로 올린 반면 PR #277 스냅샷은 `as_of 2026-12-15`·source 시점 기준으로 작성됨. **재생성 전에는 추가로 번들 2건(`test_committed_bundles_equal_builder_output`·`test_cli_json_reports_three_games_under_limit`)까지 4건 FAIL** → §3.3 재생성으로 번들 2건은 해소, 스냅샷 2건은 **PR #277 후속에서 재실행·갱신 필요**(156-A 는 데이터·PR #277 테스트를 수정하지 않음).
2. **`data/lol/synergy-counter-meta.json` `patch_badge`** — 위 §4.2 부작용. 다음 패치 데이터에서 deltas 와 함께 갱신.
3. **`tests/149a/test_149a_nextjs_backend.py` 의 뮤즈 `.tsx` 관련** — 153-B/153-C 몫(153-A 런북 §6 그대로).
4. **`--require-all` 전제**: Node 22 + `npm ci` 완료 상태. 게이트 7 이 NOT_INSTALLED 면 NO-GO(exit 1).
5. **PR #280 의 153-A 런북(`docs/153a-final-merge-runbook.md`)** 은 #252~#276 기준 25건이라 이 v2 가 대체한다(파일은 이력으로 보존).
6. **후속 확인 PR #281(156-C)·#282(integ)** — §9.

---

## 7. 5분 롤백 절차 (운영 영향 차단 우선)

목표: **장애 인지 후 5분 안에 사용자 노출 이전 상태로 복구**. 원칙 — 먼저 기능을 닫고(킬 스위치), 그다음 배포를 되돌리고, 마지막에 코드를 되돌린다.

**0:00~0:30 — 즉시 기능 차단 (사용자 노출 중단, 재배포 불필요)**
```bash
# Vercel env ugc_enabled_games 를 빈 값으로 비우고 Redeploy (tips·lfg·profile·overlay 전부 닫힘)
#   — 이미 열려 있었다면 DB 에서도 즉시:
#   update public.game_tip_features set feature_enabled = false;   -- 143-A CHECK: KPI PASS 없이 열리지 않음
```
- 정적 사이트 이상이면 GitHub Pages 직전 배포 아티팩트 확인(워크플로 실행 기록).

**0:30~2:00 — 배포 롤백 (택 1)**
- 정적(GitHub Pages): `source` 를 `git revert -m 1 <source_merge_sha> && git push origin source` → `deploy-pages.yml` 재실행으로 직전 빌드 복원.
- Next.js(Vercel): Vercel → Deployments → 직전 정상 배포 **Instant Rollback** (`vercel rollback <deployment-url>`).
- DNS 전환 직후 문제면 Cloudflare DNS 레코드를 변경 전 값(§150-A 런북: 185.199.108.153 · goldmir-95.github.io / cname.vercel-dns.com)으로 되돌린다(TTL 60초).

**2:00~3:30 — 통합 브랜치 정리**
```bash
# 통합 브랜치에서 병합 직전으로 되돌리기
git reset --hard ORIG_HEAD
# 이미 커밋한 병합 1건만 되돌리기
git revert -m 1 <merge_commit_sha>
```
- 실패한 병합이 `source` 에 올라갔으면: `git revert -m 1 <source_merge_sha> && git push origin source` (운영 배포 트리거 — **즉시 사용자 보고**).

**3:30~5:00 — 롤백 후 검증·기록**
- [ ] 사이트 200 · `dist/ads.txt`·`sitemap.xml`·`ko/index.html` 확인 · `check_build.py` 오류 0
- [ ] `ugc_enabled_games` 빈 값 유지 확인 · `/api/tips` 등이 `ugc_feature_disabled`(403/404) 로 닫혔는지 확인
- [ ] 실패 원인·영향 범위·재시도 조건을 PR 본문과 이 문서에 기록 · 브랜치·PR 삭제 금지(`gh pr close` 는 §1.1 7건만)
- [ ] 원인 수정 후에는 다시 `integ/final-156a` 에서 `--require-all` 부터 재개

---

## 8. 156-A 산출물

| 구분 | 경로 |
|---|---|
| 회귀 정합화 | `tests/147a/test_147a_ananta_and_api6.py` · `tests/149a_meta/test_149a_meta_deltas.py` · `tests/113a/test_113a_migration_map.py` |
| 동반 갱신 | `tests/153a/test_153a_ananta_auth_manner_webhook.py` (113a 텍스트 토큰) |
| 150-A 런북 정정 | `docs/150a-launch-runbook.md` (§2.2·§7.1 확장 3열 `K1:M1` + 정정 주석) · `tests/150a/test_150a_launch_and_flags.py` |
| 최종 병합 런북 v2 | `docs/156a-final-merge-runbook-v2.md` (이 문서) |
| 테스트 | `tests/156a/test_156a_final_regressions_and_runbook.py` |

**156-A 무수정**: `site/**` · `dist/**` · `data/**` · `scripts/**` · `nextjs-app/**`(특히 뮤즈 독점 `src/components/**`·`**/page.tsx`·`layout.tsx`·`globals.css`·`overlay-app/ui/**`) · `CHANGELOG.md` · `HANDOFF.md` · `data/meta-snapshots/lol-2026-12-26.json` · `overlay-app/api/generated/**`.

---

## 9. 후속 확인 PR (집계 밖 · 2026-12-26 20:45~20:51 KST 신규)

- **PR #281 `[156-C] 최종 UNCONDITIONAL GO 판정 게이트 (피클 #277·#279·#280 반영 7게이트 실측)`** — 브랜치 `feat/156c-unconditional-go-gate`. 이 v2 의 §3.4 `--require-all` 과 같은 7게이트를 판정하는 후속 게이트로 보인다. 병합 전 `origin/source` 와 충돌 파일(특히 `scripts/verify_full_release_gate.py`·`docs/155a-*`)·실행 결과를 다시 확인한다.
- **PR #282 `integ: PR #257~#281(23개) + 147~152-B 최신 통합 (Draft)`** — 브랜치 `integ/latest-257-276-147-152b`. **→ 2026-12-26 20:58 KST `source` 에 병합·배포 완료(`0d3ed756`)**. 이제 이 런북의 §3.2 은 이력이고, 156-A 는 `origin/source` 를 병합해(`d066f1b7`) 그 위에서 검증한다(§4.3). 남은 운영 작업은 §3.3 재생성 산출물까지 포함한 156-A 병합 후 `verify_full_release_gate.py --require-all` 재확인이다.
- 열린 잔여 PR: #252~#281(병합 내용이 #282 에 포함됨 — `gh pr close` 판단은 별도 확인), #284 `fix/site-audit-cls-onerror-hardening`.
