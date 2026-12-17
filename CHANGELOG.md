# CHANGELOG — NEXA 릴리스 이력

`main` 브랜치 커밋 기준(총 108커밋, 2026-12-16 13:24 현재). 배포 커밋(`deploy-root` → `root-pages/main`)은
`배포: …` 메시지를 따로 갖습니다. 형식은 날짜 · 시각(KST) · 커밋 · 내용.

---

## 2026-12-17

### 14:35 — 업무 014-B: 홈·MY 숙제 동기화 최종 안정화 (PR #7 추가 커밋 · 대기)
- `site/static/js/today.js`: 구형(v1) `dailyKey`/`weeklyKey` 판정도 MY `loadTasks()+rollPeriods()`와 동일하게 게임별 서버 초기화 시각(`resetHourForGame`: 아시아 05:00·유럽 12:00·아메리카 18:00·LoL/TFT 00:00·미등록 05:00 KST)으로 통일, `localStorage` 원본 무변경 보장.
- `tests/run_js_tests.py`: 아시아 실버 팰리스 기준 월요일 `2026-12-21 04:30`(차감 `5`) vs `05:00 KST`(초기화 `7`) 고정 시각·저장값 보존·MY 이관 일치·지역별 시각 회귀 테스트 추가.
- 통합·실브라우저 검증: PR #6(`7c2a144`) 임시 worktree 통합(소스 충돌 0, 문서만 병합, `dist` 재빌드) 후 MY 방문 전후 일치(`5=2/7=5`, `7=0/7=7`), 새로고침·2탭·관심 게임 변경, 동일 게임 필터(`★ 내 즐겨찾기`) 쿠폰 사용/취소 및 만료 전후 일치 확인.

### 20:15 — B-18/B-19 홈 측 수정 및 `source`(PR #11) 병합 (PR #7 추가 커밋 · 대기)
- `today.js` v2 숙제(`dayKeys`/`weekKeys`)·v1 호환, 현재 시각 기준 코드 재판정, `build.py` 만료 원문·`official` 엄격화, `check_build.py` 5요소 행 검증, `run_today` 회귀 확장. `source` `fab1188` 병합(충돌 0), `dist` 는 재빌드로만 갱신.

