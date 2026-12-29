# TIERQ — Cloudflare Pages 전환 가이드 (운영자 3단계)

> 이 PR은 **준비만** 합니다. 머지·배포 전까지 구 도메인(`goldmir-95.github.io` · `goldmir-95-github-io.vercel.app`)이 그대로 운영됩니다.
> CORS 화이트리스트에는 새 주소(`tierq.pages.dev` · `tierq-api.vercel.app`)가 **추가**되어 구 주소와 병행 동작합니다.

## 전제 — 코드가 이미 지원하는 것
- `scripts/build.py`는 `SITE_ORIGIN`(canonical · sitemap.xml · robots.txt · og:url)과 `API_ORIGIN`(`<meta name="nexa-search-api">` · `<meta name="nexa-events-api">`) 환경변수를 받습니다. 둘 다 비우면 기존 구 도메인 기본값 그대로입니다.
- `site/static/js/chrome.js`는 `<meta name="nexa-events-api">` → 호스트 감지(`tierq.pages.dev` → `tierq-api.vercel.app`) → 구 기본값 순으로 이벤트 API 호스트를 고릅니다.
- API 3곳(`/api/events/pageview`, `/api/events/search`, `/api/search/unified`)의 CORS 화이트리스트에 `https://tierq.pages.dev`, `https://tierq-api.vercel.app`가 들어 있습니다.

## ① Cloudflare Pages 프로젝트 `tierq` 만들기
1. Cloudflare 대시보드 → **Workers & Pages → Create → Pages → Connect to Git** → `GoldMir-95/goldmir-95.github.io` 선택.
2. 프로젝트 이름: **`tierq`** → 주소가 `https://tierq.pages.dev` 로 잡힙니다.
3. Build settings
   - Production branch: **`source`**
   - Framework preset: **None**
   - Build command: **`python3 scripts/build.py --clean`**
   - Build output directory: **`dist`**
   - 환경변수(Production): **`SITE_ORIGIN=https://tierq.pages.dev`** · **`API_ORIGIN=https://tierq-api.vercel.app`**
4. 저장 후 첫 빌드가 끝나면 `https://tierq.pages.dev/` · `/ko/` · `/lol/` · `/sitemap.xml` 을 눈으로 확인합니다(HTML `<title>`·`og:site_name`·canonical 이 `tierq.pages.dev`/`TIERQ`인지).

## ② Vercel에 도메인 `tierq-api.vercel.app` 추가
1. Vercel → 프로젝트 `goldmir-95-github-io` → **Settings → Domains → Add**
2. **`tierq-api.vercel.app`** 입력 → 저장(Same project). `tierq-api.vercel.app` 는 Vercel 자동 도메인이라 DNS 설정이 필요 없습니다.
3. 확인: `curl -i -X OPTIONS https://tierq-api.vercel.app/api/search/unified -H "Origin: https://tierq.pages.dev" -H "Access-Control-Request-Method: GET"` → **204** + `access-control-allow-origin: https://tierq.pages.dev`
4. 확인: `curl -i https://tierq-api.vercel.app/api/events/pageview -X POST -H "Origin: https://tierq.pages.dev" -H "Content-Type: application/json" -d '{"browser_id":"<uuid>","path":"/__verify__","lang":"ko","is_test":true}'` → **202** + `"stored":true`

> 이 PR의 CORS 추가분이 Vercel Production 에 올라가 있어야 3·4가 통과합니다(이 PR은 Draft — 머지·배포 후에 진행).

## ③ 전환 검증 후 구 `github.io` 주소 처리
1. 새 주소에서 ①~② 검증(홈 헤더 통합검색 `705건 · 8/8 ok`, 이벤트 저장, `/lol` · `/tft` `noindex,nofollow`)이 모두 통과하고, Google Search Console·네이버 서치어드바이저에 `https://tierq.pages.dev/sitemap.xml` 을 제출 · 주소 변경(Change of Address) 도구를 신청합니다.
2. 정적 상수 바꾸기(컷오버 커밋 1개):
   - `config.json` `site_origin` → `https://tierq.pages.dev` (AdSense·GA 운영 호스트 가드도 이 값의 호스트를 따르므로 광고·분석 로더가 새 도메인에서 켜집니다)
   - 필요하면 `site_origin` 을 바꾸지 않고 `SITE_ORIGIN`·`API_ORIGIN` 만으로 먼저 병행 운영도 가능합니다(이때 광고·분석 로더는 구 호스트 가드라 새 도메인에서 꺼져 있음 — 의도된 안전 기본값).
3. 구 주소(`goldmir-95.github.io`)는 GitHub Pages 정적 호스팅이라 서버 **301 리다이렉트를 지원하지 않습니다**. 대신:
   - 구 저장소 `source` 에 최소 리다이렉트 `index.html`(meta refresh + `<link rel="canonical" href="https://tierq.pages.dev/">`)을 두거나,
   - GitHub Pages 에서 계속 같은 `dist` 를 서빙하되 canonical 이 새 도메인을 가리키게 두어 검색엔진이 새 주소로 모이게 합니다(정규 주소 = `tierq.pages.dev`).
4. 애드센스·서치콘솔·네이버·빙 소유확인은 새 도메인 기준으로 다시 등록될 때까지 구 도메인 레코드를 지우지 않습니다.

## 남은 것(이 PR 범위 밖)
- 헤더 가로 로고 PNG(`site/static/img/brand/nexa-logo-*.png`)는 워드마크가 **이미지**라 텍스트 치환 대상이 아닙니다. TIERQ 워드마크 원본으로 `scripts/make_brand_assets.py` 를 다시 돌려 교체가 필요합니다(현재는 alt 텍스트만 `TIERQ`).
- 리딤코드 쿠폰 페이지·일부 도구 페이지 본문의 `NEXA 추천` 같은 문구는 `scripts/tool_content.py`·`scripts/coupon_pages.py` 안에 하드코딩돼 있어 아직 `NEXA` 로 남습니다(브랜드 치환은 다음 컷오버 커밋에서).
