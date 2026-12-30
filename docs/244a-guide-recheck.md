# 244-A — 아난타 허브 사전예약 동기화 + `12-16` TOP 3 가이드 실출처 대조

> 244-A · 2026-12-30 UTC 기록 (실제 열람 2026-12-31 04:24~04:38 KST = 2026-12-30 19:24~19:38 UTC) · 기준 `origin/source` `cf76d7f472eeb206ca79ca43e8dfead34b618b27` (PR #415 243-A 병합·실배포 완료)
> 작업 브랜치 `feat/244a-ananta-hub-sync-and-1216-top3` · 워크트리 `work/tierq-244a-wt`
> **날짜 기준**: 실제 열람은 2026-12-31 04:24~04:38 KST(= 2026-12-30 19:24~19:38 UTC)지만, `scripts/build.py` 의 `build_date` 가 UTC 날짜(`datetime.now(timezone.utc)`)이고 `_real_lastmod = min(max(날짜), build_date)` · 066-G(dateModified ↔ sitemap lastmod 일치) 게이트 때문에 UTC 기준일 **2026-12-30** 을 `verified_at`·`updated_at` 으로 채택했다(날짜 날조 0).
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처는 날짜를 올리지 않는다.

## 1. 결과 요약

### Queue 1 — 아난타 허브 사전예약 동기화 (`data/games/ananta/*`)

| 항목 | 이전(허브) | 공식 사이트 재확인(2026-12-31 04:25 KST = 2026-12-30 19:25 UTC, 브라우저 DOM) | 조치 |
|---|---|---|---|
| 사전예약 카운터 | 26,450,491명 · 2026-11-09T04:28:00Z · 출처 `ananta.evergamer.com` | **34,313,774명** · 2026-12-30T19:25:00Z · 출처 `https://www.anantagame.com/` (`.reserve-number-left` `34,31` + `.reserve-number-right` `3,774`) | `game_meta.preregistration.count/as_of/source_url` · `home.hero.specs[prereg]` · `prep` 체크리스트 문구 · `facts[prereg]` 3언어 교체 |
| 마일스톤 | 4단계(15M·20M·25M 달성/30M 미달), 보상 전부 `not_announced` | 공식 **Pre-Registration Milestones 6단계**: 15,000,000 → `10K Golvent` · 20,000,000 → `10 Clothing Dye` · 25,000,000 → `1 Profile Card` · 30,000,000 → `100 Jillion Vouchers` · 35,000,000 → `Character Outfit` · SNS 7,000,000 → `1 Car Paint Selector`. 타임라인 클래스 `active` 15M~30M · 35M 비활성, 보상 4종 `is-active` · Character Outfit `is-unlocked` · SNS 달성 표시 미렌더 | `game_meta.preregistration.milestones` 6행(5개 예약 목표 + `kind: social_followers`) · `note` 3언어 · `home.prep` 문구 |
| 링크 | `rail.links` "공식 사전예약 카운터" → `ananta.evergamer.com`(2026-12-31 확인 시 `mgn.gg` 리다이렉트) | 공식 사이트 `anantagame.com` 으로 교체 | `home.rail.links` URL 교체 |
| 히스토리 | 17,000,000(2026-08-26) 1건 | 17,000,000(2026-08-26, 110개국) + 26,450,491(2026-11-09, 이전 카운터·리다이렉트 안내) 보존 | `game_meta.preregistration.history` 2건 |
| 소식 | editorial 2026-11-09(26.45M)·Steam 2026-11-30(27.5M) 만 존재 | 2026-12-30T19:25:00Z editorial 소식 추가(3언어) — 34,313,774명·마일스톤 6단계 | `updates.json` `items[1]` 에 삽입(Steam 뉴스 `items[0]` 유지) |
| 가이드 안내 | `ananta-preregistration-guide` `how-to-verify` 3번 문단 "허브는 2026-11-09 값(26,450,491명), 갱신 때 맞춥니다" | 허브도 같은 공식 카운터 34,313,774명(2026-12-31 04:25 KST)·마일스톤 6단계로 갱신 — 03:31 KST 값과 수백 명 차이 가능 안내(3언어) | 문단 교체 |

→ 허브↔가이드 사전예약 수치 불일치 해소. `data/games/ananta/home.json`·`game_meta.json` `updated_at` → 2026-12-30 (UTC 기준일, 빌드 캡과 일치).

### Queue 2 — `12-16` TOP 3 가이드 실출처 대조 (`docs/229a` TOP 10 최상위 3편)

| 순위(244-A 전) | slug | 다시 연 출처 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `silver-palace-boss-combat-guide` | 공식 「탐정 실전 매뉴얼 I」(220)·「II」(236)·공식 사이트(ko-kr, 브라우저) · Prydwen 게임 모드 · Game8 649906 · Tooltip.gg 게이틀릿 · Silver Palace Wiki(12-22) · Silver Palace Codex 보스/스턴처형(12-15) · GachaDex(10-24) · SilverPalaceTools(12-17) · Silver Palace Meta 사고 실험·적 DB·전투(12-30 인게임 확인) · SilverPalace.life 게이틀릿(12-17) | **정정 9건**(Execution 파티 버프 없음·약화는 호텔 전용 · 1.0 속성 저항 전 속성 동일 · 사고 실험 해금 2막 3절 「모두 밝혀지다」 등) + 1.0 인게임 확인 note·FAQ·표 갱신 | 16곳 `verified_at` 2026-12-30(신규 1곳 포함) · `updated_at` 2026-12-30 → lastmod **2026-12-30** (18순위) |
| 2 | `silver-palace-beginner-progression-guide` | 공식 사이트(ko-kr, 브라우저) · 공식 정식 출시 FAQ(246) · Prydwen 초보자(12-28)·팁&트릭(12-28) · Game8 초보자(12-29)·일일(12-19) · SilverPalace.life 단계 계획(12-17) · SPBUILD 초보자(12-14) | **확인 + 갱신 3건**(활력 리필 가격·횟수 1~2회 60·3회부터 120·하루 6회 · 도시 순찰 일일 과제 누락 2개(재료 3개 수집 20·소모품 1회 사용 20) 추가 · 100스텝 보상 50결정 참고값) | 8곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (20순위) |
| 3 | `silver-palace-combat-reactions-team-guide` | 공식 사이트(ko-kr, 브라우저) · Silver Palace Meta 전투 시스템(12-30 인게임 확인)·전투 메커니즘(12-30)·공명(12-30)·무과금 팀(12-14) · Prydwen 전투 시스템(12-11)·팀 편성(12-19) · Game8 최고 조합(12-23) | **정정 6건**(Execution 파티 버프 없음 · 약화 → 처형 뒤 교대 · 공명 게이지 비감소 교정 · 저항 차등 없음 · 매뉴얼 이름 교정 · 출처 라벨 교정) + 전투 메커니즘 소스 1곳 추가 | 8곳 `verified_at` 2026-12-30(신규 1곳 포함) · `updated_at` 2026-12-30 → lastmod **2026-12-30** (21순위) |

→ 분포: **2026-12-15 0편 · 2026-12-16 8편 · 2026-12-24 3편 · 2026-12-30 17편**. 출처 합계 249→**251곳**(`silver-palace-boss-combat-guide` 15→16 · `silver-palace-combat-reactions-team-guide` 7→8).
→ 새 TOP 10: 1~8순위 = 12-16 8편(`silver-palace-characters-free` 1위 → `silver-palace-weapons-implements-guide` 8위), 9~10순위 = 12-24 2편(`genshin-starrail-wuwa-stamina-routine-guide` · `maplestory-weekly-boss-crystal-guide`), 11순위 = `lol-aram-mayhem-augment-guide`.
→ 242-A·243-A 12-30 14편 + 244-A 3편 = 12-30 17편(12~28순위).

---

## 2. 1순위 `silver-palace-boss-combat-guide` — 실버 팰리스 보스전 공략

### 2.1 실제로 열어 확인한 출처 (16곳 전부 2026-12-30 갱신)

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220` (공식 「탐정 실전 매뉴얼 I」) | 2026-12-11 | 스턴 게이지·취약(최대 150%)·처형(Stunned 적만, 취약 배율이 클수록 피해 증가)·공명 7종·기습기(리액터 에너지 가득 시 교대) — 정의 **일치**. **처형이 파티 전체 버프를 준다는 문장 없음** |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=236` (공식 「탐정 실전 매뉴얼 II」) | 2026-12-12 | 노랑 패링·빨강 회피(패링 불가)·파랑 강공격 끊기 · Striker/Breaker/Support/Healer 4역할 — **일치** |
| 3 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더 2026-12-31 04:34 KST) | `/ko-kr/home` 리다이렉트 | 다운로드 버튼 6종(PC 다운로드·Google Play·Epic Store·App Store·PS5·Google Play Games) — 페이지 생존 확인 |
| 4 | `https://www.prydwen.gg/silver-palace/guides/game-modes-guide` | Last updated 08/Dec/2026 | 사건 회고 활력 60 · 사고 실험 상시 10단계·브레인스톰 7단계·2팀 — **일치**(단 사고 실험 해금은 언급 없음) |
| 5 | `https://game8.co/games/Silver-Palace/archives/649906` | Last updated Dec 19, 2026 | 사건 회고 주 3회·활력 60 · 활력 상한 240·6분당 1 · 활력 리필 1~2회 60결정·3회부터 120결정·하루 6회 |
| 6 | `https://tooltip.gg/silver-palace/gauntlets/` | 2026-12-30 열람 | 사건 회고 60 활력·주 3회 · 난이도 I 적 레벨 32(위기 등급 2)~VI · 보상 300·8,750 · 회고 두 보스(영원과 찰나/이별과 재)와 재료(병 속의 배아/영원히 타오르는 체인소드) — **일치** |
| 7 | `https://silverpalacegame.wiki/guides/boss-guide-silver-palace/` | Updated December 22, 2026 | 보스 스턴 8,000/600 14회 · 삶과 죽음 4,000/600 7회 · 정예 3,400/320 11회 · 기본 10%·40% 내성(CBT2 관측) — 스턴 수치 **일치**, 내성은 CBT2 데이터임을 명시 |
| 8 | `https://silverpalaces.wiki/guides/silver-palace-bosses` | Last Updated 2026-12-15 | 출시 보스 목록·`Vita et Mors` Alba·Cinderella Ignis·Rex Fulmen·Unruly Trio Fulmen·Medallion Knight Alba·Redback Radiatio·Quarterback Ignis·Bloodweeper Vulture Glacies — CBT2 표와 **일치**. 단 "Execution buffs the party / Weakened" 서술은 12-30 인게임 확인과 **충돌** |
| 9 | `https://silverpalaces.wiki/guides/silver-palace-stun-execution-guide` | Last Updated 2026-12-11 | 스턴 브레이커·스태거 저항 페이즈·Execution은 캐리 — **일치**. 파티 버프·약화 서술은 위와 같은 이유로 **충돌** |
| 10 | `https://www.gachadex.gg/silver-palace/guides/boss-guide/` | Updated Oct 24, 2026 | 출시 전 40% 내성표·14스태거·테너시티 — CBT2/베타 자료 |
| 11 | `https://silverpalacetools.com/boss-guide` | December 17, 2026 | 베타 데이터 명시("beta data, subject to change") · 40% 내성(Manager & Supervisor는 Fulmen·Ignis 둘) — **일치**(베타 기준) |
| 12 | `https://www.silverpalacemeta.com/guides/thought-experiment` | Updated for launch | **사고 실험 해금 = All Becomes Clear (Act II, Scene III)** · Ongoing Project 10방 레벨 25~80 · 1~4방 240초·5~10방 480초 두 팀 · 별 30개·결정 1,600개 1회 · Brainstorm 7방 레벨 75~110·페이즈당 700결정 — 숫자 **일치**, 해금 문구 **충돌** |
| 13 | `https://silverpalace.life/database/gauntlets/` | Updated Dec 17, 2026 | 게이틀릿 목록·일일/일요일 활력 30·사건 회고 60 — **일치** |
| 14 | `https://www.silverpalacemeta.com/enemies/arms-smuggler-copper-finger` | last checked 14 December 2026 (2026-12-30 열람) | **No weakness, no raised resistance** — 전 속성 동일 저항(야외 0%·Ongoing Project 10%·Implement 보스 13.6%) |
| 15 | `https://www.silverpalacemeta.com/enemies/longblade-specialist` | last checked 14 December 2026 (2026-12-30 열람) | **No weakness, no raised resistance** · Faction MISS · 인게임 설명(Young samurai from the East … flashy yet devastating strikes) · Brainstorm 5 등장 — 가이드 서술과 일치 |
| 16 | `https://www.silverpalacemeta.com/guides/combat` (**신규 소스**, 2026-12-30 인게임 확인) | checked in game on December 30, 2026 | **"An Execution does not buff your team."** · 처형 효과 = 실버드립(리액터 에너지 ~10)·그 속성 공명 게이지 충전·거의 0의 스테이지 시간 · 스턴 11초+최대 5초 · **처형=그 캐릭터 ATK/DMG Bonus/CRIT** · 12-30 기준 공명 7종 수치 |

