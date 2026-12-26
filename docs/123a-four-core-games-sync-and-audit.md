# 123-A — 4대 게임(LoL 증바람·TFT·포켓몬 챔피언스·아크 레이더스) 데이터·기준일 동기화 및 무결성 리포트

> 확인 시각: **2026-12-26 02:35 KST** (웹 검색·공식 페이지 열람 02:35~03:20 KST)
> 기준 `source`: `95b1014f30880dfbe59691e417007196c70eb476` (PR #211 통합 배포본) → 브랜치 `feat/123a-four-core-games-sync-and-audit`
> 범위: 신규 `scripts/four_games_integrity_audit.py`, `tests/123a/test_123a_four_games_sync.py`, 이 문서 + 최소 정합성 수정 3곳(`site/extra/arc-raiders/index.html`, `site/extra/lol/index.html`, `docs/BRAND-DOMAIN-AUDIT.md`) + `tests/m1c-arc/test_arc_m1c.js` 기대값 1건 갱신. **CSS·레이아웃 무수정 · `dist/**` 미커밋 · 열린 PR 브랜치 무수정 · 병합·운영 배포 없음.**

## 1. 열린 PR 변경 파일 교집합 점검

2026-12-26 02:35 KST 기준 열린 PR(#212~#224)의 변경 파일 목록(`gh pr diff --name-only`)을 먼저 확인했습니다. 이 PR이 추가·수정하는 파일과 **교집합이 있는 열린 PR은 0건**입니다.

| 열린 PR | 브랜치 | 이번 작업과 겹칠 수 있는 파일 | 교집합 |
|---|---|---|---|
| #214 (119-A) | `feat/119a-zero-result-data-coupons-and-tests` | `data/apps.json`, `site/static/js/nexa-shared-data.js`, `tests/099a`·`111a`·`117a` 등 | **0** — 이 PR은 위 파일을 수정하지 않음. `data/apps.json`·`nexa-shared-data.js` 갱신 제안은 §7로 보류 |
| #212 (119-B) · #213 (119-C) · #215 (120-C) · #216 (120-B) | UI·접근성·SEO 감사 | `scripts/build.py`, `scripts/check_build.py`, CSS·JS | 0 |
| #217 (120-A) · #218 (121-C) · #219 (122-C) · #224 (122-A) | CMS·E2E·PII·Supabase | `supabase/`, `data/schemas/`, 각 테스트 | 0 |
| #220 (121-A) | `feat/121a-missions-audit-and-puzzles` | `data/game-data/silver-palace/*`, `scripts/missions_integrity_report.py` | 0 |
| #221 (121~125-B) · #222 (123-C) · #223 (124-C) | 통합 UX·허브 E2E·크롤 SEO | `tests/123c`, `tests/124c`, `CHANGELOG.md`, `HANDOFF.md` | 0 |

→ 4대 게임 허브(`site/extra/{lol,tft,pokemon,arc-raiders}/index.html`)와 `tests/m1c-arc/`는 열린 PR 중 어느 것도 건드리지 않아, 최소 수정 3곳은 충돌 없이 들어갈 수 있습니다.

## 2. 4대 게임 최신성 확인 (2026-12-26 02:35 KST)

### 2.1 요약

| 게임 | 공식 최신 정보 (2026-12-26 02:35 KST 열람) | `source` 현재 표기 | 판정 | 이 PR 수정 |
|---|---|---|---|---|
| **LoL 증바람** (ARAM: Mayhem) | 패치 **26.24**(PT 12-08 → KST 12-09)가 2026년 마지막 패치. 핫픽스는 12-10(Akshan)·12-11(Pyke)·12-15(Sion)이 마지막이고 이후 없음. 다음 패치 **27.1(27.01)은 2027-01-06(수, PT) → KST 01-07(목)**. Riot 11-16 개발자 업데이트에서 1월 ARAM: Mayhem 업데이트(과부하 증강·옛 증강 복귀 투표) 예고만 있고 패치 노트 미공개. Data Dragon 최신 **16.24.1** | `site/extra/lol/index.html`: `dataChecked.date 2026-12-15` · `patch 26.24` · `version 16.24.1` · 증강 83종·챔피언 24명·밸런스 보정 12명 · `KR · 2026-12-15 확인` | **변동 없음**(패치·증강·DDragon 모두 12-15 대조본과 동일) · **레거시 저장소 이슈 링크 1건 정정** | `site/extra/lol/index.html` 2행 (Partner → goldmir-95.github.io) |
| **TFT** | 패치 **19.2**(PT 12-15 → KST 12-16)가 현재. 12-18 미드패치(19.2b: 애니 보호막 325/375/525→300/350/475, 잭스 강화 공격 200/300/480→190/285/450) 이후 **2027-01-06(PT)까지 패치 없음**(19.3, KST 01-07 예상) | `tft-data`: `patch.currentVersion 19.2` · `sampleVersion 19.2` · `since 2026-12-15` · `checked 2026-12-20` · 덱 11종·아이템 36종·증강 20종(19.1 판단 유지) | **변동 없음**(19.2·체크일 12-20이 미드패치 12-18 뒤) · 단 편집 목록 `augFit` 7건이 현재 덱·증강 목록과 어긋남(§3.4·§7) | **0** (후속 제안만) |
| **포켓몬 챔피언스** | 공식 소식 목록 최신은 889(2027 Global Challenge III & IV Special Roster, 12-18 02:00~12-28 01:59 UTC), 908·905(점검 완료), 888(Beginner Pack), 887(Take On the 2027 Global Challenge III: 12-25 11:00~12-28 10:59 KST), 886·885·884·883 — 117-A(12-25 17:00) 이후 새 공식 소식 없음. `10M1NTRNR` 공식 공지 없음(추적기·매체 보도만). 12월 밸런스 패치는 12-02 점검 적용분(pokemon.com 11-18 게시)이 마지막. 공식 랭크배틀 스냅샷은 `2026-12-15 20:09 KST` 그대로 | `pkm-data`: 시즌 M-9 · 레귤 M-D(2026-12-02~2027-03-03 10:59) · `official 2026-12-15 20:09 KST` · 타입 18×18 상성표(324칸) · 몬스터 42종 · 출처 8종. `nexa-shared-data.js`의 `10M1NTRNR` `s=reported`·`expireDate 2026-12-31` | **변동 없음** · `10M1NTRNR` **미검증(제보만) 유지** · **D-5**(12-31 만료) | **0** |
| **아크 레이더스** (ARC Raiders) | 공식 뉴스 최신 = **Store Update 2.11.0(2026-12-22)**(Anchor Beard, EU 콘솔 전용 크로스플레이 시범 종료·토글 비활성화, 보안 업데이트, Lv.25 미만 Envoy Calendar 미표시 알려진 문제). 이전 2.10.0(12-15)·Live Update 2.9.0(12-08). 12-26 02:35까지 이후 패치 없음. 2.9.0·2.10.0·2.11.0 공식 패치 노트에 무기 피해·연사 변경 없음 | `arc-data`: 버전 `2.11.0 · 2026-12-22 기준` · 무기 26종 · ARC 26종 · 맵 7종. **스킬 트리 데이터 없음** | **변동 없음** · 사거리 결측 2종 중 **Stiletto = 위키 51.8로 정정**, Dolabra는 힙 20m·ADS 100m 이중 모드라 `null`(— 수치 없음) 유지 | `site/extra/arc-raiders/index.html` (Stiletto `range` 51.8 + 주석) |

### 2.2 LoL 증바람 — 26.24 유지, 레거시 이슈 링크 1건 정정

- **공식 확인**: League Wiki `V26.24` 핫픽스 절은 12-10(Akshan)·12-11(Pyke)·12-15(Sion 몬스터 피해 165%→125%)이 끝이고 이후 항목이 없습니다. Data Dragon 버전 API(`ddragon.leagueoflegends.com/api/versions.json`) 첫 항목은 **16.24.1**로 저장소의 `version`·`cdn`과 일치합니다. 27.01은 Riot 2027 패치 일정에서 **2027-01-06(PT)**(KST 01-07)로 확정되어 있고, ARAM: Mayhem 1월 업데이트는 Riot 개발자 업데이트(11-16)의 예고만 있습니다(과부하 증강, 옛 증강 복귀 투표 — **패치 노트 미공개, 수치 미확인**).
- **허브 데이터 실측**: 인게임 **10초 증강 3택 비교기**가 읽는 증강 83종(등급 프리즘 28·골드 31·실버 24 / 티어 S 20·A 20·B 23·C 12·D 8, 픽률 0.3~8.0%) · 챔피언 24명(티어 S+ 5·S 13·A 6) · **밸런스 보정치** 표시 12명(나머지 12명은 `mod` 값이 `null`로 "대조 전 숨김" 규칙 그대로) · 솔로랭크 10 · LCK 6. `bestAug` 24/24가 증강 목록 안에 있고, `augScores` 키 합집합도 증강 목록과 일치하며, 증강 이름 충돌 0·챔피언 id 충돌 0, 별칭 충돌 0입니다.
- **참고(항목 아님)**: 증바GG(26.24, 239종)·HexMayhem(235종)·LazyElo(235종) 등 집계 사이트의 전체 증강 수와 허브의 83종은 모집단이 다릅니다(허브는 26.24 한국 서버 표기로 대조한 편집 도감). 허브 문구가 "증강 도감 83종 · 패치 26.24"로 범위를 밝히고 있어 오류로 보지 않았습니다.
- **수정 1건**: `site/extra/lol/index.html`의 "GitHub 이슈" 제보 링크가 옛 저장소 `https://github.com/GoldMir-95/Partner/issues/new`를 가리키고 있었습니다(다른 6개 허브는 `GoldMir-95/goldmir-95.github.io/issues`). `docs/BRAND-DOMAIN-AUDIT.md` §3-3에 레거시로 기록돼 있던 항목으로, 리다이렉트가 아니라 실제로 옛 저장소 이슈 트래커로 열렸습니다(Partner 저장소는 public·이슈 활성이라 404는 아님). 다른 허브와 같은 **`https://github.com/GoldMir-95/goldmir-95.github.io/issues/new`** 로 2곳(정적 링크·`REPORT_ISSUE` 상수) 고쳤고, `docs/BRAND-DOMAIN-AUDIT.md` 행도 갱신했습니다.
- **보류한 것**: `dataChecked.date/본문 '확인 2026-12-15'`는 실제 재확인일이 12-26이지만 patch·증강 내용이 동일해 기준일 자체는 유효합니다. 이 값은 `tests/099a`가 `hub_checked == dataChecked.date == "2026-12-15"`로 고정하고 있고 PR #214가 같은 테스트 파일을 수정 중이라, 이번 PR에서는 건드리지 않았습니다.
- **출처**: Riot 26.24 패치 노트 <https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/> · League Wiki V26.24 <https://wiki.leagueoflegends.com/en-us/V26.24> · Data Dragon 버전 목록 <https://ddragon.leagueoflegends.com/api/versions.json> · Riot 2027 패치 일정(27.01 = 2027-01-06 PT) <https://www.hotspawn.com/league-of-legends/news/lol-patch-schedule-2027> · Riot TL;DW Season 1 2027 <https://www.leagueoflegends.com/en-us/news/dev/tldw-season-1-2027-dev-update---lol-website-article-lollol27-s1225r001/> · 집계: 증바GG <https://jeungba.gg/augments/> (26.24, 239종)

### 2.3 TFT — 19.2(+12-18 미드패치)가 현재, 19.3은 2027-01-06(PT)

- **공식 확인**: Riot 19.2 패치 노트(2026-12-15 19:00 UTC)에 이어 12-18 미드패치 절(Annie Shield 325/375/525 → 300/350/475, Jax Empowered Attack Damage 200/300/480 → 190/285/450)이 붙어 있고, "won't be patching again until January 6th"라고 밝힙니다. 서드파티(TFTips·Liquipedia)는 이 미드패치를 19.2b/19.2c로 부릅니다. 다음 패치 **19.3 = 2027-01-06(PT) → KST 01-07**.
- **허브 데이터 실측**: `patch.currentVersion = sampleVersion = 19.2`, `since 2026-12-15`, `checked 2026-12-20`(미드패치 12-18·12-19 이후). 덱 11종(티어 S 5·A 6, 유닛 88개, 덱별 7~9명) · 아이템 36종(재료 8종 조합, `a`/`b` 모두 재료 key 안) · 증강 20종 · `augFit` 5건. 덱 id·이름·아이템·재료·증강 중복 0, 덱별 아이템 이름 36종에 모두 존재, 덱 `src`는 11건 모두 `https://op.gg/ko/tft/meta-trends/comps`(JSON 출처 1종)이고 HTML에 공식 패치 노트·TFT 공식 업데이트 링크가 있습니다.
- 증강 티어는 화면에 "증강 19.1 기준 판단 유지"로 명시돼 있어 19.2 미반영이 오류가 아닙니다(16-18 미드패치의 애니·잭스 너프는 챔피언 수치라 증강 티어와 별개).
- **미수정 경고 7건(§3.4)**: `augFit`(증강 궁합) 편집 목록에 현재 덱 11종에 없는 덱 이름 1개(`하이퍼팝 코부코 리롤`)와 증강 20종 목록에 없는 증강 이름 6개(`교환의 장+`·`요리용 냄비`·`새로고침.exe`·`희귀 컬렉션`·`흐르는 눈물`·`간 큰 도박`)가 남아 있습니다. 화면은 덱이 없으면 링크 없는 굵은 글씨로, 증강은 글자만 표시하므로 깨진 링크·오류 표시는 아니지만, 19.2 덱·증강 목록과 맞추는 후속 정리가 필요합니다(편집 문구라 이번 PR에서는 손대지 않음).
- **출처**: Riot TFT 19.2 패치 노트(미드패치 포함) <https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/> · TFT 패치 일정 <https://tftanalytics.com/en/patch-schedule> · TFTips 19.2c <https://tftips.app/en/patches/19.2c> · OP.GG TFT <https://op.gg/ko/tft/meta-trends/comps>

### 2.4 포켓몬 챔피언스 — 공식 소식 변동 없음, `10M1NTRNR` 미검증 유지(D-5)

- **공식 소식 목록**(`champions-news.pokemon-home.com/en/`, 02:35 KST): 889 · 908 · 905 · 888 · 887 · 886 · 885 · 884 · 883 · 882 — 117-A(12-25 17:00)와 같습니다. 시리얼 코드·쿠폰 공지가 없고, 887(2027 Global Challenge III, KST 12-25 11:00~12-28 10:59, 3전 이상 참가 시 Sneasler)은 캘린더 `k-gc` 일정과 일치합니다. 12-02 점검으로 적용된 12월 밸런스(M-D 규정)가 마지막 패치이고 새 밸런스 공지가 없습니다.
- **활성 선물 `10M1NTRNR`**: `site/static/js/nexa-shared-data.js`의 활성 목록에 `s="reported"` · `expireDate=ends=2026-12-31` · `src=https://www.serebii.net/pokemonchampions/serialcode.shtml`로 있고, 4개 게임 코드 중 유일한 활성 쿠폰입니다. 2026-12-26 기준 **D-5**(12-31 만료). 공식 1차 출처가 여전히 확인되지 않아 **미검증(제보만) 유지**가 맞고 공식 승격은 하지 않았습니다.
- **상성표 정합성**: 타입 18종 × 18 = **324칸 전부** 채워져 있고 배수 분포는 0:8 · 0.5:61 · 1:204 · 2:51로 허용 집합 {0, 0.5, 1, 2} 밖이 0건입니다. 몬스터 42종(한글 이름·도감번호·key 중복 0, 타입 1~2개, 종족값 6개), `singles` 25·`doubles` 12·`comm` 20·`teams` 4·`mega` 8·`builds` 3·`items` 8·`sources` 8(모두 [이름, 설명, URL] 3문자열, 공식 `champions-news.pokemon-home.com` 포함). `singles`/`doubles`/`teams`/`builds` 등 도감 참조는 42종 안에 모두 있고, 전 사용률 집계인 `comm`·`risers`는 도감 밖 이름(예: 드닐레이브·마기라스)이 정상입니다.
- **기준일**: 공식 랭크배틀 스냅샷 `2026-12-15 20:09 KST`(284종), 커뮤니티 최근 7일 `2026-12-15 기준`(175팀). 공식 배틀데이터가 12-15 뒤 새로 갱신됐는지는 이번에 재수집하지 않았습니다(§7 한계).
- **출처**: 포켓몬 챔피언스 공식 소식 <https://champions-news.pokemon-home.com/en/> · 2027 Global Challenge III & IV Special Roster <https://champions-news.pokemon-home.com/en/page/889.html> · 12월 밸런스 패치(pokemon.com, 11-18) <https://www.pokemon.com/us/news/pokemon-champions-balance-patch-update-december-2026> · Serebii <https://www.serebii.net/pokemonchampions/serialcode.shtml>

### 2.5 아크 레이더스 — 2.11.0(12-22) 유지, Stiletto 사거리 정정, 스킬 트리 데이터는 없음

- **공식 확인**: `arcraiders.com/news` 최신은 **Store Update 2.11.0(2026-12-22)**(Anchor Beard, 콘솔 전용 크로스플레이 시범 종료·토글 비활성화, 계정 보안 강화, Lv.25 미만 Envoy Calendar 미표시 알려진 문제). 12-26 02:35까지 2.11.0 이후 새 공지 없음. 2.9.0·2.10.0·2.11.0 노트에 무기 피해·연사 변경 없음 — 허브의 "2.11.0 · 2026-12-22 기준"은 최신과 일치합니다.
- **무기 스탯**: `arc-data.weapons` 26종(탄약 6종·등급 5종·PvP 등급 S/A/B/C/✗·PvE S/A/B/C). 필수 필드 누락 0·중복 0. `slots: []`인 5종(Dolabra·Bantam·Jupiter·Rascal·Equalizer)은 위키가 모드 슬롯 "N/A"인 무기라 정상입니다.
- **수정 1건 — Stiletto 사거리**: `range: null` → **51.8**. ARC Raiders 위키 Stiletto 문서(<https://arcraiders.wiki/wiki/Stiletto>)의 `Range 51.8`을 확인했습니다(같은 값이 tierhall.app·gamer-guides.com 집계표에도 있습니다). 허브가 밝힌 수치 출처가 "ARC Raiders 위키 표"이므로 그 출처 값으로 채웠습니다. **Dolabra는 `null` 유지** — 위키가 `Range 20 m (Hipfire) | 100 m (ADS)` 이중 모드라 단일 숫자로 적지 않고 화면에 "— 수치 없음"으로 표시하는 기존 규칙(M1-C "수치 날조 금지")이 맞습니다. 그에 맞춰 `tests/m1c-arc/test_arc_m1c.js`의 결측 기대값을 Dolabra 기준으로 갱신하고 Stiletto 51.8m 체크를 추가했습니다.
- **스킬 트리 데이터: 없음(미보유)**. `arc-data`에는 `weapons`·`arc`·`maps` 3개 배열만 있고 스킬 트리 필드·파일이 전혀 없습니다. 참고 소스는 ARC Raiders 위키 Skills(<https://arcraiders.wiki/wiki/Skills>, Conditioning·Mobility·Survival 3계열)이며, 48개 스킬로 집계하는 서드파티도 있습니다. 허브에 "스킬 트리" 탭을 새로 만드는 일은 콘텐츠 추가라 이번 123-A 범위(동기화·무결성)에서 제외했고, 스킬 트리 데이터를 만들 때는 위키 표의 노드·최대 포인트·선행 조건·선택 노드(Option)를 필드로 요구하도록 점검 규칙을 추가해야 합니다(감사 스크립트가 `skills` 계열 키가 생기면 `F1`로 알립니다).
- **이벤트 표기**: 허브 "이번 달 일정"의 노마딕 엔보이(12-14~12-25)는 12-25 종료된 12월 일정으로 그대로 두었고, "점멸하는 불꽃" 무료 보상 패스는 12-28 마감으로 적혀 있습니다.
- **출처**: ARC Raiders 공식 뉴스 <https://arcraiders.com/news> · Store Update 2.11.0 <https://arcraiders.com/news/store-update-2-11-0> · ARC Raiders 위키 Weapons <https://arcraiders.wiki/wiki/Weapons> · Stiletto <https://arcraiders.wiki/wiki/Stiletto> · Dolabra <https://arcraiders.wiki/wiki/Dolabra> · Skills <https://arcraiders.wiki/wiki/Skills>

### 2.6 데이터 변경 판정

- 4개 게임 모두 **공식 최신 패치·버전·기준일 변동 없음** → 기준일·패치 표기 수정 0건(기존 기준일이 최신과 일치).
- 실제 출처로 확인된 오류 2건만 최소 수정: ① 아크 Stiletto `range: null` → `51.8`(위키 값) ② LoL 제보 링크 `GoldMir-95/Partner` → `GoldMir-95/goldmir-95.github.io`(레거시 저장소). 추측 수치·새 패치·제공되지 않은 스킬 트리 데이터는 넣지 않았습니다.
- `nexa-shared-data.js`(쿠폰 SSOT)와 `data/apps.json`은 수정하지 않았습니다(PR #214와 겹침, §7 참조).

## 3. 자동 점검 — `scripts/four_games_integrity_audit.py`

### 3.1 위치·역할·사용법

- **신규 단독 스크립트**(표준 라이브러리 + 117-A `unverified_code_audit.py`의 만료 파서 재사용). 각 허브의 인라인 JSON 블록(`lol-data`·`tft-data`·`pkm-data`·`arc-data`) 한 곳과 리딤 코드 SSOT(`site/static/js/nexa-shared-data.js`)만 읽습니다.
- 117-A `unverified_code_audit.py`(미검증 코드 11규칙)·111-A `coupon_audit.py`(만료·D-3/D-7)·121-A `missions_integrity_report.py`와 파일·규칙 ID가 겹치지 않는 별도 유틸입니다.
  ```bash
  python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 02:35
  python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 02:35 --json
  python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 02:35 --md
  python3 scripts/four_games_integrity_audit.py --as-of 2026-12-26 02:35 --strict   # 구조 오류(error)가 있을 때만 exit 2
  ```
- 기준일은 `--as-of`로 고정합니다(생략 시 지금 KST). 기본은 리포트 전용 exit 0이며 `check_build.py`·CI 워크플로는 이 스크립트를 호출하지 않습니다.

### 3.2 규칙표

| 규칙 | 코드 | 판정 | 수준 | 내용 |
|---|---|---|---|---|
| G1 | `basis_stale` | 기준일 경과 14일 초과 / 21일 초과 | info / warn | 게임별 기준일(LoL `dataChecked.date`, TFT `patch.checked`, 포켓몬 `meta.official`, 아크 `2.11.0 · YYYY-MM-DD 기준`) 신선도 |
| G2 | `basis_date_invalid` | 기준일 없음·해석 불가 | error | 기준일 필드 누락·형식 오류 |
| G3 | `basis_future` | 기준일이 `--as-of`보다 미래 | error | 날짜 역전 |
| D1 | `duplicate_id` | 목록 안 중복 key | error | LoL 증강 이름·챔피언 id·이름·솔로랭크 id / TFT 덱 id·이름·유닛·아이템·재료·증강 / 포켓몬 타입·몬스터 key·도감번호·한글명 / 아크 무기·ARC·맵 이름 |
| F1 | `required_field` | 필수 필드 누락 | error | 컬렉션별 필수 필드(아래 표) |
| F2 | `empty_field` | 필수 값이 빈 문자열·빈 배열 | error | `slots: []`(아크)·`items: []`(TFT 유닛)는 허용 |
| F3 | `dangling_reference` | 다른 목록 참조 실패 | warn | LoL `bestAug`·`augScores`·`augWhy`·카운터(24챔피언 풀) / TFT 유닛 아이템·재료 key·`augFit` 덱·증강 / 포켓몬 `singles`·`doubles`·`mega`·`builds`·`items`·`teams`·`landscape` |
| F4 | `invalid_value` | 허용값 밖 | error | LoL 등급(프리즘/골드/실버)·티어·픽률(0~100)·`active` 불리언·`mod` 키 4종 / TFT 덱 id 슬러그·티어·`pos`(행-열)·`star`(1~3) / 포켓몬 타입 색 `#RRGGBB`·몬스터 타입/종족값 / 아크 탄약·희귀도·PvP·PvE 등급·수치 시작·`range` 양수·`rounds` 정수 |
| F5 | `inconsistent_pair` | 서로 짝인 필드가 어긋남 | warn | LoL `nerf` 라벨 ↔ `mod` 값 유무, `dataChecked.patch` ↔ 증강 `patch`, `version` ↔ `cdn` |
| F6 | `optional_missing` | 화면에 "수치 없음"으로 명시된 선택 결측 | info | 아크 `range: null`(Dolabra — 힙/ADS 이중 모드) |
| T1 | `type_multiplier_outlier` | 포켓몬 상성 배수가 {0, 0.5, 1, 2} 밖 | error | 324칸 전수 |
| T2 | `type_chart_shape` | 18타입 정사각 행렬 아님 | error | 타입 18종·행/열 누락 |
| C1 | `coupon_dday` | 4개 게임 활성 쿠폰이 D-7 이내 | info(D-7~D-4) / warn(D-3~D-0) | 만료일은 그날 23:59:59 KST까지 유효로 계산 |
| C2 | `coupon_unverified` | 활성 쿠폰이 `s=reported`(제보만) | info | 공식 승격 금지 안내 |
| C3 | `coupon_expired_active` | 활성 목록인데 만료일 경과 | error | 만료 잔존 |
| C4 | `coupon_duplicate` | 같은 게임+코드 중복 | error | ACTIVE+EXPIRED 전체 |
| S1 | `source_url_invalid` | 출처 URL 형식 오류 | error | 스킴·호스트 없음, 공백 포함 |
| S2 | `source_official_missing` | 공식 도메인 출처 없음 | warn | 공식 도메인: leagueoflegends.com·lolesports.com·riotgames.com·pokemon-home.com·pokemonkorea.co.kr·pokemon.com·arcraiders.com·embark.games (`wiki.*` 제외) |
| S3 | `source_missing` | 출처 URL 없음 | error | JSON 출처 + HTML `<a href>` 모두 0 |
| S4 | `source_legacy` | 레거시 저장소·경로 링크 | warn | `GoldMir-95/Partner`·`/Partner/` |

- **필수 필드**: LoL 증강 `name·grade·effect·pick·tier·cat·active·patch·source`, 챔피언 `id·en·name·role·tier·bestAug·mod·square·runes·skillOrder·builds` / TFT 패치 `currentVersion·sampleVersion·since·checked`, 덱 `id·name·tier·tempo·lv·carry·traits·stats(avg·top4·pick·games)·units·src`, 유닛 `n·cid·c·items·pos`(`star` 선택), 아이템 `n·a·b·i·e`, 재료 `k·n·s·stat`, 증강 `n·g·t·e` / 포켓몬 `meta`(9키), 몬스터 `k·id·en·ko·t·s`, 출처 3문자열 / 아크 무기 `n·cls·ammo·rar·mode·dmg·rpm·mag·head·pvp·pve·slots·note·one`, ARC `n·k·cat·weak·tip·drop·xp`, 맵 `n·ko·rounds·dur·tip`. 소스 URL 규칙: 아크는 JSON 출처가 없어 HTML 링크(공식 `arcraiders.com`·`id.embark.games` 포함)로 판정합니다.

### 3.3 현재 실행 결과 (`--as-of "2026-12-26 02:35"`)

- **error 0 · warn 7 · info 3** (수정 반영 후, 2026-12-26 03:20 KST)
- 게임별 기준일·경과: LoL `2026-12-15` (11일) · TFT `2026-12-26` (0일) · 포켓몬 `2026-12-15` (11일) · 아크 `2026-12-22` (4일) — 모두 신선도 임계(14일) 안입니다. (126-A: TFT 를 2026-12-26 OP.GG 동기화 스냅샷으로 갱신해 `checked=2026-12-26` 기준)
- 경고 7건은 전부 TFT `augFit` 참조 누락(§2.3)이고, info 3건은 `10M1NTRNR` D-5(C1·C2)와 Dolabra 사거리 없음(F6)입니다.
- 수정 전에는 이 결과에 더해 ① 아크 Stiletto 결측(F6) ② LoL 레거시 링크(S4)가 있었고, 세는 과정에서 잡힌 TFT 유닛 `star` 선택 필드·아크 `slots: []`·LoL 솔로랭크(24챔피언 풀 밖)·포켓몬 `comm`(도감 밖 집계)은 정상 데이터로 확인해 규칙에서 제외했습니다.
- 게임별 건수·출처: LoL 증강 83·챔피언 24·솔로 10·LCK 6·보정 12 / 출처 7(JSON 3·HTML 7, 공식 lolesports.com) · TFT 덱 11·아이템 36·재료 8·증강 20·augFit 5 / 출처 4(JSON 1·HTML 4, 공식 teamfighttactics.leagueoflegends.com) · 포켓몬 타입 18·상성 324칸·몬스터 42·싱글 25·더블 12·comm 20·팀 4 / 출처 11(JSON 8·HTML 3, 공식 champions-news.pokemon-home.com) · 아크 무기 26·ARC 26·맵 7 / 출처 6(JSON 0·HTML 6, 공식 arcraiders.com·id.embark.games).
- 활성 쿠폰(4개 게임): `pokemon:10M1NTRNR` D-5 · 2026-12-31 · s=reported — 1건뿐(LoL·TFT·아크 활성 코드 0건).

### 3.4 기계 판독용 스냅샷

`python3 scripts/four_games_integrity_audit.py --as-of "2026-12-26 02:35" --json` 출력 그대로입니다. `tests/123a` 가 이 블록과 현재 데이터 실행 결과의 완전 일치를 검사합니다(데이터·기준일이 바뀌면 이 블록을 재생성).

<!-- 123A-AUDIT -->
```json
{
  "as_of": "2026-12-26 02:35 KST",
  "as_of_date": "2026-12-26",
  "games": {
    "lol": {
      "basis_date": "2026-12-15",
      "basis_age_days": 11,
      "patch": "26.24",
      "version": "16.24.1",
      "counts": {
        "augments": 83,
        "champs": 24,
        "solo": 10,
        "lck": 6,
        "grades": {
          "프리즘": 28,
          "골드": 31,
          "실버": 24
        },
        "aug_tiers": {
          "S": 20,
          "A": 20,
          "B": 23,
          "C": 12,
          "D": 8
        },
        "mod_verified": 12
      },
      "label": "LoL 증바람",
      "file": "site/extra/lol/index.html",
      "sources": {
        "total": 7,
        "json": 3,
        "html": 7,
        "official_hosts": [
          "lolesports.com"
        ],
        "legacy": []
      }
    },
    "tft": {
      "basis_date": "2026-12-26",
      "basis_age_days": 0,
      "patch": "19.2",
      "sample_version": "19.2",
      "since": "2026-12-15",
      "basis_checked": "2026-12-26",
      "counts": {
        "decks": 11,
        "items": 36,
        "components": 8,
        "augments": 20,
        "augFit": 5
      },
      "label": "TFT",
      "file": "site/extra/tft/index.html",
      "sources": {
        "total": 4,
        "json": 1,
        "html": 4,
        "official_hosts": [
          "teamfighttactics.leagueoflegends.com"
        ],
        "legacy": []
      }
    },
    "pokemon": {
      "basis_date": "2026-12-15",
      "basis_age_days": 11,
      "season": "M-9",
      "regulation": "M-D",
      "reg_period": "2026-12-02 ~ 2027-03-03 10:59",
      "official_snapshot": "2026-12-15 20:09 KST",
      "counts": {
        "types": 18,
        "chart_cells": 324,
        "multipliers": {
          "0": 8,
          "0.5": 61,
          "1": 204,
          "2": 51
        },
        "mons": 42,
        "singles": 25,
        "doubles": 12,
        "comm": 20,
        "teams": 4,
        "sources": 8
      },
      "label": "포켓몬 챔피언스",
      "file": "site/extra/pokemon/index.html",
      "sources": {
        "total": 11,
        "json": 8,
        "html": 3,
        "official_hosts": [
          "champions-news.pokemon-home.com"
        ],
        "legacy": []
      }
    },
    "arc-raiders": {
      "basis_date": "2026-12-22",
      "basis_age_days": 4,
      "version": "2.11.0",
      "online_version": null,
      "counts": {
        "weapons": 26,
        "arc": 26,
        "maps": 7,
        "range_missing": [
          "Dolabra"
        ],
        "skills_present": false
      },
      "label": "아크 레이더스",
      "file": "site/extra/arc-raiders/index.html",
      "sources": {
        "total": 6,
        "json": 0,
        "html": 6,
        "official_hosts": [
          "arcraiders.com",
          "id.embark.games"
        ],
        "legacy": []
      }
    }
  },
  "coupons": {
    "file": "site/static/js/nexa-shared-data.js",
    "verified_at": "2026-12-21 16:00 KST",
    "games": [
      "arc-raiders",
      "lol",
      "pokemon",
      "tft"
    ],
    "active_total": 1,
    "expiring_d7": [
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "s": "reported",
        "expiry": "2026-12-31",
        "dday": 5
      }
    ],
    "unverified": [
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "s": "reported",
        "expiry": "2026-12-31",
        "dday": 5
      }
    ],
    "checked": [
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "s": "reported",
        "expiry": "2026-12-31",
        "dday": 5
      }
    ]
  },
  "summary": {
    "errors": 0,
    "warnings": 7,
    "info": 3
  },
  "findings": [
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit 'True Damage 키아나 리롤' 증강 '간 큰 도박' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "간 큰 도박"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit '아리 패스트 8' 증강 '흐르는 눈물' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "흐르는 눈물"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit '잭스 슬로우 롤' 증강 '교환의 장+' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "교환의 장+"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit '잭스 슬로우 롤' 증강 '요리용 냄비' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "요리용 냄비"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit '하이퍼팝 코부코 리롤' 증강 '새로고침.exe' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "새로고침.exe"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit '하이퍼팝 코부코 리롤' 증강 '희귀 컬렉션' 이 증강 목록(20종)에 없음",
      "game": "tft",
      "item": "희귀 컬렉션"
    },
    {
      "rule": "F3",
      "level": "warn",
      "message": "augFit 덱 '하이퍼팝 코부코 리롤' 이 현재 덱 11종에 없음(링크 없이 표시됨)",
      "game": "tft",
      "item": "하이퍼팝 코부코 리롤"
    },
    {
      "rule": "C1",
      "level": "info",
      "message": "쿠폰 pokemon:10M1NTRNR — D-5 만료 임박 · 2026-12-31 · s=reported",
      "game": "pokemon",
      "item": "10M1NTRNR",
      "dday": 5
    },
    {
      "rule": "C2",
      "level": "info",
      "message": "쿠폰 pokemon:10M1NTRNR — 미검증(제보만) 유지 · D-5 · 2026-12-31",
      "game": "pokemon",
      "item": "10M1NTRNR",
      "dday": 5
    },
    {
      "rule": "F6",
      "level": "info",
      "message": "weapons 'Dolabra' — 사거리 수치 없음(null, 화면 '— 수치 없음')",
      "game": "arc-raiders",
      "item": "Dolabra"
    }
  ]
}
```

## 4. 이번 PR의 최소 정합성 수정

| 파일 | 변경 | 근거 |
|---|---|---|
| `site/extra/arc-raiders/index.html` | `arc-data` Stiletto `"range":null` → `"range":51.8` · `rangeText` 주석의 결측 예시를 Dolabra 단독으로 수정 | ARC Raiders 위키 Stiletto 문서 `Range 51.8` (2026-12-26 열람) |
| `site/extra/lol/index.html` | 제보 링크·`REPORT_ISSUE` 상수 `https://github.com/GoldMir-95/Partner/issues/new` → `https://github.com/GoldMir-95/goldmir-95.github.io/issues/new` (2곳) | 다른 6개 허브와 동일한 현 저장소 이슈 링크 · `docs/BRAND-DOMAIN-AUDIT.md` §3-3 레거시 항목 |
| `docs/BRAND-DOMAIN-AUDIT.md` | §3-3의 lol 레거시 링크 행을 123-A 정리 내용으로 갱신 | 위 수정과 문서 정합성 |
| `tests/m1c-arc/test_arc_m1c.js` | 사거리 결측 기대값 `['Dolabra','Stiletto']` → `['Dolabra']`, 결측 명시·우세 판정 체크를 Dolabra 기준으로 바꾸고 `Stiletto 51.8m` 체크 추가 | Stiletto 범위 수정 반영 |
| 신규 `scripts/four_games_integrity_audit.py` | 4대 게임 데이터 무결성 점검 (규칙 20개) | §3 |
| 신규 `tests/123a/test_123a_four_games_sync.py` | 스키마·중복 차단·상성·D-day·기준일·출처·스냅샷·CLI 회귀 테스트 | §5 |
| 신규 `docs/123a-four-core-games-sync-and-audit.md` | 이 문서 | — |

## 5. 회귀 테스트 — `tests/123a/test_123a_four_games_sync.py`

- 4개 게임 핵심 데이터 스키마: LoL 증강 83·챔피언 24·`dataChecked`(26.24/16.24.1) · TFT 덱 11·`patch`(19.2) · 포켓몬 타입 18·상성 18×18·몬스터 42·`meta` · 아크 무기 26·ARC 26·맵 7·버전 2.11.0.
- 합성 fixture 로 규칙별 차단 확인: 중복 ID(D1) · 필수 필드 누락(F1)·빈 값(F2) · 상성 배수 이상치(T1)·행렬 불일치(T2) · 기준일 해석 불가(G2)·미래(G3)·경과(G1) · 출처 URL 형식(S1)·공식 부재(S2)·없음(S3)·레거시(S4) · 쿠폰 D-day 경계(C1: D-7 info·D-3 warn·D-0 warn·D-8 제외) · 만료 잔존(C3) · 중복(C4) · 미검증(C2).
- 실제 데이터: `--as-of "2026-12-26 02:35"` 실행 결과 error 0, TFT `augFit` F3 7건, `10M1NTRNR` D-5(C1·C2), Dolabra F6 1건, Stiletto `range == 51.8`, LoL 제보 링크가 현 저장소를 가리킴, 문서 `<!-- 123A-AUDIT -->` 스냅샷과 완전 일치.
- CLI: `--json`/`--md`/기본 텍스트 출력, 기본 exit 0 · `--strict` 구성 오류 0에서도 0, `exit_code()` 정책(오류 있을 때만 2).

## 6. 변경 파일과 검증

- 변경: `site/extra/arc-raiders/index.html`, `site/extra/lol/index.html`, `docs/BRAND-DOMAIN-AUDIT.md`, `tests/m1c-arc/test_arc_m1c.js`
- 신규: `scripts/four_games_integrity_audit.py`, `tests/123a/test_123a_four_games_sync.py`, `docs/123a-four-core-games-sync-and-audit.md`
- 로컬 검증(2026-12-26 KST, HEAD 커밋 기준):
  - `python3 scripts/build.py --clean` 통과
  - `python3 scripts/check_build.py` **오류 0 · 경고 0**
  - `python3 tests/run_js_tests.py` 모든 스크립트 동작 확인
  - `pytest tests/123a/` 통과
  - `python3 scripts/four_games_integrity_audit.py --as-of "2026-12-26 02:35" --strict` exit 0 (error 0 · warn 7 · info 3)
- `dist/**` 미커밋 · 열린 PR 브랜치 무수정 · **Draft PR만 생성(병합·운영 배포 없음)**.

## 7. 한계와 후속 제안 (이번 PR 미반영)

- **TFT `augFit` 정리**: 폐기된 덱·증강 이름 7건(§2.3). 현재는 링크 없는 글씨로 내려가 오류 표시는 없습니다. 19.2 덱 11종·증강 20종 기준으로 `augFit`을 다시 쓸 때 정리 대상입니다.
- **LoL `dataChecked.date` 갱신**: 실제 재확인일은 12-26이지만 `tests/099a`가 2026-12-15를 고정하고 PR #214가 같은 파일을 수정 중이라 보류했습니다. PR #214 병합 뒤 12-26으로 올리고 `data_meta.hub_checked`·본문 "확인 2026-12-15" 3곳·테스트를 함께 맞추면 됩니다.
- **LoL 공식 패치 노트 출처가 데이터에 없음**: `dataChecked.sources` 3종은 증바GG·ARAM Mayhem·League Wiki이고(공식 도메인 출처는 HTML의 lolesports.com), 26.24 패치 노트 URL은 데이터 JSON에 없습니다. `dataChecked.sources`에 Riot 패치 노트 항목을 추가하면 감사의 공식 출처 판정이 더 분명해집니다.
- **포켓몬 공식 스냅샷 신선도**: 공식 랭크배틀 수치가 `2026-12-15 20:09 KST` 스냅샷이라 11일 경과 상태입니다. 12-15 이후 새 공식 배틀데이터가 나왔는지는 이번에 재수집하지 않았습니다(284종·사용률 전체를 다시 넣는 작업이라 별도 항목 권장).
- **아크 스킬 트리 데이터 없음**: `arc-data`에 스킬 트리 필드·파일이 없습니다. 새로 만들 때는 위키 `Skills` 표를 기준으로 노드·최대 포인트·선행 조건·선택 노드를 필드로 받아야 합니다(감사 스크립트가 `skills` 키가 생기면 F1로 알림).
- **`data/apps.json` 기준일**: `arc-raiders.updated=2026-12-20`이 허브의 `2.11.0 · 2026-12-22 기준`보다 이틀 이릅니다. `data/apps.json`은 PR #214가 수정 중이라 이번 PR에서는 건드리지 않았습니다.
- **한계**: 확인 시각 2026-12-26 02:35 KST까지 열람한 공개 페이지 기준입니다. 외부 링크 HTTP 확인에서 `jeungba.gg`·`metasrc.com`은 봇 차단(403)으로 `curl`에 막혔지만 페이지 열람(`web_fetch`)으로 정상 응답을 확인했습니다(깨진 링크 아님). 이후 새 패치·새 쿠폰·새 공지가 나오면 실행 시점의 `--as-of` 기준으로 다시 돌려야 합니다.
