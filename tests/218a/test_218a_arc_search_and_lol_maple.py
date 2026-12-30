#!/usr/bin/env python3
"""218-A 회귀 테스트 — ARC Raiders 82항목 통합검색 편입(749→831 · 9→10소스) 계약 · 퀸 충돌 · 구 한글맵명 alias · LoL solo games 결판.

    python3 -m pytest tests/218a -v

검증 층
  1) 정적 계약 — `unified-search.ts`(UNIFIED_GAMES·UNIFIED_TYPES·UNIFIED_DATA_FILES·UnifiedSourceKey·builder·loader) ·
     `unified-search-bundled.ts`(정적 import + "arc-raiders" 등록) · `sync-search-data.mjs`(EXTRA_SEARCH_DATA_FILES 2종)
  2) Node 22 런타임 하네스(실데이터) — item_count 831 · sources 10/10 ok · arc-raiders 82건(무기 26·방패 3·증강 10·파츠 10·ARC 적 26·맵 7)
       · `퀸` 정확 일치 충돌 1건(ARC 적 `arc-raiders:enemy:queen` 1위 ↔ `lol:champion:Quinn` 2위) · `?game=lol` 필터 = LoL Quinn 만
       · 구 한글맵명 5건(스페이스포트·리븐 타이즈·푸른 관문·묻힌 도시·펜돌라 패스) alias 회수 · 초성 `ㅋㅌ` → 케틀·칸토
       · `?game=arc-raiders` 필터 total == groups 합계
  3) LoL `#tab-solo` games 결판 — `data/lol/champion-live-tier.json` `meta.solo_games_source == "unavailable"` ·
     챔피언 행에 `games`·`low_sample` 추측 필드 0건 · `duo-synergy.json` low_sample 146쌍 기준 유지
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
SYNC_SCRIPT = APP / "scripts" / "sync-search-data.mjs"
DATA_DIR = ROOT / "data"
LIVE_TIER = DATA_DIR / "lol" / "champion-live-tier.json"
DUO = DATA_DIR / "lol" / "duo-synergy.json"
ARC_V2 = DATA_DIR / "games" / "arc-raiders" / "loadout-compare-v2.json"
DOC = ROOT / "docs" / "218a-arc-search-and-lol-maple-ssot.md"

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")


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


# ============================================================================ 1. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.bundled = read(BUNDLED_TS)
        cls.sync = read(SYNC_SCRIPT)

    def test_decisions_registered(self):
        self.assertEqual(ts_array(self.unified, "UNIFIED_GAMES"), ["lol", "tft", "silver-palace", "arc-raiders", "maplestory", "codes", "tools"])
        self.assertEqual(ts_array(self.unified, "UNIFIED_TYPES"),
                         ["champion", "duo", "deck", "item", "mission", "character", "coupon", "tool", "arc", "maple"])
        self.assertIn('"arc-raiders": "ARC 레이더스"', self.unified)
        self.assertIn('arc: "ARC 레이더스"', self.unified)
        self.assertIn('maplestory: "메이플스토리"', self.unified)
        self.assertIn('maple: "메이플스토리"', self.unified)
        self.assertIn('arcRaiders: "games/arc-raiders/loadout-compare-v2.json"', self.unified)
        self.assertIn('| "arc-raiders"', self.unified)
        self.assertIn('readSource("arc-raiders"', self.unified)
        self.assertIn("export function buildArcRaidersItems(", self.unified)

    def test_bundled_and_sync_include_arc(self):
        self.assertIn('import arcRaiders from "../../../data/games/arc-raiders/loadout-compare-v2.json";', self.bundled)
        self.assertIn('"arc-raiders": arcRaiders,', self.bundled)
        self.assertIn('"games/arc-raiders/loadout-compare-v2.json"', self.sync)
        self.assertIn('"tft/items.json"', self.sync)


# ============================================================================ 2. Node 22 런타임 하네스
ENGINE_HARNESS = r"""
import path from "node:path";
const u = await import("./unified-search.ts");
const DATA = process.argv[2];
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function ids(r) { return r.results.map((h) => h.id); }

u.resetUnifiedSearchCacheForTests();
const loaded = await u.getUnifiedSearchIndex({ dataDir: DATA });
const m = Object.fromEntries(loaded.sources.map((s) => [s.key, s]));
ok("item_count 902 (232-A 메이플 71 편입)", loaded.item_count === 902, loaded.item_count);
ok("sources 11", loaded.sources.length === 11, loaded.sources.length);
ok("11/11 ok", loaded.sources.every((s) => s.status === "ok"), loaded.sources.map((s) => `${s.key}:${s.status}`));
ok("arc-raiders ok 82", m["arc-raiders"].status === "ok" && m["arc-raiders"].count === 82, m["arc-raiders"]);
ok("arc-raiders file", m["arc-raiders"].file === "data/games/arc-raiders/loadout-compare-v2.json", m["arc-raiders"].file);
ok("maplestory ok 71", m["maplestory"].status === "ok" && m["maplestory"].count === 71, m["maplestory"]);
ok("maplestory file", m["maplestory"].file === "data/maplestory/maple-data.json", m["maplestory"].file);
ok("기존 9소스 회귀 없음", m["lol-champions"].count === 173 && m["lol-duos"].count === 432 && m["tft-items"].count === 44 && m["tools"].count === 15, { c: m["lol-champions"].count, d: m["lol-duos"].count, i: m["tft-items"].count, t: m["tools"].count });

