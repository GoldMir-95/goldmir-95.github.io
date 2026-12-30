#!/usr/bin/env python3
"""202-A P0-1 회귀 테스트 — LoL 듀오 시너지 원본(`data/lol/duo-synergy.json`) 보강 · 통합검색 8/8 ok.

    pytest tests/202a/test_202a_lol_duos_unified_search.py -v

검증 층
  1) 데이터 계약 — `data/lol/duo-synergy.json` 실측 432쌍(verified 432 · unverified 0) ·
     챔피언 173종(solo-snapshot) ID/한글명 일치 · 중복 페어 0 · 수치 날조 0(unverified → 숫자 null) ·
     `champion_reverse_index` 173챔피언.
  2) sync-search-data.mjs(prebuild) — 실데이터에서 `lol/duo-synergy.json` 이 `manifest.files` 에
     포함(필수 6/6 · 선택 2/2 · skipped 0).
  3) Node 22 런타임 하네스 — `loadUnifiedDatasets` 가 8/8 ok(`lol-duos` ok 432) ·
     item_count 273 + 432 = 705 · `buildLolDuoItems` 432건(id/title/subtitle/href/meta) ·
     기존 4쿼리 유지(`ㅅㄱㅌ` 1 · `비번` 7 · `실버` 10) · 듀오 검색(`루시안` → duo 포함).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
LIB = APP / "src" / "lib"
UNIFIED_TS = LIB / "unified-search.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
SYNC_SCRIPT = APP / "scripts" / "sync-search-data.mjs"
DATA_DIR = ROOT / "data"
DUO_FILE = DATA_DIR / "lol" / "duo-synergy.json"
SOLO_FILE = DATA_DIR / "lol" / "solo-snapshot.json"

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

DATA_FILES = [
    "game-data/silver-palace/missions.json",
    "game-data/silver-palace/characters.json",
    "game-data/silver-palace/attributes.json",
    "lol/solo-snapshot.json",
    "lol/duo-synergy.json",
    "tft/meta.json",
    "generated/home-alerts-banner.json",
    "tool-pages.json",
]
EXPECTED_OK = {
    "silver-palace-missions": 52,
    "silver-palace-characters": 20,
    "silver-palace-attributes": 7,
    "lol-champions": 173,
    "lol-duos": 432,
    "tft-decks": 11,
    "coupons": 2,
    "tools": 15,
}
NUMERIC_DUO_FIELDS = ("synergy_score", "duo_win_rate", "synergy_delta", "pick_rate", "games", "gold_diff_15")


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def load_json(path: pathlib.Path):
    return json.loads(read(path))


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


def copy_file(rel: str, dest_root: pathlib.Path) -> None:
    src = DATA_DIR / rel
    out = dest_root / "data" / rel
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, out)


# ============================================================================ 1. 데이터 계약
class DuoSynergyDataContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.duo = load_json(DUO_FILE)
        cls.solo = load_json(SOLO_FILE)
        cls.champs = {c["id"]: c for c in cls.solo["champions"]}

    def test_file_and_header(self):
        self.assertTrue(DUO_FILE.is_file(), "data/lol/duo-synergy.json 없음")
        d = self.duo
        self.assertEqual(d["game"], "lol")
        self.assertEqual(d["kind"], "duo-synergy-ssot")
        self.assertEqual(d["patch"], self.solo["patch"], "duo-synergy 패치가 solo-snapshot 과 달라짐")
        self.assertEqual(d["checked_at"], "2026-12-27")
        self.assertIn("lolalytics.com", json.dumps(d["source"]))

    def test_432_duos_all_verified_no_fabrication(self):
        duos = self.duo["duos"]
        self.assertEqual(len(duos), 432)
        self.assertEqual(self.duo["counts"]["total"], 432)
        self.assertEqual(self.duo["counts"]["verified"], 432)
        self.assertEqual(self.duo["counts"]["unverified"], 0)
        rule = self.duo["low_sample_rule"]
        threshold = rule["threshold_games"]
        self.assertEqual(threshold, self.duo["counts"]["low_sample_threshold_games"])
        expected_low = sum(1 for x in duos if x["games"] is not None and x["games"] < threshold)
        self.assertEqual(self.duo["counts"]["low_sample"], expected_low)
        self.assertGreater(expected_low, 0)
        for x in duos:
            self.assertIn(x["status"], ("verified", "unverified"))
            self.assertTrue(x["id"].startswith(x["pair_type"] + ":"), x["id"])
            self.assertIn(x["pair_type"], ("bot_duo", "jg_mid", "top_jg"))
            self.assertTrue(x["source_url"].startswith("https://lolalytics.com/"))
            self.assertEqual(x["patch"], self.duo["patch"])
            self.assertEqual(x["tier_bracket"], self.duo["tier_bracket"])
            # 미실측(unverified)이면 수치 필드는 반드시 null — 날조 0건
            if x["status"] == "unverified":
                for f in NUMERIC_DUO_FIELDS:
                    self.assertIsNone(x.get(f), f"{x['id']} {f} 날조")
            else:
                for f in ("duo_win_rate", "synergy_score", "synergy_delta", "pick_rate", "games"):
                    self.assertIsInstance(x.get(f), (int, float), f"{x['id']} {f}")
                self.assertIsNone(x.get("gold_diff_15"), "gold_diff_15 는 출처 미제공이라 전부 null")
            if x["games"] is not None:
                self.assertEqual(x["low_sample"], x["games"] < threshold)

    def test_champion_ids_korean_names_and_no_duplicate_pairs(self):
        duos = self.duo["duos"]
        seen: set[tuple[str, str]] = set()
        used_ids: set[str] = set()
        for x in duos:
            a, b = x["champ_a"], x["champ_b"]
            for c in (a, b):
                self.assertIn(c["id"], self.champs, f"미존재 챔피언 {c['id']}")
                self.assertEqual(c["ko"], self.champs[c["id"]]["name"], f"{c['id']} 한글명 불일치")
                used_ids.add(c["id"])
            key = tuple(sorted((a["id"], b["id"])))
            self.assertNotIn(key, seen, f"중복 페어 {key}")
            seen.add(key)
        self.assertEqual(len(used_ids), 173, "173챔피언 전원이 최소 1쌍에 등장해야 한다")
        self.assertEqual(len(seen), 432)

    def test_reverse_index_173_champions(self):
        rev = self.duo["champion_reverse_index"]
        self.assertEqual(len(rev), 173)
        ids = {c["id"] for c in self.solo["champions"]}
        self.assertEqual(set(rev.keys()), ids)
        duo_ids = {x["id"] for x in self.duo["duos"]}
        for cid, entry in rev.items():
            self.assertEqual(entry["champ_id"], cid)
            self.assertEqual(entry["ko"], self.champs[cid]["name"])
            partners = entry["top_duo_partners"]
            self.assertEqual(len(partners), 3, f"{cid} partners {len(partners)}")
            for p in partners:
                self.assertIn(p["pair_id"], duo_ids)
                self.assertEqual(p["status"], "verified")

    def test_pair_types_and_counts(self):
        by = {}
        for x in self.duo["duos"]:
            by[x["pair_type"]] = by.get(x["pair_type"], 0) + 1
        self.assertEqual(by, {"bot_duo": 144, "jg_mid": 136, "top_jg": 152})
        self.assertEqual(self.duo["counts"]["by_pair_type"], by)


# ============================================================================ 2. prebuild 번들 포함
class SyncScriptPrebuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = find_node()
        if not cls.node:
            raise unittest.SkipTest("Node 22 없음")
        cls.td = tempfile.TemporaryDirectory()
        cls.tmp = pathlib.Path(cls.td.name)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_prebuild_includes_duo_synergy_from_real_data(self):
        target = self.tmp / "out"
        proc = subprocess.run(
            [self.node, str(SYNC_SCRIPT), "--source", str(DATA_DIR), "--target", str(target)],
            capture_output=True, text=True, timeout=120, cwd=str(APP),
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("필수 6/6", proc.stdout)
        self.assertIn("선택 2/2", proc.stdout)
        self.assertNotIn("skip", proc.stdout)
        copied = target / "lol" / "duo-synergy.json"
        self.assertTrue(copied.is_file(), "prebuild 번들에 lol/duo-synergy.json 누락")
        self.assertEqual(copied.read_bytes(), DUO_FILE.read_bytes())
        manifest = load_json(target / "manifest.json")
        self.assertTrue(manifest["ok"])
        self.assertEqual(manifest["skipped"], [])
        self.assertEqual(manifest["errors"], [])
        files = {f["file"]: f for f in manifest["files"]}
        self.assertIn("lol/duo-synergy.json", files)
        self.assertEqual(files["lol/duo-synergy.json"]["bytes"], DUO_FILE.stat().st_size)
        self.assertEqual(
            files["lol/duo-synergy.json"]["sha256"],
            hashlib.sha256(DUO_FILE.read_bytes()).hexdigest(),
        )
        self.assertEqual(len(files), 8)


# ============================================================================ 3. Node 22 런타임 하네스
ENGINE_HARNESS = r"""
import { promises as fs } from "node:fs";
import path from "node:path";

