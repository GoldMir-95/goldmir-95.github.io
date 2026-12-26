# 133-A — TFT 시너지(특성) 공식 아이콘·짧은 라벨 SSOT 및 데이터 신뢰도 마감

- 작업: Issue #32 · NEXA AI 작업 지시 보드 133차(14:52 KST) 피클 담당 `133-A`
- 기준: `source` `930bd9cfea372f5a0b985f8c64add3ac06e0a17f` (2026-12-26 14:36 KST 통합 배포본 · CI `51903820400` success)
- 브랜치: `feat/133a-tft-trait-icons-and-data-audit`
- 범위: `data/tft/meta.json` · `data/tft/sources/ddragon_16.24.1.json` · `data/tft/sources/link_audit_2026-12-26.json` · `scripts/sync_tft_meta.py` · `data/tft/README.md` · `docs/133a-tft-trait-ssot.md` · `tests/133a/test_133a_tft_traits_and_data.py`
- **무수정**: `site/extra/tft/index.html`(UI 레이아웃·CSS·HTML 전면 교체는 133-B/뮤즈 담당) · `CHANGELOG.md` · `HANDOFF.md` · `dist/**`
- 원칙: **Draft PR 까지만. 병합·운영 배포 없음.**

---

## 0. 결과 요약

| # | 항목 | 판정 | 근거 |
|---|---|---|---|
| 1 | TFT 시너지 아이콘·짧은 라벨 SSOT | **구축 완료** | Data Dragon `16.24.1` `ko_KR/tft-trait.json`(50종) 실조회 → 덱 11종 + 허브 `#tft-data` 가 쓰는 시너지 **21종 전부 1:1 매핑**(누락 0). `data/tft/meta.json` 에 `traits_meta`(전역 21종) + 덱별 `traits_meta[]` 추가, `sync_tft_meta.py` 가 수집·정규화·검증 |
| 2 | 전수 HTTP 200 실측 | **120/120 OK** | `--audit-links --write`: 유닛 55 + 아이템 44 + **시너지 21 = 120 URL · 200 OK 120 · 깨짐 0** (시너지 매핑 불일치 0, 미매핑 0) |
| 3 | 데이터 신뢰도 마감 | **유지·문서화** | `qiyana` 만 `low`·`provisional: true` — 덱 `traits_meta` 전 항목 `provisional: true`(신뢰도 high 10덱은 false). `augment_patch: 19.1` 유지 + `augment_patch_note`·`audit.unverified` 일관성 확인 |
| 4 | 3대 허브 최신성 (930bd9cf 기준) | **변동 없음** | LoL `dataChecked.date` 2026-12-15(11일 경과 ≤ 14일) · D-7 쿠폰 `PJ2KEBRAYSRM` D-3 / `10M1NTRNR` D-5 · 실버 `ㅅㄱㅅㅎ` 3건 매칭 · `dist/` 185파일 추적 유지(`.gitignore` 전환 미실행) — 127-A 이후 변동 없음 |
| 5 | 자동 회귀 테스트 | **추가** | `tests/133a/test_133a_tft_traits_and_data.py` 15 passed |

---

## 1. 시너지 아이콘 SSOT — Data Dragon `tft-trait.json`

- 원천: `https://ddragon.leagueoflegends.com/cdn/16.24.1/data/ko_KR/tft-trait.json` (HTTP 200 · 항목 50종 · 이름 중복 0)
- 아이콘: `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-trait/<image.full>` — 21종 전부 실측 HTTP 200
- `meta.ddragon.tft_trait_base` 추가. `data/tft/sources/ddragon_16.24.1.json` 에 `tft_traits`(이름 → `{id, name, icon}` 50종) · `tft_trait_duplicates: {}` 추가
- 매칭 규칙: 덱 `traits[]` 의 한국어 시너지 이름 = `tft-trait.json` 의 `name` 과 정확 일치.
  Data Dragon 에 없는 시너지는 **`icon_url: null` + `icon_source: "none"` + 텍스트 라벨 폴백** (가짜 URL 금지). 이번 스냅샷 미매핑 **0건**.

### 1.1 매핑 표 (21종 · 모두 200 OK)

