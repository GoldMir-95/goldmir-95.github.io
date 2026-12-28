# [192-C] PR #338 + PR #341 결합 검증 및 `source` 병합 준비 최종 보고서

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **결합 검증 대상**:
  - **PR #338** (`190-A`, 피클): `36e5de2` (`36e5de29171dc6f9efa2afabfab75a0e80fb9a1e`) — 실버 팰리스 신선도·쿠폰 D-day·신뢰성 감사·시드 20건·인프라 체크리스트
  - **PR #341** (`190-B`, 뮤즈): `d299dae` (`d299daee474a7f195a14c3415f7dfd96d5670625`) — 모바일 첫 화면 CSS 압축(`/ko/`·`/lol/`) + 실버/ARC 회귀 테스트 7건
- **근거 JSON**: `reports/192c-merge-readiness-evidence.json`
- **최종 판정**: **PR #338 + PR #341 → ✅ READY** (겹침 **0건** · 충돌 **0건** · 모든 정적/단위/신선도/SEO/Playwright 게이트 **PASS**, 운영자 승인 시 즉시 순차 `--no-ff` 병합 가능)

---

## 1. 결합 매트릭스 및 게이트 요약 (`870a7da + #338 + #341`, 임시 병합 `9c995ec`)

| 검증 항목 | 결과 | 비고 |
|---|---|---|
| 파일 중복 (`#338` vs `#341`) | **`0`건** | 완전 분리 |
| Dry-run 병합 충돌 (`#338` → `#341`) | **`0`건** | `ort` 전략 클린 머지 |
| `scripts/build.py --clean` | **PASS** | — |
| `scripts/check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** | — |
| `tests/run_js_tests.py` | **PASS** | `모든 스크립트 동작 확인` |
| `tests/verify_images.py` | **오류 0 · 경고 0** | — |
| `pytest tests/189a/ tests/190a/ tests/190b/` | **`35 passed, 8 subtests passed`** | 실패 0 |
| `tests/188b` / `tests/189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** | 비회귀 확인 |
| `scripts/auto_refresh_stale_hubs.py --dry-run --as-of "2026-12-28 18:01"` | **`silver-palace` `fresh` (`2026-12-28`, `age=0`, `due=false`)** | `lol`·`tft` `age=2` `fresh`, `refresh_needed=false` |
| `scripts/audit_seo_schema_rich.py --strict-warnings` | **`status: pass`, `errors: 0`, `warnings: 0`, `infos: 2`** | `min_html_pages: 162` |

---

## 2. 결합 트리 로컬 Playwright 9뷰포트 (각 3회 반복)

| 경로 | 뷰포트 · 테마 | 판정 | max CLS | 3회 CLS | max LCP | `ovf` | 자사 `console.error` | `pageerror` |
|---|---|---:|---:|---|---:|---:|---:|---:|
| `/ko/` | `360×800 dark` | ✅ PASS | `0.0040` | `[0.004, 0.004, 0.004]` | `344ms` | `0px` | `0` | `0` |
| `/ko/` | `390×844 dark` | ✅ PASS | `0.0038` | `[0.0038, 0.0038, 0.0038]` | `284ms` | `0px` | `0` | `0` |
| `/lol/` | `390×844 dark` | ✅ PASS | `0.0016` | `[0.0016, 0.0016, 0.0016]` | `416ms` | `0px` | `0` | `0` |
| `/lol/` | `1280×800 dark` | ✅ PASS | `0.0374` | `[0.0374, 0.0374, 0.0374]` | `380ms` | `0px` | `0` | `0` |
| `/tft/` | `390×844 dark` | ✅ PASS | `0.0304` | `[0.0304, 0.0304, 0.0304]` | `408ms` | `0px` | `0` | `0` |
| `/tft/` | `1280×800 dark` | ✅ PASS | `0.0283` | `[0.0283, 0.0228, 0.0283]` | `436ms` | `0px` | `0` | `0` |
| `/silver-palace/` | `360×800 dark` | ✅ PASS | `0.0028` | `[0.0028, 0.0028, 0.0028]` | `248ms` | `0px` | `0` | `0` |
| `/pokemon/` | `768×1024 dark` | ✅ PASS | `0.0028` | `[0.0028, 0.0021, 0.0028]` | `444ms` | `-15px` | `0` | `0` |
| `/arc-raiders/` | `768×1024 light` | ✅ PASS | `0.0000` | `[0, 0.0, 0.0]` | `316ms` | `-15px` | `0` | `0` |

