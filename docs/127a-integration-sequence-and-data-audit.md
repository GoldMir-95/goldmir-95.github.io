# 127-A — 열린 PR 통합 충돌 사전 검증·병합 시퀀스 · 핵심 3대 게임 실데이터 정합성 · 커밋된 `dist/` 전환 계획

- 작업: Issue #32 · 127차 지시 보드(2026-12-26 13:45 KST) 피클 담당 `127-A`
- 기준: `source` `708c247ad3f76f476188f8ddbeed1e8ec2dde6e8` (PR #237 — 12-26 2차 통합 배포본)
- **작성 중 상태 변화**: 2026-12-26 **13:56:34 KST에 사용자가 PR #243을 source에 병합**(merge commit `18944d0e`), 이어 13:56:37 KST에 **PR #242 병합**(`f0c76800`, 현재 `source` HEAD). #238~#241은 CLOSED. 이 브랜치는 `f0c76800`을 merge해 **병합 후 상태에서도 검증**했다(§1.5·§6).
- 브랜치: `docs/127a-integration-plan-and-core-data-audit`
- 측정 시각: **2026-12-26 13:45~14:15 KST** (PR #243은 13:43~13:54에 3커밋으로 늘었고 13:56에 병합됨 — 아래 값은 그 스냅샷이다)
- 범위: 문서 1 · 회귀 테스트 1(`tests/127a/test_127a_core_data_and_dist_plan.py`)만 추가. **`site/extra/tft/index.html` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` 무수정.**
- 원칙: Draft PR 까지만. **병합·운영 배포 없음.** 사용자 승인 전까지 어떤 PR도 병합하지 않는다.

---

## 0. 결과 요약

| # | 항목 | 판정 | 핵심 근거 |
|---|---|---|---|
| 1 | 열린 PR 통합 충돌 사전 검증 · 병합 시퀀스 | **확정 · ① ② 병합 완료** | `#238`·`#239`·`#240`·`#241`은 어느 순서로 하나씩 순차 병합해도 **24개 순서 전부 충돌**(0/24). 통합 PR **#243(`integ/238-241`, HEAD `67b5c32e`)** 이 4개 PR 파일 43개를 모두 포함하고 충돌 7개 파일을 해소했으며 `source`·`#242` 모두에 **충돌 0**. 안전 시퀀스: **#243 → #242 → (126-D 재배치)** — **#243·#242는 13:56:34·13:56:37 KST에 사용자가 병합**(`18944d0e` → `f0c76800`), source 배포 CI SUCCESS. 남은 일: 126-D 재배치 |
| 2 | TFT `True Damage 키아나 리롤` 로스터 신뢰도 `low` | **분석·권고** | `data/tft/meta.json`(PR #241/243) 기준 11덱 중 **qiyana 1건만 `low`**(로스터 4/8·jaccard 0.364). 45개 OP.GG 조합 전수 대조에서 가장 잘 맞는 조합이 `무법자 키아나 리롤`(차선 0.231). 허브 `#tft-data`에는 `stats_source`가 없어 **잠정(low) 표시가 화면에 없다** → 권고 A(표시 보강) 우선 |
| 2b | TFT 메타 워크플로 활성화 체크리스트 | **정리** | `docs/126a-sync-tft-meta.workflow.yml`(초안) — `workflows` 권한/웹 붙여넣기 · `workflow_dispatch mode=check` 먼저 · cron 주석 해제는 승인 후 · 결과는 Draft PR만 (§2.2) |
| 3 | LoL `dataChecked.date` 현황 | **현황 기록 (수정 없음)** | `2026-12-15` · 패치 26.24 · 11일 경과 / 임계 14일(12-30에 stale) · 다음 패치 27.1 = 2027-01-07. **오늘 날짜로 거짓 갱신하지 않음** — 최신화 필요 구간 13곳과 연쇄 수정 목록만 정리(§3.1) |
| 3b | 만료 임박(D-7) 쿠폰 D-day (as_of 2026-12-26 13:45 KST) | **재계산** | `PJ2KEBRAYSRM` **D-3**(12-29, R5 긴급) · `10M1NTRNR` **D-5**(12-31, R6·미검증 R8) · 캘린더 `g-code2` D-4 / `g-quest` D-5 / `k-code` D-5 / `k-gc` D-2 (§3.2) |
| 3c | 실버 팰리스 초성·별칭 검색 정확도 | **실측 통과** | 허브 실제 JS(quickjs)와 파이썬 포팅으로 20종 질의 일치. **`ㅅㄱㅅㅎ` → 3건** 매칭, `ㅅㄱㅌ`(기준선힌트)은 0건 → `ㅅㄱㅅㅎ` 교체는 PR #238/#243에서 반영 확인 (§3.3) |
| 4 | 커밋된 `dist/` 정리 전환 계획 | **계획 확정 (미실행)** | `source`에 `dist` 185파일 추적(마지막 dist 커밋 `d6d1e97e`, 12-18) · 클린 빌드 262파일·sitemap 155·HTML 162. 빌드 없이 `pytest tests/124a` → **3 failed**. CI는 매번 clean build라 라이브 영향 0. `.gitignore` 전환 절차·롤백·실행 시점은 §4 |
| 5 | 자동 검증 | **추가** | `tests/127a/test_127a_core_data_and_dist_plan.py` — 초성/별칭 JS·Python 대조 · D-day 계산 · 기준일 정합성 · 문서 핵심 섹션 |

---

## 1. 열린 PR 통합 충돌 사전 검증 & 안전 병합 시퀀스

### 1.1 대상 PR 현황 (2026-12-26 13:58 KST 스냅샷)

모든 PR의 base는 `source` `708c247ad3f76f476188f8ddbeed1e8ec2dde6e8`(PR #237)이다.

| PR | 브랜치 | HEAD | 상태 | CI (`Build and test` / `screenshots`) | 파일 수 |
|---|---|---|---|---|---:|
| #238 | `fix/130b-backlog-audit-and-fixes` | `93b8247b` | **CLOSED** (#243로 대체) | SUCCESS / SUCCESS | 19 |
| #239 | `feat/ux-polish-12-26` | `a029b1d4` | **CLOSED** (#243로 대체) | SUCCESS / SUCCESS | 9 |
| #240 | `feat/126b-tft-redesign` | `585ab1c7` | **CLOSED** (#243로 대체) | SUCCESS / SUCCESS | 7 |
| #241 | `feat/126a-tft-meta-pipeline-and-integrity` | `8d576524` | **CLOSED** (#243로 대체) | SUCCESS / SUCCESS | 22 |
| #242 | `test/126c-tft-e2e-and-layout-audit` | `74b7c815` | **MERGED** 13:56:37 KST · `f0c76800` | SUCCESS / SUCCESS | 2 |
| #243 | `integ/238-241` | **`67b5c32e`** | **MERGED** 13:56:34 KST · `18944d0e` | SUCCESS / SUCCESS | 47 |

> 13:58 KST 조회 시점의 상태는 병합 직전/직후 전환 중이었다(Draft → 13:56 병합 → CLOSED). 위 표는 14:15 KST 재확인 값이다. source push CI·배포: `51899689368`(#243 병합 `18944d0e`, success) · `51899695305`(#242 병합 `f0c76800`, success).

- #243 `integ/238-241`의 커밋 3개(시각 KST):
  1. `060659cc` (13:43) — `integ: PR #238·#239·#240·#241 통합 (130-B·UX·126-B TFT 리디자인·126-A 메타 파이프라인)`
  2. **`991d206b`** (13:49) — `fix(tft): [127-B] PR #240 HOLD P0 2건·보드 셀 잘림 해소` (126-C가 #240에 건 HOLD P0-1/P0-2/P2 수리, `tests/127b/test_127b_tft_hold.py` 추가)
  3. **`67b5c32e`** (13:54) — `feat(ux): [128~131-B] 3초 스캔·재방문 루프 마감 + 껍데기/UGC 설계 계약` (`docs/129b-131b-shell-and-ugc-design.md` · `site/extra/{codes,lol,silver-palace}/index.html` CSS만 · `tests/128_131b/test_128_131b.py`)
- #243은 13:43~13:54 커밋 3개 뒤 **13:56:34 KST에 source로 병합**됐고(merge commit `18944d0e`), 13:56:37 KST #242까지 병합돼 `source` HEAD는 **`f0c76800`**이다. 병합 전 13:45~13:55 시점에 로컬 `git merge-tree --write-tree`로 충돌 0을 확인했다(§1.2·§1.4).
- 참고: 126-D(`fix/126-tft-p0-polish`)는 아직 원격 브랜치/PR이 없고, 로컬 워크트리에 #240을 머지한 작업이 진행 중이다(`site/extra/tft/index.html` 수정 중 — 이 문서는 그 파일을 건드리지 않는다).

### 1.2 `git merge-tree` 충돌 매트릭스 (git 2.47.3, `--write-tree --name-only`)

| A ＼ B | #238 | #239 | #240 | #241 | #242 | #243 |
|---|---|---|---|---|---|---|
| `source 708c247a` | 충돌 0 | 충돌 0 | 충돌 0 | 충돌 0 | 충돌 0 | **충돌 0** |
| #238 `93b8247b` | — | 충돌 0 | **충돌: `CHANGELOG.md` · `HANDOFF.md`** | **충돌: `docs/123a-four-core-games-sync-and-audit.md` · `tests/run_js_tests.py`** | — | — |
| #239 `a029b1d4` | 충돌 0 | — | 충돌 0 | 충돌 0 | — | — |
| #240 `585ab1c7` | **충돌: `CHANGELOG.md` · `HANDOFF.md`** | 충돌 0 | — | **충돌: `site/extra/tft/index.html` · `tests/087b/test_hubs_087b.py` · `tests/verify_tft_m1a.py`** | 충돌 0 | — |
| #241 `8d576524` | **충돌: `docs/123a…` · `tests/run_js_tests.py`** | 충돌 0 | **충돌: `site/extra/tft/index.html` · `tests/087b…` · `tests/verify_tft_m1a.py`** | — | 충돌 0 | — |
| #243 `67b5c32e` | — | — | — | — | **충돌 0** | — |

**브리프 가정과 실측의 차이 2가지**
1. 브리프는 "#238·#239 × #240 충돌 구간(`site/extra/tft/index.html`, `CHANGELOG.md`, `HANDOFF.md`)"로 적었지만, 실측에서 **#239 × #240은 충돌 0**이다(#239는 CSS·`tool_content.py`·`lol/index.html`·`tft/index.html`의 126-B 위 소규모 패치이며 `a029b1d4` 최신 HEAD에서 충돌이 사라졌다). **`site/extra/tft/index.html` 충돌은 #240 × #241** 구간이다.
2. **#240 × #241은 테스트 2개(`tests/087b/test_hubs_087b.py`, `tests/verify_tft_m1a.py`)까지 충돌**한다(브리프에 없던 항목).

### 1.3 단독 순차 병합 — 24개 순서 전수 시뮬레이션: **0/24 성공**

`source`에서 출발해 #238·#239·#240·#241을 한 개씩 `merge-tree` 후 가상 커밋으로 이어 붙이며 24개 순열을 모두 돌린 결과 **충돌 없이 끝나는 순서가 하나도 없다**.

| 첫 병합 | 이어서 | 결과 |
|---|---|---|
| 238 → … | 240 또는 241을 붙일 때 | 240: `CHANGELOG.md`·`HANDOFF.md` / 241: `docs/123a…`·`tests/run_js_tests.py` |
| 239 → … | 238 다음 | 240: `CHANGELOG.md`·`HANDOFF.md` / 241: `docs/123a…`·`tests/run_js_tests.py` |
| 239 → 240 | 241 | `site/extra/tft/index.html`·`tests/087b…`·`tests/verify_tft_m1a.py` |
| 240 또는 241 → … | 238 | `CHANGELOG.md`·`HANDOFF.md` 또는 `docs/123a…`·`tests/run_js_tests.py` |
| 240 → 241 (또는 241 → 240) | — | `site/extra/tft/index.html`·`tests/087b…`·`tests/verify_tft_m1a.py` |

→ **#238~#241을 개별 PR로 하나씩 병합하는 계획은 불가능**하다. 반드시 통합 PR(#243)을 경유해야 한다.

### 1.4 PR #243이 #238~#241 충돌을 해소했는지 검증

#### 1.4.1 내용 완전성
- #243 변경 파일 **47개** = (#238 ∪ #239 ∪ #240 ∪ #241) 파일 **43개 전부 포함**(누락 0) + #243 고유 추가 4개(`docs/129b-131b-shell-and-ugc-design.md`, `site/extra/codes/index.html`, `tests/127b/test_127b_tft_hold.py`, `tests/128_131b/test_128_131b.py`).
- `source 708c247a` × #243 `67b5c32e` → **충돌 0**. #243 × #242 `74b7c815` → **충돌 0**. #243 → #242 순차 체인도 **충돌 0**.
- CI: #243 머리 커밋(`67b5c32e`)에서 `Build and test` **SUCCESS** · `screenshots` **SUCCESS** (Prepare/Deploy는 skipped — 작업 브랜치라 정상).

#### 1.4.2 충돌 7개 파일의 해소 방식 (실제 diff 대조)

| 파일 | 충돌 쌍 | #243의 해소 (검증 방법) |
|---|---|---|
| `docs/123a-four-core-games-sync-and-audit.md` | #238 × #241 | **양쪽을 합침**: #241의 TFT 기준일 `2026-12-26`(basis_age 0) + #238의 `augFit 5→4`·`warn 0`·findings 7건 제거. 문구도 "130-B `augFit` 정리 + 126-A TFT 2026-12-26 동기화 통합 후 스냅샷 재생성"으로 통일 |
| `tests/run_js_tests.py` | #238 × #241 (그리고 #240의 `024a` 재작성) | `045-C apps.json` 기대값을 **tft `2026-12-26`(#241) + arc-raiders `2026-12-22`(#238)** 동시 반영. `run_lol_tft_item_names_024a`는 #240의 126-B 구조(`deck-wrap`/`dk-expand`/3슬롯 33개)로 교체 |
| `CHANGELOG.md` | #238 × #240 | #243 항목 1개 + **#238 항목 + #240 항목을 모두 유지** |
| `HANDOFF.md` | #238 × #240 | 위와 같이 #243 + #238 + #240 항목 모두 유지 |
| `site/extra/tft/index.html` | #240 × #241 | **#240 리디자인 구조 유지 + #241 데이터/무결성 반영 + #239의 TFT 소패치 + #127-B P0 수리**: TFT 전용 유닛 `TFT_ONLY`(스미치 `DA_Smeech19`·알룬·코부코) 라우팅, `stats.win` 1등 열, 유닛 `cost`, `onerror` `parentNode` null 가드(#127-B P0-1), 라이트 테마 대비 수정(#127-B P0-2) |
| `tests/087b/test_hubs_087b.py` | #240 × #241 | #240이 지운 087-B 구 TFT 히어로 검사를 제거하고, #241의 `TFT_ONLY`·`KR · 2026-12-26 확인`·`19.2 메타 집계(2026-12-26 확인)` 단언을 추가한 통합본 |
| `tests/verify_tft_m1a.py` | #240 × #241 | `patch.checked 2026-12-26` · `2026-12-26 확인 · 분석 보드 4,272,632개` · `stats.games` = `[\d,]+판`(#241) + #240 슬림 헤드 문구 |
| `data/apps.json` · `data/patch-pipeline.json` · `data/tool-pages.json` | (#238·#241 동시 수정) | 243에서 tft `2026-12-26` / lol `2026-12-15`(#238) / arc-raiders `2026-12-22`(#238), patch-pipeline tft `checked_at 2026-12-26` 동시 반영 확인 |

→ **결론: PR #243은 #238~#241의 충돌을 모두 해소했고, 그 결과가 #243 HEAD에 들어 있다.**

#### 1.4.3 PR #243 검토 메모 (13:56 병합 완료 — 아래는 병합 전 기록)
- `docs/126a-sync-tft-meta.workflow.yml`은 **초안 그대로 `docs/`에만** 있고 `.github/workflows/`에 설치되지 않았다(cron 주석). #243 본문에도 그렇게 적혀 있음.
- #243 본문("실브라우저 360/390/1280 미검증")은 #242(126-C E2E)와 #127-B 수리로 상당 부분 보완됐다. 다만 **#242의 리포트(`docs/126c-tft-e2e-verification-report.md`)는 통합 전 #240 단독 HEAD 기준**이므로, 병합 뒤 #243 상태에서 E2E를 한 번 더 돌리는 것이 안전하다(§1.7).
- #243은 `CHANGELOG.md`·`HANDOFF.md`를 수정한 유일한 PR이다 — 다른 작업 브랜치에서 이 두 파일을 동시에 수정하면 또 충돌한다(127-A인 이 PR은 수정하지 않음).

### 1.5 확정 병합 시퀀스 — ① ②는 13:56 KST 사용자 병합 완료 (`source f0c76800`), 남은 단계는 ③

> **실행 결과 (2026-12-26 13:56:34 / 13:56:37 KST, 사용자 미르)**: ① #243 → merge commit `18944d0e` ✅ ② #242 → merge commit `f0c76800` ✅ ④ #238~#241 CLOSED ✅ · source push CI·deploy run `51899689368`·`51899695305` **success** ✅. 이 브랜치는 `f0c76800`을 merge해 병합 후 상태에서 build/check/JS/`pytest tests/127a` **전부 통과**(§6). **남은 단계: ③ 126-D(`fix/126-tft-p0-polish`)를 `f0c76800` 위에 재배치**.

초기 계획(참고 — 결정 근거):

```
[선행] 상태 재확인 (10분 자동 감시 또는 수동)
  - gh pr view 243/242 ... → head SHA · CI Build and test/screenshots SUCCESS · base=source
  - git fetch origin && git merge-tree --write-tree 708c247a origin/integ/238-241  → rc 0
  - source HEAD가 708c247a(또는 #243이 이미 통합한 커밋)인지 확인
        │
        ▼
[1] PR #243 (integ/238-241) 을 source 로 merge commit (squash 아님 — PR #238~#241 이력 보존)
    · 승인 형태: 12-24 16:07 · 12-25 20:46 통합 승인 때와 같은 "통합 병합·운영 배포" 명시 승인
    · 병합 후 CI: source push → build-and-test → prepare-pages → deploy (기존 deploy-pages.yml)
        │
        ▼
[2] PR #242 (test/126c-tft-e2e-and-layout-audit) 를 재확인 후 merge (테스트·리포트 2파일, 충돌 0)
    · #243 병합 뒤 source 기준으로 merge-tree rc 0 재확인 후 병합
        │
        ▼
[3] 126-D (fix/126-tft-p0-polish) 는 #243 머지 결과에 rebase/재적용 후 별도 PR 로 올린다
    · 실측: 로컬 126-D 브랜치 3fbf2ef1 은 source 와는 충돌 0 이지만 #243 과는
      CHANGELOG.md · HANDOFF.md · site/extra/tft/index.html · tests/087b · tests/126b_tft_redesign ·
      tests/verify_tft_m1a 6개 파일 충돌 — #243 병합 뒤에는 수동 해소 필수(자동 병합 금지)
        │
        ▼
[4] PR #238 · #239 · #240 · #241 은 #243 에 포함돼 대체됐으므로 close (superseded by #243 안내 댓글)
    · close 는 merge 가 아니다 — GitHub 웹에서 사람이 닫는다(127-A 실행 범위 밖)
```

- **금지**: #238~#241을 개별 병합하는 것(§1.3 0/24), #243 병합 없이 #240/#241 중 하나만 먼저 넣는 것(둘 다 충돌), #243 remote 브랜치에 새 커밋이 쌓이는 중에 고정 SHA 없이 병합하는 것.
- 병합 직전에 **#243 HEAD SHA를 이 문서의 `67b5c32e`와 대조**하고, 달라졌으면 §1.2 매트릭스의 해당 줄을 다시 돌린다.

### 1.6 충돌 해소 가이드 (통합 PR #243을 쓸 수 없을 때의 수동 폴백)

`source`에 #243을 merge commit으로 넣는 대신, 임시 통합 브랜치를 직접 만드는 경우:

```bash
git checkout -b integ/127a-manual 708c247ad3f76f476188f8ddbeed1e8ec2dde6e8
git merge --no-ff fix/130b-backlog-audit-and-fixes            # #238 — 깨끗
git merge --no-ff test/126c-tft-e2e-and-layout-audit          # #242 — 깨끗 (테스트만)
git merge --no-ff feat/ux-polish-12-26                        # #239 — 깨끗
git merge --no-ff feat/126b-tft-redesign                      # #240 — CHANGELOG.md·HANDOFF.md 충돌
#  → 두 파일 모두 "위에 #238 항목, 아래에 #240 항목"으로 합친다(§1.4.2 그대로)
git merge --no-ff feat/126a-tft-meta-pipeline-and-integrity   # #241 — 5개 파일 충돌
#  → docs/123a… : #241 기준일 12-26 + #238 augFit 4·warn 0 합치기
#  → tests/run_js_tests.py : tft 2026-12-26 + arc-raiders 2026-12-22, 024a 는 #240 구조 유지
#  → site/extra/tft/index.html : #240 리디자인 유지 + #241 TFT_ONLY·stats.win·cost / #127-B P0 가드
#  → tests/087b·tests/verify_tft_m1a : #240이 지운 구 구조 검사 제거 + #241 단언
python3 scripts/build.py --clean && python3 scripts/check_build.py && python3 tests/run_js_tests.py
python3 -m pytest tests/126a tests/126b_tft_redesign tests/126c tests/123a tests/128a tests/087b tests/127b tests/128_131b -q
```

- 위 폴백은 #243과 같은 결과를 손으로 만드는 것이므로 **권장하지 않는다**(#243이 이미 CI 초록불).
- #243의 `060659cc`·`991d206b`·`67b5c32e`를 cherry-pick 하는 방법도 `67b5c32e`가 `site/extra/{codes,lol,silver-palace}/index.html`·`docs/129b…`를 건드리므로 `git cherry-pick 060659cc 991d206b 67b5c32e` 로 통합 결과 자체를 가져오는 편이 안전하다.

### 1.7 병합 후 잔여 체크리스트

- [x] #243 HEAD·CI 확인(`67b5c32e`, `Build and test`·`screenshots` SUCCESS) → **MERGED `18944d0e`**
- [x] `source` × #243 merge-tree rc 0 → 병합 후 `f0c76800`에서 build·check_build(오류 0 경고 0)·run_js_tests·`pytest tests/127a` 78 passed 확인
- [x] #242 병합(126-C E2E가 source에 포함) — `f0c76800`
- [x] #238~#241 CLOSED
- [ ] **126-D(`fix/126-tft-p0-polish`)를 `f0c76800` 위에 재배치** — #243과 `CHANGELOG.md`·`HANDOFF.md`·`site/extra/tft/index.html`·`tests/087b…`·`tests/126b_tft_redesign…`·`tests/verify_tft_m1a.py` 6파일 충돌(실측). 자동 병합 금지, 수동 해소 후 Draft PR
- [ ] #242 리포트(`docs/126c-tft-e2e-verification-report.md`)는 통합 전 #240 단독 기준 — 병합된 `source`에서 E2E 재실행으로 최종 확인(권장)
- [ ] TFT 워크플로 초안이 `.github/workflows/`에 들어가지 않았는지 확인 (`git ls-files .github/workflows` — `auto-refresh.yml`·`deploy-pages.yml`·`pr-screenshots.yml` 3개만)
- [ ] `data/tft/meta.json`의 `audit.unverified`(qiyana low) 화면 표시 공백 — §2.1 권고 A 검토(별도 PR)
- [ ] 후속(별도 PR·사용자 승인): dist 전환(§4) · TFT 워크플로 설치(§2.2)

---

## 2. TFT 실데이터 정합성 (PR #241·#243 `data/tft/meta.json` 기준)

### 2.1 로스터 신뢰도 `low` — `True Damage 키아나 리롤`

#### 2.1.1 데이터 근거 (`data/tft/meta.json` @ PR #243 `67b5c32e`)

- 파일 메타: `patch_version 19.2` · `augment_patch 19.1` · `updated_at 2026-12-26T13:20:08+09:00` · `opgg.patch_label 19.2b` · `opgg.analyzed_boards 4,272,632` · `comps_parsed 45` · `games_sum 3,737,181`.
- 덱 11개 중 매칭 신뢰도(`stats_source.match.confidence`) 분포: **high 10 · low 1(qiyana)**.

| 덱 id | 이름 | 매칭 OP.GG 조합 | 로스터 겹침 | jaccard | 신뢰도 |
|---|---|---|---|---:|---|
| ashe | 전쟁기계 애쉬 리롤 | 전쟁기계 애쉬 리롤 | 8/8 | 1.000 | high |
| jhin | 클래식 진 | 클래식 진 빠른 레벨업 | 8/8 | 0.889 | high |
| kayle | 케일 패스트 8 | 신속타격대 케일 빠른 레벨업 | 9/9 | 1.000 | high |
| **qiyana** | **True Damage 키아나 리롤** | **무법자 키아나 리롤** | **4/8** | **0.364** | **low** |
| morde | 펜타킬 모데카이저 패스트 8 | 펜타킬 케일 빠른 레벨업 | 8/9 | 0.800 | high |
| draven | 일류 비트 드레이븐 리롤 | 일류 비트 드레이븐/카이사 리롤 | 7/7 | 1.000 | high |
| jax | 잭스 슬로우 롤 | 경호대 잭스 리롤 | 8/8 | 1.000 | high |
| viego | 학살자 비에고 리롤 | 학살자 비에고 리롤 | 7/8 | 0.875 | high |
| malzahar | 신동 말자하 | 신동 말자하 리롤 | 7/7 | 1.000 | high |
| ahri | 아리 패스트 8 | 안무가 아리 빠른 레벨업 | 8/8 | 1.000 | high |
| vayne | 베인 패스트 8 | 전쟁기계 베인 빠른 레벨업 | 8/8 | 0.889 | high |

- 신뢰도 규칙(`scripts/sync_tft_meta.py` `confidence_of`): `jaccard ≥ 0.75` & 캐리 포함 → high · `≥ 0.5` → medium · 캐리만 포함 → **low** · 그 외 none. 매칭은 (신뢰도 → jaccard → 겹침 → 게임 수) 순.
- qiyana의 `stats_source.match` = `{roster_overlap: "4/8", jaccard: 0.364, carry_first: true, confidence: "low", provisional: true}`.
- `audit.unverified`에 기록된 문구: "qiyana: OP.GG '무법자 키아나 리롤' 와 로스터 4/8 일치(jaccard 0.364) — 신뢰도 low, OP.GG 수치를 잠정 적용. 로컬 보드는 별도 변형이며 사람 판단 필요".
- 허브 `guide.verification`(PR #241): "주의: OP.GG 현재 '무법자 키아나' 보드(그라가스·이블린·그레이브즈·에코·크산테·케넨)와 로컬 True Damage 보드가 다름. 로컬은 True Damage 변형으로 유지하고 교체 여부는 부모 판단 필요. 배치 pos는 로컬 기존값으로 출처 미확인 추정(posEstimated=true)."

#### 2.1.2 왜 `low`인가 — 로스터 차이 (사실만)

| 구분 | 로컬 `True Damage 키아나 리롤` (허브) | OP.GG `무법자 키아나 리롤` |
|---|---|---|
| 유닛 8곳(로컬) / 7곳(OP.GG) | 키아나 · 나서스 · 사미라 · 브라움 · 에코 · 드레이븐 · 케넨 · 그레이브즈 | 키아나 · 그라가스 · 이블린 · 그레이브즈 · 에코 · 크산테 · 케넨 |
| 공통 (4) | 키아나 · 그레이브즈 · 에코 · 케넨 | 〃 |
| 로컬만 (4) | 나서스 · 사미라 · 브라움 · 드레이븐 | — |
| OP.GG만 (3) | — | 그라가스 · 이블린 · 크산테 |
| 캐리 | 키아나 (3성) | 키아나 (3성) |
| 키아나 아이템 | 정의의 손길 · 밤의 끝자락 · 정의의 손길 | 정의의 손길 · 밤의 끝자락 · 죽음의 검 |
| 3성 표기 | 키아나·나서스·사미라 | 키아나·그라가스·이블린 |
| 트레이트(표기) | True Damage · 무법자 · 일류 비트 · 전쟁기계 · 경호대 | 2 경호대 · 1 HEARTSTEEL · 2 전쟁기계 · 5 K/DA · 3 무법자 · 3 True Damage |

- OP.GG 45개 조합 **전수 대조**(로컬 8유닛 기준 jaccard 상위): ① `무법자 키아나 리롤` 0.364(4/8) ② `무법자 그레이브즈 빠른 레벨업` 0.231(3/8, avg 5.03) ③ 이하 0.154 이하(2/8). → **qiyana를 대체할 더 맞는 OP.GG 조합은 45개 안에 없다.**
- 따라서 `low`는 매칭 알고리즘 오류가 아니라 **로컬 덱이 OP.GG 집계 보드와 별개의 편집 변형**이라는 뜻이다. `stats`(평균 4.22 · 순방률 55.83% · 1등 13.31% · 픽률 0.49% · 260,326판)는 전부 OP.GG `무법자 키아나 리롤`의 공개 값이며 `provisional: true`로만 표시된다.

#### 2.1.3 화면 노출 점검 (중요한 공백)

- `site/extra/tft/index.html`(PR #243 HEAD) 안에 `stats_source` · `provisional` · `confidence` 문자열이 **0건**이다(허브 `#tft-data`는 `stats_source`를 싣지 않고, 렌더 코드도 잠정 표시를 그리지 않는다).
- 즉 **지금 허브는 qiyana의 OP.GG 수치(4.22 · 55.8% · 13.31%)를 다른 10덱과 똑같은 모양으로 보여준다.** `guide.verification`의 주의 문구도 상세 모달의 `verification` 필드에 있는지 렌더 여부는 #243 코드 기준으로만 확인 가능하다(별도 수정 금지 범위).

#### 2.1.4 권고 (수치 창작 없음 · 택일은 사용자/부모 판단)

| 안 | 내용 | 장점 | 단점·비용 | 판정 |
|---|---|---|---|---|
| **A (권고·최소)** | 로컬 로스터는 그대로 두고, **허브에 `provisional`/`low` 표시 1줄**을 추가(예: 상세 모달·행 각주에 "OP.GG '무법자 키아나 리롤'과 로스터 4/8 일치 — 수치는 잠정"). `#tft-data`에 `statsSource` 또는 `provisional: true`를 싣는 한 줄 수정 | 날조 0 · 기존 로컬 변형 보존 · 사용자가 다른 10덱과 같은 신뢰로 오해하지 않음 | `site/extra/tft/index.html` 수정(126-D·#243과 충돌 → #243 병합 뒤 별도 PR) | **권장** |
| B | 로컬 덱을 OP.GG `무법자 키아나 리롤` 로스터·아이템·트레이트로 **교체** (나서스·사미라·브라움·드레이븐 → 그라가스·이블린·크산테, 키아나 3템의 정의의 손길×2 → 죽음의 검) | 신뢰도 high · 통계와 보드가 일치 | 로컬 전략 편집글(`early`/`plan`/`note`/`augs`·배치 4×7·`boardTip`) 전면 재집필 필요 — 사람 판단 | **보류(사용자 결정)** |
| C | `sync_tft_meta.py`의 `override_id`로 `무법자 키아나 리롤` ID(`4852cfb894cbd33aa7a0de965c9e15fd`)를 명시 고정(`confidence: manual`) | 다음 동기화에도 매칭이 흔들리지 않음 | low 라는 사실 자체는 남음 · A/B와 병행 | B를 고를 때 함께 |

- **하지 말아야 할 것**: qiyana 통계만 지우거나(다른 덱은 OP.GG 값) 다른 조합의 수치로 바꿔 넣기, 19.1 증강 등급을 19.2로 임의 갱신(출처 없음 — `augment_patch 19.1` 유지).
- 권고안 A를 실행할 때의 문구 예(사실만): "이 덱의 OP.GG 통계는 '무법자 키아나 리롤' 조합 기준입니다(로스터 4/8 일치, 잠정)." — 새 숫자 없음.

### 2.2 `docs/126a-sync-tft-meta.workflow.yml` 운영 활성화 체크리스트

초안은 `.github/workflows/sync-tft-meta.yml`로 **설치하지 않은 상태**다(연결된 GitHub App에 `workflows` 권한이 없어 push 거절). 설치·활성화는 사용자 승인 사항이며 아래 순서로만 진행한다.

**0) 사전 조건**
- [ ] PR #243(또는 #241 단독이 아닌 통합본)가 `source`에 병합돼 `scripts/sync_tft_meta.py` · `data/tft/*` · `tests/126a` 가 `source`에 존재
- [ ] 사용자 승인: "(a) 워크플로 설치(웹 붙여넣기) (b) 수동 1회 테스트 (c) cron 스케줄 승인" 세 가지를 각각 구분해 받는다
- [ ] `.github/workflows/deploy-pages.yml`은 `source` push에만 배포 — 새 워크플로가 만드는 `auto/tft-meta-*` 브랜치는 배포와 무관함을 확인

**1) 설치 (사람 1회 — GitHub 웹)**
- [ ] GitHub 웹에서 `source` 기준 `.github/workflows/sync-tft-meta.yml` 새 파일 생성 → `docs/126a-sync-tft-meta.workflow.yml` **전문 그대로**(맨 위 설치 메모 주석 포함) 붙여넣고 commit
- [ ] 설치 후 `docs/126a-sync-tft-meta.workflow.yml` 삭제는 별도 정리 커밋(선택)
- [ ] grep 확인: `schedule:` 줄이 아직 주석(`#  schedule:` / `#    - cron:`)인지, `permissions:` 최상위 `contents: read` · check job `contents: read` · sync job `contents: write` + `pull-requests: write` 인지
- [ ] 파일의 `gh pr create --draft --base source` · `git add` 목록에 `dist` 가 없는지 다시 확인

**2) 수동 테스트 — 먼저 읽기 전용 `check`**
- [ ] Actions → `Sync TFT meta (draft PR only)` → Run workflow → `mode=check`
- [ ] 초록불 확인: `sync_tft_meta.py --check` · `pytest tests/126a` · `--offline --json` 3스텝. **아무 파일도 바뀌지 않아야 한다**

**3) 수동 테스트 — `sync` 1회**
- [ ] `mode=sync` 실행. 파이프라인: `--write --update-hub` → `--audit-links --write` → `--check` → `build.py --clean` · `check_build.py` · `run_js_tests.py` · `pytest tests/126a tests/123a tests/128a` → 변경 있으면 `auto/tft-meta-<UTC>` 브랜치 + **Draft PR**
- [ ] 결과 확인: (a) 변경이 없으면 "TFT 메타 변경 없음" 안내만 (b) 변경이 있으면 Draft PR 1건 — **자동 병합·배포 없음** (c) `data/tft/sources/*` 캐시 갱신 여부 (d) PR 본문 JSON에 `match_confidence`(qiyana low 여부)
- [ ] `data/tft/meta.json` 의 qiyana `confidence`가 `low`로 유지되는지(수치가 바뀌면 §2.1 검토 재개)
- [ ] OP.GG 구조 변경으로 `comps_parsed` 가 급감(예: 0~5)하면 실패로 취급 — 수집기 점검(날조·덮어쓰기 방지: 매칭 실패 시 기존 값 보존 + `win_rate: null`)

**4) cron 활성화 (사용자 승인 후에만)**
- [ ] 승인받은 주기를 적는다(초안: 하루 4회 `"0 21,3,9,15 * * *"` = 06:00/12:00/18:00/00:00 KST)
- [ ] 주석 해제 커밋(사람) → Actions 탭에서 다음 정각 실행 1회 관찰 → Draft PR 생성 여부·중복 방지(`concurrency: sync-tft-meta`) 확인
- [ ] 이 워크플로는 **Draft PR만 만든다** — 운영 반영은 항상 사람이 검토·병합. 토큰 소모를 아끼려면 cron 대신 `workflow_dispatch`만 두는 것도 선택지

**5) 롤백**
- [ ] 워크플로 중지: Actions에서 Disable workflow (또는 cron 줄 다시 주석)
- [ ] 설치 자체 취소: `.github/workflows/sync-tft-meta.yml` 삭제 커밋
- [ ] 자동 PR이 잘못했으면 Draft PR close + `auto/tft-meta-*` 브랜치 삭제(병합 전이므로 `source`·라이브 무영향)

---

## 3. LoL 증바람 · 실버 팰리스 · 쿠폰 정합성

### 3.1 LoL `dataChecked.date` 현황과 최신화 필요 구간 · 연쇄 영향

**현황 (2026-12-26 13:45 KST 기준)**

| 항목 | 값 | 비고 |
|---|---|---|
| `site/extra/lol/index.html` `#lol-data.dataChecked.date` | **2026-12-15** | 데이터 대조 기준일 |
| `dataChecked.patch` / `version` | 26.24 / Data Dragon 16.24.1 | `patch-pipeline.json` 과 일치 |
| 경과 | **11일** (임계 `stale_after_days 14`) | **2026-12-30에 15일 → PM4 stale 경고** |
| 다음 패치 | 27.1 · `2027-01-07` (KST) | `next_patch_at`, 공식 일정 기준 |
| `data/patch-pipeline.json` `games.lol.checked_at` | 2026-12-15 | 허브와 일치(PM2 통과) |
| `data/apps.json` `lol.updated` | **2026-12-20** (기준선) → #238/#243에서 **2026-12-15** | 기준선에서 PM1 warn 1건 |
| 123-A 재확인(2026-12-26 02:35 KST) | 패치·증강·DDragon **변동 없음** | 실제 재확인일은 12-26이지만 데이터 내용은 12-15 대조본과 동일 |

**판정 — 날짜를 오늘(12-26)로 바꾸지 않는다.** `dataChecked.date`는 "이 데이터를 공식·집계 자료와 대조한 날"이다. 12-26 열람에서도 패치 26.24 · DDragon 16.24.1 · 증강 83종이 같았으므로 **12-15 기준은 여전히 유효**하며, 데이터를 새로 대조하지 않은 채 날짜만 12-26으로 올리면 거짓 표기가 된다(111-A가 TFT에서 세운 "덱 집계일을 오늘로 바꾸지 않는다" 규칙과 동일). 123-A의 "12-26으로 올리자" 제안은 **보류 유지**가 맞다.

**최신화가 실제로 필요해지는 구간 (우선순위 순)**

| # | 구간 | 현재 | 갱신 조건 |
|---|---|---|---|
| 1 | `#lol-data.dataChecked.date` (JSON) | 2026-12-15 | 패치 27.1(2027-01-07 KST) 반영 또는 공식·집계 자료 재대조 후 |
| 2 | 탭바 메타 `KR · 2026-12-15 확인` | 12-15 | 1과 같은 날 |
| 3 | 데이터 각주 `데이터 확인 <b>2026-12-15</b> · 패치 26.24` | 12-15 | 1·2와 동시 |
| 4 | 증강 FAQ 문구 `확인 2026-12-15` | 12-15 | 1~3과 동시 |
| 5 | LCK 섹션 `플레이오프 6팀 · 확인 2026-12-15` · `데이터 기준일 2026-12-15 확인 스냅샷` · `기준일 2026-12-15 스냅샷` | 12-15 | **LCK 순위 스냅샷을 새로 확인한 날**(12-26 열람 아님 — 재확인 필요) |
| 6 | JS `var DATA_DATE = META.date \|\| '2026-12-15'` 폴백 | 12-15 | 1과 동시(폴백 상수) |
| 7 | 각주 `Data Dragon 16.24.1(2026-12-23 최신 버전 확인)` | 12-23 확인 | DDragon 재확인일(별개 날짜) |
| 8 | `data/patch-pipeline.json` `lol.checked_at`(및 `version`·`next_patch_at`·`source_url`) | 12-15 / 26.24 | 패치 반영 시 |
| 9 | `data/apps.json` `lol.updated` | 12-20 → **#238/#243에서 12-15로 일치** | 통합 후 자동 정합 |
| 10 | 테스트 `tests/099a/test_099a_seo_data.py` (`hub_checked == dataChecked.date == "2026-12-15"`) | 고정값 | 1과 동시 |
| 11 | 테스트 `tests/123a/test_123a_four_games_sync.py` (`dataChecked.date == "2026-12-15"`, `dates{"lol": "2026-12-15", …}`) | 고정값 | 1과 동시 |
| 12 | 테스트 `tests/128a/test_128a_arc_and_patch_pipeline.py` (`g["lol"]["checked_at"] == "2026-12-15"`, snapshot) | 고정값 | 8과 동시 |
| 13 | 문서 스냅샷 `docs/123a…`(basis_date lol)·`docs/128a…`(hub_checked_at lol 2026-12-15)·`docs/099a-next-seo-data.md`(hub_checked) | 12-15 | 감사 스크립트 `--md`/`--json` 재생성 |

- **연쇄 수정 파일 13곳** 중 실코드·데이터는 8곳(허브 HTML 6구간 + `patch-pipeline.json` + `apps.json`), 테스트 3파일, 문서 3파일.
- **트리거**: ① **2027-01-07 27.1 패치** 반영(패치 번호·증강 변경이 생기면 데이터 자체가 바뀜 — 이때 한 번에 갱신) ② 그 전에 **2026-12-30 stale 경고**가 보이면 12-26처럼 "공식 패치 노트·집계 자료 재대조 → 변동 없음이면 날짜 유지 + 재확인일 메모"로 처리.
- **하지 않을 것**: `dataChecked.date`·본문 날짜만 오늘로 바꾸기 / LCK 순위를 재확인하지 않고 날짜 갱신 / `stale_after_days` 를 늘려 경고 끄기.

### 3.2 만료 임박(D-7) 쿠폰 D-day 재계산 — `as_of 2026-12-26 13:45 KST`

실행: `python3 scripts/coupon_audit.py --as-of "2026-12-26 13:45" --json` → **error 0 · warn 30 · info 0**.
D-day = (만료일 `YYYY-MM-DD` − 기준일 `2026-12-26`) 일수. `expireDate`가 날짜만이면 그날 00:00이 아니라 "그날 안"으로 보고 일(day) 차이로 센다(1일 = D-1).

| 규칙 | 게임 | 코드/일정 | 만료(SSOT) | **D-day** | 상태 | 비고 |
|---|---|---|---|---:|---|---|
| **R5** (D-3 이내) | 원신 | **`PJ2KEBRAYSRM`** | 2026-12-29 | **D-3** | `official` · 원석 60 | 긴급. 일부 추적기는 12-30 표기(캘린더 `g-code2`는 D-4) |
| **R6** (D-4~D-7) | 포켓몬 챔피언스 | **`10M1NTRNR`** | 2026-12-31 | **D-5** | `reported`(미검증) · 퀵 쿠폰 100장 | R8 미검증에도 동시에 잡힘 |
| C1 | 원신 | 캘린더 `g-code2` — `PJ2KEBRAYSRM` 만료 | 2026-12-30 | **D-4** | 캘린더 일정 | SSOT와 1일 차(기존 노트 명시) |
| C1 | 원신 | 캘린더 `g-quest` — 7.3 Discord Quest | 2026-12-31 00:59 KST | **D-5** | 개인별 코드 | PC 15분 플레이 |
| C1 | 포켓몬 | 캘린더 `k-code` — `10M1NTRNR` 만료 | 2026-12-31 | **D-5** | 캘린더 일정 | SSOT와 일치 |
| C1 | 포켓몬 | 캘린더 `k-gc` — 글로벌 챌린지 개최 | 2026-12-28 10:59 KST | **D-2** | 대회 종료 | 12-25 11:00 시작 |

- 그 외 warn 24건은 R7 판정 갈림 6종 · R8 미검증 17종(R6의 `10M1NTRNR` 포함) — **만료일 변동 없음**. 경과 코드가 활성 목록에 남은 R3 error는 0.
- 다음 재점검 트리거: `PJ2KEBRAYSRM` 12-29(D-3 → D-0), `10M1NTRNR` 12-31, `g-quest` 12-31 00:59. 날짜가 지나면 R3(만료 잔존)로 강등 누락을 바로 잡는다.
- **변경 없음**: 이번 127-A는 쿠폰 SSOT(`site/static/js/nexa-shared-data.js`)·캘린더를 수정하지 않았다(원신·포켓몬 데이터 재검증은 별도 항목).

### 3.3 실버 팰리스 초성·별칭 실사용 검색 정확도 (허브 JS quickjs + Python 포팅 대조)

- 방법: `site/extra/silver-palace/index.html`의 실제 `CHOSEONG`·`isChoseongQuery`·`getPublishedMissions`·`searchMissions` 를 quickjs 로 그대로 실행하고, `tests/115a` 의 파이썬 포팅(`search_py`)과 결과가 같은지 비교. 데이터는 `data/game-data/silver-palace/missions.json` **52행 전부 published**.
- 대표 질의 20종(초성 12 + 키워드·화면문구 8) 결과 — 모두 JS ↔ Python **완전 일치**, 기대 임무가 **최소 rank(1~3)에 있음**:

| 질의 | 분류 | 결과(상위) | 건수 |
|---|---|---|---:|
| **`ㅅㄱㅅㅎ`** | 초성(힌트 후보) | `boss-thought-experiment-10`(2) · `thought-experiment-basics`(2) · `boss-savage-enforcer`(3) | **3** |
| `ㅅㄱㅌ` | 초성(기준선 힌트 — 오타) | — | **0** |
| `ㅅㄷㄹㄹ` | 초성 | `boss-cinderella`(2) | 1 |
| `ㅋㅅㅌㅂㄹㄹ` | 초성 | `boss-rex`(2) · `constabulary-safe`(3) | 2 |
| `ㄱㄹㄱㅁㅁ` | 초성 | `constabulary-safe`(3) | 1 |
| `ㅅㄱㅍㅇ` | 초성 | `case-file-clues`(3) | 1 |
| `ㅇㅂㅁㅇ` | 초성 | `the-peak-airship`(2) | 1 |
| `ㅈㅇㄷ` | 초성 | `resurrection-mystery`(2) | 1 |
| `ㅁㄷㅇ` | 초성 | `lockbox-early-four`(3) | 1 |
| `ㄱㄹㅌ` | 초성 | `boss-glutton`(2) | 1 |
| `ㅍㄹㄹㄱ` | 초성 | `the-peak-airship`(2) · `boss-vita-et-mors`(2) · `story-18-scenes`(2) | 3 |
| `ㅁㅎㄱ` | 초성 | `boss-soulless-knight`(2) · `boss-thought-experiment-10`(2) | 2 |
| `ㅂㅁㅂㅎ` | 초성 | `constabulary-safe`(2) · `safe-code-index`(3) | 2 |
| `사고 실험` | 키워드 | `boss-thought-experiment-10`(2) · `thought-experiment-basics`(2) · `boss-savage-enforcer`(3) | 3 |
| `생각 실험` | 별칭 | `boss-thought-experiment-10`(3) · `thought-experiment-basics`(3) | 2 |
| `금고` | 키워드 | `constabulary-safe`(2) · `safe-code-index`(2) 외 5 | 7 |
| `렉스` | 키워드 | `boss-rex`(2) · `boss-trio`(2) | 2 |
| `신데렐라` | 키워드 | `boss-cinderella`(2) | 1 |
| `글러튼` | 키워드 | `boss-glutton`(2) | 1 |
| `리프트웨이` | 키워드 | `silvernia-movement`(2) | 1 |
| `무혼 경` | 키워드 | `boss-soulless-knight`(2) · `boss-thought-experiment-10`(2) | 2 |
| `프롤로그` | 키워드 | `the-peak-airship`(2) · `boss-vita-et-mors`(2) · `story-18-scenes`(2) | 3 |
| `퀄리티` | 0건 예시 | — | 0 |

- **기준선(`708c247a`)의 힌트 `<kbd>ㅅㄱㅌ</kbd>`는 0건**이다(실사용자가 힌트를 따라 치면 아무것도 안 나옴). **PR #238 → #243에서 `<kbd>ㅅㄱㅅㅎ</kbd>`로 교체된 것을 #243 HEAD에서 확인**했다 — ㅅㄱㅅㅎ은 위 표처럼 3건 매칭(사고 실험 2건 + 별칭 `사고 실험 4번`).
- 이 문서를 올리는 브랜치는 기준선(`708c247a`)이므로 힌트 수정은 #243 병합에 실린다 — 127-A는 파일을 건드리지 않는다.
- 회귀 테스트: `tests/127a/test_127a_core_data_and_dist_plan.py` 가 위 표의 질의(초성 포함 20종 이상)를 **quickjs + Python** 양쪽으로 검사한다.

---

## 4. 커밋된 `dist/` 정리 전환 계획 (실행 없음 · 계획만)

### 4.1 현황과 원인

| 항목 | 값 |
|---|---|
| `source` 추적 `dist/` 파일 | **185개** (마지막 dist 커밋 `d6d1e97e`, 2026-12-18 `Release home, MY, coupon and game hub fixes (#37)`) |
| `build.py --clean` 직후 | **262파일** · HTML **162** · sitemap **155 URL** |
| 커밋된 dist(기준선) | HTML **135** · sitemap **128 URL** |
| 증상 | 빌드 없이 체크아웃한 `source 708c247a`에서 `pytest tests/124a` → **3 failed** (`test_related_tools_and_internal_links` · `test_sitemap_unique_published_only_and_complete` · `test_canonical_noindex_hreflang_and_jsonld_in_html`), 11 passed |
| 라이브 영향 | **0** — `.github/workflows/deploy-pages.yml` `build-and-test`가 매 실행마다 `python3 scripts/build.py --clean` 후 `check_build.py` · `run_js_tests.py` → `prepare-pages`·`deploy` |
| 문서 충돌 | `HANDOFF.md` "dist/ 커밋 금지(빌드 산출물)" vs `README.md` 86행 "dist/ 저장소에 커밋한다" vs `.gitignore` 주석 "배포 결과물 dist/ 는 커밋합니다" (`dist/**/*.map` 만 제외) |
| `main` | dist 배포본 겸 복구용으로 별도 유지 — **이 정리 작업은 `source`에만 적용** |

원인: 12-18 이후 `dist`를 다시 커밋하지 않는 규칙(빌드 산출물)이 생겼지만 **추적 해제(`git rm --cached`)와 `.gitignore` 등록을 하지 않아**, 저장소에는 낡은 12-18 dist가 남아 있고 방문자·테스트가 그걸 읽는다.

### 4.2 전환 절차 (권장안 A — 별도 PR `chore/dist-untrack`, 사용자 승인 후)

**선행 조건**
- [ ] #243 · #242 병합 완료(열린 PR 중 `dist/**`를 수정하는 PR이 0인지 확인 — `gh pr list` 후 각 PR 파일에 `dist/` 없음)
- [ ] `source` 최신 HEAD에서 `build.py --clean` · `check_build.py` · `run_js_tests.py` · 전체 pytest 초록불(127-A·130-B 기준선 실패 테스트 수정 반영 후)
- [ ] 사용자 승인(이력 185파일 삭제 diff 발생 — 12-24 통합 승인 때처럼 별도 승인 권장)

**단계**
```bash
git checkout -b chore/dist-untrack source

# 1) 추적만 해제 (작업 디렉터리의 dist/ 파일은 남는다)
git rm -r --cached dist

# 2) .gitignore 등록 + 주석 정정
#    기존:  # 배포 결과물 dist/ 는 커밋합니다 (호스팅 빌드 없이 업로드하기 위해).
#           # 로컬 미리보기 캐시만 제외:
#           dist/**/*.map
#    변경:  # dist/ 는 빌드 산출물(build.py --clean 이 생성) — 커밋하지 않는다(CI가 clean build 후 배포).
#           dist/
#    (dist/**/*.map 줄은 dist/ 로 대체)

# 3) README.md 86행 · HANDOFF.md 문구를 "dist/ 는 빌드 산출물, 커밋하지 않음(CI가 clean build)"으로 통일
#    (127-A·130-B 는 CHANGELOG/HANDOFF 를 건드리지 않았으므로 #243 병합 뒤 수정)

# 4) dist/ 에 의존하는 테스트의 전제 정리
#    · tests/124a: SITEMAP/ROBOTS 가 없으면 DIST_READY=False 로 skip (이미 존재)
#      → 추적 해제 후 신선한 체크아웃에는 dist/ 가 아예 없으므로 build.py --clean 전에는 자동 skip 된다
#    · CI: deploy-pages.yml build-and-test 는 dist 생성 뒤 실행(변경 불필요)
#    · 로컬 문서: HANDOFF 검증 절차 첫 줄에 "pytest 전 python3 scripts/build.py --clean" 명시

git add .gitignore README.md HANDOFF.md   # (필요 시 테스트·문서)
git commit -m "chore(dist): source 에서 빌드 산출물 dist/ 추적 해제 · .gitignore 등록 · README/HANDOFF 통일"
```

**검증**
- [ ] `git status --short` 에 `dist/` 185개 삭제(D) 만 보이고, `dist/` 파일이 작업 트리에 여전히 있는지(`ls dist | head`)
- [ ] `git check-ignore -v dist/index.html` 이 `.gitignore` 규칙을 출력
- [ ] 깨끗한 클론(또는 `git worktree`)에서 `python3 scripts/build.py --clean` → `check_build.py` → `run_js_tests.py` → `pytest tests/124a tests/099a tests/115a tests/126a` 통과
- [ ] 클린 클론에서 빌드 없이 `pytest tests/124a` → 3 failed 대신 **skip**(`dist/ not built; run python3 scripts/build.py --clean first`)
- [ ] `gh run view` 로 PR CI `Build and test` · `screenshots` 초록불
- [ ] `git ls-tree -r --name-only origin/source dist | wc -l` → 0

### 4.3 CI / GitHub Pages 영향 (근거: `.github/workflows/deploy-pages.yml`)

- `build-and-test`: `actions/checkout` → `build.py --clean` → `check_build.py` → `run_js_tests.py` → 산출물 검증. **저장소의 `dist/`를 쓰지 않고 매번 새로 만든다** → 추적 해제해도 동일.
- `prepare-pages`: `build-and-test` 뒤 Pages 아티팩트 업로드(방금 빌드한 `dist/` 사용) → 동일.
- `deploy`: `source` push·`workflow_dispatch` 에서만 실행. 작업 브랜치(`docs/**`·`chore/**`)는 build-and-test만 → 동일.
- `main` 브랜치의 dist 배포본은 그대로(복구용) — 이 작업은 `source`만.
- `pr-screenshots.yml` / `auto-refresh.yml` 이 `dist/` 산출물을 커밋/의존하는지 사전에 grep 확인 필요(`git ls-files .github/workflows`).

### 4.4 롤백

- 병합 전: PR close + 브랜치 삭제.
- 병합 후 이상(예: CI가 dist를 기대하던 잡에서 실패): **`git revert <merge/commit>`** 한 번으로 추적 상태와 `.gitignore` 가 원복된다(이력 185파일과 12-18 스냅샷은 그대로 남아 있음). 또는 `git checkout <직전SHA> -- dist` 로 복원.
- `main` 은 손대지 않으므로 라이브 배포본 롤백과 무관.

### 4.5 실행 시점 · 대안

- **시점**: #243·#242 병합 및 배포 확인 뒤, 별도 PR. 126-D(작업 중)와 파일 충돌 없음(dist 미수정).
- **대안 B(가드만, 최소)**: 추적은 두고 `tests/124a` 의 `DIST_READY` 에 "sitemap URL 수 < 소스 URL 수" 신선도 조건을 추가해 낡은 dist면 skip + 원인 안내.
- **대안 C(문서만)**: README 86행을 HANDOFF와 통일 + HANDOFF에 "테스트 전 `build.py --clean`(커밋된 dist는 12-18 기준으로 낡음)" 명시.
- 권장: **A → (A가 늦어지면 C 먼저)**. 127-A는 어느 것도 실행하지 않는다.

---

## 5. 자동 검증 테스트 — `tests/127a/test_127a_core_data_and_dist_plan.py`

| 검사 | 내용 |
|---|---|
| 실버 팰리스 초성·별칭 | 질의 20종 이상(초성 `ㅅㄱㅅㅎ` 포함)을 **quickjs(허브 실제 JS)** 와 파이썬 포팅으로 각각 실행 → 결과 일치 · 기대 slug 최소 rank · `ㅅㄱㅅㅎ` 3건 / `ㅅㄱㅌ` 0건 |
| D-7 쿠폰 D-day | SSOT(`nexa-shared-data.js`)에서 `PJ2KEBRAYSRM`(12-29)·`10M1NTRNR`(12-31) 만료일을 읽어 **2026-12-26 기준 D-3 / D-5** 재계산(경계값 공식 포함) + `coupon_audit.py --as-of "2026-12-26 13:45" --json` 에서 R5·R6·R8 판정 확인 |
| LoL/TFT 기준일 정합성 | LoL `dataChecked.date == patch-pipeline.lol.checked_at == 2026-12-15` · patch `26.24` · `stale_after_days 14` · `next_patch_at 2027-01-07`; TFT `patch.checked == patch-pipeline.tft.checked_at == apps.json tft.updated`; `apps.json` lol/arc-raiders 불일치는 통합(#238/#243) 전 알려진 기준선 값(12-20)만 허용 |
| 문서 | `docs/127a-integration-sequence-and-data-audit.md` 핵심 섹션(§1~§4) · PR #243 최신 커밋 `991d206`·`67b5c32` · 병합 시퀀스 · `ㅅㄱㅅㅎ` · `PJ2KEBRAYSRM` D-3 · `dist/` 절차·롤백 존재 |

---

## 6. 변경 파일 · 검증 결과

| 파일 | 내용 |
|---|---|
| `docs/127a-integration-sequence-and-data-audit.md` | 신규 — 이 문서 |
| `tests/127a/test_127a_core_data_and_dist_plan.py` | 신규 — 자동 검증 |
| `dist/**` | 미커밋(로컬 검증용 빌드만) · `site/extra/tft/index.html`·`CHANGELOG.md`·`HANDOFF.md` 무수정 |

로컬 검증(브랜치 = `708c247a` + `f0c76800`(#243·#242 병합 후 source) merge):

| 명령 | 결과 |
|---|---|
| `python3 scripts/build.py --clean` | ✅ |
| `python3 scripts/check_build.py` | ✅ 오류 0 · 경고 0 (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | ✅ 모든 스크립트 동작 확인 |
| `python3 -m pytest tests/127a/` | ✅ **78 passed** (기준선 77 passed·1 skipped → 병합 후 `data/tft/meta.json` 조건부 테스트 활성) |
| 병합 후 상태 점검 | `#243` 병합본에서 `data/apps.json` lol 12-15·tft 12-26·arc 12-22, `data/tft/meta.json` qiyana low 1건, 실버 팰리스 힌트 `ㅅㄱㅅㅎ` 확인 |

로컬 검증 결과는 PR 본문 · Issue #32 완료 보고에 같은 값으로 적는다.

## 7. 한계

- PR #243은 13:43~13:54 KST에 커밋 3개가 쌓인 뒤 **13:56:34 KST에 병합**됐다(source `18944d0e` → `f0c76800`) — 이 문서의 13:45~13:58 KST 값은 스냅샷이며, 병합 뒤 상태는 §1.5·§6에서 별도로 확인했다.
- LoL 공식 패치 노트·LCK 순위·쿠폰 출처의 웹 재열람은 이번에 하지 않았다(123-A 02:35 KST 확인과 130-B 05:45 KST 확인을 인용). 데이터 변경 없음이 전제이며, 변동이 보이면 §3.1 표를 기준으로 연쇄 갱신한다.
- TFT `data/tft/meta.json`·`docs/126a-*`·`site/extra/{tft,lol,silver-palace}` 최신 값은 **PR #243 HEAD 기준**으로 읽었고, 병합 후 `f0c76800`에서도 같음을 확인했다(기준선 `708c247a`에는 없었음).
- `dist/` 전환은 계획만 세웠고 실행하지 않았다.
