# 148-A — 커밋된 `dist/` 추적 해제(`.gitignore`) 대비 · 열린 Draft PR 통합 계획

> 기준 `source`: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 15:50 KST, PR #248·#249·#250·#251 통합 배포본)
> 작업 브랜치: `feat/148a-multigame-data-and-dist-prep` · **계획·가드만 확정, 실제 `git rm --cached dist` · 병합 · 배포는 하지 않는다.**
> 함께 본 문서와 같은 PR: `tests/148a/test_148a_multigame_data.py`, `tests/dist_guard.py`, `tests/124a`·`108b`·`109b`·`114a_ops`·`120c`·`124c` 신선도 가드, `tests/113a` 스냅샷 동기화(79→85).

---

## 1. 현황 — 왜 지금 조치가 필요한가

| 항목 | 값 (2026-12-26 17:30 KST 기준) |
|---|---|
| `source` 추적 `dist/` 파일 | **185개** · 마지막 dist 커밋 `d6d1e97e` (2026-12-18, `Release home, MY, coupon and game hub fixes (#37)`) |
| 커밋된 `dist/` 서명 | `dist/assets/data/search-006ba23f65.json`(해시 이름)만 있음 · **고정 이름 `dist/assets/data/search.json` 없음** |
| `python3 scripts/build.py --clean` 직후 | **264파일** · HTML **162** · `sitemap.xml` **155 URL** · `feed.xml` **20 item** · `search.json` 399항목(`build_id` `10fe601d06`) |
| 커밋된 dist와 차이 | HTML 135→162, sitemap 128→155 URL 등 12-18 스냅샷이 현재 소스보다 낡음 |
| 라이브 영향 | **0** — `.github/workflows/deploy-pages.yml` `build-and-test` 가 매 실행마다 `build.py --clean` → `check_build.py` → `run_js_tests.py` → 산출물 검증 |
| 문서 불일치 | `HANDOFF.md` "`dist/` 커밋 금지(빌드 산출물)" vs `README.md` 86행 "저장소에 커밋한다" vs `.gitignore` 주석 "배포 결과물 dist/ 는 커밋합니다" |
| `main` | dist 배포본 겸 복구용으로 별도 유지 — **이 작업은 `source` 에만 적용** |

원인: 12-18 이후 `dist` 를 커밋하지 않는 규칙으로 바뀌었지만 추적 해제와 `.gitignore` 등록을 하지 않아, 저장소에는 **낡은 12-18 dist 가 남아 있고** 로컬 `pytest` 가 그걸 읽어 오탐(FAIL)을 낸다. 반대로 신선한 체크아웃에 `dist/` 가 아예 없는 상태에서는 일부 테스트가 수집 단계에서 `FileNotFoundError` 를 낸다.

**148-A 에서 확정한 것**: `tests/dist_guard.py` 신선도 가드 + `tests/124a` 등 6개 pytest 스위트 가드 연결 + 이 절차서.
**148-A 가 하지 않은 것**: `git rm -r --cached dist`, `.gitignore` 수정, `README`/`HANDOFF` 수정, `dist/**` 커밋(로컬 검증 빌드 후 원복), `source` 병합·운영 배포.

---

## 2. `dist/` 추적 해제 전환 절차 (실행은 별도 PR `chore/dist-untrack` · 사용자 승인 후)

### 2.1 선행 조건

- [ ] 이번 148-A PR 및 `#252`~`#267` 정리가 끝난 뒤 최신 `source` 기준으로 진행
- [ ] 열린 PR 중 `dist/**` 를 수정하는 PR **0건** 확인 (`gh pr list --state open` → 각 PR 파일에 `dist/` 없음; 2026-12-26 기준 전 PR 0건)
- [ ] 최신 `source` 에서 `python3 scripts/build.py --clean` · `check_build.py` · `run_js_tests.py` 초록불
- [ ] 사용자 별도 승인 (이력 185파일 삭제 diff 발생)
- [ ] 진행 중 작업 `140-D`(`site/extra/my`, `site/extra/codes`, `scripts/build_alert_banners.py`, `data/generated/home-alerts-banner.json`)와 파일 교집합 0 확인 — 148-A 는 이 파일들을 무수정

### 2.2 단계

