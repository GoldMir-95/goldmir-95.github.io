# 120-A — ANANTA `ananta_missions` 스키마 매핑 · 10열 CMS 5분 캐시/Stale 폴백 · 관찰 미완료 브라우저 분모 제외 테스트

- 작성: 2026-12-25 (KST) · 기준 `source` `95b1014f30880dfbe59691e417007196c70eb476`(PR #211 통합 배포본)
- 브랜치: `feat/120a-cms-cache-supabase-and-ananta-schema` — **Draft PR**(병합·배포 안 함)
- 지시 문서: Google Drive `NEXA AI 작업 지시 보드 (120차 — 대규모 확장 & 121~125차 백로그)` (2026-12-25 23:42 KST)
- 이번 PR 산출물(전부 신규 또는 가산, 실버 팰리스 데이터·`data/apps.json`·`build.py`·`search.js` 수정 0):

| 파일 | 내용 |
|---|---|
| `data/schemas/ananta-missions.schema.json` | ANANTA `ananta_missions` 시트 스키마(공통 10열 + ANANTA 확장 8열 = 18열) 기계 정의 |
| `data/schemas/ananta-missions.sample.json` | 검증기 동작 확인용 합성 샘플 3행(published 1 · draft 2). 빌드·라우트 미연결 |
| `scripts/validate_ananta_missions_sheet.py` | ANANTA 시트 검증기 초안(115-A `validate_missions_sheet.py` 공통 규칙 재사용 + 확장 열 + `slug` 불변 비교 + CLI) |
| `scripts/cms_cache_sim.py` | 10열 CMS 5분(300초) TTL 캐시 · Stale 폴백 시뮬레이터 |
| `supabase/analytics.sql` | ④ 절 추가 — 관찰 완료 브라우저 코호트 기준 14일 KST 재검색률(관찰 미완료 브라우저 분모 제외). ①②③ 무수정 |
| `tests/120a/test_120a_cms_ananta_and_retention.py` | 120-A 회귀 테스트(아래 5개 층) |
| `docs/120a-ananta-schema-cms-cache-and-retention.md` | 이 문서 |

---

## 1. PR #214(119-A)와의 관계 — 중복 회피 근거

- 직전 피클 PR **#214**(`119-A`, Draft, HEAD `93c7753c635ba8abd5c13f71fd3df53f2816fd28`)는 아직 `source`에 병합 전이다(`source` = `95b1014f`).
- 119-A가 이미 끝낸 것: 0건 검색어 별칭 35개(`data/apps.json`) · 원신/스타레일 제보 코드 2건(`nexa-shared-data.js`·허브) · i18n 410키 0건 · `tests/119a/` 42건 · `docs/119a-*.md`.
- 그래서 120-A는 **`source`(`95b1014f`)에서 새 브랜치**를 만들고, 120차에만 새로 붙은 요구(ANANTA 스키마 · CMS 캐시/Stale 폴백 · 관찰 미완료 분모 제외)만 구현했다.
- **PR #214 파일 16개**와 120-A 변경 파일의 교집합은 **0건 → 충돌 0**:
  - PR #214: `data/apps.json`, `docs/111a-*`, `docs/117a-*`, `docs/119a-*`, `site/extra/genshin/index.html`, `site/extra/starrail/index.html`, `site/static/js/nexa-shared-data.js`, `tests/064`·`094a`·`095a`·`099a`·`107a`·`111a`·`117a`·`118a`·`119a`
  - 120-A: 위 표의 신규 파일 + `supabase/analytics.sql`(④ 절 가산 — #214 무수정)
- 119-A의 초성 추가(`ㄹㅌㅊ` tft · `ㄹㄷㅋㄷ` codes)는 이 브랜치(`source` 기준)에 **없고**, 120-A도 건드리지 않았다(중복 회피). 그래서 `tests/120a`는 세 초성(ㅅㅂㅍㄹㅅ·ㅈㅂㄹ·ㅍㅋㅁ)만 실측하고, 119-A의 추가 초성 2종은 "이 브랜치에 없음"을 확인한다.

---

## 2. 무한대(ANANTA) v1 호환 `ananta_missions` 스키마 매핑

`/ananta/missions/[slug]` 확장(121-A)에 그대로 재사용할 목적의 **초안**이다. 사이트 빌드·라우트에는 연결하지 않았다(`wired_into_build: false`).

### 2.1 공통 기반 — 실버 팰리스 `missions` 10열 그대로 (109-A 운영팩)

`scripts/validate_missions_sheet.py` 의 `SHEET_COLUMNS` 와 **같은 이름·같은 순서**의 10열을 공통 기반으로 둔다. 셀 직렬화(`aliases` `|` · `steps` 줄바꿈 + 이스케이프)와 상태 필터·slug 규칙도 115-A와 동일하다.

| # | 열 | 필수 | 규칙(실버 팰리스와 동일) |
|---|---|---|---|
| 1 | `status` | 필수 | `published` \| `draft`. 외부 노출(`published_rows()`)은 `published` 만 |
| 2 | `slug` | 필수 | `^[a-z0-9]+(?:-[a-z0-9]+)*$` · 시트 전체(초안 포함) 중복 금지 |
| 3 | `title` | 필수 | 비어 있지 않은 문자열 |
| 4 | `aliases` | 옵션 | 문자열 배열(`|` 셀, 이스케이프). 행 안 중복 금지 |
| 5 | `next_action` | 필수 | 비어 있지 않은 문자열 |
| 6 | `location_or_requirement` | 필수 | 자유 텍스트 — 세부 위치·조건 설명용(Act/Scene 강제 없음) |
| 7 | `steps` | 필수 | 문자열 배열 1개 이상(줄바꿈 셀, 이스케이프) |
| 8 | `game_version` | 필수 | 출시 전 `v1.0-preview`, 출시 후 실제 패치 버전 |
| 9 | `verified_at` | 필수 | `YYYY-MM-DD` 실제 달력 날짜 |
| 10 | `source_url` | 옵션 | 있으면 http(s) URL(가이드·커뮤니티 포함) |

### 2.2 ANANTA 확장 8열 — 실버 팰리스와의 차이점

실버 팰리스의 확장 3열(`category`·`tip`·`likes`)은 그대로 두고, ANANTA 전용 5열(`region`·`district`·`chapter`·`open_world_elements`·`official_source_url`)을 더한다 → **18열(18필드)**.

| # | 열 | 필수 | 규칙 · 차이점 |
|---|---|---|---|
| 11 | `category` | 필수 | 실버 팰리스와 동일(로더 규칙) |
| 12 | `region` | **필수** | 도시 id. `data/games/ananta/locations.json#cities[].id` 단일 출처 → 현재 `nova-city` · `chongxiao` |
| 13 | `district` | 옵션 | 있으면 **그 region 도시의** `districts[].id` 만 (예: nova-city → downtown·residential·financial·nightlife / chongxiao → longqi-village·temple-district) |
| 14 | `chapter` | 옵션 | 챕터·스토리 표기(예: 프롤로그, 1장). 있으면 비어 있지 않은 문자열 |
| 15 | `open_world_elements` | 옵션 | 문자열 배열(`|` 셀, 중복 금지). 허용 어휘 = `exploration`·`puzzle` + `locations.json` marker_types(`collectible`·`shop`·`vehicle`·`quest`·`boss`·`npc`) + layers(`layer:ground`·`layer:sky`·`layer:underground`) |
| 16 | `official_source_url` | **published 행 필수** | 공식 출처 URL. https/http + 호스트가 공식만 — `game_meta.json#official_links` 의 `official_site`(www.anantagame.com)·`steam`(store.steampowered.com)·`press_release`(prtimes.jp) + `*.anantagame.com`. investor·wikipedia 는 제외 |
| 17 | `tip` | 옵션 | 문자열 |
| 18 | `likes` | 옵션 | 0 이상 정수 |

**실버 팰리스 10열 표준과의 차이 요약**

| 항목 | 실버 팰리스 `missions` (115-A) | ANANTA `ananta_missions` (120-A 초안) |
|---|---|---|
| 지역 | `location_or_requirement` 자유 텍스트 안에 "Act II Scene II" 형태로 혼합 | 구조화 `region`(필수)·`district`(옵션, 도시 소속 검증) + 자유 텍스트 `location_or_requirement` 유지 |
| 챕터 | `location_or_requirement` 안에 "Act I Scene I" | `chapter` 별도 열(옵션) |
| 오픈월드 요소 | 없음 | `open_world_elements` 목록 — 위치 지도(`locations.json`)의 marker_types·layers 어휘와 같은 출처 |
| 공식 출처 URL | `source_url`(임의 http URL, 옵션) 하나 | `source_url`(옵션, 임의) + `official_source_url`(published 행 필수, 공식 도메인만) |
| 공통 | 10열 + `category`·`tip`·`likes` + 셀 직렬화 + draft/published 필터 + slug 중복 차단 | **동일** |
| slug 불변 | 규칙만 문서화 | 규칙 + `slug_stability_problems(previous, current)` 비교 도구 추가 |
| 라우트 | `/silver-palace/…` | `/ananta/missions/{slug}` (ko 기본) · `/en/ananta/missions/{slug}` · `/zh-hant/ananta/missions/{slug}` |

### 2.3 검증 규칙 (구현: `scripts/validate_ananta_missions_sheet.py`)

| 규칙 | 함수 | 동작 |
|---|---|---|
| `draft` / `published` 필터 | `published_rows()` · `draft_rows()` | 외부 노출은 `status == "published"` 만. 초안은 조용히 제외 |
| `slug` 중복 | `validate_ananta_rows()` (115-A 위임) | 시트 전체(초안 포함) 같은 slug 두 번 → 오류 |
| 필수값 누락 | 위임 + `ananta_row_problems()` | 공통 필수 열 + `category` + `region` 누락·공백·None → 오류 |
| `region`/`district` | `region_districts()` | region 은 도시 id 만 · district 는 그 도시의 구역 id 만 |
| `open_world_elements` | `open_world_elements_vocab()` | 허용 어휘 밖 값·중복·비배열 → 오류 |
| `official_source_url` | `official_hosts()` · `is_allowed_official_host()` | published 행 필수 · http(s) · 공식 호스트만 (`anantagame.com.evil.com` 같은 접미 우회 차단) |
| **제목 변경 시 slug 유지** | `slug_stability_problems(previous_rows, current_rows)` | 같은 slug 로 제목만 바뀐 행 → 허용(URL 불변). **제목은 그대로인데 slug 가 바뀌면 "slug 불변 위반" 오류**. 이전 slug 소실은 삭제/개명 오류(의도한 삭제는 `removed_slugs`) |
| 라우트 | `mission_url(slug, lang)` | URL 은 slug 로만 결정 — `/ananta/missions/{slug}` · `/en/...` · `/zh-hant/...` |
| 18필드 ↔ 18열 | `to_sheet_row()` · `from_sheet_row()` | 손실 없는 왕복. `aliases`·`open_world_elements` 는 `|`, `steps` 는 줄바꿈 + 이스케이프 |
| 요약 | `summarize()` | 행·published·draft 수, 10열/18필드 충족, 왕복 무손실, 문제 목록 |

### 2.4 CLI

```bash
python3 scripts/validate_ananta_missions_sheet.py                       # 기본: data/schemas/ananta-missions.sample.json
python3 scripts/validate_ananta_missions_sheet.py --json
python3 scripts/validate_ananta_missions_sheet.py --path FILE
python3 scripts/validate_ananta_missions_sheet.py --path NEW --previous OLD   # slug 불변 비교
```

실제 출력(샘플):

```
[ananta-missions] …/data/schemas/ananta-missions.sample.json — 행 3 · published 1 · draft 2 · 10열 충족 2/3 · 18필드 충족 1/3 · 왕복 변환 OK
[ananta-missions] 정합성 OK
```

종료 코드 0 = 문제 없음, 1 = 문제 있음. 샘플(`ananta-missions.sample.json`)은 **합성 샘플**이며 실제 게임 정보가 아니고 빌드·라우트에 연결되지 않는다.

---

## 3. Google Sheets missions 10열 CMS — 5분(300초) TTL 캐시 · Stale 폴백

구현: `scripts/cms_cache_sim.py`(`SheetCmsCache`, `CmsResult`, `TTL_SECONDS = 300`). 시계는 호출자가 `now`(초)로 넣어 결정적이다. 업스트림은 시트 행 목록을 돌려주는 함수이며, 기본 변환은 `validate_missions_sheet.from_sheet_rows` → `published_rows` (115-A 10열 표준 그대로).

### 3.1 상태 전이표

| 시점 (`now`) | 캐시 상태 | 업스트림 | 결과 `source` | `stale` | `warning` | 비고 |
|---|---|---|---|---|---|---|
| **t=0** | 없음 | 호출 성공 | `fresh` | False | None | `upstream_calls=1`, `fetched_at=0`, published 행 저장 |
| **t=299** | age 299 < 300 | **호출 0** | `cache` | False | None | `upstream_calls` 그대로 1, `cache_age=299` |
| **t=300** (경계) | age 300 ≥ 300 | 호출 | 성공 시 `fresh` / 실패 시 `stale` | | | TTL 반열린 경계 — `age < 300` 신선 |
| **t=301** | age 301 ≥ 300 | 호출 성공 | `fresh` | False | None | 새 데이터로 교체, `fetched_at=301` |
| **t=301** | age 301 ≥ 300 | 호출 실패(5xx·타임아웃·형식 오류) | `stale` | **True** | **`stale_cache_fallback`** | 마지막 성공 행 그대로 반환, `error` 에 실패 메시지, `fetched_at` 유지 |
| **콜드 스타트** | 없음 | 호출 실패 | `empty` | False | **`cold_start_upstream_failure`** | `rows=[]` · `fetched_at=None` · 예외를 밖으로 던지지 않음(크래시 없음) |

- 상수: `TTL_SECONDS = 300`, `WARN_STALE_FALLBACK = "stale_cache_fallback"`, `WARN_COLD_START_FAILURE = "cold_start_upstream_failure"`.
- Stale 폴백 뒤에도 캐시의 `fetched_at` 은 그대로 → 다음 조회가 다시 업스트림을 시도하고, 성공하면 신선 데이터로 교체한다.
- 업스트림이 목록이 아니면(`None` 등) 실패로 본다 → 캐시가 있으면 Stale, 없으면 콜드 스타트 실패.
- `CmsResult` 필드: `rows` · `source`(fresh|cache|stale|empty) · `stale` · `warning` · `error` · `upstream_called` · `upstream_calls` · `fetched_at` · `cache_age`.
- **제목 수정 시 slug 유지**: 시트 제목만 바뀐 두 버전(t=0 → t=301)을 캐시에 태워도 `slug` 는 그대로이고 `mission_url(slug)` 도 그대로다(URL 불변). `draft` 행은 캐시 결과에 절대 섞이지 않는다.

---

## 4. Supabase 14일 KST 재검색률 — 관찰 미완료 브라우저 분모 제외

`supabase/analytics.sql` 에 **④ 절**을 가산했다(① 0건 검색 이벤트 기준 비율은 그대로). 116-A ①과 같은 14일 KST 창·같은 재검색 경계(`+1일~+14일` 포함 · 당일 0일 제외 · +15일 제외)를 쓰되, **분모를 관찰이 끝난 브라우저(cohort 완성)로 제한**한다.

### 4.1 공식

- 기준일 `D` (KST 달력일) · 보고 경계 = `D+1일 00:00 KST` (①과 같은 반열린 경계).
- 브라우저 b 의 `first_seen` = b 의 **비테스트 검색 전체 이력**에서 가장 이른 KST 날짜(창 밖 포함).
  - 현 `search_events` 에는 30분 anchor 세션 UUID(`session_id`)만 있어, 이 초안은 `session_id` 를 브라우저 대리 키로 둔다(실서비스의 브라우저 단위 익명 ID 교체·스키마 변경은 122차).
- **관찰 기간** = `[first_seen+1일 00:00 KST, first_seen+15일 00:00 KST)` = `first_seen+1` ~ `first_seen+14` (14개 KST 달력일).
- **관찰 완료(cohort 완성)**: 관찰 기간이 보고 경계까지 끝남
  - `first_seen + 15 <= D + 1` ⇔ **`first_seen <= report_date - 14`**
  - `first_seen = D-14` → 관찰 `[D-13, D]` → D+1 00:00에 끝남 → **분모 포함**
  - `first_seen = D-13` → 관찰 `[D-12, D+1]` → D+2 00:00에 끝남 → **관찰 미완료 → 분모 제외**
  - `first_seen = D` → 관찰 `[D+1, D+14]` → **관찰 미완료 → 분모 제외**
- **분모** = 창 `[D-13 00:00, D+1 00:00)` KST 안 `results = 0` · `is_test = false` 이벤트 중 **관찰 완료 브라우저**의 것.
- **분자** = 그중 `[zero_date+1, zero_date+15)` KST 안 같은 `query_norm` 재검색(`results >= 0` · `is_test = false` · 자기 자신 제외)이 1건 이상 있는 이벤트 수.
- 별도 건수: `excluded_incomplete_events`(관찰 미완료 브라우저의 0건 이벤트 수) · `incomplete_browsers`(그 브라우저 수) · `unknown_results_events`(`results < 0`, 관찰 완료 브라우저) · `test_events_excluded`(`is_test = true`).
- 제외 규칙: `is_test = true` 제외 · `results < 0` 제외 · 당일(0일) 재검색 제외 · `+15일` 00:00:00 KST 제외 · 1자 검색어는 ④에서도 분모에 포함(별도 분리 없음).

### 4.2 검증 (SQLite 시뮬레이터 + Python 레퍼런스 교차)

`tests/120a/test_120a_cms_ananta_and_retention.py` 의 `CohortSimulator.cohort_rate()`(SQLite 판)와 `cohort_reference()`(Python 순수 구현)가 같은 답을 내는지 교차한다.

| 시나리오 | 기대 |
|---|---|
| `first_seen = D-14`(2026-12-11) 브라우저 0건 + 재검색 | 분모 1 · 재검색 1 · 100.0% |
| `first_seen = D-13`(2026-12-12) 브라우저 0건 + 재검색 | 분모 **0** · `excluded_incomplete_events=1` · `incomplete_browsers=1` · 비율 `null` |
| `first_seen = D`(오늘 신규) 0건 | 분모 0 · 제외 1 |
| 창 이전부터 있던 브라우저(first_seen 2026-11-20) | 분모 1 · 재검색 1 |
| 오프셋 0~15일 | `+1일~+14일` 14건만 인정(87.5%), 당일·`+15일` 제외 |
| 자정 경계 | 당일 23:59:59 제외 · `+1일 00:00:00` 포함 · `+14일 23:59:59` 포함 · `+15일 00:00:00` 제외 |
| `is_test` · `results<0` · 자기 자신 · 다른 `query_norm` | 모두 제외(별도 건수로만 집계) |
| 관찰 미완료 브라우저의 재검색 | 분모·분자 모두 미반영 |
| `first_seen` 은 `is_test` 이벤트를 무시 | 비테스트 첫 검색이 12-20이면 미완료로 본다 |
| 합성 종합(29행) | 분모 9 · 재검색 4 · 44.44% · 제외 2건/2브라우저 · unknown 1 · test 2 |

`analytics.sql` ④ 정적 토큰도 고정한다: `first_seen`, `browser_first`, `complete_browsers`, `bf.first_seen <= p.report_date - 14`, `excluded_incomplete_events`, `incomplete_browsers`.

### 4.3 PII 마스킹 (재확인)

`scripts/search_pii_guard.py` 그대로 — 이메일·전화번호·URL 은 `sanitize_query()` 가 **null(None)** 을 돌려줘 로그를 남기지 않는다. PII 검사는 **80자 절단 전** 전체 문자열에서 하고, 안전한 검색어만 80자 제한(`MAX_LEN = 80`)으로 자른다(예: 70자 + ` user@example.com` → None).

---

## 5. 한글 초성 · 3언어 i18n · 6대 게임 기준일/쿠폰 변동 점검

### 5.1 한글 초성 실측 (`search.js` quickjs 시뮬레이션, ko 색인 399항목)

| 초성 | `source` `95b1014f` 1위 | 119-A `93c7753c` 1위 | 상태 |
|---|---|---|---|
| `ㅅㅂㅍㄹㅅ` | `/silver-palace/` (실버 팰리스) | `/silver-palace/` | 변동 없음 · 이미 매칭 |
| `ㅈㅂㄹ` | `/lol/#tab-mayhem` (증바람 3택 비교기, slug `lol`) | `/lol/#tab-mayhem` | 변동 없음 · 이미 매칭 |
| `ㅍㅋㅁ` | `/pokemon/` (포켓몬 챔피언스) | `/pokemon/` | 변동 없음 · 이미 매칭 |

- 두 커밋 모두 `data/apps.json` 허브 별칭에 세 초성이 이미 있어(`silver-palace` `ㅅㅂㅍㄹㅅ` · `lol` `ㅈㅂㄹ` · `pokemon` `ㅍㅋㅁ`) 누락·수정이 없다. **`data/apps.json` 무수정**(PR #214와 충돌 회피).
- 119-A가 추가한 `ㄹㅌㅊ`(tft)·`ㄹㄷㅋㄷ`(codes)는 이 브랜치에 없다(위 §1).

### 5.2 i18n 0건 재확인 (ko / en / zh-Hant)

- 참조 키 **410개**(`build.py` 리터럴 + `coupon_pages.py` + 동적 전개) ↔ `data/i18n.json` **739키** × 3언어 → **누락 0 · 빈 번역 0 · i18n.json 자체 결손 0**. `.has()`/`t_opt()` 게임별 선택 키 12종은 예외 처리.
- `data/i18n.json` 수정 0.

### 5.3 6대 게임 기준일·쿠폰 변동 점검 (2026-12-25 23:54 KST — 119-A 23:00 점검에서 54분 경과)

- `source` 변동 없음(`origin/source` = `95b1014f` 그대로, 새 커밋 0).
- 119-A 상태(`93c7753c`)에서 `scripts/coupon_audit.py --as-of "2026-12-25 23:54"` → **활성 40 / 만료 37** · 공식 15 · 성공 제보 1 · 미검증 18 · 만료 확인 중 6 · error 0 · **warn 30** · info 1 — 23:00 점검과 **동일 → 변동 없음**.
- `scripts/unverified_code_audit.py --as-of "2026-12-25 23:54"` → error 0 · **warn 48** · info 2 — 23:00과 **동일 → 변동 없음**.
- 6대 게임(실버 팰리스·원신·스타레일·명조·메이플스토리·LoL 증바람) 데이터 수정 0 → **변동 없음** (D-4 `PJ2KEBRAYSRM` · D-6 `10M1NTRNR` 포함 그대로). 외부 추적기 재수집은 하지 않고 로컬 SSOT 기준 비교만 했다.

---

## 6. 회귀 테스트 — `tests/120a/test_120a_cms_ananta_and_retention.py` (41 tests)

| 묶음 | 확인 내용 |
|---|---|
| `AnantaSchemaTests` | 스키마 JSON ↔ 115-A 10열 일치 · 확장 8열 · locations/game_meta 단일 출처(region·district·open_world 어휘·공식 호스트) · 샘플 유효 · published/draft 필터 · slug 중복 · 필수 열 누락 · district 도시 소속 · chapter/open_world 규칙 · official_source_url(published 필수·공식 도메인) · 18필드↔18열 무손실 왕복(이스케이프) · 제목 변경 시 slug 유지(URL 불변) · 같은 제목 slug 변경 위반 · CLI(정상 0 · 오류 1 · `--previous`) |
| `CmsCacheTests` | TTL 300초 타임라인(t=0 → t=299 → t=300 경계 → t=301 성공/실패) · Stale 폴백 + `stale_cache_fallback` · 콜드 스타트 실패 → `[]` + `cold_start_upstream_failure` · 비목록 응답 실패 처리 · 반열린 TTL 경계 · 제목 편집에도 slug/URL 불변 · draft 미노출 |
| `RetentionCohortBoundaryTests` | `first_seen` 경계(D-14 포함 / D-13 제외 / D 제외) · 오프셋 0~15일 · 자정 경계 · 창 시작/끝 경계 · is_test/results<0/자기 자신/다른 검색어 · 관찰 미완료 브라우저의 재검색 미반영 · is_test 는 first_seen 무시 · 전체 이력 first_seen · 합성 종합(9/4/44.44%) · 빈/전부 미완료 → null · `analytics.sql` ④ 토큰 |
| `PiiMaskingTests` | 이메일·전화·URL → null · 80자 절단 전 PII 검사 · 80자 제한 · 정상 검색어 불변·멱등 |
| `InitialConsonantAndI18nTests` | 초성 3종 별칭 존재 · `search.js` 시뮬레이션 1위 · 119-A 추가 초성 미존재 · i18n 410키 × 3언어 누락 0 · i18n 739키 결손 0 |
| `DocumentationTests` | 이 문서의 필수 항목·감사 근거 |

---

## 7. 로컬 검증

- `python3 scripts/build.py --clean` ✅ rc 0
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅
- `python3 -m pytest tests/120a tests/115a tests/116a tests/117a tests/118a` ✅
- `python3 scripts/validate_ananta_missions_sheet.py` ✅ rc 0 · `python3 scripts/cms_cache_sim.py` ✅ rc 0
- `dist/**` 미커밋. 병합·운영 배포 안 함.

---

## 8. 미확인 · 남은 일

- ANANTA 는 출시 전(2027-01-15 예정)이라 **실제 `ananta_missions` 데이터는 없다** — 스키마·검증기·샘플만 두었다. `/ananta/missions/[slug]` 라우트·로더 연결은 121-A.
- `region`·`district`·`open_world_elements` 어휘는 `data/games/ananta/locations.json` 의 현재 값(confirmed/reported 혼재)을 그대로 출처로 삼았다 — 지도 데이터가 바뀌면 스키마 enum 도 같이 갱신해야 한다(테스트가 불일치를 잡는다).
- `official_source_url` 공식 호스트 허용 목록은 `game_meta.json#official_links` 의 `official_site`·`steam`·`press_release` 만 — 새 공식 출처가 생기면 `game_meta.json` 에 먼저 추가한다.
- ④ 코호트 지표의 브라우저 키는 현 스키마에 브라우저 ID 컬럼이 없어 **`session_id` 대리 사용**이다. 실서비스에서는 브라우저 단위 익명 ID(첫 방문일 포함)가 필요하며, 이는 122차 스키마 변경 사항이다. 실제 Postgres 에서의 실행은 여전히 미검증(116-A 와 같은 로컬 SQLite/정적 검증만).
- 6대 게임 쿠폰·기준일은 로컬 SSOT 비교만 했다(외부 추적기 재수집 없음). 23:54 KST 기준 변동 없음.
