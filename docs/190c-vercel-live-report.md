# 190-C Vercel 실서버 라이브 검수 & `PR #336`·`#338` 결합 회귀 감사 보고서

- **작성 시각**: 2026-12-28 KST (Antigravity QA Lead)
- **기준 `source` HEAD**: `eac6b19`
- **결합 검증 대상**: `PR #338` (`190-A`, `36e5de2`) · `PR #336` (`188-B`, `193c94dd`) — *(뮤즈 `190-B` PR은 현재 미제출)*
- **핵심 판정**:
  - **`PR #338` (`190-A`)**: **✅ READY (결함 0건)** — 머지 CLEAN · `silver-palace` 신선도 경고(`SH6`/`SH7`) 완전 해소 · `SEO_RICH` `pass (0/0)` · `pytest 28/28 passed`
  - **`PR #336` (`188-B`)**: **⚠️ `eac6b19` 기준 리베이스 필요** — `nexa-164-165b.css` 주석 충돌 1블록 + `site/extra/silver-palace/index.html:1291` 잔존으로 `tests/188b` 1건 실패 (`5 passed, 1 failed`)
  - **Vercel 실서버 직접 접속**: **⚠️ 원격 샌드박스 네트워크 도달 불가** — 아래 교차 확인 근거 및 운영자 1줄 스모크 명령 제공

---

## 1. Vercel 실서버 라이브 스모크 점검 (`https://goldmir-95-github-io.vercel.app`)

### 원격 환경 도달 상태 투명 고지
- 본 원격 VM 및 내장 브라우저 샌드박스에서 `https://goldmir-95-github-io.vercel.app` 연결이 네트워크 터널 단계에서 도달 불가하여 `/api/health`, `/api/search/unified?q=ㅅㄱㅌ`, `POST /api/events/search` PII 차단, `/sitemap.xml`, `/robots.txt` 및 `390px`/`1280px` 실서버 응답은 **이 환경에서 직접 재관측하지 못했다**(허위 수치 미기재).

### GitHub 호스트 & 교차 근거 (실제 확인된 사실만 기록)
| 출처 | 확인 내용 | 비고 |
|---|---|---|
| GitHub Commit Status (`eac6b19`) | **`Vercel` = `success`** (`Deployment has completed` · `EjwdzFnLjpEJe562oEyiBHzRPMyz`) | 직접 확인 |
| GitHub PR Vercel Bot 코멘트 | `PR #336` Preview **`Ready`** (`4WinJ2EzfzXFVyddd5XUMC5cZ6JC`) · `PR #337` Preview **`Ready`** (`E1PACo9pE9UdbPuCkpC3vFgBJKuX`) | 직접 확인 |
| `PR #338` (`docs/190a-live-infra-status.md`) | `14:23 KST` `GET /api/health` → `HTTP 200`, `ok: true`, `status: "degraded"`(선택 12개 미입력), `mode: "production_ready"`, 핵심 env **6/6** 입력 완료(`supabase.configured: true`, `analytics.storage_ready: true`, `sheets.missions.configured: true`), `site.url_configured: false` | **`PR #338` 보고분 교차 인용 (본 환경 직접 재관측 아님)** |
| 선택 권장 env | `NEXT_PUBLIC_SITE_URL=https://goldmir-95-github-io.vercel.app` (독립 도메인 확정 전 Vercel 정본 URL 지정) | 운영자 설정 |

### 운영자 로컬/네트워크 가능 환경 1줄 실서버 검증 명령
```bash
NEXA_RUN_VERCEL_LIVE=1 python3 -m unittest tests/190c/test_190c_vercel_live_audit.py -v
```
- 위 명령은 `/api/health`, `/api/search/unified?q=ㅅㄱㅌ`, `POST /api/events/search` (이메일·전화·URL PII 3종 + `x-content-type-options`·`referrer-policy`·`x-frame-options` 헤더 확인), `/sitemap.xml`, `/robots.txt`를 일괄 검증한다.

---

## 2. `PR #336` (`188-B`) + `PR #338` (`190-A`) 격리 워크트리 결합 회귀 감사

### A. `PR #338` (`190-A`, `36e5de2`) 단독 검증 — **✅ READY**
- **머지**: `origin/source (eac6b19)` 기준 **CLEAN (충돌 0건)**
- **필수 검사 4종**: `build.py --clean` · `check_build.py` (**123p/162 HTML · 오류 0 · 경고 0**) · `run_js_tests.py` (**전체 PASS**) · `verify_images.py` (**허브 15종 · 이미지 18장 · 오류 0 · 경고 0**)
- **신선도 (`auto_refresh_stale_hubs.py --dry-run --json`)**: **`silver-palace` `SH6`/`SH7` (`due_soon`) 경고 완전 해소** (미존재 스크립트 `SH8` 2건만 유지)
- **리치 SEO (`audit_seo_schema_rich.py --json`)**: **`status: "pass", errors: 0, warnings: 0, infos: 2, min_html_pages: 162`**
- **테스트**: `tests/189a/test_189a_deliverables.py` (**23 passed**) + `tests/190a/test_190a_integration.py` (**5 passed**) = **28/28 passed (`0.32s`)**

