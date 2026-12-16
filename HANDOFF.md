# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-16 14:50 KST** · 라이브 `https://goldmir-95.github.io/` (배포 `5ca217a` = `root-pages/main`, 변경 없음)
> 빌드 `9fd5aaa4a0` · **검사 오류 0 / 경고 0** · **JS 테스트 10종 통과** · 작업 브랜치 `ci/github-actions-pages` (기준 `root-pages/source` = `c05d305`)

---

## 0. 30초 요약

- **무엇**: 18개 타이틀(게임 14 + 도구 4), 3개 언어(ko/en/zh-Hant), **정적 HTML** 게임 정보 플랫폼. 서버·DB·프레임워크 없음.
- **빌드**: `python3 scripts/build.py --clean` → `dist/` (220파일). 검사 `python3 scripts/check_build.py`, 테스트 `python3 tests/run_js_tests.py`.
- **배포**: 소스는 `root-pages/source`, 산출물은 `root-pages/main`(루트). **`origin`(Partner)은 레거시 — 건드리지 말 것.**
  **GitHub Actions 자동 배포 워크플로(`.github/workflows/deploy-pages.yml`)가 `ci/github-actions-pages` 브랜치에 준비되어 있다** — `source` push 시 빌드·검사·테스트 후 배포. 작업 브랜치에서는 `build-and-test`만 돌고 `deploy`는 skipped.
  **Pages Source를 `GitHub Actions`로 바꾸는 것은 사용자 수동 설정** (아래 "사용자 수동 설정 필요" — 전환 전까지 라이브는 기존 `main` 수동 배포 그대로).
  **롤백 기준은 `main` = `5ca217a`** — 이 커밋은 유지한다.
- **지금 상태**: 기능 개발은 2차 점검 P1 9건까지 끝나 라이브에 있다. 남은 큰 덩어리는
  **① 자동 테스트 확대 ② 게임 허브 다국어 ③ 알림/ICS ④ 뽑기 계산기**([ROADMAP.md](ROADMAP.md) 3장).
- **주의**: `dist/`·`root-pages/main` 직접 수정 금지. 허브는 단일 HTML(최대 5,011줄). `nexa-sync`·`today`·`onboarding`·
  `hub-tools`·허브 인라인 JS는 **자동 테스트가 없다** → 브라우저 검수 필수. ([BUGS.md](BUGS.md))

---

## 1. 완료된 작업 (최근 순)

| 시점 | 내용 | 커밋 |
|---|---|---|
| 12-16 13:24 | **2차 점검 P1 9건**: 코드/대시보드 수량 통일, 숙제 진행률 통일, 미확인 만료 카운트다운 제거, 탭 간 동기화, 게임별 초기화 시각, 상단 내비 재구성, 첫 방문 게임 선택, 오늘의 NEXA, 검색 순위 | `47149d8` |
| 12-16 04~10시 | 정각 업그레이드 6회: 12-16 정합성, 실팰 무기·보스/게이트·리세·파티시너지·일일활력·엔드게임·사고실험 8인 가이드, 4인 파티 진단, 사고 실험 2팀 모드 | `fccb219`…`62518d4` |
| 12-16 00:03 | 업데이트 피드 `/feed/` 등록 → **1차 보고서 20/20 완료** | `febd60b` |
| 12-15 23:27 | MY NEXA `/my/` (숙제·보유 캐릭터·파티 저장·코드·일정) | `e1b290d` |
| 12-15 22:53 | 리딤 코드 센터 `/codes/` · 게임 캘린더 `/calendar/` | `cc6901c` |
| 12-15 21:00~ | 14개 게임 허브 전부 가동 + giscus 댓글 | `1dbbd95` |
| 12-15 13:29 | 루트 배포·Search Console 인증 파일 | `7bb54d7` |

## 2. 최근 수정된 파일 (12-16)

