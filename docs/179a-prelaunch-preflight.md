# 179-A — NEXA 프로덕션 런칭 직전 원샷 프리플라이트

> 179-A · 2026-12-27 KST · 기준 `source` `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`
> 대상: 운영자(현집 님) · 배포 직전 1회 실행으로 6개 핵심 게이트를 한 번에 확인한다.
> 스크립트: `scripts/prelaunch_preflight_final.py` · 테스트: `tests/179a/test_179a_prelaunch_preflight.py`
> **비밀값 규칙**: 환경변수·토큰·개인키 값은 이 문서·스크립트 출력·JSON·마크다운 어디에도 적지 않는다. 키 이름과 상태(`disabled` / `enabled` / `unset` / `invalid`)만 기록한다.

## 0. 30초 사용법

```bash
# 1) dist/ 빌드 (④ SEO 감사가 dist/ 를 읽는다 — 커밋하지 않는다)
python3 scripts/build.py --clean

# 2) Vercel 운영 환경값을 파일로 받는다 (저장소 밖 또는 .gitignore 경로 — 커밋 금지)
npx vercel env pull .env.production --environment=production

# 3) 원샷 실행 (엄격 모드 · JSON 저장)
python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all --timeout 180 --json --out reports/prelaunch-preflight.json
echo "exit=$?"   # 0 = GO / GO_PARTIAL · 1 = NO-GO · 2 = 사용 오류

# 4) 사람이 읽는 체크리스트가 필요하면
python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all --markdown --out reports/prelaunch-preflight.md
```

- `--json` · `--markdown` · `--out` · `--require-all` · `--timeout` · `--env-file` · `--root` 를 지원한다.
- `--json` 과 `--markdown` 을 함께 쓰면 `--out PATH` 가 필요하다 (stdout = JSON, `--out` 파일 = 마크다운).
- 옵션을 주지 않으면 사람용 텍스트 표를 출력한다.
- `--json`·`--markdown` 만 주고 `--out` 을 주지 않으면 같은 내용을 stdout 으로만 출력한다.

## 1. 6개 핵심 게이트 매핑표

| # | 게이트 id | 내부 실행 명령 (cwd = 저장소 루트) | 스크립트가 지금 있는 곳 (PR) | 판정 근거 |
|---:|---|---|---|---|
| ① | `supabase_migration` | `verify_supabase_migration_order.py --json` → (있으면) `scripts/rls_policy_audit.py --json` | **PR #292**(159-A, `docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py`) — source 미병합 · 006 마이그레이션은 **PR #316**(173-A) · 007 은 **PR #321**(175-A, `007_alert_subscriptions.sql`) → 병합 후 001~007 전체 검증 | 종료 코드 0 · `ok:true` · 경고 0 → PASS, 경고만 있으면 WARN. `ok:false`/`fatal`/경고 외 오류 → FAIL. RLS 보조 감사가 FAIL 이면 게이트도 FAIL |
| ② | `vercel_env` | `check_vercel_env.py --json` (+ `--actual <--env-file>`) + 운영 가드 | **PR #292**(159-A, `docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py`) — source 미병합 | 필수 키 충족·경고만 있으면 PASS/WARN, 필수 누락·`ok:false` → FAIL. 가드 `USE_DEV_SAMPLE_DATA`·`ANALYTICS_IS_TEST` 가 true(또는 허용 외 값)면 스크립트 판정과 무관하게 **FAIL**, 미설정이면 최소 WARN |
| ③ | `stale_hubs` | `auto_refresh_stale_hubs.py --dry-run --json` | **PR #318**(174-A, `scripts/auto_refresh_stale_hubs.py`) — source 미병합 | 종료 코드 0 · `ok:true`. `stale`(14일 경과)·`due_soon`(경계 임박)·warn/error 소견 → WARN, 실행 오류·`ok:false` → FAIL. **dry-run 이라 파일을 수정하지 않는다** |
| ④ | `seo_schema_rich` | `audit_seo_schema_rich.py --json` | **PR #318**(174-A, `scripts/audit_seo_schema_rich.py`) — source 미병합 · `dist/` 빌드 후 실행 | `summary.errors` > 0 또는 종료 코드 ≠ 0 → FAIL, `summary.warnings` > 0 → WARN, 오류·경고 0 → PASS |
| ⑤ | `gacha_math` | `verify_gacha_calculators_math.py --json` | **PR #320**(176-A, `scripts/verify_gacha_calculators_math.py`) — source 미병합 | `overall` 이 `PASS` → PASS, `PASS_WITH_UNVERIFIED`(저장소에 없는 확률 곡선 — 실패 아님) → WARN, `FAIL`·종료 코드 ≠ 0 → FAIL |
| ⑥ | `overlay_bundle` | `build_overlay_bundle.py --check --json` | **source 에 존재**(146-A·154-A, `scripts/build_overlay_bundle.py`) | `check:"ok"` & 3종 모두 `< 50KB` → PASS. 번들 불일치(`mismatch`)·한도 초과·종료 코드 ≠ 0 → FAIL |

