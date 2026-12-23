# 092-A 측정 연결 전 개인정보 보호·운영 검증 보강 (#153 후속)

> 범위: 091-A 후속 1커밋. 공통 분석 코드(`scripts/build.py`, `site/static/js/chrome.js`)·설정 예시(`config.json` `_notes`)·관련 문서·`tests/091a`·`tests/092a`만 수정했습니다.
> 뮤즈 도구 선언(`data/tool-pages.json`)·게임 허브(`site/extra/*` 원본)·빌더 도구 렌더링·사이트맵·광고 설정·`data/pages.json` 운영 본문은 **수정하지 않았습니다**.
> 실제 인증값·측정 ID는 넣지 않았고, 모든 검증은 테스트용 더미 ID(`G-TEST092A`·`dummy-naver-092a` 등)로만 했습니다. 외부 전송·제3자 실통신 0.

## 1. 092-A 구현 요약 — GA4 기본 OFF + 명시적 동의/거부/철회

### 1.1 상태와 저장 키

| 상태 | `nexa:analytics:consent` | `nexa:analytics:optout` | gtag.js 로더 | 선택 UI |
|---|---|---|---|---|
| **기본(방문 직후, 선택 전)** | 없음 | 없음 | **0건** | 하단 배너(`#nx-consent`) 허용/거부 |
| **허용** | `"granted"` | 없음 | 1회 | 배너 닫힘 · 작은 `통계 설정` 버튼(`#nx-consent-open`) |
| **거부** | `"denied"` | `"1"` | **0건** | 배너 자동 표시 없음 · `통계 설정` 버튼만 |
| **철회(허용 후 설정→거부)** | `"denied"` | `"1"` | 이후 0건 | 로컬 통계(`nexa:analytics:v1`) 삭제 · 이후 이벤트 전송 0 |
| **DNT / GPC** | (무관) | (무관) | **0건** | 배너·버튼 모두 0건 |
| **로컬·미리보기·file:** | (무관) | (무관) | **0건** | 배너·버튼 모두 0건 |
| **기본 빌드(`analytics.enabled=false`)** | — | — | 스니펫 자체 0 | 배너·버튼·`nx-consent` 문자열 0건 |

- `scripts/build.py`: `GA4_CONSENT_KEY`·`GA4_OPTOUT_KEY` 상수 + `ga4_loader_snippet()` 재작성.
  - 호스트 가드(`location.protocol==='file:' || location.hostname !== '<운영 호스트>'`) → 즉시 종료. `window.__NEXA_ANALYTICS_HOST__`·`window.__NEXA_ANALYTICS_CONFIGURED__` 마커만 남김.
  - DNT/GPC → 배너도 없이 종료.
  - `localStorage` 없음 → 종료(수집 0).
  - 상태가 `granted` 일 때만 `gtag.js` 로드 + `send_page_view:false`. 선택 전에는 하단 배너만, 선택 후에는 작은 `통계 설정` 버튼만 표시(다시 허용/거부 가능).
  - **기본 OFF 빌드에서는 스니펫 자체가 출력되지 않아 배너·버튼·`nx-consent` 문자열이 0건**입니다.
  - 문구 3언어(ko/en/zh-Hant)는 `<html lang>`/`data-lang` 으로 고릅니다.
  - 배너/버튼은 스니펫이 만드는 인라인 요소(고정 id `nx-consent`, `nx-consent-allow`, `nx-consent-deny`, `nx-consent-close`, `nx-consent-open`)라 CSS 파일·템플릿·광고 설정을 건드리지 않습니다.
- `site/static/js/chrome.js`: `analyticsConsentGranted()` 추가 — 로더가 있는 페이지(`__NEXA_ANALYTICS_CONFIGURED__`)에서는 `consent === "granted"` 이고 `optout !== "1"` 이며 `__NEXA_ANALYTICS_REVOKED__` 가 아닐 때만 `gtag` 전달. `onConsentGranted()` 공개 — 페이지를 연 뒤 배너에서 허용을 누른 경우 같은 문서의 `page_view` 를 정확히 1회 보정 전송(이미 보냈으면 0건). `__NEXA_PV_FORWARDED__` 로 문서당 외부 `page_view` 1회 보장.
- `config.json`: `_notes.analytics` 설명만 갱신(값·광고 설정 무변경: `enabled=false`, `ga4_id=""`, AdSense `enabled=true`·client·`ads.txt` 그대로).

### 1.2 검증 결과 (테스트용 ID `G-TEST092A`, 외부 요청은 전부 모의)

