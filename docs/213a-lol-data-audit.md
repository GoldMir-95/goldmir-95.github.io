# 213-A — 리그 오브 레전드(LoL) 데이터 감사 · 증바람 증강 3택 비교기 빈틈

- 감사일: **2026-12-29 (KST)** · 코드 기준: `feat/213a-search-tests-and-lol-prep` (베이스 `origin/source` `889e3fe1` + PR #373 `5680fae4`) · **코드 수정 없음**(문서만).
- 범위: `data/lol/solo-snapshot.json` · `data/lol/duo-synergy.json` · `data/lol/synergy-counter-meta.json` · `data/lol/daily-honey-champs.json` 와, 이 파일들이 그대로 공급하는 `site/extra/lol/index.html` 의 `#lol-data`(챔피언 24명 · 증강 83종 · `augScores`) · 도구 `/lol/aram-augment-tier/`(“증바람 증강 3택 비교기”) · `data/guides/lol-aram-mayhem-augment-guide.json`(참조).
- 원칙: **추측 수치 0건** — 모든 숫자는 저장소 파일에서 직접 집계했거나, 2026-12-29 라이브 응답/페이지에서 확인한 값만 적었다. 확인하지 못한 것은 “미확인”으로 표시했다.

---

## 0. 핵심 발견 (TL;DR)

1. **패치 자체는 최신**: 저장소 LoL 데이터는 모두 패치 **26.24 / Data Dragon 16.24.1** 이고, 2026-12-29 라이브 `ddragon.leagueoflegends.com/api/versions.json` 최상단도 `16.24.1`, 챔피언 173명이다. 26.24 는 “2026년 마지막 패치”(2026-12-08 공개)이며 다음 패치 27.1 은 **2027-01-06** 예정이다. → 지금은 패치 지연 없음, **27.1 전후(2027-01-06~) 일괄 갱신 필요**.
2. **증강 도감 커버리지 83/239**: 우리 증강 도감은 증바GG 2026-12-26 스냅샷의 상위 83종이다. 같은 출처의 2026-12-29 라이브는 **239종**(프리즘·골드·실버)으로, 156종이 빠져 있다. OP.GG 계열 집계를 인용한 lum.gg 도 239종(프리즘 82·골드 91·실버 66)이다.
3. **3택 비교기 점수 커버리지가 최대 빈틈**: `augScores` 는 24명 × **7종**(거인 학살자·되풀이·마법 미사일·민병대·보석 건틀릿·양손잡이·지옥의 전도체) = **168쌍**뿐이고, 83종 중 **76종은 한 명에게도 점수가 없다**. 게임에서 무작위로 3종이 뜬다고 가정하면 세 개 모두 미점수일 확률이 **76.51%**, 셋 다 점수일 확률은 **0.038%**(계산: C(76,3)/C(83,3)=70,300/91,881 등 — §3.2).
4. **챔피언 풀 24/173 (13.9%)**: 아수라장은 173챔피언 모드(OP.GG·증바GG·LOL.PS 모두 173명 표)인데 상세(빌드·점수·카운터)는 24명뿐이다. 24명 밖은 “그 외 챔피언 — 추천 점수 없음”으로 정직하게 멈춘다.
5. **초성(자모) 검색 불일치**: 허브 페이지(`/lol/`) 검색은 `choseong()` 변환으로 초성(예: `ㄱㅇㅎㅅㅈ`)을 지원하지만, 도구 `/lol/aram-augment-tier/` 검색은 `hay.indexOf(q)` 단순 부분문자열이라 **초성이 동작하지 않는다**. 또 83종 중 자모(초성) 별칭은 **0종**, 별칭 자체가 없는 증강이 **51종**이다. 도구 입력창 placeholder “증강명 · 초성 별칭 · 효과”는 과장이다.
6. **칼바람/증바람 보정치 12명 누락·출처 미기재**: 24명 중 12명만 `mod`(dealt/taken/haste/heal) 값이 있고 12명은 4항목 모두 `null`(화면에서 숨김). 값이 있는 12명 중 실제 수치가 있는 챔피언은 10명(둘은 “보정 없음”). 항목별 출처 URL·확인일은 데이터에 없다. 증바GG는 “챔피언 전체 피해 보정은 게임 파일에 없어 스킬 수치만 다룬다”고 밝혀, 이 10명분 수치의 대조 출처가 데이터 안에서 확인되지 않는다.
7. **듀오 시너지**: 432쌍 100% `verified`(LoLalytics 실측, 16.24 · 에메랄드+ · 솔로/듀오 420 전 지역, 2026-12-27 확인). 다만 `gold_diff_15` 는 432쌍 전부 `null`, `counter_duos`(편집)는 65쌍만, 146쌍은 표본 2,000경기 미만(최소 951)인데 `low_sample` 은 전부 `false` 다.
8. **솔로 스냅샷의 포지션 비율은 패치 라벨 불일치**: `rates_patch: "16.3"` — 2026-12-29 라이브 `championrates.json` 응답의 `patch` 필드도 `"16.3"` 이고 챔피언 191명을 담는다(우리 173명보다 많음). 신챔프 **로크(Locke)** 는 `playRate` 4개 포지션 전부 `null` 이다.
9. **증바람 챔피언 티어는 편집값 ↔ 라이브 실측과 큰 불일치**: 24명 중 S+ 5·S 13·A 6(18명이 S 이상)인데, OP.GG 아수라장 티어표(2026-12-29, 173명)에서 애쉬 173위·말파이트 166위·카서스 167위·블리츠크랭크 171위·카이사 172위다. 증바GG도 애쉬 D·말파이트 C·블리츠크랭크 C·카이사 D 로 둔다. 데이터 스스로 “NEXA 추천 · 실경기 승률 아님”을 명시하고 있으나, 3택 비교기의 추천 점수 신뢰도·정렬 근거가 이 편집 티어에 묶여 있다.

---

## 1. 대상 스냅샷 (파일별 실측)

| 파일 | 패치 | 기준일 | 건수 | 상태 | 출처 |
|---|---|---|---|---|---|
| `data/lol/solo-snapshot.json` | `16.24` (v16.24.1) | checked 2026-12-26 · trust_audit 2026-12-28 | 챔피언 173 · 핵심 룬 17 | `official-public-data` | Riot Data Dragon `versions.json` + merakianalytics `championrates.json`(`rates_patch: 16.3`) |
| `data/lol/duo-synergy.json` | `16.24` | checked 2026-12-27 · generated 2026-12-27T16:44+09:00 | 듀오 432 · `champion_reverse_index` 173(각 3명) | `verified` 432 / `unverified` 0 | LoLalytics `mega/?ep=build-team` (patch=16.24 · tier=emerald_plus · queue=420 · region=all) |
| `data/lol/synergy-counter-meta.json` | `26.24` | data_checked 2026-12-15 · generated 2026-12-26T18:35+09:00 | 챔피언 24 · 슬롯 72(ap17/ad12/tank7 · 누락 36) · 상대조합 대응 48 | `normalized-draft` · `editorial: true` | `site/extra/lol/index.html#lol-data` · `data/guides/lol-aram-mayhem-augment-guide.json` · `data/generated/meta-deltas.json` |
| `data/lol/daily-honey-champs.json` | `26.24` | data_checked 2026-12-15 · basis_date 2026-12-26 | today 5 · alternates 5 · ranking 24 | `normalized-draft` · `editorial: true` | 〃 |
| `site/extra/lol/index.html` `#lol-data` (주입 데이터) | v16.24.1 · 26.24 | dataChecked.date 2026-12-26 | 챔피언 24 · 증강 83(프리즘 28·골드 31·실버 24 / S20·A20·B23·C12·D8) · `augScores` 168쌍 · `augWhy` 48건 | `editorial: NEXA 추천 · 실경기 표본 없음` | 증바GG · ARAM Mayhem · LoL Wiki (dataChecked.sources 3건) |
| `data/meta-snapshots/lol-2026-12-26.json` | `26.24` | snapshot 2026-12-26 · as_of 2026-12-15 | 24챔프 기준선 | `baseline-required` | `#lol-data` 추출(커밋 `7fa6f39`) |

- 교차 일관성(2026-12-29 실측): `#lol-data` 24명의 `tier`·`bestAug` 와 `synergy-counter-meta.json` 24명의 `tier`·`best_augment` **불일치 0건**. `daily-honey-champs.json` 상위 5명의 티어도 허브와 일치.
- 듀오 티어 분포(스키마 규칙 기준, 편집 분류): OP 107 · 1 129 · 2 120 · 3 76 (합 432) · 페어 유형 bot_duo 144 · jg_mid 136 · top_jg 152.

---

## 2. 최신성 점검 (2026-12-29 KST 라이브 실측)

| 소스 | 확인값 | 우리 데이터와 비교 |
|---|---|---|
| Riot Data Dragon `api/versions.json` | 최상단 `16.24.1` | solo-snapshot `version` 16.24.1 — **일치** |
| Data Dragon `16.24.1/data/ko_KR/champion.json` | 챔피언 **173** | solo-snapshot 173 — **일치** |
| LoL 26.24 패치 노트(2026-12-08, “2026년 마지막 패치”) · 지원 일정(27.1 = 2027-01-06) | 현재 패치 26.24 · 다음 27.1 2027-01-06 | 세 파일 모두 26.24(또는 16.24) — **패치 최신** |
| 증바GG `/augments/` (2026-12-29 업데이트) | 증강 **239종** · 패치 26.24 | 우리 증강 도감 **83종** — **156종 누락** |
| 증바GG `/champions/` (2026-12-29 업데이트) | 챔피언 173명 · 약 810만 판 · OP/S/A/B/C/D | 우리 상세 24명 — **149명 누락** |
| OP.GG `/ko/lol/modes/aram-mayhem` | 173명 티어표(16.24 패치 표기) · 챔피언별 `/build`·`/augments` 페이지 존재 | 우리 데이터의 OP.GG 대조 기록 없음 |
| LOL.PS `/aram-mayhem` · `/aram-mayhem/augment/<id>` | 챔피언 티어 + **증강별 티어·평균 선택률·추천 챔피언(빌드별)** 제공 | 우리는 증강별 추천 챔피언 데이터 없음 |
| lum.gg `/ko/lol/aram-mayhem/augments` | 239종(프리즘 82·골드 91·실버 66) · “순위는 OP.GG 기준 · OP.GG는 아수라장 승률을 공개하지 않는다”고 표기 | — (OP.GG 증강 수치 유무는 페이지 JS 렌더로 텍스트 추출에서 미확인) |
| aramgg.com `/ko/augments` | 234종 · “Tencent China public statistics” | 서버·표본 출처가 다름(참고만) |
| `championrates.json` (merakianalytics) | `patch: "16.3"` · 챔피언 191 | solo-snapshot `rates_patch: "16.3"` — 라벨 불일치·신챔프 미포함 |

- 증바GG 라이브 픽률 소폭 변동(2026-12-26 스냅샷 → 12-29): 붐 앤 베이스 6.1% → 6%, 벌이다!!! 5.8% → 5.7%, 운명의 무기 5.4% → 5.3%, 마법 미사일 4.3% → 4.4%. 되풀이 8.0%·보석 건틀릿 7.3% 는 동일.
- 픽률 0.1%p 단위 변동은 있으나 **등급/티어 표기는 12-26 스냅샷과 대체로 일치**(보석 건틀릿 프리즘 C·되풀이 골드 B·마법 미사일 골드 C 등).
- `daily-honey-champs.json` 은 기준일 2026-12-26 고정(“날짜별 자동 회전 없음”) → **3일 경과(12-29 기준)**.

---

## 3. OP.GG · LOL.PS 대비 빈틈 (10초 증강 3택 비교기 관점)

### 3.1 커버리지

| 항목 | 우리 | OP.GG | LOL.PS | 증바GG | 판정 |
|---|---|---|---|---|---|
| 증강 도감 | 83종 (26.24, 12-26) | 페이지 확인(증강 탭 존재) · 수치 미노출 확인 한계 | 증강별 페이지(티어·선택률·추천 챔피언) | 239종 (12-29) | **P0: 도감 확장 필요** |
| 상세 챔피언 | 24명 | 173명 티어 + 챔피언별 페이지 | 173명 티어 | 173명 | **P0: 3택 비교기 챔피언 풀** |
| 챔피언×증강 적합도 | 24×7 = 168쌍 | — | 증강→추천 챔피언(전 증강) | 챔피언별 등급별 증강 순위 | **P0: 최대 빈틈** |
| 증강별 등급·티어·픽률 | 83종 (증바GG 12-26) | — | 있음 | 239종 | P1 |
| 챔피언 티어 | 편집(S+ 5·S 13·A 6) | 실측 173명 티어 | 실측 티어 | 실측 OP~D (810만 판) | **P1: 실측 대조·표기** |
| 칼바람 보정치 | 12명 값 · 12명 null | — | — | 스킬 수치만(전체 보정은 게임 파일에 없음) | **P1: 출처·확인일 기록** |

### 3.2 3택 비교기 점수 커버 계산 (저장소 `#lol-data` 실측 기반)

- `augScores` 를 가진 증강은 **7종뿐**: 거인 학살자 · 되풀이 · 마법 미사일 · 민병대 · 보석 건틀릿 · 양손잡이 · 지옥의 전도체 (24명 전원 이 7종에 점수 보유, `augWhy` 는 24명 전원 2건).
- 동전 던지기처럼 83종 중 서로 다른 3종이 뜬다고 가정한 확률(조합 수 기준, 실제 등장 분포는 아님 — **가정 계산**):
  - 세 개 모두 미점수: C(76,3) / C(83,3) = 70,300 / 91,881 = **76.51%**
  - 적어도 하나는 점수 있음: 1 − 76.51% = **23.49%**
  - 세 개 모두 점수 있음: C(7,3) / C(83,3) = 35 / 91,881 = **0.0381%**
- 즉 실전 3택의 대부분(약 3/4)은 “선택한 3개 모두 추천 점수 미등록” 상태로 떨어져 비교기가 등급·티어·픽률만 보여 준다. 코드(`site/static/js/tool-pages.js` `lolCompare3Pick`)는 이 상태를 `no-basis` 로 정직하게 처리하고, 일부만 점수면 점수 있는 것만 줄 세우고 나머지를 “점수 미등록”으로 적는다.
- 24명 밖 챔피언은 `no-champ`(“상세 24명 밖 챔피언 — 추천 점수 없음”)로 정직하게 멈춘다.

### 3.3 초성 검색

- 허브 `site/extra/lol/index.html`: `hits()` 가 `choseong(String(c)).indexOf(q)` 로 초성을 지원(증강 검색창 `aug-q` placeholder “보건, 거학, ㄱㅇㅎㅅㅈ”).
- 도구 `site/static/js/tool-pages.js` `lolFilterAugments`: `hay = [name, effect, cat, ...aliases].join(" ").toLowerCase()` 뒤 `hay.indexOf(q)` — **자모 변환 없음** → `ㄱㅇㅎㅅㅈ` 류 초성 입력은 0건. placeholder “증강명 · 초성 별칭 · 효과”는 실제로는 “줄임말 별칭(보건·거학)”만 된다.
- 별칭 실태: 83종 중 `aliases` 보유 32종 · **자모(ㄱ~ㅎ) 전용 별칭 0종** · 별칭 없는 증강 **51종**. (허브의 `choseong()` 이 이름에서 자동 생성하므로 허브는 이름 초성까지 커버.)
- 챔피언 초성: `solo-snapshot.json` 173명 전원 한국어 `name` 보유(비한글 0명) → 통합검색(`buildLolChampionItems`: name/title/tags/id/소문자 id 별칭)에서 초성 적중 가능. 단 `#lol-data` 24명의 `aliases`(예: `말파`, `징크`)는 증바람 허브 전용이고 통합검색에는 들어가지 않는다.
- 증강 이름 공백/구두점 변형(`마나 없음, 상관없음`, `벌이다!!!`, `신난다!`, `꽁!`)은 별칭 없이 이름 그대로 검색해야 한다(도구 검색은 공백·구두점 무시 없음).

### 3.4 밸런스 보정치 (`mod`)

- 값 있음 12명: 애쉬(딜 −10% / 받피 +5% / 가속 −10) · 아리(딜 +5% / 받피 −5%) · 징크스(딜 −10% / 받피 +5%) · 럭스(딜 −15% / 받피 +10% / 회복 −20%) · 루시안(딜 +5% / 받피 −5% / 가속 +10) · 브랜드(딜 −10% / 받피 +10%) · 카이사(딜 +5%) · 제이스(딜 +5%) · 문도 박사(받피 +5% / 회복 −10%) · 소나(딜 −5% / 받피 +5% / 회복 −20% / 가속 −20) · 말파이트·이즈리얼(“보정 없음” = 전 항목 0).
- `null` 12명: 미스 포츈 · 케이틀린 · 베이가 · 카서스 · 직스 · 바루스 · 카타리나 · 야스오 · 티모 · 세라핀 · 블리츠크랭크 · 아무무 → 데이터 메모대로 “대조 전 챔피언은 칸을 숨김”.
- 2026-12-29 확인 한계: 증바GG 밸런스 페이지는 **스킬 수치만** 다루고 “챔피언 전체에 걸리는 피해 보정은 게임 파일에 들어 있지 않다”고 적는다. 즉 위 10명분 전체 보정 수치는 공식 패치 노트/다른 출처로 별도 대조가 필요하며, 현재 데이터에는 **항목별 출처·확인일이 없다**.

### 3.5 듀오 시너지 · 솔로 스냅샷의 기타 빈칸

- `duo-synergy.json`: `gold_diff_15` 432/432 `null`(출처 응답에 없음 — 미실측 명시) · `counter_duos` 65/432(편집 관계, 실측 매치업 아님) · `games` 최소 951(2,000 미만 146쌍)인데 `low_sample: false` 고정 · `tier` 는 실측 `synergy_delta` 구간을 NEXA 가 자른 편집 규칙(OP ≥ +3.0%p · 1 ≥ +2.0%p · 2 ≥ +1.0%p · 3 < +1.0%p).
- `solo-snapshot.json`: 승률·픽률·밴률 **0건**(공개 소스 없음, `excluded_fields` 에 명시) · `playRate` 4포지션 모두 `null` 인 챔피언 **1명(로크)** · `rates_patch: "16.3"`(라이브도 16.3 · 191챔프) · 챔피언 `title` 은 한국어(예: “데마시아의 힘”)라 통합검색에서 영문 타이틀("the Might of Demacia")은 검색되지 않음.
- `synergy-counter-meta.json`: 슬롯 72 중 **36개 `unverified`**(해당 분류 빌드 없음) · 상대조합 `tank_heavy` 19 verified / 5 unverified · `poke` 12 verified / 12 unverified · 상태 `normalized-draft`(편집 초안).
- `daily-honey-champs.json`: 기준일 2026-12-26 고정 · “오늘의 꿀챔” 5명(브랜드·징크스·애쉬·미스 포츈·세라핀) 전원 NEXA 티어 S+, 실경기 표본 아님(문서에 명시).

---

## 4. 3택 비교기용 빈틈 우선순위 (제안 — 코드 수정 없음)

**P0 (비교기 체감 직결)**
1. **챔피언별 `augScores` 확장**: 현재 7종/명(168쌍) → 최소 상위 30~40종/명. 데이터 형태는 기존 `{증강명: 0~100}` 유지. `augWhy` 도 점수가 있는 증강 수만큼 확장 가능.
2. **도감 83 → 239종**: 증바GG 2026-12-29 기준 239종(등급·티어·픽률·효과·별칭). 등급별 개수는 lum.gg 표기(프리즘 82·골드 91·실버 66)와 함께 원출처(증바GG) 표기를 우선 기록.
3. **챔피언 풀 24 → 173명(점진)**: 24명 밖은 점수 없는 상태가 유지되므로, 최소한 OP.GG·증바GG 티어표의 173명 목록·순위를 챔피언 티어 대조표로 함께 보관(우리 편집 티어와 나란히).
4. **초성 검색 정합**: 도구 페이지 검색에 허브와 동일한 `choseong()` 경로를 쓰거나, 최소한 placeholder 를 “증강명 · 줄임말(보건·거학)”으로 정정.

**P1 (신선도·정직성)**
5. **보정치 출처**: 10명분 `mod` 값에 출처 URL·확인일 추가, 나머지 12명은 “미대조” 사유를 명시. 공식 26.24 패치 노트의 아수라장 보정 항목과 교차 확인.
6. **`rates_patch` 라벨 정리**: `16.3`(merakianalytics 응답값)과 `patch 16.24` 병기, 로크처럼 `playRate` 가 비는 챔피언 처리 규칙(주 포지션 fallback) 문서화.
7. **`low_sample` 기준 재검토**: `games < 2,000` 146쌍이 `low_sample: false` — 기준(예: 1,000 또는 2,000)과 배지 표기를 분리.
8. **스냅샷 갱신 주기**: 12-26 스냅샷 → 12-29 라이브에서 픽률 0.1%p 변동 확인. 27.1 패치(2027-01-06) 직후 일괄 갱신 런북을 고정.

**P2 (확장)**
9. `counter_duos`(65/432)처럼 편집 관계를 늘리거나, LOL.PS처럼 “증강 → 추천 챔피언” 역방향 데이터를 도입해 3택 비교의 대안 근거로 쓸 수 있음(단, LOL.PS 수치 인용 시 출처·시점 표기).
10. `gold_diff_15` 는 432/432 null — 다른 공개 소스에서 확보되기 전까지는 현행처럼 null 유지(추측 금지).

---

## 5. 재현 방법

```bash
# 저장소 파일 집계 (2026-12-29, 기준 5680fae4)
python3 - <<'PY'
import json
s=json.load(open('data/lol/solo-snapshot.json')); d=json.load(open('data/lol/duo-synergy.json'))
m=json.load(open('data/lol/synergy-counter-meta.json')); h=json.load(open('data/lol/daily-honey-champs.json'))
print('solo', s['patch'], s['version'], s['checked_at'], s['champion_count'], len(s['keystones']), s['rates_patch'])
print('duo', d['patch'], d['checked_at'], len(d['duos']), d['counts'])
print('meta', m['patch'], m['data_checked'], m['status'], len(m['champions']), m['summary']['slots_missing_count'])
print('honey', h['patch'], h['basis_date'], len(h['today']), len(h['ranking']))
PY
# #lol-data(증강 83·augScores 7종/명) 집계와 라이브 대조는 감사 당시 임시 스크립트로 수행(커밋 없음).
```

- 라이브 확인 URL: `https://ddragon.leagueoflegends.com/api/versions.json` · `https://ddragon.leagueoflegends.com/cdn/16.24.1/data/ko_KR/champion.json` · `https://cdn.merakianalytics.com/riot/lol/resources/latest/en-US/championrates.json` · `https://jeungba.gg/augments/` · `https://jeungba.gg/champions/` · `https://jeungba.gg/champions/balance/` · `https://op.gg/ko/lol/modes/aram-mayhem` · `https://lol.ps/aram-mayhem` · `https://lum.gg/ko/lol/aram-mayhem/augments` · `https://aramgg.com/ko/augments` · `https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/`
- 미확인 항목: OP.GG 챔피언별 페이지의 증강별 수치(JS 렌더로 텍스트 추출에서 미노출) · LOL.PS 수치의 원 표본 규모 · 칼바람 전체 보정치의 공식 원문(스킬 수치만 확인).
