# 128-A — 아크 레이더스 메타데이터 v2 스키마 · LoL 증바람/TFT 패치 파이프라인 점검

> 기준 `source`: **`1e2b9de7753bf704cdb3435886089874c719a83d`** (PR #230 12-26 통합 배포 머지) → 브랜치 `feat/128a-arc-metadata-and-riot-patch-pipeline` (별도 워크트리 `/workspace/work/128a-wt`)
> 확인 시각: **2026-12-26 04:40 KST** (`--as-of "2026-12-26 04:40"`) · 패치 일정·버전 값은 123-A(2026-12-26 02:35 KST) 확인분과 지시 문서 128-A 를 그대로 따랐습니다.
> 범위: **신규 5파일만** — `data/schemas/arc-raiders-v2.schema.json`, `data/patch-pipeline.json`, `scripts/patch_pipeline_check.py`, `tests/128a/test_128a_arc_and_patch_pipeline.py`, 이 문서. **기존 파일 수정 0 · `dist/**` 미커밋 · 열린 PR/병렬 브랜치 무수정 · 병합·운영 배포 없음(Draft PR만 생성)**.

## 1. 열린 PR·병렬 작업 교집합 점검

2026-12-26 04:40 KST 기준 열린 Draft PR(최근분)의 변경 파일 목록(`gh pr diff --name-only`)을 먼저 확인했습니다. 이 PR이 추가하는 5개 경로와 **교집합이 있는 열린 PR은 0건**입니다.

| 열린 PR | 브랜치 (HEAD) | 변경 파일 | 이번 작업과 교집합 |
|---|---|---|---|
| **#233 (127-A)** | `feat/127a-ananta-sheet-cache-logs-and-rls` (`614aa439`) | `docs/127a-ananta-sheet-cache-logs-and-rls.md`, `scripts/ananta_sheet_connector_check.py`, `scripts/cms_cache_log_audit.py`, `scripts/rls_policy_audit.py`, `tests/127a/test_127a_connector_logs_and_rls.py` | **0** — 127-A 파일을 읽기만 했고 수정·생성하지 않음 |
| **#231 (126-A)** | `feat/126a-post-release-integrity-gate` (`0ae7ffe3`) | `docs/126a-post-release-integrity-gate.md` | 0 |
| **#232 (126~130-B)** | `feat/126-130b-ui-finish` | `CHANGELOG.md`, `HANDOFF.md`, `docs/126-130b-ui-finish.md`, `site/extra/silver-palace/index.html`, `site/static/css/nexa-chrome.css`, `tests/126_130b/test_126_130b.py` | 0 |
| **#129** | `feat/sprint1-ssot-schema` | `data/ssot/**`, `scripts/validate_ssot.py`, `site/static/js/nexa-metrics.js` | 0 |

- 남은 열린 PR(#122·#127 등 12-23 이전 Draft)도 `data/schemas/`·`data/patch-pipeline.json`·`scripts/patch_pipeline_check.py`·`tests/128a/`·이 문서를 건드리지 않습니다.
- → 허브 HTML·`data/apps.json`·기존 스크립트·기존 테스트는 **한 줄도 수정하지 않아** 병렬 작업과 충돌이 없습니다. 발견한 불일치는 이 문서의 후속 제안으로만 남깁니다.

## 2. 아크 레이더스 메타데이터 현황과 공백

### 2.1 현재 구조 (실측, `1e2b9de7`)

- **`data/games/arc-raiders/` 디렉터리는 없습니다.** `data/games/` 에는 `ananta`·`dednet`·`gta-6`·`palworld-mobile` 4개만 있고, 아크 레이더스 실데이터는 `site/extra/arc-raiders/index.html` 의 인라인 `<script id="arc-data" type="application/json">` 블록 하나에 있습니다(`weapons`·`arc`·`maps` 3개 배열).
- HTML 기준 문구는 **`2.11.0 · 2026-12-22 기준`** (Store Update 2.11.0, 12-22 공식 뉴스)입니다.

| 컬렉션 | 건수 | 필드 | 비고 |
|---|---|---|---|
| `weapons` | **26** | `n`·`cls`·`ammo`·`rar`·`mode`·`dmg`·`rpm`·`mag`·`head`·`range`·`pvp`·`pve`·`slots`·`note`·`one` | 필수값 누락 0 · 중복 0 · `cls` 9종 · `ammo` 6종(light/medium/heavy/energy/shotgun/launcher) · `rar` 5종 · `pvp` {S,A,B,C,✗} · `pve` {S,A,B,C} · `mode` 12종 |
| `arc` | **26** | `n`·`k`·`cat`·`icon`·`weak`·`tip`·`drop`·`xp` | `cat` 5종(fs·fl·gs·gl·gg) · `icon` `x/xx` 형식 |
| `maps` | **7** | `n`·`ko`·`rounds`·`dur`·`img`·`alt`·`tip` (+`file` 1건: The Blue Gate) | `rounds` 0·8·12·18·20·24·25 · **좌표·POI 없음** |
| `skills` | **0 (없음)** | — | `#arc-data` 에 `skills`·`skillTree`·`skill_tree` 키 자체가 없음 |

- **`range`**: 25종은 숫자(단위 m, 최소 20 `Il Toro` ~ 최대 80.3 `Osprey`), **결측은 `Dolabra` 하나**뿐입니다(123-A 가 `Stiletto` 를 위키 값 51.8 로 정정한 뒤).
- `slots: []` 5종(`Dolabra`·`Bantam`·`Equalizer`·`Jupiter`·`Rascal`)은 위키가 모드 슬롯 N/A 인 무기라 정상입니다.

### 2.2 공백 3건 — v2 스키마로 명확히 정의

`data/schemas/arc-raiders-v2.schema.json` (JSON Schema draft 2020-12, `x-nexa.version = "128-A"`, `status = "draft-proposal"`, `wired_into_build = false`)이 현재 `#arc-data` 3개 배열을 **그대로 통과**시키면서 아래 3개 공백을 명시적으로 수용합니다. **확인되지 않은 스킬 수치·스탯·좌표는 절대 채우지 않으며**, 값이 없으면 키를 두지 않거나 `null` 로 둡니다(창작 금지).

| 공백 ID | 위치 | 현재 상태 | v2 스키마 정의 | 체커 규칙 |
|---|---|---|---|---|
| **GAP-ARC-1** | `weapons[].range` (Dolabra) | `range: null` · `mode: "반자동(힙 / ADS 빔)"` · `rpm: "55 (ADS 37)"` · 화면 "— 수치 없음" | `range` 는 `oneOf`: ① 양수 `number` ② `null` ③ **`range_dual`** `{hip, ads, unit:"m", source_url, verified_at}` (선택 `range_note`). `null` 은 힙/ADS 이중 모드 무기에만 허용 | ARC2 info(미표현) · ARC3 warn(단일 숫자로 접음) · ARC4 error(비이중 무기 `null`) |
| **GAP-ARC-2** | `skills` | 데이터 0건 | `$defs.skill`: 필수 `id`·`tree`·`name`·`max_points`·`prereq`·`effect`·`source_url`·`verified_at`, 선택 `options`. `tree` enum = **`Conditioning`·`Mobility`·`Survival`** (ARC Raiders 위키 Skills 3계열, 123-A 확인) | ARC5 info(미보유) · 데이터가 생기면 ARC1(스키마)·XR2(prereq 누락)·ID1(중복 id) |
| **GAP-ARC-3** | `maps[].poi` / `maps[].coordinates` | 없음 | `coordinates`: `{crs:"normalized-0-1", x, y, source_url, verified_at}` (0~1 정규화) · `poi[]`: `{id, name, kind, x, y, source_url, verified_at}`, `kind` enum `extraction`·`loot`·`puzzle`·`boss`·`landmark`·`other`. 둘 다 선택 필드 | ARC6 info(없음) |

- **Dolabra 이중 모드 기준값**: ARC Raiders 위키 Dolabra 문서가 `Range 20 m (Hipfire) | 100 m (ADS)` 이중 모드로 적혀 있고(123-A 2026-12-26 확인, <https://arcraiders.wiki/wiki/Dolabra>), 단일 숫자로 적지 않는 기존 규칙(M1-C "수치 날조 금지")이 맞습니다. 이 값은 스키마 `x-nexa.gaps[GAP-ARC-1].verified_reference` 에 **참고로만** 두었고, 허브 데이터 `range: null` 은 이번 PR에서 수정하지 않았습니다. 나중에 채울 때는 `range: {"hip": 20, "ads": 100, "unit": "m", "source_url": "...", "verified_at": "..."}` 객체 형태로만 적습니다.
- **스킬 트리**: 서드파티가 48개 스킬로 집계한다는 언급(123-A)은 공식·위키 표로 검증되지 않아 수록하지 않았습니다. v2 스키마는 노드 단위 출처(`source_url`)·확인일(`verified_at`)을 필수로 요구하고, 출처 없는 노드는 검증기가 거부합니다(테스트로 확인).
- **맵 POI/좌표**: 현재 `maps[]` 는 `n`·`ko`·`rounds`·`dur`·`img`·`alt`·`tip` 만 보유합니다. 좌표는 원본 지도 이미지 위 정규화 0~1(`x`=서→동, `y`=북→남)로만 정의했고, 출처가 확인되기 전에는 데이터에 넣지 않습니다.

## 3. LoL 증바람·TFT 패치 파이프라인 설계

### 3.1 현재 구조 (실측)

- **`data/games/lol/`·`data/games/tft/` 디렉터리는 없습니다.** 두 게임 데이터도 허브 인라인 JSON 한 곳에 있습니다.
  - LoL: `site/extra/lol/index.html` `#lol-data` → `version: "16.24.1"` · `cdn: https://ddragon.leagueoflegends.com/cdn/16.24.1` · `dataChecked.patch: "26.24"` · `dataChecked.date: "2026-12-15"` · 증강 83종(`patch: 26.24`) · 챔피언 24명. HTML 문구 "KR · 2026-12-15 확인".
  - TFT: `site/extra/tft/index.html` `#tft-data` → `patch: {currentVersion: "19.2", sampleVersion: "19.2", since: "2026-12-15", checked: "2026-12-20"}` · 덱 11종 · 아이템 36종 · 증강 20종 · `augFit` 5항목. HTML 문구 "KR · 2026-12-20 확인".

### 3.2 패치 파이프라인 레지스트리 — `data/patch-pipeline.json` (신규)

게임별 패치 메타의 **기준값**을 한 곳에 둡니다. 체커는 이 값과 허브 실값을 대조합니다.

| 게임 | `version` | `ddragon_version` | `checked_at` | `next_patch_at` | `source_url` | `stale_after_days` |
|---|---|---|---|---|---|---|
| LoL 증바람 | `26.24` | `16.24.1` | `2026-12-15` | `2027-01-07` (27.1) | <https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/> | 14 |
| TFT | `19.2` | — | `2026-12-20` | `2027-01-07` (19.3) | <https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/> | 14 |
| 아크 레이더스 | `2.11.0` | — | `2026-12-22` | `null` (일정 미공개) | <https://arcraiders.com/news/store-update-2-11-0> | 14 |

- **LoL 27.1**: Riot 2027 패치 일정상 2027-01-06(PT) → KST **2027-01-07** 적용 예상. 27.1 ARAM: Mayhem 업데이트는 예고만 있고 패치 노트는 미공개(수치 미확인).
- **TFT 19.3**: 19.2 패치 노트가 12-18 미드패치(19.2b: 애니·잭스 너프) 뒤 "다음 패치는 1월 6일(PT)" → KST **2027-01-07** 예상. 참고로 캘린더 `t-next` 는 PT 기준 `2027-01-06` start 로 임시 표기돼 있는데("한국 서버 적용일 공식 미공지") 이 차이는 레지스트리 `next_patch_note` 에 남겼습니다.
- **아크 레이더스**: 정기 패치 일정이 공개되지 않아 `next_patch_at: null` + `next_patch_note` 로 둡니다(추정 날짜 금지). 대신 공식 뉴스(`arcraiders.com/news`) 최신 Store Update 를 확인 주기로 삼고, `stale_after_days` 14일로 오래된 기준일을 경고합니다.
- 필드 의미: `version`(현재 패치 버전) · `ddragon_version`(LoL Data Dragon, 패치 번호와 체계가 달라 별도 비교) · `checked_at`(허브 데이터 기준일) · `next_patch_at`(다음 패치 예정일 KST, 미공개면 null) · `next_patch`(다음 패치 라벨) · `next_patch_note`(근거·각주) · `source_url`(현재 패치 공식 출처) · `stale_after_days`(기준일 경과 임계 일수, 1~60).

### 3.3 패치 업데이트 체크리스트

**LoL 증바람 · TFT (공통)**
1. `source_url` 공식 패치 노트와 공식 일정으로 새 버전·적용일(PT/KST)·핫픽스 유무를 확인한다(패치 노트에 없는 수치는 넣지 않는다).
2. 허브 인라인 JSON 갱신 — LoL: `dataChecked.patch`·`dataChecked.date`, `version`·`cdn`(DDragon), 증강 `patch`·변경분 / TFT: `patch.currentVersion`·`sampleVersion`·`since`·`checked`, 덱·증강·`augFit`.
3. 허브 본문 기준일 문구를 같은 날짜로 맞춘다(LoL "KR · YYYY-MM-DD 확인" 3곳, TFT "YYYY-MM-DD 확인" 문구들).
4. `data/patch-pipeline.json` 의 `version`·`checked_at`·`next_patch_at`·`next_patch`·`source_url` 를 새 값으로 바꾼다.
5. `data/apps.json` `apps.<slug>.updated` 도 **허브 기준일과 같은 날**로 맞춘다(§3.5 불일치 해소).
6. `python3 scripts/patch_pipeline_check.py --as-of "<시각>" --strict` → **error 0** 확인(남은 warn 은 `augFit`·`apps.json` 정리 대상).
7. `python3 scripts/four_games_integrity_audit.py --as-of "<시각>" --strict`(123-A), `pytest tests/123a/ tests/128a/`, `python3 scripts/build.py --clean`, `python3 scripts/check_build.py`, `python3 tests/run_js_tests.py` 를 통과시킨다.
8. 문서 스냅샷(`<!-- 123A-AUDIT -->`·`<!-- 128A-PIPELINE -->`)이 바뀌면 재생성한다.

**아크 레이더스**
1. `https://arcraiders.com/news` 최신 공지에서 버전·날짜를 확인한다(정기 패치 외 Store Update·Live Update 포함).
2. 허브 `<title>`·`description`·"2.11.0 · 2026-12-22 기준" 문구를 새 버전·날짜로 고친다.
3. `data/patch-pipeline.json` 의 `version`·`checked_at`·`source_url` 을 바꾸고, 다음 패치 일정이 공개됐을 때만 `next_patch_at` 을 채운다(공개 전 `null` 유지).
4. `data/apps.json` `apps.arc-raiders.updated` 를 허브 기준일과 맞춘다.
5. `python3 scripts/patch_pipeline_check.py --strict` 와 `pytest tests/128a/ tests/123a/` 통과(무기·맵 변경 시 v2 스키마 검증 ARC1 포함).

### 3.4 TFT `augFit` 참조 누락 7건 (123-A 이월)

| # | augFit 항목(덱) | 누락 항목 | 유형 | 권장 정리안 |
|---|---|---|---|---|
| 1 | True Damage 키아나 리롤 | `간 큰 도박` | 증강(20종 밖) | 19.2 증강 20종 중 실제로 맞는 증강으로 재작성하거나 문장에서 제거 |
| 2 | 아리 패스트 8 | `흐르는 눈물` | 증강(20종 밖) | 같음 |
| 3 | 잭스 슬로우 롤 | `교환의 장+` | 증강(20종 밖 · `교환의 장`만 존재) | `교환의 장`으로 통합하거나 삭제 |
| 4 | 잭스 슬로우 롤 | `요리용 냄비` | 증강(20종 밖) | 재작성 또는 삭제 |
| 5 | 하이퍼팝 코부코 리롤 | `새로고침.exe` | 증강(20종 밖) | 재작성 또는 삭제 |
| 6 | 하이퍼팝 코부코 리롤 | `희귀 컬렉션` | 증강(20종 밖) | 재작성 또는 삭제 |
| 7 | 하이퍼팝 코부코 리롤 | **덱 자체** | 덱(11종 밖) | 항목 삭제 또는 실제 19.2 덱으로 교체(이 항목의 `프리즘 티켓`은 증강 20종에 있음) |

- 현재 화면은 덱이 없으면 링크 없는 굵은 글씨, 증강은 글자만 표시하므로 깨진 링크·오류 표시는 아닙니다.
- **권장안 A(우선)**: `augFit` 5항목을 19.2 덱 11종·증강 20종만 참조하도록 다시 씁니다. 없는 덱 `하이퍼팝 코부코 리롤` 항목은 지우고, 없는 증강 6개는 현재 목록에 있는 증강으로 바꿔 쓰거나 문장을 줄입니다.
- **권장안 B**: 증강 20종 목록에 누락 6종을 추가하는 방향 — 공식 패치 노트·OP.GG 19.2 등 **출처로 등급·티어·효과를 확인한 증강만** 추가합니다(미확인 수치 창작 금지).
- 이번 PR은 편집 데이터(문구·목록)를 수정하지 않고 7건을 `XR1` 경고로 검출·기록만 합니다(후속 정리 항목).

### 3.5 `data/apps.json` ↔ 허브 기준일 불일치

| 게임 | `apps.json` `updated` | 허브 기준일 | 판정 | 권장 정리안 |
|---|---|---|---|---|
| lol | `2026-12-20` | `2026-12-15` (`dataChecked.date`) | **불일치** | 123-A 가 보류한 `dataChecked.date` 재확인 갱신과 함께 같은 날짜로 맞춘다 |
| tft | `2026-12-20` | `2026-12-20` (`patch.checked`) | 일치 | — |
| arc-raiders | `2026-12-20` | `2026-12-22` ("2.11.0 · 2026-12-22 기준") | **불일치** | `apps.arc-raiders.updated` 를 허브 기준일 `2026-12-22` 로 맞춘다 |
| pokemon (참고) | `2026-12-15` | `2026-12-15` (`meta.official` 날짜) | 일치 | 파이프라인 3게임 밖이지만 같은 비교 대상으로 함께 검사 |

- `data/apps.json` 은 여러 PR(#129 등)이 건드릴 수 있어 이번 PR에서 수정하지 않았고, 체커가 `APP1`(불일치)·`APP2`(누락) 경고로 검출합니다.

## 4. 자동 점검 — `scripts/patch_pipeline_check.py`

### 4.1 사용법

```bash
python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40"          # 텍스트 요약
python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --json   # JSON 리포트
python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --md     # Markdown 리포트
python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --strict # error 가 있을 때만 exit 2
```

- 표준 라이브러리만 사용(외부 `jsonschema` 패키지 없음). 기본은 리포트 전용 **exit 0**, `--strict` 는 구조 오류(`error`)가 있을 때만 exit 2(warn·info 는 실패로 바꾸지 않음). `check_build.py`·CI 워크플로는 이 스크립트를 호출하지 않습니다.
- `--root <dir>` 로 다른 루트(테스트용 복사본)를 검사할 수 있습니다.

### 4.2 규칙표

| 규칙 | 코드 | 판정 | 수준 | 내용 |
|---|---|---|---|---|
| PM1 | `version_mismatch` | 레지스트리 version ↔ 허브 버전(DDragon 버전·cdn·sampleVersion 포함) 불일치 | error | LoL `dataChecked.patch`·`version`·`cdn` / TFT `currentVersion`·`sampleVersion` / 아크 HTML "X.Y.Z · 날짜 기준" |
| PM2 | `checked_at_mismatch` | 레지스트리 `checked_at` ↔ 허브 기준일 불일치·미검출 | error | LoL `dataChecked.date` / TFT `patch.checked` / 아크 HTML 날짜 |
| PM3 | `checked_at_future` | 기준일이 `--as-of` 보다 미래 | error | 날짜 역전 |
| PM4 | `stale` | 기준일 경과 일수 > `stale_after_days` | warn | `--as-of` 기준 경과 일수 계산 |
| PM5 | `patch_overdue` | `--as-of` ≥ `next_patch_at` 인데 `checked_at` < `next_patch_at` | warn | 다음 패치 예정일이 지났는데 허브 기준일이 그 전(패치 미반영) |
| PM6 | `next_patch_missing` | `next_patch_at` null·형식 오류·`checked_at` 이전 | info / warn / error | null + `next_patch_note` 있으면 info(일정 미공개), 사유 없으면 warn, 형식 오류·역전은 error |
| PM7 | `source_url_invalid` | 공식 출처 URL 형식 오류 | error | http(s) 형식 검사 |
| PM8 | `stale_after_days_invalid` | `stale_after_days` 가 1~60 정수 아님 | error | — |
| PM9 | `registry_missing_field` | 레지스트리 게임 항목·필수 필드 누락 | error | 필수: `version`·`checked_at`·`next_patch_at`·`source_url`·`stale_after_days` |
| XR1 | `dangling_augfit_ref` | TFT `augFit` 덱·증강 이름이 현재 덱·증강 목록에 없음 | warn | 실제 7건(§3.4) |
| XR2 | `dangling_skill_prereq` | 아크 `skills[].prereq` 가 없는 스킬 id 를 가리킴 | warn | 스킬 데이터가 생길 때만 |
| ID1 | `duplicate_id` | 목록 안 중복 이름·id (아크 무기·ARC·맵·스킬 / TFT 덱·증강 / LoL 증강·챔피언) | error | 중복 ID 차단 |
| ARC1 | `schema_violation` | 아크 `#arc-data` 가 `arc-raiders-v2` 스키마 위반 | error | 최소 JSON Schema 검증기(`$ref`·`oneOf`·`type`·`required`·`properties`·`additionalProperties`·`items`·`enum`·`pattern`·`minimum`·`maximum`·`exclusiveMinimum`·`minLength`·`minItems`·`anyOf`) |
| ARC2 | `dual_mode_range_unexpressed` | 힙/ADS 이중 모드 무기의 `range: null` | info | Dolabra — 화면 "— 수치 없음" 규칙 유지(공백) |
| ARC3 | `dual_mode_range_collapsed` | 이중 모드 무기를 단일 숫자 `range` 로 접음 | warn | — |
| ARC4 | `range_missing_invalid` | 이중 모드 표기가 없는데 `range: null` | error | — |
| ARC5 | `skills_absent` | 스킬 트리 데이터 미보유 | info | v2 `$defs.skill` 정의만 있고 데이터 0건 |
| ARC6 | `map_poi_absent` | 맵 좌표·POI 데이터 없음 | info | v2 `maps[].poi`·`coordinates` 정의만 있음 |
| APP1 | `apps_updated_mismatch` | `data/apps.json <slug>.updated` ≠ 허브 기준일 | warn | lol·arc-raiders 2건 |
| APP2 | `apps_updated_missing` | `apps.json updated` 누락·형식 오류 | warn | — |

### 4.3 현재 실행 결과 (`--as-of "2026-12-26 04:40"`)

- **error 0 · warn 0 · info 5** (`--strict` exit 0) — 140-A에서 실버 팰리스 등재(PM6 info +1)·LoL 기준일 2026-12-26 동기화 뒤 스냅샷 재생성
- 128-A 작성 시점 warn 9 = TFT `augFit` 교차 참조 누락 7건(XR1) + `data/apps.json` 기준일 불일치 2건(APP1: lol·arc-raiders) → 130-B에서 모두 정리(§3.4·§3.5)
- info 5 = 아크 공백 3건(ARC2 Dolabra · ARC5 스킬 미보유 · ARC6 맵 POI/좌표 없음) + 다음 패치 일정 미공개 2건(PM6 아크 레이더스·실버 팰리스)
- 경과 일수: LoL 11일 · TFT 6일 · 아크 4일(임계 14일, 모두 stale 아님). 다음 패치: LoL·TFT D-12(2027-01-07), 아크 미공개(null).
- 2027-01-02 기준으로 돌리면 LoL 만 stale(18일), 2027-01-08 기준이면 세 게임 모두 stale + LoL·TFT `patch_overdue`(PM5)가 잡힙니다(테스트로 고정).

### 4.4 기계 판독용 스냅샷

`python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --json` 출력 그대로입니다. `tests/128a` 가 이 블록과 현재 데이터 실행 결과의 완전 일치를 검사합니다.

<!-- 128A-PIPELINE -->
```json
{
  "as_of": "2026-12-29 22:40 KST",
  "as_of_date": "2026-12-29",
  "registry": "data/patch-pipeline.json",
  "schema": "data/schemas/arc-raiders-v2.schema.json",
  "games": {
    "lol": {
      "label": "LoL 증바람",
      "version": "26.24",
      "hub_version": "26.24",
      "checked_at": "2026-12-26",
      "hub_checked_at": "2026-12-26",
      "checked_age_days": 3,
      "stale_after_days": 14,
      "stale": false,
      "next_patch": "27.1",
      "next_patch_at": "2027-01-07",
      "days_to_next_patch": 9,
      "overdue": false,
      "next_patch_unpublished": false,
      "source_url": "https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/",
      "ddragon_version": "16.24.1",
      "apps_updated": "2026-12-26",
      "apps_matches_hub_date": true
    },
    "tft": {
      "label": "TFT",
      "version": "19.2",
      "hub_version": "19.2",
      "checked_at": "2026-12-26",
      "hub_checked_at": "2026-12-29",
      "checked_age_days": 3,
      "stale_after_days": 14,
      "stale": false,
      "next_patch": "19.3",
      "next_patch_at": "2027-01-07",
      "days_to_next_patch": 9,
      "overdue": false,
      "next_patch_unpublished": false,
      "source_url": "https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/",
      "apps_updated": "2026-12-26",
      "apps_matches_hub_date": false
    },
    "arc-raiders": {
      "label": "아크 레이더스",
      "version": "2.12.0",
      "hub_version": "2.11.0",
      "checked_at": "2026-12-29",
      "hub_checked_at": "2026-12-22",
      "checked_age_days": 0,
      "stale_after_days": 14,
      "stale": false,
      "next_patch": null,
      "next_patch_at": null,
      "days_to_next_patch": null,
      "overdue": false,
      "next_patch_unpublished": true,
      "source_url": "https://arcraiders.com/news/store-update-2-12-0",
      "apps_updated": "2026-12-22",
      "apps_matches_hub_date": true
    },
    "silver-palace": {
      "label": "실버 팰리스",
      "version": "1.0",
      "hub_version": "1.0",
      "checked_at": "2026-12-28",
      "hub_checked_at": "2026-12-28",
      "checked_age_days": 1,
      "stale_after_days": 14,
      "stale": false,
      "next_patch": null,
      "next_patch_at": null,
      "days_to_next_patch": null,
      "overdue": false,
      "next_patch_unpublished": true,
      "source_url": "https://silverpalace.elementagames.com/ko-kr/news",
      "apps_updated": "2026-12-28",
      "apps_matches_hub_date": true
    }
  },
  "apps_dates": {
    "lol": {
      "apps_updated": "2026-12-26",
      "hub_basis_date": "2026-12-26",
      "match": true
    },
    "tft": {
      "apps_updated": "2026-12-26",
      "hub_basis_date": "2026-12-29",
      "match": false
    },
    "arc-raiders": {
      "apps_updated": "2026-12-22",
      "hub_basis_date": "2026-12-22",
      "match": true
    },
    "pokemon": {
      "apps_updated": "2026-12-15",
      "hub_basis_date": "2026-12-15",
      "match": true
    },
    "silver-palace": {
      "apps_updated": "2026-12-28",
      "hub_basis_date": "2026-12-28",
      "match": true
    }
  },
  "arc_metadata": {
    "schema_version": "128-A",
    "schema_errors": 0,
    "counts": {
      "weapons": 26,
      "arc": 26,
      "maps": 7,
      "skills": 0
    },
    "range_missing": [
      "Dolabra"
    ],
    "dual_mode": [
      {
        "name": "Dolabra",
        "mode": "반자동(힙 / ADS 빔)",
        "range": null,
        "represented": false
      }
    ],
    "skills_present": false,
    "map_poi_present": false,
    "map_coordinates_present": false,
    "gaps": [
      {
        "id": "GAP-ARC-1",
        "rule": "ARC2",
        "level": "info",
        "field": "Dolabra",
        "message": "weapons 'Dolabra' — 이중 모드(힙/ADS) 사거리 미표현(range: null, 화면 '— 수치 없음')"
      },
      {
        "id": "GAP-ARC-2",
        "rule": "ARC5",
        "level": "info",
        "field": "skills",
        "message": "스킬 트리 데이터 미보유(#arc-data 에 skills 없음) — v2 스키마 $defs.skill 로 정의"
      },
      {
        "id": "GAP-ARC-3",
        "rule": "ARC6",
        "level": "info",
        "field": "maps[].poi",
        "message": "맵 좌표·POI 데이터 없음(maps[] 는 n·ko·rounds·dur·img·alt·tip 만 보유) — v2 maps[].poi·coordinates 로 정의"
      }
    ]
  },
  "summary": {
    "errors": 3,
    "warnings": 1,
    "info": 5
  },
  "findings": [
    {
      "rule": "PM2",
      "level": "error",
      "message": "TFT: 허브 기준일 2026-12-29 ≠ 레지스트리 2026-12-26",
      "game": "tft",
      "item": "checked_at"
    },
    {
      "rule": "PM1",
      "level": "error",
      "message": "아크 레이더스: 허브 버전 2.11.0 ≠ 레지스트리 2.12.0",
      "game": "arc-raiders",
      "item": "version"
    },
    {
      "rule": "PM2",
      "level": "error",
      "message": "아크 레이더스: 허브 기준일 2026-12-22 ≠ 레지스트리 2026-12-29",
      "game": "arc-raiders",
      "item": "checked_at"
    },
    {
      "rule": "PM6",
      "level": "info",
      "message": "아크 레이더스: 다음 패치 일정 미공개(next_patch_at null) — 공지 확인 주기로 대체",
      "game": "arc-raiders",
      "item": "next_patch_at"
    },
    {
      "rule": "PM6",
      "level": "info",
      "message": "실버 팰리스: 다음 패치 일정 미공개(next_patch_at null) — 공지 확인 주기로 대체",
      "game": "silver-palace",
      "item": "next_patch_at"
    },
    {
      "rule": "ARC2",
      "level": "info",
      "message": "weapons 'Dolabra' — 이중 모드(힙/ADS) 사거리 미표현(range: null, 화면 '— 수치 없음')",
      "game": "arc-raiders",
      "item": "Dolabra"
    },
    {
      "rule": "ARC5",
      "level": "info",
      "message": "스킬 트리 데이터 미보유(#arc-data 에 skills 없음) — v2 스키마 $defs.skill 로 정의",
      "game": "arc-raiders",
      "item": "skills"
    },
    {
      "rule": "ARC6",
      "level": "info",
      "message": "맵 좌표·POI 데이터 없음(maps[] 는 n·ko·rounds·dur·img·alt·tip 만 보유) — v2 maps[].poi·coordinates 로 정의",
      "game": "arc-raiders",
      "item": "maps[].poi"
    },
    {
      "rule": "APP1",
      "level": "warn",
      "message": "TFT: data/apps.json tft.updated 2026-12-26 ≠ 허브 기준일 2026-12-29",
      "game": "tft",
      "item": "updated"
    }
  ]
}
```

## 5. 회귀 테스트 — `tests/128a/test_128a_arc_and_patch_pipeline.py`

- **스키마 정의**: `arc-raiders-v2.schema.json` 의 `$defs`(meta·range_dual·weapon·arc_unit·poi·map·skill), 공백 3건(`GAP-ARC-1/2/3`), Dolabra 위키 참고값(20 m/100 m), 스킬 3계열 enum.
- **실데이터 검증**: `#arc-data` 가 v2 스키마 통과(위반 0), 무기 26·ARC 26·맵 7·스킬 0, 결측 `range` 는 Dolabra 뿐, `skills` 키 없음(창작 0).
- **중복 ID 차단**: 같은 이름의 무기·ARC·맵을 복제한 fixture 에서 `ID1` error 3건 + `--strict` exit 2.
- **Dolabra 이중 모드 표현**: ① 현재 `null` → ARC2 info ② `{hip, ads, unit, source_url, verified_at}` 객체 → 스키마 통과·ARC2 사라짐·`represented: true` ③ 단일 숫자 → ARC3 warn ④ 불완전 객체 → ARC1 error ⑤ 비이중 무기 `range: null` → ARC4 error.
- **실제 리포트**: 레지스트리 값 일치, `error 0 · warn 0 · info 5`(140-A 실버 팰리스 등재), XR1 0건(정리 전 7건), APP1 0건(정리 전 lol·arc-raiders 2건), 공백 GAP-ARC-1/2/3.
- **stale·overdue**: 2027-01-02(LoL 만 stale), 2027-01-08(3게임 stale + LoL·TFT overdue, error 0).
- **불일치 fixture**: 레지스트리 version·ddragon_version(PM1)·checked_at(PM2)·미래 기준일(PM3)·형식 오류 next_patch_at(PM6 error)·source_url(PM7)·stale_after_days(PM8)·필수 필드 누락(PM9)·augFit 교체(XR1 0/1건)·apps.json 갱신(APP1/APP2).
- **문서·CLI**: `<!-- 128A-PIPELINE -->` 스냅샷 일치, 필수 섹션·문구, `--json`/`--md`/텍스트/`--strict`, `exit_code()` 정책(error 일 때만 2).

## 6. 변경 파일과 검증

- **신규 5파일(기존 파일 수정 0 · `dist/**` 미커밋)**
  - `data/schemas/arc-raiders-v2.schema.json` — 아크 레이더스 메타데이터 v2 초안 스키마(무기·ARC·맵·스킬·좌표/POI·공백 3건)
  - `data/patch-pipeline.json` — LoL·TFT·아크 패치 메타 레지스트리(`version`·`checked_at`·`next_patch_at`·`source_url`·`stale_after_days`)
  - `scripts/patch_pipeline_check.py` — 패치 파이프라인·아크 메타데이터 점검 CLI(JSON/Markdown 리포트)
  - `tests/128a/test_128a_arc_and_patch_pipeline.py` — 회귀 테스트
  - `docs/128a-arc-metadata-and-riot-patch-pipeline.md` — 이 문서
- **로컬 검증** (2026-12-26 KST, HEAD 커밋 기준):
  - `python3 scripts/build.py --clean` 통과
  - `python3 scripts/check_build.py` **오류 0 · 경고 0**
  - `python3 tests/run_js_tests.py` 통과
  - `pytest tests/128a/ tests/123a/` 통과
  - `python3 scripts/patch_pipeline_check.py --as-of "2026-12-26 04:40" --strict` exit 0(error 0 · warn 0 · info 5)
- 열린 PR/병렬 브랜치(#231·#232·#233·#129) 무수정 · **Draft PR만 생성 — 병합·운영 배포 없음**.

## 7. 한계와 후속 제안 (이번 PR 미반영)

- **데이터 무수정 원칙**: 허브 HTML·`data/apps.json`·기존 스크립트·테스트는 수정하지 않았습니다. 아래는 후속 정리 후보입니다.
- **TFT `augFit` 7건 정리**(§3.4) — **130-B 완료(2026-12-26)**: `augFit` 4항목을 현재 덱 11종·증강 20종만 참조하도록 다시 씀(제거한 6증강·1덱은 19.2 실재 확인됨, 도감 확장은 후속). `data/apps.json` 기준일도 130-B에서 동기화(lol `2026-12-15`·arc-raiders `2026-12-22`)해 APP1 0건.
- **LoL `dataChecked.date` 갱신** — 123-A 보류분. 실제 재확인일로 올릴 때 `tests/099a` 고정값·본문 3곳·`apps.json` 을 함께 맞춥니다.
- **아크 스킬 트리·맵 POI/좌표 수집** — 위키 Skills(`https://arcraiders.wiki/wiki/Skills`)·공식 지도 등 출처 확인 후 v2 스키마의 `skills[]`·`maps[].poi`/`coordinates` 로만 추가합니다. 확인 전에는 수치·좌표를 만들지 않습니다.
- **아크 다음 패치 일정** — 공식 뉴스에서 공지가 확인될 때까지 `next_patch_at: null` 유지. 공지가 나오면 `data/patch-pipeline.json` 만 채우면 됩니다.
- **캘린더 `t-next` 표기 차이** — TFT 다음 패치는 PT 기준 2027-01-06(캘린더 `t-next` start) / KST 2027-01-07(레지스트리)로 표기가 갈립니다. 캘린더는 이번 PR에서 수정하지 않았고, 한국 적용일이 공식 발표되면 둘을 함께 맞춥니다.
- **한계**: 확인 시각 2026-12-26 04:40 KST 까지의 저장소 데이터와 123-A 가 확인한 공식 패치 일정(27.1·19.3 = KST 2027-01-07, 2.11.0 = 2026-12-22)을 기준으로 합니다. 이후 새 패치·일정 발표가 있으면 `data/patch-pipeline.json` 과 허브 기준일을 갱신하고 `--as-of` 를 바꿔 다시 돌려야 합니다.
