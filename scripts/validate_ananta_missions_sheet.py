#!/usr/bin/env python3
"""무한대(ANANTA) `ananta_missions` 시트 — 10열 표준 + ANANTA 확장 열 검증 초안 (120-A).

    python3 scripts/validate_ananta_missions_sheet.py                      # data/schemas/ananta-missions.sample.json
    python3 scripts/validate_ananta_missions_sheet.py --json              # 요약 JSON
    python3 scripts/validate_ananta_missions_sheet.py --path FILE         # 실제 시트 JSON 검사
    python3 scripts/validate_ananta_missions_sheet.py --path NEW --previous OLD
                                                                          # slug 불변(제목 변경 시 URL 불변) 비교

무엇을 하나
  · 스키마 단일 출처는 `data/schemas/ananta-missions.schema.json` 이다(열·목록 구분자·필수 열).
  · 실버 팰리스 10열 표준(`scripts/validate_missions_sheet.py` — 109-A 운영팩)을 **공통 기반**으로
    재사용하고, ANANTA 전용 확장 열을 더해 검사한다.
      - `region`   : 필수. `data/games/ananta/locations.json#cities[].id` 중 하나
      - `district` : 옵션. 있으면 그 `region` 도시의 `districts[].id` 중 하나
      - `chapter`  : 옵션. 있으면 비어 있지 않은 문자열
      - `open_world_elements` : 옵션. 문자열 배열(중복 금지) — 허용 어휘는
            locations.json marker_types + layers(`layer:` 접두) + exploration·puzzle
      - `official_source_url` : 옵션. 있으면 http(s) URL 이고 호스트가 공식 출처
            (game_meta.json#official_links 의 official_site·steam·press_release + *.anantagame.com).
            **status == 'published' 행은 필수.**
  · 공통 규칙(115-A `validate_missions_sheet.py` 그대로):
      - status 는 published | draft 만. 외부 노출은 published_rows() 만.
      - slug 필수 · `^[a-z0-9]+(-[a-z0-9]+)*$` · 시트 전체(초안 포함) 중복 금지.
      - 필수 열 누락·빈 문자열 금지, steps 1개 이상, verified_at 실달력 날짜, source_url http(s).
      - `category` 확장 열 필수(로더 규칙), `tip` 문자열, `likes` 0 이상 정수.
  · `to_sheet_row()` / `from_sheet_row()` — 18필드 ↔ 18열 시트 행 왕복 변환(손실 없음).
      `aliases`·`open_world_elements` 는 `|`, `steps` 는 줄바꿈 구분 + 이스케이프(115-A 와 동일).
  · `slug_stability_problems(previous_rows, current_rows)` — 이전 시트와 비교해
      "제목만 바꾼 행은 같은 slug 유지(URL 불변)" 를 확인한다. 같은 제목인데 slug 가 바뀌면 오류.
  · `mission_url(slug, lang)` — `/ananta/missions/{slug}` (ko 기본), `/en/...`, `/zh-hant/...`.
    URL 은 slug 로만 결정된다.

이 파일은 읽기만 하고 데이터를 고치지 않는다. 종료 코드 0 = 문제 없음, 1 = 문제 있음.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validate_missions_sheet as vms  # noqa: E402

SCHEMA_PATH = ROOT / "data" / "schemas" / "ananta-missions.schema.json"
SAMPLE_PATH = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
LOCATIONS_PATH = ROOT / "data" / "games" / "ananta" / "locations.json"
GAME_META_PATH = ROOT / "data" / "games" / "ananta" / "game_meta.json"

GENERIC_OW_ELEMENTS: tuple[str, ...] = ("exploration", "puzzle")
OFFICIAL_LINK_TYPES: tuple[str, ...] = ("official_site", "steam", "press_release")
OFFICIAL_HOST_SUFFIXES: tuple[str, ...] = ("anantagame.com",)

LANG_PREFIXES: dict[str, str] = {"ko": "", "en": "/en", "zh-Hant": "/zh-hant"}
MISSION_ROUTE_PREFIX = "/ananta/missions/"


def load_schema(path: str | Path = SCHEMA_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


SCHEMA = load_schema()
BASE_COLUMNS: tuple[str, ...] = tuple(SCHEMA["x-nexa-columns"]["base_10"])
EXTRA_COLUMNS: tuple[str, ...] = tuple(SCHEMA["x-nexa-columns"]["ananta_extension"])
ALL_COLUMNS: tuple[str, ...] = BASE_COLUMNS + EXTRA_COLUMNS
LIST_COLUMNS: dict[str, str] = {
    col: str(spec["separator"]) for col, spec in SCHEMA["x-nexa-list-columns"].items()
}
REQUIRED_COLUMNS: tuple[str, ...] = tuple(SCHEMA["x-nexa-required-columns"])
STATUS_VALUES: tuple[str, ...] = tuple(SCHEMA["properties"]["status"]["enum"])


# --------------------------------------------------------------------------- 외부 출처 (위치·공식 링크)
def load_locations(path: str | Path = LOCATIONS_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_game_meta(path: str | Path = GAME_META_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def region_districts(locations: dict | None = None) -> dict[str, list[str]]:
    """도시 id → 구역 id 목록 (`locations.json#cities`)."""
    loc = locations if locations is not None else load_locations()
    out: dict[str, list[str]] = {}
    for city in loc.get("cities") or []:
        cid = city.get("id")
        if isinstance(cid, str) and cid:
            out[cid] = [d["id"] for d in (city.get("districts") or []) if isinstance(d.get("id"), str)]
    return out


def open_world_elements_vocab(locations: dict | None = None) -> tuple[str, ...]:
    """오픈월드 요소 허용 어휘 — 일반 태그 + marker_types + layer:<layers id>."""
    loc = locations if locations is not None else load_locations()
    types = [m["id"] for m in (loc.get("marker_types") or []) if isinstance(m.get("id"), str)]
    layers = ["layer:" + l["id"] for l in (loc.get("layers") or []) if isinstance(l.get("id"), str)]
    return tuple(dict.fromkeys(list(GENERIC_OW_ELEMENTS) + types + layers))


def official_hosts(game_meta: dict | None = None) -> tuple[str, ...]:
    """공식 출처 호스트 — game_meta.json#official_links(official_site·steam·press_release)."""
    meta = game_meta if game_meta is not None else load_game_meta()
    hosts: list[str] = []
    for link in meta.get("official_links") or []:
        if link.get("type") in OFFICIAL_LINK_TYPES and link.get("url"):
            host = urlparse(str(link["url"])).netloc.lower()
            if host:
                hosts.append(host)
    return tuple(dict.fromkeys(hosts))


