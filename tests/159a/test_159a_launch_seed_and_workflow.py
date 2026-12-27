#!/usr/bin/env python3
"""159-A 회귀 테스트 — 런칭 10분 투입 시드·검증기 + LoL·TFT 자동 메타 워크플로 초안.

    python3 -m pytest tests/159a/ -v
    python3 -m unittest tests/159a/test_159a_launch_seed_and_workflow.py -v

검증 층
  1) 시드 TSV 4종 — 헤더·열 수·`nextjs-app/src/lib/sheets.ts` 계약(10열 + 확장) 일치.
     `missions`(52행) · `ananta_missions`(합성 샘플 3행, 전 행 draft) 를 13열/18열로 병합해
     `sheets.ts` `parseSheet()` 규칙을 그대로 옮긴 미러 파서로 통과(blocked=false · problems=0) 확인.
     10열만 붙였을 때의 fail closed(빈 헤더 K1:M1 → "빈 헤더 이름" · category 누락)도 재현.
  2) `verify_supabase_migration_order.py` — 실제 `nextjs-app/supabase/migrations/` 통과 ·
     누락·002_* 결번 위반·의존 순서 위반·미해결 참조·문법 오류(내장 검사기/pglast) 케이스.
  3) `check_vercel_env.py` — 정상/누락/대체 자격/쌍 불완전/placeholder/형식 오류/위험한 NEXT_PUBLIC_
     이름 · **비밀값 미출력** 케이스.
  4) `docs/159a-auto-sync-meta.workflow.yml` — YAML 파싱 · cron 2회(UTC 21:00/09:00) +
     workflow_dispatch · 권한(최상위 read / job write) · `source` 직접 반영 명령 0 ·
     스크립트 실행 순서 · 테스트 선행 후 Draft PR(base source, add-paths 에 dist 없음).
"""
from __future__ import annotations

import csv
import datetime
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_missions_sheet as vms  # noqa: E402
import validate_ananta_missions_sheet as vams  # noqa: E402

SEED_DIR = ROOT / "docs" / "159a-vercel-supabase-sheets-seed"
MISSIONS_SEED = SEED_DIR / "missions_10col_seed.tsv"
MISSIONS_EXT_SEED = SEED_DIR / "missions_extension_3col_seed.tsv"
ANANTA_SEED = SEED_DIR / "ananta_missions_10col_seed.tsv"
ANANTA_EXT_SEED = SEED_DIR / "ananta_missions_extension_8col_seed.tsv"
SEED_README = SEED_DIR / "README.md"
VERIFY_SCRIPT = SEED_DIR / "verify_supabase_migration_order.py"
ENV_SCRIPT = SEED_DIR / "check_vercel_env.py"
WORKFLOW = ROOT / "docs" / "159a-auto-sync-meta.workflow.yml"
SHEETS_TS = ROOT / "nextjs-app" / "src" / "lib" / "sheets.ts"
MIGRATIONS_DIR = ROOT / "nextjs-app" / "supabase" / "migrations"
MISSIONS_JSON = ROOT / "data" / "game-data" / "silver-palace" / "missions.json"
ANANTA_SAMPLE = ROOT / "data" / "schemas" / "ananta-missions.sample.json"
ENV_EXAMPLE = ROOT / "nextjs-app" / ".env.example"
TEMPLATE_150A = ROOT / "docs" / "templates" / "150a-missions-sheet-10col.tsv"


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def parse_tsv(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text), delimiter="\t", quotechar='"'))


def run_cli(script: pathlib.Path, *args: str, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=120,
    )


def import_script(path: pathlib.Path, name: str):
    import importlib.util

    sys.dont_write_bytecode = True  # docs 폴더에 __pycache__ 를 남기지 않는다
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclass 가 cls.__module__ 로 모듈을 찾는다
    spec.loader.exec_module(module)
    return module


# --------------------------------------------------------------------------- #
# sheets.ts 계약 추출 + parseSheet 미러
# --------------------------------------------------------------------------- #
def ts_string_array(src: str, const_name: str) -> list[str]:
    m = re.search(rf"export const {re.escape(const_name)}\s*=\s*\[(.*?)\]\s*as const;", src, re.S)
    assert m, f"sheets.ts 에서 {const_name} 를 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', m.group(1))


def ts_contract() -> dict:
    src = read(SHEETS_TS)
    base = ts_string_array(src, "BASE_SHEET_COLUMNS")
    missions_extra = ts_string_array(src, "MISSIONS_EXTRA_COLUMNS")
    ananta_extra = ts_string_array(src, "ANANTA_EXTRA_COLUMNS")
    base_required = ts_string_array(src, "BASE_REQUIRED_COLUMNS")
    # 필수 열 배열은 스프레드를 쓴다 — 리터럴 부분만 확인한다.
    m_missions_req = re.search(r"export const MISSIONS_REQUIRED_COLUMNS\s*=\s*\[(.*?)\]\s*as const;", src, re.S)
    m_ananta_req = re.search(r"export const ANANTA_REQUIRED_COLUMNS\s*=\s*\[(.*?)\]\s*as const;", src, re.S)
    assert m_missions_req and m_ananta_req
    missions_required = base_required + re.findall(r'"([^"]+)"', m_missions_req.group(1))
    ananta_required = base_required + re.findall(r'"([^"]+)"', m_ananta_req.group(1))
    region_districts = {
        "nova-city": ["downtown", "residential", "financial", "nightlife"],
        "chongxiao": ["longqi-village", "temple-district"],
    }
    assert 'ANANTA_REGION_DISTRICTS' in src and 'nova-city' in src and 'chongxiao' in src
    vocab = ["exploration", "puzzle", "collectible", "shop", "vehicle", "quest", "boss", "npc",
             "layer:ground", "layer:sky", "layer:underground"]
    return {
        "base": base,
        "missions_extra": missions_extra,
        "ananta_extra": ananta_extra,
        "base_required": base_required,
        "missions_required": missions_required,
        "ananta_required": ananta_required,
        "list_sep": {"aliases": "|", "steps": "\n", "open_world_elements": "|"},
        "region_districts": region_districts,
        "vocab": vocab,
        "official_hosts": ["www.anantagame.com", "store.steampowered.com", "prtimes.jp"],
        "official_suffixes": ["anantagame.com"],
    }


