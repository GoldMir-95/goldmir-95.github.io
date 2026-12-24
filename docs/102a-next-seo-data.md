# 102-A 7차 검색 유입 데이터·FAQ 초안 (메이플스토리 스타포스 · 명조 튜닝)

> 업무 102-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `15d6bf5e3d4bd7bc7c5ffb8767339775fc741bf1` (`15d6bf5`) → 작업 브랜치 `feat/102a-seo-guides-and-pity-seo7`
> 담당 파일: 이 문서(신규) · `tests/102a/test_102a_seo_data.py`(신규) · `data/guides/lol-aram-mayhem-augment-guide.json` · `data/guides/maplestory-weekly-boss-crystal-guide.json` · `data/guides/genshin-starrail-wuwa-stamina-routine-guide.json` · `data/source-labels.json`(신규 출처 라벨 31개 en/zh-Hant 대조 추가) — 그 외 수정 없음
> `data/tool-pages.json` · `scripts/*` · `site/extra/*` · `site/static/*` · `HANDOFF.md` · `CHANGELOG.md` · `BUGS.md` · `.github/workflows/*` · `main`은 건드리지 않았고, `dist/`는 빌드 검증 뒤 원복해 커밋에 넣지 않습니다. 아래 페이지 선언은 **초안(draft)**이며 이 PR에는 넣지 않았습니다.

## 0. 요약

- **① 작업 1 — 에버그린 SEO 가이드 3편(3언어=9페이지)**: `data/guides/`에 새 JSON 3개를 넣어 `scripts/build.py`가 ko·en·zh-Hant 가이드 페이지 9장으로 빌드합니다.
  1. `lol-aram-mayhem-augment-guide` — 롤 증바람(아수라장) 증강 3택 선택법·등급별 S 참고 티어 20종·챔피언 24명 예시·패치 26.24 공식 변경 9종 (→ `/lol/aram-augment-tier/`)
  2. `maplestory-weekly-boss-crystal-guide` — 주간 보스 결정석 상위 12종(2026-09-17 개편)·파티 분배·월간 검은 마법사·판매 90개 (→ `/maplestory/boss-crystal-calculator/`)
  3. `genshin-starrail-wuwa-stamina-routine-guide` — 원신 레진·스타레일 개척력·명조 웨이브플레이트 회복 시간·상한 초과 처리·일일 루틴 비교 (→ `/genshin/resin-calculator/`·`/starrail/trailblaze-power-calculator/`·`/wuwa/waveplate-calculator/`)
- **② 작업 2 — 7차 독립 SEO 도구 데이터·FAQ 초안 2종**
  1. **메이플스토리 스타포스 기대비용 계산기** `/maplestory/starforce-calculator/` (허브 `#tab-starforce`) — 허브 인라인 스크립트 `BASE`/`DIV`/`STATS`·`calcSF()` SSOT와 1.2.401 공식 확률 표(15~29성)를 대조하고, 10~14성 확률·비용식·스탯표·기대값 모델은 `official: false`로 구분했습니다.
  2. **명조 튜닝(천장) 확률·별의 소리 계산기** `/wuwa/convene-calculator/` (허브 `#tab-guide`) — Kuro 공식 Convene Details의 0.8%·평균 1.8%·80천장·캐릭터 50/50·무기 100% 확정·이월(`official: true`)과 별의 소리 160 교환비·소프트 천장 약 66회 추정·평균 55.56뽑(`official: false`)을 엄격히 나눴습니다.
- **③ 공통 규칙**: 세 가이드 모두 `sources[]`에 `label`·`url`·`verified_at: 2026-12-24`를 넣었고, `en`·`zh-Hant` 텍스트에 한글 문자가 0자입니다(테스트 검증). 공식 수치와 커뮤니티·편집 참고값은 본문·표에서 '공식/참고'로 표시했습니다.

---

## 1. 작업 1 — 에버그린 SEO 가이드 3편

### 1.1 세 가이드 요약

| # | 파일 | 게임 · 주제 | 기준 데이터 | 내부 링크(본문 경로 표기) | 공식 출처(확인일 2026-12-24) |
|---|---|---|---|---|---|
| 1 | `data/guides/lol-aram-mayhem-augment-guide.json` | LoL 증바람(아수라장) 증강 3택·등급별 핵심 증강 | 패치 26.24(2026-12-08) · 허브 `#lol-data` augments 83종·champs 24명(dataChecked 2026-12-15) · 099-A SSOT | `/lol/aram-augment-tier/` | Riot 26.24 패치 노트(ko/en) |
| 2 | `data/guides/maplestory-weekly-boss-crystal-guide.json` | 메이플 주간 보스 결정석 상위 12종·파티 분배 | 2026-09-17 개편(1.2.419)·10-22(1.2.420) · 허브 `#maple-data` bosses 56종 · 099-A SSOT | `/maplestory/boss-crystal-calculator/` | maplestory.nexon.com/news/update/813·815·816 |
| 3 | `data/guides/genshin-starrail-wuwa-stamina-routine-guide.json` | 원신 레진·스타레일 개척력·명조 웨이브플레이트 회복·루틴 | 096-A(원신·스타레일)·097-A(명조) SSOT + 허브 계산기 | `/genshin/resin-calculator/`·`/starrail/trailblaze-power-calculator/`·`/wuwa/waveplate-calculator/` | HoYoverse Help Center·HoYoWiki 2970/179/1409/583·공식 업데이트 안내·명조 공식 1190/1109/827/3194 |

- 세 파일 모두 기존 `data/guides/*.json` 스키마(`slug`·`game: null`·`published_at`·`updated_at`·`tags`·`title{ko,en,zh-Hant}`·`summary`·`sections[]`(`id`·`title`·`blocks[]` p/h3/note/list/ol/table)·`faq[]`·`sources[]`)를 그대로 따릅니다.
- 가이드 본문은 `scripts/build.py`의 `render_blocks()`가 텍스트를 이스케이프해 렌더링하므로 HTML 링크를 넣지 않고, 내부 링크 경로(`/lol/aram-augment-tier/` 등)를 `p`·`ol`·`note` 본문에 그대로 적었습니다. 기존 가이드와 같은 방식입니다.
- `game`은 레지스트리(`data/registry.json`) 밖의 독립 허브(lol·maplestory·genshin·starrail·wuwa)라 `null`로 두었고, 허브 연결은 빌더가 slug 접두사(`lol-`·`maplestory-`·`genshin-`)로 자동으로 붙입니다. 3언어(ko·en·zh-Hant)×3편 = 9페이지가 `dist/{ko,en,zh-hant}/guides/<slug>/index.html`에 생성됩니다.

### 1.2 가이드별 핵심 수치

**가이드 1 — LoL 증강 (패치 26.24)**

- 허브 `#lol-data` augments 83종: 프리즘 28·골드 31·실버 24 / 참고 티어 S 20·A 20·B 23·C 12·D 8 / S 등급 분포 프리즘 9·골드 7·실버 4.
- 프리즘 S 9종: 양손잡이·거인 학살자·무한 반복·기본으로 돌아가기·미친 과학자·거인·궁극의 히드라·유레카·광대 대학 / 골드 S 7종: 붐 앤 베이스·운명의 무기·장갑 충격·벌이다!!!·탱크 엔진·죽지 않아·퀘스트: 강철 같은 심장 / 실버 S 4종: 도주 계획·육중한 힘·민병대·강타자.
- 픽률 vs 티어: 골드 픽률 1위 되풀이 8.0%(B), 프리즘 픽률 1위 보석 건틀릿 7.3%(C) — 픽률과 티어가 어긋나는 예로 본문에 명시.
- 챔피언 예시 10명(애쉬·아리·징크스·럭스·브랜드·이즈리얼·소나·야스오·블리츠크랭크·티모)의 7종 점수 상위 3개. 점수 등급 컷 S+ 94·S 88·A 80·그 외 B, NEXA 편집 추천(실경기 표본 없음).
- 26.24 공식 변경 9종: 아티스트 보호·트럼펫 폭발·갈라진 하늘 업그레이드·궁극의 히드라·전부 다 무너뜨려·거인의 결의·묵직한 한 방·원 히트 원더·방출 역장. 그중 5종이 허브 83종에 없고, '묵직한 한 방'은 공식 효과와 허브 효과가 달라 대조 필요 — 본문에 기록.

**가이드 2 — 메이플 주간 보스 결정석 (2026-09-17 개편)**

