# 149-A — 패치 변동 델타 엔진(▲/▼/NEW) · LoL 카운터/빌드 · 실버 시간대/Lv.1~30 로드맵 · 아크 비교 v2

> 기준 `source`: **`7fa6f398cd7eceee0bdc5ee1da67885fb737236d`** (12-26 15:50 KST `PR #248~#251` 통합 배포본)
> 작업 브랜치: **`feat/149a-meta-deltas-and-reference-data`** (별도 워크트리 `/workspace/work/149a-data-wt`)
> 지시서: `NEXA AI 마스터 세부 실행 지시서` Phase 3 **149-A** (12-26 17:30 KST 갱신 보드 — 4대 대형 레퍼런스 심화 데이터)
> 범위: **신규 파일만 10개** — 기존 파일 수정 0 · `dist/**` 미커밋 · `site/**`·`data/apps.json`·`scripts/build.py`·`CHANGELOG.md`·`HANDOFF.md` 무수정 · **Draft PR 만 생성 · 병합·운영 배포 없음**

## 0. 요약 (5줄)

1. **패치 변동 델타 엔진** — `scripts/compute_meta_deltas.py` 가 TFT 덱 11종을 직전 스냅샷(`data/meta-snapshots/tft-2026-12-26T1320.json`, 커밋 `060659c` 의 기록된 `diff.stats_changes[].before` + `tier_before` 에서 복원)과 비교해 **▲3 ▼6 = 2** · `delta_place` · `delta_rank` · `trend` 를 산출하고 `data/generated/meta-deltas.json` 을 쓴다. 패치 식별자 변경은 없어 `hotfix_detected: false` · `meta_shift_detected: true` · `changed_items[]` 11건.
2. **LoL 증바람 24챔프 정규화** — `data/lol/synergy-counter-meta.json` 에 빌드 3종을 **AP/AD/탱 슬롯**(17/12/7 충족, 36칸은 `unverified`)으로, 상대 조합 **탱커 다수(19 verified / 5 unverified) · 포킹(12/12)** 대응 팁·아이템·카운터를 정규화. `data/lol/daily-honey-champs.json` 이 **오늘의 꿀챔** 상위 5명(브랜드·징크스·애쉬·미스 포츈·세라핀)을 점수와 함께 제공.
3. **실버 팰리스 5대 구역 시간대별 단서** — `data/game-data/silver-palace/district-time-clues.json`. 결정 수 상위 5구역을 **낮(긴 동선 2구역) / 황혼(보통 2구역) / 심야(짧게 마무리 1구역)** 으로 묶고 구역별 병목 임무(`missions.json` 52행과 slug 로 실제 연결)·확인 단서 16건을 실었다. 게임 내 시간대별 등장 단서는 확인 자료가 없어 **15칸 전부 `status: "unverified"`**, 확인된 유일한 시각 조건은 `the-dead-scene` 의 "17:00 이후".
4. **Lv.1~30 성장 로드맵** — `data/game-data/silver-palace/growth-roadmap-1-30.json`. 활력 우선순위 5단계(경험치 → 오운스 → 돌파·메서드 → 임플리먼트 4세트 → 에피파니), 재화 우선순위 4종, Lv.1~10 / 11~20 / 21~30 3구간 체크리스트, 명성 20 정신 돌파 I → 위기 등급 2. 미확인 6항목은 `unverified`.
5. **아크 레이더스 비교 v2** — `data/games/arc-raiders/loadout-compare-v2.json`. 무기 26종(허브와 같은 `dpsOf`/`magDmgOf` 식의 파생 지표)·로드아웃 6종·맵 7종의 **이미지 리소스 좌표**(`ARC_HUB_IMAGES.maps` 키·위키 파일 해시·480×270·디코드 바이트)를 실측하고, 맵 좌표(x·y)/POI 는 출처가 없어 `null` + `unverified`(128-A GAP-ARC-3 유지). Dolabra 이중 사거리만 128-A `verified_reference`(힙 20m·ADS 100m)를 `range_dual` 로 옮김.

---

## 1. 산출물 목록 (전부 신규 파일)

