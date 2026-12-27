# 170-A — PR #308 아크 레이더스 무기 수치 충돌 9건 대조 리포트

> **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` · **대조 대상**: PR #308(`feat/167a-subhub-pokemon-arc-gacha-ssot`, head `06bae9b5a2a96c01a74b368b1bc8946c2fdbe678`)의 `data/games/arc-raiders/weapons-loadouts-maps-v3.json` (schema_version 3.0 · 패치 2.11.0 · 2026-12-22 기준).
> **실측 시각**: 2026-12-27 19:1x~19:3x KST. 위키 값은 PR #308 의 `crosscheck.wiki_raw`(2026-12-27 · arcraiders.wiki 무기 26쪽)를 읽었고, **170-A 가 같은 날 19:30 KST 전후 9개 위키 문서(`https://arcraiders.wiki/wiki/<무기>`)를 직접 다시 열어** Fire Rate · Range 표기가 그대로인지 재확인했다(9/9 동일).
> **원칙 — 추측 수정 금지**: 이 리포트는 어느 수치도 바꾸지 않는다. 허브(`site/extra/arc-raiders/index.html`)는 170-A 허용 영역 밖(`site/**`)이고, v3 JSON 은 PR #308 의 신규 파일(미병합)이다. 아래 "권장안"은 **허브 값 유지 + 상태 기록 유지 + 1차 출처 확인 항목 지정**까지만 확정한다.

---

## 1. 요약

PR #308 의 위키 교차검증은 무기 26종 × 6필드(ammo·mag·dmg·head·rpm·range) = 156필드에서 `match` 136 · `annotated_match` 7 · `verified_reference_only` 1 · `wiki_missing` 3 · **충돌 9건**을 기록했다:

| 분류 | 건수 | 무기 · 필드 | 허브(NEXA) | 위키(arcraiders.wiki) | 필드 상태 |
|---|---|---|---|---|---|
| `numeric_conflict` | **4** | Bettina · `range` | 51.3 | 52.3 | verified_with_conflict |
| | | Hairpin · `rpm` | 54 | 55 / 60 / 64 / 67 RPM | verified_with_conflict |
| | | Venator · `rpm` | 228 | 225, 225, 275, 300 Rpm | verified_with_conflict |
| | | Torrente · `rpm` | 800 | 808 Rpm | verified_with_conflict |
| `unit_mismatch_candidate` | **5** | Arpeggio · `rpm` | 284 | 18.3 (RPM 단위 없음) | verified_with_conflict |
| | | Ferro · `rpm` | 20 | 6.6 (RPM 단위 없음) | verified_with_conflict |
| | | Aphelion · `rpm` | 170 | 9 [1] (RPM 단위 없음) | verified_with_conflict |
| | | Jupiter · `rpm` | 22 | 7.67 (RPM 단위 없음) | verified_with_conflict |
| | | Equalizer · `rpm` | 600 | 33.33 (RPM 단위 없음) | verified_with_conflict |

- 9건 모두 `crosscheck_summary.conflicts[]` 에 `weapon · field · hub · wiki · wiki_numbers · wiki_has_rpm_unit · classification · note · treatment("hub 유지 · 후속 검토")` 로 기록돼 있다. `conflict_count: 9`, `weapons_verified_with_conflict: 9`.
- 9건 외 참고(충돌 아님 · 허브 유지): Equalizer `range` 위키 누락(`wiki_missing`), Rascal·Hullcracker `head` 25 위키 누락, Dolabra `range` null + 위키 이중 모드(20m/100m · `verified_reference_only`), Bantam `rpm "200 (ADS 85)"` ↔ 위키 `85 RPM (200 RPM in Hip fire)`(annotated_match).

---

## 2. 출처별 대조표 — numeric_conflict 4건

