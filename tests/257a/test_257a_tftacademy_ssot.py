"""257-A: TFTAcademy 9대 기능 SSOT + Riot TFT 팀 플래너 코드 가드 테스트.

    python3 -m pytest tests/257a -q
    python3 tests/257a/test_257a_tftacademy_ssot.py

검증 범위
  1) data/tft/meta.json 덱 11개 스키마(9필드 + 팀 코드 3필드 + tftacademy_ssot 블록)
  2) 팀 코드: cdragon 스냅샷에서 독립 재계산 = meta 값, 형식·디코드 왕복, 가짜 코드 0건
  3) 생성기 가드: 미매핑·동명이형(아칼리)·10칸 초과·중복이면 반드시 null + unverified
  4) 9필드 값 전부가 허브 #tft-data 원문에 그대로 존재(날조 0건) · 미확인 필드는 null/[]
  5) 오버레이 번들 --check 통과 · 3게임 모두 < 50KB
  6) 계약 문서(docs/257a-tftacademy-ssot-contract.md) 커버리지
  7) 258-A: sync_tft_meta.py 가 새 덱을 조립한 직후 257-A 산출물을 자동 재적용해 보존한다(보존 가드)
"""
from __future__ import annotations

import gzip
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
META_PATH = ROOT / "data" / "tft" / "meta.json"
SNAPSHOT_PATH = ROOT / "data" / "tft" / "sources" / "teamplanner_TFTSet19.json"
HUB_PATH = ROOT / "site" / "extra" / "tft" / "index.html"
DOC_PATH = ROOT / "docs" / "257a-tftacademy-ssot-contract.md"
BUNDLE_DIR = ROOT / "overlay-app" / "api" / "generated"

FIELDS = (
    "playstyle",
    "difficulty",
    "when_to_play",
    "leveling_steps",
    "early_board",
    "mid_board",
    "item_alternatives",
    "positioning_tip",
    "recommended_augments",
)
CODE_RE = re.compile(r"^02[0-9a-f]{30}TFTSet19$")
MAX_BUNDLE_BYTES = 50 * 1024


def _load_module(rel: str, name: str):
    path = ROOT / rel
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def _meta() -> dict:
    return json.loads(META_PATH.read_text(encoding="utf-8"))


def _snapshot() -> dict:
    return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))


def _hub_decks() -> dict[str, dict]:
    html = HUB_PATH.read_text(encoding="utf-8")
    match = re.search(r'<script id="tft-data" type="application/json">(.*?)</script>', html, re.S)
    assert match, "#tft-data 블록이 없습니다"
    return {d["id"]: d for d in json.loads(match.group(1))["decks"]}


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
# 1) 스키마
# --------------------------------------------------------------------------- #
def test_schema_all_11_decks_have_9_fields_and_team_code_fields():
    meta = _meta()
    ssot = _load_module("scripts/tft_academy_ssot.py", "tft_academy_ssot_257a")
    assert len(meta["decks"]) == 11
    assert meta["augment_patch"] == "19.1"
    block = meta["tftacademy_ssot"]
    assert block["schema_version"] == "1.1"
    assert block["fields"] == list(FIELDS)
    assert block["contract"] == "docs/257a-tftacademy-ssot-contract.md"
    assert block["fill_contract"] == "docs/264a-tft-ssot-fill.md"
    assert block["augment_patch"] == "19.1"
    assert block["fill_counts"]["total_decks"] == 11
    for deck in meta["decks"]:
        for field in FIELDS:
            assert field in deck, f"{deck['id']} 에 {field} 없음"
        assert ssot.validate_deck_fields(deck) == [], (deck["id"], ssot.validate_deck_fields(deck))
        assert deck["team_code_status"] in ("verified", "unverified")
        assert deck["team_code_set"] == "TFTSet19"
    # 264-A: qiyana 1덱은 로스터가 일치하는 1차 출처가 없어 4필드를 null 로 남긴다(날조 0건)
    qiyana = next(d for d in meta["decks"] if d["id"] == "qiyana")
    assert qiyana["difficulty"] is None
    assert qiyana["when_to_play"] is None
    assert qiyana["mid_board"] is None
    assert qiyana["early_board"] is None or qiyana["early_board"]["units"] is None
    counts = block["fill_counts"]
    assert counts == {
        "total_decks": 11,
        "playstyle": 11,
        "difficulty": 10,
        "when_to_play": 8,
        "leveling_steps": 11,
        "early_board": 11,
        "mid_board": 9,
        "item_alternatives": 3,
        "positioning_tip": 11,
        "recommended_augments": 11,
        "early_board_units": 9,
        "recommended_augment_grades": 73,
    }, counts
    for field in FIELDS:
        assert block["field_sources"][field], field
    for field in ("difficulty", "when_to_play", "early_board", "mid_board"):
        assert block["unverified_reasons"][field], field
    # 264-A 증강 등급 — 추천 증강 73개 항목 전부 커뮤니티드래곤 등급(실버/골드/프리즘) 확정, null 0
    grades = {}
    total_entries = 0
    for deck in meta["decks"]:
        for aug in deck["recommended_augments"]:
            total_entries += 1
            assert aug["grade"] in ("실버", "골드", "프리즘"), (deck["id"], aug)
            grades[aug["grade"]] = grades.get(aug["grade"], 0) + 1
    assert total_entries == 73
    assert grades == {"실버": 14, "골드": 29, "프리즘": 30}, grades


