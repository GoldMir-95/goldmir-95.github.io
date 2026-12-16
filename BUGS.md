# BUGS.md — 알려진 이슈 · 함정 · 손대면 안 되는 것

마지막 확인: 2026-12-16 15:05 KST. 여기 적힌 것은 코드·라이브·git 상태를 직접 확인한 사실입니다.
"검증 필요"라고 적힌 항목은 아직 재현·수정하지 않은 **후보** 입니다.

---

## 0. 먼저 읽기 — 손대면 사이트가 깨지는 것

| 하지 말 것 | 이유 | 대신 |
|---|---|---|
| `dist/` 안의 HTML/CSS/JS 직접 수정 | 다음 `build.py --clean` 에서 전부 사라짐. `dist/` 는 산출물 | 원본(`data/`, `site/`, `scripts/`)을 고치고 다시 빌드 |
| `main`(`5ca217a`)에 직접 push·변경 | `main` 은 **롤백 기준 아카이브**(`5ca217a` 빌드 결과물)다. 소스나 낡은 dist를 올리면 복구 수단이 사라진다. 현재 Pages는 `workflow` 모드라 `main` push로는 배포되지도 않는다 | `source` 에만 반영 → Actions가 배포. `main` 은 그대로 보존 |
| `https://github.com/GoldMir-95/Partner.git`(`origin` 별칭)으로 push | 레거시 저장소. `/Partner/` 서브패스 기준 구버전이 되살아남 | 작업 전 `git remote -v`로 URL 확인 — `https://github.com/GoldMir-95/goldmir-95.github.io.git` 에만 push(별칭은 환경마다 다름) |
| `scripts/assemble_lol.py` 실행 | 일회성 재조립 스크립트. 참조하는 `lol_body.new.html` 이 저장소에 **없음** → `SystemExit` | LoL 허브는 `site/extra/lol/index.html` 을 직접 수정 |
| `site/extra/<slug>/` 폴더만 추가하고 빌드 | `EXTRA_APPS` 에 없으면 "건너뜁니다" 안내만 남고 배포 안 됨 | `EXTRA_APPS`+`apps.json`+`genres.json`+`i18n.json` 4종 세트 등록([AGENTS.md](AGENTS.md)) |
| `data/registry.json` 에 게임 추가하고 `genres.json` 방치 | 빌드가 **멈춤**(장르 없는 게임) | 두 파일을 같은 커밋에서 |
| 검색 인덱스 URL 하드코딩 | 파일명이 `search-<build_id>.json` 으로 매 빌드마다 바뀜 | `<meta name="search-index">` 를 읽기 |
| `localStorage` 키 이름 변경(예: `nexa:favs:v1` → v2) | 사용자 저장 데이터가 끊기고 `nexa-sync` 감시 목록과 어긋남 | 새 키를 병행 기록하고 이전 후 마이그레이션 경로 유지 |

---

## 1. 열린 이슈 (우선순위 순)

### B-1. `/feed/` 관심 게임 수가 "즐겨찾기 + 캘린더" 합산이다 — **회귀 테스트 필요**
- 증상: 즐겨찾기만 추가해도 피드의 `관심 게임 N개` 숫자가 늘지 않는다. 캘린더에서 관심 게임을 켜야 바뀐다.
- 근거: `feed/index.html` 이 `nexa:favs:v1` 과 `nexa:cal:games` 를 함께 읽는다(12-16 13:20 검수 기록).
- 판단: 의도일 수도 있으나 **사용자는 즐겨찾기를 "내 게임"으로 인식**하므로 숫자가 안 움직이면 버그로 보인다.
- 할 일: 표기를 `관심 게임 N개 (즐겨찾기 X · 캘린더 Y)` 로 분리하거나, 즐겨찾기만 세는 회귀 테스트를 추가.

### B-2. 게임별 데이터가 허브 HTML 안 인라인 JSON·JS 상수로 흩어져 있다
- 예: 실버 팰리스 `ROSTER`·`BOSS_RESIST`·게이트/보스 표가 `site/extra/silver-palace/index.html`(5,011줄) 안에,
  LoL·포켓몬·TFT·메이플·슬더스2도 각 `index.html` 의 `<script type="application/json">` 블록에.
  같은 수치가 `data/guides/*.json` 본문에도 있어 **이중 관리** 상태.
