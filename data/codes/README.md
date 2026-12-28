# data/codes — 쿠폰 D-day 감사 스냅샷 (189-A)

> **SSOT 는 이 폴더가 아닙니다.** 운영 쿠폰 데이터의 단일 진실 공급원은
> `site/static/js/nexa-shared-data.js` 하나이며, `/ko/codes/`·`/my/` 와 모든 계산기가 이 JS 를 읽습니다.

이 폴더는 189-A 에서 만든 **읽기 전용 감사 산출물**입니다.

- `coupon-status-2026-12-28.json` — 2026-12-28 14:00 KST 기준
  `python3 scripts/coupon_audit.py --as-of "2026-12-28 14:00"` 결과와
  `site/static/js/nexa-shared-data.js` 를 대조해 정리한 D-day·만료 코드 스냅샷.
- `site/**` 는 189-A 수정 금지 영역이라 `nexa-shared-data.js` 원문은 고치지 않았습니다.
  만료 코드 정리(ACTIVE→EXPIRED 이동)와 갱신 근거는
  `docs/189a-coupon-dday-cleanup.md` · `docs/190a-coupon-dday-cleanup.md` 에 적었습니다.

원칙: 추측 쿠폰·추측 만료일·허위 활성 표기 0건. 확인된 값은 원본 JS 그대로이고,
확인되지 않은 값은 `unverified` 상태를 유지합니다.
