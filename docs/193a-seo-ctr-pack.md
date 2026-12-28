# 193-A — GSC·네이버 수동 색인 상위 30 URL & 메타 설명 CTR 점검팩

- **기준 커밋**: `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`
- **빌드**: `python3 scripts/build.py --clean` → `python3 scripts/check_build.py` **콘텐츠 123 · HTML 162 · 오류 0 · 경고 0** (실측 2026-12-28 KST)
- **dist sitemap**: `/sitemap.xml` **155 URL** — 전부 `https://goldmir-95.github.io` (비-자기 도메인 0건). 이 문서의 수동 색인 목록은 **이 정적 GitHub Pages dist 기준**입니다.
- **상위 30 선정**: `python3 scripts/export_gsc_indexing_urls.py --as-of 2026-12-28 --format json` (읽기 전용) → 후보 161 · 요청 가능 **155** · 제외 6(`not_found_404` 1 · `draft` 1 · `noindex_meta` 4) · canonical 검증 **155/155 정상** · 경고 0 · 오류 0. 이 중 **1~30위**(P1 20 + P2 10)를 이 점검팩 대상으로 삼았습니다.
- **작성 시각**: 2026-12-28 KST · **수정 범위**: `docs/193a-seo-ctr-pack.md` · `tests/193a/` 만 (`site/**`·`data/guides/**`·`data/**`·`scripts/build.py` 무수정, dist 빌드 후 HEAD 복원 예정)

> **수동 색인 요청·검색엔진 콘솔 로그인은 실행하지 않았습니다.** 이 문서는 요청 리스트와 문구 제안이며, GSC·네이버 서치어드바이저에 실제로 요청하려면 운영자 로그인이 필요합니다. 제안 문구는 `data/guides/<slug>.json` 의 `title[lang]`·`summary[lang]`(허브는 빌드 템플릿) 소관이라 `data/guides/**` 수정 금지 범위 밖으로 **미적용**입니다.

## 1. 핵심 발견 (실측 30 URL)