- 보조 열람(가이드 `sources[]` 밖): `https://www.silverpalacemeta.com/guides/combat-mechanics` (checked in game December 30, 2026) — **"Weakened | Enemy | Hilbert's Hotel only. Lasts 16s and makes some Privilege Cards work"**, "enemy resists all seven attributes by the same amount (0% / 10% / 13.6%)", "Gauges do not drain… Switching to another attribute for a while loses nothing". `https://www.silverpalacemeta.com/guides/resonance` — 7종 공명 수치·게이지 비감소. `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390` (12-24 수정사항) — 보스 기믹 변경 없음(장검 전문가 애니메이션·다수 적 공격 빈도 최적화 등만).

### 2.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 처형 효과 | "처형은 파티 전체 피해 증가 버프와 실버드립을 주고, 적을 잠깐 약화 상태로 만듭니다. 약화 상태에서는 방어력이 낮아지고 공명 게이지가 빨리 차므로…" | 공식 매뉴얼 I은 파티 버프를 말하지 않고, 2026-12-30 인게임 확인(silverpalacemeta): "An Execution does not buff your team." 효과는 ①실버드립(리액터 에너지 ~10) ②그 캐릭터 속성 공명 게이지 충전 ③거의 0인 스테이지 시간 | 전투 규칙·스턴 예산 표 2·4단계·팀 준비·FAQ에서 3언어 교체 |
| 약화 상태 | "처형 직후 짧게 열리는 구간. 적 방어력이 낮고 공명이 빨리 참" | 12-30 인게임 확인: Weakened는 **힐베르트 호텔 전용**(16초, 일부 Privilege Card 조건) — 일반 전투에는 없음 | 스턴 예산 표 4단계를 "처형 직후" 교대로 교체 |
| 속성 40% 내성 | "보스마다 40% 내성 속성 하나 … 1.5배 차이" · 보스별 40% 표 · "연소 40% 내성이라…" | 12-30 인게임 확인: 1.0의 모든 적이 **일곱 속성에 같은 저항**(야외 0% · 상시 구간·훈련 10% · Implement Overhaul 보스 13.6%). CBT2 적 DB의 보스별 40% 내성은 1.0에서 확인 안 됨. 게이트 보스 4종 적 DB도 "No weakness, no raised resistance" | 요약·보스 규칙·보스 목록(제목·도입·표 머리 `CBT2 내성`·note)·보스별 파훼 3문장·사건 회고 표 머리·사고 실험 문단·팀 준비·게이트 표·확인 못한 것·FAQ 2곳 3언어 정정 |
| 사고 실험 해금 | "스토리 2막 2장 「치안대」를 끝내면" | silverpalacemeta 사고 실험(launch 갱신): Thought Experiment unlocks after **All Becomes Clear (Act II, Scene III)** = 메이저 케이스 2막 3절 「모두 밝혀지다」(자체 가이드 표기와 일치) | 3언어 교체 |
| 사고 실험 적 저항 | "모든 속성에 10%만 내성 … 40% 내성을 피하는 게임이 사라지고" | 12-30 인게임 확인: 사고 실험·훈련 적 10% 전 속성 동일 | 문단 교체 |
| 결론 문구 | "내성·HP·게이지 수치는 CBT2 관측값, 1.0에서 바뀐 값은 인게임 우선" | 1.0 인게임 확인에서 속성 저항 차등이 사라짐 | note·닫는 문단에 1.0 확인 결과 반영 |
| 출처 | 15곳 | + `Silver Palace Meta 전투 시스템 — 스턴·처형·공명 (2026-12-30 인게임 확인)` | 소스 16곳 · 라벨 3언어 추가 |

