# 110-A — 검색 별칭·0건 안내 보강 및 실버 팰리스·원신·스타레일 정확도 재확인 (2026-12-24 저녁)

> 110-A · 2026-12-24 20:42~21:00 KST · Pickle
> 기준 `source` `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/110a-search-aliases-and-core-game-data`
> 근거: 드라이브 `NEXA 검색·쿠폰·온보딩 개선 운영팩 (109~110차)` 1~2번 · `NEXA AI 작업 지시 보드` `[백로그] 110~112차`
> 범위: `data/`·`tests/`·`docs/` 중심 최소 수정. 레이아웃·CSS·UI 스타일·`110-B`(뮤즈) 범위 무수정. 병합·운영 배포 없음.

---

## 1. 결과 0건 검색어 대응 별칭 보강 (운영팩 1번)

### 1.1 저장 위치와 반영 방식

- 별칭은 기존처럼 **`data/apps.json` 의 각 독립 허브 `aliases[]`** 에만 추가했습니다(별도 파일·새 구조 없음).
- 빌드는 기존 `app_search_entries()` 가 그 `aliases[]` 를 검색 색인(`dist/assets/data/search.json` 399항목)의
  - 허브(게임) 항목 `keys`
  - 하위 도구 항목 `keys`(기존 동작 유지)
  로 넣습니다. `scripts/build.py` 의 `GAME_SEARCH_ALIASES`(멀티게임 4종)와는 별개 경로라 수정하지 않았습니다.
- 기존 별칭은 그대로 보존하고, 목록에 없는 것만 뒤에 추가했습니다. 추가 후 `aliases[]` 에 중복·대소문자 중복 없음을 테스트로 확인합니다.
- 별칭 → 대상은 모두 **실재하는 허브 파일** `dist/{codes,silver-palace,lol,pokemon}/index.html` 과 1:1 로만 매핑됩니다. 깨진 경로·다른 게임 허브 중복 매핑 0건.

### 1.2 별칭 매핑표 (운영팩 1번 반영 결과)

| 게임/허브 | 대상 URL | 추가한 별칭 (`data/apps.json`) | 기존(보존) 별칭 예시 | 색인 반영 |
|---|---|---|---|---|
| 실버 팰리스 (Silver Palace) | `/silver-palace/` | `ㅅㅂㅍㄹㅅ`, `은색궁전`, `활력240`, `신시아`, `시계탑`, `거울시계` | 실버 팰리스, 실팰, silver palace, silverpalace, 실버팰리스, 추리 게임 | 게임 항목 `keys` 3언어(ko/en/zh-Hant) |
| LoL 증바람 (ARAM Mayhem) | `/lol/` | `ㅈㅂㄹ`, `증강3택`, `보석건틀릿` (`아수라장`은 기존부터 존재) | 롤, lol, league of legends, 리그오브레전드, 증바람, 아수라장, 칼바람, 무작위 총력전, aram, mayhem, 라이엇, riot | 〃 |
| 포켓몬 챔피언스 | `/pokemon/` | `ㅍㅋㅁ`, `상성표`, `4배약점` (`포챔스`는 기존부터 존재) | 포켓몬, 포켓몬 챔피언스, 포챔스, 포챔, pokemon, pokémon, champions, 포켓몬스터 | 〃 |
| 쿠폰/리딤코드 | `/codes/` | `코드`, `10M1NTRNR` (`쿠폰`, `리딤`은 기존부터 존재) | 리딤 코드, 리딤코드, 쿠폰, 쿠폰 코드, 리딤, 기프트 코드, 코드 만료, 쿠폰 만료, gacha codes 등 | 〃 |

