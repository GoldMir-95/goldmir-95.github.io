# NEXA — 멀티게임 정보 플랫폼 (정적 사이트)

여러 게임을 **플러그인처럼 끼워 넣는** 게임 정보 플랫폼입니다. 게임별 허브(티어표·도감·계산기·지도),
통합 도구(리딤 코드·캘린더·업데이트 피드·개인 대시보드), 3개 언어(ko/en/zh-Hant) 페이지를
**미리 빌드한 정적 HTML** 로 내보내고 GitHub Pages로 서빙합니다. 서버·DB·프레임워크가 없습니다.

| 항목 | 값 (2026-12-16 13:50 KST, 저장소 실측) |
|---|---|
| 라이브 | <https://goldmir-95.github.io/> (GitHub Pages, GitHub Actions 배포 — `source` 기준) |
| 등록 타이틀 | **게임 14종 + 플랫폼 도구 4종 = 18종** |
| 언어 | `ko` · `en` · `zh-Hant` (3개) |
| 빌드 산출물 | `dist/` **220개 파일 · 9.2MB** = 콘텐츠 24 + 가이드·정책 90 (+HTML 135개) |
| 가이드 | `data/guides/` **25편** × 3개 언어 |
| 검색 색인 | `assets/data/search-<build_id>.json` **354항목** (118 × 3언어) |
| 사이트맵 | **128 URL** · 피드 **20 item** |
| 검사·테스트 | `check_build.py` **오류 0 · 경고 0** / `run_js_tests.py` **10종 전부 통과** |
| 기술 스택 | Python 3.10+ 표준 라이브러리(빌더) · Vanilla HTML/CSS/JS · QuickJS(테스트 전용) |

> React·Next.js·Vite·npm 프로젝트가 **아닙니다.** `npm install` 이 필요 없고, 빌드는 `python3` 한 줄입니다.
> 백엔드 서버·DB·API도 없습니다. 사이트가 쓰는 유일한 네트워크 호출은 자기 검색 인덱스 JSON `fetch` 입니다.

---

## 1. 로컬에서 5분 안에 띄우기

```bash
cd gmeta-hub

python3 --version                  # 3.10 이상 (f-문자열·`X | None` 문법 사용)
python3 scripts/build.py --clean   # dist/ 생성 (config.json 의 site_origin 사용)
python3 scripts/check_build.py     # → [check] 콘텐츠 페이지 114 · HTML 135 · 오류 0 · 경고 0
python3 -m http.server -d dist 8080   # http://localhost:8080/ko/  (경로 확인용)
```

JS 테스트까지 돌리려면 (선택):

```bash
pip install -r tests/requirements-dev.txt   # quickjs>=1.19
python3 tests/run_js_tests.py               # 계산기·검색·필터·방문 기록·행동 집계 10종
```

- 빌드는 **결정적**입니다. 입력이 그대로면 `build.py --clean` 을 다시 돌려도 `git status` 가 비어 있습니다
  (커밋된 `dist/` 와 바이트 단위로 같아짐 — 2026-12-16 확인).
- 커버 키아트를 다시 그리려면 `Pillow` 가 필요합니다(`scripts/make_og.py`, `scripts/nexa_mark.py`). 빌드 자체에는 불필요.

### 환경 변수 / 인자

| 이름 | 덮어쓰는 값 | 비고 |
|---|---|---|
| `--origin` / `SITE_ORIGIN` | `config.json` 의 `site_origin` | canonical·OG·sitemap 절대 주소 |
| `--base-path` / `SITE_BASE_PATH` | `config.json` 의 `base_path` | 서브패스 배포용. 현재 라이브는 루트라 `""` |

우선순위: 인자 > 환경변수 > `config.json`.

---

## 2. 디렉터리 구조

