# 117-A — LoL 증바람·포켓몬 챔피언스·명조 기준일 재동기화, 미검증 코드 점검 규칙, 결과 0건 검색어 기반 가이드·별칭 우선순위

> 확인 시각: **2026-12-25 17:00 KST** (웹 검색·공식 페이지 열람 17:00~17:40 KST)
> 기준 `source`: `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/117a-lol-pokemon-wuwa-sync-and-priorities`
> 범위: 신규 3파일(`docs/117a-patch-sync-unverified-audit-and-priorities.md`, `scripts/unverified_code_audit.py`, `tests/117a/test_117a_audit_and_priorities.py`)만. **기존 파일 수정 0 · CSS·레이아웃·데이터 SSOT 무수정 · 열린 PR 브랜치 무수정 · 병합·운영 배포 없음.** `dist/**`는 커밋하지 않습니다.

## 1. 열린 PR 변경 파일 교집합 점검

2026-12-25 17:0x KST `gh pr list -R GoldMir-95/goldmir-95.github.io --state open`으로 열린 PR(약 30건, #185~#206 포함)의 변경 파일 목록을 먼저 확인했습니다. 이 PR이 추가하는 3개 경로(`docs/117a-…`, `scripts/unverified_code_audit.py`, `tests/117a/…`)와 **교집합이 있는 열린 PR은 0건**입니다.

| 열린 PR | 브랜치 | 이번 작업과 겹칠 수 있는 파일 | 교집합 |
|---|---|---|---|
| #194 (111-A) | `feat/111a-sync-dates-and-coupon-audit-rules` | `data/apps.json`, `site/extra/wuwa/index.html`, `site/extra/calendar/index.html`, `site/extra/feed/index.html`, `scripts/coupon_audit.py`, `tests/111a/…` | **0** — 명조 12-24 18:00 KST 핫픽스·기준일 동기화를 이미 포함(§2.4에서 diff만 기록, 중복 수정 안 함) |
| #196 (112-B) | `feat/112b-browser-regression` | `data/apps.json`, `site/extra/wuwa/index.html`, `calendar`, `feed`, `scripts/build.py`, `site/static/js/search.js` … | 0 |
| #191 (110-A) | `feat/110a-search-aliases-and-core-game-data` | `data/apps.json`, `data/i18n.json`, `scripts/build.py`, `site/static/js/search.js` | 0 — 별칭 제안은 이 PR과 겹치므로 §4.4처럼 병합 후 별도 PR로 분리 |
| #195 (112-A) | `feat/112a-zero-result-search-and-pr189-194-audit` | `docs/112a-search-metrics-and-pr189-194-audit.md` (열린 PR, source 미반영) | 0 — 기존 검색 감사 결과를 §4.1에서 참고 인용 |
| #200·#201·#199·#198·#197·#193·#192·#189·#188·#187·#186·#185 | 104-A~114-B 문서·UI | 문서/UI/테스트 파일 | 0 |
| #202 (115-A) | `feat/115a-silver-palace-missions-schema` | `data/game-data/silver-palace/missions.json`, `scripts/validate_missions_sheet.py` | 0 |
| #203 (115-B) | `feat/115b-silver-palace-ux` | `site/extra/silver-palace/index.html` | 0 |
| #204 (116-A) | `feat/116a-supabase-search-events-and-pii` | `scripts/search_pii_guard.py`, `supabase/`, `docs/116a-…` | 0 — Supabase는 제안 스키마만 있고 라이브 데이터 없음(§4.1) |
| #205 (116-B) · #206 (117-B) | `feat/116b-…` · `feat/117b-…` | `scripts/build.py`, `search.js`, `hub.js`, CSS | 0 |

→ **파일 충돌을 피하기 위해 이번 PR은 위 3개 신규 파일만 추가**하고, 기존 데이터·화면·스크립트는 0줄 수정합니다. 데이터 변경 후보는 정확한 diff 제안으로만 남깁니다.

## 2. 3개 게임 최신성 확인 (2026-12-25 17:00 KST)

### 2.1 요약

| 게임 | 공식 최신 정보 (2026-12-25 17:00 KST 열람) | `source` 현재 표기 | 변동 · 판정 | 이 PR에서 수정 |
|---|---|---|---|---|
| **LoL 증바람** (ARAM: Mayhem) | 패치 **26.24**(PT 12-08, KST 12-09 적용)가 2026년 마지막 패치. ARAM: Mayhem 증강 9종 변경. 이후 핫픽스 12-10·12-11·12-15은 모두 SR/Classic(Akshan·Pyke·Sion)로 Mayhem 증강 변경 없음. 다음 패치 **27.1은 PT 2027-01-06(수) → KST 1-07(목)** 예정, 27.1에 ARAM: Mayhem 업데이트 예고(패치 노트 미공개). Data Dragon 최신 **16.24.1** | `site/extra/lol/index.html`: Data Dragon `16.24.1(2026-12-23 최신 버전 확인)`, 증강 이름·등급·효과 `26.24 한국 서버 표기 2026-12-15 대조`, 증강 83종·9종 변경 반영. `data/apps.json` `lol.updated=2026-12-20`. 캘린더 `l-next` 2027-01-07(checked 2026-12-21 16:00) | **변동 없음** — 12-25에도 최신 패치 26.24·DDragon 16.24.1 유지 | **0** (제안만: §2.2) |
| **포켓몬 챔피언스** | 공식 소식(12-25 조회) 최신: 2027 Global Challenge III & IV Special Roster, Maintenance Completion Notice(908·905), Beginner Pack, **Take On the 2027 Global Challenge III(887)**, MCS December(886), Battle Pass(885), Ranked M-9(884), Regular Roster M-D(883). **`10M1NTRNR` 쿠폰 공지 없음**. 스토어·공식 사이트·pokemon.com 뉴스 검색에서도 Blinkit 제휴 100 퀵 쿠폰 공지 미확인 | `site/static/js/nexa-shared-data.js`: `pokemon:10M1NTRNR` `s="reported"`, `expireDate=ends=2026-12-31`, `src=Serebii`, note `12-24 확인`(Serebii·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8 등 추적기·매체 보도, 공식 원문 불가). `/codes/` FAQ·noscript 동일. 캘린더 `k-gc` 2026-12-25 11:00~12-28 10:59(checked 12-21 16:00) | **변동 없음** — **미검증(제보만) 유지**, 공식 승격 금지. 12-31 표기 → **D-6** | **0** |
| **명조** (Wuthering Waves) | 4.0 「저물어 가는 고향, 아물지 않은 상처」 12-22 05:00~12:00 KST 점검 후 12:00 개막. 공식 KR 뉴스 최신 12-21 4.0 업데이트 내용(`detail/6066`), EN 패치 노트 `detail/6037`. **인게임 공지 「알려진 문제 및 업데이트 내용」 2026-12-24 17:00 UTC+8(=18:00 KST)**: 메카슈트 스턴트 동력 용량 소모 속도 오류 수정 + **별의 소리 ×80 보상**(연각 Lv.2 이상·우편 해금, 4.1 점검 전까지), 공명 해방 애니메이션·안나 모델·PC 크래시 등 수정. 직전 12-23 19:50 UTC+8 수정. **12-25 17:00 KST까지 추가 인게임 공지 없음**. 리딤 코드는 상시 `WUTHERINGGIFT` 1종만 유효, 신규 기간 한정 코드 없음 | `site/extra/wuwa/index.html`: 기준일 `4.0 공식 업데이트 내용 2026-12-23 대조`, 주요 일정 `2026-12-23 공식 공지 대조` — **12-24 18:00 KST 핫픽스 미반영**. `data/apps.json` `wuwa.updated=2026-12-20` (4.0 패치일 12-22보다 과거) | **변동 있음** — 12-24 18:00 KST 핫픽스·보상 새로 발생. **PR #194가 동일 동기화를 이미 포함** | **0** — PR #194 diff를 §2.4에 기록 |

### 2.2 LoL 증바람 — 26.24가 2026년 마지막 패치, 변동 없음

- 공식 패치 노트 **26.24**(2026-12-08 19:00 UTC 게시, KST 12-09): ARAM: Mayhem 절에 증강 9종 변경 — Hands Off The Talent(최대 사거리 추가 적중 피해 15%→22% bonus AD), Brass Blast(피해 범위 조정), Upgrade Sundered Sky(회복 9%→15%), Ultra Hydra(액티브·패시브 너프), Take 'em Down Down Down((75-275)+10% 미싱 HP), Titan's Resolve(스택 7→8), Big Shot(25% bonus AD→10% bonus AD+40), One-Hit Wonder(스킬 슬롯 가속도 전환), Surge Field(소환사 주문형으로 리워크).
- 26.24 핫픽스: 12-10(Akshan), 12-11(Pyke), 12-15(Sion 몬스터 피해 165%→125%) — **모두 ARAM: Mayhem 증강과 무관**.
- 다음 패치: Riot 2027 패치 일정(12-20 공개, 커뮤니티 집계) **27.1 = 2027-01-06(PT, 수)** → KST 1-07(목). Riot `/dev: Ranked Rush`(12-18)에 2027 시즌 1 설명, 27.1에 ARAM: Mayhem 업데이트가 포함된다는 일정 요약(패치 노트 자체는 미공개 — **예고일 뿐 내용 미확인**). 2026 랭크 시즌 3는 2027-01-06 23:59(서버 시간) 종료.
- Data Dragon 버전 API(`ddragon.leagueoflegends.com/api/versions.json`) 12-25 17:00 KST 조회 첫 항목 **16.24.1** — 저장소의 `16.24.1(2026-12-23 최신 버전 확인)`과 일치. `26.24` 증강 83종·9종 변경 표기도 26.24 공식 노트와 일치해 수정 불필요.
- 선택 제안(이 PR 미반영, 캘린더는 PR #194·#196과 겹침): `site/extra/calendar/index.html` `l-next` 노트에 "27.1에 ARAM: Mayhem 업데이트 예고(공식 패치 노트 미공개)" 한 줄 추가. 27.1 패치 노트가 2027-01-06(PT) 공개된 뒤 증강 변경을 `data/guides/lol-aram-mayhem-augment-guide.json`·`augScores`에 갱신할 것.
- 공식·1차 출처: Riot 26.24 패치 노트 <https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/> · League Wiki V26.24(핫픽스 목록) <https://wiki.leagueoflegends.com/en-us/V26.24> · Data Dragon 버전 목록 <https://ddragon.leagueoflegends.com/api/versions.json> · Riot `/dev: Ranked Rush` <https://www.leagueoflegends.com/en-us/news/dev/dev-ranked-rush/> · 2027 패치 일정 집계 <https://www.sheepesports.com/en/articles/league-of-legends-2027-patch-schedule/en> · <https://esports.gg/guides/league-of-legends/2027-lol-patch-schedule/>

### 2.3 포켓몬 챔피언스 — `10M1NTRNR`은 공식 원문 없음 → 미검증 유지(D-6)

- **공식 소식 목록**(`champions-news.pokemon-home.com/en/`, 12-25 17:00 KST): 889(GC III & IV Special Roster), 908·905(점검 완료), 888(Beginner Pack), 887(2027 Global Challenge III), 886(MCS December), 885(배틀패스 M-9), 884(랭크배틀 시즌 M-9), 883(M-D 로스터), 882(점검) — **시리얼 코드·쿠폰 공지가 없음**. 한국 공식 사이트(`pokemonkorea.co.kr/pokemon_champions`) 새 소식 목록 최신은 2026-06-17로 쿠폰 공지 없음. `pokemon.com` 뉴스 검색의 Quick Coupons 공지는 NAIC Twitch Drops(6월)·MCS 11월 참가 보상·출시(4월) 보상 등이며 `10M1NTRNR`·Blinkit 공지가 아님.
- **추적기·매체**(공식 아님): Serebii(2026-09-09~12-31, 인도 Blinkit 제휴, 전 지역 공용, 계정당 1회, 100 퀵 쿠폰) · PokéBase(2026-09-09~12-31) · GameRant(2026-09-11, 12-31 만료) · GamesRadar+(2026-12-01 갱신, 12-31) · Game8(2026-09-09 02:00 UTC~**2026-12-31 01:59 UTC** — 만료 시각을 UTC로 표기) · Beebom(2026-12-01 확인) · Pokeginer(2026-11-12 확인) · Pokedexmasters(2026-12-11).
- **판정**: 2026-12-25에도 공식 1차 출처(게임사 공지·공식 사이트)가 확인되지 않아 `reported`(미검증) 유지가 맞습니다. 추적기마다 만료 **날짜 12-31은 같지만 시각 표기는 다르므로**(Game8은 12-31 01:59 UTC = KST 10:59) 화면에는 기존처럼 날짜만 표기하고 시각을 덧붙이지 않습니다. 12-25 기준 **D-6**(2026-12-31 만료).
- **일정**: 공식 887(2027 Global Challenge III, 12-25 11:00~12-28 10:59 KST, 더블·레귤레이션 M-D, 3전 이상 참가 시 Sneasler)은 캘린더 `k-gc` 12-25 11:00~12-28 10:59(checked 2026-12-21 16:00)와 일치합니다. `k-code`·`/codes/`·`nexa-shared-data.js` 모두 변동 없음.
- 출처: 포켓몬 챔피언스 공식 소식 <https://champions-news.pokemon-home.com/en/> · Global Challenge III <https://champions-news.pokemon-home.com/en/page/887.html> · Serebii 시리얼 코드 <https://www.serebii.net/pokemonchampions/serialcode.shtml> · PokéBase <https://pokebase.app/pokemon-champions/mystery-codes> · Game8 <https://game8.co/games/Pokemon-Champions/archives/592095> · GameRant <https://gamerant.com/pokemon-champions-mystery-gift-code-quick-coupon/>

### 2.4 명조 — 12-24 18:00 KST 핫픽스(별의 소리 80) 확인, PR #194가 이미 동기화

- **12-25 17:00 KST 기준 확인**:
  - 공식 KR 뉴스 목록 최신 = **2026-12-21 「저물어 가는 고향, 아물지 않은 상처」 4.0 버전 업데이트 내용 안내** <https://wutheringwaves.kurogames.com/kr/main/news> (EN 패치 노트 `detail/6037`, 12-21). 12-24·12-25에 공식 웹 뉴스는 새로 게시되지 않았습니다.
  - 인게임 공지 「알려진 문제 및 업데이트 내용」: **2026-12-24 17:00 UTC+8 = 18:00 KST** — 메카슈트 스턴트 발동 시 동력 용량 소모 속도 오류 수정 + **보상 별의 소리 ×80**(연각 레벨 2 이상, 우편 해금, 4.1 업데이트 점검 시작 전까지) · 공명 해방 애니메이션 확률 오류 · 안나 모델 · 모니에 체험 대화 · PC 크래시 · DX11 「녹슨 뼈의 장송곡」 크래시 · PS5 크래시 등 수정. 직전 **12-23 19:50 UTC+8(20:50 KST)** 수정도 확인. 일본 위키 `wikiwiki.jp/w-w/更新情報`(인게임 공지 인용, Last-modified **2026-12-24 20:54 KST**)에 12-25 추가 항목 없음.
  - 공식 KR X(@WW_KR_Official) 최신 게시 = 2026-12-25 13:00 KST(04:00 UTC) 「띵조 아지트 in 강남」 첫날 현장 스케치(연극 회차), 12-24 23:30 KST 카페 회차 — 코드·패치 공지가 아닙니다.
  - 리딤 코드: 상시 `WUTHERINGGIFT` 1종만 사용 가능(기간 한정 0종). 4.0 방송 코드 3종(`NEWFEDERATION`·`CHAPTEROFTHEYEAR`·`MECHREADY`)은 12-14 01:00 KST 만료 유지. 12-25 15:00 갱신 Digwow도 활성 코드 목록에 새 코드 없음(WUWABASE 12-24 갱신 1개 사용 가능). → `nexa-shared-data.js` 변동 없음.
- **저장소 상태와 PR #194 교집합**: `source`의 `site/extra/wuwa/index.html`은 `4.0 공식 업데이트 내용 2026-12-23 대조`·`주요 일정 2026-12-23 공식 공지 대조`이고 12-24 18:00 KST 핫픽스가 없으며, `data/apps.json`은 `wuwa.updated=2026-12-20`입니다. 같은 변경을 **PR #194(111-A)가 이미** 아래처럼 포함합니다.
  - `site/extra/wuwa/index.html` diff(PR #194와 동일):
    ```diff
    - <p class="m1f-basis">기준일 — 4.0 공식 업데이트 내용 2026-12-23 대조 · 티어·도감은 3.8 기준(4.0 신규 2명 미반영) · 리딤 코드는 2026-12-21 확인</p>
    + <p class="m1f-basis">기준일 — 4.0 공식 업데이트 내용 2026-12-24 대조(12-24 18:00 KST 인게임 핫픽스 포함) · 티어·도감은 3.8 기준(4.0 신규 2명 미반영) · 리딤 코드는 2026-12-21 확인</p>
    - <span class="nx-sp">2026-12-23 공식 공지 대조 · KST</span>
    + <span class="nx-sp">2026-12-24 공식·인게임 공지 대조 · KST</span>
    + <tr><td><strong>4.0 인게임 핫픽스</strong></td><td class="num">12-24 18:00</td><td>스트라이더 메카슈트 스턴트 동력 용량 소모 오류 등 수정 · 별의 소리 80 보상(연각 Lv.2 이상·우편 해금, 4.1 점검 전까지) (완료)</td></tr>
    - <p class="mono">4.0 공식 업데이트 내용 2026-12-23 대조 · 티어·도감 3.8 기준 · 코드 2026-12-21 확인</p>
    + <p class="mono">4.0 공식 업데이트 내용 2026-12-24 대조(인게임 핫픽스 포함) · 티어·도감 3.8 기준 · 코드 2026-12-21 확인</p>
    ```
  - `data/apps.json`: `"updated_at": "2026-12-21" → "2026-12-24"`, `apps.wuwa.updated: "2026-12-20" → "2026-12-24"`.
  - PR #194에는 기존 테스트 문구 동기화(`tests/095a`, `tests/m1f-wuwa`, `tests/run_js_tests.py`)도 포함되어 있습니다.
- → **이 PR은 같은 파일을 다시 고치지 않습니다.** PR #194가 병합되지 않은 채 닫히면 위 diff를 그대로 쓰면 됩니다. 캘린더 `w-maint`/`w-open`의 `checked`는 `2026-12-21 16:00 KST` 그대로이며 일정 사실(12-22 05:00~12:00, 12:00 개막)은 변동 없어 수정 불필요합니다.
- 출처: 명조 공식 KR 뉴스 <https://wutheringwaves.kurogames.com/kr/main/news> · EN 4.0 패치 노트 <https://wutheringwaves.kurogames.com/en/main/news/detail/6037> · 인게임 공지 인용 <https://wikiwiki.jp/w-w/%E6%9B%B4%E6%96%B0%E6%83%85%E5%A0%B1> · KR 공식 X 집계 <https://www.teapawt.net/WW_KR_Official/rss> · 리딤 코드 <https://wuwabase.com/codes/> · <https://www.digwow.net/%EB%AA%85%EC%A1%B0-%EC%9B%8C%EB%8D%94%EB%A7%81-%EC%9B%A8%EC%9D%B4%EB%B8%8C/%EC%BF%A0%ED%8F%B0-%EB%AA%A8%EC%9D%8C/>

### 2.5 3개 게임 데이터 변경 판정

- **이 PR에서 기존 데이터 파일 수정 0건.** LoL·포켓몬은 변동 없음(포켓몬 `10M1NTRNR`은 미검증 유지), 명조 변동은 PR #194가 이미 처리합니다. 어느 경우에도 `nexa-shared-data.js`(쿠폰 SSOT)는 바뀌지 않습니다.
- 미반영 제안(열린 PR과 겹쳐 이 PR에서는 보류): ① 캘린더 `l-next` 노트에 27.1 ARAM: Mayhem 업데이트 예고 추가(§2.2) ② `data/apps.json` `pokemon.updated 2026-12-15 → 2026-12-21`(포켓몬 허브 데이터 확인일과 맞춤, PR #194·#191이 수정) ③ 캘린더 `w-maint`/`w-open` checked를 12-24로 갱신(PR #194가 수정).
- **한계**: 확인 시각 2026-12-25 17:00 KST까지 열람한 공개 페이지 기준입니다. 명조 인게임 공지의 12-24 18:00 KST 건은 공식 웹 뉴스에 아직 게시되지 않아(공식 KR 뉴스 최신 12-21) 게임 내 공지를 인용한 일본 위키 경유로 확인했습니다. 이후 추가 핫픽스·새 코드는 이 시각 이후 발생할 수 있습니다.

## 3. 미검증 코드 자동 점검 규칙 — `scripts/unverified_code_audit.py`

### 3.1 위치·역할·사용법

- **신규 단독 스크립트** `scripts/unverified_code_audit.py` (표준 라이브러리만 사용). SSOT는 `site/static/js/nexa-shared-data.js`의 `ACTIVE`·`EXPIRED` 배열 하나만 읽습니다.
- PR #194(111-A)의 `scripts/coupon_audit.py`(만료·D-3/D-7·캘린더 임박·`coupon_pages.py` import)와 **파일·함수·역할이 겹치지 않는 별도 유틸**입니다. 이쪽은 **미검증 코드·출처 유형(official/community/event)·D-7 만료 임박·중복·상태 불일치**에 집중합니다.
- 사용법:
  ```bash
  python3 scripts/unverified_code_audit.py --as-of 2026-12-25
  python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --json
  python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --md
  python3 scripts/unverified_code_audit.py --as-of 2026-12-25 --strict   # 구조 오류(error)가 있을 때만 exit 2
  ```
- 기준일은 `--as-of`로 고정합니다(생략 시 지금 KST). 기본은 **리포트 전용 exit 0**, `--strict`도 구조 오류(error)만 실패로 봅니다. `check_build.py`·CI 워크플로는 이 스크립트를 호출하지 않습니다.

### 3.2 규칙표

| 규칙 | 이름 | 판정 | 수준 | 내용 |
|---|---|---|---|---|
| U1 | `unverified_code` | 활성 코드가 `s=reported`이고 `report=success`·`verify` 없음 | warn | 미검증(제보만) 코드 탐지 |
| U2 | `verifying_split` | `verify=true` | warn | 출처마다 사용 가능/만료가 갈리는 '만료 확인 중' |
| U3 | `official_source_missing` | `s=official`인데 출처 호스트가 공식 도메인이 아님 | warn | 공식 출처(`official`) 부재 |
| U4 | `unofficial_source_only` | `s=reported`이고 출처가 보도(`event`)·커뮤니티(`community`) 단독 | warn | 공식 출처 없는 보도·커뮤니티 단독 코드 경고 |
| U5 | `expiring_d7` | 활성 코드 만료가 오늘부터 D-7 이내 (`0 ≤ D-day ≤ 7`) | info (D-3 이하 warn) | 만료 임박 목록 출력. 지난 코드는 U7 |
| U6 | `duplicate_code` | 같은 게임+코드가 ACTIVE/EXPIRED 전체에서 2회 이상(대소문자·공백 무시) | error | 중복 코드 |
| U7 | `expired_still_active` | 활성 목록인데 `s=dead`이거나 만료일 경과 | error | 상태 불일치(만료 잔존) |
| U8 | `expired_bucket_not_dead` | EXPIRED 목록인데 `s != dead` | error | 상태 불일치 |
| U9 | `missing_source` | `src` 없음 또는 `http(s)` URL 아님 | error | 출처 누락 |
| U10 | `status_conflict` | `verify`와 `report=success` 동시 · `s=official`에 `verify`/`report=success` · 허용 외 `s` 값(허용 `official`·`reported`·`dead`) | warn/error | 상태 불일치 |
| U11 | `date_conflict` | `expireAt`·`ends`·`expireDate`의 날짜 부분이 서로 어긋남 | warn | 상태 불일치 |

- 출처 유형(`source_kind`): **official** = 게임사 공식 사이트·공식 운영 커뮤니티(`elementagames.com`·`hoyoverse.com`·`hoyolab.com`·`kurogames.com`·`pokemon-home.com`·`pokemonkorea.co.kr`·`pokemon.com`·`leagueoflegends.com`·`riotgames.com`) / **community** = 사용자 게시판·위키(`reddit.com`·`ruliweb.com`·`dcinside.com`·`naver.com`·`wikiwiki.jp`·`discord.com` 등) / **event** = 그 밖의 매체·추적기 / **missing** = URL 없음·형식 오류.
- 날짜만 있는 만료(`expireDate`·`ends`)는 **그날 23:59:59 KST까지 유효**으로 해석하고, D-day는 만료일 − 기준일(일수)로 계산합니다. `--d7 N`으로 임박 일수를 바꿀 수 있습니다.

### 3.3 현재 SSOT 실행 결과 (`--as-of "2026-12-25 17:00"`)

- 활성 **40** / 만료 기록 **37** (데이터 점검 시각 `2026-12-21 16:00 KST`) — 119-A 12-25 재점검에서 신규 미검증 2건 추가(원신 `IVYY41SS212I`·스타레일 `5A5VAMGNBAV3`)
- 활성 상태: 공식 확인 **15** · 사용 성공 제보 **1**(`JPOOH`) · 미검증(제보만) **18** · 만료 확인 중 **6** · 만료 잔존 **0**
- 결과: **error 0** · warn **48** · info **2** — warn 48 = U1 미검증 18 + U2 판정 갈림 6 + U4 보도·커뮤니티 단독 24(미검증 18 + 판정 갈림 6, 모두 `s=reported`이고 공식 출처 없음) · info 2 = U5 D-7 2건
- **D-7 이내 만료 임박 (기준일 2026-12-25)**:
  | 게임 | 코드 | 만료 | D-day | 상태 · 출처 |
  |---|---|---|---|---|
  | 원신 | `PJ2KEBRAYSRM` | 2026-12-29 (추적기 일부 12-30 표기) | **D-4** | 공식 확인 · 원석 60 · 공식(genshin.hoyoverse.com) |
  | 포켓몬 챔피언스 | `10M1NTRNR` | 2026-12-31 | **D-6** | 미검증(제보만) · 퀵 쿠폰 100장 · event(Serebii·추적기) |
- 미검증 18종: 실버 팰리스 `SP1214`·`SP777`·`SP888`·`SILVERGIFT` / 원신 `ULBBS93Q1I7R`·`QYJWFB784MFL`·`YSUQJBOHAYII`·`QYJW92K1DS3X`·`QYJW21ZVV5Z8`·`QYJWQVRI39BE`·`KHTQ9H12ZRJO`·`GS73XANLRT`·`GS73XANALH`·`QIZSPTZEZGVG`·`IVYY6F3FI6ZM`·`IVYY41SS212I` / 스타레일 `5A5VAMGNBAV3` / 포켓몬 챔피언스 `10M1NTRNR`
- 판정 갈림 6종: 실버 `SILVERPALACESPB` / 원신 `CDOF4X83H7X2` / 명조 `DVME2MOHOQJT` / 스타레일 `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F`
- 구조 오류(error) **0** — 중복 0 · 출처 누락 0 · 만료 잔존 0 · EXPIRED 비정상 0 · 상태/날짜 불일치 0. 공식 확인 코드 중 공식 도메인 출처가 없는 코드 0.
- 해석: `10M1NTRNR`은 미검증(U1·U4)이면서 D-7 임박(U5)에 동시에 잡힙니다. 날짜가 지나면 U7이 잡으므로 수동 강등 누락을 바로 알 수 있고, 공식 출처가 확인되면 `s=official`+공식 URL로 승격한 뒤 U3·U4가 사라지는지 확인하면 됩니다.

### 3.4 기계 판독용 스냅샷

`python3 scripts/unverified_code_audit.py --as-of "2026-12-25 17:00" --json` 출력 그대로입니다. `tests/117a` 가 이 블록과 현재 SSOT 실행 결과의 완전 일치를 검사합니다(SSOT가 바뀌면 이 블록을 재생성).

<!-- 117A-AUDIT -->
```json
{
  "as_of": "2026-12-25 17:00 KST",
  "as_of_date": "2026-12-25",
  "dataset": {
    "file": "site/static/js/nexa-shared-data.js",
    "verified_date": "2026-12-21",
    "verified_at": "2026-12-21 16:00 KST",
    "active_total": 40,
    "expired_total": 37,
    "active_by_state": {
      "official_active": 15,
      "user_reported_success": 1,
      "unverified": 18,
      "verifying_split": 6,
      "expired_overdue": 0,
      "invalid_status": 0
    }
  },
  "summary": {
    "errors": 0,
    "warnings": 48,
    "info": 2
  },
  "lists": {
    "unverified": [
      {
        "g": "silver",
        "code": "SP1214",
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/",
        "note": "매체 보도만 된 코드 · 공식 발표·직접 사용 확인 없음 · 서버에 따라 막힐 수 있음 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "silver",
        "code": "SP777",
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "silver",
        "code": "SP888",
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "silver",
        "code": "SILVERGIFT",
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "genshin",
        "code": "ULBBS93Q1I7R",
        "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 마법 광물 5 · 회복 음식 2종",
        "expiry": "",
        "dday": null,
        "source_kind": "official",
        "src": "https://www.hoyolab.com/article/47822476",
        "note": "12-16 공식 게시 직후 추적기·팬 계정에서 확인된 코드 · 공식 목록에는 아직 없음 · 만료일 미표기 · 보상은 HoYoLAB 코드 목록 표"
      },
      {
        "g": "genshin",
        "code": "QYJWFB784MFL",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://raoncommu.com/board/genshin-impact/985",
        "note": "11-08~14 추적기·커뮤니티 등재 · 공식 계정 게시 확인 안 됨(위키는 X 게시를 인용) · 만료일 미표기 · 12-23 확인(추적기 활성"
      },
      {
        "g": "genshin",
        "code": "YSUQJBOHAYII",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "2027-02-12",
        "dday": 49,
        "source_kind": "event",
        "src": "https://www.digwow.net/",
        "note": "한 추적기만 2027-02-12 만료로 표기 · 다른 곳은 미표기"
      },
      {
        "g": "genshin",
        "code": "QYJW92K1DS3X",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://www.digwow.net/",
        "note": "QYJW 묶음 제보 코드 · 한 곳에서만 확인"
      },
      {
        "g": "genshin",
        "code": "QYJW21ZVV5Z8",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://www.digwow.net/",
        "note": "QYJW 묶음 제보 코드 · 만료일 미표기"
      },
      {
        "g": "genshin",
        "code": "QYJWQVRI39BE",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://www.digwow.net/",
        "note": "QYJW 묶음 제보 코드 · 만료일 미표기"
      },
      {
        "g": "genshin",
        "code": "KHTQ9H12ZRJO",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://www.digwow.net/",
        "note": "제보만 · 원석 60 계열"
      },
      {
        "g": "genshin",
        "code": "GS73XANLRT",
        "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://timesaver.gg/blog/genshin-impact-codes-october-2026",
        "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 일부 추적기는 12-24 만료로 표기, 다른 목록은 만료일 미"
      },
      {
        "g": "genshin",
        "code": "GS73XANALH",
        "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://codes.andxo.com/genshin-impact/codes",
        "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 만료일 미표기 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "genshin",
        "code": "QIZSPTZEZGVG",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes",
        "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "genshin",
        "code": "IVYY6F3FI6ZM",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes",
        "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인(추적기 목록 대조)"
      },
      {
        "g": "genshin",
        "code": "IVYY41SS212I",
        "reward": "원석 60 · 모험가의 경험 5",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/genshin/codes/",
        "note": "12-24~25 추적기(GachaFeed 12-25 05:06 UTC·Fyba·Oculi·GameSkim)·HoYoLAB 코드 목록에서 확인 ·"
      },
      {
        "g": "starrail",
        "code": "5A5VAMGNBAV3",
        "reward": "성옥 50 · 신용 포인트 10,000",
        "expiry": "",
        "dday": null,
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/hsr/codes/",
        "note": "12-24 공식 게시 직후 추적기·팬 X에서 확인(GachaFeed·GNET·Fyba·GachaHaven·HoYoLAB 목록) · 공식 게시 원"
      },
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "reward": "퀵 쿠폰 100장",
        "expiry": "2026-12-31",
        "dday": 6,
        "source_kind": "event",
        "src": "https://www.serebii.net/pokemonchampions/serialcode.shtml",
        "note": "Serebii(THE POKÉMON COMPANY 공용 시리얼 코드·인도 Blinkit 제휴·2026-09-09~12-31)·PokéBase·G"
      }
    ],
    "verifying_split": [
      {
        "g": "silver",
        "code": "SILVERPALACESPB",
        "reward": "〈만물 연구〉 확장편 3 · 재연의 도금 책갈피 3 · 온스 20,000",
        "src": "https://gamecodestoday.com/silver-palace-codes",
        "note": "일부 서버에서 교환되지 않는다는 제보와 12-20 확인 추적기 다수의 사용 가능 표기가 갈림 · 엘리멘타 공식 발표 없음 · 12-21 확인(판"
      },
      {
        "g": "genshin",
        "code": "CDOF4X83H7X2",
        "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종",
        "src": "https://gachafeed.moe/ko/genshin/codes/",
        "note": "11-04 발견(추적기) · 12-16 추적기 목록에서 제외 · 12-23 GachaFeed 만료 분류(목록에서 사라짐) · 공식 만료 공지 없"
      },
      {
        "g": "wuwa",
        "code": "DVME2MOHOQJT",
        "reward": "별의 소리 20 · 클램 코인 20,000",
        "src": "https://levelrig.com/guides/wuthering-waves-codes",
        "note": "추적기 1곳만 활성 표기(12-16 확인), 다른 추적기는 만료로 분류해 판정 갈림 · 공식 게시 없음 · 12-21 확인(판정 갈림 유지)"
      },
      {
        "g": "starrail",
        "code": "5S6ZHRWTDNJB",
        "reward": "성옥 60",
        "src": "https://gachafeed.moe/ko/hsr/codes/",
        "note": "사이트마다 사용 가능·만료 판정이 갈림 · 9월부터 목록에 남아 있음 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료 · 12-21 "
      },
      {
        "g": "starrail",
        "code": "4TKSX77Y58QK",
        "reward": "성옥 30 · 여행 가이드 3 · 응축한 에테르 5 · 유실된 황금 파편 4 · 신용 포인트 20,000",
        "src": "https://gachafeed.moe/ko/hsr/codes/",
        "note": "판정 갈림 · 재료 비중이 큰 코드 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료·누락 · 12-21 확인(판정 갈림 유지)"
      },
      {
        "g": "starrail",
        "code": "CTK5DRQVT48F",
        "reward": "보상 표기 없음",
        "src": "https://gachafeed.moe/ko/hsr/codes/",
        "note": "판정 갈림 · 출처에 보상이 적히지 않음 · 12-20 확인 목록 1곳에만 활성 표기 · 12-21 확인(판정 갈림 유지)"
      }
    ],
    "official_source_missing": [],
    "unofficial_source_only": [
      {
        "g": "silver",
        "code": "JPOOH",
        "source_kind": "event",
        "src": "https://www.gamesradar.com/games/action-rpg/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SP1214",
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SP777",
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SP888",
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SILVERGIFT",
        "source_kind": "event",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SILVERPALACESPB",
        "source_kind": "event",
        "src": "https://gamecodestoday.com/silver-palace-codes"
      },
      {
        "g": "genshin",
        "code": "QYJWFB784MFL",
        "source_kind": "event",
        "src": "https://raoncommu.com/board/genshin-impact/985"
      },
      {
        "g": "genshin",
        "code": "CDOF4X83H7X2",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/genshin/codes/"
      },
      {
        "g": "genshin",
        "code": "YSUQJBOHAYII",
        "source_kind": "event",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJW92K1DS3X",
        "source_kind": "event",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJW21ZVV5Z8",
        "source_kind": "event",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJWQVRI39BE",
        "source_kind": "event",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "KHTQ9H12ZRJO",
        "source_kind": "event",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "GS73XANLRT",
        "source_kind": "event",
        "src": "https://timesaver.gg/blog/genshin-impact-codes-october-2026"
      },
      {
        "g": "genshin",
        "code": "GS73XANALH",
        "source_kind": "event",
        "src": "https://codes.andxo.com/genshin-impact/codes"
      },
      {
        "g": "genshin",
        "code": "QIZSPTZEZGVG",
        "source_kind": "event",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"
      },
      {
        "g": "genshin",
        "code": "IVYY6F3FI6ZM",
        "source_kind": "event",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"
      },
      {
        "g": "genshin",
        "code": "IVYY41SS212I",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/genshin/codes/"
      },
      {
        "g": "wuwa",
        "code": "DVME2MOHOQJT",
        "source_kind": "event",
        "src": "https://levelrig.com/guides/wuthering-waves-codes"
      },
      {
        "g": "starrail",
        "code": "5A5VAMGNBAV3",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "starrail",
        "code": "5S6ZHRWTDNJB",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "starrail",
        "code": "4TKSX77Y58QK",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "starrail",
        "code": "CTK5DRQVT48F",
        "source_kind": "event",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "source_kind": "event",
        "src": "https://www.serebii.net/pokemonchampions/serialcode.shtml"
      }
    ],
    "expiring_d7": [
      {
        "g": "genshin",
        "code": "PJ2KEBRAYSRM",
        "s": "official",
        "verify": false,
        "expiry": "2026-12-29",
        "date_only": true,
        "dday": 4,
        "urgent": false,
        "reward": "원석 60 · 모험가의 경험 5",
        "source_kind": "official"
      },
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "s": "reported",
        "verify": false,
        "expiry": "2026-12-31",
        "date_only": true,
        "dday": 6,
        "urgent": false,
        "reward": "퀵 쿠폰 100장",
        "source_kind": "event"
      }
    ],
    "duplicates": [],
    "status_mismatches": [],
    "missing_source": []
  },
  "findings": [
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:GS73XANALH — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "GS73XANALH",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:GS73XANLRT — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "GS73XANLRT",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:IVYY41SS212I — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "IVYY41SS212I",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:IVYY6F3FI6ZM — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "IVYY6F3FI6ZM",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:KHTQ9H12ZRJO — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "KHTQ9H12ZRJO",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:QIZSPTZEZGVG — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "QIZSPTZEZGVG",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:QYJW21ZVV5Z8 — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "QYJW21ZVV5Z8",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:QYJW92K1DS3X — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "QYJW92K1DS3X",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:QYJWFB784MFL — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "QYJWFB784MFL",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:QYJWQVRI39BE — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "QYJWQVRI39BE",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:ULBBS93Q1I7R — 미검증(제보만) · 출처 official",
      "g": "genshin",
      "code": "ULBBS93Q1I7R",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "genshin:YSUQJBOHAYII — 미검증(제보만) · 출처 event",
      "g": "genshin",
      "code": "YSUQJBOHAYII",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "pokemon:10M1NTRNR — 미검증(제보만) · 출처 event",
      "g": "pokemon",
      "code": "10M1NTRNR",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "silver:SILVERGIFT — 미검증(제보만) · 출처 event",
      "g": "silver",
      "code": "SILVERGIFT",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "silver:SP1214 — 미검증(제보만) · 출처 event",
      "g": "silver",
      "code": "SP1214",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "silver:SP777 — 미검증(제보만) · 출처 event",
      "g": "silver",
      "code": "SP777",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "silver:SP888 — 미검증(제보만) · 출처 event",
      "g": "silver",
      "code": "SP888",
      "bucket": "active"
    },
    {
      "rule": "U1",
      "level": "warn",
      "message": "starrail:5A5VAMGNBAV3 — 미검증(제보만) · 출처 event",
      "g": "starrail",
      "code": "5A5VAMGNBAV3",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "genshin:CDOF4X83H7X2 — 판정 갈림(만료 확인 중)",
      "g": "genshin",
      "code": "CDOF4X83H7X2",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "silver:SILVERPALACESPB — 판정 갈림(만료 확인 중)",
      "g": "silver",
      "code": "SILVERPALACESPB",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "starrail:4TKSX77Y58QK — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "4TKSX77Y58QK",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "starrail:5S6ZHRWTDNJB — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "5S6ZHRWTDNJB",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "starrail:CTK5DRQVT48F — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "CTK5DRQVT48F",
      "bucket": "active"
    },
    {
      "rule": "U2",
      "level": "warn",
      "message": "wuwa:DVME2MOHOQJT — 판정 갈림(만료 확인 중)",
      "g": "wuwa",
      "code": "DVME2MOHOQJT",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:CDOF4X83H7X2 — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "CDOF4X83H7X2",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:GS73XANALH — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "GS73XANALH",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:GS73XANLRT — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "GS73XANLRT",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:IVYY41SS212I — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "IVYY41SS212I",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:IVYY6F3FI6ZM — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "IVYY6F3FI6ZM",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:KHTQ9H12ZRJO — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "KHTQ9H12ZRJO",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:QIZSPTZEZGVG — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "QIZSPTZEZGVG",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:QYJW21ZVV5Z8 — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "QYJW21ZVV5Z8",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:QYJW92K1DS3X — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "QYJW92K1DS3X",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:QYJWFB784MFL — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "QYJWFB784MFL",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:QYJWQVRI39BE — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "QYJWQVRI39BE",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "genshin:YSUQJBOHAYII — 공식 출처 없이 event 단독 코드",
      "g": "genshin",
      "code": "YSUQJBOHAYII",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "pokemon:10M1NTRNR — 공식 출처 없이 event 단독 코드",
      "g": "pokemon",
      "code": "10M1NTRNR",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:JPOOH — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "JPOOH",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:SILVERGIFT — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "SILVERGIFT",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:SILVERPALACESPB — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "SILVERPALACESPB",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:SP1214 — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "SP1214",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:SP777 — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "SP777",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "silver:SP888 — 공식 출처 없이 event 단독 코드",
      "g": "silver",
      "code": "SP888",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "starrail:4TKSX77Y58QK — 공식 출처 없이 event 단독 코드",
      "g": "starrail",
      "code": "4TKSX77Y58QK",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "starrail:5A5VAMGNBAV3 — 공식 출처 없이 event 단독 코드",
      "g": "starrail",
      "code": "5A5VAMGNBAV3",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "starrail:5S6ZHRWTDNJB — 공식 출처 없이 event 단독 코드",
      "g": "starrail",
      "code": "5S6ZHRWTDNJB",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "starrail:CTK5DRQVT48F — 공식 출처 없이 event 단독 코드",
      "g": "starrail",
      "code": "CTK5DRQVT48F",
      "bucket": "active"
    },
    {
      "rule": "U4",
      "level": "warn",
      "message": "wuwa:DVME2MOHOQJT — 공식 출처 없이 event 단독 코드",
      "g": "wuwa",
      "code": "DVME2MOHOQJT",
      "bucket": "active"
    },
    {
      "rule": "U5",
      "level": "info",
      "message": "genshin:PJ2KEBRAYSRM — D-4 만료 임박 · 2026-12-29 · 원석 60 · 모험가의 경험 5",
      "g": "genshin",
      "code": "PJ2KEBRAYSRM",
      "bucket": "active",
      "dday": 4
    },
    {
      "rule": "U5",
      "level": "info",
      "message": "pokemon:10M1NTRNR — D-6 만료 임박 · 2026-12-31 · 퀵 쿠폰 100장",
      "g": "pokemon",
      "code": "10M1NTRNR",
      "bucket": "active",
      "dday": 6
    }
  ]
}
```

## 4. 결과 0건 검색어 TOP 20 기반 신규 가이드·별칭 우선순위

### 4.1 데이터 원천과 한계 — **실제 라이브 0건 원문 미수집**

- **미수집(실측 아님)**: **실제 라이브 GA4/Supabase 결과 0건 원문은 아직 수집하지 못했습니다.**
  - **GA4**: 로그인·연동 전이라 실시간 검색 로그를 받을 수 없고, 설계상 `search`·`search_no_result` 이벤트는 `has_q`·`q_len`만 보내고 **검색어 원문 `q`를 전송하지 않습니다**(PR #195 112-A 문서 §2.1). GA4만으로는 일별 0건 비율만 계산할 수 있고 검색어별 목록은 산출 불가입니다.
  - **Supabase**: PR #204(116-A)의 `supabase/schema.sql`·`analytics.sql`은 **제안 스키마**일 뿐 프로젝트·자격증명·적재 행이 없습니다. `search_events` 라이브 행 0건, 조회 불가.
  - 따라서 이 문서의 표본 수치는 **실측이 아니라 추정/표본 기반 우선순위**입니다. 실측 수치로 인용하지 마세요.
- **그래도 만든 근거(모두 `source`에서 확인 가능한 범위)**:
  1. **기존 검색 감사(PR #195 112-A, 열린 PR · source 미반영)** — 합성 78건 표본의 TOP 20 중 3개 게임 관련 항목: `보석건틀릿`(11위, n=2·empty=2), `10m1ntrnr`(12위, n=2·empty=2), `상성표`(13위, n=2·empty=2), `증강3택`(14위, n=2·empty=2). 112-A는 이 표본이 **규칙 검증용 합성 데이터이며 실제 측정값이 아니라고** 이미 명시했습니다.
  2. **현재 `source` 빌드 색인 대조** — `python3 scripts/build.py --clean` 재빌드 산출 색인(`dist/assets/data/search.json`, **399항목** · ko 145항목 · 가이드 84항목)에 `site/static/js/search.js`의 `normalize()`·`scoreEntry()`·`filter()`를 그대로 이식한 로컬 탐색으로 후보 24검색어를 조회해 **24종 모두 0건**임을 재확인했습니다. 참고로 커밋된 `dist/`(2026-12-24 16:34 빌드분)는 새 가이드 3편(`lol-aram-mayhem-augment-guide`·`maplestory-weekly-boss-crystal-guide`·`genshin-starrail-wuwa-stamina-routine-guide`)이 빠진 354항목이라, 재빌드 기준으로 대조했습니다. 이 재빌드에서 `증강3택`·`상성표`는 결과가 생겨(해소), 112-A에서 0건이던 `보석건틀릿`·`10m1ntrnr`은 여전히 0건입니다.
  3. **117-A 합성 표본(고정값)** — 3개 게임의 0건 후보만 모은 **합성 58건 · 24검색어**(top20 밖 4종 별도). 규칙·정렬·표 행 수를 결정론적으로 검증하기 위한 값이며 실측이 아닙니다. 112-A와 같은 고정 표본 스냅샷으로 문서에 남기고 `tests/117a`가 완전 일치를 검사합니다.
- **실측 수집이 열리면 할 일**: GA4는 일별 0건 비율만(검색어별은 불가), 검색어별 0건 목록은 112-A §2.4의 로컬 표본 내보내기(수동) 또는 Supabase 익명 검색 이벤트(원문 미전송 원칙 결정 선행)로만 산출합니다. 이 TOP 20은 그때 실측으로 교체할 **가설·우선순위**입니다.

### 4.2 정렬·집계 규칙

- 112-A(112-A §2.3.5) 규칙을 계승했습니다: 집계 키 = `squish(검색어)`(공백 제거·소문자·NFKC), 1자 검색어는 개별 행 대신 `기타(1자)`로 묶음(이번 후보 중 1자 없음), PII(이메일·전화) 제외, **정렬 = empty↓ → n↓ → last 최신↓ → 키 유니코드 코드포인트↑**.
- 창: 14일 KST `2026-12-11 00:00 ~ 2026-12-25 00:00`(112-A와 동일), 기준일 `2026-12-25`. 표본은 0건 검색 이벤트만 모았으므로 모든 행의 empty율은 100.00%이고, `n < 3`은 **표본 적음**으로 표시합니다.
- 표본 요약: 합성 이벤트 **58건** · 검색어 **24종**(전부 0건) → TOP 20 + TOP 20 밖 4종(`명조 업데이트`, `명조 4.0 픽업`, `포켓몬 챔피언스 대회`, `포켓몬 챔피언스 공략`, 각 n=1).
- 게임별 TOP 20 분포: **LoL 증바람 8 · 포켓몬 챔피언스 6 · 명조 6**.

### 4.3 결과 0건 검색어 TOP 20 (표본) · 신규 가이드/별칭 우선순위

> 아래 수치는 **합성 표본(미수집)** 기준입니다. "현재 색인 0건 확인"은 2026-12-25 `source` 재빌드 색인(399항목)에 대한 실제 조회 결과입니다.

| 순위 | 0건 검색어(표시) | 표본 n | 0건 | 0건율 | 게임 | 현재 색인 | 원인 | 제안 유형 | 제안 내용 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 보석 건틀릿 | 5 | 5 | 100.00% | LoL 증바람 | 0건 확인 | 증강 83종이 페이지 안 데이터라 검색 색인에 개별 증강 항목이 없음 | 색인 확장 | 증강 83종 개별 검색 항목 추가(상위 증강 10종 이름 별칭 병행) — /lol/#tab-augments 연결 |
| 2 | 명조 핫픽스 | 4 | 4 | 100.00% | 명조 | 0건 확인 | wuwa 허브 일정에 핫픽스는 있으나 검색 키에 '핫픽스' 없음 | 별칭 | wuwa 허브 주요 일정에 별칭 '핫픽스·업데이트·패치노트' + 12-24 18:00 KST 핫픽스 1줄 |
| 3 | 10m1ntrnr | 4 | 4 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 리딤 코드 문자열이 검색 색인에 없음(/codes/ 는 JS로 렌더) | 색인 확장 | /codes/ 리딤 코드(활성 38·만료 37)를 검색 항목으로 추가하되 상태 라벨(미검증·공식 확인) 유지 |
| 4 | 포켓몬 챔피언스 쿠폰 | 4 | 4 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 포켓몬 허브에 리딤 코드·쿠폰 섹션과 검색 키가 없음 | 별칭 | 포켓몬 허브에 '리딤 코드(미검증)' 링크 + 별칭 '쿠폰·코드·이상한 소포' → /codes/ 포켓몬 묶음 |
| 5 | 글로벌 챌린지 | 3 | 3 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 캘린더 일정(k-gc)만 있고 검색 항목·가이드가 없음 | 신규 가이드 | 포켓몬 챔피언스 온라인 대회 가이드(글로벌 챌린지 2027 III 12-25 11:00~12-28 10:59 KST, 공식 887) |
| 6 | 명조 안나 | 3 | 3 | 100.00% | 명조 | 0건 확인 | 4.0 신규 공명자(안나·루시엘)가 3.8 기준 61명 도감·색인에 없음 | 신규 데이터/가이드 | 공명자 도감에 4.0 신규 2명 등재(안나 용융·증폭기 / 루시엘 회절·권총) + 이름 별칭 |
| 7 | 증바람 탱커 | 3 | 3 | 100.00% | LoL 증바람 | 0건 확인 | 증바람 도구에 역할 별칭이 없음(미드·탑 등은 솔로 티어로 감) | 별칭 | 증바람 3택 비교기 별칭에 '탱커·메이지' 추가(역할 필터와 같은 말) |
| 8 | 명조 등급표 | 3 | 3 | 100.00% | 명조 | 0건 확인 | '등급표' 키워드가 없음(공명자 도감은 '티어'만) | 별칭 | 공명자 도감 별칭에 '등급표·성능표·캐릭터 순위' 추가 |
| 9 | 포켓몬 챔피언스 이상한 소포 | 3 | 3 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 공식 명칭 '이상한 소포'(Mystery Gift)가 어디에도 없음 | 별칭 | 포켓몬 허브·/codes/ 포켓몬 안내에 '이상한 소포' 별칭 + 10M1NTRNR 미검증 표기 유지 |
| 10 | 양손잡이 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 증강 이름이 검색 색인에 없음 | 색인 확장 | 증강 83종 개별 검색 항목 추가(보석 건틀릿 행과 같은 작업) |
| 11 | 증바람 신규 증강 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 27.1 패치(2027-01-07 KST 예정)의 ARAM: Mayhem 변경을 다룬 글이 없음 | 신규 가이드(예약) | 27.1 패치 노트 공개(2027-01-06 PT 예정) 후 증강 변경 요약 갱신 예약 |
| 12 | 되풀이 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 증강 이름이 검색 색인에 없음 | 색인 확장 | 증강 83종 개별 검색 항목 추가(보석 건틀릿 행과 같은 작업) |
| 13 | 증바람 27.1 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 다음 패치 27.1 검색어를 받을 항목이 없음 | 별칭/가이드 | 캘린더 l-next 일정에 별칭 '27.1·증바람 27.1' + 패치 후 요약 글 연결 |
| 14 | 증바람 메이지 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 증바람 도구에 역할 별칭이 없음 | 별칭 | 증바람 3택 비교기 별칭에 '탱커·메이지' 추가(증바람 탱커 행과 같은 작업) |
| 15 | 롤 증바람 공략 | 2 | 2 | 100.00% | LoL 증바람 | 0건 확인 | 증바람 가이드 제목·키에 '공략' 단어가 없음 | 별칭 | 롤 증바람 증강 3택 가이드·비교기 키에 '공략' 추가 |
| 16 | 명조 루시엘 | 2 | 2 | 100.00% | 명조 | 0건 확인 | 4.0 신규 공명자 이름이 색인에 없음 | 신규 데이터/가이드 | 공명자 도감에 4.0 신규 2명 등재(명조 안나 행과 같은 작업) |
| 17 | 명조 에코 | 2 | 2 | 100.00% | 명조 | 0건 확인 | 에코 세팅을 다룬 페이지·키가 없음 | 신규 가이드(보류) | 4.0 에코 세팅 가이드는 공식 수치 확인 후 작성(근거 없는 추정 금지) |
| 18 | 포켓몬 챔피언스 티어표 | 2 | 2 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 포켓몬에는 티어표 대신 '싱글 랭킹 TOP 10'만 있음 | 별칭 | 싱글 랭킹 TOP 10에 별칭 '티어표·등급표' 추가(공식 순위 데이터 범위 명시) |
| 19 | 레귤레이션 M-D | 2 | 2 | 100.00% | 포켓몬 챔피언스 | 0건 확인 | 규제 M-D 명칭이 검색 키에 없음 | 별칭/가이드 | 포켓몬 허브에 별칭 '레귤레이션 M-D·M-D' + 공식 878 기반 규제 요약 절 |
| 20 | 명조 지도 | 2 | 2 | 100.00% | 명조 | 0건 확인 | 신 연방·버팔로 산맥 지역 정보가 허브에만 있고 지도 페이지가 없음 | 신규 가이드 | 신 연방·버팔로 산맥 지역 가이드(공식 4.0 안내 기반) + '지도' 별칭 |

### 4.4 우선순위 해석 · 실행 묶음

- **즉시 가능한 별칭·키 1줄(빠른 승리)**: 2(명조 핫픽스) · 4(포켓몬 챔피언스 쿠폰) · 7·14(증바람 탱커·메이지) · 8(명조 등급표) · 9(이상한 소포) · 15(롤 증바람 공략) · 18(포켓몬 티어표). 대상은 `data/apps.json` aliases 또는 `site/extra/{lol,pokemon,wuwa}/index.html`의 검색 키이며, **PR #191·#194·#196이 같은 파일을 수정 중**이므로 그 PR 병합 후 별도 PR로 처리합니다(이번 PR 미반영).
- **색인 확장 1건으로 4개 검색어 해소**: 1·10·12(`보석 건틀릿`·`양손잡이`·`되풀이` 등 증강 83종 개별 검색 항목) · 3(`10m1ntrnr` 등 리딤 코드 95종을 검색 항목으로 추가, 단 **상태 라벨 유지·미검증 승격 금지**).
- **신규 가이드·데이터(공식 출처 확인 후)**: 5(포켓몬 온라인 대회 가이드 — 공식 887) · 6·16(명조 4.0 신규 공명자 안나·루시엘 도감 등재 — 공식 4.0 안내) · 11·13(증바람 27.1 — 패치 노트 공개 후, 예약) · 17(명조 에코 — 공식 수치 확인 전 보류) · 19(레귤레이션 M-D — 공식 878) · 20(명조 신 연방 지도 — 공식 4.0 안내).
- **주의**: `10M1NTRNR` 관련 가이드·별칭(3·9)을 만들더라도 이 코드는 끝까지 **미검증(제보만)**으로 표기합니다(§2.3). LoL 증강 이름 검색 항목을 만들 때도 점수·등급은 NEXA 편집 평가임을 유지합니다.
- **112-A 대비 달라진 점**: 112-A 합성 표본에서 0건이던 `상성표`는 현재 source 빌드에서 `18타입 상성 계산기`에 별칭 `상성표`가 있어 해소됐고, `증강3택`도 `증강 3택` 별칭으로 해소됐습니다. `보석건틀릿`·`10m1ntrnr`은 117-A에서도 0건으로 남아 최상위 후보가 됐습니다.

### 4.5 기계 판독용 스냅샷

<!-- 117A-PRIORITY -->
```json
{
  "reference_date_kst": "2026-12-25",
  "source": "synthetic-sample (미수집)",
  "total_events": 58,
  "terms_total": 24,
  "top20": [
    {
      "term": "보석 건틀릿",
      "key": "보석건틀릿",
      "game": "LoL 증바람",
      "n": 5,
      "empty": 5,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-25 12:40:00",
      "zero_recheck": "재검색",
      "index_hits": 0,
      "cause": "증강 83종이 페이지 안 데이터라 검색 색인에 개별 증강 항목이 없음",
      "action_type": "색인 확장",
      "proposal": "증강 83종 개별 검색 항목 추가(상위 증강 10종 이름 별칭 병행) — /lol/#tab-augments 연결",
      "small": false,
      "rank": 1
    },
    {
      "term": "명조 핫픽스",
      "key": "명조핫픽스",
      "game": "명조",
      "n": 4,
      "empty": 4,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-25 13:20:00",
      "zero_recheck": "재검색",
      "index_hits": 0,
      "cause": "wuwa 허브 일정에 핫픽스는 있으나 검색 키에 '핫픽스' 없음",
      "action_type": "별칭",
      "proposal": "wuwa 허브 주요 일정에 별칭 '핫픽스·업데이트·패치노트' + 12-24 18:00 KST 핫픽스 1줄",
      "small": false,
      "rank": 2
    },
    {
      "term": "10m1ntrnr",
      "key": "10m1ntrnr",
      "game": "포켓몬 챔피언스",
      "n": 4,
      "empty": 4,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-25 11:10:00",
      "zero_recheck": "재검색",
      "index_hits": 0,
      "cause": "리딤 코드 문자열이 검색 색인에 없음(/codes/ 는 JS로 렌더)",
      "action_type": "색인 확장",
      "proposal": "/codes/ 리딤 코드(활성 38·만료 37)를 검색 항목으로 추가하되 상태 라벨(미검증·공식 확인) 유지",
      "small": false,
      "rank": 3
    },
    {
      "term": "포켓몬 챔피언스 쿠폰",
      "key": "포켓몬챔피언스쿠폰",
      "game": "포켓몬 챔피언스",
      "n": 4,
      "empty": 4,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-25 10:05:00",
      "zero_recheck": "재검색",
      "index_hits": 0,
      "cause": "포켓몬 허브에 리딤 코드·쿠폰 섹션과 검색 키가 없음",
      "action_type": "별칭",
      "proposal": "포켓몬 허브에 '리딤 코드(미검증)' 링크 + 별칭 '쿠폰·코드·이상한 소포' → /codes/ 포켓몬 묶음",
      "small": false,
      "rank": 4
    },
    {
      "term": "글로벌 챌린지",
      "key": "글로벌챌린지",
      "game": "포켓몬 챔피언스",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-25 11:05:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "캘린더 일정(k-gc)만 있고 검색 항목·가이드가 없음",
      "action_type": "신규 가이드",
      "proposal": "포켓몬 챔피언스 온라인 대회 가이드(글로벌 챌린지 2027 III 12-25 11:00~12-28 10:59 KST, 공식 887)",
      "small": false,
      "rank": 5
    },
    {
      "term": "명조 안나",
      "key": "명조안나",
      "game": "명조",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-24 21:15:00",
      "zero_recheck": "재검색",
      "index_hits": 0,
      "cause": "4.0 신규 공명자(안나·루시엘)가 3.8 기준 61명 도감·색인에 없음",
      "action_type": "신규 데이터/가이드",
      "proposal": "공명자 도감에 4.0 신규 2명 등재(안나 용융·증폭기 / 루시엘 회절·권총) + 이름 별칭",
      "small": false,
      "rank": 6
    },
    {
      "term": "증바람 탱커",
      "key": "증바람탱커",
      "game": "LoL 증바람",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-24 20:02:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "증바람 도구에 역할 별칭이 없음(미드·탑 등은 솔로 티어로 감)",
      "action_type": "별칭",
      "proposal": "증바람 3택 비교기 별칭에 '탱커·메이지' 추가(역할 필터와 같은 말)",
      "small": false,
      "rank": 7
    },
    {
      "term": "명조 등급표",
      "key": "명조등급표",
      "game": "명조",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-24 19:40:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "'등급표' 키워드가 없음(공명자 도감은 '티어'만)",
      "action_type": "별칭",
      "proposal": "공명자 도감 별칭에 '등급표·성능표·캐릭터 순위' 추가",
      "small": false,
      "rank": 8
    },
    {
      "term": "포켓몬 챔피언스 이상한 소포",
      "key": "포켓몬챔피언스이상한소포",
      "game": "포켓몬 챔피언스",
      "n": 3,
      "empty": 3,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-23 18:10:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "공식 명칭 '이상한 소포'(Mystery Gift)가 어디에도 없음",
      "action_type": "별칭",
      "proposal": "포켓몬 허브·/codes/ 포켓몬 안내에 '이상한 소포' 별칭 + 10M1NTRNR 미검증 표기 유지",
      "small": false,
      "rank": 9
    },
    {
      "term": "양손잡이",
      "key": "양손잡이",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-25 09:30:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "증강 이름이 검색 색인에 없음",
      "action_type": "색인 확장",
      "proposal": "증강 83종 개별 검색 항목 추가(보석 건틀릿 행과 같은 작업)",
      "small": true,
      "rank": 10
    },
    {
      "term": "증바람 신규 증강",
      "key": "증바람신규증강",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-25 08:15:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "27.1 패치(2027-01-07 KST 예정)의 ARAM: Mayhem 변경을 다룬 글이 없음",
      "action_type": "신규 가이드(예약)",
      "proposal": "27.1 패치 노트 공개(2027-01-06 PT 예정) 후 증강 변경 요약 갱신 예약",
      "small": true,
      "rank": 11
    },
    {
      "term": "되풀이",
      "key": "되풀이",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 2,
      "last_kst": "2026-12-24 23:10:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "증강 이름이 검색 색인에 없음",
      "action_type": "색인 확장",
      "proposal": "증강 83종 개별 검색 항목 추가(보석 건틀릿 행과 같은 작업)",
      "small": true,
      "rank": 12
    },
    {
      "term": "증바람 27.1",
      "key": "증바람271",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-24 22:40:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "다음 패치 27.1 검색어를 받을 항목이 없음",
      "action_type": "별칭/가이드",
      "proposal": "캘린더 l-next 일정에 별칭 '27.1·증바람 27.1' + 패치 후 요약 글 연결",
      "small": true,
      "rank": 13
    },
    {
      "term": "증바람 메이지",
      "key": "증바람메이지",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-24 20:05:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "증바람 도구에 역할 별칭이 없음",
      "action_type": "별칭",
      "proposal": "증바람 3택 비교기 별칭에 '탱커·메이지' 추가(증바람 탱커 행과 같은 작업)",
      "small": true,
      "rank": 14
    },
    {
      "term": "롤 증바람 공략",
      "key": "롤증바람공략",
      "game": "LoL 증바람",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-24 18:25:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "증바람 가이드 제목·키에 '공략' 단어가 없음",
      "action_type": "별칭",
      "proposal": "롤 증바람 증강 3택 가이드·비교기 키에 '공략' 추가",
      "small": true,
      "rank": 15
    },
    {
      "term": "명조 루시엘",
      "key": "명조루시엘",
      "game": "명조",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-23 21:30:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "4.0 신규 공명자 이름이 색인에 없음",
      "action_type": "신규 데이터/가이드",
      "proposal": "공명자 도감에 4.0 신규 2명 등재(명조 안나 행과 같은 작업)",
      "small": true,
      "rank": 16
    },
    {
      "term": "명조 에코",
      "key": "명조에코",
      "game": "명조",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-23 20:05:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "에코 세팅을 다룬 페이지·키가 없음",
      "action_type": "신규 가이드(보류)",
      "proposal": "4.0 에코 세팅 가이드는 공식 수치 확인 후 작성(근거 없는 추정 금지)",
      "small": true,
      "rank": 17
    },
    {
      "term": "포켓몬 챔피언스 티어표",
      "key": "포켓몬챔피언스티어표",
      "game": "포켓몬 챔피언스",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-23 17:20:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "포켓몬에는 티어표 대신 '싱글 랭킹 TOP 10'만 있음",
      "action_type": "별칭",
      "proposal": "싱글 랭킹 TOP 10에 별칭 '티어표·등급표' 추가(공식 순위 데이터 범위 명시)",
      "small": true,
      "rank": 18
    },
    {
      "term": "레귤레이션 M-D",
      "key": "레귤레이션md",
      "game": "포켓몬 챔피언스",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-23 15:40:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "규제 M-D 명칭이 검색 키에 없음",
      "action_type": "별칭/가이드",
      "proposal": "포켓몬 허브에 별칭 '레귤레이션 M-D·M-D' + 공식 878 기반 규제 요약 절",
      "small": true,
      "rank": 19
    },
    {
      "term": "명조 지도",
      "key": "명조지도",
      "game": "명조",
      "n": 2,
      "empty": 2,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-22 19:50:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "신 연방·버팔로 산맥 지역 정보가 허브에만 있고 지도 페이지가 없음",
      "action_type": "신규 가이드",
      "proposal": "신 연방·버팔로 산맥 지역 가이드(공식 4.0 안내 기반) + '지도' 별칭",
      "small": true,
      "rank": 20
    }
  ],
  "outside_top20": [
    {
      "term": "명조 업데이트",
      "key": "명조업데이트",
      "game": "명조",
      "n": 1,
      "empty": 1,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-22 18:05:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "업데이트 이력 항목 없음",
      "action_type": "별칭",
      "proposal": "wuwa 허브 일정 별칭(명조 핫픽스 행과 같은 작업)",
      "small": true
    },
    {
      "term": "명조 4.0 픽업",
      "key": "명조40픽업",
      "game": "명조",
      "n": 1,
      "empty": 1,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-22 17:30:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "4.0 픽업 정보가 검색 키에 없음",
      "action_type": "별칭",
      "proposal": "wuwa 허브 픽업 절 별칭 '4.0 픽업'",
      "small": true
    },
    {
      "term": "포켓몬 챔피언스 대회",
      "key": "포켓몬챔피언스대회",
      "game": "포켓몬 챔피언스",
      "n": 1,
      "empty": 1,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-22 16:20:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "대회 검색 항목 없음",
      "action_type": "신규 가이드",
      "proposal": "글로벌 챌린지 행의 대회 가이드와 같은 작업",
      "small": true
    },
    {
      "term": "포켓몬 챔피언스 공략",
      "key": "포켓몬챔피언스공략",
      "game": "포켓몬 챔피언스",
      "n": 1,
      "empty": 1,
      "empty_rate": "100.00%",
      "sessions": 1,
      "last_kst": "2026-12-22 14:10:00",
      "zero_recheck": "없음",
      "index_hits": 0,
      "cause": "포켓몬 허브에 '공략' 키가 없음",
      "action_type": "별칭",
      "proposal": "포켓몬 허브 키에 '공략' 추가",
      "small": true
    }
  ]
}
```

## 5. 변경 파일과 검증

| 파일 | 변경 |
|---|---|
| `docs/117a-patch-sync-unverified-audit-and-priorities.md` | 신규 — 이 문서 (3게임 최신성 확인 · 미검증 코드 규칙 · TOP 20 우선순위 · 스냅샷 2개) |
| `scripts/unverified_code_audit.py` | 신규 — 미검증·출처 유형·D-7 만료 임박·중복·상태 불일치 점검 유틸 (`--as-of`·`--json`·`--md`·`--strict`·`--d7`·`--data`) |
| `tests/117a/test_117a_audit_and_priorities.py` | 신규 — 스크립트 단위·경계값(D-7/D-8/D-0)·실제 SSOT 실행·문서 필수 섹션·미수집 한계 표기·TOP 20 행 수·스냅샷 일치 회귀 |
| 기존 파일 | **0건 수정** (데이터·화면·스크립트·워크플로·`dist/**` 무수정, 열린 PR 브랜치 무수정) |

검증 명령과 결과는 PR 본문·Issue #32 완료 보고에 같은 값으로 적습니다: `python3 scripts/build.py --clean`, `python3 scripts/check_build.py`, `python3 tests/run_js_tests.py`, `python3 -m pytest tests/117a/test_117a_audit_and_priorities.py -v`, `python3 scripts/unverified_code_audit.py --as-of "2026-12-25 17:00" --strict`, GitHub Actions `Build and test`·`screenshots`.