| 시나리오 | 로더(`gtag.js`) 요청 | dataLayer/gtag | 배너 | 문서당 `page_view` | 근거 |
|---|---|---|---|---|---|
| 운영 호스트 · 동의 전 | **0** | 없음 | 표시(허용/거부) | 0 | `tests/092a/test_privacy_consent_092a.py` |
| 운영 호스트 · 거부 클릭 | **0** | 없음 | 닫힘(설정 버튼만) | 0 | 同上 + `tests/091a/e2e_measurement_091a.py` |
| 운영 호스트 · 철회(허용→설정→거부) | 이후 **0** | 이후 이벤트 0 | 설정 버튼만 | 0 | 同上 |
| 운영 호스트 · DNT / GPC (동의 저장 상태여도) | **0** | 없음 | **0** | 0 | 同上 |
| 로컬(127.0.0.1·localhost·file:·미리보기 도메인) | **0** | 없음 | **0** | 0 | 同上 + e2e |
| 운영 호스트 · 허용(클릭 직후 보정) | **1** | `js`+`config` 1 | 닫힘 | **1** | 同上 |
| 운영 호스트 · 허용 저장 후 리로드 | **1** | 1 | 배너 자동 0 | **1** | 同上 |
| chrome.js 이중 초기화 | 1 | 1 | — | **1** | 同上 |
| 독립 허브 `/codes/` · 허용 저장 상태 | **1** | 1 | — | **1** | e2e |
| 기본 빌드(비활성) HTML 135개 | **0**(문자열 0) | — | **0** | — | `test_privacy_consent_092a.py`·e2e |

- e2e 는 모든 외부 요청을 Playwright route 에서 가로채 기록만 하고 abort/모의 응답 — 실제 제3자 통신 0. 수집(google-analytics/collect) 요청도 0건.

### 1.3 검색어·쿼리·해시·참조 URL·사용자 입력 유출 점검

- `page_location` = `origin + pathname` (쿼리 `?q=`·해시 `#` 제거), `page_referrer = ""` (자동 referrer 원문 덮어쓰기).
- 이벤트 payload: 검색어 원문 `q` 미전송(`has_q`·`q_len` 버킷만), 제목·라벨·항목명 원문 미전송(`*_len`·`has_*`), `href`/`path` 는 경로만, 이메일·전화번호 패턴은 `scrubPII` 로 폐기, 허용 목록(`SAFE_KEYS`) 밖 키(`ref`·`memo`·`email` 등) 폐기.
- 테스트로 주입한 값: `secretquery`, `user@example.com`, `user2@example.com`, `user4@example.com`, `user9@example.com`, `token=abc123secret`, `ref.example`, `비밀검색어`, `비밀메모`, `010-1234-5678`, `#frag`, `#tab-type`, `?q=` → dataLayer·요청 URL 어디에도 0건(quickjs·e2e).
- 주의(정직한 한계): gtag.js·수집 요청의 HTTP `Referer` 헤더는 브라우저 정책이 정합니다(최신 브라우저 기본 `strict-origin-when-cross-origin` → 교차 출처에는 origin만). 사이트가 보내는 이벤트의 `page_location`/`page_referrer` 는 위처럼 정제되지만, 브라우저가 자동으로 붙이는 헤더 자체를 사이트가 없앨 수는 없습니다. 요청 URL 에는 `id=G-...` 만 붙습니다(e2e 확인).

## 2. 개인정보처리방침 대조 + 3언어 변경안

### 2.1 실제 동작(2026-12-23, 092-A 코드 기준) vs 현재 방침 문구

