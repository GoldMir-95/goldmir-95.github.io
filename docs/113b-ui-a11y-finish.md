# 113-B 결합본 UI·접근성 마감 점검 (2026-12-25)

- 기준: PR #196 head `feat/112b-browser-regression` 760823e (base source 4a7389f6). 이 브랜치는 그 위에 정합성 수정만 얹음. 병합·배포 안 함.
- 점검 범위: tool-pages 점프 칩(.tc-jump) + 결과 복사·공유(.tc-share-bar) + 최근 도구(.tc-recent) 공존 상태. 360/390/1280 레이아웃·포커스·여백 정적 감사.
- 발견·수정 (최소):
  1. 순서: 최근 도구가 점프 칩 위에 삽입돼 첫 화면을 밀던 것을 칩 아래로 이동, 이중 여백 압축(.tc-jump + .tc-recent).
  2. 포커스: 칩·최근 도구 링크에 :focus-visible 명시, 가로 스크롤 끝에서 아웃라인 잘림 방지(padding/scroll-padding-inline 4px).
  3. aria: 스크롤스파이 현재 섹션 aria-current="location" 동기화, 복사 피드백 aria-live="polite".
  4. 오버플로: 최근 도구 긴 제목·복사 실패 문구 버튼 max-width:100%+overflow-wrap, 공유 버튼 min-width 44px. 칩/최근/버튼 터치 44px 기존 유지 확인.
- 검증: build --clean · check_build · tests/run_js_tests.py · tests/113b (결과는 PR 본문).
- 미검증: 실브라우저 360/390/1280 실측 — 이 실행 환경에 Chromium 바이너리가 없어 기동 불가. 정적 감사+테스트로 대체, 병합 전 실측 필요.
