# 184-A — 실서비스 1단계 런칭 최소 병합 리스트 (실측 열린 PR 101건 → 병합 11 · 선행/참조 5 · close 85)

> **실측 시각**: 2026-12-27 23:12 KST · **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`) — 169-A(#306) 이래 변경 없음.
> **실측 명령**: `gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 200` → **101건** (`#69`~`#332`) · GraphQL `pullRequests(states: OPEN).totalCount` = **101**.
> (`--limit 100` 로 부르면 100건만 와서 가장 오래된 `#69` 가 빠진다 — 그래서 `--limit 200` 으로 전수 실측했다.)
> **원칙**: 이 문서는 **명령·순서만 확정**한다. `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 **하나도 실행하지 않았다.** 아래 모든 명령은 **운영자 명시 승인 후에만** 실행한다. `source` 로의 push(병합)는 곧 `deploy-pages.yml` 운영 배포다. **Draft PR 유지 · 무단 병합/배포/close 금지.**
> **스냅샷**: `tests/184a/snapshot_184a.json` — 101건 번호·head SHA·mergeable·분류 · 최소 11건·선행 5건 변경 파일 목록.
> ⚠ **`#314` 는 실측 중에도 뮤즈가 계속 push 했다**: `4204418`(178~181-B 1/7) → `2bbf4287`(2/7, 23:09 KST). 표의 head SHA 는 23:12 KST 실측이며, **병합 직전 `gh pr view <n> --json headRefOid` 로 반드시 다시 확인**한다. (최소 11건 병합은 1/7·2/7 양쪽 head 에서 모두 충돌 0 으로 실측됐다.)

---

## 0. 한눈에 — 딱 3묶음 (101건 = 11 + 5 + 85)

| 묶음 | 건수 | PR 번호 | 할 일 |
|---|---:|---|---|
| **① 실서비스 1단계 런칭 필수 최소 병합** | **11** | `#314` `#316` `#319` `#321` `#318` `#320` `#324` `#326` `#327` `#328` `#311` | §1 순서 그대로 병합(충돌 0) → §1-3 의 `tests/149a` 007 1줄 패치 → 검증 |
| **② 선행 필수 조건 · 참조 산출물** | **5** | `#331` `#332` `#295` `#299` `#330` | 병합 전 확인/선수정. `#295`+`#299`(ANANTA)만 조건부 선택 병합 |
| **③ close 대상 (중복·누적·구형·보류)** | **85** | A 32 + B 22 + C 1 + D 30 | §3 `gh pr close` 루프 |

**실측 합계 (23:12 KST)**: 열린 PR **101** · Draft 99 · Open 2(`#127`·`#129`) · base `source` 80 · base `integration/026-home-tools` 21 · MERGEABLE·CLEAN 61 · MERGEABLE·UNSTABLE 1(`#129`) · CONFLICTING·DIRTY 39.
검산: **11 + 5 + 85 = 101** (A 32 + B 22 + C 1 + D 30 = 85).

---

## 1. ① 실서비스 1단계 런칭 필수 최소 병합 — 11건 (이 순서 고정 · 충돌 0)

**실측 방법**: `origin/source`(`d6fb7c82`) 임시 스크래치 워크트리에 아래 순서대로 **실제로 `git merge --no-ff`** 하며 단계별 충돌을 기록했다(로컬 전용 · 원격 무변경). 결과 **11/11 성공 · 충돌 0** · 11건 **쌍별 55쌍 `git merge-tree` 충돌 0/55**.

