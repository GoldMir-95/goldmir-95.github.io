# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-16 16:55 KST** · 라이브 `https://goldmir-95.github.io/` (GitHub Actions 첫 자동 배포 완료 `010eed5` · Run `49743905846`, 롤백 아카이브 `main` = `5ca217a`)
> 빌드 `9fd5aaa4a0` (`dist/` 무변경) · **검사 오류 0 / 경고 0** · **JS 테스트 16종 통과** · 작업 브랜치 `feat/core-regression-tests` (기준 `source` = `010eed5`, **`source` merge 전 PR**)
> Pages Source = **GitHub Actions**(`build_type: workflow`) · 기본 브랜치 = **`source`**

---

## 0. 30초 요약

- **무엇**: 18개 타이틀(게임 14 + 도구 4), 3개 언어(ko/en/zh-Hant), **정적 HTML** 게임 정보 플랫폼. 서버·DB·프레임워크 없음.
- **빌드**: `python3 scripts/build.py --clean` → `dist/` (220파일). 검사 `python3 scripts/check_build.py`, 테스트 `python3 tests/run_js_tests.py`.
- **배포(현재)**: 소스 기준 = **`source`**(기본 브랜치). `source` push → GitHub Actions `.github/workflows/deploy-pages.yml`(**`build-and-test` → `prepare-pages` → `deploy`**) → GitHub Pages 공식 Actions (첫 운영 자동 배포 Run `49743905846` 성공).
  **`main` = `5ca217a` 는 롤백 기준 아카이브** — push 금지.
- **리모트**: 실제 저장소 `https://github.com/GoldMir-95/goldmir-95.github.io.git` (**별칭에 의존하지 말고 `git remote -v`로 URL 확인**).
- **지금 상태**: 기능 개발 2차 점검 P1 9건 + GitHub Actions 자동 배포 전환 완료. 현재 `feat/core-regression-tests` 브랜치에서 공통 JS 6종 회귀 테스트(총 16종)와 `check_build.py` `today_stats` 게이트 추가 완료(PR 검토 대기). 남은 큰 덩어리는 **① 허브 인라인 JS 테스트·데이터 분리 ② 게임 허브 다국어 ③ 알림/ICS ④ 뽑기 계산기**([ROADMAP.md](ROADMAP.md) 3장).
- **주의**: `dist/`·`main` 직접 수정 금지. `.github/workflows/*` 임의 변경 금지. 허브는 단일 HTML(최대 5,011줄)이며 `site/extra/*` 인라인 JS는 여전히 자동 테스트가 없어 수정 시 **브라우저 390px·1280px 검수 필수**. ([BUGS.md](BUGS.md))

---

## 1. 완료된 작업 (최근 순)