- 상위 12종 합계 50,635,400,000 메소(506억 3,540만). 1위 발드릭스 익스트림 9,600,000,000(참고) ~ 12위 유피테르 노멀 1,560,000,000(공식). 12위 유피테르 노멀과 13위 카링 하드가 1,560,000,000 동률.
- 상위 12종 중 공식 가격 4종(유피테르 하드·카링 익스트림 — 2026-10-22 공지, 선택받은 세렌 익스트림·유피테르 노멀 — 2026-09-17 공지), 커뮤니티 참고 8종.
- 파티 1인 몫 합계: 2인 25,317,700,000 · 4인 15,979,683,333 · 6인 15,080,900,000 (divisor = min(party, boss.max)).
- 월간 검은 마법사 하드 465,000,000·익스트림 5,680,000,000(2026-10-01 적용), 월간 합계 6,145,000,000. 주간 12종과 분리.
- 판매 한도 메이플ID당 주 90개(2026-11-19 1.2.421), 캐릭터당 판매 12개 제한 삭제·차액 판매 삭제(1.2.419), 챌린저스·스페셜 월드 별도 계산 — 공식. 처치 12종·7일 1회·목요일 0시 초기화·월간 주기·파티 분할·최대 인원 — 참고.

**가이드 3 — 원신·스타레일·명조 행동력 회복 비교**

| 게임 | 상한 | 1 회복 | 0→가득 | 하루 회복 | 상한 초과 |
|---|---|---|---|---|---|
| 원신 퓨어 레진 | 200 (공식) | 8분 (공식) | 1,600분=26시간 40분 | 180 (계산) | 회복 정지 |
| 스타레일 개척력 | 300 (공식) | 6분 (공식) | 1,800분=30시간 | 240 (계산) | 예비 개척력 18분에 1·최대 2,400·1회 300 (공식) |
| 명조 웨이브플레이트 | 240 (참고) | 6분 (참고) | 1,440분=24시간 | 240 (계산) | 결정 12분에 1·최대 480 (공식) |

- 콘텐츠 소모: 원신 비경·지맥 20·주간 30(주 3회 후 60) 공식, 필드 보스 40 참고 / 스타레일 유물·차원 40·전쟁의 여운 30 참고(주 3회 공식) / 명조 연성·모의 40·보스·주간·테이싯 60 참고.
- 명조 상한 240·6분에 1은 Kuro 공식 게시물에서 문장을 확인하지 못해 참고 수치로 표시했습니다(097-A 기록과 동일).

### 1.3 `data/guides` 파일 규칙 점검 포인트

- `slug` = 파일 이름, `published_at`/`updated_at` = `2026-12-24`, `sources[].verified_at` = `2026-12-24`, 모든 URL https.
- `en`·`zh-Hant` 값 전체(제목·요약·섹션 제목·표 머리/셀·목록·note·FAQ)에 한글 음절(`U+AC00~U+D7A3`·자모·호환 자모) 0자 — `tests/102a/test_102a_seo_data.py`가 검사합니다.
- 영문·중문 고유명사(증강·보스 이름)는 뜻을 옮긴 작업명이며 그 사실을 본문 note에 밝혔습니다.

---

## 2. 작업 2 — 7차 독립 SEO 도구 데이터·FAQ 초안

### 2.1 선정 요약

| # | 후보 | 독립 URL(예정) | 허브 · 앵커(실존) | 원본 데이터(SSOT) | 공식 출처(확인일 2026-12-24) |
|---|---|---|---|---|---|
| 1 | 메이플스토리 스타포스 기대비용 계산기 | `/maplestory/starforce-calculator/` | `maplestory` · `#tab-starforce` | `site/extra/maplestory/index.html` 인라인 스크립트 `BASE`(30행)·`DIV`·`STATS`·`baseCost()`·`attemptCost()`·`rates()`·`calcSF()`, localStorage `nexa:maple:sf` | 메이플 공식 1.2.401 업데이트 안내 `maplestory.nexon.com/news/update/767`(15~29성 확률·하락 없음·파괴 방지 200%·썬데이 파괴 -30%·30성) · 스타캐치 1.05배 공지 `News/Notice/133192` |
| 2 | 명조 튜닝(천장) 확률·별의 소리 계산기 | `/wuwa/convene-calculator/` | `wuwa` · `#tab-guide` | 허브에 튜닝 데이터 없음 → Kuro 공식 Convene Details(`detail/758`)가 SSOT | Kuro 공식 Convene Details `wutheringwaves.kurogames.com/en/main/news/detail/758`(2024-05-22) |

- **수요 근거의 한계**: 키워드 도구·서치 콘솔을 연결하지 못해 월간 검색량은 미확인(정성 판단)입니다.
- **앵커**: 두 허브 HTML에 실제 `id`가 있는 `#tab-starforce`·`#tab-guide`를 골랐습니다.
- **로컬 저장 키**: 스타포스는 허브 기존 키 `nexa:maple:sf`를 그대로 씁니다. 명조 튜닝은 허브에 없어 새 키 초안 `nexa:wuwa:convene:v1`을 제안합니다(실제 코드 미반영).
- **명조 지시 문구와 공식 확인**: 지시의 '무기 100% 확정'은 공식 Convene Details의 'Every time a 5-star Weapon is obtained, it's guaranteed to be [featured]'(Featured Weapon Convene)과 일치합니다. 다만 Standard Weapon Convene은 지정 5성 무기 확정이지 픽업 무기 확정이 아니어서 배너를 구분해 적었습니다.

