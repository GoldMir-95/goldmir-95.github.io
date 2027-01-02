# 266-A — `sts2` 허브 공식 출처 재확인·확인일 갱신 + CI 신선도 경고 해소

- 작성: 2027-01-02 KST · 브랜치 `feat/266a-sts2-refresh` · 기준선 `origin/source` `8627e583eb109d5ed0ae2034416c11ea8db4d3da` (PR #448 `258-B`)
- 범위: 마스터 실행 지시서 272차 `266-A` Queue 1 — `check_build.py` 신선도 경고 1건(`sts2 허브가 22일째 미갱신(updated 2026-12-11)`)으로 GitHub Actions `Build and test` 가 exit 1 → GitHub Pages 배포 skipped 상태를 공식 출처 재확인으로 해소.
- 금지 영역 무수정: `site/static/css/nexa-chrome.css` · `site/extra/{ko,lol,arc-raiders,maplestory,wuwa,codes,tft}/index.html` · `site/static/js/tierq-211b-tft.js` · `site/static/css/tierq-257b-tft.css` · `site/static/css/tierq-259b-*` · `tests/259b/**` · `site/static/js/nexa-shared-data.js` · `site/extra/calendar/index.html` · `.github/workflows/**` · `dist/**`(커밋 0) · `BUGS.md` · `CHANGELOG.md` · `HANDOFF.md`.

## 1. 공식 출처 재확인 결과 (2027-01-02 12:10–12:15 KST)

| 확인 항목 | 결과 | 출처 |
| --- | --- | --- |
| 최신 공개 베타 패치 | **v0.115.0 · 2026-12-11** (변동 없음) | [Steam 뉴스 `Beta Patch Notes - v0.115.0`](https://store.steampowered.com/news/app/2868840/view/737064457493021249) (게시 2026-12-10 19:58 EST / 2026-12-11 UTC) |
| 최신 정식(메인) 패치 | **v0.111.1 · 2026-11-17** `Major Update #3` (변동 없음) | [Steam 뉴스 허브](https://store.steampowered.com/news/app/2868840) · [v0.111.1 공지](https://store.steampowered.com/news/app/2868840/view/708914425087656392) |
| 최신 공지 | `The Neowsletter - December 2026` (2026-12-23 02:07 UTC / 12-24 KST) — **추가 패치 없음**, 개발팀 연말 휴가 중 | [Steam 뉴스 `The Neowsletter - December 2026`](https://store.steampowered.com/news/app/2868840/view/737064457493022192) |
| v0.115.0 이후 새 패치·핫픽스 | **없음** — Steam 뉴스 API(`ISteamNews/GetNewsForApp`, appid 2868840) 최신 12건에서 공식 패치 공지는 2026-12-11 `v0.115.0` 이 마지막 | `https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=2868840&count=12` (2027-01-02 조회) |
| 사이트 자동 감지 | `auto_refresh.py --dry-run` → `sts2: Steam 최신 뉴스에 새 버전 표기 없음 ("The Neowsletter - December 2026")` · `DETECTIONS=3 ACTIONABLE=0` | 로컬 실행 2027-01-02 12:14 KST |
| 교차 확인(비공식) | 최신 패치 v0.115.0(2026-12-11), 다음 패치는 휴가 후로 추정(1월 8일 또는 15일 — **비공식 추정**) | [tierspire patch notes (updated Jan 1, 2027)](https://tierspire.com/slay-the-spire-2/patch-notes/) · [rankedboost (2027-01-01 갱신)](https://rankedboost.com/slay-the-spire-2/patch-notes/) · [Flex Games Wiki Update Schedule](https://flex.shunshu-labo.org/en/sts2_app/update-schedule/) |

**판정**: 공식 패치·버전 변동 0건(정식 v0.111.1 · 베타 v0.115.0 유지, 더 풀·Blitz·Dread 베타 전용 유지). 패치 내용·타임라인·카드 데이터·티어는 그대로 보존하고, 재확인한 날짜 표기만 `2027-01-02` 로 최신화했다. 다음 패치 날짜는 공식 공지가 없어 **쓰지 않았다**(외부 추정은 비공식이라 페이지에 미반영).

## 2. 변경 내역

| 파일 | 변경 | 비고 |
| --- | --- | --- |
| `data/apps.json` | `apps.sts2.updated` `2026-12-11` → **`2027-01-02`** | `check_build.py` 신선도 기준일(21일 초과 경고 해소) · sitemap `/sts2/` lastmod·JSON-LD `dateModified` 재료 |
| `site/extra/sts2/index.html` | 확인 날짜 6곳 `2026-12-15` → **`2027-01-02`**: 탭바 메타(`KR · 2027-01-02 · EA`) · `버전별 차이` 확인일 · "2027-01-02 기준 베타 전용" · FAQ "2027-01-02 기준 공개 베타에서만" · `패치 기록` 확인일 · `st-data.meta.checked` | 실제 재확인한 버전·베타 전용 여부만 |
| `site/extra/sts2/index.html` | `패치 기록` aside `다음` 행: `공지 없음 — v0.115.0이 연휴 전 마지막 정기 패치(핫픽스 제외)` → `공지 없음 — v0.115.0(12-11) 이후 추가 패치 없음 · 개발팀 연말 휴가 중(12월 뉴스레터)` | 12월 뉴스레터 공식 문구(연말 휴가) 반영 |
| `docs/100a-next-seo-data.md` | `sts2` `data_meta.hub_checked`·`hub_source`·`rules.fool_beta`·FAQ 2곳의 기준일을 2027-01-02 로 동기화 | 100-A 문서 ↔ 허브 `st-data.meta` 일치 유지 |
| `tests/100a/test_100a_seo_data.py` | `sts2-card-character-tier: 허브 meta · data_meta 일치` 기대값 `checked 2027-01-02` 로 갱신 | 266-A 재확인 근거 주석 |
| `docs/266a-sts2-refresh-and-ci-recovery.md` | 신규(이 문서) | 근거·변경 기록 |

**정직성 — 그대로 둔 `2026-12-15` 2곳(재확인하지 않은 스냅샷 값)**
- `스팀 평가`: "최근 30일 리뷰 28,635개 중 89% 긍정, 영어 리뷰 86,219개 중 93% 긍정(**2026-12-15 상점 표시**)" — 상점 리뷰 스냅샷은 오늘 다시 조회하지 않아 날짜·수치 유지.
- 푸터: "STS2.GG 카드 데이터(**2026-12-15 확인**)" — 카드 원문 대조는 오늘 재수행하지 않아 유지.

## 3. 검증 결과 (2027-01-02, `feat/266a-sts2-refresh`)

| 검증 | 명령 | 결과 |
| --- | --- | --- |
| 빌드 | `TZ=UTC python3 scripts/build.py --clean` | **rc 0** |
| 빌드 검사 | `TZ=UTC python3 scripts/check_build.py` | **rc 0** · `콘텐츠 페이지 123개 · HTML 162개 · 오류 0 · 경고 0` (기준선 `오류 0 · 경고 1`) |
| 자동 갱신 드라이런 | `python3 scripts/auto_refresh.py --dry-run` | **rc 0** · `CHANGED=0 MOVED=0 DETECTIONS=3 ACTIONABLE=0 WARNINGS=0 URGENT=0 NEEDS_REVIEW=0 FINGERPRINT=none` |
| 이미지 | `python3 tests/verify_images.py` | **rc 0** · `허브 15종 · 외부 이미지 호스트 1종 · 대표 이미지 18장 · 오류 0 · 경고 0` |
| JS 테스트 | `python3 -W error tests/run_js_tests.py` | **rc 0** · `모든 스크립트 동작 확인` |
| 동결 파일 해시 | `sha256sum site/static/js/nexa-shared-data.js` | `f42837a6b47fa2a998791883c2e93dda354418afa0d1098af59966eeb1a968b1` **불변** |
| 빌드 산출물 | `dist/sitemap.xml` · `dist/sts2/index.html` | `/sts2/` lastmod `2027-01-02` · `dateModified` `2027-01-02` · `데이터 갱신일 2027-01-02` |
| pytest | `tests/264a 257a 257b 259a 260a 262a 235b 140d 101b 102b 140a` | 109 passed · 6 skipped · **1 failed = `tests/140d::test_b1_my_today_height_reserved_before_first_render`** (기준선 `8627e583` 에서도 동일 실패 · PR #449 가 265-A 와 함께 수정) |
| 스크립트 검사 | `tests/100a/test_100a_seo_data.py` | **453 passed · 0 failed** (`hub_checked 2027-01-02` 정합) |
| 스크립트 검사 | `tests/066e/test_hub_ux_066e.py` | 65 passed · 0 failed |
| 스크립트 검사 | `tests/079/test_ux_polish_079.py` | 60 passed · 1 failed = `codes: details text distinguishes 사용 완료 vs 만료됨` (기준선에서도 실패 · PR #449 가 수정) |
| 스크립트 검사 | `tests/048/test_auto_refresh.py` | 14 passed · 2 failed (`real data future demotes dated codes` · `cli reports moved`) — 기준선에서도 동일 실패(261-A 쿠폰 만료 이동으로 픽스처 기대값 노후) |

**기준선 대조(worktree `origin/source` `8627e583`, 빌드 없음)**: `140d` 1 failed · `048` 2 failed · `079` 실패 — 위 3건은 266-A 변경과 무관한 기존 실패이며 PR #449 가 079·140d 를 함께 고친다.

## 4. 다음 단계(Queue 2)

`sts2` 갱신 PR(`feat/266a-sts2-refresh`)을 먼저 `source` 에 병합해 `source` CI 를 초록으로 만들고, 이어서 PR #449 (`265-A`, `feat/265a-tft-refresh-feed-ssot-and-ops`)를 `source` 기준으로 갱신·Ready 전환 후 CI ALL GREEN 확인 → 병합 → Actions/Cloudflare Pages/Vercel 3곳 실배포·라이브 실측.
