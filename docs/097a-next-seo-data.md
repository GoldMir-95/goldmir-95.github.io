# 097-A 3차 검색 유입 데이터·FAQ 초안 (명조·포켓몬) + data/game-data 정합성 점검

> 업무 097-A · 2026-12-23 (KST) · Pickle
> 기준 `source` `9d5958f66bea774c9118794b26fd877ecfe8d7a1` (PR #159 병합본) → 작업 브랜치 실베이스 `27b3d37` (`source` 최신, `scripts/build.py` 유니코드 이스케이프 복원 1커밋 뒤)
> 담당 파일: 이 문서 · `tests/097a/` — `data/game-data/*`는 수정 사항 없음(아래 2장)
> `site/static/js/nexa-shared-data.js`(뮤즈 097-B가 #160 통합 중)·`scripts/build.py`·`scripts/check_build.py`·`data/tool-pages.json`·공통 CSS/JS/템플릿·`.github/workflows/*`·`dist/`·`main`은 건드리지 않았습니다. 아래 페이지 선언·게임 데이터는 **초안(draft)**이며 이 PR에는 넣지 않았습니다.

## 0. 요약

- **① 3차 검색 유입 후보 2종(초안)** — 2차 후보(096-A: 원신 퓨어 레진 · 붕괴: 스타레일 개척력, PR #160 초안·뮤즈 097-B 통합 중)와 겹치지 않게 골랐습니다.
  1. **명조 웨이브플레이트 회복·소진 계산기** — `/wuwa/waveplate-calculator/` (허브 `wuwa` · 앵커 `#tab-routine`). 허브 레일에 이미 있는 `calcPlate()`·상한 240·6분당 1·결정 12분당 1(최대 480)·연성 40/보스 60 데이터를 SSOT로 재사용합니다.
  2. **포켓몬 챔피언스 스피드 계산기** — `/pokemon/speed-calculator/` (허브 `pokemon` · 앵커 `#tab-rank`). 허브 `#pkm-data`의 42종 종족값 스피드(`mons[].s[5]`)를 SSOT로 읽고, `floor((종족값 + 20 + SP) × 성격 보정)`으로 실수치를 계산합니다.
- **② data/game-data 정합성 점검** — `data/game-data/`에는 `silver-palace/` 1종(6파일)만 있고, 지시된 `genshin`·`wuwa`·`starrail`·`tft`·`pokemon` 폴더는 **모두 없습니다**(`scripts/game_data.py --check`는 게임 1종 정합성 OK). 폴더가 없어 `data/game-data` 안에서 수정할 확인된 오류는 **0건**이며, 폴더를 새로 만들지 않았습니다(공통 로더가 `meta`·`characters`·`attributes` 필수 섹션을 요구하고 허브 인라인 자료 이관은 범위 밖). 5게임의 버전·확인일 메타는 각 허브 HTML/데이터 블록에 있습니다(2.2 표). 허브 출처 URL 39개를 HTTP로 확인한 결과 404/410 0건, 403(봇 차단) 2건뿐입니다(2.3).
- **③ 검증** — 빌드·검사·JS 테스트·`game_data.py --check`·`tests/097a` 결과는 3장과 PR 본문에 적었습니다.

---

## 1. 3차 검색 유입 후보 2종 (초안)

### 1.1 선정 요약

| # | 후보 | 독립 URL(예정) | 허브 · 앵커(실존) | 검색 의도(예) | 원본 데이터(SSOT, 현재 위치) | 공식 출처(확인일 2026-12-23) |
|---|---|---|---|---|---|---|
| 1 | 명조 웨이브플레이트 회복·소진 계산기 | `/wuwa/waveplate-calculator/` | `wuwa` · `#tab-routine` | 명조 웨이브플레이트 계산기 · 결정 웨이브 플레이트 회복 시간 · 웨이브플레이트 상한 · 결정 단체 | `site/extra/wuwa/index.html` 레일 `calcPlate()`·`#plate-now`/`#plate-out`(상한 240·6분당 1·결정 12분당 1·최대 480·연성 40·보스 60), `ROUTINE`(`d-plate`, `d-act`), 본문 계산 문구 | 공식 1.2 패치노트 `/ko|en/.../news/detail/1190` · 개발자 메시지 Vol.4 `.../detail/1109` · 1.0 공지 `.../detail/827` · 2.6 패치노트 `.../detail/3194` |
| 2 | 포켓몬 챔피언스 스피드 계산기 | `/pokemon/speed-calculator/` | `pokemon` · `#tab-rank` | 포켓몬 챔피언스 스피드 계산기 · 포챔스 스피드 · 준속 최속 · 스탯포인트 | `site/extra/pokemon/index.html` `#pkm-data` `mons[].s[5]`(42종 종족값 스피드)·`meta`(시즌 M-9·레귤레이션 M-D) + 기존 스피드 순위/스피드 대결(`speedRank`·`speedDuel`) | Play! Pokémon VGC 핸드북 §2.3(pokemon.com PDF, 레벨 50 자동 보정) · 포켓몬 챔피언스 공식 공지 레귤레이션 M-D(`champions-news.pokemon-home.com/ko/page/878.html`) |

- **수요 근거의 한계**: 키워드 도구·서치 콘솔 검색량을 연결하지 못해 월간 검색량 수치는 **미확인**입니다. 두 후보 모두 게임별 상시 소비 정보(행동력 회복 시간, 실전 스피드 실수치)라는 정성 판단만 둡니다. 포켓몬 스피드 계산기는 경쟁 도구(gamewith.ai·포챔랩·포켓스탯 등)가 있으나, NEXA는 **허브 42종 종족값 SSOT와 같은 화면(사용률·스피드 순위)** 을 이미 갖고 있어 별도 표를 복사하지 않고 만들 수 있는 점이 다릅니다. TFT 리롤 확률/경험치 계산기는 허브 `#tft-data`에 점수배·경험치 표가 없어 SSOT 추출이 불가능해 이번 후보에서 뺐습니다.
- **앵커**: 두 허브 모두 앵커 id가 실제로 있습니다(`wuwa`: `tab-routine` — “웨이브플레이트와 일일·주간 초기화는 오른쪽 패널에서 바로 봅니다”, `pokemon`: `tab-rank` — 상세에 스피드 순위·스피드 대결이 있음). `tool-pages.json`의 `anchor`는 허브 HTML에 실제 `id`가 있어야 빌드가 통과하므로 이 두 값을 적었습니다.
- **로컬 저장 키**: 명조 계산기는 기존 `wu_plate` 키를 그대로 쓰고 `nexa:*:v1` 키 규칙은 바꾸지 않습니다. 포켓몬 스피드 계산기는 새 저장이 필요 없으면 저장 키를 만들지 않습니다(허브 `nexa:pk:...` 키 미변경).
- **명칭**: 계획서의 “결정파장”은 게임 안/위키의 한국어 표기 **결정 웨이브 플레이트**(허브는 “웨이브플레이트”, 예비 재화는 “웨이브플레이트 결정”)를 가리킵니다. 위키 표기: 영문 Waveplate · 한국어 결정 웨이브 플레이트.

### 1.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 097A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "wuwa-waveplate-calculator",
    "hub": "wuwa",
    "slug": "waveplate-calculator",
    "anchor": "#tab-routine",
    "status": "draft",
    "lang": "ko",
    "title": {"ko": "명조 웨이브플레이트 계산기 — 회복 시간·가득 차는 시각·소진 횟수"},
    "description": {"ko": "명조 결정 웨이브 플레이트 보유량을 넣으면 상한 240까지 남은 시간과 가득 차는 시각, 연성 도전·보스 횟수를 계산합니다. 6분에 1 회복, 가득 차면 결정이 12분에 1개(최대 480) 쌓입니다."},
    "lede": {"ko": "지금 보유한 웨이브플레이트를 넣으면 상한 240까지 남은 시간과 가득 차는 한국 시간을 보여줍니다. 6분에 1씩 회복해 0에서 240까지 24시간이고, 상한에 닿으면 웨이브플레이트 결정이 12분에 1개씩 최대 480까지 쌓입니다. 연성·시뮬레이션 도전 40, 보스·주간 도전·테이싯 필드 60을 씁니다."},
    "keywords": ["명조", "웨이브플레이트", "결정 웨이브 플레이트", "웨이브플레이트 계산기", "결정 단체", "플레이트 회복 시간"],
    "aliases": ["명조 웨이브플레이트 계산기", "명조 결정 웨이브 플레이트 회복", "명조 플레이트 타이머"],
    "updated": "2026-12-23",
    "cat": "tool"
  },
  {
    "id": "pokemon-speed-calculator",
    "hub": "pokemon",
    "slug": "speed-calculator",
    "anchor": "#tab-rank",
    "status": "draft",
    "lang": "ko",
    "title": {"ko": "포켓몬 챔피언스 스피드 계산기 — 종족값·스탯포인트·성격 보정"},
    "description": {"ko": "포켓몬 챔피언스 스피드 실수치를 계산합니다. 종족값과 스피드 스탯포인트(0~32), 성격 보정(1.1·1·0.9)을 넣으면 (종족값+20+SP)×보정으로 준속·최속을 보여줍니다. 레귤레이션 M-D 42종 기준."},
    "lede": {"ko": "종족값과 스피드 스탯포인트, 성격 보정을 넣으면 포켓몬 챔피언스 스피드 실수치를 계산합니다. 공식은 (종족값+20+SP)×성격 보정이고 소수점은 버립니다. 한카리아스(102)는 32 SP 무보정 154, 상승 성격 169입니다."},
    "keywords": ["포켓몬 챔피언스", "스피드 계산기", "포챔스", "스탯포인트", "준속 최속", "종족값"],
    "aliases": ["포챔스 스피드 계산기", "포켓몬 챔피언스 스피드", "스피드 실수치 계산"],
    "updated": "2026-12-23",
    "cat": "tool"
  }
]
```

### 1.3 후보 1 — 명조 웨이브플레이트 회복·소진 계산기 (`/wuwa/waveplate-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 097A-DATA:wuwa-waveplate-calculator -->
```json
{
  "id": "wuwa-waveplate-calculator",
  "hub": "wuwa",
  "slug": "waveplate-calculator",
  "url": "/wuwa/waveplate-calculator/",
  "anchor": "#tab-routine",
  "checked_at": "2026-12-23",
  "hub_source": "site/extra/wuwa/index.html — 레일 #plate-now/#plate-out + calcPlate() (상한 240·6분당 1·결정 12분당 1·최대 480·연성 40·보스 60), ROUTINE d-plate/d-act, 본문 '하루 240을 다 쓰면 연성 6회, 또는 보스·테이싯 4회'",
  "game_version_context": "명조 4.0 개막(2026-12-22) · 허브 티어·도감 3.8 기준(2026-12-15 확인) · 4.0 공식 업데이트 내용 2026-12-23 대조",
  "facts": {
    "cap": {
      "value": 240,
      "unit": "waveplate",
      "official": false,
      "basis": "커뮤니티 위키·게임 내 표시 일치(wiki.gg Waveplate·Fandom·Game8). Kuro 공식 게시물에서 상한 수치를 적은 문장은 확인하지 못함",
      "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate", "https://wutheringwaves.fandom.com/wiki/Waveplate"]
    },
    "minutes_per_point": {
      "value": 6,
      "official": false,
      "basis": "커뮤니티 위키·게임 내 표시 일치(6분마다 1). 공식 1차 문서 미확보",
      "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate", "https://wutheringwaves.fandom.com/wiki/Waveplate"]
    },
    "full_from_zero_minutes": {
      "value": 1440,
      "official": false,
      "basis": "240 × 6분 = 1,440분(24시간, 계산값)",
      "sources": []
    },
    "crystal_minutes_per_point": {
      "value": 12,
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1190",
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1109"
      ],
      "note": "1.2 패치노트·개발자 메시지 Vol.4 '상한 도달 후 12분마다 결정 1개'"
    },
    "crystal_cap": {
      "value": 480,
      "official": true,
      "sources": ["https://wutheringwaves.kurogames.com/en/main/news/detail/1109"],
      "note": "개발자 메시지 Vol.4 '최대 480개, 도달 후 더 쌓이지 않음'"
    },
    "crystal_exchange": {
      "value": "equivalent_value",
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1190",
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1109"
      ],
      "note": "공식 문구는 '동등한 가치(equivalent value)로 교환'"
    },
    "crystal_exchange_ratio_1to1": {
      "value": 1,
      "official": false,
      "basis": "위키는 1:1 교환으로 표기. 공식 문구에는 비율 숫자가 없음",
      "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate", "https://wutheringwaves.fandom.com/wiki/Waveplate"]
    },
    "crystal_full_from_zero_minutes": {
      "value": 5760,
      "official": false,
      "basis": "480 × 12분 = 5,760분(96시간 = 4일, 계산값)"
    },
    "crystal_solvent": {
      "value": 60,
      "official": true,
      "sources": ["https://wutheringwaves.kurogames.com/en/main/news/detail/827"],
      "note": "1.0 공지 'Crystal Solvent ×20 (1 Crystal Solvent = 60 Waveplates)'"
    },
    "crystal_solvent_batch": {
      "value": true,
      "official": true,
      "sources": ["https://wutheringwaves.kurogames.com/en/main/news/detail/3194"],
      "note": "2.6 패치노트 '결정 용제를 한 번에 여러 개 사용'"
    },
    "daily_activity_spend": {
      "spend": 180,
      "points": 60,
      "official": true,
      "sources": [
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1109",
        "https://wutheringwaves.kurogames.com/en/main/news/detail/1190"
      ],
      "note": "1.2에서 일일 임무 '웨이브플레이트 180개 소모' 활동 점수 20 → 60"
    },
    "daily_activity_breakdown": {
      "official": false,
      "basis": "허브 ROUTINE d-act: 웨이브플레이트 180 소모 60점 + 로그인 20점 + 나이트메어·테이섯 둥지 1회 20점 = 100점. 로그인·둥지 점수는 공식 1차 문서 미확보",
      "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]
    },
    "costs": {
      "simulation": {"value": 40, "official": false, "basis": "위키 'Simulation Challenge 40'(연방 레벨 1). 공식 1차 미확보", "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]},
      "forgery": {"value": 40, "official": false, "basis": "위키 'Forgery Challenge 40'(연방 레벨 20)", "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]},
      "boss": {"value": 60, "official": false, "basis": "위키 'Boss Challenge 60'(연방 레벨 10)·허브 calcPlate 사용", "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]},
      "weekly": {"value": 60, "official": false, "basis": "위키 'Weekly Challenge 60'(연방 레벨 15)·허브 ROUTINE '주간 도전 3회 1회 60'", "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]},
      "tacet_field": {"value": 60, "official": false, "basis": "위키 'Tacet Field 60'(연방 레벨 19)·허브 본문 '보스·테이싯 4회'", "sources": ["https://wutheringwaves.wiki.gg/wiki/Waveplate"]}
    },
    "astrite_refill_exists": {
      "value": true,
      "official": true,
      "sources": ["https://wutheringwaves.kurogames.com/en/main/news/detail/1190"],
      "note": "1.2 패치노트 버그 수정 항목에 '별의 소리를 웨이브플레이트로 교환' 언급(비율 없음)"
    },
    "astrite_refill_cumulative": {
      "value": [60, 120, 240, 360, 480, 600],
      "unit": "astrite for up to 60..360 waveplates (1일 6회)",
      "official": false,
      "basis": "Fandom 위키 표(1회 60 웨이브플레이트, 하루 6회, 누적 별의 소리 60·120·240·360·480·600). 공식 1차 미확보",
      "sources": ["https://wutheringwaves.fandom.com/wiki/Waveplate"]
    }
  },
  "rules": {
    "formula": "need = max(0, cap - now); minutes = need * 6; hours = floor(minutes/60); mins = minutes % 60; full_at = now + minutes (KST); runs40 = floor(need/40); runs60 = floor(need/60)",
    "crystal_formula": "now >= cap ? crystals += floor(elapsed_min / 12) capped at 480; full 480 crystals = 480 * 12 min = 5760 min (96h)",
    "examples": [
      {"now": 0, "need": 240, "minutes": 1440, "label": "24시간 0분", "runs40": 6, "runs60": 4, "note": "허브 본문 '하루 240을 다 쓰면 연성 6회, 또는 보스·테이싯 4회'와 일치"},
      {"now": 180, "need": 60, "minutes": 360, "label": "6시간 0분", "runs40": 1, "runs60": 1},
      {"now": 200, "need": 40, "minutes": 240, "label": "4시간 0분", "runs40": 1, "runs60": 0},
      {"now": 240, "need": 0, "minutes": 0, "label": "가득", "note": "이후 결정 12분당 1개, 최대 480 (96시간)"}
    ],
    "crystal_examples": [
      {"elapsed_hours": 24, "crystals": 120, "note": "12분당 1 → 시간당 5 → 24시간 120"},
      {"elapsed_hours": 96, "crystals": 480, "note": "최대 480 도달(96시간=4일)"}
    ]
  },
  "hub_elements": ["plate-now", "plate-out"],
  "local_storage_keys": ["wu_plate"],
  "source_notes": [
    "상한 240과 6분당 1은 공식 게시물에서 확인되지 않아 official:false로 두었습니다(SenseOS 가이드도 'Kuro 공식 출처로 읽을 수 있는 문서에 없다'고 적음). 페이지 공개 전 게임 내 웨이브플레이트 화면 문구로 재확인하거나, 문구에 '커뮤니티·게임 표시 기준'을 밝혀야 합니다.",
    "공식 한국어 뉴스 URL(ko/main/news/detail/1190 등)도 HTTP 200을 반환했으나 본문이 JS로 그려져 외부 크롤러로 읽지 못했습니다. 위 sources는 직접 읽은 영문 공식 페이지입니다.",
    "4.0 공식 패치노트(2026-12-21, /en/main/news/detail/6037) 첫 부분에서 웨이브플레이트 규칙 변경 문구는 확인되지 않았습니다(전문 대조 아님)."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 097A-FAQ:wuwa-waveplate-calculator -->
```json
[
  {
    "q": "명조 웨이브플레이트 상한과 회복 속도는?",
    "a": "상한은 240이고 6분에 1씩 회복해 0에서 가득까지 24시간이 걸립니다. 상한에 도달하면 웨이브플레이트 결정이 12분에 1개씩 최대 480까지 쌓입니다.",
    "official": false,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1190",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1109",
      "https://wutheringwaves.wiki.gg/wiki/Waveplate"
    ],
    "checked": "2026-12-23"
  },
  {
    "q": "웨이브플레이트가 가득 찬 뒤에는 어떻게 되나요?",
    "a": "상한에 닿으면 웨이브플레이트 대신 웨이브플레이트 결정이 12분에 1개씩 최대 480개까지 쌓입니다. 결정은 웨이브플레이트와 동등한 가치로 교환합니다(위키 표기 1:1).",
    "official": false,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1190",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1109",
      "https://wutheringwaves.wiki.gg/wiki/Waveplate"
    ],
    "checked": "2026-12-23"
  },
  {
    "q": "결정 용제 1개로 얼마나 회복하나요?",
    "a": "결정 용제 1개를 쓰면 웨이브플레이트 60개가 회복됩니다. 2.6 버전부터는 결정 용제를 한 번에 여러 개 사용할 수 있습니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/827",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/3194"
    ],
    "checked": "2026-12-23"
  },
  {
    "q": "일일 활동 '웨이브플레이트 180개 소모'는 점수를 얼마나 주나요?",
    "a": "웨이브플레이트를 180개 소모하면 활동 점수 60점을 받습니다. 1.2 버전에서 20점에서 60점으로 오른 값입니다.",
    "official": true,
    "sources": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1109",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1190"
    ],
    "checked": "2026-12-23"
  },
  {
    "q": "웨이브플레이트 0에서 가득까지, 결정 480개까지 얼마나 걸리나요?",
    "a": "웨이브플레이트는 6분에 1이라 240까지 1,440분(24시간), 결정은 12분에 1이라 480개까지 5,760분(96시간, 4일)이 걸립니다. 둘 다 비율에서 계산한 값입니다.",
    "official": false,
    "sources": [
      "https://wutheringwaves.wiki.gg/wiki/Waveplate",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/1109"
    ],
    "checked": "2026-12-23"
  }
]
```

**미검증·보류(후보 1)**

- 상한 240·6분당 1은 `official: false`입니다(공식 문서 미확보). 허브 FAQ·`calcPlate()`가 이미 같은 값을 쓰므로 화면 간 불일치는 없습니다.
- 연성·시뮬레이션 40, 보스·주간·테이싯 60 소모량은 위키 기준(`official: false`)입니다. 허브 `calcPlate()`는 40·60만 사용합니다.
- 별의 소리 보충 비용(하루 6회, 누적 60·120·240·360·480·600)은 Fandom 표 기준이며 공식 1차 문서가 아닙니다. 계산기 1차 범위에서는 빼고, 넣을 때 `official` 표시를 분리합니다.
- 일일 활동 100점 구성(180 소모 60 + 로그인 20 + 둥지 20)은 허브 ROUTINE 문장이고 공식 문서로 확인하지 못했습니다.

### 1.4 후보 2 — 포켓몬 챔피언스 스피드 계산기 (`/pokemon/speed-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 097A-DATA:pokemon-speed-calculator -->
```json
{
  "id": "pokemon-speed-calculator",
  "hub": "pokemon",
  "slug": "speed-calculator",
  "url": "/pokemon/speed-calculator/",
  "anchor": "#tab-rank",
  "checked_at": "2026-12-23",
  "hub_source": "site/extra/pokemon/index.html — <script id=\"pkm-data\"> mons[].s[5] (종족값 스피드 42종, PokeAPI) · meta(season M-9, reg M-D, official 2026-12-15 20:09 KST) · 기존 speedRank/speedBand/speedDuel",
  "data_meta": {
    "season": "M-9",
    "regulation": "M-D",
    "regulation_period": "2026-12-02 ~ 2027-03-03 10:59",
    "official_ranked_updated": "2026-12-15 20:09 KST",
    "mon_count": 42,
    "base_stat_source": "PokeAPI (허브 표기)"
  },
  "facts": {
    "battle_level": {
      "value": 50,
      "official": true,
      "sources": ["https://www.pokemon.com/static-assets/content-assets/cms2/pdf/play-pokemon/rules/play-pokemon-vgc-tournament-handbook-en.pdf"],
      "note": "Play! Pokémon VGC Tournament Handbook(2026-09-01 개정) §2.3 'Lv. 50 자동 보정'"
    },
    "regulation_m_d": {
      "value": "2026-12-02 ~ 2027-03-03 10:59",
      "official": true,
      "sources": ["https://champions-news.pokemon-home.com/ko/page/878.html"],
      "note": "포켓몬 챔피언스 공식 공지 '레귤레이션 M-D에 대해(12월 2일 갱신)'"
    },
    "formula": {
      "value": "floor((base_speed + 20 + sp) * alignment)",
      "official": false,
      "basis": "Bulbapedia Stat point·Stat 항목과 Pokémon Showdown Champions 모드, 커뮤니티 계산기 다수 일치. The Pokémon Company 1차 문서에서 산식을 적은 곳은 확인 못 함",
      "sources": [
        "https://bulbapedia.bulbagarden.net/wiki/Stat_point",
        "https://bulbapedia.bulbagarden.net/wiki/Pok%C3%A9mon_Champions"
      ]
    },
    "base_offset": {
      "value": 20,
      "official": false,
      "basis": "메인 시리즈 레벨 50·IV 31 산식에서 유도된 값(Bulbapedia·커뮤니티 계산기 일치)",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"]
    },
    "sp_max_per_stat": {
      "value": 32,
      "official": false,
      "basis": "Bulbapedia·커뮤니티 계산기 일치. 공식 1차 문서·공식 사이트 문장은 미확인",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"]
    },
    "sp_total": {
      "value": 66,
      "official": false,
      "basis": "Bulbapedia·커뮤니티 계산기 일치. 공식 1차 문장 미확인",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"]
    },
    "alignment_multipliers": {
      "value": {"up": 1.1, "neutral": 1.0, "down": 0.9},
      "official": false,
      "basis": "Bulbapedia·커뮤니티 계산기 일치",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"]
    },
    "alignment_count": {
      "value": 21,
      "official": false,
      "basis": "커뮤니티·위키(Game8 Stat Alignment 목록) 기준. 무보정 1종만 있는 점이 본가 성격과 다름",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Pok%C3%A9mon_Champions"]
    },
    "base_stats_source_official": {
      "value": false,
      "official": false,
      "basis": "종족값은 PokeAPI(비공식 공개 API) — 허브 #pkm-data 표기. The Pokémon Company가 종족값 표를 웹에 공개하지 않음",
      "sources": ["https://pokeapi.co/"]
    },
    "rank_multipliers": {
      "value": {"+1": 1.5, "+2": 2.0, "+3": 2.5, "+4": 3.0, "+5": 3.5, "+6": 4.0, "-1": 0.6666667, "-2": 0.5, "-3": 0.4, "-4": 0.3333333, "-5": 0.2857143, "-6": 0.25},
      "official": false,
      "basis": "본가 배틀 규칙(스피드 랭크 배율) — 포켓몬 챔피언스 적용은 커뮤니티 계산기(Showdown 등) 기준",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat"]
    },
    "battle_modifiers": {
      "value": {"tailwind": 2.0, "paralysis": 0.5, "choice_scarf": 1.5, "swift_swim_style_weather": 2.0},
      "official": false,
      "basis": "커뮤니티 계산기·Showdown 기준. 스피드 랭크·순풍·마비·구애스카프는 소수점 버림",
      "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat"]
    }
  },
  "base_speed_ssot": {
    "source": "#pkm-data mons[].s[5]",
    "mon_count": 42,
    "fastest": {"ko": "레지에레키", "en": "Regieleki", "base": 200},
    "slowest": {"ko": "어써러셔", "en": "Dondozo", "base": 35}
  },
  "reference": [
    {"ko": "한카리아스", "en": "Garchomp", "base": 102, "neutral0": 122, "max_neutral": 154, "max_boost": 169, "min": 109},
    {"ko": "드래펄트", "en": "Dragapult", "base": 142, "neutral0": 162, "max_neutral": 194, "max_boost": 213, "min": 145},
    {"ko": "레지에레키", "en": "Regieleki", "base": 200, "neutral0": 220, "max_neutral": 252, "max_boost": 277, "min": 198},
    {"ko": "리자몽", "en": "Charizard", "base": 100, "neutral0": 120, "max_neutral": 152, "max_boost": 167, "min": 108},
    {"ko": "갸라도스", "en": "Gyarados", "base": 81, "neutral0": 101, "max_neutral": 133, "max_boost": 146, "min": 90}
  ],
  "rules": {
    "formula": "speed = floor((base + 20 + sp) * align); sp 0..32; align in {1.1, 1.0, 0.9}",
    "examples": [
      {"scenario": "한카리아스 최속 vs 리자몽 최속", "a": {"ko": "한카리아스", "sp": 32, "align": 1.1, "speed": 169}, "b": {"ko": "리자몽", "sp": 32, "align": 1.1, "speed": 167}, "winner": "한카리아스", "note": "169 > 167"},
      {"scenario": "갸라도스 명랑 29 SP + 용의춤 1회(스피드 랭크 +1)", "ko": "갸라도스", "sp": 29, "align": 1.1, "speed": 143, "after_rank": 214, "target": {"ko": "드래펄트", "speed": 213}, "result": "214 > 213 → 추월", "note": "(81+20+29)×1.1=143.0, 143×1.5=214.5 → 214"},
      {"scenario": "갸라도스 명랑 28 SP + 용의춤 1회", "ko": "갸라도스", "sp": 28, "align": 1.1, "speed": 141, "after_rank": 211, "target": {"ko": "드래펄트", "speed": 213}, "result": "211 < 213 → 부족", "note": "(81+20+28)×1.1=141.9 → 141, 141×1.5=211.5 → 211"},
      {"scenario": "갸라도스 명랑 30 SP + 용의춤 1회", "ko": "갸라도스", "sp": 30, "align": 1.1, "speed": 144, "after_rank": 216, "target": {"ko": "드래펄트", "speed": 213}, "result": "216 > 213 → 추월"}
    ]
  },
  "source_notes": [
    "스탯포인트 66·32와 실수치 산식은 여러 커뮤니티 위키·계산기가 일치하지만, The Pokémon Company가 직접 적은 1차 문서는 확인하지 못해 official:false로 두었습니다(공식 레벨 50 규칙만 VGC 핸드북으로 official:true).",
    "허브 데이터는 시즌 M-9·레귤레이션 M-D(2026-12-02~2027-03-03) 기준이며 공식 랭크배틀 집계는 2026-12-15 20:09 KST 갱신본입니다. 시즌·레귤레이션이 바뀌면 메타와 함께 확인일을 갱신합니다.",
    "포켓몬 스피드 계산기는 공격 상성 계산기(/pokemon/type-calculator/)와 달리 허브 `#pkm-data` 외 새 수치를 만들지 않고, 종족값 스피드만 SSOT로 읽습니다."
  ]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 097A-FAQ:pokemon-speed-calculator -->
