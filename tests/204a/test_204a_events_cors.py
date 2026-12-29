#!/usr/bin/env python3
"""204-A 회귀 테스트 — `/api/events/pageview` · `/api/events/search` Cross-Origin(CORS) 화이트리스트.

    python3 -m pytest tests/204a/ -v

검증 층
  1) 정적 계약 — 정확한 Origin 화이트리스트 5곳(goldmir-95.github.io · goldmir-95-github-io.vercel.app ·
     localhost:3000 · tierq.pages.dev · tierq-api.vercel.app — TIERQ 전환 준비 병행 유지)만 · `*` 와일드카드 0 · preflight 헤더 5종(ACAO · ACAM `POST, OPTIONS` · ACAH `Content-Type` ·
     Max-Age `86400` · Vary `Origin`) · POST 모든 응답에 withCors · 기존 GET/PUT/DELETE 405 · PII 가드 유지 ·
     `any`·`@ts-ignore` 0
  2) Node 22 런타임 하네스 — 실제 route.OPTIONS · route.POST 호출(NextResponse 헤더는 실런타임처럼 Headers)
     · 허용 Origin 5곳 OPTIONS → 204 + 정확한 CORS 헤더
     · 비허용 Origin(evil.example.com 등 9종 + Origin 없음) OPTIONS → 403 + ACAO 없음
     · 허용 Origin POST(202·400·413) → ACAO + Vary: Origin / 비허용 Origin POST → ACAO 없음
     · 기존 PII 차단 · is_test 구분 · GET/PUT/DELETE 405 · Cache-Control: no-store 회귀 0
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
PAGEVIEW_TS = SRC / "app" / "api" / "events" / "pageview" / "route.ts"
SEARCH_TS = SRC / "app" / "api" / "events" / "search" / "route.ts"
SEARCH_LIB_TS = LIB / "search.ts"
TYPES_TS = LIB / "types.ts"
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
    "http://goldmir-95.github.io",
    "https://goldmir-95.github.io.evil.example.com",
    "https://evil-goldmir-95.github.io",
    "https://goldmir-95-github-io.vercel.app.evil.example.com",
    "http://localhost:3001",
    "https://localhost:3000",
    "https://www.goldmir-95.github.io",
    "null",
]
PREFLIGHT_HEADERS = {
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
}
PII_QUERIES = [
    "user@example.com", "a @ naver . com", "010-1234-5678", "01012345678",
    "+82-10-9876-5432", "https://evil.example/a?b=1", "www.example.com/login",
    "900101-1234567", "4111-1111-1111-1111", "bit.ly/3xYzAb",
]
PII_PATHS = [
    "/u/user@example.com/", "/x/010-1234-5678/", "/x/900101-1234567/",
    "/c/4111-1111-1111-1111/", "/go/https://evil.com/x", "/x/www.naver.com/x",
]


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def code_only(text: str) -> str:
    """줄 주석·블록 주석을 걷어낸 코드만 남긴다(정적 검사용)."""
    without_block = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(l for l in without_block.splitlines() if not l.lstrip().startswith("//"))


def allowed_origins_in(code: str) -> list[str]:
    m = re.search(r"const CORS_ALLOWED_ORIGINS: readonly string\[\] = \[(.*?)\];", code, re.S)
    assert m is not None, "CORS_ALLOWED_ORIGINS 선언 없음"
    return re.findall(r'"([^"]+)"', m.group(1))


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


# ============================================================================ 1. 정적 계약
class EventsCorsStaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pv_text = read(PAGEVIEW_TS)
        cls.sr_text = read(SEARCH_TS)
        cls.pv = code_only(cls.pv_text)
        cls.sr = code_only(cls.sr_text)

    def test_whitelist_is_exact_configured_origins_in_both_routes(self):
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            self.assertEqual(allowed_origins_in(code), ALLOWED_ORIGINS, name)

    def test_no_wildcard_origin_anywhere(self):
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            self.assertNotRegex(
                code,
                r'Access-Control-Allow-Origin"\s*:\s*"\*"',
                f"{name}: ACAO 와일드카드 금지",
            )
            self.assertNotIn('"*"', code, f"{name}: 와일드카드 리터럴 금지")
            self.assertNotIn("Access-Control-Allow-Credentials", code, name)

    def test_acao_only_from_matched_whitelist_origin_variable(self):
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            acao_values = re.findall(r'"Access-Control-Allow-Origin"\s*:\s*([^,\n}]+)', code)
            self.assertTrue(acao_values, name)
            for value in acao_values:
                self.assertEqual(value.strip(), "origin", f"{name}: ACAO 는 화이트리스트에서 고른 origin 만")

    def test_preflight_headers_and_status_contract(self):
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            self.assertIn("function OPTIONS(request: Request): NextResponse {", code, name)
            self.assertIn("export { OPTIONS };", code, name)
            self.assertIn("status: 204", code, name)
            self.assertIn('"Access-Control-Allow-Methods": CORS_ALLOW_METHODS', code, name)
            self.assertIn('"Access-Control-Allow-Headers": CORS_ALLOW_HEADERS', code, name)
            self.assertIn('"Access-Control-Max-Age": CORS_MAX_AGE', code, name)
            self.assertIn('const CORS_ALLOW_METHODS = "POST, OPTIONS";', code, name)
            self.assertIn('const CORS_ALLOW_HEADERS = "Content-Type";', code, name)
            self.assertIn('const CORS_MAX_AGE = "86400";', code, name)
            self.assertIn("Vary: \"Origin\"", code, name)
            self.assertIn('return fail(403, "origin_not_allowed", { Vary: "Origin" });', code, name)

    def test_post_wraps_every_response_with_cors(self):
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            self.assertIn("return withCors(request, await handlePost(request));", code, name)
            self.assertIn("async function handlePost(request: Request): Promise<NextResponse> {", code, name)
            # POST 본문의 모든 응답은 handlePost 안에서 만들고, 밖에서는 withCors 로만 나간다.
            post_wrapper = code.split("export async function POST(request: Request): Promise<NextResponse> {", 1)[1]
            self.assertTrue(post_wrapper.lstrip().startswith("return withCors(request, await handlePost(request));"), name)
            self.assertIn("function withCors(request: Request, response: NextResponse): NextResponse {", code, name)

    def test_existing_method_guards_and_pii_guards_unchanged(self):
        self.assertIn("export async function POST(request: Request): Promise<NextResponse>", self.pv)
        self.assertIn("export async function POST(request: Request): Promise<NextResponse>", self.sr)
        for name, code in (("pageview", self.pv), ("search", self.sr)):
            for method in ("GET", "PUT", "DELETE"):
                self.assertIn(f"export function {method}(): NextResponse {{", code, name)
            self.assertIn('return fail(405, "method_not_allowed", { Allow: "POST" });', code, name)
            self.assertIn('const NO_STORE = { "Cache-Control": "no-store" } as const;', code, name)
        self.assertIn('import { containsPii } from "@/lib/search";', self.pv)
        self.assertIn("if (containsPii(trimmed)) return { path: null, piiBlocked: true };", self.pv)
        self.assertIn("const isTest = body.is_test === true;", self.pv)
        self.assertIn('import { containsPii, sanitizeQuery } from "@/lib/search";', self.sr)
        self.assertIn("const isTest = body.is_test === true;", self.sr)
        self.assertIn("const queryNorm = sanitizeQuery(rawQuery);", self.sr)
        self.assertIn("export const dynamic = \"force-dynamic\";", self.pv)
        self.assertIn("export const runtime = \"nodejs\";", self.pv)
        self.assertIn("export const dynamic = \"force-dynamic\";", self.sr)
        self.assertIn("export const runtime = \"nodejs\";", self.sr)

    def test_no_any_or_ts_ignore(self):
        for name, text in (("pageview", self.pv_text), ("search", self.sr_text)):
            self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", text), f"{name}: any 타입")
            self.assertNotIn("@ts-ignore", text, name)
            self.assertNotIn("@ts-expect-error", text, name)


# ============================================================================ 2. Node 22 런타임 하네스
NEXT_SERVER_STUB = """export class NextResponse {
  status: number;
  body: unknown;
  headers: Headers;
  constructor(body: unknown, init?: { status?: number; headers?: Record<string, string> | Headers }) {
    this.body = body;
    this.status = init?.status ?? 200;
    this.headers = new Headers(init?.headers ?? {});
  }
  static json(body: unknown, init?: { status?: number; headers?: Record<string, string> }) {
    return new NextResponse(body, init);
  }
  async json() { return this.body; }
}
"""

ANALYTICS_STUB = """export const pvCalls: Array<Record<string, unknown>> = [];
export const searchCalls: Array<Record<string, unknown>> = [];
export async function recordPageView(input: Record<string, unknown>) {
  pvCalls.push(input);
  return { stored: true, storage: "supabase", error_code: null };
}
export async function recordSearchEvent(input: Record<string, unknown>) {
  searchCalls.push(input);
  return { stored: true, storage: "supabase", error_code: null };
}
export function resetCalls() { pvCalls.length = 0; searchCalls.length = 0; }
"""

ROUTE_HARNESS = r"""
import * as pv from "./pageview-route.ts";
import * as sr from "./search-route.ts";
import { pvCalls, searchCalls, resetCalls } from "./analytics-stub.ts";

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";
function pvReq(method, opts) {
  opts = opts || {};
  const headers = { ...(opts.headers || {}) };
  if (opts.origin !== undefined) headers.origin = opts.origin;
  if (opts.body !== undefined) headers["content-type"] = "application/json";
  return new Request("https://nexa.test/api/events/pageview", {
    method, headers, body: opts.body === undefined ? undefined : (typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body)),
  });
}
function srReq(method, opts) {
  opts = opts || {};
  const headers = { ...(opts.headers || {}) };
  if (opts.origin !== undefined) headers.origin = opts.origin;
  if (opts.body !== undefined) headers["content-type"] = "application/json";
  return new Request("https://nexa.test/api/events/search", {
    method, headers, body: opts.body === undefined ? undefined : (typeof opts.body === "string" ? opts.body : JSON.stringify(opts.body)),
  });
}
function optReq(route, path, origin) {
  const headers = { "access-control-request-method": "POST", "access-control-request-headers": "content-type" };
  if (origin !== undefined) headers.origin = origin;
  return new Request("https://nexa.test" + path, { method: "OPTIONS", headers });
}
const ALLOWED = __ALLOWED__;
const DISALLOWED = __DISALLOWED__;
const EXPECT_PREFLIGHT = __PREFLIGHT__;
const pvBody = { browser_id: UUID, path: "/ko/guides/silver-palace-boss-combat-guide/", lang: "ko", device_class: "mobile" };
const srBody = { session_id: UUID, query: "실버 팰리스", results: 3, lang: "ko", game_slug: "silver-palace" };

