# 126-D — PR #243(`integ/238-241`) TFT 검증 · HOLD 잔여 최소 수리

- 검증 대상: PR #243 `integ/238-241` HEAD `67b5c32e` (base `source` `708c247a`)
  - 포함: PR #238(130-B), PR #239(UX 폴리시), PR #240(126-B TFT 리디자인), PR #241(126-A 메타 파이프라인), 127-B(`991d206b` P0 2건·보드 셀 잘림), 128~131-B(`67b5c32e`)
- 이 브랜치: `fix/126d-tft-768-name-cost7` (`67b5c32e` 위 1커밋) — Draft 제안, **병합·배포 없음**, `dist/**` 미커밋
- 검증 도구: `tests/126c/test_126c_tft_e2e.py` (PR #242의 126-C E2E를 이 브랜치에 포함, 126-A `win` 데이터·126-D 수정에 맞춰 기대값 갱신)

## 1. PR #243 (`67b5c32e`) 실측 결과 — 126-C E2E `--strict`

```
154 passed · 1 failed · 0 known-HOLD
```

- PASS: P0-1 `onerror` null 가드(CDN 차단 4뷰포트 pageerror **0건**), P0-2 라이트 테마 대비(덱명 16.7 · 등급 13.75 · 지표값 13.75 · 라벨 6.34 · 헤더 6.12, 카드 배경 `rgb(14,16,23)`), P2 보드 아이템 3슬롯 넘침(360/390/768 전부 0칸, 127-B 13px/11px), 126-A 4대 지표(평균 등수·픽률·1등·순방) 헤더=행 4열 일치·정렬 `win` 포함, 스미치 초상(HTTP 200 `tft-champion/DA_Smeech19.png`) 정상, 3성 별표 정상, 가로 스크롤 0, 이미지 310/310, console/pageerror 0.
- **FAIL 1건 (잔여)**: `[768] 전 덱 보드 이름 텍스트 잘림 0` — 768px에서 긴 유닛 이름 8칸이 `…`로 잘림
  (`그레이브즈×2 64/41`, `모데카이저 64/41`, `블라디미르 64/41`, `드레이븐×2 52/41`, `일라오이 52/41`, `브라이어 52/41`).
  원인: `.bcell .dg-cap{white-space:nowrap;text-overflow:ellipsis}` + 768px 셀 이름 폭 41px (H-4, 126-C 리포트 §9).
- 추가 확인(126-C 테스트 밖):
  - 7코스트 **스미치** 테두리 미적용 — `champIco` 의 `costCls` 가 1~5만 처리하고 `.cost-7` CSS 규칙이 없음(126-A 데이터는 `cost:7` 존재).
  - `pytest tests/126a/` — `test_win_column_now_has_data` 1건 실패: 126-B 개편으로 없어진 옛 정적 문구(`"평균 등수 · 순방 · 1등 · 픽률"`, `d.stats.win ? '<span class="dk-stat dk-win">`)를 기대.
  - `#deck-head-stats` 초기 HTML 이 3지표(평균 등수·픽률·순방)로 남아 JS 렌더 전과 불일치(JS가 4지표로 덮음).

## 2. 이 브랜치의 최소 수리 (1커밋)

| 항목 | 수정 |
|---|---|
| H-4 768px 이름 잘림 | `@media (min-width:431px) and (max-width:1180px){ .bcell .dg-cap{white-space:normal;overflow-wrap:anywhere;line-height:1.15;text-overflow:clip} }` — ellipsis 대신 2줄 줄바꿈(글자 크기 하한 11.5px 유지) |
| 7코스트 테두리 | `champIco` `costCls`: `cost === 7 ? ' cost-7'` + `.ico.cost-7{border-color:#e879f9}`, `.bcell.cost-7{border-color:#e879f9}`, `.ico.cost-7.is-broken::before{color:#f0a6ff}` |
| 126-A 테스트 | `test_win_column_now_has_data` 를 126-B 동적 `deckStatCols`(`{ key: 'win', label: '1등' }`) 기준으로 갱신 |
| 초기 헤더 | `#deck-head-stats` 정적 HTML 에 `<span>1등</span>` 추가(JS 렌더와 일치) |
| 회귀 가드 | `tests/127b/test_127b_tft_hold.py` 에 줄바꿈 규칙·cost-7 규칙 단언 추가 |
| E2E 포함 | `tests/126c/test_126c_tft_e2e.py` — 126-C(PR #242) 원본을 126-A `win`·126-D 수정에 맞춰 기대값만 갱신(1등 4열·win 정렬·top4 인덱스 3·G5c `rgb(14,16,23)` 문자열·fixed 항목 hold 해제) |

## 3. 수리 후 검증

- `python3 scripts/build.py --clean` → rc 0
- `python3 scripts/check_build.py` → 오류 0 · 경고 0 (콘텐츠 123 · HTML 162)
- `python3 tests/run_js_tests.py` → 모든 스크립트 동작 확인 rc 0
- `pytest tests/126a/ tests/127b/ tests/128_131b/` → 24 passed
- `python3 tests/087b/test_hubs_087b.py` → 31 passed · 0 failed
- `python3 tests/126c/test_126c_tft_e2e.py --dist dist --strict` → **155 passed · 0 failed · 0 known-HOLD**
- 126-A 데이터 노출(실브라우저 프로브): 5 케일 패스트 8 3번째 유닛 = 스미치 `DA_Smeech19.png` 로드 ok(폴백 아님) · 행 지표 `4.29 평균 등수 / 0.37% 픽률 / 9.11% 1등 / 55.2% 순방` · 코스트 클래스 cost-1..5 + cost-7 · 정렬 옵션 `tier, avg, top4, win, pick`
- 스크린샷 4장: `/workspace/work/tft-126d-shots/` (`tft-desktop-1280-top.png` · `tft-desktop-1280-expanded.png` · `tft-mobile-390-top.png` · `tft-mobile-390-expanded.png`)

## 4. PR #238 / #239 병합 충돌 사전 확인 (`git merge-tree`, 이 브랜치 HEAD 기준)

- PR #239 (`feat/ux-polish-12-26`): **충돌 0** (이미 PR #243에 포함)
- PR #238 (`fix/130b-backlog-audit-and-fixes`): 충돌 4파일 — `CHANGELOG.md`, `HANDOFF.md`, `docs/123a-four-core-games-sync-and-audit.md`, `tests/run_js_tests.py` (문서·기준선 테스트; 이미 PR #243에 포함된 내용과의 중복)
- 참고(원 브랜치 간): PR #238 vs PR #241 도 `docs/123a-four-core-games-sync-and-audit.md`·`tests/run_js_tests.py` 2파일 충돌 — `data/apps.json` 은 자동 병합.

## 5. 범위·유의

- 이 브랜치는 `integ/238-241` 위에 스택된 최소 수리 Draft PR — `source` 병합·운영 배포는 하지 않는다.
- `tests/126c/test_126c_tft_e2e.py` 는 PR #242 와 같은 경로다. #242 가 먼저 병합되면 이 브랜치의 기대값 갱신분만 재적용하면 된다.
- PR #240 원본 브랜치·PR #243 원본 브랜치·PR #241/#242 파일은 수정하지 않았다(새 브랜치만 생성).
- 초기 126-D 통합 실험 브랜치 `fix/126-tft-p0-polish`(로컬, 미푸시)는 이 PR #243 방식으로 대체되어 폐기한다.
