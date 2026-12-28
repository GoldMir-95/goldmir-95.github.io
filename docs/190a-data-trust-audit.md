> **190-A 통합 사본** — 189-A 산출물 `docs/189a-data-trust-audit.md` 와 같은 내용입니다(190차 지시서 통합 반영).

# 189-A — 미확인·충돌 데이터 정직성 전수 감사 (2026-12-28 KST)

> 기준 `origin/source` `eac6b199` · 감사 시각 2026-12-28 KST · 범위: `data/tft/**` · `data/lol/**` · `data/game-data/silver-palace/**` · 참고(무수정) `data/games/arc-raiders/loadout-compare-v2.json`
> 원칙: 미확인 값은 `null` + `status: "unverified"`. 추측 수치·확정 승격 0건. 표에 적힌 수치는 모두 저장소 실측입니다.

## 0. 한 줄 결론

- **TFT**: 미확인 8건은 `data/tft/meta.json#audit.unverified` 에 문자열로만 있었고 구조화된 `status`/`verified_at`/`source_url` 메타가 없어 → `audit.trust_audit_189a`(아이템 6개 + 카운트)를 추가. 미확정 수치는 화면에서도 도구 팁("잠정"·"(배치 추정)")으로만 표시됨(가시 배지 아님, `site/**` 소유 이슈).
- **LoL**: `synergy-counter-meta.json`(슬롯 72칸 중 36 unverified · 상대조합 48칸 중 17 unverified)에 항목별 `verified_at`/`source_url` 이 없어 → `trust_audit_189a` 블록을 4개 파일에 추가(값 변경 0).
- **아크 레이더스**: 무기 수치 충돌 9건은 미병합 PR #308(v3)·170-A 문서에만 존재. 현재 `source` 의 `loadout-compare-v2.json` 은 허브 값과 26/26 일치하며 충돌 메타가 없음 → **값 수정 없이 9건 대조표만 기록**(이 파일은 189-A 수정 범위 밖).
- **실버 팰리스**: 퍼즐 6건 중 5 verified · 1 calculator_only, 시간대 단서 15칸 unverified, 성장 로드맵 7건 미확인 — 모두 상태 표기 유지.

---

## 1. TFT (`data/tft/meta.json` · patch 19.2 · checked 2026-12-26)

### 1.1 미확인·가정 8건 (`audit.unverified`)

| # | 항목 | 현재 값/표기 | 상태 | verified_at | 근거/source_url | 화면 위험 |
|---|---|---|---|---|---|---|
| 1 | `augment_patch` | `19.1` 유지(19.2 증강 등급 판정 출처 없음) | unverified | null | 공식 19.2 패치 노트 | 낮음 — `augment_patch_note` 가 19.1 기준임을 명시 |
| 2 | `star_source` | `default-2star` 68/88 · `opgg-3star` 17 · `hub-3star` 3 | assumption | null | OP.GG TFT 메타 트렌드 | 중간 — 2성이 추정인데 별 표시는 그대로 보임(툴팁·출처 없음) |
| 3 | `pos`/`pos_estimated` | 88칸 중 **79칸 `pos_estimated=true`** | unverified | null | OP.GG | 중간 — 4×7 보드에서 `title` 속성 "(배치 추정)"만 표시(모바일 툴팁 없음) |
| 4 | `items` | 허브 편집 목록 보존(OP.GG 상징 엠블럼 혼재) | editorial | null | OP.GG | 낮음 |
| 5 | `traits_meta.count` | `count=null` 2건(`qiyana` 일류 비트 · `viego` 안무가), `short_label` 이름 폴백 | unverified | null | OP.GG 조합 표기 | 낮음 |
| 6 | `qiyana` 덱 | OP.GG `무법자 키아나 리롤` 과 로스터 4/8 일치(jaccard 0.364) · confidence `low` · OP.GG 수치 잠정 적용 · `traits_meta.provisional=true` 5건 | provisional | null | OP.GG | **높음** — low 신뢰도 덱 수치가 다른 덱과 같은 표로 표시 |
| 7 | `qiyana` 시너지 `일류 비트` | count=null, short_label 이름 그대로 | unverified | null | OP.GG | 낮음 |
| 8 | `viego` 시너지 `안무가` | count=null, short_label 이름 그대로 | unverified | null | OP.GG | 낮음 |

- `audit.icon_urls` 120 URL 200 OK · `broken 0`(12-26 실측) — 링크는 정직.
- 189-A 가 `audit.trust_audit_189a` 에 위 8건의 구조화 메타(각 `status`·`verified_at: null`·`source_url`)와 카운트를 추가.

### 1.2 TFT 빌드업 미확인 — PR #305 (166-A · **OPEN 미병합**)