| 경로 | 크기 | 내용 |
|---|---|---|
| `scripts/compute_meta_deltas.py` | — | 패치 변동 델타 엔진 (`--write` · `--check` · `--json` · `--as-of`) |
| `data/generated/meta-deltas.json` | 42KB | 델타 결과·핫픽스/패치 변경 감지 요약·배너·기준선 상태 |
| `data/meta-snapshots/tft-2026-12-26T1320.json` | 3.4KB | 직전 TFT 스냅샷 (060659c 기록 기반 · provenance 포함) |
| `data/lol/synergy-counter-meta.json` | 130KB | 증바람 24챔프 AP/AD/탱 빌드 슬롯 · 상대 조합 대응 · 카운터 · 패치 배지 |
| `data/lol/daily-honey-champs.json` | 14KB | 오늘의 꿀챔 상위 5명 + 대기 5명 + 24명 편집 랭킹 |
| `data/game-data/silver-palace/district-time-clues.json` | 30KB | 5대 구역 × 낮/황혼/심야 시간대·병목 임무·구역 단서 |
| `data/game-data/silver-palace/growth-roadmap-1-30.json` | 23KB | Lv.1~30 활력/재화 순서·3구간 로드맵·미확인 목록 |
| `data/games/arc-raiders/loadout-compare-v2.json` | 72KB | 무기 26 비교 메타 · 로드아웃 6 · 맵 7 리소스 좌표 v2 |
| `tests/149a_meta/test_149a_meta_deltas.py` | — | pytest 52건 (엔진·정규화 5종·문서·위생) |
| `docs/149a-meta-deltas-and-reference-data.md` | — | 이 문서 |

### 1.1 병렬 작업·열린 PR 과 교집합 0

- 기존 파일을 **한 줄도 수정하지 않았습니다**(`git status` = 신규 `??` 10개뿐). 따라서 `147/148-A`(`scripts/build.py`·`data/apps.json`·`auth-adapter.ts`·`/api/reports`·`/api/tips`), `150/151-A`(`nextjs-app/supabase/**`·`scripts/check_seo_indexing.py`), `152-A`(`overlay-app/desktop/**`) 와 파일 교집합이 없습니다.
- 이전 147~150차 보드의 149-A 로 이미 열린 Draft PR #271(`feat/149a-nextjs-app-backend-core`, `nextjs-app/**`·`docs/149a-nextjs-app-backend.md`·`tests/149a/`) 과도 경로가 겹치지 않습니다 — 이 작업은 17:30 갱신 보드의 Phase 3 149-A(데이터 심화)로 새 브랜치·새 폴더(`tests/149a_meta/`, `data/lol/`, `data/meta-snapshots/`, `data/generated/`, `data/games/arc-raiders/`)를 씁니다.
- `data/game-data/silver-palace/` 새 JSON 2종은 `meta.json` 의 `sections` 에 넣지 않아 `scripts/game_data.py` 번들(빌드 산출물)을 바꾸지 않습니다 → `dist/assets/data/game-data/silver-palace.{js,json}` 는 그대로입니다.
- `site/extra/lol/index.html` · `site/extra/arc-raiders/index.html` · `site/extra/silver-palace/index.html` · `data/tft/meta.json` · `data/game-data/silver-palace/missions.json` 는 **읽기만** 했습니다.

---

## 2. 패치 변동 델타 엔진 (`scripts/compute_meta_deltas.py`)

### 2.1 입력

- `data/tft/meta.json` — TFT 덱 11종 (`patch_version 19.2` · `opgg.patch_label 19.2b` · `ddragon_version 16.24.1` · `updated_at 2026-12-26T15:08:02+09:00`) → `decks[].stats.avg_place · top4_rate · win_rate · pick_rate · games` · `tier`.
- `site/extra/lol/index.html` `<script id="lol-data">` — 증바람 챔피언 24명 (`tier` · `bestAug` · `augScores`) · `dataChecked.patch 26.24` · `version 16.24.1` · `dataChecked.date 2026-12-15`.
- `data/meta-snapshots/tft-*.json` — 직전 스냅샷이 있을 때만 비교.
- `data/meta-snapshots/lol-*.json` — **현재 없음** (아래 2.3).

### 2.2 직전 TFT 스냅샷 복원 — `data/meta-snapshots/tft-2026-12-26T1320.json`

- 12-26 13:20 KST 동기화 커밋 **`060659c`** 의 `data/tft/meta.json` 이 `diff.stats_changes[]` 에 직전 값(`before`)과 그 시점 `decks[].tier_before` 를 기록해 두었습니다. 그 기록을 **그대로** 옮겨 "13:20 동기화 직전 상태" 스냅샷을 만들었습니다 (지어낸 값 0).
- 기록이 없는 `win_rate` · `games` 이전 값은 `null` (추정하지 않음).
- 15:08 동기화(`7fa6f39`)는 통계 변동이 없었으므로, 이 스냅샷이 현재 `data/tft/meta.json` 의 직전 비교 기준입니다.
- `provenance.kind = "reconstructed-from-recorded-diff"` · `source_commit = "060659c"` · `fields` · `note` 를 파일에 함께 남겼습니다.

### 2.3 정직 규칙 (추측·날조 금지)

