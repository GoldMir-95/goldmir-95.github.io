# UNIFIED-GAME-DATA.md — 게임 자료 단일화(SSOT) 설계와 1차 적용

> 업무 019-A · 2026-12-18 · 대상 저장소 `GoldMir-95/goldmir-95.github.io` · 기준 브랜치 `source`(`b7e1ef4`)
> 관련: [BUGS.md](../BUGS.md) `B-2`·`B-5` · [HANDOFF.md](../HANDOFF.md) 미완료 1순위 · [ROADMAP.md](../ROADMAP.md) #10

이 문서는 **게임별 자료(캐릭터·보스·임무·수치)를 어디에 두고, 누가 읽고, 어떻게 검사하는지**를 정합니다.
1차로 실버 팰리스 허브 1종에 적용했고, 나머지 13종은 같은 규칙으로 옮깁니다(6장).

---

## 1. 문제 — 지금 자료가 어디에 있는가

`BUGS.md B-2`의 요약: 게임 허브 HTML 안에 자료가 인라인 JSON·JS 상수로 흩어져 있고, 같은 수치가
`data/guides/*.json` 본문에도 있어 **이중 관리** 상태다. 가이드만 고치고 허브를 안 고치면 화면 간
수치가 갈라진다(실제로 '읽기 시간 12분→18분', '무료 캐릭터 3명→6명' 드리프트가 있었다).

전수 조사 결과(2026-12-18, `source` = `b7e1ef4` 기준 · 크기는 UTF-8 바이트):

| 허브 (`site/extra/…`) | HTML | 자료가 있는 자리 | 자료 크기 | 가이드 중복 |
|---|---|---|---|---|
| **silver-palace** | 360 KB | 인라인 JS 상수 14종(`sheetRows`·`ROSTER`·`CHAR_GUIDE`·`BOSS_RESIST`·`ATTR_*`…) + 본문 보스 표 12행 + JSON-LD FAQ | **103 KB** | **18편** (가이드 18개가 인원·천장·활력 수치를 다시 적음) |
| lol | 166 KB | `<script type="application/json" id="lol-data">` | 57.8 KB | 없음 (`lol-data.new.json`·`assemble_lol.py` 잔여물 있음 — B-8) |
| tft | 114 KB | `#tft-data` | 60.3 KB | 없음 |
| starrail | 166 KB | 인라인 `ROSTER`(46.6 KB)·`ROUTINE`·`MODES` | ~50 KB | 없음 |
| pokemon | 89 KB | `#pkm-data` | 25.9 KB | 없음 |
| sts2 | 101 KB | `#st-data` | 27.7 KB | 없음 |
| wuwa | 120 KB | 인라인 `ROSTER`(20.6 KB)·`ROUTINE`·`CODES_*` | ~23 KB | 없음 |
| arc-raiders | 89 KB | `#arc-data` + 인라인 `CHECKS`(3.3 KB) | 22.5 KB | 없음 |
| genshin | 139 KB | 인라인 `ROSTER`(19.3 KB)·`REACTIONS`·`ROUTINE`·`CODES_*` | ~25 KB | 없음 |
| maplestory | 97 KB | `#maple-data` | 18.0 KB | 없음 |
| my (플랫폼) | 200 KB | `TASKS`(6.9 KB)·`EVENTS`(2.7 KB)·`GAMES`(2.0 KB)·`SP_ROSTER`(1.9 KB) | ~13 KB | 게임 허브·가이드와 게임명·일일 숙제가 겹침 |
| calendar (플랫폼) | 73 KB | `EVENTS`(10.9 KB)·`GAMES`(0.5 KB) | ~11 KB | `feed`·`my` 와 일정 항목이 겹침 |
| feed (플랫폼) | 84 KB | `ITEMS`(17.6 KB)·`GAMES`(1.3 KB) | ~19 KB | `calendar`·가이드와 소식이 겹침 |
| codes (플랫폼) | 67 KB | 없음 — `site/static/js/nexa-shared-data.js` 를 읽음 (**이미 단일화된 모범 사례**) | 0 | — |

정리하면 중복은 네 가지 형태입니다.

