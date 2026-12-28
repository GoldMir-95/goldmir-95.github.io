# 189-C 라이브 프로덕션(`eac6b19`) 실사용 검수 보고서

- **작성 시각**: 2026-12-28 KST (Antigravity QA Lead)
- **검수 대상**: 실제 운영 배포 주소 `https://goldmir-95.github.io` (`source` HEAD `eac6b19`)
- **검수 도구**: `curl` + Playwright Chromium (`ignore_https_errors=True` — VM 프록시 TLS CA 우회용)
- **핵심 판정**: **✅ 9뷰포트 라이브 CLS 9/9 PASS (`<= 0.0374`) · `pageerror 0건` · `/Ko/ → /ko/` 클라이언트 리다이렉트 정상 · 초성 검색 & LoL 요약 복사 정상**
  - **추가 발견된 실제 UX/DOM 결함 2건(뮤즈 `189-B` 전달 권장)**:
    1. **`/silver-palace/` `3줄 답변 복사` 버튼 `onclick` 따옴표 이스케이프 깨짐** (`onclick="copyText("...")"` 형태 — `aria-label`·문구 속 큰따옴표로 속성 분할됨).
    2. **`/silver-palace/` `바로 교환 ↗` `<a>` 태그 `href` 누락 2건** (교환 URL 미지정 시 `<a>` 대신 비활성 처리 또는 `href` 가드 필요).
    3. **모바일 `390px` 첫 화면(Above the Fold) 개선 여지**: `/ko/@390`에서 `.nx172b`(`topY=178px`) 때문에 `h1`이 `774px`, 첫 카드(`.nh-card`)가 `1032px`로 밀림 / `/lol/@390`에서 `#champ-q`가 `1254px`, 첫 `.card`가 `1087px` / `/arc-raiders/@390` 총 높이 `12,082px (14.3×)`.

---

## 1. 핵심 경로 7종 HTTP 상태 · 콘솔 · 이미지 · 링크 · 라벨 감사

> **경로 구조 안내**: 독립 허브 6종(`silver-palace`, `lol`, `tft`, `pokemon`, `arc-raiders`, `codes`)은 설계상 `/ko/<slug>/`가 아니라 루트 `/<slug>/`가 정본 경로다. 따라서 `/ko/<slug>/`는 **`404`**, 정본 `/<slug>/`는 **`7/7` 전수 `HTTP 200`** 이다.

| 경로 (정본) | `/ko/<slug>/` | 정본 HTTP | `console.error` | `pageerror` | 이미지 (미로드/전체) | 비정상 링크 (`<a>`) | 내부 라벨 노출 |
|---|---|---:|---:|---:|---:|---:|---|
| `/ko/` | — | **`200`** | `1` *(AdSense DNS)* | **`0`** | `0/16` | `0/123` | **0건** |
| `/silver-palace/` | `404` | **`200`** | `1` *(AdSense DNS)* | **`0`** | `43/70` *(lazy WebP)* | **`2/77`** *(바로 교환 ↗)* | **0건** |
| `/lol/` | `404` | **`200`** | `74` *(ddragon DNS)* | **`0`** | `320/323` *(ddragon DNS)* | `0/73` | **0건** |
| `/tft/` | `404` | **`200`** | `86` *(ddragon DNS)* | **`0`** | `132/162` *(ddragon DNS)* | `0/64` | **0건** *(정규식 `15%` 1건은 `9.15% 1등` 승률 오탐)* |
| `/pokemon/` | `404` | **`200`** | `1` *(AdSense DNS)* | **`0`** | `113/126` *(lazy WebP)* | `0/71` | **0건** |
| `/arc-raiders/` | `404` | **`200`** | `1` *(AdSense DNS)* | **`0`** | `2/30` *(lazy WebP)* | `0/77` | **0건** |
| `/codes/` | `404` | **`200`** | `1` *(AdSense DNS)* | **`0`** | `0/2` | `0/203` | **0건** |

