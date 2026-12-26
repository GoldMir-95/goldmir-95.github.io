# 154-A — PR #274 빌드 복사 파이프라인 · LoL 증바람 기준선 스냅샷 · 오버레이 50KB 유지

> 기준 `source`: **`7fa6f398cd7eceee0bdc5ee1da67885fb737236d`** (12-26 15:50 KST 통합 배포본)
> 작업 브랜치: **`feat/154a-meta-data-build-copy-and-overlay-cap`** (전용 워크트리 `/workspace/work/154a-wt`)
> 병렬 참조: **PR #274** `feat/149a-meta-deltas-and-reference-data` (`6e15607`, Draft · 미병합) · **PR #264** `feat/146a-overlay-light-api` (`768c152`, Draft · 미병합)
> 범위: `scripts/build.py`(PR #274 복사·검증 추가) · `scripts/build_overlay_bundle.py`(#264 빌더 확장) · `data/meta-snapshots/lol-2026-12-26.json` · `overlay-app/api/generated/{tft,lol,silver-palace}.json` · `tests/154a/` · 이 문서
> 금지 준수: `source` 병합·`gh pr close`·운영 배포 없음 · `dist/**` 미커밋(빌드 후 원복) · `CHANGELOG.md`·`HANDOFF.md`·`site/**` 무수정 · `data/i18n.json`·`tests/113a`·`tests/122a`·`tests/149a`·`nextjs-app/**`·`scripts/verify_full_release_gate.py`·`docs/155a-*` 무수정

## 0. 요약 (5줄)

1. **PR #274 복사 파이프라인** — `scripts/build.py` 에 `PR274_META_DATA_FILES`(6종)와 `copy_pr274_meta_data()` 를 추가하고 `main()` 의 `build_search_index()` 뒤에서 호출합니다. 파일이 없으면(PR #274 병합 전) `[build] 안내: PR #274 데이터 대기 — <경로>` 6줄만 남기고 정상 완료, 있으면 UTF-8 JSON 파싱(객체/배열) 검증 후 `dist/<같은 경로>` 로 바이트 그대로 복사, 손상 JSON 이면 `die()`(exit 1)로 실패합니다.
2. **LoL 증바람 기준선 스냅샷** — `data/meta-snapshots/lol-2026-12-26.json` 은 현재 `source` 의 `site/extra/lol/index.html#lol-data` 24챔프에서 `id·name·role·tier·tier_score·best_augment·best_augment_score` 만 그대로 옮긴 `baseline-snapshot` 입니다(추측 수치 0, 평균 등수 없음). `as_of` 는 데이터 기준일 `2026-12-15` 라 현재 26.24 데이터로는 `compute_meta_deltas.py` 가 같은 `as_of` 스냅샷을 건너뛰어 LoL 은 계속 `new`·`baseline_required` 이고, 패치 27.1 처럼 `dataChecked.date` 가 바뀌면 이 스냅샷이 직전 기준이 되어 순위·티어 ▲/▼ 가 자동 계산됩니다(27.1 시뮬레이션: LoL ▲4 ▼7 = 13 · 패치 변경 `26.24 → 27.1` 감지).
3. **오버레이 번들 `< 50KB` 유지** — PR #264 의 `scripts/build_overlay_bundle.py` 를 기반으로 TFT `data.meta_deltas` · LoL `data.meta_deltas` · LoL `data.honey_champs` 요약을 추가했습니다. PR #274 파일이 없는 **source 단독**: tft 33,889 B · lol 33,318 B · silver-palace 31,380 B(전부 gzip 도 < 50KB, 안내 폴백). **PR #274 실데이터 결합 실측**: tft **36,007 B**(gzip 9,342) · lol **37,687 B**(gzip 8,233) · silver-palace **31,380 B**(gzip 10,533) — 최대 73.6% 로 한도 51,200 B 미만 유지.
4. **신규 테스트 `tests/154a/`** — 복사 파이프라인(부재/존재/혼합/손상 JSON/비객체 JSON), LoL 기준선 스키마·24챔프 허브 실존 대조·27.1 델타 가능성, 오버레이 3번들 `< 50KB`(폴백·#274 결합·실파일 존재 시·손상 JSON·CLI) 검증.
5. **검증** — `build.py --clean` rc 0(안내 6줄 · 파일 264개) · `check_build.py` 오류 0 · 경고 0 · `run_js_tests.py` rc 0 · `pytest tests/154a/` 전부 통과. PR #274 6종을 임시로 넣은 병합 후 시뮬레이션에서도 복사 6/6 · 파일 270개 · `check_build.py` 오류 0 · 경고 0.

---

## 1. `scripts/build.py` — PR #274 산출물 정적 빌드 복사·검증

### 1.1 추가한 것

- `PR274_META_DATA_FILES` — 복사 대상 6종(저장소 루트 기준 상대 경로):
  1. `data/generated/meta-deltas.json`
  2. `data/lol/daily-honey-champs.json`
  3. `data/lol/synergy-counter-meta.json`
  4. `data/game-data/silver-palace/district-time-clues.json`
  5. `data/game-data/silver-palace/growth-roadmap-1-30.json`
  6. `data/games/arc-raiders/loadout-compare-v2.json`
- `copy_pr274_meta_data(root=ROOT, dist=DIST, files=PR274_META_DATA_FILES) -> {"copied": [...], "waiting": [...]}` — `build_id()` 아래(다른 병렬 PR #276 이 건드리지 않는 위치)에 두었습니다.
- `main()` 의 `site.build_search_index()` 다음 줄에서 `copy_pr274_meta_data()` 호출 — `--clean` 으로 `dist/` 를 비운 뒤 마지막에 복사하므로 다른 빌드 산출물과 충돌하지 않습니다.

### 1.2 동작 규칙

| 상태 | 동작 | 출력/종료 |
| --- | --- | --- |
| 파일 없음(PR #274 병합 전) | 건너뛰고 `waiting` 에 기록 | `[build] 안내: PR #274 데이터 대기 — <경로>` · rc 0 |
| 파일 있음·유효 JSON 객체/배열 | `dist/<같은 경로>` 로 바이트 그대로 복사 | `[build] 안내: PR #274 데이터 복사 — N/6종 → dist/data/` · rc 0 |
| JSON 문법 손상 | `die()` — 해당 파일은 복사하지 않음 | stderr `[build] 오류: PR #274 데이터 JSON 검증 실패 — <경로>: …` · exit 1 |
| 최상위가 객체/배열이 아님 | `die()` | stderr `… 최상위가 객체/배열이 아닙니다` · exit 1 |

- 파일별로 처리하므로 일부만 존재해도 그 파일만 복사하고 나머지는 대기 안내를 남깁니다(병합 직후 부분 적용 상태에서도 안전).
- `dist/` 경로는 원본과 같은 `dist/data/...` 이며, 파일이 있을 때만 생성됩니다(없을 때는 `dist/data/` 자체를 만들지 않음).

### 1.3 검증 실측

| 시나리오 | 명령 | 결과 |
| --- | --- | --- |
| source 단독(#274 없음) | `python3 scripts/build.py --clean` | rc 0 · 대기 안내 6줄 · 파일 264개 · `check_build.py` 오류 0 · 경고 0(콘텐츠 123 · HTML 162) |
| #274 6종 임시 배치(병합 후 시뮬레이션) | `python3 scripts/build.py --clean` → `check_build.py` | rc 0 · 복사 6/6 → `dist/data/...` · 파일 270개 · `check_build.py` 오류 0 · 경고 0 |

---

## 2. LoL 증바람 기준선 스냅샷 — `data/meta-snapshots/lol-2026-12-26.json`

### 2.1 무엇을 옮겼나 (허브 실측만)

- 출처: `site/extra/lol/index.html` 의 `<script id="lol-data">` (기준 커밋 `7fa6f398`), `dataChecked = {date: 2026-12-15, patch: 26.24}`, `version = 16.24.1`.
- `champs[24]` — 허브와 같은 순서·같은 필드만:
  `id`, `name`, `role`, `tier`, `tier_score`(`S+=3 · S=2 · A=1`), `best_augment`(= `bestAug`), `best_augment_score`(= `augScores[bestAug]`).
- 넣지 않은 것: `avg_place`(증바람 원본에 평균 등수 통계가 없음) · 실경기 승률·표본 · `derived_rank`(엔진이 매번 계산).
- 머리말: `schema_version 1.0` · `game lol` · `kind baseline-snapshot` · `as_of 2026-12-15` · `snapshot_date 2026-12-26` · `patch 26.24` · `ddragon_version 16.24.1` · `source site/extra/lol/index.html#lol-data` · `provenance{kind: extracted-from-hub, source_commit, fields, note, verified_at: 2026-12-26}`.

### 2.2 왜 `as_of` 가 `2026-12-15` 인가

- PR #274 `scripts/compute_meta_deltas.py` 의 `find_previous("lol", current_as_of)` 는 `data/meta-snapshots/lol-*.json` 중 **`snap["as_of"] == current_as_of` 인 스냅샷을 건너뜁니다**(현재 데이터와 같은 시점을 "직전"으로 쓰지 않기 위한 규칙).
- 현재 LoL 데이터 `as_of` 는 `dataChecked.date = 2026-12-15` 이므로, 기준선 스냅샷의 `as_of` 를 같은 값으로 두면 **오늘(26.24)은 비교 대상에서 건너뛰어** LoL 24명이 계속 `trend:"new"` · `baseline_required:true` 를 유지합니다(PR #274 의 현재 결과와 동일).
- 패치 **27.1** 처럼 `dataChecked.date` 가 바뀐 새 데이터가 들어오면 `as_of` 가 달라져 이 스냅샷이 자동으로 직전 기준이 됩니다.

### 2.3 엔진 호환 검증 (PR #274 `compute_meta_deltas.py` 그대로 실행)

| 시나리오 | 결과 |
| --- | --- |
| 현재 26.24 + 기준선 스냅샷 | TFT 동일(▲3 ▼6 = 2 · changed 11) · **LoL 24명 전부 `new` · `baseline_required: true` · `previous_available: false`** · `hotfix_detected: false` |
| 27.1 시뮬레이션(`date 2027-01-08` · `patch 27.1` · Brand S+→S · DrMundo A→S · Ashe 대표 증강 변경) | `previous_source: data/meta-snapshots/lol-2026-12-26.json` · `patch_changes: [{game: lol, field: patch, before: 26.24, after: 27.1}]` · `hotfix_detected: true` · **LoL ▲4 ▼7 = 13** (Brand 1→5위 · S+→S ▼, DrMundo 24→18위 · A→S ▲) |

- 스냅샷 스키마 필드(엔진이 읽는 것): `game`, `as_of`, `patch`, `ddragon_version`, `champs[].{id, tier, tier_score, best_augment, best_augment_score}` 와 `champs[]` 원본 순서.
- **병합 시 참고(1건)**: PR #274 의 `tests/149a_meta/test_149a_meta_deltas.py` 는 `baseline_status.lol.snapshot_files == []` 를 기대합니다. 154-A 기준선 스냅샷이 들어오면 이 목록만 `["data/meta-snapshots/lol-2026-12-26.json"]` 로 바뀌고 `previous_available: false` · `baseline_required: true` · 24명 `new` 는 그대로입니다 — `tests/149a` 는 이 작업 범위에서 수정하지 않았으므로, 두 PR 병합 시 해당 1줄(목록 단언)만 기준선 추가에 맞춰 조정하면 됩니다. `data/generated/meta-deltas.json` 의 LoL 의미(전부 `new`)는 변하지 않습니다.

---

## 3. 오버레이 번들 `< 50KB` — `scripts/build_overlay_bundle.py` (#264 확장)

### 3.1 #264 와의 관계

- `source` 에는 `scripts/build_overlay_bundle.py` 가 아직 없습니다(PR #264 Draft · 미병합). 이 브랜치는 **PR #264의 빌더를 그대로 기반으로** 154-A 요약을 덧붙인 버전을 둡니다 — 봉투(`schema_version·game_slug·patch_version·updated_at·ttl_sec·etag·checksum·data`), 정규 JSON 직렬화, ETag/checksum 규칙, `--out-dir`·`--check`·`--json`·`--max-bytes` 계약, 51,200 B 가드 모두 #264 와 동일합니다.
- #264 의 `nextjs-app/**`·`overlay-app/api/patch-feed-spec.json`·`docs/146a-*`·`tests/146a` 는 이 브랜치에 넣지 않았습니다(153-A 무수정 원칙).
- **병합 참고**: #264 와 이 브랜치는 같은 신규 경로 `scripts/build_overlay_bundle.py` · `overlay-app/api/generated/{tft,lol,silver-palace}.json` 를 각자 추가합니다(add/add). #264 가 먼저 병합되면 이 브랜치의 같은 4개 파일을 이 버전으로 대체하면 되고(상위 호환: 데이터 키가 추가될 뿐 기존 계약·키는 그대로), 그대로 다시 `python3 scripts/build_overlay_bundle.py` 를 돌리면 번들이 재생성됩니다.
- #264 의 `tests/146a` 는 `data` 의 기존 키(덱·재료·아이템·증강·챔피언·임무·로스터 등)만 검사하므로 `meta_deltas`·`honey_champs` 추가 키와 충돌하지 않습니다.

### 3.2 추가한 요약 데이터 (PR #274 산출물이 있을 때만)

| 게임 | 번들 `data` 키 | 원본 | 담는 필드 |
| --- | --- | --- | --- |
| `tft` | `meta_deltas` | `data/generated/meta-deltas.json` | `as_of`·`previous_as_of`·`baseline_required`·`hotfix_detected`·`meta_shift_detected`·`trend_counts` · `banner{show,kind,headline,subline,changed_count,up,down,new}` · `items[11]{id,tier,rank,delta_place,delta_rank,trend,summary}` |
| `lol` | `meta_deltas` | 〃 | `patch`·`as_of`·`previous_as_of`·`baseline_required`·`trend_counts` · `items[24]{id,tier,derived_rank,tier_before,delta_rank,delta_tier,trend}` |
| `lol` | `honey_champs` | `data/lol/daily-honey-champs.json` | `patch`·`data_checked`·`basis_date`·`editorial`·`status` · `today[5]`·`alternates[5]{rank,id,name,role,tier,best_augment,best_augment_score,score}` |
| `silver-palace` | (없음) | — | 이번 지시 범위(meta-deltas·daily-honey-champs 요약)에 해당 산출물 없음 → 데이터 변화 0 |

- 파일이 없으면(PR #274 병합 전) 해당 키에 `{"available": false, "reason": "PR #274 데이터 대기 — <경로> 없음"}` 폴백을 넣어 **source 단독에서도 정상 빌드**됩니다.
- 파일이 있는데 JSON 이 손상됐거나 스키마가 어긋나면 `BundleBuildError` 로 실패합니다(조용히 숨기지 않음).
- 결정론 유지: 빌드 시각·랜덤 값 없음 → 같은 입력이면 바이트 동일. `--check` 로 드리프트를 잡습니다.

### 3.3 실측 크기 (51,200 B = 50KB 미만 계약)

**A. source 단독 — 커밋된 번들(폴백 포함)**

| 게임 | raw bytes | 한도 대비 | gzip bytes | PR #274 요약 |
| --- | ---: | ---: | ---: | --- |
| `tft` | 33,889 | 66.2% | 8,748 | `meta_deltas.available = false` |
| `lol` | 33,318 | 65.1% | 7,721 | `meta_deltas`·`honey_champs` `available = false` |
| `silver-palace` | 31,380 | 61.3% | 10,533 | — |

**B. PR #274 실데이터 결합 시뮬레이션 — `origin/pr274` 의 실제 `meta-deltas.json`(42,169 B)·`daily-honey-champs.json`(13,656 B) 결합**

| 게임 | raw bytes | 한도 대비 | gzip bytes | 추가된 요약 크기 | ETag |
| --- | ---: | ---: | ---: | ---: | --- |
| `tft` | **36,007** | **70.3%** | 9,342 | `meta_deltas` 1,946 B | `"sha256-566b424212d11b47f610883c5c73f2f827630c360024eb44312b51c115b37f23"` |
| `lol` | **37,687** | **73.6%** | 8,233 | `meta_deltas` 2,938 B + `honey_champs` 1,420 B | `"sha256-f4600fc8441efeb0b0c5b1bd4309b3a5a0d55d376ffb66286324e0550ce6ed7e"` |
| `silver-palace` | **31,380** | **61.3%** | 10,533 | — (변화 0) | `"sha256-55a3f0abf7074fe16aee6c54a75b4eba784e374003a180992c807c03670631c5"` |

- 세 게임 모두 비압축·gzip 모두 51,200 B 미만이며, 최대값은 LoL 37,687 B 로 한도의 73.6%(여유 13,513 B)입니다.
- #264 단독 대비 증가: TFT +2,231 B(33,776 → 36,007) · LoL +4,597 B(33,090 → 37,687) · gzip 은 TFT +668 B · LoL +625 B.
- 이 실측치는 `origin/pr274` 파일을 임시 루트(`/workspace/work/154a-sim`)에 복사해 `build_outputs(root)` 로 잰 값입니다. 저장소에 #274 파일이 실제로 들어오면 `pytest tests/154a/` 의 `test_real_pr274_files_when_present_stay_under_50kb` 가 같은 검사를 자동 수행합니다(현재 브랜치에서는 픽스처 결합 테스트로 동일 조건 검증).

### 3.4 CLI 요약 변화

- `python3 scripts/build_overlay_bundle.py --json` 의 `games[].pr274_summaries` 에 `{"meta_deltas": true|false, "honey_champs": true|false}` 가 추가됩니다(게임 `data` 에 있는 키만 · silver-palace 는 `{}`). 기존 키(`slug·raw_bytes·gzip_bytes·etag·checksum·patch_version·updated_at·under_limit`)는 그대로입니다.

---

## 4. 신규 테스트 — `tests/154a/test_154a_meta_pipeline.py`

| 클래스 | 검증 |
| --- | --- |
| `TestBuildCopyPipeline` | 6종 목록 일치 · 부재 시 대기 안내 6줄+rc 0(무오류) · 존재 시 JSON 검증 후 바이트 동일 복사 · 혼합(일부만 존재) · 손상 JSON exit 1+미복사 · 비객체 JSON exit 1 · `main()` 이 `build_search_index()` 뒤에 호출하는지 |
| `TestLolBaselineSnapshot` | 머리말(`game·kind·as_of·patch·ddragon_version·source·provenance`) · 24챔프 허브 필드 단위 대조(순서·tier_score·best_augment·score 포함) · `avg_place` 미조작 · 허브에서 재추출 시 동일 · `as_of == dataChecked.date` 라 현재는 건너뛰고 27.1 에는 기준이 됨 · 27.1 시뮬레이션에서 순위·티어 ▲/▼ 계산 가능 |
| `TestOverlayBundles` | 커밋 번들 3종 raw·gzip `< 51,200` · 빌더 재실행과 바이트 동일 · #274 부재 폴백 · #274 픽스처 결합 후에도 3종 `< 51,200` 및 요약 내용(`items` 11/24, `today` 5) · silver-palace 결합 전후 바이트 동일 · 저장소에 #274 실파일이 있으면 그 파일로 재검증 · 손상 #274 JSON → `BundleBuildError` · CLI `--json` `under_limit` |
| `TestDocs` | 이 문서 존재·핵심 계약 문구 |

실행: `python3 -m pytest tests/154a/ -q` (네트워크 없음 · quickjs 불필요 · 표준 라이브러리만).

---

## 5. 변경·신규 파일 목록

| 구분 | 경로 | 내용 |
| --- | --- | --- |
| 수정 | `scripts/build.py` | `PR274_META_DATA_FILES`·`copy_pr274_meta_data()` 추가, `main()` 호출, docstring 출력 항목 |
| 신규 | `scripts/build_overlay_bundle.py` | PR #264 빌더 + 154-A `meta_deltas`·`honey_champs` 요약·폴백·`pr274_summaries` |
| 신규 | `data/meta-snapshots/lol-2026-12-26.json` | LoL 증바람 24챔프 기준선 스냅샷(6,231 B) |
| 신규 | `overlay-app/api/generated/tft.json` · `lol.json` · `silver-palace.json` | source 단독 폴백 포함 번들 3종 |
| 신규 | `tests/154a/test_154a_meta_pipeline.py` | pytest |
| 신규 | `docs/154a-meta-build-pipeline-and-overlay-cap.md` | 이 문서 |

- 열린 PR 과의 파일 겹침: `scripts/build.py` 는 PR #276(147-A, `@@ warn()` 아래·`main()` 대규모 출력부)과 같은 파일이지만 이 작업은 `build_id()` 아래와 `main()` 의 `build_search_index()` 바로 뒤에만 추가해 문맥이 겹치지 않습니다. `scripts/build_overlay_bundle.py`·`overlay-app/api/generated/*.json` 은 PR #264 와 add/add(위 3.1 병합 참고). 그 외 병렬 PR(#271·#275·#273 등)과 겹치는 경로 없음.

## 6. 검증 명령과 결과

```bash
python3 scripts/build.py --clean            # rc 0 · PR #274 대기 안내 6줄 · 파일 264개 (완료 후 dist/** 원복)
python3 scripts/check_build.py              # 오류 0 · 경고 0 (콘텐츠 123 · HTML 162)
python3 tests/run_js_tests.py               # rc 0
python3 -m pytest tests/154a/ -q            # 전부 통과
python3 scripts/build_overlay_bundle.py --check   # 커밋 번들 == 최신 빌드
```

- `dist/**` 는 커밋하지 않고 빌드 전 `source` 상태로 원복했습니다.
- PR #274 6종을 임시 배치한 병합 후 시뮬레이션에서도 `build.py --clean` rc 0(복사 6/6 · 파일 270개) · `check_build.py` 오류 0 · 경고 0 을 확인했습니다.

## 7. 남은 일 / 인계

- PR #274 병합 후: `python3 scripts/build_overlay_bundle.py` 재실행으로 번들에 `meta_deltas`·`honey_champs` 가 실제로 채워진다(3.3 B 표가 새 기준선 — 재측정 필요).
- PR #274 병합 후: `tests/149a_meta` 의 `snapshot_files == []` 1줄을 기준선 스냅샷 목록으로 조정(2.3 병합 참고). `compute_meta_deltas.py` 코드 수정은 불필요.
- PR #264 병합 순서에 따라 `scripts/build_overlay_bundle.py` 와 번들 3종은 이 버전으로 대체·재생성(3.1).
- 패치 27.1 데이터가 갱신되면 `compute_meta_deltas.py --write` 가 LoL ▲/▼ 를 자동 산출하고, 이 기준선 스냅샷은 직전 기준으로 쓰인다. 27.1 스냅샷을 새로 남길 때는 `data/meta-snapshots/lol-<날짜>.json` 으로 추가한다.
- 병합·운영 배포는 별도 승인 전까지 하지 않는다(Draft PR 만).
