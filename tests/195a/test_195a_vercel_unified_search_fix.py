#!/usr/bin/env python3
"""195-A 회귀 테스트 — Vercel(루트 nextjs-app/) 통합검색 `8개 소스 missing` 근본 수리.

    pytest tests/195a/ -v

검증 층
  1) 정적 계약 — sync-search-data.mjs 대상 8파일(필수 6·선택 2) · package.json prebuild 연결 ·
     next.config.ts outputFileTracingIncludes("/api/search/unified") · .gitignore ·
     unified-search.ts 탐색 순서(번들 복사본 → cwd/data → cwd/../data) · 라우트/PII/레이트리밋 계약 유지
  2) sync 스크립트 실행 — 필수 6 복사 + 선택(duo-synergy) 정직 skip · 필수 누락 실패 ·
     선택 누락 skip · 원본 없음+기존 복사본 재사용 · 원본 없음+복사본 없음 실패 · 깨진 JSON 처리
  3) Node 22 런타임 하네스 — Vercel 함수(cwd=저장소 루트 미러) · 로컬 start(cwd=nextjs-app) ·
     로컬 개발(../data 폴백) · NEXA_DATA_DIR 우선 · 실데이터 273건·ㅅㄱㅌ/ㄹㅅㅇ/실버·PII 차단
  4) 빌드 트레이스 계약 — `.next/server/app/api/search/unified/route.js.nft.json` 에
     `.generated-search-data/**` 8파일 포함(빌드 산출물이 있을 때만 · 없으면 skip)
  5) 문서 docs/195a-vercel-unified-search-fix.md 토큰 · 비밀값 0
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
SRC = APP / "src"
LIB = SRC / "lib"
SYNC_SCRIPT = APP / "scripts" / "sync-search-data.mjs"
PACKAGE_JSON = APP / "package.json"
NEXT_CONFIG = APP / "next.config.ts"
GITIGNORE = APP / ".gitignore"
UNIFIED_TS = LIB / "unified-search.ts"
SEARCH_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
SEARCH_ROUTE_TS = SRC / "app" / "api" / "search" / "unified" / "route.ts"
DOC_195A = ROOT / "docs" / "195a-vercel-unified-search-fix.md"
DATA_DIR = ROOT / "data"
NFT_JSON = APP / ".next" / "server" / "app" / "api" / "search" / "unified" / "route.js.nft.json"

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
REQUIRED_FILES = [
    "game-data/silver-palace/missions.json",
    "game-data/silver-palace/characters.json",
    "lol/solo-snapshot.json",
    "tft/meta.json",
    "generated/home-alerts-banner.json",
    "tool-pages.json",
]
OPTIONAL_FILES = ["game-data/silver-palace/attributes.json", "lol/duo-synergy.json"]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if cand and pathlib.Path(cand).is_file():
            return cand
    return None


def copy_data_files(dest: pathlib.Path, files: list[str]) -> None:
    for rel in files:
        src = DATA_DIR / rel
        if not src.is_file():
            continue
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, out)


def run_sync(node: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [node, str(SYNC_SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )


# ============================================================================ 1. 정적 계약
class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = read(SYNC_SCRIPT)
        cls.pkg = json.loads(read(PACKAGE_JSON))
        cls.next_config = read(NEXT_CONFIG)
        cls.gitignore = read(GITIGNORE)
        cls.unified = read(UNIFIED_TS)
        cls.route = read(SEARCH_ROUTE_TS)
        cls.doc = read(DOC_195A)

    def test_sync_script_targets_exactly_the_eight_unified_data_files(self):
        for rel in DATA_FILES:
            self.assertIn(f'"{rel}"', self.script, f"sync 스크립트 대상 누락: {rel}")
            self.assertIn(f'"{rel}"', self.unified, f"unified-search.ts UNIFIED_DATA_FILES 누락: {rel}")
        for rel in REQUIRED_FILES:
            self.assertIn(f'"{rel}", required: true', self.script, f"필수 표기 누락: {rel}")
        for rel in OPTIONAL_FILES:
            self.assertIn(f'"{rel}",', self.script)
            self.assertIn("required: false", self.script)
        # 경량 JSON 만 — 전체 data/** 복사가 아니다
        self.assertNotIn('fs.cp(', self.script)
        self.assertNotIn("cp -r", self.script)
        self.assertIn("UNIFIED_DATA_FILES", self.script + read(DOC_195A))
        self.assertIn("manifest.json", self.script)
        self.assertNotIn("console.log(\"SECRET", self.script)

    def test_package_json_prebuild_wiring(self):
        scripts = self.pkg["scripts"]
        self.assertEqual(scripts.get("prebuild"), "node scripts/sync-search-data.mjs")
        self.assertEqual(scripts.get("build"), "next build")
        self.assertEqual(scripts.get("sync:search-data"), "node scripts/sync-search-data.mjs")
        self.assertIn("predev", scripts)

    def test_next_config_tracing_include_for_unified_route(self):
        self.assertIn("outputFileTracingIncludes", self.next_config)
        self.assertIn('"/api/search/unified": ["./.generated-search-data/**/*"]', self.next_config)
        self.assertIn("outputFileTracingRoot", self.next_config)  # 기존 오버레이 호환 유지
        self.assertIn("turbopack", self.next_config)

    def test_gitignore_excludes_generated_search_data(self):
        self.assertIn(".generated-search-data/", self.gitignore)

    def test_unified_search_loader_candidates_and_contract_tokens(self):
        for token in (
            'export const UNIFIED_BUNDLED_DATA_DIRNAME = ".generated-search-data";',
            "candidates.push(pathLib.resolve(process.cwd(), UNIFIED_BUNDLED_DATA_DIRNAME));",
            'candidates.push(pathLib.resolve(process.cwd(), "nextjs-app", UNIFIED_BUNDLED_DATA_DIRNAME));',
            'candidates.push(pathLib.resolve(process.cwd(), "data"));',
            'candidates.push(pathLib.resolve(process.cwd(), "..", "data"));',
            "process.env.NEXA_DATA_DIR",
            "export async function resolveUnifiedDataDir(",
            "const score = (4 - m.stage) * 100000 + m.subscore * 100 + bonus;",
            'match: "chosung_exact"',
            'match: "chosung_prefix"',
            'match: "chosung_word"',
            "JAMO_ONLY.test(squished)",
            "containsPii(term)",
            "UNIFIED_MAX_QUERY_LEN = 80",
            "UNIFIED_DEFAULT_LIMIT = 20",
            "UNIFIED_MAX_LIMIT = 50",
            "status: \"ok\" | \"missing\" | \"invalid\"",
            'const NODE_FS_PROMISES = "node:fs/promises";',
        ):
            self.assertIn(token, self.unified, f"unified-search.ts 누락: {token}")
        # 후보 순서: 번들 복사본이 cwd/data · cwd/../data 보다 앞
        gen1 = self.unified.index("candidates.push(pathLib.resolve(process.cwd(), UNIFIED_BUNDLED_DATA_DIRNAME));")
        gen2 = self.unified.index('candidates.push(pathLib.resolve(process.cwd(), "nextjs-app", UNIFIED_BUNDLED_DATA_DIRNAME));')
        legacy_data = self.unified.index('candidates.push(pathLib.resolve(process.cwd(), "data"));')
        parent_data = self.unified.index('candidates.push(pathLib.resolve(process.cwd(), "..", "data"));')
        env = self.unified.index("candidates.push(pathLib.resolve(envDir.trim()));")
        self.assertLess(env, gen1)
        self.assertLess(gen1, gen2)
        self.assertLess(gen2, legacy_data)
        self.assertLess(legacy_data, parent_data)
        # 금지 토큰(저장·로깅 없음)
        code = "\n".join(ln for ln in self.unified.splitlines() if not ln.lstrip().startswith(("*", "//", "/*")))
        for forbidden in ("console.", "localStorage", "sessionStorage", "writeFile", "appendFile", "fetch("):
            self.assertNotIn(forbidden, code)

    def test_search_route_contract_unchanged(self):
        for token in (
            'export const runtime = "nodejs";',
            'export const dynamic = "force-dynamic";',
            "UNIFIED_RATE_LIMIT_PER_MINUTE = 30",
            "UNIFIED_RATE_LIMIT_PER_DAY = 3000",
            'export const UNIFIED_SEARCH_CACHE_CONTROL = "public, max-age=30, stale-while-revalidate=120";',
            '"Retry-After": String(decision.retryAfterSec)',
            '"rate_limited"',
            '"invalid_game"',
            '"invalid_limit"',
            "parseUnifiedQuery(url.searchParams.get(\"q\"))",
            "getUnifiedSearchIndex()",
            "searchUnifiedIndex(loaded.index, parsed.query, { game, limit })",
            '"Content-Security-Policy": "default-src \'none\'; frame-ancestors \'self\'"',
        ):
            self.assertIn(token, self.route, f"검색 라우트 계약 누락: {token}")
        self.assertNotIn("console.", self.route)
        self.assertNotIn("writeFile", self.route)
        self.assertNotIn("recordSearchEvent", self.route)

    def test_doc_tokens_and_no_secrets(self):
        for token in (
            "195-A", "sync-search-data.mjs", "prebuild", ".generated-search-data",
            "outputFileTracingIncludes", "route.js.nft.json", "/api/search/unified",
            "ㅅㄱㅌ", "ㄹㅅㅇ", "실버", "missing", "273", "PR #346",
            "193a-missions-aliases-patch.tsv", "120", "36행", "Vercel", "nextjs-app/",
            "pytest tests/195a/", "npx tsc --noEmit", "npm run build", "8개 소스",
            "112 → 120", "lol/duo-synergy.json", "Retry-After", "PII", "비밀값 0건",
        ):
            self.assertIn(token, self.doc, f"문서 누락 토큰: {token}")
        self.assertIsNone(re.search(r"password\s*=|-----BEGIN|eyJ[a-zA-Z0-9_-]{20,}|sk-[A-Za-z0-9]{16,}", self.doc))
        self.assertGreater(len(self.doc), 3000)


# ============================================================================ 2. sync 스크립트 실행
class SyncScriptExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.node = find_node()
        if not cls.node:
            raise unittest.SkipTest("Node 22 없음")

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.tmp = pathlib.Path(self.td.name)

    def tearDown(self):
        self.td.cleanup()

    def test_real_source_copies_required_and_honestly_skips_missing_optional(self):
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(DATA_DIR), "--target", str(target))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("필수 6/6 · 선택 2/2", proc.stdout)
        for rel in REQUIRED_FILES + OPTIONAL_FILES:
            self.assertTrue((target / rel).is_file(), f"복사 누락: {rel}")
            self.assertEqual((target / rel).read_bytes(), (DATA_DIR / rel).read_bytes(), f"바이트 불일치: {rel}")
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["ok"])
        self.assertEqual(sorted(f["file"] for f in manifest["files"]), sorted(REQUIRED_FILES + OPTIONAL_FILES))
        self.assertEqual(manifest["skipped"], [])
        self.assertEqual(manifest["errors"], [])
        for f in manifest["files"]:
            self.assertEqual(len(f["sha256"]), 64)
            self.assertGreater(f["bytes"], 0)
        self.assertNotIn(str(self.tmp), json.dumps(manifest))  # 절대경로 미기록

    def test_missing_required_file_fails_the_build(self):
        src = self.tmp / "src"
        copy_data_files(src, DATA_FILES)
        (src / "tft/meta.json").unlink()
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(src), "--target", str(target))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("tft/meta.json", proc.stderr)
        self.assertIn("필수 파일 없음", proc.stderr)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["ok"])
        self.assertTrue(any("tft/meta.json" in e for e in manifest["errors"]))

    def test_missing_both_optional_files_skips_without_failing(self):
        src = self.tmp / "src"
        copy_data_files(src, REQUIRED_FILES)
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(src), "--target", str(target))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("필수 6/6", proc.stdout)
        self.assertIn("skip 2(", proc.stdout)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        self.assertTrue(manifest["ok"])
        self.assertEqual(sorted(s["file"] for s in manifest["skipped"]), sorted(OPTIONAL_FILES))

    def test_optional_duo_synergy_is_copied_when_present(self):
        src = self.tmp / "src"
        copy_data_files(src, REQUIRED_FILES + OPTIONAL_FILES)
        (src / "lol/duo-synergy.json").write_text(json.dumps({"duos": [{"id": "bot_duo:ashe-lulu"}]}), encoding="utf-8")
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(src), "--target", str(target))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue((target / "lol/duo-synergy.json").is_file())
        self.assertIn("선택 2/2", proc.stdout)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["skipped"], [])
        self.assertIn("lol/duo-synergy.json", [f["file"] for f in manifest["files"]])

    def test_missing_source_reuses_complete_existing_copy(self):
        target = self.tmp / "existing"
        copy_data_files(target, REQUIRED_FILES)
        before = (target / "tool-pages.json").read_bytes()
        proc = run_sync(self.node, "--source", str(self.tmp / "nope"), "--target", str(target))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("재사용", proc.stdout)
        self.assertEqual((target / "tool-pages.json").read_bytes(), before)

    def test_missing_source_and_no_copy_fails_loudly(self):
        target = self.tmp / "empty-out"
        proc = run_sync(self.node, "--source", str(self.tmp / "nope"), "--target", str(target))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("source_data_missing", proc.stderr)
        self.assertIn("NEXA_SEARCH_DATA_SOURCE", proc.stderr)
        self.assertFalse((target / "manifest.json").exists())

    def test_broken_json_required_fails_optional_skips(self):
        src = self.tmp / "src"
        copy_data_files(src, REQUIRED_FILES + ["game-data/silver-palace/attributes.json"])
        (src / "tool-pages.json").write_text("{not json", encoding="utf-8")
        (src / "game-data/silver-palace/attributes.json").write_text("{broken", encoding="utf-8")
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(src), "--target", str(target))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("JSON 파싱 실패: data/tool-pages.json", proc.stderr)
        manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(manifest["ok"])
        self.assertIn("game-data/silver-palace/attributes.json", [s["file"] for s in manifest["skipped"]])
        self.assertFalse((target / "tool-pages.json").exists())

    def test_stale_files_are_removed_on_resync(self):
        target = self.tmp / "out"
        proc = run_sync(self.node, "--source", str(DATA_DIR), "--target", str(target))
        self.assertEqual(proc.returncode, 0)
        (target / "stale.json").write_text("{}", encoding="utf-8")
        proc = run_sync(self.node, "--source", str(DATA_DIR), "--target", str(target))
        self.assertEqual(proc.returncode, 0)
        self.assertFalse((target / "stale.json").exists())


# ============================================================================ 3. Node 22 런타임 하네스
ENGINE_HARNESS = r"""
import { promises as fs } from "node:fs";
import path from "node:path";