const u = await import("./unified-search.ts");
const TMP = process.argv[2];
const DATA = process.argv[3];
const HAS_TFT_ITEMS = __HAS_TFT_ITEMS__;
const HAS_ARC_RAIDERS = __HAS_ARC_RAIDERS__;
const HAS_MAPLESTORY = __HAS_MAPLESTORY__;
const EXPECTED_SOURCES = (HAS_TFT_ITEMS ? 9 : 8) + (HAS_ARC_RAIDERS ? 1 : 0) + (HAS_MAPLESTORY ? 1 : 0);
const EXPECTED_OK_COUNT = 8; // 202a 픽스처에는 tft/items.json · arc-raiders · maplestory 파일이 없다 — 정직한 missing
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function smap(loaded) { return Object.fromEntries(loaded.sources.map((s) => [s.key, s])); }
async function chdir(dir) { process.chdir(dir); }

const readJson = async (rel) => JSON.parse(await fs.readFile(path.join(DATA, rel), "utf8"));
u.registerBundledUnifiedRawFiles({
  "silver-palace-missions": await readJson("game-data/silver-palace/missions.json"),
  "silver-palace-characters": await readJson("game-data/silver-palace/characters.json"),
  "silver-palace-attributes": await readJson("game-data/silver-palace/attributes.json"),
  "lol-champions": await readJson("lol/solo-snapshot.json"),
  "tft-decks": await readJson("tft/meta.json"),
  "coupons": await readJson("generated/home-alerts-banner.json"),
  "tools": await readJson("tool-pages.json"),
});

