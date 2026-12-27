# 167-A — 멀티 게임 허브(포켓몬·아크 레이더스·6대 가챠/재화) 실데이터 정합화 및 통합 검증

> 기준 `source`: **`d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`** → 브랜치 `feat/167a-subhub-pokemon-arc-gacha-ssot`
> 작업 시각: 2026-12-27 KST · 외부 교차검증(포켓몬 PokeAPI · 아크 위키 · 출처 URL HTTP)도 2026-12-27 실시
> 범위: **신규 파일만** — `data/games/pokemon/type-chart.json` · `data/games/pokemon/singles-top10.json` ·
> `data/games/arc-raiders/weapons-loadouts-maps-v3.json` · `scripts/validate_subhub_data.py` ·
> `tests/167a/gacha_constants_ssot.json` · `tests/167a/test_167a_subhub_ssot.py` · 이 문서.
> **기존 파일 수정 0 · `dist/**` 미커밋 · 병합·운영 배포·PR close 없음(Draft PR만 생성)**

## 1. 요약

| 영역 | 산출물 | 검증 결과 |
|---|---|---|
| [P0] 포켓몬 18타입 방어 상성 매트릭스 | `data/games/pokemon/type-chart.json` | 18×18 **324/324칸** 공식 타입표 일치(**오류 0**) · 허브 `#pkm-data` 와 324/324 일치 · 이중 타입 171조합×18=**3,078칸** 배율 `{0, 0.25, 0.5, 1, 2, 4}` 밖 0칸 |
| [P0] 포켓몬 싱글 TOP 10 | `data/games/pokemon/singles-top10.json` | **10명** 정규화 · 타입·종족값·도감번호·영/한 이름 **PokeAPI 10/10 외부 일치** · 미확인 필드 **45건 null + null_fields** |
| [P0] 아크 레이더스 v3 | `data/games/arc-raiders/weapons-loadouts-maps-v3.json` | 무기 **26종** DPS·탄창 딜·헤드 DPS 재계산 일치 · 관통력 6탄종 매핑 일치 · 사거리 25/26 일치 + Dolabra 이중 모드 · 위키 156필드 교차검증 **136 일치 · 충돌 9 · 위키 누락 3** · 맵 7종 리소스 실측 + **3대 맵 좌표·구역·추출 = null/unverified** |
| [P1] 6대 가챠/재화 계산기 상수 | `tests/167a/gacha_constants_ssot.json` | **6종** 천장·소프트 피티·재화 단가·확률 ↔ 문서 블록·허브 상수 전수 대조 · 출처 URL **37개** 형식 통과 · HTTP 확인 **200 26 · 403 11(봇 차단) · 404/5xx 0** |
| 검증기 | `scripts/validate_subhub_data.py --check` | **checks 1,870 · errors 0 · warnings 0 · unverified 53** |
| 테스트 | `tests/167a/test_167a_subhub_ssot.py` | **17 passed** |

## 2. [P0] 포켓몬 챔피언스 18타입 방어 상성 매트릭스

- **표 정의**: `data/games/pokemon/type-chart.json` 은 허브 `#pkm-data.chart` 와 같은 **방어 타입(행) × 공격 타입(열)** 매트릭스(`orientation.rows=defender, cols=attacker`). 값은 `chart[defender][attacker]`.
- **공식 타입표 대조**: PokeAPI `https://pokeapi.co/api/v2/type/{1..18}` 의 `damage_relations`(`double_damage_from/half_damage_from/no_damage_from`)로 만든 정본과 **324칸 전수 비교 → 0칸 불일치**. 검증기에는 같은 정본을 `CANONICAL_DEFENSIVE` 로 내장해 오프라인에서도 매칭.
- **허브 대조**: `site/extra/pokemon/index.html#pkm-data.chart` 와 324/324 일치(허브 값 수정 0).
- **수학적 무결성(값 분포, 재계산)**:

| 구분 | 0.0 | 0.25 | 0.5 | 1.0 | 2.0 | 4.0 | 합계 |
|---|---|---|---|---|---|---|---|
| 단일 타입 18×18 | 8 | — | 61 | 204 | 51 | — | **324** |
| 단일 18 + 이중 153 = 171조합 × 18 공격 | 144 | 97 | 697 | 1,489 | 590 | 61 | **3,078** |

  - 단일 타입 배율은 `{0, 0.5, 1, 2}` 만, 이중 타입 곱은 `{0, 0.25, 0.5, 1, 2, 4}` 밖 **0칸**.
  - 무효(0배) 관계 **8쌍**: 노말←고스트 · 땅←전기 · 비행←땅 · 고스트←격투 · 강철←독 · 악←에스퍼 · 고스트←노말 · 페어리←드래곤.
  - 4배 약점이 하나라도 있는 조합 **53개**(171 중). 대표: 드래곤×땅←얼음 4.0 · 불꽃×강철←땅 4.0 · 불꽃×강철←풀 0.25.
