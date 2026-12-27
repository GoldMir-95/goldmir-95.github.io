# 180-C 성장·색인 루프 & AI 티 0%·전환 UX 준비 보고서

- **작성 시각**: 2026-12-27 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `d6fb7c8`
- **선행 대기 트랙**: 피클 `180-A` (`export_gsc_indexing_urls.py`, `audit_zero_query_coverage.py`, `docs/180a-day14-kpi-decision-playbook.md`) · 뮤즈 `179~180-B` (전 허브 AI 티 0% 다이어트 · 3줄 복사 · ReportModal · Pin 영속성) — 현재 미제출, 게이트 선제 구축 완료.

---

## 1. 기준선 실측 결과 (`source` `d6fb7c8`)

| 항목 | 대상 | 실측 결과 | 판정 |
|---|---|---|---|
| **AI 티·내부 문구·1단계 KPI 노출 감사** | `site/extra/*/index.html` 전수 | 내부 KPI(`200명`·`15%`), 매출 목표(`1,000억`), `TODO(internal)` **0건** | ✅ PASS |
| **Canonical & 로컬 영속성 네임스페이스** | `config.json`, `site/static/js/*.js` | `https://goldmir-95.github.io` 정합 · `nexa:*` 버전드 키 확인 | ✅ PASS |
| **홈(`/ko/`) 8매트릭스 실브라우저 실측** | 360/390/768/1280px × 양테마 | `LCP max=316.0ms`, `ovf=0px`, `pageerror=0`, **`CLS max=0.2076 (@360×800 dark)`** | ⚠️ WARN (`179~180-B` 개선 타깃) |
| **피클 `180-A` 색인/0건 커버리지 왕복 검증** | `export_gsc_indexing_urls.py`, `audit_zero_query_coverage.py` | PR 미제출 (`tests/180c/` 자동 실행 훅 탑재 완료 — 합류 즉시 활성화) | ⏳ PENDING |

---

## 2. 뮤즈 `179~180-B` · 피클 `180-A` 합류 시 자동 검증 항목
1. `export_gsc_indexing_urls.py --dry-run`: `draft` URL 0건 · PII 0건 · `canonical` 100% 일치.
2. `audit_zero_query_coverage.py`: 기존 커버리지 중복 자동 필터링 정확도 확인.
3. 실브라우저 390/1280px: `/ko/` `CLS < 0.1` 해소, 3줄 복사 `canonical` 링크 무결성, `ReportModal` 키보드(`Esc`/포커스 트랩)·PII 경고, 내 게임 고정(Pin) 새로고침 영속성 확인.
