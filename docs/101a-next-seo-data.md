# 101-A 6차 검색 유입 데이터·FAQ 초안 (원신 기원 · 스타레일 워프 천장 계산기) + 스타레일 코드 STARRAILZZZERO 반영

> 업무 101-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `c37a9fcb9b8273a4164b46a21e22f3dbca5a05e1` (`c37a9fc`) → 작업 브랜치 `feat/101a-coupon-starrail-pity-seo6`
> 담당 파일: 이 문서 · `tests/101a/` · `site/static/js/nexa-shared-data.js`(스타레일 코드 1줄) · `site/extra/starrail/index.html` · `site/extra/codes/index.html` · `site/extra/arc-raiders/index.html`(`decoding="async"` 4곳) · `tests/verify_codes_b19.py`(변경 없음) · `tests/095a/` · `tests/096a/` · `tests/099a/`(기대치 갱신)
> `data/tool-pages.json` · `scripts/*` · `site/static/{js,css}/tool-pages.*` · `site/static/css/nexa-home-dark.css` · `site/static/img/games/*` · `data/image-registry.json` · `site/extra/{maplestory,silver-palace,sts2}/*` · `HANDOFF.md` · `CHANGELOG.md` · `BUGS.md` · `dist/**` · `.github/workflows/*` · `main`은 건드리지 않았습니다. 아래 페이지 선언은 **초안(draft)**이며 `data/tool-pages.json`에는 넣지 않았습니다.

## 0. 요약

- **① 작업 1 — 스타레일 신규 공식 코드 `STARRAILZZZERO` 반영 + `verify_images` 경고 0**
  - 099-A가 확인한 HoYoLAB 게시물 `47913275`(12-23)의 실제 코드 문자열은 **`STARRAILZZZERO`(Z 3개)** 입니다. 099-A 문서·브리프의 `STARRAILZZERO`(Z 2개)는 오타이며, 공식 게시물 원문(“Redemption Code: STARRAILZZZERO”)과 공식 교환 링크(`hsr.hoyoverse.com/gift?code=STARRAILZZZERO`), GachaFeed·Game8·Prydwen·dogdrip 표기가 모두 Z 3개입니다. 팀 확인 후 3-Z 코드로 반영했고, 099-A 문서는 소급 수정하지 않았습니다.
  - `site/static/js/nexa-shared-data.js` · `site/extra/starrail/index.html` · `site/extra/codes/index.html` 3곳에 `s: official`, `src: https://www.hoyolab.com/article/47913275`, `ends: ""`(공식 만료일 미표기), 보상 “여행 가이드 ×3 · ≪복슬복슬호≫ 다기능 응원봉 ×2”(추적기 표기, 공식 게시물엔 보상 문구 없음)로 동기화했습니다.
  - `site/extra/arc-raiders/index.html`의 `<img>` 4곳에 `decoding="async"`를 추가해 `verify_images.py` **오류 0 · 경고 0**을 달성했습니다(`#arc-data` JSON·탭·DOM 구조 무변경).
  - `sts2` 허브 `v0.115.0` 수치 2건은 100-A 테스트 호환을 위해 수정하지 않았습니다.
- **② 작업 2 — 6차 독립 SEO 도구 2종 초안**
  1. **원신 기원(천장) 확률·원석 계산기** — `/genshin/pity-calculator/` (허브 `genshin` · 앵커 `#tab-guide`). 5★ 0.600%·90천장·종합 1.600%, 4★ 5.100%·13.000%·10천장, 50:50, **별빛 포착**(기본 0.018%·종합 55.000%·3회 연속 손실 후 확정)은 `official: true`. 소프트 천장(74회 추정·회차당 +6%p)과 기본 확률만 쓴 단순 모델은 `official: false`입니다.
  2. **붕괴: 스타레일 워프(천장) 확률·성옥 계산기** — `/starrail/warp-calculator/` (허브 `starrail` · 앵커 `#tab-guide`). 캐릭터 0.600%·90천장·종합 1.600%·50:50, 광추 0.800%·80천장·종합 1.870%·75:25, 4★ 10천장은 `official: true`. 소프트 천장(캐릭터 74회·광추 66회 추정)은 `official: false`입니다.
  - 두 도구 모두 FAQ 7·8문항, `tool-pages.json` 선언 초안(`status: draft`), 계산 예시(천장·확정·보유 원석/성옥별)와 확률 모델 예시를 포함합니다.
- **③ 검증** — 3장에 정리했습니다.

> **용어 정정**: 브리프의 “포획한 명광”은 중국어 捕获明光의 직역 표기입니다. 한국 공식 명칭은 **「별빛 포착」**(원신 공식 공지 `genshin.hoyoverse.com/ko/news/detail/125274`, 게임 내 기원 상세)입니다. 문서·FAQ는 공식 명칭을 쓰고 괄호로 병기하지 않습니다.

---

## 1. 작업 1 — `STARRAILZZZERO` 반영 기록

### 1.1 코드 정정 근거

| 출처 | 표기 | 확인 |
|---|---|---|
| HoYoLAB 공식 게시물 `47913275` (12-23, "My Recommended Cosmic Tour") | `Redemption Code: STARRAILZZZERO` | 12-24 열람 |
| 공식 교환 링크 | `https://hsr.hoyoverse.com/gift?code=STARRAILZZZERO` | 게시물 본문 링크 |
| GachaFeed 한국어 추적기 (12-24 03:59 UTC 확인) | `STARRAILZZZERO` | 12-24 열람 |
| Game8 · Prydwen · dogdrip · gameskim | `STARRAILZZZERO` | 검색 대조 |

- 보상은 공식 게시물에 적히지 않았습니다. 추적기 표기는 **여행 가이드 ×3 · The Fluffy Multi-Functional Fan Glowstick ×2**이며, 한국어 게임 데이터 이름은 **≪복슬복슬호≫ 다기능 응원봉**입니다.
- 이벤트(댓글 추첨) 마감은 `12/30 22:59 (UTC+8)`이지만 **코드 만료일은 게시물에 없어 `ends: ""`** 로 두었습니다.

### 1.2 기계 판독용 동기화 기록

<!-- 101A-DATA:code-sync -->
```json
{
  "name": "STARRAILZZZERO",
  "typo_in_099a": "STARRAILZZERO",
  "correction_note": "099-A 문서와 브리프의 STARRAILZZERO(Z 2개)는 오타. HoYoLAB 47913275 원문 'Redemption Code: STARRAILZZZERO' 및 공식 교환 링크 hsr.hoyoverse.com/gift?code=STARRAILZZZERO 기준 Z 3개가 실제 코드",
  "official_sources": [
    "https://www.hoyolab.com/article/47913275",
    "https://hsr.hoyoverse.com/gift?code=STARRAILZZZERO"
  ],
  "tracker_cross_check": [
    "https://gachafeed.moe/ko/hsr/codes/",
    "https://game8.co/games/Honkai-Star-Rail/archives/410296",
    "https://www.prydwen.gg/star-rail/codes"
  ],
  "shared_data": {
    "g": "starrail",
    "code": "STARRAILZZZERO",
    "s": "official",
    "ends": "",
    "src": "https://www.hoyolab.com/article/47913275"
  },
  "reward": "여행 가이드 ×3 · ≪복슬복슬호≫ 다기능 응원봉 ×2",
  "reward_note": "공식 게시물에는 보상 문구 없음 — 추적기 표기(영문 The Fluffy Multi-Functional Fan Glowstick ×2). 한국어 아이템명은 게임 데이터 표기 ≪복슬복슬호≫ 다기능 응원봉",
  "event_end": "12/30 22:59 (UTC+8)",
  "code_expiry": "공식 게시물에 만료일 미표기",
  "checked_at": "2026-12-24",
  "files_synced": [
    "site/static/js/nexa-shared-data.js",
    "site/extra/starrail/index.html",
    "site/extra/codes/index.html"
  ],
  "image_warning_fix": {
    "file": "site/extra/arc-raiders/index.html",
    "fix": "<img> 4곳에 decoding=\"async\" 추가",
    "verify_images": "오류 0 · 경고 0"
  }
}
```

### 1.3 `verify_images.py` 경고 4건

`site/extra/arc-raiders/index.html`의 템플릿 문자열 `<img>` 4곳(`part-icon`·`weapon-icon`·`map-img`·`arc-icon`)에 `decoding="async"`를 추가했습니다. 결과는 `[images] 허브 14종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · 오류 0 · 경고 0`입니다.

---

## 2. 6차 검색 유입 후보 2종 (초안)

### 2.1 선정 요약