### 2.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 102A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "maplestory-starforce-calculator",
    "hub": "maplestory",
    "slug": "starforce-calculator",
    "anchor": "#tab-starforce",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "메이플스토리 스타포스 기대비용 계산기 — 12~22성 확률·파괴·기대 메소"
    },
    "description": {
      "ko": "메이플스토리 스타포스 강화 단계별 성공·유지·파괴 확률과 기대비용을 계산합니다. 장비 레벨(140~250제)과 시작·목표 성을 고르고 스타캐치·파괴 방지·30% 할인을 반영합니다. 1.2.401 확률 표 기준."
    },
    "lede": {
      "ko": "장비 레벨과 시작·목표 성을 고르면 단계별 성공·유지·파괴 확률과 기대 메소를 보여줍니다. 예를 들어 160제 17성→22성은 스타캐치를 켜면 기대비용 44억 7,841만 메소, 기대 파괴 2.52회, 파괴 없이 도달할 확률 13.4%입니다. 기대값은 시행마다 달라질 수 있는 평균입니다."
    },
    "keywords": [
      "메이플스토리",
      "스타포스",
      "스타포스 계산기",
      "스타포스 기대비용",
      "스타포스 확률",
      "파괴 확률"
    ],
    "aliases": [
      "메이플 스타포스 계산기",
      "메이플 스타포스 기대값",
      "스타포스 파괴 확률"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  },
  {
    "id": "wuwa-convene-calculator",
    "hub": "wuwa",
    "slug": "convene-calculator",
    "anchor": "#tab-guide",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "명조 튜닝(천장) 확률·별의 소리 계산기 — 80천장·50/50·무기 100% 확정"
    },
    "description": {
      "ko": "명조 튜닝의 80회 천장과 5성 0.8% 확률, 캐릭터 50/50·다음 5성 확정, 무기 100% 확정 규칙으로 필요한 별의 소리를 계산합니다. 소프트 천장은 공식이 아닌 추정으로 구분합니다."
    },
    "lede": {
      "ko": "현재 천장 진행과 50/50 상태를 넣으면 픽업 캐릭터·무기를 확정하는 데 필요한 최대 뽑기와 별의 소리를 보여줍니다. 새 계정 기준 픽업 캐릭터는 최대 160뽑(별의 소리 25,600), 무기는 매 5성이 픽업 확정이라 최대 80뽑(12,800)입니다. 1뽑 160 별의 소리 교환비와 소프트 천장은 공식이 아닌 참고값입니다."
    },
    "keywords": [
      "명조",
      "튜닝",
      "명조 천장",
      "명조 튜닝 확률",
      "별의 소리 계산기",
      "명조 뽑기 계산기"
    ],
    "aliases": [
      "명조 픽업 계산기",
      "명조 별의 소리 계산기",
      "명조 무기 천장"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  }
]
```

### 2.3 후보 1 — 메이플스토리 스타포스 기대비용 계산기 (`/maplestory/starforce-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 102A-DATA:maplestory-starforce-calculator -->
```json
{
  "id": "maplestory-starforce-calculator",
  "hub": "maplestory",
  "slug": "starforce-calculator",
  "url": "/maplestory/starforce-calculator/",
  "anchor": "#tab-starforce",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/maplestory/index.html — 인라인 스크립트의 스타포스 SSOT: BASE(30행 = 0→1성~29→30성 성공·유지·파괴 %), DIV(10~21성 비용 제수), STATS(140·150·160·200·250제 15~22성 주스탯·공격력), baseCost()·attemptCost()·starCatch()·rates()·calcSF(), localStorage 'nexa:maple:sf'({lv,from,to,disc,starCatch,shining,destroy30,free,safeguard}). <script id=\"maple-data\">는 bosses·classes·jobs·routine·patch(1.2.422(4)·dataBasis 1.2.421·checked 2026-12-23)만 담고 스타포스 수치는 인라인 스크립트에 있습니다.",
  "game_version_context": "KMS 1.2.422(4) (2026-12-22 21:51 적용) · 스타포스 확률·비용 로직은 1.2.401(2025-03-20) 개편 표와 허브 BASE/DIV 기준",
  "data_meta": {
    "patch_current": "1.2.422(4)",
    "patch_current_since": "2026-12-22",
    "hub_data_basis": "1.2.421",
    "hub_checked": "2026-12-23",
    "equipment_levels": [
      140,
      150,
      160,
      200,
      250
    ],
    "from_stars": [
      10,
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20,
      21,
      22
    ],
    "to_stars": [
      11,
      12,
      13,
      14,
      15,
      16,
      17,
      18,
      19,
      20,
      21,
      22,
      23,
      24,
      25
    ],
    "discount_options": [
      0,
      0.03,
      0.05,
      0.1
    ],
    "toggle_options": [
      "starCatch",
      "shining",
      "destroy30",
      "free",
      "safeguard"
    ],
    "default_state": {
      "lv": 160,
      "from": 17,
      "to": 22,
      "disc": 0,
      "starCatch": true,
      "shining": false,
      "destroy30": false,
      "free": false,
      "safeguard": false
    },
    "official_rate_rows": "15~29성 (1.2.401 공지 표 15행)",
    "hub_reference_rate_rows": "10~14성·30~34성 (허브 BASE, 공식 표 미확인)",
    "max_star_general": 30
  },
  "facts": {
    "official_rate_table_15_to_29": {
      "value": {
        "15": {
          "success_pct": 30.0,
          "maintain_pct": 67.9,
          "destroy_pct": 2.1
        },
        "16": {
          "success_pct": 30.0,
          "maintain_pct": 67.9,
          "destroy_pct": 2.1
        },
        "17": {
          "success_pct": 15.0,
          "maintain_pct": 78.2,
          "destroy_pct": 6.8
        },
        "18": {
          "success_pct": 15.0,
          "maintain_pct": 78.2,
          "destroy_pct": 6.8
        },
        "19": {
          "success_pct": 15.0,
          "maintain_pct": 76.5,
          "destroy_pct": 8.5
        },
        "20": {
          "success_pct": 30.0,
          "maintain_pct": 59.5,
          "destroy_pct": 10.5
        },
        "21": {
          "success_pct": 15.0,
          "maintain_pct": 72.25,
          "destroy_pct": 12.75
        },
        "22": {
          "success_pct": 15.0,
          "maintain_pct": 68.0,
          "destroy_pct": 17.0
        },
        "23": {
          "success_pct": 10.0,
          "maintain_pct": 72.0,
          "destroy_pct": 18.0
        },
        "24": {
          "success_pct": 10.0,
          "maintain_pct": 72.0,
          "destroy_pct": 18.0
        },
        "25": {
          "success_pct": 10.0,
          "maintain_pct": 72.0,
          "destroy_pct": 18.0
        },
        "26": {
          "success_pct": 7.0,
          "maintain_pct": 74.4,
          "destroy_pct": 18.6
        },
        "27": {
          "success_pct": 5.0,
          "maintain_pct": 76.0,
          "destroy_pct": 19.0
        },
        "28": {
          "success_pct": 3.0,
          "maintain_pct": 77.6,
          "destroy_pct": 19.4
        },
        "29": {
          "success_pct": 1.0,
          "maintain_pct": 79.2,
          "destroy_pct": 19.8
        }
      },
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/767"
      ],
      "note": "1.2.401 업데이트 안내(2025-03-20) '스타포스 개편' 표 — 15성 이상 실패 시 하락 없음, 성공·실패(유지)·파괴 확률 15행(15~29성). 허브 BASE[15..29]와 정확히 일치"
    },
    "no_downgrade_15_plus": {
      "value": true,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/767"
      ],
      "note": "1.2.401 '스타포스 15성 이상에서 강화 실패 시 강화 단계가 하락하지 않게 변경'"
    },
    "max_star_30": {
      "value": 30,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/767"
      ],
      "note": "1.2.401 '착용 레벨 제한이 138레벨 이상인 장비의 최대로 적용 가능한 스타포스 강화 단계가 30성으로 증가'"
    },
    "safeguard_cost_200pct_15_to_17": {
      "value": "기본 메소의 200% 추가(파괴 방지)",
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/767"
      ],
      "note": "1.2.401 '파괴 방지 비용이 강화 시 소모되는 기본 메소의 100%에서 200%로 증가'·'스타포스 17성 장비에도 파괴 방지를 적용' — 허브 attemptCost(): 15~17성 safeguard 시 total += c*2"
    },
    "sunday_destroy_reduction_30": {
      "value": 30,
      "unit": "percent, 21성 이하",
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/news/update/767"
      ],
      "note": "1.2.401 썬데이 메이플 '21성 이하에서 스타포스 강화 시 파괴 확률 30% 감소' — 허브 rates(): destroy -= destroy*0.3, 줄어든 만큼 유지 확률로 이동"
    },
    "star_catch_success_1_05x": {
      "value": 1.05,
      "official": true,
      "sources": [
        "https://maplestory.nexon.com/News/Notice/133192"
      ],
      "note": "공지 '스타캐치 성공 시 성공확률은 원래 확률의 1.05배'(15성 기준 31.5%·유지 66.45%·파괴 2.06% 예시). 허브 starCatch(): add = p*0.05"
    },
    "star_catch_destroy_adjustment": {
      "value": "add = p*0.05; destroy' = destroy - add*(destroy/(destroy+maintain))",
      "official": false,
      "basis": "허브 starCatch() 구현식. 공지 133192은 성공 확률 1.05배만 밝히고 파괴·유지 재분배 식은 적지 않음. 허브 공식 표시(pubRates)와 계산(rates)에 같은 식 사용",
      "sources": [
        "https://maplestory.nexon.com/News/Notice/133192",
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "base_rates_10_to_14": {
      "value": {
        "10": [
          52.5,
          47.5,
          0
        ],
        "11": [
          47.25,
          52.75,
          0
        ],
        "12": [
          42.0,
          58.0,
          0
        ],
        "13": [
          36.75,
          63.25,
          0
        ],
        "14": [
          31.5,
          68.5,
          0
        ]
      },
      "official": false,
      "basis": "허브 BASE[10..14]와 나무위키 스타포스 표 일치. 1.2.401 공지 표는 15~29성만 실음",
      "sources": [
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "base_cost_formula": {
      "value": "1000 + L^3 * (s+1)^2.7 / DIV[s]  (DIV[10..21] = 571,314,214,157,107,200,200,150,70,45,200,125; 그 외 200)",
      "official": false,
      "basis": "허브 baseCost()·DIV. 나무위키 비용 표의 공식과 같은 식. 1.2.401 공지는 '17~19성·21성 비용 증가'만 밝히고 식은 싣지 않음",
      "sources": [
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "attempt_cost_rounding": {
      "value": "스타캐치·파괴방지 무관하게 기본 비용에 할인을 곱하고(샤이닝 0.7, 할인권 1-disc는 17성 이하·파괴방지면 +기본비용×2) 10 단위 반올림",
      "official": false,
      "basis": "허브 attemptCost() 구현. 5·10·15성 100%와 할인권은 허브 토글 옵션",
      "sources": [
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "stat_table_15_to_22": {
      "value": {
        "140": {
          "15": [
            40,
            0
          ],
          "16": [
            49,
            8
          ],
          "17": [
            58,
            17
          ],
          "18": [
            67,
            27
          ],
          "19": [
            76,
            38
          ],
          "20": [
            85,
            50
          ],
          "21": [
            94,
            63
          ],
          "22": [
            103,
            78
          ]
        },
        "150": {
          "15": [
            40,
            0
          ],
          "16": [
            51,
            9
          ],
          "17": [
            62,
            19
          ],
          "18": [
            73,
            30
          ],
          "19": [
            84,
            42
          ],
          "20": [
            95,
            55
          ],
          "21": [
            106,
            69
          ],
          "22": [
            117,
            85
          ]
        },
        "160": {
          "15": [
            40,
            0
          ],
          "16": [
            53,
            10
          ],
          "17": [
            66,
            21
          ],
          "18": [
            79,
            33
          ],
          "19": [
            92,
            46
          ],
          "20": [
            105,
            60
          ],
          "21": [
            118,
            75
          ],
          "22": [
            131,
            92
          ]
        },
        "200": {
          "15": [
            40,
            0
          ],
          "16": [
            55,
            12
          ],
          "17": [
            70,
            25
          ],
          "18": [
            85,
            39
          ],
          "19": [
            100,
            54
          ],
          "20": [
            115,
            70
          ],
          "21": [
            130,
            87
          ],
          "22": [
            145,
            106
          ]
        },
        "250": {
          "15": [
            40,
            0
          ],
          "16": [
            57,
            14
          ],
          "17": [
            74,
            29
          ],
          "18": [
            91,
            45
          ],
          "19": [
            108,
            62
          ],
          "20": [
            125,
            80
          ],
          "21": [
            142,
            99
          ],
          "22": [
            159,
            120
          ]
        }
      },
      "official": false,
      "basis": "허브 STATS(주스탯, 공격력). 게임 내 강화 화면 실측·공식 1차 문서 미확인. 23성부터 주스탯이 오르지 않고 공격력만 붙는다는 문구도 허브 기준",
      "sources": [
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "expected_value_model": {
      "value": "단계별 ec = 시도비용/p, ed = d/p, et = 1/p · 합산 비용 = Σec, 기대 파괴 = Σed, 기대 시도 = Σet · 파괴 없이 도달 = Π(p/(p+d))",
      "official": false,
      "basis": "허브 calcSF() 구현. 파괴 시 다시 시작하는 비용은 포함하지 않은 단순 기대값 합산(허브 표시 그대로)",
      "sources": [
        "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
      ]
    },
    "meso_display": {
      "value": "1억 이상 'N억 M만', 1만 이상 'M만' (Math.round 후)",
      "official": false,
      "basis": "허브 meso() 표시 함수",
      "sources": [
        "https://goldmir-95.github.io/maplestory/"
      ]
    }
  },
  "starforce_table": [
    {
      "from": 10,
      "to": 11,
      "success_pct": 52.5,
      "maintain_pct": 47.5,
      "destroy_pct": 0.0,
      "official": false,
      "attempt_cost_160_rounded": 4651330
    },
    {
      "from": 11,
      "to": 12,
      "success_pct": 47.25,
      "maintain_pct": 52.75,
      "destroy_pct": 0.0,
      "official": false,
      "attempt_cost_160_rounded": 10696960
    },
    {
      "from": 12,
      "to": 13,
      "success_pct": 42.0,
      "maintain_pct": 58.0,
      "destroy_pct": 0.0,
      "official": false,
      "attempt_cost_160_rounded": 19481190
    },
    {
      "from": 13,
      "to": 14,
      "success_pct": 36.75,
      "maintain_pct": 63.25,
      "destroy_pct": 0.0,
      "official": false,
      "attempt_cost_160_rounded": 32435410
    },
    {
      "from": 14,
      "to": 15,
      "success_pct": 31.5,
      "maintain_pct": 68.5,
      "destroy_pct": 0.0,
      "official": false,
      "attempt_cost_160_rounded": 57336360
    },
    {
      "from": 15,
      "to": 16,
      "success_pct": 30.0,
      "maintain_pct": 67.9,
      "destroy_pct": 2.1,
      "official": true,
      "attempt_cost_160_rounded": 36514540
    },
    {
      "from": 16,
      "to": 17,
      "success_pct": 30.0,
      "maintain_pct": 67.9,
      "destroy_pct": 2.1,
      "official": true,
      "attempt_cost_160_rounded": 43008290
    },
    {
      "from": 17,
      "to": 18,
      "success_pct": 15.0,
      "maintain_pct": 78.2,
      "destroy_pct": 6.8,
      "official": true,
      "attempt_cost_160_rounded": 66913070
    },
    {
      "from": 18,
      "to": 19,
      "success_pct": 15.0,
      "maintain_pct": 78.2,
      "destroy_pct": 6.8,
      "official": true,
      "attempt_cost_160_rounded": 165920190
    },
    {
      "from": 19,
      "to": 20,
      "success_pct": 15.0,
      "maintain_pct": 76.5,
      "destroy_pct": 8.5,
      "official": true,
      "attempt_cost_160_rounded": 296435280
    },
    {
      "from": 20,
      "to": 21,
      "success_pct": 30.0,
      "maintain_pct": 59.5,
      "destroy_pct": 10.5,
      "official": true,
      "attempt_cost_160_rounded": 76090030
    },
    {
      "from": 21,
      "to": 22,
      "success_pct": 15.0,
      "maintain_pct": 72.25,
      "destroy_pct": 12.75,
      "official": true,
      "attempt_cost_160_rounded": 138036620
    },
    {
      "from": 22,
      "to": 23,
      "success_pct": 15.0,
      "maintain_pct": 68.0,
      "destroy_pct": 17.0,
      "official": true,
      "attempt_cost_160_rounded": 97274630
    },
    {
      "from": 23,
      "to": 24,
      "success_pct": 10.0,
      "maintain_pct": 72.0,
      "destroy_pct": 18.0,
      "official": true
    },
    {
      "from": 24,
      "to": 25,
      "success_pct": 10.0,
      "maintain_pct": 72.0,
      "destroy_pct": 18.0,
      "official": true
    },
    {
      "from": 25,
      "to": 26,
      "success_pct": 10.0,
      "maintain_pct": 72.0,
      "destroy_pct": 18.0,
      "official": true
    },
    {
      "from": 26,
      "to": 27,
      "success_pct": 7.0,
      "maintain_pct": 74.4,
      "destroy_pct": 18.6,
      "official": true
    },
    {
      "from": 27,
      "to": 28,
      "success_pct": 5.0,
      "maintain_pct": 76.0,
      "destroy_pct": 19.0,
      "official": true
    },
    {
      "from": 28,
      "to": 29,
      "success_pct": 3.0,
      "maintain_pct": 77.6,
      "destroy_pct": 19.4,
      "official": true
    },
    {
      "from": 29,
      "to": 30,
      "success_pct": 1.0,
      "maintain_pct": 79.2,
      "destroy_pct": 19.8,
      "official": true
    }
  ],
  "cost_divisors": {
    "10": 571,
    "11": 314,
    "12": 214,
    "13": 157,
    "14": 107,
    "15": 200,
    "16": 200,
    "17": 150,
    "18": 70,
    "19": 45,
    "20": 200,
    "21": 125,
    "default": 200
  },
  "stat_table": {
    "140": {
      "15": [
        40,
        0
      ],
      "16": [
        49,
        8
      ],
      "17": [
        58,
        17
      ],
      "18": [
        67,
        27
      ],
      "19": [
        76,
        38
      ],
      "20": [
        85,
        50
      ],
      "21": [
        94,
        63
      ],
      "22": [
        103,
        78
      ]
    },
    "150": {
      "15": [
        40,
        0
      ],
      "16": [
        51,
        9
      ],
      "17": [
        62,
        19
      ],
      "18": [
        73,
        30
      ],
      "19": [
        84,
        42
      ],
      "20": [
        95,
        55
      ],
      "21": [
        106,
        69
      ],
      "22": [
        117,
        85
      ]
    },
    "160": {
      "15": [
        40,
        0
      ],
      "16": [
        53,
        10
      ],
      "17": [
        66,
        21
      ],
      "18": [
        79,
        33
      ],
      "19": [
        92,
        46
      ],
      "20": [
        105,
        60
      ],
      "21": [
        118,
        75
      ],
      "22": [
        131,
        92
      ]
    },
    "200": {
      "15": [
        40,
        0
      ],
      "16": [
        55,
        12
      ],
      "17": [
        70,
        25
      ],
      "18": [
        85,
        39
      ],
      "19": [
        100,
        54
      ],
      "20": [
        115,
        70
      ],
      "21": [
        130,
        87
      ],
      "22": [
        145,
        106
      ]
    },
    "250": {
      "15": [
        40,
        0
      ],
      "16": [
        57,
        14
      ],
      "17": [
        74,
        29
      ],
      "18": [
        91,
        45
      ],
      "19": [
        108,
        62
      ],
      "20": [
        125,
        80
      ],
      "21": [
        142,
        99
      ],
      "22": [
        159,
        120
      ]
    }
  },
  "rules": {
    "rates": "r = BASE[s]; 스타캐치 → add=p*0.05, p+=add, d-=add*(d/(d+m)); 썬데이 파괴-30% → s<=21이면 d-=d*0.3, m+=cut; 5·10·15성 100% → p=100; 파괴방지(15~17) → m+=d, d=0; 최종 m = 100-p-d",
    "attempt_cost": "c = baseCost(L,s) = 1000 + L^3*(s+1)^2.7/DIV[s]; disc = (샤이닝 ? 0.7 : 1) * (s<=17 && 할인 ? 1-disc : 1); total = c*disc; 파괴방지(15~17)이면 total += c*2; round(total/10)*10",
    "totals": "expected_cost = Σ cost/p · expected_destroy = Σ d/p · expected_tries = Σ 1/p · reach_without_destroy = Π p/(p+d) (d=0이면 1)",
    "examples": [
      {
        "kind": "starforce",
        "scenario": "160제 17→22성 · 스타캐치",
        "level": 160,
        "from": 17,
        "to": 22,
        "options": {
          "starCatch": true
        },
        "expected_cost_meso": 4478413810,
        "expected_cost_label": "44억 7,841만",
        "expected_destroy": 2.52,
        "expected_tries": 29,
        "reach_without_destroy_pct": 13.4,
        "note": "허브 기본값과 같은 조건. 17→18성 424,844,889 + 18→19성 1,053,461,524 + 19→20성 1,882,128,762 + 20→21성 241,555,651 + 21→22성 876,422,984"
      },
      {
        "kind": "starforce",
        "scenario": "160제 17→22성 · 스타캐치 없음",
        "level": 160,
        "from": 17,
        "to": 22,
        "options": {},
        "expected_cost_meso": 4702334500,
        "expected_cost_label": "47억 233만",
        "expected_destroy": 2.67,
        "expected_tries": 30,
        "reach_without_destroy_pct": 12.1,
        "note": "스타캐치를 끄면 성공 확률이 1.05배 되돌아가 기대비용이 약 2억 2,392만 메소 늘어남"
      },
      {
        "kind": "starforce",
        "scenario": "160제 15→17성 · 스타캐치",
        "level": 160,
        "from": 15,
        "to": 17,
        "options": {
          "starCatch": true
        },
        "expected_cost_meso": 252453429,
        "expected_cost_label": "2억 5,245만",
        "expected_destroy": 0.13,
        "expected_tries": 6,
        "reach_without_destroy_pct": 88.1,
        "note": "15→16성 115,919,175 + 16→17성 136,534,254. 파괴 확률 2.055%가 스타캐치로 조정된 값"
      },
      {
        "kind": "starforce",
        "scenario": "160제 15→17성 · 스타캐치 + 파괴 방지",
        "level": 160,
        "from": 15,
        "to": 17,
        "options": {
          "starCatch": true,
          "safeguard": true
        },
        "expected_cost_meso": 757360222,
        "expected_cost_label": "7억 5,736만",
        "expected_destroy": 0.0,
        "expected_tries": 6,
        "reach_without_destroy_pct": 100.0,
        "note": "시도 비용이 기본의 3배(기본 + 200%)가 되고 파괴 0 — 기대비용은 약 3배"
      },
      {
        "kind": "starforce",
        "scenario": "160제 12→17성 · 스타캐치",
        "level": 160,
        "from": 12,
        "to": 17,
        "options": {
          "starCatch": true
        },
        "expected_cost_meso": 569117024,
        "expected_cost_label": "5억 6,912만",
        "expected_destroy": 0.13,
        "expected_tries": 15,
        "reach_without_destroy_pct": 88.1,
        "note": "12→15성 구간은 파괴가 없어 비용만 쌓이고, 15성 이후 파괴 확률이 붙음"
      },
      {
        "kind": "starforce",
        "scenario": "200제 17→22성 · 스타캐치",
        "level": 200,
        "from": 17,
        "to": 22,
        "options": {
          "starCatch": true
        },
        "expected_cost_meso": 8746874762,
        "expected_cost_label": "87억 4,687만",
        "expected_destroy": 2.52,
        "expected_tries": 29,
        "reach_without_destroy_pct": 13.4,
        "note": "확률·파괴는 160제와 같고 비용만 레벨^3 비례로 커짐(약 1.953배)"
      },
      {
        "kind": "starforce",
        "scenario": "160제 17→22성 · 스타캐치 + 샤이닝(30% 할인)",
        "level": 160,
        "from": 17,
        "to": 22,
        "options": {
          "starCatch": true,
          "shining": true
        },
        "expected_cost_meso": 3134889714,
        "expected_cost_label": "31억 3,489만",
        "expected_destroy": 2.52,
        "expected_tries": 29,
        "reach_without_destroy_pct": 13.4,
        "note": "시도 비용 0.7배 → 기대비용도 0.7배"
      },
      {
        "kind": "starforce",
        "scenario": "160제 10→15성 · 스타캐치",
        "level": 160,
        "from": 10,
        "to": 15,
        "options": {
          "starCatch": true
        },
        "expected_cost_meso": 348162340,
        "expected_cost_label": "3억 4,816만",
        "expected_destroy": 0.0,
        "expected_tries": 12,
        "reach_without_destroy_pct": 100.0,
        "note": "10~14성은 파괴 0이라 기대 파괴 0, 파괴 없이 도달 100%"
      },
      {
        "kind": "starforce",
        "scenario": "160제 17→22성 · 스타캐치 + 썬데이 파괴 -30%",
        "level": 160,
        "from": 17,
        "to": 22,
        "options": {
          "starCatch": true,
          "destroy30": true
        },
        "expected_cost_meso": 4478413810,
        "expected_cost_label": "44억 7,841만",
        "expected_destroy": 1.76,
        "expected_tries": 29,
        "reach_without_destroy_pct": 22.5,
        "note": "파괴 확률이 줄어드는 만큼 유지 확률로 이동 → 기대비용은 같고 기대 파괴 2.52→1.76회, 파괴 없이 도달 13.4%→22.5%"
      }
    ]
  },
  "hub_elements": [
    "sf-lv",
    "sf-from",
    "sf-to",
    "sf-disc",
    "sf-opts",
    "sf-tbody",
    "sf-sub",
    "sf-cost",
    "sf-dest",
    "sf-try",
    "sf-safe",
    "sf-stat",
    "sf-track",
    "sf-prob"
  ],
  "hub_functions": [
    "baseCost",
    "starCatch",
    "rates",
    "pubRates",
    "attemptCost",
    "calcSF",
    "resetSF",
    "saveSf",
    "loadSf",
    "meso"
  ],
  "local_storage_keys": [
    "nexa:maple:sf"
  ],
  "source_notes": [
    "1.2.401 업데이트 안내(https://maplestory.nexon.com/news/update/767)는 15~29성 확률 표·하락 없음·파괴 방지 200%·썬데이 파괴 -30%·30성 확장을 공식 확인합니다.",
    "10~14성 확률, 비용 공식과 제수, 15~22성 스탯 증가표, 스타캐치의 파괴·유지 재분배식, 기대값 합산 방식은 허브 구현(인라인 스크립트)과 커뮤니티 표 기준이며 official:false입니다.",
    "1.2.401 이후 12-24까지 스타포스 확률·비용을 바꾼 패치 공지는 확인하지 못했습니다(099-A 2.2 패치 점검 기준).",
    "허브 calcSF()는 파괴 뒤 다시 시작하는 비용을 별도로 더하지 않고 단계별 기대값을 단순 합산합니다 — 실패 시 보호·복구 비용은 별도 판단입니다."
  ]
}
```

