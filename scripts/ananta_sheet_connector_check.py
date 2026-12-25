#!/usr/bin/env python3
"""무한대(ANANTA) `ananta_missions` 시트 탭 — 연결 계약 어댑터·체커 (127-A).

    python3 scripts/ananta_sheet_connector_check.py                       # 샘플 시트 JSON 으로 계약 점검
    python3 scripts/ananta_sheet_connector_check.py --json                # 요약 JSON 전체
    python3 scripts/ananta_sheet_connector_check.py --input FILE          # 실제 응답 파일(CSV/TSV/JSON)
    python3 scripts/ananta_sheet_connector_check.py --input FILE --format tsv --previous OLD.json
    python3 scripts/ananta_sheet_connector_check.py --selftest            # CSV·TSV·JSON 3형식 자체 점검

무엇을 하나
  · `ananta_missions` 탭의 **실제 응답 형태**(Google Sheets 값 응답 JSON · CSV · TSV · JSON 레코드)를
    받아 `scripts/validate_ananta_missions_sheet.py` · `data/schemas/ananta-missions.schema.json` 의
    계약(18열)으로 변환·검증한다.
      - 헤더를 소문자·밑줄 정규화해서 시트 열 이름과 맞춘다. 필수 열 누락 · 빈 헤더 · 헤더 중복 ·
        헤더보다 긴 행(구조 오류)은 문제로 남긴다.
      - 셀 행은 `validate_ananta_missions_sheet.from_sheet_row()` 로 JSON 행(18필드)으로 디코드한다.
        (`aliases`·`open_world_elements` 는 `|`, `steps` 는 줄바꿈 목록 — 120-A 스키마 그대로)
      - `validate_ananta_missions_sheet.validate_ananta_rows()` 로 검증한다:
          * `status` 는 published | draft 만. 공개 산출물은 `published` 행만(초안 제외).
          * `slug` 시트 전체(초안 포함) 중복 차단 · 형식 `^[a-z0-9]+(-[a-z0-9]+)*$`
          * 필수 열 누락·빈 값 차단 · `verified_at` 실달력 날짜 · `steps` 1개 이상
          * `region`/`district`/`open_world_elements` 허용 어휘 · `category` 필수
          * `official_source_url` 은 http(s) 이고 호스트가 공식 출처(official_links + *.anantagame.com).
            `status == 'published'` 행은 official_source_url 필수.
      - 문제가 하나라도 있으면 **계약 차단(blocked=true)** — 공개 산출물(`missions`)과 라우트 매니페스트는
        비워서 돌려준다(깨진 시트가 일부만 노출되는 일을 막는다).
  · 통과한 `published` 행은 Next.js `/ananta/missions/[slug]` 소비 구조로 변환한다
    (`to_nextjs_mission()`):
      params: {"slug": slug}  · route: "/ananta/missions/[slug]" · canonical / alternates(ko·en·zh-Hant)
      title · verified_at · lastmod · mission(18필드 정본 JSON)
  · 연결 상태 — 실제 시트 ID·서비스 계정 자격증명 환경변수 **이름만** 확인하고(값은 읽지도 출력하지도
    않음) 값이 없으면 `connection.status = "not_connected_mock_contract_only"` 로 명확히 기록한다.
    이 스크립트는 외부 API 를 호출하지 않는다 — 응답 파일/합성 샘플로만 계약을 검증한다.
      준비 환경변수(이름만): NEXA_ANANTA_SHEET_ID · GOOGLE_SERVICE_ACCOUNT_EMAIL · GOOGLE_PRIVATE_KEY
      (또는 GOOGLE_APPLICATION_CREDENTIALS) · NEXA_ANANTA_SHEET_TAB · NEXA_ANANTA_SHEET_RANGE

이 파일은 읽기만 하고 데이터를 고치지 않는다. 종료 코드 0 = 계약 통과, 1 = 문제 있음.
"""
from __future__ import annotations

import argparse
import copy
import csv
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_ananta_missions_sheet as vam  # noqa: E402

SAMPLE_PATH = Path(vam.SAMPLE_PATH)
SCHEMA_PATH = Path(vam.SCHEMA_PATH)
SCHEMA = vam.SCHEMA

CONNECTION_NOT_CONNECTED = "not_connected_mock_contract_only"
CONNECTION_CREDENTIALS_ONLY = "credentials_present_live_unverified"

