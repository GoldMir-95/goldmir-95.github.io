"""167-A — 멀티 게임 허브(포켓몬·아크 레이더스·6대 가챠/재화) SSOT 정합성 테스트.

    python3 -m pytest tests/167a/ -q

오프라인(네트워크 없음). 저장소 안의 SSOT 와 허브 인라인 데이터·계산기 문서 블록만 대조한다.
  1. scripts/validate_subhub_data.py --check CLI (전체 게이트)
  2. 포켓몬 18타입 방어 상성 18×18 · 이중 타입 수학 무결성 (4.0/2.0/1.0/0.5/0.25/0.0)
  3. 포켓몬 싱글 TOP 10 필드 정규화 · 미확인 수치 null 규칙
  4. 아크 레이더스 v3 무기 DPS·탄창 딜·관통력·사거리 + 위키 교차검증 충돌 기록
  5. 아크 3대 맵(Dam·Spaceport·Buried City) 리소스·좌표/핵심 구역/추출 지점 스키마 무결성
  6. 6대 가챠/재화 계산기 천장 횟수·소프트 피티 시작점·1회 재화 단가·출처 URL 유효성
"""
from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import validate_subhub_data as vsd  # noqa: E402
import tool_content as tc  # noqa: E402


# --------------------------------------------------------------------------- #
# 로더
# --------------------------------------------------------------------------- #
def _load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _hub_json(hub: str, block_id: str) -> dict:
    html = (ROOT / "site" / "extra" / hub / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script id="' + re.escape(block_id) + r'" type="application/json">(.*?)</script>',
                  html, re.S)
    assert m, (hub, block_id)
    return json.loads(m.group(1))


def _doc_block(rel: str, tool_id: str, prefix: str):
    text = (ROOT / rel).read_text(encoding="utf-8")
    return tc.extract_doc_blocks(text, tool_id, tool_id, prefix=prefix, doc_name=rel)


@pytest.fixture(scope="module")
def chart_doc():
    return _load("data/games/pokemon/type-chart.json")


@pytest.fixture(scope="module")
def top10_doc():
    return _load("data/games/pokemon/singles-top10.json")


@pytest.fixture(scope="module")
def arc_doc():
    return _load("data/games/arc-raiders/weapons-loadouts-maps-v3.json")


@pytest.fixture(scope="module")
def gacha_doc():
    return _load("tests/167a/gacha_constants_ssot.json")


@pytest.fixture(scope="module")
def pkm_hub():
    return _hub_json("pokemon", "pkm-data")


@pytest.fixture(scope="module")
def arc_hub():
    return _hub_json("arc-raiders", "arc-data")


# --------------------------------------------------------------------------- #
# 1. 검증기 CLI 전체 게이트
# --------------------------------------------------------------------------- #
def test_validator_cli_passes():
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_subhub_data.py"), "--check", "--json"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert run.returncode == 0, run.stderr[-800:] + run.stdout[-800:]
    report = json.loads(run.stdout)
    assert report["ok"] is True
    assert report["summary"]["errors"] == 0 and report["summary"]["warnings"] == 0
    assert report["summary"]["checks"] > 1500
    assert set(report["sections"]) == {"pokemon_type_chart", "pokemon_singles_top10",
                                       "arc_raiders_v3", "gacha_calculators"}
    assert report["sections"]["pokemon_type_chart"]["canonical_diff"] == 0
    assert report["sections"]["pokemon_type_chart"]["hub_diff"] == 0
    assert report["sections"]["gacha_calculators"]["url_status_ok"] == report["sections"]["gacha_calculators"]["url_total"]


def test_validator_cli_text_mode_ok():
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "validate_subhub_data.py"), "--check"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert run.returncode == 0, run.stdout[-500:]
    assert "[167-A validate_subhub_data] OK" in run.stdout