- 확인된 일치 항목(노랑 패링·빨강 회피·파랑 끊기·취약 150%·스턴 지속 연장·처형 캐리 ATK/CRIT·스턴 게이지 CBT2 8,000/600·사건 회고 주 3회·활력 60·난이도 I~VI 레벨 32~80·보상 8,750/20,000·명성 300·사고 실험 방·별·결정·브레인스톰·게이트 보스 4종 특징)은 수정 없음.
- 남긴 미확인: 스턴 게이지 절대값(CBT2)·테너시티 정확 수치·게이트 보스 4종 모션/테너시티·일부 보스 패턴.
- 범위 밖 메모: 같은 사이트의 `silver-palace-party-synergy-guide`(12-16)·`silver-palace-equipment-build-guide`(12-30)에도 "처형 파티 전체 피해 증가"·약화 서술이 남아 있어 후속 차수에서 정합이 필요하다.

---

## 3. 2순위 `silver-palace-beginner-progression-guide` — 실버 팰리스 초반 육성 루트

### 3.1 실제로 열어 확인한 출처 (8곳 전부 2026-12-30 갱신)

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` (브라우저 렌더) | 2026-12-31 04:34 KST | 다운로드 버튼 6종 — 생존 확인 |
| 2 | `https://silverpalace.elementagames.com/ko-kr/newsDetail?id=246` (공식 정식 출시 FAQ) | 2026-12-11 | 출시 2026-12-14 12:00 KST·PC/iOS/Android/PS5·서버 4개·사전예약 보상 4종 — **일치** |
| 3 | `https://www.prydwen.gg/silver-palace/guides/beginner-guide` | Last updated 28/December/2026 | 4인 파티·무료 캐릭터·활력·스태빌라이저·촉매 파워 한도 — **일치** |
| 4 | `https://www.prydwen.gg/silver-palace/guides/tips-tricks` | Last updated 28/December/2026 | 활력 6분당 1·최대 240·24시간 · 스태빌라이저 후반용 · 주력 4인 · 패시브 전원 개방 · Property 일찍 — **일치** |
| 5 | `https://game8.co/games/Silver-Palace/archives/648851` | Last updated December 29, 2026 | 메인 스토리 → 어젠다·단계 계획·도전 과제·도시 재산 해금 · 활력 240·6분당 1 · Phase Plan — **일치** |
| 6 | `https://game8.co/games/Silver-Palace/archives/649906` | Last updated December 19, 2026 | 도시 순찰 10개 과제·스텝표(접속 20·활력 150 60·궁극기 3회 20·선물 20·호텔 1회 80·주식 30·재료 3개 20·자유 시간 10 소모 30·소모품 1회 20·위장 적 40) · 활력 리필 1~2회 60결정·3회부터 120결정·하루 6회·04:00 초기화 · 사건 회고 주 3회·60 |
| 7 | `https://silverpalace.life/database/phase-plan/` | Updated Dec 17, 2026 | 단계 계획 8단계·완료 보상 결정 100·오운스 20,000·명성(1단계 1,600, 이후 1,000)·앞 단계 장비 — **일치** |
| 8 | `https://silverpalacewikivietnam.com/en/guides/beginner-guide` | Updated 12/14/2026 | 1.0 게임 파일 기준: 로른 1막 1절·퍼소 2막 3절 · 14일 추론 2일 벤담·3일 신시아 2세 · 단계 계획 8단계 · 활력 240·6분당 1·게이트 30·주간 60·주 3회 · 명성/위기 등급표(1:0/30 … 7:70/80, 촉매 한도 1·3·7·14) · 일일 과제 10개 스텝표 · 100스텝 보상 = 결정 50·명성 1,500·재료 |

