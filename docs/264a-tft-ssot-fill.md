# 264-A — `/tft/` SSOT 4필드(null) + 증강 등급 실출처 보강

- 작성: 2027-01-01 KST · 착수 기준 `origin/source` `522f055bdaf2d475391113014937e3c7a6492b42` (PR #445·#446 `263-A` 완료 후)
- 대상: `data/tft/meta.json` 덱 11개 × 9개 SSOT 필드 중 `null` 이던 `difficulty` · `when_to_play` · `early_board.units` · `mid_board`, 그리고 `recommended_augments` 등급
- 원칙: **1차 출처에서 직접 확인한 값만.** 로스터가 일치하지 않거나 출처가 없는 항목은 `null` 유지(추측·날조 0건).
- 생성기: `scripts/tft_academy_ssot.py` (`apply_257a_ssot()` 가 스냅샷 2개를 읽어 재실행·OP.GG 동기화 때도 보강을 그대로 유지)
- 스냅샷(커밋):
  - `data/tft/sources/tftanalytics_fill_TFTSet19.json` — sha256 `5bac4c75eaa9324b6ff2193413963b510472a4ee993d2788064e9661a6c74312` (39,734B) — 264-A 수집 시점 값
  - `data/tft/sources/cdragon_tft_augment_grades_ko_kr.json` — sha256 `951dd8278c91e84e2d7e4c5d966a2b512ba212054cada683e0a3fe06abd682f3` (56,227B) — 264-A 수집 시점 값

> **265-A 갱신 (2027-01-02 11:15 KST)**: `scripts/refresh_tft_ssot_fill.py` 한 명령으로 두 스냅샷을 다시 받아 재검증·`tft_academy_ssot.py --apply` 했다. 값(`difficulty`·`when_to_play`·보드·증강 등급)은 동일하고 `fetched_at`·`comp_updated_at`·`api_sha256` 만 바뀌었다.
> - `tftanalytics_fill_TFTSet19.json` — sha256 `c69c388c864fb6efa713e57138ccfab7d11bded56de37d14793412c372cc4a7c` (39,682B) · `fetched_at` `2027-01-02T11:15:43+09:00`
> - `cdragon_tft_augment_grades_ko_kr.json` — sha256 `ee1d957a7c94c94fd91f1b36ac39c0d45cb2a67e7073f2422a4af844fce7690f` (56,227B) · `fetched_at` `2027-01-02T11:15:43+09:00`
> - `meta.json` 183,320B · `meta-light.json` 48,293B(50KB 미만) · `fill_counts` 동일 · `team_code` 11/11 verified. 상세는 `docs/265a-ssot-refresh-and-calendar-unify.md` §1.

---

## 1. 사용한 1차 출처 (2027-01-01 22:42~22:47 KST 실측)

| 출처 | 무엇을 | 주소 | 시점·패치 | 확인 |
|---|---|---|---|---|
| **TFT Analytics** (한국어 공개 공략) | `difficulty`(1/2/3) · '플레이 타이밍' 문단(도입·Stage 2·Stage 3) · 2스테이지(4레벨)·3스테이지(6레벨) 편성 보드(배치 좌표·성급·아이템) | 공략 페이지 `https://tftanalytics.com/ko/comps/{slug}` · 공개 API `https://api.tftanalytics.com/comps/{slug}?lang=ko` · 아이템 목록 `https://api.tftanalytics.com/items?lang=ko` · 공략 목록 `https://api.tftanalytics.com/comps?lang=ko` | 패치 **19.2** · 공략 `updated_at` 2027-01-01T12:45:14Z · 수집 2027-01-01 22:45 KST | 9덱 · API 원문 JSON sha256 을 덱별 `api_sha256` 으로 스냅샷에 기록 |
| **TFTAcademy** (공개 덱 목록 API) | morde 난이도 1건 | `https://tftacademy.com/api/tierlist/comps?set=19` · 페이지 `https://tftacademy.com/tierlist/comps/set-19-pentakayle` | 패치 **19.2b** · `updated` 2026-12-31 04:43:40Z | morde 만 · `api_sha256` 기록 |
| **CommunityDragon** (Riot 게임 데이터 미러) | 현 세트(19) 증강 등급 Silver/Gold/Prismatic | `https://raw.communitydragon.org/latest/cdragon/tft/ko_kr.json` (`items[]` 중 `isAugment=true` · `apiName` `DA_` 접두 · `tier` 존재 = 367종) | `cdragon_version` `16.24.8469498` · `last-modified` 2026-12-30T13:59:41Z · 수집 2027-01-01 22:42:30 KST · 파일 sha256 `24d9bccc1720a3b83e05c50b278b14118bf1055fe45a9c0452f02e66aac530ef` | 44/44 고유 이름 매칭 · 모호 0 |

이름 해석(한글 이름은 임의 번역 없이 정본 대조):
- 챔피언: TFT Analytics `champion_name`(영문) = `data/tft/sources/teamplanner_TFTSet19.json` `display_name` 완전일치 → CommunityDragon `sets[19].champions` 의 한국어 `name`·`cost` (94유닛 전부 매핑). `c`(champion_id)는 기존 덱 유닛과 같은 team planner 정규화 id(`Kai'Sa`→`Kaisa`, `K'Sante`→`KSante`).
- 아이템: TFT Analytics 숫자 item id → `/items` `riot_id` → CommunityDragon `items[].apiName` → 한국어 `name`. 사용된 17개 id 전부에 대해 TFT Analytics `/items` 의 `name_local` 과 CommunityDragon 한국어 name 이 **17/17 일치**했고, 17종 모두 허브 `#tft-data` 의 완성 아이템 36종 안에 있다.
- 증강: 허브 추천 증강 이름(한글)과 CommunityDragon `ko_kr` 증강 이름을 **완전일치**로만 대조. 같은 이름의 매칭 `tier` 가 정확히 1개일 때만 등급 확정(367종 → 이름 364개, 모호 0). `Silver→실버`, `Gold→골드`, `Prismatic→프리즘`.

난이도 라벨은 공략 페이지 실측 문구로 확인: TFT Analytics `difficulty 1→쉬움 · 2→보통 · 3→어려움`(ashe=쉬움, jhin=보통, set-19-sona-max-cap=어려움 페이지 문구 대조), TFTAcademy `EASY→쉬움 · MEDIUM→보통 · HARD→어려움`.

---

## 2. 덱 매칭 — 최종 로스터 일치만 채택

기준: 우리 덱 `units[].champion_id` 집합과 공략 최종 보드(`layout`) 집합의 겹침. 겹침 7 이상이면서 캐리가 같은 공략만 채택했다.

| deck | 공략 (slug) | 로스터 겹침 | Jaccard | 우리만 | 공략만 | difficulty | when_to_play | early_board.units | mid_board |
|---|---|---:|---:|---|---|---|---|---|---|
| `ashe` | TFT Analytics `ashe-reroll` (Ashe Slowroll) | 8/8 | 1.00 | — | — | 쉬움 (1) | ✓ | ✓ 4기 | ✓ 6기 |
| `jhin` | TFT Analytics `bridge-429003` (Klasik Jhin) | 8/8 | 1.00 | — | — | 보통 (2) | ✓ | ✓ 4기 | ✓ 6기 |
| `kayle` | TFT Analytics `kayle-fast-8` (Kayle Fast 8) | 9/9 | 1.00 | — | — | 보통 (2) | ✓ | ✓ 4기 | ✓ 6기 |
| `qiyana` | **매칭 없음** (아래 §4) | — | — | — | — | `null` | `null` | `null` | `null` |
| `morde` | TFTAcademy `set-19-pentakayle` (PentaKayle) — 난이도만 | 7/9 | 0.70 | Annie, Gnar | Swain | 쉬움 (EASY) | `null` | `null` | `null` |
| `draven` | TFT Analytics `illbeats-reroll-3mg8uykuebtqmipehvh1l2vbftb` (Draven Slowroll) | 7/7 | 0.875 | — | Twisted Fate | 보통 (2) | ✓ | ✓ 4기 | ✓ 6기 |
| `jax` | TFT Analytics `jax-reroll` (Jax Slowroll) | 8/8 | 1.00 | — | — | 쉬움 (1) | ✓ | ✓ 4기 | ✓ 6기 |
| `viego` | TFT Analytics `bridge-429002` (Biçici Viego Reroll) | 8/8 | 1.00 | — | — | 보통 (2) | `null` (§4) | ✓ 4기 | ✓ 6기 |
| `malzahar` | TFT Analytics `bridge-429001` (Deha Malzahar Baron Reroll) | 7/7 | 0.875 | — | Dr. Mundo | 보통 (2) | ✓ | ✓ 4기 | ✓ 6기 |
| `ahri` | TFT Analytics `ahri-fast-8-3` (Ahri Fast 8) | 8/8 | 1.00 | — | — | 쉬움 (1) | ✓ | ✓ 4기 | ✓ 6기 |
| `vayne` | TFT Analytics `vayne-fast-8` (Vayne Fast 8) | 8/8 | 0.889 | — | Twisted Fate | 보통 (2) | ✓ | ✓ 4기 | ✓ 6기 |

- `morde`: TFT Analytics `mordekaiser-fast-9`(패스트 9, 가렌·멜·니달리·렐)는 겹침 5/9 인 **다른 변형**이라 쓰지 않았다. TFTAcademy `set-19-pentakayle` 은 최종 보드 챔피언 8명 중 7명이 로컬과 겹치고(스웨인↔애니, 나르 추가), 캐리 케일·모데카이저가 같으며, 로컬 허브 `early` 서술(올라프·나르·애니·카서스)이 이 공략의 `earlyComp` 와 같다 → **난이도만** 채택. TFTAcademy API 의 `earlyComp` 에는 배치 좌표가 없고 mid 보드 필드도 없어 그 둘은 `null` 유지.
- `draven`·`malzahar` 의 Jaccard 0.875, `vayne` 0.889 는 우리 덱에 없는 공략 유닛 1명(Twisted Fate / Dr. Mundo) 또는 9인 보드 차이일 뿐 **우리 유닛은 전부 공략 보드에 있다**(우리만 = 0).
- TFT Analytics 보드의 `derived` 플래그는 9덱의 2·3스테이지 보드 전부 `false`(편집 보드)임을 스냅샷 생성 시 단언으로 확인했다.

### 2-A. 필드 매핑 규칙 (스냅샷 = TFT Analytics '플레이 타이밍' 절)

| 필드 | 스냅샷 원문 | 비고 |
|---|---|---|
| `difficulty` | 공략 API `difficulty` → `{level, reason: null}` | `reason` 은 출처에 설명이 없어 `null` |
| `when_to_play` | `when_to_play_local` 중 `Stage N:` 으로 시작하지 않는 **도입 문단** | viego 는 도입 문단이 없어 `null` |
| `early_board.summary` | `when_to_play_local` 의 **`Stage 2:` 문단** | 바로 아래 `early_board.units`(2스테이지 4레벨 보드)를 설명하는 원문 — 요약과 보드가 정합 |
| `early_board.units` | `stage_boards[stage="2"](level 4)` → `[{n, c, cost, star, items, pos}]` | `pos` = "행-열" (0~3, 0~6) |
| `mid_board.summary` | `when_to_play_local` 의 **`Stage 3:` 문단** | 바로 아래 `mid_board.units`(3스테이지 6레벨 보드)를 설명하는 원문 |
| `mid_board.units` | `stage_boards[stage="3"](level 6)` → 같은 유닛 스키마 | |
| `recommended_augments[].grade` | CommunityDragon 현 세트 증강 `tier` → 실버/골드/프리즘 | `name`·`reason`(19.1 편집 판단)은 허브 원문 유지 |

- 264-A 이전 `early_board.summary` 는 허브 `#tft-data decks[].early` 원문이었다. 보강된 9덱은 **보드와 정합**하도록 TFT Analytics `Stage 2` 문단을 쓰고, 보강하지 않은 qiyana·morde 2덱은 계속 허브 `early` 원문을 그대로 쓴다. 허브 `early` 원문 자체는 `site/extra/tft/index.html` 과 덱 상세 모달에 그대로 남아 있다(파일 무수정).
- 미보강 덱은 `early_board = {summary: 허브 early, units: null}`, `mid_board = null`.
- TFT Analytics 에는 별도 `mid_game_local` 설명문도 있으나, '플레이 타이밍' 절 하나로 통일(도입→when_to_play, Stage 2→초반, Stage 3→중반)하고 `meta-light.json` 50KB 예산을 지키기 위해 `Stage 3` 문단을 mid 요약으로 썼다.

### 2-B. 증강 등급 (CommunityDragon)

- 현 세트(19) 증강 367종(`isAugment && apiName startsWith DA_ && tier`) → 이름 364개. 허브 추천 증강 **고유 44개 이름 전부**가 이름 완전일치·단일 등급으로 매칭, 모호 0.
- 추천 항목 **73/73** 에 `grade` 기입: 실버 14 · 골드 29 · 프리즘 30 · null 0.
- 참고: 현재 257-B UI(뮤즈 소유 `site/extra/tft/index.html`)의 증강 등급 그룹 배지는 허브 `D.augments`(편집 20종 표)에서 등급을 읽는다. 이번 264-A 는 **SSOT(`meta.json`·`meta-light.json`)에 `grade` 를 추가**한 데이터 보강이며 UI 파일은 한 줄도 건드리지 않았으므로, 라이브 배지 그룹 수는 이번 라운드에 변하지 않는다(다음 UI 차수에 `recommended_augments[].grade` 로 바로 교체 가능).

---

## 3. Before → After 채움률 (`tftacademy_ssot.fill_counts`)

| 필드 | 257-A(이전) | 264-A(이후) | 비율 |
|---|---:|---:|---:|
| `difficulty` | 0/11 | **10/11** | 91% |
| `when_to_play` | 0/11 | **8/11** | 73% |
| `early_board` (summary) | 11/11 | 11/11 | 100% |
| `early_board.units` | 0/11 | **9/11** | 82% |
| `mid_board` | 0/11 | **9/11** | 82% |
| `recommended_augments` | 11/11 | 11/11 | 100% |
| `recommended_augments` 등급(항목) | 0/73 | **73/73** (실버 14·골드 29·프리즘 30) | 100% |
| `playstyle`·`leveling_steps`·`item_alternatives`·`positioning_tip` | 11/11·11·3/11·11 | 동일(무회귀) | — |
| `team_code` verified | 11/11 | **11/11**(무회귀) | 100% |

- `meta.json`: 146,003B → 183,296B (+37KB, 스냅샷 출처 블록 `tftacademy_ssot.external_fill`·`augment_grades` 포함)
- `meta-light.json`: 33,861B → **48,293B (47.2KiB, 50KB 미만 유지)**
- `overlay-app/api/generated/tft.json`·`lol.json`·`silver-palace.json`: 무변경(번들 선택 필드에 9필드 미포함), `build_overlay_bundle.py --check` 통과 · 3게임 모두 50KB 미만.

---

## 4. 미확인으로 남긴 항목과 사유

| 덱·필드 | 상태 | 사유 |
|---|---|---|
| `qiyana` — difficulty·when_to_play·early_board.units·mid_board | 전부 `null` | 로컬 'True Damage 키아나 리롤'(나서스·사미라·브라움·드레이븐·에코·케넨·키아나·그레이브즈)과 최종 로스터가 일치하는 공략이 없다. TFT Analytics `bridge-429059`(True Damage Qiyana Reroll, 오로라·이블린·그라가스·레오나) 4/8, TFTAcademy `set-19-samira-qiyana`(Renegade Qiyana Reroll) 4/8 — 둘 다 다른 변형이라 등급·문구를 가져오지 않았다(스냅샷 `unmatched.qiyana.candidates` 에 증거 기록). `early_board.summary` 는 허브 `early` 원문 유지. 추천 증강 등급(6/6)은 이름 기반이라 채워졌다. |
| `morde` — when_to_play·early_board.units·mid_board | `null` | 매칭 공략이 TFTAcademy `set-19-pentakayle` 뿐인데, TFTAcademy API 는 `when_to_play` 필드가 없고 `earlyComp` 에 배치 좌표가 없으며 mid 보드 필드도 없다. 좌표 없는 유닛을 `units` 에 넣으면 257-B `deckBoard` 가 빈 4×7 판을 그리므로 넣지 않았다. `difficulty`'쉬움'만 기록. |
| `viego` — when_to_play | `null` | TFT Analytics '플레이 타이밍' 절이 도입 문단 없이 `Stage 2:` 문단부터 시작한다. 같은 문단을 `early_board.summary` 로 이미 쓰므로 `when_to_play` 에 중복 기재하지 않았다. |

### 4-A. 출처 간 난이도 불일치 (정직하게 기록)

로스터가 겹치는 TFTAcademy 공략과 TFT Analytics 공략의 난이도가 2덱에서 갈렸다. **정확히 같은 로스터인 TFT Analytics 공략 값**을 채택하고 차이를 남긴다.

| deck | 채택값 (TFT Analytics, 로스터 일치) | TFTAcademy 대응 공략 (로스터 부분 일치) |
|---|---|---|
| `ashe` | 쉬움 (ashe-reroll, 8/8) | `set-19-ashe-lulu` MEDIUM (로컬 덱과 6/8 — 요릭·자크가 없고 마라카스가 있음) |
| `kayle` | 보통 (kayle-fast-8, 9/9) | `set-19-jazz-pentakill` EASY (8/9, 스미치 대신 인페르날 아돌 — 최종 보드는 사실상 같은 덱) |

그 외 7덱(jhin·draven·jax·viego·malzahar·ahri·vayne)은 두 출처의 난이도가 일치한다(보통·보통·쉬움·보통·보통·쉬움·보통).

---

## 5. 재생성 · 검증

```bash
python3 scripts/tft_academy_ssot.py --apply     # meta.json 9필드 + tftacademy_ssot(external_fill·augment_grades·fill_counts)
python3 scripts/tft_academy_ssot.py --check     # 허브·스냅샷 ↔ meta 정합 (불일치 exit 1)
python3 scripts/tft_team_code.py --check        # team_code 11/11 verified 무회귀
python3 scripts/build.py --clean                # dist/assets/data/tft/{meta.json,meta-light.json} 재생성
python3 scripts/build_overlay_bundle.py --check
pytest tests/264a tests/257a tests/257b tests/259a tests/260a -q
```

- `apply_257a_ssot()`(258-A)과 `sync_tft_meta.py --offline/--write/--update-hub` 경로가 같은 `apply_to_meta()` 를 호출하므로 OP.GG 동기화 뒤에도 264-A 보강이 자동 재적용된다(스냅샷 파일은 `data/tft/sources/` 에 커밋).
- `scripts/tft_academy_ssot.py --summary` 로 현재 `fill_counts`·`unverified_reasons` 를 JSON 으로 확인할 수 있다.
- 가드 테스트: `tests/264a/test_264a_tft_ssot_fill.py` (필드 출처·스키마·가짜/빈 문자열 금지·단일 등급 매칭·`meta-light.json` 50KB·`team_code 11/11`).
