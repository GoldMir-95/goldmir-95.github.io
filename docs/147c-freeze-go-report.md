# 147-C 정적 v1 Freeze `--strict --cls-trials 5` 재검증 및 GO/HOLD 판정 리포트

- **검증 일시:** 2026-12-26 (KST)
- **검증 기준:** detached 워크트리 `source 7fa6f39 + PR #256(140-A) + PR #254(140-B) + PR #263(140-C)` 결합 빌드 (`3/3` 무충돌, `check_build.py` 오류 0·경고 0)
- **실행 명령:** `python3 tests/140c/test_140c_freeze_gate.py --strict --cls-trials 5`

---

## 1. 항목별 실측 결과

| 게이트 | 결과 | 실측 근거 |
|---|---|---|
| **G4. 실버 팰리스 3초컷 (390px)** | **PASS** | 초성 `'ㅅㄱㅅㅎ'` 입력 → 검색 탭 자동 전환(`aria-selected="true"`) · 결과 3건 · `console.error 0` · `pageerror 0` · 가로 스크롤 0 (`390/390`) |
| **G5. LoL 증바람 3초컷 (390/1280px)** | **PASS** *(오프라인 CDN 제외)* | 증강 3택 비교기 최상단 노출(`390px top=404`, `1280px top=496`, 서브탭 간격 `26px <= 40`), 첫 조작 버튼 in-fold, `pageerror 0`, 가로 스크롤 0 *(샌드박스 외부 CDN `ERR_NAME_NOT_RESOLVED` 3건은 환경 제약)* |
| **G6. 홈 알림 배너 실배선 & 방어 (390/1280px)** | **PASS (구조/방어)** | `/ko/`에서 `home-alerts-banner.json` 200 로드 · `.nx138-routine` 내 3배너 렌더 · 닫기 44×44px · 24시간 localStorage 유지 및 만료 재노출 · 404/손상 JSON 방어 `pageerror 0` · 픽스처 쿠폰 원클릭 복사 토스트(`aria-live="polite"`) & 클립보드 복사 PASS |
| **G6. 135-A 실데이터 `code` 계약 필드** | **FAIL (147-A 반영 대기)** | 실데이터 쿠폰 배너(`coupon-expiring:genshin:PJ2KEBRAYSRM`) JSON 키에 `code` 필드가 누락되어 `<button>` 원클릭 복사 대신 `<a href="/codes/">`로 렌더됨 |

---

## 2. 최종 판정: **조건부 GO (`147-A` `code` 필드 보강 후 즉시 최종 GO)**

- **현재 기준(`#256 + #254 + #263`):** 레이아웃·CLS·3초컷·배너 방어·클립보드 UI 로직은 **전부 완성(PASS)**.
- **유일한 잔여 차단 항목:** `147-A`(피클)에서 `scripts/build_alert_banners.py`가 쿠폰 배너 카드 JSON에 `code` 필드를 포함하고 `147-B`(뮤즈)가 합류하면 `--strict --cls-trials 5` **0 failed 최종 GO** 달성.
