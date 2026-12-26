# CHANGELOG — NEXA 릴리스 이력

## 2026-12-26 · 126-B 긴급 TFT 전면 리디자인 (지시보드 126차 · 로컬, 병합·배포 전)

- `site/extra/tft/index.html`: 거대 히어로·장문 안내·우측 중복 사이드바 제거, 슬림 헤드(패치 배지·확인일·표본) + 초슬림 컨트롤 바(검색 초성·티어/운영 칩·특성 셀렉트·정렬) 2줄, 와이드(1440px) 다크 고밀도 덱 테이블.
- 접힌 행: [티어+덱명+운영 칩 1]|[시너지 미니+유닛 6~8 초상화·3성 별표]|[캐리 아이템 3슬롯]|[평균 등수·픽률·순방]+비교+펼치기. 1등률·유닛 코스트는 데이터에 없어 열/색상 날조 없이 숨김·중립(데이터 생기면 자동 표시), 헤더-행 지표 일치. 특성 텍스트 칩·레벨링 장문은 행에서 제거.
- 아코디언: 좌 빌드업·레벨링 타임라인 칩·아이템/초밥 우선순위·시너지, 우 4×7 배치 보드(수직 분리 겹침 0)·배치 팁, 상세 모달 연결. 기존 데이터만 사용.
- 초상화 `onerror` 코스트 컬러 모노그램 폴백(깨진 alt 숨김), 초성 표(ㅃ 누락) 수정으로 초성 검색 정상화, 경쟁 브랜드명 화면 표기 제거(출처 링크만 유지). 탭·앵커·localStorage 키·검색/필터/정렬/비교 보존.
- 검증: build --clean·check_build 오류 0 경고 0·JS 전체(qjsvenv, 신선 dist 기준)·verify_images 0/0·verify_tft_m1a·verify_tft_items·신규 `tests/126b_tft_redesign/` 61 checks 통과. 실브라우저 360/390/1280 미검증(playwright 없음). `dist/**` 제외.

## 2026-12-26 · 126~130-B UI/테마/컴포넌트 마감 (Draft)

- 126-B 전역 focus-visible·실버/LoL/포켓몬 44px·reduced-motion 통일, 127-B MissionSearchClient 경계 표기, 128-B 도구 카드 링크 44px·모바일 overflow 방지, 129-B 저장함(★) 44px·og 메타 유지, 130-B PartyEntry 토큰(운영 미노출). 수치·데이터 무변경. 상세 `docs/126-130b-ui-finish.md`.

## 2026-12-26 · 121~125-B 통합 UX 마감 (Draft)

- 실버 팰리스·LoL·TFT·포켓몬·가이드 44px/focus/대비 토큰 정비, Next.js 이관용 `--nx-comp-*` 토큰. 수치·데이터 변경 없음. 상세 `docs/121-125b-integrated-ux.md`.

## 2026-12-26 · 122-B 상세 기능 마감 (Draft PR · 병합·배포 전)

- 실버 팰리스: 결정 많은 5대 구역 SVG 전술 맵(SSOT `silvernia-district-index`만 읽음, 시간대 필터·병목 경고), 자물쇠/회중시계/로마숫자·스쿼드·활력 240/천장 80회 계산기 360/390 터치 44px·가독성 정비.
- 주력 3종: LoL 증바람 3택 모바일 3열 압축·밸런스 보정 배지 위계, TFT 4×7 미니보드·시너지 태그 가독성, 포켓몬 4배 약점 하이라이트·활성 선물 마감 카운트다운(공용 코드에서 포켓몬만, 만료 경계 후 숨김)·복사 토스트 `aria-live=polite`.
- 공용 UI: 게임 스위처 LIVE/BETA/예정 배지·활성 표시 통일, 헤더/검색바/필터 칩/복사 버튼/푸터 Opt-Out 토글 `data-component` 경계와 `--nx-*` 토큰 정리.
- 가이드: 모바일 목차 sticky 가로 칩, 요약 박스, 관련 도구 카드 간격·44px 링크.
- 검증: build --clean·check_build 오류 0 경고 0·JS 전체·verify_images·tests/122b 통과. 실브라우저 360/390/1280 미검증(playwright 없음).

## 2026-12-26 · 123~125-B 백로그 델타 마감 (122-B PR #228에 누적 · 병합·배포 전)

- 123-B: ARC Raiders 허브 버튼·요약 터치 44px(`--nx-touch`) 마감(주력 3종은 122-B 반영분 유지).
- 124-B: 쿠폰 복사 피드백을 단일 `CopyToast` 라이브 리전(`aria-live=polite`)으로 통일, og/twitter 프리뷰 메타 현행 확인.
- 125-B: 전역 디자인 토큰 기준 미세 통일 + 본 항목·HANDOFF 갱신. 수치·데이터 무변경.

## 2026-12-25 · 119-B UI/UX·도구 고도화

- 도구 빠른 이동 칩, 컴포넌트 경계, reduced-motion, 즐겨찾기 터치 44px.

## 2026-12-24 · 104-B 홈 4섹션 압축

- 내 고정 게임 최상단 섹션 추가, 인기 도구 6·가이드 4 고정, 모노그램/예정 배지·홍보 문구·그라데이션 장식 제거, 모바일 겹침·스크롤 압축. 검증 build/check·JS·104b 통과.

## 2026-12-24 · 099-C 4차 독립 SEO 도구 2종 (메이플 결정석 · LoL 증바람 증강)

- `data/tool-pages.json`: `maplestory-boss-crystal-calculator`, `lol-aram-augment-tier` 2종 `published` 등록(독립 SEO 도구 10 → 12종, `updated_at: 2026-12-24`).
- `scripts/{tool_content,build,check_build}.py`: 허브 SSOT(`#maple-data` 56종 · `#lol-data` 83종/24명) + `docs/099a-next-seo-data.md` 마커 블록 렌더러·빌드 디스패치·정합성 검증 추가(공식/참고 구분, `FAQPage` 단일 원본).
- `site/static/{js,css}/tool-pages.{js,css}`: 순수 함수 6종(`NEXA_TOOL_PAGES` 노출) 및 `initMapleBoss`/`initLolAug` 추가(분석 이벤트 호출 0건), 반응형 스타일·모바일 검색창 전폭 개선.
- `tests/099c/`(Python 9건 + JS), `tests/094b/test_tool_content_094b.py`, `tests/099a/test_099a_seo_data.py` 갱신(7→9종 `published`). 검증: `check_build` 오류 0·경고 0(HTML 147), JS/이미지/UX 표준/Playwright `360·390·1280px` 및 스크린샷 4장 통과.

## 2026-12-23 · 098-C TFT 아이템·지표 겹침 수정 · 서브탭 UX 정리

- `site/extra/tft/index.html`: 데스크톱 `.dk-items` `92px → 118px`·`<=1200px` 카드 전환으로 아이템 아이콘·`.dk-ct` 배지와 `평균 등수` 겹침 제거(실측 최소 간격 `10px`).
- 4개 탭(`decks`/`items`/`aug`/`guide`)에 `data-sub` + `role="group"` 세그먼트 서브탭 도입(초기 높이 `3,438px`, `b073Jump`/`m1aJump`/딥링크 자동 전환).
- 검증: build/check(오류 0·경고 0)/JS 전체/`verify_images` 오류 0/`verify_tft_items`/`verify_tft_m1a`/Playwright 7해상도(오버플로 0·겹침 0·서브탭 12/12) 통과. 전 사이트 10페이지 겹침 0건·장문 밀도 스캔 완료.

## 2026-12-23 · 095-B 통합 (094-A 쿠폰 3종 + 094-B 도구 3종)

- PR #155(쿠폰 전용 페이지)·#156(도구 렌더러)을 최신 source 위에 통합. 겹침은 문서 3종뿐.
- 글루수정: 빌더 훅이 쿠폰 모듈 멱등 플래그를 먼저 세워 쿠폰 3종이 조용히 사라지던 P0 수정
  (별도 플래그·반환 레코드를 도구로 오인하지 않음·빈 레코드면 빌드 중단).
  check_build sitemap/expected에 쿠폰 3종 반영, /codes/ 자리표시자 치환·링크 검사 추가.
- 검증: build/check(오류0·경고0, HTML 141)/JS 전체/094a 171/094b 14+JS29/090/091b 통과.
  sitemap에 쿠폰3+도구3 포함. 실브라우저 390/1280 미검증.
## 2026-12-23 · 095-A 게임 데이터 최신성 · 쿠폰 17건 공식 출처 검증 · 쿠폰 회귀 테스트

- **명조**: 정적 히어로·메타·일정·카운트다운·픽업 레일을 4.0 개막 상태로 정리(개막 전·예정 문구 제거), 티어·도감은 `3.8 기준`·`4.0 공식 업데이트 내용 2026-12-23 대조`로 명시.
- **스타레일**: 4.8 「필름에서 온 여행객」 개막(12-23) 반영 — title/OG/JSON-LD/FAQ/히어로/체크리스트/픽업 레일, 신규 엘렌·아스트라 야오 공식 한국어 광추명. 티어·빌드는 `4.7 기준 · 4.8 데이터 갱신 전` 유지. i18n release `4.8 개막 · 티어 4.7 기준`.
- **메이플스토리**: `1.2.422(2)` → `1.2.422(4)`(12-22 21:51), 마이너(3)·(4) 수정 내역 추가, 수치 기준 `1.2.421` 유지. i18n release 갱신.
- **쿠폰 17건**: `nexa-shared-data.js` 활성 40→37·만료 34→37. 유지·수정 12 · 미검증 강등 1(`QYJWFB784MFL`) · 보류 1(`CDOF4X83H7X2`) · 만료 3(`GENSHINGIFT` 2026-05-20 사용 한도, `7B4VU9SSYEVT`·`AEONAHA` 12-22 만료 분류). 공식 확인 코드는 공식 교환 페이지 출처 + 근거 메모(공식 X 게시일·조건·12-23 확인). genshin/starrail 허브 쿠폰 목록과 `/codes/` FAQ·noscript 동기화.
- **테스트**: `tests/verify_codes_b19.py` `inline_script()` 다중 스크립트 대응 + 085-A UI 어서션 갱신(데이터 회귀 아님), 신규 `tests/095a/test_095a_regression.py` 144 checks. build --clean·check_build 오류 0·경고 0·run_js_tests·verify_codes_b19/issue21 통과.

## 2026-12-23 · GA4 조회 중복 방지

GA4 초기화 전 자동 조회를 끄고 URL에서 쿼리·해시를 제거했습니다. 동의 후 수동 조회를 유지합니다.
## 2026-12-23 · 094-B 독립 도구 3종 공개 (content 렌더러 · 초기 HTML 표/예시 · 인페이지 계산)

- `content.renderer+source` 인터페이스 도입: published인데 content 없으면 빌드 중단(얇은 랜딩 방지).
  렌더러 `scripts/tool_content.py`, 전용 JS/CSS `tool-pages.js`/`tool-pages.css`.
- TFT 조합(8×8·36종·보유 역검색)·원신 반응(15종·공명 8·달빛별빛 5·EM/파티 계산)·
  포켓몬 상성(18행·324칸·복합 계산) 3종 published. 데이터는 허브 JSON 블록 단일 소스에서 빌드 시 생성.
- 원신 반응·공명을 `genshin-data` JSON으로 단일화(허브 JS 공유), 연쇄 반응 전제(`requires`) 반영.
- 쿠폰 연결점 `coupon_pages.register_coupon_pages(site)`(모듈 있을 때만 1회, 오류 비은닉) 추가. 쿠폰 파일 무수정.
- 검색 제목 부분일치 등급을 정확 별칭 아래로 조정('롤' 1위 LoL 유지).
- 검증: build/check(0·0)/JS 전체/094b(14+29)/090/091b 통과. 실브라우저 390/1280 미검증.
## 2026-12-23 · 094-A 원신·명조·붕괴 스타레일 전용 리딤코드 페이지 (Draft PR · 통합 전)

- **`scripts/coupon_pages.py`(신규)**: `register_coupon_pages(site)` 진입점. `nexa-shared-data.js` 원본만 읽어 `/codes/genshin/`·`/codes/wuwa/`·`/codes/starrail/` 페이지를 `dist`에 렌더하고 sitemap(lastmod=VERIFIED_DATE, hreflang ko+x-default)·검색 색인(kind/cat=tool, slug codes)·`/codes/` 게임별 링크 카드를 등록. `coupon_page_records(site)`·`validate_shared_data()`·`audit_shared_data()` 공개. 모듈 오류 은닉 없음.
- **`site/templates/coupon-page.html`(신규)**: 쿠폰 전용 템플릿. 초기 HTML 은 점검 시각 기준 유효(공식 확인)·미확인·만료 분리, 화면은 `NEXA_CODES` 공용 규칙으로 지금 시각 재판정 + 만료 경계 타이머. 복사·실패 대안(선택된 입력칸)·사용 완료(`nexa:codes:used`)·‘미사용만’·검색·공식 교환 링크(원신·스타레일 `?code=` 자동 입력, 명조 게임 내 입력)·딥링크 `?code=`/`#code-`·유효 0개 빈 상태·FAQ(화면=JSON-LD)·확인 기준(확인일·지역·KST 시간대).
- **`site/extra/codes/index.html`**: 기존 `/codes/` 유지 — rail 에 `<!--CP:GAME-LINKS-->` 자리표시자 1줄 추가(모듈이 활성일 때만 링크 카드로 치환).
- **`tests/094a/`(신규)**: `test_coupon_pages_094a.py`(171 — 데이터 계약·만료 경계·JS 파리티·레코드·산출물·빈 상태) · `e2e_coupon_pages_094a.py`(213 — 390×844/1280×800 Playwright). 임시 연결 빌드에서 `check_build` 오류 0·경고 0(HTML 138)·`run_js_tests` 통과, 연결 원복 후 135 HTML 0/0. `dist/**`·`build.py`·`check_build.py` 커밋 없음. 스크린샷 `work/094a-shots/`(15장).

## 2026-12-23 · P1 서비스 출시·검색 유입 기반 — giscus 제거 · 독립 도구 URL 빌더 · SEO 체계 · 설정화 · GA4 준비

- **P1-1 giscus·GitHub 로그인 유도·GitHub Discussions 안내 전면 제거**: `build.py` `GISCUS`/`COMMENTS_THEME_SCRIPT`/`COMMENT_PAGES`/`comments_section()`/`extra_comments()`/`{{COMMENTS}}`, `base.html` `{{COMMENTS}}`, `data/i18n.json` `comments.*` 4키, `nexa-chrome.css` `.nx-comments*` 규칙 제거. `site/extra/{codes,calendar,feed,my}` 에 남은 댓글 전용 CSS 는 빌드 결과에서만 정리(`strip_dead_comments_css`). 기존 GitHub Discussions 데이터는 미변경.
- **P1-2/P1-4 독립 도구 URL 선언형 빌더 + SEO 체계**: `data/tool-pages.json`(schema_version 1, 기본 `tools: []`) → `resolve_tool_pages()`·`render_tool_page()`·`tool_sitemap_entry()`·`build_tool_pages()`. published 항목마다 `/ <hub>/<slug>/` 페이지(고유 title·description·canonical·OG·twitter·hreflang lang+x-default·JSON-LD `WebApplication`+`BreadcrumbList` dateModified)·sitemap·검색 색인·허브 관련 링크 내부링크 자동 생성. 기존 허브 `#tab-...` 해시와 `nexa:favs:v1` 는 그대로. 설계 `docs/TOOL-PAGES.md`.
- **P1-3 해시·즐겨찾기 호환**: `check_hash_and_favorites_compat()` — `data/apps.json` 도구 `#앵커` 대상 id 존재, 허브 원본↔dist `tab-*` id 동일, `nexa:favs:v1` 키 사용 유지.
- **P1-5 브랜드·도메인 공통 설정화**: `config.json site_origin` 호스트에서 `ADSENSE_PROD_HOST` 파생(089 가드 유지, 독립 허브 인라인 로더도 빌드 시 치환), `brandify()` 로 데이터·독립 허브·정적 JS/CSS 의 표시용 단어 `NEXA` 를 `site_name` 으로 치환(식별자 `NEXA_*` 보존). `check_build.ADSENSE_GUARD_TOKEN` 파생, `tests/089` 갱신(가드 검증 40건 유지). 조사표 `docs/BRAND-DOMAIN-AUDIT.md`.
- **P1-6 GA4 선택 연결(기본 꺼짐)**: `config.analytics.enabled=false`·`ga4_id=""` 기본. `enabled=true` + 유효한 `G-...` 일 때만 gtag 스니펫(자동 페이지뷰 `send_page_view:false`). `chrome.js` 에 `scrubPII`(이메일·전화번호 차단), `sanitize` 공개, `__NEXA_PV_SENT__` 로 문서당 page_view 1회. JS 유닛 테스트 `run_ga4_optional()`.
- **P1-7/P1-8 문서**: `docs/privacy-policy-draft.md`(실제 코드 대조 14항목 + 수정 초안, 운영 방침 본문은 미변경), `docs/domain-migration-localstorage.md`(localStorage 전수 키·`nexa-local-backup/v1` 스키마·검증/충돌 정책·UX 흐름).
- **검증**: `build.py --clean` · `check_build.py` 오류 0·경고 0 · `run_js_tests.py` 전체(GA4 테스트 추가) · `tests/089` 40 · `tests/090` 35 · `tests/082` 63 · 더미 선언 빌드(`NEXA_TOOL_PAGES_FILE`) check_build 0. `dist/**` 커밋 없음.

## 2026-12-23 · 084-A GTA 6 허브 전면 정리 — 중복 정보 제거 · 4칸 스펙 · 모바일 1열

- 사용자 캡처 피드백("이런화면봐봐 이런거 너무 밤티같잖아 … 핵심정보가 있는지 깔끔하게 정리")에 따라 `/gta-6/` 허브를 고밀도 클린 게이밍 허브로 전면 정리.
- **중복 정보 제거(`build.py` `gta6_home_body`)**: 상단 KPI 칩(2 플랫폼·$79.99 스탠더드·6 지역·미확인 수집품)·`D+34 출시 후` 스트립·`게임 상태/데이터 상태` 상태 칩·오른쪽 `현재 상태/핵심 정보` 중복 카드를 없애고, 출시일·플랫폼·스탠다드 가격·플레이 형태를 **단일 4칸 스펙 그리드**(데스크톱 4×1 · 모바일 2×2)로 통합. 데이터 기준일은 `공식 발표로 확인된 내용만 담았습니다 · 기준일 2026-12-15` 작은 주석 한 줄로 내림.
- **상단 '준비 중' 탭 제거**: `subnav()`가 gta-6에서 빈 문자열을 돌려 `게임 홈 · 캐릭터 DB 준비 중 · 피해 계산기 준비 중 · 지도 허브 준비 중` 탭 바를 없앰 → 섹션 탭(`한눈에 | 진행 보드 | 지도·지역 | 출시 정보 | 가이드`) 하나만 남아 시선이 명확.
- **히어로 정리**: `GTA 6` 타이틀 + 한 줄 부제(`바이스시티 · 제이슨 & 루시아 · 오픈월드 액션`) + 완성된 2문장 설명(말줄임 해제). 어색하게 끊기던 긴 슬로건(`바이스시티, USA. 태양이 가장 밝은 곳의 가장 어두운 면.`) 제거, 브레드크럼 `게임 목록 / GTA 6` 한 줄 고정.
- **`site/static/css/gta6-hub.css`(신규, GTA 6 홈 전용)**: `body[data-game="gta-6"][data-page="home"]` 범위 한정 — 게임 대표 포인트 바이올렛 1색만 절제(라이트 `#6d28d9` · 다크 `#a78bfa`, 공통 `--accent/--gold` 위임), 연핑크 배경·빨간 글씨·알약 남발 제거. 모바일 ≤640px 카드·에디션 1열 풀폭, ≤760px 스펙 2×2, 문장 말줄임(`-webkit-line-clamp`) 해제, 카드당 상태 배지 1개.
- **데이터(`data/games/gta-6/home.json`)**: `hero`(subtitle·lede·specs 4칸·footnote `{date}`) 추가, `kpis` 제거. 다른 게임 허브(아난타)·공통 CSS/JS는 그대로.
- 테스트: 신규 `tests/084/`(정적 50 · Playwright e2e 88, 390×844·1280×800 라이트/다크). build --clean·check_build 오류 0·경고 0·run_js_tests 통과.

## 2026-12-23 · 083 404 헤더 언어 전환 · 검색 오버레이 키보드 · /codes/ 맨 위로 · 공략 코드 복사