| 항목 | 규칙 |
|---|---|
| `delta_place` | 현재 평균 등수 − 직전 평균 등수 (**음수 = 개선**, 등수 숫자가 작아짐) |
| `delta_rank` | 직전 순위 − 현재 순위 (**양수 = 순위 상승**) |
| TFT 순위 | 평균 등수 오름차순 → `top4_rate` 내림차순 → `id` 오름차순 |
| LoL 순위 | 편집 티어(S+=3 · S=2 · A=1) → 대표 증강 점수 내림차순 → `#lol-data` 원본 순서 (실경기 순위 아님 · `/lol/` 안내 "편집 티어 점수" 그대로) |
| `trend` | 직전 스냅샷 없음 → `"new"`. TFT: `delta_place` ±0.01 이상이면 그 방향, 아니면 `delta_rank` → `delta_tier` 순. LoL: `delta_rank` → `delta_tier` 순(평균 등수 통계 없음) |
| `hotfix_detected` | 패치 식별자(`patch_version` · `patch_label` · `ddragon_version` · LoL `patch`)가 직전 스냅샷과 **다를 때만** true |
| `meta_shift_detected` | 통계·티어·순위가 달라 `changed_items` 가 1건 이상일 때 true |
| LoL 평균 등수 | `#lol-data` 에 없다 → `avg_place: null` · `delta_place: null` (파생 순위 `derived_rank` 만) |
| LoL 직전 스냅샷 | 저장소 git 이력 전체(13개 리비전)에서 26.24 데이터가 동일 → 비교 가능한 직전 스냅샷 없음 → **24명 전부 `trend: "new"` · `baseline_required: true`** |

### 2.4 결과 — TFT 덱 11종 (직전 13:20 → 현재 15:08)

| 덱 | 평균 등수 | delta_place | 순위 | delta_rank | 티어 | trend |
|---|---|---|---|---|---|---|
| ashe | 4.14 → 4.17 | +0.03 (▼) | 1 → 1 | 0 | S → S | **down** |
| jhin | 4.25 → 4.29 | +0.04 (▼) | 3 → 5 | −2 | S → S | **down** |
| kayle | 4.25 → 4.29 | +0.04 (▼) | 2 → 4 | −2 | S → S | **down** |
| qiyana | 4.27 → 4.22 | −0.05 (▲) | 4 → 2 | +2 | S → S | **up** |
| morde | 4.28 → 4.35 | +0.07 (▼) | 5 → 7 | −2 | **S → A** | **down** |
| draven | 4.30 → 4.26 | −0.04 (▲) | 6 → 3 | +3 | **A → S** | **up** |
| jax | 4.35 → 4.35 | 0.00 | 8 → 8 | 0 | A → A | same |
| viego | 4.35 → 4.34 | −0.01 (▲) | 7 → 6 | +1 | A → A | **up** |
| malzahar | 4.37 → 4.37 | 0.00 | 9 → 9 | 0 | A → A | same |
| ahri | 4.40 → 4.76 | +0.36 (▼) | 10 → 11 | −1 | A → A | **down** |
| vayne | 4.41 → 4.47 | +0.06 (▼) | 11 → 10 | +1 | A → A | **down** |

- 합계: **▲3(qiyana·draven·viego) ▼6 = 2(jax·malzahar)**. `changed_items` 11건(픽률만 바뀐 jax·malzahar 는 trend `same` 이지만 `changed_fields: ["top4_rate"/"pick_rate"]` 로 변경 감지에 포함 — 배너 `기타 변동 2`).
- 티어 스왑 2건: **펜타킬 모데카이저 패스트 8 S→A**, **일류 비트 드레이븐 리롤 A→S**.
- 패치 식별자(19.2 / 19.2b / 16.24.1)는 유지 → `hotfix_detected: false`, `patch_changes: []`.
- LoL 증바람 24명: 전부 `trend: "new"` · `baseline_required: true` · `avg_place: null` · `delta_place: null`, `derived_rank` 1위 **Brand(399)** · 2위 Jinx(398) · 3위 Ashe(396) · 4위 MissFortune(396) · 5위 Seraphine(395). 점수는 `tier_score×100 + augScores[bestAug]`.

### 2.5 `data/generated/meta-deltas.json` 필드

```
schema_version · generated_at · generator · sources · rules
hotfix_detected (false) · meta_shift_detected (true) · patch_changes ([])
changed_items[]  — game/type/id/name/trend/delta_place/delta_rank/tier_before/tier_after/
                   rank_before/rank_after/avg_place_before/avg_place_after/changed_fields/summary
banner          — show(true) · kind("meta_shift") · headline · subline · changed_count(11) ·
                   up(3) · down(6) · new(0) · as_of · baseline_as_of
baseline_status — tft{previous_available:true, previous_as_of, previous_source, previous_provenance, snapshot_files}
                   lol{previous_available:false, baseline_required:true, reason, snapshot_files:[]}
games.tft       — patch_version/patch_label/ddragon_version/meta_checked/as_of/previous_as_of/
                   baseline_required(false)/patch_changes/trend_counts/items[11]
games.lol       — patch/ddragon_version/as_of/baseline_required(true)/trend_counts/items[24]
```

