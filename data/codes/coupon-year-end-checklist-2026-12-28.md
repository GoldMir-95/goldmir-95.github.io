# 193-A — 연말·신년 쿠폰 만료 정리 체크리스트 (2026-12-28 18:10 KST)

> **SSOT 는 이 파일이 아닙니다.** 운영 쿠폰의 단일 진실 공급원은 `site/static/js/nexa-shared-data.js` 하나입니다. 이 문서는 **읽기 전용 감사·체크리스트**이며 `site/**` 는 193-A 수정 금지 영역이라 **원본 JS 와 운영 화면은 수정하지 않았습니다.**
>
> - 기준 커밋: `origin/source` `870a7dadf58d3035704d613a2ed3777e74f6f070`
> - 기준 시각: **2026-12-28 18:10 KST** (`Asia/Seoul`)
> - SSOT 실측: `site/static/js/nexa-shared-data.js` · `VERIFIED_AT 2026-12-21 16:00 KST` · sha256 `c02c8470eeed093ab33b7d2ad438fb23f30edafa76d65ecab7bbe186afb56edf` (2026-12-28 18:10 시점 · 190-A 의 14:00 스냅샷 해시와 동일 → 이 사이 SSOT 무변경)
> - 감사 명령: `python3 scripts/coupon_audit.py --as-of "2026-12-28 18:10"` (요약) · `--json` (기계 판독) · 캘린더 점검 포함(기본)
> - 공식 사이트 실시간 재조회는 이번 작업에서 하지 않았습니다(외부 요청 0 · SSOT 에 기록된 공식 출처 URL·메모만 대조). **official 승격 0건(공식 승격 0건) · 허위 쿠폰 추가 0건 · 추측 만료일 0건.**

## 1. 감사 요약 — `--as-of "2026-12-28 18:10"` 실측

| 지표 | 값 |
|---|---|
| 활성(ACTIVE) / 만료(EXPIRED) | **40건 / 37건** |
| 활성 상태 분포 | 공식 확인(`official_active`) **15** · 사용 성공 제보(`user_reported_success`) **1** · 미검증(`unverified`) **18** · 만료 확인 중(`verifying_expiry`) **6** · 만료 0 |
| 감사 findings | **error 0** · warn 30 · info 1 |
| 만료 D-3 이내(`expiring_d3`, R5) | **2건** — `PJ2KEBRAYSRM`(D-1) · `10M1NTRNR`(D-3) |
| 만료 D-4~D-7(`expiring_d7`, R6) | 0건 |
| 만료일 지난 ACTIVE 잔존(`expired_overdue`/R3) | **0건** |
| 중복 코드(R1) · 출처 누락(R2) · EXPIRED 버킷 비-dead(R4) | 0 · 0 · 0 |
| 캘린더 연동 경고(C1) | 4건 — `g-code2` D-2(`PJ2KEBRAYSRM` 만료) · `g-quest` D-3(7.3 Discord Quest) · `k-code` D-3(`10M1NTRNR` 만료) · `k-gc` D-0(글로벌 챌린지) — `site/extra/calendar/index.html` 소유라 **미수정** |
| 캘린더 예정(C2 info) | 1건 — `p-banner` D-7(실버 신데렐라 픽업 종료) |

- warn 30건의 구성: R5 2 + R7(판정 갈림) 6 + R8(미검증) 18 + C1 4. 오늘(18:10) 만료된 활성 코드는 없어 **지금 EXPIRED 로 옮길 코드 0건**.

## 2. 활성 쿠폰 D-day (만료일이 있는 활성 4건)

| 게임 | 코드 | 상태(`s`) | 판정 | 만료일 (KST) | D-day (18:10 기준) | 공식 출처 정합성 | 비고 (SSOT note 요약) |
|---|---|---|---|---|---|---|---|
| 원신 | `PJ2KEBRAYSRM` | official | 공식 확인 | `2026-12-29` (시각 미공지) | **D-1** — 내일 만료 예정 | ✅ 공식 — `https://genshin.hoyoverse.com/ko/gift?code=PJ2KEBRAYSRM` | 10-23 공식 게시(추적기 기록) · 만료 12-29 다수·12-30 표기도 있어 하루 차이 · 공식 만료 공지 없음 · 전 서버(중국 제외) · 12-23 확인(추적기·위키 활성) |
| 포켓몬 챔피언스 | `10M1NTRNR` | reported | 미검증(제보만) | `2026-12-31` (시각 미공지) | **D-3** — 3일 뒤 만료 예정 | ⚠️ 비공식 — Serebii(`https://www.serebii.net/pokemonchampions/serialcode.shtml`) · 공식 홈페이지·공지 원문 확인 불가 | Serebii(THE POKÉMON COMPANY 공용 시리얼 코드·인도 Blinkit 제휴·2026-09-09~12-31)·PokéBase·GameRant·GamesRadar+·Nintendo Life·Game8·ChampDex 등 확인(일부 12-30 표기) · 100 퀵 쿠폰 · 전 지역 공용 · 계정당 1회 · 보상 메일 박스 |
| 원신 | `TSARITSASCALLTOARMS` | official | 공식 확인 | `2027-01-16T00:59` | D-19 (18일 6시간 남음) | ✅ 공식 — `https://genshin.hoyoverse.com/ko/news/detail/167688` | 7.3 웹이벤트 〈여왕의 소집령〉(12-16~12-21) 참가 보상 · 공식 원문 `valid until January 15, 2027, 23:59 (UTC+8)` → KST 2027-01-16 00:59 |
| 원신 | `YSUQJBOHAYII` | reported | 미검증(제보만) | `2027-02-12` (시각 미공지) | D-46 | ⚠️ 비공식 — `https://www.digwow.net/` | 추적기 1곳만 2027-02-12 만료 표기 · 다른 곳은 미표기 |

