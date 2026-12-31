# 252-A — /tft/ 바닥 점프 스크롤 CLS 수리 · 154-A overlay 번들 정합

## 1. 154-A overlay 번들 2건 해소

`python3 -m pytest tests/154a -q` 기준 커밋된 번들(`overlay-app/api/generated/{tft,lol}.json`)이
최신 빌더 출력과 달라 2건이 실패했다(23개 중 2 failed).

- 원인: 247-A(12-31)가 `data/tft/meta.json`(updated_at 2026-12-31T12:57:10+09:00, 덱 stats·티어 갱신)과
  `data/generated/meta-deltas.json`(LoL 일별 스냅샷 롤링으로 baseline_required=false·trend=same/delta 채움)을
  갱신했는데 `scripts/build_overlay_bundle.py` 를 재실행하지 않아 번들이 12-29 기준에 머물렀다.
- 수리: `python3 scripts/build_overlay_bundle.py` 재생성만 수행(스크립트 변경 0).
  - `tft.json` 35,988B raw / 9,351B gzip · `lol.json` 37,550B raw / 8,228B gzip · `silver-palace.json` 32,773B raw / 11,087B gzip — 셋 다 50KB(51,200B) 미만.
  - `python3 scripts/build_overlay_bundle.py --check` → `overlay bundles up to date`.
  - `pytest tests/154a -q` → **23 passed**.

## 2. /tft/ 바닥 점프 스크롤 CLS 0.41 수리

### 원인 (Playwright 실측, `https://tierq.pages.dev/tft/`)
- 초기 정착 CLS 는 390·1280 모두 0. 한 번에 `window.scrollTo(0, scrollHeight)` 로 점프하면
  390 에서 **layout-shift 0.40984**(t≈7722ms) · 1280 에서 **0.17555** 가 1건 발생하고 shift 원소는 `footer.foot.nx-footer`.
- 지연 이미지가 아니라 **prerender 요약 카드 2장**이었다. `site/static/css/nexa-chrome.css` 의
  `.prerender-summary { content-visibility: auto; contain-intrinsic-size: auto 320px; }` 가
  화면 밖 카드를 320px 로 예약하는데, 스크롤로 뷰포트에 들어오면 실높이로 커진다:
  - `section.prerender-summary[data-seo-related="tft"]`: 322px → 677px (+355) @390
  - `section.prerender-summary[data-prerender-summary="tft"]`: 322px → 313px (−9) @390
  - 문서 높이 390 6,996 → 7,342 (+346) · 1280 4,444 → 4,779 (+335) → 푸터가 그만큼 아래로 밀림.
  - 지연 이미지(`loading="lazy"`, 전부 `width`/`height` 속성 보유)는 예약 크기 그대로 로드돼 shift 에 기여하지 않았다.

### 수리 (최소 수정 · 225-A ARC 와 같은 선례)
`site/extra/tft/index.html` 인라인 `<style>` 끝에 고특이도 오버라이드 1줄 추가:

```css
html[data-nxs-game="tft"] .prerender-summary { content-visibility: visible; contain-intrinsic-size: none; }
```

전역 `nexa-chrome.css` 규칙은 다른 페이지 영향 없게 그대로 둔다(ARC 는 225-A 에 같은 오버라이드 보유, 포켓몬은 181-B).

### 결과
| 지표 | 수리 전 (live) | 수리 후 (로컬 빌드 실측) |
|---|---|---|
| 초기 정착 CLS 390 | 0 | 0 |
| 초기 정착 CLS 1280 | 0 | 0 |
| 바닥 점프 스크롤 CLS 390 | 0.40984 (footer) | 0 |
| 바닥 점프 스크롤 CLS 1280 | 0.17555 (footer) | 0 |
| 문서 높이 390 / 1280 (스크롤 전후) | 6996→7342 / 4444→4779 | 7320→7320 / 4779→4779 |

- 재점프(위→아래 2회차)에도 CLS 0. `246-D` 11/11 수치·`12-26 대비 변동` 라벨은 무회귀(`pytest tests/246d tests/248b` 통과).
- 회귀 가드: `tests/252a/test_252a_tft_scroll_cls_guard.py` (오버라이드 규칙 존재·특이도·로드 순서).