| 시너지 | Data Dragon id | 아이콘 파일 | HTTP | 사용 덱 |
|---|---|---|---|---:|
| 전쟁기계 | `DA_Juggernaut19` | `DA_Juggernaut19.png` | 200 | ashe, qiyana, draven, malzahar, vayne |
| 비치 팝 | `DA_OceanSong19` | `DA_OceanSong19.png` | 200 | ashe, vayne |
| 안무가 | `DA_Choreographer19` | `DA_Choreographer19.png` | 200 | ashe, viego, ahri |
| 신속타격대 | `DA_Swiftstriker19` | `DA_Swiftstriker19.png` | 200 | ashe, kayle, morde |
| 비전 마법사 | `DA_Arcanist19` | `DA_Arcanist19.png` | 200 | ashe, kayle |
| 클래식 | `DA_Virtuosos19` | `DA_Virtuosos19.png` | 200 | jhin |
| 앙코르 | `DA_Encore19` | `DA_Encore19.png` | 200 | jhin |
| 재즈 | `DA_Jazz19` | `DA_Jazz19.png` | 200 | jhin, kayle |
| 경호대 | `DA_Bodyguard19` | `DA_Bodyguard19.png` | 200 | jhin, qiyana, jax, ahri |
| 프론트맨 | `DA_Frontman19` | `DA_Frontman19.png` | 200 | jhin, draven |
| 락 | `DA_DemonVision19` | `DA_DemonVision19.png` | 200 | kayle, morde, draven, vayne |
| 펜타킬 | `DA_Pentakill19` | `DA_Pentakill19.png` | 200 | kayle, morde, vayne |
| True Damage | `DA_TrueDamage19` | `DA_TrueDamage19.png` | 200 | qiyana |
| 무법자 | `DA_Renegade19` | `DA_Renegade19.png` | 200 | qiyana |
| 일류 비트 | `DA_Illbeats19` | `DA_Illbeats19.png` | 200 | qiyana, draven |
| 재주꾼 | `DA_Trickshot19` | `DA_Trickshot19.png` | 200 | draven, vayne |
| EDM | `DA_EDM19` | `DA_EDM19.png` | 200 | jax |
| HEARTSTEEL | `DA_Heartsteel19` | `DA_Heartsteel19.png` | 200 | jax, viego, malzahar, ahri |
| 학살자 | `DA_Mosher19` | `DA_Mosher19.png` | 200 | viego, ahri |
| 신동 | `DA_Prodigy19` | `DA_Prodigy19.png` | 200 | malzahar |
| 매니저 | `DA_Manager19` | `DA_Manager19.png` | 200 | ahri |

> Data Dragon `tft-trait.json` 에는 50종이 있고, 그중 29종(8비트·K/DA·R&B·신스웨이브·이모코어·작곡가 등 단일 유닛 전용/미사용)은 현재 11덱 어디에도 쓰이지 않는다.
> `meta.traits_meta` 는 **덱·허브가 실제로 쓰는 21종**만 담는다(미사용 29종은 과적·혼동 방지 위해 제외).

---

## 2. `data/tft/meta.json` 스키마 추가 (133-A)

### 2.1 전역 `traits_meta` (이름 → 공식 id·아이콘·사용 덱)

```json
"traits_meta": {
  "전쟁기계": {
    "name": "전쟁기계",
    "id": "DA_Juggernaut19",
    "icon": "DA_Juggernaut19.png",
    "icon_url": "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-trait/DA_Juggernaut19.png",
    "icon_source": "ddragon-tft-trait",
    "decks": ["ashe", "qiyana", "draven", "malzahar", "vayne"]
  }
}
```

- 키 순서 = 덱 첫 등장 순. `decks[]` = 그 시너지를 쓰는 덱 id(덱 `traits` 와 상호 검증).
- 필터 셀렉트(`renderTraits`)의 특성 목록·개수·아이콘은 이 표 하나로 커버한다.

### 2.2 덱별 `traits_meta[]` (덱 `traits[]` 와 같은 순서·같은 길이)

