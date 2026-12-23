# 091-B / 092-B / 094-B 게임 도구 검색 진입 페이지 — 공개 판정

## 0. 094-B 판정: 3건 모두 `published` (2026-12-23, 기준 source `4cef4c1`)

092-B가 보류한 공통 인터페이스를 구현해 도구 3종을 공개로 올렸다.

| 도구 | 독립 URL | renderer | 원본(단일 소스) | 초기 HTML + 인페이지 계산 |
|---|---|---|---|---|
| 롤토체스 아이템 조합 계산기 | `/tft/item-combiner/` | `tft-item-combiner` | 허브 `tft-data`(재료 8·완성템 36·패치 19.2) + `itemImages` 아이콘 매핑 파싱 | 대표 예시 사전 렌더링, 8×8 조합표, 36종 상세표, 재료 2개 계산·보유 재료 역검색(허브와 같은 `nexa:tft:inv:v1`) |
| 원신 원소 반응표 | `/genshin/elemental-reactions/` | `genshin-reactions` | 허브 `genshin-data` JSON 블록(094-B에서 인라인 `REACTIONS`/`RESONANCE`를 이전, 허브 JS도 같은 블록을 읽음) | 증폭 순서표 4행, 반응 15종(종류별 분리·상태 배율 없음), 달빛·별빛 5종, 공명 8종, 부착/공격+EM 계산, 파티 원소 반응·공명 계산 |
| 포켓몬 18타입 상성 계산기 | `/pokemon/type-calculator/` | `pokemon-type-chart` | 허브 `pkm-data`(`types`+`chart`, 방어 기준) | 대표 예시 2건, 방어표 18행, 18×18 매트릭스, 방어 타입 1~2개 배율·자속 계산 |

- 인터페이스: 선언 `content: {renderer, source:{hub, block}}`만 추가하고 데이터는 선언에 복사하지 않는다.
  `resolve_tool_pages()`가 허용 목록·원본을 검증하고, **`published`인데 `content`가 없으면 빌드 중단**이다.
  렌더러는 `scripts/tool_content.py` 순수 함수, 전용 자산은 `site/static/js/tool-pages.js`·
  `site/static/css/tool-pages.css`(content 있는 도구 페이지에만 로드, `render_page(extra_css=...)` 통로).
- 원본이 깨지면(조합 누락·덱 참조 오류·아이콘 매핑 불일치·chart 값 오류 등) 빈 표를 내보내지 않고 빌드가 멈춘다.
  TFT 사용처는 **유닛 수 + 덱 수 병기**로 정의를 고정했다(허브의 칸 수 표기와 다를 수 있음 — 허브 라벨 통일은 후속).
  원신 `possibleReactions()`도 `requires`/`counterparts`를 읽어 물 없는 만개·쇄빙 과장을 고쳤다.
- 쿠폰 연결점: `scripts/coupon_pages.py`가 있으면 빌더가 `register_coupon_pages(site)`를 **1회** 호출한다
  (`maybe_register_coupon_pages`). 모듈이 없으면 무동작, 있으면 import·실행 오류를 숨기지 않는다.
  쿠폰 모듈은 `site.tool_pages`에 항목을 추가/반환하고 `site.tool_content_renderers["redeem-codes"]`에
  렌더러(`callable(site, tool) -> str`)를 등록하면 같은 본문 통로를 쓴다. 이번 작업에서 쿠폰 파일은 만들지 않았다.
- 검사: `check_build.py check_tool_content()`가 원본 대조 건수(36/64, 15/8/5, 18/324)·대표 예시·
  선언 숫자/날짜를 검사하고, `tests/094b`(파이썬 14 + JS 29)가 정답·예외·쿠폰 연결점을 고정한다.
- **실브라우저 390/1280 검수는 미검증**이다(이 환경에서 라이브 브라우저 불가). 배포 전 직접 진입·새로고침·
  대표 입력·뒤로가기·가로 오버플로 0·콘솔 에러 0을 확인해야 한다. 아래 1~6장은 091-B/092-B 당시 기록이다.