**표 해설**

- `starforce_table`은 10→11성~29→30성까지의 확률과, 160제 기준 시도 비용(10 단위 반올림)입니다. 15~29성은 `official: true`(1.2.401 공지 표, 허브 `BASE[15..29]`와 일치), 10~14성은 `official: false`(허브·나무위키 표).
- 15~22성 160제 시도 비용은 허브 `attemptCost(160, s, {})` 값이고, 23~29성은 허브 비용 제수가 200(기본값)을 쓰지만 대표 예시로는 다루지 않아 비용을 싣지 않았습니다.
- 기대비용은 허브 `calcSF()` 그대로 단계별 `비용 ÷ 성공확률`을 합산한 값이라, 파괴로 되돌아가는 비용을 별도로 더하지 않습니다. 계산기 문구에 '단순 기대값 합산'임을 밝혀야 합니다.

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 102A-FAQ:maplestory-starforce-calculator -->
```json
[
  {
    "q": "메이플스토리 스타포스 17성에서 22성까지 기대비용은 얼마인가요?",
    "a": "160제 기준 17성→22성 기대비용은 스타캐치를 켜면 44억 7,841만 메소, 끄면 47억 233만 메소입니다. 같은 조건에서 기대 파괴 횟수는 2.52회(스타캐치 켬)이고 파괴 없이 22성에 도달할 확률은 13.4%입니다. 기대값은 평균이지 보장이 아닙니다.",
    "official": false,
    "basis": "허브 BASE/DIV/calcSF()로 재계산한 기대값. 15~22성 확률은 1.2.401 공지 표와 일치, 비용 공식은 허브·나무위키 기준",
    "sources": [
      "https://maplestory.nexon.com/news/update/767",
      "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타포스 15성 이상에서 실패하면 강화 단계가 떨어지나요?",
    "a": "2025-03-20 1.2.401 업데이트부터 15성 이상에서 강화에 실패해도 단계가 하락하지 않습니다. 대신 일정 확률로 장비가 파괴되며, 15·16·20성은 성공 30%, 17~19·21·22성은 성공 15%입니다.",
    "official": true,
    "sources": [
      "https://maplestory.nexon.com/news/update/767"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타포스 파괴 확률은 단계별로 얼마인가요?",
    "a": "1.2.401 공식 표 기준으로 15·16성 2.10%, 17·18성 6.80%, 19성 8.50%, 20성 10.50%, 21성 12.75%, 22성 17.00%입니다. 23~25성 18.00%, 26성 18.60%, 27성 19.00%, 28성 19.40%, 29성 19.80%입니다. 14성 이하에서는 파괴되지 않습니다.",
    "official": true,
    "sources": [
      "https://maplestory.nexon.com/news/update/767"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "파괴 방지와 스타캐치는 비용이 얼마나 더 드나요?",
    "a": "파괴 방지는 15~17성에 적용되고 강화 기본 메소의 200%를 더 냅니다(1.2.401에서 100%→200%). 160제 15→17성 기준 스타캐치만 켜면 2억 5,245만 메소, 파괴 방지까지 켜면 7억 5,736만 메소로 약 3배입니다. 스타캐치는 성공 확률을 1.05배로 올립니다(15성 30%→31.5%).",
    "official": false,
    "basis": "파괴 방지 200%·17성 적용·스타캐치 1.05배는 공식. 기대비용 2억 5,245만·7억 5,736만은 허브 로직 재계산",
    "sources": [
      "https://maplestory.nexon.com/news/update/767",
      "https://maplestory.nexon.com/News/Notice/133192"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타캐치를 끄면 기대비용이 얼마나 늘어나나요?",
    "a": "160제 17→22성 기준 스타캐치를 끄면 기대비용이 44억 7,841만에서 47억 233만 메소로 약 2억 2,392만 메소 늘고, 파괴 없이 도달할 확률은 13.4%에서 12.1%로 낮아집니다. 스타캐치 성공 확률은 원래 확률의 1.05배입니다.",
    "official": false,
    "basis": "허브 starCatch()·calcSF() 재계산. 1.05배는 공지 133192 공식",
    "sources": [
      "https://maplestory.nexon.com/News/Notice/133192",
      "https://namu.wiki/w/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/%EC%8A%A4%ED%83%80%ED%8F%AC%EC%8A%A4%20%EA%B0%95%ED%99%94"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타포스는 최대 몇 성까지 강화할 수 있나요?",
    "a": "착용 레벨 제한 138레벨 이상 장비는 최대 30성까지 강화할 수 있습니다. 1.2.401 업데이트에서 23성 이상 장비의 단계가 보정됐고(23성→25성, 24성→28성, 25성→30성), 23성부터는 주스탯이 오르지 않고 공격력만 붙습니다.",
    "official": false,
    "basis": "30성 확장·단계 보정은 1.2.401 공식. 23성부터 주스탯 없이 공격력만 오른다는 설명은 허브 STATS·문구 기준",
    "sources": [
      "https://maplestory.nexon.com/news/update/767"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 1)**

- 10~14성 확률, 비용 공식·제수, 스탯 증가표, 스타캐치의 파괴·유지 재분배식, 기대값 합산 방식은 `official: false`입니다.
- 1.2.401 공지 표는 15~29성만 담고 0~14성은 싣지 않습니다. 0~9성은 계산기 범위(10~25성) 밖이라 문서에도 싣지 않았습니다.
- 파괴 후 재시작 비용·복구 비용, 5·10·15성 100% 이벤트(허브 `free` 토글), 할인권 옵션은 허브 동작을 그대로 옮겼으나 별도 공식 문서 대조는 하지 않았습니다.

### 2.4 후보 2 — 명조 튜닝(천장) 확률·별의 소리 계산기 (`/wuwa/convene-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 102A-DATA:wuwa-convene-calculator -->
```json
{
  "id": "wuwa-convene-calculator",
  "hub": "wuwa",
  "slug": "convene-calculator",
  "url": "/wuwa/convene-calculator/",
  "anchor": "#tab-guide",
  "checked_at": "2026-12-24",
  "hub_source": "site/extra/wuwa/index.html에는 튜닝(뽑기) 확률·천장 데이터가 없습니다. 이 초안의 공식 규칙 SSOT는 Kuro 공식 'Convene Details'(wutheringwaves.kurogames.com/en/main/news/detail/758, 24.05.22)입니다. 허브 앵커는 #tab-guide(존재)를 쓰고, 게임 버전 맥락은 097-A의 4.0 개막(2026-12-22) 기록을 따릅니다.",
  "game_version_context": "명조 4.0 개막(2026-12-22) · 공식 Convene Details 24.05.22 문서 2026-12-24 열람 · 4.0 패치 노트에서 튜닝 규칙 변경은 확인하지 않음",
  "data_meta": {
    "official_source": "https://wutheringwaves.kurogames.com/en/main/news/detail/758",
    "official_published": "24.05.22",
    "banner_families": [
      "Featured Resonator Convene",
      "Featured Weapon Convene",
      "Standard Resonator Convene",
      "Standard Weapon Convene",
      "Beginner's Choice Convene",
      "Utterance of Marvels (Novice)"
    ],
    "official_five_star_base_pct": 0.8,
    "official_five_star_average_pct": 1.8,
    "official_hard_pity": 80,
    "official_four_star_base_pct": 6.0,
    "official_four_star_average_pct": 12.0,
    "official_four_star_guarantee": 10,
    "official_three_star_base_pct": 93.2,
    "official_resonator_featured_share_pct": 50,
    "official_weapon_featured_share_pct": 100
  },
  "facts": {
    "five_star_base_rate": {
      "value": 0.8,
      "unit": "percent per convene",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 Convene Details 'The base 5-star Resonator drop rate is 0.8%'(Featured Resonator·Standard Resonator·Beginner's Choice·Featured/Standard Weapon 모두 0.8%)"
    },
    "five_star_average_rate": {
      "value": 1.8,
      "unit": "percent including guarantee",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'The average drop rate (including the Guarantee) is 1.8%' · Kuro는 대규모 표본·보장 기제 기반 평균이며 개인 기록과 다를 수 있다고 명시"
    },
    "five_star_hard_pity": {
      "value": 80,
      "unit": "convenes",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'You are guaranteed to obtain at least one 5-star Resonator every 80 Convenes' (무기 배너도 80)"
    },
    "four_star_base_average_guarantee": {
      "value": {
        "base_pct": 6.0,
        "average_pct": 12.0,
        "guarantee_every": 10
      },
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "4성 이상은 10회마다 최소 1회 보장. 픽업 4성 3종은 각 4성마다 50% 확률로 픽업, 실패 시 다음 4성 픽업 확정"
    },
    "three_star_base_rate": {
      "value": 93.2,
      "unit": "percent",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'The base 3-star Weapon drop rate is 93.2%'"
    },
    "featured_resonator_50_50_and_guarantee": {
      "value": "5성 획득 시 50% 확률로 배너 픽업 공명자, 실패(비픽업 5성)하면 다음 5성은 픽업 공명자 확정",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'Every time a 5-star Resonator is obtained, there is a 50% chance it will be [featured]. If the 5-star Resonator obtained is not [featured], the next 5-star Resonator is guaranteed to be [featured]' — 비픽업 5성 시 Afterglow Coral 30개 추가 지급 문구도 있음"
    },
    "featured_weapon_100pct": {
      "value": "5성 무기를 얻을 때마다 배너 픽업 한정 5성 무기 확정(50/50 없음)",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'Every time a 5-star Weapon is obtained, it's guaranteed to be [featured]' — Featured Weapon Convene 80회 천장"
    },
    "pity_carryover_rules": {
      "value": "Featured Resonator Convene의 보장 횟수는 모든 Featured Resonator Convene 배너가 공유하고, 5성 공명자를 얻으면 초기화. Featured Weapon Convene·Standard·Beginner's Choice는 각각 별도 보장 횟수",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'The Guarantee count is shared among all [Featured Resonator Convene] event banners... resets once a 5-star Resonator is obtained' · 무기 'shared among all [Featured Weapon Convene]' · 종류별 독립"
    },
    "tide_currencies": {
      "value": {
        "Featured Resonator Convene": "Radiant Tide",
        "Featured Weapon Convene": "Forging Tide",
        "Standard Resonator/Weapon": "Lustrous Tide",
        "Beginner's Choice Convene": "Lustrous Tide"
      },
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "배너별 사용 재화는 공식 Convene Details 각 배너 문단의 'Use [...] to Convene' 표기"
    },
    "novice_utterance_of_marvels": {
      "value": {
        "max_convenes": 50,
        "average_five_star_pct": 2.4,
        "guarantee_every": 50,
        "average_four_star_pct": 11.8
      },
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'Utterance of Marvels' — 5성 기본 0.8%·평균 2.4%·50회 보장, 최대 50회, 5성 획득 시 종료. 『Beginner's Choice Convene』는 80회·지정 5성 확정"
    },
    "beginner_choice_convene": {
      "value": {
        "max_convenes": 80,
        "target_guaranteed": true,
        "average_five_star_pct": 1.8
      },
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'Beginner's Choice Convene' — 선택한 지정 5성 공명자 확정, 최대 80회, 5성 획득 시 종료"
    },
    "modal_average_rate_statement": {
      "value": "평균 확률은 기본 확률과 보장 기제에서 산출한 값이며 개인 뽑기 기록과 다를 수 있음",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 문서 첫 문단 — 기대값·평균 뽑기 수는 추정이 아닌 참고 통계로 표시"
    },
    "astrite_per_pull_160": {
      "value": 160,
      "unit": "astrite per tide",
      "official": false,
      "basis": "Kuro 공식 Convene Details에는 별의 소리↔여울 교환비가 없음. 3.6 기준 커뮤니티 안내가 공통으로 1뽑 160 별의 소리(10뽑 1,600)로 표기",
      "sources": [
        "https://wutheringwaves.party/en/guides/convene-guide/",
        "https://rerollaccount.com/blog/wuwa-pity/"
      ]
    },
    "soft_pity_start_around_66": {
      "value": 66,
      "unit": "convenes (estimate)",
      "official": false,
      "basis": "Kuro는 80회 보장 외에 소프트 천장 시작·단계별 확률 곡선을 공개하지 않음. 커뮤니티 안내가 '약 66회부터 확률 상승'으로 추정",
      "sources": [
        "https://wutheringpity.com/wuthering-waves/weapon-banner-explained/",
        "https://gameschart.com/guides/wuthering-waves-soft-pity/"
      ]
    },
    "expected_average_pulls": {
      "value": 55.56,
      "unit": "convenes from 1/1.8%",
      "official": false,
      "basis": "공식 평균 5성 확률 1.8%의 역수(100/1.8=55.56)를 계산한 참고값. 공식 문서가 제시한 평균 횟수는 아님",
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ]
    },
    "simple_model_without_guarantee": {
      "value": {
        "at_80_pct": 47.41,
        "at_160_pct": 72.34
      },
      "official": false,
      "basis": "기본 확률 0.8%만 쓰면 80회까지 5성 1회 이상 확률 1-(1-0.008)^80=47.41%, 160회 72.34%. 실제 게임은 80회 천장이 있어 이 모델과 다름 — 계산기에서 단순 모델로만 표시",
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ]
    },
    "weapon_worst_case_pulls": {
      "value": {
        "pulls": 80,
        "astrite": 12800
      },
      "official": false,
      "basis": "뽑기 80회는 공식 80천장·100% 픽업 확정(공식), 별의 소리 12,800은 80×160(교환비는 참고값)",
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758",
        "https://wutheringpity.com/wuthering-waves/weapon-banner-explained/"
      ]
    },
    "standard_banner_target_weapon_guarantee": {
      "value": "Standard Weapon Convene은 지정 5성 무기를 고르면 다음 5성 무기가 지정 무기로 확정(80회 천장)",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
      ],
      "note": "공식 'You can select one of the 5-star Weapons featured in this event to be your Target Weapon. The next 5-star Weapon you Convene is guaranteed to be the Target Weapon'"
    }
  },
  "rules": {
    "character_pity": "pity = 현재 천장까지 누적한 뽑기 수(0~79). 다음 5성까지 최대 뽑기 = 80 - pity",
    "featured_resonator_worst_case": "needed_pulls = (80 - pity) + (guaranteed ? 0 : 80) · astrite = needed_pulls * 160",
    "featured_weapon_worst_case": "needed_pulls = 80 - pity · astrite = needed_pulls * 160 (5성마다 픽업 확정)",
    "soft_pity_estimate": "pity >= 66 구간은 확률이 오른다고 추정(official:false). 계산기에서는 '추정' 표시를 붙이고 천장 보장 계산에는 쓰지 않음",
    "examples": [
      {
        "kind": "character",
        "scenario": "새 계정 · 픽업 캐릭터(모든 5성 목표)",
        "pity": 0,
        "guaranteed": false,
        "goal": "any_5star",
        "max_pulls": 80,
        "astrite": 12800,
        "note": "80회 천장(공식) · 별의 소리는 160 교환비 참고값"
      },
      {
        "kind": "character",
        "scenario": "새 계정 · 50/50 미해결 · 픽업 캐릭터 목표",
        "pity": 0,
        "guaranteed": false,
        "goal": "featured_resonator",
        "max_pulls": 160,
        "astrite": 25600,
        "note": "비픽업 5성 시 다음 5성 픽업 확정(공식) → 80+80"
      },
      {
        "kind": "character",
        "scenario": "50/50 패배 직후 · 픽업 확정 상태",
        "pity": 0,
        "guaranteed": true,
        "goal": "featured_resonator",
        "max_pulls": 80,
        "astrite": 12800,
        "note": "다음 5성이 픽업으로 확정이라 80회만 필요"
      },
      {
        "kind": "character",
        "scenario": "천장 40 · 픽업 확정 상태",
        "pity": 40,
        "guaranteed": true,
        "goal": "featured_resonator",
        "max_pulls": 40,
        "astrite": 6400,
        "note": "80-40=40뽑"
      },
      {
        "kind": "character",
        "scenario": "천장 40 · 50/50 미해결 · 픽업 목표",
        "pity": 40,
        "guaranteed": false,
        "goal": "featured_resonator",
        "max_pulls": 120,
        "astrite": 19200,
        "note": "(80-40)+80=120뽑"
      },
      {
        "kind": "weapon",
        "scenario": "새 계정 · 픽업 무기",
        "pity": 0,
        "guaranteed": false,
        "goal": "featured_weapon",
        "max_pulls": 80,
        "astrite": 12800,
        "note": "5성 무기마다 픽업 확정(공식) → 최대 80뽑"
      },
      {
        "kind": "weapon",
        "scenario": "천장 30 · 픽업 무기",
        "pity": 30,
        "guaranteed": false,
        "goal": "featured_weapon",
        "max_pulls": 50,
        "astrite": 8000,
        "note": "80-30=50뽑"
      },
      {
        "kind": "novice",
        "scenario": "신규 'Utterance of Marvels'",
        "pity": 0,
        "guaranteed": false,
        "goal": "novice_5star",
        "max_pulls": 50,
        "astrite": 8000,
        "note": "최대 50회·50회 5성 보장(공식, 평균 2.4%) · 5성 획득 시 배너 종료"
      },
      {
        "kind": "beginner",
        "scenario": "Beginner's Choice Convene · 지정 5성",
        "pity": 0,
        "guaranteed": true,
        "goal": "target_resonator",
        "max_pulls": 80,
        "astrite": 12800,
        "note": "지정 5성 확정·최대 80회(공식)"
      },
      {
        "kind": "combined",
        "scenario": "새 계정 · 픽업 캐릭터 + 픽업 무기",
        "pity": 0,
        "guaranteed": false,
        "goal": "featured_resonator_and_weapon",
        "max_pulls": 240,
        "astrite": 38400,
        "note": "캐릭터 160뽑 + 무기 80뽑 — 배너별 천장이 독립이라 합산"
      },
      {
        "kind": "budget",
        "scenario": "별의 소리 3,200 + Radiant Tide 12개",
        "pity": 0,
        "guaranteed": false,
        "goal": "available_pulls",
        "max_pulls": 32,
        "astrite": 3200,
        "note": "3200/160=20뽑 + 보유 12개 = 32뽑"
      }
    ]
  },
  "hub_elements": [],
  "hub_functions": [],
  "local_storage_keys": [
    "nexa:wuwa:convene:v1"
  ],
  "source_notes": [
    "공식 규칙(0.8%·평균 1.8%·80천장·4성 6%/12%/10회·3성 93.2%·캐릭터 50/50 및 다음 5성 확정·무기 100% 확정·이월·재화·신규/초보자 배너)은 모두 Kuro 공식 Convene Details(2026-12-24 열람)에서 확인했습니다.",
    "별의 소리 160 교환비, 소프트 천장 66회 추정, 평균 55.56뽑(1/1.8%), 기본 확률만 쓴 단순 모델은 official:false이며 계산기·스니펫에서 '추정·참고'로 표시해야 합니다.",
    "소프트 천장의 정확한 회차별 확률 곡선은 Kuro가 공개하지 않아 수치를 만들지 않았습니다. 계산기는 천장 보장(80회)과 50/50 여부만으로 최대 필요량을 계산하고, 소프트 천장은 별도 추정 안내로만 다룹니다.",
    "이 초안은 data/tool-pages.json·site/extra/wuwa/*를 수정하지 않았고, 허브에 없는 새 계산기 UI·로컬 저장 키(nexa:wuwa:convene:v1)는 제안값입니다."
  ]
}
```

