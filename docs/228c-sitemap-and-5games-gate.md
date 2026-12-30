# 228-C — 5대 게임 졸업 게이트 실측(4/5 확정 · 메이플 390 CLS 보류) 및 GSC Sitemap 진단

- 기준 `source` 커밋: `d23ff07` → 병합 `66e5764` (`#396` `2ba40205` · `#398` `fc6b0079` · `#399` `a4035bc8`)
- 대체 close: PR `#397` (`767ff3ef`, PR `#398`로 대체)
- 측정 일시: `2026-12-30 15:42~15:48 KST` (로컬 fresh `dist/` · Playwright Chromium · `1280×860` & `390×844` dark)
- 측정 프로필: **Profile A** = clean `localStorage` 기본 / **Profile B** = `nexa:favs:v1=["tft","lol","maplestory"]` + `nexa:codes:used:v1=["GENSHINGIFT","STARRAILGIFT"]`

## 1. 핵심 산출물 & 졸업 판정 (`4/5` 공식 졸업)

- **PR `#399` (`/lol/` 외부 분리 1차)**: `dist/lol/index.html` **`597,241B → 84,931B (83K)`** · 외부 분리 4종(`/assets/css/lol-hub.css` `125K`, `lol-hub-2.css` `11K`, `/assets/js/lol-data.js` `129K`, `lol-hub.js` `238K`) + 기존 3종 **7/7 `200 OK`** · `window.__LOL_DATA__: true` · `#aug-q` 노출 · `#tab-solo` `367` 노드 · `local_404=0`.
- **PR `#398` (홈 CLS)**: `/` · `/ko/` Profile A 전수 **`0 ×5`**, Profile B `<= 0.004259`.
- **PR `#396` (검색 0건 대안 칩 & 4·5번 타자)**: `#q-inline` `"zzzznotfound999"` → **인기 도구 5칩**(`롤토체스 덱 티어` · `롤 증바람 증강 티어` · `ARC 레이더스 도구` · `메이플스토리 도구` · `명조 도구`) 노출 확인.
- **졸업 현황 (`4/5` 공식 졸업)**:
  1. ✅ TFT (기존 공식 졸업 · `★ 즐겨찾기만0` `false→true` 확인)
  2. ✅ LoL (기존 공식 졸업 · `83K` 외부 분리 완료)
  3. ✅ ARC Raiders (기존 공식 졸업 · `390` `.nx-back-top` `t:714..b:758` 상향 확인; 비고 `verify_ux_standards` `1280:/arc-raiders/ top=802` 2px 경미 경고 잔존)
  4. ⏸️ **메이플스토리 (보류 — 1건 미달)**: `390×844`에서 **간헐 CLS `0.150103`** 재현(Profile A `[0, 0, 0.150103]` · Profile B `[0, 0.150103]` · 스팟 5회 `[0, 0.01161, 0, 0.1501, 0]`, `t=363~391ms`, 원인 `DIV.job-head, SECTION.prerender-summary.nx-card`). `copyBossSummary()` 버튼 `44px`·`aria-live` `0 / 90개` 확인(단 `window.__copied=[]`, `cb_checked=false` — 체크 후 복사 재검수 필요).
  5. ✅ **명조 (`/wuwa/`) 공식 졸업 확정**: `1280` `0.004835 ×3` · `390` **`0 ×5`** · `404=0` · `#tab-tower` `.wu-pity-copy` **`44×344px`** → 클립보드 출력 확인(공식 확정 80회 vs 입력 기준 80/160 분리 + `https://tierq.pages.dev/wuwa/`; 경미 제안: 첫 줄 접두사를 `[TIERQ 명조]`로 통일).

## 2. Playwright 실측 표 (`66e5764`, fresh `dist/`)

| 경로 | 뷰포트 · 프로필 | 회차 CLS | Max CLS | `ovf` | `local_404` | 판정 / 비고 |
|---|---|---|---:|---:|---:|---|
| `/` | `1280×860` P-A (×5) | `[0, 0, 0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/` | `1280×860` P-B (×3) | `[0.004259 ×3]` | `0.004259` | `0` | `0` | PASS (`SECTION#games`) |
| `/` | `390×844` P-A (×5) | `[0, 0, 0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/` | `390×844` P-B (×3) | `[0.003291 ×3]` | `0.003291` | `0` | `0` | PASS (`SECTION#games`) |
| `/ko/` | `1280×860` P-A (×5) | `[0, 0, 0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/ko/` | `1280×860` P-B (×3) | `[0.004259 ×3]` | `0.004259` | `0` | `0` | PASS |
| `/ko/` | `390×844` P-A (×5) | `[0, 0, 0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/ko/` | `390×844` P-B (×3) | `[0.003291 ×3]` | `0.003291` | `0` | `0` | PASS |
| `/maplestory/` | `1280×860` P-A (×3) | `[0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/maplestory/` | `390×844` P-A (×3) | `[0, 0, 0.150103]` | **`0.150103`** | `0` | `0` | **FAIL** (`DIV.job-head, .prerender-summary`) |
| `/maplestory/` | `390×844` P-B (×2) | `[0, 0.150103]` | **`0.150103`** | `0` | `0` | **FAIL** (동일 원인) |
| `/wuwa/` | `1280×860` P-A (×3) | `[0.004835 ×3]` | `0.004835` | `0` | `0` | PASS (`.d69-check`) |
| `/wuwa/` | `390×844` P-A (×3) | `[0, 0, 0]` | `0` | `0` | `0` | PASS |
| `/wuwa/` | `390×844` P-B (×2) | `[0, 0]` | `0` | `0` | `0` | PASS |
| `/tft/` | `1280×860` P-B (×2) | `[0.003799 ×2]` | `0.003799` | `0` | `0` | PASS (`★ 즐겨찾기만0` OK) |
| `/tft/` | `390×844` P-B (×2) | `[0.021972 ×2]` | `0.021972` | `0` | `0` | PASS |
| `/lol/` | `1280×860` P-A (×3) | `[0.023267 ×3]` | `0.023267` | `0` | `0` | PASS (분리 7/7 `200`) |
| `/lol/` | `390×844` P-A (×3) | `[0.005931, 0.005653, 0.005931]` | `0.005931` | `0` | `0` | PASS |
| `/arc-raiders/` | `1280×860` P-A (×2) | `[0, 0.011041]` | `0.011041` | `-15` | `0` | PASS (`verify_ux_standards` `top=802` 참고) |
| `/arc-raiders/` | `390×844` P-A (×2) | `[0, 0]` | `0` | `-15` | `0` | PASS |
| `/calendar/` | `1280×860` P-A (×2) | `[0.610665 ×2]` | **`0.610665`** | `0` | `0` | **FAIL (비5게임 플랫폼)** (`#panel-list`, `.cal-tools`, `copy_btns: 9`) |
| `/calendar/` | `390×844` P-A (×2) | `[0.811611 ×2]` | **`0.811611`** | `0` | `0` | **FAIL (비5게임 플랫폼)** (`of-today`, `.nx-rail`, `.of-dock`) |

