# 218-A — 스테일 테스트 3묶음 정합 · ARC Raiders 82항목 통합검색 편입(749→831·9→10소스) · LoL `#tab-solo` games 결판 · 메이플 P1 문서·테스트 정합

- 작업 브랜치: `feat/218a-arc-search-and-lol-maple-ssot` (기준 `origin/source` `d34187e846f62ff92fc9e4036b008d7b11b17e2d`)
- 작업일: 2026-12-29 (KST) · Pickle 218-A
- 성격: Draft PR 만 제출 — `source` 직접 푸시·병합·배포·Antigravity 이번 차수 제외.
- 원칙: 저장소 실측 + 공식 문서 확인값만 적는다. **추측 수치 0건.**

---

## 0. 한눈에 보기

| 항목 | 결과 |
|---|---|
| 스테일 테스트 3묶음 | `tests/202a` 2건(맵 7/7 confirmed · `hub_mismatch: []`) · `tests/149a_meta::TestArcLoadoutCompareV2::test_header`(2.12.0) · `tests/128a`(ARC 2.12.0/2026-12-29 · 스냅샷 재생성) 정합 → 3스위트 PASS |
| ARC 82항목 통합검색 | **749건 · 9/9 소스 → 831건 · 10/10 소스** (`data/games/arc-raiders/loadout-compare-v2.json` 직접 로드). `UNIFIED_GAMES`+`arc-raiders` · `UNIFIED_TYPES`+`arc` · 고정값 6개 스위트(175a·195a·201a·202a·212a·213a) 갱신 · 신규 `tests/218a` |
| `퀸` 충돌 1건 | `arc-raiders:enemy:queen`(1위) ↔ `lol:champion:Quinn`(2위) — subtitle(`ARC 레이더스 · ARC 적 · …` vs LoL 챔피언)과 `?game=lol` 필터로 구분, 테스트 고정 |
| 구 한글맵명 5건 | `스페이스포트`·`리븐 타이즈`·`푸른 관문`·`묻힌 도시`·`펜돌라 패스` → `ko_audit.resolved[].from` 을 alias 로 넣어 공식명 결과로 회수(전부 stage 1 alias exact) |
| LoL `#tab-solo` games | **`unavailable`** — 원본(증바GG)에 챔피언별 실측 판수 없음(개별 페이지 누적 판수뿐·일괄 수집 불가) → `data/lol/champion-live-tier.json` `meta.solo_games_source: "unavailable"` 기록 · 챔피언 행에 `games`·`low_sample` 추측 필드 0건 · `duo-synergy.json` **146쌍 low_sample 기준(LoL 공식 졸업 종결 제안)** |
| 메이플 P1 | `docs/099a`: 결정석 규칙 5건 `official: true` 승격(Articles/458·459) · `boss_max_party` 28종→**30종** · 패치 `1.2.422(5)`(2026-12-26). `docs/105b`: 패치 `1.2.422(5)` · 0~14성 확률·비용식·스탯표 "공식 문서 미확인" 명시. `tests/033b` 스테일 2건 정합 → **전부 통과** |

---

## 1. Queue 1 — 스테일 테스트 3묶음 정합 & LoL 결판

### 1.1 `tests/202a/test_202a_arc_ko_audit.py` (217-A PR #379 후속)
- `MAP_OFFICIAL` 7/7 `verified` — 217-A가 `maps[].ko` 5건을 공식명으로 동기화했으므로 `conflict_hub_legacy` 0건.
- `test_maps_official_ko_and_hub_legacy_kept`: `maps[].ko == ko_official` 7/7 · 허브 `maps[].ko` 7/7 일치 · 구 한글맵명 5건은 `ko_audit.resolved`(`from`→`to`)에 보존 확인.
- `test_ko_audit_block_and_no_fabrication`: `counts.maps {total 7, confirmed 7, corrected 0, unverified 0}` · `hub_mismatch: []` · `maps ko != ko_official` 0건 · `unverified` 4건 유지 · `resolved` 5건(from: 묻힌 도시·스페이스포트·푸른 관문·리븐 타이즈·펜돌라 패스).

### 1.2 `tests/149a_meta/test_149a_meta_deltas.py`
- `TestArcLoadoutCompareV2::test_header`: `patch_version` `2.11.0 → 2.12.0` (+ `patch_checked_at == 2026-12-29` 1줄 추가).
- 나머지 실패 4건(MetaDeltaEngine 3 · LoLSynergyCounterMeta 1)은 217-A 감사 때부터의 기존 실패다(ARC 무관 — TFT 평균 순위 4.17↔4.16·meta-deltas 스테일·LoL 기준일 12-15↔12-26).