1. **같은 자료를 허브 안에만 둔 형태** — silver-palace·genshin·starrail·wuwa (인라인 JS 상수).
2. **허브 안 JSON 섬** — lol·tft·pokemon·sts2·maplestory·arc-raiders (형태는 낫지만 여전히 HTML 안).
3. **허브 ↔ 가이드 문장 중복** — silver-palace 18편이 인원·천장·활력·보스 수를 문장으로 다시 적음.
4. **허브 ↔ 허브 중복** — `my`·`calendar`·`feed` 가 게임 목록·일정·소식을 각자 들고 있음.

---

## 2. 설계 — 한 폴더가 진실, 빌드가 배포본을 만든다

```
data/game-data/<slug>/                 ← 사람이 고치는 유일한 자리 (SSOT)
  meta.json        신원·버전·확인일·섹션 목록·허브 경로·inline_guard
  characters.json  로스터·다른 표기·캐릭터 해설
  attributes.json  속성·역할·공명 등 규칙 자료
  bosses.json      보스 저항·표 행 매핑(row = 표 행 id)
  missions.json    임무 시트
  facts.json       문장에 숫자로 등장하는 확정 값(선택. 파생 값은 적지 않음)
        │
        │  scripts/game_data.py  (로드 → 스키마·참조·중복 검증 → facts 계산)
        ▼
dist/assets/data/game-data/<slug>.js     window.NEXA_GAME_DATA["<slug>"] = {…}   ← 허브가 읽는 파일
dist/assets/data/game-data/<slug>.json   같은 내용의 순수 JSON               ← 검사·도구가 읽는 파일
dist/assets/data/game-data/index.json    게임 목록·facts 요약
        │
        ├─ site/extra/<slug>/index.html  <script src="…/<slug>.js"> → SP_DATA / SP_SECTION()
        ├─ scripts/check_build.py        번들 최신성·허브 하드코딩·문장 속 숫자 게이트
        └─ tests/verify_game_data_v1.py  정합성·음성 테스트·표↔자료 대조
```

**왜 JSON 을 런타임 `fetch` 하지 않는가**: 허브는 자료를 화면 첫 렌더에서 동기적으로 씁니다.
`fetch` 로 바꾸면 렌더 순서·첫 화면이 달라지고(빈 도감 → 나중에 채워짐) 회귀 위험이 큽니다.
그래서 `nexa-shared-data.js`(리딤 코드)와 같은 **"빌드가 만든 JS 번들 + 전역 객체"** 방식을 씁니다.
자료를 고칠 때는 JSON 만 고치고 다시 빌드합니다 — `dist/` 는 언제나 산출물입니다.

### 2.1 스키마 규칙 ( `scripts/game_data.py` 가 강제 )

- `meta.schema` = 1, `meta.slug` = 폴더 이름, `meta.checked_at` 필수.
- `characters.roster[]`: `id`·`name`·`en`·`rarity`·`attr`·`role`·`roleLabel`·`obtain`·`obtainLabel` 필수.
  `id`·표시 이름은 중복 금지(파티 편성이 이름으로 찾음), `attr` 은 `attributes.info` 키, `role` 은 `attributes.roleOrder`,
  `obtain` 은 `free|banner|soon` 중 하나. `characters.guide` 키는 로스터와 정확히 일치.
- `bosses.resist[]`: `row` 필수이며 **허브 보스 표의 행 id(`boss-<row>`)와 같아야** 함. 같은 행에 같은 속성 중복 금지.
- `missions.rows[]`: `slug` 중복 금지, `status` 는 `published|draft`, `steps` 비어 있으면 오류.
- `facts.json`: 양의 정수만. **파생 값(로스터 인원·보스 표 행 수·속성 수·무료 인원)은 적지 않습니다** —
  `derive_facts()` 가 자료에서 계산해 같은 키로 채우고, 양쪽 값이 다르면 빌드가 멈춥니다.

### 2.2 허브가 자료를 읽는 규칙

```html
<script src="{{BASE}}/assets/data/game-data/silver-palace.js?v={{BUILD_ID}}"></script>
<script>
const SP_DATA = (window.NEXA_GAME_DATA || {})["silver-palace"] || {};
function SP_SECTION(group, name) { const s = SP_DATA[group] || {}; return s[name]; }
const ROSTER = SP_SECTION("characters", "roster") || [];   // ← 값을 다시 적지 않습니다
```

