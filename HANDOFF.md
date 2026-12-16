# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-16 15:10 KST** · 라이브 `https://goldmir-95.github.io/` (**정상 200**, 배포 `5ca217a` = `root-pages/main`, 변경 없음)
> 빌드 `9fd5aaa4a0` · **검사 오류 0 / 경고 0** · **JS 테스트 10종 통과** · 작업 브랜치 `ci/github-actions-pages` (기준 `root-pages/source` = `c05d305`, **`source` merge 전**)
> Pages Source = **GitHub Actions**(`build_type: workflow`) · 기본 브랜치 = **`source`** (사용자가 14:55 KST 전환 완료)

---

## 0. 30초 요약

- **무엇**: 18개 타이틀(게임 14 + 도구 4), 3개 언어(ko/en/zh-Hant), **정적 HTML** 게임 정보 플랫폼. 서버·DB·프레임워크 없음.
- **빌드**: `python3 scripts/build.py --clean` → `dist/` (220파일). 검사 `python3 scripts/check_build.py`, 테스트 `python3 tests/run_js_tests.py`.
- **배포(현재)**: 소스 기준 = **`source`**(기본 브랜치). `source` push → GitHub Actions `.github/workflows/deploy-pages.yml`(**`build-and-test`[contents: read] → `prepare-pages`[pages: read] → `deploy`[pages: write, id-token: write, environment `github-pages`]**) → GitHub Pages 공식 Actions.
  **`main` = `5ca217a` 는 롤백 기준 아카이브** — push 금지, Pages 설정을 브랜치 배포로 되돌리면 즉시 복구된다.
  ⚠️ **첫 배포 전 필수 사용자 설정 1건 남음**: `github-pages` environment 의 Deployment branches 정책이 아직 **`main` 하나뿐** → **`source` 추가 필요**(아래 "사용자 수동 설정 필요" 3번). 없으면 deploy job이 environment protection rule로 실패한다.
- **리모트**: 실제 저장소 `https://github.com/GoldMir-95/goldmir-95.github.io.git` (이 작업환경 별칭 `root-pages`). `origin`(=`GoldMir-95/Partner`)은 레거시 — 건드리지 말 것. **별칭에 의존하지 말고 `git remote -v`로 URL을 확인**한다(4장 공동 개발 규칙).
- **지금 상태**: 기능 개발은 2차 점검 P1 9건까지 끝나 라이브에 있다. 남은 큰 덩어리는
  **① 자동 테스트 확대 ② 게임 허브 다국어 ③ 알림/ICS ④ 뽑기 계산기**([ROADMAP.md](ROADMAP.md) 3장).
- **주의**: `dist/`·`main` 직접 수정 금지. `.github/workflows/*` 는 Pickle 토큰에 `workflows` 권한이 없어 git push 불가(웹 UI로만 커밋). 허브는 단일 HTML(최대 5,011줄). `nexa-sync`·`today`·`onboarding`·`hub-tools`·허브 인라인 JS는 **자동 테스트가 없다** → 브라우저 검수 필수. ([BUGS.md](BUGS.md))

---

## 1. 완료된 작업 (최근 순)

| 시점 | 내용 | 커밋 |
|---|---|---|
| 12-16 15:10 | **GitHub Actions 5대 안전성 검토·보완**: `configure-pages` 최소 권한(3-job 분리 `pages: read`), concurrency job별 분리(`ci-<workflow>-<ref>` / `pages-deploy`), `github-pages` 환경 정책 실측, 정각 자동화 `action.md` `source` 전용 사전 정비(`paused: true` 유지), 리모트 URL 기반 공동 개발 규칙 | ci 브랜치 문서 커밋 + 워크플로 diff(웹 UI 반영 대기) |
| 12-16 14:50 | **GitHub Actions 워크플로 1차 구축·실행 성공**(Run `49730019670`, `ci/github-actions-pages`, build-and-test success·deploy skipped) | `3d9e31c` |
| 12-16 13:46 | AI 공동 개발·인수인계 문서 9종 구축 | `c05d305` |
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
| `.github/workflows/deploy-pages.yml` | **3-job 최소 권한 구조**: build-and-test(contents: read) → prepare-pages(pages: read, configure-pages `enablement: false`, upload-pages-artifact) → deploy(pages: write, id-token: write). job별 concurrency 분리, upload-artifact `include-hidden-files: true` |
| `AGENTS.md` | 1장(절대규칙 2·3·10), 4장 전면 갱신(현재 전환 상태·워크플로 권한표·동시성·공동 개발 규칙·롤백·정각 자동화), URL 기반 명령 |
| `HANDOFF.md` `BUGS.md`(B-13·B-11) `README.md`(3장) `CHANGELOG.md` | 현재 상태·남은 사용자 설정(`github-pages` environment `source` 추가)·리모트 URL 규칙 반영 |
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

