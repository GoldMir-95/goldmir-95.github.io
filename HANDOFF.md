# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

## 2026-12-29 · 211-B TFT 보유 재료 클릭 → 메타 덱 추천 (Draft PR · 병합·배포 없음)

- 기준 `source` `3d03d28`, 브랜치 `feat/211b-tft-material-deck-tool`. 메타 덱 탭 첫 화면(덱 표 앞)에 재료 8종 클릭/개수 ± → 동시 완성 가능 최대 개수(정확 탐색, 재료 중복 계산 없음)·재료 겹침 순 덱 추천 5종(더보기), 근거 배지(지금 완성 n/m·겹침·1개 더면), 전환 가이드(초반·레벨업·아이템 순서)+4×7 미니보드·코스트 테두리(1~5·7) 범례. 데이터는 페이지 `#tft-data`(19.2 덱 11종·2026-12-26 확인·분석 보드 4,272,632개) 재사용, 새 통계 없음.
- 파일: `site/static/js/tierq-211b-tft.js`·`site/static/css/tierq-211b-tft.css`(신규), `site/extra/tft/index.html`(마운트 `id="tierq-211b-tft"`+CSS/JS 참조+CLS 예약), `tests/211b/test_211b_tft.py`(15종 중 14 통과·1 xfail).
- ⚠️ 중복 핸드오프: 기존 b069 보유 재료 도구(`#b069-inv`, 같은 저장 키 `nexa:tft:inv:v1`)와 b071 첫 재료/보유 유닛 추천이 그대로 남아 있어 재료 진입점이 겹친다. 211-B는 다른 탭 storage 변경만 반영하고 b069는 storage 리스너가 없어 같은 탭에서 211-B로 바꾼 개수가 b069 화면에 즉시 반영되지 않을 수 있다(새로고침/재렌더 시 동기화). 통합·제거는 회귀 위험 때문에 이번 범위에서 하지 않았으니 후속에서 한 도구로 합칠 것.
- TIERQ 브랜드 전면 반영은 210-A 범위라 TFT 페이지 구 브랜드 잔존은 그대로 두고 테스트 xfail로 명시했다. 병합·배포는 별도 담당.

## 2026-12-26 · LoL 솔로 스크린샷 문제 수정·배포

- 원인: 포지션 비율 소스(championrates)에 CORS 헤더가 없어 브라우저 조회가 막혔고, 폴백이 편집 추천 9명씩(탑은 키 없음 0명)만 분류해 승률·픽률·밴률·비율이 전부 빈칸, 추천순이 사실상 가나다순이었다.
- 수정: 비율 내장본 `site/static/js/lol-solo-data.js`(sync_lol_meta.py가 스냅샷과 함께 생성)로 즉시 렌더, 포지션 분류 플레이 비율 0.5% 이상(탑47·정글46·미드39·원딜25·서폿36), 정렬 플레이 비율순/이름순, 표에서 승률·픽률·밴률·등급 빈칸 열 제거(실측 탑 TOP10은 상세에서만), 편집 추천 배지는 이름 옆 표기, 패치 표기 26.24 환산.
- 검증: build/check 오류0·경고0, JS 전체, verify_images 0·0, tests/lol_solo 4종, 헤드리스 크로미엄 1280·390 스크린샷 검수(카운트·정렬·빈칸 없음 확인, 아이콘은 헤드리스 네트워크 차단으로 플레이스홀더).

## 2026-12-26 · LoL 솔로 랭크 전면 개편 (Draft PR · 병합·배포 없음)

- 솔로 탭 재구축(`site/static/js/lol-solo.js`·`css/lol-solo.css`): 전체 챔피언 173명 포지션 탭(전체/탑/정글/미드/원딜/서폿)·검색·정렬(추천/승률/픽률/밴률/이름) 고밀도 표, 행 클릭 인라인 상세(포지션 픽 비율 바·추천 룬 페이지·핵심 룬 설명·같은 패스 대안·카운터·팁·스킬 순서). 솔로 상세에 증바람 빌드·증강 미포함(완전 분리).
- 자동 갱신: 페이지가 Data Dragon 최신 버전·챔피언·룬 + 공개 포지션 픽 비율을 런타임 조회(6시간 캐시, 실패 시 내장 폴백). `scripts/sync_lol_meta.py` 스냅샷(`data/lol/solo-snapshot.json`, 16.24.1·173명) 병행.
- 수치 원칙: 승률·픽률·밴률은 실측 집계 있는 탑 TOP10만, 나머지는 빈칸. 추천 등급·룬은 NEXA 편집 추천 명시. 경쟁 브랜드 전면 표기 없음(작은 출처 링크만).
- 챔피언 상세 모달 겹침 제거: 스플래시 위 제목 겹침 → 제목을 이미지 아래로 분리, 텍스트 overflow-wrap, KPI auto-fit.
- 검증: build/check 오류0·경고0, JS 전체, verify_images 0·0, tests/lol_solo 통과. 실브라우저·CI 미검증.

## 2026-12-26 · 최신 통합 Draft (18 PR + 147~152-B · 병합·배포 안 함)

기준 `source` `7fa6f398`, 브랜치 `integ/latest-257-276-147-152b`. 포함 #257·#258·#260·#261·#262·#264·#265·#266·#267·#268·#269·#270·#271·#272·#273·#274·#275·#276 + 로컬 147~152-B 6커밋 cherry-pick. #266 TS 2건(missions og-meta 경로·KeyboardEvent)과 prototypes 밖 import를 이관으로 해소해 `tsc` 0·`next build` 성공, 정적 build/check·JS·verify_images 통과. ANANTA는 EXTRA_APPS 예약 상태 유지(sitemap 미편입), 게이트 OFF 프로토타입 운영 미노출 유지. 병합·배포는 별도 승인.

## 2026-12-26 · 138~142-B 루틴·피벗·공유·게이트 (Draft PR · 병합·배포 안 함)

기준 source `930bd9cf` + PR #249(133~137-B) + PR #248(133-A 시너지 SSOT) 결합, 브랜치 `feat/138-142b`. TFT 시너지 공식 아이콘+활성 숫자 배지 실연동·아이템 피벗·덱 공유 카드, 홈 루틴 스트립(D-7 쿠폰 복사·이어보기), 실버 이어하기 칩, LoL 즐겨찾기 비교기 고정·상황별 템트리, ARC 로드아웃 정리, og secure_url/twitter:url 보강, 제보 시트 로컬 draft, Next 이관 델타·한줄팁/파티 게이트 유지(운영 미노출). 상세 `docs/138-142b-routine-pivot-gates.md`. 실브라우저 미검증.

## 2026-12-26 · 133~137-B 톤 루프 (Draft PR · 병합·배포 안 함)

기준 source `930bd9cf`, 브랜치 `feat/133-137b-tone-loop`. TFT 라이트 검은 박스 제거·상단 2겹 통합·서브탭 세그먼트·시너지 텍스트 배지(최대3+N), 홈 고정바 라이트 토큰·44px 마감, 미검증 쿠폰 기본 접힘, Next 컴포넌트 계약(HeaderSwitcher/GlobalSearchModal 경계 신규), 한줄팁·파티 게이트 설계(운영 미노출). 상세 `docs/133-137b-tone-loop.md`. 실브라우저 미검증.

## 2026-12-26 · PR #238·#239·#240·#241 통합 (Draft PR · 병합·배포 안 함)

기준 source `708c247a`, 브랜치 `integ/238-241`. 130-B 수리·UX 폴리시·126-B TFT 리디자인·126-A 메타 파이프라인 통합본. TFT 표시는 2026-12-26 확인·표본 4,272,632·1등 열 표시가 정답 상태. 워크플로 초안은 docs/에만 있고 cron 꺼짐(승인 전 설치 금지). 실브라우저 360/390/1280·CI는 PR에서 확인 필요.

## 2026-12-26 · 130-B 이월 항목 7대 전수 검수 및 안전 수리 (Draft PR · 병합·배포 안 함)

