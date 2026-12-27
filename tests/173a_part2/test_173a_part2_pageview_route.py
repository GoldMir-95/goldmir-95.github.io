#!/usr/bin/env python3
"""173-A 보완 회귀 테스트 — `/api/events/pageview` `device_class` 4값 화이트리스트 · PII/UA/IP 미저장.

    python3 -m pytest tests/173a_part2/ -v

검증 층
  1) 정적 계약 — 4값 화이트리스트(mobile·tablet·desktop·unknown) · UA 원문·IP 미저장 · IP 헤더 미사용 ·
     page_views 컬럼 화이트리스트(browser_id·path·referrer_host·utm_*·lang·is_test·device_class)만 전달 ·
     `any`·`@ts-ignore` 0 · 내부 import 는 실제 export 와 일치
  2) Python 미러 교차 — UA 분류(모바일·태블릿·데스크톱·unknown) · path/host/utm 정규화가 route.ts 규칙과 동일
  3) PII 차단 — search.ts PII_PATTERNS 12종을 route 가 containsPii 로 재사용, PII path 는 recordPageView 전에 skip
  4) Node 22 런타임 하네스(없으면 skip) — 실제 route.POST 호출
     · device_class: 유효 4값 유지 · 미전달/위반(대문자·bot·UA 원문·숫자·null) → 서버 UA 분류 → unknown
     · UA 헤더 분류(iphone/ipad/android phone/android tablet/windows/mac/linux/bot/없음)
     · 기록된 pageView 행에 UA 원문·IP·추가 필드 0 (키 9개 화이트리스트 그대로)
     · path 정규화·PII skip · referrer_host host 추출·internal 정규화 · utm 정규화 · lang/is_test 정규화
     · 400/413/405 계약 · Cache-Control: no-store
  5) #316(006) 결합 호환 — analytics.ts 에 `normalizeDeviceClass` 가 있으면(PR #316 병합 판본) insertPageView 가
     device_class 를 4값만 저장하고 UA 원문은 null 로 버리는지 Node 하네스로 확인. 없으면 skip 사유 기록.

`tests/173a_part2/` 는 PR #316(tests/173a)과 파일이 겹치지 않는다(충돌 0).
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

ROOT = pathlib.Path(__file__).resolve().parents[2]
APP = ROOT / "nextjs-app"
SRC = APP / "src"
LIB = SRC / "lib"
ROUTE_TS = SRC / "app" / "api" / "events" / "pageview" / "route.ts"
SEARCH_TS = LIB / "search.ts"
ANALYTICS_TS = LIB / "analytics.ts"
TYPES_TS = LIB / "types.ts"
NODE_CANDIDATES = (os.environ.get("NEXA_NODE"), shutil.which("node"), "/workspace/tools/node/bin/node")

DEVICE_CLASSES = ["mobile", "tablet", "desktop", "unknown"]
PAGE_VIEW_KEYS = ["browser_id", "path", "referrer_host", "utm_source", "utm_medium", "utm_campaign",
                  "lang", "is_test", "device_class"]
FORBIDDEN_IP_HEADERS = ("x-forwarded-for", "x-real-ip", "cf-connecting-ip", "true-client-ip", "x-client-ip",
                        "forwarded")


def read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def code_only(text: str) -> str:
    """줄 주석·블록 주석을 걷어낸 코드만 남긴다(정적 검사용)."""
    without_block = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(l for l in without_block.splitlines() if not l.lstrip().startswith("//"))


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
class PageviewStaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROUTE_TS
        cls.text = read(ROUTE_TS)
        cls.code = code_only(cls.text)
        cls.analytics = read(ANALYTICS_TS)
        cls.types = read(TYPES_TS)
        cls.search = read(SEARCH_TS)

    def test_route_exists_and_exports_handlers_only(self):
        self.assertTrue(ROUTE_TS.is_file(), "nextjs-app/src/app/api/events/pageview/route.ts 없음")
        self.assertIn('export const dynamic = "force-dynamic";', self.text)
        self.assertIn('export const runtime = "nodejs";', self.text)
        self.assertIn("export async function POST(request: Request): Promise<NextResponse>", self.text)
        for method in ("GET", "PUT", "DELETE"):
            self.assertIn(f"export function {method}(): NextResponse", self.text)
            self.assertIn(f'return fail(405, "method_not_allowed", {{ Allow: "POST" }});', self.text)
        exports = re.findall(r"^export\s+(?:async\s+)?(?:function|const)\s+(\w+)", self.text, re.M)
        self.assertEqual(sorted(exports), ["DELETE", "GET", "POST", "PUT", "dynamic", "runtime"], exports)

    def test_device_class_whitelist_is_exact_four_values(self):
        m = re.search(r"const DEVICE_CLASSES: readonly DeviceClassValue\[\] = \[(.*?)\];", self.text, re.S)
        self.assertIsNotNone(m, "DEVICE_CLASSES 선언 없음")
        values = re.findall(r'"([a-z]+)"', m.group(1))
        self.assertEqual(values, DEVICE_CLASSES)
        self.assertIn('type DeviceClassValue = "mobile" | "tablet" | "desktop" | "unknown";', self.text)
        # 006 CHECK(page_views_device_class_allowed) 와 같은 4값 — 다른 값·컬럼 없음
        self.assertEqual(re.findall(r'"([a-z]+)"', m.group(1)), DEVICE_CLASSES)
        for forbidden in ("bot", "other", "tv", "console", "crawler"):
            self.assertNotIn(f'"{forbidden}"', m.group(1))

    def test_no_any_or_ts_ignore(self):
        self.assertIsNone(re.search(r":\s*any\b|\bas\s+any\b", self.text), "any 타입 사용")
        self.assertNotIn("@ts-ignore", self.text)
        self.assertNotIn("@ts-expect-error", self.text)

    def test_imports_resolve_to_real_exports(self):
        self.assertIn('import { recordPageView } from "@/lib/analytics";', self.text)
        self.assertIn('import { containsPii } from "@/lib/search";', self.text)
        self.assertRegex(self.analytics, r"export async function recordPageView\(")
        self.assertRegex(self.search, r"export function containsPii\(")
        m = re.search(r'import type \{([^}]+)\} from "@/lib/types";', self.text)
        self.assertIsNotNone(m)
        for name in [n.strip() for n in m.group(1).split(",") if n.strip()]:
            self.assertRegex(self.types, rf"export (?:type|interface) {name}\b", f"types.ts 에 {name} 없음")

    def test_never_reads_ip_headers_or_stores_user_agent_or_ip(self):
        for header in FORBIDDEN_IP_HEADERS:
            self.assertNotIn(header, self.code.lower(), f"IP 헤더 사용: {header}")
        self.assertNotIn("request.ip", self.code)
        # User-Agent 는 request.headers.get("user-agent") 한 곳에서만 읽는다
        ua_reads = re.findall(r'headers\.get\(([^)]*)\)', self.code)
        self.assertEqual(ua_reads, ['"user-agent"'])
        self.assertIsNone(re.search(r"console\.|logger\.", self.code), "로그 출력 없음")
        # 기록 행(pageView)에 UA 원문·IP 를 넣지 않는다
        block = re.search(r"const pageView: PageViewPayload = \{(.*?)\};", self.code, re.S)
        self.assertIsNotNone(block, "pageView 객체 리터럴 없음")
        keys = re.findall(r"^\s*([a-z_]+)\s*[:,]", block.group(1), re.M)
        self.assertEqual(keys, PAGE_VIEW_KEYS)
        for forbidden in ("user_agent", "userAgent", "ip", "ip_address", "remote_addr", "email", "phone"):
            self.assertNotIn(forbidden, block.group(1), f"pageView 에 금지 필드: {forbidden}")

    def test_record_page_view_call_and_202_contract(self):
        self.assertIn("const record = await recordPageView(pageView);", self.code)
        self.assertIn("stored: record.stored", self.code)
        self.assertIn("storage: record.storage", self.code)
        self.assertEqual(self.code.count("fail(500"), 1, "5xx 경로는 예상 밖 외부 예외 1곳뿐")
        self.assertIn('const NO_STORE = { "Cache-Control": "no-store" } as const;', self.code)
        # 응답에 사용자 입력 원문(UA·path 원문)을 싣지 않는다 — device_class 4값과 record 결과만
        self.assertIn('const base = { ok: true as const, device_class: deviceClass };', self.code)
        for token in ("userAgent", "rawUserAgent", "rawText"):
            res_blocks = re.findall(r"NextResponse\.json\(\s*\{[^}]*\}", self.code, re.S)
            for rb in res_blocks:
                if token == "rawText":
                    continue
                self.assertNotIn(token, rb, f"응답에 {token} 노출")

    def test_device_class_resolution_order_and_pii_guard(self):
        # body 4값 화이트리스트 → 아니면 UA 분류 → unknown
        self.assertIn("function isDeviceClass(value: unknown): value is DeviceClassValue", self.code)
        self.assertIn("if (isDeviceClass(bodyValue)) return bodyValue;", self.code)
        self.assertIn("return classifyUserAgent(userAgent);", self.code)
        self.assertIn("function classifyUserAgent(rawUserAgent: string | null): DeviceClassValue", self.code)
        # classifyUserAgent 의 return 은 4값 리터럴만 — 그 밖의 값은 없다
        fn = self.code[self.code.find("function classifyUserAgent"):]
        fn = fn[:fn.find("function readDeviceClass")]
        rets = re.findall(r'return\s+"([a-z]+)"\s*;', fn)
        self.assertTrue(rets, "classifyUserAgent return 리터럴 없음")
        self.assertTrue(set(rets) <= set(DEVICE_CLASSES), f"classifyUserAgent 예상 밖 반환: {rets}")
        # PII 가드 — search.ts containsPii 를 path·referrer_host·utm 에 적용하고, PII path 는 저장 전에 skip
        self.assertIn("if (containsPii(trimmed)) return { path: null, piiBlocked: true };", self.code)
        self.assertIn("if (containsPii(candidate)) return null;", self.code)
        skip_at = self.code.find("if (pathRead.piiBlocked) {")
        rec_at = self.code.find("await recordPageView(pageView)")
        self.assertGreater(skip_at, 0)
        self.assertLess(skip_at, rec_at, "PII path skip 은 recordPageView 앞이어야 한다")
        skip_block = self.code[skip_at:rec_at]
        self.assertIn('storage: "skipped"', skip_block)
        self.assertNotIn("recordPageView", skip_block.split("return")[1] if "return" in skip_block else skip_block)

    def test_types_316_merge_is_optional_and_consistent(self):
        # 내부 타입은 PR #316(006)의 PageViewInput.device_class 와 합류 가능한 교집합 타입
        self.assertIn("type PageViewPayload = PageViewInput & { device_class?: DeviceClassValue | null };", self.text)
        if "device_class?: DeviceClass | null;" in self.types:
            # PR #316(006) 병합 판본 — 같은 4값 union 인지 확인
            self.assertIn('export type DeviceClass = "mobile" | "tablet" | "desktop" | "unknown";', self.types)
            self.assertIn("device_class: normalizeDeviceClass(input.device_class),", self.analytics)
        else:
            # source 단독 판본 — analytics.ts 는 아직 device_class 컬럼을 쓰지 않는다(PR #316 이 추가).
            self.assertNotIn("device_class", self.analytics)


# ============================================================================ 2. Python 미러 (route.ts 규칙 교차 확인용)
def find_node_checked() -> str | None:
    return find_node()


# ============================================================================ 3. Node 22 런타임 하네스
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
  async json() { return this.body; }
}
"""

