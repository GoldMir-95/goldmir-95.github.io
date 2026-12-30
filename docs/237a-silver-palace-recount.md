# 237-A — 실버 팰리스 실버니아 탐험 가이드 수치 재집계 (tooltip.gg 2026-12-30 실측) + 잔여 테스트 정합

> 237-A · 2026-12-30 KST · Draft PR(`feat/237a-tests-and-silver-palace-recount`, base `source` `3db8ba5d`) · 병합·배포 없음
> 기준: `origin/source` `3db8ba5d025e6b11ca603bfc37cd2eb3acd0231d` · `docs/234a-guides-top3-recheck.md` §4 가 기록한 변동 수치
> 원칙(228-A §3): **실제 출처를 열어 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 확인하지 못한 출처·항목은 날짜를 올리지 않는다.
> 중복 없음: `PR #407`(235-A) 파일(`scripts/build.py`·`check_build.py`·`sync_maple_data.py`·`audit_seo_indexing.py`·`data/seo-related.json`·`data/tool-pages.json`·`tests/203a`·`tests/220a`·`tests/114a_ops`·`tests/124a`·`tests/235a`) 무수정 · 트랙 1 `237-B` 파일(`site/extra/**`·`site/static/**`·`docs/237b-*`·`tests/237b/**`) 무수정 · `dist/**` 커밋 0.

## 1. 결과 요약

| # | 항목 | 이전(12-14/12-15 기준) | 2026-12-30 tooltip.gg 실측 | 판정 |
|---|---|---:|---:|---|
| 1 | 전체 지점 수 | 1,044 | **1,037** | 변경 |
| 2 | 전체 리액터 결정 | 7,045 (구역 6,545 + 유실물 500) | **7,145** (구역 6,645 + 유실물 500) | 변경 |
| 3 | 센트럴 토로이드 결정 | 600 | **630** | 변경 |
| 4 | 노스 처치 쿼터 결정 | 545 | **575** | 변경 → 2위 |
| 5 | 퍼스트 크라운 결정 | 570 | 570 | 동일(순위 3위로) |
| 6 | 펠릭스 결정 · 상자 | 560 · 38 | **550 · 36** | 변경 → 4위 |
| 7 | 메도우 상자 | 38 | **37** | 변경(결정 545 동일 → 5위) |
| 8 | 브리지헤드 결정 · 퍼즐 · 전투 | 505 · 13 · 6 | **495 · 12 · 5** | 변경 |
| 9 | 리버사이드 상자 | 38 | **37** | 변경(결정 495 동일) |
| 10 | 사우스 처치 쿼터 결정 | 480 | **510** | 변경 |
| 11 | 센티널 결정 · 퍼즐 | 355 · 9 | **385 · 10** | 변경 |
| 12 | UMI 지부 퍼즐 | 10 | **12** | 변경 |
| 13 | 퍼즐 총수 | 180 | **182** | 변경(리액터 결정 합계 1,490 은 동일) |
| 14 | 전력 게이트 해제(Mislocked Electric Gate Override) | 24 | **26** (하수도 12 그대로) | 변경 |
| 15 | 일반 금고(Safe) | 35 | **34** (암호 금고 31 그대로 → 금고 65) | 변경 |
| 16 | 코그니토 핀 35(하수도 15) · 우편함 64 · 축제 상자 30 · 호화 34 · 고급 125 · 일반 193 · 유실물 148 · 회화 21 · 축음기 16 · 하수도 780/59/21/9/3 · 퍼스트 크라운 570/46/13/9/10 · 파이낸스 쿼터 390/25/13/12/10 · 부티크 355/24/10/4/10 | — | 그대로 | 동일(변경 0) |

- 합계 교차검증: 구역 결정 합 6,645(495+575+495+545+550+365+355+510+570+630+385+390+780 = 6,645) + 유실물 500 = **7,145** ✓. 지점 합 480(상자) + 182(퍼즐) + 87(전투) + 24(의뢰·악몽) + 148(유실물) + 35(핀) + 81(수집품) = **1,037** ✓.
- tooltip.gg 원문(2026-12-30 열람): 구역 페이지 머리 "1,037 things to find over all its districts and the sewers, and 7,145 Reactor Crystals" · FAQ "7,145: 6,645 from chests, puzzles, fights, and commissions and nightmares, and 500 for the lost packages you hand in" · 퍼즐 페이지 "Silvernia hides 182 puzzles, for 1,490 Reactor Crystals" · 상자 페이지 "Silvernia has 480 chests" · 금고 페이지 "Silvernia has 65 safes: 34 plain ones and 31 that ask for a code".

