# 135-B Next.js UI 매핑 (2026-12-26)

132~134-B 마감 기준. 동작·localStorage 키·SEO 본문 무변경, 경계 마커와 토큰 1:1 정리만.

## 컴포넌트 경계 (data-component → Next.js)

| 컴포넌트 | 현재 위치 | props | state/이벤트 |
|---|---|---|---|
| SiteHeader/SiteFooter | base.html, extra 허브 | lang, game slug | 테마 토글 |
| GameSwitcher(+Menu/Item/Quick) | chrome.js | 게임 목록, 현재 slug | 열림, aria-expanded |
| SearchBox/SearchInput/SearchOverlay | build.py, search.js | variant, 문구, 인기어 | combobox, 0건 CTA |
| FilterChipGroup | base.html 검색, 허브 필터 | 칩 목록 | 선택값 |
| GameCard | build.py hub_game_card() | slug, 이름, 커버, 칩≤3 | 즐겨찾기(nexa:favs:v1) |
| MissionSearchClient | silver-palace #tab-search | 임무 데이터 | 초성검색, 분류, 선택 slug |
| MissionTop5Chips | nexa-132b.js | 임무리스트 상위 5 | 클릭→검색어 주입 |
| LolAugmentCompare/AugmentSlots/BalanceBadges | lol 증바람 | 증강 3택, 보정값 | 상향/하향 배지(--nx-up/--nx-down) |
| DeckCompare | tft #deck-compare | 덱 최대 3, 지표 | 최고값 is-best 하이라이트 |
| PokemonGiftCountdown/PokemonTypeChart | pokemon | 선물 코드·기한, 상성표 | D-day, 4배 하이라이트 |
| Silver*Calculator/SilverTacticalMap | silver-palace | 계산 입력 | 결과, 복사 토스트 aria-live |
| GuideSummary/GuideToc/GuideReadingProgress | build.py 가이드, nexa-132b.js | 요약, 목차 | 스크롤 진행률 progressbar |
| RelatedTools/RelatedGuides/Tool* | build.py | 도구·가이드 링크 | — |
| CopyButton | codes·허브 | 복사 텍스트 | 토스트 role=status |
| FooterOptOutToggle | build.py | 언어 문구 | aria-pressed, nexa:analytics:optout |

## 디자인 토큰 1:1 (--nx-* → CSS 변수 그대로 이관)

- 단일 출처: `site/static/css/nexa-chrome.css` :root(다크)/html[data-theme="light"].
- 레이아웃: --nx-shell, --nx-gutter, --nx-header-h, --nx-tabbar-h, --nx-rail, --nx-gap, --nx-touch(44px)
- 반경/여백: --nx-radius-xs/sm/(기본)/lg/pill, --nx-space-1~10
- 타이포: --nx-font, --nx-mono, --nx-text-xs~xl, --nx-leading-*, --nx-weight-*
- 색: --nx-bg/-soft, --nx-surface/-2/-3, --nx-border/-strong/-solid/-strong-solid, --nx-text, --nx-muted/-2, --nx-accent/-soft
- 의미색: --nx-ok, --nx-info, --nx-warn, --nx-violet, --nx-danger(+각 -soft)
- 132-B 추가: --nx-up/--nx-up-soft(상향 에메랄드), --nx-down/--nx-down-soft(하향 로즈)
- 배지/포커스: --nx-badge-font/pad/radius, --nx-focus-ring
- 컴포넌트: --nx-comp-touch/gap/radius/focus, --nx-party-gap/radius, --nx-shadow-card/lift
- 프리즘(홈 다크): --nx-prism-cyan/blue/violet/ink/ring/grad

규칙: 컴포넌트에 hex 직접 금지, 토큰 참조만. 페이지 틴트(--bg·--panel·--line·--gold)는
허브별 <style>이 덮어쓰며 Next.js에서는 게임별 theme 객체로 이관한다.
