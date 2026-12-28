# [193-C] Vercel 실서버 `LIVE VERIFIED` 직접 교차 검수 & 회귀 0 감사 보고서

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **검수 대상**: `https://goldmir-95-github-io.vercel.app` (원격 VM에서 **직접 HTTP 도달 확인: `VERCEL_HTTP=200`**)
- **근거 JSON**: `reports/193c-vercel-cross-audit-evidence.json`
- **최종 판정**:
  - Vercel SEO / Google Sheets 52행 캐시 / PII 차단: **✅ LIVE VERIFIED**
  - `/api/search/unified`: **⚠️ 데이터 소스 미연결 (`sources: missing` 8/8)** — 배포 루트 `nextjs-app/` 내 정적 `data/**` 미복사 확인(별도 조치 필요)
  - `193-A` / `193-B` 신규 PR: 아직 미개설(개설 시 본 하네스로 회귀 재검증)

---

## 1. Vercel 실서버 직접 실측 결과 (피클 `191-A` Issue #32 교차 확인)

| 엔드포인트 | HTTP | 실측 결과 | 판정 |
|---|---:|---|---|
| `/sitemap.xml` | **`200`** | `total_urls: 55` · **`localhost:3000`: `0건`** · `vercel.app` 도메인: **`55건`** · `/silver-palace/missions/*`: **`52건`** | ✅ LIVE VERIFIED |
| `/robots.txt` | **`200`** | `Host: https://goldmir-95-github-io.vercel.app` · `Sitemap: https://goldmir-95-github-io.vercel.app/sitemap.xml` | ✅ LIVE VERIFIED |
| `/api/health` | **`200`** | `ok: true` · `site.url_configured: true` · 핵심 env **`7/7`** · `sheets.missions.cache`: `initialized: true`, `source: "cache"`, **`rows_published: 52`**, `upstream_calls: 1`, `last_event: "upstream_refresh_ok"`, `last_error_code: null` | ✅ LIVE VERIFIED |
| `/api/search/unified?q=ㅅㄱㅌ` | **`200`** | `ok: true` · `took_ms: 4.16ms` · `total: 0` · **8개 소스 전부 `status: "missing"`** | ⚠️ 후속 필요 |
| `/api/events/search` (PII `email`·`phone`·`url`) | **`202`** (3/3) | 3종 모두 `ok: true`, `query_norm: null`, **`pii_blocked: true`**, `zero_result_query: null`, `stored: false`, `storage: "skipped"` | ✅ PASS |

> **참고**: `/api/health`의 `status: "degraded"`는 선택/2단계 환경변수 11개(`GOOGLE_APPLICATION_CREDENTIALS`, `NEXA_ANANTA_SHEET_*`, `SUPABASE_JWT_SECRET`, `NEXA_OVERLAY_WEBHOOK_SECRET` 등) 미입력 상태 때문이다.

---

## 2. 정적 코드 계약 검증 및 `/api/search/unified` 원인 규명

1. **`nextjs-app/src/app/api/events/search/route.ts`**:
   - 라우트 설계상 PII 차단·빈 값·미저장 폴백 모두 **의도적으로 `HTTP 202`**를 반환한다(`return NextResponse.json(skipped, { status: 202, headers: NO_STORE })`).
   - 따라서 기존 `tests/190c/test_190c_vercel_live_audit.py`가 `(200, 400, 422)`만 기대한 것은 테스트 단언 불일치이며, 실제 서버 PII 차단은 정상 동작한다(`tests/193c/test_193c_vercel_cross_audit.py`에서는 `202`를 정상 계약으로 검증).
2. **`nextjs-app/src/lib/unified-search.ts` (`sources: missing` 8/8 원인)**:
   - `loadUnifiedDatasets`는 런타임 파일시스템에서 `data/game-data/silver-palace/missions.json`, `data/lol/solo-snapshot.json`, `data/tft/meta.json` 등 8개 정적 JSON을 동적 import(`node:fs/promises`)로 읽고, 없으면 정직하게 `status: "missing"`을 반환한다.
   - Vercel 프로젝트 Root Directory가 `nextjs-app/`이므로 상위 `../data/**` 파일이 서버리스 번들에 포함되지 않아 8개 소스가 모두 `missing`으로 떨어진다.
   - **권고 해결안**: Vercel 빌드 단계(`prebuild` 또는 `outputFileTracingIncludes`)에서 필요한 `data/**` 읽기 전용 JSON을 `nextjs-app/data/`로 복사하거나 통합 검색 인덱스를 빌드 산출물로 포함.

---

## 3. `193-A` / `193-B` 합류 현황 및 기존 3-PR 회귀 비고

- **3-PR(`#338 + #341 + #342`, 임시 병합 `538323a`) 회귀 결과**: `check_build` `0/0`, `verify_images` `0/0`, 9뷰포트 × 3 Playwright **9/9 PASS** (`max_cls <= 0.0374`, `fpErr 0`, `pageerror 0`).
- **`193-A` / `193-B`**: 점검 시점(`2026-12-28T09:16Z`) 기준 열린 PR 없음(최신 열린 feature PR = `#342`). 개설 즉시 `tests/193c`·`tests/194c` 결합 검증에 합류 가능.

---

## 4. 재현 명령

```bash
# 오프라인 / CI 검증
python3 -m unittest discover -s tests/193c -v

# Vercel 실서버 직접 재실측 포함
NEXA_RUN_VERCEL_LIVE=1 python3 -m unittest discover -s tests/193c -v
```