```json
[
  {
    "q": "포켓몬 챔피언스 스피드 실수치는 어떻게 계산하나요?",
    "a": "레벨 50 자동 보정 기준으로 (스피드 종족값 + 20 + 스피드 스탯포인트) × 성격 보정을 계산하고 소수점을 버립니다. 성격 보정은 스피드 상승 1.1, 무보정 1, 하락 0.9입니다. 예를 들어 종족값 102인 한카리아스는 32 SP에 상승 성격이면 (102+20+32)×1.1 = 169.4 → 169입니다.",
    "official": false,
    "sources": [
      "https://www.pokemon.com/static-assets/content-assets/cms2/pdf/play-pokemon/rules/play-pokemon-vgc-tournament-handbook-en.pdf",
      "https://bulbapedia.bulbagarden.net/wiki/Stat_point"
    ],
    "checked": "2026-12-23"
  },
  {
    "q": "준속과 최속은 어떻게 다른가요?",
    "a": "준속은 스피드 무보정 성격에 32 SP를 준 값(한카리아스 154), 최속은 스피드 상승 성격에 32 SP를 준 값(한카리아스 169)입니다. 종족값 100인 리자몽의 최속은 167이라 한카리아스 최속 169가 먼저 움직입니다.",
    "official": false,
    "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"],
    "checked": "2026-12-23"
  },
  {
    "q": "스탯포인트(SP)는 능력치마다, 한 마리당 몇까지 줄 수 있나요?",
    "a": "한 능력치에 최대 32, 한 마리에 합계 66까지 줄 수 있습니다. 위키·커뮤니티 계산기 기준이며 공식 1차 문장은 확인되지 않았습니다.",
    "official": false,
    "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point"],
    "checked": "2026-12-23"
  },
  {
    "q": "드래펄트처럼 빠른 포켓몬을 앞지르려면 SP를 얼마나 줘야 하나요?",
    "a": "갸라도스(종족값 81)는 명랑 29 SP에서 143이고, 용의춤 1회(스피드 랭크 +1, ×1.5)로 214가 되어 드래펄트 최속 213을 넘습니다. 28 SP는 141에서 211로 남아 부족합니다.",
    "official": false,
    "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat_point", "https://bulbapedia.bulbagarden.net/wiki/Stat"],
    "checked": "2026-12-23"
  },
  {
    "q": "배틀 중에 스피드를 바꾸는 보정에는 무엇이 있나요?",
    "a": "스피드 랭크 +1은 1.5배(최대 +6은 4배), 순풍은 2배, 마비는 0.5배, 구애스카프는 1.5배(소수점 버림)입니다. 다만 최종 스피드가 같으면 50% 확률로 선공이 갈립니다.",
    "official": false,
    "sources": ["https://bulbapedia.bulbagarden.net/wiki/Stat"],
    "checked": "2026-12-23"
  }
]
```

