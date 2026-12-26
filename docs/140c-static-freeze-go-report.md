# 140-C — 정적 v1 최종 Freeze `--strict` 실브라우저 게이트 리포트 (PR #254 140-B + PR #252 135-A 배너 JSON 결합)

- **판정: NO-GO** — 정적 v1 최종 Freeze 불가(차단 3건 · 경고 1건). **무단 병합(`source`/`main`)·운영 배포 없음 · `dist/**` 미커밋 · PR #254 원본·140-A 브랜치 무수정**
- **기준 `source`**: `7fa6f398cd7eceee0bdc5ee1da67885fb737236d` (2026-12-26 15:50 KST `PR #248~#251` 통합 배포본)
- **검증 대상 결합**: `source` `7fa6f398` + **PR #254(`feat/140b-freeze-defects`, 뮤즈 140-B) `b7baba9c7269a2d91a02464420a4def9d0b02948`** + **PR #252(`feat/135a-curation-and-banner-automation`) `64d71c68d643462015e4098a6c894f5d3d516c56`의 `data/generated/home-alerts-banner.json`** → 테스트 빌드 `dist/data/generated/home-alerts-banner.json` 실배선
- **결합 워크트리**: `/workspace/work/140c-combined` (detached `357be569b0ec190d378e3f8ff7740f6a758f8acc` = `7fa6f398` ← `b7baba9c` `--no-ff` 병합 — **충돌 0**)
  - 빌드: `python3 scripts/build.py --clean` exit 0 · `python3 scripts/check_build.py` → **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0**
  - 배너 JSON: `sha256 c817f776059610c0ee0ad941a7ce184f723dc9bcd141577920c6b7ad533e75c3` · `schema_version 1.0.0` · `kind nexa-home-alerts-banner` · `as_of 2026-12-26T15:00:00+09:00` · `banners` 6개
- **작업 브랜치**: `test/140c-static-freeze-gate` (`base: source`) — `tests/140c/test_140c_freeze_gate.py` · 이 리포트만 커밋
- **검증 도구**: Playwright Chromium headless(로컬 `dist/` 정적 서빙 · Data Dragon 실네트워크) · 4뷰포트 360×800 / 390×844 / 768×1024 / 1280×800 · 라이트/다크
- **테스트**: `tests/140c/test_140c_freeze_gate.py` — **199 passed · 6 failed → NO-GO** (exit 1, `--strict --cls-trials 5 --cls-wait-ms 1200`, 실행 206초 · 2026-12-26 16:45~16:49 KST)
- **산출물**: 게이트 로그 `/workspace/work/140c-data/gate-run.log` · JSON `/workspace/work/140c-data/gate-result.json` · 스크린샷 4장 `/workspace/work/tft-140c-shots/`

```bash
# 140-C 게이트 (결합 빌드 + PR #252 배너 JSON 복사 후)
python3 scripts/build.py --clean && python3 scripts/check_build.py
mkdir -p dist/data/generated && cp /workspace/work/140c-data/home-alerts-banner.json dist/data/generated/home-alerts-banner.json
LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
  python3 tests/140c/test_140c_freeze_gate.py \
    --dist /workspace/work/140c-combined/dist \
    --shots /workspace/work/tft-140c-shots \
    --json /workspace/work/140c-data/gate-result.json \
    --strict --cls-trials 5 --cls-wait-ms 1200
python3 -m pytest tests/140c/ -q   # 1 passed (리포트·판정 기록 확인용 경량 진입점)
```

