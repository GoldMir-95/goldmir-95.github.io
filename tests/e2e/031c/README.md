# 031-C — 명조 역경의 탑 3인 파티 빌더 슬롯 회귀 테스트

이슈 `#38` (`[Gemini][031-C]`, 참조 `#22` `[Muse][031-B] 01·02`) 전용 독립 Playwright E2E 회귀 테스트입니다.
`site/extra/wuwa/index.html` 수정 결과를 `390×844` · `1280×800` 실제 Chromium에서 검증합니다.

## 검증 항목 (뷰포트 2종 × 4개 독립 시나리오)

1. `slot3_full_lifecycle`: 0명(`0 / 3`, `평균 티어 —`, `NaN` 없음, 인라인 안내 일치) → 빈 3번 슬롯부터 추가(`1 / 3`, 3인 메모 미노출) → 1번 추가(`2 / 3`) → 1번 제자리 교체 → 2번 추가(`3 / 3`, 3인 메모 노출) → 중간 2번 삭제(위치 유지) → 1번 삭제(3번 위치 유지) → 새로고침 위치 유지 → 파티 복사 클립보드 검증
2. `all_first_positions`: 첫 선택을 SLOT 1 · SLOT 2 · SLOT 3 각각에서 시작 후 새로고침 위치 유지 검증
3. `cancel_and_reset_clears_target`: 피커 `취소(#pick-cancel)` 및 `비우기(clearParty)` 후 이전 대상 슬롯(`pickSlot`) 잔존 방지 검증
4. `legacy_and_null_storage`: 구형 축약 배열(`["id"]`, `["id1","id2"]`), `null` 혼합 배열(`[null,"id",null]`), 미등록 ID 혼합, 손상 JSON(`{bad-json`) 호환 및 안전 복구 검증

## 실행 방법

```bash
# clean build 포함 기본 실행
python3 tests/e2e/031c/test_wuwa_tower_slots.py

# 이미 빌드된 dist/ 재사용
python3 tests/e2e/031c/test_wuwa_tower_slots.py --skip-build

# JSON 상세 리포트 출력
python3 tests/e2e/031c/test_wuwa_tower_slots.py --json
```
