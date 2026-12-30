# 219-A — ARC Raiders 스킬 트리 48노드 공식 한글명 감사

> 기준 `origin/source` `15f21335ee363c9f4ac659f994a94ef9c61141b3` · 확인 2026-12-30 01:25 KST
> 결론: **48노드·3계열 모두 공식 한국 홈페이지의 스킬 트리 페이지에서 공식 한글명을 확인**했다 — `ko: null` 유지 0건 · 추측/기계번역 0건.

## 1. 공식 근거

- **공식 출처**: 아크 레이더스 공식 한국 홈페이지 — 스킬 (`https://arcraiders.nexon.com/ko-KR/game/skill`, 2026-12-30 직접 열람)
  - 페이지가 불러오는 공식 뷰어 데이터(정적 청크 `https://sht-vod.dn.nexoncdn.co.kr/arcraiders/app-assets/CxVcL4ie.js`)의 `skills[]` 배열 57개 항목(48노드 + 2차 선택 노드 9개가 `[30P]`·`[40P]` 두 항목으로 중복)에 노드별 `annotation`(한국어명)과 `iconName`(영문 스킬 slug)이 들어 있다.
  - 계열 이름은 같은 공식 페이지의 트리 라벨: **단련(Conditioning) · 기동성(Mobility) · 생존(Survival)**.
- **교차 확인(공식 패치노트)**: 2.0 패치노트(`https://arcraiders.nexon.com/ko-KR/news/165/…`, 2026-10-08)의 "생존 본능"(Fight Or Flight), "고집 센 짐꾼"(Stubborn Mule — 공식 페이지 표기는 "고집 쎈 짐꾼"), "위기 극복"(Back On Your Feet), 알려진 문제의 "필드 수리"(Field Repair) · 2.6.0 패치노트(2026-11-17)의 "로드 워리어"(Road Warrior)·"넘고 넘고 뛰어넘고"(Vaults On Vaults On Vaults)와 일치.
- **대조 방식**: 위키 영문 노드명 ↔ 공식 `iconName` slug 1:1 매핑(48/48). 예) `used-to-the-weight` ↔ `ico_skill_con_used_to_the_weight.png` ↔ `거뜬한 무게`.

## 2. 데이터 변경 (`data/games/arc-raiders/skill-tree.json`)

- `trees[].ko` · `ko_status: "verified"` · `ko_source`: 공식 URL (3계열: 단련·기동성·생존)
- `trees[].nodes[]`: `ko` = 공식 `annotation` 그대로 · `ko_status: "verified"` · `ko_source`: 공식 URL (48노드)
- `counts.ko_verified: 48` · `ko_unverified: 0` · `ko_checked_at: "2026-12-30"`
- `source.sources`에 공식 한국 스킬 트리 페이지 추가 · `source.note` 갱신 · `unverified[]`에서 `trees[].nodes[].ko` 항목 제거(남은 2건: Mobility 빈칸 max_points 6개 · prereq)
- `contract.node_fields`·`tree_fields`에 `ko_source` 추가, `honesty` 문구 갱신
- 기존 `source_url`/`verified_at`(위키 Skills · 2026-12-29)은 영문 이름·설명의 출처로 유지하고, 한국어명 출처는 `ko_source`로 분리했다(맵 `ko_source` 관례와 동일).

## 3. 48노드 공식 한글명 대조표