```json
"traits": ["전쟁기계", "비치 팝", "안무가", "신속타격대", "비전 마법사"],
"traits_meta": [
  {
    "name": "전쟁기계",
    "id": "DA_Juggernaut19",
    "icon": "DA_Juggernaut19.png",
    "icon_url": "https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-trait/DA_Juggernaut19.png",
    "icon_source": "ddragon-tft-trait",
    "count": 4,
    "count_source": "opgg-comp",
    "short_label": "4전쟁기계",
    "provisional": false
  }
]
```

| 필드 | 의미 | 값 규칙 |
|---|---|---|
| `name` | 시너지 한국어 이름 | 덱 `traits[i]` 와 동일 |
| `id` / `icon` | Data Dragon 공식 특성 id·아이콘 파일 | 매핑 실패 시 `null` |
| `icon_url` | 공식 아이콘 URL | `ddragon.tft_trait_base + icon`. 매핑 실패 시 `null` |
| `icon_source` | 근거 | `ddragon-tft-trait` 또는 `none` |
| `count` | 그 덱에서의 시너지 개수 | 매칭된 OP.GG 조합 특성 표기(`4 전쟁기계`)에서만. 표기 없으면 `null` |
| `count_source` | 개수 근거 | `opgg-comp` 또는 `none` |
| `short_label` | 1글자 배지 대체 라벨 | `count` 있으면 `f"{count}{name}"`(예: `4전쟁기계`, `3비치 팝`), `count=null` 이면 `name` 그대로 |
| `provisional` | 잠정 여부 | 덱 신뢰도 `low`(`qiyana`)면 전 항목 `true`, 그 외 `false` |

- 덱 `traits[]`(문자열 배열)는 **그대로 유지** — 허브 `#tft-data`·기존 UI 가 `d.traits.indexOf(...)` 로 쓰고 있고, 126-A 회귀 테스트도 그 모양을 전제한다.
- OP.GG 조합에 표기가 없어 개수를 모르는 로컬 특성 **2건**: `qiyana` → `일류 비트`(count `null`), `viego` → `안무가`(count `null`). 아이콘은 공식 아이콘이 있으므로 그대로 쓰고, 라벨만 이름 폴백. `audit.unverified` 에 기록.
- `meta.audit.traits = {source, total: 21, icon_urls: 21, unmatched: [], count_source}` 추가.
- `meta.audit.icon_urls` 에 `trait_icons{total, ok, broken, unmatched}`·`trait_icon_mismatch` 추가, `synergy_icons` 문구를 `21/21개 200 OK — Data Dragon tft-trait 아이콘 전수 실측` 로 갱신.

### 2.3 덱별 짧은 라벨 미리보기

| 덱 | 시너지 짧은 라벨 |
|---|---|
| `ashe` 전쟁기계 애쉬 리롤 | 4전쟁기계, 4비치 팝, 2안무가, 2신속타격대, 2비전 마법사 |
| `jhin` 클래식 진 | 4클래식, 2앙코르, 3재즈, 2경호대, 2프론트맨 |
| `kayle` 케일 패스트 8 | 3락, 3신속타격대, 3펜타킬, 3재즈, 2비전 마법사 |
| `qiyana` True Damage 키아나 리롤 | 3True Damage, 3무법자, 일류 비트, 2전쟁기계, 2경호대 |
| `morde` 펜타킬 모데카이저 패스트 8 | 8펜타킬, 3락, 2신속타격대 |
| `draven` 일류 비트 드레이븐 리롤 | 3일류 비트, 3재주꾼, 3락, 2전쟁기계, 2프론트맨 |
| `jax` 잭스 슬로우 롤 | 6경호대, 2EDM, 1HEARTSTEEL |
| `viego` 학살자 비에고 리롤 | 6학살자, 안무가, 2HEARTSTEEL |
| `malzahar` 신동 말자하 | 5신동, 2전쟁기계, 1HEARTSTEEL |
| `ahri` 아리 패스트 8 | 3HEARTSTEEL, 3안무가, 2경호대, 2학살자, 2매니저 |
| `vayne` 베인 패스트 8 | 4전쟁기계, 3펜타킬, 3락, 3비치 팝, 3재주꾼 |

---

## 3. `scripts/sync_tft_meta.py` 확장 (133-A)

