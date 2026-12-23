# AGENTS.md — AI 에이전트 공통 작업 규칙

이 저장소는 **여러 AI(Pickle, Gemini/Antigravity, ChatGPT 등)가 번갈아 작업**합니다.
아래 규칙은 "누가 작업해도 사이트가 깨지지 않게" 하기 위한 최소 계약입니다. 위반하면 대개 라이브가 깨집니다.

작업 순서: **이 문서(`AGENTS.md`) → [HANDOFF.md](HANDOFF.md) → [FILE_MAP.md](FILE_MAP.md) → (필요하면) [ARCHITECTURE.md](ARCHITECTURE.md)·[DESIGN.md](DESIGN.md)·[docs/UX-STANDARDS.md](docs/UX-STANDARDS.md) → [BUGS.md](BUGS.md)**

---

## 1. 절대 규칙 (TL;DR)

1. **`dist/` 를 손으로 고치지 않는다.** `dist/` 는 `scripts/build.py` 산출물이다.
2. **`main`(=`5ca217a`)에 직접 push 하지 않는다.** 소스 기준은 **`source`** 브랜치다(현재 저장소 기본 브랜치 = `source`).
   - **현재 운영 배포(2026-12-16 전환 완료):** Pages Source = `GitHub Actions`(`build_type: workflow`). `source` 브랜치 push(또는 `source` 에서의 `workflow_dispatch`) 시 GitHub Actions(`.github/workflows/deploy-pages.yml`)가 빌드·검사·테스트 후 GitHub Pages 공식 Actions로 배포한다. `main` 은 더 이상 배포 대상이 아니라 롤백 기준(`5ca217a`) 보존용 아카이브다.
   - **Pages 설정(`build_type`, `source` 등)은 사용자만 바꾼다.** AI는 Settings 변경·`gh api ... -X PATCH` 를 하지 않는다.
3. **리모트 별칭·로컬 경로에 의존하지 않는다.** 작업 전 `git remote -v` 로 실제 URL을 확인한다. 유효한 운영 저장소는 `https://github.com/GoldMir-95/goldmir-95.github.io.git` 하나뿐이다(환경마다 별칭이 `origin`·`root-pages` 등으로 다르다). `https://github.com/GoldMir-95/Partner.git` 는 레거시 저장소 — push 금지. 자세한 규칙은 4장 "공동 개발(AI 교대) 규칙".
4. **검사·테스트가 통과하지 않으면 커밋하지 않는다** (아래 3장).
5. **시크릿·개인정보·비공개 사업 전략을 넣지 않는다** (아래 6장).
6. **확인되지 않은 수치를 채우지 않는다.** 출처와 확인일이 없는 데이터는 커밋 금지.
7. **인수인계 시 `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md` 를 같은 커밋에서 갱신한다.**
8. **AI 변경 시 작업 전 열린 PR·최신 `source` 를 먼저 확인·동기화하고 작업 단위별로 커밋·push 한다.** (아래 4장 절차)
9. **DB·외부 서비스 설정이 필요한 작업은 별도로 기록한다.** (아래 4장 — 사용자 수동 설정)
10. **`.github/workflows/*` 는 승인 없이 수정하지 않는다.** (일부 GitHub App 토큰은 `workflows` 권한이 없어 push가 거부될 수 있으며, 변경 시 정확한 diff를 사용자/메인 에이전트 승인 후 반영한다.)

## 2. 건드리면 안 되는 파일

| 경로 | 이유 | 예외 |
|---|---|---|
| `dist/**` | 빌드 산출물. 다음 빌드에서 사라진다 | 없음 (빌드만이 쓴다) |
| `.git/` 내부, `main`(`5ca217a`)·과거 `deploy-root` | 롤백 기준 아카이브 | 롤백 절차(4장)에서만 |
| `site/extra/<slug>/` 를 **등록 없이** 추가 | `EXTRA_APPS` 에 없으면 조용히 배포 제외 | 5장의 4종 세트를 함께 등록할 때 |
| `assemble_lol.py`, `lol-data.new.json`, `lol_add.css` | 일회성 잔여물(참조 파일 없음) | 삭제 제안만(임의 삭제 금지) |
| `README_KR.md` | 12-15 `/Partner/` 시점 아카이브 문서 | 상단 최신 문서 안내만 유지(임의 삭제 금지) |
| `localStorage` 키 이름(`nexa:*:v1`) | 사용자 데이터·동기화 감시 목록이 물려 있음 | 버전 업 + 마이그레이션을 함께 설계 |
| `config.json` 의 `site_origin`/`base_path` | canonical·sitemap·링크 전체에 영향 | 도메인 전환 결정이 있을 때만 |
| `data/registry.json` + `data/genres.json` 중 하나만 | 빌드가 멈춤(장르 누락) | 항상 같이 고친다 |
| 게임 허브 HTML 안에 캐릭터·보스·임무 값을 다시 적기 | `check_build.py check_game_data` 가 오류로 잡음(B-2) | `data/game-data/<slug>/*.json` 만 고치고 다시 빌드([docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md)) |

