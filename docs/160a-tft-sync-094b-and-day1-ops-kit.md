# 160-A — 자동 메타 094-B 근본 수리 · tests/149a_meta 동기화 호환 · 1일차 운영 킷 · 최종 병합 런북

- 작업: NEXA **160-A** (GitHub Issue #32 · **Draft PR #294**, base `source`)
- 기준 `source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`)
- 브랜치: `feat/160a-tft-sync-094b-day1-ops-kit`
- 상태: **Draft — 병합·운영 배포·구형 PR close 없음.** `.github/workflows/**` 무수정(문서 초안만), `dist/**` 미커밋.
- 무수정: `site/**` · `nextjs-app/**` · `overlay-app/ui/**` · `CHANGELOG.md` · `HANDOFF.md` · `data/tool-pages.json`(현재 값 유지, 자동 동기화 실행 시에만 갱신) · `docs/159a-vercel-supabase-sheets-seed/**` · `tests/159a/**`(PR #292 소유).

## 0. 산출물

| 구분 | 경로 |
|---|---|
| P0 094-B 근본 수리 | `scripts/sync_tft_meta.py` (no-op 판별 + `data/tool-pages.json` TFT 도구 `updated` 동기화) |
| 자동 동기화 워크플로 초안 | `docs/159a-auto-sync-meta.workflow.yml` (PR #292 기반 — `build.py --clean` + `check_build.py` 게이트 편입 · `data/tool-pages.json` add-paths · no-op gate `updated`) |
| tests/149a_meta 호환성 | `tests/149a_meta/test_149a_meta_deltas.py` (PR #291 버전 기반 — 스키마·불변식 / 고정 날짜 스냅샷 분리) |
| 1일차 운영 분석 쿼리팩 | `docs/160a-day1-ops-kit/analytics_day1.sql` |
| 런칭 스모크 체커 | `docs/160a-day1-ops-kit/day1_launch_verify.py` · `docs/160a-day1-ops-kit/README.md` |
| 최종 병합·정리 런북 | `docs/160a-release-merge-commands.md` |
| 회귀 테스트 | `tests/160a/test_160a_tft_sync_094b.py` · `test_160a_analytics_sql.py` · `test_160a_launch_verify.py` · `test_160a_docs_and_runbook.py` |

> PR #292(`docs/159a-auto-sync-meta.workflow.yml`)와 PR #291(`tests/149a_meta/test_149a_meta_deltas.py`)은 아직 `source` 에 병합되지 않아,
> 두 파일은 **각 PR 브랜치의 최신 버전을 base 로 가져와** 그 위에 160-A 변경을 얹었습니다.
> 병합 순서(`#288 → #287 → #289 → #290 → #291 → #292 → 160-A → 160-B → 160-C`)에서 #291·#292 가 먼저 들어가면 충돌 없이 병합됩니다.

---

## 1. [P0] 자동 메타 동기화 094-B 오류 근본 수리

### 원인 (PR #292 실측 재현)

`scripts/sync_tft_meta.py --write --update-hub` 가 `data/tft/meta.json` 의 `meta_checked` 와
`site/extra/tft/index.html` 의 `patch.checked` 를 오늘 날짜로 올리는데,
`data/tool-pages.json` 의 TFT 도구(`tft-item-combiner`, `hub: "tft"`) 의 `updated` 는
과거 날짜(예: `2026-12-26`)로 남는다. `scripts/check_build.py` 094-B 는
`tool["updated"] < patch["checked"]` 이면 오류를 낸다.

재현(합성 동기화 후 `tool-pages.json` 을 옛 날짜로 둔 경우):
```
오류: tft/item-combiner/index.html: updated(2026-12-26)가 패치 확인일(2026-12-27)보다 과거입니다 (094-B)
[check] 콘텐츠 페이지 123개 · HTML 162개 · 오류 1 · 경고 0
```

### 수정 내용 (`scripts/sync_tft_meta.py`)

1. **`sync_tool_pages_updated(checked)`** — `data/tool-pages.json` 에서 `hub == "tft"` 인 도구의 `updated` 를
   `meta_checked` 로 올린다(기존 값이 더 최신이면 뒤로 되돌리지 않음). 매니페스트 `updated_at` 도 함께 올린다.
   다른 허브 도구(`lol`·`genshin`·`pokemon` …)는 건드리지 않는다. 변경이 없으면 파일을 쓰지 않는다.
2. **`has_meaningful_meta_change(prev, new)`** — 직전 `data/tft/meta.json` 과 새 스냅샷을
   타임스탬프·상대시각·직전 대비 요약(`updated_at` `checked_at` `meta_checked` `meta_checked_before`
   `fetched_at` `guide_checked` `updated_text` `updated` `diff`)과 `audit.icon_urls`(별도 `--audit-links` 스텝 산출물)를
   뺀 값으로 비교한다.
3. `cmd_sync`: `--write --update-hub` 이고 **의미 있는 변경**일 때만 `sync_tool_pages_updated` 를 호출한다.
   타임스탬프만 바뀐 **no-op** 이면 `data/tool-pages.json` 을 건드리지 않는다(주석·요약에 `meaningful_change`,
   `tool_pages_updates` 추가, 텍스트 출력에 no-op 여부 표시).
4. `--write` 만(`--update-hub` 없이) 실행하면 허브 확인일이 안 올라가므로 `tool-pages.json` 도 건드리지 않는다.

### `docs/159a-auto-sync-meta.workflow.yml` (PR #292 초안 기반 보강)

- **게이트 편입**: `Verify pipeline contracts` 뒤에
  `Build static site (fresh dist — gitignored, not committed)` → `python3 scripts/build.py --clean`,
  `Verify built site (check_build.py — 094-B · tool pages · links)` → `python3 scripts/check_build.py`
  스텝을 추가하고 둘 다 `if: steps.gate.outputs.changed == 'true'` 로 PR 생성 전에 차단한다.
  (`dist` 는 gitignored · add-paths 에 넣지 않음 — 커밋되지 않는다.)
- **no-op gate `VOLATILE_KEYS` 에 `"updated"` 추가** — `data/tool-pages.json` 의 날짜만 바뀐 변동도 no-op 으로 원복.
- **add-paths** 에 `data/tool-pages.json` 추가, PR 본문 변경 파일·검토 포인트에 TFT 도구 `updated`/094-B 명시.
- YAML 파싱 OK · PR #292 의 `WorkflowDraftTests` 12개 전부 통과(로컬: `tests/159a` 원본 파일로 확인).

### 실측 결과

- 시뮬레이션(`work/nexa-160a` 복사본 · `--offline --write --update-hub --as-of 2026-12-27T09:00:00+09:00`):
  `meaningful_change=true` → `tft-item-combiner: updated 2026-12-26 → 2026-12-27` · `updated_at=2026-12-27`
  → `build.py --clean` + `check_build.py` **오류 0 · 경고 0**.
- 같은 데이터로 다시 실행(`--as-of 2026-12-28T09:00:00+09:00`): `meaningful_change=false` ·
  `tool_pages_updates=[]` · `data/tool-pages.json` **바이트 무변경** (확인일만 바뀐 no-op).
- OP.GG 캐시 지표를 바꾼 실행: `meaningful_change=true` · `stats_changes` 1건 · `tool-pages` `updated` 12-27 → 12-28.

---

## 2. [P1] `tests/149a_meta` 자동 메타 동기화 호환성 보강

`tests/149a_meta/test_149a_meta_deltas.py` 를 **스키마·불변식 검증**(항상 실행)과
**고정 날짜 스냅샷 검증**(2026-12-26 기준일 때만)으로 분리했다.

- **`TestMetaDeltaEngine` (불변식 · 동적)**
  - 저장본이 *스스로 기록한* 기준선(`baseline_status.<game>.previous_source`)으로 delta·trend·banner·changed_items 를 검증한다
    (디스크의 최신 스냅샷을 강제하지 않음 — 기준선 스냅샷 파일이 나중에 추가돼도 거짓 실패하지 않음).
  - TFT 항목: 현재 `data/tft/meta.json` 통계 · 기록된 직전 스냅샷 대비 `delta_place`·`delta_rank`·`delta_tier`·trend 규칙·changed_fields.
  - LoL 항목: 기준선 미사용(`previous_source=null`)이면 24명 `new`/`baseline_required` 엄격 유지,
    기준선 스냅샷이 기록돼 있으면 스냅샷 대비 delta·trend·changed 검증(둘 다 허용).
  - `--check` 계약: 저장본 == 재계산 결과면 0(OK), 저장본이 현재 입력보다 낡았으면 1(FAIL) — 상태에 따라 정직하게 검사.
  - `build_payload` 결정성(같은 시각 두 번 호출 동일) · 순위 규칙 · changed_items ↔ items 일치 · 기준선 경로·파일 실존.
- **`TestMetaDeltaPinned20261226` (고정 날짜)** — `banner.as_of == 2026-12-26T15:08:02+09:00` 일 때만 실행,
  기준일이 이동하면 `pytest.skip` (거짓 실패 방지). 12-26 의 정확한 수치(changed 11 · up 3/down 6 · draven A→S · morde S→A ·
  ahri ▼0.36 · qiyana 4→2위 · TFT 기준선 provenance `060659c`)를 검증.
- `test_patch_badge_mirrors_meta_deltas` 는 저장본의 `previous_source` 유무로 분기.
- PR #291 의 156-A LoL 기준선 호환(`test_header` 날짜 허용 등)은 그대로 유지.

검증:
- **기존 `source` 기준**: `pytest tests/149a_meta/` → **55 passed** (고정 날짜 4건 포함).
- **시뮬레이션 동기화 후 데이터 기준**(sync_tft_meta → compute_meta_deltas --write → build_overlay_bundle):
  `pytest tests/149a_meta/` → **51 passed · 4 skipped** (고정 날짜 클래스만 skip) · `compute_meta_deltas.py --check` OK.
- 참고: `source` 기준 `compute_meta_deltas.py --check` 는 기존부터 FAIL 상태다(LoL 스냅샷 `lol-2026-12-26.json` 이 나중에 추가돼
  저장본의 `previous_lol` 이 null). 이는 PR #291(158-A)이 재생성으로 해소하며, 160-A 테스트는 그 상태에서도 통과한다.

---

## 3. [P1] 실서비스 런칭 1일차 운영 분석 킷 — `docs/160a-day1-ops-kit/`

### `analytics_day1.sql` (SELECT 1문 · Supabase SQL Editor 복사·실행)

- 원천: 실제 마이그레이션 `nextjs-app/supabase/migrations/001_init_production.sql` 의
  `public.page_views` · `public.search_events` 만 참조(테이블 2개 · 모든 별칭 컬럼 참조가 스키마 컬럼에 실존 — pglast AST 대조).
- 출력: 한 결과표 `section` · `row_no` · `data jsonb` 로 5종 —
  `1_daily_uv_pv` · `2_referrer_channels`(google·naver·dcinside·arca_live·direct·utm + internal·other 8행) ·
  `3_top_guides`(TOP 20) · `4_zero_result_queries`(TOP 20) · `5_research_rate_cohort`(지표 9행 + `verdict`).
- 기준일: `params` CTE 한 줄 `(now() at time zone 'Asia/Seoul')::date` — `$1` 바인딩 없이 그대로 실행.
- **모바일 비중**: `public.page_views` 에 기기·뷰포트 컬럼이 없다(IP·UA 미저장 원칙) → 값을 지어내지 않고
  `mobile_share_pct: null` + `mobile_note` 로 표기. 측정하려면 최소 컬럼(예: `is_mobile boolean`) 추가와
  스키마·개인정보처리방침 검토가 선행돼야 한다(별도 결정 사항 — README 에 명시).
- **200명 / 15% 해석**: `first_search_browsers >= 200` PASS(199 FAIL), `researched_rate_pct >= 15.0` PASS(14.9 FAIL),
  분모 0·관찰 미완료 → `PENDING_DATA`. 런칭 1일차에는 관찰 완료 브라우저가 없어 `PENDING_DATA` 가 정상임을 주석으로 명시.
- pglast 검증: `parse_sql` → **1 Statement · SelectStmt** · 쓰기 토큰 0.

### `day1_launch_verify.py` (7경로 스모크 체커)

- `--url https://...` 로 `/robots.txt` · `/sitemap.xml` · `/api/health` · `/ko/` · `/silver-palace/` · `/tft/` · `/lol/`
  을 **병렬(ThreadPool 7)** 로 점검, `--timeout`(기본 **10초** 전체 예산) · `--json` · `--user-agent`.
- HTTP 200 · `<title>` · meta description · canonical(절대 URL · 같은 경로) · `og:url`=`canonical` · `og:title` ·
  `og:image` · `<html lang>` · JSON-LD(schema.org `@context` + `@type`/`@graph`, 파싱 성공) ·
  PII/비밀값 미노출(이메일 — 공개 제보 주소 `goldmir100@gmail.com` 만 허용 — · 휴대폰/유선 전화 · 주민등록번호 · 카드번호 · JWT · 비밀키).
- 종료 코드 0/1/2 · 리포트에 PII 원문 재출력 없음(마스킹). 실제 `dist/` 4허브 HTML 로 로컬 서버 점검 → 7/7 PASS(0.08초).
- `README.md`: 운영자 실행 가이드(쿼리팩 실행법 · 섹션별 data 키 · 모바일 비중 한계 · KPI 해석 · 스모크 체커 옵션/종료 코드/한계).

---

## 4. [P1] 최종 릴리스 병합 · 구형 PR 정리 원샷 런북 — `docs/160a-release-merge-commands.md`

- 2026-12-27 16:22 KST `gh pr list --state open --limit 200` 실측 **열린 PR 61건** 전부를 분류(부록 A 표 61행).
  - A. `source` 반영 완료 close 후보 **32** (`#252`~`#281`·`#284`·`#286`)
  - B. 구 통합 사이클 stale close 후보 **22** (`integration/026-home-tools` 21 + `#129`)
  - C. 유효 최신 PR **6** (`#287` `#288` `#289` `#290` `#291` `#292`)
  - D. 158-A 대체 superseded close 후보 **1** (`#283`) — 합계 32+22+6+1 = 61
- 최종 병합 순서: **`#288 → #287 → #289 → #290 → #291 → #292 → 160-A → 160-B → 160-C`** + PR 별 선행 조건·병합 후 확인.
- **PR #287 충돌 해소 가이드**: `d6fb7c82` 위에 `07fb5a41` cherry-pick 실측 → `calendar`·`feed` 자동 병합,
  **`site/static/css/tool-pages.css` 1파일만 CONFLICT**(HEAD 최신 블록 유지 + `#287` 의 `.tc { min-height: 380px; contain: layout style; }` 2줄 덧붙임).
  `--allow-unrelated-histories` merge 금지(전 파일 add/add) · cherry-pick/`rebase --onto` + `force-with-lease` 절차.
- 병합(`gh pr ready` + `gh pr merge --merge`)·구형 close(A·B·D군 `gh pr close`) 명령과 사유 코멘트 전문.
  **전부 미실행** — 사용자 승인 후에만.

---

## 5. 검증 결과

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | OK (HTML 162) |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | OK (`모든 스크립트 동작 확인`) |
| `python3 -m pytest tests/160a/ tests/149a_meta/ -q` | **111 passed** (source 기준) |
| `python3 scripts/sync_tft_meta.py --check` | OK |
| 시뮬레이션 동기화 후(복사본): build → check_build | **오류 0 · 경고 0** (094-B 해소 확인) |
| 시뮬레이션 동기화 후: `pytest tests/160a tests/149a_meta` | **107 passed · 4 skipped** (149a_meta 고정 날짜 4건만 skip) |
| PR #291 재생성 델타 기준: `pytest tests/149a_meta` | **55 passed** · `compute_meta_deltas.py --check` OK |
| 시뮬레이션 동기화 후: `compute_meta_deltas.py --check` · `build_overlay_bundle.py --check` | OK |
| `docs/159a-auto-sync-meta.workflow.yml` YAML 파싱 · PR #292 WorkflowDraftTests 12건 | 통과 |
| 로컬 HTTP 목 서버 스모크 테스트(정상/404/PII/비밀값/메타 누락/타임아웃/사용법 오류) | 전부 통과 |

`dist/**` 는 검증 후 HEAD 로 원복하며 커밋하지 않는다.

---

## 6. 주의사항 · 남은 결정

- **모바일 비중**: 현재 스키마(`page_views`/`search_events`)에 기기·뷰포트 컬럼이 없어 측정 불가(쿼리팩은 `null` + 이유 표기).
  측정하려면 최소 컬럼 추가 + 스키마·개인정보처리방침·동의 검토가 필요하다 — **사용자 결정 사항**.
- **워크플로 설치**: `.github/workflows/**` 는 커밋하지 않았다. `docs/159a-auto-sync-meta.workflow.yml` 내용을 GitHub 웹에서
  `.github/workflows/auto-sync-meta.yml` 로 붙여넣어야 자동 동기화가 돈다(App 에 `workflows` 권한 없음).
- **운영 DB**: `001_init_production.sql` → `analytics_day1.sql` 실행은 Supabase SQL Editor 에서 운영자 승인 후.
- `compute_meta_deltas.py --check` 는 `source` 기준 기존 FAIL(PR #291 이 재생성으로 해소). 160-A 테스트는 두 상태 모두 통과한다.
- 160-A 는 `tests/149a_meta/test_149a_meta_deltas.py`(#291) · `docs/159a-auto-sync-meta.workflow.yml`(#292) 위에 얹었으므로
  병합 순서가 `#291 · #292 → 160-A` 여야 한다.