| 파일 | 변경 |
|---|---|
| `site/static/js/nexa-shared-data.js` | **신규** — 리딤 코드 단일 소스(활성 34·만료 29, 12-16 10:00 KST) |
| `site/static/js/nexa-sync.js` | **신규** — 탭 간 localStorage 동기화(감시 9키 + 별칭 2) |
| `site/static/js/today.js` | **신규** — 오늘의 NEXA 요약 계산 |
| `site/static/js/onboarding.js` | **신규** — 첫 방문 게임 선택 모달 |
| `site/static/js/hub.js` `search.js` `chrome.js` | 검색 순위·개인화·내비·행동 집계 조정 |
| `site/static/css/nexa-chrome.css` `style.css` | 내비/히어로 압축, 390px 골격(`minmax(0,1fr)`), 표 스택 |
| `scripts/build.py` | `EXTRA_APPS`(14)·`PLATFORM_TOOLS`(4)·`nav_quick` 렌더·오늘의 NEXA·온보딩·검색 색인 확장, `site_url`/`state_pair(tool=…)` |
| `data/genres.json` `data/i18n.json` `data/apps.json` | 도구 4종 장르·라벨·별칭·도구 앵커 |
| `site/extra/{my,codes,calendar,feed,*/index.html}` | 수량·시각·문구 정합성, 실팰 파티 진단·2팀 모드 |
| `data/guides/*.json` | 25편(12-16 실팰 6편 추가) × 3개 언어 |

## 3. 진행 중인 작업

- **CI: GitHub Actions 자동 빌드·배포 워크플로** — `ci/github-actions-pages` 브랜치(기준 `c05d305`, `root-pages`에 push).
  - 추가: `.github/workflows/deploy-pages.yml` (작업 브랜치·PR = `build-and-test`만, `source` push/`workflow_dispatch` = Pages 공식 Actions 배포).
  - 갱신: `AGENTS.md`(1·4·8장), `HANDOFF.md`, `BUGS.md`(B-13), `README.md`(3장), `CHANGELOG.md`.
  - **`source`·`main`에는 아직 merge/push하지 않았다**(사용자/메인 에이전트 결정). 이 브랜치를 `source`에 merge 하기 전까지는 라이브·운영 배포 방식에 변화 없음.
  - 전환에 필요한 사용자 수동 설정은 아래 "사용자 수동 설정 필요" 참고.