# 환경변수 **이름만** 다룬다 — 값은 어떤 출력에도 남기지 않는다.
REQUIRED_ENV_NAMES: tuple[str, ...] = (
    "NEXA_ANANTA_SHEET_ID",
    "GOOGLE_SERVICE_ACCOUNT_EMAIL",
    "GOOGLE_PRIVATE_KEY",
)
OPTIONAL_ENV_NAMES: tuple[str, ...] = (
    "GOOGLE_APPLICATION_CREDENTIALS",
    "NEXA_ANANTA_SHEET_TAB",
    "NEXA_ANANTA_SHEET_RANGE",
)

DEFAULT_TAB = "ananta_missions"
NEXTJS_ROUTE = "/ananta/missions/[slug]"
SCHEMA_ROUTE_PATTERN = str(SCHEMA["x-nexa"]["route"]["pattern"])
SHEET_ORDER: tuple[str, ...] = tuple(vam.ALL_COLUMNS)
LANG_KEYS: tuple[str, ...] = tuple(vam.LANG_PREFIXES)

FORMAT_CSV = "csv"
FORMAT_TSV = "tsv"
FORMAT_JSON_VALUES = "json_values"
FORMAT_JSON_TABLE = "json_table"
FORMAT_JSON_RECORDS = "json_records"


# --------------------------------------------------------------------------- 연결 상태
def connection_status(environ=None) -> dict:
    """자격증명 환경변수의 **존재 여부(boolean)** 만 확인한다. 값은 읽어도 남기지 않는다."""
    env = os.environ if environ is None else environ
    present = {name: bool(str(env.get(name, "") or "").strip()) for name in REQUIRED_ENV_NAMES}
    optional_present = {name: bool(str(env.get(name, "") or "").strip()) for name in OPTIONAL_ENV_NAMES}
    has_sheet_id = present["NEXA_ANANTA_SHEET_ID"]
    has_creds = ((present["GOOGLE_SERVICE_ACCOUNT_EMAIL"] and present["GOOGLE_PRIVATE_KEY"])
                 or optional_present["GOOGLE_APPLICATION_CREDENTIALS"])
    connected_credentials = bool(has_sheet_id and has_creds)
    if connected_credentials:
        status = CONNECTION_CREDENTIALS_ONLY
        note = ("환경변수 이름은 감지됐지만 이 스크립트는 외부 API 를 호출하지 않는다. "
                "응답 파일(CSV/TSV/JSON) 입력으로만 계약을 검증하며 실연결 검증은 별도 승인 후.")
    else:
        status = CONNECTION_NOT_CONNECTED
        note = ("실제 시트 ID·서비스 계정 자격증명이 없어 실연결 검증은 하지 못했다. "
                "합성 샘플 응답으로만 어댑터 계약(E2E)을 검증했다.")
    return {
        "status": status,
        "live_fetch_attempted": False,
        "required_env_names": list(REQUIRED_ENV_NAMES),
        "optional_env_names": list(OPTIONAL_ENV_NAMES),
        "env_present": present,
        "optional_env_present": optional_present,
        "note": note,
    }


# --------------------------------------------------------------------------- 헤더 · 셀
def _norm_header_name(cell) -> str:
    if cell is None:
        return ""
    return str(cell).replace("\ufeff", "").strip().lower().replace(" ", "_")


def _is_blank_row(cells) -> bool:
    return all(str(c).strip() == "" for c in cells)


def _cell_text(value) -> str:
    return "" if value is None else str(value)


# --------------------------------------------------------------------------- 응답 파싱
def _first_line(text: str) -> str:
    for line in text.splitlines():
        if line.strip():
            return line
    return ""


def _parse_delimited(text: str, delimiter: str) -> dict:
    fmt = FORMAT_TSV if delimiter == "\t" else FORMAT_CSV
    reader = csv.reader(io.StringIO(text), delimiter=delimiter, quotechar='"')
    raw_rows = [r for r in reader if not _is_blank_row(r)]
    problems: list[str] = []
    if not raw_rows:
        return {"format": fmt, "header": [], "rows": [], "records": False,
                "problems": ["응답이 비어 있습니다"]}
    header = [_norm_header_name(c) for c in raw_rows[0]]
    rows: list[list[str]] = []
    for line_no, r in enumerate(raw_rows[1:], start=2):
        if len(r) > len(header):
            problems.append(
                f"{fmt.upper()} {line_no}행: 셀 {len(r)}개가 헤더 {len(header)}열보다 많습니다")
        rows.append(list(r))
    return {"format": fmt, "header": header, "rows": rows, "records": False, "problems": problems}


