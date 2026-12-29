# 220-A — SEO·색인 기준선 돌파 · `/ko/<허브>/` 301 · sitemap lastmod 신선도 · GA4 격차 · 구형 Draft PR 31개 분류

> 기준 `origin/source` `15f21335ee363c9f4ac659f994a94ef9c61141b3` · 브랜치 `feat/220a-seo-index-baseline-clean` · Draft PR 전용(병합·배포 없음)
> 읽기 전용 분석: 구형 Draft PR #253~#334 는 **닫지 않았습니다**(분류표만).

## 1. 루트 `/` SEO before/after (`dist/index.html`, `scripts/build.py::build_root`)

| 항목 | before (`15f21335`) | after (220-A) |
|---|---|---|
| `<html lang>` | `en` | **`ko`** |
| `meta robots` | `noindex,follow` | **`index,follow`** |
| `link canonical` | `https://tierq.pages.dev/en/` | **`https://tierq.pages.dev/`** |
| `og:url` | `https://tierq.pages.dev/en/` | **`https://tierq.pages.dev/`** (canonical 과 동일) |
| `hreflang` | ko/en/zh-Hant + x-default=`/en/` | ko=`/ko/` · en=`/en/` · zh-Hant=`/zh-hant/` · **x-default=`/`** |
| `title` | `TIERQ` | `티어큐 — 게임별 캐릭터·계산기·지도를 한 곳에서` (i18n `meta.hub.title` ko) |
| `description` | `meta.hub.desc` en | `meta.hub.desc` ko (125자 ≤160) |
| JSON-LD | 없음 | `WebSite` + `Organization` (`url`=`/`, `inLanguage`=`ko`) |
| noscript refresh / JS 경로 | `/en/` · 기본 `en` | `/ko/` · 기본 `ko` (브라우저 언어별 `/ko/` · `/en/` · `/zh-hant/` 이동은 유지) |
| 파일 크기 | 3,365 B | 4,768 B |

- `scripts/check_build.py`: 루트 `index.html` 을 "언어 바로가기/404(noindex)" 분기에서 빼고 **전체 메타 계약(`require_meta=True`)** 검사로 옮겼습니다 — 루트가 색인 대상이 된 만큼 canonical·hreflang·JSON-LD·h1·og:image:alt 를 CI 가 같은 기준으로 잡습니다.
- `tests/114a_ops`: `NOINDEX_EXPECTED` 에서 `index.html` 제거(404 + 언어 바로가기 4종은 그대로 noindex).
- `tests/180a`: GSC/네이버 색인 요청 목록에 루트 `/` 가 이제 포함됨(canonical `ok`, `in_sitemap=false`, rank 156/P3)으로 기대값 갱신.

## 2. `/ko/<허브>/` 예측 경로 301 — `site/_redirects` → `dist/_redirects`

- `scripts/build.py::build_redirects()` 가 `site/_redirects` 원본의 `{{ORIGIN}}` 을 `config.json site_origin` 으로 치환해 `dist/_redirects` 로 복사합니다(치환 안 된 자리표시자 → 빌드 실패).
- 규칙 **31건**: 실제 페이지가 `dist/ko/<slug>/` 에 없는 독립 허브 **14종 × 슬래시 유무 2형태 = 28** + `/ko/codes/*` → `/codes/:splat` 1 + 명조 영문 별칭 `/ko/wuthering-waves[/]` → `/wuwa/` 2.
- 매핑 대상: `lol · tft · arc-raiders · maplestory · wuwa · genshin · starrail · sts2 · pokemon · silver-palace · codes · calendar · my · feed` → 각각 `https://tierq.pages.dev/<slug>/` (canonical 인 루트 허브 유지).
- `dist/ko/` 에 실제 페이지가 있어 제외한 허브: `ananta · dednet · gta-6 · palworld-mobile`.
- GitHub Pages(`goldmir-95.github.io`)는 서버 301 이 없어 정적 폴백 HTML 을 만들지 않았습니다 — 리다이렉트 HTML 14~28장을 더하면 HTML 162장 기준 테스트·sitemap·중복 메타가 흔들리고, 운영 정규 주소(Cloudflare Pages)는 `_redirects` 로 301 이 동작합니다.
- `scripts/check_build.py` 에 `_redirects` 가드 추가(파일 존재 · 자리표시자 0 · 모든 규칙 301 · 대상 dist 실재 · 독립 허브 전수 커버).

