# 185~187-B 최종 게이트 — 병합 전 B측 점검 (문서·테스트만, 병합·배포 없음)

작성 기준: 2026-12-27, 로컬 실측. 실제 병합·배포는 하지 않았다.
185~187-C 최종 GO 판정의 B측 입력 자료다.

## 1. 대상과 기준점

- 184-A 최소 병합 순서(11건): #314 → #316 → #319 → #321 → #318 → #320 → #324 → #326 → #327 → #328 → #311
- 이 문서는 첫 건 **PR #314(B 통합 브랜치)** 의 델타를 고정한다.
  - 기준(base): 운영 `source` = `d6fb7c82` (챔피언 상세 페이지 배포)
  - 헤드(head): `feat/164-169b` = `f4f0bd8e` (164~181-B 통합, source보다 20커밋 앞, 뒤처진 커밋 0)
  - merge-base = `d6fb7c82` 자체 → **#314 단독으로는 source와 텍스트 충돌 없음**(fast-forward 가능 구간).
    충돌은 뒤이은 10건이 같은 파일을 건드릴 때 생긴다(§3).
  - 델타 규모: **94파일** (추가 40 · 수정 54), +4,045 / −450줄. `dist/` 변경 0건(빌드 산출물 미포함 확인).
- 주의: PR #314 헤드가 `f4f0bd8e` 이후로 움직였으면 §2 목록을
  `git diff --name-status <source>...<PR헤드>` 로 다시 뽑아 이 문서를 갱신한 뒤 게이트를 통과시킨다.
  `tests/185_187b/` 정합성 테스트가 고정 SHA 기준 목록 일치를 강제한다.

## 2. PR #314 델타 파일 목록 (94건, `git diff --name-status d6fb7c82...f4f0bd8e`)

