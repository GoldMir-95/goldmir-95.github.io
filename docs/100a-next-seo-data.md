# 100-A 5차 검색 유입 데이터·FAQ 초안 (아크 레이더스 · 슬레이 더 스파이어 2) + 로비 14종 공식 커버 교체

> 업무 100-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `fe41ae49867b1a2abe003153a074dc643057bd88` (`fe41ae4`) → 작업 브랜치 `feat/100a-real-game-covers-seo5` (실베이스 `fe41ae4`)
> 담당 파일: 이 문서 · `tests/100a/` · `site/static/img/games/*.webp` 14종 · `data/image-registry.json` — 그 외 수정 없음
> `site/static/css/*` · `site/extra/*` · `data/tool-pages.json` · `site/static/js/nexa-shared-data.js` · `HANDOFF.md` · `CHANGELOG.md` · `BUGS.md` · `scripts/*` · `.github/workflows/*` · `dist/` · `main`은 건드리지 않았습니다. 아래 페이지 선언은 **초안(draft)**이며 이 PR에는 넣지 않았습니다.

## 0. 요약

- **① 5차 검색 유입 후보 2종(초안)** — 독립 도구 URL 10종 + 4차 초안 2종(메이플 결정석·LoL 증바람 증강) 다음의 5차 후보로, 허브 SSOT가 풍부한 두 게임을 골랐습니다.
  1. **아크 레이더스 무기·장비 티어/로드아웃 비교** — `/arc-raiders/weapon-loadout-tier/` (허브 `arc-raiders` · 앵커 `#tab-weapons`). 허브 `#arc-data`의 무기 26종(PvP·PvE 티어·피해·연사·탄창·사거리)과 `dpsOf()`·`magDmgOf()`·`cmpWinner()`, 로드아웃 플래너(AUGS 10종·SHIELDS 3종·AMMO 6종·QUICK 10종)를 그대로 씁니다.
  2. **슬레이 더 스파이어 2 카드·캐릭터 도감/티어** — `/sts2/card-character-tier/` (허브 `sts2` · 앵커 `#tab-cards`). 허브 `#st-data`의 캐릭터 6명(정식 5명 + 베타 더 풀)·핵심 카드 71항목·아키타입 22종·유물 48항목을 그대로 씁니다.
- **② 100-A 로비 14종 공식 커버 교체** — `lol`·`tft`·`pokemon`·`silver-palace`·`ananta`·`palworld-mobile`·`wuwa`·`genshin`·`starrail`·`gta-6`·`arc-raiders`·`dednet`·`maplestory`·`sts2`의 `site/static/img/games/<slug>.webp`를 720×405 로컬 WebP 공식 대표 이미지로 교체하고 `data/image-registry.json`에 출처·확인일(2026-12-24)·권리자·상태를 기록했습니다. `codes`·`calendar`·`feed`·`my` 4종은 현행 유지입니다(2장).
- **③ 검증** — `scripts/build.py --clean` · `scripts/check_build.py` · `tests/verify_images.py` · `tests/100a/test_100a_seo_data.py` 결과는 3장에 적었습니다.

---

## 1. 5차 검색 유입 후보 2종 (초안)

### 1.1 선정 요약

| # | 후보 | 독립 URL(예정) | 허브 · 앵커(실존) | 검색 의도(예) | 원본 데이터(SSOT, 현재 위치) | 공식 출처(확인일 2026-12-24) |
|---|---|---|---|---|---|---|
| 1 | 아크 레이더스 무기·장비 티어/로드아웃 비교 | `/arc-raiders/weapon-loadout-tier/` | `arc-raiders` · `#tab-weapons` (로드아웃 플래너는 `#tab-planner`) | 아크 레이더스 무기 티어 · 무기 티어표 · 로드아웃 · Anvil · DPS | `site/extra/arc-raiders/index.html` `#arc-data` weapons 26종·arc 26종·maps 7종, AUGS 10종·SHIELDS 3종·QUICK 10종, `dpsOf()`·`magDmgOf()`·`cmpWinner()`·`renderPlanSum()` | `arcraiders.com/news/live-update-2-9-0`(12-08) · `/store-update-2-10-0`(12-15) · `/store-update-2-11-0`(12-22) · `/store-update-2-12-0`(12-29) · `/pve-returns-as-map-condition`(11-30) |
| 2 | 슬레이 더 스파이어 2 카드·캐릭터 도감/티어 | `/sts2/card-character-tier/` | `sts2` · `#tab-cards` | 스파이어 2 카드 티어 · 슬레이 더 스파이어 2 캐릭터 · 더 풀 · 덱 빌드 | `site/extra/sts2/index.html` `#st-data` meta·chars 5명·fool(베타)·cards 71항목·relics 48항목·arche 22종, `selectChar()`·`renderCards()`·`renderBuilder()` | 스팀 공지 `Major Update #3 - v0.111.1`(11-17) · `Beta Patch Notes - v0.113.0`(11-13) · `v0.114.0`(11-25) · `v0.115.0`(12-11) · 스팀 상점(EA 2026-03-05) |

- **수요 근거의 한계**: 키워드 도구·서치 콘솔 검색량을 연결하지 못해 월간 검색량 수치는 **미확인**입니다. 두 후보 모두 게임별 상시 소비 정보(무기 티어·로드아웃 / 캐릭터·카드 티어)라는 정성 판단만 둡니다.
- **앵커**: 두 허브 모두 앵커 id가 실제로 있습니다(`arc-raiders`: `tab-weapons` — “무기 · 장비”, `tab-planner` — “로드아웃 플래너”; `sts2`: `tab-cards` — “캐릭터 · 카드”). 독립 페이지는 무기 티어/카드 도감을 앞세우므로 앵커를 `#tab-weapons`·`#tab-cards`로 둡니다.
- **로컬 저장 키**: 새 키를 만들지 않습니다. ARC 로드아웃은 허브의 `nexa:arc:planner:v1`·`nexa:arc:plan-slots:v1`·`nexa:arc:cmp:v1`·`nexa:arc:owned:v1`·`nexa:arc:checks:v1`, StS2는 `nexa:sts2:deck`·`nexa:sts2:card-marks`·`nexa:sts2:theme`을 그대로 씁니다.
- **official:true/false 구분**: 공식 패치 노트·스팀 공지에서 확인한 버전·일자·변경만 `official: true`로 두고, 무기/카드 수치·티어·체력·아키타입 해설처럼 커뮤니티 위키·편집 집계인 값은 `official: false`와 `basis`로 남겼습니다.

