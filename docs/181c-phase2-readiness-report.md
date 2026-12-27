# 181-C 2단계(UGC·LFG) Feature Flag 격리 & 서브 허브 8매트릭스 준비 보고서

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `d6fb7c8`
- **선행 대기 트랙**: 피클 `181-A` (`toggle_phase2_flags.py`, `check_subhubs_freshness.py`, `analytics_growth_trend.sql`) · 뮤즈 `181-B` (포켓몬/아크 모바일 3초 컷 고도화 · `MinimalTipsSection.tsx` · `LfgBoardClient.tsx`) — 현재 미제출, 기준선 8매트릭스 실측 및 게이트 선제 구축 완료.

---

## 1. 서브 허브 3종 실브라우저 8매트릭스 실측 결과 (`source` `d6fb7c8`)

Playwright Chromium으로 **4뷰포트(`360×800`, `390×844`, `768×1024`, `1280×800`) × 양테마(`dark`, `light`)** 총 8조합(경로당 8회, 합계 32회)을 실측했다.

| 경로 | 판정 | CLS 최댓값 (최악 뷰포트) | LCP 최댓값 | 가로 오버플로 | `pageerror` |
|---|---|---:|---:|---:|---:|
| `/ananta/` | **✅ PASS** | **`0.0000`** | `196.0ms` | `0px` | `0` |
| `/ko/ananta/` | **✅ PASS** | **`0.0000`** | `276.0ms` | `0px` | `0` |
| `/pokemon/` | **⚠️ WARN** | **`0.7193`** (`@768×1024 dark`) | `680.0ms` | `0px` | `0` |
| `/arc-raiders/` | **⚠️ WARN** | **`0.5431`** (`@768×1024 light`) | `392.0ms` | `0px` | `0` |

> **핵심 소견**:
> - `ANANTA`(`/ananta/`, `/ko/ananta/`)는 8매트릭스 전 조합 **`CLS 0.0000` · `LCP <= 276ms` · 오버플로 `0px`** 완벽 통과.
> - `/pokemon/`(`0.7193`) 및 `/arc-raiders/`(`0.5431`)는 태블릿(`768×1024`) 포함 CLS 개선이 필요 — 뮤즈 `181-B` 모바일/태블릿 3초 컷 고도화 시 `CLS < 0.05` 달성 여부를 즉시 재실측 예정.

---

## 2. 2단계 Feature Flag & 성장 SQL 게이트 (`tests/181c/`)
- **1차 KPI 게이트 불변식**: `첫 검색 브라우저 >= 200 AND 14일 KST 재검색률 >= 15%` 경계값(`199/25%`, `250/14.9%`, `200/15%`) 차단/허용 검증 통과.
- **`toggle_phase2_flags.py` / `analytics_growth_trend.sql`**: 피클 `181-A` 합류 시 `--dry-run` 기본값, `ugc_enabled_games`/`lfg_enabled_games` 격리, 순수 읽기 전용 `SELECT` 자동 검증 활성화.
- **Next.js 비활성 게임 UGC/LFG DOM 0건 & 403 차단**: 뮤즈 `181-B` 합류 및 네트워크 가능 환경 실서버 기동 시 최종 확인 예정.
