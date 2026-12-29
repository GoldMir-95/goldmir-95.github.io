# 205-A — `10M1NTRNR` 만료 전환 준비 패치·검증 (2026-12-31 23:59:59 KST 만료 예정)

> **아직 적용하지 않았습니다.** 2026-12-29 11:40 KST 기준 쿠폰 SSOT(`site/static/js/nexa-shared-data.js`)의 `ACTIVE` 에 `10M1NTRNR` 이 그대로 남아 있습니다. 205-A 수정 금지 영역(`site/**`)이라 실제 전환은 **2027-01-01 00:00 KST 이후** `site/**` 담당 트랙이 이 패치로 바로 적용합니다.
>
> - 기준 커밋: `origin/source` `1521db2c30ba4bc7499f8d7cded5d9c5705265ed`
> - 준비 시각: **2026-12-29 11:40 KST** (`Asia/Seoul`)
> - 대상 SSOT: `site/static/js/nexa-shared-data.js` (sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` · 196-A 준비 시점과 동일 → 무변경)
> - 패치 파일: `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` (sha256 `e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a` · 현재 기준 `git apply --check` 통과)
> - 선행 패치: `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` (sha256 `1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb` · **2026-12-29 11:40 KST 재확인: 현재 SSOT 에 `git apply --check` 통과 · 아직 미적용** · 2026-12-30 00:00 KST 이후 적용 대기)
> - 적용 후 SSOT sha256(예상): 196-A+205-A 둘 다 적용 `2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f` · 205-A만 적용 `34755696e0506909063e48f4bf733af371463108429f82458fd5bb97f5e2dfad`
> - 같은 시각 별도 소유 문서: `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md` · `data/codes/coupon-year-end-checklist-2026-12-29.md` — 파일명 충돌 0 · **SSOT 무수정 확인**.

## 1. 왜 2027-01-01 00:00 KST 이후인가

- `10M1NTRNR` 은 포켓몬 챔피언스 `reported`(미검증) 코드, `expireDate`/`ends: "2026-12-31"`, 시각 미공지다. 날짜만 있는 코드는 **2026-12-31 23:59:59 KST까지 활성**으로 두는 규칙(`scripts/coupon_audit.py` · `scripts/coupon_pages.py` `classify_code`)이라 12-31 낮에 미리 만료로 옮기지 않습니다.
- 만료 전환 전(지금 상태) `coupon_audit.py --as-of "2027-01-01 00:00" --strict` 는 **error 2**(`R3 genshin:PJ2KEBRAYSRM` + `R3 pokemon:10M1NTRNR`)로 exit 2 — 이 패치(및 선행 196-A)를 적용하면 error 0 이 됩니다.
- 196-A 만 적용된 상태에서 2027-01-01 00:00 KST 는 **error 1**(`R3 pokemon:10M1NTRNR`) → 205-A 가 그 1건을 닫습니다.
- 12-29 23:59 기준 현재 상태는 error 0(만료 전 정상), 12-30 00:00 기준 현재 상태는 196-A 미적용 탓에 error 1(`R3 genshin:PJ2KEBRAYSRM`)입니다.

## 2. 1클릭 적용 (2027-01-01 00:00 KST 이후 · 저장소 루트에서)

```bash
# 0) 196-A(PJ2KEBRAYSRM)가 먼저 적용돼 있는지 확인 (2026-12-30 00:00 KST 이후 적용 대상)
grep -c '"code": "PJ2KEBRAYSRM".*"s": "dead"' site/static/js/nexa-shared-data.js
# → 1 이어야 함 (0 이면 196-A 패치를 먼저 적용)

# 1) 기준 파일이 그대로인지 확인 (196-A 적용 후 상태)
sha256sum site/static/js/nexa-shared-data.js
# → eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b
#   (196-A 미적용 상태라면 c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf)

# 2) 패치 적용
git apply data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff

# 3) 적용 직후 검증 (error 0 이어야 함)
python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --strict

# 4) 빌드·검증·배포 (site/** 담당 트랙 절차)
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
```

- 패치 내용(정확히 2줄 변경):
  - `ACTIVE` 의 `10M1NTRNR` 줄을 삭제
  - `EXPIRED` 배열에 같은 코드를 `"s": "dead"` 로 추가 — `expireDate`/`ends: "2026-12-31"` 유지, `note` 끝에 `· 2027-01-01 00:00 KST 만료 처리` 만 덧붙임 (보상·`src`·기존 note 원문 불변 · 미검증(`reported`) 표기는 `dead` 로만 바뀌고 `official` 승격 없음)
- **EXPIRED 삽입 위치**: 만료 목록 맨 위가 아니라 `AZHG3SKV31LU` 줄 바로 아래에 넣었습니다. 196-A 가 `AZHGG7H2ZQZS` 줄 바로 아래에 `PJ2KEBRAYSRM` 을 추가하기 때문에 205-A 도 맨 위에 넣으면 두 패치의 hunk 문맥이 서로 부딪힙니다(실측: 맨 위 삽입 시 196-A 뒤 `git apply` 실패). 위치를 한 칸 아래로 둔 덕분에 **196-A→205-A · 205-A→196-A 어느 순서로 적용해도 충돌 없이** 통과하며, 두 순서의 결과 sha256 은 같습니다(§3).
- 적용 후 예상: 활성 **38** / 만료 **39**, error **0** · warn 23 · info 4, `--strict` **exit 0**.
- 196-A 미적용 상태에서 205-A 만 적용하면 error 1 `R3 genshin:PJ2KEBRAYSRM` 이 남습니다 → 196-A 가 먼저 적용돼 있어야 최종 error 0 입니다.

## 3. 검증 시뮬레이션 실측 (SSOT 무수정 · 임시 사본)

| 기준 시각 (KST) | SSOT 상태 | 활성 / 만료 | error | warn | info | `--strict` | 주요 error |
|---|---|---:|---:|---:|---:|---|---|
| 2026-12-29 23:59 | 패치 전(현재) | 40 / 37 | 0 | 29 | 1 | exit 0 | — (만료 전 정상) |
| 2026-12-30 00:00 | 패치 전 | 40 / 37 | **1** | 28 | 3 | **exit 2** | `R3 genshin:PJ2KEBRAYSRM` |
| 2026-12-30 00:00 | 196-A만 | 39 / 38 | **0** | 28 | 3 | **exit 0** | — |
| 2026-12-31 23:59 | 196-A만 | 39 / 38 | 0 | 27 | 4 | exit 0 | — (만료 전 정상) |
| 2026-12-31 23:59 | 196-A+205-A | 38 / 39 | 0 | 25 | 4 | exit 0 | — |
| 2027-01-01 00:00 | 패치 전 | 40 / 37 | **2** | 23 | 4 | **exit 2** | `R3 genshin:PJ2KEBRAYSRM` · `R3 pokemon:10M1NTRNR` |
| 2027-01-01 00:00 | 205-A만 | 39 / 38 | **1** | 23 | 4 | **exit 2** | `R3 genshin:PJ2KEBRAYSRM` (196-A 미적용) |
| 2027-01-01 00:00 | 196-A만 | 39 / 38 | **1** | 23 | 4 | **exit 2** | `R3 pokemon:10M1NTRNR` |
| 2027-01-01 00:00 | **196-A+205-A** | **38 / 39** | **0** | 23 | 4 | **exit 0** | — |

- 두 패치 적용 순서 실측: 196-A→205-A 통과 · 205-A→196-A 통과 · 두 결과 sha256 동일 `2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f`.
- `scripts/coupon_audit.py` 는 `--data <path>` 로 다른 파일을 지정할 수 있어, 이 표는 원본 `site/**` 무수정 상태로 임시 사본에 diff 를 적용해 실측했습니다. `tests/205a/test_205a_guide_coupon_cleanup.py` 가 같은 시뮬레이션(패치 전 error 2 → 196-A+205-A 후 error 0 · 활성 38/만료 39 · strict exit 0)을 자동 검증합니다.
- 적용 후 `python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --json` 의 `dataset.active_total=38` · `expired_total=39` 로 확인해도 됩니다.

## 4. 기준 파일이 바뀌었을 때 (안전한 수동 절차)

2027-01-01 00:00 이전에 다른 작업으로 `site/static/js/nexa-shared-data.js` 가 바뀌어 sha256 이 달라졌다면 diff 를 강제 적용하지 말고 수동으로 옮깁니다.

1. `site/static/js/nexa-shared-data.js` 의 `var ACTIVE = [` 블록에서 `"code": "10M1NTRNR"` 줄을 찾습니다.
2. 그 줄에서 `"s": "reported"` → `"s": "dead"` 로 바꾸고, 줄 전체를 `var EXPIRED = [` 블록 안(예: `AZHG3SKV31LU` 줄 아래)으로 옮깁니다. 목록 중간이므로 **줄 끝에 쉼표(`,`)** 를 붙입니다. `expireDate`/`ends: "2026-12-31"` 는 유지하고 `note` 끝에 `· 2027-01-01 00:00 KST 만료 처리` 만 덧붙입니다.
3. 위 §2 의 3)~4) 검증 명령을 실행합니다.

## 5. 롤백

```bash
git checkout -- site/static/js/nexa-shared-data.js
# 또는 패치만 되돌리기:
git apply -R data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff
```

- 롤백하면 2027-01-01 00:00 이후에는 다시 `R3 pokemon:10M1NTRNR` error 1 상태로 돌아갑니다(배포 전 테스트 환경에서만 사용).

## 6. 범위·한계 (정직)

- **이번 205-A 에서는 `site/**` 무수정** — 실제 `ACTIVE→EXPIRED` 전환·운영 배포는 하지 않았습니다.
- 캘린더 `site/extra/calendar/index.html` 의 `k-code`(포켓몬 `10M1NTRNR` 만료 12-31) 문구는 별도 소유 파일이라 이 diff 에 포함하지 않았습니다. 같은 시점에 캘린더 담당 트랙이 문구를 정리합니다.
- 공식 사이트 재조회·공식 만료 공지 확인은 하지 않았습니다. SSOT 에 적힌 기존 출처(`https://www.serebii.net/pokemonchampions/serialcode.shtml`)와 만료일 표기만 그대로 옮깁니다. `10M1NTRNR` 은 `reported`(미검증) 상태를 유지한 채 `dead` 로만 옮깁니다.
- `VERIFIED_AT`(2026-12-21 16:00 KST)은 이 diff 에서 바꾸지 않았습니다. 실제 재확인 시각이 있을 때 별도로 갱신합니다.
- 이 패치는 196-A(`PJ2KEBRAYSRM`, 2026-12-30 00:00 KST 이후 적용)와 함께 적용돼야 2027-01-01 00:00 KST 기준 error 0 이 됩니다.
