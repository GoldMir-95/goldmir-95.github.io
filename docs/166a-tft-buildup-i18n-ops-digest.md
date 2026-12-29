# 166-A — TFT 4~7렙 빌드업·초밥 우선순위 SSOT · 3언어 i18n 패리티 · 운영 헬스 다이제스트

기준 `source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` · 브랜치 `feat/166a-tft-buildup-i18n-ops-digest` · Draft PR 제출용(병합·운영 배포 없음).

## 0. 결과 요약

| 구분 | 경로 | 변경 |
|---|---|---|
| TFT 빌드업·초밥 우선순위 SSOT | `data/tft/meta.json` | PR #300 판본 기반 확장 — 덱 11종에 `buildup_levels` · `buildup_status` · `buildup_evidence` · `carousel_priority` · `carousel_status` · `carousel_basis` + 최상위 `buildup` 블록 + `audit.unverified` 3건 |
| 검증기 확장 | `scripts/validate_account_optimizer.py` | PR #303 판본(`--tft-check` + `--builds-check` 유지) 기반 — `validate_tft_buildup()` · `validate_overlay_sizes()` · `--tft-check` 통합 |
| 3언어 i18n 키 보강 | `data/i18n.json` | 743 → **822키**(+79, 전부 ko/en/zh-Hant 3언어) |
| i18n 패리티 감시기 | `scripts/audit_i18n_parity.py` | 신규 — `--check` · `--json` · `--prefix` · `--path` |
| 주간 운영 헬스 다이제스트 | `scripts/ops_health_digest.py` | 신규 — 마크다운 단일 요약 · `--json` · `--out` · `--as-of` · `--strict` |
| 회귀 테스트 | `tests/166a/` | 신규 3파일 · 34 tests |
| 문서 | `docs/166a-tft-buildup-i18n-ops-digest.md` | 이 문서 |

무수정: `site/**` · `data/apps.json` · `scripts/build.py` · `nextjs-app/**` · `overlay-app/ui/**` · `overlay-app/api/generated/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`.
`data/tft/meta.json` 의 기존 키(`updated_at` · `meta_checked` · `decks[].stats` · `aug_pivot` 등)는 그대로 두고 필드만 추가했습니다(오버레이 번들 해시·`sync_tft_meta.py --offline` 변동 0).

---

## 1. [P0] TFT 전 덱 4→5→6→7레벨 빌드업 & 초밥(회전 초밥) 재료 우선순위

### 1.1 출처 — OP.GG 조합 상세 `buildUp` 관측 보드 (추측 0)

- OP.GG TFT 조합 상세 페이지(`https://op.gg/ko/tft/meta-trends/comps/<slug>`)의 Next.js payload 에
  **레벨별 관측 보드 `buildUp[]`**(`level` · `play` · `win` · `lose` · `units[].champion`)와 `comp.units`(최종 보드)가 있습니다.
- 2026-12-27 KST 실측: 패치 **19.2b** · `region=global` · `tier=ALL` · `window=48`h · generation `set19-v54 / 20261227T054430Z`.
- 덱 ↔ 조합 매칭: 각 덱의 `stats_source.comp_id` 와 상세 페이지 `comp.id` 가 **11/11 일치**를 확인하고 그 조합의 `buildUp` 을 썼습니다
  (`buildup_evidence.opgg_comp_id == decks[].stats_source.comp_id` 를 검증기가 확인). 예: `morde` 덱은 이름과 달리 매칭된 OP.GG 조합이 `펜타킬 케일`(comp_id `20ae5d45…`, 최종 보드 8/9 일치)이라 그 조합을 사용.