**공식/참고 구분 요약**

| 항목 | 값 | 구분 |
|---|---|---|
| 5성 기본 확률 / 평균 확률 | 0.8% / 1.8% | 공식 (`detail/758`) |
| 5성 천장 | 80회 | 공식 |
| 4성 기본·평균·보장 | 6.0%·12.0%·10회 | 공식 |
| 3성 무기 기본 | 93.2% | 공식 |
| 픽업 공명자 50/50·다음 5성 확정 | 50% → 실패 시 다음 5성 픽업 | 공식 |
| 픽업 무기 | 매 5성 무기 픽업 확정(100%) | 공식 |
| 천장 이월 | 픽업 공명자끼리 공유, 무기끼리 공유, 종류별 독립 | 공식 |
| 신규 Utterance of Marvels / Beginner's Choice | 최대 50회(평균 2.4%) / 지정 5성 확정 최대 80회 | 공식 |
| 별의 소리 1뽑 160 교환비 | 160 | 참고(커뮤니티) |
| 소프트 천장 시작 | 약 66회 | 참고(추정) — Kuro 미공개 |
| 평균 뽑기 수 | 55.56뽑(1/1.8%) | 참고(계산) |
| 기본 확률만 쓴 단순 모델 | 80회 47.41%·160회 72.34% | 참고(계산, 실제 천장과 다름) |

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 102A-FAQ:wuwa-convene-calculator -->
```json
[
  {
    "q": "명조 튜닝 5성 기본 확률과 천장은 몇 회인가요?",
    "a": "5성 기본 확률은 0.8%, 보장을 포함한 평균 확률은 1.8%이고 80회마다 5성 이상이 최소 1회 보장됩니다. 4성은 기본 6.0%, 평균 12.0%이고 10회마다 4성 이상이 1회 보장됩니다. 3성 무기 기본 확률은 93.2%입니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 캐릭터 튜닝의 50/50과 다음 5성 확정은 어떻게 되나요?",
    "a": "픽업 공명자 배너에서 5성을 얻을 때 50% 확률로 배너 픽업 공명자가 나오고, 픽업이 아니면 다음 5성 공명자는 픽업으로 확정됩니다. 그래서 새 계정에서 픽업 캐릭터를 확정하려면 최대 160뽑, 천장 진행이 40이면 최대 120뽑이 필요합니다.",
    "official": false,
    "basis": "50/50과 다음 5성 확정은 공식 Convene Details. 160뽑·120뽑은 80천장으로 계산한 최대값",
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 무기 튜닝은 왜 100% 확정인가요?",
    "a": "픽업 무기 배너는 5성 무기를 얻을 때마다 배너의 픽업 한정 5성 무기가 확정으로 나오기 때문입니다(50/50 없음). 80회마다 5성 무기가 최소 1회 보장되므로 무기 최대 필요량은 80뽑입니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 천장은 다음 배너로 이월되나요?",
    "a": "픽업 공명자 배너(Featured Resonator Convene)의 보장 횟수는 모든 픽업 공명자 배너가 공유하고, 5성 공명자를 얻으면 초기화됩니다. 픽업 무기 배너는 픽업 무기 배너끼리만 공유하고, 상시·초보자 배너는 각각 별도 보장 횟수를 씁니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 별의 소리는 몇 개면 80뽑·160뽑을 돌릴 수 있나요?",
    "a": "1뽑에 별의 소리 160개(참고 기준)이므로 80뽑은 12,800개, 160뽑은 25,600개입니다. 새 계정에서 픽업 캐릭터는 최대 160뽑(25,600개), 무기는 최대 80뽑(12,800개), 둘 다면 240뽑(38,400개)입니다. 별의 소리 160 교환비는 Kuro 공식 문서에 없어 참고값입니다.",
    "official": false,
    "basis": "뽑기 수·천장은 공식. 별의 소리 160 교환비는 커뮤니티 안내 기준이고 모든 별의 소리 합계는 160을 곱한 계산값",
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758",
      "https://wutheringwaves.party/en/guides/convene-guide/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 소프트 천장은 몇 회부터 시작되나요?",
    "a": "Kuro는 80회 천장 외에 소프트 천장의 시작 회차와 회차별 확률을 공개하지 않았습니다. 커뮤니티 안내는 약 66회부터 5성 확률이 오른다고 추정합니다. 이 수치는 공식이 아니므로 계산기에서는 '추정'으로 표시하고 확정 계산에는 쓰지 않습니다.",
    "official": false,
    "basis": "Kuro 공식 Convene Details에는 소프트 천장 문구·수치 없음. 커뮤니티 추정(약 66회)",
    "sources": [
      "https://wutheringpity.com/wuthering-waves/weapon-banner-explained/",
      "https://gameschart.com/guides/wuthering-waves-soft-pity/"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "명조 신규·초보자 배너 천장은 몇 회인가요?",
    "a": "신규 'Utterance of Marvels' 배너는 최대 50회이고 50회 안에 5성 공명자가 보장됩니다(평균 2.4%, 5성을 얻으면 배너 종료). 'Beginner's Choice Convene'는 선택한 지정 5성 공명자가 확정이고 최대 80회입니다. 두 배너는 다른 배너와 보장 횟수를 공유하지 않습니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/758"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 2)**

- Kuro는 80회 천장 외에 소프트 천장의 시작 회차·회차별 확률 곡선을 공개하지 않습니다. 곡선 수치를 만들지 않았고, 계산기는 천장 보장과 50/50 여부만으로 최대 필요량을 계산합니다.
- 별의 소리 160 교환비·여울 종류별 가격은 공식 Convene Details에 없어 참고값입니다.
- 4.0(2026-12-22) 패치 노트에서 튜닝 규칙 변경은 확인하지 않았지만 전문 대조는 아닙니다.
- 허브(`site/extra/wuwa/index.html`)에 튜닝 데이터·계산기가 없어, 페이지를 실제로 만들 때는 새 데이터 블록과 UI가 필요합니다(이 초안 범위 밖).

### 2.5 페이지가 생겼을 때의 SEO·동선 메모(공통 담당용)

1. `tool-pages.json`에 위 선언을 `status: draft`로 먼저 넣고, 본문 렌더러가 생기면 `published`로 올립니다.
2. 초기 HTML에 계산 공식·예시·FAQ·확인일을 정적으로 싣고, 스타포스 계산은 허브 인라인 스크립트와 같은 식을 재사용합니다.
3. 구조화 데이터: `WebApplication`(dateModified=2026-12-24) + `BreadcrumbList` + `FAQPage`(화면 FAQ와 같은 문장).
4. 허브 앵커(`#tab-starforce`, `#tab-guide`)로 가는 CTA와 가이드 3편·기존 도구(보스 결정석·웨이브플레이트 등)와 서로 링크합니다.

