# 158-A — 번들/델타 재생성 · 최신 source 7게이트 정합 · LoL 솔로 무결성 테스트 · 구형 PR 정리표

> 작업 브랜치: `feat/158a-bundle-gate-lol-solo-cleanup` (Draft PR, base `source`)
> 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` — `feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포` (2026-12-27 fetch 기준 최신)
> 작성: 2026-12-27 · **병합·운영 배포·`gh pr close` 없음**
> 이 문서는 158-A 지시서의 필수 항목 1~5 실행 기록이다. 구형 PR 정리 명령·병합 순서는 `docs/158a-pr-cleanup-and-merge-plan.md`.

---

## 0. 한 줄 요약

`d6fb7c82` 기준으로 **게이트 5·6이 FAIL**(생성 산출물 2종이 PR #285·#282 이후 재생성되지 않음), **회귀 3종(tests/113a·147a·149a_meta)이 7건 FAIL**, 게이트 7은 실행 환경에 Node 가 없어 `NOT_INSTALLED` 상태였다. 158-A 에서 산출물 2종을 재생성하고 PR #283(156-A)의 회귀 호환·런북 `K1:M1` 정정을 최신 source 기준으로 반영한 뒤, **`verify_full_release_gate.py --require-all` 7/7 PASS (exit 0 · GO)** 를 실측했다.

| 구분 | 기준선(`d6fb7c82` 그대로) | 158-A 반영 후 |
|---|---|---|
| 게이트 1 정적 빌드 | PASS (4/4) | PASS (4/4) |
| 게이트 2 링크 감사 | PASS (1/1) | PASS (1/1) |
| 게이트 3 SEO 색인 | PASS (1/1) | PASS (1/1) |
| 게이트 4 이관 준비 | PASS (1/1) | PASS (1/1) |
| 게이트 5 오버레이 번들 | **FAIL** (3파일 불일치) | PASS |
| 게이트 6 패치 델타 | **FAIL** (`--check` 불일치) | PASS |
| 게이트 7 nextjs-app | **FAIL/NOT_INSTALLED** (Node 없음) | PASS (tsc · build 2/2) |
| 판정 | NO-GO (exit 1) | **GO (exit 0)** |

- 기준선 로그: `work/158a-gate-baseline.txt` / JSON `work/158a-gate-baseline.json`
- 반영 후 로그: `work/158a-gate-after.txt` / JSON `work/158a-gate-after.json`

---

## 1. 최신 `origin/source` 확인 · 격리 · PR #283 정합 통합

- 작업 격리: `work/150a-repo` 본체에서 `git fetch origin` 후 **별도 worktree** `work/nexa-158a`(브랜치 `feat/158a-bundle-gate-lol-solo-cleanup`, 시작점 `origin/source` `d6fb7c82`)를 만들어 작업했다. 159-A 병렬 작업(`work/nexa-159a`)과 워킹 디렉터리·브랜치가 겹치지 않는다.
- `python3 scripts/preflight.py --restore-dist` **존재하지 않음** — PR #288(`feat/dx-preflight-and-quality-guard`, `scripts/preflight.py` 추가)이 아직 `source` 에 병합되지 않았다(열린 Draft PR, `MERGEABLE`). 이 사실을 기록하고, 대신 `git checkout HEAD -- dist && git clean -fd -- dist` 와 게이트 자체의 `--restore-dist` 옵션으로 `dist/**` 를 HEAD 상태로 되돌렸다(최종 `dist` 변경 0건).
- PR #283(`feat/156a-final-regressions-and-runbook-v2`, HEAD `a677f4a7`)의 12파일 중 최신 `source` 에 미반영이던 정합 내용을 확인해 최신 실측에 맞춰 반영했다:

| PR #283 항목 | 최신 `source` 에서 확인한 차이 | 158-A 반영 |
|---|---|---|
| `tests/113a` 환경 호환(회귀 1) | source 가 이미 통합 스택 상태(i18n 743 · 허브 15 · SQL 6 · supabase 6) + **PR #285 LoL 솔로 개편(lol-solo.js)이 localStorage 키 3종·fetch 4건 추가** → 87→**90키**, 2→**6건** | PR #283 의 실측 마커 기반 환경 호환을 그대로 가져오고, `LOL_SOLO_LS_KEYS`(`nexa:lol-favs`·`nexa:lol-recent`·`nexa:lol-solo:v3`)와 `_lol_solo_fetch`(4) 마커를 더해 기대값을 실측 계산(문서 스냅샷 87 은 기준선으로 허용, 계산값은 90/6 정확 일치 요구) |
| `tests/147a` 환경 호환(회귀 2) | `data/i18n.json` 에 `hub.ananta.card/desc` 3언어 키가 이미 존재 → 가드가 그 항목을 보고하지 않음 | `ananta_hub_i18n_present()` 분기 추가 — 실제 i18n 키 유무에 따라 `assertNotIn`/`assertIn` 검증 |
| `tests/149a_meta` 환경 호환(회귀 3) | `lol-data dataChecked.date 2026-12-26` vs 기준선 스냅샷 `data/meta-snapshots/lol-2026-12-26.json` `as_of 2026-12-15` → 직전 기준선 채택(24챔프 same · `baseline_required:false`) | `lol_baseline_state()` 헬퍼와 두 상태(채택/건너뜀) 분기 단언 반영, `data_checked` 허용값 `{2026-12-15, 2026-12-26}` |
| `docs/150a-launch-runbook.md` 확장 3열 `M1:O1`→`K1:M1` | 아직 `M1:O1` 잔재 그대로 | `K1:M1`·`K:M`·`K1`·`K2:M53`·`A1:M53`·`§7.1 K1` 로 정정 + 정정 주석(`missions!A1:M`·`parseSheet` 빈 헤더 fail-closed) |
| `tests/150a`·`tests/153a` 동반 토큰 | `M1:O1`/`M:O` 필수 토큰, 113a 리터럴 토큰 단언 | 같이 갱신(150a 에 `test_extension_columns_start_at_k_contract` 추가, 153a 는 `expected_i18n_strings`·`expected_localstorage` 토큰으로) |
| `docs/156a-final-merge-runbook-v2.md` · `tests/156a/*` | 156-A 고유 문서·테스트 | **가져오지 않음**(158-A 허용 수정 영역 밖 · PR #283 고유 자산으로 남김) |
| #283 의 `meta-deltas.json`·번들 3종 | 최신 source 데이터와 불일치 | PR #283 산출물을 복사하지 않고 **최신 source 데이터로 새로 재생성** |

- `tests/153a`·`tests/150a` 는 158-A 독점 허용 영역 목록에 없지만, 113a 리터럴 토큰 단언과 150a 런북 `M1:O1` 필수 토큰 단언 때문에 **같은 정정의 최소 동반 수정**이 필요했다(각 10줄·11줄). 이 밖의 파일은 허용 영역 밖 수정이 없다.

---

## 2. 생성 산출물 재생성 (게이트 5·6)

```
python3 scripts/compute_meta_deltas.py --write    # data/generated/meta-deltas.json
python3 scripts/build_overlay_bundle.py           # overlay-app/api/generated/{tft,lol,silver-palace}.json
python3 scripts/compute_meta_deltas.py --check    # → exit 0
python3 scripts/build_overlay_bundle.py --check   # → "overlay bundles up to date: tft.json, lol.json, silver-palace.json"
```

- `meta-deltas.json` (`generated_at` 2026-12-27T13:33:40+09:00): `meta_shift_detected:true` · `changed_items: 11`(TFT 덱 11개) · LoL 증바람 24챔피언 **trend same 24 · `baseline_required:false`**(직전 기준선 `data/meta-snapshots/lol-2026-12-26.json`, `previous_available:true`) · TFT `▲3 ▼6 same2`.
- 오버레이 번들 실측 (한도 51,200 B = 50KB, 전부 미만):

| 게임 | raw bytes | gzip bytes | 한도 대비 |
|---|---|---|---|
| tft | **35,944** | 9,306 | 70.2% |
| lol | **37,557** | 8,235 | 73.4% |
| silver-palace | **31,536** | 10,556 | 61.6% |

- `data/generated/meta-deltas.json` 38,350 B · `overlay-app/api/generated/*.json` 3종 모두 `--check` 0오류.

---

## 3. 7게이트 정합 (게이트 1~7)

- 실행: `PATH=<Node 22.11.0> python3 scripts/verify_full_release_gate.py --require-all --restore-dist`
  → **게이트 집계: PASS 7 · FAIL 0 · NOT_PRESENT_SKIP 0 · SKIPPED 0 · NOT_INSTALLED 0 · PARTIAL 0 (총 7) · 판정 GO (exit 0)**
  1. static_build — build 0.70s · check_build 1.20s(오류 0 · 경고 0, 콘텐츠 123 · HTML 162) · run_js_tests 0.87s · verify_images 0.24s
  2. link_audit — `audit_core_hub_links.py --strict` PASS
  3. seo_indexing — `check_seo_indexing.py` PASS
  4. migration_ready — `verify_nextjs_migration_ready.py` PASS
  5. overlay_bundle — `build_overlay_bundle.py --check` PASS
  6. meta_deltas — `compute_meta_deltas.py --check` PASS
  7. nextjs — `npx tsc --noEmit` PASS 5.08s · `npm run build` PASS 8.73s
- **게이트 7 실행 환경 참고(정직 기록)**: 이 작업 샌드박스의 기본 `PATH` 에 `node`/`npm`/`npx` 가 없어 기준선 실행에서는 게이트 7이 `NOT_INSTALLED` 였다. 검증을 위해 저장소 밖(`work/node22`)에 **Node v22.11.0** 을 내려받고, `work/149a-wt/nextjs-app/node_modules`(package.json 과 같은 버전: next 16.5.3 · react 19.3.1 · typescript 5.9.3 등)를 작업 worktree 의 gitignore 대상 `nextjs-app/node_modules` 로 복사해(심볼릭 링크는 Turbopack 이 워크스페이스 밖으로 거부해 실패 → 복사 방식) 실행했다. **어느 것도 저장소에 커밋하지 않았다**(`nextjs-app/.gitignore` 의 `node_modules/`·`.next/`·`next-env.d.ts`·`*.tsbuildinfo` 로 무시). CI(`deploy-pages.yml`)에는 Node 가 기본 설치되어 있어 이 환경 보정이 필요 없다.
- `tests/155a` 의 `test_dry_run_on_real_repo_reports_plan_without_running` 도 같은 이유(기본 PATH 에 npx 없음 → `NOT_INSTALLED`)로 기본 PATH 에서는 1 failed, Node PATH 에서는 **19 passed** — 158-A 변경과 무관한 환경 의존 차이다.

### 테스트 실측 (신선 `dist` 로 빌드 후)

| 실행 | 결과 |
|---|---|
| `python3 tests/113a/test_113a_migration_map.py` | **142 passed · 0 failed · 0 skipped** (기준선 138/3/0) |
| `python3 -m pytest tests/147a tests/149a_meta tests/lol_solo -q` | **86 passed** (기준선 147a 1 failed · 149a_meta 3 failed) |
| `python3 -m pytest tests/158a -q` | **13 passed** (신규) |
| `python3 -m pytest tests/150a tests/153a tests/119a tests/120a tests/114a_ops tests/151a -q` | 전부 통과(153a 의 `test_149a_actually_passes` 포함) |
| `python3 -m pytest tests/155a -q` (Node PATH) | 19 passed |
| `scripts/build.py --clean` · `check_build.py` · `run_js_tests.py` | 모두 PASS (오류 0 · 경고 0) |

---

## 4. LoL 솔로 랭크 데이터 무결성 테스트 (`tests/158a/test_158a_lol_solo_and_gate.py`)

`data/lol/solo-snapshot.json` · `scripts/sync_lol_meta.py` 대상 13개 테스트:

1. **스냅샷 스키마** — 최상위 9키 · **173챔피언**(`champion_count == len(champions) == 173`, id·numId 중복 0, 한글 이름순 정렬) · 챔피언 항목 키 집합 정확히 9개(`id·numId·name·title·tags·info·partype·stats·playRate`) · `info` 4종 0~10 정수 · `stats` 20종 숫자 · `playRate` 5포지션.
2. **빈칸 원칙(날조 0)** — 챔피언에 `win·winRate·pickRate·banRate·tier·rank·score·avgPlace…` 키 0건, 스냅샷 원문에 `"win"`·`"winRate"`·`"pickRate"`·`"banRate"`·`"tier"`·`"rank"` 토큰 0건, 미실측 포지션은 `null` 로 유지(현재 null 5칸 · 실측 860칸), 포지션마다 0.5% 이상 챔피언 20명 이상, 포지션별 합계 50~105% 범위 · `note` 에 "승률… 포함하지 않음" 문구.
3. **Data Dragon 버전 형식** — `version` `^\d+\.\d+\.\d+$`(16.24.1) · `patch` = `version` 앞 두 자리(16.24) · `rates_patch` `^\d+\.\d+$`(16.3) · `checked_at` 실제 달력 날짜(2026-12-26).
4. **핵심 룬·출처** — 핵심 룬 17개(이름·계열·`perk-images/` 아이콘) · 출처 2건 https(Data Dragon · championrates).
5. **내장 JS 동기** — `site/static/js/lol-solo-data.js` 의 `window.__NEXA_LOL_SOLO_DATA__` 가 스냅샷과 version/ratesPatch/checkedAt/173챔피언 id 순서/playRate 완전 일치, 미실측 필드 0건.
6. **`sync_lol_meta.py` 계약** — POSITIONS 5포지션 · 공개 소스 URL · `--check`/`--fixture-dir` · 승률/픽률/밴률 미기록 · 합성 fixture 로 `build_snapshot` 실행 시 `playRate` 없는 포지션 `None` 유지·금지 필드 0건.
7. **산출물** — 번들 3종 `< 51,200 B` · 번들 스키마(8키) · `meta-deltas.json` 스키마·LoL 24챔피언·`baseline_status.lol` 키·기준선 스냅샷 파일 실존·추측 수치(`avg_place`·`delta_place`) `None` 유지.
8. **게이트 정합** — `GATE_ORDER` 7게이트 순서 · `--require-all`/`--restore-dist` · 게이트 스크립트 5종 실존 · 150-A 런북 `K1:M1` 정정(낡은 표기 0건) · 회귀 3종 환경 호환 마커.

---

## 5. 변경 파일 (13개)

| 구분 | 경로 |
|---|---|
| 생성 산출물 | `data/generated/meta-deltas.json` · `overlay-app/api/generated/{tft,lol,silver-palace}.json` |
| 런북 정정 | `docs/150a-launch-runbook.md` |
| 회귀 3종 호환 | `tests/113a/test_113a_migration_map.py` · `tests/147a/test_147a_ananta_and_api6.py` · `tests/149a_meta/test_149a_meta_deltas.py` |
| 동반 토큰 | `tests/150a/test_150a_launch_and_flags.py` · `tests/153a/test_153a_ananta_auth_manner_webhook.py` |
| 신규 | `tests/158a/test_158a_lol_solo_and_gate.py` · `docs/158a-bundle-gate-lol-solo-alignment.md` · `docs/158a-pr-cleanup-and-merge-plan.md` |

무수정 확인: `site/**` · `nextjs-app/src/components/**` · `nextjs-app/src/app/**/page.tsx` · `nextjs-app/src/app/layout.tsx` · `nextjs-app/src/app/globals.css` · `overlay-app/ui/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` · `scripts/**`(수정 0).

---

## 6. 잔여 · 참고

- PR #288(`scripts/preflight.py`) 미병합 — `--restore-dist` 연계 실행은 불가(§1).
- PR #287·#288·#289·#290 은 `source` 미반영 유효 PR 로 남아 있다(`docs/158a-pr-cleanup-and-merge-plan.md` §3).
- PR #283 은 158-A 가 정합 내용(회귀 3종 호환·런북 K1:M1)을 최신 source 기준으로 대체했다. 남는 고유 자산은 `docs/156a-final-merge-runbook-v2.md`·`tests/156a/*` 뿐이다.
- LoL 증바람 `data/lol/synergy-counter-meta.json` 은 `data_checked 2026-12-15`(149-A 시점)로 남아 있고 최신 `lol-data dataChecked.date` 는 `2026-12-26` — 149a_meta 테스트는 두 값 모두 허용(패치 26.24·ddragon 16.24.1 일치는 유지). 배지 갱신은 다음 패치 데이터 몫.
- 로컬 검증용으로 `work/node22`(Node 22.11.0) 와 worktree 의 gitignore 된 `nextjs-app/node_modules`(copied) — 저장소 미커밋. 게이트 7 실행 시 `PATH=/workspace/work/node22/bin:$PATH` 필요.
