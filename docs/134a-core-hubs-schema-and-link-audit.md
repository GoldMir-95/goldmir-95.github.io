# 134-A — 3대 주력 허브 데이터 스키마·출처 통일 & 외부 링크 전수 감사

- 작업: NEXA `134-A` (피클 담당 · GitHub Issue #32, 133차 지시 보드 §4)
- 기준 `source`: `930bd9cfea372f5a0b985f8c64add3ac06e0a17f` (2026-12-26 14:36 KST 통합 배포본)
- 작업 브랜치: `feat/134a-core-hubs-schema-and-link-audit`
- 실측 시각: 2026-12-26 15:49 KST · 대상: **TFT · 실버 팰리스 · LoL 증바람**
- 산출물
  - 스키마 `data/schemas/core-hub-meta.schema.json`
  - 감사 스크립트 `scripts/audit_core_hub_links.py` (링크 실측 + 메타 표준 레코드 투영)
  - 실측 스냅샷 `reports/134a-core-hub-link-audit.json`
  - 회귀 테스트 `tests/134a/test_134a_core_hubs_schema_and_links.py`
  - 이 문서 `docs/134a-core-hubs-schema-and-link-audit.md`
- 무수정 원칙: HTML/CSS·기존 데이터 파일은 **한 글자도 고치지 않았다**. PR #248(`data/tft/meta.json`·`data/tft/sources/*`·`scripts/sync_tft_meta.py` 등), PR #249(`site/extra/tft/index.html`·`nexa-132b.css` 등), 진행 중 133-C(`tests/133c/`·`docs/133c-*`), `dist/**`, `CHANGELOG.md`, `HANDOFF.md` 모두 무수정.

---

## 0. 요약 (5줄)

1. 3대 허브의 흩어진 메타데이터(확인일·버전·출처)를 하나의 표준 레코드 **`core-hub-meta v1.0`** (`data/schemas/core-hub-meta.schema.json`)로 정의하고, `scripts/audit_core_hub_links.py --meta` 로 각 허브 원본을 투영했다 — TFT(`19.2` · `2026-12-26` · 출처 5) · 실버 팰리스(`1.0` · `2026-12-15` · 출처 35) · LoL 증바람(`26.24` · `2026-12-15` · 출처 6), **3허브 모두 스키마 통과**.
2. 전수 조사에서 불일치 12건을 정리했다. 핵심은 ① 확인일 필드명이 `checked_at` / `meta_checked` / `verified_at` / `dataChecked.date` 4종으로 갈림 ② 실버 팰리스 `attributes.json`·`facts.json`의 `checked_at` 누락·`meta.json`의 `sources` 누락 ③ 실버 팰리스 날짜가 4갈래(`2026-12-15` / `12-16` / `12-26`) ④ 실버 팰리스만 `data/patch-pipeline.json` 미등재 ⑤ LoL 가이드 JSON의 `game: null`.
3. 외부 링크 전수 실측(실제 HTTP GET): 3대 허브 데이터·허브 페이지·허브 가이드에서 **고유 URL 450개**(중복 제거) — **200 OK 436** · 리다이렉트→200 1(GitHub 로그인) · Cloudflare 봇 차단 6 · DDragon 디렉터리 접두사 403 7(정상 base) · **깨진 링크 0** · 5xx 0 · 타임아웃 0 · 잘못된 URL 0.
4. 봇 차단 6건은 `cf-mitigated: challenge` 헤더와 `Just a moment...` 본문으로 확인했고, 이 중 `jeungba.gg/augments/` 는 **실브라우저(Chrome)에서 정상 렌더**됨을 확인했다(깨진 링크 아님). DDragon 403 7건은 디렉터리 목록 비공개(S3 `AccessDenied`)일 뿐 개별 이미지 URL 357건은 전부 200 OK다.
5. **진짜 깨진 링크 0건 → 수정할 링크 없음.** 회귀 테스트 `tests/134a/` 는 네트워크 없이 스키마 정합성 · 날짜 `YYYY-MM-DD` · 출처 URL 형식 · 감사 스크립트 드라이런/분류 로직을 고정한다.

---

## 1. 3대 허브 메타데이터 현황 (전수 조사)

### 1.1 TFT — `data/tft/` (SSOT `data/tft/meta.json`)

| 파일·경로 | 확인일 | 버전 | 출처 |
|---|---|---|---|
| `data/tft/meta.json` | `meta_checked: "2026-12-26"`, `meta_checked_before: "2026-12-20"`, `updated_at: "2026-12-26T13:20:08+09:00"`, `updated_at_kst: "2026-12-26 13:20 KST"` | `patch_version: "19.2"`, `patch_since: "2026-12-15"`, `augment_patch: "19.1"`(+note), `ddragon_version: "16.24.1"` | `opgg.url`, `decks[].stats_source.url`(11덱 모두 OP.GG), `ddragon.{champion_base,tft_champion_base,tft_item_base}`, `audit.icon_urls.link_audit_file`(로컬 경로) |
| `data/tft/meta.json` → `decks[11]` | `guide_checked: "2026-12-26"`, `stats_source.fetched_at` (ISO) | `opgg.patch_label: "19.2b"`, `opgg.analyzed_boards: 4272632`, `opgg.comps_parsed: 45` | `stats_source{provider:"op.gg", url, comp_id, match{roster_overlap, jaccard, confidence, provisional}}` |
| `data/tft/meta.json` → `audit.icon_urls` | `checked_at: "2026-12-26T13:20:38+09:00"` | `total: 99 · ok: 99 · broken: 0` (`link_audit_2026-12-26.json`) | `synergy_icons: "없음 — 특성은 텍스트 태그(tchips)로만 표시"` |
| `site/extra/tft/index.html` → `#tft-data.patch` | `checked: "2026-12-26"` | `currentVersion: "19.2"`, `sampleVersion: "19.2"`, `since: "2026-12-15"` | HTML `gd-src`: "메타 집계 원본"(op.gg) · "TFT 공식 업데이트"(teamfighttactics.leagueoflegends.com) |
| `data/patch-pipeline.json` → `games.tft` | `checked_at: "2026-12-26"` · `stale_after_days: 14` | `version: "19.2"`, `next_patch: "19.3"` (2027-01-07) | `source_url`: teamfighttactics en-us 패치 19.2 노트 |
| `data/apps.json` → `apps.tft.updated` | `2026-12-26` | — | — |

- 파일 구성: `meta.json` · `README.md` · `sources/{ddragon_16.24.1.json, opgg_comps_2026-12-26.json, link_audit_2026-12-26.json}` · `site/extra/tft/index.html` (6개 파일 + `patch-pipeline` source_url).
- TFT는 **확인일(`meta_checked`)=허브 확인일(`#tft-data.patch.checked`)=레지스트리(`checked_at`)=apps(`updated`) 모두 `2026-12-26` 으로 정합**하다.
- `augment_patch 19.1` 은 `patch_version 19.2` 와 의도적으로 다르다(19.2 증강 등급 판정 출처 없음 · `augment_patch_note` 에 명시).
- `ddragon_version 16.24.1` 은 Riot Data Dragon 클라이언트/CDN 버전으로 TFT 패치 번호(`19.2`)와 다른 체계다.
- ⚠️ PR #248(`133-A`)은 `data/tft/meta.json` 에 `traits_meta`(시너지 21종) 를 추가하고 아이콘 URL 을 99→120개로 늘린다(미병합). 이 문서·스냅샷은 기준 `source`(`930bd9cf`) 상태다.

### 1.2 실버 팰리스 — `data/game-data/silver-palace/` (SSOT 7개 JSON)

| 파일 | 확인일 | 버전 | 출처 |
|---|---|---|---|
| `meta.json` | `checked_at: "2026-12-15"` | `game_version: "1.0"`, `schema: 1`(숫자) | **없음**(`notes` 만 있음) |
| `characters.json` | `checked_at: "2026-12-15"` | — | `source: "https://silverpalace.elementagames.com/ko-kr/roles"` |
| `bosses.json` | `checked_at: "2026-12-15"` | — | `source: "https://silverpalacegame.wiki/guides/boss-guide-silver-palace/"` |
| `attributes.json` | **없음** | — | `source` (위와 같은 위키 보스 가이드) |
| `missions.json` | `verified_at: "2026-12-15"` (상위) · `rows[52]` 각 `verified_at` (48건 `12-15` · 4건 `12-16`), 각 `game_version: "1.0"`, `status: "published"` | — | 상위 `source` 없음 · `rows[52].source_url` (고유 22개) |
| `puzzle-guides.json` | `verified_at: "2026-12-26"`, `updated_at: "2026-12-26"` | `schema_version: "1.0.0"`, `game: "silver-palace"` | `sources[14]` 각 `{id, name, url, kind, checked_at: "2026-12-26"}` · `guides[6].source_urls[]` |
| `facts.json` | **없음** | — | **없음**(`note` 만, 계산값) |

| 교차 위치 | 기준일·버전 | 비고 |
|---|---|---|
| `site/extra/silver-palace/index.html` | 문구 `"KR · 2026-12-16 기준"` (탭바) · `"공식 1.0 자료 확인 2026-12-16"` (푸터) | 사람용 문구만 있고 `#…-data` 같은 기계 판독 인라인 메타 없음 |
| `data/apps.json` → `apps["silver-palace"]` | `updated: "2026-12-16"`, `since: "2026-12-14"` | `meta.json`의 `2026-12-15` 와 다름 |
| `data/patch-pipeline.json` | **미등재** | 3대 허브 중 실버 팰리스만 없음 |

- `missions.rows` 의 `verified_at: "2026-12-16"` 4건은 게이트 보스 4종(`gate-dolbi-bombardment`, `gate-external-challenge`, `gate-dying-lantern`, `gate-fugitive-scheme`)으로, `silverpalace.life` 적 DB를 12-16에 다시 확인한 행이다.
- `puzzle-guides.json` 은 121-A 확장 자료로 `verified_at`·`sources[14]` 가 `2026-12-26` 이다(기존 52행 `missions.json` 은 보존).

### 1.3 LoL 증바람 — `site/extra/lol/index.html` `#lol-data` + `data/guides/lol-aram-mayhem-augment-guide.json`

| 위치 | 확인일 | 버전 | 출처 |
|---|---|---|---|
| `#lol-data.dataChecked` | `date: "2026-12-15"` | `patch: "26.24"` | `sources[3]` `{name, url}` — 증바GG · ARAM Mayhem · LoL Wiki (checked_at 없음) |
| `#lol-data` 최상위 | — | `version: "16.24.1"`(DDragon), `cdn: ".../cdn/16.24.1"` | `champs[24]`·`augments[83]`·`solo[10]`·`lck[6]` (아이콘은 DDragon URL) |
| `#lol-data.dataChecked` | — | — | `note` · `editorial: "NEXA 편집 추천 · 패치 26.24 · 실경기 표본 없음"` |
| `data/guides/lol-aram-mayhem-augment-guide.json` | `published_at: "2026-12-24"`, `updated_at: "2026-12-24"` | `game: null` (**누락**) | `sources[6]` `{label, url, verified_at: "2026-12-24"}` (한/영 패치노트 · 증바GG · ARAM Mayhem · LoL Wiki · NEXA 내부) |
| `data/patch-pipeline.json` → `games.lol` | `checked_at: "2026-12-15"` · `stale_after_days: 14` | `version: "26.24"`, `ddragon_version: "16.24.1"`, `next_patch: "27.1"` (2027-01-07) | `source_url`: leagueoflegends en-us 26.24 패치 노트 |
| `data/apps.json` → `apps.lol.updated` | `2026-12-15` | — | — |

- 허브 HTML의 `#lol-data` `dataChecked` 와 `patch-pipeline` · `apps.json` 의 날짜는 `2026-12-15` 로 정합.
- 같은 허브의 증강 가이드 JSON(`updated_at 2026-12-24`)만 나중에 갱신돼 날짜가 9일 다르다.
- `dataChecked.date 2026-12-15` 는 2026-12-26 기준 11일 경과(stale_after_days 14 까지 3일 남음).

### 1.4 공통 교차 메타 — `data/apps.json` · `data/patch-pipeline.json`

| 허브 | `apps.json.updated` | `patch-pipeline.version` / `checked_at` | 대표 확인일(원본) |
|---|---|---|---|
| TFT | `2026-12-26` | `19.2` / `2026-12-26` | `data/tft/meta.json → meta_checked: 2026-12-26` |
| 실버 팰리스 | `2026-12-16` | **없음** | `data/game-data/silver-palace/meta.json → checked_at: 2026-12-15` |
| LoL 증바람 | `2026-12-15` | `26.24` / `2026-12-15` | `#lol-data → dataChecked.date: 2026-12-15` |

---

## 2. 3대 허브 공통 메타데이터 표준 — `core-hub-meta` v1.0

스키마: **`data/schemas/core-hub-meta.schema.json`** (JSON Schema draft 2020-12).
이 스키마는 **허브 원본 파일을 직접 검증하지 않는다**. 각 허브의 흩어진 필드를 `scripts/audit_core_hub_links.py::normalize_core_hub_meta()` 가 표준 레코드 1개로 투영한 결과를 검증한다(파생 뷰 · 원본 무수정).

### 2.1 필드 정의

| 필드 | 필수 | 타입·규칙 | 의미 |
|---|---|---|---|
| `schema_version` | ✔ | `const "1.0"` | 표준 레코드 버전 |
| `hub` | ✔ | enum `tft` \| `silver-palace` \| `lol` | 허브 슬러그(`data/apps.json` 키와 동일) |
| `hub_path` | ✔ | `^/[a-z0-9-]+/$` | 허브 경로 (`/tft/` · `/silver-palace/` · `/lol/`) |
| `name` | ✔ | object `{ko(필수), en(필수), zh-Hant(선택)}` | 표시 이름 — 기준값 `data/apps.json` `apps.<hub>.name` |
| `patch_version` | ✔ | `^\d+(?:\.\d+)+[a-z]?$` | 현재 패치/게임 버전 (TFT `19.2` · 실버 `1.0` · LoL `26.24`) |
| `patch_since` | 선택 | 날짜 `YYYY-MM-DD` | 현재 패치 시작일 (TFT `patch_since`) |
| `checked_at` | ✔ | 날짜 `YYYY-MM-DD` | **허브 데이터 마지막 확인일** (대표 확인일) |
| `updated_at` | 선택 | ISO 8601(`±HH:MM`/Z) 또는 날짜 | 데이터 동기화·갱신 시각 |
| `sources[]` | ✔ (≥1) | `{url(필수), name?, kind?, checked_at?}` | 출처 목록(URL 기준 중복 제거). `url` 은 `http(s)://` 절대 URL |
| `notes` | 선택 | string | 메모 |

- `$defs.date` 패턴: `^(?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$` — 테스트에서 `date.fromisoformat` 으로 실제 달력 날짜까지 확인한다.
- `$defs.url` 패턴( `^https?://<host>…` )은 상대 경로·프로토콜 없는 주소·공백/꺾쇠 포함 문자열을 거부한다.
- `$defs.source.kind` enum: `official` · `patch-notes` · `stats` · `data-cdn` · `community-db` · `community-wiki` · `guide` · `internal-hub` · `other` (원본에 있을 때만 옮긴다).
- 확인되지 않은 값은 `null` 로 채우지 않고 키를 생략한다(`x-nexa.known_gaps` 에 공백 목록 기록).

### 2.2 정규화 투영 결과 (2026-12-26 15:49 KST 실측 · 스키마 검증 0 errors)

| 허브 | `patch_version` | `checked_at` | `updated_at` / `patch_since` | `sources` 수 | `sources` 대표 |
|---|---|---|---|---|---|
| TFT | `19.2` | `2026-12-26` | `updated_at 2026-12-26T13:20:08+09:00` · `patch_since 2026-12-15` | 5 | OP.GG · DDragon base 3종 · TFT 19.2 패치노트 |
| 실버 팰리스 | `1.0` | `2026-12-15` | — (대표 갱신일 없음) | 35 | 공식 사이트 · 위키 보스 가이드 · 퍼즐 출처 14 · 미션 행 출처 19(고유 추가분) |
| LoL 증바람 | `26.24` | `2026-12-15` | — (`#lol-data` 자체 갱신 시각 없음) | 6 | `dataChecked.sources` 3 + 가이드 sources(패치노트 한/영·NEXA 내부) 3 |

---

## 3. 허브별 필드 매핑표 (표준 필드 ← 현재 필드)

| 표준 필드 | TFT | 실버 팰리스 | LoL 증바람 |
|---|---|---|---|
| `schema_version` | 상수 `"1.0"` (원본 `data/tft/meta.json → schema_version "1.0"` 와 같은 값) | 상수 `"1.0"` (원본 `meta.json → schema: 1`(숫자) · `puzzle-guides → schema_version "1.0.0"` — 표기 불일치) | 상수 `"1.0"` (원본에 버전 문자열 없음) |
| `hub` | `"tft"` ← `meta.game` (`"tft"`) | `"silver-palace"` ← `meta.slug` | `"lol"` ← 허브 슬러그 |
| `hub_path` | `"/tft/"` ← `site/extra/tft/` | `"/silver-palace/"` ← `meta.hub.path` | `"/lol/"` ← `site/extra/lol/` |
| `name` | `data/apps.json apps.tft.name` (ko/en/zh-Hant) | `data/apps.json apps.silver-palace.name` (3언어 — `meta.json` name은 ko/en만) | `data/apps.json apps.lol.name` (3언어) |
| `patch_version` | `data/tft/meta.json → patch_version` (`19.2`, 허브 `patch.currentVersion` 동일) | `meta.json → game_version` (`1.0`) | `#lol-data → dataChecked.patch` (`26.24`) |
| `patch_since` | `data/tft/meta.json → patch_since` (`2026-12-15`) | — (원본에 패치 시작일 없음) | — (원본에 없음) |
| `checked_at` | `data/tft/meta.json → meta_checked` (`2026-12-26`) | `meta.json → checked_at` (`2026-12-15`) | `#lol-data → dataChecked.date` (`2026-12-15`) |
| `updated_at` | `data/tft/meta.json → updated_at` (ISO, +09:00) | — (원본 `puzzle-guides.updated_at 2026-12-26` 은 확장 자료 전용이라 대표 갱신일로 쓰지 않음) | — (`guide.updated_at 2026-12-24` 는 동반 가이드 전용) |
| `sources[]` | `opgg.url` · `decks[].stats_source.url`(중복 제거) · `ddragon.{champion,tft_champion,tft_item}_base` · `data/patch-pipeline.json games.tft.source_url` | `characters.source` · `bosses.source` · `attributes.source`(중복) · `puzzle-guides.sources[14]` · `missions.rows[52].source_url`(고유 22, 행별 `verified_at` 최댓값을 `checked_at` 으로) | `#lol-data.dataChecked.sources[3]` · `lol-aram-mayhem-augment-guide.json sources[6]`(label→name, verified_at→checked_at) · `patch-pipeline games.lol.source_url`(중복 제거) |
| (표준 밖 보조 버전) | `augment_patch 19.1` · `ddragon_version 16.24.1` · `opgg.patch_label 19.2b` | — | `#lol-data.version 16.24.1` (DDragon) |
| (표준 밖 보조 날짜) | `meta_checked_before 2026-12-20` · `updated_at_kst`(표시용) · `decks[].guide_checked` · `stats_source.fetched_at` · `audit.icon_urls.checked_at` | `missions.rows[].verified_at`(행별) · `puzzle-guides.sources[].checked_at` | `guide.published_at/updated_at` · `sources[].verified_at` |

실행 확인: `python3 scripts/audit_core_hub_links.py --meta` → `[134-A] core-hub-meta v1.0 표준 레코드 — data/schemas/core-hub-meta.schema.json 검증 OK`.

---

## 4. 불일치 · 공백 목록 (표기 형식 · 누락 출처 · 날짜 차이)

| ID | 허브 | 구분 | 현황(실측) | 권고 |
|---|---|---|---|---|
| D-1 | 3허브 | 표기 형식(확인일 필드명) | TFT `meta_checked` / 실버 `meta.checked_at` + `missions.verified_at` + `puzzle-guides.verified_at` / LoL `dataChecked.date` — 확인일 이름 4종 혼재 | 표준 `checked_at` 하나로 별칭 병기 또는 차기 정규화 PR에서 canonical 키 통일 |
| D-2 | TFT | 표기 형식(날짜) | `updated_at` ISO 8601(`2026-12-26T13:20:08+09:00`) + `updated_at_kst`(`2026-12-26 13:20 KST`) 표시 문자열이 이중 저장 | 표준 레코드는 ISO `updated_at` 만 사용, 표시 문자열은 파생 |
| D-3 | 실버 팰리스 | 표기 형식(스키마 버전) | `meta.json → schema: 1`(숫자 1) vs `puzzle-guides.json → schema_version: "1.0.0"`(문자열) vs TFT → `schema_version: "1.0"` | 문자열 버전(`schema_version`)으로 통일 |
| D-4 | 실버 팰리스 | **누락 출처** | `meta.json` 에 `sources` 없음 · `attributes.json` 에 `checked_at` 없음(`source` 만) · `facts.json` 에 날짜·출처 모두 없음(계산값) · `missions.json` 상위 출처 없이 `rows[52].source_url` 52개가 개별 보유(고유 22) | 메타에 대표 `sources[]` 와 `checked_at` 을 두고 행별 출처는 유지 |
| D-5 | TFT | **누락 출처**(상위) | top-level `sources[]` 없음. 출처가 `opgg.url` · `decks[].stats_source.url` · `ddragon.*` · HTML `gd-src` · `patch-pipeline.source_url` 로 분산. `audit.icon_urls.link_audit_file` 은 외부 URL 아닌 로컬 경로. 시너지 아이콘은 아직 텍스트 태그만(PR #248에서 아이콘 21종 추가 예정) | 표준 레코드에서 중복 제거해 5개 출처로 정리(이번 작업). 원본에 대표 `sources[]` 추가는 후속 |
| D-6 | 실버 팰리스 | **날짜 차이** | `meta.checked_at 2026-12-15` ↔ 허브 문구 `2026-12-16 기준` ↔ `apps.json updated 2026-12-16` ↔ `puzzle-guides verified_at/updated_at 2026-12-26` ↔ `missions.rows` 48건 `12-15` · 4건 `12-16` — 같은 허브 안에 확인일 4갈래 | 대표 확인일을 `meta.checked_at` 하나로 정하고, 허브 문구·apps를 한 날짜로 맞추거나 섹션별 `checked_at` 을 표준 레코드에 별도로 둔다 |
| D-7 | LoL 증바람 | **날짜 차이** · 신선도 | `dataChecked.date 2026-12-15`(= `patch-pipeline.checked_at` = `apps.updated`) ↔ 동반 가이드 `updated_at 2026-12-24`. 12-26 기준 11일 경과(`stale_after_days 14`, D+11 — 3일 뒤 stale) | 실제 재확인 후 일괄 갱신(거짓 갱신 금지). 139-A LoL `dataChecked.date` 최신화와 연계 |
| D-8 | TFT · LoL | 버전 의미 차이 | TFT `patch_version 19.2` vs `augment_patch 19.1` vs `ddragon_version 16.24.1` vs `opgg.patch_label 19.2b` / LoL `dataChecked.patch 26.24` vs `data.version 16.24.1`(DDragon) — 서로 다른 번호 체계 | 표준 `patch_version` = 게임 패치(19.2 · 26.24), DDragon·증강 기준 버전은 보조 필드로 문서화 |
| D-9 | 실버 팰리스 | 등재 누락 | `data/patch-pipeline.json games` 에 TFT·LoL·arc-raiders 만 있고 **실버 팰리스 미등재** — `version`·`checked_at`·`source_url`·`stale_after_days` 없음 | 차기 PR에서 `games["silver-palace"]` 추가(버전 `1.0`, 확인일 `2026-12-15`, 공식 출처 `silverpalace.elementagames.com/ko-kr/news`) 후 `patch_pipeline_check.py` 편입 |
| D-10 | LoL 증바람 | 구조·누락 | `data/guides/lol-aram-mayhem-augment-guide.json → game: null`(다른 가이드와 달리 게임 미기재) · `sources[]` 에 `kind` 없음(`label/url/verified_at` 만) | `game: "lol"` 보정 · `kind` 선택 필드는 원본에 없어 표준 레코드에서 생략 |
| D-11 | 실버 팰리스 | 이름 누락 | `meta.name` 은 ko/en 2개 언어만(앱 목록 `apps.json` 은 zh-Hant `白銀之城` 보유) | 표시 이름 기준은 `apps.json`(3언어)으로 통일 — 표준 레코드는 apps 기준 |
| D-12 | 실버 팰리스 | 허브 표시 메타 | 허브 HTML에 기계 판독 인라인 날짜·버전 없음(사람용 문구 `2026-12-16 기준` · `1.0` 만, 데이터는 `dist/assets/data/game-data/silver-palace.js` 번들). TFT `#tft-data.patch.checked` · LoL `#lol-data.dataChecked.date` 와 대비 | 차기 UI 작업에서 `data-checked`/`data-version` 속성 등 최소 인라인 표기 검토 |

> 이번 134-A는 **문서화만** 한다(스키마·문서·감사 스크립트·테스트 신규). 원본 데이터 파일은 PR #248/#249 와 충돌하지 않도록 수정하지 않았다. D-1~D-12 중 원본 수정은 후속 PR에서 이 문서를 기준으로 진행한다.

---

## 5. 외부 링크 전수 감사 (실제 HTTP 실측)

### 5.1 대상 · 방법

- 스크립트: `scripts/audit_core_hub_links.py` (표준 라이브러리 `urllib` 만 사용, GET 요청, 리다이렉트 추적·체인 기록, 12초 타임아웃, 일시 오류 1회 재시도, 동시 8요청).
- 추출 규칙: 매니페스트 파일 원문에서 `https?://` 를 추출 → 꼬리 문장부호(`.,;:`) 제거 · 템플릿(`{{…}}`) 제외 → URL 단위 중복 제거(허브·파일 출처 기록).
- 매니페스트(`HUB_SOURCE_MANIFEST`):

| 허브 | 대상 파일 (기준 `930bd9cf`) | 파일 수 |
|---|---|---|
| TFT | `data/tft/meta.json` · `data/tft/README.md` · `data/tft/sources/*.json`(3) · `site/extra/tft/index.html` + `data/patch-pipeline.json#games.tft.source_url` | 6 + 1 |
| 실버 팰리스 | `data/game-data/silver-palace/*.json`(7) · `site/extra/silver-palace/index.html` | 8 |
| LoL 증바람 | `site/extra/lol/index.html` · `data/guides/lol-aram-mayhem-augment-guide.json` + `data/patch-pipeline.json#games.lol.source_url` | 2 + 1 |

- 분류 규칙(`classify_probe`, 순수 함수):

| category | 조건 | 의미 |
|---|---|---|
| `ok` | 2xx (리다이렉트 없음) | 200 OK 직접 응답 |
| `redirect` | 3xx → 따라간 최종 2xx (체인 기록) | 리다이렉트 후 정상 도착 |
| `bot_blocked` | 401/403/429/999 — Cloudflare `cf-mitigated: challenge` · `Just a moment...` · `challenges.cloudflare.com` 등 | 봇 차단(깨진 링크 아님) |
| `prefix_dir_denied` | 403 + S3 `AccessDenied` + 디렉터리형 URL | CDN base 접두사(디렉터리 목록 비공개 · 정상) |
| `broken` | 404/410 · 기타 4xx · DNS 오류 · 연결/SSL 실패 | 실제 깨진 링크 |
| `server_error` | 5xx | 서버 오류 |
| `timeout` | 요청 시간 초과 | 타임아웃 |
| `invalid_url` | URL 문법 위반 | 잘못된 URL |

- 실행: `python3 scripts/audit_core_hub_links.py --write` → `reports/134a-core-hub-link-audit.json` (생성 `2026-12-26 15:49 KST`, `base_commit 930bd9cf…`).

### 5.2 결과 요약

| 구분 | 전체 | TFT | 실버 팰리스 | LoL 증바람 |
|---|---|---|---|---|
| 고유 URL(중복 제거) | **450** | 117 | 63 | 287 |
| 200 OK(직접) | **436** | 113 | 60 | 280 |
| 리다이렉트 → 200 | 1 | 0 | 0 | 1 |
| `bot_blocked` (Cloudflare 403) | 6 | 1 | 3 | 2 |
| `prefix_dir_denied` (DDragon 403) | 7 | 3 | 0 | 4 |
| **깨진 링크**(404·DNS·Invalid URL) | **0** | 0 | 0 | 0 |
| 5xx / 타임아웃 / 잘못된 URL | 0 / 0 / 0 | 0 | 0 | 0 |

- 허브별 합계(117 + 63 + 287 = 467)에서 교차 중복 19개(2·15·2, 3허브 공통 2 포함)를 빼면 **고유 450개**.
- 도메인 상위: `ddragon.leagueoflegends.com` 364 · `silverpalacetools.com` 21 · `silverpalace.elementagames.com` 6 · `tooltip.gg` 5 · `silverpalace.life` 4 · `teamfighttactics.leagueoflegends.com` 4 · `tftanalytics.com` 4 · `www.prydwen.gg` 4 … DDragon 개별 이미지 URL 357개는 전부 200 OK.
- 자사 도메인(`goldmir-95.github.io`) 절대 URL 2건도 200 OK. `github.com/.../issues` 1건은 200 OK, `github.com/.../issues/new` 1건은 302 → GitHub 로그인 페이지(200)로 분류(`redirect`).

### 5.3 비-200 14건 전체 목록 (전부 정상·차단 — 깨진 링크 아님)

| # | category | HTTP | URL | 근거(headers/body) | 허브 |
|---|---|---|---|---|---|
| 1 | `bot_blocked` / cloudflare_challenge | 403 | `https://allthings.how/silver-palace-corner-set-note-safe-code-and-solution-0322/` | `server: cloudflare` · `cf-mitigated: challenge` · `<title>Just a moment...</title>` | 실버 |
| 2 | `bot_blocked` / cloudflare_challenge | 403 | `https://allthings.how/silver-palace-safe-codes-for-every-challenger-s-lockbox-and-story-safe/` | 동일 Cloudflare challenge | 실버 |
| 3 | `bot_blocked` / cloudflare_challenge | 403 | `https://jeungba.gg/augments/` | 동일 · **실브라우저(Chrome) 정상 렌더 확인** | LoL |
| 4 | `bot_blocked` / cloudflare_challenge | 403 | `https://wiki.leagueoflegends.com/en-us/ARAM:_Mayhem/Augments` | `cf-mitigated: challenge` · `<title>Please wait</title>` | LoL |
| 5 | `bot_blocked` / cloudflare_challenge | 403 | `https://www.metasrc.com/ko/tft/comps/illbeats-draven` | `cf-mitigated: challenge` | TFT |
| 6 | `bot_blocked` / cloudflare_challenge | 403 | `https://www.silverpalacemeta.com/guides/thought-experiment` | `cf-mitigated: challenge` | 실버 |
| 7 | `prefix_dir_denied` / s3_directory_listing_denied | 403 | `https://ddragon.leagueoflegends.com/cdn/` | `server: AmazonS3` · `<Code>AccessDenied</Code>` (디렉터리 목록 비공개) | LoL |
| 8 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/16.24.1` | 동일 — LoL `cdn` base | LoL |
| 9 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/champion/` | 동일 — TFT `ddragon.champion_base` | TFT, LoL |
| 10 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-champion/` | 동일 — TFT `tft_champion_base` | TFT |
| 11 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/tft-item/` | 동일 — TFT `tft_item_base` | TFT, LoL |
| 12 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/img/` | 동일 — LoL | LoL |
| 13 | `prefix_dir_denied` | 403 | `https://ddragon.leagueoflegends.com/cdn/img/champion/splash/` | 동일 — LoL | LoL |
| 14 | `redirect` / redirect_ok | 302→200 | `https://github.com/GoldMir-95/goldmir-95.github.io/issues/new` | 302 `github.com/login?return_to=…` → 200 (비로그인 시 로그인 페이지) | LoL |

### 5.4 봇 차단과 깨진 링크 구분 (증거)

- **Cloudflare 403 6건**: 응답 헤더 `cf-mitigated: challenge` + `server: cloudflare` + 본문 `Just a moment...`/`Please wait` — 봇 챌린지 페이지다. `jeungba.gg/augments/` 는 실제 Chrome 브라우저 세션으로 열어 페이지 제목 `증바람(아수라장 칼바람) 증강 티어 — 증강 239개 티어표·효과, 패치 26.24 | 증바GG` 와 정상 콘텐츠 렌더를 확인했다 → **살아 있는 페이지, 봇 차단만**.
- **DDragon 403 7건**: AmazonS3 `AccessDenied` XML — 디렉터리 목록만 막힌 **base 접두사**로, 뒤에 파일명을 붙인 실제 아이콘 URL(예: `…/img/champion/Ashe.png`) 357건은 전부 200 OK. 깨진 링크가 아니다.
- **404·410·DNS 오류·Invalid URL·타임아웃·5xx: 0건.** 추가로 200 응답 437개 페이지의 `<title>` 을 훑어 `404`/`Not Found`/`없는 페이지` 류의 **소프트 404 제목 0건**도 확인했다.
- **수정할 깨진 링크 목록: 없음(`[]`).** 450개 URL 전부 문법 검증(`URL_VALID_RE`) 통과.

### 5.5 미병합 PR 반영 시 변동 예상

- PR #248(`133-A`, 미병합): `data/tft/meta.json` 에 시너지 21종 `traits_meta` 아이콘 URL(`ddragon …/tft-trait/DA_*.png` 21개)이 추가되고 `link_audit_2026-12-26.json` 이 120 URL 로 바뀐다 → 병합 후 이 감사는 TFT URL 이 21개 늘어난다(133-A 자체 실측 200 OK 120/120 · 깨짐 0). PR #249(`133~137-B`)는 TFT HTML·CSS 수정으로 URL 수 변동 가능.
- 이 스냅샷은 기준 `source 930bd9cf` 의 값이다. 병합 후에는 `python3 scripts/audit_core_hub_links.py --write` 로 다시 실측하면 된다.

---

## 6. 재현 · 검증

```bash
# 1) 오프라인: URL 추출만(네트워크 없음)
python3 scripts/audit_core_hub_links.py --dry-run
# → tft 117 · silver-palace 63 · lol 287 · 고유 450

# 2) 오프라인: 표준 레코드 투영 + 스키마 검증
python3 scripts/audit_core_hub_links.py --meta

# 3) 실측(실제 HTTP) + 스냅샷 저장
python3 scripts/audit_core_hub_links.py --write
#    깨진 링크가 있을 때만 실패로 쓰려면 --strict (exit 2)

# 4) 저장소 게이트
python3 scripts/build.py --clean
python3 scripts/check_build.py        # 오류 0 · 경고 0
python3 tests/run_js_tests.py
python3 -m pytest tests/134a/ -v
```

`tests/134a/test_134a_core_hubs_schema_and_links.py` 가 고정하는 것(전부 오프라인):
1. 스키마 구조 · 날짜/URL 정규식 · 저장소 최소 검증기(`patch_pipeline_check.validate_schema`) 호환
2. 3허브 표준 레코드 스키마 통과 · `checked_at` `YYYY-MM-DD`(실제 달력 날짜) · `patch_version` 형식 · `sources` 중복 0 · 출처 URL 절대 URL
3. TFT·실버 팰리스·LoL 원본 데이터의 확인일·버전·출처 필드 형식 전수(미션 52행 `source_url`/`verified_at`, 퍼즐 14출처, `dataChecked.sources`, 가이드 sources 포함)
4. `collect_urls` 중복 제거·출처(허브/파일) 기록·허브 필터 · `--dry-run` JSON/텍스트 CLI
5. `classify_probe` 20케이스(200·204·redirect·302 미해결·404·410·400·500·503·timeout·DNS·connection·SSL·invalid·Cloudflare challenge 2종·S3 directory denied·generic 403·429·401)
6. 커밋 스냅샷 `reports/134a-core-hub-link-audit.json` 구조 일관성(카테고리 합 = 450, `broken_total` = 0, non_ok 14)
7. 이 문서의 필수 섹션·실측 수치·불일치 항목

---

## 7. 충돌 회피 · 산출물 경계

- **새 파일만 추가**했다: `data/schemas/core-hub-meta.schema.json`, `docs/134a-core-hubs-schema-and-link-audit.md`, `scripts/audit_core_hub_links.py`, `reports/134a-core-hub-link-audit.json`, `tests/134a/test_134a_core_hubs_schema_and_links.py` (5개).
- 무수정: `data/tft/meta.json` · `data/tft/sources/*` · `scripts/sync_tft_meta.py` · `data/tft/README.md`(PR #248) / `site/extra/tft/index.html` · `site/static/css/nexa-132b.css` · `scripts/build.py` · `site/extra/codes/index.html` · `site/templates/base.html`(PR #249) / `tests/133c/` · `docs/133c-*`(133-C) / `CHANGELOG.md` · `HANDOFF.md` · `dist/**`(미커밋).
- `scripts/audit_core_hub_links.py` 는 매니페스트 파일을 **읽기만** 하고, 쓰기는 `reports/134a-core-hub-link-audit.json` 한 곳뿐이다. CI(`check_build.py` · workflow)는 이 스크립트를 호출하지 않는다(네트워크 의존 작업이 게이트를 흔들지 않게).
- 병합·운영 배포는 하지 않는다(Draft PR 유지).

## 8. 후속 권고 (이번 PR 범위 밖 — 사람/차기 PR 판단)

1. **표준 필드 통일(D-1~D-3, D-11)**: 차기 데이터 PR에서 허브 원본에 `checked_at`·`sources[]` 대표 필드를 추가하거나, `scripts/game_data.py`·`sync_tft_meta.py` 가 표준 레코드를 파생해 내보내도록 연결.
2. **실버 팰리스 패치 파이프라인 등재(D-9)**: `data/patch-pipeline.json games.silver-palace` 추가 → `scripts/patch_pipeline_check.py` 검사 대상에 편입. 대표 확인일(`meta.checked_at` 2026-12-15 vs 허브 12-16)을 먼저 확정해야 신선도 판정이 맞는다(D-6).
3. **LoL 신선도(D-7)**: `dataChecked.date 2026-12-15` 는 12-26 기준 11일 경과(stale 14일 임박). 실제 재확인 후 `date`·연쇄 참조(`apps.json`·`patch-pipeline.json`·`docs`·테스트) 일괄 갱신(139-A 연계).
4. **안전 게이트 승격(선택)**: 링크 감사를 주기 실행에 넣을 경우 Cloudflare `bot_blocked`·`prefix_dir_denied` 는 실패로 보지 않고(`--strict` 는 `broken`/5xx/timeout/invalid 만 실패), 변동 URL 은 `reports/` 스냅샷 diff 로 추적.

---

## 9. 140-A 재실측 (2026-12-26 16:21 KST)

- **140-A** 에서 PR #248(133-A)의 시너지 아이콘 21 URL(`ddragon…/16.24.1/img/tft-trait/DA_*.png`)과 `tft-trait` base 접두사가 감사 범위에 들어와 스냅샷을 재생성했다.
- 결과: **고유 URL 472개**(TFT 139 · 실버 63 · LoL 287) — 200 OK 457 · 리다이렉트→200 1 · 봇 차단 6 · CDN 디렉터리 접두사 403 8 · **깨진 링크 0** · 5xx 0 · 타임아웃 0 · invalid 0. **시너지 아이콘 21/21 200 OK**. 실버 공식 뉴스 URL(patch-pipeline `games.silver-palace.source_url`)도 포함(200 OK).
- 같은 140-A 에서 3대 허브 원본에 표준 필드가 추가됐다(§4 D-1~D-12 처리): TFT `checked_at`+상위 `sources[]`(6) · 실버 `schema_version`·`patch_version`·`sources[]`·`name.zh-Hant`·`sections_checked_at`·`patch-pipeline` 등재 · LoL `dataChecked.checked_at`·`patch_version`·기준일 `2026-12-26`·가이드 `game: "lol"`. 상세는 `docs/140a-static-v1-freeze-data-gate.md`.
- 표준 레코드 재투영: TFT `19.2 · 2026-12-26 · sources 6` · 실버 `1.0 · 2026-12-15 · sources 35` · LoL `26.24 · 2026-12-26 · sources 6` — 스키마 검증 0 errors.
