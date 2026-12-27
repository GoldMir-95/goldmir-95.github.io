# 162-C LoL 듀오 시너지 & LOL.PS급 UI 실브라우저 8매트릭스 검증 리포트

- **검증 기준**: `source d6fb7c8` (LoL 솔로 173챔피언 운영 반영 완료 · `162-A` `data/lol/duo-synergy.json` 및 `162-B` `#tab-duo` UI 대기)
- **검증 일시**: 2026-12-27 16:25 KST
- **실행 스위트**: `tests/162c/test_162c_lol_duo_e2e.py`
- **현재 판정**: **솔로 173챔피언 PC 기준선 PASS / 듀오 시너지 8매트릭스 `162-A`·`162-B` 제출 대기 (HOLD)**

---

## 1. 사전 기준선 & 162-C 계약 검증 결과

| 검증 항목 | 기준 | 현재 상태 | 판정 |
|---|---|---|---|
| LoL 솔로 173챔피언 `@1280px` | `CLS < 0.1`, `ov=0`, `pageerr=0` | `CLS 0.0000`, `LCP 404ms`, `ov=0`, `pageerr=0` | **PASS** |
| LoL 솔로 173챔피언 `@390px` | `CLS < 0.1`, `ov=0`, `pageerr=0` | `CLS 0.3799` (모바일 높이 예약 필요) | **HOLD (`160-B`/`162-B`)** |
| 초성 검색 엔진 계약 (`ㄹㅅㅇ`→루시안, `ㄹㅅ`→리 신) | 0.1초 즉시 매칭 | `test_162c_lol_duo_e2e.py` 단위 검증 통과 | **PASS** |
| `data/lol/duo-synergy.json` 무결성 계약 | 3카테고리 · 중복 0 · `games<500→low_sample` · `unverified` 날조 0 | 스키마·계약 검증기 완비 (`162-A` PR 대기) | **READY** |
| `#tab-duo` 8매트릭스(360·390·768·1280 × dark·light) | 탭 전환 · 피커 · 정렬 · 아코디언 · 솔로 TOP3 점프 · 깨진 이미지 0 | Playwright 8매트릭스 러너 완비 (`162-B` PR 대기) | **READY** |

> 피클 `162-A`(`data/lol/duo-synergy.json`) + 뮤즈 `162-B`(`#tab-duo` LOL.PS급 UI) PR이 제출되는 즉시 `python3 tests/162c/test_162c_lol_duo_e2e.py --dist dist`를 실행해 8매트릭스 전수 실측 GO 판정을 확정한다.