# --------------------------------------------------------------------------- #
# 2. 포켓몬 18타입 방어 상성 매트릭스
# --------------------------------------------------------------------------- #
def test_pokemon_type_chart_18x18_complete_and_canonical(chart_doc):
    types = [t["ko"] for t in chart_doc["types"]]
    assert types == vsd.TYPES and len(types) == 18 and len(set(types)) == 18
    assert [t["en"] for t in chart_doc["types"]] == vsd.TYPE_EN
    assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", t["color"]) for t in chart_doc["types"])
    assert chart_doc["orientation"]["rows"] == "defender"
    assert chart_doc["orientation"]["cols"] == "attacker"
    assert chart_doc["single_type_scale"] == [0.0, 0.5, 1.0, 2.0]
    assert chart_doc["multiplier_scale"] == [0.0, 0.25, 0.5, 1.0, 2.0, 4.0]

    chart = chart_doc["chart"]
    assert list(chart) == vsd.TYPES
    cells = 0
    diff = []
    for d in vsd.TYPES:
        assert set(chart[d]) == set(vsd.TYPES), d
        for a in vsd.TYPES:
            cells += 1
            v = chart[d][a]
            assert v in vsd.ALLOWED_SINGLE, (d, a, v)
            want = vsd.CANONICAL_DEFENSIVE.get(d, {}).get(a, 1.0)
            if abs(float(v) - want) > 1e-9:
                diff.append((d, a, v, want))
    assert cells == 324 and diff == []
    assert chart_doc["stats"]["cells"] == 324


def test_pokemon_type_chart_matches_hub(chart_doc, pkm_hub):
    hub_chart = pkm_hub["chart"]
    for d in vsd.TYPES:
        for a in vsd.TYPES:
            assert abs(float(hub_chart[d][a]) - float(chart_doc["chart"][d][a])) < 1e-9, (d, a)
    # 허브 타입 목록·색이 SSOT 와 같다
    assert [t["ko"] for t in pkm_hub["types"]] == [t["ko"] for t in chart_doc["types"]]
    assert [t["color"] for t in pkm_hub["types"]] == [t["color"] for t in chart_doc["types"]]


def test_pokemon_dual_type_math_integrity(chart_doc):
    chart = chart_doc["chart"]
    seen = {}
    bad = []
    for i, t1 in enumerate(vsd.TYPES):
        for t2 in vsd.TYPES[i:]:
            for a in vsd.TYPES:
                v = round(chart[t1][a] * (chart[t2][a] if t2 != t1 else 1.0), 4)
                if v not in vsd.ALLOWED_DUAL:
                    bad.append((t1, t2, a, v))
                seen[v] = seen.get(v, 0) + 1
    assert bad == []
    assert sum(seen.values()) == 171 * 18 == 3078
    assert set(seen) == vsd.ALLOWED_DUAL
    # 4배 약점: 드래곤×땅 ← 얼음 / 불꽃×강철 ← 땅 · 0.25배: 불꽃×강철 ← 풀
    assert chart["드래곤"]["얼음"] * chart["땅"]["얼음"] == 4.0
    assert chart["불꽃"]["땅"] * chart["강철"]["땅"] == 4.0
    assert chart["불꽃"]["풀"] * chart["강철"]["풀"] == 0.25
    # 무효(0배) 8쌍
    zeros = {(d, a) for d in vsd.TYPES for a in vsd.TYPES if chart[d][a] == 0.0}
    assert len(zeros) == 8
    st = chart_doc["stats"]
    assert st["dual_type_combos"] == 171 and st["dual_cells"] == 3078
    assert st["dual_cell_counts"] == {str(k): v for k, v in sorted(seen.items())}
    assert st["combos_with_4x_weakness"] == 53
    assert st["single_cell_counts"] == {"0.0": 8, "0.5": 61, "1.0": 204, "2.0": 51}


