# 222-A — `/lol/` 580KB 외부 분리 설계 메모 (뮤즈 `220-B` 핸드오프 수용)

> 기준: `origin/source` `bd1d778` · `site/extra/lol/index.html` 실측 **580,568B** — 인라인 `#lol-data` JSON 131,320B(내부 131,265B) · 메인 `<script>` 243,241B(내부 243,224B) · `<style>` 2블록 136,794B(127,379 + 9,415B) · 나머지 마크업·소형 스크립트 69,213B. 이번 PR은 `site/extra/lol/index.html`을 건드리지 않고 설계만 남긴다.

1. **구조** — 인라인 3덩어리를 `/assets/` 정적 파일로 분리한다: `#lol-data` → `site/static/data/lol-data.json`(또는 `window.__LOL_DATA__=` JS), 메인 스크립트 → `site/static/js/lol-hub.js`, `<style>` 2블록 → `site/static/css/lol-hub.css`. `copy_static()`이 `site/static/**`를 `dist/assets/**`로 통째 복사하고 `build_extra()`가 `site/extra/lol/`의 모든 파일도 자리표시자 치환해 복사하므로, 새 파일을 `site/static/`에 두면 빌드 스크립트 수정 없이 배포된다(단 `site/static/js`·`css`의 브랜드 치환 대상).
2. **캐시 버스팅** — 기존 관행 `?v={{BUILD_ID}}`(전 사이트 콘텐츠 해시 10자)를 붙이거나 `search-<BUILD_ID>.json`처럼 파일명에 해시를 박는다. `_headers`가 `/assets/*`를 `max-age=31536000, immutable`, `/assets/data/*`를 `300`으로 잡으므로 해시 없는 경로에 내용만 교체하면 1년 스테일 — 반드시 `?v={{BUILD_ID}}` 또는 해시 파일명을 쓴다(HTML 자체는 짧은 캐시).
3. **로딩 순서** — 현재는 `#lol-data` 바로 다음 인라인 스크립트가 `var D = JSON.parse(document.getElementById('lol-data').textContent)`를 동기 실행하고 끝에서 `init()`을 부른다. ①JSON을 JS(`window.__LOL_DATA__=…`)로 내보내 본체보다 먼저 로드하거나 ②본체를 `defer`로 내리고 `DOMContentLoaded`에서 `fetch('/assets/data/lol-data.json?v={{BUILD_ID}}')` 후 `init()`을 부르는 2안 중 하나를 고른다(CSS는 `<head>`의 `<link>`로 올려 FOUC 방지). `lol-solo-data.js`·`lol-solo.js`·`nexa-164-165b.js` 등 기존 `defer` 스크립트와의 상대 순서를 고정하고, `{{BASE}}` 자리표시자가 메인 JS 안에 있으므로 외부 JS에서 상대경로로 바꾸거나 빌드 치환을 유지한다.
4. **예상 절감** — HTML 580,568B → 약 69KB(−88%), 분리분 JSON 131KB·JS 243KB·CSS 137KB. 첫 방문 전송량(gzip 후)은 비슷하지만 HTML 파싱량·LCP·TTFB가 줄고, 두 번째 방문부터 `/assets/*` immutable 캐시로 3파일 0B 재전송(현재 인라인 580KB는 매번 HTML로 재전송).
5. **주의점** — ①`build_extra()`는 `site/extra/` 안 미치환 `{{…}}`를 만나면 `die()` ②`#lol-data`를 HTML에서 정규식으로 파싱하는 소비처가 많아 함께 고쳐야 한다: `scripts/compute_meta_deltas.py`(`read_lol_data`)·`four_games_integrity_audit.py`·`patch_pipeline_check.py`·`check_build.py`·`build_overlay_bundle.py`·`tests/149a_meta`·`154a`·`123a`·`104a`·`127a`·`214a`·`215a`·`218a` 등 ③`#lol-data`는 `application/json` 스크립트라 `</script>` 이스케이프와 `JSON.parse` 소비처를 그대로 유지해야 하고 ④`immutable` 캐시 때문에 롤백 시 `BUILD_ID`가 달라져야 전파된다 ⑤이번 PR에서는 파일 미변경(분리 작업은 별도 차수·별도 PR).

## 225-A 실행 메모 — 1차 구현 (Draft PR)

- **방식**: 원본 `site/extra/lol/index.html` 은 SSOT 로 그대로 두고, `scripts/build.py::externalize_lol_hub()` 가 **빌드 산출물 `dist/lol/index.html` 에서만** 인라인 덩어리를 분리한다. `#lol-data` 를 정규식으로 읽는 소비처(`four_games_integrity_audit` · `compute_meta_deltas` · `patch_pipeline_check` · `build_overlay_bundle` · 123a/149a/154a/214a 등 약 40개 테스트)를 건드리지 않아 회귀 위험이 가장 낮다.
  - `<style>` 3블록 → `/assets/css/lol-hub.css`(첫 블록) · `/assets/css/lol-hub-2.css`(나머지) — 공통 CSS(nexa-chrome 등) 앞뒤 **원래 캐스케이드 위치 그대로** `<link>` 로 교체
  - `<script id="lol-data" type="application/json">` → `/assets/js/lol-data.js` (`window.__LOL_DATA__=…`) — 동기 클래식 스크립트로 같은 자리에서 실행
  - `#lol-data` 바로 뒤 메인 `<script>` → `/assets/js/lol-hub.js` — 동기 클래식 스크립트, `D` 파싱은 `window.__LOL_DATA__` 우선 + DOM 폴백
  - 공용 소비 JS 2개(`site/static/js/nexa-132b.js` 3곳 · `site/static/js/lol-solo.js` 1곳)도 `window.__LOL_DATA__` 우선 + DOM 폴백으로 정합
- **실측**: `dist/lol/index.html` **597,241B → 84,931B (−85.8%)** · 분리 파일 CSS 137,884B · JSON 131,313B · JS 243,289B (모두 `?v=<BUILD_ID>` 로 immutable 캐시 버스팅). 소스 기준 580,568B 대비로는 69KB + 빌드 주입 공통 크롬 ~16KB.
- **검증**: `build.py --clean` · `check_build.py` 0/0 · `verify_images.py` 0/0 · `run_js_tests.py` OK · Playwright 390/1280 `#tab-*` 5탭 전환·렌더 텍스트/문서 높이/CLS(390 0.00553 · 1280 0.02527)가 분리 전과 동일 · 404/콘솔/페이지 오류 0 · GA4 활성(CF_PAGES=1) 빌드에서도 주입 확인.
- **후속**: 2차에서 원본 소스를 `site/static/` 파일로 옮기고 소비처·테스트 40여 곳을 정리하면 편집성·HTML 추가 절감이 생깁니다(이번 Draft 범위 밖).