| 순 | PR | head SHA (23:12 KST) | 브랜치 | 변경 | 왜 필수인가 (한 줄) | 직전 단계와 충돌 |
|---:|---|---|---|---|---|---|
| 1 | **`#314`** | `2bbf4287` | `feat/164-169b` | 56파일 | 정적 사이트 최신 UI(164~181-B: 패치 3줄 요약·카운터·빌드업·TOP10) + 데스크톱 CLS 해소(`/lol/@1280` 0.0003 · `/tft/@1280` 0.0114) + `scripts/build.py` 데이터 매니페스트 가드 | 없음 |
| 2 | **`#316`** | `aeb02ccc` | `feat/173a-analytics-dimensions-006` | 7파일 | **006** 마이그레이션(`page_views.device_class` · `search_events.game_slug`) + `route.ts` `game_slug` 안전 저장 | 없음 |
| 3 | **`#319`** | `a3be710f` | `feat/173a-pageview-device-class-and-residuals` | 9파일 | `POST /api/events/pageview` `device_class` 4값 화이트리스트(서버 UA 분류) + 결합 트리 패치 4종 | 없음 |
| 4 | **`#321`** | `008ca0fe` | `feat/175a-unified-search-and-alerts-007` | 6파일 | **`GET /api/search/unified`** (3대 허브 + 도구 15종 통합 초성 검색) + `GET/PUT /api/alerts/preferences` + **007** 마이그레이션 | 없음 |
| 5 | **`#318`** | `99edb771` | `feat/174a-stale-hubs-rich-seo-rollback` | 6파일 | 신선도 오케스트레이터(`scripts/auto_refresh_stale_hubs.py`) · 리치 SEO 감사(`scripts/audit_seo_schema_rich.py`) · 롤백 런북(`docs/174a-supabase-backup-and-rollback.md`) — 179-A 게이트 ③④ | 없음 |
| 6 | **`#320`** | `60f6f765` | `feat/176a-ananta-launch-and-gacha-math` | 5파일 | ANANTA 출시 검증기(`scripts/validate_ananta_launch_ready.py`) · 6대 가챠 계산기 수학 불변식 검증기(`scripts/verify_gacha_calculators_math.py`) — 179-A 게이트 ⑤ | 없음 |
| 7 | **`#324`** | `23774dcb` | `feat/178a-s5-genre-and-freshness` | 3파일 | S5 `VideoGame.genre` 누락 전수 점검기(`scripts/check_s5_videogame_genre.py`) · 실버 팰리스 D-2 신선도 체크리스트 | 없음 |
| 8 | **`#326`** | `ff199a9f` | `feat/179a-prelaunch-preflight-final` | 3파일 | 179-A 런칭 직전 **원샷 프리플라이트 6게이트**(`scripts/prelaunch_preflight_final.py`) | 없음 |
| 9 | **`#327`** | `c8c530dd` | `feat/177a-master-runbook-vfinal-and-72h-playbook` | 5파일 | 최종 마스터 런북 vFinal(`docs/177a-master-merge-runbook-vfinal.md`) · 72시간 플레이북(`docs/177a-launch-72h-playbook.md`) · **`tests/149a` 007 1줄 패치**(`tests/177a/patches/149a_allow_007_alert_subscriptions.patch`) | 없음 |
| 10 | **`#328`** | `55bb9a1e` | `feat/180a-gsc-indexing-and-zero-query-coverage` | 4파일 | GSC·네이버 색인 요청 우선순위 추출기(`scripts/export_gsc_indexing_urls.py`) · 0건 검색어 커버리지 감사 · Day 14 KPI 의사결정 플레이북(`docs/180a-day14-kpi-decision-playbook.md`) | 없음 |
| 11 | **`#311`** | `0f711ede` | `feat/172a-game-scaffolder-and-exec-sql` | 5파일 | **`nextjs-app/supabase/analytics_weekly_executive.sql`** — 14일차 1차 KPI 판정 SQL(가이드 5단계) + `scripts/scaffold_new_game_hub.py` | 없음 |

### 1-1. 왜 이 11개가 "최소"인가 — 그리고 일부러 뺀 것

