# 143-B 제보 모달·og 생성기·가이드 UI

- `src/components/ReportModal.tsx` — 2필드(제목 80자·내용 500자). 이메일·전화번호 패턴이면
  `role="alert"` 경고 + 제출 비활성. 제출 중·같은 내용 재제출 차단(중복 방지), 실패 시 오류 안내.
  Esc 닫기, Tab 포커스 트랩, 열 때 첫 필드 포커스·닫을 때 원래 포커스 복원.
  전송은 `onSubmit(payload)` 콜백 계약(`api/**` 피클 영역). `_shell`의 0건 검색에서 제목 미리 채워 연다.
- og 누락 0 — 소유 라우트(홈·tft·lol·미션·가이드)마다 `buildOgMetadata`(제목 60자·설명 110자 상한,
  도메인 하드코딩 없음) + `opengraph-image.tsx`(공용 `_og.tsx` 생성기, 1200×630, slug별 생성).
  `tests/143b`가 라우트별 metadata+og 이미지 존재를 기계 검증한다. lfg/profile은 145-B 소유라 제외.
- 가이드 — `app/guide/[slug]/page.tsx` + `app/guide/_guide-ui.tsx`(소유 범위 내 컴포넌트):
  스크롤 진행바(프로토타입 `ReadingProgress` 재사용), sticky 목차칩(IntersectionObserver 현재 섹션
  하이라이트, `aria-current`), 하단 관련 계산기 카드. 본문 없으면 준비중+공식 출처.

검증: `tests/143b/test_143b.py` 3종. 미검증: Next 빌드·og 이미지 실제 렌더, 실브라우저.