**미검증·보류(후보 2)**

- 실수치 산식 `(종족값+20+SP)×보정`과 SP 66·32는 커뮤니티 위키·계산기 합치 기준이며 TPC 1차 문서가 아닙니다(`official: false`). 공식으로 확인한 것은 레벨 50 자동 보정(VGC 핸드북)과 레귤레이션 M-D 기간·공지입니다.
- 종족값은 허브 `#pkm-data`(PokeAPI) 기준입니다. 42종 밖의 포켓몬을 계산기에 넣으려면 허브 데이터 확장이 먼저 필요합니다.
- 랭크 배율·순풍·마비·구애스카프 보정은 본가 규칙을 옮긴 커뮤니티 기준이며, 포켓몬 챔피언스에서의 동일 적용은 커뮤니티 계산기 다수 일치로만 확인했습니다.
- 21종 성격 보정(무보정 1종만 존재)은 위키 목록 기준입니다.

### 1.5 확장 SSOT 제안 (`data/game-data/<slug>/`)

현재 `scripts/game_data.py`는 `meta`·`characters`·`attributes`(필수)와 `bosses`·`missions`·`facts`(선택)만 허용합니다. 두 후보를 `data/game-data/`로 옮기려면 공통 로더를 확장해야 합니다(공통 파일 — 이번 PR 범위 밖).

