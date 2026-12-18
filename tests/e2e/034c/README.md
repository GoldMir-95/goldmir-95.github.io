# 034-C — 코드센터 전체 사용 기록 초기화 안전장치 집중 검증

이슈 `#38` (`[Gemini][034-C]`, 참조 `032-B`) 전용 집중 Playwright 테스트입니다.

## 검증 항목 (390×844 · 1280×800, 2개 게임 가상 데이터 + 1개 게임 필터)

1. 버튼(`전체 기록 초기화`) 및 확인창(`#reset-dialog`)에 필터와 무관한 전체 게임 초기화 범위 명시
2. `취소` 버튼 및 `Escape` 키 입력 시 원본 `nexa:codes:used` 및 화면 상태 유지
3. `localStorage.setItem` 실패 시 성공 안내 금지(실패 안내 표시) 및 원본 유지
4. 확인 후 두 게임 사용 기록 초기화·재접속 유지 및 다른 개인 설정(`nexa:favs:v1`, `nexa:codes:game`, `nexa:codes:fav`, `nexa:codes:theme`) 보존

## 실행

```bash
python3 tests/e2e/034c/test_codes_reset_guard.py
# 또는 빌드 재사용
python3 tests/e2e/034c/test_codes_reset_guard.py --skip-build
```
