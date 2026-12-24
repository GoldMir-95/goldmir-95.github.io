# 103-A — 쿠폰 `10M1NTRNR` 출처 보강 · 구버전 테스트 5종 정리

> 103-A · 2026-12-24 (KST) · Pickle
> 기준 `source` `884dcb4f005f517a67a44ade0fca4f03a540e590` (`884dcb4f`) → 작업 브랜치 `feat/103a-seo7-10m1ntrnr-legacy-tests`
> 7차 SEO 확정은 `docs/102a-next-seo-data.md`(103-A 확정본)·`tests/102a/test_102a_seo_data.py` 참고.

## 1. 쿠폰 `10M1NTRNR` (포켓몬 챔피언스) 출처 보강

### 1.1 확인 결과 (2026-12-24 KST)

| 항목 | 값 | 비고 |
|---|---|---|
| 코드 | `10M1NTRNR` | 숫자 1·0(문자 I·O 아님) |
| 보상 | 퀵 쿠폰 100장 | Quick Coupons |
| 만료 | 2026-12-31 (일부 매체 12-30 표기) | 날짜만 표기 → 2027-01-01 00:00 KST 경계로 계산 |
| 성격 | THE POKÉMON COMPANY가 공유한 공용 시리얼 코드(계정당 1회·전 지역 공용) | Serebii 분류 "Shared Serial Code Events" |
| 배포 맥락 | 인도 기업 **Blinkit** 제휴 배포 | Serebii·ChampDex·pokemonchampions.run |
| 제공 기간 | 2026-09-09 ~ 2026-12-31 (일부 09-10 표기) | GamesRadar+·pokemonchampions.run은 시작일 표기 차이를 병기 |
| 상태 | **`s: "reported"` 유지** | 공식 홈페이지·공지 원문(1차 출처)을 확인하지 못해 `official`로 승격하지 않음 |

**확인한 2차 신뢰 출처 (모두 2026-12-24 열람)**

- Serebii — Pokémon Champions Serial Code Events: <https://www.serebii.net/pokemonchampions/serialcode.shtml> (공용 시리얼 코드 목록에 `10M1NTRNR`, 2026-09-09~12-31, Blinkit 제휴 100 Quick Coupons 기재) — 데이터 `src`로 유지
- PokéBase — Mystery Gift Codes: <https://pokebase.app/pokemon-champions/mystery-codes> (Active, Sep 9 2026 – Dec 31 2026)
- GameRant — New Pokemon Mystery Gift Code Officially Available Until December 31 (2026-09-11): <https://gamerant.com/pokemon-champions-mystery-gift-code-quick-coupon/>
- GamesRadar+ — All Pokemon Champions Mystery Gift codes (2026-12-01 갱신): <https://www.gamesradar.com/games/pokemon/pokemon-champions-mystery-gift-codes/>
- Nintendo Life — Pokémon Champions Mystery Gift Codes List: <https://www.nintendolife.com/guides/pokemon-champions-mystery-gift-codes-list>
- Game8 — ポケモンチャンピオンズ ふしぎなおくりもの一覧 (2026-12-24 05:47 갱신): <https://game8.jp/pokemon-champions/778139>
- ChampDex — Quick Coupons: <https://champdex.com/distributions/quick-coupons>
- pokedexmasters — Pokémon Champions Mystery Gift Codes (2026-12-11): <https://pokedexmasters.com/guides/pokemon-champions-mystery-gift-codes>
- pokemonchampions.run — Codes (2026-12-24 checked): <https://pokemonchampions.run/codes/>

**공식(1차) 출처 확인 시도**: `pokemon.com`·`pokemonkorea.co.kr`·`champions.pokemon.com` 소식·공지에서 `10M1NTRNR` 원문을 찾지 못했습니다(096-A 12-23 조사와 동일, 12-24 재검색에서도 공식 도메인 결과 없음). 따라서 `official` 승격 없이 `reported`를 유지하고, 출처·배포 맥락·확인일만 보강했습니다.

### 1.2 반영 내용 (최소 줄)

