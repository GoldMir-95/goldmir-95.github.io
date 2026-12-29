# 201-A — 연말·신년 쿠폰 만료 정리 체크리스트 갱신 (2026-12-29 09:23 KST)

> **SSOT 는 이 파일이 아닙니다.** 운영 쿠폰의 단일 진실 공급원은 `site/static/js/nexa-shared-data.js` 하나입니다. 이 문서는 **읽기 전용 감사·체크리스트 갱신본**이며 `site/**` 는 201-A 수정 금지 영역이라 **SSOT·운영 화면은 수정하지 않았습니다.** `PJ2KEBRAYSRM` 은 2026-12-29 09:23 KST 현재 **아직 유효**하므로 `EXPIRED` 로 옮기지 않았습니다.
>
> - 기준 커밋: `origin/source` `308c9b5dfe7c60a6a25186f65b6aec64d905e198`
> - 기준 시각: **2026-12-29 09:23 KST** (`Asia/Seoul`)
> - SSOT 실측: `site/static/js/nexa-shared-data.js` · `VERIFIED_AT 2026-12-21 16:00 KST` · sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` (**2026-12-28 18:10 스냅샷과 동일 → 무변경**)
> - 감사 명령: `python3 scripts/coupon_audit.py --as-of "2026-12-29 09:23"` · `--strict` · `--json`
> - 이전 체크리스트(기록 보존): `data/codes/coupon-year-end-checklist-2026-12-28.md` (2026-12-28 18:10 KST · 활성 40 / 만료 37)
> - 공식 사이트 실시간 재조회는 이번 작업에서 하지 않았습니다(외부 요청 0 · SSOT 에 기록된 공식 출처 URL·메모만 대조). **official 승격 0건 · 허위 쿠폰 추가 0건 · 추측 만료일 0건.**

## 1. 오늘 판정 — `PJ2KEBRAYSRM` 은 아직 유효 (조기 EXPIRED 금지)

| 항목 | 실측·기준 |
|---|---|
| 코드 | 원신 `PJ2KEBRAYSRM` (`official` · 원석 60 · 모험가의 경험 5) |
| 공식 출처 | `https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM` (10-23 공식 게시 · 추적기 기록) |
| 공식 만료 기준 | **2026-12-29 (시각 미공지)** — 공식 만료 공지 없음 · 추적기 다수 12-29, 일부 12-30 표기 |
| 저장소가 쓰는 기준 시각 | 날짜만 있는 코드(`ends: "2026-12-29"`)는 `scripts/coupon_pages.py` 규칙상 **2026-12-29 23:59:59 KST** 까지 활성 (`datetime(y, mo, d, 23, 59, 59, tzinfo=KST)`) |
| 2026-12-29 09:23 KST 현재 | **D-0 · 만료 전 = 아직 유효** → `ACTIVE` 유지, `EXPIRED` 로 옮기지 않는다 |
| SSOT 상태 | `ACTIVE` 에 잔존 · `EXPIRED` 에 없음 · sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` (무수정) |

- **결론**: 12-29 낮에 미리 `EXPIRED` 로 내리면 안 됩니다. 전환 시각은 **2026-12-30 00:00 KST 이후**입니다.
- `coupon_audit.py --as-of "2026-12-29 09:23" --strict` 실측: **error 0** · warn 29 · info 1 · 활성 40 / 만료 37. `R5 genshin:PJ2KEBRAYSRM — D-0 만료 임박(긴급) · 2026-12-29` 는 경고(warn)일 뿐 error 가 아닙니다.

## 2. 시뮬레이션 실측 (`--strict` · SSOT 무수정 상태)

| 기준 시각 (KST) | 활성 / 만료 | error | warn | info | `--strict` | 주요 error |
|---|---|---:|---:|---:|---|---|
| 2026-12-29 09:23 (현재) | 40 / 37 | **0** | 29 | 1 | exit 0 | — (`R5` PJ2KEBRAYSRM D-0 · 10M1NTRNR D-2) |
| 2026-12-29 23:59 | 40 / 37 | **0** | 29 | 1 | exit 0 | — (당일 끝까지 유효) |
| 2026-12-30 00:00 | 40 / 37 | **1** | 28 | 3 | **exit 2** | `R3 genshin:PJ2KEBRAYSRM — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-29)` |
| 2026-12-30 00:00 (196-A 패치 적용 후) | **39 / 38** | **0** | 28 | 3 | **exit 0** | — |
| 2026-12-31 23:59 (196-A 패치 적용 후) | 39 / 38 | **0** | 27 | 4 | exit 0 | — |
| 2027-01-01 00:00 (196-A 패치 적용 후) | 39 / 38 | **1** | 23 | 4 | **exit 2** | `R3 pokemon:10M1NTRNR — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-31)` |

