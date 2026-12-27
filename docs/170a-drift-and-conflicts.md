# 170-A — tests/113a 스냅샷 드리프트 · 오버레이 저장 번들 불일치 진단과 병합 직후 재생성 체크리스트

> **기준 `origin/source`**: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (2026-12-27 19:13~19:25 KST 실측)
> **실측 환경**: `work/nexa-170a`(기준 `source` 단독 클론) + 임시 스크래치 워크트리 `sim/170a`(`d6fb7c82` + C군 **26건** `#287`~`#312` 순차 병합 · §3 해소 · §6 `og:image:alt` 1줄 포함 + 170-A `#313` · 로컬 전용 · 원격 무변경).
> **원칙**: 이 문서는 드리프트를 **진단·기록**만 한다. `overlay-app/api/generated/**` · `data/**` · `site/**` · `docs/113a-*` 는 170-A 허용 영역 밖이라 **재생성·수정하지 않았다**. 재생성은 사용자 승인 후 병합 직후 체크리스트(§2)대로 실행한다.
> **선행 기록**: PR #305(166-A) `docs/166a-tft-buildup-i18n-ops-digest.md` 말미 5·6항이 `tests/113a` 3건 실패(localStorage 90≠87 · fetch 2 · MIGRATION diff)와 `build_overlay_bundle.py --check` FAIL(저장 번들 33,889/33,318/31,380)을 "source 부터 있던 드리프트(166-A 非원인)"로 포착했다. 170-A 가 그것을 실측·정리한다.

---

## 1. `tests/113a` 스냅샷 드리프트 — 실측 타임라인

`tests/113a/test_113a_migration_map.py` 는 `docs/113a-pr195-196-and-migration-map.md` 의 `<!-- 113A-MIGRATION -->` JSON 스냅샷(source 12-26 시점)과 저장소·`dist` 실측을 비교한다. 기준 `source` 이후 데이터가 늘면서 스냅샷이 낡았다.

### 1-1. 단계별 실측 (모두 `python3 scripts/build.py --clean` 후 실행 기준 · dist 빌드 전은 해당 1체크 skip)

| 트리 | i18n strings | localStorage 리터럴 | fetch(`site/static/js/*.js`) | search entries | sitemap URL / hreflang | tests/113a 결과 |
|---|---|---|---|---|---|---|
| `source` d6fb7c82 단독 (원래 스냅샷) | 743 | **90** (문서·테스트 87) | **6** (기대 2) | 399 | 155 / 556 | **138 passed · 3 failed** (MIGRATION diff=`localstorage_key_literals` · localStorage 90≠87 · fetch 6≠2). dist 전: 132 passed · 2 failed · 1 skipped |
| `#291`(158-A) 병합 후 · source 단독 | 743 | 90 | 6 | 399 | 155 / 556 | **142 passed · 0 failed** — `#291` 이 tests/113a 를 "156-A/158-A 환경 호환"으로 개정 |
| `source` + C군 24건(결합 트리) · `#291` 판본 | **822** (`#305` +79) | 90 | **7** (`#309` lol-solo.js +1) | **405** (`#299` ANANTA +6) | **156 / 558** | **134 passed · 8 failed** — 아래 1-2 |
| 결합 트리 · **170-A 갱신본** | 822 | 90 | 7 | 405 | 156 / 558 | **142 passed · 0 failed** |
| `source` d6fb7c82 + **170-A 갱신본**(단독) | 743 | 90 | 6 | 399 | 155 / 556 | **142 passed · 0 failed** (환경 호환 — 기준선 741/743 · 85/87/90 · fetch 1/2/6 · 14/15 · 399/405 모두 실측 마커로 산정) |

### 1-2. 결합 트리(`#291` 판본) 실패 8건의 원인 → 170-A 갱신 내용