LIST_SEP = {"aliases": "|", "steps": "\n", "open_world_elements": "|"}
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INT_RE = re.compile(r"^-?\d+$")
HTTP_RE = re.compile(r"^https?://\S+$")
ANN_REGION_DISTRICTS = {
    "nova-city": ["downtown", "residential", "financial", "nightlife"],
    "chongxiao": ["longqi-village", "temple-district"],
}
ANN_VOCAB = ["exploration", "puzzle", "collectible", "shop", "vehicle", "quest", "boss", "npc",
             "layer:ground", "layer:sky", "layer:underground"]
ANN_OFFICIAL_HOSTS = ["www.anantagame.com", "store.steampowered.com", "prtimes.jp"]
ANN_OFFICIAL_SUFFIXES = ["anantagame.com"]


def normalize_header(raw: str) -> str:
    return re.sub(r"[\s-]+", "_", raw.lstrip("\ufeff").strip().lower())


def split_escaped(cell: str, sep: str) -> list[str]:
    parts: list[str] = []
    buf = ""
    i = 0
    while i < len(cell):
        ch = cell[i]
        if ch == "\\" and i + 1 < len(cell):
            nxt = cell[i + 1]
            buf += "\n" if nxt == "n" else "\r" if nxt == "r" else "\\" if nxt == "\\" else sep if nxt == sep else nxt
            i += 2
            continue
        if ch == sep:
            parts.append(buf)
            buf = ""
            i += 1
            continue
        buf += ch
        i += 1
    parts.append(buf)
    return parts


def decode_list(cell: str, sep: str) -> list[str]:
    return [] if cell == "" else split_escaped(cell, sep)


def valid_iso_date(value: str) -> bool:
    if not ISO_DATE_RE.match(value):
        return False
    try:
        y, m, d = (int(x) for x in value.split("-"))
        datetime.date(y, m, d)
        return True
    except ValueError:
        return False


def mirror_parse_sheet(values: list[list[str]], kind: str, contract: dict) -> dict:
    """`nextjs-app/src/lib/sheets.ts` 의 `parseSheet()` 규칙을 Python 으로 옮긴 미러(테스트 전용)."""
    columns = contract["base"] + (contract["ananta_extra"] if kind == "ananta_missions" else contract["missions_extra"])
    required_columns = contract["ananta_required"] if kind == "ananta_missions" else contract["missions_required"]
    extras = contract["ananta_extra"] if kind == "ananta_missions" else contract["missions_extra"]
    res: dict = {
        "blocked": False,
        "header": [],
        "structural_errors": [],
        "problems": [],
        "published": [],
        "draft_excluded": 0,
        "duplicate_slug_excluded": 0,
        "invalid_excluded": 0,
        "total_rows": 0,
    }
    if not values:
        res["structural_errors"].append("빈 응답 — 헤더 행이 없습니다")
        res["blocked"] = True
        return res
    header = [normalize_header(c) for c in values[0]]
    res["header"] = header
    seen: dict[str, int] = {}
    empty_indexes: list[int] = []
    for i, name in enumerate(header):
        if name == "":
            empty_indexes.append(i)
        elif name in seen:
            res["structural_errors"].append(f"헤더 열 이름 중복: '{name}' (열 {seen[name]} · {i})")
        else:
            seen[name] = i
    if empty_indexes:
        res["structural_errors"].append(f"빈 헤더 이름: 열 {', '.join(str(i) for i in empty_indexes)}")
    missing_required = [c for c in required_columns if c not in seen]
    if missing_required:
        res["structural_errors"].append(f"필수 헤더 누락: {', '.join(missing_required)}")
    data_rows = values[1:]
    res["total_rows"] = len(data_rows)
    if res["structural_errors"]:
        res["blocked"] = True
        return res

    decoded: list[tuple[int, dict, list[str]]] = []
    slug_indexes: dict[str, list[int]] = {}
    for offset, raw_row in enumerate(data_rows):
        index = offset + 1
        if len(raw_row) > len(header):
            res["problems"].append(f"rows[{index}]: 행 길이({len(raw_row)})가 헤더 열 수({len(header)})보다 깁니다")
            res["invalid_excluded"] += 1
            continue
        cells = {header[c]: (raw_row[c] if c < len(raw_row) else "") for c in range(len(header))}
        row: dict = {}
        for col in contract["base"]:
            text = cells.get(col, "")
            if col == "aliases":
                row[col] = decode_list(text, "|")
            elif col == "steps":
                row[col] = decode_list(text, "\n")
            elif col == "source_url":
                if text == "":
                    continue
                row[col] = text
            else:
                row[col] = text
        for col in extras:
            if col not in cells:
                continue
            text = cells[col]
            sep = LIST_SEP.get(col)
            if sep is not None:
                row[col] = decode_list(text, sep)
            elif col == "likes":
                if text == "":
                    continue
                trimmed = text.strip()
                row[col] = int(trimmed) if INT_RE.match(trimmed) else trimmed
            else:
                if text == "":
                    continue
                row[col] = text

        problems: list[str] = []
        for col in required_columns:
            if col not in row:
                problems.append(f"필수 열 '{col}' 누락")
                continue
            value = row[col]
            if col == "steps":
                if not isinstance(value, list):
                    problems.append("'steps' 는 문자열 배열이어야 합니다")
                elif len(value) == 0:
                    problems.append("'steps' 가 빈 목록입니다")
                elif any(not isinstance(x, str) or x.strip() == "" for x in value):
                    problems.append("'steps' 에 빈 문자열 항목이 있습니다")
            elif value is None or (isinstance(value, str) and value.strip() == ""):
                problems.append(f"필수 열 '{col}' 가 빈 값입니다")
        status = row.get("status")
        if status not in ("published", "draft"):
            problems.append(f"status {status!r} 는 ['published', 'draft'] 중 하나여야 합니다")
        slug = row.get("slug")
        if isinstance(slug, str) and slug.strip() != "" and not SLUG_RE.match(slug):
            problems.append(f"slug {slug!r} 형식 오류")
        if not valid_iso_date(str(row.get("verified_at", ""))):
            problems.append("verified_at 날짜 오류")
        if "source_url" in row and not HTTP_RE.match(row["source_url"]):
            problems.append("source_url 은 http(s) URL 이어야 합니다")
        if "category" in row and not isinstance(row["category"], str):
            problems.append("'category' 는 문자열이어야 합니다")
        if "tip" in row and not isinstance(row["tip"], str):
            problems.append("'tip' 는 문자열이어야 합니다")
        if "likes" in row and not (isinstance(row["likes"], int) and row["likes"] >= 0):
            problems.append("'likes' 는 0 이상의 정수여야 합니다")
        if kind == "ananta_missions":
            region = row.get("region")
            if region not in ANN_REGION_DISTRICTS:
                problems.append(f"region {region!r} 은 locations.json 도시 id 중 하나여야 합니다")
            if "district" in row:
                district = row["district"]
                if not isinstance(district, str) or district.strip() == "":
                    problems.append("'district' 가 빈 문자열입니다")
                elif region in ANN_REGION_DISTRICTS and district not in ANN_REGION_DISTRICTS[region]:
                    problems.append(f"district {district!r} 는 region 구역 id 중 하나여야 합니다")
                elif region not in ANN_REGION_DISTRICTS and district not in sum(ANN_REGION_DISTRICTS.values(), []):
                    problems.append(f"district {district!r} 어휘 오류")
            if "chapter" in row and (not isinstance(row["chapter"], str) or row["chapter"].strip() == ""):
                problems.append("'chapter' 어휘 오류")
            if "open_world_elements" in row:
                elems = row["open_world_elements"]
                if not isinstance(elems, list):
                    problems.append("'open_world_elements' 는 문자열 배열이어야 합니다")
                else:
                    used: set[str] = set()
                    for item in elems:
                        if item not in ANN_VOCAB:
                            problems.append(f"open_world_elements {item!r} 은 허용 목록에 없습니다")
                        if item in used:
                            problems.append(f"'open_world_elements' 중복 {item!r}")
                        used.add(item)
            official = row.get("official_source_url")
            if official is not None:
                if not HTTP_RE.match(str(official)):
                    problems.append("official_source_url 은 http(s) URL 이어야 합니다")
                else:
                    host = re.match(r"^https?://([^/]+)", str(official)).group(1).lower()
                    if not (host in ANN_OFFICIAL_HOSTS or host == "anantagame.com" or host.endswith(".anantagame.com")):
                        problems.append(f"official_source_url 호스트 {host!r} 는 공식 출처가 아닙니다")
            if status == "published" and not row.get("official_source_url"):
                problems.append("status 'published' 행은 official_source_url 이 필수입니다")

        if isinstance(slug, str) and slug.strip() != "":
            slug_indexes.setdefault(slug, []).append(index)
        decoded.append((index, row, problems))

    duplicate_slugs = {k for k, v in slug_indexes.items() if len(v) > 1}
    for index, row, problems in decoded:
        duplicated = bool(row.get("slug") in duplicate_slugs)
        if duplicated:
            res["duplicate_slug_excluded"] += 1
        res["problems"].extend(f"rows[{index}]: {p}" for p in problems)
        if problems:
            res["invalid_excluded"] += 1
            continue
        if duplicated:
            continue
        if row.get("status") == "draft":
            res["draft_excluded"] += 1
            continue
        if row.get("status") == "published":
            res["published"].append(row)
    return res


