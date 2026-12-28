# [195-C] Batch-2 최종 결합 게이트 · `190-C` PII `202` 정합 · 병합 실행 가이드

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **근거 JSON**: `reports/195c-batch2-final-evidence.json`
- **최종 판정**:
  - **`tests/190c/test_190c_vercel_live_audit.py` PII `202` 정합 (PR #339 `acdd9b5`)**: **✅ PASS** (라이브 Vercel 대상 **3/3 OK**)
  - **Batch-2A (`PR #347 + PR #345 + PR #346`, 임시 병합 `ce6db03`)**: **✅ READY** (겹침 `0` · 충돌 `0` · `pytest` 실패 `0` · `check_build` `0/0` · `verify_images` `0/0` · 9뷰포트 × 3 **9/9 PASS**)
    - *단, PR #347에는 PR #342의 `scripts/build.py`·`data/**` 수정이 포함되므로, 소유권 엄격 적용이 필요하면 `#338 → #341 → #345 → #346` 폴백 사용.*
  - **Batch-2B (`195-A` 피클 + `195-B` 뮤즈)**: **⏳ PR 미개설** (아래 4대 핵심 기준선 실측값 확보 완료 — 개설 즉시 재검증)

---

## 1. `tests/190c/test_190c_vercel_live_audit.py` PII `202` 정합 완료

- `POST /api/events/search` PII 3종(`email`·`phone`·`url`)은 서버 설계상 `HTTP 202` (`pii_blocked: true, stored: false, zero_result_query: null`)를 반환한다.
- PR #339 브랜치(`acdd9b5`) 및 본 `195-C` Draft PR에 동일 수정을 반영했다.
- 실서버 검증 결과: `NEXA_RUN_VERCEL_LIVE=1 python3 -m unittest tests/190c/test_190c_vercel_live_audit.py -v` → **`Ran 3 tests · OK`**.

---

## 2. Batch-2A 결합 게이트 (`870a7da + PR #347 + PR #345 + PR #346`, `ce6db03`)

| 검증 항목 | 결과 | 비고 |
|---|---|---|
| 파일 중복 (`#347∩#345` / `#347∩#346` / `#345∩#346`) | **`0 / 0 / 0`** | 완전 분리 |
| Dry-run 병합 충돌 (`#347 → #345 → #346`) | **`0`건** | PR #347이 `#338+#341+#342` 의미 충돌 해소 완료 |
| `scripts/build.py --clean` / `scripts/check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** | — |
| `tests/run_js_tests.py` / `tests/verify_images.py` | **통과 / 오류 0 · 경고 0** | — |
| `pytest 189a/190a/190b/191a/191b/192b/193a/194a` | **`76 passed, 0 failed, 8 subtests`** | `TestPlaybookSql` 8건은 본 VM에 `pglast` 미설치로 환경 `ERROR` (`empty_rooms.py`는 단독 실행) |
| `python3 tests/191b/test_191b_upcoming_empty_rooms.py` | **`120 passed, 0 failed`** | 독립 스크립트 |
| `tests/188b` / `tests/189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** | 비회귀 |
| `auto_refresh_stale_hubs.py --dry-run` / `audit_seo_schema_rich.py` | **`silver-palace` `fresh` (`2026-12-28`, `age=0`, `due=false`) / `pass 0/0`** | — |
| 로컬 Playwright 9뷰포트 × 3회 | **9/9 PASS** | `max_cls: 0.0483` · `max_lcp: 600ms` · `ovf <= 0px` · 자사 `console.error 0` · `pageerror 0` |
| `191-B` E2E (`empty_rooms` / `silver_basis` / `my_sync`) | **6/6 PASS / OK / 3/3 PASS** | `pageerror 0` |

---

## 3. `195-C` 핵심 실측 4종 상태표 (Batch-2A 기준선 vs `195-A`/`195-B` 목표)

| # | 핵심 실측 항목 | 현재 실측값 (`ce6db03` / 라이브 Vercel) | 상태 | 담당 |
|---|---|---|---|---|
| **1** | Vercel `/api/search/unified?q=ㅅㄱㅌ` | `total: 0`, **`sources missing: 8 / 8`** (`nextjs-app/` 내 `../data/**` 미번들) | ⏳ 대기 | 피클 `195-A` |
| **2** | 모바일 `390×844` 8페이지 원핸드 감사 | `font-size < 16px`: **`0`건 (8/8)** · `< 44px` 버튼: **`/ko/` 장르 탭 5개 (`32px`)만 잔존** (나머지 7페이지 `0`건) | ⏳ 대기 | 뮤즈 `195-B` |
| **3** | `/codes/` 쿠폰 복사 영속 저장 & `/ko/` 미복사 카운트 | `PJ2KEBRAYSRM` 클릭 시 `.is-copied`만 표시, **`nexa:codes:used` 미저장 (`null`)**, `/ko/` 미복사 스트립 `false` (MY NEXA `/my/` 동기화 E2E는 **3/3 PASS**) | ⏳ 대기 | 뮤즈 `195-B` |
| **4** | 5대 허브 CTR 메타 (`SILVERPALACE1214` · `…` 잘림) & 9뷰포트 | `silver-palace` **`SILVERPALACE1214=True` · `desc(156, trunc=True)`**, `lol` **`title(65)` · `desc(160, trunc=True)`**, `tft/pokemon/arc-raiders` `trunc=False` · **9뷰포트 9/9 PASS** | ⏳ 메타 대기 / 9VP PASS | 뮤즈 `195-B` |

> *참고: 본 원격 VM에는 `nextjs-app/node_modules`가 없어 로컬 `npm run build` / `npm run start` 검증은 실행하지 않았음(`195-A` PR 합류 후 실서버 또는 CI에서 재검증).*

---

## 4. 운영자 승인 시 Batch-2A 즉시 병합 명령 (충돌 0 순서)

```bash
# 권장 (PR #347이 #338+#341+#342 통합 및 test_191b_silver_basis_date.py 충돌 해소 완료)
git fetch origin source pull/347/head:pr-347 pull/345/head:pr-345 pull/346/head:pr-346
git checkout source && git merge --ff-only origin/source
git merge --no-ff pr-347 -m "Merge pull request #347 (192-B: #338+#341+#342)"
git merge --no-ff pr-345 -m "Merge pull request #345 (194-A)"
git merge --no-ff pr-346 -m "Merge pull request #346 (193-A)"
git push origin source

# 소유권 엄격 폴백 (PR #342의 scripts/build.py·data/** 보류 시)
# #338 -> #341 -> #345 -> #346 순서로 병합
```

### 병합 후 정리(close) 대상 구형·중복 PR 목록
- `#347`에 흡수되는 PR: **`#338`, `#341`, `#342`**
- 역할 완료·대체된 과거 QA Draft PR: **`#333`, `#335`, `#337`, `#340`, `#343`, `#344`**

---

## 5. 재현 명령

```bash
# 190-C PII 202 정합 (라이브 포함)
NEXA_RUN_VERCEL_LIVE=1 python3 -m unittest tests/190c/test_190c_vercel_live_audit.py -v

# 195-C 계약 검증
python3 -m unittest discover -s tests/195c -v
/opt/pipx/bin/pytest tests/190c/ tests/195c/ -v
```