- 사용자 요청("이어서 ux, ui 개선할 부분들 더 개선해줘")에 따라 UX/UI 마감(083)을 반영.
- **404 상단 헤더·검색창 언어 자동 전환(`build.py` `build_404` + `_notfound_localized_chrome`)**: `404.html` 한 파일에 ko·zh-Hant의 헤더(주요 메뉴·통합 검색창 placeholder·힌트·aria-label)·`본문으로 건너뛰기`·푸터·검색 오버레이·맨 위로 버튼을 `<template data-nf-variant="ko|zh-Hant">`로 미리 렌더해 심고, 문서 끝 인라인 스크립트가 `location.pathname`의 `/ko/`·`/zh-hant/`를 보고 defer 스크립트보다 먼저 즉시 바꿔 끼웁니다. `/en/`·`/404.html` 등 나머지 경로는 기존 영문 그대로. 082 404 리디자인(`nf-*`)·3언어 블록·073-F 링크·단일 h1·noindex 보존.
- **검색 오버레이 키보드 하이라이트(`nexa-chrome.css` 083 블록)**: 오버레이에서 `ArrowUp`/`ArrowDown`으로 고른 결과 행(`.quick-result.is-active`)에 시안 프리즘 엣지(`--nx-prism-ring` 좌측 3px inset + 2px 링 + 14% 프리즘 틴트)를 적용. 라이트·다크·허브 다크 오버라이드 모두 같은 강조.
- **390px 검색 오버레이 마감**: 최근 검색 개별 삭제 `×`·고정 핀 버튼을 44×44px 터치 영역으로, 최근·추천 칩 44px·긴 검색어 줄바꿈·패널 가로 넘침 0. 빈 결과 추천 칩도 44px 유지.
- **`/codes/` 슬림 `맨 위로 ↑`(083, `#co-top.codes-top`)**: 480px 이상 스크롤 시 등장하는 44×44 프리즘 버튼을 정적 마크업으로 추가하고 자체 스크롤 스크립트로 동작(chrome.js 중복 주입 방지). 클릭 시 최상단(게임 필터·`다음 미사용`)으로 부드럽게 복귀하고 `#main`으로 포커스. 760px 이하에서 `#toast.is-on`이면 116px, `#co-return.is-on`이면 230px 위로 올라가 토스트·복귀 배너와 겹치지 않음.
- **공략·가이드 상세 코드 블록 1클릭 복사(`chrome.js` `nx083GuideCodeCopy` + CSS)**: `body[data-page="guide"]`의 `.prose pre`/`.guide-body pre`를 `.code-copy-wrap`로 감싸 우상단에 `복사` 버튼(`aria-label="코드 복사"`, en `Copy`, zh-Hant `複製`) 주입. 클릭 시 `navigator.clipboard.writeText` → 실패 시 textarea+`execCommand` fallback, 버튼이 `✓ 복사됨`으로 1.5초 표시 후 복원. 코드를 가리지 않게 pre 상단 여백(모바일 3.9rem·버튼 44px). MutationObserver로 나중에 추가된 코드 블록도 처리.
- **가이드 상세 하단 44px 터치·정렬**: `.guide-stats a`·`.guide-toc a`·`.guide-sources .src-link` 44px, `.guide-card` min-height 44px, `guide-stats` 줄바꿈 정리.
- 테스트: 신규 `tests/083/`(정적·Playwright e2e). 기존 082~074e·034e·`run_js_tests.py` 회귀 통과.

## 2026-12-22 · 082 홈 리딤 뱃지 · 하단 독 프리즘 활성 · 404 리디자인 · 접근성 마감

- 사용자 요청("이어서 ux, ui 개선할 부분들 더 개선해줘")에 따라 UX/UI 마감(082)을 반영.
- **홈 '리딤 코드' 실시간 뱃지(ko·en·zh-Hant)**: 인기 도구 6개 아래에 전체 폭 `'리딤 코드'` 타일(`nh-tool nh-tool--codes`, `/codes/`)을 추가하고, `NEXA_CODES.summarize(used, now, "all", reported).eligible` 기준 `미사용 N` 작은 프리즘 뱃지(`.nh-tool-badge`)를 표시합니다. 0개면 `모두 사용 완료`(`data-state="zero"`). 홈에서 `nexa-shared-data.js`를 먼저 불러오고 `hub.js` `syncCodesBadge()`가 `storage`(`nexa:codes:used`·`nexa:codes:reportedExpired`)·`pageshow`·`focus`·`visibilitychange` 때 즉시 다시 그립니다.
- **다크 홈 카드 피드백**: 게임 카드(`.nh-card`)·도구(`.nh-tool`)·가이드(`.nh-guide`)의 hover/focus-visible 보더를 은은한 프리즘(시안/블루)으로 정돈. `#0B0D12` 4섹션 구조와 076 로고·074-E 레이아웃은 그대로.
- **모바일 하단 이동 바(`#of-dock`)**: 활성 탭(`.is-active` / `aria-current="page"`)에 시안 2px 상단 인디케이터(`--nx-prism-ring`) + 프리즘 잉크 글자(`--nx-prism-ink`)를 적용(높이·배치·5열 그리드 무변경). `/codes/`·`/calendar/`·`/my/`·`/feed/` 보조 텍스트·플레이스홀더 대비를 점검해 낮은 곳(검색 오버레이·MY 런처 플레이스홀더·댓글 안내 링크·skip link)을 4.5:1 이상으로 보정.
- **404 리디자인**: `404.html`을 A안 NEXA 로고 + `404` + 안내 문구 + 원클릭 복귀 버튼 4개(홈 `/ko/`·리딤 코드 `/codes/`·캘린더 `/calendar/`·MY `/my/`)로 다크 프리즘 톤 정돈. 3개 언어 블록·인기 허브·가이드 링크·`noindex` 유지.
- **공략·가이드 목록·접근성 마감**: 390px에서 `guide-stats` 게임·도구 링크와 댓글 안내 링크를 44px 터치 타깃으로, 가이드 카드 뱃지/분량 정렬·긴 제목 줄바꿈 가드, 푸터 게임 링크 가로 스크롤이 페이지 폭을 밀지 않게 `min-width: 0` 보정(오버플로 0). `base.html`의 `본문으로 건너뛰기` 링크는 밝은/다크 대비와 44px를 보장하고 주요 버튼 `aria-label` 누락 0 확인.
- 테스트: 신규 `tests/082/test_home_dock_404_082.py`(정적) · `tests/082/e2e_home_dock_404_082.py` Playwright. 기존 081·080·079·078·077·076·074e·034e·`run_js_tests.py` 회귀 통과.

## 2026-12-22 · 081 게임 허브 프리즘 UI 통일 · 공략·가이드 읽기 UX

- 사용자 요청("이어서 ux, ui 개선할 부분들 더 개선해줘")에 따라 게임 허브와 공략·가이드 상세의 UX/UI를 다듬은 081을 반영.
- **게임 허브 프리즘 UI 통일(원신·스타레일·명조·실버 팰리스·LoL 등)**: 공용 `nexa-chrome.css`에 081 블록을 추가해 076 A안 프리즘 토큰(`--nx-prism-*`)을 절제해 적용 — 헤더 하단 1px 프리즘 라인, 활성 탭 블루 보더 + 시안 2px 하단 라인(게임 고유 강조색 유지), `바로 교환 ↗` 딥링크에 프리즘 엣지, 키보드 포커스 링을 프리즘 시안으로 통일.
- **허브 리딤코드 복사·교환 피드백**: 079 `/codes/`의 `is-copied` 패턴을 허브에도 적용 — 코드 버튼(원신·스타레일·명조·실버 팰리스)이나 `바로 교환 ↗` 링크를 누르면 배지/링크가 `✓ 복사됨`으로 바뀌고 1.5초 뒤 원래대로 돌아옵니다(`chrome.js` 위임 처리).
- **390px 모바일 마감**: 허브 탭이 잘리지 않게 한 줄 압축(작은 보조 숫자는 접고, 7탭 실버 팰리스는 두 줄 탭), 리딤코드가 `…`로 잘리지 않게 줄바꿈 허용, 44px 미만 주요 컨트롤(파티 `+ 파티`, 스타레일 얼굴 버튼, 실버 로스터 `+`/`보유` 아이콘)을 44×44px 터치 영역으로 보정.
- **공략·가이드 상세 읽기 UX**: 상단 2px 프리즘 읽기 진행률 바(`.nx-read-progress`, fixed·pointer-events none·rAF 스로틀·`scaleX`·reduced-motion 존중), 슬림 `맨 위로 ↑` 버튼(480px 이상 스크롤 시 등장, 44×44px, 모바일 하단 독 `#of-dock` 페이지에서는 `bottom: calc(68px + env(safe-area-inset-bottom))` 안전 오프셋으로 겹침 0). `base.html` 페이지의 기존 맨 위로 임계값을 560→480px로 조정하고 `chrome.js`가 허브에도 같은 슬림 버튼을 주입합니다(기존 `.b069-top` 페이지는 중복 주입 안 함).
- **모바일 표·코드블록**: `.prose .table-wrap`을 390px에서도 `overflow-x: auto`로 두고, 4열 이상 넓은 표에 열 최소 폭(480/560/620px)을 주어 페이지를 밀지 않고 표 자체가 가로 스크롤되게 함. `pre`/`code`도 자체 가로 스크롤·줄바꿈 안전 규칙 추가, 본문 줄간격·제목 여백 미세 정돈.
- 테스트: 신규 `tests/081/test_hub_article_081.py`(정적 41) · `tests/081/e2e_hub_article_081.py` Playwright 136(1280×800·390×844). 기존 080·079·078·077·076·074e·034e·`run_js_tests.py` 회귀 통과.

## 2026-12-22 · 080 UX/UI 브랜드 일관성 · 코드센터 위계 · 모바일 마감

- 사용자 요청("이어서 ux, ui 개선할 부분들 더 개선해줘")에 따라 UX/UI 완성도 업그레이드(080)를 반영.
- **`/my/` ↔ `/codes/` ‘만료됨’ 제보 동기화**: `/my/`가 `NEXA_CODES.loadReportedExpired()`로 `nexa:codes:reportedExpired`를 함께 읽어 미사용 집계·요약·상태별 개수·게임 칩·‘오늘 요약’·‘지금 챙길 우선순위’(임박 코드)·‘오늘 마감 쿠폰’(`nexa-oneflow.js` `todayCoupons`)까지 같은 값으로 계산합니다. `/codes/`에서 `만료됨`을 누르면 다른 탭의 `/my/`에도 `storage` 이벤트로 즉시 반영되고(새로고침 유지), 미사용 수치·목록·칩 숫자가 `/codes/`와 똑같이 줄어듭니다.
- **프리즘 넥서스 브랜드 토큰(076 A안 로고 팔레트)**: `nexa-chrome.css`에 `--nx-prism-cyan/blue/violet/ring/grad` 공용 토큰을 추가(다크 `#38BDF8·#3B82F6·#818CF8`, 라이트는 AA 대비를 지키는 짙은 값 `#0C4A6E·#1D4ED8·#4F46E5`). 공용 키보드 포커스 링을 프리즘 색으로 통일.
- **다크 홈(`/ko/·/en/·/zh-hant/`)**: 헤더 하단 1px 프리즘 그라데이션 보더, 활성 카테고리 탭(블루→바이올렛 채움 + 시안 하단 라인), 주요 CTA(`nh-cta`), 검색창 포커스 링, `:focus-visible` 링에 은은히 반영. `#0B0D12` 고밀도 다크 톤·4섹션 구조는 그대로.
- **`/codes/`**: 상단 `다음 미사용` 바에 2px 프리즘 그라데이션 엣지·모노/`font-variant-numeric` 코드 가독성·44px `바로 교환 ↗` 터치 영역 강화. 카드 위계를 ① 게임·상태·D-day 한 줄(우측 D-day) ② 큰 코드 박스·보상 ③ 만료일·기준일 메타 ④ 하단 `사용 완료`·`만료됨`·`바로 교환 ↗` 액션 줄로 정돈(390px에서 겹침·어색한 줄바꿈 0). 검색/필터 0건이면 `조건에 맞는 코드가 없어요` + `필터 초기화` 1클릭 버튼(게임 칩·검색어·미사용만·★ 즐겨찾기 모두 초기화).
- **`/calendar/`·`/my/`·`/feed/`**: 핵심 액션(`캘린더 추가 +`·`캘린더 +`, `/my/` 주요 버튼)과 활성 필터 칩/보기 전환(`nexa-oneflow.css` 포함), 카드 hover/focus 피드백을 프리즘 포인트로 통일.
- **`/feed/` 390px 마감**: 054 블록의 2열 규칙이 069-F 1열 규칙을 덮어 날짜 기둥이 배지·제목과 겹치던 문제를 `@media (max-width:520px)`에서 한 열 카드로 재정렬하고 날짜를 카드 상단 메타 줄로 올렸습니다. 배지 줄 여백·제목/본문 줄간격을 정리하고 게임 배지(`.fd-g`)·허브 링크·출처 링크를 44px 터치 타깃으로 보강.
- 테스트: 신규 `tests/080/test_uxui_brand_080.py`(정적) · `tests/080/e2e_uxui_brand_080.py` Playwright(1280×800·390×844). 기존 079·078·077·076·074e·034e·064f·`run_js_tests.py` 회귀 통과.

## 2026-12-22 · 079 UX 2차 개선 + ‘만료됨’ 제보·원신 만료 확정

- 사용자 요청("이어서 ux개선할 부분들 더 개선해줘")과 실측 피드백("사용못하는것들 할수있는것들 구분해서 바로바로 반영")을 반영.
- **원신 만료 확정(2026-12-22 사용자 실측)**: `AZHGG7H2ZQZS`·`2BJ64QRZ7RT8` 을 `site/static/js/nexa-shared-data.js` ACTIVE→EXPIRED(`s:"dead"`, “2026-12-22 사용자 실측 만료 확인”)로 이동하고, 원신 허브 `CODES_OK/CODES_SOFT→CODES_DEAD`·FAQ JSON-LD도 최신화. 활성 42→40(원신 23→21), `/codes/` 활성 목록·다음 미사용 바·미사용 집계·원신 허브 교환 링크에서 빠짐. 사용자가 “이미 사용됨”을 본 13개 코드(`GENSHINGIFT`·`GS73XIABBB`·`GS73XDGELU`·`QYJWFB784MFL`·`YSUQJBOHAYII`·`QYJW92K1DS3X`·`QYJW21ZVV5Z8`·`QYJWQVRI39BE`·`KHTQ9H12ZRJO`·`GS73XANLRT`·`GS73XANALH`·`QIZSPTZEZGVG`·`IVYY6F3FI6ZM`)는 계정당 1회 제한이라 만료 처리하지 않고 활성 유지.
- **`/codes/` ‘사용 완료(내가 씀)’ vs ‘만료됨(코드 자체가 죽음)’ 분리**: 카드·복귀 배너·교환 토스트에 `만료됨` 버튼 추가. 누르면 브라우저 로컬 `nexa:codes:reportedExpired`(사용 완료 `nexa:codes:used`와 분리)에 저장되어 활성 목록·다음 미사용 바·미사용 수치·칩 카운트에서 즉시 제외되고, 만료 코드 탭의 해당 게임 그룹(자동 펼침) 하단에 `만료됨 · 내가 제보` + `되돌리기` 로 남음. 토스트에는 `되돌리기` 와 함께 코드명이 제목·본문에 자동 입력된 GitHub 이슈 제보 링크(`.../issues/new?title=...&body=...`)를 작게 제공. 공용 데이터에 `reportedKey`·`loadReportedExpired`·`saveReportedExpired` 와 `reportedMap` 을 받는 `splitCodes/summarize/getEligibleCodes/getCodesByStatus/unusedList` 추가.
- **`/codes/?game=<id>` 딥링크**: `genshin`·`starrail`·`wuwa`·`silver`(별칭 `silver-palace`·`hsr`·`wuthering`)로 접속하면 해당 게임 탭이 선택된 채 열리고(저장된 필터는 덮어쓰지 않음), 게임 칩을 바꾸면 `history.replaceState` 로 `?game=` 을 동기화(전체 선택 시 파라미터 제거, 탭 해시·`#today-*` 흐름 보존). 게임 탭을 고른 상태에서 `다음 미사용` 바가 비던 078 필터 버그도 `x.code` 기준으로 수정.
- **게임 칩 실시간 ‘미사용’ 뱃지**: 기존 활성 수 `<small>` 은 그대로 두고 별도 `data-unused` 뱃지(`미사용 N`, 사용이 생기면 표시)를 추가. `사용 완료` 체크·교환 토스트 `사용 완료`/`되돌리기` 때 목록을 다시 그리지 않고 즉시 증감.
- **복사 시각 피드백**: 코드 `복사` 버튼/카드 본문 클릭 시 `✓ 복사됨` + `is-copied` 표시 후 1.5초 뒤 `복사`로 복귀(링크·버튼·체크박스 클릭은 제외).
- **`/calendar/` 구글 캘린더 1클릭 추가 보강**: `googleLink` 를 `action=TEMPLATE&text=…&dates=…&details=…&location=…`(+ 시각 일정은 `ctz=Asia/Seoul` 마지막) 순서로 정리하고 종일 다일 일정 종료일을 반영. 남은 일정 카드 버튼을 `캘린더 추가 +`(`data-gcal="1"`, 지난 일정 카드는 숨김)로 바꾸고, `다음 일정` 레일 4건에도 `캘린더 +` 링크 추가.
- **PC 키보드 단축키**: 도구 페이지(`/codes/`·`/my/`·`/feed/`·게임 허브, `chrome.js`)에서 입력 중이 아닐 때 `/` → 보이는 검색창 포커스(값 있으면 선택), 검색창에서 `Esc` → 검색어 지우고 필터 복귀(빈 값이면 포커스 해제). 홈(`/ko/`·`/en/`·`/zh-hant/`)의 `/` 포커스와 `Esc` 2단계는 `search.js` 에서 브라우저 기본 지우기(input 이벤트 재발생)를 `preventDefault` 로 막아 패널이 바로 닫히도록 수정.
- **모바일 390px 마감**: `/en/` 카테고리 탭의 27px 가로 넘침을 `@media (max-width:420px)` 패딩·간격 미세 조정으로 해결(3언어 탭 넘침 0). `/my/` 바로 이동 런처 칩·링크형 `a.nx-reset`·헤더 `.nx-brand` 를 44px 터치 타깃으로 보강.
- 테스트: 신규 `tests/079/test_ux_polish_079.py`(정적) · `tests/079/e2e_ux_polish_079.py` Playwright(1280×800·390×844, 오버플로 0·깨진 이미지 0·JS 오류 0). 기존 077·078·076·074e·034e·064f 및 `run_js_tests.py` 회귀 통과.

## 2026-12-22 · 078 UX 종합 개선 (리딤 코드 동선 · 허브 딥링크 · 신뢰·가독성)

- 사용자 요청("이어서 더 ux개선할 부분들 개선해줘")에 따라 체감 효과 큰 UX 개선을 묶어 078 릴리스로 반영.
- **`/codes/` 다음 미사용 1탭 액션 바**: 상단 `#co-next`가 현재 게임/필터 범위에서 기한이 가장 임박한 미사용 공식 확인 코드를 보여 주고, 클릭 즉시 클립보드 복사 + `?code=` 자동입력 새 탭 + 다음 미사용 코드로 자연스럽게 이동. 미사용이 0개면 `모두 사용 완료!` 표시.
- **`/codes/` ‘미사용만’ 토글 + 사용 완료 하단 정리**: 기본은 기존처럼 전체 표시, 한 번 누르면 사용 완료(`is-used`) 카드를 숨김(`nexa:codes:unusedonly` 저장). 사용 완료 카드는 정렬에서도 목록 하단으로 내려가고 기존 흐림 스타일 유지.
- **`/codes/` 공식 교환 복귀 배너**: `바로 교환 ↗` 등으로 새 탭에 다녀와 `visibilitychange`/`focus`/`pageshow`로 돌아오면 `방금 연 {CODE}, 사용 완료할까요?` 슬림 배너(1탭 `사용 완료` / `닫기`)를 띄움(팝업 없음, `sessionStorage`로 새로고침에도 유지).
- **`/codes/` 모바일 390px**: 필터 칩을 한 줄 가로 스크롤로 바꾸고 칩·토글 터치 타깃을 44px 이상으로 키움. 가로 오버플로 0 확인.
- **게임 허브 리딤 딥링크**: 원신·스타레일 허브 코드 목록에 `바로 교환 ↗`(`NEXA_CODES.redeemUrl`의 `?code=` 자동입력), 명조 허브에 `복사 후 열기`(웹 교환 페이지 없음 — 가짜 쿼리 없음), 실버 팰리스 쿠폰 카드에 `바로 교환 ↗` 추가(만료 시 `applyCouponExpiry`가 숨김). 네 허브가 공용 `nexa-shared-data.js`를 읽어 같은 URL 규칙을 재사용.
- **`/calendar/` 신뢰·가독성**: `다음 일정`을 `nextActionMs`(진행 중이면 종료, 시작 전이면 시작) 오름차순으로 정렬해 진행 중 다일 일정의 `종료 D-9`가 임박한 `D-1` 일정보다 앞서지 않게 수정. 단일 시점 일정은 유형 명사(`만료/마감/종료/시작 D-n`, `오늘 …`)로 표기(기존 `종료 D-n` 호환 유지). 기간 필터 `기간→앞으로`, `전체→남은 일정`, 중복 `전체` 안내 제거, `전체 게임`·`지난 일정 포함` 명시, 메타 설명 게임 8종 최신화.
- **`/my/` 집계 기준·점검 시각**: 접힌 상세 안에만 있던 `#codes-helper` 집계 기준 1줄을 항상 노출하고, 하드코딩된 `2026-12-17 09:20`을 `NEXA_CODES.verifiedAt`(2026-12-21 16:00 KST) 동적 렌더로 교체.
- **`/about/` 3언어 최신화**: 게임 14개 타이틀(정식 출시 11 · 출시 예정 3), 게임별 허브와 공통 도구 4종(리딤 코드·게임 캘린더·업데이트 피드·MY NEXA), 리딤 코드 5상태 같은 현재 운영 기준으로 `ko/en/zh-hant` 소개 글 갱신.
- 신규 테스트: `tests/078/test_ux_polish_078.py`(정적 55) · `tests/078/e2e_ux_polish_078.py` Playwright 77(1280×800·390×844, 오버플로 0·깨진 이미지 0·JS 오류 0). 기존 077·076·074-E 회귀와 run_js_tests 전체 통과.

