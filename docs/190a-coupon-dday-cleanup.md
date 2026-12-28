> **190-A 통합 사본** — 189-A 산출물 `docs/189a-coupon-dday-cleanup.md` 와 같은 내용입니다(190차 지시서 통합 반영).

# 189-A — `/ko/codes/` 활성 쿠폰 D-day 정리 · 만료 코드 점검 (2026-12-28 14:00 KST)

> 기준 `origin/source` `eac6b199` · 점검 시각 **2026-12-28 14:00 KST** · 감사 스냅샷 `data/codes/coupon-status-2026-12-28.json`
> **SSOT**: `site/static/js/nexa-shared-data.js` (`VERIFIED_AT 2026-12-21 16:00 KST` · sha256 `c02c8470…f56edf`). `site/**` 는 189-A 수정 금지라 **원본은 수정하지 않았습니다.**

## 1. 요약 (실측 — `python3 scripts/coupon_audit.py --as-of "2026-12-28 14:00"`)

| 지표 | 값 |
|---|---|
| 활성(ACTIVE) / 만료(EXPIRED) | **40건 / 37건** |
| 활성 상태 분포 | 공식 확인 15 · 사용 성공 제보 1 · 미검증 18 · **만료 확인 중 6** · 만료 0 |
| 감사 findings | **error 0** · warn 30 · info 1 |
| 만료일이 지난 ACTIVE 잔존 (`R3 expired_still_active` · `expired_overdue`) | **0건** |
| 중복 코드(R1) · 출처 누락(R2) | 0건 · 0건 |

- 활성 40건 중 `ends`(만료일)가 있는 코드는 **4건**뿐이고, 나머지 36건은 만료일 미정입니다.
- 지금 만료된 활성 코드는 없습니다 → **이번에 옮길 만료 코드 0건**. 대신 D-1/D-3 두 건이 곧 만료되므로 아래 후속 일정을 남깁니다.

## 2. 활성 쿠폰 D-day (만료일 있는 활성 4건)

| 게임 | 코드 | 상태 | 판정 | 만료일 (KST) | D-day | 비고 |
|---|---|---|---|---|---|---|
| 원신 | `PJ2KEBRAYSRM` | official | 공식 확인 | `2026-12-29` | **D-1** (내일 만료 · 시각 미공지) | 원석 60 · 추적기마다 12-29/12-30 하루 차이 · 공식 만료 공지 없음 |
| 포켓몬 챔피언스 | `10M1NTRNR` | reported | 미검증 | `2026-12-31` | **D-3** | Serebii 배포 코드 · 사용 성공 제보 없음 |
| 원신 | `TSARITSASCALLTOARMS` | official | 공식 확인 | `2027-01-16 00:59` | D-19 | 공식 웹이벤트 보상 · 원문 `valid until January 15, 2027, 23:59 (UTC+8)` |
| 원신 | `YSUQJBOHAYII` | reported | 미검증 | `2027-02-12` | D-46 | 미검증(제보만) |

- 감사 `expiring_d3` 2건 = 위 `PJ2KEBRAYSRM`(D-1)·`10M1NTRNR`(D-3). `expiring_d7` 0건.
- 캘린더 연동 경고 4건(`g-code2` D-2 · `g-quest` D-3 · `k-code` D-3 · `k-gc` D-0)은 `site/extra/calendar/index.html` 소유(`site/**`)라 손대지 않았습니다.

## 3. 만료 처리 상태 — 37건 (`EXPIRED` 버킷, 전부 `s=dead`)

| 게임 | 건수 | 코드 (만료일 있는 코드는 괄호) |
|---|---|---|
| 원신 | 14 | AZHGG7H2ZQZS, 2BJ64QRZ7RT8, AZHG3SKV31LU(12-16), POYMANSXF877(12-16 01:00), THEHEADMAID(12-07), CRYOARCHONAFS(12-07), THEWORLDSHELOVES(12-07), ARCHONSANSWERS(11-29), KEEPUPWITHMITYA(11-16), PHOTOTIME(10-26), EXPERTMITYA(10-26), HOUROFRUIN(10-26), MIJIQ23V2437, GENSHINGIFT |
| 붕괴: 스타레일 | 11 | 2026HYFXOXO(12-18 00:59), REDVELVETFR1(12-18 00:59), HT4DV8SBYFTB(12-14), 7SLDDQTSZESF(12-14), 4A5DU8BBHXT3(12-14), NEVERGONNAGIVE(11-01), NEVERGONNAMAKE(11-01), AHABLESSYOU(11-01), NS4DU8AAGXBP, 7B4VU9SSYEVT, AEONAHA |
| 명조 | 6 | NEWFEDERATION(12-14), CHAPTEROFTHEYEAR(12-14), MECHREADY(12-14), TRAINOFSOULS(11-09), BLOOMINGFLOWERS(11-09), SCHOOLLIFE(11-09) |
| 포켓몬 챔피언스 | 5 | LA1CTRA1N1NG27(11-22), CHAMP10N(08-31), HAJ1MAR1G1FT(08-31), W0R1DCHAMP10NS26(08-31), ENJ0YW0RLDS26(09-04) |
| 실버 팰리스 | 1 | **SILVERPALACE1214**(2026-12-22 00:59) — 공식 뉴스 링크(`silverpalace.elementagames.com/ko-kr/news`) · 이미 만료 버킷에 정리됨 |

