# data/tft — 롤토체스(TFT) 메타 스냅샷 SSOT (126-A)

`site/extra/tft/index.html` 의 `#tft-data`(표시용 데이터)에서 파생한 **정규화 스냅샷**이자,
`scripts/sync_tft_meta.py` 가 Data Dragon · OP.GG 에서 수집·검증해 갱신하는 원본이다.

```
data/tft/
  meta.json                        정규화 스냅샷(아래 스키마) — 이 폴더의 SSOT
  items.json                       (211-A) 재료 8종 · 완성템 36종 정규화 — Data Dragon id·한글명·별칭·초성·조합·덱 사용
  deck_map.json(선택)              덱 id → OP.GG 조합 id 수동 매핑 오버라이드
  sources/
    ddragon_16.24.1.json           Data Dragon 16.24.1 ko_KR 발췌(tft-champion 93 · champion id 173 · tft-item 170 · tft-trait 50종)  # 211-A: 94→93 정정
    opgg_comps_2026-12-26.json     OP.GG TFT 추천 조합 파싱 스냅샷(조합 45개·4지표·3성·유닛·특성)
    opgg_comps_2026-12-29.json     (212-A) OP.GG 라이브 재수집 스냅샷(패치 19.2b·조합 44개) — viego `안무가` count=2 재확인 근거(로스터 8/8)
    link_audit_2026-12-26.json     아이콘 URL 전수 실측 HTTP 검사 결과(120개 URL = 유닛 55 + 아이템 44 + 시너지 21 · 200 OK 120 · 깨짐 0)
```

## items.json (211-A — 아이템 ID·한글명·별칭·초성 검색 SSOT)

`site/extra/tft/index.html` `#tft-data` 의 `components(8)`·`items(36)` 에 Data Dragon `tft_items` 의
**공식 ID** 와 검색용 **별칭·초성** 을 붙인 정규화 파일. `sync_tft_meta.py` 가 `meta.json` 만 다시 쓰므로
이 파일은 스냅샷 갱신으로 사라지지 않는다(값은 `meta.json`·`sources/` 에서만 파생).

- `components[]`: `key`(bf·bow·rod·tear·vest·cloak·belt·glove) · `id`(Data Dragon tft-item ID, 예 `DA_Component_BFSword`) ·
  `name`(한글명) · `slug` · `stat` · `icon` · `aliases`(예 `대검`·`비에프`) · `name_initials`(정식명 초성) ·
  `initials`(이름+별칭 초성) · `search`(정규화 검색 키: 이름·별칭·id·slug) · `builds`(이 재료로 만드는 완성템 id, 사용 많은 순) ·
  `decks`(그 완성템을 쓰는 메타 덱 id)
- `items[]`: `id`(Data Dragon tft-item ID, 예 `DA_Deathblade`) · `name` · `hub_key`(허브 `#tft-data.items[].i` 구 slug —
  **Data Dragon ID 가 아니다**) · `components`(재료 key 2개) · `component_ids` · `icon` · `aliases`(예 `죽검`·`무대`) ·
  `name_initials` · `initials` · `search` · `decks`(이 아이템을 유닛에 쓰는 덱 id) · `use_count`(덱 유닛 아이템 칸 등장 횟수)
- 조회 우선순위(211-B 권장): ① `search` 정확 일치 → ② `name_initials`(정식명 초성) → ③ `initials`(별칭 초성 후보).
  `search` 키와 `name_initials` 는 44종 전체에서 충돌 0. 별칭 초성은 짧은 약칭 때문에 일부 공유된다(예 `ㅈㄱ` — 정식명 초성 우선 규칙으로 구분).
- `audit`: 개수·조합 36쌍·아이콘 200 OK(44/44)·검색 키 충돌 0·정식명 초성 충돌 0. 별칭은 수치가 아닌 편집 검색 동의어다.
- 검증: `python3 -m pytest tests/211a/test_211a_tft_data_audit.py -v`

## meta.json 스키마 (schema_version 1.0)