const u = await import("./unified-search.ts");
const TMP = process.argv[2];
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
async function chdir(dir) { process.chdir(dir); }

const vercelRoot = path.join(TMP, "vercel");            // cwd = 저장소 루트 미러(/var/task)
const vercelApp = path.join(vercelRoot, "nextjs-app");  // 앱 루트
const generated = path.join(vercelApp, ".generated-search-data");

ok("constant dirname", u.UNIFIED_BUNDLED_DATA_DIRNAME === ".generated-search-data", u.UNIFIED_BUNDLED_DATA_DIRNAME);

// A) Vercel 함수 레이아웃 — cwd=저장소 루트 미러, 데이터는 nextjs-app/.generated-search-data
// 212-A(PR #373) 이후 기대값: source 8→9개 · item_count 705→749 — 단, sync-search-data.mjs 가 아직
// tft/items.json 을 복사하지 않으면(현재) 생성 디렉터리에서는 tft-items 가 정직한 missing → 705건 · 8 ok.
// 218-A: ARC Raiders 82항목(games/arc-raiders/loadout-compare-v2.json)을 EXTRA_SEARCH_DATA_FILES 로 복사 → 10소스 · 831건 · 10/10 ok.
const HAS_TFT_ITEMS = __HAS_TFT_ITEMS__;
const HAS_ARC_RAIDERS = __HAS_ARC_RAIDERS__;
const HAS_MAPLESTORY = __HAS_MAPLESTORY__;
const hasGenItems = HAS_TFT_ITEMS && (await fs.stat(path.join(generated, "tft", "items.json")).then((s) => s.isFile()).catch(() => false));
const hasGenArc = HAS_ARC_RAIDERS && (await fs.stat(path.join(generated, "games", "arc-raiders", "loadout-compare-v2.json")).then((s) => s.isFile()).catch(() => false));
const hasGenMaple = HAS_MAPLESTORY && (await fs.stat(path.join(generated, "maplestory", "maple-data.json")).then((s) => s.isFile()).catch(() => false));
const EXPECTED_SOURCES = (HAS_TFT_ITEMS ? 9 : 8) + (HAS_ARC_RAIDERS ? 1 : 0) + (HAS_MAPLESTORY ? 1 : 0);
const EXPECTED_ITEMS = 705 + (hasGenItems ? 44 : 0) + (hasGenArc ? 82 : 0) + (hasGenMaple ? 71 : 0);
const EXPECTED_OK = 8 + (hasGenItems ? 1 : 0) + (hasGenArc ? 1 : 0) + (hasGenMaple ? 1 : 0);
await chdir(vercelRoot);
delete process.env.NEXA_DATA_DIR;
let dir = await u.resolveUnifiedDataDir();
ok("vercel cwd=root → cwd/nextjs-app/.generated-search-data", dir === generated, dir);
u.resetUnifiedSearchCacheForTests();
let loaded = await u.getUnifiedSearchIndex();
ok("vercel loaded item_count " + EXPECTED_ITEMS, loaded.item_count === EXPECTED_ITEMS, loaded.item_count);
const srcMap = Object.fromEntries(loaded.sources.map((s) => [s.key, s]));
ok("sources " + EXPECTED_SOURCES, loaded.sources.length === EXPECTED_SOURCES, loaded.sources.length);
if (HAS_TFT_ITEMS) ok("tft-items honest status", hasGenItems ? (srcMap["tft-items"].status === "ok" && srcMap["tft-items"].count === 44) : (srcMap["tft-items"].status === "missing" && srcMap["tft-items"].count === 0), srcMap["tft-items"]);
if (HAS_ARC_RAIDERS) ok("arc-raiders honest status", hasGenArc ? (srcMap["arc-raiders"].status === "ok" && srcMap["arc-raiders"].count === 82) : (srcMap["arc-raiders"].status === "missing" && srcMap["arc-raiders"].count === 0), srcMap["arc-raiders"]);
if (HAS_MAPLESTORY) ok("maplestory honest status", hasGenMaple ? (srcMap["maplestory"].status === "ok" && srcMap["maplestory"].count === 71) : (srcMap["maplestory"].status === "missing" && srcMap["maplestory"].count === 0), srcMap["maplestory"]);
ok("missions ok 52", srcMap["silver-palace-missions"].status === "ok" && srcMap["silver-palace-missions"].count === 52, srcMap["silver-palace-missions"]);
ok("characters ok 20", srcMap["silver-palace-characters"].status === "ok" && srcMap["silver-palace-characters"].count === 20, srcMap["silver-palace-characters"]);
ok("attributes ok 7", srcMap["silver-palace-attributes"].status === "ok" && srcMap["silver-palace-attributes"].count === 7, srcMap["silver-palace-attributes"]);
ok("lol champions ok 173", srcMap["lol-champions"].status === "ok" && srcMap["lol-champions"].count === 173, srcMap["lol-champions"]);
ok("lol duos ok 432", srcMap["lol-duos"].status === "ok" && srcMap["lol-duos"].count === 432, srcMap["lol-duos"]);
ok("tft decks ok 11", srcMap["tft-decks"].status === "ok" && srcMap["tft-decks"].count === 11, srcMap["tft-decks"]);
ok("coupons ok 2", srcMap["coupons"].status === "ok" && srcMap["coupons"].count === 2, srcMap["coupons"]);
ok("tools ok 15", srcMap["tools"].status === "ok" && srcMap["tools"].count === 15, srcMap["tools"]);
ok(EXPECTED_OK + " ok sources", loaded.sources.filter((s) => s.status === "ok").length === EXPECTED_OK, loaded.sources.map((s) => s.status));