def is_allowed_official_host(host: str, allowed: tuple[str, ...] | None = None) -> bool:
    host = host.lower()
    allowed_hosts = allowed if allowed is not None else official_hosts()
    if host in allowed_hosts:
        return True
    return any(host == suffix or host.endswith("." + suffix) for suffix in OFFICIAL_HOST_SUFFIXES)


# --------------------------------------------------------------------------- 18필드 ↔ 18열 시트 행
def to_sheet_row(row: dict) -> dict:
    """JSON 행 → 시트 행. 공통 10열은 항상, 확장 열은 행에 있을 때만(115-A 와 같은 규칙)."""
    out: dict = {}
    for col in BASE_COLUMNS:
        value = row.get(col)
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                out[col] = vms.encode_list([str(v) for v in value], LIST_COLUMNS[col])
            else:
                out[col] = "" if value is None else str(value)
        else:
            out[col] = "" if value is None else str(value)
    for col in EXTRA_COLUMNS:
        if col not in row:
            continue
        value = row[col]
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                out[col] = vms.encode_list([str(v) for v in value], LIST_COLUMNS[col])
            else:
                out[col] = "" if value is None else str(value)
        else:
            out[col] = "" if value is None else str(value)
    for key, value in row.items():
        if key not in ALL_COLUMNS:
            out[key] = copy.deepcopy(value)
    return out