- **명조**: 선택 섹션 1개(`waveplate`)를 추가해야 하므로 아래 초안만 문서에 둡니다. 허브 `calcPlate()`의 인라인 수치를 먼저 SSOT로 옮기고 허브가 번들을 읽게 바꾸는 순서가 맞습니다.

```json
{
  "data/game-data/wuwa/meta.json": {
    "schema": 1,
    "slug": "wuwa",
    "name": {"ko": "명조", "en": "Wuthering Waves"},
    "checked_at": "2026-12-23",
    "sections": ["waveplate"],
    "hub": {"path": "/wuwa/", "inline_guard": ["calcPlate"]}
  },
  "data/game-data/wuwa/waveplate.json": {
    "checked_at": "2026-12-23",
    "cap": 240,
    "minutes_per_point": 6,
    "crystal_minutes_per_point": 12,
    "crystal_cap": 480,
    "crystal_solvent": 60,
    "daily_activity_spend": 180,
    "daily_activity_points": 60,
    "costs": {"simulation": 40, "forgery": 40, "boss": 60, "weekly": 60, "tacet_field": 60},
    "official": {"minutes_per_point": false, "cap": false, "crystal_minutes_per_point": true, "crystal_cap": true, "crystal_solvent": true, "daily_activity_spend": true, "costs": false}
  }
}
```

