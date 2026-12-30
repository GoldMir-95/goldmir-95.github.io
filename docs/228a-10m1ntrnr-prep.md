# 228-A — `10M1NTRNR` 만료 후속 준비 · `auto-refresh` 비긴급 경고 2건 현황

> 기준: `origin/source` `d23ff07da07a15d85d22b45595b738290b58cedc` · 점검 2026-12-30 KST(감사 `--as-of` 16:00 기준).
> **이번 브랜치에서 `site/static/js/nexa-shared-data.js` 는 수정하지 않았고, `patch-205a-expire-10m1ntrnr-2027-01-01.diff` 도 적용하지 않았습니다.**
> (아래 수치는 읽기·시뮬레이션(임시 사본)으로 실측한 것이며, 실제 전환은 2027-01-01 00:00 KST 이후 담당 트랙이 합니다.)
> **241-A 드라이런 리허설(2026-12-30 23:01 KST)**: `sha256sum site/static/js/nexa-shared-data.js` = `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` 일치 · `git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` rc 0(적용 안 함) · SSOT 무수정 확인.

## 1. 지금 상태 (실측 2026-12-30 16:00 KST)

| 항목 | 값 |
|---|---|
| 쿠폰 SSOT | `site/static/js/nexa-shared-data.js` — sha256 **`eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b`** (196-A `PJ2KEBRAYSRM` 만료 패치 적용 상태) |
| 활성 / 만료 | **39 / 38** (`coupon_audit.py --as-of "2026-12-30 16:00" --json` 의 `dataset.active_total` 39 · `expired_total` 38) |
| 감사 | `coupon_audit.py --as-of "2026-12-30 16:00" --strict` → error **0** · warn 28 · info 3 · exit 0 |
| `10M1NTRNR` | `ACTIVE` 의 `{"g":"pokemon","code":"10M1NTRNR","s":"reported","expireDate":"2026-12-31","ends":"2026-12-31"}` — `R5 D-1 만료 임박(긴급)` warn · `R8 미검증(제보만)` warn |
| 패치 파일 | `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` · sha256 `e3a998f973c7e73415c2a24f9d6723039394a524999525e6df40dbed27e8299a` · 지금 SSOT 에 `git apply --check` **통과(미적용)** |
| 2027-01-01 00:00 지금 상태 | `coupon_audit.py --as-of "2027-01-01 00:00" --strict` → **error 1** · `R3 pokemon:10M1NTRNR — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-31)` · warn 23 · info 4 · exit 2 |
| 패치 적용 시(임시 사본 실측) | `git apply` 성공 → sha256 **`2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f`** (196-A+205-A) · `--as-of "2027-01-01 00:00" --strict` → **error 0** · warn 23 · info 4 · exit 0 · 활성 **38** / 만료 **39** |

- `10M1NTRNR` 은 포켓몬 챔피언스 `reported`(미검증) 코드, 날짜만 있는 만료(2026-12-31)라 **2026-12-31 23:59:59 KST까지 활성**이 맞습니다(조기 만료 금지 — 지금 옮기지 않습니다).
- 패치는 `ACTIVE` 의 `10M1NTRNR` 줄을 빼서 `EXPIRED` 의 `AZHG3SKV31LU` 아래에 `"s":"dead"` 로 넣는 1줄 삭제 + 1줄 추가입니다(`expireDate`/`ends`/`reward`/`src` 유지, note 끝에 `2027-01-01 00:00 KST 만료 처리` 만 추가).

## 2. 2027-01-01 00:00 KST 이후 체크리스트

- [ ] ① 기준 파일 확인 — `sha256sum site/static/js/nexa-shared-data.js` 가 `eb063335101b8ec4516c4b3890aaa60f69a3bed3e0e4ae34fb082efa04acfb4b` 인지 본다.
      다르면(다른 작업으로 SSOT 가 바뀐 적이 있으면) diff 를 강제 적용하지 말고 `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.md` §4 수동 절차로 옮긴다.