// 1) 허용 Origin 5곳 OPTIONS → 204 + 정확한 CORS 헤더 (두 라우트 모두)
for (const [label, route, path] of [["pageview", pv, "/api/events/pageview"], ["search", sr, "/api/events/search"]]) {
  for (const origin of ALLOWED) {
    const r = await route.OPTIONS(optReq(route, path, origin));
    const body = await r.json();
    ok(label + " OPTIONS 204 " + origin, r.status === 204, r.status);
    ok(label + " ACAO echo " + origin, r.headers.get("access-control-allow-origin") === origin, r.headers.get("access-control-allow-origin"));
    for (const [h, v] of Object.entries(EXPECT_PREFLIGHT)) {
      ok(label + " preflight " + h + " " + origin, r.headers.get(h) === v, r.headers.get(h));
    }
    ok(label + " OPTIONS body empty " + origin, body === null || body === "", body);
    ok(label + " OPTIONS no wildcard " + origin, r.headers.get("access-control-allow-origin") !== "*", null);
    ok(label + " OPTIONS no credentials " + origin, !r.headers.has("access-control-allow-credentials"), null);
  }
  // 2) 비허용 Origin + Origin 없음 → 403 + ACAO 없음
  for (const origin of DISALLOWED) {
    const r = await route.OPTIONS(optReq(route, path, origin));
    const j = await r.json();
    ok(label + " OPTIONS 403 " + origin, r.status === 403 && j.ok === false && j.error === "origin_not_allowed", { status: r.status, j });
    ok(label + " OPTIONS no ACAO " + origin, !r.headers.has("access-control-allow-origin"), r.headers.get("access-control-allow-origin"));
    ok(label + " OPTIONS Vary " + origin, r.headers.get("vary") === "Origin", r.headers.get("vary"));
  }
  let r0 = await route.OPTIONS(optReq(route, path, undefined));
  let j0 = await r0.json();
  ok(label + " OPTIONS no Origin → 403", r0.status === 403 && j0.error === "origin_not_allowed" && !r0.headers.has("access-control-allow-origin"), { status: r0.status, j: j0 });
}

