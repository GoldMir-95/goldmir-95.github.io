# 108-A — PR #185·#186 통합 전 정합성 점검 · 핵심 게임 최신성·쿠폰 정기 점검 (2026-12-24 저녁)

> 108-A · 2026-12-24 18:56~19:20 KST · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/108a-pr-check-and-coupon-refresh`
> 읽기 전용 통합 점검(임시 detached 워크트리, 검증 후 삭제) · #185/#186 브랜치 수정 없음 · 병합·운영 배포 없음
> **이번 작업의 코드·데이터 수정: 0건** — 이 문서 1개만 추가. 쿠폰 SSOT(활성 38 · 만료 37)는 107-A 18:30 KST 스냅샷과 동일하며 12-24 저녁 공식 출처 재확인에서도 실제 변동이 없었습니다(2장).

---

## 1. PR #185(107-A) · PR #186(107-B) 통합 전 정합성 점검

### 1.1 기준 상태 (2026-12-24 18:57 KST, `origin/source` fetch 후)

| PR | 브랜치 | HEAD | base(공통) | 변경 파일 | GitHub mergeable | CI (head) |
|---|---|---|---|---|---|---|
| #185 `[Pickle][107-A]` 쿠폰 출처·상태 일관성·config/SEO·레거시 테스트 | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f` | `4a7389f6` | 14 | MERGEABLE · CLEAN | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |
| #186 `107-B` 장문 도구·가이드 모바일 섹션 점프 UX | `feat/107b-mobile-ux` | `dee2e9e4` | `4a7389f6` | 5 | MERGEABLE · CLEAN | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped(Draft) |

- 두 브랜치 모두 `origin/source`(`4a7389f6`)에서 갈라진 **단일 커밋**이며, 시작 시점과 점검 종료 시점 모두 `origin/source` 변동 없음.
- `git merge-base origin/source <branch>` = `4a7389f6` (둘 다 동일).

### 1.2 변경 파일 교집합·충돌

- **교집합 0개** — `comm -12` 결과 0. 두 PR이 건드리는 파일이 겹치지 않습니다.
  - #185(14): `docs/107a-legacy-tests-and-audit.md` · `site/extra/genshin/index.html` · `tests/034d/verify_advisor_date_only.py` · `tests/035e/e2e_035e.py` · `tests/036e/e2e_036e.py` · `tests/037e/e2e_037e.py` · `tests/037e/verify_feed_empty_037e.py` · `tests/037e/verify_freshness_calendar_037e.py` · `tests/037e/verify_priority_my_037e.py` · `tests/064/test_freshness_064f.py` · `tests/107a/test_107a_audit.py` · `tests/test_hub_scroll_browser.py` · `tests/verify_feed_scope_029a.py` · `tests/verify_my_tasks_027a.py`
  - #186(5): `scripts/build.py` · `site/static/css/style.css` · `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` · `tests/107b/test_107b_mobile_jump.py`
- `git merge-tree --write-tree origin/feat/107a-… origin/feat/107b-…` → exit 0, 충돌 0 (tree `6471e2b679c7b9c241e7e22bb33da43b965c83dd`).
- 임시 detached 워크트리(`work/task-108a-integ`)에서 #185 HEAD 위에 #186을 `--no-ff` 병합 → 충돌 0, 병합 커밋 `7aaa15f8c4bc8524e907d3d9cb6a6c9d4c604fdd`(부모 `d68e5a2f`·`dee2e9e4`, **push 안 함**). 이 트리에서 아래 검증을 실행했습니다.

### 1.3 합친 트리 검증 결과 (2026-12-24 18:58~19:02 KST, `task-108a-integ`)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 (경고 없음) |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 페이지 123개 · HTML 162개 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · **오류 0 · 경고 0** |
| `tests/107a/test_107a_audit.py` | ✅ 34 passed · 0 failed · 0 skipped |
| `tests/107b/test_107b_mobile_jump.py` | ✅ 2 tests OK |
| `tests/094a/test_coupon_pages_094a.py` | ✅ 172 passed · 0 failed |
| `tests/096a-consistency/test_096a_consistency_audit.py` | ✅ 39 passed · 0 failed |
| `tests/103a/test_103a_coupon_source.py` | ✅ 23 passed · 0 failed |

### 1.4 의미상 상호작용 점검·주의점