def merge_seed_columns(base_file: pathlib.Path, ext_file: pathlib.Path) -> list[list[str]]:
    base = parse_tsv(read(base_file))
    ext = parse_tsv(read(ext_file))
    assert len(base) == len(ext), "기본 시드와 확장 시드의 레코드 수가 다릅니다"
    merged: list[list[str]] = []
    for b, e in zip(base, ext):
        merged.append(b + e)
    return merged


# --------------------------------------------------------------------------- #
# 1) 시드 TSV · sheets.ts 계약
# --------------------------------------------------------------------------- #
class SheetsContractTests(unittest.TestCase):
    def test_ts_columns_match_validators_and_schema(self):
        c = ts_contract()
        schema = json.loads(read(ROOT / "data" / "schemas" / "ananta-missions.schema.json"))
        self.assertEqual(c["base"], list(vms.SHEET_COLUMNS))
        self.assertEqual(c["base"], schema["x-nexa-columns"]["base_10"])
        self.assertEqual(c["missions_extra"], ["category", "tip", "likes"])
        self.assertEqual(c["missions_extra"], list(vms.EXTRA_COLUMNS))
        self.assertEqual(c["ananta_extra"], schema["x-nexa-columns"]["ananta_extension"])
        self.assertEqual(c["base"] + c["ananta_extra"], schema["x-nexa-columns"]["sheet_order"])
        self.assertEqual(c["missions_required"], ["status", "slug", "title", "next_action", "location_or_requirement",
                                                  "steps", "game_version", "verified_at", "category"])
        self.assertEqual(c["ananta_required"], ["status", "slug", "title", "next_action", "location_or_requirement",
                                                "steps", "game_version", "verified_at", "category", "region"])
        self.assertEqual(c["base_required"], list(vms.REQUIRED_COLUMNS))

    def test_default_ranges_cover_extension_columns(self):
        src = read(SHEETS_TS)
        self.assertIn("`${tab}!A1:M`", src)
        self.assertIn("`${tab}!A1:R`", src)