> `/pokemon/`·`/arc-raiders/` `ovf -15px`는 `scrollbar-gutter: stable`로 인한 `scrollWidth < clientWidth` 차이(가로 오버플로 0).

---

## 3. 모바일 `390×844` 단계별 개선 추이 및 비회귀 확인

| 지표 | `eac6b19` (배포 전) | `870a7da` (PR #336 반영) | `870a7da + #338 + #341` | 누적 개선 |
|---|---:|---:|---:|---|
| `/ko/@390` `h1` Y | `774px` | `188px` | **`172px`** | **-602px (-77.8%)** |
| `/ko/@390` 첫 게임 카드(`.nh-card`) Y | `1,032px` | `446px` | **`420px`** | **-612px (-59.3%)** |
| `/ko/@390` 총 높이 | `4,610px` | `4,610px` | **`4,560px`** | **-50px** |
| `/lol/@390` `#champ-q` Y | `1,254px` | `654px` | **`489px`** | **-765px (-61.0%)** |
| `/lol/@390` `#lol-daily` 높이 | — | 3줄 스택 | **`44px`** (1줄 가로 스크롤) | CLS `0.0016` 유지 |
| `/lol/@390` 총 높이 | `7,661px` | `7,657px` | **`7,472px`** | **-189px** |
| `/arc-raiders/@390` 총 높이 | `12,082px` | `5,348px` | **`5,348px`** (`6.34×`) | **-6,734px (-55.7%)** |

- **`/ko/@390` 세부**: `.nh-jump` `56 → 106px`, `.nx138-routine` `44px`, `#games` `162 → 1,569px`, `.nx172b` `1,583px`(`#games` 하단 유지), `ovf 0px`.
- **`/silver-palace/@390` 비회귀**: `a:not([href])` **0건**, 만료 2건 `href` 유지+숨김/`aria-hidden`/`tabindex=-1`, `constabulary-safe` & `all-becomes-clear` 복사 OK, `연소` 필터 시 `#roster-grid` `2,264 → 440px`.
- **PC `@1280` 비회귀**: `/lol/@1280` `.cmp-card` `order:1` · `.champ-pick` `order:3` (`cmpBeforePick: true`, `ovf 0px`), `/arc-raiders/@1280` `.arc-gear-fold.open === true` (`7,583px`, `ovf -15px`).

---

## 4. 운영자 승인 시 `source` 병합 체크리스트

```bash
# 1) PR #338 (190-A) → PR #341 (190-B) 순차 --no-ff 병합
git fetch origin source pull/338/head:pr-338 pull/341/head:pr-341
git checkout source && git merge --ff-only origin/source
git merge --no-ff pr-338 -m "Merge pull request #338 from GoldMir-95/feat/189a-data-density-and-seed (190-A)"
git merge --no-ff pr-341 -m "Merge pull request #341 from GoldMir-95/feat/190b-mobile-first-screen (190-B)"
git push origin source

# 2) GitHub Actions `Build & Deploy to GitHub Pages` 성공 확인 후 라이브 스모크
#    - 7개 정규 경로 HTTP 200
#    - /lol/@390 #champ-q ~489px · /ko/@390 .nh-card ~420px
```

---

## 5. 팀 트랙 교차 상태 및 PR #342 자문

### 피클 `191-A` (Issue #32 보고 기준)
- Vercel `NEXT_PUBLIC_SITE_URL=https://goldmir-95-github-io.vercel.app` 반영 및 Production Redeploy 완료.
- `/sitemap.xml`: `total_urls=55`, **`localhost:3000` 0건**, Google Sheets `published` **52건** LIVE VERIFIED.
- `/api/events/search` PII 차단 3종 **`HTTP 202`** (`pii_blocked: true`, `stored: false`).
- **후속 메모 2건**: ① Vercel 배포 루트(`nextjs-app`)에 정적 `data/**` 미복사로 `/api/search/unified`가 `sources: missing` (별도 번들 복사 점검 필요), ② `tests/190c/test_190c_vercel_live_audit.py` PII 기대 상태 코드에 `202` 허용 추가 필요.

### 뮤즈 **PR #342** (`191-B`, `b6ecfe7`) 병합 전 자문
- **Dry-run 결과 (`870a7da + #338 + #341` 위)**: `git merge --no-ff --no-commit` **`rc=0` (텍스트 충돌 0건)**.
- **주의 ① PR #338과 파일 중복 2건**: `data/game-data/silver-palace/meta.json`, `data/patch-pipeline.json` (자동 병합되더라도 `#338`의 `checked_at=2026-12-28` 메타와 의미적 충돌 여부 재확인 필수).
- **주의 ② `191-B` 소유권 경계 외 수정 14건**: `scripts/build.py` (지시보드상 수정 금지 명시), `scripts/audit_core_hub_links.py`, `scripts/patch_pipeline_check.py`, `data/**` 6건, `docs/128a-*`, `tests/086c`, `tests/128a`, `tests/178b`, `tests/run_js_tests.py`.
- **권고**: `#338 + #341`을 먼저 `source`에 병합한 뒤, PR #342는 최신 `source` 기준으로 리베이스·의미 검증 및 `scripts/build.py`/`data/**` 소유권 예외 승인 후 별도 병합.

---

## 6. 재현 명령

```bash
python3 -m unittest discover -s tests/192c -v
/opt/pipx/bin/pytest tests/192c/ -v
```

---

## 7. 3-PR 결합 게이트 (`870a7da + PR #338 + PR #341 + PR #342`, 임시 병합 `538323a`)

- **3-PR 판정**: **⚠️ CONDITIONAL READY** (git 텍스트 충돌 **`0`건**, 모든 정적·빌드·Playwright·E2E 통과 — 아래 **2건 해소 후** 병합 권장)
  - `PR #338 + PR #341` (2-PR): **✅ UNCONDITIONAL READY** (즉시 `source` 병합 가능)
  - `PR #338 + PR #341 + PR #342` (3-PR):
    1. **의미적 테스트 충돌 1건**: `tests/191b/test_191b_silver_basis_date.py:50`이 `all(s["checked_at"] == "2026-12-15" for s in meta["sources"])`를 단언하나, PR `#338`이 공식 출처(`roles`, `news`, `newsDetail?id=390`, `newsDetail?id=378`)를 `2026-12-28`로 정당 갱신함 → `pytest` **`40 passed, 1 failed, 8 subtests passed`** (`tests/191b/test_191b_upcoming_empty_rooms.py`는 모듈 import 시 `SystemExit: 0`을 던지는 독립 스크립트이므로 `--ignore` 후 단독 실행: **`120 passed, 0 failed`**).
    2. **소유권 예외 승인 필요**: PR `#342`가 `scripts/build.py`, `scripts/audit_core_hub_links.py`, `scripts/patch_pipeline_check.py`, `data/**` 등 `191-B` 소유권 경계 외 14개 파일을 수정함.

| 3-PR 검증 항목 | 결과 |
|---|---|
| `build.py --clean` / `check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** |
| `run_js_tests.py` / `verify_images.py` | **전체 통과 / 오류 0 · 경고 0** |
| `pytest 189a/190a/190b/191b` (`--ignore=...empty_rooms.py`) | **`40 passed, 1 failed`** (`test_section_history_not_overwritten` 1건) |
| `python3 tests/191b/test_191b_upcoming_empty_rooms.py` | **`120 passed, 0 failed`** |
| `188b` / `189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** |
| `auto_refresh_stale_hubs.py --dry-run` / `audit_seo_schema_rich.py` | **`silver-palace` `fresh` (`2026-12-28`) / `pass 0/0`** |
| 3-PR Playwright 9뷰포트 × 3회 | **9/9 PASS** (`max_cls <= 0.0374` · `max_lcp <= 476ms` · `ovf <= 0px` · 자사 `console.error 0` · `pageerror 0`) |
| 3-PR `190-B` 압축 실측 | `/lol/@390 #champ-q` **`489px`** (`#lol-daily 44px`), `/ko/@390 .nh-card` **`420px`** |
| 3-PR `191-B` 빈 방 제거 (`ko/en/zh-hant × dednet/palworld-mobile`) | **6/6 PASS** (금지어 0 · `.is-planned`/`.question-list` 0) |
| 3-PR `191-B` 실버 기준일 표기 | **`2026-12-28` 표기 OK · `2026-12-16` 잔여 0** |
| 3-PR `191-B` MY NEXA `/my/` 동기화 E2E (`360/390/1280px`) | **3/3 PASS** (내보내기→초기화→손상 JSON 안전 에러→유효 붙여넣기→미리보기→덮어쓰기→새로고침 유지, `pageerror 0`) |