def _parse_json_payload(payload) -> dict:
    problems: list[str] = []
    if isinstance(payload, dict) and isinstance(payload.get("values"), list):
        values = payload["values"]
        if str(payload.get("majorDimension", "ROWS")).upper() == "COLUMNS":
            values = [list(col) for col in zip(*values)] if values else []
        grid = [[_cell_text(c) for c in row] for row in values if isinstance(row, list)]
        grid = [r for r in grid if not _is_blank_row(r)]
        if not grid:
            return {"format": FORMAT_JSON_VALUES, "header": [], "rows": [], "records": False,
                    "problems": ["values 가 비어 있습니다"]}
        header = [_norm_header_name(c) for c in grid[0]]
        for line_no, row in enumerate(grid[1:], start=2):
            if len(row) > len(header):
                problems.append(
                    f"JSON values {line_no}행: 셀 {len(row)}개가 헤더 {len(header)}열보다 많습니다")
        return {"format": FORMAT_JSON_VALUES, "header": header,
                "rows": grid[1:], "records": False, "problems": problems}

    if isinstance(payload, dict) and isinstance(payload.get("rows"), list):
        rows_raw = payload["rows"]
        header_raw = payload.get("header") or payload.get("columns")
        if header_raw is None and rows_raw and all(isinstance(r, dict) for r in rows_raw):
            records = [{_norm_header_name(k): v for k, v in r.items()} for r in rows_raw]
            header = list(dict.fromkeys(k for r in records for k in r))
            return {"format": FORMAT_JSON_RECORDS, "header": header, "rows": records,
                    "records": True, "problems": problems}
        if header_raw is None:
            return {"format": FORMAT_JSON_TABLE, "header": [], "rows": [], "records": False,
                    "problems": ["rows 가 있는데 헤더(header/columns) 가 없습니다"]}
        header = [_norm_header_name(c) for c in header_raw]
        rows = []
        for idx, r in enumerate(rows_raw, start=2):
            if isinstance(r, dict):
                rows.append({_norm_header_name(k): v for k, v in r.items()})
            elif isinstance(r, list):
                if len(r) > len(header):
                    problems.append(f"JSON {idx}행: 셀 {len(r)}개가 헤더 {len(header)}열보다 많습니다")
                rows.append([_cell_text(c) for c in r])
            else:
                problems.append(f"JSON {idx}행: 행이 배열/객체가 아닙니다")
        return {"format": FORMAT_JSON_TABLE, "header": header, "rows": rows, "records": False,
                "problems": problems}

    if isinstance(payload, list):
        if not payload:
            return {"format": FORMAT_JSON_VALUES, "header": [], "rows": [], "records": False,
                    "problems": ["응답 목록이 비어 있습니다"]}
        if all(isinstance(r, dict) for r in payload):
            records = [{_norm_header_name(k): v for k, v in r.items()} for r in payload]
            header = list(dict.fromkeys(k for r in records for k in r))
            return {"format": FORMAT_JSON_RECORDS, "header": header, "rows": records,
                    "records": True, "problems": problems}
        if all(isinstance(r, list) for r in payload):
            grid = [[_cell_text(c) for c in row] for row in payload]
            grid = [r for r in grid if not _is_blank_row(r)]
            if not grid:
                return {"format": FORMAT_JSON_VALUES, "header": [], "rows": [], "records": False,
                        "problems": ["응답 목록이 비어 있습니다"]}
            header = [_norm_header_name(c) for c in grid[0]]
            for line_no, row in enumerate(grid[1:], start=2):
                if len(row) > len(header):
                    problems.append(
                        f"JSON values {line_no}행: 셀 {len(row)}개가 헤더 {len(header)}열보다 많습니다")
            return {"format": FORMAT_JSON_VALUES, "header": header,
                    "rows": grid[1:], "records": False, "problems": problems}
        return {"format": FORMAT_JSON_VALUES, "header": [], "rows": [], "records": False,
                "problems": ["JSON 배열 원소가 객체도 배열도 아닙니다"]}

    return {"format": "unknown", "header": [], "rows": [], "records": False,
            "problems": [f"지원하지 않는 응답 형식: {type(payload).__name__}"]}