CLI:

```bash
python3 scripts/compute_meta_deltas.py            # 요약 출력
python3 scripts/compute_meta_deltas.py --write    # data/generated/meta-deltas.json 저장
python3 scripts/compute_meta_deltas.py --check    # 저장본 == 재계산 결과 (generated_at 제외)
python3 scripts/compute_meta_deltas.py --json     # 요약 JSON 한 줄
```

---

## 3. LoL 증바람 카운터 · 상황별(AP/AD/탱) 빌드 정규화 — `data/lol/synergy-counter-meta.json`

### 3.1 구조

- `slot_defs`: `ap`(AP) · `ad`(AD) · `tank`(탱).
- `champions[24]` — `#lol-data` 와 같은 순서. 각 항목:
  - `builds`: 원본 `base` · `jewel` · `haste` 3종을 라벨·아이템(이름+img URL)까지 **원문 그대로** 옮기고 `class`(`ap|ad|tank|util|hybrid`) · `class_basis` 를 붙임.
  - `slots`: `ap`/`ad`/`tank` 각각 `{build_key, status, mixed}`. 같은 `class` 빌드를 `base → jewel → haste` 순으로 연결, 없으면 하이브리드 빌드를 `status:"derived"`·`mixed:true` 로 연결, 그것도 없으면 `build_key:null` · `status:"unverified"` + 설명.
  - `vs_comp.tank_heavy` — `situational` 의 **"상대 탱커가 많을 때"**(AD) 또는 **"마법 저항이 높을 때"**(AP) 항목을 원문 그대로(`when`·`item`). 해당 상황 데이터가 없으면 `status:"unverified"`.
  - `vs_comp.poke` — `counters.hard ∩ 포킹 조합원` (원문 `why` 유지) + `situational` 의 **"주문 보호막이 필요할 때" · "마법 폭딜이 셀 때"** 아이템. 없으면 `status:"unverified"`.
  - `counters.hard / easy` — `#lol-data` 카운터 id·why 에 이름을 붙여 원문 그대로.
  - `patch_badge` — `data/generated/meta-deltas.json` 의 LoL 항목(`trend:"new"` · `delta_place:null` · `derived_rank` · `baseline_required:true` · `patch:"26.24"`).
- `opponent_comps`:
  - `tank_heavy` — 정의: 24명 풀 중 `role=탱커` 3명(말파이트·문도 박사·아무무). `general_tip`: 증강 가이드 원문 **"상대에 큰 탱커가 둘 이상이면 거인 학살자"** (`data/guides/lol-aram-mayhem-augment-guide.json` → `how-to-choose` 3단계).
  - `poke` — 정의(편집 규칙): 빌드 라벨에 "포킹" 이 있는 6명(Ashe · Caitlyn · Jayce · Seraphine · Varus · Ziggs). `general_tip`: `/lol/` "추천 빌드 방향 · 포킹형" 원문.

### 3.2 빌드 분류 규칙 (편집 분류)

1. **라벨 키워드 우선** — `AP` → ap, `탱`/`방어` → tank, `유틸`/`힐러` → util, `하이브리드`/`온힛` → hybrid, `치명`/`방관`/`공격 속도` → ad (`class_basis: "label-keyword:…"`).
2. 라벨에 방향이 없으면 **아이템 구성 다수결** (`class_basis: "item-class-majority:…"`). 아이템→계열 표는 이 정규화를 위한 편집 분류(공격력·치명타=AD, 주문력=AP, 방어·체력=탱, 힐·보호막 서포터=유틸, 구인수=하이브리드).
- 실경기 승률·표본 수치는 원본에 없어 넣지 않았습니다. `editorial: true`.

### 3.3 집계

- 슬롯 충족: **AP 17 · AD 12 · 탱 7** / 72칸 중 36칸 (없는 36칸은 `unverified`; 예: Ashe 탱 없음 · Ahri AD/탱 없음).
- 하이브리드 연결(`derived` · `mixed:true`): Kaisa AD=base(하이브리드), Varus AP=haste(온힛) 등.
- `vs_comp.tank_heavy`: **19 verified / 5 unverified** (`status: "partial"`).
- `vs_comp.poke`: **12 verified / 12 unverified** (`status: "partial"`).
- 대표 예시: Ashe → AP `가속/지옥의 전도체 · 무한 W`(haste), AD `기본 정석 · 공격 속도/치명타`(base), 탱 없음. Malphite → 탱 base · AP jewel(`AP 핵궁`). Sona → base(유틸 힐러)는 슬롯 제외, AP=jewel(`딜소나`).