- **포켓몬**: 종족값 스피드는 이미 `#pkm-data` `mons[].s[5]`에 있고 계산기 렌더러가 이 블록을 읽으면 되므로 새 `data/game-data` 섹션은 필요 없습니다. 렌더러 상수(20·32·66·1.1·0.9)만 `pokemon-speed-calculator` 렌더러에 둡니다.

### 1.6 페이지가 생겼을 때의 SEO·동선 설계 메모(공통 담당용)

1. `tool-pages.json`에 위 선언을 `status: draft`로 먼저 넣고, 렌더러(`wuwa-waveplate-calculator`·`pokemon-speed-calculator`)와 `tool_content_renderers` 등록서가 생기면 `published`로 올립니다(094-B·096-A와 같은 방식). `published`인데 `content`가 없으면 빌드가 중단됩니다.
2. 초기 HTML에 **계산 공식·예시·FAQ·확인일**을 정적으로 싣고, 화면 계산은 허브와 같은 식(명조 `calcPlate()` / 포켓몬 산식)을 씁니다. 데이터를 복사하지 않고 원본에서 빌드 시 생성합니다.
3. 구조화 데이터: `WebApplication`(dateModified=2026-12-23) + `BreadcrumbList` + `FAQPage`(화면 FAQ와 같은 문장).
4. 허브 `#tab-routine`/`#tab-rank`로 가는 CTA와 허브 내부링크 자동 주입을 그대로 쓰고, `/wuwa/` 허브 FAQ·`/pokemon/` 타입 상성 계산기와 관련 링크로 잇습니다.
5. 갱신: 패치로 상한·소모량·시즌이 바뀌면 `checked_at`·`updated`와 본문 확인일을 함께 갱신합니다.