- 검증기는 이 324칸·171조합·3,078칸·분포·대표 관계를 매번 재계산해 SSOT `stats` 와 대조합니다. 한 칸만 틀리게 바꿔도 오류가 나는 것을 테스트(`test_pokemon_chart_tamper_is_detected`)로 확인했습니다.

## 3. [P0] 포켓몬 싱글 TOP 10 정규화

- **출처 스냅샷**: 허브 `#pkm-data` — 시즌 **M-9** · 레귤레이션 **M-D**(2026-12-02 ~ 2027-03-03 10:59) · 공식 갱신 **2026-12-15 20:09 KST** · 랭킹 원본 Champions Helper(공식 랭크배틀 284종).
- **외부 검증(2026-12-27)**: TOP 10 전원 `dex_id` · `en` · `ko` · `types` · `base_stats`(6종족값) 를 PokeAPI `pokemon/{id}`·`pokemon-species/{id}` 와 대조 → **10/10 일치**.
- **정규화 필드**: `rank` · `key` · `dex_id` · `en` · `ko` · `types[]` · `base_stats{hp,attack,defense,sp_attack,sp_defense,speed}` · `base_stat_total` · `role`(editorial) · `defensive_profile`(타입 매트릭스 파생) · `ability` · `nature` · `recommended_moves[]` · `recommended_items[]` · `ev_spread` · `mega` · `doubles{...}` · `verification{...}` · `null_fields[]`.
- **사용률(%) 수치**: 문자열(`"62.1"`)을 숫자(`62.1`)로 정규화. 허브 스냅샷 기준이며 외부 재확인은 하지 않아 `verification.* = "hub_snapshot"` 으로 구분(역할만 `editorial`).
- **미확인 수치 null 규칙**: 허브에 없는 EV 스프레드(9명) · 더블 특성/기술/도구/순위/픽률(해당 없는 종) → **null** 로 두고 `null_fields` · `verification="unverified"/"hub_snapshot_partial"` 에 기록. 총 **45건**.

| 순위 | 포켓몬 | 타입 | 4배 약점 | 2배 약점 | 0.25배 반감 | 무효 |
|---|---|---|---|---|---|---|
| 1 | 누리레느 | 물·페어리 | — | 전기·풀·독 | — | 드래곤 |
| 2 | 한카리아스 | 드래곤·땅 | 얼음 | 드래곤·페어리 | — | 전기 |
| 3 | 갑주무사 | 벌레·물 | — | 전기·비행·바위 | — | — |
| 4 | 히드런 | 불꽃·강철 | 땅 | 물·격투 | 풀·얼음·벌레·강철·페어리 | 독 |
| 5 | 보만다 | 드래곤·비행 | 얼음 | 바위·드래곤·페어리 | 풀 | 땅 |
| 6 | 라티오스 | 드래곤·에스퍼 | — | 얼음·벌레·고스트·드래곤·악·페어리 | — | — |
| 7 | 마스카나 | 풀·악 | 벌레 | 불꽃·얼음·격투·독·비행·페어리 | — | 에스퍼 |
| 8 | 고릴타 | 풀 | — | 불꽃·얼음·독·비행·벌레 | — | — |
| 9 | 망나뇽 | 드래곤·비행 | 얼음 | 바위·드래곤·페어리 | 풀 | 땅 |
| 10 | 하마돈 | 땅 | — | 물·풀·얼음 | — | 전기 |

## 4. [P0] 아크 레이더스 무기·로드아웃·3대 맵 리소스 좌표 v3

`data/games/arc-raiders/weapons-loadouts-maps-v3.json` (schema_version **3.0**). v2(`loadout-compare-v2.json`, 2.0)는 **수정하지 않고 보존**하고, v3 가 v2 에 위키 교차검증과 맵 좌표 스키마를 더한 상위 SSOT 입니다.

### 4.1 무기 26종 — DPS·탄창 딜·관통력·사거리

