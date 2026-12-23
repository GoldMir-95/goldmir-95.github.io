# 개인정보처리방침 수정 초안 — 실제 서비스 코드 대조 (P1-7)

> **상태: 초안(PR 포함용).** 운영 방침 본문(`data/pages.json` 의 `privacy`)은 이 PR에서 **고치지 않았습니다.**
> 확정·번역(ko/en/zh-Hant)·배포는 사용자/메인이 결정합니다.
> 이 문서는 2026-12-23 시점의 **실제 빌드 코드·산출물**을 대조해, 현재 방침 문구와 다른 점과 제안 문구를 정리합니다.

## 1. 현재 방침 vs 실제 코드 — 대조 결과

현재 방침: `data/pages.json` → `pages.privacy` (수정일 `updated_at: 2026-12-15`), 렌더: `build.py static_body()/static_jsonld()` → `/{ko,en,zh-hant}/privacy/`.

| # | 현재 문구(요약) | 실제 코드·산출물 (2026-12-23) | 판정 / 제안 |
|---|---|---|---|
| 1 | "회원가입·로그인·뉴스레터가 없고 이름·전화번호·주소를 받지 않습니다" | 로그인·계정·폼 없음. (giscus 댓글도 P1-1로 전면 제거) | 그대로 맞음. "댓글 기능 없음(GitHub 로그인 불필요)" 한 줄 보강 가능 |
| 2 | "직접 받는 개인정보는 문의 메일 주소와 내용뿐" | 문의 메일 `config.contact_email` = goldmir100@gmail.com, `/{lang}/contact/` | 맞음 |
| 3 | "**지도 진행률만** 브라우저 저장소에 남고 서버로 전송되지 않습니다" | 실제로는 지도 진행률만이 아니라 **60여 개 localStorage 키**에 즐겨찾기·최근 방문·최근 검색어·리딤 코드 사용 기록·숙제 체크·보유 캐릭터·파티 편성·쿠폰 도구 상태·테마·행동 집계 버퍼 등이 남습니다. 서버 전송은 여전히 없습니다. 목록: `docs/domain-migration-localstorage.md` | **수정 필요** — "지도 진행률" → "브라우저 저장소(localStorage)에 저장되는 아래 항목" 요약+X(내보내기)로 전체 목록 안내 |
| 4 | "광고를 켜면 Google을 포함한 제3자가 쿠키를 사용해 광고를 게재할 수 있습니다" / "**현재는 Google AdSense를 사용할 예정**" | AdSense는 **이미 게재 중**: `config.adsense = {client: ca-pub-5619557886268899, enabled: true}`, `ads.txt` 실제 레코드 생성. `adsbygoogle.js` 는 `build.py adsense_loader_snippet()` 이 **운영 호스트(`goldmir-95.github.io`)에서만** 동적 주입(089). 소유권 메타 `google-adsense-account` 와 `ads.txt` 는 정적 | **수정 필요** — "사용할 예정" → "Google AdSense를 사용하고 있습니다". 호스트 가드 문장은 넣지 않아도 무방(기술 구현) |
| 5 | "방문 통계를 켜면 Google Analytics 또는 호스팅 제공자의 통계 도구로 페이지 조회 수 같은 집계 값만 확인" | P1-6: `config.analytics.enabled=false`·`ga4_id=""` 로 **기본 비활성**. enabled=true + 유효 ga4_id 일 때만 gtag 스니펫 출력, `send_page_view:false` 로 자동 페이지뷰를 끄고 `chrome.js` 가 문서당 1회만 전송. 전송 전 `sanitizeForForward()`: 검색어 원문(q)·제목·라벨·항목명은 **존재/길이 버킷만**, href/path 는 **경로만(쿼리·해시 제거)**, 이메일·전화번호는 버림, 허용 목록 밖 키(ref·memo·email 등)는 버림. 호스팅 제공자(GitHub Pages)는 자체 접속 로그를 가질 수 있음 | **구체화 필요** — "현재 방문 통계(GA4)는 꺼져 있고, 켜더라도 검색어 원문·이메일 등 개인을 알아볼 정보는 보내지 않습니다" |
| 6 | (없음) 로컬 행동 집계 | `chrome.js`: `nexa:analytics:v1`(조회 경로·검색어·클릭·즐겨찾기, 최근 120건, 이 브라우저에만) + `nexa:analytics:optout="1"` 로 수집 끄기. `nexa-community-demand.js` 도 `nexa:community-demand:v1`·`:optout`, DNT/GPC 존중 | **추가 권장** — "브라우저에만 남는 이용 기록이 있고, 끄거나 지울 수 있습니다" |
| 7 | "페이지에는 Google Fonts 같은 외부 글꼴이나 스크립트를 쓰지 않습니다. 광고를 켜는 경우에만 광고 스크립트가 외부에서 로드됩니다" | 외부 글꼴·CDN 없음(자체 호스팅 CSS/JS/이미지). 외부 스크립트: ① AdSense(`pagead2.googlesyndication.com`, 운영 호스트에서만) ② 조건부 GA4(`googletagmanager.com`, 기본 꺼짐 — 켜졌을 때만). giscus(`giscus.app`) iframe 은 P1-1 로 **제거** | **수정 필요** — "광고 스크립트" + "선택적 통계 스크립트(기본 꺼짐)"로 표현 |
| 8 | (giscus 관련 문구는 방침에 없음) | 댓글 기능(GitHub Discussions) 제거. 방침 쪽 변경 불필요. 아직 GitHub Discussions 자체(기존 스레드)는 지우지 않았으므로 "사이트에서 댓글을 받지 않습니다"는 이제 사실 | 유지/한 줄 보강 가능 |
| 9 | "이용자 계정이나 데이터베이스에 개인정보를 저장하지 않습니다. 사이트가 직접 수집하는 정보는 없습니다" | 서버·DB 없음. 빌드는 정적 파일만 생성. 검색 인덱스 JSON fetch 는 자기 도메인 파일 1건(`search.js`, `credentials: same-origin`) | 맞음(광고·통계 제3자 처리는 아래 항목에서 다룸) |
| 10 | "호스팅 제공자(GitHub Pages)는 접속 IP·브라우저 종류·요청 시각 접속 기록을 처리할 수 있습니다" | 배포: GitHub Actions → GitHub Pages. `_headers` 는 GitHub Pages에서 효력 없음 | 맞음 |
| 11 | "개인 맞춤 광고는 Google 광고 설정…aboutads.info…policies.google.com/technologies/partner-sites" | 링크 그대로 유효한 외부 안내 링크 | 그대로 |
| 12 | "브라우저 설정에서 쿠키 차단·삭제, 지도 진행률은 사이트 초기화 버튼이나 브라우저 데이터 삭제" | 사이트 자체 쿠키 없음(AdSense·GA4가 제3자 쿠키를 쓸 수 있음). 로컬 기록은 브라우저 데이터 삭제로 지워지고, P1-6 의 `NEXA_ANALYTICS.setEnabled(false)`/`analytics.optout` 로 수집만 끄기 가능. 도메인 이전 대비 내보내기/복원 설계: `docs/domain-migration-localstorage.md` | **수정 권장** — "초기화 버튼"은 일부 화면만 해당한다고 명확히 |
| 13 | "만 14세 미만 아동의 개인정보를 알면서 수집하지 않습니다" | 계정·수집 없음 | 그대로 |
| 14 | "방침이 바뀌면 이 페이지를 고치고 수정일을 갱신, 중요한 변경은 첫 화면에서도 알립니다", 문의 `{email}` | `updated_at` 표시 로직 `static_body()`/JSON-LD `dateModified`, 문의 `config.contact_email` | 그대로. 이 초안 반영 시 수정일을 실제 반영일로 갱신 |