**출처 표기**: ① **허브**: `site/extra/arc-raiders/index.html` `#arc-data.weapons[]` 원문(`rpm`·`range` raw 문자열) ② **v2 SSOT**: `data/games/arc-raiders/loadout-compare-v2.json` `weapons[]`(같은 값 · 170-A 실측) ③ **100-A 스냅샷**: `docs/100a-next-seo-data.md` 허브 스냅샷 JSON(같은 값 · 170-A 실측) ④ **PR #308 위키 대조**: `crosscheck.wiki_raw`(2026-12-27) ⑤ **170-A 재확인**: 2026-12-27 19:30 KST 위키 문서 직접 열람 결과.

| 무기 | 필드 | ① 허브 (raw) | ② v2 | ③ 100-A | ④ 위키 raw (`crosscheck.wiki_raw`) | ⑤ 170-A 재확인 | 차이 |
|---|---|---|---|---|---|---|---|
| **Bettina** | `range` | **51.3** | 51.3 | 51.3 | `range: "52.3"` · `https://arcraiders.wiki/wiki/Bettina` | `Range 52.3` (동일) | +1.0 (위키가 1.0 큼) |
| **Hairpin** | `rpm` | **54** (raw `"54"`) | 54.0 | "54" | `fire_rate: "55 \| 60 \| 64 \| 67 RPM"` · `/wiki/Hairpin` | `Fire Rate 55 \| 60 \| 64 \| 67 RPM` (동일) | 허브 54 는 위키 4값(55~67) 어디와도 같지 않음 |
| **Venator** | `rpm` | **228** (raw `"228"`) | 228.0 | "228" | `fire_rate: "225, 225, 275, 300 Rpm"` · `/wiki/Venator` | `Fire Rate 225, 225, 275, 300 Rpm` (동일) | 허브 228 은 위키 첫 값 225 와 3 차이 · 나머지 값과는 크게 다름 |
| **Torrente** | `rpm` | **800** (raw `"800"`) | 800.0 | "800" | `fire_rate: "808 Rpm"` · `/wiki/Torrente` | `Fire Rate 808 Rpm` (동일) | +8 (위키가 1.0% 큼) |

**파생 수치 영향(허브 표시 기준 · 수정하지 않음)**: `cycle_dps = round(dmg×rpm/60, 1)` · `head_cycle_dps = round(head×rpm/60, 1)` — 허브 dps 변동 없음(값 유지):
- Bettina: `range` 는 DPS 비관여 · `cycle_dps 72.8` · `mag_damage 352.0` · `head_cycle_dps 145.6` (변화 없음).
- Hairpin: `cycle_dps 18.0` (54 rpm 기준) — 위키 55 rpm 기준이면 18.3 · 67 rpm 기준이면 22.3.
- Venator: `cycle_dps 60.8` (228 rpm 기준 · `dmg_raw "16 (8×2)"` 2발 동시 · 조건부 `conditional: true`) — 위키 225 기준 60.0.
- Torrente: `cycle_dps 106.7` (800 rpm 기준 · `docs/100a` FAQ 문구가 이 값 인용) — 808 기준이면 107.7.

> **해석 후보(추정 — 사실 아님)**: 위키의 `55 | 60 | 64 | 67 RPM`(Hairpin)·`273 | 288 | 303 | 319 RPM`(Bettina)·`225, 225, 275, 300 Rpm`(Venator) 표기는 같은 페이지의 `Durability 729 | 810 | 911 | 1041 shots`·`Magazine Size 60 | 70 | 80 | 90` 와 같은 **4단계 등급(티어) 나열 표기**로 보인다. Bettina 는 허브 273 = 위키 첫 값 273 으로 일치하지만, Hairpin(54 vs 55)·Venator(228 vs 225)은 첫 값과도 다르고, Torrente(800 vs 808)는 위키 단일 값과 8 차이다. **허브 값이 어느 티어 기준인지는 저장소 어디에도 명시가 없어 추정으로 확정하지 않는다.**

---

## 3. 출처별 대조표 — unit_mismatch_candidate 5건

