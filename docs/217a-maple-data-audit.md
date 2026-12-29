# 217-A Queue 3 — 메이플스토리 사전 데이터 감사 & ARC 한글명 통합검색 편입 검토 (읽기 전용)

- 기준 커밋: `origin/source` `c68f02b197dc2b550e699f1dccbe249318312ca9` (PR #377 병합본)
- 작업 브랜치: `feat/217a-q3-maple-audit-and-arc-search-review`
- 감사일: 2026-12-29 (KST)
- 성격: **읽기 전용 사전 감사** — 코드·`data/**`·`scripts/**`·`site/**`·`tests/**`·`dist/**`·`BUGS/CHANGELOG/HANDOFF`·워크플로 수정 0건. **이 문서 1개만 추가한다.**
- 참고: 217-A Queue 1·2의 Draft PR **#379** (`feat/217a-arc-data-ssot-and-skills`, HEAD `2447ce6`)은 읽기 전용으로만 대조했다(브랜치에 push하지 않음). PR #379 쪽 값은 기준 커밋과 구분해 표시한다.
- 원칙: 저장소 실측 + 2026-12-29 공식 홈페이지·공식 가이드·NEXON Open API 조회로 확인한 값만 적는다. **추측 수치 0건.** 공식으로 확인되지 않은 값은 "커뮤니티/미확인"으로 표시한다.

---

## 0. 한눈에 보기

| 항목 | 결론 |
|---|---|
| ARC 한글명 82항목 | 데이터 `loadout-compare-v2.json`의 **82항목 = 무기 26 · 방패 3 · 증강 10 · 파츠 10 · ARC 적 26 · 맵 7** (맵 7 포함). 브리프의 "82종 + 맵 7종"은 맵 7이 이중 계산된 표현이다(`ko_audit.scope` 실측). `ko` 채움 82/82, 내부 중복 0. |
| 통합검색 편입 | 현재 **749건 · 9/9 소스** → 82항목 편입 시 **831건(+10.9%) · 10소스**. 신규 ID 충돌 0. 다만 기존 749건과 **정확 일치 충돌 1건**: ARC 적 `Queen`/`퀸` ↔ LoL 챔피언 `Quinn`/`퀸` (머지 시 `퀸`·`ㅋ` 검색 1위가 ARC `queen`으로 바뀜). 계약·테스트 고정값(`UNIFIED_GAMES`·`UNIFIED_TYPES`·749/9소스)을 함께 갱신해야 한다. |
| `tests/149a_meta` | `origin/source`: **5 failed / 47 passed** (ARC 몫은 `test_maps_and_resources` 1건 — 데이터 맵 `ko` 5건 구값). PR #379 `2447ce6`: `TestArcLoadoutCompareV2`는 **7 passed / 1 failed** — `test_maps_and_resources` **PASS**(maps[].ko 7/7 공식명 동기화), 대신 `test_header`가 **새로 FAIL**(`patch_version` 2.12.0 ≠ 테스트 고정 2.11.0). 전체는 여전히 5 failed / 47 passed(나머지 4건은 ARC와 무관). |
| 메이플 자산 | 허브 1페이지(`site/extra/maplestory/index.html`, 150,128 B)에 `#maple-data`(bosses 56·jobs 15·routine 9·patch)와 스타포스 인라인 SSOT(BASE 30행·DIV·STATS)가 있고, 도구 페이지 2종·가이드 1편·데이터 문서 2개(`docs/099a`, `docs/105b`)·테스트 다수가 연결된다. |
| 메이플 빈틈 | ① 헤더 패치 표기 `1.2.422(4)`(12-22) vs 공식 최신 **`1.2.422(5)`(12-26, 힐데 프리아 데미지 오류 수정)** → 표기 1마이너 뒤 ② 결정석 8종·스타포스 10~14성 확률·비용 공식·스탯표·스타캐치 유지/파괴 분배식은 **공식 문서 없음(커뮤니티 기준)** ③ 이미 공식 가이드로 확인되는 사실 5건(주간 처치 12·목요일 0시 초기화·파티 분할·같은 보스 7일 1회·검은 마법사 월간)이 아직 `official:false` ④ 주간 숙제 체크리스트는 **공식 출처 메타·문서 블록·테스트 0**이고 `nexa:maple:routine`에 **일일/주간 자동 초기화 로직 없음** ⑤ 문구 불일치 2건(몬스터파크 "캐릭 하루 7회"→공식 "월드 기준", `boss_max_party` 문서 "28종" vs 허브 실제 **30종**). |

---

# 1부. ARC Raiders 한글명 82항목 — 통합검색 편입 가능성·충돌 검토

## 1.1 대상 데이터와 82항목 구성 (실측)

| 위치 | 실측 | 비고 |
|---|---|---|
| `data/games/arc-raiders/loadout-compare-v2.json` (기준 `c68f02b`) | 90,880 B · `patch_version 2.11.0` · `patch_checked_at 2026-12-22` | 읽기 전용 참고 |
| 같은 파일 PR #379 (`2447ce6`) | 118,187 B · `patch_version 2.12.0` · `patch_checked_at 2026-12-29` · `maps[].ko` 5건 공식명 동기화 · `ko_audit.resolved` 5건 추가 | 읽기 전용 대조 |
| `data/games/arc-raiders/skill-tree.json` (PR #379 신규) | 3트리·48노드(`ko_verified 0`, `ko_unverified 48`) | 이번 82항목 검토 범위 밖 |

**82항목 구성** — `ko_audit.scope` 와 `ko_audit.counts` 실측(기준·PR #379 동일):

| 분류 | 수 | `ko` 채움 | 대표 예 | `ko` 근거 등급(202-A 감사) |
|---|---:|---:|---|---|
| 무기 `weapons[]` | 26 | 26 | Kettle→케틀 · Ferro→페로 · Anvil→앤빌 | 공식 FAQ·패치 노트·위키·OP.GG·인벤 대조 26/26 |
| 방패 `catalogs.shields[]` | 3 | 3 | Light/Medium/Heavy → 경량/준중량/중량 실드 | 나무위키·OP.GG·공식 FAQ |
| 증강 `catalogs.augments[]` | 10 | 10 | Looting Mk.1 → 노획 마크 1 | 나무위키·OP.GG |
| 파츠 `catalogs.parts[]` | 10 | 10 | Extended Barrel II → 확장형 총열 II | 나무위키·OP.GG·Raider Tools |
| ARC 적 `arc_enemies[]` | 26 | 26 | Wasp→와스프 · Queen→퀸 | NEXON 공식 뉴스·패치 노트 + 나무위키 |
| 맵 `maps[]` | 7 | 7 | Dam Battlegrounds→댐 전장 … Pendola Pass→펜돌라 고개 | NEXON 공식 `arcraiders.nexon.com/ko-KR/game/arc` 7/7 |
| **합계** | **82** | **82 (100%)** | | |

- 기준 커밋에서는 맵 `ko` 5건이 구값(`묻힌 도시`·`스페이스포트`·`푸른 관문`·`리븐 타이즈`·`펜돌라 패스`)이고 공식명은 `ko_official`에만 있다. PR #379가 `ko`를 공식명 7/7로 맞췄다(`ko_audit.resolved` 5건).
- **허브 화면과의 차이**(216-A 실측): 허브 `#arc-data`는 weapons `ko` 26/26 · maps `ko` 7/7(공식명)이지만 **ARC 적 `ko` 0/26**이고, 증강·방패·파츠는 허브 인라인 JS에 영문만 있다. 즉 데이터에 있는 한글명이 허브에는 아직 다 노출되지 않는다(`site/**`는 이번 허용 영역 밖).
- `catalogs.quick_use` 10건(밴디지·실드 리차저 등)은 한글 문자열이지만 202-A 검수 범위 밖(공식 표기와 번역어 혼재) → **색인 대상에서 제외 권장**.
- `catalogs.ammo` 6종은 코드/라벨(경량탄 등)이라 개별 항목 색인 대상이 아니다.
- `loadouts` 6종은 조합 이름("첫 판 · 초보" 등)이라 공식 한글명 검수가 아니다 → 제외.

## 1.2 현재 통합검색 기준선 (실측, `c68f02b`)

**코드·데이터 경로**

| 경로 | 역할 |
|---|---|
| `nextjs-app/src/lib/unified-search.ts` (1,400줄) | 색인·3단계 랭킹·`UnifiedDatasets`·`UNIFIED_DATA_FILES`·서버 로더 |
| `nextjs-app/src/lib/unified-search-bundled.ts` | Vercel 번들용 정적 JSON import 8종 등록 |
| `nextjs-app/src/app/api/search/unified/route.ts` | `GET /api/search/unified?q=&game=&limit=` (레이트리밋·CORS·보안 헤더) |
| `nextjs-app/scripts/sync-search-data.mjs` (prebuild) | `data/**` 9파일을 `nextjs-app/.generated-search-data/`로 복사(gitignore 됨) |
| `nextjs-app/next.config.ts` | `outputFileTracingIncludes: {"/api/search/unified": ["./.generated-search-data/**/*"]}` — 이미 전체 포함 |
| `site/static/js/nexa-175-176b.js` | 정적 UI가 위 API를 호출, 실패 시 `search.js`(로컬 `/assets/data/search-*.json`)로 폴백 |

- 브리프의 `data/search/**` 디렉터리는 **저장소에 없다**(`c68f02b`·`2447ce6` 모두 `git ls-tree` 확인). 통합검색 원본은 `data/` 아래 9개 파일이고, 빌드 산출 복사본이 `nextjs-app/.generated-search-data/`다.
- `UNIFIED_GAME_FILTERS` 12종에는 이미 `arc-raiders`·`maplestory`가 들어 있다. `?game=arc-raiders` 필터는 `item.game === game || item.hub === game`으로 판정하므로 ARC 도구 1건만 잡힌다: `tools:tool:arc-raiders-weapon-loadout-tier` (실측 1건). `?game=maplestory`는 도구 2건.
- `UNIFIED_GAMES`(결과 그룹 버킷)는 `["lol","tft","silver-palace","codes","tools"]` 5종뿐이고, `groups[]` 합계는 `UNIFIED_GAMES` 버킷만 센다. `UNIFIED_TYPES`는 8종(`champion, duo, deck, item, mission, character, coupon, tool`).

**현재 색인 749건 · 9/9 ok (Node v22.14.0 하네스 실측)**

| source key | 파일 | 건수 |
|---|---|---:|
| `silver-palace-missions` | `data/game-data/silver-palace/missions.json` | 52 |
| `silver-palace-characters` | `data/game-data/silver-palace/characters.json` | 20 |
| `silver-palace-attributes` | `data/game-data/silver-palace/attributes.json` | 7(속성 소스) |
| `lol-champions` | `data/lol/solo-snapshot.json` | 173 |
| `lol-duos` | `data/lol/duo-synergy.json` | 432 |
| `tft-decks` | `data/tft/meta.json` | 11 |
| `tft-items` | `data/tft/items.json` | 44 (재료 8+완성 36) |
| `coupons` | `data/generated/home-alerts-banner.json` | 2 |
| `tools` | `data/tool-pages.json` | 15 |
| **합계** | | **749** |

타입 분포: champion 173 · duo 432 · deck 11 · item 44 · mission 52 · character 20 · coupon 2 · tool 15 = 749.
9개 파일 합계 크기: **1,115,280 B**. (`sync-search-data.mjs` 주석의 "합계 약 400KB"는 이미 오래된 표기.)

## 1.3 권장 편입 설계 (구현 PR용 제안 — 이번 변경 0건)

### 원본
- **`data/games/arc-raiders/loadout-compare-v2.json`을 추가 소스로 그대로 읽는다.** 이 파일은 이미 `scripts/build.py` `PR274_META_DATA_FILES`로 `dist/data/`에도 복사되고, PR #379가 계속 갱신하는 SSOT다. 별도 파생 JSON을 만들지 않아도 된다(이중 관리 위험 없음).
- 대안: 이름·분류만 뽑은 경량 투영 JSON(실측 5,995 B / 4,700자)을 만들어 `data/search/arc-raiders.json`처럼 두는 방법. 번들 용량을 90~118 KB → 약 6 KB로 줄일 수 있지만 SSOT가 하나 늘어난다. **1차 구현은 원본 직접 읽기 권장, 용량이 문제 될 때만 투영.**

### 소스·데이터셋 등록 (`unified-search.ts` / `sync-search-data.mjs` / `unified-search-bundled.ts`)
1. `UNIFIED_DATA_FILES`에 `arcRaiders: "games/arc-raiders/loadout-compare-v2.json"` 추가, `UnifiedSourceKey`에 `"arc-raiders"` 추가, `UnifiedDatasets`에 필드 추가(파일 루트가 객체이므로 `{weapons,catalogs,arc_enemies,maps}` 를 꺼내 담는 로더 함수 필요).
2. `sync-search-data.mjs`의 `EXTRA_SEARCH_DATA_FILES`에 `"games/arc-raiders/loadout-compare-v2.json"` 추가(기존 195-A 필수 6·선택 2 계약을 깨지 않게 `extra_files`로 기록하는 현재 패턴 그대로).
3. `unified-search-bundled.ts`에 `import arc from "../../../data/games/arc-raiders/loadout-compare-v2.json";` + `BUNDLED_UNIFIED_RAW_FILES["arc-raiders"] = arc`.
4. `next.config.ts`는 수정 불필요(`./.generated-search-data/**/*` 이미 포함).

### 게임 버킷·타입
- **게임 버킷 확장(권장): `UNIFIED_GAMES`에 `"arc-raiders"` 추가 + `UNIFIED_GAME_LABELS["arc-raiders"] = "ARC 레이더스"`.**
  - 이유: ① `groups[]` 합계 = `total` 불변식(175-A 하네스 `groups sum == total`)을 지키려면 새 `game`이 `UNIFIED_GAMES`에 있어야 한다. ARC 항목을 `game:"tools"`에 얹으면 `?game=arc-raiders` 필터에서 `groups` 합계가 `total`보다 작아진다(실측: 머지 인덱스에서 필터 `arc-raiders` total 29, groups 합계 1). ② 기존 `tool 15` 건수 계약을 깬다. ③ 그룹 라벨이 "도구"가 되는 의미 왜곡을 피한다.
- **타입은 1종 `"arc"` 추가(권장)**: `UNIFIED_TYPES` 8→9, `UNIFIED_TYPE_LABELS["arc"] = "ARC 레이더스"`. 분류는 `meta.cat`(weapon/augment/shield/part/enemy/map)으로 남긴다. 타입을 6종으로 쪼개는 대안도 가능하지만 계약 변경면이 커진다(`UNIFIED_TYPES`·라벨·테스트 고정 목록).
- `hub: "arc-raiders"`를 모든 항목에 넣는다(`?game=arc-raiders` 필터가 `hub`로도 걸리게 하는 기존 도구 패턴).
- ID 규칙: `arc-raiders:<cat>:<slug>` — 예 `arc-raiders:weapon:kettle`, `arc-raiders:enemy:queen`, `arc-raiders:map:dam-battlegrounds`. 기존 ID 749건과 충돌 0(새 접두).

### 82항목 → 검색 아이템 매핑 (권장안)

| cat | 수 | `title` | `aliases` | `subtitle` | `href` |
|---|---:|---|---|---|---|
| weapon | 26 | `ko` (예: 케틀) | `name`(Kettle), `class`(돌격소총), `ammo` 코드 | `ARC 레이더스 · 무기 · <class>` | `/arc-raiders/#tab-weapons` |
| augment | 10 | `ko` (노획 마크 1) | `name`(Looting Mk.1), `id` | `ARC 레이더스 · 증강` | `/arc-raiders/#tab-weapons` |
| shield | 3 | `ko` (경량 실드) | `name`(Light Shield), `id` | `ARC 레이더스 · 방패` | `/arc-raiders/#tab-weapons` |
| part | 10 | `ko` (확장형 총열 II) | `name`(Extended Barrel II), `id` | `ARC 레이더스 · 파츠` | `/arc-raiders/#tab-weapons` |
| arc_enemy | 26 | `ko` (와스프) | `name`(Wasp), `category` | `ARC 레이더스 · ARC 적 · <category>` | `/arc-raiders/#tab-maps` |
| map | 7 | `ko`(PR #379 공식명) | `name`, `alt`, **구 한글명 5건**(`ko_audit.resolved[].from`) | `ARC 레이더스 · 맵` | `/arc-raiders/#tab-maps` |

- 앵커 `#tab-weapons`(무기·장비 탭, 무기 26·증강·방패·파츠가 이 탭) · `#tab-maps`(맵·ARC 탭, 7맵·ARC 26종)는 허브 HTML에 실재한다(실측). 항목별 개별 앵커는 없으므로 탭 앵커가 한계다.
- **구 한글명 5건을 alias로 넣을 것을 권장**: `스페이스포트`(→우주기지)처럼 지금 사용자에게 익숙한 구 표기를 넣지 않으면 `스페이스포트`·`리븐 타이즈`·`푸른 관문`은 0건이 된다(아래 1.4 시뮬레이션). `ko_audit.resolved[].from`에 근거가 있는 값이라 추측이 아니다. `묻힌 도시`·`펜돌라 패스`는 alt 문구의 토큰 덕에 2단계로 잡히지만 1단계 근처로 올리는 효과도 있다.
- `title`은 한글명(`ko`), `name`(영문)은 alias — 기존 LoL 챔피언 빌더(`title=한글명, aliases=[영문명]`)와 같은 패턴이다.
- ARC 적은 허브가 영문만 표시하므로(1.1) 검색 결과에서만 한글명이 먼저 보이게 된다. 후속 허브 작업에서 `#arc-data.arc[].ko` 노출을 맞추는 것이 좋다(이번 범위 밖).

## 1.4 충돌·중복 검토 (실측 — 현재 749건 인덱스에 82항목을 머지해 검증)

검증 방법: `nextjs-app/src/lib/unified-search.ts`를 Node 22.14.0(`--experimental-strip-types`)으로 로드해 현재 749건 인덱스를 만든 뒤, 위 매핑대로 만든 82항목을 붙여 `buildUnifiedIndex`(831건)로 재구성하고 40여 개 질의를 비교했다.

| 검사 | 결과 |
|---|---|
| ID 충돌 | **0** (새 접두 `arc-raiders:`) |
| 82항목 내부 한글명 중복 | **0** |
| 기존 749건 title/alias와 정규화(공백·구두점 제거·소문자·NFKC) **정확 일치** | **1건** — ARC 적 `Queen`/`퀸` ↔ `lol:champion:Quinn`(title `퀸`, alias `퀸`) + LoL 듀오 alias `퀸` 4건(`quinn-kayn` 등) |
| 초성 정확 일치(다른 단어, 2단계) | 11건: 페로↔패링, 밴텀↔벨트·비타, 앤빌↔알바·3인방·월본·용발, 터빈↔태불, 팝↔픽, 코멧↔카밀, 스컬커↔스킹크, 센티넬↔센티널, 리퍼↔락픽, 불리↔블루, 퀸↔퀸 |
| 제목 접두 관계 | `퀸` ↔ LoL 듀오 제목 `퀸 + 케인`·`퀸 + 사일러스`·`퀸 + 그레이브즈` 3건 |
| 그 외 영문명·직업명·탄약명 충돌 | 0 |

**`퀸` 충돌의 실제 동작 (머지 831건 시뮬레이션)**

| 질의 | 현재 749건 | 82항목 머지 831건 |
|---|---|---|
| `퀸` | `lol:champion:Quinn`(s1/exact) 1위, LoL 듀오 3건, … | **`arc-raiders:enemy:queen`(s1/exact) 1위** → `lol:champion:Quinn` 2위 → LoL 듀오… |
| `ㅋ` | `lol:champion:Quinn`(s2/chosung_exact) 1위 … (총 509건) | **`arc-raiders:enemy:queen` 1위** → `lol:champion:Quinn` 2위 … (총 537건) |
| `포탑` | LoL 듀오 1건(부분 일치, 우연 매칭) | **`arc-raiders:enemy:turret`(s1/exact) 1위** → LoL 듀오 1건 (신규 항목이 정확 일치라 타당) |
| `아크` | `lol:champion:Akshan` 1위 | 그대로 (`arc-raiders:enemy:arc-frigate`가 2위로 추가) |
| `ㅇㅂ` | TFT `용발` 등 292건 | TFT 1위 유지, `arc-raiders:weapon:anvil`(초성 정확) 2위로 진입 |
| `케틀`·`페로`·`앤빌`·`와스프`·`로켓티어`·`댐 전장`·`파묻힌 도시`·`우주기지`·`블루 게이트`·`갈라진 물결`·`펜돌라 고개`·`스텔라 몬티스`·`경량 실드`·`확장형 총열`·`노획 마크`·`전투 마크`·`템페스트`·`wasp`·`queen` 등 | 0건 | 각각 해당 ARC 항목(s1/exact 또는 s2/prefix)으로 1건 이상 |
| `스페이스포트`·`리븐 타이즈`·`푸른 관문` | 0건 | **0건**(공식명만 넣었을 때) → 구 한글명 alias 필요 근거 |
| `묻힌 도시` | 0건 | `arc-raiders:map:buried-city`(s2/prefix) — alt "모래에 묻힌 구시가지"의 토큰 덕 |

**판단과 권장 대응**
- `퀸` 1건은 제목이 같으면 점수·제목 길이(1자)까지 같아 **ID 사전순**으로 갈리기 때문에(`arc-raiders:` < `lol:`) ARC가 앞에 온다. 결과 카드 subtitle이 `ARC 레이더스 · ARC 적 · …` / `LoL 챔피언`으로 달라 UI에서 구분은 된다. LoL만 보려면 `?game=lol` 필터가 정확히 LoL Quinn만 돌려준다.
- **권장: 그대로 두고 회귀 테스트로 순서를 고정한다.** 대안 ① ARC 제목을 `퀸 (ARC)`로 바꾸는 것은 정확 일치를 접두 일치로 떨어뜨려(`퀸` 검색 시 stage 2) 검색 품질을 해치므로 비권장. 대안 ② 점수 함수에 허브 우선순위를 넣는 것은 전 게임 공통 규칙 변경이라 별도 설계가 필요하다.
- 초성 충돌 11건은 기존에도 초성 일치가 수백 건(예 `ㅋ` 509건) 나오는 구조라 회귀가 아니다. 오히려 ARC 초성 검색(`ㅋㅌ`→케틀·칸토, 실측)이 새로 동작한다.

## 1.5 용량·성능 영향 (실측)

| 항목 | 현재 | ARC 편입 시 | 증감 |
|---|---:|---:|---:|
| `.generated-search-data` 9파일 합 | 1,115,280 B | +90,880 B(기준 데이터) / +118,187 B(PR #379) | +8.1% / +10.6% |
| (대안) 경량 투영 JSON | — | 5,995 B(4,700자) | +0.5% |
| 색인 항목 수 | 749 | **831** | +82 (+10.9%) |
| `buildUnifiedIndex` 머지 시간 | — | **22.02 ms**(Node v22.14.0, 이 환경 1회 측정) | 175-A 성능 기준 `took_ms < 100` 유지 전망 |

- 파일 전체를 복사하는 현재 `sync-search-data.mjs` 패턴(예: `tft/items.json` 45,738 B를 `EXTRA_SEARCH_DATA_FILES`로 추가)과 같은 방식이면 10소스 · 9/9+1 ok(ARC 파일이 있으면 10/10 ok)가 된다.
- Vercel 함수 번들 포함은 `outputFileTracingIncludes`가 디렉터리 전체(`./.generated-search-data/**/*`)를 잡으므로 **설정 변경 없음**.

## 1.6 계약·테스트 영향 — 구현 PR에서 함께 고쳐야 할 고정값 (읽기 전용 확인)

아래는 "82항목을 그대로 편입"하면 **현재 테스트가 실패하게 되는** 고정값이다(이번 PR에서는 수정하지 않음).

| 테스트 | 고정값 | 비고 |
|---|---|---|
| `tests/175a/test_175a_unified_search_and_alerts.py` | `UNIFIED_GAMES == [lol,tft,silver-palace,codes,tools]` (L445) · `UNIFIED_TYPES` 정확 목록(L448) · `item_count 749/705`(L716·719) · 타입별 건수(champion 173·deck 11·mission 52·character 20·coupon 2·tool 15·duo 432·item 44) · `sources 9/9` · `X-Search-Items 749`(L957) · `groups sum == total`(L841) | count 파생 함수를 ARC 유무까지 확장하거나 기대값 갱신 필요 |
| `tests/195a/test_195a_vercel_unified_search_fix.py` | `EXPECTED_ITEMS = hasGenItems ? 749 : 705`(L353·361) · manifest 파일 목록 | `sync-search-data.mjs` `EXTRA_SEARCH_DATA_FILES` 추가 시 함께 |
| `tests/201a/test_201a_unified_search_per_file_fallback.py` | 부분 데이터 `item_count 273`(L208·213·225·237·287) | 부분 픽스처에 ARC 파일이 없으면 0 추가라 무영향일 수 있으나 확인 필요 |
| `tests/202a/test_202a_lol_duos_unified_search.py` | `item_count 705`(L253·300·315) | 위와 동일 |
| `tests/212a/test_212a_tft_unified_search.py` | `item_count 749` · `sources 9` · `705`(L136-138·218-219·245-246) | 갱신 필요 |
| `tests/213a/test_213a_search_tests_and_lol_audit.py` | `UNIFIED_TYPES` 8종 정확 목록(L93-94) · `bundled fallback 749`·`sources 9`·`9/9 ok`(L178-180) · fs-only 705(L159) · "175a가 `unified_supports_tft_items`로 파생" 문자열 단언(L115-130) | 파생 함수·문자열 계약까지 연동 |

- 편입과 함께 **필수로 추가할 회귀 테스트 제안**: ① 82건 · 10/10 ok · 831건 ② `퀸` 1위 `arc-raiders:enemy:queen` 고정(또는 정책 결정 반영) ③ 구 한글맵명 alias 5건 회수 ④ ARC 26종 초성(`ㅋㅌ`→케틀·칸토) ⑤ `?game=arc-raiders` 필터 total = groups 합계.

## 1.7 `tests/149a_meta` 현황 및 PR #379 `maps[].ko` 반영 검증 (읽기 전용)

명령: `python3 -m pytest tests/149a_meta/ -q` (기준 워크트리 · PR #379 detached 워크트리 각각)

| 상태 | 결과 | ARC 관련 상세 |
|---|---|---|
| `origin/source` `c68f02b` | **5 failed / 47 passed** (0.37s) | `TestArcLoadoutCompareV2`: **1 failed / 7 passed** — `test_maps_and_resources` FAIL: `assert m["ko"] == h["ko"]` → `'묻힌 도시' == '파묻힌 도시'`(데이터 `maps[].ko` 5건 구값 vs 허브 공식명) |
| PR #379 `2447ce6` | **5 failed / 47 passed** (0.47s) | `TestArcLoadoutCompareV2`: **1 failed / 7 passed** — `test_maps_and_resources` **PASS** (maps `ko` 7/7이 허브와 일치), **대신 `test_header` FAIL**: `assert a["patch_version"] == "2.11.0"` → `'2.12.0' == '2.11.0'` |

**실패 5건의 구성**

| 테스트 | `c68f02b` | PR #379 `2447ce6` | 원인 |
|---|---|---|---|
| `TestMetaDeltaEngine::test_engine_exists_and_cli_check_passes` | FAIL | FAIL | `compute_meta_deltas.py --check` → 차이 필드 banner·baseline_status·changed_items·games·sources (기존 스테일, ARC 무관) |
| `TestMetaDeltaEngine::test_tft_items_match_source_and_previous` | FAIL | FAIL | `4.17 != 4.16` (TFT 평균 순위, ARC 무관) |
| `TestMetaDeltaEngine::test_engine_write_is_deterministic_modulo_generated_at` | FAIL | FAIL | 엔진 재계산과 커밋된 `meta-deltas.json` 불일치(ARC 무관) |
| `TestLoLSynergyCounterMeta::test_header` | FAIL | FAIL | `'2026-12-15' != '2026-12-26'` (LoL 기준일, ARC 무관) |
| `TestArcLoadoutCompareV2::test_maps_and_resources` | **FAIL** | **PASS** | `c68f02b` 데이터 맵 `ko` 구값 5건 → PR #379에서 해소 |
| `TestArcLoadoutCompareV2::test_header` | PASS | **FAIL** | PR #379 `patch_version 2.12.0` vs 테스트 고정 `2.11.0` |

**결론**
- PR #379의 `maps[].ko` 공식명 7/7 반영으로 **ARC 맵 테스트(`test_maps_and_resources`)는 PASS로 전환**된다.
- 그 대신 `test_header`의 2.11.0 고정 단언이 새로 깨진다. PR #379 머지 전/후 **`tests/149a_meta`의 `patch_version` 단언을 2.12.0으로 갱신(또는 patch_version 비교를 완화)** 해야 한다. 이 파일은 PR #379·본 Queue 3 허용 영역 밖이라 수정하지 않았고, 다음 통합/수리 트랙 몫으로 남긴다.
- PR #379에서 `TestArcLoadoutCompareV2`의 나머지 7건(`test_header` 제외)은 PASS — `test_unverified_list`(unverified 4항목·skills 포함)·`test_loadouts`·`test_weapons_match_hub_and_formulas` 등은 유지된다.
- 나머지 4개 실패(메타 델타 3 + LoL 시너지 헤더 1)는 ARC·PR #379와 무관한 기존 실패다.

---

# 2부. 메이플스토리 사전 데이터 감사 (읽기 전용)

## 2.1 저장소 내 메이플 관련 자산 전수 (실측)

### 데이터·페이지

| 위치 | 규모 | 내용(실측) | 연결 |
|---|---:|---|---|
| `site/extra/maplestory/index.html` | 150,128 B | 탭 4개(`#tab-jobs`·`#tab-boss`·`#tab-starforce`·`#tab-guide`). L1052 `<script id="maple-data">` JSON: `patch`{current `1.2.422(4)`, since 2026-12-22, dataBasis `1.2.421`, checked 2026-12-23, source `maplestory.nexon.com/News/Notice/150701`} · `classes` 5 · `jobs` 15 · `bosses` 56 · `routine` 9. 인라인 스타포스 SSOT: `BASE` 30행(L1302) · `DIV` 12개(L1313) · `STATS` 5레벨×8성(L1314) · `baseCost`(L1900)·`starCatch`(L1904)·`rates`(L1910)·`attemptCost`(L1929)·`calcSF`(L1944). 보스 `bossDivisor`(L1607)·`computeBoss`(L1681). 루틴 `renderRoutine`(L2029). KST 초기화 `nextDaily`(L2061)·`nextWeekly`(L2065) | 빌드 `EXTRA_APPS.maplestory` · 도구 `data/tool-pages.json` · `data/apps.json` |
| `site/static/js/maple-icons.js` | 293,147 B | `window.MAPLE_ICONS` data URI **40개**(직업 15 + 보스 25, maplestorywiki.net 2026-12-21 수집) | 허브 이미지 |
| `data/guides/maplestory-weekly-boss-crystal-guide.json` | 61,863 B | 7섹션·FAQ 6·출처 7(`published_at`/`updated_at` 2026-12-24, `game: null`, tags maplestory·boss-crystal…) | `maplestory-boss-crystal-calculator` `guides[]` |
| `data/tool-pages.json` | 2건 published | `maplestory-boss-crystal-calculator`(anchor `#tab-boss`, `updated` 2026-12-24, renderer `maplestory-boss-crystal-calculator`) · `maplestory-starforce-calculator`(anchor `#tab-starforce`, `updated` 2026-12-24) | 도구 페이지 빌드(`scripts/tool_content.py`) |
| `docs/099a-next-seo-data.md` | 블록 JSON | 보스 결정석 `<!-- 099A-DATA:… -->`: `facts` 16키 · `prices`(`official_9_17` 46 · `official_10_22` 2 · `community_only` 8 · `top_reference` 7) · FAQ 5 · `local_storage_keys ["nexa:maple:boss"]` | 099-A 데이터 감사 |
| `docs/105b-starforce-convene-data.md` | 블록 JSON | 스타포스 `<!-- 102A-DATA:… -->`: `facts` 13키 · `starforce_table` 20행(10~29성, `official` 15행=15~29) · `cost_divisors` 13(DIV 12+default 200) · `stat_table` · `rules.examples` 9 · FAQ 6 · `local_storage_keys ["nexa:maple:sf"]` | 102-A/105-B 데이터 감사 |
| `data/apps.json` | `maplestory` 항목 | name ko/en/zh · aliases 6(`메이플`, `스타포스`…) · tools 4(`#tab-jobs`·`#tab-boss`·`#tab-starforce`·`#tab-guide`) · `updated 2026-12-23` | 정적 로컬 검색(`search.json`) 허브 항목 |
| 기타 데이터 | 참조 | `data/i18n.json` · `data/pages.json` · `data/seo-related.json` · `data/genres.json` · `data/image-registry.json`(대표 이미지 1 + 위키 아트워크) · `data/source-labels.json`(메이플 공식 3·나무위키·겜스닥·메이플스캐너·NEXA 라벨) · `data/drafts/124a-evergreen-guides-v2.json`(초안, 미발행) · `docs/domain-migration-localstorage.md` L64에 localStorage 6키 등재 | — |
| 허브 밖 참조 | — | `site/extra/my/index.html`(게임 카드) · `calendar`·`feed`(`maplestory: 1`, 1.2.422 패치 카드) | — |

### 스크립트

| 위치 | 역할(실측) |
|---|---|
| `scripts/tool_content.py` | `render_maple_boss`(L589~)·`maple_boss_divisor`·`maple_compute_boss`·`validate_maple_boss`(bosses >= 50 · 각 `n/d/v` 형식 · patch) · `render_starforce`·`starforce_calc`·`validate_starforce`(표 20행 10~29성, DIV 양의 정수) |
| `scripts/verify_gacha_calculators_math.py` | 6대 계산기 수학 불변식 검증 — 메이플 2종 포함. 2026-12-29 실행 `--json`: total 30 · pass 28 · fail 0 · unverified 2; `maplestory-starforce-calculator` checks 5(fail 0·unverified 0), `maplestory-boss-crystal-calculator` checks 4(fail 0·unverified 0) |
| `scripts/build.py` | `EXTRA_APPS["maplestory"]`(mods 3: jobs/boss/starforce) · `app_search_entries`로 로컬 검색 색인 생성(게임 1 + apps.json tools 4 = **5항목**뿐; 56보스·15직업·스타포스표·루틴 9는 색인 안 됨) · `PR274_META_DATA_FILES` 등과 무관 |
| `scripts/check_build.py` | 메이플 도구 2종의 허브 상수·문구 존재 검사(예: 보스 `1억 629만 메소`·`공식`·`참고`, 스타포스 `44억 7,841만`·`2.52회`·`13.4%`·`공식 문서 미확인`) |

### 테스트 및 2026-12-29 실행 결과(읽기 전용)

| 테스트 | 실행 | 결과 |
|---|---|---|
| `tests/033b/maplestory/test_maplestory_jobs.py` | `python3` 직접 (스크립트, pytest 수집 불가) | **FAIL 2 / 나머지 PASS** — `20 필터가 이름이 아닌 clsId로 판정`(코드는 `j.clsId !== state.jobClass`인데 `===` 리터럴 단언) · `21 검색 입력 없음`(069-E 이후 `id="job-search"` 검색창이 생겨 스테일) |
| `tests/099c/test_099c_maple_lol_tools.py` | pytest | 8 passed · 1 skipped |
| `tests/099c/tool-pages.test.js` | node | ALL PASS |
| `tests/099a/test_099a_seo_data.py` | `python3` 직접 | 394 passed · **1 failed**(`lol-aram-augment-tier: 허브 탭 표기 '증강 도감' 83종` — LoL, 메이플 검사 전부 PASS) |
| `tests/102a/test_102a_seo_data.py` | `python3` 직접 | **199 passed · 0 failed** (스타포스 공식표·DIV·STATS·예시 9건·FAQ 대조) |
| `tests/105b/test_105b_starforce_convene_tools.py` | pytest | 6 passed |
| `tests/105b/tool-pages.test.js` | node | passed |
| `tests/148a/test_148a_multigame_data.py` | pytest | 2 failed · 26 passed · 1 skipped — 실패 2건은 `test_silver_palace_pity_and_vitality_calculator_integrity`·`test_arc_raiders_v2_data_and_schema_integrity`(둘 다 메이플 무관). **`test_maplestory_boss_crystal_and_starforce_integrity` PASS** |
| `tests/100b/test_100b_lobby_hubs_ux.py` | pytest | 11 passed |

> 그 밖에 `tests/065e`·`066e`·`095a`·`104a`·`114b`·`124a`·`071e`~`073e` 등이 허브 문구·저장 키를 부분 참조한다. 이번 감사에서 메이플 주제(결정석·스타포스·루틴)를 직접 검증하는 테스트는 **결정석: 099a/099c/102a/148a/verify_gacha**, **스타포스: 102a/105b/105b JS/148a/verify_gacha**, **루틴: 0건**이다.

## 2.2 주제 1 — 주간 보스 결정석 가격표

### 현재 상태(실측)
- `#maple-data.bosses` **56종** = 주간 54 + 월간 2(검은 마법사 하드 465,000,000 · 익스트림 5,680,000,000). 고유 보스명 25개, `max`(최대 인원) 필드 **30종**.
- 가격 56종 = **공식 48종**(1.2.419 46행 + 1.2.420 교체 2행) + **커뮤니티 8종**. `docs/099a` `prices` 와 허브 값 56/56 일치(교차 확인). 상위 12종 합계 50,635,400,000(506억 3,540만 — 가이드·문서·실측 일치).
- 주간 상위 12종(실측): 발드릭스 익스트림 96억 · 림보 익스트림 75억 · 유피테르 하드 53억 8,700만 · 카링 익스트림 48억 4,500만 · 최초의 대적자 익스트림 47억 1,200만 · 감시자 칼로스 익스트림 41억 400만 · 발드릭스 하드 30억 7,800만 · 벨로나 하드 29억 5,000만 · 찬란한 흉성 하드 26억 7,800만 · 림보 하드 23억 8,500만 · 선택받은 세렌 익스트림 18억 4,000만 · 유피테르 노멀 15억 6,000만.
- **커뮤니티 8종**(공식 가격표 없음, `official:false`): 림보 하드 23억 8,500만 · 찬란한 흉성 하드 26억 7,800만 · 벨로나 하드 29억 5,000만 · 발드릭스 하드 30억 7,800만 · 감시자 칼로스 익스트림 41억 400만 · 최초의 대적자 익스트림 47억 1,200만 · 림보 익스트림 75억 · 발드릭스 익스트림 96억.
- 계산 규칙(`computeBoss`/`bossDivisor`): 상위 12종만 합산, 파티 인원(1·2·4·6) 분할(보스 `max` 상한), 월간 별도. localStorage `nexa:maple:boss`.

### 공식 확인 가능 원본 (2026-12-29 조회)

| 구분 | URL | 공식 확인 내용 |
|---|---|---|
| 1.2.419 업데이트(2026-09-17) | https://maplestory.nexon.com/news/update/813 | 「보스 리워드 개편」 강렬한 힘의 결정 판매 가격 표 **46행**(주간 44 + 검은 마법사 2). 검은 마법사 가격 2026-10-01 적용. 캐릭터당 주간 결정 판매 12개 제한 삭제 · 차액 판매 삭제 · 월드 한도 도달 시 주간 결정 판매 불가 |
| 1.2.420 업데이트(2026-10-22) | https://maplestory.nexon.com/news/update/815 | 림보·발드릭스 익스트림 모드 추가(가격 미기재). 카링 익스트림 ↔ 유피테르 하드 가격 교체(레포 `docs/099a` 기록: 4,845,000,000 ↔ 5,387,000,000) |
| 1.2.421 업데이트(2026-11-19) | https://maplestory.nexon.com/news/update/816 | 목차 「8. 강렬한 힘의 결정 개편」 — 레포 `docs/099a` 기록: 주간 판매 제한 월드 단위→**메이플ID당 90개**, 챌린저스·스페셜 월드 별도 합산 |
| 공식 가이드 — 보스 컨텐츠 진행 방법 | https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458 | **"캐릭터당 일주일에 최대 12개의 주간 보스"** · **"강렬한 힘의 결정은 메이플ID당 주간 최대 90개까지 판매 가능, 판매 개수는 매주 목요일 오전 0시 초기화"** · 가격은 보스 종류·입장 파티원 수에 따라 다름 · 챌린저스/스페셜 월드 별도 |
| 공식 가이드 — 보스별 주요 보상 | https://maplestory.nexon.com/guide/n23gameinformation/articles/459 | 보스별 처치 횟수: 주간 보스 "7일 1회 (난이도 무관)" · 일간 보스 "1일 1회 (난이도 무관)" · **검은 마법사 "한달 1회 (난이도 무관)"** |
| 최신 공지 목록 | https://maplestory.nexon.com/news/notice | 최신: **`[패치완료] 12/26(토) ver1.2.422 마이너버전(5) 패치 (21:41 적용)`** → https://maplestory.nexon.com/News/Notice/All/150715 (시즌 보스 힐데 프리아 데미지 오류 수정 — 결정석·스타포스 수치 변경 없음) · 그 전 1.2.422(4) 12-22 → https://maplestory.nexon.com/News/Notice/150701 (허브 `patch.source`) |
| 업데이트 목록 | https://maplestory.nexon.com/news/update | 최신 클라이언트 업데이트는 **1.2.422 (2026-12-17)** — 12-22·12-26은 마이너 패치 공지 |

### 빈틈·불일치 (정직 기록)

1. **커뮤니티 8종 가격** — 1.2.419·1.2.420 공지 가격표에 없다(1.2.420은 익스트림 림보·발드릭스 추가만 알리고 가격 미기재). 나무위키·겜스닥·메이플인포·메이플스캐너 표 기준. **공식 표가 나오기 전까지 `official:false` 유지가 맞다.**
2. **이미 공식으로 확인된 규칙 5건이 `official:false`로 남아 있다** — `docs/099a.facts`: `weekly_clear_limit_per_character_12` · `weekly_reset_thursday_00` · `same_boss_once_per_7_days` · `black_mage_monthly_cycle` · `party_share_by_members`. 위 공식 가이드(Articles/458·459)로 근거를 추가해 `official:true`로 승격할 수 있다(수치 자체는 맞음).
3. **최신성** — 허브 `patch.current = 1.2.422(4)`(since 12-22, checked 12-23)인데 공식 최신은 **1.2.422(5)(12-26)**. 수치 변화는 없지만 표기가 1마이너버전(4일) 뒤다. `docs/099a`·허브 `data_meta`·`prices.checked_at`(12-24)도 함께 갱신 대상.
4. **`boss_max_party` 문서 문구 스테일** — `docs/099a.facts.boss_max_party`는 "허브 bosses[].max 값(**28종**에 max 있음)"이라고 적었지만 현재 `#maple-data` 실측은 **30종**이다. 허브 값 자체의 공식 1차 대조는 여전히 미시행(`official:false` 유지).
5. **공식 페이지 간 충돌(과거 가이드)** — `gi.maplestory.nexon.com/.../ProcessBossContent`(구 가이드)는 "월드당 주 180개"라고 적지만, 1.2.421 공지(816)·최신 가이드(458)는 "메이플ID당 주 90개"다. **최신 공지·가이드(90/메이플ID)를 정본으로** 삼아야 한다.
6. 허브 메타 설명 "주간 보스 결정석 54종 가격(9/17 개편)"은 54주간+2월간·일부 10/22 가격이라는 사실을 다 담지 못한다(표현 수준, 낮은 우선순위).

### 우선순위 제안
- **P1**: 규칙 5건 `official:true` 승격(공식 가이드 URL 추가) + `patch.current`·`checked` 갱신(1.2.422(5) 12-26) + `boss_max_party` 문구 28→30 정정.
- **P2**: 커뮤니티 8종 가격은 공식 공지가 나올 때까지 `official:false` 유지, `source_notes`에 "1.2.420 이후 공식 가격표 미확인" 명시 유지. 180/90 충돌을 문서에 주석으로 남김.

## 2.3 주제 2 — 스타포스 강화 확률·비용·파괴율 공식

### 현재 상태(실측)
- 허브 인라인 SSOT: `BASE` **30행**(0→1성 … 29→30성, 성공/유지/파괴 %) · `DIV` 12개(10~21성: 571·314·214·157·107·200·200·150·70·45·200·125, 그 외 200) · `STATS` 5장비레벨(140·150·160·200·250제)×15~22성(주스탯, 공격력).
- 공식 확인 행: **15~29성 15행**(1.2.401 공지 표). `docs/105b`의 `starforce_table`은 도구 계산 범위 10~29성 20행 중 `official:true` 15행(15~29), `official:false` 5행(10~14). 허브 `BASE`의 0~9성 10행도 공식 표에 없다.
- 계산식(허브 `baseCost`/`attemptCost`/`rates`/`calcSF`):
  - 기본 비용 `1000 + L^3 × (s+1)^2.7 / DIV[s]` — `official:false`(커뮤니티·나무위키).
  - 옵션: 스타캐치 `add = p×0.05`, 파괴 `d − add×(d/(d+m))`; 썬데이 파괴 −30%(21성 이하); 5·10·15성 100%; 파괴 방지(15~17성) `+기본비용×2`; 샤이닝 ×0.7; 할인권(≤17성) ×(1−disc); 10 단위 반올림.
  - 기대값: `Σ c/p`(기대 메소) · `Σ d/p`(기대 파괴) · `Σ 1/p`(기대 시도) · `Π p/(p+d)`(파괴 없이 도달). **파괴 후 재시작·복구(흔적 복구) 비용은 미포함**(문서에 한계 명시).
- 도구 문서 `docs/105b`: 예시 9건(160제 17→22 스타캐치 44억 7,841만·파괴 2.52회·도달 13.4% 등), FAQ 6. `verify_gacha_calculators_math.py` checks 5/5 PASS.

### 공식 확인 가능 원본 (2026-12-29 조회)

| 구분 | URL | 공식 확인 내용 |
|---|---|---|
| 1.2.401 업데이트(2025-03-20) | https://maplestory.nexon.com/news/update/767 | 「스타포스 개편」: 138제 이상 최대 **30성** · 15성 이상 실패 시 하락 없음 · **15~29성 성공/유지/파괴 확률 표 15행** · 17~19·21성 비용 증가 · 파괴 방지 **100%→200%**·17성 적용 · 썬데이 21성 이하 파괴 −30% (본문 확인) |
| 테스트월드 1.2.185(2025-03-13) | https://maplestory.nexon.com/Testworld/news/all/88 | 같은 15~29성 확률 표와 23→25·24→28·25→30성 보정, "17~19성·21성 메소 증가" |
| 공식 가이드 — 스타포스 | https://maplestory.nexon.com/Guide/N23GameInformation/Articles/412 | 장비 레벨별 최대 스타포스(138제 이상 30성), 14성 이하 무파괴·15성 이상 파괴 가능, 파괴 방지 15~17성, 흔적 복구(23성 이상 파괴 시 22성) |
| 인게임 메이플 — 스타포스 강화 | https://gi.maplestory.nexon.com/Guide/GameInformation/ItemEnhancement/StarforceEnforcement | 같은 규칙(스타캐치 미니게임, 15성 이상 파괴, 슈페리얼 예외 등) |
| 스타캐치 1.05배 공지 | https://maplestory.nexon.com/News/Notice/133192 | 레포 `docs/105b` 기록: "스타캐치 성공 시 성공확률은 원래 확률의 1.05배"(15성 예시 31.5%·66.45%·2.06%) |
| 최신 공지 | https://maplestory.nexon.com/News/Notice/All/150715 | 1.2.422(5)(12-26) — 스타포스 수치 변경 없음. 1.2.401 이후 12-29까지 스타포스 확률·비용 변경 공지 미확인 |

### 빈틈 (정직 기록)

1. **0~14성 확률 15행**(허브 `BASE[0..14]`, 문서 10~14 5행) — 1.2.401 표에는 15~29만 있다 → **커뮤니티 기준**(나무위키 표와 일치).
2. **비용 공식 `1000 + L^3·(s+1)^2.7/DIV` 와 제수 12개** — 공지에는 "17~19·21성 비용 증가"만 있고 식이 없다 → **커뮤니티 기준**. 허브·도구·문서는 서로 일치.
3. **15~22성 스탯 증가표(`STATS`)** — 공식 문서 미확인(커뮤니티).
4. **스타캐치의 파괴/유지 재분배식** — 공지 133192는 성공 확률 1.05배만 밝힘. 허브 구현식은 `official:false`.
5. **기대값 모델** — 파괴 후 복구·재강화 비용 미반영(단순 합산). 허브·도구 문구에 한계는 적혀 있으나 "기대비용"을 전체 소요 메소로 오해하지 않게 하고, 복구 비용(흔적 복구 장비 수: ~18성 1개·19~20성 2개·21성 3개·22성 4개 — 공식 가이드 412)과 연결하면 더 정확해질 수 있다.
6. **이벤트 옵션** — 샤이닝(−30%)·5/10/15성 100%·썬데이 −30%는 상시 공식 규칙이 아니라 이벤트/시즌 옵션이다. 현재 허브는 토글 이름만 있고 "어느 이벤트 기준인지" 주석이 없다(예: 샤이닝 스타포스 설명에 이벤트 기간·공지 링크 없음).
7. **최신성** — 헤더 패치 표기 1.2.422(4) → 최신 (5) (2.2 #3과 동일).
8. `docs/105b` `source_notes`도 "12-24까지 스타포스 확률·비용 변경 공지 없음"으로 기록 — 12-29 기준 여전히 유효(신규 공지 없음).

### 우선순위 제안
- **P1**: ① 공식인 것(15~29 확률·30성·하락 없음·파괴 방지 200%·썬데이 −30%·1.05배)과 커뮤니티인 것(0~14 확률·비용식·DIV·스탯표·스타캐치 분배식)을 화면에서 같은 비중으로 섞지 말고 구분 표기 — 현재 도구 FAQ·각주에는 구분이 있으나 허브 "단계·확률 표" 탭의 0~14성 행에 "공식 문서 미확인" 표기가 없다(확인 필요).
- **P2**: 파괴 후 복구 비용 옵션(흔적 복구) 추가 검토 · 이벤트 옵션(샤이닝 등)에 공지 출처 병기 · 공식 표 15행 재대조를 정기 점검(1.2.401 이후 변경 없음 확인일 기록).

## 2.4 주제 3 — 주간 숙제 체크리스트

### 현재 상태(실측)
- `#maple-data.routine` **9항목** — 일일 5: 몬스터파크(`무료 2회 · 캐릭 하루 7회`) · 심볼 일일 퀘스트(`지역별 100마리 · 어센틱 15~30개`) · 일간 보스(`보스마다 하루 1회`) · 무릉도장(`하루 3회 · 주간 최고 기록`) · 길드 출석(`접속하면 자동`). 주간 4: 주간 보스 12종(`결정석 90개는 계정 단위`) · 아케인리버 주간 6종(`종류마다 1회 · 심볼 240개`) · 에픽 던전(`넥슨ID 주 3회`) · 지하 수로·플래그(`수요일 23:50 마감`).
- 저장: `localStorage["nexa:maple:routine"]` = `{k: true}` (키는 `mp`, `symbol`, `dboss`, `mureung`, `guild`, `wboss`, `arcweekly`, `epic`, `guildw`).
- `renderRoutine()`(L2029)은 이 객체를 그대로 읽고 켜고 끈다. **날짜/주차 키가 없고, 일일·주간 초기화 시 체크를 지우는 코드가 없다.** 같은 화면의 D-day(`nextDaily` KST 0시 · `nextWeekly` 목요일 0시)는 표시만 한다. → 하루·주가 지나도 체크가 그대로 남는다.
- 이 항목들에 대한 **공식 출처 메타(항목별 source/official) 0건 · `docs/**` 데이터 블록 없음 · 전용 테스트 0건**(2.1 테스트 표에서 루틴 검증 0). `docs/domain-migration-localstorage.md`에는 키만 등재.
- 통합검색에는 루틴이 없다(`?game=maplestory`는 도구 2건뿐). 정적 로컬 검색도 게임+도구 4건뿐(2.1 스크립트 표).

### 항목별 공식 확인 가능 원본 (2026-12-29 조회)

| 항목 | 허브 문구 | 공식 원본 | 판정 |
|---|---|---|---|
| 몬스터파크 | 무료 2회 · 캐릭 하루 7회 | https://gi.maplestory.nexon.com/Guide/GameInformation/SpecialContents/MonsterPark — **"접속한 월드를 기준으로 1일 7회"**, 2회 무료, 나머지 5회는 REBORN 무료권 또는 300 MP · 1.2.416(2026-06-18, https://maplestory.nexon.com/news/update/806) 소탕 추가·익스트림 삭제 | **부분 일치** — 2회·7회는 공식, 단위는 "캐릭"이 아니라 **"월드 기준"**(문구 정정 필요) |
| 심볼 일일 퀘스트 | 지역별 100마리 · 어센틱 15~30개 | 1.2.416 공지 "아케인리버·그란디스 일일 퀘스트 완료 몬스터 처치 수 100마리" · https://maplestory.nexon.com/guide/n23gameinformation/articles/396 — 어센틱심볼 일일 지급 **세르니움·아르크스·오디움·도원경 30개 / 아르테리아·카르시온·탈라하트·기어드락·울티마 폴리스 15개** | **일치**(공식) |
| 일간 보스 | 보스마다 하루 1회 | https://maplestory.nexon.com/guide/n23gameinformation/articles/459 — 일간 보스 "1일 1회 (난이도 무관)" (힐라 하드도 1.2.416에서 일간 보스로 변경) | **일치**(공식, 일부 예외: 이지 발록 1일 7회) |
| 무릉도장 | 하루 3회 · 주간 최고 기록 | https://maplestory.nexon.com/Guide/N23GameInformation/Articles/468 — **"하루에 3번만 도전"**, 금주 최고 기록 랭킹, 수요일 23:00~목요일 00:30 최종 집계 | **일치**(공식) |
| 길드 출석 | 접속하면 자동 | 공식 원문 못 찾음(이번 조회 범위) | **미확인** |
| 주간 보스 12종 | 결정석 90개는 계정 단위 | Articles/458 — 캐릭터당 주 12종 · 결정석 메이플ID당 주 90개·목요일 0시 초기화 | **일치**(공식) |
| 아케인리버 주간 6종 | 종류마다 1회 · 심볼 240개 | 1.2.416 공지 — 아케인리버 주간 컨텐츠 완료 횟수 **1회**, 획득 심볼 **240개** | **부분 일치** — 1회·240개는 공식, "6종"이라는 개수 표기는 공지에 없음(확인 필요) |
| 에픽 던전 | 넥슨ID 주 3회 | https://maplestory.nexon.com/Guide/N23GameInformation/Articles/470 — **매주 넥슨ID당 최대 3개 캐릭터, 3종 던전 각 1회**, 목요일 0시 초기화 | **일치**(공식) |
| 지하 수로·플래그 | 수요일 23:50 마감 | https://maplestory.nexon.com/Guide/N23GameInformation/Articles/391 — **수요일 23:50~목요일 00:30 입장 불가**, 목요일 0시 주간 랭킹·노블레스 스킬 초기화 | **일치**(공식, 최신 가이드). 단 `gi.maplestory.nexon.com`의 일부 구 페이지는 일요일 23:00~월요일 01:00로 적혀 충돌 → 최신 가이드/공지 우선 |

추가 구조 참고: NEXON Open API **스케줄러** `GET /maplestory/v1/scheduler/character-state` (https://openapi.nexon.com/game/maplestory/?id=57 · 공지 https://openapi.nexon.com/ko/support/notice/3482567/, 2026-06-25 적용)가 일일/주간 콘텐츠·보스 완료 현황(`daily_contents`·`weekly_contents`·`boss_contents`, `weekly_boss_clear_count`/`weekly_boss_clear_limit_count`)을 돌려준다. **자신의 계정 캐릭터만**(개인 키 필요), 최대 14일 조회. 향후 "내 캐릭터 숙제 자동 채우기"의 공식 원본이 될 수 있으나, 계정 인증이 필요해 현재의 로컬 체크리스트와는 별개 트랙이다.

### 빈틈 (정직 기록)
1. **체크 초기화 로직 없음** — `nexa:maple:routine`이 `{k:true}`만 저장하고 날짜·주차 키가 없어, 일일(매일 0시)·주간(목요일 0시) 초기화를 자동으로 반영하지 못한다. `renderRoutine`은 시각을 보지 않는다. (지난 날짜의 `dayKeys`·`weekKeys`를 다음 열람 때 자동 정리하는 `my` 페이지 규칙과 대비됨 — `docs/domain-migration-localstorage.md` L136.)
2. **출처·검증 등급 메타 없음** — 9항목 어디에도 `official`/`source` 필드가 없고, `docs/**`에 대응 데이터 블록이 없다. 허브 푸터의 일반 출처 문구뿐이다.
3. **테스트 0건** — 루틴 9항목의 개수·문구·초기화 동작을 검증하는 테스트가 없다(033b는 직업만, 099c/102a/105b는 보스·스타포스만).
4. **문구 불일치 2건** — 몬스터파크 "캐릭 하루 7회" → 공식 "월드 기준 1일 7회"; 아케인리버 주간 "6종"은 공식 공지에 개수 표기 없음.
5. **미확인 1건** — 길드 출석 "접속하면 자동"의 공식 근거 없음.
6. **누락 후보** — 1.2.416에서 생긴 몬스터파크 "익스트림 몬스터파커"(주간·월드당 2캐릭터)·에픽 던전 세부(캐릭터당 던전 1회)·일일 퀘스트 경험치 월드 한도 같은 항목은 목록에 없다(의도된 간결성일 수 있음, 우선순위 낮음).
7. 공식 페이지 충돌 — 길드 콘텐츠 정산 시간이 구 `gi.maplestory.nexon.com` 페이지(일요일 23:00~월요일 01:00)와 최신 가이드 391(수요일 23:50~목요일 00:30)이 다르다. 최신 가이드를 정본으로 명시할 필요.

### 우선순위 제안
- **P1**: ① `nexa:maple:routine`을 날짜/주차 키(`{day:"YYYY-MM-DD", week:"YYYY-Www", done:{...}}`) 구조로 바꿔 KST 0시(일일)·목요일 0시(주간) 자동 초기화 — 기존 `{k:true}` 데이터 마이그레이션 포함 ② routine 각 항목에 `official`/`sources` 메타를 담고 `docs/` 데이터 블록(예: `docs/…-maple-routine-data.md`) + 검증 테스트 신설 ③ 몬스터파크 문구 "캐릭 하루 7회"→"월드 기준 하루 7회(무료 2회)" 정정.
- **P2**: 길드 출석·아케인리버 "6종" 공식 근거 확인(아니면 미확인 표기) · 에픽 던전·몬스터파크 세부(1.2.416) 반영 여부 결정 · Open API 스케줄러 연동은 별도 트랙 검토(개인 키·계정 인증 필요).

## 2.5 통합 우선순위 (메이플)

| 순위 | 항목 | 영역 | 근거 |
|---|---|---|---|
| **P1-1** | 패치 표기 최신화 `1.2.422(4)`(12-22, checked 12-23) → `1.2.422(5)`(12-26) · `checked`/`data_meta`/`docs/099a`·`docs/105b` 갱신 | 허브 `#maple-data.patch` · 문서 2종 | 공지 150715(12-26) 확인 |
| **P1-2** | 결정석 규칙 5건 `official:false` → 공식 가이드(458·459) 근거로 `official:true` 승격 · `boss_max_party` "28종"→"30종" 문구 정정 | `docs/099a` · 도구 FAQ | 공식 가이드 458·459 |
| **P1-3** | 주간 숙제 체크리스트: 날짜/주차 자동 초기화 + 항목별 공식 출처 메타 + 문서 블록·테스트 신설 + 몬스터파크 "월드 기준" 문구 정정 | 허브 JS · `docs/**`(신규, 이번 범위 밖) · 테스트 | 공식 가이드 MonsterPark·468·470·391·458 |
| **P2-1** | 스타포스 비공식 영역(0~14 확률·비용식·DIV·스탯표·스타캐치 분배식) 화면 구분 표기 강화 · 이벤트 옵션 출처 병기 · 복구 비용 옵션 검토 | 허브 스타포스 탭·도구 | `docs/105b` `official:false` 6건 |
| **P2-2** | 커뮤니티 8종 결정석 가격·길드 출석·아케인리버 "6종" 근거 추적(공식 표 나오면 반영) | 데이터 문서 | 2.2 #1 · 2.4 #5·#6 |
| **P3** | 노후 테스트 정리(033b 직업 스크립트 2 FAIL — `!==` 리터럴·`id="job-search"` 스테일) · 통합검색·로컬 검색에 메이플 보스/직업 노출 확대 검토 | `tests/033b`(이번 범위 밖) | 2.1 실행 결과 |

---

## 부록 A. 재현 명령 (읽기 전용, 2026-12-29 실행)

```bash
# ARC 통합검색 기준선 덤프(Node 22.14.0, unified-search.ts를 임시 디렉터리로 복사 후 --experimental-strip-types)
#   결과: count 749 · sources 9/9 ok · types {champion:173, duo:432, deck:11, item:44, mission:52, character:20, coupon:2, tool:15}
#   머지 82항목: count 831 · buildUnifiedIndex 22.02 ms · 정확 일치 충돌 1(퀸)
#   필터: ?game=arc-raiders → 1건(tools:tool:arc-raiders-weapon-loadout-tier), ?game=maplestory → 2건

# tests/149a_meta — 기준 원본(source c68f02b)
python3 -m pytest tests/149a_meta/ -q
#   → 5 failed, 47 passed  (ARC: test_maps_and_resources FAIL '묻힌 도시' vs '파묻힌 도시')

# tests/149a_meta — PR #379 HEAD(2447ce6) detached 워크트리
python3 -m pytest tests/149a_meta/test_149a_meta_deltas.py::TestArcLoadoutCompareV2 -v
#   → 1 failed (test_header: 2.12.0 vs 2.11.0), 7 passed (test_maps_and_resources PASS)

# 메이플 관련 스위트(기준 원본)
python3 tests/033b/maplestory/test_maplestory_jobs.py      # 실패 2건(스테일)
python3 -m pytest tests/099c tests/105b tests/100b -q     # 099c 8p/1s · 105b 6p · 100b 11p
python3 tests/099a/test_099a_seo_data.py                  # 394 passed · 1 failed(LoL, 메이플 PASS)
python3 tests/102a/test_102a_seo_data.py                  # 199 passed · 0 failed
python3 -m pytest tests/148a/test_148a_multigame_data.py -q  # 메이플 integrity PASS (2 failed는 실버·ARC)
/workspace/tools/node/bin/node tests/099c/tool-pages.test.js  # ALL PASS
/workspace/tools/node/bin/node tests/105b/tool-pages.test.js  # passed
python3 scripts/verify_gacha_calculators_math.py --json   # total 30 · pass 28 · fail 0 · unverified 2 (메이플 2종 fail 0)
```

## 부록 B. 참고 링크

**저장소**
- 기준 `origin/source`: `c68f02b197dc2b550e699f1dccbe249318312ca9` · PR #379(Draft, 참고): https://github.com/GoldMir-95/goldmir-95.github.io/pull/379 (`2447ce6ef99205b1eae813b613af74c32dde1a65`)
- 이슈 #32: https://github.com/GoldMir-95/goldmir-95.github.io/issues/32
- 관련 문서: `docs/202a-arc-ko-audit.md`(202-A 한글명 검수 82항목) · `docs/216a-arc-data-audit.md`(216-A ARC 읽기 전용 감사) · `docs/099a-next-seo-data.md` · `docs/105b-starforce-convene-data.md` · `docs/domain-migration-localstorage.md`

**공식(2026-12-29 조회)**
- 결정석: https://maplestory.nexon.com/news/update/813 · https://maplestory.nexon.com/news/update/815 · https://maplestory.nexon.com/news/update/816 · https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458 · https://maplestory.nexon.com/guide/n23gameinformation/articles/459
- 스타포스: https://maplestory.nexon.com/news/update/767 · https://maplestory.nexon.com/Testworld/news/all/88 · https://maplestory.nexon.com/Guide/N23GameInformation/Articles/412 · https://gi.maplestory.nexon.com/Guide/GameInformation/ItemEnhancement/StarforceEnforcement · https://maplestory.nexon.com/News/Notice/133192
- 숙제/콘텐츠: https://maplestory.nexon.com/news/update/806 (1.2.416) · https://maplestory.nexon.com/Guide/N23GameInformation/Articles/468 (무릉도장) · https://maplestory.nexon.com/Guide/N23GameInformation/Articles/470 (에픽 던전) · https://maplestory.nexon.com/Guide/N23GameInformation/Articles/391 (길드 콘텐츠) · https://maplestory.nexon.com/guide/n23gameinformation/articles/396 (심볼) · https://gi.maplestory.nexon.com/Guide/GameInformation/SpecialContents/MonsterPark
- 패치 공지: https://maplestory.nexon.com/News/Notice/150701 (1.2.422(4), 12-22) · https://maplestory.nexon.com/News/Notice/All/150715 (1.2.422(5), 12-26) · https://maplestory.nexon.com/news/update (목록) · https://maplestory.nexon.com/news/notice (목록)
- Open API: https://openapi.nexon.com/game/maplestory/?id=57 (스케줄러 `GET /maplestory/v1/scheduler/character-state`) · https://openapi.nexon.com/ko/support/notice/3482567/ (2026-06-24 스케줄러 API 공지)
