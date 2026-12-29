#!/usr/bin/env python3
"""217-A 회귀 테스트 — ARC Raiders 실데이터 SSOT(2.12.0 · ARC1 0오류 · 스킬 48노드 · 맵별 추출 가이드 7/7).

    python3 -m pytest tests/217a/ -q

검증 층
  1) `loadout-compare-v2.json` — maps[].ko 7/7 공식명(허브 일치) · ko_audit 정합 · 2.12.0 · latest_patch 기록.
  2) `arc-raiders-v2.schema.json` — $defs.weapon.ko 허용 → 허브 #arc-data ARC1 오류 0 · latest_patch URL 2.12.0.
  3) `skill-tree.json` — 3계열 48노드(16/16/16) · 규칙(76포인트 · Expedition 5 · 리셋 2,000 Coin/pt · 큰 노드 10/30/40) ·
     공식 한글명(2026-12-30 공식 한국 페이지) 48노드 verified · 위키 빈칸 max_points 정직 처리.
  4) 맵별 추출 가이드 7/7 — 공식·위키 근거 · 미확인 POI·좌표 null/unverified 유지.
  5) `scripts/build.py` — 스킬 트리 SSOT → dist/arc-raiders/skill-tree.json 정적 복사.
  6) `scripts/tool_content.py` — LoL /lol/aram-augment-tier/ opt-in 소스(data-scores-src · data-live-tier-src) 속성.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import patch_pipeline_check as pp  # noqa: E402

ARC_DIR = ROOT / "data" / "games" / "arc-raiders"
ARC_JSON = ARC_DIR / "loadout-compare-v2.json"
SKILL_JSON = ARC_DIR / "skill-tree.json"
SCHEMA_JSON = ROOT / "data" / "schemas" / "arc-raiders-v2.schema.json"
PIPELINE_JSON = ROOT / "data" / "patch-pipeline.json"
HUB = ROOT / "site" / "extra" / "arc-raiders" / "index.html"
BUILD_SCRIPT = ROOT / "scripts" / "build.py"
TOOL_CONTENT = SCRIPTS / "tool_content.py"
DIST_SKILL = ROOT / "dist" / "arc-raiders" / "skill-tree.json"
DIST_PAGE = ROOT / "dist" / "lol" / "aram-augment-tier" / "index.html"

MAP_KO_OFFICIAL = {
    "Dam Battlegrounds": "댐 전장",
    "Buried City": "파묻힌 도시",
    "Spaceport": "우주기지",
    "The Blue Gate": "블루 게이트",
    "Riven Tides": "갈라진 물결",
    "Stella Montis": "스텔라 몬티스",
    "Pendola Pass": "펜돌라 고개",
}

SKILL_NAMES = {
    "Conditioning": [
        "Used To The Weight", "Three Deep Breaths", "Vigorous Vaulter", "Stubborn Mule", "Vault 'N' Carry",
        "Mule's Gallop", "Back On Your Feet", "Downed But Determined", "Crawl Before You Walk", "Broad Shoulders",
        "Speedy Mule", "Loaded Arms", "Proficient Pryer", "Security Breach", "Weapon Bash", "Bull Rush",
    ],
    "Mobility": [
        "Youthful Lungs", "Sure-Footed Scrambler", "Ready To Roll", "Nimble Climber", "Fight Or Flight",
        "Vault Spring", "Vaults On Vaults On Vaults", "Effortless Roll", "Slip And Slide", "Right Back At It",
        "Off The Wall", "Marathon Runner", "Swift Start", "Sprinting On Fumes", "Wall Run", "In The Flow",
    ],
    "Survival": [
        "In-round Crafting", "Looter's Instincts", "Silent Scavenger", "Sturdy Ankles", "Agile Croucher",
        "Quick Roll", "Minesweeper", "Gentle Pressure", "A Little Extra", "Traveling Tinkerer",
        "Looter's Luck", "Stylish Landing", "Turtle Crawl", "Road Warrior", "Nomadic Crafting", "Field Repair",
    ],
}

MOBILITY_BLANK_MAX = [
    "Effortless Roll", "Slip And Slide", "Right Back At It", "Off The Wall", "Marathon Runner", "Swift Start",
]


def load(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def hub_arc_data() -> dict:
    html = HUB.read_text(encoding="utf-8")
    m = re.search(r'<script[^>]*id="arc-data"[^>]*>(.*?)</script>', html, re.S)
    assert m, "허브 #arc-data 없음"
    return json.loads(m.group(1))


def module_from(path: pathlib.Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================================================================ 1. loadout-compare-v2 · 2.12.0 · ko 동기화
class LoadoutCompare217Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arc = load(ARC_JSON)
        cls.hub = hub_arc_data()

    def test_version_2_12_0_and_latest_patch(self):
        self.assertEqual(self.arc["patch_version"], "2.12.0")
        self.assertEqual(self.arc["patch_checked_at"], "2026-12-29")
        lp = self.arc["latest_patch"]
        self.assertEqual(lp["version"], "2.12.0")
        self.assertEqual(lp["published_at"], "2026-12-29")
        self.assertEqual(lp["source_url"], "https://arcraiders.com/news/store-update-2-12-0")
        # 2.12.0 은 무기/ARC/스킬 수치 변경 없음 기록
        self.assertIs(lp["weapon_balance_changes"], False)
        self.assertIs(lp["arc_balance_changes"], False)
        self.assertIs(lp["skill_changes"], False)
        self.assertTrue(lp["note"])
        # 무기·ARC 수치는 그대로 26/26
        self.assertEqual(len(self.arc["weapons"]), 26)
        self.assertEqual(len(self.arc["arc_enemies"]), 26)
        self.assertEqual([w["name"] for w in self.arc["weapons"]], [w["n"] for w in self.hub["weapons"]])

    def test_maps_ko_official_synced_with_hub_7_of_7(self):
        maps = self.arc["maps"]
        self.assertEqual(len(maps), 7)
        hub_ko = {m["n"]: m["ko"] for m in self.hub["maps"]}
        for m in maps:
            official = MAP_KO_OFFICIAL[m["name"]]
            self.assertEqual(m["ko_official"], official, m["name"])
            self.assertEqual(m["ko"], official, f"maps[].ko 구값 잔존: {m['name']} = {m['ko']}")
            self.assertEqual(m["ko_status"], "verified", m["name"])
            self.assertEqual(m["ko"], hub_ko[m["name"]], m["name"])
        self.assertEqual(sum(1 for m in maps if m["ko"] == m["ko_official"]), 7)

    def test_ko_audit_reconciled(self):
        ka = self.arc["ko_audit"]
        self.assertEqual(ka["random_guesses"], 0)
        self.assertEqual(ka["counts"]["maps"], {"total": 7, "confirmed": 7, "corrected": 0, "unverified": 0})
        self.assertEqual(ka["hub_mismatch"], [])
        self.assertEqual(len(ka["resolved"]), 5)
        self.assertEqual({r["name"] for r in ka["resolved"]},
                         {"Buried City", "Spaceport", "The Blue Gate", "Riven Tides", "Pendola Pass"})
        self.assertEqual(ka["updated_by"], "217-A")
        # 기존 unverified 4건 유지
        unv = self.arc["unverified"]
        self.assertEqual(len(unv), 4)
        fields = {u["field"] for u in unv}
        self.assertEqual(fields, {"maps[].coordinates", "maps[].poi", "skills", "weapons[Dolabra].range"})
        self.assertTrue(all(u["reason"] for u in unv))


# ============================================================================ 2. 스키마 ARC1 0오류
class SchemaArc1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = load(SCHEMA_JSON)
        cls.hub = hub_arc_data()

    def test_weapon_ko_allowed_and_hub_validates(self):
        w = self.schema["$defs"]["weapon"]
        self.assertIn("ko", w["properties"])
        self.assertEqual(w["properties"]["ko"]["type"], "string")
        # ko 는 필수 필드가 아니다(기존 15개 required 유지)
        self.assertNotIn("ko", w["required"])
        errors = pp.validate_schema(self.hub, self.schema)
        self.assertEqual(errors, [], errors[:5])

    def test_latest_patch_url_and_version_text(self):
        xn = self.schema["x-nexa"]
        self.assertEqual(xn["source_urls"]["latest_patch"],
                         "https://arcraiders.com/news/store-update-2-12-0")
        schema_text = json.dumps(self.schema, ensure_ascii=False)
        self.assertIn("2.12.0 · 2026-12-29 기준", schema_text)
        self.assertNotIn("2.11.0 · 2026-12-22 기준", schema_text)
        # 128-A 스키마 계약 유지(신규 $defs 없음)
        self.assertEqual(set(self.schema["$defs"]),
                         {"meta", "range_dual", "weapon", "arc_unit", "poi", "map", "skill"})
        self.assertEqual(xn["version"], "128-A")
        self.assertEqual(xn["skill_tree_ssot"]["path"], "data/games/arc-raiders/skill-tree.json")

    def test_patch_pipeline_check_arc1_zero(self):
        report = pp.audit(
            load(PIPELINE_JSON), self.schema, load(ROOT / "data" / "apps.json"),
            pp.load_hubs(ROOT), pp.parse_as_of("2026-12-29 22:30"),
        )
        arc1 = [f for f in report["findings"] if f["rule"] == "ARC1"]
        self.assertEqual(arc1, [], arc1[:3])
        arc4 = [f for f in report["findings"] if f["rule"] == "ARC4"]
        self.assertEqual(arc4, [])
        id1 = [f for f in report["findings"] if f["rule"] == "ID1" and f.get("game") == "arc-raiders"]
        self.assertEqual(id1, [])
        self.assertEqual(report["arc_metadata"]["schema_errors"], 0)


# ============================================================================ 3. patch-pipeline 2.12.0
class PatchPipeline217Tests(unittest.TestCase):
    def test_registry_arc_2_12_0(self):
        reg = load(PIPELINE_JSON)
        g = reg["games"]["arc-raiders"]
        self.assertEqual(g["version"], "2.12.0")
        self.assertEqual(g["checked_at"], "2026-12-29")
        self.assertEqual(g["source_url"], "https://arcraiders.com/news/store-update-2-12-0")
        self.assertIsNone(g["next_patch_at"])
        self.assertTrue(g["next_patch_note"])
        self.assertEqual(g["stale_after_days"], 14)


# ============================================================================ 4. 스킬 트리 SSOT 48노드
class SkillTree217Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load(SKILL_JSON)

    def test_header_and_counts(self):
        d = self.d
        self.assertEqual(d["schema_version"], "1.0")
        self.assertEqual(d["game"], "arc-raiders")
        self.assertEqual(d["kind"], "arc-skill-tree-ssot")
        self.assertEqual(d["patch_version"], "2.12.0")
        self.assertEqual(d["patch_checked_at"], "2026-12-29")
        self.assertIs(d["editorial"], False)
        self.assertEqual(len(d["trees"]), 3)
        self.assertEqual([t["name"] for t in d["trees"]], ["Conditioning", "Mobility", "Survival"])
        self.assertEqual([t["node_count"] for t in d["trees"]], [16, 16, 16])
        c = d["counts"]
        self.assertEqual(c["trees"], 3)
        self.assertEqual(c["nodes"], 48)
        self.assertEqual(c["by_tree"], {"Conditioning": 16, "Mobility": 16, "Survival": 16})
        self.assertEqual(c["by_node_type"], {"initial": 3, "small": 30, "large": 15})
        self.assertEqual(c["large_nodes"], {"tier1": 6, "tier2": 9})
        self.assertEqual(c["max_points_verified"], 27)
        self.assertEqual(c["max_points_unverified_wiki_blank"], 6)
        self.assertEqual(c["choice_nodes"], 15)
        self.assertEqual(c["ko_verified"], 48)
        self.assertEqual(c["ko_unverified"], 0)

    def test_each_tree_has_16_expected_nodes(self):
        for t in self.d["trees"]:
            self.assertEqual([n["name"] for n in t["nodes"]], SKILL_NAMES[t["name"]], t["name"])
            self.assertEqual(len({n["id"] for n in t["nodes"]}), 16, t["name"])
            for n in t["nodes"]:
                self.assertEqual(n["tree"], t["name"])
                self.assertTrue(n["id"] and re.fullmatch(r"[a-z0-9][a-z0-9-]*", n["id"]), n["id"])
                self.assertTrue(n["description"], n["name"])
                self.assertEqual(n["source_url"], "https://arcraiders.wiki/wiki/Skills")
                self.assertEqual(n["verified_at"], "2026-12-29")

    def test_official_korean_names_verified(self):
        # 219-A: 공식 한국 홈페이지 스킬 트리(https://arcraiders.nexon.com/ko-KR/game/skill) 표기로 48노드·3계열 ko 확정
        ko_url = "https://arcraiders.nexon.com/ko-KR/game/skill"
        tree_kos = {"Conditioning": "단련", "Mobility": "기동성", "Survival": "생존"}
        all_ko = []
        for t in self.d["trees"]:
            self.assertEqual(t["ko"], tree_kos[t["name"]])
            self.assertEqual(t["ko_status"], "verified")
            self.assertEqual(t["ko_source"], ko_url)
            for n in t["nodes"]:
                self.assertTrue(n["ko"], n["name"])
                self.assertEqual(n["ko_status"], "verified", n["name"])
                self.assertEqual(n["ko_source"], ko_url, n["name"])
                all_ko.append(n["ko"])
        self.assertEqual(len(all_ko), 48)
        self.assertEqual(len(set(all_ko)), 48, "한국어 공식명 중복")
        nodes = {n["name"]: n for t in self.d["trees"] for n in t["nodes"]}
        # 공식 페이지 표기 대조 표본(2.0 패치노트 3건 + 2.6.0 로드 워리어 + 대표 노드)
        self.assertEqual(nodes["Used To The Weight"]["ko"], "거뜬한 무게")
        self.assertEqual(nodes["Fight Or Flight"]["ko"], "생존 본능")
        self.assertEqual(nodes["Back On Your Feet"]["ko"], "위기 극복")
        self.assertEqual(nodes["Road Warrior"]["ko"], "로드 워리어")
        self.assertEqual(nodes["Vaults On Vaults On Vaults"]["ko"], "넘고 넘고 뛰어넘고")
        self.assertEqual(nodes["Field Repair"]["ko"], "필드 수리")
        self.assertEqual(nodes["Security Breach"]["ko"], "보안 침해")
        self.assertEqual(nodes["Bull Rush"]["ko"], "맹돌진")

    def test_rules_76_points_expedition_5_reset_2000_and_large_nodes(self):
        r = self.d["rules"]
        sp = r["skill_points"]
        self.assertEqual(sp["per_level_up"], 1)
        self.assertEqual(sp["level_up_total"], 76)
        self.assertEqual(sp["expedition_bonus_per_completion_max"], 5)
        self.assertEqual(r["reset"]["coins_per_point"], 2000)
        self.assertIs(r["reset"]["individual_branch_or_skill_reset"], False)
        ln = r["large_node"]
        self.assertEqual(ln["tier1"], {"unlock_points": 10, "options_total": 2, "max_selectable": 1})
        self.assertEqual(ln["tier2"]["unlock_first_choice_points"], 30)
        self.assertEqual(ln["tier2"]["unlock_second_choice_points"], 40)
        self.assertEqual(ln["tier2"]["options_total"], 3)
        self.assertEqual(ln["tier2"]["max_selectable"], 2)

    def test_large_and_blank_small_nodes_are_honest(self):
        nodes = {n["name"]: n for t in self.d["trees"] for n in t["nodes"]}
        # Mobility 위키 표 빈칸 6개 → max_points null + unverified_wiki_blank
        for name in MOBILITY_BLANK_MAX:
            n = nodes[name]
            self.assertEqual(n["node_type"], "small", name)
            self.assertIsNone(n["max_points"], name)
            self.assertEqual(n["max_points_status"], "unverified_wiki_blank", name)
            self.assertIsNone(n["prereq"], name)
        # 큰 노드 15개: choice_node + tier/해금 포인트
        large = [n for n in nodes.values() if n["node_type"] == "large"]
        self.assertEqual(len(large), 15)
        for n in large:
            self.assertEqual(n["max_points_status"], "choice_node", n["name"])
            self.assertIsNone(n["max_points"], n["name"])
            self.assertIsNotNone(n["large_node"], n["name"])
            self.assertIn(n["option"], (1, 2, 3), n["name"])
        self.assertEqual(nodes["Mule's Gallop"]["large_node"]["tier"], 1)
        self.assertEqual(nodes["Mule's Gallop"]["large_node"]["unlock_points"], [10])
        self.assertEqual(nodes["Security Breach"]["large_node"]["tier"], 2)
        self.assertEqual(nodes["Security Breach"]["large_node"]["unlock_points"], [30, 40])
        self.assertEqual(nodes["Field Repair"]["option"], 3)
        # initial 노드 3개만 prereq [] (verified)
        initial = [n for n in nodes.values() if n["node_type"] == "initial"]
        self.assertEqual(len(initial), 3)
        for n in initial:
            self.assertEqual(n["prereq"], [])
            self.assertEqual(n["prereq_status"], "verified_initial_node")
            self.assertEqual(n["max_points"], 1)

    def test_contract_block_for_218b(self):
        c = self.d["contract"]
        self.assertEqual(c["version"], "1.0")
        self.assertEqual(c["entry"], "trees[].nodes[]")
        for key in ("id", "tree", "name", "ko", "ko_status", "description", "details",
                    "max_points", "max_points_status", "node_type", "option", "large_node",
                    "prereq", "prereq_status", "source_url", "verified_at"):
            self.assertIn(key, c["node_fields"])
        self.assertEqual(c["node_type_enum"], ["initial", "small", "large"])
        self.assertIn("ko_source", c["node_fields"])
        self.assertIn("ko_source", c["tree_fields"])
        # 219-A: ko 는 공식 페이지로 확정 → 남은 unverified 는 Mobility 빈칸 max_points·prereq 2건
        self.assertEqual([u["field"] for u in self.d["unverified"]],
                         ["trees[Mobility].nodes[].max_points", "trees[].nodes[].prereq"])


# ============================================================================ 5. 맵별 추출 가이드 7/7
class ExtractionGuide217Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.arc = load(ARC_JSON)
        cls.maps = {m["name"]: m for m in cls.arc["maps"]}
        cls.common = cls.arc["extraction_guide_common"]

    def test_all_7_maps_have_extraction_guide(self):
        for name, m in self.maps.items():
            g = m.get("extraction_guide")
            self.assertIsInstance(g, dict, name)
            self.assertTrue(g["summary"].strip(), name)
            self.assertEqual(g["verified_at"], "2026-12-29", name)
            self.assertIn(g["status"], ("confirmed", "general_only"), name)
            self.assertTrue(g["sources"], name)
            for s in g["sources"]:
                self.assertTrue(s["url"].startswith("https://"), (name, s["url"]))
            self.assertTrue(g["map_specific"], name)
            self.assertTrue(g["unverified"], name)
            # 미확인 POI·좌표는 null/unverified 유지
            self.assertIsNone(g["poi"], name)
            self.assertEqual(g["poi_status"], "unverified", name)
            self.assertIsNone(g["coordinates"], name)
            self.assertEqual(g["coordinates_status"], "unverified", name)
            # 기존 maps[].poi/coordinates 도 그대로 null · unverified
            self.assertIsNone(m["poi"], name)
            self.assertEqual(m["poi_status"], "unverified", name)
            self.assertIsNone(m["coordinates"], name)
            self.assertEqual(m["coordinates_status"], "unverified", name)
        self.assertEqual(self.arc["summary"]["maps_with_extraction_guide"], 7)
        self.assertEqual(self.arc["summary"]["extraction_guide_status_counts"],
                         {"confirmed": 5, "general_only": 2})

    def test_common_rules_grounded_in_wiki(self):
        r = " ".join(self.common["rules"])
        for needle in ("Cargo Elevator", "Metro Station", "Airshaft", "Ballistic Gondola", "Raider Hatch",
                       "400m", "10~15초", "Raider Hatch Key", "overtime"):
            self.assertIn(needle, r)
        urls = {s["url"] for s in self.common["sources"]}
        self.assertIn("https://arcraiders.wiki/wiki/Extraction_Points", urls)
        self.assertIn("https://arcraiders.wiki/wiki/Game_UI", urls)

    def test_map_specific_confirmed_facts(self):
        dam = self.maps["Dam Battlegrounds"]["extraction_guide"]
        self.assertEqual(dam["status"], "confirmed")
        self.assertIn("Raider Hatch", " ".join(x["text"] for x in dam["map_specific"]))
        self.assertIn("A Raider Hatch on Dam Battlegrounds", " ".join(x["text"] for x in dam["map_specific"]))

        spc = self.maps["Spaceport"]["extraction_guide"]
        self.assertEqual(spc["status"], "confirmed")
        self.assertIn("Hidden Bunker", " ".join(x["text"] for x in spc["map_specific"]))
        self.assertIn("40분", spc["summary"])

        bg = self.maps["The Blue Gate"]["extraction_guide"]
        self.assertEqual(bg["status"], "confirmed")
        self.assertIn("Locked Gate", " ".join(x["text"] for x in bg["map_specific"]))
        self.assertIn("40분", bg["summary"])

        ste = self.maps["Stella Montis"]["extraction_guide"]
        self.assertEqual(ste["status"], "confirmed")
        self.assertIn("Seed Vault Airshaft", " ".join(x["text"] for x in ste["map_specific"]))

        pen = self.maps["Pendola Pass"]["extraction_guide"]
        self.assertEqual(pen["status"], "confirmed")
        self.assertIn("Ballistic Gondola", pen["summary"])
        self.assertIn("튜브", pen["summary"])

    def test_general_only_maps_are_honest(self):
        for name in ("Buried City", "Riven Tides"):
            g = self.maps[name]["extraction_guide"]
            self.assertEqual(g["status"], "general_only", name)
            self.assertIn("확인되지 않았", " ".join(g["unverified"]), name)


# ============================================================================ 6. build.py 복사
class BuildCopy217Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.td = pathlib.Path(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_copy_arc_skill_tree_json_writes_dist_arc_raiders(self):
        mod = module_from(BUILD_SCRIPT, "build_217a_test")
        root = self.td / "root"
        dist = self.td / "dist"
        (root / "data" / "games" / "arc-raiders").mkdir(parents=True)
        shutil.copyfile(SKILL_JSON, root / "data" / "games" / "arc-raiders" / "skill-tree.json")
        res = mod.copy_arc_skill_tree_json(root, dist)
        self.assertEqual(res["copied"], ["skill-tree.json"])
        self.assertEqual(res["missing"], [])
        self.assertEqual((dist / "arc-raiders" / "skill-tree.json").read_bytes(),
                         (root / "data" / "games" / "arc-raiders" / "skill-tree.json").read_bytes())
        self.assertEqual(mod.ARC_SKILL_DATA_FILES, ("skill-tree.json",))

    def test_corrupt_json_stops_build(self):
        mod = module_from(BUILD_SCRIPT, "build_217a_test2")
        root = self.td / "badroot"
        dist = self.td / "baddist"
        (root / "data" / "games" / "arc-raiders").mkdir(parents=True)
        (root / "data" / "games" / "arc-raiders" / "skill-tree.json").write_text("{broken", encoding="utf-8")
        with self.assertRaises(SystemExit):
            mod.copy_arc_skill_tree_json(root, dist)
        self.assertFalse((dist / "arc-raiders" / "skill-tree.json").exists())

    def test_build_main_calls_copy_after_lol_copy(self):
        text = BUILD_SCRIPT.read_text(encoding="utf-8")
        self.assertIn("def copy_arc_skill_tree_json(", text)
        self.assertIn("copy_arc_skill_tree_json(ROOT, DIST)", text)
        self.assertLess(text.index("copy_lol_data_json(ROOT, DIST)"),
                        text.index("copy_arc_skill_tree_json(ROOT, DIST)"))

    def test_dist_skill_tree_matches_source_when_built(self):
        if not DIST_SKILL.is_file():
            self.skipTest("dist/ 가 HEAD 복원 상태 — build.py --clean 후 검증")
        self.assertEqual(DIST_SKILL.read_bytes(), SKILL_JSON.read_bytes())


# ============================================================================ 7. LoL opt-in 소스 속성
class LolOptInContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tc = module_from(TOOL_CONTENT, "tool_content_217a")
        cls.hub = json.loads(re.search(
            r'<script[^>]*id="lol-data"[^>]*>(.*?)</script>',
            (ROOT / "site" / "extra" / "lol" / "index.html").read_text(encoding="utf-8"), re.S).group(1))
        doc = (ROOT / "docs" / "099a-next-seo-data.md").read_text(encoding="utf-8")
        cls.doc_data, cls.faq = cls.tc.extract_doc_blocks(
            doc, "lol-aram-augment-tier", "tests/217a",
            prefix="099A", doc_name="docs/099a-next-seo-data.md")
        cls.html = cls.tc.render_lol_aug(
            cls.hub, cls.doc_data, cls.faq, hub_href="/lol/", label="tests/217a", site_name="NEXA")

    def test_section_carries_opt_in_source_attributes(self):
        m = re.search(r'<section[^>]*data-tool-content="lol-aram-augment-tier"[^>]*>', self.html)
        self.assertIsNotNone(m)
        tag = m.group(0)
        self.assertIn('data-augments-src="/lol/aram-augments.json"', tag)
        self.assertIn('data-scores-src="/lol/aram-augment-scores.json"', tag)
        self.assertIn('data-live-tier-src="/lol/champion-live-tier.json"', tag)
        self.assertEqual(self.html.count('data-scores-src='), 1)
        self.assertEqual(self.html.count('data-live-tier-src='), 1)

    def test_source_files_exist_in_ssot_and_are_copied(self):
        for name in ("aram-augments.json", "aram-augment-scores.json", "champion-live-tier.json"):
            self.assertTrue((ROOT / "data" / "lol" / name).is_file(), name)
        build_text = BUILD_SCRIPT.read_text(encoding="utf-8")
        for name in ("aram-augments.json", "aram-augment-scores.json", "champion-live-tier.json"):
            self.assertIn(f'"{name}"', build_text)
        if DIST_PAGE.is_file():
            dist_html = DIST_PAGE.read_text(encoding="utf-8")
            self.assertIn('data-scores-src="/lol/aram-augment-scores.json"', dist_html)
            self.assertIn('data-live-tier-src="/lol/champion-live-tier.json"', dist_html)


if __name__ == "__main__":
    unittest.main()