## 2026-12-22 · 077 리딤코드 원클릭 자동입력 딥링크 (공식 교환 편의성)

- 사용자 요청("복사 누르는 게 아니라 리딤 확인만 누르면 되도록")에 따라 `/codes/` 리딤 카드의 ‘공식 교환’을 **원클릭 자동입력**으로 개편.
- **자동입력 지원(실제 페이지로 확인)**: 원신 `genshin.hoyoverse.com/ko/gift?code=…` · 스타레일 `hsr.hoyoverse.com/gift?code=…` · 실버 팰리스 `silverpalace.elementagames.com/special/gift/?code=…` — 카드 링크 `href` 자체에 `?code=<encodeURIComponent(code)>` 를 넣어 새 탭이 코드가 채워진 교환 페이지로 바로 열림. 라벨은 `바로 교환 ↗`(툴팁에 자동 입력 안내).
- **미지원(게임 내 입력)**: 명조·포켓몬 챔피언스는 웹 교환 페이지가 없어 가짜 쿼리를 붙이지 않고, 기존 `게임 내 입력` 링크를 유지하면서 클릭 시 클립보드에 코드를 복사.
- **클릭 동시 복사 + 1클릭 완료 토스트**: 공식 교환 클릭 순간 `navigator.clipboard.writeText` 로 코드를 조용히 복사(실패해도 링크 이동은 막지 않음)하고, 하단 토스트에 `✓ 사용 완료` / `되돌리기` 버튼을 띄워 체크박스를 찾지 않아도 1클릭으로 기록. 토스트는 기존 체크박스와 같은 저장 키(`nexa:codes:used`)·집계·`NexaSync` 경로를 그대로 사용.
- **스타레일 링크 버그 수정**: 기존 `https://hsr.hoyoverse.com/ko/gift` 는 `/ko-kr/gift` → 404. 언어 경로 없는 `https://hsr.hoyoverse.com/gift` 로 교정(입력 방법·교환처 레일·FAQ·공용 데이터). 원신은 `/ko|/en|/zh-tw/gift` 모두 `?code=` 자동입력 확인, `/zh-hant/gift` 는 존재하지 않음.
- 공용 데이터: `nexa-shared-data.js` `GAMES[*].redeemCodeParam`(지원 여부) + `NEXA_CODES.redeemUrl(game, code)` 추가. `/codes/` 문구는 페이지 `html[lang]` 기준 ko/en/zh-hant 표(현재 코드 센터는 ko 단일 허브).
- 테스트: `tests/run_js_tests.py` 에 `run_redeem_deeplink_077` 추가, `tests/077/test_redeem_oneclick_077.py`(35) · `tests/077/e2e_redeem_077.py` Playwright 42(1280×800·390×844 오버플로 0·깨진 이미지 0·페이지 오류 0). 스크린샷 `work/deploy-077-shots/codes-ko-1280x800.jpg`·`codes-ko-390x844.jpg`.

## 2026-12-22 · 076 NEXA A안 「프리즘 넥서스」 로고 적용 (헤더·파비콘·앱 아이콘)

- 사용자 승인("응 적용 후 배포")에 따라 확정된 A안 프리즘 넥서스 N 로고 세트를 사이트 전 페이지 헤더·파비콘·앱 아이콘에 적용.
- **헤더**: `base.html`·`build_extra` 의 글자 N/옛 심볼 → 가로 로고 `assets/img/brand/nexa-logo-light.png`(라이트) · `nexa-logo-dark.png`(다크), 28px(좁은 화면 26px). `html[data-theme]` 로 테마에 맞게 자동 전환. 데스크톱 브랜드 영역 208→244px(롱타이틀 말줄임 해소), 좁은 폰(≤480px)에서는 왼쪽 심볼(프리즘 N)만 잘라 보여 통합 검색창·헤더 버튼 자리 유지 → 360~1440px 전 페이지 가로 오버플로 0.
- **파비콘·앱 아이콘**: `brand/favicon-32.png` · `favicon-64.png`(둥근 모서리), `apple-touch-icon.png`(180), PWA `icon-192/512/maskable-512`(A안 아이콘 원본에서 재생성, base64 번들 갱신), `manifest.webmanifest` 에 PNG 32/64 등록(SVG 항목 제거). JSON-LD 조직 로고 경로(`apple-touch-icon.png`) 유지. lol 허브의 빈 초상화 자리표시도 새 아이콘.
- **생성기**: `scripts/make_brand_assets.py` — 원본 3종(가로 다크/라이트·정사각 아이콘)에서 타이트 크롭·투명 변환·리사이즈해 `site/static/img/brand/` 와 번들 3종을 갱신. 옛 심볼(`nexa-mark.svg`·`favicon.svg`)은 기존 링크·내부 용도로만 남김. `make_share_assets.py` 는 OG 카드 전용으로 정리.
- **검증**: `build.py --clean`, `check_build.py` 오류 0·경고 0(HTML 135), `run_js_tests.py` 전체 통과, `tests/076/test_brand_logo_076.py` 100 통과. Playwright 로컬 스윕 162조합(360·390·430·600·768·820·1024·1280·1440 × 18페이지) 가로 오버플로 0 · 깨진 이미지 0 · 제목 잘림 0.

## 2026-12-22 · 075 경쟁 브랜드 전면 표기 정리

- LoL 협곡: 'PS 점수'→'종합 점수', 정렬 'PS순/PS 점수순'→'추천순', 실측 배너·표 하단·밴 카드·노트에서 LOL.PS 브랜드 제거(실측 집계로 표기, 출처 링크는 작은 '출처 ↗'로 유지).
- TFT: 탭 메타·집계 기준·덱 카드·성향 그래프·동적 노트·메모·og 설명·i18n(ko/en/zh)의 OP.GG 전면 표기를 '19.2 메타 집계'로 교체. 푸터·가이드 작은 출처 표기와 원본 링크는 정직한 출처로 유지.
- 원신/스타레일/명조/실버: 로스터 부제·티어 기준·모달 출처 문구의 Prydwen/Game8 등 브랜드를 '커뮤니티 등급/빌드표'로 교체(푸터 자료 출처는 유지). calendar 출처 이름, 코드/포켓몬/ARC/메이플 주석의 참고 사이트명도 정리.
- 수치·데이터 변경 없음. 테스트 `tests/075` 신규, 기존 단언(034b·067·068b·070b·071b·072b·073b) 새 표기로 갱신.

## 2026-12-22 · 074-E 홈 전면 리디자인 (고밀도 다크 게이밍 UI · 4섹션 · 검색 버그 수정)

- **홈 4섹션 압축**: 56px 슬림 고정 헤더(로고 · 통합 검색창 `/` · 리딤 코드/캘린더/MY NEXA · 언어) + Section 1(내 게임 & 전체 게임 허브 14종) · 2(바로 쓰는 인기 도구 6개, 3열) · 3(최신 공략 가이드 4개). 기존 히어로·점프 내비·오늘의 NEXA·최근 업데이트·추천·퀵툴·도구 30개·출시 일정·FAQ·개인화 목록·온보딩 다이얼로그 삭제.
- **AI 생성물 티 제거**: “게임을 바꿔도 같은 자리” 홍보 섹션, 카드의 ‘게임 상태·데이터 연동 완료’ 문구 삭제(출시 예정만 우상단 ‘예정’ 뱃지 1개). 1~2글자 원형 배지 → 게임별 16:9 썸네일(실제 webp 14장, 실패 시 다크 그라데이션+타이포 커버). 데이터 없는 2027 출시 예정(팰월드 모바일·PUBG: DED.NET)은 ‘출시 정보 보기’ 버튼 1개만.
- **카테고리 탭 & 즐겨찾기 우선**: 전체 / 오픈월드 RPG / 전략·배틀 / 슈터 / 출시 예정. 도구 4종(codes·calendar·my·feed)은 게임 목록에서 제외. ★한 게임을 그리드 맨 앞으로 정렬.
- **디자인 시스템**: #0B0D12 / #131722 / #22283A / #F1F5F9 / #94A3B8, 홈은 다크 고정(테마 토글 제외). 신규 `site/static/css/nexa-home-dark.css`(홈 전용). 카드 내부는 [게임명 + 바로가기 칩 최대 3]만.
- **검색 버그 수정**: 로딩(⏳status)과 무결과(empty) 상태를 상호 배타로 고정(render 단일 경로 + `viewState`/`panelVisibility` 순수 함수). 검색어 입력 전에는 ‘인기 게임 / 자주 쓰는 도구’ 노출(헤더 검색창·오버레이 모달 공통). 색인 URL은 meta → 스크립트 주소 기준 상대 후보 → 루트 후보 순차 재시도(하위 경로 `/ko/` · base-path 배포 대응), `assets/data/search.json` 고정 별칭도 함께 생성.
- **테스트**: `run_js_tests.py`에 074-E 회귀 추가(상태 배타·인기 목록·색인 후보·즐겨찾기 우선·4섹션 마크업), `tests/074e/test_home_dark_074e.py` 신규. 074-E로 삭제된 섹션을 가정하던 단언만 최소 수정(목록은 PR 본문).

## 2026-12-22 · 074 LoL 증바람/협곡 전면 정리 (A~E 통합) + 자동갱신 날짜경계 수정·명조 4.0 배지

- **A 탭/헤더/도감**: 탭 순서 증바람/협곡(솔로 랭크)/전체 챔피언/증강 도감/LCK/초보 가이드, 헤더(칩·제목·부제·출처 노트·문서 제목)가 탭을 따라감. 도감 카드는 아이콘+이름+역할·영문명+티어 배지만(난이도·공/방/마 숫자는 상세 바에서만), 그리드 밀도 상향.
- **B 증바람 목록**: 포지션 구분 전부 제거(한눈표·필터·카드/티어표/모달 라인 표기, 선픽 안전 카드 삭제, 아군 점수 포지션 +1 제거 — 역할군만 표기). 전체 챔피언 173명 그리드 신설(상세 추천 24명은 티어 배지·빌드 모달, 나머지는 도감 상세 연결, 없는 티어/빌드는 만들지 않음), 검색·필터 공유. '보정 미확인' 화면 표기 숨김(데이터 기록은 유지).
- **C 하단 통합 카드**: 팀·리롤/카운터/아군/역할 유연을 한 카드 세그먼트로 통합, 챔피언 칩 24개 반복 나열을 슬롯 보드(내 챔피언·우리 팀 5·상대 팀 5)+검색 1개로 교체(가이드 팀 도구 포함, 상태 공유). 선픽 안전은 협곡 개념이라 역할 유연 픽(담당 역할 축 수×3+편집 티어 점수)으로 전환. 아군 점수는 B 판단대로 +3/+2만(포지션 겹침 +1 제거).
- **D 협곡/솔로**: 제목·배지로 협곡 전용 구획 분리("증바람 티어·증강과는 별개"), 포지션 칩 5등분·협곡 포지션 라벨, 표 밀도 압축·팁 1줄, 정렬 칩 단일화, 밴/꿀픽 카드를 표 아래로. 탑 실측/타 포지션 편집 추천 구분과 출처 표기는 유지, 수치 변경 없음.
- **E 자동갱신/명조**: auto-refresh 첫 예약 실행 실패 원인은 워크플로가 아니라 JS 테스트 068-E 고정 시각 단언이 실버 쿠폰 강등 전 데이터를 전제한 것 — 픽스처 주입으로 강등 전후 모두 통과하게 수정하고, 강등 결과(SILVERPALACE1214 EXPIRED+보고서)를 반영. 명조 배지 3.8→"4.0 개막 · 티어 3.8 기준"(홈·허브·feed, 티어 기준 정직 표기 유지). 스타레일 4.8 경계는 깨짐 없음 확인.
- 통합 수정: `tests/run_js_tests.py` setTab 하네스에 applyHero/loadRoster 스텁, 064f·064b·068d 단언을 새 동작(활성 42·명조 4.0 배지·강등 반영·포지션 필터 제거) 기준으로 갱신.
- 테스트 `tests/074b`·`074c` 신규.


## 2026-12-22 · 073 대형 플랫폼 장점 정제 (A~F 통합) + 072 배포 실패 수정

- **A 홈/검색**: 섹션 점프 내비+스크롤스파이(Steam/YouTube), 출시 상태 필터 전체/라이브/출시 예정(Steam), 오타 교정 안내(Google), 검색 결과 ★ 토글(Steam 위시리스트).
- **B LoL/TFT**: 섹션 빠른 이동 바(Discord/OP.GG/lolchess), LoL 핵심 아이템 역찾기 38종(OP.GG, 편집 추천 표기), TFT 덱 성향 산점도+4그룹(OP.GG 그래프, 19.2 출처).
- **C ARC/포켓몬**: ARC 플래너 프리셋 슬롯 3+공유 링크, 상대 무기 역찾기 칩(편집 추천), 한 탄창 총피해 비교(전탄 명중 가정), 포켓몬 파티 공유 링크·공격 커버리지 n/18·스피드 대결.
- **D 명조/원신/스타레일**: 티어 행 뷰(Prydwen), 무기종 facet(Game8/Prydwen), 내 보유 요약·역할 커버리지(HoYoLAB), 파티/대안 상호링크.
- **E 메이플/STS2/실버**: 메이플 직업 딥링크+최근 본 직업, STS2 카드 북마크, 실버 최근 본 캐릭터+쿠폰 만료 강등 구멍 4곳 메움.
- **F SEO/신선도**: 타이틀별 OG 카드 18장(Steam 캡슐/OP.GG), 언어별 RSS, 404 복구 동선, PWA 아이콘 192/512+maskable, 홈 LCP fetchpriority. 카드·아이콘은 바이너리 push 불가로 base64 번들(`scripts/share_assets_data.py`)에서 빌드 시 풂.
- **072 배포 실패 수정**: `tests/run_js_tests.py` 068-E 단언을 날짜 경계 기준(실버 쿠폰 12-22 00:59·명조 4.0 점검 12:00 KST)으로 교체 — 만료/종료 후 강등·제거를 단언.
- 테스트 `tests/073a`~`073f` 신규.

## 2026-12-21 · 072 게임별 UI/UX 최적화 (A~F 통합)

- **A 홈/검색**: 게임 목록 결과 개수 칩+필터 초기화, 초성·붙여쓰기 검색 강조, Alt+N 키 칩, Esc 2단계(닫기→지우기).
- **B LoL/TFT**: 증바람 상황별 아이템 역찾기·증강 역찾기, TFT 덱 피벗(갈아타기) 후보·증강 역찾기(편집 표기, 새 수치 없음).
- **C ARC/포켓몬**: ARC 보유 진행 스트립·다음 목표 칩·맵 해금 요약/토글·상세 앞뒤 이동, 포켓몬 상세 링크 복사·타입 지형 점프·배틀팀 공통 약점·상성 피커 동기화 수정.
- **D 명조/원신/스타레일**: 패치 단계 스테퍼(개막 단정 없음), NEW 티어 라벨 복붙 버그 수정, 명조 T1.5 필터 누락 수정, 스타레일 카운트다운 라벨 수정.
- **E 메이플/STS2/실버**: 실버 쿠폰 만료 경계 강등 구멍 4곳(feed·MY·홈 today·JSON-LD) 메움, 메이플 스타포스 입력 저장·초기화 카운트다운 KST 수정, STS2 덱 플랜 저장·복원.
- **F SEO/신선도**: sitemap 등재 전 페이지 JSON-LD dateModified=lastmod 정합+화면 데이터 갱신일 표기, check_build 가드 강화, auto_refresh 허브 방치 경고.
- 테스트 `tests/072a`~`072f` 신규.

## 2026-12-21 · 071 게임별 UI/UX 최적화 (A~F 통합)

- **A 홈/검색**: 홈 게임 목록 "★ 내 게임만" 필터(장르 AND·저장·즉시 반영), 7일 이내 갱신 카드 "최근 업데이트" 배지, 최근 검색어 핀 고정, Ctrl/⌘+Enter 새 탭, 히어로 검색 placeholder 인기어 순환.
- **B LoL/TFT**: 내 챔피언 아군 시너지 TOP5·선픽 안전 TOP6(공식 표기·편집 추천), TFT 보유 유닛으로 덱 찾기 TOP3·첫 재료로 덱 방향 TOP3.
- **C ARC/포켓몬**: ARC PvE 티어 분포 스트립·목록/카드 보기 토글(저장)·무기 상세 딥링크, 포켓몬 타입 칩 그리드(select 양방향 동기화)·상세 순위 앞/뒤 이동·스피드 구간 라벨·빈 결과 단계 완화.
- **D 명조/원신/스타레일**: 단계별 체크 분리(단계 전환 시 새 체크·이전 보존·기존 저장 승계), 원신 체크리스트 신설, 진행 바+다음 할 일+초기화, 인간화된 D-day 한 줄(명조 4.0·스타레일 4.8 개막 전환 준비).
- **E 메이플/STS2/실버**: 메이플 내 직업 고정 칩, STS2 유물 검색+★ 강한 유물만, 실버 쿠폰 `SILVERPALACE1214` 만료 강등 잔여 표면(빠른 진입·히어로·가이드 팁·FAQ·메타) 메움.
- **F SEO/신선도**: og/twitter image alt를 페이지 제목으로, meta description 160자 상한 전 페이지 강제, 가이드 article:section/tag+화면 날짜 `<time datetime>`, OG 이미지 크기 실측 가드, auto_refresh 보고서 한눈에 보기.
- 통합 수정: 기존 `tests/069` extra_social_meta 실패(인스턴스 없이 호출) 1줄 수정으로 해소.
- 테스트 `tests/071`·`071b`·`071d`·`071e`·`071f` 신규.
## 2026-12-21 · 070 게임별 UI/UX 최적화 (A~F 통합)

- **A 홈/검색**: 검색 결과 더 보기(10→24, 잘림 `+` 표시), Tab 자동완성·활성 항목 스크롤, 빈 패널 그룹 헤더, 게임 정렬(기본/최신/이름)+카드/목록 토글 저장, 업데이트 레일 좌우 버튼+진행바.
- **B LoL/TFT**: 포지션×티어 한눈표(클릭 필터), 상대 팀 카운터 픽(최대 5명, 편집 점수), 솔로 밴할 3·저밴 꿀픽 3(탑 실측/타 포지션 편집 표기), TFT 겹치는 덱 피하기, 덱 한 판 메모 복사.
- **C ARC/포켓몬**: ARC 이론 DPS(가정 명시)·DPS순 정렬·비교 행, 최근 본 무기 칩, 포켓몬 랭킹 TOP25 펼치기, 최근 본 포켓몬 칩, 타입 필터 개수 병기.
- **D 명조/원신/스타레일**: 명조 4.0 단계 전환을 본문 일정표·레일·코드 탭·체크리스트까지 확장(티어 3.8 기준 정직 표기), 원신 다음 경계 타이머, 스타레일 4.8 준비 체크리스트·예상 시각 경과 시 `확인 전`.
- **E 메이플/STS2/실버**: 실버 쿠폰 만료 강등 구멍(가이드 팁·aria·FAQ) 메움+`오늘 마감` 오표기 수정, 메이플 낡은 `D-1 하이퍼 버닝` 날짜 판정 교체, 결과 한 줄 복사, STS2 히어로 실제 캐릭터 아이콘 그리드, 덱 플랜 복사.
- **F SEO/신선도**: 가이드 75쪽 og:type article+발행/수정 시각, 허브 공통 메타 완성(전 HTML 134/134), manifest.webmanifest 신규, sitemap lastmod 잠재 버그 예방, check_build 가드.
- 테스트 `tests/070`·`070b`·`070d`·`070e`·`070f` 신규.
## 2026-12-21 · 069-A 홈/검색+SEO/신선도 (로컬, 미배포)

- **최근 업데이트 레일**: 기존 `updated`/`updated_at`만으로 최신순 8건, 표지+상대시간(오늘/어제/N일 전)+날짜, 점 색상(오늘/7일/그 외). 상대시간은 hub.js가 방문 날짜로 재계산.
- **검색**: 홈 인라인 `?q=` URL 동기화(replaceState)·뒤로가기 복원·검색 링크 복사, 결과 신선도 칩(MM-DD 업데이트), 로딩 스켈레톤, 결과 개수 aria-live, 하이라이트 전체 일치·겹침/이스케이프 안전.
- **SEO**: robots 큰 미리보기 허용, og:locale:alternate·og:image:type·twitter:image:alt(본체+독립 허브), WebSite alternateName(ko)·dateModified(실제 갱신일), sitemap 이미지 확장(허브 OG·게임 표지 38건), 루트/바로가기 밝은 배경.
- 테스트 `tests/069/` 59건 신규. 065(인기검색·카테고리필터)·066(빠른이동·개인화랭킹)과 비중복.

