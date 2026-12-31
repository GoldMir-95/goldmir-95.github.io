# 255-A · 애드센스 제거(무광고 클린 모드) · `/tft/` H1 정합

> 2026-12-31 KST · TIERQ(GoldMir-95/goldmir-95.github.io) · 작업 브랜치 `feat/255a-remove-adsense-and-tft-h1`
>
> 운영자 전략 결정: **무광고 클린 모드 전환** — AdSense 스크립트·소유확인 메타·`ads.txt`·게시자 ID 를 소스와 빌드 산출물에서 완전히 제거했다.
> 보류(재연동) 조건: **독립 도메인 확보 + 일 1,000명 이상 도달 시**. 그때까지 광고는 싣지 않는다.

## 1. 왜 지금 끄는가 (보류 이유)

- 현재 운영 주소는 `https://tierq.pages.dev`(Cloudflare Pages) — **독립 소유 도메인이 아니다**. AdSense 는 도메인 단위 소유 확인·`ads.txt`(도메인 루트)가 전제라 지금 상태에서는 정상 게재·수익 배분이 안 된다.
- 방문 규모가 광고 수익이 의미 있는 수준이 되기 전이라, 광고 스크립트로 얻는 것보다 **초기 체감 속도·CLS/LCP·심사(AdSense 정책) 리스크**가 크다.
- 그래서 **독립 도메인 확보 + 일 1,000명 이상 도달**까지 보류한다. 그때 이 문서 §5 절차로 되살린다.
- `/lol/` 만은 **뮤즈 251-B 독점 파일**(`site/extra/lol/index.html`)이라 255-A 차수에 건드리지 않았고, 251-B 가 같은 방식으로 메타·스크립트를 제거했다(2026-12-31 PR #432). **256-A 에서 유예를 해제해 `/lol/` 포함 162/162 전체 HTML 이 무광고 클린 모드 영구 잠금이다(§4).**

## 2. 제거한 위치 (정확한 파일/줄)

### 2-1. 설정 · 템플릿

| 파일 | 제거한 내용 |
|---|---|
| `config.json` | `adsense.client` `ca-pub-5619557886268899` → `""`, `adsense.enabled` `true` → `false`(보류 표시로 키는 유지), `_notes.adsense` 를 무광고 클린 모드 설명으로 교체 |
| `site/templates/base.html` | `<head>` 의 `{{ADSENSE_META}}` 한 줄 제거(`{{VERIFY}}` 다음) |
| `site/templates/coupon-page.html` | `<head>` 의 `{{CP:ADSENSE_META}}` · `{{CP:ADSENSE_SCRIPT}}` 두 줄 제거 |

### 2-2. 독립 허브 `site/extra/*/index.html` — 13종 × 2줄 = 26줄

각 파일 `<head>` 의 소유확인 메타 한 줄 + 인라인 로더 `<script>` 한 줄을 제거했다.

- `arc-raiders` · `calendar` · `codes` · `feed` · `genshin` · `maplestory` · `my` · `pokemon` · `silver-palace` · `starrail` · `sts2` · `tft` · `wuwa`
- 제거한 두 줄의 형태(예: `tft/index.html` 8~9행):
  - `<meta name="google-adsense-account" content="ca-pub-5619557886268899" />`
  - `<script>(function(){if(location.hostname==='goldmir-95.github.io'){var s=document.createElement('script');s.async=true;s.src='https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5619557886268899';s.crossOrigin='anonymous';document.head.appendChild(s);}})();</script>`
- **`site/extra/lol/index.html` (9~10행) 은 255-A 미수정** — 뮤즈 251-B(PR #432, 2026-12-31)가 같은 2줄을 제거 완료했다(§4).

### 2-3. 빌드 스크립트 `scripts/build.py`

| 위치(구) | 처리 |
|---|---|
| `ADSENSE_SCRIPT_URL` 상수 + 089 주석 | 제거 |
| `ADSENSE_PROD_HOST` 상수 | **`PROD_HOST` 로 이름 변경**(독립 허브의 `location.hostname` 가드 치환에만 계속 사용 — `unify_brand_assets`) |
| `adsense_loader_snippet()` | 제거 |
| `_EXTRA_APP_REQUIRED_MARKERS` 의 `("AdSense 소유확인 메타", …)` | 제거 |
| `Site.__init__` 의 `self.adsense_prod_host` | `self.prod_host` 로 이름 변경 |
| `render_page()` 의 `"ADSENSE_META": self.adsense_account_meta()` | 제거 |
| `analytics_snippet()` 의 adsense 로더 블록 · `adsense_account_meta()` | 제거(GA4 로더만 남음) |
| `GOOGLE_ADS_TXT_AUTHORITY` 상수 | 제거(게시자 레코드용) |
| `build_ads_txt()` · `main()` 의 `site.build_ads_txt()` | **보류(주석 전용)로 축소** — 게시자 레코드는 쓰지 않는다(아래 §2-5) |
| 모듈 docstring 의 `ads.txt` 목록 | 제거 |

### 2-4. 검사 · 쿠폰 · 검증 스크립트

| 파일 | 처리 |
|---|---|
| `scripts/check_build.py` | `ADSENSE_GUARD_TOKEN` · `ADSENSE_META_RE` · `check_adsense_host_guard()` 제거 → **`check_no_adsense_clean_mode()`** 로 교체(무광고 가드). `check_extra_apps()` 의 애드센스 존재 단언 제거 |
| `scripts/coupon_pages.py` | `_adsense_parts()` 제거, `values` 의 `CP:ADSENSE_META` · `CP:ADSENSE_SCRIPT` 제거 |
| `scripts/validate_ananta_launch_ready.py` | `_COMPLETE_HUB_HTML` 의 애드센스 메타 한 줄, 계약 항목 `("AdSense 소유확인 메타", …)` 제거 |

### 2-5. `ads.txt` 처리 — 보류(주석 전용)

- 실제 존재: 소스 저장소에는 `site/ads.txt` 가 없다. `dist/ads.txt` 는 `scripts/build.py` 가 생성하던 산출물이며,
  **CI(`.github/workflows/deploy-pages.yml` 84·152행)가 `dist/ads.txt` 존재를 요구한다**(워크플로는 수정 금지).
- 그래서 **제거가 아니라 보류 처리**로 확정했다: `build_ads_txt()` 가 **게시자 레코드 없이 보류 주석만 있는 `dist/ads.txt`**(`# TIERQ — ads.txt (255-A 무광고 클린 모드 · 보류)`)를 쓴다.
  - `google.com, pub-…, DIRECT, …` 레코드 0 · `ca-pub-` 0 · `pub-<16자리>` 0. 라이브 `GET /ads.txt` 는 **200 · 주석 전용**.
  - `check_build.py > check_no_adsense_clean_mode()` 가 `dist/ads.txt` 의 레코드(`^google\.com,`)·`ca-pub-`·`pub-\d{16}` 존재를 오류로 막는다.
- 커밋된 미러 `dist/**` 는 이번 PR 에서 건드리지 않았다(`dist/**` 수정 금지 · 원복). 다음 빌드에서 보류 주석본으로 대체된다(배포는 CI·CF Pages·Vercel 이 소스에서 매번 새로 빌드).
- 광고 슬롯(`<ins class="adsbygoogle">` · `data-ad-client` · `data-ad-slot` · `adsbygoogle.push`)은 저장소 전체에 **0건**이라 제거할 빈 슬롯은 없었다.

### 2-6. 무광고 가드 (재발 방지)

- `scripts/check_build.py > check_no_adsense_clean_mode()`: `dist/**/*.html`(**유예 없음** — 256-A 부터 `lol/index.html` 포함 전체)에서
  `pagead2.googlesyndication.com` · `google-adsense-account` · `adsbygoogle` · `ca-pub-` **0건**, `dist/ads.txt` 는 **보류 주석만**(게시자 레코드 0)을 강제.
  ci 의 `check_build.py` 단계에서 바로 실패한다.
- `tests/255a/test_255a_clean_mode.py`: fresh `dist/`(frozen 아님 — 빌드 직후) 가드 + 소스/템플릿/허브/config 검사 + 게이트 동작 시험(임시 사본에 애드센스 주입 시 오류 검출).
- 기존 089·090·091a·092a·094a·107a·109a·114a·124a·147a·210a 시험의 "애드센스 존재" 단언을 무광고 정책으로 현행화했다.

## 3. `/tft/` H1 정합 (`19.2` → `19.2b`)

- `site/extra/tft/index.html` 의 `<h1>`: `롤토체스 <em>19.2 메타 덱 티어표</em>` → **`롤토체스 <em>19.2b 메타 덱 티어표</em>`**
- 근거: 실시간 메타 스냅샷 `data/generated/tft-live-meta.json` 의 `patch` 가 **`19.2b`**(OP.GG 라이브 라벨 19.2b · Data Dragon 16.24.1)이고, 246-D 헤더 동기화 JS(`tierq-211b-tft.js`)가 배지·LIVE 바를 `19.2b` 로 갱신한다. 정적 H1 만 `19.2` 로 남아 첫 페인트에서 불일치였다.
- 부제·LIVE 바: 정적 초기값(패치 배지 `패치 19.2`, LIVE 바 `패치 19.2 · 2026-12-29 확인`)은 데이터 기준(19.2 덱 집계 · 19.2 공식 패치 노트)이고, 라이브 메타 적용 시 JS 가 `patch: "19.2b"` 로 갱신한다(246-D 계약 — `liveTextParts` 테스트가 19.2b 기대).
- 246-D / 248-B / 252-A 회귀 가드(`tests/246d`, `tests/248b`, `tests/252a`)는 무수정 통과(CLS 0/0 유지 — H1 문자열만 교체, 레이아웃/CSS 무변경).

## 4. `/lol/` 잔존 → 251-B(PR #432) 제거 완료 · 256-A 유예 해제

- **완료(2026-12-31)**: 뮤즈 251-B 가 PR **#432**(`4a7170d0` 병합)로 `site/extra/lol/index.html` 의 애드센스 소유확인 메타 + 로더 2줄을 제거했다.
  라이브 `/lol/` 에서 `googlesyndication` · `ca-pub-5619557886268899` · `google-adsense-account` · `adsbygoogle` **0건** 확인 — 이로써 전 사이트(162 HTML)가 무광고다.
- **256-A 유예 해제(영구 잠금)**:
  1. `scripts/check_build.py` — `ADSENSE_CLEAN_EXEMPT = ("lol/index.html",)` → **`()`**(빈 튜플). 이제 `check_no_adsense_clean_mode()` 가 `lol/index.html` 을 포함한 **162/162 전체 HTML** 을 검사한다(면제 0 · 영구 잠금).
  2. `tests/255a/test_255a_clean_mode.py` — 옛 `test_lol_extra_hub_is_untouched_by_255a`("lol 광고 2줄 그대로" 단언)를 `test_lol_extra_hub_is_clean_mode_locked_256a`("/lol/ 포함 전체 162 HTML 무광고 클린 모드")로 갱신. fresh dist 검사도 `lol/` 제외 → 전체 포함으로 바꿨고, 게이트 주입 시험도 lol 애드센스 메타를 오류로 검출하는지 확인한다. `test_clean_mode_exempt_is_empty_and_lol_is_locked` 로 `ADSENSE_CLEAN_EXEMPT == ()` 를 고정했다.
  3. `tests/089/*` · `tests/091a/*` · `tests/124a/*` 의 `lol` 유예 조건은 남아 있어도 무해(lol 이 이미 무광고라 통과) — 별건 정리 대상.
  4. `config.json` 은 그대로(이미 `client=""` · `enabled=false`).

## 5. 1분 복구 절차 (재연동 조건 충족 시)

전제: **독립 도메인 확보 + 일 1,000명 이상 도달**. 그 전에는 되살리지 않는다.

### 방법 A — 커밋 되돌리기(가장 빠름, 1분)

255-A 병합 커밋(PR #431 merge, `source` SHA 는 Issue #32 보고에 기록)이 제거·H1 변경을 한 커밋에 담고 있다.

```bash
git fetch origin source && git checkout -B feat/adsense-restore origin/source
git revert -m 1 <255-A merge commit SHA>       # 또는: git revert <255-A 커밋 SHA>
# H1 19.2b 는 유지하고 싶으면 revert 후 site/extra/tft/index.html 의 <h1> 만 19.2b 로 다시 맞춘다.
python3 scripts/build.py --clean && python3 scripts/check_build.py
git push -u origin feat/adsense-restore && gh pr create --base source --fill
```

### 방법 B — 수동 패치 요약(필요한 최소 4곳)

1. `config.json` → `"adsense": { "client": "ca-pub-XXXXXXXXXXXX", "enabled": true }` (새 게시자 ID)
2. `scripts/build.py`
   - `ADSENSE_SCRIPT_URL = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js"` + `adsense_loader_snippet(client, host)`(089 가드 인라인 로더)
   - `analytics_snippet()` 에 `if ads.get("enabled") and client: bits.append(adsense_loader_snippet(client, self.prod_host))`
   - `adsense_account_meta()` → `render_page` 의 `"ADSENSE_META": self.adsense_account_meta()`
   - `build_ads_txt()` 의 보류 주석을 게시자 레코드로 바꿔 `dist/ads.txt` 에 `google.com, pub-<16자리>, DIRECT, f08c47fec0942fa0` 를 쓴다.
3. `site/templates/base.html` → `{{VERIFY}}` 다음 줄 `{{ADSENSE_META}}` · `site/templates/coupon-page.html` → `{{CP:ADSENSE_META}}` · `{{CP:ADSENSE_SCRIPT}}` + `scripts/coupon_pages.py` 의 `_adsense_parts(site)` 복원
4. `site/extra/*/index.html` 13종 + `lol` → `<head>` 에 소유확인 메타 + 호스트 가드 로더 한 줄씩 추가(또는 방법 A 로 일괄 복원)
5. `scripts/check_build.py` 의 `check_no_adsense_clean_mode()` 를 089 `check_adsense_host_guard()` 로 되돌리고, 테스트(089·255a 등)도 원복.

> 되돌린 뒤에는 반드시 `python3 scripts/build.py --clean` → `check_build.py` → 배포 → 라이브에서 `googlesyndication` 1건(로더) · `google-adsense-account` 메타 1건 · `/ads.txt` 200 을 확인한다.
