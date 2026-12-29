# 196-A — `PJ2KEBRAYSRM` 만료 전환 준비 패치·검증 (2026-12-29 23:59 KST 만료 예정)

> **아직 적용하지 않았습니다.** 2026-12-28 21:06 KST 기준 쿠폰 SSOT(`site/static/js/nexa-shared-data.js`)의 `ACTIVE` 에 `PJ2KEBRAYSRM` 이 그대로 남아 있습니다. 196-A 수정 금지 영역(`site/**`)이라 실제 전환은 **2026-12-30 00:00 KST 이후** `site/**` 담당 트랙이 이 패치로 바로 적용합니다.
>
> - 기준 커밋: `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`
> - 준비 시각: **2026-12-28 21:06 KST** (`Asia/Seoul`)
> - 대상 SSOT: `site/static/js/nexa-shared-data.js` (sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` · 12-28 18:10 스냅샷과 동일 해시 → 무변경)
> - 패치 파일: `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` (sha256 `1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb` · 현재 기준 `git apply --check` 통과)
> - 적용 후 SSOT sha256(예상): `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b`
> - 같은 시각 별도 소유 문서: PR #346 `data/codes/coupon-year-end-checklist-2026-12-28.md`(감사 체크리스트) · PR #338 `data/codes/coupon-status-2026-12-28.json`(14:00 스냅샷) — 파일명 충돌 0.
> - **2026-12-29 09:23 KST 201-A 재검증**: SSOT sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` · diff sha256 `1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb` 그대로 · `git apply --check` 통과 · **아직 미적용**(`PJ2KEBRAYSRM` 은 2026-12-29 23:59:59 KST 까지 유효). 갱신 체크리스트: `data/codes/coupon-year-end-checklist-2026-12-29.md`.

## 1. 왜 12-30 00:00 KST 이후인가

- `PJ2KEBRAYSRM` 은 원신 공식 확인 코드(`official`), `expireDate`/`ends: "2026-12-29"`, 시각 미공지다. 날짜만 있는 코드는 **12-29 23:59:59 KST까지 활성**으로 두는 규칙(`scripts/coupon_audit.py`)이라 12-29 낮에 미리 만료로 옮기지 않습니다.
- 만료 전환 전(지금 상태) `coupon_audit.py --as-of "2026-12-30 00:00" --strict` 는 **error 1**(`R3 genshin:PJ2KEBRAYSRM — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-29)`)로 exit 2 — 12-30 00:00 이후에는 이 패치를 적용해야 error 0 이 됩니다.
- 12-29 23:59 기준 현재 상태는 error 0(만료 전 정상)입니다.

## 2. 1클릭 적용 (2026-12-30 00:00 KST 이후 · 저장소 루트에서)

```bash
# 1) 기준 파일이 그대로인지 확인 (다르면 §4 수동 절차)
sha256sum site/static/js/nexa-shared-data.js
# → c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf

# 2) 패치 적용
git apply data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff

# 3) 적용 직후 검증 (error 0 이어야 함)
python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict

# 4) 빌드·검증·배포 (site/** 담당 트랙 절차)
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
```

- 패치 내용(2줄 변경):
  - `ACTIVE` 의 `PJ2KEBRAYSRM` 줄을 삭제
  - `EXPIRED` 배열 맨 위에 같은 코드를 `"s": "dead"` 로 추가 — `expireDate`/`ends: "2026-12-29"` 유지, `note` 끝에 `· 2026-12-30 00:00 KST 만료 처리` 만 덧붙임 (보상·`src`·기존 note 원문 불변)
- 적용 후 예상: 활성 **39** / 만료 **38**, error **0** · warn 28 · info 3, `--strict` **exit 0**.

## 3. 검증 시뮬레이션 실측 (SSOT 무수정 · 패치 전/후)

| 기준 시각 (KST) | SSOT | 활성 / 만료 | error | warn | info | `--strict` | 주요 error |
|---|---|---|---:|---:|---:|---|---|
| 2026-12-28 21:05 | 패치 전(현재) | 40 / 37 | 0 | 30 | 1 | exit 0 | — |
| 2026-12-29 23:59 | 패치 전 | 40 / 37 | 0 | 29 | 1 | exit 0 | — (만료 전 정상) |
| 2026-12-30 00:00 | 패치 전 | 40 / 37 | **1** | 28 | 3 | **exit 2** | `R3 genshin:PJ2KEBRAYSRM` |
| 2026-12-30 00:00 | **패치 후** | **39 / 38** | **0** | 28 | 3 | **exit 0** | — |
| 2026-12-29 23:59 | 패치 후 | 39 / 38 | 0 | 28 | 1 | exit 0 | — |

- 패치 후 12-30 00:00 에서 `R3` error 가 사라지고 `expired_overdue` 0 · `R4` 0 유지.
- `scripts/coupon_audit.py` 는 `--data <path>` 로 다른 파일을 지정할 수 있어, 이 표는 원본 `site/**` 무수정 상태로 임시 사본에 diff 를 적용해 실측했습니다. `tests/196a/` 가 같은 시뮬레이션(패치 전 error 1 → 패치 후 error 0)을 자동 검증합니다.
- 적용 후 `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --json` 의 `dataset.active_total=39` · `expired_total=38` 로 확인해도 됩니다.

## 4. 기준 파일이 바뀌었을 때 (안전한 수동 절차)

12-30 00:00 이전에 다른 작업으로 `site/static/js/nexa-shared-data.js` 가 바뀌어 sha256 이 달라졌다면 diff 를 강제 적용하지 말고 수동으로 옮깁니다.

1. `site/static/js/nexa-shared-data.js` 의 `var ACTIVE = [` 블록에서 `"code": "PJ2KEBRAYSRM"` 줄을 찾습니다.
2. 그 줄에서 `"s": "official"` → `"s": "dead"` 로 바꾸고, 줄 전체를 `var EXPIRED = [` 바로 아래로 옮깁니다. `expireDate`/`ends: "2026-12-29"` 는 유지합니다. (`note` 는 그대로 두거나 끝에 `· 2026-12-30 00:00 KST 만료 처리` 만 덧붙입니다.)
3. 위 §2 의 3)~4) 검증 명령을 실행합니다.

## 5. 롤백

```bash
git checkout -- site/static/js/nexa-shared-data.js
# 또는 패치만 되돌리기:
git apply -R data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff
```

- 롤백하면 12-30 00:00 이후에는 다시 `R3` error 1 상태로 돌아갑니다(배포 전 테스트 환경에서만 사용).

## 6. 범위·한계 (정직)

- **이번 196-A 에서는 `site/**` 무수정** — 실제 `ACTIVE→EXPIRED` 전환·운영 배포는 하지 않았습니다.
- 캘린더 `site/extra/calendar/index.html` 의 `g-code2`(원신 `PJ2KEBRAYSRM` 만료, `start: "2026-12-30"`)는 별도 소유 파일이라 이 diff 에 포함하지 않았습니다. 같은 시점에 캘린더 담당 트랙이 문구를 정리합니다(현재 audit C1 warn 은 error 가 아님).
- 공식 사이트 재조회·공식 만료 공지 확인은 하지 않았습니다. SSOT 에 적힌 기존 공식 출처(`https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM`)와 만료일 표기만 그대로 옮깁니다. `10M1NTRNR`(포켓몬, 2026-12-31)은 이 패치 대상이 아닙니다.
- `VERIFIED_AT`(2026-12-21 16:00 KST)은 이 diff 에서 바꾸지 않았습니다. 실제 재확인 시각이 있을 때 별도로 갱신합니다.
