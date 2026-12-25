# 117-B 홈 고정 게임·최근 도구 칩 접근성/가독성 (2026-12-25)

- 기준: 116-B 위 stacked. 병합·배포 안 함, Draft PR. 즐겨찾기 키 nexa:favs:v1 무변경.
- 고정 게임(nh-pinned): 제거 버튼 28×44 → 44×44 터치, 링크 우측 여백 30→46px, 이름 12.5→13.5px, 제거 aria-label "이름 ×" → i18n hub.fav.remove_label("{name} 내 게임에서 제거"), focus-visible 아웃라인, 목록 scroll-padding/overscroll.
- 최근 본 도구 칩(tc-recent): 글자 .92→.95em·행간 1.35, 44px 터치·focus-visible(113-B) 유지 확인.
- 검증: build --clean · check_build · run_js_tests · tests/117b (결과 PR 본문).
- 미검증: 실브라우저 360/390/1280 실측 불가 — 정적 감사+테스트 대체.
