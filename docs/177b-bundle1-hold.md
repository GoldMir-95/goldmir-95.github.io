# 177-B 묶음1 — PR #322 잔여 HOLD 해소 검증 (5개 경로 CLS · ananta og:image:alt)

기준: `feat/164-169b` `f1e5fed4`(170~176-B 포함)에서 분기한 `feat/177b-bundle1-hold` · 로컬만(push·병합·배포 없음).

## 판정: 173~174-B로는 해소되지 않았다 → 최소 수정함

- 173~174-B(`2e2e0836`)는 분석 차원·신선도 배지·referrer 메타만 바꿨다. 배지는
  `position:absolute`라 새 시프트를 만들지 않지만, 기존 시프트를 없애지도 못한다.
- ananta 독립 허브 원본(`site/extra/ananta/index.html`)에는 og 메타 자체가 없어
  빌드 주입(`extra_social_meta`는 `og:`가 없으면 조기 반환)이 닿지 않았다.
  단, 운영 경로 `dist/ananta/`·`dist/ko/ananta/`는 레지스트리 생성 페이지라
  `og:image:alt`가 이미 있었다(check_build 오류 0). HOLD는 원본 계약 기준으로는 유효하다.

## CLS 실측 (헤드리스 Chromium, PerformanceObserver layout-shift, 신규 프로필)

@1280×800, 수정 전 → 수정 후 (최대값, 2~4회):

| 경로 | 기준선 `d6fb7c82` | 수정 전 | 수정 후 | 원인 |
|---|---|---|---|---|
| `/ko/` 홈 | 0.035 | **0.410** | 0.041 | 172 온보딩 카드 552px가 `#games` 앞 주입 |
| `/lol/` | 0.055 | **0.207** | 0.006 | 164 카드 517px 상단 주입 |
| `/tft/` | 0.025 | **0.169** | 0.012 | 164 카드 234px 상단 주입 |
| `/arc-raiders/` | 0.280 | **0.280~0.366** | 0.051 | 기존 결함: 칩·보유 스트립 늦은 렌더, 스크롤바 등장, 빈 트레이 붕괴 |
| `/starrail/` | 0.154 | **0.154** | 0.035 | 기존 결함: 히어로 사이드 열 폭 444→372px·높이 539→598px |
| `/silver-palace/` (참고) | 0.005 | 0.097 | 0.000 | 164 카드 519px 주입 |

@390은 전 경로 0.000(수정 전후 동일 — 주입 지점이 첫 화면 아래라 시프트가 뷰포트 밖).
`/en/` 홈도 0.404 → 0.051.

## 최소 수정

- `nexa-164-165b.css`: 카드가 없을 때만(`#main:not(:has(>.nx164))`) 앵커에 실측
  카드 높이만큼 margin 예약(@768px↑). 주입 순간 예약이 사라져 순이동 ~0.
- `base.html` + `nexa-172b.css`: 홈에서 카드가 실제로 뜰 방문자에게만 첫 페인트 전
  조기 스크립트(172b.js와 같은 localStorage 판정)가 `data-nx172-reserve`를 심고,
  그때만 `#games`에 554px(다시 열기 버튼이면 58px) 예약. 기존 유저는 예약 없음 —
  빈 공간도, 예약 해제 시프트도 없다.
- `site/extra/starrail/index.html`: 히어로 사이드 열 최종 크기(372×598px) 고정 예약.
- `site/extra/arc-raiders/index.html`: `.arc-quickbar` 80px·`#owned-strip` 51px 예약,
  `scrollbar-gutter:stable`, 비교 트레이 초기 `is-empty` 클래스.
- `site/extra/ananta/index.html`: 다른 독립 허브와 같은 og/twitter 메타 명시
  (`og:image:alt` 포함). 아직 `PENDING_EXTRA_APPS`라 빌드 산출물은 변하지 않는다.

## 검증

```bash
python3 scripts/build.py --clean && python3 scripts/check_build.py   # 오류 0 · 경고 0
python3 -m unittest discover -s tests/177b -v
python3 -m unittest discover -s tests/173b && python3 -m unittest discover -s tests/174b
python3 -W error tests/run_js_tests.py
python3 tests/verify_images.py
```

## 미확인·한계

- 모바일(@390) 예약은 넣지 않았다. 카드 높이가 폭·언어마다 크게 달라(홈 @390
  ko 883px·en 925px) 잘못 예약하면 오히려 시프트를 만든다. 헤드리스 실측 CLS는
  0이었으나 실기기·느린 네트워크에서는 다를 수 있어 실브라우저 검수 필요.
- 예약 높이는 @768~1280 실측값 기준이라 데이터가 바뀌어 카드 높이가 달라지면
  잔여 시프트가 생긴다. 카드 내용 변경 시 이 문서 수치 재측정 필요.
- arc는 렌더 타이밍에 따라 시프트 발생 여부가 갈렸다(0 또는 최대치). 수정 후
  4회 중 최대 0.051이었으나 간헐성은 남아 있을 수 있다.
- `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md`는 병렬 묶음 충돌 방지를 위해 통합 시점 갱신.
