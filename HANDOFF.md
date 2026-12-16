# HANDOFF.md — 다음 AI가 30초 안에 이어받는 문서

> 최종 갱신 **2026-12-16 13:55 KST** · 라이브 `https://goldmir-95.github.io/` (배포 `5ca217a` = 로컬 `dist/` 와 md5 동일)
> 빌드 `9fd5aaa4a0` · **검사 오류 0 / 경고 0** · **JS 테스트 10종 통과** · 작업 트리 깨끗(`main` = `root-pages/source` = `47149d8`)

---

## 0. 30초 요약

- **무엇**: 18개 타이틀(게임 14 + 도구 4), 3개 언어(ko/en/zh-Hant), **정적 HTML** 게임 정보 플랫폼. 서버·DB·프레임워크 없음.
- **빌드**: `python3 scripts/build.py --clean` → `dist/` (220파일). 검사 `python3 scripts/check_build.py`, 테스트 `python3 tests/run_js_tests.py`.
- **배포**: 소스는 `root-pages/source`, 산출물은 `root-pages/main`(루트). **`origin`(Partner)은 레거시 — 건드리지 말 것.**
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

- **없음.** 13:24 통합 배포로 열린 작업은 모두 닫혔고, 작업 트리는 깨끗하다.
- `scheduled-actions/🌐-gmeta-자동-콘텐츠-업데이트`(매시 정각 업그레이드)는 **paused** 상태다
  (13:26 갱신, 마지막 실행 10:00). 재개는 사용자 결정 — 문서 작업자가 임의로 켜지 않는다.

## 4. 미완료 작업 (백로그 → 우선순위)

| 순위 | 항목 | 근거/메모 |
|---|---|---|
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

## 6. 빌드·테스트 결과 (13:44 실행)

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