- **`10M1NTRNR` 취급 원칙 유지**: 별칭은 검색어 → `/codes/` 이동 목적으로만 추가했고, 사이트의 **미검증(제보만)·공식 1차 출처 미확인** 분리 표기와 상태는 바꾸지 않았습니다(`/codes/`·캘린더·MY·SSOT 표기 그대로). 공식 출처가 확인되지 않아 승격하지 않았습니다.
- **초성 별칭**: `ㅅㅂㅍㄹㅅ`·`ㅈㅂㄹ`·`ㅍㅋㅁ` 은 초성 검색 로직(`search.js` 초성 일치)과도 겹치지만, 운영팩 표기를 색인 `keys` 에 명시해 두어 기존 초성 규칙 변경 없이도 확실히 잡히게 했습니다.

### 1.3 빌드 색인·실제 검색(`search.js filter`) 상위 결과 (2026-12-24 20:46 KST, `dist` 기준)

`dist/assets/data/search-88a0bc50bf.json` == `search.json` (399항목) · `__MIRSEARCH__.filter(entries, 별칭, lang, null, 10)` 실측. 3언어(ko/en/zh-Hant) 모두 1위가 대상 허브(`slug` 일치, URL 접두 일치)입니다.

| 별칭 | 1위 URL | 1위 제목 | 비고 |
|---|---|---|---|
| `ㅅㅂㅍㄹㅅ` · `은색궁전` · `활력240` · `신시아` · `시계탑` · `거울시계` | `/silver-palace/` | 실버 팰리스 | 6/6 대상 허브 1위 |
| `ㅈㅂㄹ` | `/lol/#tab-mayhem` | 증바람 3택 비교기 | `/lol/` 허브 하위 앵커(기존 104-A 초성 규칙 그대로) · 게임 항목 `/lol/` 도 색인에 존재 |
| `아수라장` | `/lol/aram-augment-tier/` | 롤 증바람 증강 티어·3택 비교 — 아수라장 증강 83종 등급·픽률 | `/lol/` 허브 하위 도구 페이지 · 게임 항목 `/lol/` 도 존재(기존 별칭 동작 유지) |
| `증강3택` · `보석건틀릿` | `/lol/` | 리그 오브 레전드 | |
| `ㅍㅋㅁ` · `포챔스` · `상성표` · `4배약점` | `/pokemon/` | 포켓몬 챔피언스 | 4/4 |
| `쿠폰` · `리딤` · `코드` · `10M1NTRNR` | `/codes/` | 리딤 코드 센터 | 4/4 |

- 같은 별칭을 소유한 **게임 항목**은 각 언어에서 해당 허브 1개뿐임을 테스트로 확인했습니다.
- 기존 104-A 초성 회귀(`ㅇㅅ`→원신, `ㅁㅈ`→명조, `ㅍㅋㅁ`→포켓몬, `ㅈㅂㄹ`→LoL)도 그대로 통과합니다.

---

## 2. 결과 0건 안내 문구 · 고정 CTA 3종 · 제보 PII 금지 (운영팩 2번)

### 2.1 문구 (ko / en / zh-Hant)

| 키 | ko | en | zh-Hant |
|---|---|---|---|
| `hub.search.empty` (홈 인라인) · `search.empty` (헤더 오버레이) | 검색 결과가 없습니다. 초성·띄어쓰기를 줄이거나 아래 인기 도구로 바로 이동해 보세요. | No results found. Try initials or fewer spaces, or jump straight to a popular tool below. | 找不到搜尋結果。可試試初聲、減少空格，或直接前往下方熱門工具。 |
| `search.empty_cta.codes` | 리딤 코드 센터 | Redeem Code Center | 兌換碼中心 |
| `search.empty_cta.silver` | 실버 팰리스 DB | Silver Palace DB | 白銀之城資料庫 |
| `search.empty_cta.lol` | LoL 증바람 3택 비교기 | LoL Mayhem augment picker | LoL 大亂鬥強化三選一 |
| `search.empty_pii` (제보 PII 금지) | 누락된 임무·코드 제보 시 이메일·전화번호 등 개인정보는 적지 마세요. | When reporting missing quests or codes, please don't include personal information such as your email or phone number. | 回報缺漏的任務或兌換碼時，請勿填寫電子郵件、電話號碼等個人資訊。 |

