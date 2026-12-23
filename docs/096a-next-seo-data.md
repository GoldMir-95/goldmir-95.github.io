# 096-A 2차 검색 유입 원본 데이터·FAQ 초안 (핵심 5게임)

> 업무 096-A · 2026-12-23 (KST) · Pickle · 기준 `source` `1786b9e199e35f6f84ed4adb8b5d7f4d95704ee2`
> 담당 파일: 이 문서 · `site/static/js/nexa-shared-data.js`(쿠폰 1줄) · `tests/096a/`
> 공통 빌더(`scripts/build.py`·`scripts/check_build.py`·`data/tool-pages.json`·`scripts/coupon_pages.py`)·공통 CSS/JS/템플릿·`.github/workflows/*`·`dist/`·`main`은 건드리지 않았습니다. 아래 페이지 선언·게임 데이터는 **초안(draft)**이며 이 PR에는 넣지 않았습니다(선언 파일 수정 금지).

## 0. 요약

- **① 잔여 쿠폰 출처·최신성 정리**
  - `pokemon:10M1NTRNR`: 포켓몬 공식 웹페이지에서 코드 원문을 확인하지 못했습니다 → 분류 규칙에 맞게 `s: official → reported`로 내리고, `src`를 추적기(Serebii) 페이지로 정비했습니다. 만료일 `2026-12-31`·보상·`expireDate`는 유지합니다.
  - **명조 4.0(12-22 개막)**: 글로벌 서버의 **신규 공식 리딤코드 없음**. 중국 서버 한정 `ABBYANDAPPLE`(Apple 제휴 아바타)만 확인돼 **글로벌 데이터에는 반영하지 않음**.
  - **붕괴: 스타레일 4.8(12-23 개막)**: **신규 공개 리딤코드 없음**. 4.8 방송 코드 3종은 12-14 만료(이미 `EXPIRED`), 12-22 만료 2종은 095-A(#157) 범위. Chzzk 드롭스는 시청자별 지급 코드라 공개 코드로 반영하지 않음.
- **② 2차 검색 유입 후보 2종(초안)**
  1. **원신 퓨어 레진 회복·소진 계산기** — `/genshin/resin-calculator/` (허브 `genshin`, 기존 앵커 `#tab-guide`)
  2. **붕괴: 스타레일 개척력·예비 개척력 계산기** — `/starrail/trailblaze-power-calculator/` (허브 `starrail`, 기존 앵커 `#tab-guide`)
  - 둘 다 허브 안에 **이미 계산기 JS·수치가 있는 도구**(원신 `calcResin()`, 스타레일 `calcPlate()`)라 새 수치를 만들지 않고 독립 URL 랜딩·FAQ·구조화 데이터만 준비하면 됩니다. 수치는 공식 문서(HoYoverse Help Center·HoYoWiki·공식 버전 안내)로 대조하고 확인일을 붙였습니다.

## 1. 잔여 쿠폰 출처·최신성 정리 (확인일 2026-12-23 KST)

### 1.1 판정 표

| 대상 | 확인한 공식 출처(12-23) | 결과 | 조치 |
|---|---|---|---|
| **포켓몬 챔피언스 `10M1NTRNR`** | `champions.pokemon.com/en-us/news/`(12-23 목록, 해당 공지 없음) · `pokemonchampions.jp/ja/news/`(12-23 목록에 없음) · `champions-news.pokemon-home.com` 9월 공지 글 817~824 직접 열람(코드 공지 없음) · `pokemonkorea.co.kr/pokemon_champions`(소식 목록 6월 이후 갱신 없음) | **공식 웹 출처 미확인.** Blinkit(인도) 제휴 포장에 인쇄된 코드로 알려짐(Serebii·PokéBase·GameRant·Pokébip·BisaBoard·Nintendo Life 등 다수 매체·추적기 일치) | `s: official → reported`, `src: https://www.serebii.net/pokemonchampions/serialcode.shtml`, note에 “공식 웹 출처 미확인 → 제보로 분류 · 12-23 확인” 기록. 만료 12-31(일부 12-30 표기)·퀵 쿠폰 100장·`expireDate` 유지 |
| **명조 4.0(12-22 개막)** | 공식 4.0 패치노트 `wutheringwaves.kurogames.com/en/main/news/detail/6037`(12-21) · 점검 안내 `…/detail/5930`(12-14) · 공식 한국 뉴스 목록(12-23): 리딤코드 공지는 점검 보상·특별 우편뿐 | **글로벌 신규 공식 코드 없음.** 상시 `WUTHERINGGIFT` 유지. 4.0 프리뷰 코드 3종(`NEWFEDERATION`·`CHAPTEROFTHEYEAR`·`MECHREADY`)은 12-14 만료(이미 `EXPIRED`) | 공용 데이터 변경 없음. 중국 서버 한정 `ABBYANDAPPLE`은 아래 1.3 참고 |
| **붕괴: 스타레일 4.8(12-23 개막)** | 공식 4.8 업데이트 안내 `hsr.hoyoverse.com/ko-kr/news/168353`(12-23) · 공식 사이트 뉴스 목록(12-23) | **신규 공개 공식 코드 없음.** 점검·문제 수정 보상 성옥 300+300은 우편 지급(코드 아님). 4.8 방송 코드 3종은 12-14 만료(이미 `EXPIRED`). `7B4VU9SSYEVT`·`AEONAHA`는 12-22 만료 분류이며 095-A(#157)에서 처리 | 공용 데이터 변경 없음. Chzzk 드롭스(12-23 10:00~)는 시청자별 지급 코드라 공개 목록에 넣지 않음 |

### 1.2 `pokemon:10M1NTRNR` — 왜 `reported`로 내렸나

- 코드가 **실제로 배포된 사실**은 여러 매체·추적기가 일치합니다: Blinkit(인도 배달 서비스) 포장에 인쇄된 공용 코드, 2026-09-09~12-31, 퀵 쿠폰 100장(Serebii·PokéBase·GameRant·Pokébip·BisaBoard·Nintendo Life·OP.GG).
- 그러나 **공식 도메인 웹페이지에서 코드 원문을 확인하지 못했습니다**. 공식 사이트 소식 목록(영문·일문·한국)과 포켓몬 챔피언스 공식 웹 공지 목록(`champions-news.pokemon-home.com` 9월 글 817~824 직접 열람)에 해당 코드 공지가 없습니다. 공식 지원 페이지(`app-pcs.pokemon-support.com`)는 이상한 소포 입력 경로만 설명합니다.
- 094-A 감사 규칙(`official`이면 공식 도메인 URL과 note의 ‘공식’ 표기가 함께 있어야 함)과 096-A 지시(“공식 출처 미확인 시 분류 기준에 맞게 조정, 억지 단정 금지”)에 따라 **`s: reported`(미검증)** 로 두고, 출처는 날짜·배포처 설명이 있는 Serebii 시리얼 코드 페이지로 바꿨습니다.
- 따라 발생하는 **후속 정합화(범위 밖)**: `site/extra/codes/index.html`의 JSON-LD FAQ(2026-12-21 16:00 스냅샷)가 “공식 확인 코드” 목록에 `포켓몬 챔피언스 10M1NTRNR(12월 31일까지)`를 적고 있습니다. 데이터와 어긋나므로 쿠폰 페이지 담당(096-B·뮤즈)이 문구를 갱신해야 합니다. 이 PR은 담당 파일 제한 때문에 그 파일을 고치지 않았습니다.

### 1.3 명조 4.0 직후 — 신규 공식 코드와 해외(중국) 서버 한정 코드

- 글로벌 서버: 4.0 패치노트·점검 안내·공식 뉴스 어디에도 새 리딤코드가 없습니다. 상시 `WUTHERINGGIFT` 1종과 4.0 방송 만료 코드 3종뿐입니다.
- **중국 서버 한정** `ABBYANDAPPLE`(《명조》×iPhone 18 Pro 제휴 아바타 「사과의 순간」): 공식 중국 계정(Bilibili `space.bilibili.com/1955897084`, 12-22) 게시, 2026-12-22 04:00~2027-02-02 04:00(UTC+8, 공지에 시간대 표기 없음), **중국 서버 전용**.
- NEXA의 명조 데이터는 글로벌 서버 기준이고 서버 필드가 없습니다. 이 코드를 `ACTIVE`에 넣으면 글로벌 이용자에게 ‘공식 확인’으로 잘못 보이므로 **반영하지 않았습니다.** 서버 한정 코드는 별도 `server` 필드와 화면 설계가 생길 때 다룹니다.

### 1.4 붕괴: 스타레일 4.8 직후 — 신규 공개 코드 없음

- 4.8 업데이트 안내(12-23)는 점검·문제 수정 우편 보상만 안내합니다. 4.8 특별 방송 코드 3종(`HT4DV8SBYFTB`·`7SLDDQTSZESF`·`4A5DU8BBHXT3`)은 12-14 00:59 KST 만료로 이미 `EXPIRED`에 있습니다.
- 12-22 만료 분류된 `7B4VU9SSYEVT`·`AEONAHA`는 095-A(#157)에서 만료로 옮깁니다(이 PR과 파일이 겹치지 않게 손대지 않음).
- 치지직 드롭스(4.8 버전, 12-23 10:00~2027-01-19)는 시청 시간에 따라 개인에게 리딤코드를 주는 방식이라 공용 코드가 아닙니다.

### 1.5 기계 판독용 쿠폰 확인 데이터

<!-- 096A-DATA:coupon-check -->
```json
{
  "checked_at": "2026-12-23",
  "pokemon_10M1NTRNR": {
    "code": "10M1NTRNR",
    "before": {"s": "official", "src": "https://pokebase.app/pokemon-champions/mystery-codes"},
    "after": {"s": "reported", "src": "https://www.serebii.net/pokemonchampions/serialcode.shtml", "expireDate": "2026-12-31"},
    "official_web_source_found": false,
    "checked_official_urls": [
      "https://champions.pokemon.com/en-us/news/",
      "https://www.pokemonchampions.jp/ja/news/",
      "https://champions-news.pokemon-home.com/ja/page/817.html",
      "https://champions-news.pokemon-home.com/ja/page/824.html",
      "https://www.pokemonkorea.co.kr/pokemon_champions",
      "https://app-pcs.pokemon-support.com/hc/ko/articles/56481716780569"
    ],
    "trackers": [
      "https://www.serebii.net/pokemonchampions/serialcode.shtml",
      "https://pokebase.app/pokemon-champions/mystery-codes",
      "https://gamerant.com/pokemon-champions-mystery-gift-code-quick-coupon/",
      "https://www.pokebip.com/news/7536/pokemon-champions-distribution-de-coupons-de-vitesse"
    ]
  },
  "wuwa_4_0": {
    "opened": "2026-12-22",
    "new_global_official_codes": [],
    "global_standing_code": "WUTHERINGGIFT",
    "expired_preview_codes": ["NEWFEDERATION", "CHAPTEROFTHEYEAR", "MECHREADY"],
    "excluded_server_limited_codes": [
      {"code": "ABBYANDAPPLE", "server": "china", "valid": "2026-12-22 04:00 ~ 2027-02-02 04:00 (UTC+8)", "reward": "Apple 제휴 한정 아바타(사과의 순간)", "source": "https://space.bilibili.com/1955897084"}
    ],
    "official_urls": [
      "https://wutheringwaves.kurogames.com/en/main/news/detail/6037",
      "https://wutheringwaves.kurogames.com/en/main/news/detail/5930",
      "https://wutheringwaves.kurogames.com/kr/main/news"
    ]
  },
  "starrail_4_8": {
    "opened": "2026-12-23",
    "new_public_official_codes": [],
    "expired_livestream_codes": ["HT4DV8SBYFTB", "7SLDDQTSZESF", "4A5DU8BBHXT3"],
    "mail_compensation": {"stellar_jade": 600, "note": "점검 300 + 문제 수정 300, 코드 아님"},
    "per_user_drops_event": {"platform": "chzzk", "period": "2026-12-23 10:00 ~ 2027-01-19 23:59 KST", "note": "시청 시간별 개인 지급 코드 — 공용 코드 아님"},
    "official_urls": [
      "https://hsr.hoyoverse.com/ko-kr/news/168353",
      "https://hsr.hoyoverse.com/ko-kr/news"
    ]
  }
}
```

## 2. 2차 검색 유입 독립 페이지 후보 2종 (초안)

### 2.1 선정 요약

091-B에서 1차 후보 3종(TFT 아이템 조합 · 원신 원소 반응 · 포켓몬 타입 상성)을 이미 `draft`로 잡았습니다. 그다음 차례로 핵심 5게임(원신·명조·붕괴 스타레일·TFT·포켓몬) 중 **검색 의도가 뚜렷하고 허브에 이미 계산기·수치가 있어 SSOT로 옮기기 쉬운 2종**을 골랐습니다.

| # | 후보 | 독립 URL(예정) | 허브 · 앵커 | 검색 의도(예) | 원본 데이터 현재 위치 | 공식 출처(확인일) |
|---|---|---|---|---|---|---|
| 1 | 원신 퓨어 레진 회복·소진 계산기 | `/genshin/resin-calculator/` | `genshin` · `#tab-guide`(존재) | 원신 레진 계산기 · 레진 회복 시간 · 레진 하루 | `site/extra/genshin/index.html` `calcResin()` · `ROUTINE` · `#resin-cap`/`#resin-now` | HoYoverse Help Center · 원신 4.7 업데이트 안내 · HoYoWiki 2970 (2026-12-23) |
| 2 | 붕괴: 스타레일 개척력·예비 개척력 계산기 | `/starrail/trailblaze-power-calculator/` | `starrail` · `#tab-guide`(존재) | 스타레일 개척력 계산기 · 개척력 회복 시간 · 예비 개척력 | `site/extra/starrail/index.html` `calcPlate()` · `CAP=300, MIN_PER=6` · `ROUTINE` | HoYoWiki 179·1409 · HSR 1.3·3.0 업데이트 안내 (2026-12-23) |

- **수요 근거의 한계**: 키워드 도구·서치콘솔 검색량을 연결하지 못해 월간 검색량 수치는 **미확인**입니다. “스태미나/레진 회복 시간·계산기”는 게임별로 상시 소비되는 대표 정보성 검색 유형이라는 정성 판단만 문서에 둡니다.
- **앵커**: 두 허브 모두 전용 `#tab-routine` 앵커가 없습니다(원신·스타레일 루틴은 `#tab-guide` 안에 있음). `tool-pages.json`의 `anchor`는 허브 HTML에 실제 `id`가 있어야 빌드가 통과하므로 **기존 `#tab-guide`** 를 적었습니다. 전용 앵커(`#tab-routine`)를 허브 담당이 추가하면 그때 바꾸는 편이 UX상 낫습니다.
- **로컬 저장 키 호환**: 원신 계산기는 기존 `gi_resin`·`gi_cap`·`gi_routine` 키를, 스타레일 계산기·루틴은 기존 `sr_plate`·`sr_routine` 키를 그대로 씁니다. 독립 페이지도 같은 키만 읽고 `nexa:*:v1` 키 규칙은 바꾸지 않습니다.

### 2.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 096A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "genshin-resin-calculator",
    "hub": "genshin",
    "slug": "resin-calculator",
    "anchor": "#tab-guide",
    "status": "draft",
    "lang": "ko",
    "title": {"ko": "원신 퓨어 레진 계산기 — 회복 시간·가득 차는 시각"},
    "description": {"ko": "원신 퓨어 레진 보유량을 넣으면 가득 차는 시각과 남은 시간, 비경·필드 보스·주간 보스 횟수를 계산합니다. 상한 200, 8분에 1 회복, 하루 180."},
    "lede": {"ko": "지금 보유한 퓨어 레진을 넣으면 200(4.7 이전 160)까지 남은 시간과 가득 차는 한국 시간을 보여줍니다. 8분에 1씩 회복해 하루 180, 0에서 200까지 26시간 40분입니다. 비경·지맥의 꽃 20, 필드 보스 40, 주간 보스는 주 3회 30(4회째부터 60)을 씁니다."},
    "keywords": ["원신", "퓨어 레진", "레진 계산기", "레진 회복 시간", "레진 상한"],
    "aliases": ["원신 레진 계산기", "원신 퓨어 레진 회복", "레진 타이머"],
    "updated": "2026-12-23",
    "cat": "tool"
  },
  {
    "id": "starrail-trailblaze-power-calculator",
    "hub": "starrail",
    "slug": "trailblaze-power-calculator",
    "anchor": "#tab-guide",
    "status": "draft",
    "lang": "ko",
    "title": {"ko": "붕괴: 스타레일 개척력 계산기 — 회복 시간·예비 개척력"},
    "description": {"ko": "붕괴: 스타레일 개척력 보유량을 넣으면 상한 300까지 남은 시간과 가득 차는 시점을 계산합니다. 6분에 1 회복, 하루 240, 예비 개척력은 18분에 1입니다."},
    "lede": {"ko": "지금 보유한 개척력을 넣으면 상한 300까지 남은 시간과 필요한 개척력을 보여줍니다. 6분에 1씩 회복해 하루 240, 0에서 300까지 30시간입니다. 상한을 넘으면 예비 개척력이 18분에 1씩(최대 2,400) 쌓이고 한 번에 300까지 꺼낼 수 있습니다."},
    "keywords": ["붕괴 스타레일", "개척력", "개척력 계산기", "예비 개척력", "개척력 회복 시간"],
    "aliases": ["스타레일 개척력 계산기", "스타레일 행동력", "개척력 타이머"],
    "updated": "2026-12-23",
    "cat": "tool"
  }
]
```

### 2.3 확장 SSOT 스키마 제안 (`data/game-data/<slug>/`, 공통 로더 확장 필요)

현재 `scripts/game_data.py`는 `meta`·`characters`·`attributes`(필수)와 `bosses`·`missions`·`facts`(선택)만 허용합니다. 아래 후보 데이터를 `data/game-data/`로 옮기려면 **선택 섹션 2개(`stamina`, `routine`)를 로더·검사기에 추가**해야 하므로(공통 파일 — 뮤즈/빌더 담당) 이번 PR에는 JSON을 `data/game-data/`에 넣지 않고 **이 문서의 초안**으로 둡니다. 허브의 기존 인라인 값과 이중 관리하지 않도록, 페이지를 실제로 열 때는 허브 인라인 JS를 SSOT JSON으로 먼저 옮기는 순서가 맞습니다.

공통 형태(제안):

```json
{
  "meta.json": {
    "schema": 1,
    "slug": "genshin",
    "name": {"ko": "원신", "en": "Genshin Impact"},
    "checked_at": "2026-12-23",
    "sections": ["stamina", "routine"],
    "hub": {"path": "/genshin/", "inline_guard": ["ROUTINE"]},
    "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"]
  },
  "stamina.json": {
    "checked_at": "2026-12-23",
    "cap": 200,
    "cap_legacy": 160,
    "minutes_per_point": 8,
    "daily_regen": 180,
    "full_from_zero_minutes": 1600,
    "hard_cap": 2000,
    "refill_item": {"fragile_or_transient": 60, "primogem_costs": [50, 100, 100, 150, 200, 200], "primogem_daily_max": 6},
    "costs": {"domain": 20, "ley_line": 20, "field_boss": 40, "weekly_boss_first3": 30, "weekly_boss_after": 60, "condensed_craft": 40, "condensed_cap": 5}
  },
  "routine.json": {
    "checked_at": "2026-12-23",
    "groups": [
      {"group": "일일", "keys": ["d-comm", "d-resin", "d-spend", "d-event"]},
      {"group": "주간", "keys": ["w-boss", "w-rep", "w-pot", "w-bp", "w-artifact"]},
      {"group": "월간", "keys": ["m-abyss", "m-theater"]}
    ]
  }
}
```

### 2.4 후보 1 — 원신 퓨어 레진 회복·소진 계산기

**원본 데이터(기계 판독용)**

<!-- 096A-DATA:genshin-resin-calculator -->
```json
{
  "id": "genshin-resin-calculator",
  "hub": "genshin",
  "slug": "resin-calculator",
  "checked_at": "2026-12-23",
  "facts": {
    "cap": {"value": 200, "official": true, "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management", "https://genshin.hoyoverse.com/en/news/detail/123975"], "note": "4.7(2024-06-05) 공지에서 160→200 상향"},
    "cap_legacy": {"value": 160, "official": true, "sources": ["https://genshin.hoyoverse.com/en/news/detail/123975"]},
    "minutes_per_point": {"value": 8, "official": true, "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"]},
    "daily_regen": {"value": 180, "official": false, "basis": "8분×1440분÷8=180(계산값). Help Center는 회복 속도·상한만 명시", "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"]},
    "full_from_zero_minutes": {"value": 1600, "official": false, "basis": "200×8분=1,600분(26시간 40분, 계산값)"},
    "hard_cap": {"value": 2000, "official": false, "basis": "HoYoWiki·커뮤니티 표기 — 공식 1차 문서 미확보"},
    "costs": {
      "domain": {"value": 20, "official": true, "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"]},
      "ley_line": {"value": 20, "official": true, "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"]},
      "field_boss": {"value": 40, "official": false, "basis": "HoYoWiki 2970에는 비경·주간·지맥만 적혀 있어 필드 보스 40은 커뮤니티 공략 기준"},
      "weekly_boss_first3": {"value": 30, "official": true, "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr", "https://genshin.hoyoverse.com/ko/news/detail/103907"]},
      "weekly_boss_after": {"value": 60, "official": true, "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"]},
      "condensed_craft": {"value": 40, "official": false, "basis": "게임 내 농축 레진 제작 40 — 공식 1차 문서 미확보"},
      "condensed_cap": {"value": 5, "official": false, "basis": "커뮤니티·HoYoWiki 표기"}
    },
    "refill_item": {"value": 60, "official": true, "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"]},
    "primogem_costs": {"value": [50, 100, 100, 150, 200, 200], "official": true, "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"]}
  },
  "rules": {
    "formula": "need = cap - now; minutes = need * 8; hours = floor(minutes/60); mins = minutes % 60",
    "full_at": "now + minutes (KST)",
    "examples": [
      {"now": 0, "cap": 200, "need": 200, "minutes": 1600, "label": "26시간 40분", "domain_runs": 10, "field_boss_runs": 5, "weekly_boss_runs": 6},
      {"now": 150, "cap": 200, "need": 50, "minutes": 400, "label": "6시간 40분", "domain_runs": 2, "field_boss_runs": 1, "weekly_boss_runs": 1},
      {"now": 200, "cap": 200, "need": 0, "minutes": 0, "label": "가득", "note": "이 상태로 두면 회복이 멈춤"}
    ],
    "legacy_cap": 160
  },
  "source_notes": [
    "HoYoWiki 2970 본문에 '퓨어 레진×160 이상으로 회복되지 않음'이라는 구버전 문구가 남아 있습니다. 상한은 4.7 업데이트 안내·Help Center의 200을 사용합니다.",
    "원신 일일 의뢰 4개·원석 60 보상은 공식 1차 문서 URL을 확보하지 못해 FAQ에서 제외했습니다."
  ],
  "hub_anchor": "tab-guide",
  "hub_elements": ["resin-cap", "resin-now", "resin-out"],
  "local_storage_keys": ["gi_resin", "gi_cap", "gi_routine"]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 096A-FAQ:genshin-resin-calculator -->