- `M` `CHANGELOG.md`
- `M` `data/game-data/silver-palace/district-time-clues.json`
- `M` `data/guides/lol-aram-mayhem-augment-guide.json`
- `M` `data/lol/daily-honey-champs.json`
- `M` `data/lol/synergy-counter-meta.json`
- `M` `data/tft/meta.json`
- `M` `data/tool-pages.json`
- `M` `docs/099a-next-seo-data.md`
- `M` `docs/100a-next-seo-data.md`
- `A` `docs/164-165b.md`
- `A` `docs/166-167b.md`
- `A` `docs/168-169b.md`
- `A` `docs/170-171b.md`
- `A` `docs/172b.md`
- `A` `docs/173-174b.md`
- `A` `docs/175-176b.md`
- `A` `docs/177b-bundle1-hold.md`
- `A` `docs/178b-genre-freshness.md`
- `M` `scripts/build.py`
- `M` `scripts/tool_content.py`
- `M` `site/extra/ananta/index.html`
- `M` `site/extra/arc-raiders/index.html`
- `M` `site/extra/feed/index.html`
- `M` `site/extra/genshin/index.html`
- `M` `site/extra/lol/index.html`
- `M` `site/extra/my/index.html`
- `M` `site/extra/pokemon/index.html`
- `M` `site/extra/silver-palace/index.html`
- `M` `site/extra/starrail/index.html`
- `M` `site/extra/sts2/index.html`
- `M` `site/extra/tft/index.html`
- `M` `site/extra/wuwa/index.html`
- `M` `site/static/css/nexa-132b.css`
- `A` `site/static/css/nexa-164-165b.css`
- `A` `site/static/css/nexa-166-167b.css`
- `A` `site/static/css/nexa-168-169b.css`
- `A` `site/static/css/nexa-170-171b.css`
- `A` `site/static/css/nexa-172b.css`
- `A` `site/static/css/nexa-173-174b.css`
- `A` `site/static/css/nexa-175-176b.css`
- `M` `site/static/js/app.js`
- `M` `site/static/js/chrome.js`
- `M` `site/static/js/lol-solo.js`
- `M` `site/static/js/nexa-132b.js`
- `A` `site/static/js/nexa-164-165b.js`
- `A` `site/static/js/nexa-166-167b.js`
- `A` `site/static/js/nexa-168-169b.js`
- `A` `site/static/js/nexa-170-171b.js`
- `A` `site/static/js/nexa-172b.js`
- `A` `site/static/js/nexa-173-174b.js`
- `A` `site/static/js/nexa-175-176b.js`
- `M` `site/static/js/tool-pages.js`
- `M` `site/templates/base.html`
- `M` `tests/037e/e2e_037e.py`
- `M` `tests/037e/verify_priority_my_037e.py`
- `M` `tests/067/test_aram_067b.py`
- `M` `tests/067/test_aug_067e.py`
- `M` `tests/067/test_lol_detail_067a.py`
- `M` `tests/067/test_roster_067d.py`
- `M` `tests/067/test_solo_067c.py`
- `M` `tests/068a/test_lol_detail_068a.py`
- `M` `tests/068b/test_lol_tier_068b.py`
- `M` `tests/068d/test_aram_068d.py`
- `M` `tests/069/test_arc_pokemon_ux_069c.py`
- `M` `tests/070b/test_lol_tft_070b.py`
- `M` `tests/071b/test_lol_tft_071b.py`
- `M` `tests/072b/test_lol_tft_072b.py`
- `M` `tests/073b/test_lol_tft_073b.py`
- `M` `tests/073c/test_arc_pokemon_ux_073c.py`
- `M` `tests/074b/test_lol_mayhem_074b.py`
- `M` `tests/074c/test_lol_team_lab_074c.py`
- `M` `tests/099a/test_099a_seo_data.py`
- `M` `tests/100a/test_100a_seo_data.py`
- `M` `tests/149a_meta/test_149a_meta_deltas.py`
- `M` `tests/154a/test_154a_meta_pipeline.py`
- `A` `tests/164b/test_164b_patch_digest_ui.py`
- `A` `tests/165b/test_165b_counters_builds_ui.py`
- `A` `tests/166b/test_166b.py`
- `A` `tests/167b/test_167b.py`
- `A` `tests/168b/test_168b.py`
- `A` `tests/169b/test_169b.py`
- `A` `tests/170b/test_170b.py`
- `A` `tests/171b/test_171b.py`
- `A` `tests/172b/test_172b_onboarding.py`
- `A` `tests/173b/test_173b_dimensions.py`
- `A` `tests/174b/test_174b_freshness.py`
- `A` `tests/175-176b/test_175_176b.py`
- `A` `tests/177b/test_177b_hold_cls_og.py`
- `A` `tests/178b/test_178b_genre_freshness.py`
- `A` `tests/179b/test_179b_home_cls_preflight.py`
- `A` `tests/180b/test_180b_growth_zero_ai.py`
- `A` `tests/181b/test_181b_subhub_cls_flags.py`
- `M` `tests/lol_solo/test_lol_solo.py`
- `M` `tests/m1e/test_lol_m1e.py`

구성 요약: site/extra 허브 12 · site/static 20(신규 CSS/JS 14) · templates/base.html 1 ·
scripts 2(build.py·tool_content.py) · data 6 · docs 11 · tests 41 · CHANGELOG 1.

## 3. 충돌 예상 지점 (후속 10건 병합 시)

위험도 순. 원칙: 어느 쪽도 통째로 버리지 말고, 마커(§4)가 양쪽 다 살아남았는지로 판정한다.

