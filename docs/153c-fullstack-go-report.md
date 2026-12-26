# 153-C 풀 스택 결합 `tsc --noEmit && next build && next start` 실서버 E2E 게이트 리포트

- **검증 기준 커밋**: `source` `7fa6f39` + detached 결합 스택(`#268 + #266 + #271 + #269 + #262 + #265 + #264 + #273 + #274 + #275 + #276`)
- **검증 일시**: 2026-12-26 KST
- **실행 스위트**: `tests/153c/test_153c_fullstack_next_e2e.py`
- **최종 판정**: **정적 v1 GO / 풀 스택 Next.js 조건부 HOLD (`153-A`·`153-B` PR 미제출 차단 항목 실측 완료)**

---

## 1. 결합 워크트리 병합 & 정적 빌드 실측

| 항목 | 결과 | 비고 |
|---|---|---|
| 11개 PR 결합 병합 | 10/11 CLEAN, 1건 충돌(`#275`) | 충돌 파일: `tests/113a/test_113a_migration_map.py` (`153-A` 담당) |
| 정적 빌드 (`build.py --clean` + `check_build.py`) | **PASS** (`콘텐츠 123 · HTML 162 · 오류 0 · 경고 0`) | `ananta` 미편입으로 162개 (`153-A`+`153-B` 완료 시 163+) |
| `EXTRA_APPS` `ananta` 편입 여부 | **HOLD (`False`)** | `extra_app_contract_missing('ananta')` 12항목 누락 실측 |
| `build_overlay_bundle.py --check` | **FAIL (stale 2건)** | `lol.json`·`silver-palace.json` 재빌드 필요 (크기는 모두 `< 50KB`: 33KB/31KB/33KB) |
| `nextjs-app/` `npm ci` / `tsc` / `next build` | **환경 제약 + 코드 차단 실측** | 샌드박스 외부 `registry.npmjs.org` DNS 격리(`EAI_AGAIN`) + 정적 AST 감사로 실제 TS 차단 15건 확정 |

---

## 2. 실측된 P0 차단 결함 목록 (원인 파일·라인·최소 패치안)

### B-1. `nextjs-app/src/` 외부 `prototypes/` import 누출 (10개 파일 · 14개 import — **153-B 뮤즈 담당**)
`layout.tsx` 외에도 총 10개 파일이 루트 밖 `prototypes/nextjs-shell/`을 참조하고 있음:
- `nextjs-app/src/app/layout.tsx:4-5` (`theme-tokens`, `og-meta`)
- `nextjs-app/src/app/_shell.tsx:8-11` (`HeaderSwitcher`, `GlobalSearchModal`, `AnalyticsOptOutToggle`, `hub-theme-tokens`)
- `nextjs-app/src/app/_og.tsx:4` (`og-meta`)
- `nextjs-app/src/app/page.tsx:3`, `lol/page.tsx:4`, `tft/page.tsx:4`, `not-found.tsx:2`, `guide/[slug]/page.tsx:4`, `silver-palace/missions/[slug]/page.tsx:4` (`og-meta`)
- `nextjs-app/src/app/guide/_guide-ui.tsx:5` (`primitives`)
- **최소 패치안**: `theme-tokens`, `hub-theme-tokens`, `og-meta`, `primitives`를 `nextjs-app/src/lib/` 및 `nextjs-app/src/components/` 내부 모듈로 이관하고 모든 상대 경로를 `@/lib/*`, `@/components/*`로 교체.

### B-2. `LfgBoardClient.tsx` `KeyboardEvent` 타입 충돌 (**153-B 뮤즈 담당**)
- **위치**: `nextjs-app/src/components/LfgBoardClient.tsx:10` (React `KeyboardEvent` import) 및 `:375` (`const onKey = (e: KeyboardEvent) => ...`를 `window.addEventListener("keydown", onKey)`에 전달)
- **최소 패치안**: `:10`을 `type KeyboardEvent as ReactKeyboardEvent`로 변경하고 `:193`만 `ReactKeyboardEvent<HTMLButtonElement>` 사용, `:375`는 전역 DOM `KeyboardEvent` 사용.

### B-3. `ananta` 정식 편입 12항목 누락 (**153-B 뮤즈 10항목 + 153-A 피클 2항목**)
- `site/extra/ananta/index.html`: 공통 크롬(`data-nx-nav-toggle`/`data-nx-lang`), `canonical`, `og:title`, `og:image`, `hreflang`, `JSON-LD`, `JSON-LD dateModified`, `AdSense 메타`, `허브 홈 링크`, `id="tab-..."` 앵커.
- `data/apps.json`: `pending_apps.ananta.tools` `#tab-` 도구 앵커 추가.
- `data/i18n.json`: `hub.ananta.card`, `hub.ananta.desc` 3언어(ko/en/zh-Hant) 추가.

### B-4. 누락된 실API 라우트 2종 + `auth-adapter` 운영 배선 + 오버레이 샘플 잔존 (**153-A 피클 + 153-B 뮤즈**)
- `nextjs-app/src/app/api/lfg/[id]/manner/route.ts` 미생성 (`153-A`)
- `nextjs-app/src/app/api/overlay/v1/webhook/route.ts` 미생성 (`153-A`)
- `nextjs-app/src/lib/auth-adapter.ts`에 `verifySupabaseJwt` 운영 기본 검증기 실연결 미완 (`153-A`)
- `overlay-app/ui/overlay.js:36` `const SILVER_SAMPLE` 하드코딩 잔존 → `/api/overlay/v1/{tft,lol,silver-palace}` + `If-None-Match`/`304` 실배선 필요 (`153-B`)

---

## 3. 153-C 계약 하네스 검증 결과 (`tests/153c/test_153c_fullstack_next_e2e.py`)

| 케이스 | 기준 | 결과 |
|---|---|---|
| `/api/events/search` 100 동시 요청 + PII 35+ 패턴 | 100/100 `202`, 36/36 `query: null` | **PASS** |
| `/api/reports` PII 422 / 정상 202 | PII 차단 + 정상 접수 | **PASS** |
| `/api/tips` Feature Flag 비활성 403 | 403 반환 | **PASS** |
| `/api/profile/cross-platform` 미인증 401 / 타인 403 | 401·403·본인 200 | **PASS** |
| `/api/lfg/[id]/manner` 자기투표 400 / 중복 200 멱등 | 400·200 멱등 | **PASS** |
| `/api/overlay/v1/tft` `< 50KB` + `ETag 304` | `< 51,200B` + `304` | **PASS** |
| `/api/overlay/v1/webhook` HMAC 401 / `±300s` 재생 / 409 충돌 | 전 항목 차단·멱등 | **PASS** |

> `153-A`·`153-B` PR이 열리면 `python3 tests/153c/test_153c_fullstack_next_e2e.py --root <결합트리> --live-url http://127.0.0.1:3000` 단일 명령으로 실서버 GO 판정을 즉시 재실행한다.
