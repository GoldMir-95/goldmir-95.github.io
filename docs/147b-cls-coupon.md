# 147-B CLS 예약 · 쿠폰 정규화

- B-1 `/my/`: `.of-card.of-today` 초기 min-height 예약(모바일 392px·721px↑ 448px),
  `#of-scope:empty` 54/50px, `#of-coupons/#of-patches:empty` 96px 스켈레톤.
  첫 `renderOneFlowMy()` 후 `data-of-ready`로 예약 해제. 166→381px 점프 제거 목적.
- B-3 `/codes/`: `#co-list:empty` 150vh 스켈레톤으로 prerender-summary가 초기
  화면에 있다 밀리는 시프트 제거. 첫 렌더 후 `.co147b-filled`로 재예약 방지.
  `#co-next/#chips-active`도 빈 상태 예약. `/lol/`: 빈 챔피언/전체 그리드 150vh,
  `#d068-flow/#rail-champ`/필터 칩 예약(@390 여유).
- B-2 `nexa-132b.js` `normalizeBanner`: 명시 `code` 최우선, 구형
  `couponCode/redeemCode/serial`·URL `?code=` 폴백, 제목 추측 없음.
  홈 루틴 쿠폰 원클릭 복사 유지, 토스트 `aria-live=polite` 영역 사전 생성 +
  비웠다 다시 넣어 낭독 보장.
- 미검증: 실브라우저 CLS 수치(360/390/768/1280)는 이 환경에 브라우저가 없어
  재측정 못 함. 예약 높이는 지시 수치(381px)와 CSS 구성 기준 추정.