### `console.error` 및 이미지 미로드 원인 실측
- **AdSense (`ce=1` 공통)**: `https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-5619557886268899 (net::ERR_NAME_NOT_RESOLVED)` — VM 오프라인 DNS 차단으로 발생.
- **Riot Data Dragon (`/lol/` `ce=74`, `/tft/` `ce=86`)**: `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/... (net::ERR_NAME_NOT_RESOLVED)` — 동일 VM DNS 차단.
- **인라인 `data:image/webp;base64,...` (`/silver-palace/`, `/pokemon/`, `/arc-raiders/`)**: `loading="lazy"` 미디코딩 상태로, `new Image().decode()` 직접 디코딩 확인 시 **`{ok: true, nw: 160, nh: 160}`** 정상 WebP 데이터임을 확인(깨진 URL 아님).

---

## 2. 대소문자 URL 리다이렉트 & SEO 파일 검증

| 항목 | 실측 결과 | 판정 |
|---|---|---|
| `/Ko/` (`curl`) | `HTTP 404` (GitHub Pages 정적 `404.html` 반환) | 정상(설계) |
| `/Ko/` (Playwright 실브라우저) | 초기 `404` → `404.html`의 `location.replace(lower + ...)` 실행 → **`https://goldmir-95.github.io/ko/`** (`title: NEXA · 게임별 캐릭터·계산기·지도·티어표를 한 화면에`) | ✅ PASS |
| `/sitemap.xml` | **`HTTP 200`** · `<loc>` **`155`개** | ✅ PASS |
| `/robots.txt` | **`HTTP 200`** · `User-agent: * / Allow: / / Disallow: /api/ / Sitemap: https://goldmir-95.github.io/sitemap.xml` | ✅ PASS |

---

## 3. 라이브 실환경 9뷰포트 CLS · LCP · 가로 오버플로 (각 3회 반복)

| 경로 | 뷰포트 · 테마 | 판정 | CLS 최댓값 | 3회 실측값 | LCP 최댓값 | 가로 오버플로 | `pageerror` |
|---|---|---|---:|---|---:|---:|---:|
| `/ko/` | `360×800 dark` | **✅ PASS** | **`0.0036`** | `[0.0036, 0.0036, 0.0036]` | `212ms` | `0px` | `0` |
| `/ko/` | `390×844 dark` | **✅ PASS** | **`0.0035`** | `[0.0035, 0.0035, 0.0035]` | `232ms` | `0px` | `0` |
| `/lol/` | `390×844 dark` | **✅ PASS** | **`0.0204`** | `[0.0204, 0.0204, 0.0204]` | `500ms` | `0px` | `0` |
| `/lol/` | `1280×800 dark` | **✅ PASS** | **`0.0374`** | `[0.0374, 0.0374, 0.0374]` | `576ms` | `0px` | `0` |
| `/tft/` | `390×844 dark` | **✅ PASS** | **`0.0304`** | `[0.0304, 0.0304, 0.0304]` | `412ms` | `0px` | `0` |
| `/tft/` | `1280×800 dark` | **✅ PASS** | **`0.0283`** | `[0.0228, 0.0283, 0.0228]` | `436ms` | `0px` | `0` |
| `/silver-palace/` | `360×800 dark` | **✅ PASS** | **`0.0028`** | `[0.0028, 0.0026, 0.0028]` | `364ms` | `0px` | `0` |
| `/pokemon/` | `768×1024 dark` | **✅ PASS** | **`0.0028`** | `[0.0028, 0.0021, 0.0021]` | `504ms` | `0px` | `0` |
| `/arc-raiders/` | `768×1024 light` | **✅ PASS** | **`0.0000`** | `[0, 0, 0]` | `396ms` | `0px` | `0` |

> **요약**: **9/9 PASS** (전 경로 `CLS <= 0.0374`, `LCP <= 576ms`, 가로 오버플로 `0px`, `pageerror 0건`).

---

## 4. 초성 검색 & 커뮤니티 3줄 복사 실측

