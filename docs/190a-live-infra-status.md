# 190-A — NEXA 라이브 인프라 4종 현황 체크리스트 (2026-12-28 KST)

> 190차 마스터 지시서(2026-12-28 14:15 KST) 통합 반영 · 189-A 작업을 190-A 로 통합 마무리(Draft PR 유지, 병합·운영 배포 안 함).
> 시각 기준: 2026-12-28 14:15~14:25 KST · **비밀값·키 원문은 이 문서에 적지 않습니다(변수 이름·존재 여부만).**
> 출처: 메인 에이전트가 전달한 190차 지시서 실측값 + 190-A 가 직접 `GET /api/health` 를 재확인한 값(14:23 KST).

## 1. 4개 인프라 체크리스트 (한눈에)

| # | 항목 | 상태 | 확인한 사실 (실측) | 남은 일 / 참고 |
|---|---|---|---|---|
| ① | **Vercel** 프로덕션 배포 | ✅ 배포 success | URL `https://goldmir-95-github-io.vercel.app` · 배포 `EjwdzFnLjpEJe562oEyiBHzRPMyz` · 2026-12-28 14:09 KST `success` · GitHub `source` 연동 · Root `nextjs-app` | 선택 env 12개 미입력(아래 표) · `ananta_missions` 미연결 |
| ② | **Supabase** `nexa-prod` | ✅ SQL 7종 실행 · RLS 12/12 | 프로젝트 `lrxavhbqmlkztlobpmma` (`ap-northeast-1`, Free) · SQL `001`·`143a`·`003`·`004`·`005`·`006`·`007` 실행 완료 · `public` 테이블 **12/12 `rls_enabled = true`** | `004` 의 `realtime.messages` 15줄만 소유자 권한 `42501` 로 주석 처리 → 2단계 오픈 시 대시보드에서 수동 추가 필요 |
| ③ | **Google Sheets** `NEXA missions` | ✅ 입력·공유·JWT 읽기 검증 | 시트 `NEXA missions (라이브 운영용)` ID `1LMmSqZqgjdQPjDAMnxrFzK9cBmh82xRG4gCbNybHGwk` · 탭 `missions` `A1:M53`(헤더 13열 + 검증 데이터 52행 `published`) · GCP `nexa-prod`(`nexa-prod-519104`) Sheets API 활성화 · 서비스 계정 `nexa-sheets-reader@nexa-prod-519104.iam.gserviceaccount.com` 뷰어 공유 완료 · JWT 서명 종단 읽기(`missions!A1:C3`) 검증 완료 | `ananta_missions` 시트는 미생성(선택) · 190-A 시드 20건은 시트에 아직 미반영(운영자 복붙 대기) |
| ④ | **검색엔진** (GSC · 네이버) | 🟡 제출 완료 · 재수집 대기 | Google Search Console `/sitemap.xml` 재제출 완료(2026. 12. 28., 기존 `가져올 수 없음` → 재수집 대기) · 네이버 서치어드바이저 `https://goldmir-95.github.io` 등록 완료 · 보안 인증서/HTTPS/사이트맵(`사이트맵이 등록되었습니다.`) 초록 체크 확인 | 색인 반영까지 대기 · 상위 20개 수동 색인은 운영자 몫 |

## 2. Vercel `env` 실측 (`/api/health` 2026-12-28 14:23 KST · HTTP 200)

- 응답 요약: `ok: true` · `status: "degraded"`(선택 항목 미입력 때문) · `mode: "production_ready"` · `version: "149-a"` · `time: "2026-12-28T05:23:15.353Z"`(14:23 KST)
- `supabase.configured: true` · `analytics.storage_ready: true` · `sheets.missions.configured: true` · `site.url_configured: false` (`origin: https://goldmir-95.github.io`)
- 헬스 요약 필드: `ok: true` · `status: "degraded"` · `sheets.missions.status: "credentials_present_live_unverified"`