---

## 2. `data/game-data/` 정합성 점검 (2026-12-23 KST)

### 2.1 폴더·파일 존재 여부

- `data/game-data/`에는 **`silver-palace/` 1종만** 있습니다: `meta.json`·`characters.json`·`attributes.json`·`bosses.json`·`missions.json`·`facts.json` (+ 121-A 참고 확장 `puzzle-guides.json`, `meta.sections` 번들 미포함).
- 지시된 핵심 5게임 폴더 **`genshin`·`wuwa`·`starrail`·`tft`·`pokemon`는 모두 없습니다**(`meta.json`도 없음). 따라서 `data/game-data` 안에는 버전/확인일 메타·출처 URL을 점검할 파일이 없고, **수정한 파일 0건**입니다.
- 폴더를 새로 만들지 않은 이유: `scripts/game_data.py`가 `meta`·`characters`·`attributes` 필수 섹션과 로스터/속성 스키마를 요구하며, 이 5게임 자료는 아직 허브 HTML 인라인(JS 상수·`#tft-data`·`#pkm-data`·`#genshin-data`)에 있습니다. 이관은 공통 로더 확장·허브 수정이 필요한 별도 작업입니다(범위 밖).
- `python3 scripts/game_data.py --check` 결과: **`[game-data] 정합성 OK — 게임 1종`** (silver-palace: 로스터 20명(무료 6)·속성 7·보스 표 12행·임무 52건).