def from_sheet_row(cells: dict) -> dict:
    """시트 행 → JSON 행. 공통 10열은 항상(옵션 빈 셀 source_url 은 생략),
    확장 열은 셀이 비어 있지 않을 때만. 목록 열(aliases·open_world_elements)은 빈 셀이면 []."""
    row: dict = {}
    for col in BASE_COLUMNS:
        value = cells.get(col)
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                row[col] = list(value)
            elif value is None:
                row[col] = []
            else:
                row[col] = vms.decode_list(str(value), LIST_COLUMNS[col])
        elif col == "source_url" and (value is None or str(value) == ""):
            continue
        else:
            row[col] = "" if value is None else str(value)
    for col in EXTRA_COLUMNS:
        if col not in cells:
            continue
        value = cells.get(col)
        if col in LIST_COLUMNS:
            if isinstance(value, list):
                row[col] = list(value)
            elif value is None or str(value) == "":
                row[col] = []
            else:
                row[col] = vms.decode_list(str(value), LIST_COLUMNS[col])
        elif col == "likes":
            if value is None or str(value) == "":
                continue
            if isinstance(value, bool) or isinstance(value, int):
                row[col] = value
            elif re.fullmatch(r"-?\d+", str(value).strip()):
                row[col] = int(str(value).strip())
            else:
                row[col] = str(value)
        else:
            if value is None or str(value) == "":
                continue
            row[col] = str(value)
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
    return vms._is_blank(value)


def _where(row, index: int) -> str:
    slug = row.get("slug") if isinstance(row, dict) else None
    if isinstance(slug, str) and slug.strip():
        return f"rows[{index}] ({slug})"
    return f"rows[{index}]"


def ananta_row_problems(row, index: int, *, locations: dict | None = None,
                        game_meta: dict | None = None) -> list[str]:
    """ANANTA 전용 확장 열 검사(공통 10열·확장 3열은 validate_missions_sheet 가 검사)."""
    if not isinstance(row, dict):
        return []
    where = _where(row, index)
    problems: list[str] = []
    rmap = region_districts(locations)
    vocab = open_world_elements_vocab(locations)
    hosts = official_hosts(game_meta)

    region = row.get("region")
    if _is_blank(region) or not isinstance(region, str):
        problems.append(f"{where}: 필수 열 'region' 이 비어 있거나 문자열이 아닙니다")
    elif region not in rmap:
        problems.append(
            f"{where}: region {region!r} 은 locations.json 도시 id {sorted(rmap)} 중 하나여야 합니다")

    if "district" in row and row.get("district") is not None:
        district = row.get("district")
        if not isinstance(district, str):
            problems.append(f"{where}: 'district' 는 문자열이어야 합니다")
        elif district.strip() == "":
            problems.append(f"{where}: 'district' 가 빈 문자열입니다")
        elif isinstance(region, str) and region in rmap:
            if district not in rmap[region]:
                problems.append(
                    f"{where}: district {district!r} 는 region {region!r} 의 구역 id {rmap[region]} 중 하나여야 합니다")
        else:
            known = sorted({d for ds in rmap.values() for d in ds})
            if district not in known:
                problems.append(f"{where}: district {district!r} 는 locations.json 구역 id {known} 중 하나여야 합니다")

    if "chapter" in row and row.get("chapter") is not None:
        chapter = row.get("chapter")
        if not isinstance(chapter, str):
            problems.append(f"{where}: 'chapter' 는 문자열이어야 합니다")
        elif chapter.strip() == "":
            problems.append(f"{where}: 'chapter' 가 빈 문자열입니다")

    if "open_world_elements" in row and row.get("open_world_elements") is not None:
        owe = row.get("open_world_elements")
        if not isinstance(owe, list):
            problems.append(f"{where}: 'open_world_elements' 는 문자열 배열이어야 합니다")
        else:
            seen: set[str] = set()
            for item in owe:
                if not isinstance(item, str) or not item.strip():
                    problems.append(f"{where}: 'open_world_elements' 에 빈 값이 있습니다")
                    continue
                if item not in vocab:
                    problems.append(
                        f"{where}: open_world_elements {item!r} 은 허용 목록 {list(vocab)} 에 없습니다")
                if item in seen:
                    problems.append(f"{where}: 'open_world_elements' 중복 {item!r}")
                seen.add(item)

    official = row.get("official_source_url")
    if official is not None:
        if not isinstance(official, str):
            problems.append(f"{where}: 'official_source_url' 는 문자열이어야 합니다")
        elif official.strip() == "":
            problems.append(f"{where}: 'official_source_url' 가 빈 문자열입니다")
        elif not vms._is_valid_url(official):
            problems.append(f"{where}: official_source_url {official!r} 는 http(s) URL 이어야 합니다")
        else:
            host = urlparse(official).netloc.lower()
            if not is_allowed_official_host(host, hosts):
                problems.append(
                    f"{where}: official_source_url 호스트 {host!r} 는 공식 출처가 아닙니다"
                    f"(허용 {list(hosts)} · *.anantagame.com)")
    if row.get("status") == "published" and _is_blank(official):
        problems.append(f"{where}: status 'published' 행은 'official_source_url'(공식 출처 URL)이 필수입니다")

    return problems


