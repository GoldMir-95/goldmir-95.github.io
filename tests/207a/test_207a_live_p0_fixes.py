#!/usr/bin/env python3
"""207-A 회귀 테스트 — 라이브 P0 3종 + GA 동의 배너 닫기 수리.

    python3 -m pytest tests/207a/ -v

검증 층
  1) P0-1 통합검색 CORS — 정적 계약(화이트리스트 3곳·와일드카드 금지·OPTIONS 403) + Node 22 런타임
     (OPTIONS 204/403, GET 200·400 에서 허용 Origin 만 ACAO + Vary: Origin)
  2) P0-1 검색 meta — build.py 가 프로덕션 빌드 <head> 에만 nexa-search-api meta 1회 주입 · 로컬 빌드는 미주입
  3) P0-2 pageview 저장 실패 — 207-A 타임아웃 상한(4000ms)·클라이언트 초기화 상한 밖·error_code 분류·진단 로그·
     pageview 응답 error_code 노출 (Node 22 런타임: 1700ms 지연 INSERT 도 stored:true)
  4) P0-3 Vercel placeholder noindex — /lol · /tft · 미션 · 가이드 robots noindex + 깨진 /silver-palace 링크 수정
  5) P1-1 GA 동의 배너 닫기 — quickjs 런타임: 닫기 → sessionStorage dismissed → 즉시 숨김(런처만) ·
     같은 세션 새 문서에서도 배너 미표시 · 런처에서 다시 열기/허용/거부/초기화 정상
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

try:
    import quickjs  # type: ignore
except Exception:  # pragma: no cover
    quickjs = None

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
UNIFIED_ROUTE = SRC / "app" / "api" / "search" / "unified" / "route.ts"
PAGEVIEW_ROUTE = SRC / "app" / "api" / "events" / "pageview" / "route.ts"
ANALYTICS_TS = SRC / "lib" / "analytics.ts"
TYPES_TS = SRC / "lib" / "types.ts"
ENV_TS = SRC / "lib" / "env.ts"
SEARCH_TS = SRC / "lib" / "search.ts"
BUILD_PY = ROOT / "scripts" / "build.py"
DIST = ROOT / "dist"
SEARCH_JS = ROOT / "site" / "static" / "js" / "nexa-175-176b.js"
BASE_HTML = ROOT / "site" / "templates" / "base.html"

sys.path.insert(0, str(ROOT / "scripts"))
import build as builder  # noqa: E402

NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

ALLOWED_ORIGINS = [
    "https://goldmir-95.github.io",
    "https://goldmir-95-github-io.vercel.app",
    "http://localhost:3000",
    "https://tierq.pages.dev",
    "https://tierq-api.vercel.app",
]
DISALLOWED_ORIGINS = [
    "https://evil.example.com",
    "https://goldmir-95.github.io.evil.com",
    "http://localhost:3001",
    "null",
    "https://goldmir-95-github-io.vercel.app/",
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def code_only(text: str) -> str:
    """줄 주석·블록 주석을 건어낸 코드만 남긴다(줄 안의 data/** 같은 문자열에 속지 않게 줄 단위로)."""
    out = []
    in_block = False
    for line in text.splitlines():
        s = line.strip()
        if in_block:
            if "*/" in s:
                in_block = False
            continue
        if s.startswith("/*"):
            if "*/" not in s:
                in_block = True
            continue
        if s.startswith("//"):
            continue
        out.append(line)
    return "\n".join(out)


def find_node() -> str | None:
    for cand in NODE_CANDIDATES:
        if not cand:
            continue
        try:
            ver = subprocess.run([cand, "-p", "process.versions.node"], capture_output=True, text=True, timeout=10)
            if ver.returncode == 0 and int(ver.stdout.strip().split(".")[0]) >= 22:
                return cand
        except Exception:
            continue
    return None


NEXT_SERVER_STUB = """export class NextResponse {
  status: number;
  body: unknown;
  headers: Record<string, string>;
  constructor(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    this.body = body;
    this.status = init?.status ?? 200;
    this.headers = init?.headers ?? {};
  }
  static json(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    return new NextResponse(body, init);
  }
}
"""

UNIFIED_STUB = """export const UNIFIED_DEFAULT_LIMIT = 20;
export const UNIFIED_MAX_LIMIT = 50;
export const UNIFIED_MAX_QUERY_LEN = 80;
export const UNIFIED_SEARCH_SCHEMA_VERSION = 1;
export const UNIFIED_GAME_FILTERS: readonly string[] = ["lol", "tft", "silver-palace", "codes", "tools"];
export function isUnifiedGameFilter(v: string): boolean { return (UNIFIED_GAME_FILTERS as readonly string[]).includes(v); }
export function parseUnifiedQuery(q: unknown) {
  const s = typeof q === "string" ? q.trim() : "";
  if (!s) return { ok: false as const, error: "missing_query" };
  if (s.length > UNIFIED_MAX_QUERY_LEN) return { ok: false as const, error: "query_too_long" };
  return { ok: true as const, query: s };
}
export function registerBundledUnifiedRawFiles(_m: unknown): void {}
export async function getUnifiedSearchIndex() {
  return { index: {}, sources: [{ key: "stub", status: "ok", count: 1 }], item_count: 705, data_dir: "/tmp/stub" };
}
export function searchUnifiedIndex(_index: unknown, _query: string, _opts: unknown) {
  return { total: 0, results: [], groups: [] };
}
"""

BUNDLED_STUB = """export const BUNDLED_UNIFIED_RAW_FILES: Record<string, string> = {};
"""

UNIFIED_CORS_HARNESS = r"""
const route = await import("./route.ts");
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
function req(method, url, headers) {
  return new Request("https://nexa.test" + url, { method, headers: headers || {} });
}
const ALLOWED = ["https://goldmir-95.github.io", "https://goldmir-95-github-io.vercel.app", "http://localhost:3000"];
const BAD = ["https://evil.example.com", "https://goldmir-95.github.io.evil.com", "http://localhost:3001", "null", "https://goldmir-95-github-io.vercel.app/"];

for (const origin of ALLOWED) {
  const r = await route.OPTIONS(req("OPTIONS", "/api/search/unified", { origin }));
  ok("OPTIONS allowed 204 " + origin,
    r.status === 204 && r.headers["Access-Control-Allow-Origin"] === origin
    && r.headers["Access-Control-Allow-Methods"] === "GET, OPTIONS"
    && r.headers["Access-Control-Allow-Headers"] === "Content-Type"
    && r.headers["Access-Control-Max-Age"] === "86400"
    && r.headers["Vary"] === "Origin" && r.headers["Cache-Control"] === "no-store", { s: r.status, h: r.headers });
  ok("OPTIONS allowed no wildcard " + origin, r.headers["Access-Control-Allow-Origin"] !== "*");
}
for (const origin of BAD) {
  const r = await route.OPTIONS(req("OPTIONS", "/api/search/unified", { origin }));
  ok("OPTIONS evil 403 " + origin,
    r.status === 403 && r.headers["Access-Control-Allow-Origin"] === undefined
    && r.body && r.body.error === "origin_not_allowed" && r.headers["Vary"] === "Origin"
    && r.headers["Cache-Control"] === "no-store", { s: r.status, h: r.headers, b: r.body });
}
let r0 = await route.OPTIONS(req("OPTIONS", "/api/search/unified", {}));
ok("OPTIONS no origin 403", r0.status === 403 && r0.headers["Access-Control-Allow-Origin"] === undefined, { s: r0.status, h: r0.headers });

route.resetUnifiedSearchRateLimiterForTests();
let g = await route.GET(req("GET", "/api/search/unified?q=test&lang=ko&limit=3", { origin: ALLOWED[0] }));
ok("GET 200 allowed origin ACAO + Vary",
  g.status === 200 && g.headers["Access-Control-Allow-Origin"] === ALLOWED[0] && g.headers["Vary"] === "Origin"
  && g.headers["X-Search-Items"] === "705"
  && g.headers["Cache-Control"] === "public, max-age=30, stale-while-revalidate=120", { s: g.status, h: g.headers });
ok("GET 200 keeps security headers",
  g.headers["X-Content-Type-Options"] === "nosniff" && g.headers["X-Frame-Options"] === "SAMEORIGIN"
  && String(g.headers["Content-Security-Policy"] || "").includes("default-src 'none'"), g.headers);

g = await route.GET(req("GET", "/api/search/unified?q=test", { origin: "https://evil.example.com" }));
ok("GET 200 evil origin no ACAO",
  g.status === 200 && g.headers["Access-Control-Allow-Origin"] === undefined && g.headers["Vary"] === "Origin", { h: g.headers });

g = await route.GET(req("GET", "/api/search/unified?q=test", {}));
ok("GET 200 no origin no ACAO", g.status === 200 && g.headers["Access-Control-Allow-Origin"] === undefined && g.headers["Vary"] === "Origin", g.headers);

g = await route.GET(req("GET", "/api/search/unified?q=", { origin: ALLOWED[2] }));
ok("GET 400 missing_query allowed origin ACAO",
  g.status === 400 && g.body.error === "missing_query" && g.headers["Access-Control-Allow-Origin"] === ALLOWED[2]
  && g.headers["Vary"] === "Origin", { s: g.status, b: g.body, h: g.headers });

g = await route.GET(req("GET", "/api/search/unified?q=test", { origin: ALLOWED[1] }));
ok("GET 200 never wildcard", g.headers["Access-Control-Allow-Origin"] === ALLOWED[1] && g.headers["Access-Control-Allow-Origin"] !== "*");

for (const m of ["POST", "PUT", "PATCH", "DELETE"]) {
  const mr = route[m]();
  ok("405 " + m + " unchanged", mr.status === 405 && mr.body.error === "method_not_allowed" && mr.headers["Allow"] === "GET", { s: mr.status, h: mr.headers });
}

console.log(JSON.stringify({ suite: "207a_unified_cors", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""

ANALYTICS_SUPABASE_STUB = """const g = globalThis as any;
g.__nexa207aInserts = g.__nexa207aInserts ?? [];
export function createClient(_url: string, _key: string, _options?: Record<string, unknown>) {
  return {
    from(table: string) {
      return {
        insert(row: Record<string, unknown>) {
          g.__nexa207aInserts.push({ table, row });
          const mode = g.__nexa207aMode || "ok";
          if (mode === "slow") {
            return new Promise((resolve) => setTimeout(() => resolve({ error: null }), 1700));
          }
          if (mode === "check") {
            return Promise.resolve({ error: { code: "23514", message: 'new row for relation "page_views" violates check constraint "page_views_device_class_allowed"' } });
          }
          if (mode === "pgrest204") {
            return Promise.resolve({ error: { code: "PGRST204", message: "Could not find the 'device_class' column of 'page_views' in the schema cache" } });
          }
          if (mode === "http503") {
            return Promise.resolve({ error: { message: "upstream 503 service unavailable" } });
          }
          return Promise.resolve({ error: null });
        },
      };
    },
  };
}
"""

ANALYTICS_HARNESS = r"""
process.env.NEXT_PUBLIC_SUPABASE_URL = "https://stub.supabase.test";
process.env.SUPABASE_SERVICE_ROLE_KEY = "stub-service-role-key";
const logs = [];
const origError = console.error;
console.error = (...args) => { logs.push(args.map((a) => String(a)).join(" ")); };
const g = globalThis;
const analytics = await import("./analytics.ts");
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; origError("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";
const input = { browser_id: UUID, path: "/ko/", device_class: "desktop", lang: "ko", is_test: true };

ok("207-A timeout constant 4000 · legacy 1500 retained",
  analytics.ANALYTICS_INSERT_TIMEOUT_MS === 4000 && analytics.ANALYTICS_TIMEOUT_MS === 1500,
  { n: analytics.ANALYTICS_INSERT_TIMEOUT_MS, legacy: analytics.ANALYTICS_TIMEOUT_MS });

g.__nexa207aInserts = [];
g.__nexa207aMode = "slow";
const t0 = Date.now();
const slow = await analytics.recordPageView(input);
const dt = Date.now() - t0;
ok("1700ms slow INSERT still stored:true (old 1500ms would have errored)",
  slow.stored === true && slow.storage === "supabase" && slow.error_code === null && dt >= 1500 && g.__nexa207aInserts.length === 1,
  { slow, dt, inserts: g.__nexa207aInserts.length });

g.__nexa207aInserts = [];
g.__nexa207aMode = "check";
logs.length = 0;
const bad = await analytics.recordPageView(input);
ok("CHECK violation → error_code supabase_check_violation",
  bad.stored === false && bad.storage === "error" && bad.error_code === "supabase_check_violation", bad);
ok("failure log has pg_code+constraint only (no message/PII)",
  logs.length === 1 && (() => { const j = JSON.parse(logs[0]); return j.event === "analytics_insert_error" && j.table === "page_views"
    && j.error_code === "supabase_check_violation" && j.pg_code === "23514" && j.constraint === "page_views_device_class_allowed"
    && !logs[0].includes("11111111-2222-4333-8444-555555555555") && !logs[0].includes("Mozilla"); })(), logs);

g.__nexa207aMode = "pgrest204";
logs.length = 0;
const pr = await analytics.recordPageView(input);
ok("PGRST204 → supabase_pgrst204", pr.stored === false && pr.error_code === "supabase_pgrst204", pr);

g.__nexa207aMode = "http503";
const h5 = await analytics.recordPageView(input);
ok("HTTP 503 message → supabase_http_503", h5.stored === false && h5.error_code === "supabase_http_503", h5);

const c = analytics.classifyInsertError;
ok("classify timeout", c(new Error("supabase page_views insert timeout after 4000ms")) === "supabase_timeout");
ok("classify not_null", c(new Error('page_views insert failed [23502]: null value in column "path"')) === "supabase_not_null_violation");
ok("classify undefined_column", c(new Error('page_views insert failed [42703]: column "device_class" does not exist')) === "supabase_undefined_column");
ok("classify undefined_table", c(new Error('page_views insert failed [42P01]: relation "page_views" does not exist')) === "supabase_undefined_table");
ok("classify permission", c(new Error('page_views insert failed [42501]: permission denied for table page_views')) === "supabase_permission_denied");
ok("classify generic pg", c(new Error('page_views insert failed [22001]: value too long')) === "supabase_pg_22001");
ok("classify fallback", c(new Error("something else")) === "supabase_error");

// 173-A 하네스 계약 유지: INSERT 키 화이트리스트 그대로
g.__nexa207aInserts = [];
g.__nexa207aMode = "ok";
const okRec = await analytics.recordPageView(input);
const insertedKeys = Object.keys(g.__nexa207aInserts[0].row).sort().join(",");
ok("ok insert stored + keys whitelist only",
  okRec.stored === true && okRec.error_code === null
  && insertedKeys === "browser_id,device_class,is_test,lang,path,referrer_host,utm_campaign,utm_medium,utm_source", insertedKeys);

origError(JSON.stringify({ suite: "207a_analytics", checks, failures }));
console.log(JSON.stringify({ suite: "207a_analytics", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""

PAGEVIEW_ANALYTICS_STUB = """export let result = { stored: true, storage: "supabase", error_code: null };
export function setResult(next: { stored: boolean; storage: string; error_code: string | null }) { result = next; }
export async function recordPageView(_input: Record<string, unknown>) { return result; }
"""

PAGEVIEW_ERRORCODE_HARNESS = r"""
import * as route from "./route.ts";
import { setResult } from "./analytics-stub.ts";
let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const body = JSON.stringify({ path: "/ko/", lang: "ko", device_class: "desktop", browser_id: "11111111-2222-4333-8444-555555555555", is_test: true });
async function post() {
  const r = await route.POST(new Request("https://nexa.test/api/events/pageview", { method: "POST", headers: { "content-type": "application/json" }, body }));
  return { status: r.status, json: r.body };
}
setResult({ stored: false, storage: "error", error_code: "supabase_timeout" });
let out = await post();
ok("202 exposes error_code supabase_timeout", out.status === 202 && out.json.stored === false && out.json.storage === "error" && out.json.error_code === "supabase_timeout", out);
setResult({ stored: true, storage: "supabase", error_code: null });
out = await post();
ok("202 success error_code null", out.status === 202 && out.json.stored === true && out.json.storage === "supabase" && out.json.error_code === null, out);
console.log(JSON.stringify({ suite: "207a_pageview_errorcode", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""


# ============================================================================ 1. P0-1 정적
class UnifiedSearchCorsStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = read(UNIFIED_ROUTE)
        cls.code = code_only(cls.text)

    def test_whitelist_matches_exact_configured_origins(self):
        m = re.search(r"export const UNIFIED_CORS_ALLOWED_ORIGINS: readonly string\[\] = \[(.*?)\];", self.text, re.S)
        self.assertIsNotNone(m, "UNIFIED_CORS_ALLOWED_ORIGINS 선언 없음")
        self.assertEqual(re.findall(r'"([^"]+)"', m.group(1)), ALLOWED_ORIGINS)

    def test_no_wildcard_origin(self):
        self.assertNotIn('"Access-Control-Allow-Origin": "*"', self.code)
        self.assertNotIn("'*'", self.code)
        self.assertNotIn('Access-Control-Allow-Credentials', self.code)

    def test_options_403_and_204_contract(self):
        self.assertIn("export function OPTIONS(request: Request): NextResponse", self.text)
        self.assertIn('fail(403, "origin_not_allowed", { Vary: "Origin" })', self.text)
        self.assertIn("status: 204", self.text)
        for token in ('"Access-Control-Allow-Methods": UNIFIED_CORS_ALLOW_METHODS',
                      '"Access-Control-Allow-Headers": UNIFIED_CORS_ALLOW_HEADERS',
                      '"Access-Control-Max-Age": UNIFIED_CORS_MAX_AGE',
                      'UNIFIED_CORS_ALLOW_METHODS = "GET, OPTIONS"',
                      'UNIFIED_CORS_ALLOW_HEADERS = "Content-Type"',
                      'UNIFIED_CORS_MAX_AGE = "86400"'):
            self.assertIn(token, self.text, token)

    def test_get_attaches_cors_to_every_response(self):
        self.assertIn("const cors = unifiedCorsHeaders(request);", self.code)
        self.assertIn("...cors,", self.code)
        self.assertIn('fail(500, "internal_error", cors)', self.code)
        self.assertIn('return { "Access-Control-Allow-Origin": origin, Vary: "Origin" };', self.code)
        self.assertIn('return { Vary: "Origin" };', self.code)

    def test_existing_forbidden_token_contract_preserved(self):
        code = "\n".join(l for l in self.code.splitlines() if not l.lstrip().startswith("*"))
        for forbidden in ("recordSearchEvent", "analytics", "console.", "writeFile", "appendFile",
                          "createServiceClient", "supabase", "localStorage"):
            self.assertNotIn(forbidden, code, forbidden)
        self.assertIn('methodNotAllowed("GET")', self.text)


# ============================================================================ 1. P0-1 런타임
@unittest.skipIf(find_node() is None, "Node 22+ 없음")
class UnifiedSearchCorsRuntimeTests(unittest.TestCase):
    def test_unified_cors_runtime(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="207a-cors-") as td:
            tmp = pathlib.Path(td)
            route = read(UNIFIED_ROUTE)
            route = route.replace('from "next/server"', 'from "./next-server-stub.ts"')
            route = route.replace('from "@/lib/unified-search"', 'from "./unified-stub.ts"')
            route = route.replace('from "@/lib/unified-search-bundled"', 'from "./bundled-stub.ts"')
            route = route.replace('from "@/lib/types"', 'from "./types.ts"')
            (tmp / "route.ts").write_text(route, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "unified-stub.ts").write_text(UNIFIED_STUB, encoding="utf-8")
            (tmp / "bundled-stub.ts").write_text(BUNDLED_STUB, encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            (tmp / "harness.mjs").write_text(UNIFIED_CORS_HARNESS, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, cwd=str(tmp), timeout=120,
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, out[-3000:])
            self.assertGreaterEqual(summary["checks"], 20)


# ============================================================================ 2. P0-1 meta 주입
class BuildSearchApiMetaTests(unittest.TestCase):
    def test_prod_meta_tag_shape_and_local_skip(self):
        prod = builder.Site("https://goldmir-95.github.io")
        tag = prod.search_api_meta()
        self.assertEqual(
            tag,
            '<meta name="nexa-search-api" content="https://goldmir-95-github-io.vercel.app/api/search/unified">',
        )
        html = "<html><head><title>x</title></head><body></body></html>"
        once = prod.inject_search_api_meta(html)
        self.assertEqual(once.count("nexa-search-api"), 1)
        self.assertIn("nexa-search-api", once.split("</head>", 1)[0])
        self.assertEqual(prod.inject_search_api_meta(once), once, "이미 있으면 중복 주입 금지")
        local = builder.Site("http://localhost:3000")
        self.assertEqual(local.search_api_meta(), "")
        self.assertEqual(local.inject_search_api_meta(html), html)

    def test_meta_value_uses_whitelisted_vercel_host_and_path(self):
        self.assertEqual(builder.SEARCH_API_PROD_URL, "https://goldmir-95-github-io.vercel.app/api/search/unified")
        self.assertEqual(builder.SEARCH_API_META_NAME, "nexa-search-api")

    def test_search_js_reads_the_meta_tag(self):
        js = read(SEARCH_JS)
        self.assertIn('metaContent("nexa-search-api")', js)
        self.assertIn('nexa-175-176b.js', read(BASE_HTML))

    def test_build_py_injects_into_render_page_root_and_extra_hubs(self):
        text = read(BUILD_PY)
        self.assertGreaterEqual(text.count("self.inject_search_api_meta("), 3,
                                "render_page · root · extra hub 3곳에서 호출")
        self.assertIn("if not is_production_hostname(origin_hostname(self.origin)):", text)

    def test_dist_pages_have_meta_once_when_built(self):
        ko = DIST / "ko" / "index.html"
        if not ko.exists() or 'name="nexa-search-api"' not in read(ko):
            self.skipTest("dist 가 207-A 빌드 스낵샷이 아님 — python3 scripts/build.py --clean 후 검증")
        for rel in ("ko/index.html", "en/index.html", "zh-hant/index.html",
                    "lol/index.html", "tft/index.html", "silver-palace/index.html",
                    "ko/guides/silver-palace-beginner-progression-guide/index.html"):
            p = DIST / rel
            if not p.exists():
                continue
            raw = read(p)
            self.assertEqual(raw.count('name="nexa-search-api"'), 1, rel)
            self.assertIn('content="https://goldmir-95-github-io.vercel.app/api/search/unified"', raw, rel)
            self.assertIn("nexa-search-api", raw.split("</head>", 1)[0], rel)


# ============================================================================ 3. P0-2
class AnalyticsTimeoutFixStaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analytics = read(ANALYTICS_TS)
        cls.pageview = read(PAGEVIEW_ROUTE)

    def test_timeout_budget_and_client_warmup(self):
        self.assertIn("ANALYTICS_INSERT_TIMEOUT_MS = 4000", self.analytics)
        self.assertIn("ANALYTICS_TIMEOUT_MS = 1500", self.analytics)  # 149-A 계약 상수 유지
        self.assertIn('withTimeout(insertPageView(input), ANALYTICS_INSERT_TIMEOUT_MS, "supabase page_views insert")', self.analytics)
        self.assertIn('withTimeout(insertSearchEvent(input), ANALYTICS_INSERT_TIMEOUT_MS, "supabase search_events insert")', self.analytics)
        # 클라이언트 초기화는 상한 밖에서 먼저 끝낸다
        rec = self.analytics[self.analytics.find("export async function recordPageView"):]
        self.assertIn("await createServiceRoleClient();", rec)
        self.assertLess(rec.find("await createServiceRoleClient();"), rec.find("withTimeout("))

    def test_error_classification_and_logging(self):
        for token in ("supabase_timeout", "supabase_check_violation", "supabase_not_null_violation",
                      "supabase_unique_violation", "supabase_undefined_column", "supabase_undefined_table",
                      "supabase_permission_denied", "supabase_http_"):
            self.assertIn(token, self.analytics, token)
        self.assertIn('console.error(JSON.stringify({ event: "analytics_insert_error", table, error_code: errorCode, pg_code: pgCode, constraint }))', self.analytics)
        self.assertIn("if (error) throw insertFailure(PAGE_VIEWS_TABLE, error);", self.analytics)
        self.assertIn("code:", self.analytics)

    def test_pageview_route_exposes_error_code(self):
        self.assertIn("error_code: record.error_code", self.pageview)

    def test_live_schema_has_dimension_columns_used_by_analytics(self):
        mig6 = read(APP / "supabase" / "migrations" / "006_analytics_dimensions.sql")
        self.assertIn("add column if not exists device_class text;", mig6)
        self.assertIn("add column if not exists game_slug text;", mig6)
        self.assertIn("page_views_device_class_allowed", mig6)
        self.assertIn("in ('mobile', 'tablet', 'desktop', 'unknown')", mig6)
        # 001 page_views CHECK 들과 analytics 경계 규칙이 같은 모양인지
        mig1 = read(APP / "supabase" / "migrations" / "001_init_production.sql")
        self.assertIn("constraint page_views_path_format", mig1)
        self.assertIn("constraint page_views_lang_allowed", mig1)
        self.assertIn("check (lang in ('ko', 'en', 'zh-Hant'))", mig1)


@unittest.skipIf(find_node() is None, "Node 22+ 없음")
class AnalyticsRuntimeTests(unittest.TestCase):
    def test_slow_insert_survives_and_error_codes_classify(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="207a-analytics-") as td:
            tmp = pathlib.Path(td)
            analytics = read(ANALYTICS_TS)
            analytics = analytics.replace('from "./env"', 'from "./env.ts"')
            analytics = analytics.replace('await import("@supabase/supabase-js")', 'await import("./supabase-stub.ts")')
            (tmp / "analytics.ts").write_text(analytics, encoding="utf-8")
            (tmp / "env.ts").write_text(read(ENV_TS), encoding="utf-8")
            (tmp / "supabase-stub.ts").write_text(ANALYTICS_SUPABASE_STUB, encoding="utf-8")
            (tmp / "harness.mjs").write_text(ANALYTICS_HARNESS, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, cwd=str(tmp), timeout=120, env=dict(os.environ),
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, out[-3000:])
            self.assertGreaterEqual(summary["checks"], 14)


@unittest.skipIf(find_node() is None, "Node 22+ 없음")
class PageviewErrorCodeRuntimeTests(unittest.TestCase):
    def test_route_exposes_error_code_from_analytics(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="207a-pv-") as td:
            tmp = pathlib.Path(td)
            route = read(PAGEVIEW_ROUTE)
            route = route.replace('from "next/server"', 'from "./next-server-stub.ts"')
            route = route.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
            route = route.replace('from "@/lib/search"', 'from "./search.ts"')
            route = route.replace('from "@/lib/types"', 'from "./types.ts"')
            (tmp / "route.ts").write_text(route, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "analytics-stub.ts").write_text(PAGEVIEW_ANALYTICS_STUB, encoding="utf-8")
            (tmp / "search.ts").write_text(read(SEARCH_TS).replace('from "./types"', 'from "./types.ts"'), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            (tmp / "harness.mjs").write_text(PAGEVIEW_ERRORCODE_HARNESS, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, cwd=str(tmp), timeout=120,
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, out[-3000:])


# ============================================================================ 4. P0-3
class VercelPlaceholderNoindexTests(unittest.TestCase):
    def test_lol_and_tft_mark_robots_noindex(self):
        for rel in ("lol/page.tsx", "tft/page.tsx"):
            text = read(SRC / "app" / rel)
            self.assertIn("...buildOgMetadata({", text, rel)
            self.assertIn("robots: { index: false, follow: false }", text, rel)

    def test_mission_and_guide_placeholder_noindex_when_data_absent(self):
        mission = read(SRC / "app" / "silver-palace" / "missions" / "[slug]" / "page.tsx")
        self.assertIn("return mission ? base : { ...base, robots: { index: false, follow: false } };", mission)
        guide = read(SRC / "app" / "guide" / "[slug]" / "page.tsx")
        self.assertIn("return guide ? base : { ...base, robots: { index: false, follow: false } };", guide)

    def test_silver_palace_links_point_to_github_pages_hub(self):
        link = read(SRC / "app" / "_external-links.ts")
        self.assertIn('export const SILVER_PALACE_HUB_URL = "https://goldmir-95.github.io/silver-palace/";', link)
        home = read(SRC / "app" / "page.tsx")
        self.assertIn("href: SILVER_PALACE_HUB_URL", home)
        self.assertNotIn('href: "/silver-palace"', home)
        shell = read(SRC / "app" / "_shell.tsx")
        self.assertIn('"silver-palace": SILVER_PALACE_HUB_URL', shell)
        self.assertIn("window.location.assign(href)", shell)
        mission = read(SRC / "app" / "silver-palace" / "missions" / "[slug]" / "page.tsx")
        self.assertIn("href={SILVER_PALACE_HUB_URL}", mission)
        not_found = read(SRC / "app" / "not-found.tsx")
        self.assertIn("href: SILVER_PALACE_HUB_URL", not_found)

    def test_no_domain_literal_in_tsx_keeps_142b_contract(self):
        for p in (SRC / "app").rglob("*.tsx"):
            if "lfg" in p.parts or "profile" in p.parts:
                continue
            self.assertNotIn("github.io", read(p), str(p))

    def test_no_known_broken_relative_hub_links_remain(self):
        for rel in ("page.tsx", "not-found.tsx", "_shell.tsx"):
            text = read(SRC / "app" / rel)
            self.assertNotIn('href: "/silver-palace"', text, rel)
        for p in (SRC / "app").rglob("*.tsx"):
            self.assertNotIn('href="/codes"', read(p), str(p))
            self.assertNotIn('href="/silver-palace"', read(p), str(p))


# ============================================================================ 5. P1-1 GA 동의 배너 닫기
@unittest.skipIf(quickjs is None, "quickjs 없음")
class GaConsentDismissTests(unittest.TestCase):
    HOST = "goldmir-95.github.io"
    GA4_ID = "G-TEST207A"

    @classmethod
    def setUpClass(cls):
        snippet_html = builder.ga4_loader_snippet(cls.GA4_ID, cls.HOST)
        cls.snippet = re.search(r"<script>(.*?)</script>", snippet_html, re.S).group(1)
        cls.prod_loc = {
            "protocol": "https", "hostname": cls.HOST, "host": cls.HOST,
            "origin": "https://" + cls.HOST, "pathname": "/ko/", "search": "", "hash": "",
        }

    MINI_DOM = r"""
var __store = __STORAGE__;
var __sstore = __SSTORE__;
var __timers = [];
var window = globalThis;
window.localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
if (__HAS_SS__) {
  window.sessionStorage = {
    getItem: function (k) { return Object.prototype.hasOwnProperty.call(__sstore, k) ? __sstore[k] : null; },
    setItem: function (k, v) { __sstore[k] = String(v); },
    removeItem: function (k) { delete __sstore[k]; }
  };
}
var navigator = { doNotTrack: null, globalPrivacyControl: false };
window.navigator = navigator;
var __scripts = [];
function __mk(tag) {
  return {
    tagName: String(tag).toUpperCase(), children: [], attrs: {}, textContent: "", parentNode: null, _handlers: {},
    setAttribute: function (k, v) { this.attrs[k] = String(v); },
    getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? this.attrs[k] : null; },
    addEventListener: function (type, fn) { this._handlers[type] = fn; },
    click: function () { if (this._handlers.click) this._handlers.click(); },
    appendChild: function (c) { this.children.push(c); c.parentNode = this; return c; },
    removeChild: function (c) { this.children = this.children.filter(function (x) { return x !== c; }); c.parentNode = null; return c; }
  };
}
function __find(root, id) {
  if (!root) return null;
  if (root.attrs && root.attrs.id === id) return root;
  var kids = root.children || [];
  for (var i = 0; i < kids.length; i += 1) { var f = __find(kids[i], id); if (f) return f; }
  return null;
}
var document = {
  head: { appendChild: function (s) { __scripts.push(s); } },
  createElement: function (tag) { return __mk(tag); },
  body: { children: [], attrs: { "data-page": "hub", "data-lang": "ko" },
    hasAttribute: function (n) { return Object.prototype.hasOwnProperty.call(this.attrs, n); },
    getAttribute: function (n) { return Object.prototype.hasOwnProperty.call(this.attrs, n) ? this.attrs[n] : null; },
    appendChild: function (c) { this.children.push(c); c.parentNode = this; return c; },
    removeChild: function (c) { this.children = this.children.filter(function (x) { return x !== c; }); c.parentNode = null; return c; } },
  documentElement: { attrs: { "lang": "ko" }, getAttribute: function (n) { return this.attrs[n] || null; } },
  querySelector: function () { return null; },
  querySelectorAll: function () { return []; },
  addEventListener: function () {}
};
window.document = document;
var location = __LOCATION__;
window.location = location;
var setTimeout = function (fn) { __timers.push(fn); return __timers.length; };
var clearTimeout = function () {};
"""

    STATE_JS = r"""JSON.stringify({
  scripts: __scripts.map(function (s) { return s.src || ""; }),
  gtag: typeof window.gtag,
  banner: !!__find(document.body, "nx-consent"),
  allowBtn: !!__find(document.body, "nx-consent-allow"),
  denyBtn: !!__find(document.body, "nx-consent-deny"),
  closeBtn: !!__find(document.body, "nx-consent-close"),
  launcher: !!__find(document.body, "nx-consent-open"),
  store: __store,
  sstore: __sstore,
  consentState: window.__NEXA_ANALYTICS_CONSENT__ ? window.__NEXA_ANALYTICS_CONSENT__.state() : ""
})"""

    def _run(self, storage=None, sstore=None, has_ss=True):
        ctx = quickjs.Context()
        pre = (self.MINI_DOM
               .replace("__STORAGE__", json.dumps(storage or {}))
               .replace("__SSTORE__", json.dumps(sstore or {}))
               .replace("__HAS_SS__", "true" if has_ss else "false")
               .replace("__LOCATION__", json.dumps(self.prod_loc)))
        ctx.eval(pre)
        ctx.eval(self.snippet)
        return ctx

    def _state(self, ctx):
        return json.loads(ctx.eval(self.STATE_JS))

    def _click(self, ctx, el_id):
        ctx.eval(f'__find(document.body, {json.dumps(el_id)}).click();')

    def test_close_dismisses_banner_via_session_storage(self):
        ctx = self._run()
        st = self._state(ctx)
        self.assertTrue(st["banner"] and st["closeBtn"], st)
        self._click(ctx, "nx-consent-close")
        st = self._state(ctx)
        self.assertFalse(st["banner"], st)
        self.assertTrue(st["launcher"], "닫은 뒤에는 작은 설정 런처만 남는다")
        self.assertEqual(st["sstore"].get("nexa:analytics:dismissed"), "1")
        self.assertEqual(st["consentState"], "undecided")
        self.assertEqual(st["scripts"], [])
        self.assertEqual(st["gtag"], "undefined")

    def test_dismiss_persists_for_session_reload_and_reopens(self):
        ctx = self._run()
        self._click(ctx, "nx-consent-close")
        sstore = self._state(ctx)["sstore"]
        # 같은 세션 새 문서: 배너는 다시 뜨지 않는다
        ctx2 = self._run(sstore=sstore)
        st2 = self._state(ctx2)
        self.assertFalse(st2["banner"])
        self.assertTrue(st2["launcher"])
        self.assertEqual(st2["scripts"], [])
        # 런처로 다시 열기
        self._click(ctx2, "nx-consent-open")
        st3 = self._state(ctx2)
        self.assertTrue(st3["banner"] and st3["allowBtn"] and st3["denyBtn"] and st3["closeBtn"], st3)
        # 다시 닫기 → 다시 숨김
        self._click(ctx2, "nx-consent-close")
        self.assertFalse(self._state(ctx2)["banner"])
        # 열기 → 허용: 동의 상태 저장 + dismissed 초기화
        self._click(ctx2, "nx-consent-open")
        self._click(ctx2, "nx-consent-allow")
        st4 = self._state(ctx2)
        self.assertEqual(st4["store"].get("nexa:analytics:consent"), "granted")
        self.assertNotIn("nexa:analytics:dismissed", st4["sstore"])
        self.assertEqual(st4["scripts"], [f"https://www.googletagmanager.com/gtag/js?id={self.GA4_ID}"])
        self.assertFalse(st4["banner"])
        self.assertTrue(st4["launcher"])

    def test_close_then_deny_and_without_session_storage_compat(self):
        ctx = self._run()
        self._click(ctx, "nx-consent-close")
        self._click(ctx, "nx-consent-open")
        self._click(ctx, "nx-consent-deny")
        st = self._state(ctx)
        self.assertEqual(st["store"].get("nexa:analytics:consent"), "denied")
        self.assertEqual(st["store"].get("nexa:analytics:optout"), "1")
        self.assertNotIn("nexa:analytics:dismissed", st["sstore"])
        self.assertEqual(st["scripts"], [])
        self.assertFalse(st["banner"])
        # sessionStorage 가 없는 환경(기존 092-A 하네스처럼)에서는 배너가 그대로 보인다
        ctx2 = self._run(has_ss=False)
        st2 = self._state(ctx2)
        self.assertTrue(st2["banner"] and st2["closeBtn"])
        self._click(ctx2, "nx-consent-close")
        st3 = self._state(ctx2)
        self.assertFalse(st3["banner"])
        self.assertTrue(st3["launcher"])

    def test_snippet_static_tokens(self):
        srcdoc = read(BUILD_PY)
        self.assertIn("nexa:analytics:dismissed", srcdoc)
        self.assertIn("on(c,dismiss);", srcdoc)
        self.assertIn("if(st==='undecided'&&!dismissed())", srcdoc)
        self.assertIn("DK='nexa:analytics:dismissed'", srcdoc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
