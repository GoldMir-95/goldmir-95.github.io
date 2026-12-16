# AGENTS.md — AI 에이전트 공통 작업 규칙

이 저장소는 **여러 AI(Pickle, Gemini/Antigravity, ChatGPT 등)가 번갈아 작업**합니다.
아래 규칙은 "누가 작업해도 사이트가 깨지지 않게" 하기 위한 최소 계약입니다. 위반하면 대개 라이브가 깨집니다.

작업 순서: **이 문서 → [HANDOFF.md](HANDOFF.md) → (필요하면) [ARCHITECTURE.md](ARCHITECTURE.md)·[DESIGN.md](DESIGN.md) → [BUGS.md](BUGS.md)**

---

## 1. 절대 규칙 (TL;DR)

1. **`dist/` 를 손으로 고치지 않는다.** `dist/` 는 `scripts/build.py` 산출물이다.
2. **`root-pages/main`(라이브)에 직접 push 하지 않는다.** 소스 기준은 `root-pages/source` 다.
   - **전환 후(기본):** `source` 브랜치 push 시 GitHub Actions(`.github/workflows/deploy-pages.yml`)가 빌드·검사·테스트 후 `dist/` 를 GitHub Pages 공식 Actions로 배포한다. `main` 은 더 이상 배포 대상이 아니다.
   - **전환 전(현재 운영 모드, Pages Source = `main` 브랜치 루트):** 사용자가 Settings → Pages → Build and deployment → Source 를 `GitHub Actions` 로 바꾸기 전까지는 기존 수동 절차(빌드 → `deploy-root` 미러 → `deploy-root:main` push)가 라이브를 갱신한다. 이 기간에는 `source` 에만 push 해도 라이브는 바뀌지 않는다.
3. **`origin`(=`GoldMir-95/Partner`)으로 push 하지 않는다.** 레거시 저장소다.
4. **검사·테스트가 통과하지 않으면 커밋하지 않는다** (아래 3장).
5. **시크릿·개인정보를 넣지 않는다** (아래 6장).
6. **확인되지 않은 수치를 채우지 않는다.** 출처와 확인일이 없는 데이터는 커밋 금지.
7. **인수인계 시 `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md` 를 같은 커밋에서 갱신한다.**
8. **AI 변경 시 반드시 최신 `source` 를 먼저 동기화하고 작업 단위별로 커밋·push 한다.** (아래 4장 절차)
9. **DB·외부 서비스 설정이 필요한 작업은 별도로 기록한다.** (아래 4장 — 사용자 수동 설정)

## 2. 건드리면 안 되는 파일

| 경로 | 이유 | 예외 |
|---|---|---|
| `dist/**` | 빌드 산출물. 다음 빌드에서 사라진다 | 없음 (빌드만이 쓴다) |
| `.git/` 내부, `deploy-root` 브랜치 작업 내용 | 라이브 그 자체 | 배포 절차(4장)에서만 |
| `site/extra/<slug>/` 를 **등록 없이** 추가 | `EXTRA_APPS` 에 없으면 조용히 배포 제외 | 5장의 4종 세트를 함께 등록할 때 |
| `assemble_lol.py`, `lol-data.new.json`, `lol_add.css` | 일회성 잔여물(참조 파일 없음) | 삭제 제안만 |
| `README_KR.md` | 12-15 시점 문서. 현재 사실과 다름 | 고칠 거면 README.md 로 통합 후 정리 |
| `localStorage` 키 이름(`nexa:*:v1`) | 사용자 데이터·동기화 감시 목록이 물려 있음 | 버전 업 + 마이그레이션을 함께 설계 |
| `config.json` 의 `site_origin`/`base_path` | canonical·sitemap·링크 전체에 영향 | 도메인 전환 결정이 있을 때만 |
| `data/registry.json` + `data/genres.json` 중 하나만 | 빌드가 멈춤(장르 누락) | 항상 같이 고친다 |

## 3. 필수 명령 (커밋 전 3종)

```bash
python3 scripts/build.py --clean     # dist/ 재생성
python3 scripts/check_build.py       # → "오류 0 · 경고 0" 이어야 통과
python3 tests/run_js_tests.py        # → "모든 스크립트 동작 확인" (10종)
```

- `check_build.py` 가 오류를 내면 **배포 금지**. 메시지에 파일·앵커·개수가 찍힌다.
- 경고(warning)도 0을 유지한다(광고·출처 누락 등 품질 신호).
- 빌드는 결정적이다: 입력이 그대로면 `git status` 가 비어야 한다. 빌드 후 diff가 생겼다면
  **입력이 실제로 바뀐 것**(또는 비결정 코드를 넣은 것)이므로 원인을 확인한다.