```json
[
  {
    "q": "원신 퓨어 레진 상한과 회복 속도는?",
    "a": "상한은 200이고 8분에 1씩 회복합니다. 4.7 업데이트 이전에는 상한이 160이었습니다.",
    "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management", "https://genshin.hoyoverse.com/en/news/detail/123975"],
    "checked": "2026-12-23"
  },
  {
    "q": "레진 0에서 200까지 채우는 데 얼마나 걸리나요?",
    "a": "8분에 1씩 회복하므로 200까지 1,600분, 26시간 40분이 걸립니다.",
    "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"],
    "checked": "2026-12-23"
  },
  {
    "q": "레진을 쓰는 콘텐츠별 소모량은?",
    "a": "비경과 지맥의 꽃은 20, 주간 도전은 주 3회까지 30이고 4회째부터 60입니다.",
    "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr", "https://genshin.hoyoverse.com/ko/news/detail/103907"],
    "checked": "2026-12-23"
  },
  {
    "q": "약한 레진·단기 레진으로는 얼마나 회복하나요?",
    "a": "약한 레진이나 단기 레진 1개를 쓰면 퓨어 레진이 60 회복됩니다.",
    "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management", "https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"],
    "checked": "2026-12-23"
  },
  {
    "q": "원석으로 레진을 보충하면 얼마나 드나요?",
    "a": "보충 1회에 60씩 하루 6회까지 보충할 수 있고, 원석은 순서대로 50·100·100·150·200·200이 듭니다.",
    "sources": ["https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr"],
    "checked": "2026-12-23"
  },
  {
    "q": "레진이 가득 찬 상태로 두면 어떻게 되나요?",
    "a": "퓨어 레진이 상한 200에 닿으면 자연 회복이 멈춥니다. 상한 아래로 내려간 순간부터 다시 8분에 1씩 회복합니다.",
    "sources": ["https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management"],
    "checked": "2026-12-23"
  }
]
```