| 무기 | 필드 | ① 허브 (raw) | ② v2 | ③ 100-A | ④ 위키 raw (`fire_rate`) · 단위 표기 | ⑤ 170-A 재확인 | 허브÷위키 (참고 · 의미 미상) |
|---|---|---|---|---|---|---|---|
| **Arpeggio** (돌격소총 · 3점사) | `rpm` | **284** ("284") | 284.0 | "284" | `"18.3"` — **RPM 단위 없음** (`/wiki/Arpeggio`) | `Fire Rate 18.3` (동일 · 단위 없음) | 284 ÷ 18.3 ≈ 15.5 |
| **Ferro** (전투소총 · 브레이크액션) | `rpm` | **20** ("20") | 20.0 | "20" | `"6.6"` — **RPM 단위 없음** (`/wiki/Ferro`) | `Fire Rate 6.6` (동일 · 단위 없음) | 20 ÷ 6.6 ≈ 3.0 |
| **Aphelion** (전투소총 · 2점사) | `rpm` | **170** ("170") | 170.0 | "170" | `"9 [ 1 ]"` — **RPM 단위 없음 · 각주 [1]** (`/wiki/Aphelion`) | `Fire Rate 9 [1]` · `Range 76 [1]` (동일) | 170 ÷ 9 ≈ 18.9 |
| **Jupiter** (저격소총 · 볼트액션) | `rpm` | **22** ("22") | 22.0 | "22" | `"7.67"` — **RPM 단위 없음** (`/wiki/Jupiter`) | `Fire Rate 7.67` (동일 · 단위 없음) | 22 ÷ 7.67 ≈ 2.9 |
| **Equalizer** (특수 · 완전자동) | `rpm` | **600** ("600") | 600.0 | "600" | `"33.33"` — **RPM 단위 없음** (`/wiki/Equalizer`) | `Fire Rate 33.33` (동일 · 단위 없음) · `Range` 필드 자체 없음 | 600 ÷ 33.33 = 18.0 |

- 5건 모두 `wiki_has_rpm_unit: false` · `classification: "unit_mismatch_candidate"` · `note: "위키 Fire Rate 에 RPM 단위 표기가 없어 단위·의미 대조가 먼저 필요(허브 값 유지)"`.
- **허브÷위키 비율이 3.0 · 2.9 · 18.0 · 18.9 · 15.5 로 서로 달라 단순 배수 환산(×60 · ÷60 등)이 성립하지 않는다.** 위키 Fire Rate 가 초당 발수 · 점사 간격 · 충전 시간 · 다른 스탯 중 무엇을 적은 것인지 **170-A 는 확정하지 못했다**(단위 표기·설명이 위키 인포박스에 없다 · 게임 내 스탯 화면 캡처 등 1차 출처가 저장소에 없다).
- Aphelion 은 위키 Fire Rate·Range 등에 각주 `[1]` 이 붙어 있고, 같은 페이지에 "Cannot be upgraded" — 각주 본문(`[1]` 정의)은 인포박스 밖에 있어 이번에 읽지 못했다.
- **파생 수치 영향(허브 값 유지)**: Arpeggio `cycle_dps 45.0` · Ferro `13.3` · Aphelion `70.8` · Jupiter `22.0` · Equalizer `80.0` (모두 허브 rpm 기준 · v3 `derived` 와 일치).

---

## 4. 권장안 확정 (추측 수정 금지 · 처분 불변)

