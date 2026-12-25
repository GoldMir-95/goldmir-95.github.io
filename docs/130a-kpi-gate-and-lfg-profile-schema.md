# 130-A — 1차 검증 KPI 게이트 현재 상태 · LFG(파티 매칭)/크로스 플랫폼 프로필 스키마 초안

> 130-A · 2026-12-26 (KST) · Pickle
> 기준 `origin/source` **`1e2b9de7753bf704cdb3435886089874c719a83d`** (PR #230 통합 배포본) → 작업 브랜치 `feat/130a-kpi-check-and-lfg-profile-schema` (워크트리 `/workspace/work/130a-wt`)
> 신규 7파일: `reports/130a-kpi-gate-status.json` · `data/schemas/lfg-party.schema.json` · `data/schemas/lfg-party.sample.json` · `data/schemas/cross-platform-profile.schema.json` · `data/schemas/cross-platform-profile.sample.json` · `tests/130a/test_130a_kpi_and_lfg_profile.py` · `docs/130a-kpi-gate-and-lfg-profile-schema.md`(이 문서) · 기존 파일 수정 **0**
> **Draft PR만 생성 · 병합·운영 배포 없음.** 1회 수행 후 종료. 실측 KPI 데이터는 아직 없다 — 리포트의 KPI 값은 전부 `null`·`PENDING` 이며 합성 수치를 실측으로 옮기지 않는다(**가짜 달성 수치 금지**).

---

## 0. 요약

| 항목 | 결과 |
|---|---|
| 1차 검증 KPI 게이트 | **`PENDING`**(실측 미수집) — ① 첫 검색 브라우저 **200 이상** · 14일 KST 재검색률 **15% 이상**(내부 기준·사이트 미표시). 125-A 템플릿 `template_pending_live_data` · `live_report` 전부 `null` 재확인 |
| 실측 투입 전 상태 | `config.json analytics.enabled=false` · 이벤트 저장소 미연결 · 관찰 완료 브라우저(`first_seen <= D-14`) 없음 → 두 KPI 모두 `value: null · decision: PENDING` |
| 임계치 경계 검증 | 199 → FAIL · **200 → PASS** · 201 → PASS · `null` → PENDING / 14.99 → FAIL · **15.0 → PASS** · 15.01 → PASS · `null` → PENDING (125-A `scripts/kpi_report_125a.py` 로 대조) |
| 합성 예시 분리 | 125-A 합성 표본(9건 · 42.86% → 종합 FAIL)은 경계 검증용 — 실측 아님. 리포트의 KPI `value` 로 옮기지 않음 |
| 열린 PR #231~#235 | 5개 전부 Draft · base `source` · `MERGEABLE/CLEAN` · CI `Build and test`·`screenshots` SUCCESS · merge-base = `1e2b9de7` · 합계 **25개 고유 파일** |
| 파일 교집합 · 충돌 | 10쌍 교집합 **전부 ∅** · 개별 `git merge-tree --write-tree` **5/5 무충돌** · 누적 5단계(231→232→233→234→235) **무충돌** · 130-A 포함 누적 병합 트리 테스트 **그린(시맨틱 충돌 0)** → **바로 통합 릴리스 가능** |
| LFG 스키마 | `data/schemas/lfg-party.schema.json` (JSON Schema **draft 2020-12** 초안 · `wired_into_build=false`) — `expires_at` 필수 · `slots_open <= party_size` · `moderation_status` · PII 금지 필드 거부 · 합성 샘플 2개(`synthetic: true`) |
| 크로스 플랫폼 프로필 스키마 | `data/schemas/cross-platform-profile.schema.json` (draft 2020-12 초안 · `wired_into_build=false`) — `visibility`(private/friends/public) · `linked_accounts[]` · `consent_version` · `deletion_requested_at` · 비밀번호·토큰·이메일 원문 거부 · 합성 샘플 2개 |
| 로컬 검증 | `build.py --clean` rc 0 · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` 통과 · `pytest tests/130a/ tests/125a/` **157 passed**(130a 107 · 125a 50) |

---

## 1. 기준 상태

| 항목 | 값 |
|---|---|
| 저장소 | `GoldMir-95/goldmir-95.github.io` |
| 기준 `origin/source` | `1e2b9de7753bf704cdb3435886089874c719a83d` (PR #230 통합 배포본 · 2026-12-26 04:00 KST) |
| 작업 브랜치 · 워크트리 | `feat/130a-kpi-check-and-lfg-profile-schema` · `/workspace/work/130a-wt` |
| 신규 파일 | 위 7파일 (데이터 JSON 5 · 테스트 1 · 문서 1) |
| 기존 파일 수정 | **0** (`CHANGELOG.md`·`HANDOFF.md` 도 건드리지 않는다 — PR #232 와 교집합 0 유지) |
| 원격에 남긴 것 | 본 브랜치 push 와 Draft PR 1건뿐. **병합·배포 없음** |
| `dist/**` | 커밋하지 않음(빌드 후 되돌림) |

---

## 2. 1차 검증 KPI 집계·판정 점검 (125-A 자산 재사용)

### 2.1 기준과 재사용 자산

- 지시: 130-A "1차 검증 KPI(첫 검색 브라우저 200개 / 14일 KST 재검색률 15%) 집계 및 LFG/프로필 스키마 초안".
- 1차 검증 KPI 는 **내부 기준이며 사이트 화면에 표시하지 않는다**(`site_visible: false`).
- **중복 구현 없음** — 125-A 가 만든 자산을 그대로 읽고 상태만 스냅샷한다.

| 125-A 자산 | 역할 | 130-A 에서 |
|---|---|---|
| `data/templates/125a-kpi-report-template.json` | KPI 정의·측정 창·제외 규칙·`live_report`(전부 null)·`synthetic_sample`(31개 합성 이벤트) | 현재 상태 원본으로 대조 |
| `scripts/kpi_report_125a.py` | 순수 함수 계산기 — `evaluate_kpi` · `evaluate` · `compute_research_rate` · `count_first_search_browsers` · `run_synthetic_sample` | 임계치 경계·`PENDING` 재판정 대조 |
| `tests/125a/test_125a_kpi_template.py` | 125-A 회귀 50건 | `pytest tests/130a/ tests/125a/` 로 함께 통과 확인 |
| `docs/125a-release-gate-merge-sequence-and-kpi.md` | 125-A 정의·근거 문서 | 정의 인용 (재서술 최소화) |

### 2.2 현재 판정 — `PENDING` (실측 미수집)

| # | KPI (`id`) | 목표 | 운영 연산자 | 현재 값 | 판정 |
|---|---|---|---|---|---|
| ① | 첫 검색 브라우저 (`first_search_browsers`) | **200 이상** | `>=` | `null` | **PENDING** |
| ② | 14일 KST 재검색률 (`research_rate_14d_pct`) | **15.0% 이상**(15%) | `>=` | `null` | **PENDING** |
| — | 종합 (`overall_decision`) | — | — | — | **PENDING** |

- 판정 규칙(125-A `evaluate` 그대로): 두 KPI 중 **하나라도 `null` 이면 종합도 `PENDING`**(미측정을 FAIL 로 보지 않는다) · 둘 다 PASS → PASS · 값이 있는데 하나라도 임계치 미만 → FAIL.
- 근거(2026-12-26 KST 재확인):
  - `data/templates/125a-kpi-report-template.json` → `status: "template_pending_live_data"` · `live_report` 수치 칸 **13개 전부 `null`** · `decision_*: "PENDING"`.
  - `config.json analytics.enabled=false` (기본 비활성) · 정적 사이트에는 실사용자 검색 이벤트 저장소가 연결되어 있지 않다.
  - `supabase/schema.sql` 은 제안 DDL 뿐이고 실제 DB 적용·수집 경로는 미검증이다.
  - 14일 KST 재검색률은 `first_seen <= D-14` 인 관찰 완료 브라우저가 있어야 분모가 생긴다.
- **가짜 달성 수치 금지**: 리포트 `gate.criteria[].value` 는 전부 `null` 이고 `decision` 은 `PENDING` 이다. `PASS`·`FAIL` 표기는 실측이 들어왔을 때만 쓴다.
- 125-A 합성 예시(`synthetic_sample`, `is_synthetic: true`)는 첫 검색 브라우저 9건 · 재검색률 42.86% → 종합 FAIL 로, **경계 규칙 검증용 합성 예시이며 실측이 아니다.** 130-A 리포트에서는 `synthetic_reference` 에 `is_synthetic: true`·"합성 예시 — 실측 아님" 라벨로 분리했고, `live_report`·게이트 `value` 로 옮기지 않았다(테스트가 고정).

### 2.3 임계치 경계 (125-A 헬퍼 실측 대조)

| 입력 | `first_search_browsers` 판정 | 입력 | `research_rate_14d_pct` 판정 |
|---|---|---|---|
| **199** | FAIL | **14.99** | FAIL |
| **200** | PASS | **15.0** | PASS |
| 201 | PASS | 15.01 | PASS |
| `null` | PENDING | `null` | PENDING |

- 조합: `evaluate(200, 15.0)` → PASS · `evaluate(199, 15.0)` → FAIL · `evaluate(200, 14.99)` → FAIL · `evaluate(200, null)`·`evaluate(null, 15.0)` → PENDING.
- `reports/130a-kpi-gate-status.json` 의 `gate.criteria[].boundary_checks` 를 `scripts/kpi_report_125a.py:evaluate_kpi()` 결과와 대조한다(`tests/130a`).

### 2.4 실측 투입 체크리스트 (`live_input_checklist`, 현재 전부 `done: false`)

| 단 | `id` | 할 일 | 근거(현재) |
|---|---|---|---|
| 1 | `enable_collection` | 검색 이벤트 수집 경로 결정·연결 — `search_events` 수집과 analytics 활성화 여부는 사용자 승인 필요 | `config.json analytics.enabled=false` · 실제 DB 연결 0 |
| 2 | `record_report_date` | 리포트 기준일 `report_date`(KST 달력일 D) 확정 → 창 `[D-13 00:00 KST, D+1 00:00 KST)` | `live_report.report_date = null` |
| 3 | `run_first_search_browsers` | 같은 창·같은 제외(`is_test=false` · PII 마스킹 제외)로 distinct `session_id` 집계(+ 보조 `new_first_seen_browsers`) | `live_report.first_search_browsers = null` |
| 4 | `run_research_rate` | ④ 절 SQL(`analytics_reports_5.sql` ④ = `analytics.sql` ④)로 `researched_rate_pct` 와 동반 컬럼 7종 채우기 | `live_report.researched_rate_14d_pct = null` |
| 5 | `evaluate_and_mark` | `kpi_report_125a.evaluate(first_search_browsers, researched_rate_14d_pct)` 로 `decision_*` 재계산 후 템플릿 `status` 를 `live_measured` 로 변경 | `status = template_pending_live_data` |

- 차단 사유(`live_data.blockers`): ① analytics 수집 백엔드 미연결(`analytics.enabled=false`) ② 제안 DDL 뿐 — 실제 DB 적용·수집 경로 미검증 ③ 관찰 기간 14일 경과 필요(`first_seen <= D-14`) ④ 브라우저 대리 키 한계(`session_id` 30분 anchor 세션 — 브라우저 ID 아님).
- 한계: 실측 전까지 **게이트 달성 여부는 미확인**이다. 이 문서·리포트의 `PENDING` 은 "미측정"이지 "미달"이 아니다.

### 2.5 `reports/130a-kpi-gate-status.json` 구조

| 키 | 내용 |
|---|---|
| `schema`·`round`·`base_commit` | `nexa-kpi-gate-status` · `130-A` · `1e2b9de7…` |
| `site_visible` / `internal_only` / `fake_pass_forbidden` | `false` / `true` / `true` |
| `source_assets` | 125-A 자산 경로·상태·`reused: true` · `duplicate_implementation: false` |
| `live_data` | `available: false` · `measured: false` · `status: "uncollected"` · `blockers[]` |
| `gate` | `overall_decision: "PENDING"` · `criteria[]`(목표·연산자·`value: null`·`decision: "PENDING"`·`boundary_checks[]`·`definition_ref`) |
| `synthetic_reference` | 합성 예시(9건 · 42.86% → FAIL) — `is_synthetic: true`, 게이트 판정에 쓰지 않음 |
| `live_input_checklist` | 위 5단계(전부 `done: false`) |
| `recommended_next_check` | 실측이 생겼을 때만 `evaluate()` 로 재판정한다는 안내 |
| `open_pr_conflict_check` | PR #231~#235 5건의 head·파일 수·`merge_tree_clean`·교집합 0·권장 시퀀스(§5) |

---

## 3. LFG(파티 매칭) 스키마 초안 — `data/schemas/lfg-party.schema.json`

- JSON Schema **draft 2020-12** · `$id: https://goldmir-95.github.io/data/schemas/lfg-party.schema.json` · `x-nexa.version: 130-A` · `status: draft-proposal` · **`wired_into_build: false`** (사이트 빌드·DB·라우트 미연결).
- 합성 샘플: `data/schemas/lfg-party.sample.json` (`synthetic: true`, 실존 유저·실제 모집 글 아님).

### 3.1 필드

| 필드 | 타입 | 필수 | 규칙 |
|---|---|---|---|
| `post_id` | string | ✅ | `^lfg_[a-z0-9]{6,24}$` — 공개용 익명 글 ID(사용자 식별자에서 파생하지 않음) |
| `game_slug` | string enum | ✅ | 게임 10종 slug — `data/apps.json#apps` 와 같은 값(lol·pokemon·tft·silver-palace·arc-raiders·wuwa·genshin·starrail·maplestory·sts2) |
| `mode` | string | ✅ | 1~40자 — 모드/콘텐츠. 연락처 패턴 금지 |
| `region` | string | ✅ | 1~32자 · `^[a-z0-9]+(?:-[a-z0-9]+)*$` — 서버/지역(예: `kr`, `na-east`) |
| `rank_min` | string enum | 선택 | 최소 티어 — `x-nexa.rank_order`(iron…challenger) 또는 `any`. 티어 무관 게임은 생략 |
| `rank_max` | string enum | 선택 | 최대 티어 — `rank_min <= rank_max` |
| `party_size` | integer | ✅ | 2~16 — 파티 정원(작성자 포함) |
| `slots_open` | integer | ✅ | 0~16 — 빈 자리 수. `0 <= slots_open <= party_size` |
| `lang` | string enum | ✅ | `ko`·`en`·`zh-Hant` — `data/i18n.json#languages` |
| `voice_chat` | boolean | ✅ | 음성 채팅 여부 |
| `created_at` | date-time | ✅ | 오프셋 포함 ISO 8601 |
| **`expires_at`** | date-time | ✅ **필수** | 오프셋 포함 ISO 8601 · `created_at < expires_at` · **TTL 최대 24시간** — 지나면 자동 만료 |
| `status` | string enum | ✅ | `open` / `full` / `closed` / `expired` |
| `moderation_status` | string enum | ✅ | `pending` / `clean` / `flagged` / `hidden` / `removed` — 신고·차단 안전 필드 |
| `host_handle` | string | ✅ | `^[a-z0-9_]{3,24}$` — 익명 핸들(프로필 `handle` 과 같은 형식) |
| `description` | string | 선택 | ≤200자 · 연락처 패턴 금지 |
| `report_count` | integer | 선택 | ≥0 — 서로 다른 신고자 수, 3건 이상이면 `flagged` |
| `synthetic` | boolean | 선택 | 합성 샘플 표시(실데이터에는 쓰지 않음) |

- 루트 `additionalProperties: false` — 스키마에 없는 필드는 전부 거부한다.

### 3.2 교차 필드·시간 규칙 (스키마 + `x-nexa.semantic_rules`)

1. **`slots_open <= party_size`** — 인원 초과 모집 불가(동등 허용, 초과만 오류). JSON Schema 로 표현할 수 없는 수치 비교라 테스트의 `lfg_semantics()` 가 강제한다.
2. `status == "open"` → `slots_open >= 1` · `status == "full"` → `slots_open == 0` — 스키마 `allOf` 의 `if/then` 으로도 강제.
3. `created_at < expires_at` 이고 `expires_at - created_at <= 24시간`(`x-nexa.ttl_hours_max: 24`).
4. **자동 만료**: `expires_at <= now`(만료 시각 정각 포함)이면 유효 상태는 `expired`. 공개 노출 필터는 `moderation_status == "clean"` **그리고** `status ∈ {open, full}` **그리고** `expires_at > now`.
5. `rank_min`·`rank_max` 를 둘 다 적으면 `rank_order` 기준 `rank_min <= rank_max`(둘 중 하나라도 `any` 면 무시).
6. `report_count >= 3` 이면 `moderation_status` 가 `clean` 일 수 없다(`flagged` 이상).
7. 같은 게임·지역이라도 `post_id` 는 글마다 고유한 익명 ID.

### 3.3 PII 차단 원칙

- **금지 필드**(`x-nexa.pii_policy.forbidden_fields`): `real_name`·`full_name`·`name`·`phone`·`phone_number`·`tel`·`email`·`e_mail`·`address`·`home_address`·`resident_number`·`rrn`·`ssn`·`social_security_number`·`birthdate`·`birthday`·`kakao_id`·`kakao`·`discord_id`·`discord`·`line_id`·`wechat`·`instagram`·`ip`·`ip_address`·`password`·`password_hash`·`token`·`access_token`·`refresh_token`·`api_key` — 스키마 `properties` 에 없고 `additionalProperties: false` 로 거부된다. **실명·전화·이메일·집 주소 필드는 스키마에 아예 두지 않는다.**
- **자유 텍스트 필터**(`$defs.no_contact_text` → `mode`·`description`): 이메일 · 국내/국제 전화번호 · 주민등록번호 · 외부 연락 링크(`http(s)://`, `www.`, `discord.gg/`, `discord.com/invite`, `open.kakao.com`, `pf.kakao.com`, `t.me/`, `wa.me/`) 패턴이 있으면 스키마 단계에서 거부.
- **익명 핸들만**: 작성자는 `host_handle` 만 둔다 — 실명·연락처 금지, 프로필 스키마 `handle` 과 같은 정규식.

### 3.4 모더레이션·신고/차단 안전 필드 (`moderation_status`)

| 상태 | 의미 |
|---|---|
| `pending` | 새 글 기본값 — 자동 검사(금칙어·연락처·PII 패턴) 대기 |
| `clean` | 자동 검사 통과 — 공개 가능 |
| `flagged` | 신고 누적·자동 필터로 **노출 보류**(운영 검토 대기) |
| `hidden` | 운영 숨김 — 목록·상세 제외 |
| `removed` | 삭제 — 사유 코드만 보존 |

- 신고 사유 enum: `spam` · `abuse` · `pii` · `scam` · `off_topic` · `other`.
- 신고 처리: 서로 다른 신고자 누적 **3건 이상 → `flagged`** · 운영 확인 후 `clean` 복구 또는 `hidden`/`removed`. 신고 1~2건은 유지.
- 차단: 조회자의 차단 목록에 `host_handle` 이 있으면 목록·상세에서 제외한다. **차단 목록은 조회자 비공개이며 글에 저장하지 않는다.**

### 3.5 합성 샘플 (`data/schemas/lfg-party.sample.json`)

| 샘플 | `game_slug` | `mode` | `party_size` / `slots_open` | `status` | 비고 |
|---|---|---|---|---|---|
| `lfg_sample0001` | `lol` | 솔로 랭크 듀오 | 2 / 1 | `open` | `rank_min: gold` · `rank_max: platinum` · `voice_chat: true` · KST 오프셋 · 24시간 TTL |
| `lfg_sample0002` | `arc-raiders` | 협동 레이드 | 3 / 0 | `full` | 티어 필드 생략 · `lang: en` · 12시간 TTL |

- 두 샘플 모두 `synthetic: true` · `host_handle` 은 프로필 합성 샘플(`nexa_demo_01`·`nexa_demo_02`)과 이어진다. 실존 유저 정보 없음.

---

## 4. 크로스 플랫폼 프로필 스키마 초안 — `data/schemas/cross-platform-profile.schema.json`

- JSON Schema **draft 2020-12** · `$id: https://goldmir-95.github.io/data/schemas/cross-platform-profile.schema.json` · `x-nexa.version: 130-A` · `status: draft-proposal` · **`wired_into_build: false`**.
- 합성 샘플: `data/schemas/cross-platform-profile.sample.json` (`synthetic: true`).

### 4.1 필드

| 필드 | 타입 | 필수 | 규칙 |
|---|---|---|---|
| `handle` | string | ✅ | `^[a-z0-9_]{3,24}$` — 익명 핸들(LFG `host_handle` 과 같은 형식) |
| `display_name` | string | ✅ | 1~32자 — 닉네임. 실명·연락처 패턴 금지 |
| `preferred_langs` | array | ✅ | 1~3개 · 중복 금지 · `ko`/`en`/`zh-Hant` |
| `timezone` | string | ✅ | IANA 시간대(예: `Asia/Seoul`, `America/Los_Angeles`, `UTC`) |
| `favorite_games` | array | ✅ | 0~10개 · 중복 금지 · 게임 10종 slug(`data/apps.json#apps`) |
| `linked_accounts` | array | ✅ | 0~10개 · `$defs.linked_account` (§4.2) |
| **`visibility`** | string enum | ✅ | **`private`** / **`friends`** / **`public`** |
| `consent_version` | string | ✅ | `^\d{4}-\d{2}-\d{2}$` — 동의한 방침·약관 버전 |
| `deletion_requested_at` | date-time 또는 `null` | ✅ | 삭제 요청 시각(오프셋 포함 ISO 8601) · `null` = 요청 없음 |
| `created_at` / `updated_at` | date-time | 선택 | 오프셋 포함 ISO 8601 |
| `synthetic` | boolean | 선택 | 합성 샘플 표시 |

- 루트 `additionalProperties: false` · 교차 규칙: `deletion_requested_at != null` → `visibility == "private"` · 같은 `platform` 중복 금지.

### 4.2 `linked_accounts[]` 구조 (`$defs.linked_account`)

| 필드 | 타입 | 필수 | 규칙 |
|---|---|---|---|
| `platform` | string enum | ✅ | `steam`·`epic`·`riot`·`xbox`·`playstation`·`nintendo`·`battlenet`·`kakao`·`naver`·`discord`·`google`·`apple` |
| `game_nick` | string | ✅ | 1~32자 — 해당 플랫폼 게임 닉. 이메일·전화번호·URL 금지 |
| `region` | string | ✅ | 2~32자(예: `kr`, `asia`, `us-west`) |
| `verification_status` | string enum | ✅ | `unverified` / `pending` / `verified` / `failed` / `revoked` |
| `verified_at` | date-time | 조건부 | `verification_status == "verified"` 이면 **필수**(스키마 `if/then`) |
| `linked_at` | date-time | 선택 | 연동 시각 |
| `visible_on_profile` | boolean | 선택 | 기본 `true` — 다른 사용자에게 이 계정을 보여줄지 |

- `linked_account` 도 `additionalProperties: false` — 계정 객체 안에도 민감 키를 넣을 수 없다.

### 4.3 공개 범위 · 동의 · 삭제 요청

| `visibility` | 열람 범위 |
|---|---|
| `private` | 본인만 |
| `friends` | NEXA 친구(상호 동의)만 |
| `public` | 누구나 — `handle`·`display_name`·`preferred_langs`·`favorite_games` 와 `visible_on_profile: true` 인 `linked_accounts` 만 노출 |

- `consent_version`: 동의한 개인정보처리방침·약관 버전. 문서가 바뀌면 새 버전 동의를 받아 갱신.
- `deletion_requested_at`: 값이 있으면 계정을 **비공개로 전환**하고 유예 기간 뒤 파기 대상으로 표시한다.

### 4.4 비밀번호·토큰·이메일 원문 금지

- 금지 키(`x-nexa.pii_policy.forbidden_fields`): `password`·`password_hash`·`token`·`access_token`·`refresh_token`·`api_key`·`cookie`·`session_token`·`oauth_token`·`email`·`e_mail`·`phone`·`phone_number`·`real_name`·`full_name`·`address`·`home_address`·`resident_number`·`rrn`·`birthday`·`ip`·`ip_address` 등 — 루트·`linked_accounts[]` 모두 `additionalProperties: false` 로 거부.
- **`credential_rule`**: 비밀번호·액세스/리프레시 토큰·세션 쿠키·OAuth 자격 증명은 이 스키마 밖(서버 시크릿 저장소)에만 둔다. 프로필에는 `linked_accounts[].verification_status` 와 `verified_at` 만 남긴다. 실제 OAuth 연동은 이 초안 범위 밖이다.
- 자유 텍스트(`display_name`·`game_nick`)에 연락처·이메일·URL 패턴이 있으면 `$defs.no_contact_text` 로 거부.

### 4.5 합성 샘플 (`data/schemas/cross-platform-profile.sample.json`)

| 샘플 | `handle` | `visibility` | `linked_accounts` | `deletion_requested_at` |
|---|---|---|---|---|
| 1 | `nexa_demo_01` | `public` | riot(verified·공개) · steam(unverified·비공개) | `null` |
| 2 | `nexa_demo_02` | `private` | discord(pending·비공개) | `2026-12-26T04:00:00+09:00` (삭제 요청 상태) |

- 두 샘플 모두 `synthetic: true` · 실존 유저 정보 없음(이메일·전화번호 형태 문자열 0 — 테스트가 고정).

---

## 5. 열린 PR #231~#235 충돌 검증 & 병합 시퀀스

검증 시각 2026-12-26 05:15 KST · 기준 `source` = `1e2b9de7753bf704cdb3435886089874c719a83d`.

### 5.1 열린 PR 상태 (gh 실측)

| PR | 차수 | head 브랜치 | HEAD | 파일 | 상태 | CI | `merge-tree` vs `source` |
|---|---|---|---|---|---|---|---|
| **#231** | 126-A | `feat/126a-post-release-integrity-gate` | `0ae7ffe38a57` | 1 | Draft · MERGEABLE/CLEAN | Build and test ✅ · screenshots ✅ | **무충돌** |
| **#232** | 126~130-B | `feat/126-130b-ui-finish` | `49e5cdca153a` | 8 | Draft · MERGEABLE/CLEAN | Build and test ✅ · screenshots ✅ | **무충돌** |
| **#233** | 127-A | `feat/127a-ananta-sheet-cache-logs-and-rls` | `614aa43907e6` | 5 | Draft · MERGEABLE/CLEAN | Build and test ✅ · screenshots ✅ | **무충돌** |
| **#234** | 128-A | `feat/128a-arc-metadata-and-riot-patch-pipeline` | `de430893a7aa` | 5 | Draft · MERGEABLE/CLEAN | Build and test ✅ · screenshots ✅ | **무충돌** |
| **#235** | 129-A | `feat/129a-zero-result-curation-engine` | `2c79c8e11421` | 6 | Draft · MERGEABLE/CLEAN | Build and test ✅ · screenshots ✅ | **무충돌** |

- 5개 전부 base `source` · merge-base = `1e2b9de7` (stale base 없음) · Pages Prepare/Deploy 는 Draft 라 SKIPPED.
- 합계 **+9,100 / −11 · 25개 고유 파일** (#231 +237 · #232 +188/−11 · #233 +3,190 · #234 +2,266 · #235 +3,219).

### 5.2 파일 목록 (25개 · PR 간 중복 0)

| PR | 파일 |
|---|---|
| #231 (1) | `docs/126a-post-release-integrity-gate.md` |
| #232 (8) | `CHANGELOG.md` · `HANDOFF.md` · `docs/126-130b-ui-finish.md` · `site/extra/silver-palace/index.html` · `site/extra/tft/index.html` · `site/static/css/nexa-chrome.css` · `tests/126_130b/test_126_130b.py` · `tests/126b_tft/test_126b_tft_board.py` |
| #233 (5) | `docs/127a-ananta-sheet-cache-logs-and-rls.md` · `scripts/ananta_sheet_connector_check.py` · `scripts/cms_cache_log_audit.py` · `scripts/rls_policy_audit.py` · `tests/127a/test_127a_connector_logs_and_rls.py` |
| #234 (5) | `data/patch-pipeline.json` · `data/schemas/arc-raiders-v2.schema.json` · `docs/128a-arc-metadata-and-riot-patch-pipeline.md` · `scripts/patch_pipeline_check.py` · `tests/128a/test_128a_arc_and_patch_pipeline.py` |
| #235 (6) | `data/policies/129a-zero-result-curation-rules.json` · `docs/129a-zero-result-curation-policy.md` · `reports/129a-curation-sample.json` · `reports/129a-curation-sample.md` · `scripts/zero_result_curator.py` · `tests/129a/test_129a_zero_result_curator.py` |

### 5.3 파일 교집합 표 (10쌍 전부 ∅)

| 쌍 | 교집합 | 쌍 | 교집합 | 쌍 | 교집합 |
|---|---|---|---|---|---|
| #231 × #232 | ∅ | #232 × #233 | ∅ | #233 × #235 | ∅ |
| #231 × #233 | ∅ | #232 × #234 | ∅ | #234 × #235 | ∅ |
| #231 × #234 | ∅ | #232 × #235 | ∅ | | |
| #231 × #235 | ∅ | #233 × #234 | ∅ | **비어 있지 않은 쌍: 0** | |

### 5.4 `git merge-tree` 실측 — 개별 5/5 · 누적 5단계 무충돌

- 개별: `git merge-tree --write-tree 1e2b9de7 <PR head>` → exit 0(충돌 0) **5/5** — PR #231 · PR #232 · PR #233 · PR #234 · PR #235 전부.
- 누적 시뮬레이션(로컬 전용 · 원격 변경 없음): `231 → 232 → 233 → 234 → 235` 순서로 트리 병합 5단계 모두 exit 0 — **어느 단계에서도 충돌 0**.
- **권장 병합 시퀀스**: `#231 → #232 → #233 → #234 → #235` (교집합 0 이므로 번호순 그대로. 다른 순서도 동일하게 무충돌).
- **130-A 와의 교집합 0**: 이 PR 의 신규 7파일은 #231~#235 의 25개 파일과 하나도 겹치지 않는다(`CHANGELOG.md`·`HANDOFF.md` 무수정). 130-A 까지 포함한 통합 릴리스도 바로 가능하다.
- 정적 검토 메모: #233 이 `tests/127a`·문서에만 `supabase`/`postgres` 단어를 쓰고 `scripts/` 신규 3종에는 없어 113-A `supa_refs` 스냅샷(1건)을 건드리지 않는다. #234 의 신규 스키마는 `arc-raiders-v2.schema.json`(샘플 파일 아님)이라 121-A missions 자동 스캔 대상도 아니다.
- **누적 병합 트리 실측(로컬 detached · 원격 변경 없음)**: `1e2b9de7` → #231 → #232 → #233 → #234 → #235 → 130-A 순서로 `git merge --no-ff` — **6단계 모두 무충돌**. 그 트리에서 `build.py --clean` rc 0 · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` OK · `pytest` **시맨틱 테스트 충돌 0** — `tests/130a` 107 · `tests/125a` 50 · `tests/127a` 44 · `tests/128a` 13 · `tests/129a` 55 · `tests/126b_tft` 4 · `tests/126_130b` 스크립트 15/15 · `tests/113a` 134 passed · `tests/115a~124a`+`130a` 545 passed·6 skipped · `tests/111a` 9 · `tests/114a_ops` 14 · `tests/117a` 13 · `tests/118a` 13 (124-A 는 빌드 전 낡은 `dist` 탓에 3건 실패했고 `build.py --clean` 후 전부 통과 — 126-A 문서의 알려진 dist 이슈와 동일).
- **병합·운영 배포는 사용자 승인 후 별도 수행**한다. 130-A 는 충돌 검증·시퀀스 정리까지 했다.

---

## 6. 로컬 검증 (`/workspace/work/130a-wt`)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | 모든 스크립트 동작 확인 |
| `python3 -m pytest tests/130a/ -q` | **107 passed** |
| `python3 -m pytest tests/125a/ -q` | **50 passed** |
| `python3 -m pytest tests/130a/ tests/125a/ -q` | **157 passed** |
| `python3 tests/113a/test_113a_migration_map.py` | 통과 (`supa_refs=1` · `*.sql` 3파일 스냅샷 유지) |
| 누적 병합 트리(#231~#235 + 130-A · 로컬 detached) | build rc 0 · check_build 오류 0·경고 0 · JS OK · pytest 시맨틱 충돌 0 (§5.4 실측) |

- `tests/130a/test_130a_kpi_and_lfg_profile.py` 검증 항목: KPI 현재 상태(`PENDING`·가짜 PASS 금지) · 임계치 경계(199/200/201 · 14.99/15.0/15.01 · `null` → PENDING)를 125-A 헬퍼와 대조 · 합성 분리 · 체크리스트 · 열린 PR 충돌 기록 / LFG 스키마(필수 필드·enum·`slots_open <= party_size`·`expires_at` 필수·status↔slots_open·TTL 24h·만료 필터·PII 금지 필드 거부·연락처 텍스트 거부·rank 순서·신고 3건 규칙) / 프로필 스키마(required·`visibility` enum·`linked_accounts` 구조·`verified` → `verified_at`·민감 키 거부·연락처 텍스트 거부·삭제 요청 → private·동의 버전) / 문서 필수 기록 · 113-A 스냅샷 보호 · 빌드 미연결.
- 외부 `jsonschema` 패키지가 설치돼 있지 않아 테스트에 **최소 검증기**(`$ref`·`type`·`enum`·`const`·`pattern`·길이·수치 범위·`items`·`required`·`additionalProperties`·`allOf`/`anyOf`/`oneOf`/`not`/`if-then-else`)를 포함했다 — 2020-12 전체 구현은 아니다(초안 검증에 필요한 키워드만).
- `dist/**` 는 커밋하지 않았다. GitHub Actions CI 에서 pytest 는 돌지 않는다(로컬 결과).

---

## 7. 미확인 · 한계

- **실측 KPI 없음** — 정적 사이트는 이벤트 저장소·analytics 가 꺼져 있다(`analytics.enabled=false`). 200/15% 달성 여부는 미확인이며 게이트는 `PENDING` 이다. 합성 예시(9 · 42.86%)는 실측이 아니다.
- **DB·빌드·라우트 미연결** — LFG·프로필 스키마는 초안 문서일 뿐이고 사이트·DB·계정 시스템 어디에도 연결되지 않았다(`wired_into_build: false`). OAuth 연동 흐름·신고 접수·차단 목록 저장·자동 만료 배치는 이번 범위 밖이다.
- **스키마 어휘는 초안** — 게임별 티어 명칭 정규화(`rank_order`), 플랫폼 목록, 신고 사유는 공통 어휘로 고정한 제안이며 실제 게임별 값과 다를 수 있다.
- **PR #231~#235 상태는 시점 기록** — head 가 바뀌면 `git merge-tree`·교집합을 다시 확인해야 한다. 시맨틱(테스트 단언) 충돌은 병합 후 통합 pytest 로 확인한다.
- **최소 검증기 한계** — 테스트 포함 검증기는 위 키워드만 해석한다(`format`·`unevaluatedProperties` 등은 패턴·`additionalProperties` 로 대체). 실제 런타임 검증 라이브러리 도입은 구현 단계 몫이다.

---

## 8. 재현 명령

```bash
git fetch origin source && git rev-parse origin/source     # 1e2b9de7753bf704cdb3435886089874c719a83d
git worktree add -b feat/130a-kpi-check-and-lfg-profile-schema /workspace/work/130a-wt origin/source
cd /workspace/work/130a-wt

# 열린 PR 충돌 검증
for pr in 231 232 233 234 235; do
  git fetch origin "refs/pull/$pr/head:refs/remotes/pr/$pr" -q
  git merge-tree --write-tree origin/source refs/remotes/pr/$pr > /dev/null && echo "#$pr clean"
done

# 로컬 검증
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
python3 -m pytest tests/130a/ tests/125a/ -q
python3 -m pytest tests/113a/ -q || python3 tests/113a/test_113a_migration_map.py
```

---

## 부록 — 이 PR 의 파일

| 파일 | 내용 |
|---|---|
| `reports/130a-kpi-gate-status.json` | 1차 검증 KPI 게이트 현재 상태(`PENDING`·실측 미수집) · 실측 투입 체크리스트 · 합성 분리 · 열린 PR #231~#235 충돌 검증 기록 |
| `data/schemas/lfg-party.schema.json` | LFG(파티 매칭) 모집 글 스키마 초안 (draft 2020-12 · `wired_into_build=false`) |
| `data/schemas/lfg-party.sample.json` | LFG 합성 샘플 2개 (`synthetic: true`) |
| `data/schemas/cross-platform-profile.schema.json` | 크로스 플랫폼 프로필 스키마 초안 (draft 2020-12 · `wired_into_build=false`) |
| `data/schemas/cross-platform-profile.sample.json` | 프로필 합성 샘플 2개 (`synthetic: true`) |
| `tests/130a/test_130a_kpi_and_lfg_profile.py` | KPI 경계·PENDING · LFG/프로필 스키마 검증 · 문서·스냅샷 보호 테스트 107건 |
| `docs/130a-kpi-gate-and-lfg-profile-schema.md` | 이 문서 |
