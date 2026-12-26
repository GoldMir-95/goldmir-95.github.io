# 133~137-B 톤 루프 (2026-12-26, 기준 source 930bd9cf, Draft PR · 병합·배포 안 함)

## 133-B TFT 4대 어색함 (site/extra/tft/index.html)
1. 라이트 검은 박스 제거: `.tft-tablecard`가 테마 무관 다크 변수(#0e1017)를 강제하던 것을
   `html[data-theme="light"]` 전용 라이트 팔레트로 덮음(테이블·컨트롤바·덱헤드·아코디언·짝수행·hover).
   본문 #14101f/#fff, 보조 #453d59, 약한 글자 #59506e — 모두 WCAG AA 4.5:1 이상.
2. 상단 4겹→2겹: 탭바 확인일 메타와 컨트롤바 중복 제목·표본·패치 배지 제거.
   확인일·표본 4,272,632·덱 수는 슬림헤드 1곳만(하단 출처 고지는 provenance라 유지).
3. 서브탭: inline-flex 컴팩트 세그먼트(999px), 활성 = 보라 채움+흰 글자+900, 44px 유지.
4. 시너지: 1글자 동그라미 폐기 → 특성명 텍스트 배지 최대 3개 + `+N`.
   traits에 개수 필드가 없어 숫자는 만들지 않음(예: 전쟁기계·비치 팝·안무가 +2).
- 피클 133-A 데이터(data/tft/meta.json, scripts/sync_tft_meta.py) 무수정.
- 전역 크롬: nexa-chrome.css --nx-* 토큰이 이미 라이트/다크 단일 출처(확인). 홈 고정바만 하드코딩 다크라 134 델타로 보정.

## 134-B 토큰·모바일 마감 (기존 확인 + 델타만)
- 기존: --nx-* 양테마 토큰(nexa-chrome.css), 홈/실버/LoL/리딤/도구 44px 다수, 132~134-B 델타 CSS.
- 델타(nexa-132b.css): 홈 고정바·제목·커버 폴백 라이트 토큰화, 실버·LoL 칩 44px,
  리딤 접힘 summary 44px, 도구 입력 44px, 모바일(≤620px) 고정바·쿠폰 간격 압축.

## 135-B 홈·쿠폰·복사·og (기존 확인 + 델타만)
- 기존: 홈 최상단 내 고정 게임 바(nexa:favs:v1, 있을 때만, 1클릭 링크+44px 제거 버튼) → PinnedGamesBar 경계만 추가.
  만료 쿠폰은 만료 탭 + 게임별 details 기본 접힘, D-day 배지 기존. 3줄 답변 복사(실버) 기존.
  og는 base.html 단일 템플릿(og:type/site_name/title/desc/url/image 1200×630) 통일 기존.
- 델타: 미검증·만료 확인 중 코드를 활성 목록 하단 details 기본 접힘으로(검색 중에는 펼침).
  집계 제외·상태 배지·복사는 그대로.

## 136-B Next.js 컴포넌트 계약 (정적 저장소라 실이관 불가 → 경계 고정, 운영 미노출 변경 없음)
| 컴포넌트 | 현재 경계 | props/입력 | state/이벤트 | 보존 키 |
|---|---|---|---|---|
| HeaderSwitcher | build.py lang_switch_wrap `data-component=HeaderSwitcher` (신규) | url_by_lang, lang | aria-expanded, menuitem aria-current | hreflang 링크 |
| GlobalSearchModal | base.html search-overlay `data-next-component=GlobalSearchModal` (기존 SearchOverlay 유지) | placeholder, 인기어 | hidden 토글, combobox | data-search-* |
| MissionSearchClient | silver-palace #tab-search (기존) | 임무 데이터 | 초성검색·분류칩 | search-input/filter-row |
| AnalyticsOptOutToggle | build.py GA4 로더 #nx-consent (기존, docs/116b) | 언어 문구 | granted/denied/undecided | nexa:analytics:consent/optout |
- 이관 시 위 경계 단위로 옮기고 localStorage 키·앵커·aria 계약 유지. 새 런타임/의존성 추가 없음.

## 137-B 한줄 팁·파티 모집 진입 설계 (기본 비노출/게이트, 이번 PR 운영 노출 0)
- 원칙: 검증 통과 게임만 선택 오픈. 게이트 3조건 전부 충족 전에는 진입 UI를 렌더하지 않음(hidden 유지).
  1) 게임별 운영 검증(모더레이션·신고 처리 경로) 확정  2) 개인정보 최소 수집 설계 확정(닉네임 외 수집 금지)
  3) 수요 실험(nexa-community-demand.js, nexa:community-demand:v1) 임계 도달.
- UI안: 게임 허브 상단 1줄 바 — [한줄 팁 남기기] [파티 모집] 2버튼(44px), 목록은 최신순 텍스트만,
  작성은 게임 선택이 이미 고정된 상태에서 한 줄 입력 1개. 이미지·링크 첨부 없음(스팸·권리 리스크 차단).
- 마크업 계약: `<section data-community-gate="tip-party" data-component="TipPartyEntry" hidden>` —
  게이트 통과 게임에서만 hidden 제거. CSS `[data-community-gate][hidden]{display:none!important}` 고정.
- 이번 PR: 설계 문서 + 게이트 CSS만. 실제 진입 버튼·저장·노출 없음.

## 검증
- build --clean · check_build 오류0·경고0 · run_js_tests · tests/test_133_137b.py (PR 본문 수치).
- 실브라우저 360/390/1280 미검증(환경 없음) — 정적 검사+대비 계산으로 대체.
