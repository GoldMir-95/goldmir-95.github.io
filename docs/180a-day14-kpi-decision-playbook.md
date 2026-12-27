# 180-A — Day 14 KPI 의사결정 플레이북 (1차 검증 KPI → 2단계 확장 1페이지 런북)

> 180-A · 2026-12-27 KST · Pickle · **내부 운영 문서**
> 기준 `origin/source` `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`
> 짝 산출물: `scripts/export_gsc_indexing_urls.py`(색인 요청 우선순위) · `scripts/audit_zero_query_coverage.py`(0건 검색어 커버리지 분리) · `tests/180a/` · 이 문서
> **Draft PR 전용** — 병합·운영 배포·실제 DB 적용은 별도 승인 사항이다(이 문서는 절차만 적은 런북이며 아무것도 켜지 않는다).

> **공개 UI 노출 0건** — 이 문서의 1차 KPI·수익화 조건은 **내부 판단 기준**이다. 사용자 공개 UI(화면·문구·배지·툴팁·메타)에 표시하지 않는다 — 0건.
> `site_visible=false`(143-A 리포트) · `ugc_enabled_games` 는 **서버 전용** 환경변수(`NEXT_PUBLIC_` 접두 금지 — 브라우저 번들에 목록을 싣지 않는다) · KPI 수치를 사이트 문구로 쓰지 않는다. 공개 페이지에는 "200명", "15%", "게이트", "수익화 조건" 같은 내부 기준을 적지 않는다.

---

## 0. 30초 요약

| 판정 (14일 KST, 게임별) | 이 액션만 한다 | 열지 않는다 |
|---|---|---|
| **PASS** (두 KPI 모두 달성) | 검증 통과 게임 **한정** `ugc_enabled_games` 오픈 → 한줄 팁(1~3게임·검수제) → LFG 최소 단계 | — |
| **FAIL** (하나라도 미달) | 원인 분해 체크리스트(유입경로 · 0건 검색어 · 모바일 UX) → 다음 14일 실험 루프 | `ugc_enabled_games` · 한줄 팁 · LFG 전부 |
| **PENDING_DATA** (측정 없음) | **미달과 같은 분기** — 먼저 수집 경로를 점검한다. 수치를 지어내지 않는다 | 동일 |

현재(2026-12-27): 실측 수집 없음 → 14개 게임 전부 `PENDING_DATA` → **② 미달 분기**로 간다.

---

## 1. 1차 검증 KPI — 정의 · 경계 · 판정 명령

| # | KPI | key | 목표 | 연산자 | 경계 (실측) | 측정 없음 |
|---|---|---|---|---|---|---|
| ① | 첫 검색 브라우저 | `first_search_browsers` | **200 이상** | `>=` | 199 **FAIL** · 200 **PASS** · 201 PASS | `null` → `PENDING_DATA` |
| ② | 14일 KST 재검색률 | `research_rate_14d_pct` | **15.0% 이상** | `>=` | 14.9 **FAIL** · 15.0 **PASS** · 15.01 PASS | `null` → `PENDING_DATA` |
| — | 종합 | `decision` | ①·② 모두 PASS | — | FAIL 하나라도 → FAIL · FAIL 없이 미측정 → PENDING_DATA | — |

- **재사용만 한다(새 계산기 없음)** — 정의·계산은 125-A `scripts/kpi_report_125a.py`, 게임별 판정은 143-A `scripts/evaluate_kpi_gate.py`.
- 측정 창 `[D-13 00:00 KST, D+1 00:00 KST)`(14개 KST 달력일 · 반열린 구간). 14일 KST 재검색률은 `first_seen <= D-14` 인 **관찰 완료 브라우저**가 있어야 분모가 생긴다.
- 판정 규칙: 값 없음·비수치·NaN/Inf·비율이 0~100 밖 → `PENDING_DATA` · 임계치 이상 → `PASS` · 미만 → `FAIL`. **PENDING_DATA 를 FAIL 로 적지 않는다 · 가짜 실측 수치를 만들지 않는다.**
- 게임별 `ugc_open_eligible = (decision == PASS)` — 후보 표시일 뿐, 실제 오픈은 아래 2단계 절차의 플래그를 운영자가 켠다(기본 false).

### 판정 명령 (D = 판정 기준일, KST)

```bash
# 1) 측정 요약 JSON 으로 게임별 판정 리포트 만들기
python3 scripts/evaluate_kpi_gate.py \
  --input reports/kpi-measurements-<D>.json \
  --report-date <D> --format json --out reports/kpi-<D>.json

# 2) 입력이 없으면 전 게임 PENDING_DATA (가짜 수치 없음)
python3 scripts/evaluate_kpi_gate.py --format json
```