기준: PR #154 `feat/091b-tool-pages` (base PR #152 `feat/p1-launch-seo-foundation` `b1a75e7b`, #154 HEAD `8ddeeaf`). 092-B에서 #154를 보강한다. 담당 범위는 `data/tool-pages.json`, 해당 허브 3개, 도구 전용 템플릿·스타일, `tests/091b`, 이 문서뿐이며 공통 빌더·분석·개인정보·사이트맵 파일은 바꾸지 않았다. 병합·배포 없음.

## 1. 판정: 3건 모두 `draft` (공개 보류)

| 도구 | 독립 URL(예정) | 앵커 | 판정 | 원본 데이터(단일 소스) · 확인 |
|---|---|---|---|---|
| 롤토체스 아이템 조합 계산기 | `/tft/item-combiner/` | `#tab-items` | **draft** | `site/extra/tft/index.html`의 `tft-data` JSON: 재료 8종·완성템 36종, 패치 19.2, checked 2026-12-20 |
| 원신 원소 반응표 | `/genshin/elemental-reactions/` | `#tab-reactions` | **draft** | `site/extra/genshin/index.html` 인라인 `REACTIONS` 15종·`RESONANCE` 8종, 확인 2026-12-23 |
| 포켓몬 18타입 상성 계산기 | `/pokemon/type-calculator/` | `#tab-type` | **draft** | `site/extra/pokemon/index.html`의 `pkm-data` JSON: 타입 18종·`chart` 18×18, 시즌 M-9, 확인 2026-12-23 |

이유는 도구 자체가 아니라 **공통 빌더 제한**이다. #152 빌더 원문 확인 결과:

- `resolve_tool_pages()`는 선언에서 `id/hub/slug/anchor/status/lang/title/description/lede/updated/cat/keywords/aliases`만 남기고 **그 외 필드는 버린다**. 본문·표·예시를 실을 필드가 없다.
- `tool_page_body()`가 만드는 본문은 빵부스러기 + H1 + `esc(lede)` **한 문단** + 안내문 + "허브에서 도구 열기" 버튼 + 관련 링크뿐이다. 표·목록·계산 예시 섹션을 넣을 자리가 없다.
- 따라서 `published`로 두면 초기 HTML만으로는 재료표·반응별 순서/배율·복합 타입 계산 결과를 얻을 수 없는 랜딩+버튼 페이지가 된다. `lede`에 표 전체를 욱여넣는 것은 원본 데이터의 중복 관리이자 한 문단짜리 가독성 붕괴라 하지 않았다. 대표 예시 1건씩만 `lede`에 넣었다(아래 2장, 원본 대조 완료).

지시대로 실질 콘텐츠 구현이 불가한 항목은 `draft`로 내리고, 필요한 최소 인터페이스를 3장에 보고한다. `draft`는 페이지·sitemap·검색 색인·허브 내부링크를 만들지 않으므로 운영 화면 변화가 없다.

## 2. 대표 입력·정답 (원본 데이터로 대조한 값)

- TFT: 곡궁(`bow`) + 쓸데없이 큰 지팡이(`rod`) = **구인수의 격노검**, 효과 "매초 공격 속도 7% 획득(중첩)". `tft-data.items` 36건 중 `a=bow,b=rod` 1건과 일치.
- 원신: 물 부착 후 불 공격 = 증발 **1.5배**, 불 부착 후 물 공격 = **2.0배** (`REACTIONS` 증발 `mult: "1.5× · 2.0×"`, desc의 순서 설명과 일치). 융해는 반대 순서로 2.0/1.5배. 예외로 빙결·결정은 피해 반응이 아닌 상태/보호막 계열(`kind: 상태`, 배율 `—`)이라 배율표에서 분리해야 한다.
- 포켓몬: 물·페어리 방어 = 전기·풀·독 **×2**, 드래곤 **×0**, 불꽃·물·얼음·격투·벌레·악 ×0.5 (`pkm-data.chart`의 방어 행 곱셈으로 재계산해 일치). 보정 범위: 허브 계산은 타입 상성 곱셈만 하며 **특성·도구 등 타입 외 보정은 반영하지 않는다**.

