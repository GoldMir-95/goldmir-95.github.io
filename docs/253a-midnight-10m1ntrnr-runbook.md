# 253-A — 자정 `10M1NTRNR` 만료 원샷 런북 (2027-01-01 00:00 KST)

> **지금은 적용하지 않는다.** 이 문서는 2026-12-31 253-A 가 작성한 실행 순서표다.
> `site/static/js/nexa-shared-data.js` 는 **2027-01-01 00:00 KST 전까지 동결**(이 브랜치에서 무수정)이며, 이 런북의 명령은 모두 **2027-01-01 00:00 KST 이후에만** 실행한다.

| 항목 | 값 |
|---|---|
| 대상 SSOT | `site/static/js/nexa-shared-data.js` — 현재 sha256 **`eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b`** (196-A `PJ2KEBRAYSRM` 만료 적용본 · 205-A 미적용) |
| 만료 코드 | 포켓몬 챔피언스 **`10M1NTRNR`** (퀵 쿠폰 100장 · `"s": "reported"`(미검증 제보) · `expireDate`/`ends: "2026-12-31"` · 날짜만 있는 만료 → **2026-12-31 23:59:59 KST까지 활성**이 규칙) |
| 패치 파일 | `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` — sha256 **`e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a`** (한 줄 삭제 + 한 줄 추가) |
| 적용 가능 시각 | **2027-01-01 00:00 KST (UTC 2026-12-31 15:00) 이후에만** |
| 적용 후 SSOT sha256 (예상) | **`2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f`** (196-A+205-A · 임시 사본 시뮬레이션 실측) |
| 적용 후 감사 | `coupon_audit.py --as-of "2027-01-01 00:00" --strict` → **error 0 · warn 23 · info 4 · 활성 38 / 만료 39 · exit 0** |
| 관련 문서 | `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.md` (상세 준비·수동 절차) · `docs/228a-10m1ntrnr-prep.md` (동반 정리·테스트 목록) |

## 0. 원샷 순서 (한눈에)

```text
0) 자정 가드 (2027-01-01 00:00 KST 이전이면 즉시 중단)
1) 적용 전 확인 — SSOT sha256 · 패치 sha256 · git apply --check · audit before
2) 적용 — git apply (한 줄 삭제 + 한 줄 추가)
3) 적용 직후 검증 — SSOT sha256 · grep · coupon_audit --strict (error 0)
4) 빌드·검증 — build --clean · check_build · verify_images · audit_seo_schema_rich · run_js_tests · pytest
5) 커밋·PR·CI ALL GREEN·source 병합
6) 실배포(Actions·Cloudflare Pages·Vercel) success 확인 → 라이브 curl 확인
7) (별건·같은 시점) 허브 문구·동반 테스트 정리 — docs/228a §3·§4
8) 문제 시 롤백 — 머지 전 git apply -R / 머지 후 git revert
```

## 1. 왜 2027-01-01 00:00 KST 이후에만인가

- `10M1NTRNR` 은 `expireDate`/`ends: "2026-12-31"` — 시각이 없는 **날짜만 있는 만료**다. 규칙(`scripts/coupon_pages.py::classify_code` · `scripts/coupon_audit.py`)상 날짜만 있는 코드는 **2026-12-31 23:59:59 KST까지 활성**으로 둔다.
- 12-31 낮에 미리 `dead` 로 옮기면 아직 유효한 코드를 만료로 잘못 표시한다(공식 표기상 만료는 12-31 종료 시점). **조기 적용 금지.**
- 2026-12-31 23:59 기준 현재 상태는 error 0(정상). 패치 없이 2027-01-01 00:00 이 지나면 `coupon_audit.py --as-of "2027-01-01 00:00" --strict` 가 **error 1** — `R3 pokemon:10M1NTRNR — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-31)` · exit 2.
- 기준 시각은 항상 **KST**. CI 러너/서버가 UTC 여도 `coupon_audit.py --as-of "2027-01-01 00:00"` 처럼 KST 문자열을 명시한다.

## 2. 0) 자정 가드 — 먼저 실행 (실패하면 즉시 중단)

저장소 루트에서:

```bash
python3 - <<'PY'
from datetime import datetime, timezone, timedelta
KST = timezone(timedelta(hours=9))
now = datetime.now(KST)
gate = datetime(2027, 1, 1, 0, 0, tzinfo=KST)
if now < gate:
    print(f"STOP — 2027-01-01 00:00 KST 전에는 적용 금지 (지금 {now:%Y-%m-%d %H:%M:%S} KST · {gate - now} 남음)")
    raise SystemExit(1)
print(f"OK — 적용 가능 (지금 {now:%Y-%m-%d %H:%M:%S} KST)")
PY
# → "OK — 적용 가능" 이 아니면 아래 §4 를 실행하지 않는다.
```

## 3. 1) 적용 전 확인 (읽기 전용 · 파일 쓰기 없음)

```bash
# ① 기준 SSOT sha256 — 기대: eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b
sha256sum site/static/js/nexa-shared-data.js

# ② 패치 파일 무변경 확인 — 기대: e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a
sha256sum data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff

# ③ 현재 상태: 10M1NTRNR 은 ACTIVE 에 "s": "reported" 한 줄 (dead 아님) · PJ2KEBRAYSRM 은 EXPIRED 에 dead
grep -n '"code": "10M1NTRNR"' site/static/js/nexa-shared-data.js | cut -c1-160
grep -n '"code": "PJ2KEBRAYSRM"' site/static/js/nexa-shared-data.js | cut -c1-160

# ④ 패치가 현재 SSOT 에 깨끗이 얹히는지 (적용 아님 · 검사만) — rc 0, 출력 없음
git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff; echo "apply --check rc=$?"

# ⑤ 적용 전(지금)의 자정 감사 — 기대: error 1 (R3 pokemon:10M1NTRNR) · warn 23 · info 4 · exit 2
python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --strict; echo "audit rc=$?"
```

- ① 의 sha256 이 `eb063335…` 가 아니면(다른 작업으로 SSOT 가 바뀌었으면) diff 를 강제 적용하지 말고 `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.md` §4 수동 절차로 옮긴다. ② 의 sha256 이 다르면 패치 파일을 쓰지 않는다.
- ④ 가 실패하거나 ③ 에서 `10M1NTRNR` 이 이미 `dead`(205-A 선적용)면 적용하지 말고 상태를 먼저 확인한다.

## 4. 2) 패치 내용과 적용

### 패치 내용 (정확히 2줄 변경 — `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff`)

- `var ACTIVE = [` 블록의 `10M1NTRNR` 줄 삭제 (`"s": "reported"`, `expireDate`/`ends: "2026-12-31"`).
- `var EXPIRED = [` 블록의 `AZHG3SKV31LU` 줄 **바로 아래**에 같은 코드를 `"s": "dead"` 로 추가. `expireDate`/`ends: "2026-12-31"`·`reward`·`src` 유지, `note` 끝에 ` · 2027-01-01 00:00 KST 만료 처리` 만 덧붙임(미검증 표기는 `dead` 로만 바뀌고 `official` 승격 없음 · 줄 끝 쉼표 유지).
- 삽입 위치를 `AZHG3SKV31LU` 아래로 둔 덕에 196-A 와 어느 순서로 적용해도 충돌 없음(현재는 196-A 가 이미 적용돼 있어 205-A 한 건만 남았다).

### 적용 (원샷 · 저장소 루트에서)

```bash
# 최신 source 기준 작업 브랜치
git fetch origin source
git switch -c chore/253a-expire-10m1ntrnr-2027-01-01 origin/source

# 적용 전 검사 → 적용
git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff
git apply data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff
```

## 5. 3) 적용 직후 검증 (전부 통과해야 다음으로)

```bash
# ① SSOT sha256 — 기대: 2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f
sha256sum site/static/js/nexa-shared-data.js

# ② 10M1NTRNR 이 EXPIRED 에서 dead 1건 · ACTIVE 에서 reported 0건
grep -c '"code": "10M1NTRNR".*"s": "dead"' site/static/js/nexa-shared-data.js   # → 1
grep -c '"code": "10M1NTRNR".*"s": "reported"' site/static/js/nexa-shared-data.js  # → 0

# ③ 자정 감사 — 기대: error 0 · warn 23 · info 4 · 활성 38 / 만료 39 · exit 0
python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --strict; echo "audit rc=$?"

# ④ 기계 판독 확인 — dataset.active_total 38 · expired_total 39 · summary.errors 0
python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --json | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert d["summary"]["errors"] == 0, d["summary"]
assert d["dataset"]["active_total"] == 38 and d["dataset"]["expired_total"] == 39, d["dataset"]
print("OK — active 38 / expired 39 / error 0")
'
```

