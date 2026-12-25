#!/usr/bin/env python3
"""실버 팰리스 `missions` 시트 — 10열 스키마 정합성 검증 · 손실 없는 변환 (115-A).

    python3 scripts/validate_missions_sheet.py                  # data/game-data/silver-palace/missions.json 검사
    python3 scripts/validate_missions_sheet.py --json           # 검사 요약을 JSON 으로 출력
    python3 scripts/validate_missions_sheet.py --path FILE      # 다른 시트 JSON 검사

무엇을 하나
  · 109-A 운영팩이 정한 **10열**(`status, slug, title, aliases, next_action,
    location_or_requirement, steps, game_version, verified_at, source_url`)이
    정적 JSON(`data/game-data/silver-palace/missions.json`) 행에 모두 있는지 확인합니다.
  · 정적 JSON 행은 10열 밖에 `category`·`tip`·`likes` 3필드가 더 있습니다(총 13필드).
    `to_sheet_row()` / `from_sheet_row()` 는 10열을 시트 셀(문자열)로, 13필드를 JSON 행으로
    **잃는 필드 없이** 왕복 변환합니다. 시트에 없는 열은 그대로 통과시킵니다.
  · 시트 셀 직렬화 규칙(시트 CMS 이관 S6 대응):
      - `aliases` : `|` 로 잇고, 값 안의 `\\` · `|` · 줄바꿈은 `\\` 로 이스케이프
      - `steps`   : 줄바꿈(`\\n`)으로 잇고, 값 안의 `\\` · 줄바꿈은 `\\` 로 이스케이프
      - 그 밖의 열: 문자열 그대로 (`likes` 는 정수 문자열)
  · 검증 규칙
      - `status` 는 `published` | `draft` 만 허용. 공개 노출(`published_rows()`)은 `published` 만 돌려줍니다.
      - `slug` 필수 · `^[a-z0-9]+(-[a-z0-9]+)*$` · 시트 전체에서 중복 금지(초안 포함).
      - 필수 열(`status, slug, title, next_action, location_or_requirement, steps,
        game_version, verified_at`)의 누락 · 빈 문자열 금지.
      - `steps` 는 1개 이상의 비어 있지 않은 문자열 배열.
      - `aliases` 는 문자열 배열(각 값 비어 있지 않음, 중복 금지). 없어도 됩니다.
      - `verified_at` 은 `YYYY-MM-DD` 실제 달력 날짜.
      - `source_url` 은 있으면 `http(s)://호스트…` 형식(공백 금지). 없어도 됩니다.
      - 확장 열: `category` 필수(로더 `scripts/game_data.py` 가 요구), `tip` 문자열, `likes` 0 이상 정수.

이 파일은 읽기만 하고 데이터를 고치지 않습니다. 종료 코드 0 = 문제 없음, 1 = 문제 있음.
"""
from __future__ import annotations

import argparse
import copy
import datetime as _dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"