```
gmeta-hub/
├─ config.json              사이트 주소·언어·분석/광고/소유확인 ID (시크릿 아님, 전부 공개 값)
├─ data/                    ★ 콘텐츠의 단일 소스 (여기만 고치면 페이지가 따라옴)
│  ├─ registry.json         언어별 게임 4종 (ananta·palworld-mobile·dednet·gta-6) + 모듈
│  ├─ apps.json             site/extra/ 독립 허브 14종의 이름·별칭·하위 도구·상태·표지
│  ├─ genres.json           장르 묶음 5종 + 상단 고정 바로가기(nav_quick)
│  ├─ i18n.json             플랫폼 UI 문구 3개 언어 (문자열 1,773개)
│  ├─ pages.json            소개·문의·개인정보처리방침·이용약관 본문
│  ├─ guides/*.json         가이드 25편 (파일 1개 = 1편, ko/en/zh-Hant 동시)
│  ├─ games/<slug>/         game_meta·home·characters·weapons·locations·updates·i18n
│  └─ source-labels.json    출처 라벨의 en·zh-Hant 대조표
├─ site/
│  ├─ templates/base.html   멀티언어 페이지 껍데기 (자리표시자 + 검색 오버레이 + giscus 자리)
│  ├─ static/css/           style.css(테마 토큰) · nexa-chrome.css(공통 셸)
│  ├─ static/js/            app·chrome·search·hub·hub-tools·today·onboarding·
│  │                        nexa-shared-data·nexa-sync·calculator·characters·map·genre
│  ├─ static/img/           nexa-mark.svg·favicon·og-default.png·games/<slug>.webp·silver-palace/
│  └─ extra/<slug>/index.html   ★ 독립 허브 14종 (완성된 단일 HTML, 공통 셸만 공유)
├─ scripts/
│  ├─ build.py              정적 생성기 (4,512줄) — 유일한 빌드 경로
│  ├─ check_build.py        산출물 검사 (링크·앵커·hreflang·sitemap·검색 색인·P1 불변식)
│  ├─ fetch_updates.py      게임 소식 수집 파이프라인 (수동 실행, stdlib only)
│  ├─ translate_guides.py   가이드 JSON의 ko → en/zh-Hant 번역 (Gemini, 환경변수 키 필요)
│  ├─ make_og.py            og-default.png 생성 (Pillow, 선택)
│  └─ nexa_mark.py          심볼·파비콘·터치 아이콘 생성 (Pillow, 선택)
├─ tests/run_js_tests.py    QuickJS로 실제 사이트 스크립트 실행 검증 (840줄)
├─ dist/                    ★ 빌드 결과물 — 저장소에 커밋한다(호스팅 빌드 없이 업로드)
└─ reports/last_run.json    수집 파이프라인 마지막 실행 기록
```

---

## 3. 브랜치와 배포 — **읽고 나서 손대기**

**운영 저장소는 하나 — `https://github.com/GoldMir-95/goldmir-95.github.io.git`** 입니다.
작업 환경마다 git 리모트 별칭이 다르므로(`root-pages` 일 수도, `origin` 일 수도 있음) **이름이 아니라 `git remote -v` 로 URL을 확인**하세요.

| 리모트(이 작업환경) | 주소 | 역할 |
|---|---|---|
| `root-pages` | `https://github.com/GoldMir-95/goldmir-95.github.io.git` | **운영.** `source`=전체 소스(현재 기본 브랜치), `main`=`5ca217a` 롤백 기준 아카이브 |
| `origin` | `https://github.com/GoldMir-95/Partner.git` | 12-15 이전 `/Partner/` 서브패스 배포 시절의 **레거시.** 지금 라이브와 무관 — push 금지 |

**현재 배포 방식 — GitHub Actions (2026-12-16 14:55 KST 전환됨)**

- 저장소 설정: Pages Source = **`GitHub Actions`** (`build_type: workflow`), 기본 브랜치 = **`source`**.
- `source` 브랜치 push(또는 `source` 에서 `workflow_dispatch`) → `.github/workflows/deploy-pages.yml` 가
  **`build-and-test`**(contents: read — 빌드·`check_build.py`·`run_js_tests.py`·필수 산출물 확인·`dist` 아티팩트 업로드) →
  **`prepare-pages`**(pages: read — `configure-pages@v5` `enablement: false`, `upload-pages-artifact@v3`) →
  **`deploy`**(pages: write, id-token: write, environment `github-pages` — `deploy-pages@v4`) 순서로 배포합니다.