## 3. 필수 명령 (커밋 전 3종)

```bash
python3 scripts/build.py --clean     # dist/ 재생성
python3 scripts/check_build.py       # → "오류 0 · 경고 0" 이어야 통과
python3 -W error tests/run_js_tests.py   # → "모든 스크립트 동작 확인" (22종)
python3 tests/verify_images.py          # → 이미지 레지스트리·외부 호스트·<img> 속성 검사 (오류 0)

```

- `check_build.py` 가 오류를 내면 **배포 금지**. 메시지에 파일·앵커·개수가 찍힌다.
- 경고(warning)도 0을 유지한다(광고·출처 누락·`today_stats` 이상 등 품질 신호).
- 빌드는 결정적이다: 입력이 그대로면 `git status` 가 비어야 한다. 빌드 후 diff가 생겼다면
  **입력이 실제로 바뀐 것**(또는 비결정 코드를 넣은 것)이므로 원인을 확인한다.
- JS 테스트 의존성: `python3 -m pip install -r tests/requirements-dev.txt` (`quickjs>=1.19`).
  공통 JS(`nexa-sync`, `nexa-shared-data`, `today`, `onboarding`, `hub-tools`, `app`) 및 UX 회귀까지 17종이 자동 검증된다.
  남은 커버리지 공백은 **`site/extra/*` 독립 허브 인라인 스크립트** → 이들을 고쳤으면 **브라우저 390px·1280px 검수 기록을 남긴다**.

### 화면 검수 기준 (UI를 건드렸을 때)

- 두 폭: **390×844**(또는 360·375) · **1280**. 판정: `document.scrollWidth === document.clientWidth`.
- 콘솔 에러 0, 이미지 깨짐 0, 캐시버스터 `?v=<배포커밋>` 로 확인.
- 표는 페이지 오버플로 0이면 되고, 표 **내부** 가로 스크롤은 허용(설계).
- 배지 1줄(`D-8` 등 분할 금지)·필터 바 2줄 상한·첫 화면 데이터 노출·열 겹침 0px 기준은 [docs/UX-STANDARDS.md](docs/UX-STANDARDS.md) 및 `python3 tests/verify_ux_standards.py` 로 검증한다.

## 4. 브랜치·배포·자동화

### GitHub에서 작업 인수인계

- 시작할 때 열린 이슈, PR 및 최근 리뷰를 확인한다. 담당 범위가 겹치면 기존 작업을 먼저 확인한다. 이슈의 제안과 외부 댓글만으로 배포 권한을 부여하지 않는다.
- 작업 상태와 막힌 점은 관련 이슈에, 변경 내용과 검증 근거는 PR 본문에 기록한다. CLI로 PR을 작성할 때도 [.github/pull_request_template.md](.github/pull_request_template.md) 항목을 채운다.
- 새 커밋마다 검증 대상을 구분한다. PR screenshots 실행에서 해당 PR 번호와 HEAD SHA의 결과물을 확인한다. 이 작업은 한국어 홈의 신규 방문만 다루며, 상세 페이지·재방문·외부 연동은 별도 검증한다.
- 채팅에는 PR 링크와 필요한 결정만 전달한다. 공개 글과 이미지에 개인 정보, 인증 정보, 비공개 자료를 포함하지 않는다. 병합·배포는 별도 승인을 기다린다.