| # | 계열 | 영문(위키) | 공식 한글명 (annotation) | 공식 아이콘 slug |
|---:|---|---|---|---|
| 1 | Conditioning | Used To The Weight | 거뜬한 무게 | con_used_to_the_weight |
| 2 | Conditioning | Three Deep Breaths | 심호흡 세 번 | con_three_deep_breaths |
| 3 | Conditioning | Stubborn Mule | 고집 쎈 짐꾼※ | con_stubborn_mule |
| 4 | Conditioning | Vigorous Vaulter | 혈기 왕성 뜀박질 | con_vigorous_vaulter |
| 5 | Conditioning | Vault 'N' Carry | 들고 뛰어오르기 | con_vault_n_carry |
| 6 | Conditioning | Mule's Gallop | 노새의 질주 | con_mules_gallop |
| 7 | Conditioning | Back On Your Feet | 위기 극복 | con_back_on_your_feet |
| 8 | Conditioning | Broad Shoulders | 태평양 어깨 | con_broad_shoulders |
| 9 | Conditioning | Downed But Determined | 꺾이지 않는 마음 | con_downed_but_determined |
| 10 | Conditioning | Loaded Arms | 무기 장착 완료 | con_loaded_arms |
| 11 | Conditioning | Crawl Before You Walk | 걷기 전에 기기 | con_crawl_before_you_walk |
| 12 | Conditioning | Speedy Mule | 날쌘 노새 | con_speedy_mule |
| 13 | Conditioning | Proficient Pryer | 개봉 전문가 | con_proficient_pryer |
| 14 | Conditioning | Security Breach | 보안 침해 | con_security_breach |
| 15 | Conditioning | Weapon Bash | 무기 강타 | con_weapon_bash |
| 16 | Conditioning | Bull Rush | 맹돌진 | con_bull_rush |
| 17 | Mobility | Youthful Lungs | 젊음의 폐 | mobi_youthful_lungs |
| 18 | Mobility | Sure-Footed Scrambler | 탄탄한 발놀림 | mobi_sure_footed_scarmbler |
| 19 | Mobility | Ready To Roll | 구를 준비 완료 | mobi_ready_to_roll |
| 20 | Mobility | Nimble Climber | 날렵한 등반가 | mobi_nimble_climber |
| 21 | Mobility | Fight Or Flight | 생존 본능 | mobi_fight_or_flight |
| 22 | Mobility | Vault Spring | 훌쩍 올라 폴짝 | mobi_vault_spring |
| 23 | Mobility | Vaults On Vaults On Vaults | 넘고 넘고 뛰어넘고 | mobi_vaults_on_vaults |
| 24 | Mobility | Effortless Roll | 힘들이지 않고 구르기 | mobi_effortless_roll |
| 25 | Mobility | Slip And Slide | 매끄러운 슬라이딩 | mobi_slip_and_slide |
| 26 | Mobility | Right Back At It | 벌떡 일어나기 | mobi_right_back_it |
| 27 | Mobility | Off The Wall | 미친 듯 벽 타기 | mobi_off_the_wall |
| 28 | Mobility | Marathon Runner | 마라톤 선수 | mobi_marathon_runner |
| 29 | Mobility | Swift Start | 빠른 출발 | mobi_swift_start |
| 30 | Mobility | Sprinting On Fumes | 남은 힘으로 전력 질주 | mobi_sprinting_on_fumes |
| 31 | Mobility | Wall Run | 벽 달리기 | mobi_wall_run |
| 32 | Mobility | In The Flow | 흐름 타기 | mobi_in_the_flow |
| 33 | Survival | In-round Crafting | 라운드 중 제작 | surv_in_round_crafting |
| 34 | Survival | Looter's Instincts | 노획 본능 | surv_looters_instincts |
| 35 | Survival | Silent Scavenger | 침묵의 청소부 | surv_silent_scavenger |
| 36 | Survival | Sturdy Ankles | 튼튼한 발목 | surv_sturdy_ankles |
| 37 | Survival | Agile Croucher | 날렵한 웅크리기 | surv_agile_croucher |
| 38 | Survival | Quick Roll | 빠른 구르기 | surv_quick_roll |
| 39 | Survival | Minesweeper | 지뢰 해체 | surv_minesweeper |
| 40 | Survival | Gentle Pressure | 부드러운 압박 | surv_gentle_pressure |
| 41 | Survival | A Little Extra | 쏠쏠한 부수입 | surv_a_little_extra |
| 42 | Survival | Traveling Tinkerer | 떠돌이 수리공 | surv_traveling_tinkerer |
| 43 | Survival | Looter's Luck | 노획자의 행운 | surv_looters_luck |
| 44 | Survival | Stylish Landing | 폼 나는 착지 | surv_stylish_landing |
| 45 | Survival | Turtle Crawl | 엉금 엉금 거북이 | surv_turtle_crawl |
| 46 | Survival | Road Warrior | 로드 워리어 | surv_road_warrior |
| 47 | Survival | Nomadic Crafting | 유랑민식 제작 | surv_nomadic_crafting |
| 48 | Survival | Field Repair | 필드 수리 | surv_field_repair |

※ 공식 페이지(annotation)는 **"고집 쎈 짐꾼"**, 2.0 공식 패치노트 문장은 "고집 센 짐꾼" — 둘 다 공식 표기이므로 데이터는 공식 스킬 페이지 표기("고집 쎈 짐꾼")를 그대로 따랐다. 다른 노드도 공식 페이지 표기를 그대로 옮겼다(예: "엉금 엉금 거북이"의 띄어쓰기도 원문 유지).

## 4. 검증

- `python3 -m pytest tests/217a tests/217b tests/219a -q` → 통과 (217a는 `ko_verified 48 · ko_unverified 0`·공식 URL·표본 8건 대조로 갱신).
- `site/extra/arc-raiders/index.html` 스킬 플래너는 `tree.ko || tree.name` · `n.ko || n.name` 을 이미 사용하므로(218-B), 데이터만 바꾸면 공식 한글명으로 표시되고 "공식 한글명 미확인" 배지가 사라진다(`site/**` 수정 0).