- [ ] ② `git apply --check data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff` → `git apply data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff`
- [ ] ③ 적용 후 sha256 이 `2f7f2d185f61a5b19206e5f6be39b2c98646d6eec8378d8a79990993d3b9777f` 인지 확인(196-A 가 이미 적용된 전제).
- [ ] ④ `python3 scripts/coupon_audit.py --as-of "2027-01-01 00:00" --strict` → **error 0** · 활성 38 / 만료 39 · exit 0. (`--json` 의 `dataset.active_total=38` · `expired_total=39`)
- [ ] ⑤ §3 허브 본문 3곳(4개 위치)의 `10M1NTRNR` 문구를 만료 기준으로 정리(각 파일 소유 트랙과 함께).
- [ ] ⑥ §4 동반 테스트를 만료 기준으로 갱신하고 `pytest` 통과.
- [ ] ⑦ `python3 scripts/build.py --clean` · `python3 scripts/check_build.py`(0/0) · `python3 tests/verify_images.py`(0/0) · `python3 tests/run_js_tests.py`(rc 0) · `pytest tests/228a tests/070e tests/205a tests/123a tests/107a tests/103a tests/201a tests/220b tests/219b tests/097b` PASS.
- [ ] ⑧ `dist/**` 커밋 0건 확인 후 PR.
- [ ] 롤백: `git checkout -- site/static/js/nexa-shared-data.js` (또는 `git apply -R data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.diff`).

## 3. 동반 수정이 필요한 허브 본문 위치 (`grep -rn "10M1NTRNR" site`)

| 파일 | 위치 | 지금 문구 | 만료 후 할 일 |
|---|---|---|---|
| `site/extra/codes/index.html` | L26 JSON-LD(FAQ 답변) | `포켓몬 챔피언스 10M1NTRNR(12월 31일까지 표기)는 공식 홈페이지·공지 원문을 확인하지 못해 미검증(제보만) 코드로 분류합니다(2026-12-24 재확인 …)` | "12월 31일까지 표기" → 만료 표기로 정리(미검증 분류 문구는 유지). **`codes/**` 는 이번 228-A 수정 금지 목록** — codes 소유 트랙에서 처리 |
| `site/extra/codes/index.html` | L984 `<noscript>` | `포켓몬 챔피언스 10M1NTRNR(12-31 표기·공식 원문 미확인이라 미검증 분류). Serebii·PokéBase…` | 만료 코드로 표기(만료 목록 쪽으로 이동 안내). 위와 같은 파일·같은 소유 트랙 |
| `site/extra/calendar/index.html` | L803 `<noscript>` 요약 | `… — 12-31 포켓몬 챔피언스 10M1NTRNR 만료 · 2027-01-04 11:59 실버 팰리…` | 2027-01-01 이후 지난 일정이므로 요약에서 제거/갱신(소유 트랙) |
| `site/extra/calendar/index.html` | L1184 이벤트 `k-code` | `short:"10M1NTRNR 만료"`, `checked:"2026-12-30 00:50 KST"`, `start:"2026-12-31"`, `note:"12-31까지 유효 (아직 만료 아님) · 퀵 쿠폰 100장…"` | `note` 의 "아직 만료 아님" 제거 → "12-31 만료됨" 으로. `start`·`checked` 는 그대로 두거나 실제 확인일로 |
| `site/extra/my/index.html` | L1840 이벤트 `k-code` | `{ id:"k-code", g:"pokemon", t:"code", short:"10M1NTRNR 만료", title:"포켓몬 챔피언스 10M1NTRNR 시리얼 코드 만료", start:"2026-12-31" }` | 날짜(`start`)는 그대로 유효(이미 만료일). 문구 변경 필요 없음 — 확인만 |

