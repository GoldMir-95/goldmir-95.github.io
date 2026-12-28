> **190-A 통합 사본** — 189-A 산출물 `docs/189a-silver-palace-sheets-seed-notes.md` 와 같은 내용입니다(190차 지시서 통합 반영).

# 189-A — 실버 팰리스 초반 막힘 `missions` 시트 시드 20건 (TSV) 설명

> 산출물: `docs/189a-silver-palace-sheets-seed.tsv` · `docs/190a-silver-palace-sheets-seed.tsv` (동일 사본)
> 규격: `missions` **13열** = 공통 10열(`status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url`) + 확장 3열(`category, tip, likes`) — `nextjs-app/src/lib/sheets.ts#MISSIONS_COLUMNS` · `scripts/validate_missions_sheet.py#ALL_COLUMNS` 와 같은 순서.
> **운영 Google Sheets(`1LMmSqZqgjdQPjDAMnxrFzK9cBmh82xRG4gCbNybHGwk`)는 수정하지 않았습니다.** 아래 추가/갱신 표만 보고 운영자가 복붙·반영합니다.

## 1. 구성 요약

| 구분 | 건수 | 설명 |
|---|---|---|
| 전체 | **20** | 지시 범위 15~20건 충족 |
| `published` | **19** | 기존 출처 교차 확인분(기존 52행 14건 + 퍼즐가이드 verified 5건) |
| `draft` | **1** | `pocket-watch-mirror-calculator` — `puzzle-guides.json` 검증수준 `calculator_only`(게임 내 정답 미확인) |
| **추가(신규 slug)** | **6** | 퍼즐 코드 5건(published) + 회중시계 거울 계산기 1건(draft) |
| **갱신(기존 slug 보강)** | **3** | `lockbox-early-four` · `lockbox-south-church` · `lockbox-central-toroid` |
| 기존 52행과 동일(선별) | 11 | 프롤로그~2막 초반 막힘 11건을 그대로 선별(값 변경 0) |

- 기존 52행(운영 시트 `missions!A1:M53` · `missions.json` 52행)과 **slug 기준**: 신규 6건은 시트에 없음 → 그대로 이어 붙이면 중복 0. 보강 3건은 같은 slug 가 이미 있으므로 **행 교체(덮어쓰기)** 로 반영해야 중복 slug 가 생기지 않습니다. 동일 11건은 시트에 이미 같은 내용이 있으므로 반영 불필요(목록 확인용).
- 모든 `steps`·`aliases` 는 `validate_missions_sheet.encode_list` 규칙(줄바꿈 `\n` 실제 개행 · 별칭 `|`)으로 직렬화했고, 파일은 RFC 4180 인용부호 있는 TSV 입니다(기존 `docs/templates/150a-missions-sheet-10col.tsv` 와 같은 형식).

## 2. 신규 추가 6건 (기존 52행에 없는 slug)

| # | slug | status | 제목 | 코드 | 출처(대표) | verified_at |
|---|---|---|---|---|---|---|
| 1 | `corner-clinic-safe-0322` | published | 코너 클리닉 문양 금고 0322 | 0322 | tooltip.gg 등 6곳 | 2026-12-26 |
| 2 | `stopped-clock-safe-1030` | published | 중앙 토로이드 멈춘 벽시계 금고 1030 | 1030 | tooltip.gg 등 6곳 | 2026-12-26 |
| 3 | `mirror-ballroom-safe-3652` | published | 한여름 밤 무도회장 거울 글씨 금고 3652 | 3652 | tooltip.gg 등 6곳 | 2026-12-26 |
| 4 | `sewer-round-hall-safe-5438` | published | 중앙 토로이드 하수도 원형 홀 거울 글씨 금고 5438 | 5438 | silvernia.dev 등 5곳 | 2026-12-26 |
| 5 | `meadow-number-note-2026` | published | 메도우 수식 메모 금고 2026 — 104 ∞ 98 | 2026 | tooltip.gg 등 5곳 | 2026-12-26 |
| 6 | `pocket-watch-mirror-calculator` | **draft** | 회중시계 거울 반전 계산 | — (미확인) | NEXA 허브 `#tab-cipher` 내부 링크 1곳 | 2026-12-26 |