## 3. `sitemap.xml` lastmod 신선도 (155 URL)

### 바뀐 생성 로직 (`scripts/build.py`)
- `hub_data_dates(slug)` — `data/patch-pipeline.json games.<slug>.checked_at` + `data/` 데이터 파일의 기준일 필드(`checked_at · updated_at · updated · patch_checked_at · data_checked · meta_checked · verified_at · generated_at · as_of_date · source_ssot_verified_date`)을 재귀 수집. 매핑: `lol→data/lol` · `tft→data/tft` · `arc-raiders→data/games/arc-raiders` · `silver-palace→data/game-data/silver-palace` · `codes→data/codes` · 등록 게임 `data/games/<slug>`.
- `extra_hub_updated(slug)` = max(apps.json `updated`, `hub_data_dates`) → 독립 허브 sitemap lastmod · JSON-LD `dateModified` · 화면 `데이터 갱신일 <time>` 세 곳이 같은 값.
- `game_updated(game)` = max(game_meta `updated_at`, `hub_data_dates`) → 등록 게임 sitemap lastmod ↔ JSON-LD `dateModified` 일치(예: ananta 12-03→12-15, home.json 기준).
- `guide_updated(guide)` = max(updated_at, sources `verified_at`) · `guides_updated()` · `hub_updated()` 도 같은 재료를 공유.
- **git mtime 은 쓰지 않았습니다**: 이 환경 저장소는 shallow(61커밋 전부 12-29~30, 12-29 통합 스쿼시)이고 GitHub Actions checkout 도 `fetch-depth: 1` 이라 모든 파일이 배포일(오늘)로 나옵니다 → `062-B` "전 페이지 오늘 수정 금지" 원칙과 충돌. 그래서 데이터 기준일(`checked_at/updated`)만 씁니다.

### before → after 분포 (`dist/sitemap.xml`)

| lastmod | before | after |
|---|---|---|
| 2026-12-03 | 18 | 6 |
| 2026-12-11 | 1 | 1 |
| 2026-12-15 | 55 | 67 |
| 2026-12-16 | 33 | 33 |
| 2026-12-17 | 2 | 2 |
| 2026-12-20 | 2 | 2 |
| 2026-12-21 | 5 | 4 |
| 2026-12-22 | 4 | 3 |
| 2026-12-23 | 7 | 7 |
| 2026-12-24 | 20 | 20 |
| 2026-12-26 | 3 | 1 |
| 2026-12-28 | 4 | 2 |
| 2026-12-29 | 1 | 7 |

- **갱신된 URL 19건**: `/lol/` 12-26→**12-29** · `/tft/` 12-26→**12-29** · `/arc-raiders/` 12-22→**12-29** · `/codes/` 12-21→**12-28** · `/ko/`·`/en/`·`/zh-hant/` 12-28→**12-29** · `/ko|en|zh-hant/ananta[/…]` 12-03→**12-15**(4쪽×3언어).
- 최신 3일(≥12-27) 비율 **3.2%(5/155) → 5.8%(9/155)** · 12-03 잔존 **18→6**.
- **정직한 한계**: "12-15~16 이전(≤12-16)" 비율은 **69.0%(107/155) → 69.0%(107/155)** 그대로입니다. 남은 107건의 정체는 실제로 그 날짜에 멈춘 콘텐츠입니다 — 가이드 25편×3언어=**75 URL**(14편 updated_at 12-15 · 11편 12-16; sources verified_at 도 동일) · 정적 3쪽(contact/privacy/terms 12-15) · ananta 12-15 · gta-6 12-15 · pokemon 12-15 · sts2 12-11 · dednet·palworld-mobile 12-03. 코드로 날짜를 올리면 거짓 신호가 되므로 남겼습니다. 이 107건은 **가이드 출처 재확인·콘텐츠 갱신 작업**(별도 차수)으로만 줄일 수 있습니다.