### 3.2 본문 정정·갱신 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 활력 리필 | "60 결정으로 60 활력이지만 같은 날 더 사면 가격이 120으로 올라갑니다" · open-questions "몇 번까지 오르는지 미확인" | Game8 일일(12-19): 하루 6회 · 1~2회 60결정 · 3회부터 120결정 · 04:00 초기화 | 활력 bullet 정정, 해결된 open-question 1건 삭제 |
| 도시 순찰 과제표 | 8행만 수록("열 개 과제") — 재료 3개 수집 20·소모품 1회 20 누락 | Game8·SPBUILD 10개 과제표 | 행 2개 추가(총 10행) |
| 100스텝 보상 | "커뮤니티 정리마다 50~140개로 갈림" | SPBUILD(1.0 게임 파일): 결정 50·명성 1,500·재료 | open-question에 참고값 갱신 |
| 활력 note | "스테이지별 활력 소모와 안정제 가격은 1.0 커뮤니티 정리 값" | + 활력 리필 가격·횟수 Game8 12-19 대조 | note·닫는 문단 갱신 |

- 확인된 일치 항목(활력 240·6분 회복·24시간 · 일반 30·주간 60·주 3회 · 일일 100스텝 빠른 조합 20+60+20 · 일일 초기화 04:00 서버/05:00 KST · 명성·위기 등급표와 정신 돌파 20~70 · 무료 캐릭터 경로 · 단계 계획 8단계·결정 100·오운스 2만)은 수정 없음.

