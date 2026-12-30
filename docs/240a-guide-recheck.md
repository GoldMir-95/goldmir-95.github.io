# 240-A — 가이드 우선순위 1·2순위 실출처 대조 (228-A §4 기준)

> 240-A · 2026-12-30 KST · 기준 `origin/source` `0732027f`
> 원칙(228-A §3): **실제 출처를 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처는 날짜를 올리지 않는다.
> 공식 사이트(`silverpalace.elementagames.com`)는 JS 렌더라 정적 HTML 로는 본문 수치 확인 불가 — 날짜 미갱신.

## 1. 결과 요약

| 순위(240-A 전) | slug | 다시 연 출처 | 결과 | 갱신 |
|---:|---|---|---|---|
| 1 | `silver-palace-equipment-build-guide` | Prydwen 4편(Implements·Epiphanies·Motives·Character Progression) + Game8 3편(전체 임플리먼트 651064 · 퀸즈 디바인 라이트 651081 · 모티브 651005) | **확인 + 본문 충돌 2건 정정** | 7곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (25순위) |
| 2 | `new-releases-2027` | 공식 3곳 — PR TIMES 2026-08-26 · ded.net · palworldm.com | **확인 · 본문 충돌 0** | 3곳 `verified_at` 2026-12-30 · `updated_at` 2026-12-30 → lastmod **2026-12-30** (28순위) |

→ `lastmod` 가 2026-12-30 으로 바뀐 가이드는 **2편** 추가(선행 234-A `gta-6-release-map-characters-guide` · 237-A `silver-palace-district-exploration-guide` 와 합쳐 12-30 4편).
→ 228-A 우선순위표·상세 순서·229-A TOP 10 표·분포를 재계산해 정합했다(12-15 10편 · 12-16 11편 · 12-24 3편 · 12-30 4편).

---

## 2. 1순위 `silver-palace-equipment-build-guide` — 실버 팰리스 장비 세팅

### 2.1 실제로 열어 확인한 출처 (7곳 → `verified_at` 2026-12-30)

| # | 출처 | 페이지 갱신일 | 확인한 사실 |
|---|---|---|---|
| 1 | `https://www.prydwen.gg/silver-palace/guides/implements-guide` | 2026-12-08 | 임플리먼트 4칸(Head·Neck·Secondary Weapon·Accessory) · 최대 레벨 70 · 같은 세트·등급·레벨 조각으로 최대 5회 강화(두 번째 주능력치 2배) · 5성 70레벨 첫 주능력치 Head 1,764 HP / Neck 325 ATK / Secondary 1,764 HP / Accessory 248 DEF · Head 두 번째 주능력치 ATK 324(5성 최대) — 가이드 표·문장과 **일치** |
| 2 | `https://www.prydwen.gg/silver-palace/guides/epiphanies-guide` | 2026-12-28 | 에피파니 1개 장착 · 회색~금 5등급 · 고정 주능력치 2줄+패시브 · Addendum 최대 4줄 · 같은 줄 재등장 시 3~5단계(효과별) · 4줄 이후 덮어쓰기 가능 · **Upgrade 는 두 번째 주능력치만 올라감(무작위 3줄 아님)** — 본문 충돌 ① |
| 3 | `https://www.prydwen.gg/silver-palace/guides/motives-guide` | 2026-12-08 | 모티브 3등급(Rare 3성·Epic 4성·Legendary 5성) · 정체성(Identity) 일치 시 패시브 · 4성이 5성보다 나은 경우 있음 — 가이드와 **일치** |
| 4 | `https://www.prydwen.gg/silver-palace/guides/character-progression-guide` | 2026-12-08 | 캐릭터 최대 80레벨 · Potential Break 20·30·40·50·60·70 · 모티브 80레벨 + Enigma Resolution(Epic·Legendary 새 일러스트) · Method 4종 최대 10레벨 — 가이드와 **일치** |
| 5 | `https://game8.co/games/Silver-Palace/archives/651064` | **2026-12-18** | 임플리먼트 세트 **16종** · 8개 게이트×2세트 매핑 전부 일치 · 4세트 효과 8종(Embers/To Serve/Illusion/Pre-Argent/Born Silver Spoon/Hippocratic/Cogs/Séance) 수치·조건·지속시간 **일치** · Game8 라벨의 "(2026-12-15 갱신)"을 실제 페이지 갱신일 12-18로 정정 |
| 6 | `https://game8.co/games/Silver-Palace/archives/651081` | 2026-12-17 | Queen's Divine Right = Stonefall Artillery(Detective's Gauntlet) · Illusion of Life 와 2세트 · 4세트 효과(Tactical Assault 시 Skill DMG +15%, CRIT Rate 50% 초과 시 DMG +12%/16s) — 가이드 파밍표와 **일치** |
| 7 | `https://game8.co/games/Silver-Palace/archives/651005` | 2026-12-20 | 모티브 뽑기 — Limited-Time Monologue = Deduction Shots, Standard = Simulation Shots · **5성 80회·4성 10회 확정** — 가이드와 **일치** |

- 참고로만 확인(가이드 `sources[]` 밖, 날짜 미기록): `https://game8.co/games/Silver-Palace/archives/654104`(2026-12-28, "How to Get Epiphanies") — Epiphany Upgrade = 같은 이름·등급 복사본, **Addenda = 재료 10개 + 오운스 10,000** · 최대 4개 Ending Effect.
- 미확인 유지(2026-12-15): Game8 651064·651081·651005 외의 5곳 — Tooltip.gg gauntlets · SilverPalaceBuild · Hako · Silver Palace Meta · 실버 팰리스 공식 사이트(JS 렌더 정적 확인 불가).