| # | 파일 | 왜 겹치나 | 해소 기준 |
|---|---|---|---|
| 1 | `site/extra/lol/index.html` (+152/−150) | B측 최대 수정. 롤 통계·상세·티어를 건드리는 후속 PR과 거의 확실히 겹침 | 챔피언 상세 진입·티어순/승률순 정렬(source 기능) + B측 카드/CLS 예약 동시 유지. 포지션별 인원 0명·통계 빈칸 재발 검사 필수 |
| 2 | `site/extra/tft/index.html` (+59/−55) | TFT 덱·메타 후속 작업과 겹침 | 덱 가이드·증바람 통합 유지, '과거 덱 티어표'류 낡은 표기 부활 금지 |
| 3 | `site/templates/base.html` | 전 페이지 공통. B측이 CSS/JS 6쌍(168~175b)을 링크로 추가 — 후속 PR도 자산 링크를 같은 자리에 추가하기 쉬움 | 링크 중복·순서 확인. `nexa-168-169b`~`nexa-175-176b` css/js 각 1회씩, `?v={{BUILD_ID}}` 유지 |
| 4 | `scripts/build.py` (+56/−0) | `VIDEO_GAME_GENRES`(178-B)와 매니페스트 훅(168-B) 추가 지점이 후속 빌드 변경과 인접 | genre 매핑·`video_game_genre()`·`build_data_manifest` 훅(없으면 건너뜀) 유지. 빌드 후 JSON-LD genre 실재 확인 |
| 5 | `site/extra/pokemon/index.html`, `site/extra/arc-raiders/index.html` | 181-B CLS `:empty` 예약이 몰려 있음. 서브허브 후속 수정과 겹침 | §4 CLS 마커 문자열 그대로 유지. 예약 삭제 = CLS 재발(0.72/0.54 실측) |
| 6 | `site/static/js/chrome.js`, `app.js`, `lol-solo.js`, `nexa-132b.js`, `tool-pages.js` | 공통 JS. 173-B 분석 차원(device_class·game_slug)이 chrome.js에 삽입됨 | 차원 주입·SAFE_KEYS 유지, 동의/DNT 게이트 우회 금지 |
| 7 | `data/tft/meta.json`, `data/lol/daily-honey-champs.json`, `data/lol/synergy-counter-meta.json`, `data/tool-pages.json` | 시간 민감 데이터. 자동 갱신 PR이 같은 파일을 최신값으로 덮을 수 있음 | **항상 더 최신 verified_at 쪽 채택.** B측 값으로 되돌리면 데이터 후퇴 |
| 8 | `CHANGELOG.md` (+8) | 모든 PR이 같은 위치에 항목 추가 | 양쪽 항목 모두 보존(순서만 정리) |
| 9 | 기존 tests 수정 24건(037e·067·068·069·070b~074c·099a·100a·149a·154a·lol_solo·m1e) | 후속 PR이 같은 테스트의 기대값을 또 바꿀 수 있음 | 테스트를 약화시켜 통과시키지 말 것. 기대값 충돌 시 실제 화면 기준으로 재판정 |
| 10 | `site/extra/` 나머지 8개 허브(ananta·feed·genshin·my·silver-palace·starrail·sts2·wuwa) | 177~180-B CLS·표기 정리가 산재 | 허브별 후속 PR과 겹치면 마커·예약 유지 확인 |

충돌 없음이 기대되는 구간: 신규 파일 40건(docs 9 · CSS/JS 14 · tests 17)은
후속 PR이 같은 경로를 새로 만들지 않는 한 그대로 들어간다.

## 4. 배포 후 확인 체크리스트 (운영 마커)

병합 11건 완료 → `source` push → Actions 배포 성공 확인 **후** 아래를 운영에서 직접 확인한다.
200 응답만으로 완료 판정 금지. 캐시버스터 `?v=<build_id>` 로 새 빌드인지 먼저 고정한다.

### 4.1 배포 자체
- [ ] Actions `deploy-pages` 워크플로 성공(build-and-test → prepare-pages → deploy 전부)
- [ ] `https://goldmir-95.github.io/ko/` 200, HTML의 `?v=` build_id가 배포 커밋 빌드와 일치
- [ ] 라이브 HTML md5 = 로컬 `dist/ko/index.html` (같은 커밋 빌드 기준)