ANALYTICS_STUB = """export const calls: Array<Record<string, unknown>> = [];
export let result = { stored: true, storage: "supabase", error_code: null };
export async function recordPageView(input: Record<string, unknown>) {
  calls.push(input);
  return result;
}
export function setResult(next: { stored: boolean; storage: string; error_code: string | null }) { result = next; }
export function resetCalls() { calls.length = 0; }
"""

ROUTE_HARNESS = r"""
import * as route from "./route.ts";
import { calls, resetCalls, setResult } from "./analytics-stub.ts";

let checks = 0;
let failures = 0;
function ok(label, cond, extra) {
  checks += 1;
  if (!cond) { failures += 1; console.log("FAIL " + label + (extra !== undefined ? " :: " + JSON.stringify(extra) : "")); }
}
const UUID = "11111111-2222-4333-8444-555555555555";
function req(body, opts) {
  opts = opts || {};
  const headers = { "content-type": "application/json", ...(opts.headers || {}) };
  return new Request("https://nexa.test/api/events/pageview", {
    method: opts.method || "POST",
    headers,
    body: opts.raw !== undefined ? opts.raw : (body === undefined ? undefined : JSON.stringify(body)),
  });
}
async function post(body, opts) {
  resetCalls();
  const r = await route.POST(req(body, opts));
  const json = await r.json();
  return { status: r.status, json, headers: r.headers, calls: calls.map((c) => ({ ...c })) };
}
const base = { browser_id: UUID, path: "/ko/guides/silver-palace-boss-combat-guide/", lang: "ko" };
const UA_IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";
const UA_IPAD = "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";
const UA_ANDROID_PHONE = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36";
const UA_ANDROID_TAB = "Mozilla/5.0 (Linux; Android 13; SM-X700) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const UA_WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const UA_MAC = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const UA_LINUX = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const UA_BOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)";
const UA_CURL = "curl/8.5.0";
const SECRET_IP = "203.0.113.77";

// 1) body device_class 4값 화이트리스트
for (const dc of ["mobile", "tablet", "desktop", "unknown"]) {
  const out = await post({ ...base, device_class: dc }, { headers: { "user-agent": UA_WINDOWS } });
  ok("valid body device_class " + dc, out.status === 202 && out.json.stored === true && out.calls.length === 1
      && out.calls[0].device_class === dc && out.json.device_class === dc, out);
}

// 2) 위반·미전달 → 서버 UA 분류 → 그래도 모르면 unknown (4값 밖 값은 절대 유지되지 않는다)
const invalidBody = ["bot", "Mobile", "DESKTOP", " tablet ", "tv", "", "Mozilla/5.0 (iPhone)", "crawler", null, 123, true, [], {}];
for (const bad of invalidBody) {
  const out = await post({ ...base, device_class: bad }, { headers: { "user-agent": UA_IPHONE } });
  ok("invalid body device_class falls back to UA classify: " + JSON.stringify(bad),
      out.status === 202 && out.calls.length === 1 && out.calls[0].device_class === "mobile"
      && out.json.device_class === "mobile", { out, bad });
  if (typeof bad === "string" && bad.trim().length > 0) {
    ok("raw invalid device_class never stored: " + bad,
        !JSON.stringify(out.calls[0]).includes(bad) && !JSON.stringify(out.json).includes(bad), out);
  }
}
let out = await post({ ...base, device_class: "bot" }, { headers: {} });
ok("invalid body + no UA → unknown", out.calls[0].device_class === "unknown" && out.json.device_class === "unknown", out);
out = await post({ ...base }, { headers: {} });
ok("missing device_class + no UA → unknown", out.status === 202 && out.calls[0].device_class === "unknown", out);

// 3) UA 헤더 분류
const uaCases = [
  [UA_IPHONE, "mobile"], [UA_ANDROID_PHONE, "mobile"],
  [UA_IPAD, "tablet"], [UA_ANDROID_TAB, "tablet"],
  ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1", "tablet"],
  [UA_WINDOWS, "desktop"], [UA_MAC, "desktop"], [UA_LINUX, "desktop"],
  [UA_BOT, "unknown"], [UA_CURL, "unknown"], ["", "unknown"], ["   ", "unknown"],
];
for (const [ua, want] of uaCases) {
  const out = await post({ ...base }, { headers: { "user-agent": ua } });
  ok("UA classify " + JSON.stringify(ua.slice(0, 40)) + " → " + want,
      out.status === 202 && out.calls.length === 1 && out.calls[0].device_class === want && out.json.device_class === want,
      out);
}

// 4) UA 원문·IP 절대 미저장 : 기록 행·응답 어디에도 UA/ IP 문자열이 없다
out = await post({ ...base, device_class: "bot", token: "x", email: "user@example.com", user_agent: UA_IPHONE, ip: SECRET_IP },
    { headers: { "user-agent": UA_IPHONE, "x-forwarded-for": SECRET_IP, "x-real-ip": SECRET_IP } });
ok("recorded keys are whitelist only",
    JSON.stringify(Object.keys(out.calls[0]).sort()) === JSON.stringify(["browser_id","device_class","is_test","lang","path","referrer_host","utm_campaign","utm_medium","utm_source"]),
    Object.keys(out.calls[0]));
ok("no UA raw in recorded row", !JSON.stringify(out.calls[0]).includes("Mozilla") && !JSON.stringify(out.calls[0]).includes("iPhone"), out.calls[0]);
ok("no IP in recorded row", !JSON.stringify(out.calls[0]).includes(SECRET_IP), out.calls[0]);
ok("no UA raw / IP in response", !JSON.stringify(out.json).includes("Mozilla") && !JSON.stringify(out.json).includes(SECRET_IP), out.json);
ok("extra body fields dropped", !("email" in out.calls[0]) && !("token" in out.calls[0]) && !("user_agent" in out.calls[0]) && !("ip" in out.calls[0]), out.calls[0]);

// 5) path 정규화
out = await post({ ...base, path: "/LOL/RANK/" }, { headers: { "user-agent": UA_WINDOWS } });
ok("path lowercased", out.status === 202 && out.calls.length === 1 && out.calls[0].path === "/lol/rank/", out);
out = await post({ ...base, path: "/lol/?query=1#top" }, { headers: { "user-agent": UA_WINDOWS } });
ok("path strips query/hash", out.calls.length === 1 && out.calls[0].path === "/lol/", out);
out = await post({ ...base, path: "  /ko/  " }, { headers: { "user-agent": UA_WINDOWS } });
ok("path trimmed", out.calls.length === 1 && out.calls[0].path === "/ko/", out);
for (const badPath of ["", "   ", "no-slash", "/has space/x", "/" + "a".repeat(200), 123, null, true, [], {}]) {
  const out = await post({ ...base, path: badPath }, { headers: { "user-agent": UA_WINDOWS } });
  ok("invalid path skipped: " + JSON.stringify(badPath).slice(0, 30), out.status === 202 && out.json.stored === false
      && out.json.storage === "skipped" && out.calls.length === 0, out);
}
out = await post({ ...base, path: "/" + "a".repeat(199) }, { headers: { "user-agent": UA_WINDOWS } });
ok("path 200 chars accepted", out.calls.length === 1 && out.calls[0].path.length === 200, out);

// 6) PII path → 저장 skip (PII 차단 유지)
const piiPaths = ["/u/user@example.com/", "/x/010-1234-5678/", "/x/900101-1234567/", "/c/4111-1111-1111-1111/",
  "/go/https://evil.com/x", "/x/1588-1234/", "/01012345678", "/u/010.1234.5678/", "/x/www.naver.com/x"];
let piiBlockedCount = 0;
for (const p of piiPaths) {
  const out = await post({ ...base, path: p }, { headers: { "user-agent": UA_WINDOWS } });
  if (out.status === 202 && out.json.stored === false && out.json.pii_blocked === true && out.calls.length === 0) piiBlockedCount += 1;
  else console.log("FAIL pii path not blocked " + p + " :: " + JSON.stringify(out));
}
ok("all 9 PII paths blocked (" + piiBlockedCount + "/9)", piiBlockedCount === 9, piiBlockedCount);
out = await post({ ...base, path: "/u/user@example.com/" }, { headers: { "user-agent": UA_WINDOWS } });
ok("PII path raw never in response", !JSON.stringify(out.json).includes("example.com"), out.json);

// 7) browser_id UUID 검증 · session_id 별칭
out = await post({ ...base, browser_id: "not-a-uuid" }, { headers: { "user-agent": UA_WINDOWS } });
ok("bad browser_id skipped", out.status === 202 && out.json.stored === false && out.calls.length === 0, out);
out = await post({ browser_id: undefined, session_id: UUID, path: "/ko/" }, { headers: { "user-agent": UA_WINDOWS } });
ok("session_id alias accepted", out.calls.length === 1 && out.calls[0].browser_id === UUID, out);
out = await post({ path: "/ko/" }, { headers: { "user-agent": UA_WINDOWS } });
ok("missing browser_id skipped", out.calls.length === 0 && out.json.storage === "skipped", out);

// 8) referrer_host · utm · lang · is_test 정규화
out = await post({ ...base, referrer_host: "https://www.google.com/search?q=nexa", utm_source: "NewsLetter",
    utm_medium: " E-mail ", utm_campaign: "launch_2026", lang: "en", is_test: true }, { headers: { "user-agent": UA_WINDOWS } });
ok("referrer host extracted", out.calls[0].referrer_host === "www.google.com", out.calls[0]);
ok("utm normalized", out.calls[0].utm_source === "newsletter" && out.calls[0].utm_medium === "e-mail" && out.calls[0].utm_campaign === "launch_2026", out.calls[0]);
ok("lang en · is_test true", out.calls[0].lang === "en" && out.calls[0].is_test === true, out.calls[0]);
out = await post({ ...base, referrer_host: "https://goldmir-95.github.io/lol/" }, { headers: { "user-agent": UA_WINDOWS } });
ok("own host → internal", out.calls[0].referrer_host === "internal", out.calls[0]);
out = await post({ ...base, referrer_host: "Naver.COM:443/path" }, { headers: { "user-agent": UA_WINDOWS } });
ok("host port stripped · lowercase", out.calls[0].referrer_host === "naver.com", out.calls[0]);
for (const badHost of ["bad host", "user@example.com", "javascript:alert(1)", "a".repeat(254), 123, "site.com:abc", "a@b.c"]) {
  const out = await post({ ...base, referrer_host: badHost }, { headers: { "user-agent": UA_WINDOWS } });
  ok("invalid referrer_host → null: " + JSON.stringify(badHost).slice(0, 30), out.calls.length === 1 && out.calls[0].referrer_host === null, out.calls[0]);
}
out = await post({ ...base, referrer_host: "x/y?z" }, { headers: { "user-agent": UA_WINDOWS } });
ok("referrer_host path cut → host only", out.calls[0].referrer_host === "x", out.calls[0]);
for (const badUtm of ["has space", "a".repeat(101), "user@example.com", 123, "한글", "<script>"]) {
  const out = await post({ ...base, utm_source: badUtm }, { headers: { "user-agent": UA_WINDOWS } });
  ok("invalid utm → null: " + JSON.stringify(badUtm).slice(0, 30), out.calls.length === 1 && out.calls[0].utm_source === null, out.calls[0]);
}
out = await post({ ...base, lang: "fr", is_test: "yes" }, { headers: { "user-agent": UA_WINDOWS } });
ok("invalid lang → ko · is_test string → false", out.calls[0].lang === "ko" && out.calls[0].is_test === false, out.calls[0]);

// 9) 400/413/405 · no-store · 안전 폴백
let r = await route.POST(req(undefined, { raw: "{not-json" }));
ok("invalid_json 400", r.status === 400 && (await r.json()).error === "invalid_json", r.status);
r = await route.POST(req([1, 2, 3]));
ok("array body 400 invalid_body", r.status === 400 && (await r.json()).error === "invalid_body", r.status);
r = await route.POST(req(undefined, { raw: JSON.stringify({ pad: "x".repeat(5000) }) }));
ok("oversize 413", r.status === 413 && (await r.json()).error === "payload_too_large", r.status);
for (const m of ["GET", "PUT", "DELETE"]) {
  const resp = await route[m]();
  const j = await resp.json();
  ok(m + " 405 method_not_allowed", resp.status === 405 && j.error === "method_not_allowed" && resp.headers.Allow === "POST", { status: resp.status, j, headers: resp.headers });
}
out = await post({ ...base }, { headers: { "user-agent": UA_WINDOWS } });
ok("Cache-Control no-store", out.headers["Cache-Control"] === "no-store", out.headers);
resetCalls();
setResult({ stored: false, storage: "error", error_code: "supabase_http_500" });
out = await post({ ...base }, { headers: { "user-agent": UA_WINDOWS } });
ok("analytics error → 202 stored:false storage:error", out.status === 202 && out.json.ok === true && out.json.stored === false && out.json.storage === "error", out);
resetCalls();

console.log(JSON.stringify({ suite: "173a_part2_pageview", checks, failures }));
process.exit(failures === 0 ? 0 : 1);
"""