**미검증·보류(후보 1)**

- `daily_regen 180`·`full_from_zero_minutes 1600`은 공식 문서의 비율(8분에 1, 상한 200)에서 계산한 값입니다(계산 예시로 표기, 공식 문장 인용 아님).
- 필드 보스 40·농축 레진 제작 40·농축 상한 5·최대 보유 2,000은 공식 1차 문서 URL을 확보하지 못해 `official: false`로 표시했습니다. 페이지 공개 전에 공식 문서로 재확인하거나 문구에서 빼야 합니다.
- 일일 의뢰 4개·원석 60 보상은 공식 1차 문서가 없어 FAQ에서 제외했습니다.
- HoYoWiki 2970의 160 표기는 구버전 문구입니다(위 `source_notes` 참고).

### 2.5 후보 2 — 붕괴: 스타레일 개척력·예비 개척력 계산기

**원본 데이터(기계 판독용)**

<!-- 096A-DATA:starrail-trailblaze-power-calculator -->
```json
{
  "id": "starrail-trailblaze-power-calculator",
  "hub": "starrail",
  "slug": "trailblaze-power-calculator",
  "checked_at": "2026-12-23",
  "facts": {
    "cap": {"value": 300, "official": true, "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr", "https://hsr.hoyoverse.com/en-us/news/127987"], "note": "3.0 업데이트(2025-01-15)에서 240→300"},
    "minutes_per_point": {"value": 6, "official": true, "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr"]},
    "daily_regen": {"value": 240, "official": false, "basis": "6분×1440분÷6=240(계산값)", "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr"]},
    "full_from_zero_minutes": {"value": 1800, "official": false, "basis": "300×6분=1,800분(30시간, 계산값)"},
    "reserve_minutes_per_point": {"value": 18, "official": true, "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr", "https://hsr.hoyoverse.com/en-us/news/112854"]},
    "reserve_cap": {"value": 2400, "official": true, "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr", "https://hsr.hoyoverse.com/en-us/news/112854"]},
    "reserve_withdraw_max": {"value": 300, "official": true, "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr"]},
    "refill_item": {"value": 60, "official": false, "basis": "연료 1개 60 — 공식 1차 문서 미확보(커뮤니티 공략 일치)"},
    "primogem_costs": {"value": [50, 75, 75, 100, 100, 150, 150, 200], "official": false, "basis": "성옥 보충 8회 단가 — 커뮤니티 공략 기준, 공식 1차 문서 미확보"},
    "costs": {
      "cavern_relic": {"value": 40, "official": false, "basis": "커뮤니티 공략 기준(허브 계산기 출력에도 사용)"},
      "planar_ornament": {"value": 40, "official": false, "basis": "커뮤니티 공략 기준"},
      "echo_of_war_weekly": {"value": 30, "official": false, "basis": "주 3회 제한은 HoYoWiki 583에 공식 확인, 1회 30 소모는 커뮤니티 공략 기준"}
    }
  },
  "rules": {
    "formula": "need = cap - now; minutes = need * 6; hours = floor(minutes/60); mins = minutes % 60",
    "reserve_note": "개척력이 상한 이상이면 예비 개척력이 18분에 1씩 최대 2,400까지 쌓이고, 한 번에 300까지 개척력으로 꺼낼 수 있음",
    "examples": [
      {"now": 0, "cap": 300, "need": 300, "minutes": 1800, "label": "30시간 0분", "relic_runs": 7, "echo_runs": 10},
      {"now": 180, "cap": 300, "need": 120, "minutes": 720, "label": "12시간 0분", "relic_runs": 3, "echo_runs": 4},
      {"now": 300, "cap": 300, "need": 0, "minutes": 0, "label": "가득", "note": "남는 회복분은 예비 개척력으로만 쌓임"}
    ]
  },
  "source_notes": [
    "1.3 공지(2023-08-30) 당시 예비 개척력 1회 추출 상한은 240이었고, 현재 HoYoWiki 1409는 300으로 적고 있습니다. 최신 값 300을 사용하고 확인일을 붙입니다.",
    "연료·성옥 보충 단가와 유물 40·주간 보스 30 소모는 공식 1차 문서를 확보하지 못해 official:false로 표시했습니다."
  ],
  "hub_anchor": "tab-guide",
  "hub_elements": ["plate-now", "plate-out"],
  "local_storage_keys": ["sr_plate", "sr_routine"]
}
```

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 096A-FAQ:starrail-trailblaze-power-calculator -->
```json
[
  {
    "q": "붕괴: 스타레일 개척력 상한과 회복 속도는?",
    "a": "상한은 300이고 6분에 1씩 회복해 0에서 가득까지 30시간, 하루 240이 회복됩니다. 3.0 업데이트에서 상한이 240에서 300으로 올랐습니다.",
    "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr", "https://hsr.hoyoverse.com/en-us/news/127987"],
    "checked": "2026-12-23"
  },
  {
    "q": "예비 개척력은 어떻게 쌓이나요?",
    "a": "개척력이 상한 300에 닿거나 넘으면 자연 회복이 멈추고 대신 예비 개척력이 18분에 1씩 최대 2,400까지 쌓입니다.",
    "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr", "https://hsr.hoyoverse.com/en-us/news/112854"],
    "checked": "2026-12-23"
  },
  {
    "q": "예비 개척력은 한 번에 얼마나 꺼낼 수 있나요?",
    "a": "예비 개척력은 같은 양의 개척력으로 바꿀 수 있고 한 번에 최대 300까지 꺼낼 수 있습니다.",
    "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr"],
    "checked": "2026-12-23"
  },
  {
    "q": "개척력이 가득 찬 상태로 두면 손해인가요?",
    "a": "네. 상한 300을 넘긴 회복분은 18분에 1씩(보통 6분에 1의 3분의 1 속도) 예비 개척력으로만 쌓이므로, 하루 한 번은 300 아래로 내려 두는 편이 좋습니다.",
    "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/1409?lang=ko-kr", "https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr"],
    "checked": "2026-12-23"
  },
  {
    "q": "주간 보스 보상은 몇 번까지 받을 수 있나요?",
    "a": "전쟁의 여운 보상은 다른 전쟁의 여운을 합쳐 매주 최대 3회이고 매주 월요일 04:00(서버 시간)에 갱신됩니다.",
    "sources": ["https://wiki.hoyolab.com/pc/hsr/entry/583?lang=ko-kr"],
    "checked": "2026-12-23"
  }
]
```