| # | 현재 방침(`data/pages.json` `pages.privacy`, 수정일 2026-12-15) | 실제 동작 (검증 기준) | 변경안 요지 |
|---|---|---|---|
| 1 | 회원가입·로그인·뉴스레터 없음 | 계정·로그인·뉴스레터·댓글(giscus) 모두 없음 | 그대로 + "댓글 없음" 한 줄 |
| 2 | 직접 받는 개인정보는 문의 메일뿐 | 문의 메일 `goldmir100@gmail.com` (`config.contact_email`) | 그대로 |
| 3 | "지도 진행률만 브라우저 저장소에 남는다" | 실제로는 **약 60종 localStorage 키**: 즐겨찾기·최근 방문·최근 검색어·리딤 코드 사용 기록·숙제 체크·보유 캐릭터·파티 편성·도구 입력값·테마·지도 진행률(`gmeta:<game>:visited:v1`)·로컬 통계(`nexa:analytics:v1`)·커뮤니티 수요(`nexa:community-demand:v1`) 등. 서버 전송 없음. 전수 목록 `docs/domain-migration-localstorage.md` | "브라우저 저장소(localStorage)에 저장되는 항목" 요약으로 수정 |
| 4 | "광고를 켜면 … 쿠키 사용 가능" / "**현재는 Google AdSense를 사용할 예정**" | **이미 게재 중**: `adsense.enabled=true`, `client=ca-pub-5619557886268899`, `dist/ads.txt` 생성, `adsbygoogle.js` 는 운영 호스트에서만 동적 주입 | "Google AdSense를 사용하고 있습니다" + 운영 호스트 한정 문장 |
| 5 | "방문 통계를 켜면 Google Analytics 또는 호스팅 통계로 페이지 조회 수 같은 집계 값만 확인" | GA4 **기본 꺼짐**(`enabled=false`, `ga4_id=""`). 켜더라도 **동의 배너에서 허용한 경우에만** gtag.js 로드. 거부·철회·DNT·GPC·로컬 0건. 보내는 값은 집계 이벤트 + 정제 `page_location` + 빈 `page_referrer`, 검색어 원문·이메일·쿼리·해시·referrer 원문 없음. `_ga` 등 쿠키는 Google Analytics 가 쓸 수 있음 | "현재는 꺼져 있고, 켜더라도 허용한 경우에만 동작·개인을 알아볼 정보 미전송" 문단으로 구체화 |
| 6 | (없음) 로컬 이용 기록 | `nexa:analytics:v1`(조회 경로·검색어(로컬만)·클릭·즐겨찾기, 최근 120건) · `nexa:analytics:optout`·`nexa:analytics:consent` · `nexa:community-demand:v1`·`:optout`. DNT/GPC 존중 | "브라우저에만 남는 이용 기록과 끄기·지우기" 추가 |
| 7 | "Google Fonts 같은 외부 글꼴·스크립트를 쓰지 않는다. 광고를 켜는 경우에만 광고 스크립트 로드" | 외부 글꼴·CDN 없음. 외부 스크립트: AdSense(운영 호스트만) + 조건부 GA4(기본 꺼짐, 허용 시에만) | "광고 스크립트 + 선택적 통계 스크립트(기본 꺼짐·허용 시에만)" |
| 8 | "이용자 계정·DB 없음" | 서버·DB 없음(정적). 검색 색인 JSON fetch 는 자기 도메인 1건 | 그대로 |
| 9 | 호스팅 제공자(GitHub Pages) 접속 기록 가능 | GitHub Actions → GitHub Pages 배포. 로그 미보관 | 그대로 |
| 10 | "브라우저 설정에서 쿠키 차단·삭제, 지도 진행률은 사이트 초기화 버튼이나 브라우저 데이터 삭제" | 사이트 자체 쿠키 없음(AdSense·GA4가 제3자 쿠키 가능). 로컬 기록은 브라우저 데이터 삭제로 지워지고, 도구별 초기화 버튼은 그 도구 기록만 지움. 방문 통계는 배너/`통계 설정` 버튼에서 허용·거부·철회 | 문구 명확화 + 동의/철회 경로 |
| 11 | 만 14세 미만 아동 개인정보 미수집 | 계정·수집 없음 | 그대로 |
| 12 | 방침 변경 시 수정일 갱신·첫 화면 안내, 문의 `{email}` | `updated_at`·JSON-LD `dateModified`·`config.contact_email` | 반영일에 맞춰 수정일 확정 |

### 2.2 `data/pages.json` 반영용 3개 언어 변경안 (운영 본문에는 아직 미반영 — 운영자 확인 후 반영)

아래는 기존 `pages.privacy.sections` 의 같은 `id` 블록을 대체하는 문구입니다. **검증된 사실만** 적었고, 확인이 필요한 항목은 2.3에 따로 뺐습니다. `{UPDATED_AT}` 는 실제 반영일 `YYYY-MM-DD` 로 치환합니다.

#### summary (한눈에 보기)
- **ko**
  - "회원가입·로그인·뉴스레터·댓글이 없고, 이름·전화번호·주소를 받지 않습니다."
  - "직접 받는 개인정보는 이용자가 문의 메일로 보낸 내용과 주소뿐입니다."
  - "즐겨찾기·최근 방문·최근 검색어·도구 입력값·지도 진행률 같은 이용 기록은 이용자 브라우저의 로컬 저장소(localStorage)에만 남고 서버로 전송되지 않습니다."
  - "사이트 운영 비용을 위해 Google AdSense 광고를 게재하며, Google을 포함한 제3자가 쿠키를 사용해 광고를 게재할 수 있습니다."
  - "방문 통계(Google Analytics 4)는 현재 꺼져 있습니다. 운영자가 켜더라도 이용자가 화면 아래 선택 배너에서 허용한 경우에만 통계 스크립트가 로드되며, 허용해도 검색어 원문·이메일·페이지 주소의 쿼리·해시·참조 URL은 보내지 않습니다."
  - "이 방침은 {UPDATED_AT}에 마지막으로 고쳤습니다. 내용이 바뀌면 이 페이지의 수정일을 갱신합니다."