→ 위 표대로 **2026-12-30 00:00 KST 직후 `PJ2KEBRAYSRM`**, 그리고 **2027-01-01 00:00 KST 이후 `10M1NTRNR`** 을 각각 `EXPIRED` 로 옮기면 각 시점 error 0 이 유지됩니다.

## 3. 기존 196-A 전환 패치 정합성 점검 (2026-12-29 09:23 KST 재검증)

| 항목 | 값 / 결과 |
|---|---|
| 패치 문서 | `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md` |
| 패치 diff | `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` |
| SSOT 기준 sha256 | `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` (196-A 준비 시점과 동일 → **재검증 불필요·유효**) |
| diff sha256 | `1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb` (196-A 준비 시점과 동일) |
| `git apply --check` | **통과** (저장소 `site/**` 무수정 상태 · dry-run only) |
| 임시 사본 적용 후 SSOT sha256 | `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` (196-A 예상값과 일치) |
| 적용 후 감사 (2026-12-30 00:00) | **error 0** · 활성 **39 / 38** · `expired_overdue` 0 · R4 0 · `--strict` exit 0 |
| diff 변경 줄 | 정확히 2줄 (`ACTIVE` 의 `PJ2KEBRAYSRM` 1줄 삭제 + `EXPIRED` 맨 위 `s: "dead"` 1줄 추가 · `expireDate`/`ends: "2026-12-29"`·보상·`src` 유지) |

- **아직 적용하지 않았습니다.** 적용 시각은 **2026-12-30 00:00 KST 이후**이며 `site/**` 수정 권한이 있는 트랙이 196-A 패치 문서 §2 절차대로 적용합니다.
- 적용 명령(요약): `sha256sum site/static/js/nexa-shared-data.js` 확인 → `git apply data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` → `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict` (error 0) → `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py`.

## 4. `10M1NTRNR` (포켓몬 챔피언스 · reported · 2026-12-31) 메모

- 상태: `s: "reported"`(미검증) · `expireDate`/`ends: "2026-12-31"` (시각 미공지) · 100 퀵 쿠폰 · 공식 홈페이지·공지 원문 확인 불가(비공식 출처 Serebii 등 · 일부 12-30 표기) → **`official` 로 올리지 않습니다.**
- 저장소 규칙상 **2026-12-31 23:59:59 KST 까지 활성** → `EXPIRED` 전환은 **2027-01-01 00:00 KST 이후** (`s: "dead"`, `ends: "2026-12-31"` 유지, 미검증 표기 그대로).
- 2026-12-29 09:23 현재 D-2 (`R5 pokemon:10M1NTRNR — D-2 만료 임박(긴급)` warn) · **196-A 패치 대상이 아님**.
- 196-A 패치 적용 후 시뮬레이션 실측: `2026-12-31 23:59` → error 0(exit 0) · `2027-01-01 00:00` → **error 1** `R3 pokemon:10M1NTRNR`(exit 2). 12-31 밤에 같은 방식(임시 사본 `git apply` → 2027-01-01 00:00 감사 error 0 확인)의 1클릭 전환 패치를 준비하면 됩니다.
- 같은 시점 캘린더 `k-code`(`site/extra/calendar/index.html`) 문구 정리도 별도 소유 트랙에서 처리합니다.

## 5. 다음 만료(참고 · 변경 없음)

- **2027-01-17 00:00 KST 이후** `TSARITSASCALLTOARMS` (원신 · official · `2027-01-16T00:59`) → `EXPIRED` 이동.
- **2027-02-13 00:00 KST 이후** `YSUQJBOHAYII` (원신 · reported · `2027-02-12`) → `EXPIRED` 이동(미검증 유지).
- `VERIFIED_AT 2026-12-21 16:00 KST` 는 2026-12-29 기준 **8일 경과**(`STALE_DAYS=7` 관례) → 다음 쿠폰 갱신 때 실제 재확인 시각으로 갱신.

## 6. 범위·한계 (정직)

- 이번 201-A 에서 **`site/**` 무수정** — 실제 `ACTIVE→EXPIRED` 전환·운영 배포·공식 사이트 재조회는 실행하지 않았습니다.
- 196-A diff·패치 문서는 내용 변경 없음(sha256 동일). 201-A 는 정합성 재검증 결과와 12-29 기준 체크리스트만 추가했습니다.
- 모든 수치는 `scripts/coupon_audit.py` 실측(09:23 · 23:59 · 12-30 00:00 · 12-31 23:59 · 2027-01-01 00:00 KST)과 SSOT sha256 대조에서 나왔습니다.