- **정적 사이트(1단계 핵심 UI)** = `#314` 하나. `#314` 를 빼면 이번 라운드 UI·데스크톱 CLS 해소가 하나도 안 들어간다. `#314` 의 `scripts/build.py` 가드는 `build_data_manifest` 스크립트가 있을 때만 도는 가드라 `#307` 없이도 안전하다(실측: 안내 로그만 출력).
- **Next.js 1단계 API + 001~007 마이그레이션** = `#316`(006) · `#319`(pageview) · `#321`(unified search + alerts + 007). 001·003·004·005·`143a` 는 이미 `source` 에 있다.
- **배포 직전·직후 게이트** = `#326`(6게이트 프리플라이트) · `#318`(게이트 ③④) · `#320`(게이트 ⑤) · `#324`(SEO S5) · `#328`(색인 우선순위) · `#327`(런북·플레이북·149a 패치) · `#311`(주간 KPI SQL).
- **`#330`(182-A)은 ①에 넣지 않았다** — 185-C(`#332`)의 11-PR 그랜드 결합에는 포함돼 있지만 변경 6파일이 전부 문서·패치(`docs/182a-*` · `tests/182a/**`)라 런칭 런타임에 닿지 않는다. 게다가 최소 11건 결합 트리에 `#330` 을 올리면 **`tests/182a` 2건이 FAIL**한다(실측 — `tests/182a/test_182a_rollback_and_ananta_patch.py` 가 `scripts/validate_ananta_launch_ready.py` 부재·source ananta 해시를 전제로 써서 `#320`·`#314` 병합 트리와 어긋남). → **② 참조 산출물**로만 싣는다(§2-4).
- **`#307`(168-A: Next.js 레이트 리밋·보안 헤더·`build_data_manifest.py`)은 ①에 없다** — 병합 순서에 넣으면 `#316` 과 `nextjs-app/src/app/api/events/search/route.ts` 1파일이 충돌한다(수동 2-PR 결합 필요, §2-5 ①). 보안 헤더·레이트 리밋을 꼭 넣고 싶으면 §2-5 ① 의 결합 절차로 **`#307` → `#316`** 순서로 넣는다. 넣지 않으면: `dist/data/manifest.json` 미생성(169-B 운영 상태 카드가 "아직 없음" 표시) · 기존 4개 라우트(events/search·lfg·reports·tips) 레이트 리밋 없음 · `/api/search/unified`(자체 레이트 리밋 내장)와 `/api/events/pageview` 는 영향 없다.
- **`#295`·`#299`(ANANTA)** 는 ② 조건부(§2-3). 1단계 3대 허브(실버 팰리스·LoL·TFT)만으로 오픈해도 되고, ANANTA 를 오늘 같이 열면 ②-3 절차를 따른다(⚠ 최소 11건 위에서 `#295` 는 1파일 충돌 실측).

### 1-2. 결합 트리 실측 결과 (`source d6fb7c82` + ① 11건 · 순서대로)

| 검증 | 결과 |
|---|---|
| 병합 | **11/11 성공 · 충돌 0** (쌍별 55쌍 충돌 0) — `#314` 1/7(`4204418`)·2/7(`2bbf4287`) 양쪽 head 로 재실측 모두 성공 |
| `python3 scripts/build.py --clean` | **exit 0** |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 123개 · HTML 162개) |
| `python3 tests/run_js_tests.py` | **exit 0** (`모든 스크립트 동작 확인`) |
| `tests/149a` 007 1줄 패치 적용 후 pytest | `tests/149a tests/173a tests/175a tests/176a tests/177a tests/178a tests/179a tests/180a tests/174a` → **279 passed · 1 skipped** |
| 추가 pytest | `tests/172a tests/173a_part2` → **61 passed · 2 skipped** |
| 마이그레이션 파일 | `nextjs-app/supabase/migrations/` 에 `001`·`003`·`004`·`005`·`006`·`007` (002 없음) + `supabase/migrations/143a_ugc_tips.sql` — 적용 순서 **001 → 143a → 003 → 004 → 005 → 006 → 007** |
| 새 산출물 | `nextjs-app/supabase/analytics_weekly_executive.sql` · `scripts/export_gsc_indexing_urls.py` · `scripts/audit_zero_query_coverage.py` · `scripts/prelaunch_preflight_final.py` · `scripts/auto_refresh_stale_hubs.py` · `scripts/audit_seo_schema_rich.py` · `scripts/validate_ananta_launch_ready.py` · `scripts/verify_gacha_calculators_math.py` · `scripts/check_s5_videogame_genre.py` |
| 패치 적용 전 | 007 1줄 패치 전에는 `tests/149a` 1 failed · 63 passed / `tests/173a` 1 failed(149a 호환 전파) — **적용 후 0 failed**(실측) |

### 1-3. 복사-붙여넣기 실행 명령 (승인 후 · 이 순서 그대로)

