# 216-A — 3번 타자 아크 레이더스(ARC Raiders) 사전 데이터 감사 (읽기 전용)

- 기준 커밋: PR #377 브랜치 `feat/215a-lol-loader-wire-and-tests` (`c10cd2f2885d0fe02a8ade23332425bcc4bbaf32`, `origin/source` `32bc78df4874764a05f7c6124fa322b1f316ca8c` + PR #376 재정렬본 `3dbf00de06127fa5be687c50bc50134139058dcc` 위)
- 감사일: 2026-12-29 KST
- 성격: **읽기 전용 사전 감사** — 데이터·스키마·허브 수정 0건. 이 문서만 추가한다(허용 영역 `docs/216a-arc-data-audit.md`).
- 원칙: 저장소 실측 + 공식·위키 라이브 조회(2026-12-29)로 확인한 값만 적는다. **추측 수치 0건.**

---

## 1. 데이터 위치와 규모 (실측)

| 위치 | 내용 | 실측 규모 |
|---|---|---|
| `data/games/arc-raiders/loadout-compare-v2.json` | ARC 비교 메타 v2 초안 (`status: normalized-draft`, `editorial: false`) | 90,880 B · 2,882행 · weapons 26 · loadouts 6 · maps 7 · catalogs(augments 10 · shields 3 · quick_use 10 · ammo 6 · parts 10) · arc_enemies 26 · unverified 4 · compare.leaderboards 10(+note) |
| `site/extra/arc-raiders/index.html` `#arc-data` | 허브 인라인 JSON | weapons 26(`ko` 26) · arc 26(`ko` 0) · maps 7(`ko` 7 · 공식명) |
| `site/extra/arc-raiders/index.html` 인라인 JS | `AUGS` 10 · `SHIELDS` 3 · `QUICK` 10 · `PRESETS` 5 + `applyBeginner()` 1 | 로드아웃 프리셋 총 6 |
| `site/static/js/arc-hub-images.js` | `ARC_HUB_IMAGES` | parts 10 · shields 3 · arc 26 · maps 7 (290,610 B) |
| `data/schemas/arc-raiders-v2.schema.json` | v2 제안 스키마 (`x-nexa.version 128-A`, `wired_into_build: false`, validator `scripts/patch_pipeline_check.py`) | 14,386 B · 451행 · `$defs`: meta·range_dual·weapon·arc_unit·poi·map·skill |
| `data/patch-pipeline.json` → `games.arc-raiders` | 패치 파이프라인 버전·신선도 메타 | version 2.11.0 · checked_at 2026-12-22 · stale_after_days 14 · next_patch_at null |

- 데이터 파일 `patch_version`: `2.11.0` · `patch_checked_at`: `2026-12-22` · `generated_at`: `2026-12-26T18:50:00+09:00`.
- 허브 표기: 타이틀·메타·칩 `2.11.0 기준`, 탭바 `2.11.0 · 2026-12-22 기준`, 접기 상세 `버전 2.11.0 · 티어 2.9.0 기준` (티어·수치 근거는 마지막 Live Update 2.9.0 반영).
- 교차 정합(실측): 데이터 weapons 26 = 허브 weapons 26 (이름·`ko` 모두 1:1), maps 7 = 허브 maps 7 (이름 일치), arc_enemies 26 = 허브 arc 26 (이름 1:1), parts 10 = `ARC_HUB_IMAGES.parts` 10키, 로드아웃 5개(`free`·`solo`·`farming`·`pvp`·`arc`)는 허브 `PRESETS` 값과 7필드 전부 일치, `beginner`는 `applyBeginner()` 값과 일치.

## 2. 최신성 (2026-12-29 기준)

| 항목 | 값 | 판정 |
|---|---|---|
| 데이터·허브·patch-pipeline 버전 | **2.11.0** · checked_at **2026-12-22** | 공식 최신보다 **1패치 뒤** |
| `patch_pipeline_check.py --json` 실측 (2026-12-29 실행) | `checked_age_days: 7`, `stale_after_days: 14`, `stale: false`, `next_patch_unpublished: true` | stale 규칙상 아직 아님(경과 7일 · stale 예정일 2027-01-05) |
| 공식 뉴스 최신 (arcraiders.com/news, 2026-12-29 조회) | **Store Update 2.12.0 · 2026-12-29** > 2.11.0(12-22) > 2.10.0(12-15) > Live Update 2.9.0(12-08) > Store Update 2.8.0(12-01) | 최신은 2.12.0 (오늘) |
| 2.12.0 내용 (arcraiders.com/news/store-update-2-12-0, 2026-12-29) | Sandwalker Set 색상 변형 2종(Red · White/Blue) 추가(재시작 불필요) · **Amplified Weapons 연구 과제 소폭 변경** · 알려진 UI 문제 2건(멀티스텝 퀘스트 체크마크 미표시 · Flickering Flames Reward Pass 'available' 표시) | 무기·ARC·스킬 수치/밸런스 변경 **없음** |