| 필드 | 의미 |
|---|---|
| `patch_version` | 현재 패치 `19.2` (허브 `patch.currentVersion`) |
| `patch_since` | 패치 시작일 `2026-12-15` |
| `augment_patch` | 증강 등급 판단 기준 패치. **`19.1` 유지** — 19.2 증강 등급 재판정 출처 없음(130-B 결론). 19.2 패치 노트에서 `복제 생성` 등 증강 조정이 확인돼 19.1 등급을 19.2 라 적지 않는다. `augment_patch_note` 참고 |
| `updated_at` | 동기화 시각, KST ISO(`+09:00`) |
| `meta_checked` | 집계 확인일 `2026-12-26` (= 허브 `patch.checked`, 표시 확인일) |
| `ddragon_version` | `16.24.1` — 허브 `dd`(champion 아이콘)·`itemIco`(tft-item 아이콘) 고정 버전 |
| `ddragon` | champion / tft-champion / tft-item / tft-trait CDN base |
| `tft_only_icons` | 일반 `img/champion/` 에 없는 TFT 전용 유닛 3종 → `img/tft-champion/` 공식 아이콘 |
| `traits_meta` | (133-A) 덱·허브가 쓰는 시너지 21종 SSOT — 이름 → `{name, id, icon, icon_url, icon_source, decks}`. Data Dragon `tft-trait.json` 공식 id·아이콘. 미매핑은 `icon_url: null`+`icon_source: none` |
| `opgg` | 수집 시각의 OP.GG 페이지 요약(패치 라벨 19.2b · 분석한 소환사 보드 수 · 조합 45개) |
| `decks[]` | 덱 11종. `traits[]`(문자열) · `traits_meta[]{name, id, icon, icon_url, icon_source, count, count_source, short_label, provisional}` · `stats{avg_place, top4_rate, win_rate, pick_rate, games}` · `stats_source`(OP.GG 조합 id·매칭 점수·confidence) · `units[]{name, champion_id, cost, star, star_source, items, pos, pos_estimated, icon, icon_source}` |
| `sample_boards[]` | 덱별 4×7 배치 보드. `units[]{name, pos, row, col, star, cost, items}` (좌표는 `pos` 와 동일) |
| `audit` | `tier_rule`(avg_place < 4.30 → S, 그 외 A) · `icon_urls`(실측 링크 검사 요약 — `trait_icons{total, ok, broken, unmatched}` 포함) · `traits`(시너지 SSOT 요약) · `unverified`(미확인·가정 목록) |
| `diff` | 직전 허브 값 대비 변경 요약(`stats_changes`) — PR 본문용 |

### 값 규칙

- 비율(`top4_rate`·`win_rate`·`pick_rate`)은 **0~1 소수**(OP.GG 표시 % ÷ 100). 허브 표시 문자열은 `avg 2자리`, `top4 1자리%`, `pick·win 2자리%`, `games "N판"`.
- `cost` 는 Data Dragon `tft-champion.json` 의 `cost` 그대로. 세트 19 는 5코스트 19종 + **7코스트 4종(스미치·라칸·소나·내셔 남작)** 이 공식 값(1~5·7만 허용).
- `star` 는 OP.GG 3성 표시(`★★★`) → 3(`star_source=opgg-3star`), 그 밖은 최종 보드 관례상 2(`default-2star`). 매칭이 `low` 인 덱은 허브 기존 3성 표시를 유지(`hub-3star`).
- `icon` 은 일반 챔피언이면 `img/champion/<champion_id>.png`, TFT 전용 유닛이면 `img/tft-champion/<icon>.png`.
- (133-A) 시너지 `traits_meta[].short_label` 은 `count` 있으면 `f"{count}{name}"`(예: `4전쟁기계`, `3비치 팝`), `count=null` 이면 `name` 그대로. `count` 는 매칭된 OP.GG 조합 특성 표기(`4 전쟁기계`)에서만 가져오고, 표기가 없는 로컬 특성 1건(`qiyana` 일류 비트)은 `count=null`·`count_source=none` 으로 둔다. `viego` 안무가는 2026-12-29 OP.GG 라이브 재확인(`2 안무가`, 같은 조합 id·로스터 8/8)으로 `count=2` 로 갱신했다. `provisional` 은 덱 신뢰도 `low`(`qiyana`)면 전 항목 `true`.
- (133-A) 아이콘은 Data Dragon `tft-trait.json` 공식 값만 쓴다. 없는 시너지는 `icon_url: null`+`icon_source: none` — 가짜 URL 금지.
- `tier` 는 `avg_place < 4.30 → S` 규칙(2026-12-20 스냅샷과 같은 규칙)이다. S/A 개수는 스냅샷마다 달라진다(2026-12-31 12:47 기준 S 4 · A 7).

## 실행

```bash
python3 scripts/sync_tft_meta.py                     # 드라이런(라이브 조회 → 바뀔 값 출력)
python3 scripts/sync_tft_meta.py --write --update-hub   # data/tft/* + 허브 #tft-data + 확인일 갱신
python3 scripts/sync_tft_meta.py --audit-links --write  # 아이콘 URL 전수 HTTP 검사 → link_audit_*.json
python3 scripts/sync_tft_meta.py --offline --json    # 캐시만으로 정규화(네트워크 없음)
python3 scripts/sync_tft_meta.py --check             # 오프라인 검증(meta 자체 — 허브 일치까지 보려면 --check --with-hub)
```

- **246-A부터**: `--write` 는 `--update-hub` 없이(허브 `site/extra/tft/index.html` 은 뮤즈 246-B 독점) 돌 수 있고, 라이브 `meta.json` 이 정적 허브 `#tft-data` 보다 먼저 갱신될 수 있다. `--check` 는 meta 자체만 검증하며, 허브 일치까지 보려면 `--check --with-hub`.
- **246-A 실시간 파이프라인**: `python3 scripts/refresh_tft_live.py` (sync --write → `data/generated/meta-deltas.json` → 계약 v1.0 `data/generated/tft-live-meta.json` 원자적 갱신, 실패 시 3파일 복원) · 계약·폴백·캐시·Riot 키 가이드는 `docs/246a-tft-live-meta-contract.md` · API `GET /api/tft/meta` (`nextjs-app/src/app/api/tft/meta/route.ts`) · 3시간 Cron 패치 `docs/246a-tft-live-cron.workflow.yml`.