> 이 컨테이너에서는 Playwright Chromium 이 `libnspr4` 를 못 찾아 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu` 가 필요합니다(GitHub Actions Ubuntu 에서는 불필요). 스크립트는 140-B·배너 JSON 이 없는 빌드에서 종료 코드 2로 멈춥니다.

---

## 0. 결론 요약

| 검증 항목(보드 140차 §3) | 결과 | 실측 |
|---|---|---|
| PC CLS `/tft/@1280` `/my/@1280` `< 0.1` | **FAIL** | `/tft/@1280` **0.0553** PASS(라이트·다크 동일) · `/my/@1280` **0.1334** FAIL — §1 |
| CLS 유지: `/lol/`·`/pokemon/`·`/codes/`·`/tft/@390`·`/my/@390` | **FAIL** | `/tft/@390` **0.0723** · `/lol/@390` **0.0892** · `/pokemon/@390` **0.0075** · `/my/@390` **0.2087 FAIL** · `/codes/@390` **0.5792(1/5) FAIL** — §1 |
| 4뷰포트 × 라이트/다크 TFT CLS | **PASS** | 360 0.0742 · 390 0.0723 · 768 0.0712 · 1280 0.0553 (라이트=다크, 5회 반복 max) — §1 |
| 다크 활성 서브탭 대비 `>= 4.5:1` | **PASS** | **7.93:1** (`rgb(255,255,255)` on `rgb(91,47,196)` `#5b2fc4`) — 4뷰포트 동일 — §2 |
| 라이트 `.tft-patch-badge` / `.dk-star` 대비 `>= 4.5:1` | **PASS** | **6.35:1** / **6.35:1** (`#fff` on `rgb(122,90,26)` `#7a5a1a`) — §2 |
| 핵심 15종 AA + 전체 텍스트 스캔 | **PASS** | 4뷰포트 × 라이트/다크 **8/8** 미달 0건 (라이트 최소 4.89 · 다크 최소 5.34 · 전체 스캔 0건) — §2 |
| 깨진 이미지 0 (공식 시너지 아이콘 21/21) | **PASS** | 빌드 HTML 21종 = DOM 21종 **21/21 로드** · HTTP 200 21/21 · 전 덱 확장 후 노드 80 · 보임 396 broken 0 — §3 |
| 가로 스크롤 0 · 콘솔/페이지 에러 0 | **PASS** | 7개 페이지 × 4뷰포트 **28/28** `scrollWidth=clientWidth` · console.error 0 · pageerror 0 · 이미지 실패 0 — §3 |
| `/silver-palace/` 360×800·390×844 검색 입력 `bottom <= vh` | **PASS** | top **162** · bottom **216** ≤ 800/844 · `ㅅㄱㅅㅎ` → 검색 탭 전환 · 결과 3건 — §4 |
| `/lol/` 390·1280 증강 3택 비교기 첫 화면/최상단 즉시 접근 | **PASS** | 390 top **404**/vh 844 · 1280 top **496**/vh 800 · 서브탭 간격 **26px** · 첫 버튼 fold 안 (`챔피언 바꾸기`·`예시로 체험`) — §5 |
| `/ko/` 홈 배너 JSON 렌더 · 닫기 새로고침 유지 | **PASS** | JSON 200 · 배너 3개(제목·D-day·href 일치·닫기 44×44) · 닫기 3→2 · 새로고침 후 닫은 배너 미노출 · 24h 후 재노출 — §6 |
| 쿠폰 원클릭 복사 토스트(`aria-live="polite"`) | **FAIL(계약)** | 135-A 실 JSON `banners[]`에 `code` 필드 없음 → 복사 버튼 미렌더(링크만) · **픽스처 JSON에서는 PASS** (토스트 `aria-live=polite`·`role=status`·클립보드 `PJ2KEBRAYSRM`) — §6.2~6.3 |
| 배너 방어(JSON 없음/손상) | **PASS** | 404·손상 JSON → 배너 0개 · pageerror 0 · JS console.error 0 — §6.5 |
| 스크린샷 4장 | 저장 | `/workspace/work/tft-140c-shots/` — §7 |

**차단 결함 요약**

