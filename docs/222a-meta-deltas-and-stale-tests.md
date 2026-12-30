# 222-A — `149a_meta` 델타 재생성 · 스테일 테스트 최소 정합 · `123a` 원인 진단

> 기준: `origin/source` `bd1d778644ea0e14629763c36121756bf22c0fd8` · 작업일 2026-12-30 · 브랜치 `feat/222a-meta-deltas-and-lol-split-doc`
> 범위: 문서 2개(`docs/222a-lol-split-design.md`·이 문서) · 데이터 동기화(`meta-deltas.json`·`synergy-counter-meta.json`·`lol-2026-12-26.json`) · 엔진 하드코딩 날짜 1곳 · 테스트 4파일. `site/extra/**`·`site/templates/**`·`site/static/**`·`dist/**`·워크플로·동결 파일 수정 0건.

## 1. `tests/149a_meta` 실패 4건 → 0건 (`48 passed` → `52 passed`)

219-A 진단(`docs/219a-149a-meta-diagnosis.md`)의 최소 정합안 A·B를 적용했다. 추측 수치 없음 — 전부 원본 재계산 결과다.

| # | 조치 | 근거 |
|---|---|---|
| 1 | `data/meta-snapshots/lol-2026-12-26.json` 헤더 `as_of`·`as_of_kst`를 `2026-12-15` → **`2026-12-26`** 로 정정(+ provenance note에 218-A 기준일 동기화 경위 명시) | 허브 `#lol-data.dataChecked.date`가 218-A에서 `2026-12-15 → 2026-12-26`으로 동기화됐는데 기준선 스냅샷 헤더만 옛 날짜로 남아, 재생성 시 엔진(`find_previous`)이 이 스냅샷을 '직전 스냅샷'으로 오인해 LoL 24명 전원이 `same / baseline_required=false`로 뒤집히는 것을 막았다. 스냅샷 챔프 데이터는 현재 허브와 24/24 동일(추출 7fa6f39). `tests/154a`의 불변식(`snapshot.as_of == dataChecked.date`)도 이 정정으로 회복. |
| 2 | `scripts/compute_meta_deltas.py` `_lol_item()` note의 하드코딩 `기준일 2026-12-15` → 현재 `lol_cur["as_of"]` 값 주입 | 기준일이 바뀔 때마다 같은 스테일이 note에 재발하지 않게. 이번 재생성 결과 note는 `기준일 2026-12-26`. |
| 3 | `data/lol/synergy-counter-meta.json` 헤더 `data_checked 2026-12-15 → 2026-12-26` · `generated_at 2026-12-30T12:48:00+09:00` | 허브 `dataChecked.date`와 일치. 본문 수치 변경 0건(4줄 diff). |
| 4 | `python3 scripts/compute_meta_deltas.py --write --check` 재생성 | `generated_at 2026-12-26T18:29:42 → 2026-12-30T12:48:02`, `tft.as_of 2026-12-26T15:08:02 → 2026-12-29T20:30:25`, `[check] OK`. 직전 비교 기준은 기존 `tft-2026-12-26T1320.json` 그대로(새 스냅샷 생성·수정 없음). |
| 5 | `tests/149a_meta/test_149a_meta_deltas.py` 기대값 최소 갱신 | TFT trend `{up:3,down:6,same:2}`→`{up:4,down:7,same:0}`, banner `▲4 ▼7`·`as_of 2026-12-29T20:30:25+09:00`, morde `+0.08/순위 −3`, ahri `+0.25`, 1위 `qiyana`·ashe `2위`, 티어 교체 4건(jhin·kayle·morde S→A, draven A→S), LoL `snapshot_files=[lol-2026-12-26.json]`, synergy `data_checked="2026-12-26"`, LoL reason에 `2026-12-26` 확인. |

### 재계산된 TFT 델타 (현재 `data/tft/meta.json` 12-29 20:30 ↔ 스냅샷 12-26 13:20)

| 덱 | 평균 등수 | 변동 | 순위 | 티어 |
|---|---|---|---|---|
| qiyana | 4.27 → **4.15** | ▲0.12 | 4 → **1** | S |
| ashe | 4.14 → **4.16** | ▼0.02 | 1 → 2 | S |
| draven | 4.30 → **4.26** | ▲0.04 | 6 → 3 | A → **S** |
| jax | 4.35 → **4.32** | ▲0.03 | 8 → 5 | A |
| viego | 4.35 → **4.34** | ▲0.01 | 7 → 6 | A |
| kayle | 4.25 → **4.32** | ▼0.07 | 2 → 4 | S → **A** |
| jhin | 4.25 → **4.34** | ▼0.09 | 3 → 7 | S → **A** |
| morde | 4.28 → **4.36** | ▼0.08 | 5 → 8 | S → **A** |
| malzahar | 4.37 → **4.41** | ▼0.04 | 9 → 9 | A |
| vayne | 4.41 → **4.50** | ▼0.09 | 11 → 10 | A |
| ahri | 4.40 → **4.65** | ▼0.25 | 10 → 11 | A |

- `hotfix_detected=false`(19.2b 유지) · `meta_shift_detected=true` · `changed_items=11`(전부 TFT).
- LoL 증바람은 직전 비교 스냅샷 없음 → 24명 `trend="new"` · `baseline_required=true` 유지(파생 순위 1위 Brand).

## 2. `tests/123a` 실패 4건 원인 진단 (코드·테스트 무수정)

