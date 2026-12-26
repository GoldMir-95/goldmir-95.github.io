# NEXA Next.js 이관 1단계 팩 (141-A 초안)

> **상태: 1단계 사전 설계 초안 · 운영 미연결(`wired_into_build: false`) · 실제 Google Sheets·Supabase·Vercel·Cloudflare 적용 없음**
> 런북: [`docs/141a-nextjs-supabase-sheets-runbook.md`](../../docs/141a-nextjs-supabase-sheets-runbook.md)
> 회귀 테스트: [`tests/141a/test_141a_migration_pack.py`](../../tests/141a/test_141a_migration_pack.py)

이 디렉터리는 정적 사이트(`site/` · `data/` · `scripts/build.py`) 밖에 새로 만든 **Next.js App Router 실서비스 이관 1단계 패키지**다.
기존 파일은 하나도 수정하지 않았고 `dist/**` 에도 포함되지 않는다.

## 파일 지도

| 파일 | 내용 |
|---|---|
| `.env.example` | 필요한 환경변수 **이름과 발급 위치만** (값 없음 · 비밀값 0) |
| `package.json` · `tsconfig.json` | 초안 패키지 메타(의존성은 optional peer — 앱에 옮길 때 설치) |
| `src/env.ts` | 환경변수 이름 단일 목록 · 공개/서버 전용 구분 · 서버 런타임 가드 |
| `src/site-config.ts` | `NEXT_PUBLIC_SITE_URL` · 운영 도메인(`OWN_HOSTS`) |
| `src/sheets/columns.ts` | 10열 `missions` · 18열 `ananta_missions` 열 계약 · 115-A 셀 직렬화(이스케이프) TS 포팅 · ANANTA 어휘 |
| `src/sheets/validate.ts` | 시트 값 → 행 디코드 → 검증 → **published 만** 공개(draft · 중복 slug · 검증 실패 제외) |
| `src/sheets/cache.ts` | 5분(300초) TTL 인메모리 Stale 캐시 · 실패 시 직전 정상 스냅샷 · 운영 로그(127-A `127a-ops-log-v1`) |
| `src/sheets/google-sheets.ts` | Google Sheets API v4 `values.get` 어댑터 · 환경변수 존재 여부만 확인 · 연결 전 `not_connected_mock_contract_only` |
| `src/sheets/missions.ts` | 실버 팰리스 `missions` 로더 (`getPublishedMissions`) · `MISSIONS_REVALIDATE_SECONDS = 300` |
| `src/sheets/ananta-missions.ts` | ANANTA `ananta_missions` 로더 · `/ananta/missions/[slug]` canonical/alternates/staticParams |
| `src/supabase/env.ts` | Supabase 공개/서버/마이그레이션 환경변수 가드(`NEXT_PUBLIC_` 금지) |
| `src/supabase/ingest.ts` | search_events · page_events **service_role INSERT 만**(서버 전용 · page_events append-only) |
| `src/supabase/rls-verify.ts` | 적용 순서 상수 · 역할×작업 기대 매트릭스 · RLS 검증 SQL 체크리스트 10종 |
| `src/app-router/segment-config.ts` | `revalidate = 300` 등 세그먼트 설정 계약 상수 |
| `src/app-router/examples/*.example.tsx` | `/silver-palace/` · `/ananta/missions/[slug]` 라우트 예시(운영 미연결) |

## 핵심 계약

1. **5분 ISR + Stale 폴백** — 라우트 `export const revalidate = 300`, 시트 캐시 TTL 300초.
   `age < 300` 이면 업스트림 호출 0(`cache_hit_fresh`), 만료 후 성공 `upstream_refresh_ok`,
   실패(타임아웃·5xx·형식 오류) 시 직전 정상 스냅샷 유지(`stale_cache_fallback`),
   콜드 스타트 실패는 빈 목록 + `cold_start_upstream_failure`(예외를 밖으로 던지지 않음).
2. **공개 규칙** — `status === "published"` 행만 노출. `draft` · 시트 전체에서 중복인 `slug` ·
   검증 실패 행은 제외. 헤더/행 구조가 깨지면 공개 목록을 비운다(fail closed).
3. **열 계약** — 실버 팰리스 10열 + 확장 3열(`category`·`tip`·`likes`) = 13필드,
   ANANTA 공통 10열 + 확장 8열 = 18필드. `aliases`·`open_world_elements` 는 `|`, `steps` 는 줄바꿈 구분 + 이스케이프.
   단일 출처는 `scripts/validate_missions_sheet.py` · `data/schemas/ananta-missions.schema.json` 이며
   `tests/141a` 가 기계 대조한다.
4. **수집은 서버에서만** — 브라우저는 Supabase 를 직접 호출하지 않는다. `service_role` 키는 서버 전용이며
   `page_events` 는 append-only(update·delete grant 없음).

## 아직 하지 않은 것

- 실제 Google Sheets 자격증명·시트 ID 로 조회한 적이 없다(`not_connected_mock_contract_only`).
- 실제 Supabase 프로젝트에 SQL 을 적용하거나 RLS 런타임을 확인하지 않았다(로컬 Postgres 없음).
- Vercel·독립 도메인·Cloudflare DNS 는 단계 문서만 있고 실제 연결·배포는 하지 않았다.
- 이 패키지는 아직 빌드·라우트에 연결되지 않았다(`wired_into_build: false`). 141-B 에서 앱 골격으로 옮긴다.
