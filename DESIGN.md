# DESIGN.md — 시각·레이아웃 규칙

화면 규칙의 **단일 출처**는 두 CSS 파일과 허브 HTML입니다. 새 화면을 만들 때 여기 적힌 순서·토큰·폭을 지키면
헤더·탭·카드가 페이지마다 달라지지 않습니다. (수치는 실제 CSS/`build.py` 값)

| 파일 | 역할 |
|---|---|
| `site/static/css/style.css` (77.8KB) | 테마 토큰(`:root`), 본문·카드·표·가이드 등 페이지 스타일 |
| `site/static/css/nexa-chrome.css` (32.4KB) | **공통 셸** — 헤더·게임 스위처·서브탭·2컬럼 골격·댓글. base.html 페이지와 14개 허브가 같은 파일을 `<link>` |
| `site/static/css/nexa-image-system.css` (6.0KB) | **공통 이미지 시스템(NXS)** — 자체 제작 초상(`.nxs`)·미디어 박스(`.nxs-media`)·커버 슬롯 대체 타일(`[data-cover-slot]`, `.cover-fallback`). 전 페이지 공통 로드(JS는 홈·허브에서만) |

---

## 1. 테마 토큰

### 1-1. 다크 기본값 (`style.css` `:root`)

| 토큰 | 값 | 쓰임 |
|---|---|---|
| `--bg` | `#08090f` | 페이지 바탕(방사형 그라데이션 2겹 + 세로 그라데이션) |
| `--bg-soft` / `--surface` / `--surface-2` / `--surface-3` | `#0d0f17` / `#12141d` / `#171a26` / `#1e2231` | 패널 단계 |
| `--border` / `--border-strong` | `rgba(255,255,255,.08)` / `.16` | 구분선 |
| `--text` / `--muted` / `--muted-2` | `#e9edf7` / `#98a1b6` / `#6f7891` | 본문·보조·약한 글자 |
| `--accent` | `#ff2e63` (기본) → **페이지마다 덮어씀** | 강조색 |
| 보조색 | `--cyan #4cc9f0` · `--gold #ffd166` · `--green #34d399` · `--violet #a78bfa` | 배지·상태 |
| `--radius` / `--radius-sm` | `16px` / `10px` | 카드 라운드 |
| `--font` | Pretendard → 시스템 폰트(Apple SD Gothic Neo·Noto Sans KR/TC·Microsoft YaHei) | 한·영·번체 공통 |

`style.css` 는 공통 셸이 쓰는 **별칭**도 함께 정의합니다: `--panel`, `--line`, `--text-2`, `--gold`, `--gold-2`,
`--gold-soft`, `--gold-line`. 허브는 이 별칭만 쓰면 본체와 같은 색 계열을 유지합니다.

### 1-2. 공통 셸 토큰 (`nexa-chrome.css` `:root`)

| 토큰 | 값 | 의미 |
|---|---|---|
| `--nx-shell` | `1180px` | 본문·헤더 최대 폭 |
| `--nx-gutter` | `36px` | 좌우 여백(≤640px 는 `24px`) |
| `--nx-header-h` | `64px` | 상단 바 높이 |
| `--nx-tabbar-h` | `46px` | 서브탭 바 높이 |
| `--nx-rail` | `340px` | 오른쪽 고정 패널 폭 |
| `--nx-gap` | `16px` | 컬럼·카드 간격 |
| `--nx-radius` / `-sm` | `14px` / `10px` | 셸 카드 라운드 |

허브별로 바뀌는 것은 `--bg`·`--panel`·`--line`·`--gold` 계열과 `--accent` **뿐**입니다.
헤더 높이·스위처 순서·서브탭 위치·2컬럼 골격·카드 라운드는 이 파일에서 한 번만 정합니다.

### 1-3. 게임별 강조색 (`build.py` `EXTRA_APPS`)

| 게임 | accent | | 게임 | accent |
|---|---|---|---|---|
| 실버 팰리스 | `#d9b779` | | 원신 | `#60a5fa` |
| LoL | `#c8aa6e` | | 스타레일 | `#d9b45a` |
| 포켓몬 챔피언스 | `#f5c542` | | 메이플스토리 | `#f0a83c` |
| TFT | `#eab308` | | 슬더스2 | `#e3a03c` |
| 아크 레이더스 | `#f97316` | | 코드 센터 | `#3ddc97` |
| 명조 | `#4fd3e0` | | 캘린더 | `#7ba6ff` |
| | | | MY NEXA | `#a78bfa` |
| | | | 업데이트 피드 | `#3ddc97` |

