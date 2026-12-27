# 158-B 잔여 CLS 4건 · ANANTA 계약 · overlay 실번들

기준: `d6fb7c82` (로컬 브랜치 `feat/158b-cls-ananta-overlay`, GitHub 쓰기 없음)

## 1. 잔여 CLS 4건 (높이 예약, 실브라우저 재측정은 통합 QA 몫)

- `/ko/@390` 홈: `.nx138-routine` min-height 52px(모바일 96px, 칩 2줄),
  `.nx140-banner` 44px, 고정바 `.nh-pinned-list/-link` 52px, `.nh-pinned-img` 28×28 고정.
  (`site/static/css/nexa-132b.css`)
- `/tft/@390` dark: **결함 발견** — `@media(min-width:1024px)`가 닫히지 않아
  모바일 CLS 예약(`.tft-controlbar` 136px 등)이 `(min-1024 AND max-720)`=항상 거짓이었다.
  괄호를 닫고, 132b에 컨트롤바 136px·`#deck-rows:empty` 1540px(덱 11행)·
  `.deck` 140px·유닛 31×31/아이템 27×27/시너지 16×16 치수 고정을 추가.
- `/silver-palace/@360`: 검색 폼 104px(입력48+버튼48+gap, 세로 배치),
  칩 행 44px, `.mission-list:empty` 720px, `.mission-card` 96px, 검색 카드 124px.
- `/lol/@390`: 탭바 52px(132b), 솔로 표 `.lsx-wrap` 480px·포지션 110px·
  컨트롤 100px·행 52px, 챔피언 34×34/룬 24×24 등 이미지 치수 고정. (`lol-solo.css`)

## 2. ANANTA 계약 11항목 중 소스 10항목 충족

`site/extra/ananta/index.html`에 canonical·hreflang(ko/x-default)·og:title/image(+크기/alt)·
twitter·RSS·manifest·JSON-LD(WebApplication+Breadcrumb, `dateModified: 2026-12-26` =
pending 메타 `updated`와 동일)·AdSense 소유확인 메타+호스트 가드 로더·
`data-nx-nav-toggle`(공통 크롬 주입 자리)·루트 홈 링크 `{{BASE}}/`·자기 링크·
탭 앵커 `id="tab-calc|tab-map|tab-chars"`·푸터를 채웠다.

남은 1건은 **data/ 소유 범위**라 이 작업에서 건드리지 않았다:

> `data/apps.json` `pending_apps.ananta.tools` 중 1개 href를 `#tab-calc`로 바꾸면
> `extra_app_contract_missing("ananta") == []`가 되어 빌드가 EXTRA_APPS에 자동 편입한다.
> (계산기 카드에 `id="tab-calc"`가 이미 있어 검색 색인 앵커가 실제로 닿는다.
>  단, 그 도구의 검색 진입이 `/ko/ananta/tools/calculator/` 직행에서
>  `/ananta/#tab-calc` 경유로 바뀌는 점은 통합 시 확인 필요.
>  `pending_apps.ananta.updated`를 바꾸면 소스 `dateModified`도 같이 맞춰야 한다.)

## 3. overlay 실번들 (`overlay-app/ui/`)

- 샘플 데이터 전면 제거(실버 샘플 로스터 포함). 번들이 없으면 빈 상태+재시도 안내만.
- `GET /api/overlay/v1/{tft,lol,silver-palace}` 실번들 사용:
  TFT 재료 8종·완성템 피벗, LoL 증강 3택(티어·분류·픽률 점수), 실버 실로스터 20명 초성 검색.
- ETag/`If-None-Match` → 304면 캐시 유지, 200이면 교체, 오류면 캐시 폴백.
  캐시는 `localStorage nexa:overlay-bundle:v1:<game>`에 `{etag, bundle, savedAt}` 저장,
  열 때 캐시 즉시 렌더 후 1회 조건부 갱신. 폴링 없음.
- 투명도 40~95%(슬라이더·Alt+↑/↓·저장), Alt+X/C/1/2/3/S 유지 + **Alt+R 새로고침** 추가,
  탭·재료 칩 ←/→/Home/End, IME·입력 중 가로채기 금지, 숨김 inert, Esc 포커스 반환 유지.
- 게이트(`?proto=146b`) OFF면 네트워크 요청 없음. API 베이스는 `?apiBase=`/`window.NEXA_OVERLAY_API_BASE`로 교체 가능.

## 검증

`tests/158b` 9종(정적 계약 + node로 실번들 초성/피벗/ETag 200→304→오프라인 폴백 실행),
`build.py --clean`, `check_build.py`, `run_js_tests.py`.
실브라우저 CLS 수치 재측정과 ANANTA 편입 후 화면 확인은 통합 단계 몫이다.
