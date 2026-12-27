# 159-A — 실서비스 런칭 10분 즉시 투입: Google Sheets 시드 · Supabase 마이그레이션 검증기 · Vercel env 체커

런칭 당일에 **시트 복붙 → Supabase SQL 적용 → Vercel 환경변수 입력**을 10분 안에 안전하게 끝내기 위한 시드와 사전 점검기다.
실제 저장소의 데이터·SQL·`sheets.ts`·`.env.example` 을 그대로 읽어 만들었고, 지어낸 실측 수치는 없다.

## 파일 목록

| 파일 | 용도 |
|---|---|
| `missions_10col_seed.tsv` | 실버 팰리스 `missions` 시트 **A1 붙여넣기용 10열 TSV** — 헤더 1줄 + 실제 `data/game-data/silver-palace/missions.json` 52행(`published` 52 · `draft` 0) = **53줄** |
| `missions_extension_3col_seed.tsv` | 같은 52행의 **확장 3열(`category`·`tip`·`likes`) — `K1` 에 붙여넣기** (53줄) |
| `ananta_missions_10col_seed.tsv` | `ananta_missions` 시트 **A1 붙여넣기용 10열 TSV** — 120-A 합성 샘플 3행, **전 행 `status=draft`** (4줄) |
| `ananta_missions_extension_8col_seed.tsv` | 같은 3행의 **확장 8열 — `K1` 에 붙여넣기** (4줄) |
| `verify_supabase_migration_order.py` | `nextjs-app/supabase/migrations/` 의 **001·003·004·005 존재 · `002_*` 결번 · 의존 순서 · SQL 기본 문법** 사전 점검 |
| `check_vercel_env.py` | `nextjs-app/.env.example` 기반 **필수/선택 환경변수 누락 사전 체커** — 키 이름과 상태만 보고(비밀값 출력 금지) |

---

## ⚠️ 가장 중요한 주의 — 확장 열을 붙이지 않으면 공개 목록이 비어 버린다 (fail closed)

`nextjs-app/src/lib/sheets.ts` 의 `parseSheet()` 는 다음을 **구조 오류로 차단(fail closed)** 한다.

- **빈 헤더 이름** — 시트 헤더 행에 빈 셀이 하나라도 있으면 `빈 헤더 이름: 열 …` → `blocked = true` → **공개 목록이 통째로 비워진다**.
- **필수 헤더 누락** — `missions` 는 공통 8필수 + `category`(`MISSIONS_REQUIRED_COLUMNS`), `ananta_missions` 는 공통 8필수 + `category` + `region`(`ANANTA_REQUIRED_COLUMNS`). 10열(A~J)만 붙이면 `필수 헤더 누락: category` 로 차단된다.
- 기본 조회 범위는 `missions!A1:M`(13열) · `ananta_missions!A1:R`(18열) 이다(`NEXA_MISSIONS_SHEET_RANGE` 를 비웠을 때).

그래서 **10열 시드만 붙이고 끝내면 안 된다.** 반드시 아래 좌표에 확장 열을 함께 붙인다.

| 시트 | 10열 시드 | 확장 열 시드 | 최종 범위 | 확장 헤더 |
|---|---|---|---|---|
| `missions` | `A1:J53` (`missions_10col_seed.tsv`) | **`K1:M53`** (`missions_extension_3col_seed.tsv`) | `A1:M53` (13열) | `K1`=`category` · `L1`=`tip` · `M1`=`likes` |
| `ananta_missions` | `A1:J4` (`ananta_missions_10col_seed.tsv`) | **`K1:R4`** (`ananta_missions_extension_8col_seed.tsv`) | `A1:R4` (18열) | `K1`=`category` · `L1`=`region` · `M1`=`district` · `N1`=`chapter` · `O1`=`open_world_elements` · `P1`=`official_source_url` · `Q1`=`tip` · `R1`=`likes` |

- **열 좌표 주의**: 10열은 `A~J` 이므로 확장 3열은 **`K1:M1`** 이다(150-A 런북도 156-A 에서 `K1:M1` 로 정정됨). 확장 헤더가 `K1` 에 있어야 10열과 사이에 빈 열(빈 헤더)이 생기지 않는다.
- 확장 헤더를 붙였더라도 **필수 값**이 비면 그 행은 제외된다 — `missions` 는 `category`, `ananta_missions` 는 `category`·`region` 이 모든 행에 있어야 하고, `ananta_missions` 의 `published` 행은 `official_source_url`(공식 출처 URL)이 필수다.
- 확장 열을 쓰지 않는 소비자는 `A:J` 만 읽어도 되지만, 시트 범위(`_RANGE`)를 `A1:J` 로 바꿔도 `category` 헤더가 없어 여전히 fail closed 된다.