- 기존 키 `search.empty_tools`("인기 도구"/"Popular tools"/"熱門工具")·`search.empty_report`("찾는 정보가 없나요? 제보·문의하기")는 그대로 재사용합니다.
- 고정 CTA 3종의 링크(언어 공통 허브 주소, 순서 고정): **리딤 코드 센터 `/codes/` → 실버 팰리스 DB `/silver-palace/` → LoL 증바람 3택 비교기 `/lol/`**.

### 2.2 구조 (최소 범위 — CSS·레이아웃 무수정)

- `data/i18n.json`: 위 6개 키(3언어) 추가, `hub.search.empty` 문구 갱신.
- `scripts/build.py`: `SEARCH_EMPTY_CTAS` 상수(키, 허브 슬러그) · `search_empty_ctas(lang)`("이름~주소|…") 추가. 검색창(form)에 `data-empty-ctas` · `data-label-empty-pii` 속성 주입. 템플릿 컨텍스트에 `SEARCH_EMPTY_CTAS` · `SEARCH_LABEL_EMPTY_PII` 추가.
- `site/templates/base.html`: 오버레이 검색창에 `data-empty-ctas="{{SEARCH_EMPTY_CTAS}}"` · `data-label-empty-pii="{{SEARCH_LABEL_EMPTY_PII}}"` 추가.
- `site/static/js/search.js`: 0건 렌더링에서
  - `data-empty-ctas` 가 있으면 **고정 CTA 3종**을 기존 마크업(`.quick-empty-tools` + `a.quick-chip.quick-chip--lg`)으로 그대로 렌더,
  - 없으면 104-A 의 기존 **인기 도구 3개(색인 조회)** 로 폴백(기존 테스트·호환 유지),
  - 제보 링크 문단에 기존 마크업을 유지한 채 `<span class="quick-empty-pii">` 로 PII 금지 안내를 덧붙임.
- 새 CSS 클래스 정의·스타일 변경 없음(`quick-empty-pii` 는 스타일 없는 인라인 span — 기존 문단 서체·색을 그대로 상속).

### 2.3 빌드 산출물 확인

- `dist/ko/index.html` · `dist/en/index.html` · `dist/zh-hant/index.html`: 각 검색창 2곳(인라인·오버레이)에 `data-empty-ctas` 가 들어가고(문서당 2회), 3언어 문구·CTA 라벨·PII 안내가 각기 맞게 출력됩니다.
- `dist/404.html`: 3언어 오버레이 블록에 `data-empty-ctas` 출력 확인.

---

## 3. 실버 팰리스 · 원신 · 스타레일 최신 패치·쿠폰 정확도 재확인 (2026-12-24 20:45~20:47 KST)

직전 108-A 점검(2026-12-24 18:56~19:20 KST) 이후 1~2시간 사이의 변동 재확인입니다. **공식 1차 출처에서 신규 패치·공지·쿠폰 변동은 없었고, 데이터 수정도 0건입니다.**