- (참고) 시뮬레이션 실측: 패치 전 2027-01-01 00:00 → error 1 · 활성 39 / 만료 38 · exit 2 → 패치 후 → error 0 · 활성 38 / 만료 39 · exit 0.
- 12-31 23:59 기준으로 패치 후 상태를 감사해도 error 0(다만 warn 25 — 캘린더 `k-code` D-0 등)이라 자정 경계 양쪽 모두 구조 오류는 없다.

## 6. 4) 빌드·검증 (저장소 루트)

```bash
python3 scripts/build.py --clean
# 기대: rc 0 (dist/ 새로 생성 — dist/** 는 커밋하지 않는다)

python3 scripts/check_build.py
# 기대: [check] 콘텐츠 페이지 … · HTML … · 오류 0 · 경고 0 · rc 0
#       (253-A 부터 build_overlay_bundle.py --check 가 check_build 에 편입 — 오버레이 번들 불일치도 여기서 잡힌다)

python3 tests/verify_images.py
# 기대: 오류 0 · 경고 0 · rc 0

python3 scripts/audit_seo_schema_rich.py
# 기대: rc 0

python3 tests/run_js_tests.py
# 기대: rc 0

python3 -m pytest tests/205a tests/196a tests/154a tests/253a -q
# 기대: 전부 passed (tests/205a 는 적용 전(eb063335)/후(2f7f2d18) 두 상태를 모두 지원한다)
```

- 동반 문구·테스트(캘린더 `k-code` note·`codes` FAQ `<noscript>`·`tests/103a`·`107a`·`123a`·`201a`·`220b`·`219b`·`097b` 등)는 같은 시점에 별도로 만료 기준으로 정리해야 할 수 있다 — 위치·목록은 `docs/228a-10m1ntrnr-prep.md` §3·§4 에 정리돼 있다. 이 런북은 `10M1NTRNR` 만료 전환(SSOT diff)을 닫는 최소 경로다.

## 7. 5) 커밋·PR·CI·병합 (source 직접 병합·실배포 포함)

```bash
# 변경 파일은 site/static/js/nexa-shared-data.js (+ 같은 시점에 정리한 동반 파일)만. dist/** 는 제외.
git status --short
git add site/static/js/nexa-shared-data.js
git commit -m "chore(205a): 10M1NTRNR 만료 전환 (2027-01-01 00:00 KST)"
git push -u origin chore/253a-expire-10m1ntrnr-2027-01-01

gh pr create -R GoldMir-95/goldmir-95.github.io \
  --base source --head chore/253a-expire-10m1ntrnr-2027-01-01 \
  --title "[205-A] 10M1NTRNR 만료 전환 (2027-01-01 00:00 KST)" \
  --body-file <pr-body.md>

# CI(ALL GREEN) 확인 → 병합(사전 승인 범위: source 병합·실배포 총괄)
gh pr checks <PR번호> -R GoldMir-95/goldmir-95.github.io
gh pr merge <PR번호> -R GoldMir-95/goldmir-95.github.io --merge
```

## 8. 6) 실배포·라이브 확인 (curl)

```bash
# ① source 최신 커밋·Actions 배포 success
gh run list -R GoldMir-95/goldmir-95.github.io --branch source --limit 3 \
  --json databaseId,headSha,status,conclusion,displayTitle,createdAt
# → Build and deploy workflow(Deploy to GitHub Pages) success 확인 · Cloudflare Pages / Vercel deployment success 확인

# ② 라이브가 서빙하는 공용 데이터에서 10M1NTRNR 이 EXPIRED(dead) 이고 ACTIVE 에 없는지
curl -s https://tierq.pages.dev/assets/js/nexa-shared-data.js | python3 -c '
import re, sys
js = sys.stdin.read()
act = js.split("var ACTIVE = [", 1)[1].split("];", 1)[0]
exp = js.split("var EXPIRED = [", 1)[1].split("];", 1)[0]
assert "10M1NTRNR" not in act, "ACTIVE 에 아직 남음"
assert re.search(r"\"code\": \"10M1NTRNR\"[^\n]*\"s\": \"dead\"", exp), "EXPIRED 에 dead 없음"
print("LIVE OK — ACTIVE 0건 · EXPIRED dead 1건")
'

# ③ 사람 눈 확인용 한 줄 (기대: ..."s": "dead"...)
curl -s https://tierq.pages.dev/assets/js/nexa-shared-data.js | grep -o '"code": "10M1NTRNR"[^}]*' | head -1 | cut -c1-200

# ④ /codes/ 200 확인
curl -s -o /dev/null -w '%{http_code}\n' https://tierq.pages.dev/codes/
```

