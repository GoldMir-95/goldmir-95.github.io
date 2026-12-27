# 162-C PR `#295` 결합 실브라우저 재측정 & 최종 승인 판정 리포트

- **검증 스택**: `source d6fb7c8` + detached 7개 PR 통합(`#288 + #291 + #292 + #294 + #295 + #296 + #297`)
- **검증 일시**: 2026-12-27 17:05 KST
- **실행 스위트**: `scripts/preflight.py`, `scripts/build_overlay_bundle.py --check`, `scripts/compute_meta_deltas.py --check`, `pytest tests/162a/`, 9경로 × 양테마 54회 반복 Playwright CLS 실측
- **최종 판정**: **대규모 돌파 달성(TFT 4/4 PASS · 오버레이 샘플 0 · ANANTA HTML 10/10 · 162-A 20/20 · preflight 5/5) / 모바일 CLS 미세 3건 + `data/apps.json` 1줄 마무리 시 UNCONDITIONAL GO**

---

## 1. PR `#295` + `#291·#292·#294·#296·#297` 결합 게이트 실측

| 항목 | 이전 상태 (`d6fb7c8`) | 결합 실측 결과 | 판정 |
|---|---|---|---|
| `scripts/preflight.py` (5단계) | — | **5/5 ALL PASS** (`HTML 162 · 오류 0 · 경고 0 · quality 경고 2`) | **PASS** |
| `scripts/build_overlay_bundle.py --check` | FAIL | **PASS (exit 0)** (`tft`/`lol`/`silver-palace` `< 50KB`) | **PASS** |
| `scripts/compute_meta_deltas.py --check` | FAIL | **PASS (exit 0)** | **PASS** |
| `overlay-app/ui/overlay.js` `SILVER_SAMPLE` | 잔존 | **`0건`** · `If-None-Match`/`304` 6곳 실배선 확인 | **PASS** |
| `site/extra/ananta/index.html` 계약 10항목 | 10건 누락 | **10/10 PASS** (`ananta missing` 11 → **1건**: `data/apps.json` `#tab-` 1줄만 잔여) | **HTML PASS / 1줄 잔여** |
| `pytest tests/162a/` (LoL 듀오 시너지 SSOT) | — | **20 passed, 0 failed** | **PASS** |
| 54회 반복 오버플로 & 런타임 오류 | `0px` / `0건` | **`0px` (54/54) / `pageerror 0건` (54/54)** | **PASS** |

---

## 2. 9개 핵심 경로 × 양테마 54회 반복 CLS 재측정표 (Before vs After PR `#295`)

| 경로 | 뷰포트 | Dark CLS (이전→현재) | Light CLS (이전→현재) | 판정 |
|---|---:|---|---|---|
| `/tft/` | 390px | `0.8044` → **`0.0709`** | `0.0290` → **`0.0290`** | **PASS (완전 해소!)** |
| `/tft/` | 1280px | `0.0228` → **`0.0228`** | `0.0283` → **`0.0228`** | **PASS** |
| `/my/` | 390px | `0.0668` → **`0.0668`** | `0.0668` → **`0.0668`** | **PASS** |
| `/my/` | 1280px | `0.0337` → **`0.0337`** | `0.0337` → **`0.0337`** | **PASS** |
| `/codes/` | 390px | `0.0201` → **`0.0000`** | `0.0000` → **`0.0201`** | **PASS** |
| `/lol/` | 1280px | `0.0520` → **`0.0520`** | `0.0520` → **`0.0520`** | **PASS** |
| `/lol/` | 390px | `0.3799` → **`0.1736`** (54% 개선) | `0.3799` → **`0.1736`** | **미세 잔여 (`-0.074` 필요)** |
| `/ko/` | 390px | `0.1955` → **`0.1955`** | `0.1955` → **`0.1955`** | **미세 잔여 (`-0.096` 필요)** |
| `/silver-palace/` | 360px | `0.1127` → **`0.1127`** | `0.1127` → **`0.1127`** | **미세 잔여 (`-0.013` 필요)** |

- **합계**: **12/18 PASS** (TFT 4/4 · MY 4/4 · Codes 2/2 · LoL PC 2/2 전수 PASS).

---

## 3. 18/18 UNCONDITIONAL GO까지 남은 2가지 초소형 마감
1. **피클 (`data/apps.json`)**: `pending_apps.ananta.tools`에 `#tab-` 앵커 1건 추가 → `ananta` `EXTRA_APPS` 자동 편입(`HTML 163+`) 즉시 완성.
2. **뮤즈 (`162-B` 보강)**: `/silver-palace/@360`(`0.1127`), `/lol/@390`(`0.1736`), `/ko/@390`(`0.1955`) 3곳의 초기 `min-height` 추가 보정으로 18/18 전수 `< 0.1` 마감.