### 스크립트 탐색 순서 (실제 파일 경로 탐색)

1. 후보 경로를 그대로 확인한다 — 예: `scripts/verify_supabase_migration_order.py` → `docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py`.
2. 없으면 `scripts/**` · `docs/**` 에서 **같은 파일 이름**을 찾는다 (`.git` · `node_modules` · `dist` · `__pycache__` 제외).
3. 그래도 없으면 가짜 통과(No Stub) 없이 `status: "not_present"` 로 정직하게 표기한다.
   - 기본 모드(source 단독)에서는 ①~⑤ 가 아직 열린 Draft PR 안에 있어 `not_present` 로 나온다.
   - 스크립트가 병합되어 `source` 에 들어오면 자동으로 발견되어 실제 실행된다.

### ① 의 RLS 보조 감사

`verify_supabase_migration_order.py` 자체는 순서·의존·문법만 본다. 지시서의 “001~007 순서·RLS 확인”을 함께 충족하도록, 게이트 ① 은
같은 실행 안에서 `scripts/rls_policy_audit.py --json`(source 에 존재 · 127-A)을 **보조 점검**으로 실행한다.

- 보조 감사 FAIL → 게이트 ① FAIL · 경고만 → 최소 WARN · 스크립트가 없으면 `rls_audit.status = "not_present"` 로 기록만 하고 게이트 판정은 바꾸지 않는다.
- 감사 범위는 `supabase/schema.sql`(127-A 제안 DDL)이다 — `nextjs-app/supabase/migrations/*.sql` 파일 자체를 직접 감사하는 것은 아님이므로, `details.rls_audit.scope` 에 그대로 적어 두었다.
- 디스크의 마이그레이션 파일 목록은 `details.migrations_on_disk` 에 남는다 (2026-12-27 source: 001·003·004·005 — 006·007 은 PR #316·#321 병합 후).

### ② 운영 가드 (`USE_DEV_SAMPLE_DATA=false` · `ANALYTICS_IS_TEST=false`)

| 상태 | 의미 | 게이트 판정 |
|---|---|---|
| `disabled` | `false`로 명시됨 (0/no/off 포함) | 통과 |
| `unset` | 값 없음 · 빈 값 | WARN (운영에서는 `false` 명시 권장 — 저장소에 기본값 참조가 없어 기본값은 확인하지 않았다) |
| `enabled` | `true`/`1`/`yes`/`on` | **FAIL** — 운영 배포 금지 |
| `invalid` | true/false 외 값 | **FAIL** |

- 값의 출처: `--env-file` 을 주면 그 파일, 아니면 프로세스 환경변수.
- 값 자체는 절대 출력하지 않고 상태 이름만 기록한다.
- 2026-12-27 기준 `USE_DEV_SAMPLE_DATA`·`ANALYTICS_IS_TEST` 는 저장소 코드·문서·git 이력 어디에도 참조가 없다 → 이 키들은 **배포 환경(Vercel)에서 직접 관리하는 스위치**로 보이며, 프리플라이트는 값이 `true` 로 켜져 있는지만 차단한다.

## 2. 상태 · 판정 · 종료 코드 규칙

- 게이트 상태: `pass` · `warn` · `fail` · `not_present`
- 판정(`decision`): `GO` (6/6 실행 · FAIL 0) · `GO_PARTIAL` (FAIL 0, 일부 `not_present` — `--require-all` 없을 때만) · `NO-GO`

| 종료 코드 | 조건 |
|---:|---|
| `0` | FAIL 0건이고, `--require-all` 일 때 `not_present` 도 0건 (WARN 만 있으면 통과 — GO / GO_PARTIAL) |
| `1` | FAIL 1건 이상, **또는** `--require-all` 에서 `not_present` 1건 이상 (NO-GO) |
| `2` | 사용 오류 — 잘못된 인자(`--timeout 0` 등) · `--env-file` 파일 없음 · `--out` 쓰기 실패 · `--json --markdown` 를 `--out` 없이 함께 사용 · `--root` 없음 |

- 게이트는 **순서대로 6개 모두 실행**한다. 하나가 FAIL 이어도 나머지 결과가 전부 남는다.
- 게이트 1건 타임아웃 → 그 게이트는 `fail` · `timed_out: true` · `exit_code: null` (종료 코드 1).
- `not_present` 는 절대 `pass` 로 바뀌지 않는다. `--require-all` 은 런칭 직전 엄격 모드로, 병합 누락을 exit 1 로 잡아낸다.

## 3. 출력 형식

- `--json`: `schema: "nexa.prelaunch-preflight-final.v1"` — `decision` · `exit_code` · `counts` · `gates[6]` (각 게이트: `key` · `id` · `title` · `status` · `script` · `cmd` · `exit_code` · `timed_out` · `duration_s` · `reason` · `pr_hint` · `details` · `detail_lines` · `output_tail`)
- `--markdown`: 사람용 체크리스트 — `- [x]`/`- [ ]` + ①~⑥ 제목 + 상태 + 사유 + 요약표 + 종료 코드 규칙
- 기본(텍스트): 한 줄 요약 + 게이트별 `[PASS|WARN|FAIL|NOT_PRESENT]` 블록
- `output_tail` 은 게이트 stdout/stderr 의 마지막 600자이며 **마스킹을 거친 뒤** 기록된다.

### 비밀값 마스킹

리포트의 모든 문자열(`reason` · `detail_lines` · `output_tail` · `details` 포함)에 대해 직렬화 직전에 다음을 마스킹한다.

1. 민감한 이름의 환경변수 값 (이름에 `SECRET`·`TOKEN`·`PASSWORD`·`KEY`·`CREDENTIAL`·`AUTH` 등이 들어가고 8자 이상) — `--env-file` 의 같은 이름 값도 포함
2. PEM 개인키 블록 (`-----BEGIN … PRIVATE KEY----- … -----END …-----`)
3. 토큰 형태 문자열 (`sk-…` · `AIza…` · `ghp_…` · `github_pat_…` · `xox?-…` · JWT `eyJ….….….….…`)
4. `password=` · `token:` · `api_key=` · `Bearer …` 같은 key=value 형태 (키 이름만 남기고 값은 `***`)

## 4. 운영자(미르) 배포 직전 실행 절차

1. **기준 맞추기** — 최신 `source` 를 기준으로 한 체크아웃(또는 병합 후 `source`)에서 실행한다.
   ```bash
   git fetch origin source && git checkout origin/source   # 또는 병합된 source
   ```
2. **빌드** — ④ SEO 감사가 `dist/` 를 읽으므로 먼저 빌드한다. `dist/` 는 커밋하지 않는다.
   ```bash
   python3 scripts/build.py --clean && python3 scripts/check_build.py
   ```
3. **Vercel 운영 환경값 받기** — 비밀값이 들어 있는 파일이다. 저장소 밖(또는 `.gitignore` 대상)에 두고 **절대 커밋·채팅·PR 본문에 붙이지 않는다**.
   ```bash
   npx vercel env pull .env.production --environment=production
   ```
4. **원샷 프리플라이트 실행** (엄격 모드).
   ```bash
   python3 scripts/prelaunch_preflight_final.py --env-file .env.production --require-all --timeout 180 --json --out reports/prelaunch-preflight.json
   echo "exit=$?"
   ```
5. **결과 읽기**
   - `exit 0` (`GO`): 6/6 실행·FAIL 0 → 배포 진행.
   - `exit 0` (`GO_PARTIAL`): `not_present` 가 남았다 = 아직 병합 안 된 게이트 스크립트가 있다 → 런칭 직전에는 `--require-all` 로 다시 확인해 `GO` 를 받는다.
   - `exit 1` (`NO-GO`): 아래 표의 FAIL/`not_present` 항목부터 해소한다.
6. **게이트별 대응**

   | 게이트 | FAIL/not_present 일 때 할 일 |
   |---|---|
   | ① `supabase_migration` | 마이그레이션 파일 순서·누락 확인 (Supabase 적용은 운영자 승인 후). PR #292·#316·#321 병합 여부 확인 |
   | ② `vercel_env` | Vercel Production 환경변수 누락 키를 채우고 Redeploy. 가드가 `enabled` 면 즉시 `false` 로 바꾸고 재배포 |
   | ③ `stale_hubs` | `stale`(14일 경과) 은 배포 전 갱신 필요. 실버 팰리스는 자동 동기화가 없어 공식 출처 수동 확인 후 기준일 갱신 (`docs/178a-s5-genre-and-freshness.md`) |
   | ④ `seo_schema_rich` | 오류 규칙부터 수리. 2026-12-27 기준 유일 경고는 S5(`VideoGame.genre` 누락 21노드) — 178-A 문서 참고 |
   | ⑤ `gacha_math` | `FAIL` 은 불변식 위반 → 수리. `UNVERIFIED` 2건은 저장소에 없는 확률 곡선으로 **실패 아님** |
   | ⑥ `overlay_bundle` | `python3 scripts/build_overlay_bundle.py` 로 번들 재생성 후 결과를 커밋(담당 PR). `--check` 는 파일을 쓰지 않는다 |
7. **재실행** — 수리 후 4번을 다시 돌려 `exit 0` + `GO` 확인. 마크다운 체크리스트가 필요하면 `--markdown --out reports/prelaunch-preflight.md`.

## 5. 2026-12-27 실측 (정직 기록)

### 5-1. `source` 단독 (`d6fb7c82`, 이 PR 브랜치 = `source` + 이 스크립트)

| # | 게이트 | 상태 | 사유 |
|---:|---|---|---|
| ① | supabase_migration | `not_present` | 스크립트 미병합 (PR #292). 디스크 파일: 001·003·004·005 |
| ② | vercel_env | `not_present` | 스크립트 미병합 (PR #292) |
| ③ | stale_hubs | `not_present` | 스크립트 미병합 (PR #318) |
| ④ | seo_schema_rich | `not_present` | 스크립트 미병합 (PR #318) |
| ⑤ | gacha_math | `not_present` | 스크립트 미병합 (PR #320) |
| ⑥ | overlay_bundle | **`fail`** | 종료 코드 1 · 번들 불일치 3건 — 저장된 번들(tft 33,889B · lol 33,318B · silver-palace 31,380B)이 현재 데이터 기준 기대값(36,007B · 37,687B · 31,536B)과 다르다 → `python3 scripts/build_overlay_bundle.py` 재생성 필요 (모두 50KB 미만) |

→ 판정 `NO-GO` (exit 1) · PASS 0 · WARN 0 · FAIL 1 · NOT_PRESENT 5

### 5-2. 격리 워크트리 실측 (`source` `d6fb7c82` + 미병합 게이트 스크립트 5개 체크아웃: PR #318·#320·#292)

| # | 게이트 | 상태 | 실측 요약 |
|---:|---|---|---|
| ① | supabase_migration | `pass` | 순서·의존·문법 OK — 4파일(001·003·004·005) · parser pglast · RLS 보조 감사 PASS (표 2 · 검사 29) |
| ② | vercel_env | `fail` (프로세스 env) → `pass` (`--env-file` 더미 env) | 필수 5/5 누락(프로세스 env 에 Vercel 값이 없는 것은 정상) · 가드 `disabled`(env 파일) · 더미 env 파일 주입 시 필수 5/5 충족 PASS |
| ③ | stale_hubs | `warn` | lol=fresh(1일) · tft=fresh(1일) · silver-palace=`due_soon`(12일, D-2) — 경계 임박 |
| ④ | seo_schema_rich | `warn` | 오류 0 · 경고 1(규칙 S5) · 정보 2 · 색인 가능 155/162 |
| ⑤ | gacha_math | `warn` | overall `PASS_WITH_UNVERIFIED` · PASS 28 · UNVERIFIED 2 · FAIL 0 · 계산기 6종 |
| ⑥ | overlay_bundle | `fail` | `source` 단독과 같은 번들 불일치 3건 (재생성 필요) |

→ 판정 `NO-GO` (exit 1) · PASS 1 · WARN 3 · FAIL 2 · NOT_PRESENT 0
→ `--env-file`(더미) 주입 시 PASS 2 · WARN 3 · FAIL 1
※ 이 실측은 **미병합 PR 스크립트를 격리 워크트리에 체크아웃한 상태**의 값이다. PR 병합 후 `source` 에서 재실행해 갱신한다.

## 6. 테스트

```bash
pytest tests/179a/ -q
```

합성 스크립트 fixture 로 6게이트 PASS · WARN · FAIL · `not_present` · timeout · `--require-all` · 운영 가드 · `--env-file` · 시크릿 마스킹 · RLS 보조 감사 · `--json`/`--markdown`/`--out` · 탐색 fallback 을 검증하고,
실제 저장소 대상 `--json` 스모크 실행으로 구조 정합성을 확인한다.