`source` 에는 빌드업 데이터가 없습니다(허브 `#tft-data` 덱 11종의 `early` 문구만 존재). 166-A PR #305(`feat/166a-tft-buildup-i18n-ops-digest`, head `90e69afc`)의 `data/tft/meta.json` 을 실측 대조:

| 구분 | 전체 | verified | **unverified** | 비고 |
|---|---|---|---|---|
| 4→5→6→7레벨 빌드업 (`decks[].buildup_levels`) | 44 (11덱×4) | 33 | **11** | kayle L5 · morde L5/L6/L7 · malzahar L4 · ahri L4/L5/L6/L7 · vayne L6/L7 (표본 200판 미만 레벨) |
| 회전초밥 재료 우선순위 (`carousel_priority`) | 11 | 2 (ashe·draven) | **9** | 허브 `itemOrder` 문구에 명시된 덱 2개만 verified, 나머지는 결정론적 유도 순서 |

→ PR #305 가 병합되면 이 11+9건은 화면에서 `status='unverified'` 로 분리 표시되어야 합니다. 2026-12-28 현재 source 미병합이라 노출 없음. `trust_audit_189a.unmerged_buildup_pr305` 에 기록.

---

## 2. LoL (`data/lol/**` · patch 26.24 · 2026-12-26 생성)

| 파일 | 상태 메타 | 실측 | 189-A 조치 |
|---|---|---|---|
| `solo-snapshot.json` (16.24.1 · checked 2026-12-26 · 챔피언 173 · 룬 17) | `official-public-data` · `note` 에 "승률·픽률·밴률은 공개 소스에 없어 포함하지 않음" | 승률/픽률/밴률 필드 **0건** | `trust_audit_189a` 추가(verified_at=2026-12-26 · source_url Data Dragon · excluded_fields) |
| `synergy-counter-meta.json` (normalized-draft · data_checked 2026-12-15 · generated 12-26) | 항목별 `status` 만 있고 `verified_at`·`source_url` 없음 | 슬롯 72칸: **verified 30 · derived 6 · unverified 36** / 상대조합 48칸: tank_heavy **19/5**, poke **12/12** / `opponent_comps` 2종 `partial` | 값 무변경 · `trust_audit_189a`(verified_at null · source_url `site/extra/lol/index.html#lol-data` · counts) |
| `daily-honey-champs.json` (normalized-draft · basis_date 2026-12-26) | today/alternates `status=verified` 10건 · ranking 24건은 `status` 없음 | today 5 · alternates 5 전부 verified · ranking 24건 status 없음 | `trust_audit_189a` 추가(실경기 승률·표본 아님 명시) |

- LoL 허브 `dataChecked.note` 와 `dataChecked.editorial`("NEXA 추천 · 패치 26.24 · 실경기 표본 없음") 이 이미 편집 추천임을 밝히고 있습니다.
- `synergy-counter-meta` 의 `slot.status="unverified"` 36칸(예: Ashe tank 빌드 없음)은 원본에 해당 분류 빌드가 없어 근거가 없다는 뜻 — "확정 수치"로 표시되면 안 되는 칸입니다. 189-A 는 값·라벨을 바꾸지 않고 메타데이터만 보강.
- 참고: `data_checked` 가 `2026-12-15`(허브 `dataChecked.date` 12-26 과 다름)로 남아 있는 것은 기존 상태이며, 이번 작업에서 값 변경하지 않았습니다(후속 재확인 필요).

---

## 3. 아크 레이더스 무기 수치 충돌 9건 (기록 · 값 수정 0)

- **현재 source**: `data/games/arc-raiders/loadout-compare-v2.json`(schema 2.0 · patch 2.11.0 · checked 2026-12-22 · `status: normalized-draft`)의 무기 26종은 허브 `#arc-data.weapons` 와 26/26 수치 일치. `unverified` 4건: `maps[].coordinates`(null) · `maps[].poi`(null) · `skills`(미보유) · `weapons[Dolabra].range`(null, `verified_reference_only`, 20/100m 참고).
- **충돌 9건 출처**: 미병합 PR #308(`feat/167a-subhub-pokemon-arc-gacha-ssot`)의 `weapons-loadouts-maps-v3.json` 교차검증(2026-12-27 위키 26쪽 대조) + 170-A 대조 리포트(`170-A`, PR #313 CLOSED · 문서만).
- 189-A 는 `data/games/**` 가 수정 범위 밖이라 **어느 값도 바꾸지 않았습니다.**

