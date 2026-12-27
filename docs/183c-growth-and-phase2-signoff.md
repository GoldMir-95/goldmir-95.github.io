# 183-C 성장·색인·2단계 확장 & 서브 허브 CLS 소탕 사인오프 보고서

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `d6fb7c8`
- **합류 완료 트랙**: 피클 **PR `#328` (`180-A`)** — 10-PR 그랜드 결합 **CLEAN (충돌 0건)** 확인.
- **미제출 대기 트랙**: 피클 `181~182-A` (`toggle_phase2_flags.py`, `check_subhubs_freshness.py`, `analytics_growth_trend.sql`, `182a`) · 뮤즈 `179~181-B` (모바일 CLS 4건 + `/pokemon/@768` + `/arc-raiders/@768` 해소).

---

## 1. PR `#328` (`180-A`) 실측 확인
- `scripts/export_gsc_indexing_urls.py`: `--format {tsv,json}`, `--strict`, `--limit`, `--as-of` 인터페이스 정상 탑재 확인 (`--dry-run` 대신 표준 출력/파일 출력 모드 사용 — `tests/183c/`에 `--format json --quiet` 계약 반영 완료).
- `scripts/audit_zero_query_coverage.py`: `--json`, `--out-json`, `--out-tsv`, `--max-new`, `--strict` 인터페이스 정상 확인.

## 2. 서브 허브 & 홈 CLS 소탕 현황표 (PR `#325` + `182-C` 합산)
| 경로 | 최신 실측 CLS | 상태 | 담당 트랙 |
|---|---:|---|---|
| `/ananta/` · `/ko/ananta/` | `0.0000` | **✅ PASS** | 완료 |
| `/lol/@1280` · `/tft/@1280` | `0.0003` · `0.0114` | **✅ PASS (`edb460c` 해소)** | 뮤즈 `177-B` 완료 |
| `/ko/@360` · `/ko/@390` | `1.0426` · `1.0406` (`source` 기준 `0.2076`) | **❌ HOLD** | 뮤즈 `179~180-B` |
| `/lol/@390` · `/tft/@390` · `/silver-palace/@360` | `0.8027` · `1.1411` · `0.6966` | **❌ HOLD** | 뮤즈 `179~180-B` |
| `/pokemon/@768 dark` · `/arc-raiders/@768 light` | `0.7193` · `0.5431` | **⚠️ WARN** | 뮤즈 `181-B` |

> 뮤즈 `179~181-B` 및 피클 `181~182-A` PR이 올라오는 즉시 재실측하여 최종 100% UNCONDITIONAL GO를 확정한다.
