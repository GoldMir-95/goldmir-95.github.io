# [197-C] Batch-2 최종 결합 게이트 (4-PR + 5-PR `#351`) & 실배포 원샷 가이드

## 작업 방향성 점수 (100점 만점 · 197차 자가 평가)

- **전체 현재 작업 흐름: `74 / 100` (⚠️ 80점 미만 경고 — 즉시 배포 전환 필요)**
  - 좋은 수리(`#349` 통합검색 `0→273`건 · `#351` 별칭 `620→740`개 · `#347` `44px`/메타 CTR)가 전부 Draft PR에만 갇혀 **현재 라이브 `source`(`870a7da`)에서는 `/api/search/unified`가 지금도 `8/8 missing`(`x-search-items: 0`)을 반환**한다.
  - 미병합 상태에서 QA-only Draft PR(`#337~#350` + 이번 `197-C`)이 누적되는 건 명백한 비효율이며, 이 PR을 **Batch-2 배포 전 마지막 QA 게이트**로 종결하고 즉시 병합·배포로 전환할 것을 역제안한다.
- **이번 `197-C` 작업 자체: `86 / 100`** (통과 — 배포 승인 즉시 **`95점+`** 도약)

| 평가 항목 (각 25점) | 전체 흐름 | 이번 `197-C` | 핵심 근거 |
|---|---:|---:|---|
| 1. 실유저 체감 가치 | 18 | 22 | 라이브 `x-search-items: 0` 실측, JSON-LD FAQ `SILVERPALACE1214` 잔존(1+25건) 및 `q=실버` `9→10` 향상 실증 |
| 2. 유입·전환 임팩트 | 22 | 23 | `4-PR` + 신규 `PR #351`(`196-A` 별칭 120개) **5-PR 원샷 패키지**로 통합검색 적중률·CTR 동시 개선 확정 |
| 3. 효율성·낭비 0% | **13** | 19 | 코드 무수정·0-충돌 배포 명령·close 12건 확정 완료(단, QA Draft PR 1건 추가 누적 자체를 `-6점` 감점) |
| 4. 1단계 본질 정렬 | 21 | 22 | `첫 검색 브라우저 200개 · 14일 재검색률 15%` 달성은 **배포 후에만 시작** — 더 이상 검증 문서 증식 금지 |
| **합계** | **`74 / 100` ⚠️** | **`86 / 100`** | **권고: 지금 바로 5-PR Batch-2 실배포 + 구형 PR 정리** |

---

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **4-PR 임시 병합 SHA (197-C 기본 명세)**: `c06c676` (`#347 75b77c8` + `#345 5836258` + `#346 c18cc56` + `#349 48df1d7`)
- **5-PR 임시 병합 SHA (확장 풀 패키지)**: `f1d8e35` (`c06c676` + `#351 7e6c237`)
- **근거 JSON**: `reports/197c-batch2-final-evidence.json`
- **최종 판정**:
  - **4-PR (`#347 → #345 → #346 → #349`)**: **✅ `READY_BATCH2_4PR`**
  - **5-PR (`#347 → #345 → #346 → #349 → #351`)**: **✅ `READY_BATCH2_5PR`** (런타임 버그 **0건** · 충돌 **0건** · 10쌍 파일 중복 **0건**)

---

## 1. 4-PR & 5-PR 결합 게이트 결과

| 검증 항목 | 4-PR (`c06c676`) | 5-PR (`f1d8e35`, `+ #351`) | 비고 |
|---|---|---|---|
| 파일 중복 / 병합 충돌 | 6쌍 `0` / 충돌 `0` | **10쌍 `0` / 충돌 `0`** | `ort` 전략 클린 머지 |
| `build.py --clean` / `check_build.py` | 콘텐츠 123 · HTML 162 · `0/0` | 콘텐츠 123 · HTML 162 · `0/0` | 오류 0 · 경고 0 |
| `verify_images.py` / `run_js_tests.py` | `0/0` / 통과 | `0/0` / 통과 | 허브 15종 · 대표 18장 |
| `194b` / `195b` 단독 테스트 | `194b ok` / `195b ok` | `194b ok` / `195b ok` | 장르 탭 44px · 실버/LoL 메타 |
| `node nextjs-app/scripts/sync-search-data.mjs` | 필수 6/6 · 선택 1/2 · skip 1 | **필수 6/6 · 선택 1/2 · skip 1** | `lol/duo-synergy.json` 정직 skip |
| `missions.json` 별칭 합계 | `620` (`[4, 25]`) | **`740` (`+120`, `[5, 33]`)** | sha256 `57438cf2… → 70ce3277…` |
| `tests/196a/` | — | **`9 passed`** | 스키마·별칭·쿠폰 패치 |
| `tests/195a/` | (196-C 기준 `16 pass, 1 skip`) | `15 passed, 1 failed, 1 skipped` | fail: `q=실버` `9→10` 향상 / skip: `.next` 부재 |
| `pytest` 12개 스위트 | — | **`170 passed, 2 skipped, 8 subtests`** | 런타임 실패 **0** (`pglast` 5F+8E · 스냅샷 결합 5F) |
| `tests/121a/` | — | `70 passed, 1 failed` | `test_alias_expansion_totals_and_bounds` (`620→740`) |
| `191b` 빈 방 / `188b` / `189b` / `arc_mobile_height` | — | **`120/0` / `6/6` / `9/9` / `0 failures`** | 비회귀 |
| `auto_refresh_stale_hubs.py` / `audit_seo_schema_rich.py` | — | `silver-palace fresh(2026-12-28)` / `pass(0/0)` | `lol`/`tft` age=2 fresh |
| Playwright 9뷰포트 × 3회 | **9/9 PASS** (`max_cls 0.0374` · `max_lcp 592ms`) | **9/9 PASS** (`max_cls 0.0411` · `max_lcp 644ms`) | `ovf <= 0` · 자사 `console.error 0` · `pageerror 0` |
| `191-B` E2E (`empty_rooms`/`silver_basis`/`my_sync`) | `True` / `True` / `True` | **`True` / `True` / `True`** | — |

