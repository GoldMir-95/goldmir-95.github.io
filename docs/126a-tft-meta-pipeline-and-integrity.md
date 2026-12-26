# 126-A — TFT 실시간 메타 자동 갱신 파이프라인 · 이미지/데이터 무결성 교정

- 작업: Issue #32 · 126차 보드(2026-12-26 12:42 KST) 피클 담당 `126-A`
- 기준: `source` `708c247ad3f76f476188f8ddbeed1e8ec2dde6e8` (PR #237 2차 통합 배포본)
- 브랜치: `feat/126a-tft-meta-pipeline-and-integrity`
- 원칙: Draft PR 까지만. 병합·운영 배포 없음. `dist/**` 커밋 없음.

---

## 1. 한 줄 요약

| 항목 | 결과 |
|---|---|
| 파이프라인 | `scripts/sync_tft_meta.py` 신규 — Data Dragon 16.24.1 + OP.GG TFT 추천 조합 공개 HTML 수집·정규화 → `data/tft/meta.json` → 허브 `#tft-data` |
| 워크플로 | 초안 `docs/126a-sync-tft-meta.workflow.yml` (설치 위치 `.github/workflows/sync-tft-meta.yml`) — 수동 `workflow_dispatch`만, cron 은 주석(하루 4회 제안), 변경 시 **Draft PR 초안만** 생성. 연결된 GitHub App 에 `workflows` 권한이 없어 `.github/workflows/**` 는 이 PR 에서 직접 커밋하지 못함(웹에서 한 번 복사 설치 필요) |
| 최신 기준 동기화 | `patch_version 19.2` · `updated_at 2026-12-26 (KST)` · `meta_checked 2026-12-26` · `sample_boards` 11개 · 4대 지표 전 덱 갱신 |
| `3 케일 패스트 8` 3번째 유닛 `스` 깨진 이미지 | 원인 = TFT 전용 유닛 **스미치(Smeech)** 가 `img/champion/` 에 없음(HTTP 403). **`img/tft-champion/DA_Smeech19.png`**(HTTP 200)로 교정 |
| 아이콘 전수 검사 | 유닛 55 URL(일반 챔피언 52 + tft-champion 3) · 아이템 44 URL = **99 URL 실측 200 OK 99 · 깨짐 0** |
| `1등(승률)` 누락 | 원인 = 허브 `stats` 스키마에 `win` 자체가 없었음(코드는 `d.stats.win ?` 일 때만 렌더). OP.GG `승률`(1등 확률)로 11덱 100% 채움 — 이제 행에도 4개 지표가 나온다 |
| `cost`/`star` | `cost` 88/88(Data Dragon 공식, 스미치만 7코스트) · `star` 88/88(OP.GG 3성 표시 → 3, 그 외 관례상 2) |
| 4×7 보드 | 좌표 중복 0 · 범위 이탈 0 · 유닛명/좌표 불일치 0 (88유닛 전수) |
| 회귀 테스트 | `tests/126a/test_126a_tft_meta_and_images.py` 19개 |

---

## 2. 원인 규명 — `3 케일 패스트 8` 3번째 유닛 `스` 깨진 이미지

**증상**: 덱 목록 3번째 행 `케일 패스트 8` 의 핵심 유닛 3번째 타일이 초상화 없이 글자 `스` 만 보였다.

**추적**

1. 해당 유닛은 `스미치` — 데이터상 `c = cid = "Smeech"`.
2. `champIco(name, cid, cls)` 는 `NO_DD = { 'Smeech': 1, 'Kobuko': 1, 'Alune': 1 }` 에 걸려 `img/champion/Smeech.png` 를 시도하지 않고 곧바로 `NXS.portrait()` 글자 타일(`스`)로 떨어진다.
3. 왜 `NO_DD` 인가: Data Dragon 일반 챔피언 목록(`cdn/16.24.1/data/ko_KR/champion.json`, 505명)에 없다. `img/champion/Smeech.png` 를 직접 요청하면 **HTTP 403**(존재하지 않는 파일은 404 가 아니라 403).
4. 이 유닛은 LoL 챔피언이 아니라 **세트 19 프리미엄(7코스트) TFT 전용 유닛**이다. Data Dragon 의 **`data/ko_KR/tft-champion.json`**(94종)에 `DA_Smeech19` (`name: 스미치`, `cost 7`, `tier 5`, `image.group: tft-champion`, `image.icon: DA_Smeech19.png`)로 존재하고, `cdn/16.24.1/img/tft-champion/DA_Smeech19.png` 는 **HTTP 200** 이다.
5. 같은 원인의 유닛: `알룬(Alune)` — 말자하·아리 덱에 등장, `DA_Alune19.png`(200). `코부코(Kobuko)` — 이번 11덱에는 없지만 `DA_Kobuko19.png`(200). 3종 모두 `img/champion/` 은 403, `img/tft-champion/` 은 200.

**수정** (`site/extra/tft/index.html` `champIco`)

```js
var NO_DD = { 'Smeech': 1, 'Kobuko': 1, 'Alune': 1 }; /* champion/ 에 초상화가 없는 TFT 전용 유닛 */
var TFT_CDN = DD.replace('/img/champion/', '/img/tft-champion/');
var TFT_ONLY = { 'Smeech': 'DA_Smeech19', 'Alune': 'DA_Alune19', 'Kobuko': 'DA_Kobuko19' };
function champIco(name, cid, cls) {
  var src = '';
  if (cid && TFT_ONLY[cid]) src = TFT_CDN + TFT_ONLY[cid] + '.png';   // TFT 전용 → 공식 tft-champion 아이콘
  else if (cid && !NO_DD[cid]) src = DD + cid + '.png';               // 일반 챔피언 → 기존 champion 초상
  ...
```

- `TFT_ONLY` 를 `NO_DD` 보다 먼저 검사한다. 이미지 로드 실패 시 기존 `data-fb` → `NXS.autoFail` 글자 타일 폴백은 그대로 남는다.
- `portraitsNote` 문구도 사실에 맞게 수정: "TFT 전용 유닛(스미치·알룬·코부코)은 Data Dragon tft-champion 아이콘을 쓰고, 공식 아이콘이 없는 유닛만 글자 배지".
- 결과: `3 케일 패스트 8` 3번째 유닛 스미치 → `.../img/tft-champion/DA_Smeech19.png`(200). `알룬` 도 같음.

---

## 3. 아이콘 URL 전수 조사 (실측 HTTP)

`python3 scripts/sync_tft_meta.py --audit-links --write` 실행 결과 → `data/tft/sources/link_audit_2026-12-26.json`

| 분류 | URL 수 | 200 OK | 깨짐 |
|---|---:|---:|---:|
| 일반 챔피언 초상 `img/champion/<cid>.png` (덱 11종 88유닛 중) | 52 | 52 | 0 |
| TFT 전용 `img/tft-champion/<icon>.png` | 3 | 3 | 0 |
| 아이템 `img/tft-item/<id>.png` (`itemImages` 44종: 완성템 36 + 재료 8) | 44 | 44 | 0 |
| **합계(중복 제거)** | **99** | **99** | **0** |

- 수정 전 실측: 덱에 쓰인 챔피언 `cid` 54개 중 `Alune`·`Smeech` 2개가 **403** (다른 52개는 200). 즉 깨진 매핑은 이 2개뿐이었고 둘 다 교정됐다.
- 아이템: `itemImages` 44개 id 모두 Data Dragon `tft-item.json` 에 있고 **id↔한국어 이름이 정확히 일치**(불일치 0). 44 URL 모두 200.
- 시너지(특성): 허브는 특성 아이콘 URL 을 쓰지 않는다 — 텍스트 태그(`tchips <i>`)만 렌더. 시너지 아이콘 매핑 0건(= 깨진 시너지 아이콘 0건). `tft-trait` 류 문자열이 페이지에 없음을 테스트로 고정.
- 재발 방지: `tests/126a` 가 `meta` 의 모든 유닛 `icon` + `itemImages` 44개 URL 이 `link_audit` 실측 200 목록에 있는지, `TFT_ONLY` 라우팅이 `NO_DD` 보다 먼저인지 검사한다. 링크 검사는 실네트워크가 필요해 캐시된 `link_audit_*.json` 으로 검증한다(CI 안정).

---

## 4. 데이터 측 원인과 보강

### 4-1. `1등(승률)` 누락 — 테이블 헤더 4개 vs 행 3개

- **원인**: 허브 `#tft-data` 의 `stats` 는 `{avg, top4, pick, games}` 뿐이고 **`win` 키가 아예 없었다**. 렌더 코드는 `d.stats.win ? '<span class="dk-stat dk-win">…1등…' : ''` 로, 값이 없으면 열을 그리지 않는다(날조 금지 가드, `tests/126b_tft` 가 `d.stats.win ?` 존재를 고정). 정렬(`state.sort === 'win'`)과 상세 모달 `1등 확률` 도 같은 이유로 비어 있었다.
- **출처 확인**: OP.GG TFT 추천 조합 카드는 조합마다 `평균 순위 · 픽률 · 승률 · 순방률 · 게임 수` 를 공개한다 — `승률` 이 곧 1등 확률(OP.GG 도움말: "승률(1위를 차지한 게임의 비율)"). 45개 조합 전부 파싱했다.
- **보강**: 11덱 전부 OP.GG 조합과 매칭해 `avg/top4/pick/win/games` 를 **2026-12-26 동기화 값**으로 갱신, `stats.win` 을 채웠다. 하드코딩한 가짜 숫자는 없다.
- 이제 허브 행은 `평균 등수 · 순방 · 1등 · 픽률` 4개를 모두 그린다(예: 애쉬 `4.17 · 58.0% · 9.28% · 0.23%`).
- `stats.games` 표본 표기도 `"19.2 메타 집계"` → `"122,381판"`(OP.GG 게임 수)로 구체화.

### 4-2. 동기화 결과 (2026-12-26 · OP.GG TFT 추천 조합 45개 중 매칭)

| 덱 id | 이름 | 티어 | 평균 | 순방률 | 1등(승률) | 픽률 | 표본 | 매칭 OP.GG 조합 | 로스터 | 신뢰도 |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| ashe | 전쟁기계 애쉬 리롤 | S→S | 4.17 | 58.01% | 9.28% | 0.23% | 122,381 | 전쟁기계 애쉬 리롤 | 8/8 | high |
| jhin | 클래식 진 | S→S | 4.29 | 53.66% | 14.67% | 0.55% | 293,942 | 클래식 진 빠른 레벨업 | 8/8 | high |
| kayle | 케일 패스트 8 | S→S | 4.29 | 55.23% | 9.11% | 0.37% | 198,986 | 신속타격대 케일 빠른 레벨업 | 9/9 | high |
| qiyana | True Damage 키아나 리롤 | S→S | 4.22 | 55.83% | 13.31% | 0.49% | 260,326 | 무법자 키아나 리롤 | 4/8 | **low** |
| morde | 펜타킬 모데카이저 패스트 8 | S→A | 4.35 | 53.47% | 10.36% | 0.04% | 23,535 | 펜타킬 케일 빠른 레벨업 | 8/9 | high |
| draven | 일류 비트 드레이븐 리롤 | A→S | 4.26 | 53.45% | 16.01% | 0.55% | 296,162 | 일류 비트 드레이븐/카이사 리롤 | 7/7 | high |
| jax | 잭스 슬로우 롤 | A→A | 4.35 | 52.30% | 17.00% | 0.45% | 242,280 | 경호대 잭스 리롤 | 8/8 | high |
| viego | 학살자 비에고 리롤 | A→A | 4.34 | 52.77% | 11.77% | 0.12% | 63,811 | 학살자 비에고 리롤 | 7/8 | high |
| malzahar | 신동 말자하 | A→A | 4.37 | 51.91% | 12.82% | 0.16% | 88,112 | 신동 말자하 리롤 | 7/7 | high |
| ahri | 아리 패스트 8 | A→A | 4.76 | 45.00% | 9.15% | 0.10% | 54,659 | 안무가 아리 빠른 레벨업 | 8/8 | high |
| vayne | 베인 패스트 8 | A→A | 4.47 | 51.89% | 9.14% | 0.39% | 208,927 | 전쟁기계 베인 빠른 레벨업 | 8/8 | high |

- 매칭 규칙: 로컬 유닛 ↔ OP.GG 조합 유닛의 Jaccard + 캐리 일치 → `high`(≥0.75·캐리 포함) / `medium`(≥0.5) / `low`. 동점은 표본(게임 수)이 큰 쪽.
- 10덱 `high`, **qiyana 만 `low`** — 로컬 `True Damage 키아나 리롤` 은 별도 변형(로스터 4/8 일치, 기존 `guide.verification` 에도 "로컬 True Damage 변형 유지" 기록). OP.GG `무법자 키아나 리롤` 수치를 **잠정 적용**하고 `data/tft/meta.json` `audit.unverified` 에 남겼다. 교체 여부는 부모 판단.
- `tier` 는 `avg_place < 4.30 → S` 규칙(2026-12-20 스냅샷과 같은 규칙)으로 재계산해 `S 5 · A 6` 을 유지했다: draven A→S, morde S→A.
- `ahri`(4.40→4.76)·`morde`(4.28→4.35) 등 수치 변동은 OP.GG 현재 집계 반영 결과다(로컬 로스터와 8/8·8/9 일치).
- 허브 표시 확인일도 2026-12-20 → **2026-12-26**: `patch.checked` · `guide.checked` · 탭바 메타 · OG/본문 확인일 · 상세 모달 출처 · `data/apps.json tft.updated` · `data/tool-pages.json tft-item-combiner.updated` · `data/patch-pipeline.json games.tft.checked_at` · `분석 보드 3,449,663 → 4,272,632개`(OP.GG 페이지 "분석한 소환사 보드").

### 4-3. `cost` · `star` · `items`

| 필드 | 2026-12-20 | 2026-12-26 |
|---|---|---|
| `cost` | 0/88 (없음) | **88/88** — Data Dragon `tft-champion.json` 의 `cost`(공식). 1~5 + 7코스트 스미치(세트 19 공식 7코스트 4종: 스미치·라칸·소나·내셔 남작) |
| `star` | 23/88 (3성만) | **88/88** — OP.GG `★★★` 표시 → 3(`star_source=opgg-3star`), 그 외 최종 보드 관례상 2(`default-2star`). `malzahar` 는 OP.GG 기준 아무무도 3성 추가 |
| `items` | 88/88(빈 배열 허용, 최대 3) | 88/88 유지 — 덱마다 최대 3개, `itemAlt`·`note` 보존. OP.GG 표시에는 `펜타킬 상징` 같은 **상징 엠블럼**이 섞여 있어 덮어쓰지 않았다 |
| `win_rate` | 0/11 | **11/11** |

### 4-4. 4×7 배치 보드

`sample_boards` 11개 · 유닛 88명 전수 검사: 좌표 중복 0 · 범위(0~3행, 0~6열) 이탈 0 · `pos` 문자열과 `row/col` 불일치 0 · 덱 구성원에 없는 유닛 0 · 보드 유닛 수 ≠ 덱 pos 유닛 수 0. 기존 `pos` 는 그대로 보존(출처 미확인 칸은 `pos_estimated: true` 유지, `meta.audit.unverified` 에 기록).

---

## 5. 파이프라인 설계 — `scripts/sync_tft_meta.py`

```
Data Dragon 16.24.1 (ko_KR)                     OP.GG TFT 추천 조합 (공개 HTML)
 tft-champion.json (94종: cost·tier·icon)        조합 45개 · 평균 순위/픽률/승률/순방률/게임 수
 champion.json (일반 챔피언 505 id)              3성(★★★) · 유닛 · 특성 · 분석한 소환사 보드 수
 tft-item.json (id↔한국어 이름)                          │
        └──────────────┬──────────────────────────────────┘
                       ▼
        scripts/sync_tft_meta.py  (표준 라이브러리만)
          · parse_opgg()  → 조합 정규화 (units·star3·items·traits·stats)
          · normalize_ddragon() → 챔피언/아이템 발췌
          · match_deck()  → 덱↔조합 매칭 (Jaccard + 캐리 일치 → high/medium/low)
          · build_snapshot() → data/tft/meta.json
          · apply_to_hub()   → site/extra/tft/index.html #tft-data + 확인일 문자열
          · validate()       → 오프라인 일관성 검사(--check)
                       │
     ┌─────────────────┼────────────────────────────┐
     ▼                 ▼                            ▼
 data/tft/meta.json   data/tft/sources/* 캐시     site/extra/tft/index.html (#tft-data)
```

- **폴백**: 라이브 실패(또는 `--offline`) → `data/tft/sources/` 캐시(`ddragon_16.24.1.json` · `opgg_comps_2026-12-26.json`). 캐시도 없으면 종료 코드 2.
- **날조 금지**: 매칭 실패 덱은 기존 값 보존 + `win_rate: null` + `audit.unverified` 기록(이번엔 해당 0건).
- **멱등**: 같은 캐시로 다시 정규화하면 같은 스냅샷(`tests/126a` 가 확인).
- **검증기(`--check`)**: 스키마·4대 지표·허용 cost·star 1~3·items ≤3·보드 좌표·유닛 아이콘 라우팅·허브 표시 문자열/확인일 일치. `tests/126a` 가 일부러 값을 망가뜨린 사본으로 검증기가 실제로 잡아내는지도 확인한다.
- **덮지 않는 것(문서화)**: 증강 20종 등급·`augment_patch`(19.1 유지) · 유닛 `pos` · 아이템 편집 목록.

### 워크플로 초안 — `docs/126a-sync-tft-meta.workflow.yml` → 설치할 위치 `.github/workflows/sync-tft-meta.yml`

> 연결된 GitHub App 에 `workflows` 권한이 없어 `.github/workflows/**` 커밋 push 가 거절됩니다(`refusing to allow a GitHub App to create or update workflow ... without workflows permission`, contents API 도 403). 그래서 초안 본문을 `docs/126a-sync-tft-meta.workflow.yml` 에 두었습니다. GitHub 웹에서 `.github/workflows/sync-tft-meta.yml` 새 파일을 만들어 이 내용을 그대로 붙여넣으면 됩니다.

| 안전장치 | 내용 |
|---|---|
| 실행 | `workflow_dispatch` 만 기본. `mode=check`(읽기 전용 오프라인 검증 + 126a 테스트) / `mode=sync`(라이브 수집 → `--write --update-hub` → `--audit-links --write` → `--check` → build/check_build/run_js_tests/pytest) |
| cron | **주석 처리된 초안**: `"0 21,3,9,15 * * *"` (06·12·18·00 KST, 하루 3~4회). 사용자 승인 후 주석 해제 |
| 병합·배포 | 없음. 변경이 있으면 `auto/tft-meta-<UTC시각>` 브랜치 + **Draft PR 초안만** 생성(`gh pr create --draft --base source`). `deploy-pages.yml` 은 `source` push 때만 배포하므로 이 브랜치로는 배포되지 않는다 |
| 권한 | 최상위 `contents: read` / `check` job 읽기 전용 / `sync` job 만 `contents: write · pull-requests: write` |
| dist | `git add` 목록에 `dist/**` 없음(배포 산출물 커밋 금지) |
| 동시성 | `concurrency: sync-tft-meta` |

---

## 6. 미확인·가정 (명시)

1. **`augment_patch` = 19.1 유지** — 지시는 "최신 패치 19.2 통일"이었으나, 증강 20종 S/A 등급은 19.1 편집 판단이고 130-B 결론대로 19.2 등급을 판정할 공개 출처가 없다. 19.2 공식 패치 노트에서 `복제 생성` 등 증강 조정이 확인돼 19.1 등급을 그대로 "19.2 기준"이라 표기하지 않았다. `data/tft/meta.json` 의 `augment_patch: "19.1"` + `augment_patch_note` + `audit.unverified` 에 기록. 허브 문구 `증강 19.1 기준` 도 그대로다. → 19.2 등급 재판정은 후속(별도 출처 확보 후).
2. **`star` 2성 기본값** — OP.GG 는 3성만 표시. 3성 미표시 유닛은 최종 보드 관례상 2성(`default-2star`)으로 100% 채웠다. 출처 기반 값은 3성뿐이다.
3. **qiyana 통계** — `low` 매칭(로스터 4/8). 로컬 True Damage 변형과 OP.GG 무법자 키아나가 다르다.
4. **`pos`** — 기존 허브 배치 보존(출처 미확인 칸 `pos_estimated=true`).
5. **`items`** — 허브 편집 목록 보존(OP.GG 의 상징 엠블럼 제외).
6. **`tier`** — `avg_place < 4.30 → S` 데이터 규칙으로 재계산(S 5 · A 6 유지). 편집 티어가 아니라 규칙 기반임.
7. `opgg.patch_label` 은 `19.2b`(OP.GG 페이지 표기) — 허브 `patch_version` 은 지시대로 `19.2` 유지(19.2b 는 19.2 미드패치).

---

## 7. 변경 파일

| 파일 | 내용 |
|---|---|
| `scripts/sync_tft_meta.py` (신규) | 파이프라인 본체(`--write`·`--update-hub`·`--audit-links`·`--offline`·`--check`·`--json`) |
| `docs/126a-sync-tft-meta.workflow.yml` (신규) | 워크플로 초안 원문 — `.github/workflows/sync-tft-meta.yml` 로 복사 설치(App `workflows` 권한 부재로 .github 경로 직접 커밋 불가) |
| `data/tft/meta.json` (신규) | 정규화 스냅샷(SSOT) |
| `data/tft/sources/*.json` (신규 3) | ddragon 캐시 · OP.GG 조합 스냅샷 · link_audit 실측 |
| `data/tft/README.md` (신규) | 스키마·값 규칙·실행법·미확인 목록 |
| `docs/126a-tft-meta-pipeline-and-integrity.md` (신규) | 이 문서 |
| `site/extra/tft/index.html` | `champIco` TFT_ONLY(tft-champion) 라우팅 · `portraitsNote` · `#tft-data`(4지표·win·cost·star·확인일) · 확인일 문자열(21곳 + `12월 20일`→`26일`) · `분석 보드` 수 |
| `data/apps.json` | `tft.updated` 12-20 → 12-26 |
| `data/tool-pages.json` | `tft-item-combiner.updated` 12-23 → 12-26 (094-B: 패치 확인일보다 과거 금지) |
| `data/patch-pipeline.json` | `games.tft.checked_at` 12-20 → 12-26 |
| `tests/126a/test_126a_tft_meta_and_images.py` (신규) | 회귀 테스트 19개 |
| `tests/041/tft192/tft192.test.js` · `tests/073b` · `tests/087b` · `tests/verify_tft_m1a.py` · `tests/run_js_tests.py` | 스냅샷 값 갱신(확인일·애쉬 4.17/58.0·중앙값 4.34/53.4·분면 그룹·`stats.games` 표기) |
| `tests/123a` · `tests/128a` · `docs/123a-*.md` · `docs/128a-*.md` | TFT 기준일 12-26 반영(스냅샷 재생성, 128a stale 경계 01-08→01-10) |

`dist/**` 는 커밋하지 않았다.

---

## 8. 검증 (로컬, 2026-12-26)

| 검증 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | rc 0 |
| `python3 scripts/check_build.py` | 콘텐츠 123 · HTML 162 · 오류 0 · 경고 0 |
| `python3 tests/run_js_tests.py` | rc 0 (045-C tft updated 기대값 12-26 갱신 후) |
| `pytest tests/126a` | **19 passed** |
| `pytest tests/123a tests/128a tests/094b tests/126b_tft` | 전부 passed |
| `python3 scripts/sync_tft_meta.py --check` | OK — 오류 0건 |
| `python3 scripts/sync_tft_meta.py --offline --json` | ok · drift 0 · problems 0 |
| `python3 scripts/sync_tft_meta.py --audit-links` (실측) | 99 URL · 200 OK 99 · 깨짐 0 |
| `four_games_integrity_audit.py --as-of "2026-12-26 13:30"` | error 0 · warn 7(augFit — 이 브랜치 기존값) · info 3 |
| `patch_pipeline_check.py --as-of "2026-12-26 13:30"` | error 0 · warn 9(augFit 등 기존) · info 4 |
| `tests/065` · `tests/066` (script) | rc 0 |
| `tests/126_130b` (script) | 15/15 |

- `node` 가 이 작업 환경에 없어 node 기반 스크립트(069b·070b·071b·072b·073b·verify_tft_m1a·041/tft192.test.js)는 실행하지 못했다. 기대값(날짜·4.17/58.0·중앙값 4.34/53.4·분면·`stats.games` 형식)은 갱신해 뒀다.
- 기존 실패 2건은 이번 변경과 무관(기준 `source` 에서도 실패): `tests/091b` 도구 3종 완전일치(PR #238 이 수정), `tests/087b` "탭 라벨 20종" 표기(탭이 이미 `증강 19.1 기준`).

---

## 9. PR #238 · #239 와의 관계 / 겹침

`git merge-tree --write-tree HEAD <PR 브랜치>` 로 병합 시뮬레이션(둘 다 `source 708c247` 기준).

| PR | 파일 | 결과 |
|---|---|---|
| **#238** (`fix/130b-backlog-audit-and-fixes`) | `site/extra/tft/index.html`(#238: `augFit` 4항목 / 이 PR: `champIco` TFT_ONLY 라우팅·`#tft-data` 4지표·win·cost·star·확인일) | 자동 병합 |
| | `data/apps.json` (#238: lol·arc-raiders / 이 PR: tft) | 자동 병합 |
| | `tests/123a` · `tests/128a` · `docs/128a-*.md` | 자동 병합(줄이 다름). 단, 양쪽 변경이 합쳐진 스냅샷으로 재생성 필요: #238 augFit 5→4(warn 7→0) + 이 PR TFT 기준일 12-26 |
| | `docs/123a-four-core-games-sync-and-audit.md` | **충돌 1** — 둘 다 `<!-- 123A-AUDIT -->` JSON 스냅샷(summary.warnings·counts.augFit·games.tft)을 수정. 해결: #238 변경을 합친 상태에서 `python3 scripts/four_games_integrity_audit.py --as-of "2026-12-26 02:35" --json` 재실행 출력으로 스냅샷 교체 |
| | `tests/run_js_tests.py` | **충돌 1** — 045-C `apps.json updated` 튜플의 같은 줄(#238: arc-raiders 12-22 / 이 PR: tft 12-26). 해결: 두 값을 모두 반영(`("tft","2026-12-26"), ("arc-raiders","2026-12-22")`) |
| **#239** (`feat/ux-polish-12-26`) | `site/extra/tft/index.html`(renderCompPickers 부근) · `nexa-image-system.js` · CSS | **충돌 0** |

- 이 PR 은 UI/레이아웃(히어로·컨트롤 바·아코디언·배치 보드 CSS/HTML)을 건드리지 않았다.
- 유일한 UI 인접 변경은 `champIco` 의 TFT 전용 유닛 아이콘 라우팅(3줄)과 `portraitsNote` 문구다.

---

## 10. 후속 제안 (이번 PR 미반영)

1. **증강 19.2 등급 재판정** — OP.GG 증강체 티어 페이지 등 출처를 정해 20종 S/A 를 다시 매기고 `augment_patch` 를 19.2 로 올린다.
2. **qiyana 덱 정체성 결정** — 로컬 True Damage 변형 유지 vs OP.GG 무법자 키아나로 교체(부모 판단). 로스터·아이템·증강이 함께 바뀐다.
3. **워크플로 설치·cron 승인** — `docs/126a-sync-tft-meta.workflow.yml` 을 `.github/workflows/sync-tft-meta.yml` 로 옮긴 뒤, cron 주석을 풀어 하루 4회 Draft PR 초안을 받을지 결정.
4. **아이템 아이콘도 tft-item 공식 아이콘 유지** — 문제 없음. OP.GG 조합의 상징 엠블럼까지 아이템으로 넣을지는 별도 판단.
