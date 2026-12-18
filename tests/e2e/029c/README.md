# 029-C — 홈→MY · 홈→쿠폰 동일 브라우저 교차 회귀 테스트

이슈 `#38` (`[Gemini][029-C]`, 연계 `#36`·`#37` `integration/026-home-tools`) 전용 독립 Playwright 교차 E2E 테스트입니다.
한 브라우저 컨텍스트 안에서 **홈 → MY**와 **홈 → 코드센터**를 연속 수행하며 수치·상태·범위 일관성을 `390×844`·`1280×800`에서 검증합니다.

## 검증 시나리오 (6종 × 2뷰포트 = 12개 독립 컨텍스트)

1. `my_previsit`: `/my/` 단순 선방문 → `/ko/` 설정 유도 유지 → `/codes/#today-all` → 뒤로가기·새로고침 → 원신 즐겨찾기 추가 후 `/my/#tab-tasks` 자동 재평가 및 홈 일치
2. `genshin`: 원신 즐겨찾기 → 홈→MY(숙제 1건 체크·새로고침) → 뒤로가기 → 홈→코드센터(복사·클립보드·사용 분리 → 사용 완료·새로고침) → 뒤로가기 → `/my/#tab-codes` ★ 범위 수치 일치
3. `arc`: ARC 레이더스(숙제·쿠폰 미지원) → 홈 `missing` → MY 숙제 `unsupported`·MY 쿠폰 `no-data` → 홈→코드센터 `0/0` 미지원 안내 → 새로고침·뒤로가기
4. `mixed`: 원신 + ARC 혼합 → 홈→MY(원신 집계 + ARC 제외 안내·숙제 1건 체크) → 뒤로가기 → 홈→코드센터(원신 1건 사용·새로고침) → 뒤로가기 홈 양쪽 반영
5. `all_done`: 원신 숙제 전부 완료 + 원신 공식 쿠폰 전부 사용 → 홈 양쪽 `zero`/`0`(미지원 `missing` 아님) → 코드센터 `0/N` → MY 쿠폰 `all-done`(미지원 `no-data` 아님)
6. `explicit_my_scope`: 홈 즐겨찾기(`원신`) 상태에서 MY 숙제를 명시적으로 `명조(wuwa)`로 전환(`userConfigured: true`) → MY는 `명조` 유지, 홈 오늘 타일·코드센터는 홈 즐겨찾기(`원신`) 기준 유지(명시적 MY 선택과 홈 즐겨찾기 범위 구분)

## 실행 방법

```bash
# clean build 포함 기본 실행
python3 tests/e2e/029c/test_home_my_codes_cross_flow.py

# 이미 빌드된 dist/ 재사용
python3 tests/e2e/029c/test_home_my_codes_cross_flow.py --skip-build

# JSON 상세 리포트 출력
python3 tests/e2e/029c/test_home_my_codes_cross_flow.py --json
```

> 외부 서비스 호출 및 실제 쿠폰 등록은 수행하지 않으며, 건수와 쿠폰 문자열은 실행 시점의 페이지 데이터(`data-today-data`, `window.NEXA_CODES`)에서 동적 계산합니다.
