# 247-A — `12-16` 잔여 가이드 마지막 4편 실출처 대조 · TFT 일별 스냅샷 롤링 · LoL 전적검색 API

> 247-A · 2026-12-31 KST · 기준 `origin/source` `bf275f0d6c60ab188d6ad5d61f0c7a228a7b01df` (이후 `246-D` PR #423 `5c3e74c5` 로 rebase)
> 작업 브랜치 `feat/247a-tft-daily-rolling-1216-zero-lol-api` · 워크트리 `work/tierq-247a-wt`
> 원칙(228-A §3): **실제로 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 날짜만 올리지 않는다.
> 오늘(2026-12-31)이 KST·UTC 모두 `2026-12-31` 이라 `scripts/build.py` 의 `build_date` 와 KST 날짜가 같다 — `066-G` UTC/ KST 게이트 충돌 없음.

## 1. 결과 요약

### Queue 1 — TFT 일별 스냅샷 롤링 + 계약 v1.1 `delta_baseline_date`

| 항목 | 결과 |
|---|---|
| `scripts/refresh_tft_live.py` | `SCHEMA_VERSION "1.1"` · `--build-only` 포함 모든 갱신에서 오늘자 스냅샷 `data/meta-snapshots/tft-YYYY-MM-DD.json` 자동 저장(실패 시 원복 대상) · `delta_baseline_date` 계산·검증 |
| `scripts/compute_meta_deltas.py` | 기준 스냅샷 = **오늘 이전 날짜(YYYY-MM-DD) 스냅샷 중 최신** — 오늘자 스냅샷은 내일의 기준. `snap["_snapshot_date"]` 부여 · `delta_baseline_date` 를 payload 전반에 추가 |
| `nextjs-app/src/lib/tft-live-meta.ts` | `TFT_LIVE_META_SCHEMA_VERSION "1.1"` · `TFT_LIVE_META_SCHEMA_VERSIONS ["1.0","1.1"]` · validator 가 v1.1 필수 키(`YYYY-MM-DD` 또는 `null`) 검사, v1.0 페이로드 하위 호환 |
| 데이터 | `data/meta-snapshots/tft-2026-12-26T1320.json`(기존) + **`tft-2026-12-31.json` 신규**(11덱 · meta `as_of 2026-12-31T12:57:10+09:00`) |
| `data/generated/tft-live-meta.json` | `schema_version "1.1"` · `delta_baseline_date "2026-12-26"` · `checked_age_min 0` |
| `data/generated/meta-deltas.json` | `baseline_status.tft.delta_baseline_date "2026-12-26"` · `lol.delta_baseline_date null` · `snapshot_files` 2개 |
| 계약 문서 | `docs/246a-tft-live-meta-contract.md` v1.1 — §2.1(v1.1 변경점·하위 호환) 추가 · `docs/246a-tft-live-cron.workflow.yml` git add 에 `data/meta-snapshots` 추가 |
| 테스트 | `tests/246a`(스냅샷 생성·tmp 원복·v1.1·스키마 허용·workflow git add) · `tests/149a_meta`(delta_baseline_date·snapshot_files 2개) · `tests/247a`(계약 v1.1·롤링 회귀) |

### Queue 2 — `12-16` 잔여 4편 → **0편**

| 이전 순위 | slug | 다시 연 출처(2026-12-31 열람) | 결과 | 출처 |
|---:|---|---|---|---:|
| 1 | `silver-palace-thinking-experiment-guide` | 공식 사이트·스튜디오 편지(378, 12-19) · Silver Palace Meta 사고 실험·전투 메커니즘(12-30 인게임)·엔드게임·캐릭터 플래너 · SilverPalace.life(12-17) · Tooltip.gg 레벨링(12-26)·엔드게임(12-30) · Prydwen 모드·캐릭터 DB(12-28) · GachaDex(10-18 · 베타) · silverpalacegame.wiki(12-22) · SPBUILD(12-14) | 해금을 `2막 3절 All Becomes Clear` 로 정정 · 스턴 게이지 4,500/2,250 · 브레인스톰 1단계 12-14~01-10·2단계 01-11~01-24 · 무료 8명(12-19 우편 5성 선택) · 40% 내성 제거 | 12→14 |
| 2 | `silver-palace-party-synergy-guide` | 공식 「탐정 실전 매뉴얼 I」(220)·「II」(236) · 스튜디오 편지(378) · Prydwen 전투·팀 편성(`team-building-guide`)·캐릭터 DB(12-28) · Game8 최고 조합(649902, 12-23) · Silver Palace Meta 전투·전투 메커니즘(12-30)·팀 빌딩(12-14)·장비(Equipment) · silverpalaces.wiki 스턴·처형(CBT2) · SilverPalaceTools(12-30) | 처형은 파티 버프 없음·약화는 호텔 전용(16초) · 스턴 사이클 6단계 재작성(게이지 4,500/2,250 · 패링 60/102/141 · 로른 궁 500) · 전 속성 동일 저항 · 보스 교체 기준을 테너시티·적 수·2팀·게이트 세트로 · 촉매 파워 한도 1/3/7/14 · 404 URL 4건 교정 | 11→14 |
| 3 | `silver-palace-reroll-tier-guide` | 공식 사이트·뉴스 · 스튜디오 편지(378) · Prydwen 리세(12-28) · StashGG(12-22) · Tooltip.gg 리세(12-30) · silpal.gg · Silver Palace Lab(12-20 검수) · SilverPalaceCalc(12-15) · Game8 647338(12-23) · 게임조선(12-15) | 12-19 우편 [조수 이력서 모음집·5성]·[무심한 수수께끼 모음집·5성] 반영 — 리세 목표는 한정 신데렐라 하나 · 공식 확률표(0.8%/1.63% 등)·천장(100/80/80/50)·상설 200회 선택권 · 40% 내성 문장 제거 | 10→11 |
| 4 | `silver-palace-weapons-implements-guide` | 공식 사이트·스튜디오 편지(378) · Prydwen Motives(12-08)·Implements(12-08)·성장(12-08)·팀 편성(12-19)·뽑기(12-28) · Game8 모티브(651005, 12-20)·임플리먼트(651064, 12-18)·최고 조합(649902, 12-23) · SilverPalaceTools(12-30) · Silver Palace Meta 전투 메커니즘(12-30)·촉매 21종(12-18) | 그림=적이 받는 전격 피해 +10% · 구시아=정화 피해 +10% 로 정정 · 무과금 로스터에 우편 5성 선택 반영 · 40% 내성 문장 제거·동일 저항 기준 · 촉매 21종 · 상설 200회 선택권 | 10→13 |

- **분포: 2026-12-15 0편 · 2026-12-16 0편 · 2026-12-24 3편 · 2026-12-30 21편 · 2026-12-31 4편** — `12-16` 잔여 **0편** (12-15 잔여 0편은 243-A 에서 완료).
- 출처 합계 254 → **263곳**(+9).
- 새 TOP 10: 1~3순위 12-24 3편 · 4~10순위 12-30 7편(4 `silver-palace-equipment-build-guide` … 10 `silver-palace-boss-gate-guide`). 12-31 4편은 25~28순위(`party-synergy` 25 · `thinking-experiment` 26 · `weapons-implements` 27 · `reroll-tier` 28).
- `docs/228a`·`docs/229a` 표·상세 순서 재계산, `data/source-labels.json` 새 라벨 23건 en·zh-Hant 번역 추가.
- ripple 테스트: `tests/229a`·`tests/237a`·`tests/243a`·`tests/244a`·`tests/245a` 의 문서 토큰·순위 단언을 현행 실측으로 갱신.

### Queue 3 — LoL 전적검색 입구 MVP 백엔드

| 항목 | 결과 |
|---|---|
| 라우트 | `nextjs-app/src/app/api/lol/summoner/route.ts` — `GET` · `OPTIONS` · 그 외 메서드 `405` |
| 모듈 | `nextjs-app/src/lib/riot-lol.ts` — Riot Account-v1 → Summoner-v4 → League-v4 · 5분 메모리 캐시 · 오류 매핑 |
| 키 미설정 | `200` + `configured:false` · `account/summoner:null` · `leagues:[]` · `reason:"riot_api_key_missing"` · fetch 0회 (`no-store`) |
| 캐시 | `Cache-Control: public, s-maxage=300, stale-while-revalidate=600` (오류는 `no-store`), `X-LoL-Summoner-Status: ok|cache-hit` |
| CORS | 정확한 Origin 2곳(`https://tierq.pages.dev` · `https://tierq.vercel.app`)만, 와일드카드 0 |
| 비밀값 | `RIOT_API_KEY`·`puuid` 응답·헤더·로그 미노출 |
| 문서 | `docs/247a-lol-summoner-api-contract.md` |
| 테스트 | `tests/247a/test_247a_lol_summoner.py` + `tests/247a/lol_summoner_node_test.mjs`(6그룹 통과) |

---

## 2. 공통 정정 — 1.0 인게임 확인(2026-12-30 · Silver Palace Meta)

| 주제 | 이전(4편에 남아 있던 CBT2 서술) | 1.0 확인값 (2026-12-30 인게임 확인) | 적용 편 |
|---|---|---|---|
| 속성 내성 | "보스별 40% 내성 속성만 피하면 됨" · 속성 상성/약점 속성 | **모든 적이 일곱 속성에 같은 저항** — 야외 0% · 사고 실험/훈련 10% · 임플리먼트 정비 보스 13.6% · "No element beats another" | 4편 모두 |
| 처형 | "처형은 파티 전체 피해 증가 버프" | **처형은 파티 버프가 아니다** — 그 캐릭터의 피해(ATK·CRIT)·실버드립(리액터 에너지 약 10)·그 속성 공명 게이지 충전. 메인 딜러가 가져간다 | `party-synergy`·`weapons` |
| 약화(Weakened) | "스턴 뒤 약화 구간" | **힐베르트 호텔 전용(16초)** — 사고 실험·일반 보스전에는 없음 | `party-synergy` |
| 스턴 게이지 | 8,000 / 600 / 14회 | 사고 실험 8~10번 방 보스 **4,500** · 7번 방·훈련 보스 **2,250** · 스턴 11초 + 타격 최대 5초 · 패링 60(틴슬리 102·로른 141) · 로른 필살기 +500 · 20초 무타 시 초당 20% 감소 · 취약 최대 150% | `party-synergy`·`thinking-experiment` |
| 사고 실험 해금 | 2막 2절 「The Constabulary」 | **2막 3절 「모두 밝혀지다」(Act II: Scene III · All Becomes Clear)** — 침실 책상에서 시작, 아젠다→챌린지 단축은 4막 3절(All Aboard)+명성 30 후 | `thinking-experiment` |
| 무료 로스터 | 무료 7명(뽑기 없이) · "뽑기 1~2명 필요" | **12-19 스튜디오 편지 우편 [조수 이력서 모음집·5성]** 으로 상시 5성 1명 무료 선택 + **[무심한 수수께끼 모음집·5성]** 으로 그 5명 전용 5성 모티브 1개 → 뽑기 없이 8명 가능 | 4편 모두 |
| 리세 | 상시 5성도 리세 목표 | 편지 선택 + 초보자 50연(50회 내 5성 확정)으로 상시 2명 확보 → **리세 목표는 한정 신데렐라(2027-01-04 11:59까지) 하나** | `reroll` |
| 5성 확률 | 자료마다 갈림(0.4%/0.8%) | 공식 편지: 기간 한정 5성 0.8%(종합 1.63%)·한정 픽업 0.4%(종합 1.4%)·66회부터 상승 99회 30%·최대 100회 · 상설 0.8%(1.8%)·80회 · 200회 누적 시 상시 5성 1명 선택 · 독백 80회 | `reroll`·`weapons` |
| 브레인스톰 | 회전 종료 2027-01-11 · 별 기준 시간 미공개 | 1단계 **2026-12-14 ~ 2027-01-10** · 2단계 01-11~01-24 · Cognitive Cleansing 01-25~02-07 · Tidal Effect 02-08~ · 480초·별 기준 120/220/300초(상시 후반과 동일) | `thinking-experiment` |
| 그림·구시아 | "그림=전격 내성 감소 · 구시아=정화 내성 감소" | 그림 `Relentless Tail` = **적이 받는 전격 피해 +10%(50초)** · 구시아 스킬 충전 = **적이 받는 정화 피해 +10%(50초)** | `party-synergy`·`weapons` |
| 촉매 | 개수 17~21종 · 파워 한도 미확인 | **21종** · 파워 한도 1/3/7/14(위기 등급 1~4) · 슬롯 1·2·4 | `party-synergy`·`weapons` |

---

## 3. 편별 상세

### 3.1 `silver-palace-thinking-experiment-guide` (1순위 → 26순위 · 14곳)

- **새 출처 2곳**: 공식 스튜디오 편지(378, 12-19) · Silver Palace Meta 전투 메커니즘(12-30 인게임 확인).
- 본문 정정: summary · quick-answers[0](해금)·[4](속성) · `two-team-rules` 표 rows[2](스턴 게이지)·rows[3](딜러 속성 나누기) · `resonance` 문단 · `team-recipes` 제목·문단(무료 8명) · `brainstorm` items[1](회전 일정)·items[2](2단계 버프) · 문단(별 기준 시간) · `mistakes`[2] · `open-questions`[0](브레인스톰 3~4단계 미공개)·[1](팀 버프 발동 조건) · FAQ 0(해금)·2(8명)·4(브레인스톰 일정).
- 날짜 라벨 갱신: SilverPalace.life(12-17) · Tooltip 레벨링(12-26) · GachaDex(10-18 · 출시 전 베타) · Prydwen 캐릭터 DB(12-28).

### 3.2 `silver-palace-party-synergy-guide` (2순위 → 25순위 · 14곳)

- **URL 교정 4건**(모두 404): `prydwen.gg/.../team-building` → `team-building-guide` · `silverpalacecodex.com/guides/stun-execution` → `silverpalaces.wiki/guides/silver-palace-stun-execution-guide`(CBT2 서술 라벨 명시) · `silverpalacemeta.com/guides/free-teams` → `/guides/team-building` · `silverpalacemeta.com/guides/gear` → `/guides/equipment`.
- 출처 교정: src0·1 → 공식 `newsDetail?id=220`(탐정 실전 매뉴얼 I)·`id=236`(II, 라벨 "탐정 실전 매뉴얼 II") · src5 647338(리세 티어) → 649902 최고 조합(12-23) · src6 SilverPalaceTools(12-30) · src10 Prydwen 캐릭터 DB(12-28).
- **새 출처 3곳**: Silver Palace Meta 전투(12-30) · 전투 메커니즘(12-30) · 스튜디오 편지(378).
- 본문 정정: summary · quick-answers[1][2][4][5] · `assign-roles` 표 rows[2] · `attribute-synergy` note · `stun-burst-cycle` 제목·문단·표 rows[0][1][3][5](제목 "6. 처형 뒤 교대")·note · `f2p-squad` 문단 · `low-spender` 제목·문단·rows[0][3]·rows[1][3]·note · `endgame-squad` rows[0][4] · `boss-swap` 문단·rows[0]·note · `field-tips`[5] · `mistakes` rows[2][5] · `open-questions`[0][1]·note · FAQ 3.

### 3.3 `silver-palace-reroll-tier-guide` (3순위 → 28순위 · 11곳)

- **새 출처 1곳**: 스튜디오 편지(378).
- 본문 정정: summary · quick-answers[0][1][2][5]·note · `reroll-worth` 문단·표(12-19 우편 행 삽입 · 인덱스 8)·note · `reroll-steps` 단계 5(우편 선택) 삽입·마지막 단계·note · `tier-priority` 문단·표 rows[1..4] 획득처·row[0] 판단·note · `free-party` 문단·표(그라티아/틴슬리/렉스 행) · `open-questions`[1](공식 확률) · FAQ 0·1.
- 라벨 갱신: Prydwen 리세(12-28) · StashGG(12-22) · Tooltip 리세(12-30) · Silver Palace Lab(12-20 검수) · Game8 647338(12-23).

### 3.4 `silver-palace-weapons-implements-guide` (4순위 → 27순위 · 13곳)

- **새 출처 3곳**: 스튜디오 편지(378) · Silver Palace Meta 전투 메커니즘(12-30) · 촉매 21종 목록(12-18).
- 본문 정정: summary · quick-answers[4]·note · `motive` 목록에 우편 모티브 선택 항목 삽입 · `teams` items[0](무료 로스터)·[1](그림·구시아)·[3](동일 저항)·note · `investment` items[0](상설 200회 선택권) · `open-questions`[3](촉매 21종)·note.
- 라벨 갱신: Game8 모티브(12-20) · Game8 임플리먼트(12-18) · SilverPalaceTools(12-30) · Prydwen 팀 편성(12-19) · Game8 최고 조합(12-23) · Prydwen 뽑기(12-28).

---

## 4. 부수 정합(같은 PR 포함)

- `docs/228a-guide-lastmod-priority.md` — 247-A 노트 · 우선순위표 28행 재정렬(25~28순위 12-31) · 상세 블록 재생성/번호 재정렬 · 기준선 분포·출처 합계 263곳.
- `docs/229a-guide-freshness-and-ops-sql.md` — 247-A 노트 · 분포 토큰(`2026-12-16 0편` · `2026-12-31 4편`) · TOP 10 표·설명 갱신.
- `data/source-labels.json` — 새/변경 라벨 23건 en·zh-Hant.
- 테스트 ripple: `tests/229a`(분포 토큰) · `tests/237a`(tail_expect·heads·분포·TOP10 끝) · `tests/243a`·`244a`·`245a`(문서 토큰·순위 단언을 현행 실측으로).

---

## 5. 범위 밖 메모

- 공식 사이트 `ko-kr/`·`ko-kr/news` 목록은 JS 렌더로 web_fetch 에서 제목만 보인다. `newsDetail?id=…` 본문은 정적 열람 성공(378·220·236·390).
- `silverpalacemeta.com/guides/free-teams`·`/guides/gear`, `prydwen.gg/.../team-building`, `silverpalacecodex.com/guides/stun-execution` 은 404 — 대체 URL 로 교정했다.
- 붉은 장미 공연 날짜는 자료가 갈린다(공식 프리뷰 2027-01-04 vs StashGG "4–24 January") — 4편 본문은 "2027-01-04" 기준으로 두고 `open-questions` 에 "공지로 바뀔 수 있음"을 유지했다.

---

## 6. 검증과 재현

```bash
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/verify_images.py
python3 scripts/audit_seo_schema_rich.py --json
python3 scripts/refresh_tft_live.py --check-payload
python3 scripts/compute_meta_deltas.py --check
python3 -m pytest tests/246a tests/149a_meta tests/247a tests/229a tests/237a tests/243a tests/244a tests/245a -q
PATH=/workspace/tools/node/bin:$PATH node --experimental-strip-types --no-warnings tests/247a/lol_summoner_node_test.mjs
PATH=/workspace/tools/node/bin:$PATH node --experimental-strip-types --no-warnings tests/246a/tft_live_meta_node_test.mjs
cd nextjs-app && PATH=/workspace/tools/node/bin:$PATH ./node_modules/.bin/tsc --noEmit && npm run build
sha256sum site/static/js/nexa-shared-data.js   # eb063335… 불변
git checkout -- dist/                            # 빌드 산출물 원복(커밋 금지)
```