문자 마크(`mark`)는 표지 이미지가 없을 때의 대체 타일입니다(`S`, `L`, `P`, `TF`, `AR`, `W`, `G`, `SR`, `M`, `S2`, `RC`, `CAL`, `MY`, `FD`).

### 1-4. 라이트 테마

- **base.html 페이지**는 다크 기본 + `html[data-theme="light"]` 오버라이드로 라이트 테마를 지원합니다(헤더 토글, `nexa:theme:v1` 저장 — `app.js`).
- **독립 허브 14종은 전부 라이트 테마를 지원**합니다: `<html data-theme="dark">` 기본 + `html[data-theme="light"]`
  오버라이드 + 헤더 토글 버튼. 선택은 허브별 `localStorage` 키에 남습니다
  (`sp_theme`, `gi_theme`, `nexa:codes:theme`, `nexa:feed:theme`, `nexa:my:theme`, `nexa:cal:theme`, `nexa:tft:theme`,
  `nexa:lol:theme`, `nexa:pkm:theme`, `nexa:maple:theme`, `nexa:sts2:theme`, `nexa:arc:theme`).
- 라이트 값은 허브 `<style>` 안에서 토큰을 다시 선언하는 방식입니다. **새 허브는 다크만 만들어도 되지만**,
  라이트를 넣을 때는 `[data-theme="light"]` 블록에 토큰만 다시 선언하고 컴포넌트는 건드리지 마세요.
- giscus는 `data-theme` 변경을 감시해 `postMessage` 로 위젯 테마를 따라가게 합니다(`COMMENTS_THEME_SCRIPT`).

---

## 2. 상단 내비게이션 (`build.py` `Site.nav()`)

```
[ NEXA 심볼  NEXA / 페이지명 ]  [ 전체 게임·도구 18 ▾ ] [ ⭐ MY NEXA ] [ 🎁 쿠폰 ] [ 📅 일정 ] [ 🔥 업데이트 ] | [ 가이드 ]   [ ⌕ 검색 ] [ ≡ ] [ 한국어 English 繁體中文 ]
```