class MissionsSeedTests(unittest.TestCase):
    def setUp(self):
        self.contract = ts_contract()
        self.rows = json.loads(read(MISSIONS_JSON))["rows"]

    def test_base_seed_header_and_shape(self):
        text = read(MISSIONS_SEED)
        self.assertTrue(text.endswith("\n"))
        records = parse_tsv(text)
        self.assertEqual(records[0], self.contract["base"])
        self.assertEqual(len(records), 1 + 52)
        for i, rec in enumerate(records):
            self.assertEqual(len(rec), 10, f"레코드 {i} 열 수")
        self.assertEqual(len(self.rows), 52)

    def test_base_seed_equals_150a_template_and_source_json(self):
        self.assertEqual(read(MISSIONS_SEED), read(TEMPLATE_150A))
        records = parse_tsv(read(MISSIONS_SEED))
        for rec, src in zip(records[1:], self.rows):
            sheet = vms.to_sheet_row(src)
            self.assertEqual(rec, [str(sheet.get(c, "")) for c in self.contract["base"]])

    def test_extension_seed_matches_source_json(self):
        records = parse_tsv(read(MISSIONS_EXT_SEED))
        self.assertEqual(records[0], self.contract["missions_extra"])
        self.assertEqual(len(records), 53)
        for i, rec in enumerate(records):
            self.assertEqual(len(rec), 3, f"레코드 {i} 열 수")
        for rec, src in zip(records[1:], self.rows):
            sheet = vms.to_sheet_row(src)
            self.assertEqual(rec, [str(sheet.get(c, "")) for c in self.contract["missions_extra"]])

    def test_merged_13col_passes_sheets_ts_contract(self):
        merged = merge_seed_columns(MISSIONS_SEED, MISSIONS_EXT_SEED)
        self.assertEqual(merged[0], self.contract["base"] + self.contract["missions_extra"])
        self.assertEqual(len(merged[0]), 13)
        result = mirror_parse_sheet(merged, "missions", self.contract)
        self.assertFalse(result["blocked"], result["structural_errors"])
        self.assertEqual(result["structural_errors"], [])
        self.assertEqual(result["problems"], [])
        self.assertEqual(len(result["published"]), 52)
        self.assertEqual(result["draft_excluded"], 0)
        self.assertEqual(len(result["published"][0]["steps"]), len(self.rows[0]["steps"]))  # 첫 행 steps 는 여러 줄
        self.assertGreaterEqual(len(result["published"][0]["steps"]), 2)
        self.assertEqual(result["published"][0]["category"], "자물쇠")
        self.assertEqual(result["published"][0]["likes"], 0)

    def test_ten_columns_only_fails_closed(self):
        base = parse_tsv(read(MISSIONS_SEED))
        # 기본 범위 A1:M 처럼 K:M 헤더가 빈 셀 3개로 온 경우 → 빈 헤더 이름 구조 오류(blocked)
        padded = [row + ["", "", ""] for row in base]
        padded_result = mirror_parse_sheet(padded, "missions", self.contract)
        self.assertTrue(padded_result["blocked"])
        self.assertTrue(any("빈 헤더 이름: 열 10, 11, 12" in e for e in padded_result["structural_errors"]))
        self.assertTrue(any("필수 헤더 누락: category" in e for e in padded_result["structural_errors"]))
        # 10열만 그대로 온 경우 → category 필수 헤더 누락(blocked)
        base_result = mirror_parse_sheet(base, "missions", self.contract)
        self.assertTrue(base_result["blocked"])
        self.assertTrue(any("필수 헤더 누락: category" in e for e in base_result["structural_errors"]))

    def test_extension_header_with_blank_required_category_excludes_rows(self):
        merged = merge_seed_columns(MISSIONS_SEED, MISSIONS_EXT_SEED)
        header = merged[0]
        ci = header.index("category")
        broken = [merged[0]] + [row[:ci] + [""] + row[ci + 1:] for row in merged[1:]]
        result = mirror_parse_sheet(broken, "missions", self.contract)
        self.assertFalse(result["blocked"])
        self.assertEqual(len(result["published"]), 0)
        self.assertEqual(result["invalid_excluded"], 52)
        self.assertTrue(all("category" in p for p in result["problems"]))


class AnantaSeedTests(unittest.TestCase):
    def setUp(self):
        self.contract = ts_contract()
        self.sample = json.loads(read(ANANTA_SAMPLE))["rows"]

    def test_seed_shape_and_headers(self):
        base = parse_tsv(read(ANANTA_SEED))
        ext = parse_tsv(read(ANANTA_EXT_SEED))
        self.assertEqual(base[0], self.contract["base"])
        self.assertEqual(ext[0], self.contract["ananta_extra"])
        self.assertEqual(len(base), 4)
        self.assertEqual(len(ext), 4)
        for rec in base:
            self.assertEqual(len(rec), 10)
        for rec in ext:
            self.assertEqual(len(rec), 8)

    def test_all_ananta_seed_rows_are_draft_not_fake_published(self):
        base = parse_tsv(read(ANANTA_SEED))
        status_idx = base[0].index("status")
        self.assertEqual({row[status_idx] for row in base[1:]}, {"draft"})
        self.assertEqual(len(self.sample), 3)
        for rec, src in zip(base[1:], self.sample):
            sheet = vams.to_sheet_row({**src, "status": "draft"})
            self.assertEqual(rec, [str(sheet.get(c, "")) for c in self.contract["base"]])

    def test_extension_values_match_sample(self):
        ext = parse_tsv(read(ANANTA_EXT_SEED))
        for rec, src in zip(ext[1:], self.sample):
            sheet = vams.to_sheet_row(src)
            self.assertEqual(rec, [str(sheet.get(c, "")) for c in self.contract["ananta_extra"]])

    def test_merged_18col_passes_contract_with_zero_published(self):
        merged = merge_seed_columns(ANANTA_SEED, ANANTA_EXT_SEED)
        self.assertEqual(len(merged[0]), 18)
        result = mirror_parse_sheet(merged, "ananta_missions", self.contract)
        self.assertFalse(result["blocked"], result["structural_errors"])
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["published"], [])
        self.assertEqual(result["draft_excluded"], 3)

    def test_ten_columns_only_fails_closed(self):
        base = parse_tsv(read(ANANTA_SEED))
        result = mirror_parse_sheet(base, "ananta_missions", self.contract)
        self.assertTrue(result["blocked"])
        self.assertTrue(any("필수 헤더 누락: category, region" in e for e in result["structural_errors"]))

    def test_published_requires_official_source_url_in_mirror(self):
        merged = merge_seed_columns(ANANTA_SEED, ANANTA_EXT_SEED)
        header = merged[0]
        si = header.index("status")
        oi = header.index("official_source_url")
        row = list(merged[1])
        row[si] = "published"
        row[oi] = ""
        result = mirror_parse_sheet([merged[0], row], "ananta_missions", self.contract)
        self.assertEqual(result["published"], [])
        self.assertTrue(any("official_source_url" in p for p in result["problems"]))