```bash
git checkout -b chore/dist-untrack source

# 0) 사전 빌드 가드 — 지금 체크아웃의 dist 가 신선한지 먼저 확인
python3 tests/dist_guard.py --root .        # fresh → exit 0, 아니면 build.py --clean 안내
python3 scripts/build.py --clean

# 1) 추적만 해제 (작업 디렉터리의 dist/ 파일은 남는다)
git rm -r --cached dist

# 2) .gitignore 등록 + 주석 정정
#    기존:  # 배포 결과물 dist/ 는 커밋합니다 (호스팅 빌드 없이 업로드하기 위해).
#           # 로컬 미리보기 캐시만 제외:
#           dist/**/*.map
#    변경:  # dist/ 는 빌드 산출물(build.py --clean 이 생성) — 커밋하지 않는다(CI가 clean build 후 배포).
#           dist/
#    (dist/**/*.map 줄은 dist/ 로 대체)

# 3) README.md 86행 · HANDOFF.md 문구를 "dist/ 는 빌드 산출물, 커밋하지 않음(CI가 clean build)"으로 통일
#    (HANDOFF.md 는 다른 작업과 겹치기 쉬우므로 통합 릴리스에서만 정리)

git add .gitignore README.md HANDOFF.md
git commit -m "chore(dist): source 에서 빌드 산출물 dist/ 추적 해제 · .gitignore 등록 · README/HANDOFF 통일"
```

### 2.3 검증 체크리스트

- [ ] `git status --short` 에 `dist/` 185개 삭제(`D`)만 보이고, 작업 트리의 `dist/` 파일은 그대로 존재(`ls dist | head`)
- [ ] `git check-ignore -v dist/index.html` → `.gitignore` 규칙 출력
- [ ] `git ls-tree -r --name-only origin/source dist | wc -l` → **0**
- [ ] **신선한 클론(또는 `git worktree`)** 에서 `python3 scripts/build.py --clean` → `check_build.py` → `run_js_tests.py` → `pytest tests/124a tests/108b tests/109b tests/114a_ops tests/120c tests/124c tests/148a` 통과
- [ ] **신선한 클론에서 빌드 없이** `pytest tests/124a` → FAIL 이 아니라 **10 passed · 4 skipped** (`dist/ not built; run python3 scripts/build.py --clean first`)
- [ ] 신선한 클론에서 빌드 없이 `pytest tests/148a` → 데이터 무결성 테스트 통과, dist 가드 테스트만 skip/통과
- [ ] PR CI `Build and test` · `screenshots` 초록불
- [ ] `main` 브랜치의 dist 배포본은 건드리지 않음

### 2.4 CI·GitHub Pages 영향 (근거: `.github/workflows/deploy-pages.yml`)

- `build-and-test`: `actions/checkout` → `build.py --clean` → `check_build.py` → `run_js_tests.py` → 산출물 검증 → `.nojekyll` 확인. 저장소의 `dist/` 를 쓰지 않고 매번 새로 만든다 → 추적 해제해도 동일.
- `prepare-pages`: `build-and-test` 뒤 Pages 아티팩트 업로드(방금 빌드한 `dist/` 사용) → 동일.
- `pr-screenshots.yml`: 로컬 `dist/` 를 서빙해 스크린샷 — 빌드 step 이 먼저 있으므로 동일.
- `deploy`: `source` push·`workflow_dispatch` 에서만 실행. 작업 브랜치(`feat/**`·`chore/**`)는 `build-and-test` 만 실행 → 동일.

### 2.5 롤백

- 병합 전: PR close + 브랜치 삭제.
- 병합 후 문제(예: CI 가 dist 를 기대하던 잡 실패): **`git revert <merge/commit>`** 한 번으로 추적 상태와 `.gitignore` 가 원복된다(185파일 이력은 그대로 남아 있음). 또는 `git checkout <직전SHA> -- dist` 로 복원.
- `main` 은 손대지 않으므로 라이브 배포본 롤백과 무관.

---

## 3. `dist/` 추적 해제 시 영향받는 테스트 목록 (148-A 실측)

세 상태를 실측 비교했다(2026-12-26, `source 7fa6f398`): **fresh**(`build.py --clean` 직후 264파일) / **stale**(커밋된 12-18 dist 185파일만) / **missing**(`dist/` 없음 — 추적 해제 후 신선한 체크아웃).