- **레벨별 최다 플레이 보드 1개**를 그 레벨의 빌드업으로 채택(정렬: `play` 내림차순, 동률 없음).
- 유닛 ID 정규화: OP.GG `champions[].key` 는 Data Dragon tft-champion id 와 같은 체계(`DA_Ashe19`)이고,
  저장소 `data/tft/sources/ddragon_16.24.1.json` `tft_champions[].id`(93종)에 있는 ID 만 남겼습니다.
  - Data Dragon 에 없는 **특성 전용 기물 5건 제외**: `DA_OceanSong19_Maracas`(마라카스, ashe L6·L7) · `DA_Demonvision19_InfernalIdol`(지옥의 우상, draven L7) · `DA_OceanSong19_Rainstick`(레인스틱, vayne L7) → `buildup_evidence.dropped_units`.
  - **세라핀 변형 ID 2건 매핑**: `DA_SeraphineRisingStar19`(jax L6) · `DA_SeraphineSuperstar19`(jax L7) → 같은 챔피언 세라핀의 Data Dragon id `DA_Seraphine19_Indie` → `buildup_evidence.remapped_units`.
  - 제외·매핑 뒤 **모든 레벨 배열 길이 = 레벨 숫자(4·5·6·7명)** 가 됩니다.

### 1.2 덱별 필드 (추가만)

```json
"buildup_levels": { "4": ["DA_…", …], "5": […], "6": […], "7": […] },
"buildup_status": { "4": "verified", "5": "unverified", … },
"buildup_evidence": {
  "provider": "op.gg",
  "url": "https://op.gg/ko/tft/meta-trends/comps/<slug>",
  "opgg_comp_id": "…", "opgg_comp_name": "…",
  "levels": { "4": {"play": 927, "win": 314, "lose": 564}, … },
  "dropped_units": [{"level": "6", "key": "DA_…", "name": "마라카스"}],
  "remapped_units": [{"level": "6", "key": "DA_…", "name": "세라핀", "to": "DA_Seraphine19_Indie"}]
},
"carousel_priority": ["recurvebow", "tearofthegoddess", "chainvest", "sparringgloves"],
"carousel_status": "verified",
"carousel_basis": "hub-guide-itemOrder"
```

- **`buildup_status` 규칙** — `buildup.sample_threshold = 200`(NEXA 편집 표본 기준, OP.GG 공식 기준 아님):
  최다 보드 `play` ≥ 200 → `verified`, < 200 → `unverified`.
  - 전체 44레벨(11덱 × 4): **verified 33 · unverified 11**.
  - unverified 11레벨(모두 표본 200판 미만): kayle L5(191) · morde L5(56)·L6(71)·L7(98) · malzahar L4(187) · ahri L4(39)·L5(9)·L6(18)·L7(28) · vayne L6(135)·L7(113).
- **`carousel_priority`** — 초밥(회전 초밥)에서 집어야 할 **재료 아이콘 ID**(허브 `#tft-data components[].s`, 8종: `bfsword` `recurvebow` `needlesslylargerod` `tearofthegoddess` `chainvest` `negatroncloak` `giantsbelt` `sparringgloves`) 우선순위 배열.
  - `verified` 2덱 — 허브 덱 상세 `itemOrder` 문구에 재료 우선순위가 명시된 덱을 그대로 변환:
    - `ashe`: "재료 우선순위는 곡궁>눈물>조끼>장갑" → `recurvebow` `tearofthegoddess` `chainvest` `sparringgloves`
    - `draven`: "재료 우선순위는 대검>곡궁>장갑>눈물" → `bfsword` `recurvebow` `sparringgloves` `tearofthegoddess`
  - `unverified` 9덱 — 가이드 문구에 재료 우선순위가 없어 **최종 아이템의 재료 수요 개수 내림차순**(동률은 허브 재료 순서)으로 결정론적 유도한 편집 순서(`carousel_basis = deck-item-demand`). 승률·확률 아님.
- 최상위 `buildup` 블록: `schema_version` · `note` · `source`(provider/patch/region/tier/window/generation/fetched_at/unit_id_catalog/component_id_catalog) · `sample_threshold`(+기준 근거) · `status_vocabulary` · `carousel_basis` · `counts`.
- `audit.unverified` 에 3건 추가: ① 표본 200판 미만 레벨 `unverified` ② 재료 우선순위 9덱 편집 유도 ③ 특성 전용 기물 제외·세라핀 변형 매핑.