let r = u.searchUnifiedIndex(loaded.index, "ㅅㄱㅌ");
ok("ㅅㄱㅌ non-zero", r.total >= 1 && r.count >= 1, { total: r.total, count: r.count });
ok("ㅅㄱㅌ top Orianna chosung_prefix stage 2", r.results[0].id === "lol:champion:Orianna" && r.results[0].match === "chosung_prefix" && r.results[0].stage === 2, r.results[0]);
r = u.searchUnifiedIndex(loaded.index, "ㄹㅅㅇ");
ok("ㄹㅅㅇ total 30 count 20", r.total === 30 && r.count === 20, { total: r.total, count: r.count });
ok("ㄹㅅㅇ top Lucian exact chosung", r.results[0].id === "lol:champion:Lucian" && r.results[0].match === "chosung_exact", r.results[0]);
ok("ㄹㅅㅇ groups lol24 tft1 silver5", JSON.stringify(r.groups) === JSON.stringify([{ game: "lol", count: 24 }, { game: "tft", count: 1 }, { game: "silver-palace", count: 5 }]), r.groups);
r = u.searchUnifiedIndex(loaded.index, "실버");
const EXPECTED_SILVER = hasGenItems ? 11 : 10;
ok("실버 total " + EXPECTED_SILVER + " (silver-palace 10" + (hasGenItems ? " + tft 수은/퀵실버 1" : "") + ")", r.total === EXPECTED_SILVER && r.results.filter((h) => h.game === "silver-palace").length === 10 && r.results.filter((h) => h.game === "tft").length === (hasGenItems ? 1 : 0), { total: r.total, games: r.results.map((h) => h.game) });
ok("실버 top silvernia-movement prefix", r.results[0].id === "silver-palace:mission:silvernia-movement" && r.results[0].match === "prefix", r.results[0]);
const r2 = u.searchUnifiedIndex(loaded.index, "실버");
ok("deterministic order", JSON.stringify(r.results.map((h) => h.id)) === JSON.stringify(r2.results.map((h) => h.id)));
ok("took_ms < 100", r.took_ms < 100, r.took_ms);
ok("game filter silver-palace limit 3", (() => { const x = u.searchUnifiedIndex(loaded.index, "실버", { game: "silver-palace", limit: 3 }); return x.count === 3 && x.total === 10 && x.results.every((h) => h.game === "silver-palace"); })());
ok("game filter lol Ashe", (() => { const x = u.searchUnifiedIndex(loaded.index, "Ashe", { game: "lol", limit: 2 }); return x.results[0].id === "lol:champion:Ashe"; })());
const pii = u.searchUnifiedIndex(loaded.index, "test@example.com");
ok("PII blocked", pii.blocked === "pii_not_allowed" && pii.count === 0 && pii.query === "", pii.blocked);