## 4. `tierq.pages.dev` vs `goldmir-95.github.io` `/ko/` 크기·GA4 차이 규명

| 항목 | `tierq.pages.dev/ko/` | `goldmir-95.github.io/ko/` |
|---|---|---|
| 바이트(UTF-8) | **62,554 B** | **70,235 B** (차이 +7,681 B) |
| 문자 수 | 55,747 자 | 63,215 자 (+7,468 자) |
| GA4 동의 로더(`__NEXA_ANALYTICS_CONFIGURED__`) | **없음** (0건) | **있음** (7,445자 인라인 스크립트, 측정 ID `G-5X58P1V2B0`) |
| `gtag(` 등장 | 0 | 5 |
| `<meta name="nexa-search-api">` | `https://tierq-api.vercel.app/api/search/unified` | `https://goldmir-95-github-io.vercel.app/api/search/unified` (구 주소) |
| `<meta name="nexa-events-api">` | `https://tierq-api.vercel.app` | `https://goldmir-95-github-io.vercel.app` |
| AdSense 운영 호스트 가드 로더 | 있음 (`location.hostname==='tierq.pages.dev'`) | 있음 |

**원인**
- 크기 차이 7,468자 ≈ GA4 동의 로더 스크립트 7,445자 (+ API meta 주소 문자열 차이)입니다.
- GitHub Actions 배포(`goldmir-95.github.io`)는 `source` push 빌드에서 `NEXA_ANALYTICS_ENABLED=true` · `NEXA_GA4_ID=secrets.GA4_MEASUREMENT_ID`(=`G-5X58P1V2B0`)를 주입하지만, **Cloudflare Pages 빌드에는 그 두 환경변수가 없어서** `analytics.enabled=false` 기본값으로 빌드됩니다(`config.json` 도 `enabled:false, ga4_id:""`).
- 결과적으로 **GA4 수집은 양쪽 모두 0건**입니다: `tierq.pages.dev` HTML 에는 로더 자체가 없고, `goldmir-95.github.io` 에 박힌 로더는 `if(location.hostname!=='tierq.pages.dev')return;` 가드 때문에 그 도메인에서 즉시 return 합니다.
- Cloudflare Pages 빌드에는 `API_ORIGIN=https://tierq-api.vercel.app` 이 설정돼 있어(문서 `docs/tierq-cloudflare-pages-cutover.md` ①-3) tierq 쪽 meta 가 새 Vercel 주소입니다. GitHub Actions 배포는 `API_ORIGIN` 을 넘기지 않아 구 주소로 빌드됩니다(워크플로 수정 금지 영역 → 운영자 몫).

**운영자 10초 액션 (GA4 를 정규 주소에서 켜기)** — Cloudflare 대시보드 → Workers & Pages → `tierq` → Settings → Variables and Secrets (Production) 에 추가 후 재배포(Retry deployment 또는 `source` push):
- `NEXA_ANALYTICS_ENABLED` = `true` (Plaintext)
- `NEXA_GA4_ID` = `G-5X58P1V2B0` (Secret, 값은 이미 GH Actions `GA4_MEASUREMENT_ID` 와 동일 — 공개 HTML 에 노출되는 측정 ID)
- (선택) `NEXA_NAVER_SITE_VERIFICATION` = `bdbe26e183fa913278e1473558faf8a4934ca0f8` — `config.json verification.naver` 에 이미 있어 없어도 빌드는 통과
- 확인: 재배포 후 `curl -s https://tierq.pages.dev/ko/ | grep -c __NEXA_ANALYTICS_CONFIGURED__` → `1`, `grep -c G-5X58P1V2B0` → `1`. (동의 배너에서 '허용' 전에는 gtag.js 요청 0건 — 092-A 설계 그대로.)

