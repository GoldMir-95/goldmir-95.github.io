# 126-A — 통합 배포본(`1e2b9de7`, PR #230) 사후 최종 정합성 · 9대 게임 쿠폰/출처 · missions/재검색률/PII 통합 게이트

- **기준 `source`**: `1e2b9de7753bf704cdb3435886089874c719a83d` (PR #230 통합 배포 머지 커밋, 2026-12-26 04:00 KST · Actions `51833181376` success)
- **브랜치**: `feat/126a-post-release-integrity-gate` · 별도 워크트리 `/workspace/work/126a-wt` · **1회 수행** · **Draft PR만 생성(병합·배포 없음)**
- **기준 확인 시각**: 2026-12-26 04:10 KST
- **지시 문서**: Google Drive `NEXA AI 작업 지시 보드 (126차 — 배포 전 최종 점검 & 127~130차 로드맵)` (2026-12-26 03:55 KST, doc `1RuI_vdQ_pGfDj_Kz3E95X2AiFULhejUkJ7YKLwR6Sf8`) 중 `[피클 / 126-A]`
  - 보드는 배포 완료 직전에 작성됐으므로, 이 PR은 **`source` `1e2b9de7` 통합 배포본에 대한 사후 최종 정합성 확인**으로 수행했습니다.
  - Google Drive `NEXA AI 작업 지시 보드 (121차 …)`(`1A569_KrzQcuMV9630tsZX5uhQXBczDn-bAA9mR2bO_w`)는 12-26 01:58 갱신본(121차)이라 126차가 아닙니다. 12-26 03:55 수정본인 126차 문서를 사용했습니다.
- **변경 파일**: 신규 `docs/126a-post-release-integrity-gate.md` 1개뿐(기존 파일 수정 0 · `dist/**` 미커밋 · 코드·테스트·데이터 무수정)

---

## 0. 결론 요약

| 게이트 | 결과 | 실측 |
|---|---|---|
| ① PR #212~#229 반영 상태 | **PASS** | 18개 PR 전부 `MERGED`, 머지 커밋 18개 모두 `1e2b9de7`의 조상 확인. `#230` = `95b1014f` + `4cd1562e` 2-부모 머지. 배포 Actions `51833181376` **success** |
| ② missions 10열 스키마 통합 | **PASS** | 실버 팰리스 52행 전부 `published` · 10열 52/52 · 13필드 52/52 · 왕복 OK · error/warning 0. ANANTA 샘플 3행(published 1·draft 2) error 0 · `problems []` |
| ③ 9대 게임 기준일·쿠폰·출처 | **PASS** (warn은 정상 부류) | 활성 40 / 만료 37 · 공식 15 · 성공 제보 1 · 미검증 18 · 판정 갈림 6 · 만료 잔존 0 · error 0. `--strict` 3종 모두 rc 0 |
| ④ 14일 KST 재검색률·PII 가드레일 | **PASS** | `tests/115a…125a` (116a·119a·120a·121a·122a·123a·124a·125a 포함) **442 passed · 2 skipped** (skip 2 = pglast 미설치 선택 검증) |
| ⑤ 로컬 빌드 | **PASS** | `build.py --clean` rc 0 · `check_build.py` 오류 0·경고 0 (`콘텐츠 페이지 123 · HTML 162`) · `run_js_tests.py` OK |

**배포본 기준 127차 전환 준비 상태**: 정적 게이트(스키마·검증기·캐시 시뮬레이터·SQL 정적/경계 테스트·PII·14일 KST)는 모두 그린. **실서비스 연결(Supabase 실 DB·Google Sheets 실 시트·실측 KPI)은 아직 없음** → 127-A의 첫 작업(실데이터 연결 검증)이 그대로 필요합니다(§6).

---

## 1. PR #212~#229 반영 상태 · 통합 배포 검증

### 1.1 `origin/source` 통합 커밋

- `git log --oneline -n 25 origin/source` 최상단 = `1e2b9de7 Merge pull request #230 from GoldMir-95/feat/release-2026-12-26-all`
- `1e2b9de7` 부모: `95b1014f30880dfbe59691e417007196c70eb476`(직전 `source` = PR #211 배포본) + `4cd1562e9988ec32bd8156cafe3a05b2c515479c`(통합 브랜치 `feat/release-2026-12-26-all` head)
- PR #230: `MERGED` (2026-12-25 19:00:53Z = 2026-12-26 04:00:53 KST), base `source`

### 1.2 PR #212~#229 전수 반영 확인 (18/18 `MERGED` · 조상 확인)

| PR | 머지 커밋 | 제목(요약) |
|---|---|---|
| #212 | `21aa115b` | [119-B] UI/UX·도구 고도화 |
| #213 | `588487da` | [119-C] 실브라우저 117케이스 QA · build.py i18n 키 CI 게이트 |
| #214 | `c15a77e7` | [119-A] 0건 검색어 별칭 실반영 · 6대 게임 쿠폰 점검 · CMS/Supabase 회귀 |
| #215 | `9610d6fa` | [120-C] SEO·성능·보안 정적 감사 — robots `/api/` 차단 · 404 대소문자 리다이렉트 |
| #216 | `8ebbff40` | [120-B] UI/UX·도구·접근성 마감 |
| #217 | `148bab74` | [120-A] ANANTA missions 스키마 · 5분 TTL 캐시/Stale 폴백 · 관찰 미완료 분모 제외 |
| #218 | `e1c0e41c` | [121-C] 실버·ANANTA 듀얼 허브 동적 라우트 SSR·404·Stale 폴백 E2E |
| #219 | `0ef8eb82` | [122-C] /api/events/search 부하·복원력·PII 퍼징 |
| #220 | `5118c33d` | [121-A] 미션 무결성 리포트 · 퍼즐 확장 · ANANTA 공식 출처 점검 |
| #221 | `25a74792` | [121~125-B] 통합 UX 마감 |
| #222 | `e07b91bc` | [123-C] 주력 4대 허브 교차 이동·지연 로딩·CLS |
| #223 | `da1cf47f` | [124-C] 162+ HTML 크롤링 SEO 감사 · `/Partner/` 깨진 링크 3건 |
| #224 | `1946cba5` | [122-A] Supabase RLS 검증 · 5종 리포트 SQL |
| #225 | `805554a3` | [125-C] 4뷰포트 회귀 · GA4 동의 전/후 1회 전송 · 배포 가능 판정 |
| #226 | `979f878e` | [123-A] 4대 게임 데이터·기준일 동기화·무결성 리포트 |
| #227 | `ee7b023e` | [124-A] 에버그린 가이드 2차 초안 5편 · GSC/네이버 색인 체크리스트 |
| #228 | `d25c488c` | [122-B] 실버 전술 맵·주력 3종·공용 컴포넌트·가이드 상세 마감 |
| #229 | `13a1ee24` | [125-A] 누적 PR 안전 병합 시퀀스 · 1차 KPI 리포트 템플릿 |
| #230 | `1e2b9de7` | release: 2026-12-26 통합 릴리스 (PR #212~#229 병합·검증) |

- 18개 머지 커밋 전부 `git merge-base --is-ancestor <sha> HEAD` = **true** (반영 누락 0).
- `data/i18n.json` 키 **741**(문자열 사전) — 병합 후 스냅샷 갱신(`4cd1562e`, PR #228 `footer.analytics_on/off` 2키 반영)과 일치.
- 배포 Actions: `gh run view 51833181376` → **completed · success** · headSha `1e2b9de7…` · 2026-12-25T19:00:56Z.

### 1.3 라이브 실측 (2026-12-26 04:10 KST, `curl`)

| URL | 결과 |
|---|---|
| `https://goldmir-95.github.io/` | 200 |
| `https://goldmir-95.github.io/codes/` | 200 |
| `https://goldmir-95.github.io/robots.txt` | 200 · `Disallow: /api/` 포함 · `Sitemap: https://goldmir-95.github.io/sitemap.xml` |
| `https://goldmir-95.github.io/sitemap.xml` | 200 · `<url>` **155개** — 로컬 `build.py --clean` 산출물과 동일 |
| `https://goldmir-95.github.io/Ko/` | 404 상태 + `404.html`의 소문자 리다이렉트 스크립트(`toLowerCase()`)가 `/ko/`로 유도(120-C 설계대로) |

---

## 2. missions 10열 스키마 통합 확인

### 2.1 실행 결과 (기준 시각 2026-12-26 04:10 KST)

| 스크립트 | 출력 | rc |
|---|---|---|
| `python3 scripts/validate_missions_sheet.py` | `data/game-data/silver-palace/missions.json` — **행 52 · published 52 · draft 0 · 10열 충족 52/52 · 13필드 충족 52/52 · 왕복 변환 OK** · `정합성 OK` | 0 |
| `python3 scripts/missions_integrity_report.py` | silver-palace 행 52 · published 52 · draft 0 · error 0 · warning 0 / ananta sample 행 3 · published 1 · draft 2 · error 0 · warning 0 / 합계 대상 2 · error 0 · warning 0 · **OK** | 0 |
| `python3 scripts/validate_ananta_missions_sheet.py` | ananta sample — 행 3 · published 1 · draft 2 · **10열 충족 2/3 · 18필드 충족 1/3** · 왕복 변환 OK · `정합성 OK` | 0 |

- ANANTA 샘플의 `10열 충족 2/3 · 18필드 충족 1/3`은 **draft 행의 선택 셀 생략 규칙** 때문입니다(샘플 행 2: `source_url` 없음, `chapter`·`official_source_url`·`tip` 없음 · 행 1: `tip` 없음 · `source_url`은 draft에서 옵션 빈 셀 생략, `official_source_url`은 published 행 필수). validator 출력 `problems: [] · ok: true · roundtrip_lossless: true` — 오류 아님.
- 10열 표준: `status, slug, title, aliases, next_action, location_or_requirement, steps, game_version, verified_at, source_url`. ANANTA 확장 8열: `category, region, district, chapter, open_world_elements, official_source_url, tip, likes` (총 18열).

### 2.2 `status=published`만 노출 · draft/중복 slug 차단 (회귀 통과)

- `tests/115a` (106 passed): `test_draft_rows_filtered_from_public_output` · `test_draft_only_sheet_exposes_nothing` · `test_duplicate_slug_blocked` · `test_hub_js_published_filter_excludes_draft_and_incomplete` · `test_serialization_roundtrip_with_separators_and_escapes` · 필수값 결측/공백 차단.
- `tests/119a` (42 passed): `MissionsCmsEdgeTests` — published/draft 필터 + **초안 포함 시트 전체 중복 slug 차단** · slug 형식 · 필수값 · steps/aliases · 날짜/URL 엣지 · 10열↔13필드 무손실 왕복 · 실제 52행 10/10·13/13.
- `tests/120a` (41 passed): ANANTA 10열 기반 동일 + `test_published_draft_filter_and_slug_duplicate_across_statuses` · `test_slug_change_with_same_title_is_violation` · `test_title_change_keeps_slug_and_url` · `test_sample_sheet_is_valid_and_filtered` · 5분 TTL/Stale 폴백.
- `tests/121a` (71 passed): `missions_integrity_report.py` 중복 slug·누락 필드 리포트 · 실제 시트 CLI rc 0(2 targets·55 rows: silver 52 + ananta sample 3).

---

## 3. 9대 핵심 게임 기준일·쿠폰·출처 통합 재검증 (2026-12-26 04:10 KST)

### 3.1 감사 스크립트 3종 실측 요약

| 스크립트 (`--as-of "2026-12-26 04:10"`) | 결과 |
|---|---|
| `coupon_audit.py` | 데이터셋 `VERIFIED_AT 2026-12-21 16:00 KST` · **활성 40 / 만료 37** · 상태: 공식 확인 15 · 사용 성공 제보 1 · 미검증 18 · 만료 확인 중 6 · 만료 0 · **error 0 · warn 30 · info 0** · `--strict` rc 0 |
| `unverified_code_audit.py` | 활성 40 / 만료 37 · 공식 15 · 성공 제보 1 · 미검증 18 · 확인 중 6 · 만료 잔존 0 · **error 0 · warn 49 · info 1** · `--strict` rc 0 |
| `four_games_integrity_audit.py` | **error 0 · warn 7 · info 3** · LoL/TFT/포켓몬/아크 기준일 신선도 임계(14일) 안 · `--strict` rc 0 |

- `coupon_audit` warn 30 = 캘린더 D-7 동반 경고 4(C1) + 만료 임박 R5 1 + R6 1 + 판정 갈림 R7 6 + 미검증 R8 18. `duplicates 0 · missing_src 0 · expired_overdue 0`.
- `unverified_code_audit` warn 49 = U1 미검증 18 + U2 판정 갈림 6 + U4 비공식 출처 단독 24 + U5 D-3 이하 1 / info 1 = U5 D-5. **U3(공식 상태인데 비공식 출처) 0 · U6 중복 0 · U7 만료 잔존 0 · U8 만료 버킷 비정상 0 · U9 출처 누락 0 · U10 상태 충돌 0 · U11 날짜 충돌 0**.
- `four_games` warn 7 = 전부 TFT `augFit` 편집 목록 참조 누락(F3, 123-A부터 이월 — 덱 1개·증강 6개가 현재 목록에 없음). info 3 = `10M1NTRNR` D-5/C1·C2 + Dolabra 사거리 `null`(F6, 화면 "— 수치 없음").

### 3.2 9대 게임 기준일 · 활성 코드 · 출처

| 게임 | 허브 기준일 표기 | 활성 코드 (상태) | D-7 임박 | 출처(허브 링크/출처 도메인) |
|---|---|---|---|---|
| **실버 팰리스** | `apps.json updated 2026-12-16` · 게임 데이터 `checked_at 2026-12-15` · 공식 1.0 자료 확인 2026-12-16 | **6** — 성공 제보 1(`JPOOH`) · 미검증 4(`SP1214`·`SP777`·`SP888`·`SILVERGIFT`) · 판정 갈림 1(`SILVERPALACESPB`) | 없음 | 공식 `silverpalace.elementagames.com` · 레거시 링크 0 |
| **원신** | 7.3(2026-12-16 적용) · 티어/육성 7.2 데이터 기준 2026-12-15 · 12-23 확인 | **21** — 공식 8 · 미검증 12 · 판정 갈림 1(`CDOF4X83H7X2`) | `PJ2KEBRAYSRM` **D-3**(2026-12-29 · official) | 공식 `genshin.hoyoverse.com` · 레거시 링크 0 |
| **스타레일** | 4.8 개막 2026-12-23 대조 · 티어/빌드 4.7 기준(2026-12-15 확인) | **10** — 공식 6 · 미검증 1(`5A5VAMGNBAV3`) · 판정 갈림 3(`4TKSX77Y58QK`·`5S6ZHRWTDNJB`·`CTK5DRQVT48F`) | 없음 | 공식 `hsr.hoyoverse.com` · 레거시 링크 0 |
| **명조** | 4.0 공식 업데이트 2026-12-24 대조 · 티어/도감 3.8 기준(2026-12-15 확인) · 코드 12-21 확인 | **2** — 공식 1(`WUTHERINGGIFT`) · 판정 갈림 1(`DVME2MOHOQJT`) | 없음 | 공식 `wutheringwaves.kurogames.com` · 레거시 링크 0 |
| **메이플스토리** | 1.2.422(4)(2026-12-22 마이너 적용) · 코강·결정석 1.2.421 기준(2026-12-15 확인) | **0** (NEXA 리딤 코드 미수록 — PC 메이플 리딤 코드 없음) | — | 공식 `maplestory.nexon.com` · 레거시 링크 0 |
| **LoL 증바람** | 패치 **26.24** · `dataChecked.date 2026-12-15`(11일 경과) · Data Dragon 16.24.1(12-23 확인) | **0** | — | 출처 7(JSON 3·HTML 7) · 공식 `lolesports.com` · 레거시 링크 0 |
| **TFT** | 패치 **19.2** · `checked 2026-12-20`(6일 경과) | **0** | — | 출처 4(JSON 1·HTML 4) · 공식 `teamfighttactics.leagueoflegends.com` · 레거시 링크 0 |
| **포켓몬 챔피언스** | 시즌 M-9 · 레귤 M-D(2026-12-02~2027-03-03 10:59) · 공식 랭크 스냅샷 2026-12-15 20:09 KST · 커뮤니티 12-15 | **1** — 미검증 1(`10M1NTRNR` · 제보만 · 2026-12-31 만료) | `10M1NTRNR` **D-5** | 출처 11(JSON 8·HTML 3) · 공식 `champions-news.pokemon-home.com` · 레거시 링크 0 |
| **아크 레이더스** | **2.11.0** · 2026-12-22 기준(4일 경과) | **0** | — | 출처 6(JSON 0·HTML 6) · 공식 `arcraiders.com`·`id.embark.games` · 레거시 링크 0 |

- **만료(37) 분리**: 원신 14 · 스타레일 11 · 명조 6 · 포켓몬 5 · 실버 팰리스 1 — 전부 `s=dead`(EXPIRED 버킷), 활성 잔존 0.
- **D-day 경고(캘린더 포함)**: 코드 — `PJ2KEBRAYSRM` D-3(warn) · `10M1NTRNR` D-5(info). 캘린더 — `g-code2` D-4 · `g-quest` D-5 · `k-code` D-5 · `k-gc` D-2. 데이터 변경 없음(경고만).
- **`source_url` 정합성**: 활성+만료 코드 77건 전부 `http(s)` URL(누락 0) · 중복 0 · 공식 상태 15건 모두 공식 도메인 출처 · 9개 허브에 `GoldMir-95/Partner`·`/Partner/` 레거시 링크 0. 4대 게임 감사 S1~S4 위반 0.
- 변동 없음: 119-A(12-25 23:00)·123-A(12-26 02:35) 대비 쿠폰 상태 변경 0 · 기준일 변경 0. 시각 경과에 따른 D-day만 1일씩 줄었습니다(PJ2KEBRAYSRM D-4→D-3, 10M1NTRNR D-6→D-5, 캘린더 4건).

---

## 4. 14일 KST 재검색률 & PII 가드레일 통합 회귀

### 4.1 실행 (`python3 -m pytest tests/116a tests/119a tests/120a tests/121a tests/122a tests/123a tests/124a tests/125a tests/115a -q`)

**442 passed · 2 skipped** (skip 2 = `tests/122a` pglast 미설치 PostgreSQL 파서 선택 검증)

| 스위트 | 결과 | 스위트 | 결과 |
|---|---|---|---|
| `tests/115a` | 106 passed | `tests/121a` | 71 passed |
| `tests/116a` | 40 passed | `tests/122a` | 64 passed · 2 skipped |
| `tests/119a` | 42 passed | `tests/123a` | 14 passed |
| `tests/120a` | 41 passed | `tests/124a` | 14 passed |
| | | `tests/125a` | 50 passed |

> 첫 실행 시 `tests/124a` 3건이 실패했습니다 — 그러나 원인은 **`source`에 커밋된 `dist/`(12-18 `d6d1e97e` 기준 추적본 · HTML 135개·sitemap 128개)가 오래된 것**이었고, `python3 scripts/build.py --clean`(HTML 162개·sitemap 155개) 후 재실행에서 **전부 통과**했습니다. CI·배포도 매번 `build.py --clean` 후 검증합니다(§5·§7).

### 4.2 경계 규칙별 검증 커버리지 (전부 PASS)

| 규칙 | 검증 테스트 (예) |
|---|---|
| 당일(0일) 재검색 제외 | `tests/120a::RetentionCohortBoundaryTests::…offset_isolation` · `tests/122a::ReportFourResearchRateTests::test_day_offsets_0_excluded_1_included_14_included_15_excluded` · `tests/116a::KstBoundarySimulationTests::test_boundary_zero_at_start_of_day` |
| `+1일 ~ +14일` 포함 · `+15일` 제외 | `tests/116a::AnalyticsSqlStaticTests::test_research_day_offset_boundary_1_to_14` · `tests/122a::…test_day_offsets_0_excluded_1_included_14_included_15_excluded` · `tests/125a` 합성 표본 |
| 관찰 미완료 브라우저 분모 제외 (`first_seen <= D-14`) | `tests/120a::RetentionCohortBoundaryTests::test_first_seen_boundary_d_minus_14_complete_vs_d_minus_13_incomplete` · `tests/122a::ReportFourResearchRateTests::test_first_seen_cutoff_d_minus_14_included_d_minus_13_and_d_excluded` · `tests/125a` |
| `is_test=true` 제외 | `tests/116a::…test_is_test_zero_event_never_enters_denominator` · `tests/122a::…test_is_test_events_do_not_set_first_seen` · `tests/122a::ReportOneDailyUvPvTests::test_window_half_open_and_is_test_excluded` |
| 이메일·전화번호·URL PII 마스킹(null 처리, 80자 제한) | `tests/116a::PiiGuardTests` 13건(`test_email_blocked`·`test_phone_domestic_and_international_blocked`·`test_url_blocked`·`test_80_char_boundary_truncates_not_none`·`test_pii_checked_before_truncation`·`test_fullwidth_digits_detected_via_nfkc` 등) · `tests/119a` PII 엣지 · `tests/122a` `test_zero_term_normalization_and_pii_masking_tokens` |
| 14일 KST 창 반열린 경계 · UTC 변환 | `tests/116a::…test_window_bounds_kst_and_utc` · `test_window_is_half_open_at_start_and_end` · `tests/125a` KPI 템플릿 경계(199/200/201 · 14.99/15.0/15.01 · null → PENDING) |
| ④ SQL 정합 (120-A ≡ 122-A) | `tests/125a::test_sql_section4_bodies_equal_when_both_merged` (병합 후 실행 → 통과) |

---

## 5. 로컬 빌드 검증

- `python3 scripts/build.py --clean` → **rc 0**
- `python3 scripts/check_build.py` → **콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0**
- `python3 tests/run_js_tests.py` → `모든 스크립트 동작 확인` rc 0
- 감사 스크립트 `--strict` 3종 모두 rc 0 · missions 검증기 3종 rc 0(§2·§3)
- `dist/**` 는 커밋하지 않음(빌드 후 되돌림) · 기존 파일 수정 0

---

## 6. 127차 전환 준비 체크포인트 (126차 보드 §4 백로그 기준)

126차 보드의 127-A는 `ananta_missions 탭 실데이터 연결 검증 · 5분 캐시/Stale 폴백 운영 로그 점검 · RLS 정책 재검증`입니다. 배포본 `1e2b9de7` 기준 준비 상태:

| 준비 항목 | 배포본 상태 | 127-A에서 할 일 |
|---|---|---|
| missions 10열 CMS | ✅ 실버 팰리스 52행 published · 10열 10/10 · 검증기·무결성 리포트 rc 0 | 유지·회귀 |
| `ananta_missions` 스키마 | ✅ 스키마 `1.0.0` · 10열+확장 8열 · 샘플 3행 `status: draft`·합성(실데이터 아님) · published만 공개 | **실 시트/실데이터 연결 검증** — 현재 실데이터 0 |
| 5분(300초) TTL 캐시 · Stale 폴백 | ✅ `scripts/cms_cache_sim.py` 테스트 통과(경계 299/300/301 · stale_cache_fallback · cold_start_upstream_failure) | **운영 로그 점검** — 정적 사이트라 운영 로그 없음 |
| Supabase RLS · 5종 리포트 SQL | ✅ `supabase/schema.sql`·`analytics_reports_5.sql` 정적 검증 · `tests/122a` 64 passed(2 skipped pglast) | **실 DB 연결 후 RLS 재검증** — 실제 Postgres 실행 미검증 |
| 14일 KST 재검색률 SQL | ✅ 120-A ④ ≡ 122-A ④(공백 정규화 완전 일치) · SQLite 시뮬레이터 경계 통과 | 실 `search_events` 데이터로 실측 |
| 1차 KPI 실측 | ⏸ `data/templates/125a-kpi-report-template.json` — `status: template_pending_live_data` · `live_report` 전부 `null` · 종합 **PENDING** (사이트 config `analytics.enabled=false` · 실 수집 전) | 첫 검색 브라우저 200 / 14일 KST 재검색률 15% 실측 채우기 |
| 코드·데이터 잔여 정리 | TFT `augFit` 경고 7건(이월) · D-3/D-5 임박 코드 2건 · 활성/만료 40/37 | 127차에서 `augFit` 정리·임박 코드 갱신 |

- 127차 문서는 12-26 04:06 KST까지 Drive에 아직 없음(최신은 126차 03:55). 127차 보드가 올라오면 이 표를 기준선으로 씁니다.
- 열린 PR 22개(전부 126차 범위 밖 구세대 — #129·#127 등, #210은 CLOSED). 126-A는 열린 PR을 건드리지 않았습니다.

---

## 7. 한계 · 미확인 · 주의

- **커밋 `dist/`는 12-18 `d6d1e97e` 기준으로 오래됨** — 배포·CI는 매번 `build.py --clean`으로 새로 빌드하므로 라이브에는 영향 없음. 다만 체크아웃 직후 `tests/124a` 등 `dist` 의존 테스트는 `build.py --clean` 전에는 실패합니다(빌드 후 전부 통과). `dist` 커밋 갱신 여부는 126-A 범위 밖(뮤즈·릴리스 담당)으로 남깁니다.
- **공식 최신 정보의 웹 재확인은 하지 않음** — 119-A(12-25 23:00)·123-A(12-26 02:35)가 공식 페이지로 확인한 기준일·패치·쿠폰 상태에서 04:10까지 데이터 변경이 없음을 감사 스크립트로 재확인했습니다(기준일·상태 diff 0). 127차 전환 전 새 패치(27.1 = 2027-01-07 KST, TFT 19.3 = 2027-01-07 KST)는 아직 없습니다.
- **실측 KPI·실 DB·실 시트 없음** — 14일 KST 재검색률·KPI·ananta_missions는 제안/시뮬레이터/합성 샘플 검증이며, 실제 Supabase·Google Sheets 연결은 127차입니다.
- **skip 2건** — `tests/122a` pglast 미설치로 PostgreSQL 파서 구문 검사 2건 skip(선택 검증 · 로컬 환경 한계).
- **`/Ko/` 404 상태** — GitHub Pages가 `404.html`을 404 상태로 내려주고 스크립트가 `/ko/`로 유도(120-C 설계 · `tests/120c` 통과). HTTP 301은 아닙니다.

---

## 8. 재현 명령

```bash
# 기준
git fetch origin source && git rev-parse origin/source   # 1e2b9de7753bf704cdb3435886089874c719a83d
git log --oneline -n 25 origin/source

# 별도 워크트리
git worktree add /workspace/work/126a-wt -b feat/126a-post-release-integrity-gate origin/source
cd /workspace/work/126a-wt

# missions
python3 scripts/validate_missions_sheet.py
python3 scripts/missions_integrity_report.py
python3 scripts/validate_ananta_missions_sheet.py

# 9대 게임 쿠폰/출처 (기준 시각 2026-12-26 04:10 KST)
python3 scripts/coupon_audit.py --as-of "2026-12-26 04:10"
python3 scripts/unverified_code_audit.py --as-of "2026-12-26 04:10"
python3 scripts/four_games_integrity_audit.py --as-of "2026-12-26 04:10"

# 빌드 선행 후 회귀
python3 scripts/build.py --clean
python3 scripts/check_build.py
python3 tests/run_js_tests.py
python3 -m pytest tests/116a tests/119a tests/120a tests/121a tests/122a tests/123a tests/124a tests/125a tests/115a -q
```

---

## 부록 — 이 PR의 파일

| 파일 | 내용 |
|---|---|
| `docs/126a-post-release-integrity-gate.md` | 이 문서(126-A 실측 리포트 · 127차 전환 체크포인트) |

- 기존 파일 수정 **0** · 코드·테스트·데이터 추가 **0** · `dist/**` 미커밋 · **병합·배포 없음**