def parse_sheet_payload(payload, fmt: str = "auto") -> dict:
    """응답(문자열 텍스트 · JSON 문자열 · dict/list) → {format, header, rows, records, problems}."""
    fmt = (fmt or "auto").lower()
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    if isinstance(payload, str):
        text = payload
        head = text.lstrip()[:1]
        if fmt == "json" or (fmt == "auto" and head in ("{", "[")):
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError as exc:
                return {"format": "json", "header": [], "rows": [], "records": False,
                        "problems": [f"JSON 을 해석하지 못했습니다: {exc.msg} (line {exc.lineno})"]}
            return _parse_json_payload(parsed)
        if fmt == "tsv":
            return _parse_delimited(text, "\t")
        if fmt == "csv":
            return _parse_delimited(text, ",")
        # auto — 첫 줄에 탭이 있으면 TSV, 아니면 CSV
        delimiter = "\t" if "\t" in _first_line(text) else ","
        return _parse_delimited(text, delimiter)
    if isinstance(payload, (dict, list)):
        return _parse_json_payload(payload)
    return {"format": "unknown", "header": [], "rows": [], "records": False,
            "problems": [f"지원하지 않는 응답 형식: {type(payload).__name__}"]}


# --------------------------------------------------------------------------- 행 변환 · 검증
def _header_problems(header: list[str]) -> tuple[list[str], list[str], list[str], list[str]]:
    """헤더 문제 · 누락 필수 열 · 누락 선택 열 · 알 수 없는 열."""
    problems: list[str] = []
    blank_positions = [i + 1 for i, name in enumerate(header) if name == ""]
    if blank_positions:
        problems.append(f"헤더에 빈 열 이름이 있습니다 (열 {blank_positions})")
    seen: set[str] = set()
    dups: list[str] = []
    for name in header:
        if name and name in seen and name not in dups:
            dups.append(name)
        seen.add(name)
    if dups:
        problems.append(f"헤더 열 이름 중복: {dups}")
    missing_required = [c for c in vam.REQUIRED_COLUMNS if c not in header]
    missing_optional = [c for c in SHEET_ORDER if c not in vam.REQUIRED_COLUMNS and c not in header]
    unknown = [c for c in header if c and c not in SHEET_ORDER]
    if missing_required:
        problems.append(f"필수 열 누락: {missing_required}")
    return problems, missing_required, missing_optional, unknown


def find_duplicate_slugs(rows: list[dict]) -> dict:
    seen: dict[str, list[int]] = {}
    for idx, row in enumerate(rows):
        slug = row.get("slug") if isinstance(row, dict) else None
        if isinstance(slug, str) and slug.strip():
            seen.setdefault(slug, []).append(idx)
    return {slug: idxs for slug, idxs in seen.items() if len(idxs) > 1}


def _rows_from_parsed(parsed: dict) -> list[dict]:
    header = parsed["header"]
    rows: list[dict] = []
    if parsed["records"]:
        for rec in parsed["rows"]:
            if isinstance(rec, dict):
                rows.append(vam.from_sheet_row(dict(rec)))
            else:
                rows.append({"__record__": rec})
        return rows
    for cells in parsed["rows"]:
        if isinstance(cells, dict):
            rows.append(vam.from_sheet_row(dict(cells)))
            continue
        row_cells: dict = {}
        for idx, name in enumerate(header):
            if not name:
                continue
            if idx < len(cells):
                row_cells[name] = cells[idx]
            # 짧은 행(뒤쪽 빈 셀 생략)은 키를 두지 않는다 → from_sheet_row 가 빈 값으로 채운다
        rows.append(vam.from_sheet_row(row_cells))
    return rows


# --------------------------------------------------------------------------- Next.js 소비 구조
def to_nextjs_mission(row: dict) -> dict:
    """검증된 published JSON 행 → Next.js `/ananta/missions/[slug]` 소비 구조."""
    slug = row["slug"]
    return {
        "params": {"slug": slug},
        "route": NEXTJS_ROUTE,
        "canonical": vam.mission_url(slug, "ko"),
        "alternates": {lang: vam.mission_url(slug, lang) for lang in LANG_KEYS},
        "title": str(row.get("title", "")),
        "verified_at": str(row.get("verified_at", "")),
        "lastmod": str(row.get("verified_at", "")),
        "mission": copy.deepcopy(row),
    }