- 네트워크 실패 시 `sources/` 캐시로 폴백한다. 캐시도 없으면 종료 코드 2.
- OP.GG 조합과 매칭되지 않으면 값을 덮어쓰지 않고 기존 값을 보존하며 `win_rate` 를 비운다(날조 금지). 이번 스냅샷은 11덱 모두 매칭됐고 qiyana 만 `low`(잠정)다.
- 이 스크립트는 커밋·푸시·배포를 하지 않는다. 워크플로 초안은 `docs/126a-sync-tft-meta.workflow.yml`(설치 위치 `.github/workflows/sync-tft-meta.yml`)에 있다 — 연결된 GitHub App 에 `workflows` 권한이 없어 이 PR 은 `.github/workflows/**` 를 직접 커밋하지 못했다. 수동 `workflow_dispatch`(+주석 처리된 cron 초안)로만 돌고, 변경이 있으면 **Draft PR 초안만** 만든다.

## 미확인·가정 (`meta.audit.unverified`)

- `augment_patch=19.1` 유지(19.2 증강 등급 판정 출처 없음).
- `star_source=default-2star`: OP.GG 는 3성만 표시 — 3성 미표시 유닛은 최종 보드 관례상 2성으로 기록.
- `pos`/`pos_estimated`: 기존 허브 배치 보존(출처 미확인 칸은 `pos_estimated=true`).
- `items`: 허브 편집 목록 보존(OP.GG 표시에는 `펜타킬 상징` 같은 상징 엠블럼이 섞여 있어 덮어쓰지 않음).
- `qiyana`: OP.GG `무법자 키아나 리롤` 과 로스터 4/8 일치(`low`) — 로컬 `True Damage 키아나 리롤` 변형이라 OP.GG 수치를 잠정 적용. `traits_meta[*].provisional=true`.
- (133-A) 시너지 개수 `traits_meta[].count` 는 매칭된 OP.GG 조합 특성 표기에서 가져온 값 — 조합에 없는 `qiyana` 일류 비트는 `count=null`(짧은 라벨은 이름 폴백). `viego` 안무가는 2026-12-29 라이브 OP.GG(같은 조합 id, 로스터 8/8·`2 안무가`)로 `count=2` 확인 완료(`meta.audit.traits_count_reverified`). 시너지 매핑·연동 명세는 `docs/133a-tft-trait-ssot.md`.

## 257-A: TFTAcademy 9대 기능 SSOT + Riot 팀 플래너 코드

계약 전문은 `docs/257a-tftacademy-ssot-contract.md`. 덱 11개에 아래가 추가됐다.

- `team_code` · `team_code_status` · `team_code_set` — Riot TFT 팀 플래너 코드(`02` + 3자리 hex × 10칸 + `TFTSet19`, 빈 칸 `000`). 출처는 `sources/teamplanner_TFTSet19.json`(cdragon `teamplanner.json` `TFTSet19` 94유닛 스냅샷 · 세트 17·18 은 Riot 자체 목록과 100% 일치 확인 · 외부 예시 코드 2건 교차 확인). 매핑 1:1 이 검증되지 않는 덱은 `null` + `"unverified"`(가짜 코드 금지). 현재 11/11 `verified`.
- `playstyle` · `difficulty` · `when_to_play` · `leveling_steps` · `early_board` · `mid_board` · `item_alternatives` · `positioning_tip` · `recommended_augments` — 허브 `#tft-data` 가이드와 `meta.json` 에서만 정규화. 출처 없는 `difficulty`·`when_to_play`·`mid_board`·`early_board.units` 는 `null`, 나머지는 덱별 값 또는 `[]`.
- `tftacademy_ssot`(top-level) — 스키마 버전 · 필드별 출처 · 미채움 사유 · `fill_counts` · 팀 코드 스냅샷 출처.

```bash
python3 scripts/tft_team_code.py --apply     # 팀 코드 생성·기록
python3 scripts/tft_academy_ssot.py --apply  # 9개 필드 정규화
python3 scripts/tft_team_code.py --check && python3 scripts/tft_academy_ssot.py --check
python3 -m pytest tests/257a -q
```

> `sync_tft_meta.py` 는 덱 객체를 허브에서 새로 조립한 직후 위 두 `--apply` 와 같은 `apply_to_meta` 를 자동 실행한다(258-A · 요약 JSON `ssot_applied`). 그래서 다음 OP.GG 동기화(`--write`) 뒤에도 `team_code` 11덱 · 9개 필드가 증발하지 않는다. `updated_at` 은 동기화 시각이라 이 정규화에서 바꾸지 않는다(오버레이 번들 etag 불변). 수동 `--apply` 는 허브 가이드만 바뀌었을 때 여전히 유효하다(멱등).