- **en**
  - "There is no sign-up, login, newsletter or comment section, and we do not ask for your name, phone number or address."
  - "The only personal data we receive directly is the address and contents of an email you choose to send."
  - "Usage records such as favourites, recent visits, recent searches, tool inputs and map progress stay in your browser's local storage (localStorage) only and are not sent to a server."
  - "Google AdSense advertising pays for the site, and third parties including Google may use cookies to serve ads."
  - "Visit analytics (Google Analytics 4) is currently off. Even if the operator turns it on, the analytics script loads only after you allow it in the banner at the bottom of the screen; and even then, search text, emails, URL query strings, fragments and referrer URLs are not sent."
  - "This policy was last changed on {UPDATED_AT}. When it changes, the date on this page is updated."
- **zh-Hant**
  - "本站沒有註冊、登入、電子報或留言功能，也不索取姓名、電話或地址。"
  - "我們直接收到的個人資料，僅限您主動寄送的郵件地址與內容。"
  - "我的最愛、最近造訪、最近搜尋、工具輸入值、地圖進度等使用紀錄僅存於您的瀏覽器本機儲存空間（localStorage），不會傳送至伺服器。"
  - "本站以 Google AdSense 廣告支應營運成本，包含 Google 在內的第三方可能使用 Cookie 放送廣告。"
  - "流量統計（Google Analytics 4）目前為關閉狀態。即使營運者開啟，也只有在您於畫面下方選擇橫幅中允許後才會載入統計腳本；且即使允許，也不會傳送搜尋字詞、電子郵件、網址的查詢字串、片段與參照網址。"
  - "本政策最後修改於 {UPDATED_AT}；內容變更時將更新本頁日期。"

#### cookies-ads (쿠키와 광고) — 첫 문단 교체
- **ko**: "NEXA는 자체적으로 쿠키를 설정하지 않습니다. 사이트 운영 비용을 위해 Google AdSense로 광고를 게재하고 있습니다. Google AdSense 스크립트는 운영 주소(goldmir-95.github.io)에서만 불러옵니다."
- **en**: "NEXA sets no cookies of its own. Google AdSense advertising pays for the site, and the AdSense script is loaded only on the production address (goldmir-95.github.io)."
- **zh-Hant**: "NEXA 本身不設置 Cookie。本站以 Google AdSense 廣告支應營運成本，且 AdSense 腳本僅於正式網址（goldmir-95.github.io）載入。"
- (그 밖의 제3자 쿠키·맞춤 광고 안내 문단은 현재 문구 그대로 유지)

#### analytics-storage (방문 통계와 브라우저 저장소) — 블록 교체
- **ko**
  - "**방문 통계(Google Analytics 4)**: 현재는 꺼져 있어 통계 스크립트가 로드되지 않습니다. 운영자가 켠 경우에는 첫 방문에 화면 아래 선택 배너로 허용 여부를 묻고, 허용한 경우에만 Google Analytics 스크립트(googletagmanager.com)를 불러옵니다. 거부하거나 '통계 설정' 버튼에서 철회하면 다음 페이지부터 불러오지 않습니다. 허용해도 페이지 조회(문서당 1회)·도구 사용·검색 실행 여부 같은 집계 이벤트와 쿼리·해시를 뺀 현재 주소(경로)만 보내며, 검색어 원문·제목·라벨 원문·이메일·전화번호·참조 URL은 보내지 않습니다. Google Analytics는 Google의 정책에 따라 쿠키(_ga 등)와 기기·브라우저 정보를 처리할 수 있습니다."
  - "**브라우저 저장소**: 즐겨찾기, 최근 방문, 최근 검색어, 리딤 코드 사용 기록, 숙제 체크, 보유 캐릭터, 파티 편성, 도구 입력값, 테마 설정, 지도 진행률(게임별 방문 체크) 등 약 60종의 기록이 이용자 브라우저의 로컬 저장소(localStorage)에만 저장됩니다(예: `gmeta:ananta:visited:v1`). 서버로 보내지 않으며, 브라우저 데이터를 지우면 함께 사라집니다."
  - "**브라우저 안에서만 쓰는 이용 기록**: 사이트는 페이지 조회·검색·클릭·즐겨찾기 같은 이용 기록을 브라우저 안에서만 요약해 `nexa:analytics:v1`에 둘 수 있으며, 이 기록도 브라우저 밖으로 나가지 않습니다. 이 기록 모으기는 `nexa:analytics:optout` 또는 `NEXA_ANALYTICS.setEnabled(false)`로 끄거나 지울 수 있습니다. 커뮤니티 수요 조사도 `nexa:community-demand:v1`을 브라우저에만 저장하며 Do Not Track·Global Privacy Control 설정을 따릅니다."