---

## 3. 검증 결과

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 (가이드 9장 `dist/{ko,en,zh-hant}/guides/<slug>/index.html` 생성 · 검증 뒤 `dist/` 원복) |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 123개 · HTML 156개) |
| `python3 -W error tests/run_js_tests.py` | 통과 (`모든 스크립트 동작 확인`) |
| `python3 tests/verify_images.py` | **오류 0** · 경고 4 (기존 `site/extra/arc-raiders` `<img decoding="async">` 경고 — 수정 금지 파일이라 이번 범위 밖) |
| `python3 tests/102a/test_102a_seo_data.py` | **265 passed · 0 failed** |
| 기존 회귀 | `tests/099a` 395 · `tests/100a` 447 · `tests/096a` 163 · `tests/097a` 265 · `tests/095a` 144 passed · `tests/099c` 9 tests OK |
| GitHub Actions (PR) | PR 생성 뒤 확인값을 완료 댓글에 기록 |

- 첫 빌드에서 `check_build.py`가 en/zh-Hant 가이드 페이지의 출처 라벨 한국어(가이드 3편 합계 343자)를 오류로 잡아, `data/source-labels.json`에 이번 가이드 전용 출처 라벨 31개의 en·zh-Hant 문장을 추가해 오류 0으로 맞췄습니다(기존 매핑은 변경 없음).