### 1.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 100A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "arc-raiders-weapon-loadout-tier",
    "hub": "arc-raiders",
    "slug": "weapon-loadout-tier",
    "anchor": "#tab-weapons",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "아크 레이더스 무기 티어·로드아웃 — 26종 DPS·장갑 관통·탄약 무게"
    },
    "description": {
      "ko": "아크 레이더스 무기 26종의 PvP·PvE 티어와 DPS, 장갑 관통, 탄약 무게 한도를 비교합니다. 증강·방패 호환과 120발 탄약 무게를 계산하는 로드아웃 플래너를 함께 담았습니다. 2.12.0 기준."
    },
    "lede": {
      "ko": "아크 레이더스 무기 26종을 PvP·PvE 참고 티어와 이론 DPS, 장갑 관통 등급으로 정리했습니다. 예를 들어 Torrente의 이론 DPS는 106.7로 Bobcat(100.0)보다 높고, 한 탄창 피해는 Renegade(280)가 Anvil(240)보다 큽니다. 로드아웃 플래너에서 증강·방패·주무기를 고르면 탄약 120발의 무게(예: Ferro 6.0)와 한도·호환 경고를 보여줍니다."
    },
    "keywords": [
      "아크 레이더스",
      "무기 티어",
      "아크 레이더스 무기",
      "로드아웃",
      "DPS",
      "장갑 관통"
    ],
    "aliases": [
      "ARC Raiders 무기 티어표",
      "아크 레이더스 로드아웃 플래너",
      "아크레이더스 무기 비교"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  },
  {
    "id": "sts2-card-character-tier",
    "hub": "sts2",
    "slug": "card-character-tier",
    "anchor": "#tab-cards",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "슬레이 더 스파이어 2 카드·캐릭터 도감 — 6명 S~B 티어·아키타입"
    },
    "description": {
      "ko": "슬레이 더 스파이어 2 캐릭터 6명의 핵심 카드 71항목을 S·A·B 티어와 코스트·유형별로 정리했습니다. 캐릭터별 체력·시작 유물·아키타입 22종 덱 방향을 한 화면에서 봅니다. v0.111.1·v0.115.0 기준."
    },
    "lede": {
      "ko": "슬레이 더 스파이어 2 캐릭터 6명(정식 5명·베타 더 풀)의 핵심 카드 71항목을 티어와 코스트·유형으로 정리했습니다. 예를 들어 아이언클래드의 S티어 카드는 Demon Form·Corruption·Barricade·Dominate 4장입니다. 카드 티어는 공식 통계가 아닌 NEXA 평가입니다."
    },
    "keywords": [
      "슬레이 더 스파이어 2",
      "스파이어 2 카드",
      "STS2 카드 티어",
      "스파이어2 캐릭터",
      "더 풀",
      "덱 빌드"
    ],
    "aliases": [
      "슬레이 더 스파이어 2 티어표",
      "스파이어2 카드 도감",
      "StS2 카드 등급"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  }
]
```

### 1.3 후보 1 — 아크 레이더스 무기·장비 티어/로드아웃 비교 (`/arc-raiders/weapon-loadout-tier/`)

**원본 데이터(기계 판독용)**

<!-- 100A-DATA:arc-raiders-weapon-loadout-tier -->
```json
{
  "id": "arc-raiders-weapon-loadout-tier",
  "hub": "arc-raiders",
  "slug": "weapon-loadout-tier",
  "url": "/arc-raiders/weapon-loadout-tier/",
  "anchor": "#tab-weapons",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/arc-raiders/index.html — <script id=\"arc-data\"> weapons 26종(n·cls·ammo·rar·mode·dmg·rpm·mag·head·range·pvp·pve·slots), arc 26종, maps 7종 · AUGS 10종·SHIELDS 3종·QUICK 10종·CHECK 3그룹 · dpsOf()·magDmgOf()·cmpWinner() · localStorage nexa:arc:planner:v1·nexa:arc:plan-slots:v1·nexa:arc:cmp:v1·nexa:arc:owned:v1·nexa:arc:checks:v1",
  "data_meta": {
    "hub_basis_version": "2.12.0",
    "hub_basis_date": "2026-12-29",
    "hub_tier_basis": "2.9.0",
    "weapon_count": 26,
    "arc_count": 26,
    "map_count": 7,
    "class_counts": {
      "돌격소총": 5,
      "전투소총": 4,
      "SMG": 3,
      "산탄총": 3,
      "권총": 3,
      "핸드캐논": 2,
      "LMG": 1,
      "저격소총": 2,
      "특수": 3
    },
    "ammo_counts": {
      "light": 6,
      "medium": 8,
      "heavy": 4,
      "energy": 4,
      "shotgun": 2,
      "launcher": 2
    },
    "rarity_counts": {
      "Common": 6,
      "Epic": 5,
      "Uncommon": 4,
      "Rare": 7,
      "Legendary": 4
    },
    "pvp_tier_counts": {
      "B": 7,
      "C": 4,
      "S": 6,
      "A": 7,
      "✗": 2
    },
    "pve_tier_counts": {
      "C": 9,
      "B": 6,
      "S": 5,
      "A": 6
    },
    "dual_s_tier_weapons": [
      "Anvil"
    ],
    "augment_count": 10,
    "shield_count": 3,
    "quick_slot_count": 10,
    "planner_default": {
      "aug": "loot1",
      "shield": "light",
      "w1": "Ferro",
      "w2": "Stitcher",
      "ammo": 120,
      "q": [
        "밴디지",
        "실드 리차저",
        "연막 수류탄",
        "라이더 툴"
      ],
      "map": "Dam Battlegrounds"
    },
    "weight_warn_ratio": 0.7
  },
  "facts": {
    "live_update_2_9_0": {
      "value": {
        "date": "2026-12-08",
        "highlights": [
          "Flickering Flames Part Two",
          "Snowblind",
          "Ceasefire",
          "Flickering Flames Reward Pass"
        ]
      },
      "official": true,
      "sources": [
        "https://arcraiders.com/news/live-update-2-9-0"
      ]
    },
    "store_update_2_10_0": {
      "value": "2026-12-15",
      "official": true,
      "sources": [
        "https://arcraiders.com/news/store-update-2-10-0"
      ]
    },
    "store_update_2_11_0": {
      "value": "2026-12-22",
      "official": true,
      "sources": [
        "https://arcraiders.com/news/store-update-2-11-0"
      ]
    },
    "store_update_2_12_0": {
      "value": "2026-12-29",
      "official": true,
      "sources": [
        "https://arcraiders.com/news/store-update-2-12-0"
      ]
    },
    "ceasefire_pve_returns": {
      "value": {
        "announced": "2026-11-30",
        "returns": "2026-12-08"
      },
      "official": true,
      "sources": [
        "https://arcraiders.com/news/pve-returns-as-map-condition"
      ]
    },
    "renegade_weapon_stencil_in_2_9_pass": {
      "value": "Renegade",
      "official": true,
      "sources": [
        "https://arcraiders.com/news/live-update-2-9-0",
        "https://arcraiders.com/news/29-reward-pass-and-dlc"
      ]
    },
    "weapon_model_distance_appearance_2_9_0": {
      "value": "Improved the appearance of weapon models at different distances.",
      "official": true,
      "sources": [
        "https://arcraiders.com/news/live-update-2-9-0"
      ]
    },
    "no_weapon_damage_rpm_changes_2_9_to_2_12": {
      "value": true,
      "official": true,
      "basis_note": "2.9.0·2.10.0·2.11.0·2.12.0 공식 패치 노트에 무기 피해·연사 수치 변경 항목 없음(2.9.0 Weapons 항목은 원거리 외형 개선 1건, 2.12.0은 스토어·UI·연구 과제 성격).",
      "sources": [
        "https://arcraiders.com/news/live-update-2-9-0",
        "https://arcraiders.com/news/store-update-2-10-0",
        "https://arcraiders.com/news/store-update-2-11-0",
        "https://arcraiders.com/news/store-update-2-12-0"
      ]
    },
    "weapon_list_26_editorial": {
      "value": 26,
      "official": false,
      "basis": "허브 편집 목록 26종 — Embark는 전체 무기 목록·수치표를 공식 발표하지 않음(공식 패치 노트에 이름이 언급된 무기만 확인).",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    },
    "weapon_stats_source_wiki_editorial": {
      "value": "ARC Raiders 위키 무기 표",
      "official": false,
      "basis": "피해·연사·탄창·사거리 숫자는 커뮤니티 위키 표를 그대로 옮긴 편집 값이며 게임 내 표기가 우선. 게임 내 실측 아님.",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    },
    "weapon_tiers_source_community_editorial": {
      "value": {
        "pvp_s": 6,
        "pve_s": 5,
        "both_s": [
          "Anvil"
        ]
      },
      "official": false,
      "basis": "PvE/PvP 티어는 2.9.0 기준 커뮤니티 집계(RATWATCH.GG·gamer-guides 등)를 종합한 NEXA 판단. 매체마다 한 칸씩 다를 수 있음.",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    },
    "armor_penetration_rule_editorial": {
      "value": {
        "lo": [
          "light",
          "shotgun"
        ],
        "mid": [
          "medium"
        ],
        "hi": [
          "heavy",
          "energy",
          "launcher"
        ]
      },
      "official": false,
      "basis": "허브 AMMO 규칙(관통 등급을 3단계로 묶은 배지). 장갑판은 중형탄 이상만 박힌다는 커뮤니티 위키 기준.",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    },
    "planner_augments_10_editorial": {
      "value": 10,
      "official": false,
      "basis": "허브 편집 목록 AUGS 10종(무게 한도·인벤 칸·방패 호환). 무게 한도·칸 수치는 커뮤니티 위키 기준.",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    },
    "planner_shields_3_editorial": {
      "value": {
        "light": [
          40,
          "40%"
        ],
        "medium": [
          70,
          "42.5%"
        ],
        "heavy": [
          90,
          "52.5%"
        ]
      },
      "official": false,
      "basis": "허브 SHIELDS 3종(충전·경감). 2.3.0 Heavy Shield 충전 90은 공식 패치 노트 언급, 경감률은 커뮤니티 위키 표.",
      "sources": [
        "https://arcraiders.wiki/"
      ]
    }
  },
  "weapon_table": [
    {
      "n": "Kettle",
      "cls": "돌격소총",
      "ammo": "light",
      "rar": "Common",
      "pvp": "B",
      "pve": "C",
      "dmg": "8.5",
      "rpm": "450",
      "mag": "20",
      "range": 42.8,
      "dps": 63.8,
      "magdmg": 170.0
    },
    {
      "n": "Rattler",
      "cls": "돌격소총",
      "ammo": "medium",
      "rar": "Common",
      "pvp": "C",
      "pve": "B",
      "dmg": "9",
      "rpm": "500",
      "mag": "12",
      "range": 56.2,
      "dps": 75.0,
      "magdmg": 108.0
    },
    {
      "n": "Arpeggio",
      "cls": "돌격소총",
      "ammo": "medium",
      "rar": "Common",
      "pvp": "C",
      "pve": "B",
      "dmg": "9.5",
      "rpm": "284",
      "mag": "24",
      "range": 55.9,
      "dps": 45.0,
      "magdmg": 228.0
    },
    {
      "n": "Tempest",
      "cls": "돌격소총",
      "ammo": "medium",
      "rar": "Epic",
      "pvp": "S",
      "pve": "B",
      "dmg": "10",
      "rpm": "550",
      "mag": "25",
      "range": 55.9,
      "dps": 91.7,
      "magdmg": 250.0
    },
    {
      "n": "Bettina",
      "cls": "돌격소총",
      "ammo": "heavy",
      "rar": "Epic",
      "pvp": "A",
      "pve": "S",
      "dmg": "16",
      "rpm": "273",
      "mag": "22",
      "range": 51.3,
      "dps": 72.8,
      "magdmg": 352.0
    },
    {
      "n": "Ferro",
      "cls": "전투소총",
      "ammo": "heavy",
      "rar": "Common",
      "pvp": "A",
      "pve": "A",
      "dmg": "40",
      "rpm": "20",
      "mag": "1",
      "range": 53.1,
      "dps": 13.3,
      "magdmg": 40.0
    },
    {
      "n": "Stiletto",
      "cls": "전투소총",
      "ammo": "light",
      "rar": "Uncommon",
      "pvp": "B",
      "pve": "C",
      "dmg": "19",
      "rpm": "175",
      "mag": "10",
      "range": null,
      "dps": 55.4,
      "magdmg": 190.0
    },
    {
      "n": "Renegade",
      "cls": "전투소총",
      "ammo": "medium",
      "rar": "Rare",
      "pvp": "S",
      "pve": "A",
      "dmg": "35",
      "rpm": "45",
      "mag": "8",
      "range": 68.8,
      "dps": 26.2,
      "magdmg": 280.0
    },
    {
      "n": "Aphelion",
      "cls": "전투소총",
      "ammo": "energy",
      "rar": "Legendary",
      "pvp": "B",
      "pve": "A",
      "dmg": "25",
      "rpm": "170",
      "mag": "10",
      "range": 76,
      "dps": 70.8,
      "magdmg": 250.0
    },
    {
      "n": "Stitcher",
      "cls": "SMG",
      "ammo": "light",
      "rar": "Common",
      "pvp": "A",
      "pve": "C",
      "dmg": "6.5",
      "rpm": "680",
      "mag": "20",
      "range": 42.1,
      "dps": 73.7,
      "magdmg": 130.0
    },
    {
      "n": "Canto",
      "cls": "SMG",
      "ammo": "medium",
      "rar": "Rare",
      "pvp": "A",
      "pve": "C",
      "dmg": "6.5",
      "rpm": "850",
      "mag": "18",
      "range": 51,
      "dps": 92.1,
      "magdmg": 117.0
    },
    {
      "n": "Bobcat",
      "cls": "SMG",
      "ammo": "light",
      "rar": "Epic",
      "pvp": "S",
      "pve": "C",
      "dmg": "6",
      "rpm": "1000",
      "mag": "20",
      "range": 44,
      "dps": 100.0,
      "magdmg": 120.0
    },
    {
      "n": "Il Toro",
      "cls": "산탄총",
      "ammo": "shotgun",
      "rar": "Uncommon",
      "pvp": "A",
      "pve": "C",
      "dmg": "63",
      "rpm": "38",
      "mag": "5",
      "range": 20,
      "dps": 39.9,
      "magdmg": 315.0
    },
    {
      "n": "Vulcano",
      "cls": "산탄총",
      "ammo": "shotgun",
      "rar": "Epic",
      "pvp": "S",
      "pve": "C",
      "dmg": "49.5",
      "rpm": "120",
      "mag": "6",
      "range": 26,
      "dps": 99.0,
      "magdmg": 297.0
    },
    {
      "n": "Dolabra",
      "cls": "산탄총",
      "ammo": "energy",
      "rar": "Legendary",
      "pvp": "S",
      "pve": "A",
      "dmg": "50",
      "rpm": "55 (ADS 37)",
      "mag": "8",
      "range": null,
      "dps": 45.8,
      "magdmg": 400.0
    },
    {
      "n": "Hairpin",
      "cls": "권총",
      "ammo": "light",
      "rar": "Common",
      "pvp": "C",
      "pve": "C",
      "dmg": "20",
      "rpm": "54",
      "mag": "8",
      "range": 38.6,
      "dps": 18.0,
      "magdmg": 160.0
    },
    {
      "n": "Burletta",
      "cls": "권총",
      "ammo": "light",
      "rar": "Uncommon",
      "pvp": "B",
      "pve": "C",
      "dmg": "10",
      "rpm": "500",
      "mag": "12",
      "range": 41.7,
      "dps": 83.3,
      "magdmg": 120.0
    },
    {
      "n": "Venator",
      "cls": "권총",
      "ammo": "medium",
      "rar": "Rare",
      "pvp": "A",
      "pve": "B",
      "dmg": "16 (8×2)",
      "rpm": "228",
      "mag": "10",
      "range": 48.4,
      "dps": 60.8,
      "magdmg": 160.0
    },
    {
      "n": "Bantam",
      "cls": "핸드캐논",
      "ammo": "heavy",
      "rar": "Uncommon",
      "pvp": "B",
      "pve": "B",
      "dmg": "24",
      "rpm": "200 (ADS 85)",
      "mag": "8",
      "range": 32.4,
      "dps": 80.0,
      "magdmg": 192.0
    },
    {
      "n": "Anvil",
      "cls": "핸드캐논",
      "ammo": "heavy",
      "rar": "Rare",
      "pvp": "S",
      "pve": "S",
      "dmg": "40",
      "rpm": "40",
      "mag": "6",
      "range": 50.2,
      "dps": 26.7,
      "magdmg": 240.0
    },
    {
      "n": "Torrente",
      "cls": "LMG",
      "ammo": "medium",
      "rar": "Rare",
      "pvp": "B",
      "pve": "A",
      "dmg": "8",
      "rpm": "800",
      "mag": "60",
      "range": 49.9,
      "dps": 106.7,
      "magdmg": 480.0
    },
    {
      "n": "Osprey",
      "cls": "저격소총",
      "ammo": "medium",
      "rar": "Rare",
      "pvp": "A",
      "pve": "B",
      "dmg": "45",
      "rpm": "32",
      "mag": "8",
      "range": 80.3,
      "dps": 24.0,
      "magdmg": 360.0
    },
    {
      "n": "Jupiter",
      "cls": "저격소총",
      "ammo": "energy",
      "rar": "Legendary",
      "pvp": "B",
      "pve": "S",
      "dmg": "60",
      "rpm": "22",
      "mag": "5",
      "range": 71.7,
      "dps": 22.0,
      "magdmg": 300.0
    },
    {
      "n": "Rascal",
      "cls": "특수",
      "ammo": "launcher",
      "rar": "Rare",
      "pvp": "✗",
      "pve": "A",
      "dmg": "75 (레이더 20)",
      "rpm": "13.7",
      "mag": "1",
      "range": 28.3,
      "dps": 17.1,
      "magdmg": 75.0
    },
    {
      "n": "Hullcracker",
      "cls": "특수",
      "ammo": "launcher",
      "rar": "Epic",
      "pvp": "✗",
      "pve": "S",
      "dmg": "100 (레이더 20)",
      "rpm": "20.3",
      "mag": "5",
      "range": 38.9,
      "dps": 33.8,
      "magdmg": 500.0
    },
    {
      "n": "Equalizer",
      "cls": "특수",
      "ammo": "energy",
      "rar": "Legendary",
      "pvp": "C",
      "pve": "S",
      "dmg": "8",
      "rpm": "600",
      "mag": "50",
      "range": 68.6,
      "dps": 80.0,
      "magdmg": 400.0
    }
  ],
  "rules": {
    "tier": "PvE/PvP 등급은 허브 편집 참고 티어(S/A/B/C, ✗=PvP 사용 불가)이며 공식 배율·실경기 승률 통계가 아니다.",
    "armor": "탄약 관통 등급: 경량·산탄=약함(lo), 중형=다소(mid), 중량·에너지·런처=매우 효과적(hi). 장갑판은 중형탄 이상만 박힌다.",
    "dps": "dpsOf(w) = round(numOf(dmg) × numOf(rpm) / 60 × 10) / 10 — 전탄 명중·재장전 제외 이론값.",
    "magdmg": "magDmgOf(w) = round(numOf(dmg) × numOf(mag) × 10) / 10 — 한 탄창 전탄 명중 가정.",
    "weight": "탄약 무게 = round(ammo × AMMO[주무기.ammo].w × 100) / 100. 보조무기 탄약은 무게에 미포함. 한도의 70%를 넘으면 경고.",
    "augment_compat": "증강마다 호환 방패 목록이 있고, 맞지 않으면 호환 경고가 우선한다.",
    "cmp": "cmpWinner(picked, key): 2정 미만 → 판정 없음(lt2), 괄호 조건부 수치(예: 16 (8×2), 55 (ADS 37))가 섞이면 판정 없음(conditional), 결측 → missing, 동률 → tie."
  },
  "compare_examples": [
    {
      "weapons": [
        "Torrente",
        "Bobcat"
      ],
      "metric": "dps",
      "state": "ok",
      "winner": "Torrente",
      "diff": 6.7
    },
    {
      "weapons": [
        "Anvil",
        "Renegade"
      ],
      "metric": "magdmg",
      "state": "ok",
      "winner": "Renegade",
      "diff": 40.0
    },
    {
      "weapons": [
        "Canto",
        "Tempest"
      ],
      "metric": "dps",
      "state": "ok",
      "winner": "Canto",
      "diff": 0.4
    },
    {
      "weapons": [
        "Venator",
        "Hairpin"
      ],
      "metric": "dps",
      "state": "conditional",
      "winner": null,
      "diff": null
    },
    {
      "weapons": [
        "Bantam",
        "Equalizer"
      ],
      "metric": "dps",
      "state": "conditional",
      "winner": null,
      "diff": null
    },
    {
      "weapons": [
        "Osprey",
        "Jupiter"
      ],
      "metric": "range",
      "state": "ok",
      "winner": "Osprey",
      "diff": 8.6
    },
    {
      "weapons": [
        "Ferro",
        "Renegade"
      ],
      "metric": "dmg",
      "state": "ok",
      "winner": "Ferro",
      "diff": 5.0
    },
    {
      "weapons": [
        "Tempest"
      ],
      "metric": "dps",
      "state": "lt2",
      "winner": null,
      "diff": null
    }
  ],
  "planner_options": {
    "augments": [
      {
        "id": "loot1",
        "n": "Looting Mk.1",
        "limit": 50,
        "slots": 18,
        "shields": [
          "light"
        ]
      },
      {
        "id": "loot2",
        "n": "Looting Mk.2",
        "limit": 60,
        "slots": 22,
        "shields": [
          "light"
        ]
      },
      {
        "id": "loot3s",
        "n": "Looting Mk.3 (Survivor)",
        "limit": 80,
        "slots": 20,
        "shields": [
          "light",
          "medium"
        ]
      },
      {
        "id": "loot3k",
        "n": "Looting Mk.3 (Safekeeper)",
        "limit": 65,
        "slots": 18,
        "shields": [
          "light",
          "medium",
          "heavy"
        ]
      },
      {
        "id": "combat1",
        "n": "Combat Mk.1",
        "limit": 45,
        "slots": 16,
        "shields": [
          "light",
          "medium"
        ]
      },
      {
        "id": "combat2",
        "n": "Combat Mk.2",
        "limit": 55,
        "slots": 18,
        "shields": [
          "light",
          "medium",
          "heavy"
        ]
      },
      {
        "id": "combat3",
        "n": "Combat Mk.3 (Aggressive)",
        "limit": 65,
        "slots": 18,
        "shields": [
          "light",
          "medium",
          "heavy"
        ]
      },
      {
        "id": "tac2",
        "n": "Tactical Mk.2",
        "limit": 45,
        "slots": 17,
        "shields": [
          "light",
          "medium"
        ]
      },
      {
        "id": "tac3",
        "n": "Tactical Mk.3 (Defensive)",
        "limit": 60,
        "slots": 20,
        "shields": [
          "light",
          "medium",
          "heavy"
        ]
      },
      {
        "id": "free",
        "n": "Free Loadout Augment",
        "limit": 35,
        "slots": 14,
        "shields": [
          "light"
        ]
      }
    ],
    "shields": [
      {
        "id": "light",
        "n": "Light Shield",
        "charge": 40,
        "mit": "40%",
        "w": 5.0
      },
      {
        "id": "medium",
        "n": "Medium Shield",
        "charge": 70,
        "mit": "42.5%",
        "w": 7.0
      },
      {
        "id": "heavy",
        "n": "Heavy Shield",
        "charge": 90,
        "mit": "52.5%",
        "w": 9.0
      }
    ],
    "ammo": {
      "light": {
        "label": "경량",
        "pen": "매우 약함",
        "armor": "lo",
        "w": 0.017,
        "stack": 100
      },
      "shotgun": {
        "label": "산탄",
        "pen": "약함",
        "armor": "lo",
        "w": 0.085,
        "stack": 20
      },
      "medium": {
        "label": "중형",
        "pen": "보통",
        "armor": "mid",
        "w": 0.025,
        "stack": 80
      },
      "heavy": {
        "label": "중량",
        "pen": "강함",
        "armor": "hi",
        "w": 0.05,
        "stack": 60
      },
      "energy": {
        "label": "에너지",
        "pen": "강함+",
        "armor": "hi",
        "w": 0.3,
        "stack": 5
      },
      "launcher": {
        "label": "런처",
        "pen": "매우 강함",
        "armor": "hi",
        "w": 0.1,
        "stack": 24
      }
    },
    "quick": [
      "밴디지",
      "실드 리차저",
      "연막 수류탄",
      "아드레날린 샷",
      "제세동기",
      "울프팩 수류탄",
      "시커 수류탄",
      "스냅 블라스트",
      "라이더 툴",
      "레이더 해치 키"
    ]
  },
  "planner_examples": [
    {
      "name": "기본 출격 세팅",
      "aug": "loot1",
      "shield": "light",
      "w1": "Ferro",
      "w2": "Stitcher",
      "ammo": 120,
      "limit": 50,
      "weight": 6.0,
      "stacks": 2,
      "compatible": true,
      "warn": "none",
      "secondary_ammo_differs": true
    },
    {
      "name": "방패 호환 오류",
      "aug": "loot1",
      "shield": "heavy",
      "w1": "Tempest",
      "w2": "Bobcat",
      "ammo": 120,
      "limit": 50,
      "weight": 3.0,
      "stacks": 2,
      "compatible": false,
      "warn": "incompatible",
      "secondary_ammo_differs": true
    },
    {
      "name": "탄약 무게 경고",
      "aug": "loot1",
      "shield": "light",
      "w1": "Rascal",
      "w2": "Stitcher",
      "ammo": 400,
      "limit": 50,
      "weight": 40.0,
      "stacks": 17,
      "compatible": true,
      "warn": "weight",
      "secondary_ammo_differs": true
    },
    {
      "name": "중량탄 240발",
      "aug": "tac3",
      "shield": "medium",
      "w1": "Anvil",
      "w2": "Osprey",
      "ammo": 240,
      "limit": 60,
      "weight": 12.0,
      "stacks": 4,
      "compatible": true,
      "warn": "none",
      "secondary_ammo_differs": true
    },
    {
      "name": "에너지탄 30발 + 호환 오류",
      "aug": "combat1",
      "shield": "heavy",
      "w1": "Equalizer",
      "w2": "Stitcher",
      "ammo": 30,
      "limit": 45,
      "weight": 9.0,
      "stacks": 6,
      "compatible": false,
      "warn": "incompatible",
      "secondary_ammo_differs": true
    },
    {
      "name": "중형탄 420발",
      "aug": "loot2",
      "shield": "light",
      "w1": "Ferro",
      "w2": "Anvil",
      "ammo": 420,
      "limit": 60,
      "weight": 21.0,
      "stacks": 7,
      "compatible": true,
      "warn": "none",
      "secondary_ammo_differs": false
    }
  ],
  "hub_elements": [
    "tab-weapons",
    "tab-planner",
    "weapons-table",
    "planner-form",
    "plan-slots",
    "plan-diag",
    "tab-maps",
    "tab-guide"
  ],
  "hub_functions": [
    "renderWeapons",
    "dpsOf",
    "magDmgOf",
    "cmpWinner",
    "buildFilters",
    "onPlan",
    "renderPlanSum"
  ],
  "local_storage_keys": [
    "nexa:arc:planner:v1",
    "nexa:arc:plan-slots:v1",
    "nexa:arc:cmp:v1",
    "nexa:arc:owned:v1",
    "nexa:arc:checks:v1"
  ],
  "unverified": [
    "무기·탄약·증강·방패 수치는 커뮤니티 위키 표를 옮긴 값이며 게임 내 실측·공식 수치표가 아니다.",
    "PvE/PvP 티어는 커뮤니티 집계를 종합한 NEXA 판단으로 매체마다 등급이 다를 수 있다.",
    "검색량 수치는 키워드 도구를 연결하지 못해 미확인이다."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 100A-FAQ:arc-raiders-weapon-loadout-tier -->
```json
[
  {
    "q": "아크 레이더스 무기 티어는 어떻게 봐야 하나요?",
    "a": "허브는 무기 26종을 PvP·PvE 참고 티어 S·A·B·C(✗는 PvP 사용 불가)로 정리합니다. 두 티어 모두 S인 무기는 Anvil 하나입니다. 이 등급은 2.9.0 기준 커뮤니티 집계를 종합한 NEXA 판단이라 매체마다 다를 수 있습니다.",
    "official": false,
    "basis": "허브 추천 티어 — 2.9.0 기준 커뮤니티 집계(RATWATCH.GG·gamer-guides 등) 종합. 공식 티어표 없음.",
    "sources": [
      "https://arcraiders.wiki/",
      "https://arcraiders.com/news/live-update-2-9-0"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "무기 DPS와 한 탄창 피해는 어떻게 계산하나요?",
    "a": "DPS는 피해 × 연사 ÷ 60으로 계산합니다. 예를 들어 Torrente는 10 × 550 ÷ 60 = 106.7로 Bobcat(100.0)보다 높습니다. 한 탄창 피해는 피해 × 탄창으로, Renegade(35 × 8 = 280)가 Anvil(40 × 6 = 240)보다 큽니다. 전탄 명중·재장전 제외 가정입니다.",
    "official": false,
    "basis": "허브 dpsOf()·magDmgOf() 계산식과 허브 무기 수치 기준. 수치 자체는 커뮤니티 위키 표.",
    "sources": [
      "https://arcraiders.wiki/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "장갑판에는 어떤 탄약이 박히나요?",
    "a": "장갑판은 중형탄 이상만 박힙니다. 허브는 경량·산탄을 약함, 중형을 다소 효과적, 중량·에너지·런처를 매우 효과적으로 묶어 표시합니다. 경량탄 무기로 장갑을 긁지 말고 중형탄 이상으로 바꾸세요.",
    "official": false,
    "basis": "허브 AMMO 관통 등급 규칙(커뮤니티 위키 기준). 게임 내 실측 아님.",
    "sources": [
      "https://arcraiders.wiki/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "로드아웃 플래너의 무게 한도와 경고는 어떻게 계산되나요?",
    "a": "탄약 무게는 탄약 발수 × 탄약 1발 무게입니다. Looting Mk.1의 한도는 50이고, 주무기 Ferro(중량탄 0.05)로 120발이면 무게는 6.0입니다. 한도의 70%를 넘으면 탄약 무게 경고가 뜨고, 증강과 방패가 호환되지 않으면 호환 경고가 먼저 뜹니다.",
    "official": false,
    "basis": "허브 renderPlanSum()·AUGS·AMMO 규칙 계산. 무게·한도 수치는 커뮤니티 위키 기준.",
    "sources": [
      "https://arcraiders.wiki/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "최신 패치 2.9.0~2.12.0에서 무기 밸런스가 바뀌었나요?",
    "a": "공식 패치 노트 기준 2.9.0(2026-12-08)·2.10.0(2026-12-15)·2.11.0(2026-12-22)·2.12.0(2026-12-29)에 무기 피해·연사 수치 변경은 없습니다. 2.12.0은 스토어·UI·연구 과제 성격의 업데이트입니다. 2.9.0의 Weapons 항목은 원거리 무기 모델 외형 개선 1건이고, 같은 업데이트 유료 보상 패스에 Renegade 무기 스텐실이 포함됐습니다.",
    "official": true,
    "sources": [
      "https://arcraiders.com/news/live-update-2-9-0",
      "https://arcraiders.com/news/store-update-2-10-0",
      "https://arcraiders.com/news/store-update-2-11-0",
      "https://arcraiders.com/news/store-update-2-12-0"
    ],
    "checked": "2026-12-29"
  },
  {
    "q": "PvE 휴전(Ceasefire)은 무엇이고 무기 선택에 어떤 영향이 있나요?",
    "a": "휴전(Ceasefire)은 2026-11-30 공지 후 2026-12-08 2.9.0 업데이트로 돌아온 맵 컨디션입니다. 이 컨디션에서는 레이더끼리 피해를 주지 못하고 ARC가 더 위험해집니다. 그래서 휴전 판에서는 레이더 상대 PvP 티어보다 ARC 상대 PvE 티어와 장갑 관통이 중요해집니다.",
    "official": true,
    "sources": [
      "https://arcraiders.com/news/pve-returns-as-map-condition",
      "https://arcraiders.com/news/live-update-2-9-0"
    ],
    "checked": "2026-12-24"
  }
]
```

**공식/참고 구분 요약(후보 1)**

- `official: true`: 2.9.0(2026-12-08)·2.10.0(2026-12-15)·2.11.0(2026-12-22)·2.12.0(2026-12-29) 일자와 주요 내용, PvE Ceasefire 복귀(2026-12-08), 2.9.0 유료 패스 Renegade 무기 스텐실, 2.9.0 원거리 무기 모델 외형 개선, 2.9.0~2.12.0 무기 피해·연사 수치 변경 없음.
- `official: false`: 무기 26종 목록·수치(피해·연사·탄창·사거리·관통 등급), PvP/PvE 티어, 증강 10종·방패 3종 수치, 로드아웃 무게 한도 규칙 — 커뮤니티 위키(arcraiders.wiki)와 편집 집계 기준입니다.
- **미검증·보류(후보 1)**: 무기·방패·증강 수치는 게임 내 실측이 아니며 게임 내 표기가 우선입니다. 티어는 2.9.0 기준 편집 집계라 2.10.0·2.11.0·2.12.0에서 바뀐 공식 변경은 없지만 커뮤니티 재집계는 시점마다 다를 수 있습니다.

### 1.4 후보 2 — 슬레이 더 스파이어 2 카드·캐릭터 도감/티어 (`/sts2/card-character-tier/`)

**원본 데이터(기계 판독용)**

<!-- 100A-DATA:sts2-card-character-tier -->
```json
{
  "id": "sts2-card-character-tier",
  "hub": "sts2",
  "slug": "card-character-tier",
  "url": "/sts2/card-character-tier/",
  "anchor": "#tab-cards",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/sts2/index.html — <script id=\"st-data\"> meta(main v0.111.1 · 2026-11-17, beta v0.115.0 · 2026-12-11, checked 2026-12-15), chars 5명·fool 1명(베타), cards 71항목·relics 48항목·arche 22종 · selectChar()·renderCards()·renderBuilder()·loadDeck()·toggleCardMark() · localStorage nexa:sts2:deck·nexa:sts2:card-marks·nexa:sts2:theme",
  "data_meta": {
    "hub_checked": "2026-12-15",
    "main_version": "v0.111.1",
    "main_date": "2026-11-17",
    "beta_version": "v0.115.0",
    "beta_date": "2026-12-11",
    "character_count": 6,
    "main_character_count": 5,
    "beta_character_count": 1,
    "card_entry_count": 71,
    "main_card_entry_count": 65,
    "archetype_count": 22,
    "relic_entry_count": 48,
    "main_tier_counts": {
      "S": 20,
      "A": 24,
      "B": 21
    },
    "main_type_counts": {
      "Power": 23,
      "Skill": 18,
      "Attack": 24
    },
    "main_cost_counts": {
      "3": 9,
      "1": 35,
      "2": 11,
      "0": 7,
      "X": 2,
      "4": 1
    },
    "main_rarity_counts": {
      "Rare": 24,
      "Ancient": 3,
      "Uncommon": 18,
      "Common": 11,
      "Basic": 8,
      "Token": 1
    },
    "early_access_start": "2026-03-05",
    "tier_legend": [
      "S",
      "A",
      "B"
    ],
    "fool_tier_beta": "-"
  },
  "facts": {
    "main_update_3_v0_111_1": {
      "value": {
        "version": "v0.111.1",
        "date": "2026-11-17",
        "label": "Major Update #3"
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/708914425087656393"
      ]
    },
    "beta_v0_113_0_fool_blitz_dread": {
      "value": {
        "version": "v0.113.0",
        "date": "2026-11-13",
        "content": [
          "The Fool",
          "Blitz",
          "Dread"
        ]
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/708914333639245838",
        "https://steamcommunity.com/ogg/2868840/announcements/detail/680768104678031994"
      ]
    },
    "beta_v0_114_0": {
      "value": {
        "version": "v0.114.0",
        "date": "2026-11-25"
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/680768104678031364"
      ]
    },
    "beta_v0_115_0": {
      "value": {
        "version": "v0.115.0",
        "date": "2026-12-11"
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    },
    "beta_v0_115_0_last_patch_before_holiday": {
      "value": true,
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    },
    "early_access_start": {
      "value": "2026-03-05",
      "official": true,
      "sources": [
        "https://store.steampowered.com/app/2868840/"
      ]
    },
    "fool_only_in_beta_branch": {
      "value": true,
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/708914425087656393",
        "https://steamcommunity.com/ogg/2868840/announcements/detail/680768104678031994"
      ]
    },
    "v0_115_0_fool_card_buffs": {
      "value": {
        "Arrow Stab": "13(15) → 14(17)",
        "Twin Shot": "7(10) → 8(11)",
        "Harmonic Shield": "4(6) → 5(7)"
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    },
    "hub_meta_matches_official_versions": {
      "value": {
        "main": "v0.111.1",
        "main_date": "2026-11-17",
        "beta": "v0.115.0",
        "beta_date": "2026-12-11"
      },
      "official": true,
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/708914425087656393",
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    },
    "character_stats_editorial": {
      "value": {
        "아이언클래드": {
          "hp": 80,
          "hp2": 64
        },
        "사일런트": {
          "hp": 70,
          "hp2": 56
        },
        "리젠트": {
          "hp": 75,
          "hp2": 60
        },
        "네크로바인더": {
          "hp": 66,
          "hp2": 52
        },
        "디펙트": {
          "hp": 75,
          "hp2": 60
        },
        "더 풀": {
          "hp": 77,
          "hp2": 61
        }
      },
      "official": false,
      "basis": "캐릭터 체력·시작 유물·해금 순서는 위키 캐릭터 문서와 허브 편집 데이터 기준(공식 1차 수치표 미확보).",
      "sources": [
        "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
      ]
    },
    "card_tiers_editorial": {
      "value": {
        "S": 20,
        "A": 24,
        "B": 21
      },
      "official": false,
      "basis": "티어(S·A·B)는 NEXA 평가로 공식 통계가 아니다(허브 자체 안내 문구). 정식 v0.111.1 시점 5캐릭터 65항목.",
      "sources": [
        "https://sts2.gg/cards",
        "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
      ]
    },
    "card_text_source_editorial": {
      "value": "STS2.GG 카드 데이터 · Slay the Spire 2 위키 대조",
      "official": false,
      "basis": "코스트·유형·희귀도·효과 문구는 커뮤니티 데이터베이스 대조값이며 카드명·효과는 영문 원문 그대로(게임 내 한국어 표기와 다를 수 있음).",
      "sources": [
        "https://sts2.gg/cards",
        "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
      ]
    },
    "card_pool_editorial": {
      "value": "일반 20 · 고급 35 · 희귀 25 (+ 협동 전용 5)",
      "official": false,
      "basis": "캐릭터별 카드 풀 구성은 커뮤니티 위키 표 기준. 공식 카드 수표 미확보.",
      "sources": [
        "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
      ]
    },
    "archetype_tips_editorial": {
      "value": 22,
      "official": false,
      "basis": "아키타입 22종과 팁은 허브 편집 정리(공식 공략 문서 아님).",
      "sources": [
        "https://sts2.gg/cards"
      ]
    }
  },
  "characters": [
    {
      "id": "ironclad",
      "ko": "아이언클래드",
      "en": "Ironclad",
      "mark": "I",
      "tag": "힘 · 취약 · 소진",
      "hp": 80,
      "hp2": 64,
      "energy": 3,
      "unlock": "처음부터 해금",
      "beta": false,
      "archetype_count": 4,
      "archetypes": [
        "힘 성장",
        "취약 폭딜",
        "소진 엔진",
        "블록 전환"
      ],
      "card_count": 13,
      "tier_counts": {
        "S": 4,
        "A": 5,
        "B": 4,
        "-": 0
      },
      "s_cards": [
        "Demon Form",
        "Corruption",
        "Barricade",
        "Dominate"
      ],
      "starting_relic": "Burning Blood",
      "boss_relic": "Black Blood"
    },
    {
      "id": "silent",
      "ko": "사일런트",
      "en": "Silent",
      "mark": "S",
      "tag": "독 · 시브 · 버리기",
      "hp": 70,
      "hp2": 56,
      "energy": 3,
      "unlock": "아이언클래드로 1회 완주(패배 가능)",
      "beta": false,
      "archetype_count": 4,
      "archetypes": [
        "독",
        "시브",
        "버리기 · Sly",
        "회피 · 방어"
      ],
      "card_count": 13,
      "tier_counts": {
        "S": 4,
        "A": 5,
        "B": 4,
        "-": 0
      },
      "s_cards": [
        "Wraith Form",
        "Noxious Fumes",
        "Accuracy",
        "Well-Laid Plans"
      ],
      "starting_relic": "Ring of the Snake",
      "boss_relic": "Ring of the Drake"
    },
    {
      "id": "regent",
      "ko": "리젠트",
      "en": "Regent",
      "mark": "R",
      "tag": "별 · 단련 · 창조",
      "hp": 75,
      "hp2": 60,
      "energy": 3,
      "unlock": "사일런트로 1회 완주(패배 가능)",
      "beta": false,
      "archetype_count": 3,
      "archetypes": [
        "별",
        "단련 · 군주의 검",
        "창조 · 소환"
      ],
      "card_count": 13,
      "tier_counts": {
        "S": 4,
        "A": 4,
        "B": 5,
        "-": 0
      },
      "s_cards": [
        "Sovereign Blade",
        "Comet",
        "Stardust",
        "Supermassive"
      ],
      "starting_relic": "Divine Right",
      "boss_relic": "Divine Destiny"
    },
    {
      "id": "necrobinder",
      "ko": "네크로바인더",
      "en": "Necrobinder",
      "mark": "N",
      "tag": "오스티 · 둠 · 영혼",
      "hp": 66,
      "hp2": 52,
      "energy": 3,
      "unlock": "리젠트로 1회 완주(패배 가능)",
      "beta": false,
      "archetype_count": 4,
      "archetypes": [
        "오스티",
        "둠 처형",
        "영혼 · 에테리얼",
        "에너지 · 유지"
      ],
      "card_count": 13,
      "tier_counts": {
        "S": 4,
        "A": 5,
        "B": 4,
        "-": 0
      },
      "s_cards": [
        "Reaper Form",
        "End of Days",
        "The Scythe",
        "Sacrifice"
      ],
      "starting_relic": "Bound Phylactery",
      "boss_relic": "Phylactery Unbound"
    },
    {
      "id": "defect",
      "ko": "디펙트",
      "en": "Defect",
      "mark": "D",
      "tag": "오브 · 파워 · 상태이상",
      "hp": 75,
      "hp2": 60,
      "energy": 3,
      "unlock": "네크로바인더로 1회 완주(패배 가능)",
      "beta": false,
      "archetype_count": 4,
      "archetypes": [
        "오브",
        "파워 중첩",
        "상태이상 전환",
        "0코스트"
      ],
      "card_count": 13,
      "tier_counts": {
        "S": 4,
        "A": 5,
        "B": 4,
        "-": 0
      },
      "s_cards": [
        "Echo Form",
        "Biased Cognition",
        "Creative AI",
        "Multi-Cast"
      ],
      "starting_relic": "Cracked Core",
      "boss_relic": "Infused Core"
    },
    {
      "id": "fool",
      "ko": "더 풀",
      "en": "The Fool",
      "mark": "F",
      "tag": "화살 · 선율 · 슬픔",
      "hp": 77,
      "hp2": 61,
      "energy": 3,
      "unlock": "디펙트로 1회 완주(패배 가능)",
      "beta": true,
      "archetype_count": 3,
      "archetypes": [
        "조준 · 사격",
        "선율",
        "슬픔 소진"
      ],
      "card_count": 6,
      "tier_counts": {
        "S": 0,
        "A": 0,
        "B": 0,
        "-": 6
      },
      "s_cards": [],
      "starting_relic": "Song Bow",
      "boss_relic": "Storyteller"
    }
  ],
  "fool_beta_cards": [
    {
      "n": "Show Off",
      "c": "0",
      "k": "Skill",
      "r": "Rare",
      "t": "-",
      "d": "Gain 5 Aim. If your next Shot kills an enemy, permanently increase this card's Aim by 3(4). Exhaust."
    },
    {
      "n": "Optimism",
      "c": "1",
      "k": "Skill",
      "r": "Rare",
      "t": "-",
      "d": "Exhaust ALL Sadness in your Hand. Draw 1 card for each card Exhausted. Exhaust. (Lose Exhaust.)"
    },
    {
      "n": "Arrow Stab",
      "c": "2",
      "k": "Attack",
      "r": "Common",
      "t": "-",
      "d": "Deal 13(15) damage. Gain 6(8) Aim."
    },
    {
      "n": "Twin Shot",
      "c": "1",
      "k": "Attack",
      "r": "Common",
      "t": "-",
      "d": "Shoot an Arrow to deal 7(10) damage twice."
    },
    {
      "n": "Harmonic Shield",
      "c": "1",
      "k": "Skill",
      "r": "Uncommon",
      "t": "-",
      "d": "Gain 5(7) Block. Gain Block an additional time for each Melody you have."
    },
    {
      "n": "Steady Cadence",
      "c": "0",
      "k": "Skill",
      "r": "Uncommon",
      "t": "-",
      "d": "Draw a card for each Melody you have. Lose all Melodies. Exhaust. (Lose Exhaust.)"
    }
  ],
  "discrepancies": [
    {
      "card": "Arrow Stab",
      "hub_text": "Deal 13(15) damage. Gain 6(8) Aim.",
      "official_v0_115_0": "v0.115.0: damage increased from 13(15) → 14(17)",
      "note": "허브는 v0.115.0 이전 값(13(15))을 유지 — 공식 v0.115.0 공지와 어긋남. site/extra/* 수정 금지 범위라 기록만 한다.",
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    },
    {
      "card": "Twin Shot",
      "hub_text": "Shoot an Arrow to deal 7(10) damage twice.",
      "official_v0_115_0": "v0.115.0: damage increased from 7(10) → 8(11)",
      "note": "허브는 v0.115.0 이전 값(7(10))을 유지 — 공식 v0.115.0 공지와 어긋남. site/extra/* 수정 금지 범위라 기록만 한다.",
      "sources": [
        "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
      ]
    }
  ],
  "rules": {
    "tier": "티어(S·A·B)는 허브 평가로 공식 통계가 아니다. 정식 v0.111.1 기준 5캐릭터 65카드 항목 집계.",
    "fool_beta": "더 풀(The Fool)은 v0.113.0 베타 패치(2026-11-13)에서 추가된 6번째 캐릭터로, 2026-12-15 기준 베타 전용이며 카드 티어는 \"-\"(미평가)이다.",
    "unlock_order": "해금 순서: 아이언클래드(처음부터) → 사일런트 → 리젠트 → 네크로바인더 → 디펙트 → 더 풀.",
    "s_count": "S티어 카드는 5캐릭터 각 4장(총 20장) — Demon Form·Corruption·Barricade·Dominate 등.",
    "scope": "카드 항목은 캐릭터별 핵심 13장(더 풀 6장)만 담은 허브 편집 목록이며 전체 카드 풀이 아니다."
  },
  "hub_elements": [
    "tab-cards",
    "tab-guide",
    "tab-builds",
    "tab-patch",
    "char-chips",
    "char-summary",
    "card-rows",
    "builder",
    "relic-search"
  ],
  "hub_functions": [
    "selectChar",
    "renderCards",
    "renderHeroChars",
    "renderBuilder",
    "saveDeck",
    "toggleCardMark",
    "loadDeck",
    "selectArch"
  ],
  "local_storage_keys": [
    "nexa:sts2:deck",
    "nexa:sts2:card-marks",
    "nexa:sts2:theme"
  ],
  "unverified": [
    "캐릭터 체력·유물·카드 효과 원문은 커뮤니티 위키·STS2.GG 대조값이며 게임 내 실측 아님.",
    "카드 티어(S·A·B)는 NEXA 평가로 공식 통계가 아니다.",
    "전체 카드 풀·유물 수는 허브가 핵심 13장(더 풀 6장)만 담으므로 이 도구의 범위 밖이다.",
    "검색량 수치는 키워드 도구를 연결하지 못해 미확인이다."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 100A-FAQ:sts2-card-character-tier -->
```json
[
  {
    "q": "슬레이 더 스파이어 2의 최신 버전은 무엇인가요?",
    "a": "2026-12-15 기준 정식(메인)은 v0.111.1(2026-11-17), 공개 베타는 v0.115.0(2026-12-11)입니다. v0.115.0은 연휴 전 마지막 정기 패치(핫픽스 제외)로 공지됐습니다.",
    "official": true,
    "sources": [
      "https://steamcommunity.com/ogg/2868840/announcements/detail/708914425087656393",
      "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "더 풀(The Fool)은 정식에서 플레이할 수 있나요?",
    "a": "아니요. 더 풀은 v0.113.0 베타 패치(2026-11-13)에서 Blitz·Dread 모드와 함께 추가된 6번째 캐릭터로, 2026-12-15 기준 공개 베타 전용입니다. 정식 v0.111.1에는 들어가지 않았고 정식 반영 시점은 아직 공지되지 않았습니다.",
    "official": true,
    "sources": [
      "https://steamcommunity.com/ogg/2868840/announcements/detail/708914333639245838",
      "https://steamcommunity.com/ogg/2868840/announcements/detail/680768104678031994"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "카드 티어 S·A·B는 공식 통계인가요?",
    "a": "아니요. 티어는 NEXA 평가로 공식 통계가 아닙니다. 정식 v0.111.1 기준 5개 캐릭터의 핵심 카드 65항목에서 S 20장, A 24장, B 21장으로 나눴습니다.",
    "official": false,
    "basis": "허브 추천 티어 — 공식 통계 아님(허브 안내 문구).",
    "sources": [
      "https://sts2.gg/cards",
      "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "아이언클래드의 S티어 카드는 무엇인가요?",
    "a": "아이언클래드의 S티어 카드는 Demon Form, Corruption, Barricade, Dominate 4장입니다. 체력은 80으로 6명 중 가장 높습니다.",
    "official": false,
    "basis": "허브 추천 티어·캐릭터 수치(커뮤니티 위키 기준).",
    "sources": [
      "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "캐릭터별 체력과 해금 순서는 어떻게 되나요?",
    "a": "체력은 아이언클래드 80(처음부터), 사일런트 70, 리젠트 75, 네크로바인더 66, 디펙트 75, 더 풀 77입니다. 해금은 아이언클래드 → 사일런트 → 리젠트 → 네크로바인더 → 디펙트 → 더 풀 순서입니다.",
    "official": false,
    "basis": "허브·커뮤니티 위키 캐릭터 문서 기준(공식 1차 수치표 미확보).",
    "sources": [
      "https://slaythespire.wiki.gg/wiki/Slay_the_Spire_2_Wiki"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "v0.115.0 베타에서 더 풀은 어떻게 바뀌었나요?",
    "a": "v0.115.0(2026-12-11)은 더 풀 중심 밸런스 패치로 Show Off·Optimism·Harmonic Shield 등이 버프됐고, Arrow Stab은 13(15)에서 14(17), Twin Shot은 7(10)에서 8(11)로 올랐습니다. Aeonglass 보스 테마와 모드 보안 규칙도 추가됐습니다.",
    "official": true,
    "sources": [
      "https://steamcommunity.com/ogg/2868840/announcements/detail/737064457493021250"
    ],
    "checked": "2026-12-24"
  }
]
```

**공식/참고 구분 요약(후보 2)**

- `official: true`: 정식 v0.111.1(2026-11-17, Major Update #3)·베타 v0.113.0(2026-11-13, The Fool·Blitz·Dread)·v0.114.0(2026-11-25)·v0.115.0(2026-12-11, 연휴 전 마지막 정기 패치), EA 시작 2026-03-05, v0.115.0의 Arrow Stab 13(15)→14(17)·Twin Shot 7(10)→8(11) 변경.
- `official: false`: 캐릭터 체력·시작 유물·해금 순서, 카드 티어(S·A·B), 카드 효과·희귀도 원문, 카드 풀 구성, 아키타입 22종과 팁 — 커뮤니티 위키·STS2.GG 대조와 NEXA 평가입니다.
- **허브와 공식 공지의 차이 발견(기록만, `site/extra/*` 수정 금지)**: 허브 더 풀 카드 2장이 v0.115.0 공지 수치와 어긋납니다 — **Arrow Stab** 허브 `Deal 13(15) damage` vs 공식 v0.115.0 `13(15) → 14(17)`, **Twin Shot** 허브 `7(10) damage twice` vs 공식 `7(10) → 8(11)`. Harmonic Shield(5(7))·Optimism(Exhaust 제거)·Steady Cadence 재설계는 v0.115.0과 일치합니다.

---

## 2. 100-A 로비 14종 공식 커버 교체 기록 (우선순위 1)

- 대상: `lol`, `tft`, `pokemon`, `silver-palace`, `ananta`, `palworld-mobile`, `wuwa`, `genshin`, `starrail`, `gta-6`, `arc-raiders`, `dednet`, `maplestory`, `sts2` — **14종 모두 확보(미확보 0)**.
- 형식: `site/static/img/games/<slug>.webp` 720×405 로컬 WebP, 핫링크 0, AI 생성 이미지 0. 원본은 공식 사이트 대표 키아트·공식 사이트 메타/배경 이미지·Data Dragon 스플래시에서 받아 16:9로 크롭·축소했습니다.
- 좌상단 ★(44×44)·우상단 `예정` 배지를 피해 **핵심 피사체가 중앙에 남도록** 크롭하고, 로고가 있는 카드(pokemon·maplestory·sts2·arc-raiders·palworld-mobile·dednet·genshin 등)는 로고가 잘리지 않는 위치를 골랐습니다. `pokemon`은 로고가 우상단에 있어 좌측 80px을 잘라 로고를 중앙 쪽으로 옮겼습니다.
- 계약: 기존 `059-C`/`060-A` 캐릭터 아이콘과 같은 `fair_use_notice`(로컬 자체 서빙·핫링크 없음·권리자 표시·비공식 팬 프로젝트·**권리자 요청 시 즉시 교체**)를 적용했습니다. `lol`·`tft`는 기존 Data Dragon 계약과 동일하게 `policy_conditional_pending_registration`(Riot Developer Portal 제품 등록 전 조건부, 보일러플레이트·© Riot Games 상시)입니다.
- `codes`·`calendar`·`feed`·`my` 4종은 현행 자체 제작 커버를 유지했습니다.

| 게임 | 원본(공식) | 출처 페이지 | 권리자 | 상태 |
|---|---|---|---|---|
| lol | Riot Data Dragon 챔피언 스플래시 `Jinx_0.jpg` | developer.riotgames.com/docs/lol | Riot Games, Inc. | policy_conditional_pending_registration |
| tft | TFT 공식 사이트 대표 이미지(1920×1080) | teamfighttactics.leagueoflegends.com/en-us/ | Riot Games, Inc. | policy_conditional_pending_registration |
| pokemon | 포켓몬 챔피언스 공식 사이트 대표 키아트 `share-fb.jpg` | champions.pokemon.com/en-us/ | Nintendo·Creatures·GAME FREAK·The Pokémon Company | fair_use_notice |
| silver-palace | 공식 사이트 대표 키아트(1920×1080) | silverpalace.elementagames.com/en-us/ | Elementa | fair_use_notice |
| ananta | 공식 사이트 메인 배경 키아트(2560×1440) | www.anantagame.com/ | NetEase / Naked Rain | fair_use_notice |
| palworld-mobile | 공식 사이트 대표 키아트 `og.png` | palworldm.com/en | KRAFTON·Pocketpair | fair_use_notice |
| wuwa | 공식 사이트 메인 배경 키아트(4.0, 1920×1080) | wutheringwaves.kurogames.com/en/main | KURO GAMES | fair_use_notice |
| genshin | 공식 사이트 홈 포스터 키아트(1920×1080) | genshin.hoyoverse.com/en/home | HoYoverse(COGNOSPHERE) | fair_use_notice |
| starrail | 공식 사이트 PC 커버 키비주얼(2048×1080) | hsr.hoyoverse.com/en-us/home | HoYoverse(COGNOSPHERE) | fair_use_notice |
| gta-6 | Rockstar 공식 사이트 대표 키아트(커버 모자이크·로고) | www.rockstargames.com/VI | Take-Two Interactive / Rockstar Games | fair_use_notice |
| arc-raiders | 공식 사이트 대표 소셜 키아트 | arcraiders.com/ | Embark Studios / NEXON | fair_use_notice |
| dednet | 공식 사이트 대표 키아트 `og-image.jpg` | ded.net/en | KRAFTON, Inc. | fair_use_notice |
| maplestory | 공식 아트웍 `artwork_134.jpg`(1000×625) | maplestory.nexon.com/Media/ArtWork | NEXON Korea | fair_use_notice |
| sts2 | Mega Crit 공식 키아트 `sts2_key_art_16x9.jpg`(3840×2160) | megacrit.com/ | Mega Crit Games | fair_use_notice |

> 기존 `cover_slots.policy` 문구(“자체 제작 로컬 webp만”)는 100-A 계약(공식 대표 이미지 self-host + fair_use_notice)과 어긋나 함께 갱신했고, `data/image-registry.json`의 `updated_at`·`checked_at`을 2026-12-24로 올렸습니다.

---

## 3. 검증 결과

- `python3 scripts/build.py --clean` — 통과 (오류 0)
- `python3 scripts/check_build.py` — 오류 0 · 경고 0
- `python3 tests/verify_images.py` — 오류 0 (대표 이미지 18장 720×405)
- `python3 tests/100a/test_100a_seo_data.py` — 통과 (아래 카운트는 실행 결과)
- `dist/`는 빌드 검증 후 `git checkout -- dist && git clean -fd dist`로 원복(커밋 안 함). Draft PR → `source`, 병합·배포 없음.

---

## 4. 미검증·범위 밖 항목

- **로그인 전용**: arcraiders.com·Steam 커뮤니티 공지 일부는 로그인 없이 열람했지만, 게임 내 상점·시즌 패스 구매 화면 등 로그인 전용 영역은 확인하지 않았습니다.
- **검색량 수치**: 키워드 도구·서치 콘솔을 연결하지 못해 두 도구의 월간 검색량은 미확인입니다.
- **공식 1차 문서 미확보 수치**: ARC Raiders 무기·탄약·증강·방패 수치와 StS2 캐릭터 체력·카드 효과·카드 풀은 공식 수치표가 아닌 커뮤니티 위키·STS2.GG 대조값이라 `official: false`로 두었습니다. StS2 티어는 NEXA 평가입니다.
- **화면 렌더링**: 독립 도구 페이지는 아직 생성하지 않았으므로(선언 초안만) 실제 화면 렌더링·모바일 배치·검색 색인 유입은 미검증입니다.
- **게임 내 실측**: 무기 DPS·한 탄창 피해·탄약 무게는 허브 계산식 기준 이론값이며 인게임 표본 실측이 아닙니다.
- **제3자 커뮤니티 출처 시점**: arcraiders.wiki·sts2.gg·slaythespire.wiki.gg는 확인일(2026-12-24) 기준 열람 가능했으나 내용 갱신 시점은 고정되지 않습니다.
