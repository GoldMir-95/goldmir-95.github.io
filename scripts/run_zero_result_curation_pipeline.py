#!/usr/bin/env python3
"""142-A — Supabase 0건 검색어 TOP 20 → 129-A 큐레이션 엔진 운영 어댑터 (draft 전용·읽기 전용).

`supabase/analytics_reports_5.sql` ⑤ "결과 0건 검색어 TOP 20" 쿼리의 출력(CSV/JSON)을
그대로 입력받아, 기존 `scripts/zero_result_curator.py` 를 호출해 draft 큐
(JSON·Markdown)를 만든다. 자동 발행·사이트 반영은 하지 않는다.

SQL ⑤ 출력 열(고정)
    rank · query_norm · n · zero_results · zero_rate_pct · last_kst · zero_then_researched

큐레이터 입력 계약(129-A `data/policies/129a-zero-result-curation-rules.json`)과의 대응
    query_norm   → term        (field_aliases.term)
    zero_results → zero_count  (field_aliases.zero_count)
    rank         → rank
    n · zero_rate_pct · last_kst · zero_then_researched → 큐레이터가 읽지 않는 참고 열
        · unique_browsers 가 없어 큐레이터가 zero_count 와 같다고 가정한다
          (항목에 unique_browsers_assumed=true 표시).
        · researched_rate 수치 열이 없어 기본값 0.0 이다 — zero_then_researched(불리언)를
          비율로 바꿔 넣지 않는다.

지키는 선
  · 실측 로그를 만들지 않는다. `data/drafts/` 아래 합성 표본(118-A top20 등)은
    운영 입력으로 거부한다.
  · 원본·인덱스 파일을 수정하지 않는다(전후 SHA-256 대조). 결과는 전부 status=draft,
    auto_publish=false 이며 사람 검수가 필요하다.
  · 표준출력·매니페스트에 검색어 원문을 남기지 않는다(건수·경로만).

CLI 예
    python3 scripts/run_zero_result_curation_pipeline.py \\
        --input weekly-zero-results-2026-12-26.csv \\
        --out-dir reports/142a-curation --run-id 2026-12-26 \\
        --as-of "2026-12-26T09:00:00+09:00"

    # 입력 검증만(엔진 호출 안 함)
    python3 scripts/run_zero_result_curation_pipeline.py --input export.json --dry-run
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys
from typing import Any

SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
ROOT = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

KST = dt.timezone(dt.timedelta(hours=9))
REQUIRED_COLUMNS = ("query_norm", "zero_results")
OPTIONAL_COLUMNS = ("rank", "n", "zero_rate_pct", "last_kst", "zero_then_researched")
SQL_COLUMNS = ("rank",) + REQUIRED_COLUMNS + ("n", "zero_rate_pct", "last_kst", "zero_then_researched")
UNMAPPED_NOTES = {
    "n": "총 검색 수 — 큐레이터 미사용(점수는 zero_count 기준)",
    "zero_rate_pct": "0건 비율(%) — 큐레이터 미사용",
    "last_kst": "마지막 검색 시각(KST) — 큐레이터 미사용",
    "zero_then_researched": "0건 뒤 +1~14일 KST 재검색 여부(불리언) — researched_rate 수치가 아니므로 0.0 기본값 유지",
}
ACTIONS = ("alias_add", "faq_add", "new_guide_draft")


class InputError(Exception):
    pass


def now_kst() -> dt.datetime:
    return dt.datetime.now(KST).replace(microsecond=0)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_key(name: Any) -> str:
    return str(name or "").strip().lower().replace(" ", "_").replace("-", "_")


def is_under(path: pathlib.Path, directory: pathlib.Path) -> bool:
    try:
        path.resolve().relative_to(directory.resolve())
        return True
    except ValueError:
        return False


def load_export(path: pathlib.Path) -> tuple[list[dict], str, list[str]]:
    """SQL ⑤ 출력 파일을 읽어 (행, 형식, 열 목록)을 돌려준다. 열 이름만 다듬는다."""
    if not path.is_file():
        raise InputError(f"입력 파일이 없습니다: {path}")
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None:
                raise InputError("CSV 헤더가 없습니다")
            fieldnames = [norm_key(c) for c in reader.fieldnames]
            rows = []
            for raw in reader:
                rows.append({norm_key(k): v for k, v in raw.items() if k is not None})
            return rows, "csv", fieldnames
    # JSON
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise InputError(f"JSON 파싱 실패: {exc}") from exc
    if isinstance(data, list):
        rows = data
        fmt = "json"
    elif isinstance(data, dict):
        if isinstance(data.get("rows"), list):
            rows = data["rows"]
            fmt = "json"
        elif isinstance(data.get("items"), list):
            rows = data["items"]
            fmt = "json"
        elif isinstance(data.get("data"), list):
            rows = data["data"]
            fmt = "json"
        else:
            raise InputError("JSON 은 행 배열 또는 {\"rows\": [...]} 형태여야 합니다")
    else:
        raise InputError("JSON 최상위가 배열·객체가 아닙니다")
    if not all(isinstance(r, dict) for r in rows):
        raise InputError("모든 행이 객체여야 합니다")
    columns: list[str] = []
    for r in rows:
        for k in r.keys():
            nk = norm_key(k)
            if nk not in columns:
                columns.append(nk)
    return rows, fmt, columns


def validate_rows(rows: list[dict], columns: list[str]) -> dict:
    """⑤ 출력 계약 검증. 원문 검색어는 오류 메시지에 넣지 않는다."""
    missing = [c for c in REQUIRED_COLUMNS if c not in columns]
    if missing:
        raise InputError(
            "필수 열 누락: " + ", ".join(missing) +
            " — supabase/analytics_reports_5.sql ⑤ 쿼리 출력(rank, query_norm, n, zero_results, "
            "zero_rate_pct, last_kst, zero_then_researched)인지 확인하세요"
        )
    if len(rows) > 20:
        # TOP 20 계약을 넘는 행이 있으면 경고만 한다(자르지 않음).
        pass
    bad_rows: list[int] = []
    for i, row in enumerate(rows, start=1):
        term = row.get("query_norm")
        zr = row.get("zero_results")
        if not isinstance(term, str) or not term.strip():
            bad_rows.append(i)
            continue
        try:
            znum = int(str(zr).strip())
        except (TypeError, ValueError):
            bad_rows.append(i)
            continue
        if znum <= 0:
            bad_rows.append(i)
    if bad_rows:
        raise InputError(
            f"query_norm 이 비었거나 zero_results 가 1 이상 정수가 아닌 행: {len(bad_rows)}개 "
            f"(행 번호 {bad_rows[:10]})"
        )
    # 중복 query_norm 경고
    seen: dict[str, int] = {}
    dup = 0
    for row in rows:
        key = row["query_norm"].strip()
        seen[key] = seen.get(key, 0) + 1
        if seen[key] == 2:
            dup += 1
    return {
        "rows": len(rows),
        "columns": columns,
        "missing_columns": missing,
        "extra_columns": [c for c in columns if c not in SQL_COLUMNS],
        "read_by_curator": ["query_norm", "zero_results", "rank"],
        "unmapped": sorted(c for c in columns if c in UNMAPPED_NOTES),
        "duplicate_query_norm": dup,
        "over_top20": len(rows) > 20,
    }


def expand_readonly_sources(root: pathlib.Path, rules: dict) -> list[pathlib.Path]:
    paths: list[pathlib.Path] = []
    for pattern in (rules.get("guardrails") or {}).get("read_only_sources") or []:
        matches = sorted(root.glob(pattern))
        paths.extend(p for p in matches if p.is_file())
    return paths


def snapshot_hashes(paths: list[pathlib.Path]) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in paths:
        out[p.as_posix()] = sha256_file(p)
    return out


def verify_draft_only(result: dict) -> list[str]:
    problems: list[str] = []
    if result.get("status") != "draft":
        problems.append(f"top-level status 가 draft 가 아님: {result.get('status')!r}")
    if result.get("auto_publish") is not False:
        problems.append("top-level auto_publish 가 false 가 아님")
    forbidden = set((result.get("guardrails") or {}).get("forbidden_statuses") or [])
    queues = result.get("queues") or {}
    for name in ACTIONS:
        for item in queues.get(name) or []:
            if item.get("status") != "draft":
                problems.append(f"{item.get('id')}: status 가 draft 가 아님({item.get('status')!r})")
            if item.get("auto_publish") is not False:
                problems.append(f"{item.get('id')}: auto_publish 가 false 가 아님")
            if item.get("status") in forbidden:
                problems.append(f"{item.get('id')}: 금지 status {item.get('status')!r}")
    return problems


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Supabase 0건 검색어 TOP 20 → 129-A 큐레이션 파이프라인 어댑터 (draft 전용)")
    p.add_argument("--input", required=True, help="SQL ⑤ 출력 CSV/JSON 경로 (data/drafts 합성 표본 불가)")
    p.add_argument("--out-dir", default=None, help="큐레이션 결과 출력 디렉터리 (dry-run 아니면 필수)")
    p.add_argument("--run-id", default=None,
                   help="출력 파일 접두사 (기본: 현재 KST 시각 YYYYMMDD-HHMMSS)")
    p.add_argument("--as-of", default=None, help="큐레이터 generated_at 고정값(ISO 8601)")
    p.add_argument("--report-date", default=None, help="SQL $1 기준일 D (YYYY-MM-DD) — 매니페스트 기록용")
    p.add_argument("--repo-root", default=str(ROOT), help="저장소 루트")
    p.add_argument("--rules", default=None, help="129-A 정책 JSON 경로 (큐레이터에 그대로 전달)")
    p.add_argument("--prior-draft", default=None, help="참고용 118-A 초안 경로 ('none' 포함, 큐레이터에 전달)")
    p.add_argument("--dry-run", action="store_true", help="입력 검증만 하고 엔진을 호출하지 않음")
    p.add_argument("--json", action="store_true", help="표준출력을 JSON 요약으로")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = pathlib.Path(args.repo_root).resolve()
    input_path = pathlib.Path(args.input).resolve()
    drafts_dir = root / "data" / "drafts"

    # 합성 표본(drafts)은 운영 입력으로 쓰지 않는다.
    if is_under(input_path, drafts_dir):
        print("[142a-pipeline] 오류: data/drafts 아래 파일은 합성 표본이므로 운영 입력으로 쓸 수 없습니다. "
              "Supabase SQL Editor 에서 ⑤ 쿼리 결과를 CSV/JSON 으로 내보낸 파일을 지정하세요.", file=sys.stderr)
        return 2

    try:
        rows, fmt, columns = load_export(input_path)
        validation = validate_rows(rows, columns)
    except InputError as exc:
        print(f"[142a-pipeline] 입력 오류: {exc}", file=sys.stderr)
        return 2

    run_id = args.run_id or now_kst().strftime("%Y%m%d-%H%M%S")
    out_dir = pathlib.Path(args.out_dir).resolve() if args.out_dir else None

    plan = {
        "input": {"file": input_path.name, "format": fmt, "sha256": sha256_file(input_path),
                  "rows": len(rows)},
        "validation": validation,
        "run_id": run_id,
        "out_dir": str(out_dir) if out_dir else None,
        "report_date": args.report_date,
        "dry_run": bool(args.dry_run),
    }

    if len(rows) == 0:
        print("[142a-pipeline] 입력 0행 — 큐레이션할 0건 검색어가 없습니다(엔진 호출 안 함).")
        if args.json:
            print(json.dumps({**plan, "status": "empty"}, ensure_ascii=False))
        return 0

    if args.dry_run:
        if args.json:
            print(json.dumps({**plan, "status": "validated"}, ensure_ascii=False))
        else:
            print(f"[142a-pipeline] dry-run OK — rows={len(rows)} format={fmt} "
                  f"unmapped={validation['unmapped']} (엔진 호출 안 함)")
        return 0

    if out_dir is None:
        print("[142a-pipeline] 입력 오류: --out-dir 를 지정하세요(또는 --dry-run).", file=sys.stderr)
        return 2
    out_json = out_dir / f"{run_id}-curation.json"
    out_md = out_dir / f"{run_id}-curation.md"
    manifest_path = out_dir / f"{run_id}-run.json"
    for target in (out_json, out_md, manifest_path):
        if target.exists():
            print(f"[142a-pipeline] 입력 오류: 출력 파일이 이미 있습니다 — 덮어쓰지 않습니다: {target}", file=sys.stderr)
            return 2

    rules_path_for_read = pathlib.Path(args.rules) if args.rules else root / "data/policies/129a-zero-result-curation-rules.json"
    if not rules_path_for_read.is_absolute():
        rules_path_for_read = root / rules_path_for_read
    try:
        rules = json.loads(rules_path_for_read.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"[142a-pipeline] 정책 JSON 을 읽지 못했습니다: {exc}", file=sys.stderr)
        return 2

    readonly_paths = expand_readonly_sources(root, rules)
    before = snapshot_hashes(readonly_paths)

    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, str(root / "scripts" / "zero_result_curator.py"),
        "--input", str(input_path),
        "--repo-root", str(root),
        "--out-json", str(out_json),
        "--out-md", str(out_md),
        "--strict", "--quiet",
    ]
    if args.rules:
        cmd += ["--rules", str(args.rules)]
    if args.prior_draft:
        cmd += ["--prior-draft", str(args.prior_draft)]
    if args.as_of:
        cmd += ["--as-of", args.as_of]

    proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()[-800:]
        print(f"[142a-pipeline] 큐레이터 실패(exit {proc.returncode}): {detail}", file=sys.stderr)
        return 1
    if not out_json.is_file():
        print("[142a-pipeline] 큐레이터가 JSON 출력을 만들지 않았습니다.", file=sys.stderr)
        return 1

    result = json.loads(out_json.read_text(encoding="utf-8"))
    problems = verify_draft_only(result)
    after = snapshot_hashes(readonly_paths)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    if changed:
        problems.append(f"읽기 전용 원본이 변경됨: {len(changed)}개")

    manifest = {
        "schema_version": "1.0.0",
        "kind": "nexa-zero-result-curation-pipeline-run",
        "run_id": run_id,
        "generated_at": now_kst().isoformat(),
        "report_date": args.report_date,
        "input": {
            "file": input_path.name,
            "format": fmt,
            "sha256": plan["input"]["sha256"],
            "rows": len(rows),
        },
        "validation": validation,
        "mapping": {
            "term": "query_norm",
            "zero_count": "zero_results",
            "rank": "rank",
            "unique_browsers": "missing → curator assumes zero_count (unique_browsers_assumed=true)",
            "researched_rate": "missing → 0.0 default",
            "unmapped_sql_columns": validation["unmapped"],
            "notes": UNMAPPED_NOTES,
        },
        "curator": {
            "engine": "scripts/zero_result_curator.py",
            "exit_code": proc.returncode,
            "out_json": out_json.name,
            "out_md": out_md.name,
        },
        "result_summary": result.get("summary"),
        "guardrail_check": {"passed": not problems, "problems": problems},
        "readonly_sources_unchanged": not changed,
        "status": result.get("status"),
        "auto_publish": result.get("auto_publish"),
        "requires_human_review": True,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if problems:
        print(f"[142a-pipeline] 가드레일 위반: {problems}", file=sys.stderr)
        return 1

    summary = result.get("summary") or {}
    print(f"[142a-pipeline] OK run_id={run_id} rows={len(rows)} triage={summary.get('triage_rows')} "
          f"actionable={summary.get('actionable_total')} "
          f"pii_masked={summary.get('dropped_pii_rows')} draft_only=ok")
    print(f"  json: {out_json}")
    print(f"  md  : {out_md}")
    print(f"  run : {manifest_path}")
    if args.json:
        print(json.dumps({**plan, "status": "ok", "summary": summary}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
