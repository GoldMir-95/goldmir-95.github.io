# 185-C 모바일 CLS (`0.69~1.14`) 정밀 귀인 & 11-PR (`4204418` + `#330`) 실측 보고서

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **결합 대상 (Detached Worktree, 11개 PR, 기준 `source` `d6fb7c8`)**:
  - 뮤즈 **PR `#314`** 최신 커밋 `4204418` (`feat: 178~181-B genre·CLS·AI 티 정리·0건 검색 대안 (1/7)`)
  - 피클 **PR `#330`** (`684b0da`, `182-A`: 007 롤백 절 보강 · ANANTA 검증기 홈 링크 기준선 패치) + `#316·#318~#321·#324·#326·#327·#328`
- **머지 & 정적 게이트**: **11/11 CLEAN (충돌 0건)** · `check_build.py` **123p/162 HTML 0오류·0경고** · `verify_images.py` **0오류·0경고**

---

## 1. 9개 뷰포트 5회 반복 실브라우저 CLS 실측표 (`4204418`)

| 경로 · 뷰포트 | 판정 | CLS 최댓값 | 5회 실측값 | LCP 최댓값 | 오버플로 | `pageerror` | 최상위 밀림 노드(점수) |
|---|---|---:|---|---:|---:|---:|---|
| `/lol/` `@1280×800 dark` | **✅ PASS** | **`0.0003`** | `[0.0003×5]` | `796ms` | `0px` | `0` | `-` |
| `/tft/` `@1280×800 dark` | **✅ PASS** | **`0.0114`** | `[0.0114, 0.0059×4]` | `656ms` | `0px` | `0` | `-` |
| `/arc-raiders/` `@768×1024 light` | **✅ PASS** | **`0.0000`** | `[0×5]` | `348ms` | `0px` | `0` | `-` |
| `/ko/` `@360×800 dark` | **❌ HOLD** | **`1.0426`** | `[1.042, 1.0426×2, 1.042, 1.0426]` | `388ms` | `0px` | `0` | `SECTION#games.nh-sec (0.8500)` |
| `/ko/` `@390×844 dark` | **❌ HOLD** | **`1.0406`** | `[1.0398×2, 1.0406, 1.0398, 1.0406]` | `284ms` | `0px` | `0` | `SECTION#games.nh-sec (0.8578)` |
| `/lol/` `@390×844 dark` | **❌ HOLD** | **`0.7802`** | `[0.7802×5]` | `716ms` | `0px` | `0` | `SECTION#view-mayhem.view (0.6066)` |
| `/tft/` `@390×844 dark` | **❌ HOLD** | **`1.1411`** | `[0.3657×3, 1.1411, 0.3657]` | `524ms` | `0px` | `0` | `SECTION#view-decks.nx-panel (0.3657)` |
| `/silver-palace/` `@360×800 dark` | **❌ HOLD** | **`0.6966`** | `[0.6966, 0.5865, 0.6966×3]` | `492ms` | `0px` | `0` | `DIV#tools.nx-shell (0.5865)` |
| `/pokemon/` `@768×1024 dark` | **❌ HOLD** | **`0.7341`** | `[0.0596, 0.7341, 0.0596×3]` | `472ms` | `0px` | `0` | `DIV#rank-rows (0.0553)` + 간헐 스파이크 |

---

## 2. 뮤즈 `185-B` 원샷 해소 대상 (정확한 JS 3파일 5줄)
`4204418`은 `178~181-B (1/7)` 첫 커밋이라 아래 상단 사후 `insertBefore`가 아직 남아 있음:
1. **`site/static/js/nexa-172b.js:216-217`** (`home.insertBefore`) → **`home.appendChild(section)`** (`/ko/@360·@390` `1.04 → < 0.05`)
2. **`site/static/js/nexa-164-165b.js:155-156`** (`main.insertBefore`) → **`main.appendChild(wrap)`** (`/lol/@390`, `/tft/@390`, `/silver-palace/@360` `0.69~1.14 → < 0.05`)
3. **`site/static/js/nexa-175-176b.js:376`** (`panel.insertBefore`) → **`panel.appendChild(bar)`**
4. *(보조)* `site/extra/lol/index.html:1675` (`m.insertBefore`) 및 `/pokemon/` `#pk-count`/`#rank-rows` 초기 `min-height` 예약.
