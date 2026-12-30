#!/usr/bin/env python3
"""201-A P0-1 회귀 테스트 — 통합검색 파일 단위 정적 번들 폴백(`unified-search.ts`).

    pytest tests/201a/test_201a_unified_search_per_file_fallback.py -v

검증 층
  1) 정적 계약 — `readJson` 이 개별 파일 missing 일 때만·비명시 호출에서만 `bundledRawFiles`
     파일 단위 폴백 · 깨진 JSON(invalid)은 폴백 안 함 · 라우트 `X-Search-Items` 헤더 유지
  2) Node 22 런타임 하네스 — `/tmp` 시뮬레이션:
     A) 부분 data 디렉터리(마커 `tool-pages.json` 만 존재 → dir non-null): 나머지 6파일 번들 폴백
        → `X-Search-Items` 상당 item_count **273** · **7/8 ok** · `lol-duos` 만 정직한 missing
     B) 완전 빈 data 디렉터리(마커 없음 → dir null): 기존 `<bundled>` 경로 그대로 273 · 7/8 ok
     C) missions.json 만 있는 data 디렉터리(dir non-null): 273 · 7/8 ok
     D) explicit dataDir 명시: 빈 디렉터리 → **8/8 missing · 0건** (폴백 금지) · 없는 경로 → 8/8 missing
        · 부분 디렉터리 → 있는 1파일만 읽음(폴백 금지)
     E) 깨진 JSON(invalid)은 번들로 폴백하지 않는다(invalid 유지 · 나머지 missing 6개만 폴백)
     F) 온전한 data 디렉터리: 디스크 실측 273 · 7/8 ok (기존 동작 회귀 없음)
  3) 4쿼리 실측(하네스) — `ㅅㄱㅌ` 오리아나 · `비번` 7건 · `ㄹㅅㅇ` 8건 · `실버` 10건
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
APP = ROOT / "nextjs-app"
LIB = APP / "src" / "lib"
UNIFIED_TS = LIB / "unified-search.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
SEARCH_ROUTE_TS = APP / "src" / "app" / "api" / "search" / "unified" / "route.ts"
BUNDLED_TS = LIB / "unified-search-bundled.ts"
DATA_DIR = ROOT / "data"

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

DATA_FILES = [
    "game-data/silver-palace/missions.json",
    "game-data/silver-palace/characters.json",
    "game-data/silver-palace/attributes.json",
    "lol/solo-snapshot.json",
    "tft/meta.json",
    "generated/home-alerts-banner.json",
    "tool-pages.json",
]
BUNDLED_KEYS = (
    "silver-palace-missions",
    "silver-palace-characters",
    "silver-palace-attributes",
    "lol-champions",
    "tft-decks",
    "coupons",
    "tools",
)
EXPECTED_OK = {
    "silver-palace-missions": 52,
    "silver-palace-characters": 20,
    "silver-palace-attributes": 7,
    "lol-champions": 173,
    "tft-decks": 11,
    "coupons": 2,
    "tools": 15,
}


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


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


# ============================================================================ 1. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.route = read(SEARCH_ROUTE_TS)
        cls.bundled = read(BUNDLED_TS)

    def test_per_file_fallback_tokens_present(self):
        for token in (
            "function bundledRawValue(key: UnifiedSourceKey)",
            "const bundledFallbackAllowed = bundledRawFiles !== null && (options.allowBundledFallback ?? !dataDir);",
            "const useBundled = dir === null && !dataDir && bundledRawFiles !== null;",
            'if (direct.status === "missing" && bundledFallbackAllowed) {',
            "allowBundledFallback: !options.dataDir && bundledRawFiles !== null,",
            "export async function loadUnifiedDatasets(",
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")
        # 폴백은 missing 일 때만 — invalid(깨진 JSON)는 그대로 돌려준다
        self.assertNotIn('direct.status !== "ok"', self.unified)
        self.assertNotIn('direct.status === "invalid" && bundledFallbackAllowed', self.unified)

    def test_forbidden_tokens_absent_in_code_lines(self):
        code = "\n".join(
            ln for ln in self.unified.splitlines() if not ln.lstrip().startswith(("*", "//", "/*"))
        )
        for forbidden in ("console.", "localStorage", "sessionStorage", "writeFile", "appendFile", "fetch("):
            self.assertNotIn(forbidden, code, f"unified-search.ts 금지 토큰: {forbidden}")

    def test_route_header_and_bundled_registration_unchanged(self):
        for token in (
            "registerBundledUnifiedRawFiles(BUNDLED_UNIFIED_RAW_FILES);",
            'import { BUNDLED_UNIFIED_RAW_FILES } from "@/lib/unified-search-bundled";',
            '"X-Search-Items": String(loaded.item_count)',
            "const loaded = await getUnifiedSearchIndex();",
        ):
            self.assertIn(token, self.route, f"route.ts 누락: {token}")
        for needle in (
            '"silver-palace-missions":',
            '"silver-palace-characters":',
            '"silver-palace-attributes":',
            '"lol-champions":',
            '"tft-decks":',
            "  coupons: couponsBanner,",
            "  tools,",
        ):
            self.assertIn(needle, self.bundled, f"bundled 누락: {needle}")
        # lol-duos 는 번들에 없다(정직한 missing 유지)
        self.assertNotIn("lol-duos", self.bundled)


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
u.registerBundledUnifiedRawFiles({
  "silver-palace-missions": await readJson("game-data/silver-palace/missions.json"),
  "silver-palace-characters": await readJson("game-data/silver-palace/characters.json"),
  "silver-palace-attributes": await readJson("game-data/silver-palace/attributes.json"),
  "lol-champions": await readJson("lol/solo-snapshot.json"),
  "tft-decks": await readJson("tft/meta.json"),
  "coupons": await readJson("generated/home-alerts-banner.json"),
  "tools": await readJson("tool-pages.json"),
});
const EXPECTED_OK = {
  "silver-palace-missions": 52,
  "silver-palace-characters": 20,
  "silver-palace-attributes": 7,
  "lol-champions": 173,
  "tft-decks": 11,
  "coupons": 2,
  "tools": 15,
};
function smap(loaded) { return Object.fromEntries(loaded.sources.map((s) => [s.key, s])); }
// 212-A(PR #373): tft-items 소스가 추가된 9소스 코드에서는 lol-duos · tft-items 둘 다 정직한 missing(7 ok)
// 218-A: ARC Raiders 82항목(arc-raiders) 소스 추가 → 10소스 · lol-duos · tft-items · arc-raiders 정직한 missing(7 ok)
// 232-A: 메이플 스토리 보스 56·직업 15(maplestory) 소스 추가 → 11소스 · lol-duos · tft-items · arc-raiders · maplestory 정직한 missing(7 ok)
const HAS_TFT_ITEMS = __HAS_TFT_ITEMS__;
const HAS_ARC_RAIDERS = __HAS_ARC_RAIDERS__;
const HAS_MAPLESTORY = __HAS_MAPLESTORY__;
const EXPECTED_SOURCES = (HAS_TFT_ITEMS ? 9 : 8) + (HAS_ARC_RAIDERS ? 1 : 0) + (HAS_MAPLESTORY ? 1 : 0);
const EXPECTED_MISSING = ["lol-duos"]
  .concat(HAS_TFT_ITEMS ? ["tft-items"] : [], HAS_ARC_RAIDERS ? ["arc-raiders"] : [], HAS_MAPLESTORY ? ["maplestory"] : []);
function assertSevenOk(label, loaded) {
  const m = smap(loaded);
  ok(label + " sources " + EXPECTED_SOURCES, loaded.sources.length === EXPECTED_SOURCES, loaded.sources.length);
  ok(label + " 7 ok", loaded.sources.filter((s) => s.status === "ok").length === 7, loaded.sources.map((s) => `${s.key}:${s.status}`));
  for (const [key, count] of Object.entries(EXPECTED_OK)) {
    ok(label + " " + key + " ok " + count, m[key].status === "ok" && m[key].count === count, m[key]);
  }
  for (const key of EXPECTED_MISSING) {
    ok(label + " " + key + " honest missing", m[key].status === "missing" && m[key].count === 0, m[key]);
  }
}
function assertQueries(label, loaded) {
  let r = u.searchUnifiedIndex(loaded.index, "ㅅㄱㅌ");
  ok(label + " ㅅㄱㅌ Orianna", r.total >= 1 && r.results[0].id === "lol:champion:Orianna", r.results[0] && r.results[0].id);
  r = u.searchUnifiedIndex(loaded.index, "비번");
  ok(label + " 비번 7", r.total === 7 && r.count === 7, { total: r.total, count: r.count });
  r = u.searchUnifiedIndex(loaded.index, "ㄹㅅㅇ");
  ok(label + " ㄹㅅㅇ 8", r.total === 8 && r.count === 8, { total: r.total, count: r.count });
  r = u.searchUnifiedIndex(loaded.index, "실버");
  ok(label + " 실버 10", r.total === 10 && r.count === 10, { total: r.total, count: r.count });
}

// -------------------------------------------------------------------------- A) 부분 data 디렉터리(dir non-null)
const partial = path.join(TMP, "partial");
await chdir(partial);
delete process.env.NEXA_DATA_DIR;
let dir = await u.resolveUnifiedDataDir();
ok("A partial dir resolved (non-null)", dir === path.join(partial, "data"), dir);
u.resetUnifiedSearchCacheForTests();
let loaded = await u.getUnifiedSearchIndex();
ok("A partial X-Search-Items equiv 273", loaded.item_count === 273, loaded.item_count);
assertSevenOk("A partial", loaded);
ok("A partial data_dir = partial/data", loaded.data_dir === path.join(partial, "data"), loaded.data_dir);
assertQueries("A partial", loaded);
let again = await u.getUnifiedSearchIndex();
ok("A partial cached 273", again.cached === true && again.item_count === 273, { cached: again.cached, item_count: again.item_count });
const directLoad = await u.loadUnifiedDatasets();
ok("A loadUnifiedDatasets() no-arg → 273 equiv sources", directLoad.sources.filter((s) => s.status === "ok").length === 7, directLoad.sources.map((s) => s.status));
ok("A loadUnifiedDatasets() data_dir", directLoad.data_dir === path.join(partial, "data"), directLoad.data_dir);

// -------------------------------------------------------------------------- B) 완전 빈 data 디렉터리(dir null)
const emptydata = path.join(TMP, "emptydata");
await chdir(emptydata);
dir = await u.resolveUnifiedDataDir();
ok("B empty data dir → null (마커 없음)", dir === null, dir);
u.resetUnifiedSearchCacheForTests();
loaded = await u.getUnifiedSearchIndex();
ok("B empty data X-Search-Items equiv 273", loaded.item_count === 273, loaded.item_count);
assertSevenOk("B empty data", loaded);
ok("B empty data data_dir <bundled>", loaded.data_dir === "<bundled>", loaded.data_dir);
assertQueries("B empty data", loaded);

// -------------------------------------------------------------------------- C) missions.json 만 있는 data 디렉터리
const missionsOnly = path.join(TMP, "missions_only");
await chdir(missionsOnly);
dir = await u.resolveUnifiedDataDir();
ok("C missions-only dir resolved", dir === path.join(missionsOnly, "data"), dir);
u.resetUnifiedSearchCacheForTests();
loaded = await u.getUnifiedSearchIndex();
ok("C missions-only 273", loaded.item_count === 273, loaded.item_count);
assertSevenOk("C missions-only", loaded);

// -------------------------------------------------------------------------- D) explicit dataDir 명시 → 폴백 금지
const exEmpty = path.join(TMP, "explicit_empty");
await chdir(partial);
dir = await u.resolveUnifiedDataDir(exEmpty);
ok("D explicit empty dir returned as-is", dir === exEmpty, dir);
u.resetUnifiedSearchCacheForTests();
let ex = await u.getUnifiedSearchIndex({ dataDir: exEmpty });
ok("D explicit empty → 0 items", ex.item_count === 0, ex.item_count);
ok("D explicit empty → " + EXPECTED_SOURCES + "/" + EXPECTED_SOURCES + " missing", ex.sources.length === EXPECTED_SOURCES && ex.sources.every((s) => s.status === "missing" && s.count === 0), ex.sources.map((s) => `${s.key}:${s.status}`));
let exLoaded = await u.loadUnifiedDatasets(exEmpty);
ok("D explicit empty loadUnifiedDatasets " + EXPECTED_SOURCES + "/" + EXPECTED_SOURCES + " missing", exLoaded.sources.length === EXPECTED_SOURCES && exLoaded.sources.every((s) => s.status === "missing" && s.count === 0), exLoaded.sources.map((s) => s.status));
ok("D explicit empty data_dir", exLoaded.data_dir === exEmpty, exLoaded.data_dir);

const missingPath = path.join(TMP, "does-not-exist");
u.resetUnifiedSearchCacheForTests();
let exMissing = await u.getUnifiedSearchIndex({ dataDir: missingPath });
ok("D explicit nonexistent → 0 items · " + EXPECTED_SOURCES + "/" + EXPECTED_SOURCES + " missing", exMissing.item_count === 0 && exMissing.sources.length === EXPECTED_SOURCES && exMissing.sources.every((s) => s.status === "missing" && s.count === 0), exMissing.sources.map((s) => s.status));
let exMissingLoad = await u.loadUnifiedDatasets(missingPath);
ok("D explicit nonexistent data_dir null · " + EXPECTED_SOURCES + " sources missing", exMissingLoad.data_dir === null && exMissingLoad.sources.length === EXPECTED_SOURCES && exMissingLoad.sources.every((s) => s.status === "missing" && s.count === 0), exMissingLoad.data_dir);

// explicit 부분 디렉터리 — 디스크에 있는 tool-pages.json 1개만 읽고 나머지는 폴백하지 않는다
u.resetUnifiedSearchCacheForTests();
let exPartial = await u.getUnifiedSearchIndex({ dataDir: path.join(partial, "data") });
const exPartialMap = smap(exPartial);
ok("D explicit partial → tools만 ok 15", exPartialMap["tools"].status === "ok" && exPartialMap["tools"].count === 15, exPartialMap["tools"]);
ok("D explicit partial → 나머지 " + (EXPECTED_SOURCES - 1) + " missing", exPartial.sources.filter((s) => s.status === "missing").length === EXPECTED_SOURCES - 1, exPartial.sources.map((s) => `${s.key}:${s.status}`));
ok("D explicit partial → items < 273 (번들 폴백 0)", exPartial.item_count > 0 && exPartial.item_count < 273, exPartial.item_count);

// -------------------------------------------------------------------------- E) 깨진 JSON(invalid)은 폴백 안 함
const broken = path.join(TMP, "broken");
await chdir(broken);
dir = await u.resolveUnifiedDataDir();
ok("E broken dir resolved", dir === path.join(broken, "data"), dir);
u.resetUnifiedSearchCacheForTests();
loaded = await u.getUnifiedSearchIndex();
const bm = smap(loaded);
ok("E broken tools status invalid", bm["tools"].status === "invalid" && bm["tools"].count === 0, bm["tools"]);
ok("E broken 나머지 6 ok + duos" + (HAS_TFT_ITEMS ? "/tft-items" : "") + (HAS_ARC_RAIDERS ? "/arc-raiders" : "") + (HAS_MAPLESTORY ? "/maplestory" : "") + " missing", loaded.sources.filter((s) => s.status === "ok").length === 6 && bm["lol-duos"].status === "missing" && (!HAS_TFT_ITEMS || bm["tft-items"].status === "missing") && (!HAS_ARC_RAIDERS || bm["arc-raiders"].status === "missing") && (!HAS_MAPLESTORY || bm["maplestory"].status === "missing"), loaded.sources.map((s) => `${s.key}:${s.status}`));
ok("E broken item_count = 273 - tools(15) = 258", loaded.item_count === 258, loaded.item_count);

// -------------------------------------------------------------------------- F) 온전한 data 디렉터리(회귀 없음)
const full = path.join(TMP, "full");
await chdir(full);
dir = await u.resolveUnifiedDataDir();
ok("F full dir resolved", dir === path.join(full, "data"), dir);
u.resetUnifiedSearchCacheForTests();
loaded = await u.getUnifiedSearchIndex();
ok("F full 273", loaded.item_count === 273, loaded.item_count);
assertSevenOk("F full", loaded);
assertQueries("F full", loaded);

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

        # 모듈 사본(타입 스트립 import 용)
        cls.src_dir = cls.tmp / "harness-src"
        cls.src_dir.mkdir()
        (cls.src_dir / "search.ts").write_text(read(SEARCH_TS), encoding="utf-8")
        (cls.src_dir / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
        unified = read(UNIFIED_TS).replace('from "./search"', 'from "./search.ts"')
        (cls.src_dir / "unified-search.ts").write_text(unified, encoding="utf-8")

        # A) 부분 data 디렉터리 — 마커(tool-pages.json) 1개만 존재
        copy_file("tool-pages.json", cls.tmp / "partial")
        # B) 완전 빈 data 디렉터리
        (cls.tmp / "emptydata" / "data").mkdir(parents=True)
        # C) missions.json 만 존재
        copy_file("game-data/silver-palace/missions.json", cls.tmp / "missions_only")
        # D) explicit 빈 디렉터리
        (cls.tmp / "explicit_empty").mkdir()
        # E) 깨진 JSON
        broken = cls.tmp / "broken" / "data"
        broken.mkdir(parents=True)
        (broken / "tool-pages.json").write_text("{broken", encoding="utf-8")
        # F) 온전한 data 디렉터리
        for rel in DATA_FILES:
            copy_file(rel, cls.tmp / "full")
        # cwd/../data 후보가 우연히 존재하지 않도록 tmp 루트에는 data/ 를 만들지 않는다
        assert not (cls.tmp / "data").exists()

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_partial_data_dir_falls_back_per_file_and_explicit_stays_missing(self):
        harness = self.src_dir / "harness.mjs"
        # chdir helper 정의를 하네스 import 아래에 주입
        body = (
            'import { promises as fs } from "node:fs";\n'
            'import path from "node:path";\n'
            "async function chdir(dir) { process.chdir(dir); }\n"
            + ENGINE_HARNESS.replace('import { promises as fs } from "node:fs";\nimport path from "node:path";\n', "")
            .replace("__HAS_TFT_ITEMS__", "true" if '"tft-items"' in read(UNIFIED_TS) and '"tft/items.json"' in read(UNIFIED_TS) else "false")
            .replace("__HAS_ARC_RAIDERS__", "true" if '"arc-raiders"' in read(UNIFIED_TS) and '"games/arc-raiders/loadout-compare-v2.json"' in read(UNIFIED_TS) else "false")
            .replace("__HAS_MAPLESTORY__", "true" if '"maplestory"' in read(UNIFIED_TS) and '"maplestory/maple-data.json"' in read(UNIFIED_TS) else "false")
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
        self.assertGreaterEqual(int(m.group(1)), 75, out[-500:])


if __name__ == "__main__":
    unittest.main()