## 2026-12-21 · 068 LoL 보완 (A~E 통합)

- **챔피언 상세 KPI(A)**: 티어·순위·평가·1순위 증강·핵심 룬 한눈에, 스킬 표, 칼바람 보정 양방향 바, 빌드 경로 타임라인, 룬/주문 실제 아이콘, 증강 등급·이유, 카운터 상성 바. 새 수치 없이 기존 편집 데이터만 사용.
- **티어/랭킹(B)**: 티어 배지 색상·그룹 헤더·범례, 솔로 정렬 칩·편집 티어 필터·해시 딥링크, 다른 포지션 이동 칩, 수치 바 기준 고정·정직화, 모바일 포지션 5열.
- **빌드/룬/카운터(C)**: 구매 순서 4단계 스테퍼, 상황별 아이템 선택 가이드, 룬 페이지 5경로 시각화, 카운터 상성 검색, 빌드/룬 요약 복사.
- **증바람 첫 화면(D)**: 3단계 흐름 스트립, 선택 챔피언 빌드/증강 패널, 팀 조합 진단 개선, 리롤 판단 카드, 역할군 필터.
- **도감 검색/탐색(E)**: 자동완성(즐겨찾기→최근·키보드·IME 가드), 난이도 필터·즐겨찾기만, 카드 정보 밀도, 방향키 이동, 빈 결과 단계 완화.
- 테스트 `tests/068a`·`068b`·`068d`·`068e-lol` 신규(C는 전용 테스트 없음, 마커·JS 전체로 검증).

## 2026-12-21 · 067 LoL/증바람 집중 보완 (A~E 통합)

- **챔피언 상세 12→24명(A)**: 미스 포츈·세라핀(S+) 등 신규 12명 추가, 전원 시작/코어 3종/상황 빌드·추천 룬·스킬 순서·카운터·증바람 팁 완비. 신규 12명 칼바람 보정치는 미확인 표기, 티어·빌드 등은 패치 26.24 NEXA 편집 추천 명시.
- **증바람 가이드(B)**: 역할군별 추천·리롤/벤치 판단·초중후반 운영·팀 조합 체크 도구·증강 등급별 선택 원칙.
- **솔로 전 포지션(C)**: 탑 TOP 10 실측 유지 + 정글·미드·원딜·서폿 각 9명 편집 추천 티어(수치 없음·실측과 배지 구분), 카운터·팁·상세 연결.
- **도감 고도화(D)**: 스킬 P/Q/W/E/R 공식 상세, 레벨 성장 스탯, 챔피언 비교 2~3명, 즐겨찾기/최근 본 챔피언, 증바람·솔로 이동 버튼.
- **증강 비교·SEO(E)**: 비교 결과 공유 링크·요약 복사, 시너지 조합 카드, 추천 증강 하이라이트, 초보 가이드 FAQ+FAQPage JSON-LD.
- 테스트 `tests/067/` 5종 신규, 065/066 카운트 동기화.

## 2026-12-21 · 063-C 데이터 신선도

- **쿠폰 재점검(2026-12-21 14:12 KST)**: 원신 공식 코드 `GS73XDGELU`(GS73X 묶음 계정당 1개) 신규 등록, 실버 팰리스 `SILVERPALACESPB`는 12-20 추적기 다수가 사용 가능으로 표기해 만료 확정에서 만료 확인 중으로 되돌림. 활성 37건(공식 20·성공 제보 1·미검증 10·확인 중 6). 판정 갈리는 코드(AZHGG7H2ZQZS·CDOF4X83H7X2·5S6ZHRWTDNJB·4TKSX77Y58QK·CTK5DRQVT48F)는 확인 중 유지.
- **버전·일정**: 메이플 현재 1.2.422(2)(12-18 마이너)·수치 1.2.421 기준을 라벨·허브에 명시. 캘린더 다가오는 일정 13건 재확인, 스타레일 오프닝 기프트 마감(12-23 06:59) 추가. 명조 4.0(12-22)·스타레일 4.8(12-23)은 아직 미적용이라 현행 라벨(3.8·4.7) 유지.
- **자동화 경고 후속**: 쿠폰 점검일 경과 경고 해소. 실버 `SILVERPALACE1214` 긴급 경고는 만료(12-22 00:59) 전까지 정상 유지. 가이드 언급 전부에 만료일을 병기하고, `auto_refresh`가 만료일 병기 언급은 만료 후 정리 경고에서 제외하도록 개선(`tests/063/`).

## 2026-12-21 · 060-C 데이터 신선도·자동화 확장

- **낡은 라벨 갱신**: 홈 원신 라벨 7.2→7.3(허브는 이미 7.3, 2026-12-16 적용), 메이플 라벨에 현재 버전 1.2.422 명시. 전 게임 버전·쿠폰·일정 대조 결과 나머지는 최신(명조 3.8→12-22 4.0, 스타레일 4.7→12-23 4.8 예정 포함).
- **auto_refresh 확장**: 쿠폰 만료 임박(7일) 경고, 쿠폰 점검일(3일)·캘린더 checked(7일) 경과 경고, 허브 제목 버전>홈 라벨 불일치 감지, `http_version_sources`(URL+정규식) 범용 버전 소스, `--strict`(경고 시 종료 3), 보고서 신선도 섹션·`WARNINGS/NEEDS_REVIEW` 플래그. tz 오프셋 expireAt·동일 내용 중복 항목 강등 버그 수정. 테스트 `tests/060/` 11건.
## 2026-12-20 · 050 ARC Raiders 허브 전면 개선