- `site/extra/codes/**` 는 이번 228-A 의 **절대 수정 금지 경로**이고 `calendar`·`my` 도 다른 트랙 소유라 이번 브랜치에서는 손대지 않았습니다(위치 정리만).
- `data/codes/patch-205a-expire-10m1ntrnr-2027-01-01.md` §6 도 같은 한계를 적고 있습니다: 캘린더 `k-code` 문구는 별도 소유 파일이라 diff 에 미포함.

## 4. 동반 수정이 필요한 테스트 (2026-12-30 현재 PASS → 만료 전환 뒤 기대값 갱신 필요)

| 테스트 | 지금 고정값(예시) | 만료 뒤 |
|---|---|---|
| `tests/123a/test_123a_four_games_sync.py` | L155~179: 4게임 활성 쿠폰 `[{"g":"pokemon","code":"10M1NTRNR","s":"reported","expiry":"2026-12-31","dday":2}]` · `unverified[0]=10M1NTRNR` · C1 warn `dday 2` | 활성 쿠폰 0건 · `unverified` 만료 쪽으로 · C1 warn 없음(또는 만료 기준) |
| `tests/107a/test_107a_audit.py` | L85~86 `active` 에 `pokemon:10M1NTRNR` `reported` 존재 · L150~154 캘린더 `k-code` `start == expireDate` | `active` 가 아니라 `expired`(`s:"dead"`)에서 확인 · 캘린더 `start` 는 유지 |
| `tests/103a/test_103a_coupon_source.py` | L45~46 `active+expired` 합집합 1건 존재(그대로 PASS 가능) · L73~87 `/codes/` FAQ·noscript 문구 고정 | §3 codes 본문을 고치면 그 문구도 함께 고쳐야 함 |
| `tests/201a/test_201a_coupon_pj2kebraysrm_verification.py` | L134~146 "196-A 적용 후 2027-01-01 00:00 → error 1 R3 10M1NTRNR" · active 줄 존재 확인 | 패치 적용 후에는 error 0 · `EXPIRED` 로 이동 확인으로 |
| `tests/220b/test_220b.py` | L8 `'10M1NTRNR(12월 31일까지 표기)' in codes` | codes FAQ 문구 정리와 함께 |
| `tests/219b/test_219b.py` | L7 `'12-31까지 유효 (아직 만료 아님)' in cal` | 캘린더 `k-code` note 정리와 함께 |
| `tests/097b/test_097b_stamina_tools.py` | L32 `'10M1NTRNR(12월 31일까지 표기)는 … 미검증(제보만) 코드로 분류' in codes` | codes FAQ 문구 정리와 함께 |
| `tests/205a/test_205a_guide_coupon_cleanup.py` | diff·문서 sha256 및 "현재 SSOT 그대로/부분 적용" 시뮬레이션(임시 사본) | 패치가 SSOT 에 적용되면 "현재 SSOT" 기준 시나리오·문서 sha 를 새 기준으로 재정렬 |
| `tests/110a` · `tests/109a` · `tests/114a` | 검색 색인/운영팩 별칭 확인에 문자열 `10M1NTRNR` 포함(지금 PASS) | 만료 후 검색 색인에서 빠지는지 여부를 먼저 확인하고 기대값 정합 |

- 이미 기준선에서 실패 중인 날짜 고정 테스트(이번에 새로 생긴 실패 아님): `tests/117a`(AS_OF 2026-12-25, 2 failed) · `tests/127a`(AS_OF 2026-12-26, 3 failed) · `tests/189a`(D-3 스냅샷, 1 failed) — 만료 전환과 별개로 이미 낡음.
- `tests/072e` 는 mock 데이터만 쓰므로 영향 없음(현재도 다른 이유로 실패 — 아래 참고).

> 참고(범위 밖 발견): 쿠폰 정리 이후 낡은 실버 쿠폰 테스트가 `tests/069e`·`071e`·`072e`·`073e` 에 남아 기준선에서 실패합니다(070-E 는 이번에 정합). 이번 228-A 범위는 `tests/070e` 뿐이라 나머지는 손대지 않았습니다.