// 3) 허용 Origin POST(pageview) → 202 + ACAO + Vary: Origin
resetCalls();
for (const origin of ALLOWED) {
  resetCalls();
  const r = await pv.POST(pvReq("POST", { origin, body: pvBody }));
  const j = await r.json();
  ok("pv POST 202 " + origin, r.status === 202 && j.ok === true && j.stored === true && pvCalls.length === 1, { status: r.status, j });
  ok("pv POST ACAO " + origin, r.headers.get("access-control-allow-origin") === origin, r.headers.get("access-control-allow-origin"));
  ok("pv POST Vary " + origin, r.headers.get("vary") === "Origin", r.headers.get("vary"));
  ok("pv POST no-store " + origin, r.headers.get("cache-control") === "no-store", r.headers.get("cache-control"));
  ok("pv POST no wildcard " + origin, r.headers.get("access-control-allow-origin") !== "*", null);
}

// 4) 허용 Origin POST(search) → 202 + ACAO + Vary: Origin
for (const origin of ALLOWED) {
  resetCalls();
  const r = await sr.POST(srReq("POST", { origin, body: srBody }));
  const j = await r.json();
  ok("sr POST 202 " + origin, r.status === 202 && j.ok === true && j.stored === true && searchCalls.length === 1, { status: r.status, j });
  ok("sr POST ACAO " + origin, r.headers.get("access-control-allow-origin") === origin, r.headers.get("access-control-allow-origin"));
  ok("sr POST Vary " + origin, r.headers.get("vary") === "Origin", r.headers.get("vary"));
  ok("sr POST no-store " + origin, r.headers.get("cache-control") === "no-store", r.headers.get("cache-control"));
}

