# 135-A — 0건 검색어 큐레이션 엔진 v2 결과 (draft)

- 정책: `135a-zero-result-curation-v2` rev 1.0.0 (base `129a-zero-result-curation`) · 모드: **draft-only** · 생성: 2026-12-26T15:00:00+09:00
- 입력: `118a-zero-result-aliases.json` (draft118a-top20, 20행) · 데이터 상태: **synthetic-sample** (실측 0건 원문 not-collected)
- **자동 공개 금지** — 산출 항목은 모두 `status: draft`, `auto_publish: false`. 어떤 원본 데이터도 수정하지 않는다.
- 스코어: `score = zero_count*1.0 + unique_browsers*1.5 + researched_rate*10.0 + recency_bonus + hub_bonus` (top 20)

## 1. 요약

| 항목 | 수 |
|---|---:|
| 입력 행 | 20 |
| 트리아지 대상(행 통합 후) | 20 |
| 클러스터 | 20 (변형 병합 0) |
| 실행 큐 합계 (alias+faq+guide) | 3 |
| `alias_add` | 0 |
| `faq_add` | 0 |
| `new_guide_draft` | 3 |
| `ignore_or_out_of_scope` | 17 |
| 제외: is_test | 0 |
| 제외: PII 마스킹 | 0 |
| 분리: 1자 검색어 | 0 |
| 통합: 중복 행 | 0 |
| 폐기: 잘못된 행 | 0 |

실행 큐 등급 분포: **P0** 0 · **P1** 3 · **P2** 0

## 2. TOP 20 클러스터

| 순위 | 등급 | 점수 | 대표 검색어 | 변형 | 빈도 | 최근성(일) | 허브 | 분류 | 사유 |
|---:|---|---:|---|---:|---:|---:|---|---|---|
| 1 | P0 | 13.50 | `보석 건틀릿` | 1 | 5 | - | lol | ignore_or_out_of_scope | already_covered |
| 2 | P0 | 11.00 | `10m1ntrnr` | 1 | 4 | - | pokemon | ignore_or_out_of_scope | already_covered |
| 3 | P0 | 11.00 | `명조 핫픽스` | 1 | 4 | - | wuwa | ignore_or_out_of_scope | already_covered |
| 4 | P0 | 11.00 | `포켓몬 챔피언스 쿠폰` | 1 | 4 | - | pokemon | ignore_or_out_of_scope | already_covered |
| 5 | P1 | 8.50 | `글로벌 챌린지` | 1 | 3 | - | pokemon | ignore_or_out_of_scope | already_covered |
| 6 | P1 | 8.50 | `명조 등급표` | 1 | 3 | - | wuwa | ignore_or_out_of_scope | already_covered |
| 7 | P1 | 8.50 | `명조 안나` | 1 | 3 | - | wuwa | ignore_or_out_of_scope | already_covered |
| 8 | P1 | 8.50 | `증바람 탱커` | 1 | 3 | - | lol | ignore_or_out_of_scope | already_covered |
| 9 | P1 | 8.50 | `포켓몬 챔피언스 이상한 소포` | 1 | 3 | - | pokemon | ignore_or_out_of_scope | already_covered |
| 10 | P1 | 6.00 | `되풀이` | 1 | 2 | - | lol | ignore_or_out_of_scope | already_covered |
| 11 | P1 | 6.00 | `레귤레이션 M-D` | 1 | 2 | - | pokemon | ignore_or_out_of_scope | already_covered |
| 12 | P1 | 6.00 | `롤 증바람 공략` | 1 | 2 | - | lol | ignore_or_out_of_scope | already_covered |
| 13 | P1 | 6.00 | `명조 루시엘` | 1 | 2 | - | wuwa | ignore_or_out_of_scope | already_covered |
| 14 | P1 | 6.00 | `명조 에코` | 1 | 2 | - | wuwa | new_guide_draft | demand_threshold_met |
| 15 | P1 | 6.00 | `명조 지도` | 1 | 2 | - | wuwa | new_guide_draft | demand_threshold_met |
| 16 | P1 | 6.00 | `양손잡이` | 1 | 2 | - | lol | ignore_or_out_of_scope | already_covered |
| 17 | P1 | 6.00 | `증바람 27.1` | 1 | 2 | - | lol | ignore_or_out_of_scope | already_covered |
| 18 | P1 | 6.00 | `증바람 메이지` | 1 | 2 | - | lol | ignore_or_out_of_scope | already_covered |
| 19 | P1 | 6.00 | `증바람 신규 증강` | 1 | 2 | - | lol | new_guide_draft | demand_threshold_met |
| 20 | P1 | 6.00 | `포켓몬 챔피언스 티어표` | 1 | 2 | - | pokemon | ignore_or_out_of_scope | already_covered |

## 3. 실행 큐

### 3.1 alias_add — 별칭 보강 제안

_해당 항목 없음_

### 3.2 faq_add — FAQ 초안 큐

_해당 항목 없음_

### 3.3 new_guide_draft — 신규 가이드 초안 큐 (status=draft)

