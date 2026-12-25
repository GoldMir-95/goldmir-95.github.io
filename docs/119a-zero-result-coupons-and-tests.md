# 119-A — 결과 0건 검색어 TOP 20 별칭 실반영 · 핵심 6대 게임 쿠폰 전수 점검 · CMS/Supabase 회귀 테스트 확장

- **기준 `source`**: `95b1014f30880dfbe59691e417007196c70eb476` (PR #211 통합 배포본) → 브랜치 `feat/119a-zero-result-data-coupons-and-tests`
- **기준 시각**: 2026-12-25 23:00 KST · **1회 수행** · Draft PR만 생성(병합·배포 없음)
- **지시 문서**: Google Drive `NEXA AI 작업 지시 보드 (119차 — 대규모 확장 & 체감 고도화)` (2026-12-25 22:36 KST) 중 [피클 / 119-A]
- **참고 초안**: `data/drafts/118a-zero-result-aliases.json` (118-A, 손대지 않음 — 초안 스냅샷 유지)
- **담당 밖 수정 없음**: `scripts/build.py` · `site/static/js/search.js` · `site/templates/**` · `.github/**` · `config.json` · CSS 무수정. `site/extra/**` 는 쿠폰 SSOT 동기화에 필요한 원신·스타레일 허브의 리딤 코드 목록(1장·4장)만 수정했습니다. 뮤즈(119-B: UI/CSS/마크업)·Antigravity(119-C: E2E/CI i18n 게이트) 담당 파일과 교집합 없음.

---

## 1. 변경 요약

| 영역 | 파일 | 내용 |
|---|---|---|
| 검색 별칭 | `data/apps.json` | **별칭 토큰 35개 추가** — 허브 별칭 11(lol 2·wuwa 3·pokemon 2·codes 3·tft 1) + 도구 별칭 24(lol `#tab-mayhem` 7·`#tab-augments` 3, pokemon `#tab-rank` 2, wuwa `#tab-roster` 7, calendar `#tab-list` 5). `updated_at` 2026-12-25. 기존 별칭 삭제 0 |
| 쿠폰 SSOT | `site/static/js/nexa-shared-data.js` | 신규 미검증 코드 **2건 추가**(원신 `IVYY41SS212I` · 스타레일 `5A5VAMGNBAV3`) · 실버 팰리스 `JPOOH`·`SILVERPALACESPB` 메모에 12-25 재점검 근거 갱신(상태 유지). 활성 38→**40** / 만료 37 그대로 |
| 허브 동기화 | `site/extra/genshin/index.html` · `site/extra/starrail/index.html` | 원신 `CODES_SOFT` 에 `IVYY41SS212I` 추가 · 스타레일은 미검증(제보) 목록 `CODES_SOFT`(1건) + 코드 탭 표시 블록 추가(활성 개수·복사 목록·FAQ 6종은 그대로) |
| 신규 테스트 | `tests/119a/test_119a_data_cms_supabase.py` | 결과 0건 별칭 실반영·초성·i18n 0건·missions 10열 CMS 엣지·PII 가드·14일 KST 경계 — **42 tests** |
| 스냅샷 최소 갱신 | `tests/118a` · `tests/064` · `tests/094a` · `tests/095a` · `tests/099a` · `tests/111a` · `tests/117a` · `tests/107a` + `docs/111a-…`·`docs/117a-…` JSON 블록 | 별칭 반영(118a) · 활성 38→40·미검증 16→18·warn 수치(쿠폰 스냅샷) · 111-A/117-A 기계 판독 JSON 을 현재 SSOT 기준으로 재생성 · 107-A 허브 일관성 검사에 `CODES_SOFT` 인식 추가 |
| 문서 | `docs/119a-zero-result-coupons-and-tests.md` | 이 문서 |

`dist/**` 는 커밋하지 않습니다.

---

## 2. 결과 0건 검색어 TOP 20 실반영

`data/drafts/118a-zero-result-aliases.json`의 20순위를 실제 `data/apps.json` 허브·도구 별칭으로 반영하고, `site/static/js/search.js`의 `filter`/`score`를 quickjs로 실행해 **ko 기준 검색 1위 결과**를 실측했습니다(같은 색인 `keys`가 en·zh-Hant 에도 들어가는 것을 테스트로 확인).

| 순위 | 0건 검색어 | 반영 위치 | 반영 토큰 | 상태 | 검색 1위(실측) |
|---|---|---|---|---|---|
| 1 | 보석 건틀릿 | `lol` · `#tab-augments` 도구 별칭 | `보석 건틀릿` (#196 허브 별칭 `보석건틀릿` 위에 도구 별칭 추가) | 반영 | 증강 도감 83종 `/lol/#tab-augments` |
| 2 | 명조 핫픽스 | `wuwa` 허브 별칭 | `핫픽스` · `업데이트` · `패치노트` | 반영 | 명조 `/wuwa/` |
| 3 | 10m1ntrnr | `codes` 허브 별칭 | `10M1NTRNR` | #196 반영 유지 · **미검증(제보만)** | 리딤 코드 센터 `/codes/` |
| 4 | 포켓몬 챔피언스 쿠폰 | `codes` · `#tab-active` 도구 별칭 | `포켓몬 챔피언스 쿠폰` | 반영 | 활성 리딤 코드 `/codes/#tab-active` |
| 5 | 글로벌 챌린지 | `calendar` · `#tab-list` 도구 별칭 | `글로벌 챌린지` · `2027 글로벌 챌린지` · `GC III` | 부분 반영(캘린더 `k-gc` 12-25 11:00~12-28 10:59 이벤트) · 신규 가이드 초안 A 미발행 | 일정 목록 23건 `/calendar/#tab-list` |
| 6 | 명조 안나 | `wuwa` · `#tab-roster` 도구 별칭 | `안나` · `명조 안나` | 반영(도감에 4.0 안나 기등재) | 공명자 도감 61명 `/wuwa/#tab-roster` |
| 7 | 증바람 탱커 | `lol` · `#tab-mayhem` 도구 별칭 | `탱커` · `증바람 탱커` | 반영 | 증바람 3택 비교기 `/lol/#tab-mayhem` |
| 8 | 명조 등급표 | `wuwa` · `#tab-roster` 도구 별칭 | `등급표` · `성능표` · `캐릭터 순위` | 반영 | 공명자 도감 61명 `/wuwa/#tab-roster` |
| 9 | 포켓몬 챔피언스 이상한 소포 | `codes` 허브 별칭 | `이상한 소포` | 반영(`/codes/` 포켓몬 안내에 '이상한 소포' 설명이 있고 포켓몬 허브에는 0건) | 활성 리딤 코드 `/codes/#tab-active` |
| 10 | 양손잡이 | `lol` · `#tab-augments` 도구 별칭 | `양손잡이` | 반영 | 증강 도감 83종 `/lol/#tab-augments` |
| 11 | 증바람 신규 증강 | — | — | **reserved 유지**(27.1 패치 노트 미공개 — 추정 금지) | (기존) 증바람 3택 비교기 `/lol/#tab-mayhem` |
| 12 | 되풀이 | `lol` · `#tab-augments` 도구 별칭 | `되풀이` | 반영 | 증강 도감 83종 `/lol/#tab-augments` |
| 13 | 증바람 27.1 | `calendar` · `#tab-list` 도구 별칭 | `증바람 27.1` · `27.1` | 반영 | 일정 목록 23건 `/calendar/#tab-list` |
| 14 | 증바람 메이지 | `lol` · `#tab-mayhem` 도구 별칭 | `메이지` · `증바람 메이지` | 반영 | 증바람 3택 비교기 `/lol/#tab-mayhem` |
| 15 | 롤 증바람 공략 | `lol` 허브 + `#tab-mayhem` 도구 별칭 | `롤 증바람 공략` · `증바람 공략` · `공략` | 반영(가이드 tag '공략'은 en/zh 번역 누락 검사에 걸려 태그 대신 별칭으로) | 증바람 3택 비교기 `/lol/#tab-mayhem` |
| 16 | 명조 루시엘 | `wuwa` · `#tab-roster` 도구 별칭 | `루시엘` · `명조 루시엘` | 반영(도감에 4.0 루시엘 기등재) | 공명자 도감 61명 `/wuwa/#tab-roster` |
| 17 | 명조 에코 | — | — | **blocked 유지**(공식 수치 확인 전) | (기존 폴백) 명조 `/wuwa/` |
| 18 | 포켓몬 챔피언스 티어표 | `pokemon` · `#tab-rank` 도구 별칭 | `티어표` · `등급표` | 반영 | 싱글 랭킹 TOP 10 `/pokemon/#tab-rank` |
| 19 | 레귤레이션 M-D | `pokemon` 허브 별칭 | `레귤레이션 M-D` · `M-D` | 반영 | 포켓몬 챔피언스 `/pokemon/` |
| 20 | 명조 지도 | — (기존 `명조` 별칭 폴백) | 신규 가이드 초안 B 미발행(4.0 신 연방 지도 데이터 없음) | 부분(허브 폴백) | 명조 `/wuwa/` |

- **반영 요약**: 20순위 중 **17순위 별칭 실반영**(#196 기반영 2 + 119-A 신규 15) · 부분 2(5·20: 허브/일정 별칭만) · reserved 1(11) · blocked 1(17).
- **4위(포켓몬 챔피언스 쿠폰)를 `pokemon` 허브가 아니라 `/codes/` 로 보낸 이유**: `쿠폰` 단독 별칭을 `pokemon` 허브에 넣으면 en(`Pokémon Champions`)·zh-Hant(`寶可夢冠軍`)에서 `리딤 코드 센터`(`Redeem Code Center`·`兌換碼中心`)와 점수가 동점이 되어 기존 110-A 테스트의 "`쿠폰` 1위 = `/codes/`" 단정이 깨집니다. 또 `포켓몬 챔피언스 쿠폰`을 `codes` 허브 별칭으로 넣으면 `포켓몬` 단어가 허브 키에 들어가 오타 검색 `포캣몬` 이 `/codes/` 로 가 버려 `tests/run_js_tests.py` 오타 보정 검사(1위 `/pokemon/`)가 깨집니다. → `codes` 의 `#tab-active` 도구 별칭으로 넣어 3토큰 모두 매칭(1위 `활성 리딤 코드`)되게 했고, 포켓몬 허브의 `/codes/` 안내 링크는 이미 존재합니다.
- **9위(이상한 소포)**도 같은 이유로 `codes` 허브 별칭으로 넣었습니다 — `/codes/` 포켓몬 안내에 "이상한 소포 → 시리얼 코드/암호 입력" 문단이 실제로 있고 `pokemon` 허브는 이 단어가 0건입니다.
- **초성 키워드**: `tft` `ㄹㅌㅊ`, `codes` `ㄹㄷㅋㄷ` 추가. 기존 `lol` `ㅈㅂㄹ` · `pokemon` `ㅍㅋㅁ` · `silver-palace` `ㅅㅂㅍㄹㅅ` 와 타이틀 초성(`명조` ㅁㅈ · `원신` ㅇㅅ · `스타레일` ㅅㅌㄹㅇ · `메이플스토리` ㅁㅇㅍ · `게임 캘린더` ㄱㅇㅋㄹㄷ · `아크 레이더스` ㅇㅋㄹ)은 이미 동작. `ㄹㅌㅊ` 는 이제 TFT 허브(`/tft/`)가 2위까지 오르고(종전 도구 1건뿐), `ㄹㄷㅋㄷ` 은 게임별 리딤 코드 탭(1~3위) 뒤에 리딤 코드 센터(`/codes/`)가 4위로 들어옵니다.

---

## 3. i18n 키 누락 0건 전수 검증 (ko / en / zh-Hant)

- **참조 키 410개** — `scripts/build.py` 리터럴(`self.P`·`self.S`·`game.S`·`self.t`·`t(...)`) + `scripts/coupon_pages.py` + 동적 전개(`state.game.*`·`state.data.*`·`badge.*`·`lang.*`·`hub.<slug>.card|desc`·EXTRA_APPS `mods`/`label_key`/`release_note_key`·`hub.tool.*`·`HUB_CATEGORY_TABS`·`SEARCH_EMPTY_CTAS`·`search.pop.1~5`·`search.cat.<모든 데이터 cat>`·`genre.*`·`meta.page.*`·NAV_KEY·TOOL_KEY `*.title/.desc`·`guides.index_faq.1~3`) ↔ `data/i18n.json` **739키**.
- **누락 0 · 빈 번역 0 · i18n.json 자체 결손 0** (3언어 전부).
- `.has()`/`t_opt()` 로 존재를 먼저 확인하는 **게임별 선택 키**는 플랫폼 i18n 에 없어도 됨: `home.countdown.note` · `home.title` · `home.sub` · `search.empty` · `calc.formula.html` · `map.roadmap.html` · `map.placeholder_notice`.
- **0건 안내 문구 키 9종** 3언어 확인: `search.empty` · `hub.search.empty` · `search.empty_suggest` · `search.empty_tools` · `search.empty_report` · `search.empty_pii` · `search.empty_cta.codes|silver|lol`.
- `data/apps.json`·`data/tool-pages.json` 의 도구 `cat` 값 전부 `search.cat.<cat>` 라벨 보유.
- 템플릿(`site/templates/base.html`)은 `data-i18n` 리터럴 키 없이 `{{PLACEHOLDER}}` 로만 문구를 받으며, `build.py --clean`·`check_build.py`(오류 0·경고 0)가 3언어 키 누락 시 즉시 중단하는 구조를 그대로 통과. **`scripts/build.py` CI 구조는 건드리지 않았고**, 위 전수 검사는 `tests/119a` 로 고정했습니다(119-C 의 CI 게이트와 별개).
- 이번 작업에서 `data/i18n.json` 은 **수정 0**(누락이 없어 보강 불필요 — 키 수 739 유지).

---

## 4. 핵심 6대 게임 기준일 · 쿠폰 전수 점검 (2026-12-25 23:00 KST)

`scripts/coupon_audit.py --as-of "2026-12-25 23:00"` → **활성 40 / 만료 37** · 상태 공식 15 · 사용 성공 제보 1 · 미검증 18 · 만료 확인 중 6 · 만료 0 · **error 0 · warn 30 · info 1** · `--strict` rc 0.
`scripts/unverified_code_audit.py --as-of "2026-12-25 23:00"` → **error 0 · warn 48 · info 2** · `--strict` rc 0.

| 게임 | 허브 기준일 | 활성 코드(상태) | D-7 임박 | 변동 · 동기화 | 확인 출처(12-25) |
|---|---|---|---|---|---|
| **실버 팰리스** | 2026-12-16 (`apps.json`) · 게임 데이터 `checked_at` 2026-12-15 | 6: `JPOOH`(성공 제보), `SP1214`·`SP777`·`SP888`·`SILVERGIFT`(미검증), `SILVERPALACESPB`(판정 갈림 verify) | 없음 | **상태 변동 없음** — `JPOOH`·`SILVERPALACESPB` 메모만 12-25 재점검 근거 갱신(상태 유지). 신규 공식 코드 없음 | GamesRadar+ 12-23 갱신(활성 `SP1214`·`SP777`·`SP888`·`SILVERGIFT`, 만료 `JPOOH`·`SILVERPALACE1214`·`SILVERPALACESPB`) · Game8 12-21 · tistory 정리 12-23 · gametory 12-25(6종 활성) · silverpalace.life 12-22(tooltip.gg 12-20 인게임 확인) |
| **원신** | 2026-12-20 (`apps.json`) | 21: official 8 · 제보 13(그중 `CDOF4X83H7X2` verify) | `PJ2KEBRAYSRM` **D-4** (2026-12-29, official) | **신규 `IVYY41SS212I`** 추가 — 원석 60 · 모험가의 경험 5 · 만료일 미표기 · **미검증(제보만)** · `ends` 없음 | GachaFeed 12-25 13:33 UTC(활성 10) · Fyba(Found 24 Dec) · Oculi · GameSkim · rerollaccount(25 Dec) · HoYoLAB 코드 목록 12-25(공식 게시 원문 미확인 → reported) |
| **붕괴: 스타레일** | 2026-12-23 대조 | 10: official 6 · 제보 4(그중 `5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F` verify 3) | 없음 | **신규 `5A5VAMGNBAV3`** 추가 — 성옥 50 · 신용 포인트 10,000 · 만료일 미표기 · **미검증(제보만)**. 4.6 구 코드 `DSLSPNBREASP`·`PEARLAPPRAISE` 는 추적기 대다수 만료(GuildMeta·CodesDex·gameboost), Prydwen 만 활성 표기 → 미추가 | GachaFeed 12-25(공식 게시 9분 후 발견) · GNET · Fyba · GachaHaven · METAMMO(12-24 15:19 UTC) · HoYoLAB 목록 12-24 · GuildMeta(DSLSPNBREASP 만료 Oct 21) |
| **명조** | 2026-12-24 대조(4.0 공식 업데이트 12-24 + 18:00 KST 인게임 핫픽스 포함) | 2: `WUTHERINGGIFT`(official) · `DVME2MOHOQJT`(판정 갈림 verify) | 없음 | **변동 없음 — 수정 0**. 4.0 라이브 코드 3종(`MECHREADY`·`NEWFEDERATION`·`CHAPTEROFTHEYEAR`)은 12-14 만료(EXPIRED 기록과 일치) | GachaFeed 12-25(활성 1 = WUTHERINGGIFT) · oyunqurdu 12-25 · Game8 12-14 · wutheringwavesguides 12-22 |
| **메이플스토리** | 2026-12-23 확인 | NEXA `/codes/` 미수록 — PC 메이플스토리 리딤 코드 없음(넥슨 쿠폰은 공식 홈페이지·이벤트 배포) | — | 변동 없음 — 수정 0 | freego.day 12-25(공식 확인 코드 7건은 별도 게임 '메이플 키우기') · 메이플 공식 이벤트 12-30 마감 |
| **LoL 증바람** | 2026-12-20 (`apps.json`) · **패치 26.24** · Data Dragon 16.24.1(12-23 확인) | 리딤 코드 없음 | — | **변동 없음 — 수정 0**. 26.24(12-09 KST)가 2026년 마지막 패치, 12-10 Akshan · 12-11 Pyke · 12-15 Sion 핫픽스는 모두 SR/Classic — ARAM: Mayhem 증강 변경 없음. 다음 **27.1 = 2027-01-07 KST**(PT 01-06) | 공식 패치 노트 26.24 공개(12-08 PT) · LoL Wiki V26.24(12-17) |

- **D-7 임박 코드**: `PJ2KEBRAYSRM`(원신·official·**D-4**·2026-12-29 만료·추적기 일부 12-30 표기) · `10M1NTRNR`(포켓몬·**미검증(제보만)**·**D-6**·2026-12-31 만료). `10M1NTRNR` 은 이번 6대 게임 밖이지만 D-7 목록·`/codes/` 미검증 표기 유지 확인을 위해 함께 기록 — **임의 승격 없음**.
- **확인 불가 코드 유지**: `10M1NTRNR`(reported · 공식 웹 출처 미확인 · expireDate 2026-12-31) · `CDOF4X83H7X2`·`SILVERPALACESPB`·`DVME2MOHOQJT`·`5S6ZHRWTDNJB`·`4TKSX77Y58QK`·`CTK5DRQVT48F`(verify 판정 갈림 6종) · `JPOOH`(성공 제보 — GamesRadar+ 12-23·Game8 12-21·정리 글 12-23 은 만료 분류, gametory 12-25·silverpalace.life 12-22 는 활성 표기 → 판정 갈림이지만 `verify` 는 U10(status_conflict: verify+report=success)에 걸려 상태 유지, 메모에 갈림 근거 기록). 신규 2건은 공식 게시 원문 미확인이라 `s=reported`·추적기 `src` 로만 등록.
- **캘린더 D-7 동반 경고**: `g-code2`(PJ2KEBRAYSRM 만료 D-5) · `g-quest`(7.3 Discord Quest D-6) · `k-code`(10M1NTRNR D-6) · `k-gc`(글로벌 챌린지 개최 D-3) — 캘린더 쪽 일정 데이터 변경 없음(경고만).

---

## 5. CMS · Supabase 엣지 케이스 매트릭스 (`tests/119a`)

### 5.1 Google Sheets `missions` 10열 CMS (`scripts/validate_missions_sheet.py`)

| 구분 | 엣지 케이스 | 기대 | 테스트 |
|---|---|---|---|
| status 필터 | published 2 + draft 1 → `published_rows` 2 / `draft_rows` 1 · draft 만 있으면 공개 0 | 초안 비노출 | `test_published_draft_filter_and_duplicate_across_statuses` |
| slug 중복 | published `b-mission` + draft `b-mission` | 초안 포함 시트 전체에서 차단 | 위 |
| status 값 | `Draft`(대소문자) · `archived` | 차단 | 위 |
| slug 형식 | `Upper-case` · `-lead` · `trail-` · `double--hyphen` · `한글-slug` · 공백 · `_` · `.` · `/` · 빈 값 / 누락 | 차단 (정상 `a`·`a1`·`mission-123`·`m-1-2-3` 통과) | `test_slug_edges` |
| 필수값 | 8개 필수 열 각각 누락 · 공백만 · None | 차단 | `test_required_fields_missing_or_whitespace_blocked` |
| steps/aliases | steps `[]` · 빈 항목 · 공백 항목 · 숫자 · 문자열 / aliases `["ok","OK"]`·`["ok"," ok "]`·빈 값·숫자·문자열 / aliases 누락 | 차단 · aliases 선택 | `test_steps_and_aliases_edges` |
| 날짜 | `2026-02-29`·`2025-02-29`(평년)·`2026-13-01`·`2026-00-10`·`2026-1-5`·`20261225`·`2026-12-25T00:00`·`2026-12-32` | 차단 (`2028-02-29`·`2024-02-29`·`2026-12-31` 통과) | `test_dates_edges` |
| URL | `ftp://`·`javascript:`·스킴 없음·`https://`(호스트 없음)·`http://`·공백 포함·`//`·`mailto:`·빈 문자열·앞 공백 | 차단 (`http(s)` 정상 URL·한글 경로 통과 · 누락·None 허용) | `test_url_edges` |
| 확장 열 | category 빈 값·숫자 / tip 숫자 / likes `-1`·`1.5`·`"3"`·`True`·`False` | 차단 (likes 0·큰 정수 통과) | `test_extension_columns_rules` |
| 10열↔13필드 왕복 | `|`·`\`·줄바꿈·탭이 들어간 title·aliases·next_action·location·steps·tip + 미등록 필드 중첩 객체 + likes 7 | `to_sheet_row → from_sheet_row` 완전 일치 · 시트 첫 10키 = `SHEET_COLUMNS` | `test_ten_columns_to_thirteen_fields_lossless_roundtrip` |
| 선택 셀·확장 열 없음 | aliases/source_url 빈 셀 → 빈 `aliases` 목록·`source_url` 키 생략 · tip/likes 없으면 시트에도 없음 | 없는 열은 없는 그대로 | `test_optional_blank_cells_are_omitted_and_extras_not_invented` |
| 리스트 이스케이프 | `|`·`\`·`\n`·`\|`·`\n` 문자 조합 ↔ `encode_list`/`decode_list` | 왕복 일치 · 빈 셀 → `[]` | `test_list_escape_edge_roundtrip` |
| 실제 52행 | `data/game-data/silver-palace/missions.json` 52행 왕복·`validate_rows` 0 · `summarize` ok · 10열 52/52 · 13필드 52/52 | 무손실 | `test_real_missions_roundtrip_and_summary` |
| 시트 메타 | 최상위 `verified_at` `2026-02-30` · `status` `Draft` · rows 빈 배열/문자열/비객체 · 시트 행(문자열 셀)의 잘못된 날짜·URL·status | 차단 | `test_sheet_meta_and_structure_edges` |

### 5.2 Supabase `search_events` · `scripts/search_pii_guard.py`

| 구분 | 엣지 케이스 | 기대 | 테스트 |
|---|---|---|---|
| 이메일·URL 대소문자 | `User@Example.COM` · `USER@EXAMPLE.CO.KR` · `a.b+c@sub.domain.org` · `WWW.EXAMPLE.COM` · `HTTPS://EXAMPLE.COM/PATH` · `HtTpS://x.io` · `hTTp://a.b` | 차단(None) | `test_email_and_url_case_and_whitespace_variants` |
| 전각(NFKC) 우회 | `ｕｓｅｒ＠ｅｘａｍｐｌｅ．ｃｏｍ` | 차단 | 위 |
| 전화 변형 | `010 1234 5678` · 탭 구분 · 다중 공백 · 앞뒤 공백 · 문장 속 전화 · 전각 숫자 · `+82 10-…` · `02-123-4567` · 대표번호 `1588-1234`/`1599-0000` · `+1 (415) 555-2671` | 차단 · 날짜 `2026-12-25`(·`.`·`/`) 는 오탐 0 | `test_phone_variants_case_space` |
| 주민번호·카드 | `900101-1234567`·`900101 1234567`·`9001011234567` · `4111-1111-1111-1111`·공백·붙여쓰기·전각·16자리 | 차단 | `test_rrn_and_card_variants` |
| 정상 검색어 | 게임명·`10M1NTRNR`·`5A5VAMGNBAV3`·`IVYY41SS212I`·초성 `ㄹㅌㅊ`·`ㅁㅈ`·`롤토체스 19.2`·`패치 26.24`·`2026-12-25`·`1,234,567`·`원신 7.3`·`1.0.4` 등 | 통과 | `test_normal_queries_not_false_positive` |
| 80자 절단 전 PII 검사 | 앞 70자 + 이메일/URL/전화/주민번호/카드(80자 밖으로 잘릴 위치) | 전부 차단(None) | `test_pii_checked_before_80_char_truncation` |
| 80자 경계 | 정확히 80자 유지 · 81자 → 80자 절단(폐기 아님) · `80자+공백+문자` → 80자 · 끝 공백 trim | 절단 정책 | 위 |
| 공백 정규화·빈 값 | 탭·개행·다중 공백 → 1칸 · `None`/`""`/공백만 → None | 정규화 | `test_whitespace_normalization_and_empty` |
| 멱등·원문 보존 | `sanitize_query(sanitize_query(x)) == sanitize_query(x)` · `Ｇｅｎｓｈｉｎ　７.３` 원문 유지(NFKC 는 검사용 사본만) | 멱등 | `test_sanitize_idempotent_and_keeps_original` |
| SQL CHECK | `no_email`·`no_url`·`no_phone`·`no_rrn_card` 존재 · `!~*`(대소문자 무시) 9곳 · 트리거가 PII 정규식 검사 → `left(query_norm, 80)` 순서 · `before insert or update of query_norm` · `23514` | 방어층 일치 | `test_schema_sql_checks_are_case_insensitive_and_trigger_order` · `test_guard_and_sql_share_max_len_and_categories` |

### 5.3 14일 KST 재검색률 경계 (`supabase/analytics.sql` — SQLite 시뮬레이터 + Python 레퍼런스 교차)

| 구분 | 엣지 케이스 | 기대 | 테스트 |
|---|---|---|---|
| 창 반열린 경계 | D=2026-12-25: `12-11 23:59:59` 제외 · `12-12 00:00:00` 포함 · `12-25 23:59:59` 포함 · `12-26 00:00:00` 제외 | `zero_result_events=2` | `test_window_is_half_open_at_kst_midnight` |
| 오프셋 0~15일 | 0건 이벤트(12-12) + 재검색(+k일 12:00) k=0…15 | **+1~+14일 14건 포함** · 당일(0)·+15일 제외 → 14/16 = 87.5% · TOP20 `zero_then_researched` 플래그도 k별 일치 | `test_research_offsets_1_to_14_included_0_and_15_excluded` |
| 자정 경계 | 당일 `23:59:59` 제외 · +1일 `00:00:00` 포함 · +14일 `23:59:59` 포함 · +15일 `00:00:00` 제외 · 전날 `23:59:59` 제외 | 2/5 = 40.0% | `test_midnight_boundary_235959_vs_000000` |
| is_test · results<0 | is_test 0건 이벤트(분모 제외) · is_test 재검색(제외) · results=-1 재검색(제외) · results=0 재검색(인정) · 자기 자신(제외) · 다른 query_norm(제외) · unknown 별도 카운트 · test_events_excluded 3 | 1/6 = 16.67% · unknown 2 · test 3 | `test_test_flag_and_unknown_results_excluded` |
| 창 밖 미래 재검색 | 0건 12-25 23:59:59 → 재검색 12-26 00:00:00(창 밖이지만 +1일) | 인정 · 자기 자신은 제외 | `test_research_outside_window_future_is_accepted_and_self_excluded` |
| TOP20 | 1자 `롤` 제외(별도 1건 집계) · 동점 정렬(zero↓ n↓ last_at↓) · 1자도 재검색률 분모 포함 | `[더많은제로, 같은검색]` · zero 5 | `test_top20_excludes_one_char_and_orders` |
| 빈 창 | 0건 이벤트 없음 | 비율 null | `test_empty_window_returns_null_rate` |
| SQL 토큰 | `report_date - 13` · `report_date + 1` · `zero_date + 1` · `zero_date + 15` · `is_test = false` · `results >= 0` · `Asia/Seoul` | 정적 확인 | `test_analytics_sql_has_1_to_14_boundary_tokens` |

---

## 6. 기존 테스트 스냅샷 갱신 (최소)

| 파일 | 바뀐 단정 | 이유 |
|---|---|---|
| `tests/118a/test_118a_integration_and_aliases.py` | `MERGED_ALREADY_PRESENT` 에 `zr-02`·`zr-15`·`zr-19` 추가 | 119-A 가 허브 별칭으로 실반영 → "초안 별칭이 허브에 없어야 한다" 단정을 반영분까지 허용(의도: 중복 제안 방지 유지) |
| `tests/064/test_freshness_064f.py` | 활성 38 → 40 | 신규 미검증 2건 |
| `tests/094a/test_coupon_pages_094a.py` | ACTIVE 40 · EXPECT genshin unconf 12→13 · starrail unconf 3→4 · F4 unconf_zero 12→13 | 위 |
| `tests/095a/test_095a_regression.py` | 활성 38→40 (2곳) | 위 |
| `tests/099a/test_099a_seo_data.py` | 099-A 기록 비교에서 119-A 추가 2건(`IVYY41SS212I`·`5A5VAMGNBAV3`) 제외 · 현재 활성 40 | 위 |
| `tests/111a/test_111a_coupon_audit_rules.py` + `docs/111a-dates-and-coupon-rules.md` | 활성 40 · 미검증 18 · `<!-- 111A-AUDIT -->` JSON 재생성(본문 111-A 수치는 기록 유지 안내 1줄 추가) | 위 |
| `tests/117a/test_117a_audit_and_priorities.py` + `docs/117a-patch-sync-unverified-audit-and-priorities.md` | 활성 40 · 미검증 18 · warn 48 · unofficial_source_only 24 · `<!-- 117A-AUDIT -->` JSON 재생성 · §3.3 수치·미검증 목록 2건 추가 | 위 |
| `tests/107a/test_107a_audit.py` | 허브 '같은 코드' 판정에서 `CODES_SOFT`(있으면) 제외 | 스타레일 허브에 미검증 코드 목록이 생겨 '허브 밖 활성 코드 = 만료 확인 중뿐' 간극이 줄어듦 — 단정 의도(허브 밖으로 숨은 코드는 갈림 코드뿐) 유지 |

기존 의도(110-A 별칭 1위 · 113-A 이관 매핑 · 115-A/116-A)는 훼손하지 않았고 해당 스위트 전부 통과합니다.

---

## 7. 변경 파일 · 검증

**변경 파일**
- `data/apps.json` — 별칭 토큰 35개 추가 · `updated_at` 2026-12-25
- `site/static/js/nexa-shared-data.js` — 신규 미검증 코드 2건(`IVYY41SS212I` 원신 · `5A5VAMGNBAV3` 스타레일) · `JPOOH`·`SILVERPALACESPB` note 갱신
- `site/extra/genshin/index.html` — `CODES_SOFT` 에 `IVYY41SS212I` 1줄
- `site/extra/starrail/index.html` — `CODES_SOFT`(미검증) 배열 + 코드 탭 미검증 블록 + 렌더 1곳(기존 `sr-code` 클래스 재사용 · CSS 무수정)
- `tests/119a/test_119a_data_cms_supabase.py` — 신규 42 tests
- `tests/118a` · `tests/064` · `tests/094a` · `tests/095a` · `tests/099a` · `tests/111a` · `tests/117a` · `tests/107a` — 스냅샷 최소 갱신
- `docs/111a-dates-and-coupon-rules.md` · `docs/117a-patch-sync-unverified-audit-and-priorities.md` — 기계 판독 JSON 블록 재생성
- `docs/119a-zero-result-coupons-and-tests.md` — 이 문서

**로컬 검증 (기록은 Issue #32 완료 댓글에 최종 수치로)** 
- `python3 scripts/build.py --clean` ✅ rc 0
- `python3 scripts/check_build.py` ✅ 콘텐츠 페이지 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅ 모든 스크립트 동작 확인 (오타 `포캣몬` → `/pokemon/` 포함)
- `python3 -m pytest tests/119a tests/118a tests/116a tests/115a tests/110a tests/113a` ✅ 211 passed
- `python3 -m pytest tests/117a tests/111a tests/104a` ✅ (13+9+14)
- `python3 tests/094a/test_coupon_pages_094a.py` ✅ 174 passed · `tests/095a/test_095a_regression.py` ✅ · `tests/099a/test_099a_seo_data.py` ✅ 395 passed · `tests/064/test_freshness_064f.py` ✅ 0 failed · `tests/107a/test_107a_audit.py` ✅ 34 passed · `tests/103a/test_103a_coupon_source.py` ✅ 23 passed · `tests/096a-consistency/test_096a_consistency_audit.py` ✅ · `tests/109a` ✅ · `tests/112a` ✅
- `python3 scripts/coupon_audit.py --as-of "2026-12-25 23:00" --strict` ✅ rc 0 · `python3 scripts/unverified_code_audit.py --as-of "2026-12-25 23:00" --strict` ✅ rc 0
- `dist/**` 미커밋

---

## 8. 남은 일 · 한계

- **미발행 가이드 초안 3편**(118-A §9): 포켓몬 2027 글로벌 챌린지(5위) · 명조 4.0 신 연방 지도(20위) · 포켓몬 레귤레이션 M-D(19위) — 공식 원문 재확인 후 별도 PR. 이번엔 검색 별칭(5·19)과 기존 허브 폴백(20)만.
- **reserved/blocked 2건**(11위 증바람 신규 증강 → 27.1 패치 노트 2027-01-06 PT 공개 후 · 17위 명조 에코 → 공식 수치 확인 후)은 손대지 않음.
- **신규 코드 2건은 미검증(제보만)** — 공식 게시 원문 URL 이 확인되면 `s=official`+공식 URL 로 승격(그 전까지 임의 승격 금지).
- **`10M1NTRNR`** 은 공식 웹 출처 미확인 상태 유지(2026-12-31 만료 D-6 — 만료 후 `EXPIRED` 이동 검토).
- **스타레일 허브의 `CODES_SOFT` 미검증 블록**은 기존 `sr-code` 클래스 재사용으로 CSS 추가 없이 넣었으며, 이후 미검증 코드가 늘면 같은 배열에 추가하면 됩니다. 원신 허브 `CODES_SOFT` 도 같은 패턴.
- `docs/117a-…` §3.3 의 수치는 12-25 17:00 기준 스냅샷이며, 22:00 이후 신규 2건이 들어온 현재 SSOT 와는 코드 목록만 다릅니다(JSON 블록이 현재 SSOT 를 반영).
