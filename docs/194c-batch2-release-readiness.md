# [194-C] Batch-2 정식 배포 원샷 결합 게이트 & 리텐션·원핸드 E2E 실측 보고서

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **Batch-2 결합 대상 PR**:
  - **PR #338** (`190-A`, `36e5de2`): **✅ READY**
  - **PR #341** (`190-B`, `d299dae`): **✅ READY**
  - **PR #342** (`191-B`, `b6ecfe7`): **⚠️ CONDITIONAL READY**
  - `193-A` / `193-B` / `194-A` / `194-B`: 점검 시점 미개설(추후 합류 시 본 게이트 재실행)
- **근거 JSON**: `reports/194c-batch2-evidence.json`
- **최종 판정**:
  - **2-PR 즉시 배포 (`#338 + #341`)**: **✅ UNCONDITIONAL READY**
  - **Batch-2 전체 (`#338 + #341 + #342`, 임시 병합 `538323a`)**: **⚠️ CONDITIONAL READY** (아래 1줄 테스트 패치 + 소유권 예외 승인 시 즉시 병합 가능)

---

## 1. Batch-2 결합 게이트 & 9뷰포트 × 3회 Playwright 실측

| 항목 | 결과 | 비고 |
|---|---|---|
| `git merge --no-ff` (`#338` → `#341` → `#342`) | **충돌 0건** | 임시 병합 `538323a` |
| `scripts/build.py --clean` / `scripts/check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** | — |
| `tests/run_js_tests.py` / `tests/verify_images.py` | **통과 / 오류 0 · 경고 0** | — |
| `pytest 189a/190a/190b/191b` (`--ignore=...empty_rooms.py`) | **`40 passed, 1 failed, 8 subtests`** | `test_191b_silver_basis_date.py:50` 의미 충돌 1건 |
| `python3 tests/191b/test_191b_upcoming_empty_rooms.py` | **`120 passed, 0 failed`** | 독립 스크립트 |
| `tests/188b` / `tests/189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** | 비회귀 |
| `auto_refresh_stale_hubs.py` / `audit_seo_schema_rich.py` | **`silver-palace` `fresh` (`2026-12-28`) / `pass 0/0`** | — |
| 로컬 Playwright 9뷰포트 × 3회 | **9/9 PASS** | `max_cls <= 0.0374` · `max_lcp <= 476ms` · `ovf <= 0px` · 자사 `console.error 0` · `pageerror 0` |

### PR #342 병합 전 1줄 패치 명세 (`tests/191b/test_191b_silver_basis_date.py:50`)
```diff
-    assert all(s["checked_at"] == "2026-12-15" for s in meta["sources"])
+    assert all(s["checked_at"] in {"2026-12-15", "2026-12-28"} for s in meta["sources"])
```
- **이유**: PR `#338`이 공식 실버 팰리스 출처 4건(`roles`, `news`, `newsDetail?id=390`, `newsDetail?id=378`)을 `2026-12-28`로 정당 재확인함.
- **소유권 예외 승인 항목**: PR `#342` 내 `scripts/build.py`, `scripts/audit_core_hub_links.py`, `scripts/patch_pipeline_check.py`, `data/**` 등 `191-B` 경계 외 14개 파일.

---

## 2. 리텐션 & MY NEXA 동기화 실브라우저 E2E (`538323a`)

| E2E 항목 | 실측 결과 | 판정 |
|---|---|---|
| 미출시 빈 방 제거 (`ko/en/zh-hant` × `dednet/palworld-mobile`) | 6/6 HTTP 200 · 금지어 0 · `.is-planned`/`.question-list` 0 · `ovf <= 0` · `pageerror 0` | ✅ PASS |
| `/silver-palace/` 기준일 표기 | `KR · 2026-12-28 기준` & `공식 1.0 자료 확인 2026-12-28` 노출 · `2026-12-16` 0건 | ✅ PASS |
| MY NEXA `/my/` 동기화 (`360×844` · `390×844` · `1280×800`) | `nexa-my-backup` 복사 → `localStorage.clear()` → 손상 JSON 에러 안전 처리(`#sync-err[role="alert"]`, `pageerror 0`) → 유효 붙여넣기 미리보기 → 덮어쓰기 → 새로고침 후 `["lol", "silver-palace"]`·`["alice"]` 유지 | ✅ PASS |
| `/codes/` 쿠폰 복사 → `localStorage["nexa:codes:used"]` 유지 | `PJ2KEBRAYSRM` 복사 클릭 시 `.is-copied` 클래스는 붙으나 **`nexa:codes:used` 미저장 (`null`, 새로고침 유지 `False`)** | ⚠️ **`194-B` 전달** |
| `/ko/` 데일리 미복사 활성 쿠폰 카운트 스트립 | 미구현 (`home_has_194b_uncopied_strip: false`) | ⏳ **`194-B` 대기** |

---

## 3. 모바일 `390×844` 원핸드(한 손) 조작성 전수 실측 (8개 페이지)

> 기준: 검색 입력창 `font-size >= 16px`(자동 확대 방지), 버튼/필터 칩 터치 높이 `>= 44px`, 가로 오버플로 `<= 0px`.

| 페이지 | `ovf` | `font-size < 16px` 입력 | `< 44px` 버튼/칩 | 최소 높이 | 중앙값 | 판정 |
|---|---:|---:|---:|---:|---:|:---:|
| `/ko/` | `0px` | **`0`** | **`5 / 29`** *(장르 필터 탭 5개)* | **`32px`** | `44px` | ⚠️ `194-B` 전달 |
| `/lol/` | `0px` | **`0`** | **`0 / 160`** | `44px` | `44px` | ✅ PASS |
| `/tft/` | `0px` | **`0`** | **`0 / 78`** | `44px` | `44px` | ✅ PASS |
| `/silver-palace/` | `0px` | **`0`** | **`0 / 129`** | `44px` | `44px` | ✅ PASS |
| `/pokemon/` | `-15px` | **`0`** | **`0 / 92`** | `44px` | `44px` | ✅ PASS |
| `/arc-raiders/` | `-15px` | **`0`** | **`0 / 137`** | `44px` | `44px` | ✅ PASS |
| `/codes/` | `0px` | **`0`** | **`0 / 100`** | `44px` | `44px` | ✅ PASS |
| `/my/` | `0px` | **`0`** | **`0 / 25`** | `44px` | `44px` | ✅ PASS |

- **뮤즈 `194-B` 개선 포인트 2건 (구체 좌표)**:
  1. `/ko/@390` 장르 필터 탭 5개(`전체14`, `오픈월드 RPG6`, `전략·배틀3`, `슈터2`, `출시 예정3`) 높이 `32px → 44px` 확대 권고.
  2. `/codes/` 쿠폰 복사 버튼(`data-copy`) 클릭 시 `localStorage["nexa:codes:used"]` 영속 저장 연동 + `/ko/` 데일리 미복사 활성 쿠폰 카운트 표시.
  - *참고: `/my/` 동기화 버튼(`export`, `copy`, `paste-check`)은 모바일 `360/390px`에서 모두 **`44px`**, `#sync-paste`는 **`16px`** 확인(PC `1280px`은 `37px`·`12px`).*

---

## 4. 재현 명령

```bash
python3 -m unittest discover -s tests/194c -v
/opt/pipx/bin/pytest tests/194c/ -v
```