| ID | 심각도 | 항목 | 실측 | 성격 |
|---|---|---|---|---|
| **B-1** | P0(Freeze 차단) | `/my/` CLS ≥ 0.1 (전 4뷰포트) | 1280 **0.1334** · 390 **0.2087** · 768 **0.2033** · 360 **0.1873** | 기존 결함 — base `7fa6f398` 동일 · 140-B CLS 예약이 `.of-today` 미커버 |
| **B-2** | P0(Freeze 차단) | 135-A `banners[]` ↔ 140-B `normalizeBanner` 계약 불일치로 **쿠폰 원클릭 복사 미배선** | 실 JSON 쿠폰 카드 `coupon-expiring:genshin:PJ2KEBRAYSRM`에 `code` 없음 → `<a href="/codes/">`만 렌더 · 복사 버튼 0 | 통합 계약 결함(135-A/140-B/140-A 연동) |
| **B-3** | P1(Freeze 차단·기존) | `/codes/` CLS 간헐 폭증 | 390 **0.5792** (2/8 · 게이트 1/5) · 1280 **0.5227** (2/8) | 기존 결함 — base 390 4/8 · 1280 1/8 동일 · `prerender-summary` 제거 시프트 |
| **W-1** | P2(경고) | `/lol/@390` CLS 여유 축소 | combined **0.0892** (base **0.0548**) · 초기 3회 반복서 0.1412 1회 관측 | 140-B 모바일 CSS 영향 — 임계 0.1 이내 |

---

## 1. CLS `< 0.1` 실측 (PerformanceObserver `layout-shift`, `hadRecentInput` 제외)

측정법: 새 브라우저 컨텍스트(콜드) → `add_init_script` 로 `layout-shift` 누적(`buffered: true`) → `load` 후 **1200ms** 관측 → 반복 **5회** 중 **최댓값**으로 판정(기본값 3회, Freeze 실행은 `--cls-trials 5`). TFT 다크는 첫 페인트 전 `localStorage['nexa:tft:theme']='dark'` 로 저장 테마를 켜서 클릭 입력(`hadRecentInput`) 간섭 없이 측정(5/5 `data-theme="dark"` 확인).

### 1.1 게이트 실측 (5회 반복 · max)

| 페이지 | 뷰포트 | 테마 | 5회 실측 | max | 판정 |
|---|---|---|---|---|---|
| `/tft/` | 360×800 | light / dark | 0.0742×5 / 0.0742×4+0.0 | **0.0742** | PASS |
| `/tft/` | 390×844 | light / dark | 0.0723×5 / 0.0723×5 | **0.0723** | PASS |
| `/tft/` | 768×1024 | light / dark | 0.0712×5 / 0.0712×4+0.0 | **0.0712** | PASS |
| `/tft/` | 1280×800 | light / dark | 0.0553×5 / 0.0553×5 | **0.0553** | PASS |
| `/my/` | 360×800 | light | 0.1873×5 | **0.1873** | **FAIL** |
| `/my/` | 390×844 | light | 0.2087, 0.0, 0.2087, 0.2087, 0.0 | **0.2087** | **FAIL** |
| `/my/` | 768×1024 | light | 0.2033, 0.0, 0.2033×3 | **0.2033** | **FAIL** |
| `/my/` | 1280×800 | light | 0.1334×5 | **0.1334** | **FAIL** |
| `/lol/` | 390×844 | light | 0.0892, 0.0, 0.0892, 0.0, 0.0892 | **0.0892** | PASS |
| `/lol/` | 1280×800 | light | 0.0229×4+0.022 | **0.0229** | PASS |
| `/pokemon/` | 390×844 | light | 0.0075×5 | **0.0075** | PASS |
| `/pokemon/` | 1280×800 | light | 0.0072~0.0083 | **0.0083** | PASS |
| `/codes/` | 390×844 | light | 0.0, 0.0, **0.5792**, 0.0, 0.0 | **0.5792** | **FAIL** |
| `/codes/` | 1280×800 | light | 0.0×5 | **0.0000** | PASS(간헐) |

### 1.2 반복 빈도(n=8) + base `7fa6f398` 대조 (제외: 140-B)