const arc = loaded.items.filter((i) => i.type === "arc");
ok("arc items 82", arc.length === 82, arc.length);
const byCat = {};
for (const it of arc) byCat[it.meta && it.meta.cat] = (byCat[it.meta && it.meta.cat] || 0) + 1;
ok("arc cat counts 26/3/10/10/26/7", byCat.weapon === 26 && byCat.shield === 3 && byCat.augment === 10 && byCat.part === 10 && byCat.enemy === 26 && byCat.map === 7, byCat);
ok("arc ids arc-raiders:<cat>:<slug>", arc.every((i) => i.id.startsWith("arc-raiders:") && i.id.split(":").length === 3), arc.slice(0, 3).map((i) => i.id));
ok("arc game/type/hub", arc.every((i) => i.game === "arc-raiders" && i.type === "arc" && i.hub === "arc-raiders"), arc[0]);
ok("arc href tabs", arc.every((i) => i.href === "/arc-raiders/#tab-weapons" || i.href === "/arc-raiders/#tab-maps"), Array.from(new Set(arc.map((i) => i.href))));
const allIds = new Set(loaded.items.map((i) => i.id));
ok("ids unique 902", allIds.size === loaded.items.length, loaded.items.length - allIds.size);
ok("arc 한글명 중복 0", new Set(arc.map((i) => i.title)).size === 82, new Set(arc.map((i) => i.title)).size);
ok("arc 82건 제목 모두 채움", arc.every((i) => typeof i.title === "string" && i.title.length > 0));