| # | 무기 | 필드 | 허브(NEXA) 값 | 위키(arcraiders.wiki) | 분류 | 처분 |
|---|---|---|---|---|---|---|
| 1 | Bettina | `range` | **51.3** | 52.3 | numeric_conflict | 허브 유지 · 1차 출처 확인 전 수정 금지 |
| 2 | Hairpin | `rpm` | **54** | 55 / 60 / 64 / 67 RPM | numeric_conflict | 허브 유지 |
| 3 | Venator | `rpm` | **228** | 225, 225, 275, 300 Rpm | numeric_conflict | 허브 유지 · `conditional`(16 = 8×2) |
| 4 | Torrente | `rpm` | **800** | 808 Rpm | numeric_conflict | 허브 유지 |
| 5 | Arpeggio | `rpm` | **284** | 18.3 (RPM 단위 없음) | unit_mismatch_candidate | 허브 유지 · 단위 확정 전 환산 금지 |
| 6 | Ferro | `rpm` | **20** | 6.6 (RPM 단위 없음) | unit_mismatch_candidate | 허브 유지 |
| 7 | Aphelion | `rpm` | **170** | 9 [1] (RPM 단위 없음) | unit_mismatch_candidate | 허브 유지 |
| 8 | Jupiter | `rpm` | **22** | 7.67 (RPM 단위 없음) | unit_mismatch_candidate | 허브 유지 |
| 9 | Equalizer | `rpm` | **600** | 33.33 (RPM 단위 없음) | unit_mismatch_candidate | 허브 유지 · `range 68.6` 위키 누락 |

- 상태 표기는 `verified_with_conflict` 9건 — "확인됨"으로 승격하지 않습니다.
- 후속(허브 수정 시): ① 게임 내 스탯 화면 등 1차 출처 확보 ② 위키 Fire Rate 의 단위·티어 의미 확정 ③ 그때만 `#arc-data.weapons[]` 1필드 수정 + v2/v3 JSON `crosscheck` 갱신. **추측 수정 금지.**

---

## 4. 실버 팰리스 (`data/game-data/silver-palace/**`) 미확인 항목

| 파일 | 미확인/제한 | 상태 | 비고 |
|---|---|---|---|
| `puzzle-guides.json` | 가이드 6건: verified 5 · **calculator_only 1**(`pocket-watch-mirror`, 게임 내 퍼즐 인스턴스 미확인) | 유지 | calculator_only 는 정답으로 안내 금지 — 189-A 시드 TSV 에서도 `draft` 로 분리 |
| `district-time-clues.json` | 5구역 × 3시간대 = 15칸 `status: unverified` · 게임 내 시각 조건은 `the-dead-scene` 17:00 1건만 verified | 유지 | 시간대 배정은 NEXA 상대 동선 표기(게임 내 제한 아님) 명시됨 |
| `growth-roadmap-1-30.json` | `unverified` 7건(경험치 곡선 · 레벨별 해금표 · 스테이지 활력 · 100스텝 결정 총량 · 활력 리필 가격 · 위기 등급 드롭표 · Lv31+ 범위 밖) | 유지 | 값 변경 없음 |
| `missions.json` | 52행 전부 `published`(verified_at 48×12-15 · 4×12-16) · 36행 코드 금고 중 일부는 "단서 메모 미확인, 번호만 공개"라고 본문에 명시 | 유지 | 정직 표기 확인됨 |

---

## 5. 이번 작업에서 추가한 메타데이터 (`trust_audit_189a`)

| 파일 | 추가 키 | 내용 |
|---|---|---|
| `data/tft/meta.json` | `audit.trust_audit_189a` | audited_at · items 6(각 status/verified_at/source_url) · counts(decks 11·units 88·pos_estimated 79·provisional 5·count_null 2·unverified_list 8) · unmerged_buildup_pr305(11/9) |
| `data/lol/synergy-counter-meta.json` | `trust_audit_189a` | status · verified_at null · source_url · counts(slots 30/36/6 · vs_comp 19/5·12/12) · items 3 |
| `data/lol/daily-honey-champs.json` | `trust_audit_189a` | status · verified_at null · counts(today 5 verified · alternates 5 verified · ranking 24 status 없음) |
| `data/lol/solo-snapshot.json` | `trust_audit_189a` | status `official-public-data` · verified_at 2026-12-26 · source_url Data Dragon · excluded_fields(승률/픽률/밴률) |

- **기존 값·라벨·개수 변경 0건.** 추가 키는 기존 소비자(`scripts/sync_tft_meta.py --check` OK · `scripts/game_data.py --check` OK · `check_build.py` 0오류·0경고)와 호환됨을 실측 확인.
- 화면(`site/**`)의 가시 배지 변경은 189-A 수정 금지 영역 — 위험 순위(qiyana low 신뢰도 덱 · 79/88 배치 추정 · 2성 추정 68)를 site 소유자에게 후속 제안으로 남깁니다.