## 3. 필요한 최소 인터페이스 (공통 빌더 담당에게 요청)

선언에 선택 필드 하나와 렌더러 등록만 추가하면 된다. 데이터는 선언에 복사하지 않고 빌드 시 원본에서 읽는다.

```json
"content": {
  "renderer": "tft-item-combiner",
  "source": { "hub": "tft", "block": "tft-data" }
}
```

1. `resolve_tool_pages()`가 `content.renderer`(허용 목록)와 `content.source`를 보존·검증한다. `published`인데 `content`가 없으면 빌드를 중단한다(얇은 랜딩 재발 방지).
2. `tool_page_body()`가 lede와 CTA 사이에 렌더러가 만든 정적 섹션(표·예시·범위 안내)을 삽입한다. 렌더러는 원본 단일 소스에서만 읽는다.
   - `tft-item-combiner`: `tft-data`의 재료 8종×완성템 36종 조합표 + 대표 예시.
   - `genshin-reactions`: 반응 15종(순서·배율·종류, 상태 계열 분리) + 공명 8종. 단 원본이 인라인 JS 상수라, 먼저 허브 담당이 `tft-data`/`pkm-data`처럼 JSON 블록(`id` 지정)으로 옮기거나 빌더가 읽을 수 있는 형태로 단일화해야 한다.
   - `pokemon-type-chart`: `pkm-data.chart` 18×18 표 + 복합 타입 예시(물·페어리) + "특성·도구 보정 미반영" 범위 안내.
   - `redeem-codes`(4장 후보용): `nexa-shared-data.js`의 활성/만료 목록을 게임으로 걸러 초기 HTML에 싣고, 만료 판정은 기존 분류 규칙과 같은 기준으로 빌드 시점 + 화면 재방문 시점에 적용한다.
3. `check_build.py check_tool_pages()`가 렌더된 표의 건수(36 / 15+8 / 18×18)와 대표 예시 정답이 원본과 같은지 검사한다. 원본이 바뀌면 표와 검사가 함께 따라간다.

이 인터페이스가 들어오면 3건을 `published`로 올리고 5장의 실브라우저 검증을 마친 뒤 공개 판정을 다시 한다.

## 4. 쿠폰센터 우선 — 게임별 리딤코드 진입점 후보 2개 (문서 선정만, 신규 페이지 없음)

검색 유입 실측상 쿠폰센터가 우선이라는 전제에서, 기존 `/codes/`(전 게임 통합)와 겹치지 않는 게임별 진입점 후보를 데이터 최신성·만료 처리·기존 URL 중복 기준으로 골랐다. **이번 지시에서는 페이지를 만들지 않는다.**

| 후보 | 예정 URL | 근거 |
|---|---|---|
| 원신 리딤코드 | `/genshin/redeem-codes/` (앵커 `#tab-codes`) | 활성 21건 중 공식 11건으로 가장 두껍고, 공식 교환 페이지 `?code=` 자동 입력 지원 |
| 붕괴: 스타레일 리딤코드 | `/starrail/redeem-codes/` (앵커 `#tab-codes`) | 활성 10건 중 공식 7건, 공식 교환 `?code=` 자동 입력 지원 |

