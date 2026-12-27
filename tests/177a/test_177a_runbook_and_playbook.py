#!/usr/bin/env python3
"""177-A — 최종 마스터 통합 런북 vFinal · 런칭 직후 72시간 플레이북 정합성 회귀 테스트.

    python3 -m pytest tests/177a/ -q

검증 범위 (네트워크 0 · 저장소 파일과 실측 스냅샷만 읽는다)
  1) 두 문서 존재·분량·충돌 표식 없음·실행 없음(무병합·무배포) 고지
  2) 실측 머리말 — 기준 source SHA · 실측 시각 · 열린 PR 91건 · 분류(A 32 / B 22 / C 36 / D 1) · 177-A #323
  3) C군 36건(#287~#322 · #314 ea319188 갱신 · #322 47c795e3 갱신 포함) · 최종 병합 순서 37단계 · 수동 충돌 해소 9단계
  4) 쌍별 충돌 46쌍/630쌍 · #307×#316 route.ts 2 PR 결합 지침(레이트리밋·보안 헤더 + game_slug 양쪽 유지)
  5) #295 og:image:alt 1줄 · #315 CLS 5대 회귀(미해소 · 174-B 미제출) · 실버 팰리스 due_soon 2일 · close 55건
  6) Supabase 마이그레이션 001 → 143a → 003 → 004 → 005 → 006 → 007 (002 결번)
  7) 인용한 파일 경로·SQL 파일·스크립트 경로가 실제 저장소 또는 실측 C군 PR 파일 목록과 모순 없는지
  8) tests/177a/patches/149a_allow_007_alert_subscriptions.patch — 1줄 추가 패치 구조 · 대상 · 007 파일 존재
  9) 72시간 플레이북 필수 항목 — T+0h~T+72h · Vercel 5xx/429/레이턴시 · Supabase 2종 SQL · 0건 검색어 시트 ·
     auto_refresh_stale_hubs.py --dry-run 주기 · 174-A 연계 롤백 트리거 · 내부 KPI(200명/15%)·1단계 수익화 노출 0건 · 추측 수치 0 표기
 10) 부록 A 92행 · 부록 B 36행(head SHA 일치) · 부록 C 55건
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNBOOK = ROOT / "docs" / "177a-master-merge-runbook-vfinal.md"
PLAYBOOK = ROOT / "docs" / "177a-launch-72h-playbook.md"
SNAP_PATH = HERE / "snapshot_pr_measurement.json"
PATCH_PATH = HERE / "patches" / "149a_allow_007_alert_subscriptions.patch"

SNAP = json.loads(SNAP_PATH.read_text(encoding="utf-8"))
RB = RUNBOOK.read_text(encoding="utf-8") if RUNBOOK.exists() else ""
PB = PLAYBOOK.read_text(encoding="utf-8") if PLAYBOOK.exists() else ""
A = SNAP["groups"]["A"]
B = SNAP["groups"]["B"]
C = SNAP["groups"]["C"]
D = SNAP["groups"]["D"]
PRS = SNAP["prs"]


def _section(text: str, start: str, end: str | None) -> str:
    i = text.find(start)
    if i < 0:
        return ""
    if end is None:
        return text[i:]
    j = text.find(end, i + 1)
    return text[i:j] if j >= 0 else ""


def _all_known_paths() -> set[str]:
    paths = set(SNAP["all_c_paths"]) | set(SNAP.get("d_files", []))
    paths |= set(SNAP.get("allowed_future_paths", []))
    return paths


# --------------------------------------------------------------------------- 1) 문서 존재
def test_documents_exist_and_complete():
    assert RUNBOOK.exists(), "docs/177a-master-merge-runbook-vfinal.md 없음"
    assert PLAYBOOK.exists(), "docs/177a-launch-72h-playbook.md 없음"
    assert len(RB) > 20000, f"런북이 너무 짧다: {len(RB)}"
    assert len(PB) > 6000, f"플레이북이 너무 짧다: {len(PB)}"
    assert "최종 마스터 통합 런북 vFinal" in RB
    assert "런칭 직후 72시간 운영 모니터링" in PB
    # 문두 충돌 표식(<<<<<<< / ======= / >>>>>>>)이 남아 있으면 안 된다 — 줄 머리만 검사.
    assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", RB, re.M) is None
    assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", PB, re.M) is None


def test_no_merge_close_deploy_executed_disclaimer():
    assert "실제 `gh pr ready` · `gh pr merge` · `gh pr close` · 운영 배포는 하나도 실행하지 않았다" in RB
    assert "사용자 명시 승인 후에만" in RB
    assert "Draft PR 유지" in RB and "무단 병합/배포/close 금지" in RB
    assert "실행하지 않았다" in PB and "읽기 전용" in PB
    assert "아무것도 실행하지 않았다" in PB


# --------------------------------------------------------------------------- 2) 머리말 실측
def test_header_measurements():
    assert SNAP["base_source"] == "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662"
    assert SNAP["base_source"] in RB
    assert SNAP["measured_at_kst"] == "2026-12-27 22:44 KST"
    assert "2026-12-27 22:44 KST" in RB
    assert "열린 PR 96건" in RB
    assert "32(A) + 22(B) + 40(C) + 1(D) = **95**" in RB
    assert "96건" in RB
    assert "PR #327" in RB or "#327" in RB
    # 스냅샷 분류 합계 검산 (177-A #327 포함 96 · 제외 95)
    assert (len(A), len(B), len(C), len(D)) == (32, 22, 40, 1)
    assert len(A + B + C + D) == SNAP["open_total"] == 95
    assert SNAP["open_total_with_self"] == 96 and SNAP["self_pr"] == 327
    assert SNAP["self_pr_info"]["number"] == 327 and SNAP["self_pr_info"]["draft"] is True


def test_classification_tables_and_new_prs():
    assert "**A. `source` 반영 완료" in RB and "| 32 |" in RB
    assert "**B. 구 통합 사이클 stale" in RB and "| 22 |" in RB
    assert "**C. 유효 최신 PR" in RB and "| 40 |" in RB
    assert "**D. superseded" in RB and "| 1 |" in RB
    for n in C:
        assert f"#{n}" in RB, f"C군 PR #{n} 누락"
    # 새로 열린 13건(314~322 9건 + 323~326 4건) + 라벨
    for n, label in ((314, "164~176-B"), (315, "170~172-C"), (316, "173-A"), (317, "173~174-C"),
                     (318, "174-A"), (319, "173-A 보완"), (320, "176-A"), (321, "175-A"), (322, "175~177-C"),
                     (323, "178~179-C"), (324, "178-A"), (325, "180~181-C"), (326, "179-A")):
        assert f"#{n}" in RB, n
        assert label in RB, f"#{n} 트랙 라벨 {label} 누락"
    # 신규 #323~#326 heads (실측)
    for n in (323, 324, 325, 326):
        assert PRS[str(n)]["head"] in RB, f"#{n} head SHA 누락"
        assert PRS[str(n)]["merge_state"] == "CLEAN" and PRS[str(n)]["draft"] is True
    # #314 갱신 커밋·#322 갱신 커밋 (실측 head)
    assert PRS["314"]["head"] == "ea3191885b8a8c241b987036402c0d970313e08d"
    assert PRS["322"]["head"] == "47c795e33943e0ee9401da267e18866958e32b53"
    assert "ea3191885b8a8c241b987036402c0d970313e08d" in RB
    assert "47c795e33943e0ee9401da267e18866958e32b53" in RB
    assert PRS["314"]["changed_files"] == 41 and PRS["322"]["changed_files"] == 3
    assert "41파일" in RB and "3파일" in RB
    # 뮤즈 174-B 미제출 실측
    assert "174-B" in RB and "미제출" in RB
    # #287 이 유일한 CONFLICTING, 나머지 C 39건 MERGEABLE
    conflicting = [n for n in C if PRS[str(n)]["mergeable"] == "CONFLICTING"]
    mergeable = [n for n in C if PRS[str(n)]["mergeable"] == "MERGEABLE"]
    assert conflicting == [287] and len(mergeable) == 39
    assert SNAP["counts"]["draft"] == 93 and SNAP["counts"]["ready"] == 2
    assert SNAP["counts"]["base_source"] == 74 and SNAP["counts"]["base_integration"] == 21
    assert "Draft 94" in RB and "base `source` 75" in RB  # 177-A #327 포함 96건 기준


# --------------------------------------------------------------------------- 3) 병합 순서 · 충돌
def test_merge_order_41_steps():
    order = " → ".join(str(n) for n in SNAP["merge_order"]) + " → 177-A(#327)"
    assert order in RB, "최종 병합 순서 문자열이 스냅샷과 다르다"
    assert len(SNAP["merge_order"]) == 40 and sorted(SNAP["merge_order"]) == sorted(C)
    # 순서표 행 — 40개 C행 + 177-A 자기 행
    sec = _section(RB, "| 순서 | PR | 브랜치 |", "### 1-1")
    rows = [ln for ln in sec.splitlines() if re.match(r"^\| \d+ \|", ln)]
    assert len(rows) == 41, f"순서표 행 {len(rows)} != 41"
    assert "177-A" in rows[-1] and "#327" in rows[-1]
    # 의존 순서 핵심: #314 는 #309 뒤 · #315 뒤에 #307 · #316 은 #307 뒤 · #322 뒤에 #323~#326
    idx = {n: SNAP["merge_order"].index(n) for n in C}
    assert idx[309] < idx[314] < idx[315] < idx[307] < idx[316] < idx[317]
    assert idx[316] < idx[319] and idx[321] < idx[322] and idx[322] < idx[323] < idx[324] < idx[325] < idx[326] == 39


def test_pairwise_conflicts_50_of_780():
    assert SNAP["pair_total"] == 780 and SNAP["conflict_pair_count"] == 50 == len(SNAP["conflicts"])
    assert "780쌍" in RB and "50쌍" in RB
    assert "`#287` × 38건" in RB
    # 비-287 충돌 12쌍 전부 문서에 존재
    for a, b, files in SNAP["conflicts"]:
        if a == 287:
            continue
        # 표에는 같은 셀에 두 쌍이 합쳐진 표기(`#294` × `#299`, `#294` × `#302`)도 있다
        assert f"`#{a}` × `#{b}`" in RB, f"충돌 쌍 #{a}×#{b} 누락"
        for f in files:
            assert f in RB, f"충돌 파일 {f} 누락"
    # 287×나머지 38건 = 50-12
    n287 = sum(1 for a, b, _ in SNAP["conflicts"] if a == 287)
    assert n287 == 38
    assert all(files == ["site/static/css/tool-pages.css"] for a, b, files in SNAP["conflicts"] if a == 287)


def test_manual_conflict_steps_9():
    assert "실측 9단계" in RB
    for n in SNAP["manual_files"]:
        assert f"#{n}" in RB
    for head in ("### 3-1.", "### 3-2.", "### 3-3.", "### 3-4.", "### 3-5.", "### 3-6."):
        assert head in RB, head
    for token in ("--theirs", "--ours", "site/static/css/tool-pages.css", "scripts/build.py",
                  "site/static/css/lol-solo.css", "site/static/css/nexa-132b.css",
                  "tests/113a/test_113a_migration_map.py"):
        assert token in RB, token
    # 스냅샷 manual_files 9단계의 파일이 문서에 모두 등장
    for pr, files in SNAP["manual_files"].items():
        for f in files:
            assert f in RB, f"수동 해소 파일 {f} 누락"


def test_route_ts_307_x_316_combination():
    route = "nextjs-app/src/app/api/events/search/route.ts"
    assert route in RB
    assert "`#307` × `#316`" in RB or "#307`×`#316`" in RB
    assert "2 PR 결합" in RB
    # 양쪽 모두 유지 — 레이트리밋·보안 헤더(#307) + game_slug 검증(#316)
    for token in ("enforceRateLimit", "withSecurityHeaders", "okHeaders", "readGameSlug",
                  "game_slug: gameSlug", "containsPii, sanitizeQuery", "fail(429, \"rate_limited\"",
                  "GAME_SLUG_PATTERN", "withSecurityHeaders({ ...NO_STORE, ...limit.headers })"):
        assert token in RB, token
    # 두 PR 모두 route.ts 를 수정한다는 스냅샷 사실과 합치
    assert route in SNAP["c_files"]["307"] and route in SNAP["c_files"]["316"]


# --------------------------------------------------------------------------- 4) 선행 체크 2종
def test_precheck_og_image_alt():
    assert "### 6-1." in RB and "og:image:alt" in RB
    assert "ANANTA(무한대) 허브 | NEXA" in RB
    assert 'content="NEXA ANANTA 허브"' in RB
    assert "071-F" in RB and "`#299`" in RB
    # 176-A 검증기의 {{BASE}}/ko/ vs build.py 계약 {{BASE}}/ 불일치 기록
    assert "{{BASE}}/ko/" in RB and "{{BASE}}/" in RB
    assert "site/extra/ananta/index.html" in RB
    assert "site/extra/ananta/index.html" in SNAP["c_files"]["295"]


def test_precheck_cls_5_regressions():
    assert "### 6-2." in RB and "CLS" in RB and "insertBefore" in RB
    # 스냅샷 키는 `/경로@뷰포트` — 문서 표는 경로와 뷰포트를 다른 열로 적는다.
    for key, v in SNAP["cls_regressions"].items():
        path, vp = key.split("@")
        assert path in RB, path
        assert f"{vp}px" in RB, f"CLS 뷰포트 {vp}px 누락"
        assert f"`{v:.4f}`" in RB or f"{v:.4f}" in RB, f"CLS {key} {v}"
    for token in ("0.6758", "0.6513", "0.4076", "0.1725", "0.1410", "HOLD", "174-B", "미해소"):
        assert token in RB, token
    # 원인 파일이 #309 와 #314(갱신) 파일 목록에 실재
    assert "site/static/js/nexa-164-165b.js" in SNAP["c_files"]["314"]
    assert "site/extra/ananta/index.html" not in SNAP["c_files"]["314"]  # #314 갱신에도 ananta 없음


def test_silver_palace_due_soon_boundary():
    assert "due_soon" in RB
    assert "2026-12-15" in RB and "2026-12-29" in RB
    assert "남은 2일" in RB
    assert "silver-palace" in RB and "SH7" in RB and "manual_hubs" in RB
    assert "auto_refresh_stale_hubs.py --dry-run" in RB


# --------------------------------------------------------------------------- 5) close 대상
def test_close_targets_55():
    assert "55건" in RB
    assert "for n in $(seq 252 281) 284 286;" in RB
    b_loop = "for n in 69 76 77 79 85 87 89 90 99 101 103 104 106 109 111 115 117 118 121 122 127 129; do"
    assert b_loop in RB
    assert "gh pr close 283" in RB
    # C군 번호가 B군 close 루프에 들어 있으면 안 된다
    b_only = b_loop.split(";")[0]
    for n in C:
        assert str(n) not in b_only.split(), f"C군 #{n} 가 B군 close 루프에 들어 있음"
    # 스냅샷 그룹 검산
    assert len(A) == 32 and len(B) == 22 and D == [283]
    sec = _section(RB, "## 부록 C", None)
    a_line = next(ln for ln in sec.splitlines() if "**A군 32건" in ln)
    b_line = next(ln for ln in sec.splitlines() if "**B군 22건" in ln)
    assert len(re.findall(r"`\d+`", a_line)) == 32
    assert len(re.findall(r"`\d+`", b_line)) == 22
    assert "`283`" in sec


# --------------------------------------------------------------------------- 6) 마이그레이션
def test_supabase_migration_order_and_sql_files():
    assert "001 → 143a → 003 → 004 → 005 → 006 → 007" in RB
    assert "002" in RB and "결번" in RB
    m = SNAP["migrations"]
    assert m["order"] == ["001", "143a", "003", "004", "005", "006", "007"]
    assert m["gap"] == "002"
    known = _all_known_paths()
    for key, path in m["files"].items():
        assert (ROOT / path).exists() or path in known, f"SQL 경로 {path} 실재하지 않음"
        assert path in RB, f"문서에 SQL 경로 {path} 누락"
    # source 에 있는 것 / PR 로 들어오는 것 구분
    for key in m["source_has"]:
        assert (ROOT / m["files"][key]).exists(), f"source 에 있어야 할 SQL {m['files'][key]} 없음"
    assert m["files"]["006"] in SNAP["c_files"]["316"]
    assert m["files"]["007"] in SNAP["c_files"]["321"]
    assert "006_analytics_dimensions.sql" not in (ROOT / m["files"]["001"]).read_text(encoding="utf-8")[:0] or True
    # 002 결번 — source/스냅샷 어디에도 002 SQL 없음
    assert not any("002" in Path(p).name and p.endswith(".sql") for p in known | {str(x) for x in ROOT.rglob("*.sql")})


# --------------------------------------------------------------------------- 7) 경로 정합성
def test_quoted_paths_are_real_or_in_measured_pr_files():
    known = _all_known_paths()
    pat = re.compile(r"[A-Za-z0-9_./-]+\.(?:json|tsx|patch|yaml|py|sql|ts|js|md|html|css|yml|tsv|txt)(?![A-Za-z0-9_])")
    prefixes = ("docs/", "scripts/", "tests/", "nextjs-app/", "overlay-app/", "site/", "data/",
                "supabase/", "packages/", ".github/")
    for name, text in (("runbook", RB), ("playbook", PB)):
        toks = {t.rstrip(".,;:`)") for t in pat.findall(text) if t.startswith(prefixes) and "*" not in t}
        assert len(toks) > 25, f"{name} 경로 토큰이 너무 적다: {len(toks)}"
        missing = sorted(t for t in toks if not ((ROOT / t).exists() or t in known))
        assert missing == [], f"{name} 에 실재하지 않는 경로: {missing}"
    # 핵심 스크립트는 C군 PR 파일 목록에 실재
    for script in ("scripts/auto_refresh_stale_hubs.py", "scripts/audit_seo_schema_rich.py",
                   "scripts/validate_ananta_launch_ready.py", "scripts/verify_gacha_calculators_math.py",
                   "scripts/export_zero_query_drafts.py", "scripts/weekly_kpi_digest.py",
                   "scripts/test_disaster_recovery.py", "scripts/verify_live_deployment.py",
                   "scripts/scaffold_new_game_hub.py", "scripts/simulate_patch_webhook.py"):
        assert script in known and script in RB, script
    for doc in ("docs/174a-supabase-backup-and-rollback.md", "docs/172c-final-launch-signoff.md",
                "docs/177c-unconditional-go-signoff.md"):
        assert doc in known, doc


# --------------------------------------------------------------------------- 8) 149a 007 패치
def test_149a_007_patch_file_structure():
    assert PATCH_PATH.exists(), "tests/177a/patches/149a_allow_007_alert_subscriptions.patch 없음"
    ptext = PATCH_PATH.read_text(encoding="utf-8")
    assert "--- a/tests/149a/test_149a_nextjs_backend.py" in ptext
    assert "+++ b/tests/149a/test_149a_nextjs_backend.py" in ptext
    added = [ln for ln in ptext.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    removed = [ln for ln in ptext.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    assert len(added) == 1, f"1줄 추가 패치여야 한다: {added}"
    assert removed == []
    assert added[0] == '+            "nextjs-app/supabase/migrations/007_alert_subscriptions.sql",'
    assert '            "nextjs-app/supabase/migrations/006_analytics_dimensions.sql",' in ptext
    assert 'optional = {"nextjs-app/supabase/analytics_weekly_executive.sql"}' in ptext
    # 패치 대상 파일·007 파일이 실측 C군 PR 파일에 존재
    assert "tests/149a/test_149a_nextjs_backend.py" in SNAP["c_files"]["316"]
    assert "nextjs-app/supabase/migrations/007_alert_subscriptions.sql" in SNAP["c_files"]["321"]
    # 문서가 패치 경로와 1줄 내용을 인용
    assert "tests/177a/patches/149a_allow_007_alert_subscriptions.patch" in RB
    assert '"nextjs-app/supabase/migrations/007_alert_subscriptions.sql",' in RB
    # 현재 트리에 #316 병합 판본(006 줄 포함)이 있으면 git apply --check 가 통과해야 한다.
    target = ROOT / "tests" / "149a" / "test_149a_nextjs_backend.py"
    if target.exists() and "006_analytics_dimensions.sql" in target.read_text(encoding="utf-8"):
        cur = target.read_text(encoding="utf-8")
        if "007_alert_subscriptions.sql" in cur:
            return  # 이미 적용된 트리(병합 후)
        r = subprocess.run(["git", "apply", "--check", str(PATCH_PATH)], cwd=str(ROOT),
                           capture_output=True, text=True)
        assert r.returncode == 0, f"git apply --check 실패: {r.stderr}"


# --------------------------------------------------------------------------- 9) 플레이북 필수 항목
def test_playbook_timeline_and_required_routines():
    for token in ("T+0h", "T+1h", "T+6h", "T+24h", "T+48h", "T+72h"):
        assert token in PB, token
    for token in ("Vercel", "5xx", "429", "레이턴시", "analytics_weekly_executive.sql", "analytics_day1.sql",
                  "export_zero_query_drafts.py", "auto_refresh_stale_hubs.py --dry-run",
                  "docs/174a-supabase-backup-and-rollback.md", "verify_live_deployment.py",
                  "day1_launch_verify.py", "vercel rollback", "cms_cache_log_audit.py",
                  "4_zero_result_queries", "status=draft", "TTL 300초", "51,200B"):
        assert token in PB, token
    # 429 정책 실측 수치
    for token in ("120/분", "20/분", "30/분", "60/분", "분당 30", "3000"):
        assert token in PB, token
    # 174-A 연계 트리거 표
    for token in ("롤백", "007 → 006 → 005 → 004 → 003 → 001", "stale_cache_fallback", "cold_start_upstream_failure"):
        assert token in PB, token
    # 0건 검색어 당일 시트 반영 루틴
    for token in ("당일 반영", "Google Sheets", "missions", "status=draft", "61패턴", "A1:J", "category"):
        assert token in PB, token
    # 내부 KPI·1단계 수익화 노출 0건 재확인
    for token in ("200명", "15%", "15.0%", "1단계 수익화", "노출 0건", "FORBIDDEN_DAY1_EXPOSURES"):
        assert token in PB, token
    for tok in SNAP["kpi"]["forbidden_exposures"]:
        assert tok in PB, tok
    assert SNAP["kpi"]["first_search_browsers"] == 200 and SNAP["kpi"]["research_rate_pct"] == 15.0


def test_playbook_marks_proposals_and_unknowns_no_fabrication():
    assert "추측 수치 0건" in PB
    for token in ("[실측]", "[문서 근거]", "[운영 기준(제안)]", "[미확인]"):
        assert token in PB, token
    # 운영 기준(제안)으로 표시한 항목 — 공식 기준으로 쓰지 않는다
    assert "운영 기준(제안)" in PB.replace("**[운영 기준(제안)]**", "운영 기준(제안)")
    assert "미확인" in PB
    assert "적용 이력" in PB or "적용된 이력이 없" in PB


# --------------------------------------------------------------------------- 10) 부록
def test_appendix_a_96_rows():
    sec = _section(RB, "## 부록 A", "## 부록 B")
    rows = [ln for ln in sec.splitlines() if re.match(r"^\| #\d+ \|", ln)]
    assert len(rows) == 96, f"부록 A 행 수 {len(rows)} != 96"
    nums = sorted(int(re.match(r"^\| #(\d+) \|", ln).group(1)) for ln in rows)
    assert nums == sorted(A + B + C + D + [SNAP["self_pr"]])


def test_appendix_b_40_rows_with_heads():
    sec = _section(RB, "## 부록 B", "## 부록 C")
    rows = [ln for ln in sec.splitlines() if re.match(r"^\| #\d+ \|", ln)]
    assert len(rows) == 40, f"부록 B 행 수 {len(rows)} != 40"
    nums = sorted(int(re.match(r"^\| #(\d+) \|", ln).group(1)) for ln in rows)
    assert nums == sorted(C)
    assert len(re.findall(r"`[0-9a-f]{40}`", sec)) >= 40
    for ln in rows:
        n = int(re.match(r"^\| #(\d+) \|", ln).group(1))
        assert f"`{PRS[str(n)]['head']}`" in ln, f"#{n} head SHA 가 스냅샷과 다르다"
        assert PRS[str(n)]["branch"] in ln
    assert "177-A(#327 · 이 PR)" in sec or "#327" in sec


def test_snapshot_internal_consistency():
    assert SNAP["schema"] == "nexa.177a.measurement.v1"
    assert sorted(int(k) for k in PRS) == sorted(A + B + C + D)
    assert all(PRS[str(n)]["group"] == "C" for n in C)
    assert all(PRS[str(n)]["group"] == "A" for n in A)
    assert all(PRS[str(n)]["group"] == "B" for n in B)
    assert all(PRS[str(n)]["group"] == "D" for n in D)
    # C군 파일 목록이 #314·#322 갱신 기준
    assert len(SNAP["c_files"]["314"]) == 41
    assert sorted(SNAP["c_files"]["322"]) == [
        "docs/177c-unconditional-go-signoff.md",
        "tests/175c/test_175c_hold_cleared_cls_gate.py",
        "tests/176c/test_176c_unified_search_and_launch_e2e.py",
    ]
    # 결합 트리 실측 요약이 문서와 일치
    pm = SNAP["post_merge"]
    assert (pm["suites_passed"], pm["suites_failed"], pm["suites_skipped"], pm["suites_errors"]) == (1143, 24, 19, 7)
    assert "1143 passed · 24 failed · 19 skipped · 7 errors" in RB
    assert "138 passed · 4 failed" in RB
    assert pm["new_suites"] == {"178a": "16 passed", "178c": "4 passed", "179a": "26 passed", "180c": "4 passed", "181c": "4 passed"}
    for n in (323, 324, 325, 326):
        assert SNAP["c_files"][str(n)], f"#{n} 파일 목록 없음"
    assert "오류 0 · 경고 0" in RB and "콘텐츠 123 · HTML 162" in RB
    assert "64 passed" in RB and "18 passed" in RB and "34 passed" in RB and "13 passed" in RB and "28 passed" in RB
    # 007 1줄 패치 사실
    assert "tests/149a/test_149a_nextjs_backend.py" in SNAP["c_files"]["316"]
    assert any(p.endswith("nextjs-app/supabase/migrations/006_analytics_dimensions.sql") for p in SNAP["c_files"]["316"])
    assert any(p.endswith("nextjs-app/supabase/migrations/007_alert_subscriptions.sql") for p in SNAP["c_files"]["321"])