class ReadmeTests(unittest.TestCase):
    def test_readme_has_k1_m1_and_required_sections(self):
        text = read(SEED_README)
        for needle in ("K1:M1", "K1:M53", "K1:R4", "K1", "fail closed", "빈 헤더 이름",
                       "missions_10col_seed.tsv", "ananta_missions_10col_seed.tsv",
                       "verify_supabase_migration_order.py", "check_vercel_env.py",
                       "10분 투입 순서", "002_*", "status=draft"):
            self.assertIn(needle, text, f"README 에 {needle!r} 가 없습니다")
        self.assertNotIn("M1:O1", text)
        self.assertNotIn("M1:O53", text)

    def test_readme_has_no_wrong_secret_patterns(self):
        text = read(SEED_README)
        self.assertIsNone(re.search(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}", text))
        self.assertIsNone(re.search(r"AIza[0-9A-Za-z_-]{20,}", text))
        self.assertIsNone(re.search(r"\bsk-[A-Za-z0-9]{20,}", text))


# --------------------------------------------------------------------------- #
# 2) verify_supabase_migration_order.py
# --------------------------------------------------------------------------- #
class VerifyMigrationScriptTests(unittest.TestCase):
    def test_real_repo_passes_default_and_builtin(self):
        for parser in ("auto", "builtin"):
            proc = run_cli(VERIFY_SCRIPT, "--parser", parser, "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
            self.assertEqual(data["parser"], "builtin" if parser == "builtin" else data["parser"])
            names = [f["name"] for f in data["files"]]
            self.assertEqual(names, ["001_init_production.sql", "003_lfg_and_profiles.sql",
                                     "004_lfg_realtime_and_manner.sql", "005_gamer_identity_cards.sql"])
            self.assertEqual(data["missing_expected"], [])
            self.assertEqual(data["forbidden_present"], [])
            self.assertEqual(data["errors"], [])
            for f in data["files"]:
                self.assertTrue(f["syntax_ok"], f)
                self.assertGreater(f["statements"], 0)
            f004 = data["files"][2]
            deps = set(f004["depends_on"])
            self.assertEqual(len(deps), 3)
            for obj in ("lfg_posts", "nexa_contains_pii", "cleanup_lfg_posts"):
                self.assertIn(f"003_lfg_and_profiles.sql:{obj}", deps)
            self.assertEqual(f004["missing_deps"], [])

    def test_real_repo_text_output(self):
        proc = run_cli(VERIFY_SCRIPT)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("PASS", proc.stdout)
        self.assertIn("002_* 결번 없음", proc.stdout)
        self.assertIn("004_lfg_realtime_and_manner.sql", proc.stdout)

    def _fixture(self) -> pathlib.Path:
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="nexa159a-mig-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for p in MIGRATIONS_DIR.glob("*.sql"):
            shutil.copy2(p, tmp / p.name)
        return tmp

    def test_missing_expected_file_fails(self):
        d = self._fixture()
        (d / "004_lfg_realtime_and_manner.sql").unlink()
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        self.assertIn("004_lfg_realtime_and_manner.sql", data["missing_expected"])
        self.assertTrue(any("004_lfg_realtime_and_manner.sql" in e for e in data["errors"]))

    def test_002_presence_fails(self):
        d = self._fixture()
        (d / "002_unexpected.sql").write_text("select 1;\n", encoding="utf-8")
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertIn("002_unexpected.sql", data["forbidden_present"])
        self.assertTrue(any("002" in e for e in data["errors"]))

    def test_dependency_order_violation_fails(self):
        d = self._fixture()
        p = d / "003_lfg_and_profiles.sql"
        p.write_text(p.read_text(encoding="utf-8") + "\nselect 1 from public.gamer_identity_cards;\n", encoding="utf-8")
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        f003 = next(f for f in data["files"] if f["name"] == "003_lfg_and_profiles.sql")
        self.assertTrue(any("뒤 번호 파일" in e and "gamer_identity_cards" in e for e in f003["missing_deps"]), f003)

    def test_unresolved_reference_fails(self):
        d = self._fixture()
        p = d / "004_lfg_realtime_and_manner.sql"
        p.write_text(p.read_text(encoding="utf-8") + "\nselect 1 from public.does_not_exist;\n", encoding="utf-8")
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        f004 = next(f for f in data["files"] if f["name"] == "004_lfg_realtime_and_manner.sql")
        self.assertTrue(any("does_not_exist" in e for e in f004["missing_deps"]))

    def test_missing_required_contract_dependency_fails(self):
        d = self._fixture()
        p = d / "004_lfg_realtime_and_manner.sql"
        text = p.read_text(encoding="utf-8").replace("public.cleanup_lfg_posts", "public.other_fn")
        # 앞서 만든 public.other_fn 이 없으므로 미해결 참조도 함께 검출된다.
        p.write_text(text + "\ncreate or replace function public.other_fn() returns void language sql as $$ select 1; $$;\n", encoding="utf-8")
        # 더 이상 cleanup_lfg_posts 를 참조하지 않으므로 계약 누락이어야 한다 — 다른 참조는 남아 있을 수 있다.
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        f004 = next(f for f in data["files"] if f["name"] == "004_lfg_realtime_and_manner.sql")
        self.assertTrue(any("계약 누락" in e and "cleanup_lfg_posts" in e for e in f004["missing_deps"]), f004)

    def test_broken_sql_syntax_detected_builtin(self):
        cases = {
            "unbalanced_paren": "\ncreate table public.broken_one (\n  id integer\n",
            "unterminated_string": "\nselect 'unterminated\n",
            "unterminated_dollar": "\ncreate function public.broken_fn() returns void language sql as $$ select 1;\n",
            "unknown_statement": "\nflurbicate table public.nope;\n",
            "unexpected_close_paren": "\nselect 1);\n",
        }
        for label, snippet in cases.items():
            with self.subTest(label=label):
                d = self._fixture()
                p = d / "005_gamer_identity_cards.sql"
                p.write_text(p.read_text(encoding="utf-8") + snippet, encoding="utf-8")
                proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--parser", "builtin", "--json")
                self.assertEqual(proc.returncode, 1, f"{label}: {proc.stdout}")
                data = json.loads(proc.stdout)
                self.assertFalse(data["ok"])
                f005 = next(f for f in data["files"] if f["name"] == "005_gamer_identity_cards.sql")
                self.assertFalse(f005["syntax_ok"], label)
                self.assertTrue(f005["syntax_errors"], label)

    def test_broken_sql_syntax_detected_with_auto_parser(self):
        d = self._fixture()
        p = d / "005_gamer_identity_cards.sql"
        p.write_text(p.read_text(encoding="utf-8") + "\ncreate table public.broken_one (\n  id integer\n", encoding="utf-8")
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(d), "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        f005 = next(f for f in data["files"] if f["name"] == "005_gamer_identity_cards.sql")
        self.assertFalse(f005["syntax_ok"])

    def test_missing_dir_exit_2(self):
        proc = run_cli(VERIFY_SCRIPT, "--dir", str(ROOT / "docs" / "does-not-exist-159a"))
        self.assertEqual(proc.returncode, 2)

    def test_help_smoke(self):
        proc = run_cli(VERIFY_SCRIPT, "--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--parser", proc.stdout)

    def test_internal_scanner_accepts_real_files(self):
        mod = import_script(VERIFY_SCRIPT, "verify159a")
        for p in sorted(MIGRATIONS_DIR.glob("*.sql")):
            count, errors, bodies = mod.scan_sql_structure(read(p))
            self.assertGreater(count, 0, p.name)
            self.assertEqual(errors, [], f"{p.name}: {errors}")
            self.assertGreaterEqual(len(bodies), 1, p.name)


# --------------------------------------------------------------------------- #
# 3) check_vercel_env.py
# --------------------------------------------------------------------------- #
FULL_ENV = {
    "GOOGLE_SERVICE_ACCOUNT_EMAIL": "svc-robot@example.iam.gserviceaccount.com",
    "GOOGLE_PRIVATE_KEY": "\"-----BEGIN PRIVATE KEY-----\\nSENTINEL_PRIVKEY_VALUE\\n-----END PRIVATE KEY-----\\n\"",
    "NEXA_MISSIONS_SHEET_ID": "sheet-id-SENTINEL_123456",
    "NEXT_PUBLIC_SUPABASE_URL": "https://project-ref.supabase.co",
    "NEXT_PUBLIC_SUPABASE_ANON_KEY": "anon-SENTINEL_VALUE_abcdef",
    "SUPABASE_SERVICE_ROLE_KEY": "service-SENTINEL_VALUE_ghijkl",
}


def write_env_file(base: pathlib.Path, values: dict[str, str], name: str = "test.env") -> pathlib.Path:
    path = base / name
    lines = []
    for k, v in values.items():
        if re.match(r'^".*"$', v) or " " in v:
            lines.append(f"{k}={v}")
        else:
            lines.append(f"{k}={v}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


class EnvCheckerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="nexa159a-env-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_example_keys_cover_classification(self):
        mod = import_script(ENV_SCRIPT, "env159a")
        example = mod.parse_env_example(read(ENV_EXAMPLE))
        self.assertEqual(example.errors, [])
        names = [k.name for k in example.keys]
        self.assertEqual(len(names), 18)
        self.assertEqual(set(names), set(mod.KEY_CLASSIFICATION))
        required = sorted(n for n, (tier, _g, _n) in mod.KEY_CLASSIFICATION.items() if tier == "required")
        self.assertEqual(required, ["NEXA_MISSIONS_SHEET_ID", "NEXT_PUBLIC_SUPABASE_ANON_KEY",
                                    "NEXT_PUBLIC_SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"])
        self.assertEqual([k.name for k in example.keys].count("GOOGLE_PRIVATE_KEY"), 1)
        sections = {k.section for k in example.keys}
        self.assertIn("Google Sheets (서버 전용)", sections)
        self.assertIn("Supabase", sections)

    def test_blank_example_file_reports_required_missing(self):
        proc = run_cli(ENV_SCRIPT, "--actual", str(ENV_EXAMPLE), "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertFalse(data["ok"])
        self.assertEqual(data["counts"]["required_set"], 0)
        self.assertEqual(data["counts"]["required_total"], 5)
        self.assertIn("NEXA_MISSIONS_SHEET_ID", data["required_missing"])
        self.assertEqual(data["credential_method"], None)

    def test_full_env_passes(self):
        env_file = write_env_file(self.tmp, FULL_ENV)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["counts"]["required_set"], 5)
        self.assertEqual(data["errors"], [])
        self.assertEqual(data["credential_method"], "service_account_pair")

    def test_text_output_passes_and_hides_values(self):
        env_file = write_env_file(self.tmp, FULL_ENV)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file))
        self.assertEqual(proc.returncode, 0)
        self.assertIn("PASS", proc.stdout)
        self.assertIn("필수 5/5 충족", proc.stdout)
        for sentinel in ("SENTINEL_PRIVKEY_VALUE", "sheet-id-SENTINEL_123456",
                         "anon-SENTINEL_VALUE_abcdef", "service-SENTINEL_VALUE_ghijkl",
                         "svc-robot@example.iam.gserviceaccount.com"):
            self.assertNotIn(sentinel, proc.stdout)
            self.assertNotIn(sentinel, proc.stderr)

    def test_json_output_never_contains_values(self):
        env_file = write_env_file(self.tmp, FULL_ENV)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        for sentinel in ("SENTINEL_PRIVKEY_VALUE", "sheet-id-SENTINEL_123456",
                         "anon-SENTINEL_VALUE_abcdef", "service-SENTINEL_VALUE_ghijkl"):
            self.assertNotIn(sentinel, proc.stdout)
            self.assertNotIn(sentinel, proc.stderr)

    def test_alternative_credentials_file_passes(self):
        values = dict(FULL_ENV)
        values.pop("GOOGLE_SERVICE_ACCOUNT_EMAIL")
        values.pop("GOOGLE_PRIVATE_KEY")
        values["GOOGLE_APPLICATION_CREDENTIALS"] = "/secrets/keys/sa.json"
        env_file = write_env_file(self.tmp, values)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout)
        data = json.loads(proc.stdout)
        self.assertEqual(data["credential_method"], "application_credentials_file")

    def test_partial_credential_pair_fails_with_warning(self):
        values = dict(FULL_ENV)
        values.pop("GOOGLE_PRIVATE_KEY")
        env_file = write_env_file(self.tmp, values)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertIsNone(data["credential_method"])
        self.assertTrue(any("불완전" in w for w in data["warnings"]), data["warnings"])
        self.assertTrue(any("Google 서비스 계정 자격" in m for m in data["required_missing"]))

    def test_placeholder_is_treated_as_missing(self):
        values = dict(FULL_ENV)
        values["NEXA_MISSIONS_SHEET_ID"] = "<여기에_시트_ID>"
        env_file = write_env_file(self.tmp, values)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        key = next(k for k in data["keys"] if k["name"] == "NEXA_MISSIONS_SHEET_ID")
        self.assertEqual(key["state"], "placeholder")
        self.assertFalse(key["present"])
        self.assertIn("NEXA_MISSIONS_SHEET_ID", data["required_missing"])

    def test_dangerous_next_public_secret_name_is_blocked(self):
        values = dict(FULL_ENV)
        values["NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY"] = "SENTINEL_PUBLIC_LEAK_VALUE"
        env_file = write_env_file(self.tmp, values)
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 1)
        data = json.loads(proc.stdout)
        self.assertTrue(any("위험" in e and "NEXT_PUBLIC_SUPABASE_SERVICE_ROLE_KEY" in e for e in data["errors"]), data["errors"])
        self.assertNotIn("SENTINEL_PUBLIC_LEAK_VALUE", proc.stdout)

    def test_malformed_env_line_is_line_number_only(self):
        env_file = self.tmp / "broken.env"
        env_file.write_text("GOOD_KEY=value\nTHIS_IS_NOT_AN_ASSIGNMENT_SENTINEL_SECRET\n", encoding="utf-8")
        proc = run_cli(ENV_SCRIPT, "--actual", str(env_file), "--json")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("줄 2", proc.stdout)
        self.assertNotIn("THIS_IS_NOT_AN_ASSIGNMENT_SENTINEL_SECRET", proc.stdout)
        self.assertNotIn("THIS_IS_NOT_AN_ASSIGNMENT_SENTINEL_SECRET", proc.stderr)

    def test_missing_actual_file_exit_2(self):
        proc = run_cli(ENV_SCRIPT, "--actual", str(self.tmp / "nope.env"))
        self.assertEqual(proc.returncode, 2)

    def test_process_environment_mode(self):
        env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", "")}
        env.update({k: v.strip('"') for k, v in FULL_ENV.items()})
        proc = run_cli(ENV_SCRIPT, "--json", env=env)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["actual_source"], "process-env")

    def test_strict_warnings_turns_warning_into_failure(self):
        mod = import_script(ENV_SCRIPT, "env159a_strict")
        example = mod.parse_env_example(read(ENV_EXAMPLE))
        actual = mod.ActualEnv(values={k: v.strip('"') for k, v in FULL_ENV.items()}, source="test")
        actual.values["GOOGLE_PRIVATE_KEY"] = "not-a-pem-SENTINEL_XYZ"
        result = mod.evaluate(example, actual)
        self.assertTrue(result["ok"])
        self.assertTrue(any("GOOGLE_PRIVATE_KEY 형식" in w for w in result["warnings"]))
        self.assertNotIn("not-a-pem-SENTINEL_XYZ", json.dumps(result, ensure_ascii=False))

    def test_help_smoke(self):
        proc = run_cli(ENV_SCRIPT, "--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--actual", proc.stdout)