### 실제 코드 근거

- AdSense 로더: `scripts/build.py` `ADSENSE_PROD_HOST`(config `site_origin` 호스트 파생) · `adsense_loader_snippet()` · `adsense_account_meta()` · `analytics_snippet()`(adsense 분기). `scripts/check_build.py check_adsense_host_guard()`.
- 광고 상태: `config.json` `adsense.{client,enabled}` → `build_ads_txt()` → `dist/ads.txt` (`google.com, pub-5619557886268899, DIRECT, f08c47fec0942fa0`).
- 분석: `config.json` `analytics.{enabled,ga4_id,cloudflare_token}` (기본 false/"") · `build.py analytics_snippet()` · `site/static/js/chrome.js` `nexaAnalytics()` (`nexa:analytics:v1`, `nexa:analytics:optout`, `sanitizeForForward`, `scrubPII`, `__NEXA_PV_SENT__`) · `site/static/js/nexa-community-demand.js`.
- 댓글 제거: `build.py`(GISCUS/comments_section/extra_comments/COMMENTS_THEME_SCRIPT 0), `site/templates/base.html`({{COMMENTS}} 0), `data/i18n.json`(comments.* 0), `site/static/css/nexa-chrome.css`(.nx-comments 0).
- 외부 요청: `search.js` 자기 검색 인덱스 `fetch`(same-origin) 1건뿐. `scripts/check_build.py`·`tests/run_js_tests.py` 가 회귀를 막습니다.
- localStorage 전체 키 목록: `docs/domain-migration-localstorage.md`.