// 5) 비허용 Origin · Origin 없음 POST → 기존 처리 그대로, ACAO 없음 + Vary: Origin
for (const origin of DISALLOWED) {
  resetCalls();
  const r = await pv.POST(pvReq("POST", { origin, body: pvBody }));
  const j = await r.json();
  ok("pv POST disallowed processed " + origin, r.status === 202 && j.stored === true && pvCalls.length === 1, { status: r.status, j });
  ok("pv POST disallowed no ACAO " + origin, !r.headers.has("access-control-allow-origin"), r.headers.get("access-control-allow-origin"));
  ok("pv POST disallowed Vary " + origin, r.headers.get("vary") === "Origin", r.headers.get("vary"));
  resetCalls();
  const r2 = await sr.POST(srReq("POST", { origin, body: srBody }));
  const j2 = await r2.json();
  ok("sr POST disallowed processed " + origin, r2.status === 202 && j2.stored === true && searchCalls.length === 1, { status: r2.status, j: j2 });
  ok("sr POST disallowed no ACAO " + origin, !r2.headers.has("access-control-allow-origin"), r2.headers.get("access-control-allow-origin"));
}
resetCalls();
let rn = await pv.POST(pvReq("POST", { body: pvBody }));
ok("pv POST no Origin processed · no ACAO", rn.status === 202 && !rn.headers.has("access-control-allow-origin") && rn.headers.get("vary") === "Origin", rn.status);
resetCalls();
rn = await sr.POST(srReq("POST", { body: srBody }));
ok("sr POST no Origin processed · no ACAO", rn.status === 202 && !rn.headers.has("access-control-allow-origin") && rn.headers.get("vary") === "Origin", rn.status);

// 6) 오류 응답(400/413/500)에도 허용 Origin 이면 ACAO + Vary: Origin
resetCalls();
let re = await pv.POST(pvReq("POST", { origin: ALLOWED[0], body: "{not-json" }));
ok("pv invalid_json 400 + CORS", re.status === 400 && (await re.json()).error === "invalid_json"
   && re.headers.get("access-control-allow-origin") === ALLOWED[0] && re.headers.get("vary") === "Origin", re.status);
re = await pv.POST(pvReq("POST", { origin: ALLOWED[1], body: JSON.stringify({ pad: "x".repeat(5000) }) }));
ok("pv 413 + CORS", re.status === 413 && (await re.json()).error === "payload_too_large"
   && re.headers.get("access-control-allow-origin") === ALLOWED[1] && re.headers.get("vary") === "Origin", re.status);