def build_route_manifest(published: list[dict]) -> list[dict]:
    return [to_nextjs_mission(row) for row in published]


# --------------------------------------------------------------------------- 실행
def run_connector(payload, *, fmt: str = "auto", tab: str = DEFAULT_TAB,
                  previous_rows: list[dict] | None = None, removed_slugs=(),
                  environ=None) -> dict:
    """응답 → 계약 검증 → Next.js 소비 구조. 문제가 있으면 공개 산출물을 비운다(blocked)."""
    parsed = parse_sheet_payload(payload, fmt=fmt)
    header = parsed["header"]
    problems: list[str] = list(parsed["problems"])

    header_problems, missing_required, missing_optional, unknown = _header_problems(header)
    problems.extend(header_problems)

    rows = _rows_from_parsed(parsed)
    if rows:
        problems.extend(vam.validate_ananta_rows(rows))
    elif not parsed["problems"]:
        problems.append("행이 없습니다 (헤더만 있거나 빈 시트)")

    duplicates = find_duplicate_slugs(rows)

    published = vam.published_rows(rows)
    draft = vam.draft_rows(rows)
    other_status = [r for r in rows
                    if isinstance(r, dict) and r.get("status") not in ("published", "draft")]

    slug_stability: list[str] = []
    if previous_rows is not None:
        slug_stability = vam.slug_stability_problems(previous_rows, rows, removed_slugs=removed_slugs)
        problems.extend(slug_stability)

    blocked = bool(problems)
    missions = [] if blocked else build_route_manifest(published)

    return {
        "task": "127-A",
        "tab": tab,
        "connection": connection_status(environ),
        "format": parsed["format"],
        "header": list(header),
        "missing_required_columns": missing_required,
        "missing_optional_columns": missing_optional,
        "unknown_columns": unknown,
        "rows_total": len(rows),
        "rows_published": len(published),
        "rows_draft": len(draft),
        "rows_other_status": len(other_status),
        "published_slugs": [r.get("slug") for r in published],
        "excluded_draft_slugs": [r.get("slug") for r in draft],
        "duplicate_slugs": duplicates,
        "problems": problems,
        "contract_ok": not blocked,
        "blocked": blocked,
        "missions": missions,
        "route_manifest": missions,
        "nextjs_consumer": {
            "route": NEXTJS_ROUTE,
            "schema_route_pattern": SCHEMA_ROUTE_PATTERN,
            "param": "slug",
            "static_params": [m["params"] for m in missions],
            "alternates_langs": list(LANG_KEYS),
            "wired_into_build": False,
        },
        "slug_stability_problems": slug_stability,
    }


# --------------------------------------------------------------------------- 렌더 (테스트·샘플용)
def render_delimited(sheet_rows: list[dict], header=None, delimiter: str = ",") -> str:
    """시트 행(dict) 목록 → CSV/TSV 텍스트. 셀 안 줄바꿈·구분자는 따옴표로 감싼다."""
    cols = list(header) if header is not None else list(SHEET_ORDER)
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=delimiter, quotechar='"', lineterminator="\n")
    writer.writerow(cols)
    for row in sheet_rows:
        writer.writerow([_cell_text(row.get(col)) for col in cols])
    return buf.getvalue()


def render_values_json(sheet_rows: list[dict], header=None, *, sheet_range: str | None = None) -> dict:
    """시트 행(dict) 목록 → Google Sheets values 응답 형태(JSON)."""
    cols = list(header) if header is not None else list(SHEET_ORDER)
    values = [cols] + [[_cell_text(row.get(col)) for col in cols] for row in sheet_rows]
    out = {"majorDimension": "ROWS", "values": values}
    if sheet_range:
        out["range"] = sheet_range
    return out