---

## 4. 3순위 `silver-palace-combat-reactions-team-guide` — 실버 팰리스 공명 반응·파티 가이드

### 4.1 실제로 열어 확인한 출처 (8곳 전부 2026-12-30 갱신)

| # | 출처 | 페이지 표기 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://silverpalace.elementagames.com/ko-kr/` | 2026-12-31 04:34 KST | 다운로드 버튼 6종 — 생존 확인 |
| 2 | `https://www.silverpalacemeta.com/guides/combat` (라벨 교정) | checked in game on December 30, 2026 | "Based on the official Detective's Field Manual, checked in game on December 30, 2026" · **Execution does not buff your team** · 실행 효과 3가지 · 처형 피해는 ATK·DMG Bonus·CRIT |
| 3 | `https://www.prydwen.gg/silver-palace/guides/combat-system` | Last updated 11/December/2026 | 공명 7종(Ignis 큰 피해+약한 광역 · Glacies 둔화+5회 · Fulmen 피격당 1회 최대 5회 · Gravitas 중력장 끌어모음+지속 · Radiatio 지속 · Alba 2회 · Ferrugo 약 3회+강 1회) · 스턴/취약 150% — **일치** |
| 4 | `https://www.prydwen.gg/silver-palace/guides/team-building-guide` | Last updated 19/December/2026 | 역할 4종(Main DPS·Amplifier·Stunner·Sustain) — **일치** |
| 5 | `https://www.silverpalacemeta.com/guides/resonance` | 2026-12-30 열람 | 7종 공명 수치·"Every enemy and every attribute has its own gauge"·**"Gauges do not drain. You can swap attributes and come back later."** |
| 6 | `https://www.silverpalacemeta.com/guides/team-building` | Checked December 14, 2026 | 무과금 7팀(탐정·신데렐라·렉스·벤담·알프·틴슬리·캡틴 카붐) — 가이드 6팀의 캐릭터·속성 **일치** |
| 7 | `https://game8.co/games/Silver-Palace/archives/649902` | Last updated on: December 23, 2026 | 최강팀 신데렐라·틴슬리·신시아 2세·그라티아 · 무과금 탐정·수잔·페시 · 속성별 팀 — **일치** |
| 8 | `https://www.silverpalacemeta.com/guides/combat-mechanics` (**신규 소스**) | checked in game on December 30, 2026 | **Weakened = Hilbert's Hotel only (16s)** · 모든 적이 7속성 동일 저항(0%/10%/13.6%) · "Gauges do not drain" · 7종 공명 수치 |