| 게임 | 최신 패치·버전 (공식) | 쿠폰 변동 (공식 + 12-24 20:30 KST 추적기) | 기존 미검증·판정 갈림 항목 | 판정 |
|---|---|---|---|---|
| **실버 팰리스** | 공식 공지 최신 **2026-12-24 「수정사항 및 최적화 안내」** — 108-A 와 동일 항목, 코드 관련 내용 없음. 그다음 12-19 스튜디오 편지·규정 위반 계정 제재 공지 | 신규 공식 코드 없음. GachaFeed 12-24 11:30 UTC(20:30 KST) 활성 5종 = `JPOOH`·`SP1214`·`SP777`·`SP888`·`SILVERGIFT` — SSOT 활성 6종에서 verify 1종을 뺀 것과 일치(변동 없음). `SILVERPALACE1214`는 12-21 23:59(UTC+8) = 12-22 00:59 KST 만료 유지 | `SILVERPALACESPB`(verify): GachaFeed·Game8 만료 분류 vs silverpalacemeta(12-23 "Official sources last checked")·tooltip.gg(12-20 게임 내 사용 성공)·GamesRadar는 활성으로 분류 → **판정 갈림 유지(승격·강등 없음)** · `JPOOH`(reported success) 유지 | 변동 없음 — 수정 0건 |
| **원신** | **7.3 「그녀가 사랑한 세상」** 유지. 공식 소식 최신 12-24 「훌륭한 메이드가 되려면 끊임없는 수양은 필수!」(`/ko/news/detail/168366`, 코드 없음) — 108-A 와 동일 | 신규 공식 코드 없음. GachaFeed 12-24 11:30 UTC 활성 9종 = SSOT 활성 9종 그대로(`TSARITSASCALLTOARMS`·`AMONGSNEZHNAYA`·`GS73XOQOTQ`·`GS73XIABBB`·`ANASTASYA`·`BDDXLL2RKD9S`·`ULBBS93Q1I7R`·`QYJWFB784MFL`·`PJ2KEBRAYSRM`). `PJ2KEBRAYSRM` 만료 12-29(추적기 "Expires in 5 days") 유지 | `CDOF4X83H7X2`(verify): GachaFeed 만료 목록("Dropped off the code list") → **판정 갈림 유지** · `QYJWFB784MFL`(reported): GachaFeed 활성 목록에 남아 있음 → 갈림 유지(승격 근거 없음) · `ULBBS93Q1I7R`(reported): GachaFeed "일부 사용 불가 제보" → 유지 | 변동 없음 — 수정 0건 |
| **스타레일** | **4.8 「필름에서 온 여행객」** (공식 12-23 `hsr.hoyoverse.com/ko-kr/news/168353`) 유지. 공식 소식 목록 최신 12-23, **12-24 새 공지 없음** | 신규 공식 코드 없음. GachaFeed 12-24 11:30 UTC 활성 9종 = `STARRAILZZZERO` 포함 SSOT 활성 9종과 일치. 신규 코드 마지막 발견 12-23(`STARRAILZZZERO`) 그대로 | `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F`(verify 3종): GachaFeed 활성 목록에 남아 있으나 다른 목록은 만료·누락 → **판정 갈림 유지** | 변동 없음 — 수정 0건 |

- 기존 미검증 코드 원칙 유지: `10M1NTRNR`(미검증·제보만, 만료 12-31) · `CDOF4X83H7X2` · `QYJWFB784MFL` · `SILVERPALACESPB` — 공식 1차 출처가 없으므로 상태 승격·강등 없음. 사이트 데이터(`nexa-shared-data.js` SSOT 활성 38·만료 37, 허브·`/codes/`·캘린더·MY)는 손대지 않았습니다.
- 다음 재점검 시점(변동 없음): 원신 `PJ2KEBRAYSRM` 12-29~30 · 포켓몬 `10M1NTRNR` 12-31 · 원신 7.3 후반(1-05).

### 3.1 확인한 출처 (모두 2026-12-24 20:45~20:47 KST 열람)

**공식(1차)**
- 실버 팰리스 공식 공지: <https://silverpalace.elementagames.com/ko-kr/news> — 최신 2026-12-24 「수정사항 및 최적화 안내」
- 원신 공식 소식: <https://genshin.hoyoverse.com/ko/news> — 최신 2026-12-24 `detail/168366`(코드 없음), 12-20 `detail/168417`, 12-17 `detail/168399`(7.3 Discord Quest·개인별 코드), 12-16 `detail/168361`·`detail/168342`
- 스타레일 공식 공지: <https://hsr.hoyoverse.com/ko/news> — 최신 2026-12-23 4.8 버전 업데이트 안내 `ko-kr/news/168353`

