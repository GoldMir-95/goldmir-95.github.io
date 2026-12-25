#!/usr/bin/env python3
"""미션 시트 무결성 자동 리포트 — 중복 slug · 필수값 누락 · status · URL/날짜 · 빈 aliases (121-A).

    python3 scripts/missions_integrity_report.py                    # 기본: 실버 팰리스 missions.json (+ 있으면 ANANTA)
    python3 scripts/missions_integrity_report.py --json             # 리포트를 JSON 으로 출력
    python3 scripts/missions_integrity_report.py --markdown         # 리포트를 Markdown 으로 출력
    python3 scripts/missions_integrity_report.py --out-dir reports  # missions-integrity-report.{json,md} 저장
    python3 scripts/missions_integrity_report.py --strict           # 경고만 있어도 rc=1
    python3 scripts/missions_integrity_report.py --path FILE [--kind silver-palace|ananta|auto]

무엇을 보나 (행마다)
  E ① 중복 slug — 시트 전체(초안 포함)에서 같은 slug 가 두 번 나오면 error
  E ② 필수 필드 누락/빈 값 — 109-A 10열의 필수 8열(status, slug, title, next_action,
       location_or_requirement, steps, game_version, verified_at) + 확장 필수 `category`
       (ANANTA 는 스키마 120-A 의 `region` 까지, published 행은 `official_source_url` 필수)
  E ③ status 이상치 — `published` | `draft` 밖의 값
  E ④ 잘못된 source_url / 날짜 — `source_url` 은 http(s) 호스트 URL(공백 금지),
       `verified_at` 은 YYYY-MM-DD 실제 달력 날짜. ANANTA `official_source_url` 은 공식 호스트만
  W ⑤ 빈 aliases — `aliases` 가 없거나 빈 목록이면 warning (없어도 동작하는 옵션 열)
  W ⑥ 그 밖의 경고 — 행 안 별칭 중복, slug 형식(`^[a-z0-9]+(-[a-z0-9]+)*$`), 시트 상위 메타 날짜

종료 코드
  error 가 1건 이상이면 rc=1, 없으면 rc=0. `--strict` 이면 warning 도 1건 이상일 때 rc=1.

이 스크립트는 읽기만 하며 데이터를 고치지 않습니다. 판정 규칙의 기준 문서는
`scripts/validate_missions_sheet.py`(115-A 10열) 와 PR #217(120-A)의
`data/schemas/ananta-missions.schema.json` 입니다. 그 파일들이 없어도 동작합니다.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_TARGET = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
ANANTA_SAMPLE = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
GAME_DATA_DIR = ROOT / "data" / "game-data"

BASE_10 = (
    "status",
    "slug",
    "title",
    "aliases",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
    "source_url",
)
REQUIRED_BASE = (
    "status",
    "slug",
    "title",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
)
ANANTA_REQUIRED_EXTRA = ("category", "region")
STATUS_VALUES = ("published", "draft")

# ANANTA 공식 출처 — 120-A 스키마 `x-nexa-rules.official_source_hosts` 와 같은 값.
OFFICIAL_SOURCE_HOSTS = ("www.anantagame.com", "store.steampowered.com", "prtimes.jp")
OFFICIAL_SOURCE_SUFFIXES = ("anantagame.com",)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SEVERITY_ORDER = {"error": 0, "warning": 1}


def _is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def is_valid_iso_date(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        _dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def is_valid_http_url(value) -> bool:
    if not isinstance(value, str) or not value.strip() or any(ch.isspace() for ch in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def is_official_source_url(value, hosts=OFFICIAL_SOURCE_HOSTS, suffixes=OFFICIAL_SOURCE_SUFFIXES) -> bool:
    """ANANTA `official_source_url` 이 공식 호스트(또는 그 하위 도메인)인지."""
    if not is_valid_http_url(value):
        return False
    host = (urlparse(value).hostname or "").lower()
    if host in hosts:
        return True
    return any(host == suffix or host.endswith("." + suffix) for suffix in suffixes)


def detect_kind(sheet: dict, path: Path | None = None) -> str:
    """시트가 ANANTA(`ananta-missions`)인지 실버 팰리스/일반인지 판별."""
    if isinstance(sheet, dict):
        if str(sheet.get("schema") or "").startswith("ananta"):
            return "ananta"
        for row in sheet.get("rows") or []:
            if isinstance(row, dict) and ("official_source_url" in row or "region" in row):
                return "ananta"
    if path is not None and "ananta" in str(path).lower():
        return "ananta"
    return "silver-palace"


def _finding(severity: str, code: str, message: str, *, path: str, row_index: int | None = None,
             slug: str | None = None, field: str | None = None) -> dict:
    item = {"severity": severity, "code": code, "path": path, "message": message}
    if row_index is not None:
        item["row_index"] = row_index
    if slug is not None:
        item["slug"] = slug
    if field is not None:
        item["field"] = field
    return item


def scan_sheet(sheet, *, path: str = "<memory>", kind: str = "auto") -> dict:
    """시트 1개를 스캔해 리포트 dict 를 돌려줍니다(파일 I/O 없음)."""
    findings: list[dict] = []
    if not isinstance(sheet, dict):
        findings.append(_finding("error", "invalid_sheet", "시트 최상위가 JSON 객체가 아닙니다", path=path))
        return _target_result(path, kind if kind != "auto" else "silver-palace", 0, {}, 0, 0, findings)

    if kind == "auto":
        kind = detect_kind(sheet)

    rows = sheet.get("rows")
    if not isinstance(rows, list):
        findings.append(_finding("error", "invalid_sheet", "rows 가 배열이 아닙니다", path=path, field="rows"))
        rows = []

    # 시트 상위 메타
    if "verified_at" in sheet and not _is_blank(sheet.get("verified_at")) and not is_valid_iso_date(sheet.get("verified_at")):
        findings.append(_finding("warning", "invalid_sheet_date",
                                 f"시트 verified_at {sheet.get('verified_at')!r} 는 YYYY-MM-DD 실제 날짜가 아닙니다",
                                 path=path, field="verified_at"))
    sheet_status = sheet.get("status")
    if not _is_blank(sheet_status) and sheet_status not in STATUS_VALUES:
        findings.append(_finding("warning", "invalid_sheet_status",
                                 f"시트 status {sheet_status!r} 는 {STATUS_VALUES} 중 하나여야 합니다",
                                 path=path, field="status"))

    required = list(REQUIRED_BASE) + ["category"]
    if kind == "ananta":
        required += list(ANANTA_REQUIRED_EXTRA)

    seen_slugs: dict[str, int] = {}
    status_counts: dict[str, int] = {}
    aliases_total = 0
    empty_aliases_rows = 0

    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            findings.append(_finding("error", "invalid_row", f"rows[{index}]: 행이 객체가 아닙니다",
                                     path=path, row_index=index))
            continue
        slug = row.get("slug")
        slug_label = slug if isinstance(slug, str) and slug.strip() else None
        where = f"rows[{index}]" + (f" ({slug_label})" if slug_label else "")

        # ① 중복 slug
        if slug_label:
            if slug_label in seen_slugs:
                findings.append(_finding("error", "duplicate_slug",
                                         f"{where}: slug 중복 — rows[{seen_slugs[slug_label]}] 와 같습니다",
                                         path=path, row_index=index, slug=slug_label, field="slug"))
            else:
                seen_slugs[slug_label] = index
            if not SLUG_RE.match(slug_label):
                findings.append(_finding("warning", "invalid_slug",
                                         f"{where}: slug {slug_label!r} 는 소문자·숫자·하이픈만 씁니다",
                                         path=path, row_index=index, slug=slug_label, field="slug"))

        # ② 필수 필드 누락/빈 값
        for field in required:
            if field not in row:
                findings.append(_finding("error", "missing_required_field",
                                         f"{where}: 필수 필드 '{field}' 누락",
                                         path=path, row_index=index, slug=slug_label, field=field))
                continue
            value = row.get(field)
            if field == "steps":
                if not isinstance(value, list) or not value:
                    findings.append(_finding("error", "invalid_steps",
                                             f"{where}: 'steps' 는 1개 이상의 문자열 배열이어야 합니다",
                                             path=path, row_index=index, slug=slug_label, field="steps"))
                elif any(_is_blank(item) for item in value):
                    findings.append(_finding("error", "invalid_steps",
                                             f"{where}: 'steps' 에 빈 항목이 있습니다",
                                             path=path, row_index=index, slug=slug_label, field="steps"))
            elif _is_blank(value):
                findings.append(_finding("error", "missing_required_field",
                                         f"{where}: 필수 필드 '{field}' 가 빈 값입니다",
                                         path=path, row_index=index, slug=slug_label, field=field))

        # ③ status 이상치
        status = row.get("status")
        if not _is_blank(status):
            status_counts[str(status)] = status_counts.get(str(status), 0) + 1
            if status not in STATUS_VALUES:
                findings.append(_finding("error", "invalid_status",
                                         f"{where}: status {status!r} 는 {STATUS_VALUES} 중 하나여야 합니다",
                                         path=path, row_index=index, slug=slug_label, field="status"))

        # ④ 날짜
        verified_at = row.get("verified_at")
        if not _is_blank(verified_at) and not is_valid_iso_date(verified_at):
            findings.append(_finding("error", "invalid_verified_at",
                                     f"{where}: verified_at {verified_at!r} 는 YYYY-MM-DD 실제 날짜가 아닙니다",
                                     path=path, row_index=index, slug=slug_label, field="verified_at"))

        # ④ URL
        if "source_url" in row and row.get("source_url") is not None:
            source_url = row.get("source_url")
            if not is_valid_http_url(source_url):
                findings.append(_finding("error", "invalid_source_url",
                                         f"{where}: source_url {source_url!r} 는 공백 없는 http(s) URL 이어야 합니다",
                                         path=path, row_index=index, slug=slug_label, field="source_url"))
        if kind == "ananta":
            official = row.get("official_source_url")
            if not _is_blank(official) and not is_official_source_url(official):
                findings.append(_finding("error", "invalid_official_source_url",
                                         f"{where}: official_source_url {official!r} 는 공식 호스트"
                                         f"({', '.join(OFFICIAL_SOURCE_HOSTS)} / *.{', *.'.join(OFFICIAL_SOURCE_SUFFIXES)}) 여야 합니다",
                                         path=path, row_index=index, slug=slug_label, field="official_source_url"))
            elif _is_blank(official) and status == "published":
                findings.append(_finding("error", "missing_required_field",
                                         f"{where}: published 행은 'official_source_url' 이 필요합니다",
                                         path=path, row_index=index, slug=slug_label, field="official_source_url"))

        # ⑤ aliases — 빈 목록은 경고, 형식 오류는 error
        aliases = row.get("aliases")
        if aliases is None or (isinstance(aliases, list) and not aliases):
            empty_aliases_rows += 1
            findings.append(_finding("warning", "empty_aliases",
                                     f"{where}: 'aliases' 가 비어 있습니다",
                                     path=path, row_index=index, slug=slug_label, field="aliases"))
        elif not isinstance(aliases, list):
            findings.append(_finding("error", "invalid_aliases",
                                     f"{where}: 'aliases' 는 문자열 배열이어야 합니다",
                                     path=path, row_index=index, slug=slug_label, field="aliases"))
        else:
            aliases_total += len(aliases)
            seen_alias: set[str] = set()
            for item in aliases:
                if not isinstance(item, str) or not item.strip():
                    findings.append(_finding("error", "invalid_aliases",
                                             f"{where}: 'aliases' 에 빈 값/문자열이 아닌 항목이 있습니다",
                                             path=path, row_index=index, slug=slug_label, field="aliases"))
                    continue
                key = item.strip().lower()
                if key in seen_alias:
                    findings.append(_finding("warning", "duplicate_alias",
                                             f"{where}: 'aliases' 중복 {item!r}",
                                             path=path, row_index=index, slug=slug_label, field="aliases"))
                seen_alias.add(key)

    return _target_result(path, kind, len(rows), status_counts, len(seen_slugs), aliases_total,
                          findings, empty_aliases_rows=empty_aliases_rows)


def _target_result(path: str, kind: str, rows: int, status_counts: dict, unique_slugs: int,
                   aliases_total: int, findings: list[dict], *, empty_aliases_rows: int = 0) -> dict:
    findings = sorted(findings, key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f.get("row_index", -1), f["code"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    return {
        "path": path,
        "kind": kind,
        "rows": rows,
        "unique_slugs": unique_slugs,
        "status_counts": status_counts,
        "aliases_total": aliases_total,
        "empty_aliases_rows": empty_aliases_rows,
        "errors": errors,
        "warnings": warnings,
        "findings": findings,
    }


def discover_targets() -> list[tuple[Path, str]]:
    """기본 스캔 대상 — 실버 팰리스 missions.json + 있으면 ANANTA 샘플/시트."""
    targets: list[tuple[Path, str]] = []
    if DEFAULT_TARGET.is_file():
        targets.append((DEFAULT_TARGET, "silver-palace"))
    if GAME_DATA_DIR.is_dir():
        for path in sorted(GAME_DATA_DIR.glob("*/missions.json")):
            if path == DEFAULT_TARGET:
                continue
            targets.append((path, "auto"))
    if ANANTA_SAMPLE.is_file():
        targets.append((ANANTA_SAMPLE, "ananta"))
    return targets


def build_report(targets: list[tuple[Path, str]]) -> dict:
    results = []
    for path, kind in targets:
        try:
            sheet = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            finding = _finding("error", "unreadable", f"JSON 을 읽지 못했습니다: {exc}", path=str(path))
            results.append(_target_result(str(path), kind, 0, {}, 0, 0, [finding]))
            continue
        try:
            rel = str(path.resolve().relative_to(ROOT))
        except ValueError:
            rel = str(path)
        results.append(scan_sheet(sheet, path=rel, kind=kind))
    total_errors = sum(t["errors"] for t in results)
    total_warnings = sum(t["warnings"] for t in results)
    return {
        "report": "missions-integrity",
        "version": "1.0.0",
        "generated_at": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "targets": results,
        "totals": {
            "targets": len(results),
            "rows": sum(t["rows"] for t in results),
            "errors": total_errors,
            "warnings": total_warnings,
            "ok": total_errors == 0,
        },
    }


def format_markdown(report: dict) -> str:
    lines: list[str] = []
    lines.append("# 미션 시트 무결성 리포트 (121-A)")
    lines.append("")
    lines.append(f"- 생성: {report['generated_at']} · 스크립트: `scripts/missions_integrity_report.py`")
    lines.append(f"- 합계: 대상 {report['totals']['targets']} · 행 {report['totals']['rows']} · "
                 f"error {report['totals']['errors']} · warning {report['totals']['warnings']} · "
                 f"판정 {'OK' if report['totals']['ok'] else 'FAIL'}")
    lines.append("")
    lines.append("| 대상 | 종류 | 행 | 고유 slug | published | draft | 별칭 | 빈 aliases 행 | error | warning |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for t in report["targets"]:
        sc = t["status_counts"]
        lines.append(f"| `{t['path']}` | {t['kind']} | {t['rows']} | {t['unique_slugs']} | "
                     f"{sc.get('published', 0)} | {sc.get('draft', 0)} | {t['aliases_total']} | "
                     f"{t['empty_aliases_rows']} | {t['errors']} | {t['warnings']} |")
    lines.append("")
    for t in report["targets"]:
        lines.append(f"## `{t['path']}`")
        lines.append("")
        if not t["findings"]:
            lines.append("- 문제 0건 (error 0 · warning 0)")
            lines.append("")
            continue
        lines.append("| 심각도 | 코드 | 행 | slug | 필드 | 내용 |")
        lines.append("|---|---|---|---|---|---|")
        for f in t["findings"]:
            msg = str(f["message"]).replace("|", "\\|")
            lines.append(f"| {f['severity']} | `{f['code']}` | {f.get('row_index', '-')} | "
                         f"{f.get('slug', '-')} | {f.get('field', '-')} | {msg} |")
        lines.append("")
    lines.append("## 규칙")
    lines.append("")
    lines.append("- error: 중복 slug · 필수 필드 누락/빈 값 · status 이상치 · verified_at 날짜 형식 · source_url URL 형식 · "
                 "steps 형식 · aliases 형식 · ANANTA 공식 출처 호스트")
    lines.append("- warning: 빈 aliases · 행 안 별칭 중복 · slug 형식 · 시트 상위 메타 날짜/상태")
    lines.append("- 종료 코드: error ≥ 1 → rc=1, 아니면 rc=0 (`--strict` 는 warning ≥ 1 도 rc=1)")
    lines.append("")
    return "\n".join(lines)


def format_text(report: dict) -> str:
    lines = []
    for t in report["targets"]:
        sc = t["status_counts"]
        lines.append(f"[missions-integrity] {t['path']} — {t['kind']} · 행 {t['rows']} · "
                     f"published {sc.get('published', 0)} · draft {sc.get('draft', 0)} · "
                     f"error {t['errors']} · warning {t['warnings']}")
        for f in t["findings"][:20]:
            where = f"rows[{f['row_index']}]" if "row_index" in f else "sheet"
            lines.append(f"  {f['severity'].upper()} {f['code']} {where}: {f['message']}")
        if len(t["findings"]) > 20:
            lines.append(f"  … 그 밖의 항목 {len(t['findings']) - 20}건은 --json/--markdown 으로 확인")
    tot = report["totals"]
    lines.append(f"[missions-integrity] 합계 — 대상 {tot['targets']} · error {tot['errors']} · "
                 f"warning {tot['warnings']} · {'OK' if tot['ok'] else 'FAIL'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="미션 시트 무결성 리포트 (중복 slug·누락 필드·URL·날짜·aliases)")
    parser.add_argument("--path", action="append", default=[], help="검사할 시트 JSON 경로 (여러 번 가능)")
    parser.add_argument("--kind", choices=("auto", "silver-palace", "ananta"), default="auto")
    parser.add_argument("--json", action="store_true", help="JSON 리포트를 표준 출력")
    parser.add_argument("--markdown", action="store_true", help="Markdown 리포트를 표준 출력")
    parser.add_argument("--out-dir", help="missions-integrity-report.json / .md 를 이 폴더에 씁니다")
    parser.add_argument("--strict", action="store_true", help="warning 도 rc=1 로 처리")
    args = parser.parse_args(argv)

    if args.path:
        targets = [(Path(p) if Path(p).is_absolute() else (ROOT / p), args.kind) for p in args.path]
    else:
        targets = discover_targets()
    if not targets:
        print("[missions-integrity] 검사할 대상이 없습니다", file=sys.stderr)
        return 1

    report = build_report(targets)

    if args.out_dir:
        out_dir = Path(args.out_dir) if Path(args.out_dir).is_absolute() else (ROOT / args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "missions-integrity-report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out_dir / "missions-integrity-report.md").write_text(format_markdown(report), encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    elif args.markdown:
        print(format_markdown(report))
    else:
        print(format_text(report))

    if report["totals"]["errors"] > 0:
        return 1
    if args.strict and report["totals"]["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