- 참고: 빌드는 복사 중에 `NEXA`→`TIERQ` 문구를 치환하므로 **서빙본 sha256 은 소스 sha256(`2f7f2d18…`)과 다르다**(예: 현재 소스 `eb063335…` → 서빙본 `7cb7ce2a…`). 라이브 검증은 sha256 대조가 아니라 ② 의 블록 대조(grep/python)로 한다.
- 구 호스트 `https://goldmir-95.github.io/` 도 같은 소스에서 배포된다(Vercel `goldmir-95-github-io` 병행).

## 9. 7) 동반 정리 (별건 · 같은 시점)

`site/extra/codes/index.html`(FAQ JSON-LD · `<noscript>`) · `site/extra/calendar/index.html`(`k-code` note · `<noscript>`) 는 이 diff 에 포함되지 않은 별도 소유 파일이다. 위치와 테스트 영향은 `docs/228a-10m1ntrnr-prep.md` §3·§4 참조(이번 런북은 SSOT 전환만 담당).

## 10. 8) 롤백

머지 전(작업 브랜치):

```bash
git apply -R data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff
# 또는
git checkout -- site/static/js/nexa-shared-data.js
```

머지·배포 후:

```bash
git fetch origin source
git switch -c revert/253a-10m1ntrnr origin/source
git revert -m 1 <머지 커밋 SHA>
git push -u origin revert/253a-10m1ntrnr
gh pr create -R GoldMir-95/goldmir-95.github.io --base source --title "revert: 205-A 10M1NTRNR 만료 전환" --body "롤백 — 사유: …"
# CI ALL GREEN → source 병합 → Actions/CF/Vercel success → 라이브 grep 으로 reported 복귀 확인
sha256sum site/static/js/nexa-shared-data.js   # → eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b
```

- 롤백하면 2027-01-01 00:00 이후에는 다시 `R3 pokemon:10M1NTRNR` error 1 상태로 돌아간다(배포 전 테스트 환경에서만 유지).

## 11. 9) 운영 주의사항

- **조기 적용 금지** — 2027-01-01 00:00 KST 전에는 `git apply`·`git apply -R` 어느 쪽도 실행하지 않는다(§2 가드). 12-31 23:59:59 KST까지는 활성이 맞다.
- **시각은 KST** — `--as-of "2027-01-01 00:00"` 는 KST 문자열. UTC 로 계산해 9시간 일찍 적용하지 않는다(UTC 로는 2026-12-31 15:00).
- **SSOT sha 불변이 기준** — 현재 `eb063335…` → 적용 후 `2f7f2d18…`. 이 두 값이 아닌 SSOT 는 다른 작업이 끼어든 것 → diff 강제 적용 금지, `patch-205a…md` §4 수동 절차.
- **패치 파일·문서 무수정** — `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff`(sha256 `e3a998…`) 와 `.md` 는 기준 기록이다. 수정하지 않는다.
- **`nexa-shared-data.js` 동결은 자정까지** — 253-A 시점(2026-12-31)에는 2027-01-01 까지 동결·sha256 `eb063335…` 불변. 자정 이후 이 런북의 목적으로만 연다.
- **동결 대상 아님(자정 이후)**: `docs/250c-*` · `site/extra/lol/index.html` · `tierq-250b-*` 등 다른 트랙 소유 파일은 이 런북에서 건드리지 않는다.
- **`dist/**`·`.github/workflows/**`·`BUGS.md`/`CHANGELOG.md`/`HANDOFF.md`** 는 커밋하지 않는다.
- **자정 직후 자동 스케줄** — `auto-refresh.yml`(06:00 KST)이 `10M1NTRNR` 만료 경고 PR 을 준비하지만, 이 수동 전환이 먼저 배포되면 경고는 사라진다.

## 12. 10) 근거 (실측 · SSOT 무수정 시뮬레이션)

253-A 작성 시점(2026-12-31) 실측 — `site/static/js/nexa-shared-data.js` 는 건드리지 않고 임시 사본에만 diff 를 적용해 확인했다.