### 1.3 `--tft-check` 확장 (`scripts/validate_account_optimizer.py`)

`--tft-check` 가 163-A `validate_tft_pivot`(증강·증강 태그·aug_pivot)에 이어 166-A `validate_tft_buildup` · `validate_overlay_sizes` 를 함께 실행합니다.

- `buildup_levels`: 키 정확히 `4·5·6·7` · 레벨별 정확히 N명 · 중복 0 · 유닛 ID ∈ `ddragon_<ddragon_version>.json` `tft_champions[].id`.
- `buildup_status`: `verified|unverified` 만, `buildup_evidence.levels[lv].play` 와 `sample_threshold` 로 계산한 기대값과 일치.
- `buildup_evidence`: provider `op.gg` · url · `opgg_comp_id == decks[].stats_source.comp_id` · remapped `to` ∈ Data Dragon ID.
- `carousel_priority`: 비어 있지 않고 중복 0 · ≤ 8 · 허브 `components[].s` 만.
  - 허브 `itemOrder` 에 "재료 우선순위는 …" 문구가 있는 덱은 `basis=hub-guide-itemOrder` · `status=verified` · 배열이 문구 순서와 **정확히 일치**해야 합니다.
  - `basis=deck-item-demand` 는 `status=unverified` · 배열이 최종 아이템 재료 수요 순서와 일치해야 합니다.
- `buildup.counts` 가 실측 집계와 일치 · `audit.unverified` 기록 존재.
- **오버레이 3종 50KB 미만**: `build_overlay_bundle.build_outputs()` 로 현재 SSOT 에서 결정론적으로 다시 조립한 비압축·gzip 크기와 저장된 `overlay-app/api/generated/{tft,lol,silver-palace}.json` 실측 크기가 모두 51,200 B 미만인지 확인(파일 쓰기 없음).
- `--builds-check`(165-A) · `--tft-fit`(163-A) · `--check` 경로는 그대로 유지. `--tft-check` 는 `account-optimizer.json` 없이 단독 동작합니다.

실행 결과:

```
[validate_tft_pivot] OK · 오류 0건 — 덱 11 · 증강 20 · 재료 8 · 실버 등급 not_in_catalog · 빌드업 레벨 44(verified 33 · unverified 11) · 초밥 우선순위 11(verified 2 · unverified 9) · 오버레이 3종 < 50KB (tft 36,007 B, lol 37,687 B, silver-palace 31,536 B)
```

---

## 2. [P0] 3언어 i18n 키 100% 패리티 감시기

### 2.1 `data/i18n.json` 보강 (743 → 822키, +79 · 전부 ko/en/zh-Hant)

| 영역 | 접두사 | 키 수 | 예 |
|---|---|---:|---|
| LoL 듀오 시너지 (162-A `duo-synergy.json`) | `lol.duo.*` | 20 | `lol.duo.title` · `lol.duo.delta` `{delta}` · `lol.duo.win_rate` · `lol.duo.pair.bot_duo` · `lol.duo.tier.1` … |
| LoL 포지션별 카운터 (165-A `matchup-counters.json`) | `lol.counter.*` | 11 | `lol.counter.hard` · `lol.counter.easy` · `lol.counter.vs_win_rate` `{rate}` · `lol.counter.patch` `{patch}` `{tier}` … |
| 실버 최적 파티 (163-A `account-optimizer.json`) | `silver.optimizer.*` | 11 | `silver.optimizer.vitality` `{cap}` · `silver.optimizer.party` `{rank}` · `silver.optimizer.stage.early|mid|end` … |
| 실버 20인 육성 빌드 (165-A `character-builds.json`) | `silver.build.*` | 9 | `silver.build.relics` · `silver.build.main_stats` · `silver.build.f2p_weapon` · `silver.build.skill_priority` … |
| 패치 3줄 요약 (164-A `patch-digest.json`) | `patch.digest.*` | 11 | `patch.digest.title` · `patch.digest.buff|nerf|adjust` · `patch.digest.counts` `{buff}` `{nerf}` `{adjust}` … |
| TFT 증강·재료 복합 피벗 (163-A `aug_pivot`) | `tft.pivot.*` | 8 | `tft.pivot.title` · `tft.pivot.fit` `{score}` · `tft.pivot.editorial` · `tft.pivot.silver_note` … |
| TFT 빌드업·초밥 우선순위 (166-A) | `tft.buildup.*` | 9 | `tft.buildup.title` · `tft.buildup.level` `{level}` · `tft.buildup.carousel` · `tft.buildup.verified` `{n}` … |

