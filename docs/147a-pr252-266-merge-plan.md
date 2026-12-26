# 147-A — 열린 Draft PR `#252`~`#271`(+신규 `#272`~`#275`) 중복 정리 · 안전 `--no-ff` 병합 시퀀스

> 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 15:50 KST 통합 배포본)
> 작업 브랜치: `feat/147a-148a-ananta-and-api6` · **스냅샷 2026-12-26 18:40 KST**
> **이 문서는 계획만 확정한다 — 병합·`gh pr close`·브랜치 삭제·운영 배포는 하지 않았다(사용자 승인 대기).**
> (**병합·배포 없음** · 이 PR 은 계획 문서·가드·API 코드만 낸다.)
> 함께 본 문서: `docs/147a-ananta-extra-app-and-api-guards.md` (ANANTA 예약 등록 가드·API 3종) · `docs/148a-dist-gitignore-and-pr-merge-plan.md` (#252~#267 1차 정리 + `dist/` 추적 해제)

---

## 1. 스냅샷 — 열린 Draft PR (전부 base `source`, 전부 **Draft · MERGEABLE**)

### 1.1 `#252`~`#271` (지시서 지정 범위 · 20건)

| PR | 작업 | 파일 | 헤드 | 중복 관계 / 비고 |
|---:|---|---:|---|---|
| #252 | 135-A 0건 검색어 큐레이션 v2 · 쿠폰/패치 배너 자동화 | 39 | `64d71c68d6` | **#256 에 포함(자체 변경 9파일 전부)** → close 후보 |
| #253 | 134-A 3대 허브 스키마 · 외부 링크 감사 | 35 | `170ad61b50` | **#256 에 포함(자체 변경 5파일 전부)** → close 후보 |
| #254 | 140-B 실측 결함 소탕(CLS·AA·3초 컷·배너 배선) | 9 | `b7baba9c72` | **#268 에 포함(9/9)** → close 후보 |
| #255 | 141~144-B 게이트 뒤 프로토타입(Next 껍데기·og/제보·팁·LFG) | 14 | `ed64738b7e` | **#266 에 14/14 바이트 동일 포함** → close 후보 |
| #256 | 140-A 3대 허브 스키마 통일 · LoL 최신화 · 배너 빌드 · 이관 게이트 | 41 | `b4259dc730` | **#268 에 포함(41/41)** · #252·#253 포함 → close 후보 |
| #257 | 141-C 정적 v1 Freeze 5대 패키지 | 5 | `fbabd9c829` | 독립(QA) |
| #258 | 142~146-C v2·UGC·LFG·오버레이 검증 스위트 | 10 | `2ba0a6be13` | 독립(QA) |
| #259 | 145-B·146-B 파티/프로필·오버레이 프로토타입 | 11 | `646b65f403` | **#266 에 11/11 포함**(`tests/145b/test_145b.py` 만 #266 최신본) · **#266 과 텍스트 충돌** → close 후보 |
| #260 | 142-A SEO 색인 점검 · 큐레이션 런북 · 에버그린 FAQ 초안 | 5 | `1aec9c9cd6` | 독립 |
| #261 | 141-A Next.js·Supabase·Sheets 이관 1단계 팩 | 22 | `505c2d4560` | 독립(`packages/nexa-next-migration/`) |
| #262 | 143-A KPI 게이트 판정기 · 한줄 팁 UGC 스키마 · 방어 모듈 | 5 | `ffae22dc95` | 독립 · `supabase/migrations/143a_ugc_tips.sql` |
| #263 | 140-C 정적 v1 Freeze E2E (NO-GO 보고) | 2 | `5031a687a1` | **#268 에 2/2 바이트 동일 포함** → close 후보 |
| #264 | 146-A 경량 오버레이 API(<50KB·ETag 304) · 패치 델타 스펙 | 9 | `768c15235c` | 독립 · `nextjs-app/src/app/api/overlay/` |
| #265 | 144-A LFG·프로필 스키마 · API · 안전장치 | 9 | `8bdc3174f6` | 독립 · `nextjs-app/src/lib/supabase/service.ts` 제공 |
| #266 | 141~146-B 세부계획 통합(**#255·#259 대체**) | 73 | `bfc36bffb5` | **#255·#259 대체** · `site/extra/ananta/index.html`(ANANTA 미니멀 허브) 포함 |
| #267 | 147~150-C Freeze 재검증 · 도구/서브허브/Next E2E | 7 | `3fe8adce20` | 독립(QA) |
| #268 | 140-D 140-C 차단 3건(B-1·B-2·B-3) 수리 — 정적 v1 최종 GO | 53 | `a43313b0a6` | **#254·#256·#263(+#252·#253)을 스택으로 포함한 최종본** |
| #269 | 150-A 런칭 런북 · 시트 템플릿 · Feature Flag(`ugc_enabled_games`) | 4 | `9eae3d17c2` | 독립 · `nextjs-app/src/lib/feature-flags.ts` 제공 |
| #270 | 148-A 멀티게임 데이터 검증 · dist 전환 가드 · 병합 계획 | 11 | `41eb58c1bf` | 독립 · `tests/113a`(localStorage 79→85) 편집 |
| #271 | 149-A 단일 `nextjs-app/` 백엔드 코어 · API · SEO · 001 SQL | 19 | `6d889e3864` | 독립 · `tests/113a`(SQL 4개) 편집 · **#275 와 텍스트 충돌** |

### 1.2 신규 — 스냅샷 직전에 열린 Draft PR 4건 (`#272`~`#275`) · 범위 밖이지만 충돌 여부 확인함

| PR | 작업 | 파일 | 헤드 | 비고 |
|---:|---|---:|---|---|
| #272 | 151~152-C Auth·프로필·UGC 보안 E2E · LFG/오버레이 벤치마크 | 4 | `7a744eaf05` | 독립(QA·문서) — 파일 교집합 0 |
| #273 | 152-A LFG Realtime · 매너 점수 · pg_cron · Tauri v2 오버레이 | 13 | `ecb8dab247` | 독립 · `nextjs-app/supabase/migrations/004_…sql` |
| #274 | 149-A 패치 변동 델타 엔진 · LoL 빌드 · 실버 로드맵 · 아크 비교 | 10 | `6e1560744e` | 독립 · `scripts/compute_meta_deltas.py` |
| #275 | 150-A/151-A 운영 분석 SQL · SEO 점검기 · Auth JWT · 크로스 프로필 · Flag CLI | 9 | `ded66edcac` | **#271 과 `tests/113a` 충돌** · `nextjs-app/src/lib/supabase-auth.ts` |

이 PR(147-A/148-A 보강, #276 · `feat/147a-148a-ananta-and-api6`)이 추가하는 파일:
`scripts/build.py` · `scripts/check_build.py` · `data/apps.json`(pending_apps) ·
`nextjs-app/src/lib/{auth-adapter,ugc-guard,ugc-api}.ts` ·
`nextjs-app/src/app/api/{reports/route.ts, tips/route.ts, tips/[id]/helpful/route.ts}` ·
`docs/147a-pr252-266-merge-plan.md` · `docs/147a-ananta-extra-app-and-api-guards.md` · `tests/147a/test_147a_ananta_and_api6.py`.

---

## 2. 중복 정리 결론

### 2.1 그룹 A — 140 계열: #252·#253 → #256 → #268 (최종본은 **#268**)

근거(파일·내용 실측):
- #252 의 자체 변경 9파일(merge-base `930bd9cf` 기준)은 **9/9 모두 #256 에 있다** — 5파일 바이트 동일, 4파일(`data/generated/home-alerts-banner.json`·`docs/135a-…`·`reports/135a-alert-banners-…`·`tests/135a/test_135a_…`)은 #256(140-A)·#268(140-D)이 이어서 갱신한 최신본.
- #253 의 자체 변경 5파일도 **5/5 모두 #256 에 있다**(#256 이 140-A 스키마 감사에 맞춰 갱신).
- #254 ⊂ #268(9/9 — 6파일 동일, `site/extra/{lol,my}`·`site/static/js/nexa-132b.js` 3파일은 140-D 수리본), #256 ⊂ #268(41/41 — 37 동일, 배너 JSON·`docs/135a`·`build_alert_banners.py`·`site/extra/lol` 4파일 140-D 갱신), #263 ⊂ #268(2/2 동일).
- #268 본문이 스택을 명시: `#254(140-B) → #256(140-A, #252·#253 포함) → #263` + 140-D 수리.
- `git merge-tree --write-tree` 쌍별 검사: #254×#268 · #256×#268 · #263×#268 · #254×#256 모두 **충돌 0**.

→ **#268 만 병합하고 #252·#253·#254·#256·#263 는 close.** (#263 의 NO-GO 보고서 `docs/140c-static-freeze-go-report.md` 는 #268 안의 갱신본이 최종.)

### 2.2 그룹 B — 141~146-B: #255·#259 → #266

- #255 자체 변경 14/14 가 #266 에 **바이트 동일** — 대체 확정.
- #259 자체 변경 11/11 이 #266 에 있다 — 10파일 바이트 동일, `tests/145b/test_145b.py` 만 #266 최신본(“운영 경로 이관 후 `site/` 부재 단언 제거”).
- **#259 와 #266 을 둘 다 병합하면 `tests/145b/test_145b.py` 에 add/add 충돌** (`git merge-tree`: CONFLICT) → #259 를 먼저/나중에 병합하지 말고 **close** 한다.

### 2.3 독립 PR — 중복 없음

`#257` `#258` `#260` `#261` `#262` `#264` `#265` `#267` `#268` `#269` `#270` `#271` `#272` `#273` `#274` `#275` + 이 PR.

중복 정리 대상(close 후보) 총 **7건**: `#252` `#253` `#254` `#255` `#256` `#259` `#263`.

### 2.4 중복 정리 명령 (실행 안 함 · 승인 후)

```bash
REPO=GoldMir-95/goldmir-95.github.io
# 그룹 A — PR #268(140-D)이 전부 포함
gh pr close 252 -R "$REPO" --comment "PR #256(140-A) → PR #268(140-D)에 포함됨(9/9). 중복 정리로 종료."
gh pr close 253 -R "$REPO" --comment "PR #256(140-A) → PR #268(140-D)에 포함됨(5/5). 중복 정리로 종료."
gh pr close 254 -R "$REPO" --comment "PR #268(140-D)에 포함됨(9/9). 중복 정리로 종료."
gh pr close 256 -R "$REPO" --comment "PR #268(140-D)에 포함됨(41/41 · #252·#253 포함). 중복 정리로 종료."
gh pr close 263 -R "$REPO" --comment "PR #268(140-D)에 포함됨(2/2). 중복 정리로 종료."
# 그룹 B — PR #266(141~146-B 통합)이 대체
gh pr close 255 -R "$REPO" --comment "PR #266(141~146-B 통합)에 14/14 동일 포함. 중복 정리로 종료."
gh pr close 259 -R "$REPO" --comment "PR #266(141~146-B 통합)에 11/11 포함(테스트 최신본 포함). #266 과 충돌하므로 병합하지 않고 종료."
```

---

## 3. 상호 충돌 검사 (`git merge-tree --write-tree`, 기준 `source 7fa6f398` · git 2.47.3)

- 대상: 스냅샷의 열린 PR 20건(#252~#271) + 신규 4건(#272~#275) = 24개. 파일이 겹치는 쌍은 **19쌍**, 그중 텍스트 충돌은 **2쌍**뿐이다.

| 쌍 | 결과 | 파일 | 해소 |
|---|---|---|---|
| **#259 × #266** | ❌ CONFLICT (add/add) | `tests/145b/test_145b.py` | #259 를 close 하면 발생하지 않음(§2.2) |
| **#271 × #275** | ❌ CONFLICT (content) | `tests/113a/test_113a_migration_map.py` | `#275` 의 **SQL 허용 규칙**을 최종본으로 채택(아래) |
| #252 × #253 · #254 · #256 · #268 · #266 | ✅ clean | 겹침 있음 | — |
| #253 × #254 · #256 · #268 · #266 | ✅ clean | 겹침 있음 | — |
| #254 × #256 · #268 | ✅ clean | — | — |
| #255 × #266 · #259 × #266(위 제외) | ✅ clean | — | — |
| #256 × #268 · #263 × #268 · #266 × #268 | ✅ clean | `site/extra/codes/index.html`(#266×#268) 등 | 병합 후 두 변경(badge 역설 수정 + CLS 예방)이 모두 남았는지 확인 |
| #270 × #271 · #270 × #275 | ✅ clean | `tests/113a` | 아래 의미 충돌 주의 |
| #272~#275 (그 외) | ✅ clean 또는 교집합 0 | — | — |

### 3.1 의미(내용) 충돌 주의 — `tests/113a/test_113a_migration_map.py` 3중 편집

| PR | 이 파일에 하는 일 |
|---|---|
| #270 (148-A) | localStorage 키 리터럴 79 → **85** (`nexa-132b.js` 6키) · `*.sql` 기대는 3 |
| #271 (149-A) | `*.sql` 기대 3 → **4** (`nextjs-app/…/001_init_production.sql` 추가) |
| #275 (151-A) | `*.sql` 규칙을 **“정본 3개 + `nextjs-app/supabase/`·`supabase/migrations/` 신규 허용”** 으로 교체(005·`analytics_daily_ops.sql` 포함 조건) |

- 텍스트로는 #270×#275·#270×#271 은 clean 이지만(다른 줄), #271×#275 는 **같은 줄 충돌**.
- 병합 후 실제 저장소의 `*.sql`: 정본 3 + #262 `supabase/migrations/143a_ugc_tips.sql` + #271 `nextjs-app/supabase/migrations/001_init_production.sql` + #265 `…/003_lfg_and_profiles.sql` + #273 `…/004_lfg_realtime_and_manner.sql` + #275 `nextjs-app/supabase/analytics_daily_ops.sql`·`…/005_gamer_identity_cards.sql` = **9개**. #271 의 “정확히 4개” 규칙은 통합 상태에서 **틀린다** → **#275 의 허용 규칙이 통합 최종본**이다(#275 단독 조건: `analytics_daily_ops.sql`·`005` 가 있고 extra 가 모두 해당 접두사 — 병합 스택에서 충족).
- 병합 순서: **#275 를 먼저 병합**(또는 #271 뒤 충돌 해소 시 #275 쪽 선택) → 그 다음 #270(localStorage 85) → 순서와 무관하게 최종본은 `SQL 허용 규칙 + localStorage 85`.

### 3.2 이 PR(147-A/148-A)의 충돌 여부

`scripts/build.py`·`scripts/check_build.py`·`data/apps.json` 에 손을 댄 다른 PR 은 #252·#253·#256·#268(#256/#268 계열)과 #268(`data/apps.json`). 이 PR(#276)의 편집 위치(예약 허브 블록 `load_json` 뒤 · `Site.__init__` apps_meta · `hub_tool_href` · `build_game_shortcuts` · `main()` 안내 / check_build 바로가기 루프 / apps.json 최상위 `pending_apps`)는 #268 의 편집 위치(상단 배너 가드 · `Guide.__init__` · `guide_game_label` · `build_generated_data` · `apps.json` lol `updated`)와 겹치지 않는다. `git merge-tree --write-tree` 로 **이 PR × 열린 PR 24건(#252~#275) 전부 충돌 0** 을 확인했다(겹치는 4건: #252·#253·#256·#268 의 `scripts/build.py`·`scripts/check_build.py`(+#256/#268 `data/apps.json`) — 전부 clean). 병합 스택(#271·#269·#265·#264·#266·#262 + 이 PR)에서 `build.py --clean` · `check_build.py` **오류 0** · `run_js_tests.py` 통과도 실측했다. 병합 순서는 **#268 뒤에** 둔다(#268 의 `apps.json` 수정 뒤에도 `pending_apps` 는 손대지 않는 영역).

---

## 4. 안전 `--no-ff` 병합 시퀀스 (사용자 명시 승인 후에만)

원칙
- **`--no-ff` 병합 커밋만** — GitHub 의 **Create a merge commit**(“Merge pull request”) 또는 아래 git 명령. squash·rebase 금지(헤드 SHA·검증 이력 보존).
- 각 단계 직후: `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py`, 관련 `pytest` 를 실행하고 이상 없을 때만 다음 단계로.
- `source` push 는 곧 운영 배포 트리거(`deploy-pages.yml`)다 → **마지막 통합 게이트 통과 + 사용자 배포 승인 시에만** `source` 로 간다. 단계별 병합은 통합 브랜치(`integ/147-152`)에서 먼저 모으고, 검증 뒤 `source` 로 `--no-ff` 하는 방법을 권장한다.
- 병합 직전 매번 재확인: `gh pr list --state open --json number,headRefOid,mergeable,files` · `git merge-tree --write-tree <source> <branch>`.

### 4.1 권장 순서

| 단계 | 병합 대상 | 브랜치(참고) | 이유 / 의존 | 단계 후 확인 |
|---:|---|---|---|---|
| 0 | — | — | 중복 close 7건(§2.4) — **병합 전에** 닫아야 #259×#266 충돌이 생기지 않는다 | `gh pr list --state open` 에 #252·253·254·255·256·259·263 없음 |
| 1 | **#268** (140-D) | `fix/140d-freeze-blockers-go` | 140 계열 최종본(#254·#256·#263·#252·#253 포함) · 정적 v1 GO | build·check·js ✅ · `pytest tests/140d tests/140a tests/140b tests/140c` |
| 2 | **#266** (141~146-B) | `feat/141-146b-detailed-plan` | site 허브 3종·`site/extra/ananta`·`nextjs-app/` UI·`overlay-app/ui/`. #268 과 clean(#3.1) | build·check·js ✅ · `pytest tests/141b tests/142b~146b` (선행: §6.1 의 #266 `next build` 이슈는 이 단계에선 CI 무관) |
| 3 | **#271** (149-A) | `feat/149a-nextjs-app-backend-core` | `nextjs-app/` 백엔드 코어(env/types/sheets/search/analytics·`/api/health`·`/api/events/search`·001 SQL) — 아래 nextjs-app PR 의 기반 | `nextjs-app`: `tsc --noEmit`(이 PR 기준 0 오류) · `pytest tests/149a` |
| 4 | **#269** (150-A) | `feat/150a-launch-runbook-and-flags` | `feature-flags.ts` — 이 PR 의 `/api/tips` 가 import | `pytest tests/150a` |
| 5 | **#262** (143-A) | `feat/143a-kpi-evaluator-and-ugc-tips` | `supabase/migrations/143a_ugc_tips.sql`(tips 저장 스키마) · `scripts/ugc_moderation_guard.py` | `pytest tests/143a` |
| 6 | **#265** (144-A) | `feat/144a-lfg-and-profile-schema` | `lib/supabase/service.ts`(이 PR 저장소가 동적 import) · LFG API | `pytest tests/144a` |
| 7 | **#264** (146-A) | `feat/146a-overlay-light-api` | 오버레이 API · $<50$KB/ETag | `pytest tests/146a` |
| 8 | **#275** (151-A) | `feat/151a-ops-auth-profile` | Auth JWT(`supabase-auth.ts`) · 크로스 프로필 · Flag CLI · **113a 충돌은 #275 규칙 채택으로 해소** | `pytest tests/151a` · `tests/113a`(허용 규칙) |
| 9 | **#273** (152-A) | `feat/152a-lfg-realtime-and-tauri-overlay` | 004 SQL · overlay desktop · `scripts/lfg_ops_maintenance.py` | `pytest tests/152a` |
| 10 | **#274** (149-A meta) | `feat/149a-meta-deltas` | `data/lol/`·`data/game-data/silver-palace/`·`data/games/arc-raiders/`·`compute_meta_deltas.py` | `pytest tests/149a_meta` |
| 11 | **#270** (148-A) | `feat/148a-multigame-data-and-dist-prep` | dist 가드·멀티게임 데이터 테스트 · `tests/113a` localStorage 85(#275 최종본 위에 적용) | `pytest tests/148a tests/124a tests/113a` |
| 12 | **#276 (147-A/148-A 보강)** | `feat/147a-148a-ananta-and-api6` | `auth-adapter.ts`·`/api/reports`·`/api/tips`·`/api/tips/[id]/helpful` · ANANTA 예약 등록 가드 · 이 문서 | `pytest tests/147a` · `pytest tests/149a` 재확인 · `next build`(TS 오류 0 이 되는지 — §6.1 해소 후) |
| 13 | 독립 QA·문서 | `#257` `#258` `#260` `#261` `#267` `#272` | 파일 교집합 0 — 아무 때나(권장: 대상 PR 뒤) | 각 `pytest` |
| 14 | **통합 게이트 → `source` → 배포** | `integ/147-152` → `source` | `build.py --clean` · `check_build.py`(0 오류) · `run_js_tests.py` · 전 pytest 관문 · §6 이슈 해소 확인 → **사용자 배포 승인** 후 `source` 에 `--no-ff` → `deploy-pages.yml` | 라이브 스모크 |

### 4.2 명령 예시 (통합 브랜치 경유 · 실행 안 함)

```bash
git checkout source && git pull --ff-only
git checkout -b integ/147-152 source

merge_pr() {  # $1=PR번호, $2=브랜치
  gh pr checkout "$1" -R GoldMir-95/goldmir-95.github.io --detach >/dev/null 2>&1 || true
  git checkout integ/147-152
  git merge --no-ff --no-edit "origin/$2" -m "merge: PR #$1 ($2) → integ/147-152"
  python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py || exit 1
}
# 0) 중복 close (§2.4) 후:
merge_pr 268 fix/140d-freeze-blockers-go
merge_pr 266 feat/141-146b-detailed-plan
merge_pr 271 feat/149a-nextjs-app-backend-core
merge_pr 269 feat/150a-launch-runbook-and-flags
merge_pr 262 feat/143a-kpi-evaluator-and-ugc-tips
merge_pr 265 feat/144a-lfg-and-profile-schema
merge_pr 264 feat/146a-overlay-light-api
merge_pr 275 feat/151a-ops-auth-profile          # tests/113a 충돌 → #275 규칙 채택
merge_pr 273 feat/152a-lfg-realtime-and-tauri-overlay
merge_pr 274 feat/149a-meta-deltas
merge_pr 270 feat/148a-multigame-data-and-dist-prep
merge_pr 276 feat/147a-148a-ananta-and-api6
# 13) 독립 QA·문서 PR 들 … 각 pytest 확인
# 14) 최종 게이트 후 사용자 배포 승인 → source 로 --no-ff
git checkout source && git merge --no-ff --no-edit integ/147-152 -m "release: PR #252~#275 통합(147~152차) …"
git push origin source   # ← 운영 배포 트리거 · 승인 후에만
```

> 충돌 해소 시 `tests/113a/test_113a_migration_map.py` 는 **#275 쪽 SQL 허용 규칙 + #270 쪽 localStorage 85** 를 합친 최종본을 쓴다(어느 한쪽을 통째로 고르면 다른 쪽 스냅샷이 틀어진다).

---

## 5. PR 설명·브랜치 정리

- close 하는 PR 의 브랜치는 GitHub 자동 삭제 옵션에 맡기거나 수동 삭제(내용은 #268·#266 에 있어 잃는 것이 없다 — #253·#252 의 4파일 갱신분은 #256 에서 이어짐).
- 병합 완료 PR 은 본문에 “포함: #252 #253 …” 링크를 남긴다.
- 유지 PR(`#269`·`#270`·`#271`·`#275` 등)은 병합 후에도 후속 151-B/148-B 작업의 참조로 남긴다.

---

## 6. 알려진 통합 이슈 — 병합 전에 알아둘 것 (실측 근거)

병합 스택 시뮬레이션(`source 7fa6f398` + #271 + #269 + #265 + #264 + #266 + #262 + 이 PR)에서 실측했다.

1. **#266 의 `next build` 실패(뮤즈 코드)** — `tsc --noEmit` 오류
   - `src/app/layout.tsx`: `import … from "../../../prototypes/nextjs-shell/theme-tokens"` · `…/lib/og-meta` — `nextjs-app/` 밖 경로라 Turbopack 이 “outside the workspace root” 로 거부(같은 패턴: `src/app/_og.tsx`·`page.tsx`·`not-found.tsx`·`lol/page.tsx`·`tft/page.tsx`·`guide/[slug]/page.tsx`).
   - `src/app/silver-palace/missions/[slug]/page.tsx`: `../../../../../prototypes/nextjs-shell/lib/og-meta` — 상대 경로가 한 단계 모자라 `nextjs-app/prototypes/...` 를 본다.
   - `src/components/LfgBoardClient.tsx`: `document.addEventListener("keydown", (e: React.KeyboardEvent) => …)` 타입 오류(TS2769) 2건.
   - `../prototypes/nextjs-shell/components/*.tsx` 가 tsconfig `include` 에 걸려 `react` 타입 해석 실패(TS2307/TS2875).
   → 148-B 배선/통합 정리 때 ① `og-meta`·`theme-tokens` 를 `nextjs-app/src/lib/` 로 이관(우리 `auth-adapter.ts` 처럼 relative import), ② `KeyboardEvent` 를 DOM 타입으로 수정. 이 PR 은 뮤즈 소유 파일을 수정하지 않는다.
2. **149-A 테스트의 전제와 #266 의 충돌** — `tests/149a/test_149a_nextjs_backend.py`
   - `test_forbidden_muse_owned_files_absent`(#266 이 `nextjs-app/src/components/**`·`**/page.tsx`·`layout.tsx`·`globals.css` 추가 → 실패),
   - `test_internal_imports_resolve_to_existing_exports`(`layout.tsx → ./_shell` 을 `.ts` 만 찾아 실패 — `.tsx` 확장자 미지원).
   → #266 병합 후 149-A 테스트의 소유권 전제를 “뮤즈 경로 허용, import 해석은 `.tsx` 포함”으로 갱신해야 한다(별도 PR).
3. **`tests/113a` 3중 편집** — §3.1. 최종본은 #275 규칙 + #270 localStorage 85.
4. **ANANTA `EXTRA_APPS`** — #266 의 `site/extra/ananta/index.html`(39줄)은 공통 크롬·SEO 계약 미충족이라 **자동 편입되지 않는다**(이 PR 의 가드). 편입 조건 6가지는 `docs/147a-ananta-extra-app-and-api-guards.md` §1.4 — 그중 하나가 `data/i18n.json hub.ananta.card`(또는 `.desc`) 3언어 키다. 편입 전까지 `/ananta/` 는 registry 짧은 주소 그대로이고 `/ko/ananta/` 가 본편이다.
5. **150-A Feature Flag 는 기본 닫힘** — `getFeatureGateStatus(game, {feature:"tips"})` 는 `ugc_enabled_games` + KPI PASS(`kpiByGame`) 를 둘 다 요구한다. 실측 KPI 0 이라 이 PR 의 `/api/tips` 는 151-A Flag CLI/운영 연결 전까지 **403** 이 정상 동작이다.
6. **#275(151-A) 세션과 이 PR(147-A) `auth-adapter` 의 관계** — #275 의 `supabase-auth.ts` 는 `x-nexa-handle` 을 어디서도 신뢰하지 않는다(`LEGACY_HANDLE_HEADER_TRUSTED = false`). 이 PR 의 `auth-adapter` 는 지시서(148-A)대로 **`NODE_ENV !== "production"` 에서만** dev 헤더를 허용하고 운영은 JWT 검증기만 신뢰한다. 병합 후 `setSessionVerifier(async (token) => …getSupabaseAuthSession…)` 한 줄로 151-A 검증기와 이어 “운영=JWT 전용”으로 통일한다(운영 동작은 이미 동일: dev 헤더 무시·fail closed).
7. **#268 × #266 이 함께 고치는 `site/extra/codes/index.html`** — 텍스트 충돌은 없지만 두 변경(141-B 배지 역설 수정 + 140-D B-3 CLS 예방)이 모두 남았는지 병합 후 `pytest tests/140d tests/141b` 로 확인.
8. **#270 의 `git rm --cached dist` 등은 아직 미실행** — `dist/` 추적 해제는 별도 `chore/dist-untrack` PR(사용자 승인), 이 시퀀스 범위 밖(`docs/148a-dist-gitignore-and-pr-merge-plan.md` §2).

---

## 7. 재확인 방법 · 한계

- 스냅샷 수치(파일 수·헤드 SHA·충돌 쌍)는 **2026-12-26 18:40 KST** 기준이다. 새 PR·커밋이 붙으면 달라진다 — 병합 직전에 다시:
  ```bash
  gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 60 \
    --json number,title,isDraft,mergeable,headRefOid,files | jq -r '.[] | "\(.number)\t\(.mergeable)\t\(.files|length)\t\(.headRefOid[0:10])\t\(.title)"'
  git merge-tree --write-tree --name-only origin/<a> origin/<b>   # 겹치는 쌍만
  ```
- 이 문서 작업에서 **수행하지 않은 것**: 병합·`source` push·`gh pr close`·브랜치 삭제·운영 배포·뮤즈 소유 `site/**`/`nextjs-app/src/components/**` 수정·`dist/**` 커밋.
- 병합 스택 `next build` 는 #266 코드의 TS 오류(§6.1) 때문에 `typescript.ignoreBuildErrors` 를 켜고 라우트 등록까지만 확인했다(그 상태에서 `/api/reports`·`/api/tips`·`/api/tips/[id]/helpful` 라우트가 정상 등록되고 `next start` 스모크 403/422/202/401 확인). TS 오류 0 상태의 정식 `next build` 는 §6.1 해소 후 통합 단계에서 재확인한다.