| # | 후보 | 독립 URL(예정) | 허브 · 앵커(실존) | 검색 의도(예) | 원본 데이터(SSOT) | 공식 출처(확인일 2026-12-24) |
|---|---|---|---|---|---|---|
| 1 | 원신 기원(천장) 확률·원석 계산기 | `/genshin/pity-calculator/` | `genshin` · `#tab-guide` | 원신 천장 계산기 · 원신 원석 계산기 · 원신 별빛 포착 · 원신 50:50 | 이 문서 `101A-DATA:genshin-pity-calculator`(허브에 기원 계산기 JS 없음 — 신규 구현) | 원신 공식 기원 확률 공시 `genshin.hoyoverse.com/ko/news/public` · 별빛 포착 Q&A `/ko/news/detail/125274` · HoYoverse 고객센터 |
| 2 | 붕괴: 스타레일 워프(천장) 확률·성옥 계산기 | `/starrail/warp-calculator/` | `starrail` · `#tab-guide` | 스타레일 천장 계산기 · 스타레일 성옥 계산기 · 스타레일 광추 천장 · 스타레일 반천장 | 이 문서 `101A-DATA:starrail-warp-calculator`(허브에 워프 계산기 JS 없음 — 신규 구현) | 스타레일 공식 워프 확률 공지 `hsr.hoyoverse.com/ko-kr/news/public` · HoYoverse 고객센터 |

- **앵커**: 두 허브 모두 기존 `#tab-guide`가 실존합니다(원신 레진 계산기·스타레일 개척력 계산기와 같은 앵커). 전용 천장 계산기 탭이 생기면 그때 옮기는 편이 좋습니다.
- **기존 도구**: 원신은 `/genshin/resin-calculator/`·`/genshin/elemental-reactions/`, 스타레일은 `/starrail/trailblaze-power-calculator/`가 이미 `published`입니다. 이번 후보는 두 허브의 다음 독립 도구입니다.
- **로컬 저장 키(초안)**: 구현 시 `nexa:*:v1` 규칙을 따라 `nexa:genshin:pity:v1` · `nexa:starrail:warp:v1`을 쓰고, 허브의 기존 키(원신 `gi_resin` 등·스타레일 `sr_plate`·`sr_routine` 등)와 섞지 않습니다.
- **수요 근거의 한계**: 키워드 도구·서치 콘솔 검색량을 연결하지 못해 월간 검색량은 **미확인**입니다. “천장 계산기·원석/성옥 계산기”는 가챠 게임에서 상시 소비되는 대표 계산기 검색 유형이라는 정성 판단만 둡니다.
- **허브 문구 대조**: 원신 허브는 “두 신규 기원은 천장 횟수를 공유하고, 무기 기원은 따로 셉니다.”라고 안내하고, 스타레일 허브는 4.8 개막 · 엘렌 · 아스트라 야오를 표시합니다. 두 계산기 모두 이 규칙을 그대로 씁니다.

### 2.2 `data/tool-pages.json` 선언 초안 (파일 수정 금지 — 반영은 담당자)

<!-- 101A-DATA:tool-pages-declarations -->
```json
[
  {
    "id": "genshin-pity-calculator",
    "hub": "genshin",
    "slug": "pity-calculator",
    "anchor": "#tab-guide",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "원신 기원 천장 확률·원석 계산기 — 90천장·50:50·별빛 포착"
    },
    "description": {
      "ko": "원신 캐릭터 기원 천장까지 남은 횟수와 필요 원석을 계산합니다. 5성 0.6%·90천장, 4성 10천장, 50:50, 별빛 포착(종합 55%) 공식 규칙과 소프트 천장 추정을 구분해 보여줍니다."
    },
    "lede": {
      "ko": "지금까지 기원한 횟수와 확정 여부를 넣으면 5성 천장(90회)까지 남은 횟수와 원석(1회 160개)을 계산합니다. 비확정이면 픽업 최악은 180회·28,800원석입니다. 천장 62회에서 비확정이면 5성까지 28회·4,480원석, 픽업까지는 최대 118회·18,880원석입니다. 별빛 포착은 확률 UP 종합 55.000%지만 최악 횟수를 줄이지 않습니다."
    },
    "keywords": [
      "원신",
      "기원",
      "천장",
      "천장 계산기",
      "원석 계산기",
      "별빛 포착",
      "픽업"
    ],
    "aliases": [
      "원신 가챠 계산기",
      "원신 90천장",
      "원신 픽업 원석",
      "원신 별빛 포착 확률"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  },
  {
    "id": "starrail-warp-calculator",
    "hub": "starrail",
    "slug": "warp-calculator",
    "anchor": "#tab-guide",
    "status": "draft",
    "lang": "ko",
    "title": {
      "ko": "붕괴: 스타레일 워프 천장 확률·성옥 계산기 — 캐릭터 90·광추 80"
    },
    "description": {
      "ko": "붕괴: 스타레일 워프 천장까지 남은 횟수와 필요 성옥을 계산합니다. 캐릭터 0.6%·90천장·50:50, 광추 0.8%·80천장·75:25 공식 규칙과 소프트 천장 추정을 구분해 보여줍니다."
    },
    "lede": {
      "ko": "현재 워프 횟수와 확정 여부로 캐릭터 이벤트 워프(90천장)와 광추 이벤트 워프(80천장)의 남은 횟수와 성옥(1회 160개)을 계산합니다. 캐릭터 비확정 최악은 180회·28,800성옥, 광추 비확정 최악은 160회·25,600성옥입니다. 워프 종류가 다르면 천장 횟수는 따로 셉니다."
    },
    "keywords": [
      "스타레일",
      "붕괴 스타레일",
      "워프",
      "천장",
      "천장 계산기",
      "성옥 계산기",
      "광추 천장"
    ],
    "aliases": [
      "스타레일 가챠 계산기",
      "스타레일 90천장",
      "스타레일 픽업 성옥",
      "스타레일 광추 천장"
    ],
    "updated": "2026-12-24",
    "cat": "tool"
  }
]
```