---

## 2. 수정 초안 (한국어 본문 — 운영 반영 전 검토용)

아래 문단을 `data/pages.json → pages.privacy.sections` 의 해당 섹션에 반영하고 en/zh-Hant 를 번역하는 것을 제안합니다.
(문장은 기존 방침의 톤을 유지하고, 확인 못 한 수치·약속은 넣지 않았습니다.)

### summary — 한눈에 보기

- 회원가입·로그인·뉴스레터·댓글이 없고, 이름·전화번호·주소를 받지 않습니다.
- 직접 받는 개인정보는 이용자가 문의 메일로 보낸 내용과 주소뿐입니다.
- 즐겨찾기·숙제 체크·코드 사용 기록 같은 이용 기록은 **이용자 브라우저의 로컬 저장소에만** 남고 서버로 전송되지 않습니다.
- 광고는 Google AdSense로 게재하며, Google을 포함한 제3자가 쿠키를 사용할 수 있습니다.
- 방문 통계(Google Analytics)는 **현재 꺼져 있습니다**. 켜더라도 검색어 원문이나 이메일 같은 개인을 알아볼 정보는 보내지 않습니다.
- 이 방침은 `YYYY-MM-DD`(반영일)에 마지막으로 고쳤습니다.

### what-we-collect — 처리하는 정보

- NEXA는 정적 사이트로, 이용자 계정이나 데이터베이스에 개인정보를 저장하지 않습니다. 사이트가 직접 수집하는 정보는 없습니다.
- 다만 호스팅 제공자(GitHub Pages)는 서비스 운영·보안을 위해 접속 IP 주소, 브라우저 종류, 요청 시각 같은 접속 기록을 자체 정책에 따라 처리할 수 있습니다. 이 기록은 NEXA가 별도로 내려받아 보관하지 않습니다.
- 문의 메일을 보내면 그 주소와 내용이 메일 서비스에 남고, 회신과 정정 처리 목적으로만 사용합니다. 다른 목적으로 쓰거나 제3자에게 판매하지 않습니다.

### cookies-ads — 쿠키와 광고

