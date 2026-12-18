# 027-C — 홈 → 코드센터 관심 게임 범위·복사 회귀 테스트

이슈 `#38` (연계 `#36`, PR `#37` `integration/026-home-tools`) 전용 독립 Playwright E2E 회귀 테스트입니다.
앱 코드·기존 테스트·워크플로·`dist/`·공통 문서를 수정하지 않고, 실제 `clean build` 산출물을 로컬 HTTP로 띄워 전체 사용자 동선을 검증합니다.

## 검증 범위

- **뷰포트**: 모바일 `390×844`, 데스크톱 `1280×800`
- **독립 브라우저 컨텍스트 (4종 × 2뷰포트 = 8개 컨텍스트)**:
  1. `new`: 신규 사용자 (관심 게임 미설정)
  2. `genshin`: 원신 관심 게임 (쿠폰 지원)
  3. `arc`: ARC 레이더스 관심 게임 (쿠폰 미지원)
  4. `mixed`: 혼합 관심 게임 (`원신` + `ARC 레이더스`)
- **검증 항목**:
  - 저장된 충돌 게임 필터(`nexa:codes:game="starrail"`)가 있어도 홈 `오늘의 NEXA` 타일 진입(`#today-all` / `#today-favs`) 시 관심 게임 범위 유지 및 기존 `localStorage` 필터 키 미덮어쓰기
  - 홈 → 코드센터 → 복사까지 **2클릭** 동선과 실제 클립보드(`navigator.clipboard.readText()`) 일치
  - **복사**와 **사용 완료(`nexa:codes:used`)** 상태의 엄격한 분리
  - **새로고침**, **뒤로가기**(`/ko/` 복귀 시 카운트 반영), **일반 URL 재진입**(`/codes/` 직접 진입 시 기존 저장 필터 복원)
  - **미지원 게임(`arc`: `missing`/`—`, 미지원 안내 문구)** vs **모두 사용 완료(`genshin`: `zero`/`0`, `0/N`)**의 명확한 구분
  - 건수·쿠폰 문자열을 하드코딩하지 않고 각 실행 시점의 `window.NEXA_CODES.summarize()`·`getEligibleCodes()`로 기대값을 동적 계산

## 실행 방법

### 사전 준비
- Python 3.12+
- Playwright (`playwright` 패키지 + Chromium 브라우저 설치)

### 기본 실행 (clean build 포함)
```bash
python3 tests/e2e/027c/test_home_to_codes_flow.py
```

### 이미 빌드된 `dist/`로 빠르게 재실행
```bash
python3 tests/e2e/027c/test_home_to_codes_flow.py --skip-build
```

### JSON 상세 리포트 출력
```bash
python3 tests/e2e/027c/test_home_to_codes_flow.py --json
```

> 참고: 기본 실행 시 `scripts/build.py --clean`이 `dist/`를 재생성합니다. 이 테스트는 외부 서비스를 호출하거나 실제 게임사에 쿠폰을 등록하지 않습니다.