### 2.3 후보 1 — 원신 기원(천장) 확률·원석 계산기 (`/genshin/pity-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 101A-DATA:genshin-pity-calculator -->
```json
{
  "id": "genshin-pity-calculator",
  "hub": "genshin",
  "slug": "pity-calculator",
  "url": "/genshin/pity-calculator/",
  "anchor": "#tab-guide",
  "checked_at": "2026-12-24",
  "game_version_context": "원신 7.3 (2026-12-16 적용) · 캐릭터 이벤트 기원 「극야의 첫 여명」(아나스타샤 · 다니카, 12-16~1/5) · 무기 이벤트 기원 「신의 주조」 · 7.3 후반 1/5 19:00 니콜 · 바르카 복각",
  "hub_source": "site/extra/genshin/index.html — 기존 앵커 #tab-guide(도구 목록) · 기존 독립 도구 /genshin/resin-calculator/ · /genshin/elemental-reactions/ · 허브 문구 '두 신규 기원은 천장 횟수를 공유하고, 무기 기원은 따로 셉니다.' · 허브에 기원 계산기 JS는 아직 없어 독립 페이지 신설 시 신규 구현(수치는 이 문서 SSOT)",
  "data_meta": {
    "patch_current": "7.3",
    "hard_pity": {
      "character_event": 90,
      "weapon_event": 80,
      "standard": 90,
      "four_star": 10
    },
    "featured_rule": "캐릭터 이벤트: 50.000%(별빛 포착 포함 종합 55.000%) · 실패 시 다음 ★5 확정 · 무기 이벤트: 75.000% · 실패 시 다음 ★5 확정 · 신의 궤도 운명 포인트 최대 1pt",
    "pity_carry_over": "캐릭터 이벤트 기원·캐릭터 이벤트 기원-2는 횟수·확정 상태 공유·이월 · 무기 이벤트·일반 기원은 따로 계산",
    "primogems_per_wish": 160,
    "existing_tool_urls": [
      "/genshin/resin-calculator/",
      "/genshin/elemental-reactions/"
    ],
    "hub_anchor_id": "tab-guide",
    "hub_has_pity_calculator": false
  },
  "facts": {
    "character_event_5star_base_rate_pct": {
      "value": 0.6,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "7.3 캐릭터 이벤트 기원 「극야의 첫 여명」 공시 원문: ★5 캐릭터 기본 획득 확률 0.600%"
    },
    "character_event_5star_consolidated_rate_pct": {
      "value": 1.6,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 총 획득 확률(천장 포함) 1.600%"
    },
    "character_event_5star_hard_pity": {
      "value": 90,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 최대 90회 기원 시 ★5 캐릭터를 반드시 획득"
    },
    "character_event_4star_base_rate_pct": {
      "value": 5.1,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "★4 캐릭터 2.550% + ★4 무기 2.550% = 5.100%"
    },
    "character_event_4star_consolidated_rate_pct": {
      "value": 13.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: ★4 아이템 총 획득 확률(천장 포함) 13.000%"
    },
    "character_event_4star_hard_pity": {
      "value": 10,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 최대 10회 기원 시 ★4 이상의 아이템을 반드시 획득"
    },
    "pity_10_4star_99_4_5star_0_6_pct": {
      "value": {
        "four_star": 99.4,
        "five_star": 0.6
      },
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 기원 10회 천장 발동 시 ★4 아이템 99.400%, ★5 아이템 0.600%"
    },
    "character_event_featured_base_pct": {
      "value": 50.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: ★5 캐릭터 획득 시 50.000%의 기본 확률(별빛 포착 발동 제외)로 확률 UP ★5"
    },
    "character_event_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 확률 UP 캐릭터가 아니면 다음에 획득하는 ★5 캐릭터는 반드시 확률 UP"
    },
    "capturing_radiance_base_rate_pct": {
      "value": 0.018,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://genshin.hoyoverse.com/ko/news/detail/125274"
      ],
      "note": "공시 원문: 「별빛 포착」의 기본 발동 확률 0.018%"
    },
    "capturing_radiance_featured_consolidated_pct": {
      "value": 55.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://genshin.hoyoverse.com/ko/news/detail/125274"
      ],
      "note": "공시 원문: 별빛 포착 발동을 포함할 경우 ★5 캐릭터 획득 시 총 55.000%로 확률 UP ★5 출현"
    },
    "capturing_radiance_guaranteed_after_consecutive_losses": {
      "value": 3,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://genshin.hoyoverse.com/ko/news/detail/125274"
      ],
      "note": "공시 원문: 3회 연속으로 두 번째에 해당 회차의 확률 UP ★5를 획득한 경우 다음 ★5에서 확정 발동"
    },
    "character_event_featured_consolidated_rate_pct": {
      "value": 1.103,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 확률 UP ★5의 총 획득 확률(천장 및 별빛 포착 포함) 1.103%"
    },
    "character_event_4star_featured_pct": {
      "value": 50.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: ★4 획득 시 50.000% 확률로 확률 UP ★4 캐릭터"
    },
    "character_event_4star_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 확률 UP ★4가 아니면 다음 ★4는 반드시 확률 UP ★4"
    },
    "capturing_radiance_scope": {
      "value": "캐릭터 이벤트 기원·캐릭터 이벤트 기원-2에만 적용",
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "캐릭터 이벤트 기원 공시에만 「별빛 포착」 규칙이 있고 무기 이벤트 기원·일반 기원 공시에는 없음"
    },
    "character_event_pity_shared_with_banner2": {
      "value": true,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 캐릭터 이벤트 기원과 캐릭터 이벤트 기원-2의 기원 횟수는 공유되어 함께 누적"
    },
    "pity_independent_per_type": {
      "value": true,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시·고객센터: 캐릭터 이벤트/무기 이벤트/일반/초보자 기원 횟수는 따로 계산"
    },
    "weapon_event_5star_base_rate_pct": {
      "value": 0.7,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "무기 이벤트 기원 「신의 주조」 공시 원문: ★5 무기 기본 0.700%"
    },
    "weapon_event_5star_consolidated_rate_pct": {
      "value": 1.85,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 총 획득 확률(천장 포함) 1.850%"
    },
    "weapon_event_5star_hard_pity": {
      "value": 80,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 최대 80회 기원 시 ★5 무기 반드시 획득"
    },
    "weapon_event_featured_pct": {
      "value": 75.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: ★5 무기 획득 시 75.000% 확률로 확률 UP ★5 무기 중 하나"
    },
    "weapon_event_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
      ],
      "note": "공시 원문: 확률 UP 무기가 아니면 다음 ★5 무기는 반드시 확률 UP ★5 무기 중 하나"
    },
    "weapon_event_featured_consolidated_rate_pct": {
      "value": 1.48,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "공시 원문: 이번 기원 확률 UP ★5 무기 2종의 총 획득 확률(천장 포함) 1.480%"
    },
    "epitomized_path_max_fate_points": {
      "value": 1,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://genshin.hoyoverse.com/ko/news/detail/125274"
      ],
      "note": "5.0 공지: 「기원·신의 주조」 운명 포인트 최대치 2pt→1pt. 기원 종료 시 운명 포인트 0 초기화"
    },
    "weapon_event_4star_base_rate_pct": {
      "value": 6.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "★4 캐릭터 3.000% + ★4 무기 3.000% = 6.000%"
    },
    "weapon_event_4star_consolidated_rate_pct": {
      "value": 14.5,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "weapon_event_4star_featured_pct": {
      "value": 75.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "standard_5star_base_rate_pct": {
      "value": {
        "character": 0.3,
        "weapon": 0.3,
        "total": 0.6
      },
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "note": "일반 기원 「세상 여행」 공시 원문: ★5 캐릭터 0.300% + ★5 무기 0.300% = 0.600%"
    },
    "standard_5star_consolidated_rate_pct": {
      "value": 1.6,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "standard_5star_hard_pity": {
      "value": 90,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "standard_4star_base_rate_pct": {
      "value": 5.1,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "standard_4star_consolidated_rate_pct": {
      "value": 13.0,
      "official": true,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ]
    },
    "genesis_crystal_to_primogem_ratio": {
      "value": "1:1",
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50333864357145-How-do-I-purchase-Primogems"
      ],
      "note": "HoYoverse 고객센터: 창세의 결정은 원석으로 1:1 전환"
    },
    "wish_cost_primogems": {
      "value": 160,
      "official": false,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public",
        "https://namu.wiki/w/%EC%9B%90%EC%8B%A0/%EA%B8%B0%EC%9B%90"
      ],
      "basis": "게임 내 교환 화면 기준(원석 160 = 얽힌 운명 1개). 공식 확률 공시 페이지에는 교환비가 적히지 않아 공식 문서 단독 확인으로 분류하지 않음"
    },
    "expected_wishes_per_5star": {
      "value": 62.5,
      "official": false,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "basis": "공식 종합 확률 1.600%의 역수(1/0.016). 계산값이지 공시 문구가 아님"
    },
    "expected_wishes_per_featured_5star": {
      "value": 90.7,
      "official": false,
      "sources": [
        "https://genshin.hoyoverse.com/ko/news/public"
      ],
      "basis": "공식 확률 UP 종합 1.103%의 역수(약 90.66). 계산값이지 공시 문구가 아님"
    },
    "soft_pity_character_start": {
      "value": 74,
      "official": false,
      "sources": [
        "https://wikiwiki.jp/genshinwiki/%E7%A5%88%E9%A1%98",
        "https://game8.jp/genshin/352969",
        "https://gachawiki.com/genshin-impact/wiki/wishes"
      ],
      "basis": "커뮤니티 통계 추정 — 74회부터 확률이 오르고 회차당 +6%p(같은 추정). 공식 공시 아님"
    },
    "soft_pity_weapon_start": {
      "value": 63,
      "official": false,
      "sources": [
        "https://wikiwiki.jp/genshinwiki/%E7%A5%88%E9%A1%98",
        "https://game8.jp/genshin/352969",
        "https://gachawiki.com/genshin-impact/wiki/wishes"
      ],
      "basis": "커뮤니티 통계 추정 — 무기 기원 63회부터 회차당 +7%p. 공식 공시 아님"
    }
  },
  "soft_pity_model": {
    "official": false,
    "name": "커뮤니티 추정 소프트 천장 모델",
    "basis": "70만 건 이상 기원 기록 통계에서 나온 추정 모델. 공식 공시는 90회 천장과 종합 1.600%만 말하며 소프트 천장을 공개하지 않음",
    "sources": [
      "https://wikiwiki.jp/genshinwiki/%E7%A5%88%E9%A1%98",
      "https://gachawiki.com/genshin-impact/wiki/wishes",
      "https://genshin-impact.fandom.com/wiki/Wish"
    ],
    "character_event": {
      "base_pct": 0.6,
      "soft_start": 74,
      "ramp_pct_points_per_pull": 6.0,
      "formula": "rate(n) = 0.6 (n<74), min(100, 0.6 + 6.0*(n-73)) (n>=74)",
      "cumulative_examples": [
        {
          "wishes": 74,
          "cumulative_pct": 39.81
        },
        {
          "wishes": 80,
          "cumulative_pct": 91.85
        },
        {
          "wishes": 85,
          "cumulative_pct": 99.93
        },
        {
          "wishes": 89,
          "cumulative_pct": 100.0
        },
        {
          "wishes": 90,
          "cumulative_pct": 100.0
        }
      ]
    },
    "weapon_event": {
      "base_pct": 0.7,
      "soft_start": 63,
      "ramp_pct_points_per_pull": 7.0,
      "formula": "rate(n) = 0.7 (n<63), min(100, 0.7 + 7.0*(n-62)) (n>=63)",
      "cumulative_examples": [
        {
          "wishes": 63,
          "cumulative_pct": 40.29
        },
        {
          "wishes": 70,
          "cumulative_pct": 97.72
        },
        {
          "wishes": 75,
          "cumulative_pct": 100.0
        },
        {
          "wishes": 77,
          "cumulative_pct": 100.0
        }
      ]
    }
  },
  "flat_base_model": {
    "official": false,
    "name": "기본 확률만 쓴 단순 모델",
    "formula": "P(5★ 1개 이상 by n) = 1 - (1 - base)^n",
    "basis": "소프트 천장과 천장 보정을 빼고 공시 기본 확률만 계산한 참고값 — 실제 공시 종합 확률(1.600%)과 다름",
    "character_event": [
      {
        "wishes": 10,
        "cumulative_pct": 5.84
      },
      {
        "wishes": 50,
        "cumulative_pct": 25.99
      },
      {
        "wishes": 90,
        "cumulative_pct": 41.82
      }
    ],
    "weapon_event": [
      {
        "wishes": 10,
        "cumulative_pct": 6.78
      },
      {
        "wishes": 50,
        "cumulative_pct": 29.62
      },
      {
        "wishes": 80,
        "cumulative_pct": 42.99
      }
    ]
  },
  "rules": {
    "remaining_to_5star": "max(0, hard_pity - current_pity)",
    "max_wishes_featured": "guaranteed ? (hard_pity - current_pity) : (hard_pity - current_pity) + hard_pity",
    "primogems": "wishes * 160",
    "affordable_wishes": "floor(primogems_owned / 160)",
    "four_star_rule": "★4 이상은 10회 천장: 남은 횟수 = max(0, 10 - four_star_pity). 10회 천장 시 ★4 99.400% · ★5 0.600%",
    "capturing_radiance_note": "별빛 포착은 확정 상태가 아닐 때 ★5 획득 시 발동해 픽업 ★5로 바꾸는 추가 확률(기본 0.018%)이다. 최악 횟수(90/180회)를 줄이지는 않는다. 3회 연속 '두 번째 5성'으로 픽업을 얻으면 다음 ★5에서 확정 발동한다",
    "examples": [
      {
        "scenario": "천장 0 · 비확정 · 원석 0 — 픽업 5성 최악",
        "wish_type": "character_event",
        "pity": 0,
        "guaranteed": false,
        "primogems_owned": 0,
        "remaining_to_5star": 90,
        "max_wishes_featured": 180,
        "max_primogems_featured": 28800,
        "affordable_wishes": 0,
        "shortfall_wishes": 180,
        "shortfall_primogems": 28800
      },
      {
        "scenario": "천장 62 · 비확정 · 원석 4,480(28회) — 5성 천장은 닿지만 픽업 확정은 부족",
        "wish_type": "character_event",
        "pity": 62,
        "guaranteed": false,
        "primogems_owned": 4480,
        "remaining_to_5star": 28,
        "max_wishes_featured": 118,
        "max_primogems_featured": 18880,
        "affordable_wishes": 28,
        "shortfall_wishes": 90,
        "shortfall_primogems": 14400
      },
      {
        "scenario": "천장 62 · 확정 · 원석 4,480(28회) — 다음 5성이 픽업",
        "wish_type": "character_event",
        "pity": 62,
        "guaranteed": true,
        "primogems_owned": 4480,
        "remaining_to_5star": 28,
        "max_wishes_featured": 28,
        "max_primogems_featured": 4480,
        "affordable_wishes": 28,
        "shortfall_wishes": 0,
        "shortfall_primogems": 0
      },
      {
        "scenario": "천장 75(소프트 천장 추정 구간) · 비확정 · 원석 0",
        "wish_type": "character_event",
        "pity": 75,
        "guaranteed": false,
        "primogems_owned": 0,
        "remaining_to_5star": 15,
        "max_wishes_featured": 105,
        "max_primogems_featured": 16800,
        "affordable_wishes": 0,
        "shortfall_wishes": 105,
        "shortfall_primogems": 16800
      },
      {
        "scenario": "천장 89 · 비확정 · 원석 160(1회) — 다음 1회가 5성 천장",
        "wish_type": "character_event",
        "pity": 89,
        "guaranteed": false,
        "primogems_owned": 160,
        "remaining_to_5star": 1,
        "max_wishes_featured": 91,
        "max_primogems_featured": 14560,
        "affordable_wishes": 1,
        "shortfall_wishes": 90,
        "shortfall_primogems": 14400
      },
      {
        "scenario": "무기 천장 60 · 비확정 · 신의 궤도 지정 · 원석 0 — 5성 20회·최악 픽업 100회",
        "wish_type": "weapon_event",
        "pity": 60,
        "guaranteed": false,
        "primogems_owned": 0,
        "remaining_to_5star": 20,
        "max_wishes_featured": 100,
        "max_primogems_featured": 16000,
        "affordable_wishes": 0,
        "shortfall_wishes": 100,
        "shortfall_primogems": 16000
      },
      {
        "scenario": "무기 천장 0 · 비확정 · 신의 궤도 지정 · 원석 0 — 최악 픽업 160회",
        "wish_type": "weapon_event",
        "pity": 0,
        "guaranteed": false,
        "primogems_owned": 0,
        "remaining_to_5star": 80,
        "max_wishes_featured": 160,
        "max_primogems_featured": 25600,
        "affordable_wishes": 0,
        "shortfall_wishes": 160,
        "shortfall_primogems": 25600
      },
      {
        "scenario": "일반 기원 천장 0 — 픽업 없음",
        "wish_type": "standard",
        "pity": 0,
        "guaranteed": false,
        "primogems_owned": 0,
        "remaining_to_5star": 90,
        "max_wishes_featured": 90,
        "max_primogems_featured": 14400,
        "affordable_wishes": 0,
        "shortfall_wishes": 90,
        "shortfall_primogems": 14400
      }
    ]
  },
  "local_storage_plan": {
    "key": "nexa:genshin:pity:v1",
    "note": "초안 — 구현 시 nexa:*:v1 규칙을 따르고 허브 기존 키(gi_resin 등)와 분리"
  },
  "faq_count": 7
}
```