- 위험: 가이드만 고치고 허브를 안 고치면 화면 간 수치가 갈라진다(실제로 '읽기 시간 12분→18분',
  '무료 캐릭터 3명→6명' 같은 드리프트가 있었다).
- 할 일: 리딤 코드처럼 `site/static/js/nexa-shared-data.js` 패턴으로 게임별 데이터 JSON을 밖으로 빼고
  허브·가이드 빌드가 같은 파일을 읽게 한다(로드맵 #10).

### B-3. sitemap `lastmod` 가 모든 URL에서 빌드 날짜
- `Site.build_sitemap()` 이 `<lastmod>{build_date}</lastmod>` 를 전 항목에 쓴다. 가이드 `updated_at` 을 쓰지 않는다.
- 영향: 검색엔진에 "언제 바뀌었는지" 신호가 없음(순위에 불리할 수 있지만 오류는 아님).
- 할 일: 가이드는 `updated_at`, 허브는 데이터 확인일을 쓰도록 항목별 lastmod 계산.

### B-4. `_headers` 는 GitHub Pages 에서 효력이 없다
- `dist/_headers` 는 Cloudflare Pages·Netlify 규약. 현재 호스팅(GitHub Pages)은 무시한다.
- 캐시·보안 헤더를 실제로 적용하려면 Cloudflare Pages 로 옮기거나 메타 태그/CSP를 HTML에 넣어야 한다.

### B-5. 자동 테스트 공백 — 공통 JS 6종·UX 회귀 해소(2026-12-16), 허브 인라인 JS 잔여
- `tests/run_js_tests.py` 는 기존 10종 + 공통 JS 6종 + UX 회귀 1종으로 **총 17종** 확대되었고, `scripts/check_build.py` 에 `check_today_stats` 게이트가 추가됐다.
- **남은 테스트 공백**: `site/extra/*` 14개 허브의 인라인 스크립트 전체.
- 허브 인라인 스크립트를 고치면 **브라우저에서 직접** 확인해야 한다(최소 390px·1280px 두 폭, 콘솔 에러 0).

### B-6. 콘텐츠 신선도가 수동이다
- `scripts/fetch_updates.py` 는 살아 있지만 **마지막 실행 기록이 2026-12-03**(`reports/last_run.json`)이고,
  과거 매일 06:00 자동 수집 워크플로(`auto-update.yml`)는 저장소에 없다.
- 코드·일정·피드의 "확인 시각"은 사람이(또는 정각 작업이) 손으로 올린다. 화면마다 시각이 어긋난 사고가 반복됐다
  (04시·10시 혼재). 로드맵 #10의 자동 검증이 필요한 이유.

### B-7. `README_KR.md` 아카이브화 안내 추가(2026-12-16)
- 이 문서는 12-15 `/Partner/` 시점 기준이라 현재 구조와 다르다(페이지 75개, 가이드 6편 등).
- 삭제하지 않고 상단에 최신 기준 문서(`AGENTS.md`·`HANDOFF.md`·`FILE_MAP.md`·`README.md`) 안내 배너를 추가해 오인을 방지했다.

### B-8. 루트 잔여 파일 2개 (빌드 미참조)
- `lol-data.new.json`(57KB), `lol_add.css`(7.5KB) — `assemble_lol.py` 전용이었고 빌드에서 참조하지 않는다.
  삭제해도 사이트에 영향 없음. 히스토리 보존 목적으로 남아 있음.

### B-9. 번역 파이프라인은 키가 있어야 돈다
- `scripts/translate_guides.py` 는 `GEMINI_API_KEY` 환경변수가 없거나 빈 값이면 403으로 실패한다
  (12-16 04:00~10:00 사이 실제로 발생 → 수동 번역으로 대체).
- 수동 번역 후에는 `check_build.py` 의 한국어 잔재 검사(en/zh 페이지에 한글 0자)를 통과해야 한다.
  태그는 영문 slug 형식으로 넣어야 검사에 걸리지 않는다.

### B-10. 좁은 표를 `data--fit` 로 억지로 맞추면 글자가 쪼개진다
- 390px 실측에서 `Fulme n` 처럼 단어 중간이 끊긴 사례가 있어 fit을 되돌린 이력이 있다(12-16 04:00).
- 규칙: 열이 많은 표는 **카드형 스택(`data--matrix`+`data-label`)** 또는 **내부 가로 스크롤**을 선택하고,
  페이지 전체 가로 오버플로만 0으로 만든다(`scrollWidth === clientWidth`).

### B-11. 정각 자동 개발 스케줄이 **일시정지(paused)** 상태다
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트/action.md` 의 frontmatter 가 `paused: true`
  (2026-12-16 13:26 갱신). 마지막 실행 기록은 2026-12-16 10:00(KST).
- 2026-12-16 CI 보완에서 `action.md` 4~5단계를 **`source` 브랜치에만 push → GitHub Actions `Build & Deploy to GitHub Pages` 성공 확인 → 라이브 확인** 방식으로 미리 정비했다(`main` push 문구 삭제). **`paused: true` 는 그대로 유지**.
- 이 상태에서는 매시 업그레이드가 돌지 않는다. 재개 여부·시점은 **사용자(또는 메인 에이전트)의 별도 승인 사항**이며,
  문서 작업자가 임의로 되돌리지 않는다.

### B-12. 레거시 리모트 상태 (정보)
- `origin/main` = `e0715e8`(12-16 08:14) 로컬 `main` 보다 4커밋 뒤. `origin/gh-pages` = `653bcbb`(12-15 10:15),
  `/Partner/` 서브패스 빌드. 둘 다 현재 라이브와 무관하며 **동기화하지 않는다**.
- `deploy-main` 로컬 브랜치도 `root-pages/main` 을 추적하도록 설정돼 있고, `deploy-next`·`gh-pages` 는 추적이 없다.
  이름이 비슷해 혼동하기 쉬우므로 **배포는 `deploy-root` 만** 쓴다.

### B-13. 해결됨(2026-12-16, `010eed5` · Run `49743905846`) — GitHub Actions 배포 전환 완료
- PR #1(`ci/github-actions-pages` → `source`) 병합 및 `github-pages` 환경 `source` 허용 후 첫 운영 자동 배포(3-job: `build-and-test` → `prepare-pages` → `deploy`) 성공. `.nojekyll` 포함 확인 완료. `main` = `5ca217a` 롤백 아카이브 유지.
- **비차단 참고(경고)**: Run `49743905846` 3개 job 모두에 `Node.js 20 is deprecated`(actions/checkout@v4, setup-python@v5, upload/download-artifact@v4, configure-pages@v5, deploy-pages@v4 → 현재 Node.js 24 강제 실행) 경고가 출력됨. 추후 워크플로 액션 버전 업그레이드 권장.

### B-14. 해결됨(2026-12-16, PR #3 `a8a0d1f` · Run `49757267029` 운영 배포 완료) — 010eed5 빌드 390px·1280px 브라우저 검수 경미 UI 이슈 4건
- 4개 항목 모두 수정 및 360·390·768·1280·1920px·다크/라이트 모드·뒤로가기 스크롤 복원·자동 회귀 테스트(`run_ux_regressions` #17) 검증 후 운영 배포 완료:
  1. **390px 요약 칩 게임명 미표시** → `nexa-chrome.css` `≤520px` `.nx-strip-art li` `font-size: 0` 제거·줄바꿈 적용.
  2. **`/en/` 390px 카드 문구 말줄임 & 즐겨찾기 언어** → `style.css` `.today-label` 줄바꿈 허용 + `hub.js` 현재 페이지 언어(`ko`/`en`/`zh-Hant`) 이름·링크 동적 해석(`localStorage` 호환 유지).
  3. **`/my/` 초기 해시 스크롤 오프셋** → `/my/`(및 `/codes/`·`/calendar/`) `setTab(name, skipHash)`·`/my/` `hashchange`·`.nx-tab scroll-margin-top` 적용(브라우저 기본 `scrollRestoration="auto"` 뒤로가기 스크롤 복원 유지).
  4. **`/lol/` 챔피언 썸네일 외부 CDN 의존** → `lol/index.html`에 capture-phase `error` 대체 UI(`.lol-img-fb` 모노그램 배지) 추가(정상 환경은 기존 이미지 유지).

### B-15. 미해결(2026-12-16 업무 008-A 브라우저 실측 재현) — 6개 독립 게임 허브 뒤로가기·새로고침 시 스크롤 위치 소실
- **대상**: `site/extra/{lol,pokemon,maplestory,arc-raiders,tft,sts2}/index.html` (6개 허브 전부)
- **검증 환경**: Playwright Chromium · 로컬 `dist/`(`a8a0d1f`) · 390px 및 1280px
- **정상 확인 항목**:
  - 최초 진입 위치: 6개 모두 `scrollY = 0`, `overflowX = 0`, 고정 헤더(`.nx-top` + `.nx-tabbar` 하단 `112px`) 아래에 `h1` 위치(`146~160px`, **가려짐 없음**).
  - 해시 URL 직접 진입(`#tab-augments`, `#tab-type`, `#tab-boss`, `#tab-planner`, `#tab-items`, `#tab-builds`): 해당 탭 활성화, `scrollY = 0`, **가려짐 없음**.
  - 탭 전환 및 새로고침 시 선택한 탭(`aria-selected="true"`·URL 해시) 유지.
- **실제 재현된 결함**:
  1. **다른 페이지 이동 후 뒤로가기**: 6개 허브 모두 390px·1280px에서 `y=600` 스크롤 → `/ko/` 이동 → 브라우저 뒤로가기 시 스크롤이 **`600 → 0`**으로 초기화됨.
  2. **탭 전환 후 스크롤 상태에서 새로고침**: 6개 허브 모두 `y=450` 스크롤 후 새로고침 시 **`450 → 0`**으로 초기화됨.
- **원인**: 각 허브 인라인 스크립트가 `history.scrollRestoration = 'manual'`을 설정하고 초기 진입 시 기본 `#tab-*` 해시를 URL에 기록한 뒤 `resetTop()`에서 `window.scrollTo(0, 0)`을 실행함.
- **처리**: 업무 008-A는 점검·기록까지만 수행(운영 코드 미수정). 업무 008-B에서 `/my/`·`/codes/`·`/calendar/` 패턴(`skipHash` + 기본 `scrollRestoration="auto"`) 적용 예정.

---

## 2. 증상별 빠른 진단

| 증상 | 먼저 볼 것 |
|---|---|
| 빌드가 `die(...)` 로 멈춤 | 메시지에 파일·키가 찍힌다. 대부분 3언어 누락(`require_langs`)·`genres.json` 누락·slug 중복 |
| `check_build.py` 오류 | ① 예상 밖 HTML(EXTRA_APPS 미등록) ② 내부 링크·앵커 404 ③ 상태 칩 개수 ④ 검색 색인 누락 ⑤ 이미지 경로 |
| 새 허브가 404 | `EXTRA_APPS` 등록 여부 → `dist/<slug>/index.html` 존재 여부 → 사이트맵 |
| 홈 카드에 표지가 안 나옴 | `site/static/img/games/<slug>.webp` 존재 여부(없으면 글자 마크 타일로 대체됨) |
| 검색에서 안 잡힘 | `apps.json` 의 `aliases`/`tools[].aliases`, `GAME_SEARCH_ALIASES`, 색인 354항목 확인 |
| 즐겨찾기가 탭 간에 안 맞음 | `nexa-sync.js` 로드 여부, 감시 키 목록, `storage` 이벤트(같은 오리진) |
| 숫자가 화면마다 다름 | 단일 소스(`nexa-shared-data.js`)를 읽는지, 하드코딩된 수치가 남았는지 |
| 모바일에서 가로 스크롤 | `1fr` → `minmax(0,1fr)`, 표가 `.table-wrap` 안에 있는지, `scrollWidth===clientWidth` 실측 |
| 라이브가 로컬과 다름 | 배포 커밋 해시와 `?v=` 캐시버스터, md5 대조 |

## 3. 이 문서의 갱신 규칙

- 이슈를 **고쳤으면 항목을 지우지 말고 "해결됨(날짜·커밋)"으로 바꿔 남긴다**(같은 실수 반복 방지).
- 새 이슈는 **재현 조건 + 근거 파일/줄 + 영향 범위**를 함께 적는다.
- 추측은 "후보"로 표시하고, 확인되면 사실로 승격한다.
