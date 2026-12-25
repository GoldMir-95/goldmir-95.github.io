# 119-B UI/UX·도구 고도화

기준 source 95b1014f (PR #211). 병합·배포 안 함.
- 도구 15종 상단 빠른 이동 칩(허브·가이드·허브 도구, 44px·focus-visible) 추가, 하단 가이드/관련 도구/허브 CTA에 id·data-component 경계 부여.
- 점프 칩·최근 본 도구·결과 복사/공유 바에 data-component(ToolJumpNav/RecentTools/ToolResultShare), 스크롤스파이 reduced-motion 시 즉시 이동.
- 모바일 홈 즐겨찾기(nexa:favs:v1) 터치 영역 40px→44px 복원.
- 점검 결과 기존 유지: 결과 요약 카드, 3줄 답변 복사(실버 팰리스), 0건 CTA 3종, aria-pressed 토글, focus-visible 전역 규칙.
- 미검증: 실브라우저 360/390/1280 (환경 차단).