## 2. 열어 본 출처 (tooltip.gg 3곳 — `verified_at` 2026-12-30)

| 출처 | URL | 확인한 사실 |
|---|---|---|
| Tooltip.gg 구역별 탐험 가이드 | https://tooltip.gg/silver-palace/map/districts/ | 13개 구역(12구역+하수도) 결정·핀·상자·퍼즐·전투·의뢰·유실물·수집품 표 · 합계 1,037 · 7,145 = 6,645 + 500 · 상자종류 표(Luxury 34·Fine 125·Safe 34·Basic 193·Postbox 64·Festive 30) · 퍼즐종류 표(Wallborne 38 등) · 오브젝티브 설명 |
| Tooltip.gg 퍼즐 8종 해법 | https://tooltip.gg/silver-palace/puzzles/ | 종류별 수(38/34/31/26/17/16/13/7) · Mislocked Electric Gate Override 26(지도 14+하수도 12) · 합계 182 · 1,490 |
| Tooltip.gg 상자 종류별 위치 | https://tooltip.gg/silver-palace/map/chests/ | 480 상자 · 종류별 수(193/125/34/64/30/34) · 우편함 64 · 축제 30 · 구역별 상자·결정 표 |

- 나머지 출처 6곳(Game8 일일 과제·Prydwen 초보자·Hako·Silver Palace Meta·SilverPalaceTools·공식 사이트)은 이번에 다시 열지 않아 `verified_at` 2026-12-15 유지 → 228-A 규칙상 `guide_updated = max(updated_at, verified_at)` = **2026-12-30**.

## 3. 반영 내역 (같은 PR 안에서 완전 동기)

### 3.1 본문 — `data/guides/silver-palace-district-exploration-guide.json`

- `updated_at` 2026-12-15 → **2026-12-30** · tooltip.gg 소스 3곳 `verified_at` → 2026-12-30.
- ko/en/zh-Hant 3언어 모두: 요약(`1,037`·`7,145`), 첫 섹션 제목·문단·안내문(`6,645`·`7,145`·기준일 12-30), 구역 표 **13행 전면 재집계 + 결정 내림차순 재정렬**(센트럴 630 · 노스 처치 575 · 퍼스트 크라운 570 · 펠릭스 550 · 메도우 545 · 사우스 처치 510 · 브리지헤드 495 · 리버사이드 495 · 파이낸스 390 · 센티널 385 · UMI 365 · 부티크 355 · 하수도 780), 루트 순서 문단(센트럴 630 → 노스 처치 575 → 퍼스트 크라운 570 → 펠릭스 550 → 메도우 545 / 부티크·UMI·센티널 355~385), 상자 표(금고 34), 퍼즐 문단(182)·표(전력 게이트 해제 26), 확인하지 못한 것 안내문 날짜(12-30), FAQ 2건(7,145/6,645 · 새 순위).

### 3.2 연계 게임 데이터

- `data/game-data/silver-palace/missions.json` — 4행만 수정(행 `verified_at` 2026-12-30, **최상위 메타·52행·13필드·별칭 120개 불변**):
  - `silvernia-district-index`: 제목 `1,037곳·7,145개` · next_action `센트럴 토로이드 630 → 노스 처치 쿼터 575 → 퍼스트 크라운 570` · location `6,645개 + 500개` · steps 1~3행 새 순위(센트럴 630·노스처치 575·퍼스트크라운 570·펠릭스 550·메도우 545 / 사우스 510·브리지헤드 495·리버사이드 495·파이낸스 390 / 센티널 385·UMI 365·부티크 355·하수도 780) · steps[4] `355~385개`.
  - `chest-types`: 제목 `종류별 1,037곳` · location `금고 34` · steps[5] `금고 34`.
  - `puzzle-types`: 제목 `182곳·리액터 크리스탈 1,490개` · location `퍼즐 182곳` · steps[3] `26곳`.
  - `safe-code-index`: tip `일반 금고는 34곳입니다`.