**계산 규칙과 예시**

| 시나리오 | 현재 천장 | 상태 | 보유 원석 | 5성까지 | 최악 픽업 | 최악 원석 | 보유로 가능 횟수 | 부족 횟수 | 부족 원석 |
|---|---|---|---|---|---|---|---|---|---|
| 천장 0 · 비확정 · 원석 0 — 픽업 5성 최악 | 0 | 비확정 | 0 | 90 | 180 | 28,800 | 0 | 180 | 28,800 |
| 천장 62 · 비확정 · 원석 4,480(28회) — 5성 천장은 닿지만 픽업 확정은 부족 | 62 | 비확정 | 4,480 | 28 | 118 | 18,880 | 28 | 90 | 14,400 |
| 천장 62 · 확정 · 원석 4,480(28회) — 다음 5성이 픽업 | 62 | 확정 | 4,480 | 28 | 28 | 4,480 | 28 | 0 | 0 |
| 천장 75(소프트 천장 추정 구간) · 비확정 · 원석 0 | 75 | 비확정 | 0 | 15 | 105 | 16,800 | 0 | 105 | 16,800 |
| 천장 89 · 비확정 · 원석 160(1회) — 다음 1회가 5성 천장 | 89 | 비확정 | 160 | 1 | 91 | 14,560 | 1 | 90 | 14,400 |
| 무기 천장 60 · 비확정 · 신의 궤도 지정 · 원석 0 — 5성 20회·최악 픽업 100회 | 60 | 비확정 | 0 | 20 | 100 | 16,000 | 0 | 100 | 16,000 |
| 무기 천장 0 · 비확정 · 신의 궤도 지정 · 원석 0 — 최악 픽업 160회 | 0 | 비확정 | 0 | 80 | 160 | 25,600 | 0 | 160 | 25,600 |
| 일반 기원 천장 0 — 픽업 없음 | 0 | 비확정 | 0 | 90 | 90 | 14,400 | 0 | 90 | 14,400 |

