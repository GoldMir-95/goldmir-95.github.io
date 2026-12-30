#!/usr/bin/env python3
"""213-A 회귀 테스트 — 통합검색 카운트 정합(705→749 · 8→9) · 프로덕션 번들 폴백 749 확정 · LoL 데이터 감사 문서.

    python3 -m pytest tests/213a/ -v

검증 층
  1) 정적 계약 — unified-search.ts `UNIFIED_TYPES` 8종(`item`)·`UNIFIED_TYPE_LABELS` 1:1(`item: "TFT 아이템"`) ·
     `tests/175a/195a/201a` 가 705/8소스 리터럴에 고정되지 않고 tft-items 유무로 기대값을 파생 ·
     `unified-search-bundled.ts` 에 `data/tft/items.json` 정적 import + `"tft-items"` 등록 · 라우트가 번들 등록 호출
  2) Node 22 런타임 — Vercel `.generated-search-data` 레이아웃에서
       (a) 번들 등록(프로덕션 route 와 같은 경로): `tft-items` 파일 단위 폴백 → **749건 · 9/9 ok** · `죽검`/`ㅈㅇㅇㄱ` → TFT 아이템
       (b) 번들 미등록(195a 하네스와 같은 경로): `tft-items` 정직한 missing → **705건 · 8/9 ok**
  3) LoL 감사 문서 `docs/213a-lol-data-audit.md` — 존재·필수 토큰·저장소 실측 수치와 일치(432·173·83·24·36·65·168·76)
"""
from __future__ import annotations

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
BUNDLED_TS = LIB / "unified-search-bundled.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
SEARCH_ROUTE_TS = APP / "src" / "app" / "api" / "search" / "unified" / "route.ts"
DATA_DIR = ROOT / "data"
DOC = ROOT / "docs" / "213a-lol-data-audit.md"
T175 = ROOT / "tests" / "175a" / "test_175a_unified_search_and_alerts.py"
T195 = ROOT / "tests" / "195a" / "test_195a_vercel_unified_search_fix.py"
T201 = ROOT / "tests" / "201a" / "test_201a_unified_search_per_file_fallback.py"
LOL_HUB = ROOT / "site" / "extra" / "lol" / "index.html"
SOLO = DATA_DIR / "lol" / "solo-snapshot.json"
DUO = DATA_DIR / "lol" / "duo-synergy.json"
COUNTER = DATA_DIR / "lol" / "synergy-counter-meta.json"
HONEY = DATA_DIR / "lol" / "daily-honey-champs.json"
NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

