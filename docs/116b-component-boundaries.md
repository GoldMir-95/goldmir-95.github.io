# 116-B 검색·Opt-Out·0건 CTA 컴포넌트 경계 정리 (2026-12-25)

- 기준: 115-B 위 stacked. 병합·배포 안 함, Draft PR. 동작·localStorage 키·SEO 본문 무변경, 경계 마커와 상태 표기만 정리.
- Next.js 이관 시 그대로 옮길 컴포넌트 경계:

| 컴포넌트 | 현재 위치 | props(입력) | state/이벤트 | 보존 키·앵커 |
|---|---|---|---|---|
| SearchBox | build.py search_box() form[data-component=SearchBox] | variant(inline/overlay), data-label-* 문구, data-popular* | 패널 열림, aria-expanded | q-{variant}, q-{variant}-results |
| SearchInput | input[data-component=SearchInput] | placeholder, aria-label | combobox, aria-activedescendant | data-search-input |
| SearchEmptyState | div[data-component=SearchEmptyState] | 빈 결과 문구 | role=status, hidden 토글 | data-search-empty |
| SearchEmptyCtas | search.js 0건 렌더 div[data-component=SearchEmptyCtas] | 고정 CTA 3종(data-empty-ctas: 이름~주소) | 링크 data-empty-cta 순번 | SEARCH_EMPTY_CTAS 3종 |
| AnalyticsOptOutToggle | build.py GA4 로더 #nx-consent 패널/열기 버튼 | 언어 문구 | granted/denied/undecided, aria-pressed | nexa:analytics:consent, nexa:analytics:optout |

- 수정: 위 data-component 마커, 동의 허용/거부 버튼 aria-pressed(현재 상태), 0건 CTA 링크 data-empty-cta 순번.
- 검증: build --clean · check_build · run_js_tests · tests/116b (결과 PR 본문).
- 미검증: 실브라우저 실측 불가 — 정적 감사+테스트 대체.