| # | 무기 · 필드 | 상태(유지) | **권장안** | 확정 조건(이것이 확인되어야 바꾼다) |
|---|---|---|---|---|
| 1 | Bettina · `range` | `verified_with_conflict` | **허브 51.3 유지** · 수정 안 함 | 게임 내 스탯 화면(또는 공식 패치노트 2.11.0 원문)에서 Range 를 읽어 52.3 과 대조. 두 값이 다르면 허브만 고친다(허브 `site/**` 수정은 별도 승인 작업) |
| 2 | Hairpin · `rpm` | `verified_with_conflict` | **허브 54 유지** · 수정 안 함 | 위키 4값(55/60/64/67)이 티어(I~IV) 값인지 먼저 확인 + 허브 54 가 어느 티어 기준인지 확인. 1차 출처 = 게임 내 스탯 화면 |
| 3 | Venator · `rpm` | `verified_with_conflict` | **허브 228 유지** · 수정 안 함 | 같음(위키 225/225/275/300 · 허브 228). `conditional: true`(2발 동시 · `16 (8×2)`)라 표기 기준 확인 필요 |
| 4 | Torrente · `rpm` | `verified_with_conflict` | **허브 800 유지** · 수정 안 함 | 게임 내 스탯 화면에서 800 vs 808 확인(1.0% 차이). 확인 전에는 800 유지(`docs/100a` FAQ 의 `106.7 DPS` 문구도 800 기준) |
| 5 | Arpeggio · `rpm` | `unit_mismatch_candidate` | **허브 284 유지** · 변환·덮어쓰기 금지 | 위키 Fire Rate `18.3` 의 **단위·정의**를 위키 문서/토론 또는 게임 내 표기로 확정한 뒤에만 대조. 확정 전 어떤 환산(×60 등)도 하지 않는다 |
| 6 | Ferro · `rpm` | `unit_mismatch_candidate` | **허브 20 유지** · 변환 금지 | 같음(위키 `6.6` · 단위 없음 · 브레이크액션 1발) |
| 7 | Aphelion · `rpm` | `unit_mismatch_candidate` | **허브 170 유지** · 변환 금지 | 같음(위키 `9 [1]` · 단위 없음 · 각주 [1] 본문 확인 필요) |
| 8 | Jupiter · `rpm` | `unit_mismatch_candidate` | **허브 22 유지** · 변환 금지 | 같음(위키 `7.67` · 단위 없음 · 볼트액션) |
| 9 | Equalizer · `rpm` | `unit_mismatch_candidate` | **허브 600 유지** · 변환 금지 | 같음(위키 `33.33` · 단위 없음) · 허브 `range 68.6` 도 위키 누락(`wiki_missing`)이라 함께 미확인 |

**공통 권장(확정)**:
1. **허브 값 9건 모두 수정하지 않는다** — v3 JSON 의 `treatment: "hub 유지 · 후속 검토"` 와 같은 처분이다. 근거: 1차 출처(게임 내 스탯 · 공식 패치노트)가 이 저장소에 없고, 위키는 2차 출처(사용자 편집 위키)다.
2. **상태 표기는 그대로 둔다** — `verified_with_conflict` 9종 · `numeric_conflict` 4 · `unit_mismatch_candidate` 5 · `wiki_has_rpm_unit: false` 5. "확인됨"으로 승격하지 않는다.
3. **다음 허브 수정 작업에서 할 일**은 위 "확정 조건"이다: ① 1차 출처 확보(스탯 화면/패치노트) ② 위키 값의 단위·티어 의미 확정 ③ 그때만 허브 `#arc-data.weapons[]` 1필드 수정 + v3 JSON `crosscheck` 갱신 + `validate_subhub_data.py --check`.
4. **`site/**` · `data/**` 는 170-A 허용 영역 밖** — 이 문서와 `tests/170a/` 만 남기고 어느 파일도 고치지 않았다.

---

## 5. 재현·검증

```bash
# PR #308 병합 전(현재 source): v3 JSON 부재 → tests/170a 는 문서 수치만 검증(JSON 대조 skip)
python3 -m pytest tests/170a -q

# PR #308 병합 후: v3 JSON 실측 ↔ 이 문서 9건 대조까지 함께 검증
python3 -m pytest tests/170a -q
python3 scripts/validate_subhub_data.py --check   # PR #308 병합 후에만 존재
```

- `tests/170a/test_170a_arc_conflicts.py` 가 이 문서의 9건(무기·필드·허브값·위키값·분류·권장안)을 확인하고, `data/games/arc-raiders/weapons-loadouts-maps-v3.json` 이 있으면 `crosscheck_summary.conflicts[]` 9건과 1:1 대조한다(없으면 그 부분만 skip).
- 위키 9개 문서 재확인 시각: 2026-12-27 19:30 KST 전후 · `https://arcraiders.wiki/wiki/{Bettina,Hairpin,Venator,Torrente,Arpeggio,Ferro,Aphelion,Jupiter,Equalizer}` — Fire Rate / Range 표기가 PR #308 `wiki_raw` 와 9/9 일치.