| 구분 | 개수 | 변수 이름 (값 아님) | 비고 |
|---|---|---|---|
| **입력 완료 (핵심 6/6)** | 6 | `GOOGLE_SERVICE_ACCOUNT_EMAIL`, `GOOGLE_PRIVATE_KEY`, `NEXA_MISSIONS_SHEET_ID`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY` | `/api/health` `env.present` 실측 |
| **미입력 (선택/2단계 12)** | 12 | `GOOGLE_APPLICATION_CREDENTIALS`, `NEXA_MISSIONS_SHEET_TAB`, `NEXA_MISSIONS_SHEET_RANGE`, `NEXA_ANANTA_SHEET_ID`, `NEXA_ANANTA_SHEET_TAB`, `NEXA_ANANTA_SHEET_RANGE`, `NEXA_SHEET_CACHE_TTL_SECONDS`, `NEXA_SHEET_FETCH_TIMEOUT_MS`, `SUPABASE_JWT_SECRET`, `SUPABASE_AUTH_JWKS_URL`, `NEXA_OVERLAY_WEBHOOK_SECRET`, `NEXT_PUBLIC_SITE_URL` | `/api/health` `env.missing` 실측 · 탭/범위 기본값(`missions`/`missions!A1:M`)이 있어 필수는 아님 |

### `/api/health` 세부 상태

| 섹션 | 값 |
|---|---|
| `sheets.missions` | `configured: true` · `credentials_present: true` · `status: "credentials_present_live_unverified"` · `missing: []` · cache `initialized: false`(아직 라이브 읽기 전) |
| `sheets.ananta_missions` | `configured: false` · `status: "not_connected_mock_contract_only"` · `missing: ["NEXA_ANANTA_SHEET_ID"]` |
| `supabase` | `configured: true` · `missing: []` |
| `analytics` | `storage_ready: true` · `search_events_table: "search_events"` · `page_views_table: "page_views"` |

- 190-A 재확인: 14:23 KST `curl https://goldmir-95-github-io.vercel.app/api/health` → HTTP 200, 위 `env.present` 6 · `env.missing` 12 · `status: degraded` 일치.
- `degraded` 는 장애가 아니라 선택 변수 12개가 비어 있어서 나오는 정상 상태 표시입니다.

## 3. Supabase `nexa-prod` 상세

- 프로젝트 ID `lrxavhbqmlkztlobpmma` (Tokyo `ap-northeast-1`, Nano Free)
- 실행된 SQL **7종**: `001` · `143a` · `003` · `004` · `005` · `006` · `007` (`002` 결번 — 기존 순서)
  - `004`: `realtime.messages` 관련 15줄만은 소유자 권한(`42501`) 때문에 주석 처리 상태 — **2단계(UGC/LFG) 오픈 시 Supabase 대시보드에서 수동 추가** 필요.
- RLS 검증: `public` 테이블 **12/12 `rls_enabled = true`**.
- 비밀값(DB 비밀번호·service role key 등)은 볼트에 저장되어 있고 이 문서·로그에는 원문을 남기지 않았습니다.

## 4. Google Sheets 상세

- 제목 `NEXA missions (라이브 운영용)` · ID `1LMmSqZqgjdQPjDAMnxrFzK9cBmh82xRG4gCbNybHGwk` · 비공개(소유자 1명).
- 탭 `missions` — `A1:M53`: 헤더 13열(`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url, category, tip, likes`) + 데이터 52행(전부 `published`, `data/game-data/silver-palace/missions.json` 유래).
- GCP 프로젝트 `nexa-prod`(`nexa-prod-519104`) 에서 Google Sheets API 활성화 · 서비스 계정 `nexa-sheets-reader@nexa-prod-519104.iam.gserviceaccount.com` 에 **뷰어** 권한 공유 완료 · JWT 서명 종단 읽기(`missions!A1:C3`) 검증 완료.
- `ananta_missions` 탭/시트는 미생성(선택).
- 190-A 산출물 `docs/190a-silver-palace-sheets-seed.tsv`(20행: published 19 · draft 1)은 **아직 시트에 반영하지 않았습니다** — 운영자 복붙용이며, 반영 시 신규 6행 추가 + 기존 3행 교체(`docs/190a-silver-palace-sheets-seed-notes.md`).

## 5. 검색엔진 상세

| 엔진 | 상태 | 확인 내용 |
|---|---|---|
| Google Search Console | 🟡 재수집 대기 | `/sitemap.xml` 재제출 완료(2026. 12. 28.) — 이전 `가져올 수 없음` → 재수집 대기 |
| 네이버 서치어드바이저 | ✅ 등록 | `https://goldmir-95.github.io` 등록 · 보안 인증서/HTTPS/사이트맵(`사이트맵이 등록되었습니다.`) 초록 체크 |

## 6. 남은 일 (운영자/후속)

1. (선택) Vercel env 12개 중 필요한 것만 추가 — `NEXT_PUBLIC_SITE_URL`(독립 도메인 확정 시) · `NEXA_MISSIONS_SHEET_TAB`/`_RANGE`(기본값 사용 시 불필요) · 2단계용 `NEXA_ANANTA_*`·`SUPABASE_JWT_SECRET`·`SUPABASE_AUTH_JWKS_URL`·`NEXA_OVERLAY_WEBHOOK_SECRET`.
2. 2단계(UGC/LFG) 오픈 시: Supabase 대시보드에서 `realtime.messages` 15줄 수동 추가.
3. Google Sheets: 190-A 시드 20건 반영(추가 6 · 교체 3) · `ananta_missions` 는 필요해질 때 별도 생성.
4. 검색엔진: GSC 재수집 결과 확인 · 상위 20개 URL 수동 색인 요청.
5. 190-A 범위 밖(변경 금지): `site/**` · `scripts/build.py` · `nextjs-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` — 무수정.