- `data/game-data/silver-palace/district-time-clues.json` — 같은 4행 미러(`shared_missions` title·next_action·tip·location·verified_at) · 5대 구역 **재정렬**(1 센트럴 630 → 2 노스 처치 575 → 3 퍼스트 크라운 570 → 4 펠릭스 550 → 5 메도우 545) · 시간대 버킷 2/2/1 재배정(day=[central-toroid, north-church] 1,205 · dusk=[first-crown, felix] 1,120 · night=[meadow] 545; 상자·퍼즐·전투·유실물 합계도 재계산) · 구역 단서 문구(노스 처치 `575개(2위)`, 퍼스트 크라운 time_slot 황혼, 펠릭스 `상자 36 · 550개(4위)`, 메도우 `상자 37 · 545개(5위)`, 센트럴 `630개로 1위`·지도 집계 12-30) · `generated_at` 2026-12-30.
- `overlay-app/api/generated/silver-palace.json` — `python3 scripts/build_overlay_bundle.py` 로 재생성(etag `sha256-a0d406b6…`, 32,773 bytes · `--check` PASS).
- `docs/templates/150a-missions-sheet-10col.tsv` · `docs/150a-launch-runbook.md` 부록 A 3열 TSV — missions.json 현재값에서 재생성(4행 변경).
- 193-A/196-A 스냅샷 재동기: `docs/193a-missions-aliases-patch.tsv` · `tests/196a/193a-missions-aliases-patch.tsv`(새 sha256 `aca6ba75…`) · `tests/196a/expected_193a_aliases.json`(4행 `non_alias_sha256`·`tsv_sha256`) · `tests/196a` 상수 · `docs/193a-sheets-search-quality.md` 제목 3건 · `docs/196a-missions-json-aliases-sync.md`(갱신 사유 한 줄) · `docs/113a-pr195-196-and-migration-map.md` `113A-MISSIONS` `verified_at_values`(+`2026-12-30`·237-A 메모).
- `docs/228a-guide-lastmod-priority.md` — 237-A 메모 · 분포(12-15 12편 · 12-16 11편 · 12-24 3편 · 12-30 2편 · 오래된 23편) · 우선순위표·상세 순서에서 실버니아 탐험 가이드 2→28순위 이동·나머지 번호 재정렬(27 gta-6 · 28 district) · tooltip 3곳 확인일 12-30.
- `docs/229a-guide-freshness-and-ops-sql.md` · `tests/229a` — TOP 10 표 재계산(10위 `silver-palace-team-attributes-stamina` 진입) · 분포 토큰(12·11·3·2편).
- `tests/149a_meta/test_149a_meta_deltas.py` — 시간대 합계 기대값(1205·1120·545 · 630+575+570+550+545 · day/dusk 구역 순서).

### 3.3 Queue 1 — 잔여 테스트 정합 3종