| 기준 시각 (KST) | SSOT 상태 | 활성 / 만료 | error | warn | info | `--strict` | 주요 error |
|---|---|---:|---:|---:|---:|---|---|
| 2026-12-31 23:59 | 패치 전(현재 = 196-A) | 39 / 38 | 0 | 27 | 4 | exit 0 | — |
| 2027-01-01 00:00 | 패치 전(현재 = 196-A) | 39 / 38 | **1** | 23 | 4 | **exit 2** | `R3 pokemon:10M1NTRNR` |
| 2026-12-31 23:59 | 196-A+205-A(임시 사본) | 38 / 39 | 0 | 25 | 4 | exit 0 | — (경계 양쪽 모두 error 0) |
| 2027-01-01 00:00 | **196-A+205-A(임시 사본)** | **38 / 39** | **0** | 23 | 4 | **exit 0** | — |

- 임시 사본 `git apply --check` rc 0 · `git apply` 성공 · 결과 sha256 `2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f`.
- `tests/205a` 가 같은 시뮬레이션(현재 상태 → 2027-01-01 error 1 · 패치 후 → error 0 · 38/39)을 자동 검증한다.

## 13. 254-A — 자정 직후 FAIL 예정 테스트 사전 방어 (2026-12-31 · 이중 상태 대응)