# --------------------------------------------------------------------------- #
# 2) 팀 코드 독립 재계산 · 가짜 코드 0건
# --------------------------------------------------------------------------- #
def test_team_code_snapshot_trust_anchors():
    snap = _snapshot()
    assert snap["set"] == "TFTSet19"
    assert snap["unit_count"] == 94 == len(snap["units"])
    cc = snap["cross_check"]
    # Riot 자체 목록(세트 17·18)과 cdragon 전 유닛 코드 100% 일치
    for set_name in ("TFTSet17", "TFTSet18"):
        m = cc["matches"][set_name]
        assert m["same_ids"] is True
        assert m["code_match"] == m["units"] == m["riot_units"] > 0
    hexes = {u["code_hex"] for u in snap["units"]}
    assert len(hexes) == 94
    assert all(re.fullmatch(r"[0-9a-f]{3}", h) and h != "000" for h in hexes)
    # 외부 예시 코드 2건 교차 확인
    by_hex = {u["code_hex"]: u["character_id"] for u in snap["units"]}
    for vec in cc["external_vectors"]:
        code = vec["code"]
        assert len(code) == 40
        decoded = [by_hex[code[2 + i * 3 : 2 + i * 3 + 3]] for i in range(10) if code[2 + i * 3 : 2 + i * 3 + 3] != "000"]
        assert decoded == vec["expect_character_ids"], vec


def test_all_11_team_codes_verified_and_match_independent_recompute():
    mod = _load_module("scripts/tft_team_code.py", "tft_team_code_257a")
    index = mod.build_index(mod.load_snapshot())
    meta = _meta()
    verified = 0
    for deck in meta["decks"]:
        code = deck["team_code"]
        assert isinstance(code, str), f"{deck['id']} team_code null"
        assert CODE_RE.fullmatch(code), code
        assert len(code) == 40
        assert deck["team_code_status"] == "verified"
        # 독립 재계산: 스냅샷 정규화 매핑으로 직접 hex 슬롯을 만든다(생성기 함수 미사용)
        slots = []
        char_ids = []
        for unit in deck["units"]:
            hits = [
                u
                for u in index["snap"]["units"]
                if re.sub(r"19(_[A-Za-z0-9]+)?$", "", re.sub(r"^DA_(19_)?", "", u["character_id"])) == unit["champion_id"]
            ]
            assert len(hits) == 1, (deck["id"], unit["champion_id"], hits)
            slots.append(hits[0]["code_hex"])
            char_ids.append(hits[0]["character_id"])
        expected = "02" + "".join(slots + ["000"] * (10 - len(slots))) + "TFTSet19"
        assert code == expected, (deck["id"], code, expected)
        # 디코드 왕복 = 덱 유닛과 정확히 같은 순서
        assert mod.decode_team_code(index, code) == char_ids
        assert len(slots) == len(deck["units"]) <= 10
        verified += 1
        # 문제 목록 0
        assert mod.validate_code_for_deck(index, deck) == []
    assert verified == 11
    src = meta["tftacademy_ssot"]["team_code"]
    assert src["source_file_sha256"] == _snapshot()["source_file_sha256"]
    assert src["snapshot"] == "data/tft/sources/teamplanner_TFTSet19.json"