측정 요약 JSON(게임별 수치만; 이벤트 원본을 줘도 된다):

```json
{"report_date": "2026-12-27",
 "games": {"tft": {"first_search_browsers": 210, "research_rate_14d_pct": 15.0}}}
```

> 실측이 0 인 지금은 리포트의 모든 `value` 가 `null`, `decision` 은 `PENDING_DATA` 다. 125-A 합성 표본(`synthetic_sample`)은 경계 검증용 예시이며 실측이 아니다.

---

## 2. 분기 ① — 달성 시: PASS 게임 **한정** 최소 오픈 (점진 활성화)

**절대 규칙** — PASS 가 아닌 게임(FAIL·PENDING_DATA·측정 없음·리포트에 없는 게임)은 목록에 넣지 않는다. `toggle_ugc_flag.py` 는 그런 게임이 `--enable` 에 들어오면 작업 전체를 차단(종료 코드 3 · 파일 미기록)한다.

### 2-1. Feature Flag `ugc_enabled_games` (150-A 계약 · 151-A CLI)

```bash
# dry-run — 무엇이 켜지고 무엇이 빠지는지 먼저 확인 (기본이 dry-run)
python3 scripts/toggle_ugc_flag.py --report reports/kpi-<D>.json --enable <PASS 게임 slug,…>

# 승인된 경우에만 적용
python3 scripts/toggle_ugc_flag.py --report reports/kpi-<D>.json --enable <PASS 게임 slug,…> \
  --apply --env-file .env.local
```

- 값은 쉼표 구분 게임 slug(`ugc_enabled_games=tft,lol`). **서버 전용 환경변수**·빈 값 `ugc_enabled_games=` = 즉시 킬 스위치(전부 잠금). `--clear` 로 빈 목록을 쓴다.
- 판정 문자열만 믿지 않는다 — CLI 가 수치를 임계치로 **다시 계산**해 더 보수적인 쪽을 쓴다(199/14.9 는 FAIL). PASS 가 아닌 게임이 현재 목록에 남아 있으면 다음 목록에서 뺀다.
- 차단 동작: `nextjs-app/src/lib/feature-flags.ts` 의 `getFeatureGateStatus` — 기능(`tips`·`lfg`·`profile`·`overlay`) · 게임 지원 · `ugc_enabled_games` 포함 · 게임 KPI 2개 PASS **모두** 충족해야 열린다(fail closed). 꺼진 게임의 `/api/tips` 는 403 `ugc_feature_disabled`.
- `overlay` 는 지원 게임이 3종(`tft`·`lol`·`silver-palace`)뿐이다.

### 2-2. 한줄 팁(미니멀 UGC) — 1~3게임 · 검수제 · 점진

| 단계 | 시점 | 켜는 것 | 확인 |
|---|---|---|---|
| T1 | D+0~D+3 | PASS 게임 중 **1~3개만** `public.game_tip_features.feature_enabled=true` (`kpi_decision='PASS'`). 팁은 `status='pending'` → 운영자 검수 후 `published` | 유입 0건·스팸 0건 |
| T2 | D+4~D+7 | 문제 없으면 PASS 게임 전체로 확장 | 신고·오탐 0건 유지 |
| 중지 | 즉시 | 그 게임 `feature_enabled=false` | 1건이라도 신고·PII 오탐 |

- 스키마·제약은 143-A `supabase/migrations/143a_ugc_tips.sql` — `body` 1~120자(초과는 잘라내지 않고 거부) · HTML/XSS 금지 · PII CHECK · `status IN ('pending','published','hidden','rejected')` · 기본 거부 RLS.
- 서버 가드 `scripts/ugc_moderation_guard.py` — 정규화 → 120자 → 제어문자 → XSS → PII(116-A 패턴) → 금칙어 → 레이트 리밋 **브라우저/IP 해시당 분당 3 · 일당 10**.
- API 계약(147-A/148-A `/api/tips`): GET 200 · POST 201 · 403 `ugc_feature_disabled` · 422 `invalid_tip` · 429 `rate_limited` · 409 `duplicate_tip` · 503 `storage_not_configured`.

### 2-3. LFG(목적 기반 파티) — 최소 한 단계씩

| 단계 | 시점 | 범위 | 확인 |
|---|---|---|---|
| L1 | D+3~D+7 | PASS 게임 **1개** · Duo(2인)만 · 익명 핸들만(`^[a-z0-9_]{3,24}$`) · 만료 24h | 자동 숨김 0건 |
| L2 | D+8~ | PASS 게임 전체 · LFG 정원 공개 | 3신고 자동 숨김 · 24h 쿨다운 동작 |
| 중지 | 즉시 | LFG 탭 닫기(`ugc_enabled_games` 에서 게임 제거 또는 `--clear`) | 자동 숨김 2건/24h 초과·신고 급증 |

