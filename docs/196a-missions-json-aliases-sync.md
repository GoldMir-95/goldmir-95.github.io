# 196-A — 실버 팰리스 `missions.json` 별칭 120개(36행) 동기화 · `PJ2KEBRAYSRM` 전환 준비

> 196-A · 2026-12-28 KST · Pickle · **Draft PR** (base `source` · 병합·운영 배포 안 함)
> 기준 `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070` · 브랜치 `feat/196a-missions-json-aliases-sync`

## 1. 반영 요약

| 지표 | 값 |
|---|---:|
| `missions.json` 총 행수 | **52** (유지 · `published` 52) |
| 별칭 수정 행수 | **36행** (보강 없음 16행 · 원본 그대로) |
| 추가 별칭 수 | **120개** |
| 슬러그 불일치 | **0건** (PR #346 TSV 36행 전부 `missions.json` 의 같은 `slug` 와 일치) |
| 기존 별칭 순서 | **유지** — 각 행 `aliases` 는 기존 배열 뒤에 120개를 순서대로 덧붙인 상위집합 |
| 비별칭 필드 변경 | **0건** — `title`·`steps`·`next_action`·`location_or_requirement`·`source_url`·`status`·`tip`·`category`·`game_version`·`verified_at`·`likes` 와 최상위 메타(`verified_at`·`checked_at`·`sources`·`status`·`note`) 모두 원본과 동일 |
| 중복 `slug` | **0건** |
| 행 내 중복 별칭(대소문자 무시) | **0건** |
| 가짜 공략·미확인 내용 추가 | **0건** (별칭 문자열 외 아무 내용도 추가·수정 없음) |
| PII | **0건** |

- 원본: `data/game-data/silver-palace/missions.json` sha256 `57438cf2f44a3e5096f76764ff467d9bc706a823e064422139fd9eed96b0f506` (193-A 감사 문서의 대상 해시와 동일)
- 반영 후 sha256: `70ce3277e757f64bedb95a45e26ece1da951f240db68944eead29a658f2310af`
- 반영 출처: PR #346(193-A) `docs/193a-missions-aliases-patch.tsv` (sha256 `bf00f77a98e5ccf0d93f2872139872e0daf68745478aacf92c1be0d1d0460f5d` · 36행 × 13열) — `git show` 로 읽어 그대로 반영
  - 237-A(2026-12-30) `silver-palace-district-exploration-guide` 수치 재집계로 같은 TSV·스냅샷 사본 sha256 이 `aca6ba75be513e9cbf6bd8d6cc673b526f705afd1d53867185f20ca5d5f0dd66` 로 갱신됨 — 별칭 120개·36행·13열 그대로, 4행(`safe-code-index`·`silvernia-district-index`·`chest-types`·`puzzle-types`)의 비별칭 필드만 tooltip.gg 최신 수치(1,037곳·7,145개·퍼즐 182곳·일반 금고 34곳·전력 게이트 해제 26곳)로 동기. `tests/196a/expected_193a_aliases.json` 의 해당 4행 `non_alias_sha256` 도 함께 갱신(원 196-A 스냅샷 해시는 196-A 문서 §1 기록으로 남김)
- 별칭 총수: 620 → **740** (120개 추가)
- **수정 파일은 이 JSON 1개뿐** (`site/**`·`scripts/build.py`·`nextjs-app/**` 무수정). 별칭 외 필드는 1글자도 바꾸지 않았습니다.

## 2. 반영 방식과 검증

- `scripts/validate_missions_sheet.py` 의 13열 계약(`ALL_COLUMNS`) 그대로, PR #346 TSV 36행의 `aliases` 셀(`|` 구분)을 각 행 `aliases` 배열로 옮겼습니다. 기존 `aliases` 가 새 배열의 접두사와 100% 같고, 새 별칭 120개가 중복 없이 뒤에 붙었으며, 나머지 12열은 원본 행과 완전히 같습니다.
- 근거 등급(A 행 원문·B 표준 줄임말/표기 변형·C 같은 게임 다른 행 표기)은 PR #346 `docs/193a-sheets-search-quality.md` 와 `tests/193a/test_193a_deliverables.py` 의 기존 검증 그대로입니다. 이번 작업에서 새 별칭을 추론·창작한 건 **0건**입니다.
- `tests/196a/test_196a_aliases_sync_and_coupon_patch.py` 가 다음을 검증합니다:
  - `validate_missions_sheet.validate_sheet()` 통과 · 52행 · 13필드 · `published` 52 · `slug`/별칭 중복 0 · PII 0
  - 기준 `source` 대비 비별칭 필드 무변경(스냅샷 해시 `tests/196a/expected_193a_aliases.json`) · 기존 별칭 순서 유지 · 추가 별칭 120개 1:1 일치
  - PR #346 TSV 가 저장소에 있으면 TSV 36행과 **1:1 완전 일치**까지 재검증(없으면 스냅샷으로 검증, 양쪽 모두 같은 sha256 기록)
  - 통합검색 엔진(`nextjs-app/src/lib/unified-search.ts`) 규칙을 이식한 적중 검증 — `비번`·`암호`·`패스워드` → 금고 7행 exact alias, `콘도르 보스` → `boss-bloodweeper-vulture`, `에버모어 비행선 보스` → `the-peak-airship`, `노스 처치 쿼터` → `lockbox-north-church`, `스패로우 포스트` → `lockbox-central-toroid` 등

## 3. Vercel 통합검색(`/api/search/unified`) 반영 방식

- 통합검색 서버 함수는 `data/game-data/silver-palace/missions.json` 의 `rows[]`(`status=published`)를 읽어 `aliases` 를 색인합니다 (`nextjs-app/src/lib/unified-search.ts` `buildSilverPalaceMissionItems` → `aliases: row.aliases + slug + next_action`). 그래서 이번 JSON 반영만으로 PR #346 별칭 120개가 통합검색 색인 대상이 됩니다.
- **PR #349(195-A) 병합 후 재빌드 시 자동 반영**: `nextjs-app/package.json` 의 `prebuild` 가 `node scripts/sync-search-data.mjs` 를 실행해 `../data/game-data/silver-palace/missions.json` 을 `nextjs-app/.generated-search-data/` 로 복사하고, `next.config.ts` 의 `outputFileTracingIncludes["/api/search/unified"]` 가 그 디렉터리를 서버리스 함수 번들에 포함합니다. 따라서 **이 PR + PR #349 가 병합되고 Vercel 이 재빌드되면** 120개 별칭이 추가 배포 없이 통합검색에 반영됩니다.
- 주의(정직): 지금 라이브(PR #349 미병합) 통합검색은 이전 `8개 소스 missing` 상태 그대로입니다. 실제 반영 확인은 PR #349 병합·Vercel 재빌드 후 `GET /api/search/unified?q=비번`·`?q=콘도르 보스` 로 합니다.
- 이번 PR 은 `nextjs-app/**` 무수정 → **PR #349 와 충돌 0%**.

## 4. 내일(2026-12-29 23:59 KST) 만료 쿠폰 `PJ2KEBRAYSRM` 전환 준비

- **아직 적용하지 않았습니다** — 쿠폰 SSOT(`site/static/js/nexa-shared-data.js`)는 12-28 현재 그대로이고 `PJ2KEBRAYSRM` 은 12-29 23:59:59 KST까지 활성 유지가 규칙입니다. `site/**` 는 196-A 수정 금지 영역입니다.
- 준비 문서: [`data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md`](../data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md)
- 1클릭 패치: [`data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff`](../data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff) — **2026-12-30 00:00 KST 이후** `git apply` (현재 기준 `git apply --check` 통과 · SSOT sha256 `c02c8470…` → `eb063335…`)
- 적용 후 검증: `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict` → **error 0**(활성 39 / 만료 38), 패치 전에는 `R3 genshin:PJ2KEBRAYSRM` error 1(exit 2)로 실측 확인.
- 파일명 충돌 0: PR #338 `data/codes/coupon-status-2026-12-28.json`·`README.md`, PR #346 `data/codes/coupon-year-end-checklist-2026-12-28.md` 와 다른 이름입니다.

## 5. 범위·한계

- `site/**`·`scripts/build.py`·`nextjs-app/**`·`.github/workflows/**`·`CHANGELOG.md`·`HANDOFF.md`·`dist/**` 무수정(빌드 후 `dist/**` HEAD 복원, 커밋 0건), 신규 운영 CLI 0 · 2단계(UGC/LFG) 0.
- **알려진 결합 스냅샷 1건(통합 시 함께 갱신 필요)**: `tests/121a/test_121a_missions_integrity_and_puzzles.py::test_alias_expansion_totals_and_bounds` 가 121-A 시점의 별칭 총수 `620`·범위 `[4,25]` 를 고정하고 있어, 이번에 별칭 120개를 더해 `740`·`[5,33]` 이 되면 이 테스트 1건만 실패합니다. 196-A 독점 수정 허용 영역 밖이라 수정하지 않았습니다. 통합 시 해당 두 줄을 `sum(lengths) == 740` · `[min(lengths), max(lengths)] == [5, 33]` 로 갱신하면 해소됩니다(모든 PR CI 는 pytest 를 돌리지 않으며 build·check_build·run_js_tests 는 통과).
- 운영 Google Sheets(`missions!A1:M53`)는 193-A 가 이미 TSV 로 정리한 영역이라 이번에 건드리지 않았습니다. 시트 경로와 정적 JSON 경로의 별칭이 이제 같습니다.
- 공식 쿠폰 페이지 실시간 재조회·신규 쿠폰 추가·추측 만료일 0건.