---

## 4. 오늘의 꿀챔 — `data/lol/daily-honey-champs.json`

- 선택 규칙: `score = tier_score(S+3·S2·A1) × 100 + augScores[bestAug]` 내림차순 상위 5명.
- `basis_date: "2026-12-26"` · `data_checked: "2026-12-15"` · `patch: "26.24"` · `editorial: true`.
- **오늘의 꿀챔**: ① 브랜드 399 (마법 미사일 99) ② 징크스 398 (양손잡이 98) ③ 애쉬 396 (보석 건틀릿 96) ④ 미스 포츈 396 (보석 건틀릿 96) ⑤ 세라핀 395 (지옥의 전도체 95) — 전원 S+.
- `alternates` 6~10위: 루시안 · 베이가 · 럭스 · 소나 · 카서스. `ranking` 에 24명 전체.
- 각 항목 `why` = `#lol-data` `augWhy[bestAug]` 원문, `mayhem_tip`, `build_labels`.
- 날짜별 자동 회전 없음 — 기준일 고정(패치·데이터 갱신 시 재계산). 실경기 승률·표본 아님을 `note` 에 명시.

---

## 5. 실버 팰리스 5대 구역 시간대별 단서 — `data/game-data/silver-palace/district-time-clues.json`

### 5.1 5대 구역 (결정 수 상위 5, `missions.json#silvernia-district-index` `steps[0]` = 허브 전술 맵 `spTacticalZones()` 와 같은 규칙)

| 순위 | 구역 | 시간대(편집 대응) | 동선 버킷 | 결정 | 상자 | 퍼즐 | 전투 | 유실물 | 병목 임무 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 센트럴 토로이드 | ☀️ 낮 | 긴 동선 | 600 | 44 | 20 | 7 | 15 | `lockbox-central-toroid` (1004·1476·5280·1030) |
| 2 | 퍼스트 크라운 | ☀️ 낮 | 긴 동선 | 570 | 46 | 13 | 9 | 10 | `lockbox-first-crown-riverside` (0009) |
| 3 | 펠릭스 | 🌇 황혼 | 보통 | 560 | 38 | 15 | 9 | 15 | `lockbox-early-four` (3842) |
| 4 | 노스 처치 쿼터 | 🌇 황혼 | 보통 | 545 | 43 | 16 | 8 | 18 | `lockbox-north-church` (1748·2513·3748·4726) |
| 5 | 메도우 | 🌙 심야 | 짧게 마무리 | 545 | 38 | 13 | 6 | 11 | `lockbox-early-four` (2026·4869) |

- 수치는 `data/guides/silver-palace-district-exploration-guide.json` 구역 표(2026-12-14 지도 집계)와 `silvernia-district-index` 가 **정확히 일치**(테스트로 대조).
- 시간대 합계: 낮 1,170개 · 황혼 1,105개 · 심야 545개.

### 5.2 시간대 배정의 근거와 한계 (정직 표기)

- 허브 `site/extra/silver-palace/index.html` `.card-note` 원문: **"시간대 구분은 결정 수 순위의 상대 동선 기준이며 게임 내 시간 제한이 아닙니다."** → 그 3버킷(긴 동선 0~1 / 보통 2~3 / 짧게 마무리 4)을 낮/황혼/심야에 대응시킨 **편집 표기**(`time_assignment.basis: "relative-route-order"`, `in_game_time_limit: false`).
- **게임 내 낮/황혼/심야에만 등장하는 단서는 공개 자료·저장소에서 확인되지 않았습니다** → 5구역 × 3시간대 = **15칸 전부 `times.*.status: "unverified"` · `in_game_clue: null`**.
- 저장소에서 확인된 유일한 게임 내 시각 조건: `missions.json#the-dead-scene` — **"Act II Scene I · 실베르니아 어두운 골목 · 17:00 이후"** → `time_condition_missions[0]` (`condition: "17:00 이후"`, `status: "verified"`, `time_slot_hint: "dusk"`, `district: null` — 5대 구역 밖).
- `district_clues` 16건은 시간대와 무관한 **상시 확인 단서**입니다(예: 호화 상자 최다 2구역 각 3개, 노스 처치 유실물 18개 최다, 폐허 복원 퍼즐 노스·사우스 처치 몰림, 금고 코드, 상자·퍼즐 수). 각 항목에 `source` 있음.
- `shared_missions` 8종(`safe-code-index`·`silvernia-district-index`·`chest-types`·`puzzle-types`·`hidden-rewards`·`exploration-daily-route`·`silvernia-movement`·`lockpick-quality`)은 52행 중 `published` 행을 그대로 연결.
- `summary`: districts 5 · time_slots 3 · verified_district_clues 16 · unverified_time_cells 15 · verified_time_condition_missions 1.