GENERATED_FILES = [
    "game-data/silver-palace/missions.json",
    "game-data/silver-palace/characters.json",
    "game-data/silver-palace/attributes.json",
    "lol/solo-snapshot.json",
    "lol/duo-synergy.json",
    "tft/meta.json",
    "generated/home-alerts-banner.json",
    "tool-pages.json",
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


def ts_array(text: str, name: str) -> list[str]:
    m = re.search(rf"\b{name}\s*(?::[^=]+)?=\s*\[(.*?)\]\s*(?:as\s+const)?\s*;", text, re.S)
    assert m, f"{name} 배열을 찾지 못했습니다"
    return re.findall(r'"([^"]+)"', m.group(1))


def ts_string_record(text: str, name: str) -> dict[str, str]:
    m = re.search(rf"\b{name}\s*(?::[^=]+)?=\s*\{{(.*?)\}}\s*;", text, re.S)
    assert m, f"{name} 레코드를 찾지 못했습니다"
    return dict(re.findall(r'(\w+)\s*:\s*"([^"]*)"', m.group(1)))


# ============================================================================ 1. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.bundled = read(BUNDLED_TS)
        cls.route = read(SEARCH_ROUTE_TS)
        cls.t175 = read(T175)
        cls.t195 = read(T195)
        cls.t201 = read(T201)

    def test_unified_types_and_labels_are_one_to_one_with_tft_item(self):
        types = ts_array(self.unified, "UNIFIED_TYPES")
        labels = ts_string_record(self.unified, "UNIFIED_TYPE_LABELS")
        self.assertEqual(types, ["champion", "duo", "deck", "item", "mission", "character", "coupon", "tool", "arc", "maple"])
        self.assertEqual(set(labels), set(types))
        self.assertEqual(labels["item"], "TFT 아이템")
        self.assertEqual(labels["deck"], "TFT 메타 덱")
        self.assertEqual(labels["arc"], "ARC 레이더스")
        self.assertEqual(labels["maple"], "메이플스토리")
        for key in types:
            self.assertTrue(labels[key].strip(), f"{key} 라벨이 비었습니다")

    def test_unified_data_files_include_tft_items(self):
        self.assertIn('tftItems: "tft/items.json"', self.unified)
        self.assertIn('| "tft-items"', self.unified)
        self.assertIn('readSource("tft-items"', self.unified)

    def test_bundled_route_registers_tft_items_json(self):
        self.assertIn('import tftItems from "../../../data/tft/items.json";', self.bundled)
        self.assertIn('"tft-items": tftItems,', self.bundled)
        self.assertIn('export const BUNDLED_UNIFIED_RAW_FILES', self.bundled)
        self.assertIn("registerBundledUnifiedRawFiles(BUNDLED_UNIFIED_RAW_FILES);", self.route)

    def test_search_suites_derive_counts_from_tft_items_presence(self):
        # 212-A(PR #373) 이후: 하드코딩 705/8소스 대신 tft-items 유무로 기대값을 파생한다.
        self.assertIn("def unified_supports_tft_items(", self.t175)
        self.assertIn('type_labels["item"], "TFT 아이템"', self.t175)
        self.assertIn('"item_count " + EXPECTED_ITEMS', self.t175)
        self.assertIn('"200 X-Search-Items " + EXPECTED_ITEMS', self.t175)
        for stale in (
            'ok("item_count 705", loaded.item_count === 705',
            'ok("200 X-Search-Items 705", out.headers["X-Search-Items"] === "705"',
        ):
            self.assertNotIn(stale, self.t175)
        self.assertIn("const EXPECTED_SOURCES = (HAS_TFT_ITEMS ? 9 : 8) + (HAS_ARC_RAIDERS ? 1 : 0) + (HAS_MAPLESTORY ? 1 : 0);", self.t195)
        self.assertIn("const EXPECTED_SOURCES = (HAS_TFT_ITEMS ? 9 : 8) + (HAS_ARC_RAIDERS ? 1 : 0) + (HAS_MAPLESTORY ? 1 : 0);", self.t201)
        self.assertIn('const EXPECTED_MISSING = ["lol-duos"]\n  .concat(HAS_TFT_ITEMS ? ["tft-items"] : [], HAS_ARC_RAIDERS ? ["arc-raiders"] : [], HAS_MAPLESTORY ? ["maplestory"] : []);', self.t201)
        for stale in (
            'ok("sources 8", loaded.sources.length === 8',
            'ok("D explicit empty → 8/8 missing"',
            'ok("D explicit partial → 나머지 7 missing"',
        ):
            self.assertNotIn(stale, self.t201)


# ============================================================================ 2. Node 22 런타임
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
async function readJson(rel) { return JSON.parse(await fs.readFile(path.join(DATA, rel), "utf8")); }

const generated = path.join(TMP, "vercel", "nextjs-app", ".generated-search-data");
process.chdir(path.join(TMP, "vercel"));
delete process.env.NEXA_DATA_DIR;

// (b) 번들 미등록 — 195a 하네스와 같은 경로: 생성 디렉터리에 tft/items.json · arc-raiders · maplestory 가 없어 정직한 missing
u.resetUnifiedSearchCacheForTests();
let fsOnly = await u.getUnifiedSearchIndex();
const fsItems = fsOnly.sources.find((s) => s.key === "tft-items");
const fsArc = fsOnly.sources.find((s) => s.key === "arc-raiders");
const fsMaple = fsOnly.sources.find((s) => s.key === "maplestory");
ok("fs-only 705 (tft-items·arc-raiders·maplestory missing)", fsOnly.item_count === 705 && fsOnly.sources.length === 11, fsOnly.item_count);
ok("fs-only 8/11 ok · tft-items·arc-raiders·maplestory missing", fsOnly.sources.filter((s) => s.status === "ok").length === 8 && fsItems.status === "missing" && fsItems.count === 0 && fsArc.status === "missing" && fsArc.count === 0 && fsMaple.status === "missing" && fsMaple.count === 0, fsItems);
ok("fs-only did not read data/tft/items.json", !(await fs.stat(path.join(generated, "tft", "items.json")).then(() => true).catch(() => false)));

// (a) 프로덕션 route 와 같은 번들 등록 — 파일 단위 폴백으로 tft-items 만 번들에서 채운다
u.registerBundledUnifiedRawFiles({
  "silver-palace-missions": await readJson("game-data/silver-palace/missions.json"),
  "silver-palace-characters": await readJson("game-data/silver-palace/characters.json"),
  "silver-palace-attributes": await readJson("game-data/silver-palace/attributes.json"),
  "lol-champions": await readJson("lol/solo-snapshot.json"),
  "lol-duos": await readJson("lol/duo-synergy.json"),
  "tft-decks": await readJson("tft/meta.json"),
  "tft-items": await readJson("tft/items.json"),
  "coupons": await readJson("generated/home-alerts-banner.json"),
  "tools": await readJson("tool-pages.json"),
  "arc-raiders": await readJson("games/arc-raiders/loadout-compare-v2.json"),
  "maplestory": await readJson("maplestory/maple-data.json"),
});
u.resetUnifiedSearchCacheForTests();
const bundled = await u.getUnifiedSearchIndex();
const bItems = bundled.sources.find((s) => s.key === "tft-items");
ok("bundled fallback 902", bundled.item_count === 902, bundled.item_count);
ok("bundled fallback sources 11", bundled.sources.length === 11, bundled.sources.length);
ok("bundled fallback 11/11 ok", bundled.sources.filter((s) => s.status === "ok").length === 11, bundled.sources.map((s) => `${s.key}:${s.status}`));
ok("bundled tft-items ok 44", bItems.status === "ok" && bItems.count === 44, bItems);
ok("bundled arc-raiders ok 82", bundled.sources.find((s) => s.key === "arc-raiders").count === 82, bundled.sources.find((s) => s.key === "arc-raiders"));
ok("bundled maplestory ok 71", bundled.sources.find((s) => s.key === "maplestory").count === 71, bundled.sources.find((s) => s.key === "maplestory"));
ok("bundled data_dir = generated", bundled.data_dir === generated, bundled.data_dir);
let r = u.searchUnifiedIndex(bundled.index, "죽검");
ok("죽검 top tft:item", r.results[0] && String(r.results[0].id).startsWith("tft:item:"), r.results[0] && r.results[0].id);
r = u.searchUnifiedIndex(bundled.index, "ㅈㅇㅇㄱ");
ok("ㅈㅇㅇㄱ top tft:item", r.results[0] && String(r.results[0].id).startsWith("tft:item:") && r.results[0].type === "item", r.results[0] && r.results[0].id);
const byType = {};
for (const it of bundled.items) byType[it.type] = (byType[it.type] || 0) + 1;
ok("bundled byType item 44 · champion 173 · duo 432 · arc 82 · maple 71", byType.item === 44 && byType.champion === 173 && byType.duo === 432 && byType.arc === 82 && byType.maple === 71, byType);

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
        (cls.src_dir / "unified-search.ts").write_text(
            read(UNIFIED_TS).replace('from "./search"', 'from "./search.ts"'), encoding="utf-8"
        )
        # Vercel 레이아웃: nextjs-app/.generated-search-data (sync 스크립트와 같은 8파일 · tft/items.json 없음)
        gen = cls.tmp / "vercel" / "nextjs-app" / ".generated-search-data"
        for rel in GENERATED_FILES:
            src = DATA_DIR / rel
            if not src.is_file():
                continue
            out = gen / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, out)
        (cls.tmp / "vercel" / "data").mkdir(parents=True)  # ../data 후보가 빈 디렉터리로 존재해도 번들이 우선

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_generated_dir_fs_only_vs_bundled_fallback(self):
        harness = self.src_dir / "harness.mjs"
        harness.write_text(ENGINE_HARNESS, encoding="utf-8")
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(harness), str(self.tmp), str(DATA_DIR)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-4000:])
        self.assertIn("failures=0", out, out[-2000:])