- **겹침 없음**: #185는 원신 허브 정적 데이터 1줄(`TSARITSASCALLTOARMS` `src:"event"`→`"official"`)과 테스트만, #186은 공통 `build.py`(도구 섹션 점프 내비 주입·홈 점프 칩) + 공통 CSS/JS + 자체 테스트만 다룹니다. 같은 파일을 고치지 않으며, #186의 `build.py` 변경은 도구 페이지·홈에만 주입되고 원신 허브의 코드 탭 정적 마크업을 건드리지 않습니다.
- **빌드 산출물 정합**: 합친 트리에서 `build.py --clean`으로 `dist`를 새로 만든 뒤 `check_build`·JS 테스트·이미지 검증·107a/107b/094a/096a-consistency/103a가 모두 통과했습니다. #185의 `tests/107a` SEO 메타 검사(dist 162 HTML)와 #186의 점프 마크업 검사도 합친 상태에서 동시에 통과합니다.
- **주의**: #186은 `scripts/build.py`·`site/static/css/style.css`·`site/static/css/tool-pages.css`를 수정하므로, 이후 이 3파일을 고치는 PR과는 충돌할 수 있습니다. 참고로 18:57경 올라온 108-B(뮤즈) 브랜치 `feat/108b-tool-guide-hub-links`(HEAD `4b10872`)도 같은 3파일 + `data/i18n.json`·`data/tool-pages.json`을 수정하지만, **#186과 108-B 사이 `git merge-tree`는 충돌 0**(exit 0, tree `ad21b652`)으로 확인됐습니다(108-B는 이번 작업 범위 밖, 읽기만 함).
- **권장 병합 순서**: 두 PR은 독립적이라 **어느 순서든 충돌 0**(#185 → #186 또는 #186 → #185). 검토·롤백이 쉬운 **#185 먼저 → #186**을 권장합니다. 둘 다 Draft이므로 병합 시까지 운영 Pages 배포는 실행되지 않습니다(CI의 Prepare/Deploy skipped).
- 임시 워크트리 `work/task-108a-integ`와 임시 브랜치 없음( detached 병합 커밋만 로컬, 원격 미전송)은 검증 후 `git worktree remove`로 정리했습니다. `dist/**`는 커밋하지 않았습니다.

---

## 2. 핵심 게임 최신성·쿠폰 정기 점검 (2026-12-24 18:56~19:20 KST)

### 2.1 기준 데이터

공용 SSOT `site/static/js/nexa-shared-data.js`(107-A 이후 변경 없음): **활성 38건** — 공식 확인(official) 15 · 사용 성공 제보 1 · 미검증(unverified) 16 · 만료 확인 중(verify) 6 / **만료 37건**.
`verified_date` 2026-12-21. 데이터 수정 **0건**(아래 모든 게임에서 신규 공식 코드·공식 만료 확정이 확인되지 않음).

### 2.2 게임별 점검표 (공식 출처 우선 + 12-24 교차 확인)

| 게임 | 최신 패치·버전 (공식) | 쿠폰 변동 (공식/12-24 교차) | 기존 미검증·확인 중 항목 | 판정 |
|---|---|---|---|---|
| **원신** | **7.3 「그녀가 사랑한 세상」** (2026-12-16 적용). 공식 소식 최신: 12-24 「훌륭한 메이드가 되려면 끊임없는 수양은 필수!」(`/ko/news/detail/168366`, 코드 없음)·12-20 스토리 소식·12-17 7.3 Discord Quest·12-16 웹이벤트 「겨울이 끝나간다」(`detail/168361`) | **신규 공식 코드 없음**. 공식 확인 8종 SSOT 그대로: `TSARITSASCALLTOARMS`(공식 공지 `detail/167688` 12-16, "valid until January 15, 2027, 23:59 (UTC+8)" = **2027-01-16 00:59 KST** — SSOT 일치) · `AMONGSNEZHNAYA`·`GS73XOQOTQ`·`GS73XIABBB`·`GS73XDGELU`·`ANASTASYA`·`BDDXLL2RKD9S`·`PJ2KEBRAYSRM`(만료 12-29). 공식 12-17 Discord Quest(`detail/168399`)는 **개인별 코드**(PC 15분 플레이 → Discord에서 코드 수령, 90만 명 선착순, 퀘스트 12-16 12:00~12-30 23:59 UTC+8 = KST 12-31 00:59, 코드 유효 2027-01-26 23:59:59 UTC+8 = KST 2027-01-27 00:59) — 공용 코드 문자열이 아니어서 SSOT 대상 아님, 캘린더 `g-quest` 항목이 공식 공지와 일치함을 확인 | `CDOF4X83H7X2`(verify): GachaFeed 12-23 목록 제외·NextStage 12-24 만료 분류·Fyba "Expired 15 Dec" vs mobile.gamesror "last seen Dec 23"·한국 일부 추적기 활성 → **판정 갈림 유지** / `QYJWFB784MFL`(reported): GachaFeed 12-24 활성·NextStage 12-24 만료(12-22) → 갈림 유지 / `ULBBS93Q1I7R`(reported): GachaFeed 활성(일부 사용 불가 제보) → 유지 | **변동 없음** |
| **스타레일** | **4.8 「필름에서 온 여행자」** (2026-12-23, 공식 공지 `hsr.hoyoverse.com/ko-kr/news/168353`). 공식 소식 최신 12-23, 12-24 새 공지 없음 | **신규 공식 코드 없음**. `STARRAILZZZERO`(HoYoLAB 공식 47913275, 12-23, 101-A 반영분) 포함 공식 6종 그대로. GachaFeed 12-24 09:33 UTC 활성 9종 = SSOT 활성 9종과 정확히 일치 | `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F`(verify 3종): GachaFeed·Fyba 12-24 활성 목록에 남아 있으나 다른 목록은 만료·누락 → **판정 갈림 유지**(변동 없음) | **변동 없음** |
| **명조** | **4.0 「저물어 가는 고향, 아물지 않은 상처」** (2026-12-22 점검 후 적용, 공식 Patch Notes 12-21/22). 공식 뉴스 최신 12-23 | **신규 공식 코드 없음**. 글로벌 활성 1종 `WUTHERINGGIFT`(상시) 그대로. GachaFeed 12-24 09:33 UTC·kaption 09:46 UTC·wuwawiki 12-23 모두 글로벌 활성 1종. (중국 서버 전용 `ABBYANDAPPLE` 12-22~2027-02-02은 bilibili 공식 중국 계정 게시 — 글로벌 계정과 별도라 대상 아님) | `DVME2MOHOQJT`(verify): GachaFeed 12-24 활성 목록에 없음(추적기 1곳만 활성) → **판정 갈림 유지** | **변동 없음** |
| **메이플스토리** | **클라이언트 1.2.422(4)** (12-17 1.2.422 → 12-18 13:35 마이너(2) → 12-22 14:48 마이너(3) → 12-22 21:51 마이너(4), 공식 공지 `Notice/150701`). 공식 공지 목록 최신 12-23(옥션 점검), **12-24 패치 없음**. 12-24 공개 이벤트 「스페셜 썬데이 메이플」은 공식 이벤트 페이지(`News/Event/1453`) 기준 **12-27 00:00~23:59**(주문의 흔적 강화 비용 50% 할인) | 쿠폰 코드 없음(운영 코드 미제공 게임) | — | **변동 없음** — 허브 `current 1.2.422(4)`·`since 2026-12-22`·`checked 2026-12-23` 및 본문·푸터 표기 모두 공식과 일치 |
| **포켓몬 챔피언스** | 해당 없음(고정 패치 일정 없음) | `10M1NTRNR`(reported, 만료 2026-12-31): Serebii·PokéBase·GameCodesToday(12-23 갱신)·GameRant 모두 "100 Quick Coupons, 2026-09-09~12-31" 유지. 공식 1차 출처(pokemon.com·champions.pokemon.com) 원문은 12-24 재확인에서도 없음 | `10M1NTRNR`은 **미검증(제보만) 유지** | **변동 없음** |
| **실버 팰리스** | 공식 공지 최신 **12-24 「수정사항 및 최적화 안내」**(`silverpalace.elementagames.com/ko-kr/news`, 코드 관련 내용 없음) | 공식 런칭 코드 `SILVERPALACE1214`는 12-21 23:59(UTC+8) = **12-22 00:59 KST** 만료(SSOT `dead` 유지). 신규 공식 코드 없음. 12-24 GachaFeed 활성 5종(`JPOOH`·`SP1214`·`SP777`·`SP888`·`SILVERGIFT`) = SSOT 활성 6종 중 verify 1종 제외와 일치 | `SILVERPALACESPB`(verify): GachaFeed 12-24 "Marked expired by a source"(Game8 12-21 만료 분류) vs silverpalacehq 12-23 "Sources disagree"·silverpalacemeta/db·gametory 활성 → **판정 갈림 유지** / `JPOOH`(reported success): GachaFeed "일부 사용 불가 제보" → 유지 | **변동 없음** |

### 2.3 12-24 저녁 확인한 공식·교차 출처 (모두 2026-12-24 열람)

**공식(1차)**
- 원신 공식 소식 목록: <https://genshin.hoyoverse.com/ko/news> (최신 12-24 `detail/168366`, 12-20 `detail/168417`, 12-17 `detail/168399`, 12-16 `detail/168361`·`detail/167688`) — `detail/168366`·`detail/168417`·`detail/168361` 본문에 리딤 코드 없음
- 원신 공지 167688 「여왕의 소집령」: <https://genshin.hoyoverse.com/ko/news/detail/167688> — `TsaritsasCallToArms`, 2027-01-15 23:59(UTC+8)까지
- 원신 공지 168399 「7.3 버전 Discord Quest」: <https://genshin.hoyoverse.com/ko/news/detail/168399> — 개인별 코드·90만 명·2027-01-26 23:59:59(UTC+8) 만료
- 스타레일 공식 소식: <https://hsr.hoyoverse.com/ko/news> (최신 12-23 4.8 버전 업데이트 안내 `ko-kr/news/168353`)
- 명조 공식 뉴스: <https://wutheringwaves.kurogames.com/en/main/news> (최신 12-23, 4.0 Patch Notes 12-21/22)
- 메이플스토리 공식 공지 목록: <https://maplestory.nexon.com/News/Notice/All?page=1> (최신 12-23, `Notice/150701` 12-22 ver1.2.422 마이너(4)) · 이벤트 1453: <https://maplestory.nexon.com/News/Event/1453> (12-27 00:00~23:59)
- 실버 팰리스 공식 공지: <https://silverpalace.elementagames.com/ko-kr/news> (최신 12-24 수정사항 및 최적화 안내)

**교차 확인(2차, 12-24)**
- GachaFeed 원신·스타레일·명조·실버 팰리스 코드 페이지 (2026-12-24 09:33 UTC 확인: 원신 9·스타레일 9·명조 1·실버 5 활성) · 통계(09:00 UTC)
- NextStage 원신 코드 (2026-12-24 17:07 KST 갱신, 활성 4종 — 자체 기준) · kaption 명조 (09:46 UTC) · wuwawiki 명조 (12-23) · metammo (09:23 UTC)
- Serebii Pokémon Champions Serial Code Events · PokéBase · GameCodesToday(12-23 14:00 UTC 갱신) · pokedexmasters(12-11)
- 실버 팰리스: silverpalacehq(12-23)·silverpalacemeta(12-23)·silverpalacedb(12-23)·gametory(12-24)·tistory 윤시루(12-23)

### 2.4 기존 간극·후속 확인 권장 (변경 없음, 기록만)

- 107-A가 기록한 간극은 그대로입니다: 명조·스타레일 허브에 ‘만료 확인 중’ 4종 미표시(허브에 확인 중 버킷 없음, `/codes/{wuwa,starrail}/`에는 표시) · 스타레일 허브 만료 표 “최근 8건” · 캘린더/MY `g-code2`(PJ2KEBRAYSRM) start 12-30 vs SSOT expireDate 12-29(추적기 표기 차이로 공개된 상태) · 원신 허브 `ULBBS93Q1I7R` `src:"found"` vs SSOT `reported`(공식 확인 수에는 미포함, 상태 충돌 아님).
- 다음 만료·판정 변동 시점: **원신 `PJ2KEBRAYSRM` 12-29(일부 12-30 표기)** — 12-29~30 재점검 필요 · **포켓몬 `10M1NTRNR` 12-31** · **원신 Discord Quest 12-30 23:59(UTC+8) 종료(코드 2027-01-26까지)** · 1월 초 원신 7.3 후반(1-05)·스타레일 4.8 후속·명조 4.0 후속 공지.
- `QYJWFB784MFL`(원신 reported)은 12-24 기준 GachaFeed 활성·NextStage 만료(12-22)로 갈림이 이어집니다. 공식 게시 확인 전까지 `reported` 유지가 타당합니다.

---

## 3. 변경 파일

| 파일 | 변경 |
|---|---|
| `docs/108a-pr-integration-and-coupon-audit.md` | 신규 — 이 문서 (PR #185·#186 통합 점검표 + 12-24 저녁 쿠폰·패치 점검 기록) |

- 코드·데이터·테스트·워크플로 수정 **0건**. `dist/**`·`work/` 임시 파일 커밋 없음. 108-B(뮤즈) 범위 파일 무수정.

## 4. 검증 결과 (108-A 브랜치, 2026-12-24)

- `python3 scripts/build.py --clean` ✅
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅ 전체 통과
- `python3 tests/verify_images.py` ✅ 허브 14종 · 오류 0 · 경고 0
- 관련 쿠폰·회귀 테스트 ✅: `tests/094a/test_coupon_pages_094a.py`(172) · `tests/096a-consistency/test_096a_consistency_audit.py`(39) · `tests/103a/test_103a_coupon_source.py`(23)
- (통합 사전 점검, #185+#186 합친 임시 트리) `tests/107a`(34) · `tests/107b`(2) 포함 전부 통과 — 1.3절