def test_generator_never_fabricates_codes():
    mod = _load_module("scripts/tft_team_code.py", "tft_team_code_guard_257a")
    index = mod.build_index(mod.load_snapshot())
    # 정상
    ok = mod.build_team_code(index, ["Ashe", "Annie"])
    assert ok["team_code_status"] == "verified" and CODE_RE.fullmatch(ok["team_code"])
    # 미매핑 챔피언 → null + unverified (가짜 코드 금지)
    unknown = mod.build_team_code(index, ["Ashe", "NotAChampion"])
    assert unknown["team_code"] is None and unknown["team_code_status"] == "unverified"
    assert unknown["unresolved"][0]["champion_id"] == "NotAChampion"
    # 동명이형(아칼리 2줄: 3ea True Damage · 3ec K/DA) → 임의 선택 금지, unverified
    akali = mod.build_team_code(index, ["Akali"])
    assert akali["team_code"] is None and akali["team_code_status"] == "unverified"
    assert akali["unresolved"][0]["reason"] in ("no-planner-entry",) or "ambiguous" in akali["unresolved"][0]["reason"]
    # 정규화 이름이 같은 두 줄이 있으면(중복 매칭) 역시 임의 선택 없이 unverified
    import copy
    dup_snap = copy.deepcopy(index["snap"])
    dup_snap["units"].append({
        "character_id": "DA_19_Ashe", "display_name": "Ashe",
        "team_planner_code": 0x0AA, "code_hex": "0aa", "tier": 2,
    })
    dup_snap["unit_count"] = len(dup_snap["units"])
    dup_index = mod.build_index(dup_snap)
    amb = mod.build_team_code(dup_index, ["Ashe"])
    assert amb["team_code"] is None and amb["team_code_status"] == "unverified"
    assert "ambiguous" in amb["unresolved"][0]["reason"]
    # 10칸 초과·중복 → unverified
    assert mod.build_team_code(index, ["Ashe"] * 2)["team_code"] is None
    assert mod.build_team_code(index, ["Ashe"] * 11)["team_code"] is None
    # 잘못된 코드 디코드 거부
    for bad in ("03" + "3f2" + "0" * 27 + "TFTSet19", "02" + "fff" * 10 + "TFTSet19", "02" + "3f2" * 2 + "0" * 24 + "TFTSet18", "garbage"):
        try:
            mod.decode_team_code(index, bad)
        except mod.TeamCodeError:
            pass
        else:
            raise AssertionError(f"잘못된 코드가 통과됨: {bad}")


# --------------------------------------------------------------------------- #
# 3) 9필드 정규화 · 추적 가능성(날조 0건)
# --------------------------------------------------------------------------- #
def test_9_fields_equal_recompute_and_every_string_traces_to_hub():
    mod = _load_module("scripts/tft_academy_ssot.py", "tft_academy_ssot_trace_257a")
    meta = _meta()
    hubs = _hub_decks()
    fill = json.loads((ROOT / "data" / "tft" / "sources" / "tftanalytics_fill_TFTSet19.json").read_text(encoding="utf-8"))
    aug_snapshot = json.loads((ROOT / "data" / "tft" / "sources" / "cdragon_tft_augment_grades_ko_kr.json").read_text(encoding="utf-8"))
    assert set(hubs) == {d["id"] for d in meta["decks"]}
    hub_fields = ("playstyle", "leveling_steps", "item_alternatives", "positioning_tip")
    fill_fields = ("difficulty", "when_to_play", "early_board", "mid_board")
    for deck in meta["decks"]:
        hub = hubs[deck["id"]]
        expected = mod.normalize_deck(deck, hub)
        for field in FIELDS:
            assert deck[field] == expected[field], (deck["id"], field)
        # 허브 유래 필드는 허브 원문 그대로
        hub_haystack = json.dumps(hub, ensure_ascii=False)
        for field in hub_fields:
            for text in _strings(deck[field]):
                assert text in hub_haystack, f"{deck['id']}.{field} 값이 허브 원문에 없음: {text!r}"
        for aug in deck["recommended_augments"]:
            assert aug["name"] in hub_haystack
            if aug["reason"]:
                assert aug["reason"] in hub_haystack
            # 264-A 등급은 CommunityDragon 스냅샷과 독립 대조
            snap_row = aug_snapshot["augments"].get(aug["name"])
            assert snap_row and snap_row["grade"] == aug["grade"], (deck["id"], aug["name"])
        # 264-A 외부 보강 필드는 스냅샷 원문·좌표 그대로 (날조 0)
        fd = fill["decks"].get(deck["id"], {})
        if fd:
            snap_haystack = json.dumps(fd, ensure_ascii=False)
            for field in fill_fields:
                for text in _strings(deck[field]):
                    # 보강된 값은 스냅샷 원문, 아직 안 채운 보조 필드(허브 early summary 등)는 허브 원문에 있다
                    assert text in snap_haystack or text in hub_haystack, \
                        f"{deck['id']}.{field} 값이 스냅샷·허브 원문에 없음: {text!r}"
        if isinstance(fd.get("early_board"), dict) and fd["early_board"].get("units"):
            assert deck["early_board"]["summary"] == fd["early_board"]["summary"]
            assert deck["early_board"]["units"] == fd["early_board"]["units"]
        else:
            assert deck["early_board"]["summary"] == hub["early"]
            assert deck["early_board"]["units"] is None
        if isinstance(fd.get("mid_board"), dict):
            assert deck["mid_board"]["summary"] == fd["mid_board"]["summary"]
            assert deck["mid_board"]["units"] == fd["mid_board"]["units"]
        else:
            assert deck["mid_board"] is None
        # 증강 추천은 허브 augs 와 개수까지 일치
        assert len(deck["recommended_augments"]) == len(hub["augs"])
        assert deck["positioning_tip"] == hub["boardTip"]
        assert [s["text"] for s in deck["leveling_steps"]] == [p["t"] for p in hub["plan"]]
        assert deck["playstyle"]["leveling"] == hub["lv"]


