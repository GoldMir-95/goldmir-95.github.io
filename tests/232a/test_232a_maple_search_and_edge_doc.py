#!/usr/bin/env python3
"""232-A 회귀 테스트 — Googlebot UA 엣지 실측 문서 · 메이플 통합검색 11번째 소스(831→902) · 보스 줄임말/TFT 약어 · 스테일 4종 정합.

    python3 -m pytest tests/232a -v

검증 층
  1) 문서 `docs/232a-sitemap-edge-and-ops-sql.md` — Googlebot UA 실측 토큰(HTTP/2 200 · content-type ·
     cf-ray · cf-mitigated 없음 · 155 URL · 90,598 B) · 229-A SQL 문서 링크 참조(이 문서에 ```sql 블록 0개)
  2) 데이터 `data/maplestory/maple-data.json` — bosses 56 · jobs 15 · patch 1.2.422(5) ·
     허브 `site/extra/maplestory/index.html` `#maple-data` 와 bosses·jobs·patch 깊은 동등(허브 SSOT)
  3) 정적 계약 — unified-search.ts(UNIFIED_GAMES·UNIFIED_TYPES·UNIFIED_DATA_FILES·UnifiedSourceKey·
     buildMaplestoryItems · MAPLESTORY_BOSS_KO_ALIASES · MAPLESTORY_JOB_KO_ALIASES · TFT_ITEM_KO_ALIASES) ·
     unified-search-bundled.ts 정적 import · sync-search-data.mjs EXTRA_SEARCH_DATA_FILES ·
     스테일 4종(069e·071e·072e·073e) 모듈 레벨 sys.exit 0 · run_checks/test 함수 존재
  4) Node 22 런타임 하네스(실데이터) — item_count 902 · sources 11/11 ok · maplestory 71(보스 56·직업 15) ·
     별칭(카벨·스데·루윌·검마·세렌·칼로스·카링·하매·카쿰·카파풀·불독·썬콜·듀블·나로·보마·패파·닼나) ·
     TFT 약어(구인수·인피·쇼진·워모그·가갑 · 보충 무한·구인·워모·레드·데스캡) ·
     고정 순위 무회귀(퀸·케틀·ㅋㅌ·블츠·트페·ㅂㅊ·ㅇㅅ·ㅌㅈ·ㄹㅅㅇ·ㅅㄱㅌ) · ?game=maplestory 필터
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
MAPLE_JSON = DATA_DIR / "maplestory" / "maple-data.json"
MAPLE_HUB = ROOT / "site" / "extra" / "maplestory" / "index.html"
DOC = ROOT / "docs" / "232a-sitemap-edge-and-ops-sql.md"
DOC_229A = ROOT / "docs" / "229a-guide-freshness-and-ops-sql.md"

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


def hub_maple_data() -> dict:
    html = read(MAPLE_HUB)
    i = html.find('id="maple-data"')
    assert i != -1, "허브 #maple-data 없음"
    j = html.find("</script>", i)
    return json.loads(html[html.find(">", i) + 1 : j])


# ============================================================================ 1. 문서
class DocTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = read(DOC)

    def test_edge_measurement_tokens(self):
        for token in (
            "232-A", "Googlebot/2.1", "https://tierq.pages.dev/sitemap.xml", "https://tierq.pages.dev/robots.txt",
            "HTTP/2 200", "application/xml; charset=utf-8", "text/plain; charset=utf-8",
            "cloudflare", "cf-ray", "cf-mitigated", "90,598", "155",
        ):
            self.assertIn(token, self.doc, f"232-A 문서 누락: {token}")

    def test_ops_sql_referenced_not_copied(self):
        self.assertIn("docs/229a-guide-freshness-and-ops-sql.md", self.doc)
        for anchor in ("§2.2", "§2.3"):
            self.assertIn(anchor, self.doc)
        self.assertNotIn("```sql", self.doc, "운영 SQL 을 이 문서에 복사하면 안 됩니다(229-A 문서 참조)")
        self.assertTrue(DOC_229A.is_file())

    def test_maple_and_tft_summary_tokens(self):
        for token in (
            "10 → 11소스", "831", "902", "71", "56", "15", "카벨", "스데", "루윌", "검마", "세렌", "칼로스", "카링",
            "구인수", "인피", "쇼진", "워모그", "가갑", "무한", "구인", "워모", "레드", "데스캡", "069e", "071e", "072e", "073e",
        ):
            self.assertIn(token, self.doc, f"232-A 문서 누락: {token}")


# ============================================================================ 2. 메이플 데이터
class MapleDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(read(MAPLE_JSON))
        cls.hub = hub_maple_data()

    def test_shape_and_counts(self):
        d = self.data
        self.assertEqual(d["schema_version"], 1)
        self.assertEqual(d["game"], "maplestory")
        self.assertEqual(d["source"], "site/extra/maplestory/index.html#maple-data")
        self.assertEqual(d["counts"], {"bosses": 56, "jobs": 15})
        self.assertEqual(len(d["bosses"]), 56)
        self.assertEqual(len(d["jobs"]), 15)
        self.assertEqual(d["patch"]["current"], "1.2.422(5)")

    def test_matches_hub_ssot(self):
        # 허브 #maple-data 가 SSOT — 사본이 어긋나면 허브 변경 뒤 재추출이 필요하다.
        self.assertEqual(self.data["bosses"], self.hub["bosses"])
        self.assertEqual(self.data["jobs"], self.hub["jobs"])
        self.assertEqual(self.data["patch"], self.hub["patch"])

    def test_unique_boss_difficulty_pairs(self):
        pairs = [(b["n"], b["d"]) for b in self.data["bosses"]]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertEqual({b["d"] for b in self.data["bosses"]}, {"노멀", "하드", "카오스", "이지", "익스트림"})
        self.assertEqual(sum(1 for b in self.data["bosses"] if b.get("cyc") == "month"), 2)  # 검은 마법사 하드·익스트림


# ============================================================================ 3. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.unified = read(UNIFIED_TS)
        cls.bundled = read(BUNDLED_TS)
        cls.sync = read(SYNC_SCRIPT)

    def test_games_types_labels(self):
        self.assertEqual(
            ts_array(self.unified, "UNIFIED_GAMES"),
            ["lol", "tft", "silver-palace", "arc-raiders", "maplestory", "codes", "tools"],
        )
        self.assertEqual(
            ts_array(self.unified, "UNIFIED_TYPES"),
            ["champion", "duo", "deck", "item", "mission", "character", "coupon", "tool", "arc", "maple"],
        )
        self.assertIn('maplestory: "메이플스토리"', self.unified)
        self.assertIn('maple: "메이플스토리"', self.unified)

    def test_source_registration_and_builder(self):
        for token in (
            'maplestory: "maplestory/maple-data.json"',
            '| "maplestory"',
            'readSource("maplestory"',
            "export function buildMaplestoryItems(",
            "...buildMaplestoryItems(datasets.maplestoryBosses, datasets.maplestoryJobs, datasets.maplestoryPatch)",
            "maplestoryBosses: [],",
            "maplestoryJobs: [],",
            "maplestoryPatch: null,",
            "export const MAPLESTORY_BOSS_KO_ALIASES",
            "export const MAPLESTORY_JOB_KO_ALIASES",
            "export const TFT_ITEM_KO_ALIASES",
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")

    def test_alias_maps_content(self):
        for alias in ('"카벨"', '"스데"', '"루윌"', '"검마"', '"세렌"', '"칼로스"', '"하매"', '"카쿰"', '"카파풀"', '"가엔슬"'):
            self.assertIn(alias, self.unified, f"보스 별칭 누락: {alias}")
        for alias in ('"불독"', '"썬콜"', '"듀블"', '"나로"', '"보마"', '"패파"', '"닼나"'):
            self.assertIn(alias, self.unified, f"직업 별칭 누락: {alias}")
        for alias in ('"무한"', '"구인"', '"워모"', '"레드"', '"데스캡"'):
            self.assertIn(alias, self.unified, f"TFT 약어 보충 누락: {alias}")
        # 카링은 제목 자체가 짧은 이름이라 별칭 맵에 넣지 않는다(초성·접두 자동 파생).
        block = re.search(r"MAPLESTORY_BOSS_KO_ALIASES[^=]*=\s*\{(.*?)\n\};", self.unified, re.S)
        self.assertIsNotNone(block)
        self.assertNotIn("카링", block.group(1))

    def test_bundled_and_sync_include_maplestory(self):
        self.assertIn('import maplestoryData from "../../../data/maplestory/maple-data.json";', self.bundled)
        self.assertIn("maplestory: maplestoryData,", self.bundled)
        self.assertIn('"maplestory/maple-data.json"', self.sync)

    def test_stale_tests_four_are_collectable_and_run_directly(self):
        for name in ("069e", "071e", "072e", "073e"):
            path = ROOT / "tests" / name / f"test_{name}.py"
            text = read(path)
            self.assertIn("def run_checks():", text, f"{name}: run_checks 함수 필요")
            self.assertRegex(text, rf"(?m)^def test_{name}_aligned\(\):", f"{name}: pytest 수집용 test 함수 필요")
            self.assertNotRegex(text, r"(?m)^\s{0,3}sys\.exit\(", f"{name}: 모듈 레벨 sys.exit 금지")
            self.assertIn('if __name__ == "__main__":', text, f"{name}: 직접 실행 진입점 유지")


# ============================================================================ 4. Node 22 런타임 하네스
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
const m = Object.fromEntries(loaded.sources.map((s) => [s.key, s]));
ok("item_count 902", loaded.item_count === 902, loaded.item_count);
ok("sources 11", loaded.sources.length === 11, loaded.sources.length);
ok("11/11 ok", loaded.sources.every((s) => s.status === "ok"), loaded.sources.map((s) => `${s.key}:${s.status}`));
ok("maplestory ok 71", m["maplestory"].status === "ok" && m["maplestory"].count === 71, m["maplestory"]);
ok("maplestory file", m["maplestory"].file === "data/maplestory/maple-data.json", m["maplestory"].file);
ok("기존 10소스 회귀 없음", m["lol-champions"].count === 173 && m["lol-duos"].count === 432 && m["tft-items"].count === 44 && m["arc-raiders"].count === 82 && m["tools"].count === 15);

const maple = loaded.items.filter((i) => i.type === "maple");
ok("maple items 71", maple.length === 71, maple.length);
const byCat = {};
for (const it of maple) byCat[it.meta && it.meta.cat] = (byCat[it.meta && it.meta.cat] || 0) + 1;
ok("maple cat 56/15", byCat.boss === 56 && byCat.job === 15, byCat);
ok("maple ids maplestory:<cat>:<slug>", maple.every((i) => i.id.startsWith("maplestory:") && i.id.split(":").length === 3), maple.slice(0, 2).map((i) => i.id));
ok("maple game/type/hub", maple.every((i) => i.game === "maplestory" && i.type === "maple" && i.hub === "maplestory"), maple[0]);
ok("maple href", maple.every((i) => i.href === "/maplestory/#tab-boss" || i.href === "/maplestory/#tab-jobs"), Array.from(new Set(maple.map((i) => i.href))));
ok("maple patch 1.2.422(5)", maple.every((i) => i.meta && i.meta.patch === "1.2.422(5)"), maple[0] && maple[0].meta);
ok("boss 56 unique ids", new Set(maple.filter((i) => i.meta.cat === "boss").map((i) => i.id)).size === 56);
ok("job 15 unique ids", new Set(maple.filter((i) => i.meta.cat === "job").map((i) => i.id)).size === 15);
ok("all ids unique 902", new Set(loaded.items.map((i) => i.id)).size === 902);
ok("boss titles all non-empty", maple.filter((i) => i.meta.cat === "boss").every((i) => typeof i.title === "string" && i.title.length > 0 && i.subtitle.startsWith("메이플스토리 · 보스")));
ok("job subtitles", maple.filter((i) => i.meta.cat === "job").every((i) => i.subtitle.startsWith("메이플스토리 · 직업")));

const hardSeowoo = maple.find((i) => i.id === "maplestory:boss:스우-하드");
ok("하드 스우 item", !!hardSeowoo && hardSeowoo.title === "스우" && hardSeowoo.subtitle.includes("하드") && hardSeowoo.subtitle.includes("Lv.190") && hardSeowoo.meta.crystal === 48900000 && hardSeowoo.meta.difficulty_key === "hard", hardSeowoo);
const chaosVell = maple.find((i) => i.id === "maplestory:boss:벨룸-카오스");
ok("카오스 벨룸 meta", !!chaosVell && chaosVell.meta.difficulty === "카오스" && chaosVell.meta.lv === 180 && chaosVell.meta.crystal === 4640000, chaosVell && chaosVell.meta);
const blackMageHard = maple.find((i) => i.id === "maplestory:boss:검은 마법사-하드");
ok("검은 마법사 하드 monthly max 6", !!blackMageHard && blackMageHard.meta.cycle === "month" && blackMageHard.meta.max_party === 6, blackMageHard && blackMageHard.meta);
const bishop = maple.find((i) => i.id === "maplestory:job:bishop");
ok("비숍 job", !!bishop && bishop.title === "비숍" && bishop.href === "/maplestory/#tab-jobs" && bishop.meta.cat === "job", bishop);
const firePoison = maple.find((i) => i.id === "maplestory:job:f-p");
ok("아크메이지(불,독) slug f-p", !!firePoison && firePoison.title === "아크메이지(불,독)", firePoison && firePoison.title);
const iceLight = maple.find((i) => i.id === "maplestory:job:i-l");
ok("아크메이지(썬,콜) slug i-l", !!iceLight && iceLight.title === "아크메이지(썬,콜)", iceLight && iceLight.title);

const ALIAS = [
  ["카벨", "maplestory:boss:벨룸-카오스"],
  ["하매", "maplestory:boss:매그너스-하드"],
  ["카쿰", "maplestory:boss:자쿰-카오스"],
  ["카파풀", "maplestory:boss:파풀라투스-카오스"],
  ["불독", "maplestory:job:f-p"],
  ["썬콜", "maplestory:job:i-l"],
  ["듀블", "maplestory:job:db"],
  ["나로", "maplestory:job:nl"],
  ["보마", "maplestory:job:bm"],
  ["패파", "maplestory:job:pf"],
  ["닼나", "maplestory:job:dk"],
];
for (const [q, id] of ALIAS) {
  const r = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  ok(`별칭 ${q} → ${id}`, r.results[0] && r.results[0].id === id && r.results[0].stage === 1 && r.results[0].match === "exact", r.results.slice(0, 2).map((h) => h.id));
}
let r = u.searchUnifiedIndex(loaded.index, "스데", { limit: 10 });
ok("스데 → 스우 하드 · 데미안 하드", r.total === 2 && JSON.stringify(r.results.map((h) => h.id).sort()) === JSON.stringify(["maplestory:boss:데미안-하드", "maplestory:boss:스우-하드"]), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "루윌", { limit: 10 });
ok("루윌 → 루시드 하드 · 윌 하드", r.total === 2 && JSON.stringify(r.results.map((h) => h.id).sort()) === JSON.stringify(["maplestory:boss:루시드-하드", "maplestory:boss:윌-하드"]), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "검마", { limit: 10 });
ok("검마 1위 하드 검은 마법사", r.results[0] && r.results[0].id === "maplestory:boss:검은 마법사-하드" && r.results[0].stage === 1 && r.results[0].match === "exact", r.results.slice(0, 3).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "익검마", { limit: 5 });
ok("익검마 → 익스트림 검은 마법사", r.results[0] && r.results[0].id === "maplestory:boss:검은 마법사-익스트림" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "세렌", { limit: 10 });
ok("세렌 → 선택받은 세렌 3난이도", r.total === 3 && r.results.every((h) => h.id.startsWith("maplestory:boss:선택받은 세렌-") && h.stage === 1), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "칼로스", { limit: 10 });
ok("칼로스 → 감시자 칼로스 4난이도", r.total === 4 && r.results.every((h) => h.id.startsWith("maplestory:boss:감시자 칼로스-") && h.stage === 1), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "카링", { limit: 10 });
ok("카링 → 카링 4난이도(제목 일치)", r.total === 4 && r.results[0].id === "maplestory:boss:카링-노멀" && r.results.every((h) => h.stage === 1 && h.match === "exact" && h.matched_field === "title"), r.results.map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "하드 스우", { limit: 5 });
ok("하드 스우 → 스우-하드", r.results[0] && r.results[0].id === "maplestory:boss:스우-하드" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "아크메이지", { limit: 5 });
ok("아크메이지 → 불독·썬콜", r.total === 2 && r.results.every((h) => h.id === "maplestory:job:f-p" || h.id === "maplestory:job:i-l"), r.results.map((h) => h.id));

r = u.searchUnifiedIndex(loaded.index, "스우", { game: "maplestory", limit: 50 });
ok("game=maplestory 스우 total 3 · groups sum==total", r.total === 3 && r.groups.reduce((a, g) => a + g.count, 0) === r.total && r.results.every((h) => h.game === "maplestory"), { total: r.total, groups: r.groups });
r = u.searchUnifiedIndex(loaded.index, "전사", { game: "maplestory", limit: 50 });
ok("game=maplestory 전사 → 전사 3직업", r.total === 3 && r.results.every((h) => h.id.startsWith("maplestory:job:")), r.results.map((h) => h.id));

const TFT = [
  ["구인수", "DA_GuinsoosRageblade"], ["인피", "DA_InfinityEdge"], ["쇼진", "DA_SpearOfShojin"],
  ["워모그", "DA_WarmogsArmor"], ["가갑", "DA_GargoyleStoneplate"],
  ["무한", "DA_InfinityEdge"], ["구인", "DA_GuinsoosRageblade"], ["워모", "DA_WarmogsArmor"], ["데스캡", "DA_RabadonsDeathcap"],
];
for (const [q, id] of TFT) {
  const rr = u.searchUnifiedIndex(loaded.index, q, { limit: 5 });
  ok(`TFT 약어 ${q} → ${id}`, rr.results[0] && rr.results[0].id === "tft:item:" + id && rr.results[0].stage === 1, rr.results.slice(0, 2).map((h) => h.id));
}
r = u.searchUnifiedIndex(loaded.index, "레드", { limit: 5 });
ok("TFT 약어 레드 → 붉은 덩굴정령 1위", r.results[0] && r.results[0].id === "tft:item:DA_RedBuff" && r.results[0].stage === 1 && r.results[0].match === "exact", r.results.slice(0, 2).map((h) => h.id));

r = u.searchUnifiedIndex(loaded.index, "퀸", { limit: 5 });
ok("퀸 1위 arc queen · 2위 lol Quinn", r.results[0].id === "arc-raiders:enemy:queen" && r.results[1].id === "lol:champion:Quinn" && r.results[0].stage === 1 && r.results[1].stage === 1, r.results.slice(0, 3).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "케틀", { limit: 5 });
ok("케틀 1위 arc kettle", r.results[0].id === "arc-raiders:weapon:kettle" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅋㅌ", { limit: 5 });
ok("ㅋㅌ 상위 2 ARC 케틀·칸토", r.results.slice(0, 2).length === 2 && r.results.slice(0, 2).every((h) => h.type === "arc" && h.match === "chosung_exact") && new Set(r.results.slice(0, 2).map((h) => h.id)).size === 2, r.results.slice(0, 3).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "블츠", { limit: 5 });
ok("블츠 1위 Blitzcrank", r.results[0].id === "lol:champion:Blitzcrank" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "트페", { limit: 5 });
ok("트페 1위 TwistedFate", r.results[0].id === "lol:champion:TwistedFate" && r.results[0].stage === 1, r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅂㅊ", { limit: 5 });
ok("ㅂㅊ 1위 Blitzcrank(chosung_exact alias)", r.results[0].id === "lol:champion:Blitzcrank" && r.results[0].match === "chosung_exact" && r.results[0].matched_field === "alias", r.results.slice(0, 2).map((h) => h.id));
r = u.searchUnifiedIndex(loaded.index, "ㅇㅅ", { limit: 5 });
ok("ㅇㅅ 1위 Ashe", r.results[0].id === "lol:champion:Ashe" && r.results[0].matched_field === "title", r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㅌㅈ", { limit: 5 });
ok("ㅌㅈ 1위 탐정", r.results[0].id === "silver-palace:character:detective", r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㄹㅅㅇ", { limit: 50 });
ok("ㄹㅅㅇ total 30 유지", r.total === 30, r.total);
r = u.searchUnifiedIndex(loaded.index, "ㅅㄱㅌ", { limit: 5 });
ok("ㅅㄱㅌ 1위 Orianna 유지", r.results[0].id === "lol:champion:Orianna", r.results[0]);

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

    def test_maplestory_source_and_alias_runtime(self):
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(self.harness), str(DATA_DIR)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-6000:])
        mm = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(mm, out[-2000:])
        self.assertEqual(mm.group(1), mm.group(2), out[-2000:])


if __name__ == "__main__":
    unittest.main()
