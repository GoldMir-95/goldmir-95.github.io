# 112-A — 결과 0건 검색어·14일 KST 재검색률 집계 기준 최종 검증 · PR #189~#194 통합 정합성 점검

> 112-A · 2026-12-25 02:10 KST · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본, 2026-12-24 16:34 KST) → 작업 브랜치 `feat/112a-zero-result-search-and-pr189-194-audit`
> 범위: 읽기 전용 검증 + 문서(`docs/112a-search-metrics-and-pr189-194-audit.md`) · 회귀 테스트(`tests/112a/test_112a_search_and_integration.py`) 신규 2파일.
> **코드·데이터·CSS·워크플로·`config.json` 수정 0건**, `dist/**`·`work/` 미커밋, 112-B(뮤즈) 범위 무수정, #185~#194 브랜치 수정 없음, 병합·운영 배포 없음.

---

## 0. 결론 요약

1. **0건 검색어 TOP 20 · 14일 KST 재검색률** — 109-A(PR #190)가 처음 정의한 골격(GA4 일별 0건 비율 + 로컬 표본의 검색어별 지표)은 유효하다. 코드(`chrome.js`·`search.js`)와 대조해 **7가지를 확정·보완**했다(§2.2). 핵심: 세션 규칙을 실제 `record()`와 같은 **세션 시작 anchor**(`now - session_start > SESSION_GAP`)로 확정, 집계 키는 `squish`(공백 제거형) 확정, `results < 0`·1자 검색어·동률 정렬 기준 확정. 합성 78건 고정 표본으로 TOP 20·지표를 계산해 문서에 스냅샷으로 고정했고 `tests/112a` 가 완전 일치를 검사한다.
2. **PR #189~#194 통합** — 개별 PR #185~#194 는 모두 최신 `source` 기준 충돌 0(`git merge-tree` exit 0)이지만, **#189~#194 여섯 개는 어떤 순서로 넣어도 충돌 0인 순열이 없다**(720 순열 전수 검사 0개). ① #189(`109-B`)가 #186+#188 변경을 통째로 품고 있어(실제 추가 차이 4파일 +53/−6) #186·#188 과 충돌하고, ② #192(`110-B`)가 `tool-pages.css`·`tool-pages.js` 에서 #189(계승한 107-B)와 충돌한다.
   - 포함(#185~#188) 권장 순서: `#185 → #186 → #187 → #188 → #189 → #190 → #191 → #192 → #193 → #194` — 충돌 해소 2곳(#189 3파일은 **#189 판본 채택**, #192 2파일은 **양쪽 블록 병존**)
   - 단독(#189~#194) 권장 순서: `#189 → #190 → #191 → #192 → #193 → #194` — 충돌 해소 1곳(#192)
   - 두 순서 모두 누적 병합본에서 `build.py --clean` ✅ · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` ✅ · `verify_images.py` **오류 0 · 경고 0** · 각 PR 신규 테스트 통과.
   - 다만 **#190·#191을 함께 넣으면 `tests/109a/test_109a_readiness.py` 1건이 반드시 FAIL** 한다(109-A가 "110-A 별칭은 아직 없음"을 고정했고 #191이 별칭을 넣음 — §3.6, 한 줄 수정안).
   - 후속 수정 항목: `/feed/` 바로가기 `원신 허브 7.2`(1147행)·`스타레일 허브 4.7`(1149행) → 허브 현행 버전 7.3·4.8 과 어긋남(§3.8).

---

## 1. 기준 상태 · 검증 방법

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `source` | `4a7389f62a09511ebd1393aa850c6cc98f063689` (`Merge pull request #184 from GoldMir-95/feat/release-2026-12-24-all`, 2026-12-24 16:34:27 +0900) |
| 작업 시작·종료 시 `origin/source` | 변동 없음(같은 SHA) |
| 작업 브랜치 | `feat/112a-zero-result-search-and-pr189-194-audit` (기준 `4a7389f6`) |
| 임시 누적 시뮬레이션 | detached 워크트리 `work/112a-merge-check` (`git worktree add --detach`, 기준 `4a7389f6`, push 없음 · 검증 뒤 `git worktree remove`) |
| 병합 시뮬레이션 도구 | `git merge-tree --write-tree`(Git 2.47.3, 객체만 생성) + detached 워크트리에서 실제 `git merge --no-ff`(로컬 커밋만, push 없음) |
| 검증 대상 PR | #185~#194 (10개, 전부 Draft · open) |

---

## 2. 결과 0건 검색어 TOP 20 · 14일 KST 재검색률 — 집계 기준 최종 검증

### 2.1 원천과 스키마 (코드 사실 재확인, 2026-12-25 02:10 KST)

| 원천 | 담는 값 (코드 근거) | 할 수 있는 것 | 한계 |
|---|---|---|---|
| **GA4** `search` / `search_no_result` | `sanitizeForForward` 를 거친 payload: `results`(숫자) · `lang` · `has_q`(bool) · `q_len`(버킷) · `page_location`(origin+pathname) · `page_referrer:""`. **검색어 원문 `q` 없음** (`SAFE_KEYS` 에 `q` 없음 — `q` 는 `has_q`·`q_len` 으로만) | 일별(KST) **0건 비율** `zero_result_rate(d) = search_no_result(d) ÷ (search(d)+search_no_result(d)) × 100`, `q_len` 버킷 분포, 검색 실행·0건 건수 추이 | 검색어 원문이 없어 **검색어별 0건 목록·14일 재검색률은 GA4만으로 산출 불가** |
| **브라우저 로컬** `localStorage["nexa:analytics:v1"]` | `searches.terms[q] = {n, empty, last}` (최대 **40종**; `q = clean(term,60).toLowerCase()`) · `searches.total/empty` · `events[]` `{e:"search"\|"search_no_result", t, q, results, lang}` 최근 **120건** · `sessions` · `session_start` · `SESSION_GAP = 30분` · `SEARCH_IDLE = 800ms` | 0건 검색어 원문·정규화·세션 재구성·재검색 판정을 **계산할 수 있는 유일한 원천**(DNT/GPC·옵트아웃이면 비어 있음) | 브라우저 1대. `events` 120건 상한 → 고빈도 사용자는 14일 창이 다 안 남을 수 있음. `terms` 40종 상한(오래 안 쓴 것부터 삭제). 사이트 전체 자동 집계 불가(백엔드 없음·원문 미전송) |
| **`dist/assets/data/search.json`** | 색인 399 entry (`kind·cat·lang·title·url·keys`, 선택 `slug·sub·badge…`) | 0건 검색어가 색인 어디에도 없는지 원인 분류 | 사용자 검색 로그가 아님 |

### 2.2 109-A 기준 대비 확정·보완 (최종 표)

| # | 항목 | 109-A 정의(2.3절) | **112-A 최종 확정** | 근거·이유 |
|---|---|---|---|---|
| 1 | **세션** | "t 간격이 30분을 초과하면 새 세션" | **세션 시작 anchor**: 첫 이벤트 시각 `session_start`, `t − session_start ≤ 30분(1,800,000ms)` 은 같은 세션, `>` 이면 그 이벤트부터 새 세션 | `chrome.js record()`: `if (!store.session_start \|\| now - store.session_start > SESSION_GAP)`. 이 기준이어야 `store.sessions` 와 재구성 세션 수가 같아짐. 109-A 문구(직전 이벤트와의 간격)는 예: 0·20·40분 → 1세션(간격 기준) vs 2세션(anchor) 으로 달라짐 |
| 2 | **집계 키** | "집계 행 = 정규화 검색어 1개", "0건 판정은 squish 기준" | **키 = `squish(term)`** (normalize 후 공백 제거), 표시는 최초 등장 `normalize` 형태 | search.js 매칭이 공백 무시(`squish`)라 `실버 팰리스`↔`실버팰리스` 는 같은 검색어. normalize 키만 쓰면 같은 검색어가 두 행으로 갈라져 재검색률이 낮게 잡힘 |
| 3 | **동의어/별칭** | 명시 없음 | **합산하지 않음**. 110-A 별칭(`ㅅㅂㅍㄹㅅ`→실버 팰리스 등)은 색인 `keys` 로 검색을 돕는 것이지 검색어 동의어 사전이 아님 → 별개 키 | 사전 병합 규칙 없음·임의 매핑 금지. 별칭으로 결과가 바뀐 검색어는 `0건 후 재검색 여부` 의 "해소"로 드러남 |
| 4 | **`results < 0`** | "제외하고 search 건수에 넣지 않거나 별도 표기" | **제외 + 별도 건수 `unknown_results_events` 항상 표기**. 분모·분자 어디에도 넣지 않음 | 모호한 "넣지 않거나" 제거. `countResults()` 가 목록 없을 때 `-1` 반환 |
| 5 | **1자 검색어** | "'기타(1자)'로 묶거나 제외" | **지표 분모·분자에는 포함**하되 TOP 20 개별 행에서는 빼고 `기타(1자)` 1행으로 `terms·n·empty` 합산 | `롤` 같은 정상 1자 검색어가 지표에서 빠지면 왜곡. 자모 1자(`ㄱ`) 노이즈는 개별 노출만 막음 |
| 6 | **TOP 20 동률** | empty↓ → n↓ → last 최신순(3단계) | 3단계 + **동률이면 키 유니코드 코드포인트 오름차순**. 비교 키 `(−empty, −n, −last(ms), key)` | 완전 동률에서 순서가 실행마다 달라지지 않게(결정론) |
| 7 | **TOP 20 원천·창** | 원천·기간 명시 없음 | **14일 KST 창(지표와 같은 창) 안의 로컬 `events[]`** 에서 계산 | `terms` 맵은 all-time 집계이고 세션 정보가 없음 |

### 2.3 최종 규칙 (확정본)

#### 2.3.1 정규화 · 집계 키
1. 저장(이미 적용): `chrome.js trackSearch` — `clean(term, 60).toLowerCase()` (공백 축약·trim·60자 절단·소문자). 800ms(`SEARCH_IDLE`) 정지 또는 Enter 로 1건. 직전 검색어(`lastTerm`)와 같으면 무시, 입력창을 비우면 `lastTerm = ""`.
2. 2차 정규화(참조 구현 `normalize_term`, `search.js normalize()` 이식): `toLowerCase → NFKC → U+1100~1112(호환 자모가 NFKC 후) 를 CHO(ㄱ~ㅎ) 로 복원 → SQUASH(공백 · , . / | ( ) { } ' " ’ - _ ・ : ; +) → 공백 → 연속 공백 1개 → trim`.
3. 집계 키 `squish(term) = normalize(term).replace(" ", "")`. 초성만 입력(`JAMO_ONLY /^[ㄱ-ㅎ]+$/`) 은 그대로 별도 키로 유지. 표시 문자열은 최초 등장한 `normalize` 형태.

#### 2.3.2 14일 KST 창 (반열린 구간)
- 기준일 D(KST) → **`[D−13 00:00:00 KST, D+1 00:00:00 KST)`** = 14개 KST 달력일 = UTC **`[D−14 15:00:00Z, D 15:00:00Z)`** (KST = UTC+9, DST 없음).
- 판정은 이벤트 시각 `t`(epoch ms). 시작 정각 포함, 끝 정각 미포함. GA4 날짜 차원은 속성 시간대 Asia/Seoul 전제.

#### 2.3.3 세션 재구성 (anchor)
- `events[]` 를 `t` 오름차순(같은 시각은 기록 순) 정렬 → 첫 이벤트 시각이 `session_start`.
- 이후 이벤트가 `t − session_start ≤ 1,800,000ms` 이면 같은 세션, `>` 이면 그 이벤트부터 새 세션(`session_start = t`). `chrome.js record()` 와 동일.
- 경계: 정확히 30:00.000 → 같은 세션, 30:00.001 → 새 세션. 예: 0·20·40분 → 2세션.

#### 2.3.4 재검색 · 지표 공식
- **재검색**: 같은 집계 키가 14일 창 안에서 **서로 다른 세션 2개 이상**에서 검색된 것. 같은 세션 반복(오타·수정) 제외.
- **14일 KST 재검색률(주 지표, 검색어 기준)**: `재검색된 검색어 수 ÷ 14일 창 안 검색된 검색어 수 × 100`.
- **보조(브라우저 기준)**: `재검색을 1회 이상 한 브라우저 수 ÷ 검색 이벤트를 1회 이상 보낸 브라우저 수 × 100`. 로컬 표본 1대에서는 0 또는 100이라 의미 없음 → 여러 대 표본 합산 시에만.
- **0건 후 재검색률**: 분모 = 14일 창 안 `search_no_result`(0건) ≥1 인 검색어 수; 분자 = 그중 (a) 다른 세션에서 다시 검색되었거나 (b) 그 뒤 `search`(결과 있음, `results ≥ 0`) 이벤트가 있는 검색어 수. `= 분자 ÷ 분모 × 100`.
- **GA4 일별 0건 비율**: `zero_result_rate(d) = search_no_result(d) ÷ (search(d)+search_no_result(d)) × 100`. `results < 0` 이벤트는 제외하고 별도 건수 기재.
- **표기**: 비율은 소수 둘째 자리 반올림(사사오입 `ROUND_HALF_UP`)과 `%`. 분모 0 → `N/A`(0% 로 적지 않음). 분자·분모 수치 항상 병기. 값이 없으면 "측정 전 — 수치 없음"(추정 금지).

#### 2.3.5 0건 검색어 TOP 20
- 대상: 14일 창 안 로컬 이벤트에서 `empty ≥ 1`(0건)인 보통 길이(키 2자 이상) 키.
- 정렬: `empty` 내림차순 → `n` 내림차순 → `last`(최신 epoch ms) 내림차순 → **키 코드포인트 오름차순**.
- 열: `순위 | 검색어(표시) | n | empty | empty율(%) | sessions | 마지막 KST | 0건 후 재검색`
  - `n` = 창 안 이벤트 수(결과 있음 + 0건), `empty` = 0건 이벤트 수, `empty율 = empty ÷ n × 100`, `sessions` = §2.3.3 세션 수, `마지막 KST` = `YYYY-MM-DD HH:MM:SS`.
  - `0건 후 재검색` 값: `재검색` / `해소` / `재검색·해소` / `없음`. `n < 3` 은 `표본 적음` 표시.
- 1자 검색어(키 길이 1)는 개별 행 대신 `기타(1자)` 1행(검색어 목록·n·empty 합계)으로 표시하고 지표에는 포함한다.

#### 2.3.6 제외 · 특수값
- **PII 제외**: 이메일(`/[^\s@]+@[^\s@]+\.[^\s@]+/`) · 전화(`/\+?\d[\d\s-]{7,}\d/`) 가 검색어에 매칭되면 목록·지표에서 제외(건수만). `chrome.js scrubPII()` 와 같은 패턴.
- `results < 0` 이벤트: 모든 비율에서 제외, `unknown_results_events` 로 별도 표기.
- 60자에서 잘린 값은 잘린 형태로만 집계(복원 금지).
- 로컬 표본은 기기 밖으로 나가지 않음. 표본 파일은 `dist/`·저장소에 커밋하지 않음. GA4 에는 `has_q`·`q_len` 만.

#### 2.3.7 GA4 로 할 수 있는 것 / 없는 것
- 할 수 있음: 일별 0건 비율, `q_len` 버킷 분포, 검색 실행·0건 건수 추이(GA4 집계, 로그인 후).
- 할 수 없음: **검색어 원문을 전송하지 않으므로**(`SAFE_KEYS` 에 `q` 없음, `q` → `has_q`·`q_len`) 검색어별 0건 목록 · 14일 재검색률 · 0건 후 재검색률. → **로컬 표본 내보내기(수동)로만** 산출. 사이트 전체 자동 집계는 익명 수집 엔드포인트 등 별도 결정 필요(원문 미전송 원칙과 충돌 없는 설계).

#### 2.3.8 `results` 판정 주의 (109-A ①·② + 이번 추가 ③·④)
| # | 사실 (코드 근거) | 영향 |
|---|---|---|
| ① | `countResults()` 는 **문서 전체의 첫** `[data-search-results]` · `[data-search-empty]` 를 읽음. 홈(`dist/ko/index.html`)은 검색창이 2개(`q-inline` → `q-overlay` 순서, 둘 다 `data-search-results`·`data-search-empty` 각 1) | **홈 오버레이 검색은 항상 인라인 목록(비어 있음)을 읽어 `results: 0` → `search_no_result` 로 기록**된다(인라인으로 검색하지 않은 경우). 홈 오버레이 검색은 0건 비율을 과대집계 |
| ② | 목록 요소가 없으면 `countResults()` 는 `-1` 반환 | GA4·로컬에 `results:-1` 이 갈 수 있음 → §2.3.4에 따라 제외·별도 표기 |
| ③ (신규) | 색인 로딩 중(`!cache`) `runQuery` 는 목록에 `<li class="quick-skeleton">` **3개**(로딩 스켈레톤)을 넣고 empty 를 숨김(`empty.hidden = true`) → `countResults()` = 3 | 첫 검색이 색인 로드보다 먼저 기록되면 **실제 0건이어도 `results: 3`(결과 있음)으로 집계**될 수 있음(0건 과소집계). 로드 실패 때도 스켈레톤 3개가 남아 같은 현상 |
| ④ (신규) | `trackSearch` 의 `lastTerm` 은 **직전 검색어**만 기억. 입력창을 비우면(`!clean(value)`) 초기화 | 같은 검색어를 지웠다 다시 치면 **같은 세션에서도 n 이 증가**(재검색 아님 — §2.3.3 세션으로 걸러짐) |

- ①~③은 공통 `chrome.js`/`search.js` 수정 범위(112-B · 별도 승인). 이번 112-A 는 기록만 하고 수정하지 않음.

### 2.4 경계값 검증표 (`tests/112a` 가 그대로 검사, 2026-12-25)

| 항목 | 검증값 | 결과 |
|---|---|---|
| KST 14일 창 (D=2026-12-24) | `[2026-12-11 00:00:00+09:00, 2026-12-25 00:00:00+09:00)` = UTC `[2026-12-10T15:00:00Z, 2026-12-24T15:00:00Z)` | ✅ 14일 = 1,209,600,000ms |
| 시작 경계 | D−13 00:00:00.000 포함 / D−14 23:59:59.999 제외 | ✅ |
| 끝 경계 | D 23:59:59.999 포함 / D+1 00:00:00.000 제외 | ✅ |
| 다른 기준일 | D=2026-01-01 → UTC `[2025-12-18T15:00:00Z, 2026-01-01T15:00:00Z)` · KST 오프셋 항상 +9h(DST 없음) | ✅ |
| 세션 경계 | 시작+30:00.000 같은 세션 / +30:00.001 새 세션 | ✅ |
| 세션 anchor | 0·20·40분 → 2세션 / `split_sessions` 수 == `chrome.js record()` `session_start` 규칙(샘플 8건 → 3세션) | ✅ |
| 집계 키 | `실버 팰리스` == `실버팰리스`(squish) / `실팰` ≠ `실버 팰리스`(동의어 미합산) / `ㅅㅂㅍㄹㅅ` 초성 키 유지 | ✅ |
| 정규화 | NFKC · CHO 복원 · 구두점→공백 · 소문자 · 공백 축약 | ✅ |
| `q_len` 버킷 | 0 / 1-2 / 3-5 / 6-10 / 11-20 / 21+ (2·5·10·20 경계) | ✅ |
| 비율 반올림 | 9/32=28.13% · 10/28=35.71% · 65/72=90.28% · 1/3=33.33% · 2/3=66.67% · 0/0=N/A | ✅ |
| `results < 0` | 창 안 2건 → 모든 비율에서 제외, `unknown_results_events=2` | ✅ |
| PII | 이메일·전화 2건 제외 | ✅ |
| 1자 | `롤`·`ㅇ` → 기타(1자)(n=3, empty=2), 지표 포함 | ✅ |

### 2.5 고정 표본 시뮬레이션 (결정론, 2026-12-25)

- 합성 로컬 이벤트 **78건**(KST 시각 명시) · 기준일 D = 2026-12-24 · 창 `[2026-12-11 00:00, 2026-12-25 00:00) KST`.
- 입력: `tests/112a/test_112a_search_and_integration.py` 의 `fixture_events()` · 계산: 같은 파일 `analyse()`(참조 구현).
- 아래 JSON 스냅샷(`<!-- 112A-SIM -->`)과 계산 결과가 **완전 일치**해야 테스트가 통과한다(불일치 시 테스트가 어느 키가 다른지 출력).

**표본 요약** — 유효 검색 이벤트 72(search 7 · search_no_result 65) · results<0 2(제외) · PII 2(제외) · 창 밖 2(제외) · 검색어 32(1자 2종 포함) · 재검색 9/32 = **28.13%** · 0건 검색어 28 · 0건 후 재검색·해소 10/28 = **35.71%** · 표본 0건 비율 65/72 = **90.28%**

**0건 검색어 TOP 20 (표본)**

| 순위 | 검색어(표시) | n | empty | empty율 | sessions | 마지막 KST | 0건 후 재검색 |
|---|---|---|---|---|---|---|---|
| 1 | 제로검색01 | 5 | 5 | 100.00% | 1 | 2026-12-15 10:00:04 | 없음 |
| 2 | ㅅㅂㅍㄹㅅ | 5 | 4 | 80.00% | 3 | 2026-12-12 09:00:00 | 재검색·해소 |
| 3 | 제로검색03 | 4 | 4 | 100.00% | 1 | 2026-12-15 12:00:03 | 없음 |
| 4 | 제로검색02 | 4 | 4 | 100.00% | 1 | 2026-12-15 11:00:03 | 없음 |
| 5 | ㅍㅋㅁ | 3 | 3 | 100.00% | 2 | 2026-12-22 11:30:00 | 재검색 |
| 6 | 제로검색06 | 3 | 3 | 100.00% | 1 | 2026-12-16 12:00:02 | 없음 |
| 7 | 제로검색05 | 3 | 3 | 100.00% | 1 | 2026-12-16 11:00:02 | 없음 |
| 8 | 제로검색04 | 3 | 3 | 100.00% | 1 | 2026-12-16 10:00:02 | 없음 |
| 9 | 시계탑 | 3 | 3 | 100.00% | 2 | 2026-12-15 08:00:00 | 재검색 |
| 10 | 실버 팰리스 | 3 | 3 | 100.00% | 2 | 2026-12-13 11:00:00 | 재검색 |
| 11 | 보석건틀릿 | 2 | 2 | 100.00% | 2 | 2026-12-24 23:59:59 | 재검색 · 표본 적음 |
| 12 | 10m1ntrnr | 2 | 2 | 100.00% | 2 | 2026-12-23 12:00:00 | 재검색 · 표본 적음 |
| 13 | 상성표 | 2 | 2 | 100.00% | 2 | 2026-12-23 09:30:00 | 재검색 · 표본 적음 |
| 14 | 증강3택 | 2 | 2 | 100.00% | 2 | 2026-12-21 13:00:00 | 재검색 · 표본 적음 |
| 15 | 신시아 | 2 | 2 | 100.00% | 1 | 2026-12-17 12:05:00 | 없음 · 표본 적음 |
| 16 | 테스트a | 2 | 2 | 100.00% | 1 | 2026-12-16 17:01:00 | 없음 · 표본 적음 |
| 17 | 테스트b | 2 | 2 | 100.00% | 1 | 2026-12-16 17:01:00 | 없음 · 표본 적음 |
| 18 | 제로검색10 | 2 | 2 | 100.00% | 1 | 2026-12-16 16:00:01 | 없음 · 표본 적음 |
| 19 | 제로검색09 | 2 | 2 | 100.00% | 1 | 2026-12-16 15:00:01 | 없음 · 표본 적음 |
| 20 | 제로검색08 | 2 | 2 | 100.00% | 1 | 2026-12-16 14:00:01 | 없음 · 표본 적음 |

- top20 밖 0건 검색어 7개(예: `거울시계` = 재검색·해소, `활력240` = 해소 — 둘 다 n=2), `기타(1자)` 묶음 `롤`·`ㅇ`(n=3, empty=2), `unknown(results<0)` `로딩검색`, PII 2종, 창 밖 `명조`·`시계탑` 은 TOP 20 에 없다.
- 이 표본은 규칙 검증용 합성 데이터이며 **실제 측정값이 아니다**(현재 측정 전 — 수치 추정 금지).

<!-- 112A-SIM -->
```json
{
  "reference_day_kst": "2026-12-24",
  "window_kst": [
    "2026-12-11T00:00:00+09:00",
    "2026-12-25T00:00:00+09:00"
  ],
  "window_utc": [
    "2026-12-10T15:00:00Z",
    "2026-12-24T15:00:00Z"
  ],
  "summary": {
    "valid_search_events": 72,
    "search_events": 7,
    "no_result_events": 65,
    "unknown_results_events": 2,
    "pii_excluded_events": 2,
    "out_of_window_events": 2,
    "distinct_terms": 32,
    "researched_terms": 9,
    "zero_terms": 28,
    "zero_then_resolved_or_researched": 10,
    "researched_rate": "28.13%",
    "zero_then_rate": "35.71%",
    "sample_zero_result_rate": "90.28%"
  },
  "top20": [
    {
      "rank": 1,
      "term": "제로검색01",
      "key": "제로검색01",
      "n": 5,
      "empty": 5,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-15 10:00:04",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 2,
      "term": "ㅅㅂㅍㄹㅅ",
      "key": "ㅅㅂㅍㄹㅅ",
      "n": 5,
      "empty": 4,
      "empty_rate": "80.00%",
      "sessions": 3,
      "last_kst": "2026-12-12 09:00:00",
      "zero_recheck": "재검색·해소",
      "small": false
    },
    {
      "rank": 3,
      "term": "제로검색03",
      "key": "제로검색03",
      "n": 4,
      "empty": 4,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-15 12:00:03",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 4,
      "term": "제로검색02",
      "key": "제로검색02",
      "n": 4,
      "empty": 4,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-15 11:00:03",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 5,
      "term": "ㅍㅋㅁ",
      "key": "ㅍㅋㅁ",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-22 11:30:00",
      "zero_recheck": "재검색",
      "small": false
    },
    {
      "rank": 6,
      "term": "제로검색06",
      "key": "제로검색06",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 12:00:02",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 7,
      "term": "제로검색05",
      "key": "제로검색05",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 11:00:02",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 8,
      "term": "제로검색04",
      "key": "제로검색04",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 10:00:02",
      "zero_recheck": "없음",
      "small": false
    },
    {
      "rank": 9,
      "term": "시계탑",
      "key": "시계탑",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-15 08:00:00",
      "zero_recheck": "재검색",
      "small": false
    },
    {
      "rank": 10,
      "term": "실버 팰리스",
      "key": "실버팰리스",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-13 11:00:00",
      "zero_recheck": "재검색",
      "small": false
    },
    {
      "rank": 11,
      "term": "보석건틀릿",
      "key": "보석건틀릿",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-24 23:59:59",
      "zero_recheck": "재검색",
      "small": true
    },
    {
      "rank": 12,
      "term": "10m1ntrnr",
      "key": "10m1ntrnr",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-23 12:00:00",
      "zero_recheck": "재검색",
      "small": true
    },
    {
      "rank": 13,
      "term": "상성표",
      "key": "상성표",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-23 09:30:00",
      "zero_recheck": "재검색",
      "small": true
    },
    {
      "rank": 14,
      "term": "증강3택",
      "key": "증강3택",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-21 13:00:00",
      "zero_recheck": "재검색",
      "small": true
    },
    {
      "rank": 15,
      "term": "신시아",
      "key": "신시아",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-17 12:05:00",
      "zero_recheck": "없음",
      "small": true
    },
    {
      "rank": 16,
      "term": "테스트a",
      "key": "테스트a",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 17:01:00",
      "zero_recheck": "없음",
      "small": true
    },
    {
      "rank": 17,
      "term": "테스트b",
      "key": "테스트b",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 17:01:00",
      "zero_recheck": "없음",
      "small": true
    },
    {
      "rank": 18,
      "term": "제로검색10",
      "key": "제로검색10",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 16:00:01",
      "zero_recheck": "없음",
      "small": true
    },
    {
      "rank": 19,
      "term": "제로검색09",
      "key": "제로검색09",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 15:00:01",
      "zero_recheck": "없음",
      "small": true
    },
    {
      "rank": 20,
      "term": "제로검색08",
      "key": "제로검색08",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-16 14:00:01",
      "zero_recheck": "없음",
      "small": true
    }
  ],
  "one_char_group": {
    "terms": [
      "롤",
      "ㅇ"
    ],
    "n": 3,
    "empty": 2
  },
  "unknown_terms": [
    "로딩검색"
  ],
  "pii_excluded_terms": [
    "010 1234 5678",
    "test@example com"
  ],
  "out_of_window_terms": [
    "명조",
    "시계탑"
  ],
  "top20_omitted_zero_terms": 7
}
```

### 2.6 110-A(PR #191) 반영 후 정합성

- `data/apps.json` 별칭 4허브 → 빌드 색인 `search.json`(399항목) `keys` 에 들어감. 110-A 실측(`search.js filter`): 실버 팰리스 6별칭(`ㅅㅂㅍㄹㅅ`·`은색궁전`·`활력240`·`신시아`·`시계탑`·`거울시계`) · 포켓몬 4(`ㅍㅋㅁ`·`포챔스`·`상성표`·`4배약점`) · 쿠폰 4(`쿠폰`·`리딤`·`코드`·`10M1NTRNR`) → 대상 허브 1위. `ㅈㅂㄹ`→`/lol/#tab-mayhem`, `아수라장`→`/lol/aram-augment-tier/`(모두 `/lol/` 하위).
- 0건 안내: `data-empty-ctas`(고정 CTA 3종: 리딤 코드 센터 `/codes/` → 실버 팰리스 DB `/silver-palace/` → LoL 증바람 3택 비교기 `/lol/`) + `data-label-empty-pii`(제보 PII 금지).
- `search.js` 변경은 0건 렌더링뿐 — **`empty.hidden` 토글·`trackSearch`/`countResults` 계측 코드는 무변경**(`chrome.js` 변경 0줄).
- → 112-A 집계 기준(§2.3)은 110-A 전후 모두 동일하게 적용된다. 109-A 2.4 표의 "운영팩 별칭 미반영" 목록은 #191 로 해소(예: `ㅅㅂㅍㄹㅅ` 등 모두 `dist/assets/data/search.json` 에 존재 — 통합 트리 실측). **단, 109-A 테스트 한 줄은 이 때문에 깨진다(§3.6).**

### 2.7 한계 (정직한 범위)

- GA4: 검색어 원문 없음(`has_q`·`q_len` 만). 일별 0건 비율까지만.
- 로컬 표본: 브라우저 1대 한정, `events` 120건 · `terms` 40종 상한 → 14일 창 전체가 안 남을 수 있음. DNT/GPC·옵트아웃이면 빈 값. 실측 수치는 아직 없음(GA4 미연결·측정 전).
- 사이트 전체 자동 집계 없음(백엔드·수집 서버 없음).
- 홈 검색창 2개 구조(§2.3.8 ①) · 로딩 스켈레톤(③) 은 `results` 판정을 왜곡할 수 있어, 0건 비율·재검색률 수치는 `results` 를 맹신하지 말고 표본의 원시 `e`(`search_no_result`) 로 계산한다.

---

## 3. PR #189~#194 통합 정합성 점검

### 3.1 PR 상태 (2026-12-25 02:00 KST, GitHub)

| PR | 담당 | 브랜치 | HEAD | base | 변경 파일 | +/− | GitHub mergeable | CI (head) |
|---|---|---|---|---|---|---|---|---|
| #185 | Pickle 107-A | `feat/107a-coupons-seo-legacy-tests` | `d68e5a2f3545` | `4a7389f6` | 14 | +568/−174 | MERGEABLE · CLEAN | Build and test ✅ · screenshots ✅ |
| #186 | Muse 107-B | `feat/107b-mobile-ux` | `dee2e9e4ed6e` | `4a7389f6` | 5 | +102/−0 | MERGEABLE · CLEAN | ✅ |
| #187 | Pickle 108-A | `feat/108a-pr-check-and-coupon-refresh` | `bc110c30fbbb` | `4a7389f6` | 1 | +112/−0 | MERGEABLE · CLEAN | ✅ |
| #188 | Muse 108-B | `feat/108b-tool-guide-hub-links` | `4b10872bab6e` | `4a7389f6` | 6 | +137/−7 | MERGEABLE · CLEAN | ✅ |
| #189 | Muse 109-B | `feat/109b-regression-audit` | `da9a65023944` | `4a7389f6` | 9 | +286/−7 | MERGEABLE · CLEAN | ✅ |
| #190 | Pickle 109-A | `feat/109a-final-pr-audit-measurement` | `22b049899111` | `4a7389f6` | 2 | +506/−0 | MERGEABLE · CLEAN | ✅ |
| #191 | Pickle 110-A | `feat/110a-search-aliases-and-core-game-data` | `97ac758ccd03` | `4a7389f6` | 7 | +615/−10 | MERGEABLE · CLEAN | ✅ |
| #192 | Muse 110-B | `feat/110b-first-screen-tool-share` | `6fe0e54901eb` | `4a7389f6` | 4 | +133/−1 | MERGEABLE · CLEAN | ✅ |
| #193 | Muse 111-B | `feat/111b-mobile-nav-favs` | `06ff83384e2e` | `4a7389f6` | 3 | +23/−2 | MERGEABLE · CLEAN | ✅ |
| #194 | Pickle 111-A | `feat/111a-sync-dates-and-coupon-audit-rules` | `29beb4fc0f45` | `4a7389f6` | 10 | +1352/−14 | MERGEABLE · CLEAN | ✅ |

- 10개 모두 같은 base `4a7389f6` 에서 갈라졌고 작업 중 `source` 변동 없음. 전부 Draft → Pages Prepare/Deploy skipped. 각 PR head CI: Build and test ✅ · screenshots ✅.
- 전체 HEAD SHA · 파일 수는 문서 끝 `<!-- 112A-INTEG -->` JSON 스냅샷에 있다.

### 3.2 변경 파일 교집합 (기준 `source` vs 각 PR head)

- 10개 PR 파일 합계 61 · 합집합 **44개** · 2개 이상 PR 이 만지는 파일 **9개**:

| 파일 | PR | 비고 |
|---|---|---|
| `scripts/build.py` | #186 · #188 · #189 · #191 | #189 는 #186+#188 계승 |
| `site/static/css/style.css` | #186 · #188 · #189 · #193 | 〃 |
| `site/static/css/tool-pages.css` | #186 · #188 · #189 · #192 | 〃 + #192 |
| `data/i18n.json` | #188 · #189 · #191 | #191 은 0건 안내 문구·키 |
| `site/static/js/tool-pages.js` | #186 · #189 · #192 | |
| `data/apps.json` | #191 · #194 | 다른 위치(별칭 vs updated) — 충돌 0 |
| `data/tool-pages.json` | #188 · #189 | #189 는 #188 과 동일 내용 |
| `tests/107b/test_107b_mobile_jump.py` | #186 · #189 | **blob 동일**(중복)** |
| `tests/108b/test_108b_tool_guide_links.py` | #188 · #189 | **blob 동일**(중복)** |

- 쌍별 교집합(0 아님): `#186∩#188` 3(`build.py`, `style.css`, `tool-pages.css`) · `#186∩#189` 5 · `#186∩#191` 1(`build.py`) · `#186∩#192` 2 · `#186∩#193` 1 · `#188∩#189` 6 · `#188∩#191` 2 · `#188∩#192` 1 · `#188∩#193` 1 · `#189∩#191` 2 · `#189∩#192` 2 · `#189∩#193` 1 · `#191∩#194` 1. 나머지 쌍 0.
- **#189 = #186 + #188 + 자체 수정 4파일** — 186+188 병합 상태와 #189 의 차이는 `style.css` +6/−4 · `tool-pages.css` +1/−1 · `tool-pages.js` +1/−1 · `tests/109b/test_109b_regression_audit.py` 신규 +45 뿐이다(즉 #189 가 #186·#188 의 의미 있는 변경을 전부 포함).

### 3.3 충돌 점검 (`git merge-tree --write-tree`, Git 2.47.3)

- **개별(각 PR vs `origin/source`)**: 10개 전부 exit 0 — 충돌 0.
- **쌍별(두 PR 을 함께)**: 충돌은 아래 4쌍뿐.

| 쌍 | 충돌 파일 | 원인 |
|---|---|---|
| #186 × #189 | `site/static/css/style.css` · `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` | #189 가 #186 변경을 함께 품음 |
| #186 × #192 | `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` | 같은 파일 끝/`init()` 앞에 두 기능 블록을 각각 삽입 |
| #188 × #189 | `site/static/css/style.css` | #189 가 #188 변경(108-B 가이드→도구)을 함께 품음 |
| #189 × #192 | `site/static/css/tool-pages.css` · `site/static/js/tool-pages.js` | 〃 (186×192 와 같은 자리) |

- **누적**: #189~#194 6개 순열 720개를 전수로 `merge-tree` 누적 시뮬레이션 → **충돌 0인 순서 0개**(189×192 가 언제나 부딪힘). 즉 해소 1~2곳은 피할 수 없다.

### 3.4 권장 병합 순서와 해소 가이드

#### A. #185~#188 포함 누적 (기준 → 10개)

`#185 → #186 → #187 → #188 → [#189 해소] → #190 → #191 → [#192 해소] → #193 → #194`

| 단계 | 결과 |
|---|---|
| #185 → #186 → #187 → #188 | 충돌 0 (109-A 의 4중 병합 결과와 동일하게 재확인) |
| **#189** | **충돌 3파일**: `site/static/css/style.css`, `site/static/css/tool-pages.css`, `site/static/js/tool-pages.js` |
| #190 → #191 | 충돌 0 |
| **#192** | **충돌 2파일**: `site/static/css/tool-pages.css`, `site/static/js/tool-pages.js` |
| #193 → #194 | 충돌 0 |

**#189 해소 — "3파일 #189 판본 채택"**: #189 가 #186+#188 변경을 전부 포함하고 그 위에 자체 수정을 얹은 상태이므로, 충돌한 3파일은 **#189 쪽 내용을 그대로 택한다**. 다른 파일(`scripts/build.py`·`data/i18n.json`·`data/tool-pages.json`·`tests/107b`·`tests/108b`)은 자동 병합된다.
```sh
git merge --no-ff origin/feat/109b-regression-audit
git checkout --theirs site/static/css/style.css site/static/css/tool-pages.css site/static/js/tool-pages.js
git add -A && git commit
```
- 검증: 해소 후 3파일이 #189 head 와 내용 동일, `data/i18n.json`·`data/tool-pages.json` 도 #189 내용과 동일.
- (#189 가 #186·#188 보다 뒤에 들어오는 게 전제다. 만약 어떤 이유로 #186/#188 을 먼저 넣지 않는다면 아래 B 로.)

**#192 해소 — "2파일 양쪽 블록 병존"**: 두 PR 은 서로 다른 기능을 같은 자리(파일 끝 / `function init()` 앞)에 append 해 Git 이 conflict 로 표시하지만 **내용은 disjoint** 하다.
```sh
git merge --no-ff origin/feat/110b-first-screen-tool-share   # 충돌 2파일
# tool-pages.css: 뒤쪽 블록에 107-B(.tc-jump …) 와 110-B(.tc-share-bar·.tc-recent·.tc-recent-label·.tc-recent a·.tc-answer) 를 둘 다 남긴다(HEAD 블록 → theirs 블록 순서).
# tool-pages.js : function init() 앞에 initJumpNav(root) 블록(107-B/109-B) 과 initToolShare(root) 블록(110-B) 을 둘 다 남긴다.
#                  init() 안의 initJumpNav(root); 와 initToolShare(root); 두 줄은 Git 이 자동 병합해 이미 들어가 있다.
git add -A && git commit
```
- 병합본 확인: `dist/assets/js/tool-pages.js` 에 `initJumpNav` 2회·`initToolShare` 2회, `dist/assets/css/tool-pages.css` 에 `.tc-jump` 4회·`.tc-share-bar` 2회 존재. 충돌 표식 0.

#### B. #189~#194 만 단독 누적 (기준 → 6개, #185~#188 없이)

`#189 → #190 → #191 → [#192 해소] → #193 → #194`

| 단계 | 결과 |
|---|---|
| #189 → #190 → #191 | 충돌 0 |
| **#192** | **충돌 2파일** — 해소 방법은 A 의 #192 와 동일(양쪽 블록 병존) |
| #193 → #194 | 충돌 0 |

- 이 경로에서는 #189 가 #186+#188 을 이미 포함하므로 **#186 · #188 은 중복**(병합하면 #189 와 충돌) — #189 만 넣고 #186·#188 은 종료(superseded)하는 편이 낫다. #185(쿠폰/데이터·테스트 정리)와 #187(문서 1개)은 독립이라 어느 시점에 넣어도 충돌 0.

#### 자동 병합되지 않는 의미 확인
- `data/i18n.json`(#188·#189·#191) — #191 은 `hub.search.empty`·`search.empty` 문구 갱신 + `search.empty_cta.*`·`search.empty_pii` 키 추가. 병합 뒤 `tests/110a` 10/10 통과.
- `data/apps.json`(#191·#194) — #191 별칭, #194 `updated_at`·`wuwa.updated`·`maplestory.updated`. 충돌 0, 병합 뒤 `run_js_tests` 통과.
- #189 의 `style.css`에서 `overscroll-behavior-x: contain`, #193 의 44px 즐겨찾기 버튼 변경 등이 같은 파일에 함께 있음(병합본에서 둘 다 확인).

### 3.5 누적 병합본 검증 결과 (detached `work/112a-merge-check`, 로컬 커밋만 · push 없음)

| 검증 | A (#185~#194 포함) | B (#189~#194 단독) |
|---|---|---|
| 병합 head / tree | `9af5b73b7beb` / `43ea217c56ac` | `86516e975018` / `68f850302f4a` |
| `python3 scripts/build.py --clean` | ✅ exit 0 | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** | ✅ 동일 |
| `python3 tests/run_js_tests.py` | ✅ `[js] 모든 스크립트 동작 확인` | ✅ 동일 |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · **오류 0 · 경고 0** | ✅ 동일 |
| `tests/107a/test_107a_audit.py` | ✅ 34 passed · 0 failed | — (#185 없음) |
| `tests/107b/test_107b_mobile_jump.py` | ✅ 2 OK | ✅ 2 OK |
| `tests/108b/test_108b_tool_guide_links.py` | ✅ 3 OK | ✅ 3 OK |
| `tests/109a/test_109a_readiness.py` | ❌ **131 passed · 1 failed** (아래 §3.6) | ❌ 동일 |
| `tests/109b/test_109b_regression_audit.py` | ✅ 2 OK | ✅ 2 OK |
| `tests/110a/test_110a_search_aliases.py` | ✅ 10 OK | ✅ 10 OK |
| `tests/110b/test_110b.py` | ✅ 12/12 | ✅ 12/12 |
| `tests/111a/test_111a_coupon_audit_rules.py` | ✅ 47 passed · 0 failed | ✅ 47 passed · 0 failed |
| `tests/111b/test_111b.py` | ✅ 3 OK | ✅ 3 OK |
| 회귀: `094a` 172 · `096a-consistency` 39 · `103a` 23 · `104a` OK · `091a` 49/59 · `092a` 31 · `095a` 153 · `m1f-wuwa` 15/15 · `099a` 395 · `101a` 492 | ✅ 전부 통과 | (동일 계열) |

- B 와 A 의 트리 차이는 #185(14파일)·#187(문서 1) 뿐(15파일) — 결과 차이는 `tests/107a` 존재 여부뿐.
- 두 병합본 모두 충돌 표식 0, `node` 미설치 환경이라 JS 구문 검사는 `run_js_tests.py` 결과로 갈음.

### 3.6 통합 이슈 — 반드시 처리할 것

#### (1) `tests/109a/test_109a_readiness.py` 1건은 #190·#191 이 함께 들어가면 반드시 FAIL

- 위치: PR #190 브랜치 `tests/109a/test_109a_readiness.py` **241~242행**
  ```python
  check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)",
        not any(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
  ```
- 원인: 109-A 작성 시점에는 110-A 별칭이 색인에 **없었고** 그것을 고정하는 검사였는데, #191 이 그 별칭을 넣는다. 병합본에서 `131 passed · 1 failed · 0 skipped`, `FAIL dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)`.
- CI 는 `build --clean → check_build → run_js_tests` 만 돌기 때문에 **CI 는 초록불**이지만, 수동 회귀 검사(109-A 문서 4장 목록)는 빨간불이 된다.
- 수정(한 줄, #190 브랜치 또는 병합 뒤 후속): 뒤집어서 "110-A 로 반영됨"을 검사한다. 병합본 `dist/assets/data/search.json`(399 entry, build_id `27724559a4`)에 세 토큰 모두 존재함을 확인했다.
  ```python
  check("dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 이 110-A 로 반영됨",
        all(tok in json.dumps(entries, ensure_ascii=False) for tok in ("ㅅㅂㅍㄹㅅ", "ㅈㅂㄹ", "10M1NTRNR")))
  ```
- 권장: #191 을 병합하는 시점 전에 #190 쪽에서 이 한 줄을 수정(또는 #190 을 #191 뒤에 두고 병합 후 후속 수정). 이 작업(112-A)은 #190 브랜치 수정 금지 범위라 고치지 않았다.

#### (2) #189 의 #186·#188 중복

- #189 는 #186+#188 을 통째로 포함(위 §3.2)하며 `tests/107b`·`tests/108b` 두 파일은 **blob 동일**. 병합 결과에 중복 파일은 생기지 않으나 **둘 다 넣으면 3파일 충돌**(§3.4 A), #189 를 먼저 넣으면 #186·#188 이 뒤에서 충돌한다(§3.3).
- 권장: A 순서대로 `#186 → #188 → #189(189 판본 채택)` 로 넣든지, B 처럼 #189 만 넣고 #186·#188 은 superseded 로 닫는다. 어느 쪽이든 결과 트리는 같다.

#### (3) #186·#189 × #192

- #192 는 #186 이 `tool-pages.js`·`tool-pages.css` 에 넣은(그리고 #189 가 계승한) 107-B 블록과 같은 자리에 110-B 블록을 append 해서 충돌한다. **내용은 disjoint** 하므로 양쪽 블록 병존으로 해소(§3.4).

### 3.7 #185~#188 과의 관계

- 109-A 가 확인한 4중 병합(`#185 → #186 → #187 → #188`, 충돌 0)을 이번에도 같은 순서로 재확인(4개 모두 rc=0).
- 추가 관계: #189 ⊃ #186·#188 (자체 수정 4파일 +53/−6) · #187 문서 1개(충돌 무관) · #190 문서+테스트 2개(충돌 무관) · #191 은 #188 이 만든 i18n 문구를 갱신하지만 자동 병합 OK(병합본 `tests/110a` 10/10) · #191×#194 `data/apps.json` 자동 병합 OK.
- 즉 #185~#188 이 아직 `source` 에 없다면 #189~#194 만으로도 B 경로가 성립한다.

### 3.8 후속 수정 필요 항목 (PR #194 111-A 가 발견한 별건)

| 파일 · 줄 | 현재 | 허브 현행 | 판단 |
|---|---|---|---|
| `site/extra/feed/index.html` **1147행** | `<a href="{BASE}/genshin/">원신 허브 <span>7.2</span></a>` | 원신 허브 **7.3** 「그녀가 사랑한 세상」(2026-12-16 적용; 허브 title "7.3 캐릭터 50명 티어(7.2 기준)") | 7.3 으로 맞출 것(같은 줄 다른 배지: 명조 4.0 · LoL 26.24 · TFT 19.2 · 실버 1.0 · 포켓몬 M-9 는 허브 현행 버전과 일치) |
| `site/extra/feed/index.html` **1149행** | `<a href="{BASE}/starrail/">스타레일 허브 <span>4.7</span></a>` | 스타레일 허브 **4.8** 「필름에서 온 여행객」(2026-12-23; title "4.8 개막 … (티어·빌드는 4.7 기준)") | 4.8 로 맞출 것 |

- 111-A(#194)는 같은 줄 TFT 배지 `19.1 → 19.2` 만 고치고 이 두 개는 110-A 게임이라 보고만 남겼다(`docs/111a-dates-and-coupon-rules.md` §1.2). 이번 112-A 는 범위 밖(뮤즈 UI·112-B 영역)이라 **수정하지 않고 기록만** 한다.
- 참고: 두 허브는 각각 "티어는 7.2 기준"·"빌드는 4.7 기준"처럼 데이터 기준을 분리 표기하므로, 배지가 현행 버전인지 데이터 기준인지 의미를 정할 필요가 있다. 같은 줄의 명조·TFT·LoL 배지가 모두 허브 현행 버전이라 **현행 버전(7.3·4.8)으로 통일**하는 것이 일관된다.
- 그 밖의 `/feed/` 바로가기 배지(실버 1.0 · 명조 4.0 · 포켓몬 M-9 · LoL 26.24 · TFT 19.2)는 허브와 일치(수정 불필요).

---

## 4. 변경 파일

| 파일 | 변경 |
|---|---|
| `docs/112a-search-metrics-and-pr189-194-audit.md` | 신규 — 이 문서(집계 기준 최종 확정 · 고정 표본 스냅샷 · PR #189~#194 통합 점검 · 후속 항목) |
| `tests/112a/test_112a_search_and_integration.py` | 신규 — 읽기 전용 회귀 테스트(원천 코드 사실 · KST 경계 · 세션 anchor · 기준 구현 · 고정 표본 스냅샷 완전 일치 · 통합 스냅샷 · dist) |

- **코드·데이터·CSS·워크플로·`config.json`·`dist/**` 커밋 0건(수정 0건)**, #185~#194 브랜치 무수정, 112-B(뮤즈) 범위 무수정, 병합·운영 배포 없음.

## 5. 검증 결과 (이 브랜치, 2026-12-25 KST)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ exit 0 |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ 전체 통과(`[js] 모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | ✅ 허브 14종 · **오류 0 · 경고 0** |
| `python3 tests/112a/test_112a_search_and_integration.py` | ✅ 전 항목 통과(아래) |
| 통합 병합본 검증(§3.5) | A·B 모두 build/check/js/images ✅, `tests/109a` 1건 FAIL 외 전부 통과 |

- 109-A·110-A·111-A 등 다른 PR 의 테스트 파일은 이 브랜치에 없다(각자 PR 소유) — 그 결과는 §3.5 통합 트리에서 확인했다.
- e2e(Playwright)는 이번 112-A 범위(정적 검증·집계 기준) 밖이라 실행하지 않았다(109-A 결과 인용 안 함).

## 6. 남은 결정 · 후속

1. **주 지표 확정**: "14일 KST 재검색률(검색어 기준)"을 공식 KPI 로 확정할지(보조: 브라우저 기준 · 0건 후 재검색률).
2. **수집 방식**: GA4 일별 0건 비율 + 로컬 표본 유지 vs 익명 집계 엔드포인트(원문 미전송 원칙과 정합 필요).
3. **`results` 판정 ①·③ 수정**(공통 `chrome.js` `countResults` — 검색창 root 기준으로 읽기 · 로딩 중 `-1` 처리) — 112-B/별도 승인.
4. **#190 `tests/109a` 한 줄**(§3.6) — #191 병합 전 수정.
5. **#189·#186·#188 정리**(§3.4 권장 순서 또는 superseded 종료).
6. **`/feed/` 배지** `원신 허브 7.2→7.3` · `스타레일 허브 4.7→4.8`(§3.8).
7. 109-A 에서 미구현으로 기록된 대소문자 404 리다이렉트 · missions Google Sheets 연동·300초 캐시는 그대로(이번 범위 밖).

<!-- 112A-INTEG -->
```json
{
  "source_head": "4a7389f62a09511ebd1393aa850c6cc98f063689",
  "prs": [
    {
      "n": 185,
      "who": "Pickle 107-A",
      "branch": "feat/107a-coupons-seo-legacy-tests",
      "head": "d68e5a2f354500c9320265d37d7b94c764c5363c",
      "files": 14,
      "add": 568,
      "del": 174
    },
    {
      "n": 186,
      "who": "Muse 107-B",
      "branch": "feat/107b-mobile-ux",
      "head": "dee2e9e4ed6e936b0b52fb1911921549f7a90f83",
      "files": 5,
      "add": 102,
      "del": 0
    },
    {
      "n": 187,
      "who": "Pickle 108-A",
      "branch": "feat/108a-pr-check-and-coupon-refresh",
      "head": "bc110c30fbbbbee66c4cb0af1e8eef617c511247",
      "files": 1,
      "add": 112,
      "del": 0
    },
    {
      "n": 188,
      "who": "Muse 108-B",
      "branch": "feat/108b-tool-guide-hub-links",
      "head": "4b10872bab6e9c3da11ef4d6f390f95149e8ba36",
      "files": 6,
      "add": 137,
      "del": 7
    },
    {
      "n": 189,
      "who": "Muse 109-B",
      "branch": "feat/109b-regression-audit",
      "head": "da9a65023944fff6662e875ac8af0a0f0a528bea",
      "files": 9,
      "add": 286,
      "del": 7
    },
    {
      "n": 190,
      "who": "Pickle 109-A",
      "branch": "feat/109a-final-pr-audit-measurement",
      "head": "22b0498991116446f73907cf2c035effc127cc5b",
      "files": 2,
      "add": 506,
      "del": 0
    },
    {
      "n": 191,
      "who": "Pickle 110-A",
      "branch": "feat/110a-search-aliases-and-core-game-data",
      "head": "97ac758ccd0325ce277cee12c7b76de0e9ec353c",
      "files": 7,
      "add": 615,
      "del": 10
    },
    {
      "n": 192,
      "who": "Muse 110-B",
      "branch": "feat/110b-first-screen-tool-share",
      "head": "6fe0e54901ebd5ffad29c2e6cfc2d34dfd5d3741",
      "files": 4,
      "add": 133,
      "del": 1
    },
    {
      "n": 193,
      "who": "Muse 111-B",
      "branch": "feat/111b-mobile-nav-favs",
      "head": "06ff83384e2eb7b370c2199a04ca7a2c13d1560b",
      "files": 3,
      "add": 23,
      "del": 2
    },
    {
      "n": 194,
      "who": "Pickle 111-A",
      "branch": "feat/111a-sync-dates-and-coupon-audit-rules",
      "head": "29beb4fc0f45be6e31046a33bb559a425f755c74",
      "files": 10,
      "add": 1352,
      "del": 14
    }
  ],
  "pairwise_conflicts": [
    {
      "a": 186,
      "b": 189,
      "files": [
        "site/static/css/style.css",
        "site/static/css/tool-pages.css",
        "site/static/js/tool-pages.js"
      ]
    },
    {
      "a": 186,
      "b": 192,
      "files": [
        "site/static/css/tool-pages.css",
        "site/static/js/tool-pages.js"
      ]
    },
    {
      "a": 188,
      "b": 189,
      "files": [
        "site/static/css/style.css"
      ]
    },
    {
      "a": 189,
      "b": 192,
      "files": [
        "site/static/css/tool-pages.css",
        "site/static/js/tool-pages.js"
      ]
    }
  ],
  "cumulative": {
    "A_with_185_188": {
      "order": [
        185,
        186,
        187,
        188,
        189,
        190,
        191,
        192,
        193,
        194
      ],
      "conflict_at": [
        189,
        192
      ],
      "resolution": {
        "189": "충돌 3파일 #189 판본 채택(git checkout --theirs)",
        "192": "충돌 2파일 양쪽 블록 병존"
      },
      "head": "9af5b73b7bebfdff0e54e9f08d93ea44cf478d76",
      "tree": "43ea217c56acf7f02e49158b59a6d7f5b82c8724"
    },
    "B_189_194_only": {
      "order": [
        189,
        190,
        191,
        192,
        193,
        194
      ],
      "conflict_at": [
        192
      ],
      "resolution": {
        "192": "충돌 2파일 양쪽 블록 병존"
      },
      "head": "86516e975018308f88449cafa86f0d8a2d5747d0",
      "tree": "68f850302f4a77bae844e9999f151a648090b454"
    }
  },
  "stale_test_after_merge": {
    "file": "tests/109a/test_109a_readiness.py",
    "line": 241,
    "pr": 190,
    "fixed_by": 191,
    "merged_result": "131 passed · 1 failed · 0 skipped",
    "fail": "dist search.json: 운영팩 별칭 ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·10M1NTRNR 은 아직 없음(110-A 범위)"
  },
  "followups": [
    {
      "file": "site/extra/feed/index.html",
      "line": 1147,
      "hub": "원신 허브",
      "current_version": "7.3",
      "target_version": "7.3",
      "note": "genshin 허브 현행 7.3(티어는 7.2 기준 표기)"
    },
    {
      "file": "site/extra/feed/index.html",
      "line": 1149,
      "hub": "스타레일 허브",
      "current_version": "4.8",
      "target_version": "4.8",
      "note": "starrail 허브 현행 4.8(티어·빌드는 4.7 기준 표기)"
    }
  ]
}
```