- **허브 ↔ SSOT**: `#arc-data.weapons` 26종의 `dmg·rpm·mag·head·range`(원문 포함) · `slots` · 등급 ↔ v3 26종 전수 일치. 패치 **2.11.0 · 2026-12-22 기준**.
- **재계산 검증**(허브 `dpsOf()/magDmgOf()` 와 같은 식, 괄호 조건부 수치는 허브 `numOf()` 처럼 첫 숫자):
  `cycle_dps = round(dmg×rpm/60, 1)` · `mag_damage = round(dmg×mag, 1)` · `head_cycle_dps = round(head×rpm/60, 1)` → **26/26 일치**, v2 파생값과도 일치.
- **관통력**: 탄약 6종(`light/shotgun/medium/heavy/energy/launcher`) → 허브 `AMMO` 상수의 `pen`(매우 약함·약함·보통·강함·강함+·매우 강함)과 `armor`(lo/mid/hi) 매핑을 v3 `penetration` 에 수록. 무기별 위키 `ARC Armor Penetration` 배율(예: Kettle `Very Weak (0.2x)`, Equalizer `Very Strong (2.5x)`)도 `wiki_pen*` 으로 기록. 26종 탄약 종류 위키 일치 **26/26**.
- **사거리**: 25종 숫자 값 위키 Range 와 **24/25 일치**, Dolabra 는 허브 `range: null` 유지 + 위키 이중 모드 `range_dual {hip: 20m, ads: 100m, source_url, verified_at: 2026-12-27}`. Equalizer 는 위키 인포박스에 Range 가 없어(unverified) 허브 68.6 유지.

### 4.2 위키 교차검증 (arcraiders.wiki 무기 26쪽 · 2026-12-27)

- 26종 × 6필드(ammo·mag·dmg·head·rpm·range) = **156필드** 결과:
  `match` **136** · `annotated_match` **7** · `numeric_conflict` **4** · `unit_mismatch_candidate` **5** · `verified_reference_only` **1** · `wiki_missing` **3**.
- 무기 상태: 완전 일치(**verified**) **14** · 충돌 있음(**verified_with_conflict**) **9** · 위키 누락/참고만(**verified_partial**) **3**(Rascal · Hullcracker · Dolabra).

| 무기 | 필드 | 허브(NEXA) | 위키 | 분류 |
|---|---|---|---|---|
| Bettina | range | 51.3 | 52.3 | numeric_conflict |
| Hairpin | rpm | 54 | 55 / 60 / 64 / 67 RPM | numeric_conflict |
| Venator | rpm | 228 | 225 / 225 / 275 / 300 RPM | numeric_conflict |
| Torrente | rpm | 800 | 808 RPM | numeric_conflict |
| Arpeggio | rpm | 284 | 18.3 (RPM 단위 없음) | unit_mismatch_candidate |
| Ferro | rpm | 20 | 6.6 (RPM 단위 없음) | unit_mismatch_candidate |
| Aphelion | rpm | 170 | 9 (RPM 단위 없음) | unit_mismatch_candidate |
| Jupiter | rpm | 22 | 7.67 (RPM 단위 없음) | unit_mismatch_candidate |
| Equalizer | rpm | 600 | 33.33 (RPM 단위 없음) | unit_mismatch_candidate |

> **처리 원칙**: 허브 값이 화면 표시값이라 **허브를 수정하지 않고**(허용 영역 밖 `site/**`) SSOT 에 양쪽 값·분류·후속 조치만 기록했습니다. `unit_mismatch_candidate` 5종은 위키 Fire Rate 에 RPM 단위가 없어 단위(초당/분당) 대조가 먼저 필요합니다. `numeric_conflict` 4건(범위 1 · RPM 3)은 다음 허브 수정 때 위키 최신 표와 재대조가 필요합니다.

- **위키 누락(외부 미확인, 허브 값 유지)**: Rascal · Hullcracker `head` 25(위키 Headshot Multiplier 없음) · Equalizer `range` 68.6(위키 Range 없음).
- **Bantam 메모**: 허브 `rpm: "200 (ADS 85)"` ↔ 위키 `85 RPM (200 RPM in Hip fire)` — 숫자는 같고 모드 라벨이 반대(annotated_match · 허브 값 유지).
- **Dolabra 메모**: 위키 힙 55 RPM · ADS 37.5 → 허브 괄호 표기 37(반올림).

### 4.3 로드아웃 6종

v2 `loadouts` 6종(`beginner · free · solo · farming · pvp · arc`)을 **그대로** 승계(v2 와 deep-equal 검증).

### 4.4 3대 맵 리소스·좌표 스키마