## 5. `auto-refresh` 비긴급 경고 2건 — 정확한 현황과 후속 정리 계획

실측(`python3 scripts/auto_refresh.py --dry-run --now "2026-12-30T15:30:00+09:00"`):
`CHANGED=0 MOVED=0 DETECTIONS=3 ACTIONABLE=0 WARNINGS=3 URGENT=1 NEEDS_REVIEW=1 FINGERPRINT=d51aef6d0b84`

| 구분 | 경고 문구 | 성격 |
|---|---|---|
| 긴급 1건 | `[긴급] 포켓몬 챔피언스 10M1NTRNR 만료 2026-12-31 (32시간 30분 남음)` | §1~§4 의 만료 후속 |
| **비긴급 ①** | `[경고] 쿠폰 데이터셋 점검일 2026-12-21 — 9일 경과 (기준 3일) 재점검 필요` | 아래 5-1 |
| **비긴급 ②** | `[경고] 캘린더 일정 checked 7일 초과 21건 (가장 오래된 2026-12-16) 재확인 필요` | 아래 5-2 |

### 5-1. 쿠폰 데이터셋 점검일 `2026-12-21` (9일 경과 · 기준 3일)

- 근거: `site/static/js/nexa-shared-data.js` L21 `var VERIFIED_DATE = "2026-12-21";` · L22 `var VERIFIED_AT = "2026-12-21 16:00 KST";`
- 판정: `scripts/auto_refresh.py::freshness_warnings_detailed` — `now.date() - VERIFIED_DATE > 3일` 이면 warn. 2026-12-30 기준 9일 경과.
- **지금 날짜만 올리지 않습니다** — 이 값은 고정 SSOT(`nexa-shared-data.js` 은 이번 브랜치 동결·수정 금지)이고, 196-A/205-A 패치의 sha256 기준(=`eb063335…`→`2f7f2d18…`)이 이 파일에 묶여 있어 임의로 바꾸면 패치·테스트가 함께 깨집니다.
- 후속 정리 계획(2027-01-01 00:00 KST 이후):
  1. 먼저 205-A 패치(`10M1NTRNR` 만료)를 적용해 활성 38 / 만료 39 기준으로 맞춘다.
  2. **실제 재점검**을 한다: 활성 38종의 출처 페이지를 열어(공식 확인 14 · 사용 성공 제보 1 · 미검증 17 · 만료 확인 중(판정 갈림 R7) 6 — `genshin:CDOF4X83H7X2` · `silver:SILVERPALACESPB` · `starrail:4TKSX77Y58QK` · `starrail:5S6ZHRWTDNJB` · `starrail:CTK5DRQVT48F` · `wuwa:DVME2MOHOQJT`) 지금도 유효한지 확인·정리한다.
  3. 그 확인을 마친 **실제 확인일**로 `VERIFIED_DATE`·`VERIFIED_AT` 을 갱신한다(그 날짜에 확인한 근거를 남긴다).
  4. SSOT sha256 이 바뀌므로 `data/codes/patch-*.md` / `tests/196a`·`tests/205a` 의 기준 sha·시뮬레이션 문서를 새 기준으로 재기준화한다.
  5. 재발 방지: 주 1회(예: 월요일) 쿠폰 활성 목록 재점검을 정해 `VERIFIED_DATE` 를 3일 기준 안에 유지한다.

### 5-2. 캘린더 일정 `checked` 7일 초과 21건 (가장 오래된 `2026-12-16`)

- 근거: `site/extra/calendar/index.html` 의 `checked: "YYYY-MM-DD"` 26건 중 7일 초과(2026-12-30 기준) **21건**: `2026-12-16` 9건 · `2026-12-20` 1건 · `2026-12-21` 11건.
  신선한 쪽은 `2026-12-24` 2건(`t-next`·`t-patch`) · `2026-12-30` 3건(`g-code2`·`g-quest`·`k-code`)뿐입니다.