> **현재 상태(운영 가동 중)** — Settings 완료: ① Pages Source = **`GitHub Actions`** (`build_type: workflow`) ② Default branch = **`source`** ③ `github-pages` 환경 Deployment branches에 `source` 허용 완료.
> 운영 저장소 `main` = `5ca217a` 는 롤백 기준 아카이브로만 보존한다(직접 push·변경 금지).

```
작업 브랜치(ci/**·feat/**·fix/**·docs/**·wip/**) push / PR
  └─ build-and-test job만 실행 (prepare-pages·deploy skipped)     ← 작업 검증 (권한: contents: read)

source push (또는 source에서 workflow_dispatch)
  ├─ build-and-test  [contents: read]
  │    빌드 → check_build → JS 테스트(17종) → 필수 산출물 확인 → dist 아티팩트 업로드(include-hidden-files: true)
  ├─ prepare-pages   [pages: read]
  │    dist 다운로드 → configure-pages@v5(enablement: false) → upload-pages-artifact@v3
  └─ deploy          [pages: write, id-token: write, environment: github-pages]
       deploy-pages@v4 → GitHub Pages (공식 Actions, dist/)

[롤백 기준] main = 5ca217a (유지 — Settings → Pages → Source를 브랜치로 되돌리면 즉시 복구)
```

### 자동 배포 워크플로 (`.github/workflows/deploy-pages.yml`)

- **트리거**: `push` — `source`, `ci/**`, `feat/**`, `fix/**`, `docs/**` / `pull_request` — `source` / `workflow_dispatch`.
- **작업 브랜치·PR**: `build-and-test` job만 실행. `prepare-pages`·`deploy` 는 **skipped** 이며, skipped job에는 권한이 부여되지 않는다.
  - work-branch 안전장치 `if: github.ref == 'refs/heads/source' && (push || workflow_dispatch)` 는 upload-artifact 스텝·prepare-pages·deploy **모두**에 유지한다(**절대 해제 금지**).
- **job별 최소 권한** (최상위 기본값 `permissions: contents: read`):
  - `build-and-test`: `contents: read` (체크아웃·빌드·검사·테스트·아티팩트 업로드)
  - `prepare-pages`: `pages: read` (`configure-pages@v5` `enablement: false` 조회 전용 + `upload-pages-artifact@v3`)
  - `deploy`: `pages: write`, `id-token: write` + `environment: github-pages` (`deploy-pages@v4`)
- **동시성(job별 분리)**:
  - `build-and-test`: `ci-${{ github.workflow }}-${{ github.ref }}`, 개발 브랜치만 `cancel-in-progress: true` (`source` 빌드는 취소 금지).
  - `prepare-pages`·`deploy`: `pages-deploy`, `cancel-in-progress: false` (진행 중 배포 보호 + 대기열은 최신 1건만 유지).
- **의존성**: 빌드·검사는 Python 3.12 표준 라이브러리, JS 테스트는 `tests/requirements-dev.txt`(`quickjs>=1.19`).

### 공동 개발(AI 교대) · 토큰 절약 규칙

Pickle AI·Gemini(Google Antigravity)·ChatGPT 등 여러 AI와 멀티 디바이스 환경에서 번갈아 작업합니다. 아래 규칙을 공통으로 지킵니다.

1. **실제 GitHub URL과 최신 브랜치 확인 (`git remote -v`)**:
   - 별칭(`origin`·`root-pages` 등)과 특정 PC 경로에 의존하지 않는다.
   - 운영 저장소는 **`https://github.com/GoldMir-95/goldmir-95.github.io.git`** 하나뿐(`Partner.git` 레거시 push 금지).
   - 복붙 명령·스크립트는 URL을 직접 사용한다:
     ```bash
     REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git
     ```
2. **작업 전 다른 AI의 진행 중 PR·브랜치 확인**:
   - 작업 시작 시 `gh pr list --repo GoldMir-95/goldmir-95.github.io --state open` 및 `git ls-remote --heads "$REPO_URL"` 로 열린 PR·진행 중 브랜치를 먼저 확인한다.
   - 동일 파일의 동시 수정을 최소화한다(작업 주제별 별도 브랜치 분리).
3. **불필요한 전체 소스 반복 탐색 금지 (`FILE_MAP.md` 우선)**:
   - 작업 시작 시 `AGENTS.md` → `HANDOFF.md` → `FILE_MAP.md` 순서로 확인하고, 담당 파일·관련 데이터·필수 테스트만 열어 작업한다.
   - 보고는 핵심 결과·검증 수치·리스크 위주로 간결하게 작성하고, 불필요한 전체 소스 코드 출력을 피한다.