### 3.1 pytest 스위트 — 가드 유무와 상태별 결과

| 테스트 | fresh | stale (전환 전 현재) | missing (전환 후) | 148-A 조치 |
|---|---|---|---|---|
| `tests/124a` | 14 passed | **3 failed** · 11 passed | 10 passed · **4 skipped** | `DIST_READY = dist_state(ROOT) == "fresh"` 로 교체 → stale/missing 모두 skip |
| `tests/108b` | 3 passed | **1 failed** · 2 passed | 2 passed · 1 skipped | `test_dist_links` 가드 교체 → skip |
| `tests/109b` | 2 passed | **1 failed** · 1 passed | 1 passed · 1 skipped | `test_dist_combined` 가드 교체 → skip |
| `tests/114a_ops` | 14 passed | **3 failed** · 11 passed | 9 passed · 5 skipped | `_need_dist()` 가드 교체 → skip |
| `tests/120c` | 4 passed | **2 failed** · 2 passed | 4 skipped | `setUpClass` 가드 교체 → skip |
| `tests/124c` | 3 passed | **1 failed** · 2 passed | 3 skipped | `setUpClass` 가드 교체 → skip |
| `tests/099c` | 9 passed | 9 passed | 8 passed · 1 skipped | 기존 도구 페이지 존재 가드(그대로) |
| `tests/101b` | 14 passed | 14 passed | 13 passed · 1 skipped | 기존 도구 페이지 존재 가드(그대로) |
| `tests/123c` | 3 passed(+12 subtests) | 3 passed(+12) | 3 skipped | 기존 `dist/lol/index.html` 존재 가드(그대로) |
| `tests/118a` | 13 passed | 13 passed | 13 passed | dist 비의존 |
| `tests/123a` | 14 passed | 14 passed | 14 passed | dist 비의존 |
| `tests/125c` | 3 passed(+5) | 3 passed(+5) | 3 passed(+5) | dist 비의존 |
| `tests/127a` | 34 passed | 34 passed | 34 passed | dist 비의존 |
| `tests/128a` | 13 passed | 13 passed | 13 passed | dist 비의존 |
| `tests/148a` (신규) | 통과 | 데이터부 통과 · dist 가드 skip | 데이터부 통과 · dist 가드 skip | `tests/dist_guard.py` 신선도 가드 |

→ **전환 전(stale) 오탐 6개 스위트(합 11 failed)는 148-A 가드 교체로 `stale`·`missing` 모두 skip 으로 정리**(전환 전 커밋분에서도 오탐 0).

### 3.2 단독 스크립트(pytest 수집 대상 아님) — `python3 <파일>` 직접 실행 시

| 구분 | 파일 | stale | missing | 비고 |
|---|---|---|---|---|
| dist 없으면 **새로 실패** | `tests/076` · `tests/084` · `tests/086a` · `tests/091a` · `tests/113a` | 실패 | 실패 | 빌드 후 실행 필요. `tests/113a` 는 148-A 스냅샷 동기화(79→85)로 fresh 에서 통과 |
| dist 없으면 **수집 오류**(pytest) | `tests/070f` · `tests/072f` · `tests/076` · `tests/084` · `tests/086a` | 일부 오류 | `FileNotFoundError` (모듈 로드 시 dist 읽음) | 같은 표의 `070f`·`072f` 는 fresh 에서도 기존 FAIL(별건) |
| 기존 베이스라인 실패(fresh 에서도 실패) | `tests/068e` · `tests/070f` · `tests/071f` · `tests/072f` · `tests/073f` · `tests/088a` · `tests/089` · `tests/102a` | — | — | 148-A 범위 밖, 손대지 않음 |
| dist 무관하게 통과 | `tests/096a-consistency` · `tests/107a` · `tests/109a` · `tests/112a` · `tests/114a` · `tests/114b` · `tests/116b` · `tests/117b` · `tests/122b` | fresh 통과 | fresh 통과 | stale 에서는 일부(109a·114b·116b·122b) 실패 → 빌드 후 실행 |

**요약**: 추적 해제 뒤 신선한 체크아웃에서는 **pytest 스위트는 전부 skip 또는 통과**(오탐 0), 단독 스크립트 중 `070f·072f·076·084·086a·091a` 는 `python3 scripts/build.py --clean` 후 실행해야 한다. CI 는 ② build → 검증 순서라 영향 없다.

