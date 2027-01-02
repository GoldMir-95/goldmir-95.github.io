# 265-A — TFT SSOT 스냅샷 원커맨드 갱신 · 캘린더 SSOT(/feed/·/my/) 통합 · 운영 점검

- 작성: 2027-01-02 KST · 브랜치 `feat/265a-tft-refresh-feed-ssot-and-ops` · 기준선 `origin/source` `31f27550c57c8f9830a22e88c02c8d5375b87044` (PR #447, 264-A)
- 범위: 271차 `265-A` Queue 1(265-A P0 TFT 스냅샷 자동 갱신) · Queue 2(/feed/·/my/ 캘린더 SSOT + 오늘 auto-refresh 점검) · Queue 3(1월 1주차 4건 사전 점검 · 고아 브랜치 · 레거시 테스트 2건 · tests/265a)
- 금지 영역 무수정: `site/static/css/nexa-chrome.css` · `site/extra/{ko,lol,arc-raiders,maplestory,wuwa,codes,calendar}/index.html` · `site/static/js/tierq-211b-tft.js` · `site/static/css/tierq-257b-tft.css` · `site/static/css/tierq-258b-*` · `site/static/js/nexa-shared-data.js` · `.github/workflows/**` · `dist/**`(커밋 0) · `BUGS.md` · `CHANGELOG.md` · `HANDOFF.md`. `source` 직접 병합·push 없음(Draft PR 까지만).

---

## 1. Queue 1 — `scripts/refresh_tft_ssot_fill.py` (TFT SSOT 스냅샷 원커맨드 자동 갱신)

### 1-A. 무엇을 하는가
한 명령으로 264-A 의 두 스냅샷을 1차 출처에서 다시 받아 **검증 → `tft_academy_ssot.py --apply` → `--check` → meta-light < 50,000B 가드 → team_code 11/11 → 원자적 커밋**까지 실행한다.

| 모드 | 명령 | 동작 |
| --- | --- | --- |
| 기본 | `python3 scripts/refresh_tft_ssot_fill.py [--raw-dir DIR] [--json]` | 네트워크 수집 → 스냅샷 생성·검증 → `--apply` → `--check` → 가드 → 커밋 |
| 드라이런 | `... --dry-run` | 수집·검증만(파일 쓰기 없음, 바뀔 파일 목록만 출력) |
| 오프라인 | `... --offline [--raw-dir DIR]` | 네트워크 없음. `--raw-dir` 에 완전한 raw 캐시가 있으면 재구축, 없으면 커밋된 스냅샷으로 재검증·재적용 |
| 읽기 전용 검사 | `... --check [--json]` | 스냅샷 스키마 · meta ↔ 스냅샷 · `tft_academy_ssot.py --check` · meta-light 50KB · team_code 11/11 · sha256 추적 |

수집 대상(264-A 와 같은 1차 출처): `https://api.tftanalytics.com/comps?lang=ko`(공략 목록) · `https://api.tftanalytics.com/comps/{slug}?lang=ko`(매칭 공략 상세) · `https://api.tftanalytics.com/items?lang=ko`(아이템 이름 대조) · `https://tftacademy.com/api/tierlist/comps?set=19` · `https://raw.communitydragon.org/latest/cdragon/tft/ko_kr.json` · `https://raw.communitydragon.org/latest/content-metadata.json`.

### 1-B. 자동 매칭 규칙 (264-A §2 와 동일 — 사람 손 0)
1. TFT Analytics 공략 목록에서 덱별로 최종 로스터(`board_layout`) **겹침 ≥ 7** 이고 `main_carry == 로컬 덱 캐리` 인 공략만 후보. 정렬 `겹침↓ → Jaccard↓ → slug↑`, 1위 채택.
   - 2027-01-02 매칭 9덱: `ashe→ashe-reroll` · `jhin→bridge-429003` · `kayle→kayle-fast-8` · `draven→illbeats-reroll-3mg8uykuebtqmipehvh1l2vbftb` · `jax→jax-reroll` · `viego→bridge-429002` · `malzahar→bridge-429001` · `ahri→ahri-fast-8-3` · `vayne→vayne-fast-8` (264-A 와 동일 9개).
2. TFT Analytics 매칭이 없는 덱은 TFTAcademy 공략 목록에서 겹침 ≥ 7 · `mainChampion` 한국어 이름이 덱 `carry` 문자열에 있는 후보의 **난이도만** 채택 → `morde → set-19-pentakayle` (`EASY`→쉬움).
3. 둘 다 없으면 4필드 `null` 유지 + `unmatched` 에 상위 후보(양 출처, 겹침 ≥ 4) 증거 기록 → `qiyana` (TFT Analytics `bridge-429059` 4/8 · TFTAcademy `set-19-samira-qiyana` 4/8).
4. 로스터 챔피언 이름을 해석할 수 없는 공략(현재 목록 40개 중 일부 — `Nunu ve Willump` 등 비영문 표기)은 로스터 검증 불가로 채택하지 않는다.
5. 생성 시 단언: 2·3 스테이지 `stage_boards[].derived is False`, Stage 2/3 문단 존재, 아이템은 TFT Analytics `name_local` == cdragon 한국어명, 좌표 `행-열`(0~3, 0~6), `difficulty ∈ {1,2,3}`.

### 1-C. 원자성·가드
- 새 `tftanalytics_fill_TFTSet19.json` · `cdragon_tft_augment_grades_ko_kr.json` · `meta.json` 은 **임시 디렉터리**에서 만들고 ① 스냅샷 자체 검증(스키마·좌표·빈 문자열/플레이스홀더 0·등급 단일 매칭) ② `tft_academy_ssot.py --apply` → `--check` ③ **meta-light.json < 50,000B** ④ `team_code` verified 11/11 를 모두 통과해야 `os.replace` 로 한 번에 바꾼다.
- 어느 단계든 실패하면 종료 코드 1 · 기존 스냅샷·`meta.json` **바이트 무변경**. 쓰기 도중 예외가 나면 원본 바이트로 되돌린다(`atomic_write_many`).
- `--raw-dir` 를 주면 받은 원본 응답을 그대로 캐시(`ta_comps_list.json`·`ta_items.json`·`tftacademy_comps.json`·`cdragon_ko_kr.json`·`content-metadata.json`·`cdragon_headers.json`·`ta_comp_{slug}.json`)해 `--offline` 이 재사용한다.

### 1-D. 2027-01-02 실제 검증 결과
| 검증 | 명령 | 결과 |
| --- | --- | --- |
| 실네트워크 재수집·적용 | `python3 scripts/refresh_tft_ssot_fill.py --raw-dir ../265a/raw --json` | **rc 0** · `mode=refresh ok=true` · changed 3 파일 · `meta-light.json **48,293B** < 50,000B` |
| 스냅샷 해시 | — | fill `c69c388c864fb6efa713e57138ccfab7d11bded56de37d14793412c372cc4a7c` (39,682B) · grades `ee1d957a7c94c94fd91f1b36ac39c0d45cb2a67e7073f2422a4af844fce7690f` (56,227B) · meta `183,320B` |
| 읽기 전용 검사 | `python3 scripts/refresh_tft_ssot_fill.py --check` | **rc 0** · `fill_counts`: difficulty 10 · when_to_play 8 · early_board.units 9 · mid_board 9 · recommended_augment_grades 73 · meta-light 48,293B |
| 264-A 계약 재검증 | `python3 scripts/tft_academy_ssot.py --check` · `tft_team_code.py --check` · `build_overlay_bundle.py --check` | 모두 rc 0 (`team code check ok: 11 decks · verified 11 · null 0` · `overlay bundles up to date`) · `pytest tests/264a tests/257a` 17 passed, 1 skipped(node 없음) |
| 오프라인(raw 캐시) | `python3 scripts/refresh_tft_ssot_fill.py --offline --raw-dir ../265a/raw` | **rc 0** · `mode=offline ok=true` · 3 파일 재생성(raw 기반) · `--check` rc 0 |
| 오프라인(캐시 없음) | `python3 scripts/refresh_tft_ssot_fill.py --offline --json` | **rc 0** · `mode=offline ok=true changed_files=[]` (커밋 스냅샷 재검증·재적용 결과 바이트 동일 = 멱등) |
| 실패 보존 가드 | raw 캐시에서 `ta_comp_jax-reroll.json` 하나를 지우고 `--offline --raw-dir raw-broken` | **rc 1** · `ok=false` · `problems`: `--offline raw 캐시에 ta_comp_jax-reroll.json 가 없습니다` · fill/grades/meta **sha256 전부 OK(무변경)** |
| 연계 | `python3 scripts/sync_tft_meta.py --check` | rc 0 `OK — 오류 0건` (갱신 스냅샷 위에서 `apply_257a_ssot` 정합). 참고: `--check --with-hub` 는 기준선(`31f27550`)에서도 동일하게 53 오류(허브 `#tft-data` 통계가 OP.GG 12-31 집계와 다른 **기존** 드리프트 · 뮤즈 UI 영역이라 미수정) |

**값 변화(2027-01-01 22:45 → 2027-01-02 11:15 KST)**: `difficulty`·`when_to_play`·Stage 2/3 보드·증강 등급(실버 14·골드 29·프리즘 30)·`team_code` 11/11 **모두 동일**. 바뀐 것은 `fetched_at`(2027-01-02T11:15:43+09:00) · `comp_updated_at`(TFT Analytics 2027-01-02T00:48:06Z/02:13:47Z/02:13:53Z · TFTAcademy 2027-01-02 01:19:01.881Z) · `api_sha256` · 문구 메타(`match_rule` 추가, `unmatched.qiyana.reason` 정리) 뿐이다. → 264-A 의 값·테스트·채움률 변동 0.
**인프라 변화**: TFTAcademy `updated` 가 2027-01-02 01:19Z 로 갱신돼 morde `comp_updated_at` 이 따라 바뀜 — 스크립트가 자동 반영.

---

## 2. Queue 2 — /feed/·/my/ 캘린더 SSOT 통합 + 오늘 auto-refresh 점검

### 2-A. 단일 SSOT 구조
- **정본**: `site/extra/calendar/index.html` `var EVENTS = [...]` (262-A 재점검본 26건 · **무수정**).
- **`scripts/sync_calendar_ssot.py`** (신규): 정본의 EVENTS 를 읽어(읽기 전용) 아래를 생성·검증한다.
  1. `data/generated/calendar-events.json` — `kind: "tierq-calendar-events"` · `source_sha256`(= calendar/index.html sha256) · `count: 26` · `events[]`(id·g·t·short·title·start·end·note·src·srcName·checked, 필드 순서 고정).
  2. `site/extra/my/index.html` — `/* calendar-ssot:start key=my-events ref=… */` 블록 안 `var EVENTS = [...]` (26건 · `id,g,t,short,title,start,end,checked`). `EVENT_GAMES` 에 `lol: "LoL"` 추가(`l-next` 표시).
  3. `site/extra/feed/index.html` — ① `<!-- calendar-ssot:start key=feed-rail -->` '이번 주 확인할 것' 정적 레일(다가오는 일정) ② `<!-- calendar-ssot:start key=feed-noscript -->` noscript '자바스크립트 없이 보는 핵심 일정' ③ `var ITEMS` 안에서 EVENTS 와 같은 `id` 를 가진 항목의 `checked` 를 캘린더 `checked` 로 맞춤.
- **빌드 주입(`scripts/build.py::build_extra`)**: 빌드할 때마다 `feed/index.html` 은 `calendar_ssot.inject_feed(text, build_date)`(기준일 = 빌드일 KST), `my/index.html` 은 `inject_my(text, build_date)` 로 마커 블록을 정본에서 다시 그린다 → 산출물은 항상 캘린더와 드리프트 0(기준일이 지나면 레일 항목이 자동 교체).
  - 2027-01-02 빌드 실측: `/feed/` 레일 4건 = `p-banner`(01-04 11:59) · `k-bp`(01-06 10:59) · `t-next`(01-06) · `l-next`(01-07) · noscript 5건(위 4 + `a-release` 01-15).
  - `inject_feed(…, "2027-01-05")` → 레일 3건(01-06·01-06·01-07) · `"2027-01-08"` → 1건(01-15) · `"2027-01-20"` → "예정된 일정이 없습니다" (날짜 경과 시 자동 갱신 확인).
- **검증**: `python3 scripts/sync_calendar_ssot.py --check` → `check ok — 드리프트 0` (rc 0).

### 2-B. 드리프트 Before → After
| 항목 | Before (기준선 31f27550) | After |
| --- | --- | --- |
| `/my/` EVENTS 건수 | 16건(구형 사본) | **26건** = calendar EVENTS 와 동일(누락 10건: `g-code1`·`s-open`·`s-gift`·`w-open`·`t-next`·`l-next`·`past-p-launch`·`past-g-code`·`past-w-code`·`past-s-code`) |
| `/my/` 공유 항목 필드 드리프트 | 8건(예: `g-code2` short `PJ2KEBRAYSRM 만료` vs `…만료됨`, `k-code` `10M1NTRNR 만료` vs `…만료됨`, `k-go` `GO 연동 종료` vs `GO 연동 캠페인 종료`, `g-maint`·`s-maint`·`w-maint` end 누락, `p-code` end `2026-12-22T00:59` ≠ none) | **0건** |
| `/feed/` '이번 주 확인할 것' 정적 레일 | 4건 전부 만료(12-16~12-20 · data-until 2026-12-17~21) | **4건 최신**(p-banner·k-bp·t-next·l-next · data-until 2027-01-04T11:59~2027-01-07T23:59) |
| `/feed/` noscript 핵심 일정 | 6건(12-15~12-23 전부 과거) | **5건**(p-banner·k-bp·t-next·l-next·a-release) |
| `/feed/` ITEMS `checked` (EVENTS 공통 id 9건) | 7건 `2026-12-17 09:20 KST` + 2건 없음(past-p-launch·s-maint) | **9건 전부 캘린더 값**(8건 `2027-01-01 18:05 KST` · g-quest `2026-12-30 00:50 KST`) |
| `/feed/` `checked: "2026-12-17 09:20 KST"` 잔존 | 7줄 | **1줄** — `maple-1422`(메이플 1.2.422 · feed 고유 뉴스 카드, 캘린더 EVENTS 에 없는 항목이라 그대로 둠) |

메모(의도적으로 유지한 것): `/feed/` 의 **페이지 자체 점검 시각**(`전체 페이지 점검 2026-12-17 09:20`, `ITEM_CHECKED_AT = 2026-12-16 10:00 KST`)은 캘린더 일정 데이터가 아니라 업데이트 피드 16개 뉴스 카드의 편집 점검 시각이다. 피드 뉴스를 2027-01-02 에 재확인한 것이 아니므로 날짜를 올리지 않았다(정직성).

### 2-C. 오늘(2027-01-02) `Auto Refresh Data` 실행 점검 — `gh run list` / `gh run view 53231603601 --log`
- 실행: run **`53231603601`** · `schedule` · created `2027-01-02T01:47:38Z`(10:47 KST) · **conclusion `success`** · headSha `31f27550`(원격 `source` = 기준선과 동일).
- 로그 요약: `CHANGED=0 MOVED=0 DETECTIONS=3 ACTIONABLE=0 WARNINGS=1 URGENT=0 NEEDS_REVIEW=1 FINGERPRINT=23b037aff345`.
- **`WARNINGS=1` — brief 기대(0)와 다름**: `[경고] sts2: 허브 갱신일 2026-12-11 — 22일 경과 (기준 21일) 데이터 재확인 후 updated 갱신 필요` (신선도 21일 규칙을 2027-01-02 에 넘김 — **기준선 데이터 그대로의 날짜 경과**, 265-A 변경과 무관). 같은 경고가 `TZ=UTC python3 scripts/check_build.py` 에도 `오류 0 · 경고 1` 로 나타나며 기준선 worktree(`31f27550`) 빌드·검사에서도 **오류 0 · 경고 1(동일 문구)** 로 재현됐다.
- **`10M1NTRNR` 경고 0**: 오늘 로그 전체에 `10M1NTRNR` 문자열 **0회**(해당 쿠폰은 2027-01-01 00:00 만료 전환 완료 · 캘린더 `k-code` checked 2027-01-01 00:00 KST).
- **`team_code` 11/11 보존**: 실행 headSha `31f27550` 의 `data/tft/meta.json` → `team_code_status == "verified"` & `^02[0-9a-f]{30}TFTSet19$` **11/11**. 265-A 갱신 후 `data/tft/meta.json` 도 11/11(가드가 강제) · `tft_team_code.py --check` `verified 11 · null 0`.
- 부수: `NEEDS_REVIEW=1` 로 `auto/review-23b037aff345` 브랜치가 만들어졌으나 PR 생성 스텝이 `GitHub Actions is not permitted to create or approve pull requests` 로 실패 → 연결 PR 0건 고아 브랜치로 남음(§3-B 에서 정리). sts2 경고가 해소되지 않는 한 매일 같은 브랜치가 다시 생긴다.
- **CI 영향**: `check_build.py` 는 경고가 1건이라도 있으면 exit 1 이다. 그래서 2027-01-02 02:23Z `source` 로 머지된 PR #448(`8627e583`)의 배포 run `53235363292` 도 `Check build` 에서 `오류 0 · 경고 1 → exit 1` 로 실패했고(기준선 자체가 red), 이 Draft PR #449 의 CI 도 같은 지점(`Check build` · 오류 0 · 경고 1 · sts2)만 실패했다. 코드 오류가 아니라 sts2 신선도 경고 때문에 생기는 실패다(별도 차수에서 sts2 재확인·`data/apps.json` `sts2.updated` 갱신 필요 · 본 PR 에서는 sts2 편집 미수정).

---

## 3. Queue 3 — 1월 1주차 일정 점검 · 고아 브랜치 · 레거시 테스트 · tests/265a

### 3-A. 1월 1주차 핵심 일정 4건 사전 점검
→ 별도 문서 **`docs/265a-jan-week1-watch.md`**. 결론: `p-banner`(1/4 11:59) · `k-bp`(1/6 10:59) · `t-next`(1/6 PT) · `l-next`(1/7 KR · 시즌 3 종료 1/6 23:59) **4건 모두 공식 출처에서 일정 변동 없음** → 캘린더 EVENTS(동결) 무수정. 공식 확인: 실버 팰리스 한국어 공지 258 · 포켓몬 공식 885 · Riot Support 패치 일정(27.01 = Jan 6 PT) · Riot 19.2 노트 인용(TFT 다음 패치 Jan 6 PT).

### 3-B. 원격 고아 브랜치 정리
| 브랜치 | 머지 커밋 | 연결 PR | 내용(`source` 대비) | 처리 |
| --- | --- | --- | --- | --- |
| `auto/review-06e25673907e` | `67cc4923` (2026-12-30) | `gh pr list --state all --head` → **0건** | 1 commit ahead · `reports/auto-refresh.md` 1파일만 | **삭제 완료** |
| `auto/review-d51aef6d0b84` | `dd71469a` (2026-12-31) | **0건** | 1 commit ahead · `reports/auto-refresh.md` 1파일만 | **삭제 완료** |
| `auto/review-23b037aff345` (오늘 새로 생김) | `1e9be30f` (2027-01-02) | **0건** | 1 commit ahead · `reports/auto-refresh.md` 1파일만(매일 재생성되는 자동 보고서) | **삭제 완료**(같은 고아 유형 — 보고) |

삭제 후 `git ls-remote --heads origin | grep auto/review` → 0줄. `source`·다른 브랜치 무수정. (내용이 매일 재생성되는 `reports/auto-refresh.md` 뿐이라 고유 정보 손실 없음.)

### 3-C. 장기 레거시 실패 2건 — 원인 분리·기준선 정합
| 테스트 | 기준선 실패 | 원인 분리 | 정합 조치 | 결과 |
| --- | --- | --- | --- | --- |
| `tests/140d/test_140d_freeze_blockers.py` | pytest `1 failed, 7 passed` — `test_b1_my_today_height_reserved_before_first_render` | 140-D 당시의 `html.nx-my-boot .of-card.of-today{min-height:…}`·`html.nx-my-boot .of-dock{…}` 예약 규칙을 **235-B(커밋 e8a13c89, 2026-12-30)가 의도적으로 제거**하고 최종 실측 높이 예약(`.of-card.of-today{min-height:337px/302px/315px/300px}` + `nexa-oneflow.css :where()`)으로 대체 → 테스트만 구 기준선 | 단언을 현재 기준선 토큰으로 교체 + `html.nx-my-boot .of-card.of-today` 미존재 단언(새 계약은 `tests/235b/…cls_reserve.py::MyReserve` 가 검증)·235-B 주석 | pytest **8 passed** · 직접 실행 rc 0 |
| `tests/079/test_ux_polish_079.py` | 직접 실행 `26 passed, 35 failed` | ① 34건: 테스트가 **커밋된 `dist/`** 를 읽는데 `source` 의 tracked `dist/` 가 오래된 빌드본(최근 PR 들이 `dist/**` 커밋 0) → `TZ=UTC python3 scripts/build.py --clean` 후 재실행 시 기준선에서도 **60 passed, 1 failed** ② 1건: `'nexa:codes:reportedExpired' in codes.split('‘사용 완료’와 ‘만료됨’의 차이')[1][:400]` — 문구가 다듬어져 저장 키를 그 문단 안에 더는 쓰지 않음(키는 페이지 JS `LS_REPORTED_EXPIRED = "nexa:codes:reportedExpired"` 로 존재, 기능 회귀 아님) | ① 코드 변경 없음(빌드 산출물로 정합) ② 단언을 현재 문구 기준으로 정합: 문단에서 의미(`내 계정에서 이미 썼다는 개인 기록`·`코드 자체가 죽어`·`만료됨 · 내가 제보`) 확인 + 저장 키는 페이지 전체에서 확인 ③ 스크립트형 `SystemExit` 가 pytest 수집에서 INTERNALERROR 를 내지 않도록 `__main__` 가드 + `test_ux_polish_079()` 서브프로세스 진입점 추가(064f 방식) | 직접 실행 **61 passed, 0 failed rc 0** · pytest 1 passed (140d 와 함께 **9 passed**) |

### 3-D. `tests/265a/` 신설
- `tests/265a/test_265a_ssot_refresh_and_calendar.py` — `main()` + `if __name__ == "__main__":` 래핑 · node 필요 검사는 `pytest.mark.skipif(not shutil.which("node"))` 가드.
- 가드 범위: ① `refresh_tft_ssot_fill.py --check` rc 0(meta-light < 50,000B · team_code 11/11 · fill_counts) ② `--offline` 멱등(바이트 동일) ③ 실패 보존 가드(모듈 경로를 임시 사본으로 바꿔 손상 스냅샷·누락 raw 로 실패 → 바이트 무변경) ④ `atomic_write_many` 롤백 ⑤ 매칭 규칙(겹침 ≥7 · 캐리 일치만 채택) ⑥ `sync_calendar_ssot.check_state() == []`(달력 EVENTS ↔ calendar-events.json ↔ my EVENTS ↔ feed 레일·noscript·checked 드리프트 0) ⑦ 빌드 주입 날짜 경과 동작 ⑧ `nexa-shared-data.js` sha256 `f42837a6…` 불변 ⑨ 079·140d rc 0 ⑩ `TZ=UTC python3 scripts/check_build.py` **오류 0**(경고는 기준선 sts2 신선도 1건만 허용) ⑪ 문서 커버리지 ⑫ (node 있을 때) my EVENTS 블록 JS 파싱.

---

## 4. 검증 명령·수치 (최종)
```bash
TZ=UTC python3 scripts/build.py --clean          # rc 0
TZ=UTC python3 scripts/check_build.py            # 콘텐츠 123 · HTML 162 · 오류 0 · 경고 1 (기준선 동일: sts2 22일 미갱신 → exit 1)
python3 scripts/refresh_tft_ssot_fill.py --check  # ok · meta-light 48,293B · team_code 11/11
python3 scripts/tft_academy_ssot.py --check       # ok (difficulty 10·when 8·early units 9·mid 9·grades 73)
python3 scripts/tft_team_code.py --check          # 11 decks · verified 11 · null 0
python3 scripts/sync_calendar_ssot.py --check     # 드리프트 0
python3 scripts/build_overlay_bundle.py --check   # up to date
python3 -m pytest tests/265a tests/264a tests/257a tests/257b tests/259a tests/260a tests/262a tests/235b tests/079 tests/140d -q   # 83 passed, 7 skipped (node 없음)
```
- `site/static/js/nexa-shared-data.js` sha256 **`f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1`** 불변(무수정).
- PR **#449** (Draft · base `source` · head `feat/265a-tft-refresh-feed-ssot-and-ops` · HEAD `a3549fe3f2a7e6a5ee67b3354c247311436c6e86` · MERGEABLE). `source` 는 02:23Z PR #448 머지로 `8627e583` 로 이동(변경 2파일 — `nexa-chrome.css`·`tests/258b` — 265-A 파일과 겹침 0).
- PR CI: `Build and test` 가 `Check build` 에서 실패 — 로그 `콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 1` + `신선도: sts2 허브가 22일째 미갱신` (같은 시각 `source` #448 머지 run `53235363292` 도 동일 실패).

## 5. 남은 리스크·후속
1. **sts2 허브 신선도 경고(기준선부터 존재, 날짜 경과로 표면화)** — 오늘 auto-refresh `WARNINGS=1`/`NEEDS_REVIEW=1` · `check_build` 경고 1. 해소하려면 `site/extra/sts2/index.html` 데이터를 2027-01-02 기준으로 재확인하고 `data/apps.json` `sts2.updated`(현재 2026-12-11)를 갱신해야 한다(265-A 범위 밖 · 별도 차수 필요). 그때까지 auto-refresh 가 매일 `auto/review-23b037aff345` 를 다시 만들 수 있다.
2. `sync_tft_meta.py --check --with-hub` 53 오류 — 허브 `#tft-data` 통계(12-29 기준)와 OP.GG 집계(12-31) 드리프트, 기준선 동일(뮤즈 UI 영역 · 미수정).
3. `--offline --raw-dir` 검증에 쓴 raw 캐시(약 13MB)는 저장소에 커밋하지 않았다(작업 폴더 `work/265a/raw`). 필요하면 `refresh_tft_ssot_fill.py --raw-dir <dir>` 로 언제든 다시 받는다.
4. `/feed/` 의 페이지 점검 시각 표기(2026-12-17 09:20)와 `maple-1422` checked 는 피드 뉴스 몫이라 그대로 두었다 — 피드 뉴스 재확인 차수에서 갱신 대상.
5. TFT Analytics·TFTAcademy 스키마/응답 형식이 바뀌면 `refresh_tft_ssot_fill.py` 는 스냅샷을 바꾸지 않고 rc 1 로 실패한다(의도). 그때 필드 매핑을 갱신하면 된다.