- **CI: GitHub Actions 자동 빌드·배포 워크플로 — 5대 안전성 보완 완료, `source` merge 직전**
  - 브랜치 `ci/github-actions-pages`(기준 `c05d305`).
  - ① `configure-pages` 권한: 소스(`src/api-client.js`)는 `enablement: false` 일 때 GET `/repos/{owner}/{repo}/pages`만 호출 → REST 문서상 **Pages read**로 충분. `build-and-test`(contents: read)에서 빼고 `source` 전용 `prepare-pages` job(`pages: read`)으로 분리했다. `pages: write`·`id-token: write`는 `deploy` job에만.
  - ② 동시성: 최상위 `concurrency` 제거, job별로 분리 — `build-and-test`는 `ci-${{ github.workflow }}-${{ github.ref }}` + `cancel-in-progress: ${{ github.ref != 'refs/heads/source' }}`, `prepare-pages`·`deploy`는 `pages-deploy` + `cancel-in-progress: false`. GitHub 기본 queue(single)로 대기 1건만 유지 → 오래된 대기 작업은 취소되고 최신만 실행.
  - ③ 운영 배포 안전성: `source`(push/`workflow_dispatch`)에서만 prepare/deploy. **`github-pages` environment 정책이 현재 `main`만 허용 → `source` 추가 필요(사용자 설정)**. `main` = `5ca217a` 보존. 첫 배포 실패 시 복구 절차는 `AGENTS.md` 4장.
  - ④ 정각 자동화: `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/action.md` 4~5단계를 **`source` 전용 push + Actions 성공 확인**으로 사전 정비. **`paused: true` 유지 — 재개 금지**.
  - ⑤ Gemini 공동 개발: `AGENTS.md` 4장에 실제 URL(`https://github.com/GoldMir-95/goldmir-95.github.io.git`) 기준 동기화·`git pull --rebase`·작업 브랜치/PR·force push 금지 규칙 추가.
  - **아직 하지 않음**: `ci/github-actions-pages` → `source` merge, 첫 자동 배포(브리프 금지). 워크플로 파일 최신본은 Pickle 토큰 `workflows` 권한 부족으로 git push 불가 → **GitHub 웹 UI로 커밋 필요**(메인 에이전트가 diff 반영).