re = await pv.POST(pvReq("POST", { origin: ALLOWED[2], body: "[1,2,3]" }));
ok("pv invalid_body 400 + CORS", re.status === 400 && (await re.json()).error === "invalid_body"
   && re.headers.get("access-control-allow-origin") === ALLOWED[2], re.status);
re = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: "{not-json" }));
ok("sr invalid_json 400 + CORS", re.status === 400 && (await re.json()).error === "invalid_json"
   && re.headers.get("access-control-allow-origin") === ALLOWED[0] && re.headers.get("vary") === "Origin", re.status);
re = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: JSON.stringify({ session_id: UUID, results: 1 }) }));
ok("sr missing_query 400 + CORS", re.status === 400 && (await re.json()).error === "missing_query"
   && re.headers.get("access-control-allow-origin") === ALLOWED[0], re.status);
re = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: JSON.stringify({ ...srBody, results: -5 }) }));
ok("sr invalid_results 400 + CORS", re.status === 400 && (await re.json()).error === "invalid_results"
   && re.headers.get("access-control-allow-origin") === ALLOWED[0], re.status);
re = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: JSON.stringify({ ...srBody, pad: "x".repeat(5000) }) }));
ok("sr 413 + CORS", re.status === 413 && (await re.json()).error === "payload_too_large"
   && re.headers.get("access-control-allow-origin") === ALLOWED[0], re.status);
re = await sr.POST(srReq("POST", { origin: "https://evil.example.com", body: "{not-json" }));
ok("sr 400 disallowed no ACAO", re.status === 400 && !re.headers.has("access-control-allow-origin") && re.headers.get("vary") === "Origin", re.status);

// 7) GET/PUT/DELETE 405 · Allow: POST 유지 (CORS 헤더는 붙이지 않는다)
for (const [label, route] of [["pageview", pv], ["search", sr]]) {
  for (const m of ["GET", "PUT", "DELETE"]) {
    const resp = await route[m]();
    const j = await resp.json();
    ok(label + " " + m + " 405", resp.status === 405 && j.error === "method_not_allowed" && resp.headers.get("allow") === "POST"
       && !resp.headers.has("access-control-allow-origin"), { status: resp.status, j, allow: resp.headers.get("allow") });
  }
}

// 8) PII 차단 회귀 0 — pageview PII path
resetCalls();
const PII_PATHS = __PII_PATHS__;
let blocked = 0;
for (const p of PII_PATHS) {
  resetCalls();
  const out = await pv.POST(pvReq("POST", { origin: ALLOWED[0], body: { ...pvBody, path: p } }));
  const j = await out.json();
  if (out.status === 202 && j.ok === true && j.stored === false && j.pii_blocked === true && j.storage === "skipped" && pvCalls.length === 0
      && out.headers.get("access-control-allow-origin") === ALLOWED[0]) blocked += 1;
  else console.log("FAIL pv PII path not blocked " + p + " :: " + JSON.stringify({ status: out.status, j, calls: pvCalls.length }));
}
ok("pv PII paths blocked (" + blocked + "/" + PII_PATHS.length + ") + CORS", blocked === PII_PATHS.length, blocked);
resetCalls();
rn = await pv.POST(pvReq("POST", { origin: ALLOWED[0], body: { ...pvBody, path: "/u/user@example.com/" } }));
ok("pv PII path raw never echoed", !JSON.stringify(await rn.json()).includes("example.com"), null);

// 9) PII 차단 회귀 0 — search PII query (zero_result_query 항상 null · 저장 0)
const PII_QUERIES = __PII_QUERIES__;
let sblocked = 0;
for (const q of PII_QUERIES) {
  resetCalls();
  const out = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: { session_id: UUID, query: q, results: 0, lang: "ko", game_slug: "lol" } }));
  const j = await out.json();
  if (out.status === 202 && j.pii_blocked === true && j.stored === false && j.storage === "skipped" && j.query_norm === null
      && j.zero_result_query === null && searchCalls.length === 0 && out.headers.get("access-control-allow-origin") === ALLOWED[0]) sblocked += 1;
  else console.log("FAIL sr PII query not blocked " + q + " :: " + JSON.stringify({ status: out.status, j, calls: searchCalls.length }));
}
ok("sr PII queries blocked (" + sblocked + "/" + PII_QUERIES.length + ") + CORS", sblocked === PII_QUERIES.length, sblocked);