- **최신성 결론**: 버전 배지·`patch_version`·`patch_checked_at`·`patch-pipeline.json`·스키마 `x-nexa.source_urls.latest_patch`(store-update-2-11-0)가 2.11.0에서 멈춰 있다(1패치·7일 지연). 2.12.0은 스토어·UI·연구 과제 성격이라 무기/ARC 수치에는 영향이 없지만, 표기 갱신은 필요하다. 마지막 Live Update는 2.9.0(12-08)이라 "티어 2.9.0 기준" 표기는 유효하다.
- `patch_pipeline_check.py`는 stale을 14일 규칙으로만 보므로 현재 ARC를 stale로 잡지 않는다(`stale: false`). 버전 불일치(허브 2.11.0 vs 공식 2.12.0)는 이 규칙이 감지하지 못하는 사각지대다.

## 3. 공식 한글명 통일률 (202-A 검수 범위 82항목 기준)

### 3-1. 데이터 파일 (`loadout-compare-v2.json`)

| 분류 | 전체 | `ko` 채움 | 공식/인게임 표기 확인 | 불일치 |
|---|---:|---:|---:|---:|
| 무기 | 26 | 26 (100%) | 26 | 0 |
| 방패 | 3 | 3 | 3 | 0 |
| 증강 | 10 | 10 | 10 | 0 |
| 파츠 | 10 | 10 | 10 | 0 |
| 맵 | 7 | 7 (`ko_official` 7) | 2 | **5** (`ko_status: conflict_hub_legacy`) |
| ARC 적 | 26 | 26 | 26 | 0 |
| **합계** | **82** | **82 (100%)** | **77 (93.9%)** | **5 (6.1%)** |

- **불일치 5건은 전부 맵**: 데이터 `maps[].ko`가 구값(`묻힌 도시`·`스페이스포트`·`푸른 관문`·`리븐 타이즈`·`펜돌라 패스`)으로 남아 있고, 공식명(`파묻힌 도시`·`우주기지`·`블루 게이트`·`갈라진 물결`·`펜돌라 고개`)은 `ko_official`에만 있다.
- 현재 허브 `maps[].ko`는 **공식명 7/7**이다(구값 0건). 즉 지금은 **데이터가 허브보다 뒤처진** 상태이며, 이 때문에 `tests/149a_meta::TestArcLoadoutCompareV2::test_maps_and_resources`(`m["ko"] == h["ko"]`)가 실패한다.
- `ko_audit.hub_mismatch` 5건은 "허브 구표기"를 기록한 202-A 시점 메타인데, 현재 허브는 공식명이므로 메타가 현재 상태와 어긋난다(정리 대상).
- `catalogs.quick_use` 10건은 한글 문자열 10개(밴디지·실드 리차저·연막 수류탄·아드레날린 샷·제세동기·울프팩 수류탄·시커 수류탄·스냅 블라스트·라이더 툴·레이더 해치 키)지만 **202-A 검수 범위 밖(미검수)** 이며 공식 표기(붕대·실드 충전기 등)와 번역어가 섞여 있다.
- 스킬은 데이터 0건이라 한글명 0건(검수 불가).

### 3-2. 허브 화면 표시

| 분류 | 허브에 공식 한글명 표시 | 비고 |
|---|---:|---|
| 무기 | 26 / 26 | `weapons[].ko` 표시 |
| 맵 | 7 / 7 | 허브 `maps[].ko` = 공식명 |
| ARC 적 | 0 / 26 | 허브 `arc[]`에 `ko` 필드 없음(영문 `n`만) |
| 증강 | 0 / 10 | `AUGS`는 영문 `n`만 |
| 방패 | 0 / 3 | `SHIELDS`는 영문 `n`만 |
| 파츠 | 0 / 10 | 추천 파츠 문구가 영문 제품명 |
| **합계** | **33 / 82 (40.2%)** | 데이터에는 `ko`가 있으나 허브가 안 읽음 |