---

## 4. 사전 빌드 가드 — `tests/dist_guard.py`

### 4.1 판정 규칙

| 상태 | 조건 | 의미 |
|---|---|---|
| `fresh` | `dist/sitemap.xml` · `dist/robots.txt` · **`dist/assets/data/search.json`** 존재 | `build.py --clean` 이 만든 현재 산출물 — dist 검사 실행 |
| `stale` | sitemap·robots 는 있으나 `dist/assets/data/search.json` 없음 | 12-18 커밋본(해시 이름 `search-006ba23f65.json` 만 있음) — skip |
| `missing` | `dist/` 자체 또는 sitemap·robots 없음 | 추적 해제 후 신선한 체크아웃 — skip |

`build.py` 는 매 빌드마다 고정 이름 `dist/assets/data/search.json` 을 만든다. 12-18 커밋 dist 에는 이 파일이 없으므로 **신선도 표지**로 쓴다.

```python
from dist_guard import dist_state, skip_reason
DIST_READY = dist_state(ROOT) == "fresh"     # tests/124a
if dist_state(ROOT) != "fresh": self.skipTest(skip_reason(ROOT))
```

CLI 사전 빌드 가드(전환 PR·로컬에서 먼저 실행):

```bash
python3 tests/dist_guard.py --root .     # fresh → exit 0 / stale·missing → exit 1 + "python3 scripts/build.py --clean 먼저 실행"
```

### 4.2 148-A 가드 연결 파일

- `tests/dist_guard.py` (신규): `dist_state`, `dist_ready`, `skip_reason`, CLI.
- `tests/124a/test_124a_evergreen_and_seo.py`: `DIST_READY = dist_state(ROOT) == "fresh"`.
- `tests/108b/test_108b_tool_guide_links.py`, `tests/109b/test_109b_regression_audit.py`, `tests/114a_ops/test_114a_ops_checklist.py`, `tests/120c/test_120c_seo_perf_security.py`, `tests/124c/test_124c_full_crawl_seo_audit.py`: 존재-only 가드를 `dist_state(ROOT) != "fresh"` 로 교체.
- `tests/148a/test_148a_multigame_data.py`: 가드 3상태 단위 테스트 + 위 6개 스위트가 `dist_guard` 를 쓰는지 정적 검증.

### 4.3 로컬 실행 순서(권장)

```bash
python3 tests/dist_guard.py --root . || python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
python3 -m pytest tests/148a tests/124a tests/113a -q
```

---

## 5. 열린 Draft PR `#252`~`#267` 중복 정리 · 안전 병합 시퀀스 (2026-12-26 17:30 KST 조회)

### 5.1 목록 (전부 base `source`, Draft, MERGEABLE)

| PR | 작업 | 파일 | +/- | 헤드 | 비고 |
|---|---|---|---|---|---|
| #252 | 135-A 큐레이션·배너 자동화 | 9 | +5628/-0 | `64d71c68d6` | **#256 에 9/9 포함** |
| #253 | 134-A 3대 허브 스키마·링크 감사 | 5 | +9421/-0 | `170ad61b50` | **#256 에 5/5 포함** |
| #254 | 140-B 실측 결함 소탕 | 9 | +336/-18 | `b7baba9c72` | #256 과 `site/extra/lol/index.html` 1파일 겹침(merge-tree 충돌 0) |
| #255 | 141~144-B 게이트 프로토타입 | 14 | +625/-0 | `ed64738b7e` | **#266 에 14/14 포함 — 대체** |
| #256 | 140-A v1 Freeze 데이터·배너·이관 게이트 | 41 | +17095/-103 | `b4259dc730` | #252·#253 포함(merge-tree 0). `site/extra/lol/index.html` 1파일은 #254 와 동일 경로 |
| #257 | 141-C 정적 v1 Freeze | 5 | +724/-0 | `fbabd9c829` | 독립 |
| #258 | 142~146-C v2 E2E·보안·오버레이 | 10 | +770/-0 | `2ba0a6be13` | 독립 |
| #259 | 145-B·146-B 게이트 프로토타입 | 11 | +1108/-0 | `646b65f403` | **#266 에 11/11 포함 — 대체**. #266 과 `tests/145b/test_145b.py` 충돌(아래) |
| #260 | 142-A SEO 색인·큐레이션 런북 | 5 | +5505/-0 | `1aec9c9cd6` | 독립 |
| #261 | 141-A Next.js 이관 1단계 팩 | 22 | +3193/-0 | `505c2d4560` | 독립 |
| #262 | 143-A KPI 게이트·UGC 스키마 | 5 | +2428/-0 | `ffae22dc95` | 독립 |
| #263 | 140-C 정적 v1 Freeze E2E | 2 | +1140/-0 | `5031a687a1` | 독립 |
| #264 | 146-A 오버레이 경량 API | 9 | +1515/-0 | `768c15235c` | 독립 |
| #265 | 144-A LFG·프로필 스키마 | 9 | +3590/-0 | `8bdc3174f6` | 독립 |
| #266 | 141~146-B 세부계획 통합 | 73 | +5063/-3 | `bfc36bffb5` | **#255·#259 대체**. 제목: `PR #255·#259 대체` |
| #267 | 147~150-C Freeze·도구 E2E·런칭 게이트 | 7 | +421/-0 | `3fe8adce20` | 독립 · CI 초록 |

