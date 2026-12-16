# AGENTS.md — AI 에이전트 공통 작업 규칙

이 저장소는 **여러 AI(Pickle, Gemini/Antigravity, ChatGPT 등)가 번갈아 작업**합니다.
아래 규칙은 "누가 작업해도 사이트가 깨지지 않게" 하기 위한 최소 계약입니다. 위반하면 대개 라이브가 깨집니다.

작업 순서: **이 문서 → [HANDOFF.md](HANDOFF.md) → (필요하면) [ARCHITECTURE.md](ARCHITECTURE.md)·[DESIGN.md](DESIGN.md) → [BUGS.md](BUGS.md)**

---

## 1. 절대 규칙 (TL;DR)

1. **`dist/` 를 손으로 고치지 않는다.** `dist/` 는 `scripts/build.py` 산출물이다.
2. **`main`(=`5ca217a`)에 직접 push 하지 않는다.** 소스 기준은 **`source`** 브랜치다(현재 저장소 기본 브랜치 = `source`).
   - **현재 운영 배포(2026-12-16 14:55 KST 전환 완료):** Pages Source = `GitHub Actions`(`build_type: workflow`). `source` 브랜치 push(또는 `source` 에서의 `workflow_dispatch`) 시 GitHub Actions(`.github/workflows/deploy-pages.yml`)가 빌드·검사·테스트 후 GitHub Pages 공식 Actions로 배포한다. `main` 은 더 이상 배포 대상이 아니라 롤백 기준(`5ca217a`) 보존용 아카이브다.
   - **Pages 설정(`build_type`, `source` 등)은 사용자만 바꾼다.** AI는 Settings 변경·`gh api ... -X PATCH` 를 하지 않는다.
3. **리모트 별칭에 의존하지 않는다.** 작업 전 `git remote -v` 로 실제 URL을 확인한다. 유효한 저장소는 `https://github.com/GoldMir-95/goldmir-95.github.io.git` 하나뿐이다(이 작업환경의 별칭은 `root-pages` 일 뿐, 다른 AI 환경에서는 `origin` 등 이름이 다를 수 있다). `https://github.com/GoldMir-95/Partner.git` 는 레거시 저장소 — push 금지. 자세한 규칙은 4장 "공동 개발(AI 교대) 규칙".
4. **검사·테스트가 통과하지 않으면 커밋하지 않는다** (아래 3장).
5. **시크릿·개인정보를 넣지 않는다** (아래 6장).
6. **확인되지 않은 수치를 채우지 않는다.** 출처와 확인일이 없는 데이터는 커밋 금지.
7. **인수인계 시 `HANDOFF.md`·`CHANGELOG.md`·`BUGS.md` 를 같은 커밋에서 갱신한다.**
8. **AI 변경 시 반드시 최신 `source` 를 먼저 동기화하고 작업 단위별로 커밋·push 한다.** (아래 4장 절차)
9. **DB·외부 서비스 설정이 필요한 작업은 별도로 기록한다.** (아래 4장 — 사용자 수동 설정)
10. **`.github/workflows/*` 는 git push로 수정하지 못한다**(Pickle GitHub App 토큰에 `workflows` 권한 없음 → push 거부). 워크플로 변경은 정확한 diff를 메인 에이전트에 넘겨 GitHub 웹 UI로 반영한다.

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

> **현재 상태(2026-12-16 15:00 KST 실측)** — 사용자가 Settings 2건을 변경 완료: ① Pages Source = **`GitHub Actions`** (`build_type: workflow`) ② Default branch = **`source`**.
> `root-pages/main` = `5ca217a` 는 롤백 기준 아카이브로만 보존한다(직접 push·변경 금지). 현재 라이브는 이 배포본 그대로다.
> ⚠️ **첫 `source` 배포 전에 사용자가 할 설정이 하나 남아 있다**: `github-pages` 환경의 Deployment branches 정책이 **`main` 하나뿐**이다(`gh api .../environments/github-pages/deployment-branch-policies` 실측: `[{name: "main", type: "branch"}]`, `custom_branch_policies: true`, `protected_branches: false`). → **Settings → Environments → `github-pages` → Deployment branches and tags → Add deployment branch → `source`**.
> 이 규칙이 없으면 `source` push 시 `deploy` job 이 첫 스텝 전에 `Branch "source" is not allowed to deploy to github-pages due to environment protection rules` 로 실패한다(사이트는 이전 배포 유지, `build-and-test`·`prepare-pages`는 성공).