@unittest.skipIf(find_node() is None, "Node 22+ 가 없어 런타임 하네스를 건너뜁니다")
class PageviewNodeHarnessTests(unittest.TestCase):
    def test_route_runtime_contract(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="173a-p2-pv-") as td:
            tmp = pathlib.Path(td)
            route = read(ROUTE_TS)
            route = route.replace('from "next/server"', 'from "./next-server-stub.ts"')
            route = route.replace('from "@/lib/analytics"', 'from "./analytics-stub.ts"')
            route = route.replace('from "@/lib/search"', 'from "./search.ts"')
            route = route.replace('from "@/lib/types"', 'from "./types.ts"')
            (tmp / "route.ts").write_text(route, encoding="utf-8")
            (tmp / "next-server-stub.ts").write_text(NEXT_SERVER_STUB, encoding="utf-8")
            (tmp / "analytics-stub.ts").write_text(ANALYTICS_STUB, encoding="utf-8")
            (tmp / "search.ts").write_text(read(SEARCH_TS).replace('from "./types"', 'from "./types.ts"'), encoding="utf-8")
            (tmp / "types.ts").write_text(read(TYPES_TS), encoding="utf-8")
            (tmp / "harness.mjs").write_text(ROUTE_HARNESS, encoding="utf-8")
            proc = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                                  capture_output=True, text=True, cwd=str(tmp), timeout=120)
            self.assertEqual(proc.returncode, 0, proc.stdout[-3000:] + proc.stderr[-2000:])
            summary = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertEqual(summary["failures"], 0, proc.stdout[-3000:])
            self.assertGreaterEqual(summary["checks"], 80)