### 1.3 `tests/128a/test_128a_arc_and_patch_pipeline.py`
- `AS_OF` `2026-12-28 04:40 → 2026-12-29 22:40`, 레지스트리 ARC 단언 `2.12.0 / 2026-12-29`(PR #379 반영분), 2027-01-08·01-10 stale/overdue 시나리오를 새 기준일(ARC 12-29)로 재계산, ARC-only stale 은 레지스트리 사본(checked_at 12-22)으로 검증.
- **기준선(baseline) 4건** — 218-A 허용 영역 밖 파일 때문이라 이번 차수에 고칠 수 없다:
  | rule | game | item | 내용 | 원인 |
  |---|---|---|---|---|
  | PM1 | arc-raiders | version | 허브 2.11.0 ≠ 레지스트리 2.12.0 | `site/extra/arc-raiders/index.html` (`site/**` 금지) |
  | PM2 | arc-raiders | checked_at | 허브 2026-12-22 ≠ 레지스트리 2026-12-29 | 같은 원인 |
  | PM2 | tft | checked_at | 허브 2026-12-29 ≠ 레지스트리 2026-12-26 | 213-C TFT 허브 동기화 후 레지스트리 미동기화 |
  | APP1 | tft | updated | `data/apps.json` 2026-12-26 ↔ 허브 기준일 2026-12-29 | 같은 원인 |
- 테스트에는 `BASELINE` 상수로 위 4건만 명시 허용하고 **그 외 새 error/warn 은 0건**을 단언한다(허브 ARC 문구가 `2.12.0 · 2026-12-29` 로, TFT 레지스트리·apps.json 이 12-29 로 정리되면 기준선은 비워진다).
- `docs/128a-arc-metadata-and-riot-patch-pipeline.md` 의 `<!-- 128A-PIPELINE -->` JSON 스냅샷을 현재 실행 결과로 재생성했다(문서 본문 산문은 이번 차수 범위 밖이라 미수정).

### 1.4 LoL `#tab-solo` `games` / `low_sample` 결판 — **unavailable**

**확인한 원본(2026-12-29)**
- `data/lol/champion-live-tier.json` 의 `source.url` = `https://jeungba.gg/champions/`(증바GG · 증바람(아수라장) 라이브 티어 · 패치 26.24 · 실제 경기 약 810만 판).
- 증바GG **티어표 페이지에는 챔피언별 판수가 없다**(전체 "약 810만 판"만 표기). **개별 챔피언 페이지에만** "한국 서버 누적 N판"(예: 케일 `293,236판` · tooltip `패치 구분 없이 누적`)이 있어 173개 페이지를 하나씩 열어야 한다.
- 정적 수집(`curl`)은 Cloudflare 챌린지(`Just a moment...`)로 차단, 브라우저/웹 페치로만 개별 페이지 열람 가능 → 173회 순회는 비현실적이고, 값도 **패치 구분 없는 누적**(`low_sample: games < 2000` 판정 의미 없음)이라 이 필드의 목적(패치 26.24 협곡 솔로 표본 검증)과 맞지 않는다.
- OP.GG·LOL.PS 등에서도 협곡 솔로 랭크 챔피언별 실측 `games` 원본을 이번 조회에서 확인하지 못했다.

**결론(정직 기록)**
- `data/lol/champion-live-tier.json` 에 `meta` 블록 추가:
  - `meta.solo_games_source: "unavailable"` · `meta.solo_games_checked_at: "2026-12-29"` · `meta.solo_games_verified_fields: []` · `meta.solo_games_note`(위 근거) · `meta.solo_games_mode_note`(이 파일은 증바람 모드 — `#tab-solo` 실시간 티어 배지에만 opt-in).
- `champions[173]` 어디에도 `games`·`low_sample` 을 넣지 않는다(추측 0건) — `tests/218a` 가 고정.
- LoL 공식 졸업 종결 제안: **`duo-synergy.json` 146쌍 low_sample(<2,000판, 최소 951) 기준** — `counts.low_sample 146 · threshold 2000 · min_games 951` 실측 유지(Issue #32 보고에 명시).

---

## 2. Queue 2 — ARC Raiders 82항목 통합검색 편입 (749→831 · 9→10소스)

### 2.1 구현 (PR #381 `docs/217a-maple-data-audit.md` §1.3·1.6 그대로)

| 파일 | 변경 |
|---|---|
| `nextjs-app/src/lib/unified-search.ts` | `UNIFIED_GAMES` += `"arc-raiders"`(lol·tft·silver-palace 다음) · `UNIFIED_GAME_LABELS["arc-raiders"]="ARC 레이더스"` · `UNIFIED_TYPES` += `"arc"` · `UNIFIED_TYPE_LABELS["arc"]="ARC 레이더스"` · `UnifiedDatasets` += `arcRaidersWeapons/Shields/Augments/Parts/Enemies/Maps/ResolvedMaps/Patch` · `UNIFIED_DATA_FILES.arcRaiders="games/arc-raiders/loadout-compare-v2.json"` · `UnifiedSourceKey` += `"arc-raiders"` · `buildArcRaidersItems()` · `unifiedDatasetsToItems()` · `emptyUnifiedDatasets()` · 로더 9) ARC 블록(`readSource("arc-raiders", rel)`, count 82) |
| `nextjs-app/src/lib/unified-search-bundled.ts` | `import arcRaiders from "../../../data/games/arc-raiders/loadout-compare-v2.json";` + `"arc-raiders": arcRaiders` |
| `nextjs-app/scripts/sync-search-data.mjs` | `EXTRA_SEARCH_DATA_FILES = ["tft/items.json", "games/arc-raiders/loadout-compare-v2.json"]` (manifest `extra_files` 에 기록 · 필수 6·선택 2 계약 유지) |

**82항목 매핑** (중복 계산 금지 — 맵 7은 82 안에 포함 · 무기 26+방패 3+증강 10+파츠 10+ARC 적 26+맵 7 = 82)

| cat | 수 | id | title | aliases | subtitle | href |
|---|---:|---|---|---|---|---|
| weapon | 26 | `arc-raiders:weapon:<slug>` | `ko`(케틀…) | `name`, `class`, `ammo` | `ARC 레이더스 · 무기 · <class>` | `/arc-raiders/#tab-weapons` |
| shield | 3 | `arc-raiders:shield:<id>` | `ko`(경량 실드…) | `name`, `id` | `ARC 레이더스 · 방패` | `/arc-raiders/#tab-weapons` |
| augment | 10 | `arc-raiders:augment:<id>` | `ko`(노획 마크 1…) | `name`, `id` | `ARC 레이더스 · 증강` | `/arc-raiders/#tab-weapons` |
| part | 10 | `arc-raiders:part:<id>` | `ko`(확장형 총열 II…) | `name`, `id` | `ARC 레이더스 · 파츠` | `/arc-raiders/#tab-weapons` |
| enemy | 26 | `arc-raiders:enemy:<slug>` | `ko`(와스프·퀸…) | `name`, `category` | `ARC 레이더스 · ARC 적 · <category>` | `/arc-raiders/#tab-maps` |
| map | 7 | `arc-raiders:map:<id>` | `ko`(공식명 7/7) | `name`, `alt`, **구 한글명 5건** | `ARC 레이더스 · 맵` | `/arc-raiders/#tab-maps` |

- 모든 항목 `game:"arc-raiders"` · `type:"arc"` · `hub:"arc-raiders"` · `meta.cat` ∈ weapon/shield/augment/part/enemy/map · `meta.patch:"2.12.0"`.
- 구 한글맵명 5건은 `ko_audit.resolved[].from`(Buried City·Spaceport·The Blue Gate·Riven Tides·Pendola Pass)을 alias 로 넣었다.

**실측(Node 22.14.0 `--experimental-strip-types`)**: `item_count 831` · `sources 10/10 ok` · `arc-raiders ok 82` · byType `{champion 173, duo 432, deck 11, item 44, mission 52, character 20, arc 82, coupon 2, tool 15}`.
- `퀸` → 1위 `arc-raiders:enemy:queen`(stage 1 exact) → 2위 `lol:champion:Quinn` → LoL 듀오 3건. `?game=lol` → `lol:champion:Quinn` 1위 + LoL 만. `?game=arc-raiders` → ARC 적 1건. `ㅋ` 1위 `arc-raiders:enemy:queen`(초성 정확, 총 537건).
- 구 한글맵명 5건 → 해당 `arc-raiders:map:*` stage 1 alias exact. 공식명 7/7 stage 1 title.
- `ㅋㅌ` → 상위 2 `arc-raiders:weapon:canto`·`kettle`(chosung_exact). `포탑` → `arc-raiders:enemy:turret` 1위(단 LoL 듀오 부분일치 1건도 남음).
- `?game=arc-raiders` 필터: `실드` total 3 = groups 합계 3 · `아크` total = groups 합계(arc-raiders + tools:tool:arc-raiders-weapon-loadout-tier).

### 2.2 고정값 정합 (테스트 6종)
- `tests/175a`: `UNIFIED_GAMES`/`UNIFIED_TYPES`(+`arc`, 라벨 `ARC 레이더스`) · `EXPECTED_ITEMS 831` · `byType.arc 82` · `arc-raiders ok 82` · `sources 10`.
- `tests/195a`: `EXPECTED_SOURCES/ITEMS/OK` 에 ARC 파생(+1/+82/+1) → Vercel `.generated-search-data` 10소스·831건·10/10 ok · BuildTrace expected 에 `tft/items.json`·`games/arc-raiders/loadout-compare-v2.json` 추가.
- `tests/201a`: `EXPECTED_SOURCES 10` · `EXPECTED_MISSING` 에 `arc-raiders` · 깨진 JSON 케이스 arc missing.
- `tests/202a`(lol duos): `EXPECTED_SOURCES 10` · arc-raiders 정직한 missing.
- `tests/212a`: 실데이터 831·10/10 ok·EXPECT_OK +arc-raiders 82 · 기존 705건 무회귀(arc 제외)·ARC 82건 · Vercel 831·10/10 · 미수록 705·sources 10.
- `tests/213a`: `UNIFIED_TYPES` 9종(`arc`) · 175a/195a/201a 파생 리터럴 갱신 · fs-only 705·8/10 ok ↔ bundled 831·10/10 ok.
- 신규 `tests/218a/test_218a_arc_search_and_lol_maple.py` — 정적 계약 · Node 하네스(퀸 충돌·구 맵명 5·초성 ㅋㅌ·game 필터 groups 합계) · LoL solo games 결판 · 본 문서.

---

## 3. Queue 3 — 메이플스토리 P1 문서·테스트 정합

### 3.1 `docs/099a-next-seo-data.md`
- **결정석 규칙 5건 `official: true` 승격**(근거: 공식 가이드 Articles/458·459, 2026-12-29 열람):
  - `weekly_clear_limit_per_character_12` — 458 "캐릭터당 일주일에 최대 12개의 주간 보스를 처치할 수 있으며"
  - `same_boss_once_per_7_days` — 459 주간 보스 "7일 1회 (난이도 무관)"
  - `weekly_reset_thursday_00` — 458 "판매 개수는 매주 목요일 오전 0시 초기화"
  - `black_mage_monthly_cycle` — 459 검은 마법사 "한달 1회 (난이도 무관)"
  - `party_share_by_members` — 458 "강렬한 힘의 결정의 가격은 처치한 보스의 종류, 입장한 파티원의 수에 따라 각각 다르게 설정됨"
  - sources 는 nexon.com 공식 가이드만 남김(테스트 `official:true → 공식 출처만` 계약).
- `boss_max_party` basis "28종" → **"30종"**(허브 `#maple-data.bosses` 실측 30/56 · 본문 산문도 30종). `max` 없는 26종 표기는 유지(30+26=56).
- 패치 표기: `data_meta.patch_current "1.2.422(5)"` · `patch_current_since "2026-12-26"` · `patch_source_url 150715` · `game_version_context` "KMS 1.2.422(5) (2026-12-26 21:41 마이너버전(5) 적용 · 시즌 보스 힐데 프리아 데미지 오류 수정 · 결정석·스타포스 수치 변경 없음)" · `doc_checked_at 2026-12-29`.
- 허브 `#maple-data.patch` 는 `site/**` 금지로 `1.2.422(4)·2026-12-22·checked 2026-12-23` 그대로 → `data_meta.hub_checked` 유지 + `hub_patch_note` 에 "허브 동기화 시점에 맞춘다" 명시.
- FAQ 3건 basis·sources 문구를 승격 사실에 맞게 갱신. 보류 목록에서 5건 제거.

### 3.2 `docs/105b-starforce-convene-data.md`
- 패치 표기 `1.2.422(5)`(2026-12-26) · `patch_source_url 150715` · `doc_checked_at 2026-12-29` · `hub_patch_note`.
- **"공식 문서 미확인" 정직 명시**: `base_rates_10_to_14`(0~14성 확률) · `base_cost_formula`(비용식·제수 12개) · `stat_table_15_to_22`(스탯표) · `hub_reference_rate_rows`("0~9성·10~14성·30~34성 … 공식 문서 미확인") · `source_notes` 2번째 항목 · 1.2.401 이후 12-29까지 스타포스 수치 변경 공지 없음(1.2.422(5) 포함).
- 공식 표 15~29성 `official:true` 15행, 10~14성 `official:false` 5행 경계는 그대로.

### 3.3 `tests/033b/maplestory/test_maplestory_jobs.py`
- "20 필터가 이름이 아닌 clsId로 판정": 코드가 `j.clsId !== state.jobClass`(부정형) → 단언을 `"j.clsId !== state.jobClass" in src` 로 정합.
- "21 검색 입력 없음": 069-E 에서 `id="job-search"`·`onJobSearch()`·`jobHay()`(이름/계열/스탯/코어/헥사/어빌리티 하이라이트 검색)가 추가됨 → 단언을 "직업 검색 입력·이름 필터 존재(069-E)" 로 대체. **전부 통과(73/73)**.

---

## 4. 검증 (2026-12-29 실행)

- `python3 scripts/build.py --clean` → rc 0
- `python3 scripts/check_build.py` → 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0**
- `python3 tests/verify_images.py` → **오류 0 · 경고 0**
- `python3 scripts/patch_pipeline_check.py --as-of "2026-12-29 23:40" --json` → **ARC1 0** · summary `{errors 3, warnings 1, info 5}` = 기준선 3 error(ARC 허브 2.11.0 PM1/PM2 · TFT 허브 12-29 PM2) + APP1 warn 1 · info 5(PM6×2 · ARC2/5/6)
- `python3 tests/run_js_tests.py` → "모든 스크립트 동작 확인" rc 0
- `cd nextjs-app && npx tsc --noEmit` → rc 0 · `npm run build` → rc 0 (`.generated-search-data` 10파일 + manifest `extra_files` 2종)
- `pytest tests/128a tests/149a_meta tests/175a tests/195a tests/201a tests/202a tests/212a tests/213a tests/217a tests/218a` → **169 passed** · 149a_meta 기존 실패 4건(무관 · 위 1.2) 만 남음
- `python3 tests/033b/maplestory/test_maplestory_jobs.py` → 전부 통과
- `pytest tests/099c tests/105b` → 14 passed · 1 skipped

### 4.1 허용 영역 밖이라 남긴 것 (알림)
- **테스트 `tests/099a/test_099a_seo_data.py`** (검증 목록 밖 · 수정 불가): `docs/099a` 를 P1 대로 `1.2.422(5)`·`official:true` 로 바꿨으므로 구 고정값 2건이 스테일 — `data_meta 허브 일치`(허브는 아직 `1.2.422(4)`) · `처치 12종 제한 official:false · 12`(이제 `true`). 기존 1건(`lol-aram-augment-tier 허브 탭 표기`)은 원래 실패.
- **`tests/148a`** `test_maplestory_boss_crystal_and_starforce_integrity`: 같은 이유로 `patch_current == "1.2.422(4)"` 고정 단언 1건 스테일(그 외 148a 기존 실패 2건은 실버·ARC).
- **허브 `site/extra/maplestory/index.html`** `#maple-data.patch` = `1.2.422(4)`(site/** 금지) · **`site/extra/arc-raiders/index.html`** = `2.11.0/12-22`(금지).
- **`data/patch-pipeline.json` tft(12-26)·`data/apps.json` tft.updated(12-26)** ↔ TFT 허브 12-29(213-C) 불일치 — 허용 목록 밖.
- 다음 차수(사이트/데이터 싱크)에서 위 허브·레지스트리·apps.json 을 맞추고 `tests/099a`·`tests/148a` 고정값을 갱신하면 기준선·스테일이 모두 해소된다.

## 5. 참고
- 공식 가이드: https://maplestory.nexon.com/Guide/N23GameInformation/Articles/458 · https://maplestory.nexon.com/guide/n23gameinformation/articles/459
- 패치 공지: https://maplestory.nexon.com/News/Notice/All/150715 (1.2.422(5), 2026-12-26 21:41)
- 증바GG 티어표: https://jeungba.gg/champions/ · 케일 예: https://jeungba.gg/champions/kayle/ ("한국 서버 누적 293,236판")
- 217-A Q3 감사 문서(설계 원본): PR #381 `docs/217a-maple-data-audit.md` §1.3·1.6