### 4.2 B측 마커 (하나라도 없으면 #314 반영 실패로 판정)
- [ ] 홈 HTML에 `nexa-168-169b.css`·`nexa-170-171b.css`·`nexa-172b.css`·`nexa-173-174b.css`·`nexa-175-176b.css` 링크 각 1회
- [ ] 홈 HTML에 `nexa-168-169b.js`·`nexa-170-171b.js`·`nexa-172b.js`·`nexa-173-174b.js`·`nexa-175-176b.js` 스크립트 각 1회
- [ ] `/pokemon/` 소스에 `#arena:empty{min-height:72px}` 존재 (181-B CLS 예약)
- [ ] `/arc-raiders/` 소스에 `#wrows:empty { min-height: 4162px; }` 존재 (181-B CLS 예약)
- [ ] `chrome.js`에 `device_class`·`game_slug` 차원 코드 존재 (173-B)
- [ ] 게임 페이지 JSON-LD에 `"genre"` 존재 — 예: lol `MOBA`, ananta `어반 오픈 월드 RPG` (178-B)
- [ ] 신규 방문 홈에서 온보딩 체크리스트 카드 노출, 기존 유저(즐겨찾기≥1·방문≥3)에겐 미노출 (172-B)
- [ ] 통합검색 0건 시 대안 제안 노출, AI 티·경쟁 브랜드 전면 표기 없음 (175·180-B)

### 4.3 회귀·품질
- [ ] 롤: 포지션별 챔피언 수 0명 없음, 통계 열 빈칸 없음, 챔피언 클릭→상세 페이지 진입
- [ ] TFT: 덱 티어 최신 데이터, 증강도감이 증바람 안에 통합(별도 탭 없음)
- [ ] 390px·1280px 가로 스크롤 없음(`scrollWidth === clientWidth`), 콘솔 에러 0, 깨진 이미지 0
- [ ] 홈·포켓몬·ARC CLS 재측정 — 181-C 실측(pokemon 0.7193·arc 0.5431) 대비 개선 확인
- [ ] 로컬 게이트 재실행: `build.py --clean` → `check_build.py` 오류 0·경고 0 → JS 테스트 통과

## 5. 롤백 방법

1. **기본(권장)**: 문제 커밋을 `git revert <병합커밋>` 으로 되돌려 `source`에 push.
   force push 금지. Actions가 다시 빌드·검사·배포한다. 11건 중 특정 건만 문제면 그 건만 revert.
2. **#314만 되돌릴 때**: revert 대상은 #314 병합 커밋 1건. 단 후속 10건이 §3 파일에
   얹혀 있으면 revert 충돌이 나므로, 충돌 해소 시 후속 기능(마커)을 살리고 B측 마커만 제거한다.
3. **긴급 legacy 복구**: Settings → Pages → Source를 `Deploy from a branch` → `main`(`5ca217a`)/`(root)` 로
   전환하면 아카이브 콘텐츠로 즉시 복귀. Pages 설정 변경은 사용자만 수행한다.
   복구 후에는 Actions 모드로 되돌리는 절차를 별도로 밟아야 한다(방치 금지).
4. **롤백 확인**: `/ko/` 200 + §4.2 마커가 의도한 상태(제거/유지)인지 + build_id 변경 확인.
   롤백 사유·커밋·시각을 CHANGELOG/HANDOFF에 기록한다.

## 6. 게이트 판정 입력 (B측)

- GO 조건: §2 목록이 실제 PR #314 헤드와 일치 + §3 해소 기준 합의 + §4 체크리스트 담당 확정.
- NO-GO 조건: PR 헤드 이동으로 델타 불일치, §4.2 마커를 확인할 수 없는 병합 결과,
  데이터 파일(§3-7)이 구버전으로 후퇴하는 병합.
- 이 문서 자체는 병합·배포 승인이 아니다. 최종 GO는 185~187-C 판정을 따른다.
