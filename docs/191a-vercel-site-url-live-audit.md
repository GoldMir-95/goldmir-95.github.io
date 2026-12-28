# 191-A — Vercel `NEXT_PUBLIC_SITE_URL` 반영·재배포 및 실서버 검증 기록 (문서화 마감)

> **상태: 실서버 실행 완료 — 재실행 금지.** 이 문서는 2026-12-28 17:43 KST GitHub Issue #32 댓글([`#issuecomment-8144660538`](https://github.com/GoldMir-95/goldmir-95.github.io/issues/32#issuecomment-8144660538))과 193차 마스터 지시서(2026-12-28 18:06 KST)에 기록된 **이미 완료된 실측 사실**을 그대로 정리한 것입니다. 이 PR(브랜치 `feat/193a-search-aliases-coupons-seo-ctr`)에서는 Vercel 설정 변경·재배포·라이브 요청을 **다시 하지 않았고**, 비밀값·키 원문은 기록하지 않았습니다.
>
> - 기준 커밋: `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`
> - 대상: `https://goldmir-95-github-io.vercel.app` (Vercel Production · 191-A 실행 당시 소스 `eac6b199`)
> - 이 PR 변경 범위: `docs/191a-vercel-site-url-live-audit.md` · `tests/191a/` 뿐 (`site/**`·`scripts/**`·`nextjs-app/**`·`.github/workflows/**`·`dist/**` 무수정)

## 1. 실행 내역 (완료 · 재실행 금지)

| # | 항목 | 결과 |
|---|---|---|
| 1 | `NEXT_PUBLIC_SITE_URL` 환경변수 | `https://goldmir-95-github-io.vercel.app` 을 Vercel **`Config` · `Production`** 환경에 저장 완료 |
| 2 | Production 재배포 | **`Use existing Build Cache` 해제** 후 Production `Redeploy` 완료 (`Deployment created` → 신규 컨테이너 반영 확인) |
| 3 | 완료 보고 | 2026-12-28 17:43 KST Issue #32 댓글 `https://github.com/GoldMir-95/goldmir-95.github.io/issues/32#issuecomment-8144660538` |

## 2. `/api/health` 실측 (HTTP 200)

| 필드 | 실측값 |
|---|---|
| HTTP | **200** |
| `ok` | `true` |
| `site.url_configured` | `true` |
| `site.origin` | `"https://goldmir-95-github-io.vercel.app"` |
| `env.present` (핵심 7/7) | `GOOGLE_SERVICE_ACCOUNT_EMAIL` · `GOOGLE_PRIVATE_KEY` · `NEXA_MISSIONS_SHEET_ID` · `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `SUPABASE_SERVICE_ROLE_KEY` · **`NEXT_PUBLIC_SITE_URL`** — 이름 7개 모두 present(값은 기록·출력하지 않음) |
| `status` | `"degraded"` — 선택/2단계 변수(11개) 미입력 때문이며 `ok: true` 와 모순 아님 |
| `sheets.missions.cache.initialized` | `true` |
| `sheets.missions.cache.source` | `"cache"` |
| `sheets.missions.cache.rows_published` | **52** |
| `sheets.missions.cache.upstream_calls` | `1` |
| `sheets.missions.cache.last_event` | `"upstream_refresh_ok"` |
| `sheets.missions.cache.last_error_code` | `null` |

- 시트 52행 **LIVE VERIFIED**: `/sitemap.xml` 호출 직후 `/api/health` 에서 `source: "cache"`·`rows_published: 52`·`upstream_calls: 1`·`last_event: "upstream_refresh_ok"` 확인.
- `site` 필드는 `nextjs-app/src/app/api/health/route.ts` 가 `readSiteUrl() !== null` 과 `resolveSiteUrl()` 로 계산하며, `NEXT_PUBLIC_SITE_URL` 이 없을 때의 기본값은 `nextjs-app/src/lib/env.ts#DEFAULT_SITE_URL = "https://goldmir-95.github.io"` 입니다. 이번 실측에서 `site.origin` 이 vercel.app 으로 나온 것은 Production 에 저장한 값이 반영됐다는 증거입니다.

## 3. `/sitemap.xml` · `/robots.txt` 실측

| 항목 | 결과 | 실측 상세 |
|---|---|---|
| `/sitemap.xml` | **PASS** | **총 55 URL** · `localhost:3000` **0건** · `vercel.app` **55건** · Google Sheets `published` `/silver-palace/missions/*` **52건** 정상 노출 |
| `/robots.txt` | **PASS** | `Host: https://goldmir-95-github-io.vercel.app` / `Sitemap: https://goldmir-95-github-io.vercel.app/sitemap.xml` 일치 |

- **호스트 이원화 참고**: 이 55 URL 은 Next.js Production(vercel.app) 의 sitemap 입니다. 정적 GitHub Pages `dist/sitemap.xml` 은 별도로 **155 URL · 전부 `https://goldmir-95.github.io`** 이고 `config.json#site_origin` 도 `https://goldmir-95.github.io` 그대로입니다(이번 작업 무수정). 검색엔진 색인 목록은 [docs/193a-seo-ctr-pack.md](193a-seo-ctr-pack.md) 처럼 **canonical 호스트 기준**으로 다루고, vercel.app sitemap 은 canonical 호스트 결정 전까지 별도 호스트로 취급해야 합니다.