```bash
REPO=GoldMir-95/goldmir-95.github.io

# 0) 기준 확인 — source 가 d6fb7c82... 인지 (다르면 멈추고 이 문서를 다시 본다)
git fetch origin --prune
git log -1 --format='%H %s' origin/source

# 1) 병합 직전 head SHA 재확인 — 표의 8자리와 다르면 그 PR만 gh pr view 로 변경 파일을 먼저 본다
for n in 314 316 319 321 318 320 324 326 327 328 311; do
  gh pr view "$n" -R "$REPO" --json number,mergeable,isDraft,headRefOid \
    --jq '[.number, .mergeable, .isDraft, .headRefOid[0:8]] | @tsv'
done

# 2) ① 최소 병합 11건 — 순서 고정 (Draft → ready → merge · --delete-branch 는 쓰지 않는다)
for n in 314 316 319 321 318 320 324 326 327 328 311; do
  gh pr ready "$n" -R "$REPO"
  gh pr merge "$n" -R "$REPO" --merge
done

# 3) 병합 후 1회 — tests/149a 007 1줄 패치 (PR #327 산출물 · 사각 커밋)
git checkout source && git pull --ff-only
git apply --check tests/177a/patches/149a_allow_007_alert_subscriptions.patch
git apply tests/177a/patches/149a_allow_007_alert_subscriptions.patch
git add tests/149a/test_149a_nextjs_backend.py
git commit -m "test(149a): 007_alert_subscriptions.sql 허용 목록 1줄(175-A)"
git push origin source

# 4) 최종 검증 (source 기준)
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
python3 -m pytest tests/149a tests/173a tests/175a tests/176a tests/177a tests/178a tests/179a tests/180a tests/174a tests/172a tests/173a_part2 -q
ls nextjs-app/supabase/migrations/          # 001 003 004 005 006 007 (002 없음)
ls nextjs-app/supabase/analytics_weekly_executive.sql scripts/export_gsc_indexing_urls.py scripts/prelaunch_preflight_final.py
```

- `gh pr merge` 가 한 번 실패하면(머지 가능 판정 재계산 지연 등) `gh pr view <n> -R "$REPO" --json mergeable,mergeStateStatus` 로 확인한 뒤 **같은 명령을 다시** 실행한다. 순서를 바꾸지 않는다.
- `source` 로 병합되는 순간 `deploy-pages.yml` 이 운영 배포를 시작한다(정적 GitHub Pages). Vercel·Supabase 연결은 **`docs/184a-live-launch-guide.md`** 5단계를 따른다.
- 배포 직후: `python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all --json` (179-A 6게이트) → `docs/177a-launch-72h-playbook.md` 의 T+0h~T+72h 루틴.

---

## 2. ② 선행 필수 조건 · 참조 산출물 — 5건

### ②-1. PR `#331` (184-C) — 모바일 CLS 정밀 귀인 **3파일 5줄** → 뮤즈 184-B/185-B 수정 확인 후 최종 GO

- 실측 출처: `docs/184c-mobile-cls-root-cause.md` · `docs/184c-final-live-go.md` (`#331` head `7acd732e`, `#314 edb460c` 기준 7뷰포트) → 같은 결론을 `#332`(185-C)가 `#314 4204418` 기준 9뷰포트로 재확인.
- **잔여 모바일 CLS 4대 경로의 100% 단일 원인 — JS 3파일 5줄의 상단 사후 `insertBefore`** (최신 `#314` head `2bbf4287` 에도 그대로 남아 있음 · 23:11 KST 확인):

| # | 원인 파일 · 줄 | 현재 코드 | 고칠 것 | 해소 대상 |
|---:|---|---|---|---|
| 1 | `site/static/js/nexa-172b.js:216-217` | `home.insertBefore(section, anchor)` / `home.insertBefore(section, home.firstChild)` | `home.appendChild(section)` | `/ko/@360` `1.0426` · `/ko/@390` `1.0406` |
| 2 | `site/static/js/nexa-164-165b.js:155-156` | `main.insertBefore(wrap, anchor)` / `main.insertBefore(wrap, main.firstChild)` | `main.appendChild(wrap)` | `/lol/@390` `0.7802` · `/tft/@390` `1.1411` · `/silver-palace/@360` `0.6966` |
| 3 | `site/static/js/nexa-175-176b.js:376` | `panel.insertBefore(bar, panel.firstChild)` | `panel.appendChild(bar)` | `/silver-palace/@360` 방어 |
| 보조 | `site/extra/lol/index.html:1675` | `m.insertBefore(d,m.firstChild)` | `m.appendChild(d)` 또는 고정 높이 슬롯 | `/lol/@390` 잔여 |