- **용어 불일치(허브 산문)**: 허브 본문이 `경량 방패` 6회 · `중량 방패` 2회로 쓰는데, 공식·데이터 표기는 `경량 실드 · 준중량 실드 · 중량 실드`다(공식 FAQ "중량 실드", OP.GG "경량/준중량/중량 실드"). 명시 표기 8건이 공식 용어와 다르고, 허브 전체 `방패` 34회 vs `실드` 25회(25회 중 22회는 아이템명 `실드 리차저`).
- 허브 `arc` 카드의 본문 팁에는 `퀸`(4) · `마트리아크`(4) · `프리깃`(3) · `파이어플라이`(1) · `불리`(1)처럼 한글 ARC 이름이 일부만 산발적으로 등장한다(공식 한글명 표시 필드 아님).

## 4. 빈틈 점검 — 무기 / 로드아웃 / 3갈래 스킬 트리 / 맵별 추출 가이드

### 4-1. 무기

- **종수**: 허브·데이터 26종. 2026-12-29 조회한 ARC Raiders 위키 `Weapons` 표의 무기명 26종과 **이름 1:1 일치**(순서도 동일). 클래스 분포(실측): 돌격소총 5 · 전투소총 4 · SMG 3 · 산탄총 3 · 권총 3 · 특수 3 · 핸드캐논 2 · 저격소총 2 · LMG 1.
- **결측 필드(실측)**: `range` null 1/26(Dolabra — `range_dual`로 힙 20m·ADS 100m만 기록) · `ads_rpm` 비-null 2/26(Dolabra·Bantam) · `range_dual` 비-null 1/26(Dolabra) · `conditional` 비-null 5/26(Dolabra·Venator·Bantam·Rascal·Hullcracker) · `slots` 빈 배열 5/26(Dolabra·Bantam·Jupiter·Rascal·Equalizer — 위키 Mod Slots N/A와 일치).
- **빈틈 ① 스키마 드리프트 (실패 유발)**: 허브 `#arc-data.weapons[]`에 `ko`가 추가됐는데 `arc-raiders-v2.schema.json` `$defs.weapon`은 `additionalProperties: false`이고 `ko`가 없다 → `python3 scripts/patch_pipeline_check.py --json` 실행 시 **ARC1 오류 26건** (`$.weapons[0..25]: 허용되지 않은 필드 'ko'`). 스키마·허브 모두 이번 허용 영역 밖이라 기록만 한다.
- **빈틈 ② 증폭(Amplification) 데이터 0건**: 위키 `Weapons` 문서가 `Amplification`·`Amplified Weapons` 문서로 연결되고, 공식 2.12.0 패치가 "Amplified Weapons 연구 과제 소폭 변경"을 다루는데, 데이터·허브·스키마에 증폭 관련 필드가 0이다(허브 본문 "업그레이드(I~IV)와 증폭으로만 성능을 올립니다" 1회 텍스트뿐).
- **빈틈 ③ 스키마 메타 문구 노후**: `x-nexa.current_source`가 "`data/games/arc-raiders/` 디렉터리는 없음"이라고 적지만 현재 `loadout-compare-v2.json`이 그 경로에 있다. `x-nexa.source_urls.latest_patch`도 store-update-2-11-0(2.11.0)로 남아 있다.

### 4-2. 로드아웃

- **프리셋 6종**: `beginner`(첫 판 · 초보) · `free`(무자본) · `solo`(솔로) · `farming`(파밍) · `pvp`(PvP) · `arc`(ARC 사냥). 데이터 `loadouts` 6건 = 허브 가이드 카드 6장 = 허브 플래너(`applyBeginner()` + `PRESETS` 5키). 값 7필드 전부 일치(실측).
- 빈틈: 로드아웃에 **스킬 트리 선택(어느 3계열에 몇 포인트)** 이 전혀 없다 — 스킬 데이터 0건과 직결. 각 로드아웃의 `map`은 영문 맵 이름(Dam Battlegrounds 등)으로만 기록돼 있고 한글 맵명과의 조인 필드가 없다.
- `loadouts[].status`는 6건 모두 `verified`지만 파일 전체는 `normalized-draft`·`editorial: false`이고, `unverified` 4건(maps[].coordinates · maps[].poi · skills · weapons[Dolabra].range)이 그대로 열려 있다.

### 4-3. 3갈래 스킬 트리