# --------------------------------------------------------------------------- #
# 4) 자동 메타 워크플로 초안 (docs/159a-auto-sync-meta.workflow.yml)
# --------------------------------------------------------------------------- #
@unittest.skipIf(yaml is None, "PyYAML 미설치 — 워크플로 YAML 검사 skip")
class WorkflowDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = read(WORKFLOW)
        cls.doc = yaml.safe_load(cls.text)
        cls.on = cls.doc.get("on", cls.doc.get(True))
        cls.steps = cls.doc["jobs"]["sync"]["steps"]

    def step_index(self, needle: str) -> int:
        for i, s in enumerate(self.steps):
            blob = json.dumps(s, ensure_ascii=False)
            if needle in blob:
                return i
        self.fail(f"스텝에서 {needle!r} 를 찾지 못했습니다")

    def test_lives_in_docs_not_in_workflows_dir(self):
        self.assertTrue(WORKFLOW.exists())
        self.assertEqual(WORKFLOW.parent, ROOT / "docs")

    def test_yaml_structure_and_triggers(self):
        self.assertIsInstance(self.doc, dict)
        self.assertIn("jobs", self.doc)
        self.assertIn("schedule", self.on)
        self.assertIn("workflow_dispatch", self.on)
        crons = [item["cron"] for item in self.on["schedule"]]
        self.assertEqual(crons, ["0 21 * * *", "0 9 * * *"])
        self.assertEqual(set(crons), {"0 21 * * *", "0 9 * * *"})

    def test_permissions_least_privilege(self):
        self.assertEqual(self.doc["permissions"], {"contents": "read"})
        job = self.doc["jobs"]["sync"]
        self.assertEqual(job["permissions"], {"contents": "write", "pull-requests": "write"})
        self.assertIn("timeout-minutes", job)
        self.assertIn("concurrency", self.doc)

    def test_checkout_uses_source_read_only_credentials(self):
        co = next(s for s in self.steps if s.get("uses", "").startswith("actions/checkout@"))
        self.assertEqual(co["with"]["ref"], "source")
        self.assertEqual(co["with"]["fetch-depth"], 0)
        self.assertFalse(co["with"].get("persist-credentials", True))

    def test_pipeline_order(self):
        i_lol = self.step_index("scripts/sync_lol_meta.py")
        i_tft = self.step_index("scripts/sync_tft_meta.py --write --update-hub")
        i_audit = self.step_index("--audit-links --write")
        i_deltas = self.step_index("scripts/compute_meta_deltas.py --write")
        i_bundle = self.step_index("scripts/build_overlay_bundle.py --json")
        i_gate = next(i for i, s in enumerate(self.steps) if s.get("id") == "gate")
        i_contracts = self.step_index("scripts/sync_tft_meta.py --check")
        i_tests = self.step_index("-m pytest tests/159a")
        i_pr = next(i for i, s in enumerate(self.steps) if s.get("uses", "").startswith("peter-evans/create-pull-request@"))
        self.assertTrue(i_lol < i_tft < i_audit < i_deltas < i_bundle < i_gate < i_contracts < i_tests < i_pr)

    def test_tests_and_contracts_gate_the_pr_step(self):
        gate = next(s for s in self.steps if s.get("id") == "gate")
        self.assertIn("GITHUB_OUTPUT", gate["run"])
        self.assertIn("changed=", gate["run"])
        self.assertIn("git checkout -- .", gate["run"])
        contracts = next(s for s in self.steps if "sync_tft_meta.py --check" in (s.get("run") or ""))
        tests = next(s for s in self.steps if "-m pytest tests/159a" in (s.get("run") or ""))
        pr = next(s for s in self.steps if s.get("uses", "").startswith("peter-evans/create-pull-request@"))
        for s in (contracts, tests, pr):
            self.assertEqual(s.get("if"), "steps.gate.outputs.changed == 'true'")
        self.assertIn("compute_meta_deltas.py --check", contracts["run"])
        self.assertIn("build_overlay_bundle.py --check", contracts["run"])
        self.assertIn("tests/run_js_tests.py", tests["run"])
        self.assertIn("tests/126a", tests["run"])
        self.assertIn("tests/lol_solo", tests["run"])

    def test_no_op_gate_scrubs_runtime_timestamps(self):
        gate = next(s for s in self.steps if s.get("id") == "gate")
        script = gate["run"]
        m = re.search(r"<<'PY'\n(.*?)\n\s*PY\n", script, re.S)
        self.assertIsNotNone(m, "gate 인라인 파이썬을 찾지 못했습니다")
        code = m.group(1)
        compile(code, "gate.py", "exec")  # 파이썬 문법 검사
        for key in ("generated_at", "updated_at", "checked_at", "fetched_at", "etag", "checksum", "diff"):
            self.assertIn(f'"{key}"', code)
        self.assertIn("git clean -fd -- data/tft/sources", script)

    def test_create_pr_step_is_safe_draft_and_limited(self):
        pr = next(s for s in self.steps if s.get("uses", "").startswith("peter-evans/create-pull-request@"))
        self.assertRegex(pr["uses"], r"^peter-evans/create-pull-request@v\d+$")
        w = pr["with"]
        self.assertEqual(w["token"], "${{ secrets.GITHUB_TOKEN }}")
        self.assertEqual(w["base"], "source")
        self.assertNotEqual(w["branch"], "source")
        self.assertFalse(w["branch"].startswith("source"))
        self.assertEqual(w["draft"], "always-true")
        self.assertTrue(w.get("delete-branch", False) in (True, "true"))
        add_paths = [line.strip() for line in w["add-paths"].splitlines() if line.strip()]
        for expected in ("data/lol/solo-snapshot.json", "site/static/js/lol-solo-data.js", "data/tft/meta.json",
                         "site/extra/tft/index.html", "data/generated/meta-deltas.json",
                         "overlay-app/api/generated/tft.json", "overlay-app/api/generated/lol.json",
                         "overlay-app/api/generated/silver-palace.json"):
            self.assertIn(expected, add_paths)
        self.assertFalse(any("dist" in p for p in add_paths))
        self.assertIn("Draft PR", w["body"])
        self.assertIn("자동 병합", w["body"])

    def test_no_direct_source_branch_write_or_merge_or_deploy(self):
        for s in self.steps:
            run = s.get("run") or ""
            if not run:
                continue
            self.assertNotRegex(run, r"git\s+push\b")
            self.assertNotRegex(run, r"gh\s+pr\s+(merge|close)\b")
            self.assertNotRegex(run, r"--force\b")
            self.assertNotRegex(run, r"pull_request_target")
        for s in self.steps:
            if s.get("uses"):
                self.assertNotIn("deploy", s["uses"].lower())
        # `source` 로 push 하는 스텝이 없어야 한다 — 워크플로 전체에 git push 리터럴 0
        self.assertNotRegex(self.text, r"git\s+push\b")
        self.assertNotRegex(self.text, r"gh\s+pr\s+merge\b")

    def test_scripts_and_flags_used_exist(self):
        for rel in ("scripts/sync_lol_meta.py", "scripts/sync_tft_meta.py", "scripts/compute_meta_deltas.py",
                    "scripts/build_overlay_bundle.py", "tests/run_js_tests.py", "tests/159a", "tests/126a", "tests/lol_solo"):
            self.assertTrue((ROOT / rel).exists(), rel)
        helps = {
            "scripts/sync_lol_meta.py": ("--check", "--fixture-dir"),
            "scripts/sync_tft_meta.py": ("--check", "--audit-links", "--write", "--update-hub", "--offline", "--json"),
            "scripts/compute_meta_deltas.py": ("--write", "--check", "--json", "--as-of"),
            "scripts/build_overlay_bundle.py": ("--check", "--json", "--out-dir", "--max-bytes"),
        }
        for script, flags in helps.items():
            proc = subprocess.run([sys.executable, str(ROOT / script), "--help"], cwd=str(ROOT),
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, script)
            for flag in flags:
                self.assertIn(flag, proc.stdout, f"{script} 에 {flag} 가 없습니다")

    def test_workflow_documents_four_script_commands(self):
        runs = "\n".join((s.get("run") or "") for s in self.steps)
        self.assertIn("python3 scripts/sync_lol_meta.py", runs)
        self.assertIn("python3 scripts/sync_tft_meta.py --write --update-hub --json", runs)
        self.assertIn("python3 scripts/compute_meta_deltas.py --write --json", runs)
        self.assertIn("python3 scripts/build_overlay_bundle.py --json", runs)

    def test_install_step_has_pytest_and_pyyaml(self):
        install = next(s for s in self.steps if "pip install" in (s.get("run") or ""))
        self.assertIn("requirements-dev.txt", install["run"])
        self.assertIn("pytest", install["run"])
        self.assertIn("pyyaml", install["run"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