## 5. 구형 Draft PR 31개 분류표 (`#253~#334`, 읽기 전용 · close 안 함)

기준: `gh pr list --state open` 실측(총 33건 = 최신 #386·#387 + 구형 31건). 판정 근거는 각 PR 이 **새로 추가한 파일 경로가 현 `source`(15f21335)에 이미 존재하는지**입니다.

| 묶음 | PR | 판정 | 근거 |
|---|---|---|---|
| #253~#280 (28건) | 134-A~156-C 세대(12-26 작성, 모든 미병합 코드·테스트가 후속 통합에서 반영됨) | **Close 후보** | 신규 추가 파일 100%가 현 `source` 에 이미 존재 · mergeable CONFLICTING 5건(#274~#277·#280) / MERGEABLE 2건(#278·#279) / UNKNOWN 21건 |
| #305 | `[166-A]` TFT 빌드업·i18n 패리티·운영 헬스 다이제스트 | **델타 재검토** | 미반영 신규 7파일(`scripts/audit_i18n_parity.py`·`ops_health_digest.py`·`validate_account_optimizer.py`·`tests/166a/*`·`docs/166a-…`) · CONFLICTING |
| #307 | `[168-A]` Next.js 레이트리밋·보안 헤더·0건 클러스터·데이터 매니페스트 | **델타 재검토** | 미반영 신규 9파일(`nextjs-app/src/lib/rate-limit.ts`·`cache-headers.ts`·`scripts/build_data_manifest.py`·`cluster_zero_queries.py`·`tests/168a/*` 등) · CONFLICTING |
| #334 | `[184-A]` 실배포 최소 병합 리스트·15분 라이브 오픈 가이드 | **델타 재검토** | 미반영 신규 4파일(`docs/184a-live-launch-guide.md`·`184a-minimal-merge-list.md`·`tests/184a/*`) · MERGEABLE (문서 전용, 12-27 기준이라 최신 218차 배포와 내용 대조 필요) |

- 권장 순서: ① Close 후보 28건은 운영자 승인 후 일괄 close ② #334(문서 델타, 충돌 없음)부터 재검토 ③ #307(런타임 코드) → #305(TFT SSOT, 218·219-B 와 중복 대조).
- 모든 구형 PR 은 이번 작업에서 **수정·push·close 하지 않았습니다**.

<details><summary>구형 Draft PR 31개 전체 표</summary>

| # | 제목 | 브랜치 | mergeable | 파일 | +/− | 미반영 신규 파일 | 판정 |
|---|---|---|---|---|---|---|---|
| 253 | feat(audit): [134-A] 3대 주력 허브 스키마·출처 표준화 및 외부 링크 전수 감사 | `feat/134a-core-hubs-schema-and-link-audit` | UNKNOWN | 5 | +9421/−0 | 0 | Close 후보 |
| 254 | fix(ux): [140-B] 실측 결함 소탕 — CLS 예약·AA 토큰·첫 화면 3초·홈 배너 배선 | `feat/140b-freeze-defects` | UNKNOWN | 9 | +336/−18 | 0 | Close 후보 |
| 255 | feat(proto): [141~144-B] 게이트 뒤 Next 껍데기·og/제보 draft·한줄팁·LFG/루틴 델타 (운영  | `feat/141-144b-gated-prototypes` | UNKNOWN | 14 | +625/−0 | 0 | Close 후보 |
| 256 | feat(v1-freeze): [140-A] 3대 허브 스키마 통일·LoL 최신화·배너 빌드 연동·Next.js 이관 게이트 | `feat/140a-schema-sync-banner-build-and-gate` | UNKNOWN | 41 | +17095/−103 | 0 | Close 후보 |
| 257 | [141-C] 정적 v1 Freeze 5대 패키지 — 8매트릭스 게이트·162페이지 크롤링·6대 여정·보안/PII·판정 리포트 | `feat/141c-static-v1-freeze-gate` | UNKNOWN | 5 | +724/−0 | 0 | Close 후보 |
| 258 | [142~146-C] 플랫폼 v2 · UGC · LFG · 인게임 오버레이 풀 검증 스위트 및 기준선 보고서 | `feat/142-146c-v2-e2e-security-overlay-suite` | UNKNOWN | 10 | +770/−0 | 0 | Close 후보 |
| 259 | feat(proto): [145-B·146-B] 파티/프로필·오버레이 게이트 프로토타입 | `feat/145-146b-gated-prototypes` | UNKNOWN | 11 | +1108/−0 | 0 | Close 후보 |
| 260 | feat(seo): [142-A] 색인 누락 점검 자동화·0건 큐레이션 런북·에버그린 FAQ 초안 5편 | `feat/142a-seo-indexing-and-curation-ops` | UNKNOWN | 5 | +5505/−0 | 0 | Close 후보 |
| 261 | feat(migration): [141-A] Next.js·Supabase·Google Sheets 실서비스 이관 1단계 팩 | `feat/141a-nextjs-migration-pack` | UNKNOWN | 22 | +3193/−0 | 0 | Close 후보 |
| 262 | feat(ugc): [143-A] 14일 KPI 게이트 판정기·한줄 팁/추천 스키마·방어 모듈 | `feat/143a-kpi-evaluator-and-ugc-schema` | UNKNOWN | 5 | +2428/−0 | 0 | Close 후보 |
| 263 | test(freeze): [140-C] 정적 v1 최종 Freeze CLS·AA·3초 컷·홈 배너 E2E | `test/140c-static-freeze-gate` | UNKNOWN | 2 | +1140/−0 | 0 | Close 후보 |
| 264 | feat(overlay): [146-A] 경량 오버레이 API(<50KB·ETag 304) 및 패치 델타 피드 스펙 | `feat/146a-overlay-light-api` | UNKNOWN | 9 | +1515/−0 | 0 | Close 후보 |
| 265 | feat(lfg): [144-A] 목적 기반 파티(Duo/LFG)·프로필 스키마·API 및 안전장치 | `feat/144a-lfg-and-profile-schema` | UNKNOWN | 9 | +3590/−0 | 0 | Close 후보 |
| 266 | feat: [141~146-B] 세부계획 명세 경로 최적화 통합 (PR #255·#259 대체) | `feat/141-146b-detailed-plan` | UNKNOWN | 73 | +5063/−3 | 0 | Close 후보 |
| 267 | [147~150-C] Freeze 재검증 · 도구 15종/서브허브 E2E · Next.js 프로덕션 E2E · 런칭 최종 게이 | `feat/147-150c-freeze-tools-nextjs-launch` | UNKNOWN | 7 | +421/−0 | 0 | Close 후보 |
| 268 | fix(freeze): [140-D] 140-C 차단 3건(B-1·B-2·B-3) 수리 — 정적 v1 최종 GO | `fix/140d-freeze-blockers-go` | UNKNOWN | 53 | +18785/−135 | 0 | Close 후보 |
| 269 | feat(launch): [150-A] 실서비스 런칭 최종 런북·시트 템플릿·Feature Flag 격리 | `feat/150a-launch-runbook-and-flags` | UNKNOWN | 4 | +2200/−0 | 0 | Close 후보 |
| 270 | feat(data): [148-A] 멀티게임 계산기·포켓몬·아크 무결성 검증 및 dist 전환/병합 계획 | `feat/148a-multigame-data-and-dist-prep` | UNKNOWN | 11 | +1064/−16 | 0 | Close 후보 |
| 271 | feat(nextjs): [149-A] 단일 nextjs-app 백엔드 코어·API·SEO 라우트·001 SQL | `feat/149a-nextjs-app-backend-core` | UNKNOWN | 19 | +5680/−2 | 0 | Close 후보 |
| 272 | [151~152-C] Auth·프로필·UGC 보안 E2E 및 실시간 LFG 동시성·인게임 오버레이 v1 최종 벤치마크 | `feat/151-152c-auth-lfg-overlay-benchmark` | UNKNOWN | 4 | +378/−0 | 0 | Close 후보 |
| 273 | feat(v3): [152-A] LFG Realtime·매너 점수·pg_cron·Tauri v2 오버레이 패키징 | `feat/152a-lfg-realtime-and-tauri-overlay` | UNKNOWN | 13 | +2993/−0 | 0 | Close 후보 |
| 274 | feat(meta): [149-A] 패치 변동 델타 엔진·LoL 빌드·실버 로드맵·아크 비교 v2 | `feat/149a-meta-deltas-and-reference-data` | CONFLICTING | 10 | +11452/−0 | 0 | Close 후보 |
| 275 | feat(auth): [150-A/151-A] 운영 분석 SQL·SEO 점검기·Auth JWT·크로스 프로필·Flag CLI | `feat/150a-151a-ops-sql-auth-profile` | CONFLICTING | 9 | +5297/−2 | 0 | Close 후보 |
| 276 | feat(core): [147-A/148-A] ANANTA EXTRA_APPS 편입·PR 통합 계획·API 라우트 보강 | `feat/147a-148a-ananta-and-api6` | CONFLICTING | 12 | +2693/−1 | 0 | Close 후보 |
| 277 | [154-A] PR #274 빌드 복사 파이프라인 · LoL 기준선 스냅샷 · 오버레이 50KB 유지 | `feat/154a-meta-data-build-copy-and-overlay-cap` | CONFLICTING | 8 | +1549/−0 | 0 | Close 후보 |
| 278 | [153~155-C] 풀스택 Next E2E · 4대 허브 8매트릭스 · 최종 릴리스 벤치마크 및 GO/HOLD 판정 | `feat/153-155c-fullstack-killer-ux-final-gate` | MERGEABLE | 6 | +1018/−0 | 0 | Close 후보 |
| 279 | feat(release): [155-A] 최종 통합 릴리스 원클릭 게이트·10분 런칭 체크리스트 | `feat/155a-full-release-gate-and-launch-checklist` | MERGEABLE | 3 | +1633/−0 | 0 | Close 후보 |
| 280 | feat(153a): [153-A] 통합 회귀 3종 수리 · ANANTA i18n · Auth/매너/웹훅 API · 최종 병합 | `feat/153a-regressions-ananta-auth-webhooks` | CONFLICTING | 42 | +11494/−15 | 0 | Close 후보 |
| 305 | [166-A] TFT 4~7렙 빌드업·초밥 우선순위 SSOT · 3언어 i18n 패리티 · 운영 헬스 다이제스트 | `feat/166a-tft-buildup-i18n-ops-digest` | CONFLICTING | 9 | +4797/−13 | 7 | 델타 재검토 |
| 307 | [168-A] Next.js 레이트리밋·보안 헤더 · 0건 검색어 클러스터링 · 데이터 매니페스트 | `feat/168a-api-ratelimit-zero-cluster-manifest` | CONFLICTING | 13 | +3387/−8 | 9 | 델타 재검토 |
| 334 | [184-A] 실배포 최소 병합 리스트(101→11·5·85) · 오늘 당장 라이브 오픈 15분 가이드 | `feat/184a-live-launch-package` | MERGEABLE | 4 | +1478/−0 | 4 | 델타 재검토 |

</details>
