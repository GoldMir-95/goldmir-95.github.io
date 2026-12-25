# 111-A — 명조·메이플스토리·TFT 기준일 동기화 및 쿠폰 만료·미검증 자동 점검 규칙

> 확인 시각: **2026-12-24 22:26 KST** (공식 1차 출처 열람 22:26~22:45 KST)
> 기준 `source`: `4a7389f62a09511ebd1393aa850c6cc98f063689` (PR #184 병합본) → 작업 브랜치 `feat/111a-sync-dates-and-coupon-audit-rules`
> 범위: `data/`(앱 메타 1개) · `site/extra/{wuwa,calendar,feed}/index.html` 최소 기준일 수정 · 신규 `scripts/coupon_audit.py` · 신규 `tests/111a/…` · 이 문서. **CSS·레이아웃·쿠폰 SSOT(`nexa-shared-data.js`)·워크플로 무수정, 병합·운영 배포 없음, 111-B(뮤즈) 범위 무수정.**

## 1. 명조 · 메이플스토리 · TFT 최신 기준일 확인 (2026-12-24 22:26 KST)

| 게임 | 공식 최신 버전 · 패치일 | 12-24 밤 공식 소식 · 이벤트 기준일 | 기존 데이터의 기준일 | 판정 | 이 PR 수정 |
|---|---|---|---|---|---|
| **명조** (Wuthering Waves) | **4.0 「저물어 가는 고향, 아물지 않은 상처」** — 12-22 05:00~12:00 KST 점검 후 12:00 개막 (공식 KR 4.0 업데이트 내용 `detail/6066`, EN 패치 노트 `detail/6037`, 12-21 게시) | 공식 EN 뉴스 최신 **12-23** 「Post-Lament Anthropocene: Enemies—Polemos」(KR 뉴스 목록 최신 12-21 4.0 안내). **인게임 공지 「알려진 문제 및 업데이트 내용」 12-24 17:00 UTC+8 = 18:00 KST**: 스트라이더 메카슈트 스턴트 동력 용량 소모 오류 수정 + **별의 소리 ×80 보상**(연각 Lv.2 이상·우편 해금, 4.1 점검 전까지) · 공명 해방 애니메이션·안나 모델·PC 크래시 등 추가 수정. 직전 **12-23 19:50 UTC+8**(20:50 KST) 수정도 확인. 공식 KR X: Discord 출석 12-23~2027-01-05 · 안나 퀴즈 12-23~12-29 · 솔라리스 복귀 ~2027-02-02 00:59 · 오프라인 「띵조 아지트 in 강남」 12-24~2027-01-10. 4.0 전반 픽업 ~2027-01-14 10:59 · 후반 2027-01-14 11:00~2027-02-01 12:59 | 허브: `4.0 공식 업데이트 내용 2026-12-23 대조`, 주요 일정 `2026-12-23 공식 공지 대조`. 앱 메타 `wuwa.updated = 2026-12-20`(4.0 패치 12-22보다 과거). 캘린더 w-maint/w-open 확인 12-21 16:00. 코드 확인 12-21 | **변동 있음** — 12-24 18:00 KST 인게임 핫픽스·보상 공지가 099-A 12:00 KST 스냅샷(추가 핫픽스 없음) 이후 새로 발생. 앱 메타 기준일이 패치일보다 과거인 불일치 | `site/extra/wuwa/index.html` — 기준일 **2026-12-24 대조(12-24 18:00 KST 인게임 핫픽스 포함)**, 주요 일정 머리 `2026-12-24 공식·인게임 공지 대조`, **핫픽스 행 추가** · `data/apps.json` `wuwa.updated → 2026-12-24` · 기존 테스트 문구 2건(095a·m1f) 동기화 |
| **메이플스토리** | **1.2.422(4)** — 12-22 21:51 KST 마이너버전(4) 적용 (공식 공지 `150701`). 1.2.422 본 패치 12-17 → 12-18 마이너(2) → 12-22 14:48 마이너(3) → 12-22 21:51 마이너(4). 수치 기반 `dataBasis 1.2.421` | 공식 공지 목록(12-24 22:26 조회) 최신 **[점검완료] 12/23 메이플 옥션 서버점검(16:00~16:10)** `150706` — 게임 패치 아님. **12-24 10:00 공식 이벤트 공지 「스페셜 썬데이 메이플 — 주문의 흔적 50% 할인」**(적용 12-27 00:00~23:59, 로컬 보도·공식 공지 원문 링크 집계 기준). 이후 추가 패치·핫픽스 없음 | 허브 `patch.checked = 2026-12-23`, 각주 `(넥슨 패치 공지, 2026-12-23 확인)`. 앱 메타 **`maplestory.updated = 2026-12-21`** — 패치일 12-22·허브 확인일 12-23보다 과거 | **버전 변동 없음 · 기준일 불일치 있음** — 허브 기준일(12-23)과 앱 메타 기준일(12-21)이 어긋남 | `data/apps.json` `maplestory.updated → 2026-12-23`(허브 확인일과 동기화, 오늘 날짜로 임의 상향하지 않음). 허브 패치 데이터·문구는 변동 없어 유지 |
| **TFT** (전략적 팀 전투) | **19.2** — PT 12-15(12-16 04:00 KST 공식 노트 게시) / 한국 서버 12-16 적용. **19.2b 미드패치 12-18**(애니·잭스 너프, 공식 19.2 노트 내 미드패치 절). 다음 패치 **19.3은 2027-01-06(PT)** — 라이엇 19.2 노트가 "won't be patching again until January 6th"로 명시. 라이엇 공식 패치 일정표의 2026년 마지막 항목은 19.2 | 12-24 밤 기준 새 패치·공지 없음. 공식 패치 일정표에 2027년 날짜 미등재, 다음 패치 날짜는 19.2 노트가 유일 근거 | 허브 `currentVersion 19.2 · since 2026-12-15 · checked 2026-12-20`(덱 집계 기준일 12-20). 앱 메타 `tft.updated = 2026-12-20` — 허브와 일치. 캘린더 **t-patch 확인 2026-12-17 09:20**(12-24 22:26 기준 7일 13시간 경과 → 확인 필요 대상), t-next 확인 12-21 16:00. **`/feed/` 바로가기의 TFT 허브 배지 `19.1`** | **버전 변동 없음** — 허브·앱 메타 기준일(12-20)은 정직한 덱 집계일이라 유지. 캘린더 t-patch 기준일 경과·피드 배지 버전 불일치만 수정 | `site/extra/calendar/index.html` — t-patch checked `2026-12-24 22:26 KST`(+노트에 19.2b·19.3 2027-01-06 PT 명시), t-next checked `2026-12-24 22:26 KST` · `site/extra/feed/index.html` 바로가기 배지 `19.1 → 19.2`. 허브 tft-data·앱 메타는 수정 0 |

### 1.1 확인한 공식 1차 출처 (2026-12-24 22:26~22:45 KST 열람)

- **명조**
  - 공식 KR 4.0 업데이트 내용 안내(26.12.21): <https://wutheringwaves.kurogames.com/kr/main/news/detail/6066>
  - 공식 EN 4.0 패치 노트(26.12.21): <https://wutheringwaves.kurogames.com/en/main/news/detail/6037> · 공식 뉴스 목록(최신 26.12.23): <https://wutheringwaves.kurogames.com/en/main/news>
  - 인게임 공지 「알려진 문제 및 업데이트 내용」 2026/12/24 17:00(UTC+8)·12/23 19:50(UTC+8) 절 — 게임 내 공지 원문을 일본 위키가 인용(Last-modified 2026-12-24 20:54 KST): <https://wikiwiki.jp/w-w/%E6%9B%B4%E6%96%B0%E6%83%85%E5%A0%B1>
  - 공식 KR X 게시(12-23 Discord 출석·안나 퀴즈·솔라리스 복귀 / 12-24 띵조 아지트 개막): 집계 <https://www.teapaw.org/WW_KR_Official>
  - 공식 KR 뉴스 목록(최신 26.12.21 4.0 안내): <https://wutheringwaves.kurogames.com/kr/main/news>
  - 한계: 12-24 17:00(UTC+8) 인게임 공지 원문은 공식 웹 뉴스 목록(12-21/12-23)에 아직 게시되지 않아 게임 내 공지 인용으로 확인했습니다. 공식 웹 1차 출처가 게시되면 문구를 그대로 대조할 수 있습니다.
- **메이플스토리**
  - 공식 공지 목록(최신 12-23 옥션 점검): <https://maplestory.nexon.com/News/Notice/All?page=1>
  - 12-22 마이너버전(4) 패치 완료: <https://maplestory.nexon.com/News/Notice/All/150701> · 12-23 옥션 점검: <https://maplestory.nexon.com/News/Notice/All/150706>
  - 12-24 10:00 이벤트 공지 「스페셜 썬데이 주문의 흔적 50% 할인」(적용 12-27 00:00~23:59): <https://doenda.com/news/ms-e1453/> · 주간 일정 집계(12-24 22:10 갱신): <https://maplescanner.com/week>
- **TFT**
  - 라이엇 공식 19.2 패치 노트(12-15 19:00 UTC 게시 · 12-18 미드패치 절 · 다음 패치 2027-01-06): <https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/>
  - 라이엇 공식 TFT 패치 일정표(2026년 목록 마지막이 19.2, 2027년 미등재): <https://support-teamfighttactics.riotgames.com/hc/de/articles/37127675562387-Patchzeitplan-Teamfight-Tactics>

### 1.2 이번 PR에서 수정하지 않은 것 (근거)

- **명조 티어·도감 `3.8 기준` · 리딤 코드 `2026-12-21 확인` · 캘린더 w-maint/w-open(확인 12-21 16:00)**: 4.0 패치·개막 사실과 일치하며 변동 없음.
- **메이플 허브 `1.2.422(4)·since 2026-12-22·dataBasis 1.2.421·checked 2026-12-23`**: 12-24에도 유효(추가 패치 없음). 문서 `docs/099a-next-seo-data.md`·`102a`·`105b`의 `hub_checked 2026-12-23` 스냅샷과 099-A 회귀 테스트를 깨지 않도록 허브 확인일은 유지했습니다.
- **TFT 허브 `19.2 · since 2026-12-15 · checked 2026-12-20`**: `checked`는 덱 집계 기준일(분석 보드 3,449,663개, 12-20 확인)이라 12-24로 바꾸면 거짓 표기가 됩니다. 덱 집계일은 유지.
- **`/feed/` 개별 아이템**(t-patch·maple-1422·w-maint, checked 12-17 09:20)과 페이지 전체 점검 시각 2026-12-17 09:20: 이번 111-A 범위(명조·메이플·TFT 기준일 + 쿠폰 규칙) 밖이고 피드 전체 재점검(다른 게임 포함)이 필요해 손대지 않았습니다. 바로가기 배지 `TFT 19.2`만 버전 불일치라 1자 수정했습니다. 같은 줄의 `원신 허브 7.2`·`스타레일 허브 4.7`도 각 허브(7.3·4.8)와 어긋나 있으나 110-A 게임이라 보고만 남깁니다.
- **`docs/099a-next-seo-data.md`의 `hotfix.wuwa.later_hotfix_found = false`**: 12-24 12:00 KST 시점 스냅샷으로 사실이었고, 18:00 KST 인게임 핫픽스는 이 111-A 문서에서 새로 기록했습니다(과거 스냅샷 문서는 수정하지 않음).

## 2. 만료/미검증 쿠폰 자동 점검 규칙

### 2.1 구조

- **SSOT**: `site/static/js/nexa-shared-data.js` 단일 파일(ACTIVE 38 · EXPIRED 37 · `VERIFIED_AT = 2026-12-21 16:00 KST`). 판정 규칙은 `scripts/coupon_pages.py`(화면 `/codes/`과 같은 `expiryInfo`/`classifyCodeStatus` 파이썬 이식본)를 그대로 재사용합니다.
- **검증 유틸**: `scripts/coupon_audit.py` (신규, 표준 라이브러리만 사용)
  - `python3 scripts/coupon_audit.py [--as-of "YYYY-MM-DD HH:MM"] [--json|--md] [--strict] [--no-calendar] [--data PATH]`
  - 기본은 **리포트 전용(exit 0)**. `check_build.py`·CI는 이 스크립트를 호출하지 않으며, 날짜가 흘러 D-7/D-3 목록이 바뀌어도 실패하지 않습니다.
  - `--strict`는 **구조 오류(error)** 가 있을 때만 exit 2 — 중복 코드·출처 URL 누락·만료 코드가 활성 목록에 남음·EXPIRED 인데 `s != dead`. 날짜 의존 경고(D-7/D-3·판정 갈림·미검증·캘린더 임박)는 strict에서도 실패로 바꾸지 않습니다.
  - 기준 시각은 `--as-of`로 고정할 수 있고, 테스트는 전부 합성 fixture + 고정 시각(2026-12-24 22:26 KST)으로 결정론적으로 돕니다.
- **회귀 테스트**: `tests/111a/test_111a_coupon_audit_rules.py` — 규칙 단위(합성 fixture)·경계값(D-7/D-3/D-0/전날·정확 시각)·CLI exit 정책·실제 SSOT 스냅샷·문서 JSON 스냅샷 일치를 검사합니다.

### 2.2 규칙표

| 규칙 | 이름 | 판정 | 수준 | 내용 |
|---|---|---|---|---|
| R1 | `duplicate_code` | 같은 게임+코드가 ACTIVE/EXPIRED 어디든 2회 이상 | error | 목록 내부·목록 간 중복 모두 |
| R2 | `missing_source_url` | `src` 없음 또는 `http(s)://` 아님 | error | 활성·만료 목록 전부 |
| R3 | `expired_still_active` | ACTIVE 항목이 만료일 경과(`expireAt`/`expireDate`/`ends`) 또는 `s=dead` | error | 만료 강등 누락 |
| R4 | `expired_bucket_not_dead` | EXPIRED 항목인데 `s != dead` | error | 만료 목록 계약 위반 |
| R5 | `expiring_d3` | 활성 코드 만료 **D-3 이내**(오늘 포함, 시각 경과 전) | warn | 긴급 — 오늘 챙길 코드 |
| R6 | `expiring_d7` | 활성 코드 만료 **D-4~D-7** | warn | 임박 — 이번 주 만료 |
| R7 | `verifying_split` | `verify: true` (판정 갈림 · 만료 확인 중) | warn | 출처마다 사용 가능/만료가 갈리는 코드 |
| R8 | `unverified` | `s=reported` 이고 `report:"success"`·`verify` 없음 | warn | 미검증(제보만) |
| R9 | `official_without_basis` | `s=official` 인데 공식 도메인 출처 또는 메모의 "공식" 근거가 없음 | warn | 공식 승격 근거 확인 |
| C1 | `calendar_expiring_d3/d7` | 캘린더의 코드 만료(`t=code` → start) 또는 이벤트 종료(`end`)가 D-7/D-3 이내 | warn | Discord Quest 같은 이벤트 마감 포함 |
| C2 | `calendar_upcoming_d7` | 캘린더의 예정 일정(점검·패치·출시·픽업·대회·이벤트 시작) D-7 이내 | info | 같은 주 일정 |

## 3. 현재 SSOT 점검 리포트 — `as_of 2026-12-24 22:26 KST`

`site/static/js/nexa-shared-data.js` (데이터 점검 시각 2026-12-21 16:00 KST · 활성 38 / 만료 기록 37)

- 활성 38 = **공식 확인 15 · 사용 성공 제보 1(`JPOOH`) · 미검증(제보만) 16 · 만료 확인 중(판정 갈림) 6**, 만료 0(활성 목록에 남은 경과 코드 없음)
- 구조 오류 **error 0** — 중복 코드 0 · 출처 URL 누락 0 · 만료 코드 활성 잔존 0 · EXPIRED 비정상 0
- 경고 **warn 28** (D-7 코드 2 · 캘린더 임박 4 · 판정 갈림 6 · 미검증 16) · info 1 (캘린더 예정 1)

### 3.1 만료 임박 (D-7 / D-3)

| 구분 | 게임 | 코드/일정 | 만료 | D-day | 상태 · 근거 |
|---|---|---|---|---|---|
| 코드 D-7 | 원신 | **`PJ2KEBRAYSRM`** | 2026-12-29 (일부 추적기 12-30 표기, 시각 미공지) | **D-5** | 공식 확인 · 원석 60 · 12-23 추적기·위키 활성. 캘린더 `g-code2`는 12-30으로 하루 늦게 잡혀 있음(기존 값, 이번 PR 무수정) |
| 코드 D-7 | 포켓몬 챔피언스 | **`10M1NTRNR`** | 2026-12-31 (일부 12-30 표기) | **D-7** | 미검증(제보만) · 퀵 쿠폰 100장 · Serebii 등 |
| 캘린더 C1 | 원신 | **7.3 Discord Quest** (`g-quest`) | 2026-12-31 00:59 KST (= 공식 12-30 23:59 UTC+8) | **D-7** | PC 15분 플레이 → Discord에서 개인별 코드(공용 코드 아님) · 90만 명 선착순 · 확인 12-21 16:00 |
| 캘린더 C1 | 포켓몬 챔피언스 | **`10M1NTRNR` 만료** (`k-code`) | 2026-12-31 | **D-7** | 캘린더 코드 만료 일정 |
| 캘린더 C1 | 원신 | `PJ2KEBRAYSRM` 만료 (`g-code2`) | 2026-12-30 | **D-6** | 캘린더 일정(SSOT 12-29와 1일 차 — 노트에 "추적기마다 12-29~30" 명시) |
| 캘린더 C1 | 포켓몬 챔피언스 | 글로벌 챌린지 개최 (`k-gc`) | 2026-12-28 10:59 KST (12-25 11:00 시작) | **D-4** | 대회 종료 |
| **D-3 이내** | — | **없음** | — | — | 활성 코드·캘린더 모두 D-3 이내 항목 0 |

> 다음 재점검 후보: `PJ2KEBRAYSRM` 12-29(추적기 일부 12-30), `10M1NTRNR` 12-31, Discord Quest 12-31 00:59 KST. 날짜가 지나면 R3(만료 잔존)가 잡으므로 수동 강등 누락을 바로 알 수 있습니다.

### 3.2 판정 갈림 — 만료 확인 중 (`verify: true`, 6종)

| 게임 | 코드 | 상태 요약 | 출처 |
|---|---|---|---|
| 실버 팰리스 | `SILVERPALACESPB` | 일부 서버 교환 불가 제보 vs 12-20 추적기 다수 활성 표기 · 공식 발표 없음 | gamecodestoday.com/silver-palace-codes |
| 원신 | `CDOF4X83H7X2` | 11-04 발견 · 12-16 추적기 목록 제외 · 12-23 GachaFeed 만료 분류 vs 한국 일부 추적기 활성 | gachafeed.moe/ko/genshin/codes/ |
| 명조 | `DVME2MOHOQJT` | 추적기 1곳만 활성(12-16) · 다른 추적기는 만료 분류 · 공식 게시 없음 | levelrig.com/guides/wuthering-waves-codes |
| 스타레일 | `5S6ZHRWTDNJB` | 12-18 확인 추적기 2곳 활성 vs 다른 목록 만료 | gachafeed.moe/ko/hsr/codes/ |
| 스타레일 | `4TKSX77Y58QK` | 12-18 추적기 2곳 활성 vs 다른 목록 만료·누락 | gachafeed.moe/ko/hsr/codes/ |
| 스타레일 | `CTK5DRQVT48F` | 12-20 목록 1곳에만 활성 · 출처에 보상 표기 없음 | gachafeed.moe/ko/hsr/codes/ |

### 3.3 미검증(제보만) — 16종

- **실버 팰리스 (4)**: `SP1214` · `SP777` · `SP888` · `SILVERGIFT`
- **원신 (11)**: `ULBBS93Q1I7R` · `QYJWFB784MFL` · `YSUQJBOHAYII`(만료 2027-02-12 표기, D-50) · `QYJW92K1DS3X` · `QYJW21ZVV5Z8` · `QYJWQVRI39BE` · `KHTQ9H12ZRJO` · `GS73XANLRT` · `GS73XANALH` · `QIZSPTZEZGVG` · `IVYY6F3FI6ZM`
- **포켓몬 챔피언스 (1)**: `10M1NTRNR` (D-7, 위 3.1과 동일 — 미검증이면서 만료 임박)
- 참고: 사용 성공 제보 1종 `JPOOH`(실버 팰리스)는 미검증 목록에서 제외됩니다.

### 3.4 이번 점검에서 나온 기타 관찰

- 캘린더 `g-code2`(원신 `PJ2KEBRAYSRM` 만료)는 12-30, SSOT `expireDate`는 12-29로 하루 차이가 있습니다. 기존부터 노트에 "추적기마다 12-29~30"으로 명시된 값이라 111-A에서는 수정하지 않았습니다(원신 범위).
- `10M1NTRNR`은 미검증(제보만)과 D-7 임박에 동시에 잡힙니다 — 화면에서 "공식 확인"으로 승격되지 않았는지 R9·상태 집계로 계속 확인합니다.

## 4. 변경 파일과 검증

| 파일 | 변경 |
|---|---|
| `data/apps.json` | `updated_at 2026-12-24` · `wuwa.updated 2026-12-24` · `maplestory.updated 2026-12-23` (tft 2026-12-20 유지) |
| `site/extra/wuwa/index.html` | 기준일 2026-12-24 대조 + 12-24 18:00 KST 인게임 핫픽스 문구, 주요 일정 머리·핫픽스 행, 푸터 기준일 |
| `site/extra/calendar/index.html` | TFT `t-patch` checked 2026-12-24 22:26 KST(+19.2b·19.3 2027-01-06 PT 노트), `t-next` checked 2026-12-24 22:26 KST |
| `site/extra/feed/index.html` | 바로가기 TFT 허브 배지 `19.1 → 19.2` |
| `tests/run_js_tests.py` | 045-C apps.json updated 기대값 `wuwa 2026-12-24` · `maplestory 2026-12-23` |
| `tests/095a/test_095a_regression.py` · `tests/m1f-wuwa/test_wuwa_m1f.py` | 명조 기준일 문구 2026-12-24 동기화 |
| `scripts/coupon_audit.py` | 신규 — R1~R9·C1~C2 점검 유틸 (--as-of·--json·--md·--strict) |
| `tests/111a/test_111a_coupon_audit_rules.py` | 신규 — 규칙 단위·경계값·실제 SSOT·문서 스냅샷 회귀 |
| `docs/111a-dates-and-coupon-rules.md` | 신규 — 이 문서 |

검증 결과는 PR 본문과 Issue #32 완료 보고에 같은 값으로 적습니다 (`build --clean`, `check_build`, `run_js_tests`, `verify_images`, `tests/111a·094a·096a-consistency·103a`, CI).

## 5. 기계 판독용 점검 스냅샷

`python3 scripts/coupon_audit.py --as-of "2026-12-24 22:26" --json` 출력 그대로입니다. `tests/111a` 가 이 블록과 현재 SSOT 실행 결과의 완전 일치를 검사합니다(SSOT 가 바뀌면 이 블록을 재생성).

> 119-A(2026-12-25) 재점검에서 SSOT 에 신규 미검증 2건(원신 `IVYY41SS212I`·스타레일 `5A5VAMGNBAV3`)이 추가돼 활성 40건이 되었고, 이 JSON 블록만 현재 SSOT 기준으로 재생성했습니다. 본문 3장의 수치(활성 38·미검증 16)는 111-A 당시 기록입니다.

<!-- 111A-AUDIT -->
```json
{
  "as_of": "2026-12-24 22:26 KST",
  "as_of_date": "2026-12-24",
  "dataset": {
    "file": "site/static/js/nexa-shared-data.js",
    "verified_date": "2026-12-21",
    "verified_at": "2026-12-21 16:00 KST",
    "active_total": 40,
    "expired_total": 37,
    "active_by_state": {
      "official_active": 15,
      "user_reported_success": 1,
      "unverified": 18,
      "verifying_expiry": 6,
      "expired": 0
    }
  },
  "summary": {
    "errors": 0,
    "warnings": 30,
    "info": 1
  },
  "lists": {
    "expiring_d3": [],
    "expiring_d7": [
      {
        "g": "genshin",
        "code": "PJ2KEBRAYSRM",
        "s": "official",
        "verify": false,
        "date": "2026-12-29",
        "dday": 5,
        "label": "2026-12-29 만료 예정 · 시각 미공지",
        "reward": "원석 60 · 모험가의 경험 5"
      },
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "s": "reported",
        "verify": false,
        "date": "2026-12-31",
        "dday": 7,
        "label": "2026-12-31 만료 예정 · 시각 미공지",
        "reward": "퀵 쿠폰 100장"
      }
    ],
    "expired_overdue": [],
    "verifying_split": [
      {
        "g": "silver",
        "code": "SILVERPALACESPB",
        "s": "reported",
        "reward": "〈만물 연구〉 확장편 3 · 재연의 도금 책갈피 3 · 온스 20,000",
        "note": "일부 서버에서 교환되지 않는다는 제보와 12-20 확인 추적기 다수의 사용 가능 표기가 갈림 · 엘리멘타 공식 발표 없음 · 12-21 확인(판정 갈림 유지) · 12-25 확인: GamesRadar+(12-23 갱신)·Game8(12-21)·GachaFeed는 만료 분류, gametory(12-25)·silverpalace.life(12-22)는 활성 표기 → 판정 갈림 유지",
        "src": "https://gamecodestoday.com/silver-palace-codes"
      },
      {
        "g": "genshin",
        "code": "CDOF4X83H7X2",
        "s": "reported",
        "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 광물 5 · 회복 음식 2종",
        "note": "11-04 발견(추적기) · 12-16 추적기 목록에서 제외 · 12-23 GachaFeed 만료 분류(목록에서 사라짐) · 공식 만료 공지 없음 · 일부 한국 추적기는 활성 표기 · 12-23 확인(판정 갈림 유지)",
        "src": "https://gachafeed.moe/ko/genshin/codes/"
      },
      {
        "g": "wuwa",
        "code": "DVME2MOHOQJT",
        "s": "reported",
        "reward": "별의 소리 20 · 클램 코인 20,000",
        "note": "추적기 1곳만 활성 표기(12-16 확인), 다른 추적기는 만료로 분류해 판정 갈림 · 공식 게시 없음 · 12-21 확인(판정 갈림 유지)",
        "src": "https://levelrig.com/guides/wuthering-waves-codes"
      },
      {
        "g": "starrail",
        "code": "5S6ZHRWTDNJB",
        "s": "reported",
        "reward": "성옥 60",
        "note": "사이트마다 사용 가능·만료 판정이 갈림 · 9월부터 목록에 남아 있음 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료 · 12-21 확인(판정 갈림 유지)",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "starrail",
        "code": "4TKSX77Y58QK",
        "s": "reported",
        "reward": "성옥 30 · 여행 가이드 3 · 응축한 에테르 5 · 유실된 황금 파편 4 · 신용 포인트 20,000",
        "note": "판정 갈림 · 재료 비중이 큰 코드 · 12-18 확인 추적기 2곳은 활성, 다른 목록은 만료·누락 · 12-21 확인(판정 갈림 유지)",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "starrail",
        "code": "CTK5DRQVT48F",
        "s": "reported",
        "reward": "보상 표기 없음",
        "note": "판정 갈림 · 출처에 보상이 적히지 않음 · 12-20 확인 목록 1곳에만 활성 표기 · 12-21 확인(판정 갈림 유지)",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      }
    ],
    "unverified": [
      {
        "g": "silver",
        "code": "SP1214",
        "expireDate": "",
        "dday": null,
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "note": "매체 보도만 된 코드 · 공식 발표·직접 사용 확인 없음 · 서버에 따라 막힐 수 있음 · 12-21 확인(",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SP777",
        "expireDate": "",
        "dday": null,
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SP888",
        "expireDate": "",
        "dday": null,
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "silver",
        "code": "SILVERGIFT",
        "expireDate": "",
        "dday": null,
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2",
        "note": "매체 보도만 된 코드 · 공식 발표 없음 · 12-21 확인(추적기 목록 대조)",
        "src": "https://gametrends.co.kr/silver-palace-codes/"
      },
      {
        "g": "genshin",
        "code": "ULBBS93Q1I7R",
        "expireDate": "",
        "dday": null,
        "reward": "모라 10,000 · 모험가의 경험 10 · 정제용 마법 광물 5 · 회복 음식 2종",
        "note": "12-16 공식 게시 직후 추적기·팬 계정에서 확인된 코드 · 공식 목록에는 아직 없음 · 만료일 미표기 ·",
        "src": "https://www.hoyolab.com/article/47822476"
      },
      {
        "g": "genshin",
        "code": "QYJWFB784MFL",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "11-08~14 추적기·커뮤니티 등재 · 공식 계정 게시 확인 안 됨(위키는 X 게시를 인용) · 만료일 미",
        "src": "https://raoncommu.com/board/genshin-impact/985"
      },
      {
        "g": "genshin",
        "code": "YSUQJBOHAYII",
        "expireDate": "2027-02-12",
        "dday": 50,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "한 추적기만 2027-02-12 만료로 표기 · 다른 곳은 미표기",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJW92K1DS3X",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "QYJW 묶음 제보 코드 · 한 곳에서만 확인",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJW21ZVV5Z8",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "QYJW 묶음 제보 코드 · 만료일 미표기",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "QYJWQVRI39BE",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "QYJW 묶음 제보 코드 · 만료일 미표기",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "KHTQ9H12ZRJO",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "제보만 · 원석 60 계열",
        "src": "https://www.digwow.net/"
      },
      {
        "g": "genshin",
        "code": "GS73XANLRT",
        "expireDate": "",
        "dday": null,
        "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5",
        "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 일부 추적기는 12-24 ",
        "src": "https://timesaver.gg/blog/genshin-impact-codes-october-2026"
      },
      {
        "g": "genshin",
        "code": "GS73XANALH",
        "expireDate": "",
        "dday": null,
        "reward": "모라 30,000 · 영웅의 경험 3 · 정제용 마법 광물 5",
        "note": "12-09 발견 · GS73X 묶음은 계정당 1개만 적용 · 공식 게시 미확인 · 만료일 미표기 · 12-2",
        "src": "https://codes.andxo.com/genshin-impact/codes"
      },
      {
        "g": "genshin",
        "code": "QIZSPTZEZGVG",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"
      },
      {
        "g": "genshin",
        "code": "IVYY6F3FI6ZM",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "12-19 단일 피드에서 처음 확인 · 공식 게시·사용 성공 확인 없음 · 만료일 미표기 · 12-21 확인",
        "src": "https://gamertagmythras.com/blog/genshin-impact/genshin-impact-codes"
      },
      {
        "g": "genshin",
        "code": "IVYY41SS212I",
        "expireDate": "",
        "dday": null,
        "reward": "원석 60 · 모험가의 경험 5",
        "note": "12-24~25 추적기(GachaFeed 12-25 05:06 UTC·Fyba·Oculi·GameSkim)·",
        "src": "https://gachafeed.moe/ko/genshin/codes/"
      },
      {
        "g": "starrail",
        "code": "5A5VAMGNBAV3",
        "expireDate": "",
        "dday": null,
        "reward": "성옥 50 · 신용 포인트 10,000",
        "note": "12-24 공식 게시 직후 추적기·팬 X에서 확인(GachaFeed·GNET·Fyba·GachaHaven·H",
        "src": "https://gachafeed.moe/ko/hsr/codes/"
      },
      {
        "g": "pokemon",
        "code": "10M1NTRNR",
        "expireDate": "2026-12-31",
        "dday": 7,
        "reward": "퀵 쿠폰 100장",
        "note": "Serebii(THE POKÉMON COMPANY 공용 시리얼 코드·인도 Blinkit 제휴·2026-09-",
        "src": "https://www.serebii.net/pokemonchampions/serialcode.shtml"
      }
    ],
    "user_reported_success": [
      {
        "g": "silver",
        "code": "JPOOH",
        "reward": "온스 20,000 · 〈만물 연구〉 확장편 2 · 재연의 도금 책갈피 2"
      }
    ],
    "duplicates": [],
    "missing_src": [],
    "calendar_expiring_d3": [],
    "calendar_expiring_d7": [
      {
        "id": "g-code2",
        "g": "genshin",
        "t": "code",
        "short": "PJ2KEBRAYSRM 만료",
        "title": "원신 PJ2KEBRAYSRM 코드 만료",
        "expires": "2026-12-30",
        "dday": 6,
        "checked": "2026-12-21 16:00 KST",
        "src": "https://www.digwow.net/"
      },
      {
        "id": "k-gc",
        "g": "pokemon",
        "t": "cup",
        "short": "글로벌 챌린지 개최",
        "title": "포켓몬 챔피언스 Global Challenge 2027 III 개최",
        "expires": "2026-12-28T10:59",
        "dday": 4,
        "checked": "2026-12-21 16:00 KST",
        "src": "https://pokachamp.xyz/news/887"
      },
      {
        "id": "k-code",
        "g": "pokemon",
        "t": "code",
        "short": "10M1NTRNR 만료",
        "title": "포켓몬 챔피언스 10M1NTRNR 시리얼 코드 만료",
        "expires": "2026-12-31",
        "dday": 7,
        "checked": "2026-12-21 16:00 KST",
        "src": "https://pokebase.app/pokemon-champions/mystery-codes"
      },
      {
        "id": "g-quest",
        "g": "genshin",
        "t": "event",
        "short": "7.3 Discord Quest",
        "title": "원신 7.3 Discord Quest — PC에서 15분 플레이하고 원석 받기",
        "expires": "2026-12-31T00:59",
        "dday": 7,
        "checked": "2026-12-21 16:00 KST",
        "src": "https://genshin.hoyoverse.com/ko/news/detail/168399"
      }
    ],
    "calendar_upcoming_d7": [
      {
        "id": "k-gc",
        "g": "pokemon",
        "t": "cup",
        "short": "글로벌 챌린지 개최",
        "title": "포켓몬 챔피언스 Global Challenge 2027 III 개최",
        "start": "2026-12-25T11:00",
        "dday": 1,
        "checked": "2026-12-21 16:00 KST"
      }
    ]
  },
  "findings": [
    {
      "rule": "C1",
      "level": "warn",
      "message": "캘린더 g-code2 — D-6 종료/만료 · PJ2KEBRAYSRM 만료 (확인 2026-12-21 16:00 KST)",
      "g": "genshin",
      "id": "g-code2",
      "dday": 6
    },
    {
      "rule": "C1",
      "level": "warn",
      "message": "캘린더 g-quest — D-7 종료/만료 · 7.3 Discord Quest (확인 2026-12-21 16:00 KST)",
      "g": "genshin",
      "id": "g-quest",
      "dday": 7
    },
    {
      "rule": "C1",
      "level": "warn",
      "message": "캘린더 k-code — D-7 종료/만료 · 10M1NTRNR 만료 (확인 2026-12-21 16:00 KST)",
      "g": "pokemon",
      "id": "k-code",
      "dday": 7
    },
    {
      "rule": "C1",
      "level": "warn",
      "message": "캘린더 k-gc — D-4 종료/만료 · 글로벌 챌린지 개최 (확인 2026-12-21 16:00 KST)",
      "g": "pokemon",
      "id": "k-gc",
      "dday": 4
    },
    {
      "rule": "R6",
      "level": "warn",
      "message": "genshin:PJ2KEBRAYSRM — D-5 만료 임박 · 2026-12-29",
      "g": "genshin",
      "code": "PJ2KEBRAYSRM",
      "bucket": "active",
      "dday": 5
    },
    {
      "rule": "R6",
      "level": "warn",
      "message": "pokemon:10M1NTRNR — D-7 만료 임박 · 2026-12-31",
      "g": "pokemon",
      "code": "10M1NTRNR",
      "bucket": "active",
      "dday": 7
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "genshin:CDOF4X83H7X2 — 판정 갈림(만료 확인 중)",
      "g": "genshin",
      "code": "CDOF4X83H7X2",
      "bucket": "active"
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "silver:SILVERPALACESPB — 판정 갈림(만료 확인 중)",
      "g": "silver",
      "code": "SILVERPALACESPB",
      "bucket": "active"
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "starrail:4TKSX77Y58QK — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "4TKSX77Y58QK",
      "bucket": "active"
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "starrail:5S6ZHRWTDNJB — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "5S6ZHRWTDNJB",
      "bucket": "active"
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "starrail:CTK5DRQVT48F — 판정 갈림(만료 확인 중)",
      "g": "starrail",
      "code": "CTK5DRQVT48F",
      "bucket": "active"
    },
    {
      "rule": "R7",
      "level": "warn",
      "message": "wuwa:DVME2MOHOQJT — 판정 갈림(만료 확인 중)",
      "g": "wuwa",
      "code": "DVME2MOHOQJT",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:GS73XANALH — 미검증(제보만)",
      "g": "genshin",
      "code": "GS73XANALH",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:GS73XANLRT — 미검증(제보만)",
      "g": "genshin",
      "code": "GS73XANLRT",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:IVYY41SS212I — 미검증(제보만)",
      "g": "genshin",
      "code": "IVYY41SS212I",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:IVYY6F3FI6ZM — 미검증(제보만)",
      "g": "genshin",
      "code": "IVYY6F3FI6ZM",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:KHTQ9H12ZRJO — 미검증(제보만)",
      "g": "genshin",
      "code": "KHTQ9H12ZRJO",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:QIZSPTZEZGVG — 미검증(제보만)",
      "g": "genshin",
      "code": "QIZSPTZEZGVG",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:QYJW21ZVV5Z8 — 미검증(제보만)",
      "g": "genshin",
      "code": "QYJW21ZVV5Z8",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:QYJW92K1DS3X — 미검증(제보만)",
      "g": "genshin",
      "code": "QYJW92K1DS3X",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:QYJWFB784MFL — 미검증(제보만)",
      "g": "genshin",
      "code": "QYJWFB784MFL",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:QYJWQVRI39BE — 미검증(제보만)",
      "g": "genshin",
      "code": "QYJWQVRI39BE",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:ULBBS93Q1I7R — 미검증(제보만)",
      "g": "genshin",
      "code": "ULBBS93Q1I7R",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "genshin:YSUQJBOHAYII — 미검증(제보만)",
      "g": "genshin",
      "code": "YSUQJBOHAYII",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "pokemon:10M1NTRNR — 미검증(제보만)",
      "g": "pokemon",
      "code": "10M1NTRNR",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "silver:SILVERGIFT — 미검증(제보만)",
      "g": "silver",
      "code": "SILVERGIFT",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "silver:SP1214 — 미검증(제보만)",
      "g": "silver",
      "code": "SP1214",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "silver:SP777 — 미검증(제보만)",
      "g": "silver",
      "code": "SP777",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "silver:SP888 — 미검증(제보만)",
      "g": "silver",
      "code": "SP888",
      "bucket": "active"
    },
    {
      "rule": "R8",
      "level": "warn",
      "message": "starrail:5A5VAMGNBAV3 — 미검증(제보만)",
      "g": "starrail",
      "code": "5A5VAMGNBAV3",
      "bucket": "active"
    },
    {
      "rule": "C2",
      "level": "info",
      "message": "캘린더 k-gc — D-1 예정 · 글로벌 챌린지 개최",
      "g": "pokemon",
      "id": "k-gc",
      "dday": 1
    }
  ]
}
```