<!-- 097A-DATA:game-data-audit -->
```json
{
  "checked_at": "2026-12-23",
  "game_data_dir": "data/game-data",
  "existing_folders": ["silver-palace"],
  "targets": {
    "genshin": {"exists": false, "files": [], "meta": null},
    "wuwa": {"exists": false, "files": [], "meta": null},
    "starrail": {"exists": false, "files": [], "meta": null},
    "tft": {"exists": false, "files": [], "meta": null},
    "pokemon": {"exists": false, "files": [], "meta": null}
  },
  "silver_palace": {
    "exists": true,
    "files": ["meta.json", "characters.json", "attributes.json", "bosses.json", "missions.json", "facts.json", "puzzle-guides.json"],
    "game_version": "1.0",
    "checked_at": "2026-12-15",
    "game_data_check": "pass"
  },
  "edits_made": [],
  "hub_metadata": {
    "genshin": {
      "data_location": "site/extra/genshin/index.html (인라인 ROSTER·REACTIONS·ROUTINE·CODES_*, JSON-LD FAQ)",
      "current_version": "7.3 (2026-12-16 적용)",
      "tier_data_basis": "7.2 기준 (데이터 기준 2026-12-15)",
      "checked_notes": "아이콘 2026-12-20 수집, 코드 2026-12-23 확인",
      "source_url_count": 9
    },
    "wuwa": {
      "data_location": "site/extra/wuwa/index.html (인라인 ROSTER·ROUTINE·CODES_*, 레일 calcPlate)",
      "current_version": "4.0 개막 (2026-12-22)",
      "tier_data_basis": "3.8 기준 (2026-12-15 확인)",
      "checked_notes": "4.0 공식 업데이트 내용 2026-12-23 대조, 코드 2026-12-21 확인",
      "source_url_count": 5
    },
    "starrail": {
      "data_location": "site/extra/starrail/index.html (인라인 ROSTER·ROUTINE·MODES, JSON-LD FAQ)",
      "current_version": "4.8 개막 (2026-12-23)",
      "tier_data_basis": "4.7 기준 (2026-12-15 확인)",
      "checked_notes": "4.8 공식 업데이트 안내 2026-12-23 대조, 코드 2026-12-23 확인",
      "source_url_count": 5
    },
    "tft": {
      "data_location": "site/extra/tft/index.html #tft-data JSON (patch·decks·augments·items)",
      "current_version": "19.2 (since 2026-12-15, checked 2026-12-20)",
      "tier_data_basis": "19.2 메타 집계(2026-12-20 확인, 증강 티어는 19.1 판단 유지)",
      "checked_notes": "분석 보드 3,449,663개 · OP.GG 19.2 집계",
      "source_url_count": 12
    },
    "pokemon": {
      "data_location": "site/extra/pokemon/index.html #pkm-data JSON (meta·mons 42·chart·teams·builds·sources)",
      "current_version": "시즌 M-9 · 레귤레이션 M-D (2026-12-02 ~ 2027-03-03 10:59)",
      "tier_data_basis": "공식 랭크배틀 2026-12-15 20:09 KST · 커뮤니티 최근 7일(2026-12-15)",
      "checked_notes": "토너먼트 최근 14일(2026-12-14), 42종 종족값 스피드 PokeAPI",
      "source_url_count": 8
    }
  },
  "source_url_check": {
    "method": "curl -L -m 20 (Mozilla UA), 2026-12-23",
    "total": 39,
    "ok_200": 37,
    "blocked_403": [
      "https://www.icy-veins.com/honkai-star-rail/dailies",
      "https://www.metasrc.com/ko/tft/comps/illbeats-draven"
    ],
    "broken_404_410": [],
    "note": "wuwa 공식 루트 https://wutheringwaves.kurogames.com/ 는 200으로 new-federation.kurogames-global.com 으로 리디렉션(정상). 403 2건은 봇 차단 응답으로 URL 오류로 단정하지 않음."
  }
}
```

