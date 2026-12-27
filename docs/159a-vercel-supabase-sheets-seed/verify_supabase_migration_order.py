#!/usr/bin/env python3
"""159-A — Supabase 마이그레이션 사전 점검: 파일 존재 · 의존 순서 · SQL 기본 문법.

런칭 10분 투입 전에 **실제 `nextjs-app/supabase/migrations/` 파일**을 그대로 읽어 확인한다.

    python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py
    python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py --json
    python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py --parser builtin
    python3 docs/159a-vercel-supabase-sheets-seed/verify_supabase_migration_order.py --dir /path/to/migrations

무엇을 확인하나
  1) 존재      — `001`·`003`·`004`·`005` 마이그레이션이 expected 파일명 그대로 있는가.
  2) 결번      — `002_*` 가 **없는가**(001 과 003 사이 의도된 결번 — 있으면 번호 충돌·순서 재검토).
  3) 순서      — 3자리 숫자 접두가 중복 없이 오름차순인가 · 예상 밖 파일이 있는가.
  4) 의존      — 각 파일이 참조하는 `public.<객체>` 가 **같은 파일 또는 더 앞선 번호**의 파일에서
                 만들어지는가(뒤 번호 산출물 참조 = 순서 위반, 어디에도 없음 = 미해결 참조).
                 · 004 는 003 의 `public.lfg_posts` · `public.nexa_contains_pii` ·
                   `public.cleanup_lfg_posts` 를 실제로 참조해야 한다(003 → 004 순서 계약).
                 · `bigserial` 이 만드는 `<table>_id_seq` 는 같은 파일 표의 암묵 시퀀스로 인정한다.
  5) 문법      — `--parser auto`(기본): pglast(PostgreSQL 파서)가 있으면 `parse_sql` + `parse_plpgsql`,
                 없으면 내장 검사기. `--parser builtin` 은 항상 내장 검사기만 쓴다.
                 내장 검사기: 주석(-- · 중첩 /* */) · 작은따옴표/큰따옴표 · 달러 인용($$…$$) ·
                 괄호 짝 · 문장 종결(;) · 허용된 SQL 문장 시작 키워드 · 빈 파일 여부.

비밀값·외부 접속 없음: 읽기 전용 정적 검사만 한다. 값은 출력하지 않는다.
종료 코드: 0 = 통과, 1 = 오류 있음, 2 = 입력/사용 오류(디렉터리 없음 등).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MIGRATIONS_DIR = ROOT / "nextjs-app" / "supabase" / "migrations"

# 실제 저장소의 마이그레이션 순서(3자리 접두 → 파일명). 새 마이그레이션이 병합되면 이 목록을 갱신한다.
EXPECTED_MIGRATIONS: tuple[tuple[str, str, str], ...] = (
    ("001", "001_init_production.sql", "nextjs-app 프로덕션 초기 — public.search_events · public.page_views"),
    ("003", "003_lfg_and_profiles.sql", "LFG·프로필 — public.lfg_posts · public.gamer_profiles · public.lfg_reports · public.user_blocks"),
    ("004", "004_lfg_realtime_and_manner.sql", "Realtime·매너 점수 — 003 산출물(public.lfg_posts · public.nexa_contains_pii · public.cleanup_lfg_posts) 참조"),
    ("005", "005_gamer_identity_cards.sql", "크로스 플랫폼 게이머 명함 — public.gamer_identity_cards"),
)

# 의도된 결번 — 002_* 가 생기면 001/003 사이 번호·의존을 다시 확인해야 한다.
FORBIDDEN_PREFIXES: dict[str, str] = {
    "002": "002_* 는 의도된 결번입니다(001 → 003). 이 번호의 파일이 생기면 적용 순서·의존을 다시 확인하세요.",
}

# 004 가 003 의 산출물을 참조해야 한다는 의존 계약(실제 004 SQL 의 public.<객체> 참조 기준).
REQUIRED_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "004": ("lfg_posts", "nexa_contains_pii", "cleanup_lfg_posts"),
}

MIGRATION_NAME_RE = re.compile(r"^(\d{3})_([a-z0-9][a-z0-9_\-]*)\.sql$")
DOLLAR_TAG_RE = re.compile(r"\$(?:[A-Za-z_][A-Za-z0-9_]*)?\$")
PUBLIC_REF_RE = re.compile(r"\bpublic\.([a-z_][a-z0-9_]*)\b")

# create ... 로 시작하는 문장에서 만들어지는 객체(스키마 이름은 선택).
CREATE_OBJECT_RE = re.compile(
    r"\bcreate\s+(?:or\s+replace\s+)?(?:unique\s+)?(?:materialized\s+)?"
    r"(table|view|function|index|type|trigger|policy)\s+"
    r"(?:if\s+not\s+exists\s+)?(?:only\s+)?(?:public\.)?([a-z_][a-z0-9_]*)\b"
)

# 기본 문법 검사에서 허용하는 문장 시작 키워드(SQL + PL/pgSQL DO/함수 본문 밖 문장).
ALLOWED_STATEMENT_STARTERS = {
    "select", "insert", "update", "delete", "merge", "create", "alter", "drop", "grant", "revoke",
    "comment", "do", "set", "reset", "begin", "commit", "rollback", "start", "with", "analyze",
    "analyse", "truncate", "notify", "listen", "unlisten", "show", "explain", "lock", "vacuum",
    "reindex", "refresh", "prepare", "execute", "deallocate", "call", "values", "table",
}


@dataclass
class FileReport:
    prefix: str
    name: str
    order: int
    statements: int = 0
    syntax_ok: bool = True
    syntax_errors: list[str] = field(default_factory=list)
    provided: list[str] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)   # "<file>:<object>"
    missing_deps: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "prefix": self.prefix,
            "name": self.name,
            "order": self.order,
            "statements": self.statements,
            "syntax_ok": self.syntax_ok,
            "syntax_errors": list(self.syntax_errors),
            "provided_count": len(self.provided),
            "depends_on": list(self.depends_on),
            "missing_deps": list(self.missing_deps),
            "errors": list(self.errors),
        }


# --------------------------------------------------------------------------- #
# 내장 SQL 기본 문법 검사기
# --------------------------------------------------------------------------- #
def _strip_comments_and_strings_for_refs(sql: str) -> str:
    """주석(--, 중첩 /* */)을 지우고 문자열/식별자는 자리표시자로 치환한 SQL.

    참조(`public.<객체>`)와 객체 생성 추출에 쓴다 — 주석 안의 예시는 참조로 세지 않는다.
    달러 인용 본문(함수·DO 블록)은 원문을 유지한다(그 안의 public.<객체> 도 실제 참조).
    """
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            j = sql.find("\n", i)
            i = n if j == -1 else j + 1
            out.append("\n")
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            level, i = 1, i + 2
            while i < n and level:
                if sql.startswith("/*", i):
                    level += 1
                    i += 2
                elif sql.startswith("*/", i):
                    level -= 1
                    i += 2
                else:
                    i += 1
            out.append(" ")
            continue
        if ch == "$":
            m = DOLLAR_TAG_RE.match(sql, i)
            if m:
                tag = m.group(0)
                end = sql.find(tag, m.end())
                if end == -1:
                    out.append(sql[i:])
                    break
                out.append(sql[i:end + len(tag)])
                i = end + len(tag)
                continue
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append(" '' ")
            i = j
            continue
        if ch == '"':
            j = i + 1
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            out.append(' "id" ')
            i = j
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def scan_sql_structure(sql: str) -> tuple[int, list[str], list[str]]:
    """내장 검사기 — (문장 수, 오류 목록, 달러 인용 본문 목록)."""
    errors: list[str] = []
    statements_text: list[str] = []
    dollar_bodies: list[str] = []
    cur: list[str] = []
    depth = 0
    i, n = 0, len(sql)
    unterminated = False

    while i < n:
        ch = sql[i]
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            j = sql.find("\n", i)
            i = n if j == -1 else j + 1
            continue
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            level, i, start = 1, i + 2, i
            while i < n and level:
                if sql.startswith("/*", i):
                    level += 1
                    i += 2
                elif sql.startswith("*/", i):
                    level -= 1
                    i += 2
                else:
                    i += 1
            if level:
                errors.append(f"닫히지 않은 블록 주석 /* ... */ (위치 {start})")
                unterminated = True
                break
            continue
        if ch == "$":
            m = DOLLAR_TAG_RE.match(sql, i)
            if m:
                tag = m.group(0)
                end = sql.find(tag, m.end())
                if end == -1:
                    errors.append(f"닫히지 않은 달러 인용 {tag} (위치 {i})")
                    unterminated = True
                    break
                dollar_bodies.append(sql[m.end():end])
                cur.append(" '' ")
                i = end + len(tag)
                continue
        if ch == "'":
            # E'...' 문자열은 역슬래시 이스케이프를 허용한다.
            is_escape_string = i > 0 and sql[i - 1] in "Ee" and (i < 2 or not (sql[i - 2].isalnum() or sql[i - 2] == "_"))
            j = i + 1
            closed = False
            while j < n:
                if is_escape_string and sql[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    closed = True
                    j += 1
                    break
                j += 1
            if not closed:
                errors.append(f"닫히지 않은 작은따옴표 문자열 (위치 {i})")
                unterminated = True
                break
            cur.append(" '' ")
            i = j
            continue
        if ch == '"':
            j = i + 1
            closed = False
            while j < n:
                if sql[j] == '"':
                    if j + 1 < n and sql[j + 1] == '"':
                        j += 2
                        continue
                    closed = True
                    j += 1
                    break
                j += 1
            if not closed:
                errors.append(f"닫히지 않은 큰따옴표 식별자 (위치 {i})")
                unterminated = True
                break
            cur.append(' "id" ')
            i = j
            continue
        if ch == "(":
            depth += 1
            cur.append(ch)
            i += 1
            continue
        if ch == ")":
            depth -= 1
            if depth < 0:
                errors.append(f"여는 괄호 없이 닫는 괄호 ')' (위치 {i})")
                depth = 0
            cur.append(ch)
            i += 1
            continue
        if ch == ";" and depth == 0:
            stmt = "".join(cur).strip()
            if stmt:
                statements_text.append(stmt)
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1

    if depth != 0 and not unterminated:
        errors.append(f"괄호 짝 불일치: 여는 괄호가 {depth}개 더 많습니다")
    tail = "".join(cur).strip()
    if tail and not unterminated:
        statements_text.append(tail)

    for idx, stmt in enumerate(statements_text, 1):
        m = re.match(r"[\(]*\s*([A-Za-z]+)", stmt)
        word = m.group(1).lower() if m else ""
        if word not in ALLOWED_STATEMENT_STARTERS:
            shown = word or "<빈 구문>"
            errors.append(f"문장 #{idx}: 알 수 없는 구문 시작 {shown!r}")
        elif word == "create" and re.search(r"\bcreate\s+(?:or\s+replace\s+)?function\b", stmt, re.I):
            if not re.search(r"\bas\s+(?:\$\$|\$[A-Za-z_]\w*\$|'|\")", stmt, re.I):
                errors.append(f"문장 #{idx}: create function 에 AS 본문이 없습니다")

    # 달러 인용 본문(함수·DO 블록)은 비어 있으면 안 된다 — 본문 문법은 pglast 가 있으면 parse_plpgsql 로 본다.
    for bi, body in enumerate(dollar_bodies, 1):
        if body.strip() == "":
            errors.append(f"달러 인용 본문 #{bi}: 비어 있습니다")

    return len(statements_text), errors, dollar_bodies


# --------------------------------------------------------------------------- #
# pglast(있으면) 구문 파싱
# --------------------------------------------------------------------------- #
def parse_with_pglast(sql: str) -> tuple[int | None, list[str]]:
    try:
        import pglast  # type: ignore
    except Exception as exc:  # pragma: no cover - 환경 의존
        return None, [f"pglast import 실패: {exc}"]
    errors: list[str] = []
    count: int | None = None
    try:
        stmts = pglast.parse_sql(sql)
        count = len(stmts)
        if count == 0:
            errors.append("pglast: 구문이 0개입니다")
    except Exception as exc:
        errors.append(f"pglast.parse_sql 실패: {exc}")
        return count, errors
    try:
        pglast.parse_plpgsql(sql)
    except Exception as exc:
        errors.append(f"pglast.parse_plpgsql 실패: {exc}")
    return count, errors


# --------------------------------------------------------------------------- #
# 검사 본체
# --------------------------------------------------------------------------- #
def inspect_migrations(directory: Path, parser: str = "auto") -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    reports: list[FileReport] = []

    if not directory.exists() or not directory.is_dir():
        return {
            "ok": False,
            "fatal": f"마이그레이션 디렉터리가 없습니다: {directory}",
            "dir": str(directory),
            "parser": parser,
            "files": [],
            "errors": [f"마이그레이션 디렉터리가 없습니다: {directory}"],
            "warnings": [],
        }

    actual_files = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() == ".sql")
    by_prefix: dict[str, list[Path]] = {}
    unexpected_names: list[str] = []
    for path in actual_files:
        m = MIGRATION_NAME_RE.match(path.name)
        if not m:
            unexpected_names.append(path.name)
            continue
        by_prefix.setdefault(m.group(1), []).append(path)

    for name in unexpected_names:
        errors.append(f"예상 밖 파일명(3자리 번호_이름.sql 아님): {name}")

    # 1) 결번 금지 — 002_*
    forbidden_present: list[str] = []
    for prefix, reason in FORBIDDEN_PREFIXES.items():
        for path in by_prefix.get(prefix, []):
            forbidden_present.append(path.name)
            errors.append(f"금지된 결번 번호 파일: {path.name} — {reason}")

    # 2) 기대 파일 존재·파일명·중복
    missing_expected: list[str] = []
    for prefix, filename, _desc in EXPECTED_MIGRATIONS:
        found = by_prefix.get(prefix, [])
        if not found:
            missing_expected.append(filename)
            errors.append(f"필수 마이그레이션 누락: {filename}")
            continue
        if len(found) > 1:
            errors.append(f"접두 {prefix} 중복 파일: {', '.join(p.name for p in found)}")
        if not any(p.name == filename for p in found):
            errors.append(f"접두 {prefix} 파일명 불일치: 실제 {', '.join(p.name for p in found)} · 기대 {filename}")

    # 3) 예상 밖 번호 — 경고(순서·의존은 계속 검사)
    expected_prefixes = {p for p, _n, _d in EXPECTED_MIGRATIONS}
    for prefix in sorted(by_prefix):
        if prefix in expected_prefixes or prefix in FORBIDDEN_PREFIXES:
            continue
        for path in by_prefix[prefix]:
            warnings.append(f"EXPECTED_MIGRATIONS 에 없는 마이그레이션: {path.name} (순서·의존은 검사함)")

    # 4) 순서·문법·객체/참조
    ordered: list[tuple[str, Path]] = []
    for prefix in sorted(by_prefix):
        if prefix in FORBIDDEN_PREFIXES:
            continue
        for path in sorted(by_prefix[prefix]):
            ordered.append((prefix, path))

    use_pglast = False
    if parser == "pglast":
        use_pglast = True
    elif parser == "auto":
        try:
            import pglast  # type: ignore  # noqa: F401
            use_pglast = True
        except Exception:
            use_pglast = False
    effective_parser = "pglast" if use_pglast else "builtin"

    created_by_file: dict[str, str] = {}       # object name -> filename that creates it first

    for order, (prefix, path) in enumerate(ordered, 1):
        sql = path.read_text(encoding="utf-8")
        rep = FileReport(prefix=prefix, name=path.name, order=order)

        # 문법
        if use_pglast:
            count, perr = parse_with_pglast(sql)
            if count is not None:
                rep.statements = count
            rep.syntax_errors.extend(perr)
        builtin_count, berr, _bodies = scan_sql_structure(sql)
        if not use_pglast:
            rep.statements = builtin_count
            rep.syntax_errors.extend(berr)
        else:
            # pglast 가 통과해도 내장 검사기의 괄호/달러 인용 오류는 알린다(교차 검사).
            rep.syntax_errors.extend(e for e in berr if "닫히지" in e or "괄호" in e)
        if rep.statements == 0 and not rep.syntax_errors:
            rep.syntax_errors.append("SQL 문장이 0개입니다(빈 파일)")
        rep.syntax_ok = not rep.syntax_errors

        # 객체 생성·참조 추출(주석 제외)
        cleaned = _strip_comments_and_strings_for_refs(sql)
        low = cleaned.lower()
        created_here: set[str] = set()
        for m in CREATE_OBJECT_RE.finditer(low):
            created_here.add(m.group(2))
        refs = sorted(set(PUBLIC_REF_RE.findall(low)))
        rep.provided = sorted(created_here)

        # 의존 검사 — 자기 파일에서 만드는 객체 + 암묵 시퀀스 + 앞선 파일 산출물만 허용
        implicit_seqs = {f"{t}_id_seq" for t in created_here}
        for ref in refs:
            if ref in created_here or ref in implicit_seqs:
                continue
            owner = created_by_file.get(ref)
            if owner is not None:
                rep.depends_on.append(f"{owner}:{ref}")
            else:
                # 뒤 번호 파일에서 만들어지는지 확인(있으면 순서 위반으로 표시)
                later_owner = None
                for _next_prefix, next_path in ordered[order:]:
                    try:
                        next_low = _strip_comments_and_strings_for_refs(next_path.read_text(encoding="utf-8")).lower()
                    except OSError:
                        next_low = ""
                    if any(m.group(2) == ref for m in CREATE_OBJECT_RE.finditer(next_low)):
                        later_owner = next_path.name
                        break
                if later_owner:
                    rep.missing_deps.append(
                        f"public.{ref} — 뒤 번호 파일 {later_owner} 의 산출물을 먼저 참조합니다(의존 순서 위반)"
                    )
                elif ref.endswith("_id_seq") and ref[:-7] in created_by_file:
                    rep.depends_on.append(f"{created_by_file[ref[:-7]]}:{ref}")
                else:
                    rep.missing_deps.append(f"public.{ref} — 어느 마이그레이션에서도 생성되지 않습니다(미해결 참조)")

        # 003 → 004 의존 계약(실제 참조 기준)
        required = REQUIRED_DEPENDENCIES.get(prefix, ())
        for obj in required:
            if f"public.{obj}" not in {f"public.{r}" for r in refs}:
                rep.missing_deps.append(f"계약 누락: {prefix} 가 public.{obj} 를 참조해야 합니다(선행 마이그레이션 의존)")

        rep.errors = list(rep.missing_deps)
        for obj in created_here:
            created_by_file.setdefault(obj, path.name)
        reports.append(rep)

    for rep in reports:
        if rep.syntax_errors:
            errors.extend(f"{rep.name}: 문법 — {e}" for e in rep.syntax_errors)
        if rep.missing_deps:
            errors.extend(f"{rep.name}: 의존 — {e}" for e in rep.missing_deps)

    ok = not errors
    return {
        "ok": ok,
        "dir": str(directory),
        "parser": effective_parser,
        "files": [r.to_dict() for r in reports],
        "missing_expected": missing_expected,
        "forbidden_present": forbidden_present,
        "unexpected_names": unexpected_names,
        "errors": errors,
        "warnings": warnings,
    }


def render_text(result: dict) -> str:
    lines: list[str] = []
    if result.get("fatal"):
        return f"[159-A supabase preflight] FAIL — {result['fatal']}"
    lines.append(f"[159-A supabase preflight] dir={result['dir']} · parser={result['parser']}")
    for rep in result["files"]:
        deps = len(rep["depends_on"])
        status = "OK" if rep["syntax_ok"] and not rep["errors"] else "FAIL"
        lines.append(
            f"  {'✓' if status == 'OK' else '✗'} {rep['name']} — 구문 {status}({rep['statements']} 구문) · "
            f"객체 {rep['provided_count']}개 · 선행 의존 {deps}건"
        )
        for e in rep["syntax_errors"]:
            lines.append(f"      · 문법: {e}")
        for e in rep["missing_deps"]:
            lines.append(f"      · 의존: {e}")
        if rep["depends_on"]:
            lines.append(f"      · 참조: {', '.join(sorted(set(rep['depends_on'])))}")
    if result["forbidden_present"]:
        lines.append(f"  ✗ 금지 결번 파일 존재: {', '.join(result['forbidden_present'])}")
    else:
        lines.append("  ✓ 002_* 결번 없음 (의도된 결번)")
    for w in result["warnings"]:
        lines.append(f"  ! 경고: {w}")
    file_names = {rep["name"] for rep in result["files"]}
    for e in result["errors"]:
        if e.split(":", 1)[0] in file_names:
            continue  # 파일별 줄에 이미 표시한 문법·의존 오류
        lines.append(f"  ✗ {e}")
    lines.append(
        f"결과: {'PASS' if result['ok'] else 'FAIL'} — 마이그레이션 {len(result['files'])}개 · "
        f"오류 {len(result['errors'])} · 경고 {len(result['warnings'])}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="159-A Supabase 마이그레이션 순서·문법 사전 점검")
    ap.add_argument("--dir", type=Path, default=DEFAULT_MIGRATIONS_DIR, help="마이그레이션 폴더(기본: nextjs-app/supabase/migrations)")
    ap.add_argument("--parser", choices=("auto", "pglast", "builtin"), default="auto",
                    help="문법 검사기: auto(pglast 있으면 사용) · pglast · builtin(내장 검사기)")
    ap.add_argument("--json", action="store_true", help="기계 판독용 JSON 한 줄 출력")
    args = ap.parse_args(argv)

    if not args.dir.exists() or not args.dir.is_dir():
        result = {"ok": False, "fatal": f"마이그레이션 디렉터리가 없습니다: {args.dir}", "errors": [], "warnings": [], "files": []}
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print(render_text(result))
        return 2

    if args.parser == "pglast":
        try:
            import pglast  # type: ignore  # noqa: F401
        except Exception:
            print("[159-A supabase preflight] ERROR — pglast 미설치(파서를 auto 또는 builtin 으로)", file=sys.stderr)
            return 2

    result = inspect_migrations(args.dir, parser=args.parser)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(render_text(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
