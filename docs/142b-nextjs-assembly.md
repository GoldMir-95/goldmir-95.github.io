# 142-B Next.js 실조립 (홈·미션·TFT·LoL·404)

기준: `feat/141-146b-detailed-plan`. 운영 미노출(`nextjs-app/`은 정적 빌드 밖), 수치 날조 없음.
데이터는 전부 props 주입 계약 — 데이터 레이어·`api/**`는 피클 영역이라 콜백/props로만 연결한다.
프로토타입(`prototypes/nextjs-shell`) 컴포넌트·토큰·og-meta를 상대 경로로 재사용한다.

- `src/app/layout.tsx` + `_shell.tsx` — 56px sticky 헤더(로고·`HeaderSwitcher`·검색 버튼),
  `GlobalSearchModal`(0건 시 `ReportModal`로 연결), 푸터 `AnalyticsOptOutToggle`(기본 수집 거부)+비공식 고지.
  현재 허브는 pathname으로 판정, 홈 등 허브 밖에서는 tft가 기본 선택으로 보인다(허브 밖 표시 규칙은 후속 결정).
- `src/app/page.tsx` — 루틴바(최대 6) + 고정 + 4섹션(주력 허브·최신 가이드·쿠폰/이벤트·도구).
  주력 허브 3개는 실라우트 고정, 나머지는 주입 목록이 비면 준비중+공식 출처(`_empty.tsx`).
- `silver-palace/missions/[slug]/page.tsx` — 4단 순서(개요→준비물·조건→단계별 공략→보상·다음 임무),
  `generateMetadata`(og 60/110자 상한), 단계 있을 때만 HowTo JSON-LD. 임무 없으면 준비중.
- `tft/page.tsx` — 고밀도 테이블(13px·6px 패딩·tabular-nums, 표 내부 가로 스크롤),
  `?pivot=deck|trait|cost` 서버 피벗(시너지별/코스트별 묶음). 수치는 주입값만, 없으면 `—`.
- `lol/page.tsx` — 모드 3택(협곡·증바람·아레나) 최상단, `?mode=` 유지, 선택 모드 챔피언만 표시.
- `not-found.tsx` — 404 + 홈/주력 허브 CTA.

검증: `tests/142b/test_142b.py` 7종. 미검증: Next 실제 빌드(의존성·인프라 게이트), 실브라우저 360/390/1280.
