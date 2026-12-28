# [196-C] PR #349 포함 4-PR Batch-2 최종 결합 게이트 & 병합 실행 가이드

- **기준 `source` SHA**: `870a7da` (`870a7dadf58d3035704d613a2ed3777e74f6f070`)
- **결합 검증 대상 (임시 병합 `3efb0f6`)**:
  - **PR #347** (`192-B`, `84a1c72` — `#338 + #341 + #342` 통합 + `194-B` `/ko/` 장르 탭 `44px` & `/codes/` `nexa:codes:used` 영속 저장 포함)
  - **PR #345** (`194-A`, `5836258`) — Day 1~7 카드 · 5대 허브 CTR 감사 · ANANTA 시트 헤더
  - **PR #346** (`193-A`, `c18cc56`) — 191-A 라이브 감사 · 실버 팰리스 별칭 120개 TSV · 연말 쿠폰 체크리스트 · SEO CTR 30 URL
  - **PR #349** (`195-A`, `48df1d7`) — Vercel `/api/search/unified` 8개 소스 `missing` 근본 수리 (`prebuild` + `outputFileTracingIncludes`)
- **근거 JSON**: `reports/196c-batch2-final-evidence.json`
- **최종 판정**:
  - **Batch-2A+ (`PR #347 → #345 → #346 → #349`)**: **✅ READY** (겹침 `0/0/0/0/0/0` · 충돌 `0` · 코드 실패 `0` · `check_build 0/0` · `verify_images 0/0` · **모바일 원핸드 8/8 PASS** · **`nexa:codes:used` 영속 저장 PASS** · 9뷰포트 × 3 **9/9 PASS**)
  - **대기 트랙**: 뮤즈 `195-B` (5대 허브 CTR 메타 교체 + `/ko/` `[data-home-codes-badge]` DOM 마운트 + 3줄 복사 통일) · 피클 `196-A` (`missions.json` 별칭 120개 정적 JSON 동기화)

---

## 1. 4-PR 결합 게이트 결과 (`870a7da + #347 + #345 + #346 + #349`, `3efb0f6`)

| 검증 항목 | 결과 | 비고 |
|---|---|---|
| 6쌍 파일 중복 (`#349/#347/#345/#346`) | **`0 / 0 / 0 / 0 / 0 / 0`** | 완전 분리 |
| Dry-run 병합 충돌 | **`0`건** | `ort` 전략 클린 머지 |
| `scripts/build.py --clean` / `scripts/check_build.py` | **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** | — |
| `tests/run_js_tests.py` / `tests/verify_images.py` | **통과 / 오류 0 · 경고 0** | — |
| `node nextjs-app/scripts/sync-search-data.mjs` | **✅ 필수 6/6 · 선택 1/2 · skip 1(`lol/duo-synergy.json`)** | `manifest.json` `ok: true` (`files_count: 7`) |
| `pytest tests/195a/` | **`16 passed, 1 skipped`** | 1건 skip: VM 내 `.next` 빌드 산출물 미존재 |
| `pytest` 11개 스위트 전체 | **`166 passed, 2 skipped, 8 subtests`** | 코드 실패 `0`건 (`175a` 5 failed + `194a` 8 errors 전부 본 VM `pglast` 미설치) |
| `tests/194b/test_194b_genre_touch_codes_used.py` | **PASS (`194b ok`)** | PR #347(`84a1c72`) 포함 |
| `tests/191b/test_191b_upcoming_empty_rooms.py` | **`120 passed, 0 failed`** | 독립 스크립트 |
| `tests/188b` / `tests/189b` / `test_189b_arc_mobile_height.py` | **`6/6` / `9/9` / `0 failures`** | 비회귀 |
| `auto_refresh_stale_hubs.py --dry-run` / `audit_seo_schema_rich.py` | **`silver-palace` `fresh` (`2026-12-28`, `age=0`, `due=false`) / `pass 0/0`** | — |
| 로컬 Playwright 9뷰포트 × 3회 | **9/9 PASS** | `max_cls: 0.0874`(`/lol/@1280` 간헐 1회, 나머지 `<= 0.0374`) · `max_lcp: 688ms` · `ovf <= 0px` · 자사 `console.error 0` · `pageerror 0` |
| `191-B` E2E (`empty_rooms` / `silver_basis` / `my_sync`) | **6/6 PASS / OK / 3/3 PASS** | `pageerror 0` |

---

## 2. PR #349 (`195-A`) 교차 확인 & Vercel Preview 실측 메모

