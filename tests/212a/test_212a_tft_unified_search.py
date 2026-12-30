#!/usr/bin/env python3
"""212-A: TFT 아이템(재료 8 + 완성템 36) 통합검색 연결 검증.

    python3 -m pytest tests/212a/test_212a_tft_unified_search.py -v

검증 층
  1) 정적 계약 — unified-search.ts UNIFIED_DATA_FILES · UnifiedSourceKey · 빌더,
     unified-search-bundled.ts 정적 번들(tft-items), items.json 44종 구조
  2) Node 22 런타임 하네스(실데이터) — item_count 749(기존 705 무회귀 + 아이템 44) · sources 9/9 ok ·
     필수 11쿼리(죽검·ㅈㅇㅇㄱ·무대·ㅁㅎㅇㄷㄱ·여눈·ㅇㄴ·ㄷㄱ·bf·태불망·보건·도장) 최상위 적중 + /tft/ 딥링크 ·
     기존 쿼리(ㅅㄱㅌ·ㄹㅅㅇ·실버) 무회귀 · game=tft 필터
  3) 폴백 — Vercel 번들(.generated-search-data 8파일 + static import tft-items) · items.json 미수록 시 정직한 missing ·
     깨진 JSON invalid
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
LIB = APP / "src" / "lib"
UNIFIED_TS = LIB / "unified-search.ts"
BUNDLED_TS = LIB / "unified-search-bundled.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
ITEMS_JSON = ROOT / "data" / "tft" / "items.json"
DATA_DIR = ROOT / "data"

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


# ============================================================================ 1. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.bundled = read(BUNDLED_TS)
        cls.items = json.loads(read(ITEMS_JSON))

    def test_unified_data_files_and_source_key(self):
        for token in (
            'tftItems: "tft/items.json"',
            '| "tft-items"',
            'sourceStatus(\n        "tft-items"',
            "export function buildTftItemSearchItems(",
            "...buildTftItemSearchItems(datasets.tftItemComponents, datasets.tftItems, datasets.tftItemsPatch)",
            "tftItemComponents: [],",
            "tftItems: [],",
            "tftItemsPatch: null,",
            '"item",',
            'item: "TFT 아이템",',
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")
        # 기존 8소스 키는 그대로 남아 있다(무회귀)
        for key in (
            '"silver-palace-missions"',
            '"silver-palace-characters"',
            '"silver-palace-attributes"',
            '"lol-champions"',
            '"lol-duos"',
            '"tft-decks"',
            '"coupons"',
            '"tools"',
        ):
            self.assertIn(key, self.unified, f"기존 소스 키 누락: {key}")

    def test_bundled_static_import_registers_tft_items(self):
        self.assertIn('import tftItems from "../../../data/tft/items.json";', self.bundled)
        self.assertIn('"tft-items": tftItems,', self.bundled)
        # 정직한 missing 유지 — 번들에 lol-duos 는 없다
        self.assertNotIn("lol-duos", self.bundled)

    def test_items_json_shape(self):
        doc = self.items
        self.assertEqual(doc["schema_version"], "1.0")
        self.assertEqual(doc["game"], "tft")
        self.assertEqual(doc["patch_version"], "19.2")
        self.assertEqual(len(doc["components"]), 8)
        self.assertEqual(len(doc["items"]), 36)
        self.assertEqual(doc["component_keys"], [c["key"] for c in doc["components"]])
        ids = [c["id"] for c in doc["components"]] + [i["id"] for i in doc["items"]]
        self.assertEqual(len(ids), 44)
        self.assertEqual(len(set(ids)), 44)
        for it in doc["items"]:
            self.assertTrue(str(it.get("hub_key") or "").startswith("tft_item_"), it.get("name"))


# ============================================================================ 2. Node 22 런타임 하네스
ENGINE_HARNESS = r"""
import { promises as fs } from "node:fs";
import path from "node:path";