- **데이터 0건**: 허브 `#arc-data`에 `skills` 키 없음, 데이터 파일 `unverified`에 `skills` 항목, 스키마에는 `$defs.skill`만 정의(사용 0건). `patch_pipeline_check.py`는 `ARC5 info — 스킬 트리 데이터 미보유`만 출력. `patch_pipeline_check.py` 실측 `counts.skills: 0`.
- **위키 실측(arcraiders.wiki/wiki/Skills, 2026-12-29 조회)**: 스킬 트리는 3계열 **Conditioning · Mobility · Survival**이고, 본문 스킬 표 행 수는 **총 48개(계열별 16 · 16 · 16)** 다. 스킬 포인트는 레벨업당 1포인트로 총 76, 완료한 Expedition마다 최대 5포인트 추가, 전체 리셋은 포인트당 2,000 Coin. 큰 노드는 1번째 10포인트(2개 중 택1), 2번째 30/40포인트(3개 중 최대 2개).
- 스키마 `$defs.skill`가 요구하는 필드(id · tree · name · max_points · prereq · effect · source_url · verified_at)를 채울 원본 표는 위키에 존재하지만, **한국어 공식명은 0/48 확인된 바 없음**(공식 한글 자료에서 스킬명을 확인하지 못함 — 추측 금지).
- 빈틈: 데이터·허브·로드아웃 어디에도 스킬 노드/계열/포인트가 없고, 허브 가이드에도 스킬 트리 섹션이 없다.

### 4-4. 맵별 추출 가이드

- **맵 데이터 7종**: 허브 맵 카드는 "해금 판수 · 라운드 시간 · 1줄 tip · 이미지 · 플래너 버튼"만 보여 준다.
- **탈출·추출 언급 맵 2/7**: `Dam Battlegrounds` tip("추출 지점은 400m 안에 들어오면 HUD 상단에…") · `Pendola Pass` tip("안전한 탈출은 Ballistic Gondola뿐…"). 나머지 5맵(`Buried City`·`Spaceport`·`The Blue Gate`·`Riven Tides`·`Stella Montis`)의 tip에는 추출/탈출 언급이 없다.
- **일반 탈출 팁 섹션(`#guide-extract`)**: 항목 6개(추출 지점 400m·시간 경과 폐쇄 / 카고 엘리베이터 약 45초 / 레이더 해치 키 10~15초·1명씩 / 다운 상태 조작·마감 직전 연장 / 펜돌라 고개 곤돌라 / 40분 라운드 컨디션과 ARC Orbiter). 맵별이 아니라 공통 팁이다.
- **맵별 추출 지점·POI·좌표 0/7**: `maps[].poi`·`maps[].coordinates` 모두 `null`, `poi_status`·`coordinates_status` 모두 `unverified`(GAP-ARC-3 유지). 즉 맵별 추출 지점 이름·위치·개수 데이터가 없다.
- 빈틈: "맵별 추출 가이드"는 사실상 **공통 탈출 팁 6줄 + 2맵 한 줄 tip**이 전부다. 7맵 중 5맵은 추출 안내가 데이터·허브 어디에도 없다.

## 5. 기존 실패 테스트 원인 1줄 메모 (`tests/149a_meta` · `tests/154a` · `tests/180a`)

실행: `python3 -m pytest tests/149a_meta tests/154a tests/180a -q` → **10 failed · 79 passed** (2026-12-29, 이번 브랜치 HEAD). 이번 216-A 변경(증강 아이콘 null·문서)과 무관한 기존 실패다.

- `149a_meta::TestMetaDeltaEngine::test_engine_exists_and_cli_check_passes` — `compute_meta_deltas.py --check`가 FAIL(차이 필드 banner·baseline_status·changed_items·games·sources): 커밋된 델타가 최신 허브·메타 데이터와 어긋남.
- `149a_meta::TestMetaDeltaEngine::test_tft_items_match_source_and_previous` — TFT `avg_place` 4.17(델타) ≠ 4.16(현재 meta) 스냅샷 불일치.
- `149a_meta::TestMetaDeltaEngine::test_engine_write_is_deterministic_modulo_generated_at` — 엔진 재계산 결과가 커밋된 델타 JSON과 다름(같은 원인).
- `149a_meta::TestLoLSynergyCounterMeta::test_header` — `synergy-counter-meta.data_checked` 2026-12-15 ≠ 허브 `lol-data.dataChecked.date` 2026-12-26.
- `149a_meta::TestArcLoadoutCompareV2::test_maps_and_resources` — ARC 데이터 `maps[].ko`(묻힌 도시 등 구값 5건) ≠ 허브 `maps[].ko`(파묻힌 도시 등 공식명) — §3-1 참고.
- `154a::TestLolBaselineSnapshot::test_header_fields` / `test_same_as_of_is_skipped_today_and_used_next_patch` — LoL baseline 스냅샷 `as_of` 2026-12-15 ≠ 허브 `dataChecked.date` 2026-12-26(2건 같은 원인).
- `154a::TestOverlayBundles::test_committed_bundles_equal_builder_output` / `test_cli_json_reports_three_games_under_limit` — 커밋된 TFT 오버레이 번들이 빌더 최신 출력과 다름(생성 타임스탬프·체크섬 차이 포함).
- `180a::test_export_real_sitemap_smoke` — 커밋된 `dist/sitemap.xml` URL이 `https://tierq.pages.dev/`인데 테스트가 옛 도메인 `https://goldmir-95.github.io/`를 기대.