- R4(`expired_bucket_not_dead`) 0건: 37건 전부 `s=dead`.
- `python3 scripts/coupon_audit.py --as-of "2026-12-29 14:00" --strict` 시뮬레이션: 12-29 14:00에는 둘 다 아직 만료 전(날짜만 있는 만료는 당일 23:59:59 KST까지 유효) → **error 0**. `--as-of "2027-01-01 14:00"` 이면 `PJ2KEBRAYSRM`·`10M1NTRNR` 이 R3 error 로 잡힘(아래 후속 조치 필요).
- `SILVERPALACE1214`의 후속: 실버 1.0 런칭 코드는 이미 만료 처리됐고, 2026-12-28 공식 뉴스(12-24 수정사항·12-19 편지·12-16 보급)에 **새 리딤 코드 공지 없음**.

## 4. 판정 갈림 · 미검증 (승격 없음)

- **만료 확인 중(`verify=true`) 6건** — 활성/만료 표기가 출처마다 갈림: `silver SILVERPALACESPB` · `genshin CDOF4X83H7X2` · `wuwa DVME2MOHOQJT` · `starrail 5S6ZHRWTDNJB` · `4TKSX77Y58QK` · `CTK5DRQVT48F`. 공식 근거가 없어 상태 유지.
- **미검증(제보만) 18건**: 실버 `SP1214·SP777·SP888·SILVERGIFT` / 원신 `ULBBS93Q1I7R·QYJWFB784MFL·YSUQJBOHAYII·QYJW92K1DS3X·QYJW21ZVV5Z8·QYJWQVRI39BE·KHTQ9H12ZRJO·GS73XANLRT·GS73XANALH·QIZSPTZEZGVG·IVYY6F3FI6ZM·IVYY41SS212I` / 스타레일 `5A5VAMGNBAV3` / 포켓몬 `10M1NTRNR`.
- **사용 성공 제보 1건**: `silver JPOOH` (GamesRadar+ 동작 확인 소개·아시아 서버 교환 사례, 엘리멘타 공식 발표 없음).
- 2026-12-28 실버 공식 소식에서 새 공식 코드·만료 공지는 확인되지 않았습니다 → **official 승격 0건 · 허위 쿠폰 추가 0건**.

## 5. 후속 정리 제안 (site/** 소유자용 — 이번 작업에서는 미적용)

SSOT 가 `site/static/js/nexa-shared-data.js` 라 189-A 에서는 수정하지 않았습니다. 반영 시 정확히 아래만 옮기면 됩니다.

| 시점 (KST) | 대상 | 조치 | 근거 |
|---|---|---|---|
| **2026-12-30 00:00 이후** | `genshin PJ2KEBRAYSRM` | `ACTIVE` → `EXPIRED` 로 이동(`s: "dead"`, 만료일 `2026-12-29` 유지) | `ends 2026-12-29` · R3 error 예방 |
| **2027-01-01 00:00 이후** | `pokemon 10M1NTRNR` | `ACTIVE` → `EXPIRED` 로 이동(`s: "dead"`, `ends 2026-12-31`) | `ends 2026-12-31` · 미검증 상태 유지 |
| 2027-01-17 00:00 이후 | `genshin TSARITSASCALLTOARMS` | `ACTIVE` → `EXPIRED` (`ends 2027-01-16T00:59`) | 공식 원문 만료 |
| 2027-02-13 00:00 이후 | `genshin YSUQJBOHAYII` | `ACTIVE` → `EXPIRED` (`ends 2027-02-12`, 미검증) | D-46 |
| 다음 쿠폰 갱신 시 | `VERIFIED_AT` | `2026-12-21 16:00 KST` → 실제 재확인 시각으로 갱신 (현재 7일 경과) | `STALE_DAYS=7` 관례 |

검증: `python3 scripts/coupon_audit.py --as-of "<반영 시각>" --strict` → **error 0** 확인 후 반영.

## 6. 산출물

- `data/codes/coupon-status-2026-12-28.json` — 기계 판독용 스냅샷(as_of · sha256 · D-day 4건 · expiring_d3/d7 · verifying_split 6 · unverified 18 · expired_codes 37 · cleanup_plan)
- `data/codes/README.md` — SSOT 아님 안내
- 본 문서(`docs/189a-coupon-dday-cleanup.md`, 190a 동일 사본)