### 5-PR 결합 시 발견된 스냅샷 결합 4곳 (6건 · 런타임 결함 0건)

모두 형제 PR이 구형 기준선을 개선하면서 발생한 테스트 상수 차이이며, 5-PR 일괄 병합 후 별도 1커밋으로 상수만 맞추면 즉시 해소된다:
1. `tests/121a/test_121a_missions_integrity_and_puzzles.py` (1건): `620` → **`740`**, `[4, 25]` → **`[5, 33]`** (`#351` 의도된 별칭 추가).
2. `tests/195a/test_195a_vercel_unified_search_fix.py` (1건): `q=실버` 기대 `total: 9` → 실제 **`total: 10`** (`#351` 별칭 동기화로 적중 향상).
3. `tests/193a/test_193a_deliverables.py` (2건): TSV 검증이 `#351` 적용 전 `missions.json`(`620`)을 기준으로 가정.
4. `tests/194a/test_194a_day1_7_ctr_and_ananta.py` (2건): `TestHubCtrAudit`가 `#347 75b77c8` 수정 전 `silver-palace` 156자 설명(`…` 말줄임)을 기준으로 가정(현재 **`86`자**).
- 별도 환경 의존: `tests/175a` 5 failed + `tests/194a TestPlaybookSql` 8 errors는 전부 본 VM 내 `pglast` 미설치 때문.

---

## 2. PR #349 (`195-A`) · PR #351 (`196-A`) 통합검색 교차 확인

- **PR #349 CI**: `Build and test` pass(13s/15s) · `screenshots` pass(40s) · `Vercel` pass(`Deployment has completed`).
- **현재 라이브 프로덕션 기준선 (`870a7da`) 실측**:
  - `GET https://goldmir-95-github-io.vercel.app/api/search/unified?q=ㅅㄱㅌ` → `HTTP/2 200`, **`x-search-items: 0`**, **`8/8 sources: missing`** (지금 실유저 통합검색이 실제로 0건 반환 중 — 배포가 최우선 P0인 결정적 근거).
