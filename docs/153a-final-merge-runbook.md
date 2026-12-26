# 153-A — PR #252~#276 (25건) 최종 통합 런북

> 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 15:50 KST 통합 배포본)
> 작업 브랜치: `feat/153a-regressions-ananta-auth-webhooks` · **Draft PR** (153-A)
> 작성: 2026-12-26 · **이 문서는 계획과 검증 명령만 확정한다 — 병합·`gh pr close`·운영 배포는 하지 않았다(사용자 명시 승인 대기).**
> 실행 원칙: `--no-ff` 병합 커밋만 · squash/rebase 금지 · **`source` push 는 곧 운영 배포(`deploy-pages.yml`)** 이므로 통합 브랜치(`integ/153-155`)에서 검증을 끝낸 뒤 **사용자 승인**이 있을 때만 `source` 로 간다.
> 함께 보는 문서: `docs/147a-pr252-266-merge-plan.md` (#276 · #252~#271 중복 정리·초기 순서) · `docs/148a-dist-gitignore-and-pr-merge-plan.md` (#270 · `dist/` 추적 해제는 범위 밖)

---

## 0. 요약

- 열린 Draft PR **#252~#276 = 25건**. 이 중 **7건은 중복 정리로 close**, **18건은 `--no-ff` 병합**(QA·문서 6건 포함), 그리고 **153-A(이 PR)를 마지막에 병합**한다.
- 병합 순서는 `#268 → #266 → #271 → #269 → #262 → #265 → #264 → #275 → #273 → #274 → #270 → #276 → (QA·문서 6건) → #153-A` — **153-A 는 항상 마지막**이다.
- 153-A 는 ① 통합 회귀 테스트 3종(149a·113a·122a) 수리, ② ANANTA i18n(`hub.ananta.card`·`hub.ananta.desc` 3언어), ③ `auth-adapter` → 151-A `supabase-auth.ts` 기본 검증기 실배선, ④ `/api/lfg/[id]/manner`(152-A `lfg_manner_vote` RPC), ⑤ `/api/overlay/v1/webhook`(152-A HMAC-SHA256 서명·±300초·event_id 멱등)을 담는다.
- 153-A 와 선행 PR 4건(#270·#271·#275·#276)이 **7개 파일에서 충돌**한다 → 병합 시 **`git checkout --theirs` 로 153-A 최종본을 채택**한다(§3).
- 이 문서 범위 밖인 153차 병렬 PR **#277(154-A)·#279(155-A)·#278(153~155-C)** 은 이 25건 순서에 넣지 않는다(각자 계획대로 별도 병합).

---

## 1. 열린 Draft PR 25건 (#252~#276) — 분류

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

### 1.2 병합 대상 18건 (순서는 §4)

| 단계 | PR | 브랜치 | 내용 / 역할 |
|---:|---:|---|---|
| 1 | #268 | `fix/140d-freeze-blockers-go` | 140-D 정적 v1 최종 GO(#254·#256·#263·#252·#253 포함) |
| 2 | #266 | `feat/141-146b-detailed-plan` | 141~146-B 뮤즈 UI 통합(#255·#259 대체 · `nextjs-app/src/` 컴포넌트·페이지 · `overlay-app/ui/`) |
| 3 | #271 | `feat/149a-nextjs-app-backend-core` | 149-A `nextjs-app/` 백엔드 코어 · `/api/events/search`·`/api/health` · 001 SQL |
| 4 | #269 | `feat/150a-launch-runbook-and-flags` | 150-A 런칭 런북 · Feature Flag(`feature-flags.ts`) |
| 5 | #262 | `feat/143a-kpi-evaluator-and-ugc-schema` | 143-A KPI 판정기 · `supabase/migrations/143a_ugc_tips.sql` |
| 6 | #265 | `feat/144a-lfg-and-profile-schema` | 144-A LFG·프로필 스키마 · `/api/lfg`·`/api/lfg/[id]/report` · `lib/supabase/service.ts` · 003 SQL |
| 7 | #264 | `feat/146a-overlay-light-api` | 146-A `/api/overlay/v1/[game]`(<50KB·ETag 304) · `patch-feed-spec.json` |
| 8 | #275 | `feat/150a-151a-ops-sql-auth-profile` | 151-A Auth JWT(`supabase-auth.ts`) · 005 SQL · `analytics_daily_ops.sql` · **tests/113a 충돌 → #275 규칙 채택** |
| 9 | #273 | `feat/152a-lfg-realtime-and-tauri-overlay` | 152-A 004 SQL · `webhook-delta-spec.json` · Tauri v2 오버레이 |
| 10 | #274 | `feat/149a-meta-deltas-and-reference-data` | 149-A 메타 변동 델타 엔진 · LoL 빌드 · 실버 로드맵 · 아크 비교 v2 |
| 11 | #270 | `feat/148a-multigame-data-and-dist-prep` | 148-A 멀티게임 데이터 검증 · `tests/dist_guard.py` · tests/113a localStorage 85 |
| 12 | #276 | `feat/147a-148a-ananta-and-api6` | 147-A/148-A ANANTA `PENDING_EXTRA_APPS` 가드 · UGC API 3종 · `auth-adapter.ts` · 초기 병합 계획 |
| 13 | #257 | `feat/141c-static-v1-freeze-gate` | 141-C 정적 v1 Freeze E2E (QA·문서) |
| 13 | #258 | `feat/142-146c-v2-e2e-security-overlay-suite` | 142~146-C v2·UGC·LFG·오버레이 검증 스위트 |
| 13 | #260 | `feat/142a-seo-indexing-and-curation-ops` | 142-A SEO 색인 점검 자동화·FAQ 초안 |
| 13 | #261 | `feat/141a-nextjs-migration-pack` | 141-A Next.js·Supabase 이관 1단계 팩 |
| 13 | #267 | `feat/147-150c-freeze-tools-nextjs-launch` | 147~150-C Freeze 재검증·도구 E2E |
| 13 | #272 | `feat/151-152c-auth-lfg-overlay-benchmark` | 151~152-C Auth·LFG·오버레이 벤치마크 |
| **14** | **153-A** | `feat/153a-regressions-ananta-auth-webhooks` | **이 PR — 회귀 3종 수리 · ANANTA i18n · Auth/매너/웹훅 API · 최종 병합 런북 (항상 마지막)** |

---

## 2. 충돌 검사 (`git merge-tree --write-tree`, 기준 `7fa6f398` · git 2.47.3)

### 2.1 선행 PR 끼리의 충돌 (1쌍)

| 쌍 | 결과 | 파일 | 해소 |
|---|---|---|---|
| **#271 × #275** | CONFLICT | `tests/113a/test_113a_migration_map.py` | **#275 쪽 SQL 허용 규칙 채택**(`git checkout --theirs` = #275) → 다음 단계 #270 의 localStorage 85 는 다른 줄이라 clean 적용 |
| #259 × #266 | CONFLICT | `tests/145b/test_145b.py` | #259 를 close 해서 발생하지 않음(§1.1) |

나머지 병합 대상 쌍(#268×#266 · #266×#268/#271/#275 등)은 `merge-tree` 기준 clean 이다. 실측 시뮬레이션(§5)에서도 #275 단계의 1건 외 충돌은 없었다.

### 2.2 153-A × 선행 PR — 충돌 7파일 (153-A 최종본 채택)

153-A 단독 기준 `merge-tree` 로 #252~#279 전부와 대조한 결과, 153-A 와 텍스트로 겹치는 PR 은 **#270·#271·#275·#276 4건**이고 충돌 파일은 아래 7개다. 나머지 21건(#264·#265·#273 등 포함)은 **충돌 0**(동일 내용 add/add 포함 clean)이다.

| 파일 | 충돌 상대 | 이유 | 해소 |
|---|---|---|---|
| `tests/113a/test_113a_migration_map.py` | #270 · #271 · #275 | 3중 편집(+153-A i18n 743) | **153-A 최종본** |
| `docs/113a-pr195-196-and-migration-map.md` | #270 | MIGRATION JSON 스냅샷(localStorage 85 · i18n 743) | **153-A 최종본** |
| `tests/149a/test_149a_nextjs_backend.py` | #271 | 뮤즈 파일 존재 정합성·.tsx import 해석·18 env·SQL 목록 | **153-A 최종본** |
| `docs/149a-nextjs-app-backend.md` | #271 | env 3개(SUPABASE_JWT_SECRET·SUPABASE_AUTH_JWKS_URL·NEXA_OVERLAY_WEBHOOK_SECRET) 추가 | **153-A 최종본** |
| `nextjs-app/.env.example` | #271 | env 3개 추가(값 빈 문자열) | **153-A 최종본** |
| `nextjs-app/src/lib/env.ts` | #271 | ENV_NAMES 18개(서버 전용 3개 추가) | **153-A 최종본** |
| `nextjs-app/src/lib/auth-adapter.ts` | #276 | 151-A `verifySupabaseAccessToken` 운영 기본 검증기 실배선 | **153-A 최종본** |

> `nextjs-app/src/lib/supabase-auth.ts` · `004_lfg_realtime_and_manner.sql` · `webhook-delta-spec.json` · `overlay-app/api/patch-feed-spec.json` 은 153-A 가 선행 PR(#275·#273·#264)과 **바이트 동일**로 포함했으므로 충돌하지 않는다(clean). 153-A 는 `scripts/build.py`·`scripts/check_build.py`·`data/apps.json`·`scripts/build_overlay_bundle.py`·`docs/155a-*`·`site/**`·`dist/**` 를 수정하지 않았다.

---

## 3. `--no-ff` 병합 시퀀스 (사용자 명시 승인 후에만)

권장: `source` 에서 바로 병합하지 말고 **통합 브랜치 `integ/153-155`** 를 만들어 모은 뒤, 최종 게이트와 사용자 **운영 배포 승인** 후에만 `source` 로 `--no-ff` 병합한다.

```bash
REPO=GoldMir-95/goldmir-95.github.io
git fetch origin --prune
git checkout -b integ/153-155 origin/source

merge_pr() {  # $1=PR번호, $2=브랜치, $3=충돌 해소(ours|theirs|없음)
  git merge --no-ff --no-edit "origin/$2" -m "merge: PR #$1 ($2) → integ/153-155"
  if [ $? -ne 0 ]; then
    git diff --name-only --diff-filter=U
    [ "$3" = "theirs" ] && git checkout --theirs -- $(git diff --name-only --diff-filter=U)
    [ "$3" = "ours" ]   && git checkout --ours   -- $(git diff --name-only --diff-filter=U)
    echo "충돌 해소(모드=$3) 후 다시 검증하고 commit 하세요" ; git add -A && git commit --no-edit
  fi
  python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py || exit 1
}

# 0) close 대상 7건 먼저 종료(§1.1 의 gh pr close 명령) — #259×#266 충돌 방지
merge_pr 268 fix/140d-freeze-blockers-go
merge_pr 266 feat/141-146b-detailed-plan
merge_pr 271 feat/149a-nextjs-app-backend-core
merge_pr 269 feat/150a-launch-runbook-and-flags
merge_pr 262 feat/143a-kpi-evaluator-and-ugc-schema
merge_pr 265 feat/144a-lfg-and-profile-schema
merge_pr 264 feat/146a-overlay-light-api
merge_pr 275 feat/150a-151a-ops-sql-auth-profile theirs   # tests/113a → #275 규칙
merge_pr 273 feat/152a-lfg-realtime-and-tauri-overlay
merge_pr 274 feat/149a-meta-deltas-and-reference-data
merge_pr 270 feat/148a-multigame-data-and-dist-prep
merge_pr 276 feat/147a-148a-ananta-and-api6
merge_pr 257 feat/141c-static-v1-freeze-gate
merge_pr 258 feat/142-146c-v2-e2e-security-overlay-suite
merge_pr 260 feat/142a-seo-indexing-and-curation-ops
merge_pr 261 feat/141a-nextjs-migration-pack
merge_pr 267 feat/147-150c-freeze-tools-nextjs-launch
merge_pr 272 feat/151-152c-auth-lfg-overlay-benchmark

# 14) 153-A — 항상 마지막. 7개 충돌 파일은 153-A 최종본(theirs)을 채택한다.
merge_pr 153 feat/153a-regressions-ananta-auth-webhooks theirs
#    ↑ 153 = Draft PR 생성 후 실제 번호로 바꾼다(브랜치 이름은 그대로).
```

153-A 병합 직후 반드시: `git diff --name-only --diff-filter=U` 가 §2.2 의 7파일과 같은지 확인 → `git checkout --theirs -- <7파일>` → `git add -A && git commit --no-edit` → 아래 최종 게이트.

---

## 4. 단계별·최종 검증 명령

```bash
# ① 정적 빌드 — 반드시 신선 dist(빌드 전 커밋 dist 는 113-A dist 실측이 skip 된다)
python3 scripts/build.py --clean
python3 scripts/check_build.py          # 오류 0 · 경고 0 (콘텐츠 123 · HTML 162)
python3 tests/run_js_tests.py           # 모든 스크립트 동작 확인

# ② 153-A 포함 통합 회귀
python3 -m pytest tests/153a/ tests/113a/ tests/122a/ tests/149a/ -q
python3 tests/113a/test_113a_migration_map.py     # 스크립트 직접 실행 — 141 passed · 0 failed · 0 skipped(신선 dist)

# ③ 병합 스택 회귀(관련 PR)
python3 -m pytest tests/147a/ tests/151a/ tests/152a/ tests/144a/ tests/146a/ tests/150a/ -q

# ④ TypeScript(153-A 파일) — nextjs-app/ 에서(Node 22 PATH)
cd nextjs-app && npm ci && npx tsc --noEmit && npm run build && cd ..
#    ⚠ #266 뮤즈 파일의 기존 TS 오류(prototypes 밖 import·KeyboardEvent)는 153-B/안티그래비티 153-C 몫 — 153-A 파일만의 오류 0 실측됨.

# ⑤ 병합 직전 재확인(스냅샷 갱신)
gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 60 \
  --json number,title,isDraft,mergeable,headRefOid,files | jq -r '.[] | "\(.number)\t\(.mergeable)\t\(.files|length)\t\(.headRefOid[0:10])\t\(.title)"'
git merge-tree --write-tree --name-only origin/source origin/<branch>   # 겹치는 쌍만

# ⑥ 최종 게이트 통과 + 사용자 운영 배포 승인 후에만
git checkout source && git merge --no-ff --no-edit integ/153-155 -m "release: PR #252~#276 + 153-A~155-A 통합 (2026-12-26)"
git push origin source     # ← 운영 배포 트리거(deploy-pages.yml) · 승인 전 금지
```

---

## 5. 실측 시뮬레이션 결과 (detached 통합 트리 · 153-A 병합 포함)

`tmp/153a-stack-sim` 워크트리에서 §3 순서대로 #268~#272(18건) + 153-A 를 실제 `--no-ff` 병합해 측정했다.

| 검증 | 결과 |
|---|---|
| 병합 충돌 | #275 단계 `tests/113a/test_113a_migration_map.py` 1건(theirs=#275) · 153-A 단계 7파일(§2.2, theirs=153-A) — **그 외 0** |
| `build.py --clean` | ✅ exit 0 · HTML 162 · `[build] 안내: 예약 허브 ananta 등록 보류 — source HTML: 공통 크롬…외 8건` (뮤즈 153-B 계약 보강 대기 = 정상) |
| `check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `run_js_tests.py` | ✅ 모든 스크립트 동작 확인 |
| `pytest tests/153a/ tests/149a/ tests/122a/ tests/147a/` | ✅ 153a(런북 포함) · 149a 64 · 122a 66 · 147a Node 하네스 25/26 (아래 1건 알려진 차이) |
| `pytest tests/151a/ tests/152a/ tests/144a/ tests/146a/ tests/150a/` | ✅ 242 passed · 75 subtests |
| `pytest tests/113a/` (통합 스택) | ⚠ **5건 차이** — 아래 §6 |

---

## 6. 알려진 통합 스택 차이 (153-A 범위 밖 · 선행 PR 산출물 · 통합 게이트에서 처리)

153-A 단독 브랜치에서는 재현되지 않고(113-A 141 passed), **선행 PR 들이 `source` 기준 스냅샷을 바꿔 놓아** 통합 스택에서만 보이는 차이다. 153-A 는 #275 SQL 허용 규칙·localStorage 85·i18n 743 까지만 고정했으므로, 최종 통합 게이트에서 아래를 재스냅샷하거나 각 PR 후속으로 처리한다.

| # | 113-A 체크 | 통합 스택 실측 | 원인 PR |
|---:|---|---|---|
| 1 | `113A-MISSIONS` JSON == 실측 | `data/game-data/silver-palace/missions.json` `top_level_keys` 가 `['verified_at','checked_at','sources','status','note','rows']` 로 바뀜(행 52·13필드 유지) | #268 (140-D) |
| 2 | supabase/postgres 참조 1건 | **6건** — `scripts/run_zero_result_curation_pipeline.py`·`lfg_ops_maintenance.py`·`verify_nextjs_migration_ready.py`·`lfg_safety_and_cleanup.py`·`ugc_moderation_guard.py`·`search_pii_guard.py` | #260·#273·#271·#265·#262 |
| 3 | 허브 14 | **15** — `site/extra/ananta/index.html` 추가 | #266 (뮤즈) |
| 4 | localStorage 키 리터럴 85 | **87** — `nexa:home-banner-dismiss:v1`(site/static/js/nexa-132b.js) · `nexa:patch-banner:lol:`(site/extra/lol/index.html) | #268 · #266 |
| 5 | fetch 는 검색 색인 1개뿐 | **2** — `site/static/js/nexa-132b.js` 가 1개 추가 | #268 |

추가로, 통합 스택에서 **tests/147a 1건**이 153-A 의 i18n 키 추가로 기대값이 낡는다:
- `tests/147a/test_147a_ananta_and_api6.py:168` — `self.assertIn("hub.ananta.card", joined)` 는 "i18n 키 없음"을 전제한 단언이다. 153-A 가 `hub.ananta.card`·`hub.ananta.desc` 를 채웠으므로 이 줄을 제거(또는 `assertNotIn`)하면 26/26 통과한다(나머지 25개는 통과, Node 하네스 포함).

그 외 확인:
- `scripts/build.py` 의 `extra_app_contract_missing("ananta")` 는 153-A 기준 **i18n 조건이 이미 충족**되고, 남은 조건은 뮤즈 `site/extra/ananta/index.html` 계약(공통 크롬·SEO·`#tab-` 앵커 — 153-B)과 `data/apps.json pending_apps.ananta`(#276) 이다. 153-B 병합 후 빌드 로그가 `예약 허브 ananta 편입됨 — EXTRA_APPS` 로 바뀌면 HTML 162→163+ 로 늘어 113-A `HTML 162` 스냅샷도 함께 갱신해야 한다.
- `dist/` 추적 해제(#270 계획)와 `verify_full_release_gate.py`(155-A #279)는 이 runbook 범위 밖이다.
- 153차 병렬 PR `#277`(154-A 빌드 복사·오버레이 50KB)·`#279`(155-A 최종 게이트)·`#278`(153~155-C E2E)은 이 25건 순서에 넣지 않는다.

---

## 7. 롤백

```bash
# 통합 브랜치에서 병합 직전으로 되돌리기
git reset --hard ORIG_HEAD
# 이미 커밋한 병합 1건만 되돌리기(병합 커밋)
git revert -m 1 <merge_commit_sha>
# source 에 올라갔다면(운영 배포 트리거 — 즉시 사용자 보고)
git revert -m 1 <source_merge_sha> && git push origin source
```

- 운영 배포는 `source` push + `deploy-pages.yml` 성공 후에만 반영된다. 실패 시 `git revert` 로 되돌리고 보류한다.
- 브랜치·PR 은 삭제하지 않는다(Draft 본문에 포함 관계를 남긴다). `gh pr close` 는 §1.1 의 7건에만.

---

## 8. 153-A 산출물

| 구분 | 경로 |
|---|---|
| 회귀 3종 수리 | `tests/149a/test_149a_nextjs_backend.py` · `tests/113a/test_113a_migration_map.py` · `tests/122a/test_122a_rls_and_5_reports.py` |
| 스냅샷 동반 갱신 | `docs/113a-pr195-196-and-migration-map.md` · `tests/119a/test_119a_data_cms_supabase.py` · `tests/120a/test_120a_cms_ananta_and_retention.py` |
| ANANTA i18n | `data/i18n.json` (`hub.ananta.card`·`hub.ananta.desc` 3언어 · 741→743키) |
| Auth 실배선 | `nextjs-app/src/lib/auth-adapter.ts` · `nextjs-app/src/lib/supabase-auth.ts` · `nextjs-app/src/lib/env.ts` · `nextjs-app/.env.example` · `docs/149a-nextjs-app-backend.md` |
| 매너 투표 API | `nextjs-app/src/lib/lfg-manner.ts` · `nextjs-app/src/app/api/lfg/[id]/manner/route.ts` · `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` |
| 오버레이 웹훅 API | `nextjs-app/src/lib/overlay-webhook.ts` · `nextjs-app/src/app/api/overlay/v1/webhook/route.ts` · `overlay-app/api/webhook-delta-spec.json` |
| 선행 최소 기반(#271·#275·#265·#273·#276) | `nextjs-app/` 코어(149-A) · 001·003·005 SQL · `lfg/safety.ts` · `supabase/service.ts` · `/api/lfg`·`/api/lfg/[id]/report` |
| 테스트 | `tests/153a/test_153a_ananta_auth_manner_webhook.py` |
| 이 문서 | `docs/153a-final-merge-runbook.md` |

**153-A 무수정**: `scripts/build.py`·`scripts/check_build.py`·`scripts/build_overlay_bundle.py`·`data/meta-snapshots/lol-2026-12-26.json`(154-A) · `scripts/verify_full_release_gate.py`·`docs/155a-*`(155-A) · `site/**` · `nextjs-app/src/components/**`·`**/page.tsx`·`layout.tsx`·`globals.css`·`overlay-app/ui/**`(뮤즈) · `CHANGELOG.md`·`HANDOFF.md` · `dist/**`(빌드 후 HEAD 복원).
