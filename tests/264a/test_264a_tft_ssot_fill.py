#!/usr/bin/env python3
"""264-A: /tft/ SSOT 4필드(difficulty·when_to_play·early_board.units·mid_board) + 증강 등급 보강 가드.

    python3 -m pytest tests/264a -q
    python3 tests/264a/test_264a_tft_ssot_fill.py

검증 범위
  1) 보강 필드 스키마·유효성 + 스냅샷 원문 추적(날조 0) · 빈 문자열/가짜 값 금지
  2) early_board·mid_board units 의 배치 좌표·챔피언·아이템 정합 (deckBoard 가 실제로 그릴 수 있는 형태)
  3) recommended_augments[].grade — CommunityDragon 스냅샷 단일 등급 매칭(73/73) 독립 재대조
  4) meta-light.json 50KB 미만 · 9필드 원문 동일 · team_code 11/11 verified 보존
  5) 생성기 멱등(--apply 두 번 동일)·--check 통과·필드 제거 후 재적용 보존(동기화 가드)
  6) JS mergeMeta(tierq-211b-tft.js) 가 보강 필드를 페이지 데이터로 나르는지 node 로 확인 (node 없으면 skip)
  7) 문서 docs/264a-tft-ssot-fill.md 커버리지
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
META_PATH = ROOT / "data/tft/meta.json"
HUB_PATH = ROOT / "site/extra/tft/index.html"
FILL_PATH = ROOT / "data/tft/sources/tftanalytics_fill_TFTSet19.json"
GRADES_PATH = ROOT / "data/tft/sources/cdragon_tft_augment_grades_ko_kr.json"
TEAMPLANNER_PATH = ROOT / "data/tft/sources/teamplanner_TFTSet19.json"
DOC_PATH = ROOT / "docs/264a-tft-ssot-fill.md"
CONTRACT_PATH = ROOT / "docs/257a-tftacademy-ssot-contract.md"
JS_PATH = ROOT / "site/static/js/tierq-211b-tft.js"
BUILD = ROOT / "scripts/build.py"

FIELDS = (
    "playstyle", "difficulty", "when_to_play", "leveling_steps", "early_board",
    "mid_board", "item_alternatives", "positioning_tip", "recommended_augments",
)
UNIT_KEYS = {"n", "c", "cost", "star", "items", "pos"}
POS_RE = re.compile(r"^[0-3]-[0-6]$")
TEAM_CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
DIFFICULTY_LEVELS = ("쉬움", "보통", "어려움")
GRADE_MAP = {"Silver": "실버", "Gold": "골드", "Prismatic": "프리즘"}
MAX_LIGHT_BYTES = 50 * 1024
BLANK_TOKENS = ("TODO", "TBD", "N/A", "미정", "추정", "placeholder", "lorem")


def _load(rel: str, name: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _meta() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


def _fill() -> dict:
    return json.loads(FILL_PATH.read_text(encoding="utf-8"))


def _grades() -> dict:
    return json.loads(GRADES_PATH.read_text(encoding="utf-8"))


def _hub() -> dict:
    html = HUB_PATH.read_text(encoding="utf-8")
    m = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', html, re.S)
    assert m, "#tft-data 블록 없음"
    return json.loads(m.group(1))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


# --------------------------------------------------------------------------- #
# 1) difficulty · when_to_play
# --------------------------------------------------------------------------- #
def test_difficulty_and_when_to_play_schema_and_source_trace():
    meta, fill = _meta(), _fill()
    by_id = {d["id"]: d for d in meta["decks"]}
    assert len(by_id) == 11 == len(fill["decks"]) + 1  # fill 에 없는 1덱 = qiyana
    diff_filled = when_filled = 0
    for deck in meta["decks"]:
        fd = fill["decks"].get(deck["id"], {})
        d = deck["difficulty"]
        if d is not None:
            diff_filled += 1
            assert isinstance(d, dict) and set(d) == {"level", "reason"}, deck["id"]
            assert d["level"] in DIFFICULTY_LEVELS, (deck["id"], d["level"])
            assert d["reason"] is None or (isinstance(d["reason"], str) and d["reason"].strip())
            # 스냅샷의 난이도 값·출처와 일치
            assert fd.get("difficulty", {}).get("level") == d["level"], deck["id"]
            assert fd["difficulty"]["raw"] in (1, 2, 3, "EASY", "MEDIUM", "HARD")
        else:
            assert fd.get("difficulty") is None, f"{deck['id']} 스냅샷에 난이도가 있는데 null"
        w = deck["when_to_play"]
        if w is not None:
            when_filled += 1
            assert isinstance(w, str) and w.strip() == w and len(w) >= 20, deck["id"]
            assert w == fd.get("when_to_play"), deck["id"]
            assert w in json.dumps(fd, ensure_ascii=False), deck["id"]
        else:
            assert fd.get("when_to_play") is None, f"{deck['id']} 스냅샷에 when_to_play 가 있는데 null"
    assert (diff_filled, when_filled) == (10, 8)
    # 미확인으로 남긴 덱: qiyana 는 4필드 모두 null
    q = by_id["qiyana"]
    assert q["difficulty"] is None and q["when_to_play"] is None and q["mid_board"] is None
    assert q["early_board"] is None or q["early_board"]["units"] is None
    # morde 는 TFTAcademy 출처의 난이도만
    m = by_id["morde"]
    assert m["difficulty"] == {"level": "쉬움", "reason": None}
    assert fill["decks"]["morde"]["source"] == "tftacademy"
    assert fill["decks"]["morde"]["comp_slug"] == "set-19-pentakayle"


# --------------------------------------------------------------------------- #
# 2) early_board · mid_board units — deckBoard 가 그릴 수 있는 좌표 포함 보드
# --------------------------------------------------------------------------- #
def test_early_and_mid_board_units_schema_coords_and_names():
    meta, fill, hub = _meta(), _fill(), _hub()
    hub_items = {x["n"] for x in hub["items"]}
    snap = json.loads(TEAMPLANNER_PATH.read_text(encoding="utf-8"))
    champ_ids = set()
    for u in snap["units"]:
        champ_ids.add(re.sub(r"19(_[A-Za-z0-9]+)?$", "", re.sub(r"^DA_(19_)?", "", u["character_id"])))
    early_filled = mid_filled = 0
    for deck in meta["decks"]:
        fd = fill["decks"].get(deck["id"], {})
        eb = deck["early_board"]
        assert eb is None or set(eb) == {"summary", "units"}
        if eb is not None:
            assert eb["summary"] is None or (isinstance(eb["summary"], str) and eb["summary"].strip())
        if eb and eb.get("units"):
            early_filled += 1
            units = eb["units"]
            assert 4 == len(units), (deck["id"], len(units))
            assert eb["summary"] == fd["early_board"]["summary"]
            assert units == fd["early_board"]["units"]
            assert fd["early_board"]["stage"] == "2" and fd["early_board"]["derived"] is False
        else:
            # 미보강 덱은 허브 early 원문을 그대로 summary 로
            assert eb is not None and eb["units"] is None
            hub_deck = next(h for h in hub["decks"] if h["id"] == deck["id"])
            assert eb["summary"] == hub_deck["early"]

        mb = deck["mid_board"]
        if mb is not None:
            mid_filled += 1
            assert set(mb) == {"summary", "units"}
            assert mb["units"] and len(mb["units"]) == 6, deck["id"]
            assert mb["summary"] and mb["summary"].strip(), deck["id"]
            assert mb["summary"] == fd["mid_board"]["summary"]
            assert mb["units"] == fd["mid_board"]["units"]
            assert fd["mid_board"]["stage"] == "3" and fd["mid_board"]["derived"] is False
        else:
            assert fd.get("mid_board") is None, f"{deck['id']} 스냅샷에 mid_board 가 있는데 null"

        # 보드 유닛 공통 스키마 — 좌표·이름·비용·성급·아이템
        boards = [b for b in (eb, mb) if b and b.get("units")]
        for b in boards:
            positions = [u["pos"] for u in b["units"]]
            assert len(positions) == len(set(positions)), (deck["id"], positions)
            for u in b["units"]:
                assert set(u) == UNIT_KEYS, (deck["id"], sorted(u))
                assert isinstance(u["n"], str) and u["n"].strip() and u["n"] not in BLANK_TOKENS
                assert u["c"] in champ_ids, (deck["id"], u["c"])
                assert isinstance(u["cost"], int) and 1 <= u["cost"] <= 7
                assert isinstance(u["star"], int) and 1 <= u["star"] <= 3
                assert POS_RE.fullmatch(u["pos"]), (deck["id"], u["pos"])
                assert isinstance(u["items"], list) and all(n in hub_items for n in u["items"]), (deck["id"], u["items"])
    assert (early_filled, mid_filled) == (9, 9)


# --------------------------------------------------------------------------- #
# 3) recommended_augments[].grade — CommunityDragon 단일 등급 독립 재대조
# --------------------------------------------------------------------------- #
def test_augment_grades_match_cdragon_snapshot_single_tier():
    meta, snap = _meta(), _grades()
    augs = snap["augments"]
    assert snap["provider"] == "communitydragon"
    assert snap["source_url"].endswith("/cdragon/tft/ko_kr.json")
    assert re.fullmatch(r"[0-9a-f]{64}", snap["source_file_sha256"])
    assert snap["counts"]["ambiguous_names"] == 0
    assert snap["counts"]["hub_matched"] == snap["counts"]["hub_recommended_unique"] == 44
    # 367종 중 이름 364개 — 모든 행은 단일 cdragon tier + DA_ 현 세트 api_name 만
    for name, row in augs.items():
        assert row["cdragon_tier"] in GRADE_MAP, name
        assert row["grade"] == GRADE_MAP[row["cdragon_tier"]], name
        assert row["api_names"] and all(a.startswith("DA_") for a in row["api_names"]), name
    # meta 추천 증강과 독립 대조
    dist = {}
    entries = 0
    for deck in meta["decks"]:
        assert deck["recommended_augments"], deck["id"]
        for a in deck["recommended_augments"]:
            entries += 1
            assert set(a) == {"name", "reason", "grade"}, (deck["id"], a)
            assert isinstance(a["name"], str) and a["name"].strip()
            assert a["reason"] is None or (isinstance(a["reason"], str) and a["reason"].strip())
            row = augs.get(a["name"])
            assert row is not None, (deck["id"], a["name"])
            assert a["grade"] == row["grade"], (deck["id"], a["name"], a["grade"], row["grade"])
            dist[a["grade"]] = dist.get(a["grade"], 0) + 1
    assert entries == 73
    assert dist == {"실버": 14, "골드": 29, "프리즘": 30}, dist


# --------------------------------------------------------------------------- #
# 4) 빈 문자열·가짜 값 금지 (9필드 전체 재귀)
# --------------------------------------------------------------------------- #
def test_no_blank_or_placeholder_strings_in_any_field():
    meta = _meta()
    for deck in meta["decks"]:
        for field in FIELDS:
            for s in _strings(deck[field]):
                assert s.strip() == s and s.strip(), (deck["id"], field, repr(s))
                low = s.lower()
                for bad in BLANK_TOKENS:
                    assert bad.lower() not in low, (deck["id"], field, bad, s[:60])
    # SSOT 블록 출처 메타도 채워져 있다
    block = meta["tftacademy_ssot"]
    assert block["schema_version"] == "1.1"
    assert block["fill_contract"] == "docs/264a-tft-ssot-fill.md"
    assert block["augment_grades"]["provider"] == "communitydragon"
    assert block["augment_grades"]["source_file_sha256"] == _grades()["source_file_sha256"]
    assert set(block["external_fill"]["decks"]) == set(_fill()["decks"])
    assert block["external_fill"]["unmatched"]["qiyana"]["candidates"]
    assert block["fill_counts"]["difficulty"] == 10
    assert block["fill_counts"]["when_to_play"] == 8
    assert block["fill_counts"]["early_board_units"] == 9
    assert block["fill_counts"]["mid_board"] == 9
    assert block["fill_counts"]["recommended_augment_grades"] == 73


# --------------------------------------------------------------------------- #
# 5) meta-light.json — 50KB 미만 · 9필드 원문 동일 · team_code 11/11 보존
# --------------------------------------------------------------------------- #
def test_meta_light_under_50kb_and_preserves_fields_and_team_code():
    build = _load("scripts/build.py", "build_264a_light")
    meta = _meta()
    light = build.build_tft_meta_light(meta)
    compact = json.dumps(light, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert len(compact) + 1 < MAX_LIGHT_BYTES, f"meta-light {len(compact) + 1}B ≥ 50KB"
    assert len(compact) + 1 < 50_000, f"meta-light {len(compact) + 1}B ≥ 50,000B"
    meta_bytes = META_PATH.stat().st_size
    assert len(compact) + 1 < meta_bytes * 0.35, (len(compact) + 1, meta_bytes)
    assert light["counts"] == {"decks": 11, "team_code_verified": 11}
    src = {d["id"]: d for d in meta["decks"]}
    for d in light["decks"]:
        s = src[d["id"]]
        assert TEAM_CODE_RE.fullmatch(d["team_code"] or ""), d["id"]
        assert d["team_code_status"] == "verified"
        for field in FIELDS:
            assert d[field] == s[field], (d["id"], field)
    # 보강 필드가 light 에도 살아 있다(모바일 소비자)
    assert sum(1 for d in light["decks"] if d["difficulty"]) == 10
    assert sum(1 for d in light["decks"] if d["when_to_play"]) == 8
    assert sum(1 for d in light["decks"] if d["early_board"] and d["early_board"]["units"]) == 9
    assert sum(1 for d in light["decks"] if d["mid_board"]) == 9
    assert sum(1 for d in light["decks"] for a in d["recommended_augments"] if a["grade"]) == 73
    # fresh dist 가 있으면 같은 바이트여야 한다
    dist_light = ROOT / "dist/assets/data/tft/meta-light.json"
    if dist_light.is_file():
        assert dist_light.read_bytes() == compact + b"\n"


# --------------------------------------------------------------------------- #
# 6) 생성기 멱등·--check 통과·동기화 재적용 보존
# --------------------------------------------------------------------------- #
def test_generator_check_idempotent_and_preserves_on_reapply(tmp_path):
    ssot = _load("scripts/tft_academy_ssot.py", "ssot_264a")
    res = subprocess.run([sys.executable, "scripts/tft_academy_ssot.py", "--check"],
                         cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    committed = _meta()
    hub_decks = ssot.load_hub_decks(HUB_PATH)
    # 1) 멱등: apply_to_meta 두 번 → 같은 meta
    copy1 = json.loads(json.dumps(committed))
    copy2 = json.loads(json.dumps(committed))
    ssot.apply_to_meta(copy1, hub_decks)
    ssot.apply_to_meta(copy2, hub_decks)
    assert copy1 == copy2 == committed
    # 2) OP.GG 동기화처럼 9필드가 사라진 meta 에 다시 적용해도 264-A 보강이 그대로 살아난다
    stripped = json.loads(json.dumps(committed))
    for d in stripped["decks"]:
        for field in FIELDS:
            d.pop(field, None)
    stripped.pop("tftacademy_ssot", None)
    applied = ssot.apply_to_meta(stripped, hub_decks)
    assert applied["fill_counts"] == committed["tftacademy_ssot"]["fill_counts"]
    for got, want in zip(stripped["decks"], committed["decks"]):
        for field in FIELDS:
            assert got[field] == want[field], (got["id"], field)
    assert {k: v for k, v in stripped["tftacademy_ssot"].items() if k != "team_code"} == {
        k: v for k, v in committed["tftacademy_ssot"].items() if k != "team_code"
    }
    # 3) --apply 를 임시 파일에 실행해도 커밋본과 같은 바이트
    tmp_meta = tmp_path / "meta.json"
    shutil.copy2(META_PATH, tmp_meta)
    r = subprocess.run([sys.executable, "scripts/tft_academy_ssot.py", "--apply", "--meta", str(tmp_meta)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert tmp_meta.read_bytes() == META_PATH.read_bytes()
    # 4) --check 는 불일치를 잡는다 (보강 값 1개를 망가뜨리면 exit 1)
    bad = json.loads(META_PATH.read_text(encoding="utf-8"))
    bad["decks"][0]["difficulty"] = None
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    r2 = subprocess.run([sys.executable, "scripts/tft_academy_ssot.py", "--check", "--meta", str(bad_path)],
                        cwd=ROOT, capture_output=True, text=True)
    assert r2.returncode == 1 and "difficulty" in r2.stderr


# --------------------------------------------------------------------------- #
# 7) JS mergeMeta 가 보강 필드를 페이지 데이터로 나르는지 (node skip 가드)
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not shutil.which("node"), reason="node 없음 — JS mergeMeta 검사 생략")
def test_js_merge_meta_carries_filled_fields_with_node():
    script = """