- **무기 행 정보 설계**: 26종마다 한줄 설명(기존 note에서 도출한 편집 요약), ARC 장갑판 효과성 배지(탄약 관통 등급 3단계: 중량·에너지·런처=매우 효과적, 중형=다소, 경량·산탄=약함), 핵심 스펙(탄창·개조 슬롯 수·헤드 피해·탄약 1발 무게/스택)을 한눈에 표시. 장갑 효과 필터 추가, 비교표·상세 모달에도 같은 항목 반영. 무기 자체 무게는 위키 표에 없어 표시하지 않음(각주 명시).
- **가이드 탭 신설**: 초보 가이드(첫 10판), 상황별 추천 로드아웃(솔로·파밍·PvP·ARC 사냥, 플래너 프리셋 연동), 파밍 팁, 탈출 팁. 전부 기존 허브 데이터(무기 티어·증강·방패·맵·ARC 드랍·체크리스트) 기반이며 출처·편집 판단임을 명시.
- **동선**: 상단 목적별 빠른 진입 4종(무기 고르기·로드아웃 짜기·맵·적 공략·초보 가이드), 섹션 앵커(#weapons-table 등)와 해시 라우팅으로 탭 전환+스크롤 동시 처리, 가이드 목차 앵커. 홈 모듈·검색 도구에도 가이드 등록(build.py mods·i18n 3언어·apps.json tools).
- 기존 이미지(지연 로딩)·비교·플래너·모달·체크리스트 유지. 테스트: `tests/050/arc-hub/arc-hub.test.js` 80건 + `run_js_tests.py` 050 게이트 추가.

## 2026-12-20 · 047 통합 (기준 integration `3e5805e8`)

- **사전 렌더링 확대(A)**: TFT 파일럿을 9개 허브(genshin·wuwa·starrail·codes·lol·pokemon·arc-raiders·maplestory·sts2)까지 확대해 총 10/14. 초기 HTML에 요약·도구 링크·noscript 생성(허브당 가시 텍스트 +158~196자), 제외 4개(calendar·feed·my·silver-palace)는 무변화.
- **홈 가독성(B)**: 섹션 간격·구분선·제목 악센트·설명 한 줄로 정보 위계 통일, 추천 카드 칩 한 줄 고정·장르 간격 이중 적용 해소, 글자 하한 상향, 임박 마감 pill 44px CTA화와 범위 해시 동기화, 오늘 섹션에서 MY 오늘 할 것으로 가는 링크 추가.
- **성능(C)**: ARC 허브 이미지 번들(291KB)을 탭/모달 수요 로딩으로 전환하고 무기 아이콘·이미지 시스템(7허브)을 defer해 초기 블로킹 JS 제거(ARC 초기 총합 gz 추정 444KB→227KB, -49%). 로드 전·실패 시 기존 SVG/텍스트 폴백 유지.
- 테스트: prerender 기대값 확대 동기화, `tests/047/perf/perf.test.js` 신규 39건, 홈 가독성 UX 회귀 추가.

## 2026-12-18 통합 릴리스 #37

홈 도구 중복 정리, 관심 게임 쿠폰 연결, MY 숙제 및 파티 저장 호환, 캘린더 필터 분리, 전체 쿠폰 기록 초기화 확인, 명조 편성 슬롯 보존과 8개 게임 도구 개선.

## 2026-12-18 게임 허브 점검

게임 허브의 버전·픽업 표시와 홈 3개 언어의 고정 코드 수치 수정. ARC 무기군 9종·맵 7종, STS2 직업 6종 자체 SVG 추가.

## 2026-12-18 · #32 LoL·TFT 핵심 아이템 이름 확인

`/lol/` 챔피언 카드와 `/tft/` 덱 목록에서 아이콘을 누르면 상세 모달 없이 그 카드·행에만 핵심 아이템 전체 이름(중복 장착은 `아이템명 ×2`)이 보입니다.

## 2026-12-18 TFT

TFT 고정 현재 패치·예정일 제거, 과거 통계 명시 및 Riot 공식 업데이트 연결. 아이템 44종 Data Dragon 적용.

## 2026-12-18 · #20 홈 인라인 검색

홈 검색 결과가 추천 카드 위에 표시되도록 상단 잘림을 수정했습니다.

## 2026-12-18 · #25 모바일 첫 화면

ARC 버전 상세 접기, 모바일 포챔스 상위 5개 장식 축소, 이미지 출처 수정 및 무기 비교 키보드 조작 개선.

`main` 브랜치 커밋 기준(총 108커밋, 2026-12-16 13:24 현재). 배포 커밋(`deploy-root` → `root-pages/main`)은
`배포: …` 메시지를 따로 갖습니다. 형식은 날짜 · 시각(KST) · 커밋 · 내용.

---

## 2026-12-18

### 13:40 — 업무 024-A: LoL·TFT 목록에서 핵심 아이템 이름 확인 (브랜치 `fix/lol-tft-item-names-024a`, 이슈 #32, PR 검토 대기)
- **기준**: `source` `2119ff50270e08842d9ff2965f55989f1d10da9a` (PR #31 업무 023-A 병합 후 최신, 착수 시 원격 재확인) · 별도 worktree(`work/task-024a-wt`) · `source`/`main` 직접 수정·병합·운영 배포·force push 없음 · 작업 범위 `/lol/`·`/tft/`·`tests/run_js_tests.py`·`CHANGELOG.md`·`HANDOFF.md`·`docs/screenshots/task-024a/` 한정 (PR #31·기존 데이터·새 외부 이미지·`Closes #32` 미사용).
- **LoL `/lol/`** (`site/extra/lol/index.html`):
  - 챔피언 카드의 핵심 아이템 아이콘을 **챔피언 선택 버튼(`.cp-btn`) 밖 형제 버튼(`.cp-item`)으로 분리**했다(버튼 중첩 금지). 각 아이템 버튼은 `type="button"`·`aria-pressed`·`aria-label="애쉬 핵심 아이템 크라켄 학살자 — 이름 확인"`을 갖고, `title` 없이도 동작한다. 클릭·탭·Enter/Space로 `toggleItemPeek()`가 그 카드에만 `.cp-item-name`(전체 이름, 중복은 `아이템명 ×2`, 예: `무한의 대검`·`무라마나` 같은 첫 글자도 전체 이름으로 구별)을 표시하고 `#cp-item-live`(role=status, aria-live=polite)로 알린다. 다시 누르면 숨김. 아이템 조작은 `pickChamp()`·`openModal()`을 호출하지 않아 챔피언 선택·상세 모달이 잘못 열리지 않는다. 다시 그린 뒤 같은 아이템 버튼으로 포커스를 복원한다.
  - `groupItems()`·`itemLabel()`로 같은 이름 중복 장착을 `{name, count}`로 묶어 `이름 ×N`으로 표시한다(현재 LoL 기본 빌드는 중복 0, 데이터로 대비). 아이콘은 기존 데이터의 Data Dragon `img`를 그대로 쓰고, 이미지 실패 시 기존 `.lol-img-fb`/NXS 대체 타일 경로가 그대로 동작한다.
  - 카드 높이 유지: 아이템 버튼 20×20px(기존 아이콘과 동일)·터치 영역은 `::after`로 확장해 레이아웃을 늘리지 않았다. 첫 화면 카드 노출 수 동일.
  - 부수 회귀 수정: 챔피언 검색창 `onblur="closeComboSoon('champ')"`가 찾는 함수가 전역에 노출되지 않아 키보드로 검색창을 Tab으로 지나가면 `closeComboSoon is not defined` 오류가 나던 것을 `window.closeComboSoon = closeComboSoon;`으로 고쳤다.
- **TFT `/tft/`** (`site/extra/tft/index.html`):
  - 덱 행을 전체 `<button>`에서 `<div class="deck">`로 바꾸고, 행 전체를 덮는 상세 버튼(`button.deck-hit`, `aria-label="… 상세 보기"`)과 아이템 버튼(`button.dk-item`)을 **형제**로 두었다(버튼 중첩 금지). 텍스트 그리드 자식은 `pointer-events:none`으로 클릭을 상세 버튼에 통과시키고, `.dk-items`만 위(z-index 2)에 올린다.
  - 덱 행의 주요 아이템은 `deckItemGroups()`로 중복 장착을 묶어(하이퍼팝 코부코 리롤 `가고일 돌갑옷 ×2`+`워모그의 갑옷`, True Damage 키아나 리롤 `정의의 손길 ×2`+`밤의 끝자락`) 2개 타일 + `×2` 배지로 그린다. 타일마다 `aria-label="… 주요 아이템 정의의 손길 ×2 — 이름 확인"`·`aria-pressed`를 갖고, 클릭·탭·Enter/Space로 `toggleDeckItem()`이 그 덱 행에만 `.dk-item-name`(모바일은 4번째 줄, 데스크톱은 행 아래)을 표시하고 `#deck-item-live`로 알린다. 다시 누르면 숨김, 조작 뒤 포커스를 같은 타일로 복원. `openDeck()`은 열리지 않는다.
  - 행 높이·열 구조 유지(데스크톱 5열, 모바일 3행). 선택한 덱 행만 이름 한 줄(모바일 +22px·데스크톱 +27px)만큼 늘어난다.
- **회귀 테스트**: `tests/run_js_tests.py`에 `run_lol_tft_item_names_024a` 신규(24종) — 두 페이지 실제 인라인 스크립트를 QuickJS 가짜 DOM에서 실행해 ① 아이템 버튼이 `.cp-btn`/`.deck-hit` 안에 중첩되지 않은 형제인지, ② 선택 전에는 이름이 상시 표시되지 않고 선택한 카드/행에만 전체 이름(중복 `×2`, 같은 첫 글자 `무한의 대검`/`무라마나`, `정의의 손길 ×2`/`밤의 끝자락`)이 표시되는지, ③ 아이템 조작 시 챔피언 선택·상세 모달이 열리지 않는지, ④ 챔피언 선택·3택 비교기·상세 모달·덱 상세 모달이 그대로 동작하는지, ⑤ `groupItems`/`itemLabel` 중복 묶기와 `closeComboSoon` 전역 노출을 확인.
- **검증**: `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `python3 -W error tests/run_js_tests.py` **24종 통과** · `verify_codes_b19.py` · `verify_codes_issue21.py` · `verify_images.py` **오류 0·경고 0**(허브 14종) · `verify_game_data_v1.py` 통과 · Playwright Chromium 390×844·1280×800 **110/110 검사 통과**: 마우스·터치 탭·키보드(Tab→아이템 버튼이 선택/상세 버튼 바로 다음 형제, Enter/Space 토글, 포커스 유지, Escape 오작동 없음)·이미지 차단(ddragon 차단 시 LoL 대체 타일 36개, 이름·선택·비교·모달 정상; TFT 이름·모달 정상) 확인, 가로 넘침 0px, 페이지 콘솔 오류 0(외부 `giscus.app` 404 2건은 전후 동일).
- **전후 첫 화면 노출 수(동일)**: LoL 390×844 **9장 노출/6장 완전**(카드 높이 174px) · 1280×800 **12/12**(177px) · TFT 390×844 **4행 노출/3행 완전**(행 높이 113px) · 1280×800 **5/4**(61px) — 전부 변경 전후 동일. 아이템 버튼 36개(LoL 12×3)·25개(TFT 9덱×3−중복 묶음 2) 모두 버튼 안 중첩 0. 전후 캡처 `docs/screenshots/task-024a/` 16장(로컬 원본 `work/task-024a-screenshots/`).

### 13:25 — 업무 023-A: 포챔스 형식별 안내 & ARC 비교 키보드 동선 개선 (브랜치 `fix/pokemon-arc-ux-023a`, 이슈 #29, PR 검토 대기)
- **기준**: `source` `c5e192f81bbe0c17a4b16ece879dde5780bd663b` (시작 시 원격 재확인) → 작업 중 최신 `source` `52f2234c`(PR #28 022-A·PR #30 이슈 #20 병합)를 브랜치에 병합해 `CHANGELOG.md`·`HANDOFF.md` 충돌만 양쪽 보존으로 해소하고 `dist` 전체 재빌드 · 별도 worktree(`work/task-023a-wt`) · `source`/`main` 직접 수정·병합·운영 배포·force push 없음 · 작업 범위 `/pokemon/`·`/arc-raiders/`·관련 테스트·`CHANGELOG.md`·`HANDOFF.md`·`docs/screenshots/task-023a/` 한정 (PR #28·#30 변경분과 이슈 #20·코드센터·공통 CSS는 수정하지 않음, `Closes #29` 미사용).
- **포챔스 `/pokemon/`** (`site/extra/pokemon/index.html`):
  - 행 선택은 그대로 상세·약점 갱신 (`selectMon`)만 하므로 안내를 `행을 누르면 타입 상성 계산기에 들어갑니다` → `행을 누르면 상세·약점을 봅니다`로 실제 동작에 맞췄고, 선택 행에 `aria-pressed`·`aria-controls="detail"`를 붙였다.
  - 계산기 이동 버튼을 명확히: 상세 패널 `상성 계산기에 넣기` → `타입 상성 계산기에서 보기 →`(`aria-label="한카리아스 타입 상성 계산기에서 보기"`), 약점 줄 `18타입 전체 →` → `상성 계산기 열기 →`(`openCalc(state.sel)`·`aria-label="… 타입 상성 계산기 열기"`).
  - 더블·싱글 전환 시 형식 일치: `#arena`의 `aria-label`을 `싱글 사용률 TOP 5`↔`더블 사용률 TOP 5`로 갱신하고 항목마다 `aria-label="1위 누리레느"` 같은 순위+이름을 넣었다. 표본 라벨도 `싱글 표본 팀(175)`↔`더블 표본 팀(67)`.
  - 커뮤니티 영역이 더블 전환 뒤에도 싱글 175팀 자료를 보여 주던 것을 형식별로 분리 — 싱글: `이번 주 커뮤니티 사용률 · 최근 7일 · 인증 175팀` 20종, 더블: `더블 커뮤니티 채용률 · poch.ms #24 · 67팀`로 `dp` 값이 있는 10종(고릴타 36% 1위, 출처에 토너먼트만 있는 찌르호크·리자몽 제외 명시). `setMode()`가 `renderComm()`도 다시 그린다.
  - 싱글 전용 카드 `떠오른 픽 · 내려간 픽`·`타입 지형`에 `싱글 전용` 배지를 달고 hint·출처에 싱글 151팀 기준(더블 자료 아님)을 명시.
  - 모바일 390×844 첫 화면 행 수 유지(전 8행 노출/7행 완전 · 후 동일, 행 높이 63px 유지) · 가로 넘침 0px.
- **ARC Raiders `/arc-raiders/`** (`site/extra/arc-raiders/index.html`):
  - 행(`div role="button"`+안쪽 `<button>`) 중첩 구조를 **형제 버튼 2개**로 분리 — `button.wdetail`(행 본문, `aria-label="Anvil 상세 보기"`, Enter/Space·클릭으로 상세 모달)와 `button.cmpbtn`(마지막 열, `aria-label="Anvil 비교에 담기"`↔`비교에서 빼기`, `aria-pressed`, `title`). 데스크톱은 `＋ 비교`/`✓ 비교` 텍스트 라벨, 모바일(≤900px)은 `＋`만 표시. 표 머리글에 `비교` 열 추가.
  - 키보드 경로: 검색창에서 `Tab` → `wdetail` → `Tab` → `cmpbtn` → `Enter`/`Space`로 추가·해제. `toggleCmp()`가 다시 그린 뒤에도 같은 비교 버튼으로 포커스를 복원하고(이전: 추가 직후 포커스가 body로 사라져 Space 해제 불가) `#cmp-live`(`role="status"`, `aria-live="polite"`)로 `Anvil 비교에 담김 (1/3)`/`빠짐`을 알린다. 최대 3정 초과 시 가장 오래된 항목이 빠지며 안내에 포함.
  - 카드 안내 `행은 상세 · 오른쪽 ＋ 비교는 비교 담기`, 비교 트레이 도움말 `#cmp-help`(데스크톱에만 키보드 경로 `· 키보드: 행에서 Tab → ＋ 비교 버튼 → Enter·Space (검색창 Enter로는 담기지 않습니다)` 표시)를 검색창 `aria-describedby`로 연결. 검색창은 기존처럼 `input` 리스너만 있어 Enter로는 비교에 담기지 않는다.
  - 상세 모달의 비교 버튼도 현재 상태에 맞춰 `비교에 담기`/`비교에서 빼기`로 바뀐다. 모바일 390×844 첫 화면 행 수 유지(5행 노출/4행 완전 · 전후 동일, 카드 머리·필터·트레이·표 머리글 높이 동일) · 가로 넘침 0px.
- **검증**: `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `python3 -W error tests/run_js_tests.py` **23종 통과**(신규 `run_pokemon_arc_ux_023a` — 두 페이지 실제 인라인 스크립트를 QuickJS 가짜 DOM에서 실행) · `verify_codes_b19.py` · `verify_images.py` 0/0 · `verify_game_data_v1.py` · `test_hub_scroll_browser.py` 6허브×3해상도 통과 · Playwright Chromium 390×844·1280×800 전후 대조(98/98 검사 통과, 가로 넘침 0px, 콘솔 오류 0, 외부 giscus 404는 전후 동일) · 전후 캡처 `docs/screenshots/task-023a/` 20장(로컬 원본 `work/task-023a-screenshots/`).
### 12:40 — 업무 022-A: 코드 센터 만료 쿠폰 목록 분리 (이슈 #21, 브랜치 `fix/codes-expired-filter-022a`, PR 검토 대기)
- **기준**: `source` `c5e192f81bbe0c17a4b16ece879dde5780bd663b` (PR #26·#27 병합 후 최신 · brief 기재 `b02878a` 이후 전진 → 재동기화 후 착수) · 별도 worktree(`work/task-022a-wt`) · `source`/`main` 직접 수정·병합·배포·force push 없음 · `Closes #21` 등 자동 종료 키워드 미사용 · 특정 쿠폰 삭제 없음.
- **원인**: `site/extra/codes/index.html`의 `renderActive`·`renderExpired`가 고정 배열(`ACTIVE`/`EXPIRED`)만 읽어, 기한이 지난 코드(예: 스타레일 `REDVELVETFR1`·`2026HYFXOXO`, 12-18 00:59 만료)가 `#co-list`에 남고 `#co-dead-list`에는 없었다(활성 카드 37장 ↔ KPI·탭 35 의 불일치).
- **공용 판정 추가** (`site/static/js/nexa-shared-data.js`): `splitCodes(now)` / `activeCodes` / `expiredCodes` — `classifyCodeStatus` 하나로 같은 시각 기준의 활성·만료 목록을 만들고, `g:code` 기준 중복을 제거(만료 기록 우선). 원본 `ACTIVE`/`EXPIRED` 배열과 `nexa:codes:used` 키는 그대로 두고 화면 목록만 파생.
- **코드 센터** (`site/extra/codes/index.html`): 모든 랜더가 한 번의 `now`를 받아 `liveLists()`로 목록을 나눔 — 기한 경과 코드는 활성 목록에서 빠지고 만료 목록에 **한 번만** 표시. `visibilitychange`·`focus`·`pageshow` 복귀와 새로고침에서도 같은 판정으로 다시 그림. 칩 숫자는 검색어·★범위를 먼저 적용한 목록에서 세어 “칩 숫자 = 그 칩을 눌렀을 때 보이는 카드 수”가 되고, `#active-count`에는 검색 결과 수를 병기, `#expired-count`는 현재 범위 카드 수(전체와 다를 때만 `/ 전체 N개` 병기). 탭 숫자 `#tab-n-expired`는 만료 목록 길이로 교체. 확인 중(`verify`)·기한 미정(만료일 없음) 코드는 1년 뒤에도 활성 목록에 유지.
- **만료 후 교환 유도 정리**: 만료 카드에서 `공식 교환` 링크를 뺀 자리에 `만료 · 교환 불가` 안내(`.co-dead-tag`)를 두고, 복사 버튼은 참고용으로 유지(aria-label `복사 (만료된 코드)`). 사용 완료 기록은 지우지 않아 `is-used` 표시와 “만료된 기록 N건은 누적에 보관” 문구가 그대로 남는다.
- **정적 FAQ·JSON-LD 점검**: JSON-LD `FAQPage` 1번 답변(2026-12-17 09:20 기준 코드 나열)에 “이 목록은 점검 시점 기록이며, 이후 기한이 지난 코드(예: REDVELVETFR1)는 화면이 지금 시각으로 다시 판정해 만료 코드 탭으로 옮긴다”는 문장을 덧붙이고, `noscript` 목록의 날짜를 `공지 마감`으로 표기해 현재 유효로 오인되지 않게 했다. 기존 답변·데이터는 삭제하지 않았다.
- **회귀 테스트**: `tests/verify_codes_issue21.py` 신규(합성 코드로 만료 직전 1 → 직후 활성 0·만료 1·중복 0 → `visibilitychange`/`focus`/`pageshow` 복귀 → 새로고침, 사용 이력 보존, 확인 중·기한 미정 비만료 유지, 검색·게임·★범위·빈 상태 수치 일치) · `tests/run_js_tests.py` `run_shared_data`에 `splitCodes` 검사 추가(CI 보호, 종수 22 그대로).
- **검증**: `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `run_js_tests.py -W error` **22종 통과**(목록분리 포함) · `verify_codes_b19.py` 통과 · 신규 `verify_codes_issue21.py` 통과 · `verify_images.py` 오류 0·경고 0 · `verify_game_data_v1.py` 통과 · Playwright Chromium 390×844·1280×800 전/후 대조: 활성 카드 37→35, 만료 카드 29→31(중복 0), 탭 35/29→35/31, 칩 35/29→35/31, `REDVELVETFR1` 활성→만료 1회, 합성 쿠폰 만료 전/후·탭 복귀·새로고침 정상, 검색 1/1·빈 상태·★범위 11/11/11, 가로 넘침 0px, 콘솔 오류 0(외부 `giscus.app` 404 2건은 전/후 동일) · 전후 캡처 `docs/screenshots/task-022a/` 10장(로컬 원본 `work/task-022a-screenshots/`).

- **PR #28 리뷰 반영** (리뷰 `PRR_kwDOWTwN6s8AAAABfbi61w` · 기준 HEAD `e6edef6d0d88fa3b7ac89b888094fda0e62369f7`): 게임 필터(또는 ★ 즐겨찾기)와 검색을 함께 쓰면 카드가 0장인데 `#active-count`가 ‘검색 결과 1개’로 표시되던 문제(예: 원신 칩 + `SILVERPALACE1214`). **원인**: `renderActive`는 카드를 검색어에 게임·★ 범위까지 적용한 `list`로 그리지만 `updateActiveCount(t, searched.length, live.length)`로 범위 적용 **전** `searched.length`를 검색 건수로 넘겼다. **수정**: `updateActiveCount(now)`가 인자 없이 매번 `liveLists(now).active`에 검색어·게임 칩·★ 범위를 모두 적용해 카드 수를 세고(`activeCardCount()`), 검색어가 있을 때만 `· 검색 결과 N개`를 병기. 활성·공식 확인 미사용 집계(`summarizeNow`)는 범위 기준 그대로. 사용 완료 체크/해제·게임 칩·★·`visibilitychange`/`focus`/`pageshow` 어느 경로로 다시 그려도 같은 계산이다. **회귀 테스트**: `tests/verify_codes_issue21.py` ④ 신규 — 다른 게임에만 일치하는 합성 코드(`I21R_STAR`·`I21R_SILVER`)로 제외 범위(실버 칩) 0장·`#co-empty`·`검색 결과 0개`, 포함 범위(스타레일 칩) 1장·`검색 결과 1개`, 사용 체크·해제, `visibilitychange`·`focus`·`pageshow`·탭 전환 복귀, ★ 범위(실버 0장/스타레일 1장) 결합까지 표시 건수 = 카드 수 확인(수정 전 페이지에서는 `검색 결과 1개 vs 카드 0장`으로 실패 — 음성 검증). **실브라우저**: Playwright Chromium 390×844·1280×800에서 원신 칩 + `SILVERPALACE1214` → 카드 0장·`검색 결과 0개`·빈 상태, 실버 칩 → 카드 1장·`검색 결과 1개`, 사용 체크/해제·탭 복귀 후 동일, 가로 넘침 0px·콘솔 오류 0. 전 검사(`build.py --clean`·`check_build.py` 0/0·`run_js_tests.py -W error`·`verify_codes_b19.py`·`verify_codes_issue21.py`·`verify_images.py` 0/0·`verify_game_data_v1.py`) 재통과.

### 11:40 — 업무 020-A: LoL·TFT 첫 화면 개선 — 챔피언 이미지와 핵심 정보 중심으로 (브랜치 `feat/lol-tft-firstscreen-020a`, PR #27 검토 대기)
- **기준**: `source` `b02878a44a5aea51800af2895b2725498ed703fa` (PR #23 업무 019-A 병합 후 최신 · 작업 도중 `source`가 전진해 기준을 `b02878a`로 옮기고 문서 양쪽(019-A·020-A) 보존, 019-A 데이터 구조 무변경) · 별도 worktree(`work/020a-wt`) · `source`/`main` 직접 수정·병합·배포·force push 없음 · 작업 범위 `/lol/`·`/tft/`·`docs/screenshots/task-020a/` 한정 (PR #23·이슈 #20·#21·공통 데이터 구조 미접촉, `Closes #24` 미사용).
- **LoL `/lol/` 첫 화면** (`site/extra/lol/index.html`):
  - 상단이 챔피언 수·증강 수·최고점을 두 번(모바일 설명줄 + 데스크톱 4칸 KPI + 탭 라벨) 보여 주던 구조를 **한 번만**으로 정리 — 히어로의 KPI 4칸·`kpi-line`·최고점 96점 표시를 제거하고, 데이터 연동 요약 1줄 `챔피언 12명 · 증강 83종 · 패치 26.24` 만 `증바람 챔피언 선택` 카드 제목 아래에 두었다(`D.champs.length`·`D.augments.length`·`PATCH`). `에디터 평가 · 실경기 표본·공식 승률 아님` 고지(`.eval-note`)는 그대로 상단에 남는다.
  - 순서를 **챔피언 선택 → 증강 3택 비교 → 티어표** 로 바꿔 최고점보다 선택·비교를 앞에 두었다. 빈 입력 폼만 있던 비교기 앞에 `증바람 챔피언 선택` 카드를 두고, 초상화(Data Dragon 16.24.1)·이름·역할·티어·**핵심 아이템 3개**를 데이터에서 그리는 12칸 그리드(모바일 3열·태블릿 4열·데스크톱 6열)를 넣었다.
  - 카드를 누르면 **1클릭**으로 비교기에 담기고(이전: 검색창 클릭 + 입력 + 결과 클릭 = 2클릭+) 바로 첫 증강 칸으로 포커스가 간다. 같은 카드의 `상세` 버튼(1클릭)은 기존 상세 모달(점수·추천 이유·전체 수치)을 그대로 연다 — 상세·비교 어느 쪽도 클릭 수가 늘지 않았다.
  - 검색창(`#champ-q`)은 그리드 위로 옴기고 입력과 동시에 그리드가 좁아지도록 묶었다(콤보 목록·초성·영문·Escape·화살표 키 동작 유지). `챔피언 바꾸기` 버튼으로 비교기에서 바로 검색창으로 돌아간다. 기존 `증바람 12챔피언` 초상 띠(이름·아이템 없이 티어만)는 새 카드로 대체.
  - 접근성: 각 카드 `aria-pressed`·`aria-label`(`이름 · 역할 · 에디터 추천 S+ 티어 · 비교기에 담기`), 초상화 `alt="이름 초상화"`, 아이템 아이콘 `alt/title="아이템 이름"`, `:focus-visible` 2px 링(실브라우저 확인), 모바일 터치 영역 최소 52×40(카드 100×150 이상).
  - 이미지 차단 시 부수 결함 수정: 이미지가 막히면 NXS 가 `#pick-img` 를 자체 초상으로 바꿔 없애는 바람에 `renderPick()` 이 예외를 내고 증강 비교가 멈추던이 있었다(전/후 대조에서 발견) — `ensurePickImg()` 로 그 자리에 `<img>` 를 되살려 차단 상태에서도 선택·비교가 끝까지 동작한다.
- **TFT `/tft/` 첫 화면** (`site/extra/tft/index.html`):
  - 덱 행을 **등급 → 덱명(+특성) → 핵심 유닛 얼굴 6 → 주요 아이템 3 → 평균 등수·순방·픽률** 순으로 재배치(`grid-template-areas`). 캐리 유닛의 아이템을 읽는 `deckKeyItems()` 를 추가해 행에서 바로 보이게 했고, 행에서 빼던 **운영·레벨업 설명(`tempo`·`lv`)은 상세 모달에만** 남겼다(모달의 배치·레벨업·코어 순서 섹션 그대로).
  - 모바일(≤980px)은 두 줄 그리드로 바꿔 이전에 `display:none` 이던 **핵심 유닛 얼굴·주요 아이템이 모바일에서도 보이게** 했다(이전 390px 에서 유닛 0개 → 지금 행당 6개 + 아이템 3개).
  - 상단 KPI 4칸이 모바일에서 줄바꿈되던 것을 데이터 연동 요약 1줄(`메타 덱 9종 · 완성 아이템 36종 · 증강 20종 · 패치 19.1`)로 바꾸고, 장식용 티어 띠를 **상위 5덱 바로가기**(누르면 상세 모달)로 바꿨다. 모바일에서는 특성 필터를 가로 스크롤 한 줄로 바꾸고 다리 설명(`.nx-sp`)을 숨겨 첫 화면에 덱이 더 들어온다(390px 2→4행, 1280 4→5행).
  - 접근성: 행 버튼 `aria-label`(`S 티어 클래식 진 덱 · 핵심 유닛 진, 쓰레쉬… · 주요 아이템 죽음의 검… · 평균 등수 4.20 · 상세 보기`), 유닛 초상 `alt="유닛명"`, 아이템 타일 `aria-label="아이템명 초상"`(NXS)+`title` 에 아이템 이름 나열. 비공식 고지·보일러플레이트·패치·출처(`TFT Analytics 19.1`)는 그대로.
- **Data Dragon 16.24.1 실제 로드 점검** (Playwright Chromium, 온라인): 총 **192 URL 전수 성공(실패 0)** — LoL 롤 챔피언 사각 12/12·로딩 12/12·스플래시 12/12·아이템 45/45·스킬 48/48·패시브 12/12, TFT LoL 기반 유닛 초상 51/51. **대체 그림은 성공에 넣지 않았고** TFT 전용 유닛 3종(Smeech·Kobuko·Alune)은 Data Dragon 에 초상이 없어 자체 제작 NXS 초상으로, TFT 아이템 아이콘 36종도 정책상 자체 제작 글자 타일로 가른다. 새 호스트·새 자산·URL 추측 없이 이미 등록된 16.24.1 범위만 사용.
- **전후 비교(같은 스크립트·같은 조건, `work/020a-tools/capture.py`)**: 390×844·1280×800 첫 화면에서 바로 누를 수 있는 챔피언 0→9(390)·0→12(1280), 챔피언을 비교기에 넣는 클릭 **2→1**, 증강 비교 결과 1클릭·상세 1클릭(변동 없슴), TFT 첫 화면 덱 행 2→4(390)·4→5(1280)·핵심 유닛 얼굴 0→18(390)·24→30(1280)·주요 아이템 0→9(390)·0→15(1280), 덱 상세 1클릭 유지. 가로 넘침 0px, CLS 0, 콘솔 오류 0(기존 giscus 404 2건은 전/후 동일).
- **검증**: `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `run_js_tests.py -W error` **22종 통과**(+B-15 스크롤·LoL 대체 UI·게임 자료 단일화 포함) · `verify_codes_b19.py` 통과 · `verify_images.py` **오류 0·경고 0**(허브 14종·외부 호스트 1종) · `verify_game_data_v1.py` 통과 · 전후 스크린샷 `docs/screenshots/task-020a/` 14장(로컬 원본 `work/task-020a-screenshots/`).

### 11:20 — 업무 019-A: 게임 자료 단일화(SSOT) 1차 — 실버 팰리스 적용 (브랜치 `feat/unified-game-data-v1`, PR 검토 대기)
- **기준**: `source` `b7e1ef43b41a6f9d0602358ecbe02c567c0a96eb` (원격 SHA 재확인) · 별도 worktree 작업 · `source`/`main` 직접 수정·병합·배포·force push 없음 · 이슈 #20(홈 인라인 검색) 미포함.
- **전수 조사** (`docs/UNIFIED-GAME-DATA.md` 1장): 허브 14종 + `data/guides/` 를 훑어 자료 위치·크기·중복을 표로 정리. 인라인 JS 상수형(silver-palace 103 KB·starrail ~50 KB·genshin ~25 KB·wuwa ~23 KB), JSON 섬형(lol 57.8 KB·tft 60.3 KB·sts2 27.7 KB·pokemon 25.9 KB·arc-raiders 22.5 KB·maplestory 18.0 KB), 허브↔가이드 문장 중복(실버 팰리스 18편), 허브↔허브 중복(`my`·`calendar`·`feed`) 네 형태로 분류.
- **공통 구조 설계·구현**: `data/game-data/<slug>/*.json`(meta·characters·attributes·bosses·missions·facts)을 SSOT 로 두고, 새 로더 `scripts/game_data.py` 가 스키마·참조·중복을 검증한 뒤 `dist/assets/data/game-data/<slug>.js`(`window.NEXA_GAME_DATA["<slug>"]`)와 같은 내용의 `.json`, `index.json` 을 만든다(`build.py` 는 `copy_static()` 뒤에서 호출 — dist 수동 편집 금지 규칙 유지). 리딤 코드의 `nexa-shared-data.js` 패턴(빌드 산출 JS + 전역 객체)을 그대로 따랐고, 렌더는 여전히 동기라 첫 화면·동작이 바뀌지 않는다.
- **대표 게임 1종 적용**: 실버 팰리스 허브의 인라인 자료 14종(`sheetRows` 78,981 B·`CHAR_GUIDE` 13,658 B·`ROSTER` 6,411 B·`BOSS_RESIST`·`ATTR_*`·`ROLE_*`·`SQUAD_ROLE_*`·`ROSTER_AKA`, 합계 **103,054 B**)을 JSON 으로 이전. 허브는 `SP_DATA`/`SP_SECTION()` 2줄 접근으로 읽고, 번들을 못 읽으면 `console.error` + 빈 값 폴백으로 페이지가 죽지 않게 했다. `localStorage` 키(`sp_favs`·`sp_steps`·`sp_squad`·`sp_theme`·`nexa:sp:roster:v1`·`nexa:sp:party:v1`·`nexa:sp:squad2:v1`)는 그대로.
- **전후 용량(실측)**: `site/extra/silver-palace/index.html` 360,098→258,663 B(**-28.2%**, 5,143→3,795줄) · `dist/silver-palace/index.html` 367,750→266,305 B(-27.6%, gzip 92,482→62,616 = -32.3%) · 신규 `silver-palace.js` 99,465 B(gzip 30,956) · 두 파일 gzip 합 92,482→93,573 B(**+1.2%**, 요청 1회 추가) · `dist` 파일 182→185.
- **드리프트 방지 게이트**: `check_build.py` 에 `check_game_data` 추가 — ⑴ dist 번들이 JSON 과 바이트까지 같은지(수동 편집 차단) ⑵ 허브 HTML 에 `inline_guard`(ROSTER·BOSS_RESIST·CHAR_GUIDE·sheetRows·ATTR_* 등)가 리터럴로 다시 들어오면 오류 ⑶ 문장 속 숫자(`캐릭터 N명`·`보스 N종`·`N속성`·`게이트 N종`·`활력 상한`·`한정 천장`)를 SSOT 계산값과 대조해 다르면 오류. 1차 대조량: 게이트 17·로스터 15·보스 표 15·속성 20·천장 2·활력 2회(허브+가이드 18편 합계).
- **회귀 테스트**: `tests/verify_game_data_v1.py` 신규(정합성 + 음성 테스트 11종 + 보스 표 행 id·속성 ↔ `bosses.json` 대조 + 번들 최신성 + 저장 키 존재) · `tests/run_js_tests.py` 에 `run_game_data_v1` 추가(quickjs 로 번들 실행 — 로스터 20·무료 6·속성 7·보스 표 12행·임무 52건, 첫 캐릭터·마지막 보스 속성, 게임별 키 분리, 번들==SSOT, 허브 무하드코딩).
- **검증**: `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `run_js_tests.py -W error` **22종 통과** · `verify_codes_b19.py` 통과 · `verify_images.py` 오류 0·경고 0 · 신규 `verify_game_data_v1.py` 통과 · Playwright Chromium 1280×900·390×844 전/후 대조(같은 시드로 도감·임무 검색/상세·`jumpToBoss`·무료 파티 프리셋·활력·천장·추리·루틴·가이드 탭 순회) **의미 있는 차이 0건**, 가로 넘침 0, 콘솔 오류 0(외부 `giscus.app` 404 2건은 전/후 동일한 기존 현상).
- **남은 일**: 나머지 13종 이전(2차 A/B), 가이드 18편 문장의 빌드 치환(2차 C), 플랫폼 허브끼리 중복(3차). 상세는 `docs/UNIFIED-GAME-DATA.md` 6장.

### 10:05 — 업무 018-B: 전체 게임 이미지 시스템 확대 및 게임 카드 UX 고도화 (브랜치 `feat/game-visual-upgrade-v2`, PR #19 검토 대기)
- **기준**: `source` `9f00d15166156ca06bcfecc5e9812b5f036a4d34` · 제약 준수: `/feed/` 피드 로직·`site/static/js/today.js`·MY `localStorage` 스키마/키 미수정.
- **커버 슬롯(`data-cover-slot`) 전면 확대** (`scripts/build.py`, `site/static/js/search.js`, `site/static/js/hub.js`, `data/image-registry.json`): 홈 추천 카드 8 → 전체 게임 카드 18 · 도구 카드 17 · 빠른 도구 9 · 관심 게임 설정 12 · 통합 검색 결과 · 내 게임 카드까지 확대(홈 1개 언어 기준 64개 슬롯). 대표 이미지가 없거나 로딩에 실패하면(`NXS.coverFail`) 같은 박스의 자체 제작 대체 타일(`.cover-fallback`: 게임 색 그라데이션 + 문자 마크 + 게임명)로 자동 전환되고, 늦게 실패한 이미지도 `NXS.sweepCovers()`가 회수.
- **NXS v1.1.0** (`site/static/js/nexa-image-system.js`, `site/static/css/nexa-image-system.css`): `hueOf()`가 `var(--el-*)` CSS 변수를 브라우저 계산값(대체 토큰 표 포함)으로 읽어 원신 50명 전원이 동일 남색(hue 220)으로 보이던 결함 해결 — 속성별 8개 hue(11·40·90·162·190·202·220·259)로 분산(변경 전 1개). 속성·역할 이름만 넘어와도 대표 hue를 쓰도록 보강. NXS CSS는 전 페이지 공통(검색 결과 대체 타일), NXS JS는 커버 슬롯이 있는 홈(허브)에서만 로드.
- **게임 카드 UI/UX** (`site/static/css/style.css`, `scripts/build.py`): ① ★ 버튼 44×44px 터치 타겟(보이는 원은 `::before` 36~38px) + 게임명 포함 `aria-label`(예: `실버 팰리스 — 즐겨찾기에 추가`)·`aria-pressed` 유지 ② 카드 전체 클릭 영역 명확화(`cursor`, 제목 옆 `→`, CTA 이동) ③ PC `:hover`·키보드 `:focus-within`/`:focus-visible` 게임 색 포커스 링 ④ 추천 카드 제목 2줄 클램프로 `Pokémon Champions` 등 영문 잘림 해결, 게임 카드 상태 칩 `nowrap`·모바일 라벨/값 세로 정렬로 글자 쪼개짐 방지(GTA 6 긴 CTA 줄바꿈 포함) ⑤ 도구 카드에 게임 커버 썸네일·게임 색 상단선, 빠른 도구에 24px 커버 칩 ⑥ 다크/라이트 대비 보정.
- **성능·검증**: 대표 이미지 18종(720×405 webp) 그대로 재사용(신규 이미지 0·외부 CDN 0), 모든 `<img>`에 `width`/`height`/`loading`/`decoding`/`onerror`, 커버 박스 `aspect-ratio` 고정. `build.py --clean` · `check_build.py` **오류 0·경고 0**(콘텐츠 114·HTML 135) · `run_js_tests.py -W error` **20종 통과** · `verify_codes_b19.py` · `verify_images.py` **0/0** · Playwright Chromium 3개 언어 × 1280/390 × 다크/라이트 12회 로드(콘솔 오류 0·가로 넘침 0·깨진 이미지 0·★ 최소 44×44·제목 잘림 0) · 커버 강제 실패 64/64 대체 타일 전환 · 허브 14종·랜딩 7종 스모크 통과. 전후 용량: `dist/` 8,241,231→8,337,693B(+1.17%), `assets/css` +10,508B, `assets/js` +5,870B, `assets/img` ±0B, `/ko/index.html` 125,008→149,212B(gzip +2,030B).

### 2026-12-18 · PR #18 후속 수정

- 피드에서 여러 단어를 입력할 때 공백이 사라지는 문제를 수정하고 입력 이벤트 회귀 테스트를 추가했다.

### 09:40 — 업무 018-A: `/feed/` 관심 게임 개인화(B-1) 해결 및 업데이트 피드 UX 고도화 (브랜치 `feat/feed-personalization-v2`, PR 검토 대기)
- **B-1 관심 게임 집계 오류 해결** (`site/extra/feed/index.html`):
  - `loadInterestSummary()`로 홈·MY 즐겨찾기(`nexa:favs:v1`)와 캘린더 게임 선택(`nexa:cal:games`)을 `GAME_ORDER` 기준으로 중복 제거 합산(기존 저장 데이터 무변경, 손상 JSON 안전 무시).
  - 상단 안내 및 우측 레일에서 출처별 수치(`즐겨찾기 X · 캘린더 Y · 중복 Z 제외`)와 게임별 출처 배지(`★`·`일정`·`★·일정`)를 명확히 표기해 기존 `즐겨찾기(N개)` 오표기 해소.
  - 관심 게임 미설정(0개) 시 `홈에서 선택`·`MY 즐겨찾기`·`캘린더 설정` 바로가기 링크 제공.
  - `NexaSync`/`storage`/`visibilitychange`에 더해 `pageshow`·`focus` 동기화를 추가해 타 탭 변경·뒤로가기·새로고침 시 즉시 반영.
- **업데이트 피드 UX 개선** (`site/extra/feed/index.html`):
  - `내 관심 게임만 보기` + 게임 + 구분 + 검색어 동시 필터링, 활성 필터 요약 바(`#feed-active`), 검색어 지우기 버튼(`×`), 필터 저장·복원(`nexa:feed:filters:v1`) 및 `필터 초기화` 제공.
  - 실제 데이터 기준 중요 공지(`출시` 및 7일 이내 예정 업데이트) 시각 구분(`.is-major`, `.fd-major` 배지), 카드 게임 배지 허브 링크화(`a.fd-g`), `붕괴: 스타레일` 오타 수정, 상황별 빈 결과 안내 및 원클릭 복구 버튼 구현.
- **검증**: `build.py --clean` · `check_build.py` 오류 0·경고 0 · `run_js_tests.py -W error` **21종 통과**(`run_feed_personalization` 신규 추가) · `verify_codes_b19.py` 통과 · `verify_images.py` 오류 0·경고 0 · Playwright PC 1280/모바일 390 E2E(필터 유지·빈 결과 복구·타 탭 동기화·오버플로 0px·오류 0건) 통과.

## 2026-12-17

### 16:05 — 긴급 수정: 구버전 단순 `/my/` 방문자 '남은 숙제 33개' 동시 노출 해결 (브랜치 `fix/today-tasks-legacy-compat`, PR 검토 대기)
- **원인**: `autoInit` 도입 이전에 `/my/`를 단순 방문한 기존 브라우저의 `nexa:my:tasks:v1`에는 `autoInit` 없이 기본 4게임(`DEFAULT_TASK_GAMES` = 33건)·아시아·완료 0건이 남아 있어, `nexa:favs:v1` 미설정 상태에서도 `남은 숙제 33`이 관심 게임 미설정 안내와 함께 노출됨.
- **수정** (`site/static/js/today.js`, `site/extra/my/index.html`, `tests/run_js_tests.py`):
  - `today.js`: 관심 게임 미설정(`!scope`)이고 `userConfigured !== true`, 완료 0건, 기본 지역(`asia`), 기본 게임 집합(`taskDefault`)과 동일한 구형/v1 빈 저장값은 단순 방문 기본값으로 판정해 `설정 / 관심 게임 선택 후 집계`를 유지(기존 `localStorage` 원문 보존). 또한 MY에서 사용자가 숙제 게임을 명시적으로 전부 끈 경우(`hasGamesMap && !games.length`) `taskDefault`(33건)로 폴백하지 않고 `0`(`zero`) 유지, 1개 재선택 시 해당 게임만 집계, `games` 맵이 없는 구형 v1 완료 기록만 `taskDefault` 폴백 유지.
  - `site/extra/my/index.html`: 사용자가 숙제 체크(`setTaskDone`)·게임 토글(`toggleTaskGame`)·지역 변경(`setServerRegion`)을 직접 수행할 때 `userConfigured: true` 기록.
  - 기존 사용자가 체크한 완료 기록(`32`)·부분 게임 선택(`7`)·지역 변경·관심 게임 설정 데이터는 100% 보존.
- **검증**: `check_build.py` 0/0 · `run_js_tests.py` 20종(구형 단순 방문 v2/v1·`userConfigured`·MY 전체 해제 `0`→1개 재선택 `3`·v1 완료 폴백 회귀 추가) · `verify_codes_b19.py` · `verify_images.py` 0/0 · Playwright PC 1280/모바일 390 재현 통과(전체 해제·새로고침 `0`, 다른 탭 `silver-palace` 재선택 `7`→재해제 `0`, 오버플로 0px).

### 15:40 — 업무 017 통합 릴리스: PR #14·#15 통합 병합 및 운영 배포 (`release/integrate-pr-14-15-20261217`)
- `source` `abcbe23` 기준 통합 브랜치에 **PR #15(`cb59aed`, 업무 016-A 공통 이미지 시스템 NXS·허브 14종 적용) → PR #14(`251a561`, 업무 016-B/016-C 메인 홈 V4·단순 `/my/` 방문 숙제 설정 유지)** 순서로 `--no-ff` 병합.
- 유일한 겹침 소스 파일인 `site/extra/my/index.html`은 충돌 0건으로 양쪽 변경(`data-nxs-game="my"`·`nexa-image-system` + `autoInit` 단순 방문 구분) 모두 보존 확인.
- `dist/**`는 수동 병합 없이 `python3 scripts/build.py --clean` 클린 빌드로 재생성.
- 검증: `check_build.py` **오류 0 · 경고 0**(콘텐츠 114 · HTML 135) · `run_js_tests.py -W error` **20종 통과** · `verify_codes_b19.py` **통과** · `verify_images.py` **오류 0 · 경고 0**(허브 14종·대표 이미지 18장) · Playwright PC 1280/모바일 390 × 다크/라이트 12화면 및 단순 `/my/` 방문 재현(`설정` → `/my/` → `설정` → 1건 체크 → `32`) 통과.

### 15:30 — 업무 016-B 추가 검수 및 016-C UX 개선 (브랜치 `feat/home-ui-ux-v4`, PR #14)
- **신규 사용자 단순 `/my/` 방문 시 '남은 숙제 33' 재노출 수정** (`site/extra/my/index.html`, `site/static/js/today.js`, `tests/run_js_tests.py`): `loadTasks()`가 비어 있는 저장소에서 기본 게임을 자동 생성할 때 `autoInit: true`를 표시하고, 사용자가 실제로 숙제 체크(`setTaskDone`)·게임 토글(`toggleTaskGame`)·지역 변경(`setServerRegion`)을 수행하면 `autoInit`을 제거. `today.js`는 관심 게임이 없고 완료 기록 없는 `autoInit: true` 상태면 설정 유도를 유지(기존 사용자 v1/v2 저장 데이터 및 014-B 초기화 로직 100% 보존).
- **016-C UX 고도화** (`scripts/build.py`, `site/static/css/style.css`, `data/i18n.json`, `site/static/js/today.js`):
  1. 히어로 우측 2×2 바로가기를 역할 부제목(`공식 리딤 코드`·`패치·이벤트 일정`·`최신 소식 피드`·`관심 게임 설정`)으로 전환해 `오늘의 NEXA` 수치 중복 제거.
  2. 게임별 대표 카드의 지원 기능을 칩(`.pop-feat-chip`)으로 구분해 한눈에 파악 가능하게 개선.
  3. 관심 게임 미설정 상태의 히어로 `MY NEXA · 관심 게임 설정` 클릭 시 홈 인라인 관심 게임 선택 영역을 즉시 열도록 연결.
  4. 모바일 퀵 바·온보딩 안내 여백 축소로 스크롤·클릭 최소화.
  5. 밝은 커버 이미지(`원신`·`포켓몬 챔피언스` 등)에서도 상태 배지·즐겨찾기 버튼·카드 텍스트가 선명하도록 상단 스크림(`.pop-cover::before`) 및 다크/라이트 대비 강화.
- **검증**: `check_build.py` 오류 0·경고 0 · `run_js_tests.py` 20종(단순 `/my/` 방문 회귀 포함) 통과 · `verify_codes_b19.py` 통과 · Playwright 1280/390px 재현 절차(`설정` → 단순 `/my/` → `설정` 유지 → 1건 체크 → `32`) 및 360/390/1280 다크·라이트·한/영 overflow 0px 확인.

### 15:15 — 업무 016-B: NEXA 메인 홈페이지 및 공통 UI/UX 고도화 V4 (브랜치 `feat/home-ui-ux-v4`, PR #14)
- **균형형 2단 커맨드 히어로 & 모바일 4열 퀵 바** (`scripts/build.py`, `site/static/css/style.css`, `data/i18n.json`): PC 히어로 우측 빈 공백을 해소하고 1120px 전체 폭 2단 그리드(좌측 헤드라인·검색창 우선순위 강화, 우측 2×2 핵심 서비스 바로가기 `쿠폰 센터`·`게임 일정`·`업데이트`·`MY NEXA` 실시간 수치 연동)로 재구성. 모바일(360/390/430px)에서는 검색 하단 4열 한 손 퀵 바로 전환.
- **신규 방문자 개인화 숙제 UX** (`scripts/build.py`, `scripts/check_build.py`, `site/static/js/today.js`, `site/static/js/hub.js`): 관심 게임·MY 설정이 없는 신규 방문자에게 `남은 숙제 33` 대신 `설정 / 관심 게임 선택 후 집계` 유도 상태를 표시(클릭 시 관심 게임 설정 바로 열기). 관심 게임 설정 시 즉시 기존 014-A/B 쿠폰·숙제 초기화 로직으로 개인화 집계. `내 게임` 카드에 핵심 기능 부제목 추가 및 `최근 방문` 중복 제거.
- **게임 카드 위계 & 이미지 교체 슬롯** (`scripts/build.py`, `site/static/css/style.css`): `data-cover-slot` 구조, 게임별 상단 포인트 라인(`--pop-accent`), 실제 상태(`라이브`/`출시 예정`)·장르 배지, `KR` 배지 좌하단 배치(영문/번체 겹침 해소), 즐겨찾기 버튼 활성 상태 명확화(가짜 HOT/인기/순위 없음).
- **공통 디자인 시스템 정비** (`site/static/css/style.css`): 타이포그래피·모서리·그림자·상태 색상 토큰 및 공통 상태 컴포넌트(`.nx-state-empty`, `.nx-state-loading`, `.nx-state-error`), 다크/라이트 모드 명암 대비 정비.
- **검증**: `build.py --clean` · `check_build.py` 오류 0·경고 0 · `run_js_tests.py` 20종(016-B 신규 회귀 포함) 통과 · `verify_codes_b19.py` 통과 · Playwright 1280/1920/360/390/430 × 다크/라이트 × 신규/재방문 × 한/영 콘솔 오류 0·가로 넘침 0px. Pickle 담당 `site/extra/**` 및 이미지 데이터 미수정.

### 14:50 — 업무 015 통합 릴리스: PR #6·#7·#12 통합 병합·전체 재빌드 (`release/integrate-pr-6-7-12-20261217`)
- `source` `fab1188` 기준 통합 브랜치에 **#6(`f6f0a2c`) → #7(`8c0c77b`) → #12(`fac2625`)** 순서로 `--no-ff` 병합. 병합 전 `source`·#6·#7·#12 네 SHA를 원격에서 재확인해 변경 없음을 확인.
- `CHANGELOG.md`·`HANDOFF.md`·`BUGS.md` 양쪽 기록 보존 병합(아래 `09:05~14:40` 항목 전부 유지). `BUGS.md`는 `B-15`(PR #5 배포 완료)·`B-18`(PR #7 해결)·`B-19`(PR #7 + #6 통합 검증)·`B-17`(홈 집계 연동 완료) 상태로 정리.
- **PR #12의 `lol-data.new.json` 변경은 이번 릴리스에서 제외** — 화면에 쓰이지 않는 `win`/`pick` 필드 제거분만 빼고 `source` 원본을 유지(PR #12의 코드·화면·에셋 변경은 그대로 반영).
- `dist/**`는 수동 병합·편집 없이 `python3 scripts/build.py --clean` 전체 재빌드로만 생성.
- 검증: `build.py --clean` · `check_build.py` **오류 0 · 경고 0**(콘텐츠 114 · HTML 135) · `python3 -W error tests/run_js_tests.py` **20종 통과** · `tests/verify_codes_b19.py` **통과**(사용률 누적/활성 분리·게임 범위·★즐겨찾기·탭 복귀 재집계 포함) · Playwright Chromium 1280/390 주요 6화면(`/ko/`·`/codes/`·`/my/`·`/silver-palace/`·`/sts2/`·`/lol/`) 콘솔 오류 0·가로 스크롤 0·깨진 이미지 0.
- 홈 `오늘의 NEXA` 코드 집계는 `official` 20건만 심김(`data-today-data` 확인) — `B-17` 홈 측 연동 완료.
- `source` 병합과 운영 배포는 통합 PR의 `Build and test`·`PR screenshots` 검사 통과 후 1회.

### 14:40 — PR #6 사용률 정정: 만료된 사용 기록을 빼고 활성 사용 완료만 (리뷰 `PRR_kwDOWTwN6s8AAAABfJyB3Q`)
- `site/static/js/nexa-shared-data.js`: `summarize()`가 사용 완료를 **누적(`used` = `usedTotal` = `totalUsed`)** 과 **활성(`activeUsed`)**·**만료(`expiredUsed`)** 로 나눠 반환. 저장된 사용 기록은 삭제·훼손 없이 보존하고, 사용률 분자에는 만료되지 않은 사용 완료만 쓴다.
- `site/extra/codes/index.html`: 레일 사용률을 `activeUsed / active`로 계산하고 **100% 상한으로 가리던 처리를 제거**. `#rail-used`에 활성 사용 완료 수, `#rail-used-label`에 “개 사용 완료 · 이 브라우저에만 저장”과 만료 기록이 있으면 “(만료된 기록 N건은 누적에 보관)”을 병기해 누적 보존을 화면에 남긴다.
- `site/extra/my/index.html`: 코드 사용률 미터가 없어(미사용 코드 수만 표시) 로직 변경 없음. `summarize()` 필드 추가만 공유된다.
- `tests/verify_codes_b19.py`: `usage_core_checks`(누적/활성/만료 사용 분리 · `activeUsed ≤ active` 불변식)와 `codes_usage_rate_check`(A=24h·B=48h, A 사용 **50%** → 저장값 그대로 25시간 뒤 **0%** → B 사용 **100%** → B 취소 **0%**, 진행 막대 `style.width`와 `#rail-meter-txt` 양쪽 · 만료된 A 기록 localStorage 보존) 회귀 테스트 추가.
- **실제 브라우저(Playwright Chromium, 1280·390)**: `/codes/` 50%(막대 130px) → 0% → 100% → 0%, 만료 후 `rail-used` 0·“만료된 기록 1건은 누적에 보관”, 시계만 넘기고 저장값 불변. `/my/` 코드 수 1/1 → 0/1 → 1/1 동기화, 코드 사용률 미터 없음 확인. 스크린샷·리포트는 검증 산출물(저장소 미포함).
- 검증: `build.py --clean` · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` 19종 통과 · `verify_codes_b19.py` 통과. 병합·배포 없음, 이슈 자동 종료 키워드 없음.

### 14:35 — 업무 014-B: 홈·MY 숙제 동기화 최종 안정화 (PR #7 추가 커밋 · 대기)
- `site/static/js/today.js`: 구형(v1) `dailyKey`/`weeklyKey` 판정도 MY `loadTasks()+rollPeriods()`와 동일하게 게임별 서버 초기화 시각(`resetHourForGame`: 아시아 05:00·유럽 12:00·아메리카 18:00·LoL/TFT 00:00·미등록 05:00 KST)으로 통일, `localStorage` 원본 무변경 보장.
- `tests/run_js_tests.py`: 아시아 실버 팰리스 기준 월요일 `2026-12-21 04:30`(차감 `5`) vs `05:00 KST`(초기화 `7`) 고정 시각·저장값 보존·MY 이관 일치·지역별 시각 회귀 테스트 추가.
- 통합·실브라우저 검증: PR #6(`7c2a144`) 임시 worktree 통합(소스 충돌 0, 문서만 병합, `dist` 재빌드) 후 MY 방문 전후 일치(`5=2/7=5`, `7=0/7=7`), 새로고침·2탭·관심 게임 변경, 동일 게임 필터(`★ 내 즐겨찾기`) 쿠폰 사용/취소 및 만료 전후 일치 확인.

### 20:15 — B-18/B-19 홈 측 수정 및 `source`(PR #11) 병합 (PR #7 추가 커밋 · 대기)
- `today.js` v2 숙제(`dayKeys`/`weekKeys`)·v1 호환, 현재 시각 기준 코드 재판정, `build.py` 만료 원문·`official` 엄격화, `check_build.py` 5요소 행 검증, `run_today` 회귀 확장. `source` `fab1188` 병합(충돌 0), `dist` 는 재빌드로만 갱신.

### 13:40 — PR #6 최종 보완: 만료 코드가 활성으로 세어지던 문제 · 즐겨찾기 범위 집계 · 실제 브라우저 검증
- `site/static/js/nexa-shared-data.js`: `summarize()`에 **`active`·`activeCount`(= `total` − `byStatus.expired`)·`expiredCount`** 추가. 원본 총계 `total`은 그대로 두고, 화면의 ‘활성’ 표시만 만료 확정 코드를 뺀다. 사용 완료 체크는 상태를 바꾸지 않으므로 활성 수를 줄이지 않는다.
- `site/extra/codes/index.html`: `#kpi-active`·`#active-count`·탭 수·게임별 아트 숫자·게임 칩 숫자를 모두 **활성(만료 제외)** 기준으로 바꾸고, 레일 사용률 분모도 활성 수로 정정. **★ 내 즐겨찾기** 칩(`nexa:favs:v1`) 신설 — MY NEXA에서 ★한 게임만 골라 홈 ‘내 게임’과 같은 범위로 보고, 범위를 고르면 `#kpi-scope-note`·칩 이름표·`#rail-soon-scope`에 `(전체 5게임 기준: 활성 N · 7일 내 만료 N · 공식 확인 미사용 N/N)`을 병기. 게임 칩과 즐겨찾기 필터의 교집합이 비면 0으로 세고 범위 문구를 유지. 선택 상태는 `nexa:codes:fav`에 저장, `NexaSync`·`storage`로 즐겨찾기 변경을 즉시 반영.
- `site/extra/my/index.html`: 코드 탭에 **★ 내 즐겨찾기** 칩 추가 — 요약의 7일 내 만료·상태별 수와 목록을 같은 범위로 좁히고 전체 참고치를 괄호로 병기. 즐겨찾기가 없으면 `내 즐겨찾기(없음)`으로 안내.
- `tests/verify_codes_b19.py`: `summarize`의 `active`/`activeCount`(사용 무관) 검증, 코드 센터 A 선택 후 저장값 변화 없이 A 만료 → **활성 0 · 전체 활성 1(B) · 임박 0 · 미사용 0/0**, 즐겨찾기 필터 켜기/끄기·교집합 0·사용/취소·144h 경과·`NexaSync` 즐겨찾기 추가/비우기·새로고침 복원, MY 즐겨찾기 범위 검증 추가. 가짜 DOM에 ★칩 클릭 헬퍼 추가.
- `tests/run_js_tests.py`: `summarize.active = total − byStatus.expired`, 사용 체크가 활성 수를 바꾸지 않는 불변식 추가.
- **실제 브라우저 검증(Playwright Chromium 1.66)**: `dist/`를 로컬 정적 서버로 띄워 `/ko/`·`/codes/`·`/my/`·`/calendar/`·`/ko/dednet/`·`/silver-palace/`·`/lol/`·`/en/` × 390px·1280px **16화면 전부 200 · 같은 출처 콘솔 오류 0 · 가로 스크롤 0**. 코드 센터에서 즐겨찾기 켜기 37→6(임박 2→1), 사용 체크 활성 37 유지·임박 2→1, `clock` 144h 경과 후 활성 34·미사용 18/18, MY 사용 체크 → 코드 센터 `focus` 복귀 18/18→17/18 동기화, 새로고침 후 동일. 스크린샷·리포트는 검증 산출물(저장소 미포함).
- 검증: `build.py --clean` · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` 19종 통과 · `verify_codes_b19.py` 통과. 병합·배포 없음, 이슈 자동 종료 키워드 없음.

### 12:00 — PR #6 추가 리뷰 반영: 게임 선택 범위 집계 · 저장값 변화 없는 만료 후 재집계 (B-19 후속)
- 최신 `source`(`fab1188`, PR #11) 병합 — `BUGS.md`·`CHANGELOG.md`·`HANDOFF.md` 양쪽 기록 보존, `dist/`는 수동 편집 없이 `build.py --clean` 재빌드로만 갱신.
- `site/static/js/nexa-shared-data.js`: `summarize(usedMap, nowDate, gameFilter)` — 3번째 인자로 게임 범위 집계(2인자 호출은 종전과 동일). 반환에 `scope`·`scoped` 추가, 범위 안에서 `total`·`eligible`·`eligibleTotal`·`urgent`·`soon`·`byStatus`를 다시 셈.
- `site/extra/codes/index.html`: 게임 칩을 바꾸면 KPI(`kpi-active`·`kpi-unused`·`kpi-soon`)·요약 문구·미터·`#rail-soon`이 선택 게임으로 다시 그려짐. KPI 이름표에 게임명, `#kpi-scope-note`에 전체 5게임 참고치, `#rail-soon-scope`에 `(전체 N)` 표시. `visibilitychange`(`!hidden`)·`focus`·`pageshow`에서 저장값 변화 없이 `new Date()` 기준 재집계.
- `site/extra/my/index.html`: 코드 칩 선택 시 요약의 7일 내 만료·상태별 수를 선택 범위로 계산하고 전체 참고치를 괄호로 병기. NexaSync 경로에서도 탭 복귀 시 현재 시각으로 코드·일정·비서를 다시 계산(NexaSync 는 저장값이 바뀔 때만 알림).
- `tests/verify_codes_b19.py`: `summarize` 게임 범위(2인자 호환·단일/배열/"all"), 코드 센터·MY 흐름 **전체 2 → A 선택 1 → 사용 0 → 취소 1 → 저장값 변경 없이 A 만료 후 탭 복귀 0**, A=24h·B=48h 분리(선택 범위 0 vs 전체 1) 검증 추가. 가짜 DOM에 게임 칩 클릭·시각 이동·가시성/포커스 이벤트 헬퍼 추가.
- 검증: `build.py --clean` · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` **18종 통과** · `verify_codes_b19.py` 통과. 병합·배포 없음, 이슈 자동 종료 키워드 없음.

### 11:14 — B-19 PR #6 리뷰 반영: 만료 임박 집계를 공식 확인·미사용·기한 내 코드로 한정
- `site/static/js/nexa-shared-data.js`: `summarize()`의 `urgent`·`soon`을 상태가 `official_active`인 미사용·기한 내 코드만 세도록 수정. `verifying_expiry`·`unverified`·`user_reported_success`·사용 완료·기한 만료 코드는 제외(특정 코드 개수·날짜 하드코딩 없음).
- `site/extra/codes/index.html`: KPI '7일 내 만료'를 `summarize().urgent + sum.soon` 기준으로, '마감 임박' 목록을 `getEligibleCodes()` 중 urgent/soon만으로 변경. 사용 체크·사용 취소 시 활성 요약·KPI·목록이 즉시 갱신되도록 `renderKpi()`·`updateActiveCount()` 호출 추가.
- `site/extra/my/index.html`: 만료 임박 배지(`만료 예정`)를 `official_active` 코드에만 표시. 요약 '7일 내 만료'는 수정된 공통 `summarize()`를 그대로 사용.
- `tests/verify_codes_b19.py`: QuickJS로 사용 체크/취소 복원, 7일·2일 경계, 만료 1초 전후, `verifying_expiry`·`unverified`·`user_reported_success` 제외(실데이터 포함)와 코드 센터·MY 인라인 스크립트 UI를 검증. `run_js_tests.py`(PR #7 충돌 방지)는 수정하지 않음.
- 검증: `build.py --clean` · `check_build.py` 오류 0/경고 0 · `run_js_tests.py` 18종 통과 · `verify_codes_b19.py` 통과. PR #6 커밋·push(병합·배포 없음, 이슈 자동 종료 키워드 없음).

### 10:55 — 업무 010-C V3 최종 UX 개선 및 회귀 테스트(#20) 추가 (브랜치 `feat/home-experience-v2`, PR #7 추가 커밋 · 대기)
- **모바일 전체 페이지 길이 최적화 (`18,859→7,033px`, -62.7%)** (`scripts/build.py`, `site/static/css/style.css`, `site/static/js/hub.js`, `site/static/js/genre.js`): `#games` 모바일 2열 컴팩트 그리드 전환 및 `#games`·`#tools`·`#guides`·`#roadmap` 점진적 펼치기(`data-fold-wrap`/`data-fold-toggle`, SEO HTML·장르 필터 연동 100% 보존). PC 전체 길이도 `8,550→7,147px`(-16.4%) 정리.
- **재방문자 개인화 중복 제거** (`site/static/js/hub.js`): `내 게임`에 등록된 게임은 `다른 게임 탐색`(#popular)에서 즉시 숨김, 추천 게임 8종 모두 등록 시 빈 섹션 자동 숨김(`#games` 전체 목록은 항상 유지).
- **추천 게임 카드 실제 기능 표기** (`scripts/build.py`, `data/i18n.json`): 반복되던 `오픈월드 · RPG` 등 장르 문구 대신 8개 추천 게임 각각의 실제 제공 기능(예: LoL `증강 비교 · 챔피언 티어`, 원신 `리딤 코드 · 캐릭터 도감`, 실버 팰리스 `캐릭터 도감 · 공략 가이드`, TFT `아이템 조합 · 메타 덱`)을 3개 언어로 표기.
- **모바일 세부 사용성** (`site/templates/base.html`, `app.js`, `hub.js`, `style.css`, `data/i18n.json`): 즐겨찾기 `★`·제거 `×` `stopPropagation` 및 `40px`/`36px` 터치 영역, 내 게임 제거·비우기 시 6초 복구 Undo 토스트(`[data-fav-undo-toast]`), 검색창 예시 문구 390px 3언어 잘림 해소, 하단 스크롤 상단 복귀 버튼(`[data-back-top]`), `:focus-visible` 포커스 링 강화.
- **검증 및 병행 점검**: `check_build.py` 오류 0·경고 0, `run_js_tests.py` 20종 통과, Playwright 5해상도×3언어 overflow 0px. 별도 임시 worktree에서 Pickle PR #6 통합 시뮬레이션(업무 010-B) 및 일반 사용자 8종 시나리오 점검(업무 014) 완료(`BUGS.md` `B-18`·`B-19` 기록).

### 10:20 — 업무 010-A 메인 홈 디자인 고도화 V3 (`c0348aa`, PR #7)
- **PC·모바일 첫 화면 이미지 우선 재구성** (`scripts/build.py`, `site/static/css/style.css`): 히어로 우측 긴 패널 제거 및 가로형 `추천 게임 도구` 스트립(인기 순위 숫자 제거)으로 재설계, 배경 그리드 제거, 불필요한 여백·중복 소개 제거 → 첫 게임 이미지 시작 위치 **PC 1280×800 `609→381px`**, **모바일 390×844 `613→314px`**.
- **모바일 간소화·브랜드 유지·언어 드롭다운** (`base.html`, `nexa-chrome.css`, `chrome.js`, `app.js`): 3언어 동시 노출→언어 선택 드롭다운(`[data-nx-lang]`)으로 전환, 모바일 `NEXA` 브랜드 텍스트 유지, 홈 첫 화면 중복 검색 버튼 및 모바일 키보드 단축키 힌트 숨김.
- **신규 vs 재방문 동적 흐름 & 2단계 온보딩** (`hub.js`, `onboarding.js`, `build.py`): 신규 방문자는 `검색 → 한 줄 안내([설정하기]) → 추천 게임 허브 → 오늘의 NEXA → 추천 게임 도구`, 재방문자는 `검색 → 내 게임(커버 카드) · 최근 방문 → 개인화 오늘의 NEXA → 다른 게임 탐색` 순서 자동 전환.
- **타이포그래피·SVG 아이콘·카드·데이터 신뢰성** (`style.css`, `build.py`, `data/i18n.json`): PC H1 `35.2px` / 모바일 H1 `25px` / 카드 제목 `16px` / 모바일 검색 `16px` 상향, 헤더·Today·검색·즐겨찾기(36~38px 터치 영역) 시스템 이모지→일관된 SVG 아이콘 교체, `today_stats`에서 미확인(`reported`/`verify`) 코드 제외(공식 확인 20건만 집계), 긴 스크롤 `html background-color` 보정.
- **검증**: `check_build.py` 오류 0·경고 0, `run_js_tests.py` 19종(V3 회귀 포함) 통과, Playwright 5해상도×3언어×다크/라이트×신규/재방문 overflow 0px 및 V3 스크린샷 8종 확인.

### 10:06 — 업무 011-B 리딤 코드 신뢰성 개선 (브랜치 `fix/content-freshness-20261217`, PR #6 갱신)
- `site/static/js/nexa-shared-data.js`: 5단계 상태(`official_active`·`user_reported_success`·`unverified`·`verifying_expiry`·`expired`)와 공통 판정 함수 `classifyCodeStatus(code, now)` 추가. `getEligibleCodes()`, `getCodesByStatus()` 추가. `summarize()`에 기본 미사용 수 `eligible`/`eligibleCount`(공식 확인 기준)·`eligibleTotal`·`userReportedSuccess`·`unverified`·`verifyingExpiry`·`excluded`·`notCounted`·`byStatus` 추가(기존 `unused` 등은 호환용 유지). JPOOH에 `report:"success"` 표시. 기존 `nexa:codes:used` 키·사용 기록·코드/만료 목록 유지.
- `site/extra/codes/index.html`: 코드별 5단계 배지·색상, 정렬(공식 확인 우선), KPI '미사용 코드(공식 확인 기준)'을 `eligible / eligibleTotal`로 변경. 동적 상태별 집계 문구 추가. "지금 쓸 수 있는 코드" 제목·FAQ·noscript의 단정 표현을 조건부 안내(서버·계정·선착순·기간에 따라 교환 불가 가능)로 교체. 하드코딩된 "37개" 등 개수 문구 제거.
- `site/extra/my/index.html`: KPI·탭·목록 기본 집계를 공식 확인 기준(`eligible / eligibleTotal`)으로 변경. 기본 목록은 공식 확인 미사용 코드만 표시하고 사용 성공 제보·미검증·만료 확인 중은 `제보·미검증·만료 확인 중 코드` 접기 목록으로 분리. 게임 비서 임박 코드 계산도 공식 확인 기준으로 변경. 하드코딩된 개수 문구 제거, 조건부 안내 추가.
- `BUGS.md` B-17을 "진행 중(데이터·판정 함수 준비 완료, 후속 `today.js`/`build.py` 연동 대기)"으로 갱신. 홈 '오늘의 NEXA'는 `build.py`/`today.js`(PR #6 변경 금지 영역) 연동 전까지 37을 계속 표시한다.
- 검증: `build.py --clean` · `check_build.py` 오류 0/경고 0 · `run_js_tests.py` 18종 통과 · QuickJS로 `nexa-shared-data.js`·codes/my 인라인 스크립트 실행 검증.

### 10:05 — 업무 011-A 추가 검증·수정 (브랜치 `fix/content-freshness-20261217`, PR #6 갱신)
- **빌드 산출물 검증**: 기준 `1472421`과 PR #6을 각각 깨끗한 worktree에서 `build.py --clean` → 양쪽 모두 `dist/` **220파일·9.2M**(8,510,804 bytes). 이전 보고의 '383파일'은 오집계. `diff -rq` 130개 내용 차이 중 114개는 build id(`?v=005d2916fd`→`?v=6e0fa9857e`) 교체, `search-*.json` 1개 교체뿐 추가·삭제 없음.
- **확인 시각 구분·복원**: 피드 카드별 `checked` 필드 신설 — 12-17 재확인 7건만 `2026-12-17 09:20 KST`, 미재확인 9건은 `2026-12-16 10:00 KST`로 복원. 캘린더·코드·MY의 '확인 시각'을 '전체 페이지 점검 시각'으로 구분하고, 개별 확인 시점은 항목 메모를 따름을 명시. MY 정적 문구 3곳·JS 폴백의 `2026-12-16 10:00`을 `2026-12-17 09:20`으로 정정.
- **명조 4.0 점검 재검증**: 한국어 공식 공지(12-15, 05:00~12:00 시간대 미표기) + 영문 공식 공지(12-14, 04:00~11:00 UTC+8 → KST 05:00~12:00) + 일본어 공지 교차 확인. 캘린더·피드에 영문 공지 링크와 환산 근거 추가.
- **TFT 19.2 피드 정합화**: 공식 패치 노트(12-15 게시) 반영, '아직 공식 패치 노트 없음' 문구 제거.
- **MY NEXA 일정 데이터 정정**: `EVENTS`의 스타레일 코드 만료 12-17→12-18 00:59, 명조 4.0 점검 06:00~13:00→05:00~12:00(KST, 12-22T05:00), 원신 7.3 Discord Quest(12-17 01:00) 추가.
- **데이터 정합화**: `i18n.json`·`apps.json`의 피드 영문/중문 15→16, 캘린더 22→23건 수정. 코드 37개 상태 분류(공식 20·성공 제보 1·미검증 10·확인 중 6·만료 0)를 코드 센터·MY·홈 카드에 명시.
- **홈/MY 코드 수 집계 이슈(B-17)**: 미검증·확인 중 16개가 '미사용/사용 가능한 코드' 수에 포함 → `build.py`·`today.js`·`summarize()` 수정이 필요해 별도 보고(공통 JS 변경 안 함).
- `reports/content-freshness-2026-12-17.md` 갱신. 검증: `build.py --clean` · `check_build.py` · `run_js_tests.py` 재실행, `source` 병합·배포 안 함.

### 09:40 — 업무 010 메인 홈 경험 v2 개선 및 회귀 테스트(#19) 추가 (`244ea9a`, PR #7)
- `site/static/js/onboarding.js` · `scripts/build.py`: 첫 방문 강제 모달 제거 → 메인 화면 내부 비차단형 인라인 관심 게임 선택 영역(`role="region"`)으로 전환(건너뛰기·닫기·Escape·재실행 시 기존 즐겨찾기 사전 선택, 기존 `nexa:onboarded:v1`·`nexa:favs:v1` 호환 유지).
- `site/static/css/style.css` · `scripts/build.py`: 히어로 좌측 컬럼에 컴팩트 `오늘의 NEXA` 통합 및 여백 최적화로 **PC 1280×800 첫 화면에서 주요 게임 4종 표지 이미지·게임명 노출**, 모바일 360·390px 헤더 유틸리티 정리(`overflow 0px`). 인기 순위 오해 문구를 정직한 추천 표현(`추천 게임 허브`)으로 교정.
- `site/static/js/hub.js`: 신규 방문자 빈 즐겨찾기 박스 자동 숨김, 재방문자 즐겨찾기·최근 방문 우선 노출.
- `site/static/js/today.js` · `scripts/build.py` · `scripts/check_build.py`: 실제 확인 데이터 기반 7일 내 만료 임박 코드·진행 중 이벤트 보조 배지 추가 및 `0건`(`zero`) vs 미확인(`missing`, `—`) 상태 명시 구분(원본 게임·일정·코드 데이터 무변경).
- `data/i18n.json` · `site/templates/base.html` · `site/static/js/app.js`: `/en/`·`/zh-hant/`에서 한국어 전용 도구·허브 링크에 사전 `KR` 배지·안내 표시(다국어 지원 `ananta` 제외), 상단 헤더 다크/라이트 테마 전환 버튼(`nexa:theme:v1`) 및 라이트 모드 스타일 추가.
- `tests/run_js_tests.py`: 비차단 온보딩 테스트 갱신 및 `run_home_v2_regressions`(#19) 추가(총 19종 통과). Playwright 5해상도(360·390·768·1280·1920px) × 3언어 × 다크/라이트 모드 검증 통과.

### 09:20 — 콘텐츠 최신성 전수 점검 및 검증된 데이터 갱신 (브랜치 `fix/content-freshness-20261217`, PR 대기)
- `site/static/js/nexa-shared-data.js`: 확인 시각 `2026-12-17 09:20 KST`로 갱신. 원신 7.3 배포 코드 3종(`TSARITSASCALLTOARMS`·`AMONGSNEZHNAYA`·`ULBBS93Q1I7R`) 추가(활성 34→37), `TSARITSASCALLTOARMS`는 공식 공지 표기로 만료 `2027-01-16 00:59 KST` 등록. 스타레일 `2026HYFXOXO`·`REDVELVETFR1` 만료를 날짜(12-17)에서 정확 시각 `2026-12-18 00:59 KST`(원문 12-17 23:59 UTC+8)로 정정. `GS73XIABBB`·`GS73XOQOTQ` 중복 보상 제보 주석, `AZHGG7H2ZQZS`·`CDOF4X83H7X2`는 추적기 만료 분류·공식 미확인이라 "확인 중" 표시. 명조 `WUTHERINGGIFT` 출처를 12-17 확인 추적기로 교체, `SILVERPALACESPB` 상충 근거 병기.
- `site/extra/calendar/index.html`: 스타레일 코드 만료를 `2026-12-18T00:59`로 이동, **명조 4.0 점검 시각 오류 수정**(05:00~12:00 KST, 기존 "06:00~13:00"은 환산 오류) 및 공식 라운지 출처로 교체, 롤토체스 19.2 주석·출처를 공식 패치 노트로 정정, 원신 7.3 Discord Quest 일정 추가(22→23건), 확인 시각·noscript·JSON-LD FAQ의 지난 문구 정정.
- `site/extra/feed/index.html`: 원신 7.3·메이플 1.2.422를 "예정"에서 "적용 완료"로 전환(지난 일정이 예정처럼 노출되던 문제), 12-17 디스코드 퀘스트 항목 추가(15→16건), 좌측 목록·noscript 문구 정정.
- `data/i18n.json`·`data/apps.json`·`site/extra/my/index.html`: 활성 코드 37개·일정 23건·피드 16건으로 수치 정합화, 확인 날짜 갱신.
- `reports/content-freshness-2026-12-17.md`: 게임별 점검표·출처·미확인 항목·자동 갱신 진단 기록.
- 검증: `build.py --clean` · `check_build.py` 오류 0/경고 0 · `run_js_tests.py` 18종 통과. `source` 병합·운영 배포는 하지 않음(PR 검토 대기).

### 09:05 — PR #5 병합 및 운영 자동 배포 완료 (`1472421`, 커밋 `73170bd`)
- `1472421`: PR #5(`fix/hub-scroll-restoration` → `source`) 정상 병합 및 Run `49939338860` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. 라이브 6개 허브(`/lol/`, `/pokemon/`, `/maplestory/`, `/arc-raiders/`, `/tft/`, `/sts2/`) HTTP 200 및 `dist/` MD5 6/6 일치 확인.

## 2026-12-16

### 18:10 — 6개 독립 게임 허브 뒤로가기·새로고침 스크롤 복원 수정(`B-15`) 및 회귀 검증 추가 (브랜치 `fix/hub-scroll-restoration`, PR 대기)
- `site/extra/{lol,pokemon,maplestory,arc-raiders,tft,sts2}/index.html`: `history.scrollRestoration='manual'` 및 `resetTop()`(`window.scrollTo(0, 0)`) 제거, 초기 빈 해시 진입 시 기본 `#tab-*` 강제 기록 제거(`skipHash`/`keepHash`), `hashchange` 빈 해시 복귀 지원. 디자인·데이터·기존 기능(`lol/#champ=` 모달 등) 무변경.
- `tests/run_js_tests.py`: `run_hub_scroll_restoration`(#18) 추가(총 18종 통과, 6개 허브 실제 `setTab` 동작 QuickJS 검증).
- `tests/test_hub_scroll_browser.py`: Playwright Chromium 360·390·1280px × 6개 허브 실브라우저 회귀 테스트(최초 진입·뒤로/앞으로가기·탭 전환·새로고침·해시 직접 진입·`localStorage` 보존) 추가 및 통과.

### 18:04 — PR #4 병합 및 자동 배포 완료 (`9c0563e`, 커밋 `3a14490`)
- `9c0563e`: PR #4(`docs/ai-workflow-optimization` → `source`) 정상 병합 및 Run `49759580255` 3-job 성공.

### 17:55 — 멀티 디바이스 인수인계·AI 문서 효율화 및 6개 허브 스크롤 점검 기록 (`3a14490`, PR #4)
- `FILE_MAP.md` 신설: 기능별 담당 파일·핵심 함수·데이터·연관 기능·필수 테스트·주의사항 매핑.
- `HANDOFF.md`·`AGENTS.md`·`README.md`·`ARCHITECTURE.md`: 현재 작업 상태 보드, 멀티 디바이스·AI 교대 재개 절차 및 WIP 규칙 추가, 로컬 경로·원격 별칭 의존성 제거 및 중복 문구 단일화.
- `README_KR.md`: 삭제 없이 상단에 최신 기준 문서(`AGENTS.md`·`HANDOFF.md`·`FILE_MAP.md`·`README.md`) 안내 배너 추가.
- `BUGS.md`(`B-15`): 업무 008-A 6개 독립 허브(`lol`, `pokemon`, `maplestory`, `arc-raiders`, `tft`, `sts2`) 390·1280px Playwright 스크롤 점검 결과 기록(운영 코드 무변경, `dist/` 무변경).

### 17:51 — PR #3 병합 및 운영 자동 배포 완료 (`a8a0d1f`, 커밋 `3a36979`)
- `3a36979`: 병합 전 게이트에서 발견된 `/my/`·`/codes/`·`/calendar/` 뒤로가기 스크롤 복원 방해(`scrollRestoration="manual"`·`resetTopForTabHash`) 제거 및 회귀 테스트 보강.
- `a8a0d1f`: PR #3(`fix/mobile-global-ux` → `source`) 정상 병합 및 Run `49757267029` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. 운영 12경로 HTTP 200 및 `dist/` MD5 12/12 일치 확인.

### 17:15 — 모바일·글로벌 UX 4종 개선 및 회귀 테스트(#17) 추가 (`135df35` → `3a36979`, PR #3)
- `site/static/css/nexa-chrome.css`: `≤520px` `.nx-strip-art li` `font-size: 0` 제거로 `/codes/`·`/calendar/`·`/my/` 등 모바일 요약 칩의 게임명·일정명 복원 + `.nx-tab` `scroll-margin-top` 추가.
- `site/static/css/style.css` · `site/static/js/hub.js`: `/en/` `Today on NEXA` 라벨 줄바꿈 허용(잘림 해소) + 즐겨찾기/최근 방문 칩을 현재 페이지 언어(ko/en/zh-Hant) 이름·링크로 표시(`localStorage` 데이터 호환·유지).
- `site/extra/{my,codes,calendar}/index.html`: 초기 진입 시 기본 탭의 해시 강제 스크롤 제거(`skipHash` + `/my/` `hashchange`), 고정 서브헤더 아래 `h1` 가림 해소 및 브라우저 기본 뒤로가기 스크롤 복원(`scrollRestoration=auto`) 유지.
- `site/extra/lol/index.html`: 외부 CDN 이미지 로딩 실패 시 테마 일치 모노그램 배지(`.lol-img-fb`) 대체 UI 적용(정상 환경은 기존 이미지 유지).
- `tests/run_js_tests.py`: `run_ux_regressions`(#17) 추가(총 17종 통과, `scrollRestoration="manual"` 회귀 방지 포함). 360·390·768·1280·1920px 및 다크/라이트 모드·뒤로가기 스크롤 복원 검증 완료. `dist/` 재빌드(`005d2916fd`).

### 17:03 — PR #2 병합 및 Gemini 최초 운영 자동 배포 완료 (`6ebf5ce`)
- `6ebf5ce` PR #2(`feat/core-regression-tests` → `source`) 정상 병합 및 Run `49749372662` 3-job 성공. 운영 8개 페이지 HTTP 200 및 `dist/` MD5 8/8 일치 확인.

### 16:55 — 공통 JS 회귀 테스트 확대(10→16종) 및 `today_stats` 빌드 게이트 추가 (`a1e3b47`)
- `tests/run_js_tests.py`: 기존 10종 유지 + 공통 JS 6종(`nexa-sync`, `nexa-shared-data`, `today`, `onboarding`, `hub-tools`, `app`) 자동 회귀 테스트 추가(총 16종, `-W error` 통과, 오류 주입 6/6 감지).
- `scripts/check_build.py`: `validate_today_payload`·`check_today_stats` 추가 — `today_stats` 원본 블록 파싱 실패·필수 데이터 누락·초기값 `"—"` 누락 감지(정상 0건 `[]`은 허용, 오류 주입 9/9 감지).
- 운영 서비스 코드·데이터·`dist/`·`.github/workflows/` 무변경(`dist/` 220파일 SHA-256 동일).
- `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md`(B-5·B-13·B-14) 갱신.

### 16:28 — GitHub Actions 첫 운영 자동 배포 완료 (`010eed5`)
- `010eed5` PR #1(`ci/github-actions-pages` → `source`) 병합 및 Run `49743905846` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. `.nojekyll` 포함 확인, Node.js 20 deprecation 경고(비차단) 기록.

### 15:10 — GitHub Actions 5대 안전성 검토·워크플로 보완 (작업 브랜치 `ci/github-actions-pages`, 미배포·`source` merge 전)

- `.github/workflows/deploy-pages.yml` 보완 — **3-job 최소 권한 구조**: `build-and-test`(contents: read) → `prepare-pages`(pages: read, `configure-pages@v5` `enablement: false`, `upload-pages-artifact@v3`) → `deploy`(pages: write, id-token: write, `environment: github-pages`, `deploy-pages@v4`). `build-and-test`는 `upload-artifact@v4`(`include-hidden-files: true`)로 `dist` 전달.
- 동시성: 최상위 `concurrency: pages` 제거 → `build-and-test` `ci-${{ github.workflow }}-${{ github.ref }}`(`cancel-in-progress: ${{ github.ref != 'refs/heads/source' }}`), `prepare-pages`·`deploy` `pages-deploy`(`cancel-in-progress: false`).
- 문서: `AGENTS.md`(1·4장 — 현재 전환 상태·워크플로 권한표·동시성·리모트 URL 기반 공동 개발 규칙·롤백), `HANDOFF.md`, `BUGS.md`(B-13·B-11), `README.md`(3장) 갱신.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/action.md` 4~5단계를 `source` 전용 push + Actions 성공 확인으로 사전 정비(**`paused: true` 유지**).
- **실측 발견**: 사용자가 Pages Source=GitHub Actions · Default branch=source 전환 완료(14:55 KST). 라이브 `5ca217a` 정상(HTTP 200, md5 일치). 단 `github-pages` environment 배포 허용 브랜치가 `main` 하나뿐 → **`source` 추가 필요**(사용자 설정).
- **`source`·`main`·운영 사이트 무변경.**

### 14:50 — GitHub Actions 자동 빌드·배포 워크플로 추가 (작업 브랜치 `ci/github-actions-pages`, 미배포)
- `.github/workflows/deploy-pages.yml` 신규 — `push`(`source`, `ci/**`, `feat/**`, `fix/**`, `docs/**`), `pull_request`(`source`), `workflow_dispatch`
  - `build-and-test`: checkout@v4 → setup-python@v5(3.12, pip cache) → `pip install -r tests/requirements-dev.txt`(quickjs) → `build.py --clean` → `check_build.py` → `run_js_tests.py` → 필수 산출물 확인
  - `deploy`(source push/`workflow_dispatch` only): configure-pages@v5 → upload-pages-artifact@v3(`path: dist`) → deploy-pages@v4 (`environment: github-pages`)
  - `permissions: contents: read` 기본, `deploy` job만 `pages: write`·`id-token: write`, `concurrency: pages`·`cancel-in-progress: false`
- 문서: `AGENTS.md`(1·4·8장), `HANDOFF.md`, `BUGS.md`(B-13), `README.md`(3장) — source 동기화·작업 단위 push·롤백(`5ca217a`)·정각 자동화 충돌·사용자 수동 설정 안내
- **`source`·`main`·운영 사이트 무변경** (라이브 `5ca217a`). Pages Source를 `GitHub Actions`로 바꾸는 것은 사용자 수동 설정.

### 13:24 — 2차 점검 P1 9건 통합 (현재 라이브)
- `47149d8` **feat: P1 9건 통합 — 데이터 정합성·실시간 동기화(#01~#05), 메인·네비·온보딩·검색 정확도(#06~#09)**
  - 신규 파일: `site/static/js/nexa-shared-data.js`(리딤 코드 단일 소스), `nexa-sync.js`(탭 간 동기화),
    `today.js`(오늘의 NEXA), `onboarding.js`(첫 방문 게임 선택)
  - `/my/`·`/codes/`·`/feed/`·`/calendar/` 수량·표기 정합성, 숙제 진행률 통일, 만료 시각 미확인 카운트다운 제거,
    상단 내비 재구성(전체 게임·도구 + MY·쿠폰·일정·업데이트), 홈 히어로 압축·검색 위치 상향, 검색 순위 개선
  - 빌드: 콘텐츠 114 · HTML 135 · 파일 220 · 검색 색인 354 · 오류 0 · 경고 0 / JS 테스트 10종 통과
  - 배포 `5ca217a` (Pages built, 라이브 HTML이 `dist/` 와 md5 동일)

### 04:00~10:00 — 매 정각 업그레이드 (정각 자동 개발)
- `62518d4` 10:00 — 실버 팰리스 **사고 실험 2팀 편성 모드**(`#party2=` 공유·양방향 중복 차단·통합 진단),
  사고 실험 8인 육성 SEO 가이드 3개 언어, 캘린더·피드·코드 10시 기준
- `e7e872e` 09:19 — 파티 진단 문구(보스 표 이동 안내 위치·속성 분산 인원 표기) 수정
- `1773bb3` 09:00 — 실버 팰리스 **엔드게임(호텔·사건 회고·2파티)** 가이드, 보스 내성 경고→보스 표 바로가기,
  캘린더·피드 09시 기준
- `cda7bb4` 08:00 — **4인 파티 진단**(역할·공명·대체·링크 공유), 일일/활력 SEO 가이드 3개 언어, 캘린더·피드 08시
- `4e16790` 07:00 — 실팰 무료 획득 경로·리세 시간 팩트 통일, 캘린더 **진행 중 배지·관심 게임 연동**,
  파티 시너지 SEO 가이드
- `0f8f391` 06:00 — 캘린더 **'이번 주에 먼저 할 것' EVENTS 자동 생성**, 게이트 보스 4종 실측 보강, 리세마라 SEO 가이드,
  실팰 속성 탭 640px 카드형 표
- `8a93da7` 05:00 — 캘린더 **시간 단위 만료 필터**(지난 일정 접기), 실팰 `data--matrix` 표 카드형 스택, 보스/게이트 SEO 가이드
- `fccb219` 04:00 — 12-16 정합성(코드 만료 반영·확인 시각), 게임 비서 진입점(`/my/#tab-advisor`),
  실팰 무기/임플리먼트·스킬 우선순위 가이드, 가이드 390px 레이아웃 버그 수정(`2c998f0`)
- 사이사이 문구·수치 정정: `8808df3`(가이드 문장), `cbe6712`(읽기 시간), `2400126`·`ebfb09d`·`1ac257d`(캘린더 문구),
  `c25015d`·`d0c4b1d`(확인 시각·활성 코드 수 정합성), `e0715e8`(조사), `2c998f0`(가이드 폭)

### 00:03 — 업데이트 피드 정식 등록 · 1차 보고서 20/20 완료
- `febd60b` **feat: 최신 업데이트 피드(/feed/) 정식 등록** — `EXTRA_APPS` 에 `feed` 추가, 도구 4종 체제 완성,
  NEXA 독자 심볼·카드 인터랙션·행동 분석·다국어·개인화 비서 트랙 통합
- `094736d` fix: 피드 '표시 건수'를 실제 카드 수로(15→11) — 표시 버그

## 2026-12-15

### 23:27 — MY NEXA 정식 등록
- `e1b290d` **feat: MY NEXA(/my/) 정식 등록** — 개인 대시보드 4탭(개요·숙제·캐릭터/파티·쿠폰/일정),
  도구 카드 상태 표기(`도구 · 상시 운영`) 분리, 출시 일정 표에서 도구 제외
- `55f0b66` fix: ≤1040px 2컬럼 골격 `minmax(0,1fr)` — MY NEXA 390px 가로 오버플로(552px) 해소
- `eb9e815`·`49e43fc`·`a78edd0` fix: 실팰 속성/루틴 탭 표 폭(가로 스크롤·글자 쪼개짐) 정리

### 22:53 — 리딤 코드 센터 · 게임 캘린더
- `cc6901c` **feat: 리딤 코드 센터·게임 캘린더 정식 등록** — 4대 트랙 통합(P0 #01·#02, P1 #03~#10, P2 #11·#12),
  새 장르 `tools`, 표지 키아트 `codes.webp`·`calendar.webp`
- `bd69da7`·`7693444`·`25f486d` fix: 홈 통계 게임 수(16→14)·네비 라벨(`전체 게임·도구`)·퀵툴 문구 정합성

### 21:00~22:11 — 14개 허브 전부 가동 · giscus
- `1dbbd95` **feat: 원신·스타레일·메이플·슬더스2 독립 허브 등록** → 14개 게임 전부 운영, 실팰 공략 3편
- `e2bd4fe`·`1b327fe`·`83550b2` **feat: 전 게임 허브·가이드 하단 giscus 댓글** + 허브 라이트 테마 동기화
- `671a4f8` fix: LoL 증바람 1차 QA — 증강 등급·이름 26.24 대조, 3택 비교기 입력·동률·추천 이유,
  모바일 첫 화면, 승률·순위 기준, 키보드 접근성
- `1594c6d`·`223887b` fix: 포켓몬 커뮤니티 표본 175팀·시즌 M-9, 상세 레일 줄바꿈

### 20:11~20:52 — 장르 체계 · 3개 허브 추가
- `4b59b9d` **feat: 장르별 게임 묶음** — 상단 `전체 게임` 드롭다운 + 홈 장르 필터(3개 언어)
- `c855ee3` **feat: TFT·아크 레이더스·명조 독립 허브 등록** → 14개 타이틀 체제
- `d36fc35`·`720164d`·`81c183e` polish: 드롭다운 가독성·모바일 아코디언·모바일 메뉴 배경

### 13:11~19:47 — 실버 팰리스 허브 · 2컬럼 격상 · 공통 크롬
- `4947c52` **feat: 실버 팰리스 공략 허브(/silver-palace/) 통합** + 멀티 게임 허브 스위처
- `81f104d` fix: 허브 스크립트 복원(`join("\n")` 이 실제 줄바꿈으로 깨져 전체 JS 미실행)
- `30d4058`·`8d8627e`·`c04ef0c` feat: GTA6·아난타 허브 2컬럼 격상, 실팰 도감 20명·파티 빌더·공략 10건
- `1358bb7` docs: 공통 셋(`nexa-chrome.css`) 공유 구조 문서화
- `e749e8a` **feat: 실버 팰리스 허브·GMeta 화면 전면 리디자인** — 데모 UI 제거, 에디토리얼 레이아웃

### 10:07~13:29 — 루트 배포 · 애드센스 · Search Console
- `e68ad56` **feat: 첫 커밋** (GMeta hub, AdSense 대응판)
- `de46140` feat: AdSense 스크립트·`ads.txt` 활성화
- `960ce68` chore: 루트 도메인 `https://goldmir-95.github.io` 로 전환 (서브패스 `/Partner/` 종료)
- `7bb54d7` feat: Search Console 소유확인 파일(`/googlee88fcb860325bbc7.html`)을 빌드에 포함

## 2026-12-15 이전

- **이 저장소의 git 이력은 2026-12-15 10:07 첫 커밋에서 시작합니다.** 그 이전 작업은 같은 프로젝트의 앞선
  저장소(`GoldMir-95/Partner`, 서브패스 `/Partner/` 배포)에서 이어졌고, 이 저장소에는 나타나지 않습니다.
- 앞선 단계에서 만들어진 것: 언어별 게임 4종(아난타·GTA 6·팰월드 모바일·DED.NET)의 랜딩·도감·계산기·지도,
  가이드 JSON 형식, 정책 4종, 애드센스 필수 페이지 구성. 제품 이름은 `ananta-hub` → `mirdex-hub` → `GMeta`
  → `NEXA` 순서로 바뀌었고, 화면 브랜드만 NEXA 이며 주소(`goldmir-95.github.io`)는 그대로 씁니다.

---

## 참고: 버전 표기

- 제품 버전 태그(`v1.2.3`)는 없습니다. 식별자는 **`build_id`**(소스 해시 10자, 현재 `9fd5aaa4a0`)와
  **배포 커밋 해시**를 씁니다.
- 배포 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`,
  라이브 HTML `md5sum` 이 `dist/` 파일과 일치.

## 2026-12-17 · 검토 중 · PR 화면 검수 (#10)

- 한국어 홈의 모바일·PC 첫 화면과 전체 페이지를 Actions 결과물로 보관하는 별도 PR 작업과 공통 보고 양식을 추가했다. 운영 배포 절차는 유지한다.
