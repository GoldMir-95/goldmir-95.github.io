# 229-A — 가이드 신선도 TOP 10 요약 · 운영 분석 SQL (0건 검색어 TOP 20 · 14일 KST 재검색률) 현행 스키마 검증

> 229-A · 2026-12-30 KST · 기준 `origin/source` `138912615cf56e06b51aa7ff2ba4c318d988ebc5` · 브랜치 `feat/229a-stale-tests-and-ops-sql`
> 짝 문서: `docs/228a-guide-lastmod-priority.md` (228-A · PR #400 · 가이드 25편 전체 우선순위표와 가이드별 출처 재확인 순서. 2026-12-30 시점 미병합 Draft)
> 이 문서는 **읽기 전용 요약과 SQL**만 적는다. `data/**`·`site/**`·`supabase/**`·`nextjs-app/supabase/**` 수정 0건.
> **242-A 갱신(2026-12-30 UTC 기록)**: `silver-palace-world-detective-combat` · `silver-palace-launch-platform-checklist` · `ananta-beginner-guide` 3편을 실출처로 다시 대조해 정정·갱신(실제 열람 2026-12-31 02:22~02:44 KST = 2026-12-30 17:22~17:44 UTC, UTC `build_date` 게이트 때문에 UTC 기준일 2026-12-30 기록) → 25~27순위 · `ananta-nova-city-map-guide` 28순위. TOP 10·분포 재계산.
> **243-A 갱신(2026-12-30 UTC 기록)**: 잔여 12-15 가이드 마지막 4편 `ananta-characters-explained` · `ananta-preregistration-guide` · `silver-palace-team-attributes-stamina` · `ananta-combat-damage-basics` 를 실출처로 다시 대조해 갱신(실제 열람 2026-12-31 03:29~03:40 KST = 2026-12-30 18:29~18:40 UTC) → 24~26순위 · **2026-12-15 잔여 0편.** TOP 10·분포 재계산.
> **244-A 갱신(2026-12-30 UTC 기록)**: 242-A·243-A 이후 TOP 10 최상위 3편(모두 12-16) `silver-palace-boss-combat-guide` · `silver-palace-beginner-progression-guide` · `silver-palace-combat-reactions-team-guide` 를 실출처로 다시 대조해(실제 열람 2026-12-31 04:24~04:38 KST = 2026-12-30 19:24~19:38 UTC) 1.0 인게임 확인 기준으로 본문을 정정·갱신했고(→ 18·20·21순위) 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다. TOP 10·분포 재계산.
> **245-A 갱신(2026-12-30 UTC 기록)**: 244-A 이후 TOP 10 최상위 4편(모두 12-16) `silver-palace-characters-free` · `silver-palace-boss-gate-guide` · `silver-palace-daily-vitality-farming-guide` · `silver-palace-endgame-hotel-guide` 를 실출처로 다시 대조해(실제 열람 2026-12-31 05:06~05:45 KST = 2026-12-30 20:06~20:45 UTC) 1.0 인게임 확인 기준으로 속성 저항 모델을 정정·갱신했고(→ 14·16·17·21순위) 출처 `verified_at`·`updated_at` 을 2026-12-30 으로 올렸습니다. **2026-12-16 잔여 4편.** TOP 10·분포 재계산.
> **247-A 갱신(2026-12-31)**: 남은 12-16 가이드 마지막 4편 `silver-palace-thinking-experiment-guide` · `silver-palace-party-synergy-guide` · `silver-palace-reroll-tier-guide` · `silver-palace-weapons-implements-guide` 를 실출처로 다시 대조해(2026-12-31 열람) 1.0 인게임 확인(12-30)·12-19 스튜디오 편지 기준으로 본문을 정정하고 4편 출처 `verified_at`·`updated_at` 을 2026-12-31 로 올렸습니다(→ 25~28순위). **2026-12-16 잔여 0편.** 상세 근거는 `docs/247a-guide-recheck.md`.
> **250-A 갱신(2026-12-31)**: `12-24` 잔여 3편 `genshin-starrail-wuwa-stamina-routine-guide` · `maplestory-weekly-boss-crystal-guide` · `lol-aram-mayhem-augment-guide` 를 실출처로 다시 대조해(2026-12-31 열람) 본문을 정정하고 3편 출처 `verified_at`·`updated_at` 을 2026-12-31 로 올렸습니다(→ 22·27·28순위). **2026-12-24 잔여 0편 · 28/28편 100% 최신화(12-30 21편 + 12-31 7편).** 상세 근거는 `docs/250a-guide-recheck.md`.

## 0. 요약

1. **가이드 신선도 TOP 10 요약** — 전체 표와 가이드별 출처 재확인 순서는 `docs/228a-guide-lastmod-priority.md` §4 에 그대로 두고, 여기서는 TOP 10만 표로 요약한다(장문 표 복사 없음). `data/guides/*.json` 28편에서 다시 계산한 TOP 10 이 228-A 표와 일치함을 `tests/229a` 가 검증한다.
2. **운영 분석 SQL 2종 현행 스키마 검증** — ① 결과 0건 검색어 TOP 20 ② 14일 KST 재검색률(관찰 완료 브라우저 코호트). `nextjs-app/supabase/migrations/001_init_production.sql`(149-A) + `006_analytics_dimensions.sql`(173-A) 의 **실제 테이블·컬럼**(`public.search_events` 8열, 006 `game_slug` 포함)과 100% 일치하며 `is_test = false` 필터를 반영했다. `pglast` 구문 파싱 + 마이그레이션 컬럼 전수 대조를 `tests/229a` 에서 통과한다.
3. **한계** — 이 환경에는 PostgreSQL **서버** 바이너리(`postgres`·`initdb`·`pg_ctl`)가 없고 운영 Supabase 에도 접속하지 않는다. 따라서 검증은 **정적 파싱 + 스키마 컬럼 대조**까지이며, 실제 실행 결과·적재 행은 이 문서로 확인하지 않는다(122-A·150-A·194-A 와 같은 한계).

---

## 1. 가이드 신선도 TOP 10 핵심 요약 — 전체 표는 `docs/228a-guide-lastmod-priority.md` §4

- **전체 우선순위표(12-30 갱신 21편 + 12-31 갱신 7편 = 28편 100%)와 가이드별 출처 재확인 순서는 228-A 문서에 있다.** 이 문서는 그 표를 복사하지 않고 TOP 10만 요약한다.
- 기준: 새 빌드 `dist/sitemap.xml` 실측 **156 URL** · 가이드 글 URL **84**(가이드 28편 × 3언어 `ko`/`en`/`zh-hant`) + `/guides/` 목록 3.
- `lastmod = max(updated_at, sources[].verified_at)` (`scripts/build.py::guide_updated`, 220-A) — 12-24 이후 갱신된 가이드는 **28편** 전부(12-30 21편 + 12-31 7편)(240-A: `silver-palace-equipment-build-guide` Prydwen·Game8 대조 · 234-A: `gta-6-release-map-characters-guide` · 237-A: `silver-palace-district-exploration-guide` · 240-A: `new-releases-2027` 공식 출처 재확인 · 241-A: `silver-palace-gacha-pity-system-guide` 공식 서한·Prydwen·Game8 대조 · `silver-palace-reroll-banner-guide` 공식 서한·커뮤니티 재확인 · 242-A: `silver-palace-world-detective-combat` · `silver-palace-launch-platform-checklist` · `ananta-beginner-guide` 실열람 대조 · `ananta-nova-city-map-guide` 공식 사이트 지역 카드 대조 · 243-A: `ananta-preregistration-guide` 새 카운터·마일스톤 보상 대조 · `ananta-characters-explained` · `silver-palace-team-attributes-stamina` · `ananta-combat-damage-basics` 실출처 재확인 · 244-A: `silver-palace-boss-combat-guide`·`silver-palace-beginner-progression-guide`·`silver-palace-combat-reactions-team-guide` 1.0 인게임 확인 기준 정정·재확인 · 245-A: `silver-palace-characters-free`·`silver-palace-boss-gate-guide`·`silver-palace-daily-vitality-farming-guide`·`silver-palace-endgame-hotel-guide` 1.0 인게임 확인 기준 정정·재확인 → 모두 2026-12-30 · 250-A: `genshin-starrail-wuwa-stamina-routine-guide`·`maplestory-weekly-boss-crystal-guide`·`lol-aram-mayhem-augment-guide` 실출처 대조·정정 → 2026-12-31).
- 분포: **2026-12-15 0편 · 2026-12-16 0편 · 2026-12-24 0편 · 2026-12-30 21편 · 2026-12-31 7편** → **28/28편 100% 최신화** (250-A 가 12-24 마지막 3편을 12-31 로 올려 **12-24 잔여 0편**).
- 우선순위 규칙: ① lastmod 오름차순 ② 같은 날짜면 출처 확인일(`verified_at`) 오래된 편 먼저 ③ 출처 수 많은 편 먼저 ④ slug 사전순.
- 재확인 절차(228-A 문서 §3): 출처를 **실제로 열어** 수치·날짜가 지금도 맞는지 확인한 날만 `verified_at`·`updated_at` 을 갱신한다. **날짜만 올리지 않는다.**

### TOP 10 (스냅샷 · `data/guides/*.json` 실측 · 2026-12-31 · 250-A 갱신)

| 순위 | slug | 제목(ko) | lastmod | 출처 수 | 첫 재확인 출처(공식 우선) |
|---:|---|---|---|---:|---|
| 1 | `silver-palace-equipment-build-guide` | 실버 팰리스 장비 세팅 | 2026-12-30 | 12 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |
| 2 | `gta-6-release-map-characters-guide` | GTA 6 출시일·지도·주인공 | 2026-12-30 | 9 | 록스타 게임즈 — Grand Theft Auto VI 공식 페이지 — https://www.rockstargames.com/VI |
| 3 | `silver-palace-district-exploration-guide` | 실버 팰리스 실버니아 탐험 | 2026-12-30 | 9 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |
| 4 | `new-releases-2027` | 2027년 신작 셋 비교 | 2026-12-30 | 8 | PR TIMES 2026-08-26 — 아난타 일정 — https://prtimes.jp/main/html/rd/p/000000668.000071247.html |
| 5 | `silver-palace-gacha-pity-system-guide` | 실버 팰리스 뽑기·천장 구조 | 2026-12-30 | 8 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |
| 6 | `silver-palace-reroll-banner-guide` | 실버 팰리스 리세마라 방법 | 2026-12-30 | 8 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |
| 7 | `silver-palace-boss-gate-guide` | 실버 팰리스 보스 12종·게이트 공략 | 2026-12-30 | 20 | 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 |
| 8 | `silver-palace-boss-combat-guide` | 실버 팰리스 보스전 공략 | 2026-12-30 | 16 | 엘리멘타 「탐정 실전 매뉴얼 I」 (2026-12-11) — 스턴·취약·처형 공식 정의 — https://silverpalace.elementagames.com/ko-kr/newsDetail?id=220 |
| 9 | `silver-palace-daily-vitality-farming-guide` | 실버 팰리스 일일·주간 루틴 | 2026-12-30 | 16 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |
| 10 | `silver-palace-endgame-hotel-guide` | 실버 팰리스 엔드게임 공략 | 2026-12-30 | 14 | 실버 팰리스 공식 사이트 (한국어) — https://silverpalace.elementagames.com/ko-kr/ |

- TOP 10 은 모두 lastmod **2026-12-30 10편**(1~10순위: `silver-palace-equipment-build-guide` 1순위 · `gta-6-release-map-characters-guide` 2순위 · `silver-palace-district-exploration-guide` 3순위 · `new-releases-2027` 4순위 · `silver-palace-gacha-pity-system-guide` 5순위 · `silver-palace-reroll-banner-guide` 6순위 · `silver-palace-boss-gate-guide` 7순위 · `silver-palace-boss-combat-guide` 8순위 · `silver-palace-daily-vitality-farming-guide` 9순위 · `silver-palace-endgame-hotel-guide` 10순위)이다. 11~21순위는 12-30 갱신 나머지 11편(`silver-palace-world-detective-combat` 11순위 · `silver-palace-beginner-progression-guide` 12순위 · `silver-palace-combat-reactions-team-guide` 13순위 · `silver-palace-characters-free` 14순위 · `silver-palace-launch-platform-checklist` 15순위 · `ananta-beginner-guide` 16순위 · `ananta-preregistration-guide` 17순위 · `ananta-characters-explained` 18순위 · `silver-palace-team-attributes-stamina` 19순위 · `ananta-combat-damage-basics` 20순위 · `ananta-nova-city-map-guide` 21순위)이고, 22~28순위는 12-31 갱신 7편(250-A `genshin-starrail-wuwa-stamina-routine-guide` 22순위 · 247-A `silver-palace-party-synergy-guide` 23순위 · `silver-palace-thinking-experiment-guide` 24순위 · `silver-palace-weapons-implements-guide` 25순위 · `silver-palace-reroll-tier-guide` 26순위 · 250-A `maplestory-weekly-boss-crystal-guide` 27순위 · `lol-aram-mayhem-augment-guide` 28순위)이다. 12-15·12-16·12-24 편은 243-A·247-A·250-A 로 0편이 됐다.
- 12-30 재확인 21편(`silver-palace-equipment-build-guide` 1순위 · 234-A `gta-6-release-map-characters-guide` 2순위 · 237-A `silver-palace-district-exploration-guide` 3순위 · `new-releases-2027` 4순위 · 241-A `silver-palace-gacha-pity-system-guide` 5순위 · `silver-palace-reroll-banner-guide` 6순위 · 245-A `silver-palace-boss-gate-guide` 7순위 · 244-A `silver-palace-boss-combat-guide` 8순위 · 245-A `silver-palace-daily-vitality-farming-guide` 9순위 · 245-A `silver-palace-endgame-hotel-guide` 10순위 · 242-A `silver-palace-world-detective-combat` 11순위 · 244-A `silver-palace-beginner-progression-guide` 12순위 · 244-A `silver-palace-combat-reactions-team-guide` 13순위 · 245-A `silver-palace-characters-free` 14순위 · 242-A `silver-palace-launch-platform-checklist` 15순위 · 242-A `ananta-beginner-guide` 16순위 · 243-A `ananta-preregistration-guide` 17순위 · 243-A `ananta-characters-explained` 18순위 · 243-A `silver-palace-team-attributes-stamina` 19순위 · 243-A `ananta-combat-damage-basics` 20순위 · 241-A `ananta-nova-city-map-guide` 21순위, lastmod 2026-12-30)은 1~21순위로, 12-31 7편(250-A `genshin-starrail-wuwa-stamina-routine-guide` 22순위 · 247-A `silver-palace-party-synergy-guide` 23순위 · `silver-palace-thinking-experiment-guide` 24순위 · `silver-palace-weapons-implements-guide` 25순위 · `silver-palace-reroll-tier-guide` 26순위 · 250-A `maplestory-weekly-boss-crystal-guide` 27순위 · `lol-aram-mayhem-augment-guide` 28순위, lastmod 2026-12-31)은 맨 뒤로 밀렸다.
- 228-A 문서의 공식 출처 판정·가이드별 재확인 순서는 **병합 전 PR #400 기준**이다. 이 문서의 TOP 10 표는 같은 데이터(`data/guides/*.json`)로 독립 계산해 일치를 확인했다.
---

## 2. 운영 분석 SQL 2종 — 현행 스키마 100% 일치

### 2.1 현행 스키마 기준선 (실측 · 마이그레이션 원문)

근거 파일:

- `nextjs-app/supabase/migrations/001_init_production.sql` (149-A) — `public.search_events` · `public.page_views` · 호환 뷰 `public.page_events`(→ `page_views`, `security_invoker`)
- `nextjs-app/supabase/migrations/006_analytics_dimensions.sql` (173-A) — `public.search_events.game_slug` · `public.page_views.device_class`
- (`003`·`004`·`005`·`007` 은 LFG·프로필·알림 설정 테이블이며 두 분석 테이블의 컬럼을 바꾸지 않는다.)

| 테이블 | 실제 컬럼 (001 + 006 기준) | 이 문서 SQL 이 쓰는 컬럼 |
|---|---|---|
| `public.search_events` | `id` · `created_at` · `session_id` · `query_norm` · `results` · `lang` · `is_test` · `game_slug`(006) | `id`, `created_at`, `session_id`, `query_norm`, `results`, `is_test`, `game_slug` |

- **없는 컬럼을 쓰지 않는다** — `search_events` 에 `query`·`search_term`·`device`·`term_key`·`occurred_at` 컬럼은 없다(113-A 제안 초안의 `occurred_at`·`term_key` 는 채택되지 않았다). `113-A`·`116-A`·`122-A`·`149-A`·`150-A`·`151-A`·`173-A`·`194-A` 흐름에서 실제 정본은 `001`(+`006`) 하나다.
- **공통 제외 규칙**: `is_test = false` 만 집계(= `is_test = true` 테스트 트래픽은 모든 집계에서 제외) · `results < 0`(목록 없음, unknown)은 비율·순위 계산에서 제외 · 결과 0건 TOP 20 개별 행에서는 1자 검색어(`char_length(query_norm) = 1`)를 제외 · 창은 KST 달력일 **반열린 구간 `[D-13 00:00 KST, D+1 00:00 KST)` = 14일**.
- **방어 마스킹**: 스키마 CHECK·BEFORE 트리거(`search_events_guard_pii_trg`)가 이미 PII 를 막지만, 리포트에서 이메일·URL·전화·주민번호·카드·긴 숫자열을 `query_safe` 로 한 번 더 마스킹한다(116-A `scripts/search_pii_guard.py` 와 같은 범주).
- **Supabase SQL Editor 호환**: SQL Editor 에는 `$1` 바인딩이 없으므로 기준일을 `(now() at time zone 'Asia/Seoul')::date` 로 잡는다. 특정 게임 허브만 보려면 `params.game_filter` 를 `'lol'` · `'tft'` · `'silver-palace'` 처럼 바꾼다(006 `search_events.game_slug` · null = 전체).
- 이 두 SQL 은 `nextjs-app/supabase/analytics_daily_ops.sql` 의 ④(실측 0건 검색어 TOP 20) · ⑤(14일 KST 재검색률 코호트)와 **같은 창·제외·정렬 규칙**을 이어받아, 위 `game_filter`(006 `game_slug`)만 선택 차원으로 더했다.

**검증 방법 [실측]** — `tests/229a` 가 이 문서의 ```sql 블록 2개를 `pglast`(PostgreSQL 파서)로 단일 `SelectStmt` 파싱하고, `001`~`007` 마이그레이션에서 뽑은 `public.search_events` 실제 컬럼 집합과 모든 컬럼 참조를 대조한다. DML·DDL 0건, `is_test = false` 필터 존재, `limit 20` 존재도 함께 확인한다.

### 2.2 SQL ① — 결과 0건 검색어 TOP 20 (최근 14일 KST 창 · `is_test = false`)

**언제**: 매일 운영 점검 첫 번째. **무엇을**: 창 안에서 `results = 0` 이 1건 이상인 검색어를 0건 수 내림차순으로 상위 20개까지. `hubs` 는 그 검색어가 들어온 게임 허브(`game_slug`, null 은 `-`), `zero_then_researched` 는 그 0건 이벤트 뒤 +1~+14일 KST 안에 같은 검색어를 다시 검색(`results >= 0`)한 적이 있는지다. 나온 1~3개만 시트 보강·별칭 후보로 본다.

```sql
-- 229-A SQL ①: 결과 0건 검색어 TOP 20 — 최근 14일 KST 창 · is_test = false · 스키마 001(+006)
with params as (
  select
    (now() at time zone 'Asia/Seoul')::date as report_date,
    null::text as game_filter   -- 특정 게임만 보려면 'lol' · 'tft' · 'silver-palace' 등(006 search_events.game_slug). null = 전체
),
bounds as (
  select
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul' as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul' as win_end
  from params p
),
prepared as (
  select
    e.id,
    e.created_at,
    e.results,
    e.is_test,
    e.game_slug,
    case
      when e.query_norm is null then null
      when btrim(e.query_norm) = '' then null
      when e.query_norm ~* '[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+'
        or e.query_norm ~* '(https?://|www\.)'
        or e.query_norm ~* '\+?[0-9][0-9[:space:]().-]{7,}[0-9]'
        or e.query_norm ~* '(^|[^0-9])0[0-9]{1,2}[-.[:space:]]?[0-9]{3,4}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])1[5-9][0-9]{2}[-.[:space:]]?[0-9]{4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])[0-9]{6}[- ]?[0-9]{7}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])([0-9]{4}[-[:space:]]?){3}[0-9]{1,4}([^0-9]|$)'
        or e.query_norm ~* '(^|[^0-9])[0-9]([-[:space:]]?[0-9]){12,18}([^0-9]|$)'
      then null
      else btrim(regexp_replace(e.query_norm, '[[:space:]]+', ' ', 'g'))
    end as query_norm
  from public.search_events e
),
valid_all as (
  select pr.id, pr.created_at, pr.results, pr.query_norm, pr.game_slug
  from prepared pr
  where pr.is_test = false
    and pr.query_norm is not null
    and pr.results >= 0
),
win as (
  select v.id, v.created_at, v.results, v.query_norm, v.game_slug
  from valid_all v
  cross join bounds b
  cross join params p
  where v.created_at >= b.win_start
    and v.created_at <  b.win_end
    and (p.game_filter is null or v.game_slug = p.game_filter)
),
terms as (
  select
    w.query_norm,
    count(*)                                            as n,
    count(*) filter (where w.results = 0)               as zero_results,
    round((count(*) filter (where w.results = 0))::numeric * 100
          / nullif(count(*), 0), 2)                     as zero_rate_pct,
    max(w.created_at)                                   as last_at,
    string_agg(distinct coalesce(w.game_slug, '-'), ',') as hubs
  from win w
  group by w.query_norm
),
terms_researched as (
  select
    t.query_norm,
    t.n,
    t.zero_results,
    t.zero_rate_pct,
    t.last_at,
    t.hubs,
    exists (
      select 1
      from win z
      where z.query_norm = t.query_norm
        and z.results = 0
        and exists (
          select 1
          from valid_all r
          cross join params p
          where r.query_norm = z.query_norm
            and r.id <> z.id
            and (p.game_filter is null or r.game_slug = p.game_filter)
            and r.created_at >= (((z.created_at at time zone 'Asia/Seoul')::date + 1)::timestamp  at time zone 'Asia/Seoul')
            and r.created_at <  (((z.created_at at time zone 'Asia/Seoul')::date + 15)::timestamp at time zone 'Asia/Seoul')
        )
    ) as zero_then_researched
  from terms t
)
select
  row_number() over (
    order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
  ) as rank,
  query_norm,
  hubs,
  n,
  zero_results,
  zero_rate_pct,
  to_char(last_at at time zone 'Asia/Seoul', 'YYYY-MM-DD HH24:MI:SS') as last_kst,
  zero_then_researched
from terms_researched
where zero_results >= 1
  and char_length(query_norm) >= 2
order by zero_results desc, n desc, last_at desc, query_norm collate "C" asc
limit 20;
```

### 2.3 SQL ② — 14일 KST 재검색률 (관찰 완료 브라우저 코호트 · `is_test = false`)

**무엇을**: 창에서 결과 0건을 받은 검색 이벤트 중, **관찰 기간이 끝난 브라우저**(`first_seen <= report_date - 14`)의 0건 이벤트가 +1~+14일 KST 안에 같은 검색어를 다시 검색(`results >= 0`, 자기 자신 제외)한 비율. 관찰이 덜 찬 브라우저는 분모에서 빼고 `excluded_incomplete_events`·`incomplete_browsers` 로 따로 센다. `researched_rate_pct = round(분자 ÷ 분모 × 100, 2)`, 분모 0 이면 null.

```sql
-- 229-A SQL ②: 14일 KST 재검색률 — 관찰 완료 브라우저 코호트 · is_test = false · 스키마 001(+006)
with params as (
  select
    (now() at time zone 'Asia/Seoul')::date as report_date,
    null::text as game_filter   -- 특정 게임만 보려면 'lol' · 'tft' · 'silver-palace' 등(006 search_events.game_slug). null = 전체
),
bounds as (
  select
    (p.report_date - 13)::date                                   as first_day,
    p.report_date                                                as last_day,
    (p.report_date - 13)::timestamp at time zone 'Asia/Seoul'    as win_start,
    (p.report_date + 1)::timestamp  at time zone 'Asia/Seoul'    as win_end
  from params p
),
browser_first as (
  select
    e.session_id                                        as browser_key,
    min((e.created_at at time zone 'Asia/Seoul')::date) as first_seen
  from public.search_events e
  where e.is_test = false
  group by e.session_id
),
complete_browsers as (
  select bf.browser_key
  from browser_first bf
  cross join params p
  where bf.first_seen <= p.report_date - 14
),
win as (
  select e.id, e.created_at, e.session_id, e.query_norm, e.results, e.game_slug
  from public.search_events e
  cross join bounds b
  cross join params p
  where e.created_at >= b.win_start
    and e.created_at <  b.win_end
    and e.is_test = false
    and (p.game_filter is null or e.game_slug = p.game_filter)
),
zero_all as (
  select
    w0.id, w0.created_at, w0.session_id, w0.query_norm, w0.game_slug,
    (w0.created_at at time zone 'Asia/Seoul')::date as zero_date
  from win w0
  where w0.results = 0
),
zero_events as (
  select ze.id, ze.query_norm, ze.created_at, ze.zero_date, ze.game_slug
  from zero_all ze
  join complete_browsers cb on cb.browser_key = ze.session_id
),
researched as (
  select
    re.id,
    exists (
      select 1
      from public.search_events r
      cross join params p
      where r.query_norm = re.query_norm
        and r.is_test = false
        and r.results >= 0
        and r.id <> re.id
        and (p.game_filter is null or r.game_slug = p.game_filter)
        and r.created_at >= ((re.zero_date + 1)::timestamp  at time zone 'Asia/Seoul')
        and r.created_at <  ((re.zero_date + 15)::timestamp at time zone 'Asia/Seoul')
    ) as is_researched
  from zero_events re
)
select
  (select count(*) from zero_events)                         as zero_result_events,
  count(*) filter (where is_researched)                      as researched_events,
  round(
    (count(*) filter (where is_researched))::numeric * 100
    / nullif(count(*), 0), 2
  )                                                          as researched_rate_pct,
  (select count(*) from zero_all za
    where za.session_id not in (select cb.browser_key from complete_browsers cb))
                                                             as excluded_incomplete_events,
  (select count(distinct za.session_id) from zero_all za
    where za.session_id not in (select cb.browser_key from complete_browsers cb))
                                                             as incomplete_browsers,
  (select count(*) from win w
    where w.results < 0
      and w.session_id in (select cb.browser_key from complete_browsers cb))
                                                             as unknown_results_events,
  (select count(*)
     from public.search_events e
     cross join bounds b
    where e.created_at >= b.win_start
      and e.created_at <  b.win_end
      and e.is_test = true)                                  as test_events_excluded
from researched;
```

### 2.4 읽는 법 (계약 요약)

| 항목 | 값 |
|---|---|
| 창 | KST 달력일 `[D-13 00:00, D+1 00:00)` = UTC `[D-14 15:00Z, D 15:00Z)` · 반열린 구간 |
| 기준일 D | `(now() at time zone 'Asia/Seoul')::date` (Supabase SQL Editor 그대로 실행) |
| 제외 | `is_test = true` · `results < 0`(unknown) · 결과 0건 TOP 20 개별 행은 `char_length(query_norm) < 2` |
| 정렬 (SQL ①) | `zero_results DESC, n DESC, last_at DESC, query_norm COLLATE "C" ASC` → `rank 1..20` |
| 재검색 판정 | `zero_date + 1일 00:00 KST <= r.created_at < zero_date + 15일 00:00 KST` · 같은 `query_norm` · `results >= 0` · `r.id <> zero.id` |
| 코호트 (SQL ②) | `session_id`(30분 anchor UUID) · `first_seen = min(KST date, is_test=false 전체 이력)` · 관찰 완료 `first_seen <= D-14` |
| `game_filter` | null = 전체 · 값 = 006 `search_events.game_slug`(예 `lol` · `tft` · `silver-palace`) 로 창·재검색을 같은 게임으로 제한 |

---

## 3. 스테일 테스트 정합 메모 (229-A 범위)

- **127-A** — 쿠폰 D-day·상태 2건을 고정 기준일(2026-12-26) 대신 실행일(KST) 기준 상대 판정으로 바꿨다(`PJ2KEBRAYSRM` 은 2026-12-29 만료 → 196-A·#384 로 `dead`, `10M1NTRNR` 은 2026-12-31 만료 → 제보만 유지). TFT 기준일 1건은 날짜 하드코딩 대신 허브 ↔ `patch-pipeline` ↔ `apps.json` 3자 일치 + 실제 날짜·미래 아님만 확인한다.
- **220-A** — 허브 `lastmod` 고정 날짜 기대값 대신 `data/apps.json updated` ∪ `patch-pipeline checked_at` ∪ 허브 데이터 기준일의 최댓값(빌드일 이하)에서 파생해 대조한다(lol 은 222-A `data/lol/synergy-counter-meta.json` `generated_at` 12-30 반영).
- **099-C** — 메이플 패치 버전 하드코딩 `1.2.422(4)` 를 허브 `#maple-data.patch.current`(현재 `1.2.422(5)` · 218-B 동기화) 를 따라가게 바꿨다.
- **189-A** — 쿠폰 스냅샷(2026-12-28 14:00 · 활성 40)의 `source_ssot_sha256` 을 현재 SSOT(`eb063335…`, 196-A 적용)가 아니라 스냅샷 당시 SSOT(`c02c8470…`, 196-A 이전)와 비교하게 고쳤다(스냅샷 파일 무수정).
- **117-A** — `tests/117a` 의 기준 시각을 2026-12-30 16:00 KST 로 현행화하고, 196-A(#384) `PJ2KEBRAYSRM` 만료 전환(활성 40→39 · 공식 확인 15→14 · U5 D-1 이 warn 이라 warn 48→49 · info 2→0)에 맞춰 문서 §3.3·`<!-- 117A-AUDIT -->` 스냅샷을 재생성했다(문서 §3.4 규칙 "SSOT가 바뀌면 이 블록을 재생성"). §2 의 2026-12-25 조사 기록은 그대로다.
