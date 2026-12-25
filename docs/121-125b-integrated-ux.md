# 121~125-B 통합 UX 마감 (뮤즈)

기준 source `95b1014f` (PR #211). 병합·배포 없음, Draft PR 1개로 통합(승인카드 최소화 지시).

- **121-B 실버 팰리스**: 기존 5대 구역·4인 파티 빌더·활력 240/천장(100·80·50) 표면 감사 후, 칩·탭·빠른진입·계산기 입력 44px·16px(iOS 확대 방지)·focus-visible·다크/라이트 위험색 토큰 정비. 데이터·수치 변경 없음.
- **122-B Next.js 이관 준비**: `--nx-comp-*` 공용 토큰(radius/gap/touch/focus) 신설, `data-component` 경계(SearchBox/SearchInput/SearchEmptyState/SearchEmptyCtas/AnalyticsOptOutToggle) 공통 터치·포커스. App Router 파일 구조 자체는 정적 사이트 범위 밖이라 미생성(가짜 스캐폴딩 금지) — 컴포넌트 경계·토큰만 이관 가능 상태로 정리.
- **123-B 주력 게임**: LoL 3택 비교 카드 모바일 패딩·공유 입력 44px, TFT 덱 행·필터 44px, 포켓몬 4배 약점 배경+고대비 글자 강조·비교 제거 버튼 44px. 티어·수치 변경 없음.
- **124-B 가이드**: 모바일 목차 sticky 가로 칩(기존 107-B 칩 위에 고정), 관련 도구 링크 44px·focus. og:title/description은 빌더 기존 생성 확인(변경 없음).
- **125-B 릴리스 마감**: 전역 토큰 정합, reduced-motion, CHANGELOG/HANDOFF 갱신. 실브라우저 360/390/1280은 환경 가능 시 검증, 불가 시 미검증 명시.