def validate_ananta_rows(rows, *, locations: dict | None = None,
                         game_meta: dict | None = None) -> list[str]:
    """행 전체 검증 — 공통 규칙(115-A) + ANANTA 확장 열."""
    if not isinstance(rows, list):
        return ["rows 가 배열이 아닙니다"]
    problems = list(vms.validate_rows(rows, require_category=True))
    for index, row in enumerate(rows):
        if isinstance(row, dict):
            problems.extend(ananta_row_problems(row, index, locations=locations, game_meta=game_meta))
    return problems


def validate_ananta_sheet(sheet, *, locations: dict | None = None,
                          game_meta: dict | None = None) -> list[str]:
    """시트 전체(최상위 메타 + rows) 검증."""
    problems = list(vms.validate_sheet(sheet, require_category=True))
    rows = sheet.get("rows") if isinstance(sheet, dict) else None
    if isinstance(rows, list):
        for index, row in enumerate(rows):
            if isinstance(row, dict):
                problems.extend(ananta_row_problems(row, index, locations=locations, game_meta=game_meta))
    return problems


# --------------------------------------------------------------------------- 노출 필터 · slug 불변 · 라우트
def published_rows(rows: list[dict]) -> list[dict]:
    """외부 노출용 — `status == 'published'` 행만(초안 제외)."""
    return vms.published_rows(rows)


def draft_rows(rows: list[dict]) -> list[dict]:
    return vms.draft_rows(rows)