### 2.2 5게임 버전·확인일 메타 현황 (허브 기준 — `data/game-data` 폴더 없음)

| 게임 | 자료 위치 | 현재 버전 | 티어·집계 기준 | 확인일 메타 | 출처 URL(확인 수) |
|---|---|---|---|---|---|
| 원신 `genshin` | `site/extra/genshin/index.html` 인라인 + JSON-LD FAQ | 7.3 (2026-12-16 적용) | 7.2 기준(데이터 2026-12-15) | 아이콘 2026-12-20 · 코드 2026-12-23 | 9 (전부 200) |
| 명조 `wuwa` | `site/extra/wuwa/index.html` 인라인 + 레일 `calcPlate` | 4.0 개막(2026-12-22) | 3.8 기준(2026-12-15 확인) | 4.0 내용 2026-12-23 대조 · 코드 2026-12-21 | 5 (전부 200) |
| 스타레일 `starrail` | `site/extra/starrail/index.html` 인라인 + JSON-LD FAQ | 4.8 개막(2026-12-23) | 4.7 기준(2026-12-15 확인) | 4.8 안내 2026-12-23 대조 · 코드 2026-12-23 | 5 (200 4 · 403 1) |
| TFT `tft` | `site/extra/tft/index.html` `#tft-data` JSON | 패치 19.2 (since 2026-12-15) | 덱 19.2 집계(2026-12-20 확인), 증강 19.1 판단 | checked 2026-12-20 | 12 (200 11 · 403 1) |
| 포켓몬 `pokemon` | `site/extra/pokemon/index.html` `#pkm-data` JSON | 시즌 M-9 · 레귤레이션 M-D(2026-12-02~2027-03-03 10:59) | 공식 랭크배틀 2026-12-15 20:09 KST · 커뮤니티 최근 7일 2026-12-15 | 토너먼트 2026-12-14 | 8 (전부 200) |

- 허브별 확인일이 항목마다 다른 것(예: 코드 12-23 vs 아이콘 12-20)은 허브 문구에 범위가 적혀 있어 오류로 보지 않았습니다.
- **ts·포켓몬처럼 데이터 블록이 JSON인 허브는 없으며**(`tft`·`pokemon`만 JSON 블록, 나머지 3종은 인라인 JS 상수), `data/game-data` 이관은 아직 안 된 상태입니다.

### 2.3 출처 URL 점검 결과

- 5게임 허브 HTML·데이터 블록에서 추출한 외부 출처 URL **39개**를 확인(2026-12-23): **200 37개 · 403 2개 · 404/410 0개**.
  - 403: `https://www.icy-veins.com/honkai-star-rail/dailies`(스타레일), `https://www.metasrc.com/ko/tft/comps/illbeats-draven`(TFT) — 봇 차단 응답으로 보이며 URL 자체 오류로 단정하지 않았습니다.
  - 명조 공식 루트 `https://wutheringwaves.kurogames.com/` 는 200과 함께 `new-federation.kurogames-global.com` 으로 리디렉션됩니다(정상).
- **확인된 실제 오류가 없어 수정 없음.**

---

## 3. 검증 결과

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 · 오류·경고 0 (빌드 후 `dist/`는 HEAD로 원복 — 커밋에 `dist` 변경 없음) |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 페이지 114개 · HTML 141개) |
| `python3 -W error tests/run_js_tests.py` | 통과 (`모든 스크립트 동작 확인`) |
| `python3 scripts/game_data.py --check` | `정합성 OK — 게임 1종` (silver-palace) |
| `python3 tests/097a/test_097a_seo_data.py` | **265 passed · 0 failed** |
| 변경 파일 | `docs/097a-next-seo-data.md`(신규) · `tests/097a/test_097a_seo_data.py`(신규) — `data/game-data/*` 수정 없음 |

---

## 4. 미검증·범위 밖 항목

- **로그인 전용 공지**: 게임 내 공지·로그인 후 공개되는 공식 게시물은 열람하지 못했습니다(명조 공식 한국어 뉴스 본문은 JS 렌더링으로 외부 크롤러가 읽지 못해 영문 공식 페이지만 인용).
- **공식 1차 문서 미확보 수치**: 명조 웨이브플레이트 상한 240·6분당 1·콘텐츠별 소모량·별의 소리 보충 비용, 포켓몬 스탯포인트 66·32·실수치 산식·성격 21종·랭크/순풍/마비/구애스카프 보정 — 모두 `official: false`로 표시했습니다.
- **검색량 수치**: 키워드 도구·서치 콘솔 연결 전이라 두 후보의 월간 검색량은 미확인(정성 판단).
- **화면 렌더링**: 페이지·선언을 이 PR에 넣지 않았으므로(초안만) 통합 후 실제 화면·스크린샷·390/1280 폭·콘솔 에러 검증은 미시행입니다.
- **게임 내 실측**: 명조 웨이브플레이트 화면·포켓몬 챔피언스 훈련 화면의 실제 표기는 게임을 실행해 확인하지 않았습니다.
- **`data/game-data/` 5게임 폴더**: 존재하지 않아 `data/game-data` 내 메타·URL 오류 수정 없음(허브 기준 현황만 2장에 기록). 폴더 생성·이관은 공통 로더(`scripts/game_data.py`) 확장이 먼저 필요합니다.
- **허브 403 URL 2건**: `icy-veins`·`metasrc`는 브라우저 접근으로 재확인 필요(봇 차단 응답).
- **096-A #160**: 2차 후보 문서·쿠폰 변경은 PR #160(Draft, 현재 `source`와 충돌 표시)에 있고 이 PR은 건드리지 않았습니다.