def test_item_alternatives_only_from_hub_item_alt():
    meta = _meta()
    hubs = _hub_decks()
    non_empty = []
    for deck in meta["decks"]:
        hub = hubs[deck["id"]]
        hub_alts = {u["n"]: u for u in hub["units"] if u.get("itemAlt")}
        got = {a["unit"]: a for a in deck["item_alternatives"]}
        assert set(got) == set(hub_alts), deck["id"]
        for unit, alt in hub_alts.items():
            assert got[unit]["alternatives"] == alt["itemAlt"]
            assert got[unit]["note"] == (alt.get("note") or None)
        if got:
            non_empty.append(deck["id"])
    assert sorted(non_empty) == ["ashe", "draven", "malzahar"]


# --------------------------------------------------------------------------- #
# 4) CLI · 오버레이 번들 · 문서
# --------------------------------------------------------------------------- #
def test_cli_check_scripts_pass():
    for script in ("scripts/tft_team_code.py", "scripts/tft_academy_ssot.py"):
        res = subprocess.run([sys.executable, script, "--check"], cwd=ROOT, capture_output=True, text=True)
        assert res.returncode == 0, f"{script}: {res.stderr}"
    decode = subprocess.run(
        [sys.executable, "scripts/tft_team_code.py", "--decode", "023fd3e9000000000000000000000000TFTSet19"],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert decode.returncode == 0
    assert json.loads(decode.stdout)["character_ids"] == ["DA_Elise19", "DA_19_Ahri"]


def test_overlay_bundles_check_and_under_50kb():
    res = subprocess.run([sys.executable, "scripts/build_overlay_bundle.py", "--check"], cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    sizes = {}
    for slug in ("tft", "lol", "silver-palace"):
        path = BUNDLE_DIR / f"{slug}.json"
        raw = path.read_bytes()
        gz = len(gzip.compress(raw, compresslevel=9, mtime=0))
        assert len(raw) < MAX_BUNDLE_BYTES, (slug, len(raw))
        assert gz < MAX_BUNDLE_BYTES, (slug, gz)
        bundle = json.loads(raw)
        assert bundle["game_slug"] == slug and bundle["checksum"].startswith("sha256:")
        sizes[slug] = len(raw)
    # TFT 번들은 덱 11개를 그대로 싣는다(259-A 부터 team_code·team_code_status 포함 · 9필드는 미포함).
    tft = json.loads((BUNDLE_DIR / "tft.json").read_text(encoding="utf-8"))
    assert len(tft["data"]["decks"]) == 11
    assert sum(1 for d in tft["data"]["decks"] if d.get("team_code")) == 11
    assert all(d.get("team_code_status") == "verified" for d in tft["data"]["decks"])
    assert sizes["tft"] < MAX_BUNDLE_BYTES


def test_contract_doc_covers_schema_and_rules():
    doc = DOC_PATH.read_text(encoding="utf-8")
    for field in FIELDS + ("team_code", "team_code_status", "team_code_set", "tftacademy_ssot"):
        assert field in doc, field
    for needle in (
        "TFTSet19",
        "communitydragon",
        "teamplanner_TFTSet19.json",
        "unverified",
        "가짜 코드",
        "sync_tft_meta.py",
        "build_overlay_bundle.py",
        "50KB",
    ):
        assert needle in doc, needle
    # 전 11덱 코드가 문서에 그대로 기록
    for deck in _meta()["decks"]:
        assert deck["team_code"] in doc, deck["id"]


# --------------------------------------------------------------------------- #
# 5) 258-A: sync_tft_meta 자동 재적용 보존 가드
# --------------------------------------------------------------------------- #
def test_sync_tft_meta_reapplies_257a_ssot_preservation_guard():
    """OP.GG 동기화가 덱을 새로 조립해도 team_code 11덱 · 9필드 · tftacademy_ssot 가 증발하지 않는다."""
    import argparse
    import contextlib
    import datetime
    import io
    import shutil
    import tempfile

    sync = _load_module("scripts/sync_tft_meta.py", "sync_tft_meta_258a_guard")
    committed = _meta()
    hub_text, hub_data = sync.read_hub()
    dd = sync.read_json(sync.latest_cached_ddragon())
    opgg = sync.read_json(sync.latest_cached_opgg())

    # 1) 동기화가 만드는 날 meta — 보호가 없으면 덱에서 257-A 필드가 사라진다.
    rebuilt, problems = sync.build_snapshot(
        hub_data, dd, opgg, datetime.datetime.fromisoformat(committed["updated_at"]), None,
        committed.get("meta_checked_before"))
    assert problems == []
    assert all("team_code" not in d for d in rebuilt["decks"])
    assert "tftacademy_ssot" not in rebuilt

    # 2) 자동 연결 지점(apply_257a_ssot)이 257-A 산출물을 커밋된 meta 와 똑같이 되돌려 놓는다.
    applied = sync.apply_257a_ssot(rebuilt)
    assert applied["team_code_total"] == 11 and applied["team_code_verified"] == 11
    assert applied["team_code_null"] == 0
    assert applied["fill_counts"] == committed["tftacademy_ssot"]["fill_counts"]
    for got, want in zip(rebuilt["decks"], committed["decks"]):
        assert got["id"] == want["id"]
        for key in ("team_code", "team_code_status", "team_code_set") + FIELDS:
            assert got[key] == want[key], (got["id"], key)
    assert rebuilt["tftacademy_ssot"] == committed["tftacademy_ssot"]

    # 3) 실제 --write 경로를 임시 데이터 폴더에서 끝까지 실행 — 저장된 meta.json 도 보존 상태다.
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        data = tmp / "data"
        (data / "sources").mkdir(parents=True)
        for f in (ROOT / "data" / "tft" / "sources").glob("*.json"):
            shutil.copy2(f, data / "sources" / f.name)
        (data / "meta.json").write_text(json.dumps(committed, ensure_ascii=False, indent=2), encoding="utf-8")
        old = (sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH)
        try:
            sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH = (
                data, data / "meta.json", data / "sources", tmp / "tool-pages.json")
            args = argparse.Namespace(write=True, update_hub=False, offline=True, json=True, check=False,
                                      with_hub=False, audit_links=False, as_of=None, map=None)
            with contextlib.redirect_stdout(io.StringIO()):  # cmd_sync 요약 출력은 테스트 로그에 남기지 않는다
                assert sync.cmd_sync(args) == 0
        finally:
            sync.DATA_DIR, sync.META_PATH, sync.SOURCES_DIR, sync.TOOL_PAGES_PATH = old
        written = json.loads((data / "meta.json").read_text(encoding="utf-8"))
        assert len(written["decks"]) == 11
        assert written["tftacademy_ssot"] == committed["tftacademy_ssot"]
        for got, want in zip(written["decks"], committed["decks"]):
            for key in ("team_code", "team_code_status", "team_code_set") + FIELDS:
                assert got[key] == want[key], (got["id"], key)

    # 4) CLI 드라이런 요약 JSON 에도 ssot_applied 가 실린다(배선 증거).
    res = subprocess.run([sys.executable, "scripts/sync_tft_meta.py", "--offline", "--json"],
                         cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    summary = json.loads(res.stdout)
    assert summary["ssot_applied"]["team_code_verified"] == 11
    assert summary["ssot_applied"]["fill_counts"] == committed["tftacademy_ssot"]["fill_counts"]


def main() -> None:
    test_schema_all_11_decks_have_9_fields_and_team_code_fields()
    test_team_code_snapshot_trust_anchors()
    test_all_11_team_codes_verified_and_match_independent_recompute()
    test_generator_never_fabricates_codes()
    test_9_fields_equal_recompute_and_every_string_traces_to_hub()
    test_item_alternatives_only_from_hub_item_alt()
    test_cli_check_scripts_pass()
    test_overlay_bundles_check_and_under_50kb()
    test_contract_doc_covers_schema_and_rules()
    test_sync_tft_meta_reapplies_257a_ssot_preservation_guard()
    print("257a ok")


if __name__ == "__main__":
    main()
