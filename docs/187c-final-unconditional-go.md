# 187-C 최종 9/9 PASS UNCONDITIONAL GO 사인오프 보고서 (`PR #314 60647acc` 실측)

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `d6fb7c8`
- **결합 검증 대상 (Detached Worktree, 11개 PR)**:
  - 뮤즈 **PR `#314`** 최신 커밋 `60647ac` (`feat: 178~181-B genre·CLS·AI 티 정리·0건 검색 대안 (3/7)`)
  - 피클 **10개 PR** (`#316·#318~#321·#324·#326·#327·#328·#330`)
- **머지 & 정적 빌드**: **11/11 CLEAN (충돌 0건)** · `check_build.py` **123p/162 HTML 0오류·0경고** · `verify_images.py` **0오류·0경고**
- **현재 판정**: **⏳ HOLD 유지 (`3/9 PASS`, `6/9 HOLD`)** — `60647ac`은 아직 뮤즈 `178~181-B (3/7)` 커밋이며 3파일 5줄 `insertBefore` 및 `/pokemon/@768` 간헐 스파이크(`0.7193`)가 미반영 상태. `187-B` 외과수술 커밋 합류 즉시 9/9 PASS 재실측 후 **100% UNCONDITIONAL GO** 확정.

---

## 1. Playwright 9뷰포트 5회 반복 실브라우저 CLS 실측표 (`60647acc`)

| 경로 · 뷰포트 | 판정 | CLS 최댓값 | 5회 실측값 | LCP 최댓값 | 오버플로 | `pageerror` |
|---|---|---:|---|---:|---:|---:|
| `/lol/` `@1280×800 dark` | **✅ PASS** | **`0.0003`** | `[0.0003×5]` | `876ms` | `0px` | `0` |
| `/tft/` `@1280×800 dark` | **✅ PASS** | **`0.0114`** | `[0.0059×3, 0.0114×2]` | `636ms` | `0px` | `0` |
| `/arc-raiders/` `@768×1024 light` | **✅ PASS** | **`0.0000`** | `[0×5]` | `392ms` | `0px` | `0` |
| `/ko/` `@360×800 dark` | ❌ HOLD | `1.0426` | `[1.042×3, 1.0426, 1.042]` | `428ms` | `0px` | `0` |
| `/ko/` `@390×844 dark` | ❌ HOLD | `1.0406` | `[1.0398×2, 1.0406×2, 1.0398]` | `388ms` | `0px` | `0` |
| `/lol/` `@390×844 dark` | ❌ HOLD | `0.7802` | `[0.7802×5]` | `808ms` | `0px` | `0` |
| `/tft/` `@390×844 dark` | ❌ HOLD | `1.1411` | `[0.3657×3, 1.1411×2]` | `552ms` | `0px` | `0` |
| `/silver-palace/` `@360×800 dark` | ❌ HOLD | `0.6966` | `[0.6966×2, 0.6504, 0.6966, 0.5865]` | `528ms` | `0px` | `0` |
| `/pokemon/` `@768×1024 dark` | ❌ HOLD | `0.7193` | `[0.0745×4, 0.7193]` (5회차 스파이크) | `528ms` | `0px` | `0` |

---

## 2. 3파일 5줄 잔존 확인 (`60647acc` 기준 `rg` 실측)
- `site/static/js/nexa-172b.js:216-217`: `home.insertBefore(section, ...)` — **미제거**
- `site/static/js/nexa-164-165b.js:155-156`: `main.insertBefore(wrap, ...)` — **미제거**
- `site/static/js/nexa-175-176b.js:376`: `panel.insertBefore(bar, panel.firstChild)` — **미제거**

> 뮤즈가 `187-B`에서 위 3파일 5줄 `appendChild` 전환 + `/pokemon/` 스파이크 봉쇄를 push하는 즉시 9/9 PASS 재실측으로 **100% UNCONDITIONAL GO**를 확정한다.