// ------------------------------------------------ A) 온전한 data 디렉터리 → 8/8 ok · 705건
const full = path.join(TMP, "full");
await chdir(full);
delete process.env.NEXA_DATA_DIR;
const dir = await u.resolveUnifiedDataDir();
ok("A full dir resolved", dir === path.join(full, "data"), dir);
u.resetUnifiedSearchCacheForTests();
const loaded = await u.getUnifiedSearchIndex();
const m = smap(loaded);
ok("A item_count 273 + 432 = 705", loaded.item_count === 705, loaded.item_count);
ok("A sources " + EXPECTED_SOURCES, loaded.sources.length === EXPECTED_SOURCES, loaded.sources.length);
ok("A " + EXPECTED_OK_COUNT + "/" + EXPECTED_SOURCES + " ok", loaded.sources.filter((s) => s.status === "ok").length === EXPECTED_OK_COUNT, loaded.sources.map((s) => `${s.key}:${s.status}`));
if (HAS_TFT_ITEMS) ok("A tft-items honest missing", m["tft-items"] && m["tft-items"].status === "missing" && m["tft-items"].count === 0, m["tft-items"]);
if (HAS_ARC_RAIDERS) ok("A arc-raiders honest missing", m["arc-raiders"] && m["arc-raiders"].status === "missing" && m["arc-raiders"].count === 0, m["arc-raiders"]);
if (HAS_MAPLESTORY) ok("A maplestory honest missing", m["maplestory"] && m["maplestory"].status === "missing" && m["maplestory"].count === 0, m["maplestory"]);
const EXPECTED_OK = {
  "silver-palace-missions": 52, "silver-palace-characters": 20, "silver-palace-attributes": 7,
  "lol-champions": 173, "lol-duos": 432, "tft-decks": 11, "coupons": 2, "tools": 15,
};
for (const [key, count] of Object.entries(EXPECTED_OK)) {
  ok("A " + key + " ok " + count, m[key].status === "ok" && m[key].count === count, m[key]);
}
ok("A lol-duos file path", m["lol-duos"].file === "data/lol/duo-synergy.json", m["lol-duos"].file);
ok("A lol-duos no missing note", m["lol-duos"].note === undefined, m["lol-duos"].note);
const byType = {};
for (const it of loaded.items) byType[it.type] = (byType[it.type] || 0) + 1;
ok("A duo items 432", byType.duo === 432, byType);
ok("A champion 173", byType.champion === 173, byType);

