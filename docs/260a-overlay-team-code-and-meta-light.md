# 260-A — 오버레이 팀 코드 복사 UI · 모바일 경량 메타 · `--update-hub` SSOT 재적용 순서

- 작성: 2027-01-01 KST · 착수 `origin/source` `935e3fc4` (PR #441 병합 후 · 265차 마스터 지시서)
- 브랜치: `feat/260a-overlay-team-code-ui-and-meta-light`
- 범위: `overlay-app/ui/{index.html,overlay.css,overlay.js}` · `scripts/build.py` · `scripts/sync_tft_meta.py` · `docs/257a-tftacademy-ssot-contract.md` §4 · `tests/260a/`
- 금지 파일 무수정: `site/static/css/nexa-chrome.css` · `site/extra/tft/index.html` · `site/static/js/tierq-211b-tft.js` · `site/static/js/nexa-shared-data.js`(sha256 `f42837a6…` 불변) · `.github/workflows/**` · `dist/**`(커밋 0) · `BUGS.md`/`CHANGELOG.md`/`HANDOFF.md`

## 1. 오버레이 팀 코드 복사 UI (260-A #1-a)

`/api/overlay/v1/tft`(오버레이 번들)의 `data.decks[].team_code` 를 소비하는 1클릭 복사 UI 를 `overlay-app/ui` 에 추가했다.

- **TFT 패널 안 `#team-code-wrap`** — 기본 `hidden`. 덱 목록(`#team-codes`)에 덱 이름·티어·코드·"복사" 버튼을 그린다.
- **소비 방식**: 자동 요청·폴링 없음(146-B/152-B 저사양 원칙 유지).
  - 데스크톱 셸이 `window.__NEXO_PROTO__.applyTftPayload(bundle)` 를 호출하거나 `window.__NEXO_OVERLAY_DATA__` 를 주입하면 그 시점에 그린다.
  - `normalizeTeamCodeDecks(payload)` 가 `payload.data.decks` / `payload.decks` / 배열 어느 형태든 받는다.
- **가짜 코드 0건**: `team_code` 가 `null`·빈 문자열·`^02[0-9a-f]{30}TFTSet19$` 형식이 아니면 그 덱은 버튼을 그리지 않는다. 남는 덱이 0개면 영역째 `hidden`. 복사 함수도 형식 검증을 통과한 코드만 복사한다.
- **1클릭 복사**: `navigator.clipboard.writeText` 우선 → 실패 시 textarea + `execCommand("copy")` 폴백 → 둘 다 실패하면 토스트에 "복사가 막혔어요. 아래 코드를 길게 눌러 직접 복사해 주세요." 안내(코드 `<code>` 는 `user-select:all` 로 직접 선택 가능).
- **토스트**: `<p id="toast" class="toast" role="status" aria-live="polite" hidden>` — 성공/실패 모두 같은 polite 라이브 리전으로 알린다.
- **UI 크기**: `overlay-app/ui` 3파일 합계 29,813B ≤ 40,000B 예산(146-B 가드 유지).

## 2. 모바일 경량 메타 `/assets/data/tft/meta-light.json` (260-A #1-b)

- `scripts/build.py::build_tft_meta_light(meta)` — `data/tft/meta.json` 에서 결정론적으로 추린 경량 JSON.
- `scripts/build.py::copy_tft_meta_light_json(root, dist)` — 빌드 시 `dist/assets/data/tft/meta-light.json` 으로 생성(원본 `meta.json` 복사 다음에 호출). 원본 없으면 missing·건너뜀, 손상 JSON·decks 누락이면 `die()`.
- **원본 `meta.json` 146,003B 그대로 유지**. 경량본 **33,862B**(압축 JSON 1줄, 원본의 약 23%).
- 포함: `schema_version`·`kind`(`tft-meta-light`)·`game`·`source`·`patch_version`·`augment_patch`·`meta_checked`·`updated_at`·`team_code_set`·`counts{decks,team_code_verified}` + `decks[]` 각각 `{id,name,tier,tempo,carry,team_code,team_code_status,traits(short_label),units{name,cost,star,items},stats{avg_place,top4_rate,win_rate,pick_rate,games}}` + 9개 SSOT 필드 원문.
- 제외: 아이콘 URL·`traits_meta` 상세·`sample_boards`·`audit`·`diff`·`sources`·`ddragon` 등.
- 계약 문서: `docs/257a-tftacademy-ssot-contract.md` §4-A 에 공개 URL·용도·스키마 표·소비 규칙 명시.

## 3. `sync_tft_meta.py --update-hub` 순서 정리 (260-A #1-c)

기존: `build_snapshot` → `apply_257a_ssot` → `meta.json` 저장 → `--update-hub` 면 허브 반영 → 검증.

변경: `--write --update-hub` 경로에서 **허브 `#tft-data` 반영 뒤 `apply_257a_ssot(meta, HUB)` 를 다시 호출**하고, 그 결과를 `meta.json` 에 쓴 뒤 검증한다.

- 호출 순서: `apply_257a_ssot` (사전) → `apply_to_hub`(허브 쓰기) → `apply_257a_ssot(meta, HUB)`(갱신된 허브 기준 재적용) → `meta.json` 쓰기 → `validate(check_hub=True)`.
- 요약 JSON `ssot_applied.reapplied_after_hub` = `true`(허브 미반영 시 `false`).
- `apply_257a_ssot(meta, hub_path=None)` 는 허브 경로를 인자로 받아(기본 `HUB`) 갱신된 허브를 읽는다. 테스트는 임시 허브 사본으로 이 경로를 실측한다(레포 허브 무수정).
- 재적용 증거: `guide_checked` 가 갱신된 허브의 `guide.checked`(= 새 `meta_checked`)를 따라간다.

## 4. 가드 (`tests/260a/test_260a_overlay_team_code_and_meta_light.py`)

`main()` + `if __name__ == "__main__":` 래핑, 9 test.

1. 오버레이 정적 마크업·스타일·금지 패턴(외부 URL 0·폴링 0·실제 팀 코드 하드코딩 0·40KB 예산)
2. Node 순수 로직 — 번들 11덱 → 버튼 11개, `null`/빈 값/형식 불량 → 0개, 혼합 시 유효 코드만, HTML 이스케이프
3. Playwright(Chromium, 설치된 환경만) — `?proto=146b` 페이지에서 null 페이로드 → 숨김 0버튼, 실제 번들 → 11버튼, 클릭 → 토스트(`aria-live="polite"`) 표시
4. `build_tft_meta_light` 스키마·9필드 원문 동일·`team_code` 11/11·`meta.json` 대비 35% 미만
5. `copy_tft_meta_light_json` 쓰기·missing·die 검증
6. `build.py` main 배선(`copy_tft_meta_json` 다음) + fresh dist 산출물 일치(빌드 후에만 검사)
7. 계약 문서 §4 meta-light 경로·스키마 명시
8. `--update-hub` 호출 순서 실측(사전 재적용 → 허브 → 재적용) + `reapplied_after_hub` + 저장 meta 보존
9. `--write`(허브 미반영) 시 재적용 1회 · `reapplied_after_hub=false`
