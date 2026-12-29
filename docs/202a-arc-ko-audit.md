# 202-A — ARC Raiders 인게임 공식 한글명 전수 검수

- 기준 커밋: `origin/source` `1521db2c30ba4bc7499f8d7cded5d9c5705265ed` (PR #354 머지본)
- 검수일: 2026-12-29 KST
- 범위: 무기 26종(PR #354 반영분 = 기준선) · 방패 3종 · 증강 10종 · 파츠 10종 · 맵 7종 · ARC 적 26종 — **총 82개 항목**
- 원칙: 공식/인게임 표기가 확인된 항목만 반영하고, 미확인은 원문 유지 + `unverified` 메모. 임의 의역·추측 0건.

## 1. 저장소 안의 ARC Raiders 데이터 위치 (202-A 실측)

| 위치 | 내용 | 202-A 수정 |
|---|---|---|
| `data/games/arc-raiders/loadout-compare-v2.json` | 무기 26 · 로드아웃 6 · 맵 7 · catalogs(augments 10 · shields 3 · quick_use 10 · ammo 6) | ✅ 한글명 필드 반영 |
| `site/extra/arc-raiders/index.html` `#arc-data` | 무기 26(PR #354 `ko` 26종) · ARC 26 · 맵 7(한글 `ko`) + 인라인 JS `AUGS`·`SHIELDS`·`QUICK` | ❌ 무수정(`site/**` 금지) |
| `site/static/js/arc-hub-images.js` | 파츠 10 · 방패 3 · ARC 26 · 맵 7 이미지 키 | ❌ 무수정(`site/**` 금지) |
| `site/static/js/arc-weapon-icons.js` | 무기 26 아이콘 | ❌ 무수정(`site/**` 금지) |
| `data/schemas/arc-raiders-v2.schema.json` | 허브 `#arc-data` v2 스키마(초안) | ❌ 무수정 |

> **경로 주의(지시서 피드백)**: 202차 지시서는 `data/game-data/arc-raiders/**`(또는 `data/arc-raiders/**`)를 가리켰지만, 실제 ARC Raiders 데이터는 **`data/games/arc-raiders/loadout-compare-v2.json`**(복수형 `games`)과 **`site/extra/arc-raiders/index.html` 인라인**에 있다. `data/game-data/` 아래에는 `silver-palace/`만 있고 ARC Raiders 파일은 없다. 이번엔 실제 존재하는 `data/games/arc-raiders/`를 데이터 반영 대상으로 삼았다.

## 2. 검수 결과 요약

| 분류 | 전체 | 확정(공식 일치) | 정정 필요(허브/데이터 불일치) | 원문 유지 `unverified` |
|---|---:|---:|---:|---:|
| 무기 (PR #354 기준선) | 26 | **26** | 0 | 0 |
| 방패 | 3 | **3** | 0 | 0 |
| 증강 | 10 | **10** | 0 | 0 |
| 파츠 | 10 | **10** | 0 | 0 |
| 맵 | 7 | 2 | **5** (허브 인라인 `ko` 오표기) | 0 |
| ARC 적 | 26 | **26** | 0 | 0 |
| **합계** | **82** | **77** | **5** | **0** |

- 무기 26종은 PR #354의 `ko` 값 26/26이 위키·인벤·OP.GG·공식 패치 노트 표기와 일치했다(정정 0).
- 방패·증강·파츠·ARC 적은 데이터 파일과 허브에 한글명 자체가 없어 **신규로 공식 한글명을 확인해 `data/games/arc-raiders/loadout-compare-v2.json`에 기록**했다.
- 맵은 허브 인라인에 임의 번역어 5건이 있어 정정 대상으로 분류했고, 허브(`site/**`)는 수정 금지라 데이터 파일에 `ko_official`·`ko_status: "conflict_hub_legacy"`로만 기록했다. 허브 표기 반영은 `site/**` 권한이 있는 트랙에서 해야 한다.
- 검수 범위 밖: `catalogs.quick_use` 10종(밴디지·실드 리차저 등)은 202-A 범위(방패·증강·파츠·맵·ARC 적) 밖이라 손대지 않았다. 공식 표기(예: 공식 패치 노트의 "붕대", "제세동기")와 번역어가 섞여 있어 별도 검수가 필요하다.

## 3. 근거 출처

| # | 출처 | URL | 확인 내용 |
|---|---|---|---|
| S1 | NEXON 공식 아크 레이더스 — 게임 > ARC (2026-12-29 조회) | https://arcraiders.nexon.com/ko-KR/game/arc | 맵 공식명 7종(이벤트 타이머: 댐 전장·우주기지·블루 게이트·파묻힌 도시·스텔라 몬티스·갈라진 물결·펜돌라 고개), ARC "팝" |
| S2 | NEXON 공식 뉴스 「ARC Raiders에 관한 모든 정보」(2025-11-09) | https://arcraiders.nexon.com/ko-KR/news/26/arc-raiders%EC%97%90-%EA%B4%80%ED%95%9C-%EB%AA%A8%EB%93%A0-%EC%A0%95%EB%B3%B4 | 와스프·호넷·로켓티어·스니치·틱·리퍼(Leaper)·봄바디어·스포터·팝·파이어볼·바스티온·퀸 |
| S3 | NEXON 공식 패치 노트 2.0 「얼어붙은 산길」(2026-10-08) | https://arcraiders.nexon.com/ko-KR/news/165/%EC%96%BC%EC%96%B4%EB%B6%99%EC%9D%80-%EC%82%B0%EA%B8%B8-2-0-%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8 | 신규 맵 펜돌라 고개, 신규 적 불리·스컬커·히드라, 무기 밴텀·스틸레토 |
| S4 | NEXON 공식 패치 노트 2.9.0 (2026-12-08) | https://arcraiders.nexon.com/ko-KR/news/194/%EB%9D%BC%EC%9D%B4%EB%B8%8C-%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8-2-9-0 | 리클레이머·아크 프리깃·슈레더·서베이어·틱·터빈·베이퍼라이저·퀸·마트리아크·코멧·파이어플라이·히드라, 펜돌라 고개·갈라진 물결·스텔라 몬티스 |
| S5 | NEXON 공식 패치 노트 1.17.0 (2026-02-24) | https://arcraiders.nexon.com/ko-KR/news/74/shrouded-sky-1-17-0-%EC%97%85%EB%8D%B0%EC%9D%B4%ED%8A%B8 | 서베이어·파이어볼·호넷·와스프·로켓티어·센티넬·포탑·슈레더 |
| S6 | NEXON 공식 FAQ (무기·가젯 / 쉴드·증강물) | https://arcraiders.nexon.com/ko-KR/faq/item/weapons-and-gadgets · https://arcraiders.nexon.com/ko-KR/faq/item/shields-and-augments | 래틀러·불카노·이퀄라이저, "중량 실드", "쉴드와 증강물" |
| S7 | 나무위키 「아크 레이더스/무기」(2026-12-14 판) | https://namu.wiki/w/%EC%95%84%ED%81%AC%20%EB%A0%88%EC%9D%B4%EB%8D%94%EC%8A%A4/%EB%AC%B4%EA%B8%B0 | 무기 26종 한글명, 파츠(총구 제동기 II·소음기 II·확장형 총열 II·산탄총 초크 II·앵글 그립 I·패드/경량 개머리판) |
| S8 | 나무위키 「아크 레이더스/장비」(2026-12-20 판) | https://namu.wiki/w/%EC%95%84%ED%81%AC%20%EB%A0%88%EC%9D%B4%EB%8D%94%EC%8A%A4/%EC%9E%A5%EB%B9%84 | 증강 10종(노획/전투/전술 마크 · 무료 로드아웃 증강물), 방패 3종(경량/준중량/중량 실드) |
| S9 | 나무위키 「아크 레이더스/아크」(2026-12-28 판) | https://namu.wiki/w/%EC%95%84%ED%81%AC%20%EB%A0%88%EC%9D%B4%EB%8D%94%EC%8A%A4/%EC%95%84%ED%81%AC | ARC 26종 한글명(포탑·센티넬·슈레더·코멧·서베이어·베이퍼라이저·파이어플라이·터빈·마트리아크·프리깃·리퍼 등) |
| S10 | OP.GG 아크 레이더스 (아이템·상인) | https://op.gg/ko/arc-raiders/traders · https://op.gg/ko/arc-raiders/items/muzzle_brake_ii · https://op.gg/ko/arc-raiders/items/extended_barrel_ii | 총구 제동기 II·확장형 총열 II·확장형 경량 탄창 II, 경량/준중량/중량 실드, 전투 마크 2 |
| S11 | Raider Tools 작업장 총기 제작대 (ko-KR) | https://raider-tools.app/ko-KR/workshop/gunsmith/ | 확장형 경량/준중량/산탄총 탄창 I~III, 총구 보정기·제동기·확장형 총열·산탄총 초크·안정형/경량/패드 개머리판·앵글 그립 |
| S12 | 인벤 웹진 「아크 레이더스 총기 정보」(2025-10-30) | https://www.inven.co.kr/webzine/news/?news=310601 | 무기 20종 한글명(래틀러·케틀·페로·스티처 등) |

## 4. 무기 26종 — 기준선(PR #354 `ko`) 대조

허브 `#arc-data.weapons[].ko`(= `loadout-compare-v2.json` `weapons[].ko`로 이관)와 S6·S7·S12 대조. **26/26 일치, 정정 0.**

| # | English | 공식 한글 | 판정 |
|---:|---|---|---|
| 1 | Kettle | 케틀 | 일치 |
| 2 | Rattler | 래틀러 | 일치 |
| 3 | Arpeggio | 아르페지오 | 일치 |
| 4 | Tempest | 템페스트 | 일치 |
| 5 | Bettina | 베티나 | 일치 |
| 6 | Ferro | 페로 | 일치 |
| 7 | Stiletto | 스틸레토 | 일치 |
| 8 | Renegade | 레니게이드 | 일치 |
| 9 | Aphelion | 아펠리온 | 일치 |
| 10 | Stitcher | 스티처 | 일치 |
| 11 | Canto | 칸토 | 일치 |
| 12 | Bobcat | 밥캣 | 일치 |
| 13 | Il Toro | 일 토로 | 일치 |
| 14 | Vulcano | 불카노 | 일치 |
| 15 | Dolabra | 돌라브라 | 일치 |
| 16 | Hairpin | 헤어핀 | 일치 |
| 17 | Burletta | 부를레타 | 일치 |
| 18 | Venator | 베나토르 | 일치 |
| 19 | Bantam | 밴텀 | 일치 |
| 20 | Anvil | 앤빌 | 일치 |
| 21 | Torrente | 토렌테 | 일치 |
| 22 | Osprey | 오스프레이 | 일치 |
| 23 | Jupiter | 주피터 | 일치 |
| 24 | Rascal | 라스칼 | 일치 |
| 25 | Hullcracker | 헐크래커 | 일치 |
| 26 | Equalizer | 이퀄라이저 | 일치 |

## 5. 방패 3종 — 확정 (신규 기록)

근거: S8(나무위키 장비), S10(OP.GG 상인: 경량/준중량/중량 실드), S6(공식 FAQ "중량 실드").

| id | English | 공식 한글 | 상태 |
|---|---|---|---|
| light | Light Shield | 경량 실드 | verified |
| medium | Medium Shield | 준중량 실드 | verified |
| heavy | Heavy Shield | 중량 실드 | verified |

> 참고: 나무위키 본문의 "준중량 실드"가 인게임 한국어 표기이며, 영문 Medium은 "중형"이 아니라 "준중량"으로 번역된다(S10·S11의 "확장형 준중량 탄창"과 같은 번역 규칙). 허브 `SHIELDS`·`AUGS`는 영문만 표시 중이다.

## 6. 증강 10종 — 확정 (신규 기록)

근거: S8(나무위키 장비 — 각 항목 제목이 인게임 한글명), S10(OP.GG 상인: 전투 마크 2).

| id | English (허브/데이터) | 공식 한글 | 상태 |
|---|---|---|---|
| loot1 | Looting Mk.1 | 노획 마크 1 | verified |
| loot2 | Looting Mk.2 | 노획 마크 2 | verified |
| loot3s | Looting Mk.3 (Survivor) | 노획 마크 3(생존형) | verified |
| loot3k | Looting Mk.3 (Safekeeper) | 노획 마크 3(보관형) | verified |
| combat1 | Combat Mk.1 | 전투 마크 1 | verified |
| combat2 | Combat Mk.2 | 전투 마크 2 | verified |
| combat3 | Combat Mk.3 (Aggressive) | 전투 마크 3(공격형) | verified |
| tac2 | Tactical Mk.2 | 전술 마크 2 | verified |
| tac3 | Tactical Mk.3 (Defensive) | 전술 마크 3(방어형) | verified |
| free | Free Loadout Augment | 무료 로드아웃 증강물 | verified |

> 허브 `AUGS` 배열(10종)과 데이터 `catalogs.augments`(10종)는 id·영문명이 1:1이다. 나무위키에는 Tactical Mk.1·Tactical Mk.3(치유형) 등 허브에 없는 증강도 있으나, 이번 검수는 현 NEXA 데이터 10종 범위다.

## 7. 파츠 10종 — 확정 (신규 기록)

근거: S7(나무위키 무기 모드), S10(OP.GG 아이템), S11(Raider Tools 총기 제작대). 데이터의 파츠 키는 `site/static/js/arc-hub-images.js#ARC_HUB_IMAGES.parts` 10키와 1:1.

| id (이미지 키) | English | 공식 한글 | 상태 |
|---|---|---|---|
| extended_barrel_ii | Extended Barrel II | 확장형 총열 II | verified |
| muzzle_brake_ii | Muzzle Brake II | 총구 제동기 II | verified |
| shotgun_choke_ii | Shotgun Choke II | 산탄총 초크 II | verified |
| angled_grip_i | Angled Grip I | 앵글 그립 I | verified |
| extended_light_mag_ii | Extended Light Magazine II | 확장형 경량 탄창 II | verified |
| extended_medium_mag_ii | Extended Medium Magazine II | 확장형 준중량 탄창 II | verified |
| extended_shotgun_mag_ii | Extended Shotgun Magazine II | 확장형 산탄총 탄창 II | verified |
| padded_stock | Padded Stock | 패드 개머리판 | verified |
| silencer_ii | Silencer II | 소음기 II | verified |
| lightweight_stock | Lightweight Stock | 경량 개머리판 | verified |

## 8. 맵 7종 — 공식명 대조 (5건 정정 필요)

근거: S1(NEXON 공식 게임>ARC 이벤트 타이머 — 7개 맵 공식 한글명 전부 노출), S3·S4 패치 노트(펜돌라 고개·갈라진 물결·스텔라 몬티스).

| id | English | 허브 인라인 `ko` (현재) | 공식 한글 | 판정 |
|---|---|---|---|---|
| dam-battlegrounds | Dam Battlegrounds | 댐 전장 | 댐 전장 | 일치 |
| buried-city | Buried City | 묻힌 도시 | **파묻힌 도시** | 불일치 |
| spaceport | Spaceport | 스페이스포트 | **우주기지** | 불일치 |
| the-blue-gate | The Blue Gate | 푸른 관문 | **블루 게이트** | 불일치 |
| riven-tides | Riven Tides | 리븐 타이즈 | **갈라진 물결** | 불일치 |
| stella-montis | Stella Montis | 스텔라 몬티스 | 스텔라 몬티스 | 일치 |
| pendola-pass | Pendola Pass | 펜돌라 패스 | **펜돌라 고개** | 불일치 |

- 공식 사이트 이벤트 표기 예: "수확의 계절 파묻힌 도시", "야간 습격 스텔라 몬티스", "한파 우주기지", "아크 프리깃 블루 게이트", "채취기 댐 전장", "설맹 펜돌라 고개", "갈라진 물결". 즉 맵 이름 자체가 공식 번역어로 정해져 있다.
- 데이터 파일의 기존 `maps[].ko`는 **허브 값과의 동일성 테스트(`tests/149a_meta` `m["ko"] == h["ko"]`)가 걸려 있어 그대로 두고**, `ko_official`·`ko_status: "conflict_hub_legacy"`·`ko_source`를 추가했다. 허브(`site/extra/arc-raiders/index.html`)의 `ko` 5건도 함께 고쳐야 표시가 바뀐다.

## 9. ARC 적 26종 — 확정 (신규 기록)

근거: S1·S2·S3·S4·S5(NEXON 공식 패치 노트·개발자 노트), S9(나무위키 아크, 2026-12-28 판).

| # | English | 공식 한글 | 근거(공식) | 상태 |
|---:|---|---|---|---|
| 1 | Wasp | 와스프 | S2·S5 | verified |
| 2 | Hornet | 호넷 | S2·S5 | verified |
| 3 | Firefly | 파이어플라이 | S4 | verified |
| 4 | Snitch | 스니치 | S2 | verified |
| 5 | Spotter | 스포터 | S2 | verified |
| 6 | ARC Reclaimer | 리클레이머 (별칭: 아크 리클레이머) | S4 | verified |
| 7 | Rocketeer | 로켓티어 | S2·S5 | verified |
| 8 | Vaporizer | 베이퍼라이저 | S4 | verified |
| 9 | ARC Turbine | 터빈 (별칭: 아크 터빈) | S4 | verified |
| 10 | Pop | 팝 | S1·S2 | verified |
| 11 | Fireball | 파이어볼 | S2·S5 | verified |
| 12 | Comet | 코멧 | S4 | verified |
| 13 | Surveyor | 서베이어 | S4·S5 | verified |
| 14 | Tick | 틱 | S2·S4 | verified |
| 15 | Shredder | 슈레더 | S4·S5 | verified |
| 16 | Skulker | 스컬커 | S3 | verified |
| 17 | Turret | 포탑 | S5 | verified |
| 18 | Sentinel | 센티넬 | S5 | verified |
| 19 | Hydra | 히드라 | S3·S4 | verified |
| 20 | Bastion | 바스티온 | S2 | verified |
| 21 | Bombardier | 봄바디어 | S2 | verified |
| 22 | Leaper | 리퍼 | S2 ("거대한 리퍼") | verified |
| 23 | Bully | 불리 | S3 | verified |
| 24 | Queen | 퀸 | S2·S4 | verified |
| 25 | Matriarch | 마트리아크 | S4 | verified |
| 26 | ARC Frigate | 아크 프리깃 | S4 ("아크 프리깃 맵 환경") | verified |

> `Leaper`의 한국어명은 "리퍼"다(영문 표기 Leaper와 다르지만 공식 개발자 노트·패치 노트·위키 제목이 모두 리퍼). 임의로 "리퍼"를 영문 Reaper로 오해해 다른 이름을 붙이지 않는다.
> `Turret`은 "터렛"이 아니라 "포탑"(S5 공식 패치 노트의 "센티넬, 포탑, 슈레더, 서베이어" 나열).

## 10. 데이터 반영 상세 (`data/games/arc-raiders/loadout-compare-v2.json`)

추가한 필드(기존 필드는 무수정, 기존 테스트가 보는 값·개수·`unverified` 4건은 그대로):

- `weapons[].ko` — 26종(PR #354 값 그대로 이관)
- `catalogs.shields[].ko` — 3종
- `catalogs.augments[].ko` — 10종
- `catalogs.parts[]` — 신규 10건 `{id, name, ko, status, source}`
- `arc_enemies[]` — 신규 26건 `{name, ko, category, ko_aliases?, status, sources[]}` (허브 `#arc-data.arc`의 26종 순서·분류 `k` 그대로)
- `maps[].ko_official`·`maps[].ko_status`·`maps[].ko_source` — 공식명 7건. 기존 `maps[].ko`는 허브 동일성 제약 때문에 유지하고 불일치 5건은 `ko_status: "conflict_hub_legacy"`로 표시.
- `ko_audit` — 검수일·범위·집계·출처·`hub_mismatch`(5건)·`out_of_scope`(quick_use)·`random_guesses: 0`.

파일 크기: 62,009 B → 90,880 B (pretty-print 2-space 유지, 한국어 원문 그대로).

### `site/**` 에 남은 일 (이번 트랙에서 불가)

1. `site/extra/arc-raiders/index.html` `#arc-data.maps[].ko` 5건을 공식명으로 교체(파묻힌 도시 · 우주기지 · 블루 게이트 · 갈라진 물결 · 펜돌라 고개). 단 `tests/149a_meta`가 `loadout-compare-v2.json`의 `maps[].ko`와 허브 `ko`의 동일성을 검사하므로 둘을 같은 커밋에서 맞춰야 한다.
2. `AUGS`·`SHIELDS`·파츠 목록에 `ko` 병기(노획 마크 1 … / 경량 실드 … / 확장형 총열 II …).
3. `#arc-data.arc[].ko` 26종 추가(현재 영문 `n`만 있음; `ko`가 생기면 허브 ARC 검색도 한글·초성 매칭 가능).
4. `ARC 26종`이 `data/games/arc-raiders/loadout-compare-v2.json`의 `arc_enemies`와 일치하는지 회귀 테스트 추가.

## 11. 미확인(`unverified`) 목록

- **없음 (0건)** — 82개 항목 모두 공식 또는 인게임 표기를 옮긴 위키·커뮤니티 위키 2개 이상 출처로 확인했다.
- 범위 밖으로 미검수 유지: `catalogs.quick_use` 10종. 공식 표기 예: 밴디지 → "붕대"(S2), 실드 리차저 → "실드 충전기"(나무위키 장비), 연막 수류탄 · 아드레날린 샷 · 제세동기 · 울프팩 수류탄 · 시커 수류탄 · 스냅 블라스트 · 라이더 툴 · 레이더 해치 키. 별도 지시가 있을 때 정식 검수한다.

## 12. 기존 테스트와의 충돌 (지시자 확인 필요)

- **무기 26종(PR #354)은 허브 인라인에만 `ko`가 있고** `loadout-compare-v2.json`에는 없었으므로, 이번에 `weapons[].ko`를 추가해도 기존 테스트(`tests/149a_meta`, `tests/189a`, `tests/154a`, `tests/154c`)는 통과한다(필드 추가만, 기존 값 무변경).
- 단 `site/**`의 맵 `ko` 5건과 `AUGS`·`SHIELDS`·ARC 한글명은 `tests/149a_meta::TestArcLoadoutCompareV2::test_maps_and_resources`의 `m["ko"] == h["ko"]` 제약 때문에 이번 허용 영역에서 고칠 수 없었다.
- `tests/202a/`에 위 검수 결과를 고정하는 테스트를 추가했다.