- **`sync-search-data.mjs` 실실행**: `nextjs-app/.generated-search-data/`에 필수 6개 + 선택 1개(`attributes.json`) 복사 완료, 없는 선택 파일 `lol/duo-synergy.json` 정직 skip, `manifest.json` 생성(`ok: true`, `files_count: 7`) 확인.
- **Vercel Preview URL 직접 프로브**:
  - URL: `https://goldmir-95-github-io-git-feat-195a-vercel-uni-93a4bb-goldmir-95.vercel.app/api/search/unified?q=ㅅㄱㅌ`
  - 결과: 본 원격 VM 샌드박스에서 `curl: (6) Could not resolve host` (프로덕션 `goldmir-95-github-io.vercel.app`는 도달 가능하나 branch preview 별칭 호스트는 DNS 미해석 — **허위 성공 보고 없음**).
  - 프로덕션 배포 직후 아래 1줄로 `7/8 ok` 및 `X-Search-Items: 273` 최종 확정:
    ```bash
    curl -sS -D - "https://goldmir-95-github-io.vercel.app/api/search/unified?q=%E3%85%85%E3%84%B1%E3%85%8C"
    ```

---

## 3. 핵심 4종 최종 상태표 (`3efb0f6` 실측)

| # | 핵심 검증 항목 | 실측 결과 | 상태 |
|---|---|---|---|
| **1** | `/api/search/unified` (`PR #349`) | `sync-search-data.mjs` 6/6+1/2 OK · `tests/195a` `16 passed, 1 skipped` (Preview 별칭 DNS 미해석 → 프로덕션 재배포 후 `7/8 ok` 확인 필요) | **⚠️ 배포 후 확정** |
| **2** | 모바일 `390×844` 8페이지 원핸드 | **8/8 페이지 `font-size < 16px`: `0`건 · `< 44px` 버튼: `0`건 (`minBtnH: 44px`)** · `ovf <= 0px` | **✅ PASS (해소!)** |
| **3** | `/codes/` 복사 → `nexa:codes:used` → `/ko/` 배지 | **`nexa:codes:used` 영속 저장 PASS** (`{"genshin:PJ2KEBRAYSRM":true}` 새로고침 유지). 단, **`/ko/` DOM에 `[data-home-codes-badge]` 엘리먼트가 없어** `hub.js syncCodesBadge()`가 조기 반환함 | **⚠️ 배지 마운트만 `195-B` 대기** |
| **4** | 만료 `SILVERPALACE1214` 0건 & 9뷰포트 | `silver-palace` **`SILVERPALACE1214=True` · `desc_trunc=True`**, `lol` **`title(65)` · `desc_trunc=True`** / 9뷰포트 **9/9 PASS** (`max_cls: 0.0874`) | **⚠️ 메타만 `195-B` 대기 / 9VP PASS** |

---

## 4. 운영자 승인 시 Batch-2A+ 즉시 병합 명령 (충돌 0 순서)

```bash
# 권장 순서 (PR #347이 #338+#341+#342 통합 및 194-B 장르 탭/쿠폰 영속 저장 포함)
git fetch origin source pull/347/head:pr-347 pull/345/head:pr-345 pull/346/head:pr-346 pull/349/head:pr-349
git checkout source && git merge --ff-only origin/source
git merge --no-ff pr-347 -m "Merge pull request #347 (192-B: #338+#341+#342+194B)"
git merge --no-ff pr-345 -m "Merge pull request #345 (194-A)"
git merge --no-ff pr-346 -m "Merge pull request #346 (193-A)"
git merge --no-ff pr-349 -m "Merge pull request #349 (195-A: Vercel unified search bundle)"
git push origin source

# 소유권 엄격 폴백 (PR #342의 scripts/build.py·data/** 보류 시):
# #338 -> #341 -> #345 -> #346 -> #349

# 배포 후 프로덕션 확인 (GitHub Actions + Vercel Deploy 완료 후)
for p in /ko/ /silver-palace/ /lol/ /tft/ /pokemon/ /arc-raiders/ /codes/; do
  curl -s -o /dev/null -w "$p %{http_code}\n" "https://goldmir-95.github.io$p"
done
curl -sS -D - "https://goldmir-95-github-io.vercel.app/api/search/unified?q=%E3%85%85%E3%84%B1%E3%85%8C"
```

### 병합 후 정리(close) 대상 구형·중복 PR
- `#347`에 흡수됨: **`#338`, `#341`, `#342`**
- 대체된 과거 QA Draft PR: **`#333`, `#335`, `#337`, `#339`, `#340`, `#343`, `#344`, `#348`**

---

## 5. 재현 명령

```bash
python3 -m unittest discover -s tests/196c -v
/opt/pipx/bin/pytest tests/196c/ -v
```