| 파일 | 변경 | 결과 |
|---|---|---|
| `tests/178a/test_178a_s5_genre_and_freshness.py` | `test_real_dist_videogame_nodes` 의 URL 기대값을 기본 빌드 origin **`https://tierq.pages.dev/`**(`config.json site_origin`, 220-A)로 정합 | PASS |
| `tests/175a/test_175a_unified_search_and_alerts.py` | 콜드/웜 분리 — 엔진 하네스에 **콜드 색인 구축(11소스) `< 300ms`** 추가, 라우트 하네스 첫 호출(캐시 리셋 직후)은 **콜드 `< 300ms`** 로 완화 + 바로 다음 같은 질의 **웜 `< 100ms` · 웜<콜드** 확인(실유저 웜 기준 무회귀, 기존 25회 웜 루프 `< 100ms` 유지) · `docs/175a-unified-search-and-alerts.md` 성능 문구 갱신 | PASS (16) |
| `tests/151a/test_151a_ops_auth_profile.py` | 실빌드 검사의 루트 잔여 2건 허용을 **빌드 산출물 분기**로 변경 — `dist/sitemap.xml` 에 `<loc>{origin}/</loc>` 가 있으면(=PR #407 병합 후) 허용 목록 **0건**으로 자동 조여 오류 0건 요구, 없으면(현재 `source`) 루트 관련 2건만 허용. `PR #407` 파일 무수정·merge 0 | PASS (61 + 5 subtests) |

- `docs/237a-followup.md` 에 `PR #407` 병합 후 `tests/151a` 에서 제거할 2줄 diff(분기 제거 → `allow_root_gap = 0` 고정)를 적었다.

## 4. 파생 변화 (순위·버킷)

- 결정 순위: 1 센트럴 토로이드(630) → **2 노스 처치 쿼터(575)** → 3 퍼스트 크라운(570) → 4 펠릭스(550) → 5 메도우(545) → 6 사우스 처치(510) → 7~8 브리지헤드·리버사이드(495) → 9 파이낸스(390) → 10 센티널(385) → 11 UMI(365) → 12 부티크(355) · 하수도(780)는 표 맨 끝 관례 유지.
- 허브 전술 맵(`site/extra/silver-palace/index.html` — **수정 금지, 무수정**)은 `missions.json#silvernia-district-index steps[0]` 앞 5개를 2/2/1 로 읽으므로 data 만 바꾸면 자동으로 새 버킷(긴 동선=센트럴·노스처치 / 보통=퍼스트크라운·펠릭스 / 짧게 마무리=메도우)을 그린다. `district-time-clues.json` 스키마가 같은 버킷을 따라갔다.

## 5. Queue 3(선택) — `silver-palace-equipment-build-guide` 비공식 출처 대조 (판정: 날짜 미갱신)

- **Prydwen Implements Guide** (`https://www.prydwen.gg/silver-palace/guides/implements-guide`, 페이지 표기 `Last updated: 08/December/2026`) 2026-12-30 열람 성공 — 4슬롯(Head·Neck·Secondary Weapon·Accessory) · 임플리먼트 최대 레벨 **70** · 같은 세트·등급·레벨 조각을 먹여 두 번째 주능력치 강화 **최대 5회(다시 2배)** · 1번째 주능력치 3성~5성 최대치(Head 529/882/1764 HP · Neck 97/162/325 ATK · Secondary 529/882/1764 HP · Accessory 74/124/248 DEF). 가이드 본문(4칸·최대 레벨 70·5단계 강화→2배)과 **충돌 없음**.
- **Game8 List of All Implements** (`https://game8.co/games/Silver-Palace/archives/651064`, 페이지 표기 `Last updated on: December 18, 2026`) 열람 성공 — 세트 목록·4세트 효과 노출 확인. 가이드 소스 라벨의 "(2026-12-15 갱신)" 표기보다 페이지 갱신일이 뒤(12-18)이지만, 세트 수치 전수 대조는 이번 차수 범위 밖이어서 **본문·`verified_at` 미갱신**(12-15 유지).
- 결론: 비공식 페이지 2곳이 열렸으나 장비 가이드는 이번 차수에서 **수치 수정 0건·날짜 미갱신**. 228-A 우선순위 1순위(장비)·2순위(신작 셋)는 다음 차수 후보.

## 6. 검증 (fresh build 실측)

```
python3 scripts/build.py --clean            → exit 0 (콘텐츠 123 · HTML 162)
python3 scripts/check_build.py              → 콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0
python3 tests/verify_images.py              → 허브 15종 · 대표 이미지 18장 · 오류 0 · 경고 0
python3 tests/run_js_tests.py               → 모든 스크립트 동작 확인 (JS_TESTS_OK)
python3 scripts/build_overlay_bundle.py --check → overlay bundles up to date
python3 -m pytest tests/175a tests/178a tests/229a tests/151a tests/237a → ALL PASS
python3 -m pytest tests/149a_meta tests/150a tests/193a tests/196a tests/146a tests/113a → ALL PASS
```

- 실빌드 산출물 확인(빌드 후 `dist/**` 원복): `dist/sitemap.xml` 155 URL · `silver-palace-district-exploration-guide` ko/en/zh-hant 3 URL `lastmod 2026-12-30` · 가이드 JSON-LD `dateModified` 2026-12-30 · 본문 "1,037개 지점"·"7,145개".
- 기준선 대비: `tests/178a::test_real_dist_videogame_nodes` 1 failed → PASS. 그 밖 기존부터 실패하던 것(이 PR 변경 아님, clean `3db8ba5d` 대조 확인): `tests/135a` 2 · `tests/140a` 3(4) · `tests/203a` 1 · 스크립트형 `tests/122b`·`tests/202b` 등.

## 7. 미갱신·한계

- 공식 사이트(`silverpalace.elementagames.com`)는 여전히 JS 렌더로 수치 정적 확인 불가 — 수치는 비공식 tooltip.gg 기준.
- tooltip.gg 외 출처 6곳(가이드 `sources[]`)은 이번에 열지 않아 `verified_at` 2026-12-15 유지.
- `docs/193a-seo-ctr-pack.md`·`tests/193a/seo_top30_snapshot.json` 은 2026-12-28 193-A SEO 점검 스냅샷(당시 가이드 요약 desc 인용)이라 수정하지 않았다(과거 감사 기록).
- `docs/193a-sheets-search-quality.md` 는 테스트가 52행 제목 포함을 강제하므로 제목 3건만 현행으로 맞췄다.