- `fetch_ddragon()` 가 `tft-trait.json` 도 수집 → `normalize_ddragon()` 이 `tft_traits`(이름 → `{id, name, icon}`) 로 캐시에 보관.
- 신규 함수: `trait_icon_url()` · `trait_counts_from_comp()` · `build_traits_meta()` · `build_trait_catalog()`.
- `build_snapshot()` 이 덱별 `traits_meta[]` 와 전역 `traits_meta` 를 생성. 매칭 조합이 없는 덱(`confidence none`)은 count 전부 `null`.
- `validate(--check)` 가 시너지 SSOT 를 검증한다:
  - 전역 `traits_meta` 키 집합 == 덱 `traits` 합집합, `decks[]` == 실제 사용 덱
  - 덱 `traits_meta` 이름·순서 == `traits`, 필수 키 9종 존재
  - `short_label` 2글자 이상·시너지 이름 포함·`count` 있으면 `f"{count}{name}"`/없으면 이름
  - `count` == 매칭된 OP.GG 조합 표기, `count_source` 일관, `provisional` == (confidence == low)
  - `icon_url` == Data Dragon tft-trait 공식 URL, 미매핑은 `null` + `none`
- `--audit-links` 가 `meta.traits_meta` 의 시너지 아이콘 21종을 검사 대상에 포함(120 URL).
- 실행 결과(오프라인 재현): `--offline --write` → `stats_changes: []`, `problems: []`, `validation_errors: []`.

---

## 4. 133-B(뮤즈) 연동 명세 — UI는 건드리지 않음

현재 허브 `site/extra/tft/index.html` 의 시너지 표시는 3곳 모두 **텍스트/1글자 배지**이고 아이콘 URL 이 없다:

| 위치 | 현재 | 133-B 에서 바꿀 것 |
|---|---|---|
| 덱 행 `.dk-syn` (`d.traits.slice(0,4).map(t => t.charAt(0))`) | 1글자 원형 배지 4개 + `+N` | `d.traits_meta[]` 의 `icon_url` + `short_label`(또는 아이콘 + `count` 숫자). 아이콘 없으면(`icon_url: null`) `short_label` 텍스트 |
| 덱 펼침 `.tchips` / 덱 상세 모달 (`d.traits.map(t => '<i>'+t+'</i>')`) | 시너지 이름만 | `d.traits_meta` 순회: `<img src=icon_url width=18 alt="">` + `short_label`(또는 `count` + `name`). `provisional: true` 면 툴팁/배지에 "잠정" |
| 특성 필터 `renderTraits()` (`#trait-select`) | `d.traits` 문자열 나열 | 전역 `traits_meta[name]` 의 `icon_url`·`decks.length` 사용(옵션 텍스트는 기존 이름 유지 가능) |
| 덱 비교 `sharedTraits` | 이름 나열 | 그대로 가능(짧은 라벨로 바꾸려면 양쪽 덱 `traits_meta` 에서 name 매칭) |

- 데이터 연결: 허브가 읽는 것은 `#tft-data` 인라인 JSON 이므로, 133-B 가 `traits_meta`(전역)와 덱별 `traits_meta[]` 를 `#tft-data` 로 옮겨 싣거나 JS 에서 `data/tft/meta.json` 의 같은 키를 그대로 쓰면 된다(필드명 동일). `scripts/sync_tft_meta.py --update-hub` 는 현재 `traits_meta` 를 허브에 주입하지 않는다(허브 UI 무수정 원칙). 주입이 필요해지면 `apply_to_hub()` 에 2줄 추가로 가능.
- **주의(테스트)**: `tests/126a/test_126a_tft_meta_and_images.py::test_no_synergy_icon_urls_are_broken_by_design` 이 현재 `"img/tft-trait/" not in hub_html` 을 단언한다(126-A 시점의 "시너지 아이콘 없음" 스냅샷). 133-B 가 허브에 시너지 아이콘을 넣는 순간 이 단언을 **"시너지 아이콘은 전부 200 OK 목록에 있다"** 로 갱신해야 한다 — 133-A 는 이 테스트를 건드리지 않았다(허브 무수정이므로 현재 green).
- 접근성: 시너지 아이콘은 장식(`alt="" aria-hidden="true"`), 라벨 텍스트(`short_label`)가 접근 가능한 이름을 가진다.