def _norm_title(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def slug_stability_problems(previous_rows, current_rows, *, removed_slugs=()) -> list[str]:
    """이전 시트 → 현재 시트 비교 — 제목이 바뀌어도 slug 는 불변(URL 불변).

    · 같은 slug 로 제목만 바뀐 행: 허용(문제 없음) — URL 은 slug 로만 결정되므로 그대로다.
    · 이전 slug 가 사라졌는데 같은 제목의 새 slug 가 생김: '제목은 그대로인데 slug 가 바뀜' → 오류.
    · 이전 slug 가 사라졌고 같은 제목의 새 행도 없음: 삭제/개명 → 오류(의도한 삭제는 removed_slugs 로 명시).
    """
    if not isinstance(previous_rows, list) or not isinstance(current_rows, list):
        return ["이전/현재 rows 가 배열이 아닙니다"]
    removed = {s for s in removed_slugs if isinstance(s, str)}
    prev_by_slug = {r["slug"]: r for r in previous_rows
                    if isinstance(r, dict) and isinstance(r.get("slug"), str) and r["slug"].strip()}
    cur_by_slug = {r["slug"]: r for r in current_rows
                   if isinstance(r, dict) and isinstance(r.get("slug"), str) and r["slug"].strip()}
    problems: list[str] = []
    new_slugs = [s for s in cur_by_slug if s not in prev_by_slug]
    for slug, prev in prev_by_slug.items():
        if slug in cur_by_slug or slug in removed:
            continue
        prev_title = _norm_title(prev.get("title"))
        successors = [s for s in new_slugs
                      if prev_title and _norm_title(cur_by_slug[s].get("title")) == prev_title]
        if successors:
            problems.append(
                f"slug 불변 위반: 제목 {prev.get('title')!r} 은 그대로인데 slug 가 "
                f"{slug!r} → {successors[0]!r} 로 바뀌었습니다 (URL 변경)")
        else:
            problems.append(f"이전 slug {slug!r} 가 현재 시트에 없습니다 (의도한 삭제라면 removed_slugs 로 명시)")
    return problems


def mission_url(slug: str, lang: str = "ko") -> str:
    """ANANTA 임무 라우트 URL — slug 로만 결정된다. ko 는 접두 없음."""
    if lang not in LANG_PREFIXES:
        raise ValueError(f"지원하지 않는 언어: {lang!r} (가능: {sorted(LANG_PREFIXES)})")
    if not isinstance(slug, str) or not vms.SLUG_RE.match(slug):
        raise ValueError(f"slug 형식 오류: {slug!r}")
    return f"{LANG_PREFIXES[lang]}{MISSION_ROUTE_PREFIX}{slug}"


# --------------------------------------------------------------------------- 요약 · CLI
def summarize(sheet, *, locations: dict | None = None, game_meta: dict | None = None) -> dict:
    rows = sheet.get("rows") if isinstance(sheet, dict) else None
    rows = rows if isinstance(rows, list) else []
    problems = (validate_ananta_sheet(sheet, locations=locations, game_meta=game_meta)
                if isinstance(sheet, dict) else ["시트가 객체가 아닙니다"])
    base_full = sum(1 for r in rows if isinstance(r, dict) and all(c in r for c in BASE_COLUMNS))
    all_full = sum(1 for r in rows if isinstance(r, dict) and all(c in r for c in ALL_COLUMNS))
    roundtrip_ok = all(from_sheet_row(to_sheet_row(r)) == r for r in rows if isinstance(r, dict))
    return {
        "rows": len(rows),
        "published": len(published_rows(rows)),
        "draft": len(draft_rows(rows)),
        "sheet_columns": list(ALL_COLUMNS),
        "base_10_columns": list(BASE_COLUMNS),
        "ananta_extension_columns": list(EXTRA_COLUMNS),
        "rows_with_all_base_10": base_full,
        "rows_with_all_18_fields": all_full,
        "roundtrip_lossless": roundtrip_ok,
        "problems": problems,
        "ok": not problems and roundtrip_ok,
    }


def load_sheet(path: str | Path = SAMPLE_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ANANTA ananta_missions 시트 스키마 검증 (120-A 초안)")
    parser.add_argument("path", nargs="?", default=str(SAMPLE_PATH),
                        help="시트 JSON 경로(기본: data/schemas/ananta-missions.sample.json)")
    parser.add_argument("--path", dest="path_opt", help="시트 JSON 경로(명시형)")
    parser.add_argument("--json", action="store_true", help="요약을 JSON 으로 출력")
    parser.add_argument("--previous", help="이전 시트 JSON — slug 불변(제목 변경 시 URL 불변) 비교")
    parser.add_argument("--removed-slug", action="append", default=[],
                        help="의도적으로 삭제한 slug(반복 지정)")
    args = parser.parse_args(argv)
    path = args.path_opt or args.path
    try:
        sheet = load_sheet(path)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[ananta-missions] 시트를 읽지 못했습니다: {exc}", file=sys.stderr)
        return 1

    result = summarize(sheet)
    problems = list(result["problems"])
    roundtrip_ok = bool(result["roundtrip_lossless"])
    if args.previous:
        try:
            previous = load_sheet(args.previous)
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[ananta-missions] 이전 시트를 읽지 못했습니다: {exc}", file=sys.stderr)
            return 1
        stability = slug_stability_problems(
            previous.get("rows") if isinstance(previous, dict) else None,
            sheet.get("rows") if isinstance(sheet, dict) else None,
            removed_slugs=args.removed_slug,
        )
        result["slug_stability"] = stability
        problems.extend(stability)
        result["ok"] = not problems and roundtrip_ok

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(
            f"[ananta-missions] {path} — 행 {result['rows']} · published {result['published']}"
            f" · draft {result['draft']} · 10열 충족 {result['rows_with_all_base_10']}/{result['rows']}"
            f" · 18필드 충족 {result['rows_with_all_18_fields']}/{result['rows']}"
            f" · 왕복 변환 {'OK' if roundtrip_ok else '실패'}"
        )
        if problems:
            for problem in problems:
                print(f"  · {problem}", file=sys.stderr)
            print(f"[ananta-missions] 오류 {len(problems)}건", file=sys.stderr)
        else:
            print("[ananta-missions] 정합성 OK")
    return 0 if not problems and roundtrip_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