## 6. 조치 제안 (우선순위 · 전부 이번 트랙 허용 영역 밖이라 기록만)

| 우선 | 항목 | 대상 | 내용 |
|---:|---|---|---|
| P0 | ARC 데이터 `maps[].ko` 5건 공식명 동기화 | `data/games/arc-raiders/loadout-compare-v2.json` | `ko = ko_official`, `ko_status = verified`로 바꾸면 149a_meta 맵 테스트 해소·허브와 일치 |
| P0 | 스키마 `$defs.weapon`에 `ko` 허용 추가 | `data/schemas/arc-raiders-v2.schema.json` | ARC1 오류 26건 해소 |
| P1 | 버전 2.11.0 → 2.12.0(2026-12-29) 갱신 | `data/patch-pipeline.json` · 허브 배지/메타 · 스키마 `latest_patch` URL | patch_version·patch_checked_at·next_patch_note, 허브 타이틀/탭바/접기, `x-nexa.current_source` 문구 정정 |
| P1 | 허브에 한글명 표시 확대 | `site/extra/arc-raiders/index.html` | ARC 26·증강 10·방패 3·파츠 10 (`ko`는 데이터에 이미 10/10·26/26·3/3·10/10 존재) |
| P1 | 허브 산문 "방패" → 공식 "실드" 용어 정리 | `site/extra/arc-raiders/index.html` | 경량 방패 6·중량 방패 2 등 |
| P2 | 스킬 트리 데이터 수집 | 신규(스키마 `$defs.skill`) | 위키 Skills 표 48노드(3계열 16/16/16, 2026-12-29 조회)에서 출처·확인일과 함께 수록, 한국어 공식명은 확인된 것만 |
| P2 | 맵별 추출 가이드 보강 | 허브 `#guide-extract`·`maps[].tip`·`maps[].poi` | 5맵 추출 안내 부재, 추출 지점 POI/좌표 0/7(출처 확인 전 null 유지) |
| P2 | 증폭(Amplification) 데이터 조사 | 신규 | 위키 Amplified Weapons·2.12.0 연구 과제 변경 — 현재 0건 |
| P3 | `ko_audit.hub_mismatch` 메타 정리 | `data/games/arc-raiders/loadout-compare-v2.json` | 현재 허브는 공식명 7/7이라 202-A 시점 메타와 어긋남 |

## 7. 근거 출처 (2026-12-29 조회)

| # | 출처 | URL | 확인 내용 |
|---|---|---|---|
| W1 | ARC Raiders 공식 뉴스 | https://arcraiders.com/news | 최신 Store Update 2.12.0(2026-12-29) · 2.11.0(12-22) · 2.10.0(12-15) · Live Update 2.9.0(12-08) |
| W2 | ARC Raiders 공식 Store Update 2.12.0 | https://arcraiders.com/news/store-update-2-12-0 | Sandwalker Set 색상 2종 · Amplified Weapons 연구 과제 소폭 변경 · 알려진 UI 문제 2건 · 수치 변경 없음 |
| W3 | ARC Raiders 위키 Weapons | https://arcraiders.wiki/wiki/Weapons | 무기 26종 표(클래스·수치·Mod Slots), Amplification·Amplified Weapons 문서 연결 |
| W4 | ARC Raiders 위키 Skills | https://arcraiders.wiki/wiki/Skills | 3계열 Conditioning·Mobility·Survival, 스킬 표 48행(16/16/16), 스킬 포인트 총 76·Expedition 최대 5·리셋 2,000 Coin/포인트, 큰 노드 10/30/40 |
| R1 | 저장소 실측 | `loadout-compare-v2.json` · `site/extra/arc-raiders/index.html` · `arc-hub-images.js` · `arc-raiders-v2.schema.json` · `patch-pipeline.json` | §1~§4 수치 전부 |
| R2 | 검증 명령 실측 | `python3 scripts/patch_pipeline_check.py --json` · `python3 -m pytest tests/149a_meta tests/154a tests/180a -q` | ARC1 오류 26건·info 4건 / 10 failed·79 passed |

> 참고(범위 밖 관찰): `tests/123a`도 4건 실패한다(허브 기준일 2026-12-29 vs 레지스트리 2026-12-26, `patch_pipeline_check` 오류 1건은 TFT 기준일 불일치). ARC 실패는 위 ARC1 오류 26건이 원인이다.