---

## 5. 데이터 신뢰도 마감

- **`qiyana` (True Damage 키아나 리롤) — 유일한 `low`·`provisional: true`**
  - OP.GG `무법자 키아나 리롤` 과 로스터 4/8 · jaccard 0.364 · 나머지 10덱은 `high`·`provisional: false`.
  - `stats_source.match.provisional: true` 유지 + 133-A 에서 덱 `traits_meta[*].provisional` 도 전부 `true` 로 채워 133-B 가 배지·툴팁에 바로 쓸 수 있다.
  - `일류 비트` 는 매칭 조합(`무법자 키아나 리롤`)에 없어 `count: null`·`short_label: "일류 비트"`.
- **`augment_patch`**: `19.1` 유지(패치 `19.2` 와 분리). `augment_patch_note` 에 "19.1 등급을 19.2 라고 표기하지 않는다" 사유 존재, `audit.unverified` 에 `augment_patch: 19.1 유지…` 존재 — 테스트로 고정.
- 시너지 개수 `count` 는 매칭된 OP.GG 조합의 표기에서만 가져온다(지어내지 않음). 조합에 없는 로컬 특성 2건은 `count: null` + 이름 폴백.

---

## 6. 3대 주력 허브 최신성 — `930bd9cf` 기준 (127-A 이후 변동 없음)

127-A(`docs/127a-integration-sequence-and-data-audit.md`)가 이미 실측한 항목을 **다시 쓰지 않고**, 통합 배포본 `930bd9cf` 에서 값 변동만 확인했다. 결과: **4개 모두 변동 없음**.

| 항목 | 930bd9cf 실제 값 | 판정 |
|---|---|---|
| LoL `#lol-data.dataChecked.date` | **2026-12-15** (패치 26.24 · ddragon 16.24.1). `data/patch-pipeline.json` lol.checked_at 2026-12-15 · next_patch 27.1 = 2027-01-07 · `apps.json` lol.updated 2026-12-15. 오늘(12-26) 기준 **11일 경과 ≤ stale_after_days 14** | 변동 없음(수정 없음) |
| D-7 만료 임박 쿠폰 (`coupon_audit.py --as-of "2026-12-26 15:10"`) | `PJ2KEBRAYSRM` **D-3**(만료 12-29 · R5) · `10M1NTRNR` **D-5**(만료 12-31 · R6 · 미검증 R8 유지) · 캘린더 `g-code2` D-4 · `g-quest` D-5 · `k-code` D-5 · `k-gc` D-2 · errors 0 | 변동 없음 |
| 실버 팰리스 초성·별칭 검색 | 힌트 `<kbd>ㅅㄱㅅㅎ</kbd>` 유지 · `ㅅㄱㅅㅎ` → 3건(`boss-savage-enforcer`, `boss-thought-experiment-10`, `thought-experiment-basics`), 오타 `ㅅㄱㅌ` 0건 — `pytest tests/127a` 97 passed | 변동 없음 |
| `dist/` 추적 해제 | `git ls-files dist` **185파일 추적 중**, `.gitignore` 17행 "배포 결과물 dist/ 는 커밋합니다" 그대로 — **전환 미실행** | 변동 없음 |

---

## 7. 검증

```
python3 -m pytest tests/133a/ tests/126a/ tests/127a/ -q     # 15 + 19 + 78 = 112 passed
python3 scripts/sync_tft_meta.py --check                      # OK — 오류 0건
python3 scripts/sync_tft_meta.py --offline --json             # ok true · stats_changes [] · problems [] · validation_errors []
python3 scripts/sync_tft_meta.py --audit-links --write        # 120 URL · 200 OK 120 · 깨짐 0 · 시너지 21/21 · 매핑 불일치 0
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
```

- 실패·미확인: 없음. Data Dragon `tft-trait.json` 50종은 16.24.1 고정 버전 실조회 값이며, 세트 19 전용 시너지도 모두 포함돼 미매핑 0건.
- 미실행(범위 밖): 허브 UI 렌더(133-B), 병합·운영 배포.
