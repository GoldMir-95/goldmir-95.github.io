# 257-A — TFTAcademy 9대 기능용 `/tft/` SSOT 계약 · 팀 플래너 코드 규격

> **264-A 갱신(2027-01-01)**: `difficulty`·`when_to_play`·`early_board`(summary·units)·`mid_board` 를 검증된 1차 출처(TFT Analytics 한국어 공략 API · TFTAcademy · CommunityDragon)로 보강했고, `recommended_augments[].grade`(실버/골드/프리즘)를 추가했다. 보강 스냅샷·매칭 규칙·채움 메트릭스는 `docs/264a-tft-ssot-fill.md` 에 있다. 아래 표의 ``null 예정`` 표현은 264-A 이전 257-A 기준선 기록으로 남긴다.
>
> **265-A 갱신(2027-01-02)**: 두 보강 스냅샷을 **한 명령**으로 다시 받아 검증하고 `scripts/tft_academy_ssot.py --apply` 까지 원자적으로 실행하는 `scripts/refresh_tft_ssot_fill.py` 를 추가했다(§5).
> - `python3 scripts/refresh_tft_ssot_fill.py` — 네트워크 재수집 → 스냅샷 생성·검증 → `tft_academy_ssot.py --apply` → `--check` → **meta-light.json < 50,000B 가드** → team_code 11/11 → 한 번에 커밋(실패 시 기존 스냅샷·meta.json 보존).
> - `--offline [--raw-dir DIR]` — 네트워크 없이 raw 캐시가 있으면 재구축, 없으면 커밋된 스냅샷 재검증·재적용.
> - `--check` — 읽기 전용 정합 검사(스냅샷 스키마 · meta ↔ 스냅샷 · fill_counts · meta-light 50KB · team_code 11/11 · sha256 추적).
> - 자동 매칭 규칙(264-A 와 동일): 최종 로스터(`board_layout`) 겹침 ≥ 7 이고 `main_carry == 로컬 덱 캐리` 인 TFT Analytics 공략만 채택(현재 9덱: ashe·jhin·kayle·draven·jax·viego·malzahar·ahri·vayne). 매칭이 없으면 TFTAcademy 후보(겹침 ≥ 7 · 캐리 이름 일치)의 **난이도만** 채택(morde `set-19-pentakayle`). 둘 다 없으면 4필드 `null` + `unmatched` 증거(qiyana).
> - 2027-01-02 11:15 KST 실실행 결과: 값 변경 0(`difficulty` 10 · `when_to_play` 8 · `early_board.units` 9 · `mid_board` 9 · 증강 등급 73/73 유지) — `fetched_at`·`comp_updated_at`·`api_sha256` 만 갱신. 스냅샷 sha256 은 `docs/264a-tft-ssot-fill.md` 머리말의 265-A 갱신 줄 참조.