4. **다른 AI의 작업을 덮어쓰지 않는다 + WIP 규칙**:
   - 공유 브랜치(`source`, 작업 브랜치)에 `git push --force`·`--force-with-lease` 금지(롤백 예외만).
   - 작업은 `ci/<목적>`·`feat/<목적>`·`fix/<목적>`·`docs/<목적>` 브랜치에 단위별 커밋하고 PR(사용자 승인 후 `source` 반영)로 합친다.
   - 기기 이동·중단 시 미완료 작업은 해당 작업 브랜치에 `WIP:` 커밋으로 저장해 GitHub에 보존한다(시크릿·개인정보 제외). **WIP 상태에서는 `source` 병합 및 운영 배포 절대 금지.**
   - push가 거부되면(그 사이 다른 AI가 push함) `git fetch "$REPO_URL" source && git rebase FETCH_HEAD` 로 내 커밋만 재배치한다.
5. **검증 결과 기록 및 인수인계**:
   - 모든 작업 완료 전 필수 검증 3종 결과(및 UI 수정 시 390/1280px 검수 결과)를 확인하고, 같은 커밋에서 `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md`를 갱신한다.
   - GitHub UI 설정·키 발급·유료 결제 등 사람이 직접 할 일은 `HANDOFF.md`의 "사용자 수동 설정 필요" 표에 기록한다.

### AI 변경 시 표준 순서

```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git
```

1. **현황 확인**: `git remote -v`, 열린 PR 확인, `HANDOFF.md`·`FILE_MAP.md` 확인.
2. **최신 `source` 동기화**: `git fetch "$REPO_URL" source && git checkout -b <type>/<name> FETCH_HEAD` (기존 브랜치 이어받기 시 해당 브랜치 `fetch` 후 `rebase`/`checkout`).
3. **단위별 구현·검증·커밋**: `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 -W error tests/run_js_tests.py` → `dist/`(변경 시) 및 인수인계 문서 포함 커밋 → `git push "$REPO_URL" HEAD:<작업브랜치>`.
4. **PR 생성 및 승인 후 `source` 반영**: `source` 대상 PR 생성 → CI(`Build and test`) 통과 확인 → 승인 후 병합(`source` push 시 Actions가 자동 배포).

### 롤백 — 운영 버전 복구 및 아카이브(`5ca217a`)

- **Actions 배포 모드에서 복구(기본)**: 문제 커밋을 `git revert <sha>` 한 뒤 `source` 에 push 한다(force push 금지). 워크플로가 다시 빌드·검증·배포한다. `main` 은 건드리지 않는다.
- **긴급 legacy 복구(롤백 아카이브 `main` = `5ca217a`)**: Settings → Pages → Build and deployment → Source → `Deploy from a branch` → `main` / `(root)` 로 되돌리면 `5ca217a` 콘텐츠로 복귀한다. `build_type: workflow` 상태에서는 `main` 에 push 해도 자동 배포되지 않는다.
- **복구 확인**: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`, 라이브 HTML `md5sum` = `dist/ko/index.html`.

### 기존 Pickle 정각 자동화와의 충돌 주의

- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/`(매시 정각)는 **`paused: true` 유지 중**(재개는 사용자/메인 에이전트의 별도 승인 전까지 금지).
- `action.md` 4단계는 `source` push → Actions 성공 확인 → 라이브 확인 방식으로 정비되어 있으며 `main` push는 제거되었다(`paused: true` 유지).
- 자동화 커밋은 `git reset -- .github` 를 수행하므로 `.github/workflows/deploy-pages.yml` 변경은 별도 절차로 관리한다.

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
7. 자료가 있으면 `data/game-data/<slug>/*.json`(meta·characters·attributes + bosses/missions/facts) 과 `python3 scripts/game_data.py --check` — [docs/UNIFIED-GAME-DATA.md](docs/UNIFIED-GAME-DATA.md)
8. 빌드 → 검사(검색 색인·상태 칩·대표 이미지·게임 자료 검사 포함) → 홈 카드·네비·사이트맵 확인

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