- JS 테스트 의존성: `pip install -r tests/requirements-dev.txt` (quickjs). 커버리지 공백은
  `nexa-sync.js`·`nexa-shared-data.js`·`today.js`·`onboarding.js`·`hub-tools.js`·허브 인라인 스크립트
  → 이들을 고쳤으면 **브라우저 390px·1280px 검수 기록을 남긴다**.

### 화면 검수 기준 (UI를 건드렸을 때)

- 두 폭: **390×844**(또는 375) · **1280**. 판정: `document.scrollWidth === document.clientWidth`.
- 콘솔 에러 0, 이미지 깨짐 0, 캐시버스터 `?v=<배포커밋>` 로 확인.
- 표는 페이지 오버플로 0이면 되고, 표 **내부** 가로 스크롤은 허용(설계).

## 4. 브랜치·배포·자동화

```
작업 브랜치(ci/**·feat/**·fix/**·docs/**) push/PR
  └─ build-and-test job만 실행 (deploy skipped)          ← 작업 검증
source ──(소스+dist 커밋 push)──▶ GitHub Actions deploy-pages.yml
  └─ build-and-test 통과 → deploy job → GitHub Pages (공식 Actions, dist/)

[전환 전 운영 모드]  main ──(dist 미러: deploy-root push)──▶ root-pages/main (Pages legacy 소스)
[롤백 기준]        root-pages/main = 5ca217a (유지)
```

### 자동 배포 워크플로 (`.github/workflows/deploy-pages.yml`)

- **트리거**: `push` — `source`, `ci/**`, `feat/**`, `fix/**`, `docs/**` / `pull_request` — `source` / `workflow_dispatch`.
- **작업 브랜치·PR**: `build-and-test` job만 실행하고 `deploy` job은 **skipped**. `configure-pages`·`upload-pages-artifact` 는 `source` 브랜치 push(또는 `source` 의 `workflow_dispatch`)에서만 실행한다.
  - 이 `if` 조건은 **절대 풀지 않는다**. 저장소 Pages 가 아직 브랜치(legacy) 모드여도 작업 브랜치 CI 가 실패하지 않게 하는 장치다.
- **`source` 브랜치 push**: 빌드 → `check_build.py` → `run_js_tests.py` → 필수 산출물 확인(`dist/ads.txt`, `sitemap.xml`, `robots.txt`, `ko/index.html`, `404.html`, `.nojekyll`) → Pages 아티팩트 업로드 → `deploy` job 이 `actions/deploy-pages@v4` 로 배포.
- **권한**: 워크플로 최상위 `permissions: contents: read`, `deploy` job 에만 `pages: write`·`id-token: write`.
- **동시성**: `concurrency.group: pages`, `cancel-in-progress: false` (진행 중인 배포 보호).
- **의존성**: 빌드·검사는 Python 3.12 표준 라이브러리만, JS 테스트는 `tests/requirements-dev.txt`(`quickjs>=1.19`)만 `pip install`.

### AI 변경 시 지켜야 할 순서

1. **최신 `source` 동기화**: `git fetch root-pages && git pull --rebase root-pages source` (작업 브랜치에서).
2. **작업 단위별 커밋·push**: 기능 하나를 끝낼 때마다 `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` → `dist/` 포함 커밋 → `git push root-pages HEAD:ci/<name>` (또는 해당 작업 브랜치).
3. **`source` 반영**: 준비되면 `git push root-pages HEAD:source` 또는 PR merge. `source` 에 push 하면 Actions 가 빌드·검증 후 배포한다.
4. **작업 완료 시 `HANDOFF.md` 갱신**: 0장 요약·1장 완료·3장 진행 중·4장 남은 일·6장 빌드 결과를 현재 상태로.
5. **DB·외부 서비스 설정이 필요한 작업은 별도 기록**: GitHub UI 설정·로그인·키 발급·유료 결제처럼 사람이 직접 해야 하는 일은 `HANDOFF.md` 의 **"사용자 수동 설정 필요"** 항목에 클릭 순서까지 적는다. 코드/문서만으로 끝난 것처럼 쓰지 않는다.
- 작업용 임시 브랜치는 자유롭게(예: `docs/ai-handoff-setup`, `ci/github-actions-pages`). 이름에 목적을 남긴다.

### 전환 전 수동 배포 (현재 운영 — Pages Source = `main` 브랜치/루트)

```bash
# 소스 반영
git push root-pages HEAD:source

# 배포 (전환 전에만, 승인된 경우)
git worktree add ../deploy-root deploy-root
#   dist/ 내용을 ../deploy-root 로 미러 (기존 파일 삭제 후 복사, .git 제외)
git -C ../deploy-root add -A && git -C ../deploy-root commit -m "배포: <요약>"
git push root-pages deploy-root:main
git worktree remove ../deploy-root --force
```

