# 228-A — 가이드 24편 `lastmod` 우선순위표 · 출처 재확인 순서

> 기준: `origin/source` `d23ff07da07a15d85d22b45595b738290b58cedc` + `python3 scripts/build.py --clean` 로 만든 `dist/sitemap.xml` 실측(2026-12-30 15:47 KST, 기본 `SITE_ORIGIN=https://tierq.pages.dev`) · `data/guides/*.json` 실데이터.
> 이 문서는 **우선순위표일 뿐** `data/guides/*.json` 의 `updated_at` 이나 출처 `verified_at` 을 바꾸지 않습니다(날조 금지 · 실제 재확인 전 날짜 갱신 0건).
> **234-A 갱신(2026-12-30)**: `gta-6-release-map-characters-guide` 를 공식 출처 7곳에서 실제 재확인해 본문 인물 이름 5건을 공식 표기로 고치고 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 28순위). 상세 근거는 `docs/234a-guides-top3-recheck.md`.
> **237-A 갱신(2026-12-30)**: `silver-palace-district-exploration-guide` 를 tooltip.gg 최신 페이지(구역·퍼즐·상자, 2026-12-30 열람)로 재집계해 본문 수치(1,037곳·7,145결정·퍼즐 182곳·금고 34곳·전력 게이트 해제 26곳 등)를 고치고 tooltip.gg 3곳 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 28순위). 상세 근거는 `docs/237a-silver-palace-recount.md`.
> **241-A 갱신(2026-12-30)**: 1~2순위 `silver-palace-gacha-pity-system-guide`·`silver-palace-reroll-banner-guide` 와 10순위 `ananta-nova-city-map-guide` 를 공식 서한(2026-12-19)·공식 사이트·커뮤니티 출처로 다시 대조해 본문을 고치고 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 26~28순위). 상세 근거는 `docs/241a-guide-recheck.md`.
> **240-A 갱신(2026-12-30)**: 1순위 `silver-palace-equipment-build-guide` 를 Prydwen 4편·Game8 3편으로 다시 대조해 본문 Perfection·부가 효과 비용 서술을 고치고 7곳 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸으며(→ 25순위), 2순위 `new-releases-2027` 은 공식 3곳(PR TIMES·ded.net·palworldm.com)을 재확인해 함께 갱신했다(→ 28순위). 공식 사이트는 JS 렌더라 정적 확인 불가로 미갱신. 상세 근거는 `docs/240a-guide-recheck.md`.
> **242-A 갱신(2026-12-30 UTC 기록)**: 1~3순위 `silver-palace-world-detective-combat`·`silver-palace-launch-platform-checklist`·`ananta-beginner-guide` 를 공식 사이트·Steam 상점 페이지·공식 버전 일정표·스튜디오 서한으로 다시 대조해(실제 열람 2026-12-31 02:22~02:44 KST = 2026-12-30 17:22~17:44 UTC) 본문을 고치고 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 25~27순위 · `ananta-nova-city-map-guide` 28순위). UTC `build_date` 게이트 때문에 UTC 기준일로 기록했습니다. 상세 근거는 `docs/242a-guide-recheck.md`.
> **243-A 갱신(2026-12-30 UTC 기록)**: 잔여 12-15 가이드 마지막 4편 `ananta-characters-explained`·`ananta-preregistration-guide`·`silver-palace-team-attributes-stamina`·`ananta-combat-damage-basics` 를 공식 사이트·PR TIMES·Gamers Together·Wikipedia·Steam 상점 페이지·공식 출시 FAQ·공식 뉴스 목록·ZDNet·NEXA 계산기로 다시 대조해(실제 열람 2026-12-31 03:29~03:40 KST = 2026-12-30 18:29~18:40 UTC) `ananta-preregistration-guide` 본문을 새 카운터·마일스톤 보상으로 고치고 4편 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 24~26순위 · 27~28순위는 228-A 기존 12-30 2편). **2026-12-15 lastmod 잔여 0편.** 상세 근거는 `docs/243a-guide-recheck.md`.
> **244-A 갱신(2026-12-30 UTC 기록)**: 242-A·243-A 이후 TOP 10 최상위 3편(모두 lastmod 2026-12-16) `silver-palace-boss-combat-guide`·`silver-palace-beginner-progression-guide`·`silver-palace-combat-reactions-team-guide` 를 공식 탐정 실전 매뉴얼 I·II·공식 사이트·Prydwen·Game8·Tooltip.gg·Silver Palace Wiki/Codex·GachaDex·SilverPalaceTools·Silver Palace Meta·SilverPalace.life·SPBUILD 로 다시 대조해(실제 열람 2026-12-31 04:24~04:38 KST = 2026-12-30 19:24~19:38 UTC) 1.0 인게임 확인 기준으로 본문을 고치고 3편 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 18·20·21순위). 상세 근거는 `docs/244a-guide-recheck.md`.
> **245-A 갱신(2026-12-30 UTC 기록)**: 244-A 이후 TOP 10 최상위 4편(모두 lastmod 2026-12-16) `silver-palace-characters-free`·`silver-palace-boss-gate-guide`·`silver-palace-daily-vitality-farming-guide`·`silver-palace-endgame-hotel-guide` 를 공식 탐정 실전 매뉴얼 I·II·공식 사이트·공식 출시 FAQ·공식 뉴스 목록·Prydwen·Game8·Tooltip.gg·Silver Palace Wiki/Codex·GachaDex·SilverPalaceTools·Silver Palace Meta·SilverPalace.life·SPBUILD·AllThingsHow·SilverPalaceCalc·SilverPalaceBuild·Kaiden.gg·Hideout Guides·GM Treks 로 다시 대조해(실제 열람 2026-12-31 05:06~05:45 KST = 2026-12-30 20:06~20:45 UTC) 1.0 인게임 확인 기준으로 속성 저항 모델을 정정하고 4편 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다(→ 14·16·17·21순위). **2026-12-16 잔여 4편.** 상세 근거는 `docs/245a-guide-recheck.md`.
> **247-A 갱신(2026-12-31)**: 245-A 이후 남은 12-16 가이드 마지막 4편 `silver-palace-thinking-experiment-guide`·`silver-palace-party-synergy-guide`·`silver-palace-reroll-tier-guide`·`silver-palace-weapons-implements-guide` 를 공식 탐정 실전 매뉴얼 I·II·스튜디오 편지(12-19)·공식 사이트·공식 뉴스·Prydwen·Game8·Tooltip.gg·Silver Palace Meta·SilverPalace.life·StashGG·SilverPalaceLab·SilverPalaceCalc·게임조선·silpal.gg·silverpalacegame.wiki·GachaDex·SPBUILD·SilverPalaceTools 로 2026-12-31 에 다시 열어 대조하고, 1.0 인게임 확인(12-30)·12-19 우편 5성 선택 기준으로 본문을 정정해 4편 출처 `verified_at`·`updated_at` 을 2026-12-31 로 올렸습니다(→ 25~28순위). **2026-12-16 잔여 0편.** 상세 근거는 `docs/247a-guide-recheck.md`.

