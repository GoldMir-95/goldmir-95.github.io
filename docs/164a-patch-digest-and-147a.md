# 164-A — 패치 요약 SSOT(patch-digest) · tests/147a ANANTA 기대값 갱신 · 최종 병합 런북 최신화

> 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (`feat(lol): 챔피언 상세 페이지·검색 바로 진입·기본 지표 제거 배포`)
> 브랜치: `feat/164a-patch-digest-and-ananta-tests` · 워크트리 `/workspace/work/nexa-164a`
> 확인 시각: **2026-12-27 KST** · 보고 위치: Issue #32 · **Draft PR #302** (`https://github.com/GoldMir-95/goldmir-95.github.io/pull/302`) — 병합·운영 배포·PR close 없음
> 허용 영역만 수정: `data/generated/patch-digest.json` · `scripts/build_patch_digest.py` · `scripts/build.py`(안전 복사 연동만) · `tests/147a/**` · `tests/164a/**` · `docs/160a-release-merge-commands.md` · `docs/164a-*`
> 무수정: `site/**` · `data/apps.json`(PR #299 충돌 방지) · `nextjs-app/src/components/**` · `nextjs-app/src/app/**/page.tsx` · `overlay-app/ui/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md` · `dist/**` · `data/lol/**` · `data/tft/**` · `data/game-data/**`

---

## 0. 한눈에

| 항목 | 결과 |
|---|---|
| 패치 요약 SSOT | `data/generated/patch-digest.json` — 3게임 **3줄 요약 + ▲/▼/◆ 하이라이트 82건** (LoL 28 · TFT 40 · 실버 팰리스 14) |
| 생성기 | `scripts/build_patch_digest.py` (`--write` · `--check` · `--json`) — 저장소 실데이터 + 공식 패치 노트 대조분만, **추측 수치 0** |
| `scripts/build.py` | `copy_optional_static_data()` — `if path.exists():` 가드로 `patch-digest.json` · `account-optimizer.json`(PR #300) · `matchup-counters.json`(165-A) 를 `dist/data/` 로 안전 복사 |
| `tests/147a` | ANANTA 기대값을 "계약 미충족 시 보류 · 계약 0건 충족 시 자동 편입" 환경 호환 단언으로 갱신 — **source 단독 · #295 단독 · #299 단독 · #295+#299 결합 모두 26 passed · 0 failed** |
| 병합 런북 | `docs/160a-release-merge-commands.md` — **PR #299 판본 기반**으로 `#299 → #300 → 164-A → 165-A` 순서 · PR #295 `og:image:alt` 1줄 선행 수정 체크 반영 |

---

## 1. [P0] 3대 주력 게임 패치 요약 SSOT — `data/generated/patch-digest.json`

### 1.1 구조

```json
{
  "schema_version": "1.0",
  "kind": "nexa-patch-digest",
  "generated_by": "scripts/build_patch_digest.py",
  "as_of": "2026-12-27",
  "arrows": { "buff": "▲", "nerf": "▼", "adjust": "◆" },
  "games": {
    "lol": {
      "patch": "16.24", "riot_patch": "26.24", "ddragon_version": "16.24.1",
      "checked_at": "2026-12-26", "next_patch": "27.1", "next_patch_at": "2027-01-07",
      "source_url": "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/",
      "summary_lines": ["…3줄…"],
      "direction_counts": { "buff": 12, "nerf": 10, "adjust": 6 },
      "changes": [
        {
          "id": "lol-26-24-vayne", "category": "champion", "scope": "sr",
          "direction": "buff", "entity_ids": ["Vayne"],
          "title": "베인 — Q 추가 피해 상향",
          "detail": "Q 추가 피해 75/85/95/105/115% 공격력 (+주문력 50%) → 85/95/105/115/125% 공격력 (+주문력 50%).",
          "status": "verified",
          "source_url": "https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/",
          "patch_label": "26.24", "verified_at": "2026-12-27"
        }
      ],
      "data_basis": { "…저장소 입력값 요약…": "…" },
      "unverified": ["…확인 못 한 항목과 사유…"]
    },
    "tft": { "…" },
    "silver-palace": { "…" }
  }
}
```

- 게임별 `summary_lines` 는 **정확히 3줄**(비어 있지 않은 한 줄 문자열) — `validate_payload()` 가 길이 3을 강제한다.
- `changes[]` 필수 필드: `id` · `category`(champion·trait·item·augment·character·system) · `scope`(sr·classic·aram-mayhem·tft·live-update) · **`direction`(`buff`|`nerf`|`adjust`)** · **`entity_ids[]`** · **`title`** · **`detail`** · **`status`(`verified`|`unverified`)** · **`source_url`** · `patch_label` · `verified_at`.
- `entity_ids` → 저장소 실데이터의 엔티티 id: LoL 챔피언은 `data/lol/solo-snapshot.json` 의 Riot id(`Vayne`·`MonkeyKing`…), 증강은 가이드 표의 한국어 공식 명칭, TFT 는 `data/tft/sources/ddragon_16.24.1.json` 의 한국어 챔피언·특성·아이템 명칭, 실버 팰리스는 `characters.json` roster 명칭.

### 1.2 게임별 하이라이트 (2026-12-27 KST 공식 패치 노트 대조)

| 게임 | 패치 | 하이라이트 (`changes[]`) | 방향 합계 |
|---|---|---|---|
| **LoL** | `16.24` (Riot `26.24` · Data Dragon `16.24.1` · 2026-12-08 공개) | 소환사의 협곡 챔피언 **17명**(아크샨·케넨·니코·녹턴·럼블·라이즈·베인·직스 ▲ / 브라이어·다리우스·에코·카이사·레오나·샤코·오공·자야 ▼ / 아이번 ◆) · 아이템 서리불꽃 건틀릿 ▲(스킬 가속 15→20) · LoL 클래식 한정 우르곳 ◆ · 아수라장 증강 **9종**(방출 역장 리워크 등) | ▲12 ▼10 ◆6 (28건) |
| **TFT** | `19.2` (19.2b 미드패치 포함 · 2026-12-15 공개, `opgg.patch_label` 19.2b) | 19.2b 애니·잭스 ▼ · 특성 6(비전 마법사·HEARTSTEEL·일류 비트·True Damage ▲ / 클래식·재즈 ◆) · 챔피언 26(릴리아·니코·카밀·트리스타나·브라이어·에코·쓰레쉬·문도 박사·스미치·트위스티드 페이트 ▲ / 직스·애쉬·그라가스·세라핀·잭스·이블린·오로라·그레이브즈·아칼리 ▼ 등) · 아이템 8 · 증강 '복제 생성' ◆ | ▲24 ▼13 ◆3 (40건) |
| **실버 팰리스** | `1.0` (저장소 `meta.json` 기준일 2026-12-15) | **2026-12-24 공식 '수정사항 및 최적화 안내'** — 화면·전투 최적화, 캐릭터 7명(퍼소·렉스·구시아·신시아 2세·알프·덜커덩 팀장·코델리아) 스킬 오작동 수정, 12개 언어 텍스트·효과음, AMD·PS5 표시 문제, 보상 '리액터 결정 ×100' | ◆14 (14건 — 수치 밸런스 변경 없음) |

### 1.3 입력 · 출처

- **저장소 검증 데이터(읽기 전용)**: `data/patch-pipeline.json`(버전·기준일·다음 패치·공식 URL) · `data/lol/solo-snapshot.json`(16.24 · 16.24.1 · 173챔피언) · `data/lol/synergy-counter-meta.json`(26.24 · 증강 83종) · `data/lol/daily-honey-champs.json` · `data/guides/lol-aram-mayhem-augment-guide.json`(#patch-26-24-changes 표 — 26.24 공식 노트 증강 9종 한국어 명칭) · `data/tft/meta.json`(19.2 · 19.2b · augment_patch_note) · `data/tft/sources/ddragon_16.24.1.json` · `data/generated/meta-deltas.json`(TFT 덱 ▲3 ▼6 · LoL `baseline_required`) · `data/game-data/silver-palace/{meta,facts,characters}.json`. PR #300(163-A)의 `account-optimizer.json` 은 **생성기 입력이 아니라 `build.py` 복사 대상**만이라, 병합 여부가 digest 내용을 바꾸지 않는다(`--check` 결정성 유지).
- **공식 패치 노트(URL 은 저장소 sources 와 동일 URL 이어야 `_validate_sources` 가 통과)**:
  - LoL 26.24 — <https://www.leagueoflegends.com/ko-kr/news/game-updates/league-of-legends-patch-26-24-notes/> · <https://www.leagueoflegends.com/en-us/news/game-updates/league-of-legends-patch-26-24-notes/> (가이드 `sources`, `verified_at` 2026-12-24 + 2026-12-27 재대조)
  - TFT 19.2 — <https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/teamfight-tactics-patch-19-2/> (`data/tft/meta.json` sources · patch-pipeline `source_url`)
  - 실버 팰리스 2026-12-24 — <https://silverpalace.elementagames.com/ko-kr/newsDetail?id=390>
- **드리프트 감지**: 저장소 버전(`16.24`/`16.24.1`/`26.24`/`19.2`/`1.0`) 또는 증강 9종 명칭 순서가 바뀌면 생성기가 `ValueError` 로 **멈춘다**(추측으로 덮지 않는다). 실제로 새 패치가 들어오면 `build_patch_digest.py` 의 하이라이트 상수와 `VERIFIED_AT` 를 새 공식 노트로 다시 대조해 갱신한다.

### 1.4 정직 규칙 — 확인 못 한 항목은 지어내지 않는다

- 모든 `changes[]` 는 `status: "verified"` — 공식 패치 노트(또는 공식 공지)에서만 옮긴 수치다. 확인 못 한 항목·전체 목록은 각 게임 `unverified[]` 에 사유를 남겼다(예: LoL 아수라장 24챔피언 보정치는 공식 노트에 변경 이력이 없어 `changes[]` 에서 제외, TFT 증강 20종 등급은 `augment_patch` 19.1 유지·19.2 판정 출처 없음, 실버 팰리스 공지에 패치 버전 문자열(1.0.x) 미표기·수치 밸런스 변경 없음).
- `validate_payload()` 가 direction·status·source_url(https)·summary 3줄·direction_counts 일치·중복 id 부재를 강제한다. 변조·불일치면 생성·저장하지 않는다(테스트 `TestNoFabricationGuards`).

---

## 2. `scripts/build.py` — `if path.exists():` 가드 선택 데이터 복사

`copy_pr274_meta_data()`(PR #274 6종 · `tests/154a` 가 6종 목록을 고정 검증) 는 **건드리지 않고**, 별도 함수를 추가했다.

```python
OPTIONAL_STATIC_DATA_FILES: tuple[str, ...] = (
    "data/generated/patch-digest.json",                          # 164-A 패치 요약 SSOT
    "data/game-data/silver-palace/account-optimizer.json",      # PR #300(163-A) — 있으면 복사
    "data/lol/matchup-counters.json",                           # 165-A — 있으면 복사
)


def copy_optional_static_data(root: Path = ROOT, dist: Path = DIST,
                              files: tuple[str, ...] = OPTIONAL_STATIC_DATA_FILES) -> dict:
    copied, skipped = [], []
    for rel in files:
        path = root / rel
        if path.exists():                       # if path.exists(): 가드 — 없으면 조용히 건너뜀
            parsed = json.loads(path.read_text(encoding="utf-8"))
            # 손상 JSON · 최상위 비객체 → die() 로 빌드 실패
            ...
            shutil.copyfile(path, dist / rel)
            copied.append(rel)
        else:
            skipped.append(rel)
    return {"copied": copied, "skipped": skipped}
```

- `main()` 배선 순서: `copy_pr274_meta_data()` → **`copy_optional_static_data()`** → `site.build_generated_data()`.
- 있으면 `dist/data/generated/patch-digest.json`(및 #300·165-A 산출물) 그대로 복사, 없으면 안내 없이 통과(스키마·파일 손상 시에만 `die()`).
- 2026-12-27 현재 source(`d6fb7c82`)에서 복사되는 파일은 `patch-digest.json` 1종(`[build] 안내: 164-A 선택 데이터 복사 — 1종 → dist/data/`). PR #300(163-A) · 165-A 가 병합되면 추가 안내 없이 2·3종으로 늘어난다.

---

## 3. [P0] `tests/147a` ANANTA 기대값 갱신 — 환경 호환 단언

PR #299(162-A 마무리)의 런북 §6 이 남긴 "남은 선행 결함 2" — `tests/147a/test_147a_ananta_and_api6.py` 가 ANANTA 비활성 예약 상태를 고정해 **PR #299 단독 2 failed · #295+#299 결합 5 failed** 였던 문제를 해결했다.

| 실패 (변경 전) | 원인 | 변경 후 단언 (환경 호환) |
|---|---|---|
| `test_apps_json_pending_apps_upcoming_metadata` | PR #299 로 `pending_apps.ananta.tools[0].href` 가 `#tab-calc` | 첫 href 가 `/ko/ananta/tools/calculator/` 또는 `#tab-calc`, 편입 상태면 반드시 `#tab-calc` · 나머지 두 href 는 그대로 |
| `test_guard_activates_complete_contract_page` | 결합 트리에서는 import 시 ANANTA 가 이미 `EXTRA_APPS` → `register_ready_extra_apps()` 가 `[]` | `EXTRA_APPS` 에서 ananta 를 뺀 사본을 패치 → 계약 0건이면 `["ananta"]` 편입 · 2회 호출은 멱등 `[]` |
| `test_guard_does_not_activate_when_page_present_but_contract_incomplete` | 같음(이미 편입된 상태라 `assertNotIn` 실패) | ananta 뺀 사본 패치 → 미니멀 페이지는 보류 |
| `test_guard_blocks_pr266_minimal_page_chrome_contract` | 실제 `apps.json`·`i18n.json` 상태에 기대값이 묶임(#299 href·`hub.ananta.card` 존재) | 임시 `DATA`(anchor 도구 없는 apps · `hub.ananta.*` 없는 i18n)로 격리 — 도구 앵커·i18n 키 누락을 결정론적으로 실측 |
| `test_registry_game_meta_states_are_not_live` | 결합 트리에서 registry×EXTRA_APPS 교집합 `['ananta']`(이중 허브) | 편입 상태면 `["ananta"]`, 미편입 상태면 `[]` |
| `test_current_tree_ananta_is_guarded_and_not_registered` | PR #295 페이지가 공통 크롬·AdSense 를 이미 채워 missing 에서 빠짐 | 페이지 실물과 대조 — `data-nx-nav-toggle`/`data-nx-lang` 이 있으면 '공통 크롬' 미포함, `google-adsense-account` 있으면 'AdSense' 미포함 |

**4상태 실측 (같은 테스트 파일 복사 · 2026-12-27 KST)**:

| 트리 | 결과 |
|---|---|
| `origin/source` `d6fb7c82` 단독 | **26 passed · 0 failed** |
| source + PR #295(`bc3350a1`)만 | **26 passed · 0 failed** |
| source + PR #299(`106757fc`)만 | **26 passed · 0 failed** |
| source + PR #295 + PR #299 결합 | **26 passed · 0 failed** |

→ "계약 미충족 시 보류 · 계약 0건 충족 시 자동 편입" 환경 어디서든 성립한다. `tests/164a` 의 `Test147aEnvironmentCompat` 도 같은 불변식(계약 0건 ⇔ `EXTRA_APPS["ananta"]`)과 현재 트리 `pytest tests/147a` 0 failed 를 검증한다.

---

## 4. [P1] 최종 원샷 병합 런북 갱신 — `docs/160a-release-merge-commands.md`

- **PR #299(162-A 마무리)의 판본을 그대로 기반**으로 가져와 164-A 내용을 얹었다(PR #294 원본 아님 — #299 가 최신 superset).
- 반영 내용:
  - §0·§1 병합 순서 표에 **`#299`(162-A 마무리) → `#300`(163-A 계정 최적화·TFT 증강 피벗) → `164-A`(이 PR — 패치 요약 SSOT · tests/147a · 런북) → `165-A`(LoL 카운터 상성 · 실버 육성 빌드 · 스모크 검증기, PR 생성 후)** 를 잇는다. `#301`(164~165-C 결합 실측)은 그 뒤 C군으로 자리만 잡아 둔다.
  - **PR #295 `og:image:alt` 1줄 선행 수정 체크** — §1 표의 `#295` 선행 조건과 §4 병합 루프 앞 체크에 "병합 전 확인: `og:image:alt == og:title`(`ANANTA(무한대) 허브 | NEXA`) — 안 고치면 #299 병합 후 `check_build.py` 오류 1" 을 못 박았다.
  - PR #300(163-A) 병합 후 게이트: `pytest tests/163a -q` · `python3 scripts/validate_account_optimizer.py` · `python3 scripts/build_overlay_bundle.py --check` · `build.py --clean` 로그에서 `164-A 선택 데이터 복사 — 2종`(`patch-digest.json` + `account-optimizer.json`).
  - 164-A 병합 후 게이트: `python3 scripts/build_patch_digest.py --check` · `pytest tests/147a tests/164a -q` · `build.py --clean` 후 `dist/data/generated/patch-digest.json` 존재 · `check_build.py` 오류 0 · `run_js_tests.py`.
  - 165-A 병합 후 게이트: `pytest tests/165a -q` · `build.py --clean` 로그 `164-A 선택 데이터 복사 — 3종`(+`matchup-counters.json`) · `python3 scripts/verify_live_deployment.py --url https://goldmir-95.github.io`.
  - §6 은 PR #299 가 남긴 **남은 선행 결함 2(tests/147a)** 가 이 PR(164-A)로 해소됐다고 표시한다.
- 164-A PR 번호는 생성 후 GitHub 이 붙인다(문서에는 `164-A` 로 표기 · PR 생성 후 §7 에 번호를 적는다).

---

## 5. 변경 파일

| 파일 | 구분 | 내용 |
|---|---|---|
| `scripts/build_patch_digest.py` | 신규 | 패치 요약 SSOT 생성기 — 저장소 실데이터 대조 · 공식 패치 노트 하이라이트 상수 · `--write`/`--check`/`--json` · `validate_payload()` |
| `data/generated/patch-digest.json` | 신규 | 3게임 3줄 요약 + `changes[]` 82건(LoL 28 · TFT 40 · 실버 팰리스 14) · `unverified[]` |
| `scripts/build.py` | 수정 | `OPTIONAL_STATIC_DATA_FILES` · `copy_optional_static_data()`(`if path.exists():` 가드) · `main()` 배선(1줄) |
| `tests/147a/test_147a_ananta_and_api6.py` | 수정 | ANANTA 기대값 6건을 환경 호환 단언으로 갱신(위 §3) |
| `tests/164a/test_164a_patch_digest.py` | 신규 | 스키마·결정성·실데이터 대조·하이라이트·날조 가드·build 복사 가드·147a 호환·문서 회귀 테스트 |
| `docs/160a-release-merge-commands.md` | 수정(PR #299 판본 기반) | §0·§1·§4·§6·§7 갱신 — #299 → #300 → 164-A → 165-A 순서 · `og:image:alt` 선행 체크 |
| `docs/164a-patch-digest-and-147a.md` | 신규 | 이 문서 |

---

## 6. 검증 (2026-12-27 KST · 로컬)

| 명령 | 결과 |
|---|---|
| `python3 scripts/build_patch_digest.py --write` → `--check` | OK — `data/generated/patch-digest.json` 재계산 결과와 동일 |
| `python3 scripts/build.py --clean` | exit 0 · `[build] 안내: 164-A 선택 데이터 복사 — 1종 → dist/data/` |
| `python3 scripts/check_build.py` | **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) |
| `python3 tests/run_js_tests.py` | exit 0 (통과) |
| `python3 scripts/build_overlay_bundle.py --check` | 기준선 `d6fb7c82` 에서 **이미 불일치**(158-A 기록: baseline 게이트 5·6 FAIL) — 이 PR 이 번들 입력을 건드리지 않음 · 커밋된 번들 3종 크기 < 51,200 B |
| `pytest tests/147a/ tests/164a/` | 통과(source · #295 · #299 · #295+#299 4상태 147a 26 passed) |
| `pytest tests/154a/ tests/149a_meta/ tests/128a/` | PR #274 6종 목록·델타·패치 파이프라인 회귀 없음 |

---

## 7. 주의사항 · 한계

- **하이라이트다**: 19.2 공식 노트의 전체 항목(개막 인카운터·증강 다수·3성 유닛·더블 업 등), 26.24 의 버그 수정·랭크 장식·시스템 요구 사항은 넣지 않았다 — 전체는 공식 노트가 답한다. `unverified[]` 에 적어 두었다.
- **오프라인 스냅샷**: `scripts/build_patch_digest.py` 는 네트워크를 쓰지 않는다. 공식 노트 값은 2026-12-27 KST 대조해 상수로 고정했고, 새 패치나 정정이 있으면 상수와 `VERIFIED_AT` 를 다시 대조해 갱신해야 한다(저장소 버전이 바뀌면 생성기가 멈춘다).
- **LoL 표기 이원화**: Data Dragon 표기 `16.24`(16.24.1) 와 Riot 패치 번호 `26.24` 를 둘 다 적었다 — `patch`=16.24, `riot_patch`·`patch_label`=26.24.
- **실버 팰리스**: 공지에 패치 버전(1.0.x) 표기가 없어 `patch` 는 저장소 `meta.json` 의 `1.0`(checked_at 2026-12-15) 기준이다. 12-24 업데이트는 버그 수정·최적화뿐이라 전부 `adjust`(수치 밸런스 상향/하향 없음).
- **병합 순서**: 이 PR 은 `docs/160a-release-merge-commands.md` 를 PR #299 판본 위에서 다시 쓴 것이라 **#299 와 add/add 충돌**한다 — #299 다음에 병합하며 164-A 판본을 채택한다. `data/apps.json` 은 손대지 않아 #299·#295 와 충돌하지 않는다.
- **병합·운영 배포·PR close 없음** — Draft PR 만 생성.