`git merge-tree --write-tree` 쌍별 전수 검사(16개 PR, 120쌍 + `source` 대비 16건):
- `source` 대비 16개 전부 exit 0 (충돌 0).
- 쌍별 충돌은 **`#259 × #266` 1쌍뿐**(`tests/145b/test_145b.py`). 나머지 119쌍 전부 0.
- 파일 교집합: `#252 ∩ #256 = 9/9`, `#253 ∩ #256 = 5/5`, `#255 ∩ #266 = 14/14`, `#259 ∩ #266 = 11/11`, `#254 ∩ #256 = 1`(`site/extra/lol/index.html`).

### 5.2 중복 정리 결론

| 중복 묶음 | 처리 |
|---|---|
| #252·#253 → #256 | **#256 만 병합하고 #252·#253 는 `gh pr close` + 브랜치 삭제**(내용이 #256 에 그대로 들어 있음). 먼저 #252·#253 을 병합해도 되지만 같은 변경을 두 번 반영하는 꼴 → 권장: close. |
| #255·#259 → #266 | **#266 만 병합하고 #255·#259 는 `gh pr close` + 브랜치 삭제.** #259 를 먼저 병합하면 #266 이 `tests/145b/test_145b.py` 에서 충돌(위 1쌍) → #259 를 #266 뒤에 병합하지 않는다. |
| #254 ↔ #256 | 둘 다 살린다. `site/extra/lol/index.html` 1파일이 겹치지만 merge-tree 0 → **#254 를 먼저 병합 후 #256 병합** 순서가 읽기 쉽다(LoL 허브 UX 수정 위에 140-A LoL 최신화가 얹힘). |
| #257·#258·#260~#265·#267 | 서로 파일 겹침 0 — 독립 병합 가능. |

### 5.3 안전 병합 시퀀스 (권장 · 통합 릴리스 PR 경유)

1. **1단계 — #254 (140-B)** → 병합 후 `build.py --clean`·`check_build.py` 재확인(UX 결함).
2. **2단계 — #256 (140-A, #252·#253 포함)** → 병합 뒤 `#252·#253` close. `data/generated/home-alerts-banner.json`·`scripts/build_alert_banners.py` 가 바뀌므로 **140-D PR 이 열려 있으면 먼저 정리·리베이스**.
3. **3단계 — #266 (141~146-B, #255·#259 대체)** → 병합 뒤 `#255·#259` close. `site/extra/codes/index.html`·`site/extra/arc-raiders/index.html` 포함 → 140-D(`site/extra/codes`)와 경로 겹침 주의.
4. **4단계 — 나머지 독립 PR** `#257 → #258 → #261 → #262 → #264 → #265 → #260 → #263 → #267` (파일 교집합 0, 순서 무관; 단계마다 `build.py --clean`·`check_build.py`·`run_js_tests.py` 통과 확인).
5. **5단계 — 통합 릴리스**: 최신 `source` + 통합 브랜치로 `build.py --clean` → `check_build.py` → `run_js_tests.py` → 전체 `pytest` 선택 실행 → `source` 병합 → 배포는 **사용자 명시 승인 시에만**.
6. **6단계 — `chore/dist-untrack`**: §2 절차대로 별도 PR(사용자 승인 후).