## 1. 실측 기준선

- `dist/sitemap.xml` **156 URL** · 그중 가이드 글 URL **87건**(가이드 28편 × 언어 3 `ko`/`en`/`zh-hant`) + `/guides/` 목록 3건.
- 가이드 28편의 `lastmod` = `guide_updated` = `max(updated_at, sources[].verified_at)` (`scripts/build.py::guide_updated`, 220-A).
  - **2026-12-15: 0편**(243-A) · **2026-12-16: 0편**(247-A 가 마지막 4편을 12-31 로 올림) · **2026-12-24: 3편** → **오래된 3편**(우선순위 1~3) · **2026-12-31: 4편**(247-A · 우선순위 25~28)
  - 2026-12-24: 3편(`genshin-starrail-wuwa-stamina-routine-guide` · `maplestory-weekly-boss-crystal-guide` · `lol-aram-mayhem-augment-guide`) → 우선순위 1~3 · 2026-12-31: 4편(247-A `silver-palace-party-synergy-guide`·`silver-palace-thinking-experiment-guide`·`silver-palace-weapons-implements-guide`·`silver-palace-reroll-tier-guide`) → 우선순위 25~28
  - 2026-12-30: 21편(240-A `silver-palace-equipment-build-guide` Prydwen·Game8 대조 · 234-A `gta-6-release-map-characters-guide` 공식 출처 재확인 · 237-A `silver-palace-district-exploration-guide` tooltip.gg 재집계 · 240-A `new-releases-2027` 공식 출처 재확인 · 241-A `silver-palace-gacha-pity-system-guide` 공식 서한·Prydwen·Game8 대조 · 241-A `silver-palace-reroll-banner-guide` 공식 서한·커뮤니티 재확인 · 242-A `silver-palace-world-detective-combat` 탐정 실전 매뉴얼·버전 일정표·스튜디오 서한 대조 · 242-A `silver-palace-launch-platform-checklist` 공식 환영 선물 우편 기한 정정 · 242-A `ananta-beginner-guide` Steam 상점 페이지·사전 예약 달성 보상 대조 · 241-A `ananta-nova-city-map-guide` 공식 사이트 지역 카드 대조 · 243-A `ananta-preregistration-guide` 새 카운터·마일스톤 보상 대조 · 243-A `ananta-characters-explained`·`silver-palace-team-attributes-stamina`·`ananta-combat-damage-basics` 실출처 재확인 · 244-A `silver-palace-boss-combat-guide` 1.0 인게임 확인 기준 정정 · 244-A `silver-palace-beginner-progression-guide` 실출처 재확인 · 244-A `silver-palace-combat-reactions-team-guide` 1.0 인게임 확인 기준 정정 · 245-A `silver-palace-characters-free` 1.0 인게임 확인 기준 속성 저항 정정 · 245-A `silver-palace-boss-gate-guide` 1.0 인게임 확인 기준 속성 저항 모델 정정 · 245-A `silver-palace-daily-vitality-farming-guide` 실출처 재확인·출처 URL 정정 · 245-A `silver-palace-endgame-hotel-guide` 1.0 인게임 확인 기준 속성 저항 정정) → 우선순위 4~24
- 같은 slug 의 `ko`/`en`/`zh-hant` URL 3개는 `lastmod` 가 모두 같습니다(불일치 0건 확인).
- 12-24 이후로 가이드 `updated_at`·출처 `verified_at` 이 갱신된 편은 **25편**(12-30 21편 + 12-31 4편)(2026-12-30: 240-A `silver-palace-equipment-build-guide` · 234-A `gta-6-release-map-characters-guide` · 237-A `silver-palace-district-exploration-guide` · 240-A `new-releases-2027` · 241-A `silver-palace-gacha-pity-system-guide` · `silver-palace-reroll-banner-guide` · `ananta-nova-city-map-guide` · 242-A `silver-palace-world-detective-combat` · `silver-palace-launch-platform-checklist` · `ananta-beginner-guide` · 243-A `ananta-preregistration-guide` · `ananta-characters-explained` · `silver-palace-team-attributes-stamina` · `ananta-combat-damage-basics` · 244-A `silver-palace-boss-combat-guide` · `silver-palace-beginner-progression-guide` · `silver-palace-combat-reactions-team-guide`)입니다 — 나머지 11편 중 7편은 `updated_at == published_at`(12-16 7편), 1편(`silver-palace-characters-free`)은 12-15 작성 → 12-16 갱신, 3편은 12-24 갱신(`updated_at == published_at`)입니다.
- 출처 합계 263곳(가이드당 2~20곳 · 247-A `silver-palace-thinking-experiment-guide` 12→14곳 · `silver-palace-party-synergy-guide` 11→14곳 · `silver-palace-weapons-implements-guide` 10→13곳 · `silver-palace-reroll-tier-guide` 10→11곳 · 243-A `ananta-preregistration-guide` 4→5곳 · 244-A `silver-palace-boss-combat-guide` 15→16곳 · `silver-palace-combat-reactions-team-guide` 7→8곳 · 245-A `silver-palace-characters-free` 5→6곳 · `silver-palace-boss-gate-guide` 19→20곳 · `silver-palace-endgame-hotel-guide` 13→14곳 — 245-A 는 3편에 1.0 인게임 확인 근거인 `Silver Palace Meta 전투 메커니즘 — 상태 효과 (2026-12-30 인게임 확인)` 를 추가). 공식 출처가 1곳뿐인 가이드가 7편이라, 재확인 때 공식 1차 출처부터 먼저 열어야 합니다.

## 2. 우선순위 규칙

1. **lastmod 오름차순**(오래된 것이 먼저).
2. 같은 날짜면 **출처 확인일(`verified_at`)이 오래된 편** 먼저(예: 12-16 lastmod 중 12-15 확인 출처가 섞인 4편을 앞에).
3. 그래도 같으면 **출처 수 많은 편** 먼저(확인할 곳이 많고 낡은 주장이 끼어 있을 여지가 큼).
4. 그다음 `slug` 사전순(결정론).
5. 각 가이드 안의 출처는 **공식(게임사·퍼블리셔·공식 공지/FAQ) → 트래커·커뮤니티(참고) → 자체 페이지(TIERQ)** 순으로 재확인합니다.

## 3. 재확인 절차(권장)

- 가이드 1편을 고를 때마다 ① `data/guides/<slug>.json` 의 `sources[]` 를 위 순서대로 열어 **본문 수치·날짜·이름이 지금도 맞는지** 확인 ② 바뀐 것이 없으면 `sources[].verified_at` 만 실제 확인일로 갱신하고 `updated_at` 도 그 날짜로 ③ 바뀐 것이 있으면 본문(`sections`·`faq`·`summary`)을 먼저 고친 뒤 같은 날짜로 갱신 ④ `python3 scripts/check_build.py` (0/0) + 관련 테스트 확인.
- **날짜만 올리지 않습니다** — 출처를 실제로 열어 근거를 확인한 날만 기록합니다.
- 공식 사이트가 막히거나(403·JS 전용) 확인이 불가하면 그 사실을 문서에 남기고 `verified_at` 을 올리지 않습니다.

