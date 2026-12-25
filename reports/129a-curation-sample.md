# 129-A — 0건 검색어 큐레이션 결과 (draft)

- 정책: `129a-zero-result-curation · rev 1.0.0` · 모드: **draft-only** · 생성: 2026-12-26T05:00:00+09:00
- 입력: `118a-zero-result-aliases.json` (draft118a-top20, 20행) · 데이터 상태: **synthetic-sample** (실측 0건 원문 not-collected)
- 인덱스 스냅샷(읽기 전용): 허브 14 · 도구 56 · 가이드 28 · 도구 페이지 15 · 미션 52
- **자동 공개 금지** — 산출 항목은 모두 `status: draft`, `auto_publish: false`. 이 엔진은 어떤 원본 데이터도 수정하지 않는다.

## 1. 요약

| 항목 | 수 |
|---|---:|
| 입력 행 | 20 |
| 트리아지 대상 | 20 |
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

실행 큐 등급 분포: **P0** 0 · **P1** 0 · **P2** 3

## 2. 실행 큐

### 2.1 alias_add — 별칭 보강 제안

_해당 항목 없음_

### 2.2 faq_add — FAQ 초안 큐

_해당 항목 없음_

### 2.3 new_guide_draft — 신규 가이드 초안 큐 (status=draft)

| 등급 | 점수 | 검색어 | 허브 | 사유 | 대상·제안 |
|---|---:|---|---|---|---|
| P2 | 5.00 | `명조 에코` | wuwa | demand_threshold_met | 초안 슬러그 `zero-draft-wuwa-154eee44` · HOLD prior_118a_blocked |
| P2 | 5.00 | `명조 지도` | wuwa | demand_threshold_met | 초안 슬러그 `zero-draft-wuwa-9122f13c` |
| P2 | 5.00 | `증바람 신규 증강` | lol | demand_threshold_met | 초안 슬러그 `zero-draft-lol-2a709ec7` · HOLD prior_118a_reserved |

### 2.4 ignore_or_out_of_scope — 실행 제외

| 사유 | 수 |
|---|---:|
| `already_covered` | 17 |

| 등급 | 점수 | 검색어 | 허브 | 사유 | 근거 |
|---|---:|---|---|---|---|
| P0 | 12.50 | `보석 건틀릿` | lol | already_covered | 이미 해결: 리그 오브 레전드 (hub:lol) |
| P0 | 10.00 | `10m1ntrnr` | pokemon | already_covered | 이미 해결: 리딤 코드 센터 (hub:codes) |
| P0 | 10.00 | `명조 핫픽스` | wuwa | already_covered | 이미 해결: 명조 (hub:wuwa) |
| P0 | 10.00 | `포켓몬 챔피언스 쿠폰` | pokemon | already_covered | 이미 해결: 활성 리딤 코드 (tool:codes#tab-active) |
| P1 | 7.50 | `글로벌 챌린지` | pokemon | already_covered | 이미 해결: 일정 목록 23건 (tool:calendar#tab-list) |
| P1 | 7.50 | `명조 등급표` | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P1 | 7.50 | `명조 안나` | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P1 | 7.50 | `증바람 탱커` | lol | already_covered | 이미 해결: 증바람 3택 비교기 (tool:lol#tab-mayhem) |
| P1 | 7.50 | `포켓몬 챔피언스 이상한 소포` | pokemon | already_covered | 이미 해결: 활성 리딤 코드 (tool:codes#tab-active) |
| P2 | 5.00 | `되풀이` | lol | already_covered | 이미 해결: 증강 도감 83종 (tool:lol#tab-augments) |
| P2 | 5.00 | `레귤레이션 M-D` | pokemon | already_covered | 이미 해결: 포켓몬 챔피언스 (hub:pokemon) |
| P2 | 5.00 | `롤 증바람 공략` | lol | already_covered | 이미 해결: 리그 오브 레전드 (hub:lol) |
| P2 | 5.00 | `명조 루시엘` | wuwa | already_covered | 이미 해결: 공명자 도감 61명 (tool:wuwa#tab-roster) |
| P2 | 5.00 | `양손잡이` | lol | already_covered | 이미 해결: 증강 도감 83종 (tool:lol#tab-augments) |
| P2 | 5.00 | `증바람 27.1` | lol | already_covered | 이미 해결: 일정 목록 23건 (tool:calendar#tab-list) |
| P2 | 5.00 | `증바람 메이지` | lol | already_covered | 이미 해결: 증바람 3택 비교기 (tool:lol#tab-mayhem) |
| P2 | 5.00 | `포켓몬 챔피언스 티어표` | pokemon | already_covered | 이미 해결: 싱글 랭킹 TOP 10 (tool:pokemon#tab-rank) |

## 3. 제외·분리 내역

- is_test 제외: **0행**
- PII 마스킹·제외: **0행** — 원문은 출력하지 않음
- 1자 검색어 분리(트리아지 미포함): **0건**
- 중복 행 통합: **0행** · 잘못된 행 폐기: **0행**

## 4. 가드레일

- `auto_publish: false` · `status: draft` 강제 — 자동 공개·자동 병합 없음
- 읽기 전용 — `data/apps.json` · `data/guides/*.json` · `data/tool-pages.json` · missions.json · 118-A 초안 무수정
- PII — `scripts/search_pii_guard.pii_kinds` 검사(80자 절단 전) → 원문 전체를 `[PII:kind]` 로 치환하고 큐 제외

## 5. 한계

- 실제 라이브 0건 검색어 원문은 미수집 — 현재 결과는 data/drafts/118a-zero-result-aliases.json 의 합성 표본 top20 기반 시뮬레이션이다.
- 집계 입력의 unique_browsers 가 비면 zero_count 로 추정한다(unique_browsers_assumed=true 표시). 실측 집계에서는 실제 고유 브라우저 수를 넣는다.
- 커버리지 판정은 빌드 산출물 검색 색인이 아니라 data/apps.json·data/guides·data/tool-pages·missions 를 읽어 search.js 규칙을 근사한다. 빌드 후 실제 검색 결과와 1:1 동일함을 보장하지 않는다.
- 엔진은 어떤 문서도 자동 공개하지 않는다(status=draft 강제). 별칭 반영·FAQ 답변·가이드 본문은 공식 출처 확인과 사람 검토가 필요하다.
- 오타·동의어 판정은 결정적 문자열 규칙(편집 거리·동의어 목록)이라 문맥 의미를 판단하지 못한다. P2 이하 항목은 참고용으로만 본다.