### B. `PR #336` (`188-B`, `193c94dd`) 결합 검증 — **⚠️ 리베이스 필요**
임시 detached 워크트리에서 `PR #338` + `PR #336`을 결합했을 때 아래 **2건의 정합 이슈**를 포착했다:
1. **주석 전용 머지 충돌 (`site/static/css/nexa-164-165b.css`)**: 양쪽 모두 동일한 `@media (min-width:768px)` 블록을 삭제했으나 주석 문구(`187-release` vs `188-B`)가 달라 충돌 발생(CSS 규칙 차이 0).
2. **`tests/188b` 1건 실패 (`site/extra/silver-palace/index.html:1291`)**: Git 자동 머지가 `eac6b19`의 `#roster-grid { min-height: 820px; }`를 그대로 남기면서 `PR #336`의 `#roster-grid:empty` 규칙과 공존하여 **`SilverRosterClsTest.test_only_empty_state_reserves_height` FAIL** (`AssertionError: ':empty' not found in '\n  #roster-grid ' : #roster-grid`, **`5 passed, 1 failed`**).
   - **권장 조치**: 뮤즈가 `PR #336`을 `origin/source (eac6b19)` 위로 리베이스하면서 1291줄(`#roster-grid { min-height: 820px; }`)을 제거하거나 `190-B` PR에 깔끔히 통합.

### C. 결합 트리 전체 검증 (주석 충돌 임시 해소 후)
- **필수 검사 4종**: `check_build.py` (**123p/162 HTML · 0오류·0경고**) · `run_js_tests.py` (**PASS**) · `verify_images.py` (**0오류·0경고**)
- **테스트 요약**: `tests/177b` **7/7 passed** · `tests/189a` **23/23 passed** · `tests/190a` **5/5 passed** · `tests/188b` **5 passed / 1 failed** (위 1291줄 잔존)

### D. 결합 트리 9뷰포트 5회 반복 실브라우저 CLS/LCP 실측 (**9/9 PASS**)
| 경로 | 뷰포트 · 테마 | 판정 | CLS 최댓값 | 5회 실측값 | LCP 최댓값 | 오버플로 | `pageerror` |
|---|---|---|---:|---|---:|---:|---:|
| `/ko/` | `360×800 dark` | **✅ PASS** | **`0.0036`** | `[0.0036×5]` | `588ms` | `0px` | `0` |
| `/ko/` | `390×844 dark` | **✅ PASS** | **`0.0035`** | `[0.0035×5]` | `296ms` | `0px` | `0` |
| `/lol/` | `390×844 dark` | **✅ PASS** | **`0.0204`** | `[0.0204×5]` | `272ms` | `0px` | `0` |
| `/lol/` | `1280×800 dark` | **✅ PASS** | **`0.0374`** | `[0.0374×5]` | `416ms` | `0px` | `0` |
| `/tft/` | `390×844 dark` | **✅ PASS** | **`0.0314`** | `[0.0314, 0.0304, 0.0314, 0.0304×2]` | `348ms` | `0px` | `0` |
| `/tft/` | `1280×800 dark` | **✅ PASS** | **`0.0228`** | `[0.0228×5]` | `460ms` | `0px` | `0` |
| `/silver-palace/` | `360×800 dark` | **✅ PASS** | **`0.0028`** | `[0.0028×5]` | `220ms` | `0px` | `0` |
| `/pokemon/` | `768×1024 dark` | **✅ PASS** | **`0.0030`** | `[0.0021×2, 0.0028×2, 0.003]` | `468ms` | `0px` | `0` |
| `/arc-raiders/` | `768×1024 light` | **✅ PASS** | **`0.0000`** | `[0×5]` | `340ms` | `0px` | `0` |

---

## 3. `PR #337` 기준선 대비 Before / After 비교표 (`390×844`)

> 뮤즈 `190-B` PR이 아직 미제출 상태이므로 `PR #336 + PR #338` 결합 시점 수치는 `PR #337` 기준선과 동일하게 유지되고 있으며, 아래 목표치 해소 여부는 `190-B` 제출 즉시 재실측한다.

| 항목 | `PR #337` 기준선 (`eac6b19`) | `PR #336 + #338` 실측 | `190-B` 목표 | 현재 상태 |
|---|---|---|---|---|
| `/ko/` 총 높이 / 첫 카드 Y | `4,610px` / **`1,032px`** (`h1=774px`) | `4,610px` / `1,032px` | 첫 카드 `<= 480px` | ⏳ `190-B` 대기 |
| `/lol/` 총 높이 / `#champ-q` Y | `7,661px` / **`1,254px`** (첫 카드 `1,087px`) | `7,661px` / `1,254px` | `#champ-q <= 420px` | ⏳ `190-B` 대기 |
| `/arc-raiders/` 총 높이 | **`12,082px`** (`14.3×`) | `12,082px` | `<= 6,000px` | ⏳ `190-B` 대기 |
| `/silver-palace/` 총 높이 | `6,441px` | `6,441px` | 유지(`CLS < 0.05`) | ✅ `CLS 0.0028` |
| `/silver-palace/` `3줄 답변 복사` 깨짐 | **`1`건** (`onclick="copyText("..."`) | **`1`건** (미수정) | **`0`건** | ⏳ `190-B` 대기 |
| `/silver-palace/` `바로 교환 ↗` `href` 누락 | **`2`건** | **`2`건** (미수정) | **`0`건** | ⏳ `190-B` 대기 |