// 듀오 아이템 계약
const duos = loaded.items.filter((i) => i.type === "duo");
const lucianYuumi = duos.find((d) => d.id === "lol:duo:bot_duo:lucian-yuumi");
ok("A lucian+yuumi exists", !!lucianYuumi, duos.slice(0, 2).map((d) => d.id));
ok("A lucian+yuumi title", lucianYuumi && lucianYuumi.title === "루시안 + 유미", lucianYuumi && lucianYuumi.title);
ok("A lucian+yuumi subtitle", lucianYuumi && lucianYuumi.subtitle.includes("원딜+서폿") && lucianYuumi.subtitle.includes("승률 52.98%") && lucianYuumi.subtitle.includes("+3.93"), lucianYuumi && lucianYuumi.subtitle);
ok("A lucian+yuumi href", lucianYuumi && lucianYuumi.href === "/lol/#tab-duo/lane=bottom/pick=Lucian", lucianYuumi && lucianYuumi.href);
ok("A lucian+yuumi meta", lucianYuumi && lucianYuumi.meta.pair_type === "bot_duo" && lucianYuumi.meta.tier === "1" && lucianYuumi.meta.duo_win_rate === 52.98 && lucianYuumi.meta.games === 14889 && lucianYuumi.meta.patch === "16.24", lucianYuumi && lucianYuumi.meta);
ok("A every duo has id/title/href", duos.every((d) => d.id.startsWith("lol:duo:") && d.title.includes(" + ") && d.href.startsWith("/lol/#tab-duo/lane=")));
const ids = new Set(loaded.items.map((i) => i.id));
ok("A item ids unique", ids.size === loaded.items.length, loaded.items.length - ids.size);

// 기존 4쿼리 유지 + 듀오 검색
function total(q, opts) { return u.searchUnifiedIndex(loaded.index, q, opts); }
let r = total("ㅅㄱㅌ");
ok("A ㅅㄱㅌ Orianna 1", r.total === 1 && r.results[0].id === "lol:champion:Orianna", { t: r.total, top: r.results[0] && r.results[0].id });
r = total("비번");
ok("A 비번 7", r.total === 7 && r.count === 7, { total: r.total, count: r.count });
r = total("실버");
ok("A 실버 10", r.total === 10 && r.count === 10, { total: r.total, count: r.count });
r = total("루시안");
ok("A 루시안 includes duo", r.results.some((x) => x.id.startsWith("lol:duo:bot_duo:lucian-")), r.results.slice(0, 6).map((x) => x.id));
r = total("미드", { game: "lol" });
ok("A game=lol 미드 duo only-ish", r.results.every((x) => x.game === "lol"), r.results.slice(0, 3).map((x) => x.game));
r = total("유미");
ok("A 유미 duo present", r.results.some((x) => x.type === "duo" && x.title.endsWith("+ 유미")), r.results.slice(0, 5).map((x) => x.id));

// 캐시
const again = await u.getUnifiedSearchIndex();
ok("A cached 705", again.cached === true && again.item_count === 705, { c: again.cached, n: again.item_count });

// ------------------------------------------------ B) 부분 data(마커 1개) → 번들 폴백은 7/8 ok (lol-duos 는 번들에 없음)
const partial = path.join(TMP, "partial");
await chdir(partial);
u.resetUnifiedSearchCacheForTests();
const p = await u.getUnifiedSearchIndex();
const pm = smap(p);
ok("B partial item_count 273", p.item_count === 273, p.item_count);
ok("B partial 7 ok", p.sources.filter((s) => s.status === "ok").length === 7, p.sources.map((s) => `${s.key}:${s.status}`));
ok("B partial lol-duos honest missing", pm["lol-duos"].status === "missing" && pm["lol-duos"].count === 0, pm["lol-duos"]);