| 조합 | combined `357be569` (n=8) | base `7fa6f398` (n=8) | 해석 |
|---|---|---|---|
| `/my/@1280` | **8/8** 0.1334 | 4/8 0.1334 | 기존 · 140-B 미해소 |
| `/my/@390` | **5/8** 0.2087 | 7/8 0.2087 | 기존 · 140-B 미해소 |
| `/my/@768` | **8/8** 0.2033 | 8/8 0.2033 | 기존 · 140-B 미해소 |
| `/my/@360` | **6/8** 0.1873 | 7/8 0.1873 | 기존 · 140-B 미해소 |
| `/codes/@390` | **2/8** 0.5792 | 4/8 0.5792 | 기존 · 간헐 |
| `/codes/@1280` | **2/8** 0.5227 | 1/8 0.5227 | 기존 · 간헐 |
| `/lol/@390` | 0/8 0.0892 | 0/8 0.0557 | 140-B 후 0.035 상승(임계 내) — W-1 |
| `/lol/@1280` | 0/8 0.0229 | 0/8 0.0229 | 동일 |
| `/tft/@390` | 0/8 0.0723 | 0/8 0.0723 | 동일 · 140-B 전후 값 같음 |
| `/tft/@1280` | 0/8 0.0553 | 0/8 0.0553 | 동일 |
| `/pokemon/@390` · `@1280` | 0/8 0.0075 · 0.0083 | 0/8 0.0075 · 0.0104 | 동일 |

### 1.3 시프트 원인 (PerformanceObserver `sources`)

- **TFT (PASS, 0.0553~0.0742)**: `SECTION.nx-panel` / `DIV.deck` / `SPAN.ico` 가 t≈150~500ms 에 자리 잡는 1회성 시프트. 예: `@1280` 0.0553(t≈390ms) · `@390` 0.0723(`nx-panel` y 284→376 · h 560→468). 140-B 의 `min-height` 예약 적용 전후 값이 동일하다(잔여 시프트는 유닛 아이콘 치수 확정분).
- **MY (FAIL, B-1)**: `SECTION.of-card.of-today` 가 **166→381px(@1280)** · **153→346px(@390)** 로 커지며 아래 `DIV.nx-panel`(297→220px @1280 · 427→364px @390)을 밀어낸다. t≈68~146ms, 4뷰포트 동일 양상.
  - 원인: `renderOneFlowMy()` 가 `#of-scope` · `#of-coupons` · `#of-patches`(임박 패치·점검, 실측 h **172px@1280** · **124px@390**)를 늦게 채워·노출하면서 `.of-today` 높이가 커진다.
  - 140-B 는 `#of-fav-row{min-height:52px}` · `#fav-grid{96px}` · `#recent-list{48px}` · `#ov-codes,#ov-events{48px}` 만 예약했고 **`.of-today` / `#of-scope` / `#of-patches` 는 예약하지 않았다**.
  - 제안 수정(140-B): 다크/라이트 공통으로 `#of-scope{min-height:54px}`(≤480 50px) · `#of-patches{min-height:172px}`(≤480 124px) 예약, 또는 `renderOneFlowMy()` 가 첫 페인트 전에 완료되도록 `of-today` 초기 HTML 을 서버(빌드)에서 렌더. 수정 후 `--cls-trials 5` 로 재검증.
- **/codes/ (FAIL, B-3)**: `SECTION.prerender-summary.nx-card`(y 470 · h 283px)가 t≈70ms 에 **0/0 으로 제거**되고 `.co-toolbar` y 356→460 · `.nx-cb` h 28→269 · `ASIDE.nx-rail` 제거 → **0.5792**. base 에서도 4/8 재현 — 140-B 무관 기존 결함. 프리렌더 요약을 제거할 때와 같은 높이를 예약하거나, JS 렌더 결과를 서버(빌드)에서 동일 구조로 출력해야 한다.
- **/lol/ (W-1)**: 140-B 후 `@390` 0.0548 → 0.0892 (`section.view` y 252→324 · h 592→520, 내부 `card` h 41 제거). 5회 반복·8회 반복 모두 0.1 미만이나, 초기 3회 반복 실행에서 **0.1412 가 1회** 관측됐다(임계 여유 0.011). `#view-mayhem` flex order·모바일 strip 압축이 초기 레이아웃 변동을 키웠는지 확인 필요.

---

## 2. WCAG AA 대비 `>= 4.5:1` (TFT 4뷰포트 × 라이트/다크)