1. **원인**: `tests/123a/test_123a_four_games_sync.py`가 기준 시각을 `AS_OF="2026-12-26 02:35 KST"`로 고정하고 그날의 허브 스키마·감사 스냅샷을 기대하는데, 이후 218-B·219-A가 TFT·ARC 데이터를 12-29로 갱신해 기준 시각이 데이터보다 과거가 됐다.
2. **증상**: `test_four_hub_schema_and_counts`는 TFT `patch.checked`(기대 `2026-12-26` vs 실제 `2026-12-29`)와 ARC 허브 문구(`2.11.0 · 2026-12-22 기준` vs `2.12.0 · 2026-12-29 기준`)에서 실패하고, 나머지 3건(`test_real_audit_as_of_2026_12_26`·`test_doc_snapshot_matches_current_audit`·`test_cli_json_md_and_strict`)은 같은 고정 시각으로 감사하면 G3 error 2건(`TFT`·`ARC` `기준일 2026-12-29 이 기준 시각보다 미래`, `errors 2` vs 기대 `0`)이 나고 `<!-- 123A-AUDIT -->` 문서 스냅샷이 현재 결과와 달라진 탓이다.
3. **성격**: 데이터·감사 엔진 결함이 아니라 시간 고정 테스트의 기준일 드리프트다 — 해결하려면 `AS_OF`·문서 스냅샷·기대 버전(2.12.0/12-29)을 새 기준일로 올리는 별도 차수가 필요하다(이번 PR 범위 밖).

## 3. 무관 스테일 테스트 최소 정합 (`tests/148a`·`tests/104a`)

### `tests/148a/test_148a_multigame_data.py` (2 failed → 0)

- `test_silver_palace_pity_and_vitality_calculator_integrity`: `meta.checked_at` 기대 `2026-12-15` → 실제 `2026-12-28`. 이어서 걸린 허브 문구 `실버 팰리스(Silver Palace) 1.0`(폐기 표기) → 현재 문구 `실버 팰리스 1.0 공략 허브`.
- `test_arc_raiders_v2_data_and_schema_integrity`:
  - 무기 키 검사 `set(w) == required` → `required ⊆ set(w) ⊆ schema.$defs.weapon.properties`(217-A가 허용한 선택 `ko` 등), 유닛도 `arc_unit.properties`까지 허용.
  - `patch_pipeline_check.py --strict` 호출의 고정 `--as-of "2026-12-26 17:30"` → `"2026-12-29 23:00"`(위와 같은 PM3 미래 기준일 error 3건 해소).
  - ARC 버전 단언 `2.11.0 / 2026-12-22` → 실제 `2.12.0 / 2026-12-29`(`2.12.0 · 2026-12-29 기준` 문구 포함).

### `tests/104a/test_104a.py` (2 failed → 0)

- `SpecialCardCopy104A::test_lol_card_copy`: 206-C 이후 `/lol/` 허브가 `증강 도감 <small id="tab-aug-count">83종` 정적 마크업 대신 `#lol-data.augments.length`를 JS로 주입한다(`#kpi-augs` 83종·`#tab-augments` 버튼). 정적 `small` 단언을 `id="tab-augments"` 버튼 + `증강 <b id="kpi-augs">83</b>종` + `#lol-data.augments` 길이 83으로 교체.
- `Search104A::test_built_search_index_alias`: 코드 문제 아님 — 커밋된 `dist/`가 낡아 발생. `python3 scripts/build.py --clean` 직후 PASS(빌드 산출물은 원복).

## 4. `/lol/` 580KB 외부 분리 설계

→ `docs/222a-lol-split-design.md` (5줄 메모, `site/extra/lol/index.html` 미수정).

## 5. 범위 밖 메모 (사전부터 실패 · 이번 PR 미수정)

- `tests/064/test_freshness_064f.py`: 활성 쿠폰 수 기대 40건(12-25 기준) vs 실제 39건 — #384에서 `PJ2KEBRAYSRM`이 12-30 00:00 만료로 빠진 탓.
- `tests/072f/test_seo_freshness_072f.py`: 신선 빌드 dist 기준 1건 실패(`real apps.json no hub-updated warning at 2026-12-22` — 시간 고정).
- `tests/099a/test_099a_seo_data.py`: 2건 — `maplestory-boss-crystal-calculator` 파티 선택(1·2·4·6) / `lol-aram-augment-tier` `tab-aug-count">83종`(104a와 같은 206-C 마크업 스테일).
- `tests/154a` overlay 번들 2건: 커밋된 `overlay-app/api/generated/*.json`이 옛 `meta-deltas.json` 기준이라 빌더 재실행본과 바이트 차이(이번 PR에서 154a의 LoL 스냅샷 날짜 2줄만 갱신).
- `tests/214a` 2건: `nextjs-app/scripts/sync-search-data.mjs` 매니페스트 기대 불일치(범위 밖).

## 6. 검증 로그

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | exit 0 |
| `python3 scripts/check_build.py` | `오류 0 · 경고 0` (콘텐츠 페이지 123 · HTML 162) |
| `python3 tests/verify_images.py` (스크립트 경로는 `scripts/`가 아니라 `tests/`) | `허브 15종 · 오류 0 · 경고 0` |
| `python3 scripts/patch_pipeline_check.py --strict` | exit 0 (info 5건만) |
| `python3 scripts/coupon_audit.py --strict` | exit 0 (warn 다수 — 각주: 미검증 제보 코드) |
| `python3 tests/run_js_tests.py` | `모든 스크립트 동작 확인` |
| `pytest tests/149a_meta tests/148a tests/104a` | **80 passed, 1 skipped** (149a 52 · 148a 29 pass/1 skip · 104a 14 — 빌드 후 확인) |
| `pytest tests/154a` | 2 failed(overlay 사전 실패 2건만), 26 passed |
| `git status dist` | 0건 (`git checkout -- dist && git clean -fd dist` 원복) |