- 자료 스크립트는 **자료를 처음 쓰는 인라인 스크립트보다 앞**에 옵니다(클래식 스크립트는 순서 보장).
- 번들을 못 읽으면 `console.error` + 빈 배열 폴백으로 **페이지가 죽지 않게** 합니다.
- `localStorage` 키(`sp_favs` 등)와 저장 형식은 **건드리지 않습니다**(BUGS.md 0장 규칙).

### 2.3 문장 속 숫자는 어떻게 지키나

가이드 18편의 문장을 템플릿으로 바꾸는 일은 2차 과제입니다. 1차에서는 **드리프트를 빌드 실패로** 만듭니다.
`game_data.FACT_RULES` 가 자료에서 계산한 값과 문장의 숫자를 대조합니다.

| 규칙 | 문장 예 | SSOT 값 |
|---|---|---|
| `캐릭터 N명` (`한정 ` 앞말은 제외) | "실버 팰리스 캐릭터 20명 총정리" | `facts.roster.total` = 20 |
| `보스 N종` (`게이트 ` 앞말은 제외) | "보스 12종 패턴·약점 속성" | `facts.bosses.table_rows` = 12 |
| `N속성` | "7속성 상성" | `facts.attributes.count` = 7 |
| `게이트 N종` | "게이트 8종 클리어 공략" | `facts.gates.count` = 8 |
| `활력 상한은 N` | "활력 상한은 240이고" | `facts.vitality.cap` = 240 |
| `한정 캐릭터 공연은 N회` | "한정 캐릭터 공연은 100회" | `facts.pity.limited` = 100 |

1차 적용 시 대조한 문장: **게이트 17 · 로스터 15 · 보스 표 15 · 속성 20 · 천장 2 · 활력 2회**(허브+가이드 합계).
값이 어긋나면 `check_build.py` 가 `오류` 로 멈춥니다.

---

## 3. B-2·B-5 가 이 구조에서 해소되는 방식

**B-2(허브·가이드 이중 데이터)**
- 구조: 허브는 자료를 들고 있지 않고 `assets/data/game-data/<slug>.js` 하나만 읽습니다. 값을 고치는 자리는
  `data/game-data/<slug>/*.json` 뿐입니다.
- 검사 ①: `check_build.py check_game_data` — ⑴ 번들이 JSON 과 바이트까지 같은지(dist 수동 편집 차단)
  ⑵ 허브 HTML 에 `inline_guard` 이름(ROSTER·BOSS_RESIST·CHAR_GUIDE·sheetRows…)이 리터럴로 다시 들어오면 오류
  ⑶ 문장 속 숫자가 SSOT 와 다르면 오류.
- 검사 ②: `tests/verify_game_data_v1.py` — 보스 표 행 id·속성 ↔ `bosses.json` 대조(표를 고치고 자료를 안 고치면 실패),
  스키마 정합성, 검사기 자체의 음성 테스트(나쁜 자료 11종을 실제로 잡는지).

**B-5(허브 인라인 JS 테스트 공백)**
- 자료가 JSON 으로 분리되어 **DOM 없이 검증 가능한 부분이 크게 늘었습니다**: `tests/run_js_tests.py run_game_data_v1`
  이 번들을 quickjs 로 실행해 로스터 20·무료 6·속성 7·보스 표 12행·임무 52건, 첫 캐릭터·마지막 보스 속성,
  게임별 키 분리(다른 게임 자료를 덮어쓰지 않음), 번들==SSOT 를 확인합니다.
- 남은 공백: 허브의 **화면 조작 코드**(탭·필터·모달)는 여전히 브라우저 확인이 필요합니다. 1차에서는
  전/후 dist 를 같은 질문으로 찍는 실브라우저 대조로 대신했습니다(4.3).

---

## 4. 1차 적용 — 대표 게임: 실버 팰리스

### 4.1 왜 이 게임인가