---

## 6. 실버 팰리스 Lv.1~30 성장 로드맵 — `data/game-data/silver-palace/growth-roadmap-1-30.json`

- 범위: Lv.1~30 = **위기 등급 1 구간의 레벨 상한 30** (명성 20 정신 돌파 I → 위기 등급 2 → 레벨 상한 40).
- `facts` — `facts.json` 확정값 그대로: 활력 상한 240 · 6분당 1 회복 · 자유 시간 300 · 게이트 8종(보스 4) · 뽑기 160 · 천장 초보 50/상시 80/한정 100/모티브 80 · 시작 뽑기 4성 알프 1명 확정 · 일일 초기화 05:00 KST · 주간 월요일 05:00 KST · 게이트 30 활력 · 사건 회고 60 활력 × 주 3회.
- `vitality_priority` (5단계, 전부 `verified` + 출처):
  1. 캐릭터 경험치 — 전투 훈련 30 (캐릭터 20레벨 전)
  2. 오운스 — 자금 모으기 30 (오운스 바닥날 때)
  3. 주력 4인 돌파·메서드 재료 — 잠재 탐색·메서드 수행 30 (20→30은 재료 1개 · 잠재 돌파 Lv.2 뒤 메서드)
  4. 임플리먼트 4세트 — 정비 게이트 30 (위기 등급 2 이후, 가장 높은 등급에서)
  5. 에피파니 — 후반 (초반은 단계 계획이 주는 것 이상 투자하지 않기)
- `vitality_rules` 5 · `daily_100_steps`(접속 20 + 활력 150 소모 60 + 궁극기 3회 20 = 100, 대체 힐버트 호텔 80 + 접속 20).
- `currency_priority` 4종: 오운스(캐릭터·모티브 레벨 → 임플리먼트 4피스 강화 200,000 → 메서드 9→10 → 에피파니) · 리액터 결정(뽑기 160 → 활력 리필 1~2회 60 결정) · 메서드 재료 · 잉크.
- `milestones` 4: Lv.20(잠재 탐색·메서드) · Lv.30(위기 등급 1 상한) · 명성 20(정신 돌파 I → 위기 등급 2 → 레벨 상한 40 · 게이트 8종 · 사건 회고) · 스토리 2막 2장 이후 사고 실험(적 레벨 25~80).
- `phases` 3 (편집 구간 · `segmentation: "editorial"`):
  - **Lv.1~10** (1일차) — 스토리 1막 2절까지 뽑기 해금 · 14일 출석 · 단계 계획 8단계 · 초보자 공연 50회 · 도시 재산. 체크리스트의 쿠폰 `SILVERPALACE1214`(리액터 결정 1,600 · 마감 2026-12-22 00:59 KST)는 기준일 12-26 현재 지난 상태라 **`status: "expired"`** 로 표기.
  - **Lv.11~20** (2~3일차) — 20레벨 → 잠재 탐색·메서드 개방 · 주력 4인 확정 · 무료 캐릭터 편성 · 오운스 전환.
  - **Lv.21~30** (4~7일차) — 잠재 돌파(20→30은 1개) · 잠재 돌파 Lv.2 → 메서드 · 명성 20 → 정신 돌파 I(글러튼) → 위기 등급 2 · 게이트 30 활력 · 사건 회고 60×3 · Lv.25~30 사고 실험 1~4번 방.
- `unverified` 6항목(레벨별 경험치 곡선 · 레벨별 해금 표 · 스테이지별 활력 소모(출시 전 테스트 빌드) · 100스텝 결정 총량 50~140 · 활력 리필 가격 상승 횟수 · 위기 등급↔장비 드롭 레벨 대응표) + `lv31_plus` (`out_of_scope`).

---

## 7. 아크 레이더스 로드아웃 비교 v2 — `data/games/arc-raiders/loadout-compare-v2.json`

### 7.1 무기 26종

