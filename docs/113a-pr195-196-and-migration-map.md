# 113-A — PR #195+#196 결합 정합성 점검 · Next.js·Supabase·시트 CMS 이관 매핑

> 113-A · 2026-12-25 (KST) · Pickle
> 기준 `origin/source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본, 2026-12-24 16:34 KST)
> → 작업 브랜치 `feat/113a-pr195-196-audit-and-migration-map`
> 범위: 읽기 전용 점검 + 문서(`docs/113a-pr195-196-and-migration-map.md`) · 구조 검증 테스트(`tests/113a/test_113a_migration_map.py`) 신규 2파일.
> **코드·데이터·CSS·워크플로·`config.json` 수정 0건**, `dist/**`·`work/` 미커밋, #195(112-A)·#196(112-B) 원브랜치 무수정, 113-B(뮤즈) 범위 무수정, **병합·운영 배포 없음**.
> 임시 워크트리 `work/113a-merge-check` 는 detached(`--detach`)로 `source` + #195 + #196 을 로컬에서만 `--no-ff` 병합(push 없음)하고 검증 뒤 `git worktree remove` 한다.

---

## 0. 결론 요약

1. **PR #195 + #196 결합 — 충돌 0.** 변경 파일 교집합 **0**(#195는 신규 2파일, #196은 31파일). `git merge-tree --write-tree` 3건(`source×#195`·`source×#196`·`#195×#196`) 모두 exit 0. 실제 병합 트리 `1907dc53…` 에서 `build.py --clean` ✅ · `check_build.py` **오류 0 · 경고 0**(콘텐츠 123 · HTML 162) · `run_js_tests.py` ✅ · `verify_images.py` **오류 0 · 경고 0** · 요청 테스트 10종 중 **`tests/109a/test_109a_readiness.py` 1건만 FAIL(131 passed · 1 failed)**.
2. **`tests/109a` 241~242행(#190 vs #191)은 #196에서 해소되지 않았다.** #196의 `tests/109a/test_109a_readiness.py` 는 112-A가 지적한 그대로("운영팩 별칭 … 은 아직 없음(110-A 범위)")이며, #191(110-A)의 별칭이 색인에 들어가 있어 병합본에서 그 검사가 FAIL 한다(§4.1, 한 줄 수정안).
3. **#196 구성**: `source`(`4a7389f6`)에서 갈라진 단일 커밋 `760823ee…`(+2930/−34, 31파일, `112-B 릴리스 후보 결합 (PR189-194) + 최종 회귀 정리`). 112-A의 B 누적 결합본(#189~#194, tree `68f850302f4a…`)과 비교한 차이는 **`docs/112b-release-candidate.md`·`tests/112b/test_112b.py` 신규 + `site/static/css/tool-pages.css`·`site/static/js/tool-pages.js` 빈 줄 각 1개 삭제뿐** → **#189~#194 변경은 전부 포함**. 다만 **#185(107-A, 14파일)·#187(108-A, 1파일)은 #196에 없고 `source`에도 없다** — #185의 원신 `TSARITSASCALLTOARMS` `src:"official"` 수정·레거시 테스트 정리와 #187 문서가 빠진다. 두 PR 모두 #195·#196과 충돌 0(merge-tree exit 0)이라 **별도로(또는 앞서) 병합**하면 된다.
4. **`/feed/` 별건 미반영**: `원신 허브 7.2`(1147행)·`스타레일 허브 4.7`(1149행)이 **#196에도 그대로**다(허브 현행 7.3·4.8). 112-B 뮤즈 UI 범위라 이 작업에서도 수정하지 않았다.
5. **이관 매핑 ①(시트 CMS)**: `data/game-data/silver-palace/missions.json` 은 **52행·13필드** — 109-A 문서의 10열(`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url`)이 모두 있고 **`category`·`likes`·`tip` 3열이 10열 밖에 더 있다**. 저장소에 시트 스키마 **정의 파일·SQL·시트 원본은 없고(미정의·부재), 109-A 문서에 10열 목록이 텍스트로만 있다**. Google Sheets API·동기화 코드 **0건**(`sheets.googleapis.com` 없음) → 시트 연동·300초 캐시·Stale 폴백 **미구현**. 이 문서에 **113-A 제안 10열 표준안**을 명확히 "제안"으로 따로 적는다(§6.4).
6. **이관 매핑 ②(검색 로그·14일 KST 재검색률)**: 저장소에 **Supabase/PostgreSQL/SQL 정의 0건(미정의 — repo 내 부재)**. 112-A의 확정 기준(세션 시작 anchor·`squish(term)`·`results < 0` 제외·KST 반열린 창 `[D−13 00:00 KST, D+1 00:00 KST)`·PII 미저장)을 그대로 옮긴 **제안 SQL 스키마·인덱스·쿼리·PII 금지 CHECK·RLS**를 "제안"으로 정리했다(§7).
7. **이관 매핑 ③(Next.js)**: 113-A 브랜치(`origin/source`) 실측 — HTML **162**(ko/en/zh-hant **41×3**, 비언어 39) · 검색 색인 **399항목**(`build_id 2f70ea7b0e`) · 허브 **14** · 독립 도구 페이지 **15** · `/codes/` **4** · `/feed/` **1** · i18n **731키 × 3언어** · 가이드 28편 · sitemap 155 URL · localStorage 키 문자열 78. 이관 갭·누락 체크리스트 **N1~N18**(§8.3).

---

## 1. 기준 상태 · 검증 방법

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `source` | `4a7389f62a09511ebd1393aa850c6cc98f063689` (`Merge pull request #184 from GoldMir-95/feat/release-2026-12-24-all`, 2026-12-24 16:34 KST) |
| 작업 시작·종료 시 `origin/source` | 변동 없음(같은 SHA) |
| 작업 브랜치 | `feat/113a-pr195-196-audit-and-migration-map` (기준 `4a7389f6`) |
| 점검 대상 | PR #195(`112-A`) · PR #196(`112-B`, #189~#194 결합본) — 둘 다 Draft · open · base `source` |
| 병합 시뮬레이션 | `git merge-tree --write-tree`(Git 2.47.3) + detached 워크트리 `work/113a-merge-check` 에서 실제 `git merge --no-ff`(로컬 커밋만, push 없음) |
| 검증 환경 | Python 3 + quickjs(`tests/run_js_tests.py`) — node 미설치 |
| 원칙 | 1회 수행 후 종료 · 자동 반복 없음 · 병합/배포 없음 · 원브랜치 무수정 |

---

## 2. PR #195 · #196 상태 (2026-12-25 04:2x KST, GitHub API)

| PR | 담당 | 브랜치 | HEAD | base | 변경 파일 | +/− | Draft | GitHub mergeable | CI (head) |
|---|---|---|---|---|---|---|---|---|---|
| #195 | Pickle 112-A | `feat/112a-zero-result-search-and-pr189-194-audit` | `839d169f4dd665e2ce0b6a21d15ac632351ca7cb` | `4a7389f6` | 2 | +1568/−0 | ✅ | MERGEABLE · CLEAN | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped |
| #196 | Muse 112-B | `feat/112b-browser-regression` | `760823eee4851739fb183174762c550db550c6` | `4a7389f6` | 31 | +2930/−34 | ✅ | MERGEABLE · CLEAN | Build and test ✅ · screenshots ✅ · Pages ⏭ skipped |

- #195 파일 2개: `docs/112a-search-metrics-and-pr189-194-audit.md`(신규) · `tests/112a/test_112a_search_and_integration.py`(신규).
- #196 파일 31개: `data/{apps,i18n,tool-pages}.json` · `docs/{109a,110a,111a,112b}*` · `scripts/{build.py,coupon_audit.py}` · `site/extra/{calendar,feed,wuwa}/index.html` · `site/static/css/{nexa-home-dark,nexa-oneflow,style,tool-pages}.css` · `site/static/js/{search,tool-pages}.js` · `site/templates/base.html` · `tests/{095a,107b,108b,109a,109b,110a,110b,111a,111b,112b,m1f-wuwa}` · `tests/run_js_tests.py`.
- #196 커밋: `760823eee4851739fb183174762c550db550c6` (2026-12-25 03:07:24 +0900) 단일 커밋, 부모 = `4a7389f6`(source). tree = `7e11560e456270c538b293a768f1e716b07e0d69`.

---

## 3. 변경 파일 교집합 · 충돌 점검

### 3.1 교집합
- #195(2파일: `docs/112a…`·`tests/112a/…`) ∩ #196(31파일) = **0**.
- #195는 신규 파일만 추가하므로 #196이 만지는 어떤 파일과도 겹치지 않는다.

### 3.2 `git merge-tree --write-tree` (Git 2.47.3)

| 조합 | exit | tree | 비고 |
|---|---|---|---|
| `source × #195` | 0 | `62f039b29f7204240ce14dd9dca94f70862c20c2` | 충돌 0 |
| `source × #196` | 0 | `7e11560e456270c538b293a768f1e716b07e0d69` | = #196 tree |
| `#195 × #196` | 0 | `1907dc5367ba6a81eb1b225d8db76cca0bdca4f4` | 충돌 0 |
| `#185 × #196` | 0 | — | 선행분 포함 가능(§3.4) |
| `#187 × #196` | 0 | — | 〃 |
| `#185 × #195` · `#187 × #195` · `#185 × #187` | 0 | — | 〃 |

### 3.3 #196 구성 검증 — 112-A B 결합본(#189~#194)과 대조

- 112-A가 검증한 B 누적 결합본(#189→#190→#191→#192[양쪽 블록 병존]→#193→#194)의 tree = `68f850302f4a77bae844e9999f151a648090b454`.
- `git diff 68f850302f4a… 7e11560e4562…` 결과 — **4파일**:
  - `docs/112b-release-candidate.md` 신규(+8)
  - `tests/112b/test_112b.py` 신규(+9)
  - `site/static/css/tool-pages.css` −1줄(빈 줄)
  - `site/static/js/tool-pages.js` −1줄(빈 줄)
- → **#189~#194 의 모든 변경 파일·내용이 #196에 포함**되어 있고, 112-B가 그 위에 문서·테스트 1개씩과 빈 줄 정리만 얹었다. #189·#190·#191·#192·#193·#194의 테스트(`107b`·`108b`·`109a`·`109b`·`110a`·`110b`·`111a`·`111b`)도 모두 #196에 있다.

### 3.4 누락된 선행분 — #185·#187 이 #196에 없다

- #185~#194 합집합(61파일) 중 #196에 없는 파일 = **15개**:

| PR | 파일 수 | #196 포함 | source 포함 | 빠진 핵심 |
|---|---|---|---|---|
| #185 (107-A) | 14 | ❌ | ❌ | `site/extra/genshin/index.html` 1줄(`TSARITSASCALLTOARMS` `src:"event"` → `src:"official"`), `docs/107a-legacy-tests-and-audit.md`, 레거시 테스트 정리 12파일(`tests/107a/test_107a_audit.py` 신규 · `037e`·`035e`·`036e`·`034d`·`064`·`094a` 계열·`verify_feed_scope_029a`·`verify_my_tasks_027a`·`test_hub_scroll_browser`) |
| #187 (108-A) | 1 | ❌ | ❌ | `docs/108a-pr-integration-and-coupon-audit.md` |

- #196의 `site/extra/genshin/index.html` 2194행은 아직 `{ code: "TSARITSASCALLTOARMS", src: "event", … }` 그대로 — #185의 공식 확인 정정이 반영되지 않은 상태다.
- #185·#187 은 각각 open Draft, base `source`, mergeable ✅. `git merge-tree` 로 #195·#196과 쌍별 확인한 결과 충돌 0 → **#196을 병합하기 전(또는 따로) #185·#187를 병합**하면 유실 없이 들어간다(권장 순서 예: `#185 → #187 → #195 → #196`; 모두 충돌 0).
- #185의 12개 테스트 파일은 source의 기존 레거시 테스트를 2026-12-24 기준으로 정리하는 변경이므로, #196만 먼저 병합하면 그 정리는 그대로 남는다(빌드는 통과하지만 문서·테스트 정합이 빠짐).

---

## 4. 결합 정합성 이슈 (실제 실행 기준)

### 4.1 `tests/109a/test_109a_readiness.py` 241~242행 — **#196에서 미해소 (FAIL)**

- #196의 `tests/109a/test_109a_readiness.py` 241~242행은 112-A가 지적한 원문 그대로다.
  ```python
  check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)",
        not any(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
  ```
- 결합 트리에서 실제 실행 결과: **`[109-A readiness] 131 passed · 1 failed · 0 skipped`**
  - `FAIL dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)`
- 원인: 109-A 작성 시점(110-A 전)에는 별칭이 없었고 그것을 "아직 없음"으로 고정했는데, #196에 포함된 #191(110-A)이 `data/apps.json` 별칭으로 `dist/assets/data/search.json`(399항목)에 세 토큰을 넣는다.
- CI(`build.py --clean → check_build.py → run_js_tests.py`)는 `tests/109a` 를 돌리지 않아 초록불이지만, 수동 회귀 검사는 빨간불이다.
- **한 줄 수정안**(이 작업 범위 밖이라 고치지 않음 — #190 브랜치 또는 #196 병합 뒤 후속):
  ```python
  check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 이 110-A 로 반영됨",
        all(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
  ```
  (결합 트리 `dist/assets/data/search.json` 에 세 토큰 모두 존재함을 확인.)

### 4.2 `/feed/` 바로가기 배지 `원신 허브 7.2` · `스타레일 허브 4.7` — **#196에서 미반영**

| 파일 · 줄(#196) | 현재 | 허브 현행 | 판단 |
|---|---|---|---|
| `site/extra/feed/index.html` **1147행** | `<a href="{{BASE}}/genshin/">원신 허브 <span>7.2</span></a>` | 원신 **7.3** | 7.3 으로 맞출 것(112-B UI 범위) |
| `site/extra/feed/index.html` **1149행** | `<a href="{{BASE}}/starrail/">스타레일 허브 <span>4.7</span></a>` | 스타레일 **4.8** | 4.8 으로 맞출 것 |

- #196의 `site/extra/feed/index.html` diff 는 바로가기 줄을 건드리지 않았다(여전히 7.2·4.7).
- 이 작업(113-A)은 문서·테스트만 다루므로 **기록만** 한다.

### 4.3 그 밖의 누락·충돌
- #189~#194 의 데이터·테스트는 §3.3 대로 전부 포함. `check_build.py`·`run_js_tests.py`·`verify_images.py` 모두 오류 0.
- 112-A가 기록한 7가지 집계 기준과 #195 문서는 #196과 파일 교집합 0 → 의미 충돌 없음(`tests/112a` 180/180 통과).
- #196의 `docs/112b-release-candidate.md` 는 실브라우저(Chromium) 검증을 "이 실행 환경에서 정책 차단으로 실측 불가(미검증)"로 정직하게 남겼다 — 이 작업은 그 미검증을 대신하지 않는다.

---

## 5. 결합본 검증 결과 (`work/113a-merge-check`, 로컬 커밋만 · push 없음)

- 병합 트리: `source`(`4a7389f6`) + #195(`839d169f`) + #196(`760823ee`) → head **`a4d173aa8c9fc5ca8de85332f2ce195ae257e8ac`**, tree **`1907dc5367ba6a81eb1b225d8db76cca0bdca4f4`** (= `merge-tree` 결과와 동일).

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ `[js] 모든 스크립트 동작 확인` |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · **오류 0 · 경고 0** |
| `tests/094a/test_coupon_pages_094a.py` | ✅ 172 passed · 0 failed |
| `tests/096a-consistency/test_096a_consistency_audit.py` | ✅ 39 passed · 0 failed |
| `tests/103a/test_103a_coupon_source.py` | ✅ 23 passed · 0 failed |
| `tests/104a/test_104a.py` | ✅ 14 tests OK |
| `tests/107b/test_107b_mobile_jump.py` | ✅ 2 OK |
| `tests/108b/test_108b_tool_guide_links.py` | ✅ 3 OK |
| `tests/109a/test_109a_readiness.py` | ❌ **131 passed · 1 failed · 0 skipped** (§4.1) |
| `tests/109b/test_109b_regression_audit.py` | ✅ 2 OK |
| `tests/110a/test_110a_search_aliases.py` | ✅ 10 OK |
| `tests/110b/test_110b.py` | ✅ 12/12 |
| `tests/111a/test_111a_coupon_audit_rules.py` | ✅ 47 passed · 0 failed |
| `tests/111b/test_111b.py` | ✅ 3 OK |
| `tests/112a/test_112a_search_and_integration.py` | ✅ 180 passed · 0 failed · 0 skipped |
| `tests/112b/test_112b.py` | ✅ `112b ok` |

- 검증 후 `git worktree remove work/113a-merge-check` 로 정리(로컬 객체만 남고 push 없음).

---

## 6. 이관 매핑 ① — 정적 `data/` ↔ 비공개 Google Sheets `missions` 10열 CMS

### 6.1 저장소의 정적 데이터 구조 (113-A 브랜치 = `source` 기준 실측)

| 파일·폴더 | 내용 | 규모 |
|---|---|---|
| `data/apps.json` | 독립 허브·플랫폼 앱 14종 메타(이름·이미지·상태·aliases·tools) | apps 14 |
| `data/registry.json` | 멀티언어 게임 레지스트리 | games 4 (`ananta`·`palworld-mobile`·`dednet`·`gta-6`) |
| `data/games/<slug>/*.json` | 게임별 `game_meta`·`home`·`characters`·`weapons`·`locations`·`updates`·`i18n` | 4폴더 |
| `data/genres.json` | 장르·홈 카드 묶음 | — |
| `data/i18n.json` | 3언어 UI 문자열 | 731키 (`ko`·`en`·`zh-Hant`) |
| `data/pages.json` | 정책 페이지 4종(`about`·`contact`·`privacy`·`terms`) | 4 |
| `data/guides/*.json` | 3언어 가이드 | 28편 |
| `data/tool-pages.json` | 독립 도구 URL 선언 | 15 (전부 `status:"published"`, `lang:"ko"`) |
| `data/game-data/silver-palace/*.json` | 게임 자료 SSOT 6파일(`meta`·`characters`·`attributes`·`bosses`·`missions`·`facts`) | **1게임** |
| `data/game-data/silver-palace/missions.json` | 임무 시트 | **52행 · 13필드** |
| `data/image-registry.json` · `data/source-labels.json` · `data/seo-related.json` · `data/auto-sources.json` | 이미지·출처·SEO·자동 수집 메타 | — |

- `missions.json` 최상위 키: `verified_at`(2026-12-15) · `status`(published) · `note` · `rows[52]`.
- 게임 자료는 `scripts/game_data.py` 가 검증 → 빌드가 `dist/assets/data/game-data/silver-palace.{js,json}` 번들로 만들고, 허브 `site/extra/silver-palace/index.html` 이 `SP_SECTION("missions","rows")`/`getPublishedMissions()` 로 읽는다(런타임 시트 조회 없음).

### 6.2 10열 스키마 정의 현황 — **기계 스키마·시트 원본은 repo 내 부재**

- 109-A 문서(`docs/109a-integration-and-measurement-readiness.md` 205행)에 운영팩 항목 3으로 **missions 10열 목록이 텍스트로만** 적혀 있다:
  `status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url`
- 저장소에는 그 10열을 **정의한 스키마 파일·SQL·시트 헤더·CSV·Google Sheets 동기화 코드가 없다**(`*.sql` 0파일, `sheets.googleapis.com` 참조 0건). 비공개 시트의 ID·실제 시트 존재 여부도 repo에서 확인할 수 없다(미확인).
- 따라서 아래 6.3은 **109-A 텍스트 10열 ↔ 정적 JSON 실측 매핑**이고, 6.4의 "113-A 제안 10열 표준안"은 **repo 정의가 아니라 이번 문서가 제안하는 안**이다(추정으로 기존 정의를 만들어 낸 것이 아님을 구분 표기).

### 6.3 매핑 표 — 109-A 10열 기준 (실측: `data/game-data/silver-palace/missions.json`)

| # | 열 이름 | 타입(제안) | 필수/옵션 | `missions.json` 실측 | 누락·불일치 |
|---|---|---|---|---|---|
| 1 | `status` | enum `published` \| `draft` | **필수** — 로더 검증(`MISSION_STATUS_VALUES`), 허브 `getPublishedMissions()` 가 `published` 만 노출 | 52/52 `published` | 없음 |
| 2 | `slug` | text, 유니크 | **필수** — 로더 필수·중복 검사, 허브 중복 제거 | 52개 전부 유일, 전부 `^[a-z0-9-]+$` | 없음 |
| 3 | `title` | text | **필수** — 로더 필수(`category`와 함께), 허브 필수 6필드 | 52/52, 52개 고유 | 없음 |
| 4 | `aliases` | array\<string\> | 옵션 — 로더 검증 없음, 허브 검색 별칭에 사용 | 52/52 배열, 길이 4~14 | **시트 셀 직렬화 규칙 미정의**(배열 ↔ 셀) |
| 5 | `next_action` | text | **필수(허브)** — 로더 강제 아님, 허브 필수 6필드 | 52/52 | 로더는 빈 값을 막지 않음(불일치) |
| 6 | `location_or_requirement` | text | **필수(허브)** — 로더 강제 아님 | 52/52 | 로더는 빈 값을 막지 않음 |
| 7 | `steps` | array\<string\> | **필수** — 로더: 비어 있지 않은 배열 | 52/52, 길이 3~14 | 시트 셀 직렬화 규칙 미정의 |
| 8 | `game_version` | text | **필수(허브)** — 로더 강제 아님 | 52/52 전부 `1.0` | 로더는 빈 값을 막지 않음 |
| 9 | `verified_at` | date `YYYY-MM-DD` | **필수(허브)** — 로더 강제 아님 | 52/52 (`2026-12-15` 48 · `2026-12-16` 4) | 로더는 형식 검증 안 함 |
| 10 | `source_url` | url text | 옵션(109-A 10열에 포함, 로더·허브 강제 아님) | 52/52, 22개 고유 | 로더·허브 강제 없음 |

**10열 밖 — 현재 정적 JSON에만 있는 3열(총 13열)**

| 열 | 타입 | 필수/옵션 | 실측 | 판단 |
|---|---|---|---|---|
| `category` | text (4값: `단서`·`육성`·`자물쇠`·`전투`) | **필수 — 로더가 `category` 비어 있으면 빌드 중단** | 52/52 | **10열에 없는데 로더가 필수로 요구 → 불일치 1순위** |
| `tip` | text | 옵션(로더·허브 강제 아님) | 52/52 비어 있지 않음 | 10열 밖 |
| `likes` | integer | 옵션(로더·허브 강제 아님) | 52/52 `0` | 10열 밖, 현재 미사용(전부 0) |

**최상위 메타(행이 아닌 시트 헤더·탭 메타)**

| 키 | 값 | 시트 CMS 대응 |
|---|---|---|
| `verified_at` | `2026-12-15` | 시트 단위 확인일 ↔ 매핑 미정의 |
| `status` | `published` | 시트 단위 상태 ↔ 매핑 미정의(행 `status`와 이중) |
| `note` | 공개 임무 시트 설명 | 시트 공지/설명 탭 ↔ 매핑 미정의 |
| `rows` | 52행 배열 | 시트 데이터 행 ↔ 그대로 |

**검증 규칙(코드 사실)**
- 로더 `scripts/game_data.py` `validate()`: `slug` 없음/중복 → 오류, `status` ∉ `{published,draft}` → 오류, `category`·`title` 빈 값 → 오류, `steps` 비어 있지 않은 배열이 아니면 오류 → `GameDataError` 로 **빌드 중단(fail-fast)**.
- 허브 `site/extra/silver-palace/index.html` `getPublishedMissions()`: `status === "published"` && `slug`·`title`·`next_action`·`location_or_requirement`·`game_version`·`verified_at` 모두 참 && `slug` 중복 제거 → 조건 밖은 조용히 제외(로그 없음).

### 6.4 113-A 제안 10열 표준안 — **제안(현재 repo 정의 아님)**

> 109-A 10열을 기준으로 하되 **로더가 필수로 요구하는 `category` 를 10열 안에 넣도록 재구성**한 안. `source_url`·`tip`·`likes` 는 10열 밖 선택 열(또는 `sources` 탭 분리)로 둔다.

| # | 열 이름 | 타입 | 필수/옵션 | 비고 |
|---|---|---|---|---|
| 1 | `status` | enum `published`/`draft` | 필수 | `published` 만 공개 |
| 2 | `slug` | text 유니크 `^[a-z0-9-]+$` | 필수 | 중복 금지 |
| 3 | `title` | text | 필수 | — |
| 4 | `category` | text | 필수 | **109-A 10열에 없음 → 표준안에 포함 제안** |
| 5 | `aliases` | array\<string\> (시트에서는 `\|` 구분 텍스트 등) | 옵션 | 셀 직렬화 규칙 확정 필요 |
| 6 | `next_action` | text | 필수 | — |
| 7 | `location_or_requirement` | text | 필수 | — |
| 8 | `steps` | array\<string\> (1개 이상) | 필수 | 셀 직렬화 규칙 확정 필요 |
| 9 | `game_version` | text | 필수 | — |
| 10 | `verified_at` | date `YYYY-MM-DD` | 필수 | — |
| (밖) | `source_url` | url text | 옵션 | 109-A 10열에 있었음 → 11열 또는 `sources` 탭 |
| (밖) | `tip` | text | 옵션 | — |
| (밖) | `likes` | integer | 옵션 | 현재 전부 0 — 미사용 |

### 6.5 시트 CMS 이관 갭 체크리스트

| # | 항목 | 현황 | 판정 |
|---|---|---|---|
| S1 | 행 스키마(10열) ↔ 정적 JSON | 10열 모두 존재 + 3열 추가(13열) | 부분 충족 — 10열 표준안 확정 필요 |
| S2 | `published` 만 노출 · `draft` 제외 | 허브 필터 구현(빌드 번들 기준) | 충족(정적) |
| S3 | 비공개 Google Sheets 실시간 조회 | `sheets.googleapis.com` 참조 0건 · 동기화 코드 0건 | **미구현** |
| S4 | 300초 캐시 · Stale 폴백 | 조회 자체가 없음(`_headers` 정적 자산 5분 캐시만) | **미구현** |
| S5 | `draft` 즉시 제외(시트 수정 → 즉시) | 빌드 시 번들 → 재빌드 전까지 반영 안 됨 | **미구현** |
| S6 | `aliases`·`steps` 배열 ↔ 시트 셀 직렬화 규칙 | 규칙 없음(미정의) | **미정의** |
| S7 | 최상위 메타(`verified_at`·`status`·`note`) 매핑 | 규칙 없음(미정의) | **미정의** |
| S8 | 시트 ID·권한·비공개 접근(서비스 계정) | repo 내 부재(미확인) | **미정의** |

---

## 7. 이관 매핑 ② — 검색 로그 · 14일 KST 재검색률 ↔ Supabase/PostgreSQL

### 7.1 현황 — **미정의(repo 내 부재)**

- `git ls-files '*.sql'` **0파일**, `supabase`·`postgres` 참조 **0건**, 백엔드·DB·API 없음(ARCHITECTURE §1).
- 사이트 JS의 외부 요청은 `search.js` 의 검색 색인 `fetch` 1개(같은 출처)뿐이고, GA4 는 `config.analytics.enabled=true` + 운영 호스트 + 동의 시에만 붙되 **검색어 원문 `q` 를 보내지 않는다**(`SAFE_KEYS` 에 `q` 없음 → `has_q`·`q_len` 만).
- 검색어 원문은 브라우저 `localStorage["nexa:analytics:v1"]` 에만 남는다(`searches.terms[]`, `events[]` ≤120건, `terms` ≤40종, `SESSION_GAP = 30*60*1000`, `SEARCH_IDLE = 800`).
- 참조: `docs/112a-search-metrics-and-pr189-194-audit.md` §2.3(확정 기준) · `docs/091-measurement.md` §5 · `docs/092-privacy-and-integration.md`.
- → 아래 DDL·쿼리는 **113-A 제안**이며 저장소에 존재하지 않는다. 적용 전 별도 승인·프로젝트 결정 필요.

### 7.2 제안 테이블 DDL (PostgreSQL / Supabase)

```sql
-- [제안 113-A] repo 내에 존재하지 않는 스키마. 실제 적용 전 별도 승인 필요.
create table public.search_events (
  id            bigserial primary key,
  occurred_at   timestamptz not null,              -- 이벤트 시각(로컬 t epoch ms → timestamptz)
  session_id    uuid not null,                     -- 세션 시작 anchor(아래 7.3)마다 새 UUID
  device_id     uuid not null,                     -- 브라우저 익명 UUID(개인 식별 정보 아님)
  term_key      text not null,                     -- squish(normalize(term)) 집계 키
  term_display  text not null,                     -- 최초 등장 normalize 표시형
  event_name    text not null check (event_name in ('search', 'search_no_result')),
  results       integer not null check (results >= -1),   -- -1 = countResults() 목록 없음
  lang          text not null default 'ko' check (lang in ('ko', 'en', 'zh-Hant')),
  page_path     text,
  constraint search_events_term_key_len check (char_length(term_key) between 1 and 60),
  constraint search_events_no_email check (
    term_key !~ '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
    and term_display !~ '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
  ),
  constraint search_events_no_phone check (
    term_key !~ '\+?[0-9][0-9[:space:]-]{7,}[0-9]'
    and term_display !~ '\+?[0-9][0-9[:space:]-]{7,}[0-9]'
  )
);

create index search_events_occurred_idx   on public.search_events (occurred_at);
create index search_events_term_time_idx  on public.search_events (term_key, occurred_at);
create index search_events_device_time_idx on public.search_events (device_id, occurred_at);
create index search_events_session_idx    on public.search_events (session_id);

alter table public.search_events enable row level security;
-- anon/authenticated 정책 없음(기본 거부). 수집은 서비스 롤(Edge Function) 경유만 허용.
```

| 항목 | 제안 |
|---|---|
| 테이블 | `public.search_events` (10열: `id, occurred_at, session_id, device_id, term_key, term_display, event_name, results, lang, page_path`) |
| 인덱스 | `occurred_at` · `(term_key, occurred_at)` · `(device_id, occurred_at)` · `session_id` |
| `results < 0` | 저장은 허용(`check results >= -1`)하되 **모든 비율 계산에서 `results >= 0` 만 사용**하고 `unknown_results_events` 로 별도 건수 표기 |
| `squish(term)` | 클라이언트/Edge Function에서 `search.js` 의 `normalize()`(lower→NFKC→자모 복원→구두점 공백→공백 축약) 후 공백 제거한 값을 `term_key` 로 저장 |
| 세션 | `session_id` — `chrome.js record()` 와 같은 **세션 시작 anchor**: `t − session_start > 1,800,000ms` 일 때만 새 세션 |
| PII | 이메일·전화 패턴 CHECK + 컬럼 화이트리스트(이메일·전화·IP·UA·이름 컬럼 없음) + RLS 기본 거부 |
| 보존 | 제안: 14일 초과 원본 행 삭제 또는 집계 테이블만 유지(미구현) |

### 7.3 14일 KST 반열린 창 · 지표 쿼리 (제안)

- 창: 기준일 D(KST) → **`[D−13 00:00:00 KST, D+1 00:00:00 KST)`** = UTC **`[D−14 15:00:00Z, D 15:00:00Z)`** (KST=UTC+9, DST 없음). 시작 정각 포함 · 끝 정각 미포함.
- D = `2026-12-24` 예: `[2026-12-11 00:00:00+09:00, 2026-12-25 00:00:00+09:00)` = `[2026-12-10T15:00:00Z, 2026-12-24T15:00:00Z)`.
- 세션 anchor 검증용 재구성(선택): `session_id` 대신 원본 시각으로 세션을 다시 셀 때는 시작점 기준 초과(`> interval '30 minutes'`) 규칙의 재귀 CTE 를 쓴다(직전 이벤트와의 간격이 아님).

```sql
-- [제안 113-A] 14일 KST 창·주 지표·0건 후 재검색률·unknown
with bounds as (
  select (date '2026-12-24' - 13)::timestamp at time zone 'Asia/Seoul' as win_start,
         (date '2026-12-24' + 1)::timestamp at time zone 'Asia/Seoul'  as win_end
),
win as (
  select e.* from public.search_events e, bounds b
  where e.occurred_at >= b.win_start and e.occurred_at < b.win_end
),
valid as (select * from win where results >= 0),
terms as (
  select term_key,
         count(*) as n,
         count(*) filter (where event_name = 'search_no_result') as empty,
         count(distinct session_id) as sessions,
         min(occurred_at) as first_at,
         max(occurred_at) as last_at,
         (array_agg(term_display order by occurred_at, id))[1] as term_display
  from valid
  group by term_key
),
zero_terms as (
  select t.*,
         (t.sessions >= 2) as researched,
         exists (
           select 1 from valid v2
           where v2.term_key = t.term_key
             and v2.event_name = 'search'
             and v2.occurred_at >= (
               select min(v0.occurred_at) from valid v0
               where v0.term_key = t.term_key and v0.event_name = 'search_no_result')
         ) as resolved_later
  from terms t
  where t.empty >= 1
)
select
  (select round((count(*) filter (where sessions >= 2))::numeric * 100 / nullif(count(*), 0), 2) from terms)       as researched_rate_pct,
  (select round((count(*) filter (where researched or resolved_later))::numeric * 100 / nullif(count(*), 0), 2) from zero_terms) as zero_then_rate_pct,
  (select count(*) from win where results < 0) as unknown_results_events,
  (select count(*) from terms) as distinct_terms,
  (select count(*) from zero_terms) as zero_terms;
```

```sql
-- [제안 113-A] 0건 검색어 TOP 20 (1자 제외 · 동률은 키 코드포인트 오름차순)
select term_key, term_display, n, empty,
       round(empty::numeric * 100 / nullif(n, 0), 2) as empty_rate_pct,
       sessions,
       to_char(last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS') as last_kst
from terms
where empty >= 1 and char_length(term_key) >= 2
order by empty desc, n desc, last_at desc, term_key collate "C" asc
limit 20;

-- 기타(1자) — 지표에는 포함, TOP 20 개별 행에서는 제외
select count(*) as terms, sum(n) as n, sum(empty) as empty
from terms where char_length(term_key) = 1;
```

- 비율 반올림: `round(numeric, 2)`(사사오입), 분모 0 → `null`(표시 `N/A`).
- GA4 일별 0건 비율(`search_no_result ÷ (search+search_no_result) × 100`)은 별도 원천이며 검색어 원문이 없어 이 테이블과 합산하지 않는다.

### 7.4 PII 미저장 검증 (구조)

| 확인 | 근거 |
|---|---|
| 컬럼 화이트리스트 | `search_events` 10열 — `email`·`phone`·`name`·`ip`·`ip_address`·`user_agent`·`address` 컬럼 **없음** |
| 검색어 PII 차단 | `term_key`·`term_display` 에 이메일·전화 CHECK 제약(§7.2) + Edge Function 입구에서 `chrome.js scrubPII()` 와 같은 패턴으로 제외(건수만) |
| GA4 원문 미전송 | `chrome.js SAFE_KEYS` 에 `q` 없음 → `has_q`·`q_len` 만. (112-A 확인) |
| 익명 식별자 | `device_id`·`session_id` 는 무작위 UUID(이메일·전화·IP·UA 저장 없음) |
| 접근 통제 | RLS enable + anon/authenticated 정책 없음(서비스 롤만 insert) |
| 제외 규칙 | `results < 0` 은 비율에서 제외 + `unknown_results_events` 별도 |
| 현재 저장소 | `.sql` 0파일 · `supabase`/`postgres` 0참조 → **제안 단계(PII 저장 코드 없음)** |

### 7.5 결정 필요(미정의)
1. Supabase 채택 여부·프로젝트/리전·요금제.
2. 수집 경로(Edge Function 직접 insert vs 배치 import) 와 동의·DNT·GPC 처리(현행 092-A 동의 구조와 정합).
3. `device_id` 발급·회전 방식, 보존 기간(14일 삭제 vs 집계 보관).
4. 14일 KST 재검색률을 공식 KPI 로 확정할지(112-A §6 남은 결정).

---

## 8. 이관 매핑 ③ — Next.js 이관 시 정적 산출물 갭·누락 체크리스트

### 8.1 정적 빌드 산출물 실측 (113-A 브랜치 = `origin/source` 빌드 기준)

| 산출물 | 실측 | 비고 |
|---|---|---|
| HTML 전체 | **162** | `dist/**/*.html` |
| 언어별 HTML | `ko` 41 · `en` 41 · `zh-hant` 41 | `/{lang}/` 홈·게임·가이드·정책 등 |
| 비언어 HTML | **39** | 404·루트 리다이렉트·소유확인 파일·허브 14·도구 15·`/codes/` 4·`/feed/`·`/calendar/`·`/my/` |
| 검색 색인 `dist/assets/data/search.json` | **399항목** · `build_id` **`2f70ea7b0e`** · `generated_at` 2026-12-24 | 해시 파일 `search-<build_id>.json` 동반 |
| 색인 kind 분포 | tool 186 · guide 84 · game 54 · character 48 · page 24 · hub 3 | — |
| 색인 lang 분포 | ko 145 · en 127 · zh-Hant 127 | — |
| 독립 허브 | **14** (`site/extra/*/index.html`) | `codes`·`calendar`·`my`·`feed` + 게임 10 |
| 독립 도구 페이지 | **15** (`data/tool-pages.json`, 전부 `published`·ko) | `dist/<hub>/<slug>/` |
| `/codes/` | **4** (`codes/` + `codes/{genshin,starrail,wuwa}/`) | `nexa-shared-data.js` SSOT |
| `/feed/` | **1** | 인라인 데이터·클라이언트 렌더 |
| i18n | **731키 × 3언어** (`ko`·`en`·`zh-Hant`, 기본 `en`) | #196 결합 시 739키 |
| 가이드 | **28편** (3언어) | `data/guides/*.json` |
| 멀티언어 게임 | **4** (`ananta`·`palworld-mobile`·`dednet`·`gta-6`) | registry |
| 게임 자료 SSOT | **1** (`silver-palace`, 6파일) | `data/game-data/` |
| `sitemap.xml` | **155 URL** · hreflang 링크 556 | lastmod 은 빌드 날짜 |
| `feed.xml` | 20 item | 최신 가이드 |
| 그 외 | `robots.txt`·`ads.txt`·`_headers`·`manifest.webmanifest`·`404.html`·`googlee88fcb860325bbc7.html` | `_headers` 는 GitHub Pages 무효 |
| localStorage 키 문자열 | **78** (코드 리터럴, 별칭·접두사 포함) | 092 문서 표현 "약 60종" |

- **#196 결합 트리 기준 차이**: `i18n` 739키(+8) · `search.json` `build_id` `b3cd426ae4` · localStorage 리터럴 79(`nexa:recent-tools:v1` 추가) · 그 밖 HTML 162·색인 399·허브 14·도구 15·codes 4·feed 1·sitemap 155 동일.
- **148-A 스냅샷 동기화(12-26)**: 12-26 릴리스 `site/static/js/nexa-132b.js`(132-B)가 localStorage 리터럴 6종(`nexa:resume:v1`·`nexa:report-draft:v1`·`nexa:tft:share-fmt:v1`·`nexa:silver:roadmap:v1`·`nexa:pokemon:auto-calc:v1`·`nexa:patch-banner:`)을 추가해 실측 **79 → 85**. 구형 스냅샷을 아래 `113A-MIGRATION` JSON 과 테스트 리터럴에만 반영했다(코드 수정 없음).
- **234-A 스냅샷 동기화(12-30)**: 193-A missions 별칭 확장으로 `alias_len` 실측 **[5, 33]**(이전 [4, 25]) · i18n 문자열 사전 **741키**(153-A 743 스냅샷에서 후속 정리로 2키 감소, `hub.ananta.card`·`hub.ananta.desc` 2키는 그대로 존재) · localStorage 키 리터럴 **98**(148-A 85 + 147~152-B 2키 + 197/211/214/218-A 이후 신규 키 + 251-B `nexa:lol-summoner-recent:v1`). 아래 `113A-MISSIONS`·`113A-MIGRATION` JSON 과 테스트 리터럴만 현행 실측으로 맞췄다(코드 수정 없음).
- **240-A 스냅샷 동기화(12-30)**: `#407`(235-A·080b24b) 루트 `/` sitemap 등재로 실측이 **156 URL** · hreflang **560**(루트 `ko`/`en`/`zh-Hant`/`x-default` 4개 추가)으로 늘어 아래 `113A-MIGRATION` JSON 과 테스트 리터럴만 현행 실측으로 맞췄다(코드 수정 없음).
- **237-A 스냅샷 동기화(12-30)**: `silver-palace-district-exploration-guide` tooltip.gg 재집계로 missions.json 4행(`safe-code-index`·`silvernia-district-index`·`chest-types`·`puzzle-types`) `verified_at` 이 2026-12-30 으로 올라가 `113A-MISSIONS` 의 `verified_at_values` 가 `[2026-12-15, 2026-12-16, 2026-12-30]` 이 됐다(행 수 52·13필드·steps_len [3,14]·alias_len [5,33] 그대로).
- 네트워크 요청: `search.js` 검색 색인 `fetch` 1개(같은 출처) 외 앱 JS 네트워크 코드 없음. 외부 스크립트는 AdSense(운영 호스트 가드) + GA4(기본 OFF, 동의 시).

### 8.2 경로 매핑 (현행 정적 → Next.js)

| 현행 정적 경로 | 생성원 | 대표 수 | Next.js 이관 시 |
|---|---|---|---|
| `/` | `dist/index.html` 브라우저 언어 리다이렉트 | 1 | redirect/middleware 또는 루트 페이지 |
| `/{lang}/` | `build_pages`/`build_static_pages` (`ko`·`en`·`zh-hant`) | 3 | `app/[lang]/page.tsx` |
| `/{lang}/guides/` · `/{lang}/guides/<slug>/` | `data/guides/*.json` 28편 ×3 | 87 | `app/[lang]/guides/[slug]/page.tsx` |
| `/{lang}/privacy|terms|about|contact/` | `data/pages.json` | 12 | 정적 라우트 |
| `/{lang}/{game}/…`(`characters`/`map`/`tools/calculator`) | `data/games/<slug>/*.json` 4게임 | 8+ | 동적 게임 모듈 라우트 |
| `/404.html` | `build_404` | 1 | `app/not-found.tsx` + 대소문자 404 리다이렉트(미구현) |
| `/codes/` · `/codes/<game>/` | `site/extra/codes` + `coupon_pages.py` | 4 | 라우트 + 클라이언트(SSOT JS) |
| `/feed/` · `/calendar/` · `/my/` | `site/extra/*` 단일 HTML | 3 | 라우트 + 클라이언트(localStorage) |
| `/<hub>/` (14 허브) | `site/extra/<hub>/index.html` | 14 | static HTML 유지 또는 컴포넌트화 |
| `/<hub>/<slug>/` (15 도구) | `data/tool-pages.json` → `build_tool_pages` | 15 | `app/<hub>/<slug>/page.tsx` + `tool-pages.js` |
| `/assets/data/search[-<build_id>].json` | `build_search_index` | 2 | public 정적 JSON 또는 route handler + 해시 |
| `/assets/js/*` · `/assets/css/*` · `/assets/img/*` | `copy_static` | — | public/ 또는 번들 |
| `/assets/data/game-data/*` | `game_data.write_bundles` | 3 | public 정적 번들 |
| `/sitemap.xml` · `/feed.xml` · `/robots.txt` · `/ads.txt` | `build_sitemap`/`build_feed`/… | 4 | Next metadata routes |
| `/_headers` · `/manifest.webmanifest` · 미치환 `{{…}}` | `build_headers`/static | 2 | 호스팅별 재정의 |

### 8.3 갭·누락 체크리스트 (N1~N18)

| ID | 영역 | 현행 산출물·근거 | Next.js 이관 시 필요한 것 | 상태 |
|---|---|---|---|---|
| N1 | 검색 색인 | `search-<build_id>.json` + `<meta name="search-index">` + `search.js` 클라이언트 검색 | 해시 파일명·캐시 무효화·meta 주입·399항목 스키마 유지 | 이관 필요 |
| N2 | 루트 언어 리다이렉트 | `dist/index.html` (브라우저 언어 감지) | middleware/redirect 동일 동작 | 이관 필요 |
| N3 | 3언어·hreflang | ko/en/zh-hant 41×3 · hreflang 4종(x-default 포함) | `generateMetadata` + `alternates.languages` | 이관 필요 |
| N4 | canonical·OG·JSON-LD | 페이지 유형별(canonical/OG/Twitter/Article·WebApplication·ItemList·Breadcrumb) | 메타데이터 생성기 이식 | 이관 필요 |
| N5 | sitemap·feed·robots·ads | 155 URL·20 item·robots·ads.txt | metadata routes / 스크립트 | 이관 필요 |
| N6 | 404·대소문자 리다이렉트 | 404 존재 · 대소문자 리다이렉트 **미구현**(109-A) | not-found + middleware(새 기능) | 미구현 |
| N7 | 독립 허브 14종 | 단일 HTML 인라인 CSS/JS/JSON(한국어 단일) · 공유 `chrome.js`·`nexa-shared-data.js`·`nexa-sync.js`·`nexa-image-system.js` 의존 | 그대로 정적 서빙하거나 컴포넌트 분해(공유 스크립트 로드 순서 유지) | 이관 필요 |
| N8 | 독립 도구 15종 | `tool-pages.json` 15 published · `tool-pages.js`·`tool-pages.css` · `content.renderer` 15종 | 라우트 + 클라이언트 계산기 이식 | 이관 필요 |
| N9 | `/codes/` 4쪽 | `nexa-shared-data.js` SSOT(활성 38·만료 37)·`nexa:codes:*` 키 | SSOT 유지 + 클라이언트 렌더 | 이관 필요 |
| N10 | `/feed/` | 1쪽 인라인 데이터 · `nexa:feed:*` 키 | 클라이언트 렌더·필터 이식 | 이관 필요 |
| N11 | `/calendar/`·`/my/` | localStorage 기반(서버 저장 없음) | 클라이언트 컴포넌트 + 동일 키 | 이관 필요 |
| N12 | localStorage 호환 | 키 리터럴 78개(별칭·접두사 포함) · `v1` 규칙 | 키 이름·값 형식 그대로 유지(도메인 이전 대비 `docs/domain-migration-localstorage.md`) | 이관 필요 |
| N13 | 네트워크 제약 | 외부 요청 = 검색 색인 fetch 1개 | 동일하게 유지(과도한 서버 호출 추가 금지) | 유지 |
| N14 | GA4·AdSense 가드 | 호스트 가드·동의 배너·`SAFE_KEYS`(q 미전송) | 스크립트 포팅 시 동일 가드 유지 | 이관 필요 |
| N15 | `_headers` | Cloudflare/Netlify 규약 — GitHub Pages 무효 | Next 호스팅(예: Cloudflare/Netlify/Vercel)에서 재정의 | 이관 필요 |
| N16 | 빌드·검증 게이트 | `build.py`(7,207줄)·`check_build.py`(879줄)·`run_js_tests.py`(22종) | 동등한 CI 게이트·회귀 이식 | 이관 필요 |
| N17 | 멀티언어 게임 4종 모듈 | `registry.json` + `games/<slug>/*.json`(characters/weapons/locations/updates/i18n) | 동적 라우트·모듈 이식 | 이관 필요 |
| N18 | 시트 CMS·Supabase | §6·§7 — **미정의(부재)** · 미구현 | 이관과 함께 스키마·수집 결정 | 미정의 |

### 8.4 갭 요약
- **현행 존재(이관 시 그대로 옮길 대상)**: 정적 162 HTML·검색 색인 399·허브 14·도구 15·`/codes/` 4·`/feed/` 1·i18n 3언어 731키·가이드 28·게임 4·게임 자료 1·sitemap/feed/robots/ads.
- **미구현(이관과 별개로 아직 없음)**: 대소문자 404 리다이렉트(N6, 109-A), missions 시트 연동·300초 캐시(S3~S5), Supabase 수집(§7), 미정의 스키마(S6~S8·N18).
- **누락 위험**: Next.js 이관만 먼저 하면 ① localStorage 키(v1) 호환 ② 허브 인라인 스크립트 자동 테스트 공백 ③ `_headers` 효력 ④ 대소문자 404 ⑤ 시트·Supabase 스키마 결정이 뒤로 밀린다.

---

## 9. 변경 파일

| 파일 | 변경 |
|---|---|
| `docs/113a-pr195-196-and-migration-map.md` | 신규 — 이 문서(#195+#196 결합 점검 · 시트 CMS/Supabase/Next.js 이관 매핑 · 제안 스키마) |
| `tests/113a/test_113a_migration_map.py` | 신규 — 결정론적 구조 검증 테스트(문서 스냅샷 · missions 매핑 · SQL 제안 · Next.js 산출물 · dist) |

- **코드·데이터·CSS·워크플로·`config.json`·`dist/**` 커밋 0건(수정 0건)**, #195/#196 원브랜치 무수정, 113-B 범위 무수정, 병합·운영 배포 없음.

## 10. 검증 결과 (이 브랜치, 2026-12-25 KST)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과(`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · **오류 0 · 경고 0** |
| `python3 tests/113a/test_113a_migration_map.py` | ✅ 전 항목 통과 |
| 결합 트리 검증(§5) | ✅ build/check/js/images 통과, `tests/109a` 1건 FAIL 외 전부 통과 |

- 113-A 브랜치는 `docs/113a…`·`tests/113a/…` 2파일만 추가한다. `build.py --clean` 이 만드는 `dist/**` 변경은 커밋하지 않고 원복한다.

## 11. 남은 결정 · 후속

1. **`tests/109a` 241~242행 한 줄**(§4.1) — #190 브랜치 또는 #196 병합 뒤 후속 수정(현재 미해소 FAIL).
2. **`/feed/` 배지** `원신 허브 7.2→7.3` · `스타레일 허브 4.7→4.8`(§4.2) — 112-B 뮤즈 UI 범위.
3. **#185·#187 병합** — #196에 미포함(§3.4). 충돌 0 확인, #196 앞이나 별도로 병합.
4. **missions 10열 표준안 확정**(§6.4) — `category` 포함 재구성 vs 13열 유지, `source_url`·`tip`·`likes` 위치. 시트 연동·300초 캐시·Stale 폴백 구현 여부(§6.5).
5. **Supabase 채택·스키마·보존·수집 경로**(§7.5) — repo 내 미정의, 제안 스키마 별도 승인.
6. **Next.js 이관 범위·순서**(§8.3 N1~N18) — 정적 산출물 이식 순서와 미구현 항목(N6·S3~S5·N18) 처리.
7. 112-A가 남긴 `results` 판정 ①·③(“홈 오버레이 검색”·로딩 스켈레톤) 수정은 이번 범위 밖으로 그대로.

---

<!-- 113A-AUDIT -->
```json
{
  "source_head": "4a7389f62a09511ebd1393aa850c6cc98f063689",
  "pr195_head": "839d169f4dd665e2ce0b6a21d15ac632351ca7cb",
  "pr195_files": 2,
  "pr195_add": 1568,
  "pr195_del": 0,
  "pr196_head": "760823eee4851739fb183174762c550db550c6",
  "pr196_files": 31,
  "pr196_add": 2930,
  "pr196_del": 34,
  "intersection_files": [],
  "merge_tree": {
    "source_x_195": "62f039b29f7204240ce14dd9dca94f70862c20c2",
    "source_x_196": "7e11560e456270c538b293a768f1e716b07e0d69",
    "195_x_196": "1907dc5367ba6a81eb1b225d8db76cca0bdca4f4"
  },
  "pairs_zero_conflict": ["185x196", "187x196", "185x195", "187x195", "185x187"],
  "merged_worktree": {
    "path": "work/113a-merge-check",
    "head": "a4d173aa8c9fc5ca8de85332f2ce195ae257e8ac",
    "tree": "1907dc5367ba6a81eb1b225d8db76cca0bdca4f4"
  },
  "b_cumulative_tree": "68f850302f4a77bae844e9999f151a648090b454",
  "pr196_vs_b_diff_files": [
    "docs/112b-release-candidate.md",
    "site/static/css/tool-pages.css",
    "site/static/js/tool-pages.js",
    "tests/112b/test_112b.py"
  ],
  "missing_from_196": {
    "pr185_files": 14,
    "pr187_files": 1,
    "total": 15,
    "pr185_in_196": false,
    "pr187_in_196": false,
    "pr185_in_source": false,
    "pr187_in_source": false
  },
  "test109a": {
    "file": "tests/109a/test_109a_readiness.py",
    "lines": "241-242",
    "fixed_in_196": false,
    "passed": 131,
    "failed": 1,
    "skipped": 0,
    "fail_text": "dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)"
  },
  "feed_badges": {
    "genshin_line": 1147,
    "genshin": "7.2",
    "genshin_target": "7.3",
    "starrail_line": 1149,
    "starrail": "4.7",
    "starrail_target": "4.8",
    "reflected_in_196": false
  },
  "validation": {
    "build_exit": 0,
    "check_content_pages": 123,
    "check_html": 162,
    "check_errors": 0,
    "check_warnings": 0,
    "run_js_tests_exit": 0,
    "verify_images_hubs": 14,
    "verify_images_errors": 0,
    "verify_images_warnings": 0,
    "tests": {
      "094a": "172 passed · 0 failed",
      "096a-consistency": "39 passed · 0 failed",
      "103a": "23 passed · 0 failed",
      "104a": "14 OK",
      "107b": "2 OK",
      "108b": "3 OK",
      "109a": "131 passed · 1 failed",
      "109b": "2 OK",
      "110a": "10 OK",
      "110b": "12/12",
      "111a": "47 passed · 0 failed",
      "111b": "3 OK",
      "112a": "180 passed · 0 failed",
      "112b": "ok"
    }
  }
}
```

<!-- 113A-MISSIONS -->
```json
{
  "source": "data/game-data/silver-palace/missions.json",
  "rows": 52,
  "top_level_keys": [
    "verified_at",
    "checked_at",
    "sources",
    "status",
    "note",
    "rows"
  ],
  "columns_109a_10": [
    "status",
    "slug",
    "title",
    "aliases",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
    "source_url"
  ],
  "actual_fields": [
    "slug",
    "status",
    "category",
    "title",
    "aliases",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
    "source_url",
    "tip",
    "likes"
  ],
  "extra_fields": [
    "category",
    "tip",
    "likes"
  ],
  "field_counts": {
    "slug": 52,
    "status": 52,
    "category": 52,
    "title": 52,
    "aliases": 52,
    "next_action": 52,
    "location_or_requirement": 52,
    "steps": 52,
    "game_version": 52,
    "verified_at": 52,
    "source_url": 52,
    "tip": 52,
    "likes": 52
  },
  "types": {
    "slug": "string",
    "status": "string",
    "category": "string",
    "title": "string",
    "aliases": "array",
    "next_action": "string",
    "location_or_requirement": "string",
    "steps": "array",
    "game_version": "string",
    "verified_at": "string(date)",
    "source_url": "string(url)",
    "tip": "string",
    "likes": "integer"
  },
  "status_counts": {
    "published": 52
  },
  "verified_at_values": [
    "2026-12-15",
    "2026-12-16",
    "2026-12-30"
  ],
  "game_version_values": [
    "1.0"
  ],
  "categories": [
    "단서",
    "육성",
    "자물쇠",
    "전투"
  ],
  "unique_slugs": 52,
  "alias_len": [
    5,
    33
  ],
  "steps_len": [
    3,
    14
  ],
  "likes_values": [
    0
  ],
  "source_url_unique": 22,
  "loader_required": [
    "slug",
    "status",
    "category",
    "title",
    "steps"
  ],
  "hub_required": [
    "slug",
    "title",
    "next_action",
    "location_or_requirement",
    "game_version",
    "verified_at"
  ],
  "sheet_sync_refs": 0,
  "proposed_10": [
    "status",
    "slug",
    "title",
    "category",
    "aliases",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at"
  ],
  "proposed_extra": [
    "source_url",
    "tip",
    "likes"
  ]
}
```

<!-- 113A-SQL -->
```json
{
  "status": "113-A 시점 미정의(repo 내 부재) → 116-A(PR #204)에서 supabase/schema.sql·analytics.sql 제안 DDL 반영",
  "table": "search_events",
  "columns": ["id", "occurred_at", "session_id", "device_id", "term_key", "term_display", "event_name", "results", "lang", "page_path"],
  "pii_forbidden_columns": ["email", "phone", "name", "ip", "ip_address", "user_agent", "address"],
  "pii_check_columns": ["term_key", "term_display"],
  "indexes": ["search_events_occurred_idx", "search_events_term_time_idx", "search_events_device_time_idx", "search_events_session_idx"],
  "rls_enabled": true,
  "results_min_check": -1,
  "exclude_results_lt_zero_from_metrics": true,
  "session_anchor_ms": 1800000,
  "window_kst": ["2026-12-11T00:00:00+09:00", "2026-12-25T00:00:00+09:00"],
  "window_utc": ["2026-12-10T15:00:00Z", "2026-12-24T15:00:00Z"],
  "repo_sql_files": 2,
  "repo_supabase_refs": 1,
  "ga4_sends_raw_q": false
}
```

<!-- 113A-MIGRATION -->
```json
{
  "html_total": 162,
  "html_per_lang": {
    "ko": 41,
    "en": 41,
    "zh-hant": 41
  },
  "html_non_lang": 39,
  "search_entries": 399,
  "search_build_id": "2f70ea7b0e",
  "search_kinds": {
    "character": 48,
    "game": 54,
    "guide": 84,
    "hub": 3,
    "page": 24,
    "tool": 186
  },
  "search_langs": {
    "en": 127,
    "ko": 145,
    "zh-Hant": 127
  },
  "i18n_languages": [
    "ko",
    "en",
    "zh-Hant"
  ],
  "i18n_default": "en",
  "i18n_strings": 741,
  "extra_hubs": 15,
  "tool_pages_total": 15,
  "tool_pages_published": 15,
  "codes_html": 4,
  "feed_html": 1,
  "guides": 28,
  "registry_games": [
    "ananta",
    "palworld-mobile",
    "dednet",
    "gta-6"
  ],
  "game_data_games": [
    "silver-palace"
  ],
  "sitemap_urls": 156,
  "sitemap_hreflang": 560,
  "feed_items": 20,
  "localstorage_key_literals": 98,
  "merged_i18n_strings": 741,
  "merged_search_build_id": "b3cd426ae4",
  "merged_localstorage_key_literals": 98,
  "gap_ids": [
    "N1",
    "N2",
    "N3",
    "N4",
    "N5",
    "N6",
    "N7",
    "N8",
    "N9",
    "N10",
    "N11",
    "N12",
    "N13",
    "N14",
    "N15",
    "N16",
    "N17",
    "N18"
  ]
}
```