# ============================================================================ 4. #316 결합 시 insertPageView 통로 확인 (있을 때만)
SUPABASE_STUB = """interface Row { table: string; row: Record<string, unknown>; }
const g = globalThis as unknown as { __nexa173aP2Inserts?: Row[] };
export function createClient(_url: string, _key: string, _options?: Record<string, unknown>) {
  return {
    from(table: string) {
      return {
        insert(row: Record<string, unknown>) {
          if (!g.__nexa173aP2Inserts) g.__nexa173aP2Inserts = [];
          g.__nexa173aP2Inserts.push({ table, row });
          return Promise.resolve({ error: null });
        },
      };
    },
  };
}
"""

ANALYTICS_INSERT_HARNESS = r"""
const mod = await import("./analytics.ts");
const g = globalThis;
g.__nexa173aP2Inserts = [];
await mod.insertPageView({ browser_id: "11111111-2222-4333-8444-555555555555", path: "/ko/", device_class: "mobile" });
await mod.insertPageView({ browser_id: "11111111-2222-4333-8444-555555555555", path: "/ko/",
  device_class: "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)" });
const rows = g.__nexa173aP2Inserts ?? [];
console.log(JSON.stringify({ rows }));
"""


@unittest.skipUnless("normalizeDeviceClass" in read(ANALYTICS_TS),
                     "PR #316(006) 병합 판본에서만 실행 — source 단독 판본 analytics.ts 에는 normalizeDeviceClass 없음")