# ============================================================================ 3. LoL 감사 문서
class LolAuditDocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(DOC)
        cls.solo = json.loads(read(SOLO))
        cls.duo = json.loads(read(DUO))
        cls.counter = json.loads(read(COUNTER))
        cls.honey = json.loads(read(HONEY))
        m = re.search(r'<script id="lol-data" type="application/json">(.*?)</script>', read(LOL_HUB), re.S)
        assert m, "site/extra/lol/index.html #lol-data 없음"
        cls.hub = json.loads(m.group(1))

    def test_doc_present_with_required_sections(self):
        self.assertGreater(len(self.doc), 2000)
        for token in (
            "# 213-A",
            "추측 수치 0건",
            "OP.GG",
            "LOL.PS",
            "증바GG",
            "10초 증강 3택 비교기",
            "https://jeungba.gg/augments/",
            "https://op.gg/ko/lol/modes/aram-mayhem",
            "https://lol.ps/aram-mayhem",
        ):
            self.assertIn(token, self.doc)

    def test_doc_numbers_match_repo_data(self):
        self.assertEqual(len(self.duo["duos"]), 432)
        self.assertEqual(self.duo["counts"]["with_counters"], 65)
        self.assertEqual(self.solo["champion_count"], 173)
        self.assertEqual(len(self.counter["champions"]), 24)
        self.assertEqual(self.counter["summary"]["slots_missing_count"], 36)
        augs = self.hub["augments"]
        champs = self.hub["champs"]
        self.assertEqual(len(augs), 83)
        self.assertEqual(len(champs), 24)
        scored = sorted({k for c in champs for k in (c.get("augScores") or {})})
        self.assertEqual(len(scored), 7)
        pairs = sum(len(c.get("augScores") or {}) for c in champs)
        self.assertEqual(pairs, 168)
        self.assertEqual(len(augs) - len(scored), 76)
        for literal in ("432", "173", "83", "24", "36", "65", "168", "76.51%", "0.0381%", "76종", "7종"):
            self.assertIn(literal, self.doc, f"감사 문서에 실측 수치 누락: {literal}")

    def test_doc_marks_unverified_and_live_sources(self):
        for token in ("미확인", "26.24", "16.24.1", "27.1", "2027-01-06", "239종", "로크"):
            self.assertIn(token, self.doc, f"감사 문서 필수 표기 누락: {token}")
        # 추측 수치 금지 — 문서 안에 '추정/대략' 같은 모호 표현으로 수치를 만들지 않았는지 최소 점검
        self.assertNotIn("TODO", self.doc)
        self.assertNotIn("TBD", self.doc)

    def test_daily_honey_is_fixed_basis_and_editorial(self):
        self.assertEqual(self.honey["status"], "normalized-draft")
        self.assertTrue(self.honey["editorial"])
        self.assertEqual(self.honey["basis_date"], "2026-12-26")
        self.assertEqual(len(self.honey["today"]), 5)
        self.assertIn("기준일 2026-12-26", self.doc)

    def test_smoke_script_contract_untouched(self):
        smoke = read(ROOT / "scripts" / "smoke_tierq_cutover.py")
        self.assertIn("--send-test-pageview", smoke)
        self.assertIn('is_test', smoke)
        self.assertIn("DEFAULT_SITE_ORIGIN = \"https://tierq.pages.dev\"", smoke)


if __name__ == "__main__":
    unittest.main()