- **3대 맵** = `dam-battlegrounds`(Dam Battlegrounds) · `spaceport`(Spaceport) · `buried-city`(Buried City). `focus_maps` 에 고정.
- **이미지 리소스 실측 검증**: `site/static/js/arc-hub-images.js#ARC_HUB_IMAGES.maps` base64 WebP 를 디코드해 바이트 수·실제 픽셀 크기(RIFF/VP8 헤더)를 대조 → 7/7 일치.

| 맵 | id | 3대 맵 | 이미지 키 | 디코드 픽셀 | 바이트 | 위키 파일 |
|---|---|---|---|---|---|---|
| Dam Battlegrounds | `dam-battlegrounds` | O | `dam_battlegrounds` | 480×274 | 25,284 | Dam_Battlegrounds.png |
| Buried City | `buried-city` | O | `buried_city` | 480×274 | 16,156 | Buried_City.png |
| Spaceport | `spaceport` | O | `spaceport` | 480×267 | 18,942 | Spaceport.png |
| The Blue Gate | `the-blue-gate` | — | `the_blue_gate` | 480×274 | 13,122 | Blue_Gate.png |
| Riven Tides | `riven-tides` | — | `riven_tides` | 421×194 | 6,442 | Riven_Tides.png |
| Stella Montis | `stella-montis` | — | `stella_montis` | 480×274 | 18,020 | Stella_Montis.png |
| Pendola Pass | `pendola-pass` | — | `pendola_pass` | 480×320 | 11,488 | Pendola_Pass.png |

> 허브 `<img width="480" height="270">` 는 **표시 박스**이고 실제 디코드 픽셀은 맵마다 다릅니다(표의 `decoded_width×decoded_height`). v3 는 `display_width/height` 와 `decoded_width/height` 를 분리해 기록했습니다.

- **좌표·핵심 구역·추출 지점 스키마(`map_coordinate_schema`)**:
  - 좌표계 `normalized-0-1`(x 서→동 · y 북→남 · 지도 이미지 기준).
  - `key_zone_item`: 필수 `id · name · kind · status · coordinates`, 선택 `source_url · verified_at · note`, `kind_enum = zone/landmark/poi/extraction/other`.
  - `extraction_point_item`: 필수 `id · name · status · coordinates`, 선택 `kind · source_url · verified_at · note`, `kind_enum = extraction/elevator/hatch/other`.
  - `verified`: `coordinates {x,y}` 0~1 실수 + https `source_url` + `verified_at(YYYY-MM-DD)` 필수.
  - `unverified`: `coordinates` **null**, `source_url`/`verified_at` 없음 — **수치 금지**.
- **현재 데이터**: 출처(공식 지도/위키 좌표)가 없어 7개 맵 전부 `coordinates: null` · `key_zones: null` · `extraction_points: null` + 각 `*_status: "unverified"` (maps_with_coordinates **0** · key_zones **0** · extraction_points **0**). 날조 수치 0건. 스키마 무결성은 검증기 `map_overlay_errors()/map_entry_overlay_errors()` 와 픽스처 테스트(정상 1 · 오류 6종: x 범위 밖 · verified 인데 source_url 없음 · unverified 인데 좌표 있음 · id 중복 · kind enum 밖 · 알 수 없는 키)로 확인했습니다.

## 5. [P1] 6대 가챠/재화 계산기 천장·확률 상수 SSOT

`tests/167a/gacha_constants_ssot.json` — 6종 계산기: 실버 팰리스 천장(허브 인라인) · 원신 기원 · 스타레일 워프 · 명조 튜닝 · 메이플 스타포스 · 메이플 주간 보스 결정석. 각 항목은 `hard_pity` · `hard_pity_by_banner` · `soft_pity_start`(+`soft_pity_official`/`soft_pity_status`) · `per_pull_cost`(+`official`) · `constants` · `sources[]`(URL + `http_status_2026_12_27`) 로 통일했습니다.

