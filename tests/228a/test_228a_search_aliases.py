#!/usr/bin/env python3
"""228-A 통합검색 한국 게이머 줄임말 별칭 확장 회귀 테스트.

    python3 -m pytest tests/228a/test_228a_search_aliases.py -v

검증 층
  1) 정적 계약 — `unified-search.ts` 의 `LOL_CHAMPION_KO_ALIASES`(≥30건 별칭) ·
     `buildLolChampionItems` 가 이 맵을 기존 별칭 뒤에 붙임 · 항목 수는 그대로(별칭은 항목을 늘리지 않음).
  2) Node 22 런타임 하네스(실데이터) — item_count 902 유지 · 별칭 67건 전부 `?game=lol` 정확 일치 1위
     · 파생 초성(예 ㅂㅊ→블츠, ㅌㅍ→트페)이 chosung_exact(alias)
     · 218-A/212-A/175-A 고정 순위 무회귀(퀸 1위 ARC queen → Quinn 2위 · 케틀 1위 ARC kettle ·
       ㅋㅌ 상위 2 ARC 케틀·칸토 · ㅇㅅ 1위 Ashe · ㅌㅈ 1위 탐정).
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
LIB = ROOT / "nextjs-app" / "src" / "lib"
UNIFIED_TS = LIB / "unified-search.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
DATA_DIR = ROOT / "data"

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


def alias_map(text: str) -> dict[str, list[str]]:
    """LOL_CHAMPION_KO_ALIASES 객체 리터럴만 읽어 {id: [aliases]} 로 돌려준다."""
    m = re.search(r"export const LOL_CHAMPION_KO_ALIASES\b[^=]*=\s*\{(.*?)\n\};", text, re.S)
    assert m, "LOL_CHAMPION_KO_ALIASES 를 찾지 못했습니다"
    out: dict[str, list[str]] = {}
    for key, body in re.findall(r"([A-Za-z]+)\s*:\s*\[([^\]]*)\]", m.group(1)):
        out[key] = re.findall(r'"([^"]+)"', body)
    return out


class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.unified = read(UNIFIED_TS)
        cls.aliases = alias_map(cls.unified)

    def test_alias_map_has_30_plus_korean_abbreviations(self) -> None:
        flat = [a for arr in self.aliases.values() for a in arr]
        self.assertGreaterEqual(len(flat), 30, f"별칭 30건 미만: {len(flat)}")
        self.assertGreaterEqual(len(self.aliases), 30, f"대상 챔피언 30명 미만: {len(self.aliases)}")
        self.assertEqual(len(flat), len(set(flat)), "별칭 중복")
        for key, arr in self.aliases.items():
            self.assertRegex(key, r"^[A-Za-z]+$")
            self.assertTrue(arr and all(a.strip() and a == a.strip() for a in arr), key)
            for a in arr:
                self.assertNotRegex(a, r"\s", f"{key} 별칭에 공백: {a!r}")
                # 초성만 따로 적지 않는다 — initials 로 자동 파생되므로 실제 한글 별칭이어야 한다.
                self.assertFalse(re.fullmatch(r"[ㄱ-ㅎ]+", a), f"{key} 초성-only 별칭: {a}")

    def test_builder_appends_alias_map_to_champion_aliases(self) -> None:
        self.assertIn("const koAliases = LOL_CHAMPION_KO_ALIASES[id] ?? [];", self.unified)
        self.assertIn("[id, id.toLowerCase(), titleEn, name, ...tags, ...koAliases].filter(Boolean)", self.unified)

    def test_collision_sensitive_names_excluded(self) -> None:
        # ARC 무기 '케틀'(weapon:kettle)·'칸토' 와 218-A 고정 순위를 지키기 위해 뺀 값들.
        flat = {a for arr in self.aliases.values() for a in arr}
        for banned in ("케틀", "카타", "리신", "신짜오", "탐켄치"):
            self.assertNotIn(banned, flat, banned)
        for banned_id in ("Caitlyn", "Katarina", "LeeSin"):
            self.assertNotIn(banned_id, self.aliases)


ENGINE_HARNESS = r"""
const u = await import("./unified-search.ts");
const DATA = process.argv[2];
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
u.resetUnifiedSearchCacheForTests();
const loaded = await u.getUnifiedSearchIndex({ dataDir: DATA });
ok("item_count 902 유지(별칭은 항목을 늘리지 않음 · 232-A 메이플 71 편입)", loaded.item_count === 902, loaded.item_count);
const map = u.LOL_CHAMPION_KO_ALIASES;
const entries = Object.entries(map);
const flat = entries.flatMap(([id, arr]) => arr.map((a) => [id, a]));
ok("별칭 30건+", flat.length >= 30, flat.length);
ok("대상 챔피언 30명+", entries.length >= 30, entries.length);