- 1회 기원 = 원석 160개(게임 내 교환). `official: true`인 항목은 원신 공식 기원 확률 공시·공식 공지·HoYoverse 고객센터에서만 인용했습니다.
- 별빛 포착은 **확정 상태가 아닐 때** ★5를 획득하면 발동해 픽업으로 바꾸는 확률(기본 0.018%, 종합 55.000%)입니다. 최악 횟수(90·180회)를 줄이지 않으므로 계산기에서도 “최악”은 별빛 포착 없이 180회로 계산합니다.
- 무기 이벤트 기원은 5★ 0.700%·1.850%·80천장·75.000%이고 신의 궤도 운명 포인트 최대치가 1pt라, 지정 무기 최악은 160회(25,600원석)입니다.
- 확률 모델(공식 아님): 기본 확률만 쓴 단순 모델(캐릭터 90회 41.82%)과 커뮤니티 소프트 천장 추정(캐릭터 74회 39.81% → 80회 91.85%, 무기 63회 40.29% → 70회 97.72%)을 문서 JSON의 `flat_base_model`·`soft_pity_model`에 계산값으로 고정했습니다.

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 101A-FAQ:genshin-pity-calculator -->
```json
[
  {
    "q": "원신 캐릭터 기원 천장은 몇 회인가요?",
    "a": "캐릭터 이벤트 기원은 ★5 캐릭터가 기본 확률 0.600%, 천장을 포함한 종합 확률 1.600%이고 최대 90회 안에 ★5 캐릭터를 반드시 획득합니다. ★4 이상은 최대 10회 안에 반드시 나오며 ★4 기본 확률은 5.100%, 종합 확률은 13.000%입니다.",
    "official": true,
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "원신 50:50에서 지면 다음 5성은 확정인가요?",
    "a": "네. ★5 캐릭터를 얻을 때 50.000%의 기본 확률(별빛 포착 제외)로 확률 UP 캐릭터가 나오고, 확률 UP이 아니면 다음에 얻는 ★5는 반드시 확률 UP 캐릭터입니다. 그래서 최악의 경우 90회를 두 번, 180회(원석 28,800개)가 필요합니다.",
    "official": true,
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "원신 별빛 포착은 무엇이고 50:50을 어떻게 바꾸나요?",
    "a": "별빛 포착은 확률 UP ★5가 확정되지 않은 상태에서 ★5 캐릭터를 얻을 때 일정 확률로 발동해 그 결과를 확률 UP ★5로 바꿔 주는 메커니즘입니다. 기본 발동 확률은 0.018%이고, 발동을 포함하면 ★5 캐릭터 획득 시 확률 UP ★5가 나올 종합 확률은 55.000%입니다. 3회 연속으로 픽업을 '두 번째 5성'으로만 얻었다면 다음 ★5에서 별빛 포착이 확정 발동합니다. 한국 공식 명칭은 「별빛 포착」입니다.",
    "official": true,
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://genshin.hoyoverse.com/ko/news/detail/125274"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "별빛 포착이 있으면 천장이 90회나 180회보다 줄어드나요?",
    "a": "아니요. 별빛 포착은 확정 상태가 아닐 때 50:50 결과를 픽업으로 바꿔 주는 추가 확률이라 최악의 횟수(★5 90회, 픽업 180회)를 줄이지는 않습니다. 확률 UP ★5의 천장·별빛 포착 포함 총 획득 확률은 1.103%입니다.",
    "official": true,
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://genshin.hoyoverse.com/ko/news/detail/125274"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "원신 소프트 천장은 74회부터인가요?",
    "a": "74회부터 ★5 확률이 오른다는 것은 공식 발표가 아니라 기원 기록 통계로 만든 커뮤니티 추정입니다. 공식 공시는 기본 0.600%·종합 1.600%·최대 90회 천장만 알려 줍니다. 이 계산기는 추정 모델(캐릭터 74회부터 회차당 +6%p)과 공시 수치를 나눠 표시합니다.",
    "official": false,
    "basis": "소프트 천장은 HoYoverse가 공개하지 않음 — 커뮤니티 통계 추정 모델",
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://wikiwiki.jp/genshinwiki/%E7%A5%88%E9%A1%98",
      "https://gachawiki.com/genshin-impact/wiki/wishes"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "기원 횟수와 확정 상태는 다음 기원으로 이월되나요?",
    "a": "캐릭터 이벤트 기원과 캐릭터 이벤트 기원-2는 기원 횟수와 확정 상태를 공유하고 다음 캐릭터 이벤트 기원으로 이어집니다. 무기 이벤트 기원과 일반 기원은 횟수를 따로 계산하고, 무기 이벤트 기원의 신의 궤도 운명 포인트는 그 기원이 끝나면 0으로 초기화됩니다.",
    "official": true,
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50333940684953-How-does-the-Wish-guarantee-system-work"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "원신 픽업 5성 천장까지 원석은 몇 개인가요?",
    "a": "1회 기원에 원석 160개(얽힌 운명 1개)를 쓰므로 ★5 천장 90회는 14,400개, 픽업 최악 180회는 28,800개입니다. 천장 62회에서 비확정 상태면 ★5까지 28회(4,480개), 픽업까지는 최대 118회(18,880개)가 필요합니다.",
    "official": false,
    "basis": "원석 160=1회 교환비는 게임 내 교환 화면 기준(공식 확률 공시 페이지에 단가 미표기) · 횟수는 공시 천장 90회 기준 계산",
    "sources": [
      "https://genshin.hoyoverse.com/ko/news/public",
      "https://namu.wiki/w/%EC%9B%90%EC%8B%A0/%EA%B8%B0%EC%9B%90"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 1)**

- 소프트 천장 74회(무기 63회)와 회차당 상승폭은 커뮤니티 통계 모델입니다. 공식 공시에는 없습니다(`official: false`).
- 원석 160개 = 얽힌 운명 1개는 게임 내 교환 화면 기준이며 공식 확률 공시 페이지에 단가가 없어 `official: false`로 두었습니다.
- 게임 내 기원 기록 화면의 실측·계산기 JS 구현·화면 검증은 이번 PR 범위 밖입니다(초안만).
- 7.3 후반(1/5 19:00~) 픽업 니콜 · 바르카 복각은 허브 일정 표기 기준입니다.

### 2.4 후보 2 — 붕괴: 스타레일 워프(천장) 확률·성옥 계산기 (`/starrail/warp-calculator/`)

**원본 데이터(기계 판독용)**

<!-- 101A-DATA:starrail-warp-calculator -->
```json
{
  "id": "starrail-warp-calculator",
  "hub": "starrail",
  "slug": "warp-calculator",
  "url": "/starrail/warp-calculator/",
  "anchor": "#tab-guide",
  "checked_at": "2026-12-24",
  "game_version_context": "붕괴: 스타레일 4.8 「필름에서 온 여행객」(2026-12-23 적용) · 캐릭터 이벤트 워프 「심해, 방해 금지」(엘렌 · 아스트라 야오) · 광추 이벤트 워프 「세월의 응고」 · 2026-12-23 06:30 ~ 2027-02-01 03:59(공시 표기)",
  "hub_source": "site/extra/starrail/index.html — 기존 앵커 #tab-guide(도구 목록) · 기존 독립 도구 /starrail/trailblaze-power-calculator/ · 허브 문구 '4.8 개막 · 엘렌 · 아스트라 야오' · 허브에 워프 계산기 JS는 아직 없어 독립 페이지 신설 시 신규 구현(수치는 이 문서 SSOT)",
  "data_meta": {
    "patch_current": "4.8",
    "hard_pity": {
      "character_event": 90,
      "light_cone_event": 80,
      "standard": 90,
      "departure": 50,
      "four_star": 10
    },
    "featured_rule": "캐릭터 이벤트: 50% · 실패 시 다음 ★5 확정 · 광추 이벤트: 75% · 실패 시 다음 ★5 확정",
    "pity_carry_over": "같은 워프 종류끼리만 이월 · 캐릭터 이벤트/광추 이벤트/콜라보/초행길/뭇별은 각각 독립 계산",
    "stellar_jade_per_warp": 160,
    "existing_tool_urls": [
      "/starrail/trailblaze-power-calculator/"
    ],
    "hub_anchor_id": "tab-guide",
    "hub_has_warp_calculator": false
  },
  "facts": {
    "character_event_5star_base_rate_pct": {
      "value": 0.6,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "4.8 캐릭터 이벤트 워프 공시 원문: ★5 캐릭터 기본 0.600%"
    },
    "character_event_5star_consolidated_rate_pct": {
      "value": 1.6,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "공시 원문: ★5 캐릭터 종합 확률(천장 포함) 1.600%"
    },
    "character_event_5star_hard_pity": {
      "value": 90,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "공시 원문: 최대 90회 워프 시 천장을 통해 ★5 캐릭터 반드시 획득"
    },
    "character_event_4star_base_rate_pct": {
      "value": 5.1,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "★4 캐릭터 2.550% + ★4 광추 2.550% = 5.100%"
    },
    "character_event_4star_consolidated_rate_pct": {
      "value": 13.0,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "공시 원문: ★4 대상 종합 확률(천장 포함) 13.000%"
    },
    "character_event_4star_hard_pity": {
      "value": 10,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ]
    },
    "character_warp_10_4star_99_4_5star_0_6_pct": {
      "value": {
        "four_star": 99.4,
        "five_star": 0.6
      },
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "character_event_featured_pct": {
      "value": 50.0,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "공시 원문: 워프에서 ★5 캐릭터 획득 시 50% 확률은 이번 ★5 확률 UP 캐릭터"
    },
    "character_event_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "공시 원문: 확률 UP 캐릭터가 아닐 경우 다음 워프에서 획득할 ★5 캐릭터는 무조건 확률 UP"
    },
    "character_event_featured_consolidated_rate_pct": {
      "value": 1.113,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "공시 원문: 이번 ★5 확률 UP 캐릭터의 종합 확률(천장 포함) 1.113%"
    },
    "character_event_4star_featured_pct": {
      "value": 50.0,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "character_event_4star_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "light_cone_event_5star_base_rate_pct": {
      "value": 0.8,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "4.8 광추 이벤트 워프 「세월의 응고」 공시 원문: ★5 광추 기본 0.800%"
    },
    "light_cone_event_5star_consolidated_rate_pct": {
      "value": 1.87,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "공시 원문: ★5 광추 종합 확률(천장 포함) 1.870%"
    },
    "light_cone_event_5star_hard_pity": {
      "value": 80,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns",
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ],
      "note": "공시 원문: 최대 80회 워프 시 천장을 통해 ★5 광추 반드시 획득"
    },
    "light_cone_event_4star_base_rate_pct": {
      "value": 6.6,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "★4 캐릭터 3.300% + ★4 광추 3.300% = 6.600%"
    },
    "light_cone_event_4star_consolidated_rate_pct": {
      "value": 14.8,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "light_cone_event_4star_hard_pity": {
      "value": 10,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ]
    },
    "light_cone_warp_10_4star_99_2_5star_0_8_pct": {
      "value": {
        "four_star": 99.2,
        "five_star": 0.8
      },
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "light_cone_event_featured_pct": {
      "value": 75.0,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns",
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ],
      "note": "공시 원문: ★5 광추 획득 시 75% 확률은 이번 ★5 확률 UP 광추"
    },
    "light_cone_event_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ]
    },
    "light_cone_event_featured_consolidated_rate_pct": {
      "value": 1.534,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "공시 원문: 이번 ★5 확률 UP 광추의 종합 확률(천장 포함) 1.534%"
    },
    "light_cone_event_4star_featured_pct": {
      "value": 75.0,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ]
    },
    "light_cone_event_4star_guarantee_after_loss": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "pity_carry_over_within_same_type": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ],
      "note": "공시 원문: 임의의 캐릭터 이벤트 워프에서 ★5를 획득하지 않은 횟수는 캐릭터 이벤트 워프에 누적 · 광추 이벤트 워프도 같은 방식"
    },
    "pity_independent_between_types": {
      "value": true,
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns",
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ],
      "note": "고객센터: 캐릭터 이벤트·광추 이벤트·캐릭터 콜라보·광추 콜라보·초행길·뭇별 워프는 천장 횟수를 각각 따로 계산"
    },
    "standard_5star_base_rate_pct": {
      "value": {
        "character": 0.3,
        "light_cone": 0.3,
        "total": 0.6
      },
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ],
      "note": "고객센터: 뭇별의 워프 ★5 기본 0.600%가 캐릭터 0.300%·광추 0.300%로 나뉨"
    },
    "standard_5star_hard_pity": {
      "value": 90,
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ]
    },
    "standard_4star_base_rate_pct": {
      "value": 5.1,
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
      ]
    },
    "departure_warp_5star_consolidated_rate_pct": {
      "value": 2.08,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "초행길 워프 공시 원문: ★5 캐릭터 기본 0.600%, 종합(천장 포함) 2.080%, 최대 50회"
    },
    "departure_warp_hard_pity": {
      "value": 50,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ]
    },
    "collaboration_warp_separate_counter": {
      "value": true,
      "official": true,
      "sources": [
        "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
      ],
      "note": "고객센터: Fate[UBW] 캐릭터/광추 콜라보 워프도 각각 독립 계산"
    },
    "character_event_488_user_selected_pool_note": {
      "value": true,
      "official": true,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "note": "4.8 캐릭터 이벤트 워프 공시: ★5 풀에 이번 확률 UP과 「별빛 인연의 초대」 사용자 설정 캐릭터가 포함. 50% 확률 UP·실패 시 다음 확정 규칙은 그대로"
    },
    "no_capturing_radiance_equivalent": {
      "value": true,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://gachawiki.com/honkai-star-rail/wiki/warps"
      ],
      "basis": "공식 워프 확률 공지에 별빛 포착 같은 50:50 전환 규칙이 없음 · 커뮤니티 위키 2026-07 확인에서도 해당 없음"
    },
    "stellar_jade_per_warp": {
      "value": 160,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public",
        "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84"
      ],
      "basis": "게임 내 교환 화면 기준(성옥 160 = 별의 궤도 티켓 1장). 공식 확률 공지 페이지에는 교환비가 적히지 않아 공식 문서 단독 확인으로 분류하지 않음"
    },
    "expected_warps_per_5star_character": {
      "value": 62.5,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "basis": "공식 종합 확률 1.600%의 역수(1/0.016). 계산값이지 공시 문구가 아님"
    },
    "expected_warps_per_featured_character": {
      "value": 89.9,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "basis": "공식 확률 UP 종합 1.113%의 역수(약 89.85). 계산값이지 공시 문구가 아님"
    },
    "expected_warps_per_5star_light_cone": {
      "value": 53.5,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "basis": "공식 종합 확률 1.870%의 역수(약 53.48). 계산값이지 공시 문구가 아님"
    },
    "expected_warps_per_featured_light_cone": {
      "value": 65.2,
      "official": false,
      "sources": [
        "https://hsr.hoyoverse.com/ko-kr/news/public"
      ],
      "basis": "공식 확률 UP 종합 1.534%의 역수(약 65.19). 계산값이지 공시 문구가 아님"
    },
    "soft_pity_character_start": {
      "value": 74,
      "official": false,
      "sources": [
        "https://gachawiki.com/honkai-star-rail/wiki/warps",
        "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84",
        "https://gacha-data.com/honkai-star-rail/pull_rates/"
      ],
      "basis": "커뮤니티 측정 추정 — 캐릭터 워프 74회 부근부터 확률 상승. 공식 공시 아님"
    },
    "soft_pity_light_cone_start": {
      "value": 66,
      "official": false,
      "sources": [
        "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84",
        "https://gacha-data.com/honkai-star-rail/pull_rates/"
      ],
      "basis": "커뮤니티 측정 추정 — 광추 워프 66회부터 회차당 +7%p. 공식 공시 아님"
    }
  },
  "soft_pity_model": {
    "official": false,
    "name": "커뮤니티 추정 소프트 천장 모델",
    "basis": "공식 공시는 천장(캐릭터 90·광추 80)과 종합 확률만 말하고 소프트 천장을 공개하지 않음",
    "sources": [
      "https://gachawiki.com/honkai-star-rail/wiki/warps",
      "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84",
      "https://gacha-data.com/honkai-star-rail/pull_rates/"
    ],
    "character_event": {
      "base_pct": 0.6,
      "soft_start": 74,
      "ramp_pct_points_per_pull": 6.0,
      "formula": "rate(n) = 0.6 (n<74), min(100, 0.6 + 6.0*(n-73)) (n>=74)",
      "cumulative_examples": [
        {
          "wishes": 74,
          "cumulative_pct": 39.81
        },
        {
          "wishes": 80,
          "cumulative_pct": 91.85
        },
        {
          "wishes": 85,
          "cumulative_pct": 99.93
        },
        {
          "wishes": 89,
          "cumulative_pct": 100.0
        },
        {
          "wishes": 90,
          "cumulative_pct": 100.0
        }
      ]
    },
    "light_cone_event": {
      "base_pct": 0.8,
      "soft_start": 66,
      "ramp_pct_points_per_pull": 7.0,
      "formula": "rate(n) = 0.8 (n<66), min(100, 0.8 + 7.0*(n-65)) (n>=66)",
      "cumulative_examples": [
        {
          "wishes": 66,
          "cumulative_pct": 45.3
        },
        {
          "wishes": 70,
          "cumulative_pct": 83.34
        },
        {
          "wishes": 75,
          "cumulative_pct": 99.78
        },
        {
          "wishes": 79,
          "cumulative_pct": 100.0
        },
        {
          "wishes": 80,
          "cumulative_pct": 100.0
        }
      ]
    }
  },
  "flat_base_model": {
    "official": false,
    "name": "기본 확률만 쓴 단순 모델",
    "formula": "P(5★ 1개 이상 by n) = 1 - (1 - base)^n",
    "basis": "소프트 천장과 천장 보정을 빼고 공시 기본 확률만 계산한 참고값 — 실제 공시 종합 확률(캐릭터 1.600%·광추 1.870%)과 다름",
    "character_event": [
      {
        "wishes": 10,
        "cumulative_pct": 5.84
      },
      {
        "wishes": 50,
        "cumulative_pct": 25.99
      },
      {
        "wishes": 90,
        "cumulative_pct": 41.82
      }
    ],
    "light_cone_event": [
      {
        "wishes": 10,
        "cumulative_pct": 7.72
      },
      {
        "wishes": 50,
        "cumulative_pct": 33.08
      },
      {
        "wishes": 80,
        "cumulative_pct": 47.41
      }
    ]
  },
  "rules": {
    "remaining_to_5star": "max(0, hard_pity - current_pity)",
    "max_warps_featured": "guaranteed ? (hard_pity - current_pity) : (hard_pity - current_pity) + hard_pity",
    "stellar_jade": "warps * 160",
    "affordable_warps": "floor(stellar_jade_owned / 160)",
    "four_star_rule": "★4 이상은 10회 천장. 10회 천장 시 캐릭터 워프 ★4 99.400%·★5 0.600%, 광추 워프 ★4 99.200%·★5 0.800%",
    "examples": [
      {
        "scenario": "캐릭터 천장 0 · 비확정 · 성옥 0 — 픽업 5성 최악",
        "warp_type": "character_event",
        "pity": 0,
        "guaranteed": false,
        "stellar_jade_owned": 0,
        "remaining_to_5star": 90,
        "max_warps_featured": 180,
        "max_stellar_jade_featured": 28800,
        "affordable_warps": 0,
        "shortfall_warps": 180,
        "shortfall_stellar_jade": 28800
      },
      {
        "scenario": "캐릭터 천장 55 · 확정 · 성옥 5,600(35회) — 다음 5성이 픽업",
        "warp_type": "character_event",
        "pity": 55,
        "guaranteed": true,
        "stellar_jade_owned": 5600,
        "remaining_to_5star": 35,
        "max_warps_featured": 35,
        "max_stellar_jade_featured": 5600,
        "affordable_warps": 35,
        "shortfall_warps": 0,
        "shortfall_stellar_jade": 0
      },
      {
        "scenario": "캐릭터 천장 55 · 비확정 · 성옥 5,600(35회) — 5성 천장은 닿지만 픽업 확정은 부족",
        "warp_type": "character_event",
        "pity": 55,
        "guaranteed": false,
        "stellar_jade_owned": 5600,
        "remaining_to_5star": 35,
        "max_warps_featured": 125,
        "max_stellar_jade_featured": 20000,
        "affordable_warps": 35,
        "shortfall_warps": 90,
        "shortfall_stellar_jade": 14400
      },
      {
        "scenario": "캐릭터 천장 89 · 비확정 · 성옥 0 — 다음 1회가 5성 천장",
        "warp_type": "character_event",
        "pity": 89,
        "guaranteed": false,
        "stellar_jade_owned": 0,
        "remaining_to_5star": 1,
        "max_warps_featured": 91,
        "max_stellar_jade_featured": 14560,
        "affordable_warps": 0,
        "shortfall_warps": 91,
        "shortfall_stellar_jade": 14560
      },
      {
        "scenario": "광추 천장 0 · 비확정 · 성옥 0 — 픽업 광추 최악 160회",
        "warp_type": "light_cone_event",
        "pity": 0,
        "guaranteed": false,
        "stellar_jade_owned": 0,
        "remaining_to_5star": 80,
        "max_warps_featured": 160,
        "max_stellar_jade_featured": 25600,
        "affordable_warps": 0,
        "shortfall_warps": 160,
        "shortfall_stellar_jade": 25600
      },
      {
        "scenario": "광추 천장 50 · 확정 · 성옥 4,800(30회) — 다음 5성이 픽업",
        "warp_type": "light_cone_event",
        "pity": 50,
        "guaranteed": true,
        "stellar_jade_owned": 4800,
        "remaining_to_5star": 30,
        "max_warps_featured": 30,
        "max_stellar_jade_featured": 4800,
        "affordable_warps": 30,
        "shortfall_warps": 0,
        "shortfall_stellar_jade": 0
      },
      {
        "scenario": "광추 천장 50 · 비확정 · 성옥 6,400(40회) — 5성 천장은 닿지만 픽업 확정은 부족",
        "warp_type": "light_cone_event",
        "pity": 50,
        "guaranteed": false,
        "stellar_jade_owned": 6400,
        "remaining_to_5star": 30,
        "max_warps_featured": 110,
        "max_stellar_jade_featured": 17600,
        "affordable_warps": 40,
        "shortfall_warps": 70,
        "shortfall_stellar_jade": 11200
      },
      {
        "scenario": "뭇별의 워프 천장 0 — 픽업 없음",
        "warp_type": "standard",
        "pity": 0,
        "guaranteed": false,
        "stellar_jade_owned": 0,
        "remaining_to_5star": 90,
        "max_warps_featured": 90,
        "max_stellar_jade_featured": 14400,
        "affordable_warps": 0,
        "shortfall_warps": 90,
        "shortfall_stellar_jade": 14400
      }
    ]
  },
  "local_storage_plan": {
    "key": "nexa:starrail:warp:v1",
    "note": "초안 — 구현 시 nexa:*:v1 규칙을 따르고 허브 기존 키(sr_plate·sr_routine 등)와 분리"
  },
  "faq_count": 8
}
```

**계산 규칙과 예시**

| 시나리오 | 현재 천장 | 상태 | 보유 성옥 | 5성까지 | 최악 픽업 | 최악 성옥 | 보유로 가능 횟수 | 부족 횟수 | 부족 성옥 |
|---|---|---|---|---|---|---|---|---|---|
| 캐릭터 천장 0 · 비확정 · 성옥 0 — 픽업 5성 최악 | 0 | 비확정 | 0 | 90 | 180 | 28,800 | 0 | 180 | 28,800 |
| 캐릭터 천장 55 · 확정 · 성옥 5,600(35회) — 다음 5성이 픽업 | 55 | 확정 | 5,600 | 35 | 35 | 5,600 | 35 | 0 | 0 |
| 캐릭터 천장 55 · 비확정 · 성옥 5,600(35회) — 5성 천장은 닿지만 픽업 확정은 부족 | 55 | 비확정 | 5,600 | 35 | 125 | 20,000 | 35 | 90 | 14,400 |
| 캐릭터 천장 89 · 비확정 · 성옥 0 — 다음 1회가 5성 천장 | 89 | 비확정 | 0 | 1 | 91 | 14,560 | 0 | 91 | 14,560 |
| 광추 천장 0 · 비확정 · 성옥 0 — 픽업 광추 최악 160회 | 0 | 비확정 | 0 | 80 | 160 | 25,600 | 0 | 160 | 25,600 |
| 광추 천장 50 · 확정 · 성옥 4,800(30회) — 다음 5성이 픽업 | 50 | 확정 | 4,800 | 30 | 30 | 4,800 | 30 | 0 | 0 |
| 광추 천장 50 · 비확정 · 성옥 6,400(40회) — 5성 천장은 닿지만 픽업 확정은 부족 | 50 | 비확정 | 6,400 | 30 | 110 | 17,600 | 40 | 70 | 11,200 |
| 뭇별의 워프 천장 0 — 픽업 없음 | 0 | 비확정 | 0 | 90 | 90 | 14,400 | 0 | 90 | 14,400 |

- 1회 워프 = 성옥 160개(게임 내 교환). `official: true`인 항목은 스타레일 공식 워프 확률 공지·HoYoverse 고객센터에서만 인용했습니다.
- 캐릭터 이벤트 워프는 5★ 0.600%·1.600%·90천장·50%, 광추 이벤트 워프는 5★ 0.800%·1.870%·80천장·75%입니다. 4★ 이상은 두 워프 모두 10회 천장입니다(캐릭터 5.100%·13.000%, 광추 6.600%·14.800%).
- 워프 종류가 다르면 천장 횟수를 따로 셉니다(캐릭터 이벤트·광추 이벤트·콜라보·초행길·뭇별). 같은 종류끼리는 다음 워프로 이월됩니다.
- 확률 모델(공식 아님): 기본 확률만 쓴 단순 모델(캐릭터 90회 41.82%·광추 80회 47.41%)과 커뮤니티 소프트 천장 추정(캐릭터 74회 39.81% → 80회 91.85%, 광추 66회 45.30% → 70회 83.34%)을 문서 JSON에 계산값으로 고정했습니다.

**FAQ 초안(화면 FAQ와 JSON-LD FAQPage에 같은 문장으로 실을 것)**

<!-- 101A-FAQ:starrail-warp-calculator -->
```json
[
  {
    "q": "붕괴: 스타레일 캐릭터 워프 천장은 몇 회인가요?",
    "a": "캐릭터 이벤트 워프는 ★5 캐릭터가 기본 확률 0.600%, 천장을 포함한 종합 확률 1.600%이고 최대 90회 워프 안에 ★5 캐릭터를 반드시 획득합니다. ★4 이상은 최대 10회 안에 반드시 나오며 ★4 기본 확률은 5.100%, 종합 확률은 13.000%입니다.",
    "official": true,
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타레일 캐릭터 반천장(50:50)은 어떻게 되나요?",
    "a": "★5 캐릭터를 얻을 때 50% 확률로 이번 확률 UP 캐릭터가 나오고, 확률 UP이 아니면 다음에 얻는 ★5 캐릭터는 무조건 확률 UP입니다. 그래서 최악의 경우 90회를 두 번, 180회(성옥 28,800개)가 필요합니다. 확률 UP ★5 캐릭터의 종합 확률은 1.113%입니다.",
    "official": true,
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타레일 광추 워프 천장과 픽업 확률은?",
    "a": "광추 이벤트 워프는 ★5 광추가 기본 확률 0.800%, 종합 확률 1.870%이고 최대 80회 안에 ★5 광추를 반드시 획득합니다. ★5 광추 획득 시 75% 확률로 픽업 광추가 나오고 실패하면 다음 ★5 광추는 반드시 픽업입니다. 최악은 160회(성옥 25,600개)입니다. ★4 기본 확률은 6.600%, 종합 확률은 14.800%입니다.",
    "official": true,
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns",
      "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "워프 천장은 다른 워프로 이월되나요?",
    "a": "같은 종류의 워프끼리만 이월됩니다. 캐릭터 이벤트 워프에서 ★5를 얻지 못한 횟수는 다음 캐릭터 이벤트 워프에 누적되고, 광추 이벤트 워프도 마찬가지입니다. 캐릭터 이벤트·광추 이벤트·콜라보 워프·초행길 워프·뭇별의 워프는 천장 횟수를 각각 따로 계산합니다.",
    "official": true,
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://support.hoyoverse.com/hc/en-us/articles/50913708153625-How-does-the-guarantee-system-work-for-the-Light-Cone-Event-Warp-and-does-my-pity-carry-over",
      "https://support.hoyoverse.com/hc/en-us/articles/50913710696217-How-does-the-pity-system-work-for-different-banners-and-reruns"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타레일에 원신 별빛 포착 같은 50:50 보정이 있나요?",
    "a": "공식 워프 확률 공지에는 원신의 별빛 포착처럼 50:50을 픽업으로 바꿔 주는 규칙이 없습니다. 캐릭터 이벤트 워프는 50% 확률 UP, 실패 시 다음 ★5 확정이 그대로 적용됩니다.",
    "official": false,
    "basis": "공식 공시에 해당 규칙이 없다는 확인과 커뮤니티 위키 2026-07 점검(별빛 포착과 같은 보정 없음)",
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://gachawiki.com/honkai-star-rail/wiki/warps"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타레일 소프트 천장은 몇 회부터인가요?",
    "a": "공식 발표가 아니라 커뮤니티 측정 추정입니다. 캐릭터 워프는 74회 부근부터, 광추 워프는 66회부터 확률이 오른다고 알려져 있습니다. 공식 공시는 기본 확률·종합 확률·천장 횟수만 알려 줍니다.",
    "official": false,
    "basis": "소프트 천장은 HoYoverse가 공개하지 않음 — 커뮤니티 측정 모델",
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://gachawiki.com/honkai-star-rail/wiki/warps",
      "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "스타레일 워프 1회에 성옥은 몇 개인가요?",
    "a": "1회 워프에 성옥 160개(별의 궤도 티켓 1장)를 쓰므로 캐릭터 워프 ★5 천장 90회는 14,400개, 픽업 최악 180회는 28,800개입니다. 광추 워프는 ★5 천장 80회가 12,800개, 픽업 최악 160회가 25,600개입니다.",
    "official": false,
    "basis": "성옥 160=1회 교환비는 게임 내 교환 화면 기준(공식 확률 공지 페이지에 단가 미표기) · 횟수는 공시 천장 기준 계산",
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public",
      "https://namu.wiki/w/%EB%B6%95%EA%B4%B4:%20%EC%8A%A4%ED%83%80%EB%A0%88%EC%9D%BC/%EC%9B%8C%ED%94%84"
    ],
    "checked": "2026-12-24"
  },
  {
    "q": "4.8의 별빛 인연의 초대가 천장이나 50:50을 바꾸나요?",
    "a": "아니요. 4.8 캐릭터 이벤트 워프 공시는 ★5 캐릭터 풀에 이번 확률 UP 캐릭터와 「별빛 인연의 초대」에서 사용자가 설정한 캐릭터가 포함된다고만 안내합니다. ★5 획득 시 50% 확률 UP·실패 시 다음 ★5 확정과 90회 천장은 그대로입니다.",
    "official": true,
    "sources": [
      "https://hsr.hoyoverse.com/ko-kr/news/public"
    ],
    "checked": "2026-12-24"
  }
]
```

**미검증·보류(후보 2)**

- 소프트 천장(캐릭터 74회·광추 66회)과 상승폭은 커뮤니티 측정 모델입니다(`official: false`).
- 성옥 160개 = 티켓 1장은 게임 내 교환 화면 기준이며 공식 확률 공지 페이지에 단가가 없어 `official: false`로 두었습니다.
- “별빛 포착 같은 보정이 없다”는 것은 공식 공시에 해당 규칙이 없고 커뮤니티 위키 점검(2026-07)에서도 확인되지 않는다는 근거라 `official: false`로 두었습니다.
- 4.8의 「별빛 인연의 초대」(사용자 설정 ★5 캐릭터 풀 포함)는 공시 문구만 확인했고 실제 확률·동작은 게임 내에서 검증하지 않았습니다.
- 워프 기록 화면 실측·계산기 JS 구현·화면 검증은 이번 PR 범위 밖입니다(초안만).

---

## 3. 검증 결과

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 (빌드 후 `dist/` 원복 — 커밋에 `dist` 변경 없음) |
| `python3 scripts/check_build.py` | 오류 0 · 경고 0 |
| `python3 -W error tests/run_js_tests.py` | 통과 |
| `python3 tests/verify_images.py` | **오류 0 · 경고 0** (허브 14종 · 대표 이미지 18장) |
| `python3 tests/verify_codes_b19.py` | 통과 (코드 개수·날짜를 고정하지 않는 합성 검증이라 수정 불필요) |
| `python3 tests/095a/test_095a_regression.py` | 통과 (활성 38·공식 15·STARRAILZZZERO 허브/공용 동기화 기대치 갱신) |
| `python3 tests/096a/test_096a_seo_data.py` · `tests/099a/test_099a_seo_data.py` | 통과 (스타레일 활성 목록·스냅샷 기대치에 101-A 추가분 반영) |
| `python3 tests/101a/test_101a_seo_data.py` | 통과 |

---

## 4. 미검증·범위 밖 항목

- **화면·렌더링**: 초안 문서와 데이터뿐이라 계산기 페이지·스크린샷·390/1280 폭·콘솔 오류 검증은 미시행입니다.
- **검색량**: 키워드 도구·서치 콘솔 미연결로 두 후보의 월간 검색량은 미확인입니다.
- **게임 내 실측**: 기원/워프 기록 화면, 4성 천장 동작, 별빛 포착 연출은 직접 확인하지 않았고 공식 공시·공지·고객센터·커뮤니티 문서로만 대조했습니다.
- **확률 해석**: 공시 종합 확률(1.600% 등)은 천장·소프트 천장 보정을 포함한 값이라, 기본 확률만 쓴 단순 모델·커뮤니티 소프트 천장 모델과 값이 다릅니다. 계산기에는 세 값을 구분해 표시하도록 초안에 적었습니다.
- **공식 문서에 없는 값**: 소프트 천장, 원석/성옥 160 교환비, 예상 평균 횟수(역수 계산)는 `official: false`로 표시했습니다.
- **099-A 문서 소급 수정 없음**: `docs/099a-next-seo-data.md`의 `STARRAILZZERO` 표기는 그대로 두고, 이 문서와 이슈 댓글로 정정 내역만 남겼습니다.