// B) 로컬 npm run start 레이아웃 — cwd=nextjs-app (../data 도 함께 있지만 복사본이 우선)
await chdir(vercelApp);
dir = await u.resolveUnifiedDataDir();
ok("local start cwd=app → cwd/.generated-search-data (우선)", dir === generated, dir);

// C) 로컬 개발 폴백 — 복사본 없는 app dir + ../data 만
const fbRoot = path.join(TMP, "fallback");
await chdir(path.join(fbRoot, "nextjs-app"));
dir = await u.resolveUnifiedDataDir();
ok("fallback cwd=../data", dir === path.join(fbRoot, "data"), dir);
u.resetUnifiedSearchCacheForTests();
loaded = await u.getUnifiedSearchIndex();
ok("fallback item_count 273", loaded.item_count === 273, loaded.item_count);

// D) 루트 cwd + data/
const rootData = path.join(TMP, "rootdata");
await chdir(rootData);
dir = await u.resolveUnifiedDataDir();
ok("cwd/data", dir === path.join(rootData, "data"), dir);

// E) NEXA_DATA_DIR 최우선
const envDir = path.join(TMP, "envdata");
process.env.NEXA_DATA_DIR = envDir;
await chdir(vercelRoot);
dir = await u.resolveUnifiedDataDir();
ok("NEXA_DATA_DIR wins", dir === envDir, dir);
delete process.env.NEXA_DATA_DIR;