- **en**
  - "**Visit analytics (Google Analytics 4)**: currently off, so no analytics script loads. If the operator turns it on, your first visit asks for your choice in a banner at the bottom of the screen, and the Google Analytics script (googletagmanager.com) loads only if you allow it. If you decline, or withdraw later with the Analytics settings button, it is not loaded on subsequent pages. Even when allowed, it sends only aggregate events — a page view (once per document) and whether a tool was used or a search was run — together with the current address without query strings or fragments; search text, titles, labels, emails, phone numbers and referrer URLs are not sent. Google Analytics may process cookies (_ga etc.) and device and browser information under Google's policies."
  - "**Browser storage**: favourites, recent visits, recent searches, redeem-code usage, checklist ticks, owned characters, party setups, tool inputs, theme settings and map progress (per-game visit marks) — about 60 kinds of records — are stored only in your browser's local storage (localStorage) (for example `gmeta:ananta:visited:v1`). They are not sent to a server and disappear when you clear your browser data."
  - "**Usage records kept only in your browser**: the site may keep a summary of page views, searches, clicks and favourites inside your browser as `nexa:analytics:v1`, which never leaves your browser. You can turn this off or clear it with `nexa:analytics:optout` or `NEXA_ANALYTICS.setEnabled(false)`. The community-demand survey also stores `nexa:community-demand:v1` in the browser only and respects Do Not Track and Global Privacy Control."
- **zh-Hant**
  - "**流量統計（Google Analytics 4）**：目前為關閉狀態，因此不會載入統計腳本。若營運者開啟，首次造訪時會於畫面下方橫幅詢問您的選擇，只有在您允許後才會載入 Google Analytics 腳本（googletagmanager.com）。若您拒絕，或日後透過「統計設定」按鈕撤回，之後的頁面就不會載入。即使允許，也只傳送頁面瀏覽（每個文件一次）、工具使用、是否執行搜尋等彙總事件，以及去除查詢字串與片段的目前網址（路徑）；不會傳送搜尋字詞、標題、標籤原文、電子郵件、電話號碼或參照網址。Google Analytics 可能依 Google 政策處理 Cookie（_ga 等）與裝置、瀏覽器資訊。"
  - "**瀏覽器儲存空間**：我的最愛、最近造訪、最近搜尋、兌換碼使用紀錄、任務勾選、持有角色、隊伍編成、工具輸入值、主題設定、地圖進度（各遊戲造訪標記）等約 60 種紀錄，僅儲存於瀏覽器的本機儲存空間（localStorage）（例如 `gmeta:ananta:visited:v1`），不會傳送至伺服器，清除瀏覽器資料時即一併消失。"
  - "**僅存於瀏覽器的使用紀錄**：本網站可能僅在您的瀏覽器內彙總頁面瀏覽、搜尋、點擊、我的最愛等紀錄並存於 `nexa:analytics:v1`，不會離開您的瀏覽器。您可以透過 `nexa:analytics:optout` 或 `NEXA_ANALYTICS.setEnabled(false)` 關閉或清除。社群需求調查也僅於瀏覽器儲存 `nexa:community-demand:v1`，並尊重 Do Not Track 與 Global Privacy Control 設定。"

#### third-parties (외부 링크와 제3자 서비스) — 둘째 문단 교체
- **ko**: "페이지에는 Google Fonts 같은 외부 글꼴을 쓰지 않습니다. 외부에서 불러오는 스크립트는 광고(Google AdSense)와, 운영자가 켜고 이용자가 허용한 경우에만 동작하는 방문 통계(Google Analytics)뿐입니다. 사이트 검색은 자기 사이트의 검색 색인 파일만 읽습니다."
- **en**: "The site uses no external fonts such as Google Fonts. The only externally loaded scripts are advertising (Google AdSense) and visit analytics (Google Analytics), which works only when the operator has enabled it and you have allowed it. Site search reads only the site's own search index file."
- **zh-Hant**: "本頁不使用 Google Fonts 等外部字型。從外部載入的腳本僅有廣告（Google AdSense）與僅在營運者開啟且您允許後才運作的流量統計（Google Analytics）。站內搜尋只讀取本站自己的搜尋索引檔案。"

#### your-choices (이용자의 선택과 권리) — 블록 교체
- **ko**
  - "브라우저 설정에서 쿠키를 차단·삭제할 수 있고, 브라우저 저장소에 남은 기록은 브라우저 데이터 삭제로 지울 수 있습니다. 일부 도구 화면의 초기화 버튼은 그 도구의 기록만 지웁니다."
  - "**방문 통계 선택**: 운영자가 방문 통계를 켠 경우 첫 방문의 하단 배너에서 허용 또는 거부를 고를 수 있고, 한 번 고른 뒤에는 화면 아래 '통계 설정' 버튼에서 언제든 다시 바꾸거나 철회할 수 있습니다. 거부·철회하면 통계 스크립트를 불러오지 않습니다. 브라우저의 추적 거부(Do Not Track)·Global Privacy Control 설정도 존중합니다."
  - "브라우저 안에서만 남는 이용 기록 모으기(`nexa:analytics:v1`)는 설정(`nexa:analytics:optout`)으로 끌 수 있습니다."
  - "문의 메일로 보낸 내용의 열람·정정·삭제를 원하면 같은 주소로 요청해 주세요. 본인 확인이 가능한 범위에서 처리합니다."
