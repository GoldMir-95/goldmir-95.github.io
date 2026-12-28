# [191-C] PR #336 배포 후 라이브 Before/After 실측 및 PR #338 병합 준비 감사 보고서

- **검증 일시**: `2026-12-28` (`live_post_336.checked_at_utc` 기준: `reports/191c-live-audit-evidence.json`)
- **운영 배포 SHA (`source`)**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
  - PR #336 (`8581fdd`) `--no-ff` 통합 커밋: `de14093`
  - 통합 보정 커밋: `870a7da` (`site/static/css/nexa-164-165b.css` 주석 전용 충돌 해소 + `8581fdd`에서 누락된 `193c94d` `#roster-grid:empty` 예약 블록 복원 및 구형 `820px` 제거)
  - GitHub Actions Run: `52250381750` (`Build & Deploy to GitHub Pages`, `completed / success`)
- **비교 기준선 (Before)**: PR #337 (`eac6b19`, `docs/189c-live-audit-report.md`)
- **판정**:
  - 라이브 `https://goldmir-95.github.io` (`870a7da`): **✅ PASS** (9/9 뷰포트 CLS `<= 0.0374` · LCP `<= 956ms` · `ovf <= 0px` · 자사 `console.error 0` · `pageerror 0` · 7개 정규 경로 HTTP 200 · 5대 Before/After 항목 전수 개선 확인)
  - 피클 **PR #338** (`190-A`, `36e5de2`) on `870a7da`: **✅ READY** (겹치는 파일 `0` · 충돌 `0` · `check_build` `0/0` · `pytest` `28/28` · `188b`/`189b` 회귀 `0` · `silver-palace` 신선도 `fresh` · `SEO_RICH` `pass 0/0` · 결합 Playwright 9/9 PASS)

---

## 1. 핵심 5대 항목 Before (`eac6b19`) → After (`870a7da`) 라이브 실측