- 대부분 이미 **지난 일정**(12-16~12-21 업데이트 점검·개막·코드 만료·배너 종료·대회)이라 `checked` 는 그 일정을 마지막으로 확인한 날입니다.
- **지금 `checked` 날짜만 바꾸지 않습니다** — ① `calendar/index.html` 은 이번 228-A 범위 밖(다른 트랙 소유) ② `checked` 는 "사람이 그 날짜에 원문을 확인했다"는 기록이라 근거 없이 올리면 거짓 기록이 됩니다.
- 후속 정리 계획:
  1. 지난 일정은 목록에서 정리한다(이미 끝난 일정 21건을 캘린더 표시 목록에서 내리거나 아카이브 처리) — 그러면 `checked` 경고도 함께 줄어든다.
  2. 남겨야 할 일정(다가오는 것 중심)만 원문(공식 공지·출처 링크)을 실제로 다시 확인해 `checked` 를 실제 확인일로 갱신한다.
  3. `12-30` 확인된 3건(`g-code2`·`g-quest`·`k-code`) 중 `k-code` 는 2027-01-01 만료 후 §3 대로 문구를 정리한다.
  4. 목표: `auto_refresh` 캘린더 경고 0건(7일 이내 checked 또는 지난 일정 정리 완료).

<details><summary>5-2. `checked` 7일 초과 21건 목록 (2026-12-30 기준)</summary>

| checked | id | 제목 |
|---|---|---|
| 2026-12-16 | `g-code1` | 원신 POYMANSXF877 코드 만료 |
| 2026-12-16 | `g-maint` | 원신 7.3 「그녀가 사랑한 세상」 업데이트 점검 |
| 2026-12-16 | `g-open` | 원신 7.3 「그녀가 사랑한 세상」 개막 · 전반 기원 「극야의 첫 여명」 |
| 2026-12-16 | `k-go` | 포켓몬 챔피언스 · Pokémon GO 연동 캠페인 종료 |
| 2026-12-16 | `k-mc` | 포켓몬 챔피언스 Monthly Challenge Series 2026.12 개최 |
| 2026-12-16 | `past-g-code` | 원신 7.3 방송 코드 3종 만료 |
| 2026-12-16 | `past-p-launch` | 실버 팰리스 1.0 정식 출시 |
| 2026-12-16 | `past-s-code` | 스타레일 4.8 방송 코드 3종 만료 |
| 2026-12-16 | `past-w-code` | 명조 4.0 프리뷰 코드 3종 만료 |
| 2026-12-20 | `s-code` | 스타레일 2026HYFXOXO · REDVELVETFR1 코드 만료 |
| 2026-12-21 | `a-release` | 무한대(ANANTA) 전 세계 동시 출시 예정 |
| 2026-12-21 | `k-bp` | 포켓몬 챔피언스 배틀패스 시즌 M-9 종료 |
| 2026-12-21 | `k-gc` | 포켓몬 챔피언스 Global Challenge 2027 III 개최 |
| 2026-12-21 | `l-next` | 리그 오브 레전드 27.1 패치 예정 · 2026 랭크 시즌 3 종료 |
| 2026-12-21 | `p-banner` | 실버 팰리스 한정 공연 「개미의 복수」 종료 — 신데렐라 |
| 2026-12-21 | `p-code` | 실버 팰리스 SILVERPALACE1214 쿠폰 만료 |
| 2026-12-21 | `s-gift` | 스타레일 오프닝 기프트 수령 마감 — 아케론·단항·음월·경원 중 1명 |
| 2026-12-21 | `s-maint` | 스타레일 4.8 「필름에서 온 여행객」 업데이트 점검 |
| 2026-12-21 | `s-open` | 스타레일 4.8 버전 개막 |
| 2026-12-21 | `w-maint` | 명조 4.0 「저물어 가는 고향, 아물지 않은 상처」 업데이트 점검 |
| 2026-12-21 | `w-open` | 명조 4.0 개막 · 연간 대형 스토리 「영원을 밝힐 불씨」 |

</details>