- **en**
  - "You can block or delete cookies in your browser settings, and clear records in browser storage by clearing your browser data. A reset button on some tool screens clears only that tool's records."
  - "**Analytics choice**: if the operator has enabled visit analytics, you can allow or decline in the banner on your first visit, and after choosing you can change or withdraw at any time with the 'Analytics settings' button at the bottom of the screen. If you decline or withdraw, the analytics script is not loaded. Your browser's Do Not Track and Global Privacy Control settings are also respected."
  - "You can turn off the browser-only usage summary (`nexa:analytics:v1`) with the `nexa:analytics:optout` setting."
  - "To view, correct or delete what you sent by email, write to the same address. We will handle it to the extent we can verify your identity."
- **zh-Hant**
  - "您可在瀏覽器設定中封鎖或刪除 Cookie，並透過清除瀏覽器資料來清除瀏覽器儲存空間中的紀錄。部分工具畫面的重設按鈕只會清除該工具的紀錄。"
  - "**流量統計選擇**：若營運者開啟流量統計，您可在首次造訪的畫面下方橫幅中選擇允許或拒絕；選擇後可隨時透過畫面下方的「統計設定」按鈕變更或撤回。若拒絕或撤回，即不載入統計腳本。本網站亦尊重瀏覽器的 Do Not Track 與 Global Privacy Control 設定。"
  - "僅存於瀏覽器的使用紀錄彙總（`nexa:analytics:v1`）可透過設定（`nexa:analytics:optout`）關閉。"
  - "若您希望查閱、更正或刪除透過電子郵件寄送的內容，請寄至同一地址；我們將在可確認身分的範圍內處理。"

#### changes-contact (방침 변경과 문의처)
- 기존 문구 유지 + 수정일 `{UPDATED_AT}` 반영.

### 2.3 운영자 확인이 필요한 항목 (게시 전 확정 — 추정·미확인 사실은 게시하지 않음)

1. **반영일**: `{UPDATED_AT}`(수정일)·JSON-LD `dateModified` 를 실제 배포일로 확정.
2. **GA4 실제 연결 여부**: 현재 `analytics.enabled=false`·`ga4_id=""`. 켤지, 켜는 시점, GA4 속성 설정(시간대 Asia/Seoul, 향상된 측정의 '브라우저 기록 페이지 변경'·'사이트 검색' 끄기, 데이터 보관 기간, 내부 트래픽 필터, 맞춤 측정기준)은 운영자 결정. 켜지 않으면 방침의 GA4 문장은 "현재 꺼져 있음"을 유지.
3. **GA4 쿠키·IP 처리 문구의 최종 표현**: "Google Analytics는 Google의 정책에 따라 쿠키(_ga 등)와 기기·브라우저 정보를 처리할 수 있습니다" 문장의 채택 여부·법률 검토. GA4 의 실제 IP 처리·보관 기간은 GA4 속성 설정과 Google 정책에 달려 있어 이 문서에서 수치·기간을 추정하지 않았습니다.
4. **EEA·영국 등 사전 동의 지역**: 현재 구현은 "동의 전 로드 0 + 배너 허용 시에만 로드"라 사전 동의 방식과 호환되지만, 지역별 추가 문구·동의 관리 도구(Consent Mode 등)가 필요한지는 운영자/법률 판단.
5. **커뮤니티 수요 조사·로컬 통계 설명 포함 여부**: `nexa-community-demand.js`(`nexa:community-demand:v1`)·`nexa:analytics:v1` 문구를 방침에 넣을지 확정.
6. **약 60종 localStorage 키의 상세 수준**: 요약만 적을지, 대표 예시·전수 목록 링크를 둘지(`docs/domain-migration-localstorage.md` 는 내부 문서라 공개 링크 불가 → 공개 페이지에는 요약만).
7. **AdSense 문구**: "Google AdSense를 사용하고 있습니다"로 확정(현재 게재 중). 광고 설정(`config.adsense`)은 이 작업에서 변경하지 않음.
8. **번역 감수**: en·zh-Hant 문구의 최종 표현(용어·법적 표현) 확인.

## 3. 네이버 인증 메타(`naver-site-verification`) 순서 테스트