const u = await import("./unified-search.ts");
const TMP = process.argv[2];
const DATA = process.argv[3];
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const readJson = async (rel) => JSON.parse(await fs.readFile(path.join(DATA, rel), "utf8"));
const BUNDLE = {
  "silver-palace-missions": await readJson("game-data/silver-palace/missions.json"),
  "silver-palace-characters": await readJson("game-data/silver-palace/characters.json"),
  "silver-palace-attributes": await readJson("game-data/silver-palace/attributes.json"),
  "lol-champions": await readJson("lol/solo-snapshot.json"),
  "tft-decks": await readJson("tft/meta.json"),
  "tft-items": await readJson("tft/items.json"),
  "coupons": await readJson("generated/home-alerts-banner.json"),
  "tools": await readJson("tool-pages.json"),
  "arc-raiders": await readJson("games/arc-raiders/loadout-compare-v2.json"),
};
u.registerBundledUnifiedRawFiles(BUNDLE);
const smap = (l) => Object.fromEntries(l.sources.map((s) => [s.key, s]));

// -------------------------------------------------------------------------- A) 실데이터(명시 경로)
u.resetUnifiedSearchCacheForTests();
let loaded = await u.getUnifiedSearchIndex({ dataDir: DATA });
ok("A item_count 902 (218-A ARC 82 · 232-A 메이플 71 편입)", loaded.item_count === 902, loaded.item_count);
ok("A sources 11", loaded.sources.length === 11, loaded.sources.length);
ok("A 11/11 ok", loaded.sources.every((s) => s.status === "ok"), loaded.sources.map((s) => `${s.key}:${s.status}`));
const m = smap(loaded);
const EXPECT_OK = {
  "silver-palace-missions": 52,
  "silver-palace-characters": 20,
  "silver-palace-attributes": 7,
  "lol-champions": 173,
  "lol-duos": 432,
  "tft-decks": 11,
  "tft-items": 44,
  "coupons": 2,
  "tools": 15,
  "arc-raiders": 82,
  "maplestory": 71,
};
for (const [k, n] of Object.entries(EXPECT_OK)) ok(`A ${k} ok ${n}`, m[k] && m[k].status === "ok" && m[k].count === n, m[k]);
ok("A 기존 705건 무회귀", loaded.items.filter((i) => i.type !== "item" && i.type !== "arc" && i.type !== "maple").length === 705, loaded.items.filter((i) => i.type !== "item" && i.type !== "arc" && i.type !== "maple").length);
ok("A ARC 82건", loaded.items.filter((i) => i.type === "arc").length === 82, loaded.items.filter((i) => i.type === "arc").length);
ok("A 메이플 71건", loaded.items.filter((i) => i.type === "maple").length === 71, loaded.items.filter((i) => i.type === "maple").length);
ok("A 모든 ARC 아이템 arc-raiders:<cat>:<slug>", loaded.items.filter((i) => i.type === "arc").every((i) => i.id.startsWith("arc-raiders:") && i.game === "arc-raiders" && i.hub === "arc-raiders"), loaded.items.filter((i) => i.type === "arc").slice(0, 3).map((i) => i.id));
ok("A 신규 아이템 44건", loaded.items.filter((i) => i.type === "item").length === 44, loaded.items.filter((i) => i.type === "item").length);
ok("A 모든 아이템 tft:item:<id>", loaded.items.filter((i) => i.type === "item").every((i) => i.id.startsWith("tft:item:") && i.game === "tft" && i.hub === "tft"));