- 기반: 144-A `lfg_posts`·`gamer_profiles`(003) · 매너 투표·실시간(004) · 152-A `scripts/lfg_ops_maintenance.py`(3신고 자동 숨김 · 24h 쿨다운 · 매너 점수 · 만료 청소) · 144-A `scripts/lfg_safety_and_cleanup.py`(PII·XSS 필터 · 차단 양방향 제외 · 정원 compare-and-set).

### 2-4. 오픈 후 7일 체크리스트 (롤백 포함)

- [ ] `ugc_enabled_games` 에 **PASS 게임만** 들어 있다(비-PASS 0).
- [ ] `/api/tips?game=<g>` — PASS 게임 200 · 비-PASS 게임 403 `ugc_feature_disabled`.
- [ ] 신규 팁이 `pending` 으로 쌓이고, 검수 없이 `published` 되는 경로가 없다.
- [ ] 0건 검색어 상위 클러스터가 줄었는지 `audit_zero_query_coverage.py` 로 확인 · 14일 재검색률 악화 없음.
- [ ] **롤백 리허설**: `toggle_ugc_flag.py --report … --clear --apply …` → 모든 게임 잠금 확인(킬 스위치).
- [ ] 미검증 한계 명시: 실제 Supabase 적용·Next.js 라우트 실호출은 이 저장소(정적 사이트·DB 연결 없음) 밖에서 별도 승인 후 확인한다.

---

## 3. 분기 ② — 미달(또는 PENDING_DATA) 시: 원인 분해 → 다음 14일 실험 루프

### 3-1. 원인 분해 체크리스트 (카테고리별 · 순서대로)

**A. 유입경로 (검색 유입이 애초에 들어오는가)**
- [ ] GSC·네이버 서치어드바이저에 sitemap 이 제출돼 있고 오류 0인지 확인(외부 콘솔 — 로그인은 사용자 영역 · 스크립트는 "not_checked_login_required" 로 분리 기록).
- [ ] 색인 요청 우선순위 상위 URL 부터 수동 색인 요청:
  `python3 scripts/export_gsc_indexing_urls.py --limit 50 --out reports/180a-indexing-top50.tsv` (JSON: `--format json`). P1(1~20위) → P2(21~50위) 순.
- [ ] 3대 주력 허브(LoL·TFT·실버 팰리스)와 최근 갱신(`lastmod` 3일 이내) 페이지가 상위인지, canonical 불일치 0인지(`--strict` 로 확인).
- [ ] 로컬 색인 누락 점검: `python3 scripts/audit_seo_indexing.py` (오류 0 · 경고 0).
- [ ] 노출·클릭·CTR(콘솔 내보내기) · 유입 소스(검색·직접·소셜·리퍼럴)를 14일 전과 비교해 **어느 채널이 빠졌는지** 한 줄로 적는다.

**B. 0건 검색어 (검색은 있는데 결과가 없다)**
- [ ] 0건 검색어 클러스터 JSON 확보(168-A `scripts/cluster_zero_queries.py --out-json`) → 커버리지 감사:
  `python3 scripts/audit_zero_query_coverage.py --input clusters.json --out-tsv reports/180a-new-guides.tsv --json --out-json reports/180a-coverage.json --strict`
- [ ] `covered`(이미 data 에 있음)는 별칭·노출을 점검, `needs_new_guide` 상위만 **draft TSV**(missions 10열 · `status=draft`)로 초안 작성 → 공식 출처 확인 후 `published`.
- [ ] PII 74 패턴 차단 건수는 원문 없이 종류별로만 기록한다.
- [ ] 상위 3개 클러스터를 골라 `hub` 별로 묶는다(예: 실버 팰리스·명조·LoL).

**C. 모바일 UX (검색까지 왔는데 다시 검색하지 않는다)**
- [ ] 390×844 · 1280 두 폭: `document.scrollWidth === document.clientWidth` · 첫 화면에 검색 입력이 보이는지 · 콘솔 에러 0 · 이미지 깨짐 0.
- [ ] 검색 → 결과 → 상세 3단계에서 **결과 0건일 때 안내**(대체 검색어·허브 링크)가 있는지.
- [ ] 첫 화면 핵심 정보 노출·탭 44px 이상·오프스크린 렌더링(CLS) — `python3 tests/verify_ux_standards.py` · `python3 tests/run_js_tests.py`.
- [ ] 모바일에서 도구 15종의 계산기가 첫 화면에서 계산 가능한지(입력 → 결과 1스크롤 이내).