// ------------------------------------------------ C) explicit dataDir(깨진 JSON 아님 · 전체) 8/8 ok
u.resetUnifiedSearchCacheForTests();
const ex = await u.getUnifiedSearchIndex({ dataDir: path.join(full, "data") });
ok("C explicit full 705 · " + EXPECTED_OK_COUNT + "/" + EXPECTED_SOURCES + " ok", ex.item_count === 705 && ex.sources.filter((s) => s.status === "ok").length === EXPECTED_OK_COUNT && (!HAS_TFT_ITEMS || smap(ex)["tft-items"].status === "missing"), ex.sources.map((s) => `${s.key}:${s.status}`));

// ------------------------------------------------ D) buildLolDuoItems — null 수치는 표시하지 않는다(날조 0)
const synth = u.buildLolDuoItems([
  { id: "bot_duo:ashe-lulu", pair_type: "bot_duo", champ_a: { id: "Ashe", ko: "애쉬" }, champ_b: { id: "Lulu", ko: "룰루" }, tier: null, synergy_score: null, duo_win_rate: null, games: null, patch: "16.24", combo_tags: ["유지력"], one_line_tip: "테스트" },
  { id: "jg_mid:jarvaniv-orianna", pair_type: "jg_mid", champ_a: { id: "JarvanIV", ko: "자르반 4세" }, champ_b: { id: "Orianna", ko: "오리아나" }, tier: "3", synergy_score: -1.52, duo_win_rate: 49.27, games: 1200, patch: "16.24" },
]);
ok("D synth 2 items", synth.length === 2, synth.length);
ok("D null numbers omitted", synth[0].subtitle === "원딜+서폿" && synth[0].meta.duo_win_rate === null, synth[0]);
ok("D jg_mid lane href", synth[1].href === "/lol/#tab-duo/lane=jungle-mid/pick=JarvanIV", synth[1].href);
ok("D aliases include pair", synth[0].aliases.includes("애쉬 룰루") && synth[0].aliases.includes("룰루 애쉬"));

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""


class NodeRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = find_node()
        if not cls.node:
            raise unittest.SkipTest("Node 22 없음")
        cls.td = tempfile.TemporaryDirectory()
        cls.tmp = pathlib.Path(cls.td.name)
        cls.src_dir = cls.tmp / "harness-src"
        cls.src_dir.mkdir()
        (cls.src_dir / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
        (cls.src_dir / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
        unified = read(UNIFIED_TS).replace('from "./search"', 'from "./search.ts"')
        (cls.src_dir / "unified-search.ts").write_text(unified, encoding="utf-8")
        for rel in DATA_FILES:
            copy_file(rel, cls.tmp / "full")
        copy_file("tool-pages.json", cls.tmp / "partial")
        assert not (cls.tmp / "data").exists()

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_unified_search_8_of_8_ok_with_duos(self):
        harness = self.src_dir / "harness.mjs"
        has_tft_items_js = "true" if '"tft-items"' in read(UNIFIED_TS) and '"tft/items.json"' in read(UNIFIED_TS) else "false"
        has_arc_js = "true" if '"arc-raiders"' in read(UNIFIED_TS) and '"games/arc-raiders/loadout-compare-v2.json"' in read(UNIFIED_TS) else "false"
        has_maple_js = "true" if '"maplestory"' in read(UNIFIED_TS) and '"maplestory/maple-data.json"' in read(UNIFIED_TS) else "false"
        body = (
            'import { promises as fs } from "node:fs";\n'
            'import path from "node:path";\n'
            + ENGINE_HARNESS.replace('import { promises as fs } from "node:fs";\nimport path from "node:path";\n', "")
            .replace("__HAS_TFT_ITEMS__", has_tft_items_js)
            .replace("__HAS_ARC_RAIDERS__", has_arc_js)
            .replace("__HAS_MAPLESTORY__", has_maple_js)
        )
        harness.write_text(body, encoding="utf-8")
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(harness), str(self.tmp), str(DATA_DIR)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-6000:])
        m = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(m, out[-2000:])
        self.assertEqual(m.group(1), m.group(2), out[-2000:])
        self.assertGreaterEqual(int(m.group(1)), 38, out[-500:])


if __name__ == "__main__":
    unittest.main()