// --- 퀸 정확 일치 충돌 1건: ARC 적 Queen/퀸 ↔ LoL 챔피언 Quinn/퀸
let r = u.searchUnifiedIndex(loaded.index, "퀸", { limit: 10 });
ok("퀸 1위 arc-raiders:enemy:queen (stage1 exact)", r.results[0].id === "arc-raiders:enemy:queen" && r.results[0].stage === 1 && r.results[0].match === "exact", r.results.slice(0, 3));
ok("퀸 2위 lol:champion:Quinn", r.results[1].id === "lol:champion:Quinn" && r.results[1].stage === 1, r.results.slice(0, 3));
ok("퀸 ARC subtitle 게임/유형 구분", r.results[0].subtitle.startsWith("ARC 레이더스 · ARC 적"), r.results[0].subtitle);
ok("퀸 두 항목 subtitle 다름", r.results[0].subtitle !== r.results[1].subtitle, [r.results[0].subtitle, r.results[1].subtitle]);
r = u.searchUnifiedIndex(loaded.index, "퀸", { game: "lol", limit: 10 });
ok("?game=lol 퀸 → LoL Quinn 만", r.results[0].id === "lol:champion:Quinn" && r.results.every((h) => h.game === "lol"), r.results.slice(0, 4).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "퀸", { game: "arc-raiders", limit: 10 });
ok("?game=arc-raiders 퀸 → ARC queen", r.results[0].id === "arc-raiders:enemy:queen" && r.results.every((h) => h.game === "arc-raiders" || h.hub === "arc-raiders"), r.results.slice(0, 4).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅋ", { limit: 5 });
ok("ㅋ 1위 arc queen (초성 정확)", r.results[0].id === "arc-raiders:enemy:queen" && r.results[0].match === "chosung_exact", r.results.slice(0, 3));

// --- 구 한글맵명 5건 alias 회수 (ko_audit.resolved[].from)
const LEGACY = [
  ["스페이스포트", "arc-raiders:map:spaceport"],
  ["리븐 타이즈", "arc-raiders:map:riven-tides"],
  ["푸른 관문", "arc-raiders:map:the-blue-gate"],
  ["묻힌 도시", "arc-raiders:map:buried-city"],
  ["펜돌라 패스", "arc-raiders:map:pendola-pass"],
];
for (const [q, id] of LEGACY) {
  const rr = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  ok(`구 한글맵명 ${q} → ${id}`, rr.results[0] && rr.results[0].id === id && rr.results[0].stage === 1 && rr.results[0].matched_field === "alias", rr.results.slice(0, 2));
}
const OFFICIAL = [
  ["댐 전장", "arc-raiders:map:dam-battlegrounds"],
  ["파묻힌 도시", "arc-raiders:map:buried-city"],
  ["우주기지", "arc-raiders:map:spaceport"],
  ["블루 게이트", "arc-raiders:map:the-blue-gate"],
  ["갈라진 물결", "arc-raiders:map:riven-tides"],
  ["스텔라 몬티스", "arc-raiders:map:stella-montis"],
  ["펜돌라 고개", "arc-raiders:map:pendola-pass"],
];
for (const [q, id] of OFFICIAL) {
  const rr = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  ok(`공식맵명 ${q} → ${id}`, rr.results[0] && rr.results[0].id === id && rr.results[0].stage === 1, rr.results.slice(0, 2));
}

// --- 무기·적·증강·파츠·방패 대표 검색
const SAMPLE = [
  ["케틀", "arc-raiders:weapon:kettle"],
  ["와스프", "arc-raiders:enemy:wasp"],
  ["템페스트", "arc-raiders:weapon:tempest"],
  ["경량 실드", "arc-raiders:shield:light"],
  ["확장형 총열", "arc-raiders:part:extended_barrel_ii"],
  ["wasp", "arc-raiders:enemy:wasp"],
  ["queen", "arc-raiders:enemy:queen"],
  ["포탑", "arc-raiders:enemy:turret"],
];
for (const [q, id] of SAMPLE) {
  const rr = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  ok(`대표 검색 ${q} → ${id}`, rr.results[0] && rr.results[0].id === id, rr.results.slice(0, 2));
}
r = u.searchUnifiedIndex(loaded.index, "ㅋㅌ", { limit: 5 });
ok("초성 ㅋㅌ → 케틀·칸토 (arc weapon 상위 2)", r.results.slice(0, 2).every((h) => h.type === "arc" && h.match === "chosung_exact") && new Set(r.results.slice(0, 2).map((h) => h.id)).size === 2, r.results.slice(0, 3).map((h) => h.id));
ok("초성 ㅋㅌ 케틀·칸토 포함", ids(r).includes("arc-raiders:weapon:kettle") && ids(r).includes("arc-raiders:weapon:canto"), ids(r));

// --- ?game=arc-raiders 필터: total == groups 합계
r = u.searchUnifiedIndex(loaded.index, "실드", { game: "arc-raiders", limit: 50 });
const sumG = r.groups.reduce((a, g) => a + g.count, 0);
ok("game=arc-raiders groups sum == total", sumG === r.total && r.total === 3, { sumG, total: r.total, groups: r.groups });
ok("game=arc-raiders 결과 모두 arc", r.results.every((h) => h.game === "arc-raiders" || h.hub === "arc-raiders"), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "아크", { game: "arc-raiders", limit: 50 });
ok("game=arc-raiders 아크 groups sum == total", r.groups.reduce((a, g) => a + g.count, 0) === r.total && r.total >= 2, { total: r.total, groups: r.groups });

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
        cls.harness = cls.src_dir / "harness.mjs"
        cls.harness.write_text(ENGINE_HARNESS, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_arc_82_items_unified_search_831(self):
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(self.harness), str(DATA_DIR)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-6000:])
        mm = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(mm, out[-2000:])
        self.assertEqual(mm.group(1), mm.group(2), out[-2000:])


# ============================================================================ 3. LoL solo games 결판
class LolSoloGamesVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live = json.loads(read(LIVE_TIER))
        cls.duo = json.loads(read(DUO))

    def test_meta_solo_games_source_unavailable(self):
        meta = self.live.get("meta") or {}
        self.assertEqual(meta.get("solo_games_source"), "unavailable")
        self.assertEqual(meta.get("solo_games_checked_at"), "2026-12-29")
        self.assertEqual(meta.get("solo_games_verified_fields"), [])
        self.assertIn("추측", meta.get("solo_games_note", ""))

    def test_no_fabricated_games_fields_on_champions(self):
        champs = self.live["champions"]
        self.assertEqual(len(champs), 173)
        for c in champs:
            self.assertNotIn("games", c, c.get("slug"))
            self.assertNotIn("low_sample", c, c.get("slug"))
            self.assertNotIn("lowSample", c, c.get("slug"))

    def test_duo_low_sample_146_is_the_graduation_basis(self):
        self.assertEqual(self.duo["counts"]["low_sample"], 146)
        self.assertEqual(self.duo["counts"]["low_sample_threshold_games"], 2000)
        low = sum(1 for d in self.duo["duos"] if d["games"] < 2000)
        self.assertEqual(low, 146)


# ============================================================================ 4. 218-A 문서
class DocTests(unittest.TestCase):
    def test_doc_present_with_key_facts(self):
        self.assertTrue(DOC.is_file(), "docs/218a-*.md 없음")
        doc = read(DOC)
        for token in (
            "218-A", "831", "749", "10소스", "82항목", "arc-raiders:enemy:queen", "lol:champion:Quinn",
            "스페이스포트", "리븐 타이즈", "푸른 관문", "묻힌 도시", "펜돌라 패스",
            "solo_games_source", "unavailable", "146쌍", "1.2.422(5)",
        ):
            self.assertIn(token, doc, f"218-A 문서 누락: {token}")


if __name__ == "__main__":
    unittest.main()