측정: 15개 핵심 텍스트 선택자 + `body *` 직접 텍스트 노드 전수 스캔(큰 글씨 24px/18.66px+700 은 3:1 기준, 그 외 4.5:1) · 실제 계산 스타일 색·부모 배경 alpha 합성 기준.

| 선택자 | 라이트 | 다크 |
|---|---:|---:|
| `.tft-slimhead h1 em` | 8.20 | 15.97 |
| `.tft-slim-meta` | 4.89 | 5.34 |
| **`.tft-patch-badge`** | **6.35** | 8.16 |
| `.tft-patch-link` | 8.20 | 15.97 |
| **`.dk-star`** | **6.35** | 8.16 |
| **`.tft-subtabs button[aria-pressed="true"]`** | 7.93 | **7.93** |
| `.tft-subtabs button[aria-pressed="false"]` | 8.39 | 7.27 |
| `#deck-q` | 17.44 | 15.70 |
| 덱명 | 18.69 | 16.70 |
| 덱 순번 | 7.51 | 6.34 |
| 티어 배지 | 8.95 | 13.75 |
| 지표 값 | 8.95 | 13.75 |
| 지표 라벨 | 7.51 | 6.34 |
| 시너지 배지 | 6.73 | 6.45 |
| 덱 헤더 라벨 | 7.00 | 6.12 |

- 4뷰포트(360/390/768/1280) 실측값 동일 · **핵심 15종 미달 0종**(라이트 최소 4.89 · 다크 최소 5.34).
- **전체 텍스트 스캔 미달 0건** × 8조합(라이트/다크 × 4뷰포트).
- 핵심 색: 다크 활성 서브탭 `rgb(255,255,255)` on `rgb(91,47,196)` **7.93** (133-C 2.72 → 해소) · 라이트 `.tft-patch-badge`/`.dk-star` `rgb(255,255,255)` on `rgb(122,90,26)` **6.35** (133-C 3.21/2.86 → 해소) · 다크 배지 `rgb(23,18,42)` on `rgb(200,170,110)` 8.16.

---

## 3. 이미지 · 가로 스크롤 · 콘솔/페이지 에러

- **페이지 스윕 7개(`/ko/` `/tft/` `/my/` `/lol/` `/pokemon/` `/codes/` `/silver-palace/`) × 4뷰포트 = 28/28**: 로드 200 · `documentElement.scrollWidth <= clientWidth` · console.error **0** · pageerror **0** · 실패 이미지 요청 0 · 비200 이미지 응답 0 · `complete && naturalWidth===0` **0**.
- **TFT**: 보이는 `<img>` **153/153** 로드(`pending 0`) — 4뷰포트 전부. `autoFail`·`nxsFailed`·`.is-broken` 0.
- **공식 시너지 아이콘 21/21**: 빌드 `dist/tft/index.html` 내 `tft-trait/*.png` 고유 **21종** = 전 덱 확장 후 DOM 고유 **21종** · 로드 **21/21** · HTTP 200 **21/21** · 노드 80개 · 확장 후 보임 이미지 396개 broken 0 · console/pageerror 0.
- **지연 로딩 심층 스크롤**: `/lol/` 390·1280 **271/271** ok · `/silver-palace/` 1280 42/42 ok · 390 26/41(15개는 뷰포트 밖 `loading=lazy` data URI 미요청 — **broken 0**).

---

## 4. 실버 팰리스 첫 화면 3초 컷 (`/silver-palace/`)

| 뷰포트 | `#search-input` | `.sp-mission-search` 블록 | 판정 |
|---|---|---|---|
| 360×800 | 단일(1) · visible · top **162** · bottom **216** ≤ vh 800 | top 162 – bottom 268 | **PASS** |
| 390×844 | 단일(1) · visible · top **162** · bottom **216** ≤ vh 844 | top 162 – bottom 268 | **PASS** |