- 그 밖에 13:24 통합 배포로 열린 기능 작업은 없다. `main`·`root-pages/source` = `c05d305` 그대로.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트`(매시 정각 업그레이드)는 **paused** 상태다
  (13:26 갱신, 마지막 실행 10:00). 재개는 사용자 결정 — 문서 작업자가 임의로 켜지 않는다.
  **재개 전에 CI 충돌 점검 필수**: 이 자동화는 `git reset -- .github` 후 `main`·`source`에 push 한다(AGENTS.md 4장 "기존 Pickle 정각 자동화와의 충돌 주의").

### 사용자 수동 설정 필요 (GitHub UI)

| # | 할 일 | 위치·순서 | 비고 |
|---|---|---|---|
| 1 | **워크플로 브랜치 merge** (또는 fast-forward) | `ci/github-actions-pages` → `source` PR 생성·merge, 또는 `git push root-pages ci/github-actions-pages:source` | CI 작업자가 대신 하지 말 것(브리프 금지). merge 전에는 `source`에 워크플로 파일이 없다 |
| 2 | **Pages Source를 GitHub Actions로 변경** | 저장소 `GoldMir-95/goldmir-95.github.io` → **Settings** → **Pages** → **Build and deployment** → **Source** → `Deploy from a branch` 에서 **`GitHub Actions`** 선택 | 이 순간부터 `main` 브랜치 기반 배포가 멈추고, 다음 `source` push부터 Actions 배포. 기존 `main`(`5ca217a`)은 롤백용으로 남긴다 |
| 3 | (선택) **기본 브랜치를 `source`로** | **Settings** → **General** → **Default branch** → 연필 → `source` → **Update** | 2번 후에 하는 것이 안전. merge 요청·clone 기본 대상이 `source`가 된다 |
| 4 | **Actions 활성 상태 확인** | **Settings** → **Actions** → **General** → Actions permissions 가 "Allow all actions and reusable workflows" 인지 확인 | API 권한이 없어 확인 못함. 기본값이면 그대로 동작 |
| 5 | 시크릿 없음 | `github-pages` environment 는 Pages Source를 Actions로 바꾸면 자동 생성 | API 키·토큰 등록 불필요 |

- **순서 주의**: 2번(Pages Source 변경) 전에 1번(merge)·`source` push를 해도 안전하다(workflow의 `configure-pages`는 legacy 모드에서 실패할 수 있으나 그뿐, 라이브는 `main` 그대로). 오히려 2번을 먼저 하고 1번을 나중에 하면 그 사이 `source` push 때 workflow 가 없어 배포가 안 된다 — **1번 → 2번** 순서 권장.
- **정각 자동화 재개 전에**: `action.md` 의 4단계(`main` push)를 `source` push만 남기도록 수정해야 한다. 미수정 시 이중 배포 위험(AGENTS.md 4장).

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
| 0 | **CI 전환 마무리** | `ci/github-actions-pages` → `source` merge → 사용자가 Settings → Pages → Source = `GitHub Actions` → `source` push로 첫 자동 배포 확인. 정각 자동화 `action.md` 배포 단계 수정(전환 후) |
| 1 | **자동 검증 확대(로드맵 #10)** | `nexa-sync`·`today`·`onboarding`·`hub-tools`·허브 인라인 JS에 테스트 0. `check_build.py` 에 수량·확인시각·번역 잔재 검사 추가 |
| 2 | **게임 허브 다국어(#20)** | 허브 14종이 한국어 단일. 1개(실팰)부터 `/{lang}/` 로 옮기는 실험 권장 |
| 3 | **ICS/알림(#13·#12)** | 캘린더 EVENTS 재사용. 서버 없는 재방문 장치로 가장 저렴 |
| 4 | **뽑기·천장 계산기(#14)** | 천장 수치가 가이드에 이미 있음(실팰 100/80/50 등) |
| 5 | **공유 확대(#16)** | 실팰 `#party=`/`#party2=`·LoL `#champ=` 패턴 복제 |
| 6 | **피드 관심 게임 집계 분리(BUGS B-1)** | 즐겨찾기만 추가해도 숫자가 안 움직임 |
| 7 | 나머지 | 행동 분석 sink(#11), 가격 비교(#17), PWA(#18), 계정(#19), 실시간 인기(#21), PRO(#22) |

시간대별 남은 후보(정각 작업용)는 `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/notes.md` 의
"다음 후보" 목록에 이어져 있다(가장 최근: `#party2=` 공유 문구, 브레인스톰 회전 자동 갱신, 격파 없는 팀 경고 배지 등).

## 5. 발견된 오류·함정 (요약 — 전체는 BUGS.md)

1. `/feed/` 관심 게임 수 = 즐겨찾기 + 캘린더 합산 → 즐겨찾기 변화가 숫자에 안 드러남.
2. 게임 데이터가 허브 HTML 인라인 + 가이드 JSON에 **이중 관리** → 수치 드리프트 위험.
3. sitemap `lastmod` 가 전부 빌드 날짜.
4. `_headers` 는 GitHub Pages에서 무시.
5. `README_KR.md` 낡음(없는 워크플로·`/Partner/`·75페이지 표기).
6. `assemble_lol.py` 는 참조 파일이 없어 실행 불가(일회성) — 쓰지 말 것.
7. 번역은 `GEMINI_API_KEY` 필요(볼트 보관). 수동 번역 시 `check_build` 한글 잔재 검사 통과 필수.
8. **CI 워크플로(`.github/workflows/deploy-pages.yml`)** 는 `ci/github-actions-pages` 브랜치에만 있다. 정각 자동화(`git reset -- .github`)와 함께 쓰면 워크플로 수정이 커밋에서 빠진다(AGENTS.md 4장). `deploy` job의 `if` 조건( `github.ref == 'refs/heads/source'` )은 풀지 않는다 — 풀면 작업 브랜치에서 `configure-pages` 가 실행되어 실패한다.

## 6. 빌드·테스트 결과 (14:35 KST, CI 브랜치에서 TZ=UTC 재검증)

```
$ python3 scripts/build.py --clean
[build] 완료 — 콘텐츠 페이지 24개 (게임 4 × 언어 3), 가이드·정책 페이지 90개 (가이드 25편 × 언어 3 + 정책 5종),
        바로가기 4개, 독립 허브 14개 파일, 파일 220개, 에셋 78개 → dist/
[build] 기준 주소 https://goldmir-95.github.io/ · build id 9fd5aaa4a0 · 2026-12-16

$ python3 scripts/check_build.py
[check] 콘텐츠 페이지 114개 · HTML 135개 · 오류 0 · 경고 0

$ python3 tests/run_js_tests.py
[js] 모든 스크립트 동작 확인        (10종: 계산기·도감·지도·검색·장르·색인·hub·검색UI·방문기록·행동집계)
```

- 빌드는 **결정적**: 같은 입력으로 다시 빌드하면 `git status` 변화 0(검증 완료).
- `python3 --version` = 3.12.16 (코드는 3.10+ 필요) · `quickjs` 1.19.4 · `Pillow` 13.0.0(선택).

## 7. 다른 AI가 알아야 할 주의사항

1. **브랜치**: 작업은 `main`(또는 `main` 에서 딴 작업 브랜치)에서. `deploy-root` 는 건드리지 말고 배포할 때만 미러.
2. **커밋 단위**: 소스 변경과 `dist/` 변경을 **같은 커밋**에 넣는다(`dist/` 는 저장소에 커밋하는 산출물).
3. **배포하지 말고 멈춰야 하는 경우**: 검사 오류가 0이 아닐 때, 라이브 대조(md5)가 어긋날 때, 허브 390px 오버플로가 0이 아닐 때.
4. **언어**: registry 게임·가이드·정책은 3개 언어가 모두 차야 빌드가 통과. 허브(한국어)를 3개 언어로 옮기는 것은 별도 결정 사항.
5. **수치의 출처**: 새 수치는 `source_url` + `verified_at` 없이는 커밋하지 않는다. 확인되지 않은 값은 "미확인"으로 남긴다.
6. **노출 금지**: API 키·토큰·개인 연락처를 문서/코드/커밋에 넣지 않는다. `config.json` 의 문의 주소는 사이트에 공개되는 값이므로
   문서에는 주소를 복사하지 말고 "`config.json` 의 `contact_email`" 로 지칭한다.
7. **검수 기준**: 1280px · 390px 두 폭에서 `scrollWidth === clientWidth`, 콘솔 에러 0, 이미지 깨짐 0.
   캐시버스터 `?v=<배포커밋>` 를 붙여 확인한다.
8. **기존 대화·메모리와 충돌하면**: 저장소·라이브가 최신이다. 이 문서의 수치도 빌드 로그로 다시 확인할 수 있다.

## 8. 5분 만에 첫 커밋까지 (복붙용)

```bash
cd gmeta-hub
git fetch root-pages && git merge --ff-only root-pages/source   # 최신 소스
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
#   … 수정 …
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
git add -A && git commit -m "fix: …"        # dist/ 포함
git push root-pages HEAD:source            # 소스 반영
# 배포가 승인된 경우에만:
git worktree add ../deploy-root deploy-root
#   dist/ 내용을 ../deploy-root 로 미러 → git -C ../deploy-root add -A && git -C ../deploy-root commit -m "배포: …"
git push root-pages deploy-root:main
git worktree remove ../deploy-root --force
```