let bad = [];
for (const [id, a] of flat) {
  const r = u.searchUnifiedIndex(loaded.index, a, { game: "lol", limit: 3 });
  const top = r.results[0];
  if (!top || top.id !== "lol:champion:" + id || top.stage !== 1 || top.match !== "exact" || top.matched_field !== "alias") {
    bad.push([id, a, top && top.id, top && top.stage, top && top.match]);
  }
}
ok("별칭 전부 ?game=lol 정확 일치 1위(alias)", bad.length === 0, bad.slice(0, 5));

// 대표 별칭 — 통합검색 전체에서도 1위
for (const [a, id] of [["블츠", "Blitzcrank"], ["말파", "Malphite"], ["판테", "Pantheon"], ["트페", "TwistedFate"], ["아우솔", "AurelionSol"], ["그브", "Graves"]]) {
  const r = u.searchUnifiedIndex(loaded.index, a, { limit: 3 });
  ok("대표 별칭 " + a + " → " + id, r.results[0] && r.results[0].id === "lol:champion:" + id && r.results[0].stage === 1 && r.results[0].match === "exact", r.results.slice(0, 2).map((h) => h.id));
}

// 파생 초성 — 별칭의 initials 로 자동 적중(초성만 따로 저장하지 않는다)
for (const [q, id] of [["ㅂㅊ", "Blitzcrank"], ["ㅌㅍ", "TwistedFate"], ["ㄱㅍ", "Gangplank"], ["ㅇㅇㅅ", "AurelionSol"]]) {
  const r = u.searchUnifiedIndex(loaded.index, q, { game: "lol", limit: 5 });
  const hit = r.results.find((h) => h.id === "lol:champion:" + id);
  ok("파생 초성 " + q + " → " + id + " chosung_exact(alias)", !!hit && hit.stage === 2 && hit.match === "chosung_exact" && hit.matched_field === "alias", hit && [hit.match, hit.matched_field]);
}

// 218-A / 212-A / 175-A 고정 순위 무회귀
let r = u.searchUnifiedIndex(loaded.index, "퀸", { limit: 5 });
ok("퀸 1위 arc-raiders:enemy:queen", r.results[0] && r.results[0].id === "arc-raiders:enemy:queen" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
ok("퀸 2위 lol:champion:Quinn", r.results[1] && r.results[1].id === "lol:champion:Quinn" && r.results[1].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "케틀", { limit: 5 });
ok("케틀 1위 arc-raiders:weapon:kettle", r.results[0] && r.results[0].id === "arc-raiders:weapon:kettle", r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅋㅌ", { limit: 5 });
ok("초성 ㅋㅌ 상위 2 ARC 케틀·칸토(chosung_exact)", r.results.slice(0, 2).length === 2 && r.results.slice(0, 2).every((h) => h.type === "arc" && h.match === "chosung_exact") && new Set(r.results.slice(0, 2).map((h) => h.id)).size === 2, r.results.slice(0, 3).map((h) => h.id + ":" + h.match));
r = u.searchUnifiedIndex(loaded.index, "ㅋ", { limit: 5 });
ok("초성 ㅋ 1위 arc queen(chosung_exact)", r.results[0] && r.results[0].id === "arc-raiders:enemy:queen" && r.results[0].match === "chosung_exact", r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅇㅅ", { limit: 5 });
ok("초성 ㅇㅅ 1위 Ashe(chosung_exact)", r.results[0] && r.results[0].id === "lol:champion:Ashe" && r.results[0].match === "chosung_exact" && r.results[0].matched_field === "title", r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㅌㅈ", { limit: 5 });
ok("초성 ㅌㅈ 1위 탐정(chosung_exact)", r.results[0] && r.results[0].id === "silver-palace:character:detective" && r.results[0].match === "chosung_exact", r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㅅㅂㅍㄹㅅ");
ok("ㅅㅂㅍㄹㅅ 0건 유지", r.total === 0 && r.count === 0, r.total);
r = u.searchUnifiedIndex(loaded.index, "ㄹㅅㅇ", { limit: 50 });
ok("ㄹㅅㅇ total 30 유지", r.total === 30 && r.results[0].id === "lol:champion:Lucian", { total: r.total, top: r.results[0] && r.results[0].id });
r = u.searchUnifiedIndex(loaded.index, "ㅅㄱㅌ", { limit: 5 });
ok("ㅅㄱㅌ 1위 Orianna 유지", r.results[0] && r.results[0].id === "lol:champion:Orianna" && r.results[0].match === "chosung_prefix", r.results[0]);

console.log(`SUMMARY ${checks - failures}/${checks} passed failures=${failures}`);
process.exit(failures === 0 ? 0 : 1);
"""


class NodeRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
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
    def tearDownClass(cls) -> None:
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_korean_abbreviations_runtime(self) -> None:
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(self.harness), str(DATA_DIR)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-4000:])
        mm = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(mm, out[-2000:])
        self.assertEqual(mm.group(1), mm.group(2), out[-2000:])


if __name__ == "__main__":
    unittest.main()
