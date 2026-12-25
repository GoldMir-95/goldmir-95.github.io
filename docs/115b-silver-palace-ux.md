# 115-B 실버 팰리스 허브 UX 다듬기 (2026-12-25)

- 기준: 114-B 브랜치 위 stacked. 병합·배포 안 함, Draft PR.
- 스포일러 가림막: aria-pressed, 상태 localStorage `sp_spoiler` 유지(기존 키 무변경), 가림 콘텐츠 aria-hidden(스크린리더 스포일러 방지), .blur pointer-events 차단.
- 커뮤니티 3줄 답변 복사: 버튼 라벨 "3줄 답변 복사"+aria-label, copyText 클립보드 폴백(execCommand)+실패 토스트(기존: 실패해도 성공 토스트).
- 체크리스트 진행률: role=progressbar+aria-valuenow, step-item·상세 버튼 터치 44px, reduced-motion 시 진행바 전환 제거. 360/390/1280은 정적 CSS 기준(44px·flex-wrap 기존 유지).
- 검증: build --clean · check_build · run_js_tests · tests/115b (결과 PR 본문).
- 미검증: 실브라우저 360/390/1280 실측 불가 — 정적 감사+테스트 대체, 병합 전 실측 필요.