- `build_root()` 는 루트 `index.html` 의 `</head>` 직전에 `inject_verify_tags()` 결과를 넣고, 언어 리디렉트 스크립트(`location.replace(...)`)는 `</body>` 직전에 둡니다.
- 더미값(`verification.naver="dummy-naver-092a"`, `google="dummy-google-092a"`, `bing=""`) 임시 빌드에서 확인(`tests/092a/test_meta_order_092a.py`, 12 passed):
  - 루트 `index.html`: `<meta name="naver-site-verification" content="dummy-naver-092a">` **정확히 1회**, `<head>` 안(offset 0 < meta < `</head>`), **리디렉트 스크립트(`location.replace(`)보다 바이트 오프셋 앞**, 리디렉트 스크립트는 `</head>` 뒤 본문에 있음. google 메타는 naver 메타보다 앞. 빈 bing(`msvalidate.01`)은 출력 0.
  - base 템플릿 페이지(`/ko/`): naver·google 메타 각 1회, `</head>` 안.
  - 독립 허브(`/codes/`): naver 메타 1회, `</head>` 안.
  - 기본 config(빈 값): dist HTML 전체에서 `google-site-verification`·`naver-site-verification`·`msvalidate.01` 메타 0건, `content=""` 인증 메타 0건.
  - 기존 같은 이름 메타가 원본에 있으면 보존하고 중복 주입 0, 공백만 있는 값은 출력 0.
- 결론: 요구한 "네이버 인증 메타가 루트 언어 리디렉트 스크립트보다 먼저 출력"이 **충족**됩니다(코드 변경 없이 기존 091-A 구조로 충족, 테스트로 고정).

## 4. 최신 `source`와 `#152→#153` 차이·충돌 — 읽기 전용 점검 (2026-12-23)