**미검증·보류(후보 2)**

- `daily_regen 240`·`full_from_zero_minutes 1800`은 공식 문서의 비율(6분에 1, 상한 300)에서 계산한 값입니다.
- 연료 60·성옥 보충 단가(50~200, 하루 8회)·유물 40·주간 보스 30 소모는 공식 1차 문서 URL을 확보하지 못해 `official: false`로 두었습니다. 허브 계산기(`calcPlate()`)는 유물 40·전쟁의 여운 30을 출력에 쓰고 있어, 페이지 공개 전 공식 문서 대조가 필요합니다.
- 예비 개척력 1회 추출 상한: 1.3 공지 240 → HoYoWiki 1409 300(최신). 공식 게임 내 문구로 재확인하면 더 좋습니다.

### 2.6 독립 페이지가 생겼을 때의 SEO·동선 설계 메모(공통 담당용)

1. `tool-pages.json`에 위 선언을 `status: draft`로 먼저 넣고, 본문 렌더러(계산기 정적 표·예시·FAQ) 인터페이스가 생기면 `published`로 올립니다(091-B 3장 `content.renderer` 제안과 같은 방식).
2. 초기 HTML에 **계산 공식·예시·FAQ·확인일**을 정적으로 싣고, 화면 계산은 기존 허브 JS와 같은 식(허브 JS 재사용)을 씁니다. 데이터를 복사하지 않고 원본에서 빌드 시 생성합니다.
3. 구조화 데이터: `WebApplication`(dateModified=2026-12-23) + `BreadcrumbList` + `FAQPage`(화면 FAQ와 같은 문장).
4. 허브 `#tab-guide`로 가는 CTA와 허브 내부링크 자동 주입(빌더 기존 동작)을 그대로 쓰고, 같은 게임의 기존 `/genshin/elemental-reactions/`·`/starrail/redeem-codes/` 같은 후보와 관련 링크로 잇습니다.
5. 갱신: 패치로 상한·소모량이 바뀌면 `checked_at`과 본문 확인일을 함께 갱신합니다. 확인일이 7일을 넘으면 “확인 필요” 표시 규칙(쿠폰 페이지와 같은 기준)을 적용할 수 있습니다.