- 기존 743키·순서는 그대로 두고 끝에 추가, `updated_at` 만 `2026-12-27T09:45:00Z` 로 갱신.
- `site/**` 는 수정 범위 밖이라 소비 UI 배선은 하지 않았습니다(키 계약만 SSOT 에 준비).

### 2.2 `scripts/audit_i18n_parity.py`

```
python3 scripts/audit_i18n_parity.py                 # 요약 출력 (문제 있으면 exit 1)
python3 scripts/audit_i18n_parity.py --check         # 게이트 — 문제 0건일 때만 exit 0
python3 scripts/audit_i18n_parity.py --json          # 기계가 읽는 JSON 리포트
python3 scripts/audit_i18n_parity.py --prefix tft.   # 접두사 필터
python3 scripts/audit_i18n_parity.py --path FILE     # 다른 파일 검사
```

- 검출 4종: `missing`(언어별 키 누락) · `empty`(빈 문자열·공백만·문자열 아님) · `placeholder_mismatch`(`{name}` 집합 불일치 — 기준 `default_language=en`) · `unknown_language`(`languages` 밖 언어 키).
- JSON: `ok` · `total_keys` · `expected_cells/present_cells` · `problems_total` · `counts` · `problems[]` · `examples` · `by_prefix` · `key_digest`.
- 실행 결과: `OK · 키 822 · 언어 ko/en/zh-Hant · 셀 2466/2466 · 누락 0 · 빈 문자열 0 · 플레이스홀더 불일치 0 · 알 수 없는 언어 0` (exit 0).

---

## 3. [P1] 실서비스 주간 운영 헬스 다이제스트 — `scripts/ops_health_digest.py`

```
python3 scripts/ops_health_digest.py                    # 마크다운 단일 요약을 stdout
python3 scripts/ops_health_digest.py --as-of 2026-12-27
python3 scripts/ops_health_digest.py --json --out digest.json
python3 scripts/ops_health_digest.py --strict           # 종합 OK 가 아니면 exit 1
```

| 점검 | 기준 | 현재 값 (as-of 2026-12-27) |
|---|---|---|
| 1. 3대 주력 허브 데이터 신선도 | 경과 > **14일** → WARN(stale), 기준일 미래·누락 → FAIL | TFT `data/tft/meta.json` `meta_checked` 2026-12-26(1일) · LoL `site/extra/lol/index.html#lol-data` `dataChecked.checked_at` 2026-12-26(1일) · 실버 팰리스 `data/game-data/silver-palace/meta.json` `checked_at` 2026-12-15(12일) → 3/3 OK |
| 2. 외부 링크 감사 | 산출물 존재 시 요약, 없으면 N/A | `reports/134a-core-hub-link-audit.json`(2026-12-26T16:21+09:00) — 472 URL · OK 457 · 깨진 링크 0 · 서버 오류 0 → OK (없으면 `data/tft/sources/link_audit_*.json` 대체) |
| 3. 오버레이 3종 용량 | 비압축·gzip·저장 번들 모두 **< 51,200 B(50KB)** | tft 36,007 B(gzip 9,342) · lol 37,687 B(gzip 8,233) · silver-palace 31,536 B(gzip 10,556) → OK. 저장 번들 실측 33,889 / 33,318 / 31,380 B |
| 4. i18n 패리티 | `audit_i18n_parity.audit_i18n()` 과 동일 규칙 | 키 822 · 셀 2466/2466 · 문제 0건 → OK |

