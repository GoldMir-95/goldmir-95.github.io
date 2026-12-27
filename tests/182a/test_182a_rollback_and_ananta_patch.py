#!/usr/bin/env python3
"""182-A — PR #327 결합 실측 소견 2건 완결 회귀 테스트.

    python3 -m pytest tests/182a/ -q

검증 범위 (네트워크 0 · 저장소 파일과 PR 스냅샷 fixture 만 읽는다)
  1) docs/182a-007-rollback-and-ananta-patch.md — 마커 블록 · 실행/병합 없음 고지 · 007 롤백 SQL
  2) 007 롤백 SQL 을 pglast 로 구문 검증하고, PR #321 007 DDL fixture(fixture/pr321_007_alert_subscriptions.sql)
     이 만든 객체(테이블·제약·코멘트·인덱스·함수·트리거·정책·권한)와 누락·과잉 없이 1:1 대조
  3) 롤백 SQL 의 역순(트리거 → 정책 → 인덱스 → 테이블 → 함수) · 전 문장 IF EXISTS · public. 한정 ·
     begin/rollback 트랜잭션 · 001~006 객체 무영향
  4) 전체 롤백 순서 007 → 006 → 005 → 004 → 003 → 143a → 001 · 검증 체크리스트 SQL 은 읽기 전용 SELECT
  5) 176a_ananta_home_link_compat.patch — PR #320 검증기(fixture) 원문 대조 · unified diff · 임시 git 저장소에
     git apply --check/apply · 컴파일 · 패치 전/후 check_ananta_hub() 동적 실측({{BASE}}/ · {{BASE}}/ko/ 양쪽 PASS,
     다른 경로는 FAIL)
  6) 양쪽 허용 근거 — scripts/build.py 홈 링크 계약 href="{{BASE}}/" · PR #295 페이지(가능하면 git object 로 대조)
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

try:
    import pglast  # type: ignore
    from pglast import enums as pg_enums  # type: ignore
except Exception:  # pragma: no cover - pglast 미설치 환경
    pglast = None
    pg_enums = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOC = ROOT / "docs" / "182a-007-rollback-and-ananta-patch.md"
PATCH = HERE / "patches" / "176a_ananta_home_link_compat.patch"
FIX_176 = HERE / "fixtures" / "pr320_validate_ananta_launch_ready.py"
FIX_007 = HERE / "fixtures" / "pr321_007_alert_subscriptions.sql"
SNAP = json.loads((HERE / "snapshot_pr_refs.json").read_text(encoding="utf-8"))

DOC_TEXT = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
PATCH_TEXT = PATCH.read_text(encoding="utf-8") if PATCH.exists() else ""
FIX_176_TEXT = FIX_176.read_text(encoding="utf-8") if FIX_176.exists() else ""
FIX_007_TEXT = FIX_007.read_text(encoding="utf-8") if FIX_007.exists() else ""

ROLLBACK_RE = re.compile(
    r"<!-- 182a:007-rollback-sql:start -->\s*```sql\n(.*?)```\s*<!-- 182a:007-rollback-sql:end -->",
    re.S,
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rollback_sql() -> str:
    m = ROLLBACK_RE.search(DOC_TEXT)
    assert m, "문서에서 182a:007-rollback-sql 마커 블록을 찾지 못했습니다"
    return m.group(1)


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True)


def _git_object_exists(oid: str) -> bool:
    if not (ROOT / ".git").exists():
        return False
    return _git(["cat-file", "-e", oid], ROOT).returncode == 0


# --------------------------------------------------------------------------- 1) 문서
def test_document_exists_and_markers():
    assert DOC.exists(), "docs/182a-007-rollback-and-ananta-patch.md 없음"
    assert len(DOC_TEXT) > 8000, f"문서가 너무 짧다: {len(DOC_TEXT)}"
    assert DOC_TEXT.count("<!-- 182a:007-rollback-sql:start -->") == 1
    assert DOC_TEXT.count("<!-- 182a:007-rollback-sql:end -->") == 1
    assert re.search(r"^(<<<<<<<|=======|>>>>>>>)", DOC_TEXT, re.M) is None
    assert "[Phase A3 · 182-A]" in DOC_TEXT
    assert "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662" in DOC_TEXT
    assert "feat/182a-007-rollback-and-ananta-patch" in DOC_TEXT


def test_document_states_no_merge_deploy_close():
    assert "Draft PR · 병합·운영 배포·PR close 없음" in DOC_TEXT
    assert "병합·운영 배포·PR close" in DOC_TEXT
    assert "운영 배포 0건" in DOC_TEXT and "PR close 0건" in DOC_TEXT
    assert "실제 Supabase/Postgres 실행 0건" in DOC_TEXT
    assert "실행 이력 없음" in DOC_TEXT or "적용된 적이 없다" in DOC_TEXT


def test_snapshot_matches_fixtures():
    assert SNAP["base_source"] == "d6fb7c82cd3a373ac4ffbe66b878d5d30999a662"
    assert SNAP["prs"]["320"]["head"] == "60f6f7652e989d967c68fc9968170a8403c2a0c4"
    assert SNAP["prs"]["321"]["head"] == "008ca0fef9d29602be57851db0e2584e51c50833"
    assert SNAP["prs"]["318"]["head"] == "99edb771c3757651cd9ae6d01087bbeac2529f8f"
    assert SNAP["prs"]["327"]["head"] == "c8c530dd6bce7227bc9350c675ef4edac58d507d"
    assert SNAP["prs"]["295"]["head"] == "bc3350a1fac515f75cb9ae216273c1a3e95b0de0"
    assert _sha256(FIX_176) == SNAP["prs"]["320"]["files"]["scripts/validate_ananta_launch_ready.py"]["sha256"]
    assert _sha256(FIX_007) == SNAP["prs"]["321"]["files"]["nextjs-app/supabase/migrations/007_alert_subscriptions.sql"]["sha256"]
    assert _sha256(PATCH) == SNAP["patch"]["sha256"]
    assert len(FIX_176_TEXT.splitlines()) == 966
    assert len(FIX_007_TEXT.splitlines()) == 229


def test_fixtures_match_git_objects_when_available():
    """로컬 clone 처럼 PR blob 이 있는 환경이면 fixture 가 그 blob 과 같은지 대조한다(없으면 skip)."""
    blob_320 = SNAP["prs"]["320"]["files"]["scripts/validate_ananta_launch_ready.py"]["blob"]
    blob_321 = SNAP["prs"]["321"]["files"]["nextjs-app/supabase/migrations/007_alert_subscriptions.sql"]["blob"]
    if not _git_object_exists(blob_320):
        pytest.skip("PR #320 blob 이 이 clone 에 없다 — fixture sha256 대조로 갈음")
    shown = _git(["show", blob_320], ROOT)
    assert shown.returncode == 0
    assert hashlib.sha256(shown.stdout.encode("utf-8")).hexdigest() == _sha256(FIX_176)
    if _git_object_exists(blob_321):
        shown2 = _git(["show", blob_321], ROOT)
        assert hashlib.sha256(shown2.stdout.encode("utf-8")).hexdigest() == _sha256(FIX_007)


# --------------------------------------------------------------------------- 2) 007 롤백 SQL
def test_rollback_sql_block_structure():
    sql = _rollback_sql()
    assert sql.lstrip().startswith("begin;"), "롤백 블록은 begin; 으로 시작해야 한다"
    assert re.search(r"^rollback;\s*--\s*검토 후 commit;\s*$", sql, re.M), "마지막 줄은 rollback; -- 검토 후 commit; 이어야 한다"
    assert "commit;" not in sql.replace("-- 검토 후 commit;", "")
    # 주석을 뺀 문장 본문에 drop 외의 변경 DDL/DML 이 없어야 한다
    body = re.sub(r"--[^\n]*", "", sql)
    for kw in ("insert ", "update ", "delete ", "truncate ", "alter ", "create ", "grant ", "revoke "):
        assert kw not in body.lower(), f"롤백 SQL 에 예상 밖 문장: {kw}"


@pytest.mark.skipif(pglast is None, reason="pglast 미설치 — PostgreSQL 파서 구문 검사 skip")
def test_rollback_sql_parses_with_pglast():
    sql = _rollback_sql()
    stmts = pglast.parse_sql(sql)
    assert len(stmts) == 9, f"문장 수 기대 9 실제 {len(stmts)}"
    assert pg_enums.TransactionStmtKind(stmts[0].stmt.kind) == pg_enums.TransactionStmtKind.TRANS_STMT_BEGIN
    assert pg_enums.TransactionStmtKind(stmts[-1].stmt.kind) == pg_enums.TransactionStmtKind.TRANS_STMT_ROLLBACK
    drops = [s.stmt for s in stmts[1:-1]]
    assert all(type(s).__name__ == "DropStmt" for s in drops)
    assert all(s.missing_ok is True for s in drops), "모든 drop 에 IF EXISTS(missing_ok) 가 있어야 한다"
    kinds = [pg_enums.ObjectType(s.removeType).name for s in drops]
    assert kinds == [
        "OBJECT_TRIGGER", "OBJECT_POLICY",
        "OBJECT_INDEX", "OBJECT_INDEX", "OBJECT_INDEX",
        "OBJECT_TABLE", "OBJECT_FUNCTION",
    ], kinds


def _ddl_objects(sql_text: str) -> dict:
    code = re.sub(r"--[^\n]*", "", sql_text)
    m_tbl = re.search(r"create table if not exists\s+(public\.\w+)\s*\(", code, re.I)
    assert m_tbl, "007 DDL 에서 create table 을 찾지 못했습니다"
    table = m_tbl.group(1)
    constraints = re.findall(r"^\s*constraint\s+(\w+)", code, re.M)
    indexes = re.findall(r"create (?:unique )?index if not exists\s+(\w+)", code)
    functions = re.findall(r"create or replace function\s+(public\.\w+\(\))", code)
    triggers = re.findall(r"create trigger\s+(\w+)", code)
    policies = re.findall(r"create policy\s+(\w+)", code)
    comments = re.findall(r"comment on (table|column)\s+(public\.\w+(?:\.\w+)?)", code)
    has_pk = bool(re.search(r"\bprimary key\b", code, re.I))
    return {
        "table": table,
        "constraints": constraints,
        "pk": has_pk,
        "indexes": indexes,
        "functions": functions,
        "triggers": triggers,
        "policies": policies,
        "comments": comments,
    }


def test_007_fixture_ddl_inventory():
    objs = _ddl_objects(FIX_007_TEXT)
    exp = SNAP["objects_007"]
    assert objs["table"] == exp["table"] == "public.alert_subscriptions"
    assert sorted(objs["constraints"]) == sorted(c for c in exp["constraints"] if c != "alert_subscriptions_pkey")
    assert objs["pk"] is True and "alert_subscriptions_pkey" in exp["constraints"]
    assert sorted(objs["indexes"]) == sorted(exp["indexes"])
    assert objs["functions"] == ["public.alert_subscriptions_guard()"] == [exp["function"]]
    assert objs["triggers"] == [exp["trigger"]]
    assert objs["policies"] == [exp["policy"]]
    table_comments = [c for c in objs["comments"] if c[0] == "table"]
    col_comments = [c for c in objs["comments"] if c[0] == "column"]
    assert len(table_comments) == 1 and len(col_comments) == 6
    for col in exp["columns_with_comment"]:
        assert ("column", f"public.alert_subscriptions.{col}") in objs["comments"]
    # 외래키 0 · 다른 스키마 참조 0
    assert re.search(r"\breferences\b", re.sub(r"--[^\n]*", "", FIX_007_TEXT), re.I) is None
    assert exp["foreign_keys"] == 0
    # 컬럼 9개
    for col in exp["columns"]:
        assert re.search(rf"^\s*{re.escape(col)}\s+", re.sub(r"--[^\n]*", "", FIX_007_TEXT), re.M), col


@pytest.mark.skipif(pglast is None, reason="pglast 미설치 skip")
def test_rollback_targets_match_007_ddl_without_gap_or_extra():
    objs = _ddl_objects(FIX_007_TEXT)
    stmts = pglast.parse_sql(_rollback_sql())
    drops = [s.stmt for s in stmts[1:-1]]
    seen = {"trigger": [], "policy": [], "index": [], "table": [], "function": []}
    for s in drops:
        kind = pg_enums.ObjectType(s.removeType).name
        names = [[p.sval for p in obj] if isinstance(obj, tuple) else [p.sval for p in obj.objname] for obj in s.objects]
        assert all(n[0] == "public" for n in names), names
        if kind == "OBJECT_TRIGGER":
            assert all(len(n) == 3 and f"public.{n[1]}" == objs["table"] for n in names)
            seen["trigger"] += [n[2] for n in names]
        elif kind == "OBJECT_POLICY":
            assert all(len(n) == 3 and f"public.{n[1]}" == objs["table"] for n in names)
            seen["policy"] += [n[2] for n in names]
        elif kind == "OBJECT_INDEX":
            seen["index"] += [n[1] for n in names]
        elif kind == "OBJECT_TABLE":
            seen["table"] += [".".join(n) for n in names]
        elif kind == "OBJECT_FUNCTION":
            seen["function"] += [f"{'.'.join(n)}()" for n in names]
        else:
            pytest.fail(f"예상 밖 drop 종류: {kind}")
    assert seen["trigger"] == objs["triggers"]
    assert seen["policy"] == objs["policies"]
    assert seen["index"] == objs["indexes"]  # 역순: auth_game → browser_game → game_updated
    assert seen["table"] == [objs["table"]]
    assert seen["function"] == objs["functions"]


@pytest.mark.skipif(pglast is None, reason="pglast 미설치 skip")
def test_rollback_is_strict_reverse_order():
    stmts = pglast.parse_sql(_rollback_sql())
    order = [pg_enums.ObjectType(s.stmt.removeType).name for s in stmts[1:-1]]
    last = {k: max(i for i, v in enumerate(order) if v == k) for k in set(order)}
    first = {k: min(i for i, v in enumerate(order) if v == k) for k in set(order)}
    assert last["OBJECT_TRIGGER"] < first["OBJECT_TABLE"]
    assert last["OBJECT_POLICY"] < first["OBJECT_TABLE"]
    assert last["OBJECT_INDEX"] < first["OBJECT_TABLE"]
    assert last["OBJECT_TABLE"] < first["OBJECT_FUNCTION"], "함수는 트리거·테이블을 내린 뒤 마지막에"
    assert first["OBJECT_TRIGGER"] == 0


def test_rollback_does_not_touch_other_migrations():
    sql = _rollback_sql()
    for name in ("search_events", "page_views", "page_events", "lfg_posts", "gamer_profiles", "lfg_reports",
                 "user_blocks", "gamer_identity_cards", "game_tips", "game_tip_votes", "game_tip_features",
                 "auth.users", "schema "):
        assert name not in sql, f"007 롤백이 다른 마이그레이션 객체를 건드린다: {name}"
    drops = re.findall(r"^\s*drop\s+\w+(?:\s+\w+)?\s+if exists\s+([^;]+);", sql, re.M | re.I)
    assert len(drops) == 7, drops


def test_document_object_counts_match_fixture():
    assert "컬럼 9" in DOC_TEXT
    assert "제약 7(PK 1 + CHECK 6)" in DOC_TEXT
    assert "코멘트 7" in DOC_TEXT
    assert "인덱스 3" in DOC_TEXT
    assert "외래키 0" in DOC_TEXT
    objs = _ddl_objects(FIX_007_TEXT)
    for c in objs["constraints"]:
        assert c in DOC_TEXT, f"문서에 제약 이름 누락: {c}"
    for idx in objs["indexes"]:
        assert idx in DOC_TEXT, f"문서에 인덱스 이름 누락: {idx}"
    assert objs["triggers"][0] in DOC_TEXT
    assert objs["policies"][0] in DOC_TEXT
    assert "public.alert_subscriptions_guard()" in DOC_TEXT
    for col in SNAP["objects_007"]["columns"]:
        assert f"`{col}`" in DOC_TEXT, f"문서에 컬럼 누락: {col}"
    # 007 파일의 멱등 DDL 문구 인용
    assert "create table if not exists" in DOC_TEXT
    assert "503 storage_error" in DOC_TEXT


# --------------------------------------------------------------------------- 3) 전체 순서 · 체크리스트
def test_full_rollback_order_007_to_001():
    sec = DOC_TEXT[DOC_TEXT.find("## 4."):DOC_TEXT.find("## 5.")]
    assert sec, "§4 전체 롤백 순서 절이 없다"
    rows = re.findall(r"^\|\s*(\d+)\s*\|\s*`([^`]+)`\s*\|", sec, re.M)
    assert [r[0] for r in rows] == [str(i) for i in range(1, 8)], rows
    assert [Path(r[1]).name for r in rows] == [
        "007_alert_subscriptions.sql",
        "006_analytics_dimensions.sql",
        "005_gamer_identity_cards.sql",
        "004_lfg_realtime_and_manner.sql",
        "003_lfg_and_profiles.sql",
        "143a_ugc_tips.sql",
        "001_init_production.sql",
    ]
    assert "007 → 006 → 005 → 004 → 003 → 143a → 001" in DOC_TEXT
    assert "001 → 143a → 003 → 004 → 005 → 006 → 007" in DOC_TEXT
    assert "002 결번" in DOC_TEXT
    # 174-A 문서 절 매핑(006→§5.1 … 001→§5.5, 143a→§5.6)
    for ref in ("174-A §5.1", "174-A §5.2", "174-A §5.3", "174-A §5.4", "174-A §5.5", "174-A §5.6"):
        assert ref in sec, ref
    assert "174-A" in DOC_TEXT and "수정하지 않았다" in DOC_TEXT


@pytest.mark.skipif(pglast is None, reason="pglast 미설치 skip")
def test_checklist_sql_is_read_only_select():
    sec = DOC_TEXT[DOC_TEXT.find("### 3.3"):DOC_TEXT.find("## 4.")]
    assert sec
    snippets = re.findall(r"`(select [^`]+;)`", sec, re.I)
    assert len(snippets) >= 4, snippets
    for snip in snippets:
        stmts = pglast.parse_sql(snip)
        assert len(stmts) == 1 and type(stmts[0].stmt).__name__ == "SelectStmt", snip
    for token in ("to_regclass('public.alert_subscriptions')", "pg_policies", "pg_trigger", "pg_proc", "pg_class"):
        assert token in sec, f"체크리스트에 {token} 확인 SQL 이 없다"
    assert "무영향" in sec and "재적용" in sec


def test_checklist_has_expected_value_table():
    sec = DOC_TEXT[DOC_TEXT.find("### 3.3"):DOC_TEXT.find("## 4.")]
    rows = re.findall(r"^\|\s*(\d+)\s*\|", sec, re.M)
    assert [int(x) for x in rows] == list(range(1, 11)), rows
    assert "| NULL |" in sec or "NULL" in sec
    assert "storage_error" in sec


# --------------------------------------------------------------------------- 4) ANANTA 패치
def test_patch_is_unified_diff_for_pr320_validator():
    assert PATCH.exists()
    assert PATCH_TEXT.startswith("diff --git a/scripts/validate_ananta_launch_ready.py b/scripts/validate_ananta_launch_ready.py\n")
    assert "--- a/scripts/validate_ananta_launch_ready.py\n" in PATCH_TEXT
    assert "+++ b/scripts/validate_ananta_launch_ready.py\n" in PATCH_TEXT
    hunks = re.findall(r"^@@ -(\d+),(\d+) \+(\d+),(\d+) @@", PATCH_TEXT, re.M)
    assert hunks == [("542", "8", "542", "8")], hunks
    added = [l for l in PATCH_TEXT.splitlines() if l.startswith("+") and not l.startswith("+++")]
    removed = [l for l in PATCH_TEXT.splitlines() if l.startswith("-") and not l.startswith("---")]
    assert len(added) == 2 and len(removed) == 2, (added, removed)
    assert any('(?:ko/)?' in l for l in added) and any("{{BASE}}/ 또는 {{BASE}}/ko/" in l for l in added)
    assert any("/ko/" in l for l in removed)
    assert PATCH_TEXT.count("diff --git ") == 1
    # 다른 파일 경로가 패치에 없어야 한다
    paths = re.findall(r"^(?:diff --git a/(\S+) b/|(?:---|\+\+\+) [ab]/(\S+))", PATCH_TEXT, re.M)
    flat = {p for tup in paths for p in tup if p}
    assert flat == {"scripts/validate_ananta_launch_ready.py"}, flat


def test_patch_old_lines_match_pr320_fixture():
    lines = FIX_176_TEXT.splitlines()
    assert lines[544].strip() == "if not re.search(r'href=\"\\{\\{BASE\\}\\}/ko/\"', html):", lines[544]
    assert lines[545].strip() == 'probs.append("NEXA 홈 링크({{BASE}}/ko/) 없음")', lines[545]
    assert "def check_ananta_hub(root: Path, build_mod, config: dict) -> list[dict]:" in FIX_176_TEXT
    # PR #320 원문은 {{BASE}}/ 만 있는 페이지를 FAIL 로 판정한다(기준선 재현)
    assert "href=\"\\{\\{BASE\\}\\}/ko/\"" in FIX_176_TEXT
    assert SNAP["prs"]["320"]["files"]["scripts/validate_ananta_launch_ready.py"]["html_link_lines"] == [545, 546]


def _make_patched_tree(tmp: Path) -> Path:
    (tmp / "scripts").mkdir()
    target = tmp / "scripts" / "validate_ananta_launch_ready.py"
    shutil.copy(FIX_176, target)
    assert _git(["init", "-q"], tmp).returncode == 0
    chk = _git(["apply", "--check", str(PATCH)], tmp)
    assert chk.returncode == 0, f"git apply --check 실패: {chk.stderr}"
    app = _git(["apply", str(PATCH)], tmp)
    assert app.returncode == 0, f"git apply 실패: {app.stderr}"
    return target


def test_patch_applies_cleanly_to_pr320_file_in_temp_git_repo():
    with tempfile.TemporaryDirectory() as td:
        target = _make_patched_tree(Path(td))
        patched = target.read_text(encoding="utf-8")
        compile(patched, str(target), "exec")
        old_lines = FIX_176_TEXT.splitlines()
        new_lines = patched.splitlines()
        assert len(old_lines) == len(new_lines) == 966
        changed = [i for i, (a, b) in enumerate(zip(old_lines, new_lines)) if a != b]
        assert changed == [544, 545], changed
        assert "r'href=\"\\{\\{BASE\\}\\}/(?:ko/)?\"'" in new_lines[544]
        assert 'NEXA 홈 링크({{BASE}}/ 또는 {{BASE}}/ko/) 없음' in new_lines[545]
        # 패치 산출물이 문서 §5.2 diff 블록과 같은 변경 라인을 보여 준다
        assert "r'href=\"\\{\\{BASE\\}\\}/(?:ko/)?\"'" in DOC_TEXT
        assert "NEXA 홈 링크({{BASE}}/ 또는 {{BASE}}/ko/) 없음" in DOC_TEXT


def test_patch_does_not_apply_to_current_source_without_file():
    # source 에는 scripts/validate_ananta_launch_ready.py 가 아직 없다(PR #320 전용) — 적용 대상 아님을 확인
    assert not (ROOT / "scripts" / "validate_ananta_launch_ready.py").exists()
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "scripts").mkdir()
        _git(["init", "-q"], Path(td))
        chk = _git(["apply", "--check", str(PATCH)], Path(td))
        assert chk.returncode != 0


# --------------------------------------------------------------------------- 5) 동적 PASS 실측
_HUB_HTML = """<!doctype html><html lang="ko" data-theme="light" data-nxs-game="ananta"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ANANTA(무한대) 허브 | NEXA</title>
<meta name="description" content="ANANTA(무한대) 계산기·지도·캐릭터 허브.">
<meta name="google-adsense-account" content="ca-pub-5619557886268899">
<link rel="canonical" href="{{ORIGIN}}{{BASE}}/ananta/">
<link rel="alternate" hreflang="ko" href="{{ORIGIN}}{{BASE}}/ananta/">
<link rel="alternate" hreflang="x-default" href="{{ORIGIN}}{{BASE}}/ananta/">
<meta property="og:title" content="ANANTA(무한대) 허브 | NEXA">
<meta property="og:image" content="{{ORIGIN}}{{BASE}}/assets/img/og-default.png">
<meta property="og:image:alt" content="ANANTA(무한대) 허브 | NEXA">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"WebApplication","name":"NEXA ANANTA(무한대) 허브","url":"{{ORIGIN}}{{BASE}}/ananta/","dateModified":"2026-12-27"}</script>
</head><body><header class="nx-top">{{NAV}}<button data-nx-nav-toggle>메뉴</button></header>
<main><a class="nx-brand" href="HOME_LINK" aria-label="NEXA 홈">NEXA</a>
<a class="card" id="tab-calc" href="#tab-calc">계산기</a>
<a class="card" id="tab-map" href="#tab-map">지도</a>
<a class="card" id="tab-chars" href="#tab-chars">캐릭터</a>
<p>공식 출처: <a href="https://www.anantagame.com/" rel="noopener" target="_blank">ANANTA 공식 사이트</a></p></main></body></html>
"""


class _StubBuild:
    EXTRA_APPS = {"ananta": {}}

    @staticmethod
    def extra_app_contract_missing(slug):
        return []


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _html_basics(mod, link: str) -> tuple[str, list[str]]:
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "site" / "extra" / "ananta").mkdir(parents=True)
        (t / "data").symlink_to(ROOT / "data", target_is_directory=True)
        (t / "site" / "static").symlink_to(ROOT / "site" / "static", target_is_directory=True)
        (t / "site" / "extra" / "ananta" / "index.html").write_text(
            _HUB_HTML.replace("HOME_LINK", link), encoding="utf-8")
        res = mod.check_ananta_hub(t, _StubBuild, {})
        c = next(c for c in res if c["id"] == "ananta_hub.html_basics")
        return c["status"], c["details"]


def test_patched_validator_passes_both_home_link_forms_and_rejects_others():
    with tempfile.TemporaryDirectory() as td:
        patched_path = _make_patched_tree(Path(td))
        old = _load_module(FIX_176, "val_176a_pristine")
        new = _load_module(patched_path, "val_176a_patched")

        # 기준선 재현: PR #320 원문은 {{BASE}}/ 를 FAIL 로 판정한다
        status, details = _html_basics(old, "{{BASE}}/")
        assert status == "FAIL" and any("{{BASE}}/ko/" in d for d in details), (status, details)
        # 원문에서도 {{BASE}}/ko/ 는 PASS
        assert _html_basics(old, "{{BASE}}/ko/")[0] == "PASS"

        # 패치 후: 양쪽 모두 PASS
        assert _html_basics(new, "{{BASE}}/")[0] == "PASS"
        assert _html_basics(new, "{{BASE}}/ko/")[0] == "PASS"

        # 음성 대조: 다른 경로·자산 링크는 홈 링크로 인정하지 않는다
        for bad in ("{{BASE}}/lol/", "{{BASE}}/assets/x", "{{ORIGIN}}{{BASE}}/ananta/"):
            status, details = _html_basics(new, bad)
            assert status == "FAIL", (bad, status, details)
            assert any("NEXA 홈 링크({{BASE}}/ 또는 {{BASE}}/ko/) 없음" in d for d in details), details


def test_source_and_pr295_pages_justify_both_forms():
    # 현재 source 페이지는 {{BASE}}/ko/ — 패치 정규식·원문 정규식 모두 통과
    src_html = (ROOT / "site" / "extra" / "ananta" / "index.html").read_text(encoding="utf-8")
    assert 'href="{{BASE}}/ko/"' in src_html
    new_pat = re.compile(r'href="\{\{BASE\}\}/(?:ko/)?"')
    old_pat = re.compile(r'href="\{\{BASE\}\}/ko/"')
    assert new_pat.search(src_html) and old_pat.search(src_html)
    src_sha = hashlib.sha256((ROOT / "site" / "extra" / "ananta" / "index.html").read_bytes()).hexdigest()
    assert src_sha == SNAP["source_files"]["site/extra/ananta/index.html"]["sha256"]

    # build.py 계약: "허브 홈 링크" 패턴은 href="{{BASE}}/" (닫는 따옴표까지)
    build_py = (ROOT / "scripts" / "build.py").read_text(encoding="utf-8")
    assert '("허브 홈 링크", (r\'href="\\{\\{BASE\\}\\}/"\',)),' in build_py
    assert hashlib.sha256((ROOT / "scripts" / "build.py").read_bytes()).hexdigest() == SNAP["source_files"]["scripts/build.py"]["sha256"]

    # PR #295 페이지의 홈 링크는 {{BASE}}/ — 패치 정규식은 통과, 원문 정규식은 FAIL
    blob_295 = "cf293a550b5540ba90ebc7a5b78f24a1d49420ab"
    if not _git_object_exists(blob_295):
        pytest.skip("PR #295 blob 이 이 clone 에 없다 — snapshot 의 home_link 기록으로 갈음")
    pr295_html = _git(["show", blob_295], ROOT).stdout
    assert hashlib.sha256(pr295_html.encode("utf-8")).hexdigest() == SNAP["prs"]["295"]["files"]["site/extra/ananta/index.html"]["sha256"]
    assert 'href="{{BASE}}/"' in pr295_html
    assert new_pat.search(pr295_html) is not None
    assert old_pat.search(pr295_html) is None, "PR #295 페이지에는 {{BASE}}/ko/ 가 없어 PR #320 원문이 FAIL 한다"


def test_doc_explains_patch_basis_and_limits():
    for phrase in (
        "허브 홈 링크", 'href="{{BASE}}/"', 'href="{{BASE}}/ko/"',
        "f9a01152c776688fb8b531f0962be9caea98d542", "60f6f7652e989d967c68fc9968170a8403c2a0c4",
        "git apply --check", "PR #320 판본", "원본 무수정",
        "PR #318", "cc68f74ace7491b3fd1fe34c5cc0845b14f25f58",
    ):
        assert phrase in DOC_TEXT, phrase
    sec = DOC_TEXT[DOC_TEXT.find("### 5.4"):DOC_TEXT.find("## 6.")]
    assert "FAIL" in sec and "PASS" in sec
    assert '`href="{{BASE}}/lol/"`' in sec and '`href="{{BASE}}/assets/x"`' in sec