### 10:55 — 업무 010-C V3 최종 UX 개선 및 회귀 테스트(#20) 추가 (브랜치 `feat/home-experience-v2`, PR #7 추가 커밋 · 대기)
- **모바일 전체 페이지 길이 최적화 (`18,859→7,033px`, -62.7%)** (`scripts/build.py`, `site/static/css/style.css`, `site/static/js/hub.js`, `site/static/js/genre.js`): `#games` 모바일 2열 컴팩트 그리드 전환 및 `#games`·`#tools`·`#guides`·`#roadmap` 점진적 펼치기(`data-fold-wrap`/`data-fold-toggle`, SEO HTML·장르 필터 연동 100% 보존). PC 전체 길이도 `8,550→7,147px`(-16.4%) 정리.
- **재방문자 개인화 중복 제거** (`site/static/js/hub.js`): `내 게임`에 등록된 게임은 `다른 게임 탐색`(#popular)에서 즉시 숨김, 추천 게임 8종 모두 등록 시 빈 섹션 자동 숨김(`#games` 전체 목록은 항상 유지).
- **추천 게임 카드 실제 기능 표기** (`scripts/build.py`, `data/i18n.json`): 반복되던 `오픈월드 · RPG` 등 장르 문구 대신 8개 추천 게임 각각의 실제 제공 기능(예: LoL `증강 비교 · 챔피언 티어`, 원신 `리딤 코드 · 캐릭터 도감`, 실버 팰리스 `캐릭터 도감 · 공략 가이드`, TFT `아이템 조합 · 메타 덱`)을 3개 언어로 표기.
- **모바일 세부 사용성** (`site/templates/base.html`, `app.js`, `hub.js`, `style.css`, `data/i18n.json`): 즐겨찾기 `★`·제거 `×` `stopPropagation` 및 `40px`/`36px` 터치 영역, 내 게임 제거·비우기 시 6초 복구 Undo 토스트(`[data-fav-undo-toast]`), 검색창 예시 문구 390px 3언어 잘림 해소, 하단 스크롤 상단 복귀 버튼(`[data-back-top]`), `:focus-visible` 포커스 링 강화.
- **검증 및 병행 점검**: `check_build.py` 오류 0·경고 0, `run_js_tests.py` 20종 통과, Playwright 5해상도×3언어 overflow 0px. 별도 임시 worktree에서 Pickle PR #6 통합 시뮬레이션(업무 010-B) 및 일반 사용자 8종 시나리오 점검(업무 014) 완료(`BUGS.md` `B-18`·`B-19` 기록).

### 10:20 — 업무 010-A 메인 홈 디자인 고도화 V3 (`c0348aa`, PR #7)
- **PC·모바일 첫 화면 이미지 우선 재구성** (`scripts/build.py`, `site/static/css/style.css`): 히어로 우측 긴 패널 제거 및 가로형 `추천 게임 도구` 스트립(인기 순위 숫자 제거)으로 재설계, 배경 그리드 제거, 불필요한 여백·중복 소개 제거 → 첫 게임 이미지 시작 위치 **PC 1280×800 `609→381px`**, **모바일 390×844 `613→314px`**.
- **모바일 간소화·브랜드 유지·언어 드롭다운** (`base.html`, `nexa-chrome.css`, `chrome.js`, `app.js`): 3언어 동시 노출→언어 선택 드롭다운(`[data-nx-lang]`)으로 전환, 모바일 `NEXA` 브랜드 텍스트 유지, 홈 첫 화면 중복 검색 버튼 및 모바일 키보드 단축키 힌트 숨김.
- **신규 vs 재방문 동적 흐름 & 2단계 온보딩** (`hub.js`, `onboarding.js`, `build.py`): 신규 방문자는 `검색 → 한 줄 안내([설정하기]) → 추천 게임 허브 → 오늘의 NEXA → 추천 게임 도구`, 재방문자는 `검색 → 내 게임(커버 카드) · 최근 방문 → 개인화 오늘의 NEXA → 다른 게임 탐색` 순서 자동 전환.
- **타이포그래피·SVG 아이콘·카드·데이터 신뢰성** (`style.css`, `build.py`, `data/i18n.json`): PC H1 `35.2px` / 모바일 H1 `25px` / 카드 제목 `16px` / 모바일 검색 `16px` 상향, 헤더·Today·검색·즐겨찾기(36~38px 터치 영역) 시스템 이모지→일관된 SVG 아이콘 교체, `today_stats`에서 미확인(`reported`/`verify`) 코드 제외(공식 확인 20건만 집계), 긴 스크롤 `html background-color` 보정.
- **검증**: `check_build.py` 오류 0·경고 0, `run_js_tests.py` 19종(V3 회귀 포함) 통과, Playwright 5해상도×3언어×다크/라이트×신규/재방문 overflow 0px 및 V3 스크린샷 8종 확인.

### 09:40 — 업무 010 메인 홈 경험 v2 개선 및 회귀 테스트(#19) 추가 (`244ea9a`, PR #7)
- `site/static/js/onboarding.js` · `scripts/build.py`: 첫 방문 강제 모달 제거 → 메인 화면 내부 비차단형 인라인 관심 게임 선택 영역(`role="region"`)으로 전환(건너뛰기·닫기·Escape·재실행 시 기존 즐겨찾기 사전 선택, 기존 `nexa:onboarded:v1`·`nexa:favs:v1` 호환 유지).
- `site/static/css/style.css` · `scripts/build.py`: 히어로 좌측 컬럼에 컴팩트 `오늘의 NEXA` 통합 및 여백 최적화로 **PC 1280×800 첫 화면에서 주요 게임 4종 표지 이미지·게임명 노출**, 모바일 360·390px 헤더 유틸리티 정리(`overflow 0px`). 인기 순위 오해 문구를 정직한 추천 표현(`추천 게임 허브`)으로 교정.
- `site/static/js/hub.js`: 신규 방문자 빈 즐겨찾기 박스 자동 숨김, 재방문자 즐겨찾기·최근 방문 우선 노출.
- `site/static/js/today.js` · `scripts/build.py` · `scripts/check_build.py`: 실제 확인 데이터 기반 7일 내 만료 임박 코드·진행 중 이벤트 보조 배지 추가 및 `0건`(`zero`) vs 미확인(`missing`, `—`) 상태 명시 구분(원본 게임·일정·코드 데이터 무변경).
- `data/i18n.json` · `site/templates/base.html` · `site/static/js/app.js`: `/en/`·`/zh-hant/`에서 한국어 전용 도구·허브 링크에 사전 `KR` 배지·안내 표시(다국어 지원 `ananta` 제외), 상단 헤더 다크/라이트 테마 전환 버튼(`nexa:theme:v1`) 및 라이트 모드 스타일 추가.
- `tests/run_js_tests.py`: 비차단 온보딩 테스트 갱신 및 `run_home_v2_regressions`(#19) 추가(총 19종 통과). Playwright 5해상도(360·390·768·1280·1920px) × 3언어 × 다크/라이트 모드 검증 통과.

### 09:05 — PR #5 병합 및 운영 자동 배포 완료 (`1472421`, 커밋 `73170bd`)
- `1472421`: PR #5(`fix/hub-scroll-restoration` → `source`) 정상 병합 및 Run `49939338860` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. 라이브 6개 허브(`/lol/`, `/pokemon/`, `/maplestory/`, `/arc-raiders/`, `/tft/`, `/sts2/`) HTTP 200 및 `dist/` MD5 6/6 일치 확인.

## 2026-12-16

### 18:10 — 6개 독립 게임 허브 뒤로가기·새로고침 스크롤 복원 수정(`B-15`) 및 회귀 검증 추가 (`73170bd`, PR #5)
- `site/extra/{lol,pokemon,maplestory,arc-raiders,tft,sts2}/index.html`: `history.scrollRestoration='manual'` 및 `resetTop()`(`window.scrollTo(0, 0)`) 제거, 초기 빈 해시 진입 시 기본 `#tab-*` 강제 기록 제거(`skipHash`/`keepHash`), `hashchange` 빈 해시 복귀 지원. 디자인·데이터·기존 기능(`lol/#champ=` 모달 등) 무변경.
- `tests/run_js_tests.py`: `run_hub_scroll_restoration`(#18) 추가(총 18종 통과, 6개 허브 실제 `setTab` 동작 QuickJS 검증).
- `tests/test_hub_scroll_browser.py`: Playwright Chromium 360·390·1280px × 6개 허브 실브라우저 회귀 테스트(최초 진입·뒤로/앞으로가기·탭 전환·새로고침·해시 직접 진입·`localStorage` 보존) 추가 및 통과.

### 18:04 — PR #4 병합 및 자동 배포 완료 (`9c0563e`, 커밋 `3a14490`)
- `9c0563e`: PR #4(`docs/ai-workflow-optimization` → `source`) 정상 병합 및 Run `49759580255` 3-job 성공.

### 17:55 — 멀티 디바이스 인수인계·AI 문서 효율화 및 6개 허브 스크롤 점검 기록 (`3a14490`, PR #4)
- `FILE_MAP.md` 신설: 기능별 담당 파일·핵심 함수·데이터·연관 기능·필수 테스트·주의사항 매핑.
- `HANDOFF.md`·`AGENTS.md`·`README.md`·`ARCHITECTURE.md`: 현재 작업 상태 보드, 멀티 디바이스·AI 교대 재개 절차 및 WIP 규칙 추가, 로컬 경로·원격 별칭 의존성 제거 및 중복 문구 단일화.
- `README_KR.md`: 삭제 없이 상단에 최신 기준 문서(`AGENTS.md`·`HANDOFF.md`·`FILE_MAP.md`·`README.md`) 안내 배너 추가.
- `BUGS.md`(`B-15`): 업무 008-A 6개 독립 허브(`lol`, `pokemon`, `maplestory`, `arc-raiders`, `tft`, `sts2`) 390·1280px Playwright 스크롤 점검 결과 기록(운영 코드 무변경, `dist/` 무변경).

### 17:51 — PR #3 병합 및 운영 자동 배포 완료 (`a8a0d1f`, 커밋 `3a36979`)
- `3a36979`: 병합 전 게이트에서 발견된 `/my/`·`/codes/`·`/calendar/` 뒤로가기 스크롤 복원 방해(`scrollRestoration="manual"`·`resetTopForTabHash`) 제거 및 회귀 테스트 보강.
- `a8a0d1f`: PR #3(`fix/mobile-global-ux` → `source`) 정상 병합 및 Run `49757267029` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. 운영 12경로 HTTP 200 및 `dist/` MD5 12/12 일치 확인.

### 17:15 — 모바일·글로벌 UX 4종 개선 및 회귀 테스트(#17) 추가 (`135df35` → `3a36979`, PR #3)
- `site/static/css/nexa-chrome.css`: `≤520px` `.nx-strip-art li` `font-size: 0` 제거로 `/codes/`·`/calendar/`·`/my/` 등 모바일 요약 칩의 게임명·일정명 복원 + `.nx-tab` `scroll-margin-top` 추가.
- `site/static/css/style.css` · `site/static/js/hub.js`: `/en/` `Today on NEXA` 라벨 줄바꿈 허용(잘림 해소) + 즐겨찾기/최근 방문 칩을 현재 페이지 언어(ko/en/zh-Hant) 이름·링크로 표시(`localStorage` 데이터 호환·유지).
- `site/extra/{my,codes,calendar}/index.html`: 초기 진입 시 기본 탭의 해시 강제 스크롤 제거(`skipHash` + `/my/` `hashchange`), 고정 서브헤더 아래 `h1` 가림 해소 및 브라우저 기본 뒤로가기 스크롤 복원(`scrollRestoration=auto`) 유지.
- `site/extra/lol/index.html`: 외부 CDN 이미지 로딩 실패 시 테마 일치 모노그램 배지(`.lol-img-fb`) 대체 UI 적용(정상 환경은 기존 이미지 유지).
- `tests/run_js_tests.py`: `run_ux_regressions`(#17) 추가(총 17종 통과, `scrollRestoration="manual"` 회귀 방지 포함). 360·390·768·1280·1920px 및 다크/라이트 모드·뒤로가기 스크롤 복원 검증 완료. `dist/` 재빌드(`005d2916fd`).

### 17:03 — PR #2 병합 및 Gemini 최초 운영 자동 배포 완료 (`6ebf5ce`)
- `6ebf5ce` PR #2(`feat/core-regression-tests` → `source`) 정상 병합 및 Run `49749372662` 3-job 성공. 운영 8개 페이지 HTTP 200 및 `dist/` MD5 8/8 일치 확인.

### 16:55 — 공통 JS 회귀 테스트 확대(10→16종) 및 `today_stats` 빌드 게이트 추가 (`a1e3b47`)
- `tests/run_js_tests.py`: 기존 10종 유지 + 공통 JS 6종(`nexa-sync`, `nexa-shared-data`, `today`, `onboarding`, `hub-tools`, `app`) 자동 회귀 테스트 추가(총 16종, `-W error` 통과, 오류 주입 6/6 감지).
- `scripts/check_build.py`: `validate_today_payload`·`check_today_stats` 추가 — `today_stats` 원본 블록 파싱 실패·필수 데이터 누락·초기값 `"—"` 누락 감지(정상 0건 `[]`은 허용, 오류 주입 9/9 감지).
- 운영 서비스 코드·데이터·`dist/`·`.github/workflows/` 무변경(`dist/` 220파일 SHA-256 동일).
- `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md`(B-5·B-13·B-14) 갱신.

### 16:28 — GitHub Actions 첫 운영 자동 배포 완료 (`010eed5`)
- `010eed5` PR #1(`ci/github-actions-pages` → `source`) 병합 및 Run `49743905846` 3-job(`build-and-test` → `prepare-pages` → `deploy`) 성공. `.nojekyll` 포함 확인, Node.js 20 deprecation 경고(비차단) 기록.

### 15:10 — GitHub Actions 5대 안전성 검토·워크플로 보완 (작업 브랜치 `ci/github-actions-pages`, 미배포·`source` merge 전)

- `.github/workflows/deploy-pages.yml` 보완 — **3-job 최소 권한 구조**: `build-and-test`(contents: read) → `prepare-pages`(pages: read, `configure-pages@v5` `enablement: false`, `upload-pages-artifact@v3`) → `deploy`(pages: write, id-token: write, `environment: github-pages`, `deploy-pages@v4`). `build-and-test`는 `upload-artifact@v4`(`include-hidden-files: true`)로 `dist` 전달.
- 동시성: 최상위 `concurrency: pages` 제거 → `build-and-test` `ci-${{ github.workflow }}-${{ github.ref }}`(`cancel-in-progress: ${{ github.ref != 'refs/heads/source' }}`), `prepare-pages`·`deploy` `pages-deploy`(`cancel-in-progress: false`).
- 문서: `AGENTS.md`(1·4장 — 현재 전환 상태·워크플로 권한표·동시성·리모트 URL 기반 공동 개발 규칙·롤백), `HANDOFF.md`, `BUGS.md`(B-13·B-11), `README.md`(3장) 갱신.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/action.md` 4~5단계를 `source` 전용 push + Actions 성공 확인으로 사전 정비(**`paused: true` 유지**).
- **실측 발견**: 사용자가 Pages Source=GitHub Actions · Default branch=source 전환 완료(14:55 KST). 라이브 `5ca217a` 정상(HTTP 200, md5 일치). 단 `github-pages` environment 배포 허용 브랜치가 `main` 하나뿐 → **`source` 추가 필요**(사용자 설정).
- **`source`·`main`·운영 사이트 무변경.**

### 14:50 — GitHub Actions 자동 빌드·배포 워크플로 추가 (작업 브랜치 `ci/github-actions-pages`, 미배포)
- `.github/workflows/deploy-pages.yml` 신규 — `push`(`source`, `ci/**`, `feat/**`, `fix/**`, `docs/**`), `pull_request`(`source`), `workflow_dispatch`
  - `build-and-test`: checkout@v4 → setup-python@v5(3.12, pip cache) → `pip install -r tests/requirements-dev.txt`(quickjs) → `build.py --clean` → `check_build.py` → `run_js_tests.py` → 필수 산출물 확인
  - `deploy`(source push/`workflow_dispatch` only): configure-pages@v5 → upload-pages-artifact@v3(`path: dist`) → deploy-pages@v4 (`environment: github-pages`)
  - `permissions: contents: read` 기본, `deploy` job만 `pages: write`·`id-token: write`, `concurrency: pages`·`cancel-in-progress: false`
- 문서: `AGENTS.md`(1·4·8장), `HANDOFF.md`, `BUGS.md`(B-13), `README.md`(3장) — source 동기화·작업 단위 push·롤백(`5ca217a`)·정각 자동화 충돌·사용자 수동 설정 안내
- **`source`·`main`·운영 사이트 무변경** (라이브 `5ca217a`). Pages Source를 `GitHub Actions`로 바꾸는 것은 사용자 수동 설정.

### 13:24 — 2차 점검 P1 9건 통합 (현재 라이브)
- `47149d8` **feat: P1 9건 통합 — 데이터 정합성·실시간 동기화(#01~#05), 메인·네비·온보딩·검색 정확도(#06~#09)**
  - 신규 파일: `site/static/js/nexa-shared-data.js`(리딤 코드 단일 소스), `nexa-sync.js`(탭 간 동기화),
    `today.js`(오늘의 NEXA), `onboarding.js`(첫 방문 게임 선택)
  - `/my/`·`/codes/`·`/feed/`·`/calendar/` 수량·표기 정합성, 숙제 진행률 통일, 만료 시각 미확인 카운트다운 제거,
    상단 내비 재구성(전체 게임·도구 + MY·쿠폰·일정·업데이트), 홈 히어로 압축·검색 위치 상향, 검색 순위 개선
  - 빌드: 콘텐츠 114 · HTML 135 · 파일 220 · 검색 색인 354 · 오류 0 · 경고 0 / JS 테스트 10종 통과
  - 배포 `5ca217a` (Pages built, 라이브 HTML이 `dist/` 와 md5 동일)

### 04:00~10:00 — 매 정각 업그레이드 (정각 자동 개발)
- `62518d4` 10:00 — 실버 팰리스 **사고 실험 2팀 편성 모드**(`#party2=` 공유·양방향 중복 차단·통합 진단),
  사고 실험 8인 육성 SEO 가이드 3개 언어, 캘린더·피드·코드 10시 기준
- `e7e872e` 09:19 — 파티 진단 문구(보스 표 이동 안내 위치·속성 분산 인원 표기) 수정
- `1773bb3` 09:00 — 실버 팰리스 **엔드게임(호텔·사건 회고·2파티)** 가이드, 보스 내성 경고→보스 표 바로가기,
  캘린더·피드 09시 기준
- `cda7bb4` 08:00 — **4인 파티 진단**(역할·공명·대체·링크 공유), 일일/활력 SEO 가이드 3개 언어, 캘린더·피드 08시
- `4e16790` 07:00 — 실팰 무료 획득 경로·리세 시간 팩트 통일, 캘린더 **진행 중 배지·관심 게임 연동**,
  파티 시너지 SEO 가이드
- `0f8f391` 06:00 — 캘린더 **'이번 주에 먼저 할 것' EVENTS 자동 생성**, 게이트 보스 4종 실측 보강, 리세마라 SEO 가이드,
  실팰 속성 탭 640px 카드형 표
- `8a93da7` 05:00 — 캘린더 **시간 단위 만료 필터**(지난 일정 접기), 실팰 `data--matrix` 표 카드형 스택, 보스/게이트 SEO 가이드
- `fccb219` 04:00 — 12-16 정합성(코드 만료 반영·확인 시각), 게임 비서 진입점(`/my/#tab-advisor`),
  실팰 무기/임플리먼트·스킬 우선순위 가이드, 가이드 390px 레이아웃 버그 수정(`2c998f0`)
- 사이사이 문구·수치 정정: `8808df3`(가이드 문장), `cbe6712`(읽기 시간), `2400126`·`ebfb09d`·`1ac257d`(캘린더 문구),
  `c25015d`·`d0c4b1d`(확인 시각·활성 코드 수 정합성), `e0715e8`(조사), `2c998f0`(가이드 폭)

### 00:03 — 업데이트 피드 정식 등록 · 1차 보고서 20/20 완료
- `febd60b` **feat: 최신 업데이트 피드(/feed/) 정식 등록** — `EXTRA_APPS` 에 `feed` 추가, 도구 4종 체제 완성,
  NEXA 독자 심볼·카드 인터랙션·행동 분석·다국어·개인화 비서 트랙 통합
- `094736d` fix: 피드 '표시 건수'를 실제 카드 수로(15→11) — 표시 버그

## 2026-12-15

### 23:27 — MY NEXA 정식 등록
- `e1b290d` **feat: MY NEXA(/my/) 정식 등록** — 개인 대시보드 4탭(개요·숙제·캐릭터/파티·쿠폰/일정),
  도구 카드 상태 표기(`도구 · 상시 운영`) 분리, 출시 일정 표에서 도구 제외
- `55f0b66` fix: ≤1040px 2컬럼 골격 `minmax(0,1fr)` — MY NEXA 390px 가로 오버플로(552px) 해소
- `eb9e815`·`49e43fc`·`a78edd0` fix: 실팰 속성/루틴 탭 표 폭(가로 스크롤·글자 쪼개짐) 정리

### 22:53 — 리딤 코드 센터 · 게임 캘린더
- `cc6901c` **feat: 리딤 코드 센터·게임 캘린더 정식 등록** — 4대 트랙 통합(P0 #01·#02, P1 #03~#10, P2 #11·#12),
  새 장르 `tools`, 표지 키아트 `codes.webp`·`calendar.webp`
- `bd69da7`·`7693444`·`25f486d` fix: 홈 통계 게임 수(16→14)·네비 라벨(`전체 게임·도구`)·퀵툴 문구 정합성

### 21:00~22:11 — 14개 허브 전부 가동 · giscus
- `1dbbd95` **feat: 원신·스타레일·메이플·슬더스2 독립 허브 등록** → 14개 게임 전부 운영, 실팰 공략 3편
- `e2bd4fe`·`1b327fe`·`83550b2` **feat: 전 게임 허브·가이드 하단 giscus 댓글** + 허브 라이트 테마 동기화
- `671a4f8` fix: LoL 증바람 1차 QA — 증강 등급·이름 26.24 대조, 3택 비교기 입력·동률·추천 이유,
  모바일 첫 화면, 승률·순위 기준, 키보드 접근성
- `1594c6d`·`223887b` fix: 포켓몬 커뮤니티 표본 175팀·시즌 M-9, 상세 레일 줄바꿈

### 20:11~20:52 — 장르 체계 · 3개 허브 추가
- `4b59b9d` **feat: 장르별 게임 묶음** — 상단 `전체 게임` 드롭다운 + 홈 장르 필터(3개 언어)
- `c855ee3` **feat: TFT·아크 레이더스·명조 독립 허브 등록** → 14개 타이틀 체제
- `d36fc35`·`720164d`·`81c183e` polish: 드롭다운 가독성·모바일 아코디언·모바일 메뉴 배경

### 13:11~19:47 — 실버 팰리스 허브 · 2컬럼 격상 · 공통 크롬
- `4947c52` **feat: 실버 팰리스 공략 허브(/silver-palace/) 통합** + 멀티 게임 허브 스위처
- `81f104d` fix: 허브 스크립트 복원(`join("\n")` 이 실제 줄바꿈으로 깨져 전체 JS 미실행)
- `30d4058`·`8d8627e`·`c04ef0c` feat: GTA6·아난타 허브 2컬럼 격상, 실팰 도감 20명·파티 빌더·공략 10건
- `1358bb7` docs: 공통 셋(`nexa-chrome.css`) 공유 구조 문서화
- `e749e8a` **feat: 실버 팰리스 허브·GMeta 화면 전면 리디자인** — 데모 UI 제거, 에디토리얼 레이아웃

### 10:07~13:29 — 루트 배포 · 애드센스 · Search Console
- `e68ad56` **feat: 첫 커밋** (GMeta hub, AdSense 대응판)
- `de46140` feat: AdSense 스크립트·`ads.txt` 활성화
- `960ce68` chore: 루트 도메인 `https://goldmir-95.github.io` 로 전환 (서브패스 `/Partner/` 종료)
- `7bb54d7` feat: Search Console 소유확인 파일(`/googlee88fcb860325bbc7.html`)을 빌드에 포함

## 2026-12-15 이전

- **이 저장소의 git 이력은 2026-12-15 10:07 첫 커밋에서 시작합니다.** 그 이전 작업은 같은 프로젝트의 앞선
  저장소(`GoldMir-95/Partner`, 서브패스 `/Partner/` 배포)에서 이어졌고, 이 저장소에는 나타나지 않습니다.
- 앞선 단계에서 만들어진 것: 언어별 게임 4종(아난타·GTA 6·팰월드 모바일·DED.NET)의 랜딩·도감·계산기·지도,
  가이드 JSON 형식, 정책 4종, 애드센스 필수 페이지 구성. 제품 이름은 `ananta-hub` → `mirdex-hub` → `GMeta`
  → `NEXA` 순서로 바뀌었고, 화면 브랜드만 NEXA 이며 주소(`goldmir-95.github.io`)는 그대로 씁니다.

---

## 참고: 버전 표기

- 제품 버전 태그(`v1.2.3`)는 없습니다. 식별자는 **`build_id`**(소스 해시 10자, 현재 `9fd5aaa4a0`)와
  **배포 커밋 해시**를 씁니다.
- 배포 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`,
  라이브 HTML `md5sum` 이 `dist/` 파일과 일치.

## 2026-12-17 · 검토 중 · PR 화면 검수 (#10)

- 한국어 홈의 모바일·PC 첫 화면과 전체 페이지를 Actions 결과물로 보관하는 별도 PR 작업과 공통 보고 양식을 추가했다. 운영 배포 절차는 유지한다.