**교차 확인(2차, 2026-12-24 11:30 UTC = 20:30 KST 갱신분)**
- GachaFeed 원신 코드 <https://gachafeed.moe/genshin/codes/> (9 활성) · 스타레일 코드 <https://gachafeed.moe/hsr/codes/> (9 활성) · 실버 팰리스 코드 <https://gachafeed.moe/silverpalace/codes/> (5 활성, `SILVERPALACESPB` 만료 분류) · 통계 <https://gachafeed.moe/stats/>
- 실버 팰리스: silverpalacemeta <https://www.silverpalacemeta.com/codes> (공식 출처 12-23 확인, 6종 활성 주장) · tooltip.gg <https://tooltip.gg/silver-palace/codes/> (12-23 확인, `SILVERPALACESPB`·`JPOOH` 12-20 게임 내 사용 성공) · GamesRadar+ (12-23 갱신, `SILVERPALACESPB`·`JPOOH` 만료 분류)
- 스타레일: KodeGG(12-24 18:27 GMT+7, 9 활성) · Game8(12-23, 6종) · Beebom(12-24 갱신, `STARRAILZZZERO` 추가)

---

## 4. 변경 파일

| 파일 | 변경 |
|---|---|
| `data/apps.json` | 4개 허브 `aliases[]` 추가(위 1.2표) — 기존 별칭 보존·중복 0 |
| `data/i18n.json` | `search.empty`·`hub.search.empty` 문구 갱신, `search.empty_cta.{codes,silver,lol}`·`search.empty_pii` 추가(3언어) |
| `scripts/build.py` | `SEARCH_EMPTY_CTAS` 상수 · `search_empty_ctas()` · 검색창 `data-empty-ctas`/`data-label-empty-pii` · 템플릿 컨텍스트 2키 |
| `site/templates/base.html` | 오버레이 검색창에 `data-empty-ctas`·`data-label-empty-pii` 속성 |
| `site/static/js/search.js` | 0건 렌더링: 고정 CTA 3종(없으면 104-A 인기 도구 폴백) + 제보 PII 금지 안내 span |
| `tests/110a/test_110a_search_aliases.py` | 신규 회귀 테스트 |
| `docs/110a-search-aliases-and-core-games.md` | 신규 — 이 문서 |

- 코드 외 변경 없음: CSS·레이아웃·워크플로·`config.json` 무수정, `dist/**`·`work/` 미커밋, `110-B`(뮤즈) 범위 무수정.
- 게임 데이터·쿠폰 SSOT(`site/static/js/nexa-shared-data.js`, `site/extra/{codes,silver-palace,genshin,starrail}/`) 수정 0건 — 3장의 "변동 없음"에 따라.

## 5. 검증 결과 (2026-12-24, 이 브랜치)

- `python3 scripts/build.py --clean` ✅
- `python3 scripts/check_build.py` ✅ 콘텐츠 123 · HTML 162 · **오류 0 · 경고 0**
- `python3 tests/run_js_tests.py` ✅ 전체 통과 (`[js] 모든 스크립트 동작 확인`)
- `python3 tests/verify_images.py` ✅ 허브 14종 · **오류 0 · 경고 0**
- `python3 tests/110a/test_110a_search_aliases.py` ✅ 전체 통과 (아래 결과)
- `python3 tests/104a/test_104a.py` ✅ 14/14
- `tests/094a/test_coupon_pages_094a.py` ✅ 172/172
- `tests/096a-consistency/test_096a_consistency_audit.py` ✅ 39/39
- `tests/103a/test_103a_coupon_source.py` ✅ 23/23

## 6. 비고

- 0건 안내의 "인기 도구" 블록은 홈 인라인 검색(`hub.search.empty`)·헤더 오버레이(`search.empty`) 모두 같은 `data-empty-ctas` 3종을 씁니다. 고정 CTA 가 없는 구형 마크업·테스트 스텁에서는 기존 104-A 인기 도구 3개 폴백이 그대로 동작합니다.
- `ㅈㅂㄹ`·`아수라장` 은 기존 검색 순위 규칙상 `/lol/` 허브 하위(`/lol/#tab-mayhem`, `/lol/aram-augment-tier/`)가 1위이지만, 모두 `/lol/` 허브 하위이고 게임 항목 `/lol/` 도 색인에 함께 있습니다(운영팩 "→ /lol/ 연결" 충족). 순위 로직은 이번 범위에서 건드리지 않았습니다.
