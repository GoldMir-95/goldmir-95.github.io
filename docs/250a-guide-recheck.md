# 250-A — `12-24` 잔여 가이드 마지막 3편 실출처 대조 · `PR #422` close · 스테일 테스트 청산(100-A·123-A)

> 250-A · 2026-12-31 KST · 기준 `origin/source` `d785bbdd618bb49c494789a1b9a8d3d75ff6c584`(PR #424 병합 후) · 작업 브랜치 `feat/250a-guides-1224-zero-and-stale-cleanup` · 워크트리 `work/tierq-250a-wt`
> 원칙(228-A §3): **실제로 열어 근거를 확인한 날만** `sources[].verified_at`·`updated_at` 을 갱신한다. 날짜만 올리지 않는다.
> 오늘(2026-12-31)이 KST·UTC 모두 `2026-12-31` 이라 `build_date` 게이트 충돌 없음.

## 1. 결과 요약

| 큐 | 결과 |
|---|---|
| Queue 1 — 중복 Draft close | **PR #422**(`[247-B 델타] TFT 라이브 칩 덱 이름·신선도 as_of 기준·빈 decks 차단·수동 fresh`)를 `gh pr close 422 --comment "PR #423(5c3e74c5)에 흡수·대체 완료되어 close합니다."` 로 **CLOSED**(closedAt 2026-12-31T05:44:54Z). 구형 Draft `#305·#307·#334` 는 무수정 유지. |
| Queue 2 — `12-24` 마지막 3편 | `genshin-starrail-wuwa-stamina-routine-guide` · `maplestory-weekly-boss-crystal-guide` · `lol-aram-mayhem-augment-guide` 를 실출처로 다시 열어 대조·정정, 3편 `verified_at`·`updated_at` = **2026-12-31**. **분포 `12-15: 0 · 12-16: 0 · 12-24: 0 · 12-30: 21 · 12-31: 7` = 28/28편 100% 최신화.** 출처 263→**265곳**(+2). |
| Queue 3 — 스테일 테스트 | `tests/100a` **16 failed → 0 failed**(453 passed) · `tests/123a` **현행 14 passed**(225-A `e30a3486` 가 이미 `AS_OF="2026-12-29 02:35"` 로 정합 — 아래 §5). |
| ripple | `docs/228a`·`docs/229a` 재계산, `data/source-labels.json` 새 라벨 2건(en·zh-Hant), `tests/229a·237a·242a·243a·244a·245a·247a` 분포·순위 단언 현행화(242-A 는 247-A 이후 원래 실패하던 것을 함께 복구). |

## 2. Queue 2 — 가이드 3편 실출처 대조·정정 (2026-12-31 열람)

열람 방법: 공식·커뮤니티 페이지를 curl/web_fetch 로 직접 열어 본문을 확인. `curl` 이 403 으로 막은 곳(HoYoverse 고객센터·jeungba.gg·namu.wiki·wutheringwaves.wiki.gg)은 web_fetch 열람으로 우회 열람 성공, 나머지도 같은 방법으로 본문 확인.

### 2.1 `genshin-starrail-wuwa-stamina-routine-guide` (22순위 · 출처 18→**19곳**, 공식 13→**14곳**)

**다시 연 출처(19곳 전부)**

| # | 출처 | 열람 결과 |
|---:|---|---|
| 1 | HoYoverse 고객센터 — Effective Resin Management | 8분에 1·상한 200·약한 레진 60 확인 |
| 2 | 원신 공식 — 4.7 업데이트 안내 (news/detail/123975) | "Increases the Original Resin cap from 160 to 200." 확인 |
| 3 | HoYoWiki — 원신 아이템·자원 (2970) | 비경 20·주간 30(주 3회)/60·지맥 20·8분에 1·약한/단기 레진 60 확인. **자동 회복 상한 문구는 아직 160** — 본문 주석 추가 |
| 4 | 원신 공식 — 주간 도전 보상 안내 (ko/news/detail/103907, 1.5 공지) | 매주 3회 주간 도전 퓨어 레진 50% 감소(=30) 확인 |
| 5 | HoYoWiki — 스타레일 개척력 (179) | 6분에 1·상한 300 확인 |
| 6 | 스타레일 공식 — 3.0 업데이트 안내 (hsr.hoyoverse.com/en-us/news/127987) | "Adjusts the max Trailblaze Power to 300." 확인 |
| 7 | HoYoWiki — 스타레일 예비 개척력 (1409) | 18분에 1·최대 2,400·**1회 최대 300** 확인 |
| 8 | 스타레일 공식 — 예비 개척력 안내 (1.3, news/112854) | "1.3: cap 180→240 · Reserved 1 per 18 min, max 2400, **max 240 per withdrawal**" 확인 → 3.0 이후 HoYoWiki 300 과 차이 주석 추가 |
| 9 | HoYoWiki — 전쟁의 여운 (583) | 주간 수령 최대 3회·월요일 04:00 갱신 확인 |
| 10 | 명조 공식 — 1.2 패치 노트 (news/1190) | Waveplate Crystal 12분에 1·"Spend 180 Waveplates" 활동 점수 20→60 확인 |
| 11 | 명조 공식 — 개발자 메시지 Vol.4 (news/1109) | Waveplate Crystal 12분에 1·최대 480·"equivalent value" 확인 |
| 12 | 명조 공식 — 1.0 공지 (news/827) | "1 Crystal Solvent = 60 Waveplates" 확인 |
| 13 | 명조 공식 — 2.6 패치 노트 (news/3194) | "spend a large number of Crystal Solvents at once" 확인 |
| 14 | **명조 공식 — 4.0 패치 노트 (news/6037, 2026-12-21) — 신규** | 4.0(2026-12-22 개막) 패치 노트에 웨이브플레이트 규칙 변경 0건 확인(전문 검색) |
| 15 | Wuthering Waves Wiki (wiki.gg) — Waveplate | 6분에 1·상한 240·결정 12분에 1·480·1:1·용제 60·콘텐츠 비용(모의/연성 40, 보스/주간/테이싯 60) 확인 |
| 16 | Wuthering Waves Wiki (Fandom) — Waveplate | wiki.gg 와 동일 값 확인 |
| 17–19 | NEXA 계산기 3종 (/genshin/resin-calculator/ · /starrail/trailblaze-power-calculator/ · /wuwa/waveplate-calculator/) | 빌드 도구 선언(`docs/096a`·`097a`)·`build.py` tool_content 렌더 대상 존재 확인 |

**본문 정정(ko·en·zh-Hant)**

- `regen-and-cap` note — HoYoWiki 2970 의 자동 회복 상한 160 잔존 문구 주석, wiki.gg·Fandom 의 명조 240·6분에 1·1:1 교환 확인 추가.
- `overflow` list — 스타레일 1.3 공지의 1회 추출 240 → 3.0 이후 HoYoWiki 1409 는 300 이라는 이력 항목 추가(항목 3→4).
- `where-to-check` note — 확인일 2026-12-31, 이번에 다시 확인한 공식 문서·HoYoWiki 목록과 명조 4.0 패치 노트에 변경 없음 확인으로 교체.
- 새 출처 1곳: 명조 공식 4.0 패치 노트(ws 3194 뒤 삽입).

**수치 재계산 확인**: 원신 200×8분=1,600분(26시간 40분)·하루 180, 스타레일 300×6분=1,800분(30시간)·하루 240·예비 2,400=240×10, 명조 240×6분=24시간·결정 480×12분=96시간 — 본문 값과 모두 일치.

### 2.2 `maplestory-weekly-boss-crystal-guide` (27순위 · 출처 7→**8곳**, 공식 3→**4곳**)

**다시 연 출처(8곳 전부)**

| # | 출처 | 열람 결과 |
|---:|---|---|
| 1 | 메이플스토리 공식 — 1.2.419 업데이트 안내 (news/update/813) | 보스 리워드 개편 가격표 **46행**(주간 44+검은 마법사 2) 파싱 확인. 검은 마법사 하드 465,000,000·익스트림 5,680,000,000(10-01 적용), 캐릭터당 판매 12개 제한·차액 판매 삭제 확인 |
| 2 | 메이플스토리 공식 — 1.2.420 (815) | 카링 익스트림 5,387,000,000→4,845,000,000 · 유피테르 하드 4,845,000,000→5,387,000,000 교체 확인. 익스트림 림보·발드릭스 추가, 결정 가격 미기재 확인 |
| 3 | 메이플스토리 공식 — 1.2.421 (816) | 주간 판매 제한 월드당 90→**메이플ID당 90**·챌린저스/스페셜 월드 별도 계산 확인. **보스 UI 개편(같은 그룹 월드 간 보스 파티 모집: 1그룹 12월드·2그룹 에오스·핼리오스)** 확인 |
| 4 | **메이플스토리 공식 — 1.2.422 업데이트 안내 (818, 2026-12-17) — 신규** | 1.2.422 3건(메카닉 리마스터·컨텐츠/개선/오류·이벤트)에 결정 가격 변경 없음 확인(817~819·12-22 (4) 마이너 패치 포함) |
| 5 | 나무위키 — 강렬한 힘의 결정 | 2026-12-26 03:34 수정본, "현재 가격 (26년 10월 22일 이후)"·"2026년 11월 19일 판매 제한 단위 변경" 목차 확인 |
| 6 | 겜스닥 — 주간 보스 결정 값 (2026-12-17) | 상위 17종 값·최대 인원·파티 몫·"캐릭터 하나 주 12마리, 목요일 0시, 메이플ID당 주 90개" 확인. 감시자 칼로스 익스트림 2인 몫 표기가 자체 표 값(41억 400만÷2=20억 5,020만)과 다른 20억 5,200만 오기 — 본문은 정확값 유지 |
| 7 | 메이플스캐너 — 보스 결정석 (2026-12-11 갱신, 10-22 조정가 기준) | 상위 12종·파티 인원별 몫·"주간 처치 12마리·목요일 0시 초기화" 확인. 6인 몫은 "6.84억"(=41억 400만÷6=6억 8,340만) 반올림 확인 |
| 8 | NEXA 계산기 (/maplestory/boss-crystal-calculator/) | 빌드 도구 선언(`docs/099a`)·tool_content 렌더 대상 존재 확인 |

**본문 정정(ko·en·zh-Hant)**

- `where-to-check` p — 확인일 2026-12-31 · 현재 패치 **1.2.422(4)(2026-12-22) → 1.2.422(5)(2026-12-26)** (허브 `patch.current`, `since 2026-12-26`) · "1.2.422(2026-12-17~22) 업데이트에서는 결정 판매 가격 변경 없음" 추가.
- `party-split` note — 1.2.421 보스 UI 개편으로 같은 그룹 월드 간 보스 파티 모집 가능 추가.
- 새 출처 1곳: 1.2.422 업데이트 안내(816 뒤 삽입).

**수치 재계산 확인**: 상위 12종 합계 50,635,400,000(506억 3,540만) · 상위 6종 36,144,400,000(71.4%) · 6인 합계 15,080,900,000 · 4인 합계 15,979,683,334(표 반올림 15,979,683,333) · 2인 합계 25,317,700,000 — 모두 본문 값과 일치.

### 2.3 `lol-aram-mayhem-augment-guide` (28순위 · 출처 6곳, 공식 3곳)

**다시 연 출처(6곳 전부)**

| # | 출처 | 열람 결과 |
|---:|---|---|
| 1–2 | Riot 공식 26.24 패치 노트 (ko·en, 2026-12-08) | 아수라장 증강 9종 명칭(아티스트 보호·트럼펫 폭발·갈라진 하늘 업그레이드·궁극의 히드라·전부 다 무너뜨려·거인의 결의·묵직한 한 방·원 히트 원더·방출 역장)과 수치 확인. **원 히트 원더·방출 역장 둘 다 "신규(NEW)" 효과** 확인. 방출 역장: 소환사 주문·10초 영역·이동 속도 40%·스킬 가속 150·피해의 30% 미사일·60초 확인. 묵직한 한 방: 추가 공격력 25%→10%+40 확인 |
| 3 | 증바GG 증강 도감 (2026-12-31 갱신, 증강 239개·패치 26.24) | 239개 유지. 픽률 소폭 변동·**실버 S 에 그림자 질주(2.1%) 추가**. 허브 83종 스냅샷과 차이를 `where-to-check` 주석에 기록 |
| 4 | ARAM Mayhem 아수라장 증강 목록 (26.24) | 페이지 정상 열람(패치 26.24 표기) 확인 |
| 5 | League of Legends Wiki — ARAM: Mayhem/Augments | 증강 목록·등급 표 열람 확인 |
| 6 | NEXA 증강 티어·3택 비교 (/lol/aram-augment-tier/) | 빌드 도구 선언(`docs/099a`)·tool_content 렌더 대상 존재 확인 |

**본문 정정(ko·en·zh-Hant)**

- `quick-answers` item 6 · `patch-26-24-changes` p · FAQ 3 답 — "방출 역장을 새 효과로 바꿨습니다" → **"원 히트 원더와 방출 역장을 신규 효과로 바꿨습니다"**(원 히트 원더: 스킬 가속에 더해 스킬별 스킬 가속도 변환).
- `where-to-check` note — 확인일 2026-12-31 · 증바GG 12-31 집계 변동(보석 건틀릿 7.3→7.4%·되풀이 8.0% 유지·붐 앤 베이스 6.1% 유지·벌이다!!! 5.8→5.6%·운명의 무기 5.4→5.5%·무한 반복 3.2→3.3%·탱크 엔진 3.8→4.0%·장갑 충격 2.7→2.5%·궁극의 히드라 1.6→1.5%) · 실버 S 그림자 질주(2.1%) 추가 · 등급·픽률 표는 허브 83종 스냅샷 기준 명시.

**허브 스냅샷 대조(수정 금지 영역 `site/extra/lol/index.html` 읽기만)**: 83종(프리즘 28·골드 31·실버 24)·티어 S 20·A 20·B 23·C 12·D 8 · 등급별 S(프리즘 9·골드 7·실버 4) · 공식 9종 중 5종 허브 미수록 · 허브 '묵직한 한 방' 효과("공격 속도를 치명타 피해량으로 전환") — 본문 서술과 모두 일치 확인.

## 3. 분포·문서 재계산

- 분포: **2026-12-15 0편 · 2026-12-16 0편 · 2026-12-24 0편 · 2026-12-30 21편 · 2026-12-31 7편** — 28/28편 100% 최신화.
- 12-31 7편 순위: 22 `genshin-starrail-wuwa-stamina-routine-guide`(19) · 23 `silver-palace-party-synergy-guide`(14) · 24 `silver-palace-thinking-experiment-guide`(14) · 25 `silver-palace-weapons-implements-guide`(13) · 26 `silver-palace-reroll-tier-guide`(11) · 27 `maplestory-weekly-boss-crystal-guide`(8) · 28 `lol-aram-mayhem-augment-guide`(6).
- 새 TOP 10: 1 `silver-palace-equipment-build-guide` · 2 `gta-6-release-map-characters-guide` · 3 `silver-palace-district-exploration-guide` · 4 `new-releases-2027` · 5 `silver-palace-gacha-pity-system-guide` · 6 `silver-palace-reroll-banner-guide` · 7 `silver-palace-boss-gate-guide` · 8 `silver-palace-boss-combat-guide` · 9 `silver-palace-daily-vitality-farming-guide` · 10 `silver-palace-endgame-hotel-guide` (모두 12-30).
- 출처 합계 263→**265곳**(genshin 18→19 · maplestory 7→8).
- `docs/228a-guide-lastmod-priority.md` — 250-A 노트 · 우선순위표 28행 재정렬 · 상세 블록 재생성/번호 재정렬 · 기준선 분포·출처 합계 갱신.
- `docs/229a-guide-freshness-and-ops-sql.md` — 250-A 노트 · 분포 토큰 · TOP 10 표·서술 갱신.
- `data/source-labels.json` — 새 라벨 2건 en·zh-Hant 추가(명조 4.0 패치 노트 · 메이플 1.2.422 안내).
- ripple 테스트: `tests/229a`(분포 토큰) · `tests/237a`(tail_expect·heads·TOP10 끝·분포) · `tests/242a`(247-A 이후 실패하던 재계산 단언을 250-A 현행으로 복구) · `tests/243a`·`244a`·`245a`(분포·순위·heads) · `tests/247a`(분포 토큰·출처 합계). 모두 단언값만 현행 실측으로 바꿨고 검증 범위는 그대로다.

## 4. Queue 3 — `tests/100a` 16건 → 0건 (ARC 스냅샷 드리프트)

`python3 tests/100a/test_100a_seo_data.py` 기준 **436 passed · 16 failed → 453 passed · 0 failed**. 원인은 모두 같은 줄기: `docs/100a-next-seo-data.md` 의 100A-DATA 스냅샷(2026-12-24)이 그 뒤 허브(`site/extra/arc-raiders/index.html`) 변경을 따라가지 못한 드리프트였다. `docs/100a-*` 는 이번 작업 독점 수정 허용 범위 밖이라 **문서는 고치지 않고** 테스트만 현행 허브에 정합했다(문서 스냅샷 미수정 사실을 테스트 주석·검사명에 명시).

| 실패 항목 | 원인(허브 변경 커밋) | 정합 방법 |
|---|---|---|
| `weapon_table Stiletto … 일치` (1건) | 243-B(38143024)·PR #362: ARC 2.12.0 정합으로 허브 Stiletto `range` null→51.8 (123-A 최소 수정과 동일). 문서 스냅샷은 null | `SNAPSHOT_RANGE_DRIFT = {"Stiletto": 51.8}` 명시 드리프트 허용 + 문서 null·허브 51.8 확인 검사 추가 |
| `AUGS <id> 허브 문자열 일치` (10건) | 217-B(`9aa08b75`): ARC 한글명·실드 통일로 허브 AUGS 객체에 `ko: '…'` 필드 삽입 | 완전 문자열 일치 → "필드 값 전부 일치 + 선택적 `ko: '…'` 허용" 정규식 |
| `SHIELDS <id> 허브 문자열 일치` (3건) | 같은 217-B: SHIELDS 객체에 `ko` 필드 삽입 | 같은 정규식(선택적 ko 허용) |
| 허브 안내 문구(무게 한도·방패 호환·인벤 칸) (1건) | 217-B: 안내 문구 "방패"→"실드" | "무게 한도·실드 호환·인벤 칸" 으로 현행 문구 확인 |
| 허브 티어 표기(Anvil PvP·PvE 양쪽 S) (1건) | 208-A(`501d8887`): "Anvil은 PvP·PvE 양쪽 S인 유일한 무기" 문구가 기본 플래너 표기 "앤빌 · Anvil (중량탄 · PvE S / PvP S · 60발)" 로 대체 | 현행 문구 확인(의미 동일) |

- `docs/` 스냅샷 동반 여부: **100A-DATA 스냅샷(`docs/100a-next-seo-data.md`)은 미수정**(허용 범위 밖) — 테스트가 문서 드리프트 1건(Stiletto range)을 명시 허용으로 정합. 문서 스냅샷을 실제로 고치려면 100-A 문서 소유 작업이 필요하다.
- 그 밖의 `tests/100a` 검사(허브 수치 26종·분포·DPS/magDmg·플래너 예시·FAQ·커버 14종 등)는 수정 없이 통과.

## 5. Queue 3 — `tests/123a` (현행 14 passed · 추가 수정 0건)

- 현재 브랜치 기준 `tests/123a/test_123a_four_games_sync.py` 는 **pytest 14 passed · 직접 실행 FAIL 0건**이다. 지시서의 고정 `AS_OF="2026-12-26 02:35 KST"` 4건 실패는 **225-A(`e30a3486`)가 이미 해소**했다 — `AS_OF = "2026-12-29 02:35"` · 쿠폰 D-day fixture 를 `_ends()` 상대 날짜로 바꿔 시간 드리프트를 없앴고, `docs/123a-four-core-games-sync-and-audit.md` 의 `<!-- 123A-AUDIT -->` 스냅샷도 12-29 기준으로 재생성됐다.
- 250-A 에서는 동일 실패를 재현하지 못해 코드를 바꾸지 않았고(재현 시 바꾸지 않는 원칙), 12-31 시점 `python3 -m pytest tests/123a -q` 14 passed · 스크립트 실행 FAIL 0건으로 현재 정합을 확인했다. 문서 §2 제목의 "2026-12-26 02:35 KST" 는 123-A 당시 열람 시각 이력이라 그대로 두었다(테스트 `test_doc_required_sections_and_limits` 가 고정 검증).

## 6. 한계·범위 밖 메모

- `docs/100a-next-seo-data.md` 100A-DATA 스냅샷의 Stiletto `range` null 은 남아 있다(수정 금지 영역). 테스트가 드리프트를 명시한다.
- `site/extra/lol/index.html`·`site/extra/maplestory/index.html` 등 허브 데이터는 동결 영역이라 수정하지 않았다. 증바GG 12-31 집계와의 픽률 차이·실버 S 그림자 질주 추가는 가이드 주석에 기록만 했다.
- HoYoWiki 2970 의 원신 자동 회복 상한 160 표기, 스타레일 1.3 공지의 예비 개척력 1회 240 표기는 원문이 그대로 남은 것이라 가이드 주석에서 공식 최신값(200·300)과 차이를 밝혔다.
- curl 이 403 을 주는 사이트(HoYoverse 고객센터·jeungba.gg·namu.wiki·wiki.gg)는 web_fetch 열람으로 본문을 확인했다.

## 7. 검증과 재현

```bash
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 scripts/verify_images.py
python3 scripts/audit_seo_schema_rich.py
python3 tests/run_js_tests.py
python3 tests/100a/test_100a_seo_data.py
python3 -m pytest tests/123a tests/229a tests/237a tests/242a tests/243a tests/244a tests/245a tests/247a -q
```