## 4. `/api/events/search` PII 3종 차단 실측

| PII 종류 | 입력 예 | 결과 |
|---|---|---|
| 이메일 | `test@example.com` | **HTTP 202** · `pii_blocked: true` · `stored: false` · `storage: "skipped"` |
| 전화 | `010-1234-5678` | **HTTP 202** · `pii_blocked: true` · `stored: false` · `storage: "skipped"` |
| URL | `https://evil.example/token` | **HTTP 202** · `pii_blocked: true` · `stored: false` · `storage: "skipped"` |

- **202 는 설계된 안전 폴백입니다** — `nextjs-app/src/app/api/events/search/route.ts` 주석·구현: 5xx 를 돌려주지 않고 `{ ok: true, stored: false, storage: ... }` 로 202 반환, PII 질의는 `pii_blocked: true`·`zero_result_query: null`·저장 건너뜀(`storage: "skipped"`). 원문 PII 도 응답에 반환되지 않습니다.

## 5. `/api/search/unified?q=ㅅㄱㅌ` 실측 — 부분 성공(데이터 미탑재)

| 항목 | 실측 |
|---|---|
| HTTP | **200** |
| `ok` | `true` |
| `took_ms` | **7.35ms** |
| 결과 | **0건** — `sources: missing` (정적 `data/**` 가 `nextjs-app/` 배포 루트에 복사되지 않음) |

- 엔진 자체는 응답(200·`ok: true`)하지만, Vercel 배포 루트 기준으로 `data/**` 정적 파일이 없어 검색 소스가 `missing` → 미션 52·캐릭터 20·LoL 173·TFT 덱 등이 색인되지 않습니다. **후속 조치 필요(이번 191-A 실행 범위 밖, 미실행):** Next.js 번들/배포에 `data/**` 를 포함(예: 빌드 단계 복사 또는 로더 경로 조정). 이 문서·[193a 검색 품질 감사](193a-sheets-search-quality.md)는 저장소 `data/**` 기준으로 측정했습니다.

## 6. `tests/190c/test_190c_vercel_live_audit.py` 메모 (PR #339 소유 · 이 PR 미수정)

191-A 실행 중 PR #339(`feat/190c-vercel-live-and-pr336-338-audit`)의 `tests/190c/test_190c_vercel_live_audit.py` 를 단독 실행해 다음을 확인했습니다.

1. **`test_live_vercel_endpoints` — FAIL(실제 동작은 정상)**: PII 3종 실측이 **HTTP 202** 인데 테스트가 `self.assertIn(status, (200, 400, 422), ...)` 로 202 를 허용하지 않아 실패했습니다. 202 는 §4 의 설계된 PII 안전 폴백이므로, **허용 상태 코드에 `202` 를 추가**하면 통과합니다(추가로 `pii_blocked is True`·`stored is False` 를 함께 검증하면 회귀 방지에 좋습니다):
   ```python
   # PR #339 tests/190c/test_190c_vercel_live_audit.py (test_live_vercel_endpoints)
   # before: self.assertIn(status, (200, 400, 422), ...)
   self.assertIn(status, (200, 202, 400, 422), f"Unexpected status {status} for PII query {pii_query}: {body[:120]}")
   if status == 202:
       payload = json.loads(body)
       self.assertTrue(payload.get("pii_blocked"))
       self.assertFalse(payload.get("stored"))
   ```
2. **나머지 정적 계약 테스트 2개는 저장소 루트 밖에서 단독 실행하면 `FileNotFoundError`** — `ROOT = pathlib.Path(__file__).resolve().parents[2]` 로 `nextjs-app/`·`config.json` 을 찾으므로 저장소 안(정상 체크아웃)에서 실행해야 합니다.

- 위 메모는 **PR #339 파일을 수정하지 않은 기록**입니다(`tests/190c/**` 는 이 PR 허용 범위 밖). PR #339 담당이 위 1줄 수정을 반영해야 합니다.

## 7. 정직한 한계 · 후속

- 이 PR(193-A 연속)은 191-A 실서버 작업을 **재실행하지 않았습니다** — Vercel env/재배포/라이브 호출 0건, 문서·정적 테스트만 추가.
- `/api/search/unified` 데이터 미탑재(`sources: missing`)는 **미해결** — Next.js 배포에 `data/**` 포함 필요.
- 191-A 가 설정한 `NEXT_PUBLIC_SITE_URL` 은 vercel.app 오리진이라 Next.js sitemap/canonical 이 vercel.app 을 가리키고, 정적 GitHub Pages(155 URL·goldmir-95.github.io)와 오리진이 다릅니다. **canonical 호스트 단일화 결정은 운영자 몫**으로 남깁니다.
- 비밀값·키 원문은 이 문서와 `tests/191a/` 어디에도 기록하지 않았습니다(이름만 나열).

## 8. 산출물

- `docs/191a-vercel-site-url-live-audit.md` (이 문서)
- `tests/191a/test_191a_live_audit_contract.py` — 위 실측 사실·재실행 금지 표기·비밀값 미기재·190c 202 메모를 정적 검증