// 필수 11쿼리 — 최상위 결과 + /tft/ 딥링크
const CASES = [
  ["죽검", "DA_Deathblade", "죽음의 검", "/tft/#item-tft_item_deathblade", "completed"],
  ["ㅈㅇㅇㄱ", "DA_Deathblade", "죽음의 검", "/tft/#item-tft_item_deathblade", "completed"],
  ["무대", "DA_InfinityEdge", "무한의 대검", "/tft/#item-tft_item_infinityedge", "completed"],
  ["ㅁㅎㅇㄷㄱ", "DA_InfinityEdge", "무한의 대검", "/tft/#item-tft_item_infinityedge", "completed"],
  ["여눈", "DA_Component_TearOfTheGoddess", "여신의 눈물", "/tft/#tab-items/matrix", "component"],
  ["ㅇㄴ", "DA_Component_TearOfTheGoddess", "여신의 눈물", "/tft/#tab-items/matrix", "component"],
  ["ㄷㄱ", "DA_Component_BFSword", "B.F. 대검", "/tft/#tab-items/matrix", "component"],
  ["bf", "DA_Component_BFSword", "B.F. 대검", "/tft/#tab-items/matrix", "component"],
  ["태불망", "DA_SunfireCape", "태양불꽃 망토", "/tft/#item-tft_item_redbuff", "completed"],
  ["보건", "DA_JeweledGauntlet", "보석 건틀릿", "/tft/#item-tft_item_jeweledgauntlet", "completed"],
  ["도장", "DA_ThiefsGloves", "도적의 장갑", "/tft/#item-tft_item_thiefsgloves", "completed"],
];
for (const [q, id, title, href, kind] of CASES) {
  const r = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  const top = r.results[0];
  ok(`query ${q} top ${title}`, !!top && top.id === `tft:item:${id}` && top.title === title && top.href === href && top.type === "item" && top.game === "tft", top);
  ok(`query ${q} href /tft/`, !!top && top.href.startsWith("/tft/"), top && top.href);
  ok(`query ${q} kind ${kind}`, !!top && top.meta && top.meta.tft_item_kind === kind, top && top.meta);
  // game=tft 필터에서도 같은 최상위
  const rf = u.searchUnifiedIndex(loaded.index, q, { game: "tft", limit: 5 });
  ok(`query ${q} game=tft top`, rf.results.length > 0 && rf.results[0].id === `tft:item:${id}`, rf.results[0]);
  ok(`query ${q} game=tft only tft`, rf.results.every((h) => h.game === "tft"), rf.results.map((h) => h.game));
}