- **185-C(`#332`) 9뷰포트 5회 실측 (`#314 4204418`)**: PASS 3/9 — `/lol/@1280` `0.0003` · `/tft/@1280` `0.0114` · `/arc-raiders/@768 light` `0.0000` / HOLD 6/9 — `/ko/@360` `1.0426` · `/ko/@390` `1.0406` · `/lol/@390` `0.7802` · `/tft/@390` `1.1411` · `/silver-palace/@360` `0.6966` · `/pokemon/@768 dark` `0.7341`(4회 `0.0596` + 1회 스파이크) · LCP `≤ 796ms` · 오버플로 `0px` · `pageerror 0`.
- **선행 조건**: 뮤즈 184-B/185-B 가 위 3파일을 `appendChild` 로 바꿔 push → 5회 반복 실측에서 **모바일 4대 경로(+`/pokemon/@768`) CLS < 0.05** 확인 → 그때 `100% UNCONDITIONAL GO`. **확인 전에는 최종 GO 선언·유료 실행을 하지 않는다.** (`#314` 자체는 병합 가능 — 데스크톱 CLS 는 이미 PASS.)
- `#331` 은 문서·테스트 3파일뿐 — 병합 불필요(참조). `#332` 도 같다.

### ②-2. PR `#332` (185-C) — 11-PR 그랜드 실측(11/11 CLEAN) · 최종 GO 게이트

- `#332` head `000894c8` · 3파일(`docs/185c-mobile-cls-root-cause.md` · `docs/185c-final-live-go.md` · `tests/185c/test_185c_mobile_cls_attribution.py`).
- 결합 검증 대상 11개: **`#314 4204418` + `#330` + `#316` · `#318`~`#321` · `#324` · `#326` · `#327` · `#328`** → **11/11 CLEAN** · `check_build.py` 123p/162 HTML 0오류·0경고 · `verify_images.py` 0오류·0경고.
  - 우리 ① 최소 11건과의 차이: 185-C 세트는 `#330` 포함·`#311` 제외, ① 은 `#311` 포함·`#330` 제외(§1-1 근거). 두 세트를 합친 12건도 같은 순서로 **충돌 0** 실측.
- 현재 판정: **⏳ HOLD** — 뮤즈 `178~181-B` 잔여 커밋(2/7~7/7)·`185-B` 대기. 내부 개발 라벨(`164-B`·`SSOT`·`검증 PENDING`·`200명/15%`) 공개 허브 가시 DOM **0건** PASS.
- 병합 불필요(보고서 참조).

### ②-3. PR `#295` + `#299` — ANANTA 허브(선택). ⚠ `og:image:alt` 1줄 선수정 필수

- **선행 1줄**: `#295`(`feat/158-159b`, head `bc3350a1`)의 `site/extra/ananta/index.html` 은 `og:title` = `ANANTA(무한대) 허브 | NEXA` 인데 `og:image:alt` = `NEXA ANANTA 허브` → `scripts/check_build.py` 의 071-F(`og:image:alt == og:title`) 오류. `#299`(162-A, `data/apps.json` 의 ANANTA 도구 href 1줄 → ANANTA 가 `EXTRA_APPS` 로 자동 편입)를 병합하는 순간 이 HTML 이 `dist` 로 복사돼 CI 가 깨진다.
  - 고치는 법(둘 중 하나 · `#295` 브랜치에서 1줄): ① `og:image:alt` content 를 `ANANTA(무한대) 허브 | NEXA` 로 맞춘다 ② `og:image:alt` 줄을 지운다(빌드가 `og:title` 로 주입).
  - 참고: 최소 11건의 `#314`(177-B)는 이미 이 페이지의 `og:image:alt` 를 `ANANTA(무한대) 허브 | NEXA` 로 맞춰 두었다 — `#295` 쪽도 같은 값으로 맞추면 된다.
- **⚠ 실측(23:08 KST)**: 최소 11건 결합 트리 위에 `#295` 를 병합하면 `site/extra/ananta/index.html` **1파일 CONFLICT(2 hunk)** — `#314` 가 같은 파일에 og 메타를 이미 넣었기 때문. 해소 시 `og:image:alt` 는 반드시 `ANANTA(무한대) 허브 | NEXA` 로 남긴다.
- 순서: `#295`(1줄 수정 → 병합 → 충돌 해소) → `#299`. 그 뒤 `python3 scripts/build.py --clean` 로그에 ANANTA 편입이 찍히고 `dist/sitemap.xml` 에 `/ananta/` 가 생기는지 확인.