## 4. 미검증·범위 밖 항목

- **검색량 수치**: 키워드 도구·서치 콘솔 미연결로 월간 검색량 미확인(정성 판단).
- **게임 내 실측**: 스타포스 강화 UI의 확률·비용·스탯 표기, 명조 튜닝 화면의 천장 표시·소프트 천장 곡선은 직접 실측하지 않았습니다.
- **화면 렌더링**: 독립 계산기 페이지·화면·390/1280 폭·콘솔 에러는 초안뿐이라 미시행입니다. 가이드 9페이지는 정적 빌드 산출물로 확인합니다.
- **공식 1차 문서 미확보**: 스타포스 10~14성 확률·비용 공식·스탯표, 명조 별의 소리 교환비·소프트 천장 추정, 가이드 3편의 일부 콘텐츠 소모량(원신 필드 보스 40·농축 40, 스타레일 유물 40·주간 30, 명조 40/60, 명조 상한 240·6분)은 참고값입니다.
- **수정 금지 준수**: `data/tool-pages.json`·`scripts/*`·`site/extra/*`·`site/static/*`·`HANDOFF.md`·`CHANGELOG.md`·`BUGS.md`·`.github/workflows/*` 미수정, `dist/**`는 검증용 빌드 산출물만 만들고 원복해 커밋하지 않음. 허용 범위에서 `data/source-labels.json`에 출처 라벨 31개만 추가. `main`·`source` 직접 수정 없음, PR 병합·배포·force push 없음.