### 3-2. 다음 14일 실험 루프 (D0 → D+7 → D+14)

| 시점 | 할 일 | 산출물 |
|---|---|---|
| **D+0** | 세 카테고리에서 **실험 ≤3개**(카테고리당 1개 이하 — A·B·C 중 가장 약한 곳부터) 선택 · 가설·성공 기준 수치를 한 줄씩 적는다 | `reports/180a-day14-experiments-<D>.md` |
| **D+0~D+13** | 실험 실행(색인 요청 P1 20개 → 0건 상위 클러스터 draft → 모바일 수정) | PR · TSV · 초안 |
| **D+7** | 중간 점검 — 수치가 움직이는지(방향만) 확인 · 안 움직이면 같은 실험을 반복하지 말고 원인을 바꾼다 | 중간 메모 |
| **D+14** | 재측정: `evaluate_kpi_gate.py --input reports/kpi-measurements-<D+14>.json --report-date <D+14> --format json` | 판정 리포트 |
| **D+14 결정** | PASS → 분기 ① · 미달 → **원인 분해를 다시 하고 다음 14일 실험 3개 이하** | 이 문서의 다음 주기 |

- **중지/확대 규칙**: 실험은 14일 안에 하나씩만 판정한다 — 기대 지표(첫 검색 브라우저 수 또는 14일 재검색률)가 기준선보다 나아졌으면 유지·확대, 아니면 중지하고 다른 카테고리로 옮긴다.
- 실측 수치가 없을 때 `PENDING_DATA` 를 `FAIL` 로 적거나, 합성 표본을 실측으로 옮기지 않는다.

---

## 4. 가드레일 (지키지 않으면 이 런북은 무효)

1. **공개 UI 노출 0건** — 1차 KPI·수익화 조건을 사이트 화면·문구·배지·메타·툴팁 어디에도 쓰지 않는다. 노출은 내부 리포트(`reports/` · 이 문서 · 서버 환경변수)에만 둔다.
2. **PASS 게임만** — FAIL·PENDING_DATA 게임은 열지 않는다. 킬 스위치(`ugc_enabled_games=`)로 언제든 전부 잠근다.
3. **가짜 수치 0** — 측정 전에는 모든 값 `null` · `PENDING_DATA`. 경계값(199/200 · 14.9/15.0)으로만 규칙을 검증한다.
4. **승인 경계** — 병합·운영 배포·실제 Supabase/Next.js 적용·외부 콘솔 로그인은 별도 승인(사용자/메인). 이 문서와 스크립트는 읽기 전용 절차다.
5. **PII** — 0건 검색어 원문·이메일·전화·주민번호 등은 어떤 산출물에도 남기지 않는다(74 패턴 재검증 · 해시·종류만).

---

## 5. 참고 자산

| 자산 | 용도 |
|---|---|
| `scripts/evaluate_kpi_gate.py` (143-A) | 게임별 1차 KPI 판정 리포트(JSON/Markdown) |
| `scripts/kpi_report_125a.py` (125-A) | KPI 정의·경계·재검색률 계산 순수 함수 |
| `scripts/toggle_ugc_flag.py` (151-A) | 판정 리포트 → `ugc_enabled_games` 안전 토글(dry-run 기본 · PASS 외 차단) |
| `nextjs-app/src/lib/feature-flags.ts` (150-A) | 단일 게이트 헬퍼 · 킬 스위치 계약 |
| `supabase/migrations/143a_ugc_tips.sql` · `scripts/ugc_moderation_guard.py` (143-A) | 한줄 팁 스키마 · 방어(120자·XSS·PII·금칙어·레이트 리밋) |
| `scripts/lfg_ops_maintenance.py` (152-A) · `scripts/lfg_safety_and_cleanup.py` (144-A) | LFG 자동 숨김·쿨다운·매너 점수·PII/XSS 필터 |
| `scripts/export_gsc_indexing_urls.py` (180-A) | GSC·네이버 수동 색인 요청 우선순위(TSV/JSON · canonical 검증) |
| `scripts/audit_zero_query_coverage.py` (180-A) | 0건 검색어 → 기존 커버리지 분리 · 신규만 missions 10열 `draft` TSV |
| `scripts/audit_seo_indexing.py` (142-A) | 색인 누락 로컬 점검 |
| `docs/125a-release-gate-merge-sequence-and-kpi.md` · `docs/130a-kpi-gate-and-lfg-profile-schema.md` · `docs/143a-kpi-gate-and-ugc-tips.md` | 원 정의·근거 |