기준 source `708c247a`(2차 통합 릴리스 #237 직후). 브랜치 `fix/130b-backlog-audit-and-fixes`. TFT `augFit` 7건 정리(5→4항목) · `data/apps.json` 기준일 동기화 · 실버 팰리스 초성 힌트 · ANANTA URL 인코딩+수집기 방어 · 기준선 실패 테스트 4종 진단·수정 · `dist/` 개선안. 상세 `docs/130b-backlog-audit-and-fixes.md`. 로컬 테스트 전 `python3 scripts/build.py --clean` 필수(커밋된 dist는 12-18 기준으로 낡음).

## 2026-12-26 · 126-B 긴급 TFT 전면 리디자인 (로컬 완료 · 병합·배포 전)

기준 source `708c247a`. `site/extra/tft/index.html` 히어로·우측 사이드바 제거, 슬림 컨트롤 바 + 와이드 다크 덱 테이블 + 행 아코디언(빌드업/4×7 보드/초밥 우선순위). 데이터 한계: 덱 1등률·유닛 코스트 필드가 없어 해당 열·코스트 색상은 숨김/중립(필드 추가 시 자동 표시). 검증 build/check 0·0, JS 전체, verify_images, `tests/126b_tft_redesign/` 61 checks 통과. 실브라우저 360/390/1280 미검증. 기존 `tests/087b`는 제거된 히어로/스트립 구조를 검사해 갱신 필요. `dist/**` 제외.

## 2026-12-26 · 126~130-B 통합 (Draft PR · 병합·배포 안 함)

기준 source `1e2b9de`(릴리스 #230). 브랜치 `feat/126-130b-ui-finish`. 전역 focus-visible·허브 44px·reduced-motion, MissionSearchClient 경계, 도구 카드 밀도, 저장함 44px, PartyEntry 토큰(미노출). 상세 `docs/126-130b-ui-finish.md`. 실브라우저 360/390/1280 미검증(126-C 필요).

## 2026-12-26 · 121~125-B 통합 (Draft PR · 병합·배포 안 함)

기준 source `95b1014f`. 브랜치 `feat/121-125b-integrated-ux`. 공통 CSS 토큰·터치·대비 마감만, 데이터 무변경. 상세 `docs/121-125b-integrated-ux.md`.

## 2026-12-26 · 123~125-B 백로그 델타 (Draft PR #228 누적 · 병합·배포 안 함)

기준 `source` 95b1014f, 브랜치 `feat/122b-detail-finish`(122-B PR #228). 승인 카드 최소화를 위해 별도 PR 없이 누적.
- ARC 허브 44px 터치, 복사 `CopyToast` aria-live 통일, og/twitter 메타 확인, tests/123_125b 3건.
- 실브라우저 360/390/1280 미검증. 병합·배포 금지(별도 승인).

## 2026-12-25 · 119-B UI/UX·도구 고도화 (Draft PR · 병합·배포 안 함)

기준 `95b1014f`. 도구 상단 빠른 이동 칩·data-component 경계·reduced-motion·모바일 즐겨찾기 44px. 상세 `docs/119b-ui-ux-tools.md`. 실브라우저 미검증.

## 2026-12-24 · 104-B 홈 4섹션 압축 (Draft PR · 병합·배포 안 함)

기준 `884dcb4f`(최신 source). 브랜치 `feat/104b-home-compact`.
- 홈 4섹션: 내 고정 게임(즐겨찾기 `nexa:favs:v1` 있을 때만 최상단, hub.js `renderPinned`) · 게임 · 인기 도구 정확히 6(리딤 코드 타일 제거, 헤더 링크 유지) · 가이드 4. 플랫폼 도구 4종(codes/calendar/my/feed) 카드는 기존대로 게임 목록 제외 유지.
- 알파벳 모노그램·'예정' 배지, 홍보 h1 문구·개수 표기, 프리즘 그라데이션 장식 제거. 56px 슬림 헤더 유지.
- 모바일 360/390: 탭 한 줄 균등(가로 스크롤 제거), 칩 한 줄, 도구 설명 2줄 클램프, 가이드 날짜 하단, 맨 위로 버튼 겹침 여백.
- 검증: build/check 오류0·경고0, JS 전체, verify_images 오류0, tests/104b 22건. 실브라우저 미검증(playwright 없음).

## 2026-12-24 · 099-C 4차 독립 SEO 도구 2종 (메이플 결정석 · LoL 증바람 증강)

기준 `efe5fb9` (PR `#167` / `099-A`, `source` 위 분기). 브랜치 `feat/099c-maple-lol-tools` (Ready PR은 `source` 대상 · 병합·배포 승인 대기).
- **독립 도구 2종 published (10 → 12종)**: `/maplestory/boss-crystal-calculator/`(허브 `#maple-data` 보스 56종 + `docs/099a` 규칙·예시·FAQ, 상위 12종 합산·파티 최대 인원 분배·월간 검은 마법사 분리·`nexa:maple:boss` 저장) · `/lol/aram-augment-tier/`(허브 `#lol-data` 증강 83종·챔피언 24명 + `docs/099a` 예시·출처·FAQ, 3택 비교 공동 1위/미등록 처리·필터/정렬).
- **검증**: `build --clean`·`check_build`(오류 0·경고 0, 콘텐츠 114 · HTML 147)·`run_js_tests` 전체·`verify_images`(오류 0·경고 4 기존 `arc-raiders`)·`094a`(172)·`094b`·`095a`(144)·`096a`(163)·`097a`(265)·`097b`(7+JS13)·`098b`(8+JS21)·`099a`(395)·`099c`(9+JS)·`verify_ux_standards`(`UX_STANDARDS_OK`). Playwright `360/390/1280px` 4페이지(`issues=[]`, 오버플로 `0px`, GA4 사전 전송 `0`, `FAQPage` 1, `1280×800` 결과 상단 노출 메이플 `743px`/LoL `661px`, 상호작용 전부 통과) 및 4장 스크린샷 검수 완료.
- **병합 충돌·후속 참고**: `site/extra/*` 무수정으로 뮤즈 PR `#168`(`099-B`, CI 통과)과 파일 겹침 0건. PR `#167`(`099-A`)은 이 브랜치 베이스로 포함(병합 시 `#167` 종료 가능). `099-A` 점검에서 확인된 신규 공식 스타레일 코드 **`STARRAILZZERO`**는 `nexa-shared-data.js` 미반영(다음 데이터 갱신에서 승인 후 반영 예정).

## 2026-12-23 · 098-C TFT 아이템·지표 겹침 수정 + 4개 탭 서브탭 UX 정리

기준 `41b784b` (`source`, PR `#162`·`#161` 배포본). 브랜치 `fix/098c-tft-overlap-ux-tabs` (PR은 `source` 대상 · 병합·배포 승인 대기).
- **겹침 수정(`site/extra/tft/index.html`)**: 데스크톱 `.deck-head`/`.deck` 의 `.dk-items` 폭이 `92px`(실측 아이콘 3개+패딩+`.dk-ct` 배지 `~106px`)로 좁아 `평균 등수` 열과 겹치던 버그 해결 → `36px minmax(148px,1fr) 212px 118px minmax(154px,166px) 56px`, `gap: 10px`, `<=1200px` 는 2줄 카드 레이아웃으로 조기 전환.
- **서브탭 UX 정리**: 기존 4개 상단 탭(`decks`/`items`/`aug`/`guide`)·ID·DOM 순서는 그대로 두고 `role="group"`+`aria-pressed`+`data-sub` CSS 토글(FOUC 0)로 세그먼트 서브탭 도입(`decks`: 티어표 / 덱 추천·피벗 / 성향·운영, `items`: 기존 `nav.m1a-nav` 4개 단일 보기, `aug`: 티어·덱별 추천 / 역찾기·실전 팁, `guide`: 입문·첫 판 흐름 / 실전 팁·실수·10분 루틴). `b073Jump`/`m1aJump`/`m1aApplyParams`/`m1aApplyHash`가 해당 서브탭을 자동 전환.
- **검증**: `build --clean`·`check_build` 오류 0·경고 0(HTML 143)·`run_js_tests` 전체·`verify_images` 오류 0·`verify_tft_items`·`verify_tft_m1a`·`065b`·`066b`·`069b`·`071b`·`072b`·`073b`·`094b` 통과. (`087b` 1건 `#tab-aug`, `070b` 1건 `window.m1aJump`는 `41b784b` 기존 실패.) Playwright 7해상도(`1440`~`360px`) 오버플로 `0px`, 콘솔/페이지 오류 `0`, 데스크톱 3개 열 최소 간격 `10px`(겹침 0), 서브탭/점프 12/12 통과, `1280` 기본 높이 `3,438px`.

## 2026-12-23 · 095-B 통합 (094-A + 094-B)

- 쿠폰 모듈 플래그(_coupon_pages_registered)는 모듈 소유 — 빌더가 먼저 세우면 등록이 빈 목록으로
  끝나 쿠폰 페이지가 사라진다. 빌더 훅은 _coupon_hook_done만 쓴다. 반환 레코드는 도구가 아니다.
- check_build는 Site 생성 시 쿠폰 등록이 끝나 site.coupon_pages로 sitemap/expected/자리표시자를 검사한다.
## 2026-12-23 · 095-A 게임 데이터 최신성 · 쿠폰 17건 공식 출처 기준 정비 · 쿠폰 회귀 테스트

기준 `1786b9e` (source, 2026-12-23). 브랜치 `feat/095a-data-coupons-tests` (PR은 source 대상 Draft · 병합·배포 안 함).
- **명조 4.0 개막 정리(`site/extra/wuwa/index.html`)**: 정적 히어로·메타·일정·카운트다운·픽업 레일을 phase069 `open` 분기와 같은 문구로 통일(개막 전/예정 문구 제거, `4.0 공식 업데이트 내용 2026-12-23 대조 · 티어·도감은 3.8 기준` 유지). 남은 '4.0 예정'은 도달 불가능한 before/maint 분기와 미사용 NEW 등급 라벨뿐. 4.0은 12-22 점검(05:00~12:00 KST 공지)을 거쳐 개막(조기 종료 보도 있음).
- **스타레일 4.8 개막 정리(`site/extra/starrail/index.html`, `data/i18n.json`)**: title/OG/JSON-LD/FAQ/히어로/체크리스트/픽업 레일을 `4.8 개막`으로 갱신, 티어·빌드는 `4.7 기준`으로 명시(신규 2명 미반영). 4.8 신규 엘렌·아스트라 야오 광추명 한국어 공식명 반영, `4.8 예정` 라벨 → `4.8 신규`. phase069 open 분기: `4.8 개막`(점검 후 5시간 경과 시점)으로 전환하되 `sub`에 `공략 기준 4.7 · 4.8 데이터 갱신 전` 유지. 공식: `hsr.hoyoverse.com/ko-kr/news/168353`(2026-12-23 공개, 점검 07:00·약 5h·성옥 300 + 문제 수정 보상 300·버전 기간 ~2027-02-01 07:00 KST).
- **메이플스토리(`site/extra/maplestory/index.html`, `data/i18n.json`)**: 현재 버전 `1.2.422(2)` → `1.2.422(4)`(12-22 21:51 적용). 마이너(3)(12-22 14:48·메카닉 M-FL 데미지/힐데 카이저 뇌명)·(4)(메카닉 스킬 비정상 간격) 수정 내역 추가. 수치 기준 `1.2.421` 유지. 공식: `maplestory.nexon.com/News/Notice/150701`·`150696`. `data/apps.json` updated는 run_js_tests가 고정하므로 미변경.
- **쿠폰 17건(원신 9·명조 1·스타레일 7) 판정 → `site/static/js/nexa-shared-data.js`**: 유지·수정 12(공식 도메인 출처 + `공식` 근거 메모 + 12-23 확인), 수정(미검증 강등) 1(`QYJWFB784MFL`), 보류 1(`CDOF4X83H7X2`, reported+verify), 만료 이동 3(`GENSHINGIFT` 2026-05-20 사용 한도 도달 · `7B4VU9SSYEVT`·`AEONAHA` 12-22 만료 분류). `PJ2KEBRAYSRM` 만료일 2026-12-29(12-30 표기와 추적기 차이 메모). 활성 40→37 · 만료 34→37 · official 15. 허브 쿠폰 목록(genshin CODES_OK/SOFT/DEAD · starrail CODES_ACTIVE/EXPIRED)과 `/codes/` FAQ·noscript 동기화. `VERIFIED_AT`(전체 점검 시각 2026-12-21 16:00 KST)은 미변경 — 개별 코드 메모에 12-23 확인일 기록.
- **쿠폰 검증 테스트(`tests/verify_codes_b19.py`)**: 기준 브랜치 실패 원인 2가지 — ① 083에서 `/codes/`에 보조 인라인 스크립트(`co-top`, 1.2KB)가 추가돼 `inline_script()`가 "1개"를 요구하다 실패 → `(function ()` 중 가장 긴 스크립트 선택(0개·10,000자 미만 다수면 실패). ② 085-A UI 개편으로 `meter-txt`→`rail-meter-txt`, 미사용 집계 이동(`state-counts`/`kpi-unused`), 범위 노트 문구 변경 → 어서션 갱신. 데이터/페이지 회귀 아님. `verify_codes_b19.py`·`verify_codes_issue21.py` 모두 통과.
- **신규 `tests/095a/test_095a_regression.py`**: 17건 판정·중복·공식 출처 불변식 · 만료 경계(PJ2KEBRAYSRM 12-29 23:00 활성/12-30 00:30 만료) · 집계(eligible 15) · 허브 동기화 · `inline_script` 회귀 · 게임 데이터 최신성 문구 (144 checks).
- 검증: `python3 scripts/build.py --clean` 경고·오류 0 · `python3 scripts/check_build.py` 오류 0·경고 0 · `python3 tests/run_js_tests.py` 통과 · `python3 tests/verify_codes_b19.py`·`verify_codes_issue21.py`·`tests/095a/test_095a_regression.py` 통과. `dist/**` 커밋 없음(빌드 후 원복).
- 확인 못 함: 4.0·4.8·1.2.422(4) 이후 추가 핫픽스는 12-23 20시 기준 넥슨/호요버스 공지 없음. 팰월드 모바일은 공식 12-23 뉴스 링크(`palworldm.com/ko/news/9502`) 본문을 읽지 못해 미반영. 094-A 17건 외 `pokemon:10M1NTRNR`은 official+비공식 출처로 남아 있음(범위 밖).

## 2026-12-23 · GA4 조회 중복 방지

측정 검증 시 dataLayer와 실제 collect 요청을 구분하세요. 과거 중복 기록은 소급 수정되지 않습니다.
## 2026-12-23 · 094-B 도구 3종 published (content 인터페이스 · 인페이지 계산 · 쿠폰 연결점)

기준 source `4cef4c1`(093-B 배포). 브랜치 push·Draft PR·병합·배포는 메인 담당(미실행).
- **인터페이스**: `data/tool-pages.json` `content:{renderer,source:{hub,block}}` → `resolve_tool_pages()` 검증
  (published인데 content 없으면 빌드 중단) → `scripts/tool_content.py` 렌더러가 허브 JSON 블록에서
  초기 HTML 표·예시·계산기 + 임베드 JSON 생성. 전용 자산 `site/static/js/tool-pages.js`·
  `site/static/css/tool-pages.css`(content 도구 페이지에만, `render_page(extra_css=...)`).
- **3종 published**: `/tft/item-combiner/`(8×8·36종·역검색, 사용처 유닛+덱 병기),
  `/genshin/elemental-reactions/`(반응 15·공명 8·달빛별빛 5·EM/파티 계산),
  `/pokemon/type-calculator/`(방어표 18·매트릭스 324·복합 계산).
- **원신 단일화**: 인라인 `REACTIONS`/`RESONANCE`를 허브 `genshin-data` JSON 블록으로 이전(허브 JS도 같은 블록 파싱,
  `orders`/`coef`/`requires`/`counterparts` 구조화). `possibleReactions()` 과장(물 없는 만개·쇄빙) 수정.
  허브 정적 달빛·별빛 표는 JSON과 check_build가 대조.
- **쿠폰 연결점**: `scripts/coupon_pages.py` 있으면 `register_coupon_pages(site)` 1회 호출, 없으면 무동작,
  오류는 숨기지 않음. 쿠폰 파일 자체는 이번 작업에서 만들지/고치지 않음. GA4·워크플로 무수정.
- **검색 랭킹**: 제목 부분일치('롤'⊂'롤토체스')를 정확 별칭('롤'=LoL) 아래 등급으로 (`search.js` partial 등급).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · verify_images 오류 0(기존 경고 4) ·
  tests/090 35 · tests/091b 3 · tests/094b 파이썬 14 + JS 29 · verify_tft_items.
  **실브라우저 390/1280 미검증** — 배포 전 직접 진입·새로고침·대표 입력·뒤로가기·오버플로 0·콘솔 0 확인 필요.
  `dist/` 커밋 금지(빌드 산출물).
## 2026-12-23 · 094-A 원신·명조·스타레일 전용 리딤코드 페이지 (Draft PR · 뮤즈 연결 대기)

기준 `source` `3714d07feb0352c9d267a6a2aef2203daa9d2652`(지시 기준 `4cef4c1` 위에 최신 `source` 리베이스). 브랜치 `feat/094a-coupon-pages`. **통합 빌드 전 — 공개 완료 판정 아님.**
- **`scripts/coupon_pages.py`(신규)**: 진입점 `register_coupon_pages(site)` — `site/static/js/nexa-shared-data.js` 만 원본으로 `/codes/genshin/`·`/codes/wuwa/`·`/codes/starrail/` 를 `dist`에 렌더하고 sitemap(`lastmod`=VERIFIED_DATE, hreflang ko+x-default)·검색 색인(`kind/cat=tool`, slug codes)·`dist/codes/index.html` 의 `<!--CP:GAME-LINKS-->` 자리표시자를 게임별 링크 카드로 치환. 순수 함수 `coupon_page_records(site)`·`validate_shared_data()`·`audit_shared_data()` 공개. 모듈 내부 오류는 잡지 않고 그대로 올림.
- **뮤즈 연결 필요(공통 파일은 커밋하지 않음)**: ① `build.py main()` — `site.validate()`, `--clean`/`DIST.mkdir`, `build_pages()` 전에 `try: from coupon_pages import register_coupon_pages` 후 1회 호출. ② `check_build.py` — `check_sitemap` 기대 개수에 `coupon_page_records(site)` 3개 URL(+파일·hreflang ko/x-default·lastmod=updated) 추가, `check_expected` 의 expected HTML 에 `record['html_rel']` 3개 추가. 로컬 임시 연결로 `build --clean`·`check_build` 오류 0·경고 0(HTML 138)·`run_js_tests` 통과 확인 후 두 파일 원복.
- **페이지(`site/templates/coupon-page.html` 신규 템플릿)**: 초기 HTML은 점검 시각(`2026-12-21 16:00 KST`) 기준 정적 분류(유효=공식 확인 / 미확인 / 만료), 화면에서는 `NEXA_CODES` 공용 규칙으로 지금 시각 재판정 + 만료 경계 타이머. 복사(클립보드 실패 시 선택된 입력칸 대안), 사용 완료(`nexa:codes:used` 공유 키), ‘미사용만’·검색·필터 초기화, 공식 교환 링크(원신·스타레일 `?code=` 자동 입력, 명조 게임 내 입력), 딥링크 `?code=`·`#code-CODE`, 유효 0개 정직한 빈 상태, FAQ(화면=JSON-LD), 확인 기준(확인일·지역·KST 만료 시간대).
- **`site/extra/codes/index.html`**: 기존 `/codes/` 유지. rail 에 자리표시자 `<!--CP:GAME-LINKS-->` 1줄(모듈이 켜질 때만 링크 카드로 치환 — 연결 전 빌드·검사 영향 0).
- **검증(임시 연결 빌드)**: `build.py --clean` · `check_build.py` 오류 0·경고 0 · `run_js_tests.py` 전체 · `tests/077/e2e_redeem_077.py` 42/42 · `tests/094a/test_coupon_pages_094a.py` 171 passed · `tests/094a/e2e_coupon_pages_094a.py` 213 passed(390×844·1280×800, 스크린샷 `work/094a-shots/`). 연결 원복 후 `build --clean`·`check_build` 0/0(HTML 135)·`run_js_tests` 확인.
- **남은 일**: 뮤즈 `build.py`·`check_build.py` 연결 → 통합 빌드에서 쿠폰 페이지 3개·sitemap·검색 색인·`/codes/` 링크 카드 공개 판정. 데이터 검증 리포트: ‘공식 확인’ 중 공식 도메인 URL 과 ‘공식’ 표기가 함께 확인되지 않는 코드 17건(공용 데이터 담당 보완 후보 — 이번 작업은 코드 수정 없음).

## 2026-12-23 · P1 서비스 출시·검색 유입 기반 구축 (giscus 제거 · 독립 도구 URL · SEO · 설정화 · GA4 준비)

기준 `740598e6` (integration/026-home-tools, 089 병합). 브랜치 `feat/p1-launch-seo-foundation`.
- **P1-1**: `build.py` GISCUS/comments_section/extra_comments/COMMENTS_THEME_SCRIPT/{{COMMENTS}}, `base.html` {{COMMENTS}}, `i18n.json` comments.* 4키, `nexa-chrome.css` .nx-comments* 규칙 삭제. `strip_dead_comments_css()` 가 extra 플랫폼 허브의 댓글 CSS 를 빌드 결과에서만 제거. GitHub Discussions 데이터는 그대로.
- **P1-2/P1-4**: `data/tool-pages.json`(schema_version 1, tools[]) → `Site.resolve_tool_pages()`(검증: hub/EXTRA_APPS·anchor 원본 존재·slug 중복·published 필수 title/description/updated) → `render_tool_page()`(base.html, page="tool", hreflang lang+x-default, og_slug=hub)·`tool_sitemap_entry()`·`build_tool_pages()`·검색 색인 항목·`extra_seo_links()` 로 허브 내부링크. `build_sitemap`/`search_index`/`main()` 연결. `NEXA_TOOL_PAGES_FILE` 은 테스트 전용 덮어쓰기. 문서 `docs/TOOL-PAGES.md`.
- **P1-3**: `check_hash_and_favorites_compat()` + `tests/090/test_p1_launch_seo.py` (apps.json `#tab-*` 앵커 ↔ dist id, 원본↔dist `tab-*` id 동일, dist 내부 `#해시` 링크 대상, `nexa:favs:v1` 사용·`hub.js` favorites 모양·`nexa-sync.js` 감시·codes/calendar/feed/my 공유).
- **P1-5**: `ADSENSE_PROD_HOST = origin_hostname(config.site_origin)`(+ `DEFAULT_ORIGIN` 폴백 1곳) · `adsense_loader_snippet(client, host=None)` · `Site.adsense_prod_host` · `check_build.ADSENSE_GUARD_TOKEN` 파생 · `unify_brand_assets()` 가 extra 인라인 로더 호스트 치환 + `brand_mark_new(site_name)` · `brandify()` 를 데이터 로드/guide/extra HTML/copy_static(.js/.css)에 적용 · `app_name_en` fallback · ads.txt 주석. `tests/089` 상수 검사를 파생 검사로 갱신(가드 검증 20+건은 동일). 문서 `docs/BRAND-DOMAIN-AUDIT.md`.
- **P1-6**: `config.analytics = {enabled:false, ga4_id:"", cloudflare_token:""}`. `analytics_snippet()` 은 enabled=true + `G-[A-Z0-9]{4,}` 일 때만 gtag(자동 페이지뷰 false). `chrome.js` `scrubPII()`·`sanitize` 공개·`window.__NEXA_PV_SENT__` 로 page_view 1회. `run_js_tests.py run_ga4_optional()`.
- **P1-7/P1-8**: `docs/privacy-policy-draft.md`(운영 방침 `data/pages.json` 미변경), `docs/domain-migration-localstorage.md`.
- 검증: `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` **오류 0·경고 0** · `python3 tests/run_js_tests.py` 전체 · `python3 tests/089/test_adsense_guard_089.py` 40 passed · `python3 tests/090/test_p1_launch_seo.py` 35 passed · `python3 tests/082/test_home_dock_404_082.py` 63 passed · 더미 `NEXA_TOOL_PAGES_FILE=.../dummy.json` 빌드 → check_build 오류 0·경고 0(독립 도구 페이지 1개 생성 확인).

## 2026-12-23 · 084-A GTA 6 허브 전면 정리 (중복 제거 · 4칸 스펙 · 모바일 1열)

기준 `194d40d9` (integration/026-home-tools, 083 병합). 브랜치 `feat/084a-gta6-clean-redesign`.
- **분기(`build.py`)**: `subnav()` — `game.slug == "gta-6"`이면 `""`(상단 서브탭 바 없음) · `game_home_body()` — gta-6이면 `gta6_home_body()` · `PAGE_CSS` — gta-6 홈에만 `/assets/css/gta6-hub.css`.
- **`gta6_home_body`**: `.g6-hero`(브레드크럼 `.g6-crumb`·`h1.g6-title`·`.g6-subtitle`·`.g6-lede`·`dl.g6-specs` 4칸·`.g6-footnote`) + `.nx-layout.g6-layout` 안 `.nx-seg.g6-tabs`(한눈에/진행 보드/지도·지역/출시 정보/가이드) + 패널 5종(`_gta6_panel_overview` + 기존 checklist/regions/facts/guides 렌더러 재사용) + `_gta6_rail`(바로가기·공식 링크·출처 주석만; 상태/핵심정보 카드 없음). 끝에 `game_related_section` 유지(FAQ JSON-LD·관련 링크 보존).
- **`data/games/gta-6/home.json`**: `hero.{subtitle,lede,specs[4],footnote}` 추가(3개 언어, `{date}` ← `updated_at`), `kpis` 삭제.
- **`site/static/css/gta6-hub.css`**: `body[data-game="gta-6"][data-page="home"]` 한정. `--nx-tabbar-h: 0px`, `--accent/--gold`를 게임 포인트 바이올렛(라이트 `#6d28d9` / 다크 `#a78bfa`)으로 위임. `.g6-tabs`·`.g6-cards`·`.g6-editions`·`.g6-spec`(데스크톱 4열, ≤760 2열)·`.g6-badge`·`.g6-side-*`, `.nx-lede`/`.nx-tile p` 말줄임 해제.
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests · tests/084 정적 50·e2e 88(오버플로 0·깨진 이미지 0·JS 오류 0) · tests/065e 49·063 49·아난타 무변. 로컬 Playwright는 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`.

## 2026-12-23 · 083 404 헤더 언어 · 검색 오버레이 키보드 · /codes/ 맨 위로 · 공략 코드 복사

기준 `4270b3cb` (integration/026-home-tools, 082 병합). 브랜치 `feat/083-404-search-codes-copy-polish`.
- **404 언어별 크롬(`build.py`)**: `_notfound_localized_chrome(block_lang)`가 `render_page(lang=..., page="hub", body="")`에서 `a.nx-skip`~`</header>`·`footer.site-footer`~`</footer>`·`.search-overlay`~`button.nx-back-top`을 잘라 `<template data-nf-variant="ko|zh-Hant">`로 본문에 심음. `lang_script`는 `render_page(..., scripts=lang_script)`로 문서 끝(defer 스크립트 앞)에서 실행되어 `<html lang>`·`body[data-lang]` 설정 + 블록 선택 + 스왑 5종(헤더·skip·푸터·오버레이·맨 위로). `/en/`·`/404.html`은 default `en` 그대로.
- **검색 오버레이(`nexa-chrome.css` 083 블록)**: `body[data-page] .search-overlay .quick-result.is-active` — border `--nx-prism-ring`, inset 3px left + 2px ring, prism 14% tint. 모바일 640 이하 오버레이 `.quick-chip`/`.quick-chip-pin`/`.quick-chip-remove` 44px, wrap max-width 100%, chip white-space normal.
- **/codes/ 맨 위로**: `site/extra/codes/index.html`에 정적 `<button class="nx-back-top codes-top" id="co-top" data-codes-top hidden>` + 자체 스크립트(480px 임계, scrollTo smooth, #main focus). CSS는 `body:has(#toast.is-on)` 116px / `body:has(#co-return.is-on)` 230px(≤760px). `chrome.js`는 `.nx-back-top` 존재로 주입 생략.
- **가이드 코드 복사**: `chrome.js` `nx083GuideCodeCopy()` — `body[data-page="guide"]`에서 `.prose pre`/`.guide-body pre` decorate, `.code-copy-wrap` + `.code-copy-btn`, clipboard→execCommand fallback, `✓ 복사됨` 1.5초, MutationObserver. CSS `.code-copy-wrap > pre { padding-top: 2.9rem / 3.9rem }`, 버튼 36/44px. 색은 `--nx-prism-ink`/`--nx-prism-ring`.
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · tests/083 · 082~074e·034e 회귀. 로컬 Playwright는 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`.

## 2026-12-22 · 082 홈 리딤 뱃지 · 하단 독 프리즘 활성 · 404 리디자인 · 접근성

기준 `0d12a04b` (integration/026-home-tools, 081 병합). 브랜치 `feat/082-home-dock-404-a11y-polish`.
- **홈 리딤 뱃지**: `build.py` `hub_tools_teaser`가 인기 도구 6개 뒤에 `<a class="nh-tool nh-tool--codes" href="/codes/" data-home-codes-tile>` + `.nh-tool-top` 안 `span.nh-tool-badge[data-home-codes-badge][data-badge-unused][data-badge-zero][data-badge-title]`(초기 hidden)를 출력. 홈 `scripts`에 `nexa-shared-data.js` → `genre.js` → `hub.js` 순으로 추가. `hub.js` `syncCodesBadge()` = `NEXA_CODES.summarize(used, new Date(), "all", reported).eligible` → 뱃지 `미사용 {n}`/0이면 `모두 사용 완료`(`data-state="zero"`), `storage`(nexa:codes:used·nexa:codes:reportedExpired)·`pageshow`·`focus`·`visibilitychange`에서 즉시 갱신. `window.__NEXAHUB__.syncCodesBadge` 노출.
- **홈 CSS(`nexa-home-dark.css` 082 블록)**: `.nh-card/.nh-tool/.nh-guide` hover·focus-visible 프리즘 보더, `.nh-tool--codes`(grid-column 1/-1)·`.nh-tool-badge`·`[data-state="zero"]`, hub 검색 플레이스홀더 `#94A3B8 opacity 1`.
- **하단 독(`nexa-oneflow.css` 082 블록)**: `.of-dock a.is-active, .of-dock a[aria-current="page"]` — `border-top-color: var(--nx-prism-ring)`(2px border-top 그대로), `color: var(--nx-prism-ink)`, 시안→블루 그라데이션 배경. 높이·그리드는 무변경. `/codes/`에는 원래 `#of-dock`이 없는 설계라 넣지 않았고 대비만 점검.
- **404(`build.py` `build_404`)**: `.nf-page` 안에 `.nf-logo`(nexa-logo-dark.png) · `.nf-code` 404 · `h1[data-notfound-heading]` · 3개 언어 블록(`data-notfound-lang`) 각각 `.nf-sub` + `.nf-quick`(홈·리딤 코드·캘린더·MY `nf-btn`, 홈은 `nf-btn--primary`) + `.nf-more`(인기 허브·가이드/게임 칩 `nf-chip`). `page="hub"` 다크 테마 재사용, `noindex=True` 유지, 073-F 링크 보존.
- **접근성·가이드(`nexa-chrome.css` 082 블록)**: `.nx-skip`(라이트 `#0C4A6E`+흰 글자 / 다크 `#38BDF8`+`#0B0D12`, 44px), `.nx-comments-foot a` 대비(`--nx-prism-ink`)+44px, `.quick-search input::placeholder`·`.my-launch input::placeholder`=`--text-3` opacity 1, `.guide-stats a` 44×44, `.guide-card` 줄바꿈·뱃지 정렬 가드, 모바일 `.footer-games-wrap/.footer-games { min-width: 0 }`(가로 스크롤이 페이지를 밀지 않게).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · tests/082 정적·e2e · 081·080·079·078·077·076·074e·034e 회귀 통과. 로컬 Playwright는 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`.

## 2026-12-22 · 081 게임 허브 프리즘 UI · 공략·가이드 읽기 UX

기준 `345c3af8` (integration/026-home-tools, 080 병합). 브랜치 `feat/081-hub-article-uxui-polish`.
- **허브 프리즘(`nexa-chrome.css` 081 블록, `html[data-nxs-game]` 범위)**: `.nx-top::after` 1px 프리즘 라인, 활성 `.nx-tab[aria-selected=true]` 프리즘 보더+시안 하단 라인, `:is(.gi-redeem,.sr-redeem,.wu-redeem,.coupon-redeem,.sp-redeem)` 프리즘 엣지, `:where(...):focus-visible` 프리즘 링. 게임별 `--gold` 채움은 유지.
- **허브 복사 피드백(`chrome.js` `nx081HubUx`)**: `documentElement` 위임 click — `:is(.gi-code,.sr-code,.wu-code,.sr-rail-code,button.coupon-code,[data-coupon-copy])`의 배지/label 또는 `*redeem` 링크 글자를 `✓ 복사됨`으로 1.5초 변경(`is-copied`). `disabled`·`.is-dead` 제외. (document에 붙이면 `run_js_tests.py` 분석 스텁의 단일 click 핸들러를 덮어 실패하므로 **반드시 documentElement**에 붙일 것.)
- **맨 위로**: `base.html` 가이드의 기존 `.nx-back-top` 임계값 `app.js` 560→480px. `chrome.js`는 `[data-back-top], .nx-back-top, .b069-top` 이 없는 허브에 슬림 `.nx-back-top`(44×44, 14px 라운드)을 주입하고, `#of-dock` 이 있으면 `body.has-of-dock`을 붙여 `@media (max-width:899px)`에서 `bottom: calc(68px + env(safe-area-inset-bottom))`.
- **읽기 진행률 바**: `app.js`가 `body[data-page="guide"]`에만 `.nx-read-progress`(2px·fixed·z130·pointer-events none) + `<i>`(scaleX, 시안→블루→바이올렛 그라데이션, rAF 스로틀, `data-progress` 0~100, reduced-motion에서 transition none)를 삽입.
- **가이드 표**: `nexa-chrome.css` 081 블록 — `.prose .table-wrap`/`pre` `overflow-x:auto`, `@media(max-width:620px)`에서 `table-layout:auto` + `:has(thead th:nth-child(4/5/6))` min-width 480/560/620px(좁은 화면에서 페이지 넘침 0, 표만 가로 스크롤). 허브 390px 탭 압축(`.nx-tab small` 숨김, 실버 7탭만 두 줄), 코드 `b` 줄바꿈 허용, `.db-add/.db-own` 44px 히트 영역(::before 26px 알약).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · 080 정적 57/e2e 98 · 079 정적 62/e2e 106 · 078 정적 55/e2e 77 · 077 정적 35/e2e 42 · 076 100 · 074e 164 · 034e e2e 통과 · tests/081 정적 41/e2e 136. 로컬 Playwright는 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`.

## 2026-12-22 · 080 UX/UI 브랜드 일관성 · /my/↔/codes/ 만료 제보 동기화

기준 `8f654b5c` (integration/026-home-tools, 079 병합). 브랜치 `feat/080-uxui-brand-polish`.
- **프리즘 토큰**: `nexa-chrome.css` `:root` `--nx-prism-cyan/blue/violet/ring/grad`(다크 `#38BDF8/#3B82F6/#818CF8`, `html[data-theme="light"]`는 `#0C4A6E/#1D4ED8/#4F46E5`, ring `#0369A1`), 공용 `:where(...):focus-visible`와 헤더 포커스 링이 `var(--nx-prism-ring)`.
- **다크 홈**: `nexa-home-dark.css` 080 블록 — `.nx-top.nh-top::after` 1px 프리즘 보더, `.nh-tabs [role=tab][aria-selected=true]`·`.nh-cta`·검색 포커스·`:focus-visible` 프리즘. `#0B0D12`·4섹션·076 로고 유지.
- **`/codes/`**: `codeRow`에서 `src-tag`를 `.co-fresh` 줄로 옮겨 `.co-top`을 게임·상태·D-day 한 줄로(`.dday { margin-left:auto }`). `.co-next::before` 프리즘 엣지, `.co-next-go`·`.redeem-link` 프리즘 CTA(44px), `.co-chip[aria-pressed=true]` 프리즘. 빈 상태 `renderActive`가 `#co-empty` 안에 `.co-empty-msg`+`#co-reset-filter[data-co-reset-filter="1"]`를 그리고 `resetCodeFilters()`(게임 all·q ""·미사용만 off·★ off·`?game=` 제거)를 실행, `__NEXACODES__.resetFilters` 노출.
- **`/my/`**: `state.codesReported`+`loadCodesReported()`(`NEXA_CODES.loadReportedExpired` 재사용) — `getEligibleCodes/getCodesByStatus/unusedList/summarize` 호출부 전부에 `reportedMap` 전달, `recomputeForNow()`에서 재로드, `window.addEventListener("storage")`로 `nexa:codes:reportedExpired` 직접 수신(NexaSync WATCHED 9키는 그대로). 노출 `__NEXAMY__.getCodesReported/unusedCodesCount/codeSummary`. `nexa-oneflow.js` `todayCoupons`도 `NEXA_CODES.loadReportedExpired()`로 만료 제보 코드를 제외.
- **oneflow/calendar/feed**: `nexa-oneflow.css` 활성 세그먼트·포커스 프리즘, calendar `.ev-gcal`/`.next-gcal`/`.gbtn[aria-pressed=true]`, feed `.fd-chip`/`.fd-fav`/`.fd-read-btn`·`@media (max-width:520px)` 1열 카드(날짜·배지 겹침 수정)·`.fd-g`/`.fd-foot` 링크 44px.
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · 079 정적 62/e2e 106 · 078 정적 55/e2e 77 · 077 정적 35/e2e 42 · 076 100 · 074e 164 · 034e e2e · 064f 0 failed · tests/080 신규. 로컬 Playwright는 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu FONTCONFIG_PATH=/workspace/.deblibs/root/etc/fonts` 필요.

## 2026-12-22 · 079 UX 2차 개선 + ‘만료됨’ 제보·원신 만료 확정

기준 `2296b841` (integration/026-home-tools, 078 병합). 브랜치 `feat/079-ux-polish-round2`.
- **원신 만료 확정**: `AZHGG7H2ZQZS`·`2BJ64QRZ7RT8` → `nexa-shared-data.js` EXPIRED(`s:"dead"`, 2026-12-22 사용자 실측 만료 확인), 원신 허브 `CODES_DEAD`·FAQ 갱신. 활성 40(원신 21). 사용자 “이미 사용됨” 13개 코드는 만료 처리 금지(활성 유지).
- **`/codes/` ‘만료됨’ 제보**: `nexa:codes:reportedExpired`(별도 키) — 카드 `.co-expired-btn[data-mark-expired]`·복귀 배너 `#co-return-expired`·토스트 `[data-toast-expired]` → 활성 목록·다음 미사용 바·미사용 집계·칩에서 즉시 제외, 만료 탭 그룹(자동 open) 하단 `만료됨 · 내가 제보` + `[data-restore-expired]` 되돌리기, 토스트 `[data-toast-undo-expired]` + GitHub 이슈 링크(`issues/new?title=…&body=…`). 공용 API `reportedKey/loadReportedExpired/saveReportedExpired`, `splitCodes/summarize/getEligibleCodes(..., reportedMap)`.
- **`/codes/?game=<id>`**: `GAME_PARAM_ALIAS`·`readGameParam`·`syncCodeUrl` — 칩 클릭 시 `replaceState` 로 `?game=` 동기화(전체는 제거), `setTab` 은 쿼리 유지. `nextBarCandidates` 는 `getEligibleCodes` 래퍼의 `x.code` 로 게임 필터(079 수정).
- **칩 ‘미사용’ 뱃지** `.co-chip-unused[data-unused]`(사용이 생기면 표시) + `updateChipsLive` (setUsedState에서 호출). **복사 피드백** `flashCopied`(✓ 복사됨 1.5초)·카드 본문 클릭 복사.
- **`/calendar/`** `googleLink` = `action=TEMPLATE&text&dates&details&location`(+`ctz=Asia/Seoul` 마지막), 남은 카드 `캘린더 추가 +`(`.ev-gcal`, 지난 카드 숨김), `#next-list` `.next-gcal` `캘린더 +`. `window.__nexaGoogleLink` 노출.
- **단축키**: `chrome.js` 도구 페이지 `/` 포커스·`Esc` 검색어 지우기/블러(`body[data-page]` 는 app.js 담당), `search.js` Esc 2단계 `preventDefault` + 문서 레벨 `closePanel`.
- **390px**: `nexa-home-dark.css @media(max-width:420px)` `.nh-tabs` 패딩 5px·gap 2px(`/en/` 탭 넘침 0), `nexa-chrome.css` `a.nx-brand, a.nx-reset` 44px, `my` `.my-launch-list a` 44px.
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · 078 정적 55/e2e 77 · 077 정적 35/e2e 42 · 076 100 · 074e 164 · 034e e2e 통과 · 064f 0 failed · tests/079 신규. 로컬 Playwright 는 `LD_LIBRARY_PATH=/workspace/.cache/debs/root/usr/lib/x86_64-linux-gnu PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright` 필요.

## 2026-12-22 · 078 UX 종합 개선 (리딤 코드 동선 · 허브 딥링크 · 신뢰·가독성)

기준 `45e7ea01` (integration/026-home-tools, 077 병합). 브랜치 `feat/078-ux-polish-bundle`.
- `/codes/`: 상단 `#co-next`(다음 미사용 1탭 바로 교환 + 클릭 즉시 복사 + 다음 코드로 이동, 0개면 `모두 사용 완료!`), `#co-unused-toggle`(`미사용만`, `nexa:codes:unusedonly`), 사용 완료 카드 하단 정렬, `#co-return` 복귀 배너(`방금 연 {CODE}, 사용 완료할까요?` / `사용 완료` · `닫기`, `sessionStorage` `nexa:codes:pending`), 모바일 390px 필터 칩 가로 스크롤 + 44px 터치 타깃.
- 게임 허브: 원신 `.gi-redeem` · 스타레일 `.sr-redeem` = `바로 교환 ↗`(`?code=`), 명조 `.wu-redeem` = `복사 후 열기`(쿼리 없음), 실버 팰리스 쿠폰 카드 `[data-coupon-redeem]` = `바로 교환 ↗`(만료 시 숨김). 네 허브 모두 `assets/js/nexa-shared-data.js` 로드 + `NEXA_CODES.redeemUrl(game, code)` 재사용.
- `/calendar/`: `nextActionMs` 정렬(진행 중=종료, 시작 전=시작), `eventCountdownText` 유형별 카운트다운(만료/마감/종료/시작, 진행 중은 기존 `종료 D-n` 유지), `앞으로`/`남은 일정`, `전체 게임`+`지난 일정 포함`, 메타 8종.
- `/my/`: `#codes-helper` 항상 표시 + `renderVerifiedAt()`(`NEXA_CODES.verifiedAt`). `/about/`: 3언어 14개 타이틀 기준 최신화(`data/pages.json`).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · 077 정적 35 · 077 e2e 42 · 076 100 · 074-E 164 · 034-E e2e 통과 · tests/078 정적 55 · e2e 77(1280·390, 오버플로 0·깨진 이미지 0·JS 오류 0). 로컬 Playwright 는 `LD_LIBRARY_PATH=/workspace/.cache/debs/root/usr/lib/x86_64-linux-gnu PLAYWRIGHT_BROWSERS_PATH=/workspace/.cache/ms-playwright` 필요.

## 2026-12-22 · 077 리딤코드 원클릭 자동입력 딥링크

기준 `dae3747f` (integration/026-home-tools, 076 병합). 브랜치 `feat/077-redeem-oneclick-deeplink`.
- `/codes/` 카드의 공식 교환 버튼을 ‘바로 교환 ↗’로 바꾸고 링크 `href` 에 `?code=` 를 넣었습니다(원신·스타레일·실버 팰리스 — 실제 공식 페이지에서 입력칸 자동 채움 확인). 클릭 시 클립보드에도 복사하고 하단 토스트에 1클릭 `사용 완료 / 되돌리기` 버튼을 띄웁니다. 명조·포켓몬 챔피언스는 웹 교환 페이지가 없어 `게임 내 입력` 그대로 + 클릭 복사만 합니다.
- 공용 데이터 `site/static/js/nexa-shared-data.js`: `GAMES[*].redeemCodeParam` · `NEXA_CODES.redeemUrl(game, code)` 추가. 스타레일 공식 URL 은 **`https://hsr.hoyoverse.com/gift`** — `/ko/gift` 나 `/ko-kr/gift` 는 404 이므로 언어 경로를 붙이지 마세요(원신은 `/ko/gift`·`/en/gift`·`/zh-tw/gift` 지원). `/codes/` 는 한국어 단일 허브(`/ko/codes/`·`/en/codes/`·`/zh-hant/codes/` 없음).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체(077 포함) · tests/077 정적 35 · Playwright 42(1280·390, 오버플로 0·깨진 이미지 0·페이지 오류 0). dist/ 는 커밋하지 않음(CI 빌드).

## 2026-12-22 · 076 NEXA A안 「프리즘 넥서스」 로고 적용

기준 075 병합 `553fb039` (integration/026-home-tools). 브랜치 `feat/076e-nexa-brand-logo`.
- 원본 로고 3종(가로 다크/라이트·정사각 아이콘) → `scripts/make_brand_assets.py` → `site/static/img/brand/`: `nexa-logo-dark/light.png|webp`(293×96 투명), `nexa-mark.png|webp`(256), `favicon-32/64.png`(둥근 모서리). `apple-touch-icon.png`(180) 교체, PWA `icon-192/512/maskable-512` 는 `scripts/share_assets_data.py` 번들 갱신.
- `base.html` · `build.py`(BRAND_LOGO_*_PATH·BRAND_MARK_NEW·ICON_LINK_NEW·manifest·favicon 링크) · `check_build.py`(로고 검증) · `nexa-chrome.css` · `nexa-home-dark.css` 수정. extras 허브는 빌드 치환으로 자동 적용.
- 테마 전환은 `html[data-theme="light"]` 유무(속성 없음/`dark` = 다크 로고). 좁은 폰(≤480px)은 `.nx-brand-logo` 를 `object-fit:cover; object-position:left center` 로 심볼만 표시. 데스크톱 `.nx-brand` 폭 244px(제목 잘림 해소).
- 검증: build --clean · check_build 오류 0·경고 0 · run_js_tests 전체 · tests/076(100) · Playwright 162조합 오버플로 0. dist/ 는 커밋하지 않음(CI 빌드).

## 2026-12-22 · 075 경쟁 브랜드 전면 표기 정리

기준 074 병합 `f7d7a0b3`. 화면 전면에 경쟁 사이트 브랜드(PS/LOL.PS/OP.GG/Prydwen/Game8 등)를 내세우지 않고 NEXA 자체 용어(종합 점수·추천순·메타 집계·커뮤니티 등급)로 교체. 데이터 출처는 푸터/작은 출처 표기와 원본 링크로만 정직하게 유지, 수치 날조·변경 없음. 가이드 본문의 출처 라벨(자료 출처 목록)은 작은 출처 표기로 유지. 상세는 CHANGELOG 075.

## 2026-12-22 · 074-E 홈 전면 리디자인 (다크 UI · 4섹션 · 검색 버그 수정)

기준 HEAD `b4c3f225` (073 통합, integration/026-home-tools). 브랜치 `feat/074e-home-dark-redesign`.
- 홈(`/ko/`·`/en/`·`/zh-hant/`)은 이제 **Header(56px) + Section 1 games · 2 tools · 3 guides** 뿐입니다. 홈은 `html[data-theme="dark"][data-theme-fixed="dark"]` · `body[data-page="hub"]` 로 고정 — 밝은 테마로 되돌리지 마세요(사용자 직접 지시). 다른 페이지 테마·헤더는 그대로입니다(base.html 의 `HEADER_SEARCH/THEME_BTN/NAV_TOGGLE/PAGE_CSS/HTML_THEME*` 자리표시자).
- 홈 마크업은 `nh-*` 클래스 + `site/static/css/nexa-home-dark.css` 만 사용하고, 기존 hub CSS(style.css)는 다른 페이지용으로 남겨 두었습니다(죽은 규칙).
- 검색: `search.js` — 입력 전 `data-popular-games`/`data-popular-tools` 로 ‘인기 게임 / 자주 쓰는 도구’ 렌더, loading↔empty 상호 배타(`viewState`/`panelVisibility`), 색인 후보 `indexCandidates()`(meta → script src 기준 → 루트 → /assets), build 가 `assets/data/search.json` 별칭도 씀.
- `genre.js` — 탭 id `upcoming` 은 data-state=upcoming 매칭, `favoriteFirst()` 로 ★ 게임을 맨 앞 정렬(nexa:favs 시). `hub.js` — renderFavorites 첫 줄에서 markCards() 호출 후 [data-fav-list] 없으면 return.
- 검증: build --clean, check_build 오류 0·경고 0, run_js_tests 전체(074-E 포함), tests/074e 164 통과, Playwright 로컬(ko/en/zh-hant × 1280/390) 스크린샷·검색·탭·★·하위경로(--base-path /sub) 검증. 스크린샷 `docs/screenshots/task-074e-home-dark/`.
- PR #122(073-E)와 i18n.json·build.py·search.js·genre.js·base.html·feed/index.html·스크린샷 경로가 겹칩니다 — 병합 시 본문의 `nh-*` 홈 전면 개편이 우선입니다.

## 2026-12-22 · 074 LoL 증바람/협곡 전면 정리 통합 (A~E 5묶음) + 자동갱신 수정·명조 4.0 배지

기준 073 병합 `b4c3f225`. A~D가 전부 `site/extra/lol/index.html` 한 파일이라 순서대로 3-way 병합·충돌 해소(CSS는 양쪽 유지, 빠른 이동은 C 세그먼트 점프+전체 챔피언 버튼, 하단 카드는 C 통합 카드 채택). 상세는 CHANGELOG 074.

- 통합 판단: 아군 점수 '+1 포지션 비겹침'은 증바람에 라인 개념이 없어 B대로 제거(계산·공식 문구 모두 +3/+2), 선픽 안전은 C의 역할 유연 픽으로 유지. 증바람 구간 포지션·'미확인'·선픽 표기 0건(grep 확인, '미확인'은 lol-data JSON 내부 기록만 잔존), 도감 카드 공/방/마 숫자 표기 없음.
- E: auto-refresh 실패 원인은 JS 테스트 날짜경계 단언(068-E)이었고 픽스처 주입으로 수정+실버 강등 반영. 다음 예약 실행(12-23 06:00 KST)은 CHANGED=0 예상이라 PR 없이 정상 종료할 것 — 실전 확인 필요. PR 생성 단계·같은 날 재실행 멱등성·NEEDS_REVIEW 전용 PR은 미검증/별도 승인 대기.
- 검증: build --clean, check_build 오류 0·경고 0(HTML 135), JS 전체 통과(quickjs venv), 단독 테스트 064~074 63종 중 57종 통과 — 실패 6종(064b 실버 메타 1·065d 2+JS 1·068d 승률 주장 1·068e playwright 미설치)은 기준본에서도 동일. verify_images 오류 0(경고 4 기존 arc). 실브라우저 390/1280 검수 미실시.
- 남은 일: 실브라우저 검수(탭 헤더 전환·전체 챔피언 그리드·슬롯 보드 터치/IME·협곡 표), 명조 4.0 티어/데이터 갱신, 스타레일 4.8(12-23) 개막 확인 후 배지 전환, auto-refresh 예약 실행 실전 확인.


## 2026-12-22 · 073 대형 플랫폼 장점 정제 통합 (A~F 6묶음) + 072 배포 실패 수정

기준 HEAD `96924165` (072). 겹침 A+F 3파일(build.py·style.css·base.html) 3-way 병합 충돌 0. 상세는 CHANGELOG 073.
방향: 취향 개선 금지, 대형 플랫폼(Steam·OP.GG·Discord·Reddit·Prydwen·Game8·HoYoLAB·Google) 장점만 정제.

- 072 배포 실패 원인: 실버 쿠폰 만료(12-22 00:59 KST) 후에도 JS 테스트가 오늘 마감 카드 존재를 단언. `tests/run_js_tests.py`를 날짜 경계 기준으로 수정(명조 4.0 점검 12:00 종료도 동일 처리)해 073에 포함.
- F OG 카드 18장·PWA 아이콘 3장은 바이너리 push 불가라 `scripts/share_assets_data.py` base64 번들(약 3.4MB)로 보관, build copy_static이 dist에 풂. 재생성 시 번들 갱신 필요.
- 검증: build --clean, check_build 오류 0·경고 0(HTML 135), JS 전체 통과(068-E 포함), 073 신규 A84·B25·C46·D84·E·F27 전부 통과, verify_images 오류 0(경고 4 기존 arc). 실브라우저 390/1280 검수 미실시.
- 남은 일: 명조 4.0(12-22 12:00 개막)·스타레일 4.8(12-23) 데이터/티어 갱신, auto_refresh 첫 예약 실행 확인, 실버 가이드 8편 명령형 쿠폰 문구 정리(E summary 참조), 카카오·디스코드 OG unfurl 확인.

## 2026-12-21 · 072 게임별 UI/UX 최적화 통합 (A~F 6묶음)

기준 HEAD `40d287d3` (071). 겹침은 `scripts/build.py`(A+F) 1곳, 3-way 병합 충돌 0. 상세는 CHANGELOG 072.

- 검증: build --clean, check_build 오류 0·경고 0(HTML 135), JS 전체, 072 신규 A39·B27·C37·D41·E·F 전부 통과, verify_images 오류 0(경고 5: 기존 arc-raiders 4+Pillow 없음). 실브라우저 390/1280 검수 미실시.
- E가 쿠폰 만료 경계 때문에 feed/my/today.js를 건드림(피클 영역과 겹칠 수 있음 — 병합 시 확인).
- 남은 일: 명조 4.0(12-22)·스타레일 4.8(12-23) 개막 후 데이터/티어 갱신, 실버 쿠폰 만료(12-22 00:59) 후 정적 문구 정리, auto_refresh 첫 예약 실행 확인.

## 2026-12-21 · 071 게임별 UI/UX 최적화 통합 (A~F 6묶음)

기준 HEAD `81e8fcb8` (070). 겹침은 `scripts/build.py`(A+F) 1곳, 3-way 병합 충돌 0. 상세는 CHANGELOG 071.

- 검증: build --clean, check_build 오류 0·경고 0(HTML 135), JS 전체, 071 신규 A48·B25·C42·D60·E40·F17 전부 통과, verify_images 오류 0(경고 5: 기존 arc-raiders 4+Pillow 없음). 실브라우저 390/1280 검수 미실시.
- 기존 069 extra_social_meta 실패는 A/F 통합만으로는 해소 안 됐고, 테스트 호출을 `site.extra_social_meta(...)`로 1줄 고쳐 59건 전부 통과로 해소.
- 남은 일: 명조 4.0(12-22)·스타레일 4.8(12-23) 개막 후 데이터/티어 갱신, 실버 쿠폰 만료 후 메타/JSON-LD 문구 정리, 제목 70자 초과 19쪽.

## 2026-12-21 · 070 게임별 UI/UX 최적화 통합 (A~F 6묶음)

기준 HEAD `93102fa2` (069). 겹침은 `scripts/build.py`(A+F) 1곳, 3-way 병합 충돌 0. 상세는 CHANGELOG 070.

- 검증: build --clean, check_build 오류 0·경고 0, JS 전체, 070 신규 A40·C41·B·D51·E·F 전부 통과, verify_images 오류 0(경고 4는 기존 arc-raiders). 실브라우저 390/1280 검수 미실시.
- 남은 일: 명조 4.0 개막 후 title/meta/JSON-LD 교체와 안나·루시엘 로스터/티어 갱신, 스타레일 4.8 엘렌·아스트라 데이터 확인 후 갱신, manifest 192/512 아이콘.

## 2026-12-21 · 069-A 홈/검색+SEO/신선도 (로컬 완료, 미배포)

- 최근 업데이트 레일(8건·상대시간 방문일 재계산), 검색 ?q= 동기화/링크 복사/신선도 칩/스켈레톤/하이라이트 전체 일치, SEO 메타·sitemap 이미지 확장. 상세는 CHANGELOG 069-A.
- 검증: build --clean, check_build 오류 0·경고 0, JS 전체, 069 59건, 065-A 25건, 066-A 40건, SEO 관련 061/064/065g/066g 통과. 062·063 각 1건 실패는 기준본에서도 동일(기존). 실브라우저 390/1280 검수는 환경 차단으로 미실시 — 배포 전 레일 스크롤·검색 공유 버튼 확인 필요.

## 2026-12-21 · 068 LoL 보완 통합 (A~E 5묶음)

기준 HEAD `70a6ae02`. 전부 `site/extra/lol/index.html` 한 파일이라 B 복사본(C/D/E 포함 확인)에 A를 얹어 충돌 해소. 새 수치 없음 — 전부 기존 편집 데이터·실측 재사용, 편집 추천/실측 구분 표기 유지.

- **A 챔피언 상세 KPI**: 티어·순위·평가 바·1순위 증강·핵심 룬 KPI, 한눈 칩, 스킬 표(P/Q/W/E/R 아이콘+선마), 칼바람 보정 양방향 바(미확인 유지), 빌드 경로 타임라인, 룬/소환사 주문 실제 아이콘(Data Dragon, 실패 시 data-fb), 증강 등급·이유, 카운터 상성 바(평가 점수 차이).
- **B 티어/랭킹**: 티어 배지 색상(S+/S/A/B)·그룹 헤더·범례, 솔로 정렬 칩+편집 티어 필터(해시 `#tab-solo/pos-jungle/tier-s`), 다른 포지션 이동 칩, 수치 바 기준 고정(승률 %·50% 눈금, PS 1위 대비, 픽/밴 전체 최고 대비, 증바람 평가 100점 절대값), 모바일 포지션 5열.
- **C 빌드/룬/카운터**: 구매 순서 4단계 스테퍼, 상황별 아이템 선택 가이드, 룬 페이지 5경로 시각화(세부 룬은 데이터 없어 미표시 명시), 카운터 상성 검색(목록에 없으면 우열 단정 안 함), 빌드/룬 요약 복사.
- **D 증바람 첫 화면**: 3단계 흐름 스트립, 선택 챔피언 빌드/증강 패널, 팀 조합 진단(담당 이름·부족 축 후보 제안, 가이드와 상태 공유), 리롤 판단 카드(숙련도 토글), 역할군 필터·검색 지우기.
- **E 도감 검색/탐색**: 자동완성 combobox(즐겨찾기→최근, 키보드·IME 가드), 난이도 필터·즐겨찾기만 토글·적용 필터 요약 칩, 카드 난이도 바·공/방/마, 그리드 방향키 이동, 빈 결과 단계 완화 버튼.
- 통합 해소: A KPI/스킬/보정과 C 스테퍼/룬 페이지/카운터 검색을 모달에 병행 배치(A 타임라인은 스테퍼 위 요약, A 룬 아이콘 뒤 C 룬 페이지), A가 지운 `coreItems`/`flexHtml`은 C 스테퍼용으로 복원, D 최종본의 `classList.toggle`→add/remove와 render() 리롤 갱신 훅 반영(run_js 목 DOM 수정 불필요).
- 검증: build --clean, check_build 오류 0·경고 0, JS 전체, 068 신규 A17·B48·D157·E65, 067 회귀 21·87·59·97·55 전부 통과. verify_images 오류 0(경고 4는 기존 arc-raiders). 실브라우저 390/1280 화면 검수는 미실시 — 배포 후 모달·자동완성·룬 아이콘 로드 확인 필요.

## 2026-12-21 · 067 LoL/증바람 집중 보완 통합 (A~E 5묶음)

기준 HEAD `955adaea`. 전부 `site/extra/lol/index.html` 중심이라 순서대로 3-way 병합·충돌 해소(메타/OG/JSON-LD는 24챔피언+솔로 전 포지션+공유/시너지/FAQ 합성, CSS·가이드 섹션은 양쪽 유지, state는 soloPos+augHighlight 합성).

- **A 챔피언 상세 12→24명**: 신규 12명(미스 포츈·세라핀 S+ 등) 포함 전원 시작/코어 3종/상황 빌드·룬·스킬 순서·카운터·증바람 팁. 신규 12명 칼바람 보정치는 대조 전이라 `null`·"미확인" 표기(값 채우면 자동 해제). i18n·image-registry·065/066·run_js 카운트 동기화.
- **B 증바람 가이드**: 역할군별 추천(24명 기준 6역할군, 암살자 포함)·리롤/벤치·초중후반 운영·팀 조합 체크(최대 5명 커버리지 진단)·증강 등급별 원칙. 가이드 탭 끝, FAQ 앞.
- **C 솔로 전 포지션**: 탑 10명만 LOL.PS 실측, 정글·미드·원딜·서폿 각 9명은 수치 없는 NEXA 편집 추천 티어(S/A/B)로 명확히 구분. 전 행 카운터·팁·상세 연결(24챔피언 풀=모달, 그 외=도감 상세), 해시 `#tab-solo/pos-jungle/sort-tier`.
- **D 도감 고도화**: 스킬 P/Q/W/E/R(Data Dragon 챔피언별 JSON, 실패 시 이름만+재시도), 레벨 1~18 성장 스탯(공식 곡선, 공속은 근사 표기), 챔피언 비교 2~3명, 즐겨찾기/최근(localStorage), 증바람·솔로 이동(솔로는 포함 포지션으로 이동).
- **E 증강 비교/SEO**: 비교 결과 공유 해시 링크·복사, 시너지 조합 카드(편집 점수 88+ 기준), 추천 증강 하이라이트, 가이드 FAQ 7문항+FAQPage JSON-LD(화면 문구와 완전 일치).
- 검증: build --clean, check_build 오류 0·경고 0, JS 전체, tests/067 5종+065/066 회귀 전부 통과. 실브라우저 390/1280 화면 검수는 미실시 — 배포 후 모달·도감 스킬 로드·비교·공유 링크 확인 필요.
- 남은 일: 신규 12명 칼바람 보정치 대조 후 채우기, 솔로 비탑 포지션 실측 수집 시 `measured` 전환.

## 2026-12-20 · 050 ARC Raiders 허브 전면 개선

기준 HEAD `2f013a01`(047 병합). 참고 사이트(arcraidershub.com) 구조·정보설계만 참고, 콘텐츠·이미지 복사 없음.

- 무기 행: 한줄 설명 `one`(26종, 기존 note 도출), 장갑 효과성 배지(AMMO.armor: heavy/energy/launcher=hi, medium=mid, light/shotgun=lo — 분포 10/8/8), 핵심 스펙(탄창·개조 슬롯·헤드·탄약 무게/스택). 장갑 효과 필터, 비교표·모달 동기화. 무기 무게는 데이터 없어 미표시.
- 가이드 탭(`#tab-guide`): 초보·상황별(솔로 Anvil/Stitcher, 파밍 Ferro/Stitcher+Looting Mk.2, PvP Tempest/Vulcano, ARC Hullcracker/Bettina)·파밍·탈출. 프리셋 `PRESETS`+`applyPreset()`가 플래너에 저장까지 수행. 가이드 카드 문구와 프리셋 값은 테스트로 동기화 검사.
- 빠른 진입 4종 + 섹션 앵커(`ANCHOR_TAB`/`routeHash`): 앵커 해시는 소속 탭 전환 후 스크롤. 모르는 해시는 기존 탭 유지(모달 히스토리와 무충돌).
- 등록: build.py mods, i18n `hub.arc-raiders.mod.guide` 3언어, apps.json tools(사전 렌더링 도구 링크 4종으로 증가).
- 검증: build --clean, check_build 오류 0·경고 0, JS 테스트 전체, 050 node 테스트 80건. 실브라우저 390/1280 육안·콘솔은 미검증 — 배포 전 화면 확인 필요.
- 남은 일: Embark 이미지 허가 답변 확인(기존), 무기 자체 무게는 위키 표 확인 시에만 추가.

## 2026-12-20 · 047 통합 (사전 렌더링 확대 · 홈 가독성 · 성능 지연 로딩)

기준 `integration/026-home-tools` `3e5805e8`(046 병합 후). A/B/C 3묶음 통합 PR이며 병합·배포 여부는 PR/원격 상태를 기준으로 확인한다.

- **A 사전 렌더링 확대**: TFT 파일럿을 genshin·wuwa·starrail·codes·lol·pokemon·arc-raiders·maplestory·sts2까지 총 10/14 허브로 확대. 허브마다 `<!--PRERENDER:SUMMARY-->` 1개, 빌더가 apps.json+i18n 단일 소스로 요약·도구 링크·noscript 생성. 제외: calendar·feed·my(개인화/플랫폼), silver-palace(정적 텍스트 이미 풍부).
- **B 홈 가독성**: 홈 섹션 간격 단일 리듬·구분선·h2 악센트 바·설명 한 줄(5섹션), 추천 카드 칩 한 줄 고정, 글자 하한 상향, 임박 pill 44px CTA화, `내 게임 오늘 할 것`→`/my/#tab-tasks` 링크, 임박 pill 범위 해시(`#today-favs`/`#today-all`) 동기화. i18n `hub.today.my_link`·`hub.quick.sub` 3언어.
- **C 성능**: ARC `arc-hub-images.js`(290,610B) 수요 로딩(맵·플래너 탭/상세 모달/프리페치 시), `arc-weapon-icons.js` defer, NXS 동기 호출 없는 7허브(arc-raiders·calendar·codes·feed·lol·my·sts2) `nexa-image-system.js` defer. ARC 초기 JS raw -51%, 초기 총합 gz 추정 -49%.
- 겹침 5파일(arc-raiders·codes·lol·sts2·`tests/run_js_tests.py`)은 기준 커밋 대비 3-way 병합, 양쪽 변경 모두 유지.
- 검증: build --clean, check_build 오류 0·경고 0, JS 테스트 전체, prerender/perf 개별 테스트(PR 본문 참조). 실기기·브라우저 390/1280 렌더링은 미검증 — 배포 전 화면 확인 필요.
- 남은 일: 원신 i18n `hub.genshin.release` "버전 7.2 기준" vs 히어로 "Ver 7.3" 낡음(홈 카드도 같은 값), 스타레일 쿠폰 공용 데이터↔허브 불일치 후속, calendar/feed/MY 후속, NXS 블로킹 7허브·silver-palace 데이터 번들 지연 로딩은 별도 과제.

## 2026-12-18 통합 릴리스 #37

#37 통합 후보 11388b8에 #34·35, #39~53의 기능과 전용 테스트 반영. 같은 변경을 개별 PR로 재병합하지 마세요. 기준 source b1d2043. 배포 장애 시 #37 squash 커밋을 revert하고 source Actions와 운영 페이지를 재확인합니다. dist는 clean build로 생성합니다.

## 2026-12-18 게임 허브 점검

고정 통계는 기준 버전으로 표기. #34 통합 시 #33의 TFT 아이콘과 공식 패치 링크 유지. 게임사별 리소스 권한은 #22에서 별도 확인.

## 2026-12-18 · #32 LoL·TFT 핵심 아이템 이름 확인

`/lol/` 챔피언 카드와 `/tft/` 덱 행에서 아이템 아이콘을 누르면 상세 모달 없이 그 카드·행에만 핵심 아이템 전체 이름(`가고일 돌갑옷 ×2` 등)이 보입니다. 390×844·1280×800 전후 비교는 `docs/screenshots/task-024a` 참고.

## 2026-12-18 TFT

#32와 TFT 파일 통합 시 itemImages와 공식 패치 링크 유지. 집계 갱신 시 실제 표본 버전과 날짜를 함께 변경.

## 2026-12-18 · #20 홈 인라인 검색

검색 결과가 열린 1280·390 화면은 docs/screenshots/issue-20에서 확인합니다.

## 2026-12-18 · #25 모바일 첫 화면

ARC·포챔스 상단 정리 및 출처 수정. 390×844 / 1280×800 비교는 docs/screenshots/issue-25 참고.

> 최종 갱신 **2026-12-18 13:40 KST** · 운영 `https://goldmir-95.github.io/`
> 시작 순서: **[AGENTS.md](AGENTS.md) → 이 문서(`HANDOFF.md`) → [FILE_MAP.md](FILE_MAP.md)** → 게임 자료를 만질 때 [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md)

> 업무 024-A — LoL(`/lol/`)·TFT(`/tft/`) 목록에서 상세 모달을 열지 않고 핵심 아이템 이름을 확인합니다(이슈 #32, 브랜치 `fix/lol-tft-item-names-024a`, 기준 `source` `2119ff50270e` + 최신 `source` `b1d2043`(PR #33 공식 아이템 44종·과거 집계·Riot 공식 업데이트 링크) 병합·재검증, PR 검토 대기). LoL 카드의 핵심 아이템을 챔피언 선택 버튼 밖 형제 버튼(`.cp-item`)으로 분리하고, TFT 덱 행을 `div.deck`으로 바꿔 행 전체를 덮는 상세 버튼(`.deck-hit`)과 아이템 버튼(`.dk-item`)을 형제로 두었습니다. 아이콘을 클릭·탭·Enter/Space하면 그 카드·행에만 전체 이름이 보이고(중복 장착은 `아이템명 ×2`, 같은 첫 글자도 전체 이름으로 구분) 챔피언 선택·덱 상세 모달은 열리지 않습니다. 회귀 테스트 `run_lol_tft_item_names_024a` 추가(24종), 전후 캡처 `docs/screenshots/task-024a/` 16장, 첫 화면 노출 수 전후 동일(LoL 390 9/6·1280 12/12, TFT 390 4/3·1280 5/4). 검색창 onblur `closeComboSoon` 미정의 콘솔 오류도 함께 수정.

> 업무 023-A — 포챔스 형식별 안내·ARC 비교 키보드 동선 개선(이슈 #29, 브랜치 `fix/pokemon-arc-ux-023a`, 기준 `source` `c5e192f81bbe`, PR 검토 대기). `/pokemon/`: 행 안내를 실제 동작(상세·약점 갱신)에 맞추고 계산기 버튼 문구·aria 명확화, 싱글↔더블 전환 시 TOP 5 `aria-label`·표본 라벨(`싱글/더블 표본 팀`)·커뮤니티 영역(싱글 175팀 사용률 ↔ 더블 67팀 채용률 10종) 형식 일치, `떠오른 픽`·`타입 지형`에 `싱글 전용` 표기. `/arc-raiders/`: 행 상세 버튼(`wdetail`)과 `＋ 비교` 버튼(`cmpbtn`) 분리, 검색창 `Tab`→`Enter`/`Space`로 비교 추가·해제·포커스 유지·`aria-live` 알림, 검색 Enter 비추가 유지. 회귀 테스트 `run_pokemon_arc_ux_023a` 추가(23종), 전후 캡처 `docs/screenshots/task-023a/` 20장, 모바일 390×844 첫 화면 행 수 유지(포챔스 8/7·ARC 5/4 전후 동일).

> 업무 022-A — 코드 센터(`/codes/`)가 화면을 열 때마다 지금 시각으로 활성/만료 목록을 다시 나눕니다(이슈 #21, PR #28 검토 대기). 공용 `NEXA_CODES.splitCodes()` 를 추가해 기한이 지난 코드는 활성 목록에서 빠져 만료 탭에 한 번만 그려지고, 탭·칩·집계 수치가 실제 카드 수와 같아졌습니다. PR #28 리뷰(`PRR_kwDOWTwN6s8AAAABfbi61w`) 반영 — 게임 칩·★ 범위와 검색을 함께 쓸 때 `#active-count` 가 ‘검색 결과 N개’를 실제 카드 수로 표기합니다(카드 0장에 ‘1개’가 뜨던 결함). 전/후 캡처 `docs/screenshots/task-022a/`.

> 업무 020-A — LoL(`/lol/`)·TFT(`/tft/`) 첫 화면을 챔피언 이미지·핵심 정보 중심으로 개편했습니다(이슈 #24, PR 검토 대기). LoL 은 챔피언 선택 카드(초상화·이름·티어·핵심 아이템)로 1클릭 비교, TFT 는 덱 행을 등급→덱명→핵심 유닛→주요 아이템 순으로 재배치. 전/후 캡처 `docs/screenshots/task-020a/`, Data Dragon 16.24.1 192건 전수 로드 성공.

> 업무 019-A — 게임 자료 단일화(SSOT) 1차(PR #23 으로 `source` 병합 완료, `b02878a`): 실버 팰리스 허브의 인라인 자료 14종(103 KB)을 `data/game-data/silver-palace/*.json` 으로 옮기고 빌드가 번들을 만들게 했습니다(B-2 부분 해결). 화면·동작·저장 데이터는 전/후 실브라우저 대조에서 차이 0건.

> PR #18 추가 검수 — 피드 검색창 공백 삭제 문제 수정. 한 글자씩 입력하는 회귀 테스트를 추가했고 390px·1280px에서 검색어 입력, 새로고침 복원, 지우기를 확인했다.

---

## PR 검수 인수인계

작업 재개 시 [열린 PR](https://github.com/GoldMir-95/goldmir-95.github.io/pulls)과 [이슈](https://github.com/GoldMir-95/goldmir-95.github.io/issues)를 먼저 확인한다. 아래 상태표는 과거 기록이며 원격 HEAD와 다르면 원격을 기준으로 한다. 기준 커밋 fab1188에서 #11 병합을 확인했다. 숙제 기록은 #8, 쿠폰 집계는 #9, 화면 캡처 절차는 #10에서 추적한다. PR의 Actions 실행에서 home-pr-번호-SHA를 확인한다. 보관 기간은 7일이다.

## 0. 현재 작업 상태 보드 (멀티 디바이스 · AI 교대 기준)

| 항목 | 현재 상태 |
|---|---|
| **운영 저장소 URL** | `https://github.com/GoldMir-95/goldmir-95.github.io.git` (별칭 무관, `git remote -v`로 URL 확인) |
| **최신 운영 배포 (`source`)** | `2119ff50` (PR #31 병합 — 업무 023-A 포챔스·ARC, PR #28·#30 포함) |
| **롤백 아카이브 (`main`)** | `5ca217a` (직접 push 금지, 비상 롤백 전용) |
| **현재 작업 브랜치** | `fix/lol-tft-item-names-024a` (기준 `source` = `2119ff50`, **PR 검토 대기 — 미병합**) |
| **진행 중인 업무 번호** | 업무 024-A — LoL·TFT 목록에서 핵심 아이템 이름 확인(이슈 #32) |
| **마지막 완료 작업** | 12-18 업무 024-A: `/lol/` 카드 핵심 아이템을 `.cp-btn` 밖 형제 버튼 `.cp-item`으로, `/tft/` 덱 행을 `div.deck` + 형제 `.deck-hit`·`.dk-item`으로 분리 · 클릭·탭·Enter/Space로 선택한 카드/행에만 전체 이름(중복 `아이템명 ×2`, `가고일 돌갑옷 ×2`·`정의의 손길 ×2`) 표시 · `title` 비의존·버튼 중첩 0 · 이미지 차단 시에도 이름·선택·비교 정상 · `run_lol_tft_item_names_024a` 회귀(24종) · `closeComboSoon` 미정의 오류 수정 |
| **직전 완료 작업(병합됨)** | 12-18 업무 019-A: 실버 팰리스 자료 14종(103,054 B)을 `data/game-data/silver-palace/*.json`(SSOT)으로 이전, `scripts/game_data.py` 로더 + `build.py` 번들 생성, `check_build.py check_game_data`·`tests/verify_game_data_v1.py`·`run_game_data_v1` 회귀 추가. HTML -28.2%(367,750→266,305 B), 번들 99,465 B · 설계 [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md) |
| **미완료 작업** | ① 업무 024-A PR 검토·승인 후 `source` 병합·배포 ② 나머지 13종 자료 이전(B-2 2차 A/B)·가이드 문장 빌드 치환(2차 C) ③ 플랫폼 허브끼리 중복(`my`·`calendar`·`feed`) ④ 코드·일정 자동 수집(업무 012 설계만) |
| **다음 작업 우선순위** | 1) 업무 024-A PR 검토·승인 2) 2차 A(JSON 섬형 6종 이전) 3) 023-B 후속(확인 중+기한 경과 정책) |
| **미해결 오류 요약** | `B-2`(실버 팰리스만 해결, 13종 남음), `B-5`(허브 조작 코드 테스트 잔여 — 자료 검사는 해소), `B-6`(콘텐츠 신선도 수동) — `B-1`·`B-15`·`B-16`·`B-17`·`B-18`·`B-19`는 해결. 전체는 [BUGS.md](BUGS.md) |
| **최신 검증 결과** | 024-A 브랜치(기준 `source` `2119ff50270e`): `build.py --clean` · `check_build.py` **오류 0/경고 0**(콘텐츠 114·HTML 135) · `run_js_tests.py -W error` **24종 통과**(`run_lol_tft_item_names_024a` 신규) · `verify_codes_b19.py` · `verify_codes_issue21.py` · `verify_images.py` **0/0** · `verify_game_data_v1.py` 통과 · Playwright Chromium 390×844/1280×800 110/110(마우스·키보드·터치, 이미지 차단, 가로 넘침 0px, 페이지 콘솔 오류 0 — 외부 giscus 404 2건은 전후 동일) · 첫 화면 노출 수 전후 동일(LoL 390 9/6·1280 12/12, TFT 390 4/3·1280 5/4) · 캡처 `docs/screenshots/task-024a/` 16장 |
| **관련 PR** | 병합 완료: PR #1~#5, #11, #13~#19(`b7e1ef4`) · #23(`b02878a`) · #26·#27(`c5e192f8`) · #28·#30(`52f2234`) · #31(`2119ff5`) · 검토 대기: **PR (업무 024-A, `fix/lol-tft-item-names-024a`)** |
| **다른 AI 주의사항** | `dist/`·`main` 직접 수정 금지 · `.github/workflows/*` 임의 변경 금지 · Pickle 정각 자동화 `paused: true` 유지 · **WIP 상태 `source` 병합·운영 배포 절대 금지** · **게임 자료는 `data/game-data/<slug>/*.json` 만 고치고 허브 HTML 에 값을 다시 적지 말 것(빌드가 오류로 잡음)** — 허브 추가/수정 시 [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md) · Pickle 담당 이미지 시스템(`nexa-image-system.*`·`data/image-registry.json`) 및 카드 디자인 임의 변경 금지 · `HANDOFF.md`·`CHANGELOG.md`·`dist/**`가 겹치는 PR은 최신 `source`를 병합한 뒤 `build.py --clean` 재빌드로만 정리(수동 `dist` 병합 금지) · `lol-data.new.json`은 이번 릴리스에서 제외 · **브라우저 검증 환경**: 이 워크스페이스 Chromium은 `libnspr4` 등 시스템 라이브러리가 없어 그대로는 실행되지 않는다. Debian trixie `.deb`를 풀어 둔 `/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`를 `LD_LIBRARY_PATH`에 넣으면 Playwright가 뜬다(검증 스크립트 `/workspace/.qa-b19/browser_check.py`). |

---

## 1. 멀티 디바이스 · AI 교대 작업 재개 절차

PC·모바일·다른 AI(Gemini / Pickle / ChatGPT) 간 전환 시 특정 기기 경로나 원격 별칭에 의존하지 않고 **GitHub + `HANDOFF.md`**를 단일 기준으로 이어받습니다.

### 표준 작업 재개 지시문 (복붙용)
> `https://github.com/GoldMir-95/goldmir-95.github.io.git` 기준으로 원격 URL과 열린 PR·최신 브랜치를 먼저 확인하고, `AGENTS.md`와 `HANDOFF.md`를 기준으로 진행 중이던 작업을 이어서 진행해줘.

### AI가 재개 지시를 받았을 때 실행할 순서
1. **저장소·현황 확인**: `git remote -v`로 운영 URL 확인 + 열린 PR(`gh pr list --state open`) 및 원격 브랜치(`git ls-remote --heads "$REPO_URL"`) 조회.
2. **문서 우선 확인**: `AGENTS.md` → `HANDOFF.md`(이 문서) → `FILE_MAP.md` 순서로 열어 현재 업무·브랜치·담당 파일만 파악(전체 소스 반복 탐색 금지).
3. **브랜치 동기화**: 미완료 작업 브랜치가 있으면 해당 브랜치로 `fetch`/`checkout`, 새 업무이면 최신 `source`에서 작업 브랜치 생성.
4. **중단·기기 이동 시 WIP 저장 규칙**:
   - 작업 도중 멈춰야 하면 현재 작업 브랜치(또는 `wip/<목적>`)에 `WIP: <진행 상태>` 커밋을 만들어 원격에 Push하고 `HANDOFF.md` 상태 보드를 갱신한다.
   - 시크릿·개인정보·임시 스크립트는 절대 커밋하지 않는다.
   - **WIP 상태 브랜치는 `source` 병합 및 운영 배포를 절대 금지한다.**
5. **작업 완료 시 검증·인수인계**: 필수 명령 3종 실행 → `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md` 갱신 → `source` 대상 PR 생성(승인 전 자동 병합 금지).

---

## 2. 완료된 작업 (최근 순)

| 시점 | 내용 | 커밋 / PR |
|---|---|---|
| 12-18 11:20 | **업무 019-A: 게임 자료 단일화(SSOT) 1차**: 실버 팰리스 인라인 자료 14종(103,054 B)을 `data/game-data/silver-palace/*.json` 으로 이전, `scripts/game_data.py` 로더·`build.py` 번들 생성, `check_build.py check_game_data`(번들 최신성·허브 하드코딩·문장 숫자) + `tests/verify_game_data_v1.py` + `run_game_data_v1` 추가. HTML -28.2%(367,750→266,305 B, gzip -32.3%)·번들 99,465 B. `check_build.py` 0/0 · JS 22종 · 실브라우저 전/후 대조 차이 0건 | `feat/unified-game-data-v1` (PR 검토 대기) |
| 12-18 10:05 | **업무 018-B: 전체 게임 이미지 시스템 확대 및 게임 카드 UX 고도화**: `data-cover-slot`을 전체 게임 카드 18·도구 카드 17·빠른 도구 9·관심 게임 설정 12·검색 결과·내 게임 카드까지 확대(홈 1언어 64슬롯), `NXS v1.1.0`(`hueOf` CSS 변수 해석·`coverFail`·`sweepCovers`·`.cover-fallback` 대체 타일), ★ 44×44px·게임명 `aria-label`·`:focus-visible` 게임 색 링·제목 2줄 클램프·모바일 상태 칩 정렬·도구 카드 커버 썸네일. `build.py --clean`/`check_build.py` 0/0/`run_js_tests.py` 20종/`verify_codes_b19.py`/`verify_images.py` 통과, Playwright 12로드 + 커버 강제 실패 64/64 + 허브 14종·랜딩 7종 통과 | `feat/game-visual-upgrade-v2` (PR 검토 대기) |
| 12-17 14:50 | **업무 015 통합 릴리스**: PR #6(`f6f0a2c`)·PR #7(`8c0c77b`)·PR #12(`fac2625`)를 `source` `fab1188` 기준 통합 브랜치에 순차 `--no-ff` 병합, `lol-data.new.json` 변경 제외, 문서 양쪽 보존, `dist` 전체 재빌드 · `build.py --clean`/`check_build.py`(오류 0·경고 0)/`run_js_tests.py`(20종)/`verify_codes_b19.py` 통과, 6화면 실브라우저 확인 | `release/integrate-pr-6-7-12-20261217` (통합 PR) |
| 12-17 12:00 | **PR #6 추가 리뷰 반영**: 최신 `source`(`fab1188`) 병합(양쪽 기록 보존, dist 재빌드) · `summarize()` 3번째 인자 게임 범위 · 코드 센터 KPI/요약/`#rail-soon`을 선택 게임으로 재그림 · MY 요약 임박 수 범위·전체 참고치 병기 · `visibilitychange`/`focus`/`pageshow`에서 저장값 변화 없이 현재 시각 재집계 · 회귀 테스트 확장(전체 2 → A 선택 1 → 사용 0 → 취소 1 → 만료 후 탭 복귀 0) | `fix/content-freshness-20261217` (PR #6) |
| 12-17 11:14 | **B-19 PR #6 리뷰 반영**: `summarize()` urgent/soon을 `official_active`·미사용·기한 내 코드만으로 한정, 코드 센터 KPI/마감 임박·MY 임박 배지 정합, `tests/verify_codes_b19.py` 추가(사용/취소·7일/2일 경계·만료 전후·상태 제외) | `fix/content-freshness-20261217` (PR #6) |
| 12-17 10:55 | **업무 010-B·010-C·014 (PR #6·#7 임시 통합 검증 + V3 최종 UX + 베타 8종 시나리오 점검)**: 임시 worktree 통합 검증(코드 충돌 0건, 실시간 만료·임박 배지 불일치 `B-19` 기록), 모바일 길이 `18,859→7,033px`(-62.7%) 최적화(2열 카드·접기/더보기, SEO DOM 보존), 재방문자 `#popular` 중복 제거·빈 섹션 숨김, 실제 기능 카드, 제거 Undo 토스트, 맨 위로 버튼, 검색 placeholder 보정, 회귀 테스트(#20) 추가, 8종 시나리오 점검(`B-18` `today.js` v2 숙제 미차감 발견) | `feat/home-experience-v2` (PR #7 대기) |
| 12-17 10:20 | **업무 010-A 메인 홈 디자인 고도화 V3 (`feat/home-experience-v2`, PR #7 추가 커밋)**: PC 첫 게임 이미지 `609→381px`·모바일 `613→314px`, 신규/재방문 동적 순서, 한 줄→확장 온보딩, 헤더·Today SVG 아이콘 통합, 언어 드롭다운 메뉴, 모바일 NEXA 브랜드 유지·중복 검색 정리, 타이포그래피·대비 상향, 오늘의 NEXA 미확인(`reported`/`verify`) 코드 제외(공식 확인 20건), `html background-color` 스크롤 배경 수정 | `c0348aa` (PR #7) |
| 12-17 10:06 | **업무 011-B 리딤 코드 신뢰성 개선**: 5단계 상태(`official_active`·`user_reported_success`·`unverified`·`verifying_expiry`·`expired`) 공통 판정 `classifyCodeStatus`·`getEligibleCodes`·`getCodesByStatus`·`summarize().eligible` 추가, 코드 센터·MY 기본 미사용 수를 공식 확인 기준으로 변경·상태 배지/분리 목록·하드코딩 개수 제거·조건부 안내 문구 | `fix/content-freshness-20261217` (PR #6) |
| 12-17 10:05 | **업무 011-A 추가 검증**: 빌드 220파일 확인(383=오집계), 피드 항목별 확인 시각 복원, 명조 4.0 공식 영문 공지(UTC+8→KST) 교차 확인, 코드 37개 상태 분류(공식 20·성공제보 1·미검증 10·확인중 6·만료 0)·홈/MY 집계 이슈 `B-17` | `fix/content-freshness-20261217` (PR #6) |
| 12-17 09:40 | **업무 010 메인 홈 경험 v2 (`feat/home-experience-v2`)**: 강제 온보딩 모달 제거, `오늘의 NEXA` 만료 임박·진행 중 이벤트·미확인 구분, `/en/`·`/zh-hant/` `KR` 사전 안내, 다크/라이트 테마 전환 + 회귀 테스트(#19) | `244ea9a` (PR #7) |
| 12-17 09:20 | **업무 011 콘텐츠 최신성 전수 점검 + 검증분만 갱신**: 원신 7.3 코드 3종 추가(34→37), 스타레일 코드 만료 12-18 00:59 정정, 명조 4.0 점검 시각 오류(05:00~12:00) 수정, TFT 19.2·메이플 1.2.422 완료 반영, 피드 16건·일정 23건 정합화, [reports/content-freshness-2026-12-17.md](reports/content-freshness-2026-12-17.md) | `fix/content-freshness-20261217` (PR #6) |
| 12-17 09:05 | **PR #5 병합 및 운영 자동 배포 완료 (`fix/hub-scroll-restoration`)**: `B-15` 6개 독립 허브 스크롤 복원 수정 배포. Run `49939338860` 3-job 성공, 라이브 6개 허브 HTTP 200·MD5 6/6 일치 | `1472421` (PR #5) |
| 12-16 18:10 | **업무 008-B `B-15` 6개 독립 허브 스크롤 복원 수정 + 회귀 테스트(#18 & 실브라우저)**: `lol`·`pokemon`·`maplestory`·`arc-raiders`·`tft`·`sts2` `scrollRestoration="manual"`/`resetTop` 제거 및 `skipHash` 적용, 360·390·1280px 실브라우저 + JS 18종 검증 통과 | `73170bd` (PR #5) |
| 12-16 18:04 | **PR #4 병합 및 배포 완료 (`docs/ai-workflow-optimization`)**: `FILE_MAP.md` 신설·멀티 디바이스 인수인계·문서 효율화·6개 허브 점검(`B-15`) 기록. Run `49759580255` 3-job 성공 | `9c0563e` (PR #4) |
| 12-16 17:51 | **업무 005 PR #3 운영 자동 배포 완료**: 모바일 요약 칩·다국어 즐겨찾기/`Today on NEXA`·`/my/`·`/codes/`·`/calendar/` 초기 스크롤·`/lol/` CDN 대체 UI + 회귀 테스트(#17). Run `49757267029` 3-job 성공 | `a8a0d1f` (PR #3) |
| 12-16 17:44 | **업무 006 [1] Setup Script 개선**: 프로젝트 전용 `env-setup.sh` 원격 URL 검증·누락 시 `exit 1`·`python3 -m pip`·`quickjs` import 검증·2회 반복 및 오류 격리 테스트 통과 | VM 프로젝트 설정(저장소 외) |
| 12-16 17:03 | **업무 004 PR #2 병합·운영 자동 배포 완료**: 공통 JS 테스트 6종(10→16종) + `check_today_stats`. Run `49749372662` 3-job 성공 | `6ebf5ce` (PR #2) |
| 12-16 16:28 | **GitHub Actions 첫 운영 자동 배포 완료**: PR #1 merge, Run `49743905846` 3-job 성공 | `010eed5` (PR #1) |
| 12-16 13:46 | AI 공동 개발·인수인계 문서 9종 구축 | `c05d305` |
| 12-16 13:24 | **2차 점검 P1 9건** 통합 배포 | `47149d8` |

---

## 3. 사용자 수동 설정 필요 (GitHub UI · 환경)

| # | 할 일 | 상태·위치 | 비고 |
|---|---|---|---|
| 1 | **Pages Source = `GitHub Actions` / 기본 브랜치 = `source` / `github-pages` `source` 허용** | ✅ **완료** | 정상 자동 배포 운영 중 (`1472421`) |
| 2 | **신규 Remote 대화방 Setup Script 자동 실행 1회 검증** | ⬜ 대기 — 새 Remote 대화방에서 `/home/antigravity/env-setup.exit` (`0`) 및 `import quickjs` 확인 | 현재 세션 2회 반복·오류 격리만 검증됨 |
| 3 | **(선택) Remote 내장 브라우저 직접 운영 검수용 허용** | ⬜ 선택 — `goldmir-95.github.io`에 대해 `execute_url` 허용 시 가능 | 미허용 시 터미널 `curl` MD5 대조 + 로컬 `dist/` 브라우저 검수 병행 |
| 4 | **(향후 선택) Actions Node.js 20 경고 해소** | ⬜ 비차단(경고만) — `.github/workflows/deploy-pages.yml` 액션 버전 업그레이드 시 | 현재 Node 24 강제 실행으로 정상 동작 |

---

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
| 1 | **허브 자료 이전 2차(로드맵 #10 잔여)** | 실버 팰리스 1종 완료(`B-2`). JSON 섬형 6종(lol·tft·pokemon·sts2·maplestory·arc-raiders) → 인라인 상수형 3종(genshin·starrail·wuwa) → 가이드 문장 치환 → 플랫폼 허브 통합. [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md) 6장 |
| 2 | **`scripts/build.py` 점진적 모듈화** | `EXTRA_APPS`→`apps.json` 이관 및 `scripts/builder/` 분리(`dist/` 바이트 동등성 게이트 유지) |
| 3 | **게임 허브 다국어(#20)** | 허브 14종이 한국어 단일. 홈에서 `KR` 사전 안내 추가 완료, 다음 단계로 1개(`silver-palace`)부터 `/{lang}/` 실험 권장 |
| 4 | **ICS/알림(#13·#12) · 뽑기/천장 계산기(#14) · `/feed/` 관심 게임 분리(`B-1`)** | 기존 캘린더·공유 패턴 재사용 |
| 5 | 장기 백로그 | 행동 분석 sink(#11), 가격 비교(#17), PWA(#18), 계정(#19), 실시간 인기(#21) — [ROADMAP.md](ROADMAP.md) |

---

## 5. 빌드 · 테스트 기준 결과 (`1472421` · `feat/home-experience-v2`)

```bash
python3 scripts/build.py --clean         # dist/ 220파일 · build id 3c066ed175 · 결정적 빌드
python3 scripts/check_build.py           # 콘텐츠 114 · HTML 135 · 오류 0 · 경고 0
python3 -W error tests/run_js_tests.py   # 20종 전부 통과
```

- **환경**: Python 3.12 · `quickjs` 1.19.4 (`tests/requirements-dev.txt`).
- **브라우저 점검**: 업무 010(360·390·768·1280·1920px × `/ko/`·`/en/`·`/zh-hant/`, 다크/라이트 모드, 첫 방문·재방문·온보딩 저장/재실행/Escape, `/` 키보드 단축키, 성능 측정) 및 `tests/test_hub_scroll_browser.py` 통과.

---

## 6. 빠른 명령어 (리모트 별칭·로컬 경로 무의존)

> 상세 배포·롤백·AI 공동 개발 규칙은 단일 기준 문서인 **[AGENTS.md](AGENTS.md) 4장**을 따릅니다.

```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git   # git remote -v 로 URL 확인
git fetch "$REPO_URL" source && git checkout -b <type>/<name> FETCH_HEAD
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 -W error tests/run_js_tests.py
git add -A && git commit -m "<type>: <요약>"
git push "$REPO_URL" HEAD:<type>/<name>   # 작업 브랜치 push → CI build-and-test 실행
```
