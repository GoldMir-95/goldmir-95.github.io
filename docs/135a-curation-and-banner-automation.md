# 135-A — 0건 검색어 큐레이션 엔진 v2 & 마감 임박 쿠폰·패치 배너 자동화

- **기준 `source`**: `930bd9cfea372f5a0b985f8c64add3ac06e0a17f` (2026-12-26 14:36 KST 통합 배포본) → 브랜치 `feat/135a-curation-and-banner-automation`
- **기준 시각**: `2026-12-26 15:00 KST` · **1회 수행** · **Draft PR만 생성 (병합·배포 안 함)**
- **담당**: Pickle (135-A, Issue #32) — NEXA AI 작업 지시 보드 133차 §4
- **원칙**: 두 스크립트 모두 **읽기 전용·결정적**이다. `data/apps.json`·`data/guides/*.json`·`site/static/js/nexa-shared-data.js`·`data/patch-pipeline.json` 등 어떤 원본도 수정하지 않는다. 큐레이션 산출물은 **`status: draft` · `auto_publish: false` 강제**다.
- **충돌 회피**: PR #248(`data/tft/**`·`scripts/sync_tft_meta.py`) · #249(`site/extra/codes`·`site/extra/tft`·`nexa-132b.*`·`scripts/build.py`·`base.html`·`CHANGELOG.md`·`HANDOFF.md`) · #250(138~142-B, `scripts/build.py` 등) · 진행 중 `133-C`(`tests/133c/`) · `134-A`(`data/schemas/core-hub-meta.schema.json`, `scripts/audit_core_hub_links.py`) 와 **겹치는 파일 0개**. 신규 파일만 추가했다.

## 산출물

| 파일 | 역할 |
|---|---|
| `data/policies/135a-zero-result-curation-v2-rules.json` | 큐레이션 v2 정책(정규화·클러스터링·최근성 티어·가중치·등급·가드레일) |
| `scripts/curate_zero_results_v2.py` | 큐레이션 엔진 v2 (129-A `zero_result_curator.py` 를 import 해서 고도화, 129-A 무수정) |
| `scripts/build_alert_banners.py` | 마감 임박 쿠폰·예정 패치·최근 업데이트 배너 JSON 생성기 |
| `data/generated/home-alerts-banner.json` | **2026-12-26 15:00 KST 실제 생성 산출물** (135-B UI 소비용) |
| `reports/135a-curation-v2-sample.json` · `.md` | 118-A 합성 표본(top20) v2 실행 표본 (`--as-of 2026-12-26T15:00:00+09:00`) |
| `reports/135a-alert-banners-2026-12-26.md` | 2026-12-26 배너 요약(Markdown) |
| `tests/135a/test_135a_curation_and_banners.py` | 회귀 테스트(클러스터링·PII·스코어·draft 강제·D-day 경계·결정성) |
| `docs/135a-curation-and-banner-automation.md` | 이 문서(명세·예시 JSON·135-B 소비 계약) |

---

## 1. 0건 검색어 TOP 20 자동 큐레이션 엔진 정교화 (`curate_zero_results_v2.py`)

129-A 엔진(`zero_result_curator.py`)과 정책(`129a-zero-result-curation-rules.json`)은 **그대로 두고**, v2 모듈이 이를 import 해 재사용한다. 기존 `tests/129a/` 회귀는 그대로 통과한다.

### 1.1 129-A 에서 그대로 쓰는 것

- `normalize`/`squish`(공백·대소문자·NFKC 초성 복원·구두점 제거), 80자 절단(**PII 검사 뒤**), `search_pii_guard.pii_kinds`
- 입력 정리(`preprocess`): 잘못된 행·`is_test` 제외, PII 마스킹·제외, 1자 검색어 분리, 같은 `term_key` 중복 통합(합·최대·가중평균)
- 읽기 전용 인덱스(`load_index`), 검색 규칙 근사(`Matching`·`find_cover`·`detect_hub`·`find_alias_candidate`)
- 4단계 트리아지(`alias_add → faq_add → new_guide_draft → ignore_or_out_of_scope`), 노이즈 게이트, 수요 임계치(`zero_count≥2`, `score≥5.0` 또는 `researched_rate≥0.10`), guide 제외 허브(`codes/calendar/my/feed`)

### 1.2 v2 고도화 4가지

#### (1) 정규화 v2 — canonical token

토큰(최대 3토큰 구문)을 다음 순서로 접는다.

1. 129-A 동의어 그룹 (`등급표↔티어표↔tier list`, `쿠폰↔리딤코드↔coupon`, `공략↔가이드↔guide`, `핫픽스↔hotfix` …) → `syn:<id>`
2. 135-A 한영 혼용 그룹(`버프↔buff`, `너프↔nerf`, `메타↔meta`, `스킬↔skill`, `공식↔official`) → `syn:<id>`
3. 허브 이름·별칭(`data/apps.json` `name.ko/en/zh-Hant`·`aliases`, 1자 별칭 `롤` 포함) → `hub:<slug>`
4. 나머지는 원문 토큰 그대로

허브 이름·별칭 **하나만으로 된 검색어**(예: `롤`, `증바람`, `보석 건틀릿`)는 서로 다른 검색어가 `hub:lol` 하나로 뭉개지지 않도록 `raw:<원문>` 토큰으로 남긴다.

#### (2) 중복 클러스터링 (결정적)

`term_key` 정렬 후 다음 동치 관계로 같은 클러스터를 만든다(입력 행 순서와 무관).

| 통과 규칙 | 예 |
|---|---|
| `same_term_key` | `명조티어표` = `명조 티어표` (129-A 중복 통합) |
| `canonical_key_equal` | `명조 등급표` = `명조 티어표` = `명조 tier list`, `롤 탱커` = `lol 탱커`, `명조 지도` = `명조 맵` |
| `initial_consonant_compatible` | `ㅁㅈ 티어표` ↔ `명조 티어표`, `ㅈㅂㄹ 탱커` ↔ `증바람 탱커` |
| `single_token_typo` | `증바람 메이지` ↔ `증바람 메이쥐` (3~5자 한도 1, 6자+ 한도 2, 2자 이하 0) |

집계 규칙: `zero_count` 합 · `unique_browsers` **최대**(같은 사용자가 변형을 여러 번 검색했을 수 있어 보수적) · `researched_rate` zero_count 가중평균 · `days_since_last_seen` 최소(가장 최근) · 대표 검색어 `(zero_count desc, term_key asc)` · `cluster_id = cl-<sha1(cluster_key)[:8]>`.

> 주의: 허브 별칭이 우연히 다른 검색어(예: `보석 건틀릿` — lol 허브 별칭)와 겹쳐도 `raw:` 처리로 **서로 다른 검색어를 합치지 않는다**(테스트로 고정).

#### (3) 우선순위 스코어링 v2

```
score = zero_count*1.0 + unique_browsers*1.5 + researched_rate*10.0 + recency_bonus + hub_bonus
```

- `recency_bonus`: 최근 **7일 +3.0** · **14일 +1.5** · **30일 +0.5** · 그 밖/정보 없음 0. 입력의 `last_seen`(YYYY-MM-DD, `--as-of` KST 날짜와의 차이) 또는 `days_since_last_seen`·`recency_days`·`days_ago`. 미래 날짜·음수는 0일로 보정.
- `hub_bonus`: 게임 허브 매핑 성공(입력 `hub` 또는 이름·별칭 파생) 시 **+1.0**.
- 등급 경계는 129-A 와 같다: **P0 ≥ 10.0 · P1 ≥ 6.0 · P2 ≥ 0.0**, 반올림 half-up 2자리.
- 정렬: 등급(P0→P2) → score 내림차순 → term_key 오름차순.
- `top_clusters`: 모든 클러스터를 이 순서로 정렬한 상위 `top_n`(기본 **20**) 목록. 항목마다 순위·대표 검색어·변형 목록·빈도·최근성·점수·등급·분류를 담는다.

#### (4) PII 차단 · `draft` 강제

- PII(`search_pii_guard.pii_kinds`: email·url·phone·phone_kr·phone_kr_rep·rrn·card·long_id)는 80자 절단 **전** 원문 전체를 검사해 원문 전체를 `[PII:<kind>]` 로 치환하고 큐에서 제외한다. 결과 JSON·Markdown 어디에도 원문이 남지 않으며 `check_guardrails` 가 검색어 필드 전체를 다시 검사한다.
- 실행 큐 항목(`alias_add`·`faq_add`·`new_guide_draft`)과 `top_clusters` 의 실행 항목은 모두 `status: "draft"`, `auto_publish: false`. 최상위도 `status: "draft"`, `auto_publish: false`. 금지 status(`published`·`live`·`released`)는 산출물 어디에도 나오지 않는다(`check_guardrails`, `--strict` 는 위반 시 exit 1).

### 1.3 CLI

```bash
python3 scripts/curate_zero_results_v2.py \
  --input data/drafts/118a-zero-result-aliases.json \
  --as-of "2026-12-26T15:00:00+09:00" \
  --top 20 \
  --out-json reports/135a-curation-v2-sample.json \
  --out-md reports/135a-curation-v2-sample.md --strict
```

출력 JSON: `schema_version(2.0.0)` · `kind(nexa-zero-result-curation-queue-v2)` · `engine` · `policy` · `status(draft)` · `auto_publish(false)` · `generated_at` · `input` · `index_snapshot` · `normalization` · `scoring` · `summary` · `top_clusters` · `queues{alias_add,faq_add,new_guide_draft,ignore_or_out_of_scope}` · `clusters` · `excluded` · `guardrails` · `limits`.

### 1.4 118-A 합성 표본 실행 결과 (실측 0건 원문 미수집)

- 입력: `data/drafts/118a-zero-result-aliases.json` top20 합성 표본(20행). **실제 라이브 0건 원문은 여전히 미수집**(`data_status: synthetic-sample`)이며, 이 결과는 시뮬레이션이다.
- 결과: 클러스터 20(변형 병합 0) · `alias_add` 0 · `faq_add` 0 · **`new_guide_draft` 3** (`명조 에코`·`명조 지도`·`증바람 신규 증강`, 각 score 6.0 = 5.0 + 허브 1.0 → P1) · `ignore_or_out_of_scope` 17(전부 `already_covered`).
- 분류 결론은 129-A 와 같다(17 이미 해결 + 3 신규 가이드 초안). v2 는 허브 매핑 가산 +1.0 으로 3건의 등급이 P2→P1 로 올라갔다.

---

## 2. 마감 임박 쿠폰·신규 패치 탐지 배너 데이터 자동화 (`build_alert_banners.py`)

### 2.1 원본 (모두 읽기 전용)

| 원본 | 경로 | 비고 |
|---|---|---|
| 쿠폰 SSOT | `site/static/js/nexa-shared-data.js` | **리포지토리에 `data/codes/` 가 따로 없다.** /codes/·/my/ 와 같은 단일 소스인 이 JS 를 `scripts/coupon_pages.load_shared_data` 로 읽고, 판정도 `coupon_pages.expiry_info`/`classify_code` 로 /codes/ 화면과 같은 규칙을 쓴다. |
| 패치 레지스트리 | `data/patch-pipeline.json` | `version`·`checked_at`·`next_patch_at`·`next_patch_note`·`stale_after_days` |
| 허브 기준일 | `data/apps.json` | `apps.<slug>.updated` |

`sources` 에 각 파일의 `sha256`·`verified_at`·`updated_at` 을 남긴다.

### 2.2 포함 규칙

**만료 임박 쿠폰** (KST 날짜 기준 D-day, `coupon_pages.expiry_info` 와 동일)

| 조건 | 섹션 | 배너 |
|---|---|---|
| 공식 확인(`s=official`·`verify` 아님) · `0 ≤ dday ≤ 7` (D-7 이내, **D-0 오늘 마감 포함**) | `sections.coupons_expiring` | `type: coupon_expiring` |
| 미검증/제보(`s=reported`, `verify`, 사용 성공 제보) · `0 ≤ dday ≤ 7` | `sections.coupons_unverified_expiring` (`unverified: true`, `flags: ["unverified"]`) | `type: coupon_unverified` |
| `dday < 0` 또는 만료 시각 경과 또는 `s=dead` | `sections.coupons_expired` (`flags: ["expired"]`) | 배너 카드 없음 |
| `dday = 8` 이상 | 제외 | — |
| 만료일 미정(`expireAt`·`expireDate`·`ends` 없음) | 제외 + `summary.coupons_unknown_expiry_active` 카운트 | — (거짓 만료일 금지) |

- 만료일은 원본 값(`expires`)과 종류(`expires_kind: exact|date`)만 싣고 **임의로 만들지 않는다**.
- `expired` 버킷(이미 `s=dead` 로 정리된 37건)은 열거하지 않고 `summary.coupons_expired_bucket` 숫자만 둔다.
- 정렬: D-day 오름차순 → game → code.

**예정 패치** (`data/patch-pipeline.json`)

- `next_patch_at` 이 기준일부터 `0~30`일 뒤 → `sections.patch_upcoming` (`dday`, `next_patch`, `version`, `next_patch_at`, `note`, `source_url`, `checked_at`).
- `next_patch_at` 이 지났으면 → `sections.patch_overdue` (`overdue: true`).
- `next_patch_at` 이 `null` 이면 **생성하지 않는다**(추정 날짜 금지 — 아크 레이더스).

**최근 72시간 업데이트** (`data/apps.json` + `data/patch-pipeline.json`)

- `apps.<slug>.updated` 또는 `patch-pipeline games.<slug>.checked_at` 날짜(그날 00:00 KST)로부터 `--as-of` 까지 `0 ≤ 경과 ≤ 72시간`(포함)이면 `sections.updates_recent`.
- 같은 허브가 두 원본에 있으면 한 항목으로 합치고 `sources` 배열(`["apps.json","patch-pipeline.json"]`)과 `patch_current`(레지스트리 `version`)를 붙인다.
- 정렬: 경과 시간 오름차순(가장 최근 먼저) → game.

**KST 일일 초기화 (`05:00 KST`) 메타**

```json
"daily_reset": {
  "timezone": "Asia/Seoul", "reset_time": "05:00 KST", "reset_hour": 5,
  "service_date": "2026-12-26",
  "service_window": {"start": "2026-12-26T05:00:00+09:00", "end": "2026-12-27T05:00:00+09:00"},
  "next_reset_at": "2026-12-27T05:00:00+09:00",
  "as_of_before_reset": false
}
```

`--as-of` 가 05:00 이전이면 `service_date` 는 전날, `next_reset_at` 은 그날 05:00 이다. (D-day 는 /codes/ 와 같이 KST **달력 날짜** 차이로 계산한다.)

### 2.3 CLI

```bash
python3 scripts/build_alert_banners.py --as-of "2026-12-26 15:00" \
  --out data/generated/home-alerts-banner.json \
  --out-md reports/135a-alert-banners-2026-12-26.md --strict
```

### 2.4 소비용 구조 (135-B UI 계약)

```
schema_version · kind(nexa-home-alerts-banner) · status(generated) · generated_by · generated_at · as_of · timezone
daily_reset{...} · windows{coupon_expiring_max_dday:7, upcoming_patch_max_dday:30, recent_update_hours:72, daily_reset_hour_kst:5}
sources{coupons, patch_pipeline, apps}  (path·sha256·verified_at/updated_at)
summary{banner_count, coupons_expiring, coupons_unverified_expiring, coupons_expiring_today_d0, coupons_expired,
        coupons_unknown_expiry_active, coupons_expired_bucket, coupons_active_total, patch_upcoming, patch_overdue,
        updates_recent, games_with_expiring_coupon[], games_with_upcoming_patch[], games_updated_recently[]}
banners[]   ← 화면에 그대로 그릴 카드 목록(아래)
sections{coupons_expiring[], coupons_unverified_expiring[], coupons_expired[], patch_upcoming[], patch_overdue[], updates_recent[]}
guardrails{...}
```

`banners[]` 카드: `{id, type: coupon_expiring|coupon_unverified|patch_upcoming|update_recent, priority, badge(D-3|D-12|NEW), dday, title, subtitle, game, game_hub, code|href, flags[]}`
— **140-D B-2(계약 정렬)**: 쿠폰 카드(`coupon_expiring`·`coupon_unverified`)는 `code`(원클릭 복사 — 140-B `nexa-132b.js normalizeBanner`가 `BUTTON`+`<code>`+토스트로 그린다), 패치·업데이트 카드는 `href`(허브 이동 링크)만 싣는다. 두 필드는 서로 배타적이며 `check_guardrails`가 이를 검사한다.
— 우선순위: 쿠폰 D-0~2 = 1 · 쿠폰 D-3~7·패치 D-0~7 = 2 · 패치 D-8~30 = 3 · 최근 업데이트 = 4 · 미검증 쿠폰 = 5. 정렬 `(priority, dday, id)`.

### 2.5 2026-12-26 15:00 KST 실제 산출물 (`data/generated/home-alerts-banner.json`)

- **배너 카드 7개**(140-A: LoL 기준일 2026-12-26 동기화로 최근 업데이트 1건 추가) · 만료 임박(공식) **1** · 미검증 임박 **1** · 만료 분리 0 · 예정 패치 **2** · 최근 72시간 업데이트 **3** · 만료일 미정 활성 코드 36 · 활성 40 / 만료 버킷 37.
- `service_date` 2026-12-26 · 다음 초기화 `2026-12-27T05:00:00+09:00`.

| 우선 | 배지 | 유형 | 제목 | 부제 |
|---:|---|---|---|---|
| 2 | D-3 | coupon_expiring | 원신 PJ2KEBRAYSRM 만료 임박 | 원석 60 · 모험가의 경험 5 · 2026-12-29 만료 예정 · 시각 미공지 |
| 3 | D-12 | patch_upcoming | LoL 증바람 27.1 패치 예정 | 2027-01-07 KST · 현재 26.24 |
| 3 | D-12 | patch_upcoming | TFT 19.3 패치 예정 | 2027-01-07 KST · 현재 19.2 |
| 4 | NEW | update_recent | LoL 증바람 최신 업데이트 | 2026-12-26 기준 · 26.24 (apps.json + patch-pipeline.json) |
| 4 | NEW | update_recent | TFT 최신 업데이트 | 2026-12-26 기준 · 19.2 (apps.json + patch-pipeline.json) |
| 4 | NEW | update_recent | 명조 최신 업데이트 | 2026-12-24 기준 |
| 5 | D-5 | coupon_unverified | 포켓몬 챔피언스 10M1NTRNR 만료 임박 (미검증) | 퀵 쿠폰 100장 · 2026-12-31 만료 예정 · 시각 미공지 · `flags:["unverified"]` |

예시 항목(실제 파일 발췌):

```json
{
  "code": "PJ2KEBRAYSRM", "game": "genshin", "game_label": "원신", "game_hub": "genshin",
  "reward": "원석 60 · 모험가의 경험 5", "expires": "2026-12-29", "expires_kind": "date",
  "dday": 3, "expiry_label": "2026-12-29 만료 예정 · 시각 미공지", "urgency": "soon",
  "state": "official_active", "source_status": "official", "verify": false,
  "unverified": false, "flags": [], "href": "/codes/"
}
```

```json
{
  "code": "10M1NTRNR", "game": "pokemon", "game_label": "포켓몬 챔피언스", "game_hub": "pokemon",
  "reward": "퀵 쿠폰 100장", "expires": "2026-12-31", "expires_kind": "date", "dday": 5,
  "expiry_label": "2026-12-31 만료 예정 · 시각 미공지", "urgency": "soon",
  "state": "unverified", "source_status": "reported", "verify": false,
  "unverified": true, "flags": ["unverified"], "href": "/codes/"
}
```

```json
{
  "game": "lol", "label": "LoL 증바람", "hub": "lol", "version": "26.24",
  "next_patch": "27.1", "next_patch_at": "2027-01-07", "dday": 12,
  "note": "Riot 2027 패치 일정: 27.1 = 2027-01-06(PT) → KST 2027-01-07 적용 예상. ...",
  "checked_at": "2026-12-15", "overdue": false, "href": "/lol/"
}
```

```json
{
  "game": "tft", "label": "TFT", "updated": "2026-12-26", "age_hours": 15.0,
  "sources": ["apps.json", "patch-pipeline.json"], "patch_current": "19.2",
  "checked_at": "2026-12-26", "href": "/tft/", "flags": []
}
```

---

## 3. 검증

```
python3 scripts/build.py --clean
python3 scripts/check_build.py          # 오류 0 · 경고 0
python3 tests/run_js_tests.py
python3 -m pytest tests/135a/ -v
python3 -m pytest tests/129a/ -v        # 129-A 회귀 없음
python3 scripts/curate_zero_results_v2.py --input data/drafts/118a-zero-result-aliases.json --as-of "2026-12-26T15:00:00+09:00" --out-json reports/135a-curation-v2-sample.json --out-md reports/135a-curation-v2-sample.md --strict
python3 scripts/build_alert_banners.py --as-of "2026-12-26 15:00" --out data/generated/home-alerts-banner.json --out-md reports/135a-alert-banners-2026-12-26.md --strict
```

테스트가 고정하는 경계

- 큐레이션: canonical 동치(한영·동의어·허브 별칭)·초성 호환·1토큰 오타 / 클러스터 합산(합·최대·최근 min) / 최근성 7·8·14·15·30·31일 / 허브 +1.0 / 등급 10.0·6.0 / PII 5종 마스킹·원문 미출현 / draft 강제·금지 status / 가드레일 변조 탐지 / 118-A 표본 분류·top20 상한 / CLI 결정성 / 원본 sha256 불변
- 배너: D-8 제외·D-7·D-1·D-0 포함·D<0 만료 분리·시각 경과 만료 / 미검증(`reported`·`verify`·사용 성공 제보) 분리 / 만료일 미정 제외 / 패치 D-day·`null` 미생성·overdue / 72시간 경계(72.0h 포함, 72.02h 제외)·원본 2종 병합 / 05:00 KST 초기화 경계 / 2026-12-26 커밋 산출물 == 재생성 == CLI 바이트 일치 / 입력 순서 무관

## 4. 한계

- **실측 0건 검색어 원문 미수집** — 큐레이션 결과는 118-A 합성 표본 시뮬레이션이다. 라이브 집계가 준비되면 같은 스키마(JSON/CSV, `last_seen`·`days_since_last_seen` 포함)로 교체한다.
- 최근성은 입력에 `last_seen`/`days_since_last_seen` 이 있을 때만 반영한다(합성 표본에는 없어 0).
- 클러스터 병합은 결정적 문자열 규칙이라 문맥 의미를 판단하지 못한다. `unique_browsers` 클러스터 합산은 최대값(보수적)이다.
- 배너는 **데이터만** 만든다. 홈/허브 화면 배선·디자인은 135-B(또는 별도 UI PR) 범위다. `data/generated/home-alerts-banner.json` 은 `--as-of` 로 재생성해 바뀌는 스냅샷이며, 실시간 갱신은 별도 스케줄/PR 로 연결한다.
- `HANDOFF.md`·`CHANGELOG.md` 는 PR #249/#250 과 충돌을 피하려고 이 브랜치에서 수정하지 않았다(통합 시 반영).