| 시점 | 내용 | 커밋 |
|---|---|---|
| 12-16 16:55 | **공통 JS 회귀 테스트 6종 확대(10→16종) + `check_build.py` `today_stats` 게이트**: `nexa-sync`, `nexa-shared-data`, `today`, `onboarding`, `hub-tools`, `app` 자동 테스트 추가, `today_stats` 파싱 실패 vs 정상 0건 구분 검증 (`dist/` 무변경) | `feat/core-regression-tests` (PR) |
| 12-16 16:28 | **GitHub Actions 첫 운영 자동 배포 완료**: PR #1(`ci/github-actions-pages` → `source`) merge, Run `49743905846` 3-job 전부 성공 | `010eed5` |
| 12-16 15:10 | **GitHub Actions 5대 안전성 검토·보완**: 3-job 최소 권한·concurrency 분리·환경 정책·리모트 URL 협업 규칙 | `32bc587`…`3a6dc5c` |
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
| `tests/run_js_tests.py` | **확대(10→16종)** — `nexa-sync`, `nexa-shared-data`, `today`, `onboarding`, `hub-tools`, `app` 회귀 테스트 추가 |
| `scripts/check_build.py` | **`check_today_stats` 추가** — `today_stats` 원본 블록 파싱 실패·필수 데이터 누락·초기 표시값 검증(정상 0건 `[]`과 `None` 구분) |
| `.github/workflows/deploy-pages.yml` | **3-job 최소 권한 구조**: build-and-test → prepare-pages → deploy (PR #1 merge 완료, `010eed5`) |
| `AGENTS.md` `HANDOFF.md` `BUGS.md` `CHANGELOG.md` `README.md` | GitHub Actions 전환 결과·브라우저 검수 경미 이슈(B-14)·공통 JS 테스트 확대 반영 |
| `site/static/js/{nexa-shared-data,nexa-sync,today,onboarding}.js` | P1 9건 공통 스크립트(운영 코드 무변경) |

## 3. 진행 중인 작업

- **PR 검토 대기 (`feat/core-regression-tests` → `source`)**:
  - 공통 JS 6종 회귀 테스트 추가(총 16종) 및 `scripts/check_build.py` `today_stats` 게이트 추가.
  - 운영 서비스 코드·게임 데이터·디자인·`dist/`·`.github/workflows/` 무변경.
  - `source` 병합 및 운영 배포는 총괄/사용자 승인 후 진행.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트`(매시 정각 업그레이드)는 **paused** 상태 유지 중(별도 승인 전까지 재개 금지).

### 사용자 수동 설정 필요 (GitHub UI)

| # | 할 일 | 상태·위치 | 비고 |
|---|---|---|---|
| 1 | **Pages Source = `GitHub Actions`** | ✅ **완료** | `build_type: workflow` |
| 2 | **기본 브랜치 = `source`** | ✅ **완료** | `default_branch: source` |
| 3 | **`github-pages` environment `source` 허용 + PR #1 merge** | ✅ **완료** (`010eed5`, Run `49743905846` 3-job 성공) | 첫 운영 자동 배포 성공 |
| 4 | **(향후 선택) Actions Node.js 20 경고 해소** | ⬜ 비차단(경고만) — `.github/workflows/deploy-pages.yml` 의 액션 메이저 버전 업그레이드 시 | 현재 Node 24 강제 실행으로 정상 동작 |

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
| 1 | **허브 데이터 단일화·테스트 확대(로드맵 #10 잔여)** | 공통 JS 6종 완료. 남은 범위: `calendar`/`feed`/`my` 데이터 JSON 단일화 및 14개 허브 인라인 JS 테스트 |
| 2 | **`scripts/build.py` 점진적 모듈화** | `EXTRA_APPS`→`apps.json` 이관 및 `scripts/builder/` 분리(`dist/` 바이트 동등성 게이트 유지) |
| 3 | **브라우저 검수 경미 UI 수정(BUGS B-14)** | 390px 요약 칩 라벨(`/codes/`·`/calendar/`·`/my/`), `/en/` 390px 카드 문구·즐겨찾기 언어, `/my/` 초기 스크롤 오프셋 |
| 4 | **게임 허브 다국어(#20)** | 허브 14종이 한국어 단일. 1개(실팰)부터 `/{lang}/` 로 옮기는 실험 권장 |
| 5 | **ICS/알림(#13·#12)** | 캘린더 EVENTS 재사용. 서버 없는 재방문 장치로 가장 저렴 |
| 6 | **뽑기·천장 계산기(#14) · 공유 확대(#16) · 피드 관심 게임 분리(B-1)** | 천장 수치·해시 공유 패턴 기존 자산 재사용 |
| 7 | 나머지 | 행동 분석 sink(#11), 가격 비교(#17), PWA(#18), 계정(#19), 실시간 인기(#21), PRO(#22) |

## 5. 발견된 오류·함정 (요약 — 전체는 BUGS.md)

1. `/feed/` 관심 게임 수 = 즐겨찾기 + 캘린더 합산 → 즐겨찾기 변화가 숫자에 안 드러남(B-1).
2. 게임 데이터가 허브 HTML 인라인 + 가이드 JSON에 **이중 관리** → 수치 드리프트 위험(B-2).
3. `site/extra/*` 14개 허브 인라인 JS는 자동 테스트 공백(B-5 잔여).
4. 390px 브라우저 검수 경미 UI 이슈 4건 발견(B-14 — 운영 기능 차단 없음).
5. GitHub Actions Run `49743905846`에 Node.js 20 deprecated 경고 3건(비차단, 현재 Node 24로 정상 실행).
6. `README_KR.md` 구버전(B-7), 루트 미사용 파일 3종(B-8), `sitemap` `lastmod` 일괄 빌드일(B-3), `_headers` GitHub Pages 미적용(B-4).

## 6. 빌드·테스트 결과 (16:55 KST, `feat/core-regression-tests` 검증)

```
$ python3 scripts/build.py --clean
[build] 완료 — 콘텐츠 페이지 24개 (게임 4 × 언어 3), 가이드·정책 페이지 90개 (가이드 25편 × 언어 3 + 정책 5종),
        바로가기 4개, 독립 허브 14개 파일, 파일 220개, 에셋 78개 → dist/
[build] 기준 주소 https://goldmir-95.github.io/ · build id 9fd5aaa4a0 · 2026-12-16

$ python3 scripts/check_build.py
[check] 콘텐츠 페이지 114개 · HTML 135개 · 오류 0 · 경고 0  (check_today_stats 포함)

$ python3 -W error tests/run_js_tests.py
[js] 모든 스크립트 동작 확인        (16종: 기존 10종 + nexa-sync·nexa-shared-data·today·onboarding·hub-tools·app)
```

- 빌드는 **결정적**이며 `dist/` 220파일 SHA-256 비교 결과 변경 0건(`IDENTICAL_0_DIFF`).
- 변이(오류 주입) 검증: `check_build.validate_today_payload` 9/9 결함 감지(정상 빈 배열 통과), 신규 JS 테스트 6/6 회귀 감지 확인.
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