@unittest.skipIf(find_node() is None, "Node 22+ 없음")
class AnalyticsDeviceClassMergeTests(unittest.TestCase):
    def test_insert_page_view_sanitizes_device_class_after_316_merge(self):
        node = find_node()
        assert node is not None
        with tempfile.TemporaryDirectory(prefix="173a-p2-an-") as td:
            tmp = pathlib.Path(td)
            analytics = read(ANALYTICS_TS)
            analytics = analytics.replace('from "./env"', 'from "./env.ts"')
            analytics = analytics.replace('await import("@supabase/supabase-js")', 'await import("./supabase-stub.ts")')
            (tmp / "analytics.ts").write_text(analytics, encoding="utf-8")
            (tmp / "env.ts").write_text(read(LIB / "env.ts"), encoding="utf-8")
            (tmp / "supabase-stub.ts").write_text(SUPABASE_STUB, encoding="utf-8")
            (tmp / "harness.mjs").write_text(ANALYTICS_INSERT_HARNESS, encoding="utf-8")
            proc = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(tmp / "harness.mjs")],
                                  capture_output=True, text=True, cwd=str(tmp), timeout=120,
                                  env={**os.environ, "NODE_ENV": "production",
                                       "NEXT_PUBLIC_SUPABASE_URL": "https://example.invalid",
                                       "SUPABASE_SERVICE_ROLE_KEY": "test-service-role-key"})
            self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])
            rows = json.loads(proc.stdout.strip().splitlines()[-1])["rows"]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["table"], "page_views")
            self.assertEqual(rows[0]["row"]["device_class"], "mobile")
            self.assertIsNone(rows[1]["row"]["device_class"], "UA 원문은 normalizeDeviceClass 가 null 로 버려야 한다")
            self.assertNotIn("Mozilla", json.dumps(rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