- 작업 브랜치(`ci/**`·`feat/**`·`fix/**`·`docs/**`) push·PR 에서는 `build-and-test` 만 실행하고 `prepare-pages`·`deploy` 는 skipped 입니다(권한도 부여되지 않음).
- 동시성: `build-and-test` 는 `ci-<workflow>-<ref>` 그룹(개발 브랜치는 새 커밋 시 이전 테스트만 취소, `source` 빌드는 취소 안 함),
  `prepare-pages`·`deploy` 는 `pages-deploy` 그룹(`cancel-in-progress: false`, 진행 중 배포는 취소하지 않음). GitHub 기본 queue(single)라 대기 작업은 최신 1건만 남습니다.
- ⚠️ **첫 배포 전 사용자 설정 필요**: **Settings → Environments → `github-pages` → Deployment branches and tags → Add deployment branch → `source`**.
  현재 정책이 `main` 하나뿐이라(API 실측) 이 설정 없이 배포하면 deploy job 이 environment protection rule 로 실패합니다.
- ⚠️ `.github/workflows/*` 는 Pickle GitHub App 토큰에 `workflows` 권한이 없어 git push 가 거부됩니다 — GitHub 웹 UI 로 수정합니다.
- **롤백 기준 `main` = `5ca217a`**. Actions 배포 복구는 `git revert <sha>` → `source` push. 긴급 시 **Settings → Pages → Source → Deploy from a branch → `main` / `(root)`** 로 되돌리면 `5ca217a` 가 다시 빌드됩니다. `main` 은 push 하지 말고 보존합니다.
- 배포 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → 200, `md5sum` 으로 라이브 HTML과 `dist/ko/index.html` 대조.

| 로컬 브랜치 | 내용 | 상태 |
|---|---|---|
| `ci/github-actions-pages` | CI 워크플로·문서 (기준 `source` = `c05d305`) | 작업 브랜치 — `source` merge 전 |
| `main` | 소스 + `dist/` (로컬 기준 `c05d305`) | 과거 작업 기준. 이제 작업 기준은 `source` |
| `deploy-root` | `dist/` 미러 (커밋 메시지 `배포: …`) | `root-pages/main` 미러 — 이제 배포에는 쓰지 않음(롤백 참고용) |
| `deploy-main`, `deploy-next` | 과거 배포 미러 | 더 이상 쓰지 않음(히스토리 보존용) |
| `gh-pages` | 12-15 초기 배포본 | 레거시 |

**작업 · 반영 절차 (리모트 별칭에 의존하지 않음)**

```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git   # git remote -v 로 확인
git clone --branch source "$REPO_URL" gmeta-hub   # 기본 브랜치도 source
# 이미 클론이 있으면: git fetch "$REPO_URL" source && git checkout -B ci/<목적> "$REPO_URL/source"

# 1) 최신 source 동기화 → 작업 브랜치에서 빌드·검사·테스트 → 커밋 → 작업 브랜치 push
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
git add -A && git commit -m "feat: …"          # dist/ 변경분도 함께 커밋
git fetch "$REPO_URL" source && git rebase "$REPO_URL/source"   # 다른 AI 커밋 위에 rebase
git push "$REPO_URL" HEAD:ci/<목적>            # 작업 브랜치 push → build-and-test 만 실행

# 2) source 반영(사용자 승인 후) → PR merge(또는 fast-forward push) → Actions 가 검증 후 자동 배포
```

> ⚠️ `Partner` 저장소(`origin` 별칭) 쪽 `main`·`gh-pages` 는 **구버전**입니다. 그대로 push하면 `/Partner/` 기준으로 빌드된
> 옛 사이트가 되살아납니다. 손대지 마세요. 자세한 주의사항은 [BUGS.md](BUGS.md).

---