### ②-4. PR `#330` (182-A) — `007` 역순 롤백 5줄 + `validate_ananta` `{{BASE}}/` 호환 패치 (참조)

- `#330` head `684b0da5` · 6파일(`docs/182a-007-rollback-and-ananta-patch.md` · `tests/182a/patches/176a_ananta_home_link_compat.patch` · `tests/182a/fixtures/*` · `tests/182a/test_182a_rollback_and_ananta_patch.py`).
- **`007` 역순 롤백 5단계** (Supabase SQL Editor · 먼저 `begin; … rollback;` 드라이런 → `commit;`):
  1. `drop trigger if exists alert_subscriptions_guard_trg on public.alert_subscriptions;` (테이블·함수 의존 먼저 끊음)
  2. `drop policy if exists alert_subscriptions_deny_public on public.alert_subscriptions;`
  3. `drop index if exists public.alert_subscriptions_auth_game_uidx;` · `drop index if exists public.alert_subscriptions_browser_game_uidx;` · `drop index if exists public.alert_subscriptions_game_updated_idx;`
  4. `drop table if exists public.alert_subscriptions;`
  5. `drop function if exists public.alert_subscriptions_guard();` (트리거를 내린 뒤라 안전 — 먼저 내리면 의존 오류)
- **`validate_ananta` `{{BASE}}/` 호환**: `#320` 의 `scripts/validate_ananta_launch_ready.py` 가 홈 링크로 `href="{{BASE}}/ko/"` 만 기대하지만 실제 허브 계약은 `href="{{BASE}}/"` → `#295` 병합 후에만 FAIL 1. 패치 `tests/182a/patches/176a_ananta_home_link_compat.patch` 를 적용한다(1헝크 −2/+2 · 양쪽 허용). **최소 11건( `#295` 미병합) 트리에서는 `tests/176a` 통과(279 passed 에 포함) — 패치 불필요.**
- **실측**: 최소 11건 트리 위에 `#330` 을 병합하면 `tests/182a` **2 failed** (`test_patch_does_not_apply_to_current_source_without_file` — `scripts/validate_ananta_launch_ready.py` 존재 / `test_source_and_pr295_pages_justify_both_forms` — ananta index sha 변경). 문서·패치 기준선이 source 단독 전제라서다 → 1단계 병합에서는 빼고 참조만 한다.

### ②-5. PR `#327` 결합 소견 5종 — 누락 0건 체크리스트

1. **`#307`×`#316` 2-PR 결합 (`nextjs-app/src/app/api/events/search/route.ts` 1파일)** — `#307` 뒤 `#316` 을 병합하면 머리 주석+import 블록에서만 1 hunk CONFLICT(본문은 자동 병합). 해소: 168-A 주석 2줄 다음에 173-A 주석 3줄을 둘 다 남기고 import 5줄(`withSecurityHeaders` · `enforceRateLimit` · `containsPii, sanitizeQuery` 등)을 모두 남긴다. 자동 병합 본문 확인: `enforceRateLimit(request, "events_search")` · `fail(429, "rate_limited", …)` · `readGameSlug(...)` · `game_slug: gameSlug` · `headers: okHeaders`. (① 최소 11건은 `#307` 을 빼서 이 충돌이 **없다**.)
2. **`#319` 패치 4종** (`tests/173a_part2/patches/`): `tests/173a_part2/patches/169a_306_disaster_recovery_202_headers.patch`(`#306` 대상) · `tests/173a_part2/patches/166a_305_overlay_bundle_sizes.patch`(`#305`) · `tests/173a_part2/patches/158a_291_env_compat_lol_baseline_state.patch`(`#291`) · `tests/173a_part2/patches/173a_316_node_harness_307_imports.patch`(`#316`). 4개는 `#306`·`#305`·`#291`·`#316` 이 모두 병합된 **40-PR 전체 트리**에서만 `for p in tests/173a_part2/patches/*.patch; do git apply "$p"; done` 로 적용한다. **① 최소 11건 트리에는 `#316` 만 있고 `#307` 이 없어 이 패치가 일으킬 불일치가 없다** → 적용 불필요, `tests/173a_part2` 61 passed 에 포함.
3. **`tests/149a` 007 1줄 패치** — `tests/177a/patches/149a_allow_007_alert_subscriptions.patch` (`tests/149a/test_149a_nextjs_backend.py` 의 SQL 허용 목록에 `nextjs-app/supabase/migrations/007_alert_subscriptions.sql` 1줄 추가). **① 병합 뒤 §1-3 3) 에서 반드시 적용·커밋·push** → `tests/149a` 64 passed · `tests/173a` 28 passed(실측 279 passed).
4. **`007` 역순 롤백 5줄** — ②-4 위 참조(`docs/182a-007-rollback-and-ananta-patch.md` 원문).
5. **`validate_ananta` `{{BASE}}/` 호환** — ②-4 위 패치(`tests/182a/patches/176a_ananta_home_link_compat.patch`).

