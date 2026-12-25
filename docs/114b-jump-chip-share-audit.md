# 114-B 통합 후보 점프 칩·복사/공유 정합성 점검 (2026-12-25)

- 기준: source 4a7389f 위에 #185→#187→#195→#196→#198→#197→#199 로컬 병합(충돌 0)한 통합 후보. 병합·배포 안 함, Draft PR.
- 점검: 홈 nh-jump(3칩 앵커 실재), 허브 hub-jump(마크업 0건 — 탭/패널 구조라 칩 미사용, CSS/JS는 잔존), 독립 도구 15종(tc-jump h2≥3·tc-result 복사/공유 전제 전수 충족), 가이드 3편(lol-aram-mayhem·maplestory-weekly-boss·genshin-starrail-wuwa-stamina 목차 앵커 실재).
- 발견·수정(최소):
  1. hub.js aria-current="true" → "location" (도구 칩과 정합).
  2. .hub-jump-chip 터치 높이 44px 미만 → min-height:44px+inline-flex (홈·도구·가이드 칩과 정합).
  3. .nh-jump·모바일 .guide-toc ol에 scroll-padding-inline 추가 (포커스 아웃라인 잘림 방지, tc-jump와 정합).
  4. 가이드 목차 스크롤스파이 추가(app.js, aria-current="location"+is-current 강조) — 도구/허브 칩과 같은 현재 섹션 표시.
- 스냅샷 최소 갱신(근거): tests/112a 2건 — 114-A가 feed 배지를 7.3/4.8로 고쳐 결합본에서 노후, 실측으로 갱신(문서 JSON 포함). tests/113a 4건 — i18n 731→739·localStorage 리터럴 78→79(문서 merged_* 예측과 일치) 갱신, search build_id는 자산 내용 해시라 리터럴 고정 대신 10-hex 형식 검증으로 전환(문서 비교에서 제외). 원 PR 브랜치는 수정하지 않음.
- 검증: build --clean · check_build · run_js_tests · tests/114b · tests/112a · tests/113a (결과 PR 본문).
- 미검증: 실브라우저 360/390/1280 실측 불가(서브에이전트 브라우저 없음) — 정적 감사+테스트로 대체, 병합 전 실측 필요.
