# 121-A — 미션 무결성 리포트 · 실버 팰리스 자물쇠/회중시계 퍼즐 확장 · ANANTA 공식 출처 점검

- 작성: 2026-12-26 (KST) · 기준 `source` `95b1014f30880dfbe59691e417007196c70eb476`(PR #211 통합 배포본)
- 브랜치: `feat/121a-missions-audit-and-puzzles` (별도 워크트리 `/workspace/work/121a-wt`) · **Draft PR만 생성, 병합·배포 안 함**
- 지시: Google Drive `NEXA AI 작업 지시 보드` 121차 로드맵 중 피클(121-A) — "ananta_missions 10열 스키마 및 공식 출처 링크 동기화, 실버 팰리스 1.0.1 이후 초반 병목 임무 추가 별칭·자물쇠/회중시계 퍼즐 데이터 확장, 중복 slug 및 누락 필드 자동 리포트 스크립트 작성."
- 범위: 신규 `scripts/missions_integrity_report.py` · 신규 `data/game-data/silver-palace/puzzle-guides.json` · `data/game-data/silver-palace/missions.json` **별칭만 가산** · 신규 `tests/121a/test_121a_missions_integrity_and_puzzles.py` · 이 문서 · `docs/097a-next-seo-data.md`·`tests/097a/test_097a_seo_data.py`의 `silver-palace` 파일 목록 스냅샷 1줄(새 파일 반영)
- 하지 않은 일: `scripts/build.py`·`scripts/check_build.py`·`scripts/game_data.py`·`site/**`·`.github/**`·`data/schemas/**`(PR #217 담당)·`data/games/ananta/**` 수정 0, `dist/**` 미커밋, 열린 PR #212~#218 브랜치 무수정, 병합·배포 안 함.

---

## 1. 요약

| 항목 | 결과 |
|---|---|
| 무결성 리포트 스크립트 | 신규 `scripts/missions_integrity_report.py` — 중복 slug · 필수값 누락/빈 값 · status 이상치 · 잘못된 `source_url`/날짜 · 빈 `aliases` 경고 · ANANTA 공식 출처 호스트를 JSON/Markdown 리포트로 출력, error ≥ 1 → rc=1 (`--strict` 는 warning 도 1) |
| 실제 `missions.json` 실행 | **52행 · 고유 slug 52 · published 52 · draft 0 · 별칭 620 · 빈 aliases 0 · error 0 · warning 0 · rc 0** (`--strict` 도 rc 0) |
| ANANTA 샘플 실행(PR #217 파일) | PR #217 브랜치의 `data/schemas/ananta-missions.sample.json` 3행 → **error 0 · warning 0 · rc 0** (source 미병합이라 기본 스캔에는 아직 안 잡힘 · 파일이 생기면 자동 포함) |
| 초반 병목·자물쇠 별칭 확장 | 14개 행에 **121개 별칭 가산**(358→499→**620**). 기존 필드·기존 별칭 삭제 0. `alias_len` **4~25 불변** → 113-A 스냅샷 유지 |
| 자물쇠·회중시계 퍼즐 데이터 | 신규 `data/game-data/silver-palace/puzzle-guides.json` — 가이드 6종: 확인 5종(`corner-set-note-0322`, `stopped-clock-1030`, `mirror-writing-3652`, `round-hall-mirror-5438`, `number-note-2026`) + 회중시계 거울 반전 계산 1종(`pocket-watch-mirror`, **`calculator_only`** — 게임 내 인스턴스 미확인) |
| ANANTA 10열 스키마 | PR #217(120-A)의 `data/schemas/ananta-missions.schema.json`을 중복 생성하지 않고 대조만 함 — 10열 `base_10` 이 109-A/115-A 10열과 같은 이름·같은 순서. 확장 8열(`category`·`region`·`district`·`chapter`·`open_world_elements`·`official_source_url`·`tip`·`likes`) |
| ANANTA 공식 출처 점검 | `data/games/ananta/*.json` URL 참조 55개(고유 21개) 점검 — 20개 200 OK(리다이렉트 후) · 1개 잘못된 URL(`updates.json items.0.url`, 공백 포함) · 공식 호스트 3종만 공식 출처로 분류, 제3자·제휴 호스트 11개 분리. 상세는 §5 매핑표 |
| 로컬 검증 | `build.py --clean` rc 0 · `check_build.py` **오류 0 · 경고 0** · `run_js_tests.py` OK · `pytest tests/121a/` 통과 · 관련 기존 테스트(`115a`·`113a`·`097a`·`109a`) 통과 |

---

## 2. 중복 slug · 누락 필드 자동 리포트 — `scripts/missions_integrity_report.py`

### 2.1 실행

```bash
python3 scripts/missions_integrity_report.py                    # 사람용 요약 + rc
python3 scripts/missions_integrity_report.py --json             # JSON 리포트
python3 scripts/missions_integrity_report.py --markdown         # Markdown 리포트
python3 scripts/missions_integrity_report.py --out-dir reports  # missions-integrity-report.{json,md} 저장
python3 scripts/missions_integrity_report.py --strict           # warning 도 rc=1
python3 scripts/missions_integrity_report.py --path FILE --kind auto
```

- 기본 대상: `data/game-data/silver-palace/missions.json` + `data/game-data/*/missions.json`(다른 게임이 생기면) + 있으면 `data/schemas/ananta-missions.sample.json`(PR #217 병합 후 자동 포함). 읽기 전용이며 데이터를 고치지 않습니다.
- 종료 코드: error ≥ 1 → `rc=1`, 아니면 `rc=0`. `--strict` 는 warning ≥ 1 도 `rc=1`.

### 2.2 검사 규칙

| 구분 | 코드 | 내용 |
|---|---|---|
| E ① 중복 slug | `duplicate_slug` | 시트 전체(초안 포함)에서 같은 `slug` 가 두 번 나오면 error |
| E ② 필수 필드 누락/빈 값 | `missing_required_field` | 109-A 10열의 필수 8열(`status, slug, title, next_action, location_or_requirement, steps, game_version, verified_at`) + 확장 필수 `category`. ANANTA 는 `region` 까지, published 행은 `official_source_url` 필수 |
| E ② 형식 | `invalid_steps`·`invalid_aliases` | `steps` 1개 이상의 비어 있지 않은 문자열 배열 · `aliases` 문자열 배열(빈 문자열 금지) |
| E ③ status 이상치 | `invalid_status` | `published` \| `draft` 밖의 값 |
| E ④ 잘못된 날짜 | `invalid_verified_at` | `verified_at` 이 `YYYY-MM-DD` 실제 달력 날짜가 아님 |
| E ④ 잘못된 URL | `invalid_source_url` | `source_url` 이 공백 없는 `http(s)://호스트` URL 이 아님(빈 문자열 포함) |
| E ④ ANANTA 공식 출처 | `invalid_official_source_url` | `official_source_url` 호스트가 공식 목록(`www.anantagame.com`·`store.steampowered.com`·`prtimes.jp`·`*.anantagame.com`) 밖 |
| W ⑤ 빈 aliases | `empty_aliases` | `aliases` 가 없거나 `[]` 이면 warning(옵션 열) · `empty_aliases_rows` 에 집계 |
| W ⑥ 그 밖 | `duplicate_alias`·`invalid_slug`·`invalid_sheet_date`·`invalid_sheet_status`·`invalid_row` | 행 안 별칭 중복(대소문자 무시) · slug 정규식 · 시트 상위 메타 형식 |

- ANANTA 공식 호스트 상수는 PR #217 스키마 `x-nexa-rules.official_source_hosts` / `official_source_host_suffixes` 와 **같은 값**으로 맞췄습니다. `evil-anantagame.com`·`www.anantagame.com.evil.example` 같은 위장 호스트와 `ananta.evergamer.com`·`anantapedia.com`·`quartr.com`·`en.wikipedia.org` 는 공식으로 통과하지 않습니다.

### 2.3 실제 `missions.json` 실행 결과 (2026-12-26)

```text
[missions-integrity] data/game-data/silver-palace/missions.json — silver-palace · 행 52 · published 52 · draft 0 · error 0 · warning 0
[missions-integrity] 합계 — 대상 1 · error 0 · warning 0 · OK
rc=0 (--strict rc=0)
```

`--markdown` 출력 요지:

| 대상 | 종류 | 행 | 고유 slug | published | draft | 별칭 | 빈 aliases 행 | error | warning |
|---|---|---|---|---|---|---|---|---|---|
| `data/game-data/silver-palace/missions.json` | silver-palace | 52 | 52 | 52 | 0 | 620 | 0 | 0 | 0 |

- 문제 0건 — 중복 slug 0 · 필수값 누락 0 · status 이상치 0 · `verified_at` 52/52 유효 날짜 · `source_url` 52/52 유효 URL · 빈 aliases 0.
- PR #217 브랜치 파일로 시험 실행: `python3 scripts/missions_integrity_report.py --path <120a-wt>/data/schemas/ananta-missions.sample.json` → **ananta · 행 3 · published 1 · draft 2 · error 0 · warning 0 · rc 0**.

---

## 3. 실버 팰리스 "1.0.1 이후" 초반 병목 임무 별칭 확장

### 3.1 버전 표기 확인 (2026-12-26 기준)

- **확인된 최신 클라이언트 핫픽스**: 2026-12-24 공식 `Fixes and Optimizations`(30건 수정 + 100 Reactor Crystal 보상). 커뮤니티·보도 표기는 빌드 **1.0.1.21**(IndiaTimes 12-25), 퀘스트 단계 자료에는 **1.0.1.8**(silverpalacewikivietnam) — 12-18·12-19·12-24 핫픽스가 이어졌습니다. 공식 페이지에는 "1.0.1.21" 같은 빌드 번호가 적혀 있지 않습니다.
- **콘텐츠 버전 1.0.1**("Of Bygone Dreams and First Snow" — Bunsen·Argentide·House of Greed)은 **2027-01-25 예정**으로 아직 출시 전입니다(silverpalacetracker 12-06, silverpalace.guide). 따라서 "1.0.1 이후" 는 **1.0 + 12-24 핫픽스까지 반영된 현재**로 해석했습니다.
- 12-24 공식 패치노트(`silverpalace.elementagames.com/en-us/newsDetail?id=388`)의 초반 진행 막힘 수정: City Errands > **A Song for Times Gone**("Find the costume thief" 목표에서 Mini Enigma·Borough Blitz 미발동) · Business Expansion > **The First Step to Becoming an Acquaintance**(Alf 상호작용으로 진행 막힘) · **Special Response** 목표 상호작용 · **Contamination Clearance** 몬스터 소실 · North Church Quarter·Bridgehead·The Scarlet Poison 맵 추락 · Hilbert's Hotel 다음 방 전투 미시작 · Silver-Kinesis · 상자 열림 · The Peak 록온 튜토리얼 잔류.
- 위에 적은 수정 퀘스트 3종(A Song for Times Gone 등)은 현재 52행 시트에 **행이 없어** 기존 행에 억지로 별칭을 붙이지 않았습니다. 새 행 추가는 52행 스냅샷(`109a`·`113a`·`115a`)을 함께 고치는 별도 작업으로 남겼습니다(§8).

### 3.2 추가 별칭 121개 (기존 필드·기존 별칭 삭제 0, 앞뒤 순서 유지)

근거는 ① 이미 그 행의 제목·`steps`·`tip`·`location_or_requirement` 에 있는 표기, ② 12-25 갱신 `silverpalacebuild.com/quests` 스토리·씬 부제·업적명, ③ 12-24 공식 패치노트·캐릭터 직함(`data/game-data/silver-palace/characters.json`), ④ `tooltip.gg`·`silvernia.dev` 등 1.0 공략 교차 확인 문구뿐입니다. 게임에 없는 수치·인물·정답은 넣지 않았습니다.

| slug | 행 내용 | 별칭 수 | 추가한 별칭 | 근거 |
|---|---|---|---|---|
| `constabulary-safe` | 강당 금고 1209 | 22→25 (+3) | black and white · 블랙 앤 화이트 · superintendent rex | silverpalacebuild Act II Scene II 부제 "Black and White"·Superintendent Rex |
| `the-peak-airship` | The Peak 프롤로그 | 19→25 (+6) | a fall from the peak · 여왕 아고리아 · 아고리아 · 퓨리스트 · purist · evermore airship | 업적/씬 부제 "A Fall From the Peak", 기존 steps "여왕 아고리아"·"퓨리스트" |
| `case-file-clues` | Case File 단서 5종 | 19→25 (+6) | old nightmares · 오래된 악몽 · detective's office · tactical assault · 몰려 있던 시신 · 3 mm 자국 | 씬 부제 "Old Nightmares"·"Detective's Office", 기존 steps "몰려 있던 시신"·"전술 강습", 표기 "3 mm" |
| `assistant-red-rose` | Assistant 지원자 3인 | 22→25 (+3) | first day on the job · 첫 출근 · mystery of the stolen silver | 씬 부제 "First Day on the Job"·사건명 "Mystery of the Stolen Silver" |
| `the-dead-scene` | The Dead 현장 조사 | 22→25 (+3) | walking into the rain · 그림 기자 · grimm | 씬 부제 "Walking Into the Rain"·캐릭터 그림(기자, grimm) |
| `all-becomes-clear` | All Becomes Clear 추론 | 19→25 (+6) | identifying john doe · 존 도 · john doe · corner clinic · light tube · storage box | 씬 부제 "Identifying John Doe"·walkthrough "Corner Clinic"·"light tube"·"storage box" |
| `resurrection-mystery` | 부활 미스터리 | 12→24 (+12) | curious deduction · the resurrection mystery · midnight echoes · the new moon's blessing · 다중 엔딩 추리 · 증거판 · 부활 미스터리 · 리버사이드 · 리버사이드 묘지 거리 · 1,000 exp · 600 원자로 결정 · 재추론 무료 | 공식 패치노트 "The Resurrection Mystery under Curious Deduction", 업적 `midnight-echoes`·`the-new-moons-blessing`, 기존 location/steps |
| `boss-vita-et-mors` | Vita et Mors 프롤로그 보스 | 16→25 (+9) | 삶과 죽음 · 퓨리스트 보스 · purist boss · 프롤로그 최종 보스 · 스턴 게이지 4000 · 노란 섬광 · 패링 타이밍 · 보스 바 공유 · 두 개의 형체 | `bosses.json` 표기 "삶과 죽음", 기존 location "두 개의 형체가 하나의 보스 바를 공유"·tip "노란 번쩍임", walkthrough Purist boss |
| `boss-rex` | 렉스 보스 | 16→25 (+9) | 감독관 · 렉스 감독관 · 흑과 백의 천칭 · superintendent rex · 전격 40% · 전격 내성 40% · stun 8000 · 스턴 8000 · 경찰서 마당 | 캐릭터 자료(렉스: 감독관·흑과 백의 천칭), 기존 tip "전격 저항 40%"·스턴 8,000 |
| `act1-the-return` | The Return 첫 장면 | 22→25 (+3) | post-golden age · memoir bar · coronation | 씬 부제 "Post-Golden Age"·Memoir Bar·coronation celebrations |
| `lockbox-south-church` | 남부 교회구 금고 3곳 | 11→25 (+14) | 회중시계 · 문양이 그려진 종이 · 구석에 떨어진 종이 · 패턴 스케치 · pattern-sketched note · corner-set note · 코너 클리닉 정원 · 코너 클리닉 옥상 · 금고 0322 · 저울과 상자 · 회중시계와 열쇠 · 그림 카드 짝 · 0322 금고 · clinic safe | tooltip.gg 한국어 표기 "문양이 그려진 종이 · 구석에 떨어진 종이", allthings.how·nerdschalk 영문 메모 이름, 기존 steps "그림 카드 짝 메모" |
| `lockbox-central-toroid` | 중앙 토로이드 금고 4곳 | 11→25 (+14) | 멈춘 시계 · 벽시계 · 1030 금고 · 시계 금고 · 시간이 멈춘 곳 · stopped clock · wall clock · time stopped · 금고 1030 · 원탑 시계 · 중앙 토로이드 시계 · 서쪽 시계 방 · 추리 게임 금고 · 서재 금고 | tooltip.gg "벽에 멈춘 시간", silvernia "Stopped clock", 기존 steps "시계 금고 1030"·"서재 금고 1476"·"추리 게임 금고 5280" |
| `puzzle-types` | 퍼즐 8종 기믹 | 10→25 (+15) | 미니 에니그마 · mini enigma · 퍼즐 종류 · 잠긴 상자 · challenger's lockbox · wallborne maze · spinotrode reactivation · lighting recalibration · streetscape recreation · ruins restoration · grid shutdown · 실버 키네시스 · silver-kinesis · 오작동 게이트 · 고장난 전력망 | 기존 steps 의 영문 퍼즐 이름·"실버-키네시스", 공식 패치노트 "Mini Enigma" |
| `lockpick-quality` | 자물쇠 피킹 | 7→25 (+18) | 자물쇠 따기 · 락픽 · 락픽 훅 · 텐션 렌치 · lockpick hook · lock picking · lockpicking · 등급 5단계 · 내구도 100 · 내구도 300 · 자물쇠 난이도 · 4단계 난이도 · 피킹 포인트 · 정답 지점 · 락픽 회복 · 60초 · 1시간 40분 · pick quality | 기존 steps 의 등급·내구도·회복 수치, tooltip.gg 한국어 표기("락픽 훅·텐션 렌치·맞는 지점") |

- 전체 별칭 **499 → 620**(신규 121개). `alias_len` 은 **4~25 그대로**(113-A `<!-- 113A-MISSIONS -->` 스냅샷과 일치) · 행 수 52 · 13필드 순서·값 변경 0(별칭 배열에만 가산).
- `python3 scripts/validate_missions_sheet.py` → 행 52 · 10열 52/52 · 13필드 52/52 · 왕복 변환 OK · 정합성 OK.
- `tests/115a`·`tests/113a` 통과(106 passed).

---

## 4. 자물쇠 · 회중시계 퍼즐 데이터 확장 — `data/game-data/silver-palace/puzzle-guides.json`

`missions.json` 에 행을 더하지 않고(52행 스냅샷 보존) 별도 확장 JSON 에 퍼즐 단서·표·풀이를 정리했습니다. `scripts/game_data.py` 의 `meta.sections` 번들에는 넣지 않는 **참고 확장 데이터**입니다(로더·허브 동작 불변). 새 파일 때문에 097-A의 `silver-palace` 파일 목록 스냅샷(`docs/097a-next-seo-data.md`·`tests/097a/test_097a_seo_data.py`)만 6종 → 7종으로 최소 갱신했습니다.

### 4.1 구조

```
schema_version / game / updated_at / verified_at / status / note / verification_levels
sources[14]  — id · name · url · kind · checked_at
guides[6]    — id · mission_slug(또는 null) · category · puzzle_type · title · aliases · location · location_note
               code(4자리 또는 null) · verification(verified|calculator_only|unverified) · confidence
               game_version_note · clue · steps[] · tips[] · data{} · source_urls[] · limitations
```

- `verification`: `verified` = 독립 출처 2곳 이상 일치 · `calculator_only` = 게임 내 인스턴스 미확인, 계산 규칙만 · `unverified` = 단일 출처/근거 미확인. `verified` 는 `source_urls` 2곳 이상, 그 밖은 `limitations` 비어 있지 않음을 테스트가 검사합니다.

### 4.2 수록 가이드 6종

| id | 연결 `mission_slug` | 유형 | 정답/코드 | 검증 | 출처 수 |
|---|---|---|---|---|---|
| `corner-set-note-0322` | `lockbox-south-church` | symbol-grid (회중시계 상징 표) | `0322` | verified | 6 |
| `stopped-clock-1030` | `lockbox-central-toroid` | clock | `1030` | verified | 6 |
| `mirror-writing-3652` | `safe-code-index` | mirror-writing | `3652` | verified | 6 |
| `round-hall-mirror-5438` | `safe-code-index` | mirror-writing | `5438` | verified | 5 |
| `number-note-2026` | `lockbox-early-four` | arithmetic | `2026` | verified | 5 |
| `pocket-watch-mirror` | `null` | mirror-clock (계산 도구) | 없음(null) | **calculator_only** | 1(허브) |

### 4.3 회중시계 문양 금고 — `corner-set-note-0322` (핵심 확장)

- 위치: 사우스 처치 쿼터 · 코너 클리닉 뒤편/위쪽 **정원(고가 마당)**. 출처에 따라 "옥상"(silvernia·SPGG·silverpalace.info)과 "정원"(allthings.how·nerdschalk·silverpalaceguide)으로 갈리며, 같은 금고를 다르게 부른 것으로 봤습니다(페가수스로 접근 · 위치 설명 일치).
- 메모 2장: **Pattern-Sketched Note**(문양이 그려진 종이 — 동그라미 친 쌍 4개) + **Corner-Set Note**(구석에 떨어진 종이 — 4×4 숫자표). 첫 그림=행, 두 번째 그림=열.
- 숫자표(출처 2곳 일치): 행/열 순서 `scales(저울) · trunk(상자) · pocket_watch(회중시계) · crossed_keys(열쇠)`

| 행＼열 | 저울 | 상자 | 회중시계 | 열쇠 |
|---|---|---|---|---|
| 저울 | 7 | **0** | 2 | 9 |
| 상자 | 7 | 1 | **2** | 1 |
| 회중시계 | 4 | 0 | 3 | **3** |
| 열쇠 | 0 | **3** | 8 | 2 |

- 동그라미 쌍 순서: 저울+상자 **0** → 회중시계+열쇠 **3** → 상자+회중시계 **2** → 저울+회중시계 **2** = **0322** (맨 앞 0 유지, 마지막 자리에서 자동 열림).
- 회중시계가 실제로 상징으로 등장하는 **확인된** 퍼즐입니다. 다만 "회중시계 거울 반전" 계산을 요구하는 게임 퍼즐은 별개로 **미확인**입니다(아래 4.4).

### 4.4 회중시계 거울 반전 — `pocket-watch-mirror` (`calculator_only`)

- 허브 `site/extra/silver-palace/index.html` 의 `calcWatch()` 와 같은 산술 규칙: `real_minutes = (720 - ((h % 12) * 60 + m)) % 720`, 시는 `floor(/60) || 12`, 분은 `% 60` (예: 3:20 → 08:40, 08:40 → 03:20, 9:00 → 03:00, 12:00 → 12:00).
- **한계(limitations)**: 게임 안에서 이 계산을 요구하는 퍼즐 인스턴스·정답은 웹·기존 데이터에서 확인하지 못했습니다(2026-12-26). `calculator_only` 이며 게임 정답·코드로 안내하지 않습니다. 허브 기본값(3:20 → 08:40)과 공식 콘텐츠는 일치하지만 게임 정답 근거는 아님을 명시했습니다.

### 4.5 그 밖의 확인된 퍼즐

- `stopped-clock-1030`: 센터 원탑 서쪽 건물 위층, 금고 위 벽시계 10:30 → **1030**(시 먼저, 분 나중 · 거울 반전 아님). 출처 6곳.
- `mirror-writing-3652`: 부티크구 한여름 밤 무도회장 남서쪽 나무문 거울 글씨 → **3652**. 같은 무도회장 남동쪽 꽃병 방은 0004(혼동 주의).
- `round-hall-mirror-5438`: 센터 원탑 하수도 원형 홀 북쪽 작은 방 거울 글씨 → **5438**.
- `number-note-2026`: 메도우구 창가 방 수식 메모 `104 ∞ 98 = ?` — 합+차 규칙(23 ∞ 7=3016, 26 ∞ 15=4111, 53 ∞ 52=1051) → 합 202, 차 6 → **2026**.

---

## 5. ANANTA `ananta_missions` 10열 스키마 · 공식 출처 링크 점검

### 5.1 경로·스키마 확인 (중복 생성 안 함)

- 지시서의 `data/game-data/ananta/` 폴더는 **없습니다**. ANANTA 자료는 `data/registry.json` 의 `data_dir` 대로 **`data/games/ananta/`** 에 있습니다(`game_meta.json`·`locations.json`·`characters.json`·`home.json`·`updates.json`·`i18n.json`·`weapons_sample.json`). `data/game-data/` 에는 `silver-palace` 1종만 있습니다(097-A 감사와 동일; `game_data.py` 는 `meta`·`characters`·`attributes` 필수 섹션을 요구해 ANANTA 미이관).
- `ananta_missions` 스키마는 **PR #217(120-A)이 `data/schemas/ananta-missions.schema.json`·`ananta-missions.sample.json`·`scripts/validate_ananta_missions_sheet.py` 로 이미 작성**했고 아직 `source` 에 병합되지 않았습니다. 이 PR 에서는 그 파일들을 만들거나 고치지 않았습니다. 우리 리포트 스크립트의 상수와 규칙이 그 스키마와 맞는지만 대조했습니다.
- 121-A 가 `source` 에 새로 만든 스키마 파일: **0개**(중복 방지).

### 5.2 10열 ↔ ANANTA 확장 열 매핑 (PR #217 스키마 `x-nexa-columns` 대조)

| # | 열 | 구분 | 필수 | 값 출처 / 점검 |
|---|---|---|---|---|
| 1 | `status` | base 10 | 필수 | `published` \| `draft` (109-A 와 동일) |
| 2 | `slug` | base 10 | 필수 | `^[a-z0-9]+(-[a-z0-9]+)*$` · 중복 금지 · URL 불변 |
| 3 | `title` | base 10 | 필수 | 임무 제목 |
| 4 | `aliases` | base 10 | 옵션 | `|` 목록 셀 |
| 5 | `next_action` | base 10 | 필수 | 다음 행동 한 줄 |
| 6 | `location_or_requirement` | base 10 | 필수 | 자유 텍스트 세부 위치 |
| 7 | `steps` | base 10 | 필수 | 줄바꿈 목록 셀 |
| 8 | `game_version` | base 10 | 필수 | 예: `v1.0-preview` |
| 9 | `verified_at` | base 10 | 필수 | `YYYY-MM-DD` 실제 날짜 |
| 10 | `source_url` | base 10 | 옵션 | 임의 http(s) URL |
| 11 | `category` | 확장 | 필수 | 공통 |
| 12 | `region` | 확장 | 필수 | `data/games/ananta/locations.json#cities[].id` (`nova-city`, `chongxiao`) |
| 13 | `district` | 확장 | — | `locations.json#cities[].districts[].id` (`downtown`·`residential`·`financial`·`nightlife`·`longqi-village`·`temple-district`) |
| 14 | `chapter` | 확장 | — | 챕터/프롤로그 |
| 15 | `open_world_elements` | 확장 | — | `locations.json#marker_types` + `#layers` (+ `exploration`·`puzzle`) |
| 16 | `official_source_url` | 확장 | **published 필수** | `game_meta.json#official_links`(type `official_site`·`steam`·`press_release`) + `*.anantagame.com` 만 |
| 17 | `tip` | 확장 | — | 공통 |
| 18 | `likes` | 확장 | — | 공통 |

- `base_10` 은 109-A/115-A 10열과 **같은 이름·같은 순서**입니다. ANANTA 샘플(PR #217) 3행에 이 리포트 스크립트를 돌려 error 0·warning 0 을 확인했습니다.

### 5.3 `data/games/ananta/` 공식 출처 URL 점검 (2026-12-26 KST · curl -L, UA 일반 브라우저)

| 파일 | URL 참조 | 유효 URL | 잘못된 URL | 호스트 수 |
|---|---|---|---|---|
| `characters.json` | 16 | 16 | 0 | 2 |
| `game_meta.json` | 17 | 17 | 0 | 8 |
| `home.json` | 4 | 4 | 0 | 4 |
| `locations.json` | 2 | 2 | 0 | 2 |
| `updates.json` | 16 | 15 | **1** | 6 |
| `i18n.json`·`weapons_sample.json` | 0 | 0 | 0 | 0 |
| **합계** | **55** (고유 21) | **54** | **1** | 12 |

| 호스트 | 참조 수 | 분류 | 공식 출처 허용 | HTTP(리다이렉트 후) | 비고 |
|---|---|---|---|---|---|
| `www.anantagame.com` | 22 | 공식 사이트 (`official_links.type=official_site`) | ✅ | 200 | `official_links[0]` · characters 6 · updates 기사 11 · facts 2 · locations 1 · home 1 |
| `store.steampowered.com` | 2 | 공식 Steam (`steam`) | ✅ | 200 | `https://store.steampowered.com/app/4814120/` (`steam_appid` 4814120) |
| `prtimes.jp` | 6 | 공식 보도자료 (`press_release`) | ✅ | 200 → **prtimes.com** 로 301 | `official_links[2]`·facts·home·updates. 스키마 허용 호스트는 `prtimes.jp` 이며 리다이렉트는 정상 동작 |
| `quartr.com` | 2 | 투자자료 (`investor`) | ❌ | 200 | NetEase Q3 2026 실적 — `official_source_url` 로 쓰면 스키마 위반(참고용) |
| `en.wikipedia.org` | 1 | 위키백과 (`wikipedia`) | ❌ | 200 | 참고용 |
| `ananta.evergamer.com` | 4 | **제휴/외부 사전예약 카운터(공식_links 미등재)** | ❌ | 200 → **mgn.gg/ananta** | `game_meta.preregistration.source_url`·facts·home rail·updates. `home.json` notice 는 "공식 카운터"라고 부르지만 `official_links` 에 없고 공식 도메인도 아니며 리다이렉트 목적지가 `mgn.gg` → **공식 출처로 쓸지 결정 필요(미확인)** |
| `anantapedia.com` | 11 | 제3자 팬 DB | ❌ | 200 | `characters.json` 10명 `source_url` · `locations.json` `cities[0].districts[0]`(downtown) — 공식 출처 아님(스키마 규칙상 `source_url` 참고용으로만) |
| `gamerstogether.cz` | 3 | 제3자 보도 | ❌ | 200 | `monetization.character_gacha`·`cosmetics`·facts "캐릭터 가챠 없음" 보도 근거 |
| `www.pocketgamer.biz` | 1 | 제3자 보도 | ❌ | 200 | `regions.china_license.source_url` |
| `api.steampowered.com` | 1 | Steam Web API 피드 엔드포인트 | (피드) | 200 | `updates.json sources[0].url` — 출처 링크가 아니라 수집 피드 |
| `steamstore-a.akamaihd.net` | 1 | Steam 뉴스 CDN | ❌ | **000(잘못된 URL)** | `updates.json items.0.url` — 경로에 **공백**과 키릴 문자 원문(`PlayGround.ru - официальная группа`)이 그대로 들어가 RFC 3986 URL 이 아님. 자동 수집 피드 원문이라 손대지 않았고 문서로만 보고 |
| `knowitallnation.com` | 1 | 제3자 보도 | ❌ | 200 | `updates.json items.1.url` |

**`game_meta.official_links` 원문 5종**

| type | URL | 200 확인 |
|---|---|---|
| `official_site` | `https://www.anantagame.com/` | ✅ |
| `steam` | `https://store.steampowered.com/app/4814120/` | ✅ |
| `press_release` | `https://prtimes.jp/main/html/rd/p/000000668.000071247.html` | ✅ (→ prtimes.com) |
| `investor` | `https://quartr.com/events/netease-inc-9999-q3-2026_3gmsRewd` | ✅ (참고용) |
| `wikipedia` | `https://en.wikipedia.org/wiki/ANANTA` | ✅ (참고용) |

**점검 결과**

1. 공식 출처 3종(`www.anantagame.com`·`store.steampowered.com`·`prtimes.jp`)은 모두 200(리다이렉트 후) 이고 `game_meta.official_links` 의 type 분류와 PR #217 스키마의 `official_source_hosts` 가 서로 맞습니다.
2. `official_links` 에 `investor`(quartr)·`wikipedia` 2종이 들어 있지만 스키마의 공식 허용 호스트에는 넣지 않은 상태가 맞습니다(스키마 메모 "investor·wikipedia 링크는 참고용이며 official_source_url 로 쓰지 않는다" 와 일치).
3. **정합성 이슈 2건(수정 안 함·보고)**:
   - `updates.json items[0].url` 이 공백·비ASCII 가 섞인 잘못된 URL → `missions_integrity_report.py` 의 URL 규칙으로도 error. 다음 수집 주기에 덮어쓰이므로 데이터 수정 대신 보고만 합니다.
   - `ananta.evergamer.com` 이 facts·`preregistration.source_url`·home rail·updates 에서 근거로 쓰이고 "공식 카운터"로 설명되나 `official_links` 에 없고 공식 도메인(`anantagame.com`)이 아니며 `mgn.gg/ananta` 로 리다이렉트됩니다. 공식 카운터로 인정하면 `official_links` 에 `type: partner_counter`(또는 유사)로 등재하고 스키마 정책을 정비해야 합니다 — **사용자/뮤즈 결정 사항(미확인)**.
4. 경로 안내: 지시서의 `data/game-data/ananta/` 는 오타/예정 경로로 보이며 실제 파일은 `data/games/ananta/` 에 있습니다. `ananta_missions` 시트가 생길 자리는 별도 결정이 필요합니다(`data/game-data/ananta/` 로 가려면 `meta.json`·`characters`·`attributes` 필수 섹션 이관 선행).

---

## 6. 회귀 테스트 — `tests/121a/test_121a_missions_integrity_and_puzzles.py`

```bash
python3 -m pytest tests/121a/ -v
```

| 영역 | 확인 내용 |
|---|---|
| 실제 데이터 | `missions.json` 52행 · 고유 slug 52 · published 52 · 별칭 620 · 빈 aliases 0 · error 0 · warning 0 · CLI rc 0 · `--json` 합계 |
| 합성 오류 | 중복 slug(published/draft 혼합 포함) · 필수 8열+`category` 누락/빈 값(파라미터화) · `steps` 빈 목록/빈 항목 · `status` 이상치 · 잘못된 `source_url` 6종 · 잘못된 `verified_at` 4종 · 시트 상위 날짜 warning · slug 형식 warning |
| aliases | 빈 목록/키 누락 → warning(오류 아님) · 문자열/빈 항목 → error · 행 안 중복(대소문자 무시) → warning |
| ANANTA 스키마 | 자동 종류 판별 · `region` 필수 · published `official_source_url` 필수(draft 는 통과) · 공식 아닌 호스트 7종 거부 · 공식 호스트 5종 허용 · PR #217 샘플이 있으면 자동 스캔·통과(없으면 skip) |
| CLI | 정상 rc 0 · error rc 1 · warning rc 0 / `--strict` rc 1 · `--json`/`--markdown`/`--out-dir` · 깨진 JSON rc 1(`unreadable`) |
| 퍼즐 확장 | `puzzle-guides.json` 구조(출처 14·가이드 6·id/출처 URL 유일·검증 등급·미확인 한계 명시) · 연결 `mission_slug` 실존 및 코드 일치 · 0322 문양 표 계산 = 0322 · 2026 합+차 규칙 · 거울 반전 공식 = 허브 `calcWatch()`(3:20→08:40) · `calculator_only` 명시 |
| 별칭 확장 | 합계 620 · `alias_len [4,25]` 불변 · 추가 별칭 근거 표본 · 115-A 별칭 보존 · 52행 불변 |
| ANANTA 출처 | `data/games/ananta/` 실존(지시서 경로 `data/game-data/ananta/` 부재 확인) · URL 55참조/고유 21/잘못 1건(`updates.json items.0.url`) · `official_links` 5종 type·호스트 규칙 · 문서 매핑표 문구 |

---

## 7. 로컬 검증 (2026-12-26 KST, `/workspace/work/121a-wt`)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | rc 0 — `콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0` |
| `python3 tests/run_js_tests.py` | rc 0 — `모든 스크립트 동작 확인` |
| `python3 -m pytest tests/121a/ -v` | 통과 (70 passed · 1 skipped — PR #217 샘플 skip) |
| `python3 -m pytest tests/115a tests/113a tests/097a -q` | 106 passed |
| `python3 tests/109a/test_109a_readiness.py` | 132 passed · 0 failed · 0 skipped |
| `python3 scripts/validate_missions_sheet.py` | 정합성 OK (52행 · 10열 52/52 · 13필드 52/52) |
| `python3 scripts/game_data.py --check` | 정합성 OK — 게임 1종 (임무 52건) |
| `python3 scripts/missions_integrity_report.py` | error 0 · warning 0 · rc 0 (`--strict` rc 0) |

---

## 8. 미확인 · 남은 일

- **회중시계 거울 반전은 게임 내 퍼즐 인스턴스 미확인** — `pocket-watch-mirror` 는 `calculator_only`(허브 계산기 산술 규칙만). 확인된 회중시계 관련 퍼즐은 코너 클리닉 0322(문양 표)와 멈춘 벽시계 1030(시각 그대로 읽기)입니다.
- **1.0.1.21(12-24 핫픽스) 수정 퀘스트 3종**(A Song for Times Gone · The First Step to Becoming an Acquaintance · Special Response 등)은 52행 시트에 행이 없어 별칭을 붙이지 않았습니다. 새 행 추가 + 52행 스냅샷 갱신은 별도 작업입니다.
- **`ananta.evergamer.com`(→mgn.gg/ananta) 공식 여부** — `official_links` 미등재·공식 도메인 아님. 공식 카운터로 인정할지 결정 필요(§5.3).
- **PR #217 병합 후** `data/schemas/ananta-missions.sample.json` 이 자동으로 리포트 기본 대상에 들어갑니다(현재 통과 확인). 실제 `ananta_missions` 시트·행은 아직 0행(출시 전).
- 코너 클리닉 0322 위치 표기(정원 vs 옥상)는 출처가 갈려 두 표기를 모두 적고 정원(고가 마당)으로 정리했습니다. 게임 내 직접 실측은 하지 않았습니다(오프라인).
- `updates.json items.0.url` 잘못된 URL 은 데이터를 고치지 않았습니다(자동 수집 피드 원문).