```
작업 브랜치(ci/**·feat/**·fix/**·docs/**) push / PR
  └─ build-and-test job만 실행 (prepare-pages·deploy skipped)     ← 작업 검증 (권한: contents: read)

source push (또는 source에서 workflow_dispatch)
  ├─ build-and-test  [contents: read]
  │    빌드 → check_build → JS 테스트 → 필수 산출물 확인 → dist 아티팩트 업로드(upload-artifact@v4, include-hidden-files: true)
  ├─ prepare-pages   [pages: read]
  │    dist 다운로드 → configure-pages@v5(enablement: false) → upload-pages-artifact@v3
  └─ deploy          [pages: write, id-token: write, environment: github-pages]
       deploy-pages@v4 → GitHub Pages (공식 Actions, dist/)

[롤백 기준] root-pages/main = 5ca217a (유지 — Settings → Pages → Source를 브랜치로 되돌리면 즉시 복구)
```

### 자동 배포 워크플로 (`.github/workflows/deploy-pages.yml`)

- **트리거**: `push` — `source`, `ci/**`, `feat/**`, `fix/**`, `docs/**` / `pull_request` — `source` / `workflow_dispatch`.
- **작업 브랜치·PR**: `build-and-test` job만 실행. `prepare-pages`·`deploy` 는 **skipped** 이며, skipped job에는 권한이 부여되지 않는다.
  - work-branch 안전장치 `if: github.ref == 'refs/heads/source' && (push || workflow_dispatch)` 는 upload-artifact 스텝·prepare-pages·deploy **모두**에 유지한다. 이 조건은 **절대 풀지 않는다**(PR 이벤트에서도 `github.ref` 는 `refs/pull/...` 이라 조건이 거짓).
- **`source` 브랜치 push**: 빌드 → `check_build.py` → `run_js_tests.py` → 필수 산출물 확인(`dist/ads.txt`, `sitemap.xml`, `robots.txt`, `ko/index.html`, `404.html`, `.nojekyll`) → `upload-artifact@v4`(이름 `dist`, `include-hidden-files: true` — 기본값 false 라서 `.nojekyll` 누락 방지) → `prepare-pages`가 `download-artifact@v4`로 받아 `configure-pages@v5` + `upload-pages-artifact@v3` → `deploy`가 `deploy-pages@v4`.
- **job별 최소 권한** (워크플로 최상위 기본값은 `permissions: contents: read`):

  | job | 실행 조건 | permissions | 이유 |
  |---|---|---|---|
  | `build-and-test` | 항상 | `contents: read` | 체크아웃·빌드·검사·테스트·산출물 업로드만 |
  | `prepare-pages` | `source` push/`workflow_dispatch` | `pages: read` | `configure-pages@v5`가 Pages 설정을 **조회**(GET `/repos/{owner}/{repo}/pages`)만 함. `pages: write` 불필요 |
  | `deploy` | `source` push/`workflow_dispatch` | `pages: write`, `id-token: write` + `environment: github-pages` | `deploy-pages@v4` 배포 + OIDC 검증 |

  - **`configure-pages@v5` 권한 근거**: `action.yml` 의 `enablement` 기본값은 `false`. 소스(`src/api-client.js`)에서 `enablement: false` 이면 `getPagesSite`(GET `/repos/{owner}/{repo}/pages`)만 호출한다. GitHub REST 문서상 이 조회는 **"Pages" repository permissions (read)** 로 충분하다. `enablement: true` 일 때만 `createPagesSite`(POST, `pages: write` + `administration: write`, GITHUB_TOKEN 외 별도 토큰 필요)를 호출한다 — 우리는 이미 Pages 가 켜져 있고 **`with: enablement: false` 명시**이므로 `pages: write` 는 전혀 필요 없다.
  - `upload-pages-artifact@v3` 는 내부적으로 `actions/upload-artifact@v4` 를 쓰는 composite action(아티팩트 전송은 런타임 토큰)이라 별도 `pages`·`actions` 권한이 필요 없다. `download-artifact@v4` 도 같은 run의 아티팩트를 런타임 토큰으로 받는다.
  - **`.github/workflows/*` 는 Pickle GitHub App 토큰에 `workflows` 권한이 없어 git push가 거부된다** → 워크플로 수정은 GitHub 웹 UI(또는 workflows 권한 토큰)로만 가능.