// 10) is_test 구분 · 정상 저장 회귀 0
resetCalls();
let rt = await sr.POST(srReq("POST", { origin: ALLOWED[0], body: { ...srBody, results: 0, is_test: true } }));
let jt = await rt.json();
ok("sr safe zero-result query kept + is_test true", rt.status === 202 && jt.zero_result_query === "실버 팰리스"
   && searchCalls.length === 1 && searchCalls[0].is_test === true, { j: jt, calls: searchCalls });
resetCalls();
rt = await sr.POST(srReq("POST", { body: { ...srBody, is_test: "yes", game_slug: "LOL!" } }));
jt = await rt.json();
ok("sr is_test string → false · bad game_slug → null", rt.status === 202 && searchCalls.length === 1
   && searchCalls[0].is_test === false && searchCalls[0].game_slug === null, searchCalls[0]);
resetCalls();
rt = await pv.POST(pvReq("POST", { origin: ALLOWED[2], body: { ...pvBody, is_test: true, device_class: "bot", referrer_host: "https://goldmir-95.github.io/lol/" } }));
jt = await rt.json();
ok("pv is_test true · device_class fallback · internal referrer", rt.status === 202 && pvCalls.length === 1
   && pvCalls[0].is_test === true && pvCalls[0].device_class === "unknown" && pvCalls[0].referrer_host === "internal"
   && rt.headers.get("access-control-allow-origin") === ALLOWED[2], { j: jt, calls: pvCalls });

// 11) Vary: Origin 은 응답마다 정확히 한 번(중복·누락 0)
for (const origin of [ALLOWED[0], "https://evil.example.com"]) {
  const r = await pv.POST(pvReq("POST", { origin, body: pvBody }));
  ok("Vary Origin once " + origin, r.headers.get("vary") === "Origin" && (r.headers.get("vary") || "").split(",").length === 1, r.headers.get("vary"));
}

console.log(JSON.stringify({ suite: "204a_events_cors", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""


@unittest.skipIf(find_node() is None, "Node 22+ 가 없어 런타임 하네스를 건너뜁니다")
class EventsCorsNodeHarnessTests(unittest.TestCase):
    def test_events_cors_runtime_contract(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="204a-cors-") as td:
            tmp = pathlib.Path(td)
            pv = read(PAGEVIEW_TS)
            pv = pv.replace('from "next/server"', 'from "./next-server-stub.ts"')
            pv = pv.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
            pv = pv.replace('from "@/lib/search"', 'from "./search.ts"')
            pv = pv.replace('from "@/lib/types"', 'from "./types.ts"')
            sr = read(SEARCH_TS)
            sr = sr.replace('from "next/server"', 'from "./next-server-stub.ts"')
            sr = sr.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
            sr = sr.replace('from "@/lib/search"', 'from "./search.ts"')
            sr = sr.replace('from "@/lib/types"', 'from "./types.ts"')
            for name, src in (("pv", pv), ("sr", sr)):
                for spec in ("next/server", "@/lib/analytics", "@/lib/search", "@/lib/types"):
                    self.assertNotIn(f'"{spec}"', src, f"{name}: 치환 안 된 import {spec}")
            (tmp / "pageview-route.ts").write_text(pv, encoding="utf-8")
            (tmp / "search-route.ts").write_text(sr, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "analytics-stub.ts").write_text(ANALYTICS_STUB, encoding="utf-8")
            (tmp / "search.ts").write_text(read(SEARCH_LIB_TS).replace('from "./types"', 'from "./types.ts"'), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            harness = (
                ROUTE_HARNESS
                .replace("__ALLOWED__", json.dumps(ALLOWED_ORIGINS))
                .replace("__DISALLOWED__", json.dumps(DISALLOWED_ORIGINS))
                .replace("__PREFLIGHT__", json.dumps(PREFLIGHT_HEADERS))
                .replace("__PII_PATHS__", json.dumps(PII_PATHS))
                .replace("__PII_QUERIES__", json.dumps(PII_QUERIES, ensure_ascii=False))
            )
            (tmp / "harness.mjs").write_text(harness, encoding="utf-8")
            proc = subprocess.run(
                [node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                capture_output=True, text=True, cwd=str(tmp), timeout=120,
            )
            out = proc.stdout + proc.stderr
            self.assertEqual(proc.returncode, 0, out[-4000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, out[-4000:])
            self.assertGreaterEqual(summary["checks"], 150)


if __name__ == "__main__":
    unittest.main(verbosity=2)
