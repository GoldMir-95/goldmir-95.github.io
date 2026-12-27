# 176-A — ANANTA 출시 검증기 · 6대 가챠 계산기 수학 불변식 검증기

> 기준 `source`: **`d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`** → 브랜치 `feat/176a-ananta-launch-and-gacha-math`
> 작업 시각: 2026-12-27 KST · 읽기 전용 검증기 2종 + 회귀 테스트 + 이 문서 (기존 파일 수정 0 · `dist/**` 미커밋)
> 범위(신규만): `scripts/validate_ananta_launch_ready.py` · `scripts/verify_gacha_calculators_math.py` · `tests/176a/**` · 이 문서.
> **병합·운영 배포·PR close 없음(Draft PR만 생성).**

## 1. 요약

| 영역 | 산출물 | 실측 결과 |
|---|---|---|
| [P0] ANANTA 정식 출시 원샷 검증기 | `scripts/validate_ananta_launch_ready.py` (`--json`, `--strict`) | **PASS 6 · PENDING 5 · UNVERIFIED 0 · FAIL 0** (판정 `PENDING` — 미병합 PR #295·#299·#305 대기, exit 0 / `--strict` exit 1) |
| [P0] 6대 가챠/재화 계산기 수학 불변식 검증기 | `scripts/verify_gacha_calculators_math.py` (`--json`, `--strict`) | **PASS 28 · UNVERIFIED 2 · FAIL 0** (판정 `PASS_WITH_UNVERIFIED`, exit 0 / `--strict` exit 1) |
| 회귀 테스트 | `tests/176a/test_176a_ananta_launch_ready.py` · `test_176a_gacha_math.py` | **21 passed** |
| 문서 | `docs/176a-ananta-and-gacha-invariants.md` | 이 문서 |

- 두 검증기 모두 **저장소 파일만** 읽습니다(네트워크·GitHub API 0). JS 경계값은 개발용 의존성 `quickjs`(tests/requirements-dev.txt)로 **실제 계산기 JS를 그대로 실행**해 검증하고, quickjs 가 없으면 JS 실행 항목만 `UNVERIFIED` 로 떨어집니다.
- **추측 상수 0건** — 저장소에 없는 값(실버 팰리스 소프트 피티, 명조 회차별 소프트 피티 곡선)은 만들지 않고 `UNVERIFIED` 로 명시합니다.
- `PENDING` 은 출시 전 정상 대기(미병합 PR·미입력 시트)이고 **`FAIL` 만 계약 위반**입니다. `--strict` 는 `PENDING/UNVERIFIED` 도 실패(exit 1)로 올립니다.

### 실행 명령

```bash
python3 scripts/validate_ananta_launch_ready.py --json
python3 scripts/verify_gacha_calculators_math.py --json
python3 -m pytest tests/176a/ -q
```

---

## 2. [P0] `scripts/validate_ananta_launch_ready.py` — ANANTA 정식 출시 대비 원샷 검증기

| # | check id | 상태 | 검증 내용 (실측) |
|---|---|---|---|
| 1 | `ananta_missions.schema_contract` | ✅ PASS | `data/schemas/ananta-missions.schema.json` 의 `base_10` = 공통 10열(115-A `validate_missions_sheet.SHEET_COLUMNS` 와 이름·순서 일치) · `ananta_extension` 8열(category·region·district·chapter·open_world_elements·official_source_url·tip·likes) · `sheet_order` 18열 · 목록 구분자 `aliases/steps/open_world_elements = \| / \n / \|` · 필수 10열 · `wired_into_build=false` · Python `validate_ananta_missions_sheet` 상수 5종 · TS 열 계약 2파일(`packages/nexa-next-migration/src/sheets/columns.ts` · `nextjs-app/src/lib/sheets.ts`)의 `BASE_SHEET_COLUMNS`·`ANANTA_EXTRA_COLUMNS`·`ANANTA_SHEET_COLUMNS`(스프레드 해석)·`ANANTA_REQUIRED_COLUMNS`·`LIST_COLUMNS` 일치 |
| 2 | `ananta_missions.sample_contract` | ✅ PASS | 합성 샘플 `data/schemas/ananta-missions.sample.json` — 행 3(published 1 · draft 2) · `validate_ananta_sheet` 문제 0 · 18필드 ↔ 18열 왕복 손실 없음 · `published_rows()` 에 draft 혼입 0 · published 행 모두 `official_source_url` 보유. *(선택 열 `source_url` 을 생략한 행 1개는 115-A 계약상 정상)* |
| 3 | `ananta_missions.real_seed` | ⏳ PENDING | **실제 `ananta_missions` 시트 시드/응답 파일이 source 에 없음** — 합성 샘플만 존재 · 120-A `wired_into_build=false` · 연결 환경변수 이름만 확인(`NEXA_ANANTA_SHEET_ID`·`GOOGLE_SERVICE_ACCOUNT_EMAIL`·`GOOGLE_PRIVATE_KEY` 모두 없음, 값은 읽지 않음). 시드 파일이 생기면 자동으로 계약 검증으로 전환됩니다 |
| 4 | `i18n.hub_ananta_3lang` | ✅ PASS | `data/i18n.json` 의 `hub.ananta.*` 2키(card·desc) + ANANTA 관련 키 17개(`nav.ananta`·`nav.short.ananta`·`hub.pop.feat.ananta`·독립 도구 3종 `hub.tool.ananta-calc/map/chars` × tag/title/desc/short) 전부 ko/en/zh-Hant 채움 · `data/games/ananta/i18n.json` 38키 전부 3언어 채움 · `languages=[ko,en,zh-Hant]` |
| 5 | `ananta_hub.seo_chrome_contract` | ⏳ PENDING | `scripts/build.py` 의 `extra_app_contract_missing("ananta")` **그대로** 호출 — 미충족 **11건**(공통 크롬·canonical·og:title·og:image·hreflang·JSON-LD·dateModified·AdSense 소유확인·허브 홈 링크·탭 앵커 `id="tab-…"`·pending_apps tools `#tab-` 앵커). 147-A 예약 허브라 `EXTRA_APPS` 미편입 → **PENDING(FAIL 아님)** · 원인 PR #295·#299 미병합 |
| 6 | `ananta_hub.html_basics` | ⏳ PENDING | `site/extra/ananta/index.html` 직접 검사 — 기본(title·description·`lang="ko"`·`data-nxs-game="ananta"`·noindex 없음·미지 자리표시자 0·`{{NAV}}`·NEXA 홈 링크·공식 사이트 출처·카드 3개)은 통과, **PR #295 대기 7개 표지**(canonical·og:title·og:image·hreflang·JSON-LD dateModified·AdSense 메타·탭 앵커) 없음 → PENDING. `og:image:alt`↔`og:title` 불일치(169-A 런북 지적)는 현재 og 태그가 없어 미발생, 생기면 자동 검사 |
| 7 | `ananta_hub.data_contract` | ⏳ PENDING | `data/apps.json pending_apps.ananta`(status `upcoming`, states `{game:upcoming,data:preview}`, name 3언어, image `img/games/ananta.webp` 실재, release_date 2027-01-15 = game_meta 일치, tools 3개 label 3언어) · `registry.json` ananta · `game_meta.json` states `prereg/preview`·official_links · `data/games/ananta/*.json` 5종 파싱 — 모두 통과. **PR #299 대기 1건**: tools href 3개가 모두 `/ko/ananta/…` 직행(`#tab-` 앵커 없음) |
| 8 | `sitemap.current_state` | ✅ PASS | 임시 dist 에서 실제 `Site.build_sitemap()` 실행 — URL 155개 · **`/ananta/` 미포함(예약 상태 정상)** · published 도구 15개 전부 포함 · draft 도구 0개 |
| 9 | `sitemap.ananta_transition` | ✅ PASS | **예약 → 게시 전환 실측 시뮬레이션**: 현재 페이지(계약 누락 11건)는 편입 안 됨 → 계약 충족 픽스처 + `tools[0].href="#tab-calc"` 을 임시 디렉터리에 두고 `register_ready_extra_apps()` 실행 → `["ananta"]` 편입 · `EXTRA_APPS` 에 반영 후 `Site.build_sitemap()` → `<loc>https://goldmir-95.github.io/ananta/</loc>` + `hreflang ko`/`x-default` + `lastmod`(YYYY-MM-DD) 반영 확인 |
| 10 | `sitemap.tool_draft_to_published` | ✅ PASS | 실제 공개 도구 `tft-item-combiner` 로 `data/tool-pages.json` status 를 `draft` → sitemap 제외, `published` → sitemap 포함 (임시 sitemap 2회 생성 실측). `NEXA_TOOL_PAGES_FILE` 덮어쓰기만 사용, 원본 파일 무수정 |
| 11 | `pending_merges` | ⏳ PENDING | 저장소 증거로 모은 미병합·미존재 항목: **PR #295**(ANANTA HTML SEO·크롬) · **PR #299**(`pending_apps.ananta.tools[0].href → #tab-calc`) · **PR #305**(`scripts/audit_i18n_parity.py` 없음 = 166-A 미병합) · 실제 ananta_missions 시트 시드 |

### 2.1 종료 코드 · `--strict`

| 조건 | 기본 | `--strict` |
|---|---|---|
| FAIL 0 · PENDING 5 (현재) | **0** | **1** |
| FAIL ≥ 1 | 1 | 1 |
| FAIL 0 · PENDING 0 (출시 준비 완료) | 0 | 0 |

### 2.2 이 검증기가 하지 않는 것 (한계)

- GitHub/네트워크 조회를 하지 않습니다 — PR #295/#299/#305 의 "미병합" 판정은 **저장소 파일 증거**(계약 미충족·href 형식·스크립트 부재)로 추론한 것입니다.
- 실제 Google Sheets 연결·`ananta_missions` 시트 채우기는 저장소 밖 작업(시트 ID·서비스 계정)이라 하지 않습니다 → PENDING.
- `dist/**` 의 라이브 sitemap 이 아니라 **소스에서 새로 만든 임시 sitemap** 을 검증합니다(배포 전 게이트).

---

## 3. [P0] `scripts/verify_gacha_calculators_math.py` — 6대 가챠/재화 계산기 수학 불변식

대상은 기준 `source` `d6fb7c82` 에 **실제로 존재하는** 계산기 6종입니다 (저장소에 없는 게임·수치는 대상에 넣지 않음).

| 계산기 id | 구현 위치 | 검증 상태 |
|---|---|---|
| `silver-palace-pity` | `site/extra/silver-palace/index.html#calc-pity` (`calcPity()`) · `data/game-data/silver-palace/facts.json` · 가이드 JSON | PASS 3 · **UNVERIFIED 1** |
| `genshin-pity-calculator` | `docs/101a` 데이터 블록 · `scripts/tool_content.py` · `site/static/js/tool-pages.js` `initPity` | PASS 6 |
| `starrail-warp-calculator` | `docs/101a` 데이터 블록 · `scripts/tool_content.py` · `tool-pages.js` `initPity` | PASS 6 |
| `wuwa-convene-calculator` | `docs/105b` 데이터 블록 · `scripts/tool_content.py` · `tool-pages.js` `conveneCalc` | PASS 4 · **UNVERIFIED 1** |
| `maplestory-starforce-calculator` | `docs/105b` · `site/extra/maplestory/index.html` `BASE/DIV/STATS·baseCost·starCatch·rates·attemptCost` · `tool_content.py starforce_calc` · `tool-pages.js starforceCalc` | PASS 5 |
| `maplestory-boss-crystal-calculator` | `site/extra/maplestory/index.html #maple-data bosses` · `docs/099a` · `tool_content.py` · `tool-pages.js` | PASS 4 |

### 3.1 실버 팰리스 공연별 천장 계산기

- **상수 계약**: `select#pity-banner` 옵션 값 `[100, 80, 80, 50]` = 한정 캐릭터 100 · 상설 80 · 한정 모티브 80 · 초보자 50 (`facts.pity` 와 순서 일치) · 1회 160 리액터 결정 · 허브 문구 `1회 160 결정`·`100·80·50` 일치.
- **확률·환산 재계산**: 5성 0.8% · 픽업 0.4%(정확히 50:50 분배) · 4성 6%(10연차 보장) · 누적 확률 한정 캐릭터 1.4%(5성 전체 1.63%) · 한정 모티브 1.5%(1.75%) · 상설 1.8% · 초보자 2.4% — 순서 불변식(기본 < 픽업 누적 ≤ 5성 전체 누적 ≤ 100) 통과. 결정 환산 100→16,000 · 80→12,800 · 180→28,800 · 초보자 50회 6,400(20% 할인) · 10연차 1,600. 누적확률 기대 뽑기(100/누적%): 71.43 / 61.35 / 66.67 / 57.14 / 55.56 / 41.67회.
- **실제 JS `calcPity()` 경계값 33케이스** (quickjs): 천장 100·80·50 × 0스택 · 천장 직전(ceiling−1) · 초과값 clamp(ceil−1) · 음수 clamp · 결정 159/160/1750 → `pulls=floor(결정/160)+탄환` · `total=pulls+stack` · `need=max(0, 천장−total)` 전부 일치. 천장 직전에서 1뽑이면 need 0, 0뽑이면 need 1.
- **UNVERIFIED — 소프트 피티 증가율**: 저장소(허브 계산기·`facts.pity`·가이드)에 소프트 피티 시작점·증가율이 없습니다. 추정 상수 만들지 않음.
- 참고: 실버 팰리스는 "50:50 실패 시 다음 5성 픽업 확정" 규칙이 아니라 **"빗나가도 픽업 카운터는 초기화되지 않고 100회에 픽업 확정"** 구조(가이드 `rates-and-5050`)라, 다른 게임의 `E[5성/픽업] = 2 − p` 식을 적용하지 않았습니다.

### 3.2 원신 기원 천장 계산기

- **상수**: 캐릭터 이벤트 5성 0.6%·종합 1.6%·천장 90·50:50(실패 시 다음 5성 확정)·픽업 종합 1.103% / 무기 이벤트 0.7%·1.85%·천장 80·75:25·픽업 종합 1.48% / 4성 5.1%·13.0%·10회 천장(10회째 4성 99.4 + 5성 0.6 = 100) / 별빛 포착 기본 0.018%·종합 55.0%·3회 연속 두 번째 5성이면 다음 확정 / 원석 160(official:false).
- **기댓값 재계산**: `100/1.6 = 62.5`뽑 = 기록값 62.5 · `100/1.103 = 90.66`뽑 ≈ 기록값 90.7(소수 1자리 반올림, ±0.1 이내). 50:50 확정 보장 해석식 `E[5성/픽업] = 2 − 0.5 = 1.5` · 최악 180뽑 · 무기 75:25 `E = 1.25` · 최악 160뽑.
- **소프트 피티 곡선 재계산(official:false 추정 모델)**: `rate(n) = 0.6 (n<74), min(100, 0.6 + 6.0·(n−73)) (n≥74)`, 천장 90회 100% — 누적 예시 5건(74→39.81% · 80→91.85% · 85→99.93% · 89→100.0% · 90→100.0%) 전부 일치. 무기 `0.7 (n<63), min(100, 0.7+7·(n−62))` · 천장 80 — 예시 4건(63→40.29 · 70→97.72 · 75→100.0 · 77→100.0) 일치. 확률 단조 증가·천장 100% 불변식 통과.
- **단순 모델**: `1−(1−base)^n` 예시 6건 일치(캐릭터 10→5.84 · 50→25.99 · 90→41.82 / 무기 10→6.78 · 50→29.62 · 80→42.99).
- **규칙 예시 8건** ↔ Python `tool_content.pity_calc`(remaining·max_wishes·max_currency·affordable·shortfall 6값) 전부 일치.
- **실제 JS `initPity()` 30케이스** (quickjs — 렌더러가 만든 `genshin-pity-calculator-data` JSON 을 그대로 주입): types 3종 × 경계 10케이스(0스택·천장 직전 89·천장 90 clamp·−5 clamp·보유 160·max−1·max·4480) JS ↔ Python 6값 전부 일치.

### 3.3 붕괴: 스타레일 워프 천장 계산기

- **상수**: 캐릭터 이벤트 0.6%·1.6%·천장 90·50:50·픽업 종합 1.113% / 광추 이벤트 0.8%·1.87%·천장 80·75:25·픽업 종합 1.534% / 4성 캐릭터 5.1%·13.0%, 광추 6.6%·14.8%·10회 천장(99.4+0.6=100 · 99.2+0.8=100) / 초행길 워프 천장 50 / 성옥 160(official:false).
- **기댓값 재계산**: `100/종합확률` → 62.50(기록 62.5) · **89.85(기록 89.9, 반올림 ±0.1 이내)** · 53.48(기록 53.5) · 65.19(기록 65.2). 50:50 `E=1.5`·최악 180뽑, 광추 75:25 `E=1.25`·최악 160뽑.
- **소프트 피티(official:false 추정)**: 캐릭터 위와 동일(74·6.0·90) 5건 일치 · 광추 `0.8 (n<66), min(100, 0.8+7·(n−65))`, 천장 80 — 예시 5건(66→45.3 · 70→83.34 · 75→99.78 · 79→100.0 · 80→100.0) 일치.
- **단순 모델** 6건 일치 · **규칙 예시 8건** Python 일치 · **실제 JS `initPity()` 30케이스** 일치 (천장 89 → 5성까지 1회·픽업 최악 91회=14,560성옥 · 천장 90 → clamp 89).

### 3.4 명조 튜닝(천장) 계산기

- **상수**: 5성 0.8%·평균 1.8%·천장 80(공식) · 4성 6%/평균 12%/10회 보장 · 3성 93.2% → `0.8 + 6.0 + 93.2 = 100` ✓ · 픽업 공명자 50%(실패 시 다음 5성 확정) · 픽업 무기 100% 확정(50/50 없음) · 별의 소리 160(official:false) · 소프트 천장 약 66(official:false).
- **기댓값 재계산**: 평균 1.8% → `100/1.8 = 55.56`뽑(기록 55.56) · 단순모델 `1−0.992^80 = 47.41%` · `1−0.992^160 = 72.34%`(문서와 일치) · 무기 최악 80뽑 = 12,800 별의 소리 · 50:50 확정 `E[5성/픽업] = 1.5`·최악 160뽑.
- **규칙 예시 11건** Python `convene_calc` 전부 일치(천장 0 비확정 픽업 캐릭터 160뽑·25,600 · 확정 80뽑·12,800 · 무기 80뽑·12,800 · 천장 40 비확정 120뽑 · 캐릭터+무기 합산 240뽑·38,400 · 보유 3,200 + 티켓 12 = 32뽑 · novice 50·8,000 · target 80·12,800).
- **실제 JS `conveneCalc` 42케이스** (quickjs): 3목표 × pity(0·1·40·79·천장 80 clamp·999·−5) × 확정 여부 — JS ↔ Python `pity`/`maxPulls`/`astrite` 전부 일치.
- **UNVERIFIED — 소프트 피티 회차별 곡선**: 저장소에 "약 66회(official:false)" 시작점만 있고 회차별 확률 곡선은 없습니다(공식 미공개). 계산기 2종 모두 소프트 천장을 보장 계산에 쓰지 않는다는 점은 검증됨.

### 3.5 메이플스토리 스타포스 계산기

- **확률표·제수·STATS 3중 대조**: 허브 `BASE` 30행(0→1성~29→30성) 중 10~29성 20행 ↔ `docs/105b` `starforce_table` 값 완전 일치 · 각 행 합 100 · 공식 표 15~29성 15행(official=true) 일치 · 10~14성 official=false(커뮤니티 기준, 허브·문서 일치) · `DIV` 10~21 + default 200 일치 · `STATS` 140/150/160/200/250제 15~22성 주스탯·공격력 일치.
- **옵션 불변식(20행 전수)**: 스타캐치 `p' = 1.05p`·`d' = d − add·d/(d+m)`·합 100 유지·성공↑ 파괴↓ · 썬데이 파괴 −30%(21성 이하, 22성 이상 미적용) · 파괴 방지 15~17성 d=0 + 시도비용 +기본×2(200%) · 샤이닝 ×0.7 후 10단위 반올림.
- **기댓값 모델**: `ec = c/p`, `ed = d/p`, `et = 1/p`, `safe = Π p/(p+d)` — 문서 예시 9건 전부 재계산 일치(160제 17→22 스타캐치 4,478,413,810 메소 · 파괴 2.52회 · 시도 29 · 안전 13.4% 등) · 항등식(합산 비용 = Σec, safe = Π) 확인.
- **JS 3중 대조 (quickjs)**: 2,590 시나리오 = 레벨 5 × from 10~29 × to(최대 +4) × 옵션 7조합 — `tool-pages.js starforceCalc` ↔ 허브 `rates()/attemptCost()` ↔ Python `starforce_calc` 3자 완전 일치 · clamp 경계(레벨 100→140·300→250, from 5→10·40→29, to 99→30, to≤from→from+1, 29→30) 일치 · 확률표 20행 × 옵션 7조합 허브 `rates()` = 기본확률+옵션 규칙 재계산 일치.
- 참고: 허브에만 있는 `free` 옵션(5·10·15성 100%)은 독립 도구 페이지 `starforceCalc` 에는 없습니다(동작 확인만 기록, FAIL 아님).

### 3.6 메이플스토리 주간 보스 결정석 계산기

- **데이터 계약**: `#maple-data bosses` 56종 = 주간 54 + 월간 2(검은 마법사 하드·익스트림) · (이름, 난이도) 중복 0 · 가격 전부 양의 정수 · 공식 공지 표 46행 + 10-22 스왑 2행(카링 익스트림 4,845,000,000 · 유피테르 하드 5,387,000,000) 허브 일치 · `max` 1~6 · 문서 `data_meta` 카운트 일치.
- **계산 불변식**: 문서 예시 5건 Python `maple_compute_boss` 일치(주간 3종 18.9억 · 13종→최저 자쿰 카오스 제외 1억 629만 · 하드 진 힐라 2인 5,000만 · 림보 최대 3인 반영 25억 · 월간 검은 마법사 61.45억) · `divisor = b.max ? min(party, b.max) : party` 56종 × party(1·2·4·6) 전수 · 54종 전부 선택 시 상위 12종 내림차순 + 제외 42종 · 월간 2종 주간 합산과 분리.
- **Python ↔ JS 동등성(quickjs)**: 파티 5 × 선택 4 = 20회 `mapleComputeBoss` 결과(top·cut·month 수, sumWeek·sumMonth) 전부 일치.

---

## 4. 테스트 (`tests/176a/`)

```bash
python3 -m pytest tests/176a/ -q     # 21 passed
```

- `test_176a_ananta_launch_ready.py`: CLI `--json` 구조·종료 코드(`--strict` 포함) · 계약 3종 PASS · i18n 변조(언어 누락) FAIL 검출 2종 · 스키마 10열 순서 변조 FAIL 검출 · `hub.ananta.*` 3언어 PASS · `/ananta/` 계약 PENDING(FAIL 아님) · `pending_merges` PR #295/#299/#305 · 사이트맵 현재/전환 3종 PASS · 자리표시자 헬퍼 · JSON 결정론(두 실행 동일).
- `test_176a_gacha_math.py`: 6대 계산기 id · UNVERIFIED 집합 정확히 2개 · 핵심 check 23개 PASS · 도구 페이지 계약 5개 PASS · quickjs 유무 분기 · 스타포스 3중 대조 카운트 · `_featured_guarantee_stats`(50:50=1.5/180, 75:25=1.25/160, 100%=1.0/80) · `_soft_pity_curve`+`_cum_prob` 문서 예시 일치 · 단순 모델 · JS 함수 추출기 · 결정론.

---

## 5. 미확인 · 한계

- **UNVERIFIED 2건**은 저장소에 수치가 없다는 뜻이며, 임의 추정값으로 채우지 않았습니다: ① 실버 팰리스 소프트 피티 증가율 ② 명조 소프트 피티 회차별 곡선.
- `official:false` 수치(원신·스타레일 소프트 피티 추정 모델, 메이플 10~14성 확률, 별의 소리 160 교환비, 소프트 천장 66 등)는 **저장소 기록값으로서의 계산 정합성**만 검증한 것이지 공식 확정값이 아닙니다.
- ANANTA `/ananta/` 의 실제 게시(EXTRA_APPS 편입·사이트맵 반영)는 PR #295·#299 병합 후 `build.py --clean` 으로 일어나며, 이 PR 은 **시뮬레이션으로 전환 경로만 실측**했습니다(병합·배포 안 함).
- 스타레일 `expected_warps_per_featured_character` 기록값 89.9 는 `100/1.113 = 89.85` 와 소수 1자리 반올림 차이(0.05)가 있어 ±0.1 허용으로 통과 처리하고 문서에 수치를 함께 남겼습니다(코드·데이터 수정 없음).
- 실제 외부 게임 공지 재확인(웹 검색)은 이번 176-A 범위 밖 — 저장소 데이터의 내부 수학 정합성만 검증합니다.