- **동시성(2026-12-16 보완 — job별 분리)**:
  - `build-and-test`: `concurrency.group: ci-${{ github.workflow }}-${{ github.ref }}`, `cancel-in-progress: ${{ github.ref != 'refs/heads/source' }}` — 개발 브랜치별 독립 그룹, 같은 개발 브랜치 새 커밋은 이전 테스트만 취소. **`source` 빌드는 취소하지 않음**.
  - `prepare-pages`·`deploy`: 둘 다 `concurrency.group: pages-deploy`, `cancel-in-progress: false` — 운영 배포 파이프라인만 전용 그룹으로 직렬화, 진행 중인 배포는 절대 취소하지 않음.
  - GitHub 기본 동작(`queue: single`): 같은 그룹에 대기 작업이 여러 개면 **오래된 대기 작업은 자동 취소되고 최신 1건만 남는다**. 대기 작업은 대기 시작 시각 기준 FIFO로 처리된다. 따라서 짧은 시간에 `source` 커밋이 여러 번 들어와도 중간 커밋의 대기 작업은 건너뛰고 **마지막 커밋이 마지막에 배포**된다(오래된 커밋이 최신 운영 버전을 덮어쓰지 않음). 대기 중인 오래된 deploy가 있어도, 그 뒤의 최신 run이 그룹에 들어오는 순간 대기 작업이 교체된다.
  - 참고: job-level concurrency에서는 워크플로 최상위 `concurrency` 키를 쓰지 않는다.
- **의존성**: 빌드·검사는 Python 3.12 표준 라이브러리만, JS 테스트는 `tests/requirements-dev.txt`(`quickjs>=1.19`)만 `pip install`.

### 공동 개발(AI 교대) 규칙 — 리모트 별칭에 의존하지 않는다

Pickle AI·Gemini(Google Antigravity)·ChatGPT 등 여러 AI가 같은 저장소를 번갈아 수정한다. 아래를 지키면 어느 환경에서 작업해도 다른 AI의 작업을 깨뜨리지 않는다.

1. **리모트 이름을 외우지 않는다 — `git remote -v` 로 URL을 확인한다.**
   - 이 작업환경: `root-pages` = `https://github.com/GoldMir-95/goldmir-95.github.io.git`(운영), `origin` = `https://github.com/GoldMir-95/Partner.git`(레거시, push 금지).
   - 다른 AI 환경에서는 운영 저장소가 `origin` 일 수도 있다. **이름이 아니라 URL로 판별한다.**
2. **복붙 명령·스크립트는 URL을 직접 쓴다** — 원격 별칭이 없어도 동작한다:
   ```bash
   REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git
   ```
3. **작업 기준은 최신 `source`** — 작업 시작 시와 반영 직전에 동기화(아래 절차). 새 클론은 `git clone --branch source "$REPO_URL"`(현재 기본 브랜치도 `source`).
4. **다른 AI의 작업을 덮어쓰지 않는다**:
   - 공유 브랜치(`source`, 작업 브랜치)에 `git push --force`·`--force-with-lease` 금지(롤백 절차 예외만).
   - 작업은 `ci/<목적>`·`feat/<목적>`·`fix/<목적>`·`docs/<목적>` 브랜치에 커밋하고 PR(또는 `source` 로 fast-forward)로 반영. 한 작업 = 한 브랜치, 이름에 목적을 남긴다.
   - push가 거부되면(그 사이 다른 AI가 push함) → `git fetch "$REPO_URL" source && git rebase "$REPO_URL/source"` → 다시 push. 커밋을 되돌리거나 남의 커밋을 지우지 않는다.
5. **`.github/workflows/*` 는 Pickle 토큰으로 push 불가** → 정확한 diff를 메인 에이전트에 넘겨 GitHub 웹 UI로 반영한다.

### AI 변경 시 지켜야 할 순서

```bash
REPO_URL=https://github.com/GoldMir-95/goldmir-95.github.io.git   # git remote -v 로 확인한 실제 URL
```

1. **최신 `source` 동기화**: `git fetch "$REPO_URL" source && git pull --rebase "$REPO_URL" source` (작업 브랜치에서; 충돌 시 내 커밋만 rebase).
2. **작업 단위별 커밋·push**: 기능 하나를 끝낼 때마다 `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` → `dist/` 포함 커밋 → `git push "$REPO_URL" HEAD:ci/<name>` (또는 해당 작업 브랜치).
3. **`source` 반영**: 준비되면 PR merge 또는 `git push "$REPO_URL" HEAD:source`(fast-forward). `source` 에 push 하면 Actions 가 빌드·검증 후 `prepare-pages` → `deploy` 로 배포한다.
4. **작업 완료 시 `HANDOFF.md` 갱신**: 0장 요약·1장 완료·3장 진행 중·4장 남은 일·6장 빌드 결과를 현재 상태로.
5. **DB·외부 서비스 설정이 필요한 작업은 별도 기록**: GitHub UI 설정·로그인·키 발급·유료 결제처럼 사람이 직접 해야 하는 일은 `HANDOFF.md` 의 **"사용자 수동 설정 필요"** 항목에 클릭 순서까지 적는다. 코드/문서만으로 끝난 것처럼 쓰지 않는다.

