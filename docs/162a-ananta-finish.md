# 162-A 마무리 — ANANTA 계약 1줄 마감 · 최종 병합 런북 최신화

- 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662`
- 브랜치: `feat/162a-ananta-href-and-merge-runbook` (Draft PR · base `source`) · 병합·운영 배포 없음
- 담당 범위: `data/apps.json` 1줄 · `docs/160a-release-merge-commands.md` 최신화 · 이 문서 · `tests/162a_ananta/`

## 1. 무엇을 바꿨나 — `data/apps.json` 1줄

`pending_apps.ananta.tools[0]` (계산기) 의 href 만 바꿨다.

```diff
-          "href": "/ko/ananta/tools/calculator/",
+          "href": "#tab-calc",
```

- PR #295(`docs/158b-cls-ananta-overlay.md`)가 남긴 **마지막 1건**이다. `scripts/build.py::extra_app_contract_missing("ananta")` 는 `pending_apps.ananta.tools` 에 **`#tab-` 앵커 도구가 1개 이상** 있을 것을 요구한다(147-A 예약 등록 가드). 기존 3개 href 는 모두 `/ko/ananta/...` 경로라 이 조건만 빠져 있었다.
- 앵커 대상 `id="tab-calc"` 는 PR #295 의 `site/extra/ananta/index.html` 계산기 카드에 이미 있다(`<a class="card" id="tab-calc" href="{{BASE}}/ko/ananta/tools/calculator/">`).
- 지도(`/ko/ananta/map/`)·캐릭터(`/ko/ananta/characters/`) href 는 그대로 둔다 — `hub_tool_href()` 이중 허브 규칙으로 기존 registry 모듈 페이지 직행이 유지된다.
- `updated` · `updated_at`(2026-12-26)은 바꾸지 않았다 — `pending_apps.ananta.updated` 를 바꾸면 `site/extra/ananta/index.html` 의 JSON-LD `dateModified`(2026-12-26)와 어긋나므로(PR #295 문서 주의사항) 소스 수정이 함께 필요하다. 이 PR 은 `site/**` 를 건드리지 않는다.
- `pending_reason` 등 다른 필드도 무수정(최소 diff).

### 효과

1. 결합(PR #295 + 이 PR) 시 `extra_app_contract_missing("ananta") == []` → `register_ready_extra_apps()` 가 `ananta` 를 EXTRA_APPS 에 자동 편입한다.
2. `app_search_entries()` 는 `#` 앵커 도구만 검색 도구 항목으로 싣는다 → 계산기 3언어 검색 항목(`url: /ananta/#tab-calc`)이 처음으로 색인된다.
3. 부작용(확인됨): 계산기 **검색** 진입이 `/ko/ananta/tools/calculator/` 직행에서 `/ananta/#tab-calc` 카드 경유로 바뀐다(카드 href 는 계산기 페이지 그대로 — 한 번 더 누르면 도착).

## 2. 결합 실측 (detached 임시 워크트리 — `origin/source` + PR #295 `bc3350a1` + 이 PR 의 `data/apps.json`)

| 확인 항목 | 결과 |
|---|---|
| `build.extra_app_contract_missing("ananta")` | `[]` (0건) |
| `python3 scripts/build.py --clean` | exit 0 · `[build]   · 예약 허브 ananta 편입됨 — EXTRA_APPS (147-A)` |
| `/ananta/` | 3.2KB noindex 레지스트리 바로가기 → 21KB ANANTA 독립 허브(`site/extra/ananta/index.html`)로 교체 |
| `dist/sitemap.xml` | `https://goldmir-95.github.io/ananta/` 신규 등재(1건 증가) |
| dist HTML 수 | **162 (변동 없음)** — 기존 `/ananta/index.html` 바로가기 페이지를 독립 허브가 대체하므로 "163+" 로 늘지 않는다 |
| 검색 색인 | 계산기 도구 3언어 항목 `url: /ananta/#tab-calc` (ko/en/zh-Hant) |
| `python3 tests/run_js_tests.py` | exit 0 |
| `python3 scripts/check_build.py` | ❌ 오류 1 — `ananta/index.html: og:image:alt가 페이지 제목과 다름 → 'NEXA ANANTA 허브' (071-F)` |

### 병합 전 남은 선행 결함 (이 PR 권한 밖 · PR #295 에서 수정)

1. **[필수] PR #295 `site/extra/ananta/index.html` `og:image:alt` 1줄** — `og:title` 은 `ANANTA(무한대) 허브 | NEXA` 인데 `og:image:alt` 는 `NEXA ANANTA 허브` 라 `check_build.py::check_seo_071f` 가 오류를 낸다. PR #295 단독으로는 ANANTA 가 편입되지 않아 페이지가 dist 로 복사되지 않으므로 CI 가 통과했지만, 이 PR 이 병합돼 ANANTA 가 편입되면 CI 가 실패한다.
   - 수정: `og:image:alt` content 를 `ANANTA(무한대) 허브 | NEXA` 로 맞추거나, 그 meta 줄을 지워 `build.py` 가 `og:title` 로 자동 주입하게 한다.
   - 임시 워크트리에서 이 1줄만 고쳐 재빌드 → `check_build.py` **오류 0 · 경고 0** (콘텐츠 123 · HTML 162) 확인.
2. **[권장] `tests/147a/test_147a_ananta_and_api6.py` 기대값 갱신** — ANANTA 비활성(예약) 상태를 고정한 테스트다. 이 PR 단독 2 failed(hrefs 기대 목록 · `#tab- 앵커 도구` missing 기대), #295 결합 시 5 failed. `deploy-pages.yml` CI 는 pytest 를 돌리지 않아 차단되지 않지만, 통합 검증 시 실패로 드러난다.

## 3. 최종 병합 런북 최신화 — `docs/160a-release-merge-commands.md`

PR #294(`feat/160a-tft-sync-094b-day1-ops-kit`)의 런북을 가져와 2026-12-27 17:11 KST `gh pr list --state open` 실측 **67건**에 맞춰 갱신했다.

- 분류: A 32 · B 22 · C 12(`#287`~`#298`) · D 1(`#283`) = 67 (+ 이 PR → 68, `163-A` → 최대 69)
- 새로 반영한 PR: `#293`(160~162-C) · `#294`(160-A) · `#295`(158~159-B) · `#296`(161-A) · `#297`(162-A) · `#298`(162~163-C) · 본 PR(162-A 마무리) · `163-A`(진행 중)
- 병합 순서 14단계: `#288 → #287(§3 충돌해소 선행) → #289 → #290 → #291 → #292 → #294 → #296 → #297 → #295 → #162A마무리 → #293 → #298 → 163-A`
- 교차 충돌 실측(`git merge-tree`): `#287`×전 PR(`site/static/css/tool-pages.css`) · `#291`×`#294`(`tests/149a_meta/test_149a_meta_deltas.py`) · `#292`×`#294`(`docs/159a-auto-sync-meta.workflow.yml`) · 본 PR×`#294`(`docs/160a-release-merge-commands.md` add/add — 본 PR 판본 채택)
- 구형 PR close 명령(A군 32 · B군 22 · D군 선택 1)은 그대로 유지하고, §6 에 이번 결합 실측과 선행 결함 2건을 추가했다.
- 런북의 명령은 전부 "승인 후" 용도이며 **실제 실행·원격 변경은 없다**.

## 4. 회귀 테스트 — `tests/162a_ananta/test_162a_ananta_finish.py`

- `pending_apps.ananta.tools` 에 `#tab-` 앵커 도구 ≥1 (`#tab-calc`, 계산기 라벨 유지 · 지도/캐릭터 href 불변)
- 계약 완전 HTML 픽스처 + 실제 `data/apps.json`·`data/i18n.json` → `extra_app_contract_missing("ananta") == []` · `register_ready_extra_apps()` 가 `ananta` 편입
- 소스 `site/extra/ananta/index.html` 에 `id="tab-…"` 앵커가 있으면 `id="tab-calc"` 도 있어야 한다(PR #295 병합 후 앵커 정합 가드)
- `data/apps.json` `pending_apps.ananta.updated` == 소스 HTML 의 JSON-LD `dateModified` (현재 2026-12-26 — 한쪽만 바뀌면 실패)

## 5. 검증 (이 브랜치 단독 · `dist/**` 커밋 전 원복)

- `python3 scripts/build.py --clean` ✅ (ANANTA 는 PR #295 HTML 계약 대기로 보류 — 로그에 `예약 허브 ananta 등록 보류` 10건 모두 source HTML 항목, `#tab-` 도구 항목 없음)
- `python3 scripts/check_build.py` ✅ 콘텐츠 123 · HTML 162 · 오류 0 · 경고 0
- `python3 tests/run_js_tests.py` ✅
- `python3 -m pytest tests/162a_ananta -q` ✅
- 결합 실측: §2 표
- 무수정: `site/**` · `dist/**` · `scripts/**` · `data/lol/**` · `data/tft/**` · `data/game-data/**` · `nextjs-app/**` · `overlay-app/**` · `.github/workflows/**` · `CHANGELOG.md` · `HANDOFF.md`