---

## 3. ③ close 대상 — 85건 (승인 후에만 · 지금 실행 금지)

`gh pr close` 는 코드·커밋을 지우지 않으며 브랜치 ref 도 남는다(`--delete-branch` 쓰지 않음).

| 군 | 건수 | PR 번호 | 사유 |
|---|---:|---|---|
| **A. source 반영 완료** | 32 | `252`~`281`(30) · `284` · `286` | PR #282(`0d3ed756`, MERGED) 통합 배포본에 이미 반영 |
| **B. 구 통합 사이클 stale** | 22 | `69` `76` `77` `79` `85` `87` `89` `90` `99` `101` `103` `104` `106` `109` `111` `115` `117` `118` `121` `122` `127` `129` | base `integration/026-home-tools` 21건(12-19~22) + `#129`(Gemini Sprint 1 · 현 source 와 이력 분리) |
| **C. superseded** | 1 | `283` | 156-A — 158-A(`#291`)·160-A(`#294`)가 최신 source 기준 반영 |
| **D. 1단계 런칭 불필요 · 후속 보류** | 30 | 아래 표 | ①·② 밖. 문서·검증 리포트·선행 누적 PR — 브랜치 ref 보존, 필요 시 재오픈/재제출 |

**D군 30건** (전부 "지금은 1단계 런칭 병합에 필요 없음"):

| PR | 한 줄 | PR | 한 줄 |
|---:|---|---:|---|
| `287` | 도구 15종 CLS 해소(css) | `304` | 166-C 리포트 |
| `288` | preflight.py DX | `305` | 166-A TFT 빌드업 SSOT |
| `289` | 157-C 리포트 | `306` | 169-A 장애 복구 검증기 |
| `290` | 158~159-C 리포트 | `307` | 168-A 레이트리밋·매니페스트(※ §1-1 참고) |
| `291` | 158-A 번들·델타 재생성 | `308` | 167-A 서브허브 데이터 |
| `292` | 159-A 시드 TSV·env 체커(※아래 주) | `309` | 161~163-B 뮤즈 UI |
| `293` | 160~162-C 리포트 | `310` | 167~169-C 리포트 |
| `294` | 160-A 1일차 운영 킷 | `312` | 171-A Tauri 스펙·웹훅 시뮬 |
| `296` | 161-A 0건 검색어 초안 변환기 | `313` | 170-A 런북 |
| `297` | 162-A LoL 듀오 시너지 | `315` | 170~172-C 리포트 |
| `298` | 162~163-C 리포트 | `317` | 173~174-C 리포트 |
| `300` | 163-A 계정 최적화 엔진 | `322` | 175~177-C 리포트 |
| `301` | 164~165-C 리포트 | `323` | 178~179-C 리포트 |
| `302` | 164-A 패치 3줄 요약 SSOT | `325` | 180~181-C 리포트 |
| `303` | 165-A LoL 카운터·빌드 SSOT | `329` | 182~183-C 리포트 |

> 주: `#292`(159-A)에는 시트 시드 TSV(`missions_10col_seed.tsv` 등)·`verify_supabase_migration_order.py`·`check_vercel_env.py` 가 있어 쓸모가 있지만, 병합하면 `tests/176a` 1건이 기준선 드리프트로 FAIL(실측)한다. 가이드(`docs/184a-live-launch-guide.md`)는 `#292` 없이도 되는 파일(`docs/templates/150a-missions-sheet-10col.tsv` · `data/game-data/silver-palace/missions.json` · `nextjs-app/.env.example`)만 쓴다.

