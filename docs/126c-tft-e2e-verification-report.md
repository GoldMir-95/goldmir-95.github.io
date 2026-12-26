# 126-C — TFT 전면 개편(126-B · PR #240) 실브라우저 4뷰포트 · 이미지 · 겹침 E2E 검증 리포트

- **판정: HOLD (PR #240 수정 필요 — 병합 전 §7의 H-1·H-2 필수)**
- **기준 `source`**: `708c247ad3f76f476188f8ddbeed1e8ec2dde6e8` (PR #237 머지 커밋)
- **검증 대상**: PR #240 `feat/126b-tft-redesign` head `585ab1c7c42597edf93b5d82a9dbb20a90113c86` (source + 1커밋, `site/extra/tft/index.html` 전면 개편)
- **작업 브랜치**: `test/126c-tft-e2e-and-layout-audit` (source 기준 · 테스트와 이 리포트만 커밋 · `dist/**` 미커밋 · PR #240 파일 무수정 · 병합·배포 없음)
- **실브라우저 검증 빌드**: detached 워크트리 `/workspace/work/126c-test` (`585ab1c7`)
  - `python3 scripts/build.py --clean` → OK · `check_build.py` **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) · `verify_images.py` **오류 0 · 경고 0** · `run_js_tests.py` "모든 스크립트 동작 확인" rc 0
- **검증 도구**: Playwright Chromium (headless, Linux) — 로컬 `dist/` 정적 서빙 · Data Dragon(외부 CDN) 네트워크 정상 + 차단 두 시나리오
- **검증 시각**: 2026-12-26 13:3x KST
- **테스트**: `tests/126c/test_126c_tft_e2e.py` — **142 passed · 0 failed · 13 known-HOLD**

실행 방법(검증 빌드의 `dist`를 지정):

```bash
LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu \
  python3 tests/126c/test_126c_tft_e2e.py \
    --dist /workspace/work/126c-test/dist \
    --shots /workspace/work/tft-126c-shots \
    --json /workspace/work/126c-data/e2e-result.json
# 126-B 수정 후에는 --strict 로 known-HOLD 까지 0건인지 확인
```

> 이 컨테이너에서는 Playwright Chromium이 `libnspr4`를 못 찾아 `LD_LIBRARY_PATH=/workspace/.deblibs/root/usr/lib/x86_64-linux-gnu` 가 필요합니다(HANDOFF.md·`tests/test_hub_scroll_browser.py` 메모와 동일). GitHub Actions Ubuntu에서는 불필요합니다.
> 스크립트는 126-B 개편(`#deck-rows .deck .dk-expand`)이 없는 빌드에서 종료 코드 **2**로 먼저 멈춥니다 — PR #240 결합 빌드에서만 의미가 있습니다.

---

## 0. 결론 요약

| 항목 | 결과 | 실측 |
|---|---|---|
| 경로 `/tft/` | **PASS** | 200 · 덱 11행 렌더 |
| 브리프의 `/ko/tft/`·`/en/tft/`·`/zh-Hant/tft/` | **해당 라우트 없음** | 전부 404 (TFT 허브는 ko 단일 `/tft/` · `hreflang` = ko + x-default만) — §2 |
| 4뷰포트 Above-the-fold (360·390·768·1280) | **PASS** | 스크롤 0에서 S티어 첫 덱 행이 뷰포트 안에 온전히 노출(하단 749/692/541/500px) · 컨트롤 바도 첫 화면 |
| 가로 스크롤 0 | **PASS** | 4뷰포트 × (초기·아코디언 확장·전체 확장) 모두 `documentElement.scrollWidth == clientWidth` (360/390/768/1280) |
| 이미지 로드(정상 네트워크) | **PASS** | 보이는 `<img>` 117/117(덱) · 310/310(전체 확장) · 177/177(모달) · 아이템 4서브패널 17/81/1/37 전부 `complete && naturalWidth>0` · **깨진 이미지 0 · 폴백 0** · Data Dragon 88개 URL 전부 HTTP 200 — §4 |
| 4×7 배치 보드 겹침 | **PASS** | 전 덱 11개 × 4행 × 7칸 = 308칸(유닛 88칸) · 초상화–이름·성급·아이템 **겹침 0** (4뷰포트) — §5 |
| 보드 셀 잘림 | **HOLD (P2)** | 360: 32칸 +5px · 390: 32칸 +4px · 768: 32칸 +2px(아이템 3슬롯) + 이름 ellipsis 8칸 · 1280: 0 — §5·H-3·H-4 |
| 헤더 vs 행 열 정합성 · 4대 지표 | **PASS (데이터 누락 기록)** | 1280 헤더 7열 == 행 7열 · 지표 라벨 일치 · `stats.win` 없음 → **1등 열·정렬 옵션 숨김**(날조 없음) · 1180px 이하는 헤더 숨김(반응형) — §6 |
| 인터랙션(검색·초성·0건·필터·정렬·비교) | **PASS** | 4뷰포트 전부 — §7 |
| console.error · pageerror (정상 네트워크) | **PASS** | 4뷰포트 모두 **0건** |
| **이미지 실패(CDN 차단) 시 pageerror** | **HOLD (P0)** | 뷰포트당 **83건** `TypeError: Cannot read properties of null (reading 'classList')` — 인라인 `onerror` (PR #240 신규) — §8·H-1 |
| **기본 라이트 테마 덱 행 가독성** | **HOLD (P0)** | 덱명/등급/지표값 대비 **1.14–1.38:1**(흰 배경 + 연회색 글자) · 지표 라벨 3.0:1 — §9·H-2 |
| 스크린샷 4장 | 저장 | `/workspace/work/tft-126c-shots/` (H-2로 라이트 테마 화면에 흰 바탕·희미한 글자가 그대로 보임) |

**PR #240은 현재 상태로 병합 HOLD.** PR #240 댓글(`[정정 · HOLD]` 2026-12-26T04:24:17Z, <https://github.com/GoldMir-95/goldmir-95.github.io/pull/240#issuecomment-8084458960>)의 인라인 `onerror` pageerror를 본 E2E가 그대로 재현했고(83건/뷰포트), 추가로 기본 라이트 테마 대비 붕괴(H-2)와 보드 셀 잘림(H-3·H-4)을 찾았습니다. H-1·H-2는 각각 1줄·1규칙 수정으로 해소 가능합니다(§10).

---

## 1. 검증 환경

| 항목 | 값 |
|---|---|
| `source` HEAD | `708c247ad3f76f476188f8ddbeed1e8ec2dde6e8` (PR #237) |
| PR #240 head | `585ab1c7c42597edf93b5d82a9dbb20a90113c86` (부모 `708c247a` · 2026-12-26 13:15 KST) |
| 워크트리 | `/workspace/work/126c-wt` = `test/126c-tft-e2e-and-layout-audit` (source) · `/workspace/work/126c-test` = detached `585ab1c7` (검증 빌드) |
| 뷰포트 | 360×800 · 390×844 · 768×1024 · 1280×800 |
| 외부 네트워크 | 정상(Data Dragon 200) / 차단(비로컬 요청 abort) 두 시나리오 |
| 변경 파일 | 신규 `tests/126c/test_126c_tft_e2e.py` · `docs/126c-tft-e2e-verification-report.md` 뿐 (`CHANGELOG.md`·`HANDOFF.md` 미수정 — #238/#239/#240 과의 문서 충돌 회피) |

---

## 2. 경로 실측 — 브리프의 URL과 실제 라우트

| 경로 | 로컬 빌드(126-B 결합) | 라이브(2026-12-26) | 비고 |
|---|---|---|---|
| `/tft/` | **200** | 200 | 유일한 TFT 허브 |
| `/ko/tft/` | 404 | 404 | 없음 |
| `/en/tft/` | 404 | 404 | 없음 |
| `/zh-Hant/tft/` | 404 | 404 | 없음 |
| `/zh-hant/tft/` | 404 | – | 없음 |

- 빌드 설정(`scripts/build.py`)의 TFT 허브는 `"lang": "ko"` 단일 허브이며, 생성 HTML의 `<link rel="alternate" hreflang>` 도 `ko` · `x-default` 두 개뿐입니다(`data-i18n` 없음).
- 따라서 브리프의 3개 언어 경로(`/ko/tft/`·`/en/tft/`·`/zh-Hant/tft/`)는 **검증 불가가 아니라 대상이 존재하지 않습니다**. 다국어 TFT 허브를 만들지 않은 것은 126-B의 범위가 아니며, 테스트는 `/tft/` 단일 허브로 모든 항목을 검증하고 세 경로에 대해서는 404(없음)를 기록·확인합니다.
- 헤더 언어 메뉴는 `/tft/`(한국어) · `/en/` · `/zh-hant/` 홈으로 이동합니다.

---

## 3. 4뷰포트 실측 요약

### 3.1 첫 화면(Above the fold) · 가로 넘침

| 뷰포트 | 스크롤 0 첫 덱 행 top–bottom | 첫 행 티어 | 첫 화면에 보이는 덱 행 | 컨트롤 바 bottom | 문서 `scrollWidth/clientWidth` | 헤더(`.deck-head`) 표시 |
|---|---|---|---|---|---|---|
| 360×800 | 530 → 749px (완전 노출) | S · “1 전쟁기계 애쉬 리롤” | 2 | 530 (≤800) | 360 / 360 | none (반응형 카드) |
| 390×844 | 530 → 692px (완전 노출) | S · 동일 | 2 | 530 (≤844) | 390 / 390 | none |
| 768×1024 | 407 → 541px (완전 노출) | S · 동일 | 5 | 407 (≤1024) | 768 / 768 | none (<1181) |
| 1280×800 | 410 → 500px (완전 노출) | S · 동일 | 5 | 379 (≤800) | 1280 / 1280 | **grid (7열)** |

- 가로 넘침은 **초기 / 아코디언 확장 후 / 11덱 전체 확장 후** 세 상태 모두에서 0: `documentElement.scrollWidth == clientWidth`, `body.scrollWidth == clientWidth`, 행(`.deck`) `scrollWidth<=clientWidth`, 확장 패널·보드도 동일(예: 390 패널 368/368 · 보드 342/342, 1280 패널 1246/1246 · 보드 644/644).
- 칩 가로 스크롤(`.deck-chipscroll`)은 설계상 내부 스크롤(허용)이며 페이지 폭을 넓히지 않습니다.

### 3.2 표 카드 배치(참고)

- 1280: 7열 그리드 `tier | name | units | items | stats(3) | cmp | exp`, 헤더와 동일 grid-area.
- ≤1180: `tier name cmp exp / units units units items / stats stats stats` 3행 카드형 + 헤더 숨김(설계). 행마다 자식 7개(등급·이름·유닛·아이템·지표·비교·펼치기)는 유지.

---

## 4. 이미지 전수 검사

### 4.1 정상 네트워크 — 깨진 이미지 0 · 폴백 0

| 상태(1280 기준) | 보이는 `<img>` | ok | 고유 URL | autoFail | img[data-nxs-failed] | `.is-broken` |
|---|---|---|---|---|---|---|
| 덱 탭 초기(스크롤로 lazy 전부 소진) | 117 | 117 | 66 | 0 | 0 | 0 |
| 덱 11종 전체 아코디언 확장 | 310 | 310 | 79 | 0 | 0 | 0 |
| 덱 상세 모달 | 177 | 177 | 72 | 0 | 0 | 0 |
| 아이템 탭/calc | 17 | 17 | 9 | 0 | 0 | 0 |
| 아이템 탭/matrix | 81 | 81 | 45 | 0 | 0 | 0 |
| 아이템 탭/inv | 1 | 1 | 1 | 0 | 0 | 0 |
| 아이템 탭/list | 37 | 37 | 37 | 0 | 0 | 0 |
| 증강 탭 · 초보 가이드 탭 | 1 · 1 | 1 · 1 | 1 · 1 | 0 | 0 | 0 |

- 360·390·768·1280 모두: 덱 목록 117/117 ok · 전체 확장 310/310 ok · `autoFail 0 · nxsFailed 0 · is-broken 0`.
- 네트워크 응답: 이미지 요청 **전부 HTTP 200**(뷰포트당 초기 67건 — 로고 2 + Data Dragon 65, 실패 0 · 4xx/5xx 0).
- 렌더 DOM의 `<img>` 총수는 250(덱 탭 기본) — 나머지는 숨겨진 아이템 탭(132)·패널 비확장분으로 `display:none` 이라 lazy 로드되지 않으며, 해당 탭·패널을 열어 전부 검사했습니다(표 참조).
- **이미지 URL 인벤토리**: Data Dragon `https://ddragon.leagueoflegends.com/cdn/16.24.1/img/` —
  - 챔피언 초상 **52개** (`champion/{Ashe,Ahri,Annie,Amumu,Bard,Braum,Briar,Camille,Draven,Ekko,Galio,Garen,Gnar,Graves,Illaoi,Jax,Jhin,KSante,Kaisa,Karthus,Kayle,Kayn,Kennen,Leona,Lillia,Locke,Lucian,Lulu,Lux,Malzahar,Mel,Mordekaiser,Nasus,Neeko,Olaf,Pyke,Qiyana,Samira,Seraphine,Swain,Syndra,Taric,Thresh,Vayne,Vi,Viego,Vladimir,Yasuo,Yone,Yorick,Zac,Ziggs}.png`)
  - 아이템 아이콘 **36개** (`tft-item/DA_*.png`, 데이터의 아이템 36종 전부 매핑)
  - 합 **88개 URL 전부 HTTP 200**(HEAD/브라우저 실제 로드 모두 확인). `Smeech`·`Alune`은 Data Dragon에 없어 코드의 `NO_DD` 로 자체 초상 폴백(위 52개에 미포함).
- **폴백으로 가려진 실패 URL: 0건.** (정상 네트워크에서 `data-nxs-auto-fail` 0 · `img[data-nxs-failed="1"]` 0 · `.is-broken` 0 — 폴백 UI가 통과를 가리는 경우 없음.)

### 4.2 Data Dragon 차단 시(폴백 시나리오) — 폴백은 동작, 런타임 에러 다수

| 뷰포트 | 실패 이미지 요청(고유) | 폴백 전환 `autoFail` | 깨진 alt 노출 | 가로 넘침 | 덱 11행 | 페이지 에러 |
|---|---|---|---|---|---|---|
| 360 | 65 | 116 | 0 | 0 | 11 | **83** |
| 390 | 65 | 116 | 0 | 0 | 11 | **83** |
| 768 | 65 | 116 | 0 | 0 | 11 | **83** |
| 1280 | 65 | 116 | 0 | 0 | 11 | **83** |

- 실패한 고유 URL 65개(예: `…/champion/Ahri.png`, `…/champion/Annie.png`, `…/champion/Ashe.png`, `…/tft-item/DA_Deathblade.png` 등 — 88개 URL 중 첫 화면에서 요청된 65개, 나머지는 lazy 대기).
- 폴백(NXS 자체 초상)은 정상 동작: 116개 초상이 `data-nxs-auto-fail` 로 교체, 깨진 alt 노출 0, 레이아웃·가로 넘침 유지.
- **그러나 뷰포트마다 83건의 `pageerror`**: `TypeError: Cannot read properties of null (reading 'classList')` — §8·H-1.

---

## 5. 아코디언 · 4×7 배치 보드

| 뷰포트 | 보드(덱) | 행×칸 | 유닛 칸 | 겹침(초상화 vs 이름·성급·아이템) | 셀 넘침(`scrollWidth>clientWidth`) | 이름 텍스트 잘림(ellipsis) | 비고 |
|---|---|---|---|---|---|---|---|
| 360 | 11 | 4×7 | 88 | **0** | **32칸, 최대 +5px** | 0 (이름 표시 안 함) | 아이템 3슬롯 46px > 셀 내부 37px |
| 390 | 11 | 4×7 | 88 | **0** | **32칸, 최대 +4px** | 0 (이름 표시 안 함) | 아이템 3슬롯 46px > 셀 내부 41px |
| 768 | 11 | 4×7 | 88 | **0** | **32칸, 최대 +2px** | **8칸** | 이름 표시(88칸) · 셀 내부 45px |
| 1280 | 11 | 4×7 | 88 | **0** | 0 | 0 | 완전 통과 |

- 첫 덱(전쟁기계 애쉬) 1개 확장 기준: 4행×7칸 · 유닛 8칸 · 겹침 0 · 보드 초상화 20개 전부 로드 · 보드 폭 314/344/372/646px(뷰포트별)로 패널 안에 정상 수용.
- **셀 넘침의 원인**: `.bcell .dg-items`(아이템 14px ×3 + gap 2×2 = **46px**)가 좁은 셀의 내부 폭(360: 37px · 390: 41px · 768: 45px)을 넘어 `.bcell{overflow:hidden}` 으로 양옆이 잘립니다(360에서 좌우 4px씩). 아이템 3개를 든 캐리 유닛 칸(전 덱 합 32칸)에서만 발생, 1280(셀 86px)은 0.
- **768 이름 ellipsis 8칸**: `블라디미르(64/41)` · `그레이브즈(64/41)`×(2) · `드레이븐(52/41)`×(2) · `모데카이저(64/41)` · `일라오이(52/41)` · `브라이어(52/41)` — CSS `.dg-cap{text-overflow:ellipsis;white-space:nowrap}` 로 셀을 넘지 않게 잘림. 5자 이상 유닛명이 41px 안에 안 들어갑니다.
- **≤430px(360·390)은 `.bcell .dg-cap{display:none}`** — 유닛 이름을 아예 표시하지 않는 설계(주석: “모바일 협소: 이름 대신 초상화+아이템 슬롯, 이름은 title/아래 유닛 목록에서 확인”). 따라서 그 뷰포트의 “초상화-이름 겹침 0”은 이름이 표시되지 않아 자명하게 0이며, 이름 확인은 `title`·행 유닛 목록·덱 상세 모달로 가능합니다.
- 보드·패널 가로 넘침 0(전 뷰포트). 360·390의 `outBox 32칸` 은 위 아이템 슬롯 넘침과 동일 원인입니다.

---

## 6. 테이블 헤더 vs 행 열 정합성 · 4대 지표

- **1280(헤더 표시)**: 헤더 7열 `등급 · 덱 · 시너지·유닛 · 캐리 아이템 · [평균 등수|픽률|순방] · 비교 · 펼치기` == 행 7개 셀의 grid-area(`tier … exp`) · 모든 행(11/11)의 지표 라벨 `평균 등수|픽률|순방` 일치.
- **≤1180**: 헤더는 `display:none`(3행 카드형 설계). 행마다 7개 셀·지표 3개 라벨은 동일하게 유지.
- **1등(win) 열·정렬 옵션 숨김 — 데이터 누락으로 정상 처리**:
  - 내장 데이터 `#tft-data` 의 `decks[*].stats` 키 = `avg, pick, top4, games` → **`win` 없음**.
  - 헤더 지표 span = `평균 등수, 픽률, 순방` (1등 없음), 정렬 옵션 = `tier, avg, top4, pick` (`win` 없음) — 헤더·정렬·행이 모두 일관.
  - `units[*]` 에 **`cost` 필드 없음** → 코스트 테두리 색상 미적용(날조 없음, CSS 준비만 됨).
  - 데이터에 `win`/`cost` 가 추가되면 `deckStatCols()` 가 자동으로 열을 되살리게 되어 있습니다(PR #240 설계대로 동작).
- PR #240 본문의 “stats.win(1등률)·유닛 cost 필드 없음 → 1등 열/정렬 숨김” 서술과 실측이 일치합니다.

---

## 7. 인터랙션 (4뷰포트 전부 통과)

| 동작 | 결과 |
|---|---|
| 검색 일반 `애쉬` | 1덱(전쟁기계 애쉬 리롤) — 덱명·유닛 매칭 |
| 검색 초성 `ㅇㅅ` | 3덱(애쉬·드레이븐·비에고 — 유닛/특성 초성 매칭) 중 애쉬 포함 · ㅃ 누락 수정 반영 |
| 검색 0건 `없는덱zzz` | 빈 상태 “조건에 맞는 덱이 없습니다. 필터 초기화” + 버튼 → 11덱 복원 |
| 티어 필터 S / A | 5덱(S) → 6덱(A) · `aria-pressed=true` · 카운트 `5/11덱` · 초기화 버튼 표시 → 클릭 시 11덱 |
| 운영 필터 `리롤` | 5덱 전부 `리롤` · 초기화 11덱 |
| 특성 필터 `전쟁기계` | 5덱 전부 시너지에 전쟁기계 포함 · 초기화 11덱 |
| 정렬 `avg` / `pick` / `top4` / `tier` | `[4.14, 4.25, 4.25, 4.27, 4.28, 4.30, 4.35, 4.35, 4.37, 4.40, 4.41]` 오름차순 · 픽률/순방 내림차순 · S 5 → A 6 |
| 비교 체크박스 | 1덱 → 안내, 2덱 → 표(3열: 지표+2덱) · 3덱 → 표 4열 · **4번째 클릭 무시(3덱 유지)** · `비우기` → 숨김·해제, 11덱 유지 |

조작 후에도 console.error 0 · pageerror 0 (정상 네트워크).

---

## 8. 콘솔 에러 · 페이지 에러

| 시나리오 | console.error | pageerror |
|---|---|---|
| 정상 네트워크 (4뷰포트 본 흐름 + 전체 확장 + 인터랙션) | **0** | **0** |
| 전체 탭/서브패널/모달 (1280) | 0 | 0 |
| **Data Dragon 차단 (4뷰포트 전부)** | 네트워크 `ERR_FAILED` 로그(차단에 의한 것) | **83건/뷰포트** `Cannot read properties of null (reading 'classList')` |

- 차단 시 83건은 모두 같은 에러이며 챔피언 초상 `<img>` 의 인라인 `onerror` 에서 발생합니다 — 아래 H-1.
- 정상 네트워크에서는 CDN 이 전부 200이라 이 핸들러가 발동하지 않아 0건으로 보입니다. PR #240 댓글의 “80+ pageerror”는 브라우저가 외부 요청을 차단(오프라인·프록시·CI 스크린샷 워크플로처럼 비로컬 abort)한 상태와 같은 조건이며 본 테스트가 재현합니다.

---

## 9. 발견 이슈 및 수정 제안

### H-1 (P0 · HOLD) — 이미지 실패 시 인라인 `onerror` 가 `pageerror` 83건/뷰포트 발생 (PR #240 신규)

- **현상**: Data Dragon 이미지가 하나라도 실패하면 뷰포트마다 83건 `TypeError: Cannot read properties of null (reading 'classList')`.
- **원인**: PR #240 이 `champIco()` 에 추가한 인라인 핸들러가 공용 NXS 이미지 폴백과 충돌합니다.
  ```js
  // site/extra/tft/index.html champIco() (PR #240 신규)
  ' onerror="this.alt=\'\';this.parentNode.classList.add(\'is-broken\')"'
  ```
  `assets/js/nexa-image-system.js` 의 `document.addEventListener("error", …, true)`(캡처) 가 먼저 `autoFail(img)` 를 실행하며 `img.parentNode.replaceChild(el, img)` 로 `<img>` 를 DOM에서 분리합니다. 그 뒤 인라인 `onerror` 가 실행되며 `this.parentNode` 가 이미 `null` → `classList` 접근에서 TypeError. (아이템 아이콘은 `onerror="NXS.fail(this)"` 라 `parentNode` 가드가 있어 안전.)
- **영향**: 정상 네트워크에서는 0건이지만, 오프라인·CDN 장애·외부 요청 차단(예: `.github/workflows/pr-screenshots.yml` 은 비로컬 요청을 abort) 환경에서 콘솔이 페이지 에러로 가득 찹니다. 폴백 표시 자체(`NXS.autoFail`)는 정상 동작합니다.
- **권장 수정 (1줄, PR #240 댓글과 동일)**:
  ```js
  ' onerror="this.alt=\'\';if(this.parentNode)this.parentNode.classList.add(\'is-broken\')"'
  ```
  (더 근본적으로는 NXS `autoFail` 이 이미 `data-fb` 초상으로 교체하므로 인라인 onerror 자체를 제거해도 됩니다 — 다만 `is-broken` 스타일 호환을 위해 위 가드 1줄이 최소 변경.)
- **검증**: 수정 후 `tests/126c/test_126c_tft_e2e.py --strict` 의 G4(4뷰포트 CDN 차단) pageerror 0 기대.

### H-2 (P0 · HOLD) — 기본(라이트) 테마에서 덱 행 배경이 흰색으로 덮여 글자가 거의 안 보임

- **현상**: 첫 방문 기본 테마(`<html data-theme="light">`)에서 표 카드는 의도한 다크(#0e1017)가 아니라 **흰 배경(#ffffff)** 이 되고, 126-B가 넣은 글자색은 밝은 색 그대로여서 덱명·등급·지표값 대비가 사실상 0에 가깝습니다. 컨트롤 바·헤더(#12141f)와 확장 패널(#0b0d14)만 다크.

  | 텍스트 | 라이트(기본) 대비 | 다크 대비 |
  |---|---|---|
  | 덱명 `.dk-name strong` (15px) | **1.14 : 1** | 16.7 : 1 |
  | 등급 배지 `.tier` | **1.38 : 1** | 13.75 : 1 |
  | 지표 값 `.dk-stat b` | **1.38 : 1** | 13.75 : 1 |
  | 지표 라벨 `.dk-stat span` | **3.0 : 1** | 6.34 : 1 |
  | 순번 `.dk-rank` | **3.0 : 1** | 6.34 : 1 |
  | 헤더 지표 `.deck-head` | 6.12 : 1 (다크 헤더) | 6.12 : 1 |

  (WCAG AA 본문 기준 4.5 : 1 — 덱명·등급·지표값은 헤더·버튼보다 먼저 눈에 들어와야 할 핵심 텍스트입니다.)
- **원인**: 126-B 인라인 CSS `html[data-nxs-game="tft"] .tft-tablecard{ background:#0e1017; … }` 특이도 (0,2,1) 인데, 페이지 `<head>` 뒤에 로드되는 `assets/css/nexa-chrome.css` 의 `html[data-theme="light"] .nx-card{ background:#ffffff; … }` 도 (0,2,1) 이고 **캐스케이드 순서상 나중**이라 라이트 테마에서만 덮어씁니다(다크 테마는 `html[data-theme="dark"] .nx-card` 배경이 어두워 문제가 드러나지 않음).
- **권장 수정 (1규칙)**: 인라인 스타일에서 특이도를 한 단계 올립니다.
  ```css
  html[data-nxs-game="tft"] .nx-card.tft-tablecard{background:#0e1017}
  ```
  Playwright에서 이 규칙을 주입해 계산 배경이 `rgb(14,16,23)` 으로 돌아오고 대비 16.7:1이 되는 것을 확인했습니다(수정 전 `rgb(255,255,255)`). 대안은 `nexa-chrome.css` 의 라이트 `.nx-card` 규칙 뒤에 `html[data-theme="light"] .tft-tablecard.nx-card{background:#0e1017}` 추가.
- **스크린샷**: `/workspace/work/tft-126c-shots/tft-desktop-1280-top.png` · `tft-mobile-390-top.png` 에 문제 화면이, `/workspace/work/126c-data/light-1280-fixed.png` 에 위 1규칙 적용 후 화면이 보관되어 있습니다. 126-B 수정 후 4장을 다시 찍어야 합니다.

### H-3 (P2 · HOLD) — 4×7 보드 아이템 3슬롯이 좁은 셀에서 잘림 (360/390/768)

- 360: 32칸 +5px(셀 내부 37px vs 슬롯 46px, 좌우 4px씩 잘림) · 390: 32칸 +4px · 768: 32칸 +2px · 1280: 0.
- 원인: `.bcell .dg-items .ico{width:14px;height:14px}` ×3 + gap 2×2 = 46px > 셀 내부 폭.
- 제안: `@media (max-width:1180px){ .bcell .dg-items{gap:1px} .bcell .dg-items .ico{width:12px;height:12px} }`(46 → 38px, 360 셀 내부 37px는 12px·gap 0.5 로) 또는 ≤430에서 아이템 아이콘을 11–12px로 축소. 1280 은 영향 없음.

### H-4 (P2 · HOLD) — 768px에서 긴 유닛 이름 8칸 ellipsis

- `.dg-cap` 이 41px 폭에 5자(블라디미르·그레이브즈·모데카이저 등)를 담지 못해 `…`로 잘립니다(8칸: 블라디미르·그레이브즈×2·드레이븐×2·모데카이저·일라오이·브라이어).
- 제안: 761–1180 구간에서 `.bcell .dg-cap{font-size:10.5px}` 또는 보드 셀 최소 폭 확보(보드 `padding` 축소) / 2줄 허용(`white-space:normal;line-height:1.15`). 유닛명은 `title`·상세 모달에도 있어 치명적이진 않아 P2.

### H-5 (정보) — ≤430px 은 유닛 이름 미표시(설계)

- `.bcell .dg-cap{display:none}` (max-width 430). “초상화-이름 텍스트 겹침 0”은 이름이 없어 자명하게 0. 이름 확인 수단(`title`, 행 유닛 목록, 상세 모달)은 존재. 브리프의 “이름 겹침 0”을 ‘이름이 보이는 상태에서 겹침 0’으로 해석하면 768·1280에서 충족(0건).

### H-6 (문서 정합성) — 브리프 경로·문서 충돌

- 브리프의 `/ko/tft/`·`/en/tft/`·`/zh-Hant/tft/` 는 빌드에 없음(§2). TFT는 `/tft/` ko 단일 허브.
- PR #240 댓글이 지적한 `CHANGELOG.md`·`HANDOFF.md` 충돌 2파일은 이 PR에서 건드리지 않았습니다.

---

## 10. PR #240 병합 전 체크리스트

1. [필수] H-1: `champIco()` 인라인 `onerror` 에 `if(this.parentNode)` 가드 (또는 인라인 제거).
2. [필수] H-2: 라이트 테마에서도 `.tft-tablecard` 배경 #0e1017 유지(특이도 1단계 상향 규칙).
3. [권장] H-3/H-4: ≤768 보드 아이템 슬롯·긴 이름 잘림 정리.
4. [재검증] `python3 tests/126c/test_126c_tft_e2e.py --dist <PR 빌드 dist> --strict` → **0 failed · 0 known-HOLD** · 스크린샷 4장 재촬영(라이트 테마 첫 방문 화면).

---

## 11. 산출물

- 테스트: `tests/126c/test_126c_tft_e2e.py` (이 브랜치)
- 리포트: `docs/126c-tft-e2e-verification-report.md` (이 브랜치)
- 스크린샷(워크스페이스, 미커밋):
  - `/workspace/work/tft-126c-shots/tft-desktop-1280-top.png`
  - `/workspace/work/tft-126c-shots/tft-desktop-1280-expanded.png`
  - `/workspace/work/tft-126c-shots/tft-mobile-390-top.png`
  - `/workspace/work/tft-126c-shots/tft-mobile-390-expanded.png`
- 원시 결과: `/workspace/work/126c-data/e2e-result.json` · 실행 로그 `/workspace/work/126c-data/e2e-run.log` · 대비 측정 `/workspace/work/126c-data/contrast.txt` · 원인/수정 확인 이미지 `/workspace/work/126c-data/light-1280-fixed.png`
