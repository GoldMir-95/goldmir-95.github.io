# 177-A — 런칭 직후 72시간 운영 모니터링 & 긴급 대응 플레이북 (T+0h ~ T+72h)

> **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` · **작성**: 2026-12-27 KST · 177-A (Draft PR · Issue #32)
> **성격**: 런칭(운영 배포) 직후 **T+0h ~ T+72h** 동안 운영자가 그대로 따라 하는 읽기 전용 점검 루틴과 장애 대응 트리거. 이 문서는 **아무것도 실행하지 않았다**(운영 배포·SQL 실행·로그 조회 0건).
> **짝 문서**: 최종 병합 순서·선행 체크는 `docs/177a-master-merge-runbook-vfinal.md`, Supabase 백업·롤백·Sheets 장애 복구는 `docs/174a-supabase-backup-and-rollback.md`.
> **비밀값 규칙**: 키·비밀번호·JWT·개인키 **값**을 이 문서·채팅·커밋·PR·로그에 남기지 않는다(이름과 발급 위치만).

---

## 0. 표기 규칙 — 실측 / 운영 기준(제안) / 미확인을 섞지 않는다

| 표기 | 뜻 |
|---|---|
| **[실측]** | 저장소 파일·스크립트를 2026-12-27 KST 에 실제로 읽거나 실행해 확인한 값. 명령·경로·임계치는 파일 근거가 있다 |
| **[문서 근거]** | 저장소 문서(`docs/*.md`·SQL 주석)에 적힌 값 — 같은 기준선(`d6fb7c82`)의 문서이지만 **운영 환경에서 실행 확인은 안 됨** |
| **[운영 기준(제안)]** | 저장소에 수치 임계치가 **없어** 이 플레이북이 운영 편의를 위해 제안하는 기준. **공식 기준 아님 · 미검증** — 운영자 승인으로 조정한다 |
| **[미확인]** | 저장소에 근거가 없거나 운영 접속 정보가 없어 확인할 수 없는 항목. 수치를 지어내지 않고 `null`/미확인으로 둔다 |

- **추측 수치 0건**: 이 문서의 모든 숫자는 위 표기 중 하나로 분류된다. 운영 DB 적용 여부·Vercel 로그 실값·KPI 실값은 **아직 미확인**이다 — 실제 점검 때 채운다.
- **운영 상태 미확인(문서 근거)**: `docs/174a-supabase-backup-and-rollback.md` §0 에 "저장소의 마이그레이션(001·003·004·005·006)과 리포트 SQL 은 전부 **Draft / 제안 단계**다. 실제 Supabase 프로젝트에 적용된 이력이 없고, 저장소 안 어디에도 운영 DB 연결 정보가 없다", "실제 Postgres/Supabase 실행은 미검증" 이라고 명시돼 있다. Vercel 프로젝트·도메인·환경변수도 저장소 문서상 "아직 실제 적용 0"(150-A·155-A). → 이 플레이북은 **런칭 승인 후 실제 점검할 때** 쓴다.
- **읽기 전용 원칙**: 아래 모든 명령은 SELECT·GET·로컬 스크립트(쓰기 없음·`--dry-run`)뿐이다. 시트 쓰기·DB 쓰기·재배포·롤백은 **운영자 승인 후에만** 한다.

---

## 1. 한눈에 보는 72시간 타임라인

| 시각 (KST 기준) | 무엇을 | 도구 / 명령 | 정상 신호 |
|---|---|---|---|
| **T+0h** (배포 직후 0~15분) | 배포 성공·스모크 2종·정적 폴백·KPI 노출 0 | `verify_live_deployment.py` · `day1_launch_verify.py` · `curl` 스모크 · `tests/161c` 게이트 | 5/5 · 7/7 · 200 · 노출 0건 |
| **T+0h ~ T+1h** | Vercel 로그 첫 점검 (5xx / 429 / 레이턴시) · `/api/health` | Vercel Dashboard → Logs · `GET /api/health` | 5xx 0 · `/api/health` `ok:true` `status:ok` · 429 = 정책 내에서만 |
| **T+1h ~ T+6h** | 첫 Supabase 분석 (`analytics_day1.sql` 5종) · 첫 `auto_refresh_stale_hubs.py --dry-run` | SQL Editor · 스크립트 | 5섹션 출력 · stale 없음(실버 `due_soon` 확인) |
| **매 6시간** (T+6h·12h·…·72h) | 경량 스모크 + Vercel 5xx/429 스캔 | `day1_launch_verify.py`(또는 curl) · Vercel Logs | T+0h 와 동일 |
| **매일 09:00** (T+24h·48h·72h) | Day 1 리포트 → **0건 검색어 당일 시트 반영** · 신선도 dry-run · 주간 원페이지 SQL | `analytics_day1.sql` → `export_zero_query_drafts.py` → Sheets · `analytics_weekly_executive.sql` · `auto_refresh_stale_hubs.py --dry-run` | 시트 `status=draft` 추가 · 신선도 fresh/due_soon · KPI `PENDING_DATA` 정상 |
| **T+24h / T+48h / T+72h** | 72시간 누적 요약(§11 템플릿) · 실버 팰리스 수동 갱신 확인 | 이 문서 §11 | 미해결 트리거 0 |
| **T+72h 종료 후** | 일상 운영(주간 KPI·신선도 주기)으로 전환 | `analytics_weekly_executive.sql` W7/W14 | — |

> 시각은 **Asia/Seoul(KST)** 달력일 기준. `analytics_*` 의 창은 KST 반열린 구간(`at time zone 'Asia/Seoul'`, UTC+9 고정)이다 **[실측 · SQL]**.
> **[실버 팰리스 주의 — 실측]** 2026-12-27 기준 데이터 기준일 `2026-12-15` · 경과 12일 · **14일 stale 경계까지 2일 남음(due_soon)** → **2026-12-29 에 14일 도달**. 런칭 72시간 안에 이 경계를 넘으므로 §7 의 매일 dry-run 과 수동 갱신을 반드시 실행한다.

---

## 2. T+0h — 배포 직후 0~15분 (필수 1회)

### 2-1. 배포 상태 확인

- **정적(GitHub Pages)**: `source` 로의 push 가 `.github/workflows/deploy-pages.yml` 을 돌린다 — `prepare-pages` → `deploy` 가 초록인지 확인(`gh run list -R GoldMir-95/goldmir-95.github.io --limit 5` — [문서 근거] `.github/workflows/deploy-pages.yml`). 실패하면 배포를 재실행하고, 직전 정상 커밋으로 되돌릴 수 있다(`main` 은 배포본 보존용 — **[실측]** 저장소 운영 기록).
- **Next.js(Vercel)**: Vercel Dashboard → Deployments → 최신 Production 이 `Ready` 인지 확인. **환경변수 변경은 새 Deployment 부터 적용**되므로 env 를 바꿨으면 Redeploy 한다 **[문서 근거: docs/150a-launch-runbook.md §4]**.

### 2-2. 스모크 2종 (읽기 전용 GET · 배포 완료 직후 1회, 이후 매 6시간)

```bash
# ① 5묶음 게이트 — /api/health · sitemap/robots · 허브 JSON 5종 · PII 차단 · 오버레이 3종(50KB·ETag·304)
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io
python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io --json

# ② 7경로 Day-1 스모크 — robots · sitemap · /api/health · /ko/ · /silver-palace/ · /tft/ · /lol/
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io
python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io --timeout 10 --json
```

- **[실측 · 스크립트 옵션]** `verify_live_deployment.py`: `--url`(필수) · `--timeout`(요청 1건, 기본 3.0초) · `--budget`(전체 마감 예산, 기본 10.0초) · `--json`. 종료 코드 0=전부 PASS · 1=하나라도 FAIL · 2=사용법/URL 오류. 오버레이 3종은 **51,200B 미만** 기준 **[실측 · 문서 154-A]**.
- **[실측 · 스크립트 옵션]** `day1_launch_verify.py`: `--url`(필수) · `--timeout`(전체 예산, 기본 10초) · `--json` · `--user-agent`. 7/7 PASS = exit 0 · 실패 = 1 · 사용법 = 2. 공개 연락처 `goldmir100@gmail.com` 1개만 PII 예외 **[실측 · 스크립트]**.
- **정적 GitHub Pages 호스트**에서는 `/api/health`·`/api/overlay/v1/*`·`/api/events/search` 가 404 다 — 그때는 아래 폴백 스모크로 판정한다 **[문서 근거: 170-A §8]**.

```bash
for p in / /ko/ /lol/ /tft/ /silver-palace/ /ananta/ /sitemap.xml /robots.txt; do
  curl -sS -o /dev/null -w "$p %{http_code}\n" "https://goldmir-95.github.io$p"
done
python3 scripts/verify_full_release_gate.py --require-all
```

### 2-3. `/api/health` 확인 (Next/Vercel 트랙)

```bash
curl -sS https://<운영도메인>/api/health | python3 -m json.tool
```

- 봐야 할 필드 **[실측 · 174-A §6.3]**: `ok:true` · `status:"ok"`(degraded 면 `env.missing` 확인) · `mode:"production_ready"|"fallback_safe"` · `sheets.*.cache.last_event` · `supabase.configured` · `analytics.storage_ready` · `site.url_configured`.
- `status:"degraded"` = `env.missing` 비어 있지 않음(환경변수 누락). `mode:"fallback_safe"` = Supabase/시트 미준비(장애와 구분: `env.missing`·`sheets.*.configured` 확인).

### 2-4. 내부 KPI·1단계 수익화 노출 0건 **재확인** (T+0h 필수 · T+24h/48h/72h 반복)

- 대상: 공개 HTML 전 페이지. 금지 노출 토큰 6종 **[실측 · `tests/161c/test_161c_day1_live_gate.py` `FORBIDDEN_DAY1_EXPOSURES`]**:
  `ugc_enabled_games` · `internal_kpi` · `일 방문자 200명` · `재방문율 15%` · `월 매출 1,000억` · `프리미엄 정기결제`
- 내부 KPI 수치 **[문서 근거: 143-A · 160-A · 172-A]**: 첫 검색 브라우저 **200명**, 14일 KST 재검색률 **15.0%** (199 FAIL/200 PASS · 14.9 FAIL/15.0 PASS · null `PENDING_DATA`).
- **실행(운영 도메인 게이트)**: `tests/161c` 의 Day-1 게이트로 6경로(`/robots.txt`·`/sitemap.xml`·`/ko/`·`/silver-palace/`·`/tft/`·`/lol/`)의 HTTP 200 · canonical · JSON-LD · **노출 0건** 을 함께 본다 **[문서 근거: 161-C]**:

```bash
python3 tests/161c/test_161c_day1_live_gate.py --base-url https://goldmir-95.github.io
```

- **로컬 빌드(`dist/**`)에서도 0건 확인(실측 · 2026-12-27 결합 트리 빌드 기준)**:

```bash
grep -rlnE 'ugc_enabled_games|internal_kpi|일 방문자 200명|재방문율 15%|월 매출 1,000억|프리미엄 정기결제' dist --include='*.html'   # 출력 0줄이어야 함
```

- **[실측]** 2026-12-27 결합 트리 `dist/` HTML 전수 grep → **0건**(161-C 기존 실측 6/6 PASS · `0건`). 177-C 177c 사인오프도 `site/extra/*/index.html` 전수 스캔 **0건** PASS 로 기록.
- **[미확인]** "1단계 수익화 조건" 자체의 단일 수치 정의는 저장소 문서에서 확인되지 않는다 — 저장소는 **"1단계 수익화/내부 KPI 노출 0건" 게이트(위 6토큰)** 로만 확인한다. 별도로 정해 둔 수익화 조건이 있다면 운영자 문서가 우선이다.
- **보는 곳**: 공개 페이지(HTML)뿐 아니라 공유 OG 메타·JSON-LD 에도 같은 토큰이 없는지 위 grep 범위(`dist --include='*.html'`)가 덮는다. 하나라도 나오면 **즉시 P0**(§9 트리거 G: 공개 노출 회수 → §9 롤백).

---

## 3. Vercel 로그 · 5xx · 429 · 레이턴시 점검 (T+0h~T+1h · 매 6시간 · 비상시 상시)

### 3-1. 어디서 보나

- **이 저장소의 Next.js 라우트는 Vercel 배포에서만 동작한다** — 정적 GitHub Pages 는 `/api/*` 404 **[문서 근거: 170-A §4·§8]**. Vercel 프로젝트는 저장소 `GoldMir-95/goldmir-95.github.io` 의 `nextjs-app` 루트 · Production Branch `source` **[문서 근거: 155-A §3]**.
- Vercel Dashboard → Project → **Logs**(실시간/과거) · **Deployments → 최신 Production → Build/Function 로그** · **Observability**(있으면 Function Duration·Errors). CLI 가 설치·링크된 환경이면 `vercel logs <deployment-url>` 도 쓸 수 있다 — **[미확인]** 이 저장소 문서에는 `vercel logs` 사용 기록이 없다(문서에 있는 Vercel CLI 명령은 `vercel rollback <deployment-url>`·`vercel promote <deployment-url>` — 150-A §4).
- **인스턴스 주의**: 레이트 리밋 저장소는 **메모리(서버 인스턴스 단위)** 다 — Vercel 인스턴스마다 버킷이 따로 생기므로 로그의 429 수는 인스턴스 합산으로 본다 **[실측 · `nextjs-app/src/lib/rate-limit.ts` 주석]**.

### 3-2. 봐야 할 라우트와 정상/비정상 응답 계약

| 라우트 | 정상 응답 | 429 정책 **[실측 · 코드]** | 비정상으로 볼 것 |
|---|---|---|---|
| `POST /api/events/search` | **202** `{ok:true, stored, storage}` — Supabase 미설정·503·타임아웃도 5xx 아님 (**202 안전 폴백**) | `events_search` **120/분** · 429 + `Retry-After` + `X-RateLimit-*` | 5xx(`fail(500,"internal_error")` 1곳뿐 — 예상 밖 예외), 429 급증 |
| `POST /api/events/pageview` | **202** `{ok, stored, storage}` — UA 원문·IP 미저장 · `device_class` 4값(`mobile`·`tablet`·`desktop`·`unknown`) | **레이트 리밋 없음**(코드에 429 없음) | 5xx, 400 인플레이션, 429 가 보이면 다른 계층(프록시) 문제로 확인 |
| `GET /api/search/unified` | **200** `{ok, …}` (엔진) · `limit` 기본 20/최대 50 | 자체 리미터 **분당 30 · 일당 3000** · 429 `rate_limited` + `Retry-After` | 5xx, `<100ms` 계약 위반(176-C) |
| `GET/PUT /api/alerts/preferences` | 200 · 400(금지 필드·PII) · 401 · 413 · **503 `storage_not_configured`/`storage_error`(fail-closed)** | **레이트 리밋 없음**(코드에 429 없음) | 5xx, 503 지속(DB 미적용·설정 누락) |
| `GET /api/health` | 200 JSON `ok:true` (업스트림 호출 0) | — | 5xx, `ok:false`, `status:"degraded"` |
| `/api/overlay/v1/{tft,lol,silver-palace}` | 200 JSON < **51,200B** · ETag · `If-None-Match` → **304** · 미지원 게임 **404** | — | 5xx, 크기 > 50KB |
| `POST /api/reports` · `GET/POST /api/tips` · `GET/POST/PATCH /api/lfg` | 계약대로 200/201/4xx | `reports` **20/분** · `tips_read` **120/분** · `tips_write` **30/분** · `lfg_read` **120/분** · `lfg_write` **30/분** · `lfg_join` **60/분** | 5xx |

- **[실측 · 168-A]** `#307` 은 `events/search`·`reports`·`tips`·`lfg` 4라우트에만 레이트 리밋·보안 헤더(`X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` · `X-Frame-Options: DENY` · `Permissions-Policy` · `X-DNS-Prefetch-Control: off`)를 붙였다. `pageview`(#319)·`alerts/preferences`(#321)는 **자체 레이트 리밋이 없다** — 이 라우트에서 429 가 보이면 Vercel/프록시 계층 또는 다른 설정을 확인한다.
- **로그엔 PII 가 없어야 한다** — 라우트는 원문 UA·IP·검색어 원문을 로그에 남기지 않는다. 로그에 이메일·전화·IP 가 보이면 §9 트리거 G.

### 3-3. 5xx · 429 · 레이턴시 판정 기준

**[운영 기준(제안) — 저장소에 수치 임계치 없음 · 공식 아님]** 아래는 이 플레이북의 제안이다. 실제 기준은 운영자가 정한다.

| 항목 | 관찰 | 운영 기준(제안) | 넘으면 |
|---|---|---|---|
| **5xx** | Vercel Logs 에서 status ≥ 500 (경로별 15분 구간) | `events/search`·`pageview`·`search/unified`·`health` 에서 **5xx 1건이라도 나오면 조사**, 15분 내 **≥3건 또는 비율 ≥1%** → 장애 | §9 트리거 A |
| **429** | 경로별 429 비율 · `Retry-After` 분포 | 정책 한도 안에서 간헐적이면 정상(봇·재시도 포함). **같은 키가 지속적으로 429** 또는 정상 트래픽 구간에서 429 비율 ≥5% → 확인 | §9 트리거 F |
| **레이턴시** | Vercel Function Duration / p95 (있으면) | 저장소 문서 임계치 없음 — 제안: **p95 > 1,000ms** → 조사, **> 3,000ms** 또는 타임아웃 발생 → 장애. `verify_live_deployment --budget 10` 초과도 FAIL 신호 | §9 트리거 A |
| **콜드 스타트·함수 오류** | Function Errors / Timeout | 1건이라도 원인 확인(무한 재시도·환경변수 누락) | §9 트리거 A·D |
| **LCP / CLS** | 실브라우저 측정(175-C·176-C) | **[문서 근거]** LCP **< 2.5s** · CLS **< 0.1** (159-C·161-C 기준). 177-C 실측 LCP 최대 1,024ms. ⚠ **뮤즈 174-B 미제출 CLS 5대 회귀**(`/lol/@390` 0.6758 · `/silver-palace/@360` 0.6513 · `/tft/@390` 0.4076 · `/tft/@1280` 0.1725 · `/lol/@1280` 0.1410)는 **미해소** — 런칭 전 `docs/177a-master-merge-runbook-vfinal.md` §6-2 해소 확인 | §9 트리거 H |

- **[문서 근거]** 오버레이 3종 예산 < 50KB(51,200B) · `verify_live_deployment.py` 전체 예산 기본 10초 · 429 시 `Retry-After`(초) + `X-RateLimit-Limit/Remaining/Reset`.
- **무엇을 기록하나**: 15분 구간별 5xx 건수·429 건수·최대 Function Duration 을 §11 템플릿에 남긴다(값은 로그에서 읽어 적는다 — 지어내지 않는다).

---

## 4. Supabase 분석 — `analytics_day1.sql` · `analytics_weekly_executive.sql` 점검

### 4-1. 먼저 확인: DB 적용 상태 **[미확인]**

- 174-A 문서 기준 **저장소 마이그레이션은 Draft·실제 Supabase 적용 이력 없음**이다. SQL Editor 에서 테이블이 없어 오류가 나면 ① 운영 DB 적용 여부를 먼저 확인(운영자) ② 적용 순서는 `docs/177a-master-merge-runbook-vfinal.md` §9 (`001 → 143a → 003 → 004 → 005 → 006 → 007` · `002` 결번) ③ 백업은 174-A §2.
- 읽기 전용 SQL 이므로 SQL Editor 에서 실행해도 쓰기는 0이다. **운영자(프로젝트 owner `postgres`) 계정으로 실행**한다.

### 4-2. `analytics_day1.sql` — 1일차 5종 리포트 (매일 09:00 KST · T+1h 첫 실행)

- 파일: `docs/160a-day1-ops-kit/analytics_day1.sql` — **SELECT 1문** · INSERT/UPDATE/DELETE/DDL 없음 **[실측 · 160-A]**.
- 실행: Supabase → **SQL Editor → New query** → 파일 전체 복사·붙여넣기 → **Run** → 결과표 1개(`section` · `row_no` · `data` jsonb)에 5종. 기준일 기본 **KST 오늘**(`(now() at time zone 'Asia/Seoul')::date`) — 특정 날짜는 `params` CTE 한 줄을 `select date '2026-12-28' as report_date` 처럼 바꾼다 **[문서 근거: 160-A README]**.

| section | 내용 | 핵심 열 | 72시간 안에서 읽는 법 |
|---|---|---|---|
| `1_daily_uv_pv` | 일별 UV/PV 14일(KST · 빈 날 0) · 모바일 비중 | `kst_date` `pv` `uv` `mobile_share_pct` `mobile_note` | `mobile_share_pct` 는 **항상 null**(001 에 기기 컬럼 없음 · 006 `device_class` 추가됐지만 이 SQL 은 아직 미반영) **[실측 · SQL·006]** |
| `2_referrer_channels` | 유입경로 6채널(`google` `naver` `dcinside` `arca_live` `direct` `utm`) + `internal` `other` (8행 고정) | `channel` `page_views` `unique_browsers` `share_pct` | 첫날은 `direct`·내부 비중이 높을 수 있음(정상) |
| `3_top_guides` | 인기 공략 TOP 20 (3언어 slug 합산) | `rank` `guide_slug` `views` `unique_browsers` `last_view_kst` | 0행이면 트래픽 없음 |
| `4_zero_result_queries` | **결과 0건 검색어 TOP 20** (실측 `results=0`, 1자 제외, PII 마스킹) | `rank` `query_norm` `n` `zero_results` `zero_rate_pct` `last_kst` `zero_then_researched` | **§6 시트 반영의 입력** — 매일 이 섹션을 내보낸다 |
| `5_research_rate_cohort` | 14일 KST 재검색률 코호트 + 첫 검색 브라우저 KPI (9행) | `metric` `value` `threshold` `verdict` `note` | **런칭 1~2일차 `zero_result_events=0` · `researched_rate_pct=null` → `verdict=PENDING_DATA` 가 정상** — 0% FAIL 로 읽지 않는다 **[문서 근거: 160-A]** |

- KPI 판정 규칙 **[문서 근거: 143-A·160-A]**: `first_search_browsers ≥ 200` PASS / `< 200` FAIL(199 FAIL·200 PASS) · `researched_rate_pct ≥ 15.0` PASS / `< 15.0` FAIL / null `PENDING_DATA`(14.9 FAIL·15.0 PASS) · 관찰 기간 = 0건 검색일 **+1일 00:00 ~ +14일 23:59:59 KST** · 관찰 완료 ⇔ `first_seen ≤ report_date − 14` · `is_test=true` 제외.

### 4-3. `analytics_weekly_executive.sql` — 운영자 주간 원페이지 종합 리포트 (T+24h·48h·72h · 이후 매주)

- 파일: `nextjs-app/supabase/analytics_weekly_executive.sql` (#311 172-A · **SELECT 6문** · DML/DDL 0 · `select *` 0 · PII 마스킹) **[실측 · 172-A]**.
- 실행: SQL Editor 에서 **`$1::date` 를 리터럴 날짜로 치환**해 실행한다 — 예: `date '2026-12-27'` (기준일 **D**, KST 달력일) **[문서 근거: 172-A §3.1]**.
- 창 규칙 **[실측 · 172-A §3.2]**: **W7** = `[D−6 00:00 KST, D+1 00:00 KST)`(7일) → ①②③④·⑤-b 활동량 · **W14** = `[D−13 00:00 KST, D+1 00:00 KST)`(14일) → ⑤-a KPI. 모든 집계 `is_test=false` 제외.

| 결과 세트 | 내용 | 72시간 점검 포인트 |
|---|---|---|
| ① 주간 UV/PV · 모바일 비중 | `pv` `uv` `avg_daily_pv` `pv_per_uv` `mobile_pv`(NULL) `mobile_share_pct`(NULL) `test_pv_excluded` | 모바일은 **NULL + 주석**(작성 당시 컬럼 없음 — 006 `device_class` 미반영) |
| ② 유입경로 TOP 6 | `channel` `page_views` `unique_browsers` `share_pct` | 6채널 0행 포함 고정 출력 |
| ③ 인기 공략 TOP 20 | `rank` `guide_slug` `views` `unique_browsers` `last_view_kst` | `/(ko|en|zh-hant)/guides/<slug>/` 3언어 합산 |
| ④ 실측 0건 검색어 TOP 20 | `rank` `query_norm` `n` `zero_results` `zero_rate_pct` `last_kst` | §6 시트 초안과 같은 원천(교차 확인용) |
| ⑤-a 사이트 전체 1차 KPI 달성률(%) | `first_search_browsers` · `first_search_target` **200** · `first_search_attainment_pct` · `first_search_decision` · `research_rate_14d_pct` · `research_rate_target_pct` **15.0** · `research_rate_attainment_pct` · `research_rate_decision` · `overall_kpi_decision` · `zero_result_events` · `researched_events` | `PASS`/`FAIL`/`PENDING_DATA` — 분모 0·이벤트 0 이면 `PENDING_DATA`. **72시간 동안은 PENDING_DATA 가 정상** |
| ⑤-b 게임별 1차 KPI · 2단계(UGC/LFG) 오픈 판정 | `game_slug` · `recorded_kpi_decision` · `computed_kpi_decision` · `hub_pv/uv` · `tips_*` · `lfg_*` · `stage2_flag_enabled` · `ugc_open` · `lfg_open` · `stage2_decision` | 게임 14종 · 게임별 KPI 4칸은 **NULL**(작성 당시 `search_events.game_slug` 없음 — 006 추가 후 미반영). 2단계 판정: `feature_enabled AND kpi_decision='PASS'` → OPEN |

- **보조**: `nextjs-app/supabase/analytics_daily_ops.sql`(151-A · 읽기 전용 SELECT 6종)도 같은 스키마 위에서 돌아간다 **[실측 · 174-A §1.2]**.
- **결과 CSV/JSON 을 남겨 `scripts/weekly_kpi_digest.py` 로 마크다운/JSON 다이제스트를 만들 수 있다** — `--input events.json --as-of 2026-12-27T16:00:00+09:00 --out reports/161a-weekly-kpi.md` **[실측 · 161-A]**.

### 4-4. 72시간 점검 리듬 (제안)

| 시점 | `analytics_day1.sql` | `analytics_weekly_executive.sql` (`$1`=그날 KST D) |
|---|---|---|
| T+1h | ✅ 첫 실행(5섹션 확인) | — |
| T+24h (D+1) | ✅ (4_zero_result_queries → §6 시트) | ✅ 첫 주간 원페이지 |
| T+48h (D+2) | ✅ | ✅ |
| T+72h (D+3) | ✅ + §11 요약 | ✅ + §11 요약 |

---

## 5. (매 6시간) 경량 모니터링 · 배포 이상 감지

- **매 6시간(T+6h·12h·…·72h) 1회** — 아래 3줄만 본다(각 1분 이내):
  1. `python3 docs/160a-day1-ops-kit/day1_launch_verify.py --url https://goldmir-95.github.io --timeout 10` → exit 0 (7/7) 확인.
  2. Vercel Logs 15분 필터로 **5xx 0**·**429 정책 내** 확인(§3-3 기준).
  3. Vercel Deployments 에 새 실패 배포가 없는지 확인(실패 배포가 있어도 Production 은 직전 정상본이어야 함).
- 배포가 새로 나갔으면 T+0h 의 §2-2·§2-4 를 **다시** 실행한다(문서나 콘텐츠 배포 뒤 KPI 노출 0건 재확인 포함).

---

## 6. 0건 검색어 → Google Sheets **당일 반영** 루틴 (매일 09:00 KST · T+24h·48h·72h)

**원칙**: `analytics_day1.sql` 의 `4_zero_result_queries` 는 **사람이 검토할 초안**으로만 시트에 들어간다. 자동 공개·자동 쓰기 없음(`auto_publish=false`, `status=draft` 강제) **[실측 · 161-A]**.

### 6-1. 순서 (당일 09:00~11:00 KST · 운영 기준(제안))

1. **Supabase** — SQL Editor 에서 `docs/160a-day1-ops-kit/analytics_day1.sql` 실행 → 결과표에서 `section = '4_zero_result_queries'` 행만 **CSV 또는 JSON 으로 내보내기**(`section`·`row_no`·`data` 3열 형태 그대로 지원). 파일 예: `reports/zero-queries-YYYY-MM-DD.json`.
2. **기존 시트 slug 목록 내보내기** — Google Sheets `missions` 시트의 `slug` 열을 텍스트/CSV/JSON 으로 저장(예: `reports/missions-existing-slugs.txt`). 중복 초안 제외에 쓴다(선택이지만 권장).
3. **초안 TSV 생성** — `scripts/export_zero_query_drafts.py` **[실측 · 161-A]**:

```bash
python3 scripts/export_zero_query_drafts.py \
    --input reports/zero-queries-YYYY-MM-DD.json \
    --existing-slugs reports/missions-existing-slugs.txt \
    --output reports/161a-zero-query-drafts-YYYY-MM-DD.tsv \
    --report reports/161a-zero-query-drafts-report-YYYY-MM-DD.json \
    --as-of 2026-12-28T09:00:00+09:00 --strict
```

   - 출력 TSV 는 **`missions` 10열**(`status` `slug` `title` `aliases` `next_action` `location_or_requirement` `steps` `game_version` `verified_at` `source_url`) · **`status` 는 항상 `draft`** · `verified_at` = 초안 생성일(실제 검증일 아님 — 검증 후 사람이 고친다) · **가짜 사실 0**(미확인 값은 `미정`/`미정 — 공식 출처 확인 필요`).
   - **PII 재검사 61패턴**(기본 8 + 확장 53 — 이메일·전화·주민번호·카드·계좌·URL·IP·API키·생년월일 등) — 검출 시 기본 **제외**(원문은 어떤 출력에도 안 남는다) · `--pii-mode exclude|mask` · `--limit N`.
   - `--strict` 는 위반 시 exit 1(기본도 위반이 있으면 exit 1). 리포트 JSON 에 `status=draft` · `auto_publish=false` · `summary.draft_rows/excluded_pii/excluded_existing_slug/…` 가 남는다.
4. **(선택) 클러스터링** — 같은 수요를 띄어쓰기·초성·오타·유사어별로 묶어 보고 싶으면 `scripts/cluster_zero_queries.py` (#307 168-A) **[실측 · 168-A]**: `--synonyms` · `--top 20` — 0건 검색어 병합·수요 합산 TOP 20.
5. **Google Sheets 반영(사람이 직접)** — 시트 `missions` 의 **`A1:J…` 10열**에 TSV 를 붙여넣기 → **`M` 열 `category`(확장 3열 `K:M`)** 를 채운다 **[문서 근거: 161-A §1.2 · 150-A §2.2]**. `status=draft` 행은 공개 목록에서 조용히 제외된다. **`published` 로 바꾸는 것은 공식 출처 확인 후 검토 단계에서만** 한다.
6. **기록** — `reports/` 의 초안 TSV·리포트 JSON 파일명과 초안 행 수를 §11 에 적는다. **당일 반영**(09:00~11:00 KST · 운영 기준(제안))을 목표로 하고, 밀리면 늦은 날과 같이 처리한다.

### 6-2. 시트 내용 주의 (174-A §6.3 · 161-A)

- 시트 탭·헤더를 바꾸지 않는다: 실버는 `missions!A1:M`(13열), ANANTA 는 `ananta_missions!A1:R`(18열) **[문서 근거: 174-A]**.
- 시트를 고친 뒤 **오프라인 검증기로 먼저 검사**하고 저장한다:

```bash
python3 scripts/validate_missions_sheet.py --json
python3 scripts/validate_ananta_missions_sheet.py --json
```

- 시트 저장 뒤 TTL **300초** 이내 자동 반영(`/api/health` 의 `cache.source`·`last_event` 확인) **[문서 근거: 174-A §6.3]**.
- 시트 업스트림 장애가 나면 → §9 트리거 B·C (`docs/174a-supabase-backup-and-rollback.md` §6.3).

---

## 7. 데이터 신선도 `auto_refresh_stale_hubs.py --dry-run` 주기

- **스크립트** `scripts/auto_refresh_stale_hubs.py` (#318 174-A) **[실측 · 174-A·177-A]** — 3대 주력 허브(`lol`·`tft`·`silver-palace`)의 기준일을 허브 원본에서 읽어 **14일 stale 경계**를 감지한다: `age > 14` → `stale` · `age ≥ 14−7(7일)` → `due_soon` · 그 외 `fresh` · 미래 기준일 error. 기본 `--dry-run`(감지·계획만 · 파일·스크립트 실행 0) · `--apply` · `--force` · `--json` · `--as-of`.
- **주기(운영 기준(제안))**: **T+0h(1회) → 매일 09:00 KST(T+24h·48h·72h) → 이후 주간(QA·갱신 시)**. 14일 경계가 임박하면 매일 본다.

```bash
python3 scripts/auto_refresh_stale_hubs.py --dry-run --json
python3 scripts/auto_refresh_stale_hubs.py --dry-run --json --as-of 2026-12-28T09:00:00+09:00   # 기준일 고정(기록용)
```

- **실측 상태(2026-12-27 22:33 KST · 결합 트리 `--dry-run --json`)**: `status dry_run` · ok true ·
  - `lol`: 기준일 `2026-12-26`, 경과 1일, 남은 13일, `fresh`, due false
  - `tft`: 기준일 `2026-12-26`, 경과 1일, 남은 13일, `fresh`, due false
  - **`silver-palace`: 기준일 `2026-12-15`, 경과 12일, 남은 2일, `due_soon`, due true** — `SH6`("14일 경계까지 2일 남음 — 경계 임박") · `SH7`("자동 동기화 스크립트 없음 — 수동 기준일 확인·갱신 필요") · `trigger.manual_hubs=['silver-palace']` · `syncable_hubs=[]`
- **실버 팰리스가 72시간 안에 경계를 넘는다**: 2026-12-29 에 경과 14일. **자동 동기화 스크립트가 없어 수동 확인·갱신**이 필요하다 — T+24h·T+48h·T+72h 루틴에서 `silver-palace` state 를 보고, 갱신되면 `fresh` 로 바뀌는지 확인한다.
- **파이프라인 6단계(병합 트리 실측 · 전부 `present: true`)** — `--apply` 시 due 허브가 있을 때만 순차 실행되고, 실패하면 `WATCH_PATHS` 백업에서 원복 후 exit 1:
  `sync_lol_meta.py` → `sync_tft_meta.py --write` → `compute_meta_deltas.py --write` → `build_patch_digest.py --write` → `build_overlay_bundle.py` → `build_data_manifest.py`
- **`--apply` 는 운영자 승인 후에만** — 2026-12-27 실측처럼 `syncable_hubs: []`(실버 팰리스 수동)면 파이프라인을 실제로 돌지 않는다. 수동 허브 갱신 뒤에는 `python3 scripts/build.py --clean` · `check_build.py` · `tests/run_js_tests.py` 재검증.

---

## 8. 장애 · 롤백 트리거 & `docs/174a-supabase-backup-and-rollback.md` 연계

| ID | 트리거(관찰) | 즉시 확인 | 대응(승인 후) | 연결 문서 |
|---|---|---|---|---|
| **A** | 배포 회귀: 5xx·깨진 페이지·API 오류(§3-3 기준 초과) | Vercel Deployments → 최신 Production · Logs | **즉시 롤백**: Vercel → Deployments → 직전 정상 배포 → **Instant Rollback** (또는 `vercel rollback <deployment-url>` — 필요 시 `vercel promote <deployment-url>`) **[문서 근거: 150-A §4·155-A]** → `/ko/`·`/api/health` 200 확인. 정적 Pages 가 문제면 직전 정상 커밋으로 재배포 | 150-A §4 · 155-A §2 · 본 문서 §3 |
| **B** | `/api/health` 의 `status:"degraded"` · `mode:"fallback_safe"` · `sheets.*.cache.last_event ∈ {stale_cache_fallback, cold_start_upstream_failure}` | `env.missing`·`sheets.*.configured`·`cache.error_code`·`upstream_status` | 174-A §6.3 분류표(`upstream_timeout`·`upstream_5xx`·`upstream_invalid_payload`·`upstream_error`·`not_connected_mock_contract_only`) → 일시 장애는 조치 불필요(TTL 300초 뒤 자동 회복) · 시트 구조 문제는 시트에서 수정 → 오프라인 검증기 통과 후 저장 · 권한/키 문제는 서비스 계정 공유·키 재발급 → Vercel env 갱신 → **Redeploy** | `docs/174a-supabase-backup-and-rollback.md` §6.3 |
| **C** | 시트 캐시 장애 버스트: `cold_start_upstream_failure ≥1` · 연속 실패 ≥3회 · stale 폴백 비율 ≥0.20(critical)/≥0.05(warning) · stale cache_age > 900s · cache hit ratio <0.50(표본 ≥10) · 로그 PII 1건 · 스키마 위반 레코드 | `scripts/cms_cache_log_audit.py` (127-A 경보 임계치 · ops-log 레코드 검증) **[문서 근거: 127-A §4.4]** | critical(`blocking`) → §B 로 즉시 · `pii_in_log` 는 P0(§G) | 174-A §6.3 · 127-A §4.4 |
| **D** | Supabase 마이그레이션/DB 장애: INSERT 오류·컬럼 부재·503 지속 | Vercel Logs · Supabase 프로젝트 상태 · `/api/health` `analytics.storage_ready` | **순서 고정**: ① 앱 배포를 이전 커밋으로 되돌림 ② DB 롤백 역순 **007 → 006 → 005 → 004 → 003 → 001**(174-A §4·§5.1~5.5). 004 는 cron unschedule·realtime publication 해제가 먼저. **007 은 174-A 문서에 롤백 절 없음**(§9 177-A 런북의 제안 SQL · 미검증). 백업 필수(174-A §2·§3) | `docs/174a-supabase-backup-and-rollback.md` §2·§4·§5 |
| **E** | 데이터 신선도 `stale`(age>14) 또는 `due_soon` 방치 | `auto_refresh_stale_hubs.py --dry-run --json` | `syncable_hubs` 가 있으면 승인 후 `--apply`(§7) · `manual_hubs`(실버 팰리스)는 수동 확인·갱신. 실패 시 `status: rolled_back` 확인 | 174-A · 177-A §7-7 |
| **F** | 429 급증(§3-3 기준 초과) · 같은 키 지속 429 | Vercel Logs 경로별 429 · `Retry-After` | 정책(표 §3-2) 대비 확인 · 봇/어뷰즈면 차단·한도 조정은 코드 변경 PR 로 · `search/unified` 429 는 분당 30/일 3000 확인 | 168-A · 175-A · 본 문서 §3 |
| **G** | 보안/PII: 로그·응답에 이메일·전화·IP·UA 원문 / 공개 페이지에 내부 KPI·수익화 토큰 노출 | 노출 위치·경로 캡처 | **P0** — 공개 페이지 노출이면 즉시 이전 커밋으로 롤백(§A) · 시트/DB 노출이면 해당 행/설정 회수 · `SUPABASE_SERVICE_ROLE_KEY` 등 키 유출 의심 시 회전(Rotate) 후 Vercel env 갱신·Redeploy **[문서 근거: 150-A]** | 150-A §3 · 174-A · 본 문서 §2-4 |
| **H** | CWV 회귀: 5개 경로 CLS ≥ 0.1 (뮤즈 174-B 미해소 상태) | `tests/175c/test_175c_hold_cleared_cls_gate.py` · 실브라우저 5회 측정 | **런칭 전** 뮤즈 174-B(슬롯 예약/하단 배치 + `ananta og:image:alt` 1줄) 합류 확인 — 미해소면 런칭 배포 보류 | 177-A 런북 §6-1·§6-2 · `docs/177c-unconditional-go-signoff.md` |

- **롤백도 "① 앱 먼저 → ② DB 역순"** — 174-A §4-4: 006/007 을 쓰는 앱 코드(`game_slug`·`device_class`·`alert_subscriptions`)가 배포된 채 DB 에서 컬럼/테이블을 내리면 수집·알림이 오류를 낸다. 적용은 반대로 **① 마이그레이션 적용 → ② 앱 배포** **[문서 근거: 174-A §4]**.
- **백업 먼저**: 174-A §2.2 사전 백업(대시보드 백업 + `pg_dump --schema=public`, `backups/` 커밋 금지 · `pg_restore --list` 로 객체 수 확인) → §3.2 사후 검증 SQL.
- **Google Sheets 장애는 정적 사이트에 영향 없음** — 시트를 읽는 것은 Next.js 앱의 `nextjs-app/src/lib/sheets.ts` 뿐(174-A §0).
- **오프라인 회귀 확인**: `python3 scripts/cms_cache_sim.py` → 5종 OK (TTL 300초·신선·캐시 히트·갱신·Stale 폴백·콜드 스타트 실패) **[실측 · 검증됨]**.

---

## 9. 72시간 종료 요약 템플릿 (T+72h 에 채운다 — 빈칸은 실측값만)

```markdown
## NEXA 런칭 72시간 요약 (T+0h <YYYY-MM-DD HH:MM KST> → T+72h <...>)

- 배포: static Pages run <id/상태> · Vercel deployment <url/상태>
- 스모크: verify_live_deployment <PASS/FAIL · 5묶음> · day1_launch_verify <7/7?> (T+0h/24h/48h/72h)
- Vercel: 5xx <건수/구간> · 429 <건수/경로> · 최대 Function Duration <ms> (로그 원문 근거)
- Supabase analytics_day1: 날짜별 <5섹션 정상?> · 4_zero_result_queries <건수>
- analytics_weekly_executive(D=<날짜>): ⑤-a overall_kpi_decision <PASS/FAIL/PENDING_DATA> · first_search_browsers <값/200> · research_rate_14d_pct <값/null>
- 0건 검색어 시트: <YYYY-MM-DD> 초안 <N행> 반영 · 제외(PII <n> · 중복 <n>) · 파일 <TSV/리포트 경로>
- 신선도: lol <state> · tft <state> · silver-palace <state · 남은 일수> (T+24h/48h/72h)
- 내부 KPI·1단계 수익화 노출: <0건 확인 시각·경로>
- 장애: 트리거 <A~H> 발생 <없음/내용·시각·복구 시각>
```

---

## 10. 이번 작업(177-A) 산출물 · 미확인 한계

| 파일 | 내용 |
|---|---|
| `docs/177a-launch-72h-playbook.md` | 이 문서 — T+0h~T+72h 루틴 · Vercel 5xx/429/레이턴시 · Supabase 2종 SQL · 0건 검색어 당일 시트 반영 · 신선도 dry-run 주기 · 장애/롤백 트리거(174-A 연계) · KPI 노출 0건 재확인 |
| `docs/177a-master-merge-runbook-vfinal.md` | 최종 병합 런북 vFinal (C군 36건 + 177-A · 충돌 9단계 · close 55건 · 001→143a→003→004→005→006→007) |
| `tests/177a/` | 정합성 테스트 · 실측 스냅샷(`tests/177a/snapshot_pr_measurement.json`) · `tests/177a/patches/149a_allow_007_alert_subscriptions.patch` |

- **미확인 · 한계(정직 표기)**: ① 운영 Supabase 적용 여부·실데이터(174-A 기준 미적용) ② Vercel 프로젝트·도메인·환경변수 실상태 ③ Vercel Logs 실값(5xx/429/레이턴시) ④ "1단계 수익화 조건" 단일 문서의 부재 ⑤ `analytics_day1.sql`·`analytics_weekly_executive.sql` 의 `mobile_*`·게임별 KPI NULL 은 006(`device_class`·`game_slug`) 추가 전 작성이라 아직 NULL 로 나온다 ⑥ Next.js 실서버 `npm run build`/`next start` E2E 는 이 환경 네트워크 제약(`EAI_AGAIN`)으로 177-C 도 미실행 — CI/Vercel 확인 필요 ⑦ `analytics_weekly_executive.sql` 의 `$1` 치환은 SQL Editor 에서 수동이다.
- **추측 수치 0건**: 위 표기 규칙(실측 / 문서 근거 / 운영 기준(제안) / 미확인)을 모든 수치에 붙였다. 운영 기준(제안) 수치는 공식 기준이 아니다.