- NEXA는 자체적으로 쿠키를 설정하지 않습니다. 사이트 운영 비용을 위해 **Google AdSense**로 광고를 게재하고 있습니다.
- Google을 포함한 제3자 공급업체는 쿠키를 사용해 이용자가 이 사이트나 다른 사이트를 이전에 방문한 기록에 기반한 광고를 게재할 수 있습니다. Google이 광고 쿠키를 사용함에 따라 Google과 그 파트너는 이 사이트 및 인터넷의 다른 사이트 방문 기록에 기반해 광고를 게재할 수 있습니다.
- 개인 맞춤 광고는 Google 광고 설정(https://www.google.com/settings/ads)에서 끌 수 있고, 제3자 공급업체의 맞춤 광고 쿠키는 https://www.aboutads.info/choices/ 에서 해제할 수 있습니다. Google이 파트너 사이트의 정보를 사용하는 방식은 https://policies.google.com/technologies/partner-sites 에 설명되어 있습니다. 브라우저 설정에서 쿠키를 차단하거나 삭제해도 사이트의 정보 페이지는 그대로 볼 수 있습니다.

### analytics-storage — 방문 통계와 브라우저 저장소

- **방문 통계**: Google Analytics(GA4) 연결은 준비되어 있으나 **현재는 꺼져 있어** 통계 스크립트가 로드되지 않습니다. 운영자가 켜는 경우에도 페이지 조회·도구 사용 같은 집계 이벤트만 보내고, 검색어 원문·이메일·전화번호·페이지 주소의 검색 파라미터 같은 내용은 보내지 않습니다. 페이지 조회는 한 번 방문에 한 번만 집계합니다. 이용자는 브라우저의 추적 거부(Do Not Track·Global Privacy Control) 설정으로 수집을 막을 수 있습니다.
- **브라우저 저장소**: 즐겨찾기, 최근 방문·최근 검색어, 리딤 코드 사용 기록, 숙제 체크, 보유 캐릭터·파티 편성, 도구 입력값, 테마 설정, 지도 진행률 등은 이용자 브라우저의 로컬 저장소(localStorage)에만 저장됩니다. 서버로 보내지 않으며, 브라우저 데이터를 지우면 함께 사라집니다.
- 사이트는 이용자 브라우저 안에서만 조회·검색·클릭 같은 이용 기록을 요약해 둘 수 있으며(예: `nexa:analytics:v1`), 이 기록도 브라우저 밖으로 나가지 않습니다. 이 기록 모으기를 끄거나 지울 수 있습니다.
- 도메인 주소가 바뀌면 브라우저 저장소는 새 주소로 자동 이전되지 않습니다. 이전을 준비하는 동안에는 이용자가 기록을 파일로 내보내고 새 주소에서 불러오는 방법을 안내합니다.

### third-parties — 외부 링크와 제3자 서비스

- 공식 사이트, 보도 자료, 스팀 페이지 같은 외부 링크를 누르면 그 사이트의 개인정보처리방침이 적용됩니다. NEXA는 그 사이트의 처리 방식을 통제하지 않습니다.
- 페이지에는 Google Fonts 같은 외부 글꼴을 쓰지 않습니다. 외부에서 불러오는 스크립트는 광고(Google AdSense)와, 운영자가 켰을 때만 동작하는 방문 통계(Google Analytics)뿐입니다. 사이트 검색은 자기 사이트의 검색 색인 파일만 읽습니다.

### your-choices — 이용자의 선택과 권리

- 브라우저 설정에서 쿠키를 차단·삭제할 수 있고, 브라우저 저장소에 남은 기록은 브라우저 데이터 삭제로 지울 수 있습니다. 일부 도구 화면이 제공하는 초기화 버튼은 그 도구의 기록만 지웁니다.
- 사이트의 브라우저 기록 모으기는 설정(`nexa:analytics:optout`)으로 끌 수 있습니다.
- 문의 메일로 보낸 내용의 열람·정정·삭제를 원하면 같은 주소로 요청해 주세요. 본인 확인이 가능한 범위에서 처리합니다.

### changes-contact — 방침 변경과 문의처

- 방침이 바뀌면 이 페이지를 고치고 위쪽 수정일을 갱신합니다. 중요한 변경은 사이트 첫 화면에서도 알립니다. 개인정보 처리에 관한 문의는 goldmir100@gmail.com 로 보내 주세요.

---

## 3. 남는 결정 사항 (메인/사용자)

1. 수정 초안을 실제 방침(`data/pages.json`)에 반영할지, 반영한다면 수정일·3언어 번역을 누가 확정할지.
2. GA4 를 실제로 켤지(현재 비활성 유지) — 켤 경우 GA4 속성 ID(`G-...`)와 소유자 계정 확인이 필요합니다.
3. 도메인 이전 시 저장 기록 내보내기/불러오기 UI 를 실제로 붙일지(`docs/domain-migration-localstorage.md` 설계 참고).