| 파일 | 변경 |
|---|---|
| `site/static/js/nexa-shared-data.js` | `pokemon:10M1NTRNR` 한 줄 `note` 보강 — Serebii(THE POKÉMON COMPANY 공용 시리얼 코드·인도 Blinkit 제휴·2026-09-09~12-31)·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8·ChampDex 등 확인, 100 퀵 쿠폰·전 지역 공용·계정당 1회, 12-24 확인(2026-12-24 기준·공식 웹 출처 미확인 → 제보로 분류). `s:"reported"`·`expireDate/ends:"2026-12-31"`·`src`(Serebii)·`reward` 유지 |
| `site/extra/codes/index.html` | JSON-LD FAQ 첫 답변에 `(2026-12-24 재확인 — Serebii·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8 등 추적기·매체는 인도 Blinkit 제휴 100 퀵 쿠폰 코드로 보도, 공식 공지는 없음)` 부기 / noscript 주요 코드 목록 `10M1NTRNR` 항목에 같은 보강·재확인 부기. 기존 문장(`…공식 홈페이지·공지 원문을 확인하지 못해 사용 성공 제보로 분류합니다`)은 그대로 유지 |
| `site/extra/pokemon/index.html` | 확인 결과 `10M1NTRNR`·쿠폰 문구 없음 → **수정 없음**(PR #174와 충돌 없음) |
| `tests/096a/test_096a_seo_data.py` | note 확인일 어서션 12-23 → 12-24, 보강 출처 어서션 추가 |
| `tests/103a/test_103a_coupon_source.py` | 신규 — reported 유지·만료일·src·note 출처·codes JSON-LD/noscript 문구 검증(23 checks) |
| `tests/097b/test_097b_stamina_tools.py`·`tests/099a/test_099a_seo_data.py` | 기존 어서션 그대로 통과(문구 유지) |

- `noteDateMs` 규칙(‘12-24 확인’ 같은 메모 날짜를 기준일로 사용)을 깨지 않도록 확인일은 `12-24 확인` 형식을 유지했습니다.

## 2. 구버전 테스트 5종 정리

최신 `source`(`884dcb4f`)에서 `tests/` 전체 비브라우저 Python 테스트를 실제 실행해 실패한 구버전 테스트 중, 쿠폰·코드센터·기준일 계열 5종을 정리했습니다.

| # | 파일 | 실패 원인(노후 내용) | 정리 |
|---|---|---|---|
| 1 | `tests/035e/verify_coupon_timer_035e.py` | (a) 공용 하네스가 코드센터 인라인 스크립트를 1개만 기대 → 083 ‘맨 위로’·099-B ‘서브탭’ 스크립트 추가로 2개 발견 (b) Part A가 12-22 만료 `SILVERPALACE1214`·활성 38/만료 37 스냅샷에 고정 (c) Part D가 `2026-12-21 14:12` 문자열 고정 | (a) `tests/035e/harness.py`(공용)·`tests/036e/harness.py` `inline_script()`가 `(function ()` 스크립트 중 **가장 긴 본문 스크립트**를 고르도록 수정 (b) Part A를 `scripts/coupon_pages.load_shared_data()` SSOT에서 다음 만료 경계·다음 다음 경계를 동적으로 계산해 검증 (c) Part D를 현재 데이터·문구 기준(공식 활성 코드 나열·만료 코드 비노출·`재점검 기준`·`만료 코드 탭`·`지금 시각으로 다시 판정`)으로 갱신 → **48건 통과** |
| 2 | `tests/036e/verify_old_slug_036e.py` | 하네스 스크립트 선택 실패 + 4개 어서션이 최신 UI와 불일치: MY 게임 추가 칩 16개(현재 14개=게임 14) · 캘린더 체크 7개(현재 8개, `ananta` 추가) · 안내 문구 `아직 설정하지 않아`→`관심 게임 미설정 — 전체 일정을 보여 줍니다.` · 코드센터 빈 상태가 `innerHTML`(span.co-empty-msg)로 렌더 | 하네스 수정 + 4개 어서션을 최신 SSOT/동작에 맞게 갱신 → **38건 통과** |
| 3 | `tests/036e/verify_reset_scope_036e.py` | 하네스 스크립트 선택 실패만(어서션은 최신 동작과 일치) | `tests/036e/harness.py` 수정만으로 **44건 통과** |
| 4 | `tests/094a/test_coupon_pages_094a.py` | 101-A의 스타레일 공식 코드 `STARRAILZZERO` 추가로 스냅샷 수치 어긋남 — ACTIVE 37→38, starrail 유효 5→6 | 두 스냅샷 수치를 최신 SSOT에 맞게 갱신(주석에 101-A 사유 명시) → **통과** |
| 5 | `tests/037e/verify_freshness_codes_037e.py` | 2026-12-21 14:12 데이터셋 스냅샷 고정(코드 15종 기준일 12-21·활성 37건·`data-checked="2026-12-21 14:12 KST"`·12-22 만료 `SILVERPALACE1214`·12-28 경계) — 096-A·097-B·101-A 이후 47건 중 22건 실패 | **폐기(SUPERSEDED)**: 같은 규칙을 최신 데이터로 검증하는 `tests/094a/test_coupon_pages_094a.py`(C1~C3 기준일·7일 경계·공식 URL)·`tests/035e/verify_coupon_timer_035e.py`(타이머·JSON-LD/noscript)·`tests/run_js_tests.py`로 대체됨을 파일 머리말에 명시, 실행 시 폐기 안내 출력 후 exit 0 |

- 하네스 공용 수정은 `tests/035e/harness.py`·`tests/036e/harness.py`의 `inline_script()` 1곳씩(페이지 본문 스크립트가 가장 긴 블록임을 이용).
- 참고: 이 밖에도 035-E~073-E 시기 스냅샷 테스트 다수가 실패 상태로 남아 있으나(예: `tests/035e/verify_personalization_035e.py`, `tests/037e/verify_freshness_calendar_037e.py`, 노드 의존 테스트는 이 환경에 `node` 부재로 실행 불가), 이번 지시 범위인 5종만 정리하고 나머지는 건드리지 않았습니다.