| # | 실패 체크 | 실측 원인 | 170-A 갱신 (`tests/113a/test_113a_migration_map.py`) |
|---|---|---|---|
| 1 | `저장소: i18n … 743키` (strings=822) | **#305(166-A)** 가 `data/i18n.json` 에 **+79키**(743 → **822** · ko/en/zh-Hant 3언어 · 셀 2466/2466) 추가. 그룹: `lol.duo.*`·`lol.counter.*` 31 · `silver.optimizer.*`·`silver.build.*` 20 · `patch.digest.*` 11 · `tft.pivot.*`·`tft.buildup.*` 17 | `I18N_166A_KEYS` (79키 전체) 실측 마커 — 전부 있으면 +79(822), 없으면 +0(743), 부분이면 실패 |
| 2 | `dist: search.json 399항목` (405) | **#299(162-A 마무리)** `data/apps.json` 1줄(`pending_apps.ananta.tools[0].href` → `#tab-calc`)로 ANANTA 가 `EXTRA_APPS` 에 편입 → `dist/` 에 루트 `/ananta/` 랜딩 + search 항목 **+6**(game 3 · tool 3 · ko/en/zh-Hant 각 2) | `_ananta_extra_app = "<loc>https://goldmir-95.github.io/ananta/</loc>" in sm` 마커 → 399/405 |
| 3 | `dist: 색인 kind 분포` (game 57·tool 189) | 같음 — `{character:48, game:57, guide:84, hub:3, page:24, tool:189}` (편입 전 54·186) | 마커로 `_KINDS_BASE`/`_KINDS_ANANTA` 선택 |
| 4 | `dist: 색인 lang 분포` (en 129/ko 147/zh-Hant 129) | 같음 — +2/언어 (편입 전 127/145/127) | 마커로 `_LANGS_BASE`/`_LANGS_ANANTA` 선택 |
| 5 | `dist: sitemap 155 URL · hreflang 556` (156, 558) | 같음 — 루트 `/ananta/` `<loc>` +1 · `hreflang="ko"`·`hreflang="x-default"` +2 | 마커로 155/156 · 556/558 |
| 6 | `MIGRATION: 문서 JSON == 실측` (`diff=search_entries,search_kinds,search_langs,sitemap_urls,sitemap_hreflang`) | 문서 `<!-- 113A-MIGRATION -->` JSON 은 source 스냅샷(399·155·556) 고정 — dist 실측이 바뀐 5필드 | `MIGRATION_ENV_FIELDS` 에 5필드 추가(총 10필드) · `MIGRATION_DOC_ALLOWED` 에 기준선 값 허용 + 마커 기대값 일치 요구 |
| 7 | `repo: *.sql — …` (10파일) | **#294(160-A)** `docs/160a-day1-ops-kit/analytics_day1.sql` 추가 — SQL 9 → 10파일. `docs/` 경로라 기존 허용 접두사(`nextjs-app/supabase/`·`supabase/migrations/`) 밖 | `STACK_EXTRA_SQL_DOCS = ("docs/160a-day1-ops-kit/analytics_day1.sql",)` 허용 예외 1개 |
| 8 | `repo: supabase/postgres 참조` (8파일) | **#303(165-A)** `scripts/verify_live_deployment.py` · **#306(169-A)** `scripts/test_disaster_recovery.py` 가 supabase/postgres 단어를 언급 → 6 → 8파일 | `SUPABASE_REF_STACK_OPTIONAL` 에 2파일 추가(허용 7파일 · 실존 시 최대 8건) |

> fetch 체크는 `#291` 판본이 `_lol_solo_fetch` 를 동적으로 세므로 **#309 의 lol-solo.js fetch +1(4→5 · 총 6→7)** 도 자동 통과했다(수정 불필요).
> **#311(172-A)·#312(171-A) 추가(26건) 드리프트 없음**: `#311` 의 `nextjs-app/supabase/analytics_weekly_executive.sql` 은 허용 접두사(`nextjs-app/supabase/`) 안이라 SQL 체크 통과(9→10→**11파일**) · `#312` 는 `overlay-app/desktop/**` 만 수정 → tests/113a 영향 0. 170-A 갱신본은 26건 + 170-A 결합에서도 **142 passed · 0 failed**.
> `localStorage` 87→90 드리프트(158-A 3키: `nexa:lol-favs`·`nexa:lol-recent`·`nexa:lol-solo:v3`)는 `#291` 판본의 마커(`expected_localstorage`·`LOL_SOLO_LS_KEYS`)가 이미 처리한다.
> 170-A tests/113a 는 **`#291`(158-A) 판본을 그대로 기반으로** 위 8항목을 얹은 상위집합이다 — `#291` 병합 뒤 병합하면 자동 3-way 로 합쳐지고, 충돌 시 `--theirs`(170-A) 로 끝낸다(런북 §3-2). `tests/158a` 가 검사하는 마커 토큰(`expected_localstorage`·`expected_fetch`·`expected_i18n_strings`·`LOL_SOLO_LS_KEYS`·`nexa:lol-favs`·`nexa:lol-solo:v3`·`MIGRATION_ENV_FIELDS`·`expected_merged_localstorage`)은 전부 유지했다.