| 후보 | 중복 규모 | 가이드 중복 | 위험 | 판정 |
|---|---|---|---|---|
| **silver-palace** | 103 KB 인라인 JS 14종 + 본문 표 | **18편** | 큼(최대 허브) | **선정** — B-2 의 예시 그 자체이고 효과 최대 |
| starrail·tft·lol | 50~60 KB | 없음 | 큼(탭·계산기 많음) | 2차 |
| pokemon·sts2·wuwa·genshin | 20~25 KB | 없음 | 중간 | 2차 |
| my·calendar·feed | 11~19 KB | 허브끼리 겹침 | 큼(플랫폼 핵심) | 3차(허브끼리 중복이라 규칙 추가 필요) |

`#20`(한국어 홈 인라인 검색 잘림)은 `site/static/css/style.css`·홈 템플릿 작업이라 충돌하지 않습니다.
`#8`·`#9`·`#10` 은 홈·코드센터·MY 집계와 스크린샷 자동화로, 이번 변경 파일(`site/extra/silver-palace/`,
`data/game-data/`, `scripts/game_data.py`, `tests/verify_game_data_v1.py`)과 겹치지 않습니다.

### 4.2 무엇을 옮겼나 (14종 → JSON)

| 허브 상수 | JSON 위치 | 크기(전 → 후) |
|---|---|---|
| `sheetRows` (임무 52건) | `missions.json` | 78,981 B → HTML 에서 제거 |
| `CHAR_GUIDE` (캐릭터 해설 20명) | `characters.json` | 13,658 B → 제거 |
| `ROSTER` (캐릭터 20명) | `characters.json` | 6,411 B → 제거 |
| `BOSS_RESIST` (보스 저항 13항목·표 12행) | `bosses.json` | 849 B → 제거 |
| `ATTR_RESONANCE`·`ROLE_TIP`·`ROLE_LABEL`·`ROLE_ORDER`·`ATTR_INFO`·`ATTR_NOTE`·`ATTR_SOURCE`·`SQUAD_ROLE_*` | `attributes.json` | 3,749 B → 제거 |
| `ROSTER_AKA` (다른 표기 6건) | `characters.json` | 326 B → 제거 |
| 확정 수치(천장·활력·게이트) | `facts.json` | 신규 |

### 4.3 전후 비교 (실측)

| 항목 | 전 (`b7e1ef4`) | 후 | 변화 |
|---|---|---|---|
| `site/extra/silver-palace/index.html` | 360,098 B · 5,143줄 | 258,663 B · 3,795줄 | **-28.2%** · -1,348줄 |
| `dist/silver-palace/index.html` | 367,750 B · gzip 92,482 | 266,305 B · gzip 62,616 | **-27.6%** · gzip -32.3% |
| 인라인 자료 리터럴 | 14종 103,054 B | **0** | 전부 제거 |
| `dist/assets/data/game-data/silver-palace.js` | — | 99,465 B · gzip 30,956 | 신규 |
| 위 두 파일 gzip 합 | 92,482 B | 93,573 B | **+1.2%**(요청 1회 추가, 전송량은 사실상 동일) |
| `dist` 파일 수 | 182 | 185 | +3 (`<slug>.js`·`.json`·`index.json`) |
| 허브 DOM·동작 | — | 동일 | 아래 대조 결과 |

> 크기만 보면 "HTML 은 줄고 JS 가 늘어 총량은 비슷"합니다. 이 작업의 목적은 전송량 절감이 아니라
> **값을 고치는 자리를 하나로 만드는 것**입니다. 지금은 자료가 HTML 파싱에 묶여 캐시되지 않지만,
> 분리 후에는 자료 번들만 캐시되고 2차에서 가이드·다른 화면이 같은 JSON 을 재사용할 수 있습니다.

**실브라우저 전/후 대조**(Playwright Chromium, 로컬 정적 서버, 1280×900 · 390×844)

- 같은 시드(`sp_favs`·`sp_steps`·`nexa:sp:roster:v1`·`sp_squad`·`sp_theme`·`nexa:sp:party:v1`)를 넣고
  도감·임무 검색·상세·속성/상성(`jumpToBoss`)·활력 천장 계산·추리(로마 숫자)·루틴·가이드 탭을 순회하며
  DOM 텍스트·카드 수·표 행 수·계산 결과·`localStorage` 전체를 캡처 → **의미 있는 차이 0건**
  (달라진 것은 `nexa:analytics:v1` 의 타임스탬프와 "완충 예상 시각" 분 단위뿐).
