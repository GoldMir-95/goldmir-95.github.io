# 165-A — LoL 카운터·라인전 상성 SSOT · 실버 20인 육성 빌드 · 실배포 스모크 검증기

## 1. 결과 요약

| 구분 | 경로 |
|---|---|
| LoL 챔피언 카운터·라인전 상성 SSOT | `data/lol/matchup-counters.json` (173챔피언 · 매치업 1,038건 · 615KB) |
| LoL 카운터 수집기/검증기 | `scripts/sync_lol_matchups.py` |
| 실버 팰리스 20인 육성 빌드 SSOT | `data/game-data/silver-palace/character-builds.json` (97KB) |
| 빌드 1:1 교차 검증 (`--builds-check`) | `scripts/validate_account_optimizer.py` (PR #300 판본에서 확장) |
| 실배포 1-Click 스모크 검증기 | `scripts/verify_live_deployment.py` |
| 단위 테스트 (로컬 mock HTTP 서버) | `tests/165a/` — 85 passed |
| 본 문서 | `docs/165a-lol-matchups-sp-builds-live-smoke.md` |

- **무수정**: `scripts/build.py` · `site/**` · `data/apps.json` · `nextjs-app/**` · `overlay-app/ui/**` ·
  `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` · `data/lol/solo-snapshot.json` ·
  `data/tft/meta.json`. 병합·운영 배포·PR close 없음(Draft PR).
- **PR #300에서 가져온 파일 2개**: `data/game-data/silver-palace/account-optimizer.json` ·
  `scripts/validate_account_optimizer.py`(같은 바이트 + 165-A 확장). `character-builds.json` 이 20명
  `characters[]` 와 1:1 로 매핑되려면 계정 최적화 SSOT 가 같은 브랜치에 있어야 해서 함께 반입했습니다
  (PR #300 과 같은 파일·같은 바이트라 나중에 어느 쪽을 먼저 병합해도 충돌하지 않습니다).
- **추측 수치 0건**: 미확인·미실측 필드는 전부 `null` + `unverified` 입니다.

## 2. LoL 카운터·라인전 상성 SSOT (`matchup-counters.json`)

### 출처·범위
- **LoLalytics 공개 JSON API `ep=counter`** — `https://a1.lolalytics.com/mega/?ep=counter&v=1&patch=16.24&c={champion}&lane={lane}&tier=emerald_plus&queue=420&region=all`
  (페이지: `https://lolalytics.com/lol/{slug}/counters/?lane={lane}`).
- 2026-12-27 KST, **솔로 랭크 173챔피언 전부 × 주 포지션** 직접 조회(실패 0). 패치 **16.24** · **에메랄드+** ·
  랭크 솔로/듀오(queue 420) · 전 지역(all). 주 포지션은 `data/lol/solo-snapshot.json` 의 playRate 최대값,
  playRate 가 비어 있는 신규 챔피언 로크(Locke)는 `ROLE_FALLBACK`(MIDDLE — LoLalytics 응답 `lanes.middle 82.4%`)을 씁니다.
  `MonkeyKing` 은 LoLalytics 슬러그 `wukong` 으로 조회합니다.
- 응답의 `counters[]` 는 LoLalytics 자체 최소 100판 필터가 걸린 같은 포지션 상대 목록입니다(챔피언당 39~122개).

### 선택 규칙 — 표본 하한 1,000판
- `hard_counters[]` = `games ≥ 1,000` 인 상대 중 **vsWr 낮은 순** 최대 3명(가장 어려운 상대부터).
- `easy_matchups[]` = `games ≥ 1,000` 인 상대 중 **vsWr 높은 순** 최대 3명(가장 쉬운 상대부터, hard 와 중복 없음).
- 정렬 동률은 `vsWr → games 내림차순 → cid 오름차순`.
- **왜 출처 기본 3명을 그대로 쓰지 않나**: LoLalytics 페이지의 기본 strong/weak 3명은 표본 하한 없이 vsWr 상/하위
  3명이라 100판대 상대가 대부분입니다(예: Draven 기본 1순위 Twisted Fate 65.29% · **121판**). NEXA 순위 1,038건 중
  출처 기본 3명 기준으로는 799건이 500판 미만입니다. 그래서 출처 기본 3명은 **`source_default_rank.easy/hard`**
  에 그대로 남겨 추적 가능하게 하고(각 항목 `games`·`low_sample`), NEXA 순위(`hard_counters`·`easy_matchups`)에는
  표본 1,000판 이상만 사용합니다. 이 문서의 표본 최소값은 1,000판, 중앙값 2,169판, 최대 74,569판입니다.
- 예: **Draven(bottom)** — 어려운 상대 멜 44.43%(1,211판) · 야스오 48.66% · 코그모 48.92% /
  쉬운 상대 이즈리얼 54.85%(11,106판) · 카이사 54.39% · 루시안 53.25%.

### 항목 필드
- 챔피언: `id`·`cid`·`name`·`slug`·`lane`·`lane_ko`·`lane_key`·`patch`·`status`·`lane_wr`(stats.wr)·
  `lane_avg_wr`(stats.avgWr) · `lane_share_pct`(stats.lanes[lane]) · `hard_counters` · `easy_matchups` ·
  `source_default_rank` · `lane_tip` · `lane_tip_status` · `source_url` · `api_url` · `fetched_at`.
- 상대 항목: `rank` · `cid` · `id` · `name` · `lane`(상대 주 포지션, ROLE 코드) · `vs_wr` · `delta1` · `delta2` ·
  `all_wr` · `games` · `low_sample`.
- 지표 정의(문서 `source.metrics`): `vs_wr`=Counter Matchup Win Rate(%), `delta1`=상대전 승률 − (100 − 상대 전체 평균 승률),
  `delta2`=상대전 승률 − 정규화 기대 승률, `all_wr`=상대 전체 평균 승률, `games`=표본 경기 수.
- **`lane_tip`** — NEXA 편집 1줄. 문장 안 수치는 `hard_counters[0]`·`easy_matchups[0]` 의 실측 `vs_wr`·`games` 만
  인용하고, 포지션별 운영 조언(5종)을 붙입니다. `validate_document()` 가 문장 속 수치가 실측과 다르면 오류로 잡습니다.
- 조회 실패·후보 부족 챔피언은 `status: "unverified"` + `hard_counters`·`easy_matchups`·`lane_wr`·`lane_tip` 모두 `null`.
  (이번 실측에서는 0건 — verified 173 · unverified 0 · 매치업 1,038건.)

### CLI
```bash
python3 scripts/sync_lol_matchups.py --check
python3 scripts/sync_lol_matchups.py --write --cache-dir work/lol-cache
python3 scripts/sync_lol_matchups.py --write --offline --cache-dir work/lol-cache   # 캐시만으로 재구성
python3 scripts/sync_lol_matchups.py --check --json
```
- `--write` 는 생성 문서를 `validate_document()` 로 먼저 검증하고 통과할 때만 씁니다(실패 시 exit 1).
- `--sample-floor` 기본 1,000(출처 최소 100판 미만 불가) · `--delay` 0.2초 · `--timeout` 30초.

## 3. 실버 팰리스 20인 육성 빌드 SSOT (`character-builds.json`)

### 출처
- **Prydwen Silver Palace** 캐릭터 페이지 20명(2026-12-26 갱신, 2026-12-27 열람) — Build at a Glance ·
  Implements Ranking · Motives Ranking · Stat Priority · Skill Priority.
- 임플리먼트 세트 페이지 13종의 **Piece Stats(Lv70)** — 1순위 세트의 부위별 고정 주능력치.
- 모티브 목록 페이지의 **등급(5★ 14·4★ 40·3★ 18)**.
- 저장소 가이드 `data/guides/silver-palace-equipment-build-guide.json`(역할별 임플리먼트 세트) ·
  `data/guides/silver-palace-weapons-implements-guide.json`(캐릭터 20명 스킬 우선순위)와 대조.
- 캐릭터 신원(name·en·rarity·attr·role)은 `account-optimizer.json` characters 20명과 **id·순서까지 1:1** 입니다.

### 필드 정의
| 필드 | 의미 |
|---|---|
| `recommended_relics` | 실버 팰리스의 성유물 자리 = **임플리먼트 4세트**. Prydwen Implements Ranking(`rank`·`set`·`set_ko`·`score_pct`·`note`·`url`). `score_pct` 는 Prydwen 표시 % (1순위 100 또는 기준 세트 100 기준). |
| `main_stats` | 1순위 임플리먼트 세트의 **부위별 고정 주능력치**(Head·Neck·Secondary Weapon·Accessory, Lv70, 2줄씩) + `set`·`piece_level`·`source_url`. |
| `stat_priority` | Prydwen Stat Priority 순서(`order`·`ties`·`text`). 동률(`=`)은 `ties` 인덱스 쌍. |
| `sub_stats` | **`null` + `unverified`** — 실버 팰리스 임플리먼트는 세트·등급·레벨로 능력치가 고정되어 랜덤 부옵션이 게임에 존재하지 않습니다(저장소 장비 가이드·Prydwen implements 가이드 확인). 값을 만들지 않습니다. |
| `f2p_weapon` | 무과금 추천 무기(모티브) = Prydwen 모티브 순위에서 **4성(에픽) 중 가장 높은 순위**(4성 천장 10회). `name`·`rarity(4)`·`refinement(R1~R5)`·`rank`·`score_pct`·`url`. |
| `skill_priority` | Prydwen Skill Priority(`order`·`order_ko`·`ties`·`text_ko`) — 스킬·필살기·일반 공격·기습기 순열. |
| `guide_relic` · `guide_skill_priority_ko` | 저장소 가이드가 말하는 역할별 세트·스킬 순서를 **그대로** 보존(다를 때 덮어쓰지 않음). |
| `relic_source_match` · `skill_priority_source_match` | Prydwen 1순위와 저장소 가이드가 같은지 여부. |
| `field_status` · `build_status` · `unverified_notes` | 필드별 `verified`/`unverified`, 캐릭터별 `verified`/`partial`/`unverified`. |

### 건수
- 캐릭터 **20** = `build_status: verified` **19** · `unverified` **1** (붉은 장미 — 2027-01-04 공연 예정, 2026-12-27 기준
  공개 육성 빌드 없음 → 전 필드 `null`/`unverified`).
- 필드 verified: `recommended_relics` 19 · `main_stats` 19 · `f2p_weapon` 19 · `skill_priority` 19 · `sub_stats` 0(20명 전부 null).
- `f2p_weapon` 4성 모티브 19건.

### 저장소 가이드와의 차이 (지어내지 않고 양쪽 다 보존)
- **임플리먼트 세트 11명 차이** — Prydwen 캐릭터별 순위(2026-12-26)를 `recommended_relics` 로 채택하고, 저장소 장비
  가이드(2026-12-15, 역할·로스터 단위 권장)는 `guide_relic` 에 그대로 남겼습니다. 차이: argos·cordelia·detective·firtho·gratia·grimm·lorin·morgane·skink·susan·tinsley.
  (예: 탐정 — Prydwen `Queen's Divine Right` vs 저장소 가이드 `Embers and Flame`.)
- **스킬 우선순위 1명 차이** — 신시아 2세: Prydwen `스킬 → 일반 공격 → 필살기 → 기습기` vs 저장소 가이드 `스킬 → 필살기 → 일반 공격 → 기습기`.
- 저장소 가이드 역할 표에 이름이 없고 '범용 서포터 — 서포트 전반'으로만 묶인 3명(신시아 2세·페시·구시아)은 `guide_relic: null` +
  `guide_relic_note` 로 남겼습니다.
- 위 차이는 문서 `conflicts[]`(12건)와 `counts.relic_guide_conflicts` / `counts.skill_priority_guide_conflicts` 에 그대로 적혀 있습니다.

### `--builds-check` 교차 검증 (`scripts/validate_account_optimizer.py`)
```bash
python3 scripts/validate_account_optimizer.py --builds-check
python3 scripts/validate_account_optimizer.py --builds-check --json
python3 scripts/validate_account_optimizer.py --check        # 163-A 기존 검사(그대로 통과)
```
- `character-builds.json` characters 20명 ↔ `account-optimizer.json` characters 20명: **id·순서·name·en·rarity·attr·role** 1:1.
- 필드별 규칙: `recommended_relics` rank 1..n·score 내림차순·Prydwen 임플리먼트 URL · `main_stats` set = 1순위 세트·
  slots 4개 순서·수치 > 0 · `stat_priority` text = order 결합·ties 인덱스 · `sub_stats` 는 항상 null/unverified ·
  `f2p_weapon` rarity 3~4·R1~R5·Prydwen 모티브 URL · `skill_priority` 는 4스킬 자리의 순열.
- 저장소 가이드 파싱값(`guide_skill_priorities`·`guide_role_sets`)과 `guide_*`·`*_source_match`·`conflicts`·`counts` 일치.
- `unverified` 필드는 값이 null 이어야 하고(수치 날조 0), `counts`·`unverified[]`·`conflicts[]` 합계가 재계산값과 일치해야 합니다.

## 4. 실배포 1-Click 스모크 검증기 (`verify_live_deployment.py`)

```bash
python3 scripts/verify_live_deployment.py --url https://<배포호스트>            # 텍스트 리포트
python3 scripts/verify_live_deployment.py --url https://<배포호스트> --json     # JSON 리포트
python3 scripts/verify_live_deployment.py --url https://<배포호스트> --timeout 3 --budget 10
```
- **예산 10초**(`--budget`, 기본 10.0) — 시작 시점부터 전체 마감. 남은 예산을 넘지 않게 요청 타임아웃을 줄이고, 예산이 끝난
  항목은 실행하지 않고 FAIL(예산 초과)로 표시합니다. 요청 1건 타임아웃 기본 3초.
- 검증 13항목:
  1. `health` — `GET /api/health` 200 · JSON `ok: true` · `secrets_exposed=true` 아님.
  2. `sitemap` · `robots` — `/sitemap.xml` 200 + `<urlset>` · `/robots.txt` 200 + `User-agent` + (`Disallow: /api/` 또는 `Sitemap:`).
  3. `hub_json:*` 5종 — 후보 경로를 순서대로 시도해 처음 성공한 URL 을 기록(HTML 폴백 응답 거부, 8MB 상한).
     - `duo-synergy` → `/data/lol/duo-synergy.json` (`duos`·`champion_reverse_index`)
     - `matchup-counters` → `/data/lol/matchup-counters.json` (`champions` ≥ 100 · `counts`)
     - `account-optimizer` → `/data/game-data/silver-palace/account-optimizer.json` 외 후보 2개 (`characters` 20 · `vitality`)
     - `patch-digest` → `/data/generated/patch-digest.json` 외 후보 3개 (비어 있지 않은 JSON)
     - `meta.json` → `/data/tft/meta.json` / `/data/game-data/silver-palace/meta.json` / `/assets/data/game-data/silver-palace.json` (`decks` 또는 `sections`/`meta.sections`)
  4. `events_search_pii` — `POST /api/events/search` 로 PII 36건(이메일·전화·URL·주민번호·카드번호 변형, `tests/149c` 의 PII_35_CASES 와 같은 목록)을
     8스레드로 보내 **전부** `pii_blocked: true` · `query_norm: null` · `zero_result_query: null` · 원문 미반향 확인.
     정상 검색어 1건(`리그 오브 레전드`)은 `pii_blocked: false`·`query_norm` 존재(과차단 0) 확인.
  5. `overlay:tft` · `overlay:lol` · `overlay:silver-palace` · `overlay:unknown_404` — `GET /api/overlay/v1/{game}` 200 ·
     본문 **50KB(51,200B) 미만** · `ETag` 존재 · `If-None-Match` 재요청 **304 빈 본문** · 지원하지 않는 게임 404.
- 종료 코드: 전부 PASS 0 · 하나라도 FAIL 1 · 잘못된 URL/옵션 2. `--json` 은 `{ok, url, checked_at, budget_s, elapsed_s, summary, checks[]}`.

### 로컬 mock HTTP 서버 테스트
- `tests/165a/mock_live_server.py` — 위 계약 엔드포인트를 모두 가진 `ThreadingHTTPServer`(127.0.0.1:0). Next.js
  `sanitizeQuery` 의 PII 12범주를 같은 정규식으로 구현. `MockState` 로 실패 모드(health 500·JSON 누락·형태 불일치·PII 미차단/반향·
  50KB 초과·ETag 누락·조건부 200·미지원 게임 200·지연)를 켭니다.
- `tests/165a/test_165a_live_smoke_verifier.py` — 정상 13/13 PASS(10초 이내) · 실패 모드별 정확한 FAIL · 예산 초과 시 빠른 중단 ·
  CLI 종료 코드/JSON 출력 검증.

## 5. 검증 결과

- `python3 scripts/sync_lol_matchups.py --check` → OK · 오류 0건 — 챔피언 173 (verified 173 · unverified 0) · 매치업 1,038건 · 표본 하한 1,000판 · 패치 16.24.
- `python3 scripts/validate_account_optimizer.py --check` → OK · 오류 0건 (캐릭터 20명 · 속성 7 · 활력 240 · 구간 3).
- `python3 scripts/validate_account_optimizer.py --builds-check` → OK · 오류 0건 — 캐릭터 20명 · 빌드 verified 19 · unverified 1 · 필드 verified 76 · 가이드 대조 충돌 12건.
- `pytest tests/165a/` → **85 passed** (LoL 29 · 빌드 29 · 스모크 27).
- `python3 scripts/build.py --clean` · `python3 scripts/check_build.py` · `python3 tests/run_js_tests.py` 결과는 PR 본문 참조.

## 6. 알려진 한계

- LoL 카운터는 LoLalytics 공개 API 응답 시점(2026-12-27, 패치 16.24)의 스냅샷입니다. 패치가 바뀌면 `--write` 로 다시 받습니다.
  `ep=counter` 는 같은 포지션 상대만 돌려주므로 "라인전 상성"이며, 다른 포지션 로밍·한타 상성은 포함하지 않습니다.
- 실버 팰리스 빌드는 Prydwen 2026-12-26 갱신값과 저장소 가이드(2026-12-15)를 대조한 것입니다. 두 출처가 다르면 양쪽을 남기고
  `recommended_relics` 는 최신 캐릭터별 순위(Prydwen)를 채택했습니다.
- 붉은 장미는 공개 빌드가 없어 전 필드 null/unverified 이며, `sub_stats` 는 게임에 랜덤 부옵션이 없어 전원 null/unverified 입니다.
- 스모크 검증기의 허브 JSON 후보 경로는 162-A(`data/lol/duo-synergy.json`)·164-A 가드 복사 경로와 저장소의 `data/game-data`·
  `data/generated` 관례를 기준으로 했습니다. 실제 배포 경로가 다르면 `HUB_JSON_MANIFEST` 의 후보에 추가하면 됩니다.