## 4. 무엇을 고치면 무엇이 바뀌나 (코드 수정 없이 되는 일)

| 하고 싶은 일 | 고칠 파일 | 자동으로 따라오는 것 |
|---|---|---|
| 가이드 1편 추가 | `data/guides/<slug>.json` | 3개 언어 페이지·목록·검색·sitemap·feed·허브 카드 |
| 언어별 게임 추가 | `data/games/<slug>/` + `data/registry.json` + `data/genres.json` | `/{lang}/{slug}/`(+모듈 페이지)·검색·사이트맵·바로가기 |
| 독립 허브 추가 | `site/extra/<slug>/index.html` + `build.py` 의 `EXTRA_APPS` + `apps.json` + `genres.json` + `i18n.json` | `dist/<slug>/`·홈 카드·검색·네비·사이트맵 |
| 정책 페이지 문구 | `data/pages.json` | about·contact·privacy·terms 3개 언어 |
| 광고/분석 ID | `config.json` | `ads.txt`·스크립트 삽입 여부 |
| 장르 묶음·상단 바로가기 | `data/genres.json` | 상단 드롭다운·홈 장르 필터·카드 장르 칩 |

정확한 절차와 함정은 [ARCHITECTURE.md](ARCHITECTURE.md) 6장, 새 게임·허브 체크리스트는 [AGENTS.md](AGENTS.md)에 있습니다.

---

## 5. 문서 지도

| 문서 | 무엇을 담고 있나 | 언제 읽나 |
|---|---|---|
| [PROJECT.md](PROJECT.md) | 서비스 정의, 14+4 타이틀 목록, 지원 언어, 제품 원칙 | 처음 합류했을 때 |
| [ARCHITECTURE.md](ARCHITECTURE.md) | 빌드 파이프라인, 데이터 흐름, 검색 색인, 탭 간 동기화, localStorage 키 | 코드를 고치기 전 |
| [DESIGN.md](DESIGN.md) | 테마 토큰, 상단 내비, 홈 섹션 순서, 390px 규칙, 카드·에셋 원칙 | 화면을 고치기 전 |
| [ROADMAP.md](ROADMAP.md) | 1차 61점 → 2차 76점 → 3차 P1 9건, 남은 항목 우선순위 | 다음에 뭘 할지 정할 때 |
| [CHANGELOG.md](CHANGELOG.md) | 커밋 기준 주요 릴리스 이력 | 지금 상태의 근거를 볼 때 |
| [BUGS.md](BUGS.md) | 알려진 이슈·함정·손대면 안 되는 것 | 무언가 이상할 때 **먼저** |
| [HANDOFF.md](HANDOFF.md) | 완료/진행/미완료·다음 우선순위·빌드 결과 (압축본) | **작업 시작 전 1순위** |
| [AGENTS.md](AGENTS.md) | AI 에이전트 공통 작업 규칙·금지 파일·필수 명령 | 작업 시작 전 2순위 |
| `README_KR.md` | 12-15 시점의 상세 설명(배포·가이드 형식·데이터 정책) | 참고용. 일부 수치·배포 방식은 낡음 |

**AI 에이전트 진입 순서: `AGENTS.md` → `HANDOFF.md` → (필요하면) `ARCHITECTURE.md`.**

---

## 6. 데이터 원칙 (사이트가 지키는 규칙)

1. 모든 수치·날짜에는 **출처(`source_url`)와 확인일(`verified_at`)** 이 붙습니다.
2. 확인되지 않은 값은 비우거나 "미확인"으로 적습니다. 추정으로 채우지 않습니다.
3. 샘플 데이터는 화면에 "샘플"로 표시합니다.
4. 출시 전 게임 페이지에는 공식·보도로 확인된 사실만 넣습니다.
5. 광고(AdSense)는 정책에 따라 **모든 페이지 푸터에서 소개·문의·개인정보·약관**으로 나가는 링크를 유지합니다.

비공식 팬 사이트이며 각 게임 개발사·퍼블리셔와 무관하다는 고지는 모든 페이지 하단에 들어갑니다.