- 1280·390 양쪽에서 가로 넘침 0. 콘솔 오류 0(외부 `giscus.app` 404 2건은 전/후 동일하게 발생하는 기존 현상).
- 저장 데이터 복원 확인: 시드한 `nexa:sp:roster:v1` 3명 → "3명" 표시, `sp_squad` 2명 → SLOT 1·2 복원,
  `sp_steps` 2건 → 임무 상세 "진행 순서 2/6", `sp_theme: dark` → 다크 테마, 파티 저장 `nexa:sp:party:v1` 유지.

---

## 5. 검사 · 빌드 명령

```bash
python3 scripts/game_data.py --check          # 자료 정합성만 (빌드 없이, 빠름)
python3 scripts/build.py --clean              # dist 생성 + assets/data/game-data/*.js
python3 scripts/check_build.py                # 번들 최신성·허브 하드코딩·문장 숫자 게이트 (오류 0/경고 0)
python3 tests/verify_game_data_v1.py          # 정합성·음성 테스트·보스 표 대조
python3 -W error tests/run_js_tests.py        # run_game_data_v1 포함 22종
```

---

## 6. 나머지 게임 확장 계획

| 단계 | 대상 | 방법 | 예상 효과 |
|---|---|---|---|
| **2-A** | lol·tft·pokemon·sts2·maplestory·arc-raiders (이미 JSON 섬) | 섬 내용을 `data/game-data/<slug>/*.json` 으로 그대로 옮기고 허브는 `SP_SECTION` 과 같은 2줄 접근으로 교체. 스키마는 공통(`meta`·`characters`·`attributes` 필수) + 게임별 섹션 추가 | HTML -18~60 KB, 인라인 자료 0 |
| **2-B** | genshin·starrail·wuwa (인라인 JS 상수) | `ROSTER`·`ROUTINE`·`CODES_*`·`REACTIONS` 를 섹션으로 분리. `starrail` 이 최대(46.6 KB) | HTML -20~50 KB |
| **2-C** | 실버 팰리스 가이드 18편 | 문장 속 숫자를 `{{fact:silver-palace.roster.total}}` 같은 빌드 치환으로 바꿔 FACT_RULES 대조를 없앰(문장 자체가 계산됨) | 드리프트 0 |
| **3** | my·calendar·feed (플랫폼 허브끼리 중복) | 게임 목록·일정·소식을 `data/platform/*.json` 으로 올리고 세 허브가 공유. `codes` 가 이미 쓰는 `nexa-shared-data.js` 패턴을 넓힘 | 허브끼리 수치 불일치 제거 |
| **4** | 새 게임 추가 | 아래 체크리스트 | — |

### 새 게임을 이 구조로 추가할 때

1. `data/game-data/<slug>/meta.json` (+ `characters.json`·`attributes.json`, 필요하면 `bosses`·`missions`·`facts`).
2. `python3 scripts/game_data.py --check` — 스키마·참조 오류 0 확인.
3. 허브 `index.html` 에서 자료 리터럴을 지우고 `<script src="{{BASE}}/assets/data/game-data/<slug>.js?v={{BUILD_ID}}">`
   + `SP_DATA`/`SP_SECTION` 접근으로 교체. `meta.json` 의 `hub.path`·`hub.inline_guard` 에 그 이름들을 적습니다.
4. `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/verify_game_data_v1.py`.
5. `FACT_RULES` 에 그 게임의 문장 규칙이 필요하면 `scripts/game_data.py` 에 추가(게임별 규칙표는 2차에 분리 예정).

---

## 7. 손대면 안 되는 것

- `dist/assets/data/game-data/*` 직접 수정 — 다음 빌드에서 사라지고 `check_build.py` 가 오류로 잡습니다.
- 허브 HTML 에 자료를 다시 적기 — `inline_guard` 에 적힌 이름은 즉시 오류입니다.
- `localStorage` 키·형식 변경 — 저장 데이터가 끊깁니다(BUGS.md 0장).
- `facts.json` 에 파생 값(로스터 인원 등)을 손으로 적기 — 계산값과 다르면 빌드가 멈춥니다.
- 자료 파일을 게임별로 새로 만들 때 `meta.sections` 에 적지 않고 파일만 추가 — 번들에 실리지 않습니다.
