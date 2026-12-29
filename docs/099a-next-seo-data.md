# 099-A 4차 검색 유입 데이터·FAQ 초안 (메이플스토리·리그 오브 레전드) + 2026-12-24 최신성·쿠폰 점검

> 업무 099-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `fe41ae49867b1a2abe003153a074dc643057bd88` (PR #163~#166 배포 완료본) → 작업 브랜치 `feat/099a-tier4-seo-data-audit` (실베이스 `fe41ae4`)
> 담당 파일: 이 문서 · `tests/099a/` — 그 외 파일 수정 없음
> `site/static/js/nexa-shared-data.js` · `site/extra/*`(뮤즈 099-B 병렬) · `data/tool-pages.json` · `scripts/*` · `.github/workflows/*` · `dist/` · `main`은 건드리지 않았습니다. 아래 페이지 선언과 쿠폰 보완은 **초안(draft·권고)**이며 이 PR에는 넣지 않았습니다.

## 0. 요약

- **① 4차 검색 유입 후보 2종(초안)** — 독립 도구 URL 10종(공개 선언 7종 + 리딤 코드 페이지 3종 `/codes/{genshin,wuwa,starrail}/`) 다음의 2종으로, 아직 독립 URL이 없는 허브 중 SSOT가 이미 갖춰진 둘을 골랐습니다.
  1. **메이플스토리 주간 보스 결정석 계산기** — `/maplestory/boss-crystal-calculator/` (허브 `maplestory` · 앵커 `#tab-boss`). 허브 `#maple-data`의 `bosses` 56종(주간 54·월간 검은 마법사 2)과 `computeBoss()`·`bossDivisor()` 규칙(상위 12종 합산·파티 분배·`max` 인원)을 그대로 씁니다. 가격 48종(46종 2026-09-17 공지 + 2종 2026-10-22 공지)은 KMS 공식 공지와 대조 일치, 8종은 `official: false`입니다.
  2. **리그 오브 레전드 증바람 증강 티어·3택 비교** — `/lol/aram-augment-tier/` (허브 `lol` · 앵커 `#tab-augments`). 허브 `#lol-data`의 `augments` 83종(등급·참고 티어·픽률·효과)과 `champs` 24명의 `augScores`(증강 7종)·`compareResult()` 3택 비교를 SSOT로 씁니다. Riot 공식 26.24 패치 노트(2026-12-08, 2026년 마지막 패치)로 확인한 것은 증강 9개 변경이고, 이름·등급·픽률·티어는 커뮤니티 자료 기준(`official: false`)입니다.
- **② `2026-12-24 KST` 최신성·쿠폰 점검** — 14개 게임을 모두 확인했습니다. **신규 공식 코드 1건**: 스타레일 `STARRAILZZERO`(12-23, HoYoLAB 공식 게시물, 스타레일×젠레스 존 제로 콜라보). **임박 만료**: 원신 `PJ2KEBRAYSRM`(2026-12-29, D-5)·포켓몬 `10M1NTRNR`(2026-12-31, D-7, 제보). 나머지 공개 코드 보유 게임(실버 팰리스·명조·스타레일 기존분)은 신규·임박 없음, PC 메이플스토리·LoL·TFT·ARC Raiders·슬레이 더 스파이어 2·GTA 6는 공개 리딤코드가 없습니다(메이플 공식 쿠폰 7건은 방치형 '메이플 키우기' 전용).
- **③ 핫픽스 공지** — 12-24 조회 기준으로 메이플 `1.2.422(4)`(12-22 21:51), 명조 `4.0`(12-22), 스타레일 `4.8`(12-23 07:00) 이후 **추가 핫픽스 공지는 확인되지 않았습니다**(명조는 공식 KR 뉴스 본문 열람 제한 — 2.2·2.3에 한계 표기). → **218-A(2026-12-29) 갱신**: 12-26 21:41 `1.2.422(5)`(마이너버전(5), 시즌 보스 힐데 프리아 데미지 오류 수정 · 결정석·스타포스 수치 무변) 적용 확인(공지 150715). 허브 `#maple-data.patch`는 218-B(#385)에서 `1.2.422(5)`·since `2026-12-26`으로 동기화됐다(§1.1 데이터 블록 `data_meta.hub_patch_note`, 219-A 확인).
- **④ 검증** — 빌드·검사·JS 테스트·`tests/099a` 결과는 3장에 적었습니다.

---

## 1. 4차 검색 유입 후보 2종 (초안)

### 1.1 선정 요약

| # | 후보 | 독립 URL(예정) | 허브 · 앵커(실존) | 검색 의도(예) | 원본 데이터(SSOT, 현재 위치) | 공식 출처(확인일 2026-12-24) |
|---|---|---|---|---|---|---|
| 1 | 메이플스토리 주간 보스 결정석 계산기 | `/maplestory/boss-crystal-calculator/` | `maplestory` · `#tab-boss` | 메이플 결정석 계산기 · 주간 보스 수익 · 결정석 가격 · 강렬한 힘의 결정 | `site/extra/maplestory/index.html` `#maple-data` `bosses` 56종(`n·d·lv·v·max·cyc`), `computeBoss()`·`bossDivisor()`·`meso()`, `localStorage` `nexa:maple:boss` | KMS 1.2.419 업데이트 안내(2026-09-17) `maplestory.nexon.com/news/update/813` · 1.2.420(2026-10-22) `/815` · 1.2.421(2026-11-19) `/816` · 1.2.422(4) 공지 `/news/notice/inspection/150701` · 1.2.422(5)(12-26) `/News/Notice/All/150715` |
| 2 | 리그 오브 레전드 증바람 증강 티어·3택 비교 | `/lol/aram-augment-tier/` | `lol` · `#tab-augments` | 증바람 증강 티어 · 아수라장 증강 티어표 · 증강 3택 비교 · 칼바람 증강 | `site/extra/lol/index.html` `#lol-data` `augments` 83종(`name·grade·tier·pick·cat·effect`)·`champs` 24명(`augScores` 7종·`bestAug`·`mod`), `compareResult()`·`scoreOf()`·`gradeOf()`·`champScore()`, 해시 `#tab-mayhem/cmp-` | Riot 26.24 패치 노트(2026-12-08) `leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/` (영문 동일 경로) |

- **수요 근거의 한계**: 키워드 도구·서치 콘솔 검색량을 연결하지 못해 월간 검색량 수치는 **미확인**입니다. 두 후보 모두 게임별 상시 소비 정보(주간 보스 수익 정산, 아수라장 증강 선택)라는 정성 판단만 둡니다. 결정석 계산기는 경쟁 도구(Maple Info·메이플스캐너 등)가 많고, 증강 티어는 증바GG·ARAMDB·aramgg 등 통계 사이트가 있습니다. NEXA는 **허브 안 SSOT(56종 가격·파티 규칙 / 83종 증강·챔피언 24명 추천 점수)** 를 그대로 쓰고 같은 화면의 규칙·주의사항을 옮길 수 있는 점이 다릅니다.
- **앵커**: 두 허브 모두 앵커 id가 실제로 있습니다(`maplestory`: `tab-boss` — “주간 보스 수익 <small>결정석 계산</small>”, `lol`: `tab-augments` — “증강 도감 〈83종〉”). 3택 비교기는 `#tab-mayhem`에 있고, 증강 등급·티어·픽률 도감과 역찾기는 `#tab-augments`에 있습니다. 독립 페이지는 증강 티어를 앞세우므로 앵커를 `#tab-augments`로 두고 3택 비교기는 같은 페이지의 계산기로 실으며 허브 `#tab-mayhem`으로 이어 줍니다(1.6).
- **로컬 저장 키**: 메이플 계산기는 허브의 `nexa:maple:boss` 키(`{picked, party}` JSON)를 그대로 써서 체크·파티 인원이 허브와 이어집니다. LoL 3택 비교 상태는 `localStorage`가 아니라 URL 해시(`#tab-mayhem/cmp-<챔피언id>:<증강1>~<증강2>~<증강3>`)에 담는 허브 규칙을 따르고, 새 저장 키를 만들지 않습니다(테마 키 `nexa:lol:theme`만 존재).
- **명칭**: “증바람”은 허브가 쓰는 표기(증강 + 아수라장, LoL 공식 모드명은 ‘무작위 총력전: 아수라장’ = ARAM: Mayhem)입니다. “결정석”은 게임 아이템 **강렬한 힘의 결정**의 통칭입니다.

### 1.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 099A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "maplestory-boss-crystal-calculator",
    "hub": "maplestory",
    "slug": "boss-crystal-calculator",
    "anchor": "#tab-boss",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "메이플스토리 주간 보스 결정석 계산기 — 상위 12종 합산·파티 분배·월간 검은 마법사"
    },
    "description": {
      "ko": "메이플스토리 주간 보스 결정석 수익을 계산합니다. 잡을 보스를 체크하면 단가 높은 상위 12종만 합산하고 파티 인원(2·4·6인)별 1인 몫과 월간 검은 마법사를 따로 보여줍니다. 2026-09-17 개편 가격 기준."
    },
    "lede": {
      "ko": "잡을 주간 보스를 체크하고 파티 인원을 고르면 결정석 단가가 높은 상위 12종만 합산해 이번 주 수익을 보여줍니다. 예를 들어 카오스 자쿰(4,040,000)부터 13종을 체크하면 가장 낮은 카오스 자쿰이 제외되고 12종 합계는 1억 629만 메소입니다. 하드 진 힐라를 2인으로 잡으면 1인 몫은 5,000만 메소입니다."
    },
    "keywords": [
      "메이플스토리",
      "결정석",
      "결정석 계산기",
      "주간 보스",
      "보스 수익",
      "강렬한 힘의 결정"
    ],
    "aliases": [
      "메이플 결정석 계산기",
      "메이플 주간 보스 수익",
      "메이플 보스 결정석"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  },
  {
    "id": "lol-aram-augment-tier",
    "hub": "lol",
    "slug": "aram-augment-tier",
    "anchor": "#tab-augments",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "롤 증바람 증강 티어·3택 비교 — 아수라장 증강 83종 등급·픽률"
    },
    "description": {
      "ko": "리그 오브 레전드 아수라장(증바람) 증강 83종의 등급·티어·픽률과 챔피언 24명의 3택 비교를 정리했습니다. 게임에 뜬 증강 3개를 넣으면 추천 점수 순위와 이유를 보여줍니다. 패치 26.24 기준."
    },
    "lede": {
      "ko": "증바람(아수라장) 증강 83종을 프리즘·골드·실버 등급과 S~D 참고 티어, 픽률로 정리했습니다. 챔피언을 고르고 게임에 뜬 증강 3개를 넣으면 NEXA 추천 점수로 순위를 매깁니다. 예를 들어 애쉬는 보석 건틀릿 96점과 양손잡이 96점이 공동 1위입니다. 점수는 실경기 승률이 아닙니다."
    },
    "keywords": [
      "롤",
      "증바람",
      "아수라장",
      "증강",
      "증강 티어",
      "칼바람 증강"
    ],
    "aliases": [
      "아수라장 증강 티어",
      "증바람 증강 티어표",
      "증강 3택 비교"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  }
]
```

### 1.3 후보 1 — 메이플스토리 주간 보스 결정석 계산기 (`/maplestory/boss-crystal-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 099A-DATA:maplestory-boss-crystal-calculator -->
```json
{
  "id": "maplestory-boss-crystal-calculator",
  "hub": "maplestory",
  "slug": "boss-crystal-calculator",
  "url": "/maplestory/boss-crystal-calculator/",
  "anchor": "#tab-boss",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/maplestory/index.html — <script id=\"maple-data\"> bosses 56종(주간 54·월간 2), computeBoss()·bossDivisor()·meso(), localStorage 'nexa:maple:boss'({picked, party})",
  "game_version_context": "KMS 1.2.422(5) (2026-12-26 21:41 마이너버전(5) 적용 · 시즌 보스 힐데 프리아 데미지 오류 수정 · 결정석·스타포스 수치 변경 없음) · 직전 1.2.422(4) 2026-12-22 21:51 · 1.2.422 클라이언트 업데이트 2026-12-17 · 코강·결정석 수치 1.2.421 기준 · 가격은 2026-09-17 개편(검은 마법사 2026-10-01 적용) + 2026-10-22(1.2.420) 카링 익스트림↔유피테르 하드 교체",
  "data_meta": {
    "patch_current": "1.2.422(5)",
    "patch_current_since": "2026-12-26",
    "patch_source_url": "https://maplestory.nexon.com/News/Notice/All/150715",
    "doc_checked_at": "2026-12-29",
    "hub_data_basis": "1.2.421",
    "hub_checked": "2026-12-23",
    "hub_patch_note": "허브 site/extra/maplestory/index.html #maple-data.patch 는 218-B(#385)에서 1.2.422(5)·since 2026-12-26·checked 2026-12-23 으로 동기화됐다(219-A 확인 · dataBasis 1.2.421 유지).",
    "boss_total": 56,
    "weekly_count": 54,
    "monthly_count": 2,
    "weekly_counted_top": 12,
    "party_options": [
      1,
      2,
      4,
      6
    ],
    "official_price_count": 48,
    "community_only_price_count": 8
  },
  "facts": {
    "weekly_price_table_2026_09_17": {
      "value": 46,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/813"
      ],
      "note": "1.2.419 업데이트 안내(2026-09-17) '보스 리워드 개편' 강렬한 힘의 결정 판매 가격 표 — 46행(주간 44 + 검은 마법사 2). 허브 56종 중 46종과 정확히 일치"
    },
    "black_mage_price_effective_2026_10_01": {
      "value": "2026-10-01",
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/813"
      ],
      "note": "공지 '※ 검은 마법사의 결정 판매 가격은 2026년 10월 1일(목)부터 적용됩니다' — 하드 465,000,000 · 익스트림 5,680,000,000"
    },
    "price_swap_2026_10_22": {
      "value": {
        "카링|익스트림": 4845000000,
        "유피테르|하드": 5387000000
      },
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/815"
      ],
      "note": "1.2.420 업데이트 안내(2026-10-22): 카링(익스트림) 5,387,000,000→4,845,000,000 · 유피테르(하드) 4,845,000,000→5,387,000,000"
    },
    "weekly_sale_limit_per_mapleid_90": {
      "value": 90,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/816"
      ],
      "note": "1.2.421 업데이트 안내(2026-11-19) '강렬한 힘의 결정의 주간 판매 제한이 월드 단위에서 메이플ID 단위로 변경' — 변경 전 월드당 주 90개 → 변경 후 메이플ID당 주 90개"
    },
    "challengers_special_world_separate": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/816"
      ],
      "note": "1.2.421 공지 '킬린저스 월드와 스페셜 월드의 판매 수량은 일반 월드와 합산되지 않고 별도로 계산'"
    },
    "character_weekly_sale_limit_12_removed": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/813"
      ],
      "note": "1.2.419 공지 '캐릭터당 주간 결정 판매 12개 제한이 삭제됩니다'"
    },
    "price_difference_sale_removed": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/813"
      ],
      "note": "1.2.419 공지 '차액 가격으로 판매할 수 있는 기능은 삭제'"
    },
    "world_weekly_cap_blocks_sale": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/813"
      ],
      "note": "1.2.419 공지 '월드당 주간 판매 가능 수량 제한에 도달한 경우 강렬한 힘의 결정 (주간)을 판매할 수 없습니다' (11-19부터 판매 한도 단위가 메이플ID로 변경)"
    },
    "weekly_clear_limit_per_character_12": {
      "value": 12,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458"
      ],
      "note": "218-A(2026-12-29) 공식 가이드 '보스 컨텐츠 진행 방법'(Articles/458): '캐릭터당 일주일에 최대 12개의 주간 보스를 처치할 수 있으며' — 커뮤니티 기준에서 official:true 승격"
    },
    "same_boss_once_per_7_days": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/459"
      ],
      "note": "218-A 공식 가이드 '보스별 주요 보상'(Articles/459): 주간 보스 처치 가능 횟수 '7일 1회 (난이도 무관)' · 일간 보스 '1일 1회' (이지 발록만 '1일 7회') — official:true 승격"
    },
    "weekly_reset_thursday_00": {
      "value": "목요일 0시",
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458"
      ],
      "note": "218-A 공식 가이드 Articles/458: '판매 개수는 매주 목요일 오전 0시 초기화' · 주간 보스 주기는 Articles/459 '7일 1회' — official:true 승격"
    },
    "black_mage_monthly_cycle": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/459"
      ],
      "note": "218-A 공식 가이드 Articles/459: 검은 마법사 하드·익스트림 '한달 1회 (난이도 무관)' — official:true 승격"
    },
    "party_share_by_members": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458"
      ],
      "note": "218-A 공식 가이드 Articles/458: '강렬한 힘의 결정의 가격은 처치한 보스의 종류, 입장한 파티원의 수에 따라 각각 다르게 설정됨' — official:true 승격"
    },
    "boss_max_party": {
      "value": "보스별 최대 인원 — 칼로스·카링·세렌·검은 마법사 6인, 세렌·최초의 대적자·벨로나·림보·발드릭스·유피테르·찬란한 흉성 3인, 그 외 max 없음(한도 미확인)",
      "official": false,
      "basis": "허브 bosses[].max 값(30종에 max 있음 · 56종 중 30종 · 218-A 실측 정정, 종전 28종 표기 스테일). 게임 UI·공식 1차 대조는 미시행 — 허브 규칙 문구도 '보스별 최대 인원을 넘는 인원은 실제로 입장할 수 없으니 게임 UI를 함께 확인하세요'라고 안내",
      "sources": [
        "https://maplescanner.com/boss/crystal"
      ]
    },
    "extreme_limbo_valderix_added_2026_10_22": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/815"
      ],
      "note": "1.2.420 공지 '보스 림보의 익스트림 모드·발드릭스의 익스트림 모드가 추가됩니다' (10-23 19시·20시 이후 입장). 공지에 결정 가격은 없음"
    },
    "community_only_prices_count": {
      "value": 8,
      "official": false,
      "basis": "9-17·10-22 공지 가격표에 없는 8종(림보 하드·찬란한 흉성 하드·벨로나 하드·발드릭스 하드·감시자 칼로스 익스트림·최초의 대적자 익스트림·림보 익스트림·발드릭스 익스트림). 나무위키·겜스닥·메이플인포·메이플스캐너 표와 허브 값 일치(12-24 확인)",
      "sources": [
        "https://gamesdaq.com/info/g/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/guides/maple-weekly-boss-crystals",
        "https://maplescanner.com/boss/crystal"
      ]
    }
  },
  "prices": {
    "checked_at": "2026-12-24",
    "official_9_17": {
      "자쿰|카오스": 4040000,
      "피에르|카오스": 4080000,
      "반반|카오스": 4070000,
      "블러디퀸|카오스": 4070000,
      "벨룸|카오스": 4640000,
      "매그너스|하드": 4280000,
      "파풀라투스|카오스": 6550000,
      "스우|노멀": 8350000,
      "데미안|노멀": 8750000,
      "가디언 엔젤 슬라임|노멀": 12700000,
      "루시드|이지": 14900000,
      "윌|이지": 16100000,
      "루시드|노멀": 17800000,
      "윌|노멀": 20500000,
      "더스크|노멀": 22000000,
      "듄켈|노멀": 23700000,
      "데미안|하드": 46400000,
      "스우|하드": 48900000,
      "진 힐라|노멀": 67600000,
      "루시드|하드": 59700000,
      "더스크|카오스": 66300000,
      "가디언 엔젤 슬라임|카오스": 71300000,
      "윌|하드": 73200000,
      "듄켈|하드": 89600000,
      "진 힐라|하드": 100000000,
      "선택받은 세렌|노멀": 167000000,
      "감시자 칼로스|이지": 238000000,
      "최초의 대적자|이지": 261000000,
      "선택받은 세렌|하드": 302000000,
      "카링|이지": 320000000,
      "벨로나|이지": 396000000,
      "감시자 칼로스|노멀": 479000000,
      "최초의 대적자|노멀": 532000000,
      "스우|익스트림": 545000000,
      "찬란한 흉성|노멀": 576000000,
      "카링|노멀": 593000000,
      "벨로나|노멀": 824000000,
      "림보|노멀": 995000000,
      "감시자 칼로스|카오스": 1230000000,
      "발드릭스|노멀": 1320000000,
      "최초의 대적자|하드": 1390000000,
      "유피테르|노멀": 1560000000,
      "카링|하드": 1560000000,
      "선택받은 세렌|익스트림": 1840000000,
      "검은 마법사|하드": 465000000,
      "검은 마법사|익스트림": 5680000000
    },
    "official_10_22": {
      "카링|익스트림": 4845000000,
      "유피테르|하드": 5387000000
    },
    "community_only": {
      "림보|하드": 2385000000,
      "찬란한 흉성|하드": 2678000000,
      "벨로나|하드": 2950000000,
      "발드릭스|하드": 3078000000,
      "감시자 칼로스|익스트림": 4100400000,
      "최초의 대적자|익스트림": 4712000000,
      "림보|익스트림": 7500000000,
      "발드릭스|익스트림": 9600000000
    },
    "top_reference": [
      {
        "boss": "발드릭스",
        "difficulty": "익스트림",
        "lv": 290,
        "max": 3,
        "v": 9600000000,
        "label": "96억",
        "official": false
      },
      {
        "boss": "림보",
        "difficulty": "익스트림",
        "lv": 285,
        "max": 3,
        "v": 7500000000,
        "label": "75억",
        "official": false
      },
      {
        "boss": "검은 마법사",
        "difficulty": "익스트림",
        "lv": 255,
        "max": 6,
        "v": 5680000000,
        "label": "56억 8,000만",
        "cycle": "month",
        "official": true
      },
      {
        "boss": "유피테르",
        "difficulty": "하드",
        "lv": 295,
        "max": 3,
        "v": 5387000000,
        "label": "53억 8,700만",
        "official": true
      },
      {
        "boss": "카링",
        "difficulty": "익스트림",
        "lv": 275,
        "max": 6,
        "v": 4845000000,
        "label": "48억 4,500만",
        "official": true
      },
      {
        "boss": "진 힐라",
        "difficulty": "하드",
        "lv": 250,
        "v": 100000000,
        "label": "1억",
        "official": true
      },
      {
        "boss": "자쿰",
        "difficulty": "카오스",
        "lv": 90,
        "v": 4040000,
        "label": "404만",
        "official": true
      }
    ]
  },
  "rules": {
    "divisor": "divisor(b, party) = b.max ? min(party, b.max) : party",
    "weekly_formula": "share = b.v / divisor(b, party); weekly = 내림차순 상위 12종; weekly_total = sum(weekly); cut = 나머지",
    "monthly_formula": "monthly_total = sum(b.v / divisor for b.cyc == 'month') — 주간 12종 합산과 분리",
    "display": "meso(v): Math.round(v) 후 1억 이상 'N억 M만', 1만 이상 'M만' (허브 meso())",
    "examples": [
      {
        "kind": "weekly",
        "scenario": "주간 3종 솔플",
        "party": 1,
        "picked": [
          [
            "선택받은 세렌",
            "하드"
          ],
          [
            "카링",
            "노멀"
          ],
          [
            "림보",
            "노멀"
          ]
        ],
        "weekly_count": 3,
        "total": 1890000000,
        "label": "18억 9,000만",
        "cut": [],
        "note": "302,000,000 + 593,000,000 + 995,000,000"
      },
      {
        "kind": "weekly",
        "scenario": "주간 13종 솔플 — 단가 낮은 1종 제외",
        "party": 1,
        "picked": [
          [
            "자쿰",
            "카오스"
          ],
          [
            "반반",
            "카오스"
          ],
          [
            "블러디퀸",
            "카오스"
          ],
          [
            "피에르",
            "카오스"
          ],
          [
            "매그너스",
            "하드"
          ],
          [
            "벨룸",
            "카오스"
          ],
          [
            "파풀라투스",
            "카오스"
          ],
          [
            "스우",
            "노멀"
          ],
          [
            "데미안",
            "노멀"
          ],
          [
            "가디언 엔젤 슬라임",
            "노멀"
          ],
          [
            "루시드",
            "이지"
          ],
          [
            "윌",
            "이지"
          ],
          [
            "루시드",
            "노멀"
          ]
        ],
        "weekly_count": 13,
        "total": 106290000,
        "label": "1억 629만",
        "cut": [
          [
            "자쿰",
            "카오스"
          ]
        ],
        "note": "13종 중 최저가 카오스 자쿰(4,040,000)이 상위 12종 밖으로 제외"
      },
      {
        "kind": "weekly",
        "scenario": "하드 진 힐라 2인 분배",
        "party": 2,
        "picked": [
          [
            "진 힐라",
            "하드"
          ]
        ],
        "weekly_count": 1,
        "total": 50000000,
        "label": "5,000만",
        "cut": [],
        "note": "100,000,000 / 2 = 50,000,000 — 허브 규칙 문구의 예와 같은 값"
      },
      {
        "kind": "weekly",
        "scenario": "림보 익스트림 6인 선택 — 최대 3인 반영",
        "party": 6,
        "picked": [
          [
            "림보",
            "익스트림"
          ]
        ],
        "weekly_count": 1,
        "total": 2500000000,
        "label": "25억",
        "cut": [],
        "note": "최대 3인 보스라 divisor = min(6, 3) = 3 → 7,500,000,000 / 3 = 2,500,000,000"
      },
      {
        "kind": "monthly",
        "scenario": "월간 검은 마법사 하드 + 익스트림",
        "party": 1,
        "picked": [
          [
            "검은 마법사",
            "하드"
          ],
          [
            "검은 마법사",
            "익스트림"
          ]
        ],
        "monthly_count": 2,
        "total": 6145000000,
        "label": "61억 4,500만",
        "cut": [],
        "note": "월간은 주간 12종 합산과 분리 · 465,000,000 + 5,680,000,000"
      }
    ]
  },
  "hub_elements": [
    "view-boss",
    "boss-rows",
    "boss-search",
    "party-chips",
    "boss-filters",
    "sum-week",
    "sum-month",
    "sum-pick",
    "sum-cut",
    "boss-msg",
    "boss-picked-toggle"
  ],
  "hub_functions": [
    "computeBoss",
    "bossDivisor",
    "renderBossRows",
    "saveBoss",
    "meso",
    "copyBossSummary"
  ],
  "local_storage_keys": [
    "nexa:maple:boss"
  ],
  "source_notes": [
    "가격 46종은 1.2.419(2026-09-17) 공지 표, 2종(카링 익스트림·유피테르 하드)은 1.2.420(2026-10-22) 공지 값과 허브가 정확히 일치합니다. 나머지 8종은 공지 표에 없어 official:false로 두었습니다(커뮤니티 표·허브 일치).",
    "처치 12종 제한·7일 1회·목요일 0시 초기화·월간 검은 마법사·파티 분할·보스 최대 인원은 커뮤니티 표와 허브 기준입니다. 1.2.419 공지는 '캐릭터당 주간 결정 판매 12개 제한 삭제'·'월드당 한도'만 다룹니다.",
    "허브 data_meta.patch.source(https://maplestory.nexon.com/news/notice/inspection/150701)는 12-22 21:51 적용된 1.2.422 마이너버전(4) 공지입니다. 12-24 현재 이후 패치 공지는 없습니다(2.2).",
    "1.2.420 공지는 익스트림 림보·발드릭스를 추가했지만 결정 가격을 적지 않았습니다. 96억·75억은 커뮤니티 표 기준이므로 official:false입니다.",
    "메이플스토리 PC 본편은 공개 리딤코드 제도가 없고, 공식 확인 쿠폰 7건은 방치형 '메이플 키우기' 전용입니다(2.1)."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 099A-FAQ:maplestory-boss-crystal-calculator -->
```json
[
  {
    "q": "메이플스토리 주간 보스 결정석 수익은 어떻게 계산하나요?",
    "a": "잡을 주간 보스를 모두 체크하면 결정석 단가가 높은 순서로 상위 12종만 합산합니다. 13종 이상이면 단가가 낮은 보스가 제외됩니다. 예를 들어 카오스 자쿰(4,040,000)부터 13종을 체크하면 카오스 자쿰이 빠지고 상위 12종 합계는 1억 629만 메소입니다.",
    "official": false,
    "basis": "상위 12종 합산은 허브 computeBoss() 규칙 · 처치 12종 제한은 공식 가이드 Articles/458로 확인(218-A·official:true 승격). 13종 예시 수치는 1.2.419 공지 가격으로 재계산",
    "sources": [
      "https://namu.wiki/w/%EA%B0%95%EB%A0%AC%ED%95%9C%20%ED%9E%98%EC%9D%98%20%EA%B2%B0%EC%A0%95",
      "https://gamesdaq.com/info/g/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/guides/maple-weekly-boss-crystals",
      "https://maplescanner.com/boss/crystal"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "하드 진 힐라 결정석은 얼마인가요?",
    "a": "2026-09-17 업데이트(1.2.419) 개편 기준 하드 진 힐라의 강렬한 힘의 결정은 100,000,000 메소(1억)이고, 개편 전 가격은 106,000,000 메소였습니다. 같은 개편에서 카오스 자쿰은 4,040,000, 카오스 피에르는 4,080,000 메소로 바뀌었습니다.",
    "official": true,
    "sources": [
      "https://maplestory.nexon.com/news/update/813"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "결정석은 한 주에 몇 개까지 팔 수 있나요?",
    "a": "2026-11-19 업데이트(1.2.421)부터 강렬한 힘의 결정은 메이플ID당 주 90개까지 팔 수 있습니다. 이전에는 월드당 90개였고, 챌린저스 월드와 스페셜 월드는 일반 월드와 합산하지 않고 따로 셉니다. 2026-09-17부터 캐릭터당 주간 결정 판매 12개 제한과 차액 판매 기능은 사라졌습니다.",
    "official": true,
    "sources": [
      "https://maplestory.nexon.com/news/update/816",
      "https://maplestory.nexon.com/news/update/813"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "파티로 잡으면 결정석은 어떻게 나뉘나요?",
    "a": "파티 인원수로 결정석 값을 나눠 받습니다. 하드 진 힐라(100,000,000)를 2인으로 잡으면 1인 5,000만 메소입니다. 보스별 최대 인원이 있어 림보 익스트림(최대 3인)을 6인으로 골라도 3인 몫인 25억 메소로 계산합니다.",
    "official": false,
    "basis": "파티 분할은 공식 가이드 Articles/458('입장한 파티원의 수에 따라 각각 다르게 설정됨')로 확인(218-A) · 보스별 최대 인원은 허브·커뮤니티 표 기준(official:false · 가격 100,000,000은 1.2.419 공지 값). 게임 UI 실측 아님",
    "sources": [
      "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458",
      "https://maplescanner.com/boss/crystal"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "검은 마법사는 왜 주간 합계에 안 들어가나요?",
    "a": "검은 마법사는 월간 보스라 주간 12종 합산과 따로 셉니다. 하드 4억 6,500만, 익스트림 56억 8,000만 메소이고 2026-10-01부터 이 가격이 적용됐습니다.",
    "official": false,
    "basis": "가격은 1.2.419 공지(2026-10-01 적용) · 월간 주기는 공식 가이드 Articles/459('검은 마법사 한달 1회 (난이도 무관)')로 확인(218-A)",
    "sources": [
      "https://maplestory.nexon.com/news/update/813",
      "https://maplestory.nexon.com/Guide/N23GameInformation/Articles/459"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 1)**

- 공지 가격표에 없는 8종(림보 하드·찬란한 흉성 하드·벨로나 하드·발드릭스 하드·감시자 칼로스 익스트림·최초의 대적자 익스트림·림보 익스트림·발드릭스 익스트림)은 `official: false`입니다. 1.2.420 공지는 익스트림 림보·발드릭스를 추가했지만 가격을 적지 않았습니다.
- 처치 12종 제한·7일 1회·목요일 0시 초기화·월간 주기·파티 분할은 공식 가이드(Articles/458·459)로 확인해 `official: true`로 승격했습니다(218-A). 보스 최대 인원(`max`)은 여전히 커뮤니티 표 기준(`official: false`)이며 게임 내 보스 UI 실측은 미시행.
- 허브의 `max` 값은 30종에만 있습니다(218-A 실측 정정 · 56종 중 30종). `max`가 없는 26종은 “최대 인원 확인”으로 표시되고 `divisor = party`로 계산합니다(허브도 “게임 UI를 함께 확인하세요”라고 안내).

### 1.4 후보 2 — 리그 오브 레전드 증바람 증강 티어·3택 비교 (`/lol/aram-augment-tier/`)

**원본 데이터(기계 판독용)**

<!-- 099A-DATA:lol-aram-augment-tier -->
```json
{
  "id": "lol-aram-augment-tier",
  "hub": "lol",
  "slug": "aram-augment-tier",
  "url": "/lol/aram-augment-tier/",
  "anchor": "#tab-augments",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/lol/index.html — <script id=\"lol-data\"> augments 83종(name·grade·tier·pick·cat·effect·why·when), champs 24명(augScores 7종·tier·bestAug·mod), dataChecked(patch 26.24, 2026-12-26) · compareResult()·scoreOf()·gradeOf()·champScore() · 해시 #tab-mayhem/cmp-",
  "data_meta": {
    "patch": "26.24",
    "ddragon_version": "16.24.1",
    "hub_checked": "2026-12-26",
    "augment_count": 83,
    "champion_count": 24,
    "scored_augment_names": [
      "보석 건틀릿",
      "양손잡이",
      "거인 학살자",
      "되풀이",
      "지옥의 전도체",
      "마법 미사일",
      "민병대"
    ],
    "grade_counts": {
      "프리즘": 28,
      "골드": 31,
      "실버": 24
    },
    "tier_counts": {
      "S": 20,
      "A": 20,
      "B": 23,
      "C": 12,
      "D": 8
    }
  },
  "facts": {
    "patch_26_24_published": {
      "value": "2026-12-08",
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/",
        "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "Riot 공식 26.24 패치 노트 — 'Welcome to the last patch of 2026!' · 아수라장 증강 밸런스 조정·버그 수정 포함"
    },
    "last_patch_of_2026": {
      "value": true,
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "공식 문구 'Welcome to the last patch of 2026!' · 다음 패치 27.1 안내(랭크 시즌 종료 2027-01-06)"
    },
    "aram_mayhem_augments_changed_26_24": {
      "value": [
        "아티스트 보호",
        "트럼펫 폭발",
        "갈라진 하늘 업그레이드",
        "궁극의 히드라",
        "전부 다 무너뜨려",
        "거인의 결의",
        "묵직한 한 방",
        "원 히트 원더",
        "방출 역장"
      ],
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "공식 패치 노트 '무작위 총력전: 아수라장' 증강 항목 9개 — 아티스트 보호·트럼펫 폭발·갈라진 하늘 업그레이드·궁극의 히드라·전부 다 무너뜨려·거인의 결의·묵직한 한 방·원 히트 원더·방출 역장"
    },
    "surge_field_rework_26_24": {
      "value": true,
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "방출 역장 신규 효과 — 소환사 주문 획득, 10초 영역에서 이동 속도 40%·스킬 가속 150·적에게 입힌 피해의 30% 미사일(재사용 60초)"
    },
    "augment_names_grades_effects_source": {
      "value": "공개 증강 자료 26.24 한국 서버 표기 대조",
      "official": false,
      "basis": "허브 dataChecked — 증강 이름·등급(프리즘/골드/실버)·효과·픽률은 증바GG·ARAM Mayhem·LoL Wiki 표기를 대조한 비공식 값. Riot 1차 문서에 83종 전체 목록은 없음",
      "sources": [
        "https://jeungba.gg/augments/",
        "https://arammayhem.com/ko-kr/augments/",
        "https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments"
      ]
    },
    "hub_augment_coverage": {
      "value": {
        "hub": 83,
        "jeungba": 239
      },
      "official": false,
      "basis": "증바GG 26.24 증강 239종(프리즘 72·골드 96·실버 71) 대비 허브 83종. 허브는 챔피언 24명 추천 점수가 있는 7종과 참고용 증강을 담은 부분 집합",
      "sources": [
        "https://jeungba.gg/augments/"
      ]
    },
    "tier_definition": {
      "value": "S는 많이 쓰이면서 잘 이기는 증강 (증바GG 기준)",
      "official": false,
      "basis": "허브 augments[].tier 참고 티어 — 커뮤니티 집계 기반",
      "sources": [
        "https://jeungba.gg/augments/"
      ]
    },
    "pick_rate_source": {
      "value": "증바GG 한국 서버 픽률",
      "official": false,
      "basis": "허브 augments[].pick — Riot 공식 수치 아님",
      "sources": [
        "https://jeungba.gg/augments/"
      ]
    },
    "score_scale": {
      "value": {
        "S+": 94,
        "S": 88,
        "A": 80
      },
      "official": false,
      "basis": "허브 gradeOf(score): >=94 S+ · >=88 S · >=80 A · 그 외 B — NEXA 추천",
      "sources": []
    },
    "editorial_score_caveat": {
      "value": "NEXA 추천 · 실경기 표본 없음",
      "official": false,
      "basis": "허브 dataChecked.note — 챔피언 티어·증강 추천 점수·빌드·룬·카운터·증바람 팁은 실경기 승률·표본이 아닌 추천",
      "sources": []
    },
    "champion_scored_augment_count": {
      "value": 7,
      "official": false,
      "basis": "허브 champs[].augScores 키 7종 — 보석 건틀릿·양손잡이·거인 학살자·되풀이·지옥의 전도체·마법 미사일·민병대",
      "sources": []
    },
    "official_patch_augments_missing_in_hub": {
      "value": [
        "아티스트 보호",
        "트럼펫 폭발",
        "갈라진 하늘 업그레이드",
        "원 히트 원더",
        "방출 역장"
      ],
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "26.24 공식 패치 노트가 이름을 적은 증강 9개 중 5개가 허브 83종에 없음 — 허브 증강명·목록이 증바GG 기준이라 공식 표기와 커버리지가 다름"
    },
    "name_mismatch_candidate": {
      "value": "묵직한 한 방",
      "official": true,
      "sources": [
        "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/"
      ],
      "note": "공식 KR 패치 노트 '묵직한 한 방'은 추가 공격력 25%→10%+40 조정 항목. 허브 '묵직한 한 방' 효과는 '공격 속도를 치명타 피해량으로 전환합니다'로 달라 같은 증강인지 대조 필요"
    }
  },
  "augment_stats": {
    "top_pick": [
      {
        "name": "되풀이",
        "pick": 8.0,
        "grade": "골드",
        "tier": "B"
      },
      {
        "name": "보석 건틀릿",
        "pick": 7.3,
        "grade": "프리즘",
        "tier": "C"
      },
      {
        "name": "붐 앤 베이스",
        "pick": 6.1,
        "grade": "골드",
        "tier": "S"
      },
      {
        "name": "벌이다!!!",
        "pick": 5.8,
        "grade": "골드",
        "tier": "S"
      },
      {
        "name": "운명의 무기",
        "pick": 5.4,
        "grade": "골드",
        "tier": "S"
      },
      {
        "name": "축소 엔진",
        "pick": 5.0,
        "grade": "골드",
        "tier": "A"
      },
      {
        "name": "유레카",
        "pick": 4.9,
        "grade": "프리즘",
        "tier": "S"
      },
      {
        "name": "상급 조준경 부착",
        "pick": 4.9,
        "grade": "골드",
        "tier": "B"
      }
    ],
    "s_tier_count": 20,
    "s_tier_by_grade": {
      "프리즘": 9,
      "골드": 7,
      "실버": 4
    },
    "best_aug_counts": {
      "보석 건틀릿": 9,
      "지옥의 전도체": 5,
      "되풀이": 4,
      "양손잡이": 2,
      "거인 학살자": 2,
      "마법 미사일": 2
    }
  },
  "champion_scores": [
    {
      "ko": "애쉬",
      "en": "Ashe",
      "tier": "S+",
      "bestAug": "보석 건틀릿",
      "champScore": 95,
      "grade": "S+",
      "top3": [
        [
          "보석 건틀릿",
          96
        ],
        [
          "양손잡이",
          96
        ],
        [
          "지옥의 전도체",
          92
        ]
      ],
      "mod": "딜 -10% / 가속 -10"
    },
    {
      "ko": "아리",
      "en": "Ahri",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          95
        ],
        [
          "되풀이",
          94
        ],
        [
          "지옥의 전도체",
          91
        ]
      ],
      "mod": "딜 +5% / 받피 -5%"
    },
    {
      "ko": "징크스",
      "en": "Jinx",
      "tier": "S+",
      "bestAug": "양손잡이",
      "champScore": 94,
      "grade": "S+",
      "top3": [
        [
          "양손잡이",
          98
        ],
        [
          "민병대",
          93
        ],
        [
          "거인 학살자",
          91
        ]
      ],
      "mod": "딜 -10% / 받피 +5%"
    },
    {
      "ko": "럭스",
      "en": "Lux",
      "tier": "S",
      "bestAug": "되풀이",
      "champScore": 94,
      "grade": "S+",
      "top3": [
        [
          "되풀이",
          96
        ],
        [
          "보석 건틀릿",
          95
        ],
        [
          "마법 미사일",
          92
        ]
      ],
      "mod": "딜 -15% / 받피 +10%"
    },
    {
      "ko": "루시안",
      "en": "Lucian",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          97
        ],
        [
          "양손잡이",
          92
        ],
        [
          "되풀이",
          90
        ]
      ],
      "mod": "딜 +5% / 가속 +10"
    },
    {
      "ko": "말파이트",
      "en": "Malphite",
      "tier": "S",
      "bestAug": "거인 학살자",
      "champScore": 90,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          93
        ],
        [
          "되풀이",
          90
        ],
        [
          "지옥의 전도체",
          87
        ]
      ],
      "mod": "보정 없음"
    },
    {
      "ko": "브랜드",
      "en": "Brand",
      "tier": "S+",
      "bestAug": "마법 미사일",
      "champScore": 96,
      "grade": "S+",
      "top3": [
        [
          "마법 미사일",
          99
        ],
        [
          "지옥의 전도체",
          95
        ],
        [
          "보석 건틀릿",
          93
        ]
      ],
      "mod": "딜 -10% / 받피 +10%"
    },
    {
      "ko": "카이사",
      "en": "Kaisa",
      "tier": "A",
      "bestAug": "되풀이",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "되풀이",
          94
        ],
        [
          "양손잡이",
          93
        ],
        [
          "보석 건틀릿",
          91
        ]
      ],
      "mod": "딜 +5%"
    },
    {
      "ko": "제이스",
      "en": "Jayce",
      "tier": "A",
      "bestAug": "보석 건틀릿",
      "champScore": 91,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          94
        ],
        [
          "되풀이",
          92
        ],
        [
          "마법 미사일",
          86
        ]
      ],
      "mod": "딜 +5%"
    },
    {
      "ko": "이즈리얼",
      "en": "Ezreal",
      "tier": "A",
      "bestAug": "되풀이",
      "champScore": 92,
      "grade": "S",
      "top3": [
        [
          "되풀이",
          95
        ],
        [
          "마법 미사일",
          91
        ],
        [
          "보석 건틀릿",
          90
        ]
      ],
      "mod": "보정 없음"
    },
    {
      "ko": "문도 박사",
      "en": "DrMundo",
      "tier": "A",
      "bestAug": "거인 학살자",
      "champScore": 87,
      "grade": "A",
      "top3": [
        [
          "거인 학살자",
          92
        ],
        [
          "지옥의 전도체",
          86
        ],
        [
          "민병대",
          84
        ]
      ],
      "mod": "받피 +5% / 회복 -10%"
    },
    {
      "ko": "소나",
      "en": "Sona",
      "tier": "S",
      "bestAug": "지옥의 전도체",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "지옥의 전도체",
          96
        ],
        [
          "되풀이",
          94
        ],
        [
          "민병대",
          88
        ]
      ],
      "mod": "딜 -5% / 회복 -20% / 가속 -20"
    },
    {
      "ko": "미스 포츈",
      "en": "MissFortune",
      "tier": "S+",
      "bestAug": "보석 건틀릿",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          96
        ],
        [
          "되풀이",
          92
        ],
        [
          "민병대",
          90
        ]
      ],
      "mod": ""
    },
    {
      "ko": "케이틀린",
      "en": "Caitlyn",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 91,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          95
        ],
        [
          "되풀이",
          90
        ],
        [
          "마법 미사일",
          88
        ]
      ],
      "mod": ""
    },
    {
      "ko": "베이가",
      "en": "Veigar",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          97
        ],
        [
          "되풀이",
          93
        ],
        [
          "지옥의 전도체",
          90
        ]
      ],
      "mod": ""
    },
    {
      "ko": "카서스",
      "en": "Karthus",
      "tier": "S",
      "bestAug": "지옥의 전도체",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "지옥의 전도체",
          96
        ],
        [
          "보석 건틀릿",
          93
        ],
        [
          "되풀이",
          91
        ]
      ],
      "mod": ""
    },
    {
      "ko": "직스",
      "en": "Ziggs",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 94,
      "grade": "S+",
      "top3": [
        [
          "보석 건틀릿",
          95
        ],
        [
          "되풀이",
          94
        ],
        [
          "마법 미사일",
          92
        ]
      ],
      "mod": ""
    },
    {
      "ko": "바루스",
      "en": "Varus",
      "tier": "S",
      "bestAug": "보석 건틀릿",
      "champScore": 92,
      "grade": "S",
      "top3": [
        [
          "보석 건틀릿",
          94
        ],
        [
          "되풀이",
          92
        ],
        [
          "마법 미사일",
          90
        ]
      ],
      "mod": ""
    },
    {
      "ko": "카타리나",
      "en": "Katarina",
      "tier": "A",
      "bestAug": "지옥의 전도체",
      "champScore": 92,
      "grade": "S",
      "top3": [
        [
          "지옥의 전도체",
          93
        ],
        [
          "보석 건틀릿",
          92
        ],
        [
          "되풀이",
          90
        ]
      ],
      "mod": ""
    },
    {
      "ko": "야스오",
      "en": "Yasuo",
      "tier": "A",
      "bestAug": "양손잡이",
      "champScore": 91,
      "grade": "S",
      "top3": [
        [
          "양손잡이",
          95
        ],
        [
          "민병대",
          90
        ],
        [
          "되풀이",
          89
        ]
      ],
      "mod": ""
    },
    {
      "ko": "티모",
      "en": "Teemo",
      "tier": "S",
      "bestAug": "마법 미사일",
      "champScore": 93,
      "grade": "S",
      "top3": [
        [
          "마법 미사일",
          95
        ],
        [
          "지옥의 전도체",
          93
        ],
        [
          "보석 건틀릿",
          90
        ]
      ],
      "mod": ""
    },
    {
      "ko": "세라핀",
      "en": "Seraphine",
      "tier": "S+",
      "bestAug": "지옥의 전도체",
      "champScore": 94,
      "grade": "S+",
      "top3": [
        [
          "지옥의 전도체",
          95
        ],
        [
          "되풀이",
          94
        ],
        [
          "보석 건틀릿",
          92
        ]
      ],
      "mod": ""
    },
    {
      "ko": "블리츠크랭크",
      "en": "Blitzcrank",
      "tier": "S",
      "bestAug": "되풀이",
      "champScore": 91,
      "grade": "S",
      "top3": [
        [
          "되풀이",
          93
        ],
        [
          "지옥의 전도체",
          90
        ],
        [
          "보석 건틀릿",
          89
        ]
      ],
      "mod": ""
    },
    {
      "ko": "아무무",
      "en": "Amumu",
      "tier": "S",
      "bestAug": "지옥의 전도체",
      "champScore": 92,
      "grade": "S",
      "top3": [
        [
          "지옥의 전도체",
          94
        ],
        [
          "되풀이",
          92
        ],
        [
          "보석 건틀릿",
          90
        ]
      ],
      "mod": ""
    }
  ],
  "augment_reference": [
    {
      "name": "보석 건틀릿",
      "grade": "프리즘",
      "tier": "C",
      "pick": 7.3,
      "cat": "피해량",
      "effect": "스킬에 치명타가 적용되어 45% 증가한 피해를 입히고, 치명타 확률을 25%(+4.5% 주문력) 얻습니다. 원래 치명타가 터지던 스킬에는 적용되지 않습니다."
    },
    {
      "name": "양손잡이",
      "grade": "프리즘",
      "tier": "S",
      "pick": 3.0,
      "cat": "피해량",
      "effect": "기본 공격 시 40%의 피해를 입히고 적중 시 효과를 40%만큼 적용하는 투사체를 발사합니다. 총 공격 속도가 10% 증가합니다."
    },
    {
      "name": "거인 학살자",
      "grade": "프리즘",
      "tier": "S",
      "pick": 2.8,
      "cat": "속도 · 피해량",
      "effect": "크기가 작아져 20%의 이동 속도를 얻으며, 상대가 자신보다 큰 정도에 비례해 챔피언에게 10%~30%의 추가 피해를 입힙니다."
    },
    {
      "name": "지옥의 전도체",
      "grade": "프리즘",
      "tier": "A",
      "pick": 2.2,
      "cat": "피해량 · 속도",
      "effect": "스킬 사용 시 무한히 중첩되는 화상을 3초간 남기고(매초 레벨 비례 + 주문력 1.2% + 추가 공격력 2.8% 마법 피해), 화상이 피해를 줄 때마다 기본 스킬 재사용 대기시간이 0.08초 줄어듭니다."
    },
    {
      "name": "마법 미사일",
      "grade": "골드",
      "tier": "C",
      "pick": 4.3,
      "cat": "피해량",
      "effect": "스킬 피해를 입히면 적중한 적마다 투사체 3개를 발사해, 이동 거리에 따라 최대 각각 최대 체력 1%의 고정 피해를 입힙니다."
    },
    {
      "name": "되풀이",
      "grade": "골드",
      "tier": "B",
      "pick": 8.0,
      "cat": "속도",
      "effect": "스킬 가속이 60 증가합니다."
    },
    {
      "name": "민병대",
      "grade": "실버",
      "tier": "S",
      "pick": 3.7,
      "cat": "속도",
      "effect": "이동 속도가 70% 증가합니다. 피해를 입으면 3초 동안 효과가 멈춥니다."
    }
  ],
  "rules": {
    "score": "scoreOf(champ, name) = champ.augScores[name] (없으면 null)",
    "grade": "gradeOf(score): >=94 S+ · >=88 S · >=80 A · 그 외 B",
    "champ_score": "round(mean(top 3 of champ.augScores))",
    "compare": "3택: 고른 증강 3개의 champ.augScores 점수 내림차순(동점 공동 1위). 점수가 없는 증강은 순위에서 제외. 챔피언이 24명 상세 밖이면 점수 없음(no-basis) → 등급·효과·픽률만",
    "compare_examples": [
      {
        "champ": "애쉬",
        "picks": [
          "보석 건틀릿",
          "양손잡이",
          "되풀이"
        ],
        "scores": [
          96,
          96,
          90
        ],
        "state": "ok",
        "best": [
          "보석 건틀릿",
          "양손잡이"
        ],
        "ties": true,
        "ranked": [
          [
            "보석 건틀릿",
            96
          ],
          [
            "양손잡이",
            96
          ],
          [
            "되풀이",
            90
          ]
        ],
        "note": "보석 건틀릿·양손잡이 96점 공동 1위, 되풀이 90점"
      },
      {
        "champ": "징크스",
        "picks": [
          "양손잡이",
          "보석 건틀릿",
          "되풀이"
        ],
        "scores": [
          98,
          85,
          75
        ],
        "state": "ok",
        "best": [
          "양손잡이"
        ],
        "ties": false,
        "ranked": [
          [
            "양손잡이",
            98
          ],
          [
            "보석 건틀릿",
            85
          ],
          [
            "되풀이",
            75
          ]
        ],
        "note": "양손잡이 98 > 보석 건틀릿 85 > 되풀이 75"
      },
      {
        "champ": "브랜드",
        "picks": [
          "마법 미사일",
          "지옥의 전도체",
          "보석 건틀릿"
        ],
        "scores": [
          99,
          95,
          93
        ],
        "state": "ok",
        "best": [
          "마법 미사일"
        ],
        "ties": false,
        "ranked": [
          [
            "마법 미사일",
            99
          ],
          [
            "지옥의 전도체",
            95
          ],
          [
            "보석 건틀릿",
            93
          ]
        ],
        "note": "마법 미사일 99 > 지옥의 전도체 95 > 보석 건틀릿 93"
      },
      {
        "champ": "럭스",
        "picks": [
          "되풀이",
          "보석 건틀릿",
          "마법 미사일"
        ],
        "scores": [
          96,
          95,
          92
        ],
        "state": "ok",
        "best": [
          "되풀이"
        ],
        "ties": false,
        "ranked": [
          [
            "되풀이",
            96
          ],
          [
            "보석 건틀릿",
            95
          ],
          [
            "마법 미사일",
            92
          ]
        ],
        "note": "되풀이 96 > 보석 건틀릿 95 > 마법 미사일 92"
      },
      {
        "champ": "가렌",
        "picks": [
          "보석 건틀릿",
          "되풀이",
          "민병대"
        ],
        "scores": [
          null,
          null,
          null
        ],
        "state": "no-basis",
        "best": [],
        "ties": false,
        "ranked": [],
        "note": "허브 상세 24챔피언 밖 — 챔피언별 점수가 없어 순위 없이 등급·효과·픽률만"
      }
    ]
  },
  "hash_format": "#tab-mayhem/cmp-<챔피언id>:<증강1>~<증강2>~<증강3> (증강명 URL 인코딩)",
  "hub_elements": [
    "tab-mayhem",
    "tab-augments",
    "aug-grid",
    "aug-count",
    "aug-sort",
    "aug-q",
    "cmp-help",
    "best-rank",
    "best-name",
    "best-score",
    "best-grade",
    "best-why",
    "best-ranklist",
    "cmp-share-url",
    "cmp-build-btn"
  ],
  "hub_functions": [
    "augByName",
    "scoreOf",
    "gradeOf",
    "champScore",
    "compareResult",
    "updateCompare",
    "pickAug",
    "clearAug"
  ],
  "local_storage_keys": [
    "nexa:lol:theme"
  ],
  "source_notes": [
    "증강 이름·등급·효과·픽률·티어는 커뮤니티 자료(증바GG 등) 26.24 한국 서버 표기 대조 값이고, 챔피언별 추천 점수는 NEXA 추천(실경기 표본 없음)입니다. 공식 1차 문서로 확인한 것은 26.24 패치 노트의 증강 9개 변경뿐입니다.",
    "허브 83종은 증바GG 239종(26.24)의 부분 집합이고, 공식 26.24 패치 노트가 이름을 적은 증강 5개(아티스트 보호·트럼펫 폭발·갈라진 하늘 업그레이드·원 히트 원더·방출 역장)가 허브에 없습니다. 독립 페이지는 '허브 83종 기준'을 밝혀야 합니다.",
    "허브 '묵직한 한 방'의 효과 문구가 공식 KR 패치 노트 항목과 달라 이름 대조가 필요합니다(같은 증강인지 미확인).",
    "데이터 확인일은 2026-12-26이고 26.24는 2026년 마지막 패치입니다. 12-26 현재까지 새 패치가 없어 26.24 데이터가 최신 기준입니다."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 099A-FAQ:lol-aram-augment-tier -->
```json
[
  {
    "q": "증바람 증강 티어는 무엇을 기준으로 하나요?",
    "a": "증바람(아수라장) 증강 83종에 프리즘·골드·실버 등급과 S~D 참고 티어, 한국 서버 픽률을 붙였습니다. 티어와 픽률은 공개 증강 자료의 26.24 한국 서버 표기를 대조한 값이며 Riot 공식 승률이 아닙니다. 가장 많이 고른 증강은 되풀이(8.0%), 보석 건틀릿(7.3%)입니다.",
    "official": false,
    "sources": [
      "https://jeungba.gg/augments/",
      "https://arammayhem.com/ko-kr/augments/",
      "https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "증강 3택 비교 점수는 어떻게 매기나요?",
    "a": "게임에 뜬 증강 3개를 넣으면 챔피언별 NEXA 추천 점수로 순위를 매깁니다. 예를 들어 애쉬에서 보석 건틀릿 96점, 양손잡이 96점, 되풀이 90점이면 보석 건틀릿과 양손잡이가 공동 1위입니다. 점수는 실경기 승률이 아닌 추천입니다.",
    "official": false,
    "basis": "NEXA 추천 점수(실경기 표본 없음) — 허브 compareResult()·scoreOf()",
    "sources": [
      "https://jeungba.gg/augments/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "챔피언별 1순위 증강은 무엇인가요?",
    "a": "허브 상세 24챔피언의 1순위는 보석 건틀릿 9명, 지옥의 전도체 5명, 되풀이 4명, 양손잡이·거인 학살자·마법 미사일이 각 2명입니다. 징크스는 양손잡이(98점), 럭스는 되풀이(96점), 브랜드는 마법 미사일(99점)이 1순위입니다.",
    "official": false,
    "basis": "허브 champs[].bestAug·augScores — NEXA 추천",
    "sources": [
      "https://jeungba.gg/augments/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "26.24 패치는 어떤 증강을 바꿨나요?",
    "a": "Riot 26.24 패치 노트(2026-12-08, 2026년 마지막 패치)는 아수라장 증강 9개를 조정했습니다. 궁극의 히드라·전부 다 무너뜨려·거인의 결의·묵직한 한 방은 하향·조정, 아티스트 보호·갈라진 하늘 업그레이드는 상향, 방출 역장과 원 히트 원더는 효과가 바뀌었습니다.",
    "official": true,
    "sources": [
      "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/",
      "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "챔피언이 24명 밖이면 비교가 안 되나요?",
    "a": "챔피언별 추천 점수는 24명에게만 있고, 그 밖의 챔피언은 증강별 점수가 없어 순위를 매기지 않습니다. 이때는 등급·효과·픽률만 나란히 보여 줍니다. 점수가 매겨진 증강도 7종뿐이라 나머지 증강은 어느 챔피언에게도 점수가 없습니다.",
    "official": false,
    "basis": "허브 compareResult() no-basis 분기 · champs[].augScores 7종",
    "sources": [
      "https://jeungba.gg/augments/"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 2)**

- 허브 83종은 증바GG 26.24 증강 239종의 부분 집합입니다. 공식 26.24 패치 노트가 이름을 적은 증강 9개 중 5개(아티스트 보호·트럼펫 폭발·갈라진 하늘 업그레이드·원 히트 원더·방출 역장)가 허브에 없습니다. 독립 페이지는 “허브 83종 기준”을 밝히고, 전 증강 확장은 후속 작업으로 둡니다.
- 공식 패치 노트의 ‘묵직한 한 방’(추가 공격력 25%→10%+40)과 허브 ‘묵직한 한 방’의 효과 문구(공격 속도를 치명타 피해량으로 전환)가 달라, 같은 증강인지 대조가 필요합니다.
- 챔피언 티어·증강 추천 점수·1순위 증강은 NEXA 추천이며 실경기 표본이 없습니다. 허브가 이미 그렇게 표시합니다.

### 1.5 확장 SSOT 제안 (`data/game-data/<slug>/`)

현재 `scripts/game_data.py`는 `meta`·`characters`·`attributes`(필수)와 `bosses`·`missions`·`facts`(선택)만 허용하고 `data/game-data/`에는 `silver-palace` 1종만 있습니다. 두 후보 모두 이번 범위에서는 허브 인라인 블록을 그대로 SSOT로 씁니다.

- **메이플스토리**: `bosses.json`에 `{n, d, lv, v, max?, cyc?}` 56행과 가격 `official` 플래그(48종 true / 8종 false)를 옮기려면 `game_data.py`에 `bosses` 스키마 확장이 필요합니다(공통 파일 — 범위 밖). 지금은 허브 `#maple-data`의 `bosses`가 SSOT입니다.
- **LoL**: `augments.json`(83행: name·grade·tier·pick·cat·effect)과 `champ_aug_scores.json`(24명 × 7종)을 옮기는 것보다, 렌더러가 허브 `#lol-data`를 읽는 현재 방식이 중복을 줄입니다. 렌더러 상수(등급 임계값 94·88·80)만 새 페이지 코드에 둡니다.

### 1.6 페이지가 생겼을 때의 SEO·동선 설계 메모(공통 담당용)

1. `tool-pages.json`에 위 선언을 `status: draft`로 먼저 넣고, 렌더러(`maplestory-boss-crystal-calculator`·`lol-aram-augment-tier`)와 `scripts/tool_content.py` 등록서가 생기면 `published`로 올립니다(098-B와 같은 방식). `published`인데 `content`가 없으면 빌드가 중단됩니다.
2. 초기 HTML에 **계산식·가격표(상위·주요 행)·예시·FAQ·확인일**을 정적으로 싣고, 화면 계산은 허브와 같은 식(`computeBoss()` / `compareResult()`)을 씁니다. 데이터를 복사하지 않고 원본에서 빌드 시 생성합니다.
3. 구조화 데이터: `WebApplication`(dateModified=2026-12-24) + `BreadcrumbList` + `FAQPage`(화면 FAQ와 같은 문장).
4. 허브 `#tab-boss`/`#tab-augments`로 가는 CTA와 허브 내부링크 자동 주입을 그대로 쓰고, LoL은 3택 비교기(`/lol/#tab-mayhem`)와 서로 링크합니다. 메이플은 스타포스 계산기(`/maplestory/#tab-starforce`)와 관련 링크로 잇습니다.
5. 갱신: 결정석 가격·판매 한도·패치(26.24 → 27.1)가 바뀌면 `checked_at`·`updated`와 본문 확인일을 함께 갱신합니다. LoL은 26.24가 2026년 마지막 패치라 27.1 전까지 데이터 고정입니다.

---

## 2. `2026-12-24 KST` 최신성·쿠폰 점검

### 2.1 14개 게임 쿠폰·임박 만료 표 (확인일 2026-12-24, 12:00 KST 기준)

`site/static/js/nexa-shared-data.js` 스냅샷은 `2026-12-21 16:00 KST`(활성 37건 · 만료 기록 37건, 코드 보유 5게임: 실버 팰리스·원신·명조·스타레일·포켓몬 챔피언스)이며 이 PR은 이 파일을 수정하지 않았습니다. 12-24 확인 결과는 아래와 같습니다.

| 게임 | 코드 데이터 | 12-24 확인 결과 | 임박 만료 | 신규(12-23~24) | 출처(확인일 12-24) |
|---|---|---|---|---|---|
| 실버 팰리스 | 공용(제보 6) | 공식 발표 코드 없음(매체·추적기 보고 6건, `SILVERPALACESPB` 판정 갈림) · 변동 없음 | 없음 | 없음 | gamesradar·gametrends 추적기 |
| 원신 | 공용(공식 8·제보 12) | 공식 확인 8건 유지(추적기 12-24 09:00 KST 집계와 동일) | **`PJ2KEBRAYSRM` 2026-12-29 (D-5)** · `TSARITSASCALLTOARMS` 2027-01-16 00:59 | 없음 | gamevika(12-24)·공식 공지 `genshin.hoyoverse.com/ko/news/detail/167688` |
| 명조 | 공용(공식 1·제보 1) | 상시 `WUTHERINGGIFT` 1건 + 판정 갈림 `DVME2MOHOQJT` · 4.0(12-22) 이후 글로벌 신규 코드 없음(중국 서버 한정 `ABBYANDAPPLE` 제외) | 없음 | 없음 | wuwabase(12-24 갱신)·wuwa.uk |
| 붕괴: 스타레일 | 공용(공식 5·제보 3) | 기존 공식 5건 유지 | 없음 | **`STARRAILZZERO`** (12-23, HoYoLAB 공식 게시물 · 스타레일×ZZZ 콜라보 · 만료일 미표기) | `hoyolab.com/article/47913275`(공식 계정)·gachafeed(12-24 03:03 UTC) |
| 포켓몬 챔피언스 | 공용(제보 1) | 제보 `10M1NTRNR`(퀵 쿠폰 100장, 공식 웹 출처 미확인) | **`10M1NTRNR` 2026-12-31 (D-7, 일부 12-30 표기)** | 없음 | Serebii 시리얼 코드 |
| 리그 오브 레전드 | 없음 | 공개 리딤코드 제도 없음(RP 선불 코드만) | 없음 | 없음 | Riot `shop.riotgames.com/redeem` |
| 전략적 팀 전투 | 없음 | 공개 리딤코드 제도 없음(RP 지갑 공유) | 없음 | 없음 | Riot TFT 지원(선불 코드 문서) |
| 메이플스토리 | 없음 | PC 본편 공개 리딤코드 없음. 공식 쿠폰 7건은 방치형 **메이플 키우기** 전용(`THANKYOUALL` ~2027-01-27 · `1STANN1V` ~2027-02-04 · `30/60/80/98/100LVCOUPON`) — 30일 내 만료 0건 | 없음 | 없음 | 프리GO 쿠폰 집계(공식 원문 링크) |
| ARC Raiders | 없음 | 공개 프로모 코드 없음 · CORSAIR 제품 동봉 단일 코드(등록 2027-11-01까지) · 진행 중 Twitch Drops 없음(12-07) | 없음 | 없음 | mgame.gg 코드 가이드(12-08)·TechPowerUp 보도(10-29) |
| 슬레이 더 스파이어 2 | 없음 | 리딤코드 없음(프리미엄 게임, 추적기 활성 0건) | 없음 | 없음 | guides.wiki 추적기 |
| GTA 6 | 없음 | 게임 리딤코드 없음(콘솔 활성화 키만) · Twitch Drops(11-19~11-30)·Kick Sunset Reward(~12-07 보도) 모두 종료 | 없음 | 없음 | gta-6-codes.com 팬 가이드(12-07 확인) |
| ANANTA | 없음 | 출시 전 — 공식 리딤코드 없음 | 없음 | 없음 | — |
| 팰월드 모바일 | 없음 | 출시 전 — 공식 리딤코드 없음 | 없음 | 없음 | — |
| PUBG: DED.NET | 없음 | 출시 전 — 공식 리딤코드 없음 | 없음 | 없음 | — |

- **임박 만료 2건 요약**: 원신 `PJ2KEBRAYSRM`(원석 60·모험가의 경험 5, 공식 확인, 만료 2026-12-29 — 추적기 다수가 12-29, 일부 12-30 표기)과 포켓몬 챔피언스 `10M1NTRNR`(퀵 쿠폰 100장, 제보, 만료 2026-12-31). 두 코드 모두 공용 데이터에 이미 임박으로 잡혀 있어 이번 PR에서 바꿀 것은 없습니다.
- **신규 1건 요약**: 스타레일 `STARRAILZZERO` — HoYoLAB 스타레일 공식 계정 게시물(12-23)에 “Redemption Code: STARRAILZZERO”로 실렸습니다. 보상은 추적기 표기로 여행 가이드 ×3·Fluffy Multi-Functional Fan Glowstick ×2, 이벤트 마감 12/30 22:59(UTC+8)이며 **코드 만료일은 공식 게시물에 없습니다**. 공용 데이터(12-21 스냅샷)에 아직 없어 2.4에 반영을 권고합니다(이 PR 파일 수정 금지).
- **메이플스토리 구분 주의**: 검색에서 나오는 “메이플스토리 쿠폰 7개”는 PC 메이플스토리가 아니라 방치형 별도 게임 `메이플 키우기(MapleStory: Idle RPG)` 전용입니다. NEXA 메이플스토리 허브 코드 데이터에 넣으면 잘못된 ‘공식 확인’ 표시가 되므로 넣지 않았습니다.

### 2.2 주요 패치 핫픽스 공지 점검 (확인일 2026-12-24)

| 게임 | 최신 버전 | 적용 | 이후 추가 핫픽스·긴급 수정 | 근거 |
|---|---|---|---|---|
| 메이플스토리 | `1.2.422(4)` | 2026-12-22 21:51 KST (마이너버전(4), 메카닉 스킬 오류) | **없음** — 12-24 공식 공지 목록 최신 항목은 12-23 16:00~16:10 메이플 옥션 서버점검뿐(게임 패치 아님). 12-18 마이너(2)·12-22 마이너(3)·12-22 마이너(4)까지가 12-17 `1.2.422` 이후 패치 | 공식 `150701`(12-22 마이너(4))·공지 목록 `News/Notice/All?page=1`·`150706`(12-23 옥션 점검) |
| 명조 | `4.0` | 2026-12-22 (점검 05:00~12:00) | **확인된 것 없음** — 4.0 업데이트 안내(12-22) 이후 12-23~24 추가 핫픽스·긴급 수정 공지가 확인되지 않음 | 공식 영문 4.0 패치노트(12-21, `/en/main/news/detail/6037`)·네이버 라운지 4.0 안내·wuwabase 뉴스(12-24 갱신). 공식 KR 뉴스 본문은 JS 렌더링으로 직접 열람 제한 |
| 붕괴: 스타레일 | `4.8` | 2026-12-23 07:00 KST (점검 5시간) | **없음** — 공식 공지 목록(12-24 조회) 최신 항목은 `4.8 버전 「필름에서 온 여행객」 버전 업데이트 안내`(12-23)뿐 | 공식 공지 목록 `hsr.hoyoverse.com/ko-kr/news?type=notice`·`/ko-kr/news/168353` |

- 메이플스토리 허브(`data_meta.patch.current = 1.2.422(4)`, `checked 2026-12-23`)는 12-24 기준과 일치합니다.
- 명조·스타레일 허브의 4.0/4.8 기준(확인 12-23 대조)은 12-24에도 그대로 유효합니다(새 패치 공지 없음).

### 2.3 기계 판독용 점검 데이터

<!-- 099A-DATA:coupon-audit -->
```json
{
  "checked_at": "2026-12-24",
  "checked_at_kst": "2026-12-24 12:00 KST",
  "shared_data_snapshot": {
    "file": "site/static/js/nexa-shared-data.js",
    "verified_date": "2026-12-21",
    "verified_at": "2026-12-21 16:00 KST",
    "active_total": 37,
    "expired_total": 37,
    "code_games": [
      "silver",
      "genshin",
      "wuwa",
      "starrail",
      "pokemon"
    ],
    "not_modified_by_this_pr": true
  },
  "games": [
    {
      "slug": "silver-palace",
      "label": "실버 팰리스",
      "state": "released",
      "in_code_store": true,
      "active_official": 0,
      "reported_active": 6,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "공식 발표 코드 없음(매체·추적기 보고 6건만, SILVERPALACESPB는 판정 갈림). 12-21 스냅샷 유지 — 12-24 신규·임박 만료 없음.",
      "sources": [
        "https://www.gamesradar.com/games/action-rpg/silver-palace-codes/",
        "https://gametrends.co.kr/silver-palace-codes/"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "genshin",
      "label": "원신",
      "state": "released",
      "in_code_store": true,
      "active_official": 8,
      "reported_active": 12,
      "near_expiry": [
        {
          "code": "PJ2KEBRAYSRM",
          "expire": "2026-12-29",
          "d_day": "D-5",
          "status": "official"
        }
      ],
      "new_on_1224": [],
      "summary": "공식 확인 8건 유지(추적기 12-24 09:00 KST 집계와 동일). 임박 만료 PJ2KEBRAYSRM(원석 60) 2026-12-29 — 추적기 다수가 12-29, 일부 12-30 표기. TSARITSASCALLTOARMS는 2027-01-16 00:59까지. 12-24 신규 코드 없음.",
      "sources": [
        "https://gamevika.com/ko/genshin/codes",
        "https://genshin.hoyoverse.com/ko/news/detail/167688"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "wuwa",
      "label": "명조",
      "state": "released",
      "in_code_store": true,
      "active_official": 1,
      "reported_active": 1,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "상시 WUTHERINGGIFT 1건(공식) + 판정 갈림 DVME2MOHOQJT(제보). 4.0(12-22) 이후 글로벌 신규 코드 없음 — 팬 집계 12-24 갱신도 '1개 사용 가능, 기간 한정 코드 없음'. 중국 서버 한정 ABBYANDAPPLE은 글로벌 데이터에서 제외.",
      "sources": [
        "https://wuwabase.com/codes/",
        "https://wuwa.uk/ko/articles/redeem-codes"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "starrail",
      "label": "붕괴: 스타레일",
      "state": "released",
      "in_code_store": true,
      "active_official": 5,
      "reported_active": 3,
      "near_expiry": [],
      "new_on_1224": [
        {
          "code": "STARRAILZZERO",
          "status": "official",
          "source": "https://www.hoyolab.com/article/47913275",
          "discovered": "2026-12-23",
          "reward": "여행 가이드 ×3 · Fluffy Multi-Functional Fan Glowstick ×2 (추적기 표기 — 공식 게시물에는 보상 미표기)",
          "expires": null,
          "note": "HoYoLAB 스타레일 공식 계정 게시물에 'Redemption Code: STARRAILZZERO' 명시(스타레일×젠레스 존 제로 콜라보). 이벤트 마감 12/30 22:59(UTC+8), 코드 만료일 미표기. nexa-shared-data.js(12-21 스냅샷)에 미반영"
        }
      ],
      "summary": "신규 공식 게시 코드 STARRAILZZERO(12-23, 스타레일×ZZZ 콜라보). 기존 공식 5건·판정 갈림 3건 유지. 임박 만료 없음.",
      "sources": [
        "https://www.hoyolab.com/article/47913275",
        "https://gachafeed.moe/ko/hsr/codes/"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "pokemon",
      "label": "포켓몬 챔피언스",
      "state": "released",
      "in_code_store": true,
      "active_official": 0,
      "reported_active": 1,
      "near_expiry": [
        {
          "code": "10M1NTRNR",
          "expire": "2026-12-31",
          "d_day": "D-7",
          "status": "reported"
        }
      ],
      "new_on_1224": [],
      "summary": "제보 코드 10M1NTRNR(퀵 쿠폰 100장) 1건 — 공식 웹 출처 미확인(096-A에서 reported로 분류). 만료 2026-12-31(일부 표기 12-30), 12-24 신규 없음.",
      "sources": [
        "https://www.serebii.net/pokemonchampions/serialcode.shtml"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "lol",
      "label": "리그 오브 레전드",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "공개 리딤코드 제도 없음 — Riot은 지역·화폐 제한 RP 선불 코드만 판매(shopt.riotgames.com/redeem). 12-24 신규 없음.",
      "sources": [
        "https://shop.riotgames.com/redeem"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "tft",
      "label": "전략적 팀 전투",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "공개 리딤코드 제도 없음 — LoL과 RP 지갑을 공유하는 Riot 선불 코드만 존재. 12-24 신규 없음.",
      "sources": [
        "https://support-teamfighttactics.riotgames.com/hc/en-us/articles/48753833328531-Prepaid-Cards-Cash-Codes-Content-Codes"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "maplestory",
      "label": "메이플스토리",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "PC 본편 공개 리딤코드 없음. 공식 확인 쿠폰 7건은 방치형 '메이플 키우기(MapleStory: Idle RPG)' 전용(THANKYOUALL ~2027-01-27, 1STANN1V ~2027-02-04, 30/60/80/98/100LVCOUPON) — 30일 내 만료 0건. 12-24 신규 없음.",
      "sources": [
        "https://freego.day/games/maple/coupons"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "arc-raiders",
      "label": "ARC Raiders",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "공개 프로모 코드 없음. CORSAIR 제휴 제품 동봉 단일 사용 코드(등록 2027-11-01까지). Twitch Drops 진행 중 캠페인 없음(12-07 집계). 12-24 신규 없음.",
      "sources": [
        "https://arc-raiders.mgame.gg/guides/codes",
        "https://www.techpowerup.com/354264/corsair-marks-teams-up-with-embark-studios-for-new-arc-raiders-products"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "sts2",
      "label": "슬레이 더 스파이어 2",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "리딤코드 없음(프리미엄 게임 — 추적기 활성 코드 0건). 12-24 신규 없음.",
      "sources": [
        "https://guides.wiki/gift-codes/Slay%20the%20Spire%202"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "gta-6",
      "label": "GTA 6",
      "state": "released",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "게임 리딤코드 없음(PS5·Xbox 활성화 키만). 코드형 프로모션은 Twitch Drops(11-19~11-30 종료)와 Kick Sunset Reward(보도 기준 ~12-07)로 모두 종료. 12-24 신규 없음.",
      "sources": [
        "https://gta-6-codes.com/"
      ],
      "checked": "2026-12-24"
    },
    {
      "slug": "ananta",
      "label": "ANANTA",
      "state": "upcoming",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "출시 전 타이틀 — 공식 리딤코드 없음(사전예약 보상은 코드형 아님).",
      "sources": [],
      "checked": "2026-12-24"
    },
    {
      "slug": "palworld-mobile",
      "label": "팰월드 모바일",
      "state": "upcoming",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "출시 전 타이틀 — 공식 리딤코드 없음.",
      "sources": [],
      "checked": "2026-12-24"
    },
    {
      "slug": "dednet",
      "label": "PUBG: DED.NET",
      "state": "upcoming",
      "in_code_store": false,
      "active_official": 0,
      "reported_active": 0,
      "near_expiry": [],
      "new_on_1224": [],
      "summary": "출시 전 타이틀 — 공식 리딤코드 없음.",
      "sources": [],
      "checked": "2026-12-24"
    }
  ],
  "hotfix": {
    "checked_at": "2026-12-24",
    "maplestory": {
      "current": "1.2.422(4)",
      "applied_at": "2026-12-22 21:51 KST",
      "later_patch_found": false,
      "later_notices": [
        {
          "date": "2026-12-23",
          "title": "[점검완료] 12/23(수) 메이플 옥션 서버점검 (16:00~16:10)",
          "url": "https://maplestory.nexon.com/News/Notice/All/150706"
        }
      ],
      "note": "1.2.422 마이너버전(4)(12-22 21:51) 이후 게임 패치·핫픽스 공지 없음 — 12-24 공지 목록 최신 항목은 12-23 옥션 서버점검(16:00~16:10)뿐",
      "sources": [
        "https://maplestory.nexon.com/News/Notice/All?page=1",
        "https://maplestory.nexon.com/news/notice/inspection/150701"
      ]
    },
    "wuwa": {
      "current": "4.0",
      "applied_at": "2026-12-22 (점검 05:00~12:00)",
      "later_hotfix_found": false,
      "note": "4.0 업데이트 이후 12-23~24 추가 핫픽스·긴급 수정 공지 확인되지 않음. 공식 KR 뉴스 본문은 JS 렌더링으로 외부 열람이 제한돼 팬 집계(12-24 갱신)·네이버 라운지 공지·공식 영문 4.0 패치노트(12-21)로 대조",
      "limits": "공식 게임 내 공지·로그인 전용 게시물 미열람",
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/6037",
        "https://wuwabase.com/updates/news/4-0-launch/",
        "https://game.naver.com/lounge/WutheringWaves/board/detail/8612010"
      ]
    },
    "starrail": {
      "current": "4.8",
      "applied_at": "2026-12-23 07:00 KST (점검 5시간)",
      "later_hotfix_found": false,
      "note": "공식 공지 목록(12-24 조회) 최신 항목은 '4.8 버전 버전 업데이트 안내'(12-23) — 이후 핫픽스·긴급 수정 공지 없음",
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news?type=notice",
        "https://hsr.hoyoverse.com/ko-kr/news/168353"
      ]
    }
  }
}
```

### 2.4 공용 데이터 반영 권고 (이 PR은 `nexa-shared-data.js` 수정 금지 — 담당자 반영)

1. **스타레일 `STARRAILZZERO` 추가 권고**: `s: "official"`, `src: "https://www.hoyolab.com/article/47913275"`, `note`에 “12-23 HoYoLAB 공식 계정 게시(스타레일×젠레스 존 제로 콜라보) · 보상은 추적기 표기(여행 가이드 ×3·Fluffy Multi-Functional Fan Glowstick ×2) · 이벤트 12/30 22:59(UTC+8) · 코드 만료일 미표기 · 12-24 확인”을 적고 `ends`는 비웁니다. 공식 게시물에 보상·만료일이 없으므로 보상 문구는 “추적기 표기”로 분리해야 합니다.
2. **원신 `PJ2KEBRAYSRM`**: 만료 2026-12-29(D-5) — 12-24 추적기 집계는 활성 유지. 12-29 경과 시 자동 만료 강등 로직이 처리합니다(수동 변경 불필요).
3. **포켓몬 `10M1NTRNR`**: 제보 유지·만료 2026-12-31 — 12-31 경과 시 자동 강등. 공식 웹 출처는 12-24에도 확인되지 않았습니다.
4. **변경 없음**: 실버 팰리스·명조·스타레일 기존 코드·`VERIFIED_DATE`(12-21)는 12-24 확인에서 변동이 없어 갱신 불필요합니다. 갱신은 담당자가 다음 배치에서 `VERIFIED_DATE`·`VERIFIED_AT`와 함께 처리합니다.

---

## 3. 검증 결과

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 · 오류·경고 0 (빌드 후 `dist/`는 HEAD로 원복 — 커밋에 `dist` 변경 없음) |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 114개 · HTML 145개) |
| `python3 -W error tests/run_js_tests.py` | **통과** (`모든 스크립트 동작 확인`) |
| `python3 tests/099a/test_099a_seo_data.py` | **395 passed · 0 failed** (문서 JSON 블록 6종·허브 SSOT 대조·가격 56종·예시 재계산·증강 83종·3택 비교 재계산·14개 게임 쿠폰/핫픽스 점검) |
| 변경 파일 | `docs/099a-next-seo-data.md`(신규) · `tests/099a/test_099a_seo_data.py`(신규) 2개뿐 — `data/tool-pages.json`·`site/**`·`scripts/**`·`dist/**` 무수정 |

---

## 4. 미검증·범위 밖 항목

- **로그인 전용 공지**: 게임 내 공지·로그인 후 공개 게시물은 열람하지 못했습니다. 명조 공식 한국어 뉴스 본문은 JS 렌더링으로 외부에서 읽지 못해 영문 공식 패치노트·네이버 라운지·팬 집계로 대조했습니다.
- **공식 1차 문서 미확보 수치**: 메이플 결정석 8종 가격(익스트림 림보·발드릭스 등)·처치 12종 제한·7일 1회·월간 주기·보스 최대 인원, LoL 증강 이름·등급·티어·픽률과 추천 점수는 `official: false`로 표시했습니다.
- **검색량 수치**: 키워드 도구·서치 콘솔 미연결로 두 후보의 월간 검색량은 미확인(정성 판단).
- **화면 렌더링**: 초안만 있어 페이지·스크린샷·390/1280 폭·콘솔 에러 검증은 미시행입니다.
- **게임 내 실측**: 메이플스토리 보스 UI의 결정석 표시·최대 인원, LoL 아수라장 인게임 증강 3택 화면 표기는 직접 확인하지 않았습니다.
- **증강 커버리지**: 허브 83종은 증바GG 239종의 부분 집합이고 공식 26.24 패치 노트 변경 증강 5종이 허브에 없습니다. 공식 KR 명칭과 허브 명칭이 다른 항목(‘묵직한 한 방’)도 대조가 남았습니다.
- **코드 제도가 없는 게임(LoL·TFT·메이플 PC·ARC Raiders·스파이어 2·GTA 6·출시 전 3종)**: 공개 리딤코드가 없다는 확인은 공식 페이지·추적기 조회 기준이며, 비공개 제휴 코드·기간 한정 이벤트를 전부 배제할 수는 없습니다.
- **뮤즈 099-B 병렬 작업**: `site/extra/*`·`nexa-shared-data.js`를 건드리지 않아 충돌 0입니다.