- 만료일이 있는 활성 코드는 위 4건뿐, 나머지 **36건은 만료일 미정**(SSOT 에 `ends` 없음).
- **`10M1NTRNR` 은 D-3 임박하지만 `s: "reported"`(미검증) 그대로 유지** — 공식 출처가 확인되지 않아 `official` 로 올리지 않습니다(미확인 승격 0건).

## 3. 공식 출처 정합성 (ACTIVE 40건 · `scripts/coupon_pages.py#is_official_code_url` 실측)

| 구분 | 건수 | 공식 도메인 `src` 일치 |
|---|---:|---|
| `s: "official"` 활성 코드 | **15** | **15/15 ✅** (일치 100%) — 공식 도메인 출처가 아닌 official 0건 |
| `reported` 활성 코드(제보·미검증 18 + 판정 갈림 6 + 성공 제보 1) | 25 | 해당 없음(비공식 추적기·커뮤니티 출처) — `official` 승격 0건 |

공식 확인 15건의 출처 도메인 분포: `genshin.hoyoverse.com` 8건(`PJ2KEBRAYSRM`, `TSARITSASCALLTOARMS`, `AMONGSNEZHNAYA`, `BDDXLL2RKD9S`, `GS73XOQOTQ`, `GS73XIABBB`, `GS73XDGELU`, `ANASTASYA`) · `wutheringwaves.kurogames.com` 1건(`WUTHERINGGIFT`) · `hsr.hoyoverse.com` 5건(`STARRAILGIFT`, `OMEGA`, `CREATIONNYMPH`, `FAREWELL`, `IFYOUAREREADINGTHIS`) · `hoyolab.com` 1건(`STARRAILZZZERO`).

- 판정 갈림(`verify: true`, 6건 — 상태 유지): `silver SILVERPALACESPB` · `genshin CDOF4X83H7X2` · `wuwa DVME2MOHOQJT` · `starrail 5S6ZHRWTDNJB` · `4TKSX77Y58QK` · `CTK5DRQVT48F`.
- 사용 성공 제보 1건: `silver JPOOH`(GamesRadar+ 소개·아시아 서버 교환 사례, 엘리멘타 공식 발표 없음 → `reported` 유지).
- 실버 팰리스 공식 뉴스에 새 공식 리딤 코드 없음(SSOT 기준 · 만료된 `SILVERPALACE1214` 는 EXPIRED 버킷에 정리됨). 2026-12-28 실시간 공식 페이지 재확인은 하지 않았습니다.

## 4. 연말·신년 정리 체크리스트 (우선순위 순)

### 4-1. `PJ2KEBRAYSRM` (원신 · official · 2026-12-29 · **D-1**)

- [ ] **12/29 23:59:59 KST 까지 활성 유지** — 만료일만 있는 코드는 당일 끝까지 유효(`scripts/coupon_audit.py` 규칙 실측). 12/29 낮에 미리 `EXPIRED` 로 옮기지 않습니다.
- [ ] 12/29 23:59 시뮬레이션: `python3 scripts/coupon_audit.py --as-of "2026-12-29 23:59" --strict` → **error 0** (실측: warn 29 · info 1).
- [ ] **12/30 00:00 KST 이후** `site/static/js/nexa-shared-data.js` 에서 `ACTIVE` → `EXPIRED` 이동: `s: "dead"`, `expireDate`/`ends: "2026-12-29"` 유지(`site/**` 수정 권한 트랙에서 처리).
- [ ] 이동 직후 `python3 scripts/coupon_audit.py --as-of "2026-12-30 00:00" --strict` → **error 0** 확인. (현재 미이동 상태 시뮬레이션 실측: `error 1` — `R3 genshin:PJ2KEBRAYSRM — 만료일이 지났는데 ACTIVE 목록에 남아 있음 (2026-12-29)`.)
- [ ] 캘린더 `g-code2`(D-2) 문구도 같은 시점에 정리(`site/extra/calendar/index.html`, 별도 소유).

### 4-2. `10M1NTRNR` (포켓몬 챔피언스 · reported · 2026-12-31 · **D-3**)