```bash
REPO=GoldMir-95/goldmir-95.github.io

# A군 — source 반영 완료 (32건)
for n in $(seq 252 281) 284 286; do
  gh pr close "$n" -R "$REPO" \
    --comment "source(d6fb7c82)에 이미 통합·반영 완료(PR #282 0d3ed756). 184-A 최소 병합 리스트(docs/184a-minimal-merge-list.md)에 따라 close합니다."
done

# B군 — 구 통합 사이클 stale (22건)
for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do
  gh pr close "$n" -R "$REPO" \
    --comment "구 통합 사이클(integration/026-home-tools, 12-19~22) stale Draft 입니다. 현 source(d6fb7c82) 기준 대체 완료 — 184-A(docs/184a-minimal-merge-list.md)에 따라 close합니다."
done

# C군 — superseded (1건)
gh pr close 283 -R "$REPO" \
  --comment "156-A — 158-A(#291)·160-A(#294)가 최신 source(d6fb7c82) 기준 반영. superseded — 184-A에 따라 close합니다."

# D군 — 1단계 런칭 불필요·후속 보류 (30건)
for n in 287 288 289 290 291 292 293 294 296 297 298 300 301 302 303 304 305 306 307 308 309 310 312 313 315 317 322 323 325 329; do
  gh pr close "$n" -R "$REPO" \
    --comment "1단계 런칭 필수 최소 병합 11건 밖입니다. 브랜치 ref 보존(close 는 코드·커밋 미삭제) — 필요 시 재오픈/재제출. 184-A(docs/184a-minimal-merge-list.md) 기준."
done
```

- **close 후 남는 열린 PR** = ② 참조 5건(`#331` `#332` `#295` `#299` `#330`) + ① 병합 전 11건 = 16건 → ① 11건 병합 후 **5건**(참조·조건부). 참조 PR 은 1단계 런칭 후 별도 판단으로 남긴다.
- ⚠ **D군 `#307` 만은 보안 헤더·레이트 리밋을 원하면 close 전에 §2-5 ① 결합 절차로 먼저 처리**해도 된다(그 경우 `#307` 은 close 루프에서 뺀다).
- 실행 전 미리보기(원격 무변경):

```bash
gh pr list -R GoldMir-95/goldmir-95.github.io --state open --limit 200 \
  --json number,baseRefName,mergeable,mergeStateStatus,isDraft \
  --jq 'sort_by(.number)[] | [.number, .baseRefName, .mergeable, .mergeStateStatus, .isDraft] | @tsv'
```

---

## 4. 이번 작업(184-A) 변경 요약

| 파일 | 내용 |
|---|---|
| `docs/184a-minimal-merge-list.md` | 이 문서 — 101건 실측 분류(① 11 · ② 5 · ③ 85) · 최소 11건 충돌 0 순서 · 실측(11/11 CLEAN · build/check/js/pytest) · 복사-붙여넣기 명령 · 선행 조건 5건(#331·#332·#295+#299·#330·#327 결합 소견) · close 85건 |
| `docs/184a-live-launch-guide.md` | 1페이지 5단계 "오늘 당장 라이브 오픈" 가이드(Google Sheets → Supabase → Vercel → 검색엔진 → Day 1~14) |
| `tests/184a/snapshot_184a.json` | 2026-12-27 23:12 KST 실측 스냅샷 — 101건 · head SHA · mergeable · 분류 · ① 11건·② 5건 변경 파일 |
| `tests/184a/test_184a_live_launch_docs.py` | 두 문서 존재·필수 섹션·인용 PR/경로/SQL/환경변수 키 정합성 회귀 테스트 |

- **무수정(허용 영역 준수)**: `site/**` · `data/**` · `scripts/**`(특히 `scripts/build.py`) · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`(로컬 빌드 후 HEAD 복원) · 다른 PR 브랜치.
- **실행 없음**: `gh pr ready` · `gh pr merge` · `gh pr close` · `git push origin source` · 운영 배포 0건. 로컬 스크래치 워크트리(`sim/184a-*`)만 사용했다.
