# 129-A — 0건 검색어 TOP 20 큐레이션 기준·엔진 (신규 가이드·FAQ·별칭)

- **기준 `source`**: `1e2b9de7753bf704cdb3435886089874c719a83d` (PR #230 통합 배포) → 브랜치 `feat/129a-zero-result-curation-engine`
- **기준 시각**: 2026-12-26 05:00 KST · **1회 수행** · **Draft PR만 생성 (병합·배포 안 함)**
- **지시**: Google Drive `NEXA AI 작업 지시 보드 (126차)` 129차 — 피클(129-A) "0건 검색어 TOP 20 기반 신규 가이드·FAQ·별칭 자동화 큐레이션 기준 수립"
- **원칙**: 엔진은 **읽기 전용**·**draft 전용**이다. `data/apps.json`·`data/guides/*.json` 등 어떤 원본도 수정하지 않는다. **실측 0건 원문은 미수집**이며, 이 문서의 실행 예시는 `data/drafts/118a-zero-result-aliases.json` 의 **합성 표본(top20) 기반 시뮬레이션**이다.
- **산출물**:
  - 정책/스키마 `data/policies/129a-zero-result-curation-rules.json`
  - 엔진 `scripts/zero_result_curator.py`
  - 테스트 `tests/129a/test_129a_zero_result_curator.py`
  - 실행 표본 `reports/129a-curation-sample.json` · `reports/129a-curation-sample.md`
  - 이 문서 `docs/129a-zero-result-curation-policy.md`

---

## 1. 파이프라인 흐름

```
0건 검색어 집계(JSON/CSV/118-A top20)
        │
        ▼
[1] 입력 정리  ── 정규화(trim·공백 축약·소문자·NFKC 초성 복원·80자)
        │          ├─ 잘못된 행(빈 term·zero_count≤0/비숫자) → drop
        │          ├─ is_test=true → drop (term 미기록)
        │          ├─ PII(email·phone·RRN·card·URL…) → [PII:kind] 마스킹 후 drop  ★원문 출력 금지
        │          ├─ 1자 검색어(len(squish)<2) → excluded_single_char 분리
        │          └─ 중복 term_key → 합산·통합
        ▼
[2] 점수·등급  ── score = zero_count*1.0 + unique_browsers*1.5 + researched_rate*10.0 → P0/P1/P2
        ▼
[3] 매칭       ── 읽기 전용 인덱스 스냅샷(data/apps.json · data/guides/*.json · data/tool-pages.json ·
        │          data/game-data/silver-palace/missions.json)으로 커버리지·허브·부분 일치 판정
        ▼
[4] 4단계 트리아지 (결정적 우선순위)
        0) already_covered → ignore, 1회성 노이즈 게이트 → ignore
        1) alias_add → 2) faq_add → 3) new_guide_draft → 4) ignore_or_out_of_scope
        ▼
[5] draft 큐 출력 ── JSON(queues 4종 · excluded · guardrails) + Markdown 요약.
                    실행 큐 항목은 전부 status="draft", auto_publish=false.
```

- CLI: `python3 scripts/zero_result_curator.py --input <집계.json|.csv> [--out-json ...] [--out-md ...] [--strict] [--as-of ISO]`
- 입력 형식: JSON 배열 / `{"items": [...]}`·`{"rows": [...]}` / CSV(`term,zero_count,unique_browsers,researched_rate,is_test`…) / 118-A 초안(`top20`)
- 기본 참고 자료: `data/drafts/118a-zero-result-aliases.json`(118-A 초안 — hub 보조 증거·`reserved`/`blocked` 보류 표시용, **수정 안 함**)

---

## 2. 입력 계약과 사전 필터

| 단계 | 규칙 | 산출 |
|---|---|---|
| 정규화 | trim · 공백 축약 · 소문자 · NFKC(호환 자모→초성 복원) · 80자 절단(PII 검사 **뒤**) | `term_key = squish(term)` |
| 잘못된 행 | `term` 공백이거나 `zero_count` 없음/0 이하/비숫자 | `excluded.dropped_invalid` |
| is_test | `is_test=true`(문자열 `"true"`·`"1"` 포함) | `excluded.dropped_is_test` (term 미기록) |
| PII | `scripts/search_pii_guard.pii_kinds` 검사 → 걸리면 원문 전체를 `[PII:kind]`·`[PII:kind1+kind2]` 로 치환 후 큐 제외 | `excluded.dropped_pii[]` (마스킹 토큰·패턴 종류·건수만) |
| 1자 검색어 | `len(squish(term)) < 2` | `excluded.excluded_single_char[]` (트리아지 미포함) |
| 중복 | 같은 `term_key` 행 통합: `zero_count` 합 · `unique_browsers` 최대 · `researched_rate` zero_count 가중 평균 · `rank` 최소 | `excluded.duplicates_merged` |

- `unique_browsers` 가 비면 `zero_count` 값으로 추정하고 항목에 `unique_browsers_assumed: true` 를 남긴다(118-A 합성 표본에는 고유 브라우저 수가 없다).
- `researched_rate` 는 `0.125`·`"12.5%"`·`12.5` 모두 비율(0~1)로 읽는다.
- 필드 별칭은 정책 `input_contract.field_aliases` 에 있다(`n`·`empty` → `zero_count`, `query`·`query_norm` → `term` 등).

---

## 3. 4단계 트리아지 기준 (결정적 우선순위)

### (선행 게이트)

1. **이미 해결(`already_covered`)** — 검색어의 모든 토큰이 한 타깃(허브·도구·도구 페이지·가이드·미션)의 검색 키에 걸리면 이미 검색으로 해결되는 검색어다. `ignore_or_out_of_scope` 사유 `already_covered` + `covered_by`(타깃 id·제목·URL). `site/static/js/search.js` 의 `tokenPlace`(제목 단어 → 키 단어 → 제목 부분 문자열 → 키 부분 문자열, 초성은 제목·단어 초성)와 같은 규칙으로 근사한다.
2. **1회성 노이즈 게이트(`one_off_noise`)** — `zero_count ≤ 1` 이고 `unique_browsers ≤ 1` 이면 실행 큐에 넣지 않는다.
3. **별칭 후보 차단** — 아래 `alias_add` 의 남은 토큰에 주제 수정어(`신규`·`최신`·`출시`·`업데이트`·`패치`·`너프`·`버프`·`신캐` 등)가 있으면 새 주제로 보고 별칭으로 접지 않는다.

### 1) `alias_add` — 별칭 보강 제안

- **대상**: 기존 허브(`data/apps.json apps.<hub>.aliases`) · 도구(`apps.<hub>.tools[href=…].aliases`) · 도구 페이지(`data/tool-pages.json tools[].aliases`, published) · 미션(`data/game-data/silver-palace/missions.json rows[].aliases`, published). 가이드 JSON 에는 `aliases` 필드가 없으므로 제외.
- **조건**: 허브(이름 ko/en/zh·별칭) 또는 전체 인덱스에서 남은 토큰이 한 타깃에 **모두** 부분 일치하고, 그 표기 불일치 유형이 아래 중 하나일 때.
  - `synonym_variant` — 동의어·표기 불일치(정책 `synonym_groups`: 등급표↔티어표·쿠폰↔리딤 코드·핫픽스↔hotfix·지도↔맵…)
  - `typo_variant` — 편집 거리 규칙(2자 이하 0 · 3~5자 1 · 6자 이상 2)
  - `initial_consonant` — 초성 토큰이 제목·키 단어의 초성과 일치(예: `ㅁㅈ ㄷㄱㅍ` → 명조/등급표)
  - `abbreviation_variant` — 키 단어의 엄격한 접두 약어
  - `language_variant` — 영문·중문 토큰 직접 일치
  - `existing_entity_variant` — 기타 기존 엔티티 표기
- **출력**: `target`(id·종류·제목·URL) + `proposal`(`file`·`pointer`·`aliases_to_add`·`operation: append_if_absent`·`requires_human_review: true`) + `evidence.matched_tokens`.
- 엔진은 파일을 쓰지 않는다. 사람이 `data/apps.json`·`missions.json` 등에 별칭을 추가하는 PR 을 연다.

### 2) `faq_add` — FAQ 초안 큐

- **조건**: 질문형 검색어(`faq_intent_patterns`: 방법·어떻게·왜·뭐·차이·비교·얼마·언제·시간·가능·되나요·할까·조건·순서·이유·사용법·`?`·`vs`)이고 허브/가이드가 존재할 때.
- **대상**: 허브 FAQ `data/seo-related.json faq.<hub>` 또는 가이드 FAQ `data/guides/<slug>.json faq[]`.
- **출력**: `proposal.draft_question`(검색어) · `answer_lines: []` · `answer_status: "needs_official_source"`.
- **답변 3줄은 엔진이 지어내지 않는다.** 공식 출처를 확인한 사람이 작성한다.

### 3) `new_guide_draft` — 신규 가이드 초안 큐

- **조건**: 허브 식별 가능 · `guide_excluded_hubs`(codes·calendar·my·feed) 아님 · `zero_count ≥ 2` · (`score ≥ 5.0` **또는** `researched_rate ≥ 0.10`).
- **출력**: `proposal` — `file: data/guides/zero-draft-<hub>-<sha1(term_key)[:8]>.json`, `slug_suggestion`, `title_suggestion.ko: "<검색어> 가이드"`, **`status: "draft"`, `auto_publish: false`**, `hold`(118-A 초안에 `reserved`/`blocked` 로 보류된 검색어면 `true` + `hold_reason`).
- 자동 공개 금지. 공개는 공식 출처 확인·사람 검토·별도 PR 로만.

### 4) `ignore_or_out_of_scope` — 실행 제외

| 사유 | 의미 |
|---|---|
| `already_covered` | 기존 인덱스가 이미 덮음(`covered_by` 첨부) |
| `one_off_noise` | `zero_count ≤ 1` 및 `unique_browsers ≤ 1` |
| `unrelated_keyword` | 허브·동의어·오타·질문 패턴 어디에도 안 걸림 |
| `low_demand` | 허브는 있으나 수요 임계치 미달 |
| `out_of_scope_hub` | 가이드 대상이 아닌 유틸 허브(codes·calendar·my·feed) |

---

## 4. 점수 공식 · 등급

```
score = zero_count * 1.0 + unique_browsers * 1.5 + researched_rate * 10.0
```

- `researched_rate` 는 0~1 비율(문자열 `"12.5%"`·`"0.125"` 허용).
- 소수 둘째 자리 반올림(half-up).
- 등급: **P0 ≥ 10.0 · P1 ≥ 6.0 · P2 ≥ 0.0**
- 결정적 정렬: `등급(P0→P2) → score 내림차순 → term_key 오름차순`. 입력 행 순서가 바뀌어도 같은 결과를 낸다.
- 항목 id: `alias-`·`faq-`·`guide-`·`ign-` + `sha1(term_key)[:8]`.

| 예시 | zero_count | unique_browsers | researched_rate | score | 등급 |
|---|---:|---:|---:|---:|---|
| 아수라장 등급표 | 4 | 3 | 0.10 | 9.50 | P1 |
| 증바람 3택 비교긱 | 3 | 2 | 0 | 6.00 | P1 |
| 명조 지도 | 3 | 2 | 0 | 6.00 | P1 |
| 명조 에코 | 2 | 2 | 0 | 5.00 | P2 |
| 명조 룬 | 2 | 1 | 0 | 3.50 | P2 (low_demand) |

---

## 5. 가드레일 — 자동 공개 금지

- `auto_publish: false` · 실행 큐 항목 `status: "draft"` **강제**. 금지 status: `published`·`live`·`released` — 산출물 어디에도 나타나지 않는다(`check_guardrails` 검사, CLI `--strict` 는 위반 시 exit 1).
- **읽기 전용**: `data/apps.json`·`data/guides/*.json`·`data/tool-pages.json`·`data/game-data/silver-palace/missions.json`·`data/drafts/118a-zero-result-aliases.json` 무수정. 인덱스 스냅샷에 각 파일 sha256 을 남긴다.
- **PII**: `search_pii_guard.pii_kinds` 로 80자 절단 전 원문 전체 검사 → 원문 전체를 `[PII:kind]` 로 치환하고 큐 제외. 결과 JSON·Markdown 어디에도 원문 PII 가 남지 않는다. `dropped_pii` 레코드에는 `masked_term`·`pii_kinds`·`rows`·`zero_count` 만 둔다.
- 모든 제안에 `requires_human_review: true`. 사이트·검색 색인·빌드 파이프라인은 이 정책 파일과 엔진을 읽지 않는다.

---

## 6. 주간 운영 루틴

| 단계 | 시점 | 할 일 |
|---:|---|---|
| 1 | 매주 월 10:00 KST | 지난주 0건 검색어 집계(당일 제외·is_test 제외·PII 마스킹 완료)를 JSON/CSV 로 받아 `zero_result_curator.py` 에 넣는다. |
| 2 | 월 10:10 | `alias_add` P0/P1 부터 검토 → `data/apps.json`·`missions.json` 별칭 PR → 반영 후 같은 검색어가 결과 1위에 오르는지 확인. |
| 3 | 월 10:30 | `faq_add` P0/P1 은 공식 출처를 확인해 3줄 답변·FAQ 문항 작성(출처 없으면 보류 표시). |
| 4 | 월 11:00 | `new_guide_draft` 는 `status=draft` 초안으로만 작성. 공식 출처가 확인된 항목만 별도 PR·사람 검토 후 공개. `hold`(`reserved`/`blocked`)는 해제 근거 확인까지 유지. |
| 5 | 월 마무리 | `ignore_or_out_of_scope` 사유 분포 기록 → 규칙·동의어·임계치 조정. PII 마스킹이 1건 이상이면 수집 경로 점검 티켓. |

---

## 7. 118-A 합성 표본 실행 결과 (실측 0건 원문 미수집)

- 실행: `python3 scripts/zero_result_curator.py --input data/drafts/118a-zero-result-aliases.json --out-json reports/129a-curation-sample.json --out-md reports/129a-curation-sample.md --as-of "2026-12-26T05:00:00+09:00" --strict`
- **입력은 `data/drafts/118a-zero-result-aliases.json` top20 합성 표본(20행)** 이다. 실제 라이브 0건 검색어 원문은 수집되지 않았다(`data_status: synthetic-sample`, `live_zero_result_raw: not-collected`).

| 분류 | 수 | 비고 |
|---|---:|---|
| `alias_add` | 0 | 17개는 119-A 반영분으로 이미 해결(`already_covered`) |
| `faq_add` | 0 | — |
| `new_guide_draft` | 3 | `명조 에코`(HOLD `prior_118a_blocked`) · `명조 지도` · `증바람 신규 증강`(HOLD `prior_118a_reserved`) — 모두 P2·5.00 |
| `ignore_or_out_of_scope` | 17 | 전부 `already_covered` |
| 제외 | 0 | is_test 0 · PII 0 · 1자 0 · 중복 0 · 잘못된 행 0 |

- 해석: 118-A 초안의 20개 중 17개는 119-A(PR #230)에서 `data/apps.json` 별칭·도구 별칭으로 실반영돼 지금 인덱스에서 이미 해결된다. 남은 3개는 기존 문서가 없는 주제라 `new_guide_draft`(status=draft, 보류 2건)로 큐에 들어간다. 이는 "지금 다시 넣으면 새로 만들 것"을 결정적으로 골라 내는 확인이다.
- `alias_add`·`faq_add` 경로는 테스트에서 실제 인덱스 기반 합성 검색어로 검증한다: `아수라장 등급표` → alias_add(동의어, `tool:lol#tab-solo`) · `증바람 3택 비교긱` → alias_add(오타, `tool:lol#tab-mayhem`) · `ㅁㅈ ㄷㄱㅍ` → alias_add(초성, `tool:wuwa#tab-roster`) · `명조 지도 어떻게 봐요?` → faq_add(`hub:wuwa`) · `명조 지도` → new_guide_draft(wuwa) · `날씨` → ignore(unrelated_keyword) · `명조 신캐`(zc 1) → ignore(one_off_noise).

### 한계

- **실측 0건 원문 미수집** — 모든 수치는 합성 표본·테스트 입력 시뮬레이션이다.
- `unique_browsers` 가 없는 표본은 `zero_count` 로 추정(`unique_browsers_assumed: true`).
- 커버리지 판정은 빌드 산출물 search.json 이 아니라 원본 데이터를 읽어 `search.js` 규칙을 근사한다(빌드 후 실검색과 1:1 동일 보장 없음).
- 오타·동의어 판정은 결정적 문자열 규칙이라 문맥 의미를 모른다. P2 이하 항목은 참고용.

---

## 8. 파일과 검증

| 파일 | 역할 |
|---|---|
| `data/policies/129a-zero-result-curation-rules.json` | 큐레이션 정책·점수 공식·트리아지 4단계·동의어·질문 패턴·주간 루틴·한계(기계 판독) |
| `scripts/zero_result_curator.py` | 큐레이션 엔진 CLI(읽기 전용·draft 전용·PII 차단) |
| `tests/129a/test_129a_zero_result_curator.py` | 회귀 테스트 |
| `reports/129a-curation-sample.json` · `.md` | 118-A 합성 표본 실행 산출물(재현 가능: `--as-of` 고정) |
| `docs/129a-zero-result-curation-policy.md` | 이 문서 |

검증(로컬):

```
python3 scripts/build.py --clean
python3 scripts/check_build.py          # 오류 0 · 경고 0
python3 tests/run_js_tests.py
python3 -m pytest tests/129a/ -v
python3 scripts/zero_result_curator.py --input data/drafts/118a-zero-result-aliases.json --out-json reports/129a-curation-sample.json --out-md reports/129a-curation-sample.md --as-of "2026-12-26T05:00:00+09:00" --strict
```