> 주의: 위는 2026-12-26 17:30 KST 스냅샷이다. 병합 직전 재확인:
> `gh pr list --state open --base source --json number,headRefOid,files` 와 `git merge-tree --write-tree` 재실행.
> `#252`~`#267` 중 `dist/**` 를 수정하는 PR 은 없다(전환 PR 과 충돌 없음).

### 5.4 진행 중 작업과의 충돌 회피 메모

- `140-D`(진행 중): `site/extra/my`, `site/extra/codes`, `scripts/build_alert_banners.py`, `data/generated/home-alerts-banner.json` — 위 경로는 `#252·#256`(배너 2파일), `#254`(my), `#266`(codes)에 등장하므로 **이번 148-A PR 은 4경로 모두 무수정**(실제로 diff 0), 140-D PR 이 열린 뒤 순서를 정한다.
- `149-A`·`150-A`: `nextjs-app/`·`docs/150a-*` 중심 — 148-A 는 `site/**`·`nextjs-app/**`·`CHANGELOG.md`·`HANDOFF.md` 무수정.

---

## 6. 148-A 변경 파일 · 검증 · 한계

### 6.1 변경 파일

| 파일 | 내용 |
|---|---|
| `tests/148a/test_148a_multigame_data.py` | 신규 — 6대 계산기(원신·스타레일·명조·메이플·실버 팰리스 + 포켓몬 스피드·아크) 상수·패치 버전·공식 출처 무결성, 포켓몬 18타입 정본 매트릭스·싱글 TOP 10, 아크 v2 스키마(`--strict`), dist 가드·절차서 검증 |
| `tests/dist_guard.py` | 신규 — dist 신선도 3상태(fresh/stale/missing) 사전 빌드 가드 + CLI |
| `tests/124a`·`108b`·`109b`·`114a_ops`·`120c`·`124c` | 각 1~2줄: 존재-only dist 가드 → `dist_state(ROOT) == "fresh"` |
| `tests/113a`·`docs/113a-...md` | 스냅샷 최소 동기화: localStorage 키 리터럴 79 → **85** (12-26 릴리스 `site/static/js/nexa-132b.js` 6키 추가: `nexa:resume:v1`·`nexa:report-draft:v1`·`nexa:tft:share-fmt:v1`·`nexa:silver:roadmap:v1`·`nexa:pokemon:auto-calc:v1`·`nexa:patch-banner:`) |
| `docs/148a-dist-gitignore-and-pr-merge-plan.md` | 이 문서 |

`site/**`·`data/**`·`scripts/**`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**` **무수정**.

### 6.2 로컬 검증 (브랜치 = `source 7fa6f398` + 148-A 변경)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ (264파일 · HTML 162 · sitemap 155 URL) |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | ✅ |
| `python3 -m pytest tests/148a/` | ✅ 전 항목 통과 |
| `python3 tests/113a/test_113a_migration_map.py` | ✅ 141 passed · 0 failed |
| `pytest tests/124a` fresh / stale / missing | ✅ 14 passed / 10 passed·4 skipped / 10 passed·4 skipped |
| `pytest tests/108b tests/109b tests/114a_ops tests/120c tests/124c` stale·missing | ✅ 전부 skip 처리(오탐 0) |

### 6.3 한계

- `git rm -r --cached dist`·`.gitignore` 수정·`README`/`HANDOFF` 정리는 **실행하지 않았다**(계획·가드만).
- `#252`~`#267` 병합·`gh pr close`·브랜치 삭제는 **하지 않았다**. 수치는 2026-12-26 17:30 KST 스냅샷이며 이후 PR 추가·커밋으로 변할 수 있다.
- 출처 URL 의 HTTP 실측(200 응답)은 이 테스트에서 하지 않는다(네트워크 미사용) — 형식·공식 도메인·official:false 의 basis 유무만 대조한다.
- `tests/113a` 의 `N12` 표기(78개)와 §8.1 4a7389 기준 표는 113-A 당시 기록 그대로 두고, `113A-MIGRATION` JSON·테스트 리터럴만 85 로 동기화했다.