### 수동 legacy 배포 — **사용 중단(롤백 전용)**

Pages Source 가 `GitHub Actions` 로 바뀐 뒤로는 `deploy-root` → `main` push 배포는 쓰지 않는다. `main`(`5ca217a`)은 롤백 기준으로만 보존한다. 아래는 긴급 시 예전 방식으로 되돌릴 때의 절차다.

```bash
# 소스 반영(현재 방식 → Actions가 배포)
git push "$REPO_URL" HEAD:source

# (긴급 롤백) Settings → Pages → Build and deployment → Source → Deploy from a branch → main / (root)
#   → GitHub Pages 가 main(5ca217a = deploy-root)을 다시 빌드해 5ca217a 콘텐츠로 복귀.
#   또는 아래처럼 main 을 5ca217a 로 되돌린다:
# git push "$REPO_URL" 5ca217a:main --force-with-lease
```

- 배포 후 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`, 라이브 HTML `md5sum` = `dist/ko/index.html`.
- `build_type: workflow` 상태에서는 `main` 에 push 해도 자동 배포되지 않는다(브랜치 배포 대상이 아님).

### 롤백 — 운영 버전 `5ca217a`

- 기준: `root-pages/main` = `5ca217a` (`deploy-root`). 이 커밋은 `main` 브랜치에 유지한다. 현재 라이브도 이 배포본(12-16 04:25Z 빌드)이다.
- **Actions 배포 모드에서 복구(기본)**: 문제 커밋을 `git revert <sha>` 한 뒤 `source` 에 push 한다(또는 `source` 를 정상 커밋으로 되돌린다 — force push 없이 revert 커밋). 워크플로가 다시 빌드·검증·배포한다. `main` 은 건드리지 않는다.
- **첫 자동 배포 실패 시**: Actions run 로그에서 실패 지점을 본다.
  - `deploy` job이 스텝 없이 실패 + `not allowed to deploy to github-pages due to environment protection rules` → **Settings → Environments → github-pages → Deployment branches and tags → `source` 추가** 후 해당 run **Re-run failed jobs**(또는 `source` 에서 Actions → Run workflow).
  - `prepare-pages`에서 403 → `pages: read` 권한·토큰 확인(현재 워크플로는 부여됨).
  - `build-and-test` 실패 → 로그의 검사/테스트 오류를 고쳐 다시 commit·push.
  - 설정을 하나라도 만질 수 없으면 즉시 legacy 복구: **Settings → Pages → Source → Deploy from a branch → `main` / `(root)`** → `5ca217a` 재빌드(라이브는 그동안에도 이전 배포 유지).
- 복구 확인: `curl -s -o /dev/null -w "%{http_code}" https://goldmir-95.github.io/ko/` → `200`, `md5sum` 대조.
- 위 롤백 명령의 `--force-with-lease` 외에는 `main`·`source` 이력을 강제로 덮지 않는다.

### 기존 Pickle 정각 자동화와의 충돌 주의

- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/`(매시 정각)는 **`paused: true` 유지 중**(12-16 13:26 갱신, 마지막 실행 10:00 — 재개는 사용자/메인 에이전트의 별도 승인 전까지 금지).
- **미리 정비해 둔 내용**: `action.md` 4단계를 **`source` push만 → GitHub Actions `Build & Deploy to GitHub Pages` 실행 결과(성공) 확인 → 라이브 확인** 방식으로 수정해 두었다(5단계 포함). `main` push 단계는 삭제했다. `paused: true` 는 그대로다.
- 이 자동화 커밋은 `git reset -- .github` 를 하므로 **`.github/workflows/deploy-pages.yml` 변경은 커밋에 실리지 않는다**(파일은 유지). 워크플로 수정은 자동화와 별도로 GitHub 웹 UI로 한다.
- 자동화 push는 Actions `concurrency` 그룹 밖에서 일어난다 → `main` push는 절대 다시 넣지 않는다(이중 배포 방지).
- 자동화 재개 전에는 `action.md` 재개 조건과 현재 `source` 최신 동기화(`git fetch "$REPO_URL" source && git pull --rebase`), `paused: true` 해제는 승인 후에만.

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