### 1-3. `tests/113a` 실행 명령

```bash
python3 scripts/build.py --clean                 # dist/assets/data/search.json 생성 (없으면 MIGRATION 실측 1체크 skip)
python3 tests/113a/test_113a_migration_map.py    # 142 passed · 0 failed 기대 (rc 0)
python3 -m pytest tests/113a tests/170a -q
```

---

## 2. `overlay-app/api/generated/**` 저장 번들 불일치 — 진단과 재생성 체크리스트

### 2-1. 실측 (원인 = 해소 시점)

| 트리 | 저장 번들 `overlay-app/api/generated/*.json` | 재계산(`build_overlay_bundle.py --out-dir <tmp>`) | `build_overlay_bundle.py --check` |
|---|---|---|---|
| `source` d6fb7c82 단독 | `tft` **33,889** B · `lol` **33,318** B · `silver-palace` **31,380** B | `tft` **36,007** B · `lol` **37,687** B · `silver-palace` **31,536** B (gzip 9,342 / 8,233 / 10,556) | ❌ **FAIL (rc 1)** — 3파일 모두 불일치 |
| `#291`(158-A · 순서 5) 병합 뒤 | `tft` **35,944** B · `lol` **37,557** B · `silver-palace` **31,536** B | 같음 (gzip 9,306 / 8,235 / 10,556) | ✅ **OK** (`overlay bundles up to date: tft.json, lol.json, silver-palace.json`) |
| C군 24건 결합 트리 | 위와 동일(35,944 / 37,557 / 31,536) | 같음 | ✅ **OK** — 전부 51,200 B(50KB) 미만 |
| C군 26건(+#311·#312) + 170-A 결합 트리 | 위와 동일 | 같음 | ✅ **OK** |

- **원인**: 저장 번들이 PR #274 요약 데이터·후속 데이터 반영 전 생성본이라 낡았다(#291 이전 source 부터 존재 — 166-A 非원인). `#291` 이 `overlay-app/api/generated/*.json` 을 재생성해 해소한다.
- **왜 35,944/37,557 인가**: `#305` 166a 문서·`ops_health_digest.py` 가 측정한 36,007 / 37,687 / 31,536 B 는 `#291`·`#300`·`#305` 병합 **전** 기준선 값이다. `#291` 재생성본(35,944/37,557)은 `#300`·`#305` 의 `data/tft/meta.json` 확장까지 반영한 결합 트리 재계산 값과 정확히 일치한다(결합 트리 `--check` OK).
- ⚠ 이 차이 때문에 `tests/166a/test_166a_ops_health_digest.py` 의 2체크(`test_overlay_sizes_all_under_50kb`·`test_markdown_is_single_digest_with_four_sections`)가 결합 트리에서 실패한다(36,007/37,687/31,536 하드코딩 — §3 잔여).
- `overlay-app/**` 는 170-A 허용 영역 밖이라 번들을 재생성·커밋하지 않았다.

### 2-2. 병합 직후 재생성 체크리스트 (승인 후 · 순서대로)

| # | 시점 | 명령 | 기대 |
|---|---|---|---|
| 1 | `#291`(순서 5) 병합 직후 | `python3 scripts/build_overlay_bundle.py --check` | OK (`tft.json, lol.json, silver-palace.json`) — FAIL 이면 `python3 scripts/build_overlay_bundle.py` 로 재생성 → `overlay-app/api/generated/*.json` 커밋(승인 후) |
| 2 | `#300`·`#305`(순서 12·15) 병합 뒤 | `python3 scripts/validate_account_optimizer.py --tft-check` | OK — 오버레이 3종 50KB 미만(결합 트리 35,944 / 37,557 / 31,536 B) |
| 3 | 전체 26건(+170-A) 병합 뒤 | `python3 scripts/build_overlay_bundle.py --check` · `python3 scripts/ops_health_digest.py` | OK · rc 0 |
| 4 | 전체 병합 뒤 | `python3 scripts/build_patch_digest.py --write` → `--check` (런북 §7-2) | `data/generated/patch-digest.json` 4줄 갱신 → rc 0 |
| 5 | 전체 병합 뒤 | `python3 scripts/build.py --clean` → `python3 scripts/build_data_manifest.py` → `--check` (런북 §7-3 · 1줄 배선) | `dist/data/manifest.json` 11개 JSON · 1,683,785 bytes · `--check` OK |
| 6 | 전체 병합 뒤 | `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` | exit 0 · 오류 0 · 경고 0(콘텐츠 123 · HTML 162) · exit 0 |
| 7 | 전체 병합 뒤 | `python3 tests/113a/test_113a_migration_map.py` · `python3 -m pytest tests/170a -q` | 142 passed · 0 failed · 통과 |
| 8 | 배포 후 | `python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io` (런북 §8) | rc 0 (또는 정적 호스트 폴백 스모크) |

---

## 3. 결합 트리 잔여 테스트 13건 — 코드 결함 아님 (실측 · 후속 갱신 대상)

| 스위트 | 실패 수 | 원인 · 권장 조치 |
|---|---|---|
| `tests/169a/test_169a_disaster_recovery.py` | 4 | `#307`(168-A)이 `nextjs-app/src/app/api/events/search/route.ts` 의 202 응답을 `return NextResponse.json(response, { status: 202, headers: NO_STORE });` → `headers: okHeaders` 로 바꿔 `scripts/test_disaster_recovery.py` 시나리오 2 의 문자열 체크 1/19 실패(`3/4 PASS` · CLI exit 1). 169-A 파일은 수정 금지 범위 — 체크 문구를 `status: 202` + `headers: okHeaders` 허용으로 갱신 필요 |
| `tests/166a/test_166a_ops_health_digest.py` | 2 | 번들 크기 36,007/37,687/31,536 B 하드코딩 → 결합 트리 35,944/37,557/31,536 B (§2-1). 기준선 갱신 필요 |
| `tests/164a/test_164a_patch_digest.py` | 2 | `test_meta_deltas_reflected_in_summary`(LoL `baseline_required is True` 고정 — §런북 7-2 재생성 후 false) · `Test147aEnvironmentCompat`(tests/147a 기준선 1건 실패 전파) |
| `tests/147a/test_147a_ananta_and_api6.py` | 1 | source 단독(`d6fb7c82`)에서도 동일한 기준선 결함 — 임시 i18n 에서 키를 지우고 `ananta_hub_i18n_present()` 는 실제 파일을 읽는 불일치 |
| `tests/158a/test_158a_lol_solo_and_gate.py` | 1 | `test_regression_three_suites_env_compat_markers` — `#294` `--theirs` 판본에 `#291` 이 넣은 `def lol_baseline_state` 헬퍼가 없음. 수동 합집합 또는 마커 갱신 필요 |
| `tests/162b/test_162b.py` · `tests/163b/test_163b.py` | 3 | 이 환경에 `node` 바이너리 없음(`FileNotFoundError: 'node'`). CI(Node 22)에서는 실행 |

- 대상 pytest 스위트(169a·166a·167a·168a·167c·168c·169c·161b·162b·163b·164a·147a·158a·171a·172a) 실측: **C군 24건 결합 226 passed · 13 failed → #311·#312 추가(26건 + 170-A) 295 passed · 13 failed** — 잔여 13건 구성은 동일(`tests/171a` 25 · `tests/172a` 44 전부 통과).
- `tests/149a_meta`: 55 passed (결합 트리 · `#294` 판본). `tests/167a`·`tests/168a`·`tests/167c`·`tests/168c`·`tests/169c`·`tests/161b`: 결합 트리에서 전부 통과(162b/163b 만 Node 부재로 3건 실패).

---

## 4. 참고 — 이 진단에서 나온 실행 항목 요약 (런북 연결)

1. **런북 §3-2**: 170-A tests/113a 는 `#291` 판본 기반 상위집합 → 병합 순서 25 에서 `--theirs`(170-A).
2. **런북 §7-2**: `python3 scripts/build_patch_digest.py --write` (4줄 갱신) — 결합 트리 `--check` FAIL 해소.
3. **런북 §7-3**: `scripts/build.py` `main()` 의 `generated = site.build_generated_data()` 다음 줄 1줄 배선(`import build_data_manifest; build_data_manifest.write_manifest()`), 병합 후 별도 커밋.
4. **런북 §7-4 / 이 문서 §2-2**: `#291` 병합이 오버레이 저장 번들을 정상화(35,944/37,557/31,536 B) — `--check` OK 확인.
5. **이 문서 §3**: 잔여 13건은 `#293`~`#310` 쪽 테스트·기준선 후속 갱신 사항(170-A 권한 밖).
6. **170-A 병합(순서 27 · `#313`)**: `tests/113a/test_113a_migration_map.py` 충돌 1파일 → `--theirs`(170-A) · `pytest tests/170a tests/113a tests/171a tests/172a -q` → 95 passed 기대.