### ANANTA 시드는 왜 전부 `draft` 인가

저장소에 실제 ANANTA 임무 데이터는 아직 없다. 있는 것은 120-A 스키마 검증기용 **합성 샘플** `data/schemas/ananta-missions.sample.json` 3행뿐이다(원문 주석: "실제 게임 임무·수치가 아니며 사이트에 연결되지 않습니다"). 이 샘플을 그대로 `published` 로 올리면 가짜 임무가 사이트에 노출되므로, `ananta_missions_10col_seed.tsv` 는 샘플 3행을 **모두 `status=draft` 로 내려** 두었다.

- 결과: 헤더·확장 8열 계약은 그대로 통과하고 공개 목록은 0건(초안 3행은 조용히 제외) → 시트 연결·헤더 검증을 미리 해 볼 수 있다.
- 실제 임무는 공식 출처(`www.anantagame.com` · `store.steampowered.com` · `prtimes.jp`)로 확인한 값만 `published` + `official_source_url` 로 추가한다. `region` 은 `nova-city` | `chongxiao`, `district` 는 그 도시의 구역 id 만 허용된다.

---

## 10분 투입 순서

| 분 | 할 일 | 결과 확인 |
|---:|---|---|
| 0~2 | **Google Sheets** — 비공개 스프레드시트 1개 생성 → 탭 `missions` → `A1` 에 `missions_10col_seed.tsv`, `K1` 에 `missions_extension_3col_seed.tsv` 붙여넣기 → `A1:M53`(53줄·13열) 확인 · (선택) 탭 `ananta_missions` → `A1` 에 `ananta_missions_10col_seed.tsv`, `K1` 에 `ananta_missions_extension_8col_seed.tsv` → `A1:R4`(4줄·18열) 확인 | 헤더 `K1:M1` = `category` `tip` `likes` · 헤더 행에 빈 셀 0 |
| 2~3 | **서비스 계정 공유** — Google Cloud 서비스 계정 JSON 키 발급(Sheets API 활성화) → 시트 **공유 → 보기 전용**으로 서비스 계정 이메일 추가 → 시트 ID(`/spreadsheets/d/<ID>/`) 확보 | 시트 ID 2개(ANANTA 는 쓸 때만) |
| 3~5 | **Supabase** — `verify_supabase_migration_order.py` 로 순서·문법 사전 점검 → SQL Editor 에서 **001 → (LFG 기능을 켤 때) 003 → 004 → 005** 순서로 실행 | 스크립트 `PASS` · 각 파일 오류 0 |
| 5~8 | **Vercel** — Production/Preview/Development 환경변수 입력 → `check_vercel_env.py` 로 누락 재점검(값은 출력되지 않음) | `요약: 필수 5/5 충족 → PASS` |
| 8~10 | **확인** — Preview/Redeploy 후 `/api/health` 에서 시트 상태(`missing` 이름만) 확인 · 시트 `title` 한 줄을 고쳐 5분(ISR `revalidate=300`) 안에 반영되는지 확인 | `status: credentials_present_live_unverified` · 5분 내 반영 |

### 1) Google Sheets 붙여넣기 방법

- TSV 는 **RFC 4180 인용**(줄바꿈이 든 `steps` 셀은 큰따옴표로 감쌈)이다. Google Sheets 에서 탭 이름을 `missions` 로 두고 `A1` 선택 → 파일 내용 전체를 클립보드로 복사해 붙여넣으면 한 셀 안의 줄바꿈으로 들어간다.
- 붙여넣기가 어긋나면 **파일 → 가져오기 → 업로드 → 구분자 `탭` → 기존 시트(탭) 교체**로 넣는다(먼저 10열 파일, 그다음 확장 열 파일을 새 시트로 가져와 `K1` 부터 복사해 붙여넣기).
- 확인: `missions` 는 `A1:M53` 53줄·13열, `steps` 셀이 여러 줄, `K1:M1` 헤더 3개가 비어 있지 않고, slug 가 A~J 시드와 확장 시드의 행 순서가 같아야 한다(둘 다 같은 JSON 에서 같은 순서로 뽑았다).
- 시트는 **비공개**로 두고 서비스 계정 이메일에 **보기 전용**만 공유한다(편집 권한 금지).
- `missions_10col_seed.tsv` 는 `scripts/validate_missions_sheet.py` 의 `to_sheet_row()` 로 변환한 값이며 `docs/templates/150a-missions-sheet-10col.tsv` 와 바이트 단위로 같다. 확장 3열도 같은 JSON 에서 뽑은 값이다.

