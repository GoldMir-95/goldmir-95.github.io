# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-17 10:55 KST** · 운영 `https://goldmir-95.github.io/`
> 시작 순서: **[AGENTS.md](AGENTS.md) → 이 문서(`HANDOFF.md`) → [FILE_MAP.md](FILE_MAP.md)**

---

## PR 검수 인수인계

작업 재개 시 [열린 PR](https://github.com/GoldMir-95/goldmir-95.github.io/pulls)과 [이슈](https://github.com/GoldMir-95/goldmir-95.github.io/issues)를 먼저 확인한다. 아래 상태표는 과거 기록이며 원격 HEAD와 다르면 원격을 기준으로 한다. 기준 커밋 1472421에서 #5 병합을 확인했다. 숙제 기록은 #8, 쿠폰 집계는 #9, 화면 캡처 절차는 #10에서 추적한다. PR의 Actions 실행에서 home-pr-번호-SHA를 확인한다. 보관 기간은 7일이다.

## 0. 현재 작업 상태 보드 (멀티 디바이스 · AI 교대 기준)

| 항목 | 현재 상태 |
|---|---|
| **운영 저장소 URL** | `https://github.com/GoldMir-95/goldmir-95.github.io.git` (별칭 무관, `git remote -v`로 URL 확인) |
| **최신 운영 배포 (`source`)** | `1472421` (PR #5 병합 · Run `49939338860` 3-job 성공 · 6개 허브 라이브 HTTP 200·MD5 6/6 일치) |
| **롤백 아카이브 (`main`)** | `5ca217a` (직접 push 금지, 비상 롤백 전용) |
| **현재 작업 브랜치** | `feat/home-experience-v2` (기준 `source` = `1472421`, **PR #7 검토 대기 — 미병합**) |
| **진행 중인 업무 번호** | 업무 010-B(PR #6·#7 임시 worktree 통합 검증 완료) · 업무 010-C(V3 최종 UX 개선 완료, PR #7 반영) · 업무 014(일반 사용자 8종 시나리오 및 분석/피드백 제안 완료) |
| **마지막 완료 작업** | 업무 010-C V3 최종 UX 개선(모바일 높이 `18,859→7,033px` -62.7%, 재방문 중복 제거·빈 섹션 숨김, 실제 기능 카드, 제거 Undo 토스트, 맨 위로 버튼, 20종 테스트 통과) |
| **미완료 작업** | ① PR #6·#7 순차 병합 및 통합 후속 패치(`B-17`/`B-18`/`B-19`: `today.js` v2 `dayKeys`/`weekKeys` 및 실시간 만료 시각·`kpi-soon` 일치화) ② 신규 Remote 대화방 Setup Script 자동 실행 1회 확인 |
| **다음 작업 우선순위** | 1) 베타 공개 전 필수 패치(`B-18` 숙제 차감, `B-19` 만료/임박 집계 일치, 허브 푸터 피드백 링크) 2) 허브 데이터 단일화(`B-2`·`B-5`) 3) `scripts/build.py` 모듈화 및 다국어 허브(#20) |
| **미해결 오류 요약** | `B-18`(✅ PR #7 홈 측 해결), `B-19`(✅ 홈/빌드 해결 · `/codes/` `#kpi-soon`·`summarize()` 는 Pickle PR #6 대기), `B-1`(`/feed/` 관심 게임 합산), `B-2`(이중 데이터), `B-5`(허브 인라인 JS 공백) — 전체는 [BUGS.md](BUGS.md) |
| **최신 검증 결과** | `build.py --clean` (`3c066ed175`) · `check_build.py` **오류 0 / 경고 0** · `run_js_tests.py` **20종 통과** · Playwright **5해상도 × 3언어 overflow 0px** · 모바일 높이 `18,859→7,033px`(-62.7%) |
| **관련 PR** | 병합 완료: PR #1~#5(`1472421`) · 검토 대기: PR #6(Pickle 데이터 최신성), **PR #7(`feat/home-experience-v2`)** |
| **다른 AI 주의사항** | `dist/`·`main` 직접 수정 금지 · `.github/workflows/*` 임의 변경 금지 · Pickle 담당 원본 콘텐츠/일정/코드 데이터와 UI 작업 영역 분리 · Pickle 정각 자동화 `paused: true` 유지 · **WIP 상태 `source` 병합·운영 배포 절대 금지** |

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
| 12-17 10:55 | **업무 010-B·010-C·014 (PR #6·#7 임시 통합 검증 + V3 최종 UX + 베타 8종 시나리오 점검)**: 임시 worktree 통합 검증(코드 충돌 0건, 실시간 만료·임박 배지 불일치 `B-19` 기록), 모바일 길이 `18,859→7,033px`(-62.7%) 최적화(2열 카드·접기/더보기, SEO DOM 보존), 재방문자 `#popular` 중복 제거·빈 섹션 숨김, 실제 기능 카드, 제거 Undo 토스트, 맨 위로 버튼, 검색 placeholder 보정, 회귀 테스트(#20) 추가, 8종 시나리오 점검(`B-18` `today.js` v2 숙제 미차감 발견) | `feat/home-experience-v2` (PR #7 대기) |
| 12-17 10:20 | **업무 010-A 메인 홈 디자인 고도화 V3 (`feat/home-experience-v2`, PR #7 추가 커밋)**: PC 첫 게임 이미지 `609→381px`·모바일 `613→314px`, 신규/재방문 동적 순서, 한 줄→확장 온보딩, 헤더·Today SVG 아이콘 통합, 언어 드롭다운 메뉴, 모바일 NEXA 브랜드 유지·중복 검색 정리, 타이포그래피·대비 상향, 오늘의 NEXA 미확인(`reported`/`verify`) 코드 제외(공식 확인 20건), `html background-color` 스크롤 배경 수정 | `c0348aa` (PR #7) |
| 12-17 09:40 | **업무 010 메인 홈 경험 v2 (`feat/home-experience-v2`)**: 강제 온보딩 모달 제거, `오늘의 NEXA` 만료 임박·진행 중 이벤트·미확인 구분, `/en/`·`/zh-hant/` `KR` 사전 안내, 다크/라이트 테마 전환 + 회귀 테스트(#19) | `244ea9a` (PR #7) |
| 12-17 09:05 | **PR #5 병합 및 운영 자동 배포 완료 (`fix/hub-scroll-restoration`)**: `B-15` 6개 독립 허브 스크롤 복원 수정 배포. Run `49939338860` 3-job 성공, 라이브 6개 허브 HTTP 200·MD5 6/6 일치 | `1472421` (PR #5) |
| 12-16 18:10 | **업무 008-B `B-15` 6개 독립 허브 스크롤 복원 수정 + 회귀 테스트(#18 & 실브라우저)**: `lol`·`pokemon`·`maplestory`·`arc-raiders`·`tft`·`sts2` `scrollRestoration="manual"`/`resetTop` 제거 및 `skipHash` 적용 | `73170bd` (PR #5) |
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
| 1 | **허브 데이터 단일화·테스트 확대(로드맵 #10 잔여)** | `calendar`/`feed`/`my` 데이터 JSON 단일화 및 허브 인라인 JS 테스트(`B-2`·`B-5`) |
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