- 그 밖에 13:24 통합 배포로 열린 기능 작업은 없다. `root-pages/source` = `c05d305`, `main` = `5ca217a` 그대로.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트`(매시 정각 업그레이드)는 **paused** 상태다
  (13:26 갱신, 마지막 실행 10:00). 재개는 사용자/메인 에이전트의 **별도 승인 전까지 금지**.

### 사용자 수동 설정 필요 (GitHub UI)

| # | 할 일 | 상태·위치 | 비고 |
|---|---|---|---|
| 1 | **Pages Source = `GitHub Actions`** | ✅ **완료**(사용자, 12-16 ~14:55 KST — API `build_type: workflow`) | `main` 브랜치 배포 중단, 기존 배포본은 유지 |
| 2 | **기본 브랜치 = `source`** | ✅ **완료**(사용자 — API `default_branch: source`) | clone·PR 기본 대상이 `source` |
| 3 | ⚠️ **`github-pages` environment 배포 허용 브랜치에 `source` 추가** | ⬜ **미완료(필수)** — **Settings → Environments → `github-pages` → Deployment branches and tags → Add deployment branch → `source`** (현재 API: `custom_branch_policies: true`, 정책 `[main]` 하나뿐) | 이 규칙이 없으면 `source` 배포 시 deploy job이 스텝 전에 `Branch "source" is not allowed to deploy to github-pages due to environment protection rules` 로 실패한다. `main` 규칙은 남겨도 됨(workflow는 source에서만 배포) |
| 4 | **워크플로 최신본 반영** (3-job 보완본) | ⬜ — Pickle GitHub App 토큰에 `workflows` 권한 없음 → **GitHub 웹 UI**로 `ci/github-actions-pages` 브랜치의 `.github/workflows/deploy-pages.yml`에 커밋 | 반영 후 해당 브랜치 push 이벤트로 build-and-test만 실행됨(배포 없음) |
| 5 | **`ci/github-actions-pages` → `source` merge** | ⬜ — PR 생성·merge(또는 fast-forward push). **사용자 승인 후에만**(AI 작업자는 대신하지 않는다) | merge(= `source` push) 시 첫 자동 배포. 3·4번을 먼저 끝낼 것 |
| 6 | **Actions 활성 상태 확인** | ⬜ 미확인(API 403) — **Settings → Actions → General** 이 "Allow all actions and reusable workflows" 인지 | 기본값이면 그대로 동작. 시크릿 등록 불필요 |

- **순서 권장**: 4(워크플로 반영) → 3(환경 정책에 `source` 추가) → 5(merge) → Actions run에서 `build-and-test`·`prepare-pages`·`deploy` 모두 success 확인 → 라이브 `curl` 200 + md5 대조.
- merge 후 첫 run이 실패하면: ① 환경 정책에 `source` 가 들어갔는지 확인 → 해당 run **Re-run failed jobs** ② 그래도 안 되면 `AGENTS.md` 4장 롤백(긴급 시 Settings → Pages → Source → Deploy from a branch → `main` / `(root)` — `5ca217a` 재빌드).

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
| 0 | **CI 전환 마무리** | 위 수동 설정 3·4번 → `ci/github-actions-pages` → `source` merge → 첫 자동 배포 확인(`build-and-test`·`prepare-pages`·`deploy` success, 라이브 `/ko/` md5 = `dist/ko/index.html`). 정각 자동화 재개는 별도 승인 후 |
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
8. **CI 워크플로(`.github/workflows/deploy-pages.yml`)** 는 Pickle 토큰에 `workflows` 권한이 없어 git push 불가(웹 UI로만 수정). 정각 자동화의 `git reset -- .github` 때문에 자동화 커밋에도 실리지 않는다. `prepare-pages`/`deploy`의 `if: github.ref == 'refs/heads/source' ...` 조건은 절대 풀지 않는다.
9. **`github-pages` environment 배포 허용 브랜치가 `main` 하나뿐**(12-16 15:00 실측) — `source` 추가 전에는 deploy job이 environment protection rule로 실패한다.
10. `configure-pages@v5` 는 `enablement: false`(기본·명시)일 때 **Pages read** 만 필요하다(쓰기 아님). `upload-artifact@v4` 는 `include-hidden-files: true` 가 없으면 `dist/.nojekyll` 이 누락된다.

## 6. 빌드·테스트 결과 (15:05 KST, CI 브랜치에서 검증)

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

1. **브랜치**: 작업 기준은 **`source`**(현재 기본 브랜치). 최신 `source` 위에서 작업 브랜치(`ci/*`·`feat/*`·`fix/*`·`docs/*`)를 만들어 커밋·push하고 PR(또는 fast-forward)로 반영한다. **`main` 은 롤백 기준 `5ca217a` 아카이브 — 건드리지 않는다.** `deploy-root` 도 이제 배포에 쓰지 않는다.
2. **리모트**: 작업 전 `git remote -v`로 실제 URL을 확인한다. 운영 저장소는 `https://github.com/GoldMir-95/goldmir-95.github.io.git` 뿐이다(이 작업환경 별칭 `root-pages`, 다른 환경에서는 `origin` 등일 수 있음). `git fetch "$REPO_URL" source && git pull --rebase "$REPO_URL" source` 로 동기화. **다른 AI의 커밋을 force push로 덮지 말 것.**
3. **커밋 단위**: 소스 변경과 `dist/` 변경을 **같은 커밋**에 넣는다(`dist/` 는 저장소에 커밋하는 산출물).
4. **배포하지 말고 멈춰야 하는 경우**: 검사 오류가 0이 아닐 때, 라이브 대조(md5)가 어긋날 때, 허브 390px 오버플로가 0이 아닐 때, 그리고 **사용자 승인 없는 `source` merge·첫 자동 배포**.
5. **언어**: registry 게임·가이드·정책은 3개 언어가 모두 차야 빌드가 통과. 허브(한국어)를 3개 언어로 옮기는 것은 별도 결정 사항.
6. **수치의 출처**: 새 수치는 `source_url` + `verified_at` 없이는 커밋하지 않는다. 확인되지 않은 값은 "미확인"으로 남긴다.
7. **노출 금지**: API 키·토큰·개인 연락처를 문서/코드/커밋에 넣지 않는다. `config.json` 의 문의 주소는 사이트에 공개되는 값이므로
   문서에는 주소를 복사하지 말고 "`config.json` 의 `contact_email`" 로 지칭한다.
8. **검수 기준**: 1280px · 390px 두 폭에서 `scrollWidth === clientWidth`, 콘솔 에러 0, 이미지 깨짐 0.
   캐시버스터 `?v=<배포커밋>` 를 붙여 확인한다.
9. **기존 대화·메모리와 충돌하면**: 저장소·라이브가 최신이다. 이 문서의 수치도 빌드 로그로 다시 확인할 수 있다.

## 8. 5분 만에 첫 커밋까지 (복붙용 — 리모트 별칭에 의존하지 않음)

```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git   # git remote -v 로 확인한 실제 URL
git clone --branch source "$REPO_URL" gmeta-hub && cd gmeta-hub   # 기본 브랜치도 source
# 이미 클론이 있으면:
# git fetch "$REPO_URL" source && git checkout -B ci/<목적> "$REPO_URL/source"

python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
#   … 수정 …
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
git add -A && git commit -m "fix: …"                              # dist/ 포함
git fetch "$REPO_URL" source && git rebase "$REPO_URL/source"    # 다른 AI 커밋 위에 rebase (충돌 시 내 커밋만 해결)
git push "$REPO_URL" HEAD:ci/<목적>                                # 작업 브랜치 push → build-and-test만 실행
# source 반영은 PR merge(또는 fast-forward push) — 사용자 승인 후
# source 에 push 되면 Actions가 build-and-test → prepare-pages → deploy 로 자동 배포
```
