# 130-B — 12-26 이월 항목 7대 전수 검수 및 안전 수리 (Draft PR · 병합·배포 안 함)

> 기준 `source`: **`708c247a`** (PR #237 — 12-26 2차 통합 릴리스, PR #231~#236 병합·운영 배포 완료 직후)
> 브랜치: `fix/130b-backlog-audit-and-fixes` · 작업 시각: 2026-12-26 05:40~06:00 KST
> 범위: 이월·미수정으로 기록된 7개 항목의 **실데이터 재현 검증 → 명백하고 안전한 수정만** 최소 반영. 추측 수치·미확인 정보 창작 0 · `dist/**` 미커밋 · 무단 병합·배포 없음.

## 0. 결과 요약

| # | 이월 항목 | 판정 | 조치 |
|---|---|---|---|
| 1 | TFT `augFit` 깨진 교차 참조 7건 (`123-A`·`126-A`·`128-A`) | **수정 완료** | `augFit` 5→4항목. 현재 덱 11종·증강 20종만 참조하도록 재작성(권장안 A). 6증강·1덱은 19.2 실재 확인돼 후속 도감 확장 후보로 기록 |
| 2 | `data/apps.json` ↔ 허브 기준일 불일치 2건 (`lol`·`arc-raiders`) | **수정 완료** | `lol.updated` 12-20→**12-15**, `arc-raiders.updated` 12-20→**12-22** (허브 기준일과 일치) |
| 3 | 기준선 실패 테스트 `064b`·`064c`·`091b`·`094a` | **진단 + 수정 완료** | 4건 모두 **제품 버그 아님**(낡은 고정값·제거된 API·19.2 데이터와 어긋난 스냅샷). 테스트를 데이터/현행 API 기준으로 갱신 → 전부 통과 |
| 4 | D-7 임박 쿠폰·캘린더(`PJ2KEBRAYSRM`·`10M1NTRNR`·`k-gc`) | **재확인 — 변경 없음** | 12-26 05:45 KST 재확인: 3건 모두 현행 데이터와 일치(만료·일정 변동 없음) |
| 5 | ANANTA `updates.json items.0.url` 깨진 URL 1건 | **수정 완료** | URL 퍼센트 인코딩 + `fetch_updates.safe_url` 정규화 + `build.py` URL 경고 방어 추가 |
| 6 | 실버 팰리스 임무 검색 힌트 초성 `ㅅㄱㅌ` (0건) | **수정 완료** | `ㅅㄱㅌ` → **`ㅅㄱㅅㅎ`**(사고 실험, 3건 매칭) |
| 7 | 커밋된 `dist/` 구버전 (HTML 135·sitemap 128 vs clean 162·155) | **진단 + 개선안 정리** (이번 PR 미실행) | 재현·영향 범위 실측 후 `.gitignore`/CI/문서 개선안 A/B/C 정리(§7). 구조 변경이라 별도 PR 권장 |

## 1. TFT `augFit` 교차 참조 7건

### 1.1 실데이터 확인

`site/extra/tft/index.html` `#tft-data`(708c247a): 덱 11종 · 증강 20종 · `augFit` 5항목. `scripts/four_games_integrity_audit.py`(F3)와 `scripts/patch_pipeline_check.py`(XR1) 모두 경고 7건으로 동일하게 검출했습니다.

| # | augFit 항목(덱) | 누락 항목 | 유형 |
|---|---|---|---|
| 1 | True Damage 키아나 리롤 | `간 큰 도박` | 증강 20종 밖 |
| 2 | 아리 패스트 8 | `흐르는 눈물` | 증강 20종 밖 |
| 3 | 잭스 슬로우 롤 | `교환의 장+` | 증강 20종 밖(`교환의 장`만 있음) |
| 4 | 잭스 슬로우 롤 | `요리용 냄비` | 증강 20종 밖 |
| 5 | 하이퍼팝 코부코 리롤 | `새로고침.exe` | 증강 20종 밖 |
| 6 | 하이퍼팝 코부코 리롤 | `희귀 컬렉션` | 증강 20종 밖 |
| 7 | 하이퍼팝 코부코 리롤 | **덱 자체** | 덱 11종 밖 |

### 1.2 19.2 실재 여부 조사 (2026-12-26)

- **6개 증강은 모두 세트 19 · 패치 19.2의 실재 증강**입니다 — OP.GG 세트 19 증강체 목록(교환의 장/교환의 장+/요리용 냄비/새로고침.exe/희귀 컬렉션/흐르는 눈물/간 큰 도박 모두 존재), TFTips SET19, topmeta, METAsrc(패치 19.2), SeeMeta(패치 19.2), Blitz(패치 19.2), tftanalytics(패치 19.2) 교차.
  - `교환의 장` 골드: 라운드마다 상점 새로고침 1회 + 2골드 · `교환의 장+` 골드: 라운드마다 새로고침 1회 + 8골드
  - `요리용 냄비` 골드 · `새로고침.exe` 골드(하이퍼팝 전용, 2성 직스) · `희귀 컬렉션` 골드 · `흐르는 눈물` 실버(2-1, 여신의 눈물 1 + 마나 7,000 사용 시 2개) · `간 큰 도박` 특성(무법자 전리품, 키아나)
- **`하이퍼팝 코부코 리롤`도 19.2 실재 덱**입니다 — tftanalytics 19.2 최고의 덱 글(Plat+ 4.38, 5위), metabot(하이퍼팝 코부코, 5레벨 3-1 슬로우 롤), tftcodex(하이퍼팝 코부코).
- 즉 7건은 **폐기된 이름이 아니라 "허브의 큐레이션 목록(증강 20종·덱 11종) 밖"**이라는 뜻입니다. 허브 화면은 augs를 링크 없는 텍스트로만 표시하므로 깨진 링크·오류 표시는 없었고, F3·XR1 경고만 남았습니다.

### 1.3 정한 수정안 — 권장안 A(현재 목록만 참조)

- 128-A 권장안 A대로 `augFit`을 현재 덱 11종·증강 20종만 참조하는 **4항목**으로 정리했습니다.
  - `잭스 슬로우 롤`: `교환의 장` → (유지) · 문장 유지
  - `아리 패스트 8`: `진형 유지` → 문장에서 "눈물·" 제거
  - `True Damage 키아나 리롤`: `복제 생성` → 문장에서 "도박과" 제거
  - `하이퍼팝 코부코 리롤`: 항목 삭제(현재 11덱에 이 덱이 없음)
  - `학살자 비에고 리롤`: 변경 없음
- **권장안 B(증강 20→26 확장)를 택하지 않은 이유**: 증강 도감 20종은 **19.1 기준 S/A 등급만** 담은 편집 목록("증강 티어는 19.1 기준 판단을 유지")이고 화면 클래스도 S/A 2종만 있습니다. 실재는 확인됐지만 19.2 티어는 집계 사이트마다 갈립니다(예: 요리용 냄비 A~B, 새로고침.exe B, 희귀 컬렉션 C, 교환의 장+ A~S+). 등급을 새로 판단해 넣는 것은 창작 위험이 있어 보류했습니다. 덱 추가도 OP.GG 19.2 11덱 집계(2026-12-20, 3,449,663보드)와 다른 출처의 통계를 섞게 돼 보류했습니다.
- **후속 후보**: 증강 도감 확장 시 출처·티어와 함께 `간 큰 도박`(다수 S) · `흐르는 눈물`(A) · `교환의 장`/`+`(A~S+) · `요리용 냄비` · `새로고침.exe` · `희귀 컬렉션`과 하이퍼팝 코부코 덱을 넣을 수 있습니다. 이때 `data/patch-pipeline.json`의 TFT `checked_at`도 갱신 대상입니다.

### 1.4 결과

- `four_games_integrity_audit.py --as-of "2026-12-26 02:35"` → **error 0 · warn 0 · info 3** (경고 7→0)
- `patch_pipeline_check.py --as-of "2026-12-26 04:40"` → **error 0 · warn 0 · info 4** (경고 9→0, §2 포함)
- `tests/123a` 스냅샷·건수 단언과 `tests/128a` 스냅샷·XR1 단언을 새 상태로 갱신(문서 `<!-- 123A-AUDIT -->`·`<!-- 128A-PIPELINE -->` 블록 재생성).

## 2. `data/apps.json` ↔ 허브 기준일 불일치 2건

| 게임 | 변경 전 | 허브 기준일 | 변경 후 | 근거 |
|---|---|---|---|---|
| `lol` | `updated: 2026-12-20` | `dataChecked.date 2026-12-15` | **`2026-12-15`** | TFT(12-20=patch.checked)·포켓몬(12-15=meta.official)과 같은 규칙으로 맞춤. `tests/128a` fixture 도 `2026-12-15`를 "일치" 값으로 사용 |
| `arc-raiders` | `updated: 2026-12-20` | "2.11.0 · 2026-12-22 기준" | **`2026-12-22`** | 12-22 Store Update 2.11.0 반영 기준일과 일치 |

- `apps.json.updated_at`도 `2026-12-25`→`2026-12-26`(파일 손본 날).
- side effect: `/lol/` sitemap lastmod 12-20→12-15, `/arc-raiders/` 12-20→12-22, 허브 카드 `data-updated` 동일 변경. `build.py --clean`·`check_build`(오류 0·경고 0)·`run_js_tests`·`tests/124a` 정상.
- **보류(기록)**: LoL `dataChecked.date`를 실제 재확인일 12-26으로 올리는 안(123-A 제안)은 `tests/099a` 고정값·허브 본문 "확인 2026-12-15" 3곳·`data/patch-pipeline.json`의 `lol.checked_at`·`tests/128a` 레지스트리 단언까지 연쇄 수정이 필요해 이번 범위에서 하지 않았습니다.

## 3. 기준선 실패 테스트 4종 — 원인 진단과 수정

12-26 05:40 KST, `source 708c247a` 클린 빌드 상태에서 4종 전부 재현했습니다.

| 테스트 | 재현 결과 | 원인(진단) | 수정 |
|---|---|---|---|
| `tests/064/test_silver_expiry_prep_064b.py` (스크립트) | **5 passed · 8 failed** | 12-22 00:59 실버 쿠폰 만료 직전을 합성하는 테스트인데 ① ACTIVE 42·EXPIRED 32 고정값(현재 40·37) ② "허브 5곳"(codes 허브가 096-A 이후 언급하지 않아 4곳) ③ 실버 허브 메타 `SILVERPALACE1214(12-22 00:59까지)` 2회 고정(100-A·106-B 재작성으로 메타에서 코드 제거) ④ 합성 시각(12-22)보다 나중인 현재 앱 갱신일 때문에 생기는 `hub-updated` 미래 경고를 개수 검사가 함께 셈 | 고정값 제거: ACTIVE/EXPIRED 기대치를 현재 데이터에서 파생, `hub-updated` 경고 분리, 가이드·허브는 "언급이 있는 비-실버 허브 전부 만료일 병기"로, 실버 메타는 "기한 없는 언급 없음"으로 검사 → **13 passed · 0 failed** |
| `tests/064/test_search_followup_064c.py` (스크립트) | **AttributeError** `'Site' object has no attribute 'hub_faq'` | `build.Site.hub_faq`가 **074-E 홈 다크 리디자인(c9724c46)**에서 제거됨(홈 FAQ 자체가 폐기) | 폐기된 홈 FAQ 3검사를 "홈 FAQPage 없음" 확인으로 대체. 홈 ItemList 14건·게임 FAQ·관련 링크 검사는 유지 → **62 passed · 0 failed** |
| `tests/091b/test_tool_pages_091b.py` (pytest) | **1 failed · 2 passed** | `EXPECTED = {3종}`과 `set(tools)` 완전 일치 요구. 094-B 이후 `data/tool-pages.json` 도구가 **15종**으로 늘어남(091-B 3종은 모두 같은 렌더러·예시로 published 유지) | 091-B 3종은 `EXPECTED <= set(tools)`로 부분집합 확인 후 3종 상세 검사 유지 → **3 passed** |
| `tests/094a/test_coupon_pages_094a.py` (스크립트) | **174 passed · 0 failed** (정상) | — | — |
| `tests/094a/e2e_coupon_pages_094a.py` (Playwright) | **207 passed · 6 failed** (3검사×2뷰포트) | **낡은 스냅샷**: 094-A(12-23) 작성 후 096-B(12-23)에서 ① `PJ2KEBRAYSRM` expireDate 12-30→**12-29** ② `GENSHINGIFT` 공식→**dead** 로 바뀜. 테스트는 12-30 경계와 GENSHINGIFT 유효를 고정하고 있었음(제품 동작은 데이터와 일치) | `PJ2KEBRAYSRM` 경계 시각·문구를 SSOT `expireDate`에서 파생, 공식 링크 확인용 코드를 2027-01-05에도 유효·공식 URL인 `TSARITSASCALLTOARMS`로 교체 → **213 passed · 0 failed** |

- 4종 모두 **제품 결함 0건**. 실패 원인은 "테스트가 옛 스냅샷/제거된 API를 붙들고 있음"으로 통일됩니다.
- 참고: 같은 계열의 옛 스크립트(`tests/048`·`060`·`061`·`062`·`063` 일부)는 이번 지시 목록 밖이라 손대지 않았습니다(§8).

## 4. D-7 임박 쿠폰·캘린더 재확인 (2026-12-26 05:45 KST)

| 항목 | 현재 데이터 | 웹 재확인 결과 | 판정 |
|---|---|---|---|
| 원신 `PJ2KEBRAYSRM` (D-3) | `s: official` · `expireDate 2026-12-29` · 메모에 "12-29 다수·12-30 표기도" | Tooltip.GG(12-24)·PityPlan(12-25)·gcouponplay(12-19) 모두 활성 유지·"12-29 종료 제보" 표기, DIGWOW는 12-30 표기 — **공식 만료 공지 없음** | 변경 없음 (D-3) |
| 포켓몬 `10M1NTRNR` (D-5) | `s: reported`(미검증) · `expireDate 2026-12-31` | Serebii(September 9th–December 31st 2026)·PokéBase·ChampDex·Game8·GameRant(Dec 31) 모두 활성 유지. 공식 홈페이지 공지 원문은 여전히 확인 불가 | 변경 없음 (미검증 유지) |
| 캘린더 `k-gc` (D-2) | `2026-12-25T11:00` ~ `2026-12-28T10:59` | 공식 `champions-news.pokemon-home.com/en/page/887.html`: Event Period **Dec 25 02:00 UTC ~ Dec 28 01:59 UTC** = KST 12-25 11:00 ~ 12-28 10:59. Serebii·pokemon.com 동일. 보상 포푸니크(3전 이상)도 일치 | 변경 없음 (D-2) |

## 5. ANANTA `updates.json items.0.url` 깨진 URL

- **원인**: Steam 뉴스 API(`ISteamNews/GetNewsForApp/v2 appid=4814120`)의 `url` 원문이 `.../news/externalpost/PlayGround.ru - официальная группа/1850460852997754` — 피드 라벨에 **공백과 키릴 문자**가 그대로 들어 있습니다(수집기 원문). `scripts/fetch_updates.py safe_url()`는 스킴만 보고 통과시켰고, `build.py` 검증도 "url 없음"만 봤습니다. `data/games/*/updates.json` 전체에서 비ASCII/공백 URL은 이 1건뿐입니다.
- 현재 노출 위치: `dist/*/feed.xml`은 최신 20건(가이드)만 실어 이 항목은 라이브 노출되지 않았지만, 수집이 갱신되면 RSS `<link>`가 깨질 수 있습니다.
- **수정**
  1. `data/games/ananta/updates.json items[0].url`을 퍼센트 인코딩(`%20`, `%D0...`)으로 저장. 인코딩 URL은 HTTP **200**(playground.ru 기사로 리다이렉트) 확인.
  2. `scripts/fetch_updates.py safe_url()`: 공백·비ASCII 경로/쿼리/프래그먼트를 퍼센트 인코딩(이미 `%XX`인 부분은 유지), 빈 호스트·스킴 불량 거부.
  3. `scripts/build.py Game.validate()`: update URL에 공백/비ASCII가 남으면 빌드 경고(`URL 에 공백/비ASCII 문자`) — 렌더러 진입 전 방어.
  4. `tests/121a`: `test_ananta_games_data_urls_valid_except_known_steam_feed_entry` → `test_ananta_games_data_urls_all_valid`(잘못된 URL 0건 + 인코딩 확인).

## 6. 실버 팰리스 임무 검색 힌트 초성

- `site/extra/silver-palace/index.html`의 `초성 검색 <kbd>ㅅㄱㅌ</kbd>` → 어떤 제목·별칭과도 맞지 않아 **0건** (115-A 기록 그대로).
- 현재 52행 제목·별칭 기준 실제 매칭되는 예시를 시뮬레이션으로 찾아 **`ㅅㄱㅅㅎ`**(사고 실험)으로 교체 — `사고 실험 기본`, `사고 실험 10번 방`, `야성의 집행자`(별칭 `사고 실험 4번`) **3건 매칭**. 1건만 원하면 `ㅅㄱㅎㄱ`(사건 회고)도 가능.
- LoL 허브 placeholder의 `ㅂㅅㄱㅌ`는 `보석 건틀릿`으로 매칭됨(수정 불요).

## 7. 커밋된 `dist/` 구버전 — 진단과 개선안 (이번 PR 미실행)

### 7.1 실측

- `source 708c247a`에서 커밋된 `dist/`: 파일 **185개** · sitemap **128 URL** · HTML **135개** (마지막 dist 커밋 `d6d1e97e` 2026-12-18).
- `build.py --clean` 직후: 파일 **262개** · sitemap **155 URL** · HTML **162개**.
- **재현**: 708c247a 워크트리를 빌드 없이 그대로 열어 `pytest tests/124a` → **3 failed** (135<160, sitemap 구버전 등). 099a·115a~130a 등 나머지 596건은 통과.
- CI(`deploy-pages.yml`)는 매번 `build.py --clean` 후 검증·배포 → **라이브 영향 0**. 로컬 체크아웃 직후 dist 의존 테스트가 깨지는 것이 유일한 피해.
- 문서 상충: `HANDOFF.md` 78행 "dist/ 커밋 금지(빌드 산출물)" vs `README.md` 86행 "dist/ 저장소에 커밋한다" · `.gitignore`에 dist 미등록. `main`은 dist 배포본 겸 복구용으로 별도 유지.

### 7.2 개선안

- **A(권장, 별도 PR)**: `source`에서 `git rm -r --cached dist` + `.gitignore`에 `dist/` 추가 + README 86행을 "빌드 산출물, 커밋하지 않음(CI가 clean build)"으로 정정. `main`(복구용 dist)은 그대로. 영향: 열린 PR 중 dist를 수정한 PR이 없으면 충돌 0, CI·Pages 흐름 불변. 단 이 PR처럼 dist 추적 해제는 변경 파일 185개 삭제 diff가 생겨 리뷰·병합 범위가 커지므로 이번 최소 수정 PR과 분리.
- **B(최소 가드)**: dist는 두고, dist 의존 테스트(124a 등)가 `build.py --clean` 이전에는 스킵되거나 명확한 안내를 내도록 `DIST_READY` 판정에 "sitemap URL 수 < 실제 소스 URL 수" 같은 신선도 조건 추가 + README/HANDOFF 문구 통일.
- **C(문서만)**: README 86행을 HANDOFF와 통일하고, HANDOFF의 검증 절차 첫 줄에 "테스트 전 `python3 scripts/build.py --clean`(커밋된 dist는 12-18 기준으로 낡음)" 명시.
- 이번 PR은 **C에 준하는 내용을 이 문서로만 기록**하고 코드·문서 수정은 하지 않았습니다(사용자·메인 판단 후 별도 PR).

## 8. 변경 파일

| 파일 | 변경 |
|---|---|
| `site/extra/tft/index.html` | `augFit` 5→4항목(현재 덱·증강 목록만 참조) |
| `data/apps.json` | `lol.updated 2026-12-15` · `arc-raiders.updated 2026-12-22` · `updated_at 2026-12-26` |
| `site/extra/silver-palace/index.html` | 초성 검색 힌트 `ㅅㄱㅌ`→`ㅅㄱㅅㅎ` |
| `data/games/ananta/updates.json` | `items[0].url` 퍼센트 인코딩 |
| `scripts/fetch_updates.py` | `safe_url()` 퍼센트 인코딩·호스트 검증 |
| `scripts/build.py` | update URL 공백/비ASCII 경고 |
| `tests/064/test_silver_expiry_prep_064b.py` | 데이터 파생 기대값(13 passed) |
| `tests/064/test_search_followup_064c.py` | 폐기된 홈 FAQ 검사 제거(62 passed) |
| `tests/091b/test_tool_pages_091b.py` | 3종 부분집합 검사(3 passed) |
| `tests/094a/e2e_coupon_pages_094a.py` | PJ2KEBRAYSRM 경계 SSOT 파생·공식 링크 코드 교체(213 passed) |
| `tests/121a/test_121a_missions_integrity_and_puzzles.py` | 잘못된 URL 0건 단언 |
| `tests/run_js_tests.py` | 045-C `apps.json arc-raiders updated` 고정값 12-20→12-22 (CI 실패 원인) |
| `tests/123a/test_123a_four_games_sync.py` | augFit 4·warn 0 스냅샷 |
| `tests/128a/test_128a_arc_and_patch_pipeline.py` | warn 0·XR1 0·APP1 0 스냅샷 |
| `docs/123a-four-core-games-sync-and-audit.md` · `docs/128a-arc-metadata-and-riot-patch-pipeline.md` | `<!-- 123A-AUDIT -->`·`<!-- 128A-PIPELINE -->` 스냅샷 재생성 + 130-B 각주 |
| `docs/130b-backlog-audit-and-fixes.md` | 이 문서 |
| `CHANGELOG.md` · `HANDOFF.md` | 130-B 항목 |
| `dist/**` | **커밋하지 않음** |

## 9. 검증 (2026-12-26)

- `python3 scripts/build.py --clean` ✅ (경고 0)
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅ rc=0 · 모든 스크립트 동작 확인 (045-C `apps.json arc-raiders updated` 고정값을 12-22로 갱신 후)
- `python3 scripts/four_games_integrity_audit.py --as-of "2026-12-26 02:35" --strict` ✅ error 0 · warn 0 · info 3
- `python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --strict` ✅ error 0 · warn 0 · info 4
- `pytest tests/099a 104a 110a 111a 115a–130a 123a 128a 091b 121a` 등 ✅ **727 passed · 2 skipped**
- `pytest tests/109a 112a 113a 114a 114a_ops 107a 103a 102a 101a 100a 099b 099c 098b 097a 097b 096a 096a-consistency 095a` ✅ 46 passed + 스크립트 8종 통과
- `python3 tests/064/test_silver_expiry_prep_064b.py` ✅ 13/0 · `tests/064/test_search_followup_064c.py` ✅ 62/0 · `tests/091b` ✅ 3 passed
- `python3 tests/094a/test_coupon_pages_094a.py` ✅ 174/0 · `tests/094a/e2e_coupon_pages_094a.py` ✅ **213/0** (Playwright Chromium 390×844·1280×800)
- `python3 tests/126_130b/test_126_130b.py` ✅ 15/15

## 10. 남긴 한계·후속

- TFT 증강 도감 20→26 확장·하이퍼팝 코부코 덱 추가(§1.3)는 출처·티어 판단이 필요해 보류.
- LoL `dataChecked.date` 12-26 갱신(§2)은 099a·128a 레지스트리·본문 3곳 연쇄 수정이 필요해 보류.
- `dist/` 추적 해제(§7.2 A)는 별도 PR.
- 목록 밖 옛 스크립트(`tests/048`·`060`·`061`·`062`·`063` 일부, `node` 미설치 의존 1건)는 기존처럼 실패 상태로 남겨 두었습니다.
