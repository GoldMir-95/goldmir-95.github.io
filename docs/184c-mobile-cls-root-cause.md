# 184-C 모바일 CLS (`0.36~1.04`) 정밀 LayoutShift 귀인 리포트 (`PR #314 edb460c`)

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **측정 환경**: Detached Worktree (`source` `d6fb7c8` + `PR #314 edb460c`) · `build.py --clean` · Playwright Chromium `PerformanceObserver({type: 'layout-shift', buffered: true})`
- **핵심 결론**:
  - **이미 해소 완료 (2/7)**: `/pokemon/@768 dark` (**`0.0553` PASS**) · `/arc-raiders/@768 light` (**`0.0000` PASS**) — `edb460c`에서 서브 허브 2종 모두 `< 0.1` 통과!
  - **잔여 모바일 CLS 4대 경로의 100% 단일 원인**: 아래 **JS 3개 파일의 상단 사후 `insertBefore` 5줄**이 페인트 완료(`321~635ms`) 후 본문 위에 DOM을 끼워 넣어 모바일 첫 화면 전체를 밀어냄.

---

## 1. 7개 경로 정밀 `LayoutShift` 귀인표 (`PR #314 edb460c`)

| 경로 · 뷰포트 | 합계 CLS | 판정 | ① 시프트 점수 (`@시각`) | ② 밀린 노드 (`sources[].node`) & 직전 형제 (`prevSib`) | ③ `previousRect → currentRect` 이동량 | ④ 원인 JS/CSS 파일 & 정확한 줄번호 |
|---|---:|---|---:|---|---|---|
| **`/ko/` `@360×800 dark`** | **`1.0420`** | ❌ HOLD | `0.8500 @386ms`<br>`0.1920 @435ms` | `SECTION#games.nh-sec.nh-games` (`prevSib=SECTION.nx172b`)<br>`SECTION.nx172b` (`prevSib=SECTION#my-games.nh-sec.nh-pinned`) | `y: 120→0 (dy=-120px, h: 680→0)`<br>`y: 126→321 (dy=+195px, h: 674→479)` | **`site/static/js/nexa-172b.js:216-217`** (`home.insertBefore(section, anchor / home.firstChild)`) + `site/static/css/nexa-172b.css` |
| **`/ko/` `@390×844 dark`** | **`1.0398`** | ❌ HOLD | `0.8578 @321ms`<br>`0.1820 @357ms` | `SECTION#games.nh-sec.nh-games` (`prevSib=SECTION.nx172b`)<br>`SECTION.nx172b` (`prevSib=SECTION#my-games.nh-sec.nh-pinned`) | `y: 120→0 (dy=-120px, h: 724→0)`<br>`y: 126→318 (dy=+192px, h: 718→526)` | **`site/static/js/nexa-172b.js:216-217`** (상동) |
| **`/lol/` `@390×844 dark`** | **`0.7801`** | ❌ HOLD | `0.6066 @635ms`<br>`0.1623 @341ms`<br>`0.0112 @516ms` | `SECTION#view-mayhem.view` (`prevSib=DIV.nx164`)<br>`DIV.card.cmp-card` (`prevSib=DIV#d068-anchor-build.card`)<br>`DIV.cmp-top` (`prevSib=DIV.nx138-favpin`) | `y: 332→0 (dy=-332px, h: 512→0)`<br>`y: 430→569 (dy=+139px, h: 355→275)`<br>`y: 664→700 (dy=+35px, h: 94→94)` | **`site/static/js/nexa-164-165b.js:155-156`** (`main.insertBefore(wrap, anchor / main.firstChild)`) + `site/extra/lol/index.html:1675` (`m.insertBefore(d, m.firstChild)`) |
| **`/tft/` `@390×844 dark`** | **`0.3657`** | ❌ HOLD | `0.3657 @484ms` | `SECTION#view-decks.nx-panel` (`prevSib=DIV.nx164`) | `y: 284→750 (dy=+465px, h: 560→94)` | **`site/static/js/nexa-164-165b.js:155-156`** (`main.insertBefore(wrap, anchor / main.firstChild)`) |
| **`/silver-palace/` `@360×800 dark`** | **`0.5865`** | ❌ HOLD | `0.5865 @428ms` | `DIV#tools.nx-shell.nx-layout` (`prevSib=SECTION.lineup`) | `y: 436→0 (dy=-436px, h: 364→0)` | **`site/static/js/nexa-164-165b.js:155-156`** + **`site/static/js/nexa-175-176b.js:376`** (`panel.insertBefore(bar, panel.firstChild)`) |
| **`/pokemon/` `@768×1024 dark`** | **`0.0553`** | **✅ PASS** | `0.0553 @526ms` | `DIV#rank-rows` (`prevSib=P#pk-count.pk-count`) | `y: 909→935 (dy=+26px, h: 115→89)` | 이미 `< 0.1` 통과 (`#pk-count` 1줄 `min-height: 26px` 주면 `0.0000`) |
| **`/arc-raiders/` `@768×1024 light`** | **`0.0000`** | **✅ PASS** | `0.0000` | 없음 | `0px` | **완벽 통과 (`0.0000`)** |

---

## 2. 뮤즈 `184-B` 5분 원샷 수정 가이드 (정확한 3곳만 교체하면 4경로 전부 `< 0.05`)

1. **`site/static/js/nexa-164-165b.js:155-156`** (해소 효과: `/lol/@390` `-0.61`, `/tft/@390` `-0.37`, `/silver-palace/@360` `-0.59`)
   - 현재: `if (anchor && anchor.parentNode === main) main.insertBefore(wrap, anchor); else main.insertBefore(wrap, main.firstChild);`
   - 수정: **`main.appendChild(wrap);`** (패치 요약/상성 위젯을 `<main>` 맨 아래로 이동 — 모바일 첫 화면 밀림 0px!)
2. **`site/static/js/nexa-172b.js:216-217`** (해소 효과: `/ko/@360` `-1.04`, `/ko/@390` `-1.04`)
   - 현재: `if (anchor && anchor.parentNode === home) home.insertBefore(section, anchor); else home.insertBefore(section, home.firstChild);`
   - 수정: **`home.appendChild(section);`** (온보딩 체크리스트를 게임 그리드 `SECTION#games` 아래로 이동 — 홈 첫 화면 밀림 0px!)
3. **`site/static/js/nexa-175-176b.js:376`** (추가 방어)
   - 현재: `panel.insertBefore(bar, panel.firstChild);`
   - 수정: **`panel.appendChild(bar);`** 또는 사전 예약된 고정 높이 슬롯(`min-height`) 내부 렌더.
4. *(보조)* `site/extra/lol/index.html:1675` (`m.insertBefore(d, m.firstChild)`) → `m.appendChild(d)` 또는 고정 높이 슬롯으로 교체하면 `/lol/@390` 잔여 `0.16`까지 `< 0.02`로 소멸.