### 2.2 본문 정정 (3언어 모두)

| 항목 | 이전 표기(가이드) | 다시 연 출처(2026-12-30) | 조치 |
|---|---|---|---|
| 에피파니 완성(Perfection) | "같은 제목의 책을 먹여 **세 줄 중 하나를 무작위로** 올립니다. 실패는 없고 **비용은 1,000**입니다." | Prydwen 2026-12-28: Upgrade 는 같은 에피파니 복사본을 먹여 **첫 번째 이후 주능력치(현재 모든 에피파니는 두 번째 주능력치)를 올림** — 무작위 아님. Game8 2026-12-28: 같은 이름·등급 복사본으로 기본 능력치 상승 | "두 번째 주능력치 한 단계(최대 5단계), 게임 내 문구는 '무작위 속성'이지만 두 번째 주능력치 한 줄만 올라감 · 실패 없음"으로 정정. 근거 없는 **1,000 비용 삭제** |
| 부가 효과(Addendum) 비용 | "잉크 비용은 자료마다 갈립니다… 서플러스 머티리얼 600으로 스케치 잉크 / 잉크 1개 + 오운스 10,000" | Game8 2026-12-28: Addenda 1회 = **재료 10개 + 오운스 10,000** · 최대 4개 Ending Effect (재료는 분해로 획득) | "1회 = 재료 10개 + 오운스 10,000(Game8 2026-12-28), 구버전 '600' 표기와 다르므로 인게임 표시 확인"으로 정정 · 미확인 항목(open-questions)도 같은 내용으로 갱신 |
| 무과금 7단계 비용 | "같은 책 중복 + **1,000** + 오운스 250,000 규모" | 위와 같은 정정 | "같은 책 중복 + 오운스 250,000 규모"로 `1,000` 삭제 |
| 글 하단 안내 | "2026년 12월 15일 확인한…" | — | "12월 30일 Prydwen 4편·Game8 3편을 다시 열어 대조해 완성·부가 효과 비용 서술을 고쳤다" 추가 |

- 그 밖의 확인된 일치 항목(세트 16종·게이트 매핑 8종·4세트 효과·5성 주능력치·모티브 80/10회·4성 BiS 가능·레벨 80·Potential Break·Method 10레벨 등)은 수정 없음.

---

## 3. 2순위 `new-releases-2027` — 2027년 신작 셋 비교

### 3.1 실제로 열어 확인한 공식 출처 (3곳 → `verified_at` 2026-12-30)

| # | 출처 | 확인한 사실 |
|---|---|---|
| 1 | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` (PR TIMES 2026-08-26, NetEase 공식 보도자료) | 『無限大ANANTA』 **2027년 1월 15일(금)** 전 세계 동시 출시 · PC(공식 클라이언트·Steam)·PS5·모바일 · 사전 등록 110개국 1,700만 돌파 · 제2 도시 重霄 최초 공개 — 가이드의 "2027년 1월 15일 · PC·PS5·모바일 · 1,700만·110개국"과 **일치** |
| 2 | `https://ded.net/en` (KRAFTON 공식) | Cascadia 배경 · October CBT 종료 후 다음 CBT 웨이트리스트 · Steam·PlayStation·Microsoft Store 링크 — 가이드의 "CBT 진행·콘솔 우선(PC·PS5·Xbox)"과 **일치**(출시일 미공지, 가이드도 "날짜 미정"으로 표기) |
| 3 | `https://palworldm.com/ko` (KRAFTON·Pocketpair 공식 한국어) | 한국어 공식 사이트 정상 운영(게임 소개·생존·전투·제작·배합) — 가이드의 "공식 사이트가 한국어 포함 운영"과 **일치** |

- 미확인 유지(2026-12-15): VGTimes · IGN India · GameMeca · This Is Game SEA · PocketGamer.biz 5곳(비공식 보도, 이번 차수에서 열지 않음).
- 본문 충돌 0 — `new-releases-2027.json` 본문 수정 없음. `updated_at` 만 2026-12-30.

---

## 4. 부수 정합(같은 PR 포함)

- `docs/228a-guide-lastmod-priority.md`: 28행 우선순위표·상세 순서 재정렬(1→25 `silver-palace-equipment-build-guide`, 2→28 `new-releases-2027`, 25~28순위 = 12-30 4편) · 분포(12-15 10편 · 12-16 11편 · 12-24 3편 · 12-30 4편) · 156 URL · 240-A 갱신 노트.
- `docs/229a-guide-freshness-and-ops-sql.md`: TOP 10 표 재계산(10위 `ananta-nova-city-map-guide` 진입) · 분포 토큰 갱신 · 156 URL.
- `tests/229a`: 분포 토큰(10·11·3·4편)·`156 URL`.
- `tests/237a`: `test_docs_228a_229a_recomputed` — TOP10 끝 slug·분포 토큰·228a 25~28순위/28순위=`new-releases-2027`.

## 5. 재현

```bash
python3 scripts/build.py --clean && python3 -m pytest tests/229a tests/237a -q
python3 scripts/check_build.py
```