### 4.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30 기록) | 조치 |
|---|---|---|---|
| 처형 효과 | "파티 전체 피해 증가와 실버드립을 함께 줍니다" · FAQ "파티 전체 피해 증가는 누가 넣어도 똑같이 적용되므로…" | 12-30 인게임 확인: 처형에 파티 전체 버프 없음. 실버드립(리액터 에너지)+그 속성 공명 게이지 충전 | 전투 루프 표 3단계·FAQ 교체 |
| 4번째 박자 | "4. 약화 — 처형 직후 방어력이 낮고 공명이 빨리 쌓이는 구간" | 약화는 호텔 전용 → 처형 뒤에는 실버드립·공명 게이지로 교대 기습기를 잇는다 | 제목·요약·표 4단계·운용·"약화 구간" 문장 3언어 교체 |
| 공명 게이지 | "반쯤 채운 채 속성을 바꾸지 마세요. 반쯤 찬 게이지는 아무 효과도 내지 않고 그 시간만큼 딜이 사라집니다" | 12-30 인게임 확인·공명 정리: 게이지는 **줄어들지 않음**("Gauges do not drain"). 두 속성을 같이 쓰면 각 칸이 반 속도로 차서 효과가 늦어짐 | 운용 bullet 교체(한 속성 권장 이유는 유지) |
| 보스 저항 | "보스의 저항을 속성으로 피한다는 설명도 있지만 공식 자료에서 확인 못 함" | 12-30 인게임 확인: 모든 적이 7속성에 같은 저항(야외 0%·상시 구간 10%·Implement 보스 13.6%) — 베타 시절 40% 내성은 1.0에 없음 | no-counter note 교체 |
| 매뉴얼 이름 | "공식 「탐정의 현장 매뉴얼 I」" | 공식 한국어 명칭은 「탐정 실전 매뉴얼 I」 (자체 241-A·242-A·243-A 표기) | 본문 note·출처 라벨 교정 |
| 출처 라벨 | "공식 「탐정의 현장 매뉴얼 I」 전투 정리 (2026-12-11)" — URL은 `silverpalacemeta.com/guides/combat` | silverpalacemeta(비공식) 페이지가 공식 매뉴얼을 기반으로 정리한 것 | 라벨을 `Silver Palace Meta 전투 시스템 — 스턴·처형·공명 (2026-12-30 인게임 확인)` 로 교체 + 전투 메커니즘 소스 1곳 추가(7→8곳) |