- 배포 커밋 메시지는 `배포: …` 로 시작한다(라이브 이력 추적용).
- 배포 후 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`,
  라이브 HTML `md5sum` = `dist/` 파일.
- **사용자가 GitHub Settings → Pages → Build and deployment → Source 를 `GitHub Actions` 로 바꾸기 전까지는 위 수동 배포가 유일한 라이브 경로다.**

### 롤백 — 운영 버전 `5ca217a`

- 기준: 현재 라이브 `root-pages/main` = `5ca217a` (`deploy-root`). 이 커밋은 `main` 브랜치에 유지한다.
- **전환 전(브랜치 모드) 즉시 복구**: `main` 을 `5ca217a` 로 되돌린다 — `git push root-pages 5ca217a:main --force-with-lease` (또는 로컬 `deploy-root` 를 `5ca217a` 로 리셋 후 push). Pages 빌드가 끝나면 라이브가 `5ca217a` 로 복구된다.
- **Actions 배포 모드에서 복구**: 문제 커밋을 `git revert <sha>` 한 뒤 `source` 에 push 한다(또는 `source` 를 정상 커밋으로 되돌린다). 워크플로가 다시 빌드·검증·배포한다. `main` 은 건드리지 않는다.
- 복구 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`, `md5sum` 대조.
- 위 롤백 명령의 `--force-with-lease` 외에는 `main`·`source` 이력을 강제로 덮지 않는다.

### 기존 Pickle 정각 자동화와의 충돌 주의

- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/`(매시 정각, 12-16 13:26부터 **paused**)는 지금도 **로컬 빌드 → `git reset -- .github` → 커밋 → `main`·`source` push** 방식이다.
- 이 자동화는 `git reset -- .github` 를 하므로 **`.github/workflows/deploy-pages.yml` 을 커밋에 포함하지 않는다**(파일이 지워지지는 않지만, 수정해도 자동화 커밋에는 실리지 않는다). 워크플로 수정은 정각 자동화가 돌지 않을 때 별도 커밋으로 push 한다.
- **Actions 배포로 완전히 전환한 뒤**에는 이 자동화의 `main` push 단계를 쓰지 않는다. 두 배포 경로가 동시에 돌면 라이브가 엇갈린다(자동화 push는 Actions의 `concurrency: pages` 밖에서 일어난다). 전환 시 `action.md` 절차를 "`source` push만 → Actions가 빌드·검증·배포"로 고쳐야 한다 — **이번 CI 작업에서는 `action.md` 를 수정하지 않았다**(사용자/메인 에이전트 결정 사항).
- 전환 전에는 정각 자동화가 재개되면 `main`·`source` 에 동시에 push 하므로, `source` push 로 인한 workflow 실행이 `deploy` 까지 가지 않도록 Pages 설정을 바꾸지 않은 채 유지한다(현재 `build_type: legacy`).

## 5. 새 콘텐츠 추가 체크리스트

### 가이드 1편

1. `data/guides/<slug>.json` 생성 (slug = 파일명, 소문자·숫자·하이픈)
2. `title`·`summary`·`sections[].title/blocks`·`faq`·`sources` 를 **ko/en/zh-Hant 3개 언어 모두** 채움
   (빈 값이면 빌드가 어느 파일의 어느 키인지 알려 주며 멈춤)
3. `sources[]` 에 `label`·`url`·`verified_at` — 없으면 경고 → 검사 실패
4. `python3 scripts/build.py --clean` → 새 가이드의 3개 언어 페이지·목록·검색·sitemap·feed 자동 반영
5. 허브 가이드 카드(예: 실팰)에 넣으려면 해당 `site/extra/<slug>/index.html` 의 가이드 배열과 `ItemList` JSON-LD 도 함께 수정

### 새 게임(언어별, `registry` 경로)

1. `data/games/<slug>/game_meta.json` (titles 3언어·status·developer·card·tagline)
2. `data/registry.json` 에 항목 추가(status·modules·theme·search_keywords·data_dir)
3. `data/genres.json` 해당 장르에 `{"slug": "<slug>"}` **반드시**
4. 모듈을 켤 때 필요한 파일(`characters.json`/`weapons.json`/`locations.json`) 존재 확인
5. 빌드 → 검사 → 사이트맵·검색 색인에 포함됐는지 확인

### 새 독립 허브(`site/extra/`)

1. `site/extra/<slug>/index.html` (자체 `<style>`·`<script>`, `{{NAV}}`·`{{BASE}}`·`{{ORIGIN}}`·`{{BUILD_ID}}` 사용)
2. `scripts/build.py` `EXTRA_APPS` 에 `{lang, sitemap, label_key, title_en, accent, mark, mods[], release(_note_key)}`
3. `data/apps.json` 에 `name{3언어}·image·states·since·updated·aliases[]·tools[]`
4. `data/genres.json` 에 `{"slug": "<slug>"}`
5. `data/i18n.json` 에 `nav.<slug>`·`hub.<slug>.*`·`hub.<slug>.mod.*` (3언어)
6. 표지 `site/static/img/games/<slug>.webp` (720×405)
7. 빌드 → 검사(검색 색인·상태 칩·대표 이미지 검사 포함) → 홈 카드·네비·사이트맵 확인

## 6. 시크릿·개인정보·공개 범위

- **이 저장소는 공개**입니다. 커밋·문서·코드는 누구나 봅니다.
- 금지: API 키·토큰·비밀번호·인증서, 개인 연락처(전화·개인 메일), 실명이 들어간 개인 메모,
  내부 사업 계획·매출 목표.
- `config.json` 의 `contact_email` 은 **사이트에 공개되는 문의 주소**로 의도된 값입니다. 문서에서는 값을 복사하지 말고
  "`config.json` 의 `contact_email`" 로 지칭합니다.
- AdSense 게시자 ID(`ads.txt`·`config.json`)는 공개 값이라 그대로 둡니다.
- 번역·요약에 외부 AI를 쓸 때 키는 **환경변수**(`GEMINI_API_KEY`)로만 넘기고 파일에 쓰지 않습니다.
  로그·커밋 메시지에도 키가 찍히지 않게 합니다.

## 7. 데이터 품질 규칙 (위반 시 검사 실패 또는 사실상 반려)

1. 모든 수치·일정에 `source_url` + `verified_at`.
2. 확인 불가는 **비우거나 "미확인"**. 추정치를 사실처럼 쓰지 않는다.
3. 만료 시각이 공지되지 않은 코드에 **분 단위 카운트다운 금지** — "내일 만료 예정 · 시각 미공지".
4. 같은 수치를 두 곳에 적지 않는다 → 공용 파일(`nexa-shared-data.js`) 또는 빌드 데이터로 단일화.
5. 확인 시각을 화면에 적는다(`KST · YYYY-MM-DD HH:MM 확인`) — 여러 화면의 시각이 어긋나면 정합성 버그.
6. 샘플 데이터는 "샘플"로 표시.
7. en/zh 페이지에 한국어 잔재 0자(출처 라벨은 `data/source-labels.json` 사용, 태그는 영문 slug).

## 8. 인수인계 규칙 (작업을 마칠 때)

같은 커밋에서 아래를 갱신하고, 보고에 **커밋 해시·검사 결과·배포 여부**를 남긴다. 사람이 GitHub UI·외부 서비스에서 직접 해야 하는 설정은 `HANDOFF.md` 의 **"사용자 수동 설정 필요"** 표에 적는다.

| 문서 | 무엇을 |
|---|---|
| `HANDOFF.md` | 0장 요약·1장 완료·3장 진행 중·4장 남은 일·5장 오류·6장 빌드 결과를 **현재 상태로** |
| `CHANGELOG.md` | 날짜·시각·커밋·한 줄 요약 (+ 배포 커밋) |
| `BUGS.md` | 새로 발견한 이슈(재현 조건·근거 파일)·해결한 항목 표시 |

## 9. 자주 하는 실수 (실제 발생 사례)

| 실수 | 결과 | 예방 |
|---|---|---|
| `dist/` 만 고치고 커밋 | 다음 빌드에서 사라짐 | 원본 수정 → 빌드 |
| `EXTRA_APPS` 등록 없이 허브 폴더 추가 | 배포 안 됨("건너뜁니다" 안내) | 5장 4종 세트 |
| `genres.json` 누락 | 빌드 중단 | registry 수정과 같이 |
| `1fr` 그리드 | 390px에서 컬럼 552px → 가로 스크롤 | `minmax(0,1fr)` |
| 긴 표를 `data--fit` 로 축소 | `Fulme n` 처럼 글자 쪼개짐 | 스택(`data--matrix`) 또는 내부 스크롤 |
| 화면마다 수치를 따로 하드코딩 | 코드 34 vs 11, 숙제 0/33 vs 33/33 같은 불일치 | 단일 소스 + `check_build` |
| `search.json` 경로 고정 참조 | 매 빌드마다 파일명이 바뀌어 404 | `<meta name="search-index">` 사용 |
| 확인 시각 일부만 갱신 | 같은 페이지에 04:00·10:00 혼재 | 기준 시각을 한 번에 치환(grep으로 전수 확인) |