| 계산기 | 천장(primary) | 배너별 천장 | 소프트 피티 시작 | 1회 재화 단가 | 확률 상수(대표) |
|---|---|---|---|---|---|
| 실버 팰리스 천장 | 100 | 한정 100 · 상설 80 · 모티브 80 · 초보자 50 | **null / unverified**(저장소에 언급 없음) | **160 리액터 결정** (공식 여부 미확인 → null) | 5★ 0.8% · 픽업 0.4% · 4★ 6% · 10회 4★ 이상 보장 · 한정 80회 5★ 보장 |
| 원신 기원 | 90 | 캐릭터 90 · 무기 80 · 일반 90 · 4★ 10 | **74**(캐릭터) · 63(무기) — estimate | **160 원석** (official:false) | 5★ 0.6%/종합 1.6% · 무기 0.7%/1.85% · 50:50 · 별빛 포착 0.018%/55% |
| 스타레일 워프 | 90 | 캐릭터 90 · 광추 80 · 뭇별 90 · 초행길 50 · 4★ 10 | **74**(캐릭터) · 66(광추) — estimate | **160 성옥** (official:false) | 캐릭터 0.6%/1.6% · 광추 0.8%/1.87% · 50:50 · 광추 75:25 |
| 명조 튜닝 | 80 | 캐릭터·무기·상시·초보자 모두 80 | **66** — estimate(official:false) | **160 별의 소리** (official:false) | 5★ 0.8%/평균 1.8% · 4★ 6%/평균 12%/10회 · 캐릭터 50:50 · 무기 100% 확정 |
| 메이플 스타포스 | — (가챠 아님) | — | not_applicable | — (메소·시도 비용 공식) | 확률표 10~29성 20행(공식 15~29) · 비용 제수 13개 · 스타캐치 1.05배 · 최대 30성 |
| 메이플 보스 결정석 | — (가챠 아님) | — | not_applicable | — (메소) | 보스 56(주간 54·월간 2) · 주간 상위 12종 · 파티 [1,2,4,6] · 공식 가격 48 + 커뮤니티 8 |

- **대조 원본**: `docs/101a-next-seo-data.md`(원신·스타레일) · `docs/105b-starforce-convene-data.md`(스타포스·명조) · `docs/099a-next-seo-data.md`(결정석) · `site/extra/silver-palace/index.html`(`#calc-pity`·`select#pity-banner`·`calcPity()`·FAQ JSON-LD) · `data/game-data/silver-palace/facts.json` · `data/guides/silver-palace-gacha-pity-system-guide.json` · `data/tool-pages.json` · `scripts/tool_content.py` 상수(`90/80/74/66`, `convene_calc` 기본값 80/160) · `#maple-data` 56종 가격표.
- **출처 URL 유효성**: 37개 URL 전부 https·도메인 형식 통과. 2026-12-27 HTTP 확인 결과 **200 26건 · 403 11건(봇 차단: namu.wiki · fandom · support.hoyoverse.com · wikiwiki.jp · allthings.how) · 404/5xx 0건**. 결과를 각 출처의 `http_status_2026_12_27` 에 기록하고, 검증기는 모든 출처에 200/403 기록이 있는지 확인합니다.
- **추정·미확인 구분**: 소프트 피티 3종은 `official:false` · `status:"estimate"`; 실버 팰리스 소프트 피티는 저장소 근거가 없어 `null` + `unverified`; 스타포스·결정석은 `not_applicable`. 재화 단가 160(원석·성옥·별의 소리)은 문서에서 `official:false`였고 그대로 승계했습니다.

## 6. 검증 결과 (2026-12-27 KST)

| 검증 | 결과 |
|---|---|
| `python3 scripts/validate_subhub_data.py --check` | **OK** — checks 1,870 · verified 1,870 · unverified 53 · errors 0 · warnings 0 |
| `python3 scripts/build.py --clean` | exit 0 |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | 통과 (`모든 스크립트 동작 확인`) |
| `python3 -m pytest tests/167a/ -q` | **17 passed** |
| `pytest tests/148a -q` (기존 회귀) | 28 passed · 1 skipped (변동 없음) |

## 7. 한계·후속

- 아크 무기 위키 충돌 9건(range 1 · RPM 3 · 단위 미표기 5)은 `site/**` 수정 금지 범위 밖이라 **기록만** 했습니다. 허브 수정 시 위키 최신 표와 재대조가 필요합니다.
- 맵 좌표·핵심 구역·추출 지점은 출처가 없어 **null/unverified** 로 남겼습니다. 스키마와 검증기는 준비돼 있어, 좌표 출처(공식 지도/위키 좌표)가 확보되면 `map_overlay_errors()` 를 통과하는 항목만 채우면 됩니다.
- 포켓몬 사용률(%)·역할·추천 기술/도구는 허브 스냅샷(Champions Helper 2026-12-15) 값이며 이번에 외부 재확인하지 않았습니다(타입·종족값·도감번호만 PokeAPI 2026-12-27 검증). 실버 팰리스 1회 160 결정의 공식/비공식 구분도 저장소 근거가 없어 `null` 로 두었습니다.
- v3 파일은 `scripts/build.py` 가 복사 목록에 넣지 않아 `dist/` 에 배포되지 않습니다(`build.py` 수정 금지 범위). 데이터 참조는 저장소 경로로 가능합니다.