*(참고: 로컬 검증 중 `ERR_NAME_NOT_RESOLVED`는 `ddragon.leagueoflegends.com` 원격 VM 네트워크 차단이며 로컬 404는 0건.)*

## 3. Queue 2 — GSC `/sitemap.xml` `'가져올 수 없음' · 발견 0` 실측 진단

### 검증된 정상 항목 (저장소·빌드 결함 0건)
- **`dist/sitemap.xml`**: `90,598B` · UTF-8 BOM 없음 · `<?xml`로 시작 · `ElementTree` 파싱 **`xml_valid: true`** · `155` URL · 중복 `0` · 단일 origin `https://tierq.pages.dev` · `lastmod` `2026-12-03..2026-12-30` (잘못된 형식 `0`) · `xhtml:link` `556`개.
- **`dist/robots.txt`**: `User-agent: *` / `Allow: /` / `Disallow: /api/` / `Sitemap: https://tierq.pages.dev/sitemap.xml` (`85B`).
- **`dist/_headers`**: `/sitemap.xml` → `Cache-Control: public, max-age=0, must-revalidate`, `Content-Type: application/xml; charset=utf-8` / `/robots.txt` → `text/plain; charset=utf-8`.
- **`dist/_redirects`**: `sitemap`·`robots` 일치 규칙 `0`건(`/ko/<허브>/` 301만 존재).
- **라이브 `goldmir-95.github.io`** (일반 UA · Googlebot UA 모두): `/sitemap.xml` **`200 OK`**, `90,598B`, `content-type: application/xml`, `has_bom: false`, `xml_valid: true`, `155` URL / `/robots.txt` **`200 OK`**, `text/plain; charset=utf-8`.

### 미검증 구간 (환경 제약 명시)
- 원격 VM 셸 DNS에서 `tierq.pages.dev` 해석 불가(`curl (6) Could not resolve host: tierq.pages.dev`).
- `google:browse` 도구는 검색 결과/사용자 입력 외 외부 URL 접근 거부 → 라이브 Cloudflare edge 응답(`cf-ray`, WAF/Bot Fight)은 본 환경에서 직접 취득하지 못함.

### 가능 원인 & 즉시 조치
1. **Cloudflare Security / Bots 설정 점검 (운영자 또는 외부 네트워크)**: Cloudflare 대시보드 → `tierq.pages.dev` → Security → Bots(`Bot Fight Mode` / Managed Challenge)가 Googlebot의 `/sitemap.xml` 요청을 차단·챌린지하지 않는지 확인.
2. **외부 네트워크 실측 (피클 228-A 등)**: `curl -sSI -A "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)" https://tierq.pages.dev/sitemap.xml` 로 `HTTP 200` · `content-type: application/xml` · `cf-ray` 확인.
3. **신규 `*.pages.dev` GSC 지연 페치 대응**: 파일·XML·헤더·robots 모두 정상이므로, GSC에서 **URL 검사 → `https://tierq.pages.dev/sitemap.xml` → 실제 URL 테스트**로 Googlebot 도달 여부를 즉시 확인하고, 도달 OK일 경우 `/sitemap.xml?v=1` 로 재제출(내일 12-31 URL 색인 재요청과 병행).

## 4. 후속 액션 요약
- **뮤즈 (228-B / 229-B)**: ① `/maplestory/` `390px` `DIV.job-head, SECTION.prerender-summary.nx-card` CLS `0.150103 → < 0.05` & 보스 체크 후 `copyBossSummary()` 클립보드 확인 ② `/calendar/` CLS `0.61/0.81 → < 0.05`(`#panel-list`, `.of-today`, `.nx-rail` 높이 예약) ③ `/wuwa/` 복사 접두사 `[TIERQ 명조]` 통일 검토 ④ `/arc-raiders/` `1280` 첫 무기 행 `top=802 → <= 800`.
- **피클 (228-A)**: ① 외부 네트워크에서 `tierq.pages.dev/sitemap.xml` Googlebot `curl -sSI` 확인 ② GA4 기본값 활성화·스테일 테스트 5묶음·줄임말 30건+ 진행.