- **개별 게임은 상단에 고정하지 않습니다**(2차 점검 P1 #06). 게임은 `전체 게임·도구` 드롭다운과
  홈의 `인기 게임`에서 노출됩니다.
- 드롭다운(`.nx-mega`)은 `data/genres.json` 하나로 만들어집니다: 장르 5열(배틀/오픈월드·RPG/슈터·액션/로그라이크/도구·유틸리티),
  각 열에 게임 링크 + "장르 전체 보기 →". 버튼 배지 숫자 = 등록 타이틀 수(18). ESC·바깥 클릭으로 닫힘.
- 빠른 바로가기 4개는 `genres.json` 의 `nav_quick`(my·codes·calendar·feed) — 순서·아이콘을 여기서 바꿉니다.
- 좁은 화면(≤1180px 근처)에서는 `.nx-nav-toggle` 햄버거 → 같은 트리를 드로어로 엽니다(장르는 아코디언).
- 브랜드 영역 폭은 `244px` 고정 — 076 A안 「프리즘 넥서스」 가로 로고(28px, 테마별 `brand/nexa-logo-light.png`·`nexa-logo-dark.png`)를 쓰고 현재 페이지 제목은 말줄임. 좁은 폰(≤480px)에서는 심볼(N)만 잘라 보여 줍니다.
- 허브도 **같은 `nav()` 결과**를 `{{NAV}}` 로 받습니다. 허브에서 상단 마크업을 따로 만들지 마세요.

## 3. 홈(허브) 섹션 순서 (`Site.hub_body()`, 2차 점검 4장 권고 순서)

| # | 섹션 | 내용 | 구현 |
|---|---|---|---|
| ① | 상단 내비게이션 | 위 2장 | `.nx-top` |
| ② | 히어로 | 카피 `플레이를 바꾸는 게임 데이터` + **통합 검색**(인라인) + 통계 3개(타이틀 18 · 페이지 수 · 언어 3) + **퀵 패널**(바로 쓰는 도구 9개 중 5개 노출, 나머지 접힘) | `.hero--hub` |
| ③ | **오늘의 NEXA** | 미사용 쿠폰 · 오늘 일정 · 남은 숙제 · 신규 소식 4칸. 이 브라우저의 즐겨찾기 기준(없으면 전체) | `today.js` |
| ④ | 내 게임 | 즐겨찾기 + 최근 방문 + 온보딩 다시 열기 | `hub.js` |
| ⑤ | 인기 게임 | `POPULAR_GAMES` 순서(실팰·LoL·무한대·원신·스타레일·명조·포켓몬·TFT) | `popular_section()` |
| ⑥ | 인기 도구 | 계산기·티어표·파티 빌더 등 | `tools_section()` |
| ⑦ | 전체 게임 | 장르 필터 탭 + 장르별 묶음 카드(18장) | `#games` |
| ⑧ | 최신 공략 | 가이드 6편 + 더 보기 | `guides_section()` |
| ⑨ | 플랫폼 소개 | 데이터·URL·정확성 3카드 | `#platform` |
| ⑩ | 출시 일정 | 게임 14종 표(플랫폼 도구 제외) + 상태 칩 | `#roadmap` |
| ⑪ | 온보딩 모달 | 첫 방문에만(`nexa:onboarded:v1` 없고 즐겨찾기 비었을 때) | `onboarding.js` |

- 히어로의 검색창은 **첫 화면 안**에 있어야 합니다(2차 점검 #06: 상단 공백 51.2px→15.2px, 900px 화면에서 검색창 y≈186px).
- 개발자용 설명문("게임 상태와 데이터 상태를 나눠 표시합니다") 같은 문구는 사용자 카피로 쓰지 않습니다.
- 게임 랜딩(`/{lang}/{slug}/`)은 히어로 → 좌 2컬럼(`.nx-layout`: 패널 탭) + 우 레일(`.nx-rail` 340px: 상태·핵심 정보·바로가기·공식 링크·정보 기준) → 가이드.
- 허브(독립 앱)는 자체 서브탭 바(`.nx-tabbar`) + 같은 2컬럼 골격을 씁니다.

## 4. 카드·표·에셋 원칙

- **표지**: `site/static/img/games/<slug>.webp` (720×405). 카드 상단에 깔고 hover 시 `scale(1.07)`.
  파일이 없으면 글자 마크 타일로 물러납니다(깨진 이미지 금지). 타이틀 18종 전부 표지 보유.
- **커버 슬롯(`data-cover-slot`, 018-B)**: 홈 추천 카드(8)·전체 게임 카드(18)·도구 카드(17)·빠른 도구(9)·관심 게임 설정(12)·검색 결과·내 게임 카드가 같은 슬롯 규칙을 씁니다.
  모든 슬롯은 고정 비율(`aspect-ratio`) 박스 안에 ① 자체 제작 대체 타일 `.cover-fallback`(게임 색 그라데이션 + 문자 마크 + 게임명)을 깔고
  ② 허용된 로컬 표지 `<img>`(`width=720 height=405 loading=lazy decoding=async onerror`)를 위에 올립니다. 이미지가 없거나 실패하면(`NXS.coverFail`/`sweepCovers`) img를 숨겨 타일이 그대로 보입니다.
- **즐겨찾기 ★(018-B)**: 버튼 영역 44×44px(터치·스크린리더 기준), 보이는 원은 `::before` 36~38px. `aria-label`에 게임명 포함(`실버 팰리스 — 즐겨찾기에 추가`), `aria-pressed` 유지.
- **카드 텍스트**: 추천 카드 제목은 2줄 클램프(`-webkit-line-clamp:2`)로 영문·중문 잘림을 방지하고, 게임 카드 제목·상태 칩은 `word-break:keep-all`·`white-space:nowrap`(모바일은 라벨/값 세로 정렬)로 글자 단위 줄바꿈을 막습니다. 가짜 인기 순위·이용자 수는 넣지 않습니다.
- **카드 상태 칩은 항상 2개**: `게임 상태 · 정식 출시/출시 예정/사전예약` + `데이터 상태 · 연동 완료/사전 정보`.
  플랫폼 도구는 `도구 · 상시 운영` + `데이터 · 실시간·정기 갱신`. (`check_build.py` 가 개수를 강제)
- **배지**: `NEW` = 공개 후 21일 이내(`NEW_WINDOW_DAYS`), `UPDATED` = 데이터 손본 뒤 2일 이내(`UPDATED_WINDOW_DAYS`).
- **캐릭터 에셋**: 초상화 115×115 webp, 전신 일러스트 폭 380 webp(모달에서만 로드),
  출처·원본 파일명은 `data/silver-palace/character-assets.json`. 외부 CDN을 직접 걸지 않고 자체 서빙합니다
  (LoL은 Riot Data Dragon, 포켓몬은 PokeAPI 공식 아트워크, TFT는 공식 초상화 경로 사용).
- **표**: 기본은 `table.data`. 좁은 화면 대응은 세 가지 중 하나를 **의도해서** 고릅니다.
  - `data--fit` — 카드 폭에 맞춰 줄바꿈(짧은 표)
  - `data--matrix` + `data-label` + `.table-wrap--stack` — ≤640px 에서 **카드형 스택**(보스 12종·게이트 8종 등 넓은 표)
  - 내부 가로 스크롤(`min-width` 유지) — 열이 많아 스택이 더 읽기 어려운 표. 페이지 전체 오버플로는 0이어야 함.
- **숫자·날짜**: 확인 시각은 `KST · 2026-12-16 10:00 확인` 처럼 **출처와 확인일을 화면에** 적습니다.

## 5. 반응형 — 390px 가 실전 기준

검수는 **390×844**(모바일)를 기준으로 하고, 필요하면 375px도 봅니다. 브레이크포인트는 여러 개지만
실질 기준은 **1180(셸) / 1040(2컬럼 유지 한계) / 900(가이드·2컬럼 1열) / 640(카드·표 스택) / 420(칩 축소)** 입니다.

지켜야 할 규칙(전부 실제 버그를 고친 결과):

1. **`1fr` 금지, `minmax(0,1fr)`** — 그리드 자식의 `min-width:auto` 때문에 390px에서 컬럼이 552px로 부풀었던 사고
   (`nexa-chrome.css` `@media (max-width:1040px){.nx-layout{grid-template-columns:minmax(0,1fr)}}`,
   `@media(max-width:900px){.guide-layout{grid-template-columns:minmax(0,1fr)}}`).
2. **표는 `.table-wrap` 안에** — 가이드 표는 ≤620px 에서 `min-width:0; table-layout:fixed; font-size:.78rem`,
   `word-break:keep-all; overflow-wrap:anywhere`.
3. **판정 기준은 `scrollWidth === clientWidth`** — 페이지 가로 오버플로 0. 표 내부 스크롤은 허용.
4. 상단바는 ≤640px에서 `검색 + 햄버거 + 언어`로 접히고, 오늘의 NEXA는 2×2 그리드가 됩니다.
5. 글자 쪼개짐 방지: 고유명사는 `&nbsp;` 로 묶고, 긴 표를 억지로 fit 시키면 `Fulme n` 처럼 쪼개지므로
   **스택 또는 스크롤**을 택합니다(04:00 검수에서 fit을 되돌린 사례).
6. `prefers-reduced-motion` 에서 하이라이트·이동 애니메이션을 끕니다.

## 6. 인터랙션

- 카드 hover: `translateY(-4px)` + 표지 `scale(1.07)` + 테두리·그림자 / 즐겨찾기 `★` hover `scale(1.08)` + 금색 배경.
- 키보드 포커스: 추천·게임·도구 카드는 `:focus-within`에 게임 색 2px 포커스 링(`--pop-accent`/`--card-accent`/`--tool-accent`), 그 밖의 버튼·링크는 `:focus-visible` 아웃라인. 카드 안의 제목 옆 `→`·`허브 열기 →`가 hover/focus 시 오른쪽으로 이동해 클릭 영역을 암시합니다.
- 탭 전환·모달은 **해시 딥링크**를 지원합니다(`#tab-advisor`, `#champ=jinx`, `#party=이름,이름`, `#party2=1팀|2팀`).
  공유·재방문 시 같은 화면이 열려야 합니다.
- 모달 접근성: 열 때 포커스 이동, 닫을 때 원위치, `Esc` 닫기, 탭 좌우 방향키 이동.
- 토스트는 3초 내외 자동 소멸, 스크린리더용 `aria-live`.

## 7. 문구 톤

- 짧고 스캔되게. 한 문장에 사실 1개. "~합니다" 체.
- 미확인은 **"미확인 · 출처 갈림"** 처럼 명시하고, 단정형으로 쓰지 않습니다.
- 숫자·날짜·고유명사는 원문 표기를 유지합니다(패치 넘버 `19.2`, `26.24` 등).
- 이모지는 내비 아이콘(⭐🎁📅🔥)처럼 **기능 표시에만** 쓰고 본문에는 쓰지 않습니다.