### 초성 검색
| 허브 | 입력 셀렉터 | 질의어 | 결과 |
|---|---|---|---|
| `/ko/` | `#q-inline` → `#q-inline-results` | `ㅅㄱㅌ` / `ㄹㅅㅇ` / `ㄹ` / `롤` / `실버` | **`10`건 / `1`건 / `12`건 / `11`건 / `12`건** (즉시 필터링 정상) |
| `/lol/` | `#champ-q` | `ㅈㅋㅅ` / `ㅅㄱㅌ` | `ㅈㅋㅅ` → 징크스 포함 `8`요소 매칭 정상 / `ㅅㄱㅌ` → 안내·초기화 버튼 표시 |
| `/lol/` | `#aug-q-0` | `ㅂㅅㄱㅌ` / `ㅅㄱㅌ` | 각 `1`요소 매칭 |
| `/tft/` | `#deck-q` | `ㅇㅅ` / `ㄹㅅㅇ` / `ㅅㄱㅌ` | `ㅇㅅ` → 전쟁기계 애쉬 리롤 매칭 / `ㄹㅅㅇ` → 클래식 진 표준형 매칭 / `ㅅㄱㅌ` → `조건에 맞는 덱이 없습니다` 정상 |
| `/silver-palace/` | `#search-input` | `ㅅㄱㅌ` / `ㄹㅅㅇ` / `리세마라` | 각 `1`건 표시 (`#sp-guide-search`는 `리세마라` `1`건, 초성 `ㄹㅅㅇ`·`ㅅㄱㅌ` `0`건 — 가이드 탭 초성 미지원 소견) |

### 커뮤니티 3줄 복사
- **`/lol/` (`결과 요약 복사`)**: **✅ PASS** — `navigator.clipboard.writeText` 호출 성공, canonical URL(`https://goldmir-95.github.io/lol/#tab-mayhem/cmp-brand:...`) + 깔끔한 3줄 텍스트 + `aria-live="polite"` 토스트(`비교 결과 요약을 복사했습니다.`) 표시 확인.
- **`/silver-palace/` (`3줄 답변 복사`)**: **⚠️ 결함 발견** — 버튼이 초기 hidden 탭 안에 있는 데다, HTML `onclick="copyText("...")"` 내부 큰따옴표가 이스케이프되지 않아 속성이 깨져 있음 (`aria-label="커뮤니티 3줄 답변 복사"` 버튼, 뮤즈 `189-B`에서 `data-copy` 속성 + `addEventListener` 방식으로 교체 권장).

---

## 5. 모바일 `390×844` 스크롤 높이 & 첫 화면(Above the Fold) 기준선 (뮤즈 `189-B` 비교용)

| 경로 | 총 높이 (`px`) | 화면 배수 (`÷844`) | `h1` Y (ATF) | 검색창 (`id`) Y (ATF) | 첫 카드 Y (ATF) | 주입 섹션 (`topY`) |
|---|---:|---:|---|---|---|---|
| `/ko/` | **`4,610px`** | `5.5×` | `774px` (`True`) | `#q-inline` `6px` (`True`) | `.nh-card` **`1,032px` (`False`)** | `.nx172b` (`178px`), `.nx170-wrap` (`3,336px`) |
| `/silver-palace/` | **`6,441px`** | `7.6×` | `130px` (`True`) | `#search-input` `162px` (`True`) | `.db-card` `697px` (`True`) | `.nx164` (`4,823px`) |
| `/lol/` | **`7,661px`** | `9.1×` | `162px` (`True`) | `#champ-q` **`1,254px` (`False`)** | `.card` **`1,087px` (`False`)** | `.nx164` (`5,584px`) |
| `/tft/` | **`5,268px`** | `6.2×` | `140px` (`True`) | `#deck-q` `357px` (`True`) | `.tft-tablecard` `347px` (`True`) | `.nx166` (`2,816px`), `.nx164` (`3,748px`) |
| `/pokemon/` | **`7,596px`** | `9.0×` | `158px` (`True`) | `#pk-q` `807px` (`True`) | `.pk-gift` `439px` (`True`) | `.nx166` (`2,724px`) |
| `/arc-raiders/` | **`12,082px`** | `14.3×` | `136px` (`True`) | `#wq` `612px` (`True`) | `.nx-card` `440px` (`True`) | `.nx166` (`6,931px`) |
| `/codes/` | **`8,009px`** | `9.5×` | `128px` (`True`) | `#co-q` `488px` (`True`) | `.nx-card` `269px` (`True`) | 없음 |

> 참고: 오픈 PR `#336`(`188-B`: 실버 로스터 CLS `:empty` 예약)이 대기 중이며, `189-A`·`189-B` PR은 아직 미제출 상태. 제출 즉시 본 기준선 대비 전후 비교 결합 회귀 검수 예정.