- [ ] **12/31 23:59:59 KST 까지 활성 유지** (일부 출처 12-30 표기 — SSOT 는 `ends: "2026-12-31"` 기준).
- [ ] **2027-01-01 00:00 KST 이후** `ACTIVE` → `EXPIRED` 이동: `s: "dead"`, `ends: "2026-12-31"` 유지, **미검증(status) 표기는 그대로**.
- [ ] 이동 전 현재 상태 `--strict` 시뮬레이션(실측): `2026-12-31 23:59` → error 1(`PJ2KEBRAYSRM` R3만) · `2027-01-01 00:00` → **error 2**(+`R3 pokemon:10M1NTRNR`). 두 건 모두 옮긴 뒤 `--strict` → error 0 확인.
- [ ] 캘린더 `k-code`(D-3) 문구 정리(별도 소유).

### 4-3. 그 다음 만료(참고)

- [ ] **2027-01-17 00:00 KST 이후** `TSARITSASCALLTOARMS` (원신 · official · `2027-01-16T00:59`) → `EXPIRED` 이동(`s: "dead"`).
- [ ] **2027-02-13 00:00 KST 이후** `YSUQJBOHAYII` (원신 · reported · `2027-02-12`) → `EXPIRED` 이동(미검증 유지).
- [ ] `VERIFIED_AT 2026-12-21 16:00 KST` 는 2026-12-28 기준 **7일 경과**(`STALE_DAYS=7` 관례) → 다음 쿠폰 갱신 때 실제 재확인 시각으로 갱신.

### 4-4. 연말·신년 신규 쿠폰 점검

- [ ] 새 공식 코드는 **공식 페이지 원문 확인 전까지 추가 금지**. 현재 SSOT 활성 40건 중 2026-12-28 이후 새로 확인된 공식 코드 0건(190-A 14:00 스냅샷과 동일 집합 · sha256 동일).
- [ ] `reported`/`verify` 코드 25건은 재확인 출처가 갈리면 상태 유지, 공식 근거가 확인될 때만 `official` 로 승격.

## 5. 시뮬레이션 실측 (`--strict`, SSOT 무수정 상태)

| 기준 시각 (KST) | 활성/만료 | error | warn | info | error 내용 |
|---|---|---:|---:|---:|---|
| 2026-12-28 18:10 (현재) | 40 / 37 | **0** | 30 | 1 | — |
| 2026-12-29 23:59 | 40 / 37 | **0** | 29 | 1 | — (만료 전) |
| 2026-12-30 00:00 | 40 / 37 | 1 | 28 | 3 | `R3 genshin:PJ2KEBRAYSRM` |
| 2026-12-31 23:59 | 40 / 37 | 1 | 27 | 4 | `R3 genshin:PJ2KEBRAYSRM` |
| 2027-01-01 00:00 | 40 / 37 | 2 | 23 | 4 | `R3 genshin:PJ2KEBRAYSRM` · `R3 pokemon:10M1NTRNR` |

→ 위 표 그대로 **12/30 00:00 전에 `PJ2KEBRAYSRM`, 2027-01-01 00:00 전에 `10M1NTRNR` 을 EXPIRED 로 옮기면** 각 시점 error 0 이 유지됩니다.

## 6. 적용 방법 (site/** 담당자용 · 이번 작업 미적용)

1. `site/static/js/nexa-shared-data.js` 의 `active` 배열에서 대상 코드 객체를 `expired` 배열로 이동하고 `"s": "dead"` 로 바꿉니다(만료일 필드 유지).
2. `VERIFIED_AT` 을 실제 재확인 시각으로 갱신(선택).
3. 검증: `python3 scripts/coupon_audit.py --as-of "<반영 시각>" --strict` → error 0 · `expired_overdue` 0 · R4 0.
4. `python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py` → 오류 0.
5. 배포 후 `/codes/` 화면에서 EXPIRED 버킷 이동 확인.

## 7. 범위·한계 (정직)

- 이 문서는 **체크리스트·감사 스냅샷**이며 190-A PR #338 이 만든 14:00 시점 JSON 스냅샷(`data/codes/coupon-status-2026-12-28.json`)과 파일 경로가 겹치지 않도록 별도 파일명(`coupon-year-end-checklist-2026-12-28.md`)으로 정리했습니다. 두 문서의 18:10 시점 수치는 동일 규칙(`coupon_audit.py`)·동일 SSOT 해시에서 나옵니다.
- 실제 운영 쿠폰 이동(`ACTIVE→EXPIRED`)·화면 문구 수정·공식 사이트 재조회·검색엔진/콘솔 작업은 **실행하지 않았습니다**.
- 191-A Issue #32 댓글(`https://github.com/GoldMir-95/goldmir-95.github.io/issues/32#issuecomment-8144660538`, 2026-12-28 17:43 KST)의 D-1/D-3 체크리스트와 같은 결론입니다.