const api = require(process.argv[1]).t257b;
const meta = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const page = { decks: meta.decks.map(d => ({
  id: d.id, carry: d.carry,
  units: d.units.map(u => ({ n: u.name, c: u.champion_id, cost: u.cost, star: u.star, items: u.items, pos: u.pos }))
})) };
const n = api.mergeMeta(page, meta);
if (n !== 11) throw new Error('merge count ' + n);
let diff = 0, when = 0, eu = 0, mid = 0, grade = 0;
page.decks.forEach(d => {
  if (d.difficulty && d.difficulty.level) diff++;
  if (d.when_to_play) when++;
  if (d.early_board && Array.isArray(d.early_board.units) && d.early_board.units.length) eu++;
  if (d.mid_board) mid++;
  (d.recommended_augments || []).forEach(a => { if (a.grade) grade++; });
  [d.early_board, d.mid_board].forEach(b => {
    if (!b || !b.units) return;
    b.units.forEach(u => {
      if (!/^[0-3]-[0-6]$/.test(u.pos || '')) throw new Error('bad pos ' + d.id);
      if (!u.n || !u.c || !Number.isInteger(u.cost)) throw new Error('bad unit ' + d.id);
    });
  });
});
const got = JSON.stringify({ diff, when, eu, mid, grade });
if (got !== JSON.stringify({ diff: 10, when: 8, eu: 9, mid: 9, grade: 73 })) throw new Error(got);
console.log('264a node ok');
"""
    out = subprocess.run(["node", "-e", script, str(JS_PATH), str(META_PATH)],
                         capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    assert "264a node ok" in out.stdout


# --------------------------------------------------------------------------- #
# 8) 문서
# --------------------------------------------------------------------------- #
def test_docs_cover_sources_and_fill_matrix():
    doc = DOC_PATH.read_text(encoding="utf-8")
    for needle in (
        "TFT Analytics", "TFTAcademy", "CommunityDragon",
        "https://api.tftanalytics.com/comps/{slug}?lang=ko",
        "https://tftacademy.com/api/tierlist/comps?set=19",
        "https://raw.communitydragon.org/latest/cdragon/tft/ko_kr.json",
        "tftanalytics_fill_TFTSet19.json", "cdragon_tft_augment_grades_ko_kr.json",
        "difficulty", "when_to_play", "early_board.units", "mid_board", "grade",
        "qiyana", "Before → After", "meta-light.json",
    ):
        assert needle in doc, needle
    contract = CONTRACT_PATH.read_text(encoding="utf-8")
    assert "264-A" in contract and "docs/264a-tft-ssot-fill.md" in contract


def main() -> None:
    test_difficulty_and_when_to_play_schema_and_source_trace()
    test_early_and_mid_board_units_schema_coords_and_names()
    test_augment_grades_match_cdragon_snapshot_single_tier()
    test_no_blank_or_placeholder_strings_in_any_field()
    test_meta_light_under_50kb_and_preserves_fields_and_team_code()
    with tempfile.TemporaryDirectory() as td:
        test_generator_check_idempotent_and_preserves_on_reapply(Path(td))
    if shutil.which("node"):
        test_js_merge_meta_carries_filled_fields_with_node()
    test_docs_cover_sources_and_fill_matrix()
    print("264a ok")


if __name__ == "__main__":
    main()