## 4. 우선순위표 · 가이드별 출처 재확인 순서

### 우선순위표 (lastmod 오래된 순 · 동일 날짜는 출처 확인일이 오래된 순 → 출처 수 많은 순)

| 순위 | slug | 제목(ko) | lastmod | 출처 확인일 | 출처 | 공식 | 첫 재확인 출처(공식 우선) |
|---:|---|---|---|---|---:|---:|---|
| 1 | `genshin-starrail-wuwa-stamina-routine-guide` | 원신·스타레일·명조 일일 루틴 비교 | 2026-12-24 | 2026-12-24 | 18 | 13 | [HoYoverse 고객센터 — Effective Resin Management](https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management) |
| 2 | `maplestory-weekly-boss-crystal-guide` | 메이플스토리 주간 결정석 가이드 | 2026-12-24 | 2026-12-24 | 7 | 3 | [메이플스토리 공식 — 1.2.419 업데이트 안내 (2026-09-17, 보스 리워드 개편)](https://maplestory.nexon.com/news/update/813) |
| 3 | `lol-aram-mayhem-augment-guide` | 롤 증바람 증강 3택 선택법 | 2026-12-24 | 2026-12-24 | 6 | 3 | [Riot Games — 리그 오브 레전드 26.24 패치 노트 (한국어)](https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/) |
| 4 | `silver-palace-equipment-build-guide` | 실버 팰리스 장비 세팅 | 2026-12-30 | 2026-12-15, 2026-12-30 | 12 | 1 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 5 | `gta-6-release-map-characters-guide` | GTA 6 출시일·지도·주인공 | 2026-12-30 | 2026-12-15, 2026-12-30 | 9 | 5 | [록스타 게임즈 — Grand Theft Auto VI 공식 페이지](https://www.rockstargames.com/VI) |
| 6 | `silver-palace-district-exploration-guide` | 실버 팰리스 실버니아 탐험 | 2026-12-30 | 2026-12-15, 2026-12-30 | 9 | 1 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 7 | `new-releases-2027` | 2027년 신작 셋 비교 | 2026-12-30 | 2026-12-15, 2026-12-30 | 8 | 2 | [PR TIMES 2026-08-26 — 아난타 일정](https://prtimes.jp/main/html/rd/p/000000668.000071247.html) |
| 8 | `silver-palace-gacha-pity-system-guide` | 실버 팰리스 뽑기·천장 구조 | 2026-12-30 | 2026-12-15, 2026-12-30 | 8 | 3 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 9 | `silver-palace-reroll-banner-guide` | 실버 팰리스 리세마라 방법 | 2026-12-30 | 2026-12-15, 2026-12-30 | 8 | 3 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 10 | `silver-palace-boss-gate-guide` | 실버 팰리스 보스 12종·게이트 공략 | 2026-12-30 | 2026-12-30 | 20 | 3 | [엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의](https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220) |
| 11 | `silver-palace-boss-combat-guide` | 실버 팰리스 보스전 공략 | 2026-12-30 | 2026-12-30 | 16 | 3 | [엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의](https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220) |
| 12 | `silver-palace-daily-vitality-farming-guide` | 실버 팰리스 일일·주간 루틴 | 2026-12-30 | 2026-12-30 | 16 | 2 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 13 | `silver-palace-endgame-hotel-guide` | 실버 팰리스 엔드게임 공략 | 2026-12-30 | 2026-12-30 | 14 | 1 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 14 | `silver-palace-world-detective-combat` | 실버 팰리스 세계관·전투 시스템 | 2026-12-30 | 2026-12-30 | 10 | 8 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 15 | `silver-palace-beginner-progression-guide` | 실버 팰리스 초반 육성 루트 | 2026-12-30 | 2026-12-30 | 8 | 2 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 16 | `silver-palace-combat-reactions-team-guide` | 실버 팰리스 공명 반응·파티 가이드 | 2026-12-30 | 2026-12-30 | 8 | 1 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 17 | `silver-palace-characters-free` | 실버 팰리스 캐릭터 20명 | 2026-12-30 | 2026-12-30 | 6 | 3 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 18 | `silver-palace-launch-platform-checklist` | 실버 팰리스 출시·플랫폼 정리 | 2026-12-30 | 2026-12-30 | 6 | 5 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 19 | `ananta-beginner-guide` | 아난타 초보자 가이드 | 2026-12-30 | 2026-12-30 | 5 | 3 | [anantagame.com — 공식 사이트](https://www.anantagame.com/) |
| 20 | `ananta-preregistration-guide` | 아난타 사전예약 현황 | 2026-12-30 | 2026-12-30 | 5 | 3 | [anantagame.com — 공식 사이트](https://www.anantagame.com/) |
| 21 | `ananta-characters-explained` | 아난타 캐릭터 정리 | 2026-12-30 | 2026-12-30 | 4 | 2 | [anantagame.com — 캐릭터 탭](https://www.anantagame.com/) |
| 22 | `silver-palace-team-attributes-stamina` | 실버 팰리스 속성·파티·활력 기초 | 2026-12-30 | 2026-12-30 | 4 | 3 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 23 | `ananta-combat-damage-basics` | 아난타 전투 수치 기초 | 2026-12-30 | 2026-12-30 | 2 | 1 | [anantagame.com — 공식 사이트](https://www.anantagame.com/) |
| 24 | `ananta-nova-city-map-guide` | 아난타 노바시티 지도 | 2026-12-30 | 2026-12-30 | 2 | 2 | [PR TIMES 2026-08-26 — 총샤오 최초 공개](https://prtimes.jp/main/html/rd/p/000000668.000071247.html) |
| 25 | `silver-palace-party-synergy-guide` | 실버 팰리스 파티 조합 가이드 | 2026-12-31 | 2026-12-31 | 14 | 4 | [엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의](https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220) |
| 26 | `silver-palace-thinking-experiment-guide` | 실버 팰리스 사고 실험 공략 | 2026-12-31 | 2026-12-31 | 14 | 2 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |
| 27 | `silver-palace-weapons-implements-guide` | 실버 팰리스 무기·임플리먼트 우선순위 | 2026-12-31 | 2026-12-31 | 13 | 2 | [Prydwen.gg Motives 가이드 — 등급·정체성 패시브](https://www.prydwen.gg/silver-palace/guides/motives-guide) |
| 28 | `silver-palace-reroll-tier-guide` | 실버 팰리스 리세마라 우선순위 | 2026-12-31 | 2026-12-31 | 11 | 3 | [실버 팰리스 공식 사이트 (한국어)](https://silverpalace.elementagames.com/ko-kr/) |

### 가이드별 출처 재확인 순서
**1. `genshin-starrail-wuwa-stamina-routine-guide` — 원신·스타레일·명조 일일 루틴 비교** (lastmod 2026-12-24 · 출처 18곳, 공식 13곳)
1. [공식] HoYoverse 고객센터 — Effective Resin Management — https://support.hoyoverse.com/hc/en-us/articles/50333934832537-Effective-Resin-Management (확인 2026-12-24)
2. [공식] 원신 공식 — 4.7 업데이트 안내 (레진 상한 200) — https://genshin.hoyoverse.com/en/news/detail/123975 (확인 2026-12-24)
3. [공식] HoYoWiki — 원신 아이템·자원 (2970) — https://wiki.hoyolab.com/pc/genshin/entry/2970?lang=ko-kr (확인 2026-12-24)
4. [공식] 원신 공식 — 주간 도전 보상 안내 — https://genshin.hoyoverse.com/ko/news/detail/103907 (확인 2026-12-24)
5. [공식] HoYoWiki — 붕괴: 스타레일 개척력 (179) — https://wiki.hoyolab.com/pc/hsr/entry/179?lang=ko-kr (확인 2026-12-24)
6. [공식] 스타레일 공식 — 3.0 업데이트 안내 (개척력 상한 300) — https://hsr.hoyoverse.com/en-us/news/127987 (확인 2026-12-24)
   … 나머지 12곳은 `data/guides/genshin-starrail-wuwa-stamina-routine-guide.json` `sources[]` 원순서대로.

**2. `maplestory-weekly-boss-crystal-guide` — 메이플스토리 주간 결정석 가이드** (lastmod 2026-12-24 · 출처 7곳, 공식 3곳)
1. [공식] 메이플스토리 공식 — 1.2.419 업데이트 안내 (2026-09-17, 보스 리워드 개편) — https://maplestory.nexon.com/news/update/813 (확인 2026-12-24)
2. [공식] 메이플스토리 공식 — 1.2.420 업데이트 안내 (2026-10-22) — https://maplestory.nexon.com/news/update/815 (확인 2026-12-24)
3. [공식] 메이플스토리 공식 — 1.2.421 업데이트 안내 (2026-11-19, 결정 판매 제한) — https://maplestory.nexon.com/news/update/816 (확인 2026-12-24)
4. [참고] 나무위키 — 강렬한 힘의 결정 — https://namu.wiki/w/%EA%B0%95%EB%A0%AC%ED%95%9C%20%ED%9E%98%EC%9D%98%20%EA%B2%B0%EC%A0%95 (확인 2026-12-24)
5. [참고] 겜스닥 — 메이플스토리 주간 보스 결정석 — https://gamesdaq.com/info/g/%EB%A9%94%EC%9D%B4%ED%94%8C%EC%8A%A4%ED%86%A0%EB%A6%AC/guides/maple-weekly-boss-crystals (확인 2026-12-24)
6. [참고] 메이플스캐너 — 보스 결정석 — https://maplescanner.com/boss/crystal (확인 2026-12-24)
   … 나머지 1곳은 `data/guides/maplestory-weekly-boss-crystal-guide.json` `sources[]` 원순서대로.

**3. `lol-aram-mayhem-augment-guide` — 롤 증바람 증강 3택 선택법** (lastmod 2026-12-24 · 출처 6곳, 공식 3곳)
1. [공식] Riot Games — 리그 오브 레전드 26.24 패치 노트 (한국어) — https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/ (확인 2026-12-24)
2. [공식] Riot Games — League of Legends Patch 26.24 Notes (English) — https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/ (확인 2026-12-24)
3. [공식] League of Legends Wiki — ARAM: Mayhem/Augments — https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments (확인 2026-12-24)
4. [참고] 증바GG — 증바람 증강 도감 (패치 26.24, 한국 서버) — https://jeungba.gg/augments/ (확인 2026-12-24)
5. [참고] ARAM Mayhem — 아수라장 증강 목록 (26.24) — https://arammayhem.com/ko-kr/augments/ (확인 2026-12-24)
6. [자체] NEXA — 롤 증바람 증강 티어·3택 비교 (/lol/aram-augment-tier/) — https://goldmir-95.github.io/lol/aram-augment-tier/ (확인 2026-12-24)

**4. `silver-palace-equipment-build-guide` — 실버 팰리스 장비 세팅** (lastmod 2026-12-30 · 출처 12곳, 공식 1곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-15)
2. [참고] Prydwen.gg Implements 가이드 (2026-12-08) — 슬롯별 주능력치·강화 — https://www.prydwen.gg/silver-palace/guides/implements-guide (확인 2026-12-30)
3. [참고] Prydwen.gg Epiphanies 가이드 — 완성·부가 효과 규칙 — https://www.prydwen.gg/silver-palace/guides/epiphanies-guide (확인 2026-12-30)
4. [참고] Prydwen.gg Motives 가이드 — 등급·정체성 패시브 — https://www.prydwen.gg/silver-palace/guides/motives-guide (확인 2026-12-30)
5. [참고] Prydwen.gg 캐릭터 성장 가이드 — 레벨·메서드·장비 — https://www.prydwen.gg/silver-palace/guides/character-progression-guide (확인 2026-12-30)
6. [참고] Game8 전체 임플리먼트 목록 (2026-12-18 갱신) — 세트 효과·게이트 — https://game8.co/games/Silver-Palace/archives/651064 (확인 2026-12-30)
   … 나머지 6곳은 `data/guides/silver-palace-equipment-build-guide.json` `sources[]` 원순서대로.

**5. `gta-6-release-map-characters-guide` — GTA 6 출시일·지도·주인공** (lastmod 2026-12-30 · 출처 9곳, 공식 5곳)
1. [공식] 록스타 게임즈 — Grand Theft Auto VI 공식 페이지 — https://www.rockstargames.com/VI (확인 2026-12-30)
2. [공식] 록스타 게임즈 — Grand Theft Auto VI: Out Now (2026-11-19) — https://www.rockstargames.com/VI/out-now (확인 2026-12-30)
3. [공식] 테이크투 인터랙티브 — 출시 보도자료 (2026-11-19) — https://www.take2games.com/ir/news/grand-theft-auto-vi-now-available (확인 2026-12-30)
4. [공식] 테이크투 인터랙티브 — 예약 판매 보도자료 (2026-06-24) — https://www.take2games.com/ir/news/rockstar-games-announces-pre-orders-grand-theft-auto-vi (확인 2026-12-30)
5. [공식] 록스타 게임즈 — GTA 6 인물 소개 (제이슨·루시아·주변 인물) — https://www.rockstargames.com/VI/vice-city (확인 2026-12-30)
6. [참고] 플레이스테이션 — Grand Theft Auto VI 게임 페이지 — https://www.playstation.com/en-us/games/grand-theft-auto-vi/ (확인 2026-12-30)
   … 나머지 3곳은 `data/guides/gta-6-release-map-characters-guide.json` `sources[]` 원순서대로.

**6. `silver-palace-district-exploration-guide` — 실버 팰리스 실버니아 탐험** (lastmod 2026-12-30 · 출처 9곳, 공식 1곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-15)
2. [참고] Tooltip.gg 구역별 탐험 가이드 (2026-12-14 확인) — https://tooltip.gg/silver-palace/map/districts/ (확인 2026-12-30)
3. [참고] Tooltip.gg 퍼즐 8종 해법 — https://tooltip.gg/silver-palace/puzzles/ (확인 2026-12-30)
4. [참고] Tooltip.gg 상자 종류별 위치 — https://tooltip.gg/silver-palace/map/chests/ (확인 2026-12-30)
5. [참고] Game8 일일 과제 가이드 — 도시 순찰 스텝 — https://game8.co/games/Silver-Palace/archives/649906 (확인 2026-12-15)
6. [참고] Prydwen.gg 초보자 가이드 — https://www.prydwen.gg/silver-palace/guides/beginner-guide (확인 2026-12-15)
   … 나머지 3곳은 `data/guides/silver-palace-district-exploration-guide.json` `sources[]` 원순서대로.

**7. `new-releases-2027` — 2027년 신작 셋 비교** (lastmod 2026-12-30 · 출처 8곳, 공식 2곳)
1. [공식] PR TIMES 2026-08-26 — 아난타 일정 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html (확인 2026-12-30)
2. [공식] ded.net — 공식 사이트 — https://ded.net/en (확인 2026-12-30)
3. [참고] VGTimes 2026-08-25 — DED.NET 공개·CBT — https://vgtimes.com/gaming-news/165390-multiplayer-shooter-pubg-dednet-officially-announced.html (확인 2026-12-15)
4. [참고] IGN India 2026-11-11 — 2027 일정 — https://in.ign.com/ign-misc/276687/krafton-shares-updates-on-subnautica-2-and-pubg-dednet (확인 2026-12-15)
5. [참고] GameMeca 2026-11-10 — 크래프톤 실적·반응 — https://www.gamemeca.com/en/view.php?gid=1783260 (확인 2026-12-15)
6. [참고] palworldm.com — 공식 사이트 — https://palworldm.com/ko (확인 2026-12-30)
   … 나머지 2곳은 `data/guides/new-releases-2027.json` `sources[]` 원순서대로.

**8. `silver-palace-gacha-pity-system-guide` — 실버 팰리스 뽑기·천장 구조** (lastmod 2026-12-30 · 출처 8곳, 공식 3곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-15)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 실버 팰리스 공식 — 실버 스튜디오 서한 (2026-12-19) — 확률·천장 상세 — https://silverpalace.elementagames.com/en-us/newsDetail?id=376 (확인 2026-12-30)
4. [참고] Prydwen.gg 뽑기 가이드 (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/guides/gacha-guide (확인 2026-12-30)
5. [참고] Game8 뽑기 시스템 정리 — 확률·천장 (2026-12-19 갱신) — https://game8.co/games/Silver-Palace/archives/642523 (확인 2026-12-30)
6. [참고] GAMES.GG 뽑기 구조 — 탄환별 천장과 비용 — https://games.gg/silver-palace/guides/silver-palace-gacha-system/ (확인 2026-12-30)
   … 나머지 2곳은 `data/guides/silver-palace-gacha-pity-system-guide.json` `sources[]` 원순서대로.

**9. `silver-palace-reroll-banner-guide` — 실버 팰리스 리세마라 방법** (lastmod 2026-12-30 · 출처 8곳, 공식 3곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-15)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 실버 팰리스 공식 — 실버 스튜디오 서한 (2026-12-19) — 확률·천장 상세 — https://silverpalace.elementagames.com/en-us/newsDetail?id=376 (확인 2026-12-30)
4. [참고] Prydwen — Silver Palace Reroll Guide (2026-12-28) — https://www.prydwen.gg/silver-palace/guides/reroll-guide (확인 2026-12-30)
5. [참고] 神ゲー攻略 — リセマラ当たりランキング (2026-12-30 갱신) — https://kamigame.jp/silverpalace/page/453277237081309764.html (확인 2026-12-30)
6. [참고] SPGG — ガチャ・天井・リセマラ解説 (2026-12-12, 12-14 갱신) — https://silpal.gg/ja/guides/spgg/gacha-pity-reroll/ (확인 2026-12-30)
   … 나머지 2곳은 `data/guides/silver-palace-reroll-banner-guide.json` `sources[]` 원순서대로.

**10. `silver-palace-boss-gate-guide` — 실버 팰리스 보스 12종·게이트 공략** (lastmod 2026-12-30 · 출처 20곳, 공식 3곳)
1. [공식] 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 (확인 2026-12-30)
2. [공식] 엘리멘타 「탐정 실전 매뉴얼 II」 (2026-12-12) — 노랑·빨강·파랑 신호 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236 (확인 2026-12-30)
3. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
4. [참고] Tooltip.gg 게이트 목록 — 임플리먼트 정비 8종 — https://tooltip.gg/silver-palace/gauntlets/ (확인 2026-12-30)
5. [참고] Tooltip.gg 게이트·보상 정리 — 사건 회고 두 보스와 재료 — https://tooltip.gg/silver-palace/gauntlets/ (확인 2026-12-30)
6. [참고] Prydwen.gg Implements 가이드 (2026-12-08) — 슬롯별 주능력치·강화 — https://www.prydwen.gg/silver-palace/guides/implements-guide (확인 2026-12-30)
… 나머지 14곳은 `data/guides/silver-palace-boss-gate-guide.json` `sources[]` 원순서대로.

**11. `silver-palace-boss-combat-guide` — 실버 팰리스 보스전 공략** (lastmod 2026-12-30 · 출처 16곳, 공식 3곳)
1. [공식] 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 (확인 2026-12-30)
2. [공식] 엘리멘타 「탐정 실전 매뉴얼 II」 (2026-12-12) — 노랑·빨강·파랑 신호 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236 (확인 2026-12-30)
3. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
4. [참고] Prydwen.gg 게임 모드 가이드 — 사건 회고 구조 — https://www.prydwen.gg/silver-palace/guides/game-modes-guide (확인 2026-12-30)
5. [참고] Game8 일일·주간 과제 가이드 — 사건 회고 주 3회·활력 60 — https://game8.co/games/Silver-Palace/archives/649906 (확인 2026-12-30)
6. [참고] Tooltip.gg 게이트·보상 정리 — 사건 회고 두 보스와 재료 — https://tooltip.gg/silver-palace/gauntlets/ (확인 2026-12-30)
   … 나머지 10곳은 `data/guides/silver-palace-boss-combat-guide.json` `sources[]` 원순서대로.

**12. `silver-palace-daily-vitality-farming-guide` — 실버 팰리스 일일·주간 루틴** (lastmod 2026-12-30 · 출처 16곳, 공식 2곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 공지·뉴스 목록 — 1.0 업데이트 — https://silverpalace.elementagames.com/ko-kr/news (확인 2026-12-30)
3. [참고] Game8 실버 팰리스 초보자 가이드 (2026-12-29 갱신) — https://game8.co/games/Silver-Palace/archives/648851 (확인 2026-12-30)
4. [참고] Game8 일일·주간 과제 가이드 — 사건 회고 주 3회·활력 60 — https://game8.co/games/Silver-Palace/archives/649906 (확인 2026-12-30)
5. [참고] Game8 일일 과제 가이드 — 도시 순찰 스텝 — https://game8.co/games/Silver-Palace/archives/649906 (확인 2026-12-30)
6. [참고] AllThingsHow 활력 가이드 — 게이트 30활력·하루 150 소모 (2026-12-17) — https://allthings.how/silver-palace-vitality-guide-what-to-spend-it-on-and-the-daily-routine-agenda/ (확인 2026-12-30)
… 나머지 10곳은 `data/guides/silver-palace-daily-vitality-farming-guide.json` `sources[]` 원순서대로.

**13. `silver-palace-endgame-hotel-guide` — 실버 팰리스 엔드게임 공략** (lastmod 2026-12-30 · 출처 14곳, 공식 1곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [참고] Tooltip.gg — 엔드게임 모드와 힐베르트 호텔 보상 (2026-12-30 갱신) — https://tooltip.gg/silver-palace/guides/endgame/ (확인 2026-12-30)
3. [참고] Tooltip.gg — 게이트·사건 회고 보상표 — https://tooltip.gg/silver-palace/gauntlets/ (확인 2026-12-30)
4. [참고] SilverPalace.life — 힐베르트 호텔 난이도·보상 DB (2026-12-26 갱신) — https://silverpalace.life/database/hotel/ (확인 2026-12-30)
5. [참고] SilverPalace.life — 게이트·사건 회고 보상 DB (2026-12-17 갱신) — https://silverpalace.life/database/gauntlets/ (확인 2026-12-30)
6. [참고] GachaDex — 힐베르트 호텔 주간 메리트 사다리 — https://www.gachadex.gg/silver-palace/guides/hilberts-hotel/ (확인 2026-12-30)
… 나머지 8곳은 `data/guides/silver-palace-endgame-hotel-guide.json` `sources[]` 원순서대로.

**14. `silver-palace-world-detective-combat` — 실버 팰리스 세계관·전투 시스템** (lastmod 2026-12-30 · 출처 10곳, 공식 8곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 공식 공지·뉴스 목록 — https://silverpalace.elementagames.com/ko-kr/news (확인 2026-12-30)
4. [참고] ZDNet 코리아 2026-12-14 출시 보도 — https://zdnet.co.kr/view/?no=20261214165215 (확인 2026-12-30)
5. [참고] 비즈트리뷴 2026-12-14 출시 보도 — https://biztribune.co.kr/news/articleView.html?idxno=364309 (확인 2026-12-30)
6. [공식] 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 (확인 2026-12-30)
7. [공식] 엘리멘타 「탐정 실전 매뉴얼 II」 (2026-12-12) — 노랑·빨강·파랑 신호 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236 (확인 2026-12-30)
8. [공식] 공식 「개미의 복수」 기간 한정 공연 오프닝 (2026-12-14) — 신데렐라 픽업 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=258 (확인 2026-12-30)
9. [공식] 공식 버전 일정표 (2026-12-12) — 1.0·1월 4일·1월 25일 일정 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=210 (확인 2026-12-30)
10. [공식] 실버 팰리스 공식 — 실버 스튜디오 서한 (2026-12-19) — 확률·천장 상세 — https://silverpalace.elementagames.com/en-us/newsDetail?id=376 (확인 2026-12-30)

**15. `silver-palace-beginner-progression-guide` — 실버 팰리스 초반 육성 루트** (lastmod 2026-12-30 · 출처 8곳, 공식 2곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [참고] Prydwen.gg 초보자 가이드 (2026-12-11 갱신) — https://www.prydwen.gg/silver-palace/guides/beginner-guide (확인 2026-12-30)
4. [참고] Prydwen.gg 팁 & 트릭 — 활력·파밍 우선순위 — https://www.prydwen.gg/silver-palace/guides/tips-tricks (확인 2026-12-30)
5. [참고] Game8 실버 팰리스 초보자 가이드 (2026-12-15 갱신) — https://game8.co/games/Silver-Palace/archives/648851 (확인 2026-12-30)
6. [참고] Game8 일일 과제 가이드 — 도시 순찰 스텝 — https://game8.co/games/Silver-Palace/archives/649906 (확인 2026-12-30)
   … 나머지 2곳은 `data/guides/silver-palace-beginner-progression-guide.json` `sources[]` 원순서대로.

**16. `silver-palace-combat-reactions-team-guide` — 실버 팰리스 공명 반응·파티 가이드** (lastmod 2026-12-30 · 출처 8곳, 공식 1곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [참고] Silver Palace Meta 전투 시스템 — 스턴·처형·공명 (2026-12-30 인게임 확인) — https://www.silverpalacemeta.com/guides/combat (확인 2026-12-30)
3. [참고] Prydwen.gg 전투 시스템 — 공명·스턴·처형 — https://www.prydwen.gg/silver-palace/guides/combat-system (확인 2026-12-30)
4. [참고] Prydwen.gg 팀 편성 가이드 — https://www.prydwen.gg/silver-palace/guides/team-building-guide (확인 2026-12-30)
5. [참고] silverpalacemeta 공명 시스템 정리 — https://www.silverpalacemeta.com/guides/resonance (확인 2026-12-30)
6. [참고] silverpalacemeta 무과금 팀 7종 — https://www.silverpalacemeta.com/guides/team-building (확인 2026-12-30)
   … 나머지 2곳은 `data/guides/silver-palace-combat-reactions-team-guide.json` `sources[]` 원순서대로.

**17. `silver-palace-characters-free` — 실버 팰리스 캐릭터 20명** (lastmod 2026-12-30 · 출처 6곳, 공식 3곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 공식 공지·뉴스 목록 (1.0 업데이트·버전 일정) — https://silverpalace.elementagames.com/ko-kr/news (확인 2026-12-30)
4. [참고] Prydwen.gg 실버 팰리스 캐릭터 DB (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/characters (확인 2026-12-30)
5. [참고] 실팰지지 SPGG 한국어·영어 이름 대조표 — https://silpal.gg/ko/characters/ (확인 2026-12-30)
6. [참고] Silver Palace Meta 전투 메커니즘 — 상태 효과 (2026-12-30 인게임 확인) — https://www.silverpalacemeta.com/guides/combat-mechanics (확인 2026-12-30)

**18. `silver-palace-launch-platform-checklist` — 실버 팰리스 출시·플랫폼 정리** (lastmod 2026-12-30 · 출처 6곳, 공식 5곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 정식 출시 FAQ — 사양·서버·계정·이벤트 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 공식 쿠폰 교환 코드 페이지 — https://silverpalace.elementagames.com/special/gift/ (확인 2026-12-30)
4. [공식] 공식 영문 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/en-us/newsDetail?id=244 (확인 2026-12-30)
5. [참고] ZDNet 코리아 2026-12-14 출시 보도 — 사전예약 3,500만 — https://zdnet.co.kr/view/?no=20261214165215 (확인 2026-12-30)
6. [공식] 공식 「탐정님께 드리는 환영 선물」 (2026-12-14) — 출시 기념 우편 3일 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=318 (확인 2026-12-30)

**19. `ananta-beginner-guide` — 아난타 초보자 가이드** (lastmod 2026-12-30 · 출처 5곳, 공식 3곳)
1. [공식] anantagame.com — 공식 사이트 — https://www.anantagame.com/ (확인 2026-12-30)
2. [공식] PR TIMES 2026-08-26 — 2027-01-15 발표 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html (확인 2026-12-30)
3. [공식] Steam — app 4814120 — https://store.steampowered.com/app/4814120/ (확인 2026-12-30)
4. [참고] NetEase Q3 2026 실적 — 일정 재확인 — https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd (확인 2026-12-30)
5. [참고] Gamers Together 2026-11-09 — 과금 구조 보도 — https://gamerstogether.cz/en/ananta-characters/ (확인 2026-12-30)

**20. `ananta-preregistration-guide` — 아난타 사전예약 현황** (lastmod 2026-12-30 · 출처 5곳, 공식 3곳)
1. [공식] anantagame.com — 공식 사이트 — https://www.anantagame.com/ (확인 2026-12-30)
2. [공식] PR TIMES 2026-08-26 — 1,700만·110개국 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html (확인 2026-12-30)
3. [공식] Steam — app 4814120 — https://store.steampowered.com/app/4814120/ (확인 2026-12-30)
4. [참고] NetEase Q3 2026 실적 — https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd (확인 2026-12-30)
5. [참고] PocketGamer.biz — 사전예약 1,700만 돌파 시점 보도 — https://www.pocketgamer.biz/ananta-sets-january-2027-launch-date-as-pre-registration-passes-17m/ (확인 2026-12-30)

**21. `ananta-characters-explained` — 아난타 캐릭터 정리** (lastmod 2026-12-30 · 출처 4곳, 공식 2곳)
1. [공식] anantagame.com — 캐릭터 탭 — https://www.anantagame.com/ (확인 2026-12-30)
2. [공식] PR TIMES 2026-08-26 — 캐릭터·도시 공개 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html (확인 2026-12-30)
3. [참고] Gamers Together 2026-11-09 — 캐릭터 정리 — https://gamerstogether.cz/en/ananta-characters/ (확인 2026-12-30)
4. [참고] Wikipedia — ANANTA — https://en.wikipedia.org/wiki/ANANTA (확인 2026-12-30)

**22. `silver-palace-team-attributes-stamina` — 실버 팰리스 속성·파티·활력 기초** (lastmod 2026-12-30 · 출처 4곳, 공식 3곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-30)
2. [공식] 공식 정식 출시 FAQ (2026-12-11) — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246 (확인 2026-12-30)
3. [공식] 공식 공지·뉴스 목록 — 1.0 업데이트 — https://silverpalace.elementagames.com/ko-kr/news (확인 2026-12-30)
4. [참고] ZDNet 코리아 2026-12-14 출시 보도 — 5성 신시아 2세·146회 상당 재화 — https://zdnet.co.kr/view/?no=20261214165215 (확인 2026-12-30)

**23. `ananta-combat-damage-basics` — 아난타 전투 수치 기초** (lastmod 2026-12-30 · 출처 2곳, 공식 1곳)
1. [자체] NEXA 계산기 — 계산식 페이지 — https://goldmir-95.github.io/ko/ananta/tools/calculator/ (확인 2026-12-30)
2. [공식] anantagame.com — 공식 사이트 — https://www.anantagame.com/ (확인 2026-12-30)

**24. `ananta-nova-city-map-guide` — 아난타 노바시티 지도** (lastmod 2026-12-30 · 출처 2곳, 공식 2곳)
1. [공식] PR TIMES 2026-08-26 — 총샤오 최초 공개 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html (확인 2026-12-30)
2. [공식] anantagame.com — 공식 사이트 — https://www.anantagame.com/ (확인 2026-12-30)

**25. `silver-palace-party-synergy-guide` — 실버 팰리스 파티 조합 가이드** (lastmod 2026-12-31 · 출처 14곳, 공식 4곳)
1. [공식] 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 (확인 2026-12-31)
2. [공식] 공식 「탐정 실전 매뉴얼 II」 (2026-12-12) — 황색 패링·적색 회피·청색 끊기·파트너 역할 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236 (확인 2026-12-31)
3. [참고] Prydwen.gg 전투 시스템 — 공명·스턴·처형 — https://www.prydwen.gg/silver-palace/guides/combat-system (확인 2026-12-31)
4. [참고] Prydwen.gg 팀 편성 가이드 — https://www.prydwen.gg/silver-palace/guides/team-building-guide (확인 2026-12-31)
5. [참고] Silver Palace Codex 스턴·처형 가이드 (silverpalaces.wiki · 2026-12-11 — CBT2 시기 서술, 처형 파티 버프·약화 서술은 1.0 확인과 충돌) — https://silverpalaces.wiki/guides/silver-palace-stun-execution-guide (확인 2026-12-31)
6. [참고] Game8 최고 조합 가이드 (2026-12-23 갱신) — https://game8.co/games/Silver-Palace/archives/649902 (확인 2026-12-31)
7. [참고] Silver Palace Tools 캐릭터 빌드 가이드 (2026-12-30 업데이트) — 스킬 우선순위·추천 파티 — https://silverpalacetools.com/ko/characters/detective (확인 2026-12-31)
8. [참고] Silver Palace Meta 팀 빌딩 — 무과금 팀 7종 (2026-12-14 확인) — https://www.silverpalacemeta.com/guides/team-building (확인 2026-12-31)
9. [참고] Silver Palace Meta 장비 시스템 — 촉매 파워 한도 (Equipment & Gear) — https://www.silverpalacemeta.com/guides/equipment (확인 2026-12-31)
10. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-31)
11. [참고] Prydwen.gg 실버 팰리스 캐릭터 DB (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/characters/ (확인 2026-12-31)
12. [참고] Silver Palace Meta — 전투 시스템 (2026-12-30 인게임 확인) — 처형은 파티 버프 없음·약화는 호텔 전용 — https://www.silverpalacemeta.com/guides/combat (확인 2026-12-31)
13. [참고] Silver Palace Meta — 전투 메커니즘 (2026-12-30 인게임 확인) — 전 속성 동일 저항·스턴 게이지 4,500/2,250 — https://www.silverpalacemeta.com/guides/combat-mechanics (확인 2026-12-31)
14. [공식] 실버 팰리스 공식 스튜디오 편지 (2026-12-19) — [조수 이력서 모음집·5성]·[무심한 수수께끼 모음집·5성] 우편 지급 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378 (확인 2026-12-31)

**26. `silver-palace-thinking-experiment-guide` — 실버 팰리스 사고 실험 공략** (lastmod 2026-12-31 · 출처 14곳, 공식 2곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-31)
2. [참고] Silver Palace Meta 사고 실험 가이드 — 방·별·브레인스톰 — https://www.silverpalacemeta.com/guides/thought-experiment (확인 2026-12-31)
3. [참고] SilverPalace.life — 사고 실험 방·보상 DB (2026-12-17 갱신) — https://silverpalace.life/database/thought-experiment/ (확인 2026-12-31)
4. [참고] Silver Palace Meta — 엔드게임 모드 가이드 — https://www.silverpalacemeta.com/guides/endgame (확인 2026-12-31)
5. [참고] Tooltip.gg — 레벨링 비용·레벨 상한 (2026-12-26 갱신) — https://tooltip.gg/silver-palace/guides/leveling/ (확인 2026-12-31)
6. [참고] Silver Palace Meta — 캐릭터 성장 비용 계산기 (2026-12-14 확인) — https://www.silverpalacemeta.com/character-planner (확인 2026-12-31)
7. [참고] Silver Palace Wiki Vietnam — 캐릭터 성장 (2026-12-14 갱신) — https://silverpalacewikivietnam.com/en/guides/character-progression (확인 2026-12-31)
8. [참고] Tooltip.gg — 엔드게임 모드와 힐베르트 호텔 보상 (2026-12-30 갱신) — https://tooltip.gg/silver-palace/guides/endgame/ (확인 2026-12-31)
9. [참고] Prydwen — 실버 팰리스 게임 모드 가이드 (2026-12-08) — https://www.prydwen.gg/silver-palace/guides/game-modes-guide (확인 2026-12-31)
10. [참고] GachaDex — 사고 실험 가이드 (2026-10-18 갱신 · 출시 전 관측 — 해금·내성 수치는 베타 값) — https://www.gachadex.gg/silver-palace/guides/thought-experiment/ (확인 2026-12-31)
11. [참고] Silver Palace Wiki — 사고 실험 가이드 (CBT2 관측) — https://silverpalacegame.wiki/guides/thought-experiment-guide/ (확인 2026-12-31)
12. [참고] Prydwen.gg 실버 팰리스 캐릭터 DB (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/characters/ (확인 2026-12-31)
13. [공식] 실버 팰리스 공식 스튜디오 편지 (2026-12-19) — [조수 이력서 모음집·5성]·[무심한 수수께끼 모음집·5성] 우편 지급 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378 (확인 2026-12-31)
14. [참고] Silver Palace Meta — 전투 메커니즘 (2026-12-30 인게임 확인) — 전 속성 동일 저항·스턴 게이지·약화는 호텔 전용 — https://www.silverpalacemeta.com/guides/combat-mechanics (확인 2026-12-31)

**27. `silver-palace-weapons-implements-guide` — 실버 팰리스 무기·임플리먼트 우선순위** (lastmod 2026-12-31 · 출처 13곳, 공식 2곳)
1. [참고] Prydwen.gg Motives 가이드 — 등급·정체성 패시브 — https://www.prydwen.gg/silver-palace/guides/motives-guide (확인 2026-12-31)
2. [참고] Game8 모티브 획득·천장 (The Furious Speed Mystery 페이지 · 2026-12-20 갱신 — 5성 80회·4성 10회) — https://game8.co/games/Silver-Palace/archives/651005 (확인 2026-12-31)
3. [참고] Prydwen.gg Implements 가이드 (2026-12-08) — 슬롯별 주능력치·강화 — https://www.prydwen.gg/silver-palace/guides/implements-guide (확인 2026-12-31)
4. [참고] Game8 전체 임플리먼트 목록 (2026-12-18 갱신) — 세트 효과·게이트 — https://game8.co/games/Silver-Palace/archives/651064 (확인 2026-12-31)
5. [참고] Prydwen.gg 캐릭터 성장 가이드 — 레벨·메서드·장비 — https://www.prydwen.gg/silver-palace/guides/character-progression-guide (확인 2026-12-31)
6. [참고] Silver Palace Tools 캐릭터 빌드 가이드 (2026-12-30 업데이트) — 스킬 우선순위·추천 파티 — https://silverpalacetools.com/ko/characters (확인 2026-12-31)
7. [참고] Prydwen.gg 팀 편성 가이드 (2026-12-19 갱신) — https://www.prydwen.gg/silver-palace/guides/team-building-guide (확인 2026-12-31)
8. [참고] Game8 최고 조합 가이드 (2026-12-23 갱신) — https://game8.co/games/Silver-Palace/archives/649902 (확인 2026-12-31)
9. [참고] Prydwen.gg 뽑기 가이드 (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/guides/gacha-guide (확인 2026-12-31)
10. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-31)
11. [공식] 실버 팰리스 공식 스튜디오 편지 (2026-12-19) — [조수 이력서 모음집·5성]·[무심한 수수께끼 모음집·5성] 우편 지급 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378 (확인 2026-12-31)
12. [참고] Silver Palace Meta — 전투 메커니즘 (2026-12-30 인게임 확인) — 전 속성 동일 저항·처형은 파티 버프 없음 — https://www.silverpalacemeta.com/guides/combat-mechanics (확인 2026-12-31)
13. [참고] Silver Palace Meta — 촉매 21종 목록 (2026-12-18 갱신) — https://www.silverpalacemeta.com/catalysts (확인 2026-12-31)

**28. `silver-palace-reroll-tier-guide` — 실버 팰리스 리세마라 우선순위** (lastmod 2026-12-31 · 출처 11곳, 공식 3곳)
1. [공식] 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ (확인 2026-12-31)
2. [공식] 공식 공지·뉴스 목록 — https://silverpalace.elementagames.com/ko-kr/news (확인 2026-12-31)
3. [참고] Prydwen.gg 리세마라 가이드 (2026-12-28 갱신) — https://www.prydwen.gg/silver-palace/guides/reroll-guide (확인 2026-12-31)
4. [참고] StashGG 리세마라 가이드 — 리세 목표·무료 캐릭터 (2026-12-22 갱신) — https://stashgg.com/silver-palace/guides/reroll/ (확인 2026-12-31)
5. [참고] Tooltip.gg 리세마라 가이드 (2026-12-30 갱신) — 12-19 우편 5성 선택 반영 — https://tooltip.gg/silver-palace/guides/reroll/ (확인 2026-12-31)
6. [참고] 실팰지지 SPGG 리세마라·데뷔 공연 (한국어, 2026-12-14) — https://silpal.gg/ko/reroll/ (확인 2026-12-31)
7. [참고] Silver Palace Lab 리세마라·소요 시간·티어 (2026-12-20 검수 · 12-19 5성 선물 반영) — https://silverpalacelab.com/ko/reroll-guide/ (확인 2026-12-31)
8. [참고] Silver Palace Calc 리세마라 실측·초보자 50연 파티 (2026-12-15 갱신) — https://silverpalacecalc.com/ko/guides/reroll-guide-best-starter-teams/ (확인 2026-12-31)
9. [참고] Game8 리세마라 티어·가이드 (2026-12-23 갱신) — https://game8.co/games/Silver-Palace/archives/647338 (확인 2026-12-31)
10. [참고] 게임조선 2026-12-15 — 통상 5성 뽑기 우선순위 — https://www.gamechosun.co.kr/webzine/article/view.php?no=229093 (확인 2026-12-31)
11. [공식] 실버 팰리스 공식 스튜디오 편지 (2026-12-19) — [조수 이력서 모음집·5성]·[무심한 수수께끼 모음집·5성] 우편 지급·공식 확률·천장 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=378 (확인 2026-12-31)