- 작성: 2027-01-01 KST · 착수 기준 `origin/source` `08232fb9` (PR #434) · 병합 시점 최신 `source` `027aa14e` (PR #435 `/pokemon/` 빈 상자·낡은 테스트 6종, 257-A 와 파일 겹침 0)
- 산출물: `data/tft/meta.json` 확장(전 덱 11개) · `data/tft/sources/teamplanner_TFTSet19.json` · `scripts/tft_team_code.py` · `scripts/tft_academy_ssot.py` · `tests/257a/test_257a_tftacademy_ssot.py`
- 소비자: 뮤즈 `257-B` (`/tft/` TFTAcademy 9대 기능 UI · 계약 변경 없이 아래 스키마를 그대로 읽으면 된다)
- 원칙: **추측·날조 0건.** 값은 저장소에 이미 있는 검증된 데이터(허브 `#tft-data` 가이드 + `data/tft/meta.json`)에서만 정규화했고, 출처가 없는 필드는 `null` 또는 `[]` 로 비워 두었다.

---

## 1. `data/tft/meta.json` 덱 확장 필드

`decks[]` 11개 각각에 아래 필드가 추가됐다. 기존 필드(`id·name·tier·tempo·carry·traits·traits_meta·stats·stats_source·guide_checked·units`)는 그대로다. `updated_at` 은 OP.GG 동기화 시각이라 이번 정규화에서 바꾸지 않았다(오버레이 번들 `tft.json` 의 봉투·etag 불변).

### 1-A. 팀 플래너 코드 (3필드)

| 필드 | 타입 | 의미 |
|---|---|---|
| `team_code` | `string \| null` | Riot TFT 클라이언트 팀 플래너 코드. 매핑 1:1 검증된 덱만 값이 있고, 검증 불가 덱은 반드시 `null`(가짜 코드 금지) |
| `team_code_status` | `"verified" \| "unverified"` | `verified` = 덱 전 유닛이 cdragon teamplanner 와 1:1 매핑 + 코드 자기검증 통과. `unverified` = 미매핑 유닛이 하나라도 있어 `team_code` 는 `null` |
| `team_code_set` | `string` | `"TFTSet19"` (현재 전 덱) |

현재 현황: **11/11 `verified` · `null` 0건** (아래 §3 표).

### 1-B. TFTAcademy 9대 기능 필드

| 필드 | 타입 | 채움 출처(기존 SSOT) | 없을 때 | 채움(11덱) |
|---|---|---|---|---|
| `playstyle` | `{tempo: string\|null, leveling: string\|null, carry: string\|null} \| null` | 허브 `#tft-data decks[].tempo`·`lv` + 덱 `carry` | `null` | 11 |
| `difficulty` | `{level: "쉬움"\|"보통"\|"어려움", reason: string\|null} \| null` | 264-A: TFT Analytics 공략`difficulty`(1/2/3 → 쉬움/보통/어려움) · morde 만 TFTAcademy `set-19-pentakayle` | `null` | 10 |
| `when_to_play` | `string \| null` | 264-A: TFT Analytics '플레이 타이밍' 절 도입 문단 원문(한국어) | `null` | 8 |
| `leveling_steps` | `[{stage: string, text: string}]` | 허브 `decks[].plan[]` `{s,t}` | `[]` | 11 (각 3단계) |
| `early_board` | `{summary: string\|null, units: [{n, c, cost, star, items, pos}]\|null} \| null` | 264-A: TFT Analytics 'Stage 2' 문단 + 2스테이지 4레벨 보드(배치 좌표 포함). 보강 안 된 덱은 허브 `early` | `null` | 11(units 9) |
| `mid_board` | `{summary: string\|null, units: [{n, c, cost, star, items, pos}]\|null} \| null` | 264-A: TFT Analytics 'Stage 3' 문단 + 3스테이지 6레벨 보드 | `null` | 9 |
| `item_alternatives` | `[{unit: string, alternatives: string[], note: string\|null}]` | 허브 `decks[].units[].itemAlt`(+`note`) | `[]` | 3덱(ashe·draven·malzahar) |
| `positioning_tip` | `string \| null` | 허브 `decks[].boardTip` | `null` | 11 |
| `recommended_augments` | `[{name: string, reason: string\|null, grade: "실버"\|"골드"\|"프리즘"\|null}]` | 허브 `decks[].augs[]` `{n,w}` + 264-A CommunityDragon 현 세트 증강 등급 | `[]` | 11 (덱당 6~9 · 등급 73/73) |

**뮤즈 257-B 소비 규칙 (필수)**
1. `null` / `[]` 는 "데이터 없음"이다. 빈 카드·플레이스홀더 문구를 지어내지 말고, 그 자리는 숨기거나 "아직 검증된 데이터가 없어요"처럼 상태만 표시한다. (264-A 이후 보강된 덱은 값이 있으므로 `if (d.mid_board)`·`if (d.difficulty && d.difficulty.level)`·`if (d.when_to_play)`·`Array.isArray(eb.units)` 조건부 UI가 그대로 점등된다. qiyana·morde 일부 필드는 여전히 `null` 이다.)
2. `early_board.units`·`mid_board.units` 는 `{n, c, cost, star, items, pos}` 이고 `pos` 는 "행-열"(행 0 앞줄~3 후열, 열 0~6)이다. 좌표가 없는 출처(TFTAcademy earlyComp)는 units 를 채우지 않았다.
3. `recommended_augments` 의 `name`·`reason` 은 **증강 19.1 기준 편집 판단**이다(`meta.augment_patch = "19.1"`, `augment_patch_note` 참고). `grade` 는 CommunityDragon 현 세트(19) 증강 등급을 한글 이름 완전일치로 대조한 값(실버/골드/프리즘)이며 19.2 등급이라고 주장하지 않는다. 19.2 등급으로 표기하지 않는다.
4. `team_code` 는 **챔피언만** 담는다(최대 10칸 · 빈 칸 `000`). 성급·아이템·배치 좌표는 코드에 없다. UI 에서 "코드 복사" 시 이 점을 안내한다.
5. `item_alternatives` 는 "그 유닛의 대체 아이템"이며 덱 단위 대안 목록이 아니다. 비어 있는 덱은 대안 미확인이다.
6. 값의 출처는 `meta.tftacademy_ssot.field_sources` / `unverified_reasons` / `fill_counts` 에 기계 판독용으로도 들어 있다(`tft_academy_ssot` 블록).

### 1-C. 덱별 채움 매트릭스 (2027-01-01 · 264-A 갱신)

| deck | difficulty | when_to_play | early_board.units | mid_board | recommended_augments 등급 |
|---|---|---|---|---|---|
| ashe | 쉬움 | ✓ | ✓ 4기 | ✓ 6기 | 8/8 |
| jhin | 보통 | ✓ | ✓ 4기 | ✓ 6기 | 6/6 |
| kayle | 보통 | ✓ | ✓ 4기 | ✓ 6기 | 6/6 |
| qiyana | null | null | null | null | 6/6 |
| morde | 쉬움 (TFTAcademy) | null | null | null | 7/7 |
| draven | 보통 | ✓ | ✓ 4기 | ✓ 6기 | 9/9 |
| jax | 쉬움 | ✓ | ✓ 4기 | ✓ 6기 | 6/6 |
| viego | 보통 | null (도입 문단 없음) | ✓ 4기 | ✓ 6기 | 6/6 |
| malzahar | 보통 | ✓ | ✓ 4기 | ✓ 6기 | 7/7 |
| ahri | 쉬움 | ✓ | ✓ 4기 | ✓ 6기 | 6/6 |
| vayne | 보통 | ✓ | ✓ 4기 | ✓ 6기 | 6/6 |

(위 표는 264-A 이후 값이다. 257-A 당시에는 difficulty 0 · when_to_play 0 · early_board.units 0 · mid_board 0 · 증강 등급 0 이었고, playstyle·leveling_steps·early_board·positioning_tip·recommended_augments 는 11덱이었다. 상세 출처·매칭 근거는 `docs/264a-tft-ssot-fill.md`.)

### 1-D. 남은 미확인 필드 사유 (`tftacademy_ssot.unverified_reasons`)

- `difficulty` — qiyana 1덱만 `null`: 로컬 True Damage 키아나 로스터와 일치하는 1차 출처 공략이 없다(TFT Analytics `bridge-429059`·TFTAcademy `set-19-samira-qiyana` 모두 로스터 4/8 불일치). morde 는 TFTAcademy `set-19-pentakayle`(로스터 7/8·캐리 일치)에서 난이도만 채웠다.
- `when_to_play` — qiyana·morde·viego 3덱 `null`: qiyana·morde 는 일치하는 TFT Analytics 공략이 없고, viego 는 '플레이 타이밍' 절에 도입 문단 없이 Stage 2 문단부터 시작해 그 문단을 `early_board.summary` 로만 기록했다.
- `early_board.units` — qiyana·morde 2덱 `null`: 배치 좌표가 있는 2스테이지 보드 출처가 없다(TFTAcademy `earlyComp` 는 좌표 없음). 두 덱의 `early_board.summary` 는 허브 `early` 원문 그대로다.
- `mid_board` — qiyana·morde 2덱 `null`: 일치하는 TFT Analytics 3스테이지 6레벨 보드가 없다.
- `recommended_augments[].grade` — 미확인 0건: 73개 추천 항목(고유 44개) 전부 CommunityDragon 현 세트 증강과 한글 이름 완전일치·단일 등급으로 매칭됐다.

---

## 2. 팀 플래너 코드 규격 · 검증 규칙

### 2-A. 형식 (Riot 클라이언트 예시 코드의 실제 규격 — 추측 아님)

```
"02" + 10 × (3자리 hex team_planner_code) + "TFTSet19"
```

- 각 칸은 12-bit `team_planner_code` 를 3자리 소문자 hex 로 표기. 빈 칸은 `000`.
- 길이는 항상 40자(`2 + 30 + 8`). 예: `023fd3e9000000000000000000000000TFTSet19` (Elise·Ahri).
- 유닛 식별은 `display_name` 이 아니라 `character_id`(apiName) 기준. 세트 19 에는 아칼리가 두 줄(`3ea` True Damage · `3ec` K/DA)로 있어 이름만으로는 구분할 수 없다.
- 코드에는 챔피언만 들어가고 성급·아이템·배치 좌표는 없다(클라이언트도 그 필드만 저장).

근거 출처
- CommunityDragon 문서 <https://www.communitydragon.org/docs/games/tft> "Team planner codes" — 형식·`team_planner_code`·예시 코드.
- 데이터: `https://raw.communitydragon.org/latest/cdragon/tft/teamplanner.json` (`TFTSet19` 94유닛, 전체 파일 sha256 `ee724bd06a075b90f052b806cb2d66a6f1d4e2594870378034505828845a2e5e`) → 스냅샷 `data/tft/sources/teamplanner_TFTSet19.json`.
- Riot 자체 목록 `v1/tftchampions-teamplanner.json` 은 세트 18까지만 수록(cdragon 문서도 명시). 그 **세트 17(64유닛)·18(65유닛) 전 유닛의 `team_planner_code` 가 cdragon `teamplanner.json` 과 100% 일치**함을 확인하고(cdragon `cross_check.matches`), 같은 형식·같은 필드로 수록된 세트 19 값을 사용했다.

### 2-B. 독립 교차 확인 (외부 예시 코드 2건 → 스냅샷 디코드 100% 일치)

| 예시 코드 | 출처 | 디코드 결과 |
|---|---|---|
| `023fd3e9000000000000000000000000TFTSet19` | CommunityDragon 문서 | `DA_Elise19`, `DA_19_Ahri` |
| `023fe4493f33fc41142140340f000000TFTSet19` | PivotTFT 팀 플래너 가이드(K/DA Evelynn 리롤) | `DA_Evelynn19`, `DA_Graves19`, `DA_Aurora19`, `DA_Ekko19`, `DA_KSante19`, `DA_Qiyana19`, `DA_Gragas19`, `DA_Kennen19` |

### 2-C. 생성 규칙 (`scripts/tft_team_code.py`)

1. 덱 `units[].champion_id` → 스냅샷 `character_id` 정규화 매칭(`DA_`·`19_` 접두, `19`·`19_<폼>` 접미 제거). 예: `Ashe → DA_Ashe19`, `KSante → DA_KSante19`, `Kaisa → DA_Kaisa19`, `Seraphine → DA_Seraphine19_Indie`, `Ahri → DA_19_Ahri`, `Smeech → DA_Smeech19`.
2. 매칭이 정확히 1건일 때만 코드 슬롯에 넣는다. 0건 또는 2건 이상(동명 이형: 예 아칼리)이면 그 덱은 `team_code = null`, `team_code_status = "unverified"` — **가짜 코드를 만들지 않는다**.
3. 슬롯 순서는 덱 `units[]` 순서(캐리 첫 줄) · 10칸까지 `000` 패딩. 유닛 10개 초과·중복 유닛은 `unverified`.
4. 생성 직후 자기 검증기로 디코드해 원래 유닛 목록과 일치해야만 `verified`.
5. 세트 19 에서 확인된 관찰 하나: `Smeech` 는 `tier` 5(로스터 버킷)인데 덱 `cost` 7(7코스트 유닛)이다. 코드에는 `tier`·`cost` 를 쓰지 않으며 매핑엔 영향 없다.

### 2-D. 검증 규칙 (`--check` · `tests/257a`)

- `team_code` 형식 `^02[0-9a-f]{30}TFTSet19$` · 길이 40 · 디코드 결과 = 덱 `units[].champion_id` 매핑 목록과 정확히 일치 · 덱에 없는 챔피언 0건.
- `team_code_status`·`team_code_set` 일치, `null` 코드는 `unverified` 표기 필수.
- `tftacademy_ssot.team_code.source_file_sha256` = 스냅샷 sha256.
- 테스트는 스냅샷에서 독립 재계산해 `meta.json` 값과 대조하고, 가짜 코드(형식만 맞고 유닛이 틀린 코드) 0건을 확인한다.

### 2-E. 전 11덱 `team_code` 현황

| deck | 덱 이름 | 유닛 수 | `team_code` | 상태 |
|---|---|---|---|---|
| `ashe` | 전쟁기계 애쉬 리롤 | 8 | `023f23f041643044242e44443f000000TFTSet19` | verified |
| `jhin` | 클래식 진 | 8 | `0240843243a41544a400411419000000TFTSet19` | verified |
| `kayle` | 케일 패스트 8 | 9 | `0240d43f42a41941440044742d3f4000TFTSet19` | verified |
| `qiyana` | True Damage 키아나 리롤 | 8 | `0242144a4253f63fc3fa40f449000000TFTSet19` | verified |
| `morde` | 펜타킬 모데카이저 패스트 8 | 9 | `0244b40d43f40b4144474023f0439000TFTSet19` | verified |
| `draven` | 일류 비트 드레이븐 리롤 | 7 | `023fa40a3f642d437405447000000000TFTSet19` | verified |
| `jax` | 잭스 슬로우 롤 | 8 | `0240742744a40f413412438411000000TFTSet19` | verified |
| `viego` | 학살자 비에고 리롤 | 8 | `024393f73ef43e4013f840e43d000000TFTSet19` | verified |
| `malzahar` | 신동 말자하 | 7 | `024183ef3ee3fc3f641741c000000000TFTSet19` | verified |
| `ahri` | 아리 패스트 8 | 8 | `023e93ee40143e411439418412000000TFTSet19` | verified |
| `vayne` | 베인 패스트 8 | 8 | `0243744244940243043f420447000000TFTSet19` | verified |

---

## 3. 재생성 · 검증 명령

```bash
python3 scripts/tft_team_code.py --apply      # team_code·team_code_status·team_code_set + tftacademy_ssot.team_code
python3 scripts/tft_academy_ssot.py --apply   # 9개 필드 + tftacademy_ssot 메타·fill_counts
python3 scripts/tft_team_code.py --check      # 불일치 시 exit 1
python3 scripts/tft_academy_ssot.py --check   # 불일치 시 exit 1
python3 scripts/build_overlay_bundle.py --check
python3 -m pytest tests/257a -q
python3 tests/257a/test_257a_tftacademy_ssot.py
```

- **`scripts/sync_tft_meta.py` 는 덱 객체를 허브에서 새로 조립한 직후 위 `--apply` 두 줄을 자동으로 실행한다(258-A 연결)** — `apply_257a_ssot()` 가 `tft_team_code.apply_to_meta()` → `tft_academy_ssot.apply_to_meta()` 를 같은 순서로 호출하므로, 다음 OP.GG 동기화(`--write`) 뒤에도 `team_code` 11덱 · 9개 필드 · `tftacademy_ssot` 블록이 증발하지 않는다. 요약 JSON 의 `ssot_applied` 에 결과(`team_code_verified`·`fill_counts`)가 실린다. **260-A**: `--write --update-hub` 로 허브 `#tft-data` 를 갱신한 뒤에는 `apply_257a_ssot(meta, HUB)` 를 한 번 더 호출해(갱신된 허브 기준) 팀 코드와 SSOT 필드를 다시 적용하고 그 결과를 `meta.json` 에 쓴다 — 요약 `ssot_applied.reapplied_after_hub` 가 `true`. 수동 `--apply` 두 줄은 허브 `#tft-data` 가이드만 바뀌었고 동기화는 돌리지 않을 때 여전히 유효하다(같은 `apply_to_meta` 라 멱등). 스냅샷·허브가 없거나 깨지면 동기화는 exit 2 로 멈추고 `meta.json` 을 쓰지 않는다.
- 스냅샷 갱신(새 세트·패치)은 `data/tft/sources/teamplanner_TFTSet19.json` 을 새 cdragon `teamplanner.json` 에서 같은 스키마로 재생성하고 `--apply` → `--check`.
- `data/tft/meta.json` 의 `updated_at` 은 이 정규화에서 변경하지 않는다(OP.GG 동기화 시각 의미 유지 · 오버레이 번들 etag 불변).

## 4. 오버레이 번들 · 공개 fetch 주소 (259-A 갱신)

- **공개 fetch URL**: `https://tierq.pages.dev/assets/data/tft/meta.json` — `scripts/build.py` 의 `copy_tft_meta_json()` 이 `data/tft/meta.json` 을 JSON 검증 후 `dist/assets/data/tft/meta.json` 으로 복사하므로, 전 11덱 `team_code`(11/11)와 9개 SSOT 필드를 인증 없이 그대로 받을 수 있다.
- `scripts/build_overlay_bundle.py` 는 `meta.json` 에서 기존 선택 필드(`id·name·tier·tempo·carry·traits_meta·units·stats`)에 더해 **259-A 부터 `team_code`·`team_code_status`** 를 실어 보낸다(미검증 덱은 `team_code: null` · `team_code_status: "unverified"` 로 정직하게 전달). 3게임 모두 `< 50KB` 유지(259-A 실측 tft 36,923B · lol 37,550B · silver-palace 32,773B)이며 `--check` 는 그대로 통과한다.
- `data/generated/tft-live-meta.json`(→ `/assets/data/tft/live-meta.json` · `GET /api/tft/meta` · `GET /api/overlay/v1/tft`)의 각 덱에도 259-A 부터 `team_code`·`team_code_status` 가 실린다(`scripts/refresh_tft_live.py::build_live_meta_payload`). 기존 `schema_version`(1.1) · `delta_baseline_date` 는 그대로다.
- 나머지 257-A 추가 9필드(`playstyle` 등)는 오버레이 번들에 들어가지 않는다(크기 영향 0).

### 4-A. 모바일 경량 메타 — `/assets/data/tft/meta-light.json` (260-A)

- **공개 URL**: `https://tierq.pages.dev/assets/data/tft/meta-light.json` · 정적 경로 `dist/assets/data/tft/meta-light.json`
- **생성**: `scripts/build.py::copy_tft_meta_light_json()` 이 빌드 시 `build_tft_meta_light()` 로 `data/tft/meta.json` 에서 결정론적으로 추린다(별도 원본 파일 없음 · 원본 `meta.json` 146KB 는 그대로 유지 · `copy_tft_meta_json()` 다음에 호출).
- **용도**: 모바일 카드/리스트가 146KB SSOT 원문 대신 받는 경량 메타. 11덱 팀 코드와 9개 SSOT 필드를 손실 없이 담고, 표시에 필요한 최소 필드만 싣는다(아이콘 URL·traits_meta 상세·sample_boards·audit·diff·sources 제외).
- **스키마** (`schema_version` 1.0 · `kind` `"tft-meta-light"` · 압축 JSON 1줄):

| 키 | 타입 | 내용 |
|---|---|---|
| `schema_version` · `kind` · `game` | string | `"1.0"` · `"tft-meta-light"` · `"tft"` |
| `source` | string | `"data/tft/meta.json"` (원본 SSOT 경로) |
| `patch_version` · `augment_patch` · `meta_checked` · `updated_at` | string | `meta.json` 상위 필드 그대로 |
| `team_code_set` | string | `"TFTSet19"` (덱 `team_code_set` 에서 추출) |
| `counts` | `{decks, team_code_verified}` | 덱 수 · `team_code_status == "verified"` 인 덱 수(11 · 11) |
| `decks[]` | array | 덱 11개. 아래 필드만 포함 |
| `decks[].{id,name,tier,tempo,carry}` | string | 기존 표시 필드 |
| `decks[].team_code` · `team_code_status` | `string \| null` · string | 257-A 팀 코드 SSOT 그대로(`null` 이면 버튼·코드 모두 숨김 대상) |
| `decks[].traits` | `string[]` | `traits_meta[].short_label` (예 `"4전쟁기계"`) |
| `decks[].units[]` | `{name, cost, star, items[]}` | 아이콘 URL 제외 |
| `decks[].stats` | `{avg_place, top4_rate, win_rate, pick_rate, games}` | 숫자 원문 그대로 |
| `decks[].[9개 SSOT 필드]` | 원문과 동일 | `playstyle` · `difficulty` · `when_to_play` · `leveling_steps` · `early_board` · `mid_board` · `item_alternatives` · `positioning_tip` · `recommended_augments` — 값이 없으면 `null`/`[]` 그대로(지어내지 않음) |

- **소비 규칙**: `null`/`[]` 은 §1-B 규칙과 같다(빈 카드·플레이스홀더 금지). `recommended_augments` 는 `augment_patch`(`19.1`) 기준임을 함께 표시한다. `team_code` 가 `null` 이거나 `^02[0-9a-f]{30}TFTSet19$` 형식이 아니면 복사 버튼을 숨긴다.
- **크기**: `meta.json` 146,003B 대비 260-A 당시 약 33.9KB(압축 JSON, 약 23%)였다. **264-A 이후** `meta.json` 183KB 대비 **48.3KB(약 47.2KiB · 50KB 미만)** 이며, 테스트 `tests/260a` 가 `meta-light.json < meta.json` 과 `team_code` 11/11 · 9필드 동일을 검증한다. 264-A 보강 필드(`difficulty`·`when_to_play`·`early_board`·`mid_board`·`recommended_augments[].grade`)는 meta-light 에도 원문 그대로 실린다.

---

## 5. 보강 스냅샷 자동 갱신 파이프라인 — `scripts/refresh_tft_ssot_fill.py` (265-A)

264-A 스냅샷(§1-B 의 `difficulty`·`when_to_play`·`early_board`·`mid_board`·증강 등급)을 **한 명령**으로 다시 받아 검증하고 `tft_academy_ssot.py --apply` 까지 실행한다.

```bash
python3 scripts/refresh_tft_ssot_fill.py                 # 수집 → 스냅샷 생성·검증 → --apply → --check → 가드 → 원자적 커밋
python3 scripts/refresh_tft_ssot_fill.py --dry-run       # 수집·검증만(파일 쓰기 없음)
python3 scripts/refresh_tft_ssot_fill.py --raw-dir DIR   # 원본 응답을 DIR 에 캐시(다음 --offline 입력)
python3 scripts/refresh_tft_ssot_fill.py --offline       # 네트워크 없이: raw 캐시 있으면 재구축, 없으면 커밋 스냅샷 재검증·재적용
python3 scripts/refresh_tft_ssot_fill.py --check         # 읽기 전용 정합 검사(스냅샷 ↔ meta ↔ meta-light 50KB ↔ team_code 11/11)
```

- **원자성**: 새 스냅샷·`meta.json` 은 임시 디렉터리에서 만들고 아래를 모두 통과한 뒤에만 `os.replace` 로 바꿔 쓴다. 하나라도 실패하면 기존 스냅샷·`meta.json` 을 그대로 둔다(쓰기 도중 예외 시 원본 바이트 복원).
  1. 스냅샷 생성·사전 검증: `stage_boards` 2·3 스테이지 `derived is False`, `units` 좌표 `행-열`(0~3, 0~6) 중복 0, 챔피언·아이템 이름 해석(아이템은 TFT Analytics `name_local` == cdragon 한국어명), 빈 문자열·플레이스홀더 0.
  2. `tft_academy_ssot.py --apply` → `tft_academy_ssot.py --check` (임시 경로).
  3. **`meta-light.json` < 50,000B 가드** (`build_tft_meta_light(meta)` 압축 JSON + 개행, 2027-01-02 실측 48,293B).
  4. `team_code` verified 11/11.
- **매칭 규칙**: TFT Analytics 공략 목록(`/comps?lang=ko`)에서 최종 로스터(`board_layout`) 겹침 ≥ 7 · `main_carry` == 로컬 덱 캐리인 공략만 채택(동률 시 겹침↑ → Jaccard↑ → slug 순). 매칭이 없는 덱은 TFTAcademy 공략 목록에서 겹침 ≥ 7 · `mainChampion` 이름이 덱 캐리 문자열에 있는 후보의 **난이도만** 채택. 둘 다 없으면 4필드 `null` 유지 + `unmatched` 후보 증거 기록. 로스터 이름을 해석할 수 없는 공략은 채택하지 않는다.
- **연계**: `scripts/sync_tft_meta.py` 의 `apply_257a_ssot()` 가 같은 `tft_academy_ssot.apply_to_meta()` 를 호출하므로, 이 스크립트로 스냅샷을 갱신한 뒤 OP.GG 동기화(`--write`)를 돌려도 보강 필드가 유지된다(`sync_tft_meta.py --check --with-hub` 로 확인).
- **검증 기록**: 2027-01-02 실실행·`--check`·`--offline`·실패 보존 가드 결과는 `docs/265a-ssot-refresh-and-calendar-unify.md` §1, 가드 테스트는 `tests/265a/test_265a_ssot_refresh_and_calendar.py`.