- `ㅅㄱㅅㅎ` 입력 → 검색 탭 `aria-selected="true"` 전환 · `#mission-list` **3건** 렌더(2뷰포트 동일).
- 가로 스크롤 0(360/360 · 390/390) · console.error 0 · pageerror 0.
- 133-C 의 360/390 하단 잘림(821→875px) 해소: 검색 입력이 히어로 배너 최상단으로 이동.

## 5. LoL 첫 화면 3초 컷 (`/lol/` 증강 3택 비교기)

| 뷰포트 | 활성 탭 | 비교기 top → bottom (vh) | 서브탭 bottom → top 간격 | 첫 화면 버튼 | 판정 |
|---|---|---|---|---|---|
| 390×844 | `tab-mayhem` aria-selected=true | **404** → 902 (844) · h 499 | 378 → 404 = **26px** | `챔피언 바꾸기` 425–484 · `예시로 체험` | **PASS** |
| 1280×800 | `tab-mayhem` aria-selected=true | **496** → 938 (800) · h 442 | 470 → 496 = **26px** | `챔피언 바꾸기` 511–555 · `예시로 체험` | **PASS** |

- 133-C 비교기 top 7,841~15,784px → **404/496px** (서브탭 바로 아래 최상단, DOM·앵커 유지한 flex order 재배치).
- 가로 스크롤 0 · console.error 0 · pageerror 0.

## 6. 홈 알림 배너 E2E (`/ko/` × `home-alerts-banner.json`)

### 6.1 실데이터(PR #252 JSON) 렌더 — PASS
- `GET /data/generated/home-alerts-banner.json` **200** · `.nx138-routine` 스트립 안 `.nx140-banner[data-component="HomeAlertBanner"]` **3개**(상위 3 = `banners[0..2]`) — 1280·390 동일.
  1. `genshin · 원신 PJ2KEBRAYSRM 만료 임박 D-3` → `href="/codes/"`
  2. `lol · LoL 증바람 27.1 패치 예정 D-12` → `href="/lol/"`
  3. `tft · TFT 19.3 패치 예정 D-12` → `href="/tft/"`
- 각 배너 닫기 버튼 `aria-label="… 배너 닫기"` · **44×44px** · 가로 스크롤 0 · console/pagerror 0.

### 6.2 쿠폰 원클릭 복사 — **FAIL (B-2 계약 불일치)**
- 135-A `banners[]` 카드 계약 필드(`docs/135a-curation-and-banner-automation.md` §2.4): `{id, type, priority, badge, dday, title, subtitle, game, game_hub, href, flags}` — **`code` 없음**.
- 실 JSON 쿠폰 배너 `coupon-expiring:genshin:PJ2KEBRAYSRM` 은 `title` 안에 코드 문자열만 있고 `code` 필드가 없다 → 140-B `normalizeBanner` 의 `code = b.code || b.coupon || b.coupon_code || b.couponCode || ""` 가 빈 값 → **복사 버튼(`<button>`·`<code>`) 0개**, `<a href="/codes/">` 링크만 렌더. `badge`·`subtitle` 도 소비되지 않는다.
- **픽스처 JSON(`banners[].code="PJ2KEBRAYSRM"`) 에서는 전 경로 PASS**:
  - `BUTTON.nx140-banner-main` + `<code>PJ2KEBRAYSRM</code>` + `aria-label="… 쿠폰 PJ2KEBRAYSRM 복사"` 렌더, code 없는 배너는 `<a href="/lol/">`.
  - 클릭 → `.nx138-toast` `role="status"` `aria-live="polite"` · 문구 `쿠폰 코드 복사됐어요` · opacity 1 노출 · 클립보드 `PJ2KEBRAYSRM`.
- 해소안: (a) 140-A `build.py` 연동 시 `sections.coupons_expiring[]`/`coupons_unverified_expiring[]` 의 `code` 를 해당 배너 카드에 주입(또는 135-A `banners[]` 에 `code` 추가) + `subtitle`/`badge` 소비, 또는 (b) 140-B `normalizeBanner` 가 135-A 계약(`type` 이 `coupon_` 로 시작하면 `sections`·`title` 에서 코드 추출)을 직접 읽도록 맞춘다. 계약 문서 한쪽으로 필드명을 통일해야 한다.