// F) 데이터 없는 cwd → null (정직한 missing)
await chdir(path.join(TMP, "nodata"));
dir = await u.resolveUnifiedDataDir();
ok("no data → null", dir === null, dir);

// G) 명시 경로 — 없는 경로는 null · 기존 동작 유지
await chdir(vercelRoot);
dir = await u.resolveUnifiedDataDir(path.join(TMP, "does-not-exist"));
ok("explicit missing → null", dir === null, dir);
const exp = await u.loadUnifiedDatasets(path.join(TMP, "does-not-exist"));
ok("explicit missing all missing", exp.data_dir === null && exp.sources.every((s) => s.status === "missing" && s.count === 0), exp.data_dir);
dir = await u.resolveUnifiedDataDir(generated);
ok("explicit generated → generated", dir === generated, dir);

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

        # A/B) Vercel 레이아웃 — sync 스크립트로 실제 data → nextjs-app/.generated-search-data 복사
        cls.vercel_root = cls.tmp / "vercel"
        cls.vercel_app = cls.vercel_root / "nextjs-app"
        cls.vercel_app.mkdir(parents=True)
        proc = run_sync(cls.node, "--source", str(DATA_DIR), "--target", str(cls.vercel_app / ".generated-search-data"))
        assert proc.returncode == 0, proc.stdout + proc.stderr
        # ../data 도 함께 둬서 "복사본 우선"을 실검증
        copy_data_files(cls.vercel_root / "data", REQUIRED_FILES + ["game-data/silver-palace/attributes.json"])

        # C) 폴백 레이아웃 — 앱 디렉터리에는 복사본 없음
        fb = cls.tmp / "fallback"
        (fb / "nextjs-app").mkdir(parents=True)
        copy_data_files(fb / "data", REQUIRED_FILES + ["game-data/silver-palace/attributes.json"])

        # D) 루트 cwd + data/
        copy_data_files(cls.tmp / "rootdata" / "data", REQUIRED_FILES + ["game-data/silver-palace/attributes.json"])

        # E) envdata
        copy_data_files(cls.tmp / "envdata", ["tool-pages.json"])

        # F) 데이터 없는 cwd
        (cls.tmp / "nodata").mkdir()

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "td", None) is not None:
            cls.td.cleanup()

    def test_resolve_order_and_real_data_search(self):
        harness = self.src_dir / "harness.mjs"
        has_tft_items_js = "true" if '"tft-items"' in read(UNIFIED_TS) and '"tft/items.json"' in read(UNIFIED_TS) else "false"
        has_arc_js = "true" if '"arc-raiders"' in read(UNIFIED_TS) and '"games/arc-raiders/loadout-compare-v2.json"' in read(UNIFIED_TS) else "false"
        has_maple_js = "true" if '"maplestory"' in read(UNIFIED_TS) and '"maplestory/maple-data.json"' in read(UNIFIED_TS) else "false"
        script = (
            ENGINE_HARNESS.replace("__HAS_TFT_ITEMS__", has_tft_items_js)
            .replace("__HAS_ARC_RAIDERS__", has_arc_js)
            .replace("__HAS_MAPLESTORY__", has_maple_js)
        )
        harness.write_text(script, encoding="utf-8")
        proc = subprocess.run(
            [self.node, "--experimental-strip-types", "--no-warnings", str(harness), str(self.tmp)],
            capture_output=True, text=True, timeout=240, cwd=str(self.src_dir),
        )
        out = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 0, out[-6000:])
        m = re.search(r"SUMMARY (\d+)/(\d+) passed failures=0", out)
        self.assertIsNotNone(m, out[-2000:])
        self.assertEqual(m.group(1), m.group(2), out[-2000:])
        self.assertGreaterEqual(int(m.group(1)), 30, out[-500:])