def test_pokemon_chart_tamper_is_detected(tmp_path):
    """정본 표를 한 칸 틀리게 바꾸면 검증기가 오류를 내야 한다."""
    (tmp_path / "data" / "games" / "pokemon").mkdir(parents=True)
    (tmp_path / "site" / "extra" / "pokemon").mkdir(parents=True)
    doc = _load("data/games/pokemon/type-chart.json")
    doc["chart"]["노말"]["격투"] = 1.0  # 정본은 2.0
    (tmp_path / "data" / "games" / "pokemon" / "type-chart.json").write_text(
        json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    shutil.copy(ROOT / "site" / "extra" / "pokemon" / "index.html",
                tmp_path / "site" / "extra" / "pokemon" / "index.html")
    ck = vsd.Checker()
    vsd.validate_pokemon_type_chart(tmp_path, ck)
    assert any("공식 타입표 대조 오류" in e for e in ck.errors), ck.errors


# --------------------------------------------------------------------------- #
# 3. 포켓몬 싱글 TOP 10 정규화
# --------------------------------------------------------------------------- #
def test_pokemon_singles_top10_normalized(top10_doc, pkm_hub):
    meta = pkm_hub["meta"]
    assert (top10_doc["season"], top10_doc["regulation"], top10_doc["regulation_period"]) == (
        meta["season"], meta["reg"], meta["regPeriod"])
    assert top10_doc["ranking_basis"]["official_updated_at"] == meta["official"]
    assert top10_doc["external_verification"]["api"] == "PokeAPI"
    assert top10_doc["external_verification"]["verified_at"] == "2026-12-27"

    mons = {m["k"]: m for m in pkm_hub["mons"]}
    top = top10_doc["top10"]
    assert len(top) == 10
    assert [t["rank"] for t in top] == list(range(1, 11))
    assert [t["key"] for t in top] == pkm_hub["singles"][:10]
    assert [t["key"] for t in top] == ["primarina", "garchomp", "golisopod", "heatran", "salamence",
                                       "latios", "meowscarada", "rillaboom", "dragonite", "hippowdon"]
    stat_keys = ["hp", "attack", "defense", "sp_attack", "sp_defense", "speed"]
    for e in top:
        m = mons[e["key"]]
        assert e["dex_id"] == m["id"] and e["en"] == m["en"] and e["ko"] == m["ko"]
        assert e["types"] == m["t"] and set(e["types"]) <= set(vsd.TYPES)
        assert e["base_stats"] == dict(zip(stat_keys, m["s"]))
        assert e["base_stat_total"] == sum(m["s"])
        assert e["role"] == m["role"] and e["role_status"] == "editorial"
        assert e["ability"] == vsd.split_name_pct(m["ab"])
        assert e["nature"] == vsd.split_name_pct(m["nat"])
        assert e["recommended_moves"] == vsd.split_pairs(m["mv"])
        assert e["recommended_items"] == vsd.split_pairs(m["it"])
        assert e["defensive_profile"] == vsd.defensive_profile(top10_doc_chart(), m["t"])
        for k in ("dex_id", "en_ko", "types", "base_stats"):
            assert e["verification"][k] == "verified_external"
        assert e["verification"]["defensive_profile"] == "derived_from_type_chart"
    # 대표 방어 프로필 — 한카리아스(드래곤·땅) 4배 얼음 / 히드런(불꽃·강철) 4배 땅 · 무효 독
    garchomp = top[1]
    assert garchomp["defensive_profile"]["weak_4x"] == ["얼음"]
    assert garchomp["defensive_profile"]["immune"] == ["전기"]
    heatran = top[3]
    assert heatran["defensive_profile"]["weak_4x"] == ["땅"]
    assert heatran["defensive_profile"]["immune"] == ["독"]
    assert sorted(heatran["defensive_profile"]["resist_0_25x"]) == sorted(["강철", "벌레", "얼음", "페어리", "풀"])


def top10_doc_chart():
    return _load("data/games/pokemon/type-chart.json")["chart"]


def test_pokemon_top10_null_rule_no_fabrication(top10_doc, pkm_hub):
    """미확인 수치는 null + null_fields 기록 · hub_snapshot 수치는 허브 값 그대로."""
    mons = {m["k"]: m for m in pkm_hub["mons"]}
    null_count = 0
    for e in top10_doc["top10"]:
        m = mons[e["key"]]
        nf = set(e["null_fields"])
        null_count += len(nf)
        # 허브에 없는 값은 반드시 null
        if "ev" not in m:
            assert e["ev_spread"] is None and "ev_spread" in nf
            assert e["verification"]["ev_spread"] == "unverified"
        else:
            assert e["ev_spread"] == vsd.split_ev(m["ev"]) and "ev_spread" not in nf
        if not m.get("dab"):
            assert e["doubles"]["ability"] is None and "doubles.ability" in nf
        if not m.get("dmv"):
            assert e["doubles"]["recommended_moves"] is None and "doubles.recommended_moves" in nf
        if not m.get("dit"):
            assert e["doubles"]["recommended_items"] is None and "doubles.recommended_items" in nf
        if m.get("dr") is None:
            assert e["doubles"]["community_rank"] is None and "doubles.community_rank" in nf
        if m.get("dp") is None:
            assert e["doubles"]["community_pick_pct"] is None and "doubles.community_pick_pct" in nf
        # 허브에 있는 값은 숫자 (문자열 % 그대로 남기지 않음)
        assert isinstance(e["ability"]["usage_pct"], float)
        assert all(isinstance(x["usage_pct"], float) for x in e["recommended_moves"])
        assert all(isinstance(x["usage_pct"], float) for x in e["recommended_items"])
    assert top10_doc["summary"]["null_or_partial_fields"] == null_count == 45
    # primarina 만 ev·doubles 풀세트
    assert top10_doc["top10"][0]["null_fields"] == []
    assert top10_doc["top10"][2]["null_fields"]  # golisopod — 더블 데이터 대부분 없음


# --------------------------------------------------------------------------- #
# 4. 아크 레이더스 v3 — 무기 DPS·탄창 딜·관통력·사거리
# --------------------------------------------------------------------------- #
def test_arc_v3_weapon_numbers_and_derived(arc_doc, arc_hub):
    hub_w = {w["n"]: w for w in arc_hub["weapons"]}
    weapons = arc_doc["weapons"]
    assert [w["name"] for w in weapons] == [w["n"] for w in arc_hub["weapons"]]
    assert len(weapons) == 26
    for w in weapons:
        hw = hub_w[w["name"]]
        d, r, m, h = w["dmg"], w["rpm"], w["mag"], w["head"]
        assert d == vsd.first_num(hw["dmg"]) and r == vsd.first_num(hw["rpm"])
        assert m == vsd.first_num(hw["mag"]) and h == vsd.first_num(hw["head"])
        assert w["range"] == hw.get("range")
        assert w["derived"]["cycle_dps"] == round(d * r / 60, 1)
        assert w["derived"]["mag_damage"] == round(d * m, 1)
        assert w["derived"]["head_cycle_dps"] == round(h * r / 60, 1)
        # 관통력 — 탄약 코드별 pen·armor 매핑
        pen = w["penetration"]
        am = arc_doc["ammo_table"][w["ammo"]]
        assert pen["pen_label"] == am["pen"] and pen["armor"] == am["armor"]
        assert pen["armor_label"] == am["armor_label"]
        assert pen["wiki_pen"] and isinstance(pen["wiki_pen_multiplier"], (int, float))
    # 대표값 고정 — Kettle · Dolabra · Equalizer
    kettle = next(w for w in weapons if w["name"] == "Kettle")
    assert (kettle["dmg"], kettle["rpm"], kettle["mag"], kettle["head"], kettle["range"]) == (8.5, 450.0, 20, 21.25, 42.8)
    assert (kettle["derived"]["cycle_dps"], kettle["derived"]["mag_damage"], kettle["derived"]["head_cycle_dps"]) == (63.8, 170.0, 159.4)
    assert kettle["penetration"]["pen_label"] == "매우 약함" and kettle["penetration"]["armor"] == "lo"
    assert kettle["penetration"]["wiki_pen"] == "Very Weak (0.2x)"
    assert kettle["status"] == "verified"
    dolabra = next(w for w in weapons if w["name"] == "Dolabra")
    assert dolabra["range"] is None and dolabra["range_dual"]["hip"] == 20.0 and dolabra["range_dual"]["ads"] == 100.0
    assert "arcraiders.wiki" in dolabra["range_dual"]["source_url"] and dolabra["range_dual"]["verified_at"] == "2026-12-27"
    assert [w["name"] for w in weapons if w["range"] is None] == ["Dolabra"]
    # 탄약 6종 · 관통 등급 매핑
    assert set(arc_doc["ammo_table"]) == {"light", "shotgun", "medium", "heavy", "energy", "launcher"}
    assert arc_doc["ammo_table"]["light"]["pen"] == "매우 약함"
    assert arc_doc["ammo_table"]["energy"]["pen"] == "강함+"
    assert arc_doc["ammo_table"]["launcher"]["pen"] == "매우 강함"


def test_arc_v3_wiki_crosscheck_conflicts_recorded(arc_doc):
    cs = arc_doc["crosscheck_summary"]
    assert cs["weapons"] == 26 and cs["field_total"] == 156 and sum(cs["field_counts"].values()) == 156
    assert cs["field_counts"] == {"match": 136, "annotated_match": 7, "numeric_conflict": 4,
                                  "unit_mismatch_candidate": 5, "verified_reference_only": 1, "wiki_missing": 3}
    conflicts = {(c["weapon"], c["field"]): c for c in cs["conflicts"]}
    assert len(conflicts) == 9
    # 사거리 수치 충돌 — Bettina 51.3(허브) vs 52.3(위키) · 허브 값 유지
    bet = conflicts[("Bettina", "range")]
    assert bet["hub"] == 51.3 and bet["wiki"] == 52.3 and bet["classification"] == "numeric_conflict"
    # RPM 수치 충돌(위키에 RPM 단위 있음) — Hairpin · Venator · Torrente
    for name, hub_v, wiki_v in (("Hairpin", 54.0, 55), ("Venator", 228.0, 225), ("Torrente", 800.0, 808)):
        c = conflicts[(name, "rpm")]
        assert c["hub"] == hub_v and wiki_v in c["wiki_numbers"] and c["classification"] == "numeric_conflict"
    # 위키에 RPM 단위가 없어 단위 대조가 필요한 5종
    unit_cand = {c["weapon"] for c in cs["conflicts"] if c["classification"] == "unit_mismatch_candidate"}
    assert unit_cand == {"Arpeggio", "Ferro", "Aphelion", "Jupiter", "Equalizer"}
    # 위키에 없는 필드는 unverified_fields 로 기록 (Rascal·Hullcracker head · Equalizer range)
    w = {x["name"]: x for x in arc_doc["weapons"]}
    assert w["Rascal"]["unverified_fields"] == ["head"] and w["Hullcracker"]["unverified_fields"] == ["head"]
    assert w["Equalizer"]["unverified_fields"] == ["range"]
    # status 계산 일관성
    conflict_weapons = {c["weapon"] for c in cs["conflicts"]}
    assert conflict_weapons == {x["name"] for x in arc_doc["weapons"] if x["status"] == "verified_with_conflict"}
    assert {x["name"] for x in arc_doc["weapons"] if x["status"] == "verified_partial"} == {"Rascal", "Hullcracker", "Dolabra"}
    assert arc_doc["summary"]["weapons_verified_no_conflict"] == 14
    assert arc_doc["summary"]["weapons_verified_with_conflict"] == 9
    assert arc_doc["summary"]["weapons_verified_partial"] == 3
    assert arc_doc["summary"]["conflict_count"] == 9


# --------------------------------------------------------------------------- #
# 5. 아크 레이더스 v3 — 3대 맵 리소스·좌표 스키마
# --------------------------------------------------------------------------- #
def test_arc_v3_focus_maps_and_resources(arc_doc, arc_hub):
    assert arc_doc["focus_maps"] == ["dam-battlegrounds", "spaceport", "buried-city"]
    maps = {m["id"]: m for m in arc_doc["maps"]}
    assert len(maps) == 7
    assert [m["id"] for m in arc_doc["maps"] if m["focus_map"]] == ["dam-battlegrounds", "buried-city", "spaceport"]
    hub_maps = {m["n"]: m for m in arc_hub["maps"]}
    images = vsd.load_arc_images(ROOT)
    assert set(images["maps"]) == {"dam_battlegrounds", "buried_city", "spaceport", "the_blue_gate",
                                   "riven_tides", "stella_montis", "pendola_pass"}
    for mid in ("dam-battlegrounds", "spaceport", "buried-city"):
        m = maps[mid]
        hm = hub_maps[m["name"]]
        assert m["ko"] == hm["ko"] and m["unlock_after_rounds"] == hm["rounds"] and m["duration"] == hm["dur"]
        ir = m["image_resource"]
        assert ir["present"] is True and ir["key"] in images["maps"]
        raw = base64.b64decode(images["maps"][ir["key"]].split(",", 1)[1])
        assert ir["decoded_bytes"] == len(raw) and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
        w_, h_ = vsd.webp_dims(raw)
        assert (ir["decoded_width"], ir["decoded_height"]) == (w_, h_) and (w_, h_) == (480, 274 if mid != "spaceport" else 267)
        assert ir["display_width"] == 480 and ir["display_height"] == 270
        assert m["landmark_mark"]["color"].startswith("#") and m["landmark_mark"]["svg_path"]
    # 3대 맵 모두 좌표·핵심 구역·추출 지점 = null + unverified (날조 0)
    for m in arc_doc["maps"]:
        assert m["coordinates"] is None and m["coordinates_status"] == "unverified"
        assert m["key_zones"] is None and m["key_zones_status"] == "unverified"
        assert m["extraction_points"] is None and m["extraction_points_status"] == "unverified"
    assert arc_doc["summary"]["maps_with_coordinates"] == 0
    assert arc_doc["summary"]["maps_with_key_zones"] == 0
    assert arc_doc["summary"]["maps_with_extraction_points"] == 0
    assert arc_doc["summary"]["maps_with_verified_image_resource"] == 7


def test_arc_v3_map_schema_validator_positive_and_negative(arc_doc):
    schema = arc_doc["map_coordinate_schema"]
    good_zone = [{"id": "z1", "name": "테스트 구역", "kind": "zone", "status": "unverified", "coordinates": None}]
    assert vsd.map_overlay_errors("key_zones", None, schema) == []
    assert vsd.map_overlay_errors("key_zones", good_zone, schema) == []
    good_verified = [{
        "id": "ex1", "name": "추출 지점", "kind": "extraction", "status": "verified",
        "coordinates": {"x": 0.42, "y": 0.73},
        "source_url": "https://arcraiders.wiki/wiki/Example", "verified_at": "2026-12-27",
    }]
    assert vsd.map_overlay_errors("extraction_points", good_verified, schema) == []

    # negative 1: x 범위 밖
    bad = [dict(good_verified[0], coordinates={"x": 1.2, "y": 0.5})]
    assert any("0~1" in e for e in vsd.map_overlay_errors("extraction_points", bad, schema))
    # negative 2: verified 인데 source_url 없음
    bad = [dict(good_verified[0], source_url=None)]
    assert any("source_url" in e for e in vsd.map_overlay_errors("extraction_points", bad, schema))
    # negative 3: unverified 인데 좌표 수치가 있음
    bad = [dict(good_zone[0], coordinates={"x": 0.1, "y": 0.2})]
    assert any("null 이 아님" in e for e in vsd.map_overlay_errors("key_zones", bad, schema))
    # negative 4: id 중복
    dup = good_zone + [dict(good_zone[0])]
    assert any("중복" in e for e in vsd.map_overlay_errors("key_zones", dup, schema))
    # negative 5: 알 수 없는 kind · 알 수 없는 키
    bad = [dict(good_zone[0], kind="dungeon")]
    assert any("enum" in e for e in vsd.map_overlay_errors("key_zones", bad, schema))
    bad = [dict(good_zone[0], mystery=1)]
    assert any("알 수 없는 키" in e for e in vsd.map_overlay_errors("key_zones", bad, schema))
    # negative 6: 필수 키 누락
    bad = [{"id": "z2", "name": "x", "status": "unverified", "coordinates": None}]
    assert any("필수 키 'kind'" in e for e in vsd.map_overlay_errors("key_zones", bad, schema))

    # v3 실제 맵 7종은 모두 스키마 통과
    for m in arc_doc["maps"]:
        assert vsd.map_entry_overlay_errors(m, schema) == [], m["id"]
    # unverified 상태인데 key_zones 를 채우면 오류
    broken = dict(arc_doc["maps"][0], key_zones=good_zone)
    assert any("null 이 아님" in e for e in vsd.map_entry_overlay_errors(broken, schema))


# --------------------------------------------------------------------------- #
# 6. 6대 가챠/재화 계산기 상수 SSOT
# --------------------------------------------------------------------------- #
def test_gacha_ssot_six_calculators_shape(gacha_doc):
    assert gacha_doc["calculator_count"] == 6
    ids = [c["id"] for c in gacha_doc["calculators"]]
    assert ids == ["silver-palace-pity", "genshin-pity-calculator", "starrail-warp-calculator",
                   "wuwa-convene-calculator", "maplestory-starforce-calculator",
                   "maplestory-boss-crystal-calculator"]
    for c in gacha_doc["calculators"]:
        assert c["kind"] in ("pity", "currency")
        assert c["sources"] and c["source_refs"]
        for s in c["sources"]:
            assert vsd.is_valid_https(s["url"]), s["url"]
            assert s["http_status_2026_12_27"] in (200, 403), (c["id"], s["url"])
    assert gacha_doc["url_check"]["total"] == 37
    assert gacha_doc["url_check"]["status_counts"] == {"200": 26, "403": 11}


def test_gacha_pity_constants(gacha_doc):
    by = {c["id"]: c for c in gacha_doc["calculators"]}
    # 천장 횟수
    assert by["silver-palace-pity"]["hard_pity_by_banner"] == {"limited": 100, "standard": 80, "motive": 80, "beginner": 50}
    assert by["genshin-pity-calculator"]["hard_pity_by_banner"] == {"character_event": 90, "weapon_event": 80,
                                                                    "standard": 90, "four_star": 10}
    assert by["starrail-warp-calculator"]["hard_pity_by_banner"] == {"character_event": 90, "light_cone_event": 80,
                                                                     "standard": 90, "departure": 50, "four_star": 10}
    assert by["wuwa-convene-calculator"]["hard_pity"] == 80
    # 소프트 피티 시작점
    assert by["silver-palace-pity"]["soft_pity_start"] is None
    assert by["silver-palace-pity"]["soft_pity_status"] == "unverified"
    assert by["genshin-pity-calculator"]["soft_pity_start"] == 74
    assert by["genshin-pity-calculator"]["soft_pity_by_banner"] == {"character_event": 74, "weapon_event": 63}
    assert by["starrail-warp-calculator"]["soft_pity_start"] == 74
    assert by["starrail-warp-calculator"]["soft_pity_by_banner"] == {"character_event": 74, "light_cone_event": 66}
    assert by["wuwa-convene-calculator"]["soft_pity_start"] == 66
    for cid in ("genshin-pity-calculator", "starrail-warp-calculator", "wuwa-convene-calculator"):
        assert by[cid]["soft_pity_official"] is False and by[cid]["soft_pity_status"] == "estimate"
    # 1회 뽑기 재화 단가
    for cid in ("silver-palace-pity", "genshin-pity-calculator", "starrail-warp-calculator", "wuwa-convene-calculator"):
        assert by[cid]["per_pull_cost"] == 160
    assert by["genshin-pity-calculator"]["per_pull_cost_official"] is False
    assert by["starrail-warp-calculator"]["per_pull_cost_official"] is False
    assert by["wuwa-convene-calculator"]["per_pull_cost_official"] is False
    # 재화 계산기 2종은 가챠 아님 — 추정 수치 0
    for cid in ("maplestory-starforce-calculator", "maplestory-boss-crystal-calculator"):
        c = by[cid]
        assert c["hard_pity"] is None and c["soft_pity_start"] is None and c["per_pull_cost"] is None
        assert c["soft_pity_status"] == "not_applicable"
    # 확률 상수
    assert by["genshin-pity-calculator"]["constants"]["five_star_base_rate_pct"] == 0.6
    assert by["genshin-pity-calculator"]["constants"]["five_star_consolidated_rate_pct"] == 1.6
    assert by["starrail-warp-calculator"]["constants"]["light_cone_5star_base_rate_pct"] == 0.8
    assert by["wuwa-convene-calculator"]["constants"]["five_star_base_rate_pct"] == 0.8
    assert by["silver-palace-pity"]["constants"]["five_star_base_rate_pct"] == 0.8
    assert by["silver-palace-pity"]["constants"]["five_star_featured_rate_pct"] == 0.4


def test_gacha_constants_match_docs_and_hub(gacha_doc):
    by = {c["id"]: c for c in gacha_doc["calculators"]}
    gi, _ = _doc_block("docs/101a-next-seo-data.md", "genshin-pity-calculator", "101A")
    sr, _ = _doc_block("docs/101a-next-seo-data.md", "starrail-warp-calculator", "101A")
    wu, _ = _doc_block("docs/105b-starforce-convene-data.md", "wuwa-convene-calculator", "102A")
    sf, _ = _doc_block("docs/105b-starforce-convene-data.md", "maplestory-starforce-calculator", "102A")
    bc, _ = _doc_block("docs/099a-next-seo-data.md", "maplestory-boss-crystal-calculator", "099A")

    assert by["genshin-pity-calculator"]["hard_pity_by_banner"] == gi["data_meta"]["hard_pity"]
    assert by["genshin-pity-calculator"]["soft_pity_start"] == gi["facts"]["soft_pity_character_start"]["value"]
    assert by["genshin-pity-calculator"]["per_pull_cost"] == gi["data_meta"]["primogems_per_wish"]
    assert by["starrail-warp-calculator"]["hard_pity_by_banner"] == sr["data_meta"]["hard_pity"]
    assert by["starrail-warp-calculator"]["soft_pity_by_banner"] == {
        "character_event": sr["soft_pity_model"]["character_event"]["soft_start"],
        "light_cone_event": sr["soft_pity_model"]["light_cone_event"]["soft_start"]}
    assert by["wuwa-convene-calculator"]["hard_pity"] == wu["facts"]["five_star_hard_pity"]["value"]
    assert by["wuwa-convene-calculator"]["soft_pity_start"] == wu["facts"]["soft_pity_start_around_66"]["value"]
    assert by["maplestory-starforce-calculator"]["constants"]["starforce_table_stars"] == [r["from"] for r in sf["starforce_table"]]
    assert by["maplestory-starforce-calculator"]["constants"]["cost_divisors"] == sf["cost_divisors"]
    assert by["maplestory-boss-crystal-calculator"]["constants"]["boss_total"] == bc["data_meta"]["boss_total"] == 56
    assert by["maplestory-boss-crystal-calculator"]["constants"]["weekly_counted_top"] == 12
    # 실버 팰리스 — 허브·facts·가이드
    facts = _load("data/game-data/silver-palace/facts.json")
    assert by["silver-palace-pity"]["hard_pity_by_banner"] == {
        "limited": facts["pity"]["limited"], "standard": facts["pity"]["standard"],
        "motive": facts["pity"]["motive"], "beginner": facts["pity"]["beginner"]}
    assert by["silver-palace-pity"]["per_pull_cost"] == facts["pity"]["cost"] == 160
    guide = _load("data/guides/silver-palace-gacha-pity-system-guide.json")
    assert {s["url"] for s in by["silver-palace-pity"]["sources"]} == {s["url"] for s in guide["sources"]}


def test_gacha_source_urls_valid_and_checked(gacha_doc):
    seen = set()
    for c in gacha_doc["calculators"]:
        for s in c["sources"]:
            u = s["url"]
            seen.add(u)
            p = urlparse(u)
            assert p.scheme == "https" and p.netloc and "." in p.netloc, u
            assert not any(ch.isspace() for ch in u) and "{{" not in u, u
            assert s["http_status_2026_12_27"] in (200, 403), u
            # 200 은 실제 응답 · 403 은 봇 차단 — 404/5xx 없음
            assert s["http_status_2026_12_27"] != 404
    assert len(seen) == 37
    # 공식·주요 도메인 포함
    hosts = {urlparse(u).netloc for u in seen}
    for need in ("genshin.hoyoverse.com", "hsr.hoyoverse.com", "wutheringwaves.kurogames.com",
                 "maplestory.nexon.com", "silverpalace.elementagames.com", "support.hoyoverse.com"):
        assert need in hosts, need
    # 403 11건은 전부 봇 차단 도메인
    blocked = {u for c in gacha_doc["calculators"] for s in c["sources"]
               if s["http_status_2026_12_27"] == 403 for u in [s["url"]]}
    assert len(blocked) == 11
    assert all(any(d in u for d in ("namu.wiki", "fandom.com", "support.hoyoverse.com",
                                    "wikiwiki.jp", "allthings.how")) for u in blocked)


def test_gacha_no_unverified_number_as_fact(gacha_doc):
    """unverified/estimate/null 항목은 수치를 지어내지 않았는지 확인."""
    by = {c["id"]: c for c in gacha_doc["calculators"]}
    # 실버 팰리스 소프트 피티 — 저장소에 언급 없음 → null
    assert by["silver-palace-pity"]["soft_pity_start"] is None
    assert "없음" in by["silver-palace-pity"]["soft_pity_note"]
    # 소프트 피티 추정치는 official:false 표시
    for cid in ("genshin-pity-calculator", "starrail-warp-calculator", "wuwa-convene-calculator"):
        assert by[cid]["soft_pity_official"] is False
    # 재화 계산기의 뽑기 단위 수치는 null
    assert by["maplestory-starforce-calculator"]["per_pull_cost"] is None
    assert by["maplestory-boss-crystal-calculator"]["hard_pity"] is None