### 2) Supabase 마이그레이션 — 실제 파일 기준

| 적용 순서 | 파일 | 선행 의존 | 만드는 것(요약) |
|---:|---|---|---|
| 1 | `nextjs-app/supabase/migrations/001_init_production.sql` | 없음 | `public.search_events` · `public.page_views`(+ 호환 뷰 `page_events`) · PII 가드 트리거 · 기본 거부 RLS |
| 2 | `nextjs-app/supabase/migrations/003_lfg_and_profiles.sql` | 없음(독립) | `public.lfg_posts` · `gamer_profiles` · `lfg_reports` · `user_blocks` · `public.nexa_contains_pii()` · `public.cleanup_lfg_posts()` |
| 3 | `nextjs-app/supabase/migrations/004_lfg_realtime_and_manner.sql` | **003 필수** — `public.lfg_posts` · `public.nexa_contains_pii` · `public.cleanup_lfg_posts` 를 참조 | `public.lfg_manner_votes` · `lfg_manner_scores` 뷰 · `lfg_manner_vote()` RPC · broadcast 트리거 · pg_cron 등록 |
| 4 | `nextjs-app/supabase/migrations/005_gamer_identity_cards.sql` | 없음(독립) | `public.gamer_identity_cards` (크로스 플랫폼 게이머 명함) |

- **`002_*` 는 없다 — 의도된 결번이다**(001 → 003). 002_* 파일이 생기면 `verify_supabase_migration_order.py` 가 오류로 막는다.
- 004 는 003 보다 먼저 적용하면 실패한다. 005 는 001 뒤 아무 때나 적용할 수 있다(001 의 테이블을 참조하지 않는다).
- 최소 런칭에 필요한 것은 **001 하나**다. 003·004 는 LFG·프로필 기능(기능 플래그 `ugc_enabled_games` 로 닫힌 상태)을 열 때, 005 는 명함 API 를 쓸 때 적용한다.
- 네 파일 모두 Draft 단계(운영 DB 미적용)이며 멱등 DDL 이다. `psql` 을 쓸 때는 `-v ON_ERROR_STOP=1` 을 붙이고 접속 문자열·비밀번호는 셸 기록·PR·채팅에 남기지 않는다. pg_cron 확장 활성화는 파일이 하지 않는다(대시보드에서 별도 승인).

```bash
# 사전 점검 — 실제 nextjs-app/supabase/migrations/ 를 읽는다
python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py
python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py --json
python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py --parser builtin   # pglast 없이 내장 검사기
```

정상 출력 예:

```
[159-A supabase preflight] dir=…/nextjs-app/supabase/migrations · parser=pglast
  ✓ 001_init_production.sql — 구문 OK(40 구문) · 객체 15개 · 선행 의존 0건
  ✓ 003_lfg_and_profiles.sql — 구문 OK(91 구문) · 객체 30개 · 선행 의존 0건
  ✓ 004_lfg_realtime_and_manner.sql — 구문 OK(40 구문) · 객체 11개 · 선행 의존 3건
      · 참조: 003_lfg_and_profiles.sql:cleanup_lfg_posts, 003_lfg_and_profiles.sql:lfg_posts, 003_lfg_and_profiles.sql:nexa_contains_pii
  ✓ 005_gamer_identity_cards.sql — 구문 OK(20 구문) · 객체 6개 · 선행 의존 0건
  ✓ 002_* 결번 없음 (의도된 결번)
결과: PASS — 마이그레이션 4개 · 오류 0 · 경고 0
```

- `--parser auto`(기본): pglast 가 설치돼 있으면 `parse_sql` + `parse_plpgsql`, 없으면 내장 검사기. `--parser builtin` 은 항상 내장 검사기만 쓴다(주석 · 문자열/식별자 · 달러 인용 · 괄호 짝 · 문장 시작 키워드 · `create function` 의 `AS` 본문 유무 검사).
- 종료 코드: `0` 통과 · `1` 누락/결번/의존 순서 위반/미해결 참조/문법 오류 · `2` 디렉터리 없음 등 입력 오류.

### 3) Vercel 환경변수 — `check_vercel_env.py`

```bash
# 1) 로컬에서 .env.local 초안 점검
python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py --actual .env.local

# 2) Vercel 에서 받은 env 로 점검    (예: vercel env pull .env.vercel)
python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py --actual .env.vercel --json

# 3) 셸에 내보낸 뒤 프로세스 환경변수로 점검
set -a; . ./.env.vercel; set +a
python3 docs/159a-vercel-supabase-sheets-seed/check_vercel_env.py
```