254-A(Antigravity 250-C Issue #38 `#issuecomment-8247760242` 포착 4건 + 전수 스캔)가 `10M1NTRNR` 만료 패치 직후 FAIL 예정인 테스트를 **만료 전(동결본 `eb063335…` · ACTIVE reported) / 만료 후(205-A 적용본 `2f7f2d18…` · EXPIRED dead)** 양쪽에서 통과하도록 정비했다. **`site/static/js/nexa-shared-data.js` 는 이 브랜치에서도 무수정**(패치 미적용)이며, 시뮬레이션은 임시 사본에서만 돌렸다.

### 13.1 수정 테스트 목록 (17파일 · 전부 이중 상태 대응)

| # | 테스트 파일 | 자정 후 FAIL 원인 (고정값) | 254-A 대응 |
|---|---|---|---|
| 1 | `tests/246a/test_246a_tft_live_meta.py` | `test_nexa_shared_data_frozen_sha256` — `eb063335…` 단일 고정 | SSOT 상태(ACTIVE 에 `10M1NTRNR` 유무)에 따라 `eb063335…` / `2f7f2d18…` 를 짝지어 검증 |
| 2 | `tests/096a/test_096a_seo_data.py` | `10M1NTRNR` ACTIVE(reported) 고정 2건 | ACTIVE(reported) ↔ EXPIRED(dead·`2027-01-01 00:00 KST 만료 처리`) 이중 검증 + 기존 stale(스타레일 활성 9종→10종, 119-A `5A5VAMGNBAV3`) 정합 |
| 3 | `tests/096a-consistency/test_096a_consistency_audit.py` | `10M1NTRNR` 활성 존재 고정 | ACTIVE/EXPIRED 어느 쪽 1건이든 통과 + 만료 후 s=dead·note 만료 처리 검증. 기존 stale 5건(noscript 추출 · official 15→14 · 스타레일 만료 8→11 · 원신 활성 9→8 · GS73XOQOTQ) 동반 정합 |
| 4 | `tests/119a/test_119a_data_cms_supabase.py` | `ACTIVE` `json.loads` + reported 고정(패치 후 ACTIVE 마지막 쉼표로 JSON 파싱 실패) | 닫는 `]` 앞 쉼표 제거 후 파싱 · ACTIVE(reported)/EXPIRED(dead) 이중 단언 |
| 5 | `tests/097b/test_097b_stamina_tools.py` | `10M1NTRNR` line `s: reported` 고정 | ACTIVE(reported) ↔ EXPIRED(dead) 이중 |
| 6 | `tests/117a/test_117a_audit_and_priorities.py` | 2026-12-30 16:00 감사 고정값(활성 39/만료 38 · unverified 18 · warn 49 · D-7 10M) · `117A-AUDIT` 스냅샷 일치 | 만료 후 값(활성 38/만료 39 · unverified 17 · warn 46 · D-7 빈 목록) 분기 · 문서 스냅샷은 만료 전 기록으로 보존 |
| 7 | `tests/123a/test_123a_four_games_sync.py` | 12-29 감사 고정값(warn 1 C1 · info 2 C2·F6 · 활성 쿠폰 1) · `123A-AUDIT` 스냅샷 · CLI 문구 | 만료 후 값(warn 0 · info 1 F6 · 활성 쿠폰 0) 분기 · 문서 스냅샷 보존 |
| 8 | `tests/127a/test_127a_core_data_and_dist_plan.py` | 날짜 기준(`TODAY_KST <= 만료일`)이라 12-31 에는 `s != dead` 요구 | SSOT 상태가 `dead` 면 전환 적용본으로 허용(날짜 무관 이중 상태) |
| 9 | `tests/196a/test_196a_aliases_sync_and_coupon_patch.py` | SSOT sha `eb063335…` 단일 고정 · 196-A 역적용 전제 · 12-30 감사 39/38 | `eb063335…`/`2f7f2d18…` 허용 · `2f7f2d18` 이면 205-A 먼저 역적용 후 196-A 검증 · 활성/만료 39/38 ↔ 38/39 분기 |
| 10 | `tests/201a/test_201a_coupon_pj2kebraysrm_verification.py` | 同上 + fixture 가 `eb063335` 전제 · R5 `10M1NTRNR` D-2 고정 | fixture 에서 205-A 선역적용 · 감사 39/38 ↔ 38/39 · 만료 후 R5 빈 목록 · 10M 줄 ACTIVE/EXPIRED 이중 |
| 11 | `tests/219a/test_219a_baseline_and_wuwa_audit.py` | 날짜 분기(`today <= 2026-12-31`)라 12-31 에는 미적용(`--check`) 요구 | 날짜 대신 SSOT 상태(ACTIVE/EXPIRED) 기준으로 205-A `--check` / `--reverse --check` 분기 |
| 12 | `tests/241a/test_241a_guide_recheck_and_decisions.py` | `SSOT_SHA == eb063335…` 단일 고정 | `eb063335…`/`2f7f2d18…` 둘 다 허용 |
| 13 | `tests/253a/test_253a_runbook_and_overlay_guard.py` | SSOT 무수정(196-A 고정) · 임시 사본 `git apply --check` 전제 | 이중 상태 검증(196-A/205-A) · 이미 적용본이면 역적용→재적용으로 시뮬레이션 |
| 14 | `tests/103a/test_103a_coupon_source.py` | `status reported 유지` 고정 | ACTIVE(reported) ↔ EXPIRED(dead) + 기존 noscript 추출 stale 정합 |
| 15 | `tests/107a/test_107a_audit.py` | `10M1NTRNR reported` 고정 · `k-code start = expireDate` 조회가 ACTIVE 만 | 10M 상태 이중 · `pk`/`gj` 조회를 `active+expired` 로 · 기존 noscript 추출 stale 정합 |
| 16 | `tests/064/test_freshness_064f.py` | `active.count('"code":') == 39` 고정 | 10M 상태에 따라 39/38 |
| 17 | `tests/099a/test_099a_seo_data.py` | 공용 스냅샷 39/38 · 제보 합계 · `near_expiry` ACTIVE 고정 | 39/38 ↔ 38/39 · 만료 후 `expired_rep` 보정 · near_expiry 이중 |

- 추가 전수 스캔: `tests/` 전체에서 `eb063335`·`2f7f2d18`·`10M1NTRNR`·`39`·`38`·`nexa-shared-data`·`coupon_audit`·`NEXA_CODES` 를 쓰는 61개 디렉터리를 후보로 잡아, 만료 패치를 적용한 임시 사본과 미적용 본을 같은 시점에 돌려 **미적용 PASS → 적용 FAIL** 인 테스트만 위 표에 넣었다. 이미 이중 대응인 선례(`094a`·`203a`·`205a`)와 무관 테스트(`night-b`·`116a`·`135a` 등)는 변동 없음을 확인했다.
- `tests/094a`·`203a`·`205a` 는 손대지 않아도 양 상태 통과(기존 선례). 구형 Draft `#305 · #307 · #334` 및 금지 경로(`site/extra/lol/index.html` · `tierq-250b-*` · `docs/250c-*` · `.github/workflows/**` · `BUGS.md`/`CHANGELOG.md`/`HANDOFF.md` · `nexa-shared-data.js`) 수정 0.

### 13.2 임시 사본 시뮬레이션 결과 (2026-12-31 254-A 실측)

방법(실제 워크트리 SSOT 무수정): `git worktree add --detach /tmp/tierq-254a-sim HEAD` 로 임시 사본을 뜨고, 그 안에서만
`git apply data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` → sha256 `2f7f2d18…` 확인 → 같은 테스트를 미적용 본과 나란히 실행.
(이 환경은 `/tmp` 가 명령마다 초기화돼 `/workspace/tmp/tierq-254a-sim` 에 임시 워크트리를 만들어 같은 방식으로 검증했다.)

```bash
# 1) 만료 전(동결본 eb063335…) — 워크트리
python3 -m pytest tests/097b tests/117a tests/119a tests/123a tests/127a tests/196a tests/201a tests/219a tests/241a tests/246a tests/253a -q
python3 tests/096a/test_096a_seo_data.py; python3 tests/096a-consistency/test_096a_consistency_audit.py
python3 tests/103a/test_103a_coupon_source.py; python3 tests/107a/test_107a_audit.py
python3 tests/099a/test_099a_seo_data.py; python3 tests/064/test_freshness_064f.py

# 2) 만료 후(205-A 적용본 2f7f2d18…) — 임시 사본에서만
sha256sum site/static/js/nexa-shared-data.js   # 2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f
#   ... 위와 같은 pytest·스크립트를 그대로 재실행 ...
```

| 검증 | 만료 전(동결본 `eb063335…`) | 만료 후(임시 사본 `2f7f2d18…`) |
|---|---|---|
| `pytest tests/097b tests/117a tests/119a tests/123a tests/127a tests/196a tests/201a tests/219a tests/241a tests/246a tests/253a` | **217 passed · 3 skipped · 0 failed** | **217 passed · 3 skipped · 0 failed** |
| `tests/096a/test_096a_seo_data.py` | 164 passed · 0 failed | 165 passed · 0 failed |
| `tests/096a-consistency/test_096a_consistency_audit.py` | 36 passed · 0 failed | 36 passed · 0 failed |
| `tests/103a/test_103a_coupon_source.py` | 23 passed · 0 failed | 23 passed · 0 failed |
| `tests/107a/test_107a_audit.py` | 26 passed · 0 failed · 1 skipped | 26 passed · 0 failed · 1 skipped |
| `tests/099a/test_099a_seo_data.py` | 395 passed · 0 failed | 395 passed · 0 failed |
| `tests/064/test_freshness_064f.py` | 0 failed | 0 failed |
| 후보 61개 디렉터리 전수 비교 | FAIL 0 (기준선과 동일) | FAIL 0 (미적용 대비 신규 FAIL 0) |

- `build.py --clean` 후(dist 최신 · 254-A 검증 시점) 같은 `pytest` 11개 디렉터리 → **220 passed**(skip 3개는 dist 최신 상태에서 해소) · `check_build.py` 0/0 · `verify_images.py` 0/0 · `audit_seo_schema_rich.py` rc 0 · `run_js_tests.py` rc 0.
- 검증 후 `git checkout -- dist` + `git clean -fd dist` 로 `dist/**` 변경 0 원복 · `nexa-shared-data.js` sha256 `eb063335…` 불변.

- 실제 운영 워크트리의 `site/static/js/nexa-shared-data.js` sha256 은 **`eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` 불변** · 패치 파일 `e3a998…` 무수정 · `dist/**` 원복.
- 254-A 수정 파일 목록(17): `tests/064/test_freshness_064f.py` · `tests/096a/test_096a_seo_data.py` · `tests/096a-consistency/test_096a_consistency_audit.py` · `tests/097b/test_097b_stamina_tools.py` · `tests/099a/test_099a_seo_data.py` · `tests/103a/test_103a_coupon_source.py` · `tests/107a/test_107a_audit.py` · `tests/117a/test_117a_audit_and_priorities.py` · `tests/119a/test_119a_data_cms_supabase.py` · `tests/123a/test_123a_four_games_sync.py` · `tests/127a/test_127a_core_data_and_dist_plan.py` · `tests/196a/test_196a_aliases_sync_and_coupon_patch.py` · `tests/201a/test_201a_coupon_pj2kebraysrm_verification.py` · `tests/219a/test_219a_baseline_and_wuwa_audit.py` · `tests/241a/test_241a_guide_recheck_and_decisions.py` · `tests/246a/test_246a_tft_live_meta.py` · `tests/253a/test_253a_runbook_and_overlay_guard.py`.
- 자정 205-A 적용 PR 을 낼 때: 위 테스트는 별도 수정 없이 양 상태를 모두 통과한다(만료 후에는 EXPIRED 쪽 단언이 활성화된다).