| 항목 | 배포 전 (`eac6b19`, PR #337) | 배포 후 (`870a7da`, 라이브) | 변화 | 판정 |
|---|---|---|---|---|
| `/silver-palace/` `3줄 답변 복사` | `onclick='copyText("...")'` 따옴표 파손 | `currentShareSummary` 변수 참조 (`constabulary-safe` · `all-becomes-clear` 양쪽 복사 성공) | 속성 파손 **0건** | ✅ PASS |
| `/silver-palace/` `바로 교환 ↗` | `href` 누락 `<a>` **2건** (`2/77`) | `a:not([href])` **0건** (`0/77`), 만료 2건 `href` 유지 + `display:none` · `aria-hidden="true"` · `tabindex="-1"` | 누락 **-2건** | ✅ PASS |
| `/ko/@390` 첫 게임 카드 Y | `1,032px` (ATF `False`) | **`446px`** (ATF `True`, `h1` `774 → 188px`, `.nx172b` `178 → 1,609px` `#games` 하단 이동) | **-586px (-56.8%)** | ✅ PASS |
| `/lol/@390` `#champ-q` Y | `1,254px` (ATF `False`) | **`654px`** (ATF `True`, `.champ-pick` `571px` `order:1`, `.cmp-card` `4,539px` `order:3`) | **-600px (-47.8%)** | ✅ PASS |
| `/arc-raiders/@390` 총 스크롤 높이 | `12,082px` (`14.3×`) | **`5,348px`** (`6.34×`, 모바일 장비 기본 접힘 `.arc-gear-fold.open === false`) | **-6,734px (-55.7%)** | ✅ PASS |

---

## 2. 라이브 9뷰포트 CLS · LCP · 가로 오버플로 · 콘솔 (각 3회 반복)

> **콘솔 오류 구분 안내**: 원격 VM 샌드박스 DNS 격리로 인해 외부 광고(`pagead2.googlesyndication.com`) 및 Riot Data Dragon(`ddragon.leagueoflegends.com`) 리소스에서 `net::ERR_NAME_NOT_RESOLVED`가 발생한다. 표의 `자사 console.error`는 이를 제외한 1차/동일 출처 오류 수다. `/pokemon/`과 `/arc-raiders/`의 `ovf -15px`는 `scrollbar-gutter: stable`로 인한 `scrollWidth < clientWidth` 차이(가로 오버플로 0).

| 경로 | 뷰포트 · 테마 | Before CLS (`eac6b19`) | After CLS (`870a7da`, 3회) | After max CLS | After max LCP | `ovf` | 자사 `console.error` | 샌드박스 DNS | `pageerror` | 판정 |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|:---:|
| `/ko/` | `360×800 dark` | `0.0036` | `[0.0039, 0.0039, 0.0039]` | `0.0039` | `280ms` | `0px` | `0` | `3` | `0` | ✅ PASS |
| `/ko/` | `390×844 dark` | `0.0035` | `[0.0038, 0.0038, 0.0038]` | `0.0038` | `256ms` | `0px` | `0` | `3` | `0` | ✅ PASS |
| `/lol/` | `390×844 dark` | `0.0204` | `[0.0016, 0.0016, 0.0016]` | `0.0016` | `956ms` | `0px` | `0` | `171` | `0` | ✅ PASS |
| `/lol/` | `1280×800 dark` | `0.0374` | `[0.0374, 0.0374, 0.0374]` | `0.0374` | `712ms` | `0px` | `0` | `195` | `0` | ✅ PASS |
| `/tft/` | `390×844 dark` | `0.0304` | `[0.0304, 0.0304, 0.0304]` | `0.0304` | `552ms` | `0px` | `0` | `258` | `0` | ✅ PASS |
| `/tft/` | `1280×800 dark` | `0.0283` | `[0.0228, 0.0228, 0.0283]` | `0.0283` | `476ms` | `0px` | `0` | `258` | `0` | ✅ PASS |
| `/silver-palace/` | `360×800 dark` | `0.0028` | `[0.0028, 0.0028, 0.0028]` | `0.0028` | `428ms` | `0px` | `0` | `3` | `0` | ✅ PASS |
| `/pokemon/` | `768×1024 dark` | `0.0028` | `[0.0021, 0.0021, 0.0021]` | `0.0021` | `664ms` | `-15px` | `0` | `3` | `0` | ✅ PASS |
| `/arc-raiders/` | `768×1024 light` | `0.0000` | `[0, 0, 0]` | `0.0000` | `488ms` | `-15px` | `0` | `3` | `0` | ✅ PASS |

### 7개 정규 경로 HTTP · 링크 · SEO 스모크
| 경로 | HTTP | 자사 `console.error` | 샌드박스 DNS | `pageerror` | `a:not([href])` / 전체 | 미로드 `<img>` / 전체 |
|---|---:|---:|---:|---:|---:|---:|
| `/ko/` | `200` | `0` | `1` | `0` | `0/123` | `0/16` |
| `/silver-palace/` | `200` | `0` | `1` | `0` | **`0/77`** | `27/70` *(lazy)* |
| `/lol/` | `200` | `0` | `65` | `0` | `0/73` | `320/323` *(ddragon DNS)* |
| `/tft/` | `200` | `0` | `86` | `0` | `0/64` | `162/164` *(ddragon DNS)* |
| `/pokemon/` | `200` | `0` | `1` | `0` | `0/71` | `108/126` *(lazy)* |
| `/arc-raiders/` | `200` | `0` | `1` | `0` | `0/77` | `9/30` *(lazy)* |
| `/codes/` | `200` | `0` | `1` | `0` | `0/203` | `0/2` |

- `/sitemap.xml`: `HTTP 200` · `<loc>` **`155`건**
- `/robots.txt`: `HTTP 200` · `Sitemap: https://goldmir-95.github.io/sitemap.xml`

---

## 3. 모바일 `390×844` 6대 허브 전체 비교 및 PC `@1280` 비회귀

| 허브 | 총 높이 (Before → After) | 화면 배수 (`÷844`) | `h1` Y | 검색창 Y | 첫 카드 Y | `ovf` | 비고 |
|---|---:|---:|---:|---:|---:|---:|---|
| `/ko/` | `4,610 → 4,610px` | `5.5× → 5.46×` | `774 → 188px` | `#q-inline` `6 → 6px` | `.nh-card` **`1,032 → 446px`** | `0px` | `.nx172b` `#games` 뒤 `1,609px` |
| `/silver-palace/` | `6,441 → 6,441px` | `7.6× → 7.63×` | `130 → 130px` | `#search-input` `162 → 162px` | `.db-card` `697 → 697px` | `0px` | 복사·리딤·`:empty` 복원 |
| `/lol/` | `7,661 → 7,657px` | `9.1× → 9.07×` | `162 → 162px` | `#champ-q` **`1,254 → 654px`** | `.champ-pick` **`571px`** | `0px` | `@390` `pick order:1` · `cmp order:3` |
| `/tft/` | `5,268 → 5,268px` | `6.2× → 6.24×` | `140 → 140px` | `#deck-q` `357 → 357px` | `.tft-tablecard` `347 → 347px` | `0px` | 회귀 없음 |
| `/pokemon/` | `7,596 → 7,596px` | `9.0× → 9.00×` | `158 → 158px` | `#pk-q` `807 → 807px` | `.pk-gift` `439 → 439px` | `-15px` | 회귀 없음 |
| `/arc-raiders/` | **`12,082 → 5,348px`** | **`14.3× → 6.34×`** | `136 → 136px` | `#wq` `612 → 509px` | `.nx-card` `440 → 339px` | `-15px` | 장비 기본 접힘(`open: false`) |

- **PC `@1280` 비회귀 확인**:
  - `/lol/@1280`: `.cmp-card` `order:1` · `.champ-pick` `order:3` (`cmpBeforePick: true`, `ovf: 0px`)
  - `/arc-raiders/@1280`: `.arc-gear-fold` `open: true`, 총 높이 `7,583px`, `ovf: -15px`

---

## 4. `/silver-palace/` 결함 수리 심층 확인

- **단일 따옴표 포함 임무 2종 복사 검증** (`390×844` 및 `1280×800` 동일):
  - `constabulary-safe`: `onclick="copyText(currentShareSummary, '커뮤니티 답변 형식으로 복사했습니다.')"` 정상 유지, 클립보드에 `[실버 팰리스] 강당 금고 비밀번호 — 1209 ... '기록 보관소가 세워진 해' ...` 전문 복사 완료 (`ok: true`).
  - `all-becomes-clear`: 동일하게 `'다른 사람들이 당신의 죽음을 믿게 하려고'` 포함 전문 복사 완료 (`ok: true`).
- **만료 쿠폰 `바로 교환 ↗` 앵커 검증**: `a:not([href])` **0건**, `a[data-coupon-redeem]:not([href])` **0건**, 만료 앵커 2건 모두 `hasHref: true`, `display: "none"`, `aria-hidden: "true"`, `tabindex: "-1"`.
- **`#roster-grid:empty` 복원 확인**: 20명 전체 로드 후 `연소` 필터(4명) 클릭 시 높이가 `390×844`에서 **`2,264 → 440px`**, `1280×800`에서 **`1,002 → 192px`**로 즉시 축소되어 구형 `min-height: 820px` 빈 공간 잔존 없음.

---

## 5. 피클 PR #338 (`190-A`, `36e5de2`) 최신 `source` (`870a7da`) 교차 검증

임시 detached HEAD(`870a7da`)에 `git merge --no-ff --no-commit pr-338-audit` 실행 후 전수 게이트 통과 확인(병합은 실행·커밋하지 않고 원복).

| 검증 항목 | 결과 |
|---|---|
| `eac6b19..870a7da` vs `eac6b19..36e5de2` 파일 중복 | **`0`건** |
| Dry-run merge 충돌 | **`0`건 (`MERGE_EXIT=0`)** |
| `scripts/build.py --clean` / `scripts/check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** |
| `tests/run_js_tests.py` / `tests/verify_images.py` | **전체 통과 / 오류 0 · 경고 0** |
| `pytest tests/189a/ tests/190a/` | **`28 passed, 0 failed`** |
| `tests/188b` / `tests/189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** |
| `scripts/auto_refresh_stale_hubs.py --dry-run --as-of "2026-12-28 17:35"` | **`silver-palace` `checked_at=2026-12-28`, `age_days=0`, `state=fresh`, `due=false`, `refresh_needed=false`** (`lol`·`tft` `age_days=2`, `fresh`) |
| `scripts/audit_seo_schema_rich.py --strict-warnings` | **`status: pass`, `errors: 0`, `warnings: 0`, `infos: 2`** |
| 결합 트리 로컬 Playwright (9뷰포트 × 2회) | **`9/9 PASS`** (`max_cls: 0.0374`, `max_lcp: 472ms`, `ovf <= 0`, `fpErr: 0`, `pageerror: 0`, `/ko/@390` `446px`, `/lol/@390` `654px`, `/arc-raiders/@390` `5,348px`, `/silver-palace/` 복사 2종 OK · `noHref: 0` · 로스터 `2,264 → 440px`) |

- **운영자 승인 시 병합 명령 (참고)**:
  ```bash
  git fetch origin source pull/338/head:pr-338
  git checkout source && git merge --no-ff pr-338
  git push origin source
  ```

---

## 6. 재현 명령

```bash
# 오프라인 / CI 결정적 검증
python3 -m unittest discover -s tests/191c -v

# 라이브 https://goldmir-95.github.io 재실측 포함
NEXA_RUN_LIVE_191C=1 python3 -m unittest discover -s tests/191c -v
```