### 6.3 닫기 상태 새로고침 유지 · 24h 만료 — PASS
- 첫 배너 닫기 → 배너 **3→2** · `localStorage['nexa:home-banner-dismiss:v1']` = `{"coupon-expiring:genshin:PJ2KEBRAYSRM":{"t":…,"serviceDate":""}}`.
- 새로고침 → 닫은 배너 **미노출** · localStorage 유지 · 다음 배너가 채워져 **3개**(LoL 패치 · TFT 패치 · TFT 최신 업데이트).
- 해당 항목 `t` 를 25시간 전으로 바꿔 새로고침 → 닫은 배너 **재노출**.

### 6.4 방어(JSON 없음 404 · 손상 JSON) — PASS
- 404: 배너 0개 · 가로 스크롤 0 · pageerror 0 · JS console.error 0(브라우저 리소스 404 로그 1건만).
- `{bad json`: 배너 0개 · pageerror 0 · console.error 0.

## 7. 스크린샷 4장 (`/workspace/work/tft-140c-shots/`)

| 파일 | 뷰포트 | 크기 |
|---|---|---:|
| `/workspace/work/tft-140c-shots/tft-light-1280-freeze.png` | 1280×800 · `/tft/` 라이트 | 201,491 B |
| `/workspace/work/tft-140c-shots/silver-mobile-390-fold.png` | 390×844 · `/silver-palace/` | 105,172 B |
| `/workspace/work/tft-140c-shots/lol-desktop-1280-fold.png` | 1280×800 · `/lol/` | 186,962 B |
| `/workspace/work/tft-140c-shots/home-banner-1280.png` | 1280×800 · `/ko/` 배너 3개 | 797,357 B |

---

## 8. 최종 판정 — **NO-GO**

**GO 조건**: `tests/140c/test_140c_freeze_gate.py --strict` 가 **FAIL 0**(= 199+ passed, 0 failed). 현재 **6 FAIL**.

1. **B-1 (P0) `/my/` CLS** — 1280 0.1334 · 390 0.2087 · 768 0.2033 · 360 0.1873 (5회 반복 max, n=8 빈도 5~8/8). base `7fa6f398` 동일 — 140-B CLS 예약이 `.of-today`(`#of-scope`·`#of-coupons`·`#of-patches`)를 덮지 못했다. 보드 §3 의 `/my/@1280`·`/my/@390` `< 0.1` 미달.
2. **B-2 (P0) 135-A ↔ 140-B 배너 계약** — 135-A 실 JSON `banners[]` 에 `code` 가 없어 쿠폰 원클릭 복사 버튼·토스트가 실데이터에서 도달 불가(링크만 렌더). 140-B 복사·토스트 기전 자체는 픽스처에서 정상(`aria-live="polite"`·클립보드 확인). 계약 정렬(140-A 빌드 연동 주입 또는 140-B 정규화 확장) 필요.
3. **B-3 (P1) `/codes/` CLS 간헐 폭증** — 390 0.5792(2/8·게이트 1/5) · 1280 0.5227(2/8). base 동일 재현(기존 결함). `prerender-summary` 제거 시프트.
4. **W-1 (P2) `/lol/@390`** — 0.0892 (base 0.0548) · 초기 실행서 0.1412 1회. 임계 내이나 여유 축소.

**통과 확인(회귀 없음)**: TFT CLS 4뷰포트×양테마(0.0553~0.0742) · AA 대비 토큰 3종(7.93 / 6.35 / 6.35)와 전체 스캔 0 · 공식 시너지 아이콘 21/21 · 가로 스크롤/콘솔/페이지 에러 0 · 실버 3초 컷(입력 bottom 216) · LoL 비교기 첫 화면(404/496, 간격 26px) · 홈 배너 렌더/닫기 유지/방어/복사 기전(픽스처).

**무단 병합·운영 배포 없음.** 이 브랜치(`test/140c-static-freeze-gate`)는 `tests/140c/test_140c_freeze_gate.py` 와 이 리포트만 커밋하며 `dist/**` 는 커밋하지 않는다.