- 1~5 는 `data/game-data/silver-palace/puzzle-guides.json` 의 `verification: "verified"` 항목을 그대로 옮겼습니다(코드·위치·단서·단계·팁 모두 원문 근거).
- 6 은 `verification: "calculator_only"` — 계산 규칙(예: 거울 3:20 → 08:40)만 정리한 참고 항목으로, 게임 내 퍼즐 인스턴스 정답은 미확인이라 **`draft` 로 분리**했습니다(`sheets.ts` 는 `published` 만 외부 노출).

## 3. 갱신 3건 (기존 slug · 같은 행을 교체)

| slug | 바뀐 필드 | 갱신 내용 (근거) | verified_at |
|---|---|---|---|
| `lockbox-early-four` | next_action · steps 5→9 · aliases 25→30 · tip · verified_at | `number-note-2026` 상세(수식 예시 23 ∞ 7=3016 · 104 ∞ 98=2026, 한 자리 차는 0 패딩 없음)와 별칭 추가 | 2026-12-15 → **2026-12-26** |
| `lockbox-south-church` | next_action · steps 5→9 · aliases 25→30 · tip · verified_at | `corner-set-note-0322` 상세(Pattern-Sketched Note ↔ Corner-Set Note 4×4 표 · 동그라미 친 네 쌍만 · 고가 정원/옥상 표기 차이) | 2026-12-15 → **2026-12-26** |
| `lockbox-central-toroid` | next_action · steps 5→8 · aliases 25→27 · tip · verified_at | `stopped-clock-1030` 상세(10:30 그대로 읽기 · 거울 반전 미적용 · 자동 열림) | 2026-12-15 → **2026-12-26** |

- 세 갱신 모두 `puzzle-guides.json`(verified_at **2026-12-26**, 2곳 이상 출처 교차 확인)의 내용만 합쳤습니다. 새로운 수치·추측은 0건.

## 4. 기존 52행과 동일한 선별 11건 (값 변경 0)

`the-peak-airship` · `boss-vita-et-mors` · `assistant-red-rose` · `the-dead-scene` · `constabulary-safe` · `boss-rex` · `reputation-gate` · `boss-glutton` · `thought-experiment-basics` · `case-deduction-rules` · `lockpick-quality`

- 시트에 이미 같은 내용이 있으므로 **반영할 필요 없음**. 초반(프롤로그~2막 · Lv.1~20 흐름) 막힘 검색용으로 TSV 안에 함께 넣어 한 번에 복붙·검수할 수 있게 했습니다.
- 초반 범위 밖(예: `weekly-case-review` 위기 등급 2 · `thought-experiment-10` 레벨 25~80)은 제외했습니다.

## 5. 운영 시트 반영 방법 (권장)

1. 시트 백업(파일 → 사본 만들기) 후 진행.
2. **추가 6건**: `missions` 탭 마지막 행 아래에 TSV 의 해당 6행을 붙여넣기(또는 파일 가져오기).
3. **갱신 3건**: 기존 `lockbox-early-four` · `lockbox-south-church` · `lockbox-central-toroid` 행을 같은 slug 행으로 교체.
4. 반영 후 `nextjs-app/src/lib/sheets.ts` 의 `parseSheet` 규칙(13열 연속 헤더 · 중복 slug 0 · published 만 노출)으로 재검증.

## 6. 자동 검증 (`tests/189a/` · `tests/190a/`)

- 13열 헤더 순서 일치 · 데이터 20행 · 행마다 13열
- `slug` 패턴·중복 0 (기존 52행 slug 와도 중복 없음 확인 — 신규 6건)
- 필수 필드(`status, slug, title, next_action, location_or_requirement, steps, game_version, verified_at, category`) 비어 있지 않음 · `steps` 디코드 후 1개 이상 · `aliases` 중복 없음
- `status` ∈ {published, draft} · `draft` 1건(`pocket-watch-mirror-calculator`) · draft 는 tip 에 `calculator_only` 명시
- `verified_at` 실제 달력 날짜 · `game_version` 1.0 · `likes` 0 이상 정수
- `source_url` https 절대 URL · 허용 출처 호스트(공식·기존 52행 sources·puzzle-guides sources)만 사용 · 공백/추측 도메인 0
- PII 0건(`scripts/search_pii_guard.contains_pii`) · `191` 같은 내부 라벨 0
- `189a` TSV 와 `190a` TSV 바이트 동일
