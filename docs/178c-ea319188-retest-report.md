# 178-C PR `#314(ea319188)` + `#316·#318~#321` 그랜드 결합 실브라우저 5회 재측정 보고서

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **결합 대상 (Detached Worktree, 기준 `source` `d6fb7c8`)**:
  - 뮤즈 **PR `#314`** 최신 커밋 `ea31918` (`feat(170-176b): 오버레이 미리보기·온보딩·분석 차원·신선도·통합검색 UI 누적`)
  - 피클 **PR `#316` · `#318` · `#319` · `#320` · `#321`**
- **결합 머지 결과**: **6/6 CLEAN (충돌 0건)**
- **빌드·정적 검사 결과**:
  - `python3 scripts/build.py --clean` + `check_build.py`: **콘텐츠 123개 · HTML 162개 · 오류 0 · 경고 0**
  - `python3 tests/verify_images.py`: **허브 15종 · 대표 이미지 18장 · 오류 0 · 경고 0**
- **최종 판정 (`178-C`)**: **❌ HOLD 유지** — `ea319188`만으로 5대 HOLD 경로 + `/ko/@390` CLS(`< 0.1`) 미해소(일부 경로 악화). 뮤즈 `177-B`에서 아래 지목 DOM 요소의 사후 `insertBefore` 제거 또는 고정 높이 예약(`min-height`) 후 재실측 필요.

---

## 1. 실브라우저 Playwright 5회 반복 실측 결과 (Chromium)

| 경로 | 뷰포트 | 판정 | CLS 최댓값 | 5회 실측값 | LCP 최댓값 | 가로 오버플로 | 콘솔/페이지 에러 |
|---|---:|---|---:|---|---:|---:|---:|
| `/lol/` | `390×844` | **HOLD** | **0.8927** | `[0.8927, 0.7802, 0.7802, 0.7802, 0.7802]` | `1,348.0ms` | `0px` | `0` |
| `/lol/` | `1280×800` | **HOLD** | **0.2004** | `[0.2004, 0.2004, 0.2004, 0.2004, 0.2004]` | `976.0ms` | `0px` | `0` |
| `/silver-palace/` | `360×800` | **HOLD** | **0.6966** | `[0.6504, 0.6504, 0.6966, 0.6966, 0.6504]` | `860.0ms` | `0px` | `0` |
| `/tft/` | `390×844` | **HOLD** | **0.4076** | `[0.4076, 0.3657, 0.3657, 0.3657, 0.3657]` | `752.0ms` | `0px` | `0` |
| `/tft/` | `1280×800` | **HOLD** | **0.1669** | `[0.1669, 0.1669, 0.1669, 0.1669, 0.1669]` | `612.0ms` | `0px` | `0` |
| `/ko/` | `390×844` | **HOLD** | **1.0406** | `[1.0398, 1.0398, 1.0406, 1.0406, 1.0398]` | `328.0ms` | `0px` | `0` |

> 참고: LCP(`<= 1,348ms`), 가로 오버플로(`0px`), JS `pageerror`(`0건`)는 전 경로 기준 충족. **유일한 차단 원인은 CLS(`>= 0.1`)**.

---

## 2. 밀림 유발 DOM 요소 정밀 귀인 (뮤즈 `177-B` 수정 타깃)

`PerformanceObserver(layout-shift)` `sources` 실측으로 각 경로의 상위 레이아웃 시프트 유발 요소를 특정했다.

1. **`/ko/@390×844` (`CLS max=1.0406`)**
   - `v=0.8578 @ 344ms` → `SECTION#games.nh-sec.nh-games` (`#games` 상단에 사후 JS로 온보딩·통합검색·신선도 위젯을 `insertBefore`하여 게임 카드 그리드 전체가 아래로 밀림)
   - `v=0.1820 @ 380ms` → `SECTION.nx172b` (`172-B` 신규 위젯 자체가 높이 예약 없이 2차 확장)
2. **`/lol/@390×844` (`CLS max=0.8927`)**
   - `v=0.6066 @ 728ms` → `SECTION#view-mayhem.view` (상단 사후 위젯 삽입으로 메인 뷰 전체 밀림)
   - `v=0.1623 @ 398ms` → `DIV.card.cmp-card`, `DIV.card`
   - `v=0.0112 @ 589ms` → `DIV.cmp-top`, `DIV#slots.slots`, `BUTTON.nx138-chip.nx144-banner-fold`
3. **`/silver-palace/@360×800` (`CLS max=0.6966`)**
   - `v=0.5865 @ 396ms` → `DIV#tools.nx-shell.nx-layout`, `SECTION.lineup`, `BUTTON.nx-tab` (`#tools` 상단 사후 삽입으로 허브 본문 전체 밀림)
4. **`/tft/@390×844` (`CLS max=0.4076`~`0.7754`)**
   - `v=0.7754 @ 371ms` → `DIV.nx-shell.nx-layout`, `SECTION.prerender-summary.nx-card`, `SPAN#tft-sum.tft-slim-meta`
   - `v=0.3657 @ 532ms` → `SECTION#view-decks.nx-panel`

### 권장 수정 방향 (`177-B`)
- 모든 사후 동적 위젯(`nx172b`, 패치 요약, 신선도 바, 온보딩 배너, 통합 검색 바)은 **① 본문 하단(`appendChild`) 배치**, 또는 **② HTML 마크업에 고정 높이(`min-height` / `height` + `contain: layout`) 슬롯을 사전 예약한 뒤 내부만 채우기**, 또는 **③ 우측 하단 플로팅/드로어(`position: fixed`)**로 전환하면 `CLS < 0.05` 달성 가능.

---

## 3. Next.js API · 보안 계약 (`#316·#319·#321`)
- VM 오프라인(`registry.npmjs.org` `EAI_AGAIN`) 제약으로 `npm ci && npm run build && npm run start` 실서버 기동은 CI/로컬 네트워크 환경 최종 확인 항목으로 유지하되, 코드·정적 계약은 전수 확인 완료:
  - `GET /api/search/unified`: 초성 검색 + `HTTP 400` + `HTTP 429` + `Retry-After` + 보안 헤더 7종
  - `POST /api/events/pageview`: `device_class` 4값(`mobile`/`tablet`/`desktop`/`unknown`) 화이트리스트 + UA 원문 미저장
  - `GET/PUT /api/alerts/preferences` & `007_alert_subscriptions.sql`: `email`/`phone` 금지 필드 `HTTP 400` 차단 + RLS 활성화
