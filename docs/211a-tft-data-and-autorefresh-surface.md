# 211-A — TFT 데이터 정합·아이템 검색 SSOT(211-B) · auto-refresh NEEDS_REVIEW 표면화 설계

기준: `origin/source` `7ed2fe00` (2026-12-29) · 담당 211-A · 워크플로 파일 무수정(제안만) · 병합/배포 없음.

## 1. 211-A Queue 1 마감 델타

| 항목 | 변경 | 검증 |
|---|---|---|
| 1-1 `tests/209a` 계약 완화 | `==3` 고정 단언을 폐기하고 **입력 중(`input`/`keyup`) 미호출 불변식 + 허용된 사용자 제출 분기(제출 버튼·칩·결과 클릭·Enter·form submit)와 공개 훅(`submitSearch`) 분류**로 교체. 결과 클릭 분기 테스트도 210-B 이후 "호출 허용"으로 정합 | `pytest tests/209a` **13 passed** (#367·#368·#369 병합 chrome.js 및 구 3곳 chrome.js 모두) |
| 1-2 기존 테스트 9묶음 동적 파생 | `config.json` `site_origin`·`verification` 에서 호스트·토큰을 파생하도록 9묶음 수정: `073f`·`090`·`091a`(static·ga4 runtime)·`109a`·`114a_ops`·`120c`·`124c`·`141c(full_crawl)`·`143c`. 구 `config.json`(`goldmir-95.github.io`·naver "")·새 `config.json`(`tierq.pages.dev`·naver 토큰) **양쪽 모두 PASS**. 부수 정합: `073f` 홈 LCP 검사(빌더가 `loading="lazy"` 출력 — 기존 eager 고정 드리프트), `141c` 이미지 검사(`complete=false`+`naturalWidth>0` 인 lazy 이미지 오탐 제거, `naturalWidth===0` 만 깨짐) | 아래 §5 |
| 1-3 `scripts/smoke_tierq_cutover.py` | HTTP **522** 일 때만 **3초 대기 후 1회** 재시도(`RETRY_STATUSES={522}`, `RETRY_DELAY_SECONDS=3.0`). 다른 상태·네트워크 오류는 재시도 없음. POST 본문/메서드/헤더 유지 | `pytest tests/211a/test_211a_smoke_retry.py` **8 passed** (522→200·522→522·200·404/500·URLError·POST 유지·run_smoke 첫 홈/사이트맵 522 후 전체 PASS 모의) |

- 참고: PR #367 은 이 작업 시작 직후(08:51Z) `source` 로 이미 병합됐고, Antigravity 가 `>=3` + `assertIn("sendSearchEvent")` 2줄 임시 패치를 넣었다. 이 브랜치는 그 임시 패치를 위 불변식 계약으로 대체한다(호출 3곳 구버전 chrome.js 에서도 통과하는 방향).

## 2. `data/tft/**` 전수 점검 결과 (2026-12-29)

| 항목 | 실측 | 판정 |
|---|---|---|
| 패치·PBE 최신성 | `patch_version 19.2`(2026-12-15 시작, 19.2b 미드패치 12-18) · `meta_checked 2026-12-26` · `ddragon_version 16.24.1`. 공식 19.2 패치 노트(2026-12-15) "다음 패치는 1월 6일" ↔ `data/patch-pipeline.json` `next_patch 19.3 / 2027-01-07 KST`, `stale_after_days 14`(2027-01-09 이후 stale). PBE 별도 라벨은 사이트·데이터에 없음(추측 표기 0) | 최신 |
| 덱·유닛·코스트 | 덱 11(S 5·A 6, avg<4.30 규칙 11/11 일치) · 유닛 88 · 아이템 슬롯 108 · 코스트 분포 1:14/2:16/3:25/4:28/5:4/7:1. 88/88 이 Data Dragon `tft_champion.cost` 와 일치. 7코스트는 스미치 1기(Kayle 덱) — 공식 7코스트 4종(스미치·라칸·소나·내셔 남작) 안 | 정합 |
| 4대 지표 추적성 | 11/11 덱 stats 가 OP.GG 소스 `opgg_comps_2026-12-26.json`(45조합) 원본값과 반올림까지 일치(`avg`, `top4/100`, `win/100`, `pick/100`, `games`). tier 재계산 11/11 일치 | 날조 0 |
| 시너지 | 21종 all Data Dragon `tft_trait` id·icon 일치(21/21). `count=null` 2건(`qiyana` 일류 비트, `viego` 안무가)은 `count_source=none`·`short_label=이름` | 정합 |
| 배치 보드 | `sample_boards` 11개 · 4×7 · 좌표=덱 `pos` · star/cost/items 일치 | 정합 |
| 아이콘 링크 | `link_audit_2026-12-26` 120/120 200 OK (champion 52 + tft-champion 3 + tft-item 44 + tft-trait 21), 깨짐·이름 불일치 0 | 정합 |
| 미확인 표시 | `qiyana` confidence `low`(OP.GG 무법자 키아나 4/8) → `provisional=true`·`unverified` 명시. `augment_patch 19.1` 유지 사유 명시 | 투명 |

### 발견·조치
1. **허브 `#tft-data.items[].i` 36개는 Data Dragon ID 가 아니다** — `tft_item_deathblade` 같은 구 slug 이고, 실제 아이콘은 별도 `itemImages`(한글명→Data Dragon ID 44개)로만 매핑되고 있었다. → 211-A 에서 `data/tft/items.json` 에 **`id`(Data Dragon) / `hub_key`(구 slug)** 를 분리 정규화.
2. **아이템 검색 데이터 부재** — `data/tft/` 에 아이템 ID·별칭·초성 데이터가 없었다(허브 파일 안에만 존재). → 아래 §3.
3. **README 드리프트 1건** — `data/tft/README.md` "tft-champion 94" vs 실제 소스 93 → 93 으로 정정.

## 3. `data/tft/items.json` — 211-B "보유 재료 클릭 → 즉시 메타 덱 추천·전환 가이드" 계약

`sync_tft_meta.py` 는 `meta.json` 만 덮어쓰므로(스크립트 무수정 영역) 아이템 검색 SSOT 는 `data/tft/items.json` 으로 분리했다. 값은 `#tft-data` + `sources/ddragon_16.24.1.json` + `sources/link_audit_2026-12-26.json` + `meta.json` 에서만 파생.

- `components[]` (8): `key`(bf·bow·rod·tear·vest·cloak·belt·glove) · `id`(예 `DA_Component_BFSword`) · `name`(한글명) · `slug` · `stat` · `icon` · `aliases`(예 `대검`·`비에프`) · `name_initials`(정식명 초성, 예 `대검`→`ㄷㄱ`) · `initials`(이름+별칭 초성) · `search`(정규화 키) · **`builds`**(이 재료로 만드는 완성템 id, 사용 많은 순) · **`decks`**(그 완성템을 쓰는 메타 덱 id).
- `items[]` (36): `id`(예 `DA_Deathblade`) · `name` · `hub_key` · `components`[2] · `component_ids`[2] · `icon` · `aliases`(예 `죽검`·`무대`) · `name_initials` · `initials` · `search` · **`decks`** · **`use_count`**.
- **조회 우선순위 권장**: ① `search` 정확 일치 → ② `name_initials`(정식명 초성) → ③ `initials`(별칭 초성 후보).
- 실측: 8+36=44종 · 조합 36쌍 전수(빠짐·중복 0) · Data Dragon `tft_items` id↔한글명 44/44 일치 · 아이콘 44/44 link_audit 200 · 덱 사용 26종/108슬롯 · **`search` 키 충돌 0 · 정식명 초성 충돌 0** · 별칭 초성 공유 8키(예 `ㅈㄱ`: 연습용 장갑·죽음의 검·저녁갑주 — 정식명 초성 우선 규칙으로 구분) · 별칭은 수치가 아닌 편집 검색 동의어(`audit.aliases_source`).
- 대표 조회 예: `DA_Deathblade`·`죽검`·`ㅈㅇㅇㄱ` → 죽음의 검 / `무대`·`ㅁㅎㅇㄷㄱ` → 무한의 대검 / `여눈`·`ㅇㄴ` → 여신의 눈물 / `ㄷㄱ`·`bf` → B.F. 대검 / `태불망` → 태양불꽃 망토 / `보건` → 보석 건틀릿 / `도장` → 도적의 장갑.
- 211-B UI 는 재료 클릭 시 `components[key].builds` → `items[id]`(추천 덱 `decks`·`use_count`) → `meta.decks` 순으로 그대로 소비하면 된다.

## 4. auto-refresh `NEEDS_REVIEW=1` 표면화 — 최소 개선안 3줄 (워크플로 무수정)

현황(실측): `.github/workflows/auto-refresh.yml` 은 `source` checkout 으로 복구됐고(`7ed2fe00`), `GITHUB_OUTPUT` 에 `NEEDS_REVIEW`·`URGENT`·`FINGERPRINT` 가 이미 나오지만 `Run auto refresh` 스텝이 `grep -o 'CHANGED=[01]'` 만 읽는다. 그래서 `CHANGED=0 · NEEDS_REVIEW=1`(쿠폰 만료 임박·점검일 경과·패치 버전 변경 감지)이면 `reports/auto-refresh.md` → Step Summary 에만 남고 PR/이슈가 열리지 않는다. 기존 설계 `docs/auto-refresh-needs-review-pr.md`(061-C)의 `--base` 는 아직 `integration/026-home-tools` 이라 적용 시 `source` 로 바꿔야 한다.

최소 개선안(워크플로 스텝 1개 추가 + 기존 `--base` 2곳을 `source` 로):
1. `NEEDS_REVIEW == '1' && CHANGED == '0'` 일 때만 `reports/auto-refresh.md` 한 파일을 커밋하는 `auto/review-$FINGERPRINT` 브랜치로 **Draft PR 1개**를 열고, 같은 `FINGERPRINT` 의 열린 `auto/review-*` PR 이 있으면 새로 만들지 않고 제목만 갱신한다(제목 `[auto] 데이터 검토 필요`, `URGENT>0` 이면 `[긴급 N]` 접두). 현행 권한 `contents: write`·`pull-requests: write` 만으로 가능하고 사이트 파일 변경·검증 잡 추가는 없다.
2. `NEEDS_REVIEW == '0'` 실행에서는 열린 `auto/review-*` PR 을 자동 close(경고 해소 확인 주석) — 낡은 경고 PR 이 쌓이지 않게 한다.
3. PR 생성이 실패하면 조용히 넘기지 말고 `::warning title=NEEDS_REVIEW 표면화 실패` annotation + Step Summary 링크를 남겨 최소한 Actions 화면에서 보이게 한다(현행 Step Summary 폴백 유지).

## 5. 검증 (211-A)

- `python3 scripts/build.py --clean` PASS · `python3 scripts/check_build.py` 오류 0 · 경고 0 (콘텐츠 123 · HTML 162)
- `python3 tests/run_js_tests.py` PASS
- `pytest tests/209a/ tests/211a/` PASS (209a 13 · smoke retry 8 · tft audit 15)
- 9묶음(새 `config.json`): `073f` all pass · `090` 36/0 · `091a` static 50/0 · runtime 59/0 · `109a` 통과 · `114a_ops` 14 passed · `120c` 4 passed · `124c` 3 passed · `141c` 12 passed · `143c` 2 passed
- 9묶음(구 `config.json` 3d03d28 값으로 임시 빌드): `073f` all pass · `090` 36/0 · `091a` static 49/0 · runtime 59/0 · `109a` 통과 · `114a_ops` 14 passed · `120c` 4 passed · `124c` 3 passed · `141c` 12 passed · `143c` 2 passed
- `python3 scripts/sync_tft_meta.py --check` → `[check] OK — 오류 0건`