- 조회 기준: `root-pages/source` = `16919d0` ("M1 8개 게임 도구 개선 (4/4)"), `feat/p1-launch-seo-foundation`(#152) = `b1a75e7`, `feat/091a-measurement-prep`(#153) = `8101fe1` + 이번 092-A 커밋. merge-base = `b1d2043` (2026-12-18, PR #33 merge).
- `#152→#153` 자체 차이(091-A): 7개 파일 — `scripts/build.py`(+122/−23), `site/static/js/chrome.js`(+44/−5), `config.json`(3/3), `docs/091-measurement.md`(신규 293), `tests/091a/` 3종(신규). `data/pages.json`·`site/extra/*`·`data/tool-pages.json`·사이트맵은 건드리지 않음.
- `source` 는 merge-base 이후 **68 커밋·424 파일** 변경. 주요 공통 파일 변화: `scripts/build.py`(+2450/−780, 32커밋 — `source` 쪽에는 091-A 이전의 단순 GA4(`ga4_id`만 검사·정적 gtag) 와 다른 구조가 남아 있음), `site/static/js/chrome.js`(+487/−6, 9커밋 — 079·081·083·086·088 계열 크롬·UX 보강), `data/i18n.json`(+531/−91), `site/templates/base.html`(+49/−25), `scripts/check_build.py`(+663/−64), `tests/run_js_tests.py`(+1448/−23), `site/static/css/nexa-chrome.css`(+1271/−39), `site/extra/*` 8종 허브. `data/pages.json` 은 `source` 와 #153 이 **동일**(충돌 없음).
- `git merge-tree --write-tree 8101fe1 root-pages/source`(읽기 전용) 결과 **충돌 21개 파일**: `ARCHITECTURE.md`·`BUGS.md`·`CHANGELOG.md`·`DESIGN.md`·`HANDOFF.md`·`data/i18n.json`·`scripts/build.py`·`scripts/check_build.py`·`site/extra/{arc-raiders,genshin,lol,pokemon,silver-palace,starrail,tft,wuwa}/index.html`·`site/static/css/nexa-chrome.css`·`site/static/js/chrome.js`·`tests/082/*`(2)·`tests/089/test_adsense_guard_089.py`.
- `git cherry root-pages/source 8101fe1`: 브랜치 커밋 58개가 `source` 에 없음(패치 동일 38개는 중복). 즉 `source` 와 #152/#153 은 12-18 이후 **평행 이력**이고, `source` 에만 있는 운영 수정(079~089 계열 UX·크롬·자동화·도구 개선)이 단순 병합 시 충돌 구간에서 누락될 위험이 있습니다.
- 기타 확인: `source` 의 GA4 구현은 `enabled` 플래그·동의 게이트·호스트 가드가 없는 이전 형태입니다. #152/#153 의 GA4 코드가 이를 **대체**해야 하며, `source` 쪽 AdSense 호스트 가드(089)와 `source` 단독 chrome/AutoRefresh 변경은 보존해야 합니다.

### 통합 순서 제안 (운영 단독 수정 누락 방지)

1. **기준 확보**: `root-pages/source` 최신(`16919d0`, 이후 갱신분 포함)을 fetch 해 고정하고 read-only diff 로 `#152` 변경 파일 471개·`source` 변경 424개 중 공통 파일을 재확인.
2. **#152 먼저, `source` 위로 재배치**: 새 통합 브랜치(예: `integration/152-seo-foundation`)를 `source` 에서 만들고 `feat/p1-launch-seo-foundation`(`b1a75e7`)를 **merge 또는 cherry-pick**(#152 의 6~7개 실제 변경 커밋 단위) → 충돌 21개 파일을 "source 변경 보존 + #152 변경 반영" 원칙으로 해소. 특히 `scripts/build.py`·`site/static/js/chrome.js`·`scripts/check_build.py`·`tests/run_js_tests.py` 는 source 쪽 변경이 더 큼(수동 병합 권장: 공통 함수 단위 비교). `data/i18n.json`·`site/extra/*`·`nexa-chrome.css` 는 source 최신본을 기준으로 #152 의 키/문구만 얹기.
3. **#153(091-A) 얹기**: 2의 통합 브랜치에 `feat/091a-measurement-prep`(091-A + 092-A 2커밋)을 cherry-pick/merge. `data/pages.json`·`config.json` 은 자동 병합 가능 여부 확인 후, `chrome.js` 의 `nexaAnalytics` 블록과 `build.py` 의 `ga4_loader_snippet`/`verify_meta_items`/`inject_verify_tags`/`build_root` 부분만 source 최신 구조에 맞춰 선택 반영. `tests/091a`·`tests/092a` 는 그대로 추가.
4. **사이트맵·`dist/**` 는 손으로 합치지 않음**: `python3 scripts/build.py --clean` 로 재생성하고 diff 가 의도한 파일만 바뀌는지 확인.
5. **검증**: `check_build.py`(오류 0·경고 0) → `run_js_tests.py` → `tests/091a`·`tests/092a` → 회귀(`tests/089` 등) → CI `Build and test` `success` 확인 후 메인/사용자 승인으로 병합·배포.
6. 원칙: `source` 에만 있는 수정이 충돌 해소에서 사라지지 않았는지 **파일별 `git diff source..통합브랜치` 로 역확인**(특히 `chrome.js`·`build.py`·`check_build.py`·`run_js_tests.py`·`nexa-chrome.css`·8개 `site/extra` 허브).

## 5. Node 안전성 테스트·회귀 검증

- `tests/036/analytics/test_analytics_safety.js` 는 로컬에 `node` 실행 파일이 없어 **미실행**입니다(091-A 와 동일). 같은 규칙(`sanitizeForForward`·`SAFE_KEYS`·`scrubPII`·`__NEXA_PV_SENT__`·`__NEXA_PV_FORWARDED__`)을 `tests/run_js_tests.py`(`run_ga4_optional`)와 `tests/091a`·`tests/092a` quickjs 테스트로 검증합니다. Node 가 있는 CI/로컬에서 아래를 실행하면 됩니다:
  `node tests/036/analytics/test_analytics_safety.js`
- 092-A 최종 검증 결과(2026-12-23 KST, 로컬):

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | 성공 · 결정적(2회 빌드 dist 해시 동일) |
| `python3 scripts/check_build.py` | 콘텐츠 페이지 114개 · HTML 135개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | 전체 통과 (`모든 스크립트 동작 확인`) |
| `tests/091a/test_measurement_091a.py` | 49 passed · 0 failed |
| `tests/091a/test_ga4_runtime_091a.py` | 59 passed · 0 failed |
| `tests/091a/e2e_measurement_091a.py` (Playwright) | 38 passed · 0 failed |
| `tests/092a/test_privacy_consent_092a.py` (신규) | 31 passed · 0 failed |
| `tests/092a/test_meta_order_092a.py` (신규) | 12 passed · 0 failed |
| `tests/092a/test_privacy_policy_092a.py` (신규) | 18 passed · 0 failed |
| 회귀 089/090/082/083/088c/085a/085b/086a/087c/076/077 | 40·35·63·32·54·25·18·16·81·100·35 passed · 전부 0 failed |
- 로컬 Playwright 환경: `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu FONTCONFIG_PATH=/workspace/.deblibs/root/etc/fonts PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright`.
- `dist/**` 는 수정·커밋하지 않았습니다(빌드 산출물).

## 6. 남은 결정·한계

1. GA4 실제 연결 여부·측정 ID·GA4 속성 설정(운영자 결정 — 저장소 기본값 비활성 유지).
2. 개인정보처리방침 3언어 변경안의 운영 반영·수정일·번역 감수(2.3 확인 항목 확정 후).
3. `verification.naver`·`verification.google` 실제 값은 로컬 `config.json` 에만 입력(PR·이슈·채팅 본문 금지).
4. `tool_complete` 는 여전히 복사 버튼(`copy/copy`)만 계측 — 도구별 계측은 각 담당 영역 후속.
5. 방문 통계 동의 UI 는 인라인 코드이며 CSS/템플릿을 건드리지 않았습니다. 문구·디자인 개선이 필요하면 디자인 담당 영역에서 조정.
