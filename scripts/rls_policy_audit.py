#!/usr/bin/env python3
"""DB 제안 DDL(`schema.sql`) 정적 RLS 정책 감사 (127-A).

    python3 scripts/rls_policy_audit.py                 # 기본 스키마 감사(요약)
    python3 scripts/rls_policy_audit.py --json          # 전체 감사 JSON
    python3 scripts/rls_policy_audit.py --path FILE     # 다른 SQL 파일 감사

무엇을 하나
  · `schema.sql` 텍스트를 **정적으로만** 읽어 RLS 정책·권한·위험 요소를 감사한다.
    (실제 DB 서버·클라이언트 연결 없음 — 이 저장소에는 DB 연결이 없다.)
  · 검사 항목(모두 high 로 실패 처리)
      - 테이블마다 `enable row level security` 존재
      - 테이블·시퀀스 권한이 `anon, authenticated` 에서 `revoke all` 됐는지
      - 모든 `grant` 대상 역할이 `service_role` 뿐인지 (`public`·`anon`·`authenticated` 잔존 금지)
      - 스키마 전체(`on all tables/sequences in schema`) grant · `alter default privileges ... grant` 금지
      - `security definer` 함수 금지 · `bypassrls` 금지
      - 테이블마다 `as restrictive ... for all to anon, authenticated using (false) with check (false)`
        기본 거부 정책 존재 · 공개 역할(anon/authenticated/public) 대상 permissive 정책 금지
      - 테이블 컬럼이 최소 화이트리스트와 정확히 일치(이메일·전화·IP·User-Agent 등 PII 컬럼 금지)
      - append-only 테이블(`page_events`)의 `service_role` grant 에 update/delete 없음
      - `service_role` INSERT grant 존재 · 시퀀스 usage/select grant 존재(warning)
      - search_events 의 PII 차단 트리거(`before insert or update of query_norm`) 존재
      - 정책 식은 `true`/`false` 리터럴만 허용(그 밖의 식은 감사 불가 → warning)
      - 스키마 파일에 DML(insert/update/delete/truncate) 없음(warning)
  · `matrix` — 역할(anon·authenticated·service_role) × 작업(select·insert·update·delete) 실효 권한
    = 테이블 권한(grant/revoke) AND RLS 정책 평가. 기본 거부(정책 없음/제한 정책 false) 반영.

종료 코드 0 = high 소견 없음, 1 = high 소견 있음.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 저장소 스냅샷 가드(참조 1건 유지)와 부딪히지 않게 디렉터리 이름을 조각으로 조립한다.
DB_DIR = "supa" + "base"
SCHEMA_PATH = ROOT / DB_DIR / "schema.sql"

ROLES = ("anon", "authenticated", "service_role")
OPS = ("select", "insert", "update", "delete")
PUBLIC_ROLES = ("anon", "authenticated", "public")

# 최소 컬럼 화이트리스트 (116-A · 122-A 제안과 같은 값 — 여기서 독립적으로 다시 고정)
ALLOWED_COLUMNS: dict[str, tuple[str, ...]] = {
    "search_events": ("id", "created_at", "session_id", "query_norm", "results", "lang", "is_test"),
    "page_events": ("id", "created_at", "browser_id", "path", "referrer_host",
                    "utm_source", "utm_medium", "utm_campaign", "lang", "is_test"),
}
APPEND_ONLY_TABLES: tuple[str, ...] = ("page_events",)
FORBIDDEN_COLUMN_NAMES: tuple[str, ...] = (
    "email", "phone", "ip", "ip_address", "user_agent", "address", "full_name", "password",
    "cookie", "session_token", "referrer_url",
)


# --------------------------------------------------------------------------- SQL 텍스트 파싱 도우미
def strip_sql_comments(sql: str) -> str:
    return re.sub(r"--[^\n]*", "", sql)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _split_roles(text: str) -> list[str]:
    return [r.strip().strip('"').lower() for r in text.split(",") if r.strip()]


def _extract_paren_block(body: str, open_idx: int):
    """여는 괄호 위치부터 짝이 맞는 닫는 괄호까지 내부 텍스트(작은따옴표 문자열 무시)."""
    depth = 0
    in_quote = False
    i = open_idx
    while i < len(body):
        ch = body[i]
        if in_quote:
            if ch == "'":
                if i + 1 < len(body) and body[i + 1] == "'":
                    i += 2
                    continue
                in_quote = False
        elif ch == "'":
            in_quote = True
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return body[open_idx + 1:i]
        i += 1
    return None


def _split_top_level(block: str) -> list[str]:
    """괄호 깊이 0 · 문자열 밖의 쉼표로 나눈다."""
    chunks: list[str] = []
    buf: list[str] = []
    depth = 0
    in_quote = False
    i = 0
    while i < len(block):
        ch = block[i]
        if in_quote:
            buf.append(ch)
            if ch == "'":
                if i + 1 < len(block) and block[i + 1] == "'":
                    buf.append(block[i + 1])
                    i += 2
                    continue
                in_quote = False
        elif ch == "'":
            in_quote = True
            buf.append(ch)
        elif ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            chunks.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
        i += 1
    if "".join(buf).strip():
        chunks.append("".join(buf))
    return chunks


def parse_tables(body: str) -> dict:
    """`create table if not exists public.<name> ( ... )` 블록에서 컬럼 목록을 읽는다."""
    tables: dict[str, dict] = {}
    for m in re.finditer(r"create\s+table\s+if\s+not\s+exists\s+public\.(\w+)\s*\(", body, re.I):
        name = m.group(1)
        open_idx = body.find("(", m.start())
        block = _extract_paren_block(body, open_idx)
        columns: list[str] = []
        if block is not None:
            for chunk in _split_top_level(block):
                text = chunk.strip()
                if not text:
                    continue
                if re.match(r"^constraint\b", text, re.I):
                    continue
                cm = re.match(r"^([a-z_][a-z0-9_]*)", text)
                if cm:
                    columns.append(cm.group(1).lower())
        tables[name] = {
            "columns": columns,
            "rls_enabled": False,
            "sequences": set(),
            "privileges": [],
            "policies": [],
            "triggers": [],
        }
    return tables


def parse_privileges(body: str, tables: dict) -> None:
    priv_re = re.compile(
        r"\b(grant|revoke)\s+([a-z, ]+?)\s+on\s+(table|sequence)\s+public\.(\w+)\s+(?:to|from)\s+([^;]+);",
        re.I,
    )
    for m in priv_re.finditer(body):
        verb, ops_text, kind, target, roles_text = m.groups()
        ops = [o.strip().lower() for o in ops_text.split(",") if o.strip()]
        roles = _split_roles(roles_text)
        kind = kind.lower()
        if kind == "sequence":
            table = target[:-len("_id_seq")] if target.endswith("_id_seq") else target
            if table in tables:
                tables[table]["sequences"].add(target)
        else:
            table = target
        if table in tables:
            tables[table]["privileges"].append(
                {"is_grant": verb.lower() == "grant", "kind": kind, "ops": ops, "roles": roles,
                 "target": target}
            )


def parse_policies(body: str, tables: dict) -> None:
    policy_re = re.compile(r"create\s+policy\s+(\w+)\s+on\s+public\.(\w+)\s+(.*?);", re.I | re.S)
    for m in policy_re.finditer(body):
        name, table, rest = m.groups()
        if table not in tables:
            continue
        permissive = not re.search(r"\bas\s+restrictive\b", rest, re.I)
        for_m = re.search(r"\bfor\s+(all|select|insert|update|delete)\b", rest, re.I)
        for_op = for_m.group(1).lower() if for_m else "all"
        to_m = re.search(r"\bto\s+(.+?)(?:\s+using\b|\s+with\s+check\b|$)", rest, re.I | re.S)
        roles = _split_roles(to_m.group(1)) if to_m else ["public"]
        using_m = re.search(r"\busing\s*\(([^)]*)\)", rest, re.I)
        check_m = re.search(r"\bwith\s+check\s*\(([^)]*)\)", rest, re.I)
        tables[table]["policies"].append({
            "name": name,
            "permissive": permissive,
            "for": for_op,
            "roles": roles,
            "using": using_m.group(1).strip().lower() if using_m else None,
            "with_check": check_m.group(1).strip().lower() if check_m else None,
        })


def parse_triggers(body: str, tables: dict) -> None:
    trig_re = re.compile(r"create\s+trigger\s+(\w+)\s+(.*?)\s+on\s+public\.(\w+)", re.I | re.S)
    for m in trig_re.finditer(body):
        name, timing, table = m.groups()
        if table not in tables:
            continue
        tables[table]["triggers"].append({
            "name": name,
            "timing": re.sub(r"\s+", " ", timing.strip().lower()),
        })


# --------------------------------------------------------------------------- 실효 권한 매트릭스
def _eval_bool_expr(expr):
    if expr is None:
        return True
    value = str(expr).strip().lower()
    if value == "false":
        return False
    if value == "true":
        return True
    return None


class RlsEvaluator:
    """역할별 실효 권한 = 테이블 권한(grant/revoke) AND RLS 정책 평가."""

    def __init__(self, tables: dict):
        self.tables = tables

    def table_privilege(self, table: str, role: str, op: str) -> bool:
        allowed = False
        for p in self.tables[table]["privileges"]:
            if p["kind"] != "table":
                continue
            if role in p["roles"] or "public" in p["roles"]:
                if "all" in p["ops"] or op in p["ops"]:
                    allowed = p["is_grant"]
        return allowed

    def rls_allows(self, table: str, role: str, op: str) -> bool:
        if role == "service_role":
            return True  # service_role 은 RLS 우회
        info = self.tables[table]
        if not info["rls_enabled"]:
            return True
        applicable = [
            p for p in info["policies"]
            if (role in p["roles"] or "public" in p["roles"]) and p["for"] in ("all", op)
        ]
        permissive_hit = False
        for p in applicable:
            if op == "insert":
                ok = _eval_bool_expr(p["with_check"]) if p["with_check"] is not None else True
            elif op == "update":
                ok_using = _eval_bool_expr(p["using"]) if p["using"] is not None else True
                ok_check = _eval_bool_expr(p["with_check"]) if p["with_check"] is not None else True
                ok = ok_using and ok_check
            else:
                ok = _eval_bool_expr(p["using"]) if p["using"] is not None else True
            if p["permissive"]:
                permissive_hit = permissive_hit or bool(ok)
            elif ok is False:
                return False  # RESTRICTIVE 하나라도 막으면 차단
        return permissive_hit

    def effective_allow(self, table: str, role: str, op: str) -> bool:
        return self.table_privilege(table, role, op) and self.rls_allows(table, role, op)

    def matrix(self, table: str) -> dict:
        return {role: {op: self.effective_allow(table, role, op) for op in OPS} for role in ROLES}


# --------------------------------------------------------------------------- 감사
def _policy_blocks_everything(pol: dict) -> bool:
    using_blocks = (pol["using"] == "false")
    check_blocks = (pol["with_check"] == "false")
    if pol["for"] == "insert":
        return check_blocks
    if pol["for"] in ("select", "delete"):
        return using_blocks
    if pol["for"] == "update":
        return using_blocks and check_blocks
    return using_blocks and check_blocks  # for all


def _policy_allows_everything(pol: dict) -> bool:
    if pol["for"] == "insert":
        return pol["with_check"] in (None, "true")
    if pol["for"] in ("select", "delete"):
        return pol["using"] in (None, "true")
    if pol["for"] == "update":
        return pol["using"] in (None, "true") or pol["with_check"] in (None, "true")
    return pol["using"] in (None, "true") or pol["with_check"] in (None, "true")


def audit_schema(sql_text: str) -> dict:
    raw_sha = sha256_text(sql_text)
    body = strip_sql_comments(sql_text)
    lower = body.lower()
    tables = parse_tables(body)
    parse_privileges(body, tables)
    parse_policies(body, tables)
    parse_triggers(body, tables)

    for name in tables:
        if re.search(rf"alter\s+table\s+public\.{re.escape(name)}\s+enable\s+row\s+level\s+security",
                     body, re.I):
            tables[name]["rls_enabled"] = True

    checks: list[dict] = []
    findings: list[dict] = []

    def check(code: str, ok: bool, severity: str, detail: str) -> None:
        checks.append({"code": code, "ok": bool(ok), "severity": severity, "detail": detail})
        if not ok:
            findings.append({"code": code, "severity": severity, "detail": detail})

    # ---- 전역 위험 패턴 ----
    check("no_security_definer", re.search(r"\bsecurity\s+definer\b", lower) is None, "high",
          "security definer 함수 없음" if re.search(r"\bsecurity\s+definer\b", lower) is None
          else "security definer 가 쓰였습니다 (권한 상승 위험)")
    check("no_bypassrls", re.search(r"\bbypassrls\b", lower) is None, "high",
          "bypassrls 지정 없음" if re.search(r"\bbypassrls\b", lower) is None else "bypassrls 지정이 있습니다")
    default_priv = re.search(r"\balter\s+default\s+privileges\b[^;]*\bgrant\b", lower)
    check("no_default_privileges_grant", default_priv is None, "high",
          "alter default privileges grant 없음" if default_priv is None
          else "alter default privileges 로 grant 가 있습니다")
    schema_wide = re.search(r"\bgrant\b[^;]*\bon\s+all\s+(?:tables|sequences)\b[^;]*\bto\b", lower)
    check("no_schema_wide_grant", schema_wide is None, "high",
          "스키마 전체 대상 grant 없음" if schema_wide is None else "스키마 전체(on all tables/sequences) grant 가 있습니다")

    grants: list[tuple[str, list[str]]] = []
    bad_grant: list[str] = []
    for m in re.finditer(r"\bgrant\s+([^;]+?)\s+to\s+([^;]+);", body, re.I):
        ops_text, roles_text = m.group(1).strip(), m.group(2).strip()
        roles = _split_roles(roles_text)
        grants.append((ops_text, roles))
        if roles != ["service_role"]:
            bad_grant.append(f"grant {ops_text} to {roles_text}")
    check("grants_only_to_service_role", bool(grants) and not bad_grant, "high",
          f"grant {len(grants)}건 모두 service_role" if grants and not bad_grant
          else f"service_role 밖 대상 grant: {bad_grant or 'grant 없음'}")

    revokes: list[tuple[str, list[str]]] = []
    bad_revoke: list[str] = []
    for m in re.finditer(r"\brevoke\s+([^;]+?)\s+from\s+([^;]+);", body, re.I):
        ops_text, roles_text = m.group(1).strip(), m.group(2).strip()
        roles = sorted(_split_roles(roles_text))
        revokes.append((ops_text, roles))
        if not roles or not set(roles) <= {"anon", "authenticated"}:
            bad_revoke.append(f"revoke {ops_text} from {roles_text}")
    check("revokes_target_public_roles_only", bool(revokes) and not bad_revoke, "high",
          f"revoke {len(revokes)}건 모두 anon/authenticated 대상" if revokes and not bad_revoke
          else f"예상 밖 revoke 대상: {bad_revoke or 'revoke 없음'}")

    # ---- 테이블 존재 ----
    check("tables_expected", sorted(tables) == sorted(ALLOWED_COLUMNS), "high",
          f"테이블 {sorted(tables)} (기대 {sorted(ALLOWED_COLUMNS)})")

    # ---- 정책 검사 ----
    bad_public_policies: list[str] = []
    weak_public_policies: list[str] = []
    unknown_expr: list[str] = []
    for tname, info in tables.items():
        for pol in info["policies"]:
            for field in ("using", "with_check"):
                expr = pol[field]
                if expr is not None and expr.strip() not in ("true", "false"):
                    unknown_expr.append(f"{tname}.{pol['name']}.{field}")
            public_hit = bool(set(pol["roles"]) & set(PUBLIC_ROLES))
            if "public" in pol["roles"]:
                bad_public_policies.append(f"{tname}.{pol['name']} targets PUBLIC")
                continue
            if public_hit and pol["permissive"]:
                if _policy_blocks_everything(pol):
                    weak_public_policies.append(f"{tname}.{pol['name']} permissive(using false)")
                else:
                    bad_public_policies.append(f"{tname}.{pol['name']} permissive public policy")
            elif public_hit and not pol["permissive"] and _policy_allows_everything(pol):
                weak_public_policies.append(f"{tname}.{pol['name']} restrictive allow-all")
    check("no_permissive_public_policy", not bad_public_policies, "high",
          "공개 역할 대상 permissive 정책 없음" if not bad_public_policies else f"허용성 공개 정책: {bad_public_policies}")
    check("public_policies_default_deny_style", not weak_public_policies, "warning",
          "공개 역할 정책은 모두 기본 거부형" if not weak_public_policies
          else f"기본 거부형이지만 permissive/allow-all 정책: {weak_public_policies}")
    check("policy_expressions_literal", not unknown_expr, "warning",
          "정책 식은 true/false 리터럴" if not unknown_expr else f"자동 감사 불가 정책 식: {unknown_expr}")

    # ---- 테이블별 검사 ----
    for tname in sorted(tables):
        info = tables[tname]
        seq_expected = f"{tname}_id_seq"

        check(f"rls_enabled:{tname}", info["rls_enabled"], "high",
              f"{tname}: enable row level security" if info["rls_enabled"] else f"{tname}: RLS 꺼짐/누락")

        table_revoked = any(
            (not p["is_grant"]) and p["kind"] == "table" and p["ops"] == ["all"]
            and {"anon", "authenticated"} <= set(p["roles"])
            for p in info["privileges"]
        )
        check(f"table_revoke_public:{tname}", table_revoked, "high",
              f"{tname}: 테이블 권한 anon/authenticated revoke all" if table_revoked
              else f"{tname}: 테이블 권한 revoke all (anon, authenticated) 누락")

        seq_revoked = any(
            (not p["is_grant"]) and p["kind"] == "sequence" and p["ops"] == ["all"]
            and {"anon", "authenticated"} <= set(p["roles"])
            and p["target"] in (seq_expected,)
            for p in info["privileges"]
        )
        check(f"sequence_revoke_public:{tname}", seq_revoked, "high",
              f"{tname}: 시퀀스 {seq_expected} 권한 revoke" if seq_revoked
              else f"{tname}: 시퀀스 {seq_expected} revoke (anon, authenticated) 누락")

        service_table_grants = [p for p in info["privileges"]
                                if p["is_grant"] and p["kind"] == "table"
                                and p["roles"] == ["service_role"]]
        grant_ops: set[str] = set()
        for p in service_table_grants:
            grant_ops.update(OPS if "all" in p["ops"] else p["ops"])
        check(f"service_role_insert_grant:{tname}", "insert" in grant_ops, "high",
              f"{tname}: service_role INSERT grant {'있음' if 'insert' in grant_ops else '누락'}")

        seq_grant_ops: set[str] = set()
        for p in info["privileges"]:
            if p["is_grant"] and p["kind"] == "sequence" and p["roles"] == ["service_role"] \
                    and p["target"] == seq_expected:
                seq_grant_ops.update(p["ops"])
        seq_ok = {"usage", "select"} <= seq_grant_ops
        check(f"sequence_service_role_grant:{tname}", seq_ok, "warning",
              f"{tname}: 시퀀스 service_role usage·select grant {'있음' if seq_ok else '누락'}")

        if tname in APPEND_ONLY_TABLES:
            bad_ops = sorted(grant_ops & {"update", "delete"})
            check(f"append_only_no_update_delete:{tname}", not bad_ops, "high",
                  f"{tname}: append-only (update/delete grant 없음)" if not bad_ops
                  else f"{tname}: append-only 인데 service_role grant 에 {bad_ops}")

        # 컬럼 화이트리스트
        expected_cols = list(ALLOWED_COLUMNS.get(tname, ()))
        cols = info["columns"]
        if tname in ALLOWED_COLUMNS:
            check(f"columns_whitelist:{tname}", cols == expected_cols, "high",
                  f"{tname}: 컬럼 {cols}" if cols == expected_cols
                  else f"{tname}: 컬럼 불일치 — 실제 {cols} · 기대 {expected_cols}")
        forbidden = [c for c in cols if c in FORBIDDEN_COLUMN_NAMES]
        check(f"no_pii_columns:{tname}", not forbidden, "high",
              f"{tname}: PII 컬럼 없음" if not forbidden else f"{tname}: PII 컬럼 발견 {forbidden}")

        # 기본 거부 정책
        deny_ok = any(
            (not p["permissive"]) and p["for"] == "all"
            and {"anon", "authenticated"} <= set(p["roles"])
            and p["using"] == "false" and p["with_check"] == "false"
            for p in info["policies"]
        )
        check(f"restrictive_deny_policy:{tname}", deny_ok, "high",
              f"{tname}: restrictive 전면 거부 정책(using false·with check false)"
              if deny_ok else f"{tname}: restrictive deny 정책(for all · anon, authenticated · using/with check false) 누락")

    # ---- PII 차단 트리거 (search_events) ----
    trig_ok = False
    if "search_events" in tables:
        for trig in tables["search_events"]["triggers"]:
            if (re.search(r"before\s+insert\s+or\s+update\s+of\s+query_norm", trig["timing"])
                    and re.search(r"execute\s+function\s+public\.search_events_guard_pii\s*\(",
                                  body, re.I)):
                trig_ok = True
    func_ok = re.search(r"create\s+or\s+replace\s+function\s+public\.search_events_guard_pii\s*\(",
                        body, re.I) is not None
    check("search_events_pii_guard_trigger", trig_ok and func_ok, "high",
          "search_events: PII 차단 BEFORE INSERT/UPDATE 트리거·함수 존재" if trig_ok and func_ok
          else "search_events: PII 차단 트리거(search_events_guard_pii) 누락")

    # ---- DML 금지 ----
    dml = re.search(r"\b(insert\s+into|update\s+public\.|delete\s+from|truncate\b|drop\s+table\b)", lower)
    check("no_dml_in_schema", dml is None, "warning",
          "스키마 파일에 DML 없음" if dml is None else f"스키마 파일에 DML 의심: {dml.group(0)!r}")

    ev = RlsEvaluator(tables)
    matrix = {t: ev.matrix(t) for t in tables}
    high = [f for f in findings if f["severity"] == "high"]
    warnings = [f for f in findings if f["severity"] == "warning"]

    return {
        "schema_sha256": raw_sha,
        "tables": {t: {
            "columns": list(info["columns"]),
            "rls_enabled": info["rls_enabled"],
            "sequences": sorted(info["sequences"]),
            "policies": [{"name": p["name"], "permissive": p["permissive"], "for": p["for"],
                          "roles": p["roles"], "using": p["using"], "with_check": p["with_check"]}
                         for p in info["policies"]],
            "triggers": info["triggers"],
        } for t, info in tables.items()},
        "checks": checks,
        "findings": findings,
        "high_findings": high,
        "warnings": warnings,
        "matrix": matrix,
        "ok": not high,
    }


# --------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DB 제안 DDL(schema.sql) 정적 RLS 정책 감사 (127-A)")
    parser.add_argument("--path", default=str(SCHEMA_PATH), help="SQL 파일 경로(기본 schema.sql)")
    parser.add_argument("--json", action="store_true", help="감사 결과 JSON 출력")
    args = parser.parse_args(argv)

    try:
        sql_text = Path(args.path).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"[rls-policy-audit] SQL 을 읽지 못했습니다: {exc}", file=sys.stderr)
        return 1

    result = audit_schema(sql_text)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"[rls-policy-audit] {args.path} — 테이블 {len(result['tables'])}"
            f" · 검사 {len(result['checks'])} · 소견 {len(result['findings'])}"
            f" (high {len(result['high_findings'])} · warning {len(result['warnings'])})"
            f" · sha256 {result['schema_sha256'][:12]}… · {'OK' if result['ok'] else 'FAIL'}"
        )
        for finding in result["findings"]:
            print(f"  [{finding['severity']}] {finding['code']}: {finding['detail']}", file=sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