- 확인된 일치 항목(7속성 공명 효과 명칭·동작, 상성표 없음, 같은 속성 몰아주기 권장, 역할·파티 구성 6팀 캐릭터와 속성, 촉매 파워 한도 14·1/2/4, 파티 버프 50초, 신시아 2세 무조건 버프)은 수정 없음.

---

## 5. 부수 정합(같은 PR 포함)

- `docs/228a-guide-lastmod-priority.md`: 244-A 갱신 노트 · 분포(0·8·3·17편) · 12-30 17편 상세 · 출처 합계 251곳 · 28행 우선순위표·상세 순서 재정렬(12-30 17편 = 12~28순위 · 244-A 3편 = 18·20·21순위).
- `docs/229a-guide-freshness-and-ops-sql.md`: 244-A 갱신 노트 · TOP 10 표 재계산(1~8위 12-16, 9~10위 12-24) · 분포 토큰 · 12-30 17편 순위 목록.
- `tests/229a`: 분포 토큰(0·8·3·17편) 정합.
- `tests/237a`: TOP10 끝 slug(`maplestory-weekly-boss-crystal-guide`)·분포 토큰·228a 12-30 14편 단언 재배열.
- `tests/242a` · `tests/243a`: 분포·최하위 4편 단언을 244-A 현행 분포로 최소 정합, 243a 는 허브 안내 문단 교체(26,450,491 → 34,313,774) 반영.
- `tests/121a`: ananta 데이터 URL 참조 수 55→57(고유 21 동일).
- `tests/086c`: ananta 허브 기준일 주석 `2026-12-15`→`2026-12-30`.
- `data/source-labels.json`: 새 라벨 2개(`Silver Palace Meta 전투 시스템 …` · `Silver Palace Meta 전투 메커니즘 — 상태 효과 …`) en/zh-Hant 번역 추가.
- `tests/244a`: 이번 차수 회귀 테스트 신규.
- 금지 파일 무수정: `site/static/js/nexa-shared-data.js` sha256 `eb063335…` 불변 · `scripts/build.py`·`scripts/audit_seo_schema_rich.py`·`data/tool-pages.json`·`docs/099a*`·`docs/100a*`·`tests/122b/**`·`tests/202b/**`·`docs/237a-*`·`docs/113a-*`·졸업 5대 게임 허브·`codes`·`feed`·`my`·`starrail`·`sts2`·`dist/**`·`.github/workflows/**` 수정 0건.

## 6. 검증과 재현

```bash
python3 scripts/build.py --clean && python3 scripts/check_build.py   # 오류 0 · 경고 0
python3 tests/verify_images.py
python3 tests/run_js_tests.py
python3 scripts/sync_maple_data.py --check
python3 scripts/audit_seo_schema_rich.py --json
python3 -m pytest tests/135a tests/229a tests/237a tests/113a tests/140a tests/241a tests/242a tests/243a tests/244a -q
```

- 결과: `check_build` 오류 0/경고 0 · `verify_images` 0/0 · JS 테스트 통과 · `sync_maple --check` · `audit_seo_schema_rich --json` errors 0/warnings 0 · 지정 pytest 9개 디렉터리 통과(아래 최종 보고 참조).