# --------------------------------------------------------------------------- 자체 점검
def _selftest() -> int:
    sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
    rows = sample["rows"]
    sheet_rows = vam.to_sheet_rows(rows)
    csv_text = render_delimited(sheet_rows, SHEET_ORDER, ",")
    tsv_text = render_delimited(sheet_rows, SHEET_ORDER, "\t")
    json_values = render_values_json(sheet_rows, SHEET_ORDER,
                                     sheet_range="ananta_missions!A1:R4")

    reports = [
        run_connector(csv_text, fmt="csv", environ={}),
        run_connector(tsv_text, fmt="tsv", environ={}),
        run_connector(json.dumps(json_values, ensure_ascii=False), fmt="json", environ={}),
        run_connector(sample, fmt="json", environ={}),
    ]
    for report in reports:
        assert report["contract_ok"], report["problems"]
        assert report["rows_total"] == 3, report["rows_total"]
        assert report["rows_published"] == 1, report["rows_published"]
        assert report["rows_draft"] == 2, report["rows_draft"]
        assert report["published_slugs"] == ["sample-nova-city-downtown-explore"]
        assert report["nextjs_consumer"]["static_params"] == [{"slug": "sample-nova-city-downtown-explore"}]
        assert report["connection"]["status"] == CONNECTION_NOT_CONNECTED
    assert reports[0]["missions"] == reports[1]["missions"] == reports[2]["missions"] == reports[3]["missions"]

    # 음성 점검 — published slug 중복 차단 · 공식 호스트 위반 차단
    dup_rows = [vam.to_sheet_row(dict(rows[0], slug="dup-slug")),
                vam.to_sheet_row(dict(rows[0], slug="dup-slug"))]
    dup_report = run_connector(render_delimited(dup_rows, SHEET_ORDER, ","), fmt="csv", environ={})
    assert not dup_report["contract_ok"] and dup_report["blocked"] and dup_report["missions"] == []
    assert "dup-slug" in dup_report["duplicate_slugs"]
    bad_rows = [vam.to_sheet_row(dict(rows[0], official_source_url="https://example.com/x"))]
    bad_report = run_connector(render_delimited(bad_rows, SHEET_ORDER, ","), fmt="csv", environ={})
    assert not bad_report["contract_ok"] and any("official_source_url" in p for p in bad_report["problems"])

    print("[ananta-connector] 자체 점검 OK — CSV·TSV·JSON values·JSON records 4형식 · "
          "published 1 / draft 2 · slug 중복 차단 · 공식 호스트 차단 · "
          "connection=not_connected_mock_contract_only")
    return 0


# --------------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="ANANTA ananta_missions 시트 탭 연결 계약 어댑터·체커 (127-A)")
    parser.add_argument("path", nargs="?", help="응답 파일 경로(CSV/TSV/JSON)")
    parser.add_argument("--input", dest="input_opt", help="응답 파일 경로(명시형)")
    parser.add_argument("--format", choices=("auto", "csv", "tsv", "json"), default="auto",
                        help="응답 형식 (기본 auto)")
    parser.add_argument("--tab", default=DEFAULT_TAB, help="시트 탭 이름(기본 ananta_missions)")
    parser.add_argument("--previous", help="이전 시트 JSON — slug 불변(URL 불변) 비교")
    parser.add_argument("--removed-slug", action="append", default=[],
                        help="의도적으로 삭제한 slug(반복 지정)")
    parser.add_argument("--json", action="store_true", help="요약 JSON 전체 출력")
    parser.add_argument("--selftest", action="store_true", help="CSV·TSV·JSON 자체 점검")
    args = parser.parse_args(argv)

    if args.selftest:
        return _selftest()

    input_path = args.input_opt or args.path
    previous_rows = None
    if input_path:
        try:
            raw_text = Path(input_path).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"[ananta-connector] 입력을 읽지 못했습니다: {exc}", file=sys.stderr)
            return 1
        payload = raw_text
    else:
        payload = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))

    if args.previous:
        try:
            prev = json.loads(Path(args.previous).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[ananta-connector] 이전 시트를 읽지 못했습니다: {exc}", file=sys.stderr)
            return 1
        previous_rows = prev.get("rows") if isinstance(prev, dict) else prev

    report = run_connector(payload, fmt=args.format, tab=args.tab,
                           previous_rows=previous_rows, removed_slugs=args.removed_slug)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"[ananta-connector] tab={report['tab']} · connection={report['connection']['status']}"
            f" · format={report['format']} · published {report['rows_published']}/{report['rows_total']}"
            f" · draft {report['rows_draft']} · routes {len(report['missions'])}"
            f" · contract {'OK' if report['contract_ok'] else 'BLOCKED'}"
        )
        if report["problems"]:
            for problem in report["problems"]:
                print(f"  · {problem}", file=sys.stderr)
            print(f"[ananta-connector] 문제 {len(report['problems'])}건 — 공개 산출물 차단", file=sys.stderr)
    return 0 if report["contract_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
