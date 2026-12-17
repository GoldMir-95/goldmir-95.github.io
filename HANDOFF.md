# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-17 14:40 KST** · 운영 `https://goldmir-95.github.io/`
> 시작 순서: **[AGENTS.md](AGENTS.md) → 이 문서(`HANDOFF.md`) → [FILE_MAP.md](FILE_MAP.md)**

---

## PR 검수 인수인계

작업 재개 시 [열린 PR](https://github.com/GoldMir-95/goldmir-95.github.io/pulls)과 [이슈](https://github.com/GoldMir-95/goldmir-95.github.io/issues)를 먼저 확인한다. 아래 상태표는 과거 기록이며 원격 HEAD와 다르면 원격을 기준으로 한다. 기준 커밋 fab1188에서 #11 병합을 확인했다. 숙제 기록은 #8, 쿠폰 집계는 #9, 화면 캡처 절차는 #10에서 추적한다. PR의 Actions 실행에서 home-pr-번호-SHA를 확인한다. 보관 기간은 7일이다.

## 0. 현재 작업 상태 보드 (멀티 디바이스 · AI 교대 기준)

| 항목 | 현재 상태 |
|---|---|
| **운영 저장소 URL** | `https://github.com/GoldMir-95/goldmir-95.github.io.git` (별칭 무관, `git remote -v`로 URL 확인) |
| **최신 운영 배포 (`source`)** | `fab1188` (PR #11 병합 — PR 화면 캡처 워크플로) |
| **롤백 아카이브 (`main`)** | `5ca217a` (직접 push 금지, 비상 롤백 전용) |
| **현재 작업 브랜치** | `fix/content-freshness-20261217` (기준 `source` = `fab1188`, **PR 검토 대기 — 미병합**, 14:40 사용률 정정 커밋) |
| **진행 중인 업무 번호** | 업무 011-B — 리딤 코드 신뢰성 개선(5단계 상태 판정·공식 확인 기준 기본 집계, 홈 연동은 B-17로 잔여) / 업무 012 사전 설계 보완(문서만) |
| **마지막 완료 작업** | 12-17 14:40 PR #6 사용률 정정(만료된 사용 기록 제외·누적 보존) / PR #5(`fix/hub-scroll-restoration`) `source` 병합(`1472421`) 및 B-15 종료 |
| **미완료 작업** | ① `fix/content-freshness-20261217` PR 검토·병합 ② `B-17` 홈 '오늘의 NEXA' 집계 연동(`build.py`·`today.js` — PR #6 금지 영역, 별도 작업 필요) ③ 코드·일정 자동 수집은 미구축(업무 012 설계만, 구현 금지) ④ 신규 Remote 대화방 Setup Script 자동 실행 1회 확인 |
| **다음 작업 우선순위** | 1) 허브 데이터 단일화·테스트 확대(`B-2`·`B-5`) 2) `scripts/build.py` 점진적 모듈화 3) 업무 009 경쟁력 분석 기반 핵심 기능 우선순위 착수 |
| **미해결 오류 요약** | `B-1`(`/feed/` 관심 게임 합산), `B-2`(허브·가이드 이중 데이터), `B-5`(허브 인라인 JS 테스트 잔여 공백), `B-6`(콘텐츠 신선도 수동) — 전체는 [BUGS.md](BUGS.md) |
| **최신 검증 결과** | `build.py --clean` · `check_build.py` **오류 0 / 경고 0** · `run_js_tests.py` **19종 통과** · `tests/verify_codes_b19.py` **통과**(사용/취소·7일/2일 경계·만료 전후·상태 제외·게임 선택 범위·활성=total−만료·★즐겨찾기 범위·탭 복귀 재집계·코드 센터/MY UI) · **Playwright 실제 브라우저 16화면(390/1280) 콘솔 오류 0·가로 스크롤 0** — 2026-12-17 13:40 활성 표시·즐겨찾기 반영 · 14:40 사용률 50%→0%→100%→0%(막대+텍스트) 실화면 확인 |
| **관련 PR** | 병합 완료: PR #1~#5(`1472421`) · 검토 대기: `fix/content-freshness-20261217` 신규 PR |
| **다른 AI 주의사항** | `dist/`·`main` 직접 수정 금지 · `.github/workflows/*` 임의 변경 금지 · Pickle 정각 자동화 `paused: true` 유지 · **WIP 상태 `source` 병합·운영 배포 절대 금지** · **PR #7(`feat/home-experience-v2`, Gemini 홈 개편)과 PR #6이 `HANDOFF.md`·`CHANGELOG.md`·`dist/**` 132파일에서 충돌** → 한쪽 병합 후 다른 쪽은 `source` 리베이스 + `build.py --clean` 재빌드 필요 · `data/i18n.json`·`BUGS.md`는 다른 hunk라 자동 병합 가능 · **브라우저 검증 환경**: 이 워크스페이스 Chromium은 `libnspr4` 등 시스템 라이브러리가 없어 그대로는 실행되지 않는다. Debian trixie `.deb`를 풀어 둔 `/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu`를 `LD_LIBRARY_PATH`에 넣으면 Playwright가 뜬다(검증 스크립트 `/workspace/.qa-b19/browser_check.py`). |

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
| 12-17 12:00 | **PR #6 추가 리뷰 반영**: 최신 `source`(`fab1188`) 병합(양쪽 기록 보존, dist 재빌드) · `summarize()` 3번째 인자 게임 범위 · 코드 센터 KPI/요약/`#rail-soon`을 선택 게임으로 재그림 · MY 요약 임박 수 범위·전체 참고치 병기 · `visibilitychange`/`focus`/`pageshow`에서 저장값 변화 없이 현재 시각 재집계 · 회귀 테스트 확장(전체 2 → A 선택 1 → 사용 0 → 취소 1 → 만료 후 탭 복귀 0) | `fix/content-freshness-20261217` (PR #6) |
| 12-17 11:14 | **B-19 PR #6 리뷰 반영**: `summarize()` urgent/soon을 `official_active`·미사용·기한 내 코드만으로 한정, 코드 센터 KPI/마감 임박·MY 임박 배지 정합, `tests/verify_codes_b19.py` 추가(사용/취소·7일/2일 경계·만료 전후·상태 제외) | `fix/content-freshness-20261217` (PR #6) |
| 12-17 10:06 | **업무 011-B 리딤 코드 신뢰성 개선**: 5단계 상태(`official_active`·`user_reported_success`·`unverified`·`verifying_expiry`·`expired`) 공통 판정 `classifyCodeStatus`·`getEligibleCodes`·`getCodesByStatus`·`summarize().eligible` 추가, 코드 센터·MY 기본 미사용 수를 공식 확인 기준으로 변경·상태 배지/분리 목록·하드코딩 개수 제거·조건부 안내 문구. `B-17`은 데이터·판정 준비 완료·홈(`build.py`/`today.js`) 연동 대기로 "진행 중" | `fix/content-freshness-20261217` (PR #6) |
| 12-17 10:05 | **업무 011-A 추가 검증**: 빌드 220파일 확인(383=오집계), 피드 항목별 확인 시각 복원, 명조 4.0 공식 영문 공지(UTC+8→KST) 교차 확인, 코드 37개 상태 분류(공식 20·성공제보 1·미검증 10·확인중 6·만료 0)·홈/MY 집계 이슈 `B-17` | `fix/content-freshness-20261217` (PR #6) |
| 12-17 09:20 | **업무 011 콘텐츠 최신성 전수 점검 + 검증분만 갱신**: 원신 7.3 코드 3종 추가(34→37), 스타레일 코드 만료 12-18 00:59 정정, 명조 4.0 점검 시각 오류(05:00~12:00) 수정, TFT 19.2·메이플 1.2.422 완료 반영, 피드 16건·일정 23건 정합화, [reports/content-freshness-2026-12-17.md](reports/content-freshness-2026-12-17.md) | `fix/content-freshness-20261217` (PR 대기) |
| 12-16 18:10 | **업무 008-B `B-15` 6개 독립 허브 스크롤 복원 수정 + 회귀 테스트(#18 & 실브라우저)**: `lol`·`pokemon`·`maplestory`·`arc-raiders`·`tft`·`sts2` `scrollRestoration="manual"`/`resetTop` 제거 및 `skipHash` 적용, 360·390·1280px 실브라우저 + JS 18종 검증 통과 | `fix/hub-scroll-restoration` (PR 대기) |
| 12-16 18:04 | **PR #4 병합 및 배포 완료 (`docs/ai-workflow-optimization`)**: `FILE_MAP.md` 신설·멀티 디바이스 인수인계·문서 효율화·6개 허브 점검(`B-15`) 기록. Run `49759580255` 3-job 성공 | `9c0563e` (PR #4) |
| 12-16 17:51 | **업무 005 PR #3 운영 자동 배포 완료**: 모바일 요약 칩·다국어 즐겨찾기/`Today on NEXA`·`/my/`·`/codes/`·`/calendar/` 초기 스크롤(뒤로가기 복원 유지)·`/lol/` CDN 대체 UI + 회귀 테스트(#17). Run `49757267029` 3-job 성공, 라이브 12경로 HTTP 200·MD5 일치 | `a8a0d1f` (PR #3) |
| 12-16 17:44 | **업무 006 [1] Setup Script 개선**: 프로젝트 전용 `env-setup.sh` 원격 URL 검증·누락 시 `exit 1`·`python3 -m pip`·`quickjs` import 검증·2회 반복 및 오류 격리 테스트 통과 | VM 프로젝트 설정(저장소 외) |
| 12-16 17:03 | **업무 004 PR #2 병합·운영 자동 배포 완료**: 공통 JS 테스트 6종(10→16종) + `check_today_stats`. Run `49749372662` 3-job 성공 | `6ebf5ce` (PR #2) |
| 12-16 16:28 | **GitHub Actions 첫 운영 자동 배포 완료**: PR #1 merge, Run `49743905846` 3-job 성공 | `010eed5` (PR #1) |
| 12-16 13:46 | AI 공동 개발·인수인계 문서 9종 구축 | `c05d305` |
| 12-16 13:24 | **2차 점검 P1 9건** 통합 배포 | `47149d8` |

---

## 3. 사용자 수동 설정 필요 (GitHub UI · 환경)

| # | 할 일 | 상태·위치 | 비고 |
|---|---|---|---|
| 1 | **Pages Source = `GitHub Actions` / 기본 브랜치 = `source` / `github-pages` `source` 허용** | ✅ **완료** | 정상 자동 배포 운영 중 (`a8a0d1f`) |
| 2 | **신규 Remote 대화방 Setup Script 자동 실행 1회 검증** | ⬜ 대기 — 새 Remote 대화방에서 `/home/antigravity/env-setup.exit` (`0`) 및 `import quickjs` 확인 | 현재 세션 2회 반복·오류 격리만 검증됨 |
| 3 | **(선택) Remote 내장 브라우저 직접 운영 검수용 허용** | ⬜ 선택 — `goldmir-95.github.io`에 대해 `execute_url` 허용 시 가능 | 미허용 시 터미널 `curl` MD5 대조 + 로컬 `dist/` 브라우저 검수 병행 |
| 4 | **(향후 선택) Actions Node.js 20 경고 해소** | ⬜ 비차단(경고만) — `.github/workflows/deploy-pages.yml` 액션 버전 업그레이드 시 | 현재 Node 24 강제 실행으로 정상 동작 |

---

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
| 1 | **6개 독립 허브 스크롤 복원 결함(`B-15`) 수정 (업무 008-B 예정)** | `lol`, `pokemon`, `maplestory`, `arc-raiders`, `tft`, `sts2` 뒤로가기(`600→0`)·새로고침(`450→0`) 스크롤 소실 재현됨 |
| 2 | **허브 데이터 단일화·테스트 확대(로드맵 #10 잔여)** | `calendar`/`feed`/`my` 데이터 JSON 단일화 및 허브 인라인 JS 테스트(`B-2`·`B-5`) |
| 3 | **`scripts/build.py` 점진적 모듈화** | `EXTRA_APPS`→`apps.json` 이관 및 `scripts/builder/` 분리(`dist/` 바이트 동등성 게이트 유지) |
| 4 | **게임 허브 다국어(#20)** | 허브 14종이 한국어 단일. 1개(`silver-palace`)부터 `/{lang}/` 실험 권장 |
| 5 | **ICS/알림(#13·#12) · 뽑기/천장 계산기(#14) · `/feed/` 관심 게임 분리(`B-1`)** | 기존 캘린더·공유 패턴 재사용 |
| 6 | 장기 백로그 | 행동 분석 sink(#11), 가격 비교(#17), PWA(#18), 계정(#19), 실시간 인기(#21) — [ROADMAP.md](ROADMAP.md) |

---

## 5. 빌드 · 테스트 기준 결과 (`a8a0d1f` · `docs/ai-workflow-optimization`)

```bash
python3 scripts/build.py --clean         # dist/ 220파일 · build id 005d2916fd · 결정적 빌드
python3 scripts/check_build.py           # 콘텐츠 114 · HTML 135 · 오류 0 · 경고 0
python3 -W error tests/run_js_tests.py   # 17종 전부 통과
```

- **환경**: Python 3.12 · `quickjs` 1.19.4 (`tests/requirements-dev.txt`).
- **브라우저 점검**: 업무 005(360·390·768·1280·1920px, 다크/라이트, 뒤로가기 복원) 통과. 업무 008-A(6개 게임 허브 390·1280px 스크롤 점검) 완료 → [BUGS.md](BUGS.md) `B-15` 기록.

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
