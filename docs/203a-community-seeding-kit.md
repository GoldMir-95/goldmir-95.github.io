# 203-A — 커뮤니티 자연 유입용 실전 3줄 공략·답변 키트 10선 (+ 연말 쿠폰 전환 준비 · 0건 검색어 모니터링 한계)

> 203-A · 2026-12-29 10:55 KST · Pickle · **내부 운영 문서**(커뮤니티 답글 초안 — 사이트 화면에 노출하지 않는다)
> 기준 `origin/source` `1521db2c30ba4bc7499f8d7cded5d9c5705265ed` (PR #353·#354 머지 · 라이브 배포 기준)
> 짝 산출물: `tests/203a/test_203a_seeding_kit.py` · Draft PR
> 범위: `docs/203a-community-seeding-kit.md`(신규) · `tests/203a/**`(신규)만 수정. `site/**` · `data/codes/**` · `data/lol/**` · `data/games/**` · `nextjs-app/**` · `scripts/build.py` · `dist/**` · `.github/workflows/**` 무수정.
> 표기: **[실측]** 저장소 파일 또는 라이브 HTTP 응답에서 직접 확인한 값 · **[제안]** 운영 편의를 위한 이 문서의 기준(공식 기준 아님) · **[미확인]** 직접 확인하지 않았고 수치를 지어내지 않는 항목.

---

## 0. 30초 요약 — 10선 한 장

| ID | 게임 | 커뮤니티 질문(요지) | 답변 핵심 | 정규 URL 확인 |
|---|---|---|---|---|
| SP-1 | 실버 팰리스 | 초반에 뭐부터 해야 안 막혀? | 스토리로 기능 열기 → 14일 출석·단계 계획 8단계 → 활력 240은 경험치·오운스·주력 4인 재료 → 일일 100스텝 | 200 |
| SP-2 | 실버 팰리스 | 강당 금고 비밀번호 뭐야? | 콘스터블러리 금고 비번 **1209** · 기록관 메모의 '기록 보관소가 세워진 해' · 임무 52건은 허브 임무 검색 | 200 |
| SP-3 | 실버 팰리스 | 리세마라 해야 돼? 누구 노려? | 필수 아님(무료 5성·초보자 공연 50회 확정) · 그래도 하면 신데렐라(2027-01-04 11:59까지) 1순위 · 신시아 2세는 3일차 무료라 제외 | 200 |
| SP-4 | 실버 팰리스 | 쿠폰 뭐 있어? 어디에 입력해? | 공식 확인 코드 **0건** — 제보·미검증 5개 + 만료 확인 중 1개 · `SILVERPALACE1214`는 12-22 00:59 만료 · `/codes/?game=silver`에서 상태 확인·공식 선물 페이지로 교환 | 200 |
| LOL-1 | LoL 증바람 | 증강 3택 등급만 보고 골라? | 등급보다 챔피언 방향(포킹/지속딜) · 10초 증강 3택 비교기에 3개 입력 · 점수는 NEXA 추천(실경기 표본 아님) | 200 |
| LOL-2 | LoL 카운터 | 애쉬 카운터 뭐야? | 힘든 상대 말파이트·브랜드·럭스 / 수월한 상대 문도 박사·소나·제이스 · 24챔피언 풀 스킬 구성 기준 NEXA 추천 | 200 |
| LOL-3 | LoL 매치업 빌드 | 징크스 상대 따라 빌드 어떻게 바꿔? | 기본 치명타(윤 탈 야생화살→루난→무한의 대검) / 보석 건틀릿·가속 변형 + 탱커·회복·암살자 상황별 3코어 | 200 |
| TFT-1 | TFT 아이템→덱 | 곡궁·지팡이 있으면 무슨 덱 가? | 곡궁+지팡이=구인수의 격노검 → 케일 패스트 8·베인 패스트 8·모데카이저 패스트 8 · B.F.+눈물=쇼진의 창 → 잭스·아리 · 보유 재료 역검색 | 200 |
| TFT-2 | TFT 전환 | 덱 안 붙을 때 뭐로 갈아타? | 핵심 유닛 +3·구성원 +1·재활용 아이템 +1 점수로 전환 후보 3개 · 예: 케일 패스트 8 → 펜타킬 모데카이저 패스트 8(13점) | 200 |
| TFT-3 | TFT 배치 | 애쉬 리롤 덱 배치 어떻게 해? | 애쉬 3-0·룰루 3-1 / 애니 0-3 단독 탱커 / 요릭 1-0·자크 1-1 · 덱 상세 '최종 배치 4×7'(3칸은 NEXA 추정) | 200 |

- 10선 URL 전부 **2026-12-29 10:55 KST 라이브 `https://goldmir-95.github.io` 실측 HTTP 200 · 404 0건**(§5). URL은 전부 `https://goldmir-95.github.io/...` 정규 주소만 쓴다(Vercel 주소는 쓰지 않는다 — §6).
- 10선 질문은 저장소 데이터·가이드·라이브 FAQ에서 실제로 답이 있는 항목만 골랐다 [실측]. **실유저 0건 검색어 로그가 아직 자동 적재되지 않아(§8) 수요 실측 기반 선정은 아니다** [제안].

---

## 1. 사용 원칙 — 커뮤니티 답글에 붙일 때 [제안]

1. **질문에 먼저 답한다.** 아래 '3줄 요약'을 그대로 붙이고 정규 URL은 한 번만 붙인다. 홍보 문구·자극적 제목·반복 도배는 쓰지 않는다.
2. **추천과 실측을 구분한다.** LoL 점수·티어·카운터, TFT 배치 일부·증강은 **NEXA 추천(실경기 승률·표본 아님)** 이다. 실측인 척 쓰지 않는다.
3. **쿠폰은 SSOT 표기 그대로.** 실버 팰리스는 공식 확인(`official`) 코드가 **0건**이고 제보·미검증 코드만 있다. "공식 쿠폰"이라고 쓰지 않는다.
4. **404 경로를 쓰지 않는다.** `goldmir-95.github.io/silver-palace/missions/<slug>/` 와 `/ko/·/en/·/zh-hant/silver-palace/...` 는 404다(§6 실측). 실버 미션은 `#tab-search`(임무 검색 탭)로만 안내한다.
5. **커뮤니티 규정과 자진 광고 표기를 지킨다.** 가짜 계정·복수 계정·자동 대량 게시는 하지 않는다(디시·아카라이브·디스코드 각 규정 확인) [제안].
6. **숫자·날짜·코드가 바뀌면 이 문서를 다시 검증한다**(§9). 12-30 00:00 KST 쿠폰 전환(§7) 뒤에는 SP-4의 만료 표기를 다시 확인한다.

---

## 2. 실버 팰리스 4선 (SP-1 ~ SP-4)

### SP-1 · 실버 팰리스 — 초반에 뭐부터 해야 안 막혀?

- **커뮤니티 질문**: “실버 팰리스 초반 뭐부터 해야 돼요? 막혔어요.”
- **3줄 요약**:
  1. 초반 막힘은 대부분 캐릭터가 약해서가 아니라 아직 열리지 않은 기능(어젠다·단계 계획·도전 과제·도시 재산) 때문이니, 메인 스토리(메이저 케이스)를 막힐 때까지 먼저 민다.
  2. 매일 접속해 「추론의 14일」 출석을 채우면 3일차에 5성 신시아 2세·14일차에 전용 모티브가 무료로 오고, 단계 계획 8단계를 순서대로 깨면 단계마다 리액터 결정 100개·오운스 2만·명성이 들어온다.
  3. 활력 240은 캐릭터 경험치 → 오운스 → 주력 4인 돌파·메서드 재료 순으로 쓰고(하루 한 번은 비운다), 일일은 접속 20+활력 150 소모 60+궁극기 3회 20 = 100스텝만 넘기면 그날 보상이 끝난다.
- **정규 URL**: https://goldmir-95.github.io/ko/guides/silver-palace-beginner-progression-guide/
- **근거 [실측]**: `data/guides/silver-palace-beginner-progression-guide.json` (2026-12-15 확인 · 요약·표·FAQ 원문) · 라이브 응답 HTTP 200(55,551 B) · `<title>실버 팰리스 초반 육성 루트 · NEXA</title>`.

### SP-2 · 실버 팰리스 — 강당 금고 비밀번호 뭐야?

- **커뮤니티 질문**: “실버 팰리스 강당 금고(콘스터블러리 금고) 비번 뭐야? 못 열겠어요.”
- **3줄 요약**:
  1. 강당(리버 콘스터블러리·강변 치안국) 증거실 금고 비밀번호는 `1209`다.
  2. 증거실 금고 옆 기록관 메모를 읽으면 힌트가 나오고, 메모의 '기록 보관소가 세워진 해'가 `1209`를 가리킨다.
  3. 실버 팰리스 공개 임무 52건(자물쇠 10 · 전투 16 · 단서 13 · 육성 13)은 허브의 '임무 검색' 탭에서 이름·초성으로 찾을 수 있다.
- **정규 URL**: https://goldmir-95.github.io/silver-palace/#tab-search
- **근거 [실측]**: `data/game-data/silver-palace/missions.json` `rows[0]` — slug `constabulary-safe` · status `published` · `title` "강당 금고 비밀번호 — 1209" · `next_action` "증거실 금고 옆 기록관 메모를 읽고 1209를 입력합니다. 메모의 힌트는 '기록 보관소가 세워진 해'입니다." · 카테고리 52건 집계(자물쇠 10·전투 16·단서 13·육성 13) · 라이브 응답 HTTP 200(347,700 B) · 라이브 HTML에 `id="tab-search"`·`switchTab('search')`·`openTabFromLocation()`의 `search` 처리 존재.

### SP-3 · 실버 팰리스 — 리세마라 해야 돼? 누구 노려?

- **커뮤니티 질문**: “실버 팰리스 리세마라 해야 돼요? 누구 노려야 해요?”
- **3줄 요약**:
  1. 리세마라는 필수가 아니다 — 14일 추론 출석으로 5성 신시아 2세와 전용 모티브가 무료로 오고, 초보자 공연 「새로운 막의 시작」은 50회 안에 5성 한 명을 확정으로 준다.
  2. 그래도 다시 시작한다면 1순위는 한정 픽업 신데렐라(2027-01-04 11:59까지), 상시는 그라티아(생존)·틴슬리(제압)·렉스(공명 딜러)이고, 신시아 2세는 3일차 무료라 리세 목표에서 뺀다.
  3. 초보자 공연에서 5성이 먼저 나오면 50회를 더 채우지 말고 남은 시뮬레이션 탄환을 상시 공연으로 돌린다(천장: 한정 캐릭터 100회·한정 모티브 80회·상시 80회·초보자 50회).
- **정규 URL**: https://goldmir-95.github.io/ko/guides/silver-palace-reroll-tier-guide/
- **근거 [실측]**: `data/guides/silver-palace-reroll-tier-guide.json` (3분 요약 6줄·FAQ 원문 — 신데렐라 2027-01-04 11:59 · 그라티아/틴슬리/렉스 · 초보자 공연 50회 · 5성 조기 등장 시 상시로 이동) · `data/guides/silver-palace-gacha-pity-system-guide.json` FAQ(천장 100/80/80/50) · 라이브 응답 HTTP 200(67,550 B) · `<title>실버 팰리스 리세마라 우선순위 · NEXA</title>`.
- **주의 [실측]**: 이 가이드 본문에는 작성 당시(12-15) 기준 쿠폰 `SILVERPALACE1214`(12-22 00:59 만료) 문구가 남아 있다. 답글에 그 문구를 인용하지 말 것(현재 만료 — §7·SP-4).

### SP-4 · 실버 팰리스 — 쿠폰 뭐 있어? 어디에 입력해?

- **커뮤니티 질문**: “실버 팰리스 쿠폰 뭐 있어요? 어디에 입력해요?”
- **3줄 요약**:
  1. 실버 팰리스는 지금 공식 확인(`official`) 쿠폰이 0건이고, `JPOOH`(사용 성공 제보 1건)와 `SP1214`·`SP777`·`SP888`·`SILVERGIFT`(제보만·미검증), `SILVERPALACESPB`(만료 확인 중)만 활성 목록에 있다.
  2. 교환은 공식 선물 페이지(`silverpalace.elementagames.com/special/gift/`)에서 서버·캐릭터를 고른 뒤 코드를 넣거나(`?code=`로 입력칸 자동 채움), 코드 센터에서 상태를 보고 코드를 누르면 공식 교환으로 연결된다.
  3. `SILVERPALACE1214`는 2026-12-22 00:59 KST에 만료 처리됐으니 지금은 쓰지 말고, 미검증 코드는 서버·계정에 따라 실패할 수 있으니 상태 표기를 확인하고 시도한다.
- **정규 URL**: https://goldmir-95.github.io/codes/?game=silver
- **근거 [실측]**: `site/static/js/nexa-shared-data.js` `ACTIVE` 중 `g:"silver"` 6건 — `JPOOH`(reported·report success) · `SP1214`·`SP777`·`SP888`·`SILVERGIFT`(reported·verify 없음) · `SILVERPALACESPB`(reported·verify true). `official` 0건. `EXPIRED`의 `SILVERPALACE1214`(`s:"dead"`, `expireAt:"2026-12-22T00:59"`). 라이브 `/assets/js/nexa-shared-data.js` sha256이 저장소 SSOT와 동일(`c02c8470…`) · 라이브 `/codes/?game=silver` HTTP 200(190,801 B) · 라이브 HTML에 `GAME_PARAM_ALIAS`의 `silver`→`silver` 매핑과 `readGameParam`·`syncCodeUrl` 존재.

---

## 3. LoL 증바람 3선 (LOL-1 ~ LOL-3)

### LOL-1 · LoL 증바람 — 증강 3택, 등급만 보고 고르면 돼?

- **커뮤니티 질문**: “증바람 증강 3택 뭐 골라야 돼요? 등급 높은 거 고르면 돼요?”
- **3줄 요약**:
  1. 등급만 보지 말고 내 챔피언이 포킹형인지 지속딜형인지에 맞는 쪽을 고른다 — 게임에 뜬 증강 3개를 증바람 탭의 '10초 증강 3택 비교기'에 넣으면 추천 순위와 이유가 바로 나온다.
  2. 예를 들어 애쉬는 보석 건틀릿 96·양손잡이 96·지옥의 전도체 92 순으로 NEXA 추천 점수가 높고, 보석 건틀릿이면 W·R 치명타 포킹, 양손잡이면 Q 연사 빌드로 간다.
  3. 비교기 점수는 NEXA 추천 값(실경기 승률·표본 아님)이고, 증강 이름·등급·효과·픽률은 공개 증강 자료의 26.24 한국 서버 표기를 대조한 값이다(2026-12-26 확인).
- **정규 URL**: https://goldmir-95.github.io/lol/#tab-mayhem
- **근거 [실측]**: `site/extra/lol/index.html` 인라인 `#lol-data` — 애쉬 `augScores` 보석 건틀릿 96·양손잡이 96·지옥의 전도체 92, `mayhemTip` "보석 건틀릿이면 W·R 한 방, 양손잡이면 Q 연사 빌드로 갈아타세요", `builds.jewel.label` "보석 건틀릿 · 치명 W 포킹". 라이브 HTML FAQ("증강 3택에서 등급이 높은 걸 고르면 되나요?" · 비교기 점수는 실경기 승률이 아닌 NEXA 추천 값이라는 답변) 그대로 · 라이브 응답 HTTP 200(593,796 B) · 라이브 HTML에 `id="tab-mayhem"`·`id="view-mayhem"`·`setTab('mayhem')` 존재.

### LOL-2 · LoL 카운터 — 애쉬 카운터 뭐야?

- **커뮤니티 질문**: “애쉬 카운터 뭐예요? 애쉬로 누구 상대하기 힘들어요?”
- **3줄 요약**:
  1. 애쉬가 힘든 상대는 말파이트(궁극기 진입을 평타 사거리로 막기 어렵다)·브랜드(광역 도트에 뭉친 아군과 함께 녹기 쉽다)·럭스(빛의 속박에 걸리면 후속 광역 딜을 그대로 받는다)다.
  2. 애쉬가 수월한 상대는 문도 박사(둔화와 카이팅으로 접근을 계속 끊는다)·소나(사거리 우위로 힐이 닿기 전에 견제한다)·제이스(궁극기 선공으로 포킹 각을 끊는다)다.
  3. 카운터는 같은 24챔피언 풀 안에서 스킬 구성만 보고 매긴 NEXA 추천 판단(실경기 승률·표본 아님)이며, 허브의 애쉬 상세 '카운터' 탭에서 이유까지 볼 수 있다.
- **정규 URL**: https://goldmir-95.github.io/lol/#champ=ashe/sec-counter
- **근거 [실측]**: `site/extra/lol/index.html` 인라인 `#lol-data` — Ashe `counters.hard` = Malphite·Brand·Lux(사유 원문), `counters.easy` = DrMundo·Sona·Jayce(사유 원문), 상세 하단 고지 "같은 24챔피언 풀 안에서 스킬 구성만 보고 매긴 NEXA 추천 판단입니다(실경기 승률·표본 아님)". 라이브 HTML에 `parseChampHash`(`champ=` + `/sec-` 처리)·`id="m-sec-counter"`·`resolveChampId`의 `ashe` 별칭 존재 · 라이브 응답 HTTP 200(593,796 B).

### LOL-3 · LoL 매치업 빌드 — 징크스 상대 조합에 따라 빌드 어떻게 바꿔?

- **커뮤니티 질문**: “징크스 상대 조합에 따라 빌드 어떻게 바꿔요?”
- **3줄 요약**:
  1. 기본 빌드는 치명타로 윤 탈 야생화살 → 루난의 허리케인 → 무한의 대검, 보석 건틀릿 증강이면 기회 → 징수의 총 → 무한의 대검, 가속/지옥의 전도체면 정수 약탈자 → 나보리 명멸검 → 도미닉 경의 인사다.
  2. 상대에 따라 3코어를 바꾼다 — 탱커가 많으면 도미닉 경의 인사, 회복·흡혈이 많으면 필멸자의 운명, 암살자가 붙으면 수호 천사.
  3. 룬은 치명적 속도(정밀/영감), 스킬 순서는 Q→W→E(궁은 찍을 때마다), 시작 아이템은 도란의 검+체력 물약이고, 모든 수치는 패치 26.24 NEXA 추천(실경기 표본 아님)이다.
- **정규 URL**: https://goldmir-95.github.io/lol/#champ=jinx/build-base/sec-build
- **근거 [실측]**: `site/extra/lol/index.html` 인라인 `#lol-data` — Jinx `builds.base`(윤 탈 야생화살·루난의 허리케인·무한의 대검) · `builds.jewel`(기회·징수의 총·무한의 대검) · `builds.haste`(정수 약탈자·나보리 명멸검·도미닉 경의 인사) · `situational` 3종(상대 탱커가 많을 때→도미닉 경의 인사, 회복·흡혈이 많을 때→필멸자의 운명, 암살자가 붙을 때→수호 천사) · `runes` 치명적 속도/정밀/영감 · `skillOrder.order` Q·W·E · `startItems` 도란의 검·체력 물약. 라이브 HTML에 `id="m-sec-build"`·`c.builds[opts.build]`·`parseChampHash` build 처리 존재 · 라이브 응답 HTTP 200(593,796 B).

---

## 4. TFT 3선 (TFT-1 ~ TFT-3)

### TFT-1 · TFT 아이템 기반 덱 추천 — 곡궁·지팡이 있으면 무슨 덱 가?

- **커뮤니티 질문**: “곡궁·지팡이(또는 B.F.·눈물) 있는데 무슨 덱 가요?”
- **3줄 요약**:
  1. 곡궁+지팡이 = 구인수의 격노검은 케일 패스트 8(케일 1코어)·베인 패스트 8(베인 1코어)·펜타킬 모데카이저 패스트 8·일류 비트 드레이븐 리롤에서 쓰는 재료다.
  2. B.F.+눈물 = 쇼진의 창은 잭스 슬로우 롤·아리 패스트 8에서 두 덱 모두 2칸이 바로 맞춰진다.
  3. TFT 허브 '아이템' 탭의 '보유 재료 역검색'에 가진 재료를 넣으면 지금 만들 수 있는 완성템과, 그 템을 쓰는 19.2 메타 덱 11종 중 맞는 덱을 '몇 칸 가능' 순으로 보여준다.
- **정규 URL**: https://goldmir-95.github.io/tft/#tab-items&inv=bow1.rod1
- **근거 [실측]**: `site/extra/tft/index.html` 인라인 `#tft-data` — `components`에 `bow`(곡궁)·`rod`(쓸데없이 큰 지팡이), `items`에 구인수의 격노검(bow+rod)·쇼진의 창(bf+tear), `decks` 11종. `m1aDeckFit` 로직으로 `bow1.rod1` 입력 시 드레이븐·베인(9칸 중 1칸)·케일·모데카이저(11칸 중 1칸) 4덱이 1칸씩으로, `bf1.tear1` 입력 시 잭스·아리가 각 2/9칸으로 상위에 뜬다(저장소 데이터로 계산 실측). 라이브 HTML에 `m1aApplyParams`의 `params.inv`·`setSubTab('items','inv')`·`data-sub-key="inv"`·`id="tab-items"` 존재 · 라이브 응답 HTTP 200(355,704 B).

### TFT-2 · TFT 전환 — 덱 안 붙을 때 뭐로 갈아타?

- **커뮤니티 질문**: “덱이 안 붙어요. 뭐로 갈아타야 돼요?”
- **3줄 요약**:
  1. 지금 가고 있는 덱을 고르면 핵심 유닛·아이템을 가장 많이 재활용하는 덱 3개를 보여준다 — 점수는 겹치는 핵심 유닛 +3·그 외 구성원 +1·재활용 완성 아이템 +1, 동점이면 티어 → 평균 등수 순이다.
  2. 예를 들어 케일 패스트 8에서 전환하면 1순위가 펜타킬 모데카이저 패스트 8(13점) — 케일·요릭은 핵심 유닛 그대로, 로크·올라프가 겹치고 구인수의 격노검·피바라기·보석 건틀릿·공허의 지팡이·가고일 돌갑옷을 재활용한다.
  3. TFT 허브 '덱' 탭에서 '덱 추천 · 전환'을 누르고 '지금 덱에서 갈아타기'에서 지금 덱을 고르면 된다.
- **정규 URL**: https://goldmir-95.github.io/tft/#tab-decks
- **근거 [실측]**: `site/extra/tft/index.html` 인라인 `#tft-data`의 `decks`·`b072PivotRank` 로직 그대로 계산 — from `kayle` 1위 `morde` 13점(sharedCore 케일·요릭 2명=6 · 그 외 구성원 로크·올라프 2명=2 · 재활용 아이템 5종=5 · 겹치는 특성 펜타킬·락·신속타격대). 라이브 HTML에 `id="tab-decks"`·`m1aApplyHash`의 `'tab-decks':'decks'` 매핑·`id="b072-pivot"`·`data-sub-key="tools"` 존재 · 라이브 응답 HTTP 200(355,704 B).
- **한계 [실측]**: 라이브 TFT에는 서브탭 딥링크 핸들러(099-B)가 없어 `#tab-decks/tools` 로는 '덱 추천 · 전환' 서브탭이 열리지 않는다. 그래서 정규 URL은 `#tab-decks` 까지만 두고, 답글에 "덱 추천 · 전환을 누르고" 한 번의 클릭을 안내한다.

### TFT-3 · TFT 배치 — 애쉬 리롤 덱 배치 어떻게 해?

- **커뮤니티 질문**: “애쉬 리롤 덱 배치 어떻게 해요?”
- **3줄 요약**:
  1. 애쉬는 3-0 후방 코너, 룰루는 바로 옆 3-1에 붙여 적중 효과를 연계한다.
  2. 애니는 0-3 앞줄 중앙 단독 탱커, 요릭 1-0·자크 1-1은 2열 왼쪽에서 후방을 지킨다.
  3. 덱 상세의 '최종 배치 4×7'에서 칸까지 볼 수 있다 — 애쉬·룰루·애니·요릭·자크 5칸은 확인값이고 타릭·신드라·직스 3칸은 NEXA 추정이다.
- **정규 URL**: https://goldmir-95.github.io/tft/#deck-ashe
- **근거 [실측]**: `site/extra/tft/index.html` 인라인 `#tft-data` — ashe 덱 `boardTip` 원문 "애쉬 3-0, 룰루는 바로 옆 3-1에 붙입니다. 애니는 0-3 앞줄 중앙 단독 탱커, 요릭 1-0·자크 1-1은 2열 왼쪽에서 후방을 지킵니다." · units의 `posEstimated` 애쉬/룰루/애니/요릭/자크 false, 타릭/신드라/직스 true · `guideNote` "배치 중 추정 칸은 표기." 라이브 HTML에 `openDeck`·`deck-` 해시 라우트·`최종 배치 4×7` 마크업 존재 · 라이브 응답 HTTP 200(355,704 B).

---

## 5. 라이브 URL 실측 검증 (2026-12-29 10:55 KST)

- 방법: 저장소 밖 세션에서 `https://goldmir-95.github.io` 에 직접 GET(쿠키·JS 없음, `urllib` · User-Agent `NEXA-203A-live-check/1.0`) — 경로·쿼리로 응답 코드와 크기를 기록. 해시(`#…`)는 서버로 전송되지 않으므로, 해시 딥링크는 **같은 응답 HTML 안에 해당 id·스크립트 핸들러가 있는지**로 따로 확인했다 [실측].
- 라이브 기준: GitHub Pages 운영 배포 `1521db2c30ba4bc7499f8d7cded5d9c5705265ed`.

| ID | 정규 URL | HTTP | 크기(B) | 앵커·딥링크 확인(라이브 HTML) |
|---|---|---:|---:|---|
| SP-1 | https://goldmir-95.github.io/ko/guides/silver-palace-beginner-progression-guide/ | 200 | 55,551 | 문서 `<title>` 일치(실버 팰리스 초반 육성 루트) |
| SP-2 | https://goldmir-95.github.io/silver-palace/#tab-search | 200 | 347,700 | `id="tab-search"` · `switchTab('search')` · `openTabFromLocation()` |
| SP-3 | https://goldmir-95.github.io/ko/guides/silver-palace-reroll-tier-guide/ | 200 | 67,550 | 문서 `<title>` 일치(실버 팰리스 리세마라 우선순위) |
| SP-4 | https://goldmir-95.github.io/codes/?game=silver | 200 | 190,801 | `GAME_PARAM_ALIAS` silver · `readGameParam` · `syncCodeUrl` |
| LOL-1 | https://goldmir-95.github.io/lol/#tab-mayhem | 200 | 593,796 | `id="tab-mayhem"` · `id="view-mayhem"` · `setTab('mayhem')` |
| LOL-2 | https://goldmir-95.github.io/lol/#champ=ashe/sec-counter | 200 | 593,796 | `parseChampHash`(sec-) · `resolveChampId` ashe · `id="m-sec-counter"` |
| LOL-3 | https://goldmir-95.github.io/lol/#champ=jinx/build-base/sec-build | 200 | 593,796 | `parseChampHash`(build-base) · Jinx `builds.base` · `id="m-sec-build"` |
| TFT-1 | https://goldmir-95.github.io/tft/#tab-items&inv=bow1.rod1 | 200 | 355,704 | `params.inv` · `setSubTab('items','inv')` · comps `bow`·`rod` · `data-sub-key="inv"` |
| TFT-2 | https://goldmir-95.github.io/tft/#tab-decks | 200 | 355,704 | `id="tab-decks"` · `'tab-decks':'decks'` 매핑 · `id="b072-pivot"` |
| TFT-3 | https://goldmir-95.github.io/tft/#deck-ashe | 200 | 355,704 | `deck-` 라우트 · `openDeck` · deck id `ashe` · `최종 배치 4×7` |

- **합계: 10/10 HTTP 200 · 404 0건.** 크기는 이 문서의 실측값 그대로다. 응답 HTML이 바뀌면(재배포) 크기·해시가 달라질 수 있으므로 재검증은 §9 절차로 한다.
- **브라우저 실화면 확인(2026-12-29 11:05 KST · Chrome)**: 딥링크 4개를 실제 브라우저로 열어 목적 화면이 열리는 것을 확인했다 [실측] — `#tab-search` → '임무 검색' 탭 선택 + TOP5에 "강당 금고 비밀번호 — 1209" 표시 · `#champ=ashe/sec-counter` → 애쉬 상세 모달 + 카운터 섹션(말파이트·브랜드·럭스 / 문도 박사·소나·제이스) · `#tab-items&inv=bow1.rod1` → '아이템 조합 36종' 탭 + '보유 재료 역검색' + 곡궁 1·지팡이 1 + 구인수의 격노검 1종 · `#deck-ashe` → '전쟁기계 애쉬 리롤' 상세 모달 + '최종 배치 4×7'(타릭·신드라·직스 '배치 추정' 표기).
- 라이브 `nexa-shared-data.js` sha256 = `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` — 저장소 SSOT와 동일 [실측].

---

## 6. 쓰면 안 되는 URL·경로 (404 실측 · 2026-12-29 10:55 KST)

| 금지 경로(스킴 생략) | HTTP | 왜 |
|---|---:|---|
| `goldmir-95.github.io/silver-palace/missions/constabulary-safe/` | **404** | 라이브 실버 허브의 '3줄 복사' 버튼(`shareUrlFor`)이 아직 만드는 주소 — 개별 미션 정적 페이지가 없다 |
| `goldmir-95.github.io/ko/silver-palace/missions/constabulary-safe/` | **404** | `/ko/` 프리픽스 미션 경로도 없다(지시서 예시 경로) |
| `goldmir-95.github.io/ko/silver-palace/` | **404** | 실버 팰리스 허브는 `/silver-palace/` 하나만 있다 |
| `goldmir-95.github.io/en/silver-palace/` | **404** | 同上 (`/zh-hant/silver-palace/`도 같은 404 페이지) |
| `goldmir-95-github-io.vercel.app/silver-palace/` | **404** | Vercel은 실버 팰리스 허브를 서빙하지 않는다(308 → `/silver-palace` 404) |
| `goldmir-95-github-io.vercel.app/codes/?game=silver` | **404** | Vercel은 `/codes` 도 서빙하지 않는다(308 → 404) |

- **현재 라이브 상태 [실측]**: 실버 허브 HTML의 `shareUrlFor(slug)`가 `…/silver-palace/missions/<slug>/`를 반환한다(라이브 HTML 2884~2885행). 이 404 수리는 열린 PR **#355**(201-B)와 **#356**(202-B)에 있고 아직 `source`에 병합되지 않았다(둘 다 OPEN, 2026-12-29 10:55 KST). 병합 전에는 `#tab-search&mission=<slug>` 딥링크도 라이브에 없으므로 이 키트는 `#tab-search`만 쓴다.
- 미션 답글의 정규 URL은 항상 `https://goldmir-95.github.io/silver-palace/#tab-search` 하나로 통일한다. 미션 이름·번호(예: 1209)는 본문에 적어 주고, 개별 페이지 링크를 만들지 않는다.
- 라이브 `shareUrlFor`가 404를 만든다는 사실만 확인한 것이며, PR #355·#356의 병합 여부·배포 시점은 이 문서 범위 밖이다.

---

## 7. 연말 쿠폰 만료 전환 체크리스트 (읽기 전용 점검 — 2026-12-29)

> **오늘(2026-12-29)은 수정 금지.** 203-A는 `site/static/js/nexa-shared-data.js` 와 `data/codes/**` 를 **읽기만** 했다. 아래 전환은 12-30 00:00 KST 이후 `site/**` 권한이 있는 별도 트랙이 실행한다. [실측·2026-12-29 10:55 KST]

### 7-1. 현재 상태 [실측]

- SSOT `site/static/js/nexa-shared-data.js` · `VERIFIED_AT 2026-12-21 16:00 KST` · sha256 `c02c8470…` (라이브 `/assets/js/nexa-shared-data.js`와 동일 · 무변경)
- `python3 scripts/coupon_audit.py --as-of "2026-12-29 10:55" --strict` → **errors 0 · warnings 29 · info 1** · 활성 **40** / 만료 **37** · active_by_state = official_active 15 · user_reported_success 1 · unverified 18 · verifying_expiry 6.
- `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict` → **errors 1 (R3 genshin:PJ2KEBRAYSRM)** — 12-30 전환 전이라 정상(아직 유효).

| 코드 | 게임 | SSOT 상태 | 만료 표기 | 2026-12-29 10:55 KST 판정 | 전환 시점 |
|---|---|---|---|---|---|
| `PJ2KEBRAYSRM` | 원신 | `official` (원석 60 · 모험가의 경험 5) | `2026-12-29` (시각 미공지) | `official_active` · D-0 · "오늘 만료 예정 · 시각 미공지" | **2026-12-30 00:00 KST 이후** → `EXPIRED` |
| `10M1NTRNR` | 포켓몬 챔피언스 | `reported` (미검증 · 퀵 쿠폰 100장) | `2026-12-31` (시각 미공지) | `unverified` · D-2 · "2026-12-31 만료 예정 · 시각 미공지" | **2027-01-01 00:00 KST 이후** → `EXPIRED` |

- 저장소 규칙: 날짜만 있는 코드는 그날 **23:59:59 KST**까지 활성(`scripts/coupon_pages.py`) → 12-29 낮에 미리 내리지 않는다.
- `PJ2KEBRAYSRM` 전환 패치(196-A)는 준비돼 있다 [실측]: `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` (sha256 `1d1f6e96fe8e5ad0abc72b2fc956c410e53449bc15ba81ffd79c040dd3be78cb`) · `git apply --check` 통과 · 적용 후 SSOT 예상 sha256 `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` · 12-30 00:00 시뮬레이션 **활성 39 / 만료 38 · error 0**.
- `10M1NTRNR` 전환 diff는 **아직 없다**(`data/codes/`에 `PJ2K` diff 1개뿐). 12-31에 같은 방식으로 준비 필요.

### 7-2. 체크리스트 — 2026-12-30 00:00 KST 이후 (`PJ2KEBRAYSRM` → `EXPIRED`)

- [ ] `sha256sum site/static/js/nexa-shared-data.js` → `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` 인지 확인 (다르면 강제 적용 금지 — `data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.md` §4 수동 절차)
- [ ] `git apply data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff` (변경 2줄: `ACTIVE`에서 `PJ2KEBRAYSRM` 삭제 + `EXPIRED` 맨 위 `s:"dead"` 추가, `expireDate`/`ends:"2026-12-29"` 유지)
- [ ] `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict` → **error 0 · 활성 39 / 만료 38** 확인
- [ ] `python3 scripts/build.py --clean` → `python3 scripts/check_build.py` (0/0) → `python3 tests/run_js_tests.py` → `python3 -m pytest tests/196a/ tests/201a/ -q`
- [ ] `site/**` 담당 트랙이 `source` 병합·운영 배포 (203-A 범위 밖 · 승인 없이 병합·배포 금지)
- [ ] 배포 후 라이브 `/codes/` 에서 `PJ2KEBRAYSRM` 이 만료 목록으로 이동했는지, `/assets/js/nexa-shared-data.js` sha256 이 `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` 인지 확인
- [ ] 롤백: `git checkout -- site/static/js/nexa-shared-data.js` 또는 `git apply -R data/codes/patch-196a-expire-pj2kebraysrm-2026-12-30.diff`
- [ ] 캘린더 `g-code2`(`site/extra/calendar/index.html`) 문구는 캘린더 담당 트랙이 별도로 정리(196-A diff 범위 밖) — 이 체크리스트에서 수정하지 않는다

### 7-3. 체크리스트 — 2027-01-01 00:00 KST 이후 (`10M1NTRNR` → `EXPIRED`)

- [ ] 12-31 중에 같은 방법으로 `10M1NTRNR` 1클릭 전환 diff를 준비한다(임시 사본 `--data` + `--as-of "2027-01-01 00:00" --strict` 시뮬레이션 **error 0** 확인). 전환 전 2027-01-01 00:00 감사는 `R3 pokemon:10M1NTRNR` error 1로 예상(위 12-29 체크리스트 표와 동일)
- [ ] `s: "dead"` · `expireDate`/`ends: "2026-12-31"` 유지 · `reported`(미검증) 표기는 그대로 → `official` 로 올리지 않는다
- [ ] 2027-01-01 00:00 KST 이후 `git apply` → `python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --strict` → **error 0** 확인
- [ ] 빌드·검증·배포는 `site/**` 담당 트랙 · 캘린더 `k-code` 문구는 캘린더 담당 트랙 별도
- [ ] 롤백: `git apply -R <10M1NTRNR diff>` 또는 `git checkout -- site/static/js/nexa-shared-data.js`
- [ ] 다음 만료(참고): 2027-01-17 00:00 KST 이후 `TSARITSASCALLTOARMS`(원신·official·`2027-01-16T00:59`) · 2027-02-13 00:00 KST 이후 `YSUQJBOHAYII`(원신·reported·`2027-02-12`) → `EXPIRED` 이동. `VERIFIED_AT 2026-12-21 16:00 KST` 는 `STALE_DAYS=7` 관례상 다음 쿠폰 갱신 때 실제 재확인 시각으로 갱신.

---

## 8. 실유저 0건 검색어 모니터링 점검 — 자동 적재 0건 한계

### 8-1. 있는 것 (파이프라인) [실측]

- 수집 API(서버): `nextjs-app/src/app/api/events/search/route.ts` — `POST /api/events/search` (검색어 81자 절단 전 PII 검사 · 결과 0건이고 안전한 검색어일 때만 `zero_result_query` 저장 · 서비스 키 없으면 5xx 없이 `stored:false` 폴백). `nextjs-app/src/app/api/events/pageview/route.ts` — `POST /api/events/pageview`.
- 저장: Supabase `public.search_events` (`query_norm`, `results`, `lang`, `is_test`, `game_slug`(006)) · `public.page_views`. 202-A 실측(2026-12-29 10:42 KST): 라이브 API **직접 POST** 로 `page_views` 0→2행 · `search_events` 0→3행(`is_test=false`) 적재 확인 [실측 인용]. 즉 파이프라인은 살아 있다.
- 운영 쿼리·큐레이션: `supabase/analytics_reports_5.sql` ⑤ "결과 0건 검색어 TOP 20" · `docs/194a-day1-7-traffic-playbook.md` SQL ② · `scripts/run_zero_result_curation_pipeline.py` → `zero_result_curator.py` · `curate_zero_results_v2.py` · `audit_zero_query_coverage.py` (전부 draft 전용·읽기 전용).

### 8-2. 없는 것 (한계) — 실유저 검색어가 자동으로 쌓이지 않는다 [실측]

- `site/**` · `dist/**` 전체에서 `/api/events` 호출 **0건**(grep 0 hit). `nextjs-app/src` 안에서도 이벤트 라우트 디렉터리(`app/api/events/**`) 밖에서 `/api/events`·`events/search`·`events/pageview` 호출 **0건**. 즉 **라이브 프런트엔드에 자동 호출 배선이 0건**이라, 실유저가 사이트에서 검색해도 `search_events` 가 자동 적재되지 않는다.
- `GET /api/search/unified` 는 검색어를 저장하지 않는다(175-A 설계 — 검색 이벤트 쓰기 없음). 그래서 통합검색을 아무리 호출해도 0건 검색어는 쌓이지 않는다.
- 결과: **실유저가 남긴 0건 검색어 로그는 현재 자동 적재 0건**이며, "0건 검색어 모니터링"은 지금 `PENDING_DATA`(데이터 없음) 상태다. 수치를 지어내지 않는다.
- 그래서 이 문서의 10선 질문은 실유저 0건 검색어 실측이 아니라 **저장소 데이터·가이드 FAQ·라이브 FAQ에서 답이 있는 질문**을 고른 것이다 [제안]. 실유저 수요와 다를 수 있다.

### 8-3. 모니터링을 닫으려면 (다음 트랙 — 이번 203-A 범위 밖)

- [ ] `nextjs-app` 프런트(검색 모달·페이지뷰)에서 `POST /api/events/search`·`POST /api/events/pageview` 호출 배선(동의·PII 가드 준수, 응답 실패가 검색 UI를 막지 않게). 정적 `site/**` 검색과 Next API 의 origin 차이도 함께 결정.
- [ ] 배선·배포 후 Supabase `search_events` `is_test=false` 행 > 0 확인 → `analytics_reports_5.sql` ⑤ 실행 → 결과 CSV/JSON 을 `run_zero_result_curation_pipeline.py` 에 넣어 draft 큐 생성.
- [ ] 그때까지의 점검 절차: ① Supabase `search_events` 최근 7일 행 수 확인(0행이면 "자동 적재 미가동 — 정상"으로 기록) ② 0행이 아니면 SQL ⑤ / 194-A SQL ② 로 0건 검색어 TOP 10 확인 ③ 상위 1~3개를 이 키트의 후속 10선 후보로 등록.
- [ ] **하지 않는 것**: 검색 API 를 직접 POST 해서 적재 건수를 "실유저 모니터링"으로 보고하지 않는다(202-A의 수동 적재는 파이프라인 검증용이지 실유저 로그가 아니다).

---

## 9. 재검증·갱신 방법 [제안]

```bash
# 1) 10선 정규 URL 10개 GET 상태·크기 (해시는 서버로 안 가므로 경로+쿼리만)
python3 - <<'PY'
import urllib.request
urls = [
 "https://goldmir-95.github.io/ko/guides/silver-palace-beginner-progression-guide/",
 "https://goldmir-95.github.io/silver-palace/",
 "https://goldmir-95.github.io/ko/guides/silver-palace-reroll-tier-guide/",
 "https://goldmir-95.github.io/codes/?game=silver",
 "https://goldmir-95.github.io/lol/",
 "https://goldmir-95.github.io/tft/",
]
for u in urls:
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"NEXA-203A-live-check/1.0"}), timeout=30) as r:
        print(r.status, len(r.read()), u)
PY

# 2) 쿠폰 SSOT·감사 (읽기 전용)
sha256sum site/static/js/nexa-shared-data.js
python3 scripts/coupon_audit.py --as-of "$(TZ=Asia/Seoul date '+%Y-%m-%d %H:%M')" --strict

# 3) 테스트
python3 -m pytest tests/203a/ -v
```

- 갱신 시점: ① `site/**` 배포가 바뀌어 허브 HTML·가이드·`nexa-shared-data.js` 해시가 달라질 때 ② 12-30 00:00 KST `PJ2KEBRAYSRM` 전환 배포 직후(SP-4 만료 표기 확인) ③ 2027-01-01 00:00 KST `10M1NTRNR` 전환 직후 ④ PR #355·#356 병합으로 실버 미션 딥링크(`#tab-search&mission=<slug>`)가 라이브에 생기면 SP-2 URL 갱신 ⑤ `/api/events/*` 프런트 배선 후 0건 검색어로 10선 재선정.
- `docs/203a-community-seeding-kit.md` 는 내부 운영 문서다. 사이트 화면·메타·공개 페이지에 이 문서의 내부 문구나 0건 검색어 로그를 노출하지 않는다.