# ============================================================================ 4. 빌드 트레이스 계약
class BuildTraceTests(unittest.TestCase):
    def test_trace_includes_generated_search_data(self):
        if not NFT_JSON.is_file():
            self.skipTest("next build 산출물(.next) 없음 — npm run build 후 검증")
        nft = json.loads(NFT_JSON.read_text(encoding="utf-8"))
        resolved = sorted(
            str((NFT_JSON.parent / f).resolve().relative_to(APP.resolve())).replace(os.sep, "/")
            for f in nft["files"]
            if "generated-search-data" in f
        )
        # 246-A: prebuild 가 TFT 실시간 메타 정적 폴백(generated/tft-live-meta.json)도 같은 번들 디렉터리에 복사한다.
        expected = sorted(
            f".generated-search-data/{rel}"
            for rel in REQUIRED_FILES
            + ["game-data/silver-palace/attributes.json", "lol/duo-synergy.json", "tft/items.json", "games/arc-raiders/loadout-compare-v2.json", "maplestory/maple-data.json", "manifest.json", "generated/tft-live-meta.json"]
        )
        self.assertEqual(resolved, expected)
        for rel in resolved:
            self.assertTrue((APP / rel).is_file(), f"트레이스 파일 실재 누락: {rel}")
        # 트레이스 경로가 프로젝트(APP) 밖으로 벗어나지 않는다
        for f in nft["files"]:
            if "generated-search-data" in f:
                self.assertTrue(str((NFT_JSON.parent / f).resolve()).startswith(str(APP.resolve())))


if __name__ == "__main__":
    unittest.main()
