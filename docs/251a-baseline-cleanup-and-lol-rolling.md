# 251-A — 잔여 기준선 스냅샷·테스트 청산 · LoL 메타 일별 스냅샷 롤링 기반 · `10M1NTRNR` 만료 패치 드라이런

> 251-A · 2026-12-31 KST · 기준 `origin/source` `d6e347c34f0a937dd0889f78bd28b4b0cfcb1461` (PR #426 병합 완료)
> 작업 브랜치 `feat/251a-baseline-cleanup-and-lol-rolling` · 워크트리 `work/tierq-251a-wt`
> 원칙: 추측·가짜 수치 0건 · `site/extra/lol/index.html`·`nexa-shared-data.js`·`tierq-250b-*`·`docs/250c-*`·`.github/workflows/**`·`dist/**` 무수정.

## 1. 결과 요약

| 큐 | 결과 |
|---|---|
| Queue 1-1 `docs/100a` + `tests/100a` | `100A-DATA` 스냅샷 `Stiletto.range` `null → 51.8` 실갱신(허브 `site/extra/arc-raiders/index.html#arc-data` 실값) · 250-A 임시 드리프트 예외(`SNAPSHOT_RANGE_DRIFT`) 제거 → **453 passed · 0 failed** |
| Queue 1-2 `tests/087c` | 가이드 카드 **25 → 28** · 그룹 4 → **7**(실버·무한대·메이플·LoL·원신·GTA 6·비교) · 필터 칩 5 → **8** · `.guide-stats` 링크 6 → **9**(게임 허브 6+도구 3) · 모노그램 14 → **0**(104-B 제거)/fallback 14 · 도구 카드 7 → **6** 현행화 → 정적 **81 passed · 0 failed** · Playwright e2e **67 passed · 0 failed** |
| Queue 1-3 `tests/113a` | 네트워크 fetch **14콜/8파일 → 15콜/8파일** (246-B `597140ae` 가 `tierq-211b-tft.js` fetch 1→2) → **141 passed · 0 failed · 0 skipped** |
| Queue 2 LoL 일별 롤링 | `data/meta-snapshots/lol-2026-12-31.json` 적재(24챔프 · 실데이터) · `compute_meta_deltas.py` 정합 → `meta-deltas.json` `lol.delta_baseline_date: null → "2026-12-26"` · LoL 24/24 `trend="same"`(같은 26.24 데이터 · 변동 0) · 내일(2027-01-01)부터 12-31 스냅샷이 기준 · `tests/251a/` **13 passed** |
| Queue 3 `10M1NTRNR` 드라이런 | `git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` → **rc 0** (충돌 0) · `site/static/js/nexa-shared-data.js` sha256 `eb063335…4b` **불변**(미수정) |
| ripple | `tests/149a_meta` 새 LoL 기준선 상태로 정합(**52 passed**) · `tests/247a` `lol.delta_baseline_date` 단언 1줄 현행화 · `data/lol/synergy-counter-meta.json` `patch_badge` 24명(meta-deltas 미러) 정합 |

## 2. Queue 1 — 잔여 기준선 스냅샷·테스트 청산

### 2.1 `docs/100a-next-seo-data.md` · `tests/100a/test_100a_seo_data.py`

- `docs/100a` `100A-DATA:arc-raiders-weapon-loadout-tier` `weapon_table[].Stiletto.range` 를 `null → 51.8` 로 갱신 — 허브 `#arc-data`의 `Stiletto` `range: 51.8` 실값과 일치(123-A 최소 수정이 먼저 올린 값).
- `tests/100a` 의 250-A 임시 예외(`SNAPSHOT_RANGE_DRIFT = {"Stiletto": 51.8}` + null 허용 분기)를 제거하고 `row["range"] == w.get("range")` 완전 일치로 되돌림. 드리프트 명시 대신 `Stiletto range 문서·허브 51.8 일치(드리프트 예외 제거)` 단언.
- 결과: **453 passed · 0 failed**.

### 2.2 `tests/087c/` (정적 + Playwright e2e)

현행 빌드 산출물(`dist/`)·`scripts/build.py` 실측에 맞춰 현행화:

| 단언 | 이전(087-C 작성 시) | 현행 실측 |
|---|---:|---:|
| 가이드 index 카드 | 25 | **28** (`site.guides` 28) |
| 게임별 그룹 | 4 (실버·무한대·GTA 6·비교) | **7** (+메이플스토리·리그 오브 레전드·원신) |
| 필터 칩 | 5 | **8** (전체 + 7그룹) |
| 그룹 헤딩 편수 | 18·5·1 | **18·5·1·1·1·1·1** |
| `.guide-stats` 링크 | 6 (게임 3+도구 3) | **9** (게임 허브 6+도구 3) |
| 홈 대체 커버 | 모노그램 14 | **모노그램 0**(104-B 삭제)·빈 `.nh-cover-fallback` 14 |
| 홈 도구 카드 | 7 | **6** (`hub_tools_teaser` "정확히 6개") |

- `guide_card` 기본 회귀 검사는 HTML 엔티티(`&#x27;`)를 `html.unescape` 후 길이 측정(원문 107자 ≤ 110자 · 표시 문자열 기준).
- e2e `도구 설명 잘림 0` 은 현행 CSS(≤760px 2줄 클램프, 206-C 이후 `nexa-home-dark.css` 후행 규칙) 기준으로 **클램프 규칙 밖 의도치 않은 잘림 0** 을 검사.
- 결과: 정적 **81 passed · 0 failed** · e2e(Playwright 390/1280 × 라이트/다크) **67 passed · 0 failed**.

### 2.3 `tests/113a/test_113a_migration_map.py`

- 실측 `site/static/js/*.js` `fetch(` = **15콜/8파일** (chrome 1 · lol-solo 5 · nexa-132b 1 · nexa-170-171b 1 · nexa-175-176b 2 · search 1 · tierq-211b-tft 2 · tool-pages 2).
- 14→15 차이는 246-B(`597140ae`) `/tft/` 실시간 메타 하이드레이션으로 `tierq-211b-tft.js` 에 fetch 1개 추가. 검색 색인(`search.js`)·홈 배너(`nexa-132b.js`) same-origin 유지 단언은 그대로.
- 결과: **141 passed · 0 failed · 0 skipped** (빌드 후 dist 실측 포함).

## 3. Queue 2 — LoL 메타 일별 스냅샷 롤링 기반

### 3.1 새 스냅샷 `data/meta-snapshots/lol-2026-12-31.json`

- 출처: `site/extra/lol/index.html#lol-data` 현재 값(수정 0 — 읽기만). 데이터 기준일 `dataChecked.date = 2026-12-26` · 패치 `26.24` · ddragon `16.24.1`.
- 헤더: `kind "daily-snapshot"` · `snapshot_date "2026-12-31"`(기록한 날) · `as_of "2026-12-26"`(데이터 기준일) · `provenance.kind "auto-daily-snapshot"`.
- `champs` 24명 = 허브 `#lol-data` 24명 그대로(`id·name·role·tier·tier_score·best_augment·best_augment_score`, 원본 순서). 12-26 기준선 스냅샷과 값 완전 일치(같은 26.24 데이터). `avg_place` 등 원본에 없는 통계 0건.

### 3.2 `scripts/compute_meta_deltas.py` 정합

1. `snapshot_date()` — `snapshot_date`(기록한 날) → `as_of` → 파일명 순으로 읽는다. LoL 일별 스냅샷은 `snapshot_date 2026-12-31` 과 `as_of 2026-12-26` 이 달라 이 순서가 필요(TFT 기존 스냅샷 결과 불변).
2. `find_previous()` — 기준 날짜 = `max(가장 늦은 스냅샷 날짜, 현재 데이터 as_of 날짜)`(파일 내용만으로 결정 — 실행 시각 의존 0 · `--check` 결정적). 그 **이전 날짜 스냅샷 중 가장 최신**이 기준.
3. 같은 `as_of` 라는 이유로 스냅샷을 건너뛰던 분기 제거 — LoL 은 데이터 기준일(2026-12-26)이 오늘보다 이전인 날이 흔하며, 그 기록은 정직한 직전 기준이다(값이 같으면 delta 0 · `same`).
4. `--write` 실행 시 **오늘자 LoL 일별 스냅샷 `data/meta-snapshots/lol-YYYY-MM-DD.json` 을 먼저 저장** → 그 직전 날짜 스냅샷을 기준으로 델타 계산(247-A TFT 롤링과 같은 순서 · 같은 날 재실행이면 덮어쓰기).

### 3.3 결과 (`data/generated/meta-deltas.json`)

| 항목 | 이전 | 251-A |
|---|---|---|
| `baseline_status.lol.delta_baseline_date` | `null` | **`"2026-12-26"`** |
| `baseline_status.lol.previous_source` | `null` | `data/meta-snapshots/lol-2026-12-26.json` |
| `baseline_status.lol.baseline_required` | `true` | **`false`** |
| `baseline_status.lol.snapshot_files` | 1개 | `lol-2026-12-26.json` · `lol-2026-12-31.json` |
| `games.lol.trend_counts` | `new 24` | **`same 24`** (delta_rank 0 · delta_tier 0 · changed 0) |
| `banner.subline` | "LoL 증바람은 직전 스냅샷 없음(baseline_required)" | 문구 제거 |

- TFT 기준선은 그대로 `2026-12-26` (`tft-2026-12-26T1320.json`) · `changed_items` 11건 TFT만.
- 내일 시뮬레이션: 2027-01-01 실행 → 12-31 스냅샷이 기준(`lol`·`tft` 모두). 새 데이터(예: 2027-01-02 · Brand S+→S)가 들어오면 기준 대비 `delta_tier -1`·`delta_rank`·`trend "down"`·`changed_items` 자동 산출(단위 시험으로 확인).
- ripple: `data/lol/synergy-counter-meta.json` 의 `champions[].patch_badge` 24명(`trend "same"`·`delta_rank 0`·`baseline_required false`)과 `summary.all_champions_baseline_required false`·`note` 를 새 meta-deltas 값에 정합.

### 3.4 `tests/251a/test_251a_lol_rolling.py` (신규)

`main()` + `if __name__ == "__main__":` 래핑 · pytest 병행 가능. 13개 시험:
일별 스냅샷 헤더 · 허브 완전 일치 · 추측 필드 0 · 12-26 스냅샷과 값 일치 · 엔진 재현성 · meta-deltas 기준선 단언 · 24명 `same`/delta 0 · CLI `--check` · TFT 기준선 불변 · `snapshot_date` 우선 · 오늘/내일 `find_previous` · 내일 새 데이터 델타 자동 산출 · `--write` 오늘자 스냅샷 저장.

## 4. Queue 3 — `10M1NTRNR` 만료 패치 최종 드라이런

- `git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` → **rc 0** (대상 1파일 `site/static/js/nexa-shared-data.js`, 1 insertion/1 deletion).
- `site/static/js/nexa-shared-data.js` sha256 = `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` — `origin/source` 기준값과 동일(**미수정** · 조기 적용 안 함).

## 5. 검증 로그

```text
python3 scripts/build.py --clean                          rc=0
python3 scripts/check_build.py                            rc=0  (콘텐츠 123 · HTML 162 · 오류 0 · 경고 0)
python3 tests/verify_images.py                            rc=0  (허브 15종 · 대표 이미지 18장 · 오류 0 · 경고 0)
python3 scripts/audit_seo_schema_rich.py                  rc=0  (pass · 오류 0 · 경고 0)
python3 tests/run_js_tests.py                             rc=0  (모든 스크립트 동작 확인)
python3 tests/100a/test_100a_seo_data.py                  453 passed · 0 failed
python3 tests/087c/test_home_guides_087c.py               81 passed · 0 failed
python3 tests/087c/e2e_home_guides_087c.py                67 passed · 0 failed (Playwright 390/1280)
python3 tests/113a/test_113a_migration_map.py             141 passed · 0 failed · 0 skipped
python3 -m pytest tests/149a_meta                         52 passed
python3 -m pytest tests/251a                              13 passed
python3 scripts/compute_meta_deltas.py --check            OK
git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff   rc=0
sha256sum site/static/js/nexa-shared-data.js              eb063335…4b (불변)
dist/ 원복                                                 git status dist 변경 0
```

## 6. 범위 밖 메모

- `tests/154a` 의 `TestOverlayBundles` 2건(커밋된 overlay 번들 ≠ 빌더 출력)은 기준 `origin/source` `d6e347c3` 에서도 실패하던 기존 상태(247-A 가 meta-deltas 만 갱신하고 `scripts/build_overlay_bundle.py` 로 `overlay-app/api/generated/*.json` 을 재생성하지 않음). 251-A 범위 밖이라 손대지 않았다.
- `tests/155a` 1건(`nextjs NOT_INSTALLED`)은 이 워크트리 환경 문제로 기준에서도 동일 실패.