- **값은 절대 출력하지 않는다** — 키 이름과 상태(`set` / `missing` / `empty` / `placeholder`)만 보고한다. 형식 오류 메시지도 줄 번호만 남긴다(줄 내용 미출력).
- 이름·섹션은 `nextjs-app/.env.example`(18키)이 단일 출처다. 파일에 없는 이름이 실제 env 에 있으면 "미분류" 경고로만 알린다.
- **필수 5**(150-A 런북 §4.2 Production 기준): `NEXA_MISSIONS_SHEET_ID` · `NEXT_PUBLIC_SUPABASE_URL` · `NEXT_PUBLIC_SUPABASE_ANON_KEY` · `SUPABASE_SERVICE_ROLE_KEY` · **Google 자격(택1)** = `GOOGLE_SERVICE_ACCOUNT_EMAIL` + `GOOGLE_PRIVATE_KEY` 쌍 **또는** `GOOGLE_APPLICATION_CREDENTIALS` 하나.
- **선택 11**: `NEXA_MISSIONS_SHEET_TAB` / `_RANGE`(기본 `missions` / `missions!A1:M`) · `NEXA_ANANTA_SHEET_ID` / `_TAB` / `_RANGE`(ANANTA 공개 시 필수 · 기본 `ananta_missions` / `ananta_missions!A1:R`) · `NEXA_SHEET_CACHE_TTL_SECONDS` / `NEXA_SHEET_FETCH_TIMEOUT_MS`(기본 300 / 5000) · `SUPABASE_JWT_SECRET` / `SUPABASE_AUTH_JWKS_URL`(Auth JWT 검증 — 둘 중 하나) · `NEXA_OVERLAY_WEBHOOK_SECRET` · `NEXT_PUBLIC_SITE_URL`(기본 `https://goldmir-95.github.io`).
- `NEXT_PUBLIC_*` 이름에 `SECRET` · `SERVICE_ROLE` · `PRIVATE_KEY` · `PASSWORD` · `TOKEN` 이 들어 있으면 **오류로 차단**한다(브라우저 번들 노출 위험).
- `GOOGLE_PRIVATE_KEY` 는 PEM(`-----BEGIN PRIVATE KEY-----`) 또는 Vercel 용 `\n` 이스케이프 문자열이어야 한다(형식이 아니면 경고).
- 종료 코드: `0` 필수 충족(경고만 있으면 통과) · `1` 필수 누락·위험 키 · `2` 파일 없음/형식 오류. `--strict-warnings` 를 주면 경고도 실패로 본다.
- Vercel 에는 **Production / Preview / Development 각각**에 이름을 따로 넣는다. 환경변수 변경은 새 Deployment 부터 적용되므로 저장 후 Redeploy 한다.
- `ugc_enabled_games` 는 런칭 마스터 킬 스위치다 — **빈 값**으로 둔다(모든 게임의 tips·lfg·profile·overlay 닫힘, KPI PASS 후 게임별로 연다). `.env.example` 에는 아직 없는 이름이라 체커가 경고하지 않는다.

### 4) 연결 확인과 문제 해결

- `/api/health` 응답의 `sheets.missions` / `sheets.ananta_missions` 에서 `status`(`credentials_present_live_unverified` / `not_connected_mock_contract_only`)와 `missing`(누락 환경변수 **이름만**)을 확인한다.
- 시트를 고치면 ISR `revalidate = 300`(최대 5분) 안에 반영된다. 급히 내려야 하면 해당 행 `status` 를 `draft` 로 바꾼다(초안은 조용히 제외).
- 공개 목록이 비었을 때 확인 순서: ① `/api/health` `missing` → ② `K1`(확장 헤더)이 비어 있지 않은지 → ③ `category`(·`region`) 값이 비었는지 → ④ `slug` 중복(시트 전체 기준, 초안 포함) → ⑤ 공개는 `status=published` 행만.

---

## 이 폴더의 검증 테스트

```bash
python3 -m pytest tests/159a/ -v
```

`tests/159a/test_159a_launch_seed_and_workflow.py` 가 다음을 확인한다 — TSV 헤더·열 수·`sheets.ts` 계약 일치(13열/18열 병합 파싱, 10열만 붙였을 때 fail closed 재현), ANANTA 시드 전 행 `draft`, 마이그레이션 검증기 정상/누락/결번/의존 위반/문법 오류 케이스, env 체커 정상/누락/형식 오류/비밀값 미출력, 자동 메타 워크플로 초안의 YAML·cron·권한·게이트.
