# data/tft — 롤토체스(TFT) 메타 스냅샷 SSOT (126-A)

`site/extra/tft/index.html` 의 `#tft-data`(표시용 데이터)에서 파생한 **정규화 스냅샷**이자,
`scripts/sync_tft_meta.py` 가 Data Dragon · OP.GG 에서 수집·검증해 갱신하는 원본이다.

```
data/tft/
  meta.json                        정규화 스냅샷(아래 스키마) — 이 폴더의 SSOT
  deck_map.json(선택)              덱 id → OP.GG 조합 id 수동 매핑 오버라이드
  sources/
    ddragon_16.24.1.json           Data Dragon 16.24.1 ko_KR 발췌(tft-champion 94 · champion id · tft-item id→이름 · tft-trait 50종)
    opgg_comps_2026-12-26.json     OP.GG TFT 추천 조합 파싱 스냅샷(조합 45개·4지표·3성·유닛·특성)
    link_audit_2026-12-26.json     아이콘 URL 전수 실측 HTTP 검사 결과(120개 URL = 유닛 55 + 아이템 44 + 시너지 21 · 200 OK 120 · 깨짐 0)
```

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
- (133-A) 시너지 `traits_meta[].short_label` 은 `count` 있으면 `f"{count}{name}"`(예: `4전쟁기계`, `3비치 팝`), `count=null` 이면 `name` 그대로. `count` 는 매칭된 OP.GG 조합 특성 표기(`4 전쟁기계`)에서만 가져오고, 표기가 없는 로컬 특성 2건(`qiyana` 일류 비트 · `viego` 안무가)은 `count=null`·`count_source=none` 으로 둔다. `provisional` 은 덱 신뢰도 `low`(`qiyana`)면 전 항목 `true`.
- (133-A) 아이콘은 Data Dragon `tft-trait.json` 공식 값만 쓴다. 없는 시너지는 `icon_url: null`+`icon_source: none` — 가짜 URL 금지.
- `tier` 는 `avg_place < 4.30 → S` 규칙(2026-12-20 스냅샷과 같은 규칙, S 5 · A 6).

## 실행

```bash
python3 scripts/sync_tft_meta.py                     # 드라이런(라이브 조회 → 바뀔 값 출력)
python3 scripts/sync_tft_meta.py --write --update-hub   # data/tft/* + 허브 #tft-data + 확인일 갱신
python3 scripts/sync_tft_meta.py --audit-links --write  # 아이콘 URL 전수 HTTP 검사 → link_audit_*.json
python3 scripts/sync_tft_meta.py --offline --json    # 캐시만으로 정규화(네트워크 없음)
python3 scripts/sync_tft_meta.py --check             # 오프라인 검증(허브 ↔ meta 일치, CI·테스트)
```

- 네트워크 실패 시 `sources/` 캐시로 폴백한다. 캐시도 없으면 종료 코드 2.
- OP.GG 조합과 매칭되지 않으면 값을 덮어쓰지 않고 기존 값을 보존하며 `win_rate` 를 비운다(날조 금지). 이번 스냅샷은 11덱 모두 매칭됐고 qiyana 만 `low`(잠정)다.
- 이 스크립트는 커밋·푸시·배포를 하지 않는다. 워크플로 초안은 `docs/126a-sync-tft-meta.workflow.yml`(설치 위치 `.github/workflows/sync-tft-meta.yml`)에 있다 — 연결된 GitHub App 에 `workflows` 권한이 없어 이 PR 은 `.github/workflows/**` 를 직접 커밋하지 못했다. 수동 `workflow_dispatch`(+주석 처리된 cron 초안)로만 돌고, 변경이 있으면 **Draft PR 초안만** 만든다.

## 미확인·가정 (`meta.audit.unverified`)

- `augment_patch=19.1` 유지(19.2 증강 등급 판정 출처 없음).
- `star_source=default-2star`: OP.GG 는 3성만 표시 — 3성 미표시 유닛은 최종 보드 관례상 2성으로 기록.
- `pos`/`pos_estimated`: 기존 허브 배치 보존(출처 미확인 칸은 `pos_estimated=true`).
- `items`: 허브 편집 목록 보존(OP.GG 표시에는 `펜타킬 상징` 같은 상징 엠블럼이 섞여 있어 덮어쓰지 않음).
- `qiyana`: OP.GG `무법자 키아나 리롤` 과 로스터 4/8 일치(`low`) — 로컬 `True Damage 키아나 리롤` 변형이라 OP.GG 수치를 잠정 적용. `traits_meta[*].provisional=true`.
- (133-A) 시너지 개수 `traits_meta[].count` 는 매칭된 OP.GG 조합 특성 표기에서 가져온 값 — 조합에 없는 `qiyana` 일류 비트 · `viego` 안무가는 `count=null`(짧은 라벨은 이름 폴백). 시너지 매핑·연동 명세는 `docs/133a-tft-trait-ssot.md`.