# 109-A 운영팩 10열 — 순서가 시트 헤더 순서입니다.
SHEET_COLUMNS: tuple[str, ...] = (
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
# 10열 밖 — 정적 JSON 에만 있는 확장 3열(총 13필드).
EXTRA_COLUMNS: tuple[str, ...] = ("category", "tip", "likes")
ALL_COLUMNS: tuple[str, ...] = SHEET_COLUMNS + EXTRA_COLUMNS

STATUS_VALUES: tuple[str, ...] = ("published", "draft")
REQUIRED_COLUMNS: tuple[str, ...] = (
    "status",
    "slug",
    "title",
    "next_action",
    "location_or_requirement",
    "steps",
    "game_version",
    "verified_at",
)
OPTIONAL_COLUMNS: tuple[str, ...] = ("aliases", "source_url")
LIST_COLUMNS: dict[str, str] = {"aliases": "|", "steps": "\n"}

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# --------------------------------------------------------------------------- 셀 직렬화
def _escape_part(text: str, sep: str) -> str:
    out = text.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r")
    if sep != "\n":
        out = out.replace(sep, "\\" + sep)
    return out


def _split_escaped(cell: str, sep: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(cell):
        ch = cell[i]
        if ch == "\\" and i + 1 < len(cell):
            nxt = cell[i + 1]
            if nxt == "n":
                buf.append("\n")
            elif nxt == "r":
                buf.append("\r")
            elif nxt == "\\":
                buf.append("\\")
            elif nxt == sep:
                buf.append(sep)
            else:
                buf.append(nxt)
            i += 2
            continue
        if ch == sep:
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return parts


def encode_list(values: list[str], sep: str) -> str:
    """문자열 목록 → 시트 셀 1개(이스케이프 포함)."""
    if not values:
        return ""
    return sep.join(_escape_part(str(v), sep) for v in values)


def decode_list(cell: str, sep: str) -> list[str]:
    """시트 셀 1개 → 문자열 목록. 빈 셀은 빈 목록."""
    if cell == "":
        return []
    return _split_escaped(cell, sep)


# --------------------------------------------------------------------------- 10열 ↔ JSON 행
def to_sheet_row(row: dict) -> dict:
    """JSON 행(13필드) → 시트 행(10열 + 확장 3열 + 그 밖의 필드 그대로).

    `aliases`·`steps` 는 목록을 셀 문자열로 직렬화합니다. 누락된 필수 열은 빈 셀("")로,
    JSON 에 없던 확장 열은 시트 행에도 넣지 않습니다(왕복 시 없는 열은 없는 그대로).
    """
    out: dict = {}
    for col in SHEET_COLUMNS:
        value = row.get(col)
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                out[col] = encode_list(value, LIST_COLUMNS[col])
            else:
                out[col] = "" if value is None else str(value)
        else:
            out[col] = "" if value is None else str(value)
    for col in EXTRA_COLUMNS:
        if col in row:
            value = row[col]
            out[col] = "" if value is None else str(value)
    for key, value in row.items():
        if key not in ALL_COLUMNS:
            out[key] = copy.deepcopy(value)
    return out


def from_sheet_row(cells: dict) -> dict:
    """시트 행 → JSON 행. 10열은 항상 결과에 있고(빈 옵션 셀 `aliases`·`source_url` 은 생략),
    확장 열은 셀이 비어 있지 않을 때만 값으로 되돌립니다."""
    row: dict = {}
    for col in SHEET_COLUMNS:
        value = cells.get(col)
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                row[col] = list(value)
            elif value is None:
                row[col] = []
            else:
                row[col] = decode_list(str(value), LIST_COLUMNS[col])
        elif col in OPTIONAL_COLUMNS and (value is None or str(value) == ""):
            continue
        else:
            row[col] = "" if value is None else str(value)
    if "category" in cells and str(cells.get("category") or "") != "":
        row["category"] = str(cells["category"])
    if "tip" in cells and str(cells.get("tip") or "") != "":
        row["tip"] = str(cells["tip"])
    if "likes" in cells and str(cells.get("likes") if cells.get("likes") is not None else "") != "":
        raw_likes = cells["likes"]
        if isinstance(raw_likes, bool):
            row["likes"] = raw_likes
        elif isinstance(raw_likes, int):
            row["likes"] = raw_likes
        elif re.fullmatch(r"-?\d+", str(raw_likes).strip()):
            row["likes"] = int(str(raw_likes).strip())
        else:
            row["likes"] = str(raw_likes)
    for key, value in cells.items():
        if key not in ALL_COLUMNS:
            row[key] = copy.deepcopy(value)
    return row


def to_sheet_rows(rows: list[dict]) -> list[dict]:
    return [to_sheet_row(r) for r in rows]


def from_sheet_rows(sheet_rows: list[dict]) -> list[dict]:
    return [from_sheet_row(r) for r in sheet_rows]


# --------------------------------------------------------------------------- 검증
def _is_blank(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _is_valid_iso_date(value) -> bool:
    if not isinstance(value, str) or not DATE_RE.match(value):
        return False
    try:
        _dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_valid_url(value) -> bool:
    if not isinstance(value, str) or not value or any(ch.isspace() for ch in value):
        return False
    parsed = urlparse(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def validate_row(row, index: int) -> list[str]:
    """행 1개(JSON 행 또는 시트 행 모두 같은 규칙)의 문제 목록."""
    where = f"rows[{index}]"
    if not isinstance(row, dict):
        return [f"{where}: 행이 객체가 아닙니다"]
    problems: list[str] = []
    slug = row.get("slug")
    if isinstance(slug, str) and slug.strip():
        where = f"{where} ({slug})"

    for col in REQUIRED_COLUMNS:
        if col not in row:
            problems.append(f"{where}: 필수 열 '{col}' 누락")
        elif col in LIST_COLUMNS:
            value = row.get(col)
            if not isinstance(value, list):
                problems.append(f"{where}: '{col}' 는 문자열 배열이어야 합니다")
            elif not value:
                problems.append(f"{where}: '{col}' 가 빈 목록입니다")
            elif any(_is_blank(item) for item in value):
                problems.append(f"{where}: '{col}' 에 빈 문자열 항목이 있습니다")
            elif any(not isinstance(item, str) for item in value):
                problems.append(f"{where}: '{col}' 항목은 모두 문자열이어야 합니다")
        elif _is_blank(row.get(col)):
            problems.append(f"{where}: 필수 열 '{col}' 가 빈 값입니다")

    status = row.get("status")
    if not _is_blank(status) and status not in STATUS_VALUES:
        problems.append(f"{where}: status {status!r} 는 {STATUS_VALUES} 중 하나여야 합니다")

    if not _is_blank(slug):
        if not isinstance(slug, str) or not SLUG_RE.match(slug):
            problems.append(f"{where}: slug {slug!r} 는 소문자·숫자·하이픈만 씁니다(^[a-z0-9]+(-[a-z0-9]+)*$)")

    for col in ("title", "next_action", "location_or_requirement", "game_version"):
        value = row.get(col)
        if col in row and not _is_blank(value) and not isinstance(value, str):
            problems.append(f"{where}: '{col}' 는 문자열이어야 합니다")

    steps = row.get("steps")
    if isinstance(steps, list) and not steps:
        problems.append(f"{where}: 'steps' 는 1개 이상이어야 합니다")

    if "aliases" in row and row.get("aliases") is not None:
        aliases = row.get("aliases")
        if isinstance(aliases, list):
            seen: set[str] = set()
            for item in aliases:
                if not isinstance(item, str) or not item.strip():
                    problems.append(f"{where}: 'aliases' 에 빈 값이 있습니다")
                    continue
                key = item.strip().lower()
                if key in seen:
                    problems.append(f"{where}: 'aliases' 중복 {item!r}")
                seen.add(key)
        else:
            problems.append(f"{where}: 'aliases' 는 문자열 배열이어야 합니다")

    verified_at = row.get("verified_at")
    if not _is_blank(verified_at) and not _is_valid_iso_date(verified_at):
        problems.append(f"{where}: verified_at {verified_at!r} 는 YYYY-MM-DD 실제 날짜여야 합니다")

    if "source_url" in row and row.get("source_url") is not None:
        source_url = row.get("source_url")
        if not isinstance(source_url, str):
            problems.append(f"{where}: 'source_url' 는 문자열이어야 합니다")
        elif source_url.strip() == "":
            problems.append(f"{where}: 'source_url' 가 빈 문자열입니다")
        elif not _is_valid_url(source_url):
            problems.append(f"{where}: source_url {source_url!r} 는 http(s) URL 이어야 합니다")

    if not _is_blank(row.get("category")) and not isinstance(row.get("category"), str):
        problems.append(f"{where}: 'category' 는 문자열이어야 합니다")
    if "tip" in row and row.get("tip") is not None and not isinstance(row.get("tip"), str):
        problems.append(f"{where}: 'tip' 는 문자열이어야 합니다")
    if "likes" in row and row.get("likes") is not None:
        likes = row.get("likes")
        if isinstance(likes, bool) or not isinstance(likes, int):
            problems.append(f"{where}: 'likes' 는 정수여야 합니다 (현재 {likes!r})")
        elif likes < 0:
            problems.append(f"{where}: 'likes' 는 0 이상이어야 합니다 (현재 {likes})")
    return problems


def validate_rows(rows, *, require_category: bool = True) -> list[str]:
    """행 전체 검증 — 행별 규칙 + `slug` 중복 차단(초안 포함 시트 전체)."""
    if not isinstance(rows, list):
        return ["rows 가 배열이 아닙니다"]
    problems: list[str] = []
    seen_slugs: dict[str, int] = {}
    for index, row in enumerate(rows):
        if isinstance(row, dict) and isinstance(row.get("slug"), str) and row["slug"].strip():
            slug = row["slug"]
            if slug in seen_slugs:
                problems.append(
                    f"rows[{index}] ({slug}): slug 중복 — rows[{seen_slugs[slug]}] 와 같습니다")
            else:
                seen_slugs[slug] = index
        problems.extend(validate_row(row, index))
    if require_category:
        for index, row in enumerate(rows):
            if isinstance(row, dict) and _is_blank(row.get("category")):
                slug = row.get("slug")
                where = f"rows[{index}] ({slug})" if isinstance(slug, str) and slug.strip() else f"rows[{index}]"
                problems.append(f"{where}: 로더가 요구하는 'category' 확장 열이 비어 있습니다")
    return problems


def validate_sheet(sheet: dict, *, require_category: bool = True) -> list[str]:
    """시트 전체(최상위 메타 + rows) 검증."""
    problems: list[str] = []
    if not isinstance(sheet, dict):
        return ["시트가 객체가 아닙니다"]
    if "verified_at" in sheet and not _is_blank(sheet.get("verified_at")):
        if not _is_valid_iso_date(sheet.get("verified_at")):
            problems.append(f"최상위 verified_at {sheet.get('verified_at')!r} 는 YYYY-MM-DD 실제 날짜여야 합니다")
    if "status" in sheet and not _is_blank(sheet.get("status")):
        if sheet.get("status") not in STATUS_VALUES:
            problems.append(f"최상위 status {sheet.get('status')!r} 는 {STATUS_VALUES} 중 하나여야 합니다")
    if "note" in sheet and sheet.get("note") is not None and not isinstance(sheet.get("note"), str):
        problems.append("최상위 note 는 문자열이어야 합니다")
    rows = sheet.get("rows")
    if not isinstance(rows, list) or not rows:
        problems.append("rows 가 없거나 비어 있습니다")
        return problems
    problems.extend(validate_rows(rows, require_category=require_category))
    return problems


# --------------------------------------------------------------------------- 필터 · 요약
def published_rows(rows: list[dict]) -> list[dict]:
    """외부 노출용 — `status == "published"` 행만. `draft` 는 돌려주지 않습니다."""
    return [row for row in rows if isinstance(row, dict) and row.get("status") == "published"]


def draft_rows(rows: list[dict]) -> list[dict]:
    return [row for row in rows if isinstance(row, dict) and row.get("status") == "draft"]


def summarize(sheet: dict, *, require_category: bool = True) -> dict:
    """행 수 · 상태 분포 · 10열·13필드 충족 수 · 문제 목록 요약."""
    rows = sheet.get("rows") if isinstance(sheet, dict) else None
    rows = rows if isinstance(rows, list) else []
    ten_full = sum(1 for r in rows if isinstance(r, dict) and all(col in r for col in SHEET_COLUMNS))
    thirteen_full = sum(1 for r in rows if isinstance(r, dict) and all(col in r for col in ALL_COLUMNS))
    problems = (
        validate_sheet(sheet, require_category=require_category)
        if isinstance(sheet, dict) else ["시트가 객체가 아닙니다"]
    )
    roundtrip_ok = all(
        from_sheet_row(to_sheet_row(r)) == r for r in rows if isinstance(r, dict)
    )
    return {
        "rows": len(rows),
        "published": len(published_rows(rows)),
        "draft": len(draft_rows(rows)),
        "sheet_columns": list(SHEET_COLUMNS),
        "extra_columns": list(EXTRA_COLUMNS),
        "rows_with_all_10_columns": ten_full,
        "rows_with_all_13_fields": thirteen_full,
        "roundtrip_lossless": roundtrip_ok,
        "problems": problems,
        "ok": not problems and roundtrip_ok,
    }


def load_sheet(path: str | Path = DEFAULT_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="실버 팰리스 missions 10열 시트 스키마 검증")
    parser.add_argument("path", nargs="?", default=str(DEFAULT_PATH), help="missions.json 경로")
    parser.add_argument("--path", dest="path_opt", help="missions.json 경로(명시형)")
    parser.add_argument("--json", action="store_true", help="요약을 JSON 으로 출력")
    parser.add_argument("--no-category", action="store_true", help="category 확장 열 요구를 끕니다")
    args = parser.parse_args(argv)
    path = args.path_opt or args.path
    try:
        sheet = load_sheet(path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[missions-sheet] 시트를 읽지 못했습니다: {exc}", file=sys.stderr)
        return 1

    rows = (sheet.get("rows") if isinstance(sheet, dict) else None) or []
    result = summarize(sheet, require_category=not args.no_category)
    problems = result["problems"]
    roundtrip_ok = result["roundtrip_lossless"]
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"[missions-sheet] {path} — 행 {len(rows)} · published {len(published_rows(rows))}"
            f" · draft {len(draft_rows(rows))} · 10열 충족 {result['rows_with_all_10_columns']}/{len(rows)}"
            f" · 13필드 충족 {result['rows_with_all_13_fields']}/{len(rows)}"
            f" · 왕복 변환 {'OK' if roundtrip_ok else '실패'}"
        )
        if problems:
            for problem in problems:
                print(f"  · {problem}", file=sys.stderr)
            print(f"[missions-sheet] 오류 {len(problems)}건", file=sys.stderr)
        else:
            print("[missions-sheet] 정합성 OK")
    return 0 if not problems and roundtrip_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