- **canonical**: 30/30 자기 참조 · `https://goldmir-95.github.io{path}` 일치(불일치 0).
- **국문 가이드 title 과소(25자 미만)**: **12건** — `실버 팰리스 장비 세팅`(19자)처럼 브랜드 접미 ` · NEXA` 포함 19~23자로, 검색 의도(버전·숫자·핵심 키워드)가 제목에 없어 CTR이 낮을 자리입니다.
- **title 60자 초과**: **1건** — `/lol/` 65자(키워드 6개 나열 + `| 리그 오브 레전드 26.24`).
- **meta description이 `…`로 잘림(build 160자 clip)**: **11건** — 허브 2건(`/lol/`·`/silver-palace/`) · ko 가이드 3건(일일·파티·사고 실험) · en 가이드 6건(아수라장·초반 육성·보스전·보스/게이트·전투/파티·리세마라). 문장이 중간에서 끊겨 SERP에서 마무리가 안 보입니다.
- **영문 description 110자 미만**: **2건** — en 호텔(90자)·파티(105자)는 핵심 정보 부족.
- **키워드 잠식(중복)**: `ko/guides/silver-palace-reroll-tier-guide`(#16 리세마라 우선순위)와 `ko/guides/silver-palace-reroll-banner-guide`(#22 리세마라 방법) — 제목 유사도 0.86, description 첫 문장이 사실상 동일(`실버 팰리스 리세마라는 필수가 아닙니다…`). 본문은 서로 다른 내용(유사도 0.19)이므로 **제목·설명을 역할별로 분리**해야 합니다.
- **만료 쿠폰이 메타 설명·본문에 남음**: `/silver-palace/` meta description 끝이 `쿠폰 SILVERPALACE1214(12-22…` 로 시작해 잘려 있습니다. SSOT(`site/static/js/nexa-shared-data.js`) 기준 `SILVERPALACE1214` 는 `ends 2026-12-22T00:59` 로 **이미 EXPIRED**이고, 빌드 HTML에도 쿠폰 문자열이 29회(FAQ JSON-LD 포함) 남아 있습니다 → 만료 쿠폰을 파는 줄 알 수 있는 신뢰·CTR 손실. `site/**` 소관이라 미수정, 후속 수정 제안.
- **호스트 이원화 주의**: 191-A 실측 기준 Next.js Production(`https://goldmir-95-github-io.vercel.app`)의 `/sitemap.xml` 은 **55 URL(전부 vercel.app)**, 이 점검팩의 정적 GitHub Pages `dist/sitemap.xml` 은 **155 URL(전부 goldmir-95.github.io)** 입니다. **GSC 속성(`goldmir-95.github.io`)에는 goldmir-95.github.io sitemap/URL만 제출**하고, vercel.app sitemap은 별도 호스트 속성으로 취급하거나 canonical 호스트를 하나로 정하기 전에는 함께 제출하지 마세요.

## 2. 점검 기준(제안)

| 로캘 | title 길이(공백·접미 포함, 자) | description 길이(자) |
|---|---|---|
| ko | 18~52 (권장 28~44) | 80~158 (목표 100~150, 끝맺음 완전) |
| en | 20~60 (권장 45~58) | 110~158 (목표 125~155) |
| zh-Hant | 8~40 | 70~140 |

> 길이는 HTML의 실제 `<title>`·`<meta name="description">` 문자열 길이(문자 수, 공백 포함)입니다. 구글 SERP는 대략 580px(국문 약 30~35자)·설명 약 155~160자에서 자르므로, 위 기준은 **빌드 clip(160자)에 걸리지 않고 문장이 끝나는지**를 우선 봅니다.

## 3. 상위 30 URL 현황 진단표 (dist HTML 실측)

| 순위 | 우선 | 경로 | 유형 · 로캘 | lastmod | 실제 `<title>` (자) | 실제 description (자) | canonical | 발견 |
|---:|---|---|---|---|---|---|---|---|
| 1 | P1 | `/lol/` | hub · ko | 2026-12-26 | LoL 챔피언 티어표 · 빌드 · 룬 · 카운터 · 증강 3택 · 초보 가이드 FAQ \| 리그 오브 레전드 26.24 (65) | 리그 오브 레전드 허브. 역할·티어 필터와 정렬로 보는 전체 챔피언 목록·상세 추천 24챔피언 티어표, 챔피언별 빌드·추천 룬·카운터, 인게임 10초 증강 3택 비교기와 결과 공유 링크, 증강 도감·시너지 조합, 초보 가이드 FAQ, 솔로 랭크 전 포지션 추천(탑 실측·그 외 NEXA… (160) | ok | title 60자 초과, desc가 …로 잘림(build 160자 clip), desc 160자 상한 도달 |
| 2 | P1 | `/tft/` | hub · ko | 2026-12-26 | 롤토체스 시즌 19 19.2 메타 덱 티어표 · 아이템 조합표 \| 현재 패치 19.2 (47) | 롤토체스 시즌 19 프리즘 투어 허브. 패치 19.2 메타 덱 티어표(S/A)입니다. 완성 아이템 36종 조합 계산기, 덱별 핵심 유닛·추천 아이템·레벨업 타이밍, 증강 티어와 실전 팁을 한 화면에 정리했습니다. (118) | ok | — |
| 3 | P1 | `/lol/aram-augment-tier/` | tool · ko | 2026-12-26 | 롤 증바람 증강 티어·3택 비교 — 아수라장 증강 83종 등급·픽률 · 리그 오브 레전드 · NEXA (56) | 리그 오브 레전드 아수라장(증바람) 증강 83종의 등급·티어·픽률과 챔피언 24명의 3택 비교를 정리했습니다. 게임에 뜬 증강 3개를 넣으면 추천 점수 순위와 이유를 보여줍니다. 패치 26.24 기준. (112) | ok | — |
| 4 | P1 | `/tft/item-combiner/` | tool · ko | 2026-12-26 | 롤토체스 아이템 조합 계산기 — 재료 2개로 완성템 36종 찾기 · 전략적 팀 전투 · NEXA (53) | 패치 19.2 기준 롤토체스 아이템 조합표입니다. 재료 8종 중 2개를 고르면 완성 아이템 36종의 효과와 메타 덱 사용처를 바로 확인할 수 있습니다. (84) | ok | — |
| 5 | P1 | `/silver-palace/` | hub · ko | 2026-12-16 | 실버 팰리스 공략 \| 캐릭터 20명 도감·파티 빌더·활력·천장 계산 (37) | 실버 팰리스(Silver Palace) 1.0 공략 허브. 캐릭터 20명 도감과 추천 조합·4인 파티 빌더, 7속성 상성, 금고 31곳·퍼즐 8종, 보스 12종 내성·테너시티 표, 게이트 8종 임플리먼트 파밍표, 공략 52건 검색, 쿠폰 SILVERPALACE1214(12-22… (156) | ok | desc가 …로 잘림(build 160자 clip) |
| 6 | P1 | `/ko/guides/lol-aram-mayhem-augment-guide/` | guide · ko | 2026-12-24 | 롤 증바람 증강 3택 선택법 · NEXA (22) | 판마다 뜨는 증강 3개 중 무엇을 고를지, 등급(프리즘·골드·실버)과 참고 티어 S·A·B·C·D, 챔피언별 추천 점수로 정리했습니다. 패치 26.24 기준 83종의 픽률·효과와 대표 10명의 3택 예시, 26.24 공식 패치 노트가 바꾼 9종을 함께 봅니다. (145) | ok | 국문 title 25자 미만 |
| 7 | P1 | `/en/guides/lol-aram-mayhem-augment-guide/` | guide · en | 2026-12-24 | LoL ARAM Mayhem augment 3-pick guide · NEXA (43) | Which of the three augments shown each round should you take? This guide sorts 83 augments by grade (Prism, Gold, Silver), reference tier (S to D) and pick… (156) | ok | desc가 …로 잘림(build 160자 clip) |
| 8 | P1 | `/zh-hant/guides/lol-aram-mayhem-augment-guide/` | guide · zh-Hant | 2026-12-24 | 英雄聯盟大混戰強化三選一指南 · NEXA (21) | 每回合出現的三個強化符文該選哪一個？本文依 26.24 版本整理 83 種強化符文的等級（稜彩、黃金、白銀）、參考階級（S 至 D）與選取率，附上 10 位英雄的三選一範例，以及 26.24 官方改版說明調整的 9 種強化。分數為 NEXA 推薦推薦，並非實際對戰勝率。 (135) | ok | — |
| 9 | P1 | `/ko/guides/silver-palace-beginner-progression-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 초반 육성 루트 · NEXA (22) | 1.0 기준 첫 주에 할 일을 순서대로 정리했습니다. 스토리로 기능을 열고, 8단계 단계 계획으로 명성을 올리고, 활력 240은 경험치 → 오운스 → 주력 팀 재료 순으로 씁니다. 4인 한 팀에만 투자하고 안정제와 리액터 결정은 후반을 위해 남기는 것이 요점입니다. (148) | ok | 국문 title 25자 미만 |
| 10 | P1 | `/ko/guides/silver-palace-boss-combat-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 보스전 공략 · NEXA (20) | 1.0 보스전은 속성 상성 싸움이 아니라 타이밍 시험입니다. 노랑은 패링, 빨강은 회피, 파랑은 강공격으로 끊고, 스턴 게이지가 차면 취약 배율을 150%까지 올린 뒤 주력 딜러로 처형을 넣습니다. (110) | ok | 국문 title 25자 미만 |
| 11 | P1 | `/ko/guides/silver-palace-boss-gate-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 보스 12종·게이트 공략 · NEXA (27) | 실버 팰리스에는 약점 속성이 없습니다. 모든 적이 7속성에 10% 바닥 내성을 갖고, 보스는 한 속성만 40%까지 올라가 그 속성 피해가 60%로 깎입니다. (87) | ok | — |
| 12 | P1 | `/ko/guides/silver-palace-combat-reactions-team-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 공명 반응·파티 가이드 · NEXA (26) | 실버 팰리스에는 원소 상성표가 없습니다. 대신 속성마다 따로 쌓이는 공명 게이지와 일곱 가지 공명 효과가 있고, 전투는 '스턴 쌓기 → 격파 → 처형 → 약화' 네 박자로 돌아갑니다. 일곱 효과의 실제 동작과 무과금으로 맞출 수 있는 4인 파티 여섯 개를 정리했습니다. (150) | ok | — |
| 13 | P1 | `/ko/guides/silver-palace-daily-vitality-farming-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 일일·주간 루틴 · NEXA (22) | 활력은 상한 240에 6분당 1 회복이라 24시간마다 한 번 비워야 하고, 게이트 한 판은 30, 사건 회고는 60입니다. 이 글은 일일 초기화(서버 04:00·KST 05:00)와 월요일 주간 초기화를 기준으로, 명성 20·30·40·50·60·70에서 열리는 위기 등급과 그 등급이… (160) | ok | 국문 title 25자 미만, desc가 …로 잘림(build 160자 clip), desc 160자 상한 도달 |
| 14 | P1 | `/ko/guides/silver-palace-endgame-hotel-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 엔드게임 공략 · NEXA (21) | 힐베르트 호텔은 입장이 무료이고 활력은 체크인 인센티브(60)에만 씁니다. 주간 메리트는 상한 3,000이고 월요일 04:00(서버)에 초기화되며, 1,500짜리 두 판이면 상한에 닿습니다. 사건 회고는 주 3회·활력 60이고 위기 등급 2에서 열립니다. (142) | ok | 국문 title 25자 미만 |
| 15 | P1 | `/ko/guides/silver-palace-party-synergy-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 파티 조합 가이드 · NEXA (23) | 실버 팰리스는 속성 상성표가 없는 대신 역할 배분과 공명 게이지 몰기가 전투를 가릅니다. 이 글은 네 자리에 무엇을 넣고 무엇을 빼는지, 스턴 8,000 게이지를 14번에 깨는 사이클, 무과금·소과금·종결 9개 스쿼드의 운용과 교대 순서, 보스 내성을 보고 팀을 바꾸는 기준까지 1.0… (160) | ok | 국문 title 25자 미만, desc가 …로 잘림(build 160자 clip), desc 160자 상한 도달 |
| 16 | P1 | `/ko/guides/silver-palace-reroll-tier-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 리세마라 우선순위 · NEXA (23) | 실버 팰리스 리세마라는 필수가 아닙니다. 14일 출석으로 5성 신시아 2세와 전용 모티브가 무료로 들어오고, 초보자 공연은 50회 안에 5성을 확정으로 줍니다. (89) | ok | 국문 title 25자 미만 |
| 17 | P1 | `/ko/guides/silver-palace-thinking-experiment-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 사고 실험 공략 · NEXA (22) | 사고 실험은 5번 방부터 두 팀 480초입니다. 방 10개의 적 레벨과 별 기준 시간, 두 팀을 나누는 규칙(공명 3+1·서포터와 생존 분산·격파 각 1), 무료 7명으로 8칸이 안 되는 이유와 현실적인 두 팀 예시, 8명을 키우는 오운스 배분, 별 30개 보상 1,600 결정, 가설… (160) | ok | 국문 title 25자 미만, desc가 …로 잘림(build 160자 clip), desc 160자 상한 도달 |
| 18 | P1 | `/ko/guides/silver-palace-weapons-implements-guide/` | guide · ko | 2026-12-16 | 실버 팰리스 무기·임플리먼트 우선순위 · NEXA (27) | 실버 팰리스에서 무기(모티브)는 등급이 아니라 정체성으로 고르고, 임플리먼트는 4세트 하나로 끝나며, 스킬은 캐릭터마다 올리는 순서가 다릅니다. 이 글은 1.0 기준 캐릭터 20명의 스킬 우선순위와 역할별 임플리먼트 세트, 무과금·과금 파티 조합, 투자 순서를 한 장에 모았습니다. (157) | ok | — |
| 19 | P1 | `/ko/guides/silver-palace-district-exploration-guide/` | guide · ko | 2026-12-15 | 실버 팰리스 실버니아 탐험 · NEXA (21) | 실버니아 12개 구역과 하수도에는 상자·퍼즐·전투·유실물·수집품을 합쳐 1,044개 지점이 있고, 전부 정리하면 리액터 결정 7,045개가 나옵니다. 요령은 세 가지입니다. (96) | ok | 국문 title 25자 미만 |
| 20 | P1 | `/ko/guides/silver-palace-equipment-build-guide/` | guide · ko | 2026-12-15 | 실버 팰리스 장비 세팅 · NEXA (19) | 실버 팰리스 장비는 랜덤 옵션 파밍이 없습니다. 임플리먼트는 같은 이름·등급·레벨이면 능력치가 완전히 같고, 4세트를 맞추는 것이 전부입니다. 그래서 육성은 '세트를 고르고, 그 세트를 가장 높은 위기 등급에서 다시 파밍하고, 오운스는 세트 4피스 강화에 먼저 쓰는' 순서가 됩니다. (158) | ok | 국문 title 25자 미만 |
| 21 | P2 | `/ko/guides/silver-palace-gacha-pity-system-guide/` | guide · ko | 2026-12-15 | 실버 팰리스 뽑기·천장 구조 · NEXA (22) | 실버 팰리스는 공연마다 천장이 다르고, 종류가 같은 공연끼리만 횟수가 이월됩니다. 한정 캐릭터 100회·한정 모티브 80회·상시 80회·초보자 50회, 5성 기본 확률 0.8%에 픽업 0.4%, 그리고 '빗나가도 픽업 카운터는 초기화되지 않는다'는 규칙까지 표로 정리했습니다. (154) | ok | 국문 title 25자 미만 |
| 22 | P2 | `/ko/guides/silver-palace-reroll-banner-guide/` | guide · ko | 2026-12-15 | 실버 팰리스 리세마라 방법 · NEXA (21) | 실버 팰리스 리세마라는 필수가 아닙니다. 초보자 공연 50회 안에 5성이 확정되고, 14일 접속만 해도 5성 신시아 2세와 전용 모티브가 무료로 들어옵니다. (87) | ok | 국문 title 25자 미만 |
| 23 | P2 | `/en/guides/silver-palace-beginner-progression-guide/` | guide · en | 2026-12-16 | Silver Palace Early Progression · NEXA (38) | A first-week order of operations for Silver Palace 1.0: unlock systems through the main story, raise Reputation with the eight-step Phase Plan, and spend… (154) | ok | desc가 …로 잘림(build 160자 clip) |
| 24 | P2 | `/en/guides/silver-palace-boss-combat-guide/` | guide · en | 2026-12-16 | Silver Palace Boss Guide · NEXA (31) | A 1.0 boss fight is a timing test, not an element puzzle. Parry the yellow flash, dodge the red one, interrupt the blue one, then push Vulnerability to 150% on… (160) | ok | desc가 …로 잘림(build 160자 clip) |
| 25 | P2 | `/en/guides/silver-palace-boss-gate-guide/` | guide · en | 2026-12-16 | Silver Palace Bosses & Gauntlets · NEXA (39) | Silver Palace has no weak attributes. Every enemy carries a 10% floor resistance to all seven attributes, and a boss raises just one of them to 40%, which cuts… (160) | ok | desc가 …로 잘림(build 160자 clip) |
| 26 | P2 | `/en/guides/silver-palace-combat-reactions-team-guide/` | guide · en | 2026-12-16 | Silver Palace Combat & F2P Teams · NEXA (39) | Silver Palace has no element counter chart. Instead each Reactor attribute fills its own Resonance meter and fires one of seven effects, and every fight runs… (158) | ok | desc가 …로 잘림(build 160자 clip) |
| 27 | P2 | `/en/guides/silver-palace-daily-vitality-farming-guide/` | guide · en | 2026-12-16 | Silver Palace Daily Routine · NEXA (34) | Vitality caps at 240, refills one point every six minutes and therefore has to be emptied about once a day; a gauntlet costs 30 and Case Review 60. (147) | ok | — |
| 28 | P2 | `/en/guides/silver-palace-endgame-hotel-guide/` | guide · en | 2026-12-16 | Silver Palace Endgame Guide · NEXA (34) | Hilbert's Hotel costs nothing to enter and Vitality only goes to Check-In Incentives (60). (90) | ok | 영문 desc 110자 미만 |
| 29 | P2 | `/en/guides/silver-palace-party-synergy-guide/` | guide · en | 2026-12-16 | Silver Palace Party Guide · NEXA (32) | Silver Palace has no counter chart; role budgeting and pooling the Resonance gauge decide fights instead. (105) | ok | 영문 desc 110자 미만 |
| 30 | P2 | `/en/guides/silver-palace-reroll-tier-guide/` | guide · en | 2026-12-16 | Silver Palace Reroll Tier Guide · NEXA (38) | Rerolling is optional in Silver Palace. The 14-day login hands you 5-star Cynthia II with her signature Motive, and the beginner banner guarantees a 5-star… (156) | ok | desc가 …로 잘림(build 160자 clip) |

## 4. CTR 개선 제안 30 URL

| 순위 | 경로 | 제안 `<title>` (자) | 제안 description (자) | 개선 포인트 |
|---:|---|---|---|---|
| 1 | `/lol/` | LoL 챔피언 티어표·빌드·룬·카운터 — 패치 26.24 공략 허브 \| NEXA (44) | 리그 오브 레전드 26.24 허브. 추천 24챔피언 티어표, 챔피언별 빌드·룬·카운터, 인게임 10초 증강 3택 비교기와 결과 공유, 증강 도감·시너지, 초보 가이드 FAQ, 솔로 랭크 전 포지션 추천을 한 화면에. (120) | title 65→44자(키워드 나열 축약, `| NEXA` 정리) · desc 160 clip 해소(문장 완결) · 26.24·24챔피언 숫자 유지 |
| 2 | `/tft/` | 롤토체스 시즌 19 19.2 메타 덱 티어표 · 아이템 조합표 \| 현재 패치 19.2 (47) | 롤토체스 시즌 19 프리즘 투어 허브. 패치 19.2 메타 덱 티어표(S/A)와 완성 아이템 36종 조합 계산기, 덱별 핵심 유닛·추천 아이템·레벨업 타이밍, 증강 티어·실전 팁을 한 화면에 정리했습니다. (114) | 현행 유지(통과) · desc에 "완성 아이템 36종 계산기" 보강 |
| 3 | `/lol/aram-augment-tier/` | 롤 증바람 증강 티어·3택 비교 — 아수라장 증강 83종 등급·픽률 · NEXA (44) | 리그 오브 레전드 아수라장(증바람) 증강 83종의 등급·티어·픽률과 챔피언 24명의 3택 비교를 정리했습니다. 게임에 뜬 증강 3개를 넣으면 추천 점수 순위와 이유를 보여줍니다. 패치 26.24 기준. (112) | 현행 title 유지 · desc "패치 26.24 기준" 끝맺음 유지 |
| 4 | `/tft/item-combiner/` | 롤토체스 아이템 조합 계산기 — 재료 2개로 완성템 36종 찾기 · NEXA (42) | 패치 19.2 기준 롤토체스 아이템 조합표입니다. 재료 8종 중 2개를 고르면 완성 아이템 36종의 효과와 메타 덱 사용처를 바로 확인할 수 있습니다. (84) | desc 84자 — patch 19.2·36종 숫자는 좋음, "패치 19.2 기준" 앞 배치 유지 |
| 5 | `/silver-palace/` | 실버 팰리스 공략 \| 캐릭터 20명 도감·파티 빌더·활력·천장 계산 (37) | 실버 팰리스(Silver Palace) 1.0 공략 허브. 캐릭터 20명 도감과 4인 파티 빌더, 7속성 공명, 금고 31곳·퍼즐 8종, 보스 12종 내성·테너시티 표, 게이트 8종 임플리먼트 파밍표, 공략 52건 검색, 루틴·천장 계산기까지 한 곳에. (141) | 만료 쿠폰 SILVERPALACE1214 문구 제거(신뢰) · 141자로 끝맺음 · 핵심 도구(파티 빌더·천장 계산기) 유지 |
| 6 | `/ko/guides/lol-aram-mayhem-augment-guide/` | 롤 증바람 증강 3택 선택법 — 83종 티어·픽률 (26.24) · NEXA (42) | 판마다 뜨는 증강 3개 중 무엇을 고를지, 등급(프리즘·골드·실버)과 참고 티어 S~D, 챔피언별 추천 점수로 정리했습니다. 패치 26.24 기준 83종 픽률·효과, 대표 10명의 3택 예시, 패치 노트가 바꾼 9종까지. (123) | title 22→42자: 83종·픽률·(26.24) 추가 · desc 145→123자로 핵심 선행 |
| 7 | `/en/guides/lol-aram-mayhem-augment-guide/` | LoL ARAM Mayhem Augment Guide — 3-Pick Tier (26.24) · NEXA (58) | Which augment should you take? 83 augments ranked by grade, tier S–D and pick rate in 26.24, plus 3-pick examples for 10 champions and 9 changed by the notes. (158) | en title에 (26.24)·3-Pick 추가 · desc clip 해소 158자 완결 |
| 8 | `/zh-hant/guides/lol-aram-mayhem-augment-guide/` | 英雄聯盟大混戰強化三選一指南 · NEXA (21) | 每回合出現的三個強化符文該選哪一個？本文依 26.24 版本整理 83 種強化符文的等級（稜彩、黃金、白銀）、參考階級（S 至 D）與選取率，附上 10 位英雄的三選一範例，以及 24 官方改版說明調整的 9 種強化。分數為 NEXA 推薦，並非實際對戰勝率。 (130) | zh 현행 유지(통과) · 중복 표현 "推薦推薦" 정리 |
| 9 | `/ko/guides/silver-palace-beginner-progression-guide/` | 실버 팰리스 초반 육성 루트 — 첫 주 활력 240·명성 순서 · NEXA (41) | 1.0 기준 첫 주에 할 일을 순서대로 정리했습니다. 스토리로 기능을 열고, 8단계 단계 계획으로 명성을 올리고, 활력 240은 경험치 → 오운스 → 주력 팀 재료 순으로 씁니다. 4인 한 팀에만 투자하고 안정제와 리액터 결정은 후반을 위해 남기는 것이 요점입니다. (148) | title 22→41자: 활력 240·명성 순서 숫자 추가 · desc 148자 유지 |
| 10 | `/ko/guides/silver-palace-boss-combat-guide/` | 실버 팰리스 보스전 공략 — 패링 색 구분·스턴 처형 (1.0) · NEXA (42) | 1.0 보스전은 속성 상성 싸움이 아니라 타이밍 시험입니다. 노랑은 패링, 빨강은 회피, 파랑은 강공격으로 끊고, 스턴 게이지가 차면 취약 배율을 150%까지 올린 뒤 주력 딜러로 처형을 넣습니다. (110) | title 20→42자: 패링 색 구분·스턴 처형(1.0) · desc 110자 유지 |
| 11 | `/ko/guides/silver-palace-boss-gate-guide/` | 실버 팰리스 보스 12종·게이트 8종 공략 — 40% 내성·테너시티 · NEXA (44) | 실버 팰리스에는 약점 속성이 없습니다. 모든 적이 7속성에 10% 바닥 내성을 갖고, 보스는 한 속성만 40%까지 올라가 그 속성 피해가 60%로 깎입니다. 보스 12종의 신호와 대응, 테너시티별 브레이커 선택, 게이트 8종 드롭 세트를 정리했습니다. (140) | title 27→44자: 게이트 8종·40% 내성·테너시티 명시 · desc 87→140자 보강 |
| 12 | `/ko/guides/silver-palace-combat-reactions-team-guide/` | 실버 팰리스 공명 반응·파티 가이드 · NEXA (26) | 실버 팰리스에는 원소 상성표가 없습니다. 대신 속성마다 따로 쌓이는 공명 게이지와 일곱 가지 공명 효과가 있고, 전투는 '스턴 쌓기 → 격파 → 처형 → 약화' 네 박자로 돌아갑니다. 일곱 효과의 실제 동작과 무과금으로 맞출 수 있는 4인 파티 여섯 개를 정리했습니다. (150) | 현행 유지(통과) · 150자 완결 |
| 13 | `/ko/guides/silver-palace-daily-vitality-farming-guide/` | 실버 팰리스 일일·주간 루틴 — 활력 240·위기 등급 표 · NEXA (39) | 활력은 상한 240·6분당 1 회복, 게이트 30·사건 회고 60입니다. 서버 04:00(KST 05:00) 일일 초기화와 월요일 주간 초기화 기준으로 명성 20~70 위기 등급, 30 활력 우선순위, 오운스·결정 배분, 무과금 첫 주 1,680 활력 순서를 정리했습니다. (152) | title 22→39자: 활력 240·위기 등급 표 · desc 160 clip → 152자 완결 |
| 14 | `/ko/guides/silver-palace-endgame-hotel-guide/` | 실버 팰리스 엔드게임 — 힐베르트 호텔·사건 회고·사고 실험 · NEXA (40) | 힐베르트 호텔은 입장이 무료이고 활력은 체크인 인센티브(60)에만 씁니다. 주간 메리트는 상한 3,000이고 월요일 04:00(서버)에 초기화되며, 1,500짜리 두 판이면 상한에 닿습니다. 사건 회고는 주 3회·활력 60이고 위기 등급 2에서 열립니다. (142) | title 21→40자: 힐베르트 호텔·사건 회고·사고 실험 키워드 · desc 142자 유지 |
| 15 | `/ko/guides/silver-palace-party-synergy-guide/` | 실버 팰리스 파티 조합 — 무과금 9스쿼드·스턴 14회 사이클 · NEXA (41) | 실버 팰리스는 역할 배분과 공명 게이지 몰기가 전투를 가릅니다. 네 자리 구성, 스턴 8,000 게이지를 14번에 깨는 사이클, 무과금·소과금·종결 9개 스쿼드의 운용과 교대 순서, 보스 내성에 따라 팀을 바꾸는 기준을 1.0 데이터로 정리했습니다. (139) | title 23→41자: 무과금 9스쿼드·스턴 14회 사이클 · desc clip → 139자 완결 |
| 16 | `/ko/guides/silver-palace-reroll-tier-guide/` | 실버 팰리스 리세마라 우선순위 — 신데렐라·그라티아·틴슬리 · NEXA (39) | 리세마라는 필수가 아닙니다. 14일 출석으로 5성 신시아 2세와 전용 모티브가 무료로 들어오고, 초보자 공연은 50회 안에 5성 확정. 그래도 다시 시작한다면 목표는 한정 신데렐라(2027-01-04까지)와 그라티아·틴슬리·렉스입니다. 회차 시간·뽑기 수 실측 포함. (149) | title 39자로 키워드 추가(신데렐라·그라티아·틴슬리) · desc 149자로 #22와 차별화 |
| 17 | `/ko/guides/silver-palace-thinking-experiment-guide/` | 실버 팰리스 사고 실험 공략 — 10방·두 팀 480초·별 30개 · NEXA (43) | 사고 실험은 5번 방부터 두 팀 480초입니다. 방 10개 적 레벨과 별 기준 시간, 두 팀 나누는 규칙(공명 3+1·격파 각 1), 무료 7명의 한계와 현실적인 두 팀 예시, 8명 오운스 배분, 별 30개 보상 1,600 결정, 브레인스톰까지 정리했습니다. (144) | title 22→43자: 10방·두 팀 480초·별 30개 · desc clip → 144자 완결 |
| 18 | `/ko/guides/silver-palace-weapons-implements-guide/` | 실버 팰리스 무기·임플리먼트 우선순위 · NEXA (27) | 실버 팰리스에서 무기(모티브)는 등급이 아니라 정체성으로 고르고, 임플리먼트는 4세트 하나로 끝나며, 스킬은 캐릭터마다 올리는 순서가 다릅니다. 이 글은 1.0 기준 캐릭터 20명의 스킬 우선순위와 역할별 임플리먼트 세트, 무과금·과금 파티 조합, 투자 순서를 한 장에 모았습니다. (157) | 현행 유지(통과) · desc 157자(상한 근접 — 1자 여유) |
| 19 | `/ko/guides/silver-palace-district-exploration-guide/` | 실버 팰리스 실버니아 탐험 — 12구역 1,044곳·결정 7,045개 · NEXA (45) | 실버니아 12개 구역과 하수도에는 상자·퍼즐·전투·유실물·수집품을 합쳐 1,044개 지점이 있고, 전부 정리하면 리액터 결정 7,045개가 나옵니다. 요령은 세 가지입니다. 첫날은 이동 거점만 열고, 결정이 많은 구역부터 비우고, 상자는 머리 위와 지하까지 확인하는 것. (151) | title 21→45자: 12구역 1,044곳·결정 7,045개 · desc 96→151자 보강 |
| 20 | `/ko/guides/silver-palace-equipment-build-guide/` | 실버 팰리스 장비 세팅 — 임플리먼트 4세트·오운스 우선순위 · NEXA (40) | 실버 팰리스 장비는 랜덤 옵션 파밍이 없습니다. 임플리먼트는 같은 이름·등급·레벨이면 능력치가 완전히 같고, 4세트를 맞추는 것이 전부입니다. 그래서 육성은 '세트를 고르고, 그 세트를 가장 높은 위기 등급에서 다시 파밍하고, 오운스는 세트 4피스 강화에 먼저 쓰는' 순서가 됩니다. (158) | title 19→40자: 임플리먼트 4세트·오운스 우선순위 · desc 158자 유지 |
| 21 | `/ko/guides/silver-palace-gacha-pity-system-guide/` | 실버 팰리스 뽑기·천장 구조 — 100·80·50회 확률표 · NEXA (39) | 실버 팰리스는 공연마다 천장이 다르고, 종류가 같은 공연끼리만 횟수가 이월됩니다. 한정 캐릭터 100회·한정 모티브 80회·상시 80회·초보자 50회, 5성 기본 확률 0.8%에 픽업 0.4%, 그리고 '빗나가도 픽업 카운터는 초기화되지 않는다'는 규칙까지 표로 정리했습니다. (154) | title 22→39자: 100·80·50회 확률표 · desc 154자 유지 |
| 22 | `/ko/guides/silver-palace-reroll-banner-guide/` | 실버 팰리스 리세마라 방법 — 공연별 천장·소요 시간·중단 기준 · NEXA (42) | 처음부터 좋은 계정으로 시작하고 싶을 때를 위한 리세마라 방법과 회차당 소요 시간, 공연별 천장(초보자 50회 확정), 누구를 노리고 언제 멈출지, 계정 귀속 위험까지 출시 방송과 커뮤니티 자료로 확인한 범위에서 정리했습니다. (126) | title 42자로 #16과 역할 분리(방법·천장·중단 기준) · desc 126자로 차별화 |
| 23 | `/en/guides/silver-palace-beginner-progression-guide/` | Silver Palace Early Progression — Week 1 (1.0) · NEXA (53) | Week one in 1.0: unlock systems via story, raise Reputation with the Phase Plan, spend Vitality on EXP → Ounce → team gear, invest in one team of four. (151) | en title 53자 · desc clip(154)→151자 완결 |
| 24 | `/en/guides/silver-palace-boss-combat-guide/` | Silver Palace Boss Guide — Parry & Stun (1.0) · NEXA (52) | Boss fights are a timing test: parry yellow, dodge red, interrupt blue, push Vulnerability to 150% then Execute. Each boss resists one attribute at 40%. (152) | en title 52자(Parry & Stun) · desc clip(160)→152자 완결 |
| 25 | `/en/guides/silver-palace-boss-gate-guide/` | Silver Palace Bosses & Gauntlets (1.0) · NEXA (45) | No weak attributes: all enemies have 10% resistance to all seven; a boss raises one to 40%. Covers 12 bosses, Breaker picks by Tenacity, 8 gauntlets. (149) | en title 45자 · desc clip(160)→149자 완결 |
| 26 | `/en/guides/silver-palace-combat-reactions-team-guide/` | Silver Palace Combat & F2P Teams (1.0) · NEXA (45) | No counter chart: each Reactor attribute fills its own Resonance meter with one of seven effects. Fights run stun → break → Execute → Weakened. Six F2P teams. (158) | en title 45자 · desc clip(158)→158자 완결 |
| 27 | `/en/guides/silver-palace-daily-vitality-farming-guide/` | Silver Palace Daily Routine · NEXA (34) | Vitality caps at 240, refills one point every six minutes and therefore has to be emptied about once a day; a gauntlet costs 30 and Case Review 60. (147) | 현행 유지(통과) · 147자 완결 |
| 28 | `/en/guides/silver-palace-endgame-hotel-guide/` | Silver Palace Endgame — Hilbert's Hotel (1.0) · NEXA (52) | Hilbert's Hotel is free — Vitality buys Check-In Incentives (60). Merits cap 3,000, Case Review 3× a week at 60 Vitality; Thought Experiment needs 2 teams. (155) | en title 52자 · desc 90→155자 보강 |
| 29 | `/en/guides/silver-palace-party-synergy-guide/` | Silver Palace Party Guide — 9 Squads (1.0) · NEXA (49) | No counter chart: role budgeting and Resonance pooling decide fights. Covers four seats, a 14-hit 8,000-gauge Stun cycle, and nine F2P-to-endgame squads. (153) | en title 49자 · desc 105→153자 보강 |
| 30 | `/en/guides/silver-palace-reroll-tier-guide/` | Silver Palace Reroll Tier Guide (1.0) · NEXA (44) | Reroll is optional: 14-day login gives 5-star Cynthia II + Motive, beginner banner guarantees a 5-star in 50 pulls. Targets: Cinderella, Gratia, Tinsley, Rex. (158) | en title 44자 · desc clip(156)→158자 완결 |

## 5. GSC · 네이버 수동 색인 요청 리스트 (상위 30 · P1 → P2 순)

구글 서치 콘솔은 **URL 검사 → 색인 요청**(`https://goldmir-95.github.io` 속성), 네이버 서치어드바이저는 **웹페이지 수집 요청**에 같은 URL을 넣습니다. 요청은 위에서부터(1→30). 요청 후 "색인 생성 요청됨/수집 대기" 상태는 며칠 걸릴 수 있으니 **재요청 남발 금지**, 결과는 `색인 → 페이지` 에서 확인합니다.

| 요청 순 | 우선 | URL | GSC 색인 요청 | 네이버 수집 요청 | 비고 |
|---:|---|---|:---:|:---:|---|
| 1 | P1 | https://goldmir-95.github.io/lol/ | ☐ | ☐ | 허브(가중치 최상위) · 메타 보완 권장 |
| 2 | P1 | https://goldmir-95.github.io/tft/ | ☐ | ☐ | 허브(가중치 최상위) |
| 3 | P1 | https://goldmir-95.github.io/lol/aram-augment-tier/ | ☐ | ☐ | 도구 페이지 |
| 4 | P1 | https://goldmir-95.github.io/tft/item-combiner/ | ☐ | ☐ | 도구 페이지 |
| 5 | P1 | https://goldmir-95.github.io/silver-palace/ | ☐ | ☐ | 허브(가중치 최상위) · 메타 보완 권장 |
| 6 | P1 | https://goldmir-95.github.io/ko/guides/lol-aram-mayhem-augment-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 7 | P1 | https://goldmir-95.github.io/en/guides/lol-aram-mayhem-augment-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 8 | P1 | https://goldmir-95.github.io/zh-hant/guides/lol-aram-mayhem-augment-guide/ | ☐ | ☐ | 가이드 |
| 9 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-beginner-progression-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 10 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-boss-combat-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 11 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-boss-gate-guide/ | ☐ | ☐ | 가이드 |
| 12 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-combat-reactions-team-guide/ | ☐ | ☐ | 가이드 |
| 13 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-daily-vitality-farming-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 14 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-endgame-hotel-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 15 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-party-synergy-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 16 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-reroll-tier-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 17 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-thinking-experiment-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 18 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-weapons-implements-guide/ | ☐ | ☐ | 가이드 |
| 19 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-district-exploration-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 20 | P1 | https://goldmir-95.github.io/ko/guides/silver-palace-equipment-build-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 21 | P2 | https://goldmir-95.github.io/ko/guides/silver-palace-gacha-pity-system-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 22 | P2 | https://goldmir-95.github.io/ko/guides/silver-palace-reroll-banner-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 23 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-beginner-progression-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 24 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-boss-combat-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 25 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-boss-gate-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 26 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-combat-reactions-team-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 27 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-daily-vitality-farming-guide/ | ☐ | ☐ | 가이드 |
| 28 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-endgame-hotel-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 29 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-party-synergy-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |
| 30 | P2 | https://goldmir-95.github.io/en/guides/silver-palace-reroll-tier-guide/ | ☐ | ☐ | 가이드 · 메타 보완 권장 |

**요청 실행 체크리스트 (운영자용)**

- [ ] GSC 속성이 **도메인 속성(`goldmir-95.github.io`)** 인지 확인 — URL 속성(`https://goldmir-95.github.io/`)이면 `/sitemap.xml` 제출도 같은 속성에서.
- [ ] GSC: 위 1~30 URL 각각 URL 검사 → "색인 요청" (P1 20건 먼저, 다음 날 P2 10건 가능).
- [ ] 네이버 서치어드바이저: "웹페이지 수집 요청"에 같은 30 URL 등록(사이트맵 `sitemap.xml` 등록 상태 초록 확인).
- [ ] 제출 후 7일 뒤 `성능/색인`에서 노출·클릭·CTR 확인 → 상위 30 중 CTR 낮은 5건은 §4 제안 문구로 실험.
- [ ] vercel.app 호스트 sitemap(55 URL)은 이 목록에 넣지 않음 — canonical 호스트 결정 전까지 보류.

## 6. 코드/데이터 반영 제안 (이번 작업에서 미적용 — 허용 범위 밖)

| 대상 | 변경 제안 | 근거 |
|---|---|---|
| `data/guides/*.json` `title.ko`/`summary.ko` (국문 가이드 12편) | §4 제안 title·desc 반영 시 `build.py` `<title>` = `title[lang]` + ` · NEXA`, meta description = `summary[lang]` 160자 clip | 이번 감사에서 `data/guides/**` 는 수정 금지 범위 |
| `data/guides/silver-palace-reroll-*.json` 2편 | 제목·요약 역할 분리(#16 우선순위·목표 / #22 방법·천장·중단 기준) + 상호 링크 | 키워드 잠식(유사도 0.86) |
| `/silver-palace/` 템플릿(허브) | description에서 만료 쿠폰 `SILVERPALACE1214` 문구 제거, FAQ JSON-LD 만료일 문구 갱신 | SSOT `SILVERPALACE1214` = EXPIRED(2026-12-22 00:59) |
| `/lol/` 템플릿 title·desc | title 65→44자, desc 160 clip 해소 | §3 #1 |
| Next.js 배포(`nextjs-app/`) | `data/**` 정적 복사 + canonical 호스트 단일화 | 191-A: Vercel sitemap 55 URL(vercel.app) vs dist 155 URL(goldmir-95.github.io) |

## 7. 산출물

- `docs/193a-seo-ctr-pack.md` (이 문서)
- `tests/193a/seo_top30_snapshot.json` — 상위 30 현황·제안 스냅샷(테스트 대조용)
- `tests/193a/test_193a_deliverables.py` — 30 URL·길이 기준·표 완전성 검증