- 데이터 최신성: 단일 소스 `site/static/js/nexa-shared-data.js`, 전체 점검 `VERIFIED_AT = 2026-12-21 16:00 KST`, 코드별 확인일은 각 `note`에 있다. 진입 페이지를 만들 때도 이 파일을 원본으로 삼고 코드 목록을 복사하지 않는다.
- 만료 처리: 기존 5단계 분류(공식 활성/제보 성공/미검증/만료 확인 중/만료 확정)와 기한 경과 자동 강등을 그대로 쓴다. 확인 중·기한 미정 코드는 임의로 만료 처리하지 않는다.
- 기존 URL 중복: `/codes/`는 전 게임 통합, 허브 `#tab-codes`는 탭 해시라 독립 URL이 아니다. slug를 `codes`로 쓰면 빌더의 예약 slug(`EXTRA_APPS`에 `codes` 존재)에 걸려 빌드가 중단되므로 `redeem-codes`를 쓴다. 제목·설명은 `/codes/`와 겹치지 않게 게임명을 앞에 둔다.
- 제외: 실버 팰리스(활성 6건 전부 제보, 공식 0건), 명조(활성 2건), 포켓몬 챔피언스(활성 1건)는 단독 진입 페이지로 얇다.
- 전제: 3장의 `content` 인터페이스(특히 `redeem-codes` 렌더러)가 먼저 있어야 초기 HTML에 코드 목록이 실린다. 그 전에는 선언조차 하지 않는다.

## 5. 검증 기록 (URL별)

실행한 것: 선언 JSON 파싱·상태/앵커/예시 대조를 로컬 스크립트로 확인했고, 허브 원본에서 탭 id 실존(`tab-items`/`tab-reactions`/`tab-type`)과 2장의 정답을 재계산했다. 테스트 명령은 `python3 -m unittest discover -s tests/091b -v`(저장소 체크아웃에서 실행; CI 워크플로는 이 unittest를 돌리지 않고 build·check_build·JS 테스트만 돌린다).

| 항목 | `/tft/item-combiner/` | `/genshin/elemental-reactions/` | `/pokemon/type-calculator/` |
|---|---|---|---|
| 상태 | draft — 페이지 생성 안 됨 | draft — 페이지 생성 안 됨 | draft — 페이지 생성 안 됨 |
| canonical/OG/H1 | 없음(의도된 부재) | 없음(의도된 부재) | 없음(의도된 부재) |
| sitemap·검색 색인·허브 내부링크 | 포함 안 됨(draft 격리) | 포함 안 됨(draft 격리) | 포함 안 됨(draft 격리) |
| 직접 진입·새로고침·뒤로가기·탭 열림·대표 입력 | **미검증** — 페이지가 없고 실브라우저 실행 불가 | **미검증** — 동일 | **미검증** — 동일 |
| 390/1280 스크린샷 | **없음** — 아래 사유 | **없음** — 아래 사유 | **없음** — 아래 사유 |

- 스크린샷·실브라우저 미실행 사유: 이 작업 환경에는 라이브 브라우저와 Chromium이 없고, draft라 찍을 페이지 자체가 없다. 통과로 쓰지 않는다.
- 재현 방법(인터페이스 도입 후): `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 -W error tests/run_js_tests.py` 통과 후 `dist/`를 정적 서버로 띄워 각 URL을 390×844·1280 폭에서 직접 진입→새로고침→허브 CTA로 탭 열림 확인→뒤로가기→2장의 대표 입력/정답 대조 순으로 확인하고, canonical/OG/H1 1개/내부 링크/`sitemap.xml`/검색 색인 포함을 산출물에서 grep으로 확인한다. `document.scrollWidth === document.clientWidth`, 콘솔 에러 0을 함께 본다.

## 6. CI

- 변경 전 #154 HEAD `8ddeeaf`: Build and test **실패**(run 51225422681), prepare/deploy skipped. base인 #152는 같은 검사가 성공이라, 실패는 `published` 3건 선언이 만든 산출물 쪽으로 좁혀진다. 정확한 실패 로그는 이 환경의 커넥터로 조회할 수 없어 원인을 단정하지 않는다.
- 이번 변경은 3건을 `draft`로 내려 산출물을 #152와 같은 상태(도구 페이지 0건)로 되돌리는 것이 CI 수정이다. 푸시 후 CI 결과를 완료 댓글에 기록한다.