- **PR #349 Preview URL 프로브**:
  - `https://goldmir-95-github-io-git-feat-195a-vercel-uni-93a4bb-goldmir-95.vercel.app/api/search/unified?q=ㅅㄱㅌ`
  - 결과: 본 VM 샌드박스에서 `curl: (6) Could not resolve host` (branch preview 별칭 호스트 DNS 미해석 · PR #349 문서 기준 Vercel SSO `302` 보호). 허위 성공 보고 없음 — 배포 직후 프로덕션 `curl`로 최종 확정.
- **5-PR 번들 색인 항목 합계 (`X-Search-Items: 273`, `7/8 ok`)**:
  - `silver-palace-missions`: `52` (별칭 `740`개) · `silver-palace-characters`: `20` (`attributes`: `7` 속성 보강) · `lol-champions`: `173` · `lol-duos`: `0` (`missing` 정직 폴백) · `tft-decks`: `11` · `coupons`: `2` · `tools`: `15`.
- **번들 `missions.json` 실유저 별칭 적중 확인**:
  - 정확 일치: `비번`·`암호`·`패스워드` → 금고 7행, `에버모어 비행선 보스` → `the-peak-airship`, `노스 처치 쿼터` → `lockbox-north-church`(외 1), `스패로우 포스트` → `lockbox-central-toroid`, `투 서브 앤 프로텍트` → `set-role-matrix`.
  - 토큰 일치: `콘도르 보스` → `boss-bloodweeper-vulture` (단일 부분문자열이 아닌 `콘도르` + `보스` 토큰 분리 적중 확인).

---

## 3. 핵심 4종 실측 & 5대 허브 메타 현황 (`c06c676` / `f1d8e35`)

| # | 핵심 항목 | 실측 결과 | 상태 |
|---|---|---|---|
| **1** | `/api/search/unified` (`#349` + `#351`) | 번들 `7/8 ok`·`273`건·별칭 `740`개 준비 완료. 현재 라이브 `870a7da`는 **`0`건 (`8/8 missing`)**. Preview는 VM DNS `curl (6)` | ⚠️ 배포 직후 프로덕션 `curl` 확정 |
| **2** | 모바일 `390×844` 8페이지 원핸드 | **8/8 페이지 `font-size < 16px`: `0`건 · `< 44px` 버튼: `0`건 (`minBtnH: 44px`) · `ovf <= 0px`** | ✅ PASS |
| **3** | `/codes/` 복사 → `nexa:codes:used` → `/ko/` 배지 | **`nexa:codes:used` 영속 저장 PASS** (`{"genshin:PJ2KEBRAYSRM":true}` 새로고침 유지). `/ko/`에는 `[data-home-codes-badge]` DOM 없음 | ⚠️ 배지 마운트 `197-B` 대기 |
| **4** | `SILVERPALACE1214` & 5대 허브 메타 & 9뷰포트 | `meta description`·`og:description` **0건** 확인. **단, `<head>` JSON-LD `FAQPage` 질문에 `1`건 + 본문에 `25`건(21줄) 잔존 발견!** 9뷰포트 × 3 **9/9 PASS** | ⚠️ JSON-LD·3허브 `197-B` 대기 / 9VP PASS |

### 5대 허브 + `/ko/` 렌더링 메타 실측표

| 허브 | `<title>` (길이) | `meta description` 길이 | 비고 |
|---|---|---:|---|
| `/silver-palace/` | `실버 팰리스 공략 \| 캐릭터 20명 도감·파티 빌더·활력·천장 계산` (37) | **86** (`og` 68) | 메타 0건 OK / **JSON-LD FAQ `1`건 + 본문 `25`건 잔존** |
| `/lol/` | `LoL 챔피언 티어표 · 빌드 · 룬 · 카운터 \| NEXA` (33) | **72** (`og` 44) | ✅ CTR 정합 완료 (`75b77c8`) |
| `/tft/` | `롤토체스 시즌 19 19.2 메타 덱 티어표 · 아이템 조합표 \| 현재 패치 19.2` (47) | 118 (`og` 85) | `19.2` 중복 (`197-B` 대기) |
| `/pokemon/` | `포켓몬 챔피언스 사용률 랭킹 · 18타입 상성 계산기 \| 포챔스` (35) | **127** (`og` 61) | 120자 초과 (`197-B` 대기) |
| `/arc-raiders/` | `아크 레이더스 무기 티어 · 로드아웃 플래너 \| 맵·ARC 공략 2.11.0` (42) | **142** (`og` 74) | 120자 초과 (`197-B` 대기) |
| `/ko/` | `NEXA · 게임별 캐릭터·계산기·지도·티어표를 한 화면에` (32) | **125** (`og` 110) | `og:description` 말줄임 `…` · `[data-home-codes-badge]` 없음 (`197-B` 대기) |

---

## 4. 운영자 승인 시 Batch-2 즉시 병합·배포 & 정리 명령

```bash
# 권장 5-PR 원샷 순서 (충돌 0 · 10쌍 중복 0 · 통합검색 0→273 + 별칭 620→740 동시 반영)
git fetch origin source \
  pull/347/head:pr-347 pull/345/head:pr-345 pull/346/head:pr-346 \
  pull/349/head:pr-349 pull/351/head:pr-351
git checkout source && git merge --ff-only origin/source
git merge --no-ff pr-347 -m "Merge pull request #347 (192-B + 194-B + 195-B partial)"
git merge --no-ff pr-345 -m "Merge pull request #345 (194-A)"
git merge --no-ff pr-346 -m "Merge pull request #346 (193-A)"
git merge --no-ff pr-349 -m "Merge pull request #349 (195-A: Vercel unified search bundle)"
git merge --no-ff pr-351 -m "Merge pull request #351 (196-A: missions.json +120 aliases)"
git push origin source

# 4-PR 폴백 (#351 제외 시): #347 -> #345 -> #346 -> #349
# 소유권 엄격 폴백 (#342 보류 시): #338 -> #341 -> #345 -> #346 -> #349 -> #351

# 배포 완료 직후 프로덕션 검증 (7/8 ok · X-Search-Items: 273 · 별칭 적중)
for q in "%E3%85%85%E3%84%B1%E3%85%8C" "%E3%84%B9%E3%85%85%E3%85%87" "%EC%8B%A4%EB%B2%84" "%EB%B9%84%EB%B2%88"; do
  echo "=== q=$q ==="
  curl -sS -D - "https://goldmir-95-github-io.vercel.app/api/search/unified?q=$q" | head -n 20
done
for p in /ko/ /silver-palace/ /lol/ /tft/ /pokemon/ /arc-raiders/ /codes/; do
  curl -s -o /dev/null -w "$p %{http_code}\n" "https://goldmir-95.github.io$p"
done
```

### 병합 후 정리(close) 대상 PR (12건)
- `#347`에 흡수됨: **`#338`, `#341`, `#342`**
- 대체된 과거 QA Draft PR: **`#333`, `#335`, `#337`, `#339`, `#340`, `#343`, `#344`, `#348`, `#350`**

---

## 5. 재현 명령

```bash
python3 -m unittest discover -s tests/197c -v
/opt/pipx/bin/pytest tests/197c/ -v
```