- `#arc-data weapons` 26종을 순서·원문(`dmg_raw`·`rpm_raw`·`mode`·`note`·`one`·`slots`) 그대로 옮기고 숫자 필드(`dmg`·`rpm`·`mag`·`head`·`range`)와 등급 점수(`pvp_score`·`pve_score`: S4·A3·B2·C1·✗0), 탄약 프로필(`AMMO` 표: 라벨·관통·방어구 효과 `armor`·1발 무게·스택)을 붙임.
- `derived` — 허브 `dpsOf()` 와 같은 식: `cycle_dps = dmg×rpm/60`, `mag_damage = dmg×mag`, `head_cycle_dps = head×rpm/60` (허브와 동일하게 소수 1자리 반올림).
- `conditional: true` 5종 — 괄호 조건부 수치가 섞인 무기: **Dolabra, Venator, Bantam, Rascal, Hullcracker**. 허브 비교 규칙(`cmpWinner` ③)처럼 조건부 무기는 단순 우열 판정에서 주의.
- Dolabra: `range: null` 유지 + `range_dual {hip:20, ads:100, unit:"m", source_url:"https://arcraiders.wiki/wiki/Dolabra", verified_at:"2026-12-26"}` (128-A 스키마 `GAP-ARC-1.verified_reference` 그대로) · `ads_rpm: 37` · Bantam `ads_rpm: 85`.
- `compare.leaderboards` (전부 파생): `pve_s` 5종(Bettina·Anvil·Jupiter·Hullcracker·Equalizer) · `pvp_s` 6종 · `armor_strongest` 10종 · `armor_weak` 8종 · `top_cycle_dps`(1위 Torrente 106.7) · `top_mag_damage`(1위 Hullcracker 500.0) · `top_range`(1위 Osprey 80.3) · `top_mag`(1위 Torrente 60).

### 7.2 로드아웃 6종

- `#guide-loadouts` `load-card` 6장 + 인라인 `PRESETS`(5) · `applyBeginner()`(1) 을 합쳐 정규화: **beginner(첫 판 · 초보) · free(무자본) · solo(솔로) · farming(파밍) · pvp(PvP) · arc(ARC 사냥)**.
- 각 항목: `augment`(AUGS 10종 중 id 매칭) · `shield`(SHIELDS 3종) · `primary`/`secondary`(무기 26종 매칭, 등급·탄약 포함) · `ammo_stack` · `derived_ammo_weight`(스택×1발 무게: beginner 6.0 · pvp 4.0 · solo 3.0 · farming 3.0 · arc 2.4 · free 1.7) · `quick_use`(QUICK 10종 부분집합) · `map` · `why`(카드 원문) · `card_lines`.
- 방패 호환(AUGS `shields`)도 테스트로 대조(예: pvp Combat Mk.2 + Heavy Shield ✓).

### 7.3 맵 7종 · 리소스 좌표 v2

- `#arc-data maps` 7종의 `n·ko·rounds(해금 판수)·dur·img·alt·tip·file` 을 그대로 옮기고, **이미지 리소스 실측값**을 `image_resource` 에 기록:
  - `key`(허브 `hubImg()` 규칙 = 소문자·공백→`_`) · `present: true` · `format: webp` · `encoding: data-uri` · `width: 480` · `height: 270`(허브 `<img width="480" height="270">`) · `decoded_bytes`(실측: Dam 25,284 · Buried 16,156 · Spaceport 18,942 · Blue Gate 13,122 · Riven 6,442 · Stella 18,020 · Pendola 11,488) · `source: site/static/js/arc-hub-images.js#ARC_HUB_IMAGES.maps.<key>`.
  - `wiki_file`(`Blue_Gate.png` 등) · `wiki_file_page`(arcraiders.wiki/wiki/File:…) · `img_hash`(`#arc-data maps[].img` 예: `a/a6`).
  - `landmark_mark`: 허브 `mapMark()` 의 색·SVG 경로.
- **맵 좌표 `coordinates` · `poi` 는 `null` · `coordinates_status/poi_status: "unverified"`** — 128-A `GAP-ARC-3` 유지(출처 없는 좌표·POI 는 넣지 않음). `coordinates_spec` 에 v2 정의(`crs:"normalized-0-1"` · x 서→동 · y 북→남 · 대상 480×270 이미지)만 적어 두었습니다.
- `unverified` 4항목: `maps[].coordinates` · `maps[].poi` · `skills`(128-A GAP-ARC-2) · `weapons[Dolabra].range`(위키 확인값만 `range_dual` 로).

---

## 8. 검증 결과

| 항목 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ rc 0 (빌드 후 `dist/**` 원복) |
| `python3 scripts/check_build.py` | ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0** |
| `python3 tests/run_js_tests.py` | ✅ rc 0 |
| `python3 scripts/compute_meta_deltas.py --check` | ✅ OK (저장본 == 재계산 결과) |
| `python3 -m pytest tests/149a_meta/ -v` | ✅ **52 passed** |
| 변경 파일 | 신규 10개 (기존 파일 수정 0 · `dist/**` 미커밋) |
| 병합·운영 배포 | ❌ 없음 — Draft PR 만 생성 |