| 등급 | 점수 | 대표 검색어 | 변형 | 허브 | 사유 | 대상·제안 |
|---|---:|---|---:|---|---|---|
| P1 | 6.00 | `명조 에코` | 1 | wuwa | demand_threshold_met | 초안 슬러그 `zero-draft-wuwa-154eee44` · HOLD prior_118a_blocked |
| P1 | 6.00 | `명조 지도` | 1 | wuwa | demand_threshold_met | 초안 슬러그 `zero-draft-wuwa-9122f13c` |
| P1 | 6.00 | `증바람 신규 증강` | 1 | lol | demand_threshold_met | 초안 슬러그 `zero-draft-lol-2a709ec7` · HOLD prior_118a_reserved |

### 3.4 ignore_or_out_of_scope — 실행 제외

| 사유 | 수 |
|---|---:|
| `already_covered` | 17 |

| 등급 | 점수 | 대표 검색어 | 변형 | 허브 | 사유 | 근거 |
|---|---:|---|---:|---|---|---|
| P0 | 13.50 | `보석 건틀릿` | 1 | lol | already_covered | 이미 해결: 리그 오브 레전드 (hub:lol) |
| P0 | 11.00 | `10m1ntrnr` | 1 | pokemon | already_covered | 이미 해결: 리딤 코드 센터 (hub:codes) |
| P0 | 11.00 | `명조 핫픽스` | 1 | wuwa | already_covered | 이미 해결: 명조 (hub:wuwa) |
| P0 | 11.00 | `포켓몬 챔피언스 쿠폰` | 1 | pokemon | already_covered | 이미 해결: 활성 리딤 코드 (tool:codes#tab-active) |
| P1 | 8.50 | `글로벌 챌린지` | 1 | pokemon | already_covered | 이미 해결: 일정 목록 23건 (tool:calendar#tab-list) |
| P1 | 8.50 | `명조 등급표` | 1 | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P1 | 8.50 | `명조 안나` | 1 | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P1 | 8.50 | `증바람 탱커` | 1 | lol | already_covered | 이미 해결: 증바람 3택 비교기 (tool:lol#tab-mayhem) |
| P1 | 8.50 | `포켓몬 챔피언스 이상한 소포` | 1 | pokemon | already_covered | 이미 해결: 활성 리딤 코드 (tool:codes#tab-active) |
| P1 | 6.00 | `되풀이` | 1 | lol | already_covered | 이미 해결: 증강 도감 83종 (tool:lol#tab-augments) |
| P1 | 6.00 | `레귤레이션 M-D` | 1 | pokemon | already_covered | 이미 해결: 포켓몬 챔피언스 (hub:pokemon) |
| P1 | 6.00 | `롤 증바람 공략` | 1 | lol | already_covered | 이미 해결: 리그 오브 레전드 (hub:lol) |
| P1 | 6.00 | `명조 루시엘` | 1 | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P1 | 6.00 | `양손잡이` | 1 | lol | already_covered | 이미 해결: 증강 도감 83종 (tool:lol#tab-augments) |
| P1 | 6.00 | `증바람 27.1` | 1 | lol | already_covered | 이미 해결: 일정 목록 23건 (tool:calendar#tab-list) |
| P1 | 6.00 | `증바람 메이지` | 1 | lol | already_covered | 이미 해결: 증바람 3택 비교기 (tool:lol#tab-mayhem) |
| P1 | 6.00 | `포켓몬 챔피언스 티어표` | 1 | pokemon | already_covered | 이미 해결: 싱글 랭킹 TOP 10 (tool:pokemon#tab-rank) |

## 4. 클러스터 병합 내역

_병합된 변형 없음_

## 5. 제외·분리 내역

- is_test 제외: **0행**
- PII 마스킹·제외: **0행** — 원문은 출력하지 않음
- 1자 검색어 분리(트리아지 미포함): **0건**
- 중복 행 통합: **0행** · 잘못된 행 폐기: **0행**

## 6. 가드레일

- `auto_publish: false` · `status: draft` 강제 — 자동 공개·자동 병합 없음
- 읽기 전용 — `data/apps.json` · `data/guides/*.json` · `data/tool-pages.json` · missions.json · 118-A 초안 무수정
- PII — `scripts/search_pii_guard.pii_kinds` 검사(80자 절단 전) → 원문 전체를 `[PII:kind]` 로 치환하고 큐 제외

## 7. 한계

- 실제 라이브 0건 검색어 원문은 미수집 — 현재 결과는 data/drafts/118a-zero-result-aliases.json 의 합성 표본 top20 기반 시뮬레이션이다.
- 최근성(last_seen·days_since_last_seen)은 입력에 있을 때만 반영한다. 118-A 합성 표본에는 없어 최근성 보너스는 0이다.
- 클러스터 병합은 canonical token·초성·1토큰 오타의 결정적 문자열 규칙이다. 문맥 의미(예: 같은 게임의 서로 다른 주제)는 판단하지 못한다.
- unique_browsers 클러스터 합산은 최대값(보수적)이다. 실측 집계에서는 사용자 단위 중복 제거가 필요하다.
- v2 엔진은 어떤 문서도 자동 공개하지 않는다(status=draft 강제). 별칭 반영·FAQ 답변·가이드 본문은 공식 출처 확인과 사람 검토가 필요하다.
