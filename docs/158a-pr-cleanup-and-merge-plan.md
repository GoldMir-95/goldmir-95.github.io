# 158-A — 구형 Open PR 일괄 정리 명령 · 최종 병합 순서표

> 기준 `origin/source`: `d6fb7c82cd3a373ac4ffbe66b878d5d30999a662` (2026-12-27)
> 조회 시점: 2026-12-27 (KST) · `gh pr list --state open --limit 100` → **열린 PR 59건**
> **이 문서는 명령과 순서만 확정한다 — 실제 `gh pr close`·`gh pr merge`·운영 배포는 하지 않았다(사용자 명시 승인 대기).**

---

## 0. 분류 요약

| 분류 | 건수 | PR 번호 | 근거 |
|---|---|---|---|
| **A. `source` 반영 완료 — close 후보(통합 배포)** | 32 | `#252`~`#281`(30) · `#284` · `#286` | #282(`0d3ed756`)·#285(`eab87225`)·`c47f9d6c`(Antigravity #284·#286 통합)으로 반영. 추가 라인 실측이 각각 **95.7~100%** `d6fb7c82` 트리에 그대로 존재 |
| **B. 구 통합 사이클 stale Draft — close 후보** | 22 | `#69` `#76` `#77` `#79` `#85` `#87` `#89` `#90` `#99` `#101` `#103` `#104` `#106` `#109` `#111` `#115` `#117` `#118` `#121` `#122` `#127` `#129` | base 가 `integration/026-home-tools`(12-19~22 사이클, 현 `source` 와 공통 조상 아님·이후 #238~#251·#282 통합으로 대체). `#129`(Gemini Sprint 1, base source)도 현 `source` 와 공통 조상 없음(이력 분리)·대상 파일 부재(`data/ssot/redeem_codes.json`·`scripts/validate_ssot.py`·`site/static/js/nexa-metrics.js` 없음) |
| **C. 유효 최신 PR — 검토 후 병합** | 4 | `#287` · `#288` · `#289` · `#290` | 아직 `source` 미반영 (추가 라인 존재율 0~20%). `#288`·`#289`·`#290` 은 `merge-tree` 충돌 0, `#287` 은 `site/static/css/tool-pages.css` **충돌 1파일** |
| **D. 158-A 가 대체 — 병합 후 superseded close 후보** | 1 | `#283` (156-A) | 회귀 3종 호환·150-A 런북 `K1:M1` 정정은 158-A 가 최신 `d6fb7c82` 기준으로 반영. 남는 고유 자산 `docs/156a-final-merge-runbook-v2.md`·`tests/156a/*` 만 별도 판단 |
| **E. 이번 작업 산출 PR** | 1 | **158-A** (`feat/158a-bundle-gate-lol-solo-cleanup`) | Draft PR, base `source` |
| **F. 진행 중(PR 미생성)** | — | 159-A (`work/nexa-159a`, `d6fb7c82` 기반 작업 중) | 2026-12-27 조회 시 열린 PR 없음 — PR 이 열리면 C 에 합산 |

합계 검산: 32 + 22 + 4 + 1 = **59** (조회된 열린 PR 전부).

---

## 1. A군 — `source` 반영 완료 (32건)

`#282`(0d3ed756)가 통합한 30건 + `c47f9d6c`가 통합한 2건. 모두 **Draft · open** 상태로 남아 있다.

- #252~#281 (30건) — `0d3ed756` `release: [all-20261226c] PR #282 통합 배포`
- #284, #286 — `c47f9d6c` `feat(lol): 솔로 랭크 통계·필터 개선 + Antigravity #284·#286 통합 배포`

> 참고: `docs/157c-pr282-unconditional-go.md`(PR #289)도 이 32건을 이미 반영 완료로 분류했다(C군 `#283·#287·#288` 만 유지). 158-A 조회에서는 그 뒤 열린 `#289`·`#290` 이 C군에 추가되고, `#284`·`#286` 은 실측 100% 반영으로 확인됐다.

---

## 2. B군 — 구 통합 사이클 stale (22건)

base `integration/026-home-tools` Draft 21건 + `#129`(base source, 이력 분리) 1건. 12-19~22 사이클 산출물로 현 `source`(`d6fb7c82`)에 적용 불가·대체 완료 상태다.
`#127` 은 Draft 가 아닌 open PR 이라 close 시 사유 코멘트를 남긴다.

---

## 3. C군 — 유효 최신 PR (4건) · 충돌 실측

| PR | 제목 요약 | 브랜치 | merge-tree(→ `d6fb7c82`) | 비고 |
|---|---|---|---|---|
| `#288` | feat(dx): `preflight.py` · 정적 품질 가드 · 가이드 | `feat/dx-preflight-and-quality-guard` | **충돌 0** | 3파일(`docs/DEV-PREFLIGHT-GUIDE.md`·`scripts/preflight.py`·`tests/verify_site_quality.py`) — 158-A 와 교집합 0 |
| `#287` | perf(tools,cal,feed): CLS 해소 | `perf/feed-calendar-tools-cls-hardening` | **충돌 1파일** `site/static/css/tool-pages.css` | rebase 후 병합 필요 — 158-A 와 교집합 0 |
| `#289` | 157-C: PR #282 반영 54회 실측 · 7게이트 감사 · 정리표 | `feat/157c-pr282-unconditional-go` | **충돌 0** | `docs/157c-*`·`tests/157c/*` |
| `#290` | 158~159-C: 최종 UNCONDITIONAL GO · 런칭 직전 벤치마크 | `feat/158-159c-final-go-and-prelaunch-benchmark` | **충돌 0** | `docs/158c-*`·`docs/159c-*`·`tests/158c/*`·`tests/159c/*` |

---

## 4. 정확한 `gh pr close` 명령 (실행 금지 · 사용자 승인 후)

```bash
REPO=GoldMir-95/goldmir-95.github.io

# A군 — source 반영 완료 (32건: #252~#281 · #284 · #286)
for n in $(seq 252 281) 284 286; do
  gh pr close "$n" -R "$REPO" \
    --comment "source(d6fb7c82)에 이미 통합·반영 완료됨(PR #282 0d3ed756 / c47f9d6c). 158-A 정리표(docs/158a-pr-cleanup-and-merge-plan.md)에 따라 close합니다."
done

# B군 — 구 통합 사이클 stale (22건)
for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do
  gh pr close "$n" -R "$REPO" \
    --comment "구 통합 사이클(integration/026-home-tools, 12-19~22) 대상 stale Draft 입니다. 현 source(d6fb7c82) 기준으로 대체 완료되어 158-A 정리표(docs/158a-pr-cleanup-and-merge-plan.md)에 따라 close합니다."
done

# (선택) D군 — 158-A 병합 확인 후 #283 superseded close
gh pr close 283 -R "$REPO" \
  --comment "회귀 3종 호환·150-A 런북 K1:M1 정정은 158-A 가 최신 source(d6fb7c82) 기준으로 반영했습니다. 남은 고유 문서(docs/156a-final-merge-runbook-v2.md·tests/156a)는 별도 확인 후, 158-A 병합 뒤 superseded 로 close 합니다."
```

- 위 명령은 **아직 실행하지 않았다.** A·B군 54건만 먼저 close 하는 것을 권장(158-A·C군에는 손대지 않음).
- close 는 코드·커밋을 삭제하지 않으며, 브랜치 ref 는 남는다(필요 시 `--delete-branch` 는 쓰지 않는다 — #282 통합 커밋과의 역추적 보존).

---

## 5. 최종 병합 순서표 (승인 후 `--no-ff` 병합)

| 순서 | PR | 브랜치 | 선행 조건 | 병합 후 확인 |
|---|---|---|---|---|
| 1 | `#288` | `feat/dx-preflight-and-quality-guard` | 충돌 0 (그대로 가능) | `python3 scripts/preflight.py` 동작 확인 → 158-A 의 `scripts/preflight.py` 미병합 참고 해소 |
| 2 | `#287` | `perf/feed-calendar-tools-cls-hardening` | `site/static/css/tool-pages.css` 충돌 1파일 rebase 해소 후 | `build.py --clean` · `check_build.py` |
| 3 | `#289` | `feat/157c-pr282-unconditional-go` | 충돌 0 | `pytest tests/157c/` |
| 4 | `#290` | `feat/158-159c-final-go-and-prelaunch-benchmark` | 충돌 0 | `pytest tests/158c/ tests/159c/` |
| 5 | **`#158-A`** (이 PR) | `feat/158a-bundle-gate-lol-solo-cleanup` | 충돌 0 — `d6fb7c82` 기준 | `python3 scripts/verify_full_release_gate.py --require-all` → GO(exit 0) · `pytest tests/158a tests/113a tests/147a tests/149a_meta` |
| 6 | 159-A (PR 생성 후) | (작업 중) | 159-A PR 의 rebase | `pytest tests/159a/` |
| 7 | `#283` (선택) | `feat/156a-final-regressions-and-runbook-v2` | **158-A 병합 후** — `tests/113a`·`147a`·`149a_meta`·`150a`·`153a`·생성 산출물이 158-A 와 같은 파일이라 158-A 이전 병합 시 충돌 | 병합 대신 superseded close 권장(§4) |

- 1~4와 5(158-A)의 파일 교집합 0 → 순서를 바꿔도 충돌은 없다. 다만 `#287` 은 rebase 가 선행되어야 한다.
- **`source` push = 운영 배포(`deploy-pages.yml`)** 이므로 병합은 사용자 명시 승인 후에만. 병합 전 `dist/**` 미커밋·`verify_full_release_gate.py --require-all` GO 확인.
- 이후 누구든 `data/tft/meta.json`·`site/extra/lol/index.html#lol-data` 등 델타 원천을 바꾸면 게이트 5·6(`build_overlay_bundle.py --check` · `compute_meta_deltas.py --check`)이 FAIL 이 되므로 **같은 PR 안에서 재생성**한다.
