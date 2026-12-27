# 172-C 최종 100% 런칭 사인오프 보고서 (15개 PR `#295~#314` 그랜드 결합 실측)

- **검증 스택**: `source d6fb7c8` + detached 15개 PR 전체 결합(`#295·#297·#299·#300·#302·#303·#305·#306·#307·#308·#309·#311·#312·#313·#314`)
- **검증 일시**: 2026-12-27 19:38 KST
- **실행 스위트**: `scripts/simulate_patch_webhook.py --json`, `pytest tests/152a/ 171a/ 170a/ 172a/`, `scripts/check_build.py`, Playwright 14케이스(7경로 × 양테마), `tests/170c~172c`
- **최종 사인오프 판정**: **백엔드·데스크톱·웹훅·스캐폴더·오버플로/에러 0 PASS / 최종 배포 사인오프 CONDITIONAL HOLD (PR `#309`+`#314` 후행 UI 주입 CLS 회귀 + `ananta og:image:alt` 1줄 검출)**

---

## 1. 피클 백엔드·데스크톱·웹훅·스캐폴더 실측 (171-C · 172-C)

| 항목 | 실행 스위트 | 결과 | 비고 |
|---|---|---|---|
| 패치 웹훅 델타 시뮬레이터 (`#312`) | `scripts/simulate_patch_webhook.py --json` | **PASS (`failures: []`, 51/51)** | HMAC·재생·멱등·충돌 전수 통과 |
| Tauri v2 패키징 & 심볼릭 링크 (`#312`) | `pytest tests/152a/ tests/171a/` | **60 passed, 0 failed** | `tauri.conf.json`·단축키·업데이터 통과 |
| 스캐폴더 & 주간 원페이지 SQL (`#311`+`#313`) | `pytest tests/170a/ tests/172a/` | **64 passed / 1 failed** | `test_113a_script_passes_in_current_tree` 1건 (`#311` 신규 SQL 스냅샷 목록 반영 필요) |
| 정적 빌드 `check_build.py` | `scripts/check_build.py` | **오류 1 · 경고 0** | `ananta/index.html`: `og:image:alt` (`071-F`) 1줄 미수정 잔존 |

---

## 2. PR `#309` + `#314` 결합 실브라우저 CLS·LCP·오버플로 실측 (170-C)

| 경로 | 뷰포트 | Dark CLS | Light CLS | 최대 LCP | 오버플로 / `pageerror` | 판정 |
|---|---:|---:|---:|---:|---|---|
| `/silver-palace/` | 1280px | `0.0988` | `0.0988` | `632ms` | `0px` / `0건` | **PASS** |
| `/ko/` | 390px | `0.1955` | `0.1955` | `572ms` | `0px` / `0건` | **HOLD** |
| `/lol/` | 390px | **`0.6758`** | **`0.6758`** | `860ms` | `0px` / `0건` | **HOLD (회귀 검출)** |
| `/lol/` | 1280px | **`0.1410`** | **`0.1410`** | `1,024ms` | `0px` / `0건` | **HOLD (회귀 검출)** |
| `/silver-palace/` | 360px | **`0.6513`** | **`0.6513`** | `552ms` | `0px` / `0건` | **HOLD (회귀 검출)** |
| `/tft/` | 390px | **`0.4076`** | **`0.4076`** | `492ms` | `0px` / `0건` | **HOLD (회귀 검출)** |
| `/tft/` | 1280px | **`0.1725`** | **`0.1725`** | `552ms` | `0px` / `0건` | **HOLD (회귀 검출)** |

- **오버플로(`0px`) · `pageerror`(`0건`) · LCP(`< 2.5s`, 최대 `1,024ms`)**: **14/14 전수 PASS**.
- **회귀 원인**: PR `#309`·`#314`에서 신규 추가된 위젯(패치 3줄 요약 배너, 퀵 북마크 바, 최적 파티, TFT 피벗/빌드업)이 첫 페인트 이후 JS `insertBefore`로 본문 상단에 삽입되면서 기존 PASS였던 `/tft/`·`/lol/@1280`까지 CLS가 `0.14~0.67`로 상승.

---

## 3. 100% 최종 사인오프 전환을 위한 3가지 최소 수정안
1. **뮤즈 (`#309`·`#314` 후속 CLS 패치)**:
   - 신규 JS 위젯(패치 3줄 요약·퀵 북마크·최적 파티·TFT 피벗)을 `insertBefore` 대신 **초기 HTML에 고정 `min-height` 슬롯 예약** 또는 **하단 섹션 배치**로 전환해 전 경로 `CLS < 0.1` 복구.
   - `site/extra/ananta/index.html` `og:image:alt` 1줄을 `<title>`과 일치 (`check_build.py` 오류 `1 → 0`).
2. **피클 (`170-A`/`173-A`)**:
   - `tests/113a` 스냅샷에 `#311`의 `analytics_weekly_executive.sql` 반영 → `tests/170a` 65/65 PASS.
3. 위 2건 패치 즉시 동일 15-PR 스택 재실측으로 **FINAL LAUNCH SIGNED OFF** 확정 가능.
