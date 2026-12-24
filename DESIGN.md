# DESIGN.md — 시각·레이아웃 규칙

화면 규칙의 **단일 출처**는 `nexa-chrome.css` 맨 위 통합 토큰 블록(`--nx-*`, 088-A)입니다.
이 파일만 base.html 페이지와 독립 허브 14종이 모두 로드하므로 `--nx-*` 토큰은 여기에만 정의하고,
`style.css`·허브 인라인 `<style>`의 페이지 토큰(`--bg`·`--panel`·`--gold` 등)은 같은 계열의 값·게임 틴트를
그대로 유지합니다. 새 화면을 만들 때 여기 적힌 순서·토큰·폭을 지키면 헤더·탭·카드가 페이지마다 달라지지 않습니다.
(수치는 실제 CSS/`build.py` 값)
> UX·레이아웃 밀도·배지 1줄·필터 2줄·서브탭·첫 화면 노출 규칙은 [docs/UX-STANDARDS.md](docs/UX-STANDARDS.md) 및 `tests/verify_ux_standards.py` 를 따릅니다.

| 파일 | 역할 |
|---|---|
| `site/static/css/nexa-chrome.css` | **통합 토큰(`--nx-*`, 088-A) 단일 출처** + **공통 셸** — 헤더·게임 스위처·서브탭·2컬럼 골격·댓글. base.html 페이지와 14개 허브가 같은 파일을 `<link>` |
| `site/static/css/style.css` | base.html 페이지 본문·카드·표·가이드 스타일. 라이트 별칭 토큰은 `--nx-*`와 같은 값, 다크 `--bg`(#090b12)는 `--nx-bg`(#0b0d12)와 근사한 기존 값 그대로(088-A는 style.css 무수정) |
| `site/static/css/nexa-home-dark.css` | 홈 전용 다크 고정 레이아웃(바탕 `#0b0d12`). 색은 `--nx-*` 다크 팔레트와 같은 값 |
| `site/static/css/nexa-oneflow.css` | calendar·feed·MY 공용 한 화면 흐름 |
| `site/static/css/nexa-image-system.css` | **공통 이미지 시스템(NXS)** — 자체 제작 초상(`.nxs`)·미디어 박스(`.nxs-media`)·커버 슬롯 대체 타일(`[data-cover-slot]`, `.cover-fallback`). 전 페이지 공통 로드(JS는 홈·허브에서만) |

---

## 1. 테마 토큰

### 1-1. 통합 색 토큰 (`nexa-chrome.css` `:root` = 다크, `html[data-theme="light"]` = 라이트)

색은 다크/라이트 쌍으로만 바꿉니다. 컴포넌트에 hex를 직접 쓰지 말고 `--nx-*` 토큰을 참조하세요
(게임별 `--accent` 덮어쓰기와 표지 위 오버레이처럼 테마와 무관한 경우만 예외).

| 토큰 | 다크 | 라이트 | 쓰임 |
|---|---|---|---|
| `--nx-bg` | `#0b0d12` | `#f7f8fa` | 페이지 바탕. **`theme-color` 메타와 같은 값** |
| `--nx-bg-soft` | `#0e1119` | `#eef0f4` | 바탕 보조 |
| `--nx-surface` / `-2` / `-3` | `#131722` / `#171c29` / `#1d2334` | `#ffffff` / `#f4f6f9` / `#e8ecf2` | 패널 단계 |
| `--nx-border` / `-strong` | `rgba(255,255,255,.08)` / `.16` | `rgba(15,23,42,.08)` / `.16` | 구분선 |
| `--nx-border-solid` / `-strong-solid` | `#22283a` / `#2c3450` | `#dde3ec` / `#c3ccd9` | 불투명 보더(홈 카드 등) |
| `--nx-text` / `--nx-muted` / `--nx-muted-2` | `#f1f5f9` / `#94a3b8` / `#8a95ad` | `#1a2233` / `#55606e` / `#5f6b7a` | 본문·보조·약한 글자(전부 바탕 대비 4.5:1 이상) |
| `--nx-accent` | `#ff2e63` | `#c9184a` | 기본 강조색. 게임 페이지는 페이지 토큰 `--accent`를 따로 덮어씀 |
| `--nx-ok` / `--nx-info` / `--nx-warn` / `--nx-violet` / `--nx-danger` | `#34d399` / `#4cc9f0` / `#ffd166` / `#a78bfa` / `#ff6b8a` | `#047857` / `#0369a1` / `#92400e` / `#7c3aed` / `#be123c` | 의미색. 각각 `-soft` 틴트 쌍 보유 |

`style.css`의 `--bg`·`--surface`·`--text`·`--muted`·`--accent`와 셸 별칭(`--panel`·`--line`·`--text-2`·`--gold` 계열)은
라이트에서 위 `--nx-*` 라이트와 같은 값이고, 다크 `--bg`(#090b12)·`--surface`(#131724) 등은
`--nx-*` 다크(#0b0d12·#131722)와 근사한 기존 값 그대로입니다(088-A는 `style.css`를 수정하지 않습니다).
독립 허브는 자기 `<style>`의 `:root`에서 게임 틴트(`--bg`·`--panel`·`--line`·`--gold`)를
덮어쓰며, `--nx-*` 의미색·배지·`theme-color`는 그대로 위 토큰을 씁니다.

### 1-2. 레이아웃·타이포·여백·반경·터치 토큰

| 토큰 | 값 | 의미 |
|---|---|---|
| `--nx-shell` / `--nx-gutter` | `1200px` / `36px`(≤640px `24px`) | 본문·헤더 최대 폭·좌우 여백(홈 슬림 헤더는 1240px) |
| `--nx-header-h` / `--nx-tabbar-h` / `--nx-rail` | `64px`(홈 슬림 헤더만 `56px`) / `46px` / `340px` | 상단 바·서브탭·오른쪽 고정 패널 |
| `--nx-gap` | `20px` | 컬럼·카드 간격 |
| `--nx-touch` | `44px` | **최소 터치 영역**(버튼·칩·탭 `min-height` 하한) |
| `--nx-radius-xs` / `-sm` / (기본) / `-lg` / `-pill` | `6px` / `12px` / `16px` / `20px` / `999px` | 반경 단계 |
| `--nx-space-1…10` | `4·8·12·16·20·24·32·40px` | 여백(4px 배수만 사용) |
| `--nx-text-xs` / `-sm` / `-md` / `-base` / `-lg` / `-xl` | `11.5` / `12.5` / `13.5` / `16` / `18` / `22px` | 글자 크기 단계 |
| `--nx-leading-tight` / (기본 `--nx-leading`) / `-loose` | `1.24` / `1.6` / `1.7` | 행간 |
| `--nx-weight-normal` / `-semibold` / `-bold` / `-extrabold` | `400` / `600` / `700` / `800` | 굵기 |
| `--nx-font` / `--nx-mono` | Pretendard→시스템 / ui-monospace 계열 | 한·영·번체 공통 |
| `--nx-badge-font` / `-pad` / `-radius` | `11.5px` / `2px 9px` / pill | 배지 공통 치수(1-5) |
| `--nx-focus-ring` | `2px solid var(--nx-accent)` | 키보드 포커스 |

허브별로 바뀌는 것은 게임 틴트(`--bg`·`--panel`·`--line`·`--gold` 계열)와 `--accent` **뿐**입니다.
헤더 높이·스위처 순서·서브탭 위치·2컬럼 골격·카드 라운드는 토큰으로 한 번만 정합니다.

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

### 1-4. 다크/라이트 기본값과 `theme-color` 동기화

- **홈(허브)**: 다크 고정 — `<html data-theme="dark" data-theme-fixed="dark">`, 토글 없음.
  `app.js` 로드 즉시 `theme-color` 메타를 `#0b0d12`(`--nx-bg` 다크)로 맞춥니다. manifest의 `theme_color`/`background_color`도
  시작 화면인 홈 기준 다크 `#0b0d12`와 같은 값이어야 합니다.
- **base.html 서브 페이지** (`/ko/ananta/`·`/ko/gta-6/` 등): 라이트 기본 + 헤더 토글로 다크 전환(`nexa:theme:v1` 저장 — `app.js`).
  초기 `theme-color`는 `#f7f8fa`(라이트)이고, 토글·로드 시 `app.js` `applyTheme()`이 메타를
  `#f7f8fa`↔`#0b0d12`로 실시간 동기화합니다. 저장값이 다크면 로드 직후 바로 `#0b0d12`로 바뀝니다.
- **독립 허브 14종**: `<html data-theme="light">` 기본 + 토글. 선택은 허브별 `localStorage` 키에 남습니다
  (`sp_theme`, `gi_theme`, `nexa:codes:theme`, `nexa:feed:theme`, `nexa:my:theme`, `nexa:cal:theme`, `nexa:tft:theme`,
  `nexa:lol:theme`, `nexa:pkm:theme`, `nexa:maple:theme`, `nexa:sts2:theme`, `nexa:arc:theme`).
  허브 `theme-color`는 게임 틴트 라이트 값이라(예: `/my/` `#f5f3fb`) 다크 토글 시 메타 동기화는 아직 없습니다(후속 과제).
- 새 화면은 `[data-theme="light"]` 블록에 **색 토큰만** 다시 선언하고 컴포넌트는 건드리지 마세요.

### 1-5. 의미 배지 (공식·보도·확정·미발표·예정)

`.badge`(style.css)와 `.nx-tag`(nexa-chrome.css)는 같은 `--nx-*` 토큰·치수(`--nx-badge-*`)를 쓰는 한 계열입니다.
의미는 색+테두리로 구분하고, 색만으로 구분하지 않도록 라벨 텍스트를 항상 함께 둡니다.

| 의미 | 클래스 | 토큰 | 모양 |
|---|---|---|---|
| 공식·확정 | `.badge.official` `.badge.confirmed` `.badge.active` / `.nx-tag--ok` `.nx-tag--official` `.nx-tag--confirmed` | `--nx-ok` + `-soft` | 실선 |
| 보도 | `.badge.reported` `.badge.info` / `.nx-tag--reported` `.nx-tag--info` | `--nx-info` + `-soft` | 실선 |
| 미발표·미확인 | `.badge.unannounced` `.badge.unconfirmed` / `.nx-tag--mute` `.nx-tag--unannounced` `.nx-tag--unconfirmed` | `--nx-muted-2` | **점선·투명 배경** |
| 예정·샘플·대기 | `.badge.upcoming` `.badge.sample` / `.nx-tag--wait` `.nx-tag--upcoming` `.nx-tag--sample` | `--nx-warn` + `-soft` | 실선 |
| NPC 등 분류 | `.badge.npc` / `.nx-tag--npc` | `--nx-violet` + `-soft` | 실선 |

### 1-6. 터치 영역 44px 규칙

- 최소 터치 하한은 토큰 `--nx-touch: 44px`입니다. 헤더 아이콘 버튼(`.nx-icon-btn`, `.nx-nav-toggle`)은 `44×44px`, 
  `.nx-lang-btn`·`.nx-lang-menu a`·`.nx-tab`·`.nx-seg button`·`.nx-faq summary`·`.nx-check`는 `min-height: 44px`.
- `@media (pointer: coarse), (max-width: 640px)` 에서는 버튼·`select`·`summary`·`[role="button"]`·`[role="tab"]`·입력·
  링크형 버튼/칩/내비 링크의 `min-height`를 `44px !important`로 공통 보장합니다(허브 인라인 `<style>`이 뒤에 로드돼도 지켜짐).
- 데스크톱 밀도를 위해 `.nx-chip`·`.nx-games a`·`.nx-mega-btn`은 기본 `40px`, `.nx-crumb a`·`.nx-mega-list a`는 `36px`이고
  coarse/좁은 폭에서 `44px`로 올라갑니다. 즐겨찾기 `★`(018-B)는 버튼 영역 `44×44px` · 보이는 원은 `36~38px`.
- 새 버튼·탭·칩을 만들 때는 `min-height: var(--nx-touch)`(또는 기존 공통 규칙에 걸리는 요소)로 44px 하한을 지키세요.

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
- **즐겨찾기 ★(018-B)**: 버튼 영역 44×44px(터치·스크린리더 기준, `--nx-touch`), 보이는 원은 `::before` 36~38px. `aria-label`에 게임명 포함(`실버 팰리스 — 즐겨찾기에 추가`), `aria-pressed` 유지.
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