- 종합 상태: FAIL > WARN > OK. 종합 ✅ OK.
- 로컬 저장소 파일만 읽음(네트워크 없음). 테스트는 `--as-of` 로 기준일을 고정해 14일 경계(14일 OK · 15일 WARN)를 검증합니다.

---

## 4. 검증 결과

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | 통과 (`모든 스크립트 동작 확인`) |
| `python3 scripts/audit_i18n_parity.py --check` | OK · 키 822 · 누락 0 · 빈 문자열 0 · 플레이스홀더 불일치 0 (rc 0) |
| `python3 scripts/validate_account_optimizer.py --tft-check` | OK · 오류 0건 (빌드업 44=33+11 · 초밥 11=2+9 · 오버레이 3종 < 50KB) (rc 0) |
| `python3 scripts/build_overlay_bundle.py --out-dir <tmp>` | tft 36,007 / lol 37,687 / silver-palace 31,536 B 모두 < 50KB |
| `pytest tests/166a/` | **34 passed** |
| `python3 -m pytest tests/119c` | 3 passed (build.py i18n 리터럴 키 게이트 유지) |
| `python3 scripts/sync_tft_meta.py --offline --json` | ok · stats_changes 0 |
| 결합 호환(별도 임시 트리: source + PR #300 + PR #303 + 166-A) | `pytest tests/163a tests/165a tests/166a` **141 passed** (163a 22 · 165a 85 · 166a 34) · `--builds-check` OK(캐릭터 20명) · `--tft-check` OK |

## 5. 미확인·주의

1. **표본 200판 기준은 NEXA 편집 기준**입니다(OP.GG 공식 기준 아님) — `buildup.sample_threshold_basis` 에 명시. `unverified` 11레벨은 관측 보드가 있어도 표본이 작아(최소 9판) 확정하지 않았습니다.
2. **초밥 재료 우선순위 9덱**은 가이드 문구에 우선순위가 없어 최종 아이템 재료 수요로 유도한 편집 순서(`unverified`)입니다. ashe·draven 만 허브 `itemOrder` 문구 근거(`verified`).
3. OP.GG `buildUp` 의 `win + lose` 합은 `play` 와 같지 않을 수 있습니다(무승부·제외 판) — 검증기는 범위만 봅니다.
4. 특성 전용 기물(마라카스·레인스틱·지옥의 우상)은 Data Dragon `tft_champions` 에 없어 빌드업에서 제외했고, 세라핀 변형 ID 2건은 세라핀(`DA_Seraphine19_Indie`)으로 매핑했습니다.
5. **기존 `source` 부터 있던 드리프트(166-A 非원인)**: `python3 scripts/build_overlay_bundle.py --check` 는 깨끗한 `origin/source`(`d6fb7c82`)에서도 실패합니다 — 저장된 `overlay-app/api/generated/*.json`(33,889 / 33,318 / 31,380 B)이 현재 SSOT 재계산(36,007 / 37,687 / 31,536 B)과 다릅니다(PR #274 요약 데이터 반영 전 생성본으로 보임). `overlay-app/api/generated/**` 는 166-A 허용 영역 밖이라 재생성하지 않았고, 166-A `--tft-check` 는 **재계산 크기 + 저장 번들 크기 모두 50KB 미만**을 검증합니다.
6. **`tests/113a` 스냅샷**: 깨끗한 `source` 에서도 3건 실패(localStorage 키 90≠87 · fetch 2개 · MIGRATION diff)가 이미 있습니다. 166-A 의 i18n +79키로 `i18n_strings` 스냅샷(743→822)이 하나 더 달라집니다 — `tests/113a/*` · `docs/113a-*` 는 166-A 허용 영역 밖이라 수정하지 않았습니다(153-A 선례처럼 스냅샷 갱신 필요). CI(`deploy-pages.yml`)는 `build.py` · `check_build.py` · `run_js_tests.py` 만 돌려 영향 없습니다.
7. `site/**` 미수정 — 새 i18n 키·`buildup_*`/`carousel_priority` 필드의 화면 소비는 후속 UI 작업 몫입니다.