## 3. 미검증·범위 밖 항목

- **공식 로그인 전용 공지**: 게임 내 공지·로그인 후 열리는 공식 게시물은 열람하지 못했습니다(포켓몬 챔피언스 게임 내 소식, 호요버스 로그인 페이지 등).
- **해외(중국) 서버 한정 코드**: 명조 `ABBYANDAPPLE`은 중국 서버 전용이라 글로벌 데이터에 넣지 않았습니다. 서버 필드·화면 설계 전에는 넣지 않습니다.
- **실제 계정 교환 테스트**: 쿠폰 코드는 실제 계정으로 교환해 보지 않았습니다(공식 공지·추적기 대조만).
- **096-B 통합 후 화면 렌더링**: 페이지·선언을 이 PR에 넣지 않았으므로(초안만) 통합 후 실제 화면·스크린샷·모바일 폭 검증은 미시행입니다.
- **검색량 수치**: 키워드 도구·서치콘솔 연결 전이라 후보 2종의 월간 검색량은 미확인(정성 판단).
- **공식 1차 문서 미확보 수치**: 위 각 후보의 `official: false` 항목(원신 필드 보스 40·농축 40·상한 5·최대 보유 2,000, 스타레일 연료·성옥 단가·유물 40·주간 보스 30·1회 추출 상한 변동).
- **기존 쿠폰 페이지 FAQ 문구**: `/codes/` JSON-LD FAQ의 `10M1NTRNR` 공식 확인 표기는 데이터 변경 후 갱신이 필요합니다(범위 밖 — 1.2 참고).
- **095-A(#157)와의 관계**: 095-A가 수정한 17건(원신 9·명조 1·스타레일 7)은 이 PR에서 건드리지 않았습니다. 이 PR의 공용 데이터 변경은 `10M1NTRNR` 1줄뿐입니다.