테스트(`tests/149a_meta/test_149a_meta_deltas.py`)가 원본과 **교차 검증**하는 것: TFT 11덱의 현재 값 ↔ `data/tft/meta.json` · 직전 값 ↔ 스냅샷 · `delta_place`/`delta_rank` 계산식 · 순위 정렬식 · `changed_items`/티어 스왑 · LoL 24명 `trend:"new"`/`baseline_required`/`derived_rank` · 빌드 3종 라벨·아이템·img ↔ `#lol-data` · 슬롯 class 일치 · `vs_comp` 아이템이 원본 `situational` 에 실재 · 카운터 why 일치 · `general_tip` 이 가이드/허브 원문 포함 · 꿀챔 점수식·상위 5 · 5대 구역 수치 ↔ 가이드 표 ↔ `silvernia-district-index` · 병목 임무가 `missions.json` 52행의 `published` 행과 일치 · 시간대 15칸 전부 `unverified` · `17:00 이후` 원문 · 로드맵 facts ↔ `facts.json` · 3구간 연속 · 임무 slug 실재 · 아크 무기 raw↔`#arc-data` · DPS 식 · `AMMO` 상수 · 로드아웃 ↔ PRESETS/카드 · 맵 리소스 ↔ `ARC_HUB_IMAGES` 디코드 바이트 · 좌표 `null`+`unverified` · `113a` 가 세는 supabase/postgres 참조 수를 늘리지 않음.

---

## 9. 149-B 인계 (뮤즈 UI 가 읽을 필드)

- **TFT 상단 핫픽스/패치 변경 탐지 배너** → `data/generated/meta-deltas.json#banner` (`show` · `kind` · `headline` · `subline` · `changed_count`). `banner.show === false` 면 렌더하지 않음. `kind` 는 `"hotfix"` | `"meta_shift"` | `"none"`.
- **덱 행 ▲/▼/NEW 배지** → `games.tft.items[].trend` (`up`→▲, `down`→▼, `new`→NEW, `same`→없음) · `delta_place`(음수=개선) · `delta_rank` · `summary`.
- **LoL 오늘의 꿀챔 1줄 스트립** → `data/lol/daily-honey-champs.json#today[]` (`id` · `name` · `role` · `tier` · `best_augment` · `best_augment_score` · `score` · `why`).
- **상황별(AP/AD/탱) 빌드 1클릭 전환** → `data/lol/synergy-counter-meta.json#champions[].slots.{ap,ad,tank}` (`build_key` → `builds[build_key].{label,items}`). `status:"unverified"`/`build_key:null` 이면 그 탭은 비활성 + `note` 표시.
- **카운터/상대 조합 팁 아코디언** → `champions[].vs_comp.tank_heavy|poke` (`status` · `tip` · `items`) + `opponent_comps.*.general_tip`.
- **LoL 챔피언 패치 변동 배지** → `champions[].patch_badge` (현재 전원 `trend:"new"` · `baseline_required:true` → 배지 대신 "기준선 없음" 처리 권장).
- **실버 5대 구역 시간대 필터** → `data/game-data/silver-palace/district-time-clues.json#time_slots[]`(id `day|dusk|night` · icon · districts) · `districts[].{id,name,time_slot,bottleneck_missions,district_clues,times}`. `times.*.status:"unverified"` 칸은 "시간대 전용 단서는 아직 확인되지 않음" 안내로 표시(가짜 단서 금지).
- **Lv.1~30 성장 로드맵 체크리스트 탭** → `growth-roadmap-1-30.json#phases[]`(`level_range` · `checklist[]` · `goals[]` · `vitality_plan[]`) · `vitality_priority[]` · `currency_priority[]`.
- **아크 무기 2종 스탯 비교기 · 로드아웃 공유** → `loadout-compare-v2.json#weapons[]`(원시 수치 + `derived` + `conditional` 주의 플래그) · `loadouts[]`(6종 · `quick_use` · `map` · `ammo_stack` · `derived_ammo_weight`) · `compare.leaderboards`.

## 10. 남은 일 · 참고

- LoL 증바람은 비교 가능한 직전 스냅샷이 없어 24명 전부 `trend:"new"` 입니다. 다음 패치(27.1, KST 2027-01-07 예정) 때 `#lol-data` 가 갱신되면 그 시점 스냅샷을 `data/meta-snapshots/lol-<날짜>.json` 으로 남겨야 델타 비교가 시작됩니다(현재 저장소에 이전 LoL 스냅샷이 없음).
- TFT 직전 스냅샷은 `060659c` 의 기록된 diff 에서 복원한 것이라 `win_rate`·`games` 이전 값이 `null` 입니다 — 추정하지 않았습니다.
- `data/game-data/silver-palace/` 새 JSON 2종은 `meta.json#sections` 에 넣지 않았습니다(기존 번들·빌드 산출물 무수정).
- 이 작업은 **Draft PR 만 생성**하며 `source`/`main` 병합과 운영 배포는 하지 않았습니다.