// 기존 쿼리 무회귀
let r = u.searchUnifiedIndex(loaded.index, "ㅅㄱㅌ");
ok("ㅅㄱㅌ top Orianna", r.total >= 1 && r.results[0].id === "lol:champion:Orianna" && r.results[0].match === "chosung_prefix", r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㄹㅅㅇ");
ok("ㄹㅅㅇ total 30 count 20", r.total === 30 && r.count === 20, { total: r.total, count: r.count });
ok("ㄹㅅㅇ top Lucian", r.results[0].id === "lol:champion:Lucian", r.results[0]);
ok("ㄹㅅㅇ groups", JSON.stringify(r.groups) === JSON.stringify([{ game: "lol", count: 24 }, { game: "tft", count: 1 }, { game: "silver-palace", count: 5 }]), r.groups);
r = u.searchUnifiedIndex(loaded.index, "실버");
ok("실버 top silvernia-movement", r.results[0].id === "silver-palace:mission:silvernia-movement", r.results[0]);
ok("실버 silver-palace 10", (r.groups.find((g) => g.game === "silver-palace") || {}).count === 10, r.groups);
// 기존 TFT 덱 검색 유지
r = u.searchUnifiedIndex(loaded.index, "키아나");
ok("키아나 TFT 덱 유지", r.results.some((h) => h.id === "tft:deck:qiyana"), r.results.slice(0, 5).map((h) => h.id));

// -------------------------------------------------------------------------- B) Vercel 번들 폴백(복사본 8파일 + static import tft-items)
const vercelRoot = path.join(TMP, "vercel");
const appDir = path.join(vercelRoot, "nextjs-app");
const gen = path.join(appDir, ".generated-search-data");
for (const rel of [
  "game-data/silver-palace/missions.json",
  "game-data/silver-palace/characters.json",
  "game-data/silver-palace/attributes.json",
  "lol/solo-snapshot.json",
  "lol/duo-synergy.json",
  "tft/meta.json",
  "generated/home-alerts-banner.json",
  "tool-pages.json",
  "games/arc-raiders/loadout-compare-v2.json",
  "maplestory/maple-data.json",
]) {
  const out = path.join(gen, rel);
  await fs.mkdir(path.dirname(out), { recursive: true });
  await fs.copyFile(path.join(DATA, rel), out);
}
process.chdir(vercelRoot);
u.resetUnifiedSearchCacheForTests();
let v = await u.getUnifiedSearchIndex();
const vm = smap(v);
ok("B vercel item_count 902", v.item_count === 902, v.item_count);
ok("B vercel 11/11 ok", v.sources.length === 11 && v.sources.every((s) => s.status === "ok"), v.sources.map((s) => `${s.key}:${s.status}`));
ok("B vercel tft-items 44", vm["tft-items"].status === "ok" && vm["tft-items"].count === 44, vm["tft-items"]);
ok("B vercel arc-raiders 82", vm["arc-raiders"].status === "ok" && vm["arc-raiders"].count === 82, vm["arc-raiders"]);
ok("B vercel maplestory 71", vm["maplestory"].status === "ok" && vm["maplestory"].count === 71, vm["maplestory"]);
ok("B vercel data_dir bundled", v.data_dir === "<bundled>" || String(v.data_dir).endsWith(".generated-search-data"), v.data_dir);
r = u.searchUnifiedIndex(v.index, "죽검");
ok("B vercel 죽검 → 죽음의 검", r.results[0] && r.results[0].id === "tft:item:DA_Deathblade", r.results[0]);

// -------------------------------------------------------------------------- C) items.json 미수록 + 번들 없음 → 정직한 missing
u.registerBundledUnifiedRawFiles(null);
const noItems = path.join(TMP, "noitems");
for (const rel of [
  "game-data/silver-palace/missions.json",
  "game-data/silver-palace/characters.json",
  "game-data/silver-palace/attributes.json",
  "lol/solo-snapshot.json",
  "lol/duo-synergy.json",
  "tft/meta.json",
  "generated/home-alerts-banner.json",
  "tool-pages.json",
]) {
  const out = path.join(noItems, rel);
  await fs.mkdir(path.dirname(out), { recursive: true });
  await fs.copyFile(path.join(DATA, rel), out);
}
u.resetUnifiedSearchCacheForTests();
let ni = await u.getUnifiedSearchIndex({ dataDir: noItems });
const nm = smap(ni);
ok("C 미수록 item_count 705", ni.item_count === 705, ni.item_count);
ok("C 미수록 sources 11", ni.sources.length === 11, ni.sources.length);
ok("C 미수록 tft-items missing 0", nm["tft-items"].status === "missing" && nm["tft-items"].count === 0, nm["tft-items"]);
ok("C 미수록 arc-raiders missing 0", nm["arc-raiders"].status === "missing" && nm["arc-raiders"].count === 0, nm["arc-raiders"]);
ok("C 미수록 maplestory missing 0", nm["maplestory"].status === "missing" && nm["maplestory"].count === 0, nm["maplestory"]);
ok("C 미수록 나머지 8 ok", ni.sources.filter((s) => s.status === "ok").length === 8, ni.sources.map((s) => s.status));

// -------------------------------------------------------------------------- D) 깨진 items.json → invalid (빌더 0건 폴백)
const brokenData = path.join(TMP, "broken-data");
await fs.mkdir(path.join(brokenData, "tft"), { recursive: true });
await fs.writeFile(path.join(brokenData, "tft", "items.json"), "{broken", "utf8");
u.resetUnifiedSearchCacheForTests();
const bi = await u.getUnifiedSearchIndex({ dataDir: brokenData });
const bim = smap(bi);
ok("D 깨진 items → invalid 0", bim["tft-items"].status === "invalid" && bim["tft-items"].count === 0, bim["tft-items"]);
ok("D 깨진 items item_count 0", bi.item_count === 0, bi.item_count);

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
        src_dir = cls.tmp / "harness-src"
        src_dir.mkdir()
        (src_dir / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
        (src_dir / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
        unified = read(UNIFIED_TS).replace('from "./search"', 'from "./search.ts"')
        (src_dir / "unified-search.ts").write_text(unified, encoding="utf-8")
        harness = src_dir / "harness.mjs"
        harness.write_text(ENGINE_HARNESS, encoding="utf-8")
        cls.proc = subprocess.run(
            [cls.node, "--experimental-strip-types", "--no-warnings", str(harness), str(cls.tmp), str(DATA_DIR)],
            capture_output=True,
            text=True,
            timeout=120,
        )

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_harness_passes(self):
        if self.proc.returncode != 0:
            self.fail(self.proc.stdout + "\n" + self.proc.stderr)
        self.assertNotIn("FAIL ", self.proc.stdout, self.proc.stdout)
        self.assertIn("SUMMARY", self.proc.stdout, self.proc.stdout + self.proc.stderr)


if __name__ == "__main__":
    unittest.main()
